"""Space value: how dangerous it is to have the ball at each spot (attacking towards +x).

Two sources:
* `fit_from_skillcorner`: mean xThreat of ~48k passing options in SkillCorner's
  open Dynamic Events (the prototype's surface).
* `analytic`: a smooth fallback from distance and angle to goal, used when no
  event data is available (e.g. a fresh CV run).
Surfaces can be saved with `np.save` and reloaded with `load`.
"""
from __future__ import annotations

import glob
from pathlib import Path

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


def fit_from_skillcorner(events_glob: str, pitch: Pitch = Pitch()) -> np.ndarray:
    """Mean xThreat by location from SkillCorner Dynamic Events passing options."""
    import pandas as pd
    from scipy.ndimage import gaussian_filter

    files = glob.glob(events_glob)
    if not files:
        raise FileNotFoundError(f"no event files match {events_glob}")
    cols = ["event_type", "x_end", "y_end", "xthreat"]
    d = pd.concat([pd.read_csv(f, low_memory=False, usecols=cols) for f in files])
    d = d[(d.event_type == "passing_option") & d.xthreat.notna()]
    # event coordinates are already oriented so the attacking team plays towards +x
    bx = np.arange(-pitch.half_l, pitch.half_l + 0.1, 6.5)  # coarse bins (6.5 x 6.8 m), then upsample
    by = np.arange(-pitch.half_w, pitch.half_w + 0.1, 6.8)
    s, _, _ = np.histogram2d(d.y_end, d.x_end, bins=[by, bx], weights=d.xthreat)
    n, _, _ = np.histogram2d(d.y_end, d.x_end, bins=[by, bx])
    coarse = np.where(n > 5, s / np.maximum(n, 1), np.nan)
    col_mean = np.nanmean(coarse, axis=0)  # fill sparse cells with the mean of their x column
    coarse = np.nan_to_num(np.where(np.isnan(coarse), col_mean[None, :], coarse), nan=0.0)
    iy = np.clip(np.digitize(pitch.gy, by) - 1, 0, coarse.shape[0] - 1)
    ix = np.clip(np.digitize(pitch.gx, bx) - 1, 0, coarse.shape[1] - 1)
    return gaussian_filter(coarse[np.ix_(iy, ix)], sigma=1.5)


def load(path: str | Path | None, pitch: Pitch = Pitch()) -> np.ndarray:
    """Load a saved surface if it matches the pitch grid, else fall back to `analytic`."""
    if path and Path(path).exists():
        v = np.load(path)
        if v.shape == pitch.grid().shape[:2]:
            return v
    return analytic(pitch)
