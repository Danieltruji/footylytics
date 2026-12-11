import json

from footylytics.identity import corrections as corr
from footylytics.identity.resolve import resolve_run


def det(i, x, side="home", role="player"):
    return {"id": i, "role": role, "side": side, "box": [x - 15, 420, x + 15, 500], "xy": [x / 10, 0.0], "conf": 1.0}


def frame(k, dets):
    return {"i": k, "t": k * 0.08, "shot": 0, "shot_type": "wide", "home_attacks": 1, "detections": dets,
            "ball": None, "homography": [[1, 0, 0], [0, 1, 0], [0, 0, 1]]}


def test_apply_renames_merges_and_marks_referees():
    frames = [frame(0, [det(1, 100), det(2, 300), det(3, 500, side="away")]),
              frame(1, [det(1, 105), det(4, 305), det(3, 505, side="away")])]
    players = [{"id": 1, "side": "home", "number": None, "name": None},
               {"id": 2, "side": "home", "number": 9, "name": None},
               {"id": 3, "side": "away", "number": None, "name": None},
               {"id": 4, "side": "home", "number": None, "name": None}]
    c = {"version": 1, "players": {"2": {"name": "R. Jiménez", "number": 9, "side": "home"}},
         "merges": {"4": 2}, "referees": [3]}
    out, ps = corr.apply(frames, players, c)
    assert [d["id"] for d in out[1]["detections"]] == [1, 2, 3]            # 4 became 2
    assert out[0]["detections"][2]["role"] == "referee" and out[0]["detections"][2]["side"] is None
    names = {p["id"]: p.get("name") for p in ps}
    assert names == {1: None, 2: "R. Jiménez"}                                # 3 (referee) and 4 (merged) gone


def test_resolve_run_reapplies_saved_corrections(tmp_path):
    frames = [frame(k, [det(1, 100 + k)]) for k in range(10)]
    (tmp_path / "frames.json").write_text(json.dumps(frames))
    (tmp_path / "manifest.json").write_text(json.dumps({"players": [], "home": "Home", "away": "Away"}))
    puch = {"name": "E. Puch", "number": 22, "side": "home"}
    fix = {"version": 1, "players": {"1": puch}, "merges": {}, "referees": []}
    (tmp_path / "corrections.json").write_text(json.dumps(fix))
    resolve_run(tmp_path)
    resolve_run(tmp_path)                                                    # idempotent: re-runs keep the fix
    m = json.loads((tmp_path / "manifest.json").read_text())
    assert m["players"][0]["name"] == "E. Puch" and m["players"][0]["corrected"] is True
