// Loading a published run and looking things up by time.

export async function loadIndex() {
  const r = await fetch("/runs/index.json");
  if (!r.ok) throw new Error("No runs published yet. Run: footy publish runs/<name>");
  return r.json();
}

export async function loadRun(name) {
  const get = async (f) => {
    const r = await fetch(`/runs/${name}/${f}`);
    if (!r.ok) throw new Error(`${name}/${f} is missing (${r.status})`);
    return r.json();
  };
  const [manifest, frames, analytics, events] = await Promise.all(
    ["manifest.json", "frames.json", "analytics.json", "events.json"].map(get),
  );
  frames.sort((a, b) => a.t - b.t);
  analytics.sort((a, b) => a.t - b.t);
  return { name, manifest, frames, analytics, events, playersById: new Map(manifest.players.map((p) => [p.id, p])) };
}

/** Index of the last item with item.t <= t (binary search); -1 before the first. */
export function indexAt(items, t) {
  let lo = 0, hi = items.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (items[mid].t <= t) { ans = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return ans;
}

/** Detections at time t, with boxes interpolated between the two processed frames around t. */
export function detectionsAt(frames, t) {
  const k = indexAt(frames, t);
  if (k < 0) return { frame: frames[0], dets: frames[0]?.detections ?? [] };
  const a = frames[k], b = frames[k + 1];
  if (!b || b.shot !== a.shot) return { frame: a, dets: a.detections };
  const w = Math.min(1, Math.max(0, (t - a.t) / (b.t - a.t || 1)));
  const next = new Map(b.detections.map((d) => [d.id, d]));
  const dets = a.detections.map((d) => {
    const n = next.get(d.id);
    if (!n) return d;
    const box = d.box.map((v, i) => v + (n.box[i] - v) * w);
    return { ...d, box };
  });
  return { frame: a, dets };
}

export function analyticsAt(analytics, t) {
  const k = indexAt(analytics, t);
  return k < 0 ? null : analytics[k];
}

/** The ball to draw: the analysis's cleaned ball (false detections removed) when the run has it, else the raw track. */
export function ballAt(a, frame) {
  return a && "ball" in a ? a.ball : frame?.ball ?? null;
}

/** The most recent event of a type at or before t. */
export function lastEvent(events, t, type) {
  let e = null;
  for (const x of events) if (x.t <= t && (!type || x.type === type)) e = x;
  return e;
}
