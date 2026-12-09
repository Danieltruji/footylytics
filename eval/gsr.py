"""Score a run against SoccerNet Game State Reconstruction ground truth.

Usage: uv run python eval/gsr.py runs/SNGS-021 data/soccernet/gamestate-2024/valid/SNGS-021

Matches predicted and ground-truth people per frame by box IoU (Hungarian),
then reports detection precision/recall, team accuracy, pitch position error
(metres, wide shots), and calibration coverage. The SoccerNet pitch frame can
differ from ours by a mirror (left/right and near/far); we pick the mirror that
fits best on the whole clip and report it.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

IOU_MATCH = 0.5


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    x1 = np.maximum(a[:, None, 0], b[None, :, 0])
    y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2])
    y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda z: (z[:, 2] - z[:, 0]) * (z[:, 3] - z[:, 1])  # noqa: E731
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def load_gt(seq: Path):
    d = json.loads((seq / "Labels-GameState.json").read_text())
    frame_of = {im["image_id"]: int(im["file_name"].split(".")[0]) - 1 for im in d["images"]}
    gt: dict[int, list[dict]] = {}
    for a in d["annotations"]:
        attr = a.get("attributes") or {}
        if attr.get("role") not in {"player", "goalkeeper", "referee"}:
            continue
        b = a["bbox_image"]
        p = a.get("bbox_pitch") or {}
        gt.setdefault(frame_of[a["image_id"]], []).append({
            "box": [b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]],
            "role": attr["role"], "team": attr.get("team"), "jersey": attr.get("jersey"),
            "track": a["track_id"],
            "xy": [p["x_bottom_middle"], p["y_bottom_middle"]] if "x_bottom_middle" in p else None,
        })
    return gt


def evaluate(run: Path, seq: Path) -> dict:
    frames = json.loads((run / "frames.json").read_text())
    gt = load_gt(seq)
    tp = fp = fn = 0
    pairs = []          # (pred det, gt det) matched
    for f in frames:
        g = gt.get(f["i"], [])
        p = f["detections"]
        if not g or not p:
            fn += len(g)
            fp += len(p)
            continue
        m = iou(np.array([d["box"] for d in p]), np.array([d["box"] for d in g]))
        r, c = linear_sum_assignment(-m)
        ok = m[r, c] >= IOU_MATCH
        tp += int(ok.sum())
        fp += len(p) - int(ok.sum())
        fn += len(g) - int(ok.sum())
        pairs += [(p[i], g[j]) for i, j in zip(r[ok], c[ok], strict=True)]

    # team: map our home/away to their left/right by majority, then score
    team_pairs = [(pd["side"], gd["team"]) for pd, gd in pairs if pd["side"] and gd["team"] and gd["role"] != "referee"]
    best = Counter(team_pairs)
    home_is = "left" if best[("home", "left")] + best[("away", "right")] >= best[("home", "right")] + best[
        ("away", "left")] else "right"
    want = {"home": home_is, "away": "right" if home_is == "left" else "left"}
    team_acc = np.mean([want[s] == t for s, t in team_pairs]) if team_pairs else float("nan")

    # position error: choose the axis mirror that best fits
    pos = [(np.array(pd["xy"]), np.array(gd["xy"])) for pd, gd in pairs if pd["xy"] is not None and gd["xy"]]
    errs, mirror = None, None
    if pos:
        P, G = np.array([a for a, _ in pos]), np.array([b for _, b in pos])
        for sx in (1, -1):
            for sy in (1, -1):
                e = np.linalg.norm(P * [sx, sy] - G, axis=1)
                if errs is None or np.median(e) < np.median(errs):
                    errs, mirror = e, (sx, sy)
    return {
        "frames_scored": len(frames),
        "detection_precision": tp / max(tp + fp, 1),
        "detection_recall": tp / max(tp + fn, 1),
        "team_accuracy": float(team_acc),
        "position_error_median_m": float(np.median(errs)) if errs is not None else None,
        "position_error_p90_m": float(np.percentile(errs, 90)) if errs is not None else None,
        "position_within_2m": float(np.mean(errs <= 2)) if errs is not None else None,
        "calibrated_frames": float(np.mean([f["homography"] is not None for f in frames])),
        "pitch_mirror_vs_soccernet": mirror,
    }


if __name__ == "__main__":
    res = evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
    for k, v in res.items():
        print(f"{k:28s} {v:.3f}" if isinstance(v, float) else f"{k:28s} {v}")
    out = Path(sys.argv[1]) / "eval.json"
    out.write_text(json.dumps(res, indent=2))
