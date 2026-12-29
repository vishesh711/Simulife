import * as THREE from 'three';
import type { GLTF } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Tree } from '@dgreenheck/ez-tree';
import { bareGround, CART, distance, FIELD, heightAt, HUTS, inField, inWorld, local, PATHS, PEN, Point, riverX, SITES, stoneOf, WORK_SPOTS } from './layout';
import { fractal, seededRandom, smoothstep } from './noise';
import type { SeasonLook } from './season';
import { AGAINST_THE_SUN, sunlight } from './sunlight';
import { cropRows, moveTo } from './terrain';

/** Shared by everything that sways. */
export const wind = { uTime: { value: 0 }, uWind: { value: 0.5 } };

/** Lights both sides of a flat leaf alike and lets it glow against the sun, as light shines through it. */
const translucent = (shader: { fragmentShader: string; uniforms: Record<string, THREE.IUniform> }) => {
  Object.assign(shader.uniforms, sunlight);
  shader.fragmentShader = shader.fragmentShader
    .replace('#include <common>', '#include <common>\nuniform vec3 uSunDirection, uSunLight;')
    .replace('#include <normal_fragment_begin>', THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0'))
    .replace(
      '#include <lights_fragment_end>',
      `#include <lights_fragment_end>
      reflectedLight.indirectDiffuse += diffuseColor.rgb * uSunLight * (0.055 + 0.2 * ${AGAINST_THE_SUN}) * vec3(1.05, 1.0, 0.6);`
    );
};

/** Bends a plant more the higher up it is. */
const sway = (material: THREE.Material, bend: string) => {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, wind);
    if (material.side === THREE.DoubleSide) translucent(shader);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float uTime, uWind;')
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `#include <begin_vertex>
        #ifdef USE_INSTANCING
          vec3 root = instanceMatrix[3].xyz;
        #else
          vec3 root = vec3(0.0);
        #endif
        float gust = sin(uTime * 1.1 + root.x * 0.22 + root.z * 0.17) * 0.6 + sin(uTime * 2.9 + root.x * 0.9 + position.y * 0.7) * 0.4;
        transformed.xz += vec2(gust, gust * 0.5) * uWind * (${bend});`
      );
  };
  // Without this, three.js would reuse the first plant's bend for all of them.
  material.customProgramCacheKey = () => `sway ${bend} ${material.side}`;
  return material;
};

const upright = (geometry: THREE.BufferGeometry) => {
  const normals = geometry.attributes.normal as THREE.BufferAttribute;
  for (let i = 0; i < normals.count; i++) normals.setXYZ(i, 0, 1, 0);
  return geometry;
};

const instances = (geometry: THREE.BufferGeometry, material: THREE.Material | THREE.Material[], count: number) => {
  const mesh = new THREE.InstancedMesh(geometry, material as THREE.Material, count);
  mesh.count = 0;
  mesh.frustumCulled = false;
  return mesh;
};

const place = (mesh: THREE.InstancedMesh, matrix: THREE.Matrix4, color?: THREE.Color) => {
  mesh.setMatrixAt(mesh.count, matrix);
  if (color) mesh.setColorAt(mesh.count, color);
  mesh.count++;
};

const upAxis = new THREE.Vector3(0, 1, 0);
const standing = (x: number, z: number, turn: number, size: THREE.Vector3 | number, sink = 0) =>
  new THREE.Matrix4().compose(
    new THREE.Vector3(x, heightAt(x, z) - sink, z),
    new THREE.Quaternion().setFromAxisAngle(upAxis, turn),
    typeof size === 'number' ? new THREE.Vector3(size, size, size) : size
  );

const firstMesh = (gltf: GLTF) => {
  let found: THREE.Mesh | undefined;
  gltf.scene.traverse((object) => (found ??= (object as THREE.Mesh).isMesh ? (object as THREE.Mesh) : undefined));
  return found!;
};

/** Grass and wild flowers around the village, and the crops in the field. */
export class Meadow extends THREE.Group {
  private readonly grass: THREE.InstancedMesh;
  private readonly crops: THREE.InstancedMesh;
  /** What grows where the field will be */
  private readonly wild: THREE.InstancedMesh;
  private look: SeasonLook | null = null;
  private farmed = false;
  private readonly flowers = new THREE.Group();
  private readonly cropSpots: { x: number; z: number; turn: number; size: number }[] = [];

  constructor(grassModel: GLTF, flowerModels: GLTF[]) {
    super();
    const random = seededRandom(7);
    const blade = firstMesh(grassModel);
    const texture = (blade.material as THREE.MeshStandardMaterial).map;
    const material = () =>
      sway(
        new THREE.MeshLambertMaterial({ map: texture, alphaTest: 0.42, side: THREE.DoubleSide }),
        'position.y * position.y * 0.05'
      ) as THREE.MeshLambertMaterial;
    const geometry = upright(blade.geometry.clone());

    this.grass = instances(geometry, material(), 60000);
    this.grass.receiveShadow = true;
    this.wild = instances(geometry, this.grass.material as THREE.Material, 6000);
    this.wild.receiveShadow = true;
    const shade = new THREE.Color();
    for (let tries = 0; tries < 110000 && this.grass.count < 60000; tries++) {
      const reach = 5 + 62 * random() ** 0.75;
      const angle = random() * Math.PI * 2;
      const x = Math.cos(angle) * reach;
      const z = Math.sin(angle) * reach;
      if (bareGround(x, z) > 0.25 + random() * 0.3) continue;
      const lush = fractal(x * 0.09, z * 0.09, 3);
      if (random() > lush * 1.7) continue;
      const height = (0.07 + 0.15 * random()) * (0.45 + lush);
      const width = 0.15 + 0.1 * random();
      const light = 0.5 + 0.3 * random();
      const field = inField(x, z);
      if (field && this.wild.count >= 6000) continue;
      place(field ? this.wild : this.grass, standing(x, z, random() * 6.3, new THREE.Vector3(width, height, width), 0.02), shade.setRGB(light, light, light * 0.85));
    }

    this.crops = instances(geometry, material(), 3000);
    this.crops.castShadow = this.crops.receiveShadow = true;
    for (const z of cropRows()) {
      for (let x = FIELD.x - FIELD.width / 2 + 0.6; x < FIELD.x + FIELD.width / 2 - 0.5; x += 0.24) {
        const nearSpot = WORK_SPOTS.farm.some((spot) => distance(spot, { x, z }) < 0.6);
        if (!nearSpot) this.cropSpots.push({ x: x + random() * 0.1, z: z + (random() - 0.5) * 0.2, turn: random() * 6.3, size: 0.8 + random() * 0.4 });
      }
    }

    for (const model of flowerModels) {
      const flower = firstMesh(model).parent!;
      flower.updateWorldMatrix(true, true);
      const spots: THREE.Matrix4[] = [];
      const patches = Array.from({ length: 16 }, () => ({ x: (random() - 0.5) * 90, z: (random() - 0.5) * 80 }));
      for (let tries = 0; tries < 120; tries++) {
        const patch = patches[tries % patches.length];
        const x = patch.x + (random() - 0.5) * 7;
        const z = patch.z + (random() - 0.5) * 7;
        if (bareGround(x, z) < 0.15 && !inField(x, z)) spots.push(standing(x, z, random() * 6.3, 0.16 + random() * 0.14));
      }
      const bounds = new THREE.Box3().setFromObject(flower);
      const normalize = new THREE.Matrix4()
        .makeScale(...(new THREE.Vector3().setScalar(1 / (bounds.max.y - bounds.min.y)).toArray() as [number, number, number]))
        .multiply(new THREE.Matrix4().makeTranslation(-(bounds.min.x + bounds.max.x) / 2, -bounds.min.y, -(bounds.min.z + bounds.max.z) / 2));
      flower.traverse((object) => {
        const part = object as THREE.Mesh;
        if (!part.isMesh) return;
        const mesh = instances(part.geometry.clone().applyMatrix4(part.matrixWorld).applyMatrix4(normalize), part.material, spots.length);
        spots.forEach((spot) => place(mesh, spot));
        this.flowers.add(mesh);
      });
    }
    this.add(this.grass, this.wild, this.crops, this.flowers);
  }

  setField(farmed: boolean) {
    this.farmed = farmed;
    if (this.look) this.setSeason(this.look);
  }

  setSeason(look: SeasonLook) {
    this.look = look;
    (this.grass.material as THREE.MeshLambertMaterial).color.copy(look.grass).multiplyScalar(0.95).lerp(new THREE.Color('#ffffff'), look.snow * 0.5);
    this.grass.visible = look.snow < 0.9;
    this.wild.visible = this.grass.visible && !this.farmed;
    this.flowers.visible = look.flowers && look.snow === 0;
    (this.crops.material as THREE.MeshLambertMaterial).color.copy(look.crops.color);
    this.crops.visible = this.farmed && look.crops.height > 0;
    this.crops.count = 0;
    for (const { x, z, turn, size } of this.cropSpots) {
      place(this.crops, standing(x, z, turn, new THREE.Vector3(0.16, 0.5 * size * look.crops.height, 0.16)));
    }
    this.crops.instanceMatrix.needsUpdate = true;
  }
}

interface Species {
  preset: string;
  height: number;
  evergreen: boolean;
  /** Turns the yellow leaf texture green until autumn */
  yellow?: boolean;
}
const SPECIES: Species[] = [
  { preset: 'Oak Medium', height: 9.5, evergreen: false },
  { preset: 'Ash Medium', height: 11, evergreen: false },
  { preset: 'Aspen Medium', height: 10, evergreen: false, yellow: true },
  { preset: 'Pine Medium', height: 13, evergreen: true },
  { preset: 'Pine Small', height: 8, evergreen: true },
  { preset: 'Bush 1', height: 1.3, evergreen: false },
];
const BUSH = 5;
const NEAR_FOREST = 62;

/** The leaf textures are brighter green than real leaves. */
const LESS_GREEN = new THREE.Color(1.15, 0.78, 1);

interface Grown extends Species {
  tree: Tree;
  scale: number;
}

/** The forest: full trees near the village one looks at, and flat pictures of them everywhere else. */
export class Forest extends THREE.Group {
  private readonly leaves: { material: THREE.MeshLambertMaterial; mesh: THREE.InstancedMesh; species: Species }[] = [];
  private readonly distant: { material: THREE.MeshLambertMaterial; species: Species }[] = [];

  private readonly near = new THREE.Group();
  /** For each place, pictures of the trees that stand there while one looks from afar */
  private readonly fromAfar = SITES.map(() => new THREE.Group());

  constructor(renderer: THREE.WebGLRenderer) {
    super();
    this.add(this.near, ...this.fromAfar);
    const grown = SPECIES.map((species): Grown => {
      const tree = new Tree();
      tree.loadPreset(species.preset);
      // Fewer but larger leaves look the same from the ground and draw much faster.
      tree.options.leaves.count = Math.ceil(tree.options.leaves.count * 0.4);
      tree.options.leaves.size *= 1.45;
      tree.generate();
      const bounds = new THREE.Box3().setFromObject(tree);
      return { ...species, tree, scale: species.height / bounds.max.y };
    });
    const spots = plantTrees();
    grown.forEach((species, kind) => {
      this.plantNear(species, spots.near.filter((spot) => spot.kind === kind));
      if (kind === BUSH) return;
      const picture = this.takePicture(species, renderer);
      const ofKind = (trees: TreeSpot[]) => trees.filter((spot) => spot.kind === kind);
      this.add(plantPictures(picture, ofKind(spots.far)));
      this.fromAfar.forEach((group, site) =>
        group.add(plantPictures(picture, ofKind(spots.near).map((spot) => ({ ...spot, ...inWorld(site, spot) }))))
      );
    });
    this.lookFrom(0);
  }

  /** Plants the full trees around one place. */
  lookFrom(site: number) {
    moveTo(this.near, site);
    this.fromAfar.forEach((group, other) => (group.visible = other !== site));
  }

  setSeason(look: SeasonLook) {
    const tint = ({ evergreen, yellow }: Species, out: THREE.Color) => {
      if (evergreen) out.set('#a3b58f').lerp(new THREE.Color('#ffffff'), look.snow * 0.6);
      else out.copy(look.leaves);
      if (yellow && look.turning) out.set('#ffe2b0');
      else if (yellow) out.multiply(new THREE.Color('#7fc27a'));
      out.multiplyScalar(evergreen ? 2.4 : yellow && look.turning ? 1.2 : 1.9);
      return look.turning && !evergreen ? out : out.multiply(LESS_GREEN);
    };
    for (const { material, mesh, species } of this.leaves) {
      tint(species, material.color);
      material.alphaTest = species.evergreen ? 0.4 : 0.4 + (1 - look.foliage) * 0.3;
      mesh.visible = species.evergreen || look.foliage > 0;
    }
    for (const { material, species } of this.distant) tint(species, material.color);
  }

  private plantNear(species: Grown, spots: TreeSpot[]) {
    const { tree, scale } = species;
    const bark = tree.branchesMesh.material as THREE.MeshPhongMaterial;
    const leaf = tree.leavesMesh.material as THREE.MeshPhongMaterial;
    const trunks = instances(
      tree.branchesMesh.geometry,
      sway(new THREE.MeshStandardMaterial({ map: bark.map, normalMap: bark.normalMap, color: '#b9ab9a', roughness: 1 }), 'position.y * position.y * 0.0004'),
      spots.length
    );
    const material = sway(
      new THREE.MeshLambertMaterial({ map: leaf.map, alphaTest: 0.4, side: THREE.DoubleSide }),
      'position.y * position.y * 0.0004 + 0.12'
    ) as THREE.MeshLambertMaterial;
    const crowns = instances(rounded(tree.leavesMesh.geometry), material, spots.length);
    crowns.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: leaf.map, alphaTest: 0.4 });
    const tint = new THREE.Color();
    for (const spot of spots) {
      const matrix = standing(spot.x, spot.z, spot.turn, scale * spot.size, 0.15);
      place(trunks, matrix);
      place(crowns, matrix, tint.setHSL(0, 0, 0.72 + 0.28 * spot.shade));
    }
    for (const mesh of [trunks, crowns]) mesh.castShadow = mesh.receiveShadow = true;
    this.leaves.push({ material, mesh: crowns, species });
    this.near.add(trunks, crowns);
  }

  private takePicture(species: Grown, renderer: THREE.WebGLRenderer): Picture {
    const { tree, scale, height } = species;
    const { texture, width } = photograph(tree, scale, height, renderer);
    const sheet = new THREE.PlaneGeometry(width, height).translate(0, height / 2, 0);
    const geometry = upright(mergeCrossed(sheet));
    const material = new THREE.MeshLambertMaterial({ map: texture, alphaTest: 0.35, side: THREE.DoubleSide });
    material.onBeforeCompile = translucent;
    this.distant.push({ material, species });
    return { geometry, material };
  }
}

interface Picture {
  geometry: THREE.BufferGeometry;
  material: THREE.Material;
}

const plantPictures = ({ geometry, material }: Picture, spots: TreeSpot[]) => {
  const mesh = instances(geometry, material, spots.length);
  const tint = new THREE.Color();
  for (const spot of spots) place(mesh, standing(spot.x, spot.z, spot.turn, spot.size * 1.15, 0.6), tint.setHSL(0, 0, 0.6 + 0.4 * spot.shade));
  return mesh;
};

interface TreeSpot extends Point {
  kind: number;
  turn: number;
  size: number;
  shade: number;
}

const plantTrees = () => {
  const random = seededRandom(21);
  const near: TreeSpot[] = [];
  const far: TreeSpot[] = [];
  const keepClear: (Point & { radius: number })[] = [
    ...Object.values(WORK_SPOTS).flat().map((spot) => ({ ...spot, radius: 2.1 })),
    ...HUTS.map((hut) => ({ ...hut, radius: 6 })),
    ...Object.values(PATHS).flatMap(([a, b]) =>
      Array.from({ length: 9 }, (_, i) => ({ x: a.x + ((b.x - a.x) * i) / 8, z: a.z + ((b.z - a.z) * i) / 8, radius: 3 }))
    ),
    { x: PEN.x, z: PEN.z, radius: 7.5 },
    { ...CART, radius: 3 },
    { x: 25, z: -15, radius: 3.5 },
    { x: 1, z: -35, radius: 6 },
    { ...stoneOf(2), radius: 5 },
    // The ways to the neighbours, once there are any
    ...Array.from({ length: 12 }, (_, i) => ({ x: 0, z: 18 + i * 5.5, radius: 2.4 })),
    ...Array.from({ length: 9 }, (_, i) => ({ x: 1, z: -34 - i * 5.5, radius: 2.4 })),
  ];
  const fits = (x: number, z: number, room: number) =>
    Math.abs(x - riverX(z)) > 9 && !inField(x, z, 4) && keepClear.every((spot) => distance(spot, { x, z }) > spot.radius) &&
    near.every((tree) => distance(tree, { x, z }) > room);
  const tree = (x: number, z: number, kind: number): TreeSpot => ({
    x, z, kind, turn: random() * 6.3, size: 0.75 + random() * 0.5, shade: random(),
  });

  for (let tries = 0; tries < 2600 && near.length < 120; tries++) {
    const angle = random() * Math.PI * 2;
    const reach = 19 + random() ** 0.8 * (NEAR_FOREST - 19);
    const x = Math.sin(angle) * reach;
    const z = -Math.cos(angle) * reach;
    const inForest = 1 - smoothstep(16, 34, distance({ x, z }, { x: 31, z: -27 }));
    // Keep the south open, so there is a view over the village.
    const wild = 0.2 * smoothstep(26, 60, reach) * (z > 10 && Math.abs(x) < 35 ? 0.1 : 1);
    if (random() > Math.max(inForest, wild) || !fits(x, z, inForest > 0.4 ? 3 : 5)) continue;
    const high = reach > 60 || z < -40;
    near.push(tree(x, z, random() < 0.2 ? BUSH : high && random() < 0.6 ? 3 + Math.floor(random() * 2) : Math.floor(random() * 3)));
  }
  for (const [x, z, kind] of [[-15, -15, 0], [19.5, -1.5, 1], [-20, 10, 2], [-19, -8, 0], [9, 21, 0]]) if (fits(x, z, 2)) near.push(tree(x, z, kind));

  for (let tries = 0; tries < 14000 && far.length < 3000; tries++) {
    const angle = random() * Math.PI * 2;
    const reach = NEAR_FOREST + random() ** 1.5 * 460;
    const x = Math.sin(angle) * reach;
    const z = -Math.cos(angle) * reach;
    const height = heightAt(x, z);
    const steep = Math.hypot(heightAt(x + 3, z) - height, heightAt(x, z + 3) - height) / 3;
    // Room for villages, and for the way between them
    if (Math.hypot(x, local(z)) < NEAR_FOREST || (z > 0 && z < SITES[2].z && Math.abs(x) < 18)) continue;
    if (height > 85 || steep > 0.75 || Math.abs(x - riverX(z)) < 11) continue;
    if (random() > Math.max(smoothstep(0.38, 0.62, fractal(x * 0.018, z * 0.018, 4)), reach < 100 ? 0.12 : 0)) continue;
    far.push(tree(x, z, random() < 0.35 + height / 60 ? 3 + Math.floor(random() * 2) : Math.floor(random() * 3)));
  }
  return { near, far };
};

/** Lights a crown as one rounded mass instead of a pile of flat cards. */
const rounded = (source: THREE.BufferGeometry) => {
  const geometry = source.clone();
  geometry.computeBoundingBox();
  const center = geometry.boundingBox!.getCenter(new THREE.Vector3());
  const position = geometry.attributes.position;
  const normal = new Float32Array(position.count * 3);
  const direction = new THREE.Vector3();
  for (let i = 0; i < position.count; i++) {
    direction.fromBufferAttribute(position, i).sub(center).normalize();
    direction.y += 0.35;
    direction.normalize().toArray(normal, i * 3);
  }
  return geometry.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
};

const photograph = (tree: Tree, scale: number, height: number, renderer: THREE.WebGLRenderer) => {
  const bounds = new THREE.Box3().setFromObject(tree);
  const half = Math.max(-bounds.min.x, bounds.max.x) * scale;
  const target = new THREE.WebGLRenderTarget(256, 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, colorSpace: THREE.SRGBColorSpace });
  const camera = new THREE.OrthographicCamera(-half / scale, half / scale, height / scale, 0, 0.1, 500);
  camera.position.set(0, 0, 200);
  const studio = new THREE.Scene();
  studio.add(new THREE.HemisphereLight('#ffffff', '#777777', 3), tree);
  const before = { target: renderer.getRenderTarget(), alpha: renderer.getClearAlpha(), color: renderer.getClearColor(new THREE.Color()), tone: renderer.toneMapping };
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.setRenderTarget(target);
  renderer.setClearColor('#39402c', 0);
  renderer.clear();
  renderer.render(studio, camera);
  renderer.setRenderTarget(before.target);
  renderer.setClearColor(before.color, before.alpha);
  renderer.toneMapping = before.tone;
  studio.remove(tree);
  return { texture: target.texture, width: half * 2 };
};

const mergeCrossed = (sheet: THREE.PlaneGeometry) => {
  const other = sheet.clone().rotateY(Math.PI / 2);
  const geometry = new THREE.BufferGeometry();
  for (const name of ['position', 'normal', 'uv']) {
    const [a, b] = [sheet.attributes[name], other.attributes[name]];
    const merged = new Float32Array(a.array.length * 2);
    merged.set(a.array);
    merged.set(b.array, a.array.length);
    geometry.setAttribute(name, new THREE.BufferAttribute(merged, a.itemSize));
  }
  const index = Array.from(sheet.index!.array);
  return geometry.setIndex([...index, ...index.map((i) => i + 4)]);
};
