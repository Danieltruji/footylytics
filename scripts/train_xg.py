"""Fit the expected-goals model on StatsBomb open data (free with attribution).

Source: https://github.com/statsbomb/open-data (StatsBomb Open Data user agreement:
credit "Data provided by StatsBomb"). Downloads event files for a spread of men's
matches into data/statsbomb/ (gitignored), keeps non-penalty shots, converts
StatsBomb's 120x80 yard pitch to metres (105x68, attacking +x), and fits
footylytics.analytics.xg.XGModel (logistic regression on distance and angle).

Matches are split 80/20 *by match* so the test shots come from games the model never
saw. Reported on the test split: log loss, Brier score, ROC AUC, and agreement with
StatsBomb's own xG (a far richer model) as a sanity check.

  uv run python scripts/train_xg.py --matches 120
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from footylytics.analytics.xg import XGModel  # noqa: E402

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
CACHE = ROOT / "data/statsbomb"
OUT = ROOT / "models/xg.json"


def get(path: str):
    local = CACHE / path
    if local.exists():
        return json.loads(local.read_text())
    local.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"{BASE}/{path}", timeout=60) as r:
        data = r.read()
    local.write_bytes(data)
    return json.loads(data)


def pick_matches(n: int, seed: int = 0) -> list[int]:
    comps = [c for c in get("competitions.json") if c["competition_gender"] == "male"]
    random.seed(seed)
    pools = []
    for c in comps:
        try:
            ms = get(f"matches/{c['competition_id']}/{c['season_id']}.json")
        except (OSError, ValueError):   # unreachable or malformed: skip that competition-season
            continue
        ids = [m["match_id"] for m in ms]
        random.shuffle(ids)
        pools.append(ids)
    picked = []
    while len(picked) < n and any(pools):           # round-robin across competitions for variety
        for p in pools:
            if p and len(picked) < n:
                picked.append(p.pop())
    return picked


def shots(match_id: int) -> list[dict]:
    """Non-penalty shots: location in our metres, goal (0/1), StatsBomb xG."""
    out = []
    for e in get(f"events/{match_id}.json"):
        if e.get("type", {}).get("name") != "Shot" or "location" not in e:
            continue
        s = e["shot"]
        if s.get("type", {}).get("name") == "Penalty":
            continue
        x, y = e["location"][:2]
        out.append({"match": match_id, "xy": [x * 105 / 120 - 52.5, (40 - y) * 68 / 80],
                    "goal": int(s["outcome"]["name"] == "Goal"), "sb_xg": s.get("statsbomb_xg")})
    return out


def auc(y: np.ndarray, p: np.ndarray) -> float:
    pos, neg = p[y == 1], p[y == 0]
    return float(np.mean([(a > b) + 0.5 * (a == b) for a in pos for b in neg]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--matches", type=int, default=120)
    args = ap.parse_args()
    ids = pick_matches(args.matches)
    with ThreadPoolExecutor(8) as ex:
        per = list(ex.map(shots, ids))
    rows = [r for m in per for r in m]
    random.seed(1)
    test_ids = set(random.sample(ids, k=max(1, len(ids) // 5)))
    tr = [r for r in rows if r["match"] not in test_ids]
    te = [r for r in rows if r["match"] in test_ids]
    model = XGModel.fit(np.array([r["xy"] for r in tr]), np.array([r["goal"] for r in tr]),
                        source=f"logistic(distance, angle) fitted on {len(tr)} StatsBomb open-data shots")
    p = model.predict(np.array([r["xy"] for r in te]))
    y = np.array([r["goal"] for r in te])
    eps = 1e-9
    base_rate = float(np.mean([r["goal"] for r in tr]))
    ll = float(-np.mean(y * np.log(p + eps) + (1 - y) * np.log(1 - p + eps)))
    ll0 = float(-np.mean(y * np.log(base_rate) + (1 - y) * np.log(1 - base_rate)))
    sb = np.array([r["sb_xg"] for r in te], float)
    prior = XGModel.default().predict(np.array([r["xy"] for r in te]))
    report = {
        "matches": len(ids), "train_shots": len(tr), "test_shots": len(te), "goal_rate": round(base_rate, 3),
        "test_log_loss": round(ll, 4), "test_log_loss_constant_rate": round(ll0, 4),
        "test_brier": round(float(np.mean((p - y) ** 2)), 4), "test_auc": round(auc(y, p), 3),
        "prior_auc": round(auc(y, prior), 3), "statsbomb_xg_auc": round(auc(y, sb), 3),
        "corr_with_statsbomb_xg": round(float(np.corrcoef(p, sb)[0, 1]), 3),
        "sum_xg_vs_goals_test": [round(float(p.sum()), 1), int(y.sum())],
        "coefficients": {"intercept": round(model.intercept, 4), "distance": round(model.w_dist, 4),
                         "angle": round(model.w_angle, 4)},
    }
    model.save(OUT)
    (ROOT / "eval/results").mkdir(parents=True, exist_ok=True)
    (ROOT / "eval/results/xg.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
