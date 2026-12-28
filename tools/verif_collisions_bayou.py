"""Contrôle chiffré des collisions et des placements du bayou (L_Bayou), sans Unreal : données de Data/bayou contre les maillages exportés.

    blender -b --factory-startup --python-exit-code 1 -P tools/verif_collisions_bayou.py [-- [--emprises] [--refaire] [dossier des données]]

Cas comptés : troncs et plantes dans une construction, plantes en l'air ou arbres enterrés, bêtes dans un tronc, une construction, en l'air ou
à terre quand elles nagent, lampes sans support ; lieux et bouts de sentier inaccessibles à pied (parcours d'une capsule de 34 cm, marche de 45 cm au
plus) ; intérieurs des maisons : cellules de plancher atteintes avec et sans la collision des meubles. Code 1 s'il reste un cas.
`--emprises` : écrit `tools/bayou_emprises.npz` (lu par `tools/bayou_degage.py`). Les maillages lus (out/bayou/ue/fbx) sont gardés dans
out/bayou/ue/cache_col ; `--refaire` les relit.
"""
import json
import math
import sys
from collections import deque
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "tools"))
import bayou_degage as BD  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
libres = [a for a in args if not a.startswith("--")]
D = Path(libres[0]) if libres else R / "out" / "secteurs" / "bayou"          # résultat de l'atelier
FBX, CACHE = R / "out" / "bayou" / "ue" / "fbx", R / "out" / "bayou" / "ue" / "cache_col"
CONSTRUIT = ["village_bati0", "village_bati1", "village_bati2", "pont0", "pont1", "passerelle", "chapelle", "tombes", "sucrerie", "epave", "cabane",
             "ponton_cabane", "ponton_chapelle", "ponton_epave", "ponton_lotus", "ponton_lucioles", "ponton_sucrerie"]
MEUBLES = ["village_decor0", "village_decor1", "village_decor2"]
SANS_COLLISION = ("velours", "toile", "flamme", "feu", "leaves", "perle", "chandelier", "plume", "braise")          # sections des meubles sans collision (bayou.py)


def maillage(n):
    """(sommets, triangles, matière par triangle) du FBX `n`, en mètres, repère du plan."""
    c = CACHE / f"{n}.npz"
    f = FBX / f"{n}.fbx"
    if c.exists() and "--refaire" not in args and c.stat().st_mtime > f.stat().st_mtime:
        z = np.load(c)
        return z["V"], z["T"], z["M"]
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(f))
    V, T, M, n0 = [], [], [], 0
    neufs = set(bpy.data.objects) - avant
    for o in neufs:
        if o.type != "MESH":
            continue
        me = o.data
        me.calc_loop_triangles()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        mw = np.array(o.matrix_world)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        tri = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", tri)
        mi = np.empty(len(me.loop_triangles), np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        noms = [m.name if m else "" for m in me.materials] or [""]
        V.append(co)
        T.append(tri.reshape(-1, 3) + n0)
        M += [noms[i] for i in mi]
        n0 += len(co)
    for o in neufs:
        bpy.data.objects.remove(o)
    V, T, M = np.concatenate(V).astype(np.float32), np.concatenate(T).astype(np.int32), np.array(M)
    CACHE.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(c, V=V, T=T, M=M)
    return V, T, M


H, PAS = BD.lit_grille(D)


def sol(x, y):
    return float(BD.sol(H, PAS, x, y))


def emprises(tris):
    m, x0, y0, x1, y1 = .25, 0., 0., 1000., 800.
    z = np.full((int((y1 - y0) / m), int((x1 - x0) / m)), np.inf, np.float32)
    A, B, C = tris[:, 0], tris[:, 1], tris[:, 2]
    L = np.maximum.reduce([np.linalg.norm(B - A, axis=1), np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)])
    n = np.clip(np.ceil(L / .12).astype(int), 1, 200)
    for k in np.unique(n):
        s = n == k
        u, v = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k)
        u, v = u[u + v <= 1.0001].ravel(), v[u + v <= 1.0001].ravel()
        P = (A[s, None] + u[None, :, None] * (B[s] - A[s])[:, None] + v[None, :, None] * (C[s] - A[s])[:, None]).reshape(-1, 3)
        h = BD.sol(H, PAS, P[:, 0], P[:, 1])
        ok = (P[:, 2] > np.maximum(h, 0) + .05) & (P[:, 0] >= x0) & (P[:, 0] < x1) & (P[:, 1] >= y0) & (P[:, 1] < y1)
        P = P[ok]
        np.minimum.at(z, (((P[:, 1] - y0) / m).astype(int), ((P[:, 0] - x0) / m).astype(int)), P[:, 2])
    np.savez_compressed(BD.EMPRISES, zbas=z, m=m, x0=x0, y0=y0)
    print("emprises :", int(np.isfinite(z).sum()), "cellules ->", BD.EMPRISES)


def arbre(noms, filtre=None):
    V, T, qui, n0 = [], [], [], 0
    for n in noms:
        v, t, mat = maillage(n)
        if filtre:
            t = t[np.array([filtre(m) for m in mat])]
        V.append(v)
        T.append(t + n0)
        n0 += len(v)
        qui += [n] * len(t)
    V, T = np.concatenate(V), np.concatenate(T)
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True), qui, V[T]


TC, QC, TRIS = arbre(CONSTRUIT)
if "--emprises" in args:
    emprises(TRIS)
TM, QM, _ = arbre(MEUBLES, lambda m: not any(k in m for k in SANS_COLLISION))
DIRS = [Vector((math.cos(k * math.pi / 8), math.sin(k * math.pi / 8), 0)) for k in range(16)]


def autour(T, Q, x, y, z, r):
    best = None
    for d in DIRS:
        h = T.ray_cast(Vector((x, y, z)), d, r)
        if h[0] is not None and (best is None or h[3] < best[0]):
            best = (h[3], Q[h[2]])
    return best


P = json.loads((D / "plan.json").read_text(encoding="utf-8"))
A = json.loads((D / "ajouts.json").read_text(encoding="utf-8"))
semis = {f.stem: np.fromfile(f, np.float32).reshape(-1, 7) for f in sorted((D / "semis").glob("*.bin"))}
inst = [(n, float(t[0]), float(t[1]), float(t[2]), float(t[4]), True) for n, T in semis.items() for t in T]
inst += [(n, c[0], c[1], c[2], c[4], False) for n, L in A["copies"].items() if not n.startswith(("gd_", "lampe")) for c in L]
C, ex = {}, {}


def note(k, e):
    C[k] = C.get(k, 0) + 1
    ex.setdefault(k, []).append(e)


# ---------------------------------------------------------------- copies (semis et ajouts)
for n, x, y, z, e, du_semis in inst:
    if not (0 <= x <= 1000 and 0 <= y <= 800):
        continue
    h = sol(x, y)
    fam = BD.famille(n)
    if du_semis and not n.startswith(("nenuphar", "jacinthes")) and z - h > .25 and h > -.3 and TC.find_nearest(Vector((x, y, z)), .45)[0] is None:
        note("plante en l'air", (n, round(x, 1), round(y, 1), round(z - h, 2)))
    if n.startswith(("cypres", "chene")) and h - z > 1.0:
        note("arbre enterré", (n, round(x, 1), round(y, 1), round(h - z, 2)))
    if n in BD.TRONCS:
        r, b, q = BD.TRONCS[n] * e, max(h, z), None
        for dz in (.3, 1.0, 1.8, 3.0):
            q = q or autour(TC, QC, x, y, b + dz, r)
        u = TC.ray_cast(Vector((x, y, b + .15)), Vector((0, 0, 1)), 3.8)
        if q or u[0] is not None:
            note("tronc dans une construction", (n, round(x, 2), round(y, 2), q[1] if q else QC[u[2]]))
    elif fam and du_semis:          # (les fougères ajoutées sur les murs en ruine y poussent exprès)
        u = TC.ray_cast(Vector((x, y, max(z, h - .1) + .02)), Vector((0, 0, 1)), BD.PLANTES[fam] * e)
        if u[0] is not None:
            note("plante à travers un plancher ou un mur", (n, round(x, 2), round(y, 2), QC[u[2]]))

# ---------------------------------------------------------------- bêtes
troncs = [(float(t[0]), float(t[1]), BD.TRONCS[n] * float(t[4]), n) for n, T in semis.items() if n in BD.TRONCS for t in T]
TR = np.array([t[:3] for t in troncs])
for b in P["betes"]:
    x, y, z = b["p"]
    if b["c"] in ("vol", "plane"):
        continue
    h, e = sol(x, y), b["e"]
    if b["c"] == "guet" and z - max(h, -.3) > .1:
        note("bête en l'air", (e, x, y, round(z - h, 2)))
    if b["c"] in ("broute", "saute", "repos") and (z - max(h, 0) > .15 or h - z > .15):
        note("bête en l'air ou enterrée", (e, x, y, round(z - h, 2)))
    if b["c"] in ("nage", "flotte") and h > -.05:
        note("nageur sur la terre", (e, x, y, round(h, 2)))
    u = TC.ray_cast(Vector((x, y, max(z, h) + .05)), Vector((0, 0, 1)), .55)
    q = autour(TC, QC, x, y, max(z, h) + .2, .25 * b["t"])
    if q or u[0] is not None:
        note("bête dans une construction", (e, x, y, q[1] if q else QC[u[2]]))
    d = np.hypot(TR[:, 0] - x, TR[:, 1] - y) - TR[:, 2]
    if d.min() < .1 * b["t"]:
        note("bête dans un tronc", (e, x, y, b["c"], troncs[int(d.argmin())][3]))
for l in A["lampes"]:
    x, y, z = l["p"]
    if x <= 1000 and not l["n"].startswith("piece_") and TC.find_nearest(Vector((x, y, z)), .5)[0] is None and TM.find_nearest(Vector((x, y, z)), .7)[0] is None:
        note("lampe sans support", (l["n"], round(x, 1), round(y, 1), round(z, 1)))

# ---------------------------------------------------------------- à pied (capsule de 34 cm, marche de 45 cm)
M = .3
grands = {}
for t in troncs:
    grands.setdefault((int(t[0] // 4), int(t[1] // 4)), []).append(t)


def libre(c, zv, arbres):
    x, y = c[0] * M, c[1] * M
    h = sol(x, y)
    tops = []
    for dx in (-.2, 0, .2):
        for dy in (-.2, -.07, .07, .2):
            for T in arbres:
                q = T[0].ray_cast(Vector((x + dx, y + dy, zv + .46)), Vector((0, 0, -1)), 3.)
                if q[0] is not None:
                    tops.append(q[0].z)
    z = max([h] + tops)
    if z - zv > .45 or z < -.86:
        return None
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for t in grands.get((int(x // 4) + i, int(y // 4) + j), ()):
                if math.hypot(x - t[0], y - t[1]) - t[2] < .30:
                    return None
    for dz in (.6, 1.1, 1.6):
        for T in arbres:
            if autour(T[0], T[1], x, y, z + dz, .30):
                return None
    return z


def parcours(departs, permis, arbres):
    vu, f = {}, deque()
    for x, y in departs:
        c = (round(x / M), round(y / M))
        z = sol(x, y)
        vu[c] = [z]
        f.append((c, z))
    while f:
        c, z0 = f.popleft()
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            v = (c[0] + d[0], c[1] + d[1])
            if not permis(v) or any(abs(q - z0) < .45 for q in vu.get(v, ())):
                continue
            z = libre(v, z0, arbres)
            if z is not None and not any(abs(q - z) < .25 for q in vu.get(v, ())):
                vu.setdefault(v, []).append(z)
                f.append((v, z))
    return vu


couloir = set()
trajets = [("sentier%d" % i, s) for i, s in enumerate(P["sentiers"])] + [("pont%d" % i, [a, b]) for i, (a, b, _) in enumerate(P["ponts"])] + [("passerelle", P["passerelle"])]
for _n, L in trajets:
    for a, b in zip(L, L[1:]):
        k = max(1, int(math.dist(a[:2], b[:2]) / .3))
        for t in range(k + 1):
            i, j = round((a[0] + (b[0] - a[0]) * t / k) / M), round((a[1] + (b[1] - a[1]) * t / k) / M)
            couloir.update((i + p, j + q) for p in range(-14, 15) for q in range(-14, 15) if p * p + q * q <= 200)
vu = parcours([(440, 139)], couloir.__contains__, [(TC, QC)])


def pres(x, y, k):
    return any((round(x / M) + a, round(y / M) + b) in vu for a in range(-k, k + 1) for b in range(-k, k + 1))


for n, L in trajets:
    for bout in (L[0], L[-1]):
        if not pres(bout[0], bout[1], 7):
            note("bout de trajet inaccessible à pied", (n, bout[0], bout[1]))
for l in P["lieux"]:
    if l["acces"] == "pied" and not pres(l["x"], l["y"], 30):
        note("lieu inaccessible à pied", (l["nom"], l["x"], l["y"]))

# maisons : planchers atteints avec la construction seule (meubles traversés, comme avant) puis meubles solides
village = lambda v: 426 / M <= v[0] <= 535 / M and 118 / M <= v[1] <= 158 / M
planchers = []
for arbres in ([(TC, QC)], [(TC, QC), (TM, QM)]):
    V = parcours([(440, 139), (480, 139)], village, arbres)
    planchers.append({c for c, zs in V.items() if max(zs) > 1.6})
traverses = 0
for c in planchers[0]:
    x, y = c[0] * M, c[1] * M
    u = TC.ray_cast(Vector((x, y, 4.2)), Vector((0, 0, -1)), 3.)
    if u[0] is not None and (autour(TM, QM, x, y, u[0].z + .5, .12) or autour(TM, QM, x, y, u[0].z + .9, .12)):
        traverses += 1
print(f"maisons : {len(planchers[0])} cellules de plancher atteintes sans meubles solides, {len(planchers[1])} avec ; {traverses} cellules où la capsule peut entrer dans un meuble sans collision")
(CACHE / "cas.json").write_text(json.dumps(ex, ensure_ascii=False), encoding="utf-8")
for k, v in sorted(C.items()):
    print(f"CAS {k} : {v}", ex[k][:4])
print("TOTAL", sum(C.values()), "(copies", len(inst), ", bêtes", len(P["betes"]), ")")
sys.exit(1 if C else 0)
