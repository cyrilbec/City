"""Captures et mesures de la grande carte en jeu (/Game/Monde/L_Monde), avec le parcours de unreal/scripts/perf.py. Python ordinaire.

    python tools/socle_vues.py essai                         # toutes les vues : image, images/s, mémoire vidéo par vue
    python tools/socle_vues.py essai --vues lac,monts
    python tools/socle_vues.py essai --cvar "r.X 1"
    python tools/socle_vues.py seule --vues bourbon,jackson --carte /Game/Ville/L_VieuxCarre

Les vues sont données dans le repère de la carte (mètres) : position, point regardé, hauteur au-dessus du sol ou de l'eau.
Prend et rend les deux verrous (out/verrous). Sorties : out/vieux_carre/unreal/perf/<nom>/ (images, mesures.json, vram.json, planche.jpg).
"""
import argparse
import datetime
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
os.environ.setdefault("VC_VERROUS", str(RACINE / "out" / "verrous"))
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
sys.path.insert(0, str(RACINE / "tools"))
import perf  # noqa: E402
from commun import donnees  # noqa: E402

CARTE = RACINE / "out" / "carte"
# nom : (x, y, x regardé, y regardé, hauteur m, tangage)
VUES = {
    "esplanade": (2072, -2609, 2072, -2000, 1.7, -2),       # transition ville -> bayou
    "faubourg": (2750, -3050, 2850, -2900, 1.7, -2),
    "bayou": (2665, -1614, 2900, -1500, 3.0, -6),
    "delta_pineds": (1597, -762, 1700, -300, 8.0, -5),      # du bayou aux pinèdes
    "prairies": (-750, -1760, -750, -1000, 1.7, -3),
    "lac": (-550, -350, -180, 330, 25.0, -8),
    "monts": (1375, 2074, 1900, 2800, 14.0, -4),
    "neiges": (77, 3288, -750, 5050, 6.0, 8),               # montée vers les neiges, sommet White Tooth
    "fleuve": (-1970, -3925, -1900, -4300, 5.0, -8),        # le fleuve en rase campagne
    "plages": (5900, -1350, 7450, -1800, 12.0, -6),         # la mer et le phare
    "survol": (2200, -4600, 1800, -3200, 350.0, -20),       # la ville et ses abords vus de haut
    "panorama": (-550, -3200, -550, 1500, 600.0, -12),      # la carte vers le nord
    "champs": (-2250, -3480, -2000, -3100, 1.7, -3),        # canne à sucre et chaume
    "champs_haut": (-2400, -3700, -1900, -3000, 45.0, -14),
    # bayou posé dans la grande carte : en arrivant par le sud, au village, vu de haut
    "zbayou_abord": (3061.2, -2459.8, 3031.4, -2385.6, 2.0, -4),
    "zbayou_village": (3189.2, -2236.2, 3200.3, -2183.3, 2.0, -6),
    "zbayou_haut": (3391.8, -2553.7, 3187.3, -2043.1, 140.0, -18),
    # gros plans des matières
    "prairies_pres": (-750, -1760, -750, -1000, 1.2, -45),
    "esplanade_pres": (2072, -2609, 2072, -2000, 1.2, -45),
    "neiges_pres": (77, 3288, -750, 5050, 1.7, -30),
    "bayou_pres": (2665, -1614, 2900, -1500, 1.7, -30),
}

# vues d'une zone posée, dans son plan : la place vient de sa fiche (monde/zones/*/zone.json), elles la suivent
# nom : (zone, x, y, x regardé, y regardé, hauteur m, tangage)
VUES_ZONES = {
    # Garden District : sur l'avenue, en arrivant de la campagne par l'ouest, vu de haut
    "garden": ("garden", -20, -3, 20, -3, 1.7, -2),
    "garden_abord": ("garden", -300, -12, -200, -12, 2.5, -4),
    "garden_haut": ("garden", -330, -150, 0, 0, 90.0, -16),
}


def vues_zones(theta, c_carte, c_ville):
    """VUES_ZONES en coordonnées de la carte, avec en plus le sol de la zone."""
    res = {}
    for nom, (cle, x, y, tx, ty, haut, tangage) in VUES_ZONES.items():
        P = donnees.places()[cle]
        a = math.radians(P["cap"])
        pts = []
        for i, j in ((x, y), (tx, ty)):
            u = P["u"] + i * math.cos(a) - j * math.sin(a) - c_ville[0]
            v = P["v"] + i * math.sin(a) + j * math.cos(a) - c_ville[1]
            pts += [c_carte[0] + u * math.cos(theta) - v * math.sin(theta), c_carte[1] + u * math.sin(theta) + v * math.cos(theta)]
        res[nom] = (*pts, haut, tangage, P["z"])
    return res


def sol(x, y, monde, boite, pas):
    """Altitude du sol ou de l'eau (le plus haut) au point (x, y) de la carte."""
    i, j = int(round((y - boite[1]) / pas)), int(round((x - boite[0]) / pas))
    h = float(monde["h"][i, j])
    return max(h, float(monde["eau"][i, j])) if monde["genre"][i, j] else h


def lieux():
    man = json.loads((CARTE / "socle" / "manifeste.json").read_text(encoding="utf-8"))
    m = json.loads((CARTE / "monde.json").read_text(encoding="utf-8"))
    monde = np.load(CARTE / "monde.npz")
    monde = {k: monde[k] for k in ("h", "eau", "genre")}
    R = man["repere"]
    c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
    res = {}
    vues = {n: (*q, None) for n, q in VUES.items()}
    vues.update(vues_zones(R["theta"], R["c_carte"], R["c_ville"]))
    for nom, (x, y, tx, ty, haut, tangage, plancher) in vues.items():
        dx, dy = x - R["c_carte"][0], y - R["c_carte"][1]
        X, Y = 100 * (R["c_ville"][0] + c * dx - s * dy), -100 * (R["c_ville"][1] + s * dx + c * dy)
        lacet = math.degrees(R["theta"] - math.atan2(ty - y, tx - x))
        z = sol(x, y, monde, m["boite"], m["pas"])
        z = 100 * (z if plancher is None else max(z, plancher))           # sous une zone, le sol du jeu est le sien, pas celui de la carte
        res[nom] = dict(lieu=(X, Y, z + 150, lacet), camera=[X, Y, z + 100 * haut, lacet, tangage, 80], tangage=tangage, tour=0)
    # dans la ville (repère d'Unreal du Vieux Carré) : mêmes points que les mesures de la ville
    for nom in ("bourbon", "jackson", "berge"):
        res[nom] = perf.LIEUX[nom]
    return res


def vues_du_quartier(cle, noms):
    """Vues de Data/<cle>/vues.json (repère du quartier) à leur place dans la grande carte."""
    P = donnees.places()[cle]
    a = math.radians(P["cap"])
    res = {}
    for v in json.loads((RACINE / "unreal/VieuxCarre/Data" / cle / "vues.json").read_text(encoding="utf-8"))["vues"]:
        if v["nom"] in noms:
            x, y, z = v["p"]
            X, Y = 100 * (P["u"] + x * math.cos(a) - y * math.sin(a)), -100 * (P["v"] + x * math.sin(a) + y * math.cos(a))
            Z, lacet = 100 * (P["z"] + z), -(P["cap"] + v["cap"])
            res[v["nom"]] = dict(lieu=(X, Y, Z + 30, lacet), camera=[X, Y, Z, lacet, v["tangage"], v.get("champ", 75)], tangage=v["tangage"], tour=0)
    return res


def vram(releve, arret):
    while not arret.is_set():
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
        if r.stdout.split():
            releve.append((time.time(), int(r.stdout.split()[0])))
        arret.wait(1.0)


def par_vue(d, releve):
    """Mémoire vidéo au plus pendant chaque étape, d'après les heures du journal du jeu (UTC)."""
    debuts = []
    for ligne in (d / "jeu.log").read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r"\[(\d{4}\.\d\d\.\d\d-\d\d\.\d\d\.\d\d):\d+\].*étape \d+/\d+ : (\w+)", ligne)
        if m:
            t = datetime.datetime.strptime(m[1], "%Y.%m.%d-%H.%M.%S").replace(tzinfo=datetime.timezone.utc).timestamp()
            debuts.append((t, m[2]))
    res = {}
    for k, (t, nom) in enumerate(debuts):
        fin = debuts[k + 1][0] if k + 1 < len(debuts) else t + 60
        v = [mo for tt, mo in releve if t + 1 <= tt < fin]
        res[nom] = max(v) if v else None
    return res


def planche(d, noms, mesures, mem):
    from PIL import Image, ImageDraw, ImageFont
    L, H = 1146, 480
    presentes = [n for n in noms if (d / f"{n}.png").exists()]
    if not presentes:
        return
    img = Image.new("RGB", (2 * L, H * math.ceil(len(presentes) / 2)), "black")
    try:
        police = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        police = ImageFont.load_default()
    for k, n in enumerate(presentes):
        x, y = (k % 2) * L, (k // 2) * H
        img.paste(Image.open(d / f"{n}.png").convert("RGB").resize((L, H)), (x, y))
        m = mesures.get(n, {})
        ImageDraw.Draw(img).text((x + 10, y + 8), "%s   %.0f i/s   GPU %.1f ms   VRAM %.1f Go" % (n, m.get("ips", 0), m.get("gpu_ms", 0), (mem.get(n) or 0) / 1024),
                                 fill="white", font=police, stroke_width=2, stroke_fill="black")
    img.save(d / "planche.jpg", quality=86)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("nom")
    a.add_argument("--vues")
    a.add_argument("--cvar", action="append", default=[])
    a.add_argument("--zone-vues", action="append", default=[], help="montagne:07_cascade,09_moulin : vues du quartier (Data/<zone>/vues.json) à leur place ici")
    a.add_argument("--essais", default="", help="0,1,2 : les vues de --zone-vues marquées d'une étoile sont reprises avec chaque valeur du réglage --essai")
    a.add_argument("--essai", default="")
    a.add_argument("--nuit", action="store_true")
    a.add_argument("--temps", default="", help="Couvert, Brume, Brouillard, Pluie, Orage (Data/meteo.json)")
    a.add_argument("--nature", action="append", default=[], help="03:clairiere,sentier : vues d'une zone naturelle (out/zones/<nn>/ue/pose/pose.json)")
    a.add_argument("--carte", default="/Game/Monde/L_Monde")     # /Game/Ville/L_VieuxCarre : la ville seule, pour comparer (bourbon, jackson, berge)
    o = a.parse_args()
    tous = lieux()
    noms = [n for n in o.vues.split(",") if n] if o.vues is not None else [] if o.zone_vues or o.nature else list(tous)
    for q in o.zone_vues:
        cle, _, v = q.partition(":")
        for nom, lieu in vues_du_quartier(cle, v.replace("*", "").split(",")).items():
            for x in o.essais.split(",") if o.essais and nom + "*" in v.split(",") else [""]:
                n = "%s_%s%s" % (cle, nom, "_e" + x.replace(".", "p") if x else "")
                tous[n] = dict(lieu, commandes=["%s %s" % (o.essai, x)]) if x else lieu
                noms.append(n)
    for q in o.nature:
        num, _, v = q.partition(":")
        vues = json.loads((CARTE.parent / "zones" / num / "ue/pose/pose.json").read_text(encoding="utf-8"))["vues"]
        for nom in v.split(",") if v else vues:
            f = vues[nom]
            n = "z%s_%s" % (num, nom)
            tous[n] = dict(lieu=(f["lieu_cm"][0], f["lieu_cm"][1], f["sol_cm"] + 130, f["lacet"]), camera=[*f["lieu_cm"], f["lacet"], f.get("tangage", 0), f.get("champ", 80)], tangage=0, tour=0)
            noms.append(n)
    for n in noms:
        tous[n] = dict(tous[n], nuit=int(o.nuit or tous[n].get("nuit", 0)))
        if o.temps:
            tous[n]["commandes"] = ["vc.meteo %s immediat" % o.temps] + list(tous[n].get("commandes", []))
    perf.LIEUX.update({n: tous[n] for n in noms})
    args = argparse.Namespace(variantes=None, lieu=[], lieux=",".join(noms), duree=8.0, preset=1, regle=[], cvar=o.cvar, pose=10.0, capture=True, csv=False, trace=False,
                              fin=[], exe=False, carte=o.carte, res="3440x1440", fenetre=False, arg=["-VCSansMenu"], limite=1500.0)
    releve, arret = [], threading.Event()
    fil = threading.Thread(target=vram, args=(releve, arret))
    fil.start()
    try:
        perf.lance(o.nom, args)
    finally:
        arret.set()
        fil.join()
        d = perf.PERF / o.nom
        if (d / "jeu.log").exists():
            mem = par_vue(d, releve)
            (d / "vram.json").write_text(json.dumps(mem, indent=1), encoding="utf-8")
            print("mémoire vidéo au plus par vue (Mo) :", mem)
            mesures = perf.lit(o.nom) if (d / "mesures.json").exists() else {}
            planche(d, noms, mesures, mem)


if __name__ == "__main__":
    main()
