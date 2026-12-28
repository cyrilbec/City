// Les copies (arbres, plantes, rochers, bâtiments) : rangées par cases de 32 m, et recopiées à chaque déplacement dans les InstancedMesh
// du niveau de détail voulu, avec un fondu (tramé) d'un niveau à l'autre. Au-delà d'une centaine de mètres les arbres sont des images à plat.
import * as THREE from 'three';
import { solide, cartes } from './matieres.js';
import { Imposteurs } from './imposteurs.js';

const CASE = 32, DEMI = CASE * 0.71, MARGE = 6;
export const COUCHE_HERBE = 1;          // le couvert bas n'est pas rendu dans le reflet du lac
const BAS = new Set(['herbe', 'fougere', 'caillou', 'canne', 'interieur', 'billon']);
// arbres : [distance, demi-largeur du fondu] entre modèle fin, modèle allégé et image à plat
const ARBRES = { arbre: [[34, 4], [92, 9]], nu: [[34, 4], [92, 9]], arbuste: [[24, 3], [70, 7]], geant: [[60, 6], [170, 14]] };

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
  constructor(renderer, scene, csm, donnees, atlasDe) {
    this.scene = scene; this.csm = csm; this.donnees = donnees; this.atlasDe = atlasDe;
    this.especes = new Map(); this.modeles = new Map();
    this.matSolide = solide(csm);
    this.imposteurs = new Imposteurs(renderer, csm);
    this.dernier = null; this.echelle = 1; this.triangles = 0; this.vues = 0;
  }

  modele(nom, desc) {
    let m = this.modeles.get(nom);
    if (m && m.h === desc.h && m.atlasH === desc.atlas) return m;
    const tampon = this.donnees(desc.h);
    const atlas = desc.atlas ? this.atlasDe(desc.atlas) : null;
    const mat = atlas ? cartes(this.csm, atlas) : null;
    m = { h: desc.h, atlasH: desc.atlas, atlas, desc, mat, niveaux: desc.niveaux.map((n) => ({
      solide: n.solide ? geometrie(tampon, n.solide) : null, cartes: n.cartes ? geometrie(tampon, n.cartes) : null })) };
    this.modeles.set(nom, m);
    return m;
  }

  // manifeste : especes {cle: {n, inst, modele, source?}}, modeles {nom: desc}
  applique(manifeste) {
    const signature = (q) => {
      const d = manifeste.modeles[q.modele], src = q.source && manifeste.modeles[q.source];
      return d ? [q.inst, d.h, d.atlas, src && src.h, src && src.atlas].join() : null;
    };
    for (const [cle, e] of this.especes) {
      const q = manifeste.especes[cle];
      if (!q || signature(q) !== e.signature) { this.jette(e); this.especes.delete(cle); }
    }
    for (const [cle, q] of Object.entries(manifeste.especes)) {
      if (this.especes.has(cle) || !q.n || !signature(q)) continue;
      this.especes.set(cle, this.espece(cle, q, manifeste.modeles, signature(q)));
    }
    this.imposteurs.jette(new Set([...this.modeles.values()].map((m) => m.h)));
    this.dernier = null;
  }

  espece(cle, q, descs, signature) {
    const d = descs[q.modele];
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
    const e = { cle, signature, modele, mats, tons, cases, n, herbe: BAS.has(d.classe), haut: d.haut, niveaux: this.niveaux(q, modele, descs, mats) };
    e.lots = e.niveaux.map(() => null);
    return e;
  }

  // la liste des niveaux : {de, a, fonduDe, fonduA, modele, rang | image}
  niveaux(q, modele, descs, mats) {
    const d = modele.desc, cl = d.classe;
    const image = (source, m16) => ({ image: source, mats: m16 });
    let L;
    if (cl === 'loin') {          // le plan pose déjà des arbres « de loin » : on montre à leur place l'image d'un vrai arbre, à leur taille
      const src = q.source && descs[q.source];
      if (!src) L = [{ rang: 0, de: -1e9, a: 1e9, fd: 0, fa: 0 }];
      else {
        const m = this.modele(q.source, src), m16 = mats.slice();
        const kx = d.rayon / src.rayon, ky = d.haut / src.haut;
        for (let o = 0; o < m16.length; o += 16) for (let k = 0; k < 3; k++) { m16[o + k] *= kx; m16[o + 4 + k] *= ky; m16[o + 8 + k] *= kx; }
        L = this.deux(image(m, m16), -1e9, 1e9, 0, 0);
      }
    } else if (ARBRES[cl]) {
      const [[a, fa], [b, fb]] = ARBRES[cl], fin = d.dist[2] ?? 1e9;
      L = [{ rang: 0, de: -1e9, a, fd: 0, fa },
           { rang: Math.min(1, modele.niveaux.length - 1), de: a, a: b, fd: fa, fa: fb },
           ...this.deux(image(modele, mats), b, fin, fb, fin > 1e8 ? 0 : 30)];
    } else {
      const [a, b, fin] = d.dist, bornes = [-1e9, a, b, fin ?? 1e9], nb = modele.niveaux.length;
      L = [];
      for (let i = 0; i < nb; i++) {
        const de = bornes[i], h = i === nb - 1 ? bornes[3] : bornes[i + 1];
        const f = (x) => (x > 1e8 || x < -1e8 ? 0 : Math.max(2, x * 0.08));
        L.push({ rang: i, de, a: h, fd: f(de), fa: f(h) });
      }
    }
    return L;
  }

  // une image jusqu'à la portée des ombres en porte une ; au-delà, non (même dessin)
  deux(base, de, a, fd, fa) {
    return [{ ...base, de, a: Math.min(a, 270), fd, fa: a < 270 ? fa : 0, ombre: true }, { ...base, de: Math.max(de, 270), a, fd: de > 270 ? fd : 0, fa, ombre: false }]
      .filter((q) => q.a > q.de);
  }

  lot(e, niveau, besoin) {
    let L = e.lots[niveau];
    if (L && L.cap >= besoin) return L;
    const nv = e.niveaux[niveau];
    const cap = Math.min(e.n, Math.ceil(besoin * 1.4) + 32);
    if (L) this.jetteLot(L);
    const mats = new THREE.InstancedBufferAttribute(new Float32Array(cap * 16), 16);
    const tons = new THREE.InstancedBufferAttribute(new Float32Array(cap), 1);
    mats.setUsage(THREE.DynamicDrawUsage); tons.setUsage(THREE.DynamicDrawUsage);
    const k = this.echelle;
    const bande = new THREE.InstancedBufferAttribute(new Float32Array([(nv.de - nv.fd) * k, (nv.de + nv.fd) * k + 1e-3, (nv.a - nv.fa) * k, (nv.a + nv.fa) * k + 1e-3]), 4, false, 1e9);
    L = { cap, mats, tons, objets: [] };
    let parties, image = null;
    if (nv.image) { image = this.imposteurs.pour(nv.image); parties = [[this.imposteurs.quad, image.mat]]; }
    else {
      const g = e.modele.niveaux[nv.rang];
      parties = [[g.solide, this.matSolide], [g.cartes, e.modele.mat]];
    }
    for (const [geo, mat] of parties) {
      if (!geo) continue;
      const copie = new THREE.BufferGeometry();
      copie.index = geo.index;
      for (const [nom, att] of Object.entries(geo.attributes)) copie.setAttribute(nom, att);
      copie.setAttribute('ton', tons);
      copie.setAttribute('bande', bande);
      const m = new THREE.InstancedMesh(copie, mat, cap);
      m.instanceMatrix = mats;
      m.frustumCulled = false; m.matrixAutoUpdate = false;
      m.castShadow = image ? nv.ombre : !e.herbe && niveau < 2; m.receiveShadow = true;
      if (image) m.customDepthMaterial = image.ombre;
      m.renderOrder = niveau;          // du plus proche au plus loin : la profondeur rejette tôt ce qui est caché
      if (e.herbe) m.layers.set(COUCHE_HERBE);
      this.scene.add(m);
      L.objets.push(m);
    }
    L.tri = L.objets.reduce((s, m) => s + m.geometry.index.count / 3, 0);
    e.lots[niveau] = L;
    return L;
  }

  jetteLot(L) { for (const m of L.objets) { this.scene.remove(m); m.geometry.dispose(); m.dispose(); } }

  jette(e) { for (const L of e.lots) if (L) this.jetteLot(L); e.lots = e.lots.map(() => null); }

  // la distance des fondus change (léger / beau) : les lots sont refaits
  regle(echelle) {
    this.echelle = echelle;
    for (const e of this.especes.values()) this.jette(e);
    this.dernier = null;
  }

  vide() {
    for (const e of this.especes.values()) this.jette(e);
    this.especes.clear(); this.modeles.clear(); this.imposteurs.jette();
  }

  // ne refait les lots que si la caméra a assez bougé
  suit(camera, force) {
    const p = camera.position, dir = camera.getWorldDirection(new THREE.Vector3());
    const d0 = this.dernier;
    if (!force && d0 && d0.p.distanceTo(p) < 4 && d0.d.dot(dir) > 0.985) return;
    this.dernier = { p: p.clone(), d: dir.clone() };
    const vue = new THREE.PerspectiveCamera(Math.min(150, camera.fov + 24), camera.aspect * 1.12, camera.near, 30000);
    vue.position.copy(p); vue.quaternion.copy(camera.quaternion); vue.updateMatrixWorld();
    const tronc = new THREE.Frustum().setFromProjectionMatrix(new THREE.Matrix4().multiplyMatrices(vue.projectionMatrix, vue.matrixWorldInverse));
    const boule = new THREE.Sphere();
    const k = this.echelle;
    let triangles = 0, vues = 0;
    for (const e of this.especes.values()) {
      const vus = [];
      const fin = e.niveaux[e.niveaux.length - 1];
      const loin = (fin.a + fin.fa) * k;
      for (const c of e.cases) {
        const d = Math.hypot(c.x - p.x, c.z - p.z);
        if (d - DEMI > loin) continue;
        if (d > 70) {
          boule.center.set(c.x, (c.y0 + c.y1) / 2 + 8, c.z);
          boule.radius = DEMI + (c.y1 - c.y0) / 2 + e.haut + 6;
          if (!tronc.intersectsSphere(boule)) continue;
        }
        vus.push([d, c]);
      }
      vus.sort((u, v) => u[0] - v[0]);
      for (let nv = 0; nv < e.niveaux.length; nv++) {
        const q = e.niveaux[nv];
        const lo = (q.de - q.fd) * k - MARGE, hi = (q.a + q.fa) * k + MARGE;
        const src = q.mats || e.mats;
        const entieres = [], partielles = [];
        let total = 0;
        for (const [d, c] of vus) {
          if (d - DEMI > hi || d + DEMI < lo) continue;
          if (d - DEMI >= lo && d + DEMI <= hi) entieres.push(c); else partielles.push(c);
          total += c.n;
        }
        if (!total) { if (e.lots[nv]) for (const m of e.lots[nv].objets) { m.count = 0; m.visible = false; } continue; }
        const L = this.lot(e, nv, total);
        const M = L.mats.array, T = L.tons.array;
        let o = 0;
        for (const c of entieres) {
          M.set(src.subarray(c.debut * 16, (c.debut + c.n) * 16), o * 16);
          T.set(e.tons.subarray(c.debut, c.debut + c.n), o);
          o += c.n;
        }
        const lo2 = lo > 0 ? lo * lo : -1, hi2 = hi * hi;
        for (const c of partielles) for (let i = c.debut; i < c.debut + c.n; i++) {
          const dx = src[i * 16 + 12] - p.x, dz = src[i * 16 + 14] - p.z, d2 = dx * dx + dz * dz;
          if (d2 < lo2 || d2 > hi2) continue;
          for (let j = 0; j < 16; j++) M[o * 16 + j] = src[i * 16 + j];
          T[o++] = e.tons[i];
        }
        L.mats.clearUpdateRanges(); L.mats.addUpdateRange(0, o * 16); L.mats.needsUpdate = true;
        L.tons.clearUpdateRanges(); L.tons.addUpdateRange(0, o); L.tons.needsUpdate = true;
        for (const m of L.objets) { m.count = o; m.visible = o > 0; }
        triangles += o * L.tri; vues += o;
      }
    }
    this.triangles = triangles; this.vues = vues;
  }
}
