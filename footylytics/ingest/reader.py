"""Read frames from a video file or a folder of images (SoccerNet clips are JPG folders)."""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ClipInfo:
    fps: float
    width: int
    height: int
    n_frames: int


def open_clip(path: str | Path, fps_default: float = 25.0) -> tuple[ClipInfo, Iterator[np.ndarray]]:
    import cv2

    p = Path(path)
    if p.is_dir():
        files = sorted(f for f in p.iterdir() if f.suffix.lower() in {".jpg", ".jpeg", ".png"})
        if not files:
            raise FileNotFoundError(f"no images in {p}")
        h, w = cv2.imread(str(files[0])).shape[:2]
        return ClipInfo(fps_default, w, h, len(files)), (cv2.imread(str(f)) for f in files)
    cap = cv2.VideoCapture(str(p))
    if not cap.isOpened():
        raise FileNotFoundError(p)
    info = ClipInfo(cap.get(cv2.CAP_PROP_FPS) or fps_default, int(cap.get(3)), int(cap.get(4)), int(cap.get(7)))

    def frames():
        while True:
            ok, f = cap.read()
            if not ok:
                break
            yield f
        cap.release()

    return info, frames()
