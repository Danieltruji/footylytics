"""Credit pressing for the decisions it forces, not just tackles won.

Ported from the prototype. We compare the carrier's passing lanes at the start
and end of a press. A lane is open if a teammate is in range and no defender
stands near the line between them. The presser gets credit for lanes that
close because *he* moved into them, plus closing speed and room taken.
All inputs are oriented frames with the team on the ball attacking +x.
"""
from __future__ import annotations

import numpy as np

from .geometry import Pitch, seg_dist
from .pitch_control import pitch_control

LANE_RANGE = 35.0   # metres: longer passes are not counted as options
LANE_BLOCK = 2.0    # metres: a defender this close to the lane blocks it


def lanes(carrier, mates, defenders) -> list[tuple[bool, bool, int]]:
    """For each teammate: (in range, blocked, index of the first blocking defender or -1)."""
    carrier = np.asarray(carrier, float)
    defenders = np.asarray(defenders, float)
    out = []
    for q in np.asarray(mates, float):
        dist = np.linalg.norm(q - carrier)
        if dist > LANE_RANGE or dist < 3:
            out.append((False, False, -1))
            continue
        d, t = seg_dist(defenders, carrier, q)
        blockers = np.flatnonzero((t > 0.08) & (t < 0.92) & (d < LANE_BLOCK))
        out.append((True, len(blockers) > 0, int(blockers[0]) if len(blockers) else -1))
    return out


def _snapshot(carrier_row, presser_row, att_pos, att_vel, def_pos, def_vel, pitch):
    mates = np.delete(np.asarray(att_pos, float), carrier_row, axis=0)
    c, p = np.asarray(att_pos[carrier_row], float), np.asarray(def_pos[presser_row], float)
    L = lanes(c, mates, def_pos)
    p_att, _, _ = pitch_control(att_pos, att_vel, def_pos, def_vel, pitch)
    near = np.linalg.norm(pitch.grid() - c, axis=-1) < 5
    gap = float(np.linalg.norm(c - p))
    v = np.nan_to_num(np.asarray(def_vel[presser_row], float))
    return {
        "open": sum(1 for r, b, _ in L if r and not b),
        "blocked_by_presser": {k for k, (r, b, who) in enumerate(L) if r and b and who == presser_row},
        "room": float(p_att[near].mean()),
        "gap": gap,
        "closing": float(v @ ((c - p) / max(gap, 1e-6))),
    }


def score_press(carrier_row, presser_row, start: dict, end: dict, pitch: Pitch = Pitch()) -> dict:
    """start/end: {"att_pos", "att_vel", "def_pos", "def_vel"} oriented arrays."""
    s = _snapshot(carrier_row, presser_row, **start, pitch=pitch)
    e = _snapshot(carrier_row, presser_row, **end, pitch=pitch)
    return {
        "options_before": s["open"],
        "options_after": e["open"],
        "options_removed": s["open"] - e["open"],
        "lanes_cut_by_presser": len(e["blocked_by_presser"] - s["blocked_by_presser"]),
        "room_taken": s["room"] - e["room"],
        "closing_speed": s["closing"],
        "gap_closed": s["gap"] - e["gap"],
    }


def flag(value) -> bool:
    """NaN-safe boolean (the prototype's bool(NaN) == True bug)."""
    try:
        return bool(value) and not (isinstance(value, float) and np.isnan(value))
    except (TypeError, ValueError):
        return False


def beaten(by_possession, by_movement) -> bool:
    """Fixed: the prototype only NaN-checked the first field, so a missing second field counted as True."""
    return flag(by_possession) or flag(by_movement)


def press_impact(m: dict, force_backward=False, stopped_danger=False, reduced_danger=False,
                 was_beaten=False) -> float:
    """One number per press: decisions forced, roughly 0..10."""
    score = (1.5 * max(m["lanes_cut_by_presser"], 0) + 0.5 * max(m["options_removed"], 0)
             + 4.0 * max(m["room_taken"], 0) + 0.5 * min(max(m["closing_speed"], 0), 6)
             + 2.0 * flag(force_backward) + 2.0 * flag(stopped_danger) + 1.0 * flag(reduced_danger)
             - 1.5 * flag(was_beaten))
    return max(score, 0.0)
