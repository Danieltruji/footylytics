# Roadmap

Status key: ✅ done · ⚠️ built, PRD targets not yet met · 🔨 in progress · ⏳ next · 💤 parking lot

| Phase | Days | Status | Items |
|---|---|---|---|
| Foundations | 0 | ✅ | PRD, ADRs, repo scaffold, analytics ported from prototype with tests, data downloads |
| Perception | 1–4 | ✅ | Detection + ByteTrack, kit-colour teams, keypoints → homography, smoother, minimap, overlay video. Pitch model fine-tuned on SoccerNet: calibration error 8.4 m → 2.1 m, end-to-end 2.4 m median (target 2 m, just over) |
| Identity | 5–6 | ⚠️ | Built: shot segmentation, motion stitching, football re-ID (teammate separation 0.62–0.67 → 0.88–0.95), appearance + number merge, jersey OCR, lineup names. IDF1 0.48–0.61. Not met: P0-5 (cuts untested), P0-6 (naming below 70%). See *Identity: PRD target check* |
| Analytics | 7–8 | ⏳ | Offside, pressure, pass options, space control, possession events, xG |
| Viewer and deploy | 9–12 | ⏳ | Viewer, eval report, `footy publish`, Vercel, demo video, case study, retro |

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
| P0-4 Shot segmentation | every hard cut found; shots labelled wide/close | ⚠️ built, **unverified** | Cut detector and wide/close labelling exist, but every test clip so far (SoccerNet GSR, DFL samples) is one continuous shot. Not yet run on footage with a real cut. |
| P0-5 Identity across cuts | ≤ 1 id switch per 5 cuts | ❌ **not measured** | Appearance and jersey-number merging are designed to bridge cuts (they need no motion continuity), but there is no clip with cuts to score them on. |
| P0-6 Names from lineup | ≥ 70% of identities correctly named | ❌ **not met** | Jersey numbers found for 21–63% of players (precision 60–100%), so naming coverage is below target. OCR reads almost nothing under 100 px tall; wide broadcast shots rarely give larger crops. |
| (no PRD target) Stable ids | — | ⚠️ | IDF1 0.61 / 0.48 / 0.52 on SNGS-021/022/023. Main cap: the detector misses 21–30% of player frames, which limits IDF1 to about 0.83. |

Also open:
- The appearance-merge threshold (cos ≥ 0.85) was chosen on SNGS-021–023, the same clips it's reported on. It needs confirming on the other 7 held-out clips (SNGS-024–030).

Planned close-out (about half a day, data already on disk):
1. **Cut test for P0-4/P0-5.** Join two SoccerNet clips from the same match (same players, `game_id` in the labels) to create real cuts. Score ID switches per cut.
2. **Threshold confirmation.** Run identity on SNGS-024–030 with no re-tuning and report IDF1 and jersey accuracy.
3. **Jersey coverage (P0-6).** Either try a stronger number recogniser (e.g. PARSeq trained on SoccerNet jersey numbers), or record it as a known limitation in the accuracy report and the case study.
