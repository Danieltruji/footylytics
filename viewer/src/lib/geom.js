// Pitch geometry: homography maths and the standard line template.

export const PITCH = { L: 105, W: 68 };

export function invert3(m) {
  const [a, b, c] = m[0], [d, e, f] = m[1], [g, h, i] = m[2];
  const A = e * i - f * h, B = -(d * i - f * g), C = d * h - e * g;
  const det = a * A + b * B + c * C;
  if (Math.abs(det) < 1e-12) return null;
  return [
    [A / det, -(b * i - c * h) / det, (b * f - c * e) / det],
    [B / det, (a * i - c * g) / det, -(a * f - c * d) / det],
    [C / det, -(a * h - b * g) / det, (a * e - b * d) / det],
  ];
}

/** Pitch -> image for a stored image -> pitch homography H: its inverse, scaled so the depth
 *  term is positive. Some camera angles invert to a negative scale, and then every point
 *  would look as if it were behind the camera (no offside line, no ball marker). */
export function pitchToImage(H) {
  const m = invert3(H);
  if (!m || Math.abs(m[2][2]) < 1e-12) return null;
  const s = m[2][2];
  return m.map((row) => row.map((v) => v / s));
}

/** Apply a 3x3 homography to a point; null if it lands behind the camera. */
export function project(H, x, y) {
  const X = H[0][0] * x + H[0][1] * y + H[0][2];
  const Y = H[1][0] * x + H[1][1] * y + H[1][2];
  const Z = H[2][0] * x + H[2][1] * y + H[2][2];
  if (Z <= 1e-9) return null;
  return [X / Z, Y / Z];
}

/** Painted lines of a standard pitch as polylines in metres (centre origin, +y = far touchline). */
export function pitchLines() {
  const L = PITCH.L / 2, W = PITCH.W / 2;
  const lines = [
    [[-L, -W], [L, -W]], [[-L, W], [L, W]], [[-L, -W], [-L, W]], [[L, -W], [L, W]], [[0, -W], [0, W]],
  ];
  for (const s of [-1, 1]) {
    const x0 = s * L, xp = s * (L - 16.5), xg = s * (L - 5.5);
    lines.push([[x0, -20.16], [xp, -20.16], [xp, 20.16], [x0, 20.16]]);
    lines.push([[x0, -9.16], [xg, -9.16], [xg, 9.16], [x0, 9.16]]);
  }
  const circle = [];
  for (let k = 0; k <= 48; k++) {
    const a = (k / 48) * Math.PI * 2;
    circle.push([9.15 * Math.cos(a), 9.15 * Math.sin(a)]);
  }
  lines.push(circle);
  return lines;
}
