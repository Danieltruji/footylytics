# Decision 4: Static viewer on Vercel, processing offline

*2026-12-08. Replaced by [Decision 6](0006-local-viewer.md) on 2026-12-10.*

**Problem:** Processing needs a GPU-class machine (an M4 laptop is enough offline). Cloud GPU
processing would add cost, a queue and one to two weeks of work.

**Decision:**
- Process locally with `footy process`.
- Publish runs as static JSON (plus licensed video) with `footy publish`.
- Deploy the Vite viewer to Vercel, with no backend.

**Why:** Zero running cost and a fast viewer, and the pipeline stays a pure function from a clip (and a
lineup) to a run folder, so a job queue could wrap it later.

**Trade-offs:** Visitors can't upload their own clips.
