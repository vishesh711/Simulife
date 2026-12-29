import * as THREE from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';
import { bareGround, FIELD, HALFWAY, heightAt, inField, local, riverX, SITES, siteAt, WATER_LEVEL, waterLevel } from './layout';
import type { SeasonLook } from './season';
import { AGAINST_THE_SUN, sunlight } from './sunlight';

const NEAR = HALFWAY;
const FAR = 900;
const MASK_SIZE = 512;
const MASK_EXTENT = 130;

export const NOISE_GLSL = /* glsl */ `
float hash21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float valueNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash21(i), hash21(i + vec2(1, 0)), f.x), mix(hash21(i + vec2(0, 1)), hash21(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
  float sum = 0.0, size = 0.5;
  for (int i = 0; i < 5; i++) { sum += valueNoise(p) * size; p = p * 2.03 + 17.1; size *= 0.5; }
  return sum;
}`;

export interface Textures {
  grass: THREE.Texture;
  dirt: THREE.Texture;
  dirtNormal: THREE.Texture;
}

/** Land all the way to the mountains, and the river through it. */
export class Terrain extends THREE.Group {
  private readonly ground: Record<string, THREE.IUniform>;
  /** Whether the river shows the trees and mountains, or only the colour of the sky */
  mirrors = true;
  private readonly river: River;
  private readonly near: THREE.Mesh;
  private readonly far: THREE.Mesh;
  private readonly settled = new Set<number>();
  private wet = 0;
  private snow = 0;

  constructor(textures: Textures) {
    super();
    this.ground = {
      uGrassMap: { value: textures.grass },
      uDirtMap: { value: textures.dirt },
      uGrassTint: { value: new THREE.Color() },
      uSnow: { value: 0 },
      uWet: { value: 0 },
      uIce: { value: 0 },
      ...sunlight,
      uField: { value: 0 },
    };
    const untouched = new THREE.DataTexture(new Uint8Array(4), 1, 1);
    untouched.needsUpdate = true;
    this.near = new THREE.Mesh(landscape(NEAR, 184, 1), groundMaterial(this.ground, textures.dirtNormal, groundMask()));
    this.far = new THREE.Mesh(landscape(FAR, 260, 2.2), groundMaterial(this.ground, textures.dirtNormal, untouched));
    this.near.receiveShadow = true;
    this.river = new River();
    this.add(this.far, this.river);
    this.settle(0);
  }

  /** Shows the land around a village in detail, with the paths its people have worn. */
  settle(site: number) {
    if (this.settled.has(site)) return;
    this.settled.add(site);
    const ground = this.near.clone();
    moveTo(ground, site);
    this.add(ground);
    const position = this.far.geometry.attributes.position;
    for (let i = 0; i < position.count; i++) {
      const z = position.getZ(i);
      // The coarse land dips out of sight below the detailed one.
      if (siteAt(z) === site && Math.max(Math.abs(position.getX(i)), Math.abs(local(z))) < NEAR - 7) position.setY(i, position.getY(i) - 6);
    }
    position.needsUpdate = true;
  }

  setField(ploughed: boolean) {
    this.ground.uField.value = ploughed ? 1 : 0;
  }

  /** `river` is how far the water stands above or below its usual level. */
  setSeason(look: SeasonLook, wet: number, icy: boolean, river: number) {
    this.ground.uGrassTint.value.copy(look.grass);
    this.wet = wet;
    this.snow = look.snow;
    this.river.flowAt(waterLevel(river));
    this.ground.uIce.value = icy ? 1 : 0;
  }

  update(time: number, delta: number, light: { reflection: THREE.Color; sun: THREE.DirectionalLight }, camera: THREE.Camera) {
    const { uWet, uSnow } = this.ground;
    // It gets wet faster than it dries.
    uWet.value += (this.wet - uWet.value) * (1 - Math.exp(-delta * (this.wet > uWet.value ? 0.4 : 0.06)));
    uSnow.value += (this.snow - uSnow.value) * (1 - Math.exp(-delta * 0.5));
    this.river.update(time, light.reflection, light.sun.color, camera, this.mirrors);
  }

  dispose() {
    this.river.dispose();
  }
}

/** Puts something that is made for the first village where another one stands. */
export const moveTo = (object: THREE.Object3D, site: number) => {
  object.position.z = SITES[site].z;
  object.scale.z = SITES[site].side;
};

/** A square of land. `bend` above 1 packs detail towards the middle. */
const landscape = (extent: number, segments: number, bend: number) => {
  const geometry = new THREE.PlaneGeometry(2, 2, segments, segments).rotateX(-Math.PI / 2);
  const position = geometry.attributes.position;
  const spread = (t: number) => Math.sign(t) * Math.abs(t) ** bend * extent;
  for (let i = 0; i < position.count; i++) {
    const x = spread(position.getX(i));
    const z = spread(position.getZ(i));
    position.setXYZ(i, x, heightAt(x, z), z);
  }
  geometry.computeVertexNormals();
  geometry.computeBoundingSphere();
  return geometry;
};

/** Red: bare earth. Green: ploughed field. */
const groundMask = () => {
  const data = new Uint8Array(MASK_SIZE * MASK_SIZE * 4);
  for (let row = 0; row < MASK_SIZE; row++) {
    for (let column = 0; column < MASK_SIZE; column++) {
      const x = ((column + 0.5) / MASK_SIZE - 0.5) * MASK_EXTENT;
      const z = ((row + 0.5) / MASK_SIZE - 0.5) * MASK_EXTENT;
      const at = (row * MASK_SIZE + column) * 4;
      data[at] = bareGround(x, z) * 255;
      data[at + 1] = inField(x, z) ? 255 : 0;
    }
  }
  const mask = new THREE.DataTexture(data, MASK_SIZE, MASK_SIZE);
  mask.minFilter = mask.magFilter = THREE.LinearFilter;
  mask.needsUpdate = true;
  return mask;
};

const groundMaterial = (uniforms: Record<string, THREE.IUniform>, dirtNormal: THREE.Texture, mask: THREE.Texture) => {
  const material = new THREE.MeshStandardMaterial({ roughness: 1, envMapIntensity: 0.6 });
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms, { uDirtNormal: { value: dirtNormal }, uMask: { value: mask } });
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vWorld; varying vec3 vUp;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWorld = (modelMatrix * vec4(position, 1.0)).xyz; vUp = normal;');
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        varying vec3 vWorld; varying vec3 vUp;
        uniform sampler2D uGrassMap, uDirtMap, uDirtNormal, uMask;
        uniform vec3 uGrassTint; uniform float uSnow, uWet, uIce, uField;
        uniform vec3 uSunDirection, uSunLight;
        ${NOISE_GLSL}
        // Two overlapping scales hide the repetition of the texture.
        vec3 tiled(sampler2D map, vec2 p, float size) {
          float blend = smoothstep(0.35, 0.65, valueNoise(p * 0.13));
          return mix(texture2D(map, p / size).rgb, texture2D(map, (p.yx + 3.7) / (size * 1.37)).rgb, blend);
        }
        // Footprints, one in most squares, turned the way people walked there.
        float prints(vec2 p) {
          vec2 cell = floor(p / 0.42);
          float luck = hash21(cell), turn = valueNoise(cell * 0.21) * 9.0 + luck * 0.7;
          vec2 at = fract(p / 0.42) - 0.5 - 0.16 * vec2(sin(luck * 91.0), cos(luck * 57.0));
          at = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * at;
          return step(0.3, luck) * smoothstep(1.0, 0.4, length(at / vec2(0.13, 0.31)));
        }`
      )
      .replace(
        '#include <map_fragment>',
        /* glsl */ `
        vec2 ground = vWorld.xz;
        // See SITES in layout.ts
        vec2 spot = vec2(ground.x, ground.y < ${HALFWAY} ? ground.y : ground.y < ${3 * HALFWAY} ? ${2 * HALFWAY}.0 - ground.y : ground.y - ${4 * HALFWAY}.0);
        float away = length(spot);
        vec2 mask = away < ${(MASK_EXTENT / 2 - 1).toFixed(1)} ? texture2D(uMask, spot / ${MASK_EXTENT.toFixed(1)} + 0.5).rg : vec2(0.0);
        mask.g *= uField;
        mask.r = max(mask.r, mask.g);
        vec3 grass = tiled(uGrassMap, ground, 3.0) * uGrassTint * (0.7 + 0.8 * fbm(ground * 0.06)) * 1.35;
        vec3 dirt = tiled(uDirtMap, ground, 2.6) * vec3(1.0, 0.98, 0.82) * 1.1;
        // Where many feet pass, the earth is packed and dusty.
        dirt = mix(dirt, vec3(0.15, 0.112, 0.072) * (0.6 + 0.8 * fbm(ground * 1.7)), 0.5 * smoothstep(0.35, 0.7, fbm(ground * 0.4 + 9.0)));
        float furrow = 0.62 + 0.38 * smoothstep(0.1, 0.8, abs(fract(spot.y / 1.3 - 0.1) - 0.5) * 2.0);
        dirt = mix(dirt, dirt * furrow * 0.75, mask.g);
        // Below the bank the bed is dark mud.
        dirt *= mix(0.45, 1.0, smoothstep(-0.9, -0.3, vWorld.y));
        float ragged = fbm(ground * 0.05) - 0.5;
        float steep = 1.0 - vUp.y;
        float high = vWorld.y + ragged * 60.0;
        float stone = max(smoothstep(0.17, 0.32, steep + ragged * 0.12), smoothstep(85.0, 125.0, high));
        float strata = fbm(vec2(vWorld.y * 0.13 + ragged * 6.0, (ground.x + ground.y) * 0.025));
        vec3 rock = vec3(0.21, 0.20, 0.19) * (0.25 + 1.1 * strata + 0.6 * fbm(ground * 0.3 + vWorld.y * 0.2));
        // From afar, forest darkens the lower slopes.
        vec3 woods = mix(grass, uGrassTint * vec3(0.10, 0.15, 0.06), smoothstep(120.0, 260.0, away) * smoothstep(0.28, 0.5, fbm(ground * 0.018) + 0.12 * fbm(ground * 0.4)));
        vec3 land = mix(woods, rock, stone);
        land = mix(land, dirt, mask.r);
        land *= 1.0 - 0.35 * uWet * (1.0 - stone);
        float peak = smoothstep(128.0, 150.0, high + strata * 40.0 - 20.0) * (1.0 - smoothstep(0.42, 0.62, steep + strata * 0.25));
        float cover = uSnow * smoothstep(1.02 - uSnow * 0.75, 1.1 - uSnow * 0.35, 0.45 + fbm(ground * 0.35) * 0.9) * (1.0 - 0.45 * mask.r);
        cover *= smoothstep(-0.7, -0.2, vWorld.y) * (1.0 - smoothstep(0.35, 0.6, steep));
        float close = 1.0 - smoothstep(14.0, 40.0, length(vViewPosition));
        float trodden = close * cover * smoothstep(0.15, 0.6, mask.r) * (1.0 - mask.g);
        float print = trodden > 0.01 ? prints(ground) * trodden : 0.0;
        land = mix(land, vec3(0.47, 0.51, 0.58) * (0.93 + 0.1 * fbm(ground * 0.8)), max(peak, cover));
        land *= 1.0 - 0.28 * print;
        // Water stands in the hollows of bare earth, and freezes there.
        float pool = max(uWet, uIce) * mask.r * (1.0 - mask.g) * smoothstep(0.5, 0.58, fbm(ground * 0.55 + 3.0)) * smoothstep(-0.55, -0.3, vWorld.y);
        land = mix(land, mix(land * 0.4, vec3(0.42, 0.52, 0.58), uIce), pool);
        diffuseColor.rgb *= land;`
      )
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        float bump = max(mask.r, 0.45) * (1.0 - pool) * (1.0 - 0.6 * cover) * (1.0 - smoothstep(20.0, 60.0, length(vViewPosition)));
        vec2 tilt = (texture2D(uDirtNormal, ground / 2.6).xy * 2.0 - 1.0) * bump * 0.8;
        if (trodden > 0.01) tilt += trodden * 0.7 * vec2(prints(ground + vec2(0.03, 0.0)) - prints(ground), prints(ground) - prints(ground + vec2(0.0, 0.03)));
        // Wind leaves low waves in the snow.
        float drift = fbm(ground * vec2(0.9, 2.2));
        tilt += cover * (1.0 - trodden) * close * 1.6 * vec2(drift - fbm((ground + vec2(0.2, 0.0)) * vec2(0.9, 2.2)), fbm((ground + vec2(0.0, 0.2)) * vec2(0.9, 2.2)) - drift);
        normal = normalize(normal + mat3(viewMatrix) * vec3(tilt.x, 0.0, -tilt.y));`
      )
      .replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\nroughnessFactor = mix(mix(1.0, 0.6, uWet * mask.r), mix(0.04, 0.16, uIce), pool);')
      .replace(
        '#include <lights_fragment_end>',
        /* glsl */ `#include <lights_fragment_end>
        // Light wanders through snow before it comes out again, a little bluer.
        reflectedLight.indirectDiffuse += cover * uSunLight * (0.012 + 0.09 * ${AGAINST_THE_SUN}) * vec3(0.62, 0.8, 1.0);
        float crystal = step(0.9985, hash21(floor(ground * 70.0) + floor(cameraPosition.xz * 6.0)));
        reflectedLight.directSpecular += crystal * cover * uSunLight * 0.5 * (1.0 - smoothstep(4.0, 12.0, length(vViewPosition)));`
      );
  };
  return material;
};

const riverSurface = () => {
  const steps = 160;
  // Wide enough for a flood. As long as the water is low, the land hides the rest.
  const halfWidth = 21;
  const positions: number[] = [];
  const indices: number[] = [];
  for (let i = 0; i <= steps; i++) {
    const z = (i / steps - 0.5) * 900;
    // Drawn standing up, because mirrors face along z. River lays it flat.
    positions.push(riverX(z) - halfWidth, -z, 0, riverX(z) + halfWidth, -z, 0);
    if (i < steps) indices.push(i * 2, i * 2 + 2, i * 2 + 1, i * 2 + 1, i * 2 + 2, i * 2 + 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geometry.setIndex(indices);
  return geometry;
};

/** Flowing water that mirrors the land beyond it. */
class River extends Reflector {
  private readonly uniforms: Record<string, THREE.IUniform>;
  /** Places along the river near the villages, to tell whether any of it is in view */
  private readonly places = Array.from({ length: 96 }, (_, i) => (i - 20) * 6).map((z) => new THREE.Sphere(new THREE.Vector3(riverX(z), WATER_LEVEL, z), 7));
  private frames = 0;
  private inView = true;
  private level: number | null = null;

  constructor() {
    super(riverSurface(), { textureWidth: 768, textureHeight: 512, clipBias: 0.02, multisample: 0, shader: WATER });
    this.rotation.x = -Math.PI / 2;
    this.position.y = WATER_LEVEL;
    const material = this.material as THREE.ShaderMaterial;
    material.transparent = material.fog = true;
    this.uniforms = material.uniforms;
    // The mirror draws the scene a second time, so only when somebody can see it, and every other frame.
    const mirror = this.onBeforeRender;
    this.onBeforeRender = (...scene) => {
      if (this.inView && this.frames % 2 === 0) mirror.apply(this, scene);
    };
  }

  /** The water rises and falls slowly, except when the picture begins. */
  flowAt(level: number) {
    if (this.level === null) this.position.y = level;
    this.level = level;
  }

  update(time: number, sky: THREE.Color, sunColor: THREE.Color, camera: THREE.Camera, mirrors: boolean) {
    camera.updateMatrixWorld();
    this.position.y += ((this.level ?? WATER_LEVEL) - this.position.y) * 0.02;
    const seen = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    const inView = mirrors && this.places.some((place) => seen.intersectsSphere(place) && place.center.distanceTo(camera.position) < 100);
    this.frames = inView && !this.inView ? 0 : this.frames + 1;
    this.inView = inView;
    this.uniforms.uMirror.value = inView ? 1 : 0;
    this.uniforms.uTime.value = time;
    this.uniforms.uSky.value.copy(sky);
    this.uniforms.uSunColor.value.copy(sunColor);
    this.uniforms.uSunDirection.value.copy(sunlight.uSunDirection.value);
  }
}

const WATER = {
  name: 'Water',
  uniforms: {
    color: { value: null },
    tDiffuse: { value: null },
    textureMatrix: { value: null },
    uMirror: { value: 0 },
    uTime: { value: 0 },
    uSky: { value: new THREE.Color() },
    uSunColor: { value: new THREE.Color() },
    uSunDirection: { value: new THREE.Vector3() },
    ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog),
  },
  vertexShader: /* glsl */ `
    varying vec3 vWorld; varying vec4 vMirror; uniform mat4 textureMatrix;
    #include <fog_pars_vertex>
    void main() {
      vWorld = (modelMatrix * vec4(position, 1.0)).xyz;
      vMirror = textureMatrix * vec4(position, 1.0);
      vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
      gl_Position = projectionMatrix * mvPosition;
      #include <fog_vertex>
    }`,
  fragmentShader: /* glsl */ `
    varying vec3 vWorld; varying vec4 vMirror;
    uniform float uTime, uMirror; uniform vec3 uSky, uSunColor, uSunDirection; uniform sampler2D tDiffuse;
    #include <fog_pars_fragment>
    ${NOISE_GLSL}
    float waves(vec2 p) {
      return valueNoise(p * vec2(1.1, 0.7) + vec2(0.0, -uTime * 0.55)) + 0.5 * valueNoise(p * 2.7 + vec2(uTime * 0.2, -uTime * 0.9))
        + 0.25 * valueNoise(p * 6.1 + vec2(-uTime * 0.3, -uTime * 1.3));
    }
    void main() {
      vec2 p = vWorld.xz;
      float e = 0.12, here = waves(p);
      float calm = 1.0 / (1.0 + distance(cameraPosition, vWorld) * 0.03);
      vec3 normal = normalize(vec3((here - waves(p + vec2(e, 0.0))) * calm, 1.1, (here - waves(p + vec2(0.0, e))) * calm));
      vec3 view = normalize(cameraPosition - vWorld);
      float fresnel = 0.04 + 0.96 * pow(1.0 - max(dot(normal, view), 0.0), 5.0);
      vec3 deep = vec3(0.045, 0.085, 0.075) * (0.25 + uSky * 1.2);
      // Ripples bend the picture, and smear it along the line of sight.
      vec2 at = vMirror.xy / vMirror.w + normal.xz * vec2(0.10, 0.22);
      vec3 mirrored = (texture2D(tDiffuse, at).rgb * 2.0 + texture2D(tDiffuse, at + vec2(0.0, 0.012)).rgb + texture2D(tDiffuse, at - vec2(0.0, 0.012)).rgb) * 0.25;
      vec3 color = mix(deep, mix(uSky, min(mirrored, vec3(2.5)), uMirror), clamp(fresnel + 0.1, 0.0, 1.0));
      color += uSunColor * pow(max(dot(reflect(-uSunDirection, normal), view), 0.0), 220.0) * 1.5;
      gl_FragColor = vec4(color, mix(0.82, 0.97, fresnel));
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
      #include <fog_fragment>
    }`,
};

export const cropRows = () => {
  const rows: number[] = [];
  for (let z = FIELD.z - FIELD.depth / 2 + 0.7; z < FIELD.z + FIELD.depth / 2; z += 1.3) rows.push(Math.round(z / 1.3) * 1.3);
  return rows;
};
