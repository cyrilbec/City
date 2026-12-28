// Le ciel : un dégradé d'atmosphère (bleu profond au zénith, pâle à l'horizon) et les nuages pris dans l'image HDR.
// L'image d'origine reste l'éclairage d'ambiance ; ceci n'est que ce qu'on voit (et ce que le lac reflète).
import * as THREE from 'three';
import { U } from './matieres.js';

export function ciel(hdr) {
  const mat = new THREE.ShaderMaterial({
    uniforms: { tCiel: { value: hdr }, uTourne: { value: 0 }, uForce: { value: 1 }, uSoir: { value: 0 }, uSoleil: U.soleil, uCouleurSoleil: U.couleurSoleil },
    side: THREE.BackSide, depthWrite: false, fog: false,
    vertexShader: `varying vec3 vDir;
      void main(){ vDir = position; gl_Position = projectionMatrix*viewMatrix*vec4(cameraPosition + position*9000.0, 1.0); }`,
    fragmentShader: `uniform sampler2D tCiel; uniform float uTourne, uForce, uSoir; uniform vec3 uSoleil, uCouleurSoleil; varying vec3 vDir;
      void main(){
        vec3 d = normalize(vDir);
        float c = cos(uTourne), s = sin(uTourne);
        vec3 r = vec3(c*d.x + s*d.z, d.y, -s*d.x + c*d.z);
        vec3 h = texture2D(tCiel, vec2(atan(r.z, r.x)*.15915494 + .5, asin(clamp(r.y, -1., 1.))*.31830989 + .5)).rgb;
        float haut = pow(clamp(d.y, 0., 1.), .40);
        vec3 horizon = mix(vec3(.34,.54,.86), vec3(.92,.60,.38), uSoir*.8), zenith = mix(vec3(.045,.135,.420), vec3(.07,.11,.30), uSoir);
        vec3 ciel = mix(horizon, zenith, haut);
        // un nuage est peu coloré : rouge proche du bleu
        float nuage = smoothstep(.58, .92, h.r/max(h.b, .001)) * smoothstep(.02, .16, d.y);
        vec3 blanc = clamp(h*.95, 0., 2.2) * mix(vec3(1.0), vec3(1.15,.82,.66), uSoir);
        ciel = mix(ciel, blanc, nuage*.55);
        float vers = max(dot(d, uSoleil), 0.0);
        ciel += uCouleurSoleil*(pow(vers, 8.0)*.16 + pow(vers, 900.0)*6.0);
        gl_FragColor = vec4(ciel*uForce, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const m = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 20), mat);
  m.frustumCulled = false; m.renderOrder = 20; m.matrixAutoUpdate = false;
  return m;
}
