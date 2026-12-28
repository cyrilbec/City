"""Essai de marche dans la grande carte : le personnage est posé, marche droit devant lui, et l'outil relève chutes, blocages et images.

  python tools/marche_monde.py <nom>                      départs du menu « Se déplacer » (hors ville) et points de campagne
  python tools/marche_monde.py <nom> --menu               seulement les départs du menu ; --campagne : seulement la campagne
  python tools/marche_monde.py <nom> --seuls prairies,plage

Une seule session Unreal (verrous pris par perf.py), une demi-minute par point. Résultat : out/vieux_carre/unreal/perf/<nom>/marche.json et planche.jpg.
Points de campagne : au hasard (graine fixe) sur les chemins de chaque milieu, dans le sens du chemin. Défauts signalés : tombe sous le terrain, reste en l'air,
n'avance pas. Un personnage arrêté par un mur ou une maison est signalé aussi : regarder l'image avant de conclure.
"""
import argparse
import json
import math
import random
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "unreal" / "scripts")]
import numpy as np                 # noqa: E402
from PIL import Image, ImageDraw, ImageFont   # noqa: E402

from commun import donnees         # noqa: E402
import perf                        # noqa: E402

SOCLE = RACINE / "out" / "carte" / "socle"
MENU = RACINE / "unreal/VieuxCarre/Plugins/VCMenu/Source/VCMenu/Private/VCMenuSousSysteme.cpp"
ZONES = [None, "bayou", "garden", "fleuve", "montagne", None]          # numéros de carte de VCMenuSousSysteme.cpp
MILIEUX = ["campagne", "prairies", "bayou", "delta", "pins", "monts", "geants", "plage", "faubourgs", "champs", "lac", "sec", "industrie"]


def lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


class Carte:
    def __init__(self):
        self.man, self.m = lire(SOCLE / "manifeste.json"), lire(RACINE / "out/carte/monde.json")
        self.milieu = np.load(RACINE / "out/carte/monde.npz")["milieu"]
        R = self.R = self.man["repere"]
        self.c, self.s = math.cos(R["theta"]), math.sin(R["theta"])
        self.blocs = {tuple(int(v // self.man["taille_bloc_m"]) for v in b["boite"][:2]): k for k, b in self.man["blocs"].items()}
        self.sols = {}

    def ue(self, x, y):
        dx, dy = x - self.R["c_carte"][0], y - self.R["c_carte"][1]
        return 100 * (self.R["c_ville"][0] + self.c * dx + self.s * dy), -100 * (self.R["c_ville"][1] - self.s * dx + self.c * dy)

    def carte(self, X, Y):
        du, dv = X / 100 - self.R["c_ville"][0], -Y / 100 - self.R["c_ville"][1]
        return self.R["c_carte"][0] + self.c * du - self.s * dv, self.R["c_carte"][1] + self.s * du + self.c * dv

    def sol(self, x, y):
        """Hauteur (m) du terrain du socle, None hors des blocs."""
        t = self.man["taille_bloc_m"]
        k = self.blocs.get((int(x // t), int(y // t)))
        if k is None or not (SOCLE / "blocs" / k / "terrain.npz").exists():
            return None
        if k not in self.sols:
            d = np.load(SOCLE / "blocs" / k / "terrain.npz")
            self.sols[k] = (d["z_cm"] / 100.0, float(d["pas"]), self.man["blocs"][k]["boite"])
        z, pas, b = self.sols[k]
        a, c = (x - b[0]) / pas, (y - b[1]) / pas
        i, j = min(int(a), z.shape[1] - 2), min(int(c), z.shape[0] - 2)
        a, c = a - i, c - j
        return float((1 - a) * (1 - c) * z[j, i] + a * (1 - c) * z[j, i + 1] + (1 - a) * c * z[j + 1, i] + a * c * z[j + 1, i + 1])

    def milieu_de(self, x, y):
        b, p = self.m["boite"], self.m["pas"]
        i, j = int(round((x - b[0]) / p)), int(round((y - b[1]) / p))
        return self.m["milieux"][self.milieu[j, i]] if 0 <= j < self.milieu.shape[0] and 0 <= i < self.milieu.shape[1] else ""


def departs_du_menu():
    res = {}
    motif = r'\{ TEXT\("([^"]+)"\), TEXT\("[^"]*"\), FVector\(([-\d.]+), ([-\d.]+), ([-\d.]+)\), ([-\d.]+)f(?:, (\d))? \}'
    for nom, x, y, z, cap, n in re.findall(motif, MENU.read_text(encoding="utf-8")):
        if not n:
            continue
        P = donnees.places()[ZONES[int(n)]] if ZONES[int(n)] else dict(u=0.0, v=0.0, z=0.0, cap=0.0)          # 5 : coordonnées du monde
        a = math.radians(-P["cap"])                                 # comme VCZones::Lire
        x, y, z = float(x), float(y), float(z)
        cle = re.sub(r"\W+", "_", nom.lower().replace("é", "e").replace("ê", "e").replace("ô", "o").replace("è", "e").replace("î", "i")).strip("_")[:44]
        res[cle] = dict(lieu=(100 * P["u"] + x * math.cos(a) - y * math.sin(a), -100 * P["v"] + x * math.sin(a) + y * math.cos(a), 100 * P["z"] + z, float(cap) - P["cap"]))
    return res


def campagne(K):
    lignes = {}
    for f in sorted((SOCLE / "blocs").glob("*/lignes.json")):
        for l in lire(f):
            if l["genre"] in ("sentier", "chemin", "route", "rue") and len(l["pts"]) >= 4:
                p, q = l["pts"][len(l["pts"]) // 2 - 1], l["pts"][len(l["pts"]) // 2]
                lignes.setdefault(K.milieu_de(p[0], p[1]), []).append((p, q))
    res = {}
    for m in MILIEUX:
        if lignes.get(m):
            p, q = random.Random(7).choice(lignes[m])
            X, Y = K.ue(p[0], p[1])
            res[m] = dict(lieu=(X, Y, 100 * max(p[2], K.sol(p[0], p[1]) or p[2]) + 130, math.degrees(K.R["theta"] - math.atan2(q[1] - p[1], q[0] - p[0]))))
    return res


def juge(K, r):
    """-> (défauts, chiffres) d'une marche : r["pas"] = [s, x, y, z des pieds, mode, vitesse]."""
    P = np.array(r.get("pas") or [[0] * 6], float)
    d = float(np.hypot(*(P[-1, 1:3] - P[0, 1:3]))) / 100
    air = float((P[:, 4] == 3).mean())                              # MOVE_Falling
    H = [K.sol(*K.carte(x, y)) for x, y in P[:, 1:3]]
    ecart = [z / 100 - h for z, h in zip(P[:, 3], H) if h is not None]
    L = []
    if ecart and min(ecart) < -1.5:
        L.append("sous le terrain (%.1f m)" % min(ecart))
    if air > 0.3:
        L.append("en l'air %d %% du temps" % (100 * air))
    if d < 0.35 * P[-1, 0]:
        L.append("n'avance presque pas (%.1f m en %d s)" % (d, P[-1, 0]))
    elif np.median(P[-8:, 5]) < 20:
        L.append("arrêté après %.0f m" % d)
    return L, dict(distance_m=round(d, 1), ecart_sol_m=[round(min(ecart), 2), round(max(ecart), 2)] if ecart else None, denivele_m=round((P[-1, 3] - P[0, 3]) / 100, 1))


def planche(d, noms, bilan):
    n, w, h = 3, 760, 318
    I = Image.new("RGB", (n * w, h * math.ceil(len(noms) / n)))
    f = ImageFont.truetype("arial.ttf", 19)
    for k, nom in enumerate(noms):
        x, y = k % n * w, k // n * h
        if (d / (nom + ".png")).exists():
            I.paste(Image.open(d / (nom + ".png")).convert("RGB").resize((w, h)), (x, y))
        q = bilan.get(nom, {})
        t = nom + "  " + ("; ".join(q.get("defauts", ["pas de mesure"])) or "%.0f m, bien" % q["distance_m"])
        ImageDraw.Draw(I).text((x + 8, y + 6), t, font=f, fill=(255, 120, 90) if q.get("defauts", 1) else (255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    I.save(d / "planche.jpg", quality=88)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("nom")
    a.add_argument("--menu", action="store_true")
    a.add_argument("--campagne", action="store_true")
    a.add_argument("--seuls", default="")
    a.add_argument("--duree", type=float, default=9.0)
    a.add_argument("--nuit", action="store_true")
    a.add_argument("--cvar", action="append", default=[])
    o = a.parse_args()
    K = Carte()
    P = {}
    if o.menu or not o.campagne:
        P.update(departs_du_menu())
    if o.campagne or not o.menu:
        P.update(campagne(K))
    if o.seuls:
        P = {k: v for k, v in P.items() if any(s in k for s in o.seuls.split(","))}
    for v in P.values():
        v.update(marche=1, tour=0, tangage=-6, duree=o.duree, nuit=int(o.nuit))
    perf.LIEUX.update(P)
    noms = list(P)
    perf.lance(o.nom, argparse.Namespace(variantes=None, lieu=[], lieux=",".join(noms), duree=o.duree, preset=1, regle=[], cvar=o.cvar, pose=4.0, capture=True, csv=False,
                                         trace=False, fin=[], exe=False, carte="/Game/Monde/L_Monde", res="1720x720", fenetre=False, arg=["-VCSansMenu"], limite=2400.0))
    d = perf.PERF / o.nom
    bilan = {}
    for nom, r in perf.lit(o.nom).items():
        L, chiffres = juge(K, r)
        bilan[nom] = dict(defauts=L, **chiffres)
        print("%-46s %s %s" % (nom, "DÉFAUT : " + " ; ".join(L) if L else "bien", chiffres))
    (d / "marche.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=1), encoding="utf-8")
    planche(d, noms, bilan)


if __name__ == "__main__":
    main()
