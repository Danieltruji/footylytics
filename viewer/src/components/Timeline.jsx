/** Spans of the clip where one team had the ball: [{ side, t0, t1 }, ...]. */
function possessionSpans(analytics, duration) {
  const spans = [];
  for (let k = 0; k < analytics.length; k++) {
    const side = analytics[k].poss;
    const t0 = analytics[k].t, t1 = k + 1 < analytics.length ? analytics[k + 1].t : duration;
    const last = spans.at(-1);
    if (last && last.side === side && Math.abs(last.t1 - t0) < 1e-6) last.t1 = t1;
    else spans.push({ side, t0, t1 });
  }
  return spans.filter((s) => s.side === "home" || s.side === "away");
}

/** Possession over the clip, laid over the scrub bar at exactly the scrub's own positions. */
export function Timeline({ run, duration, onSeek, homeName, awayName }) {
  const spans = possessionSpans(run.analytics, duration);
  const name = { home: homeName, away: awayName };
  return (
    <div className="timeline" aria-label="Which team had the ball over the clip">
      {spans.map((s) => (
        <button
          key={`${s.side}${s.t0}`}
          className={`poss ${s.side}`}
          style={{ left: `${(s.t0 / duration) * 100}%`, width: `${((s.t1 - s.t0) / duration) * 100}%` }}
          onClick={() => onSeek(s.t0)}
          aria-label={`${name[s.side]} on the ball from ${s.t0.toFixed(1)} to ${s.t1.toFixed(1)} seconds, jump there`}
          title={`${name[s.side]} possession · ${s.t0.toFixed(1)}–${s.t1.toFixed(1)} s`}
        />
      ))}
    </div>
  );
}
