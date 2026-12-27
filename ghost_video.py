import argparse
import os
import sys
from pathlib import Path

import cv2
import numpy as np

class SilentProgress:
    def __call__(self, *args, **kwargs):
        return None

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
        progress = SilentProgress()
        count = 0
        while True:
            ok, frame_bgr = cap.read()
            if not ok:
                break
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            result_rgb, _ = pipeline.run_swap(
                source_rgb, frame_rgb,
                enable_enhancer=False,
                refine_face=False,
                use_kandinsky=False,
                progress=progress
            )
            result_bgr = cv2.cvtColor(result_rgb, cv2.COLOR_RGB2BGR)
            if result_bgr.shape[1] != width or result_bgr.shape[0] != height:
                result_bgr = cv2.resize(result_bgr, (width, height))
            writer.write(result_bgr)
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
