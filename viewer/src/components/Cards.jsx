import { analyticsAt, lastEvent } from "../lib/data.js";

function playerLabel(p, fallbackId) {
  if (!p) return { name: `Player ${fallbackId}`, number: null };
  return { name: p.name || (p.number != null ? `${p.side === "home" ? "Home" : "Away"} #${p.number}` : `Player ${p.id}`), number: p.number };
}

const teamVar = (side) => (side === "home" ? "var(--home)" : side === "away" ? "var(--away)" : undefined);

/** Who has the ball and how open each pass is. Speed and pressure live in the stat cells, once. */
export function OnBall({ run, t, homeName, awayName }) {
  const a = analyticsAt(run.analytics, t);
  if (!a || a.carrier == null) {
    return (
      <div className="cell onball">
        <span className="lab">On the ball</span>
        <p className="empty">Nobody has clear control of the ball right now.</p>
      </div>
    );
  }
  const carrier = run.playersById.get(a.carrier);
  const who = playerLabel(carrier, a.carrier);
  const team = carrier?.side === "home" ? homeName : carrier?.side === "away" ? awayName : "Team unknown";
  const best = a.options?.length ? Math.max(...a.options.map((o) => o.p_complete)) : null;
  return (
    <div className="cell onball">
      <div className="who">
        <div className="num" style={{ "--team": teamVar(carrier?.side) }}>{who.number ?? "?"}</div>
        <div style={{ minWidth: 0 }}>
          <div className="name">{who.name}</div>
          <div className="team">{team} · on the ball</div>
        </div>
      </div>
      {a.options?.length ? (
        <div className="options" aria-label="Pass options, chance the pass is completed (model)">
          {a.options.map((o) => {
            const p = playerLabel(run.playersById.get(o.to), o.to);
            const pct = Math.round(o.p_complete * 100);
            return (
              <div className={`opt${o.p_complete === best ? " best" : ""}`} key={o.to}>
                <span className="who2">{p.name}</span>
                <span className="bar"><i style={{ width: `${pct}%` }} /></span>
                <em>{pct}%</em>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="empty">{a.calib === "low" ? "Camera view too uncertain for pass options here." : "No teammate in passing range."}</p>
      )}
    </div>
  );
}

function Cell({ label, value, unit, warn }) {
  const none = value == null;
  return (
    <div className="cell">
      <span className="lab">{label}</span>
      <span className={`val${none ? " none" : warn ? " warn" : ""}`}>
        {none ? "–" : value}{!none && unit ? <small>{unit}</small> : null}
      </span>
    </div>
  );
}

export function Stats({ run, t, homeName, awayName }) {
  const a = analyticsAt(run.analytics, t);
  const defending = a?.poss === "home" ? awayName : a?.poss === "away" ? homeName : "Defending";
  const pass = lastEvent(run.events, t, "pass");
  const shot = lastEvent(run.events, t, "shot");
  const passes = run.events.filter((e) => e.type === "pass" && e.t <= t);
  const offside = passes.filter((e) => e.offside === true).length;
  const sh = a?.shape;
  return (
    <>
      <Cell label="Pressure on ball" value={a?.pressure ? a.pressure.dist : null} unit="m" />
      <Cell label={`${defending} goal-side of ball`} value={sh ? sh.goal_side : null} />
      <Cell label={`${defending} back line from goal`} value={sh ? Math.round(sh.line_from_goal) : null} unit="m" />
      <Cell label={`${defending} block width × depth`} value={sh ? `${Math.round(sh.width)}×${Math.round(sh.depth)}` : null} unit="m" />
      <Cell label="Metres gained, last pass" value={pass?.forward_m != null ? Math.round(pass.forward_m) : null} unit="m" />
      <Cell label="Carrier speed" value={a?.carrier_speed != null ? Math.round(a.carrier_speed * 3.6) : null} unit="km/h" />
      <Cell label="Passes · offside" value={passes.length ? `${passes.length} · ${offside}` : null} warn={offside > 0} />
      <Cell label="xG of the shot" value={shot?.xg != null ? shot.xg.toFixed(2) : null} />
    </>
  );
}

const EVENT_LABEL = { pass: "Pass", turnover: "Turnover", shot: "Shot" };

/** Event marks laid over the scrub bar, at exactly the scrub's own positions. */
export function Timeline({ run, duration, onSeek }) {
  return (
    <div className="timeline">
      {run.events.map((e, k, all) => {
        const off = e.type === "pass" && e.offside === true;
        // labels give way when events crowd together: the mark stays, the word only if there is room
        const room = !all.slice(0, k).some((x) => (e.t - x.t) / duration < 0.07);
        return (
          <button
            key={k}
            className={`ev ${e.type}${off ? " offside" : ""}`}
            style={{ left: `${(e.t / duration) * 100}%` }}
            onClick={() => onSeek(Math.max(0, e.t - 1))}
            aria-label={`${off ? "Offside pass" : EVENT_LABEL[e.type]} at ${e.t.toFixed(1)} seconds, jump there`}
            title={`${off ? "Offside pass" : EVENT_LABEL[e.type]} at ${e.t.toFixed(1)} s${e.xg != null ? ` · xG ${e.xg}` : ""}`}
          >
            <span style={{ visibility: room ? "visible" : "hidden" }}>{off ? "Offside" : EVENT_LABEL[e.type]}</span>
            <i />
          </button>
        );
      })}
    </div>
  );
}
