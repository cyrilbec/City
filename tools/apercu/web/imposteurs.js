// Les arbres au loin : des images à plat tirées des vrais modèles. Chaque espèce est photographiée une fois (8 directions, 3 hauteurs)
// en deux planches : « matière » (assez pour reteinter chaque copie) et « normales » (pour qu'elle reste éclairée par le soleil).
import * as THREE from 'three';
import { U, BRUIT } from './matieres.js';

const AZ = 8, ELEV = [0.06, 0.52, 1.15], LARG = 128, HAUT = 160;

const PHOTO_SOMMET = `
in vec4 cg; in vec4 par;
out vec3 vCg; out float vGenre, vPar, vCouche; out vec2 vUv; out vec3 vN;
void main(){
  vCg = cg.rgb*cg.rgb*4.0; vGenre = floor(cg.a*255.0+.5); vPar = floor(par.x*255.0+.5); vCouche = floor(par.y*255.0+.5);
  vUv = uv; vN = normal;
  gl_Position = projectionMatrix*modelViewMatrix*vec4(position, 1.0);
}`;
// sorties prémultipliées : le fond est nul, les niveaux réduits restent justes après division par la couverture
const PHOTO_FRAGMENT = `
precision highp sampler2DArray;
uniform sampler2DArray tTex; uniform sampler2D tCarte; uniform float uCartes;
in vec3 vCg; in float vGenre, vPar, vCouche; in vec2 vUv; in vec3 vN;
layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
void main(){
  vec4 carte = vec4(.66, .5, .5, 1.0);
  if (uCartes > .5) { carte = texture(tCarte, vUv); if (carte.a < .45) discard; }
  vec3 n = normalize(vN)*.5+.5;
  if (vGenre > .5 && vGenre < 1.5) {
    float fac = (.72+.56*vCg.r) * mix(.62, 1.10, clamp(vCg.b*1.4, 0., 1.)) * (.45+.9*carte.r);
    float toff = (vCg.g-.5)*.20 + (vCg.r-.5)*.14 + (carte.g-.5)*.22;
    o0 = vec4(fac*.5, toff+.5, vPar/4.0, 1.0); o1 = vec4(n, 1.0);
  } else if (vGenre > 1.5 && vGenre < 2.5) {
    o0 = vec4(sqrt(clamp(vCg*(.45+.9*carte.r), 0., 1.)), 1.0); o1 = vec4(n, vPar > .5 ? .2 : .5);
  } else {
    vec3 t = vCouche < 254.5 ? texture(tTex, vec3(vUv, vCouche)).rgb : vec3(1.0);
    o0 = vec4(sqrt(clamp(vCg*t, 0., 1.)), 1.0); o1 = vec4(n, 0.0);
  }
}`;

// quad tourné vers une direction (celle de l'œil, ou du soleil pour l'ombre) ; choisit les deux vues voisines
const COMMUN = `
attribute float ton;
uniform float uRayon, uTaille, uTemps; uniform vec3 uSoleil;
varying vec4 vImp; varying float vMel, vTon, vEch; varying vec2 vYaw; varying vec3 vMonde;
vec3 quadImposteur(vec3 oeil) {
  mat4 I = instanceMatrix;
  vec3 O = I[3].xyz;
  float sx = length(I[0].xyz), sy = length(I[1].xyz);
  float c = I[0].x/sx, s = -I[0].z/sx;
  float H = uTaille*sy, R = uRayon*sx;
  vec3 centre = O + vec3(0., H*.5, 0.);
  vec3 v = oeil - centre;
  float hz = max(length(v.xz), .001);
  float el = clamp(atan(v.y, hz), 0.0, 1.45);
  float ie = el < .29 ? 0.0 : el < .83 ? 1.0 : 2.0;
  vec2 loc = vec2(c*v.x - s*v.z, s*v.x + c*v.z);
  float a = atan(loc.y, loc.x)/6.2831853*8.0;
  float a0 = floor(a);
  vec3 dir = normalize(vec3(v.x/hz*cos(el), sin(el), v.z/hz*cos(el)));
  vec3 droite = normalize(cross(vec3(0.,1.,0.), dir));
  vec3 haut = cross(dir, droite);
  float demiH = H*.5*cos(el) + R*sin(el);
  vec3 P = centre + droite*position.x*R + haut*position.y*demiH;
  vImp = vec4(mod(a0, 8.0), mod(a0+1.0, 8.0), ie, 0.);
  vImp.w = 0.0;
  vMel = a - a0;
  vYaw = vec2(c, s); vTon = ton; vEch = sx;
  vMonde = P;
  return P;
}
`;
const LECTURE = `
uniform sampler2D tMat, tNor;
varying vec4 vImp; varying float vMel, vTon, vEch; varying vec2 vYaw; varying vec3 vMonde; varying vec2 vUvq;
float hh2d(vec2 p){ return fract(52.9829189*fract(dot(p, vec2(.06711056,.00583715)))); }
vec2 caseUv(){
  float a = hh2d(gl_FragCoord.xy + 17.0) < vMel ? vImp.y : vImp.x;
  return (vec2(a, vImp.z) + vec2(.012) + vUvq*.976) / vec2(8.0, 3.0);
}
`;

function fondu(s) {
  s.uniforms.uOeil = U.oeil;
  s.vertexShader = 'attribute vec4 bande; uniform vec3 uOeil; varying vec2 vFondu; varying vec2 vUvq;\n' + s.vertexShader;
}
const FONDU_SOMMET = `
  { float d_ = length(instanceMatrix[3].xz - uOeil.xz);
    vFondu = vec2(clamp((d_-bande.x)/max(bande.y-bande.x,.001),0.,1.), clamp((d_-bande.z)/max(bande.w-bande.z,.001),0.,1.)); }
  vUvq = position.xy*.5+.5;
`;

export class Imposteurs {
  constructor(renderer, csm) {
    this.renderer = renderer; this.csm = csm; this.faits = new Map();
    const q = new THREE.BufferGeometry();
    q.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3));
    q.setAttribute('normal', new THREE.Float32BufferAttribute([0, 1, 0, 0, 1, 0, 0, 1, 0, 0, 1, 0], 3));
    q.setIndex([0, 1, 2, 0, 2, 3]);
    this.quad = q;
  }

  // m : modèle chargé (flore) ; renvoie { mat, ombre, rayon, haut }
  pour(m) {
    let f = this.faits.get(m.h);
    if (!f) { f = this.fabrique(m); this.faits.set(m.h, f); }
    return f;
  }

  fabrique(m) {
    const rayon = Math.max(0.5, m.desc.rayon * 1.02), haut = Math.max(0.8, m.desc.haut * 1.02);
    const cible = new THREE.WebGLRenderTarget(LARG * AZ, HAUT * ELEV.length, { count: 2, generateMipmaps: true,
      minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true });
    cible.textures.forEach((t) => { t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 4; });
    const scene = new THREE.Scene(), n0 = m.niveaux[0];
    const base = { vertexShader: PHOTO_SOMMET, fragmentShader: PHOTO_FRAGMENT, glslVersion: THREE.GLSL3, side: THREE.DoubleSide };
    const vide = new THREE.DataTexture(new Uint8Array(4), 1, 1); vide.needsUpdate = true;
    const mats = [];
    for (const [geo, carte] of [[n0.solide, null], [n0.cartes, m.atlas]]) {
      if (!geo) continue;
      const mat = new THREE.ShaderMaterial({ ...base, uniforms: { tTex: U.textures, tCarte: { value: carte || vide }, uCartes: { value: carte ? 1 : 0 } } });
      mats.push(mat);
      const o = new THREE.Mesh(geo, mat); o.frustumCulled = false; scene.add(o);
    }
    const r = this.renderer;
    const avant = { cible: r.getRenderTarget(), couleur: r.getClearColor(new THREE.Color()), alpha: r.getClearAlpha(), ombres: r.shadowMap.needsUpdate, ton: r.toneMapping };
    r.shadowMap.needsUpdate = false;
    r.setClearColor(0x000000, 0);
    const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 500);
    for (let e = 0; e < ELEV.length; e++) {
      const el = ELEV[e], demiH = haut / 2 * Math.cos(el) + rayon * Math.sin(el);
      for (let a = 0; a < AZ; a++) {
        const az = a / AZ * Math.PI * 2;
        cam.left = -rayon; cam.right = rayon; cam.top = demiH; cam.bottom = -demiH;
        cam.position.set(Math.cos(az) * Math.cos(el) * 150, haut / 2 + Math.sin(el) * 150, Math.sin(az) * Math.cos(el) * 150);
        cam.lookAt(0, haut / 2, 0);
        cam.updateProjectionMatrix();
        cible.viewport.set(a * LARG + 1, e * HAUT + 1, LARG - 2, HAUT - 2);
        cible.scissor.copy(cible.viewport); cible.scissorTest = true;
        r.setRenderTarget(cible);
        r.render(scene, cam);
      }
    }
    r.setRenderTarget(avant.cible); r.setClearColor(avant.couleur, avant.alpha); r.shadowMap.needsUpdate = avant.ombres;
    mats.forEach((x) => x.dispose());
    const uniformes = { tMat: { value: cible.textures[0] }, tNor: { value: cible.textures[1] }, uRayon: { value: rayon }, uTaille: { value: haut },
      uTemps: U.temps, uSoleil: U.soleil, uCouleurSoleil: U.couleurSoleil };
    return { mat: this.matiere(uniformes), ombre: this.ombre(uniformes), cible, rayon, haut };
  }

  matiere(uniformes) {
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.9, metalness: 0, side: THREE.DoubleSide });
    this.csm.setupMaterial(mat);
    const avant = mat.onBeforeCompile;
    mat.onBeforeCompile = (s, r) => {
      avant.call(mat, s, r);
      Object.assign(s.uniforms, uniformes);
      fondu(s);
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\n' + COMMUN)
        .replace('#include <project_vertex>', `
          vec3 W = quadImposteur(cameraPosition);
          ${FONDU_SOMMET}
          vec4 mvPosition = viewMatrix*vec4(W, 1.0);
          gl_Position = (vFondu.x <= 0.0 || vFondu.y >= 1.0) ? vec4(2.,2.,2.,1.) : projectionMatrix*mvPosition;`)
        // l'ombre reçue est lue un peu vers le soleil, pour que l'image ne s'ombre pas elle-même
        .replace('#include <worldpos_vertex>', 'vec4 worldPosition = vec4(W + uSoleil*uRayon*vEch*0.9, 1.0);')
        .replace('#include <fog_vertex>', 'vBrume = W;');
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', `#include <common>
          uniform vec3 uSoleil, uCouleurSoleil; varying vec2 vFondu;
          ${LECTURE}
          ${BRUIT}
          vec3 norImp;`)
        .replace('#include <map_fragment>', `
          float h_ = hh2d(gl_FragCoord.xy);
          if (h_ >= vFondu.x || h_ < vFondu.y) discard;
          vec2 uv = caseUv();
          vec2 dx = dFdx(vUvq*vec2(128.,160.)), dy = dFdy(vUvq*vec2(128.,160.));
          // jamais au-delà du 3e niveau réduit : plus haut, les vues voisines se mélangent et l'arbre devient un rectangle
          float niveau = clamp(0.5*log2(max(dot(dx,dx), dot(dy,dy))) - 0.35, 0.0, 3.0);
          vec4 M = textureLod(tMat, uv, niveau), Nn = textureLod(tNor, uv, niveau);
          if (M.a*(1.0 + niveau*0.10) < 0.45) discard;
          vec4 m = M/max(M.a, .001);
          float genre = Nn.a/max(M.a, .001);
          vec3 n = Nn.rgb/max(M.a, .001)*2.0 - 1.0;
          norImp = vec3(vYaw.x*n.x + vYaw.y*n.z, n.y, -vYaw.y*n.x + vYaw.x*n.z);
          vec3 c;
          float ton = vTon;
          if (genre > .75) {
            float espece = floor(m.b*4.0+.5);
            float t = ton;
            if (espece > 1.5) t = mix(.05, 1.0, smoothstep(.05,.95,ton)); else if (espece > .5) t = ton*.62;
            c = pal(t + m.g - .5);
            if (espece > 1.5) c = mix(c, vec3(.17,.075,.022), .30)*.92;
            if (espece > .5 && espece < 1.5) c *= vec3(1.15,1.15,1.0);
            c *= m.r*2.0*(.74+.48*fract(ton*9.7));
          } else if (genre > .35) {
            vec3 b = m.rgb*m.rgb;
            c = b*mix(vec3(.50,.66,.60), vec3(1.02,.92,.58), smoothstep(.35,.95,ton));
            c = mix(c, vec3(gris(c))*vec3(.95,1.0,.72), .45)*.80;
          } else c = m.rgb*m.rgb*(genre > .1 ? .80+.40*ton : 1.0);
          // grandes plages de clair et de sombre sur la forêt lointaine
          vec2 wp = vMonde.xz*100.0;
          float loin = smoothstep(120.0, 600.0, length(cameraPosition - vMonde));
          c *= mix(1.0, mix(.62,1.22, bn(wp*.000052+19.)*.6+bn(wp*.00018+8.)*.4), loin);
          c *= mix(1.0, .62, nuage(wp)*loin);
          diffuseColor = vec4(c, 1.0);
        `)
        .replace('#include <normal_fragment_maps>', 'normal = normalize((viewMatrix*vec4(norImp, 0.0)).xyz); nonPerturbedNormal = normal;')
        .replace('#include <emissivemap_fragment>', `
          if (genre > .1) {
            float contre = pow(max(dot(normalize(vMonde - cameraPosition), uSoleil), 0.0), 3.0);
            totalEmissiveRadiance += diffuseColor.rgb*uCouleurSoleil*(0.16 + 0.55*contre);
          }`);
    };
    mat.customProgramCacheKey = () => 'imposteur';
    return mat;
  }

  ombre(uniformes) {
    const mat = new THREE.MeshDepthMaterial({ side: THREE.DoubleSide });
    mat.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, uniformes);
      fondu(s);
      s.vertexShader = s.vertexShader
        .replace('#include <common>', '#include <common>\n' + COMMUN)
        .replace('#include <project_vertex>', `
          vec3 W = quadImposteur(instanceMatrix[3].xyz + uSoleil*4000.0);
          ${FONDU_SOMMET}
          vec4 mvPosition = viewMatrix*vec4(W, 1.0);
          gl_Position = (vFondu.x <= 0.0 || vFondu.y >= 1.0) ? vec4(2.,2.,2.,1.) : projectionMatrix*mvPosition;`);
      s.fragmentShader = s.fragmentShader
        .replace('#include <common>', `#include <common>\nvarying vec2 vFondu;\n${LECTURE}`)
        .replace('#include <alphatest_fragment>', 'if (textureLod(tMat, caseUv(), 1.0).a < 0.4) discard;');
    };
    mat.customProgramCacheKey = () => 'imposteur-ombre';
    return mat;
  }

  jette(sauf) {
    for (const [h, f] of this.faits) {
      if (sauf && sauf.has(h)) continue;
      f.cible.dispose(); f.mat.dispose(); f.ombre.dispose(); this.faits.delete(h);
    }
  }
}
