# ADR 0004: Static viewer on Vercel, processing offline

**Status:** Accepted, 2026-12-08

**Context:** Processing needs a GPU-class machine (the M4 laptop is enough offline). Cloud GPU processing adds cost, a queue and about 1–2 weeks of work.

**Decision:**
- Process locally with `footy process`.
- Publish runs as static JSON (plus licensed video) with `footy publish`.
- Deploy the Vite viewer to Vercel. There is no backend.

**Consequences:** Zero running cost and a fast viewer, but visitors can't upload clips (a P2 item). The pipeline stays a pure function from a clip and a lineup to a run folder, so a queue can wrap it later.
