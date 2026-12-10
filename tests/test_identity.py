import numpy as np

from footylytics.identity.relink import _carry, relink

H_ID = np.eye(3).tolist()   # identity homography: no camera motion


def det(i, x, side="home", role="player", y=500, h=80):
    return {"id": i, "role": role, "side": side, "box": [x - 15, y - h, x + 15, y], "xy": [x / 10, 0.0], "conf": 1.0}


def frame(t, dets, H=H_ID):
    return {"i": int(t * 25), "t": t, "shot": 0, "shot_type": "wide", "home_attacks": 1, "detections": dets,
            "ball": None, "homography": H}


def ids_over_time(frames, x0, tol=40):
    """Ids given to whatever detection sits near pixel x0 over time."""
    return [d["id"] for f in frames for d in f["detections"] if abs((d["box"][0] + d["box"][2]) / 2 - x0) < tol]


def test_brief_loss_is_rejoined():
    # player walks right at 40 px/s, is lost for 0.4 s, and comes back with a new tracker id
    frames = [frame(k * 0.08, [det(1, 300 + 40 * k * 0.08)]) for k in range(10)]
    frames += [frame(k * 0.08, []) for k in range(10, 15)]
    frames += [frame(k * 0.08, [det(2, 300 + 40 * k * 0.08)]) for k in range(15, 25)]
    out, new_of = relink(frames)
    assert new_of[1] == new_of[2]
    assert len({d["id"] for f in out for d in f["detections"]}) == 1


def test_far_teammate_is_not_joined():
    frames = [frame(k * 0.08, [det(1, 300)]) for k in range(10)]
    frames += [frame(k * 0.08, [det(2, 1500)]) for k in range(12, 20)]       # 15 box-heights away
    _, new_of = relink(frames)
    assert new_of[1] != new_of[2]


def test_opposite_teams_never_join():
    frames = [frame(k * 0.08, [det(1, 300, side="home")]) for k in range(10)]
    frames += [frame(k * 0.08, [det(2, 305, side="away")]) for k in range(11, 20)]
    _, new_of = relink(frames)
    assert new_of[1] != new_of[2]


def test_duplicate_id_on_same_player_is_merged():
    # tracker opens id 2 on the same player while id 1 is still alive, then id 1 dies
    frames = [frame(k * 0.08, [det(1, 300)]) for k in range(10)]
    frames += [frame(k * 0.08, [det(1, 300), det(2, 300)]) for k in range(10, 13)]
    frames += [frame(k * 0.08, [det(2, 300)]) for k in range(13, 25)]
    out, new_of = relink(frames)
    assert new_of[1] == new_of[2]
    assert all(len(f["detections"]) == 1 for f in out)          # duplicate boxes collapse to one


def test_camera_motion_is_cancelled():
    # the camera pans 100 px between two frames: the same pitch point moves 100 px in the image
    H_a = np.eye(3)
    H_b = np.array([[1.0, 0, 100.0], [0, 1.0, 0], [0, 0, 1.0]])   # pixel -> pitch shifts by +100
    moved = _carry(np.array([400.0, 500.0]), H_a, H_b)
    assert np.allclose(moved, [300.0, 500.0])


def test_jersey_vote_needs_agreement():
    from footylytics.identity.jersey import vote

    reads = [{"id": 1, "number": 9, "conf": 0.6}, {"id": 2, "number": 9, "conf": 0.5},   # two fragments of one player
             {"id": 3, "number": 4, "conf": 0.5}, {"id": 3, "number": 7, "conf": 0.5},   # contradictory reads
             {"id": 4, "number": 22, "conf": 0.4}]                                        # too little evidence
    nums = vote(reads, {1: 10, 2: 10, 3: 11, 4: 12})
    assert nums[10][0] == 9 and 11 not in nums and 12 not in nums


def test_jersey_vote_respects_team_sheet():
    from footylytics.identity.jersey import vote

    reads = [{"id": 1, "number": 99, "conf": 0.9},
             {"id": 1, "number": 9, "conf": 0.5}, {"id": 1, "number": 9, "conf": 0.5}]
    nums = vote(reads, {1: 1}, valid={"home": {9, 10}}, side_of={1: "home"})
    assert nums[1][0] == 9                                   # 99 is not on the home team sheet


def test_merge_by_number_joins_non_overlapping_only():
    from footylytics.identity.jersey import merge_by_number

    frames = [frame(k * 0.08, [det(1, 300)]) for k in range(5)]                      # id 1 early
    frames += [frame(k * 0.08, [det(2, 900), det(3, 100)]) for k in range(6, 10)]    # ids 2 and 3 together later
    nums = {1: (9, 0.9), 2: (9, 0.8), 3: (9, 0.5)}
    _, remap = merge_by_number(frames, nums)
    assert remap.get(2) == 1                    # same number, never on screen together -> same player
    assert 3 not in remap or remap[3] != 2      # 3 overlaps 2 in time, so they can't both be player 1


def test_lineup_names_identities(tmp_path):
    import json

    from footylytics.identity.resolve import resolve_run

    frames = [frame(k * 0.08, [det(1, 300)]) for k in range(10)]
    (tmp_path / "frames.json").write_text(json.dumps(frames))
    (tmp_path / "manifest.json").write_text(json.dumps({"players": [], "home": "Home", "away": "Away"}))
    (tmp_path / "jersey_reads.json").write_text(json.dumps([{"id": 1, "t": 0.1, "number": 9, "conf": 0.9}]))
    lineup = tmp_path / "lineup.json"
    lineup.write_text(json.dumps({"home": {"name": "Mexico", "players": [{"number": 9, "name": "R. Jiménez"}]},
                                  "away": {"name": "Chile", "players": []}}))
    r = resolve_run(tmp_path, lineup)
    m = json.loads((tmp_path / "manifest.json").read_text())
    assert r["named"] == 1 and m["players"][0]["name"] == "R. Jiménez" and m["home"] == "Mexico"


def test_appearance_merge_needs_match_no_overlap_same_team():
    from footylytics.identity.relink import merge_by_appearance

    a, b = np.array([1.0, 0, 0]), np.array([0.0, 1, 0])
    frames = [frame(k * 0.08, [det(1, 300)]) for k in range(5)]                                   # id 1 early
    frames += [frame(k * 0.08, [det(2, 1500), det(3, 900), det(4, 600, side="away")]) for k in range(20, 25)]
    fps = {1: a, 2: a, 3: b, 4: a}   # 2 looks like 1; 3 looks different; 4 looks like 1 but is on the other team
    _, remap = merge_by_appearance(frames, fps, min_cos=0.85)
    assert remap == {2: 1}
