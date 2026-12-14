// One way of naming teams and players everywhere: the live pitch, the on-ball box, the panels.
// Teams go by their kit colour, measured from the clip ("White kit", "Green kit"): home and
// away can't be told from the footage. Players with a known shirt number go by it; the rest get
// a short tag from their kit's initial (W1, W2… / G1, G2…) in a fixed order, so the same player
// has the same tag on every screen.

/** "White kit", from the run's measured kits; "Team A" / "Team B" if the kits weren't measured. */
export function teamName(run, side) {
  const k = run.manifest.kits?.[side];
  return k?.name ? `${k.name} kit` : side === "home" ? "Team A" : "Team B";
}

/** The kit's measured colour as CSS rgb(), or null. */
export function kitColour(run, side) {
  const c = run.manifest.kits?.[side]?.rgb;
  return c ? `rgb(${c.join(",")})` : null;
}

function letters(run) {
  const k = run.manifest.kits || {};
  const h = k.home?.name?.replace(/^(Light|Dark) /, "")[0], a = k.away?.name?.replace(/^(Light|Dark) /, "")[0];
  return h && a && h !== a ? { home: h, away: a } : { home: "A", away: "B" };
}

const cache = new WeakMap();

function tags(run) {
  const players = run.manifest.players;
  let m = cache.get(players);
  if (!m) {
    m = new Map();
    const L = letters(run);
    for (const side of ["home", "away"]) {
      players.filter((p) => p.side === side).sort((a, b) => a.id - b.id).forEach((p, i) => m.set(p.id, `${L[side]}${i + 1}`));
    }
    cache.set(players, m);
  }
  return m;
}

/** Short tag for the pitch: the shirt number if known, else W7 / G3. */
export function tagOf(run, id) {
  const p = run.playersById.get(id);
  if (p?.number != null) return String(p.number);
  return tags(run).get(id) ?? "?";
}

/** Display name: the player's name if known, else "#7", else the tag. */
export function nameOf(run, id) {
  const p = run.playersById.get(id);
  if (p?.name) return p.name;
  if (p?.number != null) return `#${p.number}`;
  return tags(run).get(id) ?? `Player ${id}`;
}

// Team markers are red or blue (kit colours themselves can vanish on grass: neon green, white).
// A red-ish or blue-ish kit gets the matching marker; otherwise the first team is red.
const MARKER = { red: { hex: "#ff4d63", rgb: "255,77,99" }, blue: { hex: "#4f8cff", rgb: "79,140,255" } };
const LEAN = { Red: "red", Maroon: "red", Orange: "red", Pink: "red", Blue: "blue", Navy: "blue", Teal: "blue", Purple: "blue" };
const mcache = new WeakMap();

/** { home: {hex, rgb}, away: {hex, rgb} } for this clip's two teams. */
export function markers(run) {
  const key = run.manifest;
  if (mcache.has(key)) return mcache.get(key);
  const lean = (side) => LEAN[run.manifest.kits?.[side]?.name?.replace(/^(Light|Dark) /, "")];
  const h = lean("home"), a = lean("away");
  const homeRed = h === "red" || a === "blue" || (h !== "blue" && a !== "red");
  const out = homeRed ? { home: MARKER.red, away: MARKER.blue } : { home: MARKER.blue, away: MARKER.red };
  mcache.set(key, out);
  return out;
}
