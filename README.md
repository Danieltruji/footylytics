# Footylytics

Turn broadcast football video into tactical data a coach can use: who is where, who they are (kept through camera cuts), the offside line, pressure on the ball, open pass options, shot quality, and what players do off the ball.

> Work in progress. See [docs/PRD.md](docs/PRD.md) for the product spec and [docs/roadmap.md](docs/roadmap.md) for status.

## Quick start

```bash
uv sync                 # analytics core
uv sync --extra cv      # + computer-vision stack (PyTorch, YOLO, etc.)
uv run pytest
```

## Viewer

A match-analysis screen where the footage stays clear. The analysis is marked on the play like chalk lines on a floodlit pitch (design system: [DESIGN.md](DESIGN.md)).
- **On the footage:** player rings and name chips, the offside line in true perspective, and pass options with completion chances and pressure on the ball.
- **Space-control map:** a small Voronoi map in a top corner. It moves aside or folds away whenever the ball is underneath.
- **Under the video:** one strip with the player on the ball and every live statistic, then event marks on the scrub bar.

Clips without publishable video play as **data only** on a top-down pitch.

```bash
footy publish runs/<name>                         # data only
footy publish runs/<name> --clip <video|frames> --video   # with a local preview video (mp4s are gitignored)
cd viewer && npm install && npm run dev           # http://localhost:5175
```

**Correcting the model:**
1. Click a player to rename or renumber them, change their team, merge two identities into one player, or mark the referee. Fixes apply to every frame and are saved in the browser.
2. **Export** writes `corrections.<run>.json`.
3. Apply it to the run with `footy correct runs/<name> corrections.<run>.json`. That re-runs identity and analytics with the fixes, and they are re-applied on every future `footy identify`.

## Licence

AGPL-3.0-or-later (required by the Ultralytics YOLO dependency). See [docs/decisions](docs/decisions).

## Data credits

- **StatsBomb Open Data.** Data provided by StatsBomb (https://github.com/statsbomb/open-data). Used to fit the xG model (`scripts/train_xg.py`, `models/xg.json`).
- **SoccerNet Game State Reconstruction.** Used for evaluation and for fine-tuning the pitch-keypoint and re-identification models (research use).
- **roboflow/sports.** Detector and pitch-keypoint starting weights (MIT code; see ADR 0001).
