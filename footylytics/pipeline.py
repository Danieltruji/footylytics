"""The Perception pipeline: clip -> run folder.

shots -> detect -> track -> teams -> calibrate (wide shots) -> pitch coordinates -> run JSON -> identity -> analytics.
Identity (footylytics.identity.resolve) stitches tracker fragments by motion and appearance,
reads jersey numbers, merges by number (also across camera cuts) and names players from a lineup.
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from footylytics.analytics.run import analyze_run
from footylytics.calib.pitch import HomographySmoother, apply, fit_homography
from footylytics.calib.verify import check as check_calibration
from footylytics.detect.detector import Detector
from footylytics.identity import embed as emb_mod
from footylytics.identity import jersey
from footylytics.identity.resolve import resolve_run
from footylytics.ingest.reader import open_clip
from footylytics.ingest.shots import CutDetector, label_shots
from footylytics.io.schema import Detection, Frame, Player, RunManifest, write_run
from footylytics.teams.classifier import TeamClassifier, assign_goalkeepers, shirt_feature, team_switches, vote
from footylytics.track.tracker import PeopleTracker, foot_point, interpolate_ball

ROLE = {1: "goalkeeper", 2: "player", 3: "referee"}
ID_STRIDE = 1000          # global id = shot * ID_STRIDE + tracker id (until identity relinking)
FEATURE_EVERY = 2         # sample shirt colour every N processed frames (dense enough to place a track swap)
SPLIT_BASE = 5_000_000    # ids for the second part of a track split at a team switch (no clash with shot ids)


@dataclass
class _Raw:
    i: int                                       # frame index in the clip
    shot: int
    ids: np.ndarray
    boxes: np.ndarray
    cls: np.ndarray
    H: np.ndarray | None
    ball_px: np.ndarray | None
    quality: str | None = None
    line_cost: float | None = None
    feats: dict = field(default_factory=dict)   # global id -> shirt feature (sampled frames only)


def process(clip: str | Path, out: str | Path, name: str | None = None, source: str = "unknown",
            has_video: bool = False, max_frames: int | None = None, models_dir: str | Path = "models",
            stride: int = 2, kp_every: int = 2, det_conf: float = 0.1, lineup: str | Path | None = None,
            identity: bool = True, log=print) -> Path:
    """stride: process every Nth frame (2 -> 12.5 fps on 25 fps video, like broadcast tracking providers).
    kp_every: re-detect pitch keypoints every Nth processed frame; the smoother carries the camera between.
    det_conf: detector threshold. Kept low on purpose: ByteTrack uses low-confidence boxes in its second
    association pass to carry players through partial occlusion, and only high-confidence boxes start tracks."""
    t0 = time.time()
    info, frames = open_clip(clip)
    name = name or (Path(clip).parent.name if Path(clip).name == "img1" else Path(clip).stem)
    det, cuts = Detector(models_dir, conf=det_conf), CutDetector()
    embedder = emb_mod.Embedder() if identity else None
    gallery = emb_mod.FragmentGallery()
    reader = jersey.JerseyReader() if identity else None
    sched, reads = jersey.ReadScheduler(), []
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
        quality = cost = None
        if H is not None:   # refine against painted lines (guarded) and grade the calibration
            H, quality, cost = check_calibration(H, img)
        boxes, tids, cls = tracker.update(d.boxes, d.conf, d.cls)
        gids = shot * ID_STRIDE + tids
        ball_px = None if d.ball is None else np.array([(d.ball[0] + d.ball[2]) / 2, (d.ball[1] + d.ball[3]) / 2])
        r = _Raw(i, shot, gids, boxes, cls, H, ball_px, quality, cost)
        n += 1
        if n % FEATURE_EVERY == 0:
            for g, b, c in zip(gids, boxes, cls, strict=True):
                if c == 2:
                    f = shirt_feature(img, b)
                    if f is not None:
                        r.feats[int(g)] = f
        raw.append(r)
        if identity and len(gids):
            people = cls != 3                                  # not referees
            if n % 2 == 0 and people.any():                    # appearance fingerprints, every other frame
                gallery.add(gids[people], boxes[people], embedder(img, boxes[people]), frame=i)
            t_now = i / info.fps
            for g, b, c in zip(gids, boxes, cls, strict=True):   # jersey numbers on large crops, rate-limited
                if c == 2 and sched.wants(int(g), t_now, b):
                    rd = reader(img, b)
                    if rd:
                        reads.append({"id": int(g), "t": round(t_now, 3), "number": rd[0], "conf": round(rd[1], 3)})
        if n % 25 == 1:
            log(f"  frame {i}/{info.n_frames}  shot {shot}  people {len(gids)}  calibrated {H is not None}"
                f"  {(i + 1) / (time.time() - t0):.1f} video-fps")

    # ---- teams: fit on sampled shirt colours; split tracks where the tracker swapped players; vote per track
    feats = [(g, r.i, f) for r in raw for g, f in r.feats.items()]
    team_of: dict[int, int] = {}
    n_split = 0
    if len(feats) >= 4:
        F = np.array([f for _, _, f in feats])
        clf = TeamClassifier().fit(F)
        preds, conf = clf.predict(F), clf.confidence(F)
        by_track = defaultdict(list)
        for (g, i, _), p, c in zip(feats, preds, conf, strict=True):
            by_track[g].append((i, int(p), float(c)))
        segments = {}                                   # gid -> [(from frame, id), ...] after splitting
        for g, s in by_track.items():
            idx = np.array([x[0] for x in s])
            cuts = team_switches(idx / info.fps, np.array([x[1] for x in s]), np.array([x[2] for x in s]))
            if cuts:
                segs = [(0, g)]
                for t_cut in cuts:
                    new = SPLIT_BASE + n_split
                    n_split += 1
                    segs.append((int(np.ceil(t_cut * info.fps)), new))
                    gallery.split(g, new, segs[-1][0])
                segments[g] = segs

        def seg_id(g: int, i: int) -> int:
            return next((sid for start, sid in reversed(segments[g]) if i >= start), g) if g in segments else g

        for r in raw:
            if any(int(g) in segments for g in r.ids):
                r.ids = np.array([seg_id(int(g), r.i) for g in r.ids])
        for rd in reads:
            rd["id"] = seg_id(rd["id"], int(round(rd["t"] * info.fps)))
        labels = defaultdict(list)
        for (g, i, _), p in zip(feats, preds, strict=True):
            labels[seg_id(g, i)].append(int(p))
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
    seen = [b is not None for b in ball]          # possession may only use these; the fill is for drawing
    ball = interpolate_ball(ball, max_gap=int(info.fps * 0.5 / stride))

    # ---- assemble run
    shots = label_shots([r.shot for r in raw], [r.H is not None for r in raw])
    shot_type = {s["id"]: s["type"] for s in shots}
    out_frames, first_side = [], {}
    for i, (r, xy) in enumerate(zip(raw, xy_of, strict=True)):
        dets = []
        for g, b, c in zip(r.ids, r.boxes, r.cls, strict=True):
            g = int(g)
            role = ROLE.get(int(c), "player")
            sd = side.get(team_of[g]) if role != "referee" and g in team_of else None
            if role != "referee":
                first_side.setdefault(g, sd)
            p = xy.get(g)
            dets.append(Detection(id=g, role=role, side=sd, box=np.round(b, 1).tolist(),
                                  xy=None if p is None else np.round(p, 2).tolist()))
        out_frames.append(Frame(i=r.i, t=round(r.i / info.fps, 3), shot=r.shot, shot_type=shot_type[r.shot],
                                home_attacks=1, detections=dets,
                                ball=None if ball[i] is None else np.round(ball[i], 2).tolist(), ball_seen=seen[i],
                                homography=None if r.H is None else (r.H / r.H[2, 2]).tolist(),  # full precision
                                calib_quality=r.quality, line_cost=r.line_cost))
    players = [Player(id=g, side=s, number=None, name=None, provisional=True) for g, s in first_side.items() if s]
    manifest = RunManifest(name=name, source=source, has_video=has_video, fps=info.fps,
                           width=info.width, height=info.height, n_frames=len(out_frames),
                           home="Home", away="Away", players=players,
                           shots=[{"start": s["start"], "end": s["end"], "type": s["type"]} for s in shots])
    folder = write_run(out, manifest, out_frames, [])
    if identity:
        emb_mod.save(folder, gallery.fingerprints())
        jersey.save_reads(folder, reads)
    from footylytics.teams.kits import add_kits
    kits = add_kits(clip, folder)       # each team's kit colour, for naming teams in the viewer
    log("kits: " + ", ".join(f"{s} {v['name']}" for s, v in kits.items()))
    ids = resolve_run(folder, lineup)   # fragments -> one id per player, with number and name
    log(f"teams: split {n_split} tracks where the tracker swapped players")
    log(f"identity: {ids['fragments']} tracker fragments -> {ids['identities']} players, "
        f"{ids['numbered']} with a jersey number, {ids['named']} named")
    an = analyze_run(folder)   # possession, events, offside, pressure, pass options, space
    log(f"analytics: possession in {an['with_possession']}/{an['frames']} frames, events {an['events']}")
    log(f"done: {len(out_frames)} frames in {time.time() - t0:.0f}s, {len(shots)} shots, "
        f"{len(players)} player tracks, calibrated {sum(r.H is not None for r in raw)}/{len(raw)} frames")
    return folder


def mark_ball_seen(clip: str | Path, folder: str | Path, models_dir: str | Path = "models", stride: int = 2,
                   det_conf: float = 0.1, log=print) -> dict:
    """For a run made before `ball_seen` was recorded: replay the ball detector over the clip exactly as
    `process` did (same frames, same search window, forgotten at each camera cut) and mark which stored
    ball positions were seen and which were filled in. Ball positions themselves are not changed.

    Check: every frame marked seen must project to the stored position (the detector is deterministic)."""
    import json

    folder = Path(folder)
    files = [p for p in (folder / "frames.json", folder / "fragments.json") if p.exists()]
    data = {p: json.loads(p.read_text()) for p in files}
    by_i = {f["i"]: f for f in data[files[0]]}
    info, frames = open_clip(clip)
    det = Detector(models_dir, conf=det_conf)
    seen, err, shot = {}, [], None
    for i, img in enumerate(frames):
        if i % stride or i not in by_i:
            continue
        f = by_i[i]
        if f["shot"] != shot:
            det.forget_ball()
            shot = f["shot"]
        d = det(img, keypoints=False)
        ok = d.ball is not None and f.get("homography") is not None
        seen[i] = ok
        if ok and f["ball"] is not None:
            px = np.array([(d.ball[0] + d.ball[2]) / 2, (d.ball[1] + d.ball[3]) / 2])
            err.append(float(np.linalg.norm(apply(np.asarray(f["homography"]), px[None])[0] - np.asarray(f["ball"]))))
    for p, fl in data.items():
        for f in fl:
            f["ball_seen"] = bool(seen.get(f["i"], False))
        p.write_text(json.dumps(fl, separators=(",", ":")))
    n, k = len(seen), sum(seen.values())
    stats = {"frames": n, "seen": k, "filled": sum(1 for f in data[files[0]] if f["ball"] is not None) - k,
             "match_median_m": float(np.median(err)) if err else None,
             "match_max_m": float(np.max(err)) if err else None}
    log(f"ball seen in {k}/{n} frames, {stats['filled']} filled in; seen balls match the stored ones to "
        f"median {stats['match_median_m']:.3f} m, max {stats['match_max_m']:.3f} m")
    return stats
