/**
 * Turns the engine's day into where everyone is and what they say at any hour.
 * It only depends on the data and the hour, so every viewer sees the same.
 */

import type { Agent, Conversation, Day, SimulationState } from '@/services/api';
import {
  distance, doorOf, FIRE, fireSeat, headingTo, insideHut, Place, Point, restingSeat, ROAMING, route, Spot, talkSpot,
  WORK_SPOTS,
} from './layout';

const DAWN = 6;
const NIGHTFALL = 22;
const WAKING_SHARE = 0.94; // of the time a day takes to watch; the night passes quickly
const METRES_PER_HOUR = 33; // an easy walk at the normal day length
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

  constructor(readonly day: Day, agents: Agent[], private readonly knows: ReadonlySet<string> = new Set()) {
    this.talks = day.conversations.map((talk) => ({ ...talk, from: talk.start }));
    agents.forEach((agent, index) => this.tracks.set(agent.name, this.plan(agent, index, agents.length)));
  }

  at(name: string, hour: number): Moment | null {
    const track = this.tracks.get(name);
    if (!track) return null;
    const stretch = track.find((candidate) => hour < candidate.to) ?? track[track.length - 1];
    const { doing, text, tool, talk } = stretch;
    if (!stretch.way) return { ...stretch.spot, doing, text, tool, talk, walked: stretch.walked };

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

  private plan({ name, age }: Agent, index: number, count: number): Stretch[] {
    const activities = this.day.activities.filter((activity) => activity.agent === name);
    const track: Stretch[] = [];
    const firstDay = this.day.day <= 1;
    let here = firstDay ? gatheredSpot(index, count) : insideHut(index);
    let hour = DAWN + index * 0.06;
    let walked = 0;

    const stay = (until: number, doing: Doing, text: string, tool: string | null = null, talk: Talk | null = null) => {
      if (until > hour) track.push({ from: hour, to: until, doing, text, tool, spot: here, walked, talk });
      hour = Math.max(hour, until);
    };
    const go = (to: Spot, latest: number, text: string, tool: string | null = null) => {
      if (distance(here, to) > 0.3) {
        const points = route(here, to);
        const lengths = points.slice(1).map((point, i) => distance(points[i], point));
        const total = lengths.reduce((sum, length) => sum + length, 0);
        const arrival = Math.min(hour + total / METRES_PER_HOUR, Math.max(latest, hour + 0.05));
        const way = { points, lengths, total };
        track.push({ from: hour, to: arrival, doing: 'walk', text, tool, spot: to, way, walked, talk: null });
        hour = arrival;
        walked += total;
      }
      here = to;
    };

    if (this.day.day > 0 && age < CRADLE_AGE) {
      return [{ from: 0, to: Infinity, doing: 'sleep', text: `${name} is in the cradle`, tool: null, spot: insideHut(index), walked, talk: null }];
    }
    if (this.day.day > 0 && !activities.length) {
      // Someone new, coming down from the mountains to join the others at the fire.
      const trail = WORK_SPOTS.explore[0];
      track.push({ from: 0, to: NEWCOMERS_ARRIVE, doing: 'sleep', text: `${name} is still far away`, tool: null, spot: trail, walked, talk: null });
      [here, hour] = [trail, NEWCOMERS_ARRIVE];
      const fire = this.talks.find((talk) => talk.location === 'campfire');
      go(fireSeat(fire?.participants.length ?? 0), fire?.start ?? NIGHTFALL, `${name} arrives from the mountains`);
      stay(fire?.end ?? hour, 'campfire', `${name} meets everyone at the fire`);
      go(insideHut(index), NIGHTFALL + 1.8, `${name} gets a bed for the night`);
      stay(Infinity, 'sleep', `${name} is asleep`);
      return track;
    }
    stay(hour, 'stand', '');
    track.unshift({
      from: 0, to: hour, doing: firstDay ? 'stand' : 'sleep', text: `${name} ${firstDay ? 'is awake' : 'is waking up'}`,
      tool: null, spot: here, walked: 0, talk: null,
    });
    if (this.day.day === 0) return [{ ...track[0], to: Infinity }];
    if (!firstDay) go(doorOf(index), hour + 0.3, `${name} is waking up`);

    for (const activity of activities) {
      // Leave enough of the activity to be seen doing it, even after a long way.
      const latest = hour + (activity.end - hour) * 0.55;
      if (activity.conversation) {
        const talk = this.talks.find((candidate) => candidate.id === activity.conversation)!;
        const position = talk.participants.indexOf(name);
        const atFire = activity.location === 'campfire';
        const meeting = this.talks.filter((other) => other.start === talk.start && other.location === talk.location);
        const spot = atFire
          ? fireSeat(position)
          : talkSpot(activity.location as Place, meeting.indexOf(talk), position, talk.participants.length);
        go(spot, latest, atFire ? `${name} goes to the fire` : `${name} goes to meet someone`);
        talk.from = Math.max(talk.from, hour + 0.1);
        stay(activity.end, atFire ? 'campfire' : 'talk', activity.description, null, talk);
        continue;
      }
      const sameWork = this.day.activities.filter((o) => o.kind === activity.kind && o.start === activity.start);
      const position = sameWork.indexOf(activity);
      const spots = (activity.kind === 'study' && !this.knows.has('writing') ? null : WORK_SPOTS[activity.kind]) ?? [restingSeat(index)];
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
