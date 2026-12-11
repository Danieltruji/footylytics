"""Check a homography against the picture: do the projected pitch lines land on painted lines?

The keypoint model can return four or more confident but wrong landmarks (for example in
low, close shots near the goal mouth), and a homography fitted to them looks valid but
puts players tens of metres off. Here we project the line template (touchlines, halfway
line, boxes, centre circle) into the image and measure the share of its visible samples
that fall on white line pixels. A correct calibration scores high; a wrong one lands on grass.
"""
from __future__ import annotations

import numpy as np

from footylytics.analytics.geometry import Pitch

SAMPLE_M = 0.5            # metres between samples along the template lines
MIN_SAMPLES = 60          # fewer visible samples than this: too little evidence to judge


def template(pitch: Pitch = Pitch()) -> np.ndarray:
    """Points along the painted lines of a standard pitch, (N, 2) metres."""
    L, W = pitch.half_l, pitch.half_w
    segs = [((-L, -W), (L, -W)), ((-L, W), (L, W)), ((-L, -W), (-L, W)), ((L, -W), (L, W)), ((0, -W), (0, W))]
    for s in (-1, 1):
        x0, xp, xg = s * L, s * (L - 16.5), s * (L - 5.5)
        segs += [((x0, -20.16), (xp, -20.16)), ((xp, -20.16), (xp, 20.16)), ((xp, 20.16), (x0, 20.16)),
                 ((x0, -9.16), (xg, -9.16)), ((xg, -9.16), (xg, 9.16)), ((xg, 9.16), (x0, 9.16))]
    pts = []
    for (ax, ay), (bx, by) in segs:
        n = max(int(np.hypot(bx - ax, by - ay) / SAMPLE_M), 2)
        pts.append(np.c_[np.linspace(ax, bx, n), np.linspace(ay, by, n)])
    th = np.linspace(0, 2 * np.pi, int(2 * np.pi * 9.15 / SAMPLE_M), endpoint=False)
    pts.append(np.c_[9.15 * np.cos(th), 9.15 * np.sin(th)])
    return np.concatenate(pts)


_TEMPLATE = template()


def line_mask(frame_bgr: np.ndarray) -> np.ndarray:
    """Binary mask of thin bright lines on grass (white-hat transform), slightly dilated."""
    import cv2

    small = cv2.resize(frame_bgr, (frame_bgr.shape[1] // 2, frame_bgr.shape[0] // 2))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    grass = cv2.inRange(hsv, (30, 40, 40), (90, 255, 255))
    grass = cv2.morphologyEx(grass, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))   # lines sit inside grass
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, np.ones((9, 9), np.uint8))
    lines = ((tophat > 25) & (grass > 0)).astype(np.uint8)
    lines = cv2.dilate(lines, np.ones((5, 5), np.uint8))
    return cv2.resize(lines, (frame_bgr.shape[1], frame_bgr.shape[0]), interpolation=cv2.INTER_NEAREST)


def line_score(H: np.ndarray, mask: np.ndarray) -> float | None:
    """Share of visible template samples that land on line pixels; None if too few are visible."""
    q = np.c_[_TEMPLATE, np.ones(len(_TEMPLATE))] @ np.linalg.inv(H).T
    front = q[:, 2] > 1e-9
    px = q[front, :2] / q[front, 2:3]
    h, w = mask.shape
    inside = (px[:, 0] >= 0) & (px[:, 0] < w) & (px[:, 1] >= 0) & (px[:, 1] < h)
    px = px[inside].astype(int)
    if len(px) < MIN_SAMPLES:
        return None
    return float(mask[px[:, 1], px[:, 0]].mean())


REFINE_TRUNC_PX = 12.0    # distances beyond this count the same (robust to occlusions and missing lines)


def refine(H: np.ndarray, mask: np.ndarray, max_nfev: int = 60) -> tuple[np.ndarray, float, float]:
    """Nudge H so the projected line template sits on painted lines.

    Minimises the (truncated) distance from each visible template sample to the nearest
    line pixel, via a distance transform of the line mask. Returns (H, cost_before, cost_after)
    with costs as mean truncated distance in pixels. Leaves H unchanged if too little is visible.
    """
    import cv2
    from scipy.ndimage import map_coordinates
    from scipy.optimize import least_squares

    dist = cv2.distanceTransform((1 - mask).astype(np.uint8), cv2.DIST_L2, 3)
    h, w = mask.shape
    Hi0 = np.linalg.inv(H)
    Hi0 = Hi0 / Hi0[2, 2]

    def residuals(p):
        Hi = np.append(p, 1.0).reshape(3, 3)
        q = np.c_[_TEMPLATE, np.ones(len(_TEMPLATE))] @ Hi.T
        z = q[:, 2]
        ok = z > 1e-9
        px = q[ok, :2] / z[ok, None]
        inside = (px[:, 0] >= 0) & (px[:, 0] < w - 1) & (px[:, 1] >= 0) & (px[:, 1] < h - 1)
        out = np.full(len(_TEMPLATE), REFINE_TRUNC_PX)   # fixed length for the solver
        if inside.any():
            d = map_coordinates(dist, [px[inside, 1], px[inside, 0]], order=1, mode="nearest")
            out[np.flatnonzero(ok)[inside]] = np.minimum(d, REFINE_TRUNC_PX)
        return out

    p0 = Hi0.ravel()[:8]
    r0 = residuals(p0)
    visible = (r0 < REFINE_TRUNC_PX).sum()
    if visible < MIN_SAMPLES:
        return H, float(r0.mean()), float(r0.mean())
    scale = np.abs(p0) + 1e-6
    sol = least_squares(lambda s: residuals(p0 + s * scale), np.zeros(8), method="trf", diff_step=1e-3,
                        max_nfev=max_nfev, x_scale=1.0)
    p = p0 + sol.x * scale
    r1 = residuals(p)
    Hi = np.append(p, 1.0).reshape(3, 3)
    return np.linalg.inv(Hi), float(r0.mean()), float(r1.mean())


REFINE_MIN_GAIN = 0.9     # keep a refinement only if the line-fit cost falls below 0.9x the original
REFINE_MAX_SHIFT_M = 4.0  # ...and it moves players by less than this (median)
GOOD_COST = (8.0, 11.0)   # px: line-fit cost range of trustworthy calibrations (measured, see roadmap)


def check(H: np.ndarray, frame_bgr: np.ndarray, probe_px: np.ndarray | None = None) -> tuple[np.ndarray, str, float]:
    """Refine H against the painted lines (guarded) and grade it.

    Returns (H, quality, cost): quality "good" if the line-fit cost lies in GOOD_COST, else "low".
    Below the range the template has collapsed into a sliver of the image (degenerate);
    above it, it doesn't sit on the lines. probe_px: image points used to measure the shift.
    """
    from footylytics.calib.pitch import apply

    mask = line_mask(frame_bgr)
    H2, c0, c1 = refine(H, mask)
    if probe_px is None:
        h, w = mask.shape
        probe_px = np.array([[x, y] for x in np.linspace(0.1, 0.9, 5) * w for y in np.linspace(0.5, 0.95, 3) * h])
    shift = float(np.median(np.linalg.norm(apply(H2, probe_px) - apply(H, probe_px), axis=1)))
    if c1 < REFINE_MIN_GAIN * c0 and shift < REFINE_MAX_SHIFT_M:
        H, cost = H2, c1
    else:
        cost = c0
    quality = "good" if GOOD_COST[0] <= cost < GOOD_COST[1] else "low"
    return H, quality, round(cost, 2)


def recalibrate_run(clip, folder, log=print) -> dict:
    """Refine and grade every calibrated frame of an existing run, and recompute pitch positions.

    Updates frames.json and fragments.json (both hold positions) in place.
    """
    import json
    from pathlib import Path

    from footylytics.calib.pitch import apply
    from footylytics.ingest.reader import open_clip

    folder = Path(folder)
    files = [p for p in (folder / "frames.json", folder / "fragments.json") if p.exists()]
    data = {p: json.loads(p.read_text()) for p in files}
    main = {f["i"]: f for f in data[files[0]]}
    new_H: dict[int, tuple] = {}
    _, imgs = open_clip(clip)
    for i, img in enumerate(imgs):
        if i > max(main):
            break
        f = main.get(i)
        if f is None or not f.get("homography"):
            continue
        H_old = np.array(f["homography"])
        H, q, cost = check(H_old, img)
        new_H[i] = (H_old, H, q, cost)
    counts = {"good": 0, "low": 0}
    for p, frames in data.items():
        for f in frames:
            if f["i"] not in new_H:
                f["calib_quality"] = None
                continue
            H_old, H, q, cost = new_H[f["i"]]
            f["homography"], f["calib_quality"], f["line_cost"] = (H / H[2, 2]).tolist(), q, cost
            for d in f["detections"]:
                b = d["box"]
                d["xy"] = np.round(apply(H, np.array([[(b[0] + b[2]) / 2, b[3]]]))[0], 2).tolist()
            if f["ball"] is not None:                      # move the ball through the old H back to pixels
                px = np.linalg.solve(H_old, np.array([*f["ball"], 1.0]))
                f["ball"] = np.round(apply(H, (px[:2] / px[2])[None])[0], 2).tolist()
            if p == files[0]:
                counts[q] += 1
        p.write_text(json.dumps(frames, separators=(",", ":")))
    log(f"recalibrated {sum(counts.values())} frames: {counts['good']} good, {counts['low']} low confidence")
    return counts
