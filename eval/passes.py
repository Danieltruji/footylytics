"""How well do the pass options predict the pass that was actually played?

Usage: uv run python eval/passes.py [runs...]   (default: both Bundesliga runs and SNGS-021..030)

For each detected pass (from_id -> to_id), take the last analytics moment before the pass
where the passer is on the ball with options listed. Then ask: was the receiver the top
option, and was he among the options shown? Two baselines for comparison: the nearest
teammate, and a random teammate (among visible teammates 3-40 m away, the same range the
model considers).

Caveat: these passes are the pipeline's own detections (possession moving between
teammates), not hand-labelled events; neither dataset has pass labels.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

LOOKBACK_S = 1.5     # the moment we judge must be within this long before the pass


def evaluate(run: Path) -> dict:
    an = json.loads((run / "analytics.json").read_text())
    ev = [e for e in json.loads((run / "events.json").read_text()) if e["type"] == "pass"]
    rows = []
    for e in ev:
        cands = [a for a in an if a.get("carrier") == e["from_id"] and a.get("options")
                 and e["t"] - LOOKBACK_S <= a["t"] <= e["t"] + 1e-6]
        if not cands:
            rows.append({"judged": False})
            continue
        a = cands[-1]
        shown = [o["to"] for o in a["options"]]
        pos = {int(k): np.array(v) for k, v in a["pos"].items()}
        rows.append({"judged": True, "top1": shown[0] == e["to_id"], "shown": e["to_id"] in shown,
                     "receiver_visible": e["to_id"] in pos, "t": e["t"], "me": pos.get(e["from_id"]), "pos": pos,
                     "to": e["to_id"], "from": e["from_id"]})
    return {"run": run.name, "passes": len(ev), "rows": rows}


def baselines(run: Path, rows: list[dict]) -> None:
    side_of = {p["id"]: p["side"] for p in json.loads((run / "manifest.json").read_text())["players"]}
    for r in rows:
        if not r["judged"]:
            continue
        me, pos = r["me"], r["pos"]
        mates = [i for i in pos if i != r["from"] and side_of.get(i) == side_of.get(r["from"])
                 and 3 <= np.linalg.norm(pos[i] - me) <= 40]
        r["n_mates"] = len(mates)
        r["nearest"] = bool(mates) and min(mates, key=lambda i: np.linalg.norm(pos[i] - me)) == r["to"]
        r["random"] = (1 / len(mates)) if r["to"] in mates else 0.0
        r["random3"] = (min(3, len(mates)) / len(mates)) if r["to"] in mates else 0.0


if __name__ == "__main__":
    names = sys.argv[1:] or ["BUN2-08fd33_0", "BUN2-2e57b9_0"] + [f"SNGS-{n:03d}" for n in range(21, 31)]
    allrows = []
    print("| Run | Passes | Judged | Top option right | Among 3 shown | Nearest teammate | Random 1 | Random 3 |")
    print("|---|---|---|---|---|---|---|---|")
    for n in names:
        r = evaluate(Path("runs") / n)
        baselines(Path("runs") / n, r["rows"])
        j = [x for x in r["rows"] if x["judged"]]
        allrows += j
        def f(k, j=j):
            return f"{np.mean([x[k] for x in j]):.0%}" if j else "-"
        print(f"| {n} | {r['passes']} | {len(j)} | {f('top1')} | {f('shown')} | {f('nearest')} | {f('random')} "
              f"| {f('random3')} |")
    j = allrows
    print(f"| **all** | | {len(j)} | {np.mean([x['top1'] for x in j]):.0%} | {np.mean([x['shown'] for x in j]):.0%} "
          f"| {np.mean([x['nearest'] for x in j]):.0%} | {np.mean([x['random'] for x in j]):.0%} "
          f"| {np.mean([x['random3'] for x in j]):.0%} |")
    print(f"\nreceiver visible at the judged moment: {np.mean([x['receiver_visible'] for x in j]):.0%}; "
          f"median teammates in range: {np.median([x['n_mates'] for x in j]):.0f}")
