"""A touch is the ball changing direction or pace at a player's feet (footylytics.analytics.touches)."""
import numpy as np

from footylytics.analytics import run as run_mod
from footylytics.analytics import touches
from footylytics.analytics.run import analyze

DT = 0.08
H = np.eye(3).tolist()


def frames_for(ball_path):
    return [{"i": k, "t": round(k * DT, 3), "shot": 0, "ball": b} for k, b in enumerate(ball_path)]


def one_player(x, y, n):
    return {7: np.tile([x, y], (n, 1)).astype(float)}


def run_of(ball_path, player=(10.0, 0.0)):
    f = frames_for(ball_path)
    t = np.array([x["t"] for x in f])
    _, _, runs = touches.touch_possession(f, one_player(*player, len(f)), t)
    assert len(runs) == 1, runs
    return runs[0]


def test_ball_running_straight_past_a_player_is_not_a_touch():
    path = [[2.0 + 0.6 * k, 0.3] for k in range(30)]          # 7.5 m/s, passes 0.3 m from his feet
    assert not run_of(path).touch


def test_ball_turned_at_his_feet_is_a_touch():
    path = [[2.0 + 0.8 * k, 0.0] for k in range(10)]          # comes in along x at 10 m/s ...
    path += [[path[-1][0], 0.8 * (k + 1)] for k in range(15)]  # ... and leaves along y: a 90 degree turn
    assert run_of(path).touch


def test_ball_stopped_at_his_feet_is_a_touch():
    path = [[2.0 + 0.8 * k, 0.0] for k in range(10)] + [[9.8, 0.0]] * 20   # trapped and kept
    assert run_of(path).touch


def _rolling_past_frames():
    def p(i, x, y, side="home", role="player"):
        return {"id": i, "role": role, "side": side, "box": [0, 0, 10, 40], "xy": [x, y], "conf": 1.0}

    people = [p(1, -50, 0, role="goalkeeper"), p(2, 10, 0), p(4, 16, 0.3), p(3, 24, -6),
              p(11, 50, 0, "away", "goalkeeper"), p(12, 20, 20, "away")]
    path = [[10.4, 0.0]] * 15                                          # 2 has it
    path += [[10.4 + 0.5 * k, 0.0] for k in range(1, 22)]              # 6 m/s straight past 4 (at x=16) ...
    end = path[-1]
    path += [[end[0] + (24 - end[0]) * k / 6, -6 * k / 6] for k in range(1, 7)]   # (still rolling on to 3)
    path += [[24.0, -6.0]] * 15                                        # ... 3 stops it
    frames = [{"i": k, "t": round(k * DT, 3), "shot": 0, "shot_type": "wide", "home_attacks": 1,
               "detections": people, "ball": b, "homography": H} for k, b in enumerate(path)]
    return frames


def _events_with(mode, frames):
    old = run_mod.POSSESSION
    try:
        run_mod.POSSESSION = mode
        return [(e["type"], e["from_id"], e["to_id"]) for e in analyze(frames)[1]]
    finally:
        run_mod.POSSESSION = old


def test_ball_rolling_past_a_teammate_doesnt_make_two_passes():
    """Proximity alone sees 2 -> 4 -> 3 here (the ball rolls past 4 at 6 m/s); both the touch rule
    and the fly-by veto see one pass, 2 -> 3."""
    frames = _rolling_past_frames()
    assert _events_with("proximity", frames) == [("pass", 2, 4), ("pass", 4, 3)]
    assert _events_with("touch", frames) == [("pass", 2, 3)]
    assert _events_with("veto", frames) == [("pass", 2, 3)]


def _fly_by_frames(path):
    f = frames_for(path)
    return f, np.array([x["t"] for x in f])


def test_steady_straight_ball_past_a_player_is_a_fly_by():
    f, t = _fly_by_frames([[2.0 + 0.6 * k, 0.3] for k in range(30)])
    assert {p for _, p in touches.fly_bys(f, one_player(10.0, 0.0, len(f)), t, 2.0)} == {7}


def test_a_flickering_ball_is_not_called_a_fly_by():
    """Our detector can jump between two candidate balls metres apart (08fd33, 0:20): no straight
    line fits, so there is no evidence the player didn't touch it, and nothing is vetoed."""
    path = [[2.0 + 0.6 * k, 0.3 + (2.5 if k % 2 else 0.0)] for k in range(30)]
    f, t = _fly_by_frames(path)
    assert touches.fly_bys(f, one_player(10.0, 0.0, len(f)), t, 2.0) == set()


def test_a_turned_ball_is_not_called_a_fly_by():
    path = [[2.0 + 0.8 * k, 0.0] for k in range(10)] + [[9.2, 0.8 * (k + 1)] for k in range(15)]
    f, t = _fly_by_frames(path)
    assert touches.fly_bys(f, one_player(10.0, 0.0, len(f)), t, 2.0) == set()


def test_a_half_seen_ball_is_not_called_a_fly_by():
    path = [[2.0 + 0.6 * k, 0.3] if k % 3 == 0 else None for k in range(30)]   # seen 1 frame in 3
    f, t = _fly_by_frames(path)
    assert touches.fly_bys(f, one_player(10.0, 0.0, len(f)), t, 2.0) == set()
