// Se déplacer : à pied (yeux à 1,70 m, collé au sol, arrêté par les murs) ou en vol libre. Les touches sont lues par leur place
// sur le clavier (event.code) : ZQSD en AZERTY, WASD en QWERTY.
import * as THREE from 'three';

const OEIL = 1.7;
const LISSAGE = 0.02;          // s : efface les à-coups de la souris sans retard sensible

export class Marche {
  constructor(camera, terrain) {
    this.camera = camera; this.terrain = terrain;
    this.cap = 90; this.tangage = 0; this.vol = false; this.touches = new Set(); this.boites = [];
    this.facteur = 1; this.pieds = 0; this.sous = 0;
    addEventListener('keydown', (e) => { if (!e.ctrlKey && !e.metaKey && e.target.tagName !== 'INPUT') { this.touches.add(e.code); if (e.code === 'Space') e.preventDefault(); } });
    addEventListener('keyup', (e) => this.touches.delete(e.code));
    addEventListener('blur', () => this.touches.clear());
    this.resteCap = 0; this.resteTangage = 0;
  }

  // tourner la tête (degrés) : le mouvement est gardé, puis rendu en douceur par avance()
  regarde(dcap, dtangage) {
    this.resteCap += dcap;
    this.resteTangage = Math.max(-89, Math.min(89, this.tangage + this.resteTangage + dtangage)) - this.tangage;
  }

  tourne(dt) {
    const k = 1 - Math.exp(-dt / LISSAGE), c = this.resteCap * k, t = this.resteTangage * k;
    this.cap += c; this.resteCap -= c;
    this.tangage += t; this.resteTangage -= t;
  }

  // position dans le plan (x, y, z des yeux)
  get p() { const q = this.camera.position; return [q.x, -q.z, q.y]; }

  place(x, y, z, cap, tangage) {
    this.camera.position.set(x, z, -y);
    this.resteCap = this.resteTangage = 0;
    if (cap !== undefined) this.cap = cap;
    if (tangage !== undefined) this.tangage = tangage;
    const sol = this.sol(x, y, z - OEIL);
    this.sous = sol;
    this.vol = z - sol > OEIL + 1.2 || z - sol < OEIL - 1.0;
    this.pieds = z - OEIL;
    this.oriente();
  }

  oriente() {
    this.camera.rotation.set(THREE.MathUtils.degToRad(this.tangage), THREE.MathUtils.degToRad(this.cap - 90), 0, 'YXZ');
  }

  // sol : le terrain, ou le dessus d'une boîte (plancher, pont, marche) à portée de pied
  sol(x, y, pieds) {
    let s = this.terrain.sol(x, y);
    for (const b of this.boites) {
      const [bx, by, bz, hx, hy, hz, lacet = 0, incl = 0] = b;
      const dx = x - bx, dy = y - by;
      if (Math.abs(dx) > hx + hy || Math.abs(dy) > hx + hy) continue;
      const c = Math.cos(lacet), sn = Math.sin(lacet), u = dx * c + dy * sn, v = -dx * sn + dy * c;
      if (Math.abs(u) > hx || Math.abs(v) > hy) continue;
      const dessus = bz + hz + u * Math.tan(incl);
      if (dessus > s && dessus <= pieds + 0.7) s = dessus;
    }
    return s;
  }

  murs(p, pieds) {
    const R = 0.3;
    for (const b of this.boites) {
      const [bx, by, bz, hx, hy, hz, lacet = 0] = b;
      const dx = p.x - bx, dy = -p.z - by;
      if (Math.abs(dx) > hx + hy + R || Math.abs(dy) > hx + hy + R) continue;
      if (bz + hz <= pieds + 0.55 || bz - hz >= pieds + OEIL) continue;
      const c = Math.cos(lacet), sn = Math.sin(lacet);
      let u = dx * c + dy * sn, v = -dx * sn + dy * c;
      const eu = hx + R - Math.abs(u), ev = hy + R - Math.abs(v);
      if (eu <= 0 || ev <= 0) continue;
      if (eu < ev) u += Math.sign(u || 1) * eu; else v += Math.sign(v || 1) * ev;
      p.x = bx + u * c - v * sn; p.z = -(by + u * sn + v * c);
    }
  }

  // après une mise à jour : si le sol est monté, on remonte avec lui
  releve() {
    const [x, y, z] = this.p;
    const sol = this.sol(x, y, this.pieds);
    if (!this.vol) { this.camera.position.y += sol - this.sous; this.pieds += sol - this.sous; }
    else if (z < sol + OEIL) this.camera.position.y = sol + OEIL;
    this.sous = sol;
  }

  avance(dt) {
    this.tourne(dt);
    const t = this.touches, p = this.camera.position;
    const a = (t.has('KeyW') || t.has('ArrowUp') ? 1 : 0) - (t.has('KeyS') || t.has('ArrowDown') ? 1 : 0);
    const c = (t.has('KeyD') || t.has('ArrowRight') ? 1 : 0) - (t.has('KeyA') || t.has('ArrowLeft') ? 1 : 0);
    const monte = (t.has('Space') ? 1 : 0) - (t.has('KeyC') ? 1 : 0);
    const vite = t.has('ShiftLeft') || t.has('ShiftRight');
    const v = (this.vol ? (vite ? 90 : 22) : (vite ? 11 : 3.6)) * this.facteur * dt;
    const cap = THREE.MathUtils.degToRad(this.cap), tg = this.vol ? THREE.MathUtils.degToRad(this.tangage) : 0;
    if (a || c) {
      p.x += (Math.cos(cap) * Math.cos(tg) * a + Math.sin(cap) * c) * v;
      p.z -= (Math.sin(cap) * Math.cos(tg) * a - Math.cos(cap) * c) * v;
      p.y += Math.sin(tg) * a * v;
    }
    if (this.vol) {
      p.y += monte * v;
      const sol = this.terrain.sol(p.x, -p.z);
      p.y = Math.max(p.y, sol + 0.35);
      this.pieds = p.y - OEIL; this.sous = this.sol(p.x, -p.z, this.pieds);
    } else if (a || c || Math.abs(p.y - this.sous - OEIL) > 0.001) {
      this.murs(p, this.pieds);
      const sol = this.sol(p.x, -p.z, this.pieds);
      this.pieds += (sol - this.pieds) * Math.min(1, dt * 14);
      if (Math.abs(sol - this.pieds) > 6) this.pieds = sol;
      this.sous = sol;
      p.y = this.pieds + OEIL;
    }
    this.oriente();
  }

  bascule() {
    this.vol = !this.vol;
    if (!this.vol) {
      const [x, y, z] = this.p;
      this.pieds = this.sol(x, y, z); this.sous = this.pieds; this.camera.position.y = this.pieds + OEIL;
    }
  }
}
