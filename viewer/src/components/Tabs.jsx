import { useMemo, useState } from "react";
import { markers, nameOf, tagOf, teamName } from "../lib/labels.js";
import { speedSeries, totals } from "../lib/speed.js";
import { ballShare } from "../lib/teamstats.js";

const KMH = 3.6;
const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}.${Math.floor((s % 1) * 10)}`;

const COLS = [
  { key: "share", label: "Ball %", unit: "% of team's time on the ball", fmt: (v) => (v == null ? "–" : Math.round(100 * v)) },
  { key: "dist", label: "Dist", unit: "m", fmt: (v) => Math.round(v) },
  { key: "top", label: "Top", unit: "km/h", fmt: (v) => (v ? (v * KMH).toFixed(1) : "–") },
  { key: "sprints", label: "Spr", unit: "", fmt: (v) => v },
  { key: "touches", label: "Tch", unit: "", fmt: (v) => v },
  { key: "made", label: "Pass", unit: "", fmt: (v) => v },
  { key: "received", label: "Recv", unit: "", fmt: (v) => v },
];

/** Everyone tracked in the clip so far, both kits, sortable; a row opens that player below. */
export function PlayersTab({ run, t, selectedId, onPick, homeName, awayName, children }) {
  const [sort, setSort] = useState({ key: "dist", desc: true });
  const [team, setTeam] = useState("all");
  const step = run.analytics.length > 1 ? (run.analytics.at(-1).t - run.analytics[0].t) / (run.analytics.length - 1) : 0.08;
  const bucket = Math.floor(t * 2);                     // refresh twice a second while playing
  const rows = useMemo(() => {
    const tt = bucket / 2;
    const ev = run.events.filter((e) => e.t <= tt);
    return run.manifest.players.filter((p) => p.side === "home" || p.side === "away").map((p) => {
      let secs = 0, touches = 0, had = false;
      for (const r of run.analytics) {
        if (r.t > tt) break;
        if (r.pos?.[p.id]) secs += step;
        const has = r.carrier === p.id;
        if (has && !had) touches += 1;
        had = has;
      }
      const x = totals(speedSeries(run, p.id), tt);
      const b = ballShare(run, p.id, tt);
      return { id: p.id, side: p.side, secs, share: b.share, dist: x.dist, top: x.top, sprints: x.sprints, touches,
        made: ev.filter((e) => e.type === "pass" && e.from_id === p.id).length,
        received: ev.filter((e) => e.type === "pass" && e.to_id === p.id).length };
    }).filter((r) => r.secs > 0);
  }, [run, bucket, step]);
  const shown = rows.filter((r) => team === "all" || r.side === team);
  const val = (r) => r[sort.key] ?? -1;            // players never on the ball sort below everyone
  const sorted = [...shown].sort((a, b) => (sort.desc ? val(b) - val(a) : val(a) - val(b)));
  const mk = markers(run);
  const head = (c) => (
    <th key={c.key} aria-sort={sort.key === c.key ? (sort.desc ? "descending" : "ascending") : "none"}>
      <button onClick={() => setSort((s) => ({ key: c.key, desc: s.key === c.key ? !s.desc : true }))}
        title={c.unit ? `${c.label} (${c.unit})` : c.label}>
        {c.label}{sort.key === c.key ? (sort.desc ? " ↓" : " ↑") : ""}
      </button>
    </th>
  );
  if (children) {          // one player open: his breakdown in place of the table
    return (
      <div className="tabbody">
        <div className="ovbar">
          <button className="pill" onClick={() => onPick(selectedId)}>← All players</button>
          <span className="note pad0">Click the player again, or press Esc, to close</span>
        </div>
        {children}
      </div>
    );
  }
  const counts = { all: rows.length, home: rows.filter((r) => r.side === "home").length, away: rows.filter((r) => r.side === "away").length };
  return (
    <div className="tabbody">
      <div className="ovbar">
        <div className="seg" role="group" aria-label="Show team">
          {[["all", "All"], ["home", homeName], ["away", awayName]].map(([k, label]) => (
            <button key={k} className="pill" aria-pressed={team === k} onClick={() => setTeam(k)}>
              {k !== "all" && <i className="mark" style={{ background: mk[k].hex }} />}{label} {counts[k]}
            </button>
          ))}
        </div>
      </div>
      <p className="note pad0">Click a column to sort, a row to open the player</p>
      <table className="ptable">
        <thead><tr><th>Player</th>{COLS.map(head)}</tr></thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.id} className={r.id === selectedId ? "sel" : ""} onClick={() => onPick(r.id)}
              tabIndex={0} onKeyDown={(e) => { if (e.key === "Enter") onPick(r.id); }}>
              <td><i className="mark" style={{ background: mk[r.side].hex }} />{tagOf(run, r.id)}
                {run.playersById.get(r.id)?.name ? <span className="kitname"> {run.playersById.get(r.id).name}</span> : null}</td>
              {COLS.map((c) => <td key={c.key}>{c.fmt(r[c.key])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="note pad0">Ball %: share of his team's time on the ball. Top: fastest speed held for 2 s. Spr: sprints. Tch: touches. Pass / Recv: passes made / received.</p>
    </div>
  );
}

const KIND = { pass: "Pass", turnover: "Lost ball", shot: "Shot" };

/** Every detected pass, turnover and shot in order; a row jumps the video to just before it. */
export function EventsTab({ run, t, onSeek }) {
  const [kind, setKind] = useState("all");
  const mk = markers(run);
  const list = run.events.filter((e) => kind === "all" || e.type === kind);
  const counts = { all: run.events.length, pass: 0, turnover: 0, shot: 0 };
  for (const e of run.events) counts[e.type] = (counts[e.type] || 0) + 1;
  return (
    <div className="tabbody">
      <div className="seg" role="group" aria-label="Show">
        {["all", "pass", "turnover", "shot"].map((k) => (
          <button key={k} className="pill" aria-pressed={kind === k} onClick={() => setKind(k)}>
            {k === "all" ? "All" : KIND[k]} {counts[k] || 0}
          </button>
        ))}
      </div>
      {list.length === 0 ? <p className="empty">No {kind === "all" ? "events" : KIND[kind].toLowerCase() + "s"} detected in this clip.</p> : (
        <ol className="evlist">
          {list.map((e, i) => {
            const past = e.t <= t;
            const who = e.from_id != null ? nameOf(run, e.from_id) : "–";
            const to = e.to_id != null ? nameOf(run, e.to_id) : null;
            const detail = e.type === "shot" ? (e.xg != null ? `xG ${e.xg.toFixed(2)}` : "")
              : [e.length_m != null ? `${Math.round(e.length_m)} m` : null, e.forward_m != null ? `${e.forward_m >= 0 ? "+" : ""}${Math.round(e.forward_m)} m forward` : null].filter(Boolean).join(" · ");
            return (
              <li key={i} className={past ? "past" : "future"}>
                <button onClick={() => onSeek(Math.max(0, e.t - 1))} aria-label={`${KIND[e.type]} at ${clock(e.t)}, jump there`}>
                  <span className="when">{clock(e.t)}</span>
                  <i className="mark" style={{ background: e.team ? mk[e.team].hex : "var(--chalk-3)" }} />
                  <span className="what">{KIND[e.type]}{e.type === "pass" && e.offside === true ? <em className="off"> · offside</em> : null}</span>
                  <span className="who">{who}{to ? ` → ${to}` : ""}</span>
                  <span className="det">{detail}</span>
                </button>
              </li>
            );
          })}
        </ol>
      )}
      <p className="note pad0">Detected from tracking, not hand-logged. "Lost ball" covers both misplaced passes and tackles. Teams: {teamName(run, "home")} and {teamName(run, "away")}.</p>
    </div>
  );
}
