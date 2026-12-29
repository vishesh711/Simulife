import * as THREE from 'three';

export interface SeasonLook {
  grass: THREE.Color;
  leaves: THREE.Color;
  /** Share of leaves still on the trees */
  foliage: number;
  snow: number;
  crops: { color: THREE.Color; height: number };
  flowers: boolean;
  /** Leaves have their autumn colours */
  turning: boolean;
}

const look = (
  grass: string, leaves: string, foliage: number, snow: number, crop: string, height: number, flowers = false
): SeasonLook => ({
  grass: new THREE.Color(grass),
  leaves: new THREE.Color(leaves),
  foliage,
  snow,
  crops: { color: new THREE.Color(crop), height },
  flowers,
  turning: false,
});

const SEASONS: Record<string, SeasonLook> = {
  spring: look('#b4c884', '#c3d68e', 0.85, 0, '#9cc25e', 0.4, true),
  summer: look('#b3bd78', '#a9ba78', 1, 0, '#b9bd62', 0.85, true),
  autumn: { ...look('#bfae72', '#ff9a3c', 0.8, 0, '#d9b45c', 1), turning: true },
  winter: look('#a59d80', '#97826a', 0, 0.35, '#8d7a55', 0),
};

const SNOWY = new Set(['snowy', 'icy']);

const PARCHED = new THREE.Color('#d8b468');

/** `dry` from 0 to 1 is how long it has not rained. */
export const seasonLook = (season: string, weather: string, dry = 0): SeasonLook => {
  const usual = SEASONS[season] ?? SEASONS.spring;
  const base = { ...usual, grass: usual.grass.clone().lerp(PARCHED, 0.85 * dry), leaves: usual.leaves.clone().lerp(PARCHED, 0.35 * dry), flowers: usual.flowers && dry < 0.6 };
  return SNOWY.has(weather) ? { ...base, snow: 1 } : base;
};
