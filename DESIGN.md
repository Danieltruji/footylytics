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
  marker-red: "#ff4d63"
  marker-blue: "#4f8cff"
  warn-red: "#ff5a6a"
typography:
  brand:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 800
    lineHeight: 1.4
    letterSpacing: "0.14em"
    fontVariation: "'wdth' 112"
  title:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.03em"
    fontVariation: "'wdth' 88"
  figure:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "0em"
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 108"
  figure-sm:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "0em"
    fontFeature: "'tnum' 1"
    fontVariation: "'wdth' 105"
  body:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.4
    letterSpacing: "0em"
    fontFeature: "'tnum' 1"
  data:
    fontFamily: "Saira, system-ui, sans-serif"
    fontSize: "13px"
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
  md: "12px"
  gutter: "14px"
  lg: "16px"
  cell: "9px 10px 10px"
components:
  button:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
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
  tab:
    backgroundColor: "transparent"
    textColor: "{colors.chalk-2}"
    typography: "{typography.control}"
    rounded: "{rounded.none}"
    padding: "8px 10px"
  tab-selected:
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
  select:
    backgroundColor: "{colors.turf-2}"
    textColor: "{colors.chalk}"
    rounded: "{rounded.none}"
    padding: "4px 8px"
  team-plate:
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

The analysis is marked onto the match the way a groundsman chalks lines on a floodlit pitch: white, exact, and drawn onto the play rather than boxed over it. The ground is night turf, nearly black with a green cast. Everything the model says is written in chalk-white ink, every divider is a thin chalk hairline, and a single sodium-floodlight amber picks out the ball, the player on it and the offside line. Team colours are data, never decoration: two marker colours, red and blue, say which team a mark belongs to, and the real kit colour only ever appears as a small swatch.

The viewer refuses the broadcast-graphics default of glossy floating cards stacked over the footage, and the "Liquid Glass Arena" look of the earlier World Cup site. There is no glass, no blur, no rounded panel and no shadow anywhere in the interface chrome. Nothing sits on the footage but marks drawn onto the play itself; every statistic lives in docked surfaces beside and below it, split by seams. Labels speak in condensed uppercase like ground signage; figures are wide and tabular so they hold still while the clip plays.

When the ball changes hands, the offside line is run on like a line-marker along the turf (a 240 ms draw-on, static under reduced motion). Selecting a player dims everyone else on the footage and the live pitch, and puts his speed and distance under his feet.

**Key Characteristics:**
- Night turf ground, chalk ink, chalk hairline seams, square corners.
- One accent, sodium amber, meaning "the ball and what is live".
- Marker red and marker blue appear only as team data; teams are named by their measured kit colour.
- One family, Saira, condensed for labels and wide for figures, tabular figures throughout.
- The play on the left, what it adds up to on the right; nothing boxed over the footage.

## Colors

A near-black green ground, a ladder of chalk inks tinted toward the turf, one floodlight amber, and two marker colours that only ever carry team data.

### Primary
- **Sodium Amber** (#ffb547): the ball (a downward triangle above it on footage, a dot with a turf outline on the live pitch), the carrier's ring and the offside line. In the chrome it marks what is live or focused: the play button's border and glyph, the `:focus-visible` ring (2px, 2px offset), text selection, the "Data only" badge (with a 50% amber border), and the "lytics" half of the wordmark.

### Secondary (data only)
- **Marker Red** (#ff4d63) and **Marker Blue** (#4f8cff): team membership, assigned per clip by kit (`markers()` in `lib/labels.js`): a red-leaning kit (red, maroon, orange, pink) gets red, a blue-leaning kit (blue, navy, teal, purple) gets blue, otherwise the first team is red. Exposed as `--home` / `--away` on the app root, so CSS and canvas read the same pair. Used for footage ellipses (42% alpha), live-pitch dots, team-shape outlines (65% stroke, 10% fill) and trails (fading to 0 over 2 s), the possession timeline and bar, Overview comparison bars, the round marks in the Players and Events lists, the player panel's shirt block, speed line and heat map.
- **Kit swatches**: the team's measured kit colour, shown only as a small square with a seam 2 border beside the team's name (10px in the live-pitch legend, 14px on the Overview team plate). Never used as a mark colour.
- **Press Orange** (#ff7a45): the pressing defender's dashed ring and the pressure-distance chip on footage.
- **Warn Red** (#ff5a6a): "offside" on a pass in the Events list.

### Neutral
- **Turf** (#050a07): page ground, the speed chart's plate, ink on light blocks (shirt numbers, possession percentages, chip badges).
- **Turf 1** (#0c1712): top bar, transport, docked blocks, the right column.
- **Turf 2** (#12211a): select, buttons, icon buttons, the pressed pill, team plates, row hover and the selected table row.
- **Turf 3** (#1e2d25): empty bar tracks (possession bar, comparison bars, timeline) and the shirt block for a player with no team.
- **Chalk** (#f2f4ee): primary ink, the selected player's ring, the scrub progress, the speed chart's now line, referee diamonds.
- **Chalk 2** (#b7c2b9): secondary text, block heads, tab and column-head ink, idle pills.
- **Chalk 3** (#8a998d): stat labels, hints, notes, empty values, the dashed speed guides.
- **Seam** (chalk at 14%) and **Seam 2** (chalk at 30%): hairline dividers, and control borders and kit-swatch outlines respectively.

Canvas turf for the live pitch and heat map is #0a170f with #0c1b12 mowing stripes (five bands on the live pitch), pitch lines in chalk at 50%. The video letterbox is pure black (#000).

### Named Rules
**The Floodlight Rule.** Amber means the ball and what is live. On the play it marks only the ball, the carrier and the offside line; in the chrome only the uses listed above. Nothing else gets amber.

**The Marker Rule.** Red and blue are team data, nothing else. If either appears, it says which team a player, line, bar or figure belongs to; the kit's own colour is shown only as a swatch, because kits such as white or neon green vanish on grass.

## Typography

**Font:** Saira (variable, wdth 75-125, wght 400-800, Google Fonts), falling back to system-ui. One family does every job by changing width: condensed (75%) uppercase for labels like ground signage, wide (105-112%) for figures and the wordmark. Tabular figures are set on `body`, so every number in the app aligns.

### Hierarchy
- **Brand** (800, 17px, width 112%, 0.14em tracking, uppercase): the wordmark only.
- **Title** (700, 20px, width 88%, 0.03em, uppercase): the player panel's name.
- **Figure** (600, 20px, width 108%): player stat values. Units ride beside in 11px/500 chalk 2 at 85% width.
- **Figure Small** (600, 16px, width 105%): the live pitch's footer (on the ball, each team's width x depth), ellipsized; units 12px chalk 2.
- **Body** (500, 14px/1.4): default text, team plates (700 at 90% width).
- **Data** (500, 13px/1.4): the Overview comparison rows, Players table, Events list, key-value rows, the clock (600, chalk 2).
- **Control** (700, 12px, width 75%, 0.1em, uppercase): buttons, pills, tabs.
- **Label** (600, 11px, width 75%, 0.1em, uppercase, chalk 3): stat labels, clamped to two lines. Block heads use the same voice at 700 in chalk 2. A **hint** inside a label drops to sentence case, no tracking, 500.
- Shirt numbers: 800, 17px, width 110%, turf ink on the marker block. On canvas, chips use Saira 700 condensed at 13px scaled to the footage (minimum 11px); live-pitch tags are 600 condensed at about 1.3x the dot radius (minimum 9px).

### Named Rules
**The Signage Rule.** Every label is condensed uppercase with 0.1em tracking; every figure is wide and tabular. A label never carries a figure's width, and a figure is never condensed.

## Layout

A full-height CSS grid: a 44px top bar over a two-column body (`.cols`: `minmax(0, 1.55fr) minmax(380px, 1fr)`), the columns split by a seam.

**Left column, the play** (`.leftcol`, rows `1fr auto minmax(260px, 47%)`): the video stage, then the transport, then the live pitch. The stage is a size container; the frame fits as wide as the stage allows unless height limits it, centred on black. In pitch view (no publishable footage, or the user switched) the live pitch takes the video's place and the column drops to two rows. The transport is two rows on turf 1 under a seam: controls (play, clock, speed, spacer, layer toggles, view switch; 8px 14px 4px, 12px gaps, centred) and the scrub (0 14px 8px), with the possession timeline as a 12px band directly above the 22px range, inset 7px each side (half the 14px thumb) so a block sits at exactly the scrub's own position for its time.

**Right column, what it adds up to** (`.rightcol`, turf 1, scrolls on its own): the Overview / Players / Events tabs, then the player block. Blocks stack separated by a seam and never shrink under each other.

The first viewport is the play, not an empty frame: each clip opens on the run-up to its first pass after 5 s (1.5 s before it, with the passer on the ball), so the running figures already mean something.

Spacing runs on a tight 4/6/8/12/14/16 rhythm, with 14px the gutter for every block (heads pad 10px 14px 6px; bodies 10px 14px 14px). Player stat cells pad 9px 10px 10px.

Breakpoints: at 1000px the columns stack into one scrolling page (stage `min(56.25vw, 60vh)` tall, live pitch `min(70vw, 420px)`), and the right column follows under a seam. Below 640px narrower windows tidy up (controls wrap, comparison columns narrow, player stats go to two columns, two table columns and event details hide). The product is a desktop analyst tool; phones are not a target.

### Named Rules
**The Footage First Rule.** Nothing covers the video except marks drawn onto the play: ellipses, rings, the ball, the offside line and small chips. Every readout docks beside or below it.

## Elevation & Depth

Flat. Depth comes only from tonal steps (turf, turf 1, turf 2) and chalk seams. The interface has no drop shadow, no backdrop blur and no gradient fills (the scrub track's hard-stop fill is a progress split, not a gradient).

**Shadow Vocabulary:** one canvas-only legibility halo under the offside line on footage (`rgba(0,0,0,0.55)`, 1px down, 3px blur) so the amber line reads on bright grass. It is not an elevation device.

### Named Rules
**The Chalk Seam Rule.** Surfaces separate with a 1px chalk hairline (seam for dividers, seam 2 for control borders), never a shadow.

## Shapes

Every box is square: panels, cells, buttons, pills, tabs, selects, team plates, kit swatches, shirt-number blocks, badges, bars and on-footage chips (0px). Round forms are reserved for things on the pitch and the marks that stand for them: player discs and footage ellipses, rings, the ball, the round team marks in lists and legends (8-10px), and the 14px chalk scrub thumb. On the live pitch keepers are squares and referees chalk diamonds.

Corner arcs, the quarter circle at a corner flag, sit at the live pitch's four corners (chalk at 50%, radius 1.5m, minimum 5px), opening into the pitch. Icons are drawn inline in one stroke family: 1.75px, round caps and joins, `currentColor`.

## Components

**Buttons** are signage plates: square, condensed uppercase 12px/700, 7px 12px, 1px seam 2 border on turf 2, chalk ink; hover lifts the border to chalk. Disabled is 45% opacity with a not-allowed cursor. Icons inside are 13px with a 6px gap. (Export and Clear in the top bar, shown only when saved corrections are applied.)

**Pills** (speed, layer toggles, view switch, Overview range, Events filter) are transparent with a seam 2 border and chalk 2 ink, 6px 10px; hover chalk ink and chalk 2 border. Pressed (`aria-pressed="true"`) fills turf 2 with a chalk border and chalk ink. Groups sit 4-6px apart.

**Tabs** are borderless control-voice labels, 8px 10px, chalk 2, with a 2px transparent underline; hover chalk; selected chalk ink and a chalk underline. The tab row sits on a seam.

**Icon buttons** are 38px squares on turf 2 with a seam 2 border and a 16px stroke icon; the play button wears an amber border and amber glyph. The player panel's close is the same shape at 32px.

**Select** (clip picker): turf 2, seam 2 border, 13px/600, 4px 8px; hover border chalk 2.

**Possession timeline** (signature): a 12px turf 3 band over the scrub, filled only with blocks in the marker colour of the team that had the ball; each block is a button that seeks to the start of its span and brightens (1.2) on hover and focus. The scrub below is a 2px track filled chalk to the playhead and seam 2 beyond, with a 14px chalk thumb ringed 3px in turf 1.

**Live pitch** (signature, canvas): a top-down 105:68 pitch with corner arcs; each team's outfield shape as a hairline hull (marker colour at 65%, 10% fill), 2 s fading trails, player dots of radius max(4.5px, 0.75m) with keepers as squares, a 3px-out amber ring on the carrier and chalk ring on the selected player, others at 35% when someone is selected, a tag above each dot (shirt number, else kit initial and index: W7, G3), the amber offside line, chalk referee diamonds and the amber ball. Its head carries the legend (marker dots with the kit swatch beside each team's name, keeper square, referee diamond, ball) and an on-screen count; its footer three seam-split cells: on the ball, and each team's width x depth.

**Footage marks** (canvas): team ellipses at the feet, amber ring on the carrier, dashed press-orange ring on the presser with a press-ink distance chip, chalk ring on the selected player with a chalk "km/h · m" chip under his feet, name chips above (square turf plates at 90% with an optional marker-coloured number block), and the amber ball triangle.

**Overview**: a range row ("Up to now" / "Whole clip" pills and the time span), two team plates (turf 2, seam border, a round marker mark, the kit name, the kit swatch at the right), the possession bar (22px, marker-coloured segments with turf-ink percentages when a side holds 12% or more), then comparison rows on a `64px 1fr 128px 1fr 64px` grid: value, bar growing toward the centre, condensed stat name, bar, value; 4px bars on turf 3. A "This moment" key-value block follows under a seam. Missing values read as an en dash.

**Players table**: 13px data rows split by seams, condensed sortable column heads (with an arrow on the sorted one), the first cell a round marker mark and the tag; rows hover turf 2 and open the player.

**Events list**: time, round marker mark, kind (with a warn-red "offside"), who to whom, detail (length, metres forward, or xG); rows seek to 1 s before the event, and events still ahead of the playhead sit at 50% opacity.

**Player panel** (signature): a 34px marker-coloured shirt block with the tag, the condensed uppercase title and a chalk 2 subline, then an eight-cell stats grid (four across, seam-split: now, distance, ball share, time on the ball, sprints, top speed, touches, passes), a speed-over-time line chart (turf plate, seam grid at 0/10/20/30 km/h, a dashed chalk 3 guide at the 25.2 km/h sprint speed, 2px line in the marker colour broken where the player was off camera, chalk now line), a heat map (Gaussian density, sigma 3 m, drawn smooth and blurred, marker colour warming to chalk-white where the player spent most time, chalk dot at the last position) and an Export CSV button. It lives only in the Players tab; clicking the player again closes it. Speeds use 1 s steps, with top speed and sprints counted only when held over two steps, and are labelled estimates.

## Do's and Don'ts

### Do:
- **Do** separate every surface with a 1px chalk seam (rgba(242, 244, 238, 0.14)) and keep all boxes at 0px radius.
- **Do** set labels in Saira at 75% width, uppercase, 0.1em tracking, and figures at 105-110% width with tabular numbers.
- **Do** keep amber (#ffb547) for the ball, the carrier, the offside line and the listed live/focus chrome uses.
- **Do** use marker red (#ff4d63) and marker blue (#4f8cff) only to encode team membership, assigned by `markers()` so a red- or blue-leaning kit gets the matching marker.
- **Do** name teams by their measured kit colour ("White kit") with a square swatch of the real kit, and tag unnamed players by kit initial (W7, G3).
- **Do** keep the play in the left column and the analysis in the right; in pitch view, put the live pitch where the video was.
- **Do** draw the offside line on over 240 ms when possession changes, and show it static under reduced motion.
- **Do** show an en dash or a plain-words reason when a figure is unknown, and label speeds as estimates.
- **Do** draw icons inline at a 1.75px round stroke in `currentColor`.

### Don't:
- **Don't** put any card, panel or map on the footage; only marks drawn onto the play.
- **Don't** use drop shadows, backdrop blur, glass or gradient fills in the interface chrome.
- **Don't** round panel, button, input or chip corners; circles belong to pitch marks, team marks and the scrub thumb.
- **Don't** use marker colours or kit swatches for chrome, or amber for anything outside the Floodlight Rule.
- **Don't** call the teams "home" and "away" on screen.
- **Don't** label a value twice: each figure has one labelled home in the docked surfaces; the selected player's chip on the footage is its only echo.
- **Don't** add a second typeface; Saira's width axis carries every voice.
