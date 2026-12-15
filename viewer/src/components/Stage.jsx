import { useEffect, useRef } from "react";
import { analyticsAt, ballAt, detectionsAt } from "../lib/data.js";
import { PITCH, pitchToImage, project } from "../lib/geom.js";
import { markers, nameOf, tagOf } from "../lib/labels.js";
import { speedSeries, totals } from "../lib/speed.js";

const COL = {
  chalk: "#f2f4ee", amber: "#ffb547", press: "#ff7a45",
  turf: "rgba(5,10,7,0.9)",
};
const DRAW_MS = 240;                          // the line-marker run when the ball changes hands
const ease = (p) => 1 - (1 - p) ** 3;
const reduceMotion = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;

let teamColor = () => COL.chalk;     // set per clip at the start of each draw (markers follow the kits)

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

/** The player under the pointer: nearest whose body contains it (referees included, for the hover label). */
function hitAt(hits, x, y, { players = true, refs = true } = {}) {
  let hit = null, bd = Infinity;
  for (const h of hits) {
    if (h.role === "referee" ? !refs : !players) continue;
    const d = Math.hypot(h.x - x, h.y - y);
    if (d < h.r && d < bd) { hit = h; bd = d; }
  }
  return hit;
}

/** Draws the analysis layer for this moment; `mouse` is the pointer over the video, if any. */
function draw(canvas, run, t, layers, selectedId, prog, mouse) {
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const cw = canvas.clientWidth, ch = canvas.clientHeight;
  if (canvas.width !== Math.round(cw * dpr)) { canvas.width = Math.round(cw * dpr); canvas.height = Math.round(ch * dpr); }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, cw, ch);

  const a = analyticsAt(run.analytics, t);
  const players = run.playersById;
  const hits = [];
  const mk = markers(run);
  teamColor = (side) => mk[side]?.hex ?? COL.chalk;
  const dim = (id) => selectedId != null && id !== selectedId;     // selection quiets everyone else

  // ---------- video mode: mark the footage in its own perspective ----------
  const { frame, dets } = detectionsAt(run.frames, t);
  const sx = cw / run.manifest.width, sy = ch / run.manifest.height, sc = Math.min(sx, sy) * 1.6;
  const Hinv = frame?.homography && frame.calib_quality !== null ? pitchToImage(frame.homography) : null;
  const toScreen = (x, y) => { const q = Hinv && project(Hinv, x, y); return q ? [q[0] * sx, q[1] * sy] : null; };
  const foot = new Map(dets.map((d) => [d.id, [((d.box[0] + d.box[2]) / 2) * sx, d.box[3] * sy, (d.box[2] - d.box[0]) * sx]]));
  for (const d of dets) {
    const [fx, fy, w] = foot.get(d.id);
    hits.push({ id: d.id, x: fx, y: (d.box[1] * sy + fy) / 2, r: Math.max(16, w * 0.8), role: d.role, top: d.box[1] * sy });
  }
  const hover = mouse ? hitAt(hits, mouse.x, mouse.y) : null;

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
  for (const d of dets) {
    const [fx, fy, w] = foot.get(d.id);
    const p = players.get(d.id);
    const side = d.role === "referee" ? null : (p?.side ?? d.side);
    const isCar = d.id === a?.carrier;
    const rx = Math.max(10, w * 0.75) * (isCar ? 1.1 : 1), ry = rx * 0.32;
    ctx.globalAlpha = dim(d.id) ? 0.35 : 1;
    ctx.fillStyle = side ? `rgba(${mk[side].rgb},0.42)` : "rgba(242,244,238,0.22)";
    ctx.beginPath(); ctx.ellipse(fx, fy, rx, ry, 0, 0, Math.PI * 2); ctx.fill();
    const isPress = d.id === a?.pressure?.id;
    const ring = isCar ? COL.amber : isPress ? COL.press : d.id === selectedId || d.id === hover?.id ? COL.chalk : null;
    if (ring) {
      ctx.strokeStyle = ring; ctx.lineWidth = Math.max(2, 2.6 * sc);
      if (isPress) ctx.setLineDash([5 * sc, 4 * sc]);
      ctx.beginPath(); ctx.ellipse(fx, fy, rx * 1.35, ry * 1.35, 0, 0, Math.PI * 2); ctx.stroke();
      ctx.setLineDash([]);
    }
    ctx.globalAlpha = 1;
    if (d.id === selectedId) {          // the selected player's speed and distance under his feet
      const x = totals(speedSeries(run, d.id), t);
      const txt = `${x.now != null ? (x.now * 3.6).toFixed(0) : "–"} km/h · ${Math.round(x.dist)} m`;
      chip(ctx, fx, fy + ry * 2 + 18 * sc, txt, Math.max(0.8, sc), { ink: COL.chalk });
    }
    if (isPress && layers.pressure && d.id !== selectedId) chip(ctx, fx, fy + ry * 2 + 18 * sc, `${a.pressure.dist} m`, Math.max(0.8, sc), { ink: COL.press });
    const name = label(p);
    if (layers.names && d.role !== "referee" && name && !dim(d.id) && d.id !== hover?.id && (p.name || d.id === selectedId || isCar)) {
      chip(ctx, fx, d.box[1] * sy - 6, name, Math.max(0.8, sc),
        { badge: p?.name && p.number != null ? String(p.number) : null, badgeColor: teamColor(side) });
    }
  }
  const ball = ballAt(a, frame);
  if (ball && Hinv) {
    const b = toScreen(...ball);
    if (b) {
      ctx.fillStyle = COL.amber; ctx.strokeStyle = "#050a07"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.moveTo(b[0], b[1] - 12 * sc); ctx.lineTo(b[0] - 6 * sc, b[1] - 22 * sc); ctx.lineTo(b[0] + 6 * sc, b[1] - 22 * sc); ctx.closePath();
      ctx.fill(); ctx.stroke();
    }
  }
  if (hover) {                        // hover label: who this is, without opening the panel
    const s = Math.max(0.8, sc), y = hover.top - 6;
    if (hover.role === "referee") chip(ctx, hover.x, y, "Referee", s);
    else {
      const side = players.get(hover.id)?.side;
      const named = players.get(hover.id)?.name;
      chip(ctx, hover.x, y, named ? nameOf(run, hover.id) : tagOf(run, hover.id), s,
        { badge: named ? tagOf(run, hover.id) : " ", badgeColor: teamColor(side) });
    }
  }
  return { hits, hover };
}

export default function Stage({ run, t, layers, selectedId, onPick, videoRef, videoSrc, onVideoError, children }) {
  const canvasRef = useRef(null);
  const hitsRef = useRef([]);
  const marker = useRef({ carrier: undefined, start: 0 });
  const mouse = useRef(null);
  const repaint = useRef(() => {});

  // redraw on every render; when the ball changes hands, run the line-marker until the marks are complete
  useEffect(() => {
    const c = canvasRef.current; if (!c) return;
    const carrier = analyticsAt(run.analytics, t)?.carrier ?? null;
    if (carrier !== marker.current.carrier) marker.current = { carrier, start: performance.now() };
    let id;
    const once = () => {
      const p = reduceMotion() ? 1 : Math.min(1, (performance.now() - marker.current.start) / DRAW_MS);
      const { hits, hover } = draw(c, run, t, layers, selectedId, ease(p), mouse.current);
      hitsRef.current = hits;
      c.style.cursor = hover && hover.role !== "referee" ? "pointer" : "";
      return p;
    };
    const paint = () => { if (once() < 1) id = requestAnimationFrame(paint); };
    repaint.current = once;           // the pointer moving over a paused clip redraws without a re-render
    paint();
    return () => cancelAnimationFrame(id);
  });

  const at = (e) => { const r = canvasRef.current.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };
  const click = (e) => {
    const { x, y } = at(e);
    const hit = hitAt(hitsRef.current, x, y, { refs: false });
    onPick(hit ? hit.id : null);
  };
  const move = (e) => { mouse.current = at(e); repaint.current(); };
  const leave = () => { mouse.current = null; repaint.current(); };

  const [aw, ah] = [run.manifest.width, run.manifest.height];
  return (
    <div className="frame" style={{ "--ar": `${aw} / ${ah}`, "--arn": aw / ah }}>
      <video ref={videoRef} src={videoSrc} playsInline muted preload="auto" onError={onVideoError} />
      <canvas
        className="layer"
        ref={canvasRef}
        onClick={click}
        onMouseMove={move}
        onMouseLeave={leave}
        role="img"
        aria-label="Tactical overlay: players, the ball, the offside line and pressure on the ball. Point at a player to see who it is; click to open their panel."
      />
      {children}
    </div>
  );
}
