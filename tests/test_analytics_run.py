"""End-to-end checks of footylytics.analytics.run on synthetic, hand-checkable play."""
import numpy as np

from footylytics.analytics.run import analyze

H = np.eye(3).tolist()   # any non-null homography marks a frame as calibrated


def p(i, x, y, side="home", role="player"):
    return {"id": i, "role": role, "side": side, "box": [0, 0, 10, 40], "xy": [x, y], "conf": 1.0}


def fr(k, dets, ball, dt=0.08):
    return {"i": k, "t": round(k * dt, 3), "shot": 0, "shot_type": "wide", "home_attacks": 1,
            "detections": dets, "ball": ball, "homography": H}


def base(k):
    """Home keeper on the left (home attacks +x); a simple 2 v 3 in the away half."""
    return [p(1, -50, 0, role="goalkeeper"), p(2, 10, 0), p(3, 25, 10),
            p(11, 50, 0, "away", "goalkeeper"), p(12, 20, -5, "away"), p(13, 30, 5, "away")]


def test_pass_between_teammates_is_an_event_and_direction_comes_from_keeper():
    frames = []
    for k in range(40):
        ball = [10.5, 0] if k < 15 else ([10 + (k - 15) * 1.5, (k - 15) * 1.0] if k < 25 else [25, 10])
        frames.append(fr(k, base(k), ball))
    recs, events = analyze(frames)
    assert recs[0]["home_attacks"] == 1
    assert [e["type"] for e in events] == ["pass"]
    assert events[0]["from_id"] == 2 and events[0]["to_id"] == 3 and events[0]["forward_m"] > 0


def test_ball_skimming_past_an_opponent_is_not_a_turnover():
    frames = []
    for k in range(40):
        ball = [10.5, 0]
        if k in (20, 21):                    # two frames near the away player: not enough for a turnover
            ball = [20.3, -5]
        frames.append(fr(k, base(k), ball))
    _, events = analyze(frames)
    assert not any(e["type"] == "turnover" for e in events)


def test_offside_line_pressure_options_and_shape_are_reported():
    frames = [fr(k, base(k) + [p(14, 15, 20, "away"), p(15, 15, -20, "away")], [10.5, 0]) for k in range(20)]
    recs, _ = analyze(frames)
    r = recs[-1]
    assert r["poss"] == "home" and r["carrier"] == 2
    assert r["line_x"] == 30.0                     # second-last away player (keeper at 50, then 30)
    assert r["pressure"]["id"] in (12, 14, 15) and r["pressure"]["dist"] > 0
    assert r["options"] and r["options"][0]["to"] == 3
    assert 0 < r["space_home"] < 1 and r["shape"]["goal_side"] >= 1


def test_fast_ball_at_goal_is_a_shot_with_xg():
    frames = []
    for k in range(40):
        ball = [38.5, 2] if k < 20 else [38 + (k - 20) * 1.6, 2 - (k - 20) * 0.1]
        if ball[0] > 52:
            ball = None
        dets = base(k)
        dets[2] = p(3, 38, 2)                      # home 3 on the ball near the box
        frames.append(fr(k, dets, ball))
    _, events = analyze(frames)
    shots = [e for e in events if e["type"] == "shot"]
    assert len(shots) == 1 and 0 < shots[0]["xg"] < 1 and shots[0]["from_id"] == 3


def test_referee_mislabelled_as_player_is_not_a_teammate():
    frames = []
    for k in range(30):
        ref = p(99, 12, 3, side="home", role="player" if k % 3 else "referee")   # a third of the time: referee
        frames.append(fr(k, base(k) + [ref], [10.5, 0]))
    recs, _ = analyze(frames)
    assert all(o["to"] != 99 for r in recs for o in r.get("options", []))


def test_direction_comes_from_the_convincing_keeper():
    frames = []
    for k in range(30):
        dets = base(k)
        dets[0] = p(1, -10, 0)                                        # home "keeper" now just a player
        dets.append(p(7, 45, 3, role="goalkeeper" if k == 0 else "player"))   # one stray keeper label, home side
        frames.append(fr(k, dets, [10.5, 0]))
    recs, _ = analyze(frames)
    assert recs[0]["home_attacks"] == 1          # the away keeper (30 labels, x=+50) defends +x
