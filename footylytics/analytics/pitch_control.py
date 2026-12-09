"""Pitch control: which team can reach each spot first, and how sure that control is.

A simplified Spearman (2018) model, ported from the Off-Ball Lab prototype:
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


def owned_value(p_att: np.ndarray, owner: np.ndarray, value: np.ndarray, n_att: int) -> np.ndarray:
    """Valuable space controlled by each attacker: sum of P_attack * value over the cells they reach first."""
    w = p_att * value
    return np.bincount(owner.ravel(), weights=w.ravel(), minlength=n_att)


def space_share(p_att: np.ndarray) -> float:
    """Fraction of the pitch the attacking team controls (0..1)."""
    return float(p_att.mean())


def voronoi_owner(home_pos: np.ndarray, away_pos: np.ndarray, pitch: Pitch = Pitch()) -> np.ndarray:
    """Nearest-player ownership per cell for the minimap: +1 home, -1 away. Shape (ny, nx)."""
    grid = pitch.grid()
    dh = np.linalg.norm(grid[None] - np.asarray(home_pos)[:, None, None, :], axis=-1).min(axis=0)
    da = np.linalg.norm(grid[None] - np.asarray(away_pos)[:, None, None, :], axis=-1).min(axis=0)
    return np.where(dh <= da, 1, -1)
