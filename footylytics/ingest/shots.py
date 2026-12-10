"""Camera-shot segmentation: find hard cuts and label each shot wide or close.

A cut is a sharp drop in colour-histogram similarity between consecutive frames, or a sudden
structural jump in the picture (same-camera cuts, where colours barely change).
A shot is "wide" when enough pitch landmarks are calibrated to place players on
the pitch; otherwise it is "close" (close-ups, crowd, replays from odd angles).
"""
from __future__ import annotations

import numpy as np

CUT_THRESHOLD = 0.55   # histogram correlation below this -> new shot


STRUCT_THRESHOLD = 12.0   # mean abs grey-level change on a 64x36 thumbnail; normal play peaks at ~8.6,
                          # same-camera cuts measured 14-31 (eval/cut_test.py)
STRUCT_RATIO = 4.0        # ...and at least this many times the recent typical change (very fast pans)


class CutDetector:
    """Two cues: a colour-histogram drop (cuts to a different view, e.g. a close-up) and a sudden
    structural jump (same-camera cuts, where colours barely change but the whole picture moves)."""

    def __init__(self, threshold: float = CUT_THRESHOLD, struct: float = STRUCT_THRESHOLD):
        self.threshold, self.struct = threshold, struct
        self._prev = self._prev_small = None
        self._recent: list[float] = []

    def __call__(self, frame: np.ndarray) -> bool:
        import cv2

        small = cv2.resize(frame, (160, 90))
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        h = cv2.calcHist([hsv], [0, 1], None, [32, 16], [0, 180, 0, 256])
        cv2.normalize(h, h)
        grey = cv2.resize(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (64, 36), interpolation=cv2.INTER_AREA)
        grey = grey.astype(np.float32)
        cut = False
        if self._prev is not None:
            colour_cut = cv2.compareHist(self._prev, h, cv2.HISTCMP_CORREL) < self.threshold
            diff = float(np.mean(np.abs(grey - self._prev_small)))
            typical = float(np.median(self._recent)) if self._recent else diff
            struct_cut = diff > self.struct and diff > STRUCT_RATIO * max(typical, 0.5)
            cut = bool(colour_cut or struct_cut)
            if not cut:
                self._recent = (self._recent + [diff])[-50:]
        self._prev, self._prev_small = h, grey
        if cut:
            self._recent = []
        return cut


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
