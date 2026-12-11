"""Identity resolution for a run: fragments -> one id per player, with number and name.

0. referees: fragments whose fingerprint matches neither team become the referee
1. relink: stitch tracker fragments by camera-compensated motion (+ appearance tie-break)
1b. appearance merge: identities with matching football fingerprints, never on screen together
2. vote:   jersey number per identity from fragment-level OCR reads
3. merge:  same team + same confident number + never on screen together -> same player
4. name:   (team, number) -> name from the lineup, if one is given
5. corrections: run/corrections.json from the viewer (rename, merge, referee) is applied last

Reads frames.json, embeddings.npz and jersey_reads.json; rewrites frames.json and the
manifest's player list. Safe to re-run: it always starts from the tracker fragments
saved in fragments.json on first run.
"""
from __future__ import annotations

import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from footylytics.identity import corrections as corr
from footylytics.identity import jersey
from footylytics.identity.embed import load as load_emb
from footylytics.identity.relink import identity_fingerprints, merge_by_appearance, relink
from footylytics.io.lineup import Lineup, load_lineup

REF_SIMILARITY = 0.65     # fragments this unlike both teams' look are the referee (measured: catches 91%
                          # of referees, flags 0.7% of players, on the 10 held-out clips)


def flag_referees(frames: list[dict], emb: dict[int, np.ndarray]) -> tuple[list[dict], set[int]]:
    """Mark fragments whose football fingerprint matches neither team as the referee.

    The detector often labels the referee a player, and the colour clustering then puts them
    on a team. Keepers also look unlike their team, so fragments often labelled goalkeeper are left alone.
    """
    size, side, role = Counter(), defaultdict(Counter), defaultdict(Counter)
    for f in frames:
        for d in f["detections"]:
            size[d["id"]] += 1
            role[d["id"]][d["role"]] += 1
            if d["side"]:
                side[d["id"]][d["side"]] += 1
    team = {k: v.most_common(1)[0][0] for k, v in side.items()}
    cand = [k for k in emb if team.get(k) and role[k]["goalkeeper"] < 0.25 * size[k]]
    if len({team[k] for k in cand}) < 2:
        return frames, set()
    cent = {}
    for _ in range(2):          # robust team centroids: second pass drops the obvious outliers (referees)
        for s in ("home", "away"):
            ks = [k for k in cand if team[k] == s and (s not in cent or float(emb[k] @ cent[s]) >= REF_SIMILARITY)]
            v = sum(emb[k] * size[k] for k in ks)
            cent[s] = v / (np.linalg.norm(v) + 1e-9)
    refs = {k for k in cand if max(float(emb[k] @ cent["home"]), float(emb[k] @ cent["away"])) < REF_SIMILARITY}
    if not refs:
        return frames, refs
    out = []
    for f in frames:
        f2 = dict(f)
        f2["detections"] = [{**d, "role": "referee", "side": None} if d["id"] in refs else d for d in f["detections"]]
        out.append(f2)
    return out, refs


def resolve_run(folder: str | Path, lineup: str | Path | Lineup | None = None) -> dict:
    folder = Path(folder)
    frag_path = folder / "fragments.json"
    if not frag_path.exists():                       # keep the raw tracker output so this can be re-run
        shutil.copy(folder / "frames.json", frag_path)
    frames = json.loads(frag_path.read_text())
    lu = load_lineup(lineup) if isinstance(lineup, str | Path) else lineup
    n_frag = len({d["id"] for f in frames for d in f["detections"]})

    emb = load_emb(folder)
    frames, refs = flag_referees(frames, emb)
    stitched, new_of = relink(frames, emb=emb)
    # appearance merge: long gaps and camera cuts, where motion can't link fragments
    stitched, app_remap = merge_by_appearance(stitched, identity_fingerprints(frames, new_of, emb))
    new_of = {k: app_remap.get(v, v) for k, v in new_of.items()}
    side_of = {}
    for f in stitched:
        for d in f["detections"]:
            if d["side"]:
                side_of.setdefault(d["id"], d["side"])
    valid = {s: lu.valid_numbers(s) for s in ("home", "away")} if lu else None
    numbers = jersey.vote(jersey.load_reads(folder), new_of, valid, side_of)
    merged, remap = jersey.merge_by_number(stitched, numbers)
    numbers = {remap.get(i, i): v for i, v in sorted(numbers.items(), key=lambda kv: kv[1][1])}

    (folder / "frames.json").write_text(json.dumps(merged, separators=(",", ":")))
    m = json.loads((folder / "manifest.json").read_text())
    players = []
    for i in sorted({d["id"] for f in merged for d in f["detections"] if d["role"] != "referee"}):
        side = side_of.get(i) or next((side_of[k] for k, v in remap.items() if v == i and k in side_of), None)
        if side is None:
            continue
        num, conf = numbers.get(i, (None, 0.0))
        players.append({"id": i, "side": side, "number": num,
                        "name": lu.name(side, num) if lu and num is not None else None,
                        "number_conf": conf, "provisional": num is None})
    m["players"] = players
    if lu:
        m["home"], m["away"] = lu.home, lu.away
    c = corr.load(folder)            # analyst corrections from the viewer win over the model
    if c:
        merged, m["players"] = corr.apply(merged, m["players"], c)
        (folder / "frames.json").write_text(json.dumps(merged, separators=(",", ":")))
        players = m["players"]
    (folder / "manifest.json").write_text(json.dumps(m, indent=2))
    return {"fragments": n_frag, "referee_fragments": len(refs), "identities": len(players),
            "numbered": sum(p["number"] is not None for p in players),
            "named": sum(p["name"] is not None for p in players)}
