# Roadmap

Status key: ✅ done · 🔨 in progress · ⏳ next · 💤 parking lot

| Phase | Days | Status | Items |
|---|---|---|---|
| Foundations | 0 | ✅ | PRD, ADRs, repo scaffold, analytics ported from prototype with tests, data downloads |
| Perception | 1–4 | ✅ | ✅ detection + ByteTrack, kit-colour teams, keypoints → homography, smoother, minimap, overlay video. ⚠️ position error 4–7 m median on SoccerNet vs 2 m target (keypoint model trained on other stadiums) |
| Identity | 5–6 | ⏳ | Shot segmentation, OSNet galleries, cross-cut relinking, jersey OCR, lineup names |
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
