// Les copies (arbres, plantes, rochers, bâtiments) : rangées par cases de 32 m, et recopiées à chaque déplacement dans les InstancedMesh
// du niveau de détail voulu. Un niveau = une partie solide et une partie « cartes » qui partagent les mêmes matrices.
import * as THREE from 'three';
import { solide, cartes } from './matieres.js';

const CASE = 32;
export const COUCHE_HERBE = 1;          // le couvert bas n'est pas rendu dans le reflet du lac

function geometrie(tampon, p) {
  const { o, nv, ni } = p;
  const g = new THREE.BufferGeometry();
  let q = o;
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(tampon, q, nv * 3), 3)); q += nv * 12;
  g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(tampon, q, nv * 2), 2)); q += nv * 8;
  g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(tampon, q, nv * 4), 4, true)); q += nv * 4;
  g.setAttribute('cg', new THREE.BufferAttribute(new Uint8Array(tampon, q, nv * 4), 4, true)); q += nv * 4;
  g.setAttribute('par', new THREE.BufferAttribute(new Uint8Array(tampon, q, nv * 4), 4, true)); q += nv * 4;
  g.setIndex(new THREE.BufferAttribute(new Uint32Array(tampon, q, ni), 1));
  g.computeBoundingSphere();
  return g;
}

export class Flore {
  constructor(scene, csm, donnees, atlasDe) {
    this.scene = scene; this.csm = csm; this.donnees = donnees; this.atlasDe = atlasDe;
    this.especes = new Map(); this.modeles = new Map();
    this.matSolide = solide(csm);
    this.dernier = null; this.echelle = 1; this.triangles = 0; this.vues = 0;
  }

  modele(nom, desc) {
    let m = this.modeles.get(nom);
    if (m && m.h === desc.h && m.atlasH === desc.atlas) return m;
    const tampon = this.donnees(desc.h);
    const mat = desc.atlas ? cartes(this.csm, this.atlasDe(desc.atlas)) : null;
    m = { h: desc.h, atlasH: desc.atlas, desc, mat, niveaux: desc.niveaux.map((n) => ({
      solide: n.solide ? geometrie(tampon, n.solide) : null, cartes: n.cartes ? geometrie(tampon, n.cartes) : null })) };
    this.modeles.set(nom, m);
    return m;
  }

  // manifeste : especes {cle: {n, inst, modele}}, modeles {nom: desc}
  applique(manifeste) {
    for (const [cle, e] of this.especes) {
      const q = manifeste.especes[cle];
      const d = q && manifeste.modeles[q.modele];
      if (!q || !d || q.inst !== e.inst || d.h !== e.modeleH || d.atlas !== e.atlas) { this.jette(e); this.especes.delete(cle); }
    }
    for (const [cle, q] of Object.entries(manifeste.especes)) {
      const d = manifeste.modeles[q.modele];
      if (!d || this.especes.has(cle) || !q.n) continue;
      this.especes.set(cle, this.espece(cle, q, d));
    }
    this.dernier = null;
  }

  espece(cle, q, d) {
    const a = new Float32Array(this.donnees(q.inst)), n = a.length / 8;
    const cles = new Int32Array(n), ordre = new Uint32Array(n);
    for (let i = 0; i < n; i++) {
      cles[i] = (Math.floor(a[i * 8 + 1] / CASE) + 4096) * 8192 + Math.floor(a[i * 8] / CASE) + 4096;
      ordre[i] = i;
    }
    ordre.sort((u, v) => cles[u] - cles[v]);
    const mats = new Float32Array(n * 16), tons = new Float32Array(n), cases = [];
    const M = new THREE.Matrix4(), p = new THREE.Vector3(), s = new THREE.Vector3(), r = new THREE.Quaternion(), r2 = new THREE.Quaternion();
    const Y = new THREE.Vector3(0, 1, 0), Zx = new THREE.Vector3(0, 0, 1);
    let c = null;
    for (let k = 0; k < n; k++) {
      const i = ordre[k] * 8;
      p.set(a[i], a[i + 2], -a[i + 1]);
      r.setFromAxisAngle(Y, a[i + 3]);
      if (a[i + 6]) r.multiply(r2.setFromAxisAngle(Zx, a[i + 6]));
      s.set(a[i + 4] * a[i + 7], a[i + 4], a[i + 4]);
      M.compose(p, r, s).toArray(mats, k * 16);
      tons[k] = a[i + 5];
      if (!c || cles[ordre[k]] !== c.cle) {
        c = { cle: cles[ordre[k]], x: (Math.floor(a[i] / CASE) + 0.5) * CASE, z: -(Math.floor(a[i + 1] / CASE) + 0.5) * CASE, y0: a[i + 2], y1: a[i + 2], debut: k, n: 0 };
        cases.push(c);
      }
      c.n++; c.y0 = Math.min(c.y0, a[i + 2]); c.y1 = Math.max(c.y1, a[i + 2]);
    }
    const modele = this.modele(q.modele, d);
    return { cle, inst: q.inst, modeleH: d.h, atlas: d.atlas, modele, mats, tons, cases, n, lots: modele.niveaux.map(() => null),
             herbe: d.classe === 'herbe' || d.classe === 'fougere' || d.classe === 'caillou' };
  }

  lot(e, niveau, besoin) {
    let L = e.lots[niveau];
    if (L && L.cap >= besoin) return L;
    const cap = Math.min(e.n, Math.ceil(besoin * 1.4) + 32);
    if (L) this.jetteLot(L);
    const mats = new THREE.InstancedBufferAttribute(new Float32Array(cap * 16), 16);
    const tons = new THREE.InstancedBufferAttribute(new Float32Array(cap), 1);
    mats.setUsage(THREE.DynamicDrawUsage); tons.setUsage(THREE.DynamicDrawUsage);
    const g = e.modele.niveaux[niveau];
    L = { cap, mats, tons, objets: [] };
    for (const [geo, mat] of [[g.solide, this.matSolide], [g.cartes, e.modele.mat]]) {
      if (!geo) continue;
      const copie = new THREE.BufferGeometry();
      copie.index = geo.index;
      for (const [nom, att] of Object.entries(geo.attributes)) copie.setAttribute(nom, att);
      copie.setAttribute('ton', tons);
      const m = new THREE.InstancedMesh(copie, mat, cap);
      m.instanceMatrix = mats;
      m.frustumCulled = false; m.matrixAutoUpdate = false;
      m.castShadow = !e.herbe && niveau < 2; m.receiveShadow = true;
      if (e.herbe) m.layers.set(COUCHE_HERBE);
      this.scene.add(m);
      L.objets.push(m);
    }
    e.lots[niveau] = L;
    return L;
  }

  jetteLot(L) { for (const m of L.objets) { this.scene.remove(m); m.geometry.dispose(); m.dispose(); } }

  jette(e) { for (const L of e.lots) if (L) this.jetteLot(L); e.lots = e.lots.map(() => null); }

  vide() {
    for (const e of this.especes.values()) this.jette(e);
    this.especes.clear(); this.modeles.clear();
  }

  // choisit pour chaque case le niveau de détail ; ne refait les lots que si la caméra a assez bougé
  suit(camera, force) {
    const p = camera.position, dir = camera.getWorldDirection(new THREE.Vector3());
    const d0 = this.dernier;
    if (!force && d0 && d0.p.distanceTo(p) < 4 && d0.d.dot(dir) > 0.985) return;
    this.dernier = { p: p.clone(), d: dir.clone() };
    const vue = new THREE.PerspectiveCamera(Math.min(150, camera.fov + 24), camera.aspect * 1.12, camera.near, 30000);
    vue.position.copy(p); vue.quaternion.copy(camera.quaternion); vue.updateMatrixWorld();
    const tronc = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(vue.projectionMatrix, vue.matrixWorldInverse));
    const boule = new THREE.Sphere(), choix = [];
    let triangles = 0, vues = 0;
    for (const e of this.especes.values()) {
      const [a, b, fin] = e.modele.desc.dist;
      const k = this.echelle, nb = e.lots.length;
      const listes = Array.from({ length: nb }, () => []), tailles = new Array(nb).fill(0);
      for (const c of e.cases) {
        const dx = c.x - p.x, dz = c.z - p.z, dy = Math.max(0, c.y0 - p.y, p.y - c.y1 - 20);
        const d = Math.max(0, Math.hypot(dx, dy, dz) - CASE * 0.5);
        if (fin !== null && d > fin * k) continue;
        if (d > 80) {
          boule.center.set(c.x, (c.y0 + c.y1) / 2 + 8, c.z);
          boule.radius = CASE * 0.75 + (c.y1 - c.y0) / 2 + e.modele.desc.haut;
          if (!tronc.intersectsSphere(boule)) continue;
        }
        const nv = Math.min(nb - 1, d < a * k ? 0 : d < b * k ? 1 : 2);
        listes[nv].push(c); tailles[nv] += c.n;
      }
      for (let nv = 0; nv < nb; nv++) {
        const total = tailles[nv];
        if (!total) { if (e.lots[nv]) for (const m of e.lots[nv].objets) { m.count = 0; m.visible = false; } continue; }
        const L = this.lot(e, nv, total);
        const M = L.mats.array, T = L.tons.array;
        let o = 0;
        for (const c of listes[nv]) {
          M.set(e.mats.subarray(c.debut * 16, (c.debut + c.n) * 16), o * 16);
          T.set(e.tons.subarray(c.debut, c.debut + c.n), o);
          o += c.n;
        }
        L.mats.clearUpdateRanges(); L.mats.addUpdateRange(0, o * 16); L.mats.needsUpdate = true;
        L.tons.clearUpdateRanges(); L.tons.addUpdateRange(0, o); L.tons.needsUpdate = true;
        for (const m of L.objets) { m.count = o; m.visible = true; triangles += o * m.geometry.index.count / 3; }
        vues += o;
      }
    }
    this.triangles = triangles; this.vues = vues;
  }
}
