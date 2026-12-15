"""The run format: the contract between the pipeline and the viewer.

A run folder `runs/<name>/` holds:
  manifest.json   RunManifest: clip info, teams, players, shots, licence flag
  frames.json     list[Frame]: per-frame detections, pixel boxes and pitch positions
  analytics.json  per-moment analysis: possession, offside line, pressure, pass options, shape
  events.json     passes, turnovers and shots (both written by footylytics.analytics.run)

Pitch coordinates are metres, centre (0, 0), *not* oriented; each frame says
which way the home team attacks so the viewer and analytics can orient.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

Role = Literal["player", "goalkeeper", "referee", "ball"]
Side = Literal["home", "away"]
ShotType = Literal["wide", "close"]

SCHEMA_VERSION = 1


@dataclass
class Detection:
    id: int                         # stable identity id for the whole clip (not the raw tracker id)
    role: Role
    side: Side | None               # None for referees and the ball
    box: list[float]                # pixel [x1, y1, x2, y2]
    xy: list[float] | None = None   # pitch metres; None in close-ups or when calibration failed
    conf: float = 1.0


@dataclass
class Frame:
    i: int                          # frame index in the clip
    t: float                        # seconds from clip start
    shot: int                       # shot (camera segment) index
    shot_type: ShotType
    home_attacks: int               # +1 if home attacks +x in this frame, else -1
    detections: list[Detection] = field(default_factory=list)
    ball: list[float] | None = None  # pitch metres (short gaps filled by straight lines, for drawing)
    ball_seen: bool | None = None    # the detector actually saw the ball in this frame (False = filled in);
                                     # None in runs made before this was recorded (see `footy reball`)
    homography: list[list[float]] | None = None  # 3x3 pixel -> pitch, for back-projecting overlays
    calib_quality: str | None = None  # "good" or "low" (line-fit check, footylytics.calib.verify); None = uncalibrated
    line_cost: float | None = None    # mean truncated distance (px) from the projected line template to painted lines


@dataclass
class Player:
    id: int
    side: Side
    number: int | None
    name: str | None
    number_conf: float = 0.0        # vote confidence for the jersey number
    provisional: bool = False       # identity not yet confirmed across a cut


@dataclass
class Event:
    t: float
    type: Literal["pass", "turnover", "shot"]
    from_id: int | None
    to_id: int | None
    team: Side | None
    xg: float | None = None


@dataclass
class RunManifest:
    name: str
    source: str                     # where the footage came from (credit line)
    has_video: bool                 # False -> viewer runs in data-only mode (Decision 2)
    fps: float
    width: int
    height: int
    n_frames: int
    home: str
    away: str
    pitch: list[float] = field(default_factory=lambda: [105.0, 68.0])
    players: list[Player] = field(default_factory=list)
    shots: list[dict] = field(default_factory=list)   # [{"start": i, "end": i, "type": "wide"|"close"}]
    schema_version: int = SCHEMA_VERSION
    kits: dict = field(default_factory=dict)          # side -> {"rgb", "name", "samples"} (teams.kits.add_kits)


def _dump(obj, path: Path) -> None:
    path.write_text(json.dumps(obj, separators=(",", ":"), default=lambda o: asdict(o)))


def write_run(folder: str | Path, manifest: RunManifest, frames: list[Frame], events: list[Event]) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps(asdict(manifest), indent=2))
    _dump([asdict(f) for f in frames], folder / "frames.json")
    _dump([asdict(e) for e in events], folder / "events.json")
    return folder


def read_manifest(folder: str | Path) -> RunManifest:
    d = json.loads((Path(folder) / "manifest.json").read_text())
    d["players"] = [Player(**p) for p in d.get("players", [])]
    return RunManifest(**d)
