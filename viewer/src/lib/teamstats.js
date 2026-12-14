// Team numbers for the Overview. Possession, time on camera and shape are running totals per
// moment; distance, high-intensity running and sprints come from the same per-player speed rules
// as the player panel (lib/speed.js), so the two always agree.
import { speedSeries, totals } from "./speed.js";

const cache = new WeakMap();

/** Each id's usual role (player, goalkeeper, referee) from the detector's labels over the clip. */
export function rolesOf(frames) {
  const n = new Map();
  for (const f of frames) for (const d of f.detections) {
    const c = n.get(d.id) || { goalkeeper: 0, referee: 0, all: 0 };
    c.all += 1; if (d.role in c) c[d.role] += 1; n.set(d.id, c);
  }
  const out = new Map();
  for (const [id, c] of n) out.set(id, c.referee / c.all > 0.5 ? "referee" : c.goalkeeper / c.all >= 0.25 ? "goalkeeper" : "player");
  return out;
}

/** Per-moment running totals for both teams. */
export function precompute(run) {
  if (cache.has(run)) return cache.get(run);
  const an = run.analytics, N = an.length;
  const roles = rolesOf(run.frames);
  const sideOf = (id) => run.playersById.get(id)?.side;
  const blank = () => ({ secs: new Float64Array(N), width: new Float64Array(N), depth: new Float64Array(N),
    shaped: new Float64Array(N), onScreen: new Int16Array(N), poss: new Float64Array(N) });
  const T = { home: blank(), away: blank() };
  for (let k = 0; k < N; k++) {
    const r = an[k];
    const dt = k + 1 < N ? an[k + 1].t - r.t : (k > 0 ? r.t - an[k - 1].t : 0.08);
    if (r.poss === "home" || r.poss === "away") T[r.poss].poss[k] += dt;
    const out = { home: [], away: [] };
    for (const [key, p] of Object.entries(r.pos || {})) {
      const id = Number(key), side = sideOf(id);
      if (side !== "home" && side !== "away") continue;
      T[side].onScreen[k] += 1;
      T[side].secs[k] += dt;
      if (roles.get(id) !== "goalkeeper") out[side].push(p);
    }
    for (const side of ["home", "away"]) {
      const pts = out[side];
      if (pts.length >= 3) {
        const xs = pts.map((q) => q[0]), ys = pts.map((q) => q[1]);
        T[side].width[k] = Math.max(...ys) - Math.min(...ys);
        T[side].depth[k] = Math.max(...xs) - Math.min(...xs);
        T[side].shaped[k] = 1;
      }
    }
  }
  for (const side of ["home", "away"]) {           // running totals
    const t = T[side];
    for (const key of ["secs", "width", "depth", "shaped", "poss"]) {
      for (let k = 1; k < N; k++) t[key][k] += t[key][k - 1];
    }
  }
  const out = { T, roles };
  cache.set(run, out);
  return out;
}

/** Team numbers over moments [k0 .. k1] (indices into run.analytics). */
export function summarise(run, k0, k1) {
  const { T } = precompute(run);
  const span = (arr) => (k1 < 0 ? 0 : arr[k1] - (k0 > 0 ? arr[k0 - 1] : 0));
  const tEnd = run.analytics[k1]?.t ?? 0;
  const ev = run.events.filter((e) => e.t >= (run.analytics[k0]?.t ?? 0) && e.t <= tEnd);
  const out = {};
  for (const side of ["home", "away"]) {
    const t = T[side];
    const run_ = { dist: 0, high: 0, sprints: 0 };
    for (const pl of run.manifest.players) {
      if (pl.side !== side) continue;
      const x = totals(speedSeries(run, pl.id), tEnd);
      run_.dist += x.dist; run_.high += x.high; run_.sprints += x.sprints;
    }
    const dist = run_.dist, secs = span(t.secs), shaped = span(t.shaped);
    const shots = ev.filter((e) => e.type === "shot" && e.team === side);
    out[side] = {
      possS: span(t.poss),
      distKm: dist / 1000,
      perMin: secs > 0 ? dist / (secs / 60) : null,
      highM: run_.high,
      sprints: run_.sprints,
      passes: ev.filter((e) => e.type === "pass" && e.team === side).length,
      offside: ev.filter((e) => e.type === "pass" && e.team === side && e.offside === true).length,
      turnovers: ev.filter((e) => e.type === "turnover" && e.team === side).length,
      shots: shots.length,
      xg: shots.reduce((s, e) => s + (e.xg || 0), 0),
      width: shaped > 0 ? span(t.width) / shaped : null,
      depth: shaped > 0 ? span(t.depth) / shaped : null,
      onScreen: k1 >= 0 ? t.onScreen[k1] : 0,
    };
  }
  const total = out.home.possS + out.away.possS;
  out.homePoss = total > 0 ? out.home.possS / total : null;
  return out;
}

/** Ball share: of the time a player's team had the ball at someone's feet (up to tEnd), how much was him. */
export function ballShare(run, id, tEnd = Infinity) {
  const side = run.playersById.get(id)?.side;
  let mine = 0, team = 0;
  const an = run.analytics;
  for (let k = 0; k < an.length && an[k].t <= tEnd; k++) {
    const c = an[k].carrier;
    if (c == null || run.playersById.get(c)?.side !== side) continue;
    const dt = (k + 1 < an.length ? an[k + 1].t : an[k].t + 0.08) - an[k].t;
    team += dt;
    if (c === id) mine += dt;
  }
  return { mine, team, share: team > 0 ? mine / team : null };
}
