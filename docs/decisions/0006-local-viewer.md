# Decision 6: Run the viewer locally; no public deploy

*2026-12-10. Replaces [Decision 4](0004-hosting-static-viewer.md).*

**Problem:** Decision 4 planned a public viewer on Vercel. Every clip that works well end to end is
broadcast footage (SoccerNet, DFL Bundesliga samples), which can't be redistributed, and data-only
mode alone does not show what the system does. No own or openly licensed footage with a usable wide
camera was available.

**Decision:**
- The viewer runs locally (`npm run dev`) against runs published with `footy publish`.
- Runs and video stay out of the repository (`viewer/public/runs/` is ignored).
- The project is shown through short screen recordings and the measured results in
  [docs/evaluation.md](../evaluation.md).

**Why:** It is the only option that shows the system on real broadcast footage without redistributing it.

**Trade-offs:** Visitors can't try the viewer without processing a clip themselves; the README documents
how. The viewer stays a static app reading JSON, so hosting it again is a configuration change if
suitable footage becomes available.
