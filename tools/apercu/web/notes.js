// Les notes : « ici, ça ne va pas ». Une touche vise un point, on écrit une phrase, le serveur l'ajoute à out/apercu/notes.jsonl.
// Le texte n'est jamais inséré comme du HTML.
import * as THREE from 'three';

export class Notes {
  constructor(scene, camera, terrain, flore, marche, ctx) {
    this.scene = scene; this.camera = camera; this.terrain = terrain; this.flore = flore; this.marche = marche; this.ctx = ctx;
    this.groupe = new THREE.Group(); scene.add(this.groupe);
    this.liste = []; this.ouverte = false;
    this.boite = document.querySelector('#note'); this.saisie = this.boite.querySelector('input'); this.entete = this.boite.querySelector('div');
    this.saisie.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Enter') { e.preventDefault(); this.envoie(); } else if (e.key === 'Escape') this.ferme();
    });
  }

  // le premier point rencontré droit devant : le sol, ou un objet (cylindre à sa taille)
  vise() {
    const o = this.camera.position.clone(), d = this.camera.getWorldDirection(new THREE.Vector3());
    let tSol = 3000;
    for (let t = 0.5, pas = 0.5; t < 3000; t += pas, pas = Math.max(0.5, t * 0.01)) {
      const p = o.clone().addScaledVector(d, t);
      if (p.y < this.terrain.sol(p.x, -p.z)) {
        let a = t - pas, b = t;
        for (let i = 0; i < 12; i++) { const m = (a + b) / 2, q = o.clone().addScaledVector(d, m); if (q.y < this.terrain.sol(q.x, -q.z)) b = m; else a = m; }
        tSol = b; break;
      }
    }
    let mieux = tSol, objet = null;
    const h = d.x * d.x + d.z * d.z || 1e-9;
    for (const e of this.flore.especes.values()) {
      const desc = e.modele.desc;
      for (const c of e.cases) {
        const tc = ((c.x - o.x) * d.x + (c.z - o.z) * d.z) / h;
        if (tc < -30 || tc > mieux + 30 || Math.hypot(o.x + d.x * tc - c.x, o.z + d.z * tc - c.z) > 30) continue;
        for (let i = c.debut; i < c.debut + c.n; i++) {
          const m = i * 16, x = e.mats[m + 12], y = e.mats[m + 13], z = e.mats[m + 14];
          const s = Math.hypot(e.mats[m + 4], e.mats[m + 5], e.mats[m + 6]);
          const t = ((x - o.x) * d.x + (z - o.z) * d.z) / h;
          if (t < 0.3 || t > mieux) continue;
          // un houppier est plus large que ce qu'on vise : le tronc et le cœur comptent seuls
          const r = Math.max(0.25, desc.rayon * s * (desc.classe === 'arbre' || desc.classe === 'nu' ? 0.45 : 0.75));
          const ecart = Math.hypot(o.x + d.x * t - x, o.z + d.z * t - z), hy = o.y + d.y * t - y;
          if (ecart < r && hy > -0.3 && hy < desc.haut * s + 0.3) { mieux = t; objet = { nature: e.cle.replace(/^d:/, ''), p: [x, -z, y], echelle: s }; }
        }
      }
    }
    const p = o.addScaledVector(d, mieux);
    return { p: [p.x, -p.z, p.y], objet, distance: mieux, rien: !objet && tSol >= 3000 };
  }

  ouvre() {
    const v = this.vise();
    if (v.rien) return this.ctx.message('Rien à viser : regardez le sol ou un objet.', 3000);
    this.cible = { ...v, camera: { p: this.marche.p, cap: this.marche.cap, tangage: this.marche.tangage }, zone: this.ctx.zone(), heure_jeu: this.ctx.heure() };
    this.ouverte = true; this.boite.hidden = false;
    this.entete.textContent = `Note sur ${v.objet ? v.objet.nature : 'le sol'} à ${v.distance.toFixed(0)} m (x ${v.p[0].toFixed(1)}, y ${v.p[1].toFixed(1)}) — Entrée pour envoyer, Échap pour annuler`;
    this.saisie.value = '';
    this.marche.touches.clear();
    document.exitPointerLock();
    setTimeout(() => this.saisie.focus(), 30);
  }

  ferme() { this.ouverte = false; this.boite.hidden = true; this.saisie.blur(); }

  async envoie() {
    const texte = this.saisie.value.trim();
    if (!texte) return this.ferme();
    const { p, objet, camera, zone, heure_jeu } = this.cible;
    try {
      const r = await fetch('/api/notes', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ zone, texte, p, objet, camera, heure_jeu }) });
      if (!r.ok) throw new Error(await r.text());
      this.liste.push(await r.json());
      this.dessine(); this.ferme();
      this.ctx.message('Note enregistrée dans out/apercu/notes.jsonl', 4000);
    } catch (e) { this.ctx.message('Note non enregistrée : ' + e.message, 6000); }
  }

  async charge(zone) {
    try { this.liste = await (await fetch('/api/notes?zone=' + encodeURIComponent(zone))).json(); } catch { this.liste = []; }
    this.dessine();
  }

  // un piquet et un losange orange au point de chaque note
  dessine() {
    this.groupe.clear();
    this.mat ||= new THREE.MeshBasicMaterial({ color: 0xff7a18, fog: false });
    this.piquet ||= new THREE.CylinderGeometry(0.025, 0.025, 1.2, 5).translate(0, 0.6, 0);
    this.tete ||= new THREE.OctahedronGeometry(0.16).translate(0, 1.34, 0);
    for (const n of this.liste) for (const g of [this.piquet, this.tete]) {
      const m = new THREE.Mesh(g, this.mat);
      m.position.set(n.position[0], n.position[2], -n.position[1]);
      this.groupe.add(m);
    }
  }

  // les notes dans la liste des lieux (un clic revient à l'endroit d'où elle a été prise)
  remplit(panneau) {
    if (!this.liste.length) return;
    const h = document.createElement('h4');
    h.textContent = 'Notes';
    panneau.appendChild(h);
    for (const n of this.liste.slice(-30).reverse()) {
      const d = document.createElement('div');
      d.textContent = `${n.heure.slice(11, 16)} — ${n.texte.slice(0, 60)}`;
      d.title = n.texte;
      d.onclick = () => this.marche.place(n.camera.p[0], n.camera.p[1], n.camera.p[2], n.camera.cap, n.camera.tangage);
      panneau.appendChild(d);
    }
  }
}
