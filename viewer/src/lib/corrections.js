// Analyst corrections: fix an identity once, apply it everywhere.
//
// Format (also read by `footy correct <run> corrections.json`):
// {
//   "version": 1, "run": "<name>",
//   "players":  { "<id>": { "name": "R. Jiménez", "number": 9, "side": "home" } },
//   "merges":   { "<fromId>": <toId> },      // "these two are the same player"
//   "referees": [<id>, ...]                   // "this is the referee, not a player"
// }

const KEY = (run) => `footylytics.corrections.${run}`;

export function emptyCorrections(run) {
  return { version: 1, run, players: {}, merges: {}, referees: [] };
}

export function loadCorrections(run) {
  try {
    const raw = localStorage.getItem(KEY(run));
    return raw ? { ...emptyCorrections(run), ...JSON.parse(raw) } : emptyCorrections(run);
  } catch {
    return emptyCorrections(run);
  }
}

export function saveCorrections(c) {
  localStorage.setItem(KEY(c.run), JSON.stringify(c));
}

export function countCorrections(c) {
  return Object.keys(c.players).length + Object.keys(c.merges).length + c.referees.length;
}

/** Final id after following merges (guards against cycles). */
export function resolveId(c, id) {
  let cur = id;
  const seen = new Set();
  while (c.merges[cur] !== undefined && !seen.has(cur)) {
    seen.add(cur);
    cur = c.merges[cur];
  }
  return cur;
}

/** Apply corrections to a loaded run, returning a corrected copy (the originals are untouched). */
export function applyCorrections(run, c) {
  const id = (x) => (x === null || x === undefined ? x : resolveId(c, x));
  const refs = new Set(c.referees.map((r) => resolveId(c, r)));
  const fixDet = (d) => {
    const nid = id(d.id);
    return refs.has(nid) ? { ...d, id: nid, role: "referee", side: null } : { ...d, id: nid };
  };
  const frames = run.frames.map((f) => {
    const seen = new Set();
    const dets = [];
    for (const d of f.detections.map(fixDet)) {   // a merge can put two boxes on one id: keep the first
      if (seen.has(d.id)) continue;
      seen.add(d.id);
      dets.push(d);
    }
    return { ...f, detections: dets };
  });
  const analytics = run.analytics.map((r) => {
    const pos = {};
    for (const [k, v] of Object.entries(r.pos || {})) {
      const nid = id(Number(k));
      if (!refs.has(nid) && pos[nid] === undefined) pos[nid] = v;
    }
    return {
      ...r,
      pos,
      carrier: id(r.carrier),
      beyond: (r.beyond || []).map(id),
      pressure: r.pressure ? { ...r.pressure, id: id(r.pressure.id) } : r.pressure,
      options: (r.options || []).map((o) => ({ ...o, to: id(o.to) })),
    };
  });
  const events = run.events.map((e) => ({ ...e, from_id: id(e.from_id), to_id: id(e.to_id) }));
  const byId = new Map();
  for (const p of run.manifest.players) {
    const nid = id(p.id);
    if (refs.has(nid)) continue;
    const prev = byId.get(nid);
    byId.set(nid, { ...p, ...(prev?.number != null ? { number: prev.number, name: prev.name } : {}), id: nid });
  }
  for (const [k, v] of Object.entries(c.players)) {
    const nid = id(Number(k));
    byId.set(nid, { ...(byId.get(nid) || { id: nid, side: v.side ?? null }), ...v, id: nid, corrected: true });
  }
  const players = [...byId.values()];
  return { ...run, frames, analytics, events, manifest: { ...run.manifest, players }, playersById: new Map(players.map((p) => [p.id, p])) };
}

export function downloadCorrections(c) {
  const blob = new Blob([JSON.stringify(c, null, 2)], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `corrections.${c.run}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
}
