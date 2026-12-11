# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary audience for the viewer (confirmed): recruiters and hiring managers** looking at Danny's product-management portfolio. They open the deployed viewer for a minute or two, usually from a link on a resume or LinkedIn. They are not football analysts. They need to grasp within seconds that real match footage became structured tactical data, and that the project shows end-to-end product ownership.
- **Secondary audience: the product's intended users** (PRD personas): grassroots, academy and semi-pro coaches, and video analysts reviewing a match after it's played, usually on a laptop. They use it to see who had the ball, how open each pass was, where the offside line sat, and to correct player identities.

## Product Purpose

Footylytics turns broadcast football video into tactical data: player positions, identities kept through camera cuts, the offside line, pressure on the ball, pass options with completion probabilities, space control, events and xG. The viewer plays a processed clip with that analysis drawn onto it. Success for the viewer means a recruiter understands what was built from one look, and a coach can review a moment and fix a wrong identity without help.

## Positioning

Tactical data from ordinary broadcast footage, with no tracking-data budget. Every number is measured against ground truth and reported honestly, including where it falls short (PRD targets and roadmap logs). Analyst correction is a first-class product answer to model limits, not a hidden workaround.

## Operating Context

- **Processing:** runs offline on a laptop (`footy process`). Runs are published to a static viewer (`footy publish`), and corrections are applied back with `footy correct`.
- **Footage licensing:** decides what is shown. Licensed or own footage plays with video. Everything else plays in data-only mode on a top-down pitch (ADR 0002).
- **Deployment:** the public demo is a static viewer on Vercel. Recruiters reach it from a resume, LinkedIn or the case study.

## Capabilities and Constraints

- **Must keep (confirmed):**
  - the video, always visible and not obscured;
  - every statistic currently shown (pressure on ball, defenders goal-side, back line from goal, block width × depth, metres gained, carrier speed, passes and offside count, xG, space share);
  - the tactical (Voronoi) view;
  - the on-the-ball card with pass options;
  - the event timeline;
  - the analyst correction tool;
  - data-only mode;
  - layer toggles (offside line, pass options, names).
- **Layout constraint (confirmed):** the tactical view and live statistics must stay visible while the video plays but must not take up a third of the video. The player on the ball must never be hidden behind panels.
- **Model limits shown honestly:** detection and tracking errors exist and are logged in `docs/roadmap.md`. The viewer shows uncertainty (for example "camera view too uncertain") rather than inventing numbers.
- **Stack:** Vite + React in `viewer/`, canvas overlays, static JSON per run.

## Brand Commitments

- **Name:** Footylytics. The earlier World Cup site's "Liquid Glass Arena" style does **not** apply (confirmed).
- **Reference screenshot:** a broadcast analytics package. It is a craft-level reference for density and on-footage annotation, not a look to copy exactly (confirmed: "not EXACTLY like the screenshot").

## Evidence on Hand

- Ten held-out SoccerNet clips with full evaluation (`eval/`, `docs/roadmap.md`): position error, IDF1, jersey naming, offside line, possession and cut detection, all measured.
- No lineups exist for the SoccerNet clips, so player names appear only through corrections. Don't fabricate names.
- No publishable broadcast video yet. The public demo needs own or openly licensed footage.

## Product Principles

1. **Footage first.** Analysis annotates the play and never hides it.
2. **Honest numbers.** Every figure is measured. Uncertainty is shown, not smoothed over.
3. **Correctable.** The analyst can fix what the model gets wrong, once, everywhere.
4. **Legible in seconds.** A non-specialist understands what they are looking at without a tutorial.

## Accessibility & Inclusion

No specific standard set. Keep WCAG AA contrast for text and keyboard operation (space, arrows, Esc).
