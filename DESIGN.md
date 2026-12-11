---
name: Footylytics
description: Match analysis viewer. The analysis is chalked onto the play under floodlights, never boxed over it.
colors:
  turf: "#050a07"
  turf-1: "#0c1712"
  turf-2: "#12211a"
  turf-3: "#1e2d25"
  chalk: "#f2f4ee"
  chalk-2: "#b7c2b9"
  chalk-3: "#8a998d"
  seam: "rgba(242, 244, 238, 0.14)"
  seam-2: "rgba(242, 244, 238, 0.3)"
  sodium-amber: "#ffb547"
  press-orange: "#ff7a45"
  home-red: "#ff4d63"
  away-teal: "#35d0c0"
  warn-red: "#ff5a6a"
typography:
  brand:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 800
    lineHeight: 1.4
    letterSpacing: "0.14em"
    fontVariation: "'wdth' 112"
  figure:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0em"
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 110"
  title:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.03em"
    fontVariation: "'wdth' 88"
  name:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "18px"
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: "0.03em"
    fontVariation: "'wdth' 88"
  body:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0em"
    fontFeature: "'tnum' 1"
  control:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: "0.1em"
    fontVariation: "'wdth' 75"
  label:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "0.1em"
    fontVariation: "'wdth' 75"
rounded:
  none: "0px"
  mark: "50%"
spacing:
  hair: "4px"
  tight: "6px"
  sm: "8px"
  cell: "10px 14px 12px"
  md: "12px"
  lg: "16px"
components:
  button:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
    typography: "{typography.control}"
    rounded: "{rounded.none}"
    padding: "7px 12px"
  button-primary:
    backgroundColor: "{colors.chalk}"
    textColor: "{colors.turf}"
    typography: "{typography.control}"
    rounded: "{rounded.none}"
    padding: "7px 12px"
  button-danger:
    backgroundColor: "transparent"
    textColor: "{colors.warn-red}"
    typography: "{typography.control}"
    rounded: "{rounded.none}"
    padding: "7px 12px"
  pill:
    backgroundColor: "transparent"
    textColor: "{colors.chalk-2}"
    typography: "{typography.control}"
    rounded: "{rounded.none}"
    padding: "6px 10px"
  pill-pressed:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
  icon-button:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
    rounded: "{rounded.none}"
    size: "38px"
  icon-button-play:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.sodium-amber}"
    rounded: "{rounded.none}"
    size: "38px"
  input:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "8px 10px"
  stat-cell:
    backgroundColor: "{colors.turf-1}"
    textColor: "{colors.chalk}"
    typography: "{typography.figure}"
    padding: "{spacing.cell}"
  shirt-number:
    textColor: "{colors.turf}"
    rounded: "{rounded.none}"
    size: "34px"
---

# Design System: Footylytics

## Overview

**Creative North Star: "Floodlit Chalk"**

The analysis is marked onto the match the way a groundsman chalks lines on a floodlit pitch: white, exact, and drawn onto the play rather than boxed over it. The ground is night turf, nearly black with a green cast. Everything the model says is written in chalk-white ink, every divider is a thin chalk hairline, and a single sodium-floodlight amber picks out the ball, the player on it and the offside line. Team colours are data, never decoration.

The viewer refuses the broadcast-graphics default of glossy floating cards stacked over the footage, and the "Liquid Glass Arena" look of the earlier World Cup site. There is no glass, no blur, no rounded panel and no shadow anywhere in the interface chrome. The only thing allowed on the footage is the small tactical map in a top corner, framed by corner-flag arcs; every statistic lives in a docked strip under the video, split by seams. Labels speak in condensed uppercase like ground signage; figures are wide and tabular so they hold still while the clip plays.

When the ball changes hands, the offside line and pass options are run on like a line-marker along the turf (a 240 ms draw-on, static under reduced motion). Selecting a player dims everyone else on the pitch, and the best pass option burns brightest.

**Key Characteristics:**
- Night turf ground, chalk ink, chalk hairline seams, square corners.
- One accent, sodium amber, meaning "the ball and what is live".
- Home red and away teal appear only as data marks.
- One family, Saira, condensed for labels and wide for figures, tabular figures throughout.
- Analysis docked under the play; only the tactical map sits on the footage.

## Colors

A near-black green ground, a ladder of chalk inks tinted toward the turf, one floodlight amber, and two team colours that only ever carry data.

### Primary
- **Sodium Amber** (#ffb547): the ball, the carrier's ring, the offside line on footage, pitch and map. In the chrome it marks what is live or focused: the play button's border and glyph, the `:focus-visible` ring (2px, 2px offset), text selection, the input caret, the "Data only" badge (with a 50% amber border), the shot mark on the timeline, and the "lytics" half of the wordmark.

### Secondary (data only)
- **Home Red** (#ff4d63) and **Away Teal** (#35d0c0): player discs, Voronoi space-control cells at 30% alpha on the map, footage ellipses at 42% alpha, shirt-number blocks and the space-share figures. Never used for chrome.
- **Press Orange** (#ff7a45): the pressing defender's dashed ring, the pressure-distance chip and the turnover mark.
- **Warn Red** (#ff5a6a): offside marks on the timeline, the passes figure when an offside occurred, and the danger button.

### Neutral
- **Turf** (#050a07): page ground, pitch-mode stage, ink on light blocks (shirt numbers, primary button).
- **Turf 1** (#0c1712): docked surfaces, top bar, dock, player drawer; the map plate at 90% alpha.
- **Turf 2** (#12211a): inputs, selects, buttons, the pressed pill.
- **Turf 3** (#1e2d25): empty bar tracks and the shirt block for an unknown team.
- **Chalk** (#f2f4ee): primary ink, the best pass option, the scrub progress.
- **Chalk 2** (#b7c2b9): secondary text, event labels, idle pills.
- **Chalk 3** (#8a998d): stat labels, field labels, placeholders, empty values, notes.
- **Seam** (chalk at 14%) and **Seam 2** (chalk at 30%): hairline dividers, and control borders respectively.

The canvas pitch has its own turf shades (#08130d ground, #0a170f mowing stripes in five bands; map plate #0b1a12) with pitch lines in chalk at 55-60% alpha. The video letterbox is pure black (#000).

### Named Rules
**The Floodlight Rule.** Amber means the ball and what is live. On the play it marks only the ball, the carrier and the offside line; in the chrome only the uses listed above. Nothing else gets amber.

**The Kit Rule.** Team colours are data. If red or teal appears, it encodes which team a player, cell or figure belongs to.

## Typography

**Font:** Saira (variable, wdth 75-125, wght 400-800, Google Fonts), falling back to system-ui. One family does every job by changing width: condensed (75%) uppercase for labels like ground signage, wide (110-112%) for figures and the wordmark. Tabular figures are set on `body`, so every number in the app aligns.

### Hierarchy
- **Brand** (800, 17px, width 112%, 0.14em tracking, uppercase): the wordmark only.
- **Figure** (600, 26px, width 110%, line-height 1): stat values. Units ride beside in 13px/500 chalk 2 at normal width.
- **Title** (700, 20px, width 88%, 0.03em, uppercase): the player drawer's name.
- **Name** (700, 18px, width 88%, 0.03em, uppercase): the carrier in the on-the-ball cell, ellipsized.
- **Body** (500, 14px/1.4): default text, inputs.
- **Control** (700, 12px, width 75%, 0.1em, uppercase): buttons, pills, section heads.
- **Label** (600, 11px, width 75%, 0.1em, uppercase, chalk 3): stat labels, field labels, the map title, event labels.
- Shirt numbers: 800, 17px, width 110%, turf ink on the team block. On canvas, chips and numbers use Saira 700/800 condensed at 13px scaled to the footage, minimum 11px.

### Named Rules
**The Signage Rule.** Every label is condensed uppercase with 0.1em tracking; every figure is wide and tabular. A label never carries a figure's width, and a figure is never condensed.

## Layout

A full-height CSS grid: a 44px top bar, the stage, an optional 340px player drawer to the right of the stage, and the dock across the bottom (`"top top" 44px / "stage panel" 1fr / "dock dock" auto`). The stage is a size container; the video frame fits as wide as the stage allows unless height limits it, centred on black.

The dock stacks two rows divided by seams: the readout (one 300-340px on-the-ball cell then eight equal stat cells, each split by a left seam), then the transport (play, scrub, clock, speed, layer toggles, view switch; 6px 16px 12px padding, 12px gaps, bottom-aligned, vertical seam dividers between groups). There is no separate timeline track: the event timeline rides on the scrub bar itself, a 24px band directly above the 22px range inside one `.scrub` column (flex 1, min 120px), inset 7px each side (half the 14px thumb) so a mark sits at exactly the scrub's own position for its time.

The tactical map sits 10px from a top corner of the frame at `clamp(210px, 22%, 300px)` wide, top-left by default. It moves to the other top corner (`data-side="right"`) when the carrier or the best pass target is beneath it, and folds to its header (`data-blocked`) when both corners hold the play. It opens expanded only on footage and only when the window is wider than 950px; in pitch view or below 950px it opens folded.

The first viewport is the play, not an empty frame: each clip opens on the run-up to its first detected pass (the first moment from 1.5 s before it where the passer is on the ball with pass options), falling back to the first moment with any carrier and options.

Spacing runs on a tight 4/6/8/12/16 rhythm; stat cells pad 10px 14px 12px.

Breakpoints: at 1180px the readout folds to four columns with the on-the-ball cell spanning the row; at 820px the grid becomes one column, the readout two columns, the drawer floats fixed on the right under the top bar, event words and the corrections count hide, and the map narrows to `clamp(150px, 34%, 210px)`. The product is a desktop analyst tool first; mobile layout is an open decision.

### Named Rules
**The Footage First Rule.** The video is covered by nothing except the tactical map, and the map gets out of the ball's way. Every other readout docks under or beside the play; the player drawer narrows the stage instead of covering it.

## Elevation & Depth

Flat. Depth comes only from tonal steps (turf, turf 1, turf 2) and chalk seams. The interface has no `box-shadow`, no backdrop blur and no gradient fills. The map plate sits on the footage at 90% opaque turf 1 with a seam 2 border, not glass.

**Shadow Vocabulary:** one canvas-only legibility halo under the offside line on footage (`rgba(0,0,0,0.55)`, 1px down, 3px blur) so the amber line reads on bright grass. It is not an elevation device.

### Named Rules
**The Chalk Seam Rule.** Surfaces separate with a 1px chalk hairline (seam for dividers, seam 2 for control borders), never a shadow.

## Shapes

Every box is square: panels, cells, buttons, pills, inputs, shirt-number blocks, badges and on-pitch chips (0px). Round forms are reserved for things on the pitch and the scrub thumb: player discs and footage ellipses, rings, the ball, and the 14px chalk thumb. Event marks on the timeline are 8px squares outlined in the dock colour. The ball on footage is a downward amber triangle above it.

The tactical map is framed by four quarter-circle arcs at its corners, like the arc at a corner flag (chalk at 70%, 1.2px non-scaling stroke). Icons are drawn inline in one stroke family: 1.75px, round caps and joins, `currentColor`.

## Components

**Buttons** are signage plates: square, condensed uppercase 12px/700, 7px 12px, 1px seam 2 border on turf 2, chalk ink. Hover lifts the border to chalk. *Primary* inverts to a chalk plate with turf ink (hover pure white). *Danger* is transparent with a warn-red ink and a 55% warn-red border, full on hover. *Quiet* drops the fill. Disabled is 45% opacity with a not-allowed cursor. Icons inside are 13px with a 6px gap.

**Pills** (speed, layer toggles, view switch) are transparent with a seam 2 border and chalk 2 ink, 6px 10px. Pressed (`aria-pressed="true"`) fills turf 2 with a chalk border and chalk ink.

**Icon buttons** are 38px squares on turf 2 with a seam 2 border and a 16px stroke icon; the play button wears an amber border and amber glyph. The drawer's close is the same shape at 32px.

**Inputs and selects** sit on turf 2 with a seam 2 border, 8px 10px, 14px body text, amber caret, chalk 3 placeholder; hover lifts the border to chalk 2. Field labels use the label style above the control with a 4px gap.

**Stat cells** hold a label at the top and a figure at the bottom (`space-between`, 8px gap). Missing values render as a chalk 3 en dash; a warning figure turns warn red.

**On-the-ball cell** (signature): a 34px team-coloured shirt-number block, the carrier's condensed uppercase name and team, then pass options as one grid table (columns `minmax(0, max-content) 96px 34px`, 4px row and 10px column gaps, each `.opt` row `display: contents`) so the name column is as wide as the longest name and every name sits right beside its bar: condensed (80%) uppercase 12px/600 name, a 96px 4px-high bar on turf 3, and the right-aligned percentage. The best option is chalk with a chalk bar; the rest chalk 2 with chalk 3 bars. Empty states explain in plain words ("Camera view too uncertain for pass options here.").

**Tactical map** (signature): a collapsible header button (chevron rotates -90deg closed in 200ms; "Space control" label; home and away share in their team colours) over a 105:68 Voronoi plate framed by corner arcs. Blocked (both corners over the play): the plate hides, the header gets `aria-disabled` and a default cursor, the chevron drops to 35% opacity, and if the user had it open a chalk 3 note in 11px condensed lowercase reads "folded, play underneath".

**Pitch marks** (signature, canvas): in pitch view, team discs on a base radius of max(9px, 1.1 × pitch scale) so the shirt number reads, sized by importance (carrier 1.35×, best target 1.15×), shirt number in turf ink at 800, amber ring on the carrier, dashed press-orange ring on the presser, chalk ring on the selected player, non-selected players at 35% alpha while a selection is active. Pass lines are chalk, alpha rising with completion chance, the best at 95% and thicker, with a square turf chip showing the percentage at 60% along the line. Name chips are square turf plates with an optional team-coloured number block.

**Scrub and timeline** (one control): a 2px track filled chalk up to the playhead, seam 2 beyond, a 14px chalk thumb ringed 3px in the dock colour; event marks are buttons in the 24px band above it, each an 8px square (chalk 2 pass, press-orange turnover, amber shot, warn-red offside) dropped 9px to sit on the track, outlined 2px in turf 1, with an 11px condensed label above that hides when another event lies within 7% of the clip. Clicking a mark seeks to one second before it.

**Player drawer**: 340px, turf 1, left seam, 16px padding; a key-value grid (chalk 2 keys, bold right-aligned values) and sections separated by a seam with 18px above and 14px inside.

## Do's and Don'ts

### Do:
- **Do** separate every surface with a 1px chalk seam (rgba(242, 244, 238, 0.14)) and keep all boxes at 0px radius.
- **Do** set labels in Saira at 75% width, uppercase, 0.1em tracking, and figures at 110% width with tabular numbers.
- **Do** keep amber (#ffb547) for the ball, the carrier, the offside line and the listed live/focus chrome uses.
- **Do** use home red (#ff4d63) and away teal (#35d0c0) only to encode team membership.
- **Do** dock statistics under the play and let the player drawer narrow the stage.
- **Do** draw the offside line and pass options on over 240 ms when possession changes, and show them static under reduced motion.
- **Do** show an en dash or a plain-words reason when a figure is unknown, never an invented number.
- **Do** draw icons inline at a 1.75px round stroke in `currentColor`.

### Don't:
- **Don't** put any card, chip strip or panel on the footage other than the tactical map.
- **Don't** use box shadows, backdrop blur, glass or gradient fills in the interface chrome.
- **Don't** round panel, button, input or chip corners; circles belong to pitch marks and the scrub thumb.
- **Don't** use team colours for chrome, or amber for anything outside the Floodlight Rule.
- **Don't** label a value twice: a figure appears in one cell only.
- **Don't** add a second typeface; Saira's width axis carries every voice.
