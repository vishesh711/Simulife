/**
 * What makes one person different from the next: the shape of the face and body, the shade and
 * the marks of the skin, the hair, and what they wear today.
 */

import * as THREE from 'three';
import type { Agent, Look, Wound } from '@/services/api';
import { Fur, growFur, thinOut } from './fur';
import { lerp } from './noise';
import { EXPRESSIONS, Expression } from './poses';

const SHAPES = ['nose_wide', 'nose_long', 'nose_hump', 'jaw', 'chin', 'cheeks', 'lips', 'mouth', 'eyes', 'slant', 'ridge', 'long', 'ears'];
/** Parts that move with the face */
const LIVELY = new Set(['skin', 'brows', 'lashes', 'beard']);
/** Parts whose light has to follow their new shape */
const ROUND = new Set(['skin', 'clothes']);

const FURS: Record<string, Fur> = {
  mantle: { length: 0.05, density: 520, droop: 0.75, tangle: 0.8 },
  trim: { length: 0.03, density: 620, droop: 0.5, tangle: 0.6 },
  boot_fur: { length: 0.03, density: 620, droop: 0.4, tangle: 0.6 },
};
/** Hides of the animals people hunt */
const HIDES = ['#8b6a48', '#6d5038', '#9a7b57', '#5d4635', '#7b5a3c'];
const PELTS = ['#6e655a', '#4b3524', '#8d5a34', '#9b8a72', '#3b332c'];
const DYES = ['#b3a88e', '#a8653f', '#5b6f87', '#7f8a52', '#8f4a45', '#a08350', '#66736d', '#7d6284'];

/** Where on the skin's picture a wound is, seen from its left upper corner. The rest is under clothes. */
const SPOTS: Record<string, [number, number]> = {
  face: [0.883, 0.567], 'left arm': [0.683, 0.173], 'left hand': [0.683, 0.2], 'right leg': [0.192, 0.763], 'right foot': [0.192, 0.79],
};
const KINDS: Record<string, number> = { 'claw wound': 0, bite: 1, gash: 2, 'snake bite': 3 };
const MOST_SCARS = 4;

export const onArm = ({ where }: Wound) => where === 'left arm' || where === 'left hand' || where === 'left shoulder';
export const onLeg = ({ where }: Wound) => where.startsWith('right ');
const onHead = ({ where }: Wound) => where === 'face' || where === 'neck';

/** Everything that decides the shape of someone. While this stays the same, nobody needs a new body. */
export const shapeOf = ({ look }: Agent) => {
  const rough = (value: number, steps: number) => Math.round(value * steps) / steps;
  return JSON.stringify([
    look.features, look.south, look.east, look.skin, look.hair, look.eyes,
    rough(look.build, 5), rough(look.strength, 4), rough(look.old, 12), rough(look.expecting, 6), rough(look.beard, 5), rough(look.bald, 5),
  ]);
};

const weightsFor = (look: Look): Record<string, number> => ({
  ...Object.fromEntries(SHAPES.map((name) => [name, (look.features[name] ?? 0) * 0.85])),
  eyes: Math.max(-0.35, look.features.eyes ?? 0) * 0.7, // smaller lids would not cover the eyeballs
  south: look.south,
  east: look.east,
  old: look.old * 0.9,
  heavy: Math.max(0, look.build),
  lean: Math.max(0, -look.build),
  strong: look.strength,
  expecting: Math.max(0, look.expecting - 0.15) / 0.85,
});

const seams = new WeakMap<THREE.BufferGeometry, Uint32Array>();
/** Points that lie on top of each other, where the picture has its seams, count as one. */
const joined = (geometry: THREE.BufferGeometry) => {
  let same = seams.get(geometry);
  if (!same) {
    const position = geometry.attributes.position;
    const first = new Map<string, number>();
    same = new Uint32Array(position.count);
    for (let i = 0; i < position.count; i++) {
      const key = `${Math.round(position.getX(i) * 2e4)},${Math.round(position.getY(i) * 2e4)},${Math.round(position.getZ(i) * 2e4)}`;
      if (!first.has(key)) first.set(key, i);
      same[i] = first.get(key)!;
    }
    seams.set(geometry, same);
  }
  return same;
};

const smoothNormals = (position: Float32Array, index: THREE.BufferAttribute, same: Uint32Array) => {
  const normal = new Float32Array(position.length);
  for (let i = 0; i < index.count; i += 3) {
    const [a, b, c] = [index.getX(i) * 3, index.getX(i + 1) * 3, index.getX(i + 2) * 3];
    const [ux, uy, uz] = [position[b] - position[a], position[b + 1] - position[a + 1], position[b + 2] - position[a + 2]];
    const [vx, vy, vz] = [position[c] - position[a], position[c + 1] - position[a + 1], position[c + 2] - position[a + 2]];
    const [nx, ny, nz] = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
    for (const corner of [a, b, c]) {
      const at = same[corner / 3] * 3;
      normal[at] += nx;
      normal[at + 1] += ny;
      normal[at + 2] += nz;
    }
  }
  for (let i = same.length - 1; i >= 0; i--) {
    const from = same[i] * 3;
    const length = Math.hypot(normal[from], normal[from + 1], normal[from + 2]) || 1;
    for (let axis = 0; axis < 3; axis++) normal[i * 3 + axis] = normal[from + axis] / (same[i] === i ? 1 : length);
    if (same[i] === i) for (let axis = 0; axis < 3; axis++) normal[from + axis] /= length;
  }
  return normal;
};

/** Works the shape of someone into their body for good, and keeps only what still moves. */
const shape = (mesh: THREE.SkinnedMesh, weights: Record<string, number>) => {
  const source = mesh.geometry;
  const names = mesh.morphTargetDictionary ?? {};
  const targets = source.morphAttributes.position ?? [];
  if (!targets.length) return;
  const made = new THREE.BufferGeometry();
  made.setIndex(source.index);
  for (const [name, attribute] of Object.entries(source.attributes)) made.setAttribute(name, attribute);
  const active = Object.entries(weights).filter(([name, weight]) => Math.abs(weight) > 0.01 && name in names);
  if (active.length) {
    const { position } = source.attributes;
    const points = new Float32Array(position.count * 3);
    for (let i = 0; i < position.count; i++) {
      points[i * 3] = position.getX(i);
      points[i * 3 + 1] = position.getY(i);
      points[i * 3 + 2] = position.getZ(i);
    }
    for (const [name, weight] of active) {
      const moved = targets[names[name]];
      for (let i = 0; i < position.count; i++) {
        points[i * 3] += moved.getX(i) * weight;
        points[i * 3 + 1] += moved.getY(i) * weight;
        points[i * 3 + 2] += moved.getZ(i) * weight;
      }
    }
    made.setAttribute('position', new THREE.BufferAttribute(points, 3));
    if (ROUND.has((mesh.material as THREE.Material).name)) made.setAttribute('normal', new THREE.BufferAttribute(smoothNormals(points, source.index!, joined(source)), 3));
  }
  const kept = LIVELY.has((mesh.material as THREE.Material).name) ? EXPRESSIONS.filter((name) => name in names) : [];
  if (kept.length) {
    made.morphAttributes.position = kept.map((name) => targets[names[name]]);
    made.morphTargetsRelative = true;
  }
  mesh.geometry = made;
  mesh.morphTargetDictionary = kept.length ? Object.fromEntries(kept.map((name, index) => [name, index])) : undefined;
  mesh.morphTargetInfluences = kept.length ? kept.map(() => 0) : undefined;
};

const middleOf = ({ attributes: { position } }: THREE.BufferGeometry) => {
  const middle = new THREE.Vector3();
  const point = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) middle.add(point.fromBufferAttribute(position, i));
  return middle.divideScalar(position.count);
};

const SKIN_HEAD = /* glsl */ `
uniform sampler2D uOldMap;
uniform float uOld, uFreckles, uGrime, uCold;
uniform vec4 uScars[${MOST_SCARS}]; // where on the picture, which kind, and how fresh
float skinHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float skinNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(skinHash(i), skinHash(i + vec2(1, 0)), f.x), mix(skinHash(i + vec2(0, 1)), skinHash(i + vec2(1, 1)), f.x), f.y);
}
float cut(vec2 p, float bend, float wide) {
  p.y += bend * p.x * p.x + 0.05 * (skinNoise(p.xx * 9.0) - 0.5);
  return (1.0 - smoothstep(wide * 0.4, wide, abs(p.y))) * (1.0 - smoothstep(0.75, 1.0, abs(p.x)));
}
`;
const SKIN = /* glsl */ `
#include <map_fragment>
{
  // The lines of an old face, without its colour.
  vec3 aged = texture2D(uOldMap, vMapUv).rgb / max(textureLod(uOldMap, vMapUv, 5.0).rgb, 0.02);
  diffuseColor.rgb *= mix(vec3(1.0), clamp(aged, 0.45, 1.5), uOld);
  vec2 toNose = (vMapUv - vec2(0.872, 0.517)) / vec2(0.06, 0.075);
  float face = exp(-dot(toNose, toNose));
  float spots = smoothstep(0.7, 0.8, skinNoise(vMapUv * 620.0)) * smoothstep(0.25, 0.6, skinNoise(vMapUv * 90.0) + 0.25);
  diffuseColor.rgb *= mix(vec3(1.0), vec3(0.72, 0.52, 0.42), spots * uFreckles * (0.2 + 0.8 * face));
  diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.12, 0.78, 0.74), uCold * face * 0.7);
  float dust = smoothstep(0.45, 0.8, skinNoise(vMapUv * 38.0) * 0.6 + skinNoise(vMapUv * 150.0) * 0.4);
  diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.13, 0.085, 0.05), dust * uGrime * (1.0 - 0.6 * face));
  for (int i = 0; i < ${MOST_SCARS}; i++) {
    if (uScars[i].w <= 0.0) continue;
    vec2 p = (vMapUv - uScars[i].xy) / 0.028;
    p = mat2(0.82, 0.57, -0.57, 0.82) * p;
    if (dot(p, p) > 3.0) continue;
    float kind = uScars[i].z, mark = 0.0;
    if (kind < 0.5) for (float k = -1.0; k < 1.5; k += 1.0) mark = max(mark, cut(p - vec2(0.12 * k, k * 0.42), 0.12, 0.085));
    else if (kind < 1.5) for (float k = 0.0; k < 9.0; k += 1.0) {
      vec2 tooth = 0.78 * vec2(cos(k * 0.7), 0.75 * sin(k * 0.7));
      mark = max(mark, 1.0 - smoothstep(0.08, 0.17, length(p - tooth)));
    }
    else if (kind < 2.5) mark = cut(p, 0.2, 0.13);
    else mark = max(1.0 - smoothstep(0.06, 0.14, length(p - vec2(0.2, 0.0))), 1.0 - smoothstep(0.06, 0.14, length(p + vec2(0.2, 0.0))));
    float fresh = uScars[i].w > 1.0 ? 1.0 : 0.0;
    float around = fresh * exp(-dot(p, p) * 1.4) * 0.35;
    vec3 healed = diffuseColor.rgb * vec3(1.3, 1.02, 1.0) + vec3(0.05, 0.02, 0.018);
    diffuseColor.rgb = mix(diffuseColor.rgb, diffuseColor.rgb * vec3(1.1, 0.6, 0.55), around);
    diffuseColor.rgb = mix(diffuseColor.rgb, mix(healed, vec3(0.16, 0.012, 0.01), fresh), mark * mix(0.75, 0.92, fresh));
  }
}
`;

export interface Pictures {
  old: (name: string) => Promise<THREE.Texture>;
  eyes: (name: string) => Promise<THREE.Texture>;
  weave: THREE.Texture;
  leather: THREE.Texture;
}

const linear = (color: THREE.Color, average: number[] | undefined) => (average ? color.setRGB(color.r / average[0], color.g / average[1], color.b / average[2]) : color);

const GETS_WET = ['clothes', 'boots', 'leggings', 'mantle', 'shoes'];

export interface Weather {
  woven: boolean;
  cold: number;
}

/** A body with its own shape and colours, and everything it could put on. */
export class Appearance {
  private readonly parts = new Map<string, THREE.SkinnedMesh>();
  private readonly furs: { mesh: THREE.SkinnedMesh; layers: THREE.SkinnedMesh[] }[] = [];
  private readonly moving: THREE.SkinnedMesh[] = [];
  private readonly skin: Record<string, THREE.IUniform> = {};
  private readonly own: { color: THREE.Color; pelt: THREE.Color; dye: THREE.Color };
  private look: Look;
  private wet = 0;

  private constructor(readonly body: THREE.Object3D, agent: Agent, private readonly pick: () => number, private readonly founder: boolean, private readonly pictures: Pictures) {
    this.look = agent.look;
    body.traverse((object) => {
      const mesh = object as THREE.SkinnedMesh;
      if (mesh.isMesh) this.parts.set((mesh.material as THREE.Material).name, mesh);
    });
    const choose = (colors: string[]) => new THREE.Color(colors[Math.floor(pick() * colors.length)]);
    this.own = { color: choose(HIDES).multiplyScalar(0.8 + 0.4 * pick()), pelt: choose(PELTS), dye: choose(DYES) };
  }

  static async of(body: THREE.Object3D, agent: Agent, pick: () => number, founder: boolean, pictures: Pictures) {
    const { look } = agent;
    const people = look.south > 0.5 ? 'african' : look.east > 0.5 ? 'asian' : 'caucasian';
    const [old, eyes] = await Promise.all([
      pictures.old(`old_${people}_${agent.gender === 'female' ? 'female' : 'male'}`), pictures.eyes(`eyes_${look.eyes}`),
    ]);
    const made = new Appearance(body, agent, pick, founder, pictures);
    made.build(agent, old, eyes);
    return made;
  }

  private build(agent: Agent, old: THREE.Texture, eyes: THREE.Texture) {
    const { look } = agent;
    const weights = weightsFor(look);
    if (this.founder) weights.old = 0; // their faces already are as old as they were at the start
    const eyeballs = this.parts.get('eyes');
    const before = eyeballs && middleOf(eyeballs.geometry);
    for (const [name, mesh] of this.parts) {
      shape(mesh, weights);
      const material = (mesh.material = (mesh.material as THREE.MeshStandardMaterial).clone());
      if (mesh.morphTargetInfluences) this.moving.push(mesh);
      if (name === 'eyes') material.map = eyes;
      if (name === 'skin') this.colorSkin(material, old);
    }
    if (eyeballs && look.east > 0) eyeballs.geometry = eyeballs.geometry.clone().translate(0, 0, -0.0035 * look.east); // under flatter lids
    if (before) this.fitBands(middleOf(eyeballs.geometry).sub(before));
    this.colorHair(agent);
    for (const [name, fur] of Object.entries(FURS)) {
      const mesh = this.parts.get(name);
      if (!mesh) continue;
      (mesh.material as THREE.MeshStandardMaterial).color.copy(this.own.pelt);
      this.furs.push({ mesh, layers: growFur(mesh, fur) });
    }
    const beard = this.parts.get('beard');
    if (beard && look.beard > 0.12) {
      (beard.material as THREE.MeshStandardMaterial).color.set(look.hair).multiplyScalar(1.1);
      this.furs.push({ mesh: beard, layers: growFur(beard, { length: 0.004 + 0.03 * look.beard ** 1.6, density: 1100, droop: 0.9, tangle: 0.7 }) });
    }
    this.tint('teeth', '#a89c86');
  }

  /** Bands are stiff, so they have to follow a forehead that sits higher or lower than most. */
  private fitBands(moved: THREE.Vector3) {
    for (const name of ['headband', 'head_bandage']) {
      const band = this.parts.get(name);
      if (band) band.geometry = band.geometry.clone().translate(moved.x, moved.y * 1.15, moved.z);
    }
  }

  private colorSkin(material: THREE.MeshStandardMaterial, old: THREE.Texture) {
    linear(material.color.set(this.look.skin), material.userData.average);
    Object.assign(this.skin, {
      uOldMap: { value: old }, uOld: { value: 0 }, uFreckles: { value: 0 }, uGrime: { value: 0 }, uCold: { value: 0 },
      uScars: { value: Array.from({ length: MOST_SCARS }, () => new THREE.Vector4()) },
    });
    material.customProgramCacheKey = () => 'skin';
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, this.skin);
      shader.fragmentShader = SKIN_HEAD + shader.fragmentShader.replace('#include <map_fragment>', SKIN);
    };
  }

  private colorHair(agent: Agent) {
    const { look } = this;
    const styles = ['hair', 'hair1', 'hair2'].filter((name) => this.parts.has(name));
    // Curly heads get the style that suits them; the others choose.
    const worn = styles[Math.floor(this.pick() * styles.length)];
    const bald = agent.gender === 'male' && look.bald > 0.45;
    for (const name of styles) {
      this.parts.get(name)!.visible = name === worn && !bald;
      const material = this.parts.get(name)!.material as THREE.MeshStandardMaterial;
      Object.assign(material, { roughness: 0.72, envMapIntensity: 0.4 }); // else grey hair takes the blue of the sky
      material.color.set(look.hair).multiplyScalar(this.founder ? 1.5 : 1.25);
    }
    this.tint('brows', look.hair, 0.55);
  }

  private tint(name: string, color: string | THREE.Color, scale = 1) {
    const material = this.parts.get(name)?.material as THREE.MeshStandardMaterial | undefined;
    if (material) linear(material.color.set(color), material.map ? material.userData.average : undefined).multiplyScalar(scale);
  }

  /** Puts on what fits the season, what people can make, and what has happened to this person. */
  wear(agent: Agent, { woven, cold }: Weather, wounds = agent.look.wounds, tended = true) {
    const { look } = agent;
    this.look = look;
    const wet = this.wet;
    this.soak(0);
    const seed = this.own.color.r;
    const some = (share: number, salt: number) => (seed * 97.3 * salt) % 1 < share;
    const grown = agent.age >= 13;
    const open = tended ? wounds.filter((wound) => !wound.healed && wound.depth > 1) : [];
    const bound = (on: (wound: Wound) => boolean) => open.some(on);
    const worn: Record<string, boolean> = {
      shoes: true, boots: cold >= 0.5, boot_fur: cold >= 0.5, leggings: cold >= 0.5,
      mantle: cold > 0.7 || (cold > 0.3 && some(0.5, 3)) || (look.trophies > 1 && grown),
      trim: cold > 0.3 || some(0.45, 5),
      headband: !bound(onHead) && agent.name !== 'Nyla' && some(0.3, 7), head_bandage: bound(onHead), arm_bandage: bound(onArm), leg_bandage: bound(onLeg),
      tusks: look.trophies > 0, beads: look.trophies === 0 && some(0.5, 11), cord: look.trophies > 0 || some(0.5, 11),
      belt: look.expecting < 0.4, pouch: look.expecting < 0.4 && grown && some(0.6, 13), beard: look.beard > 0.12,
    };
    for (const [name, on] of Object.entries(worn)) {
      const mesh = this.parts.get(name);
      if (mesh) mesh.visible = on;
    }
    for (const { mesh, layers } of this.furs) for (const layer of layers) layer.userData.worn = mesh.visible;

    const clothes = this.parts.get('clothes')?.material as THREE.MeshStandardMaterial | undefined;
    if (clothes) {
      linear(clothes.color.copy(woven ? this.own.dye : this.own.color), clothes.userData.average).multiplyScalar(woven ? 0.7 : 1);
      clothes.bumpMap = woven ? this.pictures.weave : this.pictures.leather;
      clothes.bumpScale = woven ? 1.2 : 2.5;
      clothes.roughness = woven ? 0.95 : 0.82;
    }
    const leather = new THREE.Color(this.own.color).multiplyScalar(0.62);
    for (const name of ['boots', 'leggings', 'belt', 'pouch', 'headband', 'shoes']) {
      const material = this.parts.get(name)?.material as THREE.MeshStandardMaterial | undefined;
      if (!material) continue;
      Object.assign(material, { map: null, bumpMap: this.pictures.leather, bumpScale: 2, needsUpdate: true });
      this.tint(name, leather, name === 'leggings' ? 0.8 : name === 'headband' ? 1.6 : name === 'shoes' ? 0.8 : 1);
    }
    for (const name of ['head_bandage', 'arm_bandage', 'leg_bandage']) this.tint(name, woven ? '#a59a80' : '#8d7558');

    const scars = wounds.filter((wound) => SPOTS[wound.where] && (wound.depth > 1 || !wound.healed)).slice(-MOST_SCARS);
    (this.skin.uScars.value as THREE.Vector4[]).forEach((slot, index) => {
      const wound = scars[index];
      if (!wound) return slot.set(0, 0, 0, 0);
      const [u, v] = SPOTS[wound.where];
      slot.set(u + 0.004 * index, v + 0.012 * index, KINDS[wound.kind] ?? 2, wound.healed ? 0.8 : 1.5);
    });
    this.skin.uOld.value = Math.min(1, look.old * 1.25);
    this.skin.uFreckles.value = look.freckles;
    this.skin.uGrime.value = lerp(0.12, 0.42, (seed * 31.7) % 1);
    this.skin.uCold.value = cold > 0.5 ? 1 : 0.15;
    for (const name of GETS_WET) {
      const mesh = this.parts.get(name);
      if (mesh) delete (mesh.material as THREE.Material).userData.dry;
    }
    this.soak(wet);
  }

  /** Wet clothes are darker and shine. */
  soak(wet: number) {
    if (wet === this.wet || (wet > 0 && Math.abs(wet - this.wet) < 0.03)) return;
    this.wet = wet;
    for (const name of GETS_WET) {
      const material = this.parts.get(name)?.material as THREE.MeshStandardMaterial | undefined;
      if (!material) continue;
      const dry = (material.userData.dry ??= { color: material.color.clone(), roughness: material.roughness }) as { color: THREE.Color; roughness: number };
      material.color.copy(dry.color).multiplyScalar(1 - 0.5 * wet);
      material.roughness = lerp(dry.roughness, 0.38, wet);
    }
    for (const name of ['hair', 'hair1', 'hair2']) {
      const material = this.parts.get(name)?.material as THREE.MeshStandardMaterial | undefined;
      if (material) material.roughness = lerp(0.72, 0.32, wet);
    }
  }

  /** Shows on the skin what the face does. */
  move(face: Record<Expression, number>) {
    for (const mesh of this.moving) {
      if (!mesh.visible) continue;
      const influences = mesh.morphTargetInfluences!;
      for (const [name, index] of Object.entries(mesh.morphTargetDictionary!)) influences[index] = face[name as Expression];
    }
  }

  setDistance(away: number) {
    for (const { layers } of this.furs) {
      thinOut(layers, away * 1.6);
      for (const layer of layers) layer.visible &&= layer.userData.worn;
    }
  }

  dispose() {
    this.body.traverse((object) => {
      const mesh = object as THREE.SkinnedMesh;
      if (!mesh.isMesh) return;
      mesh.geometry.dispose();
      (mesh.material as THREE.Material).dispose();
    });
  }
}
