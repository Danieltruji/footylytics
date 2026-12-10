"""Camera-cut test (PRD P0-4, P0-5).

Two scenarios, both built from existing runs (no detection needed):
  * gap:  wide -> close-up/replay -> wide. A 2 s or 5 s gap is removed from the middle of each
          clip and every tracker fragment is split at the cut (as a tracker reset would). The
          split pieces get freshly computed fingerprints, so they can't share one by construction.
          True ids on both sides come from the same clip's ground truth. This is the realistic case.
  * join: two clips of the same match and half, minutes apart, back to back. A stress test:
          positions are not continuous, so only appearance and jersey numbers can carry identity.
          Real players are matched across clips by SoccerNet's (team, jersey) labels.
Checked across each cut:
  * kept:   a real player has the same identity before and after the cut (correct carry-over)
  * switch: a real player gets a different identity after the cut (an ID switch)
  * wrong:  an identity before the cut continues on a *different* real player after it
Real players are recognised across clips by SoccerNet's (team, jersey) labels.
Also runs the cut detector on the real pixels around the join (P0-4).

  uv run python eval/cut_test.py
"""
from __future__ import annotations

import json
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))
from gsr import IOU_MATCH, iou, load_gt  # noqa: E402

from footylytics.identity import embed, jersey  # noqa: E402
from footylytics.identity.resolve import resolve_run  # noqa: E402

SEQ = ROOT / "data/soccernet/gamestate-2024/valid"
PAIRS = [(f"SNGS-0{n}", f"SNGS-0{n + 1}") for n in range(21, 28)] + [("SNGS-029", "SNGS-030")]
OFFSET_ID = 100000
CUT_GAP_S = 0.08


def team_centroids(frags: list[dict], emb: dict) -> dict[str, np.ndarray]:
    size, side = Counter(), defaultdict(Counter)
    for f in frags:
        for d in f["detections"]:
            size[d["id"]] += 1
            if d["side"] and d["role"] != "goalkeeper":
                side[d["id"]][d["side"]] += 1
    out = {}
    for s in ("home", "away"):
        ks = [k for k in emb if side[k] and side[k].most_common(1)[0][0] == s]
        v = sum(emb[k] * size[k] for k in ks)
        out[s] = v / (np.linalg.norm(v) + 1e-9)
    return out


def join(a: str, b: str, out: Path) -> dict:
    ra, rb = ROOT / "runs" / a, ROOT / "runs" / b
    fa = json.loads((ra / "fragments.json").read_text())
    fb = json.loads((rb / "fragments.json").read_text())
    ea, eb = embed.load(ra), embed.load(rb)
    # align "home"/"away" between the clips by team look (each run names its sides independently)
    ca, cb = team_centroids(fa, ea), team_centroids(fb, eb)
    crossed = float(ca["home"] @ cb["away"] + ca["away"] @ cb["home"])
    swap = crossed > float(ca["home"] @ cb["home"] + ca["away"] @ cb["away"])
    flip = {"home": "away", "away": "home", None: None}
    i_off = max(f["i"] for f in fa) + 2
    t_off = max(f["t"] for f in fa) + CUT_GAP_S
    s_off = max(f["shot"] for f in fa) + 1
    joined = list(fa)
    for f in fb:
        g = dict(f, i=f["i"] + i_off, t=round(f["t"] + t_off, 3), shot=f["shot"] + s_off)
        g["detections"] = [{**d, "id": d["id"] + OFFSET_ID, "side": flip[d["side"]] if swap else d["side"]}
                           for d in f["detections"]]
        joined.append(g)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "frames.json").write_text(json.dumps(joined))
    m = json.loads((ra / "manifest.json").read_text())
    m["name"], m["n_frames"] = out.name, len(joined)
    (out / "manifest.json").write_text(json.dumps(m))
    embed.save(out, {**ea, **{k + OFFSET_ID: v for k, v in eb.items()}})
    reads = jersey.load_reads(ra) + [{**r, "id": r["id"] + OFFSET_ID, "t": r["t"] + t_off}
                                     for r in jersey.load_reads(rb)]
    jersey.save_reads(out, reads)
    return {"i_off": i_off, "swap": swap}


def gt_identity(clip: str) -> dict[int, dict]:
    """GT frame -> list of people with a cross-clip key (team, jersey)."""
    return load_gt(SEQ / clip)


def main_identity(frames: list[dict], gt: dict, i_shift: int) -> dict[tuple, int]:
    """(team, jersey) -> the predicted identity that covers most of that real player's frames."""
    votes: dict[tuple, Counter] = defaultdict(Counter)
    for f in frames:
        g = [d for d in gt.get(f["i"] - i_shift, []) if d["role"] in ("player", "goalkeeper") and d["jersey"]]
        p = [d for d in f["detections"] if d["role"] != "referee"]
        if not g or not p:
            continue
        m = iou(np.array([d["box"] for d in p]), np.array([d["box"] for d in g]))
        r, c = linear_sum_assignment(-m)
        for i, j in zip(r, c, strict=True):
            if m[i, j] >= IOU_MATCH:
                votes[(g[j]["team"], g[j]["jersey"])][p[i]["id"]] += 1
    return {k: v.most_common(1)[0][0] for k, v in votes.items() if sum(v.values()) >= 10}


def cut_detected(a: str, b: str) -> tuple[bool, int]:
    """Run the cut detector over the last 25 frames of A then the first 25 of B (real pixels)."""
    import cv2

    from footylytics.ingest.shots import CutDetector

    det = CutDetector()
    fa = sorted((SEQ / a / "img1").glob("*.jpg"))[-25:]
    fb = sorted((SEQ / b / "img1").glob("*.jpg"))[:25]
    hits = [k for k, p in enumerate(fa + fb) if det(cv2.imread(str(p)))]
    return 25 in hits, len([h for h in hits if h != 25])


def make_gap(clip: str, t_cut: float, gap: float, out: Path) -> float:
    """Remove [t_cut, t_cut + gap) from a run and split fragments at the cut. Returns the cut time."""
    run = ROOT / "runs" / clip
    frags = json.loads((run / "fragments.json").read_text())
    kept = []
    for f in frags:
        if t_cut <= f["t"] < t_cut + gap:
            continue
        if f["t"] >= t_cut + gap:
            f = dict(f, shot=f["shot"] + 1,
                     detections=[{**d, "id": d["id"] + OFFSET_ID} for d in f["detections"]])
        kept.append(f)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "fragments.json").write_text(json.dumps(kept))
    (out / "frames.json").write_text(json.dumps(kept))
    shutil.copy(run / "manifest.json", out / "manifest.json")
    embed.embed_run(SEQ / clip / "img1", out, log=lambda *_: None)     # fresh fingerprints for the split pieces
    reads = [{**r, "id": r["id"] + OFFSET_ID} if r["t"] >= t_cut + gap else r
             for r in jersey.load_reads(run) if not t_cut <= r["t"] < t_cut + gap]
    jersey.save_reads(out, reads)
    return t_cut + gap


def track_identity(frames: list[dict], gt: dict) -> dict[int, int]:
    """GT track id -> the predicted identity covering most of that real player's frames."""
    votes: dict[int, Counter] = defaultdict(Counter)
    for f in frames:
        g = [d for d in gt.get(f["i"], []) if d["role"] in ("player", "goalkeeper")]
        p = [d for d in f["detections"] if d["role"] != "referee"]
        if not g or not p:
            continue
        m = iou(np.array([d["box"] for d in p]), np.array([d["box"] for d in g]))
        r, c = linear_sum_assignment(-m)
        for i, j in zip(r, c, strict=True):
            if m[i, j] >= IOU_MATCH:
                votes[g[j]["track"]][p[i]["id"]] += 1
    return {k: v.most_common(1)[0][0] for k, v in votes.items() if sum(v.values()) >= 10}


def carry(before: dict, after: dict) -> tuple[int, int, int, int]:
    both = sorted(set(before) & set(after))
    kept = sum(before[k] == after[k] for k in both)
    owner = {v: k for k, v in before.items()}
    wrong = sum(1 for k in after if after[k] in owner and owner[after[k]] != k)
    return len(both), kept, len(both) - kept, wrong


def run_gaps(gaps=(2.0, 5.0)) -> None:
    for gap in gaps:
        t = Counter()
        for n in range(21, 31):
            clip = f"SNGS-0{n}"
            out = ROOT / "runs" / f"gap{int(gap)}_{clip[-3:]}"
            t_after = make_gap(clip, 15.0, gap, out)
            resolve_run(out)
            frames = json.loads((out / "frames.json").read_text())
            gt = load_gt(SEQ / clip)
            pl, kept, sw, wrong = carry(track_identity([f for f in frames if f["t"] < 15.0], gt),
                                        track_identity([f for f in frames if f["t"] >= t_after], gt))
            t.update(players=pl, kept=kept, switch=sw, wrong=wrong, cuts=1)
        print(f"| gap {gap:.0f} s (10 cuts) | {t['players']} | {t['kept']} ({t['kept'] / max(t['players'], 1):.0%}) "
              f"| {t['switch'] / t['cuts']:.1f} | {t['wrong']} |")
        RESULTS[f"gap_{gap:.0f}s"] = dict(t)


RESULTS: dict = {}


def main():
    print("| Scenario | Players on both sides | Kept same ID | Switches per cut | Wrong carry-overs |")
    print("|---|---|---|---|---|")
    run_gaps()
    totals = Counter()
    for a, b in PAIRS:
        out = ROOT / "runs" / f"cut_{a[-3:]}_{b[-3:]}"
        info = join(a, b, out)
        resolve_run(out)
        frames = json.loads((out / "frames.json").read_text())
        before = main_identity([f for f in frames if f["i"] < info["i_off"]], gt_identity(a), 0)
        after = main_identity([f for f in frames if f["i"] >= info["i_off"]], gt_identity(b), info["i_off"])
        # team labels (left/right) are consistent within a half, so (team, jersey) is the same player
        pl, kept, sw, wrong = carry(before, after)
        found, false_cuts = cut_detected(a, b)
        totals.update(players=pl, kept=kept, switch=sw, wrong=wrong, cuts=1, found=int(found), false_cuts=false_cuts)
    t = totals
    print(f"| join, minutes apart (8 cuts) | {t['players']} | {t['kept']} ({t['kept'] / max(t['players'], 1):.0%}) "
          f"| {t['switch'] / t['cuts']:.1f} | {t['wrong']} |")
    print(f"\ncut detection on real pixels (P0-4): {t['found']}/{t['cuts']} joins found, "
          f"{t['false_cuts']} false cuts in the 25 frames either side")
    RESULTS["join"] = dict(totals)
    (ROOT / "eval/results").mkdir(parents=True, exist_ok=True)
    (ROOT / "eval/results/cut_test.json").write_text(json.dumps(RESULTS, indent=2))


if __name__ == "__main__":
    main()
