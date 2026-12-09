"""Expected goals from shot distance and angle (logistic regression).

`XGModel.default()` uses hand-set prior coefficients so the pipeline works out
of the box; they are a placeholder, not a fitted model. `fit` trains on real
shots (e.g. StatsBomb open data via `scripts/train_xg.py`), and the fitted
coefficients replace the prior once saved.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

from .geometry import Pitch
from .value import shot_angle


@dataclass
class XGModel:
    intercept: float
    w_dist: float
    w_angle: float
    source: str = "prior"

    @classmethod
    def default(cls) -> XGModel:
        return cls(intercept=-1.2, w_dist=-0.11, w_angle=1.4, source="hand-set prior (not fitted)")

    def predict(self, shot_xy, pitch: Pitch = Pitch()) -> np.ndarray:
        xy = np.atleast_2d(np.asarray(shot_xy, dtype=float))
        dist = np.hypot(pitch.half_l - xy[:, 0], xy[:, 1])
        ang = shot_angle(xy, pitch)
        z = self.intercept + self.w_dist * dist + self.w_angle * ang
        return 1.0 / (1.0 + np.exp(-z))

    @classmethod
    def fit(cls, shot_xy, goal: np.ndarray, pitch: Pitch = Pitch(), source: str = "fitted") -> XGModel:
        from sklearn.linear_model import LogisticRegression

        xy = np.asarray(shot_xy, dtype=float)
        X = np.column_stack([np.hypot(pitch.half_l - xy[:, 0], xy[:, 1]), shot_angle(xy, pitch)])
        lr = LogisticRegression().fit(X, np.asarray(goal, dtype=int))
        return cls(float(lr.intercept_[0]), float(lr.coef_[0, 0]), float(lr.coef_[0, 1]), source)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(json.dumps(asdict(self), indent=2))

    @classmethod
    def load(cls, path: str | Path | None) -> XGModel:
        if path and Path(path).exists():
            return cls(**json.loads(Path(path).read_text()))
        return cls.default()
