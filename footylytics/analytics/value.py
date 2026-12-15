"""Space value: how dangerous it is to have the ball at each spot (attacking towards +x),
from the distance and angle to goal.
"""
from __future__ import annotations

import numpy as np

from .geometry import GOAL_WIDTH, Pitch


def analytic(pitch: Pitch = Pitch()) -> np.ndarray:
    """Value rises towards goal and towards the centre. Peak about 0.3 at the penalty spot, shape (ny, nx)."""
    g = pitch.grid()
    dx = pitch.half_l - g[..., 0]
    dy = g[..., 1]
    dist = np.hypot(dx, dy)
    angle = shot_angle(g, pitch)
    v = 0.3 * np.exp(-dist / 18.0) * (0.35 + 0.65 * angle / angle.max())
    return v


def shot_angle(xy: np.ndarray, pitch: Pitch = Pitch()) -> np.ndarray:
    """Angle (radians) subtended by the goal mouth from each point."""
    xy = np.asarray(xy, dtype=float)
    dx = pitch.half_l - xy[..., 0]
    a = np.arctan2(GOAL_WIDTH / 2 - xy[..., 1], dx)
    b = np.arctan2(-GOAL_WIDTH / 2 - xy[..., 1], dx)
    return np.abs(a - b)
