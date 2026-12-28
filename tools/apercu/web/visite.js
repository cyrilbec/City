// La visite en direct : charge le manifeste d'une zone, suit les mises à jour sans déplacer la caméra.
import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { U, brume } from './matieres.js';
import { Terrain } from './terrain.js';
import { Flore, COUCHE_HERBE } from './flore.js';
import { Eau } from './eau.js';
import { Marche } from './marche.js';
import { Souris } from './souris.js';
import { ciel as fabriqueCiel } from './ciel.js';
import { Notes } from './notes.js';

const $ = (s) => document.querySelector(s);
const params = new URLSearchParams(location.search);
brume();

// ------------------------------------------------------------------ rendu
const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.25));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0xaec3d8, 0.0005);
const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.15, 30000);
camera.layers.enable(COUCHE_HERBE);
const csm = new CSM({ camera, parent: scene, cascades: 3, maxFar: 260, mode: 'practical', shadowMapSize: 2048,
  lightDirection: new THREE.Vector3(-0.4, -0.7, -0.5).normalize(), lightIntensity: 3, lightNear: 1, lightFar: 1400, lightMargin: 250 });
csm.fade = true;
for (const l of csm.lights) { l.shadow.normalBias = 0.35; l.shadow.bias = -0.0002; l.shadow.camera.layers.enable(COUCHE_HERBE); }
const hemi = new THREE.HemisphereLight(0xb4c6e4, 0x8a6030, 0.5);
scene.add(hemi);

const cible = new THREE.WebGLRenderTarget(innerWidth, innerHeight, { type: THREE.HalfFloatType, samples: 4 });
const compo = new EffectComposer(renderer, cible);
compo.addPass(new RenderPass(scene, camera));
const halo = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.22, 0.6, 1.6);
compo.addPass(halo);
compo.addPass(new OutputPass());
// étalonnage, réglé sur les captures du jeu : un peu plus chaud, plus saturé, plus contrasté
compo.addPass(new ShaderPass({ uniforms: { tDiffuse: { value: null } },
  vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
  fragmentShader: `uniform sampler2D tDiffuse; varying vec2 v;
    void main(){ vec3 c = texture2D(tDiffuse, v).rgb; float l = dot(c, vec3(.3,.59,.11));
      c = mix(vec3(l), c, 1.14); c = (c - .45)*1.07 + .45;
      c *= mix(mix(vec3(.97,.99,1.03), vec3(1.07,1.0,.89), smoothstep(.08,.4,l)), vec3(1.0), smoothstep(.5,.8,l));
      float q = dot(v - .5, v - .5); c *= 1.0 - .28*q;
      gl_FragColor = vec4(c, 1.0); }` }));

// ------------------------------------------------------------------ données
const blocs = new Map();
const donnees = (h) => blocs.get(h);
async function charge(liste) {
  const reste = [...new Set(liste)].filter((h) => h && !blocs.has(h));
  let i = 0;
  await Promise.all(Array.from({ length: 6 }, async () => {
    while (i < reste.length) {
      const h = reste[i++];
      const r = await fetch('/blob/' + h);
      if (!r.ok) throw new Error('bloc absent ' + h);
      blocs.set(h, await r.arrayBuffer());
    }
  }));
}
const images = new Map();
async function image(h) {
  if (!images.has(h)) images.set(h, createImageBitmap(new Blob([donnees(h)])));
  return images.get(h);
}
const atlas = new Map();
// les niveaux réduits sont faits à la main : la part de points opaques est la même à toutes les distances (sinon le feuillage fond au loin)
async function prepareAtlas(h) {
  if (atlas.has(h)) return;
  const bm = await createImageBitmap(new Blob([donnees(h)]), { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  let l = bm.width;
  const c = new OffscreenCanvas(l, l), x = c.getContext('2d', { willReadFrequently: true });
  x.drawImage(bm, 0, 0);
  let p = new Uint8Array(x.getImageData(0, 0, l, l).data);
  for (let i = 0; i < p.length; i += 4) if (p[i + 3] === 0) { p[i] = 158; p[i + 1] = 128; p[i + 2] = 128; }
  let opaques = 0;
  for (let i = 3; i < p.length; i += 4) if (p[i] >= 128) opaques++;
  const part = opaques / (l * l), niveaux = [{ data: p, width: l, height: l }];
  let base = p;
  while (l > 1) {
    const m = l >> 1, q = new Uint8Array(m * m * 4), histo = new Uint32Array(256);
    for (let y = 0; y < m; y++) for (let X = 0; X < m; X++) {
      const s = [y * 2 * l + X * 2, y * 2 * l + X * 2 + 1, (y * 2 + 1) * l + X * 2, (y * 2 + 1) * l + X * 2 + 1];
      let r = 0, g = 0, b = 0, al = 0;
      for (const k of s) { const w = base[k * 4 + 3] + 1; r += base[k * 4] * w; g += base[k * 4 + 1] * w; b += base[k * 4 + 2] * w; al += w; }
      const o = (y * m + X) * 4;
      q[o] = r / al; q[o + 1] = g / al; q[o + 2] = b / al; q[o + 3] = (al - 4) / 4;
      histo[q[o + 3]]++;
    }
    let cumul = 0, seuil = 255;
    while (seuil > 1 && cumul + histo[seuil] < part * m * m) cumul += histo[seuil--];
    const k = 128 / seuil, sortie = q.slice();
    for (let o = 3; o < sortie.length; o += 4) sortie[o] = Math.min(255, sortie[o] * k);
    niveaux.push({ data: sortie, width: m, height: m });
    base = q; l = m;
  }
  const t = new THREE.DataTexture(niveaux[0].data, niveaux[0].width, niveaux[0].height, THREE.RGBAFormat);
  t.mipmaps = niveaux; t.generateMipmaps = false;
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = 8; t.needsUpdate = true;
  atlas.set(h, t);
}

async function pile(hashes, cote, srgb) {
  const n = Math.max(1, hashes.length);
  const d = new Uint8Array(cote * cote * 4 * n);
  const c = new OffscreenCanvas(cote, cote), x = c.getContext('2d', { willReadFrequently: true });
  for (let i = 0; i < hashes.length; i++) {
    x.clearRect(0, 0, cote, cote);
    if (hashes[i]) x.drawImage(await image(hashes[i]), 0, 0, cote, cote);
    else { x.fillStyle = 'rgb(128,128,255)'; x.fillRect(0, 0, cote, cote); }
    d.set(x.getImageData(0, 0, cote, cote).data, i * cote * cote * 4);
  }
  const t = new THREE.DataArrayTexture(d, cote, cote, n);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true;
  t.anisotropy = 8; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.needsUpdate = true;
  return t;
}
let cleTextures = '', cleSol = '';

// ------------------------------------------------------------------ monde
const terrain = new Terrain(scene, csm);
const flore = new Flore(renderer, scene, csm, donnees, (h) => atlas.get(h));
const eau = new Eau(scene, csm);
const marche = new Marche(camera, terrain);
const notes = new Notes(scene, camera, terrain, flore, marche, { message: (t, d) => message(t, d), zone: () => zone, heure: () => heure });
let zone = params.get('zone') || localStorage.getItem('visite.zone');
let courant = null, precedent = null, montre = 'courant', qualite = params.get('qualite') || localStorage.getItem('visite.qualite') || 'beau';

// ------------------------------------------------------------------ ciel et heure
let dome = null;
let skyAz = 0, heure = +(params.get('heure') || 10);
async function ciel() {
  const t = await new HDRLoader().setDataType(THREE.FloatType).loadAsync('/ciel.hdr');
  t.mapping = THREE.EquirectangularReflectionMapping;
  // où est le soleil dans l'image ?
  const { data, width, height } = t.image;
  let best = -1, bi = 0;
  for (let i = 0; i < width * height; i += 1) { const v = data[i * 4] + data[i * 4 + 1] + data[i * 4 + 2]; if (v > best) { best = v; bi = i; } }
  const u = (bi % width + 0.5) / width;
  skyAz = (u - 0.5) * Math.PI * 2;
  // le disque du soleil est rabattu : c'est la lumière directionnelle qui éclaire
  for (let i = 0; i < data.length; i += 4) { const m = Math.max(data[i], data[i + 1], data[i + 2]); if (m > 12) { const k = 12 / m; data[i] *= k; data[i + 1] *= k; data[i + 2] *= k; } }
  t.needsUpdate = true;
  scene.environment = t;
  dome = fabriqueCiel(t);
  scene.add(dome);
}

const lisse = (pts, h) => {
  if (h <= pts[0][0]) return pts[0][1];
  for (let i = 1; i < pts.length; i++) if (h <= pts[i][0]) { const [a, va] = pts[i - 1], [b, vb] = pts[i]; const k = (h - a) / (b - a); return va + (vb - va) * k * k * (3 - 2 * k); }
  return pts[pts.length - 1][1];
};

// mêmes course du soleil et couleurs que VCMontagne.cpp
function regleHeure(h) {
  heure = h;
  const a = (h - 6.25) / 12.5 * Math.PI;
  const s = new THREE.Vector3(Math.cos(a), 0.66 * Math.sin(a), 0.70 * Math.sin(a)).normalize();
  const nuit = lisse([[5.7, 1], [6.5, 0], [18.8, 0], [19.6, 1]], h);
  if (s.y < 0.04) { s.y = 0.04; s.normalize(); }
  const matin = lisse([[5, 0], [5.9, 1], [7.4, 0.8], [8.8, 0]], h), rouge = lisse([[17.3, 0], [18.0, 0.6], [18.45, 1], [18.8, 0.8], [19.4, 0]], h);
  const c = new THREE.Color(1, 0.90, 0.76).lerp(new THREE.Color(1, 0.76, 0.52), matin).lerp(new THREE.Color(1, 0.58, 0.34), rouge);
  const site = Math.asin(s.y) * 180 / Math.PI;
  const force = (1 - nuit) * THREE.MathUtils.smoothstep(site, -1, 9);
  U.soleil.value.copy(s); U.couleurSoleil.value.copy(c).multiplyScalar(force);
  forceOmbres = 3;
  csm.lightDirection.copy(s).negate();
  for (const l of csm.lights) { l.color.copy(c); l.intensity = 5.6 * force + 0.06 * nuit; }
  scene.environmentRotation.set(0, Math.atan2(s.z, s.x) - skyAz, 0);
  const soir = Math.max(matin, rouge);
  const u = dome.material.uniforms;
  u.uTourne.value = Math.atan2(s.z, s.x) - skyAz; u.uForce.value = (1 - nuit) * (1 - 0.3 * soir) + 0.02; u.uSoir.value = soir;
  const ambiance = courant && courant.lumiere || 1;          // les zones de ville : murs à l'ombre moins noirs
  scene.environmentIntensity = (0.45 * (1 - nuit) + 0.05) * ambiance;
  hemi.intensity = (0.62 * (1 - nuit) + 0.08) * ambiance;
  hemi.color.set(0xb4c6e4).lerp(new THREE.Color(0xd9a77c), soir * 0.6);
  const brumeux = lisse([[4, 2.2], [6.6, 2.6], [8, 1.4], [10, 0.85], [13, 0.7], [17, 0.95], [18.6, 1.8], [22, 1]], h);
  scene.fog.density = 0.00026 * brumeux;
  scene.fog.color.setRGB(0.46, 0.54, 0.64).lerp(new THREE.Color(0.72, 0.50, 0.36), soir * 0.75).multiplyScalar(1 - 0.94 * nuit);
  renderer.toneMappingExposure = lisse([[5, 1.5], [7, 1.15], [10, 0.95], [13, 0.9], [17, 1.0], [19, 1.25], [22, 1.6]], h);
}

// ------------------------------------------------------------------ messages et panneaux
let tMessage = null;
function message(texte, duree = 6000) {
  const m = $('#message');
  m.textContent = texte; m.classList.remove('cache');
  clearTimeout(tMessage);
  if (duree) tMessage = setTimeout(() => m.classList.add('cache'), duree);
}

function panneauLieux(m) {
  const p = $('#lieux');
  p.replaceChildren();
  const titre = (t) => { const h = document.createElement('h4'); h.textContent = t; p.appendChild(h); };
  const entree = (t, f) => { const d = document.createElement('div'); d.textContent = t; d.onclick = f; p.appendChild(d); };
  titre('Vues');
  m.vues.forEach((v, i) => entree((i < 9 ? (i + 1) + '. ' : '') + nomVue(v.nom), () => vaVue(v)));
  titre('Lieux (à pied)');
  for (const l of m.lieux) entree(l.nom, () => { const y = terrain.sol(l.p[0], l.p[1]); marche.place(l.p[0], l.p[1], y + 1.7); });
  notes.remplit(p);
}
const nomVue = (n) => n.replace(/^\d+_/, '').replace(/_/g, ' ');

function vaVue(v, sansHeure) {
  marche.place(v.p[0], v.p[1], v.p[2], v.cap, v.tangage);
  camera.fov = 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(v.champ) / 2) / Math.max(camera.aspect, 1.4)) * 180 / Math.PI;
  camera.updateProjectionMatrix(); csm.updateFrustums();
  if (!sansHeure) regleHeure(v.heure);
}

// ------------------------------------------------------------------ surlignage et avant / après
const surlignes = new THREE.Group(); scene.add(surlignes);
let finSurligne = 0, majCourante = null;
function poseSurlignes(maj) {
  surlignes.clear();
  if (!maj) return;
  for (const [h, couleur] of [[maj.ajouts, 0xff1fd0], [maj.retraits, 0xff2a10]]) {
    if (!h || !donnees(h)) continue;
    const a = new Float32Array(donnees(h)), n = Math.min(a.length / 4, 20000);
    const g = new THREE.CylinderGeometry(1, 1, 1, 6, 1, true); g.translate(0, 0.5, 0);
    const m = new THREE.InstancedMesh(g, new THREE.MeshBasicMaterial({ color: couleur, transparent: true, opacity: 0.85, depthWrite: false, fog: false }), n);
    const M = new THREE.Matrix4();
    for (let i = 0; i < n; i++) {
      // un trait fin au pied de chaque objet, haut comme lui (au plus 7 m)
      const r = Math.max(0.15, a[i * 4 + 3]), l = Math.min(0.22, 0.04 + r * 0.04);
      M.makeScale(l, Math.min(7, 0.8 + r), l).setPosition(a[i * 4], a[i * 4 + 2], -a[i * 4 + 1]);
      m.setMatrixAt(i, M);
    }
    m.frustumCulled = false; m.layers.set(COUCHE_HERBE);
    surlignes.add(m);
  }
  surlignes.visible = false;
}
function surligne() {
  if (!majCourante) return message('Aucune mise à jour à surligner depuis l\'ouverture.');
  finSurligne = performance.now() + 7000;
  message('En surbrillance : ' + majCourante.texte + ' (mise à jour de ' + majCourante.heure + ')', 7000);
}

// comparer : « actuel », « avant la mise à jour » ou « ancien quartier du jeu » (au même endroit)
let ancien = null, retour = null;
async function compare(choix) {
  const sel = $('#compare');
  if (choix === 'avant' && !precedent) { sel.value = montre; return message('Pas encore d\'état « avant » : il apparaît après la première mise à jour.'); }
  if (choix === 'ancien' && !courant.groupes) { sel.value = montre; return message('L\'ancien quartier ne se compare que depuis le nouveau quartier des Monts.'); }
  if (choix === montre) return;
  if (montre === 'ancien') { marche.place(...retour.p, retour.cap, retour.tangage); marche.vol = retour.vol; }
  montre = choix; sel.value = choix;
  if (choix === 'ancien') {
    message('Chargement de l\'ancien quartier…', 0);
    const r = await fetch('/api/etat?zone=monts_jeu');
    ancien = (await r.json()).courant;
    retour = { p: marche.p, cap: marche.cap, tangage: marche.tangage, vol: marche.vol };
    const [x, y, z] = marche.p, dessus = z - marche.sol(x, y, marche.pieds);
    // le morceau de l'ancien quartier posé le plus près d'ici : on remonte sa pose à l'envers
    const g = courant.groupes.reduce((a, b) => (Math.hypot(a[3] - x, a[4] - y) < Math.hypot(b[3] - x, b[4] - y) ? a : b));
    const [ax, ay, , ox, oy, , cap, k] = g, t = THREE.MathUtils.degToRad(cap), c = Math.cos(t), s = Math.sin(t);
    const vx = ax + (c * (x - ox) + s * (y - oy)) / k, vy = ay + (-s * (x - ox) + c * (y - oy)) / k;
    await applique(ancien);
    marche.place(vx, vy, terrain.sol(vx, vy) + Math.max(1.7, dessus), retour.cap - cap, retour.tangage);
    marche.vol = retour.vol;
    notes.groupe.visible = false;
  } else {
    await applique(choix === 'avant' ? precedent : courant);
    marche.releve();
    notes.groupe.visible = true;
  }
  flore.suit(camera, true);
  const textes = { courant: 'APRÈS : état actuel', avant: 'AVANT la dernière mise à jour (V pour continuer)', ancien: 'ANCIEN quartier du jeu, au même endroit (V pour revenir)' };
  message(textes[choix], choix === 'courant' ? 4000 : 0);
}
function compareSuivant() {
  const suite = ['courant', precedent && 'avant', courant.groupes && 'ancien'].filter(Boolean);
  if (suite.length < 2) return message('Rien à comparer pour le moment.');
  compare(suite[(suite.indexOf(montre) + 1) % suite.length]).catch((e) => message('Comparaison impossible : ' + e.message));
}

// ------------------------------------------------------------------ application d'un manifeste
let enCours = Promise.resolve();
let forceOmbres = 3;
function applique(m) {
  enCours = enCours.then(() => appliqueMaintenant(m)).catch((e) => { console.error(e); message('Erreur de chargement : ' + e.message); });
  return enCours;
}

async function appliqueMaintenant(m) {
  const t0 = performance.now();
  const liste = [];
  for (const g of m.terrain) liste.push(g.h, g.masques);
  for (const e of Object.values(m.especes)) if (m.modeles[e.modele]) liste.push(e.inst);
  for (const d of Object.values(m.modeles)) liste.push(d.h, d.atlas);
  liste.push(m.eau.lac && m.eau.lac.h, m.eau.rivieres && m.eau.rivieres.h);
  if (m.eau.chute) liste.push(m.eau.chute.voiles.h, m.eau.chute.vasque.h);
  liste.push(...m.textures, ...m.normales, ...m.sol.flatMap((s) => s || []));
  if (m.maj) liste.push(m.maj.ajouts, m.maj.retraits);
  await charge(liste);
  for (const d of Object.values(m.modeles)) if (d.atlas) await prepareAtlas(d.atlas);

  if (m.sol.join() !== cleSol) {
    cleSol = m.sol.join();
    const vieux = [U.couchesSol.value, U.normalesSol.value];
    U.couchesSol.value = await pile(m.sol.map((s) => s && s[0]), 1024, true);
    U.normalesSol.value = await pile(m.sol.map((s) => s && s[1]), 512, false);
    vieux.forEach((t) => t && t.dispose());
  }
  if (m.textures.join() !== cleTextures) {
    cleTextures = m.textures.join();
    const vieux = [U.textures.value, U.normales.value];
    U.textures.value = await pile(m.textures, 512, true);
    U.normales.value = await pile(m.normales, 512, false);
    vieux.forEach((t) => t && t.dispose());
  }
  const alt = m.zone === 'monts' ? [330, 230] : [330, 230];
  terrain.applique(m.terrain, donnees, alt, m.regles_sol);
  flore.applique(m);
  eau.applique(m, donnees, qualite);
  marche.boites = m.boites;
  regleHeure(heure);
  panneauLieux(m);
  flore.suit(camera, true);
  forceOmbres = 3;
  window.__applique = { version: m.version, ms: Math.round(performance.now() - t0) };
}

async function etat() {
  const r = await fetch('/api/etat' + (zone ? '?zone=' + encodeURIComponent(zone) : ''));
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erreur || r.status);
  return r.json();
}

let premier = true;
async function recharge(annonce) {
  const e = await etat();
  const avant = courant;
  courant = e.courant; precedent = e.precedent; zone = courant.zone;
  if ($('#zone').options.length !== e.zones.length) $('#zone').replaceChildren(...e.zones.map((z) => new Option(z.titre, z.nom)));
  $('#zone').value = zone;
  if (premier) notes.charge(zone);
  if (montre === 'ancien') { marche.place(...retour.p, retour.cap, retour.tangage); marche.vol = retour.vol; notes.groupe.visible = true; }
  montre = 'courant'; $('#compare').value = 'courant';
  await applique(courant);
  if (premier) {
    premier = false;
    placeDepart();
    flore.suit(camera, true);
  } else {
    marche.releve();
  }
  if (courant.maj && (!avant || !avant.maj || courant.maj.version !== avant.maj.version)) {
    majCourante = courant.maj;
    poseSurlignes(majCourante);
    if (annonce) {
      const delai = majCourante.source ? (Date.now() / 1000 - majCourante.source) : null;
      window.__maj = { texte: majCourante.texte, delai, version: courant.version };
      message(`Mis à jour à ${majCourante.heure} : ${majCourante.texte}` + (delai !== null && delai < 600 ? ` (${delai.toFixed(1)} s après l'écriture)` : ''), 9000);
    }
  } else if (courant.attente) message(`Préparation des modèles : encore ${courant.attente}…`, 4000);
  if (annonce) window.__maj_version = courant.version;
  window.__pret = !courant.attente;
}

function placeDepart() {
  const garde = JSON.parse(localStorage.getItem('visite.pos.' + zone) || 'null');
  const nom = params.get('vue');
  const v = courant.vues.find((q) => q.nom === nom) || (!garde && courant.vues[0]);
  if (v) vaVue(v, params.has('heure'));
  else if (garde) { marche.place(...garde.p, garde.cap, garde.tangage); marche.vol = garde.vol; regleHeure(garde.heure || heure); }
  else { const d = courant.depart || { p: [0, 0], cap: 0 }; marche.place(d.p[0], d.p[1], terrain.sol(d.p[0], d.p[1]) + 1.7, THREE.MathUtils.radToDeg(d.cap || 0), 0); }
}

function direct() {
  const s = new EventSource('/api/evenements');
  let depuis = null, attente = null, version = 0;
  s.addEventListener('bonjour', (e) => {
    const d = JSON.parse(e.data).depuis;
    if (depuis !== null && d !== depuis) recharge(true);
    depuis = d;
  });
  s.addEventListener('maj', (e) => {
    const d = JSON.parse(e.data);
    if (d.zone !== zone) return;
    clearTimeout(attente);
    attente = setTimeout(() => recharge(true).catch(console.error), 120);
  });
  s.addEventListener('travail', (e) => { const d = JSON.parse(e.data); if (d.zone === zone) message('Changement détecté : ' + d.texte, 30000); });
  s.onerror = () => message('Serveur de la visite injoignable : la page reste sur le dernier état.', 5000);
}

// ------------------------------------------------------------------ commandes
function qualiteRegle(q) {
  qualite = q; localStorage.setItem('visite.qualite', q);
  const beau = q === 'beau';
  $('#b-qualite').textContent = beau ? 'Beau' : 'Léger';
  renderer.setPixelRatio(beau ? Math.min(devicePixelRatio, 1.25) : Math.min(devicePixelRatio, 1) * 0.75);
  halo.enabled = beau;
  flore.regle(beau ? 1 : 0.65);
  taille();
  if (courant) eau.applique(courant, donnees, q);
}
function taille() {
  renderer.setSize(innerWidth, innerHeight);
  compo.setPixelRatio(renderer.getPixelRatio());
  compo.setSize(innerWidth, innerHeight);
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); csm.updateFrustums();
}
addEventListener('resize', taille);

const HEURES = [6.6, 9.3, 10, 13, 16, 18.25, 19, 22];
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT' || e.repeat) return;
  const c = e.code;
  if (c === 'KeyF') { marche.bascule(); message(marche.vol ? 'Vol libre (Espace monte, C descend)' : 'À pied', 2000); }
  else if (c === 'KeyH') $('#aide').hidden = !$('#aide').hidden;
  else if (c === 'KeyL' || c === 'Tab') { e.preventDefault(); $('#lieux').hidden = !$('#lieux').hidden; if (courant && !$('#lieux').hidden) panneauLieux(courant); if (!$('#lieux').hidden) document.exitPointerLock(); }
  else if (c === 'KeyT') { const h = HEURES.find((x) => x > heure + 0.2) ?? HEURES[0]; regleHeure(h); message(`${Math.floor(h)} h ${String(Math.round(h % 1 * 60)).padStart(2, '0')}`, 2000); }
  else if (c === 'KeyG') { qualiteRegle(qualite === 'beau' ? 'leger' : 'beau'); message(qualite === 'beau' ? 'Rendu beau' : 'Rendu léger', 2000); }
  else if (c === 'KeyX') surligne();
  else if (c === 'NumpadAdd' || c === 'NumpadSubtract' || c === 'PageUp' || c === 'PageDown') {
    e.preventDefault(); souris.regle(souris.sens * (c === 'NumpadAdd' || c === 'PageUp' ? 1.15 : 1 / 1.15) + (c === 'NumpadAdd' || c === 'PageUp' ? 0.02 : -0.02));
    message(`Sensibilité de la souris × ${souris.sens.toFixed(2).replace('.', ',')}`, 1500);
  }
  else if (c === 'KeyV') compareSuivant();
  else if (c === 'KeyN') { e.preventDefault(); if (montre === 'courant') notes.ouvre(); else message('Les notes se posent sur l\'état actuel.'); }
  else if (/^Digit[1-9]$/.test(c) && courant) { const v = courant.vues[+c[5] - 1]; if (v) { vaVue(v); message(nomVue(v.nom), 2000); } }
});
const souris = new Souris(renderer.domElement, marche, message);
souris.avantClic = () => { $('#lieux').hidden = true; };
souris.surReglage = () => { $('#sens').value = souris.sens; $('#sens-valeur').textContent = '× ' + souris.sens.toFixed(2).replace('.', ','); $('#inverse').checked = souris.inverse; };
souris.surReglage();
$('#sens').oninput = () => souris.regle(+$('#sens').value);
$('#sens').onchange = () => $('#sens').blur();
$('#inverse').onchange = () => { souris.regle(souris.sens, $('#inverse').checked); $('#inverse').blur(); };
document.addEventListener('pointerlockchange', () => document.body.classList.toggle('capture', souris.capturee));
$('#b-lieux').onclick = () => { $('#lieux').hidden = !$('#lieux').hidden; if (courant) panneauLieux(courant); };
$('#b-surligne').onclick = surligne;
$('#compare').onchange = () => compare($('#compare').value).catch((e) => message('Comparaison impossible : ' + e.message));
$('#b-note').onclick = () => { if (montre === 'courant') notes.ouvre(); };
$('#b-qualite').onclick = () => qualiteRegle(qualite === 'beau' ? 'leger' : 'beau');
$('#zone').onchange = () => {
  memorise();
  zone = $('#zone').value; localStorage.setItem('visite.zone', zone);
  terrain.vide(); flore.vide(); eau.vide(); courant = precedent = null; premier = true; majCourante = null; surlignes.clear();
  message('Chargement de la zone…', 30000);
  recharge(false).then(() => message('Zone prête', 1500));
};
document.querySelectorAll('button, select').forEach((b) => b.addEventListener('keydown', (e) => e.preventDefault()));

function memorise() {
  if (courant && montre === 'courant' && !params.has('vue')) localStorage.setItem('visite.pos.' + zone, JSON.stringify({ p: marche.p, cap: marche.cap, tangage: marche.tangage, vol: marche.vol, heure }));
}
setInterval(memorise, 2000);

// les cartes d'ombre ne sont refaites que si la vue a bougé (sinon une image sur huit, pour le vent)
renderer.shadowMap.autoUpdate = false;
const vuOmbre = { p: new THREE.Vector3(), q: new THREE.Quaternion(), n: 0 };
function ombresSiBesoin() {
  vuOmbre.n++;
  const bouge = vuOmbre.p.distanceToSquared(camera.position) > 0.09 || vuOmbre.q.angleTo(camera.quaternion) > 0.03;
  if ((bouge && vuOmbre.n > 1) || vuOmbre.n > 7 || forceOmbres > 0) {
    renderer.shadowMap.needsUpdate = true;
    vuOmbre.p.copy(camera.position); vuOmbre.q.copy(camera.quaternion); vuOmbre.n = 0;
    if (forceOmbres > 0) forceOmbres--;
  }
}

// ------------------------------------------------------------------ boucle
let dernier = performance.now(), images_ = 0, depuisFps = dernier, fps = 0;
function boucle(maintenant) {
  const dt = Math.min(0.1, (maintenant - dernier) / 1000);
  dernier = maintenant;
  U.temps.value = maintenant / 1000 % 3600;
  marche.avance(dt);
  U.oeil.value.copy(camera.position);
  flore.suit(camera, false);
  const s = performance.now() < finSurligne;
  U.surligne.value = s ? 0.5 + 0.5 * Math.sin(maintenant / 140) : 0;
  surlignes.visible = s;
  camera.updateMatrixWorld();
  csm.update();
  ombresSiBesoin();
  renderer.info.reset();
  compo.render(dt);
  images_++;
  if (maintenant - depuisFps > 500) {
    fps = images_ * 1000 / (maintenant - depuisFps); images_ = 0; depuisFps = maintenant;
    const [x, y, z] = marche.p;
    const cap = ((marche.cap % 360) + 360) % 360;
    const vers = ['est', 'nord-est', 'nord', 'nord-ouest', 'ouest', 'sud-ouest', 'sud', 'sud-est'][Math.round(cap / 45) % 8];
    $('#coord').innerHTML = `x ${x.toFixed(1)} &nbsp; y ${y.toFixed(1)} &nbsp; z ${z.toFixed(1)}<br>cap ${cap.toFixed(0)}° (${vers}) &nbsp; ${marche.vol ? 'vol' : 'à pied'}<br>`
      + `${fps.toFixed(0)} images/s &nbsp; ${(flore.triangles / 1e6).toFixed(1)} M tri &nbsp; ${flore.vues} copies`;
    window.__stats = { fps, triangles: flore.triangles, copies: flore.vues, appels: renderer.info.render.calls, rendus: renderer.info.render.triangles,
      memoire: performance.memory ? performance.memory.usedJSHeapSize : null, textures: renderer.info.memory.textures, geometries: renderer.info.memory.geometries, p: marche.p };
  }
}
renderer.info.autoReset = false;

async function demarre() {
  if (params.has('nu')) document.body.classList.add('nu');
  await ciel();
  regleHeure(heure);
  qualiteRegle(qualite);
  for (let essai = 0; ; essai++) {
    try { await recharge(false); break; } catch (e) {
      if (essai > 60) throw e;
      message('En attente du serveur : ' + e.message, 0);
      await new Promise((r) => setTimeout(r, 1500));
    }
  }
  renderer.setAnimationLoop(boucle);
  direct();
}
window.__visite = { notes, marche, souris, camera, scene, renderer, flore, terrain, vaVue, regleHeure, etat: () => courant };
demarre().catch((e) => { console.error(e); message('Impossible de démarrer : ' + e.message, 0); });
