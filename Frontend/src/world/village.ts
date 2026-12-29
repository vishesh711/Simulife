import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { BENCH, FIELD, FIRE, FIRE_SEATS, heightAt, HUTS, riverX, SEAT_HEIGHT, SHORE, STUMP, TABLE, WATER_LEVEL, WELL, WORK_SPOTS } from './layout';
import { seededRandom } from './noise';
import { NOISE_GLSL } from './terrain';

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

/** Homes, fire, well, workplaces and fences. */
export class Village extends THREE.Group {
  private readonly fire: Fire;
  private readonly windows = new THREE.MeshStandardMaterial({ color: '#2a1c10', emissive: '#ffa54a', emissiveIntensity: 0, roughness: 1 });
  private readonly thatch = standard(straw(), '#e6d6b4', 3);
  private readonly wood = standard(timber(), '#ffffff', 2);
  private readonly wall = standard(clay(), '#f3e7d2', 1.5);
  private readonly stone = standard(clay(), '#7f8288', 2);
  private readonly dark = new THREE.MeshStandardMaterial({ color: '#120c07', roughness: 1 });

  constructor() {
    super();
    this.fire = new Fire();
    this.add(this.fire);
    HUTS.forEach((hut) => this.buildHut(hut.x, hut.z, hut.heading, hut.radius));
    this.buildFireplace();
    this.buildWell();
    this.buildWorkplaces();
    this.buildFences();
    this.buildJetty();
    this.scatterRocks();
  }

  update(time: number, darkness: number, wind: number) {
    this.fire.update(time, darkness, wind);
    this.windows.emissiveIntensity = darkness * (1.5 + 0.2 * Math.sin(time * 7) * Math.sin(time * 3.1));
  }

  setSnow(snow: number) {
    this.thatch.color.set('#e6d6b4').lerp(new THREE.Color('#ffffff'), snow * 0.5);
    this.thatch.map = snow > 0.9 ? null : (this.thatch.bumpMap as THREE.Texture);
    this.thatch.needsUpdate = true;
  }

  private put(parts: THREE.BufferGeometry[], material: THREE.Material, parent: THREE.Object3D = this) {
    const mesh = new THREE.Mesh(mergeGeometries(parts.map((part) => (part.index ? part.toNonIndexed() : part))), material);
    mesh.castShadow = mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  private buildHut(x: number, z: number, heading: number, radius: number) {
    const hut = new THREE.Group();
    hut.position.set(x, heightAt(x, z) - 0.1, z);
    hut.rotation.y = heading;
    this.add(hut);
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
    this.add(well);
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

  private buildWorkplaces() {
    const bench = (x: number, z: number, y = heightAt(x, z)) => [
      box(1.9, 0.09, 0.75, x, y + 0.86, z),
      ...[[-0.8, -0.28], [0.8, -0.28], [-0.8, 0.28], [0.8, 0.28]].map(([dx, dz]) => box(0.1, 0.84, 0.1, x + dx, y + 0.42, z + dz)),
    ];
    const benchY = heightAt(BENCH.x, BENCH.z) + 0.93;
    this.put([
      ...bench(BENCH.x, BENCH.z), between(at(BENCH.x - 0.7, benchY, BENCH.z + 0.1), at(BENCH.x + 0.1, benchY, BENCH.z - 0.1), 0.03),
      box(0.35, 0.12, 0.2, BENCH.x + 0.5, benchY + 0.03, BENCH.z + 0.1, 0.5), box(0.7, 0.05, 0.12, BENCH.x + 0.2, benchY, BENCH.z - 0.2, 0.2),
    ], this.wood);

    const tableY = heightAt(TABLE.x, TABLE.z);
    this.put([
      box(1.5, 0.08, 0.8, TABLE.x, tableY + 0.74, TABLE.z), box(0.12, 0.72, 0.6, TABLE.x - 0.6, tableY + 0.36, TABLE.z), box(0.12, 0.72, 0.6, TABLE.x + 0.6, tableY + 0.36, TABLE.z),
      ...WORK_SPOTS.study.map((seat) => new THREE.CylinderGeometry(0.23, 0.26, SEAT_HEIGHT, 12).translate(seat.x, tableY + SEAT_HEIGHT / 2, seat.z)),
    ], this.wood);
    this.put([-0.45, -0.1, 0.35].map((dx, i) => box(0.3, 0.012 + i * 0.012, 0.22, TABLE.x + dx, tableY + 0.79, TABLE.z + (i - 1) * 0.12, i)), standard(null, '#a8946a'));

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
      const z = -48 - random() * 45;
      const size = 0.3 + random() ** 2 * 2;
      if (Math.abs(x - riverX(z)) > 9) rocks.push(boulder(size, x, heightAt(x, z) + size * 0.1, z));
    }
    this.put(rocks, this.stone);
  }
}

const SPARKS = 46;

/** Flames, smoke and the light they throw. */
class Fire extends THREE.Group {
  private readonly light = new THREE.PointLight('#ff8a3a', 0, 26, 1.7);
  private readonly uniforms = { uTime: { value: 0 }, uWind: { value: 0 }, uDark: { value: 0 } };

  constructor() {
    super();
    const ground = heightAt(FIRE.x, FIRE.z);
    this.position.set(FIRE.x, ground, FIRE.z);
    this.light.position.y = 1.1;
    this.add(this.light);

    const flame = new THREE.ShaderMaterial({
      uniforms: this.uniforms,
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
          float heat = shape * (0.45 + 0.9 * fbm(vec2(p.x * 3.0, p.y * 3.0 - uTime * 3.0))) * smoothstep(0.0, 0.08, p.y);
          vec3 color = mix(vec3(1.0, 0.18, 0.02), vec3(1.0, 0.72, 0.25), smoothstep(0.25, 0.85, heat));
          gl_FragColor = vec4(color * heat * mix(0.95, 1.5, uDark), heat);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }`,
    });
    for (let i = 0; i < 4; i++) {
      const sheet = new THREE.Mesh(new THREE.PlaneGeometry(1.15, 1.5).translate(0, 0.78, 0), flame);
      sheet.rotation.y = (i * Math.PI) / 4;
      this.add(sheet);
    }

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
            vAlpha = smoothstep(0.0, 0.12, age) * (1.0 - age) * 0.13 * aSeed.w;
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

  update(time: number, darkness: number, wind: number) {
    this.uniforms.uTime.value = time;
    this.uniforms.uWind.value = wind;
    this.uniforms.uDark.value = darkness;
    const flicker = 1 + 0.16 * Math.sin(time * 11) + 0.12 * Math.sin(time * 17.3 + 1) + 0.08 * Math.sin(time * 29);
    this.light.intensity = (4 + 40 * darkness) * flicker;
  }
}
