"""Pressure on the ball carrier: nearest defender distance and how fast he is closing."""
from __future__ import annotations

import numpy as np


def pressure_on_ball(carrier_pos, def_pos, def_vel) -> dict | None:
    """Returns {defender_index, distance_m, closing_mps} for the nearest defender, or None."""
    c = np.asarray(carrier_pos, dtype=float)
    d = np.asarray(def_pos, dtype=float)
    v = np.nan_to_num(np.asarray(def_vel, dtype=float))
    if len(d) == 0 or np.isnan(c).any():
        return None
    gaps = np.linalg.norm(d - c, axis=1)
    i = int(np.nanargmin(gaps))
    unit = (c - d[i]) / max(gaps[i], 1e-6)
    return {"defender_index": i, "distance_m": float(gaps[i]), "closing_mps": float(v[i] @ unit)}
