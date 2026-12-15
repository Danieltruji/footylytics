"""Touches: when a player actually plays the ball, not just stands near it.

A touch is the ball changing direction or pace at a player's feet. Each time the ball enters a
player's reach (within REACH_M, nearest player) we compare how it came in with how it went out:
  * it turned by more than TURN_DEG, or
  * its speed changed by more than SPEED_CHANGE (m/s), or
  * it stayed at his feet for at least CARRY_S (he's dribbling or holding it), or it was
    stopped, started or resting there (ball slower than SLOW coming in or going out).
A ball that runs past a player unchanged is not a touch, so it can't hand him possession.

Idea from Vidal-Codina et al. 2022 (Automatic event detection in football using tracking data,
Sports Engineering 25:18; also implemented in DataBallPy, MIT): possession is only gained when the
ball's direction or speed changes in a player's possession zone. Thresholds here were chosen on
Metrica Sports' hand-logged game 1, with our measured ball jitter (0.3 m) and player noise (0.5 m) added,
and checked on game 2, which the tuning never saw (eval/touch_grid.py; results in docs/roadmap.md).

Velocities are straight-line fits through FIT frames of ball positions just before the ball reaches the
player and just after it leaves, so frame-to-frame jitter in a detected ball doesn't read as a touch.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

REACH_M = 1.0         # metres: the ball is within a player's reach (beat 1.5 m on every Metrica check)
TURN_DEG = 45.0       # degrees the ball must turn at his feet
SPEED_CHANGE = 6.0    # m/s the ball's speed must change at his feet
CARRY_S = 0.6         # seconds at his feet that count as control even without a clear change (dribbling)
FIT = 4               # frames either side: the ball's in / out velocity is a straight-line fit through them,
                      # so a 0.3 m jitter in a detected ball doesn't read as a change of pace
TURN_MIN_SPEED = 3.0  # m/s: only judge a turn when the ball is moving at least this fast both ways
SLOW = 0.5            # m/s: a ball this slow coming in or going out has been stopped or started: a touch
LOOSE_S = 3.0         # seconds after a player's last touch that his team keeps possession (ball in flight)
GAP = 2               # frames the detector may miss the ball without ending a stretch at someone's feet


@dataclass
class Run:
    player: int
    k0: int               # first frame the ball is in his reach
    k1: int               # last frame
    touch: bool = False


def _velocity(ball: list, t: np.ndarray, shot: list, a: int, b: int, ref: int) -> np.ndarray | None:
    """Ball velocity over frames a..b: least-squares straight line through the seen positions in the
    same shot as frame `ref` (at least 3 of them), else None."""
    a, b = max(a, 0), min(b, len(ball) - 1)
    ks = [k for k in range(a, b + 1) if ball[k] is not None and shot[k] == shot[ref]]
    if len(ks) < 3:
        return None
    tt = t[ks] - t[ks].mean()
    xy = np.asarray([ball[k] for k in ks], float)
    return (tt @ (xy - xy.mean(0))) / float(tt @ tt)


def reach_runs(ball: list, pos: dict[int, np.ndarray], t: np.ndarray, shot: list | None = None) -> list[Run]:
    """Stretches of frames where the ball is within REACH_M of the same (nearest) player. Up to GAP
    frames where the detector missed the ball don't end a stretch (a dribble the camera half-sees)."""
    ids = list(pos)
    if not ids:
        return []
    shot = shot or [0] * len(ball)
    P = np.stack([pos[i] for i in ids], axis=1)                       # (F, N, 2), NaN when unseen
    runs: list[Run] = []
    cur = None
    for k, b in enumerate(ball):
        if b is None:                                                 # not seen: keep the stretch open
            if cur is not None and k - cur.k1 > GAP:
                cur = None
            continue
        who = None
        d = np.linalg.norm(P[k] - np.asarray(b, float), axis=1)
        d[np.isnan(d)] = np.inf
        j = int(np.argmin(d))
        if d[j] <= REACH_M:
            who = ids[j]
        if who is not None and cur is not None and cur.player == who and shot[k] == shot[cur.k1]:
            cur.k1 = k
        elif who is not None:
            cur = Run(who, k, k)
            runs.append(cur)
        else:
            cur = None
    return runs


def is_touch(run: Run, ball: list, t: np.ndarray, shot: list) -> bool:
    """Did the ball turn, change pace, or stay with him? (See the module docstring.)"""
    if t[run.k1] - t[run.k0] >= CARRY_S:
        return True
    vin = _velocity(ball, t, shot, run.k0 - FIT, run.k0, run.k0)
    vout = _velocity(ball, t, shot, run.k1, run.k1 + FIT, run.k1)
    if vin is None or vout is None:
        return False          # can't see how the ball came in or went out: not evidence of a touch
    sin, sout = float(np.linalg.norm(vin)), float(np.linalg.norm(vout))
    if sin < SLOW or sout < SLOW:
        return True                    # he stopped it, started it, or it is resting at his feet
    if abs(sout - sin) > SPEED_CHANGE:
        return True
    if min(sin, sout) < TURN_MIN_SPEED:
        return False
    cos = float(np.dot(vin, vout) / (sin * sout))
    return np.degrees(np.arccos(np.clip(cos, -1.0, 1.0))) > TURN_DEG


def touch_possession(frames: list[dict], pos: dict[int, np.ndarray], t: np.ndarray
                     ) -> tuple[list[int | None], list[int | None], list[Run]]:
    """Possessor per frame from touches only, the player touching the ball per frame, and the runs.

    The possessor is whoever touched the ball last; possession passes to another player only when
    he touches it. It lapses LOOSE_S after the last touch (ball out, or lost from view)."""
    ball = [f["ball"] for f in frames]
    shot = [f["shot"] for f in frames]
    runs = reach_runs(ball, pos, t, shot)
    for r in runs:
        r.touch = is_touch(r, ball, t, shot)
    poss: list[int | None] = [None] * len(frames)
    touch: list[int | None] = [None] * len(frames)
    cur, last_t, i = None, -1e9, 0
    touches = [r for r in runs if r.touch]
    for k in range(len(frames)):
        while i < len(touches) and touches[i].k0 <= k:
            cur = touches[i].player
            i += 1
        r = touches[i - 1] if i else None
        if r is not None and r.k0 <= k <= r.k1:
            touch[k], last_t = r.player, t[k]
        if cur is not None and t[k] - last_t > LOOSE_S and touch[k] is None:
            cur = None
        poss[k] = cur
    return poss, touch, runs


LINE_RMS_M = 0.5      # metres: a fly-by's ball positions all sit this close to one straight, steady path
LINE_MIN_SEEN = 8     # ball positions needed around the player (some before, some after) to call a fly-by


def fly_bys(frames: list[dict], pos: dict[int, np.ndarray], t: np.ndarray, radius: float) -> set[tuple[int, int]]:
    """(frame, player) pairs where the ball clearly ran past the player without a touch: from FIT frames
    before it came within `radius` until FIT frames after it left, the ball was seen often (LINE_MIN_SEEN,
    with at least 3 either side) and every position lies on one straight line at one steady speed
    (RMS within LINE_RMS_M) faster than TURN_MIN_SPEED. A touch bends or re-paces the ball, so it can't
    fit; a flickering or half-seen ball can't fit either, and then nothing is vetoed (no evidence).
    Used to veto proximity possession; `radius` is the possession radius, which tolerates the metre or
    so our camera can place a player off the ball."""
    ball = [f["ball"] for f in frames]
    shot = [f["shot"] for f in frames]
    global REACH_M
    keep, REACH_M = REACH_M, radius
    try:
        runs = reach_runs(ball, pos, t, shot)
    finally:
        REACH_M = keep
    out: set[tuple[int, int]] = set()
    for r in runs:
        if t[r.k1] - t[r.k0] >= CARRY_S:
            continue
        lo, hi = max(r.k0 - FIT, 0), min(r.k1 + FIT, len(ball) - 1)
        ks = [k for k in range(lo, hi + 1) if ball[k] is not None and shot[k] == shot[r.k0]]
        if len(ks) < LINE_MIN_SEEN or sum(k < r.k0 for k in ks) < 3 or sum(k > r.k1 for k in ks) < 3:
            continue
        tt = t[ks] - t[ks].mean()
        xy = np.asarray([ball[k] for k in ks], float)
        vel = (tt @ (xy - xy.mean(0))) / float(tt @ tt)
        fit = xy.mean(0) + np.outer(tt, vel)
        rms = float(np.sqrt(np.mean(np.sum((xy - fit) ** 2, axis=1))))
        if float(np.linalg.norm(vel)) >= TURN_MIN_SPEED and rms <= LINE_RMS_M:
            out.update((k, r.player) for k in range(r.k0, r.k1 + 1))
    return out
