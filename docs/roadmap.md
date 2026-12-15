# Roadmap

Status key: ✅ done · ⚠️ built, PRD targets not yet met · 🔨 in progress · ⏳ next · 💤 parking lot

| Phase | Days | Status | Items |
|---|---|---|---|
| Foundations | 0 | ✅ | PRD, ADRs, repo scaffold, analytics ported from prototype with tests, data downloads |
| Perception | 1–4 | ✅ | Detection + ByteTrack, kit-colour teams, keypoints → homography, smoother, minimap, overlay video. Pitch model fine-tuned on SoccerNet: calibration error 8.4 m → 2.1 m, end-to-end 2.4 m median (target 2 m, just over) |
| Identity | 5–6 | ⚠️ | Built: shot segmentation, motion stitching, football re-ID (teammate separation 0.62–0.67 → 0.88–0.95), appearance + number merge, jersey OCR, lineup names. IDF1 0.48–0.61. Not met: P0-5 (cuts untested), P0-6 (naming below 70%). See *Identity: PRD target check* |
| Analytics | 7–8 | ⚠️ | Built: possession (team right 83%), passes/turnovers, offside line, pressure, top-3 pass options, space share, defensive shape, fitted xG, calibration check (good frames 2.25 m). Weak: shot detection (airborne ball). See logs below |
| Viewer and deploy | 9–12 | 🔨 | ✅ viewer (screenshot layout, data-only mode, correction tool, `footy publish` / `footy correct`). ⏳ eval report, Vercel deploy, demo video, case study, retro |

## Parking lot 💤
- Analyst correction UI (P1-4)
- Burned-in demo export (P1-5)
- Upload + cloud processing (P2)
- Full-match chunked processing (P2)
- Model-based event detection (P2)
- Draft XI tie-in on the World Cup site (P2, separate repo)

## Perception log (2026-12-09)
| Metric (SoccerNet GSR valid, SNGS-021..023) | Result | Target |
|---|---|---|
| Detection precision / recall (IoU 0.5) | 0.90 / 0.78 | mAP@50 ≥ 0.85 |
| Team accuracy (kit colour + KMeans) | 0.93 | ≥ 0.95 |
| Calibrated frames | 0.99 | — |
| Position error, median (GT boxes, our calibration) | 4.2–6.9 m | ≤ 2 m |
| Processing speed (M4, stride 2) | ~13 min per minute of video | ≤ 15 min |

Findings:
- The homography smoother probed pitch points beyond the camera's horizon and amplified error from about 7 m to 30 m. It was rewritten to probe visible pixels, and it re-anchors when fits keep disagreeing.
- The off-the-shelf pitch keypoint model generalises poorly to SoccerNet stadiums. Off-screen landmarks get pinned to the image border, and centre-circle points 31/32 land at about 0.6 of the radius.

## Calibration retrain log (2026-12-09)
Test set: 10 held-out SoccerNet clips (SNGS-021..030), 295 frames, SoccerNet player boxes. This isolates calibration error.

| Model / method | Median error | p90 | Within 2 m | Calibrated |
|---|---|---|---|---|
| roboflow pitch model (original) | 8.39 m | 77.3 m | 7% | 88% |
| Fine-tuned on SoccerNet, pass 1 (frozen backbone) | 3.96 m | 14.3 m | 19% | 95% |
| Same, pass 2 | 4.18 m | 15.0 m | 15% | 91% |
| Pass 1, pixel-space RANSAC + confidence weighting | 4.65 m | 20.9 m | 16% | 95% |
| Pass 1, 1280 px input | 18.1 m | 118 m | 2% | 62% |
| **Unfrozen fine-tune, pass 7 (shipped as `football-pitch-soccernet.pt`)** | **2.09 m** | **9.1 m** | **48%** | 92% |
| Oracle: perfect keypoints, same landmarks | 0.10 m | — | — | — |

Findings:
- The homography method is not the bottleneck: perfect keypoints give 0.10 m, which equals SoccerNet's own label noise.
- All of the error is keypoint placement. Confident keypoints are off by about 100 px median on a 1920 px frame (about 34 px on the halfway line), with p90 of 250–380 px, which suggests landmark confusion.
- Confidence weighting and higher-resolution input don't help; the model was trained at 640 px.
- The frozen-backbone fine-tune plateaued after pass 1. It was restarted unfrozen from pass 1 (lr 0.002, cosine schedule, batch 4, swap watchdog).
- Unfrozen fine-tune from pass 1 (lr 0.002, cosine schedule, batch 4) raised validation pose mAP50 from 0.34 to 0.80. On the test clips the median error fell to 2.09 m, a 4x improvement on the original model and 9 cm off the 2 m target.
- Training memory crept up over about 8 hours on MPS. The swap watchdog stopped the run during pass 8 at 7.4 GB of swap. Best weights (pass 7) were already saved, so nothing was lost.
- The fine-tuned weights live in `models/` (gitignored). To share them: publish to a GitHub release or the Hugging Face Hub, and add a line to `scripts/download.sh`.

## End-to-end after retrain (full pipeline: detection, tracking, smoother)
| Held-out clip | Position median | p90 | Within 2 m | Team acc. | Det. precision / recall | Time for 30 s clip |
|---|---|---|---|---|---|---|
| SNGS-021 (before retrain) | 25.8 m | 50.1 m | 5% | 93% | 0.90 / 0.78 | 355 s |
| SNGS-021 (after) | **2.44 m** | 5.9 m | 42% | 97% | 0.90 / 0.78 | 164 s |
| SNGS-022 (after) | **2.48 m** | 21.7 m | 41% | 94% | 0.89 / 0.69 | 189 s |

Still open:
- Track fragmentation: about 130–140 tracker ids for about 25 people per clip. This is the Identity phase (appearance embeddings + jersey numbers).
- SNGS-022 p90 of 21.7 m means some stretches of bad calibration. Investigate during the eval week.

## Identity log, part 1: motion-only stitching (2026-12-09)
Scored with `eval/identity.py` against SoccerNet track ids. IDF1 is 1.0 when perfect. Players and goalkeepers only.

| Clip | Setting | Our ids (21 real players) | Ids per real player | IDF1 |
|---|---|---|---|---|
| SNGS-021 | ByteTrack alone | 172 | 5.6 | 0.448 |
| SNGS-021 | + relinking (tuned) | 103 | 4.0 | **0.548** |
| SNGS-022 | ByteTrack alone | 205 | 9.1 | 0.371 |
| SNGS-022 | + relinking (tuned) | 99 | 7.1 | 0.408 |
| SNGS-023 (not used for tuning) | ByteTrack alone | 173 | 11.1 | 0.476 |
| SNGS-023 (not used for tuning) | + relinking | 91 | 9.3 | 0.483 |

Findings:
- ByteTrack ids are 95–97% pure. The problem is fragmentation, not swaps: players get a new id after misses of 1–11 frames. The detector misses 21–30% of real-player frames, which also caps IDF1.
- Tried and rejected:
  - Tracking in pitch coordinates (IDF1 0.26). Homography jitter of about 1 m per frame is larger than a player's motion between frames.
  - Passing low-confidence boxes to ByteTrack. No change.
  - A loose pitch-space gap radius: 66 of 91 links were wrong on SNGS-022.
- What works: gap closing in image space with camera motion cancelled through the homographies (H_a then H_b^-1), gated at 2.5 box heights + 1.0 per second of gap, plus merging duplicate ids that overlap on the same player.
- Fixed: homographies were stored rounded to 6 decimals, which destroyed the perspective terms. They're now stored at full precision.
- Ceiling: motion alone can't separate players in crowds or over gaps beyond about 1.5 s. Next: appearance embeddings and jersey numbers.

## Identity log, part 2: appearance + jersey numbers (2026-12-09)
| Clip | IDF1 motion only | IDF1 + appearance + numbers | Jersey coverage | Jersey precision |
|---|---|---|---|---|
| SNGS-021 | 0.548 | **0.557** | 33% | 100% |
| SNGS-022 | 0.408 | **0.419** | 63% | 90% |
| SNGS-023 (not used for tuning) | 0.483 | **0.492** | 21% | 75% |

Coverage = share of real players (with a visible GT number) whose main identity got a number. Precision = share of those numbers that are right.

Findings:
- Off-the-shelf OSNet (MSMT17) separates opponents easily (cosine about 0.7 vs 0.92 same player), but not teammates in identical kits (0.89 vs 0.92). Same-player-vs-teammate AUC is 0.62–0.67, so as a tie-breaker in relinking it adds less than +0.01 IDF1.
- EasyOCR jersey reads: about 25% of crops taller than 120 px give a number, 75% of them correct, and almost nothing below 100 px. A confidence-weighted vote per identity gives 75–100% precision on the numbers we assign.
- Numbers merge identities of the same team that never share a frame, which also works across camera cuts.

Next levers, in order of expected impact:
1. Fine-tune OSNet on football crops (SoccerNet GSR training clips have true ids) so teammates separate.
2. Detector recall (21–30% of player frames missed) caps IDF1 and causes the fragments in the first place.
3. A stronger jersey recogniser (e.g. PARSeq trained on SoccerNet jersey numbers) for coverage.

## Identity log, part 3: football re-ID fine-tune + appearance merge (2026-12-09)
Dataset: `scripts/make_reid_dataset.py` builds crops of 947 identities (51.5k crops) from 45 SoccerNet clips. Val: 3 clips. Test: the same 10 held-out clips as before.
Training: `scripts/train_reid.py`. OSNet x0.25 initialised from MSMT17; every batch is 16 players x 4 crops from one match, so the hard negatives are teammates; cross-entropy + batch-hard triplet loss.

| Validation (crop level) | Teammate AUC | Rank-1 within match |
|---|---|---|
| Generic MSMT17 weights | 0.825 | 0.485 |
| Fine-tuned, pass 5 (best) | **0.989** | 0.909 |

| Held-out clip (fragment level) | Teammate AUC, generic | Teammate AUC, football | IDF1 before | IDF1 + appearance merge |
|---|---|---|---|---|
| SNGS-021 | 0.65 | **0.95** | 0.556 | **0.611** |
| SNGS-022 | 0.67 | **0.94** | 0.419 | **0.484** |
| SNGS-023 | 0.62 | **0.88** | 0.492 | **0.521** |

Findings:
- Fine-tuning fixed the teammate problem: same player cos about 0.9 vs teammate about 0.65 (before: 0.92 vs 0.89).
- A better tie-breaker alone didn't move IDF1: motion gating never offered the long-gap candidates. Appearance now merges on its own (same team, never on screen together, cos >= 0.85), which also covers camera cuts.
- Caveats:
  - The 0.85 merge threshold was picked on the same 3 clips it is reported on. Confirm it on other test clips.
  - Wrong merges can carry a jersey number onto the wrong player (SNGS-023 jersey precision 0.75 -> 0.60).
- Remaining cap: the detector misses 21–30% of player frames. With about 75% recall, IDF1 can't exceed roughly 0.83 however good identity is.
- Bug fixed: fingerprinting and jersey reads now always use the raw tracker fragments (`fragments.json`), not stitched ids.


## Identity: PRD target check (2026-12-10)
| PRD requirement | Target | Status | Evidence / gap |
|---|---|---|---|
| P0-4 Shot segmentation | every hard cut found; shots labelled wide/close | ✅ **met** (8/8 cuts, 0 false; see Open items round 1) | Cut detector and wide/close labelling exist, but every test clip so far (SoccerNet GSR, DFL samples) is one continuous shot. Not yet run on footage with a real cut. |
| P0-5 Identity across cuts | ≤ 1 id switch per 5 cuts | ❌ **measured, not met**: about 7.5 switches per cut, the same as with no cut (see Open items round 1) | Appearance and jersey-number merging are designed to bridge cuts (they need no motion continuity), but there is no clip with cuts to score them on. |
| P0-6 Names from lineup | ≥ 70% of identities correctly named | ❌ **best effort 36%** (from 29%; diagnosed: visibility + fragmentation, PARSeq rejected) | Jersey numbers found for 21–63% of players (precision 60–100%), so naming coverage is below target. OCR reads almost nothing under 100 px tall; wide broadcast shots rarely give larger crops. |
| (no PRD target) Stable ids | — | ⚠️ | IDF1 0.61 / 0.48 / 0.52 on SNGS-021/022/023. Main cap: the detector misses 21–30% of player frames, which limits IDF1 to about 0.83. |

Also open:
- The appearance-merge threshold (cos ≥ 0.85) was chosen on SNGS-021–023, the same clips it's reported on. It needs confirming on the other 7 held-out clips (SNGS-024–030).

Planned close-out (about half a day, data already on disk):
1. **Cut test for P0-4/P0-5.** Join two SoccerNet clips from the same match (same players, `game_id` in the labels) to create real cuts. Score ID switches per cut.
2. **Threshold confirmation.** Run identity on SNGS-024–030 with no re-tuning and report IDF1 and jersey accuracy.
3. **Jersey coverage (P0-6).** Either try a stronger number recogniser (e.g. PARSeq trained on SoccerNet jersey numbers), or record it as a known limitation in the accuracy report and the case study.

## Analytics log: all 10 held-out clips (2026-12-10)
Produced by `eval/all.py`. Players' pitch error is end-to-end (detection + calibration). Ball px error is measured in the image after mapping our ball back through our own homography, so a broken calibration shows up here too.

| clip | action | pos_med_m | idf1 | ids | jersey_cov | jersey_prec | ball_found | ball_px | poss_team_acc | poss_cov | shots | xg |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SNGS-021 | Kick-off | 2.42 | 0.61 | 68 | 0.44 | 1.00 | 0.54 | 13.96 | 0.79 | 0.47 | 0 | 0 |
| SNGS-022 | Foul | 2.47 | 0.48 | 56 | 0.62 | 0.90 | 0.81 | 58.77 | 0.72 | 0.78 | 0 | 0 |
| SNGS-023 | Offside | 3.05 | 0.52 | 73 | 0.26 | 0.60 | 0.98 | 1.93 | 0.88 | 0.93 | 0 | 0 |
| SNGS-024 | Clearance | 3.25 | 0.39 | 64 | 0.18 | 1.00 | 0.77 | 22.80 | 0.85 | 0.77 | 1 | 0.01 |
| SNGS-025 | Corner | 4.00 | 0.50 | 63 | 0.58 | 0.82 | 0.96 | 3.20 | 1.00 | 0.85 | 1 | 0.24 |
| SNGS-026 | Shots on target | 3.31 | 0.56 | 58 | 0.31 | 0.80 | 0.70 | 5.30 | 0.72 | 1.00 | 1 | 0.01 |
| SNGS-027 | Direct free-kick | 6.12 | 0.26 | 77 | 0.17 | 0.67 | 0.89 | 712.94 | 0.92 | 0.61 | 4 | 0.03 |
| SNGS-028 | Shots off target | 2.62 | 0.50 | 70 | 0.33 | 0.67 | 0.82 | 8.41 | 0.55 | 0.73 | 0 | 0 |
| SNGS-029 | Yellow card | 2.72 | 0.48 | 52 | 0.33 | 0.40 | 0.97 | 5.92 | 0.64 | 0.92 | 1 | 0.01 |
| SNGS-030 | Direct free-kick | 1.87 | 0.43 | 65 | 0.38 | 0.67 | 0.60 | 24.24 | 1.00 | 1.00 | 1 | 0.26 |
| **mean** | | 3.18 | 0.47 |  | 0.36 | 0.75 | 0.80 | 85.75 | 0.81 | 0.81 |  |  |

Findings:
- **Possession: usable.** We report possession on 81% of the frames where SoccerNet has a player on the ball, and the team is right 81% of the time. Hysteresis cut spurious turnovers (SNGS-021: 11 -> 7).
- **Ball: usually found, but uneven.** Found in 80% of frames. Pixel error is small on most clips (2–24 px). SNGS-022 sometimes follows the wrong object; SNGS-027's 713 px is a calibration failure, not ball detection.
- **Ball pitch error is mostly calibration error.** Our ball lands on the right pixels, but on SNGS-023 the homography is about 10 m off near the ball. Landmarks there are all on the far side of the frame. SoccerNet's own ball labels are self-consistent (0.1–0.2 m), so this is ours.
- **Shots: weak.**
  - The two labelled shot clips: SNGS-026 found a shot but with a near-zero xG (likely the wrong start point); SNGS-028 was missed.
  - Plausible shots on the corner (SNGS-025, xG 0.24) and a free kick (SNGS-030, xG 0.26).
  - False shots on SNGS-027 (4, bad calibration clip), SNGS-029 and SNGS-024 (1 each).
  - xG still uses the hand-set prior.
- **Attacking direction** now comes from the goal each keeper guards, falling back to the deeper team.
- **Identity on the 7 clips not used for tuning:** IDF1 mean 0.45 (0.26–0.56), against 0.54 on the tuning clips. Most of the gap is SNGS-027 (0.26), where calibration fails (6.1 m). Excluding it, 0.48. The merge threshold mostly holds.
- **Calibration outlier:** SNGS-027 (direct free kick, 6.1 m median) drags several metrics down. Check what the camera shows there.

Next:
1. Fit xG on StatsBomb open data (needs a download).
2. Fix the shot start point and add a ball-height or arc check for missed shots.
3. Look into SNGS-027's calibration.
4. Run the cut test (Identity P0-5).

## Calibration check + refinement (2026-12-11)
Problem: SNGS-027 (6.1 m median). In low, close shots near the goal the keypoint model returns 4+ confident but wrong landmarks, and nothing checked the fit against the picture.

What was added (`footylytics/calib/verify.py`):
- **Line check.** Project the painted-line template through the homography and measure the distance to white line pixels (top-hat mask + distance transform).
- **Guarded refinement.** Nudge the homography onto the lines. Keep the result only if the line fit improves by >= 10% and players move < 4 m. Always-refine gave a 2.26 m median, but 10% of frames got worse by > 1 m; the guarded version gives 2.44 m with 1% worse.
- **Quality grade per frame.** "good" when the line-fit cost is 8–11 px. Below that the template has collapsed (degenerate, 20+ m error); above it, it doesn't sit on the lines.
- **Product decision:** flag, don't drop. Low-confidence frames keep player dots for the minimap, but get no offside line, pressure or pass options. Dropping them would lose about a third of positions.

| All 10 held-out clips | Player positions | Median error | p90 | Within 2 m |
|---|---|---|---|---|
| Frames graded **good** | 23,211 (66%) | **2.25 m** | 6.5 m | 44% |
| Frames graded low | 11,716 (34%) | 4.31 m | 31.2 m | 18% |

Effects:
- On SNGS-027, good frames are 3.0 m vs 20.3 m on the frames it flags.
- Overall median player error went from 3.18 to 3.04 m.
- `footy recalibrate <clip> <run>` updates existing runs; new runs get the check in the pipeline.

## Shots: known limitation (2026-12-11)
- **The ball is placed on the pitch assuming it's on the grass.** An airborne ball projects as if far away. SoccerNet's own ball labels jump off the pitch (194 m, 260 m/s) during shots for the same reason. One broadcast camera can't recover ball height.
- **Changes:**
  - xG is measured from the shooter's position, not the ball.
  - Shots are only accepted in well-calibrated frames.
  - False shots fell (SNGS-029, 030 removed; 027 from 4 to 3).
  - The one true shot we had caught (SNGS-026) is lost, because its frames grade low.
- **Status:** shot detection stays the weakest part.
- **Product answer:** the PRD's analyst correction (P1-4) lets a coach tag a missed shot in the viewer. Model-based event detection stays P2.

## xG fitted (2026-12-11)
`scripts/train_xg.py`: logistic(distance, angle) on 3,241 non-penalty shots from 120 StatsBomb open-data men's matches, split by match. Saved to `models/xg.json` (committed, a few bytes).

| 660 test shots, unseen matches | Log loss | Brier | AUC |
|---|---|---|---|
| Hand-set placeholder | 0.261 | 0.0746 | 0.764 |
| **Fitted** | **0.253** | **0.0705** | 0.764 |
| StatsBomb xG (many more features) | 0.230 | 0.0633 | 0.799 |

See ADR 0005. Credits are in the README.

## Analytics: visual check of the overlays (PRD P0-7..P0-9) (2026-12-11)
Drew the offside line, carrier, pressure and pass options onto real test frames (SNGS-021, 025, 028, 030). Found and fixed two bugs the metrics hadn't shown:
1. **A pass option pointed at the referee.** The detector labels the referee "player" 94% of the time on SNGS-021, so the team colour clustering put him on a team.
   - **Fix:** referees are found by football fingerprint. Their look matches neither team: median similarity 0.57 vs 0.84 for players.
   - The 0.65 cut-off catches 91% of referees and flags 0.7% of players.
   - Goalkeepers are exempt, since their kit differs too.
   - Roles are now voted per identity rather than taken per detection.
2. **Attacking direction flipped on SNGS-028.** A home defender labelled "goalkeeper" in 6 frames was trusted over the real away keeper (22 frames, on the goal line). The fix uses the keeper with the most keeper detections.

After the fixes:
- Options go to teammates only, with sensible probabilities (89% / 85% open, 18% for a pass through a defender).
- The line sits on the correct side.
- Possession team accuracy over 10 clips rose from 0.80 to 0.83.

Caveat: this was a spot check of 4 frames, not the PRD's 20. Repeat it in the viewer during the eval week.

## Open items, round 1 (2026-12-11)

### P0-4 Cut detection: ✅ met on available data
- **Built the test.** `eval/cut_test.py` joins clips of the same match and half into runs with real cuts (8 joins).
- **Original detector:** colour histogram only. Found **0/8** same-camera cuts, because colours barely change.
- **Fix: a structural cue.** Mean grey-level change on a 64x36 thumbnail.
  - Normal play peaks at 8.6 over 7,500 frames, fast pans included.
  - Cuts measure 14–31.
  - A cut needs change > 12 and > 4x the recent typical change.
- **Result: 8/8 cuts found, 0 false cuts** over 7,500 frames of continuous play plus 400 frames around the joins.

### P0-5 Identity across cuts: ❌ target not met, and the cut is not the cause
| Scenario | Players on both sides | Kept same ID | Switches per cut | Wrong carry-overs |
|---|---|---|---|---|
| No cut (control: same 15 s mark, untouched runs) | 144 | 38% | 8.9 | 31 |
| Close-up gap 2 s (fragments split, fingerprints recomputed) | 144 | 46% | 7.8 | 16 |
| Close-up gap 5 s | 131 | 44% | 7.4 | 13 |
| Join, minutes apart (stress test, positions not continuous) | 98 | 38% | 7.6 | 22 |

- **Identity across a cut is no worse than across the same stretch without one.** The cut handling (appearance + numbers) works. The limit is general identity stability in crowded play:
  - long runs of missed detections (36–56 frames on a corner);
  - wrong merges between players close together.
- **The appearance-merge threshold isn't the lever.** Sweeping 0.85 -> 0.65 moved "kept" from only 38% to 42%, while wrong merges rose from 31 to 49.
- **Reaching ≤ 0.2 switches per cut needs a stronger detector/tracker.** That's research-level work, beyond scope.
- **Product answer:** analyst correction (P1-4), where a coach fixes an ID in the viewer. Recommend promoting it to P0 for the viewer.

### Attacking direction: corrected
- **Measured against SoccerNet.** Keeper-based direction (introduced earlier) was wrong on **4/10** clips. Keepers get mislabelled or assigned to the wrong team in crowded set pieces.
- **New rule:** the team whose outfield players sit further left on average defends the left goal. **Right on 9/10.**
- **When the two teams' average depths are within 2 m** (both packed in one box, e.g. a corner), the direction is marked **not sure**. Then no offside line, defensive shape, value gained or shots are produced; pressure, completion chance and space share stay.
- Of the 10 clips, 2 are "not sure". SNGS-025 (corner) would have been wrong; SNGS-030 right.

### P0-7 Offside line: ✅ met, with documented outliers (`eval/offside.py`)
The true line is rebuilt from SoccerNet positions (second-last defender incl. keeper, or the ball if further forward, never in own half).

| Over 502 frames with a drawn line | |
|---|---|
| Median line error | **1.06 m** |
| Within 1 m / 2 m | 48% / 68% |
| Offside-position agreement (2,277 attacker checks) | **93%** |
| Lines drawn on the wrong end | **0** (the direction gate) |

- **20-frame visual check:** 11/20 within 2 m. The rest are mostly close.
- **Outliers (~9% > 10 m)** are not caused by possession errors or ball labels (checked). They come from positions: a missed second-last defender, or weak calibration (SNGS-027).

### Law 11 (IFAB) compliance
- **Offside position:** opponent's half (halfway is onside), ahead of the ball, ahead of the second-last opponent; level is onside. All three were already implemented and are now unit-tested.
- **Judged at the moment of the pass, offence only if involved.** Pass events now carry `offside`:
  - True if the receiver was in an offside position when the pass was played (receiving it is involvement);
  - False if onside;
  - None if there was no trusted line within 0.25 s.
- **Standing beyond the line is never labelled an offence.**
- **Result on 46 passes:** 1 offside, 21 onside, 24 unknown (no trusted positions at that moment).
- **SNGS-023 (labelled "Offside", at 24.3 s):** we register a turnover at 24.7 s, not an offside pass. Possession and team reading at that instant need work.

### P0-6 Jersey naming: ❌ not met (about 30% correctly named vs 70% target)
- **Vote thresholds only trade coverage for precision.** Correctly named stays 30–32% at every setting.
- **The ceiling is not the footage.** 91% of real players appear ≥ 120 px tall at some point (83% for ≥ 10% of their frames).
- **The bottleneck is the reader.** EasyOCR reads only about 1 in 4 large crops, and we read at most every 0.5 s per fragment.
- **Next lever:** a stronger scene-text recogniser (e.g. PARSeq), plus more reads on large crops. Needs a download, so pending approval.

## Diagnosis: why jersey naming is low (P0-6), 2026-12-11
Method: diagnosing-bugs. First a feedback loop, then falsifiable hypotheses, one probe each.

**Feedback loop:** `eval/jersey_funnel.py`. It follows every labelled real player through the jersey pipeline using saved artifacts only. It takes about 3 s, is deterministic, and exits non-zero while correctly-named < 70%. It's the regression check for any fix.

| Stage (157 real players, 10 clips) | Players | Share |
|---|---|---|
| Detected | 157 | 100% |
| Crop ≥ 100 px | 153 | 97% |
| OCR attempted (scheduler replayed) | 153 | 97% |
| **OCR returned any number** | **82** | **52%** (leak A: 71 players) |
| Read correctly at least once | 67 | 43% |
| Main identity numbered | 60 | 38% |
| **Correctly named** | **45** | **29%** (leak B: 22 more) |

Hypotheses and verdicts:

| # | Hypothesis | Test | Verdict |
|---|---|---|---|
| 1 | Attempts land on the player's smallest crops | Failed players: largest attempted 140 px vs largest available 148 px | ❌ mostly false. But failed players are smaller overall (116 vs 129 px median) and get half the attempts (13 vs 28). |
| 2 | Number not visible when we look (facing the camera or side-on) | Contact sheet of the 24 failed players at their best crop | ✅ the largest cause (~15/24) |
| 3 | The OCR window cuts the number | Same sheet: the window covers visible numbers | ❌ false |
| 4 | EasyOCR can't read clearly visible numbers | ~7/24 failed best crops show legible back numbers (11, 14, 17) | ✅ significant. Only 8% of all attempts give a correct read. |
| 4b | EasyOCR's text *detector* is the blocker | Recognition-only on 300 real attempts | ❌ false. It reads 3x more but only 7% correct (vs 86%). The recogniser itself can't read jersey digits at this size. |
| 5 | Correct reads land on a non-main identity | Leak B breakdown (23 players): 13 only on other identities, 6 outvoted by wrong reads, 4 too little vote | ✅ identity fragmentation is the main part of leak B |
| 5b | Fix 5 by merging look-alike, non-overlapping identities into a numbered one | A/B with the funnel at thresholds 0.85/0.80/0.75 | ❌ 45 -> 46 named, no real effect. Reverted. |

Conclusions:
- **Three independent causes:**
  1. Numbers aren't visible in most attempted frames (largest).
  2. EasyOCR misses visible numbers.
  3. Identity fragmentation strands correct reads.
- **A stronger recogniser (PARSeq) addresses only cause 2.** Estimate: about 29% -> about 40% correctly named, not 70%.
- **Cause 1 needs more, better-timed reads:** read more often on large crops, and prefer moments when the player's back is turned.
- **Cause 3 is the general identity limit** (see P0-5).
- **No regression test was added.** The funnel is the check, and no fix landed. Cleanup: probe scripts lived in the scratch folder; no debug code is left in the repo.

### Jersey fixes tested against the funnel (2026-12-12)
| Variant (10 clips, 157 labelled players) | OCR reads | Players read | Read correctly | **Correctly named** | IDF1 |
|---|---|---|---|---|---|
| Baseline: EasyOCR, every 0.5 s, max 30 per fragment | 405 | 82 | 67 | 45 (29%) | 0.482 |
| **Adopted: EasyOCR, every 0.16 s, max 120** | 1,251 | 103 | 82 | **56 (36%)** | 0.482 |

- **PARSeq (official `baudm/parseq`) was tested and rejected.** On the same 300 real attempts:
  - whole shirt window: 1% correct per attempt;
  - tight centre crop: 2%;
  - EasyOCR's detector followed by PARSeq: 5%;
  - EasyOCR alone: 8%.
- **Key finding:** EasyOCR's detector finds any text in only **31/300** attempts. Once found, both readers read it almost perfectly (PARSeq 14/14, EasyOCR 86%). So recognition isn't the limit; visibility is (cause 1). PARSeq code and its extra packages were removed. Its weights (98 MB) remain in `models/torchhub/`, gitignored, and can be deleted.
- **Denser reads catch the moments a player's back is turned.** That's +11 players named, number precision 75% -> 80%, no change to IDF1 or any other metric. The cost is about 2.5x OCR attempts, roughly +1 min per 30 s clip, still within the 15 min per minute budget.
- `read_run` now takes a schedule (`every_s`, `max_reads`, `min_h`) and an output name, so future schedules can be compared with the funnel without re-detection.

**P0-6 status: best effort 36% correctly named (target 70%).** What's left is set by:
- **Number visibility:** most frames show a player's front or side.
- **Identity fragmentation:** correct reads stranded on non-main identities (13 players).

The product answer is the viewer's correction tool: a coach picks a player's name once, and it applies to the whole identity (PRD P1-4, recommended for P0).


## Viewer (2026-12-12)
- **Built** with the `impeccable` design skill (read from its repository, not installed: its hooks would run on every edit in every session). Direction brief: `docs/design/viewer-brief.md`. Operate mode, layout pinned by the user's reference screenshot, signature move = telestrator ink (offside line in camera perspective, gold pass spokes).
- **Video mode:**
  - team ellipses under the feet;
  - a gold ring on the carrier, an orange ring and distance on the presser;
  - dashed gold pass options with completion chips;
  - name chips with number badges;
  - the offside line projected through each frame's homography;
  - the ball marker.
  Boxes are interpolated between processed frames (12.5 fps -> smooth at 25 fps).
- **Data-only mode** (no publishable video): a top-down pitch with the same layers, kept clear of the cards.
- **Cards:**
  - Voronoi space minimap with live space share;
  - live stats: pressure, goal-side, back line, block size, metres gained, carrier speed, passes and offside, xG;
  - on-the-ball card with pass-option bars;
  - an event timeline (labels give way when crowded) with seek, play/pause, speed, layer toggles, and keyboard (space, arrows, Esc).
- **Correction tool (P0):** rename/renumber/team, merge identities, mark referee. Applied across frames, analytics and events. Saved in the browser, exportable; `footy correct` applies it to the run, and `resolve_run` re-applies `corrections.json` on every re-run. Tested end to end: renamed in the viewer -> exported -> `footy correct` -> republished -> the name shows from the run itself with browser storage cleared.
- **Checked by eye in the built-in browser:**
  - pass chips, carrier and presser rings line up with the players at 1440x900;
  - data-only pitch fits;
  - console clean (only errors from a fixed intermediate build).
- **Fixes found by looking:**
  - frame overflowed on tall stages;
  - timeline labels collided;
  - space share missing without possession;
  - player-panel top speed read 36–38 km/h because calibration wobble was counted as movement. Now measured on a 0.5 s path with tracking jumps (> 11 m/s) dropped and the 90th percentile shown: 22 km/h, 41 m in 13 s, which is plausible.
- **Not done yet:** the impeccable finish review (its reviewer agent and detector need the plugin), and a mobile layout (desktop analyst tool for now).

### Viewer redesign: "Floodlit chalk" (2026-12-10)
- **Why:** the floating cards on the right covered a third of the footage, so you often couldn't see who had the ball.
- **What changed:**
  - The video now runs full width. The only thing on the footage is a small tactical map in the top-left, which folds away while its space-share figures stay visible.
  - The on-the-ball segment and all eight statistics form one strip under the video, between the event timeline and the controls.
  - The player panel is a side drawer that narrows the video instead of covering it.
- **Look**, chosen by Danny from three sketches through the `impeccable` skill (now installed):
  - night turf, with chalk-white lines and text, and amber kept for the ball, the carrier and the offside line;
  - one typeface, Saira, condensed for labels;
  - when the ball changes hands, the offside line and pass options draw themselves on.
- **Records:** `PRODUCT.md` holds the product facts; the direction contract is in `.impeccable/surfaces/`.
- **Checked:**
  - with video, the drawer open, and data-only mode at 1440, 1024 and 390 px;
  - impeccable's defect detector reports no findings;
  - the first-viewport checks pass;
  - the impeccable finish review ended in **ship** after two correction rounds. The fixes: the map now avoids the ball, the clip opens on a real carrier, the timeline sits on the scrub bar, pass rows read as one line, and the data-only marks are larger.

## Danny's review of the viewer (2026-12-11, screen recording)
Ranked by Danny's priority. Model and vision fixes are in scope again from here.

1. **Passes (top priority).**
   - Weigh every on-screen option at once, not only the top 3.
   - The easiest pass was missing (021 @ ~0:26, the closest teammate he was facing).
   - Options pointed at teammates who weren't on screen (028 @ ~0:11).
   - Percentages everywhere make it cluttered.
2. **Offside line.** Often wrong (021 @ 0:11: drawn at halfway while the last defender was further back). Only draw it when the last defender is certainly in view; with players off camera, don't guess.
3. **Clips.** Use wider footage with all or most players in shot, so offside, passes and space control have the whole picture. Candidates on disk: `data/samples/08fd33_0.mp4`, `2e57b9_0.mp4` (Bundesliga wide camera, like the football_analysis tutorial).
4. **Space control.** Hard to trust with half the players off camera. Hold off for now.
5. **Speed.** Fine-tune per-player speed, as in football_analysis (km/h under each player, over short windows). The current carrier speed spikes, e.g. 32 km/h on 026 @ 0:05.8.
6. **Shots.** Missed a clear shot on target (028 @ ~0:18). Lower priority than passes.
7. **Overall.** Less clunky: fewer numbers on screen, simpler and more accurate analytics.

**Other things seen in the recording:**
- On 028 the carrier's team is wrong (a blue player labelled Away).
- The ball marker and the carrier ring sometimes disagree.
- The same identity appears twice in the options.
- Some players have no ellipse.
- Timeline labels overlap in narrow windows.

**From football_analysis, worth borrowing:** a team decided once per track and locked; ball gaps interpolated across the whole clip; "keep the last team" possession smoothing; speed over 5-frame windows. Not its fixed 4-point pitch mapping. The repo has no licence: ideas only, no code.

### Calibration on the wide Bundesliga camera (2026-12-11)
The calibrations were fine; two bugs made them look bad.

1. **Sign bug.** A homography is defined only up to scale, sign included. For some camera angles the pitch-to-image inverse came out with a negative scale, so every pitch point looked "behind the camera". In the viewer that hid the offside line and the ball marker, and it broke the line check. Affected frames: 325/375 on 2e57b9, 91 on 08fd33 and 192 on SNGS-024. Fixed in `verify.to_image` and the viewer's `pitchToImage` by normalising by the [2,2] term.
2. **Cost floor.** The "good" range was 8–11 px of line-fit cost, and the 8 px floor was there to catch collapsed templates. Wide, high cameras fit the lines more tightly (about 6 px) and were rejected. It is replaced by a direct collapse test: the projected template must span at least 30% of the image, with cost under 11 px.
   - Measured on SoccerNet ground truth (3,614 frames), the new rule matches or beats the old one: median error 1.87 m (was 1.92), and 9.6% of frames off by more than 5 m (was 11.1%). Only 2 of 78 collapses get through.

**Result:** Bundesliga frames graded good went from 278 to 375 (08fd33) and from 52 to 375 (2e57b9). Pass options now appear in 231 of 242 carrier moments on 2e57b9.

`footy recalibrate <clip> <run> --grade-only` re-grades a run from its stored fits without reading the video.

### Second recording (2026-12-11, 5:44 pm)
1. **The video jumped in size.** The stats strip changed height with its contents ("Nobody has clear control" versus three pass rows, and one- versus two-line labels), and the video resized to fit what was left. **Fixed:**
   - the strip rows now have fixed heights and the labels always take two lines;
   - measured: the video stays one size through whole clips at 1440×900 and 1024×768, and no cell content gets cut off.
2. **Wrong offside line on 2e57b9 @ 0:04.** The deepest defender (white, boxed in the recording) is labelled home, so the line went to the next white defender about 2.5 m upfield.
   - **Root cause:** "track 1" switches person partway through. Its shirt brightness is about 190 (white) at 0:00 and about 110 (dark) from 0:09. Its team was decided by majority over the whole track.
   - **Fix (to do):** split a track wherever its shirt colour flips, before teams are decided. The football_analysis "lock team per track" idea alone would lock this error in.

### Teams, ball carrier and offside on the wide clips (2026-12-13)
1. **Shirt colour.** The fixed "green = grass" rule also removed neon-green kits, so 08fd33's colour groups were lopsided (3,800 against 1,200 samples). The background colour now comes from each crop's own edges.
   - SoccerNet team accuracy is unchanged: 98.0% per crop, 100% per track, old and new.
   - On 08fd33 the groups are now even (1,910 / 1,873).
   - The "decide by corners" idea comes from football_analysis, written as our own code.
2. **Tracks split at tracker swaps.** When a track's shirt colour changes team for at least 1 s, it is split there and fingerprints and jersey reads follow the split.
   - 2e57b9: 3 splits, all real swaps checked by eye, including the 0:04 offside case. 08fd33: 0 splits.
   - Locking a team per track (football_analysis) would have locked these errors in.
3. **Ring only at the ball.** The team keeps possession while a pass travels, but the player ring shows only within 2.5 m of the ball. Ball gaps up to 1.5 s are filled within a shot.
   - Ring more than 3 m from the ball: 59 → 0 (2e57b9) and 94 → 0 (08fd33).
   - The viewer shows "Ball travelling · <team> in possession".
4. **Offside line, keeper-aware and only when sure.**
   - With the keeper in view: the second-last defender.
   - With the keeper off camera: the deepest outfield defender (keeper assumed behind), but only if the camera shows 5 m of pitch beyond him.
   - Otherwise no line.
   - 2e57b9 @ 0:04 now runs through the deepest defender.
   - **SoccerNet eval:** SoccerNet labels only on-screen players, so its truth repeats the off-camera-keeper mistake. `eval/offside.py` now also reports frames with the defending keeper visible, where the truth is reliable. There, within 2 m went 32% → 43% and the median 2.98 → 2.80 m.
   - **Against all SoccerNet frames:** median 0.79 → 1.30 m, but those frames reward the old, wrong rule.
   - 8% fewer lines drawn; flag agreement 94% → 95%.

### Pass options: baseline measurement (2026-12-13)
`eval/passes.py`: for each detected pass, was the actual receiver the top option shown just before the pass, or among the 3 shown?
- 51 judged passes across both Bundesliga runs and SNGS-021..030.
- Results:

| | Hit rate |
|---|---|
| Top option right | 8% |
| Receiver among the 3 shown | 24% |
| Nearest teammate (baseline) | 8% |
| One random teammate | 9% |
| Three random teammates | 27% |

- **Conclusion:** today's options are no better than chance at predicting the pass. They rank by "expected value gained", not by "where is this player likely to pass".
- The receiver was on screen at the judged moment only 67% of the time (SoccerNet's tight camera).
- **Caveats:** the passes are the pipeline's own detections, not hand-labelled; 51 is a small sample.

### Directional pass model: measured (2026-12-13)
Same 51 detected passes. The Bundesliga subset (16 passes, everyone in view) is the fairer test. Factors were added one at a time, with values set by reasoning, not fitted.

| Variant | All: top-1 | All: among 3 | Bundesliga: top-1 | Bundesliga: among 3 |
|---|---|---|---|---|
| Old (expected value gained) | 8% | 24% | 6% | 38% |
| Completion chance only | 16% | 25% | 38% | 56% |
| **+ carrier's direction** | **20%** | 35% | **50%** | 69% |
| + pass length | 8% | 35% | 12% | 75% |
| + receiver running | 16% | 31% | 38% | 69% |
| + forward progress | 12% | 31% | 25% | 62% |
| All factors | 14% | 41% | 31% | 75% |
| Baselines (all) | nearest 8%, random 9% | random 3: 27% | nearest 12%, random 13% | random 3: 39% |
| Baselines (Bundesliga) | | | nearest 12%, random 13% | random 3: 39% |

- **Direction is the one factor with a clear signal.** Completion plus direction gets the receiver first in 8 of 16 Bundesliga passes, against about 2 for random.
- **Small sample.** One pass is 6 points on the Bundesliga subset, so the differences between the other variants are noise.
- **Not proof of a useful on-screen prediction.** The test sample is too small to show that.
- **Decision (Danny):** pass percentages and pass lines come off the screen; passes are hard to predict, and about half right isn't good enough to label every pass.
  - The model stays in the analytics (completion + direction; length, runs and forward switched off) for later use.
  - The viewer shows actual passes instead: per-team pass counts, and the carrier's passes made, received and balls lost.
  - The player panel adds pass completion (est.) = passes / (passes + balls lost).
  - The "Passes" layer toggle became "Pressure".

### Viewer layout and team naming (2026-12-13)
- **New layout (Danny's reference, with the live pitch and player section swapped):**
  - left: the video, its controls and timeline, then the live pitch;
  - right: Overview / Players / Events tabs, then the selected player.
- **Live pitch:** top-down, with both teams, keepers (squares), referee (diamond), ball, offside line, team-shape outlines, 2 s movement trails and player tags, plus on-the-ball and each team's width × depth. It replaces the space-control map.
- **Correction tool:** taken off the screen at Danny's request. `footy correct` and saved corrections still work.
- **Teams named by kit, not home/away:** the footage can't tell you which side is home.
  - `footy kits <clip> <run>` (also run in `footy process`) measures each team's typical shirt colour and names it: White, Green, Navy, Blue and so on.
  - The viewer says "White kit" / "Green kit", with a swatch of the measured colour.
  - Markers are red and blue; a red- or blue-ish kit gets the matching marker.
  - Player tags use the kit initial (W7, G3).

### Viewer rebuild: overview, players, events, player panel (2026-12-13)
- **Timeline:** shows possession only. Coloured spells per kit, click to jump; pass, turnover and shot marks removed (Danny).
- **Overview tab:**
  - "Up to now" or "Whole clip", a possession bar, and kit-against-kit rows: distance, metres per minute, high-intensity distance, sprints, passes, offside passes, turnovers, shots, xG, width, depth, players on screen;
  - "This moment": pressure, defenders goal-side, back line.
  - Cross-checked against an independent Python recomputation on 08fd33 @ 0:20; all values matched.
- **Players tab:** a sortable table of everyone tracked; a row opens the player.
- **Events tab:** passes, lost balls and shots, filterable, click to jump.
- **Player panel:**
  - now, distance, per minute, high-intensity, sprints, top speed, touches, passes;
  - speed over time as one continuous line, with the 19.8 and 25.2 km/h guides;
  - a heat map.
  - It follows the player on the ball unless one is selected. W13 @ 0:20 matched the Python recomputation (50 m, 11.0 km/h, 2 touches).
- **Speed rules (`viewer/src/lib/speed.js`, shared by the Overview and player panel):**
  - speed is measured over 1 s steps; top speed and sprints need the speed held for 2 steps.
  - Half-second steps with the single highest reading put a typical player's top speed at 32 km/h (tracking noise). The new rules give about 18 km/h, with the fastest at 25 km/h. There's no ground truth for speed, so these are labelled estimates.
- **From football_analysis (ideas only, no code):** the selected player's speed and distance under his feet on the video. Its 0.2 s speed windows were not used, because they inflate speed with our calibration.
- **Narrow screens:** below 1000 px the two columns stack and the page scrolls.
- **Clean-up:** the old stats strip, the space-control map, the correction form and 73 orphaned CSS rules were removed. The impeccable detector reports no findings.

### Referee markers on the live pitch (2026-12-13, Danny's recording)
- **Problem:** the linesmen jumped off the touchline and flickered.
  - The far linesman is tiny on a wide camera; his foot point projected anywhere from 6 m inside to 11 m outside the touchline, with jumps up to 13 m.
  - The near linesman is below the picture for most of 08fd33.
  - One detection projected 600 m off the pitch.
- **Fix (viewer):**
  - median position over ±0.6 s per referee;
  - detections more than 8 m off the pitch dropped;
  - referees within 4 m of a touchline drawn on it (linesmen patrol it).
- **Before → after:**

| Clip | 95th-percentile jump | Appear/vanish events | Drawn beyond the touchline |
|---|---|---|---|
| 08fd33 | 5.3 → 0.7 m | 44 → 2 | 125 → 0 |
| 2e57b9 | 3.3 → 0.6 m | 51 → 14 | 48 → 0 |
| SNGS-021 | 3.7 → 0.9 m | 66 → 24 | 58 → 0 |

- A linesman out of camera is not invented: he shows only while in view.

### Right column tidy-up and player export (2026-12-13, Danny)
- **Player breakdown:** lives only in the Players tab. Clicking a player on the video, the live pitch or the table opens it there; clicking the same player again (or Esc, or "← All players") closes it. The Overview and Events tabs no longer repeat it.
- **Players tab:** filter by kit (All / White kit / Green kit, with counts).
- **Overview bars:** each row is now one bar split by each kit's share of the pair, with a tick at an even split. Before, two bars were each scaled to the larger value, so 0.84 against 0.88 km looked meaningless.
- **Export CSV:** in the player panel. One row per tracked moment (time, x, y, speed, cumulative distance, on the ball), then a totals block. It replaces the "lost the ball / received offside" lines.
- **Sprint check (Danny: G3 08fd33 @ 0:25):** the data shows G3 at about 19–20 km/h over 0:24–0:26, which is high-intensity, not sprint speed. He reached 25.3 km/h for a single second at 0:27.
  - The viewer counts a sprint only when over 25.2 km/h is held for two consecutive seconds, because single-second readings on this footage are noisy (a typical player shows 27 km/h).

- **Stats trimmed (Danny):** removed high-intensity distance, the per-minute figures and offside passes from the Overview and player panel. Sprints stay.
- **Ball share (new):** of the time his team had the ball at someone's feet, the percentage it was him. It is in the player panel (with seconds on the ball), the Players table (sortable "Ball %") and the CSV. Cross-checked: W13 @ 0:20 had 2.5 s of White's 9.4 s on the ball (26%), matching the viewer.
- **Heat map:** Gaussian density (sigma 3 m), drawn smooth with a blur, warming from the team colour to white where the player spent most time. Square cells are gone.

### Offside line: only when certain (2026-12-14, Danny)
- **Removed:** "Defenders goal-side" and "Back line from goal" are no longer shown. "This moment" keeps pressure on the ball.
- **When the line is drawn:** only when the second-last defender is certain. Either exactly ten outfield defenders are on screen (more means a duplicated track), or at least a back four is on screen and the camera covers the whole pitch width from the deepest of them to 20 m towards goal (`offside.covers_behind`). Danny's suggestion: "if you see the last defenders on screen, create the line".
- **Steadiness:** the line is kept only where it holds for 0.5 s either side. Moments with nobody on the ball don't count against it.
- **Ball in flight:** while the ball travels (up to 1.5 s, same attack both sides), the line stays up, interpolated between its two certain ends. These bridged moments are marked and never used to judge a pass offside.
- **Result:**

| Clip | Line on/off switches | Moments with a line |
|---|---|---|
| 08fd33 | 32 → 9 | 285 → 253 |
| 2e57b9 | 22 → 10 | 231 → 203 |

- **What remains:** mostly the line moving to the other end at a turnover.
- **SoccerNet:** the tight camera almost never shows the back line fully, so those clips now show essentially no offside line (SNGS-023: 4 moments). By the "100% sure" rule this is intended. `eval/offside.py` therefore has almost nothing left to score on SoccerNet.
- **Goalkeepers labelled as goalkeepers (Danny, 08fd33: "W12 is the goalkeeper"):** ids the detector labels goalkeeper in at least a quarter of their frames are tagged "GK W" / "GK G" (kit initial) on the live pitch, the Players table, the Events list, the player panel ("White kit goalkeeper") and the CSV, and are left out of the outfield numbering. Outfield tags renumber (08fd33's old W13 is now W12).
  - **Known gap:** when tracking splits a keeper into two fragments (08fd33's keeper has a 6-frame second fragment; 2e57b9 has two per side), the table shows two "GK W" rows. That's the identity problem, logged for the vision work.
- **Hover to identify (Danny):** pointing at a player on the video shows a label above his head (team-coloured square + tag, e.g. W3 / GK W / #15, or the name with the tag when known) and a chalk ring at his feet, live while the clip plays; clicking still opens the player. Referees show "Referee" on hover but can't be opened. Players table headings now show their units (Ball %, Dist m, Top km/h).
- **Events tab: live feed and filters (Danny):** "Up to now" (default) lists only what has happened so far, newest on top, with the latest event marked for 1.5 s; "Whole clip" lists everything in order. Filters: type (All / Pass / Lost ball / Shot, counts follow the other filters), team (Both / each kit) and a player dropdown grouped by kit (a player's events = passes he made or received, balls he lost, shots). Changing clip resets the filters.
- **Fake passes from a false ball (Danny, 08fd33 0:16: "W11 never touched the ball"):** the ball detector jumped 27 m to the advertising boards (beyond the touchline) for 0.5 s, and the pipeline's 0.5 s gap fill then drew a straight line back to the real ball that passed 0.6 m from W11, so possession went W10 -> W11 -> W10. Fixes:
  - The pipeline now records `ball_seen` per frame; `footy reball <clip> <run>` replays the ball detector to add it to older runs (both Bundesliga runs: replayed balls match the stored ones to 7 mm).
  - `clean_ball`: possession and events use only a ball that was seen, is within 3 m of the pitch, and is a possible move from the last trusted position (40 m/s plus 1.5 m noise); an impossible jump is believed only if the ball then stays there 0.6 s. Filled-in positions are for drawing only, and the viewer now draws the cleaned ball.
  - First version dropped every short stretch between two impossible jumps; that threw away a real but flickering ball on 08fd33 (0:20-0:22) and removed two real passes. Replaced by the last-trusted-position rule.
  - Result: 3-4% of seen ball positions rejected. 08fd33: the two fake passes gone, all 10 other events unchanged (one pass time 0.16 s earlier). 2e57b9: all 8 events unchanged (one 0.16 s earlier).
  - Next: score passes against ground truth (Metrica sample tracking + passes; DFL training labels), and count a touch only where the ball changes speed or direction near a player (Vidal-Codina et al.), not on proximity alone.
- **Pass accuracy against hand-logged events (Metrica Sports sample data, 2 full matches, 1,763 logged passes):** `eval/passes_metrica.py` runs the unchanged possession -> events logic (`detect_events`, shared with `analyze`) on Metrica's tracking at 12.5 fps and matches passes by passer + receiver within 1 s. Clean positions, so this scores the logic, not the vision. Data in `data/metrica/` (gitignored); credit Metrica Sports if shown publicly.
  - Baseline: passes recall 81% / 82%, precision 74% / 77% (games 1 / 2). Lost balls: recall 58% / 47%, precision 34% / 27%.
  - Our pass time is a steady 0.68 s after the kick (10-90%: 0.56-0.84 s): the 0.5 s possession hold stamps the pass at the end of the hold, not at the last touch. Also means offside is judged ~0.7 s late. To fix.
  - **Fixed:** passes (and lost balls) are now stamped at the passer's last touch (`_possession` also returns who is touching the ball each frame). Timing error 0.68 s -> 0.16 s median (10-90%: 0.08-0.28 s); passes matched within a strict 0.5 s: 22 -> 665 of 799 (game 1). Same passes detected; with times right, recall 84% / 86%, precision 78% / 81%; lost balls recall 69% / 55%, precision 40% / 31%. Bundesliga clips: same 10 + 8 events, each 0.48 s earlier (three 0.9-1.4 s earlier, where possession had been held through a loose ball); no offside calls changed.
  - Biggest error groups: ~100 passes per match with nothing logged (a loose ball running past players counts as a touch), ~70 logged passes per match called turnovers (the ball travelling past an opponent), ~25-40 wrong passer or receiver.
- **Touch detection: fly-by veto (2026-12-15, on by default: `POSSESSION = "veto"` in analytics/run.py):** a touch = the ball changes pace or direction at a player's feet (Vidal-Codina et al. 2022; DataBallPy, MIT, same idea; the football_analysis repo uses plain 70 px proximity, no kinematics). Code: `footylytics/analytics/touches.py`; harness `eval/touch_grid.py`; tests `tests/test_touches.py`.
  - Evidence (Metrica game 1, 1,675 times the ball came within 1.5 m of a player): logged touches turn the ball a median 89 deg and change its speed 4.7 m/s; unlogged fly-bys 0 deg and 0.1 m/s.
  - **Strict touch rule tried first** (possession only when the ball turns > 45 deg or changes speed > 6 m/s within 1 m, or stays 0.6 s): great on Metrica (pass precision 81% -> 90% on unseen game 2), but on our footage it dropped real touches: 28% of real passers / receivers never come within 1 m (camera offsets up to 1.8 m on 2e57b9), missed ball frames read as "no touch", and our ball flickers between candidates (08fd33 0:20, frames checked: G3's real one-two was lost). Kept as `POSSESSION = "touch"`, not used.
  - **Chosen: veto only clear fly-bys.** Keep the 2 m proximity rule, but a player can't take the ball if, from 0.3 s before it reached him to 0.3 s after, it was seen at least 8 times (3+ either side) and every position lies on one straight line at a steady speed (RMS <= 0.5 m) faster than 3 m/s. A touch bends or re-paces the ball, so it can't fit; a flickering or half-seen ball can't either, so nothing is vetoed without evidence.
  - Line tolerance chosen with noise: 0.3 m is below our ball jitter (no effect when noisy), 0.8 m vetoed a real touch on 2e57b9 (N6 at 0:10.2, frames checked).
  - **Results, passes (recall / precision):** game 1 84.5% / 77.7% -> 92.1% / 86.2%; game 2 (unseen) 85.9% / 80.9% -> 91.6% / 88.0%; game 2 with our ball (0.3 m) and player (0.5 m) noise 85.0% / 79.1% -> 90.7% / 86.8%. Lost balls, game 2: 55% / 31% -> 60% / 47%. Fake "ball ran past a teammate" passes per match ~100 -> 27-37.
  - Bundesliga clips: events unchanged (no clean fly-by left after the false-ball fix).
  - Known limits: aerial balls (projected onto the grass, so positions are wrong while in the air; 2e57b9 0:04-0:06), ~50 real passes per match still called lost balls (ball passing an opponent), duels.
- **Three more wide Bundesliga clips (2026-12-15):** 0bfacc_0 (Stuttgart, Red vs White, floodlit), 573e61_0 (Köln, Maroon vs White, sun and shadow), 121364_0 (Union Berlin, Red vs Green), from roboflow/sports (`scripts/download.sh samples`; DFL Bundesliga Data Shootout footage, local use only). All five clips: calibration good on 99-100% of frames, a median 20-21 players in view (10th percentile 19-20), clean ball 85-91% of frames.
  - Player tracks per clip (fewer = fewer identity splits; ~22-23 is ideal): 0bfacc 23, 08fd33 25, 121364 26, 573e61 32, 2e57b9 33.
  - Event spot-checks against the video: 0bfacc all 10 passers have the ball at their feet and the ball heads to the named receiver; 121364 mostly right, but 8.4-11.3 s is a scramble of four lost balls, one with a red player tracked under a green tag (team / track swap).
  - Bug fixed: processing a new clip crashed at identity, because the manifest gained `kits` (added after processing on the older runs) and `RunManifest` didn't accept it. Regression test in tests/test_io.py.
  - Kit names: red shirts read 10-16 deg hue under stadium light, so the red/orange cut moved 15 -> 20 deg (0bfacc "Orange" -> Red, 573e61 "Orange" -> Maroon). Test with the measured colours.
