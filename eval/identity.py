"""Score player identities against SoccerNet GSR ground-truth track ids.

Usage: uv run python eval/identity.py runs/SNGS-021 data/soccernet/gamestate-2024/valid/SNGS-021

Per frame, predicted people are matched to ground truth by box IoU (as in gsr.py).
Then:
  * ids_per_player: distinct predicted ids that cover one real player (ideal 1.0)
  * id_switches: times a real player's predicted id changes between consecutive matches
  * IDF1: identity F1 (Ristani et al. 2016), from the best one-to-one pairing of
    predicted ids to real players over the whole clip
Only frames present in the run are scored (the pipeline processes every 2nd frame).
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gsr import IOU_MATCH, iou, load_gt  # noqa: E402


def evaluate(run: Path, seq: Path, roles=("player", "goalkeeper"), numbers: dict | None = None) -> dict:
    """numbers: identity id -> jersey number; defaults to the run manifest's players."""
    frames = json.loads((run / "frames.json").read_text())
    if numbers is None and (run / "manifest.json").exists():
        mf = json.loads((run / "manifest.json").read_text())
        numbers = {p["id"]: p["number"] for p in mf.get("players", []) if p.get("number") is not None}
    numbers = numbers or {}
    gt_jersey = {}
    gt = load_gt(seq)
    co = Counter()                     # (pred id, gt track) -> matched frames
    n_pred = n_gt = 0
    seq_of = defaultdict(list)         # gt track -> predicted ids in time order
    for f in frames:
        g = [d for d in gt.get(f["i"], []) if d["role"] in roles]
        p = [d for d in f["detections"] if d["role"] in roles]
        n_pred += len(p)
        n_gt += len(g)
        if not g or not p:
            continue
        m = iou(np.array([d["box"] for d in p]), np.array([d["box"] for d in g]))
        r, c = linear_sum_assignment(-m)
        for i, j in zip(r, c, strict=True):
            if m[i, j] >= IOU_MATCH:
                co[(p[i]["id"], g[j]["track"])] += 1
                seq_of[g[j]["track"]].append(p[i]["id"])
                if g[j]["jersey"]:
                    gt_jersey[g[j]["track"]] = int(g[j]["jersey"])

    pred_ids = sorted({k[0] for k in co})
    gt_ids = sorted({k[1] for k in co})
    M = np.zeros((len(pred_ids), len(gt_ids)))
    pi = {k: n for n, k in enumerate(pred_ids)}
    gi = {k: n for n, k in enumerate(gt_ids)}
    for (a, b), v in co.items():
        M[pi[a], gi[b]] = v
    r, c = linear_sum_assignment(-M)
    idtp = M[r, c].sum()
    switches = sum(sum(1 for a, b in zip(s, s[1:], strict=False) if a != b) for s in seq_of.values())
    per_player = [len(set(s)) for s in seq_of.values()]
    # jersey: for each real player, the number on the identity that covers most of their frames
    jn_total = jn_named = jn_right = 0
    for track, ids in seq_of.items():
        if track not in gt_jersey:
            continue
        jn_total += 1
        main = Counter(ids).most_common(1)[0][0]
        if main in numbers:
            jn_named += 1
            jn_right += int(numbers[main] == gt_jersey[track])
    return {
        "jersey_coverage": jn_named / max(jn_total, 1),
        "jersey_precision": jn_right / max(jn_named, 1),
        "real_players": len(seq_of),
        "predicted_ids": len({d["id"] for f in frames for d in f["detections"] if d["role"] in roles}),
        "ids_per_player": float(np.mean(per_player)) if per_player else float("nan"),
        "id_switches": int(switches),
        "IDF1": float(2 * idtp / max(n_pred + n_gt, 1)),
    }


if __name__ == "__main__":
    res = evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
    for k, v in res.items():
        print(f"{k:16s} {v:.3f}" if isinstance(v, float) else f"{k:16s} {v}")
