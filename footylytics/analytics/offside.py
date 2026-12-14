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


LINE_MARGIN_M = 5.0   # the camera must show this much pitch beyond the deepest defender to trust the line


def view_depth(H: np.ndarray, image_size: tuple[int, int], direction: float, pitch_half_l: float = 52.5,
               pitch_half_w: float = 34.0) -> float | None:
    """How far towards the defending goal (oriented +x) the camera shows the pitch, in metres.

    Samples a grid of image points, maps them onto the pitch, keeps those that land on it,
    and returns the largest oriented x. None if no sample lands on the pitch.
    """
    w, h = image_size
    gx, gy = np.meshgrid(np.linspace(0, w - 1, 13), np.linspace(0, h - 1, 9))
    px = np.c_[gx.ravel(), gy.ravel(), np.ones(gx.size)] @ np.asarray(H, float).T
    ok = np.abs(px[:, 2]) > 1e-9
    xy = px[ok, :2] / px[ok, 2:3]
    on = (np.abs(xy[:, 0]) <= pitch_half_l) & (np.abs(xy[:, 1]) <= pitch_half_w)
    if not on.any():
        return None
    return float((xy[on, 0] * direction).max())


def covers_behind(H: np.ndarray, image_size: tuple[int, int], direction: float, x_from: float, x_to: float,
                  pitch_half_w: float = 34.0) -> bool:
    """Does the camera show the whole pitch width between x_from and x_to (oriented metres)?

    Then no defender can be standing there off camera. H maps image -> pitch; points are
    mapped back into the image and must all land inside it.
    """
    from footylytics.calib.verify import to_image

    w, h = image_size
    xs = np.linspace(x_from, x_to, 6) * direction
    ys = np.linspace(-pitch_half_w, pitch_half_w, 7)
    pts = np.array([[x, y, 1.0] for x in xs for y in ys]) @ to_image(np.asarray(H, float)).T
    if (pts[:, 2] <= 1e-9).any():
        return False
    px = pts[:, :2] / pts[:, 2:3]
    return bool(((px[:, 0] >= 0) & (px[:, 0] < w) & (px[:, 1] >= 0) & (px[:, 1] < h)).all())


def sure_line_x(defenders: np.ndarray, keeper_seen: bool, view_x: float | None,
                ball_x: float | None = None) -> float | None:
    """The offside line only when the last defender is certainly in view, else None.

    Keeper in view: the second-last visible defender (the usual rule). Keeper not in view: he is
    assumed to be behind his defenders, so the line is the deepest visible outfield player, but
    only if the camera shows LINE_MARGIN_M of pitch beyond him, so no defender can be hiding
    deeper off camera. defenders: oriented positions, keeper included when seen.
    """
    xs = np.asarray(defenders, dtype=float)
    if xs.size == 0:
        return None
    xs = np.sort(xs[:, 0][~np.isnan(xs[:, 0])])
    if keeper_seen:
        line = float(xs[-2]) if len(xs) >= 2 else None
    else:
        line = float(xs[-1]) if len(xs) >= 1 and view_x is not None and view_x >= xs[-1] + LINE_MARGIN_M else None
    if line is None:
        return None
    if ball_x is not None and not np.isnan(ball_x):
        line = max(line, float(ball_x))
    return max(line, 0.0)  # no offside in your own half


def offside_attackers(att_pos: np.ndarray, line_x: float | None, tolerance: float = 0.0) -> np.ndarray:
    """Boolean mask of attackers beyond the line (in offside position)."""
    att = np.asarray(att_pos, dtype=float)
    if line_x is None:
        return np.zeros(len(att), dtype=bool)
    return att[:, 0] > line_x + tolerance
