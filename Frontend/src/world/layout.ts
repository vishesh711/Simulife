/**
 * Where everything is. Units are metres, +x is east and +z is south.
 *
 * Down the river there are three places where a village can stand. They have the same lie of the
 * land, every second one turned around, like bends of one valley. So all spots in this file are
 * given as if for the first village, and `inWorld` turns them into where they really are.
 */

import { clamp, fractal, ridges, smoothstep } from './noise';

export interface Point {
  x: number;
  z: number;
}

/** A place to stand or sit. `heading` 0 looks south, growing towards the east. */
export interface Spot extends Point {
  heading: number;
}

export type Place = 'village_center' | 'river' | 'forest' | 'fields' | 'mountains';

export const headingTo = (from: Point, to: Point) => Math.atan2(to.x - from.x, to.z - from.z);
export const distance = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.z - b.z);
const facing = (x: number, z: number, targetX: number, targetZ: number): Spot => ({
  x,
  z,
  heading: headingTo({ x, z }, { x: targetX, z: targetZ }),
});

/** The places for villages, in the order in which the engine numbers them. `side` -1 swaps north and south. */
export const SITES = [{ z: 0, side: 1 }, { z: 165, side: -1 }, { z: 330, side: 1 }];
/** Halfway between two places */
export const HALFWAY = 82.5;
export const siteAt = (z: number) => (z < HALFWAY ? 0 : z < 3 * HALFWAY ? 1 : 2);
/** How far north or south of the middle of its own place something is */
export const local = (z: number) => {
  const site = SITES[siteAt(z)];
  return site.side * (z - site.z);
};
export const inWorld = (site: number, { x, z, heading = 0 }: Point & { heading?: number }): Spot => {
  const { z: middle, side } = SITES[site];
  return { x, z: middle + side * z, heading: side > 0 ? heading : Math.PI - heading };
};

export const FIRE: Point = { x: 0, z: 0 };
export const WELL: Point = { x: -6.5, z: -6.5 };
export const BENCH: Point = { x: -8, z: 4.5 };
export const TABLE: Point = { x: 7.5, z: 4.8 };
export const STUMP: Point = { x: 21, z: -15 };
/** A dead tree at the edge of the forest, where people climb when something is after them */
export const OLD_TREE: Point = { x: 24.8, z: -17.4 };
export const HIDE_RACK: Point = { x: -6.6, z: 8.2 };
export const KILN: Point = { x: -10.4, z: 6.7 };
export const FURNACE: Point = { x: -9.3, z: 9.4 };
export const CART: Point = { x: 12.6, z: 10.2 };
export const LAW_STONE: Point = { x: 4.4, z: -7.6 };
export const PEN = { x: 23, z: 29.5, width: 10, depth: 7 };

/** Hides on poles near the fire, where people sit out the rain */
export const AWNINGS: Spot[] = [facing(7.7, -0.4, 0, 0), facing(-13.2, 3.4, 0, 0), facing(-2.7, -9.4, 0, 0), facing(-6.8, 13.6, 0, 0)];
/** A roof on tall posts, big enough for the whole village */
export const ROOF = { x: -10.2, z: -2.7, width: 7.4, depth: 4.6 };

/** Homes stand in a ring around the fire, leaving room for the paths out. */
export const HUTS = [-26, 27, -56, 84, 146, -126].map((degrees, index) => {
  const angle = (degrees * Math.PI) / 180;
  const reach = 15 + (index % 3) * 0.7;
  const x = Math.sin(angle) * reach;
  const z = -Math.cos(angle) * reach;
  return { x, z, heading: headingTo({ x, z }, FIRE), radius: 2.5 + (index % 2) * 0.35 };
});

export const FIELD = { x: 28, z: 16, width: 17, depth: 13 };

const RIVER_HALF_WIDTH = 5.5;
export const WATER_LEVEL = -0.75;
/** From the middle of the river to dry feet */
export const SHORE = 7.35;
/** The middle of the river, anywhere in the world. */
export const riverX = (z: number) => -36 + 5 * Math.sin(local(z) * 0.035) + 24 * Math.sin(local(z) * 0.006);

/** The paths leading out of the village, from its edge to each place. */
export const PATHS: Record<Exclude<Place, 'village_center'>, [Point, Point]> = {
  river: [{ x: -10, z: 0.5 }, { x: -25, z: 2 }],
  forest: [{ x: 9, z: -6 }, { x: 19, z: -13 }],
  fields: [{ x: 9.5, z: 4 }, { x: 18, z: 11 }],
  mountains: [{ x: 0.5, z: -9.5 }, { x: 1, z: -31 }],
};

const nearSegment = (x: number, z: number, [a, b]: [Point, Point]) => {
  const dx = b.x - a.x;
  const dz = b.z - a.z;
  const along = clamp(((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz));
  return Math.hypot(x - a.x - dx * along, z - a.z - dz * along);
};

/** The height of the land, anywhere in the world. */
export const heightAt = (x: number, worldZ: number) => {
  const z = local(worldZ);
  const reach = Math.hypot(x, z);
  const north = -z / Math.max(reach, 1);
  const fromRiver = Math.abs(x - riverX(z));

  let height = (fractal(x * 0.045, z * 0.045, 3) - 0.5) * 1.3 * smoothstep(9, 30, reach);
  height += smoothstep(24, 80, -z) * 5 * smoothstep(8, 30, fromRiver);
  const rise = smoothstep(85, 420, reach) * (0.22 + 0.78 * smoothstep(-0.35, 0.8, north));
  height += rise * smoothstep(12, 110, fromRiver) * (ridges(x * 0.0052, z * 0.0052, 6) * 190 + 12);

  const bank = smoothstep(RIVER_HALF_WIDTH - 2.5, RIVER_HALF_WIDTH + 4, fromRiver);
  return bank * height + (1 - bank) * -2.2;
};

/** How worn the ground is: 1 is bare earth, 0 untouched grass. The field comes on top once there is one. */
export const bareGround = (x: number, z: number) => {
  const ragged = (fractal(x * 0.55, z * 0.55, 3) - 0.5) * 3.2;
  let bare = 1 - smoothstep(4.5, 7.5, Math.hypot(x, z) + ragged);
  for (const path of [...Object.values(PATHS), [FIRE, PATHS.mountains[0]] as [Point, Point]]) {
    bare = Math.max(bare, 0.9 * (1 - smoothstep(0.5, 1.7, nearSegment(x, z, path) + ragged * 0.35)));
  }
  for (const hut of HUTS) {
    const path = 1 - smoothstep(0.4, 1.5, nearSegment(x, z, [hut, FIRE]) + ragged * 0.35);
    bare = Math.max(bare, 0.85 * path, 1 - smoothstep(0, 1.4, distance({ x, z }, hut) - hut.radius + ragged * 0.3));
  }
  for (const spot of AWNINGS) bare = Math.max(bare, 0.8 * (1 - smoothstep(1.7, 2.6, distance({ x, z }, spot) + ragged * 0.3)));
  const aside = Math.max(Math.abs(x - ROOF.x) - ROOF.width / 2, Math.abs(z - ROOF.z) - ROOF.depth / 2);
  bare = Math.max(bare, 0.8 * (1 - smoothstep(-0.2, 0.8, aside + ragged * 0.3)));
  for (const spot of [BENCH, TABLE, WELL]) {
    bare = Math.max(bare, 0.8 * (1 - smoothstep(1, 2.6, distance({ x, z }, spot) + ragged * 0.4)));
  }
  bare = Math.max(bare, 0.75 * (1 - smoothstep(1.5, 5, distance({ x, z }, STUMP) + ragged)));
  bare = Math.max(bare, 0.9 * (1 - smoothstep(SHORE + 0.2, SHORE + 2.2, Math.abs(x - riverX(z)) + ragged * 0.4)));
  return bare;
};

export const inField = (x: number, z: number, margin = 0) =>
  Math.abs(x - FIELD.x) < FIELD.width / 2 + margin && Math.abs(z - FIELD.z) < FIELD.depth / 2 + margin;

export const SEAT_HEIGHT = 0.44;
const SEATS = 8;
export const fireSeat = (index: number): Spot => {
  const row = Math.floor(index / SEATS);
  const angle = ((index % SEATS) + row / 2 + 0.5) * ((2 * Math.PI) / SEATS);
  const reach = 2.7 + row * 1.7;
  return facing(Math.sin(angle) * reach, Math.cos(angle) * reach, 0, 0);
};
export const FIRE_SEATS = Array.from({ length: SEATS }, (_, index) => fireSeat(index));

export const doorOf = (person: number): Spot => {
  const hut = HUTS[person % HUTS.length];
  const neighbour = Math.floor(person / HUTS.length);
  const reach = hut.radius + 1.3 + neighbour * 0.9;
  return { x: hut.x + Math.sin(hut.heading) * reach, z: hut.z + Math.cos(hut.heading) * reach, heading: hut.heading };
};
export const insideHut = (person: number): Spot => ({ ...HUTS[person % HUTS.length] });

/** A bench beside each hut's door. */
export const restingSeat = (person: number): Spot => {
  const hut = HUTS[person % HUTS.length];
  const side = Math.floor(person / HUTS.length) % 2 ? -1 : 1;
  const angle = hut.heading + side * 0.75;
  const reach = hut.radius + 0.45;
  return { x: hut.x + Math.sin(angle) * reach, z: hut.z + Math.cos(angle) * reach, heading: angle };
};

const atBank = (z: number): Spot => ({ x: riverX(z) + SHORE, z, heading: -Math.PI / 2 });

/** How high the water stands. `river` runs from -1, almost dry, to 1, far over its banks. */
export const waterLevel = (river: number) => WATER_LEVEL + (river > 0 ? 0.85 : 1.1) * river;

/** Moves a spot on the bank to where the water ends today. */
export const atTheWater = (spot: Spot, river: number): Spot => {
  if (Math.abs(river) < 0.05) return spot;
  const middle = riverX(spot.z);
  let x = middle + 3;
  while (x < middle + 17 && heightAt(x, spot.z) < waterLevel(river) + 0.12) x += 0.25;
  return { ...spot, x: x + 0.35 };
};

/** Somewhere along the bank, a little apart from the others there. */
export const alongTheBank = (index: number): Spot => atBank(1.5 + (index % 2 ? 1 : -1) * Math.ceil(index / 2) * 1.9);
/** Where people pile up earth against the river, from one end to the other */
export const DYKE = { from: -15, to: 17, reach: SHORE + 2.3 };
/** Behind the wall they are building */
export const atTheDyke = (index: number): Spot => {
  const spot = alongTheBank(index);
  return { ...spot, x: riverX(spot.z) + DYKE.reach + 1.05 };
};
/** In the river up to the knees */
export const inTheRiver = (index: number, river: number): Spot => {
  const spot = atTheWater(alongTheBank(index), river);
  return { ...spot, x: spot.x - 1.9 - 0.7 * (index % 3), heading: 0.9 + index * 1.7 };
};

/** Beside one of the homes, looking at it. */
export const aroundHome = (home: number, index: number): Spot => {
  const hut = HUTS[home];
  const angle = hut.heading + (index % 2 ? 1 : -1) * (0.45 + 0.5 * Math.floor(index / 2));
  const reach = hut.radius + 1.1 + 0.5 * (index % 3);
  return facing(hut.x + Math.sin(angle) * reach, hut.z + Math.cos(angle) * reach, hut.x, hut.z);
};

const OPEN_GROUND: Point[] = [{ x: 4.4, z: 3.6 }, { x: -4.4, z: -1.6 }, { x: 5.2, z: -4.4 }, { x: -4.6, z: 5.6 }, { x: 1.2, z: 6.8 }, { x: 0.4, z: -6.4 }, { x: 11, z: 3.4 }, { x: -7.6, z: 0.9 }];
/** Out in the open between the homes. */
export const inTheOpen = (index: number): Spot => {
  const { x, z } = OPEN_GROUND[index % OPEN_GROUND.length];
  const row = Math.floor(index / OPEN_GROUND.length);
  return { x: x + 1.1 * row, z: z + 0.8 * row, heading: index * 2.4 };
};

const SITTING_ROOM = 5;
/** A dry place to sit, under the big roof if there is one, or else under one of the awnings. */
export const underCover = (index: number, roof: boolean): Spot => {
  if (roof && index < 24) {
    const inner = index < 9;
    const angle = ((inner ? index : index - 9) / (inner ? 9 : 15)) * 2 * Math.PI + 0.3;
    const [wide, deep] = inner ? [1.7, 1.1] : [2.95, 1.75];
    return facing(ROOF.x + Math.sin(angle) * wide, ROOF.z + Math.cos(angle) * deep, ROOF.x, ROOF.z);
  }
  const turn = roof ? index - 24 : index;
  return underAwning(turn % AWNINGS.length, Math.floor(turn / AWNINGS.length), SITTING_ROOM);
};
/** One of `count` places in a circle under one of the awnings. */
export const underAwning = (awning: number, index: number, count: number): Spot => {
  const { x, z, heading } = AWNINGS[awning % AWNINGS.length];
  const angle = heading + ((index + 0.5) / count) * 2 * Math.PI;
  const reach = Math.max(0.75, count * 0.15) + 0.55 * Math.floor(index / count);
  return facing(x + Math.sin(angle) * reach, z + Math.cos(angle) * reach, x, z);
};

/** The spots each kind of work is done at. People doing the same work take different ones. */
export const WORK_SPOTS: Record<string, Spot[]> = {
  water: [atBank(3), atBank(5.5), atBank(0.5)],
  fish: [atBank(-6), atBank(10), atBank(-9), atBank(13)],
  well: [0.7, 2.6, 4.4].map((angle) => facing(WELL.x + Math.sin(angle) * 1.35, WELL.z + Math.cos(angle) * 1.35, WELL.x, WELL.z)),
  hunt: [facing(36, -24, 60, -40), facing(20, -31, 26, -60), facing(39, -12, 70, -16), facing(29, -34, 40, -60)],
  forage: [facing(25, -20, 27, -21), facing(29, -17, 30, -15), facing(23, -24, 22, -26), facing(31, -22, 33, -22)],
  herbs: [facing(18, -22, 17, -24), facing(27, -27, 28, -29), facing(15, -27, 14, -28), facing(33, -18, 35, -18)],
  wood: [facing(STUMP.x - 0.95, STUMP.z + 0.3, STUMP.x, STUMP.z), facing(26, -12.5, 27.2, -12.5)],
  farm: [facing(23.5, 12.8, 25, 12.8), facing(29, 15.4, 31, 15.4), facing(25, 18, 27, 18), facing(33, 20.6, 31, 20.6)],
  build: [HUTS[2], HUTS[3], HUTS[1]].map((hut) => {
    const angle = hut.heading - 0.95;
    const x = hut.x + Math.sin(angle) * (hut.radius + 0.55);
    const z = hut.z + Math.cos(angle) * (hut.radius + 0.55);
    return facing(x, z, hut.x, hut.z);
  }),
  craft: [facing(BENCH.x + 0.1, BENCH.z - 0.85, BENCH.x, BENCH.z), facing(BENCH.x, BENCH.z + 0.85, BENCH.x, BENCH.z)],
  explore: [facing(2, -36, 6, -80), facing(9, -44, 30, -90), facing(-6, -42, -40, -90), facing(3, -52, 0, -120)],
  study: [facing(TABLE.x, TABLE.z - 0.75, TABLE.x, TABLE.z), facing(TABLE.x, TABLE.z + 0.75, TABLE.x, TABLE.z), facing(TABLE.x - 1.05, TABLE.z, TABLE.x, TABLE.z), facing(TABLE.x + 1.05, TABLE.z, TABLE.x, TABLE.z)],
  guard: [facing(4, 12.5, 6, 40), facing(-13, 6, -40, 14), facing(12.5, -9, 40, -30), facing(-4, -13, -10, -40)],
};

/** Work that takes people from spot to spot instead of keeping them at one. */
export const ROAMING = new Set(['hunt', 'forage', 'herbs', 'farm', 'explore', 'guard']);

const MEETING_POINTS: Record<Place, Point[]> = {
  village_center: [{ x: 4.6, z: -2.6 }, { x: -4.8, z: 3.4 }, { x: 2.4, z: 6.4 }, { x: -3.2, z: -5.6 }],
  river: [{ x: -26.5, z: 3.5 }, { x: -26, z: -3 }],
  forest: [{ x: 22, z: -19 }, { x: 28.5, z: -13 }],
  fields: [{ x: 18.2, z: 13 }, { x: 18.2, z: 17 }],
  mountains: [{ x: 1.5, z: -33 }, { x: -3, z: -36 }],
};

/** Where one of `count` people stands in a talk, everyone facing the middle. */
export const talkSpot = (place: Place, meeting: number, index: number, count: number): Spot => {
  const points = MEETING_POINTS[place] ?? MEETING_POINTS.village_center;
  const middle = points[meeting % points.length];
  const angle = 0.6 + meeting + (index / count) * 2 * Math.PI;
  const reach = Math.max(0.62 + count * 0.06, count * 0.13);
  return facing(middle.x + Math.sin(angle) * reach, middle.z + Math.cos(angle) * reach, middle.x, middle.z);
};

/** The stones for the dead stand in a row north of the huts. */
export const stoneOf = (index: number): Point => ({ x: -3.6 - (index % 6) * 1.25, z: -21 - Math.floor(index / 6) * 1.5 + 0.35 * Math.sin(index * 2.3) });
/** Where people stand to remember them. */
export const atTheStones = (index: number): Spot => {
  const x = -2.6 - (index % 7) * 1.05;
  const z = -18.6 + Math.floor(index / 7) * 0.95;
  return facing(x, z, x * 0.8 - 1.2, -21.5);
};

const OBSTACLES: (Point & { radius: number })[] = [
  { ...FIRE, radius: 3.5 },
  { ...WELL, radius: 1.7 },
  { ...BENCH, radius: 1.5 },
  { ...TABLE, radius: 1.4 },
  { ...STUMP, radius: 1.1 },
  { ...OLD_TREE, radius: 0.9 },
  { ...KILN, radius: 1.3 },
  { ...FURNACE, radius: 1.1 },
  { ...HIDE_RACK, radius: 1.1 },
  { ...CART, radius: 1.7 },
  { ...LAW_STONE, radius: 0.8 },
  ...HUTS.map((hut) => ({ x: hut.x, z: hut.z, radius: hut.radius + 0.9 })),
];

/** From a seat or workplace right at an obstacle, the nearest open ground beside it. */
const openGround = (point: Point): Point[] =>
  OBSTACLES.flatMap((obstacle) => {
    const away = distance(point, obstacle);
    if (away >= obstacle.radius || away < 0.1) return [];
    const scale = (obstacle.radius + 0.05) / away;
    return [{ x: obstacle.x + (point.x - obstacle.x) * scale, z: obstacle.z + (point.z - obstacle.z) * scale }];
  }).slice(0, 1);

/** Steps around whatever stands between two points. */
const walkAround = (from: Point, to: Point, depth = 0): Point[] => {
  const dx = to.x - from.x;
  const dz = to.z - from.z;
  const length = Math.hypot(dx, dz);
  if (depth > 4 || length < 0.5) return [];
  for (const obstacle of OBSTACLES) {
    // Going into a home, or stepping up to a seat.
    if (distance(from, obstacle) < obstacle.radius || distance(to, obstacle) < obstacle.radius) continue;
    const along = ((obstacle.x - from.x) * dx + (obstacle.z - from.z) * dz) / length;
    if (along <= 0 || along >= length) continue;
    const aside = ((obstacle.x - from.x) * dz - (obstacle.z - from.z) * dx) / length;
    if (Math.abs(aside) >= obstacle.radius) continue;
    const side = aside > 0 ? -1 : 1;
    const detour = {
      x: obstacle.x + ((side * dz) / length) * (obstacle.radius + 0.25),
      z: obstacle.z - ((side * dx) / length) * (obstacle.radius + 0.25),
    };
    return [...walkAround(from, detour, depth + 1), detour, ...walkAround(detour, to, depth + 1)];
  }
  return [];
};

const placeOf = ({ x, z }: Point): Place => {
  if (x < -20) return 'river';
  if (z < -28 && x < 13) return 'mountains';
  if (x > 14 && z < -9) return 'forest';
  if (x > 17 && z > 6) return 'fields';
  return 'village_center';
};

/** The way from one point to another, along the paths and around obstacles. */
export const route = (from: Point, to: Point): Point[] => {
  const start = placeOf(from);
  const end = placeOf(to);
  const stops: Point[] = [from, ...openGround(from)];
  if (start !== end) {
    if (start !== 'village_center') stops.push(PATHS[start][1], PATHS[start][0]);
    if (end !== 'village_center') stops.push(PATHS[end][0], PATHS[end][1]);
  }
  stops.push(...openGround(to), to);
  let way = stops.flatMap((stop, i) => (i === 0 ? [stop] : [...walkAround(stops[i - 1], stop), stop]));
  for (let pass = 0; pass < 3; pass++) way = roundCorners(way);
  return way;
};

const roundCorners = (points: Point[]) => {
  if (points.length < 3) return points;
  const mix = (a: Point, b: Point, t: number) => ({ x: a.x + (b.x - a.x) * t, z: a.z + (b.z - a.z) * t });
  const inner = points
    .slice(1, -1)
    .flatMap((corner, i) => [mix(points[i], corner, 0.75), mix(corner, points[i + 2], 0.25)]);
  return [points[0], ...inner, points[points.length - 1]];
};

/** Where the way to the neighbours leaves a place: southwards or northwards, as seen from its own middle. */
const GATES = [{ x: 0, z: HALFWAY }, { x: 1, z: -HALFWAY }];

/** The way from a spot in one village to a spot in another, in the world. */
export const journey = (fromSite: number, from: Point, toSite: number, to: Point): Point[] => {
  const way: Point[] = [];
  const step = Math.sign(toSite - fromSite);
  // Between the first and the second place lies the south of both, between the second and the third the north.
  const gate = (a: number, b: number) => GATES[Math.min(a, b) % 2];
  for (let site = fromSite; ; site += step) {
    const enters = site === fromSite ? from : gate(site - step, site);
    const leaves = site === toSite ? to : gate(site, site + step);
    way.push(...route(enters, leaves).map((point) => inWorld(site, point)));
    if (site === toSite) return way;
  }
};
