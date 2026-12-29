import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import type { Agent, SimulationState } from '@/services/api';
import { Animals } from './animals';
import { Film } from './film';
import { FIRE, heightAt, HUTS, inWorld, SITES, siteAt } from './layout';
import { Forest, Meadow, wind } from './nature';
import { outgrown, Villager, Wardrobe } from './people';
import { LiveDay, Moment } from './schedule';
import { seasonLook } from './season';
import { Precipitation, Sky, weatherLook } from './sky';
import { moveTo, Terrain } from './terrain';
import { Village } from './village';

export interface Live {
  state: SimulationState;
  day: LiveDay;
  agents: Agent[];
  /** What the people of each village have found out */
  knows: ReadonlySet<string>[];
  /** The hour of the day right now */
  hour: () => number;
}

const OVERVIEW = { eye: new THREE.Vector3(-1.2, 4.2, 15.5), target: new THREE.Vector3(0, 1.3, 0) };
const FLIGHT_SECONDS = 6;
const FLIGHT_HEIGHT = 24;
/** Room the details panel takes on wide screens, so whoever is followed stays in the open part. */
const PANEL_WIDTH = 360;
const WIDE_SCREEN = 760;
const SLOW_FRAME = 1 / 32;
const FAST_FRAME = 1 / 52;
/** Below this sharpness, the costly effects go before the picture gets any blurrier. */
const TOO_BLURRY = 0.8;
/** Seen by the viewer, but not by the mirror of the river, to save time. */
const NOT_MIRRORED = 1;

/** The rendered world. React decides what it shows; it draws and reports clicks. */
export class World {
  private readonly renderer: THREE.WebGLRenderer;
  private readonly film: Film;
  private readonly scene = new THREE.Scene();
  private readonly camera = new THREE.PerspectiveCamera(42, 1, 0.1, 5000);
  private readonly controls: OrbitControls;
  private readonly sky: Sky;
  private readonly environment: THREE.PMREMGenerator;
  private readonly weather = new Precipitation();
  private readonly villagers = new Map<string, Villager>();
  private readonly labels = new Map<string, HTMLDivElement>();
  private readonly labelLayer = document.createElement('div');
  private readonly clock = new THREE.Clock();
  private readonly resize: ResizeObserver;
  private readonly startedAt = performance.now();
  private terrain!: Terrain;
  private meadow!: Meadow;
  private forest!: Forest;
  private readonly villages: Village[] = [];
  /** Lights the village one looks at. A fixed number of lights keeps the materials as they are. */
  private readonly fireLight = new THREE.PointLight('#ff9d55', 0, 26, 1.7);
  private readonly torchLight = new THREE.PointLight('#ff9d55', 0, 14, 1.7);
  /** The village one looks at, and the one closest to the view right now */
  private watched = 0;
  private stage = 0;
  private journey: { eye: THREE.Vector3; target: THREE.Vector3; passed: number } | null = null;
  private wardrobe!: Wardrobe;
  private animals!: Animals;
  private readonly fire = new THREE.Vector3(FIRE.x, heightAt(FIRE.x, FIRE.z) + 0.7, FIRE.z);
  private live: Live | null = null;
  private selected: string | null = null;
  private surroundings = '';
  private readonly glow = new THREE.Vector3();
  private progress = '';
  private reflectedHour = -1;
  private reflections: THREE.WebGLRenderTarget | null = null;
  private frameTime = 1 / 60;
  private sharpness = Math.min(window.devicePixelRatio, 2);
  private sinceTuned = 0;
  private aside = 0;
  private frames = 0;
  private flight = 0;
  private pressed = { x: 0, y: 0 };

  constructor(private readonly container: HTMLElement, private readonly onSelect: (name: string | null) => void) {
    this.renderer = new THREE.WebGLRenderer({ powerPreference: 'high-performance' });
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.4;
    this.renderer.setPixelRatio(this.sharpness);
    this.film = new Film(this.renderer);
    container.append(this.renderer.domElement, this.labelLayer);
    this.labelLayer.className = 'world-labels';
    this.environment = new THREE.PMREMGenerator(this.renderer);

    this.camera.position.copy(OVERVIEW.eye);
    this.camera.layers.enable(NOT_MIRRORED);
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.06, minDistance: 1.6, maxDistance: 75, maxPolarAngle: 1.53, screenSpacePanning: false });
    this.controls.target.copy(OVERVIEW.target);
    this.controls.addEventListener('start', () => {
      this.flight = 0;
      this.journey = null;
    });

    this.sky = new Sky(this.scene);
    this.scene.add(this.weather);
    const canvas = this.renderer.domElement;
    canvas.addEventListener('pointerdown', (event) => (this.pressed = { x: event.clientX, y: event.clientY }));
    canvas.addEventListener('pointerup', (event) => {
      if (Math.hypot(event.clientX - this.pressed.x, event.clientY - this.pressed.y) < 5) this.pick(event);
    });
    this.resize = new ResizeObserver(() => this.fit());
    this.resize.observe(container);
    this.fit();
  }

  /** Builds the landscape. Nothing is drawn before this is done. */
  async load() {
    const loader = new GLTFLoader();
    const nature = `${import.meta.env.BASE_URL}world/nature/`;
    const texture = async (file: string, isColor = true) => {
      const loaded = await new THREE.TextureLoader().loadAsync(nature + file);
      loaded.wrapS = loaded.wrapT = THREE.RepeatWrapping;
      loaded.anisotropy = 8;
      if (isColor) loaded.colorSpace = THREE.SRGBColorSpace;
      return loaded;
    };
    const [grass, dirt, dirtNormal, blades, ...flowers] = await Promise.all([
      texture('grass.jpg'), texture('dirt_color.jpg'), texture('dirt_normal.jpg', false),
      ...['grass', 'flower_white', 'flower_blue', 'flower_yellow'].map((name) => loader.loadAsync(`${nature}${name}.glb`)),
    ] as const);
    this.wardrobe = new Wardrobe(loader);
    this.animals = new Animals(loader);
    this.terrain = new Terrain({ grass, dirt, dirtNormal });
    this.meadow = new Meadow(blades, flowers);
    this.forest = new Forest(this.renderer);
    for (const small of [this.meadow, this.weather]) small.traverse((object) => object.layers.set(NOT_MIRRORED));
    this.scene.add(this.terrain, this.meadow, this.forest, this.fireLight, this.torchLight, this.animals);
    this.setStage(0);
  }

  start() {
    this.renderer.setAnimationLoop(() => this.frame());
  }

  /** Resolves once everyone has a body. */
  async show(live: Live) {
    this.live = live;
    this.advance(live);
    for (const name of this.villagers.keys()) if (!live.agents.some((agent) => agent.name === name)) this.remove(name);
    await Promise.all(
      live.agents.map(async (agent) => {
        const current = this.villagers.get(agent.name);
        if (current && !outgrown(current.agent, agent)) return current.wear(agent, this.weatherFor(agent));
        const appearance = await this.wardrobe.dress(agent);
        if (this.villagers.get(agent.name) !== current) return;
        if (current) this.remove(agent.name);
        const villager = new Villager(agent, appearance);
        villager.wear(agent, this.weatherFor(agent));
        this.villagers.set(agent.name, villager);
        this.scene.add(villager);
      })
    );
  }

  /** Follows someone, or returns to the view over a village. */
  select(name: string | null, village: number) {
    if (name === this.selected && village === this.watched) return;
    const target = this.controls.target;
    if (village !== siteAt(target.z)) this.journey = { eye: this.camera.position.clone(), target: target.clone(), passed: 0 };
    this.selected = name;
    this.watched = village;
    this.flight = 1;
  }

  private knownTo(agent: Agent) {
    return this.live?.knows[agent.guestOf ?? agent.village] ?? new Set<string>();
  }

  private weatherFor(agent: Agent) {
    const { season, weather } = this.live!.state;
    const cold = season === 'winter' || ['snowy', 'icy', 'cold'].includes(weather) ? 1 : season === 'autumn' ? 0.55 : season === 'spring' ? 0.25 : 0;
    return { woven: this.knownTo(agent).has('weaving'), cold };
  }

  /** Brings the meadow, the full trees and the firelight to the village closest to the view. */
  private setStage(site: number) {
    this.stage = site;
    moveTo(this.meadow, site);
    this.forest.lookFrom(site);
    this.fire.z = SITES[site].z;
    this.fireLight.position.copy(this.fire).y += 0.4;
    this.showField();
  }

  private showField() {
    const farmed = this.live?.knows[this.stage]?.has('farming') ?? false;
    this.terrain.setField(farmed);
    this.meadow.setField(farmed);
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    this.resize.disconnect();
    this.controls.dispose();
    this.environment.dispose();
    this.film.dispose();
    this.terrain?.dispose();
    this.renderer.dispose();
    this.renderer.domElement.remove();
    this.labelLayer.remove();
  }

  private frame() {
    const delta = Math.min(this.clock.getDelta(), 0.1);
    const live = this.live;
    if (!live) return;
    const time = (performance.now() - this.startedAt) / 1000;
    const hour = live.hour();
    const weather = live.day.weatherAt(hour) ?? live.state.weather;
    this.dressForSeason(live, weather);
    const falling = weatherLook(weather);
    wind.uTime.value = time;
    wind.uWind.value = this.sky.wind;

    const moments = new Map<string, Moment>();
    for (const name of this.villagers.keys()) {
      const moment = live.day.at(name, hour);
      if (moment) moments.set(name, moment);
    }
    const speakers = new Map<string, string>();
    for (const talk of live.day.talks) {
      const line = talk.lines[LiveDay.lineAt(talk, hour)];
      if (line) speakers.set(line.speaker, line.text);
    }
    for (const { speaker, text } of live.day.callsAt(hour)) speakers.set(speaker, text);
    for (const [name, villager] of this.villagers) {
      const moment = moments.get(name);
      if (!moment) {
        villager.visible = false;
        continue;
      }
      const speaking = speakers.has(name) && moment.talk !== null;
      villager.update(moment, time, delta, speaking, this.attentionOf(name, moment, speakers), live.knows[moment.village] ?? new Set(), villager.position.distanceTo(this.camera.position), {
        rain: Math.max(falling.rain ?? 0, 0.6 * (falling.snow ?? 0)), wind: this.sky.wind, heat: hour > 9 && hour < 19 ? falling.heat ?? 0 : 0,
        chill: Math.max(falling.chill ?? 0, live.state.season === 'winter' ? 0.4 : 0), wet: live.day.wetnessOf(name, hour),
      });
    }
    this.stirAnimals(live, hour, time, delta);

    this.moveCamera(delta);
    const stage = siteAt(this.controls.target.z);
    if (stage !== this.stage) this.setStage(stage);
    this.sky.update(hour, weather, time, delta, this.controls.target);
    this.weather.update(weather, this.sky.wind, time, delta, this.camera.position, this.sky.horizon);
    this.terrain.update(time, delta, this.sky, this.camera);
    this.villages.forEach((village, site) => {
      const ruins = live.day.ruinsAt(site, hour);
      village.setRuins(ruins);
      village.setDyke(live.day.dykeAt(site, hour));
      const supper = live.day.supperAt(site, hour);
      const glow = village.update(time, this.sky.darkness, this.sky.wind, falling.rain ?? 0, supper);
      if (site !== this.stage) return;
      this.fireLight.intensity = glow;
      village.hearthAt(supper, this.fireLight.position);
      const burning = ruins.find((ruin) => ruin.burning);
      if (burning) {
        const home = inWorld(site, HUTS[burning.home]);
        this.fireLight.position.set(home.x, heightAt(home.x, home.z) + 2.6, home.z);
        this.fireLight.intensity = 60 + 14 * Math.sin(time * 9) + 9 * Math.sin(time * 21);
      }
      this.glow.copy(this.fireLight.position);
    });
    if (!this.villages[this.stage]) this.fireLight.intensity = 0;
    const watcher = [...moments].find(([, { tool }]) => tool === 'torch');
    this.torchLight.intensity = watcher ? 13 + 2 * Math.sin(time * 13) + 1 * Math.sin(time * 23) : 0;
    if (watcher) {
      // A little away from the hand, which would burn white otherwise.
      const { position, rotation } = this.villagers.get(watcher[0])!;
      this.torchLight.position.set(position.x + 0.9 * Math.sin(rotation.y), position.y + 2.5, position.z + 0.9 * Math.cos(rotation.y));
    }
    if (Math.abs(hour - this.reflectedHour) > 0.35) this.reflect(hour);
    // Shadows move slowly enough to redraw them every other frame.
    this.renderer.shadowMap.needsUpdate = this.frames++ % 2 === 0;
    this.film.shoot(this.scene, this.camera, { ...this.sky.air, fire: this.glow, fireGlow: this.fireLight.intensity ? 0.03 * this.sky.darkness : 0 }, time);
    this.writeLabels(speakers, moments);
    this.tune(delta);
  }

  /** People look at whoever is talking to them. */
  private attentionOf(name: string, moment: Moment, speakers: Map<string, string>) {
    const { watches } = moment;
    if (watches) return 'beast' in watches ? this.animals.headOf(watches.beast) : this.villagers.get(watches.person)?.position ?? null;
    if (!moment.talk) return null;
    const others = moment.talk.participants.filter((other) => other !== name);
    const speaker = others.find((other) => speakers.has(other)) ?? (moment.doing !== 'campfire' ? others[0] : undefined);
    const villager = speaker && this.villagers.get(speaker);
    return villager ? villager.body.bones.head.getWorldPosition(new THREE.Vector3()) : null;
  }

  private stirAnimals({ day, state, knows }: Live, hour: number, time: number, delta: number) {
    const village = state.villages[this.stage];
    this.animals.update(day.beastsAt(hour), {
      village, site: this.stage, herds: Boolean(village && !village.abandoned && knows[this.stage]?.has('herding')),
      owners: new Map([...this.villagers].map(([name, { position, visible, rotation }]) => [name, { position, visible, heading: rotation.y }])),
    }, hour, time, delta, this.camera.position);
  }

  /** Shows what people have found out and built so far, and where they live. */
  private advance({ state, knows }: Live) {
    const progress = JSON.stringify(state.villages.map(({ id, civilisation, abandoned, stones, institutions, precautions, roof, known }) => [
      id, Boolean(roof), known.map(({ way }) => way), civilisation.homes, [...knows[id]], abandoned, institutions.some(({ kind }) => kind === 'stones') ? Math.max(1, stones) : 0, precautions.map(({ kind }) => kind),
    ]));
    if (progress === this.progress) return;
    this.progress = progress;
    for (const { id, civilisation, abandoned, stones, institutions, precautions, roof, known } of state.villages) {
      if (!this.villages[id]) {
        this.villages[id] = new Village(id);
        this.scene.add(this.villages[id]);
        this.terrain.settle(id);
        this.surroundings = '';
      }
      const remembered = institutions.some(({ kind }) => kind === 'stones');
      const does = (what: string) => precautions.some(({ kind }) => kind === what);
      this.villages[id].show({
        knows: knows[id], homes: civilisation.homes, abandoned, stones: remembered ? Math.max(1, stones) : 0, nightFires: does('fires'), fence: does('fence'),
        roof: Boolean(roof), dyke: known.some(({ way }) => way === 'dyke'),
      });
    }
    // Another world may have fewer villages.
    this.villages.forEach((village, id) => (village.visible = id < state.villages.length));
    this.showField();
  }

  private dressForSeason({ state, day: { day } }: Live, now: string) {
    const { season } = state;
    // Snow stays on the ground when it stops falling.
    const weather = state.weather === 'icy' || (state.weather === 'snowy' && now === 'cold' && this.surroundings.includes('snowy')) ? state.weather : now;
    const surroundings = `${season} ${weather} ${day.river} ${day.dry}`;
    if (surroundings === this.surroundings) return;
    this.surroundings = surroundings;
    const look = seasonLook(season, weather, day.dry);
    this.terrain.setSeason(look, weatherLook(weather).rain ?? 0, weather === 'icy', day.river);
    this.meadow.setSeason(look);
    this.forest.setSeason(look);
    this.villages.forEach((village) => village.setSnow(look.snow));
    this.reflectedHour = -1;
  }

  private reflect(hour: number) {
    this.reflectedHour = hour;
    this.reflections?.dispose();
    this.reflections = this.sky.environment(this.renderer, this.environment);
    this.scene.environment = this.reflections.texture;
    this.scene.environmentIntensity = 0.55;
  }

  private moveCamera(delta: number) {
    const { target } = this.controls;
    const followed = this.selected ? this.villagers.get(this.selected) : null;
    const goal = new THREE.Vector3();
    if (followed?.visible) {
      goal.copy(followed.position);
      goal.y += followed.body.headHeight * followed.scale.y * 0.82;
    } else {
      goal.copy(OVERVIEW.target).setZ(SITES[this.watched].z);
    }
    const { clientWidth, clientHeight } = this.container;
    const aside = this.selected && clientWidth > WIDE_SCREEN ? PANEL_WIDTH / 2 : 0;
    if (Math.abs(aside - this.aside) > 0.5) {
      this.aside += (aside - this.aside) * (1 - Math.exp(-delta * 3));
      this.camera.setViewOffset(clientWidth, clientHeight, this.aside, 0, clientWidth, clientHeight);
    }
    if (this.journey) {
      this.fly(goal, followed?.visible ? 5.2 : null, delta);
      return;
    }
    if (followed?.visible || this.flight > 0) {
      const step = goal.sub(target).multiplyScalar(1 - Math.exp(-delta * 3.2));
      target.add(step);
      this.camera.position.add(step);
    }
    if (this.flight > 0) {
      const offset = this.camera.position.clone().sub(target);
      const wanted = followed?.visible ? 5.2 : OVERVIEW.eye.distanceTo(OVERVIEW.target);
      const shape = new THREE.Spherical().setFromVector3(offset);
      const ease = 1 - Math.exp(-delta * 2.4);
      shape.radius += (wanted - shape.radius) * ease;
      shape.phi += ((followed?.visible ? 1.4 : 1.37) - shape.phi) * ease;
      this.camera.position.copy(target).add(offset.setFromSpherical(shape));
      this.flight = Math.max(0, this.flight - delta / 3.5);
    }
    if (!followed?.visible) {
      const middle = SITES[this.watched].z;
      target.x = THREE.MathUtils.clamp(target.x, -70, 70);
      target.z = THREE.MathUtils.clamp(target.z, middle - 70, middle + 70);
    }
    this.controls.update();
    this.stayAboveGround();
  }

  /** From one village to another, over the trees. */
  private fly(goal: THREE.Vector3, closeUp: number | null, delta: number) {
    const journey = this.journey!;
    journey.passed = Math.min(1, journey.passed + delta / FLIGHT_SECONDS);
    const eased = THREE.MathUtils.smootherstep(journey.passed, 0, 1);
    const overview = inWorld(this.watched, OVERVIEW.eye);
    const eye = closeUp
      ? new THREE.Vector3(goal.x, goal.y + 0.9, goal.z + SITES[this.watched].side * closeUp)
      : new THREE.Vector3(overview.x, OVERVIEW.eye.y, overview.z);
    this.camera.position.lerpVectors(journey.eye, eye, eased).y += FLIGHT_HEIGHT * Math.sin(Math.PI * eased);
    this.controls.target.lerpVectors(journey.target, goal, THREE.MathUtils.smootherstep(Math.min(1, journey.passed * 1.35), 0, 1));
    this.camera.lookAt(this.controls.target);
    this.stayAboveGround();
    if (journey.passed === 1) this.journey = null;
    this.flight = 0;
  }

  private stayAboveGround() {
    const floor = heightAt(this.camera.position.x, this.camera.position.z) + 0.45;
    if (this.camera.position.y < floor) this.camera.position.y = floor;
  }

  private pick(event: PointerEvent) {
    const area = this.renderer.domElement.getBoundingClientRect();
    const point = new THREE.Vector2(((event.clientX - area.left) / area.width) * 2 - 1, 1 - ((event.clientY - area.top) / area.height) * 2);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(point, this.camera);
    const shapes = [...this.villagers.values()].filter((villager) => villager.visible).map((villager) => villager.hitbox);
    this.onSelect(ray.intersectObjects(shapes, false)[0]?.object.name ?? null);
  }

  private writeLabels(speakers: Map<string, string>, moments: Map<string, Moment>) {
    const { clientWidth, clientHeight } = this.container;
    const point = new THREE.Vector3();
    for (const [name, villager] of this.villagers) {
      let label = this.labels.get(name);
      if (!label) {
        label = document.createElement('div');
        label.className = 'world-label';
        label.append(document.createElement('p'), document.createElement('span'));
        label.lastElementChild!.textContent = name;
        this.labelLayer.append(label);
        this.labels.set(name, label);
      }
      const away = villager.top(point).distanceTo(this.camera.position);
      point.project(this.camera);
      const shown = villager.visible && point.z < 1 && Math.abs(point.x) < 1.1 && Math.abs(point.y) < 1.1 && away < 60;
      label.style.display = shown ? '' : 'none';
      if (!shown) continue;
      const x = ((point.x + 1) / 2) * clientWidth;
      const y = ((1 - point.y) / 2) * clientHeight;
      label.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) translate(-50%, -100%)`;
      label.style.zIndex = String(1000 - Math.round(away * 10));
      const moment = moments.get(name);
      const words = moment && (moment.talk || moment.progress !== undefined) ? speakers.get(name) ?? '' : '';
      const bubble = label.firstElementChild as HTMLParagraphElement;
      if (bubble.textContent !== words) bubble.textContent = words;
      label.classList.toggle('is-selected', name === this.selected);
      label.classList.toggle('is-far', away > 32);
    }
  }

  private remove(name: string) {
    const villager = this.villagers.get(name)!;
    this.scene.remove(villager);
    villager.dispose();
    this.villagers.delete(name);
    this.labels.get(name)?.remove();
    this.labels.delete(name);
  }

  private fit() {
    const { clientWidth, clientHeight } = this.container;
    if (!clientWidth || !clientHeight) return;
    this.camera.aspect = clientWidth / clientHeight;
    this.camera.setViewOffset(clientWidth, clientHeight, this.aside, 0, clientWidth, clientHeight);
    this.renderer.setSize(clientWidth, clientHeight);
    this.film.fit();
  }

  /** Trades sharpness for smooth motion on slower computers. */
  private tune(delta: number) {
    this.frameTime += (delta - this.frameTime) * 0.05;
    this.sinceTuned += delta;
    if (this.sinceTuned < 2) return;
    const best = Math.min(window.devicePixelRatio, 2);
    const wanted = this.frameTime > SLOW_FRAME ? this.sharpness * 0.8 : this.frameTime < FAST_FRAME ? this.sharpness * 1.1 : this.sharpness;
    this.sinceTuned = 0;
    if (wanted < TOO_BLURRY && this.film.rich) {
      this.film.rich = this.terrain.mirrors = false;
      return;
    }
    const next = Math.min(best, Math.max(0.6, wanted));
    if (Math.abs(next - this.sharpness) < 0.05) return;
    this.sharpness = next;
    this.renderer.setPixelRatio(next);
    this.film.fit();
  }
}
