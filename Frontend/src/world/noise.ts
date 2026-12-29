/** Small seeded noise helpers, so the landscape is the same for every viewer. */

export const clamp = (value: number, low = 0, high = 1) => Math.min(high, Math.max(low, value));
export const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
export const smoothstep = (from: number, to: number, value: number) => {
  const t = clamp((value - from) / (to - from));
  return t * t * (3 - 2 * t);
};

export const seededRandom = (seed: number) => () => {
  seed = (seed + 0x6d2b79f5) | 0;
  let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const hash = (x: number, y: number) => {
  let h = Math.imul(x, 374761393) + Math.imul(y, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};

/** Smooth value noise from 0 to 1. */
export const noise = (x: number, y: number) => {
  const cellX = Math.floor(x);
  const cellY = Math.floor(y);
  const u = smoothstep(0, 1, x - cellX);
  const v = smoothstep(0, 1, y - cellY);
  return lerp(
    lerp(hash(cellX, cellY), hash(cellX + 1, cellY), u),
    lerp(hash(cellX, cellY + 1), hash(cellX + 1, cellY + 1), u),
    v
  );
};

export const fractal = (x: number, y: number, octaves: number) => {
  let sum = 0;
  let total = 0;
  for (let octave = 0, size = 1; octave < octaves; octave++, size /= 2) {
    sum += noise(x + octave * 17.3, y - octave * 9.1) * size;
    total += size;
    x *= 2.03;
    y *= 2.03;
  }
  return sum / total;
};

/** Sharp crests with smooth valleys, for mountains. */
export const ridges = (x: number, y: number, octaves: number) => {
  let sum = 0;
  let total = 0;
  for (let octave = 0, size = 1; octave < octaves; octave++, size *= 0.48) {
    const crest = 1 - Math.abs(2 * noise(x + octave * 31.7, y + octave * 11.9) - 1);
    sum += crest * crest * size;
    total += size;
    x *= 2.1;
    y *= 2.1;
  }
  return sum / total;
};
