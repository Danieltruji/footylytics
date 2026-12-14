import { useEffect, useMemo, useRef } from "react";
import { analyticsAt, detectionsAt, indexAt } from "../lib/data.js";
import { PITCH, pitchLines } from "../lib/geom.js";
import { kitColour, markers, nameOf, tagOf } from "../lib/labels.js";
import { rolesOf } from "../lib/teamstats.js";

const COL = { chalk: "#f2f4ee", amber: "#ffb547", ink: "#050a07" };
const TRAIL_S = 2.0;          // seconds of movement drawn behind each player

/** Convex hull (monotone chain) of points [[x, y], ...]. */
function hull(pts) {
  const p = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  if (p.length < 3) return p;
  const cross = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lo = [], hi = [];
  for (const q of p) { while (lo.length >= 2 && cross(lo.at(-2), lo.at(-1), q) <= 0) lo.pop(); lo.push(q); }
  for (const q of [...p].reverse()) { while (hi.length >= 2 && cross(hi.at(-2), hi.at(-1), q) <= 0) hi.pop(); hi.push(q); }
  return lo.slice(0, -1).concat(hi.slice(0, -1));
}

/** Width (across the pitch) and depth (along it) of a team's outfield players, metres. */
export function teamShape(pts) {
  if (pts.length < 3) return null;
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return { depth: Math.max(...xs) - Math.min(...xs), width: Math.max(...ys) - Math.min(...ys) };
}

/** Top-down live pitch: both teams, keepers, referee, ball, team shapes and short movement trails. */
export default function LivePitch({ run, t, layers, selectedId, onPick, homeName, awayName }) {
  const ref = useRef(null);
  const hitsRef = useRef([]);
  const roles = useMemo(() => rolesOf(run.frames), [run.frames]);

  const a = analyticsAt(run.analytics, t);
  const { frame } = detectionsAt(run.frames, t);
  const players = run.playersById;
  const pos = a ? Object.entries(a.pos || {}).map(([k, v]) => [Number(k), v]) : [];
  const refs = (frame?.detections || []).filter((d) => d.role === "referee" && d.xy).map((d) => d.xy);
  const outfield = (side) => pos.filter(([id]) => players.get(id)?.side === side && roles.get(id) !== "goalkeeper").map(([, p]) => p);
  const shapes = { home: teamShape(outfield("home")), away: teamShape(outfield("away")) };
  const carrier = a?.carrier != null ? players.get(a.carrier) : null;

  useEffect(() => {
    const c = ref.current; if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    const cw = c.clientWidth, ch = c.clientHeight;
    if (c.width !== Math.round(cw * dpr) || c.height !== Math.round(ch * dpr)) { c.width = Math.round(cw * dpr); c.height = Math.round(ch * dpr); }
    const ctx = c.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cw, ch);
    const pad = 10, s = Math.min((cw - 2 * pad) / PITCH.L, (ch - 2 * pad) / PITCH.W);
    const ox = cw / 2, oy = ch / 2;
    const P = (x, y) => [ox + x * s, oy - y * s];

    // turf with mowing stripes, then the painted lines in chalk
    ctx.fillStyle = "#0a170f"; ctx.fillRect(0, 0, cw, ch);
    for (let k = 0; k < 10; k += 2) {
      const [x0] = P(-PITCH.L / 2 + k * (PITCH.L / 10), 0);
      ctx.fillStyle = "#0c1b12"; ctx.fillRect(x0, P(0, PITCH.W / 2)[1], (PITCH.L / 10) * s, PITCH.W * s);
    }
    ctx.strokeStyle = "rgba(242,244,238,0.5)"; ctx.lineWidth = 1;
    for (const line of pitchLines()) {
      ctx.beginPath(); line.forEach(([x, y], i) => (i ? ctx.lineTo(...P(x, y)) : ctx.moveTo(...P(x, y)))); ctx.stroke();
    }
    // corner arcs, the quarter circles at the corner flags (the world's framing mark)
    const rc = Math.max(5, 1.5 * s);
    for (const [sx, sy] of [[-1, 1], [1, 1], [1, -1], [-1, -1]]) {
      const [cx, cy] = P((sx * PITCH.L) / 2, (sy * PITCH.W) / 2);
      const start = sx < 0 ? (sy > 0 ? 0 : -Math.PI / 2) : (sy > 0 ? Math.PI / 2 : Math.PI);   // opening into the pitch
      ctx.beginPath(); ctx.arc(cx, cy, rc, start, start + Math.PI / 2); ctx.stroke();
    }
    const hits = [];
    if (!a) { hitsRef.current = hits; return; }
    const mk = markers(run);

    // team shapes: the outfield players' outline, filled faintly in the team colour
    for (const side of ["home", "away"]) {
      const h = hull(outfield(side));
      if (h.length < 3) continue;
      ctx.beginPath(); h.forEach((p, i) => (i ? ctx.lineTo(...P(...p)) : ctx.moveTo(...P(...p)))); ctx.closePath();
      ctx.fillStyle = `rgba(${mk[side].rgb},0.10)`; ctx.fill();
      ctx.strokeStyle = `rgba(${mk[side].rgb},0.65)`; ctx.lineWidth = 1.2; ctx.stroke();
    }
    // offside line
    if (layers.line && a.line_x != null) {
      ctx.strokeStyle = COL.amber; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(...P(a.line_x, PITCH.W / 2)); ctx.lineTo(...P(a.line_x, -PITCH.W / 2)); ctx.stroke();
    }
    // movement trails: where each player has been over the last TRAIL_S seconds
    const k1 = indexAt(run.analytics, t), k0 = indexAt(run.analytics, t - TRAIL_S);
    if (k1 > 0) {
      for (const [id] of pos) {
        const side = players.get(id)?.side; if (!side) continue;
        const pts = [];
        for (let k = Math.max(0, k0); k <= k1; k++) { const q = run.analytics[k].pos?.[id]; if (q) pts.push(P(...q)); }
        if (pts.length < 2) continue;
        for (let i = 1; i < pts.length; i++) {
          ctx.strokeStyle = `rgba(${mk[side].rgb},${(0.55 * i) / pts.length})`; ctx.lineWidth = 1.5;
          ctx.beginPath(); ctx.moveTo(...pts[i - 1]); ctx.lineTo(...pts[i]); ctx.stroke();
        }
      }
    }
    // referees: small chalk diamonds
    for (const [x, y] of refs) {
      const [px, py] = P(x, y);
      ctx.fillStyle = COL.chalk; ctx.beginPath();
      ctx.moveTo(px, py - 5); ctx.lineTo(px + 5, py); ctx.lineTo(px, py + 5); ctx.lineTo(px - 5, py); ctx.closePath(); ctx.fill();
    }
    // players: dots (keepers as squares), the carrier ringed in amber, labels on top
    const r = Math.max(4.5, 0.75 * s);
    ctx.font = `600 ${Math.max(9, Math.round(r * 1.3))}px Saira, system-ui, sans-serif`;
    if ("fontStretch" in ctx) ctx.fontStretch = "condensed";
    ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    for (const [id, [x, y]] of pos) {
      const p = players.get(id); if (!p?.side) continue;
      const [px, py] = P(x, y);
      const dim = selectedId != null && id !== selectedId;
      ctx.globalAlpha = dim ? 0.35 : 1;
      ctx.fillStyle = mk[p.side].hex;
      if (roles.get(id) === "goalkeeper") ctx.fillRect(px - r, py - r, 2 * r, 2 * r);
      else { ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.fill(); }
      if (id === a.carrier || id === selectedId) {
        ctx.strokeStyle = id === a.carrier ? COL.amber : COL.chalk; ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(px, py, r + 3, 0, Math.PI * 2); ctx.stroke();
      }
      if (layers.names) {
        ctx.fillStyle = dim ? "rgba(242,244,238,0.5)" : COL.chalk;
        ctx.fillText(tagOf(run, id), px, py - r - 2);
      }
      ctx.globalAlpha = 1;
      hits.push({ id, x: px, y: py, r: r + 5 });
    }
    // the ball, in floodlight amber
    if (frame?.ball) {
      const [bx, by] = P(...frame.ball);
      ctx.fillStyle = COL.amber; ctx.strokeStyle = COL.ink; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(bx, by, 3.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    hitsRef.current = hits;
  });

  const click = (e) => {
    const b = ref.current.getBoundingClientRect();
    const x = e.clientX - b.left, y = e.clientY - b.top;
    const hit = hitsRef.current.filter((h) => Math.hypot(h.x - x, h.y - y) < h.r)
      .sort((p, q) => Math.hypot(p.x - x, p.y - y) - Math.hypot(q.x - x, q.y - y))[0];
    onPick(hit ? hit.id : null);
  };

  const onScreen = pos.length + refs.length;
  const fmtShape = (sh) => (sh ? `${Math.round(sh.width)} × ${Math.round(sh.depth)}` : "–");
  return (
    <section className="block livepitch" aria-label="Live pitch">
      <div className="lphead">
        <h2 className="blockhead">Live pitch</h2>
        <ul className="legend" aria-label="Key">
          <li><i className="dot home" />{homeName}<i className="kit" style={{ background: kitColour(run, "home") }} title="Kit colour" /></li>
          <li><i className="dot away" />{awayName}<i className="kit" style={{ background: kitColour(run, "away") }} title="Kit colour" /></li>
          <li><i className="sq" />Goalkeeper</li>
          <li><i className="dia" />Referee</li>
          <li><i className="dot ball" />Ball</li>
        </ul>
        <span className="count">{onScreen} on screen</span>
      </div>
      <div className="lpplate">
        <canvas ref={ref} onClick={click} role="img"
          aria-label="Top-down pitch: both teams with their shape outlines and recent movement, keepers, referee and ball. Click a player to open their stats." />
      </div>
      <div className="lpfoot">
        <div><span className="lab">On the ball</span><b>{carrier ? nameOf(run, a.carrier) : "–"}</b></div>
        <div><span className="lab">{homeName} shape · width × depth</span><b>{fmtShape(shapes.home)}<small>m</small></b></div>
        <div><span className="lab">{awayName} shape · width × depth</span><b>{fmtShape(shapes.away)}<small>m</small></b></div>
      </div>
    </section>
  );
}
