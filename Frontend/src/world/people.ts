import * as THREE from 'three';
import type { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import type { Agent } from '@/services/api';
import { heightAt, SEAT_HEIGHT } from './layout';
import { lerp, seededRandom, smoothstep } from './noise';
import { Body, perform } from './poses';
import type { Moment } from './schedule';

/** The founders have their own bodies; everyone else gets one that fits. */
const FOUNDERS = new Set(['Lara', 'Aedan', 'Kara', 'Nyla', 'Theron']);
const CHILDHOOD_ENDS = 15;

const modelFor = (agent: Agent) => {
  if (FOUNDERS.has(agent.name)) return agent.name.toLowerCase();
  if (agent.age < CHILDHOOD_ENDS) return agent.gender === 'female' ? 'girl' : 'boy';
  return agent.gender === 'female' ? 'woman' : 'man';
};

const sizeFor = (agent: Agent) => (agent.age < CHILDHOOD_ENDS && !FOUNDERS.has(agent.name) ? lerp(0.62, 1.12, smoothstep(1, 15, agent.age)) : 1);

/** Would this person look different now, having grown up a little? */
export const outgrown = (before: Agent, now: Agent) => modelFor(before) !== modelFor(now) || sizeFor(before) !== sizeFor(now);

const seedOf = (name: string) => seededRandom([...name].reduce((sum, letter) => sum * 31 + letter.charCodeAt(0), 7) | 0);
const DYES = ['#ffffff', '#c98f6b', '#8fa3b8', '#a9b07c', '#b87f7f', '#d6bd84', '#8d9a94', '#a58bb0'];

const wood = new THREE.MeshStandardMaterial({ color: '#6d4f33', roughness: 0.9 });
const iron = new THREE.MeshStandardMaterial({ color: '#6c6e72', roughness: 0.45, metalness: 0.8 });
const wicker = new THREE.MeshStandardMaterial({ color: '#a5814e', roughness: 1 });
const paper = new THREE.MeshStandardMaterial({ color: '#a8946a', roughness: 1, side: THREE.DoubleSide });

const part = (geometry: THREE.BufferGeometry, material: THREE.Material) => {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = true;
  return mesh;
};
/** A handle held in the fist, pointing forward when the arm hangs. */
const handle = (back: number, front: number, radius = 0.016) =>
  part(new THREE.CylinderGeometry(radius, radius, front + back, 8).rotateX(Math.PI / 2).translate(0, 0, (front - back) / 2), wood);
const pail = () => [
  part(new THREE.CylinderGeometry(0.15, 0.12, 0.26, 14, 1, true).translate(0, -0.34, 0), wood),
  part(new THREE.CircleGeometry(0.13, 14).rotateX(-Math.PI / 2).translate(0, -0.26, 0), new THREE.MeshStandardMaterial({ color: '#33444a', roughness: 0.1 })),
  part(new THREE.TorusGeometry(0.15, 0.008, 6, 16, Math.PI).translate(0, -0.21, 0), iron),
];
const basket = () => [
  part(new THREE.CylinderGeometry(0.17, 0.12, 0.18, 14, 1, true).translate(0, -0.3, 0), wicker),
  part(new THREE.SphereGeometry(0.15, 12, 6, 0, 7, 0, 1.2).scale(1, 0.5, 1).translate(0, -0.29, 0), new THREE.MeshStandardMaterial({ color: '#5a2433', roughness: 0.8 })),
  part(new THREE.TorusGeometry(0.17, 0.01, 6, 16, Math.PI).translate(0, -0.21, 0), wicker),
];

/** What each kind of work is done with, and in which hand it is held. */
const TOOLS: Record<string, { hand: 'L' | 'R'; grip?: string; make: () => THREE.Object3D[] }> = {
  wood: { hand: 'R', grip: 'LR', make: () => [handle(0.2, 0.55), part(new THREE.BoxGeometry(0.035, 0.2, 0.1).translate(0, -0.06, 0.52), iron)] },
  farm: { hand: 'R', grip: 'LR', make: () => [handle(0.45, 0.75), part(new THREE.BoxGeometry(0.17, 0.2, 0.015).translate(0, -0.1, 0.74), iron)] },
  build: { hand: 'R', make: () => [handle(0.06, 0.26, 0.014), part(new THREE.BoxGeometry(0.05, 0.13, 0.05).translate(0, 0, 0.25), iron)] },
  craft: { hand: 'R', make: () => [handle(0.06, 0.24, 0.013), part(new THREE.BoxGeometry(0.045, 0.11, 0.045).translate(0, 0, 0.23), iron)] },
  water: { hand: 'R', make: pail },
  forage: { hand: 'L', make: basket },
  herbs: { hand: 'L', make: basket },
  fish: { hand: 'R', grip: 'LR', make: () => [part(new THREE.CylinderGeometry(0.005, 0.016, 2.7, 8).rotateX(Math.PI / 2).translate(0, 0, 1.1), wood)] },
  guard: { hand: 'R', make: () => [handle(1.05, 0.95, 0.017), part(new THREE.ConeGeometry(0.035, 0.2, 6).rotateX(Math.PI / 2).translate(0, 0, 1.04), iron)] },
  campfire: { hand: 'L', make: () => [part(new THREE.SphereGeometry(0.075, 14, 8, 0, 7, 1.57, 1.57).rotateX(Math.PI * 0.6).translate(0, -0.1, 0.07), wood)] },
  study: { hand: 'L', make: () => [part(new THREE.PlaneGeometry(0.2, 0.26).rotateX(-0.35).translate(-0.09, -0.1, 0.09), paper)] },
};

const weave = () => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = 64;
  const pen = canvas.getContext('2d')!;
  for (let y = 0; y < 64; y++)
    for (let x = 0; x < 64; x++) {
      const over = (Math.floor(x / 4) + Math.floor(y / 4)) % 2;
      const thread = Math.abs(((over ? y : x) % 4) - 1.5) / 1.5;
      const light = 190 - thread * 70 + Math.random() * 40;
      pen.fillStyle = `rgb(${light},${light},${light})`;
      pen.fillRect(x, y, 1, 1);
    }
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.repeat.set(42, 42);
  return texture;
};

/** Loads each body once and hands out copies. */
export class Wardrobe {
  private readonly models = new Map<string, Promise<THREE.Object3D>>();
  private readonly cloth = weave();

  constructor(private readonly loader: GLTFLoader) {}

  async dress(agent: Agent) {
    const name = modelFor(agent);
    if (!this.models.has(name)) this.models.set(name, this.load(name));
    const body = clone(await this.models.get(name)!);
    if (!FOUNDERS.has(agent.name)) this.tellApart(body, agent.name);
    return body;
  }

  /** People who share a body wear their own colours. */
  private tellApart(body: THREE.Object3D, name: string) {
    const pick = seedOf(name);
    body.traverse((object) => {
      const mesh = object as THREE.SkinnedMesh;
      if (!mesh.isMesh) return;
      const material = mesh.material as THREE.MeshStandardMaterial;
      if (material.name !== 'clothes' && material.name !== 'hair') return;
      mesh.material = material.clone();
      const color = (mesh.material as THREE.MeshStandardMaterial).color;
      if (material.name === 'clothes') color.multiply(new THREE.Color(DYES[Math.floor(pick() * DYES.length)]));
      else color.multiplyScalar(lerp(0.5, 1.5, pick()));
    });
  }

  private async load(name: string) {
    const { scene } = await this.loader.loadAsync(`${import.meta.env.BASE_URL}world/people/${name}.glb`);
    scene.traverse((object) => {
      const mesh = object as THREE.SkinnedMesh;
      if (!mesh.isMesh) return;
      const material = mesh.material as THREE.MeshStandardMaterial;
      mesh.castShadow = !['brows', 'lashes', 'eyes', 'teeth'].includes(material.name);
      mesh.receiveShadow = true;
      mesh.frustumCulled = false;
      material.envMapIntensity = material.name === 'eyes' ? 1 : 0.55;
      if (material.name === 'clothes') {
        material.bumpMap = this.cloth;
        material.bumpScale = 1.2;
      }
    });
    return scene;
  }
}

/** One villager: a body that follows the schedule. */
export class Villager extends THREE.Group {
  readonly body: Body;
  private readonly seed: number;
  private readonly tools = new Map<string, THREE.Group>();
  private readonly size: number;
  private lookAside = 0;
  private settled = false;

  constructor(readonly agent: Agent, readonly model: THREE.Object3D) {
    super();
    this.seed = seedOf(agent.name)();
    this.body = new Body(model);
    this.size = sizeFor(agent);
    this.scale.setScalar(this.size);
    this.add(model);
    // An unseen, generous shape makes people easy to click.
    const handleShape = new THREE.Mesh(new THREE.CapsuleGeometry(0.42, 1.2, 3, 8).translate(0, 0.95, 0), new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }));
    handleShape.name = agent.name;
    this.add(handleShape);
    this.hitbox = handleShape;
  }
  readonly hitbox: THREE.Mesh;

  update(moment: Moment, time: number, delta: number, speaking: boolean, attention: THREE.Vector3 | null) {
    this.visible = moment.doing !== 'sleep';
    if (!this.visible) {
      this.settled = false;
      return;
    }
    const y = heightAt(moment.x, moment.z);
    const jump = !this.settled || Math.hypot(moment.x - this.position.x, moment.z - this.position.z) > 3;
    this.position.set(moment.x, y, moment.z);
    let turn = moment.heading - this.rotation.y;
    turn = Math.atan2(Math.sin(turn), Math.cos(turn));
    this.rotation.y += turn * (jump ? 1 : 1 - Math.exp(-delta * 7));

    let aside = 0;
    if (attention) {
      aside = Math.atan2(attention.x - moment.x, attention.z - moment.z) - this.rotation.y;
      aside = Math.atan2(Math.sin(aside), Math.cos(aside));
      aside = Math.max(-1.1, Math.min(1.1, aside));
    }
    this.lookAside += (aside - this.lookAside) * (1 - Math.exp(-delta * 4));

    const tool = moment.doing === 'campfire' ? 'campfire' : moment.tool;
    const inHand = tool && TOOLS[tool] && !(tool === 'study' && moment.doing === 'walk') ? tool : null;
    this.take(inHand);
    perform(this.body, {
      doing: moment.doing, time, walked: moment.walked / this.size, seed: this.seed, speaking, lookAside: this.lookAside,
      seat: SEAT_HEIGHT / this.size, carrying: inHand,
    });
    this.body.apply(jump ? 1 : 1 - Math.exp(-delta * (moment.doing === 'walk' ? 16 : 11)), inHand ? TOOLS[inHand].grip ?? TOOLS[inHand].hand : '');
    this.settled = true;
  }

  /** The point just above the head, for the name and speech bubble. */
  top(out: THREE.Vector3) {
    this.body.bones.head.getWorldPosition(out);
    out.y += 0.36 * this.size;
    return out;
  }

  private take(tool: string | null) {
    if (tool && !this.tools.has(tool)) {
      const { hand, make } = TOOLS[tool];
      const held = new THREE.Group();
      held.add(...make());
      held.position.set(0, -0.09, 0.02);
      this.body.bones['wrist' + hand].add(held);
      this.tools.set(tool, held);
    }
    this.tools.forEach((held, name) => (held.visible = name === tool));
  }
}
