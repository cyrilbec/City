// L'eau : le lac qui reflète, le torrent et les ruisseaux, la cascade et ses embruns.
import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { U, BRUIT } from './matieres.js';

function geometrie(tampon, d) {
  const g = new THREE.BufferGeometry();
  let q = 0;
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(tampon, q, d.nv * 3), 3)); q += d.nv * 12;
  g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(tampon, q, d.nv * 2), 2)); q += d.nv * 8;
  g.setAttribute('col', new THREE.BufferAttribute(new Float32Array(tampon, q, d.nv * 3), 3)); q += d.nv * 12;
  g.setIndex(new THREE.BufferAttribute(new Uint32Array(tampon, q, d.ni), 1));
  g.computeVertexNormals();
  return g;
}

const LAC = {
  uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { color: { value: new THREE.Color() }, tDiffuse: { value: null }, textureMatrix: { value: null } }]),
  vertexShader: `
    attribute vec3 col;
    uniform mat4 textureMatrix;
    varying vec4 vRefl; varying vec3 vPos; varying vec3 vCol;
    #include <common>
    #include <fog_pars_vertex>
    #include <logdepthbuf_pars_vertex>
    void main() {
      vec3 transformed = position;
      vRefl = textureMatrix * vec4(position, 1.0);
      vPos = (modelMatrix * vec4(position, 1.0)).xyz; vCol = col;
      vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
      gl_Position = projectionMatrix * mvPosition;
      #include <logdepthbuf_vertex>
      #include <fog_vertex>
    }`,
  fragmentShader: `
    uniform vec3 color; uniform sampler2D tDiffuse;
    uniform float uTemps; uniform vec3 uSoleil, uCouleurSoleil;
    varying vec4 vRefl; varying vec3 vPos; varying vec3 vCol;
    #include <common>
    #include <fog_pars_fragment>
    #include <logdepthbuf_pars_fragment>
    ${BRUIT}
    vec2 gr(vec2 p){ float e=.1; float a=bn(p); return vec2(bn(p+vec2(e,0.))-a, bn(p+vec2(0.,e))-a)/e; }
    void main() {
      #include <logdepthbuf_fragment>
      vec2 p = vPos.xz; vec3 v = cameraPosition - vPos; float d = length(v); v /= d;
      float risee = smoothstep(.50,.72, bn(p*.011+vec2(uTemps*.011,0.))*.65+bn(p*.037-vec2(0.,uTemps*.017))*.35);
      vec2 n = gr(p*.55+vec2(uTemps*.11,uTemps*.07))*.0045 + gr(p*1.9+vec2(-uTemps*.23,uTemps*.19))*.003*clamp(1.-d/60.,0.,1.);
      n += (gr(p*2.6+vec2(uTemps*.9,uTemps*.4))*.016+gr(p*6.1-vec2(uTemps*1.1,0.))*.009)*risee*clamp(1.-d/90.,0.,1.);
      vec3 N = normalize(vec3(-n.x, 1.0, -n.y));
      float fres = .025 + .975*pow(1.0 - clamp(dot(N, v), 0., 1.), 5.0);
      vec4 uv = vRefl; uv.xy += n * uv.w * vec2(1.4, 3.2) * clamp(30./d, .12, 1.0);
      vec3 reflet = texture2DProj(tDiffuse, uv).rgb;
      vec3 fond = mix(vec3(.10,.075,.035), vec3(.006,.012,.012), smoothstep(0.0, .45, vCol.r));
      vec3 c = mix(fond * (.5 + uCouleurSoleil*.5), reflet * .92, clamp(fres*1.25 + .12, 0., 1.));
      vec3 h = normalize(v + uSoleil);
      c += uCouleurSoleil * pow(max(dot(N, h), 0.), 900.0) * 14.0;
      gl_FragColor = vec4(c, mix(.55, 1.0, max(smoothstep(.0,.12, vCol.r), fres)));
      #include <fog_fragment>
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
};

function courante(csm, cle, corps, opacite) {
  const m = new THREE.MeshStandardMaterial({ roughness: 0.08, metalness: 0, transparent: true, depthWrite: false, side: THREE.DoubleSide });
  if (csm) csm.setupMaterial(m);
  const avant = m.onBeforeCompile;
  m.onBeforeCompile = (s, r) => {
    if (csm) avant.call(m, s, r);
    s.uniforms.uTemps = U.temps;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 col; varying vec3 vCol; varying vec2 vQ;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n vCol = col; vQ = uv;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nuniform float uTemps; varying vec3 vCol; varying vec2 vQ;\n${BRUIT}`)
      .replace('#include <map_fragment>', corps);
  };
  m.customProgramCacheKey = () => cle;
  return m;
}

const TORRENT = `
  float pot = vCol.r; vec2 q = vQ;
  vec2 def = vec2(bn(q*1.7+vec2(0.,-uTemps*1.6)), bn(q*1.7+vec2(5.2,-uTemps*1.6)))-.5;
  float mo = bn((q+vec2(0.,-uTemps*1.3)+def*.45)*vec2(5.5,4.0));
  float nappe = bn((q+vec2(0.,-uTemps*1.35))*vec2(1.8,1.1)+def)*.6+bn((q+vec2(0.,-uTemps*1.9))*vec2(5.0,3.4))*.4;
  float mousse = smoothstep(.30,.78, pot*1.15 + (mo-.55)*.75 + (nappe-.55)*.9)*smoothstep(.06,.30,pot);
  float bord = smoothstep(.75, 1.0, vCol.g);
  diffuseColor.rgb = mix(vec3(.022,.020,.009), vec3(.62,.66,.68)*(.6+.55*nappe), mousse);
  diffuseColor.a = mix(mix(.48, .95, mousse), 0.0, bord*(1.0-mousse));
`;
const VOILES = `
  float coeur = vCol.r, ecume = vCol.g, coule = vCol.b; vec2 q = vQ;
  float v = coule > .5 ? 1.6 : 4.2;
  float def = bn(vec2(q.x*2.5, q.y*.5 - uTemps*v*.3));
  float fil = bn(vec2(q.x*8.0 + def*2.4, q.y*.34 - uTemps*v*.38));
  float fin = bn(vec2(q.x*23.0 + def*3.0, q.y*1.05 - uTemps*v*1.15));
  float brin = smoothstep(.40,.70, fil*.60 + fin*.40);
  float a = smoothstep(0.0, .55, coeur) * (0.14 + 0.82*brin) + ecume*0.55*(0.35 + 0.9*fin);
  diffuseColor.rgb = mix(vec3(.16,.22,.23), vec3(.90,.93,.95), clamp(brin*.85 + ecume*.8, 0., 1.));
  diffuseColor.a = clamp(a, 0., .95);
`;

// le reflet refait toute la scène : seulement quand le lac est à l'image, et une image sur deux
function econome(lac, P) {
  const reflete = lac.onBeforeRender.bind(lac);
  const points = [];
  for (let i = 0; i < P.length; i += 3 * 37) points.push(new THREE.Vector3(P[i], 0, -P[i + 1]));
  const q = new THREE.Vector3(), M = new THREE.Matrix4();
  let n = 0;
  lac.onBeforeRender = (renderer, scene, camera) => {
    M.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
    const vu = points.some((p) => {
      q.copy(p).applyMatrix4(M);
      return Math.abs(q.x) < 1.15 && Math.abs(q.y) < 1.15 && q.z < 1 && p.distanceToSquared(camera.position) < 810000;
    });
    if (vu && (n++ % 2 === 0)) reflete(renderer, scene, camera);
  };
}

function embruns(liste) {
  const P = [], D = [];
  let graine = 7;
  const alea = () => ((graine = (graine * 48271) % 2147483647) / 2147483647);
  for (const e of liste) for (let i = 0; i < e.n * 2.2; i++) {
    const a = alea() * 6.283, r = Math.sqrt(alea()) * e.r;
    P.push(e.p[0] + r * Math.cos(a), e.p[2], -(e.p[1] + r * Math.sin(a)));
    D.push(e.h * (0.4 + alea() * 0.6), alea());
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3));
  g.setAttribute('d', new THREE.Float32BufferAttribute(D, 2));
  const m = new THREE.ShaderMaterial({
    uniforms: { uTemps: U.temps, uCouleurSoleil: U.couleurSoleil, uHaut: { value: innerHeight } }, transparent: true, depthWrite: false,
    vertexShader: `attribute vec2 d; uniform float uTemps, uHaut; varying float vA;
      void main(){ float u = fract(uTemps*(.25+.25*d.y) + d.y*7.0); vec3 p = position;
        p.x += sin(d.y*40.0)*u*1.3; p.z += cos(d.y*31.0)*u*1.3; p.y += d.x*sin(u*2.6);
        vec4 mv = modelViewMatrix*vec4(p,1.0); gl_Position = projectionMatrix*mv;
        float t = 1.0 + 3.4*u; gl_PointSize = min(220.0, t*uHaut*.5*projectionMatrix[1][1]/-mv.z); vA = sin(u*3.14159)*.15*smoothstep(1.0, 8.0, -mv.z); }`,
    fragmentShader: `uniform vec3 uCouleurSoleil; varying float vA;
      void main(){ float r = length(gl_PointCoord-.5)*2.0; float a = vA*smoothstep(1.0,.1,r); if(a<.004) discard;
        gl_FragColor = vec4(vec3(.62,.66,.70)*(.6+uCouleurSoleil*.7), a);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const pts = new THREE.Points(g, m);
  pts.frustumCulled = false; pts.layers.set(1);
  return pts;
}

export class Eau {
  constructor(scene, csm) {
    this.scene = scene; this.cle = null; this.objets = [];
    this.torrent = courante(csm, 'torrent', TORRENT);
    this.voiles = courante(csm, 'voiles', VOILES);
    this.voiles.roughness = 0.35; this.voiles.emissive = new THREE.Color(0.025, 0.03, 0.035);
    this.torrent.envMapIntensity = 0.5;
  }

  applique(manifeste, donnees, qualite) {
    const cle = JSON.stringify([manifeste.eau, manifeste.embruns, qualite]);
    if (cle === this.cle) return;
    this.vide(); this.cle = cle;
    const e = manifeste.eau;
    const ajoute = (o) => { this.scene.add(o); this.objets.push(o); return o; };
    if (e.lac && e.lac.ni) {
      const t = donnees(e.lac.h), n = e.lac.nv;
      const g = new THREE.BufferGeometry();
      g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(t, 0, n * 3), 3));
      g.setAttribute('col', new THREE.BufferAttribute(new Float32Array(t, n * 12, n * 3), 3));
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(t, n * 24, e.lac.ni), 1));
      const taille = qualite === 'beau' ? 1 : 0.5;
      const lac = new Reflector(g, { shader: LAC, clipBias: 0.02, multisample: 0,
        textureWidth: Math.max(256, (innerWidth * taille * 0.7) | 0), textureHeight: Math.max(256, (innerHeight * taille * 0.7) | 0) });
      lac.material.fog = true; lac.material.transparent = true;
      Object.assign(lac.material.uniforms, { uTemps: U.temps, uSoleil: U.soleil, uCouleurSoleil: U.couleurSoleil });
      lac.rotation.x = -Math.PI / 2; lac.position.y = 0.03;
      econome(lac, new Float32Array(t, 0, n * 3));
      ajoute(lac);
    }
    for (const [d, mat] of [[e.rivieres, this.torrent], [e.chute && e.chute.vasque, this.torrent], [e.chute && e.chute.voiles, this.voiles]]) {
      if (!d) continue;
      const m = new THREE.Mesh(geometrie(donnees(d.h), d), mat);
      m.receiveShadow = true; m.renderOrder = mat === this.voiles ? 2 : 1;
      ajoute(m);
    }
    if (manifeste.embruns.length) ajoute(embruns(manifeste.embruns));
  }

  vide() {
    for (const o of this.objets) {
      this.scene.remove(o); o.geometry.dispose();
      if (o.isReflector) o.dispose();
    }
    this.objets = []; this.cle = null;
  }
}
