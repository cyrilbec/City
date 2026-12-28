"""Résultat de l'atelier du bayou, à plat : de out/secteurs/bayou/{grille.bin, plan.json, semis/, ajouts.json, envol.json, rituel.json} (déposés par
l'étape « donnees » de unreal/scripts/bayou.py) à plat.json et lots/, que tools/secteurs.py met au format commun. Python pur (numpy).

    python tools/bayou_secteur.py && python tools/secteurs.py ecrire bayou

Calculé ici, une fois pour toutes, plutôt que dans le jeu au chargement : les racines au pied des arbres, les champignons, et obstacles.bin (x, y, rayon,
genre) : 0 ce qui arrête le marcheur (troncs, arbres à terre, branches basses), 1 plantes à hauteur de buste, 2 couvert des grands arbres (la vue s'y
assombrit), 3 arbres du dortoir, absents de grille.bin, que la barque contourne. La carte à part (L_Bayou) garde les arbres semés hors de l'emprise ;
la grande carte a les siens.
"""
import json
import shutil
from pathlib import Path

import numpy as np

import bayou_degage
from commun import donnees, secteur

RACINE = Path(__file__).resolve().parents[1]
BRANCHES = RACINE / "tools" / "bayou_branches.json"          # tools/bayou_branches.py : disques (x, y, rayon, bas, haut) des branches basses
MESURES = RACINE / "monde" / "catalogue" / "mesures_quartiers.json"
MAILLAGES = "/Game/Bayou/Maillages/SM_"
CLAIRIERE = (562., 546., 13.)                                 # terre battue du rite : ni racine ni champignon (VCRituel.h)
# posés à la main, hors du semis : {maillage: [[x, y, z, angle, échelle], ...]} dans le plan du bayou. Le garde-corps au bout du ponton du village :
# au-delà, le platelage descend puis manque, et marcher droit depuis le départ du menu menait à l'eau.
DECOR = {"/Game/Montagne/Maillages/SM_mt_garde": [[460.5, 148.4, .55, 0., .85]]}
# rayon du tronc à hauteur d'homme (m, échelle 1), et écart des trois disques le long d'un arbre à terre ; le premier début qui convient
TRONCS = [(n, r, 0.) for n, r in bayou_degage.TRONCS.items() if n[:6] in ("cypres", "chene5", "chene6", "chene9")]
TRONCS += [("fe1", .12, 0.), ("tree_", .6, 0.), ("dead_tree_trunk_02", .45, 1.4), ("root_", .85, .9)]
# hauteur au-dessus du sol (m, échelle 1) des plantes qu'on écarte du buste, mesurée sur les FBX de out/bayou/ue/fbx
HAUTS = dict(roseaux0=1.81, roseaux1=1.043, roseaux2=2.061, fougere0=.137, fougere1=.061, palmetto0=1.191, palmetto1=1.133, palmetto2=.968,
             fe11=2.975, fe12=4.146, fe13=2.411, fe14=9.36, fe15=7.275, fe16=7.732, iris0=.897, iris1=.781, iris2=.793)
MARCHEUR, BUSTE, COUVERT, BARQUE = range(4)


def tire(g):
    """Le tirage du jeu (VCBayou.cpp, Tire) : de 0 à 1, toujours le même pour la même graine."""
    g = np.asarray(g, np.uint32)
    with np.errstate(over="ignore"):
        g = (g ^ np.uint32(61)) ^ (g >> np.uint32(16))
        g = g * np.uint32(9)
        g = g ^ (g >> np.uint32(4))
        g = g * np.uint32(0x27d4eb2d)
        g = g ^ (g >> np.uint32(15))
    return (g & np.uint32(0xffffff)).astype(np.float32) / np.float32(16777216)


def _entier(v):
    return (np.trunc(v).astype(np.int64) & 0xffffffff).astype(np.uint32)


def _troncs(nom, T):
    """Disques (x, y, rayon) qui arrêtent le marcheur."""
    t = next((t for t in TRONCS if nom.startswith(t[0])), None)
    if not t:
        return np.zeros((0, 3))
    pas = (-1, 0, 1) if t[2] else (0,)
    return np.concatenate([np.stack([T[:, 0] + k * t[2] * T[:, 4] * np.cos(T[:, 3]), T[:, 1] + k * t[2] * T[:, 4] * np.sin(T[:, 3]), t[1] * T[:, 4]], 1) for k in pas])


def _branches(disques, T, sol):
    """Branches de chêne entre les genoux et le front."""
    res = []
    co, si = np.cos(T[:, 3]) * T[:, 4], np.sin(T[:, 3]) * T[:, 4]
    for x, y, r, bas, haut in disques:
        u, v = T[:, 0] + x * co - y * si, T[:, 1] + x * si + y * co
        s = sol(u, v)
        ok = (s >= -.3) & (T[:, 2] + haut * T[:, 4] - s >= .35) & (T[:, 2] + bas * T[:, 4] - s <= 1.75)
        res.append(np.stack([u, v, r * T[:, 4]], 1)[ok])
    return np.concatenate(res)


def _racines(semis, sol):
    """{racine0-2, champi0-1: copies} au pied des arbres et du bois mort."""
    res = {}

    def ajoute(nom, k, n, x, y, z, a, e):
        for i in range(n):
            q = k == i
            res.setdefault("%s%d" % (nom, i), []).append(np.stack([x, y, z, a, e, 0 * x, 0 * x], 1)[q])
    for nom, T in semis.items():
        chene, cypres, mort = nom.startswith("chene"), nom.startswith("cypres"), nom.startswith(("dead_", "tree_"))
        if not (chene or cypres or mort):
            continue
        s = sol(T[:, 0], T[:, 1])
        T = T[(s >= .06) & (np.hypot(T[:, 0] - CLAIRIERE[0], T[:, 1] - CLAIRIERE[1]) >= CLAIRIERE[2])]
        x, y, e = T[:, 0], T[:, 1], T[:, 4]
        g = _entier(x * np.float32(977)) ^ _entier(y * np.float32(613))
        q = np.full(len(T), chene) | (cypres & (tire(g) < .6))
        ajoute("racine", (g % 3)[q], 3, x[q], y[q], sol(x, y)[q] - .03, -tire(g + 1)[q] * 2 * np.pi, (1.25 if chene else .9) * e[q])
        a, r = tire(g + 3) * 2 * np.pi, (1.1 if chene else .6) * e
        u, v = x + r * np.cos(a), y + r * np.sin(a)
        z = sol(u, v)
        q = (tire(g + 2) < (.9 if mort else .3)) & (z > .04)
        ajoute("champi", (g % 2)[q], 2, u[q], v[q], z[q], -tire(g + 4)[q] * 2 * np.pi, .8 + .9 * tire(g + 5)[q])
    return {k: np.concatenate(L) for k, L in res.items()}


def _obstacles(semis, ajouts, sol):
    branches, mesures = json.loads(BRANCHES.read_text(encoding="utf-8")), json.loads(MESURES.read_text(encoding="utf-8"))["maillages"]
    L = []

    def ajoute(genre, D):
        L.append(np.column_stack([D, np.full(len(D), genre)]))
    for nom, T in semis.items():
        T = T.astype(np.float64)
        ajoute(MARCHEUR, _troncs(nom, T))
        if nom in branches:
            ajoute(MARCHEUR, _branches(branches[nom], T, sol))
        dx, dy, _ = mesures[MAILLAGES + nom]["dim"]
        rayon = min(dx, dy) / 2 * T[:, 4]
        if nom in HAUTS:
            q = HAUTS[nom] * T[:, 4] > .75
            ajoute(BUSTE, np.column_stack([T[:, :2], np.minimum(rayon * .8, 1.6)])[q])
        if nom.startswith(("chene", "fe1")):
            ajoute(COUVERT, np.column_stack([T[:, :2], rayon * (.85 if nom.startswith("chene") else 1.)]))
        if nom.startswith(("cypres7", "cypres8")):
            ajoute(BARQUE, np.column_stack([T[:, :2], np.full(len(T), 1.2)]))
    for nom, T in ajouts.items():                              # les arbres ajoutés à la main sont solides eux aussi
        if not nom.startswith("fe1"):
            ajoute(MARCHEUR, _troncs(nom, np.asarray(T, np.float64)))
    return np.concatenate(L)


def lots(dossier):
    """(liste pour secteur.compose, {fichier relatif: source}) depuis lots/."""
    sources = {f.relative_to(Path(dossier) / "lots").as_posix(): f for f in sorted((Path(dossier) / "lots").rglob("*.bin"))}
    return [(MAILLAGES + f.stem, r, "carte" if r.startswith("hors_carte/") else None, None) for r, f in sources.items() if f.name != "obstacles.bin"], sources


def prepare(dossier):
    """Écrit plat.json et lots/."""
    dossier = Path(dossier)
    plan, ajouts = (json.loads((dossier / f).read_text(encoding="utf-8")) for f in ("plan.json", "ajouts.json"))
    H, pas = bayou_degage.lit_grille(dossier)
    sol = lambda x, y: bayou_degage.sol(H, pas, x, y)          # noqa: E731
    x0, y0, x1, y1 = next(s["place"]["emprise"] for f in donnees.ZONES.glob("*/zone.json") for s in json.loads(f.read_text(encoding="utf-8"))["secteurs"] if s.get("cle_unreal") == "bayou")
    dans = lambda T: (T[:, 0] >= x0) & (T[:, 0] <= x1) & (T[:, 1] >= y0) & (T[:, 1] <= y1)          # noqa: E731

    semis = {f.stem: np.fromfile(f, np.float32).reshape(-1, 7) for f in sorted((dossier / "semis").glob("*.bin"))}
    parts = {"": {n: T[dans(T)] for n, T in semis.items()}, "hors_carte": {n: T[~dans(T)] for n, T in semis.items()}}
    sortie = dossier / "lots"
    shutil.rmtree(sortie, ignore_errors=True)
    for part, S in parts.items():
        S = {**S, **_racines(S, sol)}
        copies = {n: [q for q in L if bool(dans(np.array([q[:2]]))[0]) == (not part)] for n, L in ajouts["copies"].items()}
        fichiers = {"semis/%s.bin" % n: T for n, T in S.items()}
        fichiers["obstacles.bin"] = _obstacles(parts[part], {n: L for n, L in copies.items() if L}, sol)
        for f, T in fichiers.items():
            if not len(T):
                continue
            (sortie / part / f).parent.mkdir(parents=True, exist_ok=True)
            np.asarray(T, np.float32).tofile(sortie / part / f)
        parts[part] = copies

    nom = lambda c: {MAILLAGES + n: L for n, L in c.items() if L}          # noqa: E731
    plat = {k: v for k, v in plan.items() if k not in ("lieux", "compte")}
    plat["lieux"] = [{"nom": q["nom"], "texte": q["texte"], "p": [q["x"], q["y"]], "cap": q["cap"], "acces": q["acces"]} for q in plan["lieux"]]
    plat.update(copies=nom(parts[""]), copies_carte=nom(parts["hors_carte"]), lampes=ajouts["lampes"], cloche=ajouts["cloche"], fumees=ajouts["fumees"], port=ajouts["port"])
    plat["copies"].update(DECOR)
    plat["perchoirs"] = json.loads((dossier / "envol.json").read_text(encoding="utf-8"))["perchoirs"]
    plat["rituel"] = json.loads((dossier / "rituel.json").read_text(encoding="utf-8"))
    (dossier / "plat.json").write_text(json.dumps(plat, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    prepare(secteur.atelier("bayou"))
