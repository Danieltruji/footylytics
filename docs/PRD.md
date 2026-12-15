# PRD: Footylytics v1

| | |
|---|---|
| **Owner** | Danny Trujillo |
| **Status** | v1 spec, written before the build; see *Changes during the build* below |
| **Last updated** | 2026-12-14 |
| **Target** | v1 in about 12 working days |

**Summary:** Footylytics turns a broadcast football clip into tactical data and plays it back in an interactive viewer. You get each player's position on the pitch and their real name (kept through camera cuts), the offside line, pressure on the ball, ranked pass options, shot quality, and team space control. Processing runs offline on a laptop. A static viewer is deployed publicly with pre-processed runs.

**Changes during the build** (outcomes per requirement: [evaluation.md](evaluation.md)):
- No public deploy (P0-12): the viewer runs locally ([Decision 6](decisions/0006-local-viewer.md)).
- The Voronoi minimap became a live top-down pitch with team shapes; space control is still computed.
- Pass options (P0-9) are computed and saved but not shown: not reliable enough to present.
- Off-ball runs (P1-2) and pressing lanes (P1-3) were not shipped.
- Analyst correction (P1-4) is a file applied with `footy correct`, not an in-viewer editor.
- Possession uses a fly-by veto ([Decision 7](decisions/0007-possession-fly-by-veto.md)).

---

## 1. Problem statement

Professional clubs buy tracking data that tells them where all 22 players are, many times a second. Grassroots, academy and semi-pro coaches don't have that data. They have **video and no structured data**, so post-match review means scrubbing footage by eye, and what happens **off the ball** goes unmeasured: runs that drag defenders, presses that cut passing lanes, passes that weren't played. Those coaches give feedback from memory and impression rather than evidence, and the off-ball work that wins matches goes unrecognised.

**Evidence status:** this problem is a hypothesis built from public analyst workflows and the commercial tracking market. It has not yet been checked with users. Validating it is Goal 4.

## 2. Goals

1. **Video becomes trustworthy positions.** A clip goes in. Every outfield player, goalkeeper, referee and the ball come out in pitch coordinates, with a **median position error ≤ 2 m on wide shots**, measured against SoccerNet ground truth.
2. **Identity survives the broadcast.** Each player keeps **one stable ID and real name through camera cuts and close-ups**. Targets:
   - ≤ 1 ID switch per 5 cuts
   - ≥ 70% of identities correctly named from jersey number plus lineup
3. **Off-ball decisions are visible in one screen.** For any paused moment, the viewer shows:
   - the offside line
   - pressure on the ball
   - the top three pass options with completion probabilities
   - each team's share of space

   Each number is explained on hover.
4. **Value is validated with real users.** Five coaches or analysts watch the demo, and **at least 3 of 5 name a specific match decision they would review differently** using it.
5. **Clarity.** The README and evaluation let a reviewer understand the problem, the scope cuts and the measured quality **in under 3 minutes**.

## 3. Non-goals

| Not in v1 | Why |
|---|---|
| Real-time or live processing | Offline processing covers post-match review, which is the core job. Real time multiplies the infrastructure and GPU cost. |
| Full 90-minute matches | Clips of 30 s to 2 min prove the pipeline. Full matches are a scaling problem, not a product question. |
| User uploads and cloud processing | Needs a GPU backend, a job queue and payments. Pre-processed runs show the value at no cost. Revisit only if Goal 4 succeeds. |
| Multi-camera or tactical-cam fusion | Most grassroots footage is a single camera. Fusion is a separate initiative. |
| Publicly hosting broadcast video | Copyright. Broadcast runs publish **data only**: pitch, overlays and stats without video frames. |
| Event data as complete as a professional data provider's | v1 detects possession, passes and shots heuristically, enough for a timeline. Full event tagging is P2. |

## 4. User stories

**Persona A: grassroots or academy coach** (main persona; reviews the weekend match on a weeknight, not technical)
- As a coach, I want to see who was offside at the moment of a pass, so that I can settle disputes and teach my back line its timing.
- As a coach, I want to see how much pressure my player put on the ball carrier, so that I can praise pressing that forced a mistake even when no tackle was made.
- As a coach, I want to pause before a pass and see which teammates were open and how likely each pass was to succeed, so that I can coach decision-making rather than outcomes alone.
- As a coach, I want each player labelled by name, so that I don't have to work out who is who from shirt colours.

**Persona B: performance analyst or video analyst** (semi-pro or university; comfortable with data, wants exports)
- As an analyst, I want one consistent player ID through replays-style cuts and close-ups, so that per-player metrics aren't split across fragments.
- As an analyst, I want per-player summaries (runs, pressure, distance, heatmap), so that I can build an individual feedback clip.
- As an analyst, I want shot quality (xG) shown for each shot, so that I can separate bad finishing from bad chances.
- As an analyst, I want the tracking output as JSON, so that I can run my own analysis.

**Edge cases**
- As a viewer, when the camera is on a close-up, I want the pitch view to hold the last known positions with a "camera close-up" state, so that I'm not shown made-up positions.
- As a viewer, when a jersey number can't be read, I want the player shown as "Team A #?" with a confidence marker, rather than given a wrong name.
- As a viewer of a broadcast run, I want the data-only mode to explain why there's no video, so that the gap doesn't look like a bug.

## 5. Requirements

### P0: must have

| # | Requirement | Acceptance criteria |
|---|---|---|
| P0-1 | **Detection and tracking** of players, goalkeepers, referees and the ball in wide shots | On the evaluation clips, player detection mAP@50 ≥ 0.85. Ball gaps of 0.5 s or less are filled by interpolation. Referees are never assigned to a team. |
| P0-2 | **Team assignment** | ≥ 95% of player tracklets get the correct team on the evaluation clips. Goalkeepers get their team from their position (nearest goal) when kit colour fails. |
| P0-3 | **Pitch calibration** (pixels to metres) | Median position error ≤ 2 m on wide shots against SoccerNet GSR. A frame with fewer than 4 good keypoints gets no positions (never extrapolated wildly). |
| P0-4 | **Shot segmentation** | Every hard cut is detected. Each shot is labelled wide or close. Positions are only produced for wide shots. |
| P0-5 | **Identity across cuts** (appearance embeddings + jersey + position) | ≤ 1 ID switch per 5 cuts on the evaluation clips. An unknown player starts with a provisional ID and is merged when evidence arrives. IDs never cross teams. |
| P0-6 | **Names from the lineup** | Given a lineup JSON (team → number, name), ≥ 70% of identities show the correct name. Below the confidence threshold the label shows "#?". The name is never guessed. |
| P0-7 | **Offside line** | On each wide frame, the line sits at the second-last defender (or the ball if that is further forward), drawn on the video and on the minimap. Checked by hand on 20 frames. |
| P0-8 | **Pressure on the ball** | The carrier card shows the nearest defender's distance (m) and closing speed (m/s). |
| P0-9 | **Pass options** | For the carrier, each teammate within 40 m gets P(complete) and value gained. The top 3 are shown as bars. The numbers are reproducible from the saved JSON. |
| P0-10 | **Viewer** | Video with an overlay canvas, toggleable layers, Voronoi minimap with team space %, stat tiles, event timeline, and click-a-player panel. Overlays stay aligned at 0.5×, 1× and 2× playback. No console errors. |
| P0-11 | **Evaluation report** | `docs/eval-report.md` gives every P0 metric, the data it was measured on, and the date. It is regenerated by a single command. |
| P0-12 | **Public deploy** | A static viewer on Vercel shows at least one run with video (own or open-licence footage) and one in data-only mode. No licensed video appears in the deployed assets. |

### P1: nice to have (fast follow)

| # | Requirement | Acceptance criteria |
|---|---|---|
| P1-1 | **xG per shot** | Logistic model on distance and angle, trained on StatsBomb open data. xG goes up as distance goes down. Shown on shot events. |
| P1-2 | **Off-ball run impact** (ghost run) | "Space opened for teammates" is shown per run in the player panel. |
| P1-3 | **Pressing lanes cut** | Lanes the presser personally cut are drawn on the pitch. |
| P1-4 | **Analyst correction** | Click a player and reassign the name or ID. The fix spreads to the whole identity and is saved to the run. |
| P1-5 | **Burned-in demo export** | `footy render` writes an mp4 with the overlays for sharing. |

### P2: future (design for it, don't build it)
- **Upload and cloud processing.** Keep the pipeline a pure function from a clip and a lineup to a run folder, so it can later go behind a job queue.
- **Full matches.** Process in chunks with an identity gallery that is carried between chunks.
- **Proper event detection** (passes, carries, duels) from a model instead of heuristics.
- **Season-level player profiles** aggregated across runs.

## 6. Success metrics

**Leading** (measured each build, from `eval/`)

| Metric | Success | Stretch | How |
|---|---|---|---|
| Median position error, wide shots | ≤ 2.0 m | ≤ 1.0 m | SoccerNet GSR ground truth |
| ID switches per cut | ≤ 0.2 | ≤ 0.05 | GSR clips with cuts, plus hand-labelled demo clip |
| Correctly named identities | ≥ 70% | ≥ 85% | GSR jersey labels |
| Re-ID rank-1 (cross-view) | ≥ 80% | ≥ 90% | SoccerNet Re-ID test split |
| Processing time per minute of video (M4 laptop) | ≤ 15 min | ≤ 5 min | `footy process --timings` |

**Lagging** (measured after launch)

| Metric | Success | How, when |
|---|---|---|
| Coach validation | ≥ 3 of 5 cite a decision they'd review differently | 5 short demo interviews within 2 weeks of launch, notes in `docs/research/` |
| Reviewer comprehension | A reviewer can state the problem and one metric in under 3 minutes | 3 informal tests with people outside the project |
| Demo engagement | ≥ 1 minute median session on the viewer | Vercel Analytics, first 30 days |

## 7. Open questions

| Question | Blocking? |
|---|---|
| Can a short broadcast excerpt be shown in the recorded demo video (fair use, with credit), or should the demo use only own footage? | Blocks the demo video only |
| Is the jersey OCR target (70%) realistic on broadcast resolution, or does it need close-up-only reading? | No. Measure on day 6 and adjust the target |
| Which own-footage source gives a usable wide angle (tripod height, phone resolution)? | Blocks the public with-video run |
| Do the SoccerNet Re-ID and GSR data terms allow publishing derived metrics in a public repo? | No. Check before publishing the eval report |
| Which 5 coaches or analysts are available for validation interviews? | No. Needed by launch |

## 8. Timeline and phasing

There are no hard external deadlines. The target is a working v1 in about 12 working days.

| Phase | Days | Exit criteria |
|---|---|---|
| Foundations | 0 | PRD, ADRs, repo, ported analytics with tests, data downloaded |
| Perception | 1–4 | P0-1 to P0-3 measured |
| Identity | 5–6 | P0-4 to P0-6 measured |
| Analytics | 7–8 | P0-7 to P0-9, P1-1 |
| Viewer and deploy | 9–12 | P0-10 to P0-12, eval report, demo video |

**Dependencies**
- SoccerNet data downloads (GSR, Re-ID).
- Roboflow pretrained weights.
- Colab GPU for the Re-ID fine-tune.
- About 20 GB of free disk on the build machine.

**Scope rule:** anything new that is added must remove something of equal size, or move the date.
