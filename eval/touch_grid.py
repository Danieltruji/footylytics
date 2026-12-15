"""Compare possession rules end to end on Metrica: passes and lost balls vs the hand-logged events.

Usage: uv run python eval/touch_grid.py GAME [BALL_NOISE_M] ["dict(REACH_M=1.0, ...)"]
       env PLAYER_NOISE=0.5 adds noise to player positions too (metres, per axis, per frame).

Prints the old proximity rule, then the touch rule for each setting (default: a small grid over
reach, turn and speed change; or the one setting given). Used to choose the thresholds in
footylytics/analytics/touches.py: tuned on game 1 with our measured ball jitter (0.3 m) and player
noise (0.5 m), checked on game 2. Results and the choice are in docs/roadmap.md ("Touch detection").
"""
from __future__ import annotations

import itertools
import os
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import passes_metrica as pm  # noqa: E402

from footylytics.analytics import touches  # noqa: E402
from footylytics.analytics.run import detect_events  # noqa: E402

CACHE = Path(__file__).resolve().parents[1] / "data" / "metrica"   # frame caches live with the data (gitignored)
PLAYER_NOISE = float(os.environ.get("PLAYER_NOISE", "0"))


def _jitter(xy, rng, sigma):
    return (np.asarray(xy) + rng.normal(0, sigma, 2)).tolist()


def frames_for(game: int, noise: float = 0.0, seed: int = 0) -> dict:
    """Frames per period (cached), with optional Gaussian noise on the ball and the players."""
    c = CACHE / f"frames_g{game}.pkl"
    if c.exists():
        frames = pickle.loads(c.read_bytes())
    else:
        home = pm.load_tracking(pm.DATA / f"Sample_Game_{game}_RawTrackingData_Home_Team.csv", "home")
        away = pm.load_tracking(pm.DATA / f"Sample_Game_{game}_RawTrackingData_Away_Team.csv", "away")
        frames = {p: pm.build_frames(home, away, p) for p in (1, 2)}
        c.write_bytes(pickle.dumps(frames))
    if not noise:
        return frames
    rng = np.random.default_rng(seed)
    out = {}
    for p, fl in frames.items():
        out[p] = []
        for f in fl:
            dets = f["detections"]
            if PLAYER_NOISE:
                dets = [{**d, "xy": _jitter(d["xy"], rng, PLAYER_NOISE)} for d in dets]
            ball = None if f["ball"] is None else _jitter(f["ball"], rng, noise)
            out[p].append({**f, "ball": ball, "detections": dets})
    return out


def logged(game: int) -> pd.DataFrame:
    ev = pd.read_csv(pm.DATA / f"Sample_Game_{game}_RawEventsData.csv")
    ev["t"] = ev["Start Time [s]"]
    ev["frm"] = ev["From"].str.replace("Player", "").astype(float)
    ev["to"] = ev["To"].str.replace("Player", "").astype(float)
    return ev


def score(game: int, mode: str, noise: float = 0.0, **params) -> dict:
    """{kind: (recall, precision, n detected)} for passes and lost balls."""
    for k, v in params.items():
        setattr(touches, k, v)
    frames, ev = frames_for(game, noise), logged(game)
    ours = [e for p in (1, 2) for e in detect_events(frames[p], mode=mode)]
    out = {}
    for kind, typ in (("pass", "PASS"), ("turnover", "BALL LOST")):
        log = ev[ev.Type == typ].reset_index(drop=True)
        mine = [e for e in ours if e["type"] == kind]
        pairs, _ = pm.match(mine, log, kind)
        out[kind] = (len(pairs) / len(log), len(pairs) / max(1, len(mine)), len(mine))
    return out


def line(r: dict) -> str:
    p, lb = r["pass"], r["turnover"]
    return f"pass R {p[0]:.1%} P {p[1]:.1%} (n={p[2]}) | lost R {lb[0]:.1%} P {lb[1]:.1%}"


def main() -> None:
    game = int(sys.argv[1])
    noise = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
    t0 = time.time()
    old = line(score(game, "proximity", noise))
    print(f"game {game} noise {noise}: proximity (old)  {old}  [{time.time() - t0:.0f}s]")
    grid = [dict(REACH_M=rm, TURN_DEG=td, SPEED_CHANGE=sc)
            for rm, td, sc in itertools.product((1.0, 1.5, 2.0), (20.0, 45.0), (2.0, 4.0, 6.0))]
    if len(sys.argv) > 3:
        grid = [eval(sys.argv[3], {"dict": dict})]        # a single setting, e.g. "dict(REACH_M=1.0)"
    for prm in grid:
        print(f"  touch {prm}: {line(score(game, 'touch', noise, **prm))}", flush=True)


if __name__ == "__main__":
    main()
