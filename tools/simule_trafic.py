"""Simule hors Unreal la circulation (voitures et calèches) sur les vrais circuits et compte recouvrements et blocages.

    python tools/simule_trafic.py --extraire C.json          rejoue le placement de foule.py (faux module unreal, rien n'est écrit) : circuits, modèles, départs
    python tools/simule_trafic.py C.json --regle avant|apres [--duree 600] [--dt 0.1] [--decale 0] [--graine G] [--json F]
    python tools/simule_trafic.py C.json --statique [--vie F]      circuits contre véhicules garés ; véhicules arrêtés contre chemins des piétons

« avant » : règle V9 de VCNatif.cpp (AvanceVoiture, vc.trafic 0). « apres » : unreal/scripts/trafic.py, la règle de VCTrafic.cpp.
--graine G : autres départs, tirés au hasard (défaut : ceux du niveau). Sans piéton ni promeneuse, sauf --pietons P (arrêts imposés au hasard).
"""
import argparse
import collections
import json
import math
import os
import random
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import trafic as T  # noqa: E402

EXPORT = RACINE / "out" / "vieux_carre" / "unreal"


class Fin(Exception):
    pass


def extraire(sortie):
    """Circuits, modèles, vitesses et départs exacts du niveau : foule.etape_placer jusqu'aux voitures comprises."""
    sys.path.insert(0, str(RACINE / "tools"))
    import verif_trajets_obstacles as vt
    os.environ["VC_HORS_UNREAL"], os.environ["VC_M4_GARDE"] = "1", "0"
    sys.modules["unreal"] = vt.Faux()
    ecrit, Path.write_text = Path.write_text, lambda *a, **k: 0        # rien n'est écrit dans le projet
    import foule
    rec, cur = [], {}
    circuit0, charge0 = foule.Circulation.circuit, foule.charge

    def circuit(self, ids, *a, **k):
        pts, z = circuit0(self, ids, *a, **k)
        cur.clear()
        cur.update(ids=ids, pts=[[100.0 * p[0], 100.0 * p[1]] for p in pts], zone=sorted(z))
        return pts, z

    class Acteur(vt.Faux):
        def set_editor_property(self, n, v):
            if n in ("Dist", "Vitesse", "TempsArret"):
                self.__dict__["_v"][n] = v

    def spawn(cls, loc, rot=None, label=None, dossier=None):
        if dossier != "Foule/Voitures":
            return vt.Faux("acteur")
        a = Acteur("voiture")
        a.__dict__["_v"] = dict(cur, label=label)
        rec.append(a.__dict__["_v"])
        return a

    def charge(c):
        if rec and "/Modules/SM_" in c and "__" not in c and not c.endswith("SM_mule"):
            rec[-1]["module"] = c.rsplit("SM_", 1)[1]
        return charge0(c)

    def fin(*a, **k):
        raise Fin

    foule.Circulation.circuit, foule.spawn_bp, foule.charge = circuit, spawn, charge
    foule.composant = lambda a, nom: vt.Faux("composant " + nom)
    foule.attache = lambda a, nom, **k: vt.Faux(nom)
    foule.metiers.planifie = fin
    try:
        foule.etape_placer()
    except Fin:
        pass
    Path.write_text = ecrit
    Path(sortie).write_text(json.dumps(rec), encoding="utf-8")
    print(len(rec), "véhicules ;", collections.Counter(r["module"] for r in rec))


def garees():
    return T.garees(EXPORT)


def case(x, y, m=1000.0):
    return int(x // m), int(y // m)


def ecartee(a, b, marge):
    """Boîte a réduite de `marge` sur ses quatre côtés (contacts d'arrondi non comptés)."""
    return T.touche((a[0], a[1], a[2], a[3], a[4] - marge, a[5] - marge), b)


def statique(rec, vie):
    """(1) circuits qui passent sur un véhicule garé ; (2) stations où un véhicule peut attendre et qui couvrent un chemin de piéton."""
    G = garees()
    gr = collections.defaultdict(list)
    for i, g in enumerate(G):
        gr[case(*g[2][:2])].append(i)
    V = json.loads(Path(vie).read_text(encoding="utf-8"))["pietons"]
    nd = {n["id"]: (100.0 * n["x"], 100.0 * n["y"]) for n in V["noeuds"]}
    ped = collections.defaultdict(set)
    for i, e in enumerate(V["aretes"]):
        if e["type"] in ("escalier", "rampe"):
            continue
        a, b = nd[e["a"]], nd[e["b"]]
        for k in range(int(math.dist(a, b) // 200) + 2):
            t = min(1.0, k * 200 / (math.dist(a, b) or 1.0))
            ped[case(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)].add(i)
    traf = Tr = T.Trafic()
    Tr.passages = T.passages(json.loads(Path(vie).read_text(encoding="utf-8")))
    vs = []
    for i, r in enumerate(rec):
        ve = T.Vehicule(i, T.Chemin(r["pts"], r["zone"]), T.GABARITS[r["module"]], r["Vitesse"], r["TempsArret"], r["Dist"])
        Tr.ajoute(ve)
        vs.append((r, ve))
    vus, gar, pie, nst = set(), collections.Counter(), collections.Counter(), 0
    lieux = {}
    for r, ve in vs:
        cle = (tuple(r["ids"]), r["module"])
        if cle in vus:
            continue
        vus.add(cle)
        for k in range(ve.ch.n):
            b = ve.emprise(k * ve.ch.pas, False)
            cx, cy = case(b[0][0], b[0][1])
            vois = [(i, j) for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1)]
            for c in vois:
                for i in gr.get(c, ()):
                    if any(ecartee(p, q, 2.0) for p in b for q in G[i][1]):
                        gar[("caleche" if "caleche" in r["module"] else "voiture", i)] += 1
                        lieux[i] = (G[i][0], round(G[i][2][0] / 100, 1), round(G[i][2][1] / 100, 1))
            if traf and ve.zone_de(k) is None:
                nst += 1
                touch = set()
                for c in vois:
                    for i in ped.get(c, ()):
                        e = V["aretes"][i]
                        a, q = nd[e["a"]], nd[e["b"]]
                        L = math.dist(a, q) or 1.0
                        box = ((a[0] + q[0]) / 2, (a[1] + q[1]) / 2, (q[0] - a[0]) / L, (q[1] - a[1]) / L, L / 2, 30.0)
                        if any(T.touche(p, box) for p in b):
                            touch.add((e["type"], e["rue"]))
                for t in touch:
                    pie[t] += 1
    print("circuits distincts (modèle compris) :", len(vus), "; véhicules garés :", len(G))
    print("garés touchés par un circuit :", len({i for _, i in gar}), collections.Counter(k for k, _ in gar), sorted(lieux.values()))
    print("stations d'attente :", nst, "; sur l'axe d'un chemin de piéton (30 cm) :", sum(pie.values()), pie.most_common(8))


class Mesure:
    def __init__(self, noms):
        self.noms, self.G = noms, garees()
        self.gr = collections.defaultdict(list)
        for i, g in enumerate(self.G):
            self.gr[case(*g[2][:2])].append(i)
        self.dedans, self.evts, self.sec, self.lieux = set(), collections.Counter(), collections.Counter(), {}

    def releve(self, t, pas, bs):
        """bs : [(boîtes réelles, vitesse)]."""
        gr, ici = collections.defaultdict(list), set()
        for i, (b, _) in enumerate(bs):
            gr[case(b[0][0], b[0][1])].append(i)
        for i, (b, _) in enumerate(bs):
            cx, cy = case(b[0][0], b[0][1])
            ci = "caleche" in self.noms[i]
            for x in (cx - 1, cx, cx + 1):
                for y in (cy - 1, cy, cy + 1):
                    for j in gr.get((x, y), ()):
                        if j <= i:
                            continue
                        q = bs[j][0]
                        if any(ecartee(p, r, 2.0) for p in b for r in q):
                            cj = "caleche" in self.noms[j]
                            c = b[0][2] * q[0][2] + b[0][3] * q[0][3]
                            g = "calèche/calèche" if ci and cj else "voiture/calèche" if ci or cj else "voiture/voiture"
                            ici.add((i, j, g + (" même voie" if c > 0.9 else " face à face" if c < -0.9 else " carrefour")))
                    for j in self.gr.get((x, y), ()):
                        if any(ecartee(p, r, 2.0) for p in b for r in self.G[j][1]):
                            ici.add((i, -j - 1, ("calèche" if ci else "voiture") + ("/calèche arrêtée de la scène" if len(self.G[j][1]) > 1 or self.G[j][0] == "mule" else "/garée")))
        avant = {k[:2] for k in self.dedans}
        for k in ici:
            self.sec[k[2]] += pas
            if k[:2] not in avant:
                self.evts[k[2]] += 1
                b = bs[k[0]][0][0]
                self.lieux.setdefault(k[2], []).append((round(t, 1), self.noms[k[0]], round(b[0] / 100), round(b[1] / 100)))
        self.dedans = ici


def simule(rec, regle, duree, dt, graine, pietons, decale):
    rng = random.Random(graine or 1)
    if graine:
        for r in rec:
            r["Dist"] = rng.random() * T.Chemin(r["pts"], r["zone"]).L
    M = Mesure([r["module"] for r in rec])
    vs = [T.Vehicule(i, T.Chemin(r["pts"], r["zone"]), T.GABARITS[r["module"]], r["Vitesse"], r["TempsArret"], r["Dist"]) for i, r in enumerate(rec)]
    tr, dehors, deplaces = T.Trafic(), [], 0
    tr.passages = T.passages(json.loads((EXPORT.parent / "vie.json").read_text(encoding="utf-8")))
    if regle == "apres":
        for ve in vs:
            d = ve.D
            if not tr.ajoute(ve):
                dehors.append(ve)
            deplaces += ve.D != d
    else:
        for ve, r in zip(vs, rec):
            ve.zone_arret = [(ve.ch.cum[z[0]] - 15.0, ve.ch.cum[z[1]] + 15.0) for z in zip(r["zone"][::2], r["zone"][1::2])]
            ve.att = ve.bouchon = 0.0
            x, y = ve.ch.pos(ve.D)
            x2, y2 = ve.ch.pos(ve.D + 5)
            d = math.hypot(x2 - x, y2 - y)
            ve.cap = [x, y, (x2 - x) / d, (y2 - y) / d]
    n, t0, somme, nb, longs, maxi = int(duree / dt), time.time(), 0.0, 0, set(), 0.0
    arretp = {}
    accmax = 0.0
    for im in range(n):
        t = im * dt
        tr.t = t
        if regle == "apres":
            if dehors and im % 10 == 0:
                dehors = [v for v in dehors if not tr.ajoute(v)]
            for ve in vs:
                if ve.id not in tr.v:
                    continue
                pas = 1 if (ve.id * 7919) % 10 < 5 or not decale else decale          # cadence réduite de la moitié d'entre eux
                if (im + ve.id) % pas:
                    continue
                libre = 1e9
                if pietons:                                            # un piéton devant : la voiture doit s'arrêter dans la distance de freinage
                    if ve.id in arretp:
                        if t > arretp[ve.id][0]:
                            del arretp[ve.id]
                        else:
                            libre = max(0.0, arretp[ve.id][1] - ve.D)
                    elif ve.v > 50.0 and rng.random() < pietons * dt * pas:
                        arretp[ve.id] = (t + rng.uniform(2, 12), ve.D + ve.v ** 2 / 600.0 + 50.0)
                v0 = ve.v
                D0 = ve.D
                tr.avance(ve, dt * pas, libre)
                if ve.D < D0:
                    arretp.pop(ve.id, None)
                accmax = max(accmax, (v0 - ve.v) / (dt * pas))
        else:
            grille = collections.defaultdict(list)
            for ve in vs:
                grille[case(*ve.cap[:2])].append(ve)
            for ve in vs:
                x, y, ux, uy = ve.cap
                zone = any(a < ve.D < b for a, b in ve.zone_arret)
                ve.att = ve.att + dt if zone else 0.0
                S = (x + ux * 460, y + uy * 460, ux, uy, 220.0, 60.0)
                cx, cy = case(S[0], S[1])
                file = False
                for i in (cx - 1, cx, cx + 1):
                    for j in (cy - 1, cy, cy + 1):
                        for w in grille.get((i, j), ()):
                            if w is ve or file:
                                continue
                            X, Y, U, W = w.cap
                            file = T.touche(S, (X, Y, U, W, 230.0, 105.0)) or T.touche(S, (X + U * 460, Y + W * 460, U, W, 220.0, 60.0))
                ve.bouchon = (ve.bouchon + dt) % 18.0 if file else 0.0
                libre = (not zone or ve.att > ve.arret) and not (file and ve.bouchon < 15.0)
                ve.v = ve.vnom if libre else 0.0
                ve.arrete = 0.0 if libre else ve.arrete + dt
                ve.D = (ve.D + ve.v * dt) % ve.ch.L
                x, y = ve.ch.pos(ve.D)
                x2, y2 = ve.ch.pos(ve.D + 5)
                k = min(1.0, 8.0 * dt)
                ux, uy = ux + (x2 - x - ux * 5) / 5 * k, uy + (y2 - y - uy * 5) / 5 * k
                d = math.hypot(ux, uy) or 1.0
                ve.cap = [x, y, ux / d, uy / d]
        if im % max(1, round(0.5 / dt)) == 0:
            if regle == "apres":
                bs = [(ve.emprise(ve.D, False), ve.v) if ve.id in tr.v else ([(1e9 * (ve.id + 1), 0, 1, 0, 1, 1)], 0.0) for ve in vs]
            else:
                bs = [([(ve.cap[0] + ve.cap[2] * (r + a) / 2, ve.cap[1] + ve.cap[3] * (r + a) / 2, ve.cap[2], ve.cap[3], (a - r) / 2, w) for r, a, w in ve.boites], ve.v) for ve in vs]
            M.releve(t, 0.5, bs)
            for ve in vs:
                somme += ve.v
                nb += 1
                maxi = max(maxi, ve.arrete)
                if ve.arrete > 60.0:
                    longs.add(ve.id)
    res = {"regle": regle, "duree_s": duree, "dt_s": dt, "graine": graine, "vehicules": len(vs), "recouvrements": dict(M.evts), "secondes_de_recouvrement": {k: round(v, 1) for k, v in M.sec.items()},
           "arretes_plus_de_60_s": len(longs), "arret_le_plus_long_s": round(maxi, 1), "vitesse_moyenne_ms": round(somme / nb / 100, 2), "arretes_a_la_fin": sum(v.arrete > 60 for v in vs),
           "calcul_s": round(time.time() - t0, 1)}
    if regle == "apres":
        res.update(departs_deplaces=deplaces, sans_place=len(dehors), demandes=tr.essais, refus=tr.refus, stations_testees=tr.tests, freinage_max_ms2=round(accmax / 100, 2))
        res["bloques"] = [(M.noms[v.id], round(v.arrete), v.bloqueur, round(v.pose(v.D)[0] / 100), round(v.pose(v.D)[1] / 100)) for v in vs if v.arrete > 60][:20]
    res["exemples"] = {k: v[:4] for k, v in M.lieux.items()}
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("circuits", nargs="?")
    p.add_argument("--extraire")
    p.add_argument("--statique", action="store_true")
    p.add_argument("--vie", default=str(RACINE / "out" / "vieux_carre" / "vie.json"))
    p.add_argument("--regle", default="apres")
    p.add_argument("--duree", type=float, default=600.0)
    p.add_argument("--dt", type=float, default=0.1)
    p.add_argument("--decale", type=int, default=0)
    p.add_argument("--graine", type=int, default=0)
    p.add_argument("--pietons", type=float, default=0.0)
    p.add_argument("--json")
    p.add_argument("--texte", help="circuits en texte pour tools/banc_trafic.cpp")
    a = p.parse_args()
    if a.extraire:
        return extraire(a.extraire)
    rec = json.loads(Path(a.circuits).read_text(encoding="utf-8"))
    if a.texte:
        with open(a.texte, "w", encoding="ascii") as f:
            ps = T.passages(json.loads(Path(a.vie).read_text(encoding="utf-8")))
            print(len(ps), *[v for q in ps for v in q], file=f)
            print(len(rec), file=f)
            for r in rec:
                b, (ea, eb) = T.GABARITS[r["module"]]
                print(r["Vitesse"], r["TempsArret"], r["Dist"], len(b), ea, eb, *[v for q in b for v in q], len(r["pts"]), *[v for q in r["pts"] for v in q[:2]], len(r["zone"]), *r["zone"], file=f)
        return None
    if a.statique:
        return statique(rec, a.vie)
    r = simule(rec, a.regle, a.duree, a.dt, a.graine, a.pietons, a.decale)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
