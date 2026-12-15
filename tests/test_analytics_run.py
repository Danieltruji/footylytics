"""End-to-end checks of footylytics.analytics.run on synthetic, hand-checkable play."""
import numpy as np

from footylytics.analytics.run import analyze

H = np.eye(3).tolist()   # any non-null homography marks a frame as calibrated


def p(i, x, y, side="home", role="player"):
    return {"id": i, "role": role, "side": side, "box": [0, 0, 10, 40], "xy": [x, y], "conf": 1.0}


def fr(k, dets, ball, dt=0.08):
    return {"i": k, "t": round(k * dt, 3), "shot": 0, "shot_type": "wide", "home_attacks": 1,
            "detections": dets, "ball": ball, "homography": H}


def back_line(n, first_id=40):
    """n extra away outfield players: wide, goal-side of the play but short of the 30 m defender."""
    return [p(first_id + i, 20 + i, 28 if i % 2 else -28, "away") for i in range(n)]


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
    four = [p(14, 15, 20, "away"), p(15, 15, -20, "away")]
    frames = [fr(k, base(k) + four + back_line(6), [10.5, 0]) for k in range(20)]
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
        dets = base(k) + [p(4, -20, 0)]            # a home centre-back stays deep: the direction stays clear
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


def test_direction_unsure_when_teams_overlap_withholds_line_and_shots():
    frames = []
    for k in range(30):     # both teams packed at the same depth (like a corner)
        dets = [p(2, 30, 0), p(3, 32, 5), p(12, 31, -3, "away"), p(13, 31, 4, "away")]
        frames.append(fr(k, dets, [30.5, 0]))
    recs, events = analyze(frames)
    assert recs[-1]["direction_sure"] is False
    assert "line_x" not in recs[-1] and "shape" not in recs[-1]
    assert all("value_gain" not in o for o in recs[-1].get("options", []))
    assert not any(e["type"] == "shot" for e in events)


def _pass_frames(receiver_x):
    """Home 2 passes to home 3 at frame 15; away defenders at 30 (second-last) and keeper at 50."""
    frames = []
    for k in range(40):
        ball = [10.5, 0] if k < 15 else ([10 + (k - 15) * 2.0, 0] if k < 25 else [receiver_x + 0.5, 0])
        dets = [p(1, -50, 0, role="goalkeeper"), p(2, 10, 0), p(3, receiver_x if k < 15 else receiver_x, 0),
                p(5, -20, 0), p(11, 50, 0, "away", "goalkeeper"), p(12, 30, -5, "away"), p(13, 30, 5, "away")]
        dets += back_line(8)                     # all ten outfield defenders on screen: the line is certain
        frames.append(fr(k, dets, ball))
    return frames


def test_pass_to_a_receiver_beyond_the_second_last_defender_is_offside():
    _, events = analyze(_pass_frames(receiver_x=33))
    passes = [e for e in events if e["type"] == "pass"]
    assert passes and passes[0]["to_id"] == 3 and passes[0]["offside"] is True


def test_level_or_behind_the_line_is_onside():
    _, events = analyze(_pass_frames(receiver_x=29))
    passes = [e for e in events if e["type"] == "pass"]
    assert passes and passes[0]["offside"] is False


def test_never_offside_in_own_half():
    from footylytics.analytics.offside import offside_attackers, offside_line_x

    line = offside_line_x(np.array([[-30.0, 0], [-10.0, 0]]), ball_x=-15.0)   # all defenders in attackers' own half
    assert line == 0.0 and not offside_attackers(np.array([[-1.0, 0]]), line)[0]


def test_ring_leaves_the_passer_while_the_ball_travels_but_possession_stays():
    frames = []
    for k in range(30):
        ball = [10.5, 0] if k < 15 else [10 + (k - 14) * 1.2, (k - 14) * 0.8]   # passed towards player 3 at (25, 10)
        frames.append(fr(k, base(k), ball))
    recs, _ = analyze(frames)
    held = recs[10]
    assert held["carrier"] == 2 and held["poss"] == "home"
    in_flight = recs[19]                    # ball about 6 m from the passer, still far from the receiver
    assert in_flight["carrier"] is None and in_flight["poss"] == "home"
    assert "options" not in in_flight and "pressure" not in in_flight


def test_short_ball_gaps_are_filled_for_possession():
    frames = [fr(k, base(k), [10.5, 0] if k % 6 else None) for k in range(30)]   # ball missing 1 frame in 6
    recs, _ = analyze(frames)
    assert all(r["carrier"] == 2 for r in recs[1:])


def test_no_offside_line_unless_all_ten_defenders_are_on_screen():
    four = [p(14, 15, 20, "away"), p(15, 15, -20, "away")]
    frames = [fr(k, base(k) + four + back_line(5), [10.5, 0]) for k in range(20)]
    recs, _ = analyze(frames)                    # nine outfield defenders: one could be off camera
    assert all(r.get("line_x") is None for r in recs)


def test_offside_line_that_would_flicker_is_not_drawn():
    frames = []
    for k in range(30):
        extra = back_line(6) if not 12 <= k < 15 else back_line(5)   # a defender drops out for 3 frames
        frames.append(fr(k, base(k) + [p(14, 15, 20, "away"), p(15, 15, -20, "away")] + extra, [10.5, 0]))
    recs, _ = analyze(frames)
    assert recs[2]["line_x"] == 30.0                                   # steady before the gap
    assert all(recs[k].get("line_x") is None for k in range(10, 17))   # around the gap: no line


def test_line_stays_up_while_the_ball_travels_between_two_certain_moments():
    from footylytics.analytics import run as R

    recs, _ = analyze(_pass_frames(receiver_x=29))
    flight = [r for r in recs if 1.36 <= r["t"] <= 1.92]
    assert flight and all(r.get("line_x") is not None for r in flight)          # no blink during the pass
    assert all(r.get("line_bridged") for r in flight if r.get("poss") is None)
    assert R.LINE_BRIDGE_S >= 1.0


def test_filled_in_ball_never_hands_the_ball_to_anyone():
    """08fd33 at 0:16: a false ball by the boards, then a straight fill back to the carrier that passed
    a teammate's feet, made two fake passes (W10 -> W11 -> W10)."""
    frames = []
    for k in range(45):
        f = fr(k, base(k), [10.5, 0])
        if 15 <= k < 20:
            f["ball"] = [30.0, 39.0]                             # seen, but beyond the touchline
        elif 20 <= k < 25:
            f["ball"], f["ball_seen"] = [25.0, 10.0], False      # filled in, right at player 3's feet
        frames.append(f)
    recs, events = analyze(frames)
    assert events == []
    assert all(r["carrier"] in (2, None) for r in recs)
    assert recs[22]["ball"] != [25.0, 10.0]                      # the drawn ball doesn't detour either


def test_short_false_ball_between_impossible_jumps_is_dropped():
    from footylytics.analytics.run import clean_ball

    frames = [fr(k, base(k) + [p(4, 40, 20)], [40.0, 20.0] if 15 <= k < 18 else [10.5, 0]) for k in range(40)]
    t = np.array([f["t"] for f in frames])
    seen = clean_ball(frames, t)
    assert all(seen[k] is None for k in range(15, 18)) and seen[14] == [10.5, 0] and seen[18] == [10.5, 0]
    _, events = analyze(frames)
    assert events == []                                          # player 4 never "received" it


def test_real_fast_ball_is_kept():
    from footylytics.analytics.run import clean_ball

    frames = [fr(k, base(k), [10.0 + 2.4 * k, 0.0]) for k in range(10)]   # 30 m/s, a hard shot
    t = np.array([f["t"] for f in frames])
    assert all(b is not None for b in clean_ball(frames, t))


def test_pass_is_timed_at_the_passers_last_touch_not_the_end_of_possession():
    """Possession is held 0.5 s after the ball leaves (gaps); the pass time must still be the kick.
    Metrica's hand-logged passes showed ours 0.68 s late before this."""
    frames = []
    for k in range(40):
        ball = [10.5, 0] if k < 15 else ([10 + (k - 15) * 1.5, (k - 15) * 1.0] if k < 25 else [25, 10])
        frames.append(fr(k, base(k), ball))
    _, events = analyze(frames)
    # player 2 stands at (10, 0): the ball is last within 2 m of him at k = 16 ([11.5, 1.0], 1.8 m away)
    assert [e["type"] for e in events] == ["pass"] and events[0]["t"] == round(16 * 0.08, 3)
