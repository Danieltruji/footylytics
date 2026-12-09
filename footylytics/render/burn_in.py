"""Burn overlays into the video: ellipses, ids, ball, offside line, and a minimap.

Used for debugging the pipeline and for the recorded demo (PRD P1-5). The
interactive viewer draws the same layers from the run JSON instead.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from footylytics.analytics.geometry import Pitch
from footylytics.analytics.offside import offside_line_x
from footylytics.calib.pitch import apply
from footylytics.ingest.reader import open_clip

# BGR
COLOURS = {"home": (255, 168, 110), "away": (53, 107, 255), None: (0, 215, 255)}
GOLD = (0, 215, 255)
PITCH = Pitch()


def _offside_px(frame: dict, H_inv: np.ndarray) -> np.ndarray | None:
    """Pixel endpoints of the offside line for the team defending the half the ball is in."""
    if frame["ball"] is None:
        return None
    bx = frame["ball"][0]
    defending, d = ("away", 1) if bx > 0 else ("home", -1)   # home attacks +x in this frame
    pos = np.array([det["xy"] for det in frame["detections"]
                    if det["side"] == defending and det["xy"] is not None and det["role"] != "referee"])
    if len(pos) < 2:
        return None
    x_o = offside_line_x(pos * d, ball_x=bx * d)
    if x_o is None or x_o <= 0:
        return None
    x = x_o * d
    return apply(H_inv, np.array([[x, -PITCH.half_w], [x, PITCH.half_w]]))


def _minimap(frame: dict, w: int = 420) -> np.ndarray:
    import cv2

    s = w / (PITCH.length + 6)
    h = int((PITCH.width + 6) * s)
    m = np.full((h, w, 3), (24, 36, 12), np.uint8)

    def px(x, y):
        return int((x + PITCH.half_l + 3) * s), int((PITCH.half_w + 3 - y) * s)

    cv2.rectangle(m, px(-PITCH.half_l, PITCH.half_w), px(PITCH.half_l, -PITCH.half_w), (160, 160, 160), 1)
    cv2.line(m, px(0, PITCH.half_w), px(0, -PITCH.half_w), (160, 160, 160), 1)
    cv2.circle(m, px(0, 0), int(9.15 * s), (160, 160, 160), 1)
    for side in (-1, 1):
        cv2.rectangle(m, px(side * PITCH.half_l, 20.16), px(side * (PITCH.half_l - 16.5), -20.16), (160, 160, 160), 1)
    for det in frame["detections"]:
        if det["xy"] is not None:
            cv2.circle(m, px(*det["xy"]), 5, COLOURS[det["side"]], -1)
    if frame["ball"] is not None:
        cv2.circle(m, px(*frame["ball"]), 4, (255, 255, 255), -1)
    return m


def render(clip: str | Path, run: str | Path, out: str | Path, max_frames: int | None = None) -> Path:
    import cv2

    run = Path(run)
    frames = json.loads((run / "frames.json").read_text())
    info, imgs = open_clip(clip)
    vw = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), info.fps, (info.width, info.height))
    by_index = {f["i"]: f for f in frames}
    f = frames[0]
    for i, img in enumerate(imgs):
        if max_frames and i >= max_frames:
            break
        f = by_index.get(i, f)          # processed every Nth frame: hold the latest data in between
        H_inv = np.linalg.inv(np.array(f["homography"])) if f["homography"] else None
        if H_inv is not None:
            seg = _offside_px(f, H_inv)
            if seg is not None:
                cv2.line(img, tuple(seg[0].astype(int)), tuple(seg[1].astype(int)), GOLD, 2, cv2.LINE_AA)
        for det in f["detections"]:
            x1, y1, x2, y2 = det["box"]
            col = COLOURS[det["side"]] if det["role"] != "referee" else (0, 0, 0)
            cx, cy = int((x1 + x2) / 2), int(y2)
            cv2.ellipse(img, (cx, cy), (int(max(x2 - x1, 16) * 0.7), int(max(x2 - x1, 16) * 0.25)), 0, -45, 235,
                        col, 2, cv2.LINE_AA)
            label = "REF" if det["role"] == "referee" else ("GK " if det["role"] == "goalkeeper" else "") + str(
                det["id"] % 1000)
            cv2.putText(img, label, (cx - 14, cy + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 1, cv2.LINE_AA)
        if f["ball"] is not None and H_inv is not None:
            b = apply(H_inv, np.array([f["ball"]]))[0].astype(int)
            cv2.drawMarker(img, (int(b[0]), int(b[1]) - 14), (255, 255, 255), cv2.MARKER_TRIANGLE_DOWN, 14, 2)
        mm = _minimap(f)
        h, w = mm.shape[:2]
        img[-h - 20:-20, -w - 20:-20] = (0.25 * img[-h - 20:-20, -w - 20:-20] + 0.75 * mm).astype(np.uint8)
        tag = f"shot {f['shot']} ({f['shot_type']})  t={f['t']:.1f}s"
        cv2.putText(img, tag, (24, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        vw.write(img)
    vw.release()
    return Path(out)
