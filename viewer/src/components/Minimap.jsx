import { useEffect, useMemo, useRef, useState } from "react";
import { analyticsAt, detectionsAt } from "../lib/data.js";
import { PITCH, pitchLines } from "../lib/geom.js";

const FIELD = { home: [255, 77, 99], away: [53, 208, 192] };
const STEP = 1.5;   // metres per Voronoi cell

/** Nearest-player space control on a 1.5 m grid: who owns each cell, and the home team's share. */
function voronoi(a, players) {
  const pos = a ? Object.entries(a.pos || {}).map(([k, v]) => [players.get(Number(k))?.side, v]).filter(([s]) => s === "home" || s === "away") : [];
  if (!pos.length) return null;
  const cells = [];
  let home = 0;
  for (let x = -PITCH.L / 2; x < PITCH.L / 2; x += STEP) {
    for (let y = -PITCH.W / 2; y < PITCH.W / 2; y += STEP) {
      let best = null, bd = Infinity;
      for (const [side, [px, py]] of pos) {
        const d = (px - x - STEP / 2) ** 2 + (py - y - STEP / 2) ** 2;
        if (d < bd) { bd = d; best = side; }
      }
      if (best === "home") home += 1;
      cells.push([x, y, best]);
    }
  }
  return { cells, home: Math.round((home / cells.length) * 100) };
}

/** Quarter circles at the four corners, like the arcs at a corner flag. */
function CornerArcs() {
  const r = 9;
  return (
    <svg className="arcs" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      <g fill="none" stroke="var(--chalk)" strokeOpacity="0.7" strokeWidth="1.2" vectorEffect="non-scaling-stroke">
        <path d={`M0 ${r} A${r} ${r} 0 0 0 ${r} 0`} vectorEffect="non-scaling-stroke" />
        <path d={`M${100 - r} 0 A${r} ${r} 0 0 0 100 ${r}`} vectorEffect="non-scaling-stroke" />
        <path d={`M100 ${100 - r} A${r} ${r} 0 0 0 ${100 - r} 100`} vectorEffect="non-scaling-stroke" />
        <path d={`M${r} 100 A${r} ${r} 0 0 0 0 ${100 - r}`} vectorEffect="non-scaling-stroke" />
      </g>
    </svg>
  );
}

const Chevron = () => (
  <svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
);

/** Top-down tactical map in the footage's corner: space control, offside line, players and ball. */
export default function Minimap({ run, t, homeName, awayName, defaultOpen = true }) {
  const ref = useRef(null);
  const [open, setOpen] = useState(defaultOpen);
  const a = analyticsAt(run.analytics, t);
  const v = useMemo(() => voronoi(a, run.playersById), [a, run.playersById]);

  useEffect(() => {
    const c = ref.current; if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    const cw = c.clientWidth, ch = c.clientHeight;
    if (c.width !== Math.round(cw * dpr)) { c.width = Math.round(cw * dpr); c.height = Math.round(ch * dpr); }
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const s = cw / PITCH.L;
    const P = (x, y) => [(x + PITCH.L / 2) * s, (PITCH.W / 2 - y) * s];
    ctx.fillStyle = "#0b1a12"; ctx.fillRect(0, 0, cw, ch);
    for (const [x, y, side] of v?.cells || []) {
      const [r, g, b] = FIELD[side];
      ctx.fillStyle = `rgba(${r},${g},${b},0.3)`;
      const [X, Y] = P(x, y + STEP);
      ctx.fillRect(X, Y, STEP * s + 0.6, STEP * s + 0.6);
    }
    ctx.strokeStyle = "rgba(242,244,238,0.6)"; ctx.lineWidth = 1;
    for (const line of pitchLines()) {
      ctx.beginPath(); line.forEach(([x, y], i) => (i ? ctx.lineTo(...P(x, y)) : ctx.moveTo(...P(x, y)))); ctx.stroke();
    }
    if (a?.line_x != null) {
      ctx.strokeStyle = "#ffb547"; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(...P(a.line_x, PITCH.W / 2)); ctx.lineTo(...P(a.line_x, -PITCH.W / 2)); ctx.stroke();
    }
    for (const [id, pos] of Object.entries(a?.pos || {})) {
      const p = run.playersById.get(Number(id)); if (!p) continue;
      const [X, Y] = P(...pos);
      const isCarrier = Number(id) === a.carrier;
      ctx.fillStyle = p.side === "home" ? "#ff4d63" : p.side === "away" ? "#35d0c0" : "#f2f4ee";
      ctx.beginPath(); ctx.arc(X, Y, isCarrier ? 4.2 : 3, 0, Math.PI * 2); ctx.fill();
      if (isCarrier) { ctx.strokeStyle = "#ffb547"; ctx.lineWidth = 2; ctx.stroke(); }
    }
    const f = detectionsAt(run.frames, t).frame;
    if (f?.ball) { const [X, Y] = P(...f.ball); ctx.fillStyle = "#ffb547"; ctx.beginPath(); ctx.arc(X, Y, 2.4, 0, Math.PI * 2); ctx.fill(); }
  });

  const home = v?.home;
  return (
    <section className="map" data-open={open} aria-label="Tactical map">
      <button className="maphead" aria-expanded={open}
        onClick={(e) => { if (e.currentTarget.getAttribute("aria-disabled") !== "true") setOpen((o) => !o); }}
        title={`Share of the pitch each team reaches first: ${homeName} red, ${awayName} teal`}>
        <Chevron />
        <span className="title">Space control</span>
        <span className="why">folded, play underneath</span>
        <span className="share">
          <b style={{ color: "var(--home)" }} aria-label={`${homeName} ${home ?? "unknown"} percent`}>{home != null ? `${home}%` : "–"}</b>
          <b style={{ color: "var(--away)" }} aria-label={`${awayName} ${home != null ? 100 - home : "unknown"} percent`}>{home != null ? `${100 - home}%` : "–"}</b>
        </span>
      </button>
      {open && (
        <div className="plate">
          <canvas ref={ref} role="img" aria-label="Top-down pitch shaded by which team reaches each area first" />
          <CornerArcs />
        </div>
      )}
    </section>
  );
}
