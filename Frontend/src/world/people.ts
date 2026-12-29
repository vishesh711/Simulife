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
const HIDE = new THREE.Color('#73533a');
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
const hideCloth = new THREE.MeshStandardMaterial({ color: '#6f5136', roughness: 1 });
const fired = new THREE.MeshStandardMaterial({ color: '#8a5a40', roughness: 0.95, side: THREE.DoubleSide });
const flint = new THREE.MeshStandardMaterial({ color: '#5d5f60', roughness: 0.8 });
const copper = new THREE.MeshStandardMaterial({ color: '#b5653a', roughness: 0.4, metalness: 0.8 });
const bronze = new THREE.MeshStandardMaterial({ color: '#a8803c', roughness: 0.4, metalness: 0.8 });
/** What blades and hammers are made of, by the latest metal people know. */
const bladeOf = (knows: ReadonlySet<string>) =>
  knows.has('iron') ? iron : knows.has('bronze') ? bronze : knows.has('copper') ? copper : flint;

const skin = () => [part(new THREE.SphereGeometry(0.15, 14, 10).scale(0.8, 1.25, 0.8).translate(0, -0.3, 0), hideCloth), part(new THREE.CylinderGeometry(0.02, 0.06, 0.16, 8).translate(0, -0.1, 0), hideCloth)];
const jar = () => [
  part(new THREE.LatheGeometry([[0, 0], [0.09, 0], [0.16, 0.12], [0.15, 0.22], [0.08, 0.3], [0.1, 0.34]].map(([r, y]) => new THREE.Vector2(r, y)), 16).translate(0, -0.46, 0), fired),
  part(new THREE.TorusGeometry(0.09, 0.012, 6, 14, Math.PI).translate(0, -0.13, 0), hideCloth),
];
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

/** Turns a bow drawn as an arc around +x so its limbs run through the fist and it bends away from the archer. */
const BOW_IN_HAND = new THREE.Matrix4().makeBasis(new THREE.Vector3(0, -1, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(-1, 0, 0));
const mesh = new THREE.MeshStandardMaterial({ color: '#b9ac8e', roughness: 1, wireframe: true });
const spear = (blade: THREE.Material) => [handle(1.05, 0.95, 0.017), part(new THREE.ConeGeometry(0.035, 0.2, 6).rotateX(Math.PI / 2).translate(0, 0, 1.04), blade)];

/** The tool people use for this work, given what they know. */
const toolFor = (work: string | null, knows: ReadonlySet<string>) => {
  if (work === 'hunt') return knows.has('bow') ? 'bow' : 'spear';
  if (work === 'fish' && knows.has('nets')) return 'net';
  if (work === 'water' && !knows.has('pottery')) return 'skin';
  if (work === 'study' && !knows.has('writing')) return null;
  return work && TOOLS[work] ? work : null;
};

/** What each kind of work is done with, and in which hand it is held. */
const TOOLS: Record<string, { hand: 'L' | 'R'; grip?: string; make: (blade: THREE.Material) => THREE.Object3D[] }> = {
  wood: { hand: 'R', grip: 'LR', make: (blade) => [handle(0.2, 0.55), part(new THREE.BoxGeometry(0.035, 0.2, 0.1).translate(0, -0.06, 0.52), blade)] },
  farm: { hand: 'R', grip: 'LR', make: (blade) => [handle(0.45, 0.75), part(new THREE.BoxGeometry(0.17, 0.2, 0.015).translate(0, -0.1, 0.74), blade)] },
  build: { hand: 'R', make: (blade) => [handle(0.06, 0.26, 0.014), part(new THREE.BoxGeometry(0.05, 0.13, 0.05).translate(0, 0, 0.25), blade)] },
  craft: { hand: 'R', make: (blade) => [handle(0.06, 0.24, 0.013), part(new THREE.BoxGeometry(0.045, 0.11, 0.045).translate(0, 0, 0.23), blade)] },
  skin: { hand: 'R', make: skin },
  water: { hand: 'R', make: jar },
  well: { hand: 'R', make: pail },
  forage: { hand: 'L', make: basket },
  herbs: { hand: 'L', make: basket },
  net: {
    hand: 'R', grip: 'LR',
    make: () => [
      handle(0.5, 1.7, 0.017), part(new THREE.TorusGeometry(0.3, 0.012, 6, 24).rotateX(Math.PI / 2).translate(0, 0, 2), wood),
      part(new THREE.SphereGeometry(0.3, 14, 8, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2).scale(1, 1.3, 1).translate(0, 0, 2), mesh),
    ],
  },
  spear: { hand: 'R', make: spear },
  fish: { hand: 'R', grip: 'LR', make: spear },
  guard: { hand: 'R', make: spear },
  bow: {
    hand: 'L',
    make: () => [
      part(new THREE.TorusGeometry(0.78, 0.014, 8, 24, 1.9).rotateZ(-0.95).applyMatrix4(BOW_IN_HAND).translate(0, 0.78, 0), wood),
      part(new THREE.CylinderGeometry(0.003, 0.003, 1.27, 5).rotateX(Math.PI / 2).translate(0, 0.326, 0), paper),
    ],
  },
  campfire: { hand: 'L', make: () => [part(new THREE.SphereGeometry(0.075, 14, 8, 0, 7, 1.57, 1.57).rotateX(Math.PI * 0.6).translate(0, -0.1, 0.07), wood)] },
  study: { hand: 'L', make: () => [part(new THREE.BoxGeometry(0.17, 0.025, 0.22).rotateX(-0.35 + Math.PI / 2).translate(-0.09, -0.1, 0.09), fired)] },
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
    this.tellApart(body, agent.name, !FOUNDERS.has(agent.name));
    return body;
  }

  /** Everyone owns their clothes. People who share a body also get their own colours. */
  private tellApart(body: THREE.Object3D, name: string, shared: boolean) {
    const pick = seedOf(name);
    body.traverse((object) => {
      const mesh = object as THREE.SkinnedMesh;
      if (!mesh.isMesh) return;
      const material = mesh.material as THREE.MeshStandardMaterial;
      if (material.name !== 'clothes' && material.name !== 'hair') return;
      mesh.material = material.clone();
      const color = (mesh.material as THREE.MeshStandardMaterial).color;
      if (!shared) return;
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

  /** Before people can weave, they wear hides. */
  wear(woven: boolean) {
    this.model.traverse((object) => {
      const material = (object as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
      if (material?.name !== 'clothes') return;
      material.userData.cloth ??= { map: material.map, color: material.color.clone() };
      const { map, color } = material.userData.cloth;
      material.map = woven ? map : null;
      material.color.copy(woven ? color : HIDE).multiplyScalar(woven ? 1 : 0.65 + 0.7 * this.seed);
      material.needsUpdate = true;
    });
  }

  update(moment: Moment, time: number, delta: number, speaking: boolean, attention: THREE.Vector3 | null, knows: ReadonlySet<string>) {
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

    const work = moment.doing === 'campfire' ? 'campfire' : moment.tool;
    const inHand = work === 'study' && moment.doing === 'walk' ? null : toolFor(work, knows);
    this.take(inHand, bladeOf(knows));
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

  private take(name: string | null, blade: THREE.MeshStandardMaterial) {
    const tool = name && `${name} ${blade.uuid}`;
    if (name && tool && !this.tools.has(tool)) {
      const { hand, make } = TOOLS[name];
      const held = new THREE.Group();
      held.add(...make(blade));
      held.position.set(0, -0.09, 0.02);
      this.body.bones['wrist' + hand].add(held);
      this.tools.set(tool, held);
    }
    this.tools.forEach((held, key) => (held.visible = key === tool));
  }
}
