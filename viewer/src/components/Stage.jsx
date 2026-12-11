import { useEffect, useRef } from "react";
import { analyticsAt, detectionsAt } from "../lib/data.js";
import { PITCH, invert3, pitchLines, project } from "../lib/geom.js";

const COL = {
  home: "#ff4d63", away: "#35d0c0", chalk: "#f2f4ee", amber: "#ffb547", press: "#ff7a45",
  turf: "rgba(5,10,7,0.9)", teamFill: { home: "255,77,99", away: "53,208,192" },
};
const DRAW_MS = 240;                          // the line-marker run when the ball changes hands
const ease = (p) => 1 - (1 - p) ** 3;
const reduceMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

const teamColor = (side) => (side === "home" ? COL.home : side === "away" ? COL.away : COL.chalk);

function label(p) {
  if (!p) return null;
  if (p.name) return p.name;
  if (p.number != null) return `#${p.number}`;
  return null;
}

function setFont(ctx, weight, px) {
  ctx.font = `${weight} ${px}px Saira, system-ui, sans-serif`;
  if ("fontStretch" in ctx) ctx.fontStretch = "condensed";
}

/** A square turf label on the pitch: optional team-coloured number block, then chalk text. */
function chip(ctx, x, y, text, scale, { badge = null, badgeColor = COL.chalk, ink = COL.chalk } = {}) {
  const fs = Math.max(11, 13 * scale);
  setFont(ctx, 700, fs);
  const textU = text.toUpperCase();
  const tw = ctx.measureText(textU).width;
  const h = fs + 8 * scale, bw = badge ? h : 0;
  const w = tw + 12 * scale + bw;
  const x0 = x - w / 2, y0 = y - h;
  ctx.fillStyle = COL.turf;
  ctx.fillRect(x0, y0, w, h);
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (badge) {
    ctx.fillStyle = badgeColor; ctx.fillRect(x0, y0, h, h);
    ctx.fillStyle = "#050a07"; setFont(ctx, 800, fs);
    ctx.fillText(badge, x0 + h / 2, y0 + h / 2 + 1);
    setFont(ctx, 700, fs);
  }
  ctx.fillStyle = ink;
  ctx.fillText(textU, x0 + bw + (w - bw) / 2, y0 + h / 2 + 1);
}

/** A straight chalk mark from a to b, drawn on up to `p` of its length. */
function mark(ctx, a, b, p) {
  ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p); ctx.stroke();
}

/** A polyline drawn on up to `p` of its points (the offside line in camera perspective). */
function markPath(ctx, pts, p) {
  const n = Math.max(2, Math.ceil(pts.length * p));
  ctx.beginPath(); pts.slice(0, n).forEach((q, i) => (i ? ctx.lineTo(...q) : ctx.moveTo(...q))); ctx.stroke();
}

/** Draws the analysis layer for this moment, in video pixels or top-down pitch metres. */
function draw(canvas, run, t, mode, layers, selectedId, prog) {
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const cw = canvas.clientWidth, ch = canvas.clientHeight;
  if (canvas.width !== Math.round(cw * dpr)) { canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr); }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);

  const a = analyticsAt(run.analytics, t);
  const players = run.playersById;
  const hits = [];
  const best = a?.options?.length ? Math.max(...a.options.map((o) => o.p_complete)) : null;
  const dim = (id) => selectedId != null && id !== selectedId;     // selection quiets everyone else

  if (mode === "pitch") {
    // ---------- top-down pitch (data-only mode) ----------
    const pad = 28, s = Math.min((cw - 2 * pad) / PITCH.L, (ch - 2 * pad) / PITCH.W);
    const ox = cw / 2, oy = ch / 2;
    const P = (x, y) => [ox + x * s, oy - y * s];
    ctx.fillStyle = "#08130d"; ctx.fillRect(0, 0, cw, ch);
    for (let k = 0; k < 10; k += 2) {
      const [x0] = P(-PITCH.L / 2 + k * (PITCH.L / 10), 0);
      ctx.fillStyle = "#0a170f";
      ctx.fillRect(x0, P(0, PITCH.W / 2)[1], (PITCH.L / 10) * s, PITCH.W * s);
    }
    ctx.strokeStyle = "rgba(242,244,238,0.55)"; ctx.lineWidth = 1.5;
    for (const line of pitchLines()) {
      ctx.beginPath(); line.forEach(([x, y], i) => (i ? ctx.lineTo(...P(x, y)) : ctx.moveTo(...P(x, y)))); ctx.stroke();
    }
    if (!a) return hits;
    const pos = Object.entries(a.pos || {}).map(([k, v]) => [Number(k), v]);
    const at = Object.fromEntries(pos);
    if (layers.line && a.line_x != null) {
      ctx.strokeStyle = COL.amber; ctx.lineWidth = 2.5;
      mark(ctx, P(a.line_x, -PITCH.W / 2), P(a.line_x, PITCH.W / 2), prog);
    }
    const car = a.carrier != null ? at[a.carrier] : null;
    if (layers.options && car && a.options) {
      for (const o of a.options) {
        const q = at[o.to]; if (!q) continue;
        const top = o.p_complete === best;
        ctx.strokeStyle = `rgba(242,244,238,${top ? 0.95 : 0.3 + 0.4 * o.p_complete})`; ctx.lineWidth = top ? 2.6 : 1.4;
        mark(ctx, P(...car), P(...q), prog);
      }
    }
    for (const [id, [x, y]] of pos) {
      const p = players.get(id); const [px, py] = P(x, y);
      const base = Math.max(9, 1.1 * s);                        // big enough to read the shirt number
      const isCar = id === a.carrier, isTarget = a.options?.some((o) => o.to === id && o.p_complete === best);
      const r = base * (isCar ? 1.35 : isTarget ? 1.15 : 1);     // importance as mark size
      ctx.globalAlpha = dim(id) ? 0.35 : 1;
      ctx.fillStyle = teamColor(p?.side);
      ctx.beginPath(); ctx.arc(px, py, r, 0, Math.PI * 2); ctx.fill();
      const ring = isCar ? COL.amber : id === a.pressure?.id ? COL.press : id === selectedId ? COL.chalk : null;
      if (ring) { ctx.strokeStyle = ring; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(px, py, r + 3, 0, Math.PI * 2); ctx.stroke(); }
      if (p?.number != null) {
        ctx.fillStyle = "#050a07"; setFont(ctx, 800, Math.round(r * 1.05));
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(String(p.number), px, py + 1);
      }
      ctx.globalAlpha = 1;
      if (layers.names && p?.name && (id === selectedId || isCar || (p.corrected && !dim(id)))) {
        chip(ctx, px, py - r - 6, p.name, 1, { badge: p.number != null ? String(p.number) : null, badgeColor: teamColor(p.side) });
      }
      hits.push({ id, x: px, y: py, r: r + 6, focus: isCar || isTarget });
    }
    const f = detectionsAt(run.frames, t).frame;
    if (f?.ball) {
      const [bx, by] = P(...f.ball);
      ctx.fillStyle = COL.amber; ctx.strokeStyle = "#050a07"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(bx, by, 4.5, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    }
    return hits;
  }

  // ---------- video mode: mark the footage in its own perspective ----------
  const { frame, dets } = detectionsAt(run.frames, t);
  const sx = cw / run.manifest.width, sy = ch / run.manifest.height, sc = Math.min(sx, sy) * 1.6;
  const Hinv = frame?.homography && frame.calib_quality !== null ? invert3(frame.homography) : null;
  const toScreen = (x, y) => { const q = Hinv && project(Hinv, x, y); return q ? [q[0] * sx, q[1] * sy] : null; };
  const foot = new Map(dets.map((d) => [d.id, [((d.box[0] + d.box[2]) / 2) * sx, d.box[3] * sy, (d.box[2] - d.box[0]) * sx]]));

  if (layers.line && a && a.line_x != null && Hinv) {
    const pts = [];
    for (let k = 0; k <= 24; k++) { const q = toScreen(a.line_x, -PITCH.W / 2 + (k / 24) * PITCH.W); if (q) pts.push(q); }
    if (pts.length > 1) {
      ctx.strokeStyle = COL.amber; ctx.lineWidth = Math.max(1.5, 2.2 * sc);
      ctx.shadowColor = "rgba(0,0,0,0.55)"; ctx.shadowOffsetY = 1; ctx.shadowBlur = 3;
      markPath(ctx, pts, prog);
      ctx.shadowColor = "transparent"; ctx.shadowOffsetY = 0; ctx.shadowBlur = 0;
    }
  }
  const car = a?.carrier != null ? foot.get(a.carrier) : null;
  if (layers.options && car && a.options) {
    for (const o of a.options) {
      const q = foot.get(o.to); if (!q) continue;
      const top = o.p_complete === best;
      ctx.strokeStyle = `rgba(242,244,238,${top ? 0.95 : 0.35 + 0.4 * o.p_complete})`;
      ctx.lineWidth = Math.max(1.2, (top ? 2.4 : 1.4) * sc);
      mark(ctx, car, q, prog);
      if (prog >= 1) {
        const mx = car[0] + (q[0] - car[0]) * 0.6, my = car[1] + (q[1] - car[1]) * 0.6;
        chip(ctx, mx, my, `${Math.round(o.p_complete * 100)}%`, Math.max(0.8, sc), { ink: top ? COL.chalk : "#b7c2b9" });
      }
    }
  }
  for (const d of dets) {
    const [fx, fy, w] = foot.get(d.id);
    const p = players.get(d.id);
    const side = d.role === "referee" ? null : (p?.side ?? d.side);
    const isCar = d.id === a?.carrier;
    const rx = Math.max(10, w * 0.75) * (isCar ? 1.1 : 1), ry = rx * 0.32;
    ctx.globalAlpha = dim(d.id) ? 0.35 : 1;
    ctx.fillStyle = side ? `rgba(${COL.teamFill[side]},0.42)` : "rgba(242,244,238,0.22)";
    ctx.beginPath(); ctx.ellipse(fx, fy, rx, ry, 0, 0, Math.PI * 2); ctx.fill();
    const isPress = d.id === a?.pressure?.id;
    const ring = isCar ? COL.amber : isPress ? COL.press : d.id === selectedId ? COL.chalk : null;
    if (ring) {
      ctx.strokeStyle = ring; ctx.lineWidth = Math.max(2, 2.6 * sc);
      if (isPress) ctx.setLineDash([5 * sc, 4 * sc]);
      ctx.beginPath(); ctx.ellipse(fx, fy, rx * 1.35, ry * 1.35, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.globalAlpha = 1;
    if (isPress && layers.options) chip(ctx, fx, fy + ry * 2 + 18 * sc, `${a.pressure.dist} m`, Math.max(0.8, sc), { ink: COL.press });
    const name = label(p);
    if (layers.names && d.role !== "referee" && name && !dim(d.id) && (p.name || d.id === selectedId || isCar)) {
      chip(ctx, fx, d.box[1] * sy - 6, name, Math.max(0.8, sc),
        { badge: p?.name && p.number != null ? String(p.number) : null, badgeColor: teamColor(side) });
    }
    const isTarget = a?.options?.some((o) => o.to === d.id && o.p_complete === best);
    hits.push({ id: d.id, x: fx, y: (d.box[1] * sy + fy) / 2, r: Math.max(16, w * 0.8), role: d.role, focus: isCar || isTarget });
  }
  if (frame?.ball && Hinv) {
    const b = toScreen(...frame.ball);
    if (b) {
      ctx.fillStyle = COL.amber; ctx.strokeStyle = "#050a07"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(b[0], b[1] - 12 * sc); ctx.lineTo(b[0] - 6 * sc, b[1] - 22 * sc); ctx.lineTo(b[0] + 6 * sc, b[1] - 22 * sc); ctx.closePath();
      ctx.fill(); ctx.stroke();
    }
  }
  return hits;
}

/** The map must never sit on the ball: move it to the other top corner when the carrier or the best
 *  pass target is underneath, and fold it to its header when both corners are taken. */
function keepMapClear(canvas, hits) {
  const map = canvas.parentElement?.querySelector(".map");
  if (!map) return;
  const focus = hits.filter((h) => h.focus);
  const cw = canvas.clientWidth, m = map.getBoundingClientRect();
  // measure the map as if open, so folding it doesn't make it look clear and unfold it again (flicker)
  const openH = map.dataset.open === "false" ? m.height : 34 + ((m.width - 20) * 68) / 105 + 12;
  const w = m.width + 16, h = openH + 16;
  const under = (side) => focus.some((f) => f.y - f.r < h && (side === "left" ? f.x - f.r < w : f.x + f.r > cw - w));
  const side = map.dataset.side || "left";
  const other = side === "left" ? "right" : "left";
  let blocked = false;
  if (under(side)) { if (!under(other)) map.dataset.side = other; else blocked = true; }
  map.dataset.blocked = String(blocked);
  const head = map.querySelector(".maphead");
  if (head) head.setAttribute("aria-disabled", String(blocked));
}

export default function Stage({ run, t, mode, layers, selectedId, onPick, videoRef, videoSrc, onVideoError, children }) {
  const canvasRef = useRef(null);
  const hitsRef = useRef([]);
  const marker = useRef({ carrier: undefined, start: 0 });

  // redraw on every render; when the ball changes hands, run the line-marker until the marks are complete
  useEffect(() => {
    const c = canvasRef.current; if (!c) return;
    const carrier = analyticsAt(run.analytics, t)?.carrier ?? null;
    if (carrier !== marker.current.carrier) marker.current = { carrier, start: performance.now() };
    let id;
    const paint = () => {
      const p = reduceMotion() ? 1 : Math.min(1, (performance.now() - marker.current.start) / DRAW_MS);
      hitsRef.current = draw(c, run, t, mode, layers, selectedId, ease(p));
      if (p < 1) id = requestAnimationFrame(paint);
    };
    paint();
    keepMapClear(c, hitsRef.current);
    return () => cancelAnimationFrame(id);
  });

  const click = (e) => {
    const r = canvasRef.current.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    let hit = null, bd = Infinity;
    for (const h of hitsRef.current) {
      if (h.role === "referee") continue;
      const d = Math.hypot(h.x - x, h.y - y);
      if (d < h.r && d < bd) { hit = h; bd = d; }
    }
    onPick(hit ? hit.id : null);
  };

  const [aw, ah] = mode === "video" ? [run.manifest.width, run.manifest.height] : [PITCH.L + 8, PITCH.W + 8];
  return (
    <div className="frame" style={{ "--ar": `${aw} / ${ah}`, "--arn": aw / ah }}>
      {mode === "video" && (
        <video ref={videoRef} src={videoSrc} playsInline muted preload="auto" onError={onVideoError} />
      )}
      <canvas
        className="layer"
        ref={canvasRef}
        onClick={click}
        role="img"
        aria-label="Tactical overlay: players, offside line and pass options. Click a player to open their panel."
      />
      {children}
    </div>
  );
}
