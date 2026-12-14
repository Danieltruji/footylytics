"""Score the offside line against SoccerNet ground truth (PRD P0-7).

Usage: uv run python eval/offside.py [clips...]   (default SNGS-021..030)

For every frame where we draw a line (good calibration, a team in possession), the true
line is rebuilt from SoccerNet's own positions: the defending team's second-last player
(keeper included) or the ball if it is further forward, in the direction that team
defends (from its keeper's position). Reported:
  * line error: |our line x - true line x| in metres
  * flag agreement: for attackers matched to ground truth, do we and SoccerNet agree on
    whether they are beyond the line (offside position)?
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ball import load_ball_gt  # noqa: E402
from gsr import IOU_MATCH, iou, load_gt  # noqa: E402

SEQ = Path("data/soccernet/gamestate-2024/valid")


def gt_defends_left(gt: dict) -> dict[str, bool]:
    """SoccerNet team -> True if its keeper stands on the left (x < 0), i.e. it defends -x."""
    xs = defaultdict(list)
    for dets in gt.values():
        for d in dets:
            if d["role"] == "goalkeeper" and d["team"] and d["xy"]:
                xs[d["team"]].append(d["xy"][0])
    out = {t: float(np.median(v)) < 0 for t, v in xs.items()}
    if len(out) == 1:                                   # only one keeper seen: the other team defends the other end
        (t, left), = out.items()
        out[{"left": "right", "right": "left"}[t]] = not left
    return out


def evaluate(clip: str) -> dict:
    run, seq = Path("runs") / clip, SEQ / clip
    frames = {f["i"]: f for f in json.loads((run / "frames.json").read_text())}
    recs = [r for r in json.loads((run / "analytics.json").read_text()) if r.get("line_x") is not None]
    gt, gtb = load_gt(seq), load_ball_gt(seq)
    defends_left = gt_defends_left(gt)

    # map our home/away to SoccerNet's left/right by majority over matched players
    votes = defaultdict(Counter)
    matched: dict[int, dict] = {}
    for i, f in frames.items():
        g = [d for d in gt.get(i, []) if d["role"] in ("player", "goalkeeper") and d["team"]]
        p = [d for d in f["detections"] if d["side"]]
        if not g or not p:
            continue
        m = iou(np.array([d["box"] for d in p]), np.array([d["box"] for d in g]))
        r, c = linear_sum_assignment(-m)
        pairs = {p[a]["id"]: g[b] for a, b in zip(r, c, strict=True) if m[a, b] >= IOU_MATCH}
        matched[i] = pairs
        for a, b in zip(r, c, strict=True):
            if m[a, b] >= IOU_MATCH:
                votes[p[a]["side"]][g[b]["team"]] += 1
    team_of = {s: v.most_common(1)[0][0] for s, v in votes.items()}

    errs, agree, n_flags, kv = [], 0, 0, []
    for r in recs:
        att_gt = team_of.get(r["poss"])
        if att_gt is None or len(defends_left) < 2:
            continue
        def_gt = {"left": "right", "right": "left"}[att_gt]
        d = -1 if defends_left[def_gt] else 1                 # defenders' goal is at -x -> attack towards -x
        defenders = [x["xy"] for x in gt.get(r["i"], []) if x["team"] == def_gt and x["xy"]
                     and x["role"] in ("player", "goalkeeper")]
        if len(defenders) < 2:
            continue
        xs = np.sort(np.array([q[0] * d for q in defenders]))
        line = xs[-2]
        if r["i"] in gtb:
            line = max(line, gtb[r["i"]][0] * d)
        line = max(line, 0.0)
        errs.append(abs(r["line_x"] - line * d))
        # SoccerNet labels only on-screen players: with the keeper off screen, its "second-last"
        # is really the last outfield player, so the truth is only reliable when the keeper is visible
        kv.append(any(x["team"] == def_gt and x["role"] == "goalkeeper" for x in gt.get(r["i"], [])))
        beyond = set(r.get("beyond", []))
        for pid, g in matched.get(r["i"], {}).items():
            if g["team"] != att_gt or not g["xy"] or pid == r.get("carrier"):
                continue
            truth = g["xy"][0] * d > line
            n_flags += 1
            agree += int((pid in beyond) == truth)
    e = np.array(errs)
    ek = e[np.array(kv, bool)] if len(e) else e
    return {"clip": clip, "frames": len(e), "keeper_frames": len(ek),
            "keeper_median_m": float(np.median(ek)) if len(ek) else float("nan"),
            "keeper_within_2m": float(np.mean(ek <= 2)) if len(ek) else float("nan"),
            "median_m": float(np.median(e)) if len(e) else float("nan"),
            "within_1m": float(np.mean(e <= 1)) if len(e) else float("nan"),
            "within_2m": float(np.mean(e <= 2)) if len(e) else float("nan"),
            "flag_agreement": agree / max(n_flags, 1), "flags": n_flags, "_errs": e.tolist()}


if __name__ == "__main__":
    clips = sys.argv[1:] or [f"SNGS-{n:03d}" for n in range(21, 31)]
    rows = [evaluate(c) for c in clips]
    print("| Clip | Frames with a line | Median line error | Within 1 m | Within 2 m | Offside-flag agreement |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['clip']} | {r['frames']} | {r['median_m']:.2f} m | {r['within_1m']:.0%} | {r['within_2m']:.0%} "
              f"| {r['flag_agreement']:.0%} ({r['flags']}) |")
    allerr = np.concatenate([np.array(r["_errs"]) for r in rows if r["_errs"]])
    flags = sum(r["flags"] for r in rows)
    agree = sum(r["flag_agreement"] * r["flags"] for r in rows)
    print(f"| **all** | {len(allerr)} | {np.median(allerr):.2f} m | {np.mean(allerr <= 1):.0%} "
          f"| {np.mean(allerr <= 2):.0%} | {agree / max(flags, 1):.0%} ({flags}) |")
    kf = sum(r["keeper_frames"] for r in rows)
    kmed = [r["keeper_median_m"] for r in rows if r["keeper_frames"]]
    kw = sum(r["keeper_within_2m"] * r["keeper_frames"] for r in rows if r["keeper_frames"])
    print(f"\nKeeper visible (reliable truth): {kf} frames, median of clip medians {np.median(kmed):.2f} m, "
          f"within 2 m {kw / max(kf, 1):.0%}")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    keep = [{k: v for k, v in r.items() if k != "_errs"} for r in rows]
    Path("eval/results/offside.json").write_text(json.dumps(keep, indent=2))
