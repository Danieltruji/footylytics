# Decision 2: Keep footage local; publish runs with a video flag

*2026-12-08*

**Problem:** Broadcast football video is copyrighted. Research datasets (SoccerNet) are for research
use, and their terms are unclear for public hosting. The project still needs something to show.

**Decision:**
- Develop and evaluate on SoccerNet GSR / Re-ID and the roboflow/sports sample clips, locally only.
  Raw clips are gitignored.
- Publish each run with a `has_video` flag in its manifest:
  - `true` only for own footage or footage with an open licence;
  - `false` for everything else, and the viewer then plays the data on a top-down pitch without video.
- A recorded demo may use a short, credited broadcast excerpt.

**Why:** It keeps every published artefact legally safe while still allowing development and evaluation
on the best available footage.

**Trade-offs:** A data-only run is less striking than broadcast video with overlays. Own footage with a
usable wide angle becomes the most valuable asset.
