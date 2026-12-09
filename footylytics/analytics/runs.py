"""Credit off-ball runs for the space they open, including space for teammates.

Ported from the prototype. For a run (start frame -> end frame) we build a
"ghost" version of the end frame:
  * the runner never ran (he stays at his start position, standing), and
  * any defender who followed him gives back the part of his movement that
    tracked the runner (weighted by direction, distance and amount), after
    removing movement shared by the whole defensive block.
Space for teammates = valuable space they control in reality minus in the ghost,
with the runner removed from both worlds so only the dragged defenders differ.

All inputs are oriented frames (attacking team -> +x), arrays in metres.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .geometry import Pitch
from .pitch_control import owned_value, pitch_control

FOLLOW_RADIUS = 12.0   # metres: how far a defender can be and still be "following"
MIN_DEF_MOVE = 1.5     # metres: defenders who barely moved cannot have followed


def defender_follow_weights(r_disp, r_start, d_start, d_disp) -> np.ndarray:
    """How much of each defender's movement was spent following the runner (0..1)."""
    r_disp = np.asarray(r_disp, float)
    d_disp = np.asarray(d_disp, float)
    r_len = np.linalg.norm(r_disp)
    d_len = np.linalg.norm(d_disp, axis=1)
    if r_len < 1e-6:
        return np.zeros(len(d_disp))
    cos = (d_disp @ r_disp) / (np.maximum(d_len, 1e-6) * r_len)
    near = np.exp(-np.linalg.norm(np.asarray(d_start, float) - r_start, axis=1) / FOLLOW_RADIUS)
    amount = np.clip(d_len / r_len, 0, 1)
    w = np.clip(cos, 0, 1) * near * amount
    w[d_len < MIN_DEF_MOVE] = 0
    return w


@dataclass
class Ghost:
    weights: np.ndarray        # follow weight per defender
    def_pos: np.ndarray        # ghost defender positions at the end frame
    def_vel: np.ndarray        # ghost defender velocities at the end frame


def ghost_defenders(runner_start, runner_end, def_start, def_end, def_vel_end) -> Ghost:
    """The single ghost construction (the prototype duplicated this in export.py)."""
    def_start, def_end = np.asarray(def_start, float), np.asarray(def_end, float)
    d_disp = def_end - def_start
    block = np.median(d_disp, axis=0)          # shift of the whole block, not caused by the runner
    d_rel = d_disp - block
    r_rel = (np.asarray(runner_end, float) - runner_start) - block
    w = defender_follow_weights(r_rel, runner_start, def_start, d_rel)
    return Ghost(w, def_end - w[:, None] * d_rel, np.nan_to_num(np.asarray(def_vel_end, float)) * (1 - w[:, None]))


def score_run(runner_idx: int, att_start, att_end, att_vel_end, def_start, def_end, def_vel_end,
              value: np.ndarray, pitch: Pitch = Pitch()) -> dict:
    """Metrics for one run. att_* include the runner at row runner_idx."""
    att_start, att_end = np.asarray(att_start, float), np.asarray(att_end, float)
    att_vel_end = np.nan_to_num(np.asarray(att_vel_end, float))
    g = ghost_defenders(att_start[runner_idx], att_end[runner_idx], def_start, def_end, def_vel_end)

    # 1) space for teammates: runner removed in both worlds
    mates = np.arange(len(att_end)) != runner_idx
    p_r, own_r, _ = pitch_control(att_end[mates], att_vel_end[mates], def_end, def_vel_end, pitch)
    p_g, own_g, _ = pitch_control(att_end[mates], att_vel_end[mates], g.def_pos, g.def_vel, pitch)
    n = int(mates.sum())
    gain = owned_value(p_r, own_r, value, n) - owned_value(p_g, own_g, value, n)

    # 2) whole team: real world vs ghost (runner back at his start, standing)
    att_g, vel_g = att_end.copy(), att_vel_end.copy()
    att_g[runner_idx], vel_g[runner_idx] = att_start[runner_idx], 0.0
    p_real, own_real, _ = pitch_control(att_end, att_vel_end, def_end, def_vel_end, pitch)
    p_ghost, own_ghost, _ = pitch_control(att_g, vel_g, g.def_pos, g.def_vel, pitch)
    v_real = owned_value(p_real, own_real, value, len(att_end))
    v_ghost = owned_value(p_ghost, own_ghost, value, len(att_end))

    mate_rows = np.flatnonzero(mates)
    best = int(np.argmax(gain)) if n else None   # fixed: prototype's `best is not None` was always true
    return {
        "distance": float(np.linalg.norm(att_end[runner_idx] - att_start[runner_idx])),
        "space_for_teammates": float(gain.sum() * 100),    # x100 so numbers read nicely
        "space_for_self": float((v_real[runner_idx] - v_ghost[runner_idx]) * 100),
        "team_space_total": float((v_real.sum() - v_ghost.sum()) * 100),
        "defenders_pulled": float(g.weights.sum()),
        "top_beneficiary_row": int(mate_rows[best]) if best is not None else None,
        "top_beneficiary_gain": float(gain[best] * 100) if best is not None else 0.0,
        "follow_weights": g.weights,
        "ghost_def_pos": g.def_pos,
        "gain_grid": (p_r - p_g) * value * 100,
    }
