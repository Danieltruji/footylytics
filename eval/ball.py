"""Score ball tracking against SoccerNet GSR ground truth.

Usage: uv run python eval/ball.py runs/SNGS-021 data/soccernet/gamestate-2024/valid/SNGS-021

Per processed frame: is the ball visible in the labels, did we report a ball, and if
both, how far apart are they on the pitch (metres, SoccerNet's y flipped to ours)?
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np


def load_ball_gt(seq: Path) -> dict[int, np.ndarray]:
    d = json.loads((seq / "Labels-GameState.json").read_text())
    frame_of = {im["image_id"]: int(im["file_name"].split(".")[0]) - 1 for im in d["images"]}
    out = {}
    for a in d["annotations"]:
        p = a.get("bbox_pitch") or {}
        if a["category_id"] == 4 and "x_bottom_middle" in p:
            out[frame_of[a["image_id"]]] = np.array([p["x_bottom_middle"], -p["y_bottom_middle"]])
    return out


def evaluate(run: Path, seq: Path) -> dict:
    frames = json.loads((run / "frames.json").read_text())
    gt = load_ball_gt(seq)
    have = [f for f in frames if f["i"] in gt]
    found = [f for f in have if f["ball"] is not None]
    err = np.array([np.linalg.norm(np.asarray(f["ball"]) - gt[f["i"]]) for f in found])
    false_ball = sum(1 for f in frames if f["i"] not in gt and f["ball"] is not None)
    return {
        "frames_with_ball_labelled": len(have),
        "ball_found": len(found) / max(len(have), 1),
        "error_median_m": float(np.median(err)) if len(err) else None,
        "error_p90_m": float(np.percentile(err, 90)) if len(err) else None,
        "within_2m": float(np.mean(err <= 2)) if len(err) else None,
        "ball_reported_when_not_labelled": false_ball,
    }


if __name__ == "__main__":
    for k, v in evaluate(Path(sys.argv[1]), Path(sys.argv[2])).items():
        print(f"{k:32s} {v:.3f}" if isinstance(v, float) else f"{k:32s} {v}")
