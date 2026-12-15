# Decisions

The design decisions behind Footylytics: the problem each one solves, the choice made, why, and what it
costs. Later decisions can replace earlier ones; the old record stays, marked as replaced.

| # | Decision | Why, in one line |
|---|---|---|
| 1 | [Licence the project AGPL-3.0](0001-licence-agpl.md) | Required by the Ultralytics YOLO dependency |
| 2 | [Keep footage local; publish runs with a video flag](0002-footage-and-data-only-mode.md) | Broadcast video can't be redistributed |
| 3 | [Appearance embeddings for identity across cuts](0003-identity-across-cuts.md) | Motion, numbers and position each fail somewhere |
| 4 | [Static viewer on Vercel](0004-hosting-static-viewer.md) *(replaced by 6)* | Zero running cost, no backend |
| 5 | [A simple, fitted xG model](0005-xg-model.md) | Calibrated and explainable from open data |
| 6 | [Run the viewer locally; no public deploy](0006-local-viewer.md) | The footage that works can't be published |
| 7 | [Possession by proximity, with a fly-by veto](0007-possession-fly-by-veto.md) | Higher pass recall and precision than either alternative |
