"""Coulées de fleurs : des taches allongées, une couleur dominante chacune, tirées au hasard par grandes cases ancrées sur la
carte (donc prolongeables à toute la zone) et complétées par des taches posées à la main aux points de vue.
"""
import numpy as np

from nature.semis import bruit, graine_de, hache
from nature.terrain import lisse


class Taches:
    def __init__(self, secteur, boite):
        t = secteur.get("taches")
        self.noms = list(t["couleurs"]) if t else []
        self.graine = graine_de(secteur["graine"], "taches")
        self.liste = []                                   # (x, y, grand, petit, cap, indice, force)
        if not t:                                         # pas de coulées de fleurs (forêt, roche...)
            return
        pas = t["pas"]
        cum = np.cumsum([t["couleurs"][n] for n in self.noms], dtype=float)
        cum /= cum[-1]
        x0, y0, x1, y1 = boite
        for i in range(int(np.floor((x0 - pas) / pas)), int(np.ceil((x1 + pas) / pas))):
            for j in range(int(np.floor((y0 - pas) / pas)), int(np.ceil((y1 + pas) / pas))):
                h = [float(hache(i, j, self.graine, k)) for k in range(1, 8)]
                if h[0] > t["proba"]:
                    continue
                grand = t["rayon"][0] + (t["rayon"][1] - t["rayon"][0]) * h[3]
                cap = np.radians(t.get("cap_deg", 0.0)) + (h[5] - 0.5) * 1.2          # les coulées suivent le vent dominant
                self.liste.append(((i + h[1]) * pas, (j + h[2]) * pas, grand, grand * (0.3 + 0.3 * h[4]), cap,
                                   int(np.searchsorted(cum, h[6], side="right")), 0.9))
        for p in t.get("posees", []):
            self.liste.append((p["xy"][0], p["xy"][1], p["rayon"], p["rayon"] * p.get("largeur", 0.5),
                               np.radians(p.get("cap_deg", 0.0)), self.noms.index(p["fleur"]), p.get("force", 1.0) + 0.5))

    def lire(self, x, y):
        """(indice de la fleur dominante ou -1, force 0 à 1) aux points."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        # bords déchiquetés : langues et trouées à deux échelles
        xd = x + bruit(x, y, 23.0, self.graine + 1) * 13.0 + bruit(x, y, 6.0, self.graine + 2) * 3.5
        yd = y + bruit(x, y, 23.0, self.graine + 3) * 13.0 + bruit(x, y, 6.0, self.graine + 4) * 3.5
        nom = np.full(x.size, -1, np.int8)
        force = np.zeros(x.size, np.float32)
        rang = np.zeros(x.size, np.float32)
        xp, yp = np.ravel(xd), np.ravel(yd)
        # les points sont rangés par bandes d'abscisse : chaque tache ne regarde que les siens
        ordre = np.argsort(xp, kind="stable")
        xt = xp[ordre]
        for cx, cy, a, b, cap, k, f in self.liste:
            R = a * 1.2
            i0, i1 = np.searchsorted(xt, (cx - R, cx + R))
            q = ordre[i0:i1]
            q = q[np.abs(yp[q] - cy) < R]
            if not len(q):
                continue
            c, s = np.cos(cap), np.sin(cap)
            u = (xp[q] - cx) * c + (yp[q] - cy) * s
            v = -(xp[q] - cx) * s + (yp[q] - cy) * c
            val = lisse(1.15, 0.55, np.hypot(u / a, v / b))
            gagne = (val > 0) & (val * f > rang[q])
            q, val = q[gagne], val[gagne]
            rang[q], force[q], nom[q] = val * f, val, k
        nom, force = nom.reshape(x.shape), force.reshape(x.shape)
        troue = 0.55 + 0.45 * lisse(-0.35, 0.2, bruit(x, y, 4.0, self.graine + 8))      # l'herbe perce la coulée
        return nom, force * troue
