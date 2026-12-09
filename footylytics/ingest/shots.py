"""Camera-shot segmentation: find hard cuts and label each shot wide or close.

A cut is a sharp drop in colour-histogram similarity between consecutive frames.
A shot is "wide" when enough pitch landmarks are calibrated to place players on
the pitch; otherwise it is "close" (close-ups, crowd, replays from odd angles).
"""
from __future__ import annotations

import numpy as np

CUT_THRESHOLD = 0.55   # histogram correlation below this -> new shot


class CutDetector:
    def __init__(self, threshold: float = CUT_THRESHOLD):
        self.threshold, self._prev = threshold, None

    def __call__(self, frame: np.ndarray) -> bool:
        import cv2

        small = cv2.resize(frame, (160, 90))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [32, 16], [0, 180, 0, 256])
        cv2.normalize(h, h)
        cut = self._prev is not None and cv2.compareHist(self._prev, h, cv2.HISTCMP_CORREL) < self.threshold
        self._prev = h
        return bool(cut)


def label_shots(shot_of_frame: list[int], calibrated: list[bool], min_wide_share: float = 0.5) -> list[dict]:
    """Group frames into shots; a shot is wide if at least half its frames were calibrated."""
    shots: list[dict] = []
    for i, (s, ok) in enumerate(zip(shot_of_frame, calibrated, strict=True)):
        if not shots or shots[-1]["id"] != s:
            shots.append({"id": s, "start": i, "end": i, "_ok": 0})
        shots[-1]["end"] = i
        shots[-1]["_ok"] += ok
    for sh in shots:
        n = sh["end"] - sh["start"] + 1
        sh["type"] = "wide" if sh.pop("_ok") / n >= min_wide_share else "close"
    return shots
