"""Score pass and lost-ball detection against Metrica Sports' hand-logged events.

Usage: uv run python eval/passes_metrica.py [game numbers]   (default: 1 2)
Data:  data/metrica/Sample_Game_N_Raw{EventsData,TrackingData_Home_Team,TrackingData_Away_Team}.csv
       from github.com/metrica-sports/sample-data (free for the analytics community; credit Metrica
       Sports if results are shown publicly). Two anonymised full matches, 25 fps, synced events.

What this measures: the *logic* that turns positions into events (footylytics.analytics.run:
clean_ball -> touches -> possession -> passes / turnovers), run unchanged on professional tracking data.
Positions here are clean, so camera and ball-detection errors are out of the picture: a miss
or a false pass here is the logic's fault. Tracking is sampled every 2nd frame (12.5 fps),
like the pipeline.

Matching: one of our passes matches a logged PASS if passer and receiver are the same and our
time (the last moment the passer had the ball) is within TOL_S of the logged start. A logged
BALL LOST matches one of our lost balls by the same player within TOL_S.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from footylytics.analytics.run import detect_events

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "metrica"
OUT = ROOT / "eval" / "results" / "passes_metrica.json"
STRIDE = 2            # 25 fps -> 12.5 fps, as the pipeline processes broadcast video
TOL_S = 1.0           # seconds between our event time and the logged start
L, W = 105.0, 68.0    # Metrica pitch size; coordinates are 0..1 from the top left


def load_tracking(path: Path) -> tuple[pd.DataFrame, list[int], int]:
    """Frame-indexed x, y in metres (centre origin) per player, the player ids, and the keeper's id."""
    head = pd.read_csv(path, nrows=3, header=None)
    names = head.iloc[2].tolist()
    cols = ["period", "frame", "time"]
    ids = []
    for k in range(3, len(names) - 2, 2):
        n = int(str(names[k]).replace("Player", ""))
        ids.append(n)
        cols += [f"{n}_x", f"{n}_y"]
    cols += ["ball_x", "ball_y"]
    df = pd.read_csv(path, skiprows=3, header=None, names=cols)
    for c in df.columns:
        if c.endswith("_x"):
            df[c] = (df[c] - 0.5) * L
        elif c.endswith("_y"):
            df[c] = (df[c] - 0.5) * W
    return df, ids, ids[0]          # Metrica lists each team's goalkeeper first


def build_frames(home, away, period: int) -> list[dict]:
    (dh, ih, kh), (da, ia, ka) = home, away
    h = dh[(dh.period == period) & (dh.frame % STRIDE == 1)].reset_index(drop=True)
    a = da[(da.period == period) & (da.frame % STRIDE == 1)].reset_index(drop=True)
    eye = np.eye(3).tolist()
    frames = []
    for r, ra in zip(h.itertuples(index=False), a.itertuples(index=False), strict=True):
        rh, rah = r._asdict(), ra._asdict()
        dets = []
        for ids, keeper, side, row in ((ih, kh, "home", rh), (ia, ka, "away", rah)):
            for k, n in enumerate(ids):
                x, y = row[f"_{k * 2 + 3}"], row[f"_{k * 2 + 4}"]
                if not (np.isnan(x) or np.isnan(y)):
                    dets.append({"id": n, "role": "goalkeeper" if n == keeper else "player", "side": side,
                                 "box": [0, 0, 10, 40], "xy": [float(x), float(y)], "conf": 1.0})
        bx, by = rh["ball_x"], rh["ball_y"]
        ball = None if np.isnan(bx) or np.isnan(by) else [float(bx), float(by)]
        frames.append({"i": int(rh["frame"]), "t": float(rh["time"]), "shot": period, "shot_type": "wide",
                       "home_attacks": 1, "detections": dets, "ball": ball, "ball_seen": ball is not None,
                       "homography": eye})
    return frames


def match(ours: list[dict], logged: pd.DataFrame, kind: str) -> tuple[list, list]:
    """Pairs (ours, logged row) by same player(s) within TOL_S, each used once; plus our unmatched events."""
    used, pairs, extra = set(), [], []
    for e in ours:
        best, bd = None, TOL_S
        for j, g in logged.iterrows():
            if j in used or abs(g.t - e["t"]) > bd or g.frm != e["from_id"]:
                continue
            if kind == "pass" and g.to != e["to_id"]:
                continue
            best, bd = j, abs(g.t - e["t"])
        if best is None:
            extra.append(e)
        else:
            used.add(best)
            pairs.append((e, logged.loc[best]))
    return pairs, extra


def load_game_tracking(game: int) -> tuple:
    """(home, away) tracking for one Metrica game, as returned by load_tracking."""
    return tuple(load_tracking(DATA / f"Sample_Game_{game}_RawTrackingData_{side}_Team.csv")
                 for side in ("Home", "Away"))


def load_events(game: int) -> pd.DataFrame:
    """Metrica's logged events with start time `t` and numeric player ids `frm` / `to`."""
    ev = pd.read_csv(DATA / f"Sample_Game_{game}_RawEventsData.csv")
    ev["t"] = ev["Start Time [s]"]
    ev["frm"] = ev["From"].str.replace("Player", "").astype(float)
    ev["to"] = ev["To"].str.replace("Player", "").astype(float)
    return ev


def evaluate(game: int) -> dict:
    home, away = load_game_tracking(game)
    ev = load_events(game)
    ours = []
    for period in sorted(home[0].period.unique()):
        ours += detect_events(build_frames(home, away, period))
    res = {"game": game}
    for kind, typ in (("pass", "PASS"), ("turnover", "BALL LOST")):
        logged = ev[ev.Type == typ].reset_index(drop=True)
        mine = [e for e in ours if e["type"] == kind]
        pairs, extra = match(mine, logged, kind)
        res[kind] = {
            "logged": len(logged), "ours": len(mine), "matched": len(pairs),
            "recall": round(len(pairs) / len(logged), 3) if len(logged) else None,
            "precision": round(len(pairs) / len(mine), 3) if mine else None,
            "timing_median_s": round(float(np.median([abs(e["t"] - g.t) for e, g in pairs])), 2) if pairs else None,
        }
        if kind == "pass":
            res[kind]["why_extra"] = why_extra(extra, ev)
            res[kind]["why_missed"] = why_missed(logged, pairs, ours)
    return res


def why_extra(extra: list[dict], ev: pd.DataFrame) -> dict:
    """Our passes with no logged pass: what was logged around then (same passer, within TOL_S)?"""
    c = Counter()
    for e in extra:
        near = ev[(abs(ev.t - e["t"]) <= TOL_S) & (ev.frm == e["from_id"])]
        if (near.Type == "PASS").any():
            c["right passer, wrong receiver"] += 1
        elif len(near):
            c[f"logged as {near.iloc[0].Type.lower()}"] += 1
        elif ((abs(ev.t - e["t"]) <= TOL_S) & (ev.Type == "PASS")).any():
            c["wrong passer"] += 1
        else:
            c["nothing logged (ball ran past a teammate?)"] += 1
    return dict(c.most_common())


def why_missed(logged: pd.DataFrame, pairs: list, ours: list[dict]) -> dict:
    """Logged passes we didn't match: did we see any event near then?"""
    hit = {(round(g.t, 2), g.frm) for _, g in pairs}
    c = Counter()
    for _, g in logged.iterrows():
        if (round(g.t, 2), g.frm) in hit:
            continue
        near = [e for e in ours if abs(e["t"] - g.t) <= TOL_S]
        if any(e["type"] == "pass" and e["from_id"] == g.frm for e in near):
            c["found, wrong receiver"] += 1
        elif any(e["type"] == "pass" and e["to_id"] == g.to for e in near):
            c["found, wrong passer"] += 1
        elif near:
            c[f"found as {near[0]['type']}"] += 1
        else:
            c["not detected"] += 1
    return dict(c.most_common())


def main(games: list[int]) -> None:
    results = [evaluate(g) for g in games]
    for r in results:
        p, tl = r["pass"], r["turnover"]
        print(f"Game {r['game']}: passes {p['matched']}/{p['logged']} found (recall {p['recall']:.0%}), "
              f"{p['ours']} detected (precision {p['precision']:.0%}), timing median {p['timing_median_s']} s")
        print(f"         lost balls {tl['matched']}/{tl['logged']} found (recall {tl['recall']:.0%}), "
              f"precision {tl['precision']:.0%}")
        print(f"         extra passes: {p['why_extra']}")
        print(f"         missed passes: {p['why_missed']}")
    OUT.write_text(json.dumps(results, indent=2))
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main([int(a) for a in sys.argv[1:]] or [1, 2])
