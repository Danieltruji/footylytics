"""Detect players, goalkeepers, referees and the ball; detect pitch keypoints.

Wraps the roboflow/sports YOLOv8 weights (see scripts/download.sh, ADR 0001).
The ball is searched in a window around its last position, which is about 4x
cheaper than a full-frame pass; the full frame is searched again when it is lost.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

PLAYER_CLASSES = {0: "ball", 1: "goalkeeper", 2: "player", 3: "referee"}
BALL_WINDOW = 640          # pixels, square search window around the last ball position
FULL_SEARCH_EVERY = 4      # when the ball is lost, search the whole frame every Nth call


def device() -> str:
    import torch

    return "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"


@dataclass
class FrameDetections:
    boxes: np.ndarray      # (N, 4) pixel xyxy, people only
    conf: np.ndarray       # (N,)
    cls: np.ndarray        # (N,) 1 goalkeeper, 2 player, 3 referee
    ball: np.ndarray | None  # (4,) best ball box or None
    ball_conf: float
    kp_xy: np.ndarray | None  # (32, 2) pitch keypoints in pixels
    kp_conf: np.ndarray | None


class Detector:
    def __init__(self, models_dir: str | Path = "models", imgsz: int = 1280, conf: float = 0.3):
        from ultralytics import YOLO

        d = Path(models_dir)
        self.players = YOLO(d / "football-player-detection.pt")
        self.ball = YOLO(d / "football-ball-detection.pt")
        # prefer the pitch model fine-tuned on SoccerNet (scripts/make_pitch_dataset.py); fall back to roboflow's
        tuned = d / "football-pitch-soccernet.pt"
        self.pitch_weights = tuned if tuned.exists() else d / "football-pitch-detection.pt"
        self.pitch = YOLO(self.pitch_weights)
        self.imgsz, self.conf, self.dev = imgsz, conf, device()
        self.forget_ball()

    def forget_ball(self) -> None:
        self._ball_c, self._lost = None, 0

    def _find_ball(self, frame: np.ndarray, fallback: tuple[np.ndarray, np.ndarray]):
        kw = {"device": self.dev, "verbose": False, "conf": 0.15}
        h, w = frame.shape[:2]
        cands = [fallback]
        if self._ball_c is not None:
            x0 = int(np.clip(self._ball_c[0] - BALL_WINDOW / 2, 0, max(w - BALL_WINDOW, 0)))
            y0 = int(np.clip(self._ball_c[1] - BALL_WINDOW / 2, 0, max(h - BALL_WINDOW, 0)))
            r = self.ball(frame[y0:y0 + BALL_WINDOW, x0:x0 + BALL_WINDOW], imgsz=BALL_WINDOW, **kw)[0].boxes
            cands.append((r.xyxy.cpu().numpy() + [x0, y0, x0, y0], r.conf.cpu().numpy()))
        elif self._lost % FULL_SEARCH_EVERY == 0:
            r = self.ball(frame, imgsz=self.imgsz, **kw)[0].boxes
            cands.append((r.xyxy.cpu().numpy(), r.conf.cpu().numpy()))
        boxes = np.concatenate([b for b, _ in cands]) if any(len(b) for b, _ in cands) else np.empty((0, 4))
        conf = np.concatenate([c for _, c in cands]) if len(boxes) else np.empty(0)
        if not len(boxes):
            self._ball_c, self._lost = None, self._lost + 1
            return None, 0.0
        k = int(conf.argmax())
        b = boxes[k]
        self._ball_c, self._lost = np.array([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]), 0
        return b, float(conf[k])

    def __call__(self, frame: np.ndarray, keypoints: bool = True) -> FrameDetections:
        kw = {"imgsz": self.imgsz, "device": self.dev, "verbose": False}
        r = self.players(frame, conf=self.conf, **kw)[0].boxes
        boxes, conf, cls = r.xyxy.cpu().numpy(), r.conf.cpu().numpy(), r.cls.cpu().numpy().astype(int)
        people = cls != 0
        ball, ball_conf = self._find_ball(frame, (boxes[~people], conf[~people]))

        kp_xy = kp_conf = None
        if keypoints:
            rk = self.pitch(frame, conf=0.3, **{**kw, "imgsz": 640})[0]
            if rk.keypoints is not None and len(rk.keypoints) and rk.keypoints.conf is not None:
                k = int(rk.boxes.conf.argmax()) if rk.boxes is not None and len(rk.boxes) else 0
                kp_xy = rk.keypoints.xy[k].cpu().numpy()
                kp_conf = rk.keypoints.conf[k].cpu().numpy()
        return FrameDetections(boxes[people], conf[people], cls[people], ball, ball_conf, kp_xy, kp_conf)
