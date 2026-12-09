# ADR 0002: Footage sources and data-only publishing

**Status:** Accepted, 2026-12-08

**Context:** Broadcast football video is copyrighted. Research datasets (SoccerNet) are for research use, and their data terms are unclear for public hosting. The product still needs a public demo.

**Decision:**
- Develop and evaluate on SoccerNet GSR / Re-ID and the roboflow/sports sample clip, locally only. Raw clips are gitignored.
- Publish each run with a `has_video` flag in its manifest:
  - `true` only for footage the owner shot or that has an open licence.
  - `false` for everything else. The viewer then runs in **data-only mode**: animated pitch, overlays, minimap, stats and timeline, but no video frames.
- The recorded demo video may use a short, credited broadcast excerpt (pending the open question in the PRD).

**Consequences:** The public demo is legally safe, at the cost of a less striking broadcast experience. Own footage becomes a priority asset.
