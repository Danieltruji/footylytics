import numpy as np
import pytest

from footylytics.analytics import offside, pass_options, pitch_control, pressing, pressure, runs, value, xg
from footylytics.analytics.geometry import Pitch, seg_dist

P = Pitch()


def test_grid_matches_pitch_size():
    g = Pitch(length=100, width=64).grid()
    assert g.shape == (32, 50, 2)
    assert g[..., 0].max() < 50 and g[..., 1].max() < 32


def test_seg_dist():
    d, t = seg_dist(np.array([[5, 3], [20, 0]]), np.array([0.0, 0.0]), np.array([10.0, 0.0]))
    assert d == pytest.approx([3, 10]) and t == pytest.approx([0.5, 1])


def test_pitch_control_favours_the_closer_team():
    p_att, owner, _ = pitch_control.pitch_control(
        np.array([[30.0, 0.0]]), np.zeros((1, 2)), np.array([[-30.0, 0.0]]), np.zeros((1, 2)))
    gx = P.gx
    assert p_att[:, gx > 20].mean() > 0.95 and p_att[:, gx < -20].mean() < 0.05
    assert (owner == 0).all()


def test_value_rises_towards_goal():
    v = value.analytic()
    mid_row = v[v.shape[0] // 2]
    assert mid_row[-5] > mid_row[len(mid_row) // 2] > mid_row[2]


def test_offside_line_is_second_last_defender():
    defenders = np.array([[50.0, 0.0], [30.0, 5.0], [28.0, -5.0], [10.0, 0.0]])
    assert offside.offside_line_x(defenders) == 30.0
    assert offside.offside_line_x(defenders, ball_x=35.0) == 35.0       # ball further forward
    assert offside.offside_line_x(-defenders) == 0.0                   # never in own half
    mask = offside.offside_attackers(np.array([[31.0, 0.0], [29.0, 0.0]]), 30.0)
    assert mask.tolist() == [True, False]


def test_pressure_closing_speed_sign():
    r = pressure.pressure_on_ball([0, 0], np.array([[3.0, 0.0], [10.0, 0.0]]), np.array([[-4.0, 0.0], [0, 0]]))
    assert r["defender_index"] == 0 and r["distance_m"] == 3.0 and r["closing_mps"] == pytest.approx(4.0)


def test_pass_blocked_lane_is_less_likely():
    carrier, mate = np.array([0.0, 0.0]), np.array([20.0, 0.0])
    open_p = pass_options.completion_probability(carrier, mate, [0, 0], np.array([[10.0, 25.0]]), np.zeros((1, 2)))
    blocked = pass_options.completion_probability(carrier, mate, [0, 0], np.array([[10.0, 0.5]]), np.zeros((1, 2)))
    assert open_p > 0.8 and blocked < 0.2


def test_rank_options_orders_and_filters():
    opts = pass_options.rank_options(
        [0.0, 0.0], np.array([[20.0, 0.0], [-15.0, 0.0], [60.0, 0.0]]), np.zeros((3, 2)), [7, 8, 9],
        np.array([[0.0, 30.0]]), np.zeros((1, 2)), value.analytic(), P, top=None)
    assert [o["to"] for o in opts] == [7, 8]            # 60 m pass is out of range; forward pass first
    assert opts[0]["forward_m"] == 20.0


def test_xg_monotonic_and_roundtrip(tmp_path):
    m = xg.XGModel.default()
    close, far, wide = m.predict([[41.5, 0.0], [22.5, 0.0], [41.5, 25.0]])
    assert close > far and close > wide
    m.save(tmp_path / "xg.json")
    assert xg.XGModel.load(tmp_path / "xg.json") == m


def test_follow_weights_and_ghost():
    w = runs.defender_follow_weights(np.array([10.0, 0]), np.array([0.0, 0]),
                                     np.array([[2.0, 0], [2.0, 0], [40.0, 0]]),
                                     np.array([[10.0, 0], [-10.0, 0], [10.0, 0]]))
    assert w[0] > 0.8 and w[1] == 0 and w[2] < w[0]
    assert runs.defender_follow_weights(np.zeros(2), np.zeros(2), np.zeros((2, 2)), np.ones((2, 2))).sum() == 0


def test_dragging_a_defender_opens_space_for_teammates():
    # runner goes wide, his marker follows; a teammate in the middle gains space
    att_s = np.array([[20.0, 0.0], [25.0, -5.0]])
    att_e = np.array([[30.0, 25.0], [25.0, -5.0]])
    def_s = np.array([[22.0, 0.0], [40.0, -20.0]])
    def_e = np.array([[31.0, 23.0], [40.0, -20.0]])
    r = runs.score_run(0, att_s, att_e, np.zeros((2, 2)), def_s, def_e, np.zeros((2, 2)), value.analytic())
    assert r["defenders_pulled"] > 0.5
    assert r["space_for_teammates"] > 0 and r["top_beneficiary_row"] == 1


def test_lanes_and_press_cut():
    carrier, mates = np.array([0.0, 0.0]), np.array([[20.0, 0.0], [0.0, 20.0]])
    L = pressing.lanes(carrier, mates, np.array([[10.0, 0.5]]))
    assert L[0] == (True, True, 0) and L[1] == (True, False, -1)
    start = {"att_pos": np.array([[0.0, 0.0], [20.0, 0.0]]), "att_vel": np.zeros((2, 2)),
             "def_pos": np.array([[10.0, 8.0]]), "def_vel": np.array([[0.0, -3.0]])}
    end = {**start, "def_pos": np.array([[10.0, 0.5]])}
    m = pressing.score_press(0, 0, start, end)
    assert m["lanes_cut_by_presser"] == 1 and m["options_removed"] == 1


def test_beaten_flag_is_nan_safe():
    assert pressing.beaten(False, float("nan")) is False   # prototype bug: counted as beaten
    assert pressing.beaten(float("nan"), True) is True
    assert pressing.press_impact({"lanes_cut_by_presser": 0, "options_removed": 0, "room_taken": 0,
                                  "closing_speed": 0}, was_beaten=True) == 0.0


def test_offside_line_with_the_keeper_off_camera():
    import numpy as np

    from footylytics.analytics.offside import sure_line_x

    defenders = np.array([[-3.5, 0], [0.7, 0], [3.4, 0], [6.1, 0]])      # 2e57b9 @ 0:04, keeper not in view
    assert sure_line_x(defenders, keeper_seen=False, view_x=20.0) == 6.1  # deepest outfield player, keeper behind
    assert sure_line_x(defenders, keeper_seen=False, view_x=8.0) is None  # someone could be hiding deeper: no line
    with_keeper = np.vstack([defenders, [[45.0, 0]]])
    assert sure_line_x(with_keeper, keeper_seen=True, view_x=50.0) == 6.1  # second-last, keeper last
    assert sure_line_x(defenders, keeper_seen=False, view_x=20.0, ball_x=9.0) == 9.0   # ball further forward


def test_pass_share_follows_the_carriers_direction():
    mates = np.array([[15.0, 0.0], [-15.0, 0.0]])      # one ahead of him, one behind, equally open
    common = (mates, np.zeros((2, 2)), [7, 8], np.array([[0.0, 30.0]]), np.zeros((1, 2)), value.analytic(), P)
    running = pass_options.rank_options([0.0, 0.0], *common, top=None, heading=[5.0, 0.0])
    assert running[0]["to"] == 7 and running[0]["share"] > 0.8
    assert abs(sum(o["share"] for o in running) - 1) < 0.01
    still = pass_options.rank_options([0.0, 0.0], *common, top=None, heading=[0.0, 0.0])
    assert still[0]["share"] < 0.7                       # standing still: direction tells us little
    assert abs(pass_options.direction_weight([10, 0], [5, 0]) - 1.0) < 1e-6
    assert pass_options.direction_weight([-10, 0], [5, 0]) < 0.01
