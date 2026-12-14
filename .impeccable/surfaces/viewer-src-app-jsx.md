---
version: 1
slug: "viewer-src-app-jsx"
primary_target: "viewer/src/App.jsx"
related_targets: ["viewer/src/styles.css"]
---

# Surface brief: match viewer (viewer/)

- **Scope:** the whole viewer shell, re-laid-out (2026-12-13): top bar; left column = video, transport with a possession timeline, live pitch; right column = Overview / Players / Events tabs, then the selected player's stats.
- **Mode:** Operate.
- **Audience:** recruiters first (one-minute look from a portfolio link), coaches and analysts second (PRODUCT.md).
- **Job:** watch a clip and read what the analysis says about this moment, and about each team and player so far, without anything hiding the play.
- **Proof:** the player on the ball is never under a panel; every statistic is readable while the video plays.
- **Constraints:** layout pinned by Danny (confirmed 2026-12-13, from his reference analytics screen with the live pitch and player section swapped). Keep: the footage clear of panels, the possession timeline, layer toggles, keyboard, data-only mode, offside count, xG, pressure. Web-focused: Danny confirmed phones are not a target (2026-12-13). Removed by Danny's decisions (2026-12-13): on-screen pass options and percentages ("passes are pretty tough to predict… not actually showing the percentages on screen"); the correction tool ("get rid of it"; `footy correct` on the command line still applies saved corrections); pass, turnover and shot marks on the timeline ("just have it possession"); "home/away" ("go by the color of kit"). The Voronoi space map is replaced by the live pitch's team shapes. Momentum: explicitly out.
- **Open decisions:** mobile layout (desktop analyst tool for now); team colours from real kits later.

## Direction contract

**THESIS:** The analysis is marked on like a groundsman's chalk lines on a floodlit pitch: white, exact, and drawn onto the play rather than boxed over it. It refuses the broadcast-graphics default of glossy floating cards stacked over the footage.

**OWN-WORLD:** Night-turf ground (#050a07, panels #0c1712 / #12211a), chalk-white ink (#f2f4ee) and chalk hairlines for every divider, green-tinted secondary text, one sodium-floodlight amber (#ffb547) reserved for the ball, the carrier and the offside line; two team marker colours, red (#ff4d63) and blue (#4f8cff), as data colours only (the real kit colour shows in swatches). Square corners, no shadows, no glass. One family, Saira, wide for figures and condensed for labels like ground signage, tabular figures throughout. Corner-arc marks (the quarter circle at a corner flag) sit at the live pitch's corners.

**STORY:** The visitor presses play, sees who has the ball (amber ring, chip) and where the offside line sits on the footage, reads the shape of both teams on the live pitch below it, and compares the teams in the Overview. They click a player to see his match: speed over time, heat map, distance, sprints, touches and passes.

**FIRST VIEWPORT:** 44 px top bar (brand, clip, data-only badge, corrections). Two columns split by a chalk seam. Left (~60%): the video at its own aspect, nothing on it but the analysis marks (in pitch view the live pitch takes its place); under it the transport (play, time, speed, layer toggles, view switch) and a timeline whose coloured blocks show only which team had possession; under that the live pitch: a top-down pitch with both teams, keepers, referee and ball, player labels, each team's shape outline and short movement trails, with "on the ball" and each team's shape (width x depth) beneath it. Right (~40%): tabs Overview / Players / Events. Overview: possession bar, then a two-sided team comparison (distance, metres per minute, high-intensity distance, sprints, passes, offside passes, turnovers, shots, xG, width, depth, players on screen) plus pressure on the ball. Teams are named by their measured kit colour with a swatch; markers are red and blue, matching a red- or blue-ish kit. The clip opens on the run-up to its first pass after 5 s so the figures already mean something. Under the tabs: the selected player (or the player last on the ball) with speed now, distance, per minute, high-intensity, sprints, top speed, touches, passes, a speed-over-time line and a heat map.

**FORM:** Floodlit chalk, position 1 of the ordered grounded list (shown as the pick; the user chose it over the assigned results-ticker direction), seed:5ab68e2abfefc5ed. Raises kept from the round: nothing labelled twice; docked surface split by seams; mark-size ramp on the pitch; selection dims the rest; tabular figures. (The "best pass option burns brightest" raise went with the pass options.)
Signature move: when the ball changes hands, the offside line is marked on like a line-marker running along it (stroke draws on in ~240 ms; static under reduced motion). The live pitch's team-shape outlines use the same chalk hairline.

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
