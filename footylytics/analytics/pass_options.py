"""Pass options: for each teammate, how likely a pass is to arrive and what it would gain.

Model (deliberately simple and explainable):
* The ball travels along the straight lane at BALL_SPEED.
* At sample points along the lane, each defender's earliest arrival time
  (pitch-control physics) is compared with the ball's arrival there. A defender
  who can get there first intercepts with logistic confidence.
* At the target, the receiver must win the race against the nearest defender.
* P(complete) = P(no interception along the lane) x P(receiver wins at target).
* Value gained = space value at the target minus at the carrier (xThreat-like units).

Which pass is likely ("share"): completion alone answers "which pass would work", not "which
pass will he play". Each option's completion chance is weighted by how the play is set up:
* direction: passes along the way the carrier is moving are likelier than passes behind him
  (his movement stands in for where he faces; we can't see body orientation). The weight
  sharpens with his speed and is flat when he is standing still.
* length: shorter passes are played more often than long ones.
* runs: a teammate on the move is a likelier target than one standing still.
* forward: a mild preference for passes that gain ground.
The weights are normalised over the teammates in range, so "share" is the model's chance
that this teammate gets the next pass. Constants are set by reasoning, not fitted
(eval/passes.py has only ~50 detected passes, too few to fit without memorising them).

Measured (roadmap, 2026-12-13): only direction clearly helped (receiver ranked first in 8 of 16
Bundesliga passes, random about 2), so length, runs and forward progress are switched off.
Not shown on screen: about half right is too unreliable to label every pass. The model
stays in the analytics for later use.
"""
from __future__ import annotations

import numpy as np

from .pitch_control import CONTROL_SCALE, MAX_SPEED, REACTION_S

BALL_SPEED = 15.0     # m/s, a firm ground pass
MAX_RANGE = 40.0      # metres: longer passes are not listed as options
MIN_RANGE = 3.0
LANE_SAMPLES = 12
REACH = 1.0           # metres a player covers with a leg or a step, without running

DIR_KAPPA_PER_MPS = 0.6   # how sharply direction matters per m/s of carrier speed
DIR_KAPPA_MAX = 2.5       # ...capped (a sprinting player can still pass sideways)
DIR_MIN_SPEED = 0.8       # m/s: slower than this, his direction tells us nothing
LEN_SCALE_M = float("inf")  # off (measured no help); 20 m was tried: pass length at which the weight is 1/e
RUN_BONUS = 0.0             # off (measured no help); 0.5 was tried: a running teammate 1.5x as likely
FWD_PER_10M = 0.0           # off (measured no help); 0.1 was tried: e^0.1 per 10 m of forward progress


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


def direction_weight(pass_vec, heading) -> float:
    """1 for a pass straight along the carrier's movement, smaller for passes off it or behind him."""
    h = np.nan_to_num(np.asarray(heading, float)) if heading is not None else np.zeros(2)
    speed = float(np.linalg.norm(h))
    if speed < DIR_MIN_SPEED:
        return 1.0
    v = np.asarray(pass_vec, float)
    cos = float(v @ h / (np.linalg.norm(v) * speed + 1e-9))
    kappa = min(speed * DIR_KAPPA_PER_MPS, DIR_KAPPA_MAX)
    return float(np.exp(kappa * (cos - 1.0)))


def rank_options(carrier, mates, mates_vel, mate_ids, def_pos, def_vel, value, pitch, top: int | None = 3,
                 heading=None):
    """Options for the carrier (oriented frame), likeliest pass first ("share").

    heading: the carrier's velocity (m/s, oriented), standing in for where he faces.
    """
    carrier = np.asarray(carrier, float)
    v0 = value_at(carrier, value, pitch)
    out = []
    for q, qv, pid in zip(np.asarray(mates, float), mates_vel, mate_ids, strict=True):
        dist = float(np.linalg.norm(q - carrier))
        if not (MIN_RANGE <= dist <= MAX_RANGE):
            continue
        p = completion_probability(carrier, q, qv, def_pos, def_vel)
        gain = value_at(q, value, pitch) - v0
        fwd = float(q[0] - carrier[0])
        run = float(np.linalg.norm(np.nan_to_num(np.asarray(qv, float))))
        w_dir = direction_weight(q - carrier, heading)
        weight = (p * w_dir * np.exp(-dist / LEN_SCALE_M) * (1 + RUN_BONUS * min(run, 6.0) / 6.0)
                  * np.exp(FWD_PER_10M * fwd / 10.0))
        out.append({
            "to": pid,
            "p_complete": round(p, 3),
            "length_m": round(dist, 1),
            "forward_m": round(fwd, 1),
            "value_gain": round(gain, 4),
            "expected_gain": round(p * gain, 4),
            "direction": round(w_dir, 3),
            "_w": weight,
        })
    total = sum(o["_w"] for o in out)
    for o in out:
        o["share"] = round(o.pop("_w") / total, 3) if total > 0 else 0.0
    out.sort(key=lambda o: (o["share"], o["p_complete"]), reverse=True)
    return out[:top] if top else out
