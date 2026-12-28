"""Planche du chantier M7 (quartier vivant) : séquences de `jeu_m7.py`.

    python unreal/scripts/planche_m7.py [dossier] [images par ligne, défaut 6]
Écrit `planche_m7.png` dans le dossier (défaut out/vieux_carre/unreal/captures/m7_vivant) : une ligne par séquence (écart devant le joueur avant
et après, hochement de tête, signe de la main, conversations, arrêts devant une vitrine, groupe arrêté, promenade), images choisies d'après
`m7_mesures.json` (autour du salut, pendant l'arrêt...), légende tirée des mêmes mesures. Convertit ensuite les captures PNG en JPEG (qualité 88)
et supprime les PNG (la planche reste en PNG).
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parents[2]
DOSSIER = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_vivant"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 6
TL, TH = 400, 225
try:
    POLICE = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 14)
except OSError:
    POLICE = ImageFont.load_default()
MES = json.loads((DOSSIER / "m7_mesures.json").read_text(encoding="utf-8")) if (DOSSIER / "m7_mesures.json").exists() else {"sequences": {}}
SEQ = MES.get("sequences", {})


def image(nom):
    for ext in (".png", ".jpg"):
        f = DOSSIER / (Path(nom).stem + ext)
        if f.exists():
            return f
    return None


def etale(liste, n=N):
    if len(liste) <= n:
        return liste
    pas = (len(liste) - 1) / (n - 1)
    return [liste[round(i * pas)] for i in range(n)]


def choix_salut(s):
    caps = [c for c in s.get("captures", []) if image(c["image"])]
    k = [i for i, c in enumerate(caps) if (c.get("coup") or {}).get("salut") and (c["coup"].get("t_salut") or -1) >= 0]
    if not k:
        return etale(caps)
    i0, i1 = max(0, k[0] - 2), min(len(caps), k[-1] + 2)
    return etale(caps[i0:i1])


def choix_arret(s):
    caps = [c for c in s.get("captures", []) if image(c["image"])]
    k = [i for i, c in enumerate(caps) if c.get("arret_m7")]
    if not k:
        return etale(caps)
    avant = caps[max(0, k[0] - 2):k[0]]
    pendant = etale(caps[k[0]:k[-1] + 1], N - len(avant) - 1)
    apres = caps[k[-1] + 2:k[-1] + 3]
    return (avant + pendant + apres)[:N]


def legende(nom, s):
    if nom.startswith("ecart_"):
        p = (SEQ.get("ecart") or {}).get("passages", {}).get(nom[6:], {})
        return (f"distance minimale {p.get('distance_min_cm')} cm, écart max {p.get('ecart_max_cm')} cm, écart commencé à {p.get('distance_debut_ecart_cm')} cm,"
                f" retenue max {p.get('retenue_max')}")
    if nom.startswith(("hoche", "signe")):
        return f"marcheur {s.get('marcheur')} ; saluts : {'; '.join(s.get('saluts') or [])}"[:250]
    if nom.startswith("conversation"):
        return f"24 s : {s.get('orateurs_differents')} orateurs différents, {s.get('tours')} tours de parole, {s.get('clips_differents')} clips différents"
    if nom.startswith(("vitrine", "groupe")):
        a = s.get("angle_fin_arret")
        return f"{s.get('membres')} personne(s) ; arrêt vu {s.get('arret_vu')} ; écart du corps à la {'vitrine' if nom.startswith('vitrine') else 'personne en face'} en fin d'arrêt : {a} degrés"
    if nom == "promenade":
        v, r = s.get("vivant") or {}, s.get("regard") or {}
        return (f"40 s : {v.get('ecartes_joueur')} marcheurs écartés devant lui, {v.get('arretes_joueur')} retenus, distance min {v.get('dist_min_joueur')} cm ;"
                f" {r.get('coups_d_oeil')} regards vers elle, {r.get('regards_mutuels')} mutuels, {r.get('hochements')} hochements, {r.get('signes')} signes")
    return ""


TITRES = {"ecart_m4": "devant le joueur, avant (M4 seul : vc.vivant 0)", "ecart_m7": "devant le joueur, après (M7 : distance personnelle, écart plus tôt)",
          "hoche": "salut : hochement de tête (imposé pour l'essai)", "signe": "salut : signe de la main (imposé pour l'essai)",
          "conversation_0": "conversation de figurants (tour de parole, gestes, têtes)", "conversation_1": "conversation de figurants, autre groupe",
          "vitrine_0": "arrêt devant une vitrine", "vitrine_1": "arrêt devant une vitrine, plus près", "groupe_0": "groupe arrêté hors vitrine : face à face",
          "promenade": "promenade rue Bourbon, réglages par défaut"}
lignes = []
for nom in list(TITRES) + [k for k in SEQ if k not in TITRES and k[-1].isdigit() and k.startswith(("hoche_", "signe_"))]:
    base = nom.split("_")[0] if nom.startswith(("hoche", "signe")) else nom
    s = SEQ.get(nom)
    if nom.startswith(("hoche", "signe")) and not (s and s.get("salue")):
        continue
    if not s:
        continue
    if nom.startswith(("hoche", "signe")):
        caps = choix_salut(s)
    elif nom.startswith(("vitrine", "groupe")):
        caps = choix_arret(s)
    else:
        caps = etale([c for c in s.get("captures", []) if image(c["image"])])
    if not caps:
        continue
    bande = Image.new("RGB", (N * TL, TH + 36), (0, 0, 0))
    for i, c in enumerate(caps):
        im = Image.open(image(c["image"])).convert("RGB")
        bande.paste(im.resize((TL, TH)), (i * TL, 36))
    d = ImageDraw.Draw(bande)
    d.text((4, 2), TITRES.get(nom, TITRES.get(base, nom)), fill=(255, 255, 0), font=POLICE)
    d.text((4, 19), legende(nom, s)[:300], fill=(255, 255, 255), font=POLICE)
    lignes.append(bande)
if lignes:
    planche = Image.new("RGB", (N * TL, sum(b.height for b in lignes)), (0, 0, 0))
    y = 0
    for b in lignes:
        planche.paste(b, (0, y))
        y += b.height
    sortie = DOSSIER / "planche_m7.png"
    planche.save(sortie, optimize=True)
    print(sortie)
for f in DOSSIER.glob("m7_*.png"):
    Image.open(f).convert("RGB").save(f.with_suffix(".jpg"), quality=88)
    f.unlink()
