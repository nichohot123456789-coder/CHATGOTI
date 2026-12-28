import argparse
import os
import shutil
from pathlib import Path

import cv2
import numpy as np


class SilentProgress:
    def __call__(self, *args, **kwargs):
        return None


def stabilize_swapped_frame(previous_target_gray, current_target_gray, previous_result, current_result, original_frame):
    """Use target-video optical flow to reduce frame-to-frame swap flicker."""
    if previous_result is None:
        return current_result

    h, w = current_target_gray.shape
    # Backward flow maps each current-frame pixel to its previous-frame location.
    flow = cv2.calcOpticalFlowFarneback(
        current_target_gray, previous_target_gray, None,
        0.5, 3, 17, 3, 5, 1.1, 0
    )
    grid_x, grid_y = np.meshgrid(
        np.arange(w, dtype=np.float32),
        np.arange(h, dtype=np.float32)
    )
    map_x = grid_x + flow[..., 0]
    map_y = grid_y + flow[..., 1]
    warped_previous = cv2.remap(
        previous_result, map_x, map_y,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE
    )

    # Restrict temporal blending to the region actually changed by the swap.
    difference = cv2.absdiff(current_result, original_frame)
    changed = cv2.cvtColor(difference, cv2.COLOR_RGB2GRAY)
    mask = np.where(changed > 18, 255, 0).astype(np.uint8)
    mask = cv2.dilate(mask, np.ones((7, 7), np.uint8), iterations=1)
    mask = cv2.GaussianBlur(mask, (21, 21), 0).astype(np.float32) / 255.0
    mask = mask[..., None]

    # Estimate whether the warped previous frame still corresponds to the
    # current target frame. This avoids carrying stale pixels across occlusions,
    # cuts, or abrupt lighting/pose changes.
    warped_previous_gray = cv2.remap(
        previous_target_gray, map_x, map_y,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE
    )
    photometric_error = cv2.absdiff(current_target_gray, warped_previous_gray).astype(np.float32)
    confidence = np.exp(-photometric_error / 32.0)
    flow_magnitude = np.linalg.norm(flow, axis=2)
    motion_confidence = np.exp(-flow_magnitude / 28.0)
    confidence = cv2.GaussianBlur(confidence * motion_confidence, (9, 9), 0)
    confidence = confidence[..., None]

    # Stronger temporal consistency inside the edited area, but only where
    # optical flow says the previous pixels remain valid.
    weight = 0.52 * mask * confidence
    stabilized = (
        current_result.astype(np.float32) * (1.0 - weight)
        + warped_previous.astype(np.float32) * weight
    )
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

    # Parent app restores the original audio stream with FFmpeg.
    os.replace(temp, output)
    print(f"VIDEO_SAVED:{output}", flush=True)


if __name__ == "__main__":
    main()
