---
version: 1
slug: "viewer-src-app-jsx"
primary_target: "viewer/src/App.jsx"
related_targets: ["viewer/src/styles.css"]
---

# Surface brief: match viewer (viewer/)

- **Scope:** the whole viewer shell: top bar, stage (video or data-only pitch), tactical map, stats strip, on-the-ball segment, event timeline, transport, player panel with the correction tool.
- **Mode:** Operate.
- **Audience:** recruiters first (one-minute look from a portfolio link), coaches and analysts second (PRODUCT.md).
- **Job:** watch a clip and read what the analysis says about this moment without anything hiding the play; fix a wrong identity once.
- **Proof:** the player on the ball is never under a panel; every statistic is readable while the video plays.
- **Constraints:** keep every statistic, the Voronoi view, on-the-ball pass options, timeline, layer toggles, keyboard, data-only mode, correction tool. Video must not be covered by more than the small map.
- **Open decisions:** mobile layout (desktop analyst tool for now); team colours from real kits later.

## Direction contract

**THESIS:** The analysis is marked on like a groundsman's chalk lines on a floodlit pitch: white, exact, and drawn onto the play rather than boxed over it. It refuses the broadcast-graphics default of glossy floating cards stacked over the footage.

**OWN-WORLD:** Night-turf ground (#050a07, panels #0c1712 / #12211a), chalk-white ink (#f2f4ee) and chalk hairlines for every divider, green-tinted secondary text, one sodium-floodlight amber (#ffb547) reserved for the ball, the carrier and the offside line; home red and away teal as data colours only. Square corners, no shadows, no glass. One family, Saira, wide for figures and condensed for labels like ground signage, tabular figures throughout. Corner-arc marks (the quarter circle at a corner flag) frame the tactical map.

**STORY:** The visitor presses play, sees who has the ball (amber ring, chip), how open each pass is (chalk lines with %), where the offside line sits, and reads the live numbers in the strip under the video. They click a player to see their match and correct a wrong name, which spreads to every frame.

**FIRST VIEWPORT:** 44 px top bar (brand, clip, data-only badge, corrections). Video at full available width, centred on black, with only a 22%-wide tactical map in its top-left corner. Under it a docked strip separated by chalk hairlines: timeline row; on-the-ball segment (340 px) then eight equal stat cells; transport row with play, scrub, time, speed, layer toggles, view switch. Selecting a player opens a docked drawer on the right that narrows the stage instead of covering it.

**FORM:** Floodlit chalk, position 1 of the ordered grounded list (shown as the pick; the user chose it over the assigned results-ticker direction), seed:5ab68e2abfefc5ed. Raises kept from the round: nothing labelled twice; docked surface split by seams; mark-size ramp on the pitch; selection dims the rest; the best pass option burns brightest; tabular figures.
Signature move: when the ball changes hands, the offside line and pass options are marked on like a line-marker running along them (stroke draws on in ~220 ms; static under reduced motion).

**FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
