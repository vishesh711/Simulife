/**
 * Plays out the meetings between people and animals: who stands where, who runs, and what the
 * animal does. Like the rest of the day, all of it follows from the data and the hour alone.
 */

import type { Encounter, Species } from '@/services/api';
import { distance, headingTo, inWorld, OLD_TREE, PEN, Point, Spot } from './layout';
import { clamp, lerp, smoothstep } from './noise';

/** Shares of an encounter: the animal is noticed, comes close, strikes, and leaves. */
const NOTICED = 0.14;
const CLOSE = 0.42;
const STRIKE = 0.5;
const LEAVES = 0.72;
const HELP_ARRIVES = 0.46;

/** How near it comes to people who are not hurt, in metres */
const KEEPS_AWAY: Record<Species, number> = { wolf: 4.2, bear: 4.6, lion: 5, boar: 4, snake: 1.1 };
const COMES_FROM: Record<Species, number> = { wolf: 22, bear: 15, lion: 19, boar: 17, snake: 2.2 };

export type BeastDoing = 'walk' | 'run' | 'threaten' | 'strike' | 'stand' | 'graze' | 'dead' | 'coil';

export interface BeastMoment extends Spot {
  id: string;
  species: Species;
  doing: BeastDoing;
  /** Metres per hour of the day, for the legs */
  walked: number;
  size: number;
}

export interface Step {
  /** Shares of the encounter */
  from: number;
  to: number;
  doing: string;
  spot: Spot;
  /** Where they walk or run to meanwhile */
  goal?: Spot;
  up?: number;
}

const ahead = (from: Spot, away: number, aside = 0): Point => ({
  x: from.x + Math.sin(from.heading) * away + Math.cos(from.heading) * aside,
  z: from.z + Math.cos(from.heading) * away - Math.sin(from.heading) * aside,
});
const facing = (from: Point, to: Point): Spot => ({ ...from, heading: headingTo(from, to) });
const blend = (a: Point, b: Point, t: number): Point => ({ x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t) });

const POSES: Record<string, string> = { stands: 'brave', shouts: 'shout', throws: 'throw', shields: 'shield', freezes: 'freeze' };

/** One encounter, set up around the spot where the first person was working. Spots are those of the first village. */
export class Scene {
  /** Faces away from the village, to where the animal comes from */
  private readonly origin: Spot;
  private readonly dead: boolean;

  constructor(readonly encounter: Encounter, spot: Point) {
    const outwards = Math.atan2(spot.x, spot.z);
    this.origin = { ...spot, heading: outwards };
    this.dead = encounter.ending === 'killed';
  }

  /** Where the animal ends up when it comes closest. */
  private get closest(): Point {
    const { animal, people } = this.encounter;
    const victim = people.findIndex(({ hurt }) => hurt);
    if (victim < 0) return ahead(this.origin, KEEPS_AWAY[animal]);
    const at = this.placeOf(people[victim].name);
    return blend(at, ahead(this.origin, 20), animal === 'snake' ? 0.025 : 0.055);
  }

  /** Where somebody is while the animal is near. */
  placeOf(name: string): Point {
    const { people } = this.encounter;
    const index = people.findIndex((person) => person.name === name);
    const person = people[index];
    const aside = index === 0 ? 0 : (index % 2 ? 1 : -1) * (1.1 + 0.5 * index);
    if (person.did === 'runs') return ahead(this.origin, person.hurt ? -4 : -13, aside);
    if (person.did === 'backs') return ahead(this.origin, -2.6, aside);
    if (person.did === 'shields') return ahead(this.origin, 1.5, aside * 0.25);
    if (person.did === 'comes') return ahead(this.origin, 0.7, aside);
    if (person.did === 'climbs') {
      const from = headingTo(OLD_TREE, this.origin) + index;
      return { x: OLD_TREE.x + Math.sin(from) * 0.42, z: OLD_TREE.z + Math.cos(from) * 0.42 };
    }
    return ahead(this.origin, 0, aside);
  }

  /** What someone does from the moment the animal is noticed until it is over. */
  steps(name: string, before: Spot): Step[] {
    const person = this.encounter.people.find((one) => one.name === name)!;
    const { did, hurt } = person;
    const beast = this.closest;
    const place = facing(this.placeOf(name), beast);
    const steps: Step[] = [];
    let at = 0;
    const add = (to: number, doing: string, spot: Spot, goal?: Spot, up?: number) => {
      steps.push({ from: at, to, doing, spot, goal, up });
      at = to;
    };
    const noticing = facing(before, ahead(this.origin, COMES_FROM[this.encounter.animal]));
    const falls = hurt && did !== 'comes' && did !== 'shields';
    const weapon = this.dead || this.encounter.people.length > 1 ? 'brave' : 'shout';
    if (did === 'comes') {
      add(0.16, 'stand', noticing);
      add(HELP_ARRIVES, 'run', before, place);
      add(hurt ? STRIKE : 1, weapon, place);
    } else {
      add(NOTICED, 'stand', noticing);
      if (did === 'runs') {
        add(hurt ? STRIKE - 0.03 : CLOSE, 'run', before, place);
        if (!hurt) add(1, 'freeze', place);
      } else if (did === 'backs') {
        add(CLOSE + 0.1, 'back', before, place);
        if (!hurt) add(1, 'freeze', place);
      } else if (did === 'climbs') {
        add(NOTICED + 0.08, 'run', before, place);
        add(1, 'climb', facing(place, OLD_TREE), undefined, 1.9 + 0.7 * (this.encounter.people[0].name === name ? 1 : 0));
      } else {
        add(NOTICED + 0.07, distance(before, place) > 0.6 ? 'run' : 'stand', before, place);
        add(falls ? STRIKE + 0.02 : 1, POSES[did] ?? 'brave', place);
      }
    }
    if (falls) add(1, 'fallen', place);
    else if (hurt && at < 1) add(1, weapon, place);
    return steps;
  }

  /** Where each of the animals is, given how much of the encounter has passed. It may be over already. */
  beasts(progress: number): BeastMoment[] {
    const { encounter, origin } = this;
    const { animal, count, cubs } = encounter;
    const strikes = encounter.people.some(({ hurt }) => hurt);
    const [far, near] = [COMES_FROM[animal], this.closest];
    const group = Math.min(5, count) + (animal === 'bear' ? cubs : 0);
    const found: BeastMoment[] = [];
    for (let index = 0; index < group; index++) {
      const cub = animal === 'bear' && index >= count;
      const side = index === 0 ? 0 : (index % 2 ? 1 : -1) * Math.ceil(index / 2);
      const start = ahead(origin, far + 1.6 * index, side * 4.5 + 2);
      const lurk = ahead(origin, KEEPS_AWAY[animal] + (cub ? 7 : 0.6 * Math.abs(side)), side * (animal === 'wolf' ? 2.9 : 2.2));
      const goal = index === 0 ? near : lurk;
      const gone = ahead(origin, far * 1.7 + 2 * index, side * 5 - 6);
      const at = (spot: Point, towards: Point, doing: BeastDoing, walked = 0): BeastMoment =>
        ({ ...facing(spot, towards), id: `${encounter.id}:${index}`, species: animal, doing, walked, size: cub ? 0.45 : 1 });
      const middle = this.placeOf(encounter.people[Math.max(0, encounter.people.findIndex(({ hurt }) => hurt))].name);

      if (progress < CLOSE) {
        const t = clamp(progress / CLOSE);
        const eased = animal === 'lion' || animal === 'boar' ? t ** 1.8 : t;
        const spot = blend(start, lurk, eased);
        found.push(at(spot, lurk, animal === 'boar' && t > 0.5 ? 'run' : 'walk', distance(start, lurk) * eased));
      } else if (index === 0 && this.dead && progress > LEAVES - 0.04) {
        found.push(at(blend(goal, ahead(origin, KEEPS_AWAY[animal]), 0.35), middle, 'dead'));
      } else if (progress < LEAVES) {
        const hits = strikes && index === 0;
        const jump = hits ? smoothstep(CLOSE + 0.02, STRIKE - 0.01, progress) : 0;
        const spot = hits ? blend(lurk, goal, jump) : lurk;
        const doing: BeastDoing = animal === 'snake' ? (hits && Math.abs(progress - STRIKE) < 0.03 ? 'strike' : 'coil') : hits && jump > 0.05 ? (jump < 0.9 ? 'run' : 'strike') : 'threaten';
        // Those who wait their turn walk to and fro.
        const pace = animal === 'wolf' && index > 0 ? 0.9 * Math.sin(progress * 34 + index * 2) : 0;
        found.push(at({ x: spot.x + Math.cos(origin.heading) * pace, z: spot.z - Math.sin(origin.heading) * pace }, middle, doing, distance(lurk, goal) * jump));
      } else {
        const t = (progress - LEAVES) / (1.15 - LEAVES);
        if (t > 1) continue;
        const from = strikes && index === 0 ? goal : lurk;
        const spot = blend(from, gone, t);
        const flees = encounter.ending === 'driven off' || this.dead;
        found.push(at(spot, gone, flees && animal !== 'snake' ? 'run' : 'walk', distance(from, gone) * t));
      }
    }
    return found;
  }
}

const nightGoal = ({ place }: Encounter): Point =>
  place === 'pen' ? { x: PEN.x - PEN.width / 2 - 0.8, z: PEN.z } : place === 'fields' ? { x: 26, z: 15 } : { x: -1, z: 12 };

/** Where whoever is awake stands with a burning branch. */
export const nightWatch = (encounter: Encounter): Spot => {
  const goal = nightGoal(encounter);
  return facing({ x: goal.x * 0.75, z: goal.z * 0.75 }, goal);
};

/** What came in the night: along the edge, to the goats or the stores, and away again. */
export const nightVisit = (encounter: Encounter, progress: number): BeastMoment[] => {
  const goal = nightGoal(encounter);
  const from: Point = { x: goal.x * 2.1 + 6, z: goal.z * 1.6 + 6 };
  return Array.from({ length: Math.min(4, encounter.count) }, (_, index): BeastMoment => {
    const shift = { x: index * 1.4, z: (index % 2) * 1.6 };
    const t = smoothstep(0, 0.4, progress) - smoothstep(0.6, 1, progress);
    const spot = { x: lerp(from.x, goal.x, t) + shift.x, z: lerp(from.z, goal.z, t) + shift.z };
    const there = t > 0.98;
    // With nobody awake, it eats in peace.
    const doing: BeastDoing = there ? (encounter.people.length ? 'threaten' : 'graze') : encounter.ending === 'driven off' && progress > 0.6 ? 'run' : 'walk';
    return { ...facing(spot, there ? nightWatch(encounter) : progress < 0.5 ? goal : from), id: `${encounter.id}:${index}`, species: encounter.animal, doing, walked: distance(from, goal) * (progress < 0.5 ? t : 2 - t), size: 1 };
  });
};

export const placed = (village: number, beasts: BeastMoment[]): BeastMoment[] => beasts.map((beast) => ({ ...beast, ...inWorld(village, beast) }));
