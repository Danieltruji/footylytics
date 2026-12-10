"""Jersey-naming funnel: where do real players drop out of the jersey pipeline?

Usage: uv run python eval/jersey_funnel.py [clips...]   (default SNGS-021..030)

For every real player with a SoccerNet jersey label, follow them through each stage, using
only artifacts already saved in the run (fragments.json, jersey_reads.json, frames.json,
manifest.json), so it runs in seconds and is deterministic:
  1. detected      matched (IoU >= 0.5) by one of our detections in some frame
  2. large         ...in a crop tall enough for OCR (>= jersey.MIN_H px)
  3. attempted     an OCR read was attempted on one of their crops. Only successful reads are saved,
                   so attempts are replayed with the pipeline's own ReadScheduler and class filter
                   (the pipeline only reads detections of class "player")
  4. read          OCR returned any number for one of their crops
  5. read_right    OCR returned their *correct* number at least once
  6. numbered      their main identity (most frames) carries a number after voting
  7. named_right   ...and it is the correct number                    <- the P0-6 symptom
Exits non-zero if named_right < TARGET, so it goes red on the bug.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gsr import IOU_MATCH, iou, load_gt  # noqa: E402

from footylytics.identity import jersey  # noqa: E402

SEQ = Path("data/soccernet/gamestate-2024/valid")
TARGET = 0.70
STAGES = ["players", "detected", "large", "attempted", "read", "read_right", "numbered", "named_right"]


def match(dets: list[dict], gts: list[dict]) -> dict[int, dict]:
    """detection index -> gt person, by IoU."""
    if not dets or not gts:
        return {}
    m = iou(np.array([d["box"] for d in dets]), np.array([g["box"] for g in gts]))
    r, c = linear_sum_assignment(-m)
    return {i: gts[j] for i, j in zip(r, c, strict=True) if m[i, j] >= IOU_MATCH}


def funnel(clip: str) -> tuple[Counter, list[dict]]:
    run = Path("runs") / clip
    gt = load_gt(SEQ / clip)
    frags = json.loads((run / "fragments.json").read_text())
    frames = json.loads((run / "frames.json").read_text())
    reads = jersey.load_reads(run)
    numbers = {p["id"]: p["number"] for p in json.loads((run / "manifest.json").read_text())["players"]
               if p.get("number") is not None}

    key = lambda g: (g["team"], int(g["jersey"]))  # noqa: E731   real player across the clip
    players = {key(g) for dets in gt.values() for g in dets
               if g["role"] in ("player", "goalkeeper") and g["jersey"] and g["team"]}
    st = {k: set() for k in STAGES[1:]}
    frag_owner: dict[tuple[int, float], tuple] = {}      # (fragment id, t) -> real player
    sched = jersey.ReadScheduler()                          # replay the pipeline's read decisions
    for f in frags:
        g = [x for x in gt.get(f["i"], []) if x["role"] in ("player", "goalkeeper") and x["jersey"] and x["team"]]
        owners = match(f["detections"], g)
        for i, gg in owners.items():
            k = key(gg)
            st["detected"].add(k)
            d = f["detections"][i]
            if d["box"][3] - d["box"][1] >= jersey.MIN_H:
                st["large"].add(k)
            frag_owner[(d["id"], round(f["t"], 2))] = k
        for i, d in enumerate(f["detections"]):     # same filter as the pipeline: class "player" only
            if d["role"] == "player" and sched.wants(d["id"], f["t"], d["box"]) and i in owners:
                st["attempted"].add(key(owners[i]))
    detail = []
    for r in reads:
        k = frag_owner.get((r["id"], round(r["t"], 2)))
        if k is None:
            detail.append({"clip": clip, "player": None, "read": r["number"], "conf": r["conf"], "right": None})
            continue
        st["read"].add(k)
        right = r["number"] == k[1]
        if right:
            st["read_right"].add(k)
        detail.append({"clip": clip, "player": k, "read": r["number"], "conf": r["conf"], "right": right})
    main = defaultdict(Counter)
    for f in frames:
        g = [x for x in gt.get(f["i"], []) if x["role"] in ("player", "goalkeeper") and x["jersey"] and x["team"]]
        for i, gg in match(f["detections"], g).items():
            main[key(gg)][f["detections"][i]["id"]] += 1
    for k, c in main.items():
        ident = c.most_common(1)[0][0]
        if ident in numbers:
            st["numbered"].add(k)
            if numbers[ident] == k[1]:
                st["named_right"].add(k)
    out = Counter(players=len(players), **{s: len(v & players) for s, v in st.items()})
    return out, detail


def main(clips: list[str]) -> int:
    tot, details = Counter(), []
    for c in clips:
        f, d = funnel(c)
        tot.update(f)
        details += d
    n = tot["players"]
    print(f"{'stage':12s} {'players':>8s} {'share':>7s}")
    for s in STAGES:
        print(f"{s:12s} {tot[s]:8d} {tot[s] / n:7.0%}")
    rd = [d for d in details if d["right"] is not None]
    print(f"\nOCR reads saved: {len(details)} | attributable to a labelled player: {len(rd)} | "
          f"correct: {sum(d['right'] for d in rd)} ({sum(d['right'] for d in rd) / max(len(rd), 1):.0%})")
    share = tot["named_right"] / n
    print(f"\nnamed_right {share:.0%} vs target {TARGET:.0%} -> {'GREEN' if share >= TARGET else 'RED'}")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/jersey_funnel.json").write_text(json.dumps(dict(tot), indent=2))
    return 0 if share >= TARGET else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or [f"SNGS-{n:03d}" for n in range(21, 31)]))
