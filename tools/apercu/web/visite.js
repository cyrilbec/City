// La visite en direct : charge le manifeste d'une zone, suit les mises à jour sans déplacer la caméra.
import * as THREE from 'three';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { U, brume } from './matieres.js';
import { Terrain } from './terrain.js';
import { Flore, COUCHE_HERBE } from './flore.js';
import { Eau } from './eau.js';
import { Marche } from './marche.js';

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
const hemi = new THREE.HemisphereLight(0x9fc0ee, 0x5a4326, 0.5);
scene.add(hemi);

const cible = new THREE.WebGLRenderTarget(innerWidth, innerHeight, { type: THREE.HalfFloatType, samples: 4 });
const compo = new EffectComposer(renderer, cible);
compo.addPass(new RenderPass(scene, camera));
const halo = new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.22, 0.6, 1.6);
compo.addPass(halo);
compo.addPass(new OutputPass());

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
async function prepareAtlas(h) {
  if (atlas.has(h)) return;
  const t = new THREE.Texture(await createImageBitmap(new Blob([donnees(h)]), { imageOrientation: 'flipY', premultiplyAlpha: 'none' }));
  t.flipY = false; t.colorSpace = THREE.NoColorSpace; t.anisotropy = 4; t.needsUpdate = true;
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
const flore = new Flore(scene, csm, donnees, (h) => atlas.get(h));
const eau = new Eau(scene, csm);
const marche = new Marche(camera, terrain);
let zone = params.get('zone') || localStorage.getItem('visite.zone');
let courant = null, precedent = null, montre = 'courant', qualite = params.get('qualite') || localStorage.getItem('visite.qualite') || 'beau';

// ------------------------------------------------------------------ ciel et heure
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
  scene.background = t; scene.environment = t;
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
  const c = new THREE.Color(1, 0.955, 0.90).lerp(new THREE.Color(1, 0.80, 0.62), matin).lerp(new THREE.Color(1, 0.62, 0.40), rouge);
  const site = Math.asin(s.y) * 180 / Math.PI;
  const force = (1 - nuit) * THREE.MathUtils.smoothstep(site, -1, 9);
  U.soleil.value.copy(s); U.couleurSoleil.value.copy(c).multiplyScalar(force);
  forceOmbres = 3;
  csm.lightDirection.copy(s).negate();
  for (const l of csm.lights) { l.color.copy(c); l.intensity = 4.2 * force + 0.06 * nuit; }
  scene.backgroundRotation.set(0, Math.atan2(s.z, s.x) - skyAz, 0);
  scene.environmentRotation.copy(scene.backgroundRotation);
  const soir = Math.max(matin, rouge);
  scene.backgroundIntensity = (1 - nuit) * (1 - 0.35 * soir) + 0.02;
  scene.environmentIntensity = 0.55 * (1 - nuit) + 0.05;
  hemi.intensity = 0.45 * (1 - nuit) + 0.08;
  hemi.color.set(0x9fc0ee).lerp(new THREE.Color(0xd9a77c), soir * 0.6);
  const brumeux = lisse([[4, 2.2], [6.6, 2.6], [8, 1.4], [10, 0.85], [13, 0.7], [17, 0.95], [18.6, 1.8], [22, 1]], h);
  scene.fog.density = 0.00042 * brumeux;
  scene.fog.color.setRGB(0.36, 0.48, 0.66).lerp(new THREE.Color(0.72, 0.50, 0.36), soir * 0.75).multiplyScalar(1 - 0.94 * nuit);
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

async function avantApres() {
  if (!precedent) return message('Pas encore d\'état « avant » : il apparaît après la première mise à jour.');
  montre = montre === 'courant' ? 'avant' : 'courant';
  await applique(montre === 'avant' ? precedent : courant);
  marche.releve();
  $('#b-avant').classList.toggle('actif', montre === 'avant');
  message(montre === 'avant' ? 'AVANT la dernière mise à jour (V pour revenir)' : 'APRÈS : état actuel', montre === 'avant' ? 0 : 4000);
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
  liste.push(...m.textures, ...m.sol.flatMap((s) => s || []));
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
    const vieux = U.textures.value;
    U.textures.value = await pile(m.textures, 512, true);
    if (vieux) vieux.dispose();
  }
  const alt = m.zone === 'monts' ? [330, 230] : [330, 230];
  terrain.applique(m.terrain, donnees, alt);
  flore.applique(m);
  eau.applique(m, donnees, qualite);
  marche.boites = m.boites;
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
  montre = 'courant'; $('#b-avant').classList.remove('actif');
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
  else { marche.place(...garde.p, garde.cap, garde.tangage); marche.vol = garde.vol; regleHeure(garde.heure || heure); }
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
  flore.echelle = beau ? 1 : 0.6; flore.dernier = null;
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
  else if (c === 'KeyL' || c === 'Tab') { e.preventDefault(); $('#lieux').hidden = !$('#lieux').hidden; if (!$('#lieux').hidden) document.exitPointerLock(); }
  else if (c === 'KeyT') { const h = HEURES.find((x) => x > heure + 0.2) ?? HEURES[0]; regleHeure(h); message(`${Math.floor(h)} h ${String(Math.round(h % 1 * 60)).padStart(2, '0')}`, 2000); }
  else if (c === 'KeyG') { qualiteRegle(qualite === 'beau' ? 'leger' : 'beau'); message(qualite === 'beau' ? 'Rendu beau' : 'Rendu léger', 2000); }
  else if (c === 'KeyX') surligne();
  else if (c === 'KeyV') avantApres();
  else if (/^Digit[1-9]$/.test(c) && courant) { const v = courant.vues[+c[5] - 1]; if (v) { vaVue(v); message(nomVue(v.nom), 2000); } }
});
renderer.domElement.addEventListener('click', () => { $('#lieux').hidden = true; renderer.domElement.requestPointerLock(); });
$('#b-lieux').onclick = () => { $('#lieux').hidden = !$('#lieux').hidden; };
$('#b-surligne').onclick = surligne;
$('#b-avant').onclick = avantApres;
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
  if (courant && !params.has('vue')) localStorage.setItem('visite.pos.' + zone, JSON.stringify({ p: marche.p, cap: marche.cap, tangage: marche.tangage, vol: marche.vol, heure }));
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
window.__visite = { marche, camera, scene, renderer, flore, terrain, vaVue, regleHeure, etat: () => courant };
demarre().catch((e) => { console.error(e); message('Impossible de démarrer : ' + e.message, 0); });
