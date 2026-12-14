// Running numbers for players, shared by the Overview and the player panel so they always agree.
//
// Positions come from tracking and wobble by a metre or two (more on the far side of a wide
// camera), so speed is measured over 1-second steps, and "top speed" and sprints need the speed
// held for two steps in a row. Measured on the Bundesliga clips: half-second steps with the single
// highest reading put the typical player's top speed at 32 km/h (noise); this gives about 18 km/h,
// fastest 25 km/h. There's no ground truth for speed here, so these are labelled estimates.

export const STEP_S = 1.0;          // seconds between path samples
export const TELEPORT = 11;         // m/s: faster than anyone runs, so it's a tracking jump
export const HIGH_INTENSITY = 5.5;  // m/s = 19.8 km/h
export const SPRINT = 7.0;          // m/s = 25.2 km/h, held for two steps

const cache = new WeakMap();

/** A player's path sampled every STEP_S: [{ t, v (m/s), step (m), p }], with breaks where he was off camera. */
export function speedSeries(run, id) {
  let byId = cache.get(run);
  if (!byId) { byId = new Map(); cache.set(run, byId); }
  if (byId.has(id)) return byId.get(id);
  const out = [];
  let last = null;
  for (const r of run.analytics) {
    const p = r.pos?.[id];
    if (!p) continue;
    if (!last || r.t - last.t > 2 * STEP_S) { last = { p, t: r.t }; out.push({ t: r.t, v: null, step: 0, p, gap: true }); continue; }
    if (r.t - last.t < STEP_S) continue;
    const step = Math.hypot(p[0] - last.p[0], p[1] - last.p[1]), v = step / (r.t - last.t);
    last = { p, t: r.t };
    if (v > TELEPORT) { out.push({ t: r.t, v: null, step: 0, p, gap: true }); continue; }
    out.push({ t: r.t, v, step, p, gap: false });
  }
  byId.set(id, out);
  return out;
}

/** Totals from a series up to time tEnd: distance, high-intensity distance, sprints, sustained top speed. */
export function totals(series, tEnd = Infinity) {
  let dist = 0, high = 0, sprints = 0, top = 0, inSprint = false, prev = null, now = null;
  for (const s of series) {
    if (s.t > tEnd) break;
    if (s.v == null) { prev = null; inSprint = false; continue; }
    dist += s.step;
    if (s.v > HIGH_INTENSITY) high += s.step;
    if (prev != null) {
      const held = Math.min(prev, s.v);            // speed held over two steps in a row
      top = Math.max(top, held);
      if (held > SPRINT && !inSprint) { sprints += 1; inSprint = true; }
      if (held <= SPRINT) inSprint = false;
    }
    prev = s.v;
    now = tEnd - s.t <= 1.5 * STEP_S ? s.v : null;
  }
  return { dist, high, sprints, top, now };
}
