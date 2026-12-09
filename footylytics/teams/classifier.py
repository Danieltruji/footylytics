"""Split players into two teams by kit colour.

v1 uses colour, not a learned embedding: take the shirt region of each player
crop, drop grass-coloured pixels, describe what is left by its mean colour in
CIE Lab plus a small hue histogram, and cluster into two groups with KMeans.
Labels are voted per track so one bad crop does not flip a player.
Goalkeepers wear different kits, so they are assigned to the team whose
outfield players are nearest on the pitch (or by which half they stand in).
If accuracy is not good enough, swap the feature for SigLIP embeddings (plan).
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np


def shirt_feature(frame: np.ndarray, box: np.ndarray) -> np.ndarray | None:
    import cv2

    x1, y1, x2, y2 = box.astype(int)
    h, w = y2 - y1, x2 - x1
    if h < 20 or w < 8:
        return None
    crop = frame[max(y1 + int(0.15 * h), 0):y1 + int(0.5 * h), max(x1 + int(0.2 * w), 0):x2 - int(0.2 * w)]
    if crop.size == 0:
        return None
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).reshape(-1, 3)
    grass = (hsv[:, 0] > 30) & (hsv[:, 0] < 90) & (hsv[:, 1] > 60)
    keep = ~grass
    if keep.sum() < 10:
        return None
    lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB).reshape(-1, 3)[keep].astype(float)
    hue = np.histogram(hsv[keep, 0], bins=12, range=(0, 180))[0].astype(float)
    hue /= hue.sum() + 1e-9
    return np.concatenate([lab.mean(axis=0) / 255.0, np.median(lab, axis=0) / 255.0, 0.5 * hue])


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
