# Footylytics

Turn broadcast football video into tactical data a coach can use: who is where, who they are (kept through camera cuts), the offside line, pressure on the ball, open pass options, shot quality, and what players do off the ball.

> Work in progress. See [docs/PRD.md](docs/PRD.md) for the product spec and [docs/roadmap.md](docs/roadmap.md) for status.

## Quick start

```bash
uv sync                 # analytics core
uv sync --extra cv      # + computer-vision stack (PyTorch, YOLO, etc.)
uv run pytest
```

## Licence

AGPL-3.0-or-later (required by the Ultralytics YOLO dependency). See [docs/decisions](docs/decisions).

## Data credits

- **StatsBomb Open Data.** Data provided by StatsBomb (https://github.com/statsbomb/open-data). Used to fit the xG model (`scripts/train_xg.py`, `models/xg.json`).
- **SoccerNet Game State Reconstruction.** Used for evaluation and for fine-tuning the pitch-keypoint and re-identification models (research use).
- **roboflow/sports.** Detector and pitch-keypoint starting weights (MIT code; see ADR 0001).
