/**
 * Body language. Every pose sets joint angles in radians on a skeleton that
 * stands upright, arms hanging, facing +z. Rotating a limb around x by a
 * negative angle swings it forward.
 */

import * as THREE from 'three';
import { clamp, noise } from './noise';

const SIDES = ['L', 'R'] as const;
type Side = (typeof SIDES)[number];
const JOINTS = [
  'spine04', 'spine02', 'neck01', 'head', 'jaw',
  ...SIDES.flatMap((side) => ['clavicle', 'upperarm01', 'lowerarm01', 'wrist', 'upperleg01', 'lowerleg01', 'foot'].map((joint) => joint + side)),
];

/** Where the second hand goes on a two-handed tool, seen from the right wrist. */
const HANDLE = [0, -0.05, 0.2] as const;

const target = new THREE.Quaternion();
const angles = new THREE.Euler();

export class Body {
  readonly bones: Record<string, THREE.Object3D> = {};
  /** Height of the hip joint when standing */
  readonly hip: number;
  readonly headHeight: number;
  private readonly shin: number;
  private readonly foot: number;
  private readonly rootRest: number;
  private readonly knuckles: Record<Side, THREE.Vector3>;
  private readonly grip: Record<Side, number> = { L: 0, R: 0 };
  private angles: Record<string, [number, number, number]> = {};
  private drop = 0;
  private lean = 0;

  constructor(private readonly model: THREE.Object3D) {
    for (const joint of ['root', ...JOINTS]) this.bones[joint] = model.getObjectByName(joint)!;
    model.updateWorldMatrix(true, true);
    const height = (joint: string) => this.bones[joint].getWorldPosition(new THREE.Vector3()).y;
    this.hip = height('upperleg01L');
    this.shin = height('lowerleg01L');
    this.foot = height('footL');
    this.headHeight = height('head');
    this.rootRest = this.bones.root.position.y;
    const across = (side: Side) =>
      this.finger(side, 5, 1).position.clone().sub(this.finger(side, 2, 1).position).normalize().multiplyScalar(side === 'L' ? 1 : -1);
    this.knuckles = { L: across('L'), R: across('R') };
  }

  private finger(side: Side, finger: number, joint: number) {
    return this.model.getObjectByName(`finger${finger}-${joint}${side}`)!;
  }

  begin() {
    this.angles = {};
    this.drop = this.lean = 0;
  }

  turn(joint: string, x: number, y = 0, z = 0) {
    const [px, py, pz] = this.angles[joint] ?? [0, 0, 0];
    this.angles[joint] = [px + x, py + y, pz + z];
  }

  /** `out` moves the arm away from the body. */
  arm(side: Side, forward: number, elbow: number, out = 0.05, twist = 0, wrist = 0) {
    const outward = side === 'L' ? 1 : -1;
    this.turn('upperarm01' + side, -forward, outward * twist, outward * out);
    this.turn('lowerarm01' + side, -elbow);
    this.turn('wrist' + side, wrist);
  }

  crouch(bend: number) {
    for (const side of SIDES) {
      this.turn('upperleg01' + side, -bend);
      this.turn('lowerleg01' + side, bend * 2);
      this.turn('foot' + side, -bend);
    }
    this.drop += (this.hip - this.foot) * (1 - Math.cos(bend));
  }

  sit(seat: number) {
    for (const [side, spread] of [['L', 0.1], ['R', -0.1]] as const) {
      this.turn('upperleg01' + side, -1.42, 0, spread);
      this.turn('lowerleg01' + side, 1.34);
      this.turn('foot' + side, 0.08);
    }
    this.drop += this.hip - Math.max(seat + 0.1, this.shin);
  }

  bob(amount: number, lean = 0) {
    this.drop -= amount;
    this.lean += lean;
  }

  /** Moves the joints towards the pose; `ease` 1 is at once. `holding` names the hands closed around something. */
  apply(ease: number, holding: string) {
    for (const side of SIDES) {
      const wanted = holding.includes(side) ? 1 : 0;
      if (Math.abs(wanted - this.grip[side]) < 0.001) continue;
      this.grip[side] += (wanted - this.grip[side]) * ease;
      for (let finger = 2; finger <= 5; finger++) {
        this.finger(side, finger, 1).quaternion.setFromAxisAngle(this.knuckles[side], 1.15 * this.grip[side]);
        this.finger(side, finger, 2).quaternion.setFromAxisAngle(this.knuckles[side], 1.35 * this.grip[side]);
      }
    }
    for (const joint of JOINTS) {
      const [x, y, z] = this.angles[joint] ?? [0, 0, 0];
      this.bones[joint].quaternion.slerp(target.setFromEuler(angles.set(x, y, z)), ease);
    }
    const { root } = this.bones;
    root.position.y += (this.rootRest - this.drop - root.position.y) * ease;
    root.quaternion.slerp(target.setFromEuler(angles.set(0, 0, this.lean)), ease);
    if (holding === 'LR') this.reachForHandle();
  }

  /** Bends the left arm until its hand is on the handle in the right one. */
  private reachForHandle() {
    const { wristR, wristL, lowerarm01L, upperarm01L } = this.bones;
    wristR.updateWorldMatrix(true, false);
    const handle = wristR.localToWorld(new THREE.Vector3(...HANDLE)).add(new THREE.Vector3(0, 0.05, 0));
    const [joint, toHand, toHandle] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
    const [parent, swing] = [new THREE.Quaternion(), new THREE.Quaternion()];
    for (let pass = 0; pass < 6; pass++) {
      for (const bone of [lowerarm01L, upperarm01L]) {
        wristL.updateWorldMatrix(true, false);
        bone.getWorldPosition(joint);
        wristL.getWorldPosition(toHand).sub(joint).normalize();
        toHandle.copy(handle).sub(joint).normalize();
        bone.parent!.getWorldQuaternion(parent);
        swing.setFromUnitVectors(toHand, toHandle);
        bone.quaternion.premultiply(parent).premultiply(swing).premultiply(parent.invert());
      }
    }
  }
}

const STRIDE = 1.5; // metres for a left and a right step of a 1.7 m tall adult

export interface Performance {
  doing: string;
  time: number;
  walked: number;
  /** Own rhythm, so people do not move in step */
  seed: number;
  /** Saying something right now */
  speaking: boolean;
  /** Angle to the side of whoever or whatever has their attention */
  lookAside: number;
  seat: number;
  carrying: string | null;
}

export const perform = (body: Body, now: Performance) => {
  body.begin();
  const time = now.time + now.seed * 100;
  breathe(body, time);
  if (now.doing === 'walk') walk(body, now);
  else (ACTIONS[now.doing] ?? stand)(body, time, now);
  body.turn('neck01', 0, now.lookAside * 0.4);
  body.turn('head', 0, now.lookAside * 0.5);
  if (now.speaking) speak(body, time, now);
};

const wander = (time: number, seed: number) => (noise(time, seed * 91.7) - 0.5) * 2;

const breathe = (body: Body, time: number) => {
  const breath = Math.sin(time * 1.6) * 0.012;
  body.turn('spine02', breath);
  body.turn('neck01', -breath);
  for (const side of SIDES) body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * breath * 0.7);
};

const walk = (body: Body, { walked, carrying }: Performance) => {
  const phase = (walked / (STRIDE * (body.hip / 0.88))) * Math.PI * 2;
  for (const side of SIDES) {
    const step = phase + (side === 'L' ? 0 : Math.PI);
    const swing = Math.sin(step);
    const lift = Math.max(0, Math.cos(step));
    body.turn('upperleg01' + side, -0.42 * swing - 0.12 * lift);
    body.turn('lowerleg01' + side, 0.1 + 0.95 * lift ** 1.6 + 0.12 * Math.max(0, -swing));
    body.turn('foot' + side, -0.22 * Math.max(0, swing) + 0.35 * Math.max(0, -swing) * (1 - lift) - 0.1 * lift);
    const holds = carrying && side === 'R';
    body.arm(side, holds ? 0.15 : -0.38 * swing, holds ? 0.25 : 0.28 + 0.15 * Math.max(0, -swing), 0.05);
  }
  const twist = Math.sin(phase) * 0.07;
  body.turn('spine04', 0.05, twist);
  body.turn('spine02', 0, -twist * 1.6);
  body.turn('neck01', -0.04, twist * 0.6);
  body.bob(Math.abs(Math.sin(phase)) * -0.035 + 0.01, Math.cos(phase) * 0.02);
};

const stand = (body: Body, time: number, { seed }: { seed: number }) => {
  const shift = wander(time * 0.12, seed);
  body.bob(0, shift * 0.025);
  body.turn('spine04', 0, 0, -shift * 0.035);
  for (const side of SIDES) {
    const free = clamp((side === 'L' ? 1 : -1) * shift);
    body.turn('upperleg01' + side, -0.12 * free, 0, (side === 'L' ? 1 : -1) * 0.04 - shift * 0.025);
    body.turn('lowerleg01' + side, 0.2 * free);
    body.arm(side, 0.04 + 0.03 * wander(time * 0.3, seed + 1), 0.22, 0.04);
  }
  body.turn('head', 0.04 * wander(time * 0.25, seed + 2), 0.35 * wander(time * 0.18, seed + 3));
};

const listen = (body: Body, time: number, now: Performance) => {
  stand(body, time, now);
  const nod = Math.max(0, wander(time * 0.35, now.seed + 5) - 0.25) * Math.sin(time * 6);
  body.turn('head', nod * 0.22, 0, 0.08 * wander(time * 0.2, now.seed + 4));
  if (now.seed > 0.5) body.arm('L', 0.25, 0.9, -0.05, -0.5);
};

/** Hands and head moving with the words. */
const speak = (body: Body, time: number, { seed, doing }: Performance) => {
  const beat = wander(time * 1.7, seed + 7);
  const mouth = Math.max(0, Math.sin(time * 15) * 0.5 + wander(time * 6, seed) * 0.7) * (noise(time * 1.4, seed + 9) > 0.22 ? 1 : 0.1);
  body.turn('jaw', 0.13 * mouth);
  body.turn('head', 0.07 * beat, 0.05 * wander(time * 1.1, seed + 8), 0.05 * wander(time * 0.9, seed));
  const seated = doing === 'campfire';
  const open = 0.5 + 0.5 * wander(time * 0.7, seed + 11);
  body.arm('R', seated ? -0.1 : 0.3 + 0.25 * open + 0.12 * beat, 0.7 + 0.55 * open + 0.25 * beat, 0.08 + 0.12 * open, 0.25 * beat, 0.2 * beat);
  if (!seated) body.arm('L', 0.18 * open, 0.55 * (1 - open) + 0.2 * beat, 0.05, 0);
};

const seated = (body: Body, time: number, now: Performance) => {
  body.sit(now.seat);
  body.turn('spine04', 0.12 + 0.03 * wander(time * 0.15, now.seed));
  body.turn('spine02', 0.1);
  body.turn('neck01', -0.12);
  body.arm('L', 0.42, 0.72, 0.03, -0.25);
  if (!now.speaking) body.arm('R', 0.42, 0.72, 0.03, -0.25);
  else body.arm('R', 0.5, 0.2, 0.05);
  body.turn('head', 0.05 * wander(time * 0.3, now.seed + 2), 0.25 * wander(time * 0.2, now.seed + 3));
};

const cycle = (time: number, seconds: number) => (time / seconds) % 1;
/** 0 to 1 slowly, then back to 0 with force. */
const windUp = (t: number) => (t < 0.62 ? Math.sin((t / 0.62) * (Math.PI / 2)) ** 2 : t < 0.76 ? 1 - ((t - 0.62) / 0.14) ** 2 : 0);

const swingTool = (body: Body, raise: number, high: number, low: number, bend: number) => {
  body.crouch(0.18 + 0.12 * (1 - raise));
  body.turn('spine04', bend * (1 - raise) - 0.08 * raise);
  body.turn('spine02', bend * 0.5 * (1 - raise));
  body.turn('neck01', -bend * 0.5 * (1 - raise));
  const forward = low + (high - low) * raise;
  body.arm('R', forward, 0.35 + 0.65 * raise, -0.12, 0, 0.75 * (1 - raise));
  body.arm('L', forward + 0.05, 0.45 + 0.6 * raise, -0.32 - 0.12 * raise, 0, 0);
};

const pick = (body: Body, time: number, { seed }: Performance) => {
  const reach = Math.sin(time * 1.5);
  const up = clamp(wander(time * 0.12, seed + 6) * 3 - 0.6);
  body.crouch(0.62 * (1 - up) + 0.03);
  body.turn('spine04', 0.55 * (1 - up));
  body.turn('spine02', 0.3 * (1 - up) + 0.1);
  body.turn('neck01', -0.15);
  body.turn('head', 0.15 * (1 - up), 0.2 * wander(time * 0.4, seed));
  body.arm('R', 0.75 + 0.3 * reach, 0.35 - 0.2 * reach, 0.02);
  body.arm('L', 0.75 - 0.3 * reach, 0.45 + 0.2 * reach, 0.02);
};

const look = (body: Body, time: number, now: Performance) => {
  stand(body, time, now);
  const shade = clamp(wander(time * 0.1, now.seed + 6) * 4 - 0.8);
  body.turn('head', -0.08, 0.5 * wander(time * 0.22, now.seed + 3));
  body.arm('R', 1.35 * shade, 1.75 * shade, 0.35 * shade, -0.5 * shade);
};

const ACTIONS: Record<string, (body: Body, time: number, now: Performance) => void> = {
  stand,
  talk: listen,
  campfire: (body, time, now) => {
    seated(body, time, now);
    const sip = now.speaking ? 0 : clamp(Math.sin(time * 0.55) * 4 - 3);
    body.arm('L', 0.2 * sip, 1.15 * sip, 0, -0.1 * sip);
    body.turn('head', 0.1 * sip);
  },
  rest: seated,
  study: (body, time, now) => {
    seated(body, time, now);
    body.turn('spine02', 0.12);
    body.turn('head', 0.32, 0.12 * Math.sin(time * 0.5));
    const page = clamp(Math.sin(time * 0.4) * 5 - 4);
    body.arm('L', 0.32, 0.42, 0, -0.1);
    body.arm('R', 0.32 + 0.15 * page, 0.42, 0.1 * page, -0.1);
  },
  wood: (body, time) => swingTool(body, windUp(cycle(time, 2.5)), 2.15, 0.85, 0.5),
  farm: (body, time) => swingTool(body, windUp(cycle(time, 2.1)), 1.45, 0.65, 0.42),
  build: (body, time) => hammer(body, time, 0.9),
  craft: (body, time) => hammer(body, time, 0.72),
  forage: pick,
  herbs: pick,
  water: (body, time) => {
    const dip = clamp(Math.sin(time * 0.6) * 1.6 + 0.3);
    body.crouch(0.25 + 0.5 * dip);
    body.turn('spine04', 0.2 + 0.5 * dip);
    body.turn('spine02', 0.25 * dip);
    body.turn('neck01', -0.2 * dip);
    body.arm('R', 0.4 + 0.6 * dip, 0.4 - 0.3 * dip, 0);
    body.arm('L', 0.35 + 0.5 * dip, 0.5 - 0.2 * dip, 0);
  },
  fish: (body, time, now) => {
    stand(body, time, now);
    const tug = Math.max(0, wander(time * 0.25, now.seed + 6) - 0.45) * Math.sin(time * 5);
    body.turn('spine04', 0.06 - 0.1 * tug);
    body.arm('R', 0.35 + 0.35 * tug, 0.95, -0.05, 0, 0.6);
    body.arm('L', 0.5 + 0.3 * tug, 0.85, -0.25);
  },
  well: (body, time, now) => ACTIONS.water(body, time, now),
  hunt: (body, time, now) => {
    look(body, time, now);
    body.crouch(0.18);
    body.turn('spine04', 0.12);
    body.arm('R', 0.35, 0.95, 0.05, 0.05);
    body.arm('L', 0.6, 0.6, 0.05);
  },
  explore: look,
  guard: (body, time, now) => {
    look(body, time * 0.8, { ...now, seed: now.seed * 0.2 });
    body.arm('R', 0.2, 1.05, 0.1, 0.1);
  },
};

const hammer = (body: Body, time: number, rhythm: number) => {
  const pause = noise(time * 0.12, 5) > 0.68;
  const raise = pause ? 0.25 : windUp(cycle(time, rhythm));
  body.crouch(0.08);
  body.turn('spine04', 0.2);
  body.turn('spine02', 0.12);
  body.turn('head', 0.18);
  body.arm('R', 0.75 + 0.35 * raise, 0.75 + 0.65 * raise, 0.02, 0, 0.3 * (1 - raise));
  body.arm('L', 0.8, 0.75, 0, -0.15);
};
