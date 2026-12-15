import json

import numpy as np

from footylytics.analytics.possession import detect_events, possessor
from footylytics.io.lineup import load_lineup
from footylytics.io.schema import Detection, Event, Frame, Player, RunManifest, read_manifest, write_run


def test_run_roundtrip(tmp_path):
    m = RunManifest(name="t", source="test", has_video=False, fps=25, width=1280, height=720, n_frames=1,
                    home="A", away="B", players=[Player(id=1, side="home", number=9, name="X")])
    f = Frame(i=0, t=0.0, shot=0, shot_type="wide", home_attacks=1,
              detections=[Detection(id=1, role="player", side="home", box=[0, 0, 10, 20], xy=[1.0, 2.0])])
    write_run(tmp_path, m, [f], [Event(t=0.0, type="pass", from_id=1, to_id=2, team="home")])
    assert read_manifest(tmp_path) == m
    frames = json.loads((tmp_path / "frames.json").read_text())
    assert frames[0]["detections"][0]["xy"] == [1.0, 2.0]


def test_manifest_with_kit_colours_reads_back(tmp_path):
    """The pipeline adds kit colours to manifest.json before identity reads it back (crashed on 3 new clips)."""
    m = RunManifest(name="t", source="test", has_video=False, fps=25, width=1280, height=720, n_frames=1,
                    home="A", away="B")
    write_run(tmp_path, m, [], [])
    d = json.loads((tmp_path / "manifest.json").read_text())
    d["kits"] = {"home": {"rgb": [255, 255, 255], "name": "White", "samples": 10}}
    (tmp_path / "manifest.json").write_text(json.dumps(d))
    assert read_manifest(tmp_path).kits["home"]["name"] == "White"


def test_lineup(tmp_path):
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"home": {"name": "MEX", "players": [{"number": 10, "name": "Vela"}]},
                             "away": {"name": "CHI", "players": [{"number": 22, "name": "Puch"}]}}))
    lu = load_lineup(p)
    assert lu.name("away", 22) == "Puch" and lu.name("home", 22) is None and lu.name("home", None) is None
    assert lu.valid_numbers("home") == {10}


def test_possession_and_pass():
    assert possessor(np.array([0.0, 0.0]), np.array([[1.0, 0.0], [5.0, 0.0]]), [7, 8]) == 7
    assert possessor(np.array([0.0, 0.0]), np.array([[3.0, 0.0]]), [7]) is None
    frames = [{"t": 0.0, "ball": [0, 0], "players": {7: [0.5, 0], 8: [10, 0], 9: [20, 0]}},
              {"t": 0.4, "ball": [9.5, 0], "players": {7: [0.5, 0], 8: [10, 0], 9: [20, 0]}},
              {"t": 0.8, "ball": [19.5, 0], "players": {7: [0.5, 0], 8: [10, 0], 9: [20, 0]}}]
    ev = detect_events(frames, {7: "home", 8: "home", 9: "away"}, fps=2.5)
    assert [(e["type"], e["from"], e["to"]) for e in ev] == [("pass", 7, 8), ("turnover", 8, 9)]
