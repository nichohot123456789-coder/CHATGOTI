import argparse
import os
import shutil
from pathlib import Path

import cv2
import numpy as np

try:
    import mediapipe as mp
except ImportError:
    mp = None


class SilentProgress:
    def __call__(self, *args, **kwargs):
        return None


def detect_hand_occlusion_mask(frame_bgr, hands, width, height):
    """Build a conservative foreground mask from visible hand landmarks."""
    if hands is None:
        return np.zeros((height, width), dtype=np.uint8)
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    result = hands.process(rgb)
    mask = np.zeros((height, width), dtype=np.uint8)
    if not result.multi_hand_landmarks:
        return mask

    connections = mp.solutions.hands.HAND_CONNECTIONS
    for hand in result.multi_hand_landmarks:
        points = []
        for landmark in hand.landmark:
            x = int(np.clip(landmark.x * width, 0, width - 1))
            y = int(np.clip(landmark.y * height, 0, height - 1))
            points.append((x, y))
        points_np = np.asarray(points, dtype=np.int32)
        hull = cv2.convexHull(points_np)
        palm_width = max(1, int(np.linalg.norm(points_np[5] - points_np[17])))
        thickness = max(9, int(palm_width * 0.20))
        cv2.fillConvexPoly(mask, hull, 255)
        for a, b in connections:
            cv2.line(mask, points[a], points[b], 255, thickness, cv2.LINE_AA)
        radius = max(5, thickness // 2)
        for point in points:
            cv2.circle(mask, point, radius, 255, -1, cv2.LINE_AA)

    # Expand slightly to retain the real hand contour, then soften only the edge.
    kernel_size = max(9, (min(width, height) // 90) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    return cv2.dilate(mask, kernel, iterations=1)


def preserve_foreground_hands(swapped_rgb, original_rgb, hand_mask):
    if hand_mask is None or not np.any(hand_mask):
        return swapped_rgb
    alpha = cv2.GaussianBlur(hand_mask, ( nine := 9, nine), 0).astype(np.float32) / 255.0
    alpha = alpha[..., None]
    restored = original_rgb.astype(np.float32) * alpha + swapped_rgb.astype(np.float32) * (1.0 - alpha)
    return np.clip(restored, 0, 255).astype(np.uint8)


def stabilize_swapped_frame(previous_target_gray, current_target_gray, previous_result, current_result, original_frame):
    """Stabilize only valid swapped pixels; never blend across cuts or occlusions."""
    if previous_result is None or previous_target_gray is None:
        return current_result

    h, w = current_target_gray.shape
    flow = cv2.calcOpticalFlowFarneback(
        current_target_gray, previous_target_gray, None,
        0.5, 3, 17, 3, 5, 1.1, 0
    )
    grid_x, grid_y = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    map_x, map_y = grid_x + flow[..., 0], grid_y + flow[..., 1]
    warped_previous = cv2.remap(previous_result, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    warped_gray = cv2.remap(previous_target_gray, map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    error = cv2.absdiff(current_target_gray, warped_gray).astype(np.float32)

    # A cut or major pose/lighting discontinuity invalidates temporal reuse.
    if float(np.median(error)) > 38.0:
        return current_result

    changed = cv2.cvtColor(cv2.absdiff(current_result, original_frame), cv2.COLOR_RGB2GRAY)
    mask = cv2.dilate(np.where(changed > 18, 255, 0).astype(np.uint8), np.ones((7, 7), np.uint8), 1)
    mask = cv2.GaussianBlur(mask, (21, 21), 0).astype(np.float32) / 255.0
    photometric_confidence = np.exp(-error / 38.0)
    flow_magnitude = np.linalg.norm(flow, axis=2)
    motion_confidence = np.exp(-flow_magnitude / 65.0)
    confidence = cv2.GaussianBlur(photometric_confidence * motion_confidence, (9, 9), 0)
    weight = (0.34 * mask * confidence)[..., None]
    stabilized = current_result.astype(np.float32) * (1.0 - weight) + warped_previous.astype(np.float32) * weight
    return np.clip(stabilized, 0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--save_path", required=True)
    args = parser.parse_args()

    # The GHOST pipeline is initialized once and reused for every frame.
    import app as ghost_app
    _normalize = ghost_app.normalize_and_torch
    ghost_app.normalize_and_torch = lambda image: _normalize(image, use_cuda=False)
    GhostPipeline = ghost_app.GhostPipeline

    source_bgr = cv2.imread(args.source)
    if source_bgr is None:
        raise RuntimeError("Não foi possível abrir a foto de origem.")
    source_rgb = cv2.cvtColor(source_bgr, cv2.COLOR_BGR2RGB)

    cap = cv2.VideoCapture(args.target)
    if not cap.isOpened():
        raise RuntimeError("Não foi possível abrir o vídeo.")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    output = Path(args.save_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.stem + "_video_sem_audio.mp4")
    writer = cv2.VideoWriter(str(temp), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
    if not writer.isOpened():
        cap.release()
        raise RuntimeError("Não foi possível criar o vídeo temporário.")

    try:
        print("Inicializando GHOST 2.0 uma única vez em CPU...", flush=True)
        pipeline = GhostPipeline(device="cpu")

        # GHOST's identity refiner uses the same source-face embedding to restore
        # facial identity after full-head synthesis. Reuse the app's downloaded
        # inswapper model when available, avoiding a duplicate download.
        app_model = Path.home() / ".ace_swapping_pro" / "models" / "inswapper_128.onnx"
        refiner_model = Path.cwd() / "weights" / "inswapper_128.onnx"
        if app_model.is_file() and app_model.stat().st_size > 100 * 1024 * 1024:
            refiner_model.parent.mkdir(parents=True, exist_ok=True)
            if not refiner_model.is_file() or refiner_model.stat().st_size < 100 * 1024 * 1024:
                shutil.copy2(app_model, refiner_model)
        progress = SilentProgress()
        if mp is None:
            raise RuntimeError("MediaPipe não foi instalado. Execute INSTALAR_CABECA_CPU.bat novamente.")
        hands = mp.solutions.hands.Hands(
            static_image_mode=False, max_num_hands=2, model_complexity=1,
            min_detection_confidence=0.45, min_tracking_confidence=0.45
        )
        count = 0
        previous_target_gray = None
        previous_result = None

        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            current_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

            result_rgb, _ = pipeline.run_swap(
                source_rgb, frame_rgb,
                enable_enhancer=False,
                refine_face=True,
                use_kandinsky=False,
                progress=progress
            )
            result_rgb = np.asarray(result_rgb, dtype=np.uint8)
            if result_rgb.shape[1] != width or result_rgb.shape[0] != height:
                result_rgb = cv2.resize(result_rgb, (width, height))

            result_rgb = stabilize_swapped_frame(
                previous_target_gray, current_gray,
                previous_result, result_rgb, frame_rgb
            )
            hand_mask = detect_hand_occlusion_mask(frame_bgr, hands, width, height)
            result_rgb = preserve_foreground_hands(result_rgb, frame_rgb, hand_mask)

            result_bgr = cv2.cvtColor(result_rgb, cv2.COLOR_RGB2BGR)
            writer.write(result_bgr)
            previous_target_gray = current_gray
            previous_result = result_rgb
            count += 1
            if total:
                print(f"FRAME_PROGRESS:{count}:{total}", flush=True)

        if count == 0:
            raise RuntimeError("O vídeo não contém quadros legíveis.")
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    finally:
        cap.release()
        writer.release()
        if "hands" in locals():
            hands.close()

    # Parent app restores the original audio stream with FFmpeg.
    os.replace(temp, output)
    print(f"VIDEO_SAVED:{output}", flush=True)


if __name__ == "__main__":
    main()
