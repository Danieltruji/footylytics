"""Build a YOLO-pose dataset of the 32 pitch landmarks from SoccerNet GSR labels.

SoccerNet gives every player's pitch position, computed from its own camera
calibration. Per frame we recover that calibration as a homography (feet pixel ->
pitch metres, RANSAC, kept only when it fits tightly), project our 32 landmarks
into the image, and write them as keypoints. Landmarks outside the image, or
behind the camera, are marked not visible: that is what teaches the model not to
pin off-screen points to the image border (the failure we measured).

Reads frames straight from the zip, so the full 10 GB split is never extracted.

  uv run python scripts/make_pitch_dataset.py data/soccernet/gamestate-2024/valid.zip data/pitch_ds
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from footylytics.analytics.geometry import Pitch  # noqa: E402
from footylytics.calib.pitch import landmarks  # noqa: E402

TEST_CLIPS = {f"SNGS-{n:03d}" for n in range(21, 31)}   # never trained on; used for the accuracy report
VAL_CLIPS = {"SNGS-031", "SNGS-032", "SNGS-033"}        # model selection during training
EVERY = 5                 # sample every 5th frame
OUT_W, OUT_H = 960, 540   # stored image size
MIN_PLAYERS = 8
MAX_MEDIAN_RESID = 0.5    # metres: only keep frames whose calibration we recovered tightly
MIN_VISIBLE = 4


def flip_idx() -> list[int]:
    """Keypoint index each landmark becomes under a horizontal image flip ((x, y) -> (-x, y))."""
    L = landmarks()
    return [int(np.argmin(np.linalg.norm(L - [-x, y], axis=1))) for x, y in L]


def perimeter(pitch: Pitch = Pitch(), n: int = 60) -> np.ndarray:
    hl, hw = pitch.half_l, pitch.half_w
    t = np.linspace(-1, 1, n)
    return np.concatenate([np.c_[t * hl, np.full(n, hw)], np.c_[t * hl, np.full(n, -hw)],
                           np.c_[np.full(n, hl), t * hw], np.c_[np.full(n, -hl), t * hw]])


def project(H_inv: np.ndarray, pts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Pitch -> pixels. Returns (pixels, in_front_of_camera mask)."""
    hom = np.c_[pts, np.ones(len(pts))] @ H_inv.T
    front = hom[:, 2] > 1e-6
    return hom[:, :2] / np.where(np.abs(hom[:, 2:3]) < 1e-9, 1e-9, hom[:, 2:3]), front


def frame_labels(anns: list[dict], w: int, h: int):
    """YOLO-pose label line for one frame, or None if the frame is not usable."""
    feet, xy = [], []
    for a in anns:
        p = a.get("bbox_pitch") or {}
        if "x_bottom_middle" not in p:
            continue
        b = a["bbox_image"]
        feet.append([b["x"] + b["w"] / 2, b["y"] + b["h"]])
        xy.append([p["x_bottom_middle"], -p["y_bottom_middle"]])   # SoccerNet near side is +y; ours is far side
    if len(feet) < MIN_PLAYERS:
        return None
    feet, xy = np.float32(feet), np.float32(xy)
    H, inl = cv2.findHomography(feet, xy, cv2.RANSAC, 0.5)
    if H is None or inl.sum() < MIN_PLAYERS:
        return None
    hom = np.c_[feet, np.ones(len(feet))] @ H.T
    resid = np.linalg.norm(hom[:, :2] / hom[:, 2:3] - xy, axis=1)
    if np.median(resid[inl.ravel() > 0]) > MAX_MEDIAN_RESID:
        return None
    H_inv = np.linalg.inv(H)
    kp, front = project(H_inv, landmarks())
    vis = front & (kp[:, 0] >= 0) & (kp[:, 0] < w) & (kp[:, 1] >= 0) & (kp[:, 1] < h)
    if vis.sum() < MIN_VISIBLE:
        return None
    per, pf = project(H_inv, perimeter())
    per = per[pf]
    x0, x1 = np.clip(per[:, 0].min(), 0, w), np.clip(per[:, 0].max(), 0, w)
    y0, y1 = np.clip(per[:, 1].min(), 0, h), np.clip(per[:, 1].max(), 0, h)
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    parts = [0, (x0 + x1) / 2 / w, (y0 + y1) / 2 / h, (x1 - x0) / w, (y1 - y0) / h]
    for (x, y), v in zip(kp, vis, strict=True):
        parts += [x / w, y / h, 2] if v else [0, 0, 0]
    return " ".join(f"{p:.6f}" if isinstance(p, float) else str(p) for p in parts)


def main(zip_path: str, out: str) -> None:
    out_dir = Path(out)
    z = zipfile.ZipFile(zip_path)
    clips = sorted({n.split("/")[0] for n in z.namelist() if n.startswith("SNGS-")})
    counts = {"train": 0, "val": 0, "skipped": 0}
    for clip in clips:
        if clip in TEST_CLIPS:
            continue
        split = "val" if clip in VAL_CLIPS else "train"
        d = json.loads(z.read(f"{clip}/Labels-GameState.json"))
        imgs = {im["image_id"]: im for im in d["images"]}
        by_img: dict[str, list] = {}
        for a in d["annotations"]:
            if (a.get("attributes") or {}).get("role") in {"player", "goalkeeper", "referee"}:
                by_img.setdefault(a["image_id"], []).append(a)
        (out_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (out_dir / "labels" / split).mkdir(parents=True, exist_ok=True)
        for k, (iid, im) in enumerate(sorted(imgs.items())):
            if k % EVERY:
                continue
            line = frame_labels(by_img.get(iid, []), im["width"], im["height"])
            if line is None:
                counts["skipped"] += 1
                continue
            raw = np.frombuffer(z.read(f"{clip}/img1/{im['file_name']}"), np.uint8)
            img = cv2.resize(cv2.imdecode(raw, cv2.IMREAD_COLOR), (OUT_W, OUT_H), interpolation=cv2.INTER_AREA)
            stem = f"{clip}_{im['file_name'].split('.')[0]}"
            cv2.imwrite(str(out_dir / "images" / split / f"{stem}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
            (out_dir / "labels" / split / f"{stem}.txt").write_text(line + "\n")
            counts[split] += 1
        print(f"{clip} [{split}] -> totals {counts}", flush=True)
    yaml = (f"path: {out_dir.resolve()}\ntrain: images/train\nval: images/val\n"
            f"kpt_shape: [32, 3]\nflip_idx: {flip_idx()}\nnames:\n  0: pitch\n")
    (out_dir / "data.yaml").write_text(yaml)
    print("done", counts)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
