"""Contrôles automatiques du socle exporté, sans Unreal.

    python tools/socle_controle.py [--socle out/carte/socle] [--blocs A1,B2]

Erreurs (code 1) : bords de blocs voisins qui ne se raccordent pas, modèle inconnu, cassable hors des petits objets et
véhicules, enfant qui ne serait pas invulnérable. Alertes : objets flottants ou enfouis, chemin traversant un bâtiment,
budgets dépassés. Détail dans controles.json.
"""
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from commun import catalogue, donnees

RACINE = Path(__file__).resolve().parent.parent
BATI = ("bati", "public")


def hauteur(z, pas, x, y):
    n = z.shape[0]
    i, j = min(max(y / pas, 0), n - 1.001), min(max(x / pas, 0), n - 1.001)
    a, b = int(i), int(j)
    u, v = i - a, j - b
    return ((z[a, b] * (1 - v) + z[a, b + 1] * v) * (1 - u) + (z[a + 1, b] * (1 - v) + z[a + 1, b + 1] * v) * u)


def controler(socle, choix=None):
    socle = Path(socle)
    cfg = donnees.socle()
    cat = catalogue.modeles()
    dest = donnees.destruction()
    man = json.loads((socle / "manifeste.json").read_text(encoding="utf-8"))
    blocs = man["blocs"]
    err, alerte = [], []
    compte = Counter()
    repere = man["repere"]
    ca, sa = math.cos(-repere["theta"]), math.sin(-repere["theta"])
    cv = cfg["vieux_carre"]

    def vers_ville(x, y):
        dx, dy = x - repere["c_carte"][0], y - repere["c_carte"][1]
        return repere["c_ville"][0] + ca * dx - sa * dy, repere["c_ville"][1] + sa * dx + ca * dy

    def pres_ville(x, y):
        u, w = vers_ville(x, y)
        x0, y0, x1, y1 = cv["emprise_terre"]
        return x0 - 15 < u < x1 + 15 and cv["emprise_eau"][1] - 15 < w < y1 + 15

    def sur_eau_ville(x, y, z):                      # le fleuve de la ville (niveau 0) n'est pas dans le socle : ses barques y flottent
        u, w = vers_ville(x, y)
        x0, y0, x1, y1 = cv["emprise_eau"]
        return x0 < u < x1 and y0 < w < y1 and abs(z) < 0.6

    # -------------------------------------------------- catalogue et règles
    autorises = {"vitre", "bouteille", "vaisselle", "bocal", "lanterne", "caisse", "tonneau", "pot", "cloture_planches", "petit_meuble",
                 "voiture", "camion", "charrette", "caleche", "tramway", "barque"}
    for n, e in cat.items():
        if e["cassable"] and n not in autorises:
            err.append("catalogue : « %s » est cassable, ce n'est ni un petit objet prévu ni un véhicule" % n)
    enf = dest["vivants"]["enfants"]
    if enf.get("vulnerable") or enf.get("ciblable") or not enf.get("invulnerable"):
        err.append("destruction.json : les enfants doivent être invulnérables et non ciblables")

    bords = {}
    ids = sorted(choix) if choix else sorted(blocs)
    for ident in ids:
        b = blocs[ident]
        d = socle / "blocs" / ident
        x0, y0, x1, y1 = b["boite"]
        z = None
        if (d / "terrain.npz").exists():
            t = np.load(d / "terrain.npz")
            z, pas = t["z_cm"] / 100.0, float(t["pas"])
            bords[ident] = (z, pas)
            for n, v in (("triangles_terrain", b["comptes"].get("triangles_terrain", 0)),):
                if v > cfg["budgets_par_bloc"][n]:
                    alerte.append(("budget", ident, "%s %d" % (n, v)))
        for n in ("instances", "instances_solides", "cassables", "vehicules"):
            v = b["comptes"].get(n, 0) + (b["comptes"].get("sous_etage", 0) if n == "instances" else 0)
            if v > cfg["budgets_par_bloc"][n]:
                alerte.append(("budget", ident, "%s %d (au plus %d)" % (n, v, cfg["budgets_par_bloc"][n])))
        eau = np.load(d / "eau.npz") if (d / "eau.npz").exists() else None
        poses = json.loads((d / "poses.json").read_text(encoding="utf-8")) if (d / "poses.json").exists() else {}
        murs = []
        for modele, grp in poses.items():
            e = cat.get(modele)
            if e is None:
                err.append("%s : modèle inconnu « %s »" % (ident, modele))
                continue
            compte["poses"] += len(grp["poses"])
            if e["categorie"] in BATI and modele not in ("cheminee", "public_puits"):
                murs += grp["poses"]
            if z is None or e["categorie"] == "ouvrage" or modele in ("pilotis", "flottante", "coque", "bac"):
                continue
            for p in grp["poses"]:
                x, y = p[0] - x0, p[1] - y0
                sol = hauteur(z, bords[ident][1], x, y)
                if eau is not None:
                    ei, ej = min(int(y // 10), eau["genre"].shape[0] - 1), min(int(x // 10), eau["genre"].shape[1] - 1)
                    if eau["genre"][ei, ej] and eau["z_cm"][ei, ej] / 100.0 > sol:       # sur l'eau : ça flotte, c'est voulu
                        continue
                if pres_ville(p[0], p[1]) or sur_eau_ville(p[0], p[1], p[2]):
                    continue
                ecart = p[2] - sol
                if ecart > cfg["controles"]["flottant_m"]:
                    alerte.append(("flottant", ident, "%s à (%.0f, %.0f) : %.1f m au-dessus" % (modele, p[0], p[1], ecart)))
                elif ecart < -cfg["controles"]["enfoui_m"] - (4.0 if e["categorie"] in BATI else 0):      # le bâti se cale sur son coin le plus bas
                    alerte.append(("enfoui", ident, "%s à (%.0f, %.0f) : %.1f m sous le sol" % (modele, p[0], p[1], -ecart)))
        if (d / "lignes.json").exists() and murs:
            M = np.array([m[:7] for m in murs])
            for l in json.loads((d / "lignes.json").read_text(encoding="utf-8")):
                if l["genre"] not in ("route", "chemin", "rue"):
                    continue
                P = np.array(l["pts"])[:, :2]
                dx = P[:, None, 0] - M[None, :, 0]
                dy = P[:, None, 1] - M[None, :, 1]
                c, s_ = np.cos(M[:, 3]), np.sin(M[:, 3])
                u, v = dx * c + dy * s_, -dx * s_ + dy * c
                dedans = (np.abs(u) < M[:, 4] / 2 - 1.0) & (np.abs(v) < M[:, 5] / 2 - 1.0)
                for k in np.flatnonzero(dedans.any(axis=0)):
                    alerte.append(("chemin_bouche", ident, "%s à travers un bâtiment (%.0f, %.0f)" % (l["genre"], M[k, 0], M[k, 1])))
        if (d / "vie.json").exists():
            vie = json.loads((d / "vie.json").read_text(encoding="utf-8"))
            for groupe in ("habitants", "passants", "faune", "betes"):
                for g in vie[groupe]:
                    if g.get("age") == "enfant":
                        compte["enfants"] += 1
                        if g.get("vulnerable") or g.get("ciblable") or not g.get("invulnerable") or g.get("vie") is not None or g.get("blessure") is not None:
                            err.append("%s : enfant non protégé %s" % (ident, g.get("id")))
                    elif g.get("age") == "adulte":
                        compte["adultes"] += 1
                    else:
                        compte["groupes_animaux"] += 1
    # -------------------------------------------------- raccords entre voisins
    pos = {(round(blocs[i]["boite"][0]), round(blocs[i]["boite"][1])): i for i in bords}
    T = int(man["taille_bloc_m"])
    for (x, y), i in pos.items():
        for (dx, dy), axe in (((T, 0), "est"), ((0, T), "nord")):
            j = pos.get((x + dx, y + dy))
            if not j:
                continue
            (za, pa), (zb, pb) = bords[i], bords[j]
            a = za[:, -1] if axe == "est" else za[-1, :]
            c = zb[:, 0] if axe == "est" else zb[0, :]
            compte["raccords"] += 1
            if pa == pb:
                ecart = float(np.abs(a - c).max())
                if ecart > 0.02:
                    err.append("raccord %s / %s : %.2f m" % (i, j, ecart))
            else:                                     # pas différents : la jupe doit couvrir l'écart
                fin, gros, pf, pg = (a, c, pa, pb) if pa < pb else (c, a, pb, pa)
                s = np.arange(len(fin)) * pf
                ecart = float(np.abs(fin - np.interp(s, np.arange(len(gros)) * pg, gros)).max())
                if ecart > man["jupe_m"]:
                    alerte.append(("raccord", i, "avec %s (pas différents) : %.1f m, jupe %.0f m" % (j, ecart, man["jupe_m"])))
    par = Counter(a[0] for a in alerte)
    res = {"date": time.strftime("%Y-%m-%d %H:%M"), "blocs": len(ids), "erreurs": err[:200], "nb_erreurs": len(err),
           "nb_alertes": dict(par), "alertes": {k: [a[1] + " : " + a[2] for a in alerte if a[0] == k][:60] for k in par}, "comptes": dict(compte)}
    (socle / "controles.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


def main(argv=None):
    import argparse
    a = argparse.ArgumentParser()
    a.add_argument("--socle", default=str(RACINE / "out" / "carte" / "socle"))
    a.add_argument("--blocs", default="")
    o = a.parse_args(argv)
    res = controler(o.socle, [b for b in o.blocs.split(",") if b] or None)
    c = res["comptes"]
    print("contrôles : %d blocs, %d objets, %d raccords, %d adultes, %d enfants (tous vérifiés invulnérables), %d groupes d'animaux" % (
        res["blocs"], c.get("poses", 0), c.get("raccords", 0), c.get("adultes", 0), c.get("enfants", 0), c.get("groupes_animaux", 0)))
    print("erreurs : %d" % res["nb_erreurs"])
    for e in res["erreurs"][:10]:
        print("  " + e)
    print("alertes : %s" % (", ".join("%s %d" % kv for kv in res["nb_alertes"].items()) or "aucune"))
    for k, l in res["alertes"].items():
        for e in l[:3]:
            print("  %s | %s" % (k, e))
    return 1 if res["nb_erreurs"] else 0


if __name__ == "__main__":
    sys.exit(main())
