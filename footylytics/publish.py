"""Publish a run to the viewer: viewer/public/runs/<name>/ plus an index of runs.

Only what the viewer needs is copied: manifest, frames, analytics, events. Video is
included only when asked for (--video): it is encoded to a web-friendly mp4 from the
clip (file or image folder). mp4s are gitignored, so licensed footage is never committed
or deployed; without a video the viewer runs in data-only mode (Decision 2).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

VIEWER_RUNS = Path("viewer/public/runs")
FILES = ("manifest.json", "frames.json", "analytics.json", "events.json")


def _encode_video(clip: Path, out: Path, fps: float) -> None:
    """H.264 mp4 at most 1280 px wide, from a video file or a folder of numbered frames."""
    if clip.is_dir():
        frames = sorted(clip.glob("*.jpg"))
        pattern = str(clip / f"%0{len(frames[0].stem)}d.jpg")
        src = ["-framerate", str(fps), "-start_number", str(int(frames[0].stem)), "-i", pattern]
    else:
        src = ["-i", str(clip)]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *src, "-vf", "scale='min(1280,iw)':-2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "24", "-movflags", "+faststart", "-an",
                    str(out)], check=True)


def publish(run: str | Path, clip: str | Path | None = None, video: bool = False,
            dest: str | Path = VIEWER_RUNS) -> Path:
    run, dest = Path(run), Path(dest)
    m = json.loads((run / "manifest.json").read_text())
    out = dest / m["name"]
    out.mkdir(parents=True, exist_ok=True)
    for f in FILES:
        if (run / f).exists():
            shutil.copy(run / f, out / f)
    has_video = False
    if video:
        if clip is None:
            raise ValueError("--video needs the clip (video file or frame folder)")
        _encode_video(Path(clip), out / "clip.mp4", m["fps"])
        has_video = True
    meta = json.loads((out / "manifest.json").read_text())
    meta["video"] = "clip.mp4" if has_video else None
    (out / "manifest.json").write_text(json.dumps(meta, indent=2))
    # index of all published runs
    index = []
    for d in sorted(p for p in dest.iterdir() if (p / "manifest.json").exists()):
        mm = json.loads((d / "manifest.json").read_text())
        index.append({"name": mm["name"], "home": mm["home"], "away": mm["away"], "source": mm["source"],
                      "n_frames": mm["n_frames"], "fps": mm["fps"], "video": mm.get("video") is not None,
                      "licensed_video": mm.get("has_video", False)})
    (dest / "index.json").write_text(json.dumps(index, indent=2))
    return out
