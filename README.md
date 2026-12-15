# Footylytics

Footylytics turns broadcast football video into tactical data. From a single camera it detects and
tracks every player, maps them onto the pitch, keeps their identities, and derives possession,
passes, lost balls, pressure on the ball and the offside line. A local web viewer plays the clip
back with the analysis drawn on the footage and on a live top-down pitch.

The pitch-landmark and re-ID models are fine-tuned on SoccerNet, the event logic is scored against
professionally hand-logged matches, and the known limits are written down alongside the results:
[docs/evaluation.md](docs/evaluation.md).

| Measured | Result |
|---|---|
| Pass detection (Metrica Sports, match not used for tuning) | 91.6% recall, 88.0% precision |
| Player position error, frames graded good (SoccerNet) | 2.25 m median |
| Pitch calibration after keypoint fine-tuning (SoccerNet) | 8.39 m → 2.09 m median |
| Team assignment (SoccerNet) | 100% of tracks |
| Camera cuts found | 8 / 8, no false cuts |

## How it works

```
clip ─▶ cuts ─▶ detection ─▶ tracking ─▶ teams ─▶ calibration ─▶ pitch positions
                                                                     │
viewer ◀── publish ◀── events, possession, offside, pressure ◀── identity
```

1. **Cuts and shots.** Hard cuts split the clip into camera shots; tracking and calibration reset at
   each one.
2. **Detection and tracking.** YOLOv8 finds players, goalkeepers, referees and the ball; ByteTrack
   links detections over time.
3. **Teams.** Each player's shirt colour is clustered into two kits. A track whose team flips for
   over a second is split, since that is the tracker swapping two players.
4. **Calibration.** A pose model finds pitch landmarks; a homography maps pixels to metres. Every
   frame is graded by how well the painted lines fit, and low-grade frames get no tactical metrics.
5. **Identity.** Track fragments are joined by motion, appearance (OSNet re-ID) and jersey numbers
   (EasyOCR), and named from an optional lineup.
6. **Analytics.** The ball track is cleaned, possession is assigned (nearest player, except where the
   ball clearly ran past him), and passes, lost balls, shots with xG, pressure, team shape and an
   offside line that is only drawn when the camera shows the whole back line.

Design decisions and the alternatives considered are recorded in [docs/decisions](docs/decisions).

## Viewer

- **Video** with player markers, the ball, pressure on the carrier and the offside line in the
  camera's perspective. Hover a player to see who it is; click to open their stats.
- **Live pitch** with both teams' shapes, recent movement and the referees.
- **Overview** comparing the two teams (possession, distance, sprints, passes, turnovers).
- **Players**, sortable, with a per-player panel: speed over time, a heat map and CSV export.
- **Events**, a live feed of passes, lost balls and shots that can be filtered by team and player.

## Getting started

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20+. Processing runs on CPU or Apple
Silicon (MPS); a 30 s clip takes about 6–7 minutes on an M4.

```bash
uv sync --extra cv                  # Python package and the computer-vision stack
scripts/download.sh models          # detector, ball, pitch and re-ID weights -> models/
scripts/download.sh samples         # five 30 s Bundesliga clips -> data/samples/

uv run footy process data/samples/0bfacc_0.mp4                    # -> runs/0bfacc_0
uv run footy publish runs/0bfacc_0 --clip data/samples/0bfacc_0.mp4 --video

cd viewer && npm install && npm run dev                           # http://localhost:5175
```

Other commands: `footy info` summarises a run, `footy analyze` recomputes the analytics, `footy
identify` re-runs identity (optionally with `--lineup`, see
[examples/lineup.example.json](examples/lineup.example.json)), and `footy correct` applies a JSON
file of manual identity fixes.

The downloaded weights are the public starting points. The fine-tuned pitch-landmark and re-ID
models used for the results above are trained from SoccerNet with `scripts/make_pitch_dataset.py`,
`scripts/make_reid_dataset.py` and `scripts/train_reid.py`; without them the pipeline falls back to
the public weights and calibration is markedly less accurate.

## Project layout

```
footylytics/        Python package
  ingest/           video and frame-folder reading, cut detection
  detect/ track/    YOLOv8 detection, ByteTrack tracking
  teams/            kit-colour team assignment and kit naming
  calib/            pitch landmarks to homography, line-fit grading
  identity/         re-ID fingerprints, jersey OCR, fragment linking, corrections
  analytics/        possession, events, offside, pressure, pass options, xG
  io/               run file schema, lineups
  pipeline.py       clip -> run folder
  cli.py            the `footy` command
viewer/             React + Vite viewer (reads published runs as static JSON)
eval/               evaluation scripts; results in eval/results/
scripts/            downloads, dataset building and training
tests/              pytest suite
docs/               spec, evaluation, decision records
```

## Development

```bash
uv sync --extra cv --group dev
uv run pytest
uv run ruff check .
cd viewer && npm run build
```

## Data and credits

- [SoccerNet Game State Reconstruction](https://github.com/SoccerNet/sn-gamestate) and SoccerNet
  Re-ID: evaluation, and fine-tuning the pitch-landmark and re-ID models (research use).
- [Metrica Sports sample data](https://github.com/metrica-sports/sample-data): tracking and event
  data used to evaluate pass detection.
- [StatsBomb Open Data](https://github.com/statsbomb/open-data): shots used to fit the xG model.
- [roboflow/sports](https://github.com/roboflow/sports): detector and pitch-landmark starting weights,
  and the DFL Bundesliga sample clips (local use only; footage is not redistributed).
- [BoxMOT](https://github.com/mikel-brostrom/boxmot): OSNet re-ID weights.
- Vidal-Codina et al. (2022), *Automatic event detection in football using tracking data*, Sports
  Engineering 25:18: the touch criterion behind the possession rule.

## Licence

[AGPL-3.0-or-later](LICENSE), required by the Ultralytics YOLO dependency
([Decision 1](docs/decisions/0001-licence-agpl.md)).
