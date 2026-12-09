"""Offside line: the second-last defender (or the ball, if further forward).

Frames must be oriented so the attacking team plays towards +x. Per Law 11 the
line is the further-forward (towards the defending goal) of the ball and the
second-last opponent; the goalkeeper usually counts as the last.
"""
from __future__ import annotations

import numpy as np


def offside_line_x(def_pos: np.ndarray, ball_x: float | None = None) -> float | None:
    """x of the offside line in an oriented frame. Needs at least 2 defenders."""
    xs = np.sort(np.asarray(def_pos, dtype=float)[:, 0])
    xs = xs[~np.isnan(xs)]
    if len(xs) < 2:
        return None
    line = float(xs[-2])  # second-last defender (deepest two are the highest x)
    if ball_x is not None and not np.isnan(ball_x):
        line = max(line, float(ball_x))
    return max(line, 0.0)  # no offside in your own half


def offside_attackers(att_pos: np.ndarray, line_x: float | None, tolerance: float = 0.0) -> np.ndarray:
    """Boolean mask of attackers beyond the line (in offside position)."""
    att = np.asarray(att_pos, dtype=float)
    if line_x is None:
        return np.zeros(len(att), dtype=bool)
    return att[:, 0] > line_x + tolerance
