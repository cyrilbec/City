"""Lieux de pose et trajets de vol des oiseaux, vérifiés contre les volumes de la ville (voir docs/UNREAL.md, « Oiseaux »). Sans Unreal ; numpy.

    python unreal/scripts/vols_oiseaux.py                  écrit unreal/VieuxCarre/Data/oiseaux.json, puis contrôle
    python unreal/scripts/vols_oiseaux.py --controle       rejoue seulement (anciens et nouveaux trajets), code 1 si un nouveau trajet traverse
Options : --sortie FICHIER, --bilan FICHIER (JSON), --carte IMAGE, --refaire (oublie la grille gardée dans out/<ville>/oiseaux).

La ville est mise dans une grille de 25 cm (hauteur : 64 tranches de 50 cm, un entier de 64 bits par colonne) :
  - surfaces des maillages uniques (murs, toits, galeries, cathédrale, square, fils) et des modules copiés (arbres avec leur feuillage, lampadaires,
    garde-corps, poteaux, mobilier, voitures garées...), échantillonnées tous les 20 cm ;
  - intérieur des bâtiments de city.json, plein.
Une copie élargie de 25 à 50 cm autour de chaque objet (demi-envergure du pigeon : 33 cm) sert à choisir les trajets ; la grille brute sert à compter les
traversées. Ne sont pas dedans, donc testés en jeu : passants, le joueur, voitures et calèches qui roulent (VCOiseaux.cpp).

Fichier (repère d'Unreal, cm) :
  lieux    [x, y, z, rayon de promenade à pied, genre (0 sol, 1 garde-corps)]
  liens    [a, b, flèche, hauteur, rampe] : trajet entre deux lieux, valable dans les deux sens ; courbe : fonction `trajet` ci-dessous et
           FVCTrajet (VCVolOiseau.h), à changer ensemble
  pigeons  [x, y d'origine dans l'export, lieu]
  boucles  courbes fermées des groupes en vol, avec leurs oiseaux
  perchoirs  mouettes : place, lacet, boucle, courbes de départ et d'arrivée (Bézier)
"""
import argparse
import json
import math
import random
import re
import struct
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import obstacles  # noqa: E402

RACINE = ICI.parents[1]
VILLE = RACINE / "out" / "vieux_carre"
EXPORT = VILLE / "unreal"
DONNEES = RACINE / "unreal" / "VieuxCarre" / "Data"
T0 = time.time()

PAS, DZ = .25, .5                                   # m
X0, Y0, X1, Y1 = -720., -480., 720., 345.
NX, NY = int(round((X1 - X0) / PAS)), int(round((Y1 - Y0) / PAS))
U = np.uint64
IGNORE = re.compile(r"^(pigeon\d|vol\d|mouette\d|loin_|gommes|megots|feuilles|papier|grass|weed|herbe_|zebra|carriageway|manhole|avaloir)")

# cm, s. Sources : take-off 1,5 m/s à l'horizontale, vol 4,5 m/s, ailes surtout, pattes un quart (Berg et Biewener, J. Exp. Biol. 213, 2010) ; le reste est estimé.
REGLES = {
    "pigeon": {"vmax": 680., "v0": 160., "saut": 1400., "acc": 480., "frein": 380., "lateral": 620., "vfin": 70.},
    "mouette": {"vmax": 850., "v0": 200., "saut": 1200., "acc": 320., "frein": 260., "lateral": 560., "vfin": 90.},
}
DECAL = 400.                                        # cm : écart de départ (le pigeon marche autour de son lieu) effacé sur cette distance
RAYON_LIBRE_BEC = 130.                              # cm : autour d'un perchoir, son propre support ne compte pas


def log(*a):
    print(f"[vols {time.time() - T0:6.1f}s]", *a, flush=True)


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ==================================================================== grille
def lit_fbx(chemin):
    """Triangles (n, 3, 3) d'un FBX binaire exporté par Blender (repère de Blender, m)."""
    d = Path(chemin).read_bytes()

    def tableaux(nom, code, typ):
        cle, res, p = bytes([len(nom)]) + nom + code, [], 0
        while True:
            p = d.find(cle, p)
            if p < 0:
                return res
            q = p + len(cle)
            n, enc, lon = struct.unpack("<III", d[q:q + 12])
            brut = d[q + 12:q + 12 + lon]
            res.append(np.frombuffer(zlib.decompress(brut) if enc else brut, typ, n))
            p = q + 12 + lon
    tris = []
    for v, i in zip(tableaux(b"Vertices", b"d", "<f8"), tableaux(b"PolygonVertexIndex", b"i", "<i4")):
        v = v.reshape(-1, 3).astype("f4")
        fin = np.flatnonzero(i < 0)
        i = np.where(i < 0, ~i, i)
        deb = np.concatenate(([0], fin[:-1] + 1))
        n = fin - deb + 1
        for k in range(1, int(n.max()) - 1 if len(n) else 0):          # éventail
            m = n > k + 1
            tris.append(v[np.stack((i[deb[m]], i[deb[m] + k], i[deb[m] + k + 1]), 1)])
    return np.concatenate(tris) if tris else np.zeros((0, 3, 3), "f4")


def points(tris, pas=.2):
    """Points semés sur les triangles, à moins de `pas` les uns des autres (par lots)."""
    if not len(tris):
        return
    cote = np.sqrt(np.max([((tris[:, a] - tris[:, b]) ** 2).sum(1) for a, b in ((0, 1), (1, 2), (2, 0))], 0))
    n = np.maximum(1, np.ceil(cote / pas)).astype(int)
    for k in np.unique(n):
        t = tris[n == k]
        a, b = np.meshgrid(np.arange(k + 1), np.arange(k + 1))
        g = (a + b) <= k
        w = np.stack((a[g], b[g], k - a[g] - b[g]), 1).astype("f4") / k
        lot = max(1, 2_000_000 // len(w))
        for s in range(0, len(t), lot):
            yield np.einsum("pk,tkc->tpc", w, t[s:s + lot]).reshape(-1, 3)


def pose(G, p):
    i, j, k = ((p[:, 0] - X0) / PAS).astype(int), ((p[:, 1] - Y0) / PAS).astype(int), np.floor(p[:, 2] / DZ).astype(int)
    m = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (k >= 0) & (k < 64) & (p[:, 2] > .36)          # (sol, bordures : franchis)
    c = i[m].astype(np.int64) * NY + j[m]
    k = k[m]
    F = G.reshape(-1)
    for q in np.unique(k):
        s = c[k == q]
        F[s] |= U(1) << U(q)


def grille(refaire=False):
    f = VILLE / "oiseaux" / "grille.npz"
    src = max((EXPORT / n).stat().st_mtime for n in ("instances.bin", "manifest.json"))
    if f.is_file() and not refaire and f.stat().st_mtime > src:
        return np.load(f)["G"]
    G = np.zeros((NX, NY), np.uint64)
    man = lit_json(EXPORT / "manifest.json")
    nt = 0
    for nom, m in man["meshes"].items():
        s = m.get("source") or nom.split("__")[0]
        if s in ("sol", "cours") or s.endswith(("_sal", "_mousse")):
            continue
        t = lit_fbx(EXPORT / m["fbx"])
        nt += len(t)
        for p in points(t, .25):
            pose(G, p)
    log("maillages uniques :", nt, "triangles")
    copies = obstacles.lit_instances(EXPORT / "instances.bin", {k for k in man["modules"] if not IGNORE.match(k)})
    nc = 0
    for nom, cps in copies.items():
        m = man["modules"][nom]
        b0, b1 = np.array(m["boite"][0]), np.array(m["boite"][1])
        if (b1 - b0).max() < .25 or (b1[2] - b0[2] < .12 and b1[2] < .3):
            continue
        t = lit_fbx(EXPORT / m["fbx"])
        if not len(t):
            continue
        vus = [np.unique(np.round(p / .18).astype(np.int32), axis=0) for p in points(t)]
        p = np.unique(np.concatenate(vus), axis=0).astype("f4") * .18
        c = np.array([list(q[:9]) for q in cps], "f4")
        lot = max(1, 3_000_000 // len(p))
        for s in range(0, len(c), lot):
            q = c[s:s + lot]
            w = p[None] * q[:, None, 6:9]
            # rotation d'Euler XYZ de Blender
            for ax, (a, b) in ((0, (1, 2)), (1, (2, 0)), (2, (0, 1))):
                co, si = np.cos(q[:, None, 3 + ax]), np.sin(q[:, None, 3 + ax])
                u, v = w[..., a].copy(), w[..., b].copy()
                w[..., a], w[..., b] = u * co - v * si, u * si + v * co
            pose(G, (w + q[:, None, :3]).reshape(-1, 3))
        nc += len(c)
    log("copies :", nc)
    for b in lit_json(VILLE / "city.json")["buildings"]:
        for v in b["volumes"]:
            P = np.array([q[:2] for q in v["poly"]["pts"]])
            i0, j0 = np.floor((P.min(0) - (X0, Y0)) / PAS).astype(int)
            i1, j1 = np.ceil((P.max(0) - (X0, Y0)) / PAS).astype(int)
            i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, NX), min(j1, NY)
            if i0 >= i1 or j0 >= j1:
                continue
            x, y = np.meshgrid(X0 + (np.arange(i0, i1) + .5) * PAS, Y0 + (np.arange(j0, j1) + .5) * PAS, indexing="ij")
            k0, k1 = int(v.get("z", 0.) / DZ), min(63, int((v.get("z", 0.) + v["height"]) / DZ))
            G[i0:i1, j0:j1][dans(x, y, P)] |= U(((1 << (k1 + 1)) - 1) & ~((1 << k0) - 1))
    f.parent.mkdir(exist_ok=True)
    np.savez_compressed(f, G=G)
    log("grille faite :", int((G != 0).sum()), "colonnes occupées")
    return G


def dans(x, y, P):
    r = np.zeros(np.shape(x), bool)
    for (x1, y1), (x2, y2) in zip(P, np.roll(P, -1, 0)):
        c = (y1 > y) != (y2 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= c & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    return r


def elargit(G):
    D = np.zeros_like(G)
    for dx in range(-2, 3):
        for dy in range(-2, 3):
            if abs(dx) == 2 and abs(dy) == 2:
                continue
            D[max(dx, 0):NX + min(dx, 0), max(dy, 0):NY + min(dy, 0)] |= G[max(-dx, 0):NX + min(-dx, 0), max(-dy, 0):NY + min(-dy, 0)]
    return D | (D << U(1)) | (D >> U(1))


def occupe(G, P):
    """P : points (..., 3) dans le repère d'Unreal (cm) -> vrai là où la grille est pleine."""
    i, j = ((P[..., 0] / 100 - X0) / PAS).astype(int), ((-P[..., 1] / 100 - Y0) / PAS).astype(int)
    k = np.floor(P[..., 2] / 100 / DZ).astype(int)
    ok = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (k >= 0) & (k < 64)
    r = np.zeros(ok.shape, bool)
    r[ok] = (G[i[ok], j[ok]] >> k[ok].astype(np.uint64)) & U(1)
    return r


# ==================================================================== courbes (les mêmes que VCVolOiseau.h)
def trajet(A, B, fleche, haut, rampe, n=64):
    """(..., n+1, 3). En plan : Bézier dont le point de contrôle est au milieu, décalé de `fleche` ; hauteur : sinus sur `rampe` cm à chaque bout, plat au milieu."""
    A, B = np.asarray(A, float)[..., None, :], np.asarray(B, float)[..., None, :]
    fleche, haut, rampe = (np.asarray(q, float)[..., None] for q in (fleche, haut, rampe))
    t = np.linspace(0, 1, n + 1)
    d = B - A
    L = np.maximum(1., np.hypot(d[..., 0], d[..., 1]))
    kx, ky = (A[..., 0] + B[..., 0]) / 2 - d[..., 1] / L * fleche, (A[..., 1] + B[..., 1]) / 2 + d[..., 0] / L * fleche
    x = (1 - t) ** 2 * A[..., 0] + 2 * t * (1 - t) * kx + t * t * B[..., 0]
    y = (1 - t) ** 2 * A[..., 1] + 2 * t * (1 - t) * ky + t * t * B[..., 1]
    s = np.concatenate((np.zeros(x.shape[:-1] + (1,)), np.cumsum(np.hypot(np.diff(x), np.diff(y)), -1)), -1)
    S = s[..., -1:]
    z = A[..., 2] + d[..., 2] * s / S + haut * np.sin(np.pi / 2 * np.minimum(1, np.minimum(s, S - s) / rampe))
    return np.stack((x, y, z), -1)


def boucle(b, u):
    """Point de la boucle à l'angle u (rad, sens compris) ; ellipse tournée, hauteur en sinus."""
    co, si = math.cos(b["ang"]), math.sin(b["ang"])
    u = np.asarray(u, float)
    x, y = b["a"] * np.cos(u), b["b"] * np.sin(u) * b["sens"]
    return np.stack((b["c"][0] + x * co - y * si, b["c"][1] + x * si + y * co, b["c"][2] + b["dz"] * np.sin(u + b["ph"])), -1)


def bezier(P, n=48):
    t = np.linspace(0, 1, n + 1)[:, None]
    P = [np.asarray(q, float) for q in P]
    return (1 - t) ** 3 * P[0] + 3 * t * (1 - t) ** 2 * P[1] + 3 * t * t * (1 - t) * P[2] + t ** 3 * P[3]


# ==================================================================== choix des lieux et des liens
def anciens_pigeons():
    cp = obstacles.lit_instances(EXPORT / "instances.bin", {"pigeon0", "pigeon1", "pigeon2"})
    return np.array([(100 * q[0], -100 * q[1], 100 * q[2]) for k in cp for q in cp[k]])


def couche(D, x, y, z, haut):
    """Colonne libre de z à z + haut (cm) ?"""
    r = np.ones(np.shape(x), bool)
    for dz in range(5, int(haut), 25):
        r &= ~occupe(D, np.stack((x, y, np.full(np.shape(x), 0.) + z + dz), -1))
    return r


def choisit(D, G, rng):
    P = anciens_pigeons()
    city = lit_json(VILLE / "city.json")
    nr = np.random.default_rng(rng.randrange(1 << 30))
    # sol permis : trottoir des îlots bâtis (dalle moins parcelles) ; ailleurs, à moins de 1,8 m d'un pigeon de l'export à la même hauteur
    blocs = [(b["kind"], np.array([q[:2] for q in b["slab"]["pts"]]) * (100, -100), np.array([q[:2] for q in b["land"]["pts"]]) * (100, -100)) for b in city["blocks"]]
    cles = {}
    for i, p in enumerate(P):
        cles.setdefault((int(p[0] // 200), int(p[1] // 200)), []).append(i)

    def proches(x, y, R=1):
        a, b = int(x // 200), int(y // 200)
        return [i for u in range(a - R, a + R + 1) for v in range(b - R, b + R + 1) for i in cles.get((u, v), ())]
    boites = [(q.min(0), q.max(0)) for _, q, _ in blocs]

    def bloc(x, y):
        for (k, s, l), (m0, m1) in zip(blocs, boites):
            if m0[0] < x < m1[0] and m0[1] < y < m1[1] and dans(np.array(x), np.array(y), s):
                return k, s, l
        return None

    def permis(x, y, z, marge=25.):
        b = bloc(x, y)
        if b and b[0] == "built":
            if abs(z - 16.) > 6 or dans(np.array(x), np.array(y), b[2]):
                return False
            return min(obstacles._dist_seg(x, y, *u, *v) for u, v in zip(b[1], np.roll(b[1], -1, 0))) > marge
        return any(abs(P[i][2] - z) < 2 and math.hypot(P[i][0] - x, P[i][1] - y) < 180 for i in proches(x, y))

    lieux, grid = [], {}

    def libre(x, y, d=42.):
        a, b = int(x // 100), int(y // 100)
        return all(math.hypot(lieux[i][0] - x, lieux[i][1] - y) > d for u in range(a - 1, a + 2) for v in range(b - 1, b + 2) for i in grid.get((u, v), ()))

    def ajoute(x, y, z, r, g):
        grid.setdefault((int(x // 100), int(y // 100)), []).append(len(lieux))
        lieux.append([x, y, z, r, g])
        return len(lieux) - 1

    def valable(x, y, z):
        return bool(couche(D, np.array(x), np.array(y), z, 200)) and permis(x, y, z)

    def promenade(x, y, z):
        for r in (90., 60., 35.):
            an = np.arange(12) * math.pi / 6
            xs, ys = x + r * np.cos(an), y + r * np.sin(an)
            if couche(D, xs, ys, z, 150).all() and all(permis(a, b, z, 20.) for a, b in zip(xs[::2], ys[::2])):
                return r
        return 0.
    pigeons, deplaces, perdus = [], 0, 0
    for p in P:
        ok = None
        for r in (0, 25, 50, 80, 110, 150, 200, 260, 320):
            for a in nr.permutation(1 if r == 0 else 10):
                x, y = p[0] + r * math.cos(a * .6283), p[1] + r * math.sin(a * .6283)
                if libre(x, y) and valable(x, y, p[2]):
                    ok = (x, y, r)
                    break
            if ok:
                break
        if not ok:
            perdus += 1
            pigeons.append([p[0], p[1], -1])
            continue
        deplaces += ok[2] > 0
        pigeons.append([p[0], p[1], ajoute(ok[0], ok[1], p[2], promenade(ok[0], ok[1], p[2]), 0)])
    log(len(P), "pigeons :", deplaces, "déplacés (objet trop près ou voisin collé),", perdus, "sans place")
    # places libres en plus : de quoi se poser ailleurs
    n0 = len(lieux)
    for p in P[nr.permutation(len(P))]:
        for _ in range(45):
            a, r = nr.uniform(0, 2 * math.pi), nr.uniform(450, 2800)
            x, y = p[0] + r * math.cos(a), p[1] + r * math.sin(a)
            if libre(x, y, 60.) and valable(x, y, p[2]):
                ajoute(x, y, p[2], promenade(x, y, p[2]), 0)
                break
    n1 = len(lieux)
    # garde-corps des galeries : le milieu de la lisse, rien au-dessus, rien de pendu ou posé à côté
    man = lit_json(EXPORT / "manifest.json")["modules"]
    autres = {k for k in man if re.match(r"railpot|jardin_rail|tapis_rail|colliers_rail|pennant|garland|suspension|flag|enseigne|pendu", k)}
    cp = obstacles.lit_instances(EXPORT / "instances.bin", {"rail", "rail_plain"} | autres)
    gene = {}
    for k in autres:
        for q in cp.get(k, ()):
            gene.setdefault((int(q[0] // 1), int(q[1] // 1), int(q[2] // 1)), 1)
    rails = [(q, man[k]["boite"][1][2]) for k in ("rail", "rail_plain") for q in cp.get(k, ()) if 2.5 < q[2] < 9]
    for q, h in (rails[i] for i in nr.permutation(len(rails))):
        if len(lieux) - n1 >= 450:
            break
        x, y, z = q[0] + .5 * q[6] * math.cos(q[5]), q[1] + .5 * q[6] * math.sin(q[5]), q[2] + h * q[8]
        if any((int(x // 1) + a, int(y // 1) + b, int(q[2] // 1) + c) in gene for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1, 2)):
            continue
        X, Y, Z = 100 * x, -100 * y, 100 * z
        if not proches(X, Y, 5) or not libre(X, Y, 90.):
            continue
        if couche(G, np.array(X), np.array(Y), Z + 45, 90):
            ajoute(X, Y, Z, 0., 1)
    log("places libres au sol :", n1 - n0, "; sur garde-corps :", len(lieux) - n1)
    return np.array(lieux), pigeons


def liens(D, L, nr, voulu=4):
    """Trajets libres d'un lieu à l'autre : pour chaque lieu, jusqu'à `voulu` directions différentes."""
    cel = {}
    for i, l in enumerate(L):
        cel.setdefault((int(l[0] // 800), int(l[1] // 800)), []).append(i)
    formes = np.array([(f, h, r) for f in (0., .14, -.14, .3, -.3, .5, -.5) for h, r in ((620, 850), (450, 620), (300, 480), (900, 1100), (170, 380))])
    res, vus, deg = [], {}, [0] * len(L)
    for i in nr.permutation(len(L)):
        a, b = int(L[i][0] // 800), int(L[i][1] // 800)
        v = np.array([j for u in range(a - 4, a + 5) for w in range(b - 4, b + 5) for j in cel.get((u, w), ()) if j != i])
        if not len(v):
            continue
        d = np.hypot(*(L[v, :2] - L[i, :2]).T)
        v = v[(d > 800) & (d < 3200) & ~((L[v, 4] == 1) & (L[i, 4] == 1))]
        v = nr.permutation(v)[:60]
        if not len(v):
            continue
        J, F = np.repeat(v, len(formes)), np.tile(formes, (len(v), 1))
        d = np.hypot(*(L[J, :2] - L[i, :2]).T)
        g = d > 2.1 * F[:, 2]
        J, F, d = J[g], F[g], d[g]
        if not len(J):
            continue
        A = np.broadcast_to(L[i, :3], (len(J), 3))
        T = trajet(A, L[J, :3], F[:, 0] * d, F[:, 1], F[:, 2], 44)
        T[..., 2] += 12.
        ok = ~touche(D, T, L[i], L[J])
        J, F, d, T = J[ok], F[ok], d[ok], T[ok]
        caps = vus.setdefault(i, [])
        ordre = np.argsort(np.abs(F[:, 0]) * 2 + np.abs(F[:, 1] - 500) / 900 + nr.uniform(0, .5, len(J)))
        for k in ordre:
            if deg[i] >= voulu:
                break
            j = int(J[k])
            c = math.atan2(T[k, 6, 1] - T[k, 0, 1], T[k, 6, 0] - T[k, 0, 0])
            c2 = math.atan2(T[k, -7, 1] - T[k, -1, 1], T[k, -7, 0] - T[k, -1, 0])
            loin = lambda q, s: all(abs(math.remainder(q - w, 2 * math.pi)) > .7 for w in s)
            if deg[j] >= voulu + 2 or not loin(c, caps):
                continue
            fin = trajet(L[i, :3], L[j, :3], F[k, 0] * d[k], F[k, 1], F[k, 2], 200)[None] + (0, 0, 12.)      # vérification serrée (15 cm)
            if touche(D, fin, L[i], L[j])[0]:
                continue
            caps.append(c)
            vus.setdefault(j, []).append(c2)
            deg[i] += 1
            deg[j] += 1
            res.append([int(i), j, round(float(F[k, 0] * d[k]), 1), float(F[k, 1]), float(F[k, 2])])
    deg = np.array(deg)
    log(len(res), "liens ; lieux au sol sans lien :", int((deg[L[:, 4] == 0] == 0).sum()), "; avec 1, 2, 3 et plus :", int((deg == 1).sum()), int((deg == 2).sum()), int((deg > 2).sum()))
    return res, deg


def reloge(L, pigeons, E):
    """Un pigeon dont le lieu n'a aucun trajet libre (sous une galerie basse, au fond d'un porche) est mis au lieu libre relié le plus proche ; les lieux
    sans trajet et sans pigeon sont retirés. Puis on échange de quoi laisser à chacun une issue : un pigeon dont tous les voisins sont pris est relogé aussi."""
    pl = np.array([p[2] for p in pigeons])
    vo = [[] for _ in L]
    for a, b, *_ in E:
        vo[a].append(b)
        vo[b].append(a)
    pris = np.zeros(len(L), bool)
    pris[pl[pl >= 0]] = True
    n = 0
    for tour in range(3):
        for i, p in enumerate(pigeons):
            k = pl[i]
            if k >= 0 and vo[k] and not all(pris[v] for v in vo[k]):
                continue
            q = (L[k, :2] if k >= 0 else np.array(p[:2]))
            d = np.hypot(*(L[:, :2] - q).T)
            for j in np.argsort(d)[:400]:
                if d[j] > 6000:
                    break
                if pris[j] or L[j, 4] == 1 or sum(not pris[v] for v in vo[j]) < 2:
                    continue
                if k >= 0:
                    pris[k] = False
                pl[i], pris[j] = j, True
                n += 1
                break
    garde = pris | np.array([len(v) > 0 for v in vo])
    neuf = np.cumsum(garde) - 1
    log("pigeons relogés près d'un trajet libre :", n, "; lieux gardés :", int(garde.sum()))
    return L[garde], [[p[0], p[1], int(neuf[k]) if k >= 0 else -1] for p, k in zip(pigeons, pl)], [[int(neuf[a]), int(neuf[b]), *r] for a, b, *r in E]


def touche(D, T, a, b):
    """Un point au moins du trajet dans la grille ? Autour d'un perchoir (genre 1), son support ne compte pas."""
    o = occupe(D, T)
    for l in (np.asarray(a), np.asarray(b)):
        l = np.broadcast_to(l, (len(T), 5))
        o &= ~((l[:, 4:5] == 1) & (np.linalg.norm(T - l[:, None, :3], axis=-1) < RAYON_LIBRE_BEC))
    return o.any(-1)


def groupes(D, rng):
    """Boucles des groupes en vol (place Jackson) et des mouettes (fleuve) : ellipses larges, montées douces, chaque oiseau à sa place dans le groupe."""
    cp = obstacles.lit_instances(EXPORT / "instances.bin", {"vol0", "vol1", "mouette0", "mouette1"})
    res, u = [], np.linspace(0, 2 * math.pi, 181)
    amas = []
    for q, m in sorted(((tuple(c[:3]), int(k[-1])) for k in ("vol0", "vol1") for c in cp.get(k, ())), key=lambda t: t[0]):
        for a in amas:
            if min(math.dist(q, w[0]) for w in a) < 6:
                a.append((q, m))
                break
        else:
            amas.append([(q, m)])
    mou = sorted(((tuple(c[:3]), int(k[-1])) for k in ("mouette0", "mouette1") for c in cp.get(k, ())), key=lambda t: t[0])
    amas = [("pigeon", a) for a in amas] + [("mouette", mou[i:i + 3]) for i in range(0, len(mou), 3)]
    for genre, a in amas:
        c = np.mean([q for q, _ in a], 0)
        pig = genre == "pigeon"
        fait = None
        for essai in range(400):
            v = rng.uniform(740, 880) if pig else rng.uniform(680, 800)
            A = rng.uniform(2200, 3600) if pig else rng.uniform(2600, 5200)
            B = max(rng.uniform(.62, .85) * A, math.sqrt(A * v * v / (981 * math.tan(math.radians(33 if pig else 27)))))
            if B > A:
                continue
            z = 100 * c[2] + essai * 4. if pig else rng.uniform(1000, 2100) + essai * 2.
            y = -100 * c[1] + rng.uniform(-400, 400) * (1 + essai / 40) if pig else rng.uniform(39000, 44500)
            b = {"genre": genre, "c": [round(100 * float(c[0]) + rng.uniform(-400, 400) * (1 + essai / 40), 0), round(y, 0), round(min(z, 2950.), 0)], "a": round(A), "b": round(B),
                 "ang": round(rng.uniform(0, math.pi) if pig else rng.uniform(-.25, .25), 3), "dz": round(rng.uniform(80, 220)), "ph": round(rng.uniform(0, 6.28), 2),
                 "sens": rng.choice((-1, 1)), "v": round(v), "oiseaux": []}
            ligne = boucle(b, u)
            t = np.gradient(ligne[:, :2], axis=0)
            t /= np.linalg.norm(t, axis=1)[:, None]
            n = np.stack((-t[:, 1], t[:, 0]), 1)
            ok = True
            for i, (q, m) in enumerate(a):
                o = [m, round(rng.uniform(0, 700) if pig else i * rng.uniform(900, 4000)), round(max(-220, min(220, rng.gauss(0, 100))) if pig else rng.uniform(-300, 300)),
                     round(rng.gauss(0, 60) if pig else rng.uniform(-150, 150)), round(rng.uniform(.95, 1.08), 2), round(rng.random(), 3)]
                T = ligne.copy()
                T[:, :2] += n * o[2]
                T[:, 2] += o[3]
                if occupe(D, T).any() or occupe(D, T + (0, 0, 60)).any() or occupe(D, T - (0, 0, 60)).any():
                    ok = False
                    break
                b["oiseaux"].append(o)
            if ok:
                fait = b
                break
        if fait:
            res.append(fait)
        else:
            log("groupe sans boucle libre :", genre, len(a), "oiseaux, vers", [round(float(q)) for q in c])
    log("boucles :", sum(b["genre"] == "pigeon" for b in res), "de pigeons,", sum(b["genre"] == "mouette" for b in res), "de mouettes ;", sum(len(b["oiseaux"]) for b in res), "oiseaux")
    return res


def perchoirs(D, B, rng):
    f = DONNEES / "animaux.json"
    if not f.is_file():
        return []
    res, rejets = [], 0
    bm = [i for i, b in enumerate(B) if b["genre"] == "mouette"]
    for q in lit_json(f)["mouettes"]["perchoirs"]:
        P = np.array(q[:3], float)
        r = {}
        for i in sorted(bm, key=lambda i: math.hypot(B[i]["c"][0] - P[0], B[i]["c"][1] - P[1]))[:5]:
            b = B[i]
            r = {"pos": q[:3], "lacet": q[3], "boucle": i}
            for sens in ("depart", "arrivee"):
                ok = None
                for _ in range(160):
                    u = rng.uniform(0, 2 * math.pi)
                    Q, t = boucle(b, u), boucle(b, u + .01) - boucle(b, u - .01)
                    t /= np.linalg.norm(t)
                    d = np.linalg.norm(Q - P)
                    if not 1500 < d < 6500:
                        continue
                    cap = math.atan2(Q[1] - P[1], Q[0] - P[0]) + rng.uniform(-.9, .9)
                    bout = P + np.array((math.cos(cap), math.sin(cap), .45 if sens == "depart" else .35)) * d * .33
                    C = [P, bout, Q - t * d * .36, Q] if sens == "depart" else [Q, Q + t * d * .36, bout, P]
                    T = bezier(C)
                    k = courbure(T)
                    if (k > 560 / 500 ** 2).any() or pente(T) > .62:
                        continue
                    oc = occupe(D, T) & (np.linalg.norm(T - P, axis=1) > RAYON_LIBRE_BEC)
                    if not oc.any() and T[:, 2].min() > P[2] - 1:
                        ok = [round(u, 4)] + [[round(float(x), 1) for x in c] for c in C[1:3]]
                        break
                if not ok:
                    r = {}
                    break
                r[sens] = ok
            if r:
                break
        if r:
            res.append(r)
        else:
            rejets += 1
    log("perchoirs de mouettes :", len(res), "avec départ et retour vérifiés ;", rejets, "écartés")
    return res


def pente(T):
    d = np.diff(T, axis=-2)
    return np.max(np.abs(d[..., 2]) / np.maximum(1, np.hypot(d[..., 0], d[..., 1])))


def courbure(T):
    """1/cm en chaque point (bouts : celle du voisin)."""
    d = np.diff(T, axis=-2)
    l = np.maximum(1e-3, np.linalg.norm(d, axis=-1))
    t = d / l[..., None]
    k = np.linalg.norm(np.diff(t, axis=-2), axis=-1) / (.5 * (l[..., 1:] + l[..., :-1]))
    return np.concatenate((k[..., :1], k, k[..., -1:]), -1)


# ==================================================================== contrôle
def reechantillonne(T, n=96):
    """Points à abscisse régulière (comme FVCTrajet::Construit). -> points, abscisses"""
    s = np.concatenate((np.zeros(T.shape[:-2] + (1,)), np.cumsum(np.linalg.norm(np.diff(T, axis=-2), axis=-1), -1)), -1)
    S = np.linspace(0, 1, n + 1) * s[..., -1:]
    out = np.empty(T.shape[:-2] + (n + 1, 3))
    for i in np.ndindex(T.shape[:-2]):
        for c in range(3):
            out[i][:, c] = np.interp(S[i], s[i], T[i][:, c])
    return out, S


def limites(P, S, R, vfin):
    """Vitesse permise en chaque point : virage, puis freinage à temps."""
    v = np.minimum(R["vmax"], np.sqrt(R["lateral"] / np.maximum(1e-7, courbure(P))))
    v[..., -1] = np.minimum(v[..., -1], vfin)
    ds = np.diff(S, axis=-1)
    for i in range(P.shape[-2] - 2, -1, -1):
        v[..., i] = np.minimum(v[..., i], np.sqrt(v[..., i + 1] ** 2 + 2 * R["frein"] * ds[..., i]))
    return v


def rejoue(P, S, R, dt=1 / 30, decal=None, vfin=None, v0=0.):
    """Rejoue des vols comme le jeu (FVCTrajet::Avance). -> positions (images, vols, 3), actif (images, vols), vitesses, accélérations"""
    n = len(P)
    vl = limites(P, S, R, R["vfin"] if vfin is None else vfin)
    L = S[:, -1]
    s, v, act = np.zeros(n), np.full(n, float(v0)), np.ones(n, bool)
    pos, vus, vit, acc = [], [], [], []
    m = P.shape[1] - 1
    r = np.arange(n)
    avant = P[:, 0] + (decal if decal is not None else 0)
    vv = None
    for _ in range(int(40 / dt)):
        k = np.minimum(m - 1, (s / L * m).astype(int))
        f = s / L * m - k
        cible = vl[r, k] * (1 - f) + vl[r, k + 1] * f
        a = np.where(v < R["v0"], R["saut"], R["acc"])
        v = np.where(cible > v, np.minimum(cible, v + a * dt), np.maximum(cible, v - 1.35 * R["frein"] * dt))
        s = np.minimum(L, s + v * dt)
        k = np.minimum(m - 1, (s / L * m).astype(int))
        f = (s / L * m - k)[:, None]
        p = P[r, k] * (1 - f) + P[r, k + 1] * f
        if decal is not None:
            w = np.clip(1 - s / DECAL, 0, 1)[:, None]
            p = p + decal * w * w * (3 - 2 * w)
        pos.append(p)
        vus.append(act.copy())
        w = (p - avant) / dt
        vit.append(np.linalg.norm(w, axis=1))
        acc.append(np.linalg.norm(w - vv, axis=1) / dt if vv is not None else np.zeros(n))
        vv, avant = w, p
        fini = s >= L - .5
        vit[-1], acc[-1] = np.where(fini, v, vit[-1]), np.where(fini, 0, acc[-1])      # (dernier pas, coupé par l'arrivée)
        act = act & ~fini
        if not act.any():
            break
    return np.array(pos), np.array(vus), np.array(vit), np.array(acc)


def mesure(G, pos, act, vit, acc, lib=None, bas=0.):
    """Traversées : vols dont le corps entre dans la grille brute."""
    o = occupe(G, pos + (0, 0, 12.)) & act
    if lib is not None:
        o &= ~lib(pos)
    v, a = np.where(act, vit, 0), np.where(act, acc, 0)
    return {"vols": int(act.shape[1]), "vols_qui_traversent": int(o.any(0).sum()), "vitesse_max_ms": round(float(v.max()) / 100, 2),
            "vitesse_moyenne_ms": round(float(v[act].mean()) / 100, 2), "acceleration_max_ms2": round(float(a.max()) / 100, 1),
            "acceleration_99e_centile_ms2": round(float(np.percentile(a[act], 99)) / 100, 1)}, o.any(0)


def avant_natif(G):
    """Anciens vols de VCNatif / BP_Pigeon : ligne droite en 5 s, arc de 4,5 m (mêmes tirages que oiseaux.py, graine 11)."""
    P = anciens_pigeons()
    rng = random.Random(11)
    XY = P[:, :2] / 100
    B = []
    for p in XY:
        d = np.hypot(*(XY - p).T)
        c = np.flatnonzero((d >= 12) & (d <= 35))
        if not len(c):
            c = np.flatnonzero((d >= 6) & (d <= 60))
        B.append(XY[c[rng.randrange(len(c))]] * 100 if len(c) else p * 100 + (1400, 0))
        rng.uniform(0, 9)
        rng.uniform(4, 9)
    B = np.array(B)
    t = np.arange(0, 5 + 1e-6, 1 / 30) / 5
    pos = P[None] + np.concatenate(((B - P[:, :2])[None] * t[:, None, None], np.broadcast_to((450 * np.sin(np.pi * t))[:, None, None], (len(t), len(P), 1))), -1)
    return pos


def avant_copies(G):
    """Anciens vols des copies animées (VCAnimaux) : tour en cercle de 5 à 10 m de large autour du point de départ, sans test."""
    P = anciens_pigeons()
    nr = np.random.default_rng(5)
    n = len(P)
    R, H, T, c = nr.uniform(260, 480, n), nr.uniform(260, 460, n), nr.uniform(3.8, 5.4, n), nr.uniform(0, 2 * math.pi, n)
    t = np.arange(0, 5.5, 1 / 30)[:, None]
    u = np.minimum(1, t / T)
    S = .45 * u + .55 * u * u * (3 - 2 * u)
    a, b = R * np.sin(2 * math.pi * S), R * (1 - np.cos(2 * math.pi * S))
    x, y = np.cos(c) * a - np.sin(c) * b, np.sin(c) * a + np.cos(c) * b
    z = H * np.sin(math.pi * u ** .72).clip(0) ** .85
    return P[None] + np.stack((x, y, z), -1), t < T


def avant_orbites():
    """Anciens groupes en vol (matériau M_OiseauVol) : cercle de 7 à 18 m autour de chaque point (tirage du matériau inconnu : quatre tirages par oiseau)."""
    cp = obstacles.lit_instances(EXPORT / "instances.bin", {"vol0", "vol1", "mouette0", "mouette1"})
    C = np.array([(100 * q[0], -100 * q[1], 100 * q[2]) for k in cp for q in cp[k]] * 4)
    nr = np.random.default_rng(6)
    R, v = 700 + 1100 * nr.random(len(C)), 650 + 350 * nr.random(len(C))
    t = np.arange(0, 18, 1 / 15)[:, None]
    a = v / R * t
    return C[None] + np.stack((R * np.cos(a), R * np.sin(a), 90 * np.sin(.45 * t + 40 * nr.random(len(C)))), -1)


def derivees(pos, dt):
    v = np.diff(pos, axis=0, prepend=pos[:1]) / dt
    a = np.linalg.norm(np.diff(v, axis=0, prepend=v[:1] * 0), axis=-1) / dt
    return np.linalg.norm(v, axis=-1), a


def controle(d, G, D):
    res = {"avant": {}, "apres": {}}
    p = avant_natif(G)
    tout = np.ones(p.shape[:2], bool)
    res["avant"]["pigeons_ligne_droite"], _ = mesure(G, p, tout, *derivees(p, 1 / 30))
    p, act = avant_copies(G)
    act = np.broadcast_to(act, p.shape[:2])
    res["avant"]["pigeons_tour"], _ = mesure(G, p, act, *derivees(p, 1 / 30))
    p = avant_orbites()
    v, a = derivees(p, 1 / 15)
    v[0], a[:3] = v[1], a[3]
    res["avant"]["groupes_orbites"], _ = mesure(G, p, np.ones(p.shape[:2], bool), v, a)
    log("avant :", json.dumps(res["avant"], ensure_ascii=False))
    # nouveaux vols : chaque lien dans les deux sens, départ décalé dans le rayon de promenade
    L, E = np.array(d["lieux"], float), np.array(d["liens"], float)
    ia, ib = E[:, 0].astype(int), E[:, 1].astype(int)
    T, S = reechantillonne(trajet(L[ia, :3], L[ib, :3], E[:, 2], E[:, 3], E[:, 4]))
    nr = np.random.default_rng(8)
    T = np.concatenate((T, T[:, ::-1]))
    S = np.concatenate((S, S))
    dep = np.concatenate((ia, ib))
    arr = np.concatenate((ib, ia))
    an, r = nr.uniform(0, 2 * math.pi, len(T)), L[dep, 3] * np.sqrt(nr.random(len(T)))
    dec = np.stack((r * np.cos(an), r * np.sin(an), r * 0), 1)
    pos, act, vit, acc = rejoue(T, S, REGLES["pigeon"], decal=dec)
    lib = lambda q: ((L[dep, 4] == 1) & (np.linalg.norm(q - L[dep, :3], axis=-1) < RAYON_LIBRE_BEC)) | ((L[arr, 4] == 1) & (np.linalg.norm(q - L[arr, :3], axis=-1) < RAYON_LIBRE_BEC))
    res["apres"]["pigeons"], mal = mesure(G, pos, act, vit, acc, lib)
    res["apres"]["pigeons"]["marge_de_25_cm_entamee"] = int((occupe(D, pos + (0, 0, 12.)) & act & ~lib(pos)).any(0).sum())
    res["apres"]["pigeons"]["duree_mediane_s"] = round(float(np.median(act.sum(0))) / 30, 1)
    # bout des ailes : 33 cm de chaque côté
    dd = np.gradient(pos[..., :2], axis=0)
    dd /= np.maximum(1e-6, np.linalg.norm(dd, axis=-1))[..., None]
    n = np.stack((-dd[..., 1], dd[..., 0], dd[..., 0] * 0), -1) * 33
    ailes = ((occupe(G, pos + n + (0, 0, 12.)) | occupe(G, pos - n + (0, 0, 12.))) & act & ~lib(pos)).any(0)
    res["apres"]["pigeons"]["ailes_qui_touchent"] = int(ailes.sum())
    fautifs = sorted({int(i) % len(E) for i in np.flatnonzero(mal | ailes)})
    # issues : à la mise en place, combien de trajets mènent à un lieu libre ?
    pris = np.zeros(len(L), bool)
    pl = np.array([q[2] for q in d["pigeons"]])
    pris[pl[pl >= 0]] = True
    issues = np.bincount(np.concatenate((ia[~pris[ib]], ib[~pris[ia]])), minlength=len(L))[pl[pl >= 0]]
    res["apres"]["issues_libres_par_pigeon"] = {"aucune": int((issues == 0).sum()), "une": int((issues == 1).sum()), "deux_et_plus": int((issues > 1).sum())}
    # boucles
    pire = {"pigeon": [0, 0, 0, 0], "mouette": [0, 0, 0, 0]}
    for b in d["boucles"]:
        T, S = reechantillonne(boucle(b, np.linspace(0, 2 * math.pi, 193)), 192)
        t = np.arange(0, S[-1] / b["v"], 1 / 15)
        for o in b["oiseaux"]:
            Q = np.stack([np.interp((t * b["v"]) % S[-1], S, T[:, c]) for c in range(3)], 1)
            g = np.gradient(Q[:, :2], axis=0)
            g /= np.linalg.norm(g, axis=1)[:, None]
            Q[:, :2] += np.stack((-g[:, 1], g[:, 0]), 1) * o[2]
            Q[:, 2] += o[3]
            v = np.diff(Q[2:-2], axis=0) * 15
            q = pire[b["genre"]]
            q[0] += 1
            q[1] += bool(occupe(G, Q).any())
            q[2] = max(q[2], float(np.linalg.norm(v, axis=1).max()))
            q[3] = max(q[3], float(np.linalg.norm(np.diff(v[::3], axis=0), axis=1).max() * 5))
    for g, q in pire.items():
        res["apres"]["groupes_" + g] = {"oiseaux": q[0], "qui_traversent": q[1], "vitesse_max_ms": round(q[2] / 100, 2), "acceleration_max_ms2": round(q[3] / 100, 1)}
    if d["perchoirs"]:
        C = []
        for q in d["perchoirs"]:
            b = d["boucles"][q["boucle"]]
            C.append(bezier([q["pos"], q["depart"][1], q["depart"][2], boucle(b, q["depart"][0])]))
            C.append(bezier([boucle(b, q["arrivee"][0]), q["arrivee"][1], q["arrivee"][2], q["pos"]]))
        P = np.repeat(np.array([q["pos"] for q in d["perchoirs"]], float), 2, 0)
        T, S = reechantillonne(np.array(C))
        lib = lambda q: np.linalg.norm(q - P, axis=-1) < RAYON_LIBRE_BEC
        par = np.arange(len(T)) % 2 == 0
        m = []
        for g, vf, v0 in ((par, 800., 0.), (~par, None, 800.)):
            k = np.flatnonzero(g)
            pos, act, vit, acc = rejoue(T[k], S[k], REGLES["mouette"], vfin=vf, v0=v0)
            acc[:1] = 0
            if v0:
                vit[0], acc[:2] = v0, 0
            PP = P[k]
            m.append(mesure(G, pos, act, vit, acc, lambda q: np.linalg.norm(q - PP, axis=-1) < RAYON_LIBRE_BEC)[0])
        res["apres"]["mouettes_depart"], res["apres"]["mouettes_arrivee"] = m
    log("après :", json.dumps(res["apres"], ensure_ascii=False))
    return res, fautifs


def carte(d, G, chemin):
    from PIL import Image, ImageDraw
    im = Image.fromarray((235 - 110 * (G[::4, ::4] != 0)).astype("u1").T[::-1]).convert("RGB")
    g = ImageDraw.Draw(im)
    f = lambda P: [(float((p[0] / 100 - X0)), float((Y1 + p[1] / 100))) for p in P]
    L = np.array(d["lieux"], float)
    for a, b, c, h, r in d["liens"]:
        g.line(f(trajet(L[a, :3], L[b, :3], c, h, r, 12)), fill=(60, 110, 200))
    for l in L:
        x, y = f([l])[0]
        g.point((x, y), fill=(200, 60, 30) if l[4] == 0 else (0, 140, 60))
    for b in d["boucles"]:
        g.line(f(boucle(b, np.linspace(0, 6.2832, 60))), fill=(190, 80, 190))
    im.save(chemin)


def ecrit(d, chemin):
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    lignes = ["{" + ",\n".join(f"{j(k)}:{j(v)}" for k, v in d.items()) + "}\n"]
    Path(chemin).write_text("".join(lignes), encoding="utf-8", newline="\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--controle", action="store_true")
    ap.add_argument("--refaire", action="store_true")
    ap.add_argument("--sortie", default=str(DONNEES / "oiseaux.json"))
    ap.add_argument("--bilan")
    ap.add_argument("--carte")
    a = ap.parse_args()
    G = grille(a.refaire)
    D = elargit(G)
    log("grille lue et élargie")
    if not a.controle:
        rng = random.Random(29)
        L, pigeons = choisit(D, G, rng)
        L[:, :3] = np.round(L[:, :3], 1)
        E, _ = liens(D, L, np.random.default_rng(31))
        L, pigeons, E = reloge(L, pigeons, E)
        B = groupes(D, rng)
        d = {"format": 1, "regles": REGLES, "lieux": [[round(float(x), 1) for x in l[:4]] + [int(l[4])] for l in L], "liens": E,
             "pigeons": [[round(float(p[0]), 1), round(float(p[1]), 1), p[2]] for p in pigeons], "boucles": B, "perchoirs": perchoirs(D, B, rng)}
        for _ in range(3):                                     # un lien fautif au rejeu (départ décalé) est retiré
            res, mal = controle(d, G, D)
            if not mal:
                break
            log("liens retirés après rejeu :", len(mal))
            m = set(mal)
            d["liens"] = [l for i, l in enumerate(d["liens"]) if i not in m]
        ecrit(d, a.sortie)
        log("écrit :", a.sortie, round(Path(a.sortie).stat().st_size / 1e3), "ko")
    else:
        d = lit_json(a.sortie)
        res, mal = controle(d, G, D)
    if a.bilan:
        Path(a.bilan).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.carte:
        carte(d, G, a.carte)
    pb = sum(v.get("vols_qui_traversent", 0) + v.get("qui_traversent", 0) for v in res["apres"].values())        # (bout d'aile compris dans "ailes_qui_touchent")
    log("traversées après :", pb)
    return 1 if pb else 0


if __name__ == "__main__":
    sys.exit(main())
