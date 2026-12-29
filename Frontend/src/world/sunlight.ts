import * as THREE from 'three';

/** Where the light comes from and how strong it is, shared by everything that light shines through. */
export const sunlight = {
  uSunDirection: { value: new THREE.Vector3(0, 1, 0) },
  uSunLight: { value: new THREE.Color() },
};

/** How much a viewer looks towards the sun, for use in a fragment shader of three.js. */
export const AGAINST_THE_SUN = 'pow(max(dot(normalize(-vViewPosition), mat3(viewMatrix) * uSunDirection), 0.0), 3.0)';
