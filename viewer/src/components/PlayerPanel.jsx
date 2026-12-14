import { useEffect, useMemo, useRef } from "react";
import { indexAt } from "../lib/data.js";
import { PITCH, pitchLines } from "../lib/geom.js";
import { isKeeper, markers, nameOf, tagOf, teamName } from "../lib/labels.js";
import { SPRINT, speedSeries, totals } from "../lib/speed.js";
import { ballShare } from "../lib/teamstats.js";
import { Close, Download } from "./icons.jsx";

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
    const CELL = 1, nx = Math.ceil(PITCH.L / CELL), ny = Math.ceil(PITCH.W / CELL);
    const g = new Float32Array(nx * ny), SIG = 3, R = Math.ceil((2.5 * SIG) / CELL);   // Gaussian kernel, sigma 3 m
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
      // density -> colour: transparent, then the team colour, warming to chalk-white where he spent most time
      const [cr, cg, cb] = rgb.split(",").map(Number);
      const img = new ImageData(nx, ny);
      for (let iy = 0; iy < ny; iy++) for (let ix = 0; ix < nx; ix++) {
        const v = g[iy * nx + ix] / max, o = ((ny - 1 - iy) * nx + ix) * 4;   // row 0 is the far touchline
        if (v < 0.02) continue;
        const hot = Math.max(0, (v - 0.6) / 0.4);                             // top 40% blends towards white
        img.data[o] = cr + (242 - cr) * hot; img.data[o + 1] = cg + (244 - cg) * hot; img.data[o + 2] = cb + (238 - cb) * hot;
        img.data[o + 3] = 255 * Math.min(1, 0.95 * Math.pow(v, 0.65));
      }
      const off = document.createElement("canvas");
      off.width = nx; off.height = ny;
      off.getContext("2d").putImageData(img, 0, 0);
      ctx.save();
      ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
      ctx.filter = `blur(${Math.max(3, 1.2 * s).toFixed(1)}px)`;               // a soft Gaussian blur on top
      const [X0, Y0] = P(-PITCH.L / 2, PITCH.W / 2);
      ctx.drawImage(off, X0, Y0, PITCH.L * s, PITCH.W * s);
      ctx.restore();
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

/** One player's numbers as a CSV: a row per tracked moment, plus his totals at the end of the clip. */
function exportCsv(run, id, series) {
  const sideName = teamName(run, run.playersById.get(id)?.side);
  let dist = 0, k = 0, v = null;
  const lines = ["time_s,x_m,y_m,speed_kmh,distance_m,on_ball"];
  for (const r of run.analytics) {
    while (k < series.length && series[k].t <= r.t) { dist += series[k].step; v = series[k].v; k += 1; }
    const p = r.pos?.[id];
    if (!p) continue;
    lines.push([r.t.toFixed(2), p[0].toFixed(2), p[1].toFixed(2), v == null ? "" : (v * KMH).toFixed(1),
      dist.toFixed(1), r.carrier === id ? 1 : 0].join(","));
  }
  const x = totals(series), ev = run.events;
  const summary = [
    ["clip", run.name], ["player", tagOf(run, id)], ["team", sideName],
    ["distance_m", x.dist.toFixed(1)], ["sprints", x.sprints],
    ["ball_share_pct", (() => { const b = ballShare(run, id); return b.share == null ? "" : (100 * b.share).toFixed(0); })()],
    ["time_on_ball_s", ballShare(run, id).mine.toFixed(1)],
    ["top_speed_kmh", (x.top * KMH).toFixed(1)], ["touches", touchesUpTo(run, id, Infinity)],
    ["passes_made", ev.filter((e) => e.type === "pass" && e.from_id === id).length],
    ["passes_received", ev.filter((e) => e.type === "pass" && e.to_id === id).length],
    ["lost_ball", ev.filter((e) => e.type === "turnover" && e.from_id === id).length],
  ];
  const csv = `${lines.join("\n")}\n\nsummary,value\n${summary.map((r) => r.join(",")).join("\n")}\n`;
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `footylytics-${run.name}-${tagOf(run, id)}.csv` });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** The selected player's running, ball and passing numbers, with a speed line, a heat map and a CSV export. */
export default function PlayerPanel({ run, id, t, duration, onClose }) {
  const p = run.playersById.get(id) || { id, side: null };
  const series = speedSeries(run, id);
  const x = totals(series, t);
  const bs = ballShare(run, id, t);
  const secsOn = useMemo(() => {
    const k = indexAt(run.analytics, t);
    let n = 0;
    for (let i = 0; i <= k; i++) if (run.analytics[i].pos?.[id]) n += 1;
    return n * (run.analytics.length > 1 ? (run.analytics.at(-1).t - run.analytics[0].t) / (run.analytics.length - 1) : 0.08);
  }, [run, id, t]);
  const ev = run.events.filter((e) => e.t <= t);
  const made = ev.filter((e) => e.type === "pass" && e.from_id === id).length;
  const received = ev.filter((e) => e.type === "pass" && e.to_id === id).length;
  const mk = markers(run)[p.side] || { hex: "#8a998d", rgb: "138,153,141" };
  const kmh = (v) => (v == null ? "–" : (v * KMH).toFixed(1));
  const cells = [
    ["Now", kmh(x.now), "km/h"],
    ["Distance", Math.round(x.dist), "m"],
    ["Ball share", bs.share == null ? "–" : Math.round(100 * bs.share), "%"],
    ["On the ball", bs.mine.toFixed(1), "s"],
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
          <h3>{p.name || (p.side ? `${teamName(run, p.side)} ${isKeeper(run, id) ? "goalkeeper" : "player"}` : "Player")}</h3>
          <div className="sub">{p.name && p.side ? `${teamName(run, p.side)} · ` : ""}Up to now in the clip</div>
        </div>
        <button className="iconbtn close" onClick={onClose} aria-label="Close player stats"><Close /></button>
      </header>

      <div className="pstats">
        {cells.map(([k, v, u]) => (
          <div key={k}><span className="lab">{k}</span><b>{v}{u && v !== "–" ? <small>{u}</small> : null}</b></div>
        ))}
      </div>

      <div className="pchart">
        <span className="lab">Speed over time <span className="hint">· km/h, dashed: sprint speed 25.2</span></span>
        <SpeedChart series={series} t={t} duration={duration} colour={mk.hex} />
      </div>

      <div className="pheat">
        <span className="lab">Heat map <span className="hint">· {Math.round(secsOn)} s on camera so far</span></span>
        <HeatMap run={run} id={id} t={t} rgb={mk.rgb} />
      </div>

      <div className="pexport">
        <button className="btn" onClick={() => exportCsv(run, id, series)}><Download /> Export CSV</button>
        <span className="note pad0">Every tracked moment (position, speed, distance, on the ball) plus totals.</span>
      </div>
      <p className="note">Speeds are estimates from tracked positions, measured over 1-second steps.</p>
    </aside>
  );
}
