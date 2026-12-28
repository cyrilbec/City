"""Contrôle des placements et des collisions du Garden District (M38) sur la géométrie réellement posée.

    blender -b --factory-startup --python-exit-code 1 -P tools/gd_controle.py -- [--corrige]

Charge les FBX de out/bayou/ue/fbx aux places de out/secteurs/garden/plat.json (noms de maillage et rangs que les corrections désignent),
puis vérifie : appui des personnages debout et assis, corps à travers un mur ou un
meuble, doublons, trajets (tous les 20 cm), meubles flottants ou dans les murs, géométrie à hauteur de hanche sans boîte de collision. Avec --corrige, écrit
out/bayou/ue/gd_corrections.json, que unreal/scripts/garden.py applique ; relancer garden.py puis ce contrôle donne les nombres « après »."""
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

RACINE = Path(__file__).resolve().parent.parent
UE = RACINE / "out" / "bayou" / "ue"
Q = json.load(open(RACINE / "out" / "secteurs" / "garden" / "plat.json", encoding="utf-8"))
CORRIGE = "--corrige" in sys.argv
SUIT_LE_SOL = CORRIGE or "--apres" in sys.argv      # sans option : comme avant, les promeneurs à la hauteur du trottoir

# ------------------------------------------------------------------ géométrie
MAILLES = {}


def charge(nom):
    """(sommets, triangles) des faces pleines d'un FBX (sans feuillage), repère du maillage ; None s'il n'est pas dans out/bayou/ue/fbx."""
    if nom in MAILLES:
        return MAILLES[nom]
    f = UE / "fbx" / f"{nom}.fbx"
    MAILLES[nom] = None
    if f.exists():
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(f))
        V, T, n = [], [], 0
        for o in set(bpy.data.objects) - avant:
            if o.type == "MESH":
                me = o.data
                me.calc_loop_triangles()
                v = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", v)
                M = np.array(o.matrix_world)
                v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
                t = np.empty(len(me.loop_triangles) * 3, np.int32)
                me.loop_triangles.foreach_get("vertices", t)
                mi = np.empty(len(me.loop_triangles), np.int32)
                me.loop_triangles.foreach_get("material_index", mi)
                feuille = np.array([m.name.startswith("UE_f_") or "vegetation" in nom for m in me.materials] or [False])
                t = t.reshape(-1, 3)[~feuille[np.minimum(mi, len(feuille) - 1)]]
                if "chene" in nom:                                    # seuls les troncs et les racines gênent
                    t = t[v[t][:, :, 2].mean(1) < 2.6]
                V.append(v), T.append(t + n)
                n += len(v)
        for o in set(bpy.data.objects) - avant:
            bpy.data.objects.remove(o)
        if V:
            MAILLES[nom] = allege(np.concatenate(V), np.concatenate(T), .10 if "chene" in nom else .03 if not nom.startswith("gd_m_") else .025)
    return MAILLES[nom]


def allege(v, t, pas):
    """Fusion des sommets sur une grille : sans elle, les troncs de chênes et les meubles sculptés demandent plus de 20 Go pour le quartier agrandi."""
    u, t = np.unique(t, return_inverse=True)                # les sommets du feuillage écarté ne servent plus : ils pesaient à chaque copie
    v, t = v[u], t.reshape(-1, 3).astype(np.int32)
    if len(t) < 6000:
        return v, t
    cle, inv = np.unique(np.round(v / pas).astype(np.int32), axis=0, return_inverse=True)
    t = inv.ravel()[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    _, premier = np.unique(np.sort(t, 1), axis=0, return_index=True)
    t = t[premier]
    u, t = np.unique(t, return_inverse=True)
    print(f"[controle] allégé : {len(t) // 3} triangles", flush=True)
    return (cle[u] * pas).astype(np.float32), t.reshape(-1, 3).astype(np.int32)


def place(v, c):
    x, y, z, a = c[:4]
    e = c[4] if len(c) > 4 else 1.
    R = np.array(((math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))))
    w = v * e
    w = np.concatenate([w[:, :2] @ R.T, w[:, 2:]], 1)
    return w + (x, y, z)


DECOR_V, DECOR_T, DECOR_N, noms = [], [], [], []
FIXE_N = []
FIXE_V, FIXE_T, base, nf = [], [], 0, 0
for nom, C in Q["copies"].items():
    if nom.startswith(("cypres", "chene", "gazon")) or "__verre" in nom:                 # les touffes d'herbe ne gênent personne (27 millions de triangles)
        continue
    g = charge(nom)
    if g is None:
        continue
    for c in C:
        w = place(g[0], c)
        DECOR_V.append(w), DECOR_T.append(g[1] + base), DECOR_N.append(np.full(len(g[1]), len(noms), np.int32))
        base += len(w)
        if not nom.startswith("gd_m_"):
            FIXE_V.append(w), FIXE_T.append(g[1] + nf), FIXE_N.append(np.full(len(g[1]), len(noms), np.int32))
            nf += len(w)
    noms.append(nom)
somme = sum(map(len, DECOR_T))
print(f"[controle] à indexer : {somme} triangles, {sum(map(len, DECOR_V))} sommets", flush=True)
for k in sorted(range(len(noms)), key=lambda k: -len(MAILLES[noms[k]][1]) * len(Q["copies"][noms[k]]))[:8]:
    print(f"[controle]   {noms[k]} : {len(MAILLES[noms[k]][1])} triangles x {len(Q['copies'][noms[k]])}", flush=True)
if somme > 14_000_000:
    raise SystemExit("[controle] trop de triangles")
V = np.concatenate(DECOR_V)
T = np.concatenate(DECOR_T)
NT = np.concatenate(DECOR_N)
FN = np.concatenate(FIXE_N)
FV, FT = np.concatenate(FIXE_V), np.concatenate(FIXE_T)
BVH = BVHTree.FromPolygons(V.tolist(), T.tolist())
MURS = BVHTree.FromPolygons(np.concatenate(FIXE_V).tolist(), np.concatenate(FIXE_T).tolist())
print(f"[controle] {len(T)} triangles pleins, {len(Q['boites'])} boîtes", flush=True)


def sol(x, y, z, haut=.45):
    """Surface la plus haute sous z + haut (cinq rayons sur 16 cm) ; None s'il n'y a rien à moins de 3 m."""
    H = []
    for dx, dy in ((0, 0), (.08, 0), (-.08, 0), (0, .08), (0, -.08)):
        p = BVH.ray_cast(Vector((x + dx, y + dy, z + haut)), Vector((0, 0, -1)), 3.)[0]
        if p:
            H.append(p.z)
    return max(H) if H else None


def touche(x, y, z, hauteurs, rayon):
    """Maillage traversé par l'axe du corps, ou None."""
    for h in hauteurs:
        p = BVH.find_nearest(Vector((x, y, z + h)), rayon)
        if p[0] is not None:
            return noms[NT[p[2]]]
    return None


# ------------------------------------------------------------------ personnages fixes
VIE = Q["vie"]


def retenus():
    """Les personnages que le greffon pose réellement (mêmes règles que VCGarden.cpp) : (liste, rang, genre, x, y, z, cap)."""
    R = []
    for i, g in enumerate(VIE.get("gens", [])):
        R.append(("gens", i, "assis_" if g.get("lieu") == "piano" else "debout", *g["p"]))
    for i, g in enumerate(VIE.get("debout", [])):
        R.append(("debout", i, "debout", *g["p"]))
    rang = {}
    for i, g in enumerate(VIE.get("assis", [])):
        l = g["lieu"]
        k = rang.get(l, 0)
        rang[l] = k + 1
        if (l == "cafe" and k % 5 > 1) or (l == "galerie" and k % 4) or (l == "cimetiere" and k % 3 != 1):
            continue
        R.append(("assis", i, "assis", *g["p"]))
    for i, g in enumerate(VIE.get("transats", [])):
        R.append(("transats", i, "transat", *g["p"]))
    for i, g in enumerate(VIE.get("berceuses", [])):
        R.append(("berceuses", i, "berceuse", *g["p"]))
    return R


def juge(genre, x, y, z):
    """Liste de défauts et hauteur corrigée pour un personnage fixe."""
    D = []
    if genre in ("debout", "berceuse"):
        h = sol(x, y, z)
        if h is None or z - h > .09:
            D.append("flotte")
        elif h - z > .09:
            D.append("enfoncé")
        if genre == "debout" and touche(x, y, h if h is not None else z, (.6, 1.05, 1.5), .17):
            D.append("traverse")
        return D, h
    if genre in ("assis", "assis_"):
        if genre == "assis_":
            return D, z
        h = sol(x, y, z, .16)
        if h is None or abs(z - h) > .1:
            D.append("assis dans le vide" if h is None or z > h else "enfoncé dans le siège")
        if touche(x, y, z, (.42, .68), .09):
            D.append("traverse")
        return D, h
    h = sol(x, y, z, .12)                                  # transat
    if h is None or abs(z - h) > .14:
        D.append("assis dans le vide")
    return D, h


def autour(x, y):
    for r in (.15, .25, .35, .5, .65, .8):
        for k in range(12):
            a = k * math.tau / 12
            yield x + r * math.cos(a), y + r * math.sin(a)


COR = dict(personnes={}, retire=[], trajets={}, meubles={}, boites=[])
N = {}
pris = []
for liste, i, genre, x, y, z in retenus():
    D, h = juge(genre, x, y, z)
    if genre in ("debout",) and any(math.hypot(x - a, y - b) < .42 and abs(z - c) < .6 for a, b, c in pris):
        D.append("imbriqué dans un autre")
    for d in D:
        N[d] = N.get(d, 0) + 1
    cle = f"{liste}:{i}"
    if D:
        print(f"[controle] {cle} {genre} ({x:.2f}, {y:.2f}, {z:.2f}) : {', '.join(D)} (appui {None if h is None else round(h, 2)})")
    if D and CORRIGE:
        neuf = None
        for nx, ny in [(x, y), *autour(x, y)]:
            hh = sol(nx, ny, z, .45 if genre in ("debout", "berceuse") else .16)
            if hh is None or abs(hh - z) > (.45 if genre in ("debout", "berceuse") else .14):
                continue
            if not juge(genre, nx, ny, hh)[0] and not (genre == "debout" and any(math.hypot(nx - a, ny - b) < .42 and abs(hh - c) < .6 for a, b, c in pris)):
                neuf = [round(nx, 3), round(ny, 3), round(hh, 3)]
                break
        if neuf:
            COR["personnes"][cle] = neuf
            x, y, z = neuf
        else:
            COR["retire"].append(cle)
    pris.append((x, y, z))
N["personnages fixes contrôlés"] = len(pris)

# ------------------------------------------------------------------ trajets


def chaussee(x, y):
    return -21.1 < y < -18.6 or -6.1 < y < -3.6 or any(a < x < b for a, b in Q.get("transversales", ((-55.5, -48.5), (48.5, 55.5))))


def gene(x, y, z, cap, chien, rayon, hauteurs):
    if any(math.hypot(x - a, y - b) < rayon + .16 and abs(z - c) < .7 for a, b, c in pris):
        return "quelqu'un"
    q = touche(x, y, z, hauteurs, rayon)
    if q:
        return q
    if chien:                                               # le chien marche à (-70, 35) cm dans le repère du maillage (Unreal, y inversé)
        yaw = -math.degrees(cap) - 90.
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        ux, uy = -.7 * c - .35 * s, -.7 * s + .35 * c
        return touche(x + ux, y - uy, z, (.3, .5), .14)
    return None


def dessus(x, y, z):
    """Comme le greffon : le dessus de boîte le plus haut sous les pieds, à 60 cm près ; None s'il n'y en a pas."""
    mieux = None
    for c, d, l, t in zip(BC, BD, BL, BT):
        dx, dy = x - c[0], y - c[1]
        cl, sl, ct = math.cos(l), math.sin(l), math.cos(t)
        u, v = dx * cl + dy * sl, -dx * sl + dy * cl
        if abs(u) <= d[0] * ct and abs(v) <= d[1]:
            h = c[2] + u / ct * math.sin(t) + d[2] / ct
            if abs(h - z) <= .6 and (mieux is None or h > mieux):
                mieux = h
    return mieux


def essaie(a, b, chien, rayon, hauteurs, z0, za=None):
    L = math.dist(a[:2], b[:2])
    cap = math.atan2(b[1] - a[1], b[0] - a[0])
    fautes, n, quoi = 0, max(1, int(L / .2)), {}
    for k in range(n + 1):
        x, y = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
        z = z0 if z0 is not None else (-.14 if chaussee(x, y) else .02)
        if z0 is None:
            if SUIT_LE_SOL:
                avant = za if za is not None else z
                ux, uy = (b[0] - a[0]) / max(L, .001), (b[1] - a[1]) / max(L, .001)
                # le plus haut sous les pieds, un pas devant et derrière compris : franchit les petites fentes entre boîtes
                h = max((q for q in (dessus(x + ux * e, y + uy * e, avant) for e in (0., .25, -.25)) if q is not None), default=None)
                za = z = h if h is not None else z
            h = sol(x, y, z, .35)
            if h is None or abs(h - z) > .13:
                quoi["pieds hors sol"] = quoi.get("pieds hors sol", 0) + 1
        q = gene(x, y, z, cap, chien, rayon, hauteurs)
        if q:
            fautes += 1
            quoi[q] = quoi.get(q, 0) + 1
    return fautes, n + 1, quoi, za


trajets = []
for i, m in enumerate(VIE.get("marcheurs", [])):
    trajets.append((f"marcheurs:{i}", m["pts"], not m.get("allee"), bool(m.get("chien")), .2, (.55, 1.05, 1.55), None))
na = 0
for i, m in enumerate(VIE.get("allees", [])):
    if m.get("lieu") == "jardin":
        na += 1
        if (na - 1) % 3:
            continue
    trajets.append((f"allees:{i}", m["pts"], False, False, .2, (.55, 1.05, 1.55), None))
for i, m in enumerate(VIE.get("vehicules", [])):
    r, hh = (.75, (1.0, 1.7)) if m["genre"] == "caleche" else (.32, (.6, 1.2))
    trajets.append((f"vehicules:{i}", m["pts"], True, False, r, hh, m["z"]))
N["positions de trajet contrôlées"] = N["positions de trajet en collision"] = N["positions de trajet pieds hors sol"] = 0
BC, BD = np.array(Q["boites"])[:, :3], np.array(Q["boites"])[:, 3:6]
BL, BT = np.array(Q["boites"])[:, 6], np.array(Q["boites"])[:, 7]
for cle, pts, boucle, chien, rayon, hh, z0 in trajets:
    P = [list(p) for p in pts]
    n = len(P)
    total, quoi = 0, {}
    neufs, change = [], False
    za = None
    if SUIT_LE_SOL and z0 is None:                         # la hauteur se garde d'un tronçon à l'autre, comme dans le greffon
        za = essaie(P[0], P[0], chien, rayon, hh, z0)[3]
    for k in range(n if boucle else n - 1):
        a, b = P[k], P[(k + 1) % n]
        f, m, q, zb = essaie(a, b, chien, rayon, hh, z0, za)
        total += f
        N["positions de trajet contrôlées"] += m
        for c, v in q.items():
            quoi[c] = quoi.get(c, 0) + v
        neufs.append(a)
        if f and CORRIGE:
            L = math.dist(a[:2], b[:2])
            if L < 1e-3:
                continue
            nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
            for dec in (.15, -.15, .3, -.3, .45, -.45, .65, -.65, .9, -.9, 1.2, -1.2, 1.6, -1.6):
                A, B = [a[0] + nx * dec, a[1] + ny * dec], [b[0] + nx * dec, b[1] + ny * dec]
                if essaie(A, B, chien, rayon, hh, z0, za)[0] == 0 and essaie(a, A, chien, rayon, hh, z0, za)[0] == 0 and essaie(B, b, chien, rayon, hh, z0, zb)[0] == 0:
                    neufs += [[round(A[0], 3), round(A[1], 3)] + ([0.] if len(a) > 2 else []), [round(B[0], 3), round(B[1], 3)] + ([0.] if len(b) > 2 else [])]
                    change = True
                    break
        za = zb
    if not boucle:
        neufs.append(P[-1])
    N["positions de trajet en collision"] += total
    N["positions de trajet pieds hors sol"] += quoi.pop("pieds hors sol", 0)
    if total:
        print(f"[controle] {cle} : {total} positions en collision {dict(sorted(quoi.items(), key=lambda e: -e[1])[:3])}")
    if change:
        COR["trajets"][cle] = neufs
N["trajets contrôlés"] = len(trajets)

# ------------------------------------------------------------------ les bêtes
betes = [p["p"] for p in VIE.get("chats", [])] + list(VIE.get("pigeons", [])) + [p for e in VIE.get("ecureuils", []) for p in e["pts"]]
N["places de bêtes contrôlées"], N["bêtes flottantes ou enfoncées"] = len(betes), 0
for x, y, z in betes:
    h = sol(x, y, z, .2)
    if h is None or abs(z - h) > .12:
        N["bêtes flottantes ou enfoncées"] += 1
        print(f"[controle] bête en ({x:.2f}, {y:.2f}, {z:.2f}) : appui {None if h is None else round(h, 2)}")

# ------------------------------------------------------------------ meubles : flottants, dans les murs
SUSPENDUS = ("Chandelier", "chandelier", "ceiling_fan", "mirror", "picture_frame")
for nom, C in Q["copies"].items():
    if not nom.startswith("gd_m_") or any(s in nom for s in SUSPENDUS):
        continue
    g = charge(nom)
    if g is None:
        continue
    for i, c in enumerate(C):
        w = place(g[0], c)
        bas = w[:, 2].min()
        pieds = w[w[:, 2] < bas + .03]
        H = []
        for p in pieds[:: max(1, len(pieds) // 24)]:
            r = MURS.ray_cast(Vector((p[0], p[1], bas + .06)), Vector((0, 0, -1)), 3.)[0]
            if r:
                H.append(r.z)
        h = max(H) if H else None
        pose_sur_meuble = sol(float(w[:, 0].mean()), float(w[:, 1].mean()), bas - .02, .05)
        if pose_sur_meuble is not None and abs(bas - pose_sur_meuble) < .09:
            h = bas
        if h is None or bas - h > .07:
            N["meubles flottants"] = N.get("meubles flottants", 0) + 1
            print(f"[controle] {nom}:{i} flotte : bas {bas:.2f}, appui {h}")
            if CORRIGE and h is not None and bas - h < 1.:
                COR["meubles"][f"{nom}:{i}"] = round(float(c[2] - (bas - h)), 3)
        # boîte du meuble resserrée de 7 cm, contre les murs et cloisons
        lo, hi = g[0].min(0), g[0].max(0)
        m = .07 / (c[4] if len(c) > 4 else 1.)
        lo, hi = lo + m, hi - m
        lo[2] += .05
        if (hi > lo).all():
            coins = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], np.float32)
            faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
            b = BVHTree.FromPolygons(place(coins, c).tolist(), faces)
            touches = b.overlap(MURS)
            if touches:
                N["meubles dans un mur ou un élément bâti"] = N.get("meubles dans un mur ou un élément bâti", 0) + 1
                q = np.array([t for _, t in touches])
                z = FV[FT[q]][:, :, 2]
                print(f"[controle] {nom}:{i} entre dans le bâti en ({c[0]:.2f}, {c[1]:.2f}, {c[2]:.2f}) : {sorted({noms[k] for k in FN[q]})}, triangles de z {z.min():.2f} à {z.max():.2f}")

# ------------------------------------------------------------------ collisions manquantes pour le joueur
B = np.array(Q["boites"], np.float64)
centres, demi = B[:, :3], B[:, 3:6]
lacet, tang = B[:, 6], B[:, 7]


def couvert(p, marge=.22):
    d = p - centres
    c, s = np.cos(lacet), np.sin(lacet)
    x, y, z = d[:, 0] * c + d[:, 1] * s, -d[:, 0] * s + d[:, 1] * c, d[:, 2]
    ct, st = np.cos(tang), np.sin(tang)
    x, z = x * ct + z * st, -x * st + z * ct
    return bool(((np.abs(x) < demi[:, 0] + marge) & (np.abs(y) < demi[:, 1] + marge) & (np.abs(z) < demi[:, 2] + marge)).any())


def points_hanche():
    """Points des parois (normale presque horizontale) situés de 45 cm à 1,3 m au-dessus du sol qui les borde."""
    A, Bb, Cc = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    n = np.cross(Bb - A, Cc - A)
    aire = np.linalg.norm(n, axis=1) / 2
    ok = (aire > 2e-3) & (np.abs(n[:, 2]) < .35 * 2 * aire) & (np.maximum(np.maximum(A[:, 2], Bb[:, 2]), Cc[:, 2]) - np.minimum(np.minimum(A[:, 2], Bb[:, 2]), Cc[:, 2]) > .12)
    k = np.nonzero(ok)[0]
    g = np.random.default_rng(38)
    k = g.choice(k, 180000, p=aire[k] / aire[k].sum())
    u, v = g.random(len(k)), g.random(len(k))
    r = u + v > 1
    u[r], v[r] = 1 - u[r], 1 - v[r]
    P = A[k] + (Bb[k] - A[k]) * u[:, None] + (Cc[k] - A[k]) * v[:, None]
    nn = n[k] / (2 * aire[k])[:, None]
    return P, nn, NT[k]


P, NN, QUI = points_hanche()
libres, vus = {}, set()
for p, n, qui in zip(P, NN, QUI):
    if abs(p[0]) > 208 or abs(p[1]) > 80:
        continue
    # un côté de la paroi doit être accessible : un sol 45 cm à 1,3 m plus bas, devant elle
    for s in (1, -1):
        e = p + s * .3 * np.array((n[0], n[1], 0.))
        r = BVH.ray_cast(Vector(e), Vector((0, 0, -1)), 1.3)[0]
        if r and .45 < p[2] - r.z and r.z < 5.5:
            if not couvert(p) and BVH.find_nearest(Vector(e), .22)[0] is None:
                cle = (int(math.floor(p[0] / .5)), int(math.floor(p[1] / .5)), int(math.floor(r.z / 1.5)))
                libres.setdefault(cle, []).append((p, r.z, noms[qui]))
            vus.add((int(p[0] / .5), int(p[1] / .5)))
            break
libres = {k: v for k, v in libres.items() if len(v) >= 2}
N["cases de 50 cm à paroi accessible"] = len(vus)
N["cases sans collision"] = len(libres)
par = {}
for v in libres.values():
    par[v[0][2]] = par.get(v[0][2], 0) + 1
print("[controle] sans collision, par maillage :", dict(sorted(par.items(), key=lambda e: -e[1])[:14]))
if CORRIGE:
    for v in libres.values():
        p = np.array([q[0] for q in v])
        lo, hi = p.min(0), p.max(0)
        lo[2], hi[2] = v[0][1], max(hi[2], v[0][1] + 1.0)
        c, d = (lo + hi) / 2, np.maximum((hi - lo) / 2, .04)
        COR["boites"].append([round(float(q), 3) for q in (*c, *d, 0., 0.)])
    json.dump(COR, open(UE / "gd_corrections.json", "w", encoding="utf-8"))
    print("[controle] corrections :", {k: len(v) for k, v in COR.items()})
print("[controle] BILAN", json.dumps(N, ensure_ascii=False))
