import * as THREE from 'three';
import { clamp, lerp, smoothstep } from './noise';
import { sunlight } from './sunlight';
import { NOISE_GLSL } from './terrain';

const color = (hex: string) => new THREE.Color(hex);
const PALETTE = {
  day: { top: color('#2a66b0'), horizon: color('#b9d3e6'), light: color('#fff3e0'), glow: color('#fff2d8') },
  dusk: { top: color('#2f4a7c'), horizon: color('#e2ad88'), light: color('#ffb070'), glow: color('#ff9c50') },
  night: { top: color('#040814'), horizon: color('#1b2945'), light: color('#8fa8d8'), glow: color('#1c2a48') },
};

/** How much of the sky is covered, how hard the wind blows and what falls, for each weather the engine knows. */
const WEATHER: Record<string, { clouds: number; wind: number; rain?: number; snow?: number; fog?: number; heat?: number; chill?: number }> = {
  clear: { clouds: 0.25, wind: 0.5 },
  sunny: { clouds: 0.12, wind: 0.4 },
  hot: { clouds: 0.1, wind: 0.25, heat: 1 },
  cool: { clouds: 0.45, wind: 0.8, chill: 0.15 },
  cold: { clouds: 0.55, wind: 0.8, chill: 0.6 },
  windy: { clouds: 0.5, wind: 1.8 },
  cloudy: { clouds: 0.8, wind: 0.7 },
  rainy: { clouds: 0.95, wind: 0.9, rain: 0.7, chill: 0.3 },
  foggy: { clouds: 0.75, wind: 0.2, fog: 1, chill: 0.2 },
  stormy: { clouds: 1, wind: 2.2, rain: 1, chill: 0.4 },
  snowy: { clouds: 0.92, wind: 0.6, snow: 1, chill: 0.8 },
  icy: { clouds: 0.6, wind: 0.6, snow: 0.15, chill: 0.9 },
};
export const weatherLook = (weather: string) => WEATHER[weather] ?? WEATHER.clear;

const SUNRISE = 5.8;
const SUNSET = 20.4;

/** The dome of the sky, the sun or moon that lights the scene, and the air between. */
export class Sky {
  readonly sun = new THREE.DirectionalLight('#ffffff', 3);
  readonly fog = new THREE.FogExp2('#b9d3e6', 0.0016);
  readonly sunDirection = new THREE.Vector3(0, 1, 0);
  readonly horizon = new THREE.Color();
  readonly reflection = new THREE.Color();
  /** What hangs in the air between the viewer and the land */
  readonly air = { sunDirection: this.sunDirection, beams: new THREE.Color(), mist: 0, mistColor: new THREE.Color() };
  wind = 0.5;
  /** 1 at night, 0 by day */
  darkness = 0;

  private readonly ambient = new THREE.HemisphereLight('#ffffff', '#5b4f3d', 1);
  private readonly dome: THREE.Mesh<THREE.SphereGeometry, THREE.ShaderMaterial>;
  private clouds = 0.25;
  private haze = 0;
  private flash = 0;

  constructor(scene: THREE.Scene) {
    this.dome = new THREE.Mesh(
      new THREE.SphereGeometry(2000, 48, 24),
      new THREE.ShaderMaterial({
        side: THREE.BackSide,
        depthWrite: false,
        fog: false,
        uniforms: {
          uTime: { value: 0 },
          uTop: { value: new THREE.Color() },
          uHorizon: { value: new THREE.Color() },
          uGlow: { value: new THREE.Color() },
          uSun: { value: new THREE.Vector3() },
          uMoon: { value: new THREE.Vector3() },
          uClouds: { value: 0.25 },
          uNight: { value: 0 },
        },
        vertexShader: `varying vec3 vRay;
          void main() { vRay = position; vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = p.xyww; }`,
        fragmentShader: /* glsl */ `
          varying vec3 vRay;
          uniform float uTime, uClouds, uNight; uniform vec3 uTop, uHorizon, uGlow, uSun, uMoon;
          ${NOISE_GLSL}
          void main() {
            vec3 ray = normalize(vRay);
            float up = max(ray.y, 0.0);
            vec3 sky = mix(uHorizon, uTop, 1.0 - pow(1.0 - up, 3.2));
            float toSun = max(dot(ray, uSun), 0.0);
            sky += uGlow * (pow(toSun, 6.0) * 0.18 + pow(toSun, 48.0) * 0.35) * (1.0 - uClouds * 0.8);
            sky += uGlow * smoothstep(0.99955, 0.9998, toSun) * 12.0 * (1.0 - uClouds * 0.9);

            vec2 cell = ray.xz / (up + 0.25) * 160.0;
            float star = step(0.9965, hash21(floor(cell))) * smoothstep(0.35, 0.0, length(fract(cell) - 0.5));
            sky += star * uNight * smoothstep(0.02, 0.3, up) * 0.9;
            float toMoon = dot(ray, uMoon);
            sky += vec3(0.85, 0.9, 1.0) * uNight * (smoothstep(0.99975, 0.99985, toMoon) * 1.4 + pow(max(toMoon, 0.0), 400.0) * 0.25);

            if (ray.y > 0.0) {
              vec2 p = ray.xz / (ray.y + 0.12) * 1.1 + uTime * vec2(0.004, 0.0015);
              float thick = fbm(p + 0.6 * fbm(p * 1.7));
              float cover = smoothstep(0.72 - uClouds * 0.55, 1.0 - uClouds * 0.45, thick);
              float shade = fbm(p + uSun.xz * 0.12);
              vec3 lit = mix(uHorizon * 1.08 + uGlow * 0.18, uHorizon * 0.55, smoothstep(0.35, 0.75, shade) * (0.4 + 0.6 * uClouds));
              sky = mix(sky, lit, cover * smoothstep(0.0, 0.14, ray.y) * 0.94);
            }
            gl_FragColor = vec4(sky, 1.0);
            #include <tonemapping_fragment>
            #include <colorspace_fragment>
          }`,
      })
    );
    this.dome.frustumCulled = false;
    this.dome.renderOrder = -1;
    this.sun.castShadow = true;
    this.sun.shadow.mapSize.set(2048, 2048);
    this.sun.shadow.bias = -0.0004;
    this.sun.shadow.normalBias = 0.03;
    this.sun.shadow.radius = 4;
    Object.assign(this.sun.shadow.camera, { near: 1, far: 220, left: -42, right: 42, top: 42, bottom: -42 });
    scene.fog = this.fog;
    scene.add(this.dome, this.ambient, this.sun, this.sun.target);
  }

  update(hour: number, weather: string, time: number, delta: number, focus: THREE.Vector3) {
    const look = weatherLook(weather);
    const ease = 1 - Math.exp(-delta * 0.8);
    this.clouds = lerp(this.clouds, look.clouds, ease);
    this.wind = lerp(this.wind, look.wind, ease);
    this.haze = lerp(this.haze, look.fog ?? 0, ease * 0.6);

    const clock = hour % 24;
    const arc = ((clock - SUNRISE) / (SUNSET - SUNRISE)) * Math.PI;
    const elevation = Math.sin(clamp(arc, -0.6, Math.PI + 0.6)) * 0.95;
    this.sunDirection.set(Math.cos(arc), elevation, 0.55).normalize();
    const moon = new THREE.Vector3(-0.45, 0.62, -0.5).normalize();

    const day = smoothstep(0.05, 0.36, elevation);
    const night = 1 - smoothstep(-0.18, 0.06, elevation);
    this.darkness = night;
    const mix = (key: 'top' | 'horizon' | 'light' | 'glow', out: THREE.Color) =>
      out.copy(PALETTE.dusk[key]).lerp(PALETTE.day[key], day).lerp(PALETTE.night[key], night);

    const { uniforms } = this.dome.material;
    const grey = smoothstep(0.55, 1, this.clouds);
    const overcast = new THREE.Color('#8d979f').multiplyScalar(lerp(0.75, 0.045, night)).multiplyScalar(0.6 + 0.4 * day);
    mix('top', uniforms.uTop.value).lerp(overcast.clone().multiplyScalar(0.7), grey * 0.85);
    mix('horizon', this.horizon).lerp(overcast, grey * 0.85);
    // In fog the sky looks the same as the land.
    this.horizon.lerp(overcast.clone().multiplyScalar(1.15), 0.7 * this.haze);
    (uniforms.uTop.value as THREE.Color).lerp(this.horizon, 0.9 * this.haze);
    mix('glow', uniforms.uGlow.value);

    // Lightning, only as often as real storms have it.
    if (weather === 'stormy' && Math.random() < delta * 0.12) this.flash = 1;
    this.flash = Math.max(0, this.flash - delta * 5);
    this.horizon.addScalar(this.flash * 0.35);

    uniforms.uHorizon.value.copy(this.horizon);
    uniforms.uSun.value.copy(this.sunDirection);
    uniforms.uMoon.value.copy(moon);
    uniforms.uClouds.value = this.clouds * (1 - 0.7 * this.haze);
    uniforms.uNight.value = night * (1 - grey);
    uniforms.uTime.value = time;

    mix('light', this.sun.color);
    const daylight = smoothstep(-0.02, 0.3, elevation);
    this.sun.intensity = night > 0.6 ? 1.3 * (1 - grey * 0.7) : 3.6 * daylight * (1 - grey * 0.78) * (1 - 0.75 * this.haze) + this.flash * 2;
    const from = night > 0.6 ? moon : this.sunDirection;
    this.sun.target.position.copy(focus);
    this.sun.position.copy(focus).addScaledVector(from.clone().setY(Math.max(from.y, 0.12)).normalize(), 110);

    this.ambient.color.copy(this.horizon).lerp(uniforms.uTop.value, 0.35 + 0.35 * (1 - day) * (1 - night));
    this.ambient.groundColor.set('#6a5a42').multiplyScalar(lerp(0.75, 0.1, night));
    this.ambient.intensity = lerp(2.9, 9, night) + this.flash * 3;
    this.reflection.copy(this.horizon).lerp(uniforms.uTop.value, 0.45);
    this.fog.color.copy(this.horizon);
    this.fog.density = lerp(0.0013, 0.0042, smoothstep(0.6, 1, this.clouds)) + 0.001 * (1 - day) * (1 - night) + 0.042 * this.haze;
    this.dome.position.copy(focus);

    sunlight.uSunDirection.value.copy(from);
    sunlight.uSunLight.value.copy(this.sun.color).multiplyScalar(this.sun.intensity);
    // The lower the sun, the more air its light passes through.
    const low = 1 - 0.65 * smoothstep(0.15, 0.7, elevation);
    this.air.beams.copy(uniforms.uGlow.value).multiplyScalar(0.75 * low * daylight * (1 - smoothstep(0.35, 0.9, this.clouds)));
    const morning = smoothstep(4.5, 6, clock) * (1 - smoothstep(7.5, 10, clock));
    this.air.mist = (0.022 * morning + 0.003 * night) * (1 - smoothstep(0.6, 1.4, this.wind)) + 0.012 * smoothstep(0.85, 1, this.clouds);
    this.air.mistColor.copy(this.horizon).lerp(uniforms.uGlow.value, 0.15 * daylight);
  }

  /** Takes the sky's own light for reflections on skin, water and metal. */
  environment(renderer: THREE.WebGLRenderer, generator: THREE.PMREMGenerator) {
    const scene = new THREE.Scene();
    const copy = this.dome.clone();
    copy.position.set(0, 0, 0);
    scene.add(copy);
    return generator.fromScene(scene, 0, 1, 3000);
  }
}

const DROPS = 8000;
const BOX = 26;

/** Rain or snow in a box that follows the viewer. */
export class Precipitation extends THREE.Group {
  private readonly rain: THREE.LineSegments<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private readonly snow: THREE.Points<THREE.BufferGeometry, THREE.ShaderMaterial>;
  private falls = { rain: 0, snow: 0 };

  constructor() {
    super();
    const rainPoints = new Float32Array(DROPS * 6);
    const ends = new Float32Array(DROPS * 2);
    const snowPoints = new Float32Array(DROPS * 3);
    for (let i = 0; i < DROPS; i++) {
      const drop = [Math.random() * BOX, Math.random() * BOX, Math.random() * BOX];
      rainPoints.set([...drop, ...drop], i * 6);
      ends[i * 2 + 1] = 1;
      snowPoints.set(drop, i * 3);
    }
    const vertex = (body: string) => /* glsl */ `
      uniform float uTime, uWind; uniform vec3 uCenter; attribute float aEnd;
      void main() {
        vec3 p = position; ${body}
        gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
      }`;
    const wrap = `p = mod(p - uCenter, ${BOX.toFixed(1)}) - ${(BOX / 2).toFixed(1)} + uCenter;`;
    const material = (vertexShader: string, fragmentShader: string) =>
      new THREE.ShaderMaterial({
        uniforms: {
          uTime: { value: 0 }, uWind: { value: 0 }, uCenter: { value: new THREE.Vector3() }, uColor: { value: new THREE.Color() },
        },
        transparent: true,
        depthWrite: false,
        vertexShader,
        fragmentShader: `uniform vec3 uColor; void main() { ${fragmentShader} }`,
      });
    const geometry = (points: Float32Array) =>
      new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(points, 3));
    this.rain = new THREE.LineSegments(
      geometry(rainPoints).setAttribute('aEnd', new THREE.BufferAttribute(ends, 1)),
      material(vertex(`p += uTime * vec3(uWind * 1.5, -13.0, 0.0); ${wrap} p += aEnd * vec3(-uWind * 0.04, 0.42, 0.0);`), 'gl_FragColor = vec4(uColor, 0.2);')
    );
    this.snow = new THREE.Points(
      geometry(snowPoints),
      material(
        vertex(`p += uTime * vec3(uWind * 0.8, -1.3, 0.2) + 0.5 * vec3(sin(uTime + position.z * 5.0), 0.0, cos(uTime * 0.8 + position.x * 5.0));
          ${wrap} gl_PointSize = 34.0 / max(1.0, -(viewMatrix * vec4(p, 1.0)).z);`),
        'float d = length(gl_PointCoord - 0.5); if (d > 0.5) discard; gl_FragColor = vec4(uColor, 0.85 * smoothstep(0.5, 0.2, d));'
      )
    );
    this.rain.frustumCulled = this.snow.frustumCulled = false;
    this.add(this.rain, this.snow);
  }

  update(weather: string, wind: number, time: number, delta: number, center: THREE.Vector3, light: THREE.Color) {
    const look = weatherLook(weather);
    // The first drops come before the downpour.
    const ease = 1 - Math.exp(-delta * 0.9);
    this.falls.rain = lerp(this.falls.rain, look.rain ?? 0, ease);
    this.falls.snow = lerp(this.falls.snow, look.snow ?? 0, ease);
    const { rain, snow } = this.falls;
    this.rain.visible = rain > 0.01;
    this.snow.visible = snow > 0.01;
    this.rain.geometry.setDrawRange(0, Math.floor(DROPS * rain) * 2);
    this.snow.geometry.setDrawRange(0, Math.floor(DROPS * snow));
    for (const { material } of [this.rain, this.snow]) {
      material.uniforms.uTime.value = time;
      material.uniforms.uWind.value = wind;
      material.uniforms.uCenter.value.copy(center);
      material.uniforms.uColor.value.copy(light).addScalar(material === this.snow.material ? 0.45 : 0.15);
    }
  }
}
