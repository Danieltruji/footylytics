"""Pass options: for each teammate, how likely a pass is to arrive and what it would gain.

Model (deliberately simple and explainable):
* The ball travels along the straight lane at BALL_SPEED.
* At sample points along the lane, each defender's earliest arrival time
  (pitch-control physics) is compared with the ball's arrival there. A defender
  who can get there first intercepts with logistic confidence.
* At the target, the receiver must win the race against the nearest defender.
* P(complete) = P(no interception along the lane) x P(receiver wins at target).
* Value gained = space value at the target minus at the carrier (xThreat-like units).
"""
from __future__ import annotations

import numpy as np

from .pitch_control import CONTROL_SCALE, MAX_SPEED, REACTION_S

BALL_SPEED = 15.0     # m/s, a firm ground pass
MAX_RANGE = 40.0      # metres: longer passes are not listed as options
MIN_RANGE = 3.0
LANE_SAMPLES = 12
REACH = 1.0           # metres a player covers with a leg or a step, without running


def _arrival(pos, vel, pts):
    """Arrival time of each player (N) at each point (M) -> (N, M).

    Points within REACH of where a player stands are his already (t = 0): a defender
    standing in the lane does not need to react to block it.
    """
    pos = np.asarray(pos, dtype=float)
    here = np.linalg.norm(pos[:, None, :] - pts[None, :, :], axis=-1)
    p = pos + np.nan_to_num(np.asarray(vel, dtype=float)) * REACTION_S
    run = REACTION_S + np.maximum(np.linalg.norm(p[:, None, :] - pts[None, :, :], axis=-1) - REACH, 0) / MAX_SPEED
    return np.where(here <= REACH, 0.0, run)


def completion_probability(carrier, receiver, receiver_vel, def_pos, def_vel) -> float:
    carrier, receiver = np.asarray(carrier, float), np.asarray(receiver, float)
    dist = float(np.linalg.norm(receiver - carrier))
    if len(def_pos) == 0:
        return 1.0
    t = np.linspace(0.1, 0.9, LANE_SAMPLES)
    pts = carrier + t[:, None] * (receiver - carrier)
    t_ball = t * dist / BALL_SPEED
    t_def = _arrival(def_pos, def_vel, pts).min(axis=0)
    p_int = 1.0 / (1.0 + np.exp(-(t_ball - t_def) / CONTROL_SCALE))
    # neighbouring samples are correlated; use the worst point plus a mild penalty for the rest
    p_safe_lane = (1 - p_int.max()) * np.prod(1 - 0.15 * p_int)
    t_rec = _arrival(receiver[None], np.asarray(receiver_vel, float)[None], receiver[None])[0, 0]
    t_def_target = _arrival(def_pos, def_vel, receiver[None]).min()
    p_receive = 1.0 / (1.0 + np.exp(-(t_def_target - t_rec) / CONTROL_SCALE))
    return float(np.clip(p_safe_lane * p_receive, 0, 1))


def value_at(xy, value: np.ndarray, pitch) -> float:
    ix = int(np.clip((xy[0] + pitch.half_l) // pitch.cell, 0, value.shape[1] - 1))
    iy = int(np.clip((xy[1] + pitch.half_w) // pitch.cell, 0, value.shape[0] - 1))
    return float(value[iy, ix])


def rank_options(carrier, mates, mates_vel, mate_ids, def_pos, def_vel, value, pitch, top: int | None = 3):
    """Ranked options for the carrier (oriented frame). Returns a list of dicts, best expected gain first."""
    carrier = np.asarray(carrier, float)
    v0 = value_at(carrier, value, pitch)
    out = []
    for q, qv, pid in zip(np.asarray(mates, float), mates_vel, mate_ids, strict=True):
        dist = float(np.linalg.norm(q - carrier))
        if not (MIN_RANGE <= dist <= MAX_RANGE):
            continue
        p = completion_probability(carrier, q, qv, def_pos, def_vel)
        gain = value_at(q, value, pitch) - v0
        out.append({
            "to": pid,
            "p_complete": round(p, 3),
            "length_m": round(dist, 1),
            "forward_m": round(float(q[0] - carrier[0]), 1),
            "value_gain": round(gain, 4),
            "expected_gain": round(p * gain, 4),
        })
    out.sort(key=lambda o: (o["expected_gain"], o["p_complete"]), reverse=True)
    return out[:top] if top else out
