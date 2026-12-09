"""Benchmark pitch calibration on held-out SoccerNet clips.

Isolates calibration error: uses SoccerNet's own player boxes (so detection
errors don't count) and measures how far our homography puts their feet from
SoccerNet's pitch positions. Runs on clips never used in training.

  uv run python eval/calibration.py models/football-pitch-detection.pt [more weights...]
"""
from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from footylytics.calib.pitch import apply, fit_homography  # noqa: E402
from footylytics.detect.detector import device  # noqa: E402

ZIP = "data/soccernet/gamestate-2024/valid.zip"
TEST_CLIPS = [f"SNGS-{n:03d}" for n in range(21, 31)]
EVERY = 25   # one frame per second


def load_frames(z: zipfile.ZipFile):
    """Yield (image, feet_px (N,2), truth_xy (N,2)) for sampled test frames."""
    for clip in TEST_CLIPS:
        d = json.loads(z.read(f"{clip}/Labels-GameState.json"))
        by_img: dict[str, list] = {}
        for a in d["annotations"]:
            p = a.get("bbox_pitch") or {}
            role = (a.get("attributes") or {}).get("role")
            if role in {"player", "goalkeeper", "referee"} and "x_bottom_middle" in p:
                b = a["bbox_image"]
                by_img.setdefault(a["image_id"], []).append(
                    ([b["x"] + b["w"] / 2, b["y"] + b["h"]], [p["x_bottom_middle"], -p["y_bottom_middle"]]))
        for k, im in enumerate(sorted(d["images"], key=lambda i: i["file_name"])):
            g = by_img.get(im["image_id"], [])
            if k % EVERY or not g:
                continue
            img = cv2.imdecode(np.frombuffer(z.read(f"{clip}/img1/{im['file_name']}"), np.uint8), cv2.IMREAD_COLOR)
            yield clip, img, np.array([f for f, _ in g]), np.array([t for _, t in g])


def benchmark(weights: list[str]) -> dict:
    from ultralytics import YOLO

    models = {w: YOLO(w) for w in weights}
    errs = {w: [] for w in weights}
    cover = {w: [] for w in weights}
    with zipfile.ZipFile(ZIP) as z:
        for _clip, img, feet, truth in load_frames(z):
            for w, m in models.items():
                r = m(img, imgsz=640, device=device(), verbose=False, conf=0.3)[0]
                H = None
                if r.keypoints is not None and len(r.keypoints) and r.keypoints.conf is not None:
                    k = int(r.boxes.conf.argmax())
                    H = fit_homography(r.keypoints.xy[k].cpu().numpy(), r.keypoints.conf[k].cpu().numpy(),
                                       image_size=img.shape[1::-1])
                cover[w].append(H is not None)
                if H is not None:
                    errs[w] += np.linalg.norm(apply(H, feet) - truth, axis=1).tolist()
    out = {}
    for w in weights:
        e = np.array(errs[w])
        out[w] = {
            "frames": len(cover[w]),
            "calibrated": round(float(np.mean(cover[w])), 3),
            "median_m": round(float(np.median(e)), 2) if len(e) else None,
            "p90_m": round(float(np.percentile(e, 90)), 2) if len(e) else None,
            "within_2m": round(float(np.mean(e <= 2)), 3) if len(e) else None,
        }
    return out


if __name__ == "__main__":
    res = benchmark(sys.argv[1:])
    for w, r in res.items():
        print(f"{Path(w).parent.parent.name + '/' + Path(w).name:40s} {r}")
    Path("eval/results").mkdir(parents=True, exist_ok=True)
    Path("eval/results/calibration.json").write_text(json.dumps(res, indent=2))
