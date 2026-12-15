# Evaluation

How well each stage works, what it was measured on, and where it falls short. Every number here
comes from a script in [`eval/`](../eval) and, where noted, a results file in
[`eval/results/`](../eval/results).

## Datasets

| Dataset | Used for | Ground truth |
|---|---|---|
| [SoccerNet Game State Reconstruction](https://github.com/SoccerNet/sn-gamestate), validation clips SNGS-021–030 | Detection, calibration, identity, possession, offside. Held out from all training and tuning except where stated. | Player boxes, track ids, jersey numbers, pitch positions, ball |
| [Metrica Sports sample data](https://github.com/metrica-sports/sample-data), games 1 and 2 | Event detection (passes, lost balls), isolated from vision errors | Professional tracking at 25 fps plus 1,763 hand-logged passes |
| [StatsBomb open data](https://github.com/statsbomb/open-data), 120 men's matches | Fitting and testing the xG model | 3,241 non-penalty shots with outcomes |
| DFL Bundesliga sample clips via [roboflow/sports](https://github.com/roboflow/sports) (5 × 30 s, wide camera) | End-to-end demo footage | None (checked by eye against the video) |

Raw footage and derived runs are not redistributed (see [Decision 2](decisions/0002-footage-and-data-only-mode.md)).

## Results against the spec

| Requirement ([PRD](PRD.md)) | Target | Result | Status |
|---|---|---|---|
| P0-1 Player detection | mAP@50 ≥ 0.85 | Precision 0.90, recall 0.78 at IoU 0.5 | Not met (recall) |
| P0-2 Team assignment | ≥ 95% of tracklets | 98% of crops, 100% of tracks | Met |
| P0-3 Calibration | ≤ 2 m median position error | 2.09 m (fine-tuned keypoints, GT boxes); 2.25 m end to end on frames graded good | Close |
| P0-4 Shot segmentation | Every hard cut found | 8 / 8 cuts, 0 false over 7,500 frames | Met |
| P0-5 Identity across cuts | ≤ 1 switch per 5 cuts | ~7.5 switches per cut, the same as with no cut | Not met |
| P0-6 Names from lineup | ≥ 70% named correctly | 36% | Not met |
| P0-7 Offside line | Second-last defender, checked by hand | 0.54 m median when drawn; drawn only when certain (see below) | Met |
| P0-8 Pressure | Distance and closing speed | Shown on the ball carrier | Met |
| P0-9 Pass options | P(complete) and value per teammate | Computed and saved; kept off screen (see below) | Changed |
| P1-1 xG | Logistic model on StatsBomb | AUC 0.764 on unseen matches | Met |

## Perception

**Detection.** Precision 0.90 and recall 0.78 for players at IoU 0.5 on SNGS-021–023. Missed
detections, mostly in crowded set pieces, are the main cap on identity (an IDF1 ceiling of about 0.83).

**Calibration.** Pixels are mapped to pitch metres with a homography fitted to detected pitch
keypoints. The off-the-shelf keypoint model generalises poorly to SoccerNet stadiums, so it was
fine-tuned on SoccerNet frames (`scripts/make_pitch_dataset.py`). Measured on 295 frames from the 10
held-out clips, using ground-truth player boxes so only calibration error remains
(`eval/calibration.py`, `eval/results/calibration.json`):

| Keypoint model | Median error | p90 | Within 2 m |
|---|---|---|---|
| roboflow/sports pitch model | 8.39 m | 77.3 m | 7% |
| Fine-tuned, backbone frozen | 3.96 m | 14.3 m | 19% |
| Fine-tuned, full network (shipped) | **2.09 m** | 9.1 m | 48% |
| Perfect keypoints (upper bound) | 0.10 m | | |

The homography itself is not the bottleneck: with perfect keypoints the error equals SoccerNet's
label noise. Every frame is also graded by projecting the painted-line template and measuring its
distance to white line pixels ([`calib/verify.py`](../footylytics/calib/verify.py)). Frames graded
*good* (66% on SoccerNet) have a 2.25 m median player error, against 4.31 m for the rest. Low-grade
frames keep player positions but get no offside line, pressure or pass options. On the wide
Bundesliga camera, 99–100% of frames grade good.

**Teams.** Shirt colour is taken from the torso, with the background estimated from the crop's own
edges so that neon or white kits aren't confused with grass. Colours are clustered into two teams.
When a track's team flips for more than a second, the track is split: that is the tracker swapping
two players. Team accuracy on SoccerNet is 98% per crop and 100% per track.

## Identity

Tracker fragments are stitched into one id per player by motion, appearance (an OSNet re-ID model
fine-tuned on SoccerNet Re-ID) and jersey numbers (EasyOCR), and named from a lineup file.

| Metric (10 held-out clips, `eval/all.py`) | Result |
|---|---|
| IDF1 | 0.48 mean (0.26–0.61) |
| Players with a jersey number | 45%, precision 80% |
| Identities named correctly (`eval/jersey_funnel.py`) | 36% (56 of 157) |

- **Across camera cuts** (`eval/cut_test.py`, real cuts made by joining clips of the same match):
  players keep their id across a cut as often as across the same stretch without one. The limit is
  identity stability in crowded play, not the cut.
- **Jersey naming** is limited by the reader, not the footage: 91% of players are at least 120 px
  tall at some point, but EasyOCR reads about one large crop in four. PARSeq was tested and did not
  improve it.

## Events

### Possession and passes

A pass is possession moving between teammates; a lost ball is possession moving to an opponent.
Event detection was scored on Metrica's professional tracking data, where positions are clean, so
every miss or false event is the logic's fault (`eval/passes_metrica.py`). Tracking is sampled at
12.5 fps, as in the pipeline. A detected pass matches a logged one if the passer and receiver agree
and the time is within 1 s.

| Rule | Passes recall | Passes precision | Lost balls recall / precision |
|---|---|---|---|
| Nearest player within 2 m | 85.9% | 80.9% | 55% / 31% |
| **+ fly-by veto (shipped)** | **91.6%** | **88.0%** | 60% / 47% |
| + fly-by veto, with simulated broadcast noise | 90.7% | 86.8% | 57% / 39% |

Game 2 shown; it was not used to choose any threshold. Game 1: 92.1% recall, 86.2% precision.
Median timing error is 0.16 s (passes are stamped at the passer's last touch).

**Fly-by veto** ([`analytics/touches.py`](../footylytics/analytics/touches.py)). A touch changes the
ball's direction or pace. In Metrica's data, logged touches turn the ball a median 89° and change its
speed by 4.7 m/s, while a ball that runs past a player turns 0° and changes speed by 0.1 m/s. A player
is therefore denied possession when the ball, seen at least 8 times from 0.3 s before it reaches him
to 0.3 s after, follows one straight line at a steady speed (RMS ≤ 0.5 m, faster than 3 m/s). When the
ball is not seen well enough to tell, nothing is vetoed.

A stricter rule, possession only when the ball measurably turns or changes pace within 1 m, scored
higher precision on Metrica (90%) but lost real touches on broadcast footage: camera calibration can
place a player 1–2 m from the ball, and the detector misses frames around contact. The veto keeps the
benefit without that failure mode. The simulated noise (0.3 m ball, 0.5 m players, per frame) is the
jitter measured on the Bundesliga clips.

**Ball cleaning.** Before possession, the detected ball track is cleaned: positions the pipeline
filled in rather than saw, positions more than 3 m off the pitch, and jumps faster than 40 m/s that
don't persist for 0.6 s are dropped. This removed 3–4% of detected ball positions and eliminated
passes invented by false detections on advertising boards.

### Offside

The line is the second-last defender (or the ball if further forward), never in the defending team's
own half, judged at the moment of the pass ([IFAB Law 11](https://www.theifab.com/laws/latest/offside/)).
A pass is flagged offside only if the receiver was beyond the line when it was played.

Because one camera cannot see defenders outside the frame, the line is drawn only when it is certain:
all ten outfield defenders are on screen, or at least four are and the camera covers the full width
of the pitch behind the deepest of them. It must hold for 0.5 s either side. On the wide Bundesliga
camera the line is shown for 54–68% of the clip. On SoccerNet's tighter broadcast camera that
condition is rarely met (4 frames over 10 clips, 0.54 m median error), so the line is usually absent
rather than wrong (`eval/offside.py`).

### Pass options

Completion probability and value gained are computed for every teammate of the ball carrier and saved
in `analytics.json`. They are not shown in the viewer: on 16 Bundesliga passes the model ranked the
actual receiver first 50% of the time against 13% for a random teammate, which is not reliable enough
to present to a coach (`eval/passes.py`).

### Shots and xG

xG is a logistic regression on distance and angle, fitted on StatsBomb open data and tested on 660
shots from unseen matches (`scripts/train_xg.py`, `eval/results/xg.json`, [Decision 5](decisions/0005-xg-model.md)):

| Model | Log loss | Brier | AUC |
|---|---|---|---|
| Constant goal rate | 0.283 | | |
| Fitted (shipped) | 0.253 | 0.071 | 0.764 |
| StatsBomb xG (many more features) | 0.230 | 0.063 | 0.799 |

Shot detection from video is weak: a single camera cannot recover the ball's height, so a shot in the
air projects to the wrong place on the pitch.

## Performance

About 6–7 minutes to process a 30 s clip on an Apple M4 laptop, including detection on every second
frame (12.5 fps), tracking, calibration, re-identification and jersey OCR.

## Known limitations

- **Airborne balls** are projected onto the grass, so their pitch position is wrong until they land.
  This affects long passes and shots.
- **Duels and crowded set pieces**: about 50 real passes per match are still read as lost balls when
  the ball passes close to an opponent, and missed detections fragment identities.
- **Jersey naming** reaches 36% against a 70% target.
- **Single camera**: anything off screen is unknown, which is why the offside line and team shape are
  withheld unless the view supports them.

## Reproducing

```bash
scripts/download.sh models            # detector, ball, pitch and re-ID weights
scripts/download.sh samples           # Bundesliga sample clips
scripts/download.sh gsr valid         # SoccerNet GSR validation split (research licence)

uv run footy process data/samples/08fd33_0.mp4    # one clip end to end -> runs/08fd33_0
uv run python eval/all.py                         # SoccerNet: positions, identity, ball, possession
uv run python eval/passes_metrica.py              # Metrica: passes and lost balls (data in data/metrica/)
uv run python eval/touch_grid.py 2 0.3            # touch rules compared, with simulated noise
```
