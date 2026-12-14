# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary audience for the viewer (confirmed): recruiters and hiring managers** looking at Danny's product-management portfolio. They open the deployed viewer for a minute or two, usually from a link on a resume or LinkedIn. They are not football analysts. They need to grasp within seconds that real match footage became structured tactical data, and that the project shows end-to-end product ownership.
- **Secondary audience: the product's intended users** (PRD personas): grassroots, academy and semi-pro coaches, and video analysts reviewing a match after it's played, usually on a laptop. They use it to see who had the ball, how open each pass was, where the offside line sat, and to correct player identities.

## Product Purpose

Footylytics turns broadcast football video into tactical data: player positions, identities kept through camera cuts, the offside line, pressure on the ball, team shapes, possession, passes and other events, running numbers and xG. The viewer plays a processed clip with that analysis drawn onto it, beside a live top-down pitch and team and player statistics. Success for the viewer means a recruiter understands what was built from one look, and a coach can review a moment, a team and a player without help.

## Positioning

Tactical data from ordinary broadcast footage, with no tracking-data budget. Every number is measured against ground truth and reported honestly, including where it falls short (PRD targets and roadmap logs). Where a model is too unreliable to show (pass predictions measured at about half right), it stays in the data and off the screen.

## Operating Context

- **Processing:** runs offline on a laptop (`footy process`). Runs are published to a static viewer (`footy publish`), and corrections are applied back with `footy correct`.
- **Footage licensing:** decides what is shown. Licensed or own footage plays with video. Everything else plays in data-only mode on a top-down pitch (ADR 0002).
- **Showcase (decided 2026-12-10):** no hosted deploy. Screen recordings of the viewer running locally go on the GitHub repo, which Danny links from his resume and profile. Footage terms are checked before any recording is posted.

## Capabilities and Constraints

- **Must keep (confirmed):**
  - the video, always visible and not obscured;
  - the live pitch (both teams, keepers, referee, ball, team shapes, trails) under the video;
  - a possession-only timeline;
  - the Overview (team against team), Players and Events tabs, and the player stats panel (speed over time, heat map, running and passing numbers);
  - pressure on the ball, offside line and count, xG;
  - data-only mode and pitch view;
  - layer toggles (offside line, pressure, names).
- **Removed by Danny's decisions (2026-12-13):** on-screen pass options and percentages (kept in the data); the correction tool on screen (`footy correct` still applies saved corrections); pass, turnover and shot marks on the timeline; "home" and "away" labels (teams go by measured kit colour); the Voronoi space map; momentum.
- **Layout constraint (confirmed):** nothing covers the footage; analysis sits beside and below it. The player on the ball is never hidden behind panels.
- **Platform focus (confirmed):** a web, desktop-first viewer; phones are not a target.
- **Model limits shown honestly:** detection and tracking errors exist and are logged in `docs/roadmap.md`. The viewer shows uncertainty (for example "camera view too uncertain") rather than inventing numbers.
- **Stack:** Vite + React in `viewer/`, canvas overlays, static JSON per run.

## Brand Commitments

- **Name:** Footylytics. The earlier World Cup site's "Liquid Glass Arena" style does **not** apply (confirmed).
- **Reference screenshot:** a broadcast analytics package. It is a craft-level reference for density and on-footage annotation, not a look to copy exactly (confirmed: "not EXACTLY like the screenshot").

## Evidence on Hand

- Ten held-out SoccerNet clips with full evaluation (`eval/`, `docs/roadmap.md`): position error, IDF1, jersey naming, offside line, possession and cut detection, all measured.
- No lineups exist for these clips, so players go by shirt number when read, else a kit tag (W7, G3). Don't fabricate names.
- No publishable broadcast video yet. The public demo needs own or openly licensed footage.

## Product Principles

1. **Footage first.** Analysis annotates the play and never hides it.
2. **Honest numbers.** Every figure is measured. Uncertainty is shown, not smoothed over.
3. **Unreliable stays off screen.** A model that isn't trustworthy enough to label every moment (pass predictions) is kept in the data, not shown.
4. **Legible in seconds.** A non-specialist understands what they are looking at without a tutorial.

## Accessibility & Inclusion

No specific standard set. Keep WCAG AA contrast for text and keyboard operation (space, arrows, Esc).
