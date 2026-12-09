"""Pitch calibration: detect 32 pitch landmarks, fit a homography pixel -> metres.

The keypoint model (roboflow/sports `football-pitch-detection`) predicts the 32
landmarks in roboflow's order: corners, penalty and goal-area corners, penalty
spots, halfway-line points and centre-circle points. We map them to *standard*
FIFA dimensions (not roboflow's 120x70 template) so distances are true metres.

Pitch frame: centre (0, 0), x along the length (left goal -> right goal as seen
on camera), y across with the far touchline at +y.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from footylytics.analytics.geometry import Pitch

PEN_BOX_W, PEN_BOX_L = 40.32, 16.5
GOAL_BOX_W, GOAL_BOX_L = 18.32, 5.5
PEN_SPOT = 11.0
CIRCLE_R = 9.15

MIN_KEYPOINTS = 4
KP_CONF = 0.5


def landmarks(pitch: Pitch = Pitch()) -> np.ndarray:
    """The 32 landmarks in model order, as (x, y) metres in the pitch frame. Shape (32, 2)."""
    L, W = pitch.length, pitch.width
    v = [  # roboflow template order, in (along, across-from-far-touchline) metres
        (0, 0), (0, (W - PEN_BOX_W) / 2), (0, (W - GOAL_BOX_W) / 2), (0, (W + GOAL_BOX_W) / 2),
        (0, (W + PEN_BOX_W) / 2), (0, W),
        (GOAL_BOX_L, (W - GOAL_BOX_W) / 2), (GOAL_BOX_L, (W + GOAL_BOX_W) / 2),
        (PEN_SPOT, W / 2),
        (PEN_BOX_L, (W - PEN_BOX_W) / 2), (PEN_BOX_L, (W - GOAL_BOX_W) / 2),
        (PEN_BOX_L, (W + GOAL_BOX_W) / 2), (PEN_BOX_L, (W + PEN_BOX_W) / 2),
        (L / 2, 0), (L / 2, W / 2 - CIRCLE_R), (L / 2, W / 2 + CIRCLE_R), (L / 2, W),
        (L - PEN_BOX_L, (W - PEN_BOX_W) / 2), (L - PEN_BOX_L, (W - GOAL_BOX_W) / 2),
        (L - PEN_BOX_L, (W + GOAL_BOX_W) / 2), (L - PEN_BOX_L, (W + PEN_BOX_W) / 2),
        (L - PEN_SPOT, W / 2),
        (L - GOAL_BOX_L, (W - GOAL_BOX_W) / 2), (L - GOAL_BOX_L, (W + GOAL_BOX_W) / 2),
        (L, 0), (L, (W - PEN_BOX_W) / 2), (L, (W - GOAL_BOX_W) / 2), (L, (W + GOAL_BOX_W) / 2),
        (L, (W + PEN_BOX_W) / 2), (L, W),
        (L / 2 - CIRCLE_R, W / 2), (L / 2 + CIRCLE_R, W / 2),
    ]
    v = np.asarray(v, dtype=float)
    return np.column_stack([v[:, 0] - L / 2, W / 2 - v[:, 1]])


def fit_homography(kp_xy: np.ndarray, kp_conf: np.ndarray, pitch: Pitch = Pitch(),
                   image_size: tuple[int, int] | None = None, border: float = 3.0) -> np.ndarray | None:
    """3x3 homography pixel -> pitch metres from one frame's keypoints, or None if too few are reliable.

    Keypoints pinned to the image border are dropped: an off-screen landmark predicted at the
    edge is the main failure we measured. Landmarks that are all on one line can't fix a
    homography, so those frames are rejected.
    """
    import cv2

    ok = (kp_conf >= KP_CONF) & (kp_xy[:, 0] > border) & (kp_xy[:, 1] > border)
    if image_size is not None:
        ok &= (kp_xy[:, 0] < image_size[0] - border) & (kp_xy[:, 1] < image_size[1] - border)
    if ok.sum() < MIN_KEYPOINTS:
        return None
    dst = landmarks(pitch)[ok]
    if np.linalg.matrix_rank(dst - dst.mean(axis=0), tol=2.0) < 2:
        return None
    src = kp_xy[ok].astype(np.float32)
    dst = dst.astype(np.float32)
    H, inliers = cv2.findHomography(src, dst, cv2.RANSAC, ransacReprojThreshold=1.5)
    if H is None or (inliers is not None and inliers.sum() < MIN_KEYPOINTS):
        return None
    return H


def apply(H: np.ndarray, pts_px: np.ndarray) -> np.ndarray:
    """Transform pixel points (N, 2) to pitch metres (N, 2)."""
    pts = np.atleast_2d(np.asarray(pts_px, dtype=float))
    hom = np.column_stack([pts, np.ones(len(pts))]) @ H.T
    return hom[:, :2] / hom[:, 2:3]


@dataclass
class HomographySmoother:
    """Exponential smoothing of the homography within a camera shot; reset at cuts.

    Smoothing works on where a fixed grid of *image* pixels lands on the pitch. The grid
    sits in the lower part of the frame, where the pitch is, so every probe is a real,
    visible spot (probing far pitch points can fall beyond the camera's horizon and blow up).
    A sudden jump is treated as a bad fit and skipped, but if the new fits keep disagreeing
    the smoother re-anchors on them rather than staying locked on an old, wrong camera.
    """

    width: int = 1920
    height: int = 1080
    alpha: float = 0.3          # weight of the new estimate
    max_jump_m: float = 4.0     # mean probe movement (metres) that counts as a jump
    reanchor_after: int = 3     # consecutive disagreeing fits before trusting them
    _H: np.ndarray | None = None
    _misses: int = 0
    _rejects: int = 0

    def __post_init__(self):
        xs = np.linspace(0.1, 0.9, 5) * self.width
        ys = np.linspace(0.45, 0.95, 3) * self.height
        self._probe_px = np.array([[x, y] for x in xs for y in ys])

    def reset(self) -> None:
        self._H, self._misses, self._rejects = None, 0, 0

    @property
    def current(self) -> np.ndarray | None:
        return self._H

    def update(self, H_new: np.ndarray | None) -> np.ndarray | None:
        import cv2

        if H_new is None:
            self._misses += 1
            if self._misses > 25:        # about 1-2 s without calibration -> stop trusting the old one
                self._H = None
            return self._H
        if self._H is None:
            self._H, self._misses, self._rejects = H_new, 0, 0
            return self._H
        old = apply(self._H, self._probe_px)
        new = apply(H_new, self._probe_px)
        jump = np.linalg.norm(new - old, axis=1).mean()
        if jump > self.max_jump_m:
            self._rejects += 1
            if self._rejects < self.reanchor_after:
                return self._H
            self._H, self._misses, self._rejects = H_new, 0, 0
            return self._H
        blended = (1 - self.alpha) * old + self.alpha * new
        H, _ = cv2.findHomography(self._probe_px.astype(np.float32), blended.astype(np.float32))
        if H is not None:
            self._H = H
        self._misses, self._rejects = 0, 0
        return self._H
