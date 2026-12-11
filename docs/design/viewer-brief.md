# Surface brief: Footylytics viewer

**Scope:** the match-analysis viewer (`viewer/`), one screen.
**Mode:** Operate. An analyst reviews a processed clip, finds moments, and corrects identities.
**Audience:** grassroots/semi-pro coaches and analysts (PRD personas A and B).
**Use scene:** a coach at a laptop after the match, often in a dim room or on the team bus, reviewing footage. Video players are dark for a reason: a light frame would fight the picture. Dark, set by the scene, not by the category.
**Pinned by the brief:** the layout and look of the user's reference screenshot (the old World Cup site style does not apply, per the user). Tactical cards float over the footage: title chip top-left, Voronoi minimap and live-stat grid top-right, "on the ball" card bottom-left, event timeline over the transport bar.

## Direction contract
- **THESIS:** The footage is the interface. Numbers sit where the action is instead of in a dashboard beside it. This refuses the category default of a video thumbnail next to a chart page.
- **OWN-WORLD:**
  - Palette: night-pitch navy glass, a gold "telestrator" ink for the ball, the line and pass options, orange for pressure, and team colours (red / ice-white with a teal field tint).
  - Type: Barlow Semi Condensed for labels, Barlow for figures, all tabular.
  - Components: thin hairline panels.
- **STORY:**
  - The analyst presses play and sees who has the ball, how open each pass is, and where the offside line sits.
  - They scrub the timeline to a pass, click a player, and fix a wrong name or identity once.
  - They export the corrections.
- **FIRST VIEWPORT:**
  - Full-bleed video or animated pitch.
  - Minimap and stats stacked at the top right, a third of the width.
  - The on-ball card bottom-left.
  - The timeline and transport across the bottom.
  - The primary action is play, bottom-left.
- **FORM:** the screenshot layout. seed: none (pinned), "look at how this was done, kind of mimic it".
- **FINISH:** "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"

**Signature move:** telestrator ink. The offside line is drawn in true pitch perspective through the camera homography, and the pass options are gold spokes from the carrier, labelled with completion probability.

**Must-have (PRD, promoted to P0):** analyst correction. Click a player to rename or renumber them, merge them into another identity, or mark them as the referee. The fix applies to every frame and is exportable as `corrections.json` for `footy correct`.
