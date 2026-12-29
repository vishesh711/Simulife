/** The animals one sees: those that people meet, those that pass far away, the goats and the dogs. */

import * as THREE from 'three';
import type { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Species, VillageState } from '@/services/api';
import type { BeastDoing, BeastMoment } from './encounters';
import { boundTo, Fur, growFur, thinOut } from './fur';
import { distance, headingTo, heightAt, inWorld, PEN, Point } from './layout';
import { clamp, lerp, noise, smoothstep } from './noise';

type Kind = Species | 'goat' | 'dog';
const COATS: Partial<Record<Kind, Fur>> = {
  wolf: { density: 330, droop: 0.35, sweep: 0.8 },
  dog: { density: 330, droop: 0.35, sweep: 0.8 },
  bear: { density: 250, droop: 0.5, sweep: 0.5 },
  lion: { density: 420, droop: 0.2, sweep: 1 },
  boar: { density: 240, droop: 0.2, sweep: 1 },
  goat: { density: 400, droop: 0.9, sweep: 0.3 },
};
const TINTS: Partial<Record<Kind, string>> = { goat: '#e6cdaa', dog: '#d9a877', wolf: '#aba095' };
const PELVIS = 'pelvis';
const LIMBS = [['hind', 'L'], ['front', 'L'], ['hind', 'R'], ['front', 'R']] as const;

interface Limb {
  upper: THREE.Object3D;
  lower: THREE.Object3D;
  ankle: THREE.Object3D;
  paw: THREE.Object3D;
  hip: THREE.Vector3;
  heel: THREE.Vector3;
  /** From the paw up to the ankle when standing */
  shank: THREE.Vector3;
  lengths: [number, number];
  rests: [number, number];
  /** 1 if the knee points forward */
  knee: number;
  front: boolean;
}

/** One animal and everything its body can do. */
class Creature extends THREE.Group {
  private readonly bones: Record<string, THREE.Object3D> = {};
  private readonly limbs: Limb[] = [];
  private readonly pelt: THREE.SkinnedMesh[] = [];
  private readonly rest: number = 0;
  private readonly joints: THREE.Object3D[] = [];
  private readonly seed = Math.random();
  private pose = { pitch: 0, roll: 0, drop: 0, neck: 0, head: 0, jaw: 0, aside: 0, tail: 0, lash: 0, ears: 0 };
  private settled = false;

  constructor(readonly kind: Kind, model: THREE.Object3D) {
    super();
    this.add(model);
    boundTo(this, 0.7, 2.4);
    model.traverse((object) => {
      if ((object as THREE.Bone).isBone) this.bones[object.name] = object;
      if (object.name.endsWith(' fur')) this.pelt.push(object as THREE.SkinnedMesh);
    });
    if (kind === 'snake') {
      for (let i = 0; this.bones[`joint${i}`]; i++) this.joints.push(this.bones[`joint${i}`]);
      return;
    }
    this.rest = this.bones[PELVIS].position.y;
    const at = (name: string) => this.bones[name].getWorldPosition(new THREE.Vector3());
    for (const [limb, side] of LIMBS) {
      const names = ['upper', 'lower', 'ankle', 'paw'].map((joint) => `${limb}_${joint}${side}`);
      const [hip, knee, ankle, paw] = names.map(at);
      const angle = (a: THREE.Vector3, b: THREE.Vector3) => Math.atan2(b.z - a.z, a.y - b.y);
      const [upper, lower, heel, foot] = names.map((name) => this.bones[name]);
      this.limbs.push({
        upper, lower, ankle: heel, paw: foot, hip, heel: ankle, shank: ankle.clone().sub(paw), lengths: [Math.hypot(knee.y - hip.y, knee.z - hip.z), Math.hypot(ankle.y - knee.y, ankle.z - knee.z)],
        rests: [angle(hip, knee), angle(knee, ankle)], knee: angle(hip, knee) > angle(hip, ankle) ? 1 : -1, front: limb === 'front',
      });
    }
  }

  /** Moves the body to where it is now. */
  act(now: { x: number; z: number; heading: number; doing: BeastDoing; walked: number; size: number }, time: number, delta: number, away: number) {
    const jump = !this.settled || Math.hypot(now.x - this.position.x, now.z - this.position.z) > 4;
    this.settled = true;
    this.position.set(now.x, heightAt(now.x, now.z), now.z);
    this.scale.setScalar(now.size);
    let turn = now.heading - this.rotation.y;
    turn = Math.atan2(Math.sin(turn), Math.cos(turn));
    this.rotation.y += turn * (jump ? 1 : 1 - Math.exp(-delta * 5));
    if (this.kind === 'snake') this.slither(now, time);
    else this.move(now, time + this.seed * 50, jump ? 1 : 1 - Math.exp(-delta * 8));
    thinOut(this.pelt, away);
  }

  private move({ doing, walked, size }: { doing: BeastDoing; walked: number; size: number }, time: number, ease: number) {
    const wander = (speed: number, salt: number) => (noise(time * speed, salt * 13.7) - 0.5) * 2;
    const goal = { pitch: 0, roll: 0, drop: 0, neck: 0, head: 0, jaw: 0, aside: 0.35 * wander(0.25, 1), tail: 0, lash: 0.12 * wander(0.4, 2), ears: 0 };
    const { kind, rest } = this;
    const feline = kind === 'lion';
    let bounce = 0;
    if (doing === 'walk') {
      goal.neck = kind === 'bear' ? 0.25 : kind === 'goat' ? 0 : 0.18;
      goal.head = 0.06;
      if (feline || kind === 'wolf') goal.drop = 0.05 * rest;
      goal.lash = 0.2 * Math.sin(time * 1.4);
    } else if (doing === 'run') {
      goal.neck = 0.2;
      goal.head = -0.1;
      goal.tail = kind === 'wolf' || kind === 'dog' ? -0.75 : -0.4;
      goal.jaw = 0.18;
      goal.ears = 0.6;
      goal.aside = 0;
    } else if (doing === 'graze') {
      const down = smoothstep(0.32, 0.44, noise(time * 0.13, 5));
      goal.neck = 0.95 * down;
      goal.head = 0.45 * down;
      goal.jaw = down * 0.1 * Math.max(0, Math.sin(time * 6));
      goal.tail = 0.3 * Math.max(0, wander(1.2, 6));
    } else if (doing === 'threaten' || doing === 'strike') {
      const growl = 0.5 + 0.5 * Math.sin(time * 2.3);
      goal.aside = 0.12 * wander(0.7, 3);
      goal.ears = 1;
      goal.jaw = 0.26 + 0.16 * growl + 0.02 * Math.sin(time * 38);
      if (kind === 'bear' && doing === 'threaten' && size > 0.8) {
        // Rears up, higher than any person.
        goal.pitch = -1.02 + 0.06 * Math.sin(time * 1.7);
        goal.drop = -0.16;
        goal.neck = 0.42;
        goal.head = 0.12;
        goal.jaw = 0.5 * growl + 0.12;
      } else if (kind === 'boar') {
        goal.neck = 0.35 + 0.12 * Math.sin(time * 5.1);
        goal.head = 0.1;
        goal.jaw = 0.12 * growl;
      } else {
        const lunge = Math.max(0, Math.sin(time * 1.9)) ** 6;
        goal.drop = (feline ? 0.2 : 0.12) * rest;
        goal.pitch = 0.1 - 0.16 * lunge;
        goal.neck = (feline ? 0.45 : 0.55) - 0.35 * lunge;
        goal.head = -0.3 + 0.1 * lunge;
        goal.tail = feline ? -0.3 : -0.55;
        goal.lash = feline ? 0.6 * Math.sin(time * 4.2) : 0.05 * Math.sin(time * 9);
        goal.jaw += 0.25 * lunge;
      }
      if (doing === 'strike') {
        goal.jaw = 0.55 * Math.max(0, Math.sin(time * 11));
        goal.head += 0.2 * Math.sin(time * 11);
        goal.aside = 0.3 * Math.sin(time * 8.5);
      }
    } else if (doing === 'dead') {
      goal.roll = 1.45;
      goal.drop = rest - 0.17 * (kind === 'bear' ? 1.9 : kind === 'lion' ? 1.25 : 1);
      goal.jaw = 0.16;
      goal.aside = goal.lash = 0;
      goal.neck = 0.25;
    } else {
      goal.neck = -0.1 * Math.max(0, wander(0.2, 4));
      goal.ears = 0.4 * wander(0.8, 7);
      if (kind === 'dog') {
        goal.lash = 0.5 * Math.sin(time * 9) * smoothstep(0.35, 0.6, noise(time * 0.2, 9));
        goal.tail = -0.5;
        goal.jaw = 0.13 + 0.05 * Math.sin(time * 8); // panting
      }
    }
    for (const key of Object.keys(goal) as (keyof typeof goal)[]) this.pose[key] += (goal[key] - this.pose[key]) * ease;
    const { pose, bones } = this;

    const runs = doing === 'run';
    const moves = runs || doing === 'walk';
    const long = rest * (runs ? 3.1 : 1.35);
    const phase = walked / size / long;
    const flex = runs ? 0.2 * Math.sin(phase * 2 * Math.PI) : 0;
    if (runs) bounce = 0.05 * rest * Math.sin(phase * 2 * Math.PI + 1);
    else if (moves) bounce = -0.012 * Math.cos(phase * 4 * Math.PI);
    const breath = 0.006 * Math.sin(time * (runs || doing === 'threaten' ? 7 : 2.2));

    const pelvis = bones[PELVIS];
    pelvis.position.y = rest - pose.drop + bounce;
    pelvis.rotation.set(pose.pitch + (runs ? 0.07 * Math.sin(phase * 2 * Math.PI + 0.6) : 0), 0, pose.roll);
    bones.spine.rotation.set(-flex + breath, 0.05 * Math.sin(phase * 2 * Math.PI) * Number(moves), 0);
    bones.chest.rotation.set(flex * 0.9 - breath, 0.25 * pose.aside, 0);
    bones.neck.rotation.set(pose.neck - flex * 0.4, 0.5 * pose.aside, 0);
    bones.head.rotation.set(pose.head - pose.pitch * 0.35, 0.4 * pose.aside, 0.05 * wander(0.3, 8));
    bones.jaw.rotation.x = pose.jaw;
    bones.tail1.rotation.set(pose.tail, pose.lash, 0);
    bones.tail2.rotation.set(pose.tail * 0.4, pose.lash * 1.4, 0);
    for (const [side, out] of [['L', 1], ['R', -1]] as const) bones[`ear${side}`].rotation.set(-0.5 * pose.ears, 0, -0.35 * out * pose.ears + 0.12 * Math.max(0, wander(1.1, out + 3)));

    this.limbs.forEach((limb, index) => {
      if (doing === 'dead' || (limb.front && pose.pitch < -0.35)) {
        // In the air, or limp on the ground.
        const paddle = doing === 'dead' ? 0 : 0.35 * Math.sin(time * 5 + index * 1.7);
        const [upper, lower] = limb.front ? [(doing === 'dead' ? -0.5 : 0.4) - paddle, -0.55 + paddle * 0.6] : [-0.25, 0.3];
        this.ease(limb.upper, upper * (doing === 'dead' ? 0.6 : 1), ease);
        this.ease(limb.lower, lower, ease);
        this.ease(limb.ankle, 0.25, ease);
        return;
      }
      let [ahead, lift, tip] = [0, 0, 0];
      if (moves) {
        const offset = runs ? [0, 0.52, 0.12, 0.62][index] : [0, 0.25, 0.5, 0.75][index];
        const share = runs ? 0.34 : 0.64;
        let t = phase + offset;
        t -= Math.floor(t);
        const reach = long * share * 0.5;
        if (t < share) ahead = lerp(reach, -reach, t / share);
        else {
          const s = (t - share) / (1 - share);
          ahead = lerp(-reach, reach, s * s * (3 - 2 * s));
          lift = Math.sin(Math.PI * s) * rest * (runs ? 0.34 : 0.14);
          tip = Math.sin(Math.PI * Math.min(1, s * 1.25)) * (runs ? 1 : 0.7);
        }
      } else if (doing === 'threaten' && kind === 'boar' && index === 1) {
        // Scrapes the ground.
        ahead = 0.09 * Math.sin(time * 6.5);
        lift = 0.05 * Math.max(0, Math.cos(time * 6.5));
      }
      this.plant(limb, ahead, lift, tip, pose, bounce);
    });
  }

  private ease(bone: THREE.Object3D, angle: number, ease: number) {
    bone.rotation.x += (angle - bone.rotation.x) * ease;
  }

  private plant(limb: Limb, ahead: number, lift: number, tip: number, pose: { pitch: number; drop: number }, bounce: number) {
    const { hip, shank, lengths: [a, b], rests, knee, front } = limb;
    // The shoulders sink or rise when the body tilts about the hips.
    const turnedZ = front ? this.limbs[1].hip.z - this.limbs[0].hip.z : 0;
    const hipY = hip.y - pose.drop + bounce - Math.sin(pose.pitch) * turnedZ;
    const [sin, cos] = [Math.sin(tip), Math.cos(tip)];
    const ankleY = limb.heel.y - shank.y + shank.y * cos - shank.z * sin + lift;
    const ankleZ = limb.heel.z - shank.z + shank.y * sin + shank.z * cos + ahead - (tip ? 0.3 * lift : 0);
    const [down, forward] = [hipY - ankleY, ankleZ - hip.z];
    const length = clamp(Math.hypot(down, forward), Math.abs(a - b) + 0.01, (a + b) * 0.999);
    const direction = Math.atan2(forward, down);
    const atHip = Math.acos(clamp((a * a + length * length - b * b) / (2 * a * length), -1, 1));
    const atAnkle = Math.acos(clamp((b * b + length * length - a * a) / (2 * b * length), -1, 1));
    const upper = -(direction + knee * atHip - rests[0]);
    const lower = -(direction - knee * atAnkle - rests[1]) - upper;
    limb.upper.rotation.x = upper - pose.pitch;
    limb.lower.rotation.x = lower;
    limb.ankle.rotation.x = tip - upper - lower;
    limb.paw.rotation.x = -0.6 * tip * (front ? -1 : 0.4);
  }

  private slither({ doing, walked }: { doing: BeastDoing; walked: number }, time: number) {
    const coiled = doing === 'coil' || doing === 'strike';
    const strike = doing === 'strike' ? 1 : 0;
    this.joints.forEach((joint, index) => {
      const share = index / this.joints.length;
      if (coiled) {
        // Rings on the ground, the neck raised in an S.
        joint.rotation.set(0, index < 5 ? (strike ? 0.05 : [0.5, -0.7, -0.6, 0.6, 0.7][index]) : 0.62 + 0.1 * share, 0);
        if (index < 4) joint.rotation.x = strike ? 0.05 : [0.45, 0.1, -0.25, -0.3][index];
      } else joint.rotation.set(0, 0.42 * Math.cos(walked * 9 - index * 0.75) * (0.4 + 0.6 * Math.min(1, share * 3)), 0);
    });
    this.joints[0].position.y = coiled ? 0.13 + 0.01 * Math.sin(time * 2) : 0.018;
    this.joints[0].position.z = strike ? 0.25 : 0;
  }
}

/** Where animals wander when nobody is near them, by the place they are at. */
const FAR_AWAY: Record<string, Point> = { forest: { x: 47, z: -36 }, river: { x: -52, z: 14 }, mountains: { x: 14, z: -66 }, fields: { x: 54, z: 34 }, village_center: { x: 40, z: 44 } };
const GOATS = 5;

export interface Surroundings {
  village: VillageState | undefined;
  site: number;
  herds: boolean;
  /** Where the people who own dogs are */
  owners: Map<string, { position: THREE.Vector3; visible: boolean; heading: number }>;
}

/** Keeps every animal that can be seen. */
export class Animals extends THREE.Group {
  private readonly models = new Map<Kind, THREE.Object3D | Promise<void>>();
  private readonly creatures = new Map<string, Creature>();
  private readonly strays = new Map<string, { x: number; z: number; heading: number; walked: number; goal: Point; rests: number }>();

  constructor(private readonly loader: GLTFLoader) {
    super();
  }

  /** Whether somebody can already be drawn. It is fetched when it is wanted for the first time. */
  private model(kind: Kind) {
    const known = this.models.get(kind);
    if (known instanceof THREE.Object3D) return known;
    if (!known) {
      this.models.set(kind, this.loader.loadAsync(`${import.meta.env.BASE_URL}world/animals/${kind === 'dog' ? 'wolf' : kind}.glb`).then(({ scene }) => {
        const meshes: THREE.SkinnedMesh[] = [];
        scene.traverse((object) => (object as THREE.SkinnedMesh).isMesh && meshes.push(object as THREE.SkinnedMesh));
        for (const mesh of meshes) {
          const material = mesh.material as THREE.MeshStandardMaterial;
          mesh.castShadow = mesh.receiveShadow = true;
          mesh.frustumCulled = false;
          material.envMapIntensity = 0.35; // else fur turns as blue as the sky
          if (material.name === 'coat' && TINTS[kind]) material.color.set(TINTS[kind]!);
          const fur = COATS[kind];
          if (material.name === 'coat' && fur) growFur(mesh, fur);
        }
        this.models.set(kind, scene);
      }).catch((error) => console.error(`The ${kind} could not be loaded:`, error)));
    }
    return null;
  }

  private show(id: string, kind: Kind, now: Parameters<Creature['act']>[0], time: number, delta: number, eye: THREE.Vector3) {
    let creature = this.creatures.get(id);
    if (!creature) {
      const model = this.model(kind);
      if (!model) return;
      creature = new Creature(kind, clone(model));
      this.creatures.set(id, creature);
      this.add(creature);
    }
    creature.act(now, time, delta, Math.hypot(eye.x - now.x, eye.y - 1, eye.z - now.z));
    creature.userData.seen = time;
  }

  update(met: BeastMoment[], around: Surroundings, hour: number, time: number, delta: number, eye: THREE.Vector3) {
    for (const beast of met) this.show(beast.id, beast.species, beast, time, delta, eye);
    this.passBy(met, around, hour, time, delta, eye);
    if (around.herds) this.graze(around.site, hour, time, delta, eye);
    this.keepCompany(around, time, delta, eye);
    for (const [id, creature] of this.creatures) {
      if (creature.userData.seen === time) continue;
      this.remove(creature);
      creature.traverse((object) => (object as THREE.SkinnedMesh).isSkinnedMesh && (object as THREE.SkinnedMesh).skeleton.dispose());
      this.creatures.delete(id);
      this.strays.delete(id);
    }
  }

  /** The ears of the first animal of an encounter, for those who stare at it. */
  headOf(id: string) {
    const creature = this.creatures.get(id);
    return creature ? creature.getObjectByName(creature.kind === 'snake' ? 'joint0' : 'head')!.getWorldPosition(new THREE.Vector3()) : null;
  }

  /** Far from the homes, the animals live their own lives. */
  private passBy(met: BeastMoment[], { village, site }: Surroundings, hour: number, time: number, delta: number, eye: THREE.Vector3) {
    for (const { id, species, count, cubs, place } of village?.animals ?? []) {
      if (species === 'snake' || met.some((beast) => beast.species === species)) continue;
      // Wolves and lions are about in the twilight, the others during the day.
      const shy = species === 'wolf' || species === 'lion';
      if (shy ? hour > 8.4 && hour < 18.6 : hour > 20.5) continue;
      const middle = FAR_AWAY[place] ?? FAR_AWAY.forest;
      const group = Math.min(4, count + (species === 'bear' ? cubs : 0));
      for (let index = 0; index < group; index++) {
        const key = `far ${site} ${id} ${index}`;
        const home = inWorld(site, { x: middle.x + 3 * Math.sin(index * 2.4 + id), z: middle.z + 3 * Math.cos(index * 2.4 + id) });
        const now = this.roam(key, home, species === 'boar' || species === 'bear' ? 5 : 12, species === 'wolf' ? 1.2 : 0.8, delta);
        this.show(key, species, { ...now, doing: now.rests > 0 ? (shy ? 'stand' : 'graze') : 'walk', size: species === 'bear' && index >= count ? 0.45 : 1 - 0.05 * index }, time, delta, eye);
      }
    }
  }

  /** Walks to a spot nearby, stays for a while, and walks on. */
  private roam(key: string, home: Point, reach: number, speed: number, delta: number) {
    let stray = this.strays.get(key);
    const somewhere = () => {
      const [turn, away] = [Math.random() * 2 * Math.PI, reach * Math.sqrt(Math.random())];
      return { x: home.x + Math.sin(turn) * away, z: home.z + Math.cos(turn) * away };
    };
    if (!stray) this.strays.set(key, (stray = { ...somewhere(), heading: Math.random() * 6, walked: 0, goal: somewhere(), rests: Math.random() * 6 }));
    if (stray.rests > 0) stray.rests -= delta;
    else {
      const left = distance(stray, stray.goal);
      if (left < 0.15) Object.assign(stray, { goal: somewhere(), rests: 5 + Math.random() * 14 });
      else {
        const step = Math.min(left, speed * delta);
        stray.heading = headingTo(stray, stray.goal);
        stray.x += Math.sin(stray.heading) * step;
        stray.z += Math.cos(stray.heading) * step;
        stray.walked += step;
      }
    }
    return stray;
  }

  private graze(site: number, hour: number, time: number, delta: number, eye: THREE.Vector3) {
    for (let index = 0; index < GOATS; index++) {
      const key = `goat ${site} ${index}`;
      const now = this.roam(key, inWorld(site, { x: PEN.x - 2.9 + index * 1.45, z: PEN.z }), 1.6, 0.5, hour > 21 ? 0 : delta);
      this.show(key, 'goat', { ...now, doing: now.rests > 0 ? (hour > 21 ? 'stand' : 'graze') : 'walk', size: index === 3 ? 0.62 : 0.95 + 0.05 * (index % 3) }, time, delta, eye);
    }
  }

  /** A tame wolf stays with its person, and waits at the door while they sleep. */
  private keepCompany({ village, site, owners }: Surroundings, time: number, delta: number, eye: THREE.Vector3) {
    village?.dogs.forEach((dog, index) => {
      const key = `dog ${site} ${index}`;
      const owner = owners.get(dog.owner);
      if (!owner) return;
      const side = owner.heading + 2.2;
      const beside = { x: owner.position.x + Math.sin(side) * 1.1, z: owner.position.z + Math.cos(side) * 1.1 };
      let stray = this.strays.get(key);
      if (!stray || distance(stray, beside) > 40) this.strays.set(key, (stray = { ...beside, heading: owner.heading, walked: 0, goal: beside, rests: 0 }));
      const left = distance(stray, beside);
      const moving = left > (stray.rests > 0 ? 1.4 : 0.25);
      stray.rests = moving ? 0 : 1;
      const speed = moving ? Math.min(6, 0.8 + 1.3 * left) : 0;
      if (moving) {
        const step = Math.min(left, speed * delta);
        stray.heading = headingTo(stray, beside);
        stray.x += Math.sin(stray.heading) * step;
        stray.z += Math.cos(stray.heading) * step;
        stray.walked += step;
      } else if (owner.visible) stray.heading = headingTo(stray, owner.position);
      this.show(key, 'dog', { ...stray, doing: moving ? (speed > 3 ? 'run' : 'walk') : 'stand', size: 0.72 }, time, delta, eye);
    });
  }
}
