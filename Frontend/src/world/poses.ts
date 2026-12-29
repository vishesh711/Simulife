/**
 * Body language. Every pose sets joint angles in radians on a skeleton that
 * stands upright, arms hanging, facing +z. Rotating a limb around x by a
 * negative angle swings it forward. Legs that walk are solved from where the
 * feet have to be, so that they stay where they were put down.
 */

import * as THREE from 'three';
import { clamp, lerp, noise, smoothstep } from './noise';

const SIDES = ['L', 'R'] as const;
type Side = (typeof SIDES)[number];
type Turn = [number, number, number];
const LEGS = SIDES.flatMap((side) => ['upperleg01', 'lowerleg01', 'foot', 'toe2-1'].map((joint) => joint + side));
const JOINTS = [
  'spine04', 'spine02', 'neck01', 'head', 'jaw', ...LEGS,
  ...SIDES.flatMap((side) => ['clavicle', 'upperarm01', 'lowerarm01', 'wrist'].map((joint) => joint + side)),
];

/** Where the second hand goes on a two-handed tool, seen from the right wrist. */
const HANDLE = new THREE.Vector3(0, -0.05, 0.2);

/** How far each finger is bent, from the thumb to the little one. */
const HANDS = {
  relaxed: [0.2, 0.22, 0.3, 0.38, 0.45],
  open: [0, 0.04, 0.03, 0.06, 0.1],
  spread: [-0.15, 0, 0, 0, 0],
  fist: [0.75, 1.1, 1.15, 1.15, 1.15],
  grip: [0.6, 0.95, 1, 1.05, 1.05],
  point: [0.6, 0.05, 1, 1.05, 1.1],
  pinch: [0.45, 0.62, 0.5, 0.35, 0.3],
  cup: [0.3, 0.42, 0.44, 0.46, 0.5],
  tense: [0.1, 0.5, 0.45, 0.45, 0.5],
} as const;
type Hand = keyof typeof HANDS;

export const EXPRESSIONS = ['blink', 'wide', 'squint', 'smile', 'sad', 'press', 'pucker', 'grimace', 'worry', 'raise', 'frown'] as const;
export type Expression = (typeof EXPRESSIONS)[number];
type Face = Partial<Record<Expression, number>>;

const target = new THREE.Quaternion();
const angles = new THREE.Euler();

interface Leg {
  thigh: number;
  shin: number;
  /** Which way both point when standing, forward from straight down */
  thighRest: number;
  shinRest: number;
  ankle: THREE.Vector3;
  ball: THREE.Vector3;
  hip: THREE.Vector3;
}

export class Body {
  readonly bones: Record<string, THREE.Object3D> = {};
  /** Height of the hip joint when standing */
  readonly hip: number;
  readonly headHeight: number;
  /** What the face shows, eased. The page hands these on to the skin. */
  readonly face: Record<Expression, number>;
  private readonly shin: number;
  private readonly foot: number;
  private readonly rootRest: number;
  private readonly legs: Record<Side, Leg>;
  private readonly fingers: Record<Side, { bones: THREE.Object3D[][]; across: THREE.Vector3; thumb: THREE.Vector3; palm: THREE.Vector3 }>;
  private readonly curls: Record<Side, number[]> = { L: [0, 0, 0, 0, 0], R: [0, 0, 0, 0, 0] };
  private readonly forearm: Record<Side, THREE.Vector3>;
  private readonly rolled: Record<Side, number> = { L: 0, R: 0 };
  private angles: Record<string, Turn> = {};
  private hands: Record<Side, readonly number[]> = { L: HANDS.relaxed, R: HANDS.relaxed };
  private rolls: Record<Side, number> = { L: 0, R: 0 };
  private touches: { side: Side; bone: string; offset: THREE.Vector3; weight: number }[] = [];
  private wants: Face = {};
  private readonly gaze = new THREE.Vector2();
  private readonly gazeWanted = new THREE.Vector2();
  private drop = 0;
  private root: Turn = [0, 0, 0];
  /** Legs follow at once while walking, or the feet would slide */
  private crisp = false;

  constructor(model: THREE.Object3D) {
    const eyes = SIDES.map((side) => 'eye' + side);
    for (const joint of ['root', ...JOINTS, ...eyes, 'lowerarm02L', 'lowerarm02R']) this.bones[joint] = model.getObjectByName(joint)!;
    model.updateWorldMatrix(true, true);
    const at = (joint: string) => model.getObjectByName(joint)!.getWorldPosition(new THREE.Vector3());
    this.hip = at('upperleg01L').y;
    this.shin = at('lowerleg01L').y;
    this.foot = at('footL').y;
    this.headHeight = at('head').y;
    this.rootRest = this.bones.root.position.y;
    this.face = Object.fromEntries(EXPRESSIONS.map((name) => [name, 0])) as Record<Expression, number>;
    const leg = (side: Side): Leg => {
      const [hip, knee, ankle, ball] = ['upperleg01', 'lowerleg01', 'foot', 'toe2-1'].map((joint) => at(joint + side));
      return {
        hip, ankle, ball,
        thigh: Math.hypot(knee.y - hip.y, knee.z - hip.z), shin: Math.hypot(ankle.y - knee.y, ankle.z - knee.z),
        thighRest: Math.atan2(knee.z - hip.z, hip.y - knee.y), shinRest: Math.atan2(ankle.z - knee.z, knee.y - ankle.y),
      };
    };
    this.legs = { L: leg('L'), R: leg('R') };
    const hand = (side: Side) => {
      const bones = [1, 2, 3, 4, 5].map((finger) => [1, 2, 3].map((joint) => model.getObjectByName(`finger${finger}-${joint}${side}`)!));
      const sign = side === 'L' ? 1 : -1;
      const across = bones[4][0].position.clone().sub(bones[1][0].position).normalize().multiplyScalar(sign);
      const along = at(`finger3-2${side}`).sub(at(`finger3-1${side}`)).normalize();
      const palm = along.clone().cross(across).normalize();
      // The thumb closes across the palm, half towards it and half towards the little finger.
      const thumbAlong = at(`finger1-3${side}`).sub(at(`finger1-2${side}`)).normalize();
      const towards = palm.clone().multiplyScalar(-0.75).addScaledVector(across, sign * 0.9).normalize();
      return { bones, across, palm, thumb: thumbAlong.clone().cross(towards).normalize() };
    };
    this.fingers = { L: hand('L'), R: hand('R') };
    const forearm = (side: Side) => at('wrist' + side).sub(at('lowerarm01' + side)).normalize();
    this.forearm = { L: forearm('L'), R: forearm('R') };
  }

  begin() {
    this.angles = {};
    this.drop = 0;
    this.root = [0, 0, 0];
    this.hands = { L: HANDS.relaxed, R: HANDS.relaxed };
    this.rolls = { L: 0, R: 0 };
    this.touches = [];
    this.wants = {};
    this.gazeWanted.set(0, 0);
    this.crisp = false;
  }

  turn(joint: string, x: number, y = 0, z = 0) {
    const [px, py, pz] = this.angles[joint] ?? [0, 0, 0];
    this.angles[joint] = [px + x, py + y, pz + z];
  }

  /** Forgets what a joint was told so far. */
  free(...joints: string[]) {
    for (const joint of joints) delete this.angles[joint];
  }

  /** `out` moves the arm away from the body, `roll` turns the palm forward. */
  arm(side: Side, forward: number, elbow: number, out = 0.05, twist = 0, wrist = 0, roll = 0) {
    const outward = side === 'L' ? 1 : -1;
    this.turn('upperarm01' + side, -forward, outward * twist, outward * out);
    this.turn('lowerarm01' + side, -elbow);
    this.turn('wrist' + side, wrist);
    this.rolls[side] += roll;
  }

  /** Like `arm`, but in place of whatever the arm was doing. */
  armOnly(side: Side, ...pose: [number, number, number?, number?, number?, number?]) {
    this.free('upperarm01' + side, 'lowerarm01' + side, 'wrist' + side);
    this.rolls[side] = 0;
    this.arm(side, ...pose);
  }

  hand(side: Side, shape: Hand) {
    this.hands[side] = HANDS[shape];
  }

  /** Brings a hand to a spot beside a bone, seen from a body that stands upright. */
  touch(side: Side, bone: string, x: number, y: number, z: number, weight = 1) {
    this.touches.push({ side, bone, offset: new THREE.Vector3(x, y, z), weight });
  }

  show(face: Face) {
    for (const [name, much] of Object.entries(face)) this.wants[name as Expression] = (this.wants[name as Expression] ?? 0) + much!;
  }

  look(aside: number, down = 0) {
    this.gazeWanted.x += aside;
    this.gazeWanted.y += down;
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

  /** On the ground with the knees drawn up; `spread` lets them fall apart. */
  sitLow(spread: number) {
    const { thigh, shin } = this.legs.L;
    const lift = 0.78 - 0.35 * spread;
    for (const side of SIDES) {
      const out = side === 'L' ? 1 : -1;
      this.turn('upperleg01' + side, -(Math.PI / 2 + lift), 0, out * (0.12 + 0.5 * spread));
      this.turn('lowerleg01' + side, Math.PI / 2 + lift + 0.12);
      this.turn('foot' + side, -0.1);
    }
    this.drop += this.hip - (this.foot + shin * Math.cos(0.12) - thigh * Math.sin(lift));
  }

  /** On both knees; `back` 1 rests on the heels. */
  kneel(back: number) {
    const { thigh } = this.legs.L;
    const lean = 0.15 + 1.05 * back;
    for (const side of SIDES) {
      const spread = side === 'L' ? 0.12 : -0.12;
      this.turn('upperleg01' + side, -lean, 0, spread);
      this.turn('lowerleg01' + side, 1.5 + lean);
      this.turn('foot' + side, 0.75);
    }
    this.drop += this.hip - thigh * Math.cos(lean) - 0.07;
  }

  /** The whole body leans or lies: `pitch` -1.5 is flat on the back. */
  lay(pitch: number, height: number, roll = 0) {
    this.root[0] += pitch;
    this.root[1] += roll;
    this.drop += this.rootRest - height;
  }

  /** The height at which `lay` leaves an upright body where it is */
  get standing() {
    return this.rootRest;
  }

  bob(amount: number, lean = 0) {
    this.drop -= amount;
    this.root[2] += lean;
  }

  /**
   * Puts a foot down. `ahead` is how far in front of its place when standing, `pitch` lifts the heel
   * (or the toes, below 0), and `lift` raises all of it.
   */
  private step(side: Side, ahead: number, lift: number, pitch: number, grounded: boolean) {
    const { hip, ankle, ball, thigh, shin, thighRest, shinRest } = this.legs[side];
    // The foot turns about its ball or its heel, whichever is on the ground.
    const [pivotY, pivotZ] = pitch > 0 ? [0.02, ball.z] : [0, ankle.z - 0.055];
    const [y, z] = [ankle.y - pivotY, ankle.z - pivotZ];
    const [sin, cos] = [Math.sin(pitch), Math.cos(pitch)];
    const ankleY = pivotY + y * cos - z * sin + lift;
    const ankleZ = pivotZ + y * sin + z * cos + ahead;
    const down = hip.y - this.drop - ankleY;
    const forward = ankleZ - hip.z;
    const length = clamp(Math.hypot(down, forward), Math.abs(thigh - shin) + 0.02, (thigh + shin) * 0.998);
    const direction = Math.atan2(forward, down);
    const atHip = Math.acos(clamp((thigh ** 2 + length ** 2 - shin ** 2) / (2 * thigh * length), -1, 1));
    const atAnkle = Math.acos(clamp((shin ** 2 + length ** 2 - thigh ** 2) / (2 * shin * length), -1, 1));
    const upper = -(direction + atHip - thighRest);
    const lower = -(direction - atAnkle - shinRest) - upper;
    this.turn('upperleg01' + side, upper);
    this.turn('lowerleg01' + side, lower);
    this.turn('foot' + side, pitch - upper - lower);
    if (grounded) this.turn('toe2-1' + side, -Math.max(0, pitch) * 0.85);
  }

  /** How much the hip has to come down for the foot to reach that far. */
  private lowered(side: Side, ahead: number, pitch: number) {
    const { hip, ankle, thigh, shin } = this.legs[side];
    const heel = Math.max(0, Math.sin(pitch)) * 0.13;
    const reach = (thigh + shin) * 0.992;
    return hip.y - ankle.y - heel - Math.sqrt(Math.max(0.01, reach ** 2 - (ankle.z + ahead * 0.96 - hip.z) ** 2));
  }

  /** Both legs at one moment of a stride. */
  stride(phase: number, { length, stance, lift, limp = 0, bend = 0 }: { length: number; stance: number; lift: number; limp?: number; bend?: number }) {
    this.crisp = true;
    const feet = SIDES.map((side) => {
      const hurts = side === 'R' ? limp : 0;
      const share = stance * (1 - 0.3 * hurts);
      const reach = length * share * 0.5;
      let t = phase + (side === 'L' ? 0 : 0.5);
      t -= Math.floor(t);
      if (t < share) {
        const s = t / share;
        const pitch = s < 0.14 ? lerp(-0.3, 0, s / 0.14) : s < 0.55 ? 0 : 0.72 * smoothstep(0.55, 1, s) ** 1.3;
        return { side, ahead: lerp(reach, -reach, s), up: 0, pitch: pitch * (1 - 0.6 * hurts), grounded: true };
      }
      const s = (t - share) / (1 - share);
      const swing = s * s * (3 - 2 * s);
      const pitch = s < 0.5 ? lerp(0.72, 0.25, s * 2) : lerp(0.25, -0.3, (s - 0.5) * 2);
      return { side, ahead: lerp(-reach, reach, swing), up: lift * (1 - 0.5 * hurts) * Math.sin(Math.PI * s ** 0.8), pitch: pitch * (1 - 0.6 * hurts), grounded: false };
    });
    const down = feet.filter(({ grounded }) => grounded).map(({ side, ahead, pitch }) => this.lowered(side, ahead, pitch));
    this.drop += Math.max(0.012, ...down) + bend;
    for (const { side, ahead, up, pitch, grounded } of feet) this.step(side, ahead, up, pitch, grounded);
  }

  /** Moves the joints towards the pose; `ease` 1 is at once. `holding` names the hands closed around something. */
  apply(ease: number, holding: string, delta: number) {
    for (const side of SIDES) this.closeHand(side, holding.includes(side) ? HANDS.grip : this.hands[side], ease);
    const legs = this.crisp ? Math.max(ease, 1 - Math.exp(-delta * 34)) : ease;
    for (const joint of JOINTS) {
      const [x, y, z] = this.angles[joint] ?? [0, 0, 0];
      const quick = joint === 'jaw' ? 1 - Math.exp(-delta * 26) : LEGS.includes(joint) ? legs : ease;
      this.bones[joint].quaternion.slerp(target.setFromEuler(angles.set(x, y, z)), ease === 1 ? 1 : quick);
    }
    const { root } = this.bones;
    root.position.y += (this.rootRest - this.drop - root.position.y) * legs;
    root.quaternion.slerp(target.setFromEuler(angles.set(this.root[0], this.root[1], this.root[2], 'YXZ')), ease);
    angles.order = 'XYZ';
    this.expressions(delta, ease === 1);
    for (const touch of this.touches) if (touch.weight > 0.01) this.reach(touch.side, this.bones[touch.bone].localToWorld(this.fresh(touch.bone, touch.offset)), touch.weight);
    if (holding === 'LR') this.reach('L', this.fresh('wristR', HANDLE, true).add(new THREE.Vector3(0, 0.05, 0)), 1);
  }

  private fresh(bone: string, offset: THREE.Vector3, world = false) {
    this.bones[bone].updateWorldMatrix(true, false);
    return world ? this.bones[bone].localToWorld(offset.clone()) : offset.clone();
  }

  private closeHand(side: Side, wanted: readonly number[], ease: number) {
    const { bones, across, thumb } = this.fingers[side];
    const curls = this.curls[side];
    for (let finger = 0; finger < 5; finger++) {
      const change = (wanted[finger] - curls[finger]) * ease;
      if (Math.abs(change) < 0.0008) continue;
      curls[finger] += change;
      const [axis, shares] = finger ? [across, [1, 1.25, 0.8]] : [thumb, [0.45, 0.8, 0.9]];
      bones[finger].forEach((bone, joint) => bone.quaternion.setFromAxisAngle(axis, shares[joint] * curls[finger]));
    }
    const roll = (this.rolls[side] - this.rolled[side]) * ease;
    if (Math.abs(roll) > 0.0008) {
      this.rolled[side] += roll;
      this.bones['lowerarm02' + side].quaternion.setFromAxisAngle(this.forearm[side], this.rolled[side] * (side === 'L' ? 1 : -1));
    }
  }

  private expressions(delta: number, atOnce: boolean) {
    for (const name of EXPRESSIONS) {
      const speed = name === 'blink' ? 38 : name === 'pucker' || name === 'smile' ? 14 : 7;
      const wanted = clamp(this.wants[name] ?? 0);
      this.face[name] += (wanted - this.face[name]) * (atOnce ? 1 : 1 - Math.exp(-delta * speed));
    }
    // Eyes jump from one point to the next.
    const { x, y } = this.gazeWanted;
    this.gaze.lerp(new THREE.Vector2(clamp(x, -0.5, 0.5), clamp(y, -0.3, 0.35)), atOnce ? 1 : 1 - Math.exp(-delta * 30));
    for (const side of SIDES) this.bones['eye' + side]?.quaternion.setFromEuler(angles.set(this.gaze.y, this.gaze.x, 0));
  }

  /** Bends an arm until its hand is there. */
  private reach(side: Side, goal: THREE.Vector3, weight: number) {
    const wrist = this.bones['wrist' + side];
    const chain = [this.bones['lowerarm01' + side], this.bones['upperarm01' + side]];
    const before = chain.map((bone) => bone.quaternion.clone());
    const [joint, toHand, toGoal] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
    const [parent, swing] = [new THREE.Quaternion(), new THREE.Quaternion()];
    for (let pass = 0; pass < 6; pass++) {
      for (const bone of chain) {
        wrist.updateWorldMatrix(true, false);
        bone.getWorldPosition(joint);
        wrist.getWorldPosition(toHand).sub(joint).normalize();
        toGoal.copy(goal).sub(joint).normalize();
        bone.parent!.getWorldQuaternion(parent);
        swing.setFromUnitVectors(toHand, toGoal);
        bone.quaternion.premultiply(parent).premultiply(swing).premultiply(parent.invert());
      }
    }
    if (weight < 1) chain.forEach((bone, index) => bone.quaternion.copy(before[index].slerp(bone.quaternion, weight)));
  }
}

export interface Performance {
  doing: string;
  time: number;
  walked: number;
  /** Own rhythm, so people do not move in step */
  seed: number;
  /** Saying something right now */
  speaking: boolean;
  /** Angle to the side of whoever or whatever has their attention, and how far down it is */
  lookAside: number;
  lookDown: number;
  seat: number;
  carrying: string | null;
  emotion: string;
  age: number;
  /** From 0 to 1: how much the right leg and the left arm hurt */
  limp: number;
  armHurts: number;
  /** From 0 to 1 */
  cold: number;
  tired: number;
  /** How far an encounter with an animal has come, from 0 to 1 */
  progress: number;
  /** What the weather does to them right now: nothing for those under a roof */
  rain: number;
  wind: number;
  heat: number;
  /** Holds a hide over the head */
  covered: boolean;
  /** Shivers, being wet or cold, from 0 to 1 */
  shivers: number;
  ill: boolean;
}

type Act = (body: Body, time: number, now: Performance) => void;

export const perform = (body: Body, now: Performance) => {
  body.begin();
  const time = now.time + now.seed * 100;
  const afraid = AFRAID.has(now.doing);
  breathe(body, time, afraid ? 1 : now.doing === 'run' ? 0.8 : 0);
  feel(body, time, now, afraid);
  if (now.doing === 'walk') walk(body, time, now);
  else if (now.doing === 'run' || now.doing === 'back') (now.doing === 'run' ? run : backAway)(body, time, now);
  else (ACTIONS[now.doing] ?? stand)(body, time, now);
  if (now.doing !== 'lie' && now.doing !== 'fallen') {
    carryAge(body, now);
    endure(body, time, now);
  }
  body.turn('neck01', now.lookDown * 0.25, now.lookAside * 0.35);
  body.turn('head', now.lookDown * 0.35, now.lookAside * 0.4);
  gaze(body, time, now);
  if (now.speaking) speak(body, time, now);
  if (now.armHurts > 0.05 && now.doing !== 'lie') {
    // Holds the hurt arm close with the other hand, whenever that one is free.
    body.armOnly('L', 0.35, 1.5, -0.08, -0.5);
    if (!now.carrying && !now.speaking && now.doing !== 'run') body.touch('R', 'lowerarm01L', -0.02, -0.14, 0.06, now.armHurts);
  }
};

const UPRIGHT = new Set(['walk', 'stand', 'talk', 'look', 'explore', 'guard', 'fish', 'forage', 'herbs', 'hunt']);

/** What rain, wind, heat, cold and fever do to a body, whatever it is busy with. */
const endure = (body: Body, time: number, now: Performance) => {
  const { rain, wind, heat, covered, shivers, ill, seed, carrying, doing, speaking } = now;
  const upright = UPRIGHT.has(doing);
  if (rain > 0.1) {
    // Head between the shoulders, eyes half shut.
    const much = rain * (covered ? 0.45 : 1);
    body.turn('spine02', 0.16 * much);
    body.turn('head', 0.2 * much);
    for (const side of SIDES) body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * 0.2 * much);
    body.show({ squint: 0.6 * much, press: 0.3 * much });
    if (upright && covered) {
      body.armOnly('L', 2.1, 1.5, 0.25);
      body.touch('L', 'head', 0.13, 0.2, 0.09);
      body.hand('L', 'grip');
    } else if (upright && !carrying && doing !== 'talk') {
      // Holds the clothes together at the neck.
      body.armOnly('R', 0.7, 1.9, -0.05, -0.5);
      body.touch('R', 'spine02', -0.02, 0.14, 0.16);
      body.hand('R', 'fist');
    }
  }
  if (wind > 1.4 && upright) {
    const gust = (wind - 1.2) * (0.8 + 0.35 * Math.sin(time * 1.7) + 0.2 * Math.sin(time * 4.1));
    body.turn('spine04', 0.2 * gust, 0, 0.06 * gust);
    body.turn('neck01', -0.06 * gust);
    if (!covered) {
      body.armOnly('L', 1.4, 1.6, 0.2, -0.4);
      body.touch('L', 'head', 0.05, 0.13, 0.19);
      body.hand('L', 'open');
    }
    body.show({ squint: 0.7 });
  }
  if (heat > 0.1) {
    body.turn('spine02', 0.09 * heat);
    body.turn('head', 0.1 * heat);
    if (!speaking) body.turn('jaw', 0.05 * heat);
    body.show({ squint: 0.5 * heat });
    const { pick, t } = spell(time, 5.5, seed + 11, 3);
    if (pick === 0 && upright && !carrying) IDLE[6](body, held(t), time);
  }
  if (shivers > 0.15 && !speaking) {
    const shake = shivers * (0.011 * Math.sin(time * 37) + 0.008 * Math.sin(time * 53)) * (0.5 + 0.5 * Math.sin(time * 0.9));
    body.turn('spine02', shake);
    body.turn('jaw', 0.02 + shake * 1.6);
    for (const side of SIDES) body.turn('clavicle' + side, shake, 0, (side === 'L' ? 1 : -1) * 0.12 * shivers);
  }
  if (ill && !speaking) cough(body, time, now);
};

const cough = (body: Body, time: number, { seed, carrying }: Performance) => {
  const { pick, t } = spell(time, 4.5, seed + 23, 3);
  if (pick) return;
  const up = held(t, 0.12);
  const jerk = up * Math.max(0, Math.sin(t * 40)) ** 3;
  body.turn('spine04', 0.1 * up + 0.12 * jerk);
  body.turn('spine02', 0.12 * jerk);
  body.turn('head', 0.14 * up + 0.12 * jerk);
  if (!carrying) {
    body.touch('R', 'head', -0.01, -0.03, 0.13, up);
    body.hand('R', 'fist');
  }
  body.show({ squint: 0.8 * up, grimace: 0.4 * jerk });
  body.turn('jaw', 0.1 * jerk);
};

const wander = (time: number, seed: number) => (noise(time, seed * 91.7) - 0.5) * 2;
/** The same choice for a while, then another one. Returns which one it is and how far through it we are. */
const spell = (time: number, seconds: number, seed: number, choices: number) => {
  const count = Math.floor(time / seconds);
  const chance = noise(count * 7.31 + seed * 57, count * 3.7) * 9973;
  return { pick: Math.floor((chance - Math.floor(chance)) * choices), t: time / seconds - count };
};
/** Up at the start, held, and down at the end. */
const held = (t: number, edge = 0.2) => smoothstep(0, edge, t) * (1 - smoothstep(1 - edge, 1, t));

const breathe = (body: Body, time: number, hard: number) => {
  const breath = Math.sin(time * lerp(1.5, 5.5, hard)) * lerp(0.014, 0.034, hard);
  body.turn('spine02', breath);
  body.turn('neck01', -breath);
  for (const side of SIDES) body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * (breath + 0.4 * hard * 0.05) * 0.9);
};

const FEELINGS: [RegExp, Face, { chest: number; head: number }][] = [
  [/joy|cheer|excit|happy|glad|elat/, { smile: 0.75, squint: 0.2, raise: 0.15 }, { chest: -0.05, head: -0.05 }],
  [/hope|calm|content|reliev|grateful|warm|love|peace/, { smile: 0.38 }, { chest: -0.02, head: 0 }],
  [/proud|confiden|determin/, { smile: 0.2, press: 0.15, frown: 0.1 }, { chest: -0.08, head: -0.06 }],
  [/griev|heartbrok|sad|gloom|lonel|disappoint|resign|suffer|hurt/, { sad: 0.6, worry: 0.6 }, { chest: 0.12, head: 0.16 }],
  [/worr|concern|anxi|conflict|shaken|nervous|guilt|asham/, { worry: 0.65, press: 0.25 }, { chest: 0.05, head: 0.05 }],
  [/fright|afraid|scared|terrif/, { worry: 0.8, wide: 0.5, raise: 0.3 }, { chest: 0.06, head: 0 }],
  [/ang|bitter|furious|frustrat|jealous/, { frown: 0.8, press: 0.4, squint: 0.2 }, { chest: 0, head: 0.04 }],
  [/curio|surpris|wonder/, { raise: 0.45, wide: 0.15 }, { chest: 0.02, head: -0.03 }],
];

/** The mood in someone's face and back, and the blinking of their eyes. */
const feel = (body: Body, time: number, { emotion, seed, tired, doing }: Performance, afraid: boolean) => {
  const [, face, back] = FEELINGS.find(([words]) => words.test(emotion)) ?? [null, {}, { chest: 0, head: 0 }];
  // Moods come and go in a face.
  const strength = afraid ? 0.2 : 0.55 + 0.45 * wander(time * 0.11, seed + 21);
  body.show(Object.fromEntries(Object.entries(face).map(([name, much]) => [name, much! * strength])));
  if (afraid) body.show({ wide: 0.8, worry: 0.7, raise: 0.35, grimace: 0.25 });
  if (doing !== 'lie') {
    body.turn('spine02', back.chest + 0.08 * tired);
    body.turn('head', back.head + 0.05 * tired);
  }
  body.show({ squint: 0.25 * tired });
  const every = afraid ? 5 : 3.4 + 1.6 * seed;
  const blink = (time * (1 + 0.15 * Math.sin(time * 0.31))) % every;
  if (blink < 0.14 || (blink > 0.3 && blink < 0.42 && seed > 0.6)) body.show({ blink: 1 });
};

const gaze = (body: Body, time: number, { seed, lookAside, lookDown, doing }: Performance) => {
  const { pick } = spell(time, 0.7 + 0.8 * seed, seed + 3, 9);
  const jump = doing === 'lie' ? 0.1 : lookAside ? 0.05 : 0.16;
  body.look(lookAside * 0.3 + jump * ((pick % 3) - 1), lookDown * 0.3 + jump * 0.4 * (Math.floor(pick / 3) - 1));
};

/** Old people stoop, and their steps get shorter. */
const carryAge = (body: Body, { age }: Performance) => {
  const old = smoothstep(52, 82, age);
  body.turn('spine04', 0.1 * old);
  body.turn('spine02', 0.2 * old);
  body.turn('neck01', -0.16 * old);
  body.turn('head', -0.08 * old);
};

const walk: Act = (body, time, { walked, carrying, age, limp, emotion, seed, tired, cold }) => {
  const old = smoothstep(52, 82, age);
  const loaded = carrying === 'load';
  const heavy = /griev|sad|gloom|heartbrok|resign/.test(emotion) ? 1 : 0;
  const light = /joy|cheer|excit|proud/.test(emotion) ? 1 : 0;
  const length = 1.5 * (body.hip / 0.88) * (1 - 0.25 * old) * (1 - 0.35 * limp) * (0.95 + 0.1 * seed);
  const phase = walked / length;
  body.stride(phase, { length, stance: 0.6 + 0.05 * old + 0.03 * limp, lift: (0.05 + 0.02 * light) * (1 - 0.4 * old), limp, bend: 0.02 * old });
  const swing = Math.cos(phase * 2 * Math.PI);
  const free = 1 - 0.35 * heavy - 0.3 * old - 0.3 * tired + 0.25 * light;
  for (const side of SIDES) {
    // Each arm goes with the leg on the other side, bending more on its way forward.
    const forward = side === 'L' ? -swing : swing;
    const holds = carrying && side === 'R';
    body.arm(side, holds ? 0.12 + 0.05 * forward : 0.02 + 0.42 * free * forward, holds ? 0.05 : 0.32 * free * Math.max(0, forward) - 0.24, 0.02 + 0.02 * light, 0, 0.1 + 0.12 * forward, 0.15 * forward);
    body.turn('clavicle' + side, 0, (side === 'L' ? -1 : 1) * 0.05 * forward);
    if (cold > 0.5 && !carrying) body.hand(side, 'fist');
  }
  const twist = swing * 0.075;
  body.turn('spine04', 0.035 + 0.05 * limp, twist);
  body.turn('spine02', 0, -twist * 1.9);
  body.turn('neck01', -0.03, twist * 0.7);
  body.turn('head', 0.015 * Math.sin(phase * 4 * Math.PI), 0, 0.015 * Math.sin(phase * 2 * Math.PI));
  if (loaded) {
    // Both arms around it, leaning back against the weight.
    body.turn('spine04', -0.14);
    embrace(body);
  }
  const hop = limp * Math.max(0, Math.sin((phase + 0.42) * 2 * Math.PI));
  body.bob(-0.035 * hop, Math.sin(phase * 2 * Math.PI) * 0.022 + 0.1 * hop);
  if (limp > 0.2) body.show({ grimace: 0.5 * hop, frown: 0.4 });
  body.turn('head', 0, 0.16 * wander(time * 0.2, seed + 3));
};

/** Holds something big in front of the belly. */
const embrace = (body: Body) => {
  for (const side of SIDES) {
    body.armOnly(side, 0.55, 1.25, 0.12, -0.35, 0, 0.6);
    body.touch(side, 'spine04', side === 'L' ? 0.2 : -0.2, 0.02, 0.34);
    body.hand(side, 'cup');
  }
};

const run: Act = (body, _time, { walked, limp, carrying, age }) => {
  const length = 2.5 * (body.hip / 0.88) * (age > 60 ? 0.75 : 1);
  const phase = walked / length;
  body.stride(phase, { length, stance: 0.36, lift: 0.3, limp, bend: 0.045 });
  body.bob(0.055 * Math.abs(Math.sin((phase - 0.02) * 2 * Math.PI)));
  const swing = Math.cos(phase * 2 * Math.PI);
  for (const side of SIDES) {
    const forward = side === 'L' ? -swing : swing;
    body.arm(side, 0.15 + 0.85 * forward, 1.35 + 0.3 * forward, 0.1, -0.25 * Math.max(0, forward), 0, 0.2);
    if (!carrying) body.hand(side, age < 12 ? 'spread' : 'tense');
  }
  body.turn('spine04', 0.2, swing * 0.12);
  body.turn('spine02', 0.06, -swing * 0.26);
  body.turn('neck01', -0.16, swing * 0.1);
  body.turn('jaw', 0.09);
};

/** Step by step backwards, never turning around, palms towards the animal. */
const backAway: Act = (body, time, { walked, carrying }) => {
  const length = 0.8 * (body.hip / 0.88);
  body.stride(-walked / length, { length, stance: 0.68, lift: 0.04, bend: 0.05 });
  body.turn('spine04', 0.12);
  body.turn('neck01', -0.08);
  for (const side of SIDES) {
    if (carrying && side === 'R') body.arm('R', 0.5, 0.9, 0.1);
    else body.arm(side, 0.75 + 0.06 * wander(time * 0.8, side === 'L' ? 1 : 2), 0.75, 0.22, 0, -0.85, 0.3);
    body.hand(side, 'open');
  }
};

/** What people do when nothing asks for their hands. */
const IDLE: ((body: Body, up: number, time: number) => void)[] = [
  () => {}, () => {}, () => {},
  (body, up, time) => {
    // Scratches the back of the head.
    body.armOnly('R', 1.5 * up, 2 * up + 0.22, 0.5 * up, 0.2 * up);
    body.touch('R', 'head', -0.1, 0.1 + 0.012 * Math.sin(time * 11), -0.1, up);
    body.hand('R', 'tense');
    body.turn('head', 0.1 * up, 0, 0.09 * up);
  },
  (body, up) => {
    // A hand on the hip.
    body.touch('R', 'root', -0.17, 0.09, -0.01, up);
    body.arm('R', -0.35 * up, 0.8 * up, 0.55 * up);
    body.hand('R', 'cup');
  },
  (body, up, time) => {
    // Rubs both hands.
    for (const side of SIDES) {
      const slide = (side === 'L' ? 1 : -1) * 0.03 * Math.sin(time * 7);
      body.arm(side, 0.45 * up, 1.1 * up, -0.1 * up, -0.4 * up);
      body.touch(side, 'spine02', side === 'L' ? 0.03 : -0.03, 0.02 + slide, 0.3, up);
      body.hand(side, 'open');
    }
  },
  (body, up) => {
    // Wipes the brow with the back of the hand.
    body.arm('R', 1.6 * up, 1.7 * up, 0.3 * up);
    body.touch('R', 'head', -0.06, 0.14, 0.15, up);
    body.turn('head', 0.12 * up, 0, -0.06 * up);
    body.show({ squint: 0.6 * up });
  },
  (body, up) => {
    // Stretches the back.
    body.turn('spine04', -0.14 * up);
    body.turn('spine02', -0.16 * up);
    body.turn('head', -0.12 * up);
    for (const side of SIDES) {
      body.arm(side, -0.5 * up, 0.9 * up, 0.5 * up);
      body.touch(side, 'root', side === 'L' ? 0.1 : -0.1, 0.12, -0.15, up);
    }
    body.show({ blink: up > 0.8 ? 1 : 0, grimace: 0.2 * up });
  },
  (body, up) => {
    // Folds the arms.
    body.arm('L', 0.4 * up, 1.4 * up, -0.05 * up, -0.7 * up);
    body.arm('R', 0.45 * up, 1.5 * up, -0.05 * up, -0.7 * up);
    body.touch('L', 'spine02', -0.13, 0.02, 0.2, up);
    body.touch('R', 'spine02', 0.13, 0.06, 0.23, up);
    body.hand('L', 'cup');
    body.hand('R', 'cup');
  },
];

const stand: Act = (body, time, now) => {
  const { seed, cold, carrying, speaking, armHurts } = now;
  const shift = wander(time * 0.12, seed);
  body.bob(-0.004, shift * 0.03);
  body.turn('spine04', 0, 0.04 * wander(time * 0.1, seed + 12), -shift * 0.045);
  for (const side of SIDES) {
    const free = clamp((side === 'L' ? 1 : -1) * shift);
    const out = side === 'L' ? 1 : -1;
    body.turn('upperleg01' + side, -0.14 * free, out * 0.12, out * 0.045 - shift * 0.03);
    body.turn('lowerleg01' + side, 0.26 * free);
    body.turn('foot' + side, -0.12 * free);
    body.arm(side, 0.04 + 0.04 * wander(time * 0.3, seed + 1), 0.05 * wander(time * 0.23, seed + (side === 'L' ? 14 : 15)) - 0.3, 0, 0, 0.12, 0.1);
  }
  body.turn('head', 0.05 * wander(time * 0.25, seed + 2), 0.35 * wander(time * 0.18, seed + 3), 0.05 * wander(time * 0.13, seed + 4));
  if (speaking || carrying || armHurts > 0.05) return;
  const { pick, t } = spell(time, 7.5, seed, IDLE.length);
  IDLE[cold > 0.5 && pick < 3 && t > 0 ? 5 : pick](body, held(t), time);
};

const listen: Act = (body, time, now) => {
  stand(body, time, now);
  const nod = Math.max(0, wander(time * 0.35, now.seed + 5) - 0.2) * Math.sin(time * 6);
  body.turn('head', nod * 0.24, 0, 0.1 * wander(time * 0.2, now.seed + 4));
  body.show({ raise: 0.4 * Math.max(0, wander(time * 0.3, now.seed + 31)), smile: 0.2 * Math.max(0, wander(time * 0.17, now.seed + 32)) });
};

/** Hands that say the same as the words. `up` rises and falls with each of them. */
const GESTURES: ((body: Body, up: number, beat: number) => void)[] = [
  (body, up, beat) => {
    // Lays it out in front of them, palms up.
    for (const side of SIDES) {
      body.arm(side, 0.4 * up, (0.95 + 0.18 * beat) * up, 0.12 * up, 0, 0.1, 1.2 * up);
      body.hand(side, 'open');
    }
  },
  (body, up, beat) => {
    // One hand beats time.
    body.arm('R', (0.45 + 0.1 * beat) * up, (1.15 + 0.3 * beat) * up, 0.06, 0, 0.3 * beat * up);
    body.hand('R', 'pinch');
  },
  (body, up) => {
    // "I", with a hand on the heart.
    body.arm('R', 0.5 * up, 1.5 * up, 0, -0.6 * up);
    body.touch('R', 'spine02', 0.0, 0.06, 0.19, up);
    body.hand('R', 'open');
  },
  (body, up, beat) => {
    // Over there.
    body.arm('R', (1.1 + 0.05 * beat) * up, 0.35 * up, 0.35 * up, 0, 0, 0.3 * up);
    body.hand('R', 'point');
    body.turn('head', 0, -0.25 * up);
  },
  (body, up) => {
    // Who knows.
    for (const side of SIDES) {
      body.arm(side, 0.2 * up, 1.35 * up, 0.32 * up, 0, -0.35 * up, 1.3 * up);
      body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * 0.22 * up);
      body.hand(side, 'spread');
    }
    body.turn('head', 0, 0, 0.13 * up);
    body.show({ raise: 0.7 * up, press: 0.3 * up });
  },
  (body, up, beat) => {
    // This big.
    for (const side of SIDES) {
      body.arm(side, 0.7 * up, 0.9 * up, (0.2 + 0.1 * beat) * up, 0, 0, 0.1);
      body.hand(side, 'cup');
    }
  },
  (body, up) => {
    // A thoughtful hand at the chin.
    body.arm('R', 0.7 * up, 1.9 * up, -0.05, -0.4 * up);
    body.touch('R', 'head', -0.02, -0.03, 0.14, up);
    body.hand('R', 'cup');
    body.turn('head', 0.08 * up, 0, 0.07 * up);
    body.show({ frown: 0.3 * up });
  },
];

const speak: Act = (body, time, { seed, doing, carrying, armHurts }) => {
  const beat = wander(time * 1.7, seed + 7);
  // Vowels open the mouth, m and p close it, o and u round the lips.
  const rhythm = noise(time * 1.4, seed + 9) > 0.22 ? 1 : 0.08;
  const open = Math.max(0, 0.45 * Math.sin(time * 14) + 0.75 * wander(time * 7, seed)) * rhythm;
  const round = Math.max(0, wander(time * 5, seed + 17)) * rhythm;
  body.turn('jaw', 0.17 * open);
  body.show({
    pucker: 0.75 * round, press: rhythm > 0.5 ? 0.5 * Math.max(0, wander(time * 6.1, seed + 18) - 0.45) : 0, smile: 0.25 * Math.max(0, wander(time * 0.9, seed + 19)),
    raise: 0.55 * Math.max(0, wander(time * 0.8, seed + 20)), grimace: 0.2 * open,
  });
  body.turn('head', 0.08 * beat, 0.07 * wander(time * 1.1, seed + 8), 0.06 * wander(time * 0.9, seed));
  body.turn('spine02', 0.03 * beat);
  if (carrying || armHurts > 0.05) return;
  const { pick, t } = spell(time, 2.6 + seed, seed + 2, GESTURES.length);
  if (doing === 'campfire') body.free('upperarm01R', 'lowerarm01R');
  if (doing === 'huddle' || doing === 'tell') for (const side of SIDES) body.arm(side, 0.7, 0.5, 0.05, -0.2);
  GESTURES[pick](body, held(t, 0.25), beat);
};

const seated: Act = (body, time, now) => {
  body.sit(now.seat);
  body.turn('spine04', 0.14 + 0.04 * wander(time * 0.15, now.seed), 0.05 * wander(time * 0.09, now.seed + 8));
  body.turn('spine02', 0.1);
  body.turn('neck01', -0.12);
  for (const side of SIDES) {
    body.arm(side, 0.42, 0.72, 0.03, -0.25, 0, -0.35);
    body.hand(side, 'cup');
  }
  body.turn('head', 0.05 * wander(time * 0.3, now.seed + 2), 0.25 * wander(time * 0.2, now.seed + 3), 0.05 * wander(time * 0.16, now.seed + 4));
};

const cycle = (time: number, seconds: number) => (time / seconds) % 1;
/** 0 to 1 slowly, then back to 0 with force. */
const windUp = (t: number) => (t < 0.62 ? Math.sin((t / 0.62) * (Math.PI / 2)) ** 2 : t < 0.76 ? 1 - ((t - 0.62) / 0.14) ** 2 : 0);

const swingTool = (body: Body, raise: number, high: number, low: number, bend: number) => {
  body.crouch(0.18 + 0.14 * (1 - raise));
  body.turn('spine04', bend * (1 - raise) - 0.1 * raise, 0.12 * raise);
  body.turn('spine02', bend * 0.5 * (1 - raise), 0.14 * raise);
  body.turn('neck01', -bend * 0.5 * (1 - raise));
  body.turn('head', 0.1, -0.2 * raise);
  const forward = low + (high - low) * raise;
  body.arm('R', forward, 0.35 + 0.65 * raise, -0.12, 0, 0.75 * (1 - raise));
  body.arm('L', forward + 0.05, 0.45 + 0.6 * raise, -0.32 - 0.12 * raise, 0, 0);
  for (const side of SIDES) body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * 0.14 * raise);
  body.show({ press: 0.5 * raise, grimace: raise < 0.1 ? 0.45 : 0, frown: 0.35 });
};

const pick: Act = (body, time, { seed }) => {
  const up = clamp(wander(time * 0.12, seed + 6) * 3 - 0.6);
  // Reaches out, plucks, and lays it into the basket on the other arm.
  const t = cycle(time, 2.4);
  const out = smoothstep(0, 0.35, t) * (1 - smoothstep(0.5, 0.85, t));
  body.crouch(0.66 * (1 - up) + 0.03);
  body.turn('spine04', 0.5 * (1 - up) + 0.1 * out);
  body.turn('spine02', 0.3 * (1 - up) + 0.1, -0.12 * out);
  body.turn('neck01', -0.15);
  body.turn('head', 0.2 * (1 - up), -0.1 + 0.25 * wander(time * 0.4, seed));
  body.arm('R', 0.7 + 0.45 * out, 0.85 - 0.65 * out, 0.1 * out - 0.12 * (1 - out), -0.35 * (1 - out), 0.25 * out, 0.4 * (1 - out));
  body.arm('L', 0.6, 0.8, 0.02);
  body.hand('R', t > 0.3 && t < 0.82 ? 'pinch' : 'open');
  body.look(0, 0.25);
};

const look: Act = (body, time, now) => {
  stand(body, time, { ...now, carrying: now.carrying ?? 'nothing' });
  const shade = clamp(wander(time * 0.1, now.seed + 6) * 4 - 0.8);
  body.turn('head', -0.08, 0.55 * wander(time * 0.22, now.seed + 3));
  body.turn('spine02', 0, 0.2 * wander(time * 0.22, now.seed + 3));
  if (now.carrying) return;
  body.arm('R', 1.35 * shade, 1.75 * shade, 0.35 * shade, -0.5 * shade);
  body.touch('R', 'head', -0.04, 0.13, 0.17, shade);
  body.hand('R', shade > 0.3 ? 'open' : 'relaxed');
  body.show({ squint: 0.8 * shade });
};

/** Weight low, one foot ahead, ready to jump. */
const braced = (body: Body, time: number, much: number) => {
  body.crouch(0.3 * much);
  body.turn('upperleg01L', -0.32 * much);
  body.turn('footL', 0.32 * much);
  body.turn('upperleg01R', 0.3 * much, 0, -0.06);
  body.turn('footR', -0.3 * much);
  body.turn('spine04', 0.2 * much, 0.03 * wander(time * 1.3, 4));
  body.turn('neck01', -0.14 * much);
  body.bob(0.008 * Math.sin(time * 9) * much);
};

const AFRAID = new Set(['run', 'back', 'freeze', 'brave', 'shout', 'throw', 'shield', 'climb', 'fallen']);

const ACTIONS: Record<string, Act> = {
  stand,
  talk: listen,
  campfire: (body, time, now) => {
    seated(body, time, now);
    if (now.speaking || now.armHurts > 0.05) return;
    const { pick: what, t } = spell(time, 6, now.seed, 4);
    const up = held(t);
    if (what === 0) {
      // Drinks from the bowl.
      body.arm('L', 0.35 * up, 1.2 * up, 0, -0.1 * up);
      body.touch('L', 'head', 0.03, -0.02, 0.17, up);
      body.turn('head', -0.12 * up);
      body.show({ pucker: 0.7 * up });
    } else if (what === 1) {
      // Holds a hand towards the flames.
      body.arm('R', 0.45 * up, -0.35 * up, 0, 0.2 * up, -0.7 * up);
      body.hand('R', 'spread');
    } else if (what === 2) {
      // Looks into the fire, chin in the hand.
      body.turn('spine04', 0.14 * up);
      body.touch('R', 'head', -0.02, -0.02, 0.12, up);
      body.hand('R', 'cup');
      body.look(0, 0.2 * up);
    }
  },
  rest: seated,
  study: (body, time, now) => {
    seated(body, time, now);
    body.turn('spine02', 0.12);
    body.turn('head', 0.32, 0.12 * Math.sin(time * 0.5));
    const page = clamp(Math.sin(time * 0.4) * 5 - 4);
    body.arm('L', 0.32, 0.42, 0, -0.1);
    body.arm('R', 0.32 + 0.15 * page, 0.42, 0.1 * page, -0.1);
    body.hand('R', 'point');
    body.look(0.15 * Math.sin(time * 2.2), 0.2);
  },
  wood: (body, time) => swingTool(body, windUp(cycle(time, 2.5)), 2.15, 0.85, 0.5),
  farm: (body, time) => swingTool(body, windUp(cycle(time, 2.1)), 1.45, 0.65, 0.42),
  build: (body, time) => hammer(body, time, 0.9),
  craft: (body, time) => hammer(body, time, 0.72),
  forage: pick,
  herbs: pick,
  water: (body, time) => {
    const dip = clamp(Math.sin(time * 0.6) * 1.6 + 0.3);
    body.crouch(0.25 + 0.55 * dip);
    body.turn('spine04', 0.2 + 0.5 * dip);
    body.turn('spine02', 0.25 * dip);
    body.turn('neck01', -0.2 * dip);
    body.arm('R', 0.4 + 0.6 * dip, 0.4 - 0.3 * dip, 0);
    body.arm('L', 0.35 + 0.5 * dip, 0.5 - 0.2 * dip, 0);
    body.hand('L', dip > 0.5 ? 'spread' : 'cup');
    body.look(0, 0.25);
  },
  fish: (body, time, now) => {
    stand(body, time, now);
    const tug = Math.max(0, wander(time * 0.25, now.seed + 6) - 0.45) * Math.sin(time * 5);
    body.turn('spine04', 0.06 - 0.1 * tug);
    body.arm('R', 0.35 + 0.35 * tug, 0.95, -0.05, 0, 0.6);
    body.arm('L', 0.5 + 0.3 * tug, 0.85, -0.25);
    body.look(0, 0.25);
    body.show({ squint: 0.3 });
  },
  well: (body, time, now) => ACTIONS.water(body, time, now),
  hunt: (body, time, now) => {
    look(body, time, { ...now, carrying: 'spear' });
    body.crouch(0.24);
    body.turn('spine04', 0.16);
    body.arm('R', 0.35, 0.95, 0.05, 0.05);
    body.arm('L', 0.6, 0.6, 0.05);
    body.hand('L', 'open');
    body.show({ squint: 0.5, press: 0.3 });
  },
  explore: look,
  guard: (body, time, now) => {
    look(body, time * 0.8, { ...now, seed: now.seed * 0.2, carrying: 'spear' });
    body.arm('R', 0.2, 1.05, 0.1, 0.1);
  },
  /** Kneels beside somebody who is hurt and works on the wound. */
  care: (body, time, now) => {
    const { pick: what, t } = spell(time, 5, now.seed, 3);
    const up = held(t);
    body.kneel(0.75 - 0.35 * (what === 0 ? up : 0));
    body.turn('spine04', 0.38);
    body.turn('spine02', 0.28);
    body.turn('neck01', -0.05);
    body.turn('head', 0.22);
    const rub = 0.05 * Math.sin(time * 3.2);
    body.arm('L', 0.75, 0.35 + rub, 0.05, -0.1, 0.2);
    body.arm('R', 0.8 + rub, 0.35 - rub, 0.02, -0.15, 0.2);
    body.hand('L', 'cup');
    body.hand('R', what === 1 ? 'pinch' : 'cup');
    if (what === 2) body.turn('head', -0.25 * up, 0.35 * up); // looks into their face
    body.look(0, 0.2);
    body.show({ worry: 0.5, press: 0.2 });
  },
  /** On their back on a hide, breathing with care. */
  lie: (body, time, now) => {
    body.lay(-1.5, 0.17);
    body.turn('neck01', 0.22);
    body.turn('head', 0.16, 0.35 * wander(time * 0.12, now.seed), 0.1);
    body.turn('upperleg01L', -0.42);
    body.turn('lowerleg01L', 0.8);
    body.turn('upperleg01R', 0, 0, -0.12);
    body.arm('L', 0.1, 0.45, 0.2);
    body.arm('R', 0.35, 1.35, 0, -0.5);
    body.touch('R', 'spine04', 0.02, 0.05, 0.17);
    const pain = Math.max(0, wander(time * 0.16, now.seed + 3) - 0.1);
    body.show({ blink: noise(time * 0.05, now.seed * 7) > 0.42 ? 1 : 0, grimace: pain, frown: pain, worry: 0.4 });
    body.turn('spine02', 0.02 * Math.sin(time * 2));
  },
  /** Thrown to the ground, pushing away with hands and heels. */
  fallen: (body, time, now) => {
    const kick = Math.sin(time * 4.2);
    body.lay(-0.95, 0.24);
    body.turn('neck01', 0.45);
    body.turn('head', 0.2);
    body.turn('upperleg01L', -0.95 + 0.16 * kick);
    body.turn('lowerleg01L', 1.35 - 0.3 * kick);
    body.turn('upperleg01R', now.limp ? -0.35 : -0.8 - 0.16 * kick);
    body.turn('lowerleg01R', now.limp ? 0.3 : 1.2 + 0.3 * kick);
    body.arm('L', -0.75, 0.35, 0.35, 0, -0.9);
    if (now.progress < 0.62) {
      body.arm('R', 1.7 + 0.12 * kick, 0.7, 0.15);
      body.hand('R', 'spread');
      body.turn('jaw', 0.2);
    } else if (now.limp) body.touch('R', 'upperleg01R', 0, -0.2, 0.1);
    else body.arm('R', -0.75, 0.35, 0.35, 0, -0.9);
    body.hand('L', 'spread');
    body.show({ grimace: 0.8, frown: 0.4, wide: 0.4 });
  },
  /** Cannot move. Only the knees and the hands shake. */
  freeze: (body, time) => {
    const shake = Math.sin(time * 31) * 0.012 + Math.sin(time * 43) * 0.009;
    body.crouch(0.12 + shake * 0.6);
    body.turn('spine02', 0.1 + shake);
    for (const side of SIDES) {
      body.arm(side, 0.45, 1.75, -0.02, -0.25, shake * 3);
      body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * 0.2);
      body.hand(side, 'fist');
    }
    body.turn('jaw', 0.05);
    body.show({ wide: 0.6, worry: 0.4 });
  },
  /** Faces it, weapon first. */
  brave: (body, time, now) => {
    braced(body, time, 1);
    const thrust = windUp(cycle(time, 1.9)) * smoothstep(0.3, 0.45, now.progress);
    body.arm('R', 0.65 + 0.35 * thrust, 1.25 - 0.85 * thrust, 0.08, 0, -0.1);
    if (now.carrying) body.arm('L', 0.95, 0.7, -0.1, -0.3);
    else body.arm('L', 0.9, 0.95, 0.2, 0, -0.4);
    body.hand('L', 'spread');
    body.turn('spine02', 0, 0.22 - 0.3 * thrust);
    body.show({ frown: 0.9, grimace: 0.4 + 0.4 * thrust });
    body.turn('jaw', 0.12 * thrust);
  },
  /** Makes themselves as big and as loud as they can. */
  shout: (body, time, now) => {
    braced(body, time, 0.5);
    const wave = Math.sin(time * 6.5);
    body.arm('L', 2.45 + 0.28 * wave, 0.45, 0.42);
    body.arm('R', now.carrying ? 2.1 - 0.3 * wave : 2.45 - 0.28 * wave, 0.45, 0.42);
    for (const side of SIDES) {
      body.hand(side, 'spread');
      body.turn('clavicle' + side, 0, 0, (side === 'L' ? 1 : -1) * 0.25);
    }
    const yell = 0.55 + 0.45 * Math.sin(time * 4.3);
    body.turn('jaw', 0.32 * Math.max(0.15, yell));
    body.show({ frown: 0.8, grimace: 0.4 * yell, squint: 0.3 * yell });
    body.turn('head', -0.08 * yell);
  },
  /** Picks up stones and throws them. */
  throw: (body, time) => {
    const t = cycle(time, 2.3);
    const down = held(clamp(t / 0.4), 0.3);
    const back = smoothstep(0.4, 0.62, t) * (1 - smoothstep(0.66, 0.74, t));
    const out = smoothstep(0.66, 0.74, t) * (1 - smoothstep(0.82, 1, t));
    braced(body, time, 0.5 + 0.2 * out);
    body.crouch(0.6 * down);
    body.turn('spine04', 0.55 * down + 0.2 * out);
    body.turn('spine02', 0.1 * out, -0.55 * back + 0.5 * out);
    body.arm('R', 0.6 * down + 2.2 * back + 1.5 * out, 0.2 * down + 1.7 * back + 0.15 * out + 0.2, 0.55 * back);
    body.arm('L', 0.25 + 0.95 * back, 0.5, 0.1);
    body.hand('R', out > 0.2 ? 'open' : 'fist');
    body.hand('L', 'open');
    body.show({ frown: 0.7, grimace: 0.6 * out, press: 0.4 * back });
  },
  /** Arms wide, between the animal and somebody they love. */
  shield: (body, time, now) => {
    braced(body, time, 0.8);
    body.arm('L', 0.35, 0.3, 1.15 + 0.05 * wander(time, 3), 0, -0.3);
    if (now.carrying) body.arm('R', 0.8, 1, 0.15);
    else body.arm('R', 0.35, 0.3, 1.15 + 0.05 * wander(time, 5), 0, -0.3);
    for (const side of SIDES) body.hand(side, 'spread');
    body.turn('jaw', 0.06 + 0.08 * Math.max(0, Math.sin(time * 5)));
    body.show({ frown: 0.8, grimace: 0.35 });
  },
  /** On the ground, arms around the knees, listening to the rain or to somebody. */
  huddle: (body, time, now) => {
    const open = now.seed > 0.55 ? 0.7 : 0;
    body.sitLow(open);
    body.turn('spine04', 0.34 - 0.08 * open, 0.05 * wander(time * 0.1, now.seed + 8));
    body.turn('spine02', 0.22);
    body.turn('neck01', -0.24);
    body.turn('head', -0.06 + 0.07 * wander(time * 0.2, now.seed + 2), 0.35 * wander(time * 0.14, now.seed + 3));
    if (now.speaking) return;
    for (const side of SIDES) {
      const out = side === 'L' ? 1 : -1;
      body.arm(side, 1.05, 0.6, 0.02 + 0.2 * open, -0.35);
      body.touch(side, open ? 'lowerleg01' + side : 'lowerleg01L', open ? 0 : -0.06 + 0.07 * out, open ? -0.02 : -0.12, open ? 0.07 : 0.13);
      body.hand(side, open ? 'relaxed' : 'cup');
    }
  },
  /** Works on something small in the lap. */
  mend: (body, time, now) => {
    body.sitLow(0.75);
    body.turn('spine04', 0.3);
    body.turn('spine02', 0.24);
    body.turn('neck01', -0.05);
    body.turn('head', 0.24, 0.08 * wander(time * 0.2, now.seed));
    const pause = noise(time * 0.12, now.seed * 9) > 0.66;
    const beat = pause ? 0 : windUp(cycle(time + now.seed, 1.1));
    body.arm('R', 0.55 + 0.2 * beat, 1.15 + 0.35 * beat, 0.05, -0.3, 0.2);
    body.arm('L', 0.6, 1.1, 0.02, -0.4);
    body.hand('L', 'cup');
    body.look(0, 0.25);
    body.show({ press: 0.25, frown: 0.2 });
  },
  ponder: (body, time, now) => {
    ACTIONS.huddle(body, time, now);
    const { pick, t } = spell(time, 6, now.seed + 5, 2);
    const up = pick ? held(t) : 0;
    body.touch('R', 'head', -0.02, -0.03, 0.14, up);
    body.show({ frown: 0.3 });
  },
  /** Tells a child something, with hands that show how it was. */
  tell: (body, time, now) => {
    body.sitLow(0.6);
    body.turn('spine04', 0.24 + 0.06 * wander(time * 0.3, now.seed));
    body.turn('spine02', 0.12);
    body.turn('neck01', -0.1);
    const { pick, t } = spell(time, 3.2, now.seed + 2, GESTURES.length);
    if (!now.speaking) GESTURES[pick](body, held(t, 0.25), wander(time * 1.7, now.seed));
    body.turn('jaw', 0.09 * Math.max(0, Math.sin(time * 11)) * noise(time * 1.2, now.seed));
    body.show({ raise: 0.3, smile: 0.2 });
  },
  /** Small on the ground, hands over the ears. */
  cower: (body, time) => {
    const shake = 0.012 * Math.sin(time * 33);
    body.sitLow(0);
    body.turn('spine04', 0.5 + shake);
    body.turn('spine02', 0.42);
    body.turn('head', 0.3);
    for (const [side, x] of [['L', 0.1], ['R', -0.1]] as const) {
      body.arm(side, 1.6, 2, 0.35);
      body.touch(side, 'head', x, 0.07, 0.02);
      body.hand(side, 'cup');
    }
    body.show({ blink: 1, worry: 0.8, grimace: 0.5 });
  },
  /** Holds on to a pole or a rope that wants to fly away. */
  brace: (body, time) => {
    const gust = 0.5 + 0.35 * Math.sin(time * 1.7) + 0.15 * Math.sin(time * 4.7);
    braced(body, time, 0.8 + 0.3 * gust);
    body.lay(-0.16 * gust, body.standing);
    for (const side of SIDES) {
      body.arm(side, 1.25 + (side === 'L' ? 0.3 : 0), 0.35 - 0.2 * gust, -0.1);
      body.hand(side, 'grip');
    }
    body.turn('spine02', 0.1, 0.1 * Math.sin(time * 1.1));
    body.show({ grimace: 0.4 + 0.4 * gust, frown: 0.6, squint: 0.6 });
  },
  /** Digs into the ground with a stick or a blade. */
  dig: (body, time) => swingTool(body, windUp(cycle(time, 1.7)), 1.15, 0.5, 0.62),
  /** Packs earth and stones onto the wall. */
  dam: (body, time) => {
    const t = cycle(time, 2.2);
    const press = held(clamp(t * 1.6), 0.3);
    body.kneel(0.35);
    body.turn('spine04', 0.5 + 0.14 * press);
    body.turn('spine02', 0.28);
    body.turn('neck01', -0.25);
    for (const side of SIDES) {
      const way = side === 'L' ? 1 : -1;
      body.arm(side, 0.75 + 0.15 * press, 0.25 + 0.25 * (1 - press), 0.05 + 0.12 * Math.sin(time * 1.3 + way), -0.1, -0.7 * press);
      body.hand(side, 'spread');
    }
    body.look(0, 0.25);
    body.show({ press: 0.5 * press, frown: 0.4 });
  },
  /** Lifts or sets down something heavy. */
  haul: (body, time) => {
    const down = 0.5 + 0.5 * Math.sin(time * 1.6);
    body.crouch(0.75 * down);
    body.turn('spine04', 0.55 * down);
    body.turn('spine02', 0.2 * down);
    for (const side of SIDES) {
      body.arm(side, 0.7, 0.9 - 0.5 * down, 0.1, -0.2);
      body.hand(side, 'cup');
    }
    body.show({ press: 0.6, grimace: 0.2 });
  },
  /** Kneels and does small things with both hands: measures, stuffs, piles up. */
  tend: (body, time, now) => {
    body.kneel(0.7);
    body.turn('spine04', 0.32 + 0.06 * Math.sin(time * 0.8));
    body.turn('spine02', 0.2);
    body.turn('head', 0.18);
    for (const side of SIDES) {
      const way = side === 'L' ? 0 : 1.6;
      body.arm(side, 0.72 + 0.16 * Math.sin(time * 1.9 + way), 0.5 + 0.2 * Math.sin(time * 1.9 + way + 0.8), 0.06, -0.1, 0.2);
      body.hand(side, Math.sin(time * 1.9 + way + now.seed) > 0 ? 'pinch' : 'open');
    }
    body.look(0, 0.25);
  },
  /** Stirs what boils over the fire. */
  brew: (body, time, now) => {
    seated(body, time, now);
    body.turn('spine04', 0.2);
    body.armOnly('R', 0.85 + 0.08 * Math.sin(time * 2.4), 0.45 + 0.08 * Math.cos(time * 2.4), 0.06 * Math.cos(time * 2.4), -0.1, 0.3);
    body.hand('R', 'grip');
    body.look(0, 0.25);
  },
  /** Asks the river or the sky for something, arms up, bowing deep. */
  plead: (body, time, now) => {
    const { t } = spell(time, 5 + now.seed, now.seed, 2);
    const bow = held(clamp((t - 0.55) / 0.45), 0.35);
    body.crouch(0.3 * bow);
    body.turn('spine04', 0.8 * bow - 0.12 * (1 - bow));
    body.turn('spine02', 0.3 * bow - 0.1 * (1 - bow));
    body.turn('head', 0.2 * bow - 0.3 * (1 - bow));
    const sway = 0.12 * Math.sin(time * 1.4);
    for (const side of SIDES) {
      body.arm(side, lerp(2.5 + sway, 1.2, bow), 0.35, 0.3 * (1 - bow), 0, -0.2, 1);
      body.hand(side, 'open');
    }
    body.turn('jaw', 0.1 * Math.max(0, Math.sin(time * 5)) * (1 - bow));
    body.show({ worry: 0.5, blink: bow > 0.5 ? 1 : 0 });
  },
  /** Throws water at the flames, one skin after the other. */
  douse: (body, time) => {
    const t = cycle(time, 1.8);
    const back = smoothstep(0, 0.4, t) * (1 - smoothstep(0.42, 0.55, t));
    const out = smoothstep(0.42, 0.55, t) * (1 - smoothstep(0.65, 1, t));
    braced(body, time, 0.8);
    body.turn('spine02', 0.15 * out, -0.5 * back + 0.35 * out);
    for (const side of SIDES) body.arm(side, 0.35 + 1.25 * out - 0.25 * back, 0.7 - 0.4 * out, 0.05, side === 'R' ? 0.2 * back : -0.3 * back);
    body.show({ grimace: 0.4, frown: 0.7, squint: 0.7, wide: 0.2 });
  },
  rebuild: (body, time, now) => (now.seed > 0.5 ? ACTIONS.build : ACTIONS.dig)(body, time, now),
  /** Stands in the river and pours water over the neck. */
  wade: (body, time, now) => {
    stand(body, time, { ...now, carrying: 'nothing' });
    const t = cycle(time + now.seed * 9, 5);
    const scoop = held(clamp(t / 0.4), 0.35);
    const pour = held(clamp((t - 0.4) / 0.45), 0.3);
    body.crouch(0.5 * scoop);
    body.turn('spine04', 0.7 * scoop + 0.2 * pour);
    body.turn('head', 0.3 * pour);
    for (const side of SIDES) {
      body.arm(side, 0.7 * scoop + 1.7 * pour, 0.3 * scoop + 1.6 * pour, 0.1 * pour);
      body.touch(side, 'head', side === 'L' ? 0.05 : -0.05, 0.1, -0.06, pour);
      body.hand(side, 'cup');
    }
    body.show({ smile: 0.6 * pour, blink: pour > 0.4 ? 1 : 0 });
  },
  /** Jumps, as only children jump into puddles. */
  hop: (body, time, now) => {
    const t = cycle(time + now.seed, 0.85);
    const air = t > 0.35 ? Math.sin(((t - 0.35) / 0.65) * Math.PI) : 0;
    const crouch = t < 0.35 ? Math.sin((t / 0.35) * Math.PI) : 0;
    body.crouch(0.15 + 0.4 * crouch + 0.25 * air);
    body.bob(0.24 * air);
    body.turn('spine04', 0.15 * crouch);
    for (const side of SIDES) {
      body.arm(side, 0.2 + 0.5 * air, 0.6, 0.25 + 0.8 * air);
      body.hand(side, 'spread');
    }
    body.turn('jaw', 0.12 * air);
    body.show({ smile: 0.9, raise: 0.4 });
  },
  /** Hands around the mouth, so that the others hear it. */
  call: (body, time, now) => {
    stand(body, time, { ...now, carrying: 'nothing' });
    const { t } = spell(time, 4, now.seed, 1);
    const up = held(t, 0.15);
    body.turn('spine02', -0.1 * up);
    for (const side of SIDES) {
      body.arm(side, 1.3 * up, 1.9 * up, 0.25 * up);
      body.touch(side, 'head', side === 'L' ? 0.08 : -0.08, 0.0, 0.13, up);
      body.hand(side, 'cup');
    }
    body.turn('jaw', 0.26 * up * (t > 0.2 && t < 0.75 ? 1 : 0));
    body.turn('head', 0, 0.5 * Math.sin(Math.floor(time / 4) * 2.1));
  },
  /** Hugging a trunk, pulling up hand over hand. */
  climb: (body, time, now) => {
    const pull = Math.sin(time * 3.4) * (now.progress < 0.5 ? 1 : 0.05);
    for (const [side, way] of [['L', 1], ['R', -1]] as const) {
      body.arm(side, 2.2 + 0.45 * way * pull, 0.8 - 0.4 * way * pull, -0.15, -0.3);
      body.turn('upperleg01' + side, -0.95 - 0.35 * way * pull, 0, 0.35 * way);
      body.turn('lowerleg01' + side, 1.55 + 0.3 * way * pull);
      body.turn('foot' + side, 0.2);
      body.hand(side, 'cup');
    }
    body.turn('head', now.progress < 0.5 ? -0.3 : 0.25, now.progress < 0.5 ? 0 : 0.7);
  },
};

const hammer = (body: Body, time: number, rhythm: number) => {
  const pause = noise(time * 0.12, 5) > 0.68;
  const raise = pause ? 0.25 : windUp(cycle(time, rhythm));
  body.crouch(0.08);
  body.turn('spine04', 0.2);
  body.turn('spine02', 0.12, 0.08 * raise);
  body.turn('head', pause ? 0.26 : 0.18, 0, pause ? 0.12 : 0);
  body.arm('R', 0.75 + 0.35 * raise, 0.75 + 0.65 * raise, 0.02, 0, 0.3 * (1 - raise));
  body.arm('L', 0.8, 0.75, 0, -0.15);
  body.hand('L', 'pinch');
  body.look(0, 0.25);
  body.show({ press: 0.35, frown: 0.25, squint: raise < 0.1 ? 0.5 : 0.1 });
};
