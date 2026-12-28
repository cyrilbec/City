// Le terrain : grilles d'altitude découpées en tuiles de 64 cases, chacune en plusieurs finesses ; seules les tuiles changées sont refaites.
import * as THREE from 'three';
import { sol } from './matieres.js';

const CASES = 64;

function hauteur(g, i, j) {
  return g.H[Math.min(g.ny - 1, Math.max(0, j)) * g.nx + Math.min(g.nx - 1, Math.max(0, i))];
}

function geometrie(g, i0, j0, pas) {
  const I = [], J = [];
  const i1 = Math.min(i0 + CASES, g.nx - 1), j1 = Math.min(j0 + CASES, g.ny - 1);
  for (let i = i0; i < i1; i += pas) I.push(i);
  I.push(i1);
  for (let j = j0; j < j1; j += pas) J.push(j);
  J.push(j1);
  const w = I.length, h = J.length, bord = 2 * (w + h);
  const P = new Float32Array((w * h + bord) * 3), N = new Float32Array((w * h + bord) * 3);
  const sommet = (k, i, j, dz) => {
    P[k * 3] = g.x0 + i * g.pas; P[k * 3 + 1] = hauteur(g, i, j) - dz; P[k * 3 + 2] = -(g.y0 + j * g.pas);
    const dx = (hauteur(g, i + 1, j) - hauteur(g, i - 1, j)) / (2 * g.pas), dy = (hauteur(g, i, j + 1) - hauteur(g, i, j - 1)) / (2 * g.pas);
    const l = Math.hypot(dx, dy, 1);
    N[k * 3] = -dx / l; N[k * 3 + 1] = 1 / l; N[k * 3 + 2] = dy / l;
  };
  for (let b = 0; b < h; b++) for (let a = 0; a < w; a++) sommet(b * w + a, I[a], J[b], 0);
  const idx = [];
  for (let b = 0; b + 1 < h; b++) for (let a = 0; a + 1 < w; a++) {
    const p = b * w + a;
    idx.push(p, p + 1, p + w + 1, p, p + w + 1, p + w);
  }
  // jupe sous le pourtour : cache les jours entre deux finesses
  const tour = [];
  for (let a = 0; a < w; a++) tour.push(a);
  for (let b = 1; b < h; b++) tour.push(b * w + w - 1);
  for (let a = w - 2; a >= 0; a--) tour.push((h - 1) * w + a);
  for (let b = h - 2; b > 0; b--) tour.push(b * w);
  let k = w * h;
  for (const s of tour) { sommet(k, I[s % w], J[(s / w) | 0], g.pas * pas * 1.5); k++; }
  for (let t = 0; t < tour.length; t++) {
    const u = (t + 1) % tour.length;
    idx.push(tour[t], w * h + t, w * h + u, tour[t], w * h + u, tour[u]);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(P, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(N, 3));
  geo.setIndex(idx);
  geo.computeBoundingSphere();
  return geo;
}

function texture(donnees, nx, ny, format) {
  const t = new THREE.DataTexture(donnees, nx, ny, format);
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true;
  return t;
}

export class Terrain {
  constructor(scene, csm) {
    this.scene = scene; this.csm = csm; this.grilles = [];
    this.groupe = new THREE.Group(); scene.add(this.groupe);
  }

  // desc : manifeste.terrain ; donnees(h) : ArrayBuffer ; altitudes : [résineux, dénudé]
  applique(desc, donnees, altitudes, regles) {
    const nouvelles = desc.map((d, n) => {
      const vieux = this.grilles[n];
      const forme = (a) => a && [a.nx, a.ny, a.x0, a.y0, a.pas, JSON.stringify(a.trou)].join();
      if (vieux && forme(vieux) === forme(d) && vieux.h === d.h && vieux.masques === d.masques) return vieux;
      const g = { ...d, H: new Float32Array(donnees(d.h)), resineux: altitudes[0], denude: altitudes[1], regles };
      const M = d.masques ? new Uint8Array(donnees(d.masques)) : new Uint8Array(4);
      const memeForme = vieux && forme(vieux) === forme(d);
      g.modif = new Uint8Array(g.nx * g.ny);
      if (memeForme) {
        for (let k = 0; k < g.H.length; k++) g.modif[k] = Math.abs(g.H[k] - vieux.H[k]) > 0.05 ? 255 : 0;
        vieux.texMasques.image.data.set(M); vieux.texMasques.needsUpdate = true;
        vieux.texModif.image.data.set(g.modif); vieux.texModif.needsUpdate = true;
        g.texMasques = vieux.texMasques; g.texModif = vieux.texModif; g.mat = vieux.mat; g.tuiles = vieux.tuiles;
      } else {
        if (vieux) this.jette(vieux);
        g.texMasques = d.masques ? texture(M.slice(), g.nx, g.ny, THREE.RGBAFormat) : texture(M, 1, 1, THREE.RGBAFormat);
        g.texModif = texture(g.modif.slice(), g.nx, g.ny, THREE.RedFormat);
        g.mat = sol(this.csm, g);
        g.tuiles = new Map();
      }
      for (let j0 = 0; j0 < g.ny - 1; j0 += CASES) for (let i0 = 0; i0 < g.nx - 1; i0 += CASES) {
        const x0 = g.x0 + i0 * g.pas, y0 = g.y0 + j0 * g.pas, x1 = x0 + CASES * g.pas, y1 = y0 + CASES * g.pas;
        if (g.trou && x0 >= g.trou[0] && y0 >= g.trou[1] && x1 <= g.trou[2] && y1 <= g.trou[3]) continue;
        const cle = i0 + ',' + j0;
        const t = g.tuiles.get(cle);
        if (t && memeForme && !this.change(g, vieux, i0, j0)) continue;
        if (t) this.jetteTuile(t);
        const lod = new THREE.LOD();
        const cx = (x0 + x1) / 2, cz = -(y0 + y1) / 2;
        const niveaux = n === 0 ? [[1, 0], [2, 260], [4, 600], [8, 1200]] : [[1, 0], [2, 1600], [4, 4000]];
        for (const [pas, dist] of niveaux) {
          const geo = geometrie(g, i0, j0, pas);
          geo.translate(-cx, 0, -cz);
          const m = new THREE.Mesh(geo, g.mat);
          m.receiveShadow = true; m.castShadow = n === 0 && pas >= 1;
          m.matrixAutoUpdate = false;
          lod.addLevel(m, dist);
        }
        lod.position.set(cx, 0, cz);
        this.groupe.add(lod);
        g.tuiles.set(cle, lod);
      }
      return g;
    });
    for (let n = nouvelles.length; n < this.grilles.length; n++) this.jette(this.grilles[n]);
    this.grilles = nouvelles;
  }

  change(g, v, i0, j0) {
    for (let j = Math.max(0, j0 - 1); j <= Math.min(g.ny - 1, j0 + CASES + 1); j++)
      for (let i = Math.max(0, i0 - 1); i <= Math.min(g.nx - 1, i0 + CASES + 1); i++)
        if (g.H[j * g.nx + i] !== v.H[j * g.nx + i]) return true;
    return false;
  }

  jetteTuile(lod) {
    for (const l of lod.levels) l.object.geometry.dispose();
    this.groupe.remove(lod);
  }

  jette(g) {
    for (const t of g.tuiles.values()) this.jetteTuile(t);
    g.tuiles.clear(); g.mat.dispose(); g.texMasques.dispose(); g.texModif.dispose();
  }

  vide() { for (const g of this.grilles) this.jette(g); this.grilles = []; }

  // altitude du sol au point (x, y) du plan : la grille la plus fine qui le couvre
  sol(x, y) {
    for (const g of this.grilles) {
      const fx = (x - g.x0) / g.pas, fy = (y - g.y0) / g.pas;
      if (fx >= 0 && fy >= 0 && fx < g.nx - 1 && fy < g.ny - 1) {
        const i = fx | 0, j = fy | 0, a = fx - i, b = fy - j, k = j * g.nx + i;
        return (g.H[k] * (1 - a) + g.H[k + 1] * a) * (1 - b) + (g.H[k + g.nx] * (1 - a) + g.H[k + g.nx + 1] * a) * b;
      }
    }
    return 0;
  }
}
