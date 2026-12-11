// One stroke family, 1.75 px, round caps: drawn here so no glyphs or emoji stand in for icons.
const S = { fill: "none", stroke: "currentColor", strokeWidth: 1.75, strokeLinecap: "round", strokeLinejoin: "round" };

export const Play = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4.5 2.8v10.4L13 8z" {...S} fill="currentColor" /></svg>
);
export const Pause = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3v10M11 3v10" {...S} strokeWidth="2.4" /></svg>
);
export const Close = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 3.5l9 9M12.5 3.5l-9 9" {...S} /></svg>
);
export const Download = () => (
  <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 2.5v8M4.5 7.5L8 11l3.5-3.5M3 13.5h10" {...S} /></svg>
);
