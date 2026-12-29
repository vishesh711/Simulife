/**
 * Turns the engine's day into where everyone is and what they say at any hour.
 * It only depends on the data and the hour, so every viewer sees the same.
 */

import type { Activity, Agent, Conversation, Day, Encounter, SimulationState } from '@/services/api';
import { BeastMoment, nightVisit, nightWatch, placed, Scene } from './encounters';
import {
  alongTheBank, aroundHome, atTheDyke, atTheStones, atTheWater, AWNINGS, distance, doorOf, FIRE, fireSeat, headingTo, HUTS, insideHut, inTheOpen, inTheRiver, inWorld, journey, Place,
  Point, restingSeat, ROAMING, route, Spot, talkSpot, underAwning, underCover, WORK_SPOTS,
} from './layout';
import type { Ruin } from './village';

const DAWN = 6;
const NIGHTFALL = 22;
const WAKING_SHARE = 0.94; // of the time a day takes to watch; the night passes quickly
const METRES_PER_HOUR = 33; // an easy walk at the normal day length
const BRISK = 48; // those who have to go further start before sunrise
const HURRY = 52; // through the rain
const ROAMING_STOP_HOURS = 1;
const CARRYING_HOURS = 0.75; // from picking something up to setting it down
/** What people fetch again and again instead of standing in one spot, and what they carry it in */
const CARRIED: Record<string, string> = { haul: 'load', dam: 'load', douse: 'skin' };
/** The tools for what people do when trouble comes or while they wait */
const TOOL_FOR: Record<string, string> = { dig: 'farm', rebuild: 'build', brew: 'campfire', mend: 'craft' };
/** What people do sitting under a roof */
const SITTING = new Set(['mend', 'ponder', 'huddle', 'tell', 'cower']);
/** How work looks that somebody has taken out of the rain */
const TAKEN_IN: Record<string, string> = { craft: 'mend', study: 'ponder', rest: 'huddle' };
/** What an activity looks like, if that does not follow from its kind */
const actOf = ({ kind, act, cover }: Activity) => (act === 'craft' ? 'mend' : act || (cover === 'roof' ? TAKEN_IN[kind] ?? '' : ''));
/** How wet somebody gets in an hour of it */
const SOAKING: Record<string, number> = { rainy: 0.45, stormy: 0.8, snowy: 0.15 };
const DRYING = 0.13;
/** Hours until a burning home has burned down */
const BURNS = 1.8;
const CRADLE_AGE = 2; // younger ones stay indoors
const NEWCOMERS_ARRIVE = 15;
const MORNING_BEFORE_THE_FIRST_DAY = 7;

/** The hour of the day, from 6 at dawn to 30 at the next one. */
const hourOf = (progress: number) =>
  progress < WAKING_SHARE
    ? DAWN + (progress / WAKING_SHARE) * (NIGHTFALL - DAWN)
    : NIGHTFALL + ((progress - WAKING_SHARE) / (1 - WAKING_SHARE)) * (24 + DAWN - NIGHTFALL);

/** The hour right now, continuing from when the server last told us. */
export const liveHour = (state: SimulationState, day: number, receivedAt: number, now = Date.now()) => {
  if (day === 0) return MORNING_BEFORE_THE_FIRST_DAY;
  if (day !== state.day) return hourOf(1); // the next day is still on its way
  const elapsed = state.isRunning ? (now - receivedAt) / 1000 / state.daySeconds : 0;
  return hourOf(Math.min(1, state.dayProgress + elapsed));
};

export type Doing = 'walk' | 'stand' | 'talk' | 'campfire' | 'sleep' | string;

export interface Moment extends Spot {
  /** The village they are in, or on the way to */
  village: number;
  doing: Doing;
  /** What to call it, such as "Lara chops firewood" */
  text: string;
  /** Work this person is doing or on the way to, which decides the tool in hand */
  tool: string | null;
  /** Metres walked so far, to place the feet */
  walked: number;
  talk: Talk | null;
  /** Metres above the ground, for those who climbed up somewhere */
  up?: number;
  /** How far an encounter with an animal has come, from 0 to 1 */
  progress?: number;
  /** Today's wound is still to come */
  unhurt?: boolean;
  /** "hide" over the head, or "roof" for those who are out of the weather */
  cover?: string;
  /** Who or what they look at, if it is not whoever talks to them */
  watches?: { beast: string } | { person: string };
}

export interface Talk extends Conversation {
  /** The first line is said once everyone has arrived */
  from: number;
}

interface Stretch {
  village: number;
  from: number;
  to: number;
  doing: Doing;
  text: string;
  tool: string | null;
  spot: Spot;
  way?: { points: Point[]; lengths: number[]; total: number };
  walked: number;
  talk: Talk | null;
  up?: number;
  scene?: Scene;
  whom?: string;
  cover: string;
}

/** After an encounter people need a while before they move on. */
const BREATHER = 0.25;
/** Hours a killed animal is left lying where it fell */
const LEFT_LYING = 1.5;

export class LiveDay {
  readonly talks: Talk[];
  private readonly scenes: Scene[];
  private readonly woundedAt = new Map<string, number>();
  private readonly tracks = new Map<string, Stretch[]>();
  private readonly soaked = new Map<string, number[]>();

  /** `knows` holds what the people of each village have found out, and `roofs` whether they have a big roof. */
  constructor(readonly day: Day, private readonly agents: Agent[], private readonly knows: ReadonlySet<string>[] = [], private readonly roofs: boolean[] = []) {
    this.talks = day.conversations.map((talk) => ({ ...talk, from: talk.start }));
    this.scenes = day.encounters.filter(({ people, id }) => people.length && !id.includes('night')).map((one) => new Scene(one, this.workplaceOf(one)));
    for (const { people, start } of day.encounters) for (const { name, hurt } of people) if (hurt) this.woundedAt.set(name, start + 0.6);
    agents.forEach((agent) => this.tracks.set(agent.name, this.plan(agent)));
  }

  /** The weather at this hour, or null on a day that has none of its own. */
  weatherAt(hour: number) {
    return this.day.sky.find(({ from, to }) => hour >= from && hour < to)?.weather ?? null;
  }

  /** How wet somebody's clothes are, from 0 to 1. */
  wetnessOf(name: string, hour: number) {
    if (!this.soaked.has(name)) {
      let wet = 0;
      const through = Array.from({ length: 96 }, (_, quarter) => {
        const now = DAWN + quarter / 4;
        const moment = this.at(name, now);
        const falls = !moment || moment.doing === 'sleep' || moment.cover === 'roof' ? 0 : (SOAKING[this.weatherAt(now) ?? ''] ?? 0) * (moment.cover === 'hide' ? 0.35 : 1);
        wet = falls ? Math.min(1, wet + falls / 4) : Math.max(0, wet - (DRYING * (moment?.doing === 'campfire' ? 2.5 : 1)) / 4);
        return wet;
      });
      this.soaked.set(name, through);
    }
    const through = this.soaked.get(name)!;
    return through[Math.max(0, Math.min(through.length - 1, Math.floor((hour - DAWN) * 4)))];
  }

  /** Which homes of a village lie in ruins at this hour. */
  ruinsAt(village: number, hour: number): Ruin[] {
    return this.day.wrecks
      .filter((one) => one.village === village && one.built < 1 && (one.at === null || one.at <= hour))
      .map(({ home, kind, at, built }) => ({ home, burnt: kind === 'fire', built: at === null ? built : 0, burning: kind === 'fire' && at !== null && hour < at + BURNS }));
  }

  /** How far the wall along the river has grown at this hour, if people are building one. */
  dykeAt(village: number, hour: number) {
    const building = this.day.activities.filter((one) => one.act === 'dam' && one.village === village && one.start < hour);
    return building.length ? 0.25 + 0.6 * Math.min(1, (hour - building[0].start) / (building[0].end - building[0].start)) : 0;
  }

  /** Where people of a village eat in the evening of this day, once it is time to light a fire there. */
  supperAt(village: number, hour: number): 'fire' | 'awning' | 'roof' {
    const supper = this.day.conversations.find((talk) => talk.village === village && (talk.location === 'roof' || talk.location === 'awning'));
    return supper && hour > supper.start - 1 && hour < supper.end + 1 ? (supper.location as 'roof' | 'awning') : 'fire';
  }

  /** The ruin of the home somebody slept in, once it has happened and until it stands again. */
  private ruinOf(name: string, village: number, hour: number) {
    return this.day.wrecks.find((one) => one.village === village && one.who.includes(name) && one.built < 1 && (one.at === null || one.at <= hour));
  }

  /** Which bed someone has in a village: `bed % HUTS.length` is the roof they sleep under. */
  private bedOf(agent: Agent, village: number, hour = DAWN): number {
    const ruin = this.ruinOf(agent.name, village, hour);
    const host = ruin?.host && ruin.host !== agent.name && this.agents.find(({ name }) => name === ruin.host);
    if (ruin && host && !ruin.who.includes(host.name)) return (this.bedOf(host, village) % HUTS.length) + (2 + ruin.who.indexOf(agent.name)) * HUTS.length;
    const residents = this.agents.filter((other) => other.village === village);
    if (agent.village === village && agent.hut !== null) {
      const family = residents.filter((other) => other.hut === agent.hut);
      return agent.hut + family.indexOf(agent) * HUTS.length;
    }
    // Everyone else shares the places that belong to nobody. Guests come after those who live there.
    const guests = this.agents.filter((other) => other.village !== village && other.guestOf === village);
    const turn = [...residents.filter(({ hut }) => hut === null), ...guests, agent].indexOf(agent);
    const unowned = HUTS.map((_, hut) => hut).filter((hut) => !residents.some((other) => other.hut === hut));
    const places = unowned.length ? unowned : HUTS.map((_, hut) => hut);
    return places[turn % places.length] + Math.floor(turn / places.length) * HUTS.length;
  }

  at(name: string, hour: number): Moment | null {
    const track = this.tracks.get(name);
    if (!track) return null;
    const stretch = track.find((candidate) => hour < candidate.to) ?? track[track.length - 1];
    const { doing, text, tool, talk, village, up, scene, whom, cover } = stretch;
    const more: Partial<Moment> = { up, cover, unhurt: hour < (this.woundedAt.get(name) ?? 0) };
    if (scene) {
      const { start, end, id } = scene.encounter;
      more.progress = Math.min(1, Math.max(0, (hour - start) / (end - start)));
      if (more.progress > 0.06) more.watches = { beast: `${id}:0` };
    }
    if (whom) more.watches = { person: whom };
    if (!stretch.way) return { ...stretch.spot, village, doing, text, tool, talk, walked: stretch.walked, ...more };

    const { points, lengths, total } = stretch.way;
    const walked = total * Math.min(1, Math.max(0, (hour - stretch.from) / (stretch.to - stretch.from)));
    let leg = 0;
    let left = walked;
    while (leg < lengths.length - 1 && left > lengths[leg]) left -= lengths[leg++];
    const [a, b] = [points[leg], points[leg + 1]];
    const t = lengths[leg] ? Math.min(1, left / lengths[leg]) : 1;
    return {
      x: a.x + (b.x - a.x) * t,
      z: a.z + (b.z - a.z) * t,
      heading: headingTo(a, b),
      village,
      doing,
      text,
      tool,
      talk: null,
      walked: stretch.walked + walked,
      ...more,
      ...(doing === 'back' ? { heading: headingTo(b, a) } : {}),
    };
  }

  /** The wild animals people meet at this hour. */
  beastsAt(hour: number): BeastMoment[] {
    return this.day.encounters.flatMap((one) => {
      const progress = (hour - one.start) / (one.end - one.start);
      if (one.id.includes('night')) return progress < 0 || progress > 1 ? [] : placed(one.village, nightVisit(one, progress));
      const scene = this.scenes.find(({ encounter }) => encounter === one);
      const over = one.ending === 'killed' ? one.end + LEFT_LYING : one.end + 0.2;
      if (!scene || progress < 0 || hour > over) return [];
      return placed(one.village, scene.beasts(progress));
    });
  }

  /** What is called out during an encounter right now. */
  callsAt(hour: number) {
    return this.day.encounters.flatMap(({ calls, start, end }) => {
      const share = (hour - start) / (end - start);
      // Everybody shouts at about the same time, some a little later.
      return calls.filter((_, index) => share > 0.2 + index * 0.13 && share < 0.42 + index * 0.13);
    });
  }

  /** Where the first person was working when it happened. */
  private workplaceOf(encounter: Encounter): Point {
    const first = this.day.activities.find((one) => one.agent === encounter.people[0].name && one.start <= encounter.start && one.end > encounter.start);
    const { seat } = first ? this.workSpot(first, 0) : { seat: { x: 27, z: -20 } };
    return seat;
  }

  /** Where someone works, next to the others who do the same. */
  private workSpot(activity: Activity, bed: number) {
    const sameWork = this.day.activities.filter((o) => o.kind === activity.kind && o.start < activity.end && activity.start < o.end && o.village === activity.village);
    const position = [...new Set(sameWork.map(({ agent }) => agent))].indexOf(activity.agent);
    const spots = (activity.kind === 'study' && !this.knows[activity.village]?.has('writing') ? null : WORK_SPOTS[activity.kind]) ?? [restingSeat(bed)];
    // Once every chair at the table is taken, people read in front of their home.
    const seat = activity.kind === 'study' && position >= spots.length ? restingSeat(bed) : standApart(spots, position);
    return { seat: activity.kind === 'water' || activity.kind === 'fish' ? atTheWater(seat, this.day.river) : seat, spots, position };
  }

  /** Which part of the village somebody needs for what they do while they wait or against a trouble. */
  private zoneOf(activity: Activity) {
    const { kind, location, cover, village } = activity;
    const act = actOf(activity);
    const ruin = this.day.wrecks.some((one) => one.village === village);
    if (act === 'campfire' || act === 'brew') return 'fire';
    if (act === 'wade') return 'river';
    if (kind === 'crisis') {
      if (WORK_SPOTS[act]) return act;
      if (location === 'river') return 'bank';
      if (location === 'mountains') return 'explore';
      if (ruin && ['rebuild', 'douse', 'brace', 'haul', 'cower'].includes(act)) return 'ruin';
      return 'open';
    }
    if (act === 'brace' || act === 'tend') return 'home';
    return cover === 'roof' && SITTING.has(act) ? 'roof' : 'open';
  }

  private actSpot(activity: Activity, bed: number): Spot {
    const zone = this.zoneOf(activity);
    const { village } = activity;
    const there = this.day.activities.filter((o) => actOf(o) && o.village === village && o.start < activity.end && activity.start < o.end && this.zoneOf(o) === zone);
    const index = [...new Set(there.map(({ agent }) => agent))].indexOf(activity.agent);
    const { river } = this.day;
    if (zone === 'fire') return fireSeat(index);
    if (zone === 'river') return inTheRiver(index, river);
    if (zone === 'bank' && activity.act === 'dam') return atTheDyke(index);
    if (zone === 'bank') return atTheWater(alongTheBank(index), river);
    if (zone === 'ruin') return aroundHome(this.day.wrecks.find((one) => one.village === village)!.home, index);
    if (zone === 'home') return aroundHome(bed % HUTS.length, there.filter((o) => o.start === activity.start).indexOf(activity) % 4);
    if (zone === 'roof') return underCover(index, this.roofs[village]);
    if (zone === 'open') return inTheOpen(index);
    const spot = standApart(WORK_SPOTS[zone], index);
    return zone === 'water' || zone === 'fish' ? atTheWater(spot, river) : spot;
  }

  /** Where they pick up what they carry. */
  private static sourceOf(act: string, target: Spot, bed: number): Spot {
    if (act === 'dam') return { ...target, x: target.x + 5.5, z: target.z + 1.2, heading: target.heading + Math.PI };
    if (act === 'haul') return doorOf(bed);
    return { x: target.x * 0.45, z: target.z * 0.45, heading: headingTo(target, FIRE) };
  }

  /** The hide on which somebody lies, in front of their home where others can look after them. */
  private sickbed(name: string, village: number, hour: number): Spot {
    const patient = this.agents.find((agent) => agent.name === name);
    const lies = this.day.activities.filter((one) => one.kind === 'lie' && one.village === village && one.start <= hour && one.end > hour);
    const turn = lies.findIndex((one) => one.agent === name);
    if (lies[turn]?.cover === 'roof') return { ...AWNINGS[turn % AWNINGS.length], z: AWNINGS[turn % AWNINGS.length].z + 1.1 * Math.floor(turn / AWNINGS.length) };
    const door = doorOf(patient ? this.bedOf(patient, village) : 0);
    const side = door.heading + Math.PI / 2;
    return { x: door.x + Math.sin(side) * 1.5, z: door.z + Math.cos(side) * 1.5, heading: door.heading + Math.PI / 2 };
  }

  /** The index of the line being said, or -1 before the first one and after the last. */
  static lineAt(talk: Talk, hour: number) {
    const share = (hour - talk.from) / (talk.end - talk.from);
    return share < 0 || share >= 1 ? -1 : Math.floor(share * talk.lines.length);
  }

  private plan(agent: Agent): Stretch[] {
    const { name, age } = agent;
    const activities = this.day.activities.filter((activity) => activity.agent === name);
    const track: Stretch[] = [];
    const firstDay = this.day.day <= 1;
    // Everything is planned as if for the first village, and turned into where it really is at the end.
    let village = activities[0]?.came_from ?? activities[0]?.village ?? agent.guestOf ?? agent.village;
    let index = this.bedOf(agent, village);
    const count = this.agents.length;
    let here = firstDay ? gatheredSpot(index, count) : insideHut(index);
    let hour = DAWN + this.agents.indexOf(agent) * 0.06;
    let walked = 0;
    let cover = '';

    const stay = (until: number, doing: Doing, text: string, tool: string | null = null, talk: Talk | null = null) => {
      if (until > hour) track.push({ from: hour, to: until, village, doing, text, tool, spot: inWorld(village, here), walked, talk, cover });
      hour = Math.max(hour, until);
    };
    const go = (to: Spot, latest: number, text: string, tool: string | null = null, goal = village) => {
      if (goal !== village || distance(here, to) > 0.3) {
        let points = goal === village ? route(here, to).map((point) => inWorld(village, point)) : journey(village, here, goal, to);
        let lengths = points.slice(1).map((point, i) => distance(points[i], point));
        let total = lengths.reduce((sum, length) => sum + length, 0);
        while (goal !== village && lengths.length > 1 && total > (latest - hour) * BRISK) {
          total -= lengths[0];
          [points, lengths] = [points.slice(1), lengths.slice(1)];
        }
        village = goal;
        const pours = ['rainy', 'stormy'].includes(this.weatherAt(hour) ?? '') && total > 3;
        const hides = pours && cover !== 'roof' && cover !== 'hide';
        const arrival = Math.min(hour + total / (hides ? HURRY : METRES_PER_HOUR), Math.max(latest, hour + 0.05));
        const way = { points, lengths, total };
        track.push({
          village, from: hour, to: arrival, doing: hides && tool !== 'load' ? 'run' : 'walk', text, tool, spot: inWorld(village, to), way, walked, talk: null, cover: cover === 'hide' ? cover : '',
        });
        hour = arrival;
        walked += total;
      }
      here = to;
    };

    if (this.day.day > 0 && age < CRADLE_AGE) {
      village = activities[0]?.village ?? village; // carried along when the family moves
      index = this.bedOf(agent, village);
      return [{ village, from: 0, to: Infinity, doing: 'sleep', text: `${name} is in the cradle`, tool: null, spot: inWorld(village, insideHut(index)), walked, talk: null, cover: 'roof' }];
    }
    if (this.day.day > 0 && !activities.length) {
      // Someone new, coming down from the mountains to join the others at the fire.
      const trail = WORK_SPOTS.explore[0];
      track.push({ village, from: 0, to: NEWCOMERS_ARRIVE, doing: 'sleep', text: `${name} is still far away`, tool: null, spot: inWorld(village, trail), walked, talk: null, cover: 'roof' });
      [here, hour] = [trail, NEWCOMERS_ARRIVE];
      const fire = this.talks.find((talk) => talk.location === 'campfire' && talk.village === village);
      go(fireSeat(fire?.participants.length ?? 0), fire?.start ?? NIGHTFALL, `${name} arrives from the mountains`);
      stay(fire?.end ?? hour, 'campfire', `${name} meets everyone at the fire`);
      go(insideHut(index), NIGHTFALL + 1.8, `${name} gets a bed for the night`);
      stay(Infinity, 'sleep', `${name} is asleep`);
      return track;
    }
    stay(hour, 'stand', '');
    track.unshift({
      village, from: 0, to: hour, doing: firstDay ? 'stand' : 'sleep', text: `${name} ${firstDay ? 'is awake' : 'is waking up'}`,
      tool: null, spot: inWorld(village, here), walked: 0, talk: null, cover,
    });
    if (this.day.day === 0) return [{ ...track[0], to: Infinity }];
    if (!firstDay) go(doorOf(index), hour + 0.3, `${name} is waking up`);

    for (const activity of activities) {
      // Leave enough of the activity to be seen doing it, even after a long way.
      const latest = hour + (activity.end - hour) * 0.55;
      cover = activity.cover === 'hide' ? 'hide' : '';
      if (activity.came_from !== null && activity.came_from !== activity.village) {
        index = this.bedOf(agent, activity.village);
        go(doorOf(index), activity.end - 0.4, activity.description, null, activity.village);
        stay(activity.end, 'stand', `${name} has arrived`);
        continue;
      }
      if (activity.conversation) {
        const talk = this.talks.find((candidate) => candidate.id === activity.conversation)!;
        const position = talk.participants.indexOf(name);
        const atFire = activity.location === 'campfire';
        const meeting = this.talks.filter((other) => other.start === talk.start && other.location === talk.location && other.village === village);
        const supper = activity.location === 'roof' || activity.location === 'awning';
        const dry = supper || activity.cover === 'roof';
        const spot = atFire
          ? fireSeat(position)
          : activity.location === 'roof'
          ? underCover(position, true)
          : dry
          ? underAwning(meeting.indexOf(talk), position, talk.participants.length)
          : talk.occasion === 'stones'
          ? atTheStones(position)
          : talkSpot(activity.location as Place, meeting.indexOf(talk), position, talk.participants.length);
        go(spot, latest, atFire ? `${name} goes to the fire` : dry ? `${name} looks for a dry place` : `${name} goes to meet someone`);
        talk.from = Math.max(talk.from, hour + 0.1);
        if (dry) cover = 'roof';
        stay(activity.end, atFire ? 'campfire' : supper ? 'huddle' : 'talk', activity.description, null, talk);
        continue;
      }
      const act = actOf(activity);
      if (act) {
        const { end, description } = activity;
        const tool = TOOL_FOR[act] ?? (WORK_SPOTS[act] ? act : null);
        const spot = this.actSpot(activity, index);
        const zone = this.zoneOf(activity);
        go(spot, latest, description, CARRIED[act] ?? tool);
        if (zone === 'roof') cover = 'roof';
        if (CARRIED[act]) {
          const source = LiveDay.sourceOf(act, spot, index);
          while (end - hour > 3 * CARRYING_HOURS) {
            stay(hour + 0.45 * CARRYING_HOURS, act, description);
            go(source, end, description);
            stay(hour + 0.3 * CARRYING_HOURS, 'tend', description);
            go(spot, end, description, CARRIED[act]);
          }
        }
        stay(end, act, description, CARRIED[act] ? null : tool);
        continue;
      }
      if (activity.kind === 'lie') {
        go(this.sickbed(name, village, activity.start), latest, `${name} is carried outside`);
        cover = activity.cover;
        stay(activity.end, 'lie', activity.description);
        continue;
      }
      const scene = this.scenes.find(({ encounter: one }) => one.start >= activity.start && one.start < activity.end && one.people.some((person) => person.name === name));
      const until = scene ? scene.encounter.start : activity.end;
      if (activity.kind === 'care' && activity.whom) {
        const bed = this.sickbed(activity.whom, village, activity.start);
        // Kneels at the side of the bed, towards the chest.
        const beside = { x: bed.x + Math.cos(bed.heading) * 0.72 - Math.sin(bed.heading) * 0.1, z: bed.z - Math.sin(bed.heading) * 0.72 - Math.cos(bed.heading) * 0.1 };
        go({ ...beside, heading: bed.heading - Math.PI / 2 }, latest, `${name} is on the way to ${activity.whom}`);
        stay(until, 'care', activity.description);
        track[track.length - 1].whom = activity.whom;
      } else {
        const { seat, spots, position } = this.workSpot(activity, index);
        go(seat, Math.min(latest, until), `${name} is on the way`, activity.kind);
        let stop = position;
        while (!scene && ROAMING.has(activity.kind) && activity.end - hour > 1.5 * ROAMING_STOP_HOURS) {
          stay(hour + ROAMING_STOP_HOURS, activity.kind, activity.description, activity.kind);
          go(standApart(spots, ++stop), activity.end, activity.description, activity.kind);
        }
        stay(until, activity.kind, activity.description, activity.kind);
      }
      if (!scene) continue;
      const { encounter } = scene;
      const span = encounter.end - encounter.start;
      const hurt = encounter.people.some((person) => person.name === name && person.hurt);
      const meets = `${name} meets ${encounter.name || encounter.text}`;
      for (const step of scene.steps(name, here)) {
        const [from, to] = [encounter.start + step.from * span, encounter.start + step.to * span];
        const tool = ['hunt', 'guard', 'wood', 'fish'].includes(activity.kind) ? activity.kind : null;
        if (step.goal) {
          const points = [here, step.goal].map((point) => inWorld(village, point));
          const total = distance(points[0], points[1]);
          track.push({ village, from, to, doing: step.doing, text: meets, tool, spot: inWorld(village, step.goal), way: { points, lengths: [total], total }, walked, talk: null, scene, cover: '' });
          walked += total;
          here = step.goal;
        } else {
          here = { ...here, heading: step.spot.heading };
          track.push({ village, from, to, doing: step.doing, text: meets, tool, spot: inWorld(village, here), walked, talk: null, scene, up: step.up, cover: '' });
        }
        hour = to;
      }
      if (hurt) {
        go(this.sickbed(name, village, -1), activity.end + 1, `${name} limps home`);
        stay(Math.max(activity.end, hour), 'lie', `${name} is hurt`);
      } else {
        stay(Math.min(activity.end, hour + BREATHER), 'stand', `${name} looks where it went`);
        const { seat } = activity.kind === 'care' ? { seat: here } : this.workSpot(activity, index);
        go(seat, activity.end, `${name} goes back to work`, activity.kind);
        stay(activity.end, activity.kind, activity.description, activity.kind);
      }
    }

    cover = '';
    const ruin = this.ruinOf(name, village, hour);
    if (ruin && !ruin.host) {
      // Nobody took them in, so they lie down under an awning.
      go(underCover(ruin.who.indexOf(name) * AWNINGS.length, this.roofs[village]), NIGHTFALL + 1.5, `${name} has no home to go to`);
      cover = 'roof';
      stay(Infinity, 'lie', `${name} sleeps in the open`);
      return track;
    }
    index = this.bedOf(agent, village, hour);
    go(doorOf(index), NIGHTFALL + 1.5, ruin ? `${name} goes to sleep at the home of ${ruin.host}` : `${name} goes home`);
    go(insideHut(index), NIGHTFALL + 1.8, `${name} goes home`);
    const alarm = this.day.encounters.find((one) => one.id.includes('night') && one.people.some((person) => person.name === name));
    if (alarm) {
      stay(alarm.start, 'sleep', `${name} is awake`);
      const spot = nightWatch(alarm);
      go(spot, alarm.start + 1.2, `${name} has heard something`, 'torch');
      stay(alarm.start + 3.2, 'shout', `${name} drives ${alarm.text} away`, 'torch');
      go(insideHut(index), alarm.end + 1, `${name} goes back to bed`, 'torch');
    }
    stay(Infinity, 'sleep', `${name} is asleep`);
    return track;
  }
}

/** Beyond the marked spots, people line up beside them. */
const standApart = (spots: Spot[], index: number): Spot => {
  const spot = spots[index % spots.length];
  const row = Math.floor(index / spots.length);
  return { ...spot, x: spot.x + Math.cos(spot.heading) * 1.2 * row, z: spot.z - Math.sin(spot.heading) * 1.2 * row };
};

const gatheredSpot = (index: number, count: number): Spot => {
  const angle = ((index + 0.5) / count) * 2 * Math.PI;
  const reach = 4.3 + Math.floor(index / 12) * 1.5;
  const spot = { x: Math.sin(angle) * reach, z: Math.cos(angle) * reach };
  return { ...spot, heading: headingTo(spot, FIRE) };
};
