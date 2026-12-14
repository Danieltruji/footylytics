import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Stage from "./components/Stage.jsx";
import LivePitch from "./components/LivePitch.jsx";
import Overview from "./components/Overview.jsx";
import { EventsTab, PlayersTab } from "./components/Tabs.jsx";
import { markers, teamName } from "./lib/labels.js";
import PlayerPanel from "./components/PlayerPanel.jsx";
import { Timeline } from "./components/Timeline.jsx";
import { Download, Pause, Play } from "./components/icons.jsx";
import { indexAt, loadIndex, loadRun } from "./lib/data.js";
import {
  applyCorrections, countCorrections, downloadCorrections, emptyCorrections, loadCorrections, saveCorrections,
} from "./lib/corrections.js";

const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}.${Math.floor((s % 1) * 10)}`;

export default function App() {
  const [index, setIndex] = useState(null);
  const [runName, setRunName] = useState(null);
  const [raw, setRaw] = useState(null);
  const [error, setError] = useState(null);
  const [corrections, setCorrections] = useState(null);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [mode, setMode] = useState("pitch");
  const [layers, setLayers] = useState({ line: true, pressure: true, names: true });
  const [selected, setSelected] = useState(null);
  const [tab, setTab] = useState("overview");
  const videoRef = useRef(null);
  const clock = useRef({ last: 0 });

  useEffect(() => {
    loadIndex().then((ix) => { setIndex(ix); setRunName(ix[0]?.name ?? null); }).catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!runName) return;
    setRaw(null); setSelected(null); setT(0); setPlaying(false);
    loadRun(runName)
      .then((r) => {
        setRaw(r);
        setCorrections(loadCorrections(runName));
        setMode(r.manifest.video ? "video" : "pitch");
      })
      .catch((e) => setError(e.message));
  }, [runName]);

  const run = useMemo(() => (raw && corrections ? applyCorrections(raw, corrections) : null), [raw, corrections]);

  // open each clip on its first moment with a player on the ball, so the analysis is visible at once
  useEffect(() => {
    if (!raw) return;
    // the run-up to the first detected pass: the passer is a tracked player, not whoever is nearest the ball
    // the run-up to the first pass after 5 s: the passer is a tracked player, and the "up to now"
    // statistics already have a few seconds behind them on the opening screen
    const pass = raw.events.find((e) => e.type === "pass" && e.from_id != null && e.t >= 5)
      || raw.events.find((e) => e.type === "pass" && e.from_id != null);
    const lead = pass && raw.analytics.find((r) => r.t >= pass.t - 1.5 && r.carrier === pass.from_id && r.options?.length);
    const start = lead?.t ?? raw.analytics.find((r) => r.carrier != null && r.options?.length)?.t ?? 0;
    setT(start);
    const v = videoRef.current;
    if (raw.manifest.video && v) {
      const go = () => { v.currentTime = start; };
      if (v.readyState >= 1) go(); else v.addEventListener("loadedmetadata", go, { once: true });
    }
  }, [raw]);
  const duration = useMemo(() => {
    if (!raw) return 1;
    const f = raw.frames;
    return f.length ? f.at(-1).t + (f.length > 1 ? f[1].t - f[0].t : 0.08) : 1;
  }, [raw]);

  // the clock: the video's own time when there is footage, otherwise our own
  useEffect(() => {
    let id;
    const tick = (now) => {
      if (mode === "video" && videoRef.current) {
        setT(videoRef.current.currentTime);
      } else if (playing) {
        const dt = clock.current.last ? (now - clock.current.last) / 1000 : 0;
        setT((x) => {
          const nx = x + dt * speed;
          if (nx >= duration) { setPlaying(false); return duration; }
          return nx;
        });
      }
      clock.current.last = now;
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(id);
  }, [mode, playing, speed, duration]);

  useEffect(() => {
    const v = videoRef.current;
    if (mode !== "video" || !v) return;
    v.playbackRate = speed;
    if (playing) v.play().catch(() => setPlaying(false)); else v.pause();
  }, [playing, speed, mode]);

  const seek = useCallback((s) => {
    const x = Math.max(0, Math.min(duration, s));
    setT(x);
    if (mode === "video" && videoRef.current) videoRef.current.currentTime = x;
  }, [duration, mode]);

  const updateCorrections = (c) => { setCorrections(c); saveCorrections(c); };

  // keyboard: space plays, arrows step a frame
  useEffect(() => {
    const key = (e) => {
      const el = e.target instanceof Element ? e.target : null;
      if (el?.closest("input, select, textarea")) return;
      if (e.code === "Space") {
        if (el?.closest("button")) return;            // space on a focused button presses that button
        e.preventDefault(); setPlaying((p) => !p);
      }
      if (e.code === "ArrowRight") seek(t + 0.08);
      if (e.code === "ArrowLeft") seek(t - 0.08);
      if (e.code === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [t, seek]);

  if (error) return <div className="loading" role="alert">{error}</div>;
  if (!run) return <div className="loading">Loading match…</div>;

  const m = run.manifest;
  const homeName = teamName(run, "home"), awayName = teamName(run, "away");
  const nCorr = countCorrections(corrections);
  const toggle = (k) => setLayers((l) => ({ ...l, [k]: !l[k] }));
  // the player section follows the selected player, else the most recent player on the ball
  let focusId = selected;
  if (focusId == null) {
    for (let k = indexAt(run.analytics, t); k >= 0; k--) if (run.analytics[k].carrier != null) { focusId = run.analytics[k].carrier; break; }
  }

  return (
    <div className="app" style={{ "--home": markers(run).home.hex, "--away": markers(run).away.hex }}>
      <header className="topbar">
        <div className="brand">Footy<b>lytics</b></div>
        {index?.length > 1 ? (
          <select aria-label="Choose a clip" value={runName} onChange={(e) => setRunName(e.target.value)}>
            {index.map((r) => <option key={r.name} value={r.name}>{r.name}</option>)}
          </select>
        ) : <span className="corr">{run.name}</span>}
        {mode === "pitch" && (
          <span className="badge-data" title={m.video ? "Showing the data on a pitch" : "This footage can't be published, so the clip plays as data on a pitch"}>Data only</span>
        )}
        <span className="spacer" />
        {nCorr > 0 && (
          <div className="corr" role="status">
            <span><b>{nCorr}</b> correction{nCorr > 1 ? "s" : ""} applied</span>
            <button className="btn" onClick={() => downloadCorrections(corrections)}><Download /> Export</button>
            <button className="btn" onClick={() => updateCorrections(emptyCorrections(run.name))}>Clear</button>
          </div>
        )}
      </header>

      <div className="cols">
        <section className={`leftcol ${mode}`} aria-label="Match video and live pitch">
          {mode === "video" ? (
            <main className="stage">
              <Stage
                run={run} t={t} layers={layers} selectedId={selected} onPick={setSelected}
                videoRef={videoRef} videoSrc={`/runs/${run.name}/${m.video}`}
                onVideoError={() => setMode("pitch")}
              />
            </main>
          ) : (
            <LivePitch run={run} t={t} layers={layers} selectedId={selected} onPick={setSelected}
              homeName={homeName} awayName={awayName} />
          )}

          <div className="transport">
            <div className="controls">
              <button className="iconbtn play" onClick={() => setPlaying((p) => !p)} aria-label={playing ? "Pause" : "Play"}>
                {playing ? <Pause /> : <Play />}
              </button>
              <span className="clock">{fmt(t)} / {fmt(duration)}</span>
              <button className="pill" onClick={() => setSpeed((s) => (s === 1 ? 2 : s === 2 ? 0.5 : 1))} aria-label={`Playback speed ${speed}×, change`}>{speed}×</button>
              <span className="spacer" />
              <div className="group" role="group" aria-label="Overlay layers">
                <button className="pill" onClick={() => toggle("line")} aria-pressed={layers.line}>Offside line</button>
                <button className="pill" onClick={() => toggle("pressure")} aria-pressed={layers.pressure}>Pressure</button>
                <button className="pill" onClick={() => toggle("names")} aria-pressed={layers.names}>Names</button>
              </div>
              {m.video && (
                <button className="pill" onClick={() => setMode((x) => (x === "video" ? "pitch" : "video"))}>
                  {mode === "video" ? "Pitch view" : "Video view"}
                </button>
              )}
            </div>
            <div className="scrub">
              <Timeline run={run} duration={duration} onSeek={seek} homeName={homeName} awayName={awayName} />
              <input
                type="range" min="0" max={duration} step="0.04" value={t} style={{ "--p": `${(t / duration) * 100}%` }}
                onChange={(e) => seek(Number(e.target.value))} aria-label="Scrub through the clip"
              />
            </div>
          </div>

          {mode === "video" && (
            <LivePitch run={run} t={t} layers={layers} selectedId={selected} onPick={setSelected}
              homeName={homeName} awayName={awayName} />
          )}
        </section>

        <aside className="rightcol" aria-label="Match overview and player">
          <section className="block overview">
            <div className="tabs" role="tablist" aria-label="Match views">
              {["overview", "players", "events"].map((k) => (
                <button key={k} role="tab" className="tab" aria-selected={tab === k} onClick={() => setTab(k)}>
                  {k[0].toUpperCase() + k.slice(1)}
                </button>
              ))}
            </div>
            {tab === "overview" ? (
              <Overview run={run} t={t} duration={duration} homeName={homeName} awayName={awayName} />
            ) : tab === "players" ? (
              <PlayersTab run={run} t={t} selectedId={selected} onPick={setSelected} />
            ) : (
              <EventsTab run={run} t={t} onSeek={seek} />
            )}
          </section>

          <section className="block playerblock" aria-label="Player">
            {focusId != null ? (
              <PlayerPanel key={focusId} run={run} id={focusId} t={t} duration={duration}
                pinned={selected != null} onClose={() => setSelected(null)} />
            ) : (
              <p className="empty pad">Nobody has had the ball yet. Click a player on the video or the live pitch to see their numbers.</p>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
