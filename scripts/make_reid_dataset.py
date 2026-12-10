"""Build a football re-identification dataset from SoccerNet GSR ground truth.

Every labelled player and goalkeeper track in a clip is one identity
("<clip>_<track>"). Crops are cut from the frames inside the zip (never fully
extracted), padded slightly, resized to OSNet's 256x128 input and saved as
  data/reid_ds/<split>/<clip>/<track>_<team>/<frame>.jpg
The team in the folder name lets training build batches of teammates, and lets
evaluation measure separation within a team (the case generic re-ID fails at).

Splits use the same held-out clips as the calibration work:
  test SNGS-021..030 (never used), val SNGS-031..033 (model selection), train = the rest.

  uv run python scripts/make_reid_dataset.py data/soccernet/gamestate-2024/valid.zip data/reid_ds
"""
from __future__ import annotations

import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

TEST = {f"SNGS-{n:03d}" for n in range(21, 31)}
VAL = {"SNGS-031", "SNGS-032", "SNGS-033"}
EVERY = 10          # frames between samples of the same track
MIN_H = 40          # pixels
PAD = 0.08          # relative padding around the box
OUT_W, OUT_H = 128, 256


def main(zip_path: str, out: str) -> None:
    out_dir = Path(out)
    z = zipfile.ZipFile(zip_path)
    clips = sorted({n.split("/")[0] for n in z.namelist() if n.startswith("SNGS-")})
    totals = defaultdict(int)
    for clip in clips:
        split = "test" if clip in TEST else "val" if clip in VAL else "train"
        d = json.loads(z.read(f"{clip}/Labels-GameState.json"))
        fname = {im["image_id"]: im["file_name"] for im in d["images"]}
        by_frame = defaultdict(list)
        for a in d["annotations"]:
            attr = a.get("attributes") or {}
            if attr.get("role") not in {"player", "goalkeeper"} or not attr.get("team"):
                continue
            k = int(fname[a["image_id"]].split(".")[0])
            if k % EVERY == 0 and a["bbox_image"]["h"] >= MIN_H:
                by_frame[a["image_id"]].append(a)
        n = 0
        for iid, anns in by_frame.items():
            img = cv2.imdecode(np.frombuffer(z.read(f"{clip}/img1/{fname[iid]}"), np.uint8), cv2.IMREAD_COLOR)
            H, W = img.shape[:2]
            for a in anns:
                b = a["bbox_image"]
                px, py = PAD * b["w"], PAD * b["h"]
                x1, y1 = int(max(b["x"] - px, 0)), int(max(b["y"] - py, 0))
                x2, y2 = int(min(b["x"] + b["w"] + px, W)), int(min(b["y"] + b["h"] + py, H))
                crop = cv2.resize(img[y1:y2, x1:x2], (OUT_W, OUT_H), interpolation=cv2.INTER_LINEAR)
                folder = out_dir / split / clip / f"{a['track_id']:03d}_{a['attributes']['team']}"
                folder.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(folder / f"{fname[iid].split('.')[0]}.jpg"), crop, [cv2.IMWRITE_JPEG_QUALITY, 90])
                n += 1
        totals[split] += n
        print(f"{clip} [{split}] {n} crops -> totals {dict(totals)}", flush=True)
    print("done", dict(totals))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
