"""Score possession against SoccerNet GSR ground truth.

Usage: uv run python eval/possession.py runs/SNGS-021 data/soccernet/gamestate-2024/valid/SNGS-021

Ground-truth possession per frame: the labelled player nearest the labelled ball, if
within 1.5 m (pitch coordinates from SoccerNet's own calibration). We compare:
  * team accuracy: our team in possession vs theirs, on frames where both say someone has it
  * possessor accuracy: our carrier is the same person (matched by box IoU) as theirs
  * coverage: share of their possession frames where we also report possession
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ball import load_ball_gt  # noqa: E402
from gsr import IOU_MATCH, iou, load_gt  # noqa: E402

GT_RADIUS = 1.5


def evaluate(run: Path, seq: Path) -> dict:
    frames = {f["i"]: f for f in json.loads((run / "frames.json").read_text())}
    recs = {r["i"]: r for r in json.loads((run / "analytics.json").read_text())}
    gt, gtb = load_gt(seq), load_ball_gt(seq)
    info = json.loads((seq / "Labels-GameState.json").read_text())["info"]
    side_votes = {}                                     # our side -> SoccerNet team label (left/right)
    rows = []
    for i, r in recs.items():
        g = [d for d in gt.get(i, []) if d["role"] in ("player", "goalkeeper") and d["xy"] and d["team"]]
        if i not in gtb or not g:
            continue
        ball = gtb[i]
        dists = [np.linalg.norm(np.array([d["xy"][0], -d["xy"][1]]) - ball) for d in g]
        j = int(np.argmin(dists))
        gt_holder = g[j] if dists[j] <= GT_RADIUS else None
        ours = r.get("carrier")
        same_person = None
        if gt_holder is not None and ours is not None:
            p = [d for d in frames[i]["detections"] if d["id"] == ours]
            if p:
                same_person = bool(iou(np.array([p[0]["box"]]), np.array([gt_holder["box"]]))[0, 0] >= IOU_MATCH)
        if gt_holder is not None and r.get("poss"):
            side_votes.setdefault(r["poss"], []).append(gt_holder["team"])
        rows.append((gt_holder, r.get("poss"), same_person))
    # map our home/away to their left/right by majority
    mapping = {s: max(set(v), key=v.count) for s, v in side_votes.items()}
    both = [(h, p) for h, p, _ in rows if h is not None and p is not None]
    team_acc = np.mean([mapping.get(p) == h["team"] for h, p in both]) if both else float("nan")
    with_gt = [row for row in rows if row[0] is not None]
    persons = [s for _, _, s in rows if s is not None]
    return {
        "clip_action": info.get("action_class"),
        "frames_scored": len(rows),
        "gt_possession_frames": len(with_gt),
        "coverage": len(both) / max(len(with_gt), 1),
        "team_accuracy": float(team_acc),
        "possessor_accuracy": float(np.mean(persons)) if persons else float("nan"),
    }


if __name__ == "__main__":
    for k, v in evaluate(Path(sys.argv[1]), Path(sys.argv[2])).items():
        print(f"{k:22s} {v:.3f}" if isinstance(v, float) else f"{k:22s} {v}")
