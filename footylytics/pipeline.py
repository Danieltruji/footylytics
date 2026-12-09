"""The Perception pipeline: clip -> run folder.

shots -> detect -> track -> teams -> calibrate (wide shots) -> pitch coordinates -> run JSON.
Identity across cuts and jersey names arrive in the Identity phase; until then a
player's id is unique per camera shot.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from footylytics.calib.pitch import HomographySmoother, apply, fit_homography
from footylytics.detect.detector import Detector
from footylytics.ingest.reader import open_clip
from footylytics.ingest.shots import CutDetector, label_shots
from footylytics.io.schema import Detection, Frame, Player, RunManifest, write_run
from footylytics.teams.classifier import TeamClassifier, assign_goalkeepers, shirt_feature, vote
from footylytics.track.tracker import PeopleTracker, foot_point, interpolate_ball

ROLE = {1: "goalkeeper", 2: "player", 3: "referee"}
ID_STRIDE = 1000          # global id = shot * ID_STRIDE + tracker id (until identity relinking)
FEATURE_EVERY = 5         # sample shirt colour every N frames


@dataclass
class _Raw:
    i: int                                       # frame index in the clip
    shot: int
    ids: np.ndarray
    boxes: np.ndarray
    cls: np.ndarray
    H: np.ndarray | None
    ball_px: np.ndarray | None
    feats: dict = field(default_factory=dict)   # global id -> shirt feature (sampled frames only)


def process(clip: str | Path, out: str | Path, name: str | None = None, source: str = "unknown",
            has_video: bool = False, max_frames: int | None = None, models_dir: str | Path = "models",
            stride: int = 2, kp_every: int = 2, log=print) -> Path:
    """stride: process every Nth frame (2 -> 12.5 fps on 25 fps video, like broadcast tracking providers).
    kp_every: re-detect pitch keypoints every Nth processed frame; the smoother carries the camera between."""
    t0 = time.time()
    info, frames = open_clip(clip)
    name = name or (Path(clip).parent.name if Path(clip).name == "img1" else Path(clip).stem)
    det, cuts = Detector(models_dir), CutDetector()
    tracker, smoother = PeopleTracker(info.fps / stride), HomographySmoother(info.width, info.height)
    raw: list[_Raw] = []
    shot, cut_pending, n = 0, False, 0
    for i, img in enumerate(frames):
        if max_frames and i >= max_frames:
            break
        cut_pending |= cuts(img)          # cut detection is cheap: run it on every frame
        if i % stride:
            continue
        if cut_pending:
            shot += 1
            tracker.reset()
            smoother.reset()
            det.forget_ball()
        new_shot, cut_pending = cut_pending or n == 0, False
        d = det(img, keypoints=new_shot or n % kp_every == 0)
        if d.kp_xy is not None:
            H = smoother.update(fit_homography(d.kp_xy, d.kp_conf, image_size=(info.width, info.height)))
        else:
            H = smoother.current
        boxes, tids, cls = tracker.update(d.boxes, d.conf, d.cls)
        gids = shot * ID_STRIDE + tids
        ball_px = None if d.ball is None else np.array([(d.ball[0] + d.ball[2]) / 2, (d.ball[1] + d.ball[3]) / 2])
        r = _Raw(i, shot, gids, boxes, cls, H, ball_px)
        n += 1
        if n % FEATURE_EVERY == 0:
            for g, b, c in zip(gids, boxes, cls, strict=True):
                if c == 2:
                    f = shirt_feature(img, b)
                    if f is not None:
                        r.feats[int(g)] = f
        raw.append(r)
        if n % 25 == 1:
            log(f"  frame {i}/{info.n_frames}  shot {shot}  people {len(gids)}  calibrated {H is not None}"
                f"  {(i + 1) / (time.time() - t0):.1f} video-fps")

    # ---- teams: fit on sampled shirt colours, vote per track
    feats = [(g, f) for r in raw for g, f in r.feats.items()]
    team_of: dict[int, int] = {}
    if len(feats) >= 4:
        clf = TeamClassifier().fit(np.array([f for _, f in feats]))
        preds = clf.predict(np.array([f for _, f in feats]))
        labels = defaultdict(list)
        for (g, _), p in zip(feats, preds, strict=True):
            labels[g].append(int(p))
        team_of = vote(labels)

    # ---- pitch coordinates
    xy_of: list[dict[int, np.ndarray]] = []
    for r in raw:
        xy = {}
        if r.H is not None and len(r.ids):
            for g, p in zip(r.ids, apply(r.H, foot_point(r.boxes)), strict=True):
                xy[int(g)] = p
        xy_of.append(xy)

    # goalkeepers: team by which side they stand on relative to each team's outfield centre
    team_xy = defaultdict(list)
    gk_xy = defaultdict(list)
    for r, xy in zip(raw, xy_of, strict=True):
        for g, c in zip(r.ids, r.cls, strict=True):
            if int(g) in xy:
                if c == 1:
                    gk_xy[int(g)].append(xy[int(g)])
                elif int(g) in team_of:
                    team_xy[team_of[int(g)]].append(xy[int(g)])
    team_of.update(assign_goalkeepers({g: np.mean(v, axis=0) for g, v in gk_xy.items()}, team_xy))

    # home = the team whose outfield players sit on the left (x < 0) on average; it attacks +x
    left_team = min(team_xy, key=lambda t: np.mean(np.asarray(team_xy[t])[:, 0])) if len(team_xy) == 2 else 0
    side = {left_team: "home", 1 - left_team: "away"}

    # ---- ball in pitch coordinates, short gaps filled
    ball = [(apply(r.H, r.ball_px[None])[0].tolist() if r.H is not None and r.ball_px is not None else None)
            for r in raw]
    ball = interpolate_ball(ball, max_gap=int(info.fps * 0.5 / stride))

    # ---- assemble run
    shots = label_shots([r.shot for r in raw], [r.H is not None for r in raw])
    shot_type = {s["id"]: s["type"] for s in shots}
    out_frames, seen = [], {}
    for i, (r, xy) in enumerate(zip(raw, xy_of, strict=True)):
        dets = []
        for g, b, c in zip(r.ids, r.boxes, r.cls, strict=True):
            g = int(g)
            role = ROLE.get(int(c), "player")
            sd = side.get(team_of[g]) if role != "referee" and g in team_of else None
            if role != "referee":
                seen.setdefault(g, sd)
            p = xy.get(g)
            dets.append(Detection(id=g, role=role, side=sd, box=np.round(b, 1).tolist(),
                                  xy=None if p is None else np.round(p, 2).tolist()))
        out_frames.append(Frame(i=r.i, t=round(r.i / info.fps, 3), shot=r.shot, shot_type=shot_type[r.shot],
                                home_attacks=1, detections=dets,
                                ball=None if ball[i] is None else np.round(ball[i], 2).tolist(),
                                homography=None if r.H is None else np.round(r.H, 6).tolist()))
    players = [Player(id=g, side=s, number=None, name=None, provisional=True) for g, s in seen.items() if s]
    manifest = RunManifest(name=name, source=source, has_video=has_video, fps=info.fps,
                           width=info.width, height=info.height, n_frames=len(out_frames),
                           home="Home", away="Away", players=players,
                           shots=[{"start": s["start"], "end": s["end"], "type": s["type"]} for s in shots])
    folder = write_run(out, manifest, out_frames, [])
    log(f"done: {len(out_frames)} frames in {time.time() - t0:.0f}s, {len(shots)} shots, "
        f"{len(players)} player tracks, calibrated {sum(r.H is not None for r in raw)}/{len(raw)} frames")
    return folder
