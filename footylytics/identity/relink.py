"""Stitch tracker fragments into one id per player (gap closing).

ByteTrack starts a new id whenever a player is lost for a moment (occlusion,
a missed detection, a crowded box), and sometimes starts a duplicate id for a
player while the old one is still alive. Here every fragment ("tracklet") that
ends is matched to at most one fragment that continues it, by solving a min-cost
assignment over all ends x starts at once (Hungarian): the classic gap-closing
step from cell and sports tracking.

A link A -> B is allowed only when:
  * same role group (referees only link to referees) and same team,
  * B starts after A ends (within MAX_GAP_S), or overlaps it briefly while standing
    in the same place (a duplicate id for the same player),
  * B's first foot point is close to where A was heading, measured in the image with
    the camera's motion cancelled through the pitch homographies (see link_cost), in
    units of box height, within a radius that grows with the gap.
Pitch coordinates are deliberately not used for this: their frame-to-frame jitter
(about a metre) is larger than a player's motion over a short gap.

Operates on run frames (dicts as written to frames.json), so it can be re-run on an
existing run without detection again.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import linear_sum_assignment

MAX_GAP_S = 1.5         # tuned on SNGS-021/022, see docs/roadmap.md
BASE_RADIUS = 2.0         # metres allowed right after the gap
RADIUS_PER_S = 2.5        # extra metres per second of gap (beyond the predicted motion)
MAX_OVERLAP_S = 1.0       # duplicate ids: overlap allowed if the two stay together
SAME_SPOT_M = 1.5         # "together" during an overlap
PX_RADIUS = 2.5           # box heights allowed right after the gap (image space, camera-compensated)
PX_RADIUS_PER_S = 1.0     # extra box heights per second of gap
APP_WEIGHT = 10.0        # cost per unit of (1 - cosine) between fragment fingerprints; 0 = motion only
NO_LINK = 1e6


@dataclass
class Tracklet:
    id: int
    group: str                     # "ref" or "player" (players and goalkeepers can link to each other)
    side: str | None
    t: list[float] = field(default_factory=list)
    xy: list = field(default_factory=list)       # pitch metres or None per detection
    box: list = field(default_factory=list)
    H: list = field(default_factory=list)        # frame homography (pixel -> pitch) or None per detection

    @property
    def start(self) -> float:
        return self.t[0]

    @property
    def end(self) -> float:
        return self.t[-1]

    def _known(self, first: bool, k: int = 4):
        idx = range(len(self.t)) if first else range(len(self.t) - 1, -1, -1)
        out = [(self.t[i], np.asarray(self.xy[i], float)) for i in idx if self.xy[i] is not None]
        return out[:k]

    def tail_state(self):
        """Last known position and velocity (m/s) from the last few known positions."""
        pts = self._known(False)
        if not pts:
            return None, None
        if len(pts) == 1:
            return pts[0][1], np.zeros(2)
        (t1, p1), (t0, p0) = pts[0], pts[-1]
        v = (p1 - p0) / max(t1 - t0, 1e-3)
        speed = np.linalg.norm(v)
        return pts[0][1], v * min(1.0, 8.0 / max(speed, 1e-6))   # cap at a sprint

    def head_pos(self):
        pts = self._known(True, k=2)
        return np.mean([p for _, p in pts], axis=0) if pts else None

    def pos_at(self, t: float):
        """Known pitch position at time t, if this tracklet has one."""
        for ti, p in zip(self.t, self.xy, strict=True):
            if abs(ti - t) < 1e-6 and p is not None:
                return np.asarray(p, float)
        return None


def _overlap_cost(a: Tracklet, b: Tracklet) -> float:
    """Duplicate-id case: B starts before A ends. Link only if they stay together while both exist."""
    shared = [t for t in b.t if a.start <= t <= a.end]
    if not shared or b.start - a.end < -MAX_OVERLAP_S or b.end <= a.end:
        return NO_LINK
    d = [np.linalg.norm(pa - pb) for t in shared
         if (pa := a.pos_at(t)) is not None and (pb := b.pos_at(t)) is not None]
    if not d or max(d) > SAME_SPOT_M:
        return NO_LINK
    return float(np.mean(d))


def _foot(box) -> np.ndarray:
    b = np.asarray(box, float)
    return np.array([(b[0] + b[2]) / 2, b[3]])


def _carry(p_px: np.ndarray, H_from, H_to) -> np.ndarray:
    """Move an image point from one frame to another, cancelling camera motion through the pitch plane."""
    if H_from is None or H_to is None:
        return p_px
    try:
        q = H_from @ np.array([p_px[0], p_px[1], 1.0])
        r = np.linalg.solve(H_to, q)
    except np.linalg.LinAlgError:
        return p_px
    return r[:2] / r[2] if abs(r[2]) > 1e-12 else p_px


def link_cost(a: Tracklet, b: Tracklet) -> float:
    """Image-space gap closing with camera-motion compensation.

    A's last foot point is carried into B's first frame through the pitch (H_a then H_b^-1),
    plus A's own recent image motion, and compared with B's first foot point in units of box height.
    Local calibration errors largely cancel because the two homographies are nearly the same.
    """
    if a.group != b.group or (a.side and b.side and a.side != b.side):
        return NO_LINK
    gap = b.start - a.end
    if gap <= 0:
        return _overlap_cost(a, b)
    if gap > MAX_GAP_S:
        return NO_LINK
    pa = _carry(_foot(a.box[-1]), a.H[-1], b.H[0])
    # A's own motion over its last few detections (also camera-compensated), extrapolated over the gap
    k = min(len(a.t) - 1, 4)
    if k >= 1:
        prev = _carry(_foot(a.box[-1 - k]), a.H[-1 - k], b.H[0])
        vel = (pa - prev) / max(a.t[-1] - a.t[-1 - k], 1e-3)
        pa = pa + vel * gap
    h = max((a.box[-1][3] - a.box[-1][1]), (b.box[0][3] - b.box[0][1]), 1.0)
    miss = float(np.linalg.norm(_foot(b.box[0]) - pa)) / h
    size = abs(np.log(max(b.box[0][3] - b.box[0][1], 1.0) / max(a.box[-1][3] - a.box[-1][1], 1.0)))
    if miss > PX_RADIUS + PX_RADIUS_PER_S * gap or size > 0.5:
        return NO_LINK
    return miss + 0.3 * gap + size


def relink(frames: list[dict], min_len: int = 1, emb: dict | None = None) -> tuple[list[dict], dict[int, int]]:
    """Return frames with stitched ids (renumbered 1..N) and the old id -> new id map.

    min_len: tracklets with fewer detections than this are dropped as likely false positives.
    Where a duplicate id overlapped its player, the duplicate's detections are dropped.
    """
    tr = build_tracklets(frames)
    keep = {k: t for k, t in tr.items() if len(t.t) >= min_len}
    ids = sorted(keep, key=lambda k: keep[k].start)
    n = len(ids)
    succ: dict[int, int] = {}
    if n > 1:
        C = np.full((n, n), NO_LINK)
        for i, a in enumerate(ids):
            for j, b in enumerate(ids):
                if i != j:
                    C[i, j] = link_cost(keep[a], keep[b])
                    if C[i, j] < NO_LINK and emb and APP_WEIGHT and a in emb and b in emb:
                        C[i, j] += APP_WEIGHT * (1.0 - float(emb[a] @ emb[b]))
        r, c = linear_sum_assignment(C)
        succ = {ids[i]: ids[j] for i, j in zip(r, c, strict=True) if C[i, j] < NO_LINK}

    has_pred = set(succ.values())
    new_of: dict[int, int] = {}
    nid = 0
    for k in ids:
        if k in has_pred:
            continue
        nid += 1
        cur = k
        while cur is not None and cur not in new_of:
            new_of[cur] = nid
            cur = succ.get(cur)

    votes: dict[int, list] = defaultdict(list)
    for k, t in keep.items():
        if t.side and k in new_of:
            votes[new_of[k]] += [t.side] * len(t.t)
    side_of = {i: max(set(v), key=v.count) for i, v in votes.items()}

    out = []
    for f in frames:
        f2 = dict(f)
        dets, used = [], set()
        for d in sorted(f["detections"], key=lambda d: -d.get("conf", 1.0)):
            nid_ = new_of.get(d["id"])
            if nid_ is None or nid_ in used:      # unknown, or a duplicate of an identity already in this frame
                continue
            used.add(nid_)
            d2 = dict(d)
            d2["id"] = nid_
            if d2["role"] != "referee":
                d2["side"] = side_of.get(nid_, d2["side"])
            dets.append(d2)
        f2["detections"] = dets
        out.append(f2)
    return out, new_of


def build_tracklets(frames: list[dict]) -> dict[int, Tracklet]:
    tr: dict[int, Tracklet] = {}
    for f in frames:
        for d in f["detections"]:
            t = tr.get(d["id"])
            if t is None:
                group = "ref" if d["role"] == "referee" else "player"
                t = tr[d["id"]] = Tracklet(d["id"], group, d["side"])
            t.t.append(f["t"])
            t.xy.append(d["xy"])
            t.box.append(d["box"])
            t.H.append(None if f.get("homography") is None else np.asarray(f["homography"], float))
    return tr

