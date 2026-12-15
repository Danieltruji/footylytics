"""Each team's kit colour, measured from the clip, and a plain name for it ("White", "Navy").

The viewer names teams by kit ("White kit", "Green kit") because home and away can't be
told from the footage alone. Results go into the run manifest as
"kits": {"home": {"rgb": [r, g, b], "name": "White"}, "away": {...}}.
"""
from __future__ import annotations

import colorsys
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from footylytics.teams.classifier import shirt_pixels

SAMPLE_EVERY = 12      # frames between samples: about two a second on 25 fps footage


def colour_name(rgb) -> str:
    """A plain colour name for a kit, from its typical RGB (0-255)."""
    r, g, b = (float(v) / 255 for v in rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if v < 0.22:
        return "Black"
    deg = h * 360
    if s < 0.18:
        if v > 0.62:
            return "White"
        if v < 0.5 and s > 0.08 and 170 <= deg < 260:
            return "Navy"            # dark, faintly blue: navy under stadium light (2e57b9)
        return "Dark" if v < 0.5 else "Grey"
    if deg < 20 or deg >= 340:       # red shirts read 10-16 deg under stadium light (121364, 573e61, 0bfacc)
        return "Maroon" if v < 0.45 else "Red"
    if deg < 40:
        return "Orange"
    if deg < 65:
        return "Yellow"
    if deg < 160:
        return "Green"
    if deg < 200:
        return "Teal"
    if deg < 255:
        return "Navy" if v < 0.45 else "Blue"
    if deg < 290:
        return "Purple"
    return "Pink"


def measure_kits(clip, folder, every: int = SAMPLE_EVERY) -> dict:
    """Typical shirt colour per team (outfield players), from sampled frames of the clip."""
    import cv2

    from footylytics.ingest.reader import open_clip

    folder = Path(folder)
    frames = {f["i"]: f for f in json.loads((folder / "frames.json").read_text())}
    wanted = sorted(frames)[::max(1, every // 2)]          # processed frames come every other video frame
    wanted_set = set(wanted)
    per_side: dict[str, list[np.ndarray]] = defaultdict(list)
    _, imgs = open_clip(clip)
    for i, img in enumerate(imgs):
        if i > wanted[-1]:
            break
        if i not in wanted_set:
            continue
        for d in frames[i]["detections"]:
            if d["role"] != "player" or d["side"] not in ("home", "away"):
                continue
            px = shirt_pixels(img, np.array(d["box"]))
            if px is not None:
                per_side[d["side"]].append(np.median(px, axis=0))
    kits = {}
    for side, cols in per_side.items():
        lab = np.median(np.array(cols), axis=0).astype(np.uint8).reshape(1, 1, 3)
        b, g, r = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)[0, 0]
        rgb = [int(r), int(g), int(b)]
        kits[side] = {"rgb": rgb, "name": colour_name(rgb), "samples": len(cols)}
    if len(kits) == 2 and kits["home"]["name"] == kits["away"]["name"]:   # same plain name: tell them apart
        light = max(kits, key=lambda s: sum(kits[s]["rgb"]))
        kits[light]["name"] = f"Light {kits[light]['name'].lower()}"
        dark = "away" if light == "home" else "home"
        kits[dark]["name"] = f"Dark {kits[dark]['name'].lower()}"
    return kits


def add_kits(clip, folder) -> dict:
    """Measure the kits and store them in the run's manifest."""
    folder = Path(folder)
    kits = measure_kits(clip, folder)
    m = json.loads((folder / "manifest.json").read_text())
    m["kits"] = kits
    (folder / "manifest.json").write_text(json.dumps(m, indent=2))
    return kits
