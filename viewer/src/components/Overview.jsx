import { useState } from "react";
import { analyticsAt, indexAt } from "../lib/data.js";
import { kitColour } from "../lib/labels.js";
import { summarise } from "../lib/teamstats.js";

const clock = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/** One comparison row: left value and bar, the stat in the middle, right bar and value. */
function Row({ label, h, a, fmt = (v) => v, unit = "" }) {
  const hv = h ?? 0, av = a ?? 0, max = Math.max(hv, av, 1e-9);
  const show = (v) => (v == null ? "–" : `${fmt(v)}${unit}`);
  return (
    <div className="cmp" role="row">
      <span className="v l" role="cell">{show(h)}</span>
      <span className="b l" aria-hidden="true"><i style={{ width: `${(100 * hv) / max}%` }} /></span>
      <span className="k" role="rowheader">{label}</span>
      <span className="b r" aria-hidden="true"><i style={{ width: `${(100 * av) / max}%` }} /></span>
      <span className="v r" role="cell">{show(a)}</span>
    </div>
  );
}

/** Both kits side by side: possession, running, passing, shape. */
export default function Overview({ run, t, duration, homeName, awayName }) {
  const [range, setRange] = useState("now");
  const k1 = range === "now" ? indexAt(run.analytics, t) : run.analytics.length - 1;
  const s = summarise(run, 0, k1);
  const a = analyticsAt(run.analytics, t);
  const end = range === "now" ? t : duration;
  const hp = s.home.possS + s.away.possS >= 2 ? s.homePoss : null;   // a share of under 2 s means nothing
  const r1 = (v) => v.toFixed(1), r0 = (v) => Math.round(v), km = (v) => v.toFixed(2);
  return (
    <div className="ov">
      <div className="ovbar">
        <span className="lab">Statistics for</span>
        <div className="seg" role="group" aria-label="Time range">
          <button className="pill" aria-pressed={range === "now"} onClick={() => setRange("now")}>Up to now</button>
          <button className="pill" aria-pressed={range === "all"} onClick={() => setRange("all")}>Whole clip</button>
        </div>
        <span className="range">{clock(0)}–{clock(end)}</span>
      </div>

      <div className="teams">
        <div className="team home"><i className="mark" /><span>{homeName}</span><i className="kit" style={{ background: kitColour(run, "home") }} /></div>
        <div className="team away"><i className="mark" /><span>{awayName}</span><i className="kit" style={{ background: kitColour(run, "away") }} /></div>
      </div>

      <div className="possession">
        <div className="lab">Possession <span className="hint">· from who is at the ball</span></div>
        {hp == null ? <p className="empty">Possession shows once a team has had the ball for a couple of seconds.</p> : (
          <>
            <div className="pbar" role="img" aria-label={`${homeName} ${Math.round(hp * 100)}%, ${awayName} ${Math.round((1 - hp) * 100)}%`}>
              <i className="home" style={{ width: `${hp * 100}%` }}>{hp >= 0.12 ? `${Math.round(hp * 100)}%` : ""}</i>
              <i className="away" style={{ width: `${(1 - hp) * 100}%` }}>{1 - hp >= 0.12 ? `${Math.round((1 - hp) * 100)}%` : ""}</i>
            </div>
          </>
        )}
      </div>

      <div className="cmps" role="table" aria-label={`${homeName} compared with ${awayName}`}>
        <Row label="Distance" h={s.home.distKm} a={s.away.distKm} fmt={km} unit=" km" />
        <Row label="Avg m/min" h={s.home.perMin} a={s.away.perMin} fmt={r0} />
        <Row label="High-intensity dist." h={s.home.highM} a={s.away.highM} fmt={r0} unit=" m" />
        <Row label="Sprints" h={s.home.sprints} a={s.away.sprints} />
        <Row label="Passes" h={s.home.passes} a={s.away.passes} />
        <Row label="Offside passes" h={s.home.offside} a={s.away.offside} />
        <Row label="Turnovers" h={s.home.turnovers} a={s.away.turnovers} />
        <Row label="Shots" h={s.home.shots} a={s.away.shots} />
        <Row label="xG" h={s.home.xg} a={s.away.xg} fmt={(v) => v.toFixed(2)} />
        <Row label="Width" h={s.home.width} a={s.away.width} fmt={r1} unit=" m" />
        <Row label="Depth" h={s.home.depth} a={s.away.depth} fmt={r1} unit=" m" />
        <Row label="Players on screen" h={s.home.onScreen} a={s.away.onScreen} />
      </div>

      <div className="now">
        <span className="lab">This moment</span>
        <div><span>Pressure on the ball</span><b>{a?.pressure ? `${a.pressure.dist} m` : "–"}</b></div>
        <div><span>Defenders goal-side</span><b>{a?.shape ? a.shape.goal_side : "–"}</b></div>
        <div><span>Back line from goal</span><b>{a?.shape ? `${Math.round(a.shape.line_from_goal)} m` : "–"}</b></div>
      </div>
      <p className="note pad0">Running numbers count players while they're on camera. Speeds come from tracked positions, so they're estimates.</p>
    </div>
  );
}
