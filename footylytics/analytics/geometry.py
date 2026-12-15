"""Pitch geometry shared by every analytics module.

Coordinates are metres with the pitch centre at (0, 0); x runs along the length,
y across. Analytics functions expect positions oriented so the attacking team
plays towards +x.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Pitch:
    length: float = 105.0
    width: float = 68.0
    cell: float = 2.0  # metres per grid cell for pitch-control / value surfaces

    @property
    def half_l(self) -> float:
        return self.length / 2

    @property
    def half_w(self) -> float:
        return self.width / 2

    @property
    def gx(self) -> np.ndarray:
        return np.arange(-self.half_l + self.cell / 2, self.half_l, self.cell)

    @property
    def gy(self) -> np.ndarray:
        return np.arange(-self.half_w + self.cell / 2, self.half_w, self.cell)

    def grid(self) -> np.ndarray:
        """Cell centres, shape (ny, nx, 2)."""
        return np.stack(np.meshgrid(self.gx, self.gy, indexing="xy"), axis=-1)


GOAL_WIDTH = 7.32


def seg_dist(points: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Distance from each point to segment a->b, and the projection t in [0, 1]."""
    points = np.atleast_2d(points)
    ab = b - a
    l2 = max(float(ab @ ab), 1e-9)
    t = np.clip(((points - a) @ ab) / l2, 0, 1)
    proj = a + t[:, None] * ab
    return np.linalg.norm(points - proj, axis=1), t
