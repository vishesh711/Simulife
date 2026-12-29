/**
 * Turns the engine's day into where everyone is and what they say at any hour.
 * It only depends on the data and the hour, so every viewer sees the same.
 */

import type { Agent, Conversation, Day, SimulationState } from '@/services/api';
import {
  atTheStones, distance, doorOf, FIRE, fireSeat, headingTo, HUTS, insideHut, inWorld, journey, Place, Point, restingSeat, ROAMING, route, Spot, talkSpot,
  WORK_SPOTS,
} from './layout';

const DAWN = 6;
const NIGHTFALL = 22;
const WAKING_SHARE = 0.94; // of the time a day takes to watch; the night passes quickly
const METRES_PER_HOUR = 33; // an easy walk at the normal day length
const BRISK = 48; // those who have to go further start before sunrise
const ROAMING_STOP_HOURS = 1;
const CRADLE_AGE = 2; // younger ones stay indoors
const NEWCOMERS_ARRIVE = 15;
const MORNING_BEFORE_THE_FIRST_DAY = 7;

/** The hour of the day, from 6 at dawn to 30 at the next one. */
export const hourOf = (progress: number) =>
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
}

export class LiveDay {
  readonly talks: Talk[];
  private readonly tracks = new Map<string, Stretch[]>();

  /** `knows` holds what the people of each village have found out. */
  constructor(readonly day: Day, private readonly agents: Agent[], private readonly knows: ReadonlySet<string>[] = []) {
    this.talks = day.conversations.map((talk) => ({ ...talk, from: talk.start }));
    agents.forEach((agent) => this.tracks.set(agent.name, this.plan(agent)));
  }

  /** Which bed someone has in a village: `bed % HUTS.length` is the roof they sleep under. */
  private bedOf(agent: Agent, village: number) {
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
    const { doing, text, tool, talk, village } = stretch;
    if (!stretch.way) return { ...stretch.spot, village, doing, text, tool, talk, walked: stretch.walked };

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
    };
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

    const stay = (until: number, doing: Doing, text: string, tool: string | null = null, talk: Talk | null = null) => {
      if (until > hour) track.push({ from: hour, to: until, village, doing, text, tool, spot: inWorld(village, here), walked, talk });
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
        const arrival = Math.min(hour + total / METRES_PER_HOUR, Math.max(latest, hour + 0.05));
        const way = { points, lengths, total };
        track.push({ village, from: hour, to: arrival, doing: 'walk', text, tool, spot: inWorld(village, to), way, walked, talk: null });
        hour = arrival;
        walked += total;
      }
      here = to;
    };

    if (this.day.day > 0 && age < CRADLE_AGE) {
      village = activities[0]?.village ?? village; // carried along when the family moves
      index = this.bedOf(agent, village);
      return [{ village, from: 0, to: Infinity, doing: 'sleep', text: `${name} is in the cradle`, tool: null, spot: inWorld(village, insideHut(index)), walked, talk: null }];
    }
    if (this.day.day > 0 && !activities.length) {
      // Someone new, coming down from the mountains to join the others at the fire.
      const trail = WORK_SPOTS.explore[0];
      track.push({ village, from: 0, to: NEWCOMERS_ARRIVE, doing: 'sleep', text: `${name} is still far away`, tool: null, spot: inWorld(village, trail), walked, talk: null });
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
      tool: null, spot: inWorld(village, here), walked: 0, talk: null,
    });
    if (this.day.day === 0) return [{ ...track[0], to: Infinity }];
    if (!firstDay) go(doorOf(index), hour + 0.3, `${name} is waking up`);

    for (const activity of activities) {
      // Leave enough of the activity to be seen doing it, even after a long way.
      const latest = hour + (activity.end - hour) * 0.55;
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
        const spot = atFire
          ? fireSeat(position)
          : talk.occasion === 'stones'
          ? atTheStones(position)
          : talkSpot(activity.location as Place, meeting.indexOf(talk), position, talk.participants.length);
        go(spot, latest, atFire ? `${name} goes to the fire` : `${name} goes to meet someone`);
        talk.from = Math.max(talk.from, hour + 0.1);
        stay(activity.end, atFire ? 'campfire' : 'talk', activity.description, null, talk);
        continue;
      }
      const sameWork = this.day.activities.filter((o) => o.kind === activity.kind && o.start === activity.start && o.village === village);
      const position = sameWork.indexOf(activity);
      const spots = (activity.kind === 'study' && !this.knows[village]?.has('writing') ? null : WORK_SPOTS[activity.kind]) ?? [restingSeat(index)];
      // Once every chair at the table is taken, people read in front of their home.
      const seat = activity.kind === 'study' && position >= spots.length ? restingSeat(index) : standApart(spots, position);
      go(seat, latest, `${name} is on the way`, activity.kind);
      let stop = position;
      while (ROAMING.has(activity.kind) && activity.end - hour > 1.5 * ROAMING_STOP_HOURS) {
        stay(hour + ROAMING_STOP_HOURS, activity.kind, activity.description, activity.kind);
        go(standApart(spots, ++stop), activity.end, activity.description, activity.kind);
      }
      stay(activity.end, activity.kind, activity.description, activity.kind);
    }

    go(doorOf(index), NIGHTFALL + 1.5, `${name} goes home`);
    go(insideHut(index), NIGHTFALL + 1.8, `${name} goes home`);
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
