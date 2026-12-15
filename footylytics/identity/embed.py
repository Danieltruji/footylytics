"""Appearance fingerprints: an OSNet re-identification embedding per player crop.

OSNet (Zhou et al. 2019) maps a person crop to a 512-d vector where crops of
the same person land close together (cosine similarity), across poses and
camera views. Weights: BoxMOT's osnet_x0_25_msmt17 (trained on MSMT17), in
models/reid/, loaded through BoxMOT's encoder; the OSNet module is then called
directly on our own crops (via BoxMOT's private `_runtime`, pinned by the lockfile).

Per tracker id we keep the mean of the embeddings of its best crops (largest,
least likely to be occluded), L2-normalised: one fingerprint per fragment.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

WEIGHTS = Path("models/reid/osnet_x0_25_msmt17.pt")              # generic pedestrian re-ID (BoxMOT)
FOOTBALL_WEIGHTS = Path("models/reid/osnet_x0_25_soccernet.pt")  # fine-tuned on SoccerNet (scripts/train_reid.py)
MIN_H = 40          # pixels: smaller crops are too blurry to fingerprint
TOP_K = 8           # crops per fragment kept for its fingerprint


class Embedder:
    def __init__(self, weights: str | Path = WEIGHTS, device: str | None = None,
                 football: str | Path | None = FOOTBALL_WEIGHTS):
        import boxmot.reid as reid
        import torch

        from footylytics.detect.detector import device as pick

        self.dev = device or pick()
        enc = reid.create_reid_encoder(str(weights), device=self.dev, allow_download=False)
        rt = enc._runtime                      # the PyTorch backend holding the OSNet module
        self.model = rt.model
        if football and Path(football).exists():        # prefer the football fine-tune when it has been trained
            self.model.load_state_dict(torch.load(football, map_location="cpu"), strict=False)
            self.weights = Path(football)
        else:
            self.weights = Path(weights)
        self.model = self.model.to(self.dev).eval()
        self.h, self.w = rt.input_shape
        def _arr(v):  # BoxMOT may hold these as device tensors
            return np.asarray(v.detach().cpu() if hasattr(v, "detach") else v, np.float32).reshape(1, 1, 3)

        self.mean, self.std = _arr(rt.mean_array), _arr(rt.std_array)
        self.torch = torch

    def __call__(self, frame_bgr: np.ndarray, boxes: np.ndarray) -> np.ndarray:
        """L2-normalised embeddings (N, 512) for pixel boxes (N, 4) in one frame."""
        import cv2

        if len(boxes) == 0:
            return np.zeros((0, 512), np.float32)
        H, W = frame_bgr.shape[:2]
        crops = []
        for x1, y1, x2, y2 in np.asarray(boxes, float):
            x1, y1 = int(max(x1, 0)), int(max(y1, 0))
            x2, y2 = int(min(x2, W)), int(min(y2, H))
            c = frame_bgr[y1:max(y2, y1 + 2), x1:max(x2, x1 + 2)]
            c = cv2.resize(c, (self.w, self.h), interpolation=cv2.INTER_LINEAR)[:, :, ::-1].astype(np.float32) / 255
            crops.append((c - self.mean) / self.std)
        x = self.torch.from_numpy(np.stack(crops).transpose(0, 3, 1, 2).copy()).to(self.dev)
        with self.torch.no_grad():
            f = _features(self.model, x).float().cpu().numpy()
        return f / (np.linalg.norm(f, axis=1, keepdims=True) + 1e-9)


def _features(m, x):
    """The 512-d fingerprint before the identity classifier (same vector the fine-tune trains)."""
    for name in ("conv1", "maxpool", "conv2", "conv3", "conv4", "conv5"):
        x = getattr(m, name)(x)
    return m.fc(m.global_avgpool(x).flatten(1))


class FragmentGallery:
    """Collects crop embeddings per tracker id and reduces them to one fingerprint each."""

    def __init__(self):
        self.items: dict[int, list[tuple[float, np.ndarray, int]]] = {}

    def add(self, ids, boxes, embs, frame: int = 0) -> None:
        for i, b, e in zip(ids, boxes, embs, strict=True):
            h = float(b[3] - b[1])
            if h < MIN_H:
                continue
            lst = self.items.setdefault(int(i), [])
            lst.append((h, e, frame))
            if len(lst) > 4 * TOP_K:            # keep memory bounded: drop the smallest crops
                lst.sort(key=lambda x: -x[0])
                del lst[2 * TOP_K:]

    def split(self, old: int, new: int, from_frame: int) -> None:
        """Move the crops of `old` taken at or after from_frame to `new` (the tracker swapped people)."""
        lst = self.items.get(old, [])
        moved = [x for x in lst if x[2] >= from_frame]
        if moved:
            self.items[old] = [x for x in lst if x[2] < from_frame]
            self.items.setdefault(new, []).extend(moved)

    def fingerprints(self) -> dict[int, np.ndarray]:
        out = {}
        for i, lst in self.items.items():
            if not lst:
                continue
            best = sorted(lst, key=lambda x: -x[0])[:TOP_K]
            m = np.mean([x[1] for x in best], axis=0)
            out[i] = m / (np.linalg.norm(m) + 1e-9)
        return out


def save(folder: str | Path, fps: dict[int, np.ndarray]) -> None:
    ids = np.array(sorted(fps), dtype=np.int64)
    np.savez_compressed(Path(folder) / "embeddings.npz", ids=ids,
                        emb=np.stack([fps[i] for i in ids]) if len(ids) else np.zeros((0, 512)))


def load(folder: str | Path) -> dict[int, np.ndarray]:
    p = Path(folder) / "embeddings.npz"
    if not p.exists():
        return {}
    z = np.load(p)
    return {int(i): e for i, e in zip(z["ids"], z["emb"], strict=True)}


def embed_run(clip: str | Path, folder: str | Path, every: int = 2, log=print) -> dict[int, np.ndarray]:
    """Fingerprint every fragment of an existing run (ids as in frames.json) from its clip."""
    from footylytics.ingest.reader import open_clip

    src = Path(folder) / "fragments.json"          # raw tracker fragments, if identity has already run
    if not src.exists():
        src = Path(folder) / "frames.json"
    frames = {f["i"]: f for f in json.loads(src.read_text())}
    keep = sorted(frames)[::every]
    keep_set = set(keep)
    emb, gal = Embedder(), FragmentGallery()
    _, imgs = open_clip(clip)
    for i, img in enumerate(imgs):
        if i > keep[-1]:
            break
        if i not in keep_set:
            continue
        dets = [d for d in frames[i]["detections"] if d["role"] != "referee"]
        if dets:
            boxes = np.array([d["box"] for d in dets])
            gal.add([d["id"] for d in dets], boxes, emb(img, boxes))
    fps = gal.fingerprints()
    save(folder, fps)
    log(f"fingerprinted {len(fps)} fragments")
    return fps
