"""Dégage le semis du bayou de ce qui est construit : arbres et plantes qui traversent ponts, pontons, tombeaux ou ruines, bêtes posées dans un tronc,
plantes en l'air sur un terrain retouché après le semis. Python pur (numpy) ; lit l'emprise `tools/bayou_emprises.npz`, écrite par
`tools/verif_collisions_bayou.py --emprises` à partir des maillages exportés.

    python tools/bayou_degage.py [--a-blanc]      corrige out/bayou/plan et unreal/VieuxCarre/Data/bayou (rejouable : rien à refaire la 2e fois)

Appelé aussi par bayou_plan.py et par l'étape `donnees` de unreal/scripts/bayou.py. Aucun tirage aléatoire : le reste du bayou ne bouge pas.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parent.parent
EMPRISES = RACINE / "tools" / "bayou_emprises.npz"
# rayon du tronc à hauteur d'homme (m, échelle 1), mesuré sur les maillages ; repris par VCBayou.cpp pour les capsules
TRONCS = dict(cypres1=.68, cypres2=.55, cypres3=.82, cypres4=.45, cypres5=.74, cypres7=.6, cypres8=.6, chene5=.7, chene6=.65, chene9=1.1, tree_stump_01=.6)
# hauteur des autres plantes (m, échelle 1) : sous un plancher plus haut, elles restent
PLANTES = dict(palmetto=1.0, fe1=1.6, fougere=.5, roseaux=1.6, iris=.8, root_cluster=1.3, dead_tree=.6, genou=.6, dry_=.4)


def lit_grille(dossier):
    g = (Path(dossier) / "grille.bin").read_bytes()
    nx, ny, pas = np.frombuffer(g[:12], np.int32)
    return np.frombuffer(g[12:12 + nx * ny * 2], np.int16).reshape(ny, nx) / 100., pas / 100.


def sol(H, pas, x, y):
    u, v = np.clip(np.asarray(x) / pas, 0, H.shape[1] - 1.001), np.clip(np.asarray(y) / pas, 0, H.shape[0] - 1.001)
    i, j = u.astype(int), v.astype(int)
    a, b = u - i, v - j
    return (H[j, i] * (1 - a) + H[j, i + 1] * a) * (1 - b) + (H[j + 1, i] * (1 - a) + H[j + 1, i + 1] * a) * b


class Emprises:
    """Carte (maille `m`) du plus bas des surfaces construites au-dessus du sol."""

    def __init__(self, chemin=EMPRISES):
        z = np.load(chemin)
        self.z, self.m, self.x0, self.y0 = z["zbas"], float(z["m"]), float(z["x0"]), float(z["y0"])

    def bas(self, x, y, r):
        """Surface construite la plus basse à moins de r mètres de (x, y) ; inf s'il n'y en a pas."""
        i0, i1 = int((x - r - self.x0) / self.m), int((x + r - self.x0) / self.m)
        j0, j1 = int((y - r - self.y0) / self.m), int((y + r - self.y0) / self.m)
        if i1 < 0 or j1 < 0 or i0 >= self.z.shape[1] or j0 >= self.z.shape[0]:
            return math.inf
        t = self.z[max(j0, 0):j1 + 1, max(i0, 0):i1 + 1]
        if not t.size or not np.isfinite(t).any():
            return math.inf
        j, i = np.mgrid[max(j0, 0):max(j0, 0) + t.shape[0], max(i0, 0):max(i0, 0) + t.shape[1]]
        dx = self.x0 + (i + .5) * self.m - x
        dy = self.y0 + (j + .5) * self.m - y
        t = t[dx * dx + dy * dy <= (r + self.m * .5) ** 2]
        return float(t.min()) if t.size else math.inf


def ouvre_grille(dossier, retires, gardes):
    """Efface de grille.bin les cases d'obstacle des troncs ôtés qu'aucun tronc gardé ne couvre."""
    f = Path(dossier) / "grille.bin"
    g = bytearray(f.read_bytes())
    nx, ny, pas = np.frombuffer(bytes(g[:12]), np.int32)
    pas, debut = pas / 100., 12 + int(nx) * int(ny) * 2
    for x, y, r in retires:
        n = int(r / pas) + 2
        for i in range(int(y / pas) - n, int(y / pas) + n + 1):
            for j in range(int(x / pas) - n, int(x / pas) + n + 1):
                u, v = j * pas, i * pas
                if 0 <= i < ny and 0 <= j < nx and math.hypot(u - x, v - y) < r + .25 and not any(math.hypot(u - a, v - b) < c + .25 for a, b, c in gardes):
                    g[debut + i * int(nx) + j] = 0
    f.write_bytes(bytes(g))


def famille(nom):
    return next((k for k in PLANTES if nom.startswith(k)), None)


def degage(dossier, ecrire=True):
    """Corrige semis/*.bin et plan.json de `dossier`. Rend le compte par cas."""
    dossier = Path(dossier)
    H, pas = lit_grille(dossier)
    E = Emprises()
    bilan = dict(troncs_retires=0, plantes_retirees=0, plantes_reposees=0, betes_deplacees=0)
    retires = []                                                         # troncs ôtés : la barque ne doit plus les heurter
    troncs = []                                                          # (x, y, rayon) des troncs gardés
    for f in sorted((dossier / "semis").glob("*.bin")):
        nom = f.stem
        T = np.fromfile(f, np.float32).reshape(-1, 7).copy()
        garde = np.ones(len(T), bool)
        h = sol(H, pas, T[:, 0], T[:, 1])
        fam = famille(nom)
        change = False
        if nom not in TRONCS and not nom.startswith(("nenuphar", "jacinthes", "cypres", "chene")):
            air = (T[:, 2] - h > .25) & (h > -.3)
            for k in np.flatnonzero(air):
                if E.bas(T[k, 0], T[k, 1], .45) > T[k, 2] + .45:          # rien dessous : elle pousse dans le vide
                    T[k, 2] = h[k] - .03
                    bilan["plantes_reposees"] += 1
                    change = True
        for k, t in enumerate(T):
            x, y, z, e = float(t[0]), float(t[1]), float(t[2]), float(t[4])
            base = max(z, float(h[k]))
            if nom in TRONCS:
                if E.bas(x, y, TRONCS[nom] * e + .1) < base + 4.0:
                    garde[k] = False
                    retires.append((x, y, .75 * e))
                    bilan["troncs_retires"] += 1
                else:
                    troncs.append((x, y, TRONCS[nom] * e))
            elif fam and E.bas(x, y, .15) < max(z, float(h[k]) - .1) + PLANTES[fam] * e:
                garde[k] = False
                bilan["plantes_retirees"] += 1
        if ecrire and (change or not garde.all()):
            T[garde].tofile(f)
    if ecrire and retires:
        ouvre_grille(dossier, retires, troncs)
    plan = json.loads((dossier / "plan.json").read_text(encoding="utf-8"))
    TA = np.array(troncs)
    cases = {}
    for x, y, r in TA:
        cases.setdefault((int(x // 8), int(y // 8)), []).append((x, y, r))

    def libre(x, y, jeu):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for a, b, r in cases.get((int(x // 8) + i, int(y // 8) + j), ()):
                    if math.hypot(x - a, y - b) < r + jeu:
                        return False
        return True

    def gene(x, y, z, t):
        base = max(z, float(sol(H, pas, x, y)))
        return not libre(x, y, .1 * t) or E.bas(x, y, .25 * t) < base + .6

    for b in plan["betes"]:
        if b["c"] in ("vol", "plane"):
            continue
        x, y, z = b["p"]
        if not gene(x, y, z, b["t"]):
            continue
        h0 = float(sol(H, pas, x, y))
        for r, a in ((r, a) for r in np.arange(.4, 8.1, .4) for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)):
            u, v = x + r * math.cos(a), y + r * math.sin(a)
            h1 = float(sol(H, pas, u, v))
            zz = z + h1 - h0 if b["c"] in ("broute", "saute", "repos", "guet") else z
            if abs(h1 - h0) < .12 and not gene(u, v, zz, b["t"]) and libre(u, v, .5):
                b["p"] = [round(float(u), 2), round(float(v), 2), round(float(zz), 2)]
                bilan["betes_deplacees"] += 1
                break
    if ecrire and bilan["betes_deplacees"]:
        (dossier / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return bilan


def main():
    ecrire = "--a-blanc" not in sys.argv
    for d in (RACINE / "out" / "bayou" / "plan", RACINE / "unreal" / "VieuxCarre" / "Data" / "bayou"):
        if (d / "plan.json").exists():
            print(d.relative_to(RACINE), degage(d, ecrire), "" if ecrire else "(à blanc)")


if __name__ == "__main__":
    main()
