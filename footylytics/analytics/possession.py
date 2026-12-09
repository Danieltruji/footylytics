"""Possession and simple events from tracking: who has the ball, passes, shots.

Heuristic, good enough for a timeline (PRD non-goal: full event data).
* Possession: the nearest player within CONTROL_RADIUS of the ball.
* Pass: possession moves between two players of the same team.
* Turnover: possession moves to the other team.
* Shot: the ball leaves the last possessor fast, towards goal, ending near the goal line.
"""
from __future__ import annotations

import numpy as np

CONTROL_RADIUS = 1.8   # metres
SHOT_SPEED = 12.0      # m/s


def possessor(ball, pos, ids) -> int | None:
    """id of the player controlling the ball at one frame, or None."""
    if ball is None or np.isnan(ball).any() or len(pos) == 0:
        return None
    d = np.linalg.norm(np.asarray(pos, float) - np.asarray(ball, float), axis=1)
    i = int(np.nanargmin(d))
    return ids[i] if d[i] <= CONTROL_RADIUS else None


def detect_events(frames: list[dict], team_of: dict, fps: float, goal_x: dict[str, float] | None = None):
    """frames: [{"t": seconds, "ball": [x, y] | None, "players": {id: [x, y]}}] in raw pitch coordinates.

    team_of: id -> "home"/"away". goal_x: side -> x of the goal that side attacks.
    Returns a list of {"t", "type", "from", "to", "team"} events.
    """
    events, last, last_t = [], None, None
    for k, f in enumerate(frames):
        ids = list(f["players"])
        pos = np.array([f["players"][i] for i in ids]) if ids else np.empty((0, 2))
        ball = None if f["ball"] is None else np.asarray(f["ball"], float)
        who = possessor(ball, pos, ids)
        if who is not None and who != last:
            if last is not None:
                same = team_of.get(who) == team_of.get(last)
                events.append({"t": last_t, "type": "pass" if same else "turnover",
                               "from": last, "to": who, "team": team_of.get(last)})
            last = who
        if who is not None:
            last_t = f["t"]
        # shot: fast ball heading at a goal after leaving the possessor
        if goal_x and last is not None and ball is not None and k > 0 and frames[k - 1]["ball"] is not None:
            prev = np.asarray(frames[k - 1]["ball"], float)
            vel = (ball - prev) * fps
            gx = goal_x.get(team_of.get(last, ""), None)
            if gx is not None and np.linalg.norm(vel) > SHOT_SPEED and np.sign(vel[0]) == np.sign(gx) \
                    and abs(gx - ball[0]) < 25 and abs(ball[1]) < 20:
                if not events or events[-1]["type"] != "shot" or f["t"] - events[-1]["t"] > 2:
                    events.append({"t": f["t"], "type": "shot", "from": last, "to": None,
                                   "team": team_of.get(last), "xy": prev.tolist()})
    return events
