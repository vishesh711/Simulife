/**
 * Fur, hides and beards: the same shape drawn several times, each layer a little further out
 * and with fewer spots left of it, so that the spots line up into strands.
 */

import * as THREE from 'three';

const LAYERS = 9;
/** Beyond this many metres nobody can tell the strands apart. */
const FAR = 14;

export interface Fur {
  /** Metres, unless the shape has its own lengths in its `uv` */
  length?: number;
  /** Strands per metre */
  density: number;
  /** How much the strands hang down */
  droop: number;
  /** How much they lie back, towards the tail */
  sweep?: number;
  /** How curly or tangled it is, from 0 to 1 */
  tangle?: number;
}

const HEAD = /* glsl */ `
uniform float uLayer, uLength, uDroop, uSweep;
varying vec3 vCoat;
varying float vFur;
`;
const GROW = /* glsl */ `
#include <begin_vertex>
vCoat = position;
#ifdef OWN_LENGTH
  vFur = uv.x;
#else
  vFur = uLength;
#endif
transformed.z -= vFur * uSweep * uLayer * uLayer;
`;
const DROOP = /* glsl */ `
#include <skinning_vertex>
{
  vec3 along = normalize(objectNormal);
  transformed += along * vFur * uLayer * (1.0 - 0.35 * uDroop * uLayer);
  transformed.y -= vFur * uDroop * uLayer * uLayer * (1.0 - 0.6 * max(0.0, -along.y));
}
`;
const SPOTS = /* glsl */ `
uniform float uLayer, uDensity, uTangle;
varying vec3 vCoat;
varying float vFur;
float furHash(vec3 p) {
  p = fract(p * vec3(0.1031, 0.1030, 0.0973));
  p += dot(p, p.yxz + 33.33);
  return fract((p.x + p.y) * p.z);
}
float clump(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(furHash(i), furHash(i + vec3(1,0,0)), f.x), mix(furHash(i + vec3(0,1,0)), furHash(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(furHash(i + vec3(0,0,1)), furHash(i + vec3(1,0,1)), f.x), mix(furHash(i + vec3(0,1,1)), furHash(i + vec3(1,1,1)), f.x), f.y), f.z);
}
`;
const STRANDS = /* glsl */ `
#include <color_fragment>
{
  vec3 at = vCoat + uTangle * 0.02 * uLayer * (vec3(clump(vCoat * 55.0), clump(vCoat * 55.0 + 7.0), clump(vCoat * 55.0 + 13.0)) - 0.5);
  float tuft = clump(at * uDensity * 0.13);
  vec3 cell = at * uDensity;
  float strand = furHash(floor(cell));
  float reach = strand * (0.55 + 0.7 * tuft);
  if (uLayer > 0.0) {
    if (reach < uLayer * 0.92) discard;
    vec3 off = fract(cell) - 0.5;
    if (dot(off, off) > 0.75 * (1.0 - uLayer * 0.75)) discard;
  }
  // Deep between long strands it is dark; short fur is as bright as what it covers.
  float deep = smoothstep(0.0, 0.03, vFur);
  diffuseColor.rgb *= mix(0.92, 0.42 + 0.68 * uLayer, deep) * mix(1.0, 0.72 + 0.5 * tuft, 0.4 + 0.6 * deep) * mix(1.0, 0.85 + 0.3 * strand, 0.3 + 0.7 * deep);
}
`;

/** Gives a mesh fur. Returns the layers, which hang beside it and follow the same bones. */
export const growFur = (mesh: THREE.SkinnedMesh, fur: Fur) => {
  const own = fur.length === undefined;
  const base = mesh.material as THREE.MeshStandardMaterial;
  const layerOf = (share: number) => {
    const material = base.clone();
    material.name = base.name;
    if (own) Object.assign(material, { defines: { ...(material as THREE.ShaderMaterial & THREE.MeshStandardMaterial).defines, OWN_LENGTH: '', USE_UV: '' } });
    material.customProgramCacheKey = () => `fur ${own}`;
    material.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, {
        uLayer: { value: share }, uLength: { value: fur.length ?? 0 }, uDroop: { value: fur.droop }, uSweep: { value: fur.sweep ?? 0 }, uDensity: { value: fur.density }, uTangle: { value: fur.tangle ?? 0.3 },
      });
      shader.vertexShader = HEAD + shader.vertexShader.replace('#include <begin_vertex>', GROW).replace('#include <skinning_vertex>', DROOP);
      shader.fragmentShader = SPOTS + shader.fragmentShader.replace('#include <color_fragment>', STRANDS);
    };
    return material;
  };
  mesh.material = layerOf(0);
  const layers: THREE.SkinnedMesh[] = [];
  for (let i = 1; i <= LAYERS; i++) {
    const layer = new THREE.SkinnedMesh(mesh.geometry, layerOf(i / LAYERS));
    layer.name = `${mesh.name} fur`;
    layer.bind(mesh.skeleton, mesh.bindMatrix);
    layer.frustumCulled = false;
    layer.receiveShadow = true;
    layer.morphTargetInfluences = mesh.morphTargetInfluences;
    layer.morphTargetDictionary = mesh.morphTargetDictionary;
    mesh.parent!.add(layer);
    layers.push(layer);
  }
  return layers;
};

/** Lets everything of a body be left out while it is out of sight. Three cannot tell by itself, because bones move the shape. */
export const boundTo = (body: THREE.Object3D, height: number, reach: number) => {
  body.updateWorldMatrix(true, true);
  body.traverse((object) => {
    const mesh = object as THREE.SkinnedMesh;
    if (!mesh.isSkinnedMesh) return;
    mesh.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, height, 0), reach).applyMatrix4(new THREE.Matrix4().copy(mesh.matrixWorld).invert());
    mesh.frustumCulled = true;
  });
};

/** Draws fewer layers the further away they are. */
export const thinOut = (layers: THREE.SkinnedMesh[], away: number) => {
  const every = away > FAR * 2 ? 0 : away > FAR ? 3 : away > FAR / 2 ? 2 : 1;
  layers.forEach((layer, index) => (layer.visible = every > 0 && (index + 1) % every === 0));
};
