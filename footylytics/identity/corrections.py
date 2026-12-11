"""Analyst corrections (exported by the viewer) applied to a run.

Format, shared with viewer/src/lib/corrections.js:
{
  "version": 1, "run": "<name>",
  "players":  {"<id>": {"name": "R. Jiménez", "number": 9, "side": "home"}},
  "merges":   {"<fromId>": <toId>},
  "referees": [<id>, ...]
}
Ids are the identity ids of the resolved run. Identity resolution is deterministic, so
resolve_run re-applies run/corrections.json at the end of every run. If the identity
algorithm itself changes, ids can shift and old corrections may need redoing.
"""
from __future__ import annotations

import json
from pathlib import Path


def load(folder: str | Path) -> dict | None:
    p = Path(folder) / "corrections.json"
    return json.loads(p.read_text()) if p.exists() else None


def resolve_id(c: dict, i):
    merges = {int(k): int(v) for k, v in c.get("merges", {}).items()}
    seen = set()
    while i in merges and i not in seen:
        seen.add(i)
        i = merges[i]
    return i


def apply(frames: list[dict], players: list[dict], c: dict) -> tuple[list[dict], list[dict]]:
    """Return corrected copies of frames and the manifest's player list."""
    refs = {resolve_id(c, int(r)) for r in c.get("referees", [])}
    out = []
    for f in frames:
        seen, dets = set(), []
        for d in f["detections"]:
            nid = resolve_id(c, d["id"])
            if nid in seen:                     # two boxes merged onto one id in the same frame: keep the first
                continue
            seen.add(nid)
            d2 = {**d, "id": nid}
            if nid in refs:
                d2["role"], d2["side"] = "referee", None
            dets.append(d2)
        out.append({**f, "detections": dets})
    by_id: dict[int, dict] = {}
    for p in players:
        nid = resolve_id(c, p["id"])
        if nid in refs:
            continue
        keep = by_id.get(nid)
        by_id[nid] = {**p, "id": nid} if keep is None or keep.get("number") is None else keep
    for k, v in c.get("players", {}).items():
        nid = resolve_id(c, int(k))
        base = by_id.get(nid, {"id": nid, "side": v.get("side"), "number_conf": 0.0})
        by_id[nid] = {**base, **{kk: vv for kk, vv in v.items() if kk in ("name", "number", "side")},
                      "id": nid, "provisional": False, "corrected": True}
    return out, sorted(by_id.values(), key=lambda p: p["id"])
