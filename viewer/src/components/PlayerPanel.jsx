import { useMemo, useState } from "react";
import { Close } from "./icons.jsx";

const STEP_S = 0.5;     // measure movement on a path sampled every half second: calibration wobbles a
                        // couple of metres frame to frame, and summing that wobble invents movement
const TELEPORT = 11;    // m/s: faster than any sprint, so it's a tracking jump, not running

function stats(run, id) {
  let frames = 0, dist = 0, last = null;
  const speeds = [];
  for (const r of run.analytics) {
    const p = r.pos?.[id];
    if (!p) { last = null; continue; }
    frames += 1;
    if (!last) { last = { p, t: r.t }; continue; }
    const dt = r.t - last.t;
    if (dt < STEP_S) continue;
    if (dt > 2 * STEP_S) { last = { p, t: r.t }; continue; }   // gap: restart the path
    const step = Math.hypot(p[0] - last.p[0], p[1] - last.p[1]);
    if (step / dt <= TELEPORT) { dist += step; speeds.push(step / dt); }
    last = { p, t: r.t };
  }
  const dt = run.analytics.length > 1 ? (run.analytics.at(-1).t - run.analytics[0].t) / (run.analytics.length - 1) : 0.08;
  const made = run.events.filter((e) => e.type === "pass" && e.from_id === id).length;
  const got = run.events.filter((e) => e.type === "pass" && e.to_id === id);
  speeds.sort((x, y) => x - y);
  const top = speeds.length ? speeds[Math.floor(0.9 * (speeds.length - 1))] : 0;
  return { seconds: frames * dt, dist, top, made, received: got.length,
    offside: got.filter((e) => e.offside === true).length };
}

/** Player panel with the correction tool: rename, renumber, change team, merge, mark as referee. */
export default function PlayerPanel({ run, id, corrections, onChange, onClose }) {
  const p = run.playersById.get(id) || { id, side: null };
  const s = useMemo(() => stats(run, id), [run, id]);
  const [name, setName] = useState(p.name || "");
  const [number, setNumber] = useState(p.number ?? "");
  const [side, setSide] = useState(p.side || "home");
  const [mergeInto, setMergeInto] = useState("");
  const teammates = run.manifest.players
    .filter((q) => q.id !== id && q.side === side)
    .sort((a, b) => (a.number ?? 999) - (b.number ?? 999));

  const save = () => {
    const next = structuredClone(corrections);
    next.players[id] = { name: name.trim() || null, number: number === "" ? null : Number(number), side };
    onChange(next);
  };
  const merge = () => {
    if (!mergeInto) return;
    const next = structuredClone(corrections);
    next.merges[id] = Number(mergeInto);
    onChange(next);
    onClose();
  };
  const referee = () => {
    const next = structuredClone(corrections);
    if (!next.referees.includes(id)) next.referees.push(id);
    onChange(next);
    onClose();
  };
  const undo = () => {
    const next = structuredClone(corrections);
    delete next.players[id];
    onChange(next);
  };

  const colour = p.side === "home" ? "var(--home)" : p.side === "away" ? "var(--away)" : "var(--turf-3)";
  return (
    <aside className="panel" aria-label="Player panel">
      <header>
        <div className="num" style={{ "--team": colour }}>{p.number ?? "?"}</div>
        <div>
          <h3>{p.name || `Player ${id}`}</h3>
          <div className="sub">{p.side === "home" ? "Home" : p.side === "away" ? "Away" : "No team"} · identity {id}{p.corrected ? " · corrected" : ""}</div>
        </div>
        <button className="iconbtn close" onClick={onClose} aria-label="Close player panel"><Close /></button>
      </header>

      <div className="kv">
        <span>On screen</span><span>{s.seconds.toFixed(1)} s</span>
        <span>Distance covered</span><span>{Math.round(s.dist)} m</span>
        <span>Top speed (90th pct)</span><span>{(s.top * 3.6).toFixed(0)} km/h</span>
        <span>Passes made · received</span><span>{s.made} · {s.received}</span>
        <span>Received in offside position</span><span>{s.offside}</span>
      </div>

      <div className="section">
        <h4>Correct this player</h4>
        <div className="field">
          <label htmlFor="pname">Name</label>
          <input id="pname" value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. E. Puch" />
        </div>
        <div className="row">
          <div className="field" style={{ flex: 1 }}>
            <label htmlFor="pnum">Shirt number</label>
            <input id="pnum" inputMode="numeric" value={number} onChange={(e) => setNumber(e.target.value.replace(/\D/g, "").slice(0, 2))} />
          </div>
          <div className="field" style={{ flex: 1 }}>
            <label htmlFor="pside">Team</label>
            <select id="pside" value={side} onChange={(e) => setSide(e.target.value)}>
              <option value="home">Home</option>
              <option value="away">Away</option>
            </select>
          </div>
        </div>
        <div className="row">
          <button className="btn primary" onClick={save}>Save for every frame</button>
          {corrections.players[id] && <button className="btn" onClick={undo}>Undo</button>}
        </div>
      </div>

      <div className="section">
        <h4>Same player as…</h4>
        <div className="field">
          <label htmlFor="pmerge">Merge this identity into</label>
          <select id="pmerge" value={mergeInto} onChange={(e) => setMergeInto(e.target.value)}>
            <option value="">Choose a teammate</option>
            {teammates.map((q) => (
              <option key={q.id} value={q.id}>{q.number != null ? `#${q.number} ` : ""}{q.name || `Player ${q.id}`}</option>
            ))}
          </select>
        </div>
        <div className="row">
          <button className="btn" onClick={merge} disabled={!mergeInto}>Merge identities</button>
        </div>
      </div>

      <div className="section">
        <h4>Not a player?</h4>
        <p className="note">Removes this identity from teams, passes and space control.</p>
        <div className="row">
          <button className="btn danger" onClick={referee}>Mark as referee</button>
        </div>
        <p className="note">Fixes apply to the whole clip and are saved in this browser. Export them to apply with <code>footy correct</code>.</p>
      </div>
    </aside>
  );
}
