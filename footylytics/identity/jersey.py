"""Jersey numbers: read them on large crops, vote per identity, map to lineup names.

Measured on SoccerNet (300 labelled crops): EasyOCR reads a number on ~25% of
crops taller than 120 px, 75% of those reads correct, and almost nothing below
100 px. So we only read large crops, rate-limit reads per fragment, and decide
a player's number by a confidence-weighted vote over the whole identity.

Numbers also stitch identities that motion could not: two identities of the
same team with the same confident number that are never on screen together are
one player (works across camera cuts too).
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

MIN_H = 100              # pixels: smaller crops are unreadable at broadcast resolution
MIN_READ_CONF = 0.3
READ_EVERY_S = 0.16      # read a large crop about every other processed frame: numbers are only legible
                         # in the moments a player's back is turned (diagnosis: 29% -> 36% correctly named)
MAX_READS = 120          # per fragment
MIN_VOTE = 0.8           # summed confidence needed to accept a number
MIN_SHARE = 0.6          # winning number's share of the identity's votes


class JerseyReader:
    def __init__(self, models_dir: str | Path = "models/easyocr"):
        import easyocr

        self.reader = easyocr.Reader(["en"], gpu=False, model_storage_directory=str(models_dir), verbose=False)

    def __call__(self, frame_bgr: np.ndarray, box) -> tuple[int, float] | None:
        """Best (number, confidence) read from the shirt area of one player box, or None."""
        import cv2

        crop = shirt_window(frame_bgr, box)
        if crop is None:
            return None
        crop = cv2.resize(crop, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC)
        res = [(t, float(c)) for _, t, c in self.reader.readtext(crop, allowlist="0123456789", detail=1)
               if 1 <= len(t) <= 2 and t[0] != "0"]
        if not res:
            return None
        t, c = max(res, key=lambda r: r[1])
        return (int(t), c) if c >= MIN_READ_CONF else None


def shirt_window(frame_bgr: np.ndarray, box) -> np.ndarray | None:
    """The shirt area where numbers sit: 15-60% down the box, full box width."""
    x1, y1, x2, y2 = (int(v) for v in box)
    h = y2 - y1
    crop = frame_bgr[max(y1 + int(0.15 * h), 0): y1 + int(0.6 * h), max(x1, 0): max(x2, 0)]
    return crop if crop.size else None


class ReadScheduler:
    """Decides which detections are worth an OCR call (large, not read recently, under the cap)."""

    def __init__(self, every_s: float = READ_EVERY_S, max_reads: int = MAX_READS, min_h: float = MIN_H):
        self.every_s, self.max_reads, self.min_h = every_s, max_reads, min_h
        self.last: dict[int, float] = {}
        self.count: dict[int, int] = defaultdict(int)

    def wants(self, frag_id: int, t: float, box) -> bool:
        if box[3] - box[1] < self.min_h or self.count[frag_id] >= self.max_reads:
            return False
        if t - self.last.get(frag_id, -1e9) < self.every_s:
            return False
        self.last[frag_id] = t
        self.count[frag_id] += 1
        return True


def save_reads(folder: str | Path, reads: list[dict]) -> None:
    (Path(folder) / "jersey_reads.json").write_text(json.dumps(reads))


def load_reads(folder: str | Path) -> list[dict]:
    p = Path(folder) / "jersey_reads.json"
    return json.loads(p.read_text()) if p.exists() else []


def vote(reads: list[dict], new_of: dict[int, int], valid: dict[str, set[int]] | None = None,
         side_of: dict[int, str] | None = None) -> dict[int, tuple[int, float]]:
    """Identity id -> (number, confidence 0..1) from fragment-level reads.

    valid: per side, numbers on the team sheet; reads not on it are discarded.
    """
    tally: dict[int, dict[int, float]] = defaultdict(lambda: defaultdict(float))
    for r in reads:
        ident = new_of.get(r["id"])
        if ident is None:
            continue
        if valid and side_of and side_of.get(ident) in valid and r["number"] not in valid[side_of[ident]]:
            continue
        tally[ident][r["number"]] += r["conf"]
    out = {}
    for ident, t in tally.items():
        num, score = max(t.items(), key=lambda kv: kv[1])
        total = sum(t.values())
        if score >= MIN_VOTE and score / total >= MIN_SHARE:
            out[ident] = (num, round(min(1.0, score / 3.0) * score / total, 3))
    return out


def merge_by_number(frames: list[dict], numbers: dict[int, tuple[int, float]]) -> tuple[list[dict], dict[int, int]]:
    """Merge identities on the same team with the same number that never appear in the same frame."""
    span: dict[int, set] = defaultdict(set)
    side: dict[int, str] = {}
    for f in frames:
        for d in f["detections"]:
            span[d["id"]].add(f["i"])
            if d["side"]:
                side.setdefault(d["id"], d["side"])
    groups: dict[tuple, list[int]] = defaultdict(list)
    for ident, (num, _) in numbers.items():
        if ident in side:
            groups[(side[ident], num)].append(ident)
    remap: dict[int, int] = {}
    for _key, ids in groups.items():
        ids = sorted(ids, key=lambda i: -numbers[i][1])          # strongest read first
        kept: list[int] = []
        for i in ids:
            target = next((k for k in kept if not (span[k] & span[i])), None)
            if target is None:
                kept.append(i)
            else:
                remap[i] = target
                span[target] |= span[i]
    if not remap:
        return frames, {}
    out = []
    for f in frames:
        f2 = dict(f)
        f2["detections"] = [{**d, "id": remap.get(d["id"], d["id"])} for d in f["detections"]]
        out.append(f2)
    return out, remap


def read_run(clip: str | Path, folder: str | Path, every_s: float = READ_EVERY_S, max_reads: int = MAX_READS,
             min_h: float = MIN_H, out_name: str = "jersey_reads.json", log=print) -> list[dict]:
    """OCR jersey numbers for an existing run (fragment ids as in fragments.json), from its clip.

    The schedule mirrors the pipeline (class "player" only); every_s / max_reads / min_h let you try
    other schedules, and out_name keeps a variant beside the run's own reads for comparison.
    """
    from footylytics.ingest.reader import open_clip

    src = Path(folder) / "fragments.json"          # raw tracker fragments, if identity has already run
    if not src.exists():
        src = Path(folder) / "frames.json"
    frames = {f["i"]: f for f in json.loads(src.read_text())}
    ocr = JerseyReader()
    sched, reads = ReadScheduler(every_s, max_reads, min_h), []
    _, imgs = open_clip(clip)
    last = max(frames)
    for i, img in enumerate(imgs):
        if i > last:
            break
        f = frames.get(i)
        if f is None:
            continue
        todo = [d for d in f["detections"] if d["role"] == "player" and sched.wants(d["id"], f["t"], d["box"])]
        for d in todo:
            r = ocr(img, d["box"])
            if r:
                reads.append({"id": d["id"], "t": f["t"], "number": r[0], "conf": round(r[1], 3)})
    (Path(folder) / out_name).write_text(json.dumps(reads))
    attempts = sum(sched.count.values())
    log(f"jersey reads (every {every_s}s, max {max_reads}): {len(reads)} from {attempts} attempts")
    return reads
