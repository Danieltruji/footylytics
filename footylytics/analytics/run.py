"""Turn a run's tracking into the coaching numbers: possession, events and per-moment analysis.

Input: frames.json (one id per player after identity) and manifest.json.
Output:
  analytics.json  one record per calibrated frame:
      pos           smoothed pitch position per player id (raw frame, metres)
      calib         calibration quality ("good"/"low"); the metrics below are skipped on "low" frames
      poss, carrier team in possession and the player on the ball
      line_x        offside line (raw x) for the defending team, plus ids in an offside *position* ("beyond");
                    per Law 11 that is not an offence by itself: see the "offside" flag on pass events
      pressure      nearest defender to the carrier: distance (m) and closing speed (m/s)
      options       the carrier's top pass options: completion probability and value gained
      space_home    share of the pitch the home team controls (pitch control)
      shape         defending block: width x depth, back line distance from goal, players goal-side of the ball
      carrier_speed m/s
  events.json     passes, turnovers and shots (with xG) for the timeline. Passes carry "offside":
                  True if the receiver was in an offside position when the pass was played (an offence,
                  since receiving it is involvement), False if onside, None if no trusted line then

Positions jitter about a metre frame to frame (homography noise), so every player's
track is smoothed before velocities, pressure and pass options are computed. Ball
positions are noisy too; possession uses a generous radius plus hysteresis so it
does not flicker. Orientation: each frame says which way home attacks (home_attacks).
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from footylytics.analytics import offside, pass_options, pressure, touches, value
from footylytics.analytics.geometry import Pitch
from footylytics.analytics.pitch_control import pitch_control, space_share
from footylytics.analytics.xg import XGModel
from footylytics.track.tracker import interpolate_ball

SMOOTH_S = 0.4            # seconds: centred moving-average window for positions
MAX_SPEED = 9.0           # m/s cap on player velocity
POSS_RADIUS = 2.0         # metres: ball this close counts as controlled (generous: noisy ball)
POSS_HOLD_S = 0.5         # keep the last possessor this long when the ball is lost
POSS_CONFIRM = 3          # frames a new teammate must hold the ball before possession changes
CARRIER_AT_FEET = 2.5     # metres: the player on the ball is shown only while the ball is this close.
                          # Possession (the team) carries on while the ball travels; the ring doesn't.
BALL_GAP_S = 1.5          # seconds: ball gaps up to this long (same shot) are filled by straight lines (drawing only)
BALL_MAX_SPEED = 40.0     # m/s: faster than any shot (~35 m/s); a jump this fast means one end is a false ball
BALL_OFF_PITCH_M = 3.0    # metres beyond the lines a real ball can be (a ball just out, a throw-in)
BALL_ISLAND_S = 0.6       # an impossible jump is believed only if the ball then stays there this long
BALL_NOISE_M = 1.5        # metres of position noise allowed on top of the speed limit (far-side ball)
TURNOVER_CONFIRM = 5      # frames an opponent must hold the ball before it counts as a turnover
SHOT_SPEED = 12.0         # m/s average ball speed over the shot window
SHOT_WINDOW = 3           # frames the ball must keep moving fast, in a consistent direction
SHOT_MAX_DIST = 35.0      # metres from goal where a shot can start
XG_PATH = Path(__file__).resolve().parents[2] / "models" / "xg.json"
SHOT_GOAL_MARGIN = 9.0    # metres either side of the goal mouth the ball's line may cross (shots off target)


def _smooth_tracks(frames: list[dict], roles: dict[int, str] | None = None
                   ) -> tuple[dict[int, np.ndarray], dict[int, np.ndarray], np.ndarray]:
    """Per id: smoothed positions (F, 2) and velocities (F, 2), NaN where unseen. Also times (F,)."""
    t = np.array([f["t"] for f in frames])
    raw: dict[int, np.ndarray] = {}
    for k, f in enumerate(frames):
        for d in f["detections"]:
            if d["xy"] is None or (roles or {}).get(d["id"], d["role"]) == "referee":
                continue
            arr = raw.setdefault(d["id"], np.full((len(frames), 2), np.nan))
            arr[k] = d["xy"]
    dt = float(np.median(np.diff(t))) if len(t) > 1 else 0.08
    half = max(int(round(SMOOTH_S / dt / 2)), 1)
    pos, vel = {}, {}
    for i, a in raw.items():
        ok = ~np.isnan(a[:, 0])
        s = np.full_like(a, np.nan)
        for k in np.flatnonzero(ok):
            lo, hi = max(k - half, 0), min(k + half + 1, len(a))
            w = a[lo:hi][ok[lo:hi]]
            s[k] = w.mean(axis=0)
        v = np.full_like(a, np.nan)
        idx = np.flatnonzero(ok)
        if len(idx) >= 2:
            g = np.gradient(s[idx], t[idx], axis=0)
            sp = np.linalg.norm(g, axis=1, keepdims=True)
            v[idx] = g * np.minimum(1.0, MAX_SPEED / np.maximum(sp, 1e-6))
        pos[i], vel[i] = s, v
    return pos, vel, t


REF_SHARE = 0.3           # an identity whose detections say "referee" this often is the referee
GK_MIN = 5                # detections labelled goalkeeper needed to count as a keeper


def roles_of(frames: list[dict]) -> dict[int, str]:
    """Identity -> "referee" | "goalkeeper" | "player", by vote over its detections.

    The detector often calls the referee a player (and the odd defender a keeper), so a single
    detection's role isn't trusted: a meaningful referee share makes the identity the referee.
    """
    counts: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for f in frames:
        for d in f["detections"]:
            counts[d["id"]][d["role"]] += 1
    out = {}
    for i, c in counts.items():
        n = sum(c.values())
        if c["referee"] / n >= REF_SHARE:
            out[i] = "referee"
        elif c["goalkeeper"] >= GK_MIN and c["goalkeeper"] / n >= 0.25:
            out[i] = "goalkeeper"
        else:
            out[i] = "player"
    return out


def _side_of(frames: list[dict], roles: dict[int, str]) -> dict[int, str]:
    votes: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for f in frames:
        for d in f["detections"]:
            if d["side"] and roles.get(d["id"]) != "referee":
                votes[d["id"]][d["side"]] += 1
    return {i: max(v, key=v.get) for i, v in votes.items()}


def clean_ball(frames: list[dict], t: np.ndarray, pitch: Pitch = Pitch()) -> list:
    """The ball where the detector really saw it and it is physically possible; None everywhere else.

    Dropped: positions the pipeline filled in (ball_seen False), positions well off the pitch, and jumps
    no ball could make from the last trusted position (a false detection, e.g. on the advertising boards,
    or the detector flickering to a second "ball"), unless the ball then stays at the new place for
    BALL_ISLAND_S: a real relocation the detector missed the flight of."""
    out = []
    for f in frames:
        b = f["ball"]
        ok = (b is not None and f.get("ball_seen") is not False
              and abs(b[0]) <= pitch.half_l + BALL_OFF_PITCH_M and abs(b[1]) <= pitch.half_w + BALL_OFF_PITCH_M)
        out.append(b if ok else None)
    seen = [k for k, b in enumerate(out) if b is not None]

    def possible(a, b):
        dist = np.hypot(out[b][0] - out[a][0], out[b][1] - out[a][1])
        return frames[a]["shot"] == frames[b]["shot"] and dist <= BALL_MAX_SPEED * (t[b] - t[a]) + BALL_NOISE_M

    def sustained(n):          # seen[n] starts a run of possible moves lasting BALL_ISLAND_S
        for m in range(n + 1, len(seen)):
            if not possible(seen[m - 1], seen[m]):
                return False
            if t[seen[m]] - t[seen[n]] >= BALL_ISLAND_S:
                return True
        return False

    last = None
    for n, k in enumerate(seen):
        if last is None or frames[k]["shot"] != frames[last]["shot"] or possible(last, k) or sustained(n):
            last = k
        else:
            out[k] = None
    return out


def _fill_ball(frames: list[dict], t: np.ndarray, ball: list | None = None) -> list:
    """Ball positions with gaps up to BALL_GAP_S filled within each camera shot (straight lines)."""
    ball = [f["ball"] for f in frames] if ball is None else ball
    if len(t) < 2:
        return ball
    step = float(np.median(np.diff(t)))
    out, start = list(ball), 0
    for k in range(1, len(frames) + 1):
        if k == len(frames) or frames[k]["shot"] != frames[start]["shot"]:
            out[start:k] = interpolate_ball(ball[start:k], max_gap=int(BALL_GAP_S / step))
            start = k
    return out


def _possession(frames, pos, t, side_of, skip: set | None = None) -> tuple[list[int | None], list[int | None]]:
    """Possessor per frame, with hysteresis: a new holder must keep the ball for a few frames,
    longer if they are on the other team (so a ball skimming past an opponent isn't a turnover).
    Also the player actually touching the ball (nearest within POSS_RADIUS) per frame: possession
    is held POSS_HOLD_S after the ball leaves, so the touches, not possession, say when a pass was played."""
    out: list[int | None] = []
    touch: list[int | None] = []
    cur, cand, streak, last_seen = None, None, 0, -1e9
    for k, f in enumerate(frames):
        ball = None if f["ball"] is None else np.asarray(f["ball"], float)
        near = None
        if ball is not None:
            best = POSS_RADIUS
            for i, p in pos.items():
                if not np.isnan(p[k, 0]) and not (skip and (k, i) in skip):
                    d = float(np.linalg.norm(p[k] - ball))
                    if d <= best:
                        best, near = d, i
        if near is not None:
            last_seen = t[k]
            if cur is None:
                cur, cand, streak = near, None, 0
            elif near == cur:
                cand, streak = None, 0
            else:
                streak = streak + 1 if near == cand else 1
                cand = near
                need = POSS_CONFIRM if side_of.get(near) == side_of.get(cur) else TURNOVER_CONFIRM
                if streak >= need:
                    cur, cand, streak = near, None, 0
        elif t[k] - last_seen > POSS_HOLD_S:
            cur = None
        out.append(cur)
        touch.append(near)
    return out, touch


OFFSIDE_WINDOW_S = 0.25   # judge a pass's offside on the nearest trusted frame within this time of the pass
FULL_BACK_LINE = 10       # all ten outfield defenders on screen: the line is certain
BACK_LINE_MIN = 4         # otherwise at least a back four, and the camera must show the whole pitch width
                          # from the deepest of them to BEHIND_M towards goal, so nobody deeper is off camera
BEHIND_M = 20.0
LINE_HOLD_S = 0.5         # and it must hold this long either side (moments with no possession don't count)
LINE_BRIDGE_S = 1.5       # while the ball travels (nobody on it), keep a certain line up this long between
                          # two certain ends of the same attack, so it doesn't blink; never used to judge passes
DIRECTION_SURE_M = 2.0    # teams' average depths must differ by this much to trust the direction


def attack_direction(frames: list[dict], pos: dict, side_of: dict, gk: set) -> tuple[int, bool]:
    """(+1 if home attacks +x, confident?).

    The team whose outfield players sit further left on average defends the left goal: the
    defending side is usually between the attackers and its own goal. Right on 9 of 10 held-out
    clips. Keeper positions were tried and dropped: keepers are often assigned to the wrong team in
    crowded set pieces, and trusting them flipped 4 of 10 clips. When both teams pack the same box
    (a corner) their depths are nearly equal, so the direction is reported as not confident.
    """
    mean_x = {}
    for side in ("home", "away"):
        xs = [pos[i][:, 0] for i in pos if side_of.get(i) == side and i not in gk]
        if xs:
            mean_x[side] = float(np.nanmean(np.concatenate(xs)))
    if len(mean_x) < 2:
        return (int(frames[0].get("home_attacks", 1)) if frames else 1), False
    gap = mean_x["away"] - mean_x["home"]
    return (1 if gap > 0 else -1), abs(gap) >= DIRECTION_SURE_M


def _events(frames, poss, touch, side_of, pos, t, home_dir, xg: XGModel, pitch: Pitch) -> list[dict]:
    events = []
    prev, prev_k, last_touch = None, None, None
    for k, who in enumerate(poss):
        if who is not None and prev is not None and who != prev:
            kind = "pass" if side_of.get(who) == side_of.get(prev) else "turnover"
            kp = last_touch if last_touch is not None else prev_k     # the pass is played at his last touch
            a, b = pos[prev][kp], pos[who][k]
            ev = {"t": float(t[kp]), "type": kind, "from_id": prev, "to_id": who, "team": side_of.get(prev)}
            if not (np.isnan(a[0]) or np.isnan(b[0])):
                d = home_dir[kp] if side_of.get(prev) == "home" else -home_dir[kp]
                ev["length_m"] = round(float(np.linalg.norm(b - a)), 1)
                ev["forward_m"] = round(float((b[0] - a[0]) * d), 1)
            events.append(ev)
        if who is not None:
            if who != prev:
                last_touch = None
            prev, prev_k = who, k
        if prev is not None and touch[k] == prev:
            last_touch = k
    # shots: fast, sustained, consistent ball motion from within range, aimed at the goal mouth
    balls = [None if f["ball"] is None else np.asarray(f["ball"], float) for f in frames]
    last_shot = -1e9
    W = SHOT_WINDOW
    for k in range(1, len(frames) - W):
        seg = balls[k - 1:k + W]
        if any(b is None for b in seg) or poss[k - 1] is None or t[k] - last_shot < 3.0:
            continue
        if any(frames[j].get("calib_quality") == "low" for j in range(k - 1, k + W)):
            continue                                            # positions unreliable: don't guess a shot
        shooter = poss[k - 1]
        side = side_of.get(shooter)
        d = home_dir[k] if side == "home" else -home_dir[k]
        o = np.array(seg) * d                                   # oriented: the shooter attacks +x
        steps = np.diff(o, axis=0)
        span = max(t[k + W - 1] - t[k - 1], 1e-3)
        travel = o[-1] - o[0]
        if np.linalg.norm(travel) / span < SHOT_SPEED or travel[0] <= 0:
            continue
        unit = travel / np.linalg.norm(travel)
        if np.min(steps @ unit / np.maximum(np.linalg.norm(steps, axis=1), 1e-6)) < 0.8:
            continue                                            # direction jumps: detector switched objects
        start = o[0]
        if pitch.half_l - start[0] > SHOT_MAX_DIST:
            continue
        y_at_goal = start[1] + unit[1] / unit[0] * (pitch.half_l - start[0])
        # xG from where the shooter stands: steadier than a ball position that may already be in the air
        sp = pos.get(shooter)
        origin = sp[k - 1] * d if sp is not None and not np.isnan(sp[k - 1, 0]) else start
        if abs(y_at_goal) > 3.66 + SHOT_GOAL_MARGIN:
            continue
        events.append({"t": float(t[k - 1]), "type": "shot", "from_id": shooter, "to_id": None, "team": side,
                       "xg": round(float(xg.predict(origin[None], pitch)[0]), 3), "xg_model": xg.source,
                       "xy": np.round(origin * d, 2).tolist(),
                       "on_target_line": bool(abs(y_at_goal) <= 3.66)})
        last_shot = t[k]
    return sorted(events, key=lambda e: e["t"])


def _oriented(ids, here, vel, k, d):
    """Positions and velocities of `ids` at frame k, flipped so the team in possession attacks +x."""
    if not ids:
        return np.zeros((0, 2)), np.zeros((0, 2))
    return np.array([here[i] for i in ids]) * d, np.nan_to_num(np.array([vel[i][k] for i in ids])) * d


POSSESSION = "veto"       # the nearest player within POSS_RADIUS, except where the ball clearly ran past him
                          # in a straight line at a steady speed (touches.fly_bys). Metrica, unseen game 2:
                          # passes recall 86% -> 92%, precision 81% -> 88%. Also "proximity" (no veto) and
                          # "touch" (strict: only when the ball turns / changes pace within 1 m; better on clean
                          # data, but it dropped real touches on our footage: camera offsets, missed ball frames)


def _possession_and_events(frames, pos, t, side_of, home_dir, xg, pitch, mode=None):
    """Who has the ball each frame, the passes / turnovers / shots, and the ball to draw."""
    seen = clean_ball(frames, t, pitch)      # possession and events: only a ball really seen, and possible
    ball_of = _fill_ball(frames, t, seen)    # drawing and "at his feet": short gaps filled
    seen_frames = [{**f, "ball": b} for f, b in zip(frames, seen, strict=True)]
    mode = mode or POSSESSION
    if mode == "touch":
        poss, touch, _ = touches.touch_possession(seen_frames, pos, t)
    elif mode == "veto":
        skip = touches.fly_bys(seen_frames, pos, t, POSS_RADIUS)
        poss, touch = _possession(seen_frames, pos, t, side_of, skip)
    else:
        poss, touch = _possession(seen_frames, pos, t, side_of)
    return poss, _events(seen_frames, poss, touch, side_of, pos, t, home_dir, xg, pitch), ball_of


def detect_events(frames: list[dict], pitch: Pitch = Pitch(), xg: XGModel | None = None,
                  mode: str | None = None) -> list[dict]:
    """Only possession and events, exactly as `analyze` finds them (for scoring against labelled data)."""
    xg = xg or XGModel.load(XG_PATH)
    roles = roles_of(frames)
    pos, _, t = _smooth_tracks(frames, roles)
    side_of = _side_of(frames, roles)
    gk = {i for i, r in roles.items() if r == "goalkeeper"}
    hd, _ = attack_direction(frames, pos, side_of, gk)
    return _possession_and_events(frames, pos, t, side_of, np.full(len(frames), hd), xg, pitch, mode)[1]


def analyze(frames: list[dict], pitch: Pitch = Pitch(), xg: XGModel | None = None,
            image_size: tuple[int, int] = (1920, 1080)) -> tuple[list[dict], list[dict]]:
    xg = xg or XGModel.load(XG_PATH)     # fitted on StatsBomb open data (scripts/train_xg.py); prior if missing
    vsurf = value.analytic(pitch)
    roles = roles_of(frames)
    pos, vel, t = _smooth_tracks(frames, roles)
    side_of = _side_of(frames, roles)
    gk = {i for i, r in roles.items() if r == "goalkeeper"}
    hd, sure = attack_direction(frames, pos, side_of, gk)
    home_dir = np.full(len(frames), hd)
    poss, events, ball_of = _possession_and_events(frames, pos, t, side_of, home_dir, xg, pitch)
    if not sure:   # without a trusted direction, shots and forward metres can't be judged
        events = [{k: v for k, v in e.items() if k != "forward_m"} for e in events if e["type"] != "shot"]

    out = []
    for k, f in enumerate(frames):
        if f.get("homography") is None:
            continue
        here = {i: p[k] for i, p in pos.items() if not np.isnan(p[k, 0])}
        rec = {"i": f["i"], "t": f["t"], "home_attacks": int(home_dir[k]), "direction_sure": sure,
               "pos": {str(i): np.round(p, 2).tolist() for i, p in here.items()},
               "ball": None if ball_of[k] is None else np.round(ball_of[k], 2).tolist()}
        carrier = poss[k]
        att = side_of.get(carrier) if carrier is not None else None
        rec["carrier"], rec["poss"] = carrier, att
        rec["calib"] = f.get("calib_quality")
        # precise metrics only where the calibration passed the line check; positions are still shown
        if att is None or carrier not in here or f.get("calib_quality") == "low":
            out.append(rec)
            continue
        d = home_dir[k] if att == "home" else -home_dir[k]
        mates = [i for i in here if side_of.get(i) == att]
        opp = [i for i in here if side_of.get(i) and side_of.get(i) != att]
        others = [i for i in mates if i != carrier]
        Pm, Vm = _oriented(mates, here, vel, k, d)
        Po, Vo = _oriented(opp, here, vel, k, d)
        Pn, Vn = _oriented(others, here, vel, k, d)
        ball = np.asarray(ball_of[k], float) * d if ball_of[k] is not None else here[carrier] * d
        car = here[carrier] * d
        # the team keeps possession while the ball travels, but the player is "on the ball" only at their feet
        at_feet = ball_of[k] is None or float(np.linalg.norm(ball - car)) <= CARRIER_AT_FEET

        # offside line of the defending team, and attackers beyond it
        keeper_seen = any(i in gk for i in opp)
        view_x = offside.view_depth(np.asarray(f["homography"]), image_size, float(d), pitch.half_l, pitch.half_w)
        # Danny's rule: only when 100% sure. Exactly ten outfield defenders on screen (more means a duplicated
        # track), or a back four with the camera covering the full width behind the deepest of them.
        out_def = [i for i in opp if i not in gk]
        certain = len(out_def) == FULL_BACK_LINE
        if not certain and len(out_def) >= BACK_LINE_MIN:
            deepest = max(float(here[i][0] * d) for i in out_def)
            certain = offside.covers_behind(np.asarray(f["homography"]), image_size, float(d), deepest,
                                            min(deepest + BEHIND_M, pitch.half_l), pitch.half_w)
        rec["_judged"] = True
        line = (offside.sure_line_x(Po, keeper_seen, view_x, ball_x=float(ball[0]))
                if opp and sure and certain else None)
        if line is not None:
            beyond = offside.offside_attackers(Pm, line)
            rec["line_x"] = round(float(line * d), 2)
            rec["beyond"] = [i for i, b in zip(mates, beyond, strict=True) if b and i != carrier]
        # pressure on the carrier
        pr = pressure.pressure_on_ball(car, Po, Vo) if opp else None
        if pr:
            rec["pressure"] = {"id": opp[pr["defender_index"]], "dist": round(pr["distance_m"], 1),
                               "closing": round(pr["closing_mps"], 1)}
        # pass options
        if others and opp:
            heading = np.nan_to_num(vel[carrier][k]) * d
            opts = pass_options.rank_options(car, Pn, Vn, list(range(len(others))), Po, Vo, vsurf, pitch, top=None,
                                             heading=heading)
            if not sure:   # value gained and forward progress depend on the attack direction: don't report them
                opts = [{k: v for k, v in o.items() if k not in ("value_gain", "expected_gain", "forward_m")}
                        for o in opts]
            rec["options"] = [{**o, "to": others[o["to"]]} for o in opts[:3]]
        # space: pitch control, reported as the home team's share
        if mates and opp:
            p_att, _, _ = pitch_control(Pm, Vm, Po, Vo, pitch)
            share = space_share(p_att)
            rec["space_home"] = round(share if att == "home" else 1 - share, 3)
        # defensive shape (outfield players of the defending team)
        out_def = [i for i in opp if i not in gk]
        if len(out_def) >= 4 and sure:
            q, _ = _oriented(out_def, here, vel, k, d)
            rec["shape"] = {"width": round(float(np.ptp(q[:, 1])), 1), "depth": round(float(np.ptp(q[:, 0])), 1),
                            "line_from_goal": round(float(pitch.half_l - q[:, 0].max()), 1),
                            "goal_side": int((q[:, 0] > ball[0]).sum())}
        v = vel[carrier][k]
        if not np.isnan(v[0]):
            rec["carrier_speed"] = round(float(np.linalg.norm(v)), 1)
        if not at_feet:                  # ball in flight: no ring, no options or pressure on a player without it
            rec["carrier"] = None
            for key in ("pressure", "options", "carrier_speed"):
                rec.pop(key, None)
        out.append(rec)
    # Law 11: offside is judged at the moment a teammate plays the ball. A pass whose receiver was
    # in an offside position at that moment, and who then receives it (involvement), is an offside offence.
    # Standing beyond the line at other times is not an offence and is never labelled one.
    # keep a line only where it is certain for LINE_HOLD_S either side: no line that flickers in and out
    judged = [r.pop("_judged", False) for r in out]
    certain = [r.get("line_x") is not None for r in out]
    ts = [r["t"] for r in out]
    for k, r in enumerate(out):
        if not certain[k]:
            continue
        j0, j1 = k, k
        while j0 > 0 and ts[k] - ts[j0 - 1] <= LINE_HOLD_S:
            j0 -= 1
        while j1 + 1 < len(out) and ts[j1 + 1] - ts[k] <= LINE_HOLD_S:
            j1 += 1
        if not all(c for c, j in zip(certain[j0:j1 + 1], judged[j0:j1 + 1], strict=True) if j):
            r.pop("line_x", None)
            r.pop("beyond", None)
    # bridge short possession gaps between two certain lines of the same attack
    k = 0
    while k < len(out):
        if out[k].get("line_x") is not None:
            k += 1
            continue
        j = k
        while j < len(out) and out[j].get("line_x") is None:
            j += 1
        a, b = (out[k - 1] if k > 0 else None), (out[j] if j < len(out) else None)
        gap = out[k:j]
        if (a and b and a.get("poss") and a.get("poss") == b.get("poss")
                and b["t"] - a["t"] <= LINE_BRIDGE_S and not any(judged[k:j])):
            for r in gap:
                w = (r["t"] - a["t"]) / max(b["t"] - a["t"], 1e-6)
                r["line_x"] = round(a["line_x"] + (b["line_x"] - a["line_x"]) * w, 2)
                r["line_bridged"] = True
        k = j
    lined = [r for r in out if r.get("line_x") is not None and not r.get("line_bridged")]
    for e in events:
        if e["type"] != "pass":
            continue
        # the pass frame itself, else the nearest frame with a trusted line within OFFSIDE_WINDOW_S
        near = [r for r in lined if abs(r["t"] - e["t"]) <= OFFSIDE_WINDOW_S and r.get("poss") == e["team"]]
        if not near:
            e["offside"] = None                     # no trusted line around the moment of the pass
            continue
        r = min(near, key=lambda r: abs(r["t"] - e["t"]))
        e["offside"] = e["to_id"] in r.get("beyond", [])
        e["offside_judged_at"] = r["t"]
    return out, events


def analyze_run(folder: str | Path) -> dict:
    folder = Path(folder)
    frames = json.loads((folder / "frames.json").read_text())
    m = json.loads((folder / "manifest.json").read_text())
    pitch = Pitch(*m.get("pitch", [105.0, 68.0]))
    recs, events = analyze(frames, pitch, image_size=(m.get("width", 1920), m.get("height", 1080)))
    (folder / "analytics.json").write_text(json.dumps(recs, separators=(",", ":")))
    (folder / "events.json").write_text(json.dumps(events, separators=(",", ":")))
    kinds = defaultdict(int)
    for e in events:
        kinds[e["type"]] += 1
    return {"frames": len(recs), "with_possession": sum(r.get("poss") is not None for r in recs),
            "events": dict(kinds), "home_attacks": recs[0].get("home_attacks") if recs else None}
