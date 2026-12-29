import * as THREE from 'three';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';

export interface Air {
  sunDirection: THREE.Vector3;
  /** Colour and strength of the light that shines through gaps in the trees */
  beams: THREE.Color;
  mist: number;
  mistColor: THREE.Color;
  /** Where the camp fire burns, and how much of its light hangs in the air */
  fire: THREE.Vector3;
  fireGlow: number;
}

const VERTEX = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }';
const PLACE = /* glsl */ `
  uniform sampler2D uDepth; uniform mat4 uUnproject;
  vec3 placeAt(vec2 at) {
    vec4 p = uUnproject * vec4(vec3(at, texture2D(uDepth, at).r) * 2.0 - 1.0, 1.0);
    return p.xyz / p.w;
  }`;

const pass = (uniforms: Record<string, THREE.IUniform>, fragmentShader: string, toneMapped = false) =>
  new FullScreenQuad(
    new THREE.ShaderMaterial({ uniforms, vertexShader: VERTEX, fragmentShader: `varying vec2 vUv; ${fragmentShader}`, depthTest: false, depthWrite: false, toneMapped })
  );
const buffer = () => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });

/**
 * What a camera adds to a scene: shade where things touch, light that hangs in the air,
 * a soft glow around bright spots, and the colours of a film.
 */
export class Film {
  /** Contact shade and the glow cost the most, so slow computers do without. */
  rich = true;

  private readonly scene = new THREE.WebGLRenderTarget(1, 1, {
    type: THREE.HalfFloatType,
    samples: 4,
    depthTexture: new THREE.DepthTexture(1, 1, THREE.UnsignedIntType),
  });
  private readonly shade = [buffer(), buffer()];
  private readonly glow = [buffer(), buffer()];
  private readonly beams = buffer();

  private readonly depth = { value: this.scene.depthTexture };
  private readonly unproject = { value: new THREE.Matrix4() };
  private readonly sunOnScreen = { value: new THREE.Vector2() };
  private readonly beamLight = { value: new THREE.Color() };

  /** Looks around each point for things close by that keep the light of the sky away. */
  private readonly findShade = pass(
    { uDepth: this.depth, uUnproject: this.unproject, uTexel: { value: new THREE.Vector2() }, uZoom: { value: 1 } },
    /* glsl */ `
      uniform vec2 uTexel; uniform float uZoom;
      ${PLACE}
      void main() {
        vec3 here = placeAt(vUv);
        if (-here.z > 90.0) { gl_FragColor = vec4(1.0, -here.z, 0.0, 1.0); return; }
        vec3 right = placeAt(vUv + vec2(uTexel.x, 0.0)) - here, left = here - placeAt(vUv - vec2(uTexel.x, 0.0));
        vec3 up = placeAt(vUv + vec2(0.0, uTexel.y)) - here, down = here - placeAt(vUv - vec2(0.0, uTexel.y));
        vec3 normal = normalize(cross(abs(right.z) < abs(left.z) ? right : left, abs(up.z) < abs(down.z) ? up : down));
        // A repeating 4 by 4 pattern, which the blur removes completely.
        vec2 cell = mod(gl_FragCoord.xy, 4.0);
        float turn = (cell.x * 4.0 + cell.y + 0.5) / 16.0;
        float reach = clamp(uZoom * 0.8 / -here.z, 0.004, 0.16);
        float hidden = 0.0;
        for (int i = 0; i < 14; i++) {
          float far = (float(i) + turn) / 14.0;
          float angle = float(i) * 2.39996 + turn * 6.28318;
          vec3 way = placeAt(vUv + vec2(cos(angle) * uTexel.x / uTexel.y, sin(angle)) * far * reach) - here;
          float distant = dot(way, way);
          hidden += max(0.0, dot(way, normal) - 0.02 - 0.0015 * -here.z) / (distant + 0.02) * smoothstep(1.6, 0.4, distant);
        }
        float open = clamp(1.0 - hidden * 0.085, 0.0, 1.0);
        gl_FragColor = vec4(mix(open, 1.0, smoothstep(45.0, 90.0, -here.z)), -here.z, 0.0, 1.0);
      }`
  );
  private readonly smoothShade = pass(
    { uShade: { value: this.shade[0].texture }, uTexel: { value: new THREE.Vector2() } },
    /* glsl */ `
      uniform sampler2D uShade; uniform vec2 uTexel;
      void main() {
        vec2 here = texture2D(uShade, vUv).rg;
        float sum = 0.0, weights = 0.0;
        for (int x = -2; x < 2; x++) for (int y = -2; y < 2; y++) {
          vec2 there = texture2D(uShade, vUv + (vec2(x, y) + 0.5) * uTexel).rg;
          float weight = 0.001 + max(0.0, 1.0 - abs(there.g - here.g) / (0.1 + here.g * 0.03));
          sum += there.r * weight; weights += weight;
        }
        gl_FragColor = vec4(sum / weights, here.g, 0.0, 1.0);
      }`
  );
  private readonly findGlow = pass(
    { uScene: { value: this.scene.texture } },
    /* glsl */ `
      uniform sampler2D uScene;
      void main() {
        vec3 color = min(texture2D(uScene, vUv).rgb, vec3(6.0));
        float light = max(color.r, max(color.g, color.b));
        gl_FragColor = vec4(color * smoothstep(1.1, 2.2, light), 1.0);
      }`
  );
  private readonly smoothGlow = pass(
    { uGlow: { value: null }, uStep: { value: new THREE.Vector2() } },
    /* glsl */ `
      uniform sampler2D uGlow; uniform vec2 uStep;
      void main() {
        vec3 sum = vec3(0.0); float weights = 0.0;
        for (int i = -8; i <= 8; i++) {
          float weight = exp(-float(i * i) / 26.0);
          sum += texture2D(uGlow, vUv + uStep * float(i)).rgb * weight; weights += weight;
        }
        gl_FragColor = vec4(sum / weights, 1.0);
      }`
  );
  /** Smears the open sky away from the sun. Trees and roofs in between leave dark gaps: beams. */
  private readonly findBeams = pass(
    { uDepth: this.depth, uSun: this.sunOnScreen, uAspect: { value: 1 } },
    /* glsl */ `
      uniform sampler2D uDepth; uniform vec2 uSun; uniform float uAspect;
      void main() {
        vec2 stride = (uSun - vUv) / 40.0;
        float jitter = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
        float sum = 0.0;
        for (int i = 0; i < 40; i++) {
          vec2 at = vUv + stride * (float(i) + jitter);
          vec2 inside = step(vec2(0.0), at) * step(at, vec2(1.0));
          float sky = step(0.999999, texture2D(uDepth, clamp(at, 0.0, 1.0)).r) * inside.x * inside.y;
          sum += sky * exp(-length((at - uSun) * vec2(uAspect, 1.0)) * 4.5);
        }
        gl_FragColor = vec4(vec3(sum / 40.0 * exp(-length((vUv - uSun) * vec2(uAspect, 1.0)) * 0.8)), 1.0);
      }`
  );
  private readonly develop = pass(
    {
      uDepth: this.depth,
      uUnproject: this.unproject,
      uScene: { value: this.scene.texture },
      uShade: { value: this.shade[1].texture },
      uGlow: { value: this.glow[0].texture },
      uBeams: { value: this.beams.texture },
      uBeamLight: this.beamLight,
      uRich: { value: 1 },
      uToWorld: { value: new THREE.Matrix4() },
      uMist: { value: 0 },
      uMistColor: { value: new THREE.Color() },
      uFire: { value: new THREE.Vector3() },
      uFireGlow: { value: 0 },
      uTime: { value: 0 },
    },
    /* glsl */ `
      uniform sampler2D uScene, uShade, uGlow, uBeams;
      uniform vec3 uBeamLight, uMistColor, uFire;
      uniform float uRich, uMist, uFireGlow, uTime;
      uniform mat4 uToWorld;
      ${PLACE}
      const vec3 EYE = vec3(0.2126, 0.7152, 0.0722);
      void main() {
        vec3 color = texture2D(uScene, vUv).rgb;
        vec3 view = placeAt(vUv);
        float away = min(length(view), 400.0);
        vec3 ray = mat3(uToWorld) * normalize(view);
        vec3 eye = uToWorld[3].xyz;

        // Shade, but not over flames and other things that shine themselves.
        float shade = mix(1.0, texture2D(uShade, vUv).r, uRich * smoothstep(2.0, 0.8, dot(color, EYE)));
        color *= mix(vec3(shade), vec3(1.0), 0.12 * vec3(1.0, 0.8, 0.7));

        // Mist that lies on the ground and thins out within a few metres.
        float slope = ray.y / 2.2;
        float through = abs(slope) < 1e-4 ? away : (1.0 - exp(-away * slope)) / slope;
        color = mix(color, uMistColor, min(1.0 - exp(-uMist * exp(-max(eye.y, 0.0) / 2.2) * through), 0.85));

        // Firelight on the smoke and dust between the eye and whatever is behind.
        vec3 toFire = uFire - eye;
        float along = dot(toFire, ray);
        float beside = max(sqrt(max(dot(toFire, toFire) - along * along, 0.0)), 0.35);
        away = min(away, along + 12.0);
        color += vec3(1.0, 0.42, 0.13) * uFireGlow * (atan((away - along) / beside) + atan(along / beside)) / beside;

        color += texture2D(uGlow, vUv).rgb * 0.22 * uRich;
        color += uBeamLight * texture2D(uBeams, vUv).r;
        vec2 edge = vUv - 0.5;
        color *= 1.0 - 0.62 * dot(edge, edge);
        gl_FragColor = vec4(color, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>

        // The grade: cool shadows, warm highlights, a little more contrast, fine grain.
        vec3 film = gl_FragColor.rgb;
        float light = dot(film, EYE);
        film = mix(vec3(light), film, 1.08);
        film += vec3(-0.012, 0.0, 0.022) * (1.0 - smoothstep(0.0, 0.45, light)) + vec3(0.02, 0.008, -0.018) * smoothstep(0.45, 1.0, light);
        film = mix(film, film * film * (3.0 - 2.0 * film), 0.22);
        float grain = fract(sin(dot(gl_FragCoord.xy + fract(uTime) * 61.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
        gl_FragColor.rgb = film + grain * 0.018;
      }`,
    true
  );

  constructor(private readonly renderer: THREE.WebGLRenderer) {}

  /** Matches the size of the canvas. */
  fit() {
    const { x, y } = this.renderer.getDrawingBufferSize(new THREE.Vector2());
    const part = (share: number) => [Math.max(1, Math.round(x * share)), Math.max(1, Math.round(y * share))] as const;
    this.scene.setSize(x, y);
    this.shade.forEach((target) => target.setSize(...part(0.5)));
    [...this.glow, this.beams].forEach((target) => target.setSize(...part(0.25)));
    for (const quad of [this.findShade, this.smoothShade]) uniformsOf(quad).uTexel.value.set(1 / part(0.5)[0], 1 / part(0.5)[1]);
    uniformsOf(this.findBeams).uAspect.value = x / y;
  }

  shoot(scene: THREE.Scene, camera: THREE.PerspectiveCamera, air: Air, time: number) {
    const { renderer } = this;
    renderer.setRenderTarget(this.scene);
    renderer.render(scene, camera);
    this.unproject.value.copy(camera.projectionMatrixInverse);

    if (this.rich) {
      uniformsOf(this.findShade).uZoom.value = camera.projectionMatrix.elements[5] / 2;
      this.draw(this.findShade, this.shade[0]);
      this.draw(this.smoothShade, this.shade[1]);
      this.draw(this.findGlow, this.glow[0]);
      this.blur(this.glow[0], 1);
    }

    const ahead = air.sunDirection.dot(camera.getWorldDirection(new THREE.Vector3()));
    const sun = camera.position.clone().addScaledVector(air.sunDirection, 1000).project(camera);
    this.sunOnScreen.value.set(sun.x / 2 + 0.5, sun.y / 2 + 0.5);
    this.beamLight.value.copy(air.beams).multiplyScalar(THREE.MathUtils.smoothstep(ahead, 0.25, 0.7));
    if (this.beamLight.value.r > 0.001) {
      this.draw(this.findBeams, this.beams);
      this.blur(this.beams, 0.35);
    }

    const develop = uniformsOf(this.develop);
    develop.uRich.value = this.rich ? 1 : 0;
    develop.uToWorld.value.copy(camera.matrixWorld);
    develop.uMist.value = air.mist;
    develop.uMistColor.value.copy(air.mistColor);
    develop.uFire.value.copy(air.fire);
    develop.uFireGlow.value = air.fireGlow;
    develop.uTime.value = time;
    this.draw(this.develop, null);
  }

  dispose() {
    [this.scene, ...this.shade, ...this.glow, this.beams].forEach((target) => target.dispose());
    this.scene.depthTexture?.dispose();
    for (const quad of [this.findShade, this.smoothShade, this.findGlow, this.smoothGlow, this.findBeams, this.develop]) {
      (quad.material as THREE.Material).dispose();
      quad.dispose();
    }
  }

  private blur(target: THREE.WebGLRenderTarget, width: number) {
    const { uGlow, uStep } = uniformsOf(this.smoothGlow);
    uGlow.value = target.texture;
    uStep.value.set(width / target.width, 0);
    this.draw(this.smoothGlow, this.glow[1]);
    uGlow.value = this.glow[1].texture;
    uStep.value.set(0, width / target.height);
    this.draw(this.smoothGlow, target);
  }

  private draw(quad: FullScreenQuad, target: THREE.WebGLRenderTarget | null) {
    this.renderer.setRenderTarget(target);
    quad.render(this.renderer);
  }
}

const uniformsOf = (quad: FullScreenQuad) => (quad.material as THREE.ShaderMaterial).uniforms;
