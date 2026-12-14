import { useEffect, useMemo, useRef } from "react";
import { indexAt } from "../lib/data.js";
import { PITCH, pitchLines } from "../lib/geom.js";
import { markers, nameOf, tagOf, teamName } from "../lib/labels.js";
import { HIGH_INTENSITY, SPRINT, speedSeries, totals } from "../lib/speed.js";
import { Close } from "./icons.jsx";

const KMH = 3.6;
const Y_MAX = 36;            // km/h at the top of the speed chart

/** Touches: the number of separate times the player has had the ball at his feet, up to t. */
function touchesUpTo(run, id, t) {
  let n = 0, had = false;
  for (const r of run.analytics) {
    if (r.t > t) break;
    const has = r.carrier === id;
    if (has && !had) n += 1;
    had = has;
  }
  return n;
}

/** Speed over time as one continuous line (broken only where the player was off camera). */
function SpeedChart({ series, t, duration, colour }) {
  const W = 520, H = 132, L = 30, R = 8, T = 8, B = 20;
  const x = (s) => L + ((W - L - R) * s) / Math.max(duration, 1e-6);
  const y = (kmh) => T + (H - T - B) * (1 - Math.min(kmh, Y_MAX) / Y_MAX);
  const paths = [];
  let cur = "";
  for (const s of series) {
    if (s.t > t) break;
    if (s.v == null) { if (cur) paths.push(cur); cur = ""; continue; }
    cur += `${cur ? "L" : "M"}${x(s.t).toFixed(1)},${y(s.v * KMH).toFixed(1)}`;
  }
  if (cur) paths.push(cur);
  const ticks = [];
  for (let s = 0; s <= duration + 1e-6; s += 5) ticks.push(s);
  return (
    <svg className="speedchart" viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Speed over time, km/h">
      {[0, 10, 20, 30].map((v) => (
        <g key={v}>
          <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} className="grid" />
          <text x={L - 6} y={y(v) + 3} className="ax" textAnchor="end">{v}</text>
        </g>
      ))}
      <line x1={L} x2={W - R} y1={y(HIGH_INTENSITY * KMH)} y2={y(HIGH_INTENSITY * KMH)} className="thr" />
      <line x1={L} x2={W - R} y1={y(SPRINT * KMH)} y2={y(SPRINT * KMH)} className="thr" />
      {ticks.map((s, i) => <text key={s} x={x(s)} y={H - 5} className="ax" textAnchor={i === ticks.length - 1 ? "end" : i === 0 ? "start" : "middle"}>{`0:${String(Math.round(s)).padStart(2, "0")}`}</text>)}
      {paths.map((d, i) => <path key={i} d={d} className="line" style={{ stroke: colour }} />)}
      <line x1={x(t)} x2={x(t)} y1={T} y2={H - B} className="now" />
    </svg>
  );
}

/** Where the player has been, up to t: a soft density on the pitch in his team's marker colour. */
function HeatMap({ run, id, t, rgb }) {
  const ref = useRef(null);
  const bucket = Math.floor(t * 2);           // recompute twice a second, not every frame
  const grid = useMemo(() => {
    const CELL = 1.5, nx = Math.ceil(PITCH.L / CELL), ny = Math.ceil(PITCH.W / CELL);
    const g = new Float32Array(nx * ny), SIG = 3.5, R = Math.ceil((2 * SIG) / CELL);
    let lastPos = null, n = 0;
    for (const r of run.analytics) {
      if (r.t > bucket / 2) break;
      const p = r.pos?.[id];
      if (!p) continue;
      lastPos = p; n += 1;
      const cx = Math.floor((p[0] + PITCH.L / 2) / CELL), cy = Math.floor((p[1] + PITCH.W / 2) / CELL);
      for (let dy = -R; dy <= R; dy++) for (let dx = -R; dx <= R; dx++) {
        const ix = cx + dx, iy = cy + dy;
        if (ix < 0 || iy < 0 || ix >= nx || iy >= ny) continue;
        g[iy * nx + ix] += Math.exp(-((dx * CELL) ** 2 + (dy * CELL) ** 2) / (2 * SIG * SIG));
      }
    }
    return { g, nx, ny, CELL, lastPos, n };
  }, [run, id, bucket]);

  useEffect(() => {
    const c = ref.current; if (!c) return;
    const dpr = window.devicePixelRatio || 1, cw = c.clientWidth, ch = c.clientHeight;
    if (c.width !== Math.round(cw * dpr)) { c.width = Math.round(cw * dpr); c.height = Math.round(ch * dpr); }
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.fillStyle = "#0a170f"; ctx.fillRect(0, 0, cw, ch);
    const s = cw / PITCH.L, P = (x, yy) => [(x + PITCH.L / 2) * s, (PITCH.W / 2 - yy) * s];
    const { g, nx, ny, CELL, lastPos, n } = grid;
    let max = 0; for (const v of g) max = Math.max(max, v);
    if (max > 0 && n >= 12) {                    // under a second of tracking is not a heat map yet
      for (let iy = 0; iy < ny; iy++) for (let ix = 0; ix < nx; ix++) {
        const v = g[iy * nx + ix] / max;
        if (v < 0.04) continue;
        ctx.fillStyle = `rgba(${rgb},${(0.85 * Math.sqrt(v)).toFixed(3)})`;
        const [X, Y] = P(-PITCH.L / 2 + ix * CELL, -PITCH.W / 2 + (iy + 1) * CELL);
        ctx.fillRect(X, Y, CELL * s + 0.5, CELL * s + 0.5);
      }
    }
    ctx.strokeStyle = "rgba(242,244,238,0.5)"; ctx.lineWidth = 1;
    for (const line of pitchLines()) {
      ctx.beginPath(); line.forEach(([x, yy], i) => (i ? ctx.lineTo(...P(x, yy)) : ctx.moveTo(...P(x, yy)))); ctx.stroke();
    }
    if (lastPos) {
      const [X, Y] = P(...lastPos);
      ctx.fillStyle = "#f2f4ee"; ctx.beginPath(); ctx.arc(X, Y, 3.5, 0, Math.PI * 2); ctx.fill();
    }
  });
  return <canvas ref={ref} className="heatmap" role="img" aria-label="Heat map: where this player has been so far" />;
}

/** The selected player (or, with nobody selected, the player on the ball): running, ball and passing numbers. */
export default function PlayerPanel({ run, id, t, duration, pinned, onClose }) {
  const p = run.playersById.get(id) || { id, side: null };
  const series = speedSeries(run, id);
  const x = totals(series, t);
  const secsOn = useMemo(() => {
    const k = indexAt(run.analytics, t);
    let n = 0;
    for (let i = 0; i <= k; i++) if (run.analytics[i].pos?.[id]) n += 1;
    return n * (run.analytics.length > 1 ? (run.analytics.at(-1).t - run.analytics[0].t) / (run.analytics.length - 1) : 0.08);
  }, [run, id, t]);
  const ev = run.events.filter((e) => e.t <= t);
  const made = ev.filter((e) => e.type === "pass" && e.from_id === id).length;
  const received = ev.filter((e) => e.type === "pass" && e.to_id === id).length;
  const lost = ev.filter((e) => e.type === "turnover" && e.from_id === id).length;
  const offside = ev.filter((e) => e.type === "pass" && e.to_id === id && e.offside === true).length;
  const mk = markers(run)[p.side] || { hex: "#8a998d", rgb: "138,153,141" };
  const kmh = (v) => (v == null ? "–" : (v * KMH).toFixed(1));
  const cells = [
    ["Now", kmh(x.now), "km/h"],
    ["Distance", Math.round(x.dist), "m"],
    ["Per minute", secsOn > 5 ? Math.round(x.dist / (secsOn / 60)) : "–", "m"],
    ["High-intensity", Math.round(x.high), "m"],
    ["Sprints", x.sprints, ""],
    ["Top speed", kmh(x.top), "km/h"],
    ["Touches", touchesUpTo(run, id, t), ""],
    ["Passes", `${made}/${received}`, "made/recv"],
  ];
  return (
    <aside className="panel" aria-label="Player stats">
      <header>
        <div className="num" style={{ "--team": mk.hex }}>{tagOf(run, id)}</div>
        <div>
          <h3>{p.name || (p.side ? `${teamName(run, p.side)} player` : "Player")}</h3>
          <div className="sub">{p.name && p.side ? `${teamName(run, p.side)} · ` : ""}{pinned ? "Selected" : "On the ball · click a player to keep one"}</div>
        </div>
        {pinned && <button className="iconbtn close" onClick={onClose} aria-label="Close player stats"><Close /></button>}
      </header>

      <div className="pstats">
        {cells.map(([k, v, u]) => (
          <div key={k}><span className="lab">{k}</span><b>{v}{u && v !== "–" ? <small>{u}</small> : null}</b></div>
        ))}
      </div>

      <div className="pchart">
        <span className="lab">Speed over time <span className="hint">· km/h, dashed: high-intensity 19.8 and sprint 25.2</span></span>
        <SpeedChart series={series} t={t} duration={duration} colour={mk.hex} />
      </div>

      <div className="pheat">
        <span className="lab">Heat map <span className="hint">· {Math.round(secsOn)} s on camera so far</span></span>
        <HeatMap run={run} id={id} t={t} rgb={mk.rgb} />
      </div>

      <div className="kv">
        <span>Lost the ball</span><span>{lost}</span>
        <span>Received in offside position</span><span>{offside}</span>
      </div>
      <p className="note">Speeds are estimates from tracked positions, measured over 1-second steps.</p>
    </aside>
  );
}
