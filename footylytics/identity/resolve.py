"""Identity resolution for a run: fragments -> one id per player, with number and name.

1. relink: stitch tracker fragments by camera-compensated motion (+ appearance tie-break)
1b. appearance merge: identities with matching football fingerprints, never on screen together
2. vote:   jersey number per identity from fragment-level OCR reads
3. merge:  same team + same confident number + never on screen together -> same player
4. name:   (team, number) -> name from the lineup, if one is given

Reads frames.json, embeddings.npz and jersey_reads.json; rewrites frames.json and the
manifest's player list. Safe to re-run: it always starts from the tracker fragments
saved in fragments.json on first run.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from footylytics.identity import jersey
from footylytics.identity.embed import load as load_emb
from footylytics.identity.relink import identity_fingerprints, merge_by_appearance, relink
from footylytics.io.lineup import Lineup, load_lineup


def resolve_run(folder: str | Path, lineup: str | Path | Lineup | None = None) -> dict:
    folder = Path(folder)
    frag_path = folder / "fragments.json"
    if not frag_path.exists():                       # keep the raw tracker output so this can be re-run
        shutil.copy(folder / "frames.json", frag_path)
    frames = json.loads(frag_path.read_text())
    lu = load_lineup(lineup) if isinstance(lineup, str | Path) else lineup
    n_frag = len({d["id"] for f in frames for d in f["detections"]})

    emb = load_emb(folder)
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
    (folder / "manifest.json").write_text(json.dumps(m, indent=2))
    return {"fragments": n_frag, "identities": len(players),
            "numbered": sum(p["number"] is not None for p in players),
            "named": sum(p["name"] is not None for p in players)}
