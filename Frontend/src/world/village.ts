import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { AWNINGS, BENCH, CART, DYKE, FIELD, FIRE, FIRE_SEATS, FURNACE, heightAt, HIDE_RACK, HUTS, KILN, LAW_STONE, OLD_TREE, PATHS, PEN, Point, riverX, ROOF, SEAT_HEIGHT, SHORE, stoneOf, STUMP, TABLE, WATER_LEVEL, WELL, WORK_SPOTS } from './layout';
import { seededRandom } from './noise';
import { moveTo, NOISE_GLSL } from './terrain';

const random = seededRandom(3);

/** Draws a texture out of many random strokes. */
const strokes = (
  size: number, background: string, count: number, draw: (pen: CanvasRenderingContext2D, x: number, y: number) => void
) => {
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const pen = canvas.getContext('2d')!;
  pen.fillStyle = background;
  pen.fillRect(0, 0, size, size);
  for (let i = 0; i < count; i++) draw(pen, random() * size, random() * size);
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
};

const line = (pen: CanvasRenderingContext2D, x: number, y: number, dx: number, dy: number, color: string, width: number) => {
  pen.strokeStyle = color;
  pen.lineWidth = width;
  pen.beginPath();
  pen.moveTo(x, y);
  pen.lineTo(x + dx, y + dy);
  pen.stroke();
};
const tone = (hue: number, saturation: number, low: number, high: number) =>
  `hsl(${hue + random() * 8} ${saturation}% ${low + random() * (high - low)}%)`;

const straw = () =>
  strokes(512, '#75603c', 9000, (pen, x, y) => line(pen, x, y, (random() - 0.5) * 9, 30 + random() * 50, tone(36, 32, 22, 60), 1 + random() * 1.4));
const timber = () =>
  strokes(256, '#6f5238', 1500, (pen, x, y) => line(pen, x, y, (random() - 0.5) * 4, 40 + random() * 90, tone(24, 28, 17, 41), 0.6 + random()));
const clay = () =>
  strokes(512, '#b39a78', 5000, (pen, x, y) => {
    pen.fillStyle = `hsla(${30 + random() * 9} ${22 + random() * 14}% ${40 + random() * 30}% / 0.2)`;
    pen.beginPath();
    pen.ellipse(x, y, 3 + random() * 14, 2 + random() * 6, random() * 3, 0, 7);
    pen.fill();
  });

const hide = () =>
  strokes(512, '#8d6f4e', 420, (pen, x, y) => {
    pen.fillStyle = `hsla(${22 + random() * 14} ${20 + random() * 18}% ${22 + random() * 34}% / 0.22)`;
    pen.beginPath();
    pen.ellipse(x, y, 20 + random() * 50, 15 + random() * 45, random() * 3, 0, 7);
    pen.fill();
    if (random() < 0.25) line(pen, x, y, (random() - 0.5) * 20, 90 + random() * 90, 'hsl(24 30% 14% / 0.7)', 1.6);
  });

const standard = (map: THREE.Texture | null, color = '#ffffff', bump = 0) =>
  new THREE.MeshStandardMaterial({ map, color, roughness: 0.95, bumpMap: bump ? map : null, bumpScale: bump, envMapIntensity: 0.6 });

const between = (a: THREE.Vector3, b: THREE.Vector3, thick: number, thin = thick): THREE.BufferGeometry => {
  const geometry = new THREE.CylinderGeometry(thin, thick, a.distanceTo(b), 8);
  const turn = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
  return geometry.applyMatrix4(new THREE.Matrix4().compose(a.clone().lerp(b, 0.5), turn, new THREE.Vector3(1, 1, 1)));
};
const at = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const box = (w: number, h: number, d: number, x: number, y: number, z: number, turn = 0): THREE.BufferGeometry =>
  new THREE.BoxGeometry(w, h, d).rotateY(turn).translate(x, y, z);

/** A weathered boulder. */
const boulder = (size: number, x: number, y: number, z: number) => {
  const geometry = new THREE.DodecahedronGeometry(size, 1);
  const position = geometry.attributes.position;
  for (let i = 0; i < position.count; i++) {
    const [px, py, pz] = [position.getX(i), position.getY(i), position.getZ(i)];
    const dent = 0.86 + 0.22 * Math.sin(px * 7.1 / size + x) * Math.cos(pz * 6.3 / size + z) + 0.1 * Math.sin(py * 9 / size);
    position.setXYZ(i, px * dent, py * dent * 0.72, pz * dent);
  }
  geometry.computeVertexNormals();
  return geometry.rotateY(random() * 6).translate(x, y, z);
};

const distanceToWay = ({ x, z }: Point, a: Point, b: Point) => {
  const [dx, dz] = [b.x - a.x, b.z - a.z];
  const along = Math.max(0, Math.min(1, ((x - a.x) * dx + (z - a.z) * dz) / (dx * dx + dz * dz)));
  return Math.hypot(x - a.x - dx * along, z - a.z - dz * along);
};

/** What the people know and have built, which decides what stands in the village. */
export interface Progress {
  knows: ReadonlySet<string>;
  homes: number;
  /** For how many of the dead they raised a stone */
  stones: number;
  /** Whether nobody lives there any more */
  abandoned: boolean;
  /** Whether fires burn at its edge all night, against animals */
  nightFires: boolean;
  /** Whether a fence of thorns runs around it */
  fence: boolean;
  /** Whether a big roof stands beside the fire */
  roof: boolean;
  /** Whether they piled up a wall along the river */
  dyke: boolean;
}

/** A home that burned down or was torn apart, at this hour of the day. */
export interface Ruin {
  home: number;
  burnt: boolean;
  /** How far it has been built up again */
  built: number;
  burning: boolean;
}

const MOST_STONES = 18;
/** How far from the middle the fence of thorns stands, and how wide the gaps for the paths are */
const RING = 20.6;
const GATE = 2.1;
const WATCH_FIRES: [number, number][] = [[10.8, -14.6], [17.6, 2.2], [3.2, 18.2], [-15.6, 8.6]];
/** Every place has its own clay and its own reeds. */
const CLAY = ['#f3e7d2', '#e0a987', '#c9cdbd'];
const REED = ['#e6d6b4', '#b9ab92', '#e0c08a'];

/** Tents and later homes, the fire, workplaces, field, pen and everything else people add. */
export class Village extends THREE.Group {
  /** Things that only stand there at certain times */
  private readonly stages: { group: THREE.Group; shown: (progress: Progress) => boolean }[] = [];
  private site: THREE.Object3D = this;
  private abandoned = false;
  private progress: Progress | null = null;
  private readonly ruins: { group: THREE.Group; poles: THREE.Mesh[]; fallen: THREE.Mesh; cover: THREE.Mesh; ash: THREE.Mesh; fire: THREE.Group }[] = [];
  private ruined = '';
  private standing = new Map<number, Ruin>();
  private readonly dyke = new THREE.Group();
  /** Small fires under the roofs, for evenings on which it rains */
  private readonly hearths: { group: THREE.Group; roof: boolean }[] = [];
  private readonly watchFlames = new THREE.Group();
  private readonly fire: Fire;
  private readonly windows = new THREE.MeshStandardMaterial({ color: '#2a1c10', emissive: '#ffa54a', emissiveIntensity: 0, roughness: 1 });
  private readonly thatch: THREE.MeshStandardMaterial;
  /** What people sit on under a roof, and the hides over it */
  private readonly reeds: THREE.MeshStandardMaterial;
  private readonly awning = standard(hide(), '#ffffff', 1.5);
  private readonly wood = standard(timber(), '#ffffff', 2);
  private readonly wall: THREE.MeshStandardMaterial;
  private readonly stone = standard(clay(), '#7f8288', 2);
  private readonly hide = standard(hide(), '#ffffff', 1.5);
  private readonly pot = standard(clay(), '#a87a5c', 1);
  private readonly embers = new THREE.MeshStandardMaterial({ color: '#2a0d04', emissive: '#ff7a2a', emissiveIntensity: 0.5, roughness: 1 });
  private readonly dark = new THREE.MeshStandardMaterial({ color: '#120c07', roughness: 1 });

  constructor(private readonly place: number) {
    super();
    this.thatch = standard(straw(), REED[place], 3);
    this.reeds = standard(straw(), '#cbb68c', 3);
    this.awning.side = THREE.DoubleSide;
    this.wall = standard(clay(), CLAY[place], 1.5);
    moveTo(this, place);
    this.fire = new Fire();
    this.stage(({ abandoned }) => !abandoned, () => this.site.add(this.fire));
    this.hide.side = THREE.DoubleSide;
    HUTS.forEach((hut, index) => {
      this.stage(({ homes }) => homes > index && !this.standing.has(index), () => this.buildHut(hut.x, hut.z, hut.heading, hut.radius));
      this.stage(({ homes, abandoned }) => homes <= index && !abandoned && !this.standing.has(index), () => this.buildTent(hut.x, hut.z, hut.heading));
    });
    this.stage(({ abandoned }) => !abandoned, () => AWNINGS.forEach(({ x, z, heading }) => this.buildAwning(x, z, heading)));
    this.stage(({ roof }) => roof, () => this.buildRoof());
    this.buildDyke();
    this.buildFireplace();
    this.buildWoodpile();
    this.scatterRocks();
    this.buildOldTree();
    this.stage(({ knows }) => !knows.has('huts'), () => this.put([boulder(1, 0, 0, 0).scale(1.05, 0.85, 0.65).translate(BENCH.x, heightAt(BENCH.x, BENCH.z) + 0.28, BENCH.z)], this.stone));
    this.stage(({ knows }) => knows.has('huts'), () => this.buildWorkbench());
    this.stage(({ knows }) => !knows.has('weaving'), () => this.buildRack(this.hide));
    this.stage(({ knows }) => knows.has('weaving'), () => this.buildRack(standard(straw(), '#cdbfa6', 1)));
    this.stage(({ knows }) => knows.has('pottery'), () => this.buildKiln());
    this.stage(({ knows }) => knows.has('copper'), () => this.buildFurnace());
    this.stage(({ knows }) => knows.has('nets'), () => this.buildJetty());
    this.stage(({ knows }) => knows.has('well'), () => this.buildWell());
    this.stage(({ knows }) => knows.has('farming'), () => this.buildFences());
    this.stage(({ knows }) => knows.has('herding'), () => this.buildPen());
    this.stage(({ knows }) => knows.has('wheel'), () => this.buildCart());
    this.stage(({ knows }) => knows.has('writing'), () => this.buildTable());
    this.stage(({ knows }) => knows.has('laws'), () => this.buildLawStone());
    this.stage(({ nightFires, abandoned }) => nightFires && !abandoned, () => this.buildWatchFires());
    this.stage(({ fence }) => fence, () => this.buildThorns());
    for (let i = 0; i < MOST_STONES; i++) this.stage(({ stones }) => stones > i, () => this.raiseStone(i));
  }

  show(progress: Progress) {
    this.progress = progress;
    for (const { group, shown } of this.stages) group.visible = shown(progress);
    this.abandoned = progress.abandoned;
  }

  /** Shows which homes lie in ruins right now. */
  setRuins(ruins: Ruin[]) {
    const state = JSON.stringify(ruins);
    if (state === this.ruined || !this.progress) return;
    this.ruined = state;
    this.standing = new Map(ruins.map((ruin) => [ruin.home, ruin]));
    this.show(this.progress);
    HUTS.forEach((_, home) => {
      const ruin = this.standing.get(home);
      if (!ruin && !this.ruins[home]) return;
      const { group, poles, fallen, cover, ash, fire } = (this.ruins[home] ??= this.buildRuin(home));
      group.visible = Boolean(ruin);
      if (!ruin) return;
      const { burnt, built, burning } = ruin;
      const up = burning ? poles.length : Math.max(burnt ? 3 : 0, Math.round(poles.length * Math.min(1, built * 1.5)));
      poles.forEach((pole, i) => {
        pole.visible = i < up;
        pole.material = burnt && (burning || i >= Math.round(poles.length * built * 1.5)) ? this.dark : this.wood;
      });
      fallen.visible = built < 0.5 && !burning;
      fallen.material = burnt ? this.dark : this.wood;
      cover.visible = built > 0.55 || (!burnt && built < 0.3);
      cover.scale.set(1, built > 0.55 ? 1 : 0.13, 1);
      ash.visible = burnt;
      fire.visible = burning;
    });
  }

  /** How high the wall along the river stands. Until it is finished, it grows out of the ground. */
  setDyke(building: number) {
    const much = this.progress?.dyke ? 1 : building;
    this.dyke.visible = much > 0.05;
    this.dyke.position.y = -0.6 * (1 - much);
  }

  /** Where the light of the evening comes from: the fire, or a hearth under a roof. */
  hearthAt(under: 'fire' | 'awning' | 'roof', out: THREE.Vector3) {
    const spot = under === 'fire' ? FIRE : under === 'roof' ? ROOF : AWNINGS[0];
    out.set(spot.x, heightAt(spot.x, spot.z) + (under === 'fire' ? 1.1 : 0.7), this.position.z + this.scale.z * spot.z);
    return out;
  }

  private stage(shown: (progress: Progress) => boolean, build: () => void) {
    const group = new THREE.Group();
    this.add(group);
    this.stages.push({ group, shown });
    this.site = group;
    build();
    this.site = this;
  }

  /** Returns how brightly the fire burns. */
  update(time: number, darkness: number, wind: number, rain: number, supper: 'fire' | 'awning' | 'roof') {
    if (this.abandoned) darkness = 0;
    // Rain puts out what burns in the open.
    this.fire.burn(1 - Math.min(1, 1.5 * rain));
    for (const { group, roof } of this.hearths) group.visible = supper === (roof ? 'roof' : 'awning');
    const glow = this.fire.update(time, darkness, wind);
    this.embers.emissiveIntensity = 0.35 + 1.2 * darkness + 0.2 * Math.sin(time * 5) * Math.sin(time * 2.3);
    this.watchFlames.visible = darkness > 0.25 && rain < 0.3;
    this.windows.emissiveIntensity = darkness * (1.5 + 0.2 * Math.sin(time * 7) * Math.sin(time * 3.1));
    return this.abandoned ? 0 : supper === 'fire' ? glow * (1 - Math.min(1, 1.5 * rain)) : glow * 0.55;
  }

  setSnow(snow: number) {
    this.thatch.color.set(REED[this.place]).lerp(new THREE.Color('#aab2bf'), snow * 0.8);
    this.thatch.map = snow > 0.9 ? null : (this.thatch.bumpMap as THREE.Texture);
    this.thatch.needsUpdate = true;
    this.awning.color.set('#ffffff').lerp(new THREE.Color('#aab2bf'), snow * 0.75);
    this.awning.map = snow > 0.9 ? null : this.awning.bumpMap;
    this.awning.needsUpdate = true;
  }

  private put(parts: THREE.BufferGeometry[], material: THREE.Material, parent: THREE.Object3D = this.site) {
    const mesh = new THREE.Mesh(mergeGeometries(parts.map((part) => (part.index ? part.toNonIndexed() : part))), material);
    mesh.castShadow = mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  private buildHut(x: number, z: number, heading: number, radius: number) {
    const hut = new THREE.Group();
    hut.position.set(x, heightAt(x, z) - 0.1, z);
    hut.rotation.y = heading;
    this.site.add(hut);
    const wallHeight = 2.15;
    const wall = new THREE.CylinderGeometry(radius * 0.97, radius, wallHeight, 40, 6, true);
    const walls = wall.attributes.position;
    for (let i = 0; i < walls.count; i++) {
      const wobble = 1 + 0.02 * Math.sin(walls.getX(i) * 3 + walls.getY(i) * 4) + 0.015 * Math.cos(walls.getZ(i) * 5);
      walls.setXYZ(i, walls.getX(i) * wobble, walls.getY(i) + wallHeight / 2, walls.getZ(i) * wobble);
    }
    wall.computeVertexNormals();
    const uv = wall.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 5, uv.getY(i));
    this.put([wall], this.wall, hut);
    this.put(Array.from({ length: 26 }, (_, i) => boulder(0.2 + random() * 0.09, Math.sin(i * 0.2417) * radius, 0.1, Math.cos(i * 0.2417) * radius)), this.stone, hut);

    // Overlapping, uneven layers of straw.
    const layers: THREE.BufferGeometry[] = [];
    const rows = 6;
    const roofHeight = radius * 1.05;
    const eaves = radius + 0.75;
    for (let row = 0; row < rows; row++) {
      const low = row / rows;
      const high = Math.min(1, low + 1.45 / rows);
      const layer = new THREE.CylinderGeometry(Math.max(0.04, eaves * (1 - high)), eaves * (1 - low) + 0.05, roofHeight * (high - low), 72, 2, true);
      layer.translate(0, wallHeight - 0.28 + roofHeight * (low + high) / 2, 0);
      const position = layer.attributes.position;
      const bottom = wallHeight - 0.28 + roofHeight * low + 0.02;
      for (let i = 0; i < position.count; i++) {
        if (position.getY(i) > bottom) continue;
        const angle = Math.atan2(position.getX(i), position.getZ(i));
        position.setY(i, position.getY(i) - 0.06 - 0.09 * Math.abs(Math.sin(angle * 31 + row * 2) * Math.sin(angle * 13 + row)));
      }
      const roofUv = layer.attributes.uv;
      for (let i = 0; i < roofUv.count; i++) roofUv.setXY(i, roofUv.getX(i) * Math.max(2, 9 * (1 - low)), roofUv.getY(i) * 0.8 + row * 0.3);
      layer.computeVertexNormals();
      layers.push(layer);
    }
    layers.push(new THREE.ConeGeometry(0.34, 0.6, 14).translate(0, wallHeight - 0.2 + roofHeight, 0));
    const roof = this.put(layers, this.thatch, hut);
    (roof.material as THREE.Material).side = THREE.DoubleSide;

    const front = radius * 0.985;
    this.put([new THREE.PlaneGeometry(1.05, 1.95).translate(0, 0.98, front + 0.06)], this.dark, hut);
    const posts = [box(0.16, 2.1, 0.2, -0.6, 1.05, front + 0.04), box(0.16, 2.1, 0.2, 0.6, 1.05, front + 0.04), box(1.5, 0.17, 0.22, 0, 2.05, front + 0.04)];
    for (let i = 0; i < 9; i++) {
      const angle = 0.5 + (i / 8) * (2 * Math.PI - 1);
      const [px, pz] = [Math.sin(angle) * (radius + 0.03), Math.cos(angle) * (radius + 0.03)];
      posts.push(between(at(px, 0, pz), at(px * 0.985, wallHeight + 0.1, pz * 0.985), 0.075, 0.06));
    }
    for (let i = 0; i < 14; i++) {
      const angle = (i / 14) * Math.PI * 2 + 0.2;
      const rim = eaves + 0.02;
      posts.push(between(at(Math.sin(angle) * rim, wallHeight - 0.33, Math.cos(angle) * rim), at(0, wallHeight + roofHeight - 0.45, 0), 0.04, 0.03));
    }
    // The bench by the door where people rest.
    const seat = 0.75;
    const [bx, bz] = [Math.sin(seat) * (radius + 0.45), Math.cos(seat) * (radius + 0.45)];
    for (const side of [seat, -seat]) {
      const sx = Math.sign(side) * bx;
      posts.push(box(1.1, 0.07, 0.42, sx, SEAT_HEIGHT + 0.08, bz, side), box(0.1, SEAT_HEIGHT, 0.34, sx + 0.35 * Math.cos(side), SEAT_HEIGHT / 2 + 0.08, bz - 0.35 * Math.sin(side), side), box(0.1, SEAT_HEIGHT, 0.34, sx - 0.35 * Math.cos(side), SEAT_HEIGHT / 2 + 0.08, bz + 0.35 * Math.sin(side), side));
    }
    for (const angle of [1.75, -1.75]) {
      const frame = new THREE.PlaneGeometry(0.42, 0.42).rotateY(angle).translate(Math.sin(angle) * (radius + 0.05), 1.4, Math.cos(angle) * (radius + 0.05));
      this.put([frame], this.windows, hut).castShadow = false;
      posts.push(box(0.56, 0.08, 0.12, Math.sin(angle) * (radius + 0.05), 1.64, Math.cos(angle) * (radius + 0.05), angle), box(0.56, 0.08, 0.14, Math.sin(angle) * (radius + 0.05), 1.16, Math.cos(angle) * (radius + 0.05), angle));
    }
    this.put(posts, this.wood, hut);
  }

  /** Hides stretched over poles, open to the fire. */
  private buildAwning(x: number, z: number, heading: number) {
    const awning = new THREE.Group();
    awning.position.set(x, heightAt(x, z), z);
    awning.rotation.y = heading;
    this.site.add(awning);
    const [wide, deep, front, back] = [1.95, 1.75, 2.25, 1.5];
    const cover = new THREE.PlaneGeometry(2 * wide + 0.5, 2 * deep + 0.5, 14, 12).rotateX(-Math.PI / 2);
    const position = cover.attributes.position;
    for (let i = 0; i < position.count; i++) {
      const [px, pz] = [position.getX(i), position.getZ(i)];
      const sag = 0.2 * (1 - (px / wide) ** 2) * (1 - (pz / deep) ** 2);
      position.setY(i, front + ((back - front) * (deep - pz)) / (2 * deep) - Math.max(0, sag) + 0.03 * Math.sin(px * 5 + pz * 3));
    }
    cover.computeVertexNormals();
    this.put([cover], this.awning, awning);
    this.put([
      ...[-wide, 0, wide].map((px) => between(at(px, -0.1, deep), at(px * 0.98, front + 0.12, deep - 0.04), 0.05, 0.04)),
      ...[-wide, wide].map((px) => between(at(px, -0.1, -deep), at(px, back + 0.12, -deep), 0.045, 0.035)),
      between(at(-wide - 0.2, front, deep), at(wide + 0.2, front, deep), 0.035), between(at(-wide - 0.2, back, -deep), at(wide + 0.2, back, -deep), 0.035),
      ...[-wide, wide].map((px) => between(at(px, front - 0.1, deep), at(px * 1.35, 0, deep + 0.9), 0.012)),
    ], this.wood, awning);
    // Reeds to sit on.
    this.put([new THREE.CylinderGeometry(1.75, 1.8, 0.05, 26).translate(0, 0.02, 0)], this.reeds, awning).castShadow = false;
    this.addHearth(awning, false);
  }

  private addHearth(parent: THREE.Object3D, roof: boolean) {
    const group = new THREE.Group();
    group.add(...flames(this.fire.uniforms, roof ? 0.6 : 0.36));
    this.put(Array.from({ length: 8 }, (_, i) => boulder(0.09, Math.sin(i * 0.785) * (roof ? 0.45 : 0.28), 0.05, Math.cos(i * 0.785) * (roof ? 0.45 : 0.28))), this.stone, group);
    group.visible = false;
    parent.add(group);
    this.hearths.push({ group, roof });
  }

  /** Thatch on tall posts, with room for everybody. */
  private buildRoof() {
    const { x, z, width, depth } = ROOF;
    const roof = new THREE.Group();
    roof.position.set(x, heightAt(x, z) - 0.05, z);
    this.site.add(roof);
    const [eaves, ridge] = [2.15, 3.7];
    const slope = Math.atan2(ridge - eaves, depth / 2);
    const long = Math.hypot(ridge - eaves, depth / 2) + 0.55;
    const layers: THREE.BufferGeometry[] = [];
    for (const side of [1, -1]) {
      for (let row = 0; row < 5; row++) {
        const sheet = new THREE.BoxGeometry(width + 0.9, 0.12, long / 4 + 0.12, 24, 1, 1);
        const position = sheet.attributes.position;
        for (let i = 0; i < position.count; i++) if (position.getZ(i) * side > 0) position.setY(i, position.getY(i) - 0.05 - 0.06 * Math.abs(Math.sin(position.getX(i) * 9 + row * 2)));
        const down = (row + 0.5) * (long / 5);
        layers.push(sheet.rotateX(side * slope).translate(0, ridge - Math.sin(slope) * down + 0.1, side * Math.cos(slope) * down));
      }
    }
    layers.push(new THREE.CylinderGeometry(0.2, 0.2, width + 0.9, 10).rotateZ(Math.PI / 2).translate(0, ridge + 0.12, 0));
    this.put(layers, this.thatch, roof);
    const posts: THREE.BufferGeometry[] = [between(at(-width / 2 - 0.3, ridge - 0.05, 0), at(width / 2 + 0.3, ridge - 0.05, 0), 0.08)];
    for (const px of [-width / 2, 0, width / 2]) {
      for (const pz of [-depth / 2, depth / 2]) {
        posts.push(between(at(px, -0.2, pz), at(px, eaves + 0.05, pz), 0.1, 0.08), between(at(px, eaves, pz), at(px, ridge, 0), 0.055));
      }
      if (px) posts.push(between(at(px, -0.2, 0), at(px, ridge, 0), 0.11, 0.09));
    }
    for (const pz of [-depth / 2, depth / 2]) posts.push(between(at(-width / 2 - 0.3, eaves, pz), at(width / 2 + 0.3, eaves, pz), 0.07));
    this.put(posts, this.wood, roof);
    this.put([new THREE.BoxGeometry(width - 0.6, 0.05, depth - 0.5).translate(0, 0.04, 0)], this.reeds, roof).castShadow = false;
    this.addHearth(roof, true);
  }

  /** Earth and stones between the village and the river. */
  private buildDyke() {
    const earth: THREE.BufferGeometry[] = [];
    const stones: THREE.BufferGeometry[] = [];
    this.add(this.dyke);
    for (let z = DYKE.from; z <= DYKE.to; z += 0.8) {
      const x = riverX(z) + DYKE.reach + 0.15 * Math.sin(z * 2.1);
      const ground = heightAt(x, z);
      earth.push(new THREE.SphereGeometry(1, 12, 7, 0, Math.PI * 2, 0, Math.PI / 2).scale(0.85 + 0.12 * random(), 0.62 + 0.14 * random(), 0.95).translate(x, ground - 0.1, z));
      for (let k = 0; k < 3; k++) stones.push(boulder(0.1 + random() * 0.14, x - 0.55 + random() * 0.9, ground + 0.16 + random() * 0.3, z + random() * 0.8));
    }
    this.put(earth, standard(clay(), '#7a6448', 3), this.dyke);
    this.put(stones, this.stone, this.dyke);
  }

  /** What is left of a home, and the poles of the new one. */
  private buildRuin(home: number) {
    const { x, z, heading, radius } = HUTS[home];
    const group = new THREE.Group();
    group.position.set(x, heightAt(x, z) - 0.04, z);
    group.rotation.y = heading;
    this.add(group);
    const reach = radius * 0.86;
    const count = 11;
    // Every other pole first, so that a few of them already look like a home.
    const poles = Array.from({ length: count }, (_, i) => {
      const angle = (((i * 4) % count) / count) * Math.PI * 2 + 0.28;
      return this.put([between(at(Math.sin(angle) * reach, -0.1, Math.cos(angle) * reach), at(-Math.sin(angle) * 0.3, 3.5 + 0.2 * Math.sin(i * 4), -Math.cos(angle) * 0.3), 0.055, 0.035)], this.wood, group);
    });
    const fallen = this.put(
      Array.from({ length: 9 }, (_, i) => {
        const [turn, off] = [i * 2.1, random() * reach];
        const from = at(Math.sin(i * 1.7) * off, 0.1 + 0.05 * (i % 3), Math.cos(i * 1.7) * off);
        return between(from, from.clone().add(at(Math.sin(turn) * (1.2 + random()), 0.12 + 0.35 * random(), Math.cos(turn) * (1.2 + random()))), 0.06, 0.04);
      }),
      this.wood, group
    );
    const hides = new THREE.CylinderGeometry(0.2, reach + 0.1, 3.1, 44, 6, true, 0.5, Math.PI * 1.45).translate(0, 1.55, 0);
    const position = hides.attributes.position;
    for (let i = 0; i < position.count; i++) position.setX(i, position.getX(i) * (1 - 0.06 * Math.abs(Math.sin(Math.atan2(position.getX(i), position.getZ(i)) * 5.5))));
    hides.computeVertexNormals();
    const cover = this.put([hides], this.hide, group);
    const ash = this.put([new THREE.CircleGeometry(reach + 0.5, 30).rotateX(-Math.PI / 2).translate(0, 0.07, 0), ...Array.from({ length: 24 }, () => boulder(0.07 + 0.1 * random(), (random() - 0.5) * 2 * reach, 0.08, (random() - 0.5) * 2 * reach))], standard(clay(), '#2b2724', 2), group);
    const fire = new THREE.Group();
    for (let i = 0; i < 6; i++) {
      const tongue = new THREE.Group();
      tongue.position.set(Math.sin(i * 1.05) * reach * 0.62, i % 2 ? 1.1 : 0.2, Math.cos(i * 1.05) * reach * 0.62);
      tongue.add(...flames(this.fire.uniforms, 1.5 + 0.5 * (i % 3)));
      fire.add(tongue);
    }
    group.add(fire);
    return { group, poles, fallen, cover, ash, fire };
  }

  private buildFireplace() {
    const ground = heightAt(FIRE.x, FIRE.z);
    this.put(Array.from({ length: 13 }, (_, i) => boulder(0.17 + random() * 0.07, Math.sin(i * 0.483) * 0.78, ground + 0.08, Math.cos(i * 0.483) * 0.78)), this.stone);
    this.put(
      Array.from({ length: 7 }, (_, i) => between(at(Math.sin(i * 0.9) * 0.55, ground + 0.04, Math.cos(i * 0.9) * 0.55), at(Math.sin(i * 0.9 + 2.7) * 0.12, ground + 0.5, Math.cos(i * 0.9 + 2.7) * 0.12), 0.065, 0.05)),
      standard(this.wood.map, '#4a3a2e')
    );
    this.put(
      FIRE_SEATS.map((seat) => new THREE.CylinderGeometry(0.25, 0.28, SEAT_HEIGHT, 14).rotateY(random() * 6).translate(seat.x, heightAt(seat.x, seat.z) + SEAT_HEIGHT / 2, seat.z)),
      this.wood
    );
  }

  private buildWell() {
    const y = heightAt(WELL.x, WELL.z);
    const well = new THREE.Group();
    well.position.set(WELL.x, y, WELL.z);
    well.rotation.y = 0.7;
    this.site.add(well);
    const stones: THREE.BufferGeometry[] = [];
    for (let row = 0; row < 4; row++)
      for (let i = 0; i < 14; i++) {
        const angle = ((i + (row % 2) / 2) / 14) * Math.PI * 2;
        stones.push(boulder(0.2, Math.sin(angle) * 0.85, 0.1 + row * 0.22, Math.cos(angle) * 0.85));
      }
    this.put(stones, this.stone, well);
    this.put([new THREE.CircleGeometry(0.75, 24).rotateX(-Math.PI / 2).translate(0, 0.55, 0)], this.dark, well);
    this.put([
      between(at(-0.95, 0, 0), at(-0.95, 2.1, 0), 0.08), between(at(0.95, 0, 0), at(0.95, 2.1, 0), 0.08), between(at(-1.05, 1.6, 0), at(1.05, 1.6, 0), 0.07),
      between(at(0, 1.6, 0), at(0, 1.02, 0), 0.012), new THREE.CylinderGeometry(0.15, 0.12, 0.26, 12).translate(0, 0.92, 0),
    ], this.wood, well);
    const slope = (side: number) => new THREE.BoxGeometry(2.5, 0.08, 1.05).rotateX(side * 0.7).translate(0, 2.25, side * 0.38);
    this.put([slope(1), slope(-1)], this.thatch, well);
  }

  private buildWorkbench() {
    const bench = (x: number, z: number, y = heightAt(x, z)) => [
      box(1.9, 0.09, 0.75, x, y + 0.86, z),
      ...[[-0.8, -0.28], [0.8, -0.28], [-0.8, 0.28], [0.8, 0.28]].map(([dx, dz]) => box(0.1, 0.84, 0.1, x + dx, y + 0.42, z + dz)),
    ];
    const benchY = heightAt(BENCH.x, BENCH.z) + 0.93;
    this.put([
      ...bench(BENCH.x, BENCH.z), between(at(BENCH.x - 0.7, benchY, BENCH.z + 0.1), at(BENCH.x + 0.1, benchY, BENCH.z - 0.1), 0.03),
      box(0.35, 0.12, 0.2, BENCH.x + 0.5, benchY + 0.03, BENCH.z + 0.1, 0.5), box(0.7, 0.05, 0.12, BENCH.x + 0.2, benchY, BENCH.z - 0.2, 0.2),
    ], this.wood);
  }

  private buildTable() {
    const tableY = heightAt(TABLE.x, TABLE.z);
    this.put([
      box(1.5, 0.08, 0.8, TABLE.x, tableY + 0.74, TABLE.z), box(0.12, 0.72, 0.6, TABLE.x - 0.6, tableY + 0.36, TABLE.z), box(0.12, 0.72, 0.6, TABLE.x + 0.6, tableY + 0.36, TABLE.z),
      ...WORK_SPOTS.study.map((seat) => new THREE.CylinderGeometry(0.23, 0.26, SEAT_HEIGHT, 12).translate(seat.x, tableY + SEAT_HEIGHT / 2, seat.z)),
    ], this.wood);
    this.put([-0.45, -0.1, 0.35].map((dx, i) => box(0.26, 0.04, 0.2, TABLE.x + dx, tableY + 0.8, TABLE.z + (i - 1) * 0.12, i)), standard(clay(), '#b08a63'));
  }

  private buildWoodpile() {
    const stumpY = heightAt(STUMP.x, STUMP.z);
    const wood: THREE.BufferGeometry[] = [new THREE.CylinderGeometry(0.33, 0.4, 0.5, 14).translate(STUMP.x, stumpY + 0.22, STUMP.z)];
    const log = (x: number, y: number, z: number, length: number) => new THREE.CylinderGeometry(0.11, 0.12, length, 10).rotateX(Math.PI / 2).rotateY(0.5).translate(x, y, z);
    for (let row = 0; row < 4; row++)
      for (let i = 0; i < 7 - row; i++) {
        const along = (i + row / 2) * 0.24;
        wood.push(log(STUMP.x + 1.6 + along * 0.88, stumpY + 0.12 + row * 0.2, STUMP.z + 1.7 - along * 0.48, 1));
      }
    wood.push(new THREE.CylinderGeometry(0.27, 0.32, 5.5, 12).rotateZ(Math.PI / 2).rotateY(1.2).translate(27.4, heightAt(27.4, -12.5) + 0.25, -12.5));
    this.put(wood, this.wood);
  }

  /** A cone of hides over long poles. */
  private buildTent(x: number, z: number, heading: number) {
    const tent = new THREE.Group();
    tent.position.set(x, heightAt(x, z) - 0.05, z);
    tent.rotation.y = heading;
    this.site.add(tent);
    const [radius, height, sides] = [2.15, 3.3, 11];
    const cover = new THREE.CylinderGeometry(0.16, radius, height, sides * 4, 8, true);
    const position = cover.attributes.position;
    for (let i = 0; i < position.count; i++) {
      const y = position.getY(i) + height / 2;
      const angle = Math.atan2(position.getX(i), position.getZ(i));
      // Hides sag a little between the poles.
      const sag = 1 - 0.07 * Math.abs(Math.sin((angle * sides) / 2)) * Math.sin((y / height) * Math.PI) - 0.02 * Math.sin(angle * 5 + y * 3);
      position.setXYZ(i, position.getX(i) * sag, y, position.getZ(i) * sag);
    }
    cover.computeVertexNormals();
    const uv = cover.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * 3, uv.getY(i));
    this.put([cover], this.hide, tent);
    this.put(
      Array.from({ length: sides }, (_, i) => {
        const angle = (i / sides) * Math.PI * 2;
        const foot = at(Math.sin(angle) * radius * 0.99, 0, Math.cos(angle) * radius * 0.99);
        return between(foot, at(-Math.sin(angle) * 0.34, height + 0.6 + 0.2 * Math.sin(i * 4), -Math.cos(angle) * 0.34), 0.045, 0.03);
      }),
      this.wood, tent
    );
    // The opening, with a flap folded to the side.
    const lean = Math.atan2(radius - 0.16, height);
    const door = new THREE.Shape([[-0.5, 0], [0.5, 0], [0.16, 1.65], [-0.16, 1.65]].map(([px, py]) => new THREE.Vector2(px, py)));
    this.put([new THREE.ShapeGeometry(door).rotateX(-lean).translate(0, 0.02, radius + 0.03)], this.dark, tent);
    const flap = new THREE.Shape([[0, 0], [0.62, 0.05], [0.4, 1.3], [0, 1.65]].map(([px, py]) => new THREE.Vector2(px, py)));
    this.put([new THREE.ShapeGeometry(flap).rotateY(-0.5).rotateX(-lean).translate(0.42, 0.03, radius + 0.05)], this.hide, tent);
    this.put(Array.from({ length: 15 }, (_, i) => boulder(0.13 + random() * 0.07, Math.sin(0.45 + i * 0.385) * (radius + 0.06), 0.08, Math.cos(0.45 + i * 0.385) * (radius + 0.06))), this.stone, tent);
    for (const side of [0.75, -0.75]) {
      const reach = radius + 0.75;
      this.put([new THREE.CylinderGeometry(0.2, 0.22, 1, 12).rotateZ(Math.PI / 2).rotateY(side).translate(Math.sin(side) * reach, 0.24, Math.cos(side) * reach)], this.wood, tent);
    }
  }

  /** A frame of branches with a hide stretched in it, or later a half-woven cloth. */
  private buildRack(stretched: THREE.Material) {
    const rack = new THREE.Group();
    rack.position.set(HIDE_RACK.x, heightAt(HIDE_RACK.x, HIDE_RACK.z), HIDE_RACK.z);
    rack.rotation.y = 2.4;
    this.site.add(rack);
    this.put([
      between(at(-0.85, -0.1, 0), at(-0.8, 2, 0), 0.05), between(at(0.85, -0.1, 0), at(0.8, 2, 0), 0.05), between(at(-0.98, 1.85, 0), at(0.98, 1.85, 0), 0.04),
      between(at(-0.95, 0.4, 0), at(0.95, 0.4, 0), 0.035), between(at(-0.82, 1.7, 0), at(-0.7, 0, -0.7), 0.035), between(at(0.82, 1.7, 0), at(0.7, 0, -0.7), 0.035),
    ], this.wood, rack);
    const outline = [[-0.6, 0.5], [-0.3, 0.6], [0.3, 0.55], [0.62, 0.48], [0.52, 1.1], [0.64, 1.72], [0.2, 1.62], [-0.25, 1.68], [-0.62, 1.74], [-0.5, 1.15]];
    this.put([new THREE.ShapeGeometry(new THREE.Shape(outline.map(([px, py]) => new THREE.Vector2(px, py)))).translate(0, 0, 0.03)], stretched, rack);
    stretched.side = THREE.DoubleSide;
  }

  private potAt(x: number, z: number, size: number) {
    const profile = [[0, 0], [0.2, 0], [0.34, 0.2], [0.36, 0.4], [0.24, 0.62], [0.2, 0.7], [0.25, 0.76]].map(([r, y]) => new THREE.Vector2(r * size, y * size));
    return new THREE.LatheGeometry(profile, 20).translate(x, heightAt(x, z), z);
  }

  private buildKiln() {
    const ground = heightAt(KILN.x, KILN.z);
    const dome = new THREE.SphereGeometry(0.95, 24, 14, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 1.15, 1).translate(KILN.x, ground, KILN.z);
    this.put([dome, new THREE.CylinderGeometry(0.16, 0.22, 0.4, 12, 1, true).translate(KILN.x, ground + 1.2, KILN.z)], this.wall);
    const angle = Math.atan2(-KILN.x, -KILN.z);
    this.buildFireMouth(KILN.x + Math.sin(angle) * 0.86, ground + 0.28, KILN.z + Math.cos(angle) * 0.86, angle, 0.33);
    this.pot.side = THREE.DoubleSide;
    this.put([
      this.potAt(KILN.x + 1.2, KILN.z + 0.9, 1), this.potAt(KILN.x + 1.6, KILN.z + 0.4, 0.7), this.potAt(KILN.x + 0.7, KILN.z + 1.35, 0.8),
      this.potAt(-1.9, -4.1, 1), this.potAt(-2.5, -4.3, 0.75), this.potAt(4.6, 4.9, 0.9),
    ], this.pot);
  }

  private buildFurnace() {
    const ground = heightAt(FURNACE.x, FURNACE.z);
    this.put([new THREE.CylinderGeometry(0.36, 0.7, 1.7, 20, 4).translate(FURNACE.x, ground + 0.85, FURNACE.z)], this.wall);
    this.put(Array.from({ length: 12 }, (_, i) => boulder(0.2, FURNACE.x + Math.sin(i * 0.524) * 0.75, ground + 0.12, FURNACE.z + Math.cos(i * 0.524) * 0.75)), this.stone);
    const angle = Math.atan2(-FURNACE.x, -FURNACE.z);
    this.buildFireMouth(FURNACE.x + Math.sin(angle) * 0.6, ground + 0.38, FURNACE.z + Math.cos(angle) * 0.6, angle, 0.22);
    this.put([new THREE.CylinderGeometry(0.27, 0.27, 0.03, 16).translate(FURNACE.x, ground + 1.7, FURNACE.z)], this.dark);
  }

  /** A sooty opening with embers glowing at the bottom. */
  private buildFireMouth(x: number, y: number, z: number, angle: number, size: number) {
    this.put([new THREE.SphereGeometry(size, 20, 12).scale(1, 1.05, 0.35).rotateY(angle).translate(x, y, z)], this.dark);
    const coals = Array.from({ length: 9 }, (_, i) =>
      boulder(size * (0.1 + 0.08 * random()), (i / 8 - 0.5) * size * 1.1, -size * (0.5 + 0.2 * random()), size * 0.34).rotateY(angle).translate(x, y, z)
    );
    this.put(coals, this.embers).castShadow = false;
  }

  private buildCart() {
    const cart = new THREE.Group();
    cart.position.set(CART.x, heightAt(CART.x, CART.z), CART.z);
    cart.rotation.y = 0.75;
    this.site.add(cart);
    const parts: THREE.BufferGeometry[] = [between(at(-0.85, 0.5, 0), at(0.85, 0.5, 0), 0.06)];
    for (const side of [-0.8, 0.8]) parts.push(new THREE.CylinderGeometry(0.5, 0.5, 0.1, 28).rotateZ(Math.PI / 2).translate(side, 0.5, 0), box(0.14, 0.12, 0.8, side, 0.5, 0));
    for (let i = 0; i < 6; i++) parts.push(box(0.2, 0.06, 1.8, -0.55 + i * 0.22, 0.64, 0));
    for (const side of [-0.62, 0.62]) parts.push(box(0.06, 0.34, 1.8, side, 0.84, 0));
    parts.push(box(1.2, 0.34, 0.06, 0, 0.84, -0.88), between(at(-0.4, 0.62, 0.8), at(-0.3, 0.12, 2.6), 0.045), between(at(0.4, 0.62, 0.8), at(0.3, 0.12, 2.6), 0.045));
    this.put(parts, this.wood, cart);
  }

  /** One stone for somebody who died, no two alike. */
  private raiseStone(index: number) {
    const { x, z } = stoneOf(index);
    const stone = boulder(1, 0, 0, 0).scale(0.3 + 0.08 * Math.sin(index * 5), 0.62 + 0.2 * Math.sin(index * 3 + 1), 0.17);
    this.put([stone.rotateZ(0.09 * Math.sin(index * 7)).rotateY(0.25 * Math.sin(index * 4)).translate(x, heightAt(x, z) + 0.3, z)], this.stone);
  }

  private buildLawStone() {
    const ground = heightAt(LAW_STONE.x, LAW_STONE.z);
    const angle = Math.atan2(-LAW_STONE.x, -LAW_STONE.z);
    const slab = new THREE.CylinderGeometry(0.42, 0.55, 2, 9, 5).scale(1, 1, 0.42);
    this.put([slab.translate(0, 1, 0), new THREE.SphereGeometry(0.42, 12, 6, 0, 7, 0, Math.PI / 2).scale(1, 0.7, 0.42).translate(0, 1.99, 0)].map((part) => part.rotateY(angle).translate(LAW_STONE.x, ground, LAW_STONE.z)), this.stone);
    const signs: THREE.BufferGeometry[] = [];
    for (let row = 0; row < 9; row++)
      for (let column = 0; column < 8; column++) {
        if (random() < 0.15) continue;
        signs.push(box(0.03 + random() * 0.03, 0.03 + random() * 0.05, 0.02, -0.28 + column * 0.08, 0.75 + row * 0.13, 0.215 - row * 0.004).rotateY(angle).translate(LAW_STONE.x, ground, LAW_STONE.z));
      }
    this.put(signs, this.dark);
  }

  private buildPen() {
    this.fence(PEN.x, PEN.z, PEN.width, PEN.depth);
  }

  private fence(x: number, z: number, width: number, depth: number) {
    const rails: THREE.BufferGeometry[] = [];
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1], [-1, -1]].map(([sx, sz]) => [x + (sx * width) / 2, z + (sz * depth) / 2]);
    corners.slice(1).forEach(([x2, z2], side) => {
      const [x1, z1] = corners[side];
      const posts = Math.round(Math.hypot(x2 - x1, z2 - z1) / 1.6);
      let previous: THREE.Vector3 | null = null;
      for (let i = 0; i <= posts; i++) {
        const [px, pz] = [x1 + ((x2 - x1) * i) / posts, z1 + ((z2 - z1) * i) / posts];
        const foot = at(px, heightAt(px, pz) - 0.2, pz);
        rails.push(between(foot, foot.clone().add(at(0, 1.35 + random() * 0.15, 0)), 0.055, 0.045));
        if (previous) for (const h of [0.45, 0.8, 1.15]) rails.push(between(previous.clone().setY(previous.y + h), foot.clone().setY(foot.y + h + random() * 0.06), 0.035));
        previous = foot;
      }
    });
    this.put(rails, this.wood);
  }

  private buildFences() {
    const rails: THREE.BufferGeometry[] = [];
    const { x, z, width, depth } = FIELD;
    const [left, right, back, front] = [x - width / 2 - 0.9, x + width / 2 + 0.9, z - depth / 2 - 0.9, z + depth / 2 + 0.9];
    const run = (x1: number, z1: number, x2: number, z2: number) => {
      const posts = Math.round(Math.hypot(x2 - x1, z2 - z1) / 2.1);
      let previous: THREE.Vector3 | null = null;
      for (let i = 0; i <= posts; i++) {
        const px = x1 + ((x2 - x1) * i) / posts;
        const pz = z1 + ((z2 - z1) * i) / posts;
        const foot = at(px, heightAt(px, pz) - 0.2, pz);
        rails.push(between(foot, foot.clone().add(at((random() - 0.5) * 0.12, 1.25 + random() * 0.15, 0)), 0.06, 0.05));
        if (previous) for (const h of [0.6, 1.05]) rails.push(between(previous.clone().setY(previous.y + h + random() * 0.06), foot.clone().setY(foot.y + h + random() * 0.06), 0.04));
        previous = foot;
      }
    };
    // Open on the village side, where the path comes in.
    run(left, back, right, back);
    run(right, back, right, front);
    run(right, front, left, front);
    run(left, front, left, z + 2.6);
    run(left, back, left, z - 5.2);
    this.put(rails, this.wood);
  }

  /** Small fires at the edge, lit when it gets dark. */
  private buildWatchFires() {
    const stones: THREE.BufferGeometry[] = [];
    // Real lights would cost too much for fires nobody sits at.
    const glow = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec2 vUv; void main() { float near = max(0.0, 1.0 - 2.0 * length(vUv - 0.5)); gl_FragColor = vec4(vec3(0.34, 0.13, 0.035) * near * near, 1.0); }`,
    });
    const logs: THREE.BufferGeometry[] = [];
    for (const [x, z] of WATCH_FIRES) {
      const ground = heightAt(x, z);
      for (let i = 0; i < 9; i++) stones.push(boulder(0.13, x + Math.sin(i * 0.7) * 0.48, ground + 0.05, z + Math.cos(i * 0.7) * 0.48));
      for (let i = 0; i < 5; i++) logs.push(between(at(x + Math.sin(i * 1.26) * 0.36, ground + 0.04, z + Math.cos(i * 1.26) * 0.36), at(x, ground + 0.42, z), 0.045, 0.035));
      const fire = new THREE.Group();
      fire.position.set(x, ground, z);
      fire.add(...flames(this.fire.uniforms, 0.62));
      fire.add(new THREE.Mesh(new THREE.CircleGeometry(3.4, 32).rotateX(-Math.PI / 2).translate(0, 0.09, 0), glow));
      this.watchFlames.add(fire);
    }
    this.site.add(this.watchFlames);
    this.put(stones, this.stone);
    this.put(logs, this.wood);
  }

  /** Sharpened posts and thorny branches, with gaps where the paths lead out. */
  private buildThorns() {
    const posts: THREE.BufferGeometry[] = [];
    const twigs: THREE.BufferGeometry[] = [];
    const gates = [...Object.values(PATHS).flat(), { x: 0, z: RING }];
    const steps = 230;
    for (let i = 0; i < steps; i++) {
      const angle = (i / steps) * 2 * Math.PI;
      const reach = RING + 0.5 * Math.sin(angle * 5) + 0.25 * (random() - 0.5);
      const [x, z] = [Math.sin(angle) * reach, Math.cos(angle) * reach];
      const way = Object.values(PATHS).some(([a, b]) => distanceToWay({ x, z }, a, b) < GATE) || gates.some((gate) => Math.hypot(gate.x - x, gate.z - z) < GATE);
      const taken = [STUMP, CART].some((spot) => Math.hypot(spot.x - x, spot.z - z) < 2) || (Math.abs(x - FIELD.x) < FIELD.width / 2 + 1.4 && Math.abs(z - FIELD.z) < FIELD.depth / 2 + 1.4);
      if (way || taken) continue;
      const ground = heightAt(x, z);
      if (i % 2 === 0) {
        const lean = 0.35 + random() * 0.25;
        posts.push(between(at(x, ground - 0.25, z), at(x + Math.sin(angle) * lean, ground + 1.25 + random() * 0.3, z + Math.cos(angle) * lean), 0.055, 0.008));
      }
      for (let k = 0; k < 7; k++) {
        const [turn, up] = [random() * 7, random()];
        const from = at(x + (random() - 0.5) * 0.7, ground + 0.05 + up * 0.7, z + (random() - 0.5) * 0.7);
        twigs.push(between(from, from.clone().add(at(Math.sin(turn) * 0.55, (random() - 0.35) * 0.5, Math.cos(turn) * 0.55)), 0.012, 0.003));
      }
    }
    this.put(posts, this.wood);
    this.put(twigs, this.dark);
  }

  private buildOldTree() {
    const { x, z } = OLD_TREE;
    const ground = heightAt(x, z);
    const parts = [between(at(x, ground - 0.4, z), at(x + 0.1, ground + 2.6, z - 0.1), 0.27, 0.21), between(at(x + 0.1, ground + 2.5, z - 0.1), at(x - 0.35, ground + 6.4, z + 0.3), 0.21, 0.05)];
    const branch = (up: number, turn: number, long: number) => {
      const from = at(x + 0.1 - 0.09 * Math.max(0, up - 2.5), ground + up, z - 0.1 + 0.08 * Math.max(0, up - 2.5));
      const to = from.clone().add(at(Math.sin(turn) * long, long * 0.42, Math.cos(turn) * long));
      parts.push(between(from, to, 0.075, 0.035));
      for (const aside of [-0.7, 0.6]) parts.push(between(to, to.clone().add(at(Math.sin(turn + aside) * long * 0.5, long * 0.35, Math.cos(turn + aside) * long * 0.5)), 0.035, 0.008));
    };
    [[1.5, 0.6, 0.35], [2.0, 3.4, 0.9], [2.7, 1.4, 1.5], [3.3, 4.6, 1.4], [3.9, 2.6, 1.2], [4.6, 0.3, 1], [5.2, 4, 0.7]].forEach(([up, turn, long]) => branch(up, turn, long));
    this.put(parts, this.wood);
  }

  private buildJetty() {
    const z = -6;
    const shore = riverX(z) + SHORE;
    const deck = WATER_LEVEL + 0.42;
    const parts: THREE.BufferGeometry[] = [];
    for (let i = 0; i < 16; i++) parts.push(box(0.2, 0.05, 1.3 + random() * 0.08, shore - 3.4 + i * 0.22, deck, z + 1.6, (random() - 0.5) * 0.04));
    for (const dx of [-3.3, -1.7, -0.2]) for (const dz of [1, 2.2]) parts.push(between(at(shore + dx, deck - 2, z + dz), at(shore + dx, deck + 0.35, z + dz), 0.08));
    this.put(parts, this.wood);
  }

  private scatterRocks() {
    const rocks: THREE.BufferGeometry[] = [];
    for (let i = 0; i < 90; i++) {
      const z = (random() - 0.5) * 120;
      const side = random() < 0.7 ? 1 : -1;
      const x = riverX(z) + side * (6.6 + random() * 2.6);
      const size = 0.12 + random() ** 3 * 0.8;
      if (side > 0 && Math.abs(z - 2) < 13 && size > 0.2) continue;
      rocks.push(boulder(size, x, heightAt(x, z) + size * 0.15, z));
    }
    for (let i = 0; i < 60; i++) {
      const x = (random() - 0.5) * 70;
      const z = -48 - random() * 34;
      const size = 0.3 + random() ** 2 * 2;
      if (Math.abs(x - riverX(z)) > 9) rocks.push(boulder(size, x, heightAt(x, z) + size * 0.1, z));
    }
    this.put(rocks, this.stone);
  }
}

const SPARKS = 46;

/** Sheets of fire that cross each other. */
const flames = (uniforms: { uTime: THREE.IUniform; uDark: THREE.IUniform }, size: number) => {
  const flame = new THREE.ShaderMaterial({
    uniforms,
    transparent: true,
    depthWrite: false,
    side: THREE.DoubleSide,
    blending: THREE.AdditiveBlending,
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: /* glsl */ `
      varying vec2 vUv; uniform float uTime, uDark;
      ${NOISE_GLSL}
      void main() {
        vec2 p = vec2((vUv.x - 0.5) * 2.0, vUv.y);
        p.x += (fbm(vec2(p.x * 2.0, p.y * 2.5 - uTime * 2.2)) - 0.48) * p.y * 1.5;
        float shape = 1.0 - smoothstep(0.0, 0.62 * (1.0 - p.y) + 0.02, abs(p.x));
        float heat = shape * (0.45 + 0.9 * fbm(vec2(p.x * 3.0, p.y * 3.0 - uTime * 3.0))) * smoothstep(0.0, 0.08, p.y) * smoothstep(0.98, 0.55, p.y);
        vec3 color = mix(vec3(1.0, 0.18, 0.02), vec3(1.0, 0.72, 0.25), smoothstep(0.25, 0.85, heat));
        gl_FragColor = vec4(color * heat * mix(0.95, 1.5, uDark), heat);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  return Array.from({ length: 4 }, (_, i) => {
    const sheet = new THREE.Mesh(new THREE.PlaneGeometry(1.15, 1.5).translate(0, 0.78, 0).scale(size, size, size), flame);
    sheet.rotation.y = (i * Math.PI) / 4;
    return sheet;
  });
};

/** Flames, smoke and the light they throw. */
class Fire extends THREE.Group {
  readonly uniforms = { uTime: { value: 0 }, uWind: { value: 0 }, uDark: { value: 0 } };
  private readonly blaze = new THREE.Group();

  constructor() {
    super();
    const ground = heightAt(FIRE.x, FIRE.z);
    this.position.set(FIRE.x, ground, FIRE.z);

    this.blaze.add(...flames(this.uniforms, 1));
    this.add(this.blaze);

    // Smoke drifts from the fire and from the top of every hut.
    const seeds = new Float32Array(SPARKS * (HUTS.length + 1) * 4);
    const origins = new Float32Array(SPARKS * (HUTS.length + 1) * 3);
    [{ ...FIRE, y: ground + 1.1 }, ...HUTS.map((hut) => ({ x: hut.x, z: hut.z, y: heightAt(hut.x, hut.z) + 2.1 + hut.radius * 1.05 }))].forEach((source, s) => {
      for (let i = 0; i < SPARKS; i++) {
        origins.set([source.x - FIRE.x, source.y - ground, source.z - FIRE.z], (s * SPARKS + i) * 3);
        seeds.set([random(), random() - 0.5, random() - 0.5, s ? 0.55 : 1], (s * SPARKS + i) * 4);
      }
    });
    const smoke = new THREE.Points(
      new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(origins, 3)).setAttribute('aSeed', new THREE.BufferAttribute(seeds, 4)),
      new THREE.ShaderMaterial({
        uniforms: this.uniforms,
        transparent: true,
        depthWrite: false,
        vertexShader: /* glsl */ `
          attribute vec4 aSeed; uniform float uTime, uWind; varying float vAlpha;
          void main() {
            float age = fract(uTime * 0.085 + aSeed.x);
            vec3 p = position + vec3(aSeed.y, 0.0, aSeed.z) * (0.25 + age * 1.6);
            p.y += age * 6.5;
            p.xz += vec2(1.0, 0.45) * uWind * age * age * 5.0 + 0.3 * vec2(sin(age * 6.0 + aSeed.x * 20.0), cos(age * 5.0 + aSeed.x * 30.0)) * age;
            vAlpha = smoothstep(0.0, 0.12, age) * (1.0 - age) * 0.06 * aSeed.w;
            vec4 view = modelViewMatrix * vec4(p, 1.0);
            gl_PointSize = (0.5 + age * 2.6) * 620.0 / -view.z;
            gl_Position = projectionMatrix * view;
          }`,
        fragmentShader: /* glsl */ `
          varying float vAlpha; uniform float uDark;
          void main() {
            float d = length(gl_PointCoord - 0.5);
            gl_FragColor = vec4(mix(vec3(0.62), vec3(0.05), uDark), vAlpha * smoothstep(0.5, 0.05, d));
          }`,
      })
    );
    smoke.frustumCulled = false;
    this.add(smoke);
  }

  /** How strong the flames are, from 0 to 1 */
  burn(much: number) {
    this.blaze.visible = much > 0.05;
    this.blaze.scale.setScalar(Math.max(0.05, 0.3 + 0.7 * much));
  }

  update(time: number, darkness: number, wind: number) {
    this.uniforms.uTime.value = time;
    this.uniforms.uWind.value = wind;
    this.uniforms.uDark.value = darkness;
    const flicker = 1 + 0.16 * Math.sin(time * 11) + 0.12 * Math.sin(time * 17.3 + 1) + 0.08 * Math.sin(time * 29);
    return (4 + 40 * darkness) * flicker;
  }
}
