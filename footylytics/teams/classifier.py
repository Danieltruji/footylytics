"""Split players into two teams by kit colour.

v1 uses colour, not a learned embedding: take the shirt region of each player
crop, drop background pixels, describe what is left by its mean colour in
CIE Lab plus a small hue histogram, and cluster into two groups with KMeans.
The background colour comes from the crop's own side edges, not from a fixed
"green" range: a fixed range also removed neon-green kits (08fd33).
Labels are voted per track so one bad crop does not flip a player.
Goalkeepers wear different kits, so they are assigned to the team whose
outfield players are nearest on the pitch (or by which half they stand in).
If accuracy is not good enough, swap the feature for SigLIP embeddings (plan).
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

BG_DIST = 28.0   # Lab distance from the background colour for a pixel to count as shirt


def shirt_pixels(frame: np.ndarray, box: np.ndarray) -> np.ndarray | None:
    """The torso's Lab pixels, background removed; None if the crop is too small.

    The background colour is the median of the crop's left and right edges (grass, in
    practice, whatever its shade), and torso pixels close to it are dropped.
    """
    import cv2

    x1, y1, x2, y2 = np.asarray(box).astype(int)
    h, w = y2 - y1, x2 - x1
    if h < 20 or w < 8:
        return None
    top = frame[max(y1, 0):y1 + int(0.5 * h), max(x1, 0):x2]
    if top.shape[0] < 6 or top.shape[1] < 5:
        return None
    lab = cv2.cvtColor(top, cv2.COLOR_BGR2LAB).astype(np.float32)
    e = max(1, int(0.12 * top.shape[1]))
    bg = np.median(np.concatenate([lab[:, :e].reshape(-1, 3), lab[:, -e:].reshape(-1, 3)]), axis=0)
    torso = lab[int(0.3 * top.shape[0]):, int(0.2 * top.shape[1]):top.shape[1] - int(0.2 * top.shape[1])].reshape(-1, 3)
    px = torso[np.linalg.norm(torso - bg, axis=1) > BG_DIST]
    return px if len(px) >= 10 else None


def shirt_feature(frame: np.ndarray, box: np.ndarray) -> np.ndarray | None:
    """Mean and median Lab colour of the torso plus a hue histogram, background removed.

    Measured on the 10 SoccerNet clips: 98.0% per crop, 100% per track, the same as the fixed
    green rule it replaces, which failed on neon kits.
    """
    import cv2

    px = shirt_pixels(frame, box)
    if px is None:
        return None
    bgr = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_LAB2BGR)
    hue = np.histogram(cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, 0, 0], bins=12, range=(0, 180))[0].astype(float)
    hue /= hue.sum() + 1e-9
    return np.concatenate([px.mean(axis=0) / 255.0, np.median(px, axis=0) / 255.0, 0.5 * hue])


class TeamClassifier:
    """Fit on sampled crops, then label tracks. Team 0 / 1 (mapped to home/away later)."""

    def __init__(self, seed: int = 0):
        self.seed = seed
        self.km = None

    def fit(self, feats: np.ndarray) -> TeamClassifier:
        from sklearn.cluster import KMeans

        self.km = KMeans(n_clusters=2, n_init=10, random_state=self.seed).fit(feats)
        return self

    def predict(self, feats: np.ndarray) -> np.ndarray:
        return self.km.predict(feats)

    def confidence(self, feats: np.ndarray) -> np.ndarray:
        """Margin between the two cluster distances, 0..1."""
        d = self.km.transform(feats)
        return np.abs(d[:, 0] - d[:, 1]) / (d.sum(axis=1) + 1e-9)


def team_switches(times: np.ndarray, labels: np.ndarray, conf: np.ndarray,
                  min_s: float = 1.0, min_conf: float = 0.1) -> list[float]:
    """Times where a track's shirt colour changes team for good: the tracker swapped people.

    ByteTrack can hand a track from one player to another when they cross, and a whole-track
    vote then puts the second player on the first one's team (2e57b9 @ 0:04: the deepest
    defender, in white, counted as home). Confident samples are grouped into runs of one
    label; runs shorter than min_s seconds (an opponent passing in front of the shirt) are
    absorbed into their neighbours; each remaining change of label is a switch. Returned
    times are midway between the last sample of one run and the first of the next.
    """
    order = np.argsort(times)
    keep = conf[order] >= min_conf
    t, lab = np.asarray(times, float)[order][keep], np.asarray(labels)[order][keep]
    runs: list[list] = []                       # [label, first index, last index]
    for k, label in enumerate(lab):
        if runs and runs[-1][0] == label:
            runs[-1][2] = k
        else:
            runs.append([label, k, k])
    while len(runs) > 1:                        # absorb the shortest run below min_s into its neighbours
        short = [r for r in runs if t[r[2]] - t[r[1]] < min_s]
        if not short:
            break
        r = min(short, key=lambda r: t[r[2]] - t[r[1]])
        j = runs.index(r)
        runs.pop(j)
        if 0 < j < len(runs) and runs[j - 1][0] == runs[j][0]:     # neighbours now touch: join them
            runs[j - 1][2] = runs.pop(j)[2]
        elif j < len(runs) and j == 0:
            runs[0][1] = r[1]
        else:
            runs[j - 1][2] = max(runs[j - 1][2], r[2])
    return [float((t[a[2]] + t[b[1]]) / 2) for a, b in zip(runs, runs[1:], strict=False)]


def vote(labels_by_track: dict[int, list[int]]) -> dict[int, int]:
    """Majority team label per track id."""
    return {t: Counter(ls).most_common(1)[0][0] for t, ls in labels_by_track.items() if ls}


def assign_goalkeepers(gk_xy: dict[int, np.ndarray], team_xy: dict[int, list[np.ndarray]]) -> dict[int, int]:
    """Goalkeeper track -> team: the team whose mean outfield x is on the keeper's side of the pitch."""
    centres = {t: np.mean(np.asarray(v), axis=0) for t, v in team_xy.items() if v}
    out = {}
    for gid, xy in gk_xy.items():
        if len(centres) < 2:
            continue
        # a keeper defends the goal on his own team's side: compare signs of x
        out[gid] = min(centres, key=lambda t: abs(np.sign(xy[0]) * 30 - centres[t][0]))
    return out


def collect(labels: defaultdict, track_ids, preds) -> None:
    for t, p in zip(track_ids, preds, strict=True):
        labels[int(t)].append(int(p))
