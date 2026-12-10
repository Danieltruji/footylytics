"""Fine-tune OSNet appearance fingerprints on football crops (data/reid_ds).

Generic re-ID (pedestrians, MSMT17) can't tell teammates apart: identical kits.
Here every batch is drawn from ONE match (P identities x K crops), so the hard
negatives the triplet loss learns from are teammates and opponents in that same
match. Loss: label-smoothed cross-entropy over identities + batch-hard triplet.

Each epoch is scored on the validation clips by:
  * teammate AUC: P(cos(same player) > cos(teammate)), the failure we measured (0.62-0.67)
  * rank-1: a player's early-clip fingerprint retrieves their own late-clip one,
    among everyone in that match
The best epoch by teammate AUC is saved to models/reid/osnet_x0_25_soccernet.pt.

  uv run python scripts/train_reid.py --epochs 15
"""
from __future__ import annotations

import argparse
import random
import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DS = ROOT / "data/reid_ds"
OUT = ROOT / "models/reid/osnet_x0_25_soccernet.pt"
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def index(split: str):
    """clip -> list of (identity key, team, [image paths])"""
    out = defaultdict(list)
    for ident in sorted((DS / split).glob("*/*")):
        imgs = sorted(ident.glob("*.jpg"))
        if len(imgs) >= 2:
            out[ident.parent.name].append((f"{ident.parent.name}_{ident.name}", ident.name.split("_", 1)[1], imgs))
    return out


def load(path: Path, train: bool) -> np.ndarray:
    im = cv2.imread(str(path))[:, :, ::-1].astype(np.float32) / 255
    if train:
        if random.random() < 0.5:
            im = im[:, ::-1]
        im = np.clip(im * random.uniform(0.8, 1.2) + random.uniform(-0.08, 0.08), 0, 1)
        pad = np.pad(im, ((10, 10), (5, 5), (0, 0)), mode="edge")
        y, x = random.randint(0, 20), random.randint(0, 10)
        im = pad[y:y + 256, x:x + 128]
        if random.random() < 0.5:                       # random erasing: simulates occlusion
            h, w = random.randint(30, 120), random.randint(20, 60)
            y, x = random.randint(0, 256 - h), random.randint(0, 128 - w)
            im = im.copy()
            im[y:y + h, x:x + w] = np.random.rand(h, w, 3)
    return ((im - MEAN) / STD).transpose(2, 0, 1).copy()


def build_model(dev: str):
    import boxmot.reid as reid

    enc = reid.create_reid_encoder(str(ROOT / "models/reid/osnet_x0_25_msmt17.pt"), device="cpu",
                                   allow_download=False)
    return enc._runtime.model.to(dev)


def features(m, x):
    """512-d fingerprint (before the identity classifier), the same vector used at inference."""
    for name in ("conv1", "maxpool", "conv2", "conv3", "conv4", "conv5"):
        x = getattr(m, name)(x)
    return m.fc(m.global_avgpool(x).flatten(1))


def batch_hard_triplet(f: torch.Tensor, y: torch.Tensor, margin: float = 0.3) -> torch.Tensor:
    f = F.normalize(f, dim=1)
    d = 1 - f @ f.t()
    same = y[:, None] == y[None, :]
    hardest_pos = (d * same).max(1).values
    hardest_neg = (d + same * 4.0).min(1).values
    return F.relu(hardest_pos - hardest_neg + margin).mean()


@torch.no_grad()
def evaluate(m, dev: str, split: str = "val") -> dict:
    m.eval()
    aucs, r1 = [], []
    for _clip, ids in index(split).items():
        early, late, teams = [], [], []
        for _key, team, imgs in ids:
            half = len(imgs) // 2
            embs = []
            for chunk in (imgs[:half], imgs[half:]):
                x = torch.from_numpy(np.stack([load(p, False) for p in chunk[:16]])).to(dev)
                e = F.normalize(features(m, x), dim=1).mean(0)
                embs.append(F.normalize(e, dim=0).cpu().numpy())
            early.append(embs[0])
            late.append(embs[1])
            teams.append(team)
        E, L = np.stack(early), np.stack(late)
        S = E @ L.T
        r1 += list(S.argmax(1) == np.arange(len(ids)))
        for i in range(len(ids)):
            mates = [j for j in range(len(ids)) if j != i and teams[j] == teams[i]]
            aucs += [float(S[i, i] > S[i, j]) + 0.5 * float(S[i, i] == S[i, j]) for j in mates]
    m.train()
    return {"teammate_auc": float(np.mean(aucs)), "rank1": float(np.mean(r1))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--P", type=int, default=16)
    ap.add_argument("--K", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--steps", type=int, default=400, help="batches per epoch")
    args = ap.parse_args()
    random.seed(0)
    torch.manual_seed(0)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"

    train = index("train")
    keys = [k for ids in train.values() for k, _, _ in ids]
    label = {k: i for i, k in enumerate(keys)}
    clips = [c for c, ids in train.items() if len(ids) >= args.P // 2]

    m = build_model(dev)
    m.classifier = torch.nn.Linear(512, len(keys)).to(dev)
    opt = torch.optim.Adam(m.parameters(), lr=args.lr, weight_decay=5e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)

    base = evaluate(m, dev)
    print(f"epoch 0 (pretrained MSMT17): teammate AUC {base['teammate_auc']:.3f}  rank-1 {base['rank1']:.3f}",
          flush=True)
    best = base["teammate_auc"]
    m.train()
    for ep in range(1, args.epochs + 1):
        tot = 0.0
        for _ in range(args.steps):
            pool = train[random.choice(clips)]           # one match per batch: teammates are the negatives
            ids = random.sample(pool, k=min(args.P, len(pool)))
            batch, ys = [], []
            for key, _team, imgs in ids:
                for p in random.choices(imgs, k=args.K):
                    batch.append(load(p, True))
                    ys.append(label[key])
            x = torch.from_numpy(np.stack(batch)).to(dev)
            y = torch.tensor(ys, device=dev)
            f = features(m, x)
            loss = F.cross_entropy(m.classifier(f), y, label_smoothing=0.1) + batch_hard_triplet(f, y)
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += loss.item()
        sched.step()
        v = evaluate(m, dev)
        mark = ""
        if v["teammate_auc"] > best:
            best = v["teammate_auc"]
            OUT.parent.mkdir(parents=True, exist_ok=True)
            torch.save({k: t for k, t in m.state_dict().items() if not k.startswith("classifier")}, OUT)
            mark = "  <- saved"
        print(f"epoch {ep}: loss {tot / args.steps:.3f}  teammate AUC {v['teammate_auc']:.3f}  "
              f"rank-1 {v['rank1']:.3f}{mark}", flush=True)
    print(f"best teammate AUC {best:.3f}; weights: {OUT}")


if __name__ == "__main__":
    main()
