"""Pitch control: which team can reach each spot first, and how sure that control is.

A simplified Spearman (2018) model:
every player first keeps moving on their current velocity for a reaction time,
then runs straight to the cell at a capped speed. The team with the earlier
arrival controls the cell; the arrival-time gap sets the confidence via a
logistic curve.
"""
from __future__ import annotations

import numpy as np

from .geometry import Pitch

REACTION_S = 0.7      # seconds before a player can change direction
MAX_SPEED = 5.0       # m/s, Spearman's default
CONTROL_SCALE = 0.35  # seconds: logistic spread of the arrival-time difference


def arrival_times(pos: np.ndarray, vel: np.ndarray, grid: np.ndarray) -> np.ndarray:
    """Seconds for each player to reach each grid cell. pos/vel (N, 2), grid (ny, nx, 2) -> (N, ny, nx)."""
    vel = np.nan_to_num(np.asarray(vel, dtype=float))
    p_react = np.asarray(pos, dtype=float) + vel * REACTION_S
    d = np.linalg.norm(grid[None] - p_react[:, None, None, :], axis=-1)
    return REACTION_S + d / MAX_SPEED


def pitch_control(att_pos, att_vel, def_pos, def_vel, pitch: Pitch = Pitch()):
    """Returns (P_attack (ny, nx), owner index among attackers (ny, nx), T_att (Na, ny, nx))."""
    grid = pitch.grid()
    ta = arrival_times(att_pos, att_vel, grid)
    td = arrival_times(def_pos, def_vel, grid)
    p_att = 1.0 / (1.0 + np.exp(-(td.min(axis=0) - ta.min(axis=0)) / CONTROL_SCALE))
    return p_att, ta.argmin(axis=0), ta


def space_share(p_att: np.ndarray) -> float:
    """Fraction of the pitch the attacking team controls (0..1)."""
    return float(p_att.mean())
