"""Zone montagneuse : maillages (terrain, eaux, végétation, rochers, bâtiments) et matières, pour unreal/scripts/montagne.py. Voir docs/MONTAGNE.md.

    blender -b --factory-startup --python-exit-code 1 -P tools/montagne_export.py -- [--lots sol,eau,arbres,couvert,rochers,batis] [--apercu nom image.png]
    (défaut : tous les lots ; après tools/montagne_plan.py)

Sortie : out/montagne/ue/fbx/*.fbx et matieres.json. Les arbres, fougères et rochers viennent de Poly Haven (assets/, CC0), les feuillus, herbes et
bâtiments sont modelés ici. Graine fixe."""
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
PLAN = RACINE / "out" / "montagne" / "plan"
SORTIE = RACINE / "out" / "montagne" / "ue"
A = RACINE / "assets"
T0 = time.time()
MATIERES = {}
FAITS = {}
FIL_V = {"mt_clin", "mt_bois_gris", "mt_bardeau", "mt_toit_sombre", "mt_planche_grise", "mt_bois_mouille"}          # photos au fil du bois vertical


def log(*a):
    print("[montagne]", *a, f"({time.time() - T0:.0f} s)", flush=True)


# ------------------------------------------------------------------ matières
def tex_photo(nom):
    """Textures d'un dossier Poly Haven (montagne, bayou, ville ou intérieurs)."""
    for d in (A / "montagne" / "textures", A / "bayou" / "textures", A / "textures", A / "interieurs" / "textures"):
        p = d / nom
        if p.exists():
            n = p / "nor_dx.jpg"
            r = p / "arm.jpg"
            return dict(C=str(p / "diff.jpg"), N=str(n if n.exists() else p / "nor.jpg"), R=str(r if r.exists() else p / "rough.jpg"), arm=r.exists())
    raise FileNotFoundError(nom)


def matiere(nom, genre, **kw):
    MATIERES.setdefault(nom, dict(genre=genre, **kw))
    m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    return m


def photo(nom, dossier, teinte=(1, 1, 1), echelle=1.0, mousse=0.0, rug=1.0, **kw):
    """Matière photographiée ; UV en mètres, `echelle` = taille d'une tuile en mètres."""
    t = tex_photo(dossier)
    return matiere(nom, "tex", im=dict(C=t["C"], N=t["N"], R=t["R"]), arm=t["arm"], teinte=list(teinte), zoom=1.0 / echelle, mousse=mousse, rug=rug, **kw)


def uni(nom, c, rug=0.8, metal=0.0, emis=0.0):
    return matiere(nom, "uni", c=list(c), rug=rug, metal=metal, emis=emis)


# ------------------------------------------------------------------ maillages en tableaux
class M:
    """Maillage triangulé : V (n, 3), F (m, 3), UV (m, 3, 2), mat (m,) indices dans mats, col (m, 3, 3)."""

    def __init__(s):
        s.V, s.F, s.UV, s.mat, s.col = [], [], [], [], []
        s.mats = []
        s.n = 0

    def m_id(s, mat):
        if mat not in s.mats:
            s.mats.append(mat)
        return s.mats.index(mat)

    def ajoute(s, V, F, UV, mat, col=None):
        V = np.asarray(V, np.float32)
        F = np.asarray(F, np.int32).reshape(-1, 3)
        k = len(F)
        if not k:
            return
        s.V.append(V)
        s.F.append(F + s.n)
        s.UV.append(np.zeros((k, 3, 2), np.float32) if UV is None else np.asarray(UV, np.float32).reshape(k, 3, 2))
        s.mat.append(np.full(k, s.m_id(mat), np.int32) if isinstance(mat, bpy.types.Material) else np.asarray([s.m_id(q) for q in mat[1]], np.int32)[mat[0]])
        c = np.ones((k, 3, 3), np.float32) if col is None else np.broadcast_to(np.asarray(col, np.float32), (k, 3, 3)).copy()
        s.col.append(c)
        s.n += len(V)

    def fusion(s):
        return [np.concatenate(x) if x else np.zeros((0, 3)) for x in (s.V, s.F, s.UV, s.mat, s.col)]

    def boite(s, a, b, mat, rot=None, centre=None, col=None):
        """Boîte de a à b, UV en mètres ; rot : matrice 3x3 autour de centre."""
        x0, y0, z0 = a
        x1, y1, z1 = b
        faces = (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0, 2), ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], 0, 2),
                 ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], 1, 2), ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 1, 2),
                 ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0, 1), ([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], 0, 1))
        V, F, UV = [], [], []
        # chaque pièce prend un autre morceau de la photo ; le fil du bois suit le plus grand côté
        du, dv = (x0 * 7.31 + y0 * 3.77 + z0 * 5.13) % 4.0, (x0 * 2.91 + y1 * 1.73 + z0 * 8.3) % 4.0
        fil_v = getattr(mat, "name", "") in FIL_V
        dims = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
        long_ = int(np.argmax(dims))
        for q, (pts, i, j) in enumerate(faces):
            if (j == long_) != fil_v and long_ in (i, j):
                i, j = j, i
            k = len(V)
            V += pts
            F += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
            uv = [(p[i] + du, p[j] + dv) for p in pts]
            UV += [(uv[0], uv[1], uv[2]), (uv[0], uv[2], uv[3])]
        V = np.array(V, np.float32)
        if rot is not None:
            c = np.array(centre if centre is not None else [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2], np.float32)
            V = (V - c) @ np.array(rot, np.float32).T + c
        s.ajoute(V, F, UV, mat, col)

    def tube(s, pts, rayons, mat, cotes=8, uvr=1.0, col=None, bout=True, bruit=0.0, rng=None):
        """Tube le long d'une ligne brisée ; rayons par point ; UV : tour (m) et longueur (m)."""
        P = np.array(pts, np.float32)
        R = np.broadcast_to(np.asarray(rayons, np.float32), (len(P),))
        V, F, UV = [], [], []
        d = np.zeros(len(P))
        d[1:] = np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))
        ref = np.array((0.0, 0.0, 1.0))
        a = np.arange(cotes + 1) / cotes * 2 * np.pi
        cote_prec = None
        for i in range(len(P)):
            t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            t = t / (np.linalg.norm(t) + 1e-9)
            u = np.cross(t, ref if abs(t[2]) < 0.95 else (1.0, 0, 0)) if cote_prec is None else cote_prec - t * np.dot(cote_prec, t)
            u /= np.linalg.norm(u) + 1e-9
            cote_prec = u
            v = np.cross(t, u)
            r = R[i] * (1 + (bruit * (rng.random(cotes + 1) - 0.5) if bruit else 0))
            r = np.broadcast_to(r, (cotes + 1,)).copy()
            r[-1] = r[0]
            V += list(P[i] + (np.cos(a)[:, None] * u + np.sin(a)[:, None] * v) * r[:, None])
        n = cotes + 1
        tour = 2 * np.pi * float(R[0])
        for i in range(len(P) - 1):
            for k in range(cotes):
                q = (i * n + k, i * n + k + 1, (i + 1) * n + k + 1, (i + 1) * n + k)
                uv = [(k / cotes * tour / uvr, d[i] / uvr), ((k + 1) / cotes * tour / uvr, d[i] / uvr), ((k + 1) / cotes * tour / uvr, d[i + 1] / uvr), (k / cotes * tour / uvr, d[i + 1] / uvr)]
                F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
                UV += [(uv[0], uv[1], uv[2]), (uv[0], uv[2], uv[3])]
        if bout:
            for i, sens in ((0, -1), (len(P) - 1, 1)):
                c = len(V)
                V.append(P[i])
                for k in range(cotes):
                    q = (c, i * n + k + (0 if sens > 0 else 1), i * n + k + (1 if sens > 0 else 0))
                    F.append(q)
                    UV.append(tuple((V[j][0] - P[i][0] + V[j][2], V[j][1] - P[i][1]) for j in q))
        s.ajoute(V, F, UV, mat, col)

    def objet(s, nom, lisse=True, normales=None):
        V, F, UV, mat, col = s.fusion()
        me = bpy.data.meshes.new(nom)
        nf = len(F)
        me.vertices.add(len(V))
        me.vertices.foreach_set("co", np.asarray(V, np.float32).ravel())
        me.loops.add(nf * 3)
        me.loops.foreach_set("vertex_index", np.asarray(F, np.int32).ravel())
        me.polygons.add(nf)
        me.polygons.foreach_set("loop_start", np.arange(nf, dtype=np.int32) * 3)
        for q in s.mats:
            me.materials.append(q)
        me.polygons.foreach_set("material_index", np.asarray(mat, np.int32))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(UV, np.float32).ravel())
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        c4 = np.ones((nf * 3, 4), np.float32)
        c4[:, :3] = np.asarray(col, np.float32).reshape(-1, 3)
        ca.data.foreach_set("color", c4.ravel())
        me.polygons.foreach_set("use_smooth", np.full(nf, lisse))
        me.update()
        me.validate(clean_customdata=False)
        if normales is not None:
            me.normals_split_custom_set_from_vertices(normales)
        ob = bpy.data.objects.new(nom, me)
        bpy.context.collection.objects.link(ob)
        return ob


def empreinte(ob):
    """Résumé de la géométrie : un maillage inchangé n'est pas réécrit (Unreal ne réimporte que les fichiers modifiés)."""
    me = ob.data
    h = hashlib.md5()
    for q, n, k, dt in ((me.vertices, "co", 3, np.float32), (me.loops, "vertex_index", 1, np.int32), (me.polygons, "material_index", 1, np.int32)):
        a = np.empty(len(q) * k, dt)
        q.foreach_get(n, a)
        h.update(a.tobytes())
    for c in me.color_attributes:
        a = np.empty(len(c.data) * 4, np.float32)
        c.data.foreach_get("color", a)
        h.update(np.round(a, 3).tobytes())
    for u in me.uv_layers:
        a = np.empty(len(u.uv) * 2, np.float32)
        u.uv.foreach_get("vector", a)
        h.update(np.round(a, 3).tobytes())
    if ob.name.startswith("mt_sol"):          # le sol porte ses propres normales
        a = np.empty(len(me.loops) * 3, np.float32)
        me.corner_normals.foreach_get("vector", a)
        h.update(np.round(a, 3).tobytes())
    h.update("|".join(m.name for m in me.materials if m).encode())
    return h.hexdigest()


def exporte(ob, nom=None):
    nom = nom or ob.name
    (SORTIE / "fbx").mkdir(parents=True, exist_ok=True)
    marque = SORTIE / "empreintes.json"
    vus = json.loads(marque.read_text()) if marque.exists() else {}
    sig = empreinte(ob)
    if vus.get(nom) == sig and (SORTIE / "fbx" / f"{nom}.fbx").exists() and not APERCU:
        FAITS[nom] = len(ob.data.polygons)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        return
    vus[nom] = sig
    marque.write_text(json.dumps(vus))
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False,
                             colors_type="LINEAR", axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False,
                             add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    FAITS[nom] = len(ob.data.polygons)
    if not APERCU:
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
    log(nom, FAITS[nom], "faces")


APERCU = None


def fait(m, nom, decime=0, **kw):
    ob = m.objet(nom, **kw)
    if decime and len(ob.data.polygons) > decime:
        md = ob.modifiers.new("d", "DECIMATE")
        md.ratio = decime / len(ob.data.polygons)
    exporte(ob, nom)


# ------------------------------------------------------------------ terrain
def bruit2(x, y, ech, graine):
    from montagne_plan import fbm
    return fbm(x, y, ech, 3, graine)


def zones_fines(d):
    """Cases de la grille de près à redécouper : {nom : (masque des cases, finesse)}. Zones disjointes."""
    from montagne_plan import BELVEDERE, CHUTE, distance_ligne, Grille
    x0, y0, pas = d["pres_g"]
    H = d["pres"].astype(np.float64)
    ny, nx = H.shape
    g = Grille(x0, y0, x0 + (nx - 1) * pas, y0 + (ny - 1) * pas, pas)
    cx, cy = np.meshgrid(x0 + pas * (np.arange(nx - 1) + 0.5), y0 + pas * (np.arange(ny - 1) + 0.5))
    haut = np.maximum.reduce([H[:-1, :-1], H[:-1, 1:], H[1:, :-1], H[1:, 1:]])
    bas = np.minimum.reduce([H[:-1, :-1], H[:-1, 1:], H[1:, :-1], H[1:, 1:]])
    raide = (haut - bas) > 1.1
    bx, by = BELVEDERE
    levre = (np.abs(cx - bx) < 56) & (cy > by - 30) & (cy < by - 10)
    lx, ly = CHUTE["levre"]
    chute = (np.abs(cx - lx) < 44) & (cy > ly - 46) & (cy < ly + 12) & raide
    C = d["torrent"]
    D, (W,) = distance_ligne(g, C, 14.0, (C[:, 3],))
    Dc = 0.25 * (D[:-1, :-1] + D[:-1, 1:] + D[1:, :-1] + D[1:, 1:])
    Wc = np.maximum.reduce([W[:-1, :-1], W[:-1, 1:], W[1:, :-1], W[1:, 1:]])
    rives = (Dc < Wc + 2.6) & (cx > -1150) & (cx < 30) & ~levre
    return dict(levre=(levre, 8), chute=(chute, 8), rives=(rives, 4))


def deplace(nom, X, Y, Z, gx, gy, w):
    """Relief rocheux d'une zone fine : renvoie X, Y, Z déplacés ; (gx, gy) pente du terrain, w poids (0 au bord de la zone)."""
    g = np.hypot(gx, gy)
    ux, uy = -gx / np.maximum(g, 1e-6), -gy / np.maximum(g, 1e-6)          # vers l'aval
    if nom == "rives":          # la ligne d'eau : des sommets décalés de côté, un bord qui n'est plus droit
        return (X + w * (0.85 * bruit2(X, Y, 2.3, 3) + 0.3 * bruit2(X, Y, 0.8, 5)),
                Y + w * (0.85 * bruit2(X, Y, 2.3, 8) + 0.3 * bruit2(X, Y, 0.8, 9)),
                Z + w * (0.17 * bruit2(X, Y, 1.4, 7) + 0.07 * bruit2(X, Y, 0.55, 2)))
    raide = np.clip((g - 0.45) / 1.0, 0, 1)
    # parois : des bancs en encorbellement (dents de scie suivant l'altitude) et de gros blocs
    long_ = X * 0.8 + Y * 0.55
    banc = np.mod(Z + 1.6 * bruit2(long_, Z * 0.4, 9.0, 1), 2.4) / 2.4
    sort = w * raide * (1.15 * (banc ** 2 - 0.3) + 1.4 * bruit2(long_, Z, 4.2, 4) + 0.55 * np.abs(bruit2(long_, Z * 1.6, 1.3, 6)) - 0.2)
    plat = w * (1 - raide)
    X2 = X + ux * sort + w * (0.55 * bruit2(X, Y, 3.1, 2) + 0.2 * bruit2(X, Y, 1.0, 5))
    Y2 = Y + uy * sort + w * (0.95 * bruit2(X, Y, 3.6, 6) + 0.3 * bruit2(X, Y, 1.1, 8))
    Z2 = Z + plat * (0.28 * np.abs(bruit2(X, Y, 2.4, 9)) + 0.12 * bruit2(X, Y, 0.8, 11) - 0.08)
    return X2, Y2, Z2


def lot_sol():
    d = np.load(PLAN / "terrain.npz")
    sol = matiere("mt_sol", "sol")

    def cases_fines(zone, H, x0, y0, pas, masque, W, js, is_, n, masques):
        """Les cases (js, is_) redécoupées en n x n. W : poids par sommet de la grille (0 au bord de zone : raccord exact)."""
        t = np.arange(n + 1) / n
        a, b = np.meshgrid(t, t)                                     # a le long de x, b le long de y
        a, b = a[None], b[None]

        def bi(A):
            q = (A[js, is_], A[js, is_ + 1], A[js + 1, is_], A[js + 1, is_ + 1])
            q = [v[:, None, None] for v in q]
            return q[0] * (1 - a) * (1 - b) + q[1] * a * (1 - b) + q[2] * (1 - a) * b + q[3] * a * b
        X = x0 + pas * (is_[:, None, None] + a) * np.ones_like(b)
        Y = y0 + pas * (js[:, None, None] + b) * np.ones_like(a)
        Z = bi(H)
        gy, gx = np.gradient(H, pas)
        w = bi(W)
        X2, Y2, Z2 = deplace(zone, X, Y, Z, bi(gx), bi(gy), w)
        P = np.stack([X2, Y2, Z2], -1)
        # normales d'après les faces fines, réunies par sommet partagé entre les cases
        k = n + 1
        base = np.arange(len(js))[:, None, None] * k * k + np.arange(k * k).reshape(k, k)[None]
        q0, q1, q2, q3 = base[:, :-1, :-1].ravel(), base[:, :-1, 1:].ravel(), base[:, 1:, 1:].ravel(), base[:, 1:, :-1].ravel()
        F = np.concatenate([np.stack([q0, q1, q2], 1), np.stack([q0, q2, q3], 1)])
        P = P.reshape(-1, 3)
        cles = np.round(np.stack([(X - x0).ravel(), (Y - y0).ravel()], 1) * 64).astype(np.int64)
        _, inv = np.unique(cles, axis=0, return_inverse=True)
        inv = inv.ravel()
        fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        som = np.zeros((inv.max() + 1, 3))
        for c_ in range(3):
            np.add.at(som, inv[F[:, c_]], fn)
        N = som[inv]
        N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
        col = np.zeros((len(P), 3), np.float32)
        if masques is not None:
            for c_, cle in enumerate(("sentier", "pre", "humide")):
                col[:, c_] = bi(masques[cle].astype(np.float64)).ravel() / 255.0
        return P.astype(np.float32), F, col, N.astype(np.float32)

    def grille(nom, H, x0, y0, pas, trou, cellules, masques=None, fines=None):
        ny, nx = H.shape
        gy, gx = np.gradient(H, pas)
        # au bord d'un à-pic, la normale suit la face la plus raide : le matériau y met le rocher projeté par les côtés au lieu d'étirer la litière
        for g_, axe in ((gx, 1), (gy, 0)):
            d_ = np.diff(H, axis=axe) / pas
            avant = np.concatenate([d_, d_.take([-1], axe)], axe)
            arriere = np.concatenate([d_.take([0], axe), d_], axe)
            fort = np.where(np.abs(avant) > np.abs(arriere), avant, arriere)
            g_[...] = np.where(np.abs(fort) > 1.1, fort, g_)
        N = np.stack([-gx, -gy, np.ones_like(H)], -1)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        k = 0
        for j0 in range(0, ny - 1, cellules[1]):
            for i0 in range(0, nx - 1, cellules[0]):
                i1, j1 = min(i0 + cellules[0], nx - 1), min(j0 + cellules[1], ny - 1)
                I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1))
                X, Y = x0 + I * pas, y0 + J * pas
                w, h = i1 - i0 + 1, j1 - j0 + 1
                idx = np.arange(w * h).reshape(h, w)
                a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
                cx, cy = X[:-1, :-1].ravel() + pas / 2, Y[:-1, :-1].ravel() + pas / 2
                garde = np.ones(len(a), bool) if trou is None else ~((cx > trou[0]) & (cx < trou[2]) & (cy > trou[1]) & (cy < trou[3]))
                if fines:          # ces cases sont refaites plus finement ci-dessous
                    for masque, _ in fines.values():
                        garde &= ~masque[j0:j1, i0:i1].ravel()
                if not garde.any() and not fines:
                    continue
                F = np.concatenate([np.stack([a, b, c], 1)[garde], np.stack([a, c, e], 1)[garde]])
                V = np.stack([X.ravel(), Y.ravel(), H[J, I].ravel()], 1)
                Nv = N[J, I].reshape(-1, 3)
                col = np.zeros((len(V), 3), np.float32)
                uv1 = np.zeros((len(V), 2), np.float32)
                if masques is not None:
                    col[:, 0] = masques["sentier"][J, I].ravel() / 255.0
                    col[:, 1] = masques["pre"][J, I].ravel() / 255.0
                    col[:, 2] = masques["humide"][J, I].ravel() / 255.0
                # jupe : un rideau sous chaque bord du morceau, pour cacher les raccords entre finesses
                bords = [idx[0, :], idx[:, -1], idx[-1, ::-1], idx[::-1, 0]]
                base = len(V)
                Vj, Fj = [V], [F]
                for bd in bords:
                    n = len(bd)
                    bas = V[bd].copy()
                    bas[:, 2] -= pas * 1.5
                    Vj.append(bas)
                    q = np.arange(n - 1)
                    Fj.append(np.stack([bd[q], base + q, base + q + 1], 1))
                    Fj.append(np.stack([bd[q], base + q + 1, bd[q + 1]], 1))
                    base += n
                Vt = np.concatenate(Vj)
                Ft = np.concatenate(Fj)
                sources = np.concatenate([np.arange(len(V))] + bords)
                Ct, Nt = col[sources], Nv[sources]
                for zone, (masque, n) in (fines or {}).items():
                    js, is_ = np.nonzero(masque[j0:j1, i0:i1])
                    if not len(js):
                        continue
                    P_, F_, C_, N_ = cases_fines(zone, H, x0, y0, pas, masque, poids[zone], js + j0, is_ + i0, n, masques)
                    Ft = np.concatenate([Ft, F_ + len(Vt)])
                    Vt, Ct, Nt = np.concatenate([Vt, P_]), np.concatenate([Ct, C_]), np.concatenate([Nt, N_])
                m = M()
                m.ajoute(Vt, Ft, Vt[Ft][:, :, :2] / 4.0, sol, Ct[Ft])
                fait(m, f"{nom}_{k:02d}", normales=Nt)
                k += 1

    x0, y0, pas = d["pres_g"]
    pres = d["pres"].astype(np.float64)
    ny, nx = pres.shape
    r1 = (x0, y0, x0 + (nx - 1) * pas, y0 + (ny - 1) * pas)
    fines = zones_fines(d)
    poids = {}
    for zone, (masque, _) in fines.items():          # poids 1 seulement là où les quatre cases voisines sont fines
        plein = np.pad(masque, 1, constant_values=False)
        poids[zone] = (plein[:-1, :-1] & plein[:-1, 1:] & plein[1:, :-1] & plein[1:, 1:]).astype(np.float64)
        log("cases fines", zone, int(masque.sum()))
    grille("mt_sol_a", pres, x0, y0, pas, None, (152, 160), masques={k: d[k] for k in ("sentier", "pre", "humide")}, fines=fines)
    x0, y0, pas = d["milieu_g"]
    mil = d["milieu"].astype(np.float64)
    grille("mt_sol_b", mil, x0, y0, pas, r1, (100, 100))
    x0, y0, pas = d["loin_g"]
    loin = d["loin"].astype(np.float64)[::2, ::2]
    grille("mt_sol_c", loin, x0, y0, pas * 2, (-3200, -3200, 3200, 3200), (100, 100))


# ------------------------------------------------------------------ eaux
def ruban(C, ds, pot, nom, mat, large=1.2, origine=None, fond=None):
    """Ruban d'eau le long de C (x, y, z, demi-largeur) ; pot (n, k) : écume attendue (couleur R) ; UV en mètres (en travers, le long)."""
    P = C[:, :2]
    k = pot.shape[1]
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    uu = np.linspace(-1, 1, k)
    w = C[:, 3] * large
    XY = P[:, None, :] + n[:, None, :] * (uu[None, :] * w[:, None])[..., None]
    V = np.concatenate([XY, np.broadcast_to(C[:, 2, None, None], (len(P), k, 1))], 2).reshape(-1, 3)
    if pot.ndim == 2:          # les remous bombent un peu la surface aux ressauts
        from montagne_plan import fbm          # un bruit et non des sinus : ceux-ci rayaient l'eau de bandes blanches régulières
        V[:, 2] += (pot * (0.085 * fbm(XY[..., 0], XY[..., 1], 0.95, 3, 4) + 0.04 * fbm(XY[..., 0], XY[..., 1], 0.4, 2, 7))).ravel()
    col = np.stack([pot, np.broadcast_to(np.abs(uu), pot.shape), np.zeros(pot.shape) if fond is None else np.broadcast_to(fond[:, None], pot.shape)], 2).reshape(-1, 3)
    uv = np.stack([uu[None, :] * w[:, None], np.broadcast_to(ds[:, None], pot.shape)], 2).reshape(-1, 2)
    idx = np.arange(len(P) * k).reshape(len(P), k)
    a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    va, vb, vc = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    dessous = ((vb - va)[:, 0] * (vc - va)[:, 1] - (vb - va)[:, 1] * (vc - va)[:, 0]) < 0
    F[dessous] = F[dessous][:, ::-1]
    m = M()
    m.ajoute(V, F, uv[F], mat, col[F])
    fait(m, nom)


def torrent(d, riv):
    """Le torrent en tronçons de 60 m (élimination hors champ) ; l'écume attendue vient des ressauts et du sillage des blocs qui affleurent."""
    C0 = d["torrent"]
    ds0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C0[:, :2], axis=0), axis=1))])
    proche = (C0[:, 0] > -1200) & (C0[:, 0] < 60)
    s0 = float(ds0[proche][0])
    loin_ = np.arange(0, s0, 2.0)
    ds = np.concatenate([loin_, np.arange(s0, ds0[-1], 0.33)])
    C = np.stack([np.interp(ds, ds0, C0[:, j]) for j in range(4)], 1)
    from montagne_plan import BARRAGE as B
    pres_seuil = np.abs(C[:, 0] - B["x"]) < 5.0
    C[pres_seuil, 2] = np.where(C[pres_seuil, 0] < B["x"], B["amont"], B["aval"])
    seuil = int(np.argmax(pres_seuil & (C[:, 0] >= B["x"])))          # premier point en aval
    k = 21
    uu = np.linspace(-1, 1, k)
    pot = np.zeros((len(ds), k))
    t = np.gradient(C[:, :2], axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nn = np.stack([-t[:, 1], t[:, 0]], 1)
    XY = C[:, None, :2] + nn[:, None, :] * (uu[None, :] * (C[:, 3] * 1.2)[:, None])[..., None]
    for i, h in d["marches"]:
        i = int(i)
        if h <= 0:
            continue
        bas = float(ds0[min(i + 2, len(ds0) - 1)])
        x = ds - bas
        fort = min(1.0, 0.45 + h)
        f = np.where(x < 0, np.clip(1 + (x + 1.8) / 0.8, 0, 1) * (x > -2.6), np.exp(-x / (1.2 + 2.2 * fort))) * fort
        trav = 0.75 + 0.25 * np.sin(uu * 6.3 + i) * np.cos(uu * 11.1 - i * 0.7)
        pot = np.maximum(pot, f[:, None] * trav[None, :])
    for bx_, by_, dia in np.load(PLAN / "blocs_eau.npy"):
        j = int(np.argmin((C[:, 0] - bx_) ** 2 + (C[:, 1] - by_) ** 2))
        a, b = max(0, j - 12), min(len(ds), j + 34)
        rel = XY[a:b] - (bx_, by_)
        lg = rel @ t[j]
        tr = rel @ nn[j]
        r = dia * 0.5
        sillage = (lg > 0) * np.exp(-np.maximum(lg - r, 0) / (0.4 + 1.2 * r)) * np.exp(-(tr / (r * 0.85 + 0.16 * np.maximum(lg, 0))) ** 4)
        coussin = np.exp(-((np.hypot(lg, tr) - r * 1.05) / 0.22) ** 2) * np.where(lg < 0, 1.0, 0.55)
        pot[a:b] = np.maximum(pot[a:b], np.maximum(sillage * 0.62, coussin * 0.7) * min(1.0, 0.45 + dia * 0.45))
    x = ds - ds[seuil]          # le courant sous le seuil, puis au pied de la roue (rive droite) : l'écume file et dit le sens
    f = np.where((x >= 0) & (x < 22), 0.9 * np.exp(-np.maximum(x - 1.5, 0) / 4.5), 0.0)
    pot = np.maximum(pot, f[:, None] * (0.7 + 0.3 * np.sin(uu * 9.0 + x[:, None] * 0.35) * np.cos(uu * 4.3 - x[:, None] * 0.21)))
    from montagne_plan import LIEUX
    lg = C[:, 0] - LIEUX["moulin"][0]
    pot = np.maximum(pot, (np.where((lg > -0.5) & (lg < 14), 0.75 * np.exp(-np.maximum(lg, 0) / 4.0), 0.0))[:, None] * np.exp(-((XY[..., 1] - LIEUX["moulin"][1] - 5.2) / 1.1) ** 2))
    from montagne_plan import lisse          # devant le moulin l'eau est profonde et sombre : une rivière, même en plein soleil
    fond = lisse(-640.0, -590.0, C[:, 0]) * lisse(-470.0, -505.0, C[:, 0])
    pas = int(60 / 0.33)
    n0 = len(loin_)
    bouts = sorted([0, seuil, len(ds) - 1] + [i for i in range(n0, len(ds) - 20, pas) if abs(i - seuil) > 40])
    for q, (i0, i1) in enumerate(zip(bouts, bouts[1:])):
        fin_ = i1 if i1 == seuil else i1 + 1          # pas de raccord par-dessus le seuil
        ruban(C[i0:fin_], ds[i0:fin_], pot[i0:fin_], f"mt_eau_torrent_{q:02d}", riv, fond=fond[i0:fin_])
    f = SORTIE / "fbx" / "mt_eau_torrent.fbx"
    f.exists() and f.unlink()


def barrage_eau(mat):
    """La nappe qui franchit le seuil du moulin : à plat sur la crête, puis en voile et en filets, et son écume au pied. Mêmes UV et couleurs que la cascade."""
    from montagne_plan import BARRAGE as B
    bx, by, am, av = B["x"], B["y"], B["amont"], B["aval"]
    m = M()
    r = np.random.default_rng(37)

    def feuille(Xs, Ys, Zs, U, demi, decal, coeur, ecume, plat):
        nv, nu = Xs.shape
        V = np.stack([Xs.ravel(), Ys.ravel(), Zs.ravel()], 1)
        idx = np.arange(nu * nv).reshape(nv, nu)
        a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
        long_ = np.hypot(Xs - Xs[0], Zs - Zs[0]).ravel()
        uv = np.stack([(U * demi).ravel() + decal, long_], 1)
        col = np.stack([coeur.ravel(), ecume.ravel(), np.full(len(V), plat)], 1)
        m.ajoute(V, F, uv[F], mat, col[F])

    levre = lambda y: 0.09 * np.sin(2.3 * y) + 0.05 * np.sin(5.7 * y + 1.0)          # la lèvre n'est pas un trait
    voiles = [(0.0, 5.4, 0.0)] + [(float(r.uniform(-4.8, 4.8)), float(r.uniform(0.14, 0.55)), float(r.uniform(0.02, 0.16))) for _ in range(9)]
    for f, (v0, demi, av_) in enumerate(voiles):
        nu = max(7, int(demi * 7)) | 1
        u = np.linspace(-1, 1, nu)
        for plat in ((True, False) if f == 0 else (False,)):
            v = np.linspace(0, 1, 5 if plat else 18)
            U, V_ = np.meshgrid(u, v)
            Ys = by + v0 + U * demi * (1 + 0.12 * V_ * np.sin(U * 3 + f))
            if plat:          # sur la crête
                Xs = bx - 0.9 + (1.14 + levre(Ys)) * V_
                Zs = am + 0.012 + 0.02 * np.sin(Ys * 3 + f) * np.sin(V_ * np.pi)
                col_c, ecu = (1 - np.abs(U) ** 4) * V_ ** 3 * 0.3, 0.12 * V_ ** 4
            else:
                Xs = bx + 0.24 + levre(Ys) + (0.75 + av_) * V_ + 0.06 * np.sin(U * 11 + f) * V_
                Zs = am + 0.012 - (am - av + 0.12) * V_ ** 1.8
                col_c = (1 - np.abs(U) ** 2.2) * (0.3 + 0.22 * np.sin(Ys * 1.7 + f) * np.sin(Ys * 4.1) if f == 0 else 0.85)
                ecu = np.maximum(np.clip((V_ - 0.55) / 0.45, 0, 1), np.clip(1 - V_ / 0.1, 0, 1) * 0.55)
            feuille(Xs, Ys, Zs, U, demi, f * 7.3, col_c * np.ones_like(U), ecu * np.ones_like(U), 1.0 if plat else 0.0)
    u, v = np.linspace(-1, 1, 41), np.linspace(0, 1, 14)          # l'écume au pied, qui s'étire vers l'aval
    U, V_ = np.meshgrid(u, v)
    Ys = by + U * 5.3
    Xs = bx + 0.65 + V_ * (2.3 + 0.7 * np.sin(Ys * 1.3) + 0.4 * np.sin(Ys * 3.1 + 2))
    Zs = av + 0.035 + 0.06 * np.clip(1 - V_ / 0.3, 0, 1) - 0.0015 * V_
    feuille(Xs, Ys, Zs, U, 5.3, 2.0, 0.75 * (1 - np.abs(U) ** 4) * (1 - V_) ** 1.3, 0.95 * (1 - V_) ** 0.8, 1.0)
    fait(m, "mt_eau_barrage")


def bouillons(d, graine=29):
    """Le relief de l'eau blanche aux ressauts du torrent : de petites nappes qui passent entre les blocs et des bourrelets d'écume au pied."""
    C = d["torrent"]
    P = C[:, :2]
    t = np.gradient(P, axis=0)
    t /= np.linalg.norm(t, axis=1)[:, None] + 1e-9
    nn = np.stack([-t[:, 1], t[:, 0]], 1)
    mat = matiere("mt_bouillon", "mousse")
    r = np.random.default_rng(graine)
    morceaux = {}
    for i, h in d["marches"]:
        i = int(i)
        if h < 0.13 or not (-1180 < P[i, 0] < 40) or i + 5 >= len(C):
            continue
        W = C[i, 3]
        za = float(C[max(i - 1, 0), 2]) + 0.015
        zb = float(C[min(i + 3, len(C) - 1), 2]) + 0.01
        m = morceaux.setdefault(int((P[i, 0] + 1200) // 200), M())
        for _ in range(int(r.integers(2, 4 + int(min(h, 0.8) * 3)))):
            u = r.uniform(-0.8, 0.8) * W
            larg = r.uniform(0.22, 0.75)
            L = r.uniform(0.55, 1.0) + h * 0.8
            nu, nv = 7, 9
            U, V_ = np.meshgrid(np.linspace(-1, 1, nu), np.linspace(0, 1, nv))
            av = -0.35 + L * V_ + 0.10 * np.sin(U * 5 + i)
            tr = u + U * larg * 0.5 * (0.75 + 0.6 * V_)
            x = P[i, 0] + t[i, 0] * av + nn[i, 0] * tr
            y = P[i, 1] + t[i, 1] * av + nn[i, 1] * tr
            chute_ = np.clip((V_ - 0.22) / 0.55, 0, 1) ** 1.5
            z = za + (zb - za) * chute_ + 0.05 * np.sin(np.pi * V_) * (1 - U * U) + 0.025 * r.random((nv, nu))
            z += -0.05 * (np.abs(U) > 0.9) - 0.04 * (V_ < 0.01) - 0.03 * (V_ > 0.99)          # les bords plongent dans la nappe
            V = np.stack([x.ravel(), y.ravel(), z.ravel()], 1)
            idx = np.arange(nu * nv).reshape(nv, nu)
            a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
            F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
            uv = np.stack([(U * larg).ravel() + r.uniform(0, 9), (V_ * L).ravel()], 1)
            coeur = (1 - np.abs(U) ** 2) * np.minimum(1, 4 * V_) * np.minimum(1, 3 * (1 - V_))
            ecume = np.clip((V_ - 0.45) / 0.35, 0, 1) * 0.75
            col = np.stack([coeur.ravel(), ecume.ravel(), (V_ > 0.8).astype(float).ravel()], 1)
            m.ajoute(V, F, uv[F], mat, col[F])
        for _ in range(int(r.integers(2, 6))):          # bourrelets d'écume au pied du ressaut
            av, tr = r.uniform(0.5, 1.6), r.uniform(-0.75, 0.75) * W
            c0 = P[i] + t[i] * av + nn[i] * tr
            R_ = r.uniform(0.14, 0.42)
            na = 11
            ang = np.arange(na) / na * 2 * np.pi
            anneaux = [(1.0, -0.035), (0.68, 0.02), (0.36, 0.055)]
            V = [(c0[0], c0[1], zb + 0.07)]
            coul = [(1.0, 0.8, 1.0)]
            for k_, (q, hz) in enumerate(anneaux[::-1]):
                for a_ in ang:
                    rr = R_ * q * r.uniform(0.7, 1.3)
                    V.append((c0[0] + rr * math.cos(a_) * 1.3, c0[1] + rr * math.sin(a_), zb + hz * r.uniform(0.5, 1.4)))
                    coul.append((0.15 if q == 1.0 else 0.75, 0.55, 1.0))
            F = [(0, 1 + j, 1 + (j + 1) % na) for j in range(na)]
            for k_ in range(2):
                o, o2 = 1 + k_ * na, 1 + (k_ + 1) * na
                F += [(o + j, o2 + j, o2 + (j + 1) % na) for j in range(na)] + [(o + j, o2 + (j + 1) % na, o + (j + 1) % na) for j in range(na)]
            V, F, coul = np.array(V), np.array(F), np.array(coul)
            uv = (V[:, :2] - c0) * (1.0, 1.0)
            m.ajoute(V, F, uv[F], mat, coul[F])
    f = SORTIE / "fbx"
    for k_, m in sorted(morceaux.items()):
        fait(m, f"mt_eau_bouillons_{k_:02d}")


def lot_eau():
    d = np.load(PLAN / "terrain.npz")
    from montagne_plan import lac_dist, CHUTE
    lac = matiere("mt_lac", "lac")
    riv = matiere("mt_riviere", "riviere")
    chute = matiere("mt_chute", "chute")
    x0, y0, pas = d["pres_g"]
    H = d["pres"][::2, ::2].astype(np.float64)
    pas = pas * 2
    ny, nx = H.shape
    X, Y = np.meshgrid(x0 + pas * np.arange(nx), y0 + pas * np.arange(ny))
    DL = lac_dist(X, Y)
    bas = (H < 0.5) & (DL < 30)
    idx = np.arange(ny * nx).reshape(ny, nx)
    q = bas[:-1, :-1] | bas[:-1, 1:] | bas[1:, :-1] | bas[1:, 1:]
    a, b, c, e = idx[:-1, :-1][q], idx[:-1, 1:][q], idx[1:, 1:][q], idx[1:, :-1][q]
    F = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)])
    V = np.stack([X.ravel(), Y.ravel(), np.zeros(nx * ny)], 1)
    col = np.zeros((nx * ny, 3))
    col[:, 0] = np.clip(-H.ravel() / 8.0, 0, 1)
    col[:, 1] = np.clip(1 - np.abs(DL.ravel()) / 6.0, 0, 1)
    u = np.unique(F)
    inv = np.zeros(nx * ny, np.int64)
    inv[u] = np.arange(len(u))
    m = M()
    m.ajoute(V[u], inv[F], V[F][:, :, :2] / 10.0, lac, col[F])
    fait(m, "mt_eau_lac")

    for nom in ("emissaire", "ruisseau_bas", "ruisseau_haut"):
        C = d[nom]
        ds = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C[:, :2], axis=0), axis=1))])
        pente = np.clip(-np.gradient(C[:, 2]) / np.maximum(np.gradient(ds), 0.1) * 6, 0, 0.68 if nom == "ruisseau_bas" else 1)
        ruban(C, ds, np.repeat(pente[:, None], 9, 1), f"mt_eau_{nom}", riv)

    torrent(d, riv)
    bouillons(d)

    # la vasque : une eau presque calme sur le creux au pied de la chute (le sol qui l'entoure en dessine le bord)
    lx, ly = CHUTE["levre"]
    na, nr = 40, 7
    V, col, uv = [], [], []
    for i in range(nr + 1):
        for j in range(na):
            a_, k_ = j / na * 2 * math.pi, i / nr
            x_, y_ = lx + 15.0 * k_ * math.cos(a_), min(ly - 16 + 19.0 * k_ * math.sin(a_), ly - 0.6)
            V.append((x_, y_, 13.55))
            col.append((0.55 * max(0.0, 1 - math.hypot(x_ - lx, y_ - (ly - 4)) / 9.0), 0.0, 0))          # l'écume au point de chute
            uv.append((x_ - lx, y_ - ly))
    F = []
    for i in range(nr):
        for j in range(na):
            a_, b_ = i * na + j, i * na + (j + 1) % na
            F += [(a_, a_ + na, b_ + na), (a_, b_ + na, b_)]
    mm = M()
    mm.ajoute(np.array(V), np.array(F), np.array(uv)[np.array(F)], riv, np.array(col)[np.array(F)])
    fait(mm, "mt_eau_vasque")

    chute_eau(d, chute)
    barrage_eau(matiere("mt_seuil", "chute", opacite=0.8, lueur=0.04, trous=0.6))


def chute_eau(d, mat):
    """La cascade suit le profil des trois ressauts : voiles en chute, coulées sur les bancs, filets de côté.
    UV en mètres (en travers, le long depuis le haut du voile) ; couleur R : cœur du filet (0 au bord), V : écume, B : coulée sur un banc."""
    from montagne_plan import CHUTE
    lx, ly = CHUTE["levre"]
    haut = float(d["ruisseau_haut"][-1, 2]) + 0.05
    prof = [(dy, haut if z is None else (haut + z if z < 0 else z)) for dy, z in CHUTE["profil"]]
    m = M()
    r = np.random.default_rng(3)
    #        décalage en x (haut, bas), demi-largeur (haut, bas), avancée, tronçons suivis
    filets = ((0.0, 0.2, 1.7, 2.6, 0.0, range(6)), (-0.5, -1.3, 1.1, 2.0, 0.28, range(6)), (0.9, 1.7, 0.9, 1.7, 0.16, range(6)),
              (-2.3, -4.2, 0.35, 0.9, -0.1, range(2, 6)), (2.6, 4.4, 0.45, 1.0, -0.15, range(1, 4)), (3.4, 5.3, 0.3, 0.8, 0.0, range(4, 6)), (0.2, -0.3, 2.4, 3.8, -0.3, range(4, 6)))
    for f, (x0, x1, w0, w1, av, qui) in enumerate(filets):
        for q in qui:
            (ya, za), (yb, zb) = prof[q], prof[q + 1]
            plat = za - zb < 1.5
            h = za - zb
            nv = max(8, int(max(h, abs(yb - ya)) / 0.3))
            nu = max(7, int((w0 + w1) / 0.28)) | 1
            u = np.linspace(-1, 1, nu)
            v = np.linspace(0, 1, nv)
            U, V_ = np.meshgrid(u, v)
            av_g = (q + V_) / 6.0          # avancement d'ensemble, pour l'élargissement
            demi = w0 + (w1 - w0) * av_g
            xc = x0 + (x1 - x0) * av_g + 0.22 * np.sin(V_ * 5 + f * 2.1 + q)
            Xs = lx + xc + U * demi * (1 + 0.14 * np.sin(V_ * 11 + U * 3 + f))
            if plat:
                Ys = ly + ya + (yb - ya) * V_ + 0.22 * np.sin(U * 7 + f) * np.sin(V_ * np.pi)
                Zs = za + (zb - za) * V_ + 0.10 * np.sin(U * 9 + V_ * 13 + f) * np.sin(V_ * np.pi) + 0.04
            else:          # la nappe quitte le bord et se redresse : y vite, z de plus en plus vite
                Ys = ly + ya + (yb - ya) * np.sin(np.minimum(V_ * 1.6, 1) * np.pi / 2) - av * np.sin(V_ * np.pi / 2) + 0.18 * np.sin(U * 13 + f * 2) * V_
                Zs = za - h * V_ ** 1.55
            # les lèvres n'étaient que des traits droits : elles avancent, reculent et s'échancrent (même courbe pour les deux nappes qui s'y joignent)
            poids = V_ ** 2 if q % 2 == 0 else (1 - V_) ** 2
            Ys = Ys + poids * (0.45 * np.sin(1.9 * Xs) + 0.24 * np.sin(4.3 * Xs + 1.3))
            Zs = Zs + poids * (0.24 * np.sin(2.7 * Xs + 0.7) + 0.11 * np.sin(6.1 * Xs))
            V = np.stack([Xs.ravel(), Ys.ravel(), Zs.ravel()], 1)
            idx = np.arange(nu * nv).reshape(nv, nu)
            a, b, c, e = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
            F = np.concatenate([np.stack([a, e, c], 1), np.stack([a, c, b], 1)])
            long_ = (np.hypot(Ys - Ys[0], Zs - Zs[0])).ravel()
            uv = np.stack([(U * demi).ravel() + f * 7.3 + q * 3.1, long_], 1)
            coeur = 1 - np.abs(U) ** 2.2
            ecume = np.full_like(V_, 0.8) if plat else np.maximum(np.clip((V_ - 0.62) / 0.38, 0, 1), np.clip(1 - V_ / 0.07, 0, 1) * 0.6)
            col = np.stack([coeur.ravel(), ecume.ravel(), np.full(len(V), 1.0 if plat else 0.0)], 1)
            m.ajoute(V, F, uv[F], mat, col[F])
    fait(m, "mt_eau_chute")


# ------------------------------------------------------------------ Poly Haven
def importe_gltf(f):
    """{nom d'objet : (V, F, UV, mat, [matériaux glTF])} en repère monde, posé à l'origine (centre du pied)."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(f))
    R = {}
    for o in set(bpy.data.objects) - avant:
        if o.type != "MESH":
            continue
        me = o.data
        me.calc_loop_triangles()
        nt = len(me.loop_triangles)
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        V = V.reshape(-1, 3)
        mw = np.array(o.matrix_world, np.float32)
        V = V @ mw[:3, :3].T + mw[:3, 3]
        F = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", F)
        lo = np.empty(nt * 3, np.int32)
        me.loop_triangles.foreach_get("loops", lo)
        mi = np.empty(nt, np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", uv)
        R[o.name] = (V, F.reshape(-1, 3), uv.reshape(-1, 2)[lo].reshape(-1, 3, 2), mi, list(me.materials))
    for o in set(bpy.data.objects) - avant:
        bpy.data.objects.remove(o)
    return R


def au_pied(V):
    """Centre le maillage sur son pied (les jeux de Poly Haven rangent les variantes côte à côte)."""
    zmin = V[:, 2].min()
    h = V[:, 2].max() - zmin
    pied = V[V[:, 2] < zmin + max(0.04 * h, 0.02)]
    V = V.copy()
    V[:, 0] -= float(np.median(pied[:, 0]))
    V[:, 1] -= float(np.median(pied[:, 1]))
    return V


def mat_gltf(mg, prefixe, genre, **kw):
    """Matière d'après un matériau glTF : ses images deviennent celles de la nôtre."""
    nom = f"{prefixe}_{mg.name}".replace(".", "_")
    im = {}
    for n in mg.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            f = Path(bpy.path.abspath(n.image.filepath))
            s = f.stem
            im["C" if "_diff" in s else "N" if "_nor" in s else "R"] = str(f)
    return matiere(nom, genre, im=im, arm=True, **kw)


def composantes(F, nv):
    """Étiquette de morceau connexe par triangle."""
    L = np.arange(nv)
    while True:
        m = np.minimum(np.minimum(L[F[:, 0]], L[F[:, 1]]), L[F[:, 2]])
        avant = L.copy()
        for k in range(3):
            np.minimum.at(L, F[:, k], m)
        L = L[L]
        L = L[L]
        if np.array_equal(avant, L):
            break
    return L[F[:, 0]]


def amincis(V, F, UV, garde, gonfle, rng):
    """Ne garde qu'une fraction des rameaux (morceaux connexes) et grossit ceux-là autour de leur centre : même masse, bien moins de triangles."""
    if garde >= 0.999:
        return V, F, UV
    lab = composantes(F, len(V))
    u, inv = np.unique(lab, return_inverse=True)
    choisi = rng.random(len(u)) < garde
    k = choisi[inv]
    F2, UV2 = F[k], UV[k]
    used, F3 = np.unique(F2, return_inverse=True)
    V2 = V[used].astype(np.float64)
    F3 = F3.reshape(-1, 3)
    lv = np.zeros(len(used), np.int64)
    for q in range(3):
        lv[F3[:, q]] = inv[k]
    cnt = np.bincount(lv, minlength=len(u))[:, None]
    cen = np.stack([np.bincount(lv, V2[:, q], len(u)) for q in range(3)], 1) / np.maximum(cnt, 1)
    V2 = cen[lv] + (V2 - cen[lv]) * gonfle
    return V2.astype(np.float32), F3, UV2


def arbre_gltf(obj, mats_fin, prefixe, nom, budget, rng, col=(1, 1, 1), echelle=1.0, aiguilles=("twig", "leaves"), gonfle=None, **kw):
    """Un arbre Poly Haven ramené à un budget de triangles pour les rameaux ; tronc et écorce gardés."""
    V, F, UV, mi, mats = obj
    V = au_pied(V) * echelle
    m = M()
    for k, mg in enumerate(mats):
        sel = mi == k
        if not sel.any():
            continue
        fin = any(a in mg.name for a in aiguilles)
        Fk, UVk = F[sel], UV[sel]
        used, Fr = np.unique(Fk, return_inverse=True)
        Vk, Fr = V[used], Fr.reshape(-1, 3)
        if fin:
            g = min(1.0, budget / len(Fr))
            Vk, Fr, UVk = amincis(Vk, Fr, UVk, g, gonfle or min(2.6, g ** -0.42), rng)
        mat = mat_gltf(mg, prefixe, mats_fin if fin else "ecorce", **kw)
        m.ajoute(Vk, Fr, UVk, mat, col)
    fait(m, nom)


# ------------------------------------------------------------------ feuillus modelés
def feuille_forme(genre):
    """Contour d'une feuille (longueur 1, le long de +y), à plat ; triangles en éventail depuis le milieu."""
    if genre == "erable":
        c = [(0, 0), (.16, .16), (.52, .12), (.34, .40), (.56, .62), (.24, .62), (.20, .80), (0, 1.0)]
    elif genre == "chene":
        c = [(0, 0), (.10, .18), (.30, .28), (.17, .42), (.36, .60), (.18, .68), (.22, .86), (0, 1.0)]
    else:          # bouleau, hêtre : ovale pointu
        c = [(0, 0), (.20, .14), (.34, .34), (.32, .55), (.20, .75), (0, 1.0)]
    pts = c + [(-x, y) for x, y in c[-2:0:-1]]
    V = [(0.0, 0.45, 0.0)] + [(x, y, 0.16 * abs(x) - 0.10 * (y - 0.45) ** 2) for x, y in pts]
    n = len(pts)
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    return np.array(V, np.float32), np.array(F, np.int32)


def rameau(genre, taille, nb, rng):
    """Un rameau : brindilles en éventail et leurs feuilles. Renvoie (V, F, UV, col) autour de l'origine, poussant vers +x."""
    fv, ff = feuille_forme(genre)
    Vs, Fs, UVs, Cs = [], [], [], []
    n0 = 0
    for i in range(nb):
        t = rng.random()
        cote = rng.choice((-1.0, 1.0))
        p = np.array([0.15 + 0.85 * t, cote * (0.42 * math.sin(t * 2.6) * rng.random() + 0.03), (rng.random() - 0.5) * 0.28 - 0.10 * t * t])
        ang = cote * (0.5 + rng.random() * 0.9) - math.pi / 2
        R = (Matrix.Rotation(ang, 3, "Z") @ Matrix.Rotation((rng.random() - 0.5) * 1.1, 3, "Y") @ Matrix.Rotation((rng.random() - 0.65) * 1.1, 3, "X"))
        v = fv * taille * (0.7 + 0.6 * rng.random())
        Vs.append(v @ np.array(R, np.float32).T + p)
        Fs.append(ff + n0)
        UVs.append(fv[ff][:, :, :2] * (1, 1) + (0.5, 0))
        c = np.array([rng.random(), 0.0, 0.0], np.float32)
        Cs.append(np.broadcast_to(c, (len(ff), 3, 3)))
        n0 += len(fv)
    return [np.concatenate(x).astype(np.float32) for x in (Vs, Fs, UVs, Cs)]


def feuillu(nom, genre, graine, hauteur, fut, etalement, n_rameaux, feuille, par_rameau=34, port="rond", nu=False):
    rng = np.random.default_rng(graine)
    bark = photo("mt_ecorce_" + ("bouleau" if genre == "bouleau" else "feuillu"), "bark_brown_02", teinte=(1.9, 1.85, 1.75) if genre == "bouleau" else (0.85, 0.8, 0.75), echelle=1.6, mousse=0.25)
    fmat = matiere(f"mt_feuille_{genre}", "feuillage", espece=genre)
    m = M()
    r0 = hauteur * 0.018
    tronc = [(0, 0, -0.3)]
    x = y = 0.0
    n = 8
    for i in range(1, n + 1):
        z = hauteur * 0.86 * i / n
        x += (rng.random() - 0.5) * hauteur * 0.028
        y += (rng.random() - 0.5) * hauteur * 0.028
        tronc.append((x, y, z))
    rt = [r0 * 1.45] + [r0 * (1 - 0.82 * i / n) for i in range(1, n + 1)]
    m.tube(tronc, rt, bark, 10, 1.0, bout=False, bruit=0.22, rng=rng)
    for k in range(4):          # empattements au pied
        a = k * 1.57 + rng.random()
        m.tube([(math.cos(a) * r0 * 3.0, math.sin(a) * r0 * 3.0, -0.2), (math.cos(a) * r0 * 1.2, math.sin(a) * r0 * 1.2, 0.18), (0, 0, 0.9)], [r0 * 0.25, r0 * 0.45, r0 * 0.6], bark, 6, 1.0, bout=False)
    tr = np.array(tronc)

    def sur_tronc(z):
        return np.array([np.interp(z, tr[:, 2], tr[:, 0]), np.interp(z, tr[:, 2], tr[:, 1]), z])
    bouts = []
    nb = 15
    for i in range(nb):
        t = (i + rng.random()) / nb
        z = fut + (hauteur * 0.84 - fut) * t
        a = i * 2.39996 + rng.random() * 0.6
        if port == "rond":
            portee = etalement * (0.55 + 0.45 * math.sin(math.pi * min(1, t * 0.85 + 0.12))) * (0.8 + 0.35 * rng.random())
        else:
            portee = etalement * (1.0 - 0.6 * t) * (0.75 + 0.4 * rng.random())
        d = np.array([math.cos(a), math.sin(a), 0.0])
        p0 = sur_tronc(z)
        monte = portee * (0.25 + 0.55 * t)
        pts = [p0, p0 + d * portee * 0.36 + (0, 0, monte * 0.55), p0 + d * portee * 0.70 + (0, 0, monte * 0.85), p0 + d * portee + (0, 0, monte)]
        rb = r0 * (1 - 0.75 * t) * 0.55
        m.tube(pts, [rb, rb * 0.7, rb * 0.45, rb * 0.15], bark, 6, 1.0, bout=False)
        for j in (1, 2, 3):
            bouts.append((pts[j], d, portee))
            for c in (-1, 1):
                d2 = np.array([math.cos(a + c * 0.95), math.sin(a + c * 0.95), 0.0])
                q = pts[j] + d2 * portee * 0.30 * (0.6 + rng.random() * 0.6) + (0, 0, (rng.random() - 0.25) * portee * 0.28)
                m.tube([pts[j], (pts[j] + q) / 2 + (0, 0, 0.12), q], [rb * 0.3, rb * 0.2, rb * 0.08], bark, 4, 1.0, bout=False)
                bouts.append((q, d2, portee))
    bouts.append((tr[-1], np.array([1.0, 0, 0]), etalement))
    bouts.append((tr[-1] + (0, 0, hauteur * 0.08), np.array([0, 1.0, 0]), etalement))
    if nu:          # sans feuilles : la ramure fine, en gerbes au bout de chaque branche
        for p, d, portee in bouts:
            for _ in range(9):
                a = math.atan2(d[1], d[0]) + (rng.random() - 0.5) * 2.4
                L = hauteur * (0.035 + 0.06 * rng.random())
                v = np.array([math.cos(a), math.sin(a), rng.uniform(-0.15, 1.1)])
                q = p + v / np.linalg.norm(v) * L
                milieu = (p + q) / 2 + (rng.random(3) - 0.5) * L * 0.35
                m.tube([p, milieu, q], [r0 * 0.085, r0 * 0.05, r0 * 0.012], bark, 3, 1.0, bout=False)
                for _ in range(2):
                    q2 = milieu + (rng.random(3) - (0.5, 0.5, 0.2)) * L * 0.9
                    m.tube([milieu, q2], [r0 * 0.035, r0 * 0.008], bark, 3, 1.0, bout=False)
    modeles = [rameau(genre, feuille, par_rameau, rng) for _ in range(5)]
    for i in range(n_rameaux):
        p, d, portee = bouts[rng.integers(len(bouts))]
        V, F, UV, C = modeles[i % 5]
        a = math.atan2(d[1], d[0]) + (rng.random() - 0.5) * 2.6
        R = Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation((rng.random() - 0.35) * 0.9, 3, "Y") @ Matrix.Rotation((rng.random() - 0.5) * 0.9, 3, "X")
        s = hauteur * 0.058 * (0.7 + 0.7 * rng.random())
        jit = (rng.random(3) - 0.5) * hauteur * 0.07
        col = C.copy()
        col[:, :, 1] = rng.random()
        col[:, :, 2] = np.clip((p[2] + jit[2] - fut) / (hauteur - fut), 0, 1)
        m.ajoute(V @ np.array(R, np.float32).T * s + p + jit, F.astype(np.int32), UV, fmat, col)
    fait(m, nom)


# ------------------------------------------------------------------ arbres
def lot_arbres():
    rng = np.random.default_rng(11)
    ph = A / "montagne" / "models"
    fir = importe_gltf(ph / "fir_tree_01" / "fir_tree_01.gltf")
    arbre_gltf(fir["fir_tree_01_a_LOD0"], "aiguille", "mt", "mt_sapin_a", 420_000, rng)
    arbre_gltf(fir["fir_tree_01_b_LOD0"], "aiguille", "mt", "mt_sapin_b", 360_000, rng)
    del fir
    pin = importe_gltf(ph / "pine_sapling_medium" / "pine_sapling_medium.gltf")
    arbre_gltf(pin["pine_sapling_medium_a_LOD0"], "aiguille", "mt", "mt_pin", 330_000, rng, echelle=1.45)
    del pin
    fm = importe_gltf(ph / "fir_sapling_medium" / "fir_sapling_medium.gltf")
    arbre_gltf(fm["fir_sapling_medium_a_LOD0"], "aiguille", "mt", "mt_jeune_sapin", 170_000, rng)
    arbre_gltf(fm["fir_sapling_medium_c_LOD0"], "aiguille", "mt", "mt_jeune_pin", 120_000, rng)
    arbre_gltf(fm["fir_sapling_medium_a_LOD0"], "aiguille", "mt", "mt_sapin_c", 300_000, rng, echelle=1.85)
    del fm

    feuillu("mt_feuillu_a", "erable", 1, 17.0, 4.5, 5.6, 1450, 0.23, par_rameau=30)
    feuillu("mt_feuillu_b", "bouleau", 2, 18.5, 6.0, 3.9, 1200, 0.19, par_rameau=30, port="pointu")
    feuillu("mt_feuillu_c", "chene", 3, 15.5, 3.6, 6.6, 1700, 0.23, par_rameau=30)
    feuillu("mt_jeune_feuillu", "erable", 4, 8.0, 1.6, 2.7, 380, 0.16, port="pointu")

    feuillu("mt_feuillu_nu", "bouleau", 5, 16.5, 4.5, 4.6, 0, 0.19, port="pointu", nu=True)
    feuillu("mt_feuillu_nu_b", "chene", 6, 14.0, 3.4, 5.8, 0, 0.23, nu=True)

    # arbre nu au loin : quelques branches
    r = np.random.default_rng(9)
    m = M()
    ln = matiere("mt_loin_nu", "loin", espece="nu")
    m.tube([(0, 0, -0.5), (0.2, 0.1, 9), (0.1, 0.3, 14.5)], [0.34, 0.2, 0.05], ln, 4, col=(0.5, 0.5, 0.0), bout=False)
    for i in range(16):
        z = 5 + 9 * r.random()
        a = i * 2.4
        L = 1.6 + 3.6 * r.random() * (1 - (z - 5) / 14)
        q = np.array((math.cos(a) * L, math.sin(a) * L, z + L * 0.7))
        m.tube([(0, 0, z), q], [0.13, 0.03], ln, 3, col=(r.random(), 0.6, 0.0), bout=False)
        for k in range(3):
            p0 = np.array((0, 0, z)) + (q - (0, 0, z)) * (0.35 + 0.25 * k)
            m.tube([p0, p0 + (r.random(3) - (0.5, 0.5, 0.1)) * 2.2], [0.05, 0.015], ln, 3, col=(r.random(), 0.8, 0.0), bout=False)
    fait(m, "mt_loin_nu", lisse=False)

    # chandelle : un tronc mort, cassé, avec des moignons
    bark = photo("mt_bois_mort", "pine_bark", teinte=(1.35, 1.3, 1.25), echelle=1.4, mousse=0.35)
    m = M()
    r = np.random.default_rng(8)
    pts = [(0, 0, -0.3), (0.05, 0, 3), (0.2, 0.1, 6), (0.15, 0.2, 9.5)]
    m.tube(pts, [0.42, 0.30, 0.22, 0.14], bark, 12, 1.0, bruit=0.45, rng=r)
    for i in range(16):
        z = 3 + r.random() * 6
        a = r.random() * 6.3
        p0 = np.array([0.1, 0.1, z])
        d = np.array([math.cos(a), math.sin(a), 0.1 + r.random() * 0.5])
        L = 0.3 + r.random() * 1.6
        m.tube([p0, p0 + d * L * 0.6 + (0, 0, -0.05), p0 + d * L + (0, 0, -0.2)], [0.07, 0.04, 0.012], bark, 5, 1.0, bruit=0.3, rng=r)
    fait(m, "mt_chandelle")

    # arbres lointains : quelques dizaines de triangles ; la couleur de sommet donne le creux de la couronne (B : hauteur)
    ico_v, ico_f = icosphere(1)
    lm = matiere("mt_loin_feuillu", "loin", espece="feuillu")
    ls = matiere("mt_loin_sapin", "loin", espece="sapin")
    for nom, graine in (("mt_loin_feuillu_a", 1), ("mt_loin_feuillu_b", 2)):
        r = np.random.default_rng(graine)
        m = M()
        for c, rad in (((0, 0, 11.5), (4.6, 4.6, 5.0)), ((2.1, 0.8, 9.0), (3.0, 3.0, 3.0)), ((-1.8, -1.4, 9.6), (3.1, 3.1, 3.2)), ((-0.6, 1.6, 14.2), (2.7, 2.7, 3.1))):
            V = ico_v * np.array(rad) * (1 + 0.55 * (r.random((len(ico_v), 1)) - 0.5)) + c
            h = np.clip((V[:, 2] - 6) / 11, 0, 1)
            col = np.stack([np.full(len(V), r.random()), h, np.zeros(len(V))], 1)
            m.ajoute(V, ico_f, None, lm, col[ico_f])
        m.tube([(0, 0, -0.5), (0, 0, 9)], [0.3, 0.2], lm, 4, col=(0.0, 0.0, 1.0), bout=False)
        fait(m, nom, lisse=False)
    for nom, graine in (("mt_loin_sapin_a", 3), ("mt_loin_sapin_b", 4)):
        r = np.random.default_rng(graine)
        m = M()
        n = 9
        for k in range(5):
            z0 = 2.5 + k * 2.9
            rad = 3.4 * (1 - k / 5.8)
            a = np.arange(n) / n * 6.283 + r.random()
            rr = rad * (0.7 + 0.6 * r.random(n))
            V = np.concatenate([np.stack([np.cos(a) * rr, np.sin(a) * rr, z0 + (r.random(n) - 0.5) * 1.2], 1), [(0, 0, z0 + 4.6)]])
            F = [(i, (i + 1) % n, n) for i in range(n)]
            h = np.clip(V[:, 2] / 19, 0, 1)
            col = np.stack([np.full(len(V), r.random()), h * (0.6 + 0.4 * (np.arange(len(V)) == n)), np.zeros(len(V))], 1)
            m.ajoute(V, F, None, ls, col[np.array(F)])
        fait(m, nom, lisse=False)


def icosphere(n):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=n + 1, radius=1.0)
    bm.verts.ensure_lookup_table()
    V = np.array([v.co for v in bm.verts], np.float32)
    F = np.array([[v.index for v in f.verts] for f in bm.faces], np.int32)
    bm.free()
    return V, F


# ------------------------------------------------------------------ couvert : herbes, fougères, arbustes
def touffe(nom, mat, graine, n, h, w, rayon, courbe, col_bas, col_haut, tetes=None):
    r = np.random.default_rng(graine)
    m = M()
    for i in range(n):
        a = r.random() * 6.283
        d = math.sqrt(r.random()) * rayon
        base = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        b = r.random() * 6.283
        dirx = np.array([math.cos(b), math.sin(b), 0.0])
        cote = np.array([-dirx[1], dirx[0], 0.0])
        H = h * (0.55 + 0.7 * r.random())
        cb = courbe * (0.3 + 1.2 * r.random())
        seg = 4
        V, cols = [], []
        for k in range(seg + 1):
            t = k / seg
            p = base + dirx * cb * H * t * t + np.array([0, 0, H * (t - 0.28 * cb * t * t * t)])
            ww = w * (1 - 0.92 * t)
            V += [p - cote * ww, p + cote * ww]
            c = np.array(col_bas) * (1 - t) + np.array(col_haut) * t
            cols += [c, c]
        F = []
        for k in range(seg):
            q = 2 * k
            F += [(q, q + 1, q + 3), (q, q + 3, q + 2)]
        V, cols, F = np.array(V), np.array(cols), np.array(F)
        m.ajoute(V, F, None, mat, cols[F])
        if tetes and r.random() < tetes[0]:
            p = V[-1]
            rt = tetes[1] * (0.7 + 0.6 * r.random())
            ico_v, ico_f = icosphere(0)
            m.ajoute(ico_v * (rt, rt, rt * tetes[3]) + p, ico_f, None, mat, tetes[2][r.integers(len(tetes[2]))])
    fait(m, nom, lisse=False)


def feuille_seche(genre, r):
    """Une feuille tombée : contour déchiré, limbe recroquevillé. UV : travers (0 à 1) et long."""
    V, F = feuille_forme(genre)
    V = V.copy()
    V[1:, :2] *= 1 + 0.22 * (r.random((len(V) - 1, 1)) - 0.5) * 2
    uv = V[:, :2] * (1, 1) + (0.5, 0)
    cr, cl = r.uniform(-0.4, 1.3), r.uniform(-0.6, 0.6)
    V[:, 2] = cr * V[:, 0] ** 2 + cl * (V[:, 1] - 0.5) ** 2 + 0.07 * (r.random(len(V)) - 0.5)
    return V, F, uv


TONS_MORTS = [(0.20, 0.085, 0.030), (0.26, 0.13, 0.045), (0.14, 0.068, 0.030), (0.33, 0.20, 0.075), (0.10, 0.052, 0.028), (0.23, 0.10, 0.028),
              (0.42, 0.25, 0.050), (0.34, 0.075, 0.018), (0.17, 0.028, 0.014), (0.29, 0.21, 0.115), (0.46, 0.33, 0.085)]


def plaque_feuilles(nom, mat, graine, n, rayon):
    """Feuilles mortes en tapis : brunes pour la plupart, quelques vives, mêlées de brindilles."""
    r = np.random.default_rng(graine)
    m = M()
    genres = ("erable", "chene", "bouleau", "chene", "bouleau")
    for i in range(n):
        V, F, uv = feuille_seche(genres[i % 5], r)
        a, d = r.random() * 6.283, r.random() ** 0.65 * rayon
        R = Matrix.Rotation(r.random() * 6.283, 3, "Z") @ Matrix.Rotation((r.random() - 0.5) * 0.55, 3, "X") @ Matrix.Rotation((r.random() - 0.5) * 0.55, 3, "Y")
        v = V * (0.038 + 0.055 * r.random() ** 1.5)
        ton = np.array(TONS_MORTS[int(len(TONS_MORTS) * r.random() ** 1.7)]) * r.uniform(0.75, 1.2)
        m.ajoute(v @ np.array(R, np.float32).T + (d * math.cos(a), d * math.sin(a), 0.012 + 0.022 * r.random()), F, uv[F], mat, ton)
    for i in range(n // 4):          # brindilles et aiguilles
        a, d = r.random() * 6.283, math.sqrt(r.random()) * rayon
        p = np.array((d * math.cos(a), d * math.sin(a), 0.01 + 0.015 * r.random()))
        b = r.random() * 6.283
        u = np.array((math.cos(b), math.sin(b), r.uniform(-0.05, 0.08))) * r.uniform(0.04, 0.17)
        c = np.array((-u[1], u[0], 0)) / (np.linalg.norm(u[:2]) + 1e-6) * r.uniform(0.0018, 0.0045)
        V = np.array([p - c, p + c, p + u + c * 0.4, p + u - c * 0.4])
        m.ajoute(V, [(0, 1, 2), (0, 2, 3)], np.zeros((2, 3, 2)), mat, np.array((0.085, 0.055, 0.032)) * r.uniform(0.6, 1.5))
    fait(m, nom, lisse=False)


def feuille_volante(mat):
    r = np.random.default_rng(4)
    m = M()
    V, F, uv = feuille_seche("erable", r)
    V = (V - (0, 0.5, 0)) * 0.095
    m.ajoute(V, F, uv[F], mat, (0.42, 0.17, 0.028))
    fait(m, "mt_feuille_vole", lisse=False)


def feuilles_flottantes(mat):
    r = np.random.default_rng(14)
    m = M()
    for i in range(16):
        V, F, uv = feuille_seche(("erable", "bouleau", "chene")[i % 3], r)
        V = V * (0.05 + 0.04 * r.random())
        V[:, 2] *= 0.25
        a, d = r.random() * 6.283, r.random() ** 1.6 * 0.7
        R = Matrix.Rotation(r.random() * 6.283, 3, "Z")
        m.ajoute(V @ np.array(R, np.float32).T + (d * math.cos(a) * 1.4, d * math.sin(a), 0.006), F, uv[F], mat, np.array(TONS_MORTS[int(r.integers(len(TONS_MORTS)))]) * 1.3)
    fait(m, "mt_feuilles_flot", lisse=False)


def champignons(nom, graine, n, rayon, taille, chapeau, pied):
    """Une touffe de champignons à lames : pied un peu tordu, chapeau bombé."""
    r = np.random.default_rng(graine)
    m = M()
    ico_v, ico_f = icosphere(1)
    for i in range(n):
        a, d = r.random() * 6.283, math.sqrt(r.random()) * rayon
        base = np.array((d * math.cos(a), d * math.sin(a), 0.0))
        s = taille * r.uniform(0.55, 1.35)
        haut = s * r.uniform(1.0, 2.0)
        tete = base + (r.uniform(-0.3, 0.3) * s, r.uniform(-0.3, 0.3) * s, haut)
        m.tube([base - (0, 0, 0.01), (base + tete) / 2 + (r.uniform(-0.15, 0.15) * s, 0, 0), tete], [s * 0.26, s * 0.19, s * 0.17], pied, 6, 1.0, bout=False)
        V = ico_v.copy()
        V[:, 2] = np.where(V[:, 2] < 0, V[:, 2] * 0.12, V[:, 2] * r.uniform(0.45, 0.8))
        V = V * s * (1 + 0.12 * (r.random((len(V), 1)) - 0.5))
        R = Matrix.Rotation(r.uniform(-0.3, 0.3), 3, "X") @ Matrix.Rotation(r.uniform(-0.3, 0.3), 3, "Y")
        m.ajoute(V @ np.array(R, np.float32).T + tete, ico_f, None, chapeau, ton_(r))
    fait(m, nom, lisse=True)


def ton_(r):
    v = r.uniform(0.75, 1.2)
    return (v, v * r.uniform(0.94, 1.05), v * r.uniform(0.9, 1.08))


def gltf_ensemble(f, noms, sortie, prefixe, genre, rng, echelle=1.0, budget=None, col=(1, 1, 1), renomme=None, **kw):
    """Plusieurs objets d'un glTF réunis en un maillage, chacun posé au pied."""
    objs = importe_gltf(f)
    m = M()
    for i, n in enumerate(noms):
        V, F, UV, mi, mats = objs[n]
        V = au_pied(V) * echelle
        if len(noms) > 1:
            a = i * 2.4
            V = V @ np.array(Matrix.Rotation(a * 1.7, 3, "Z"), np.float32).T + (math.cos(a) * 0.28 * echelle * (i > 0), math.sin(a) * 0.28 * echelle * (i > 0), 0)
        for k, mg in enumerate(mats):
            sel = mi == k
            if not sel.any():
                continue
            used, Fr = np.unique(F[sel], return_inverse=True)
            Vk, Fr, UVk = V[used], Fr.reshape(-1, 3), UV[sel]
            if budget and len(Fr) > budget:
                Vk, Fr, UVk = amincis(Vk, Fr, UVk, budget / len(Fr), min(2.0, (len(Fr) / budget) ** 0.4), rng)
            mat = mat_gltf(mg, prefixe, genre, **kw)
            if renomme:
                MATIERES[f"{renomme}"] = MATIERES[mat.name]
                mat = bpy.data.materials.get(renomme) or bpy.data.materials.new(renomme)
            m.ajoute(Vk, Fr, UVk, mat, col)
    fait(m, sortie)


def lot_couvert():
    rng = np.random.default_rng(12)
    herbe = matiere("mt_herbe", "herbe")
    touffe("mt_touffe", herbe, 1, 110, 0.20, 0.006, 0.20, 0.7, (0.045, 0.043, 0.014), (0.22, 0.165, 0.055))
    touffe("mt_herbe_pre", herbe, 2, 130, 0.42, 0.005, 0.30, 0.55, (0.075, 0.075, 0.022), (0.30, 0.235, 0.095))
    touffe("mt_herbe_seche", herbe, 3, 90, 0.75, 0.0045, 0.28, 0.4, (0.11, 0.075, 0.035), (0.37, 0.26, 0.125), tetes=(0.35, 0.005, [(0.28, 0.17, 0.08)], 3.5))
    touffe("mt_fleurs", herbe, 4, 46, 0.48, 0.005, 0.26, 0.35, (0.04, 0.08, 0.015), (0.10, 0.17, 0.035), tetes=(0.85, 0.022, [(0.36, 0.20, 0.62), (0.85, 0.58, 0.02), (0.80, 0.80, 0.72)], 0.6))
    touffe("mt_jonc", herbe, 5, 120, 1.05, 0.007, 0.34, 0.22, (0.05, 0.07, 0.015), (0.36, 0.27, 0.09), tetes=(0.07, 0.022, [(0.12, 0.06, 0.025)], 5.0))
    morte = matiere("mt_morte", "morte", clair=1.0)
    plaque_feuilles("mt_feuilles_mortes", morte, 6, 250, 0.95)
    feuille_volante(matiere("mt_morte_vol", "morte", clair=1.5))
    feuilles_flottantes(morte)
    champignons("mt_champignon_a", 21, 9, 0.17, 0.034, uni("mt_champ_roux", (0.27, 0.095, 0.022), rug=0.45), uni("mt_champ_pied", (0.52, 0.43, 0.27), rug=0.7))
    champignons("mt_champignon_b", 22, 14, 0.13, 0.022, uni("mt_champ_pale", (0.55, 0.42, 0.22), rug=0.6), uni("mt_champ_pied", (0.52, 0.43, 0.27), rug=0.7))
    champignons("mt_champignon_c", 23, 4, 0.22, 0.062, uni("mt_champ_rouge", (0.33, 0.035, 0.012), rug=0.35), uni("mt_champ_blanc", (0.62, 0.57, 0.46), rug=0.7))

    fern = A / "models" / "fern_02" / "fern_02.gltf"
    gltf_ensemble(fern, ["fern_02_b", "fern_02_c", "fern_02_a"], "mt_fougere_a", "mt_f", "fougere", rng, 1.15)
    gltf_ensemble(fern, ["fern_02_c", "fern_02_d"], "mt_fougere_b", "mt_f", "fougere", rng, 1.0)
    gltf_ensemble(fern, ["fern_02_b", "fern_02_a", "fern_02_d", "fern_02_c"], "mt_litiere_fougere", "mt_fs", "fougere", rng, 0.9, col=(0.0, 1.0, 1.0))
    sh = A / "bayou" / "models" / "shrub_02" / "shrub_02.gltf"
    gltf_ensemble(sh, ["shrub_02_b"], "mt_arbuste_a", "mt_sh", "buisson", rng, 0.75)
    gltf_ensemble(sh, ["shrub_02_d", "shrub_02_a"], "mt_arbuste_b", "mt_sh2", "buisson", rng, 0.65, col=(0.0, 1.0, 1.0))


# ------------------------------------------------------------------ rochers, bois mort
def lot_rochers():
    rng = np.random.default_rng(13)
    ph = A / "montagne" / "models"
    bay = A / "bayou" / "models"

    def rocher(f, noms, sortie, ech, mousse, teinte=(1, 1, 1)):
        gltf_ensemble(f, noms, sortie, "mt_r" + str(int(mousse * 10)), "roche", rng, ech, mousse=mousse, teinte=list(teinte))

    def normalise(f, nom_obj, sortie, prefixe, largeur, mousse, teinte, rug, faces, plat=1.0):
        """Un rocher ramené à `largeur` mètres de plus grande dimension en plan."""
        V, F, UV, mi, mats = importe_gltf(f)[nom_obj]
        V = au_pied(V)
        V = V * (largeur / max(np.ptp(V[:, 0]), np.ptp(V[:, 1])))
        V[:, 2] *= plat
        m = M()
        for k, mg in enumerate(mats):
            sel = mi == k
            if sel.any():
                used, Fr = np.unique(F[sel], return_inverse=True)
                m.ajoute(V[used], Fr.reshape(-1, 3), UV[sel], mat_gltf(mg, prefixe, "roche", mousse=mousse, teinte=list(teinte), rug=rug))
        fait(m, sortie, decime=faces)

    rm2 = ph / "rock_moss_set_02" / "rock_moss_set_02.gltf"
    formes = ((ph / "boulder_01" / "boulder_01.gltf", "boulder_01", 1.0), (rm2, "rock_moss_set_02_rock07", 1.15), (rm2, "rock_moss_set_02_rock10", 1.15))
    for q, (f, obj, plat) in zip("abc", formes):
        normalise(f, obj, f"mt_roc_{q}", "mt_rs", 1.0, 0.62, (0.90, 0.90, 0.86), 1.0, 9000, plat)
        normalise(f, obj, f"mt_rocm_{q}", "mt_rw", 1.0, 0.45, (0.42, 0.42, 0.40), 0.36, 9000, plat)
    normalise(ph / "rock_face_01" / "rock_face_01.gltf", "rock_face_01", "mt_parm_a", "mt_rp", 6.0, 0.35, (0.52, 0.52, 0.50), 0.42, 14000)
    normalise(ph / "rock_face_02" / "rock_face_02.gltf", "rock_face_02", "mt_parm_b", "mt_rp", 7.0, 0.35, (0.52, 0.52, 0.50), 0.42, 14000)
    normalise(ph / "rock_07" / "rock_07.gltf", "rock_07", "mt_parm_c", "mt_rp", 3.0, 0.45, (0.48, 0.47, 0.44), 0.42, 12000)
    normalise(ph / "boulder_01" / "boulder_01.gltf", "boulder_01", "mt_parm_d", "mt_rp", 5.0, 0.55, (0.46, 0.45, 0.42), 0.42, 12000, 0.42)
    normalise(ph / "rock_09" / "rock_09.gltf", "rock_09_LOD0", "mt_caillou_c", "mt_rc", 0.32, 0.15, (0.95, 0.92, 0.88), 1.0, 500)
    normalise(bay / "single_root" / "single_root.gltf", "single_root", "mt_racine", "mt_b", 1.5, 0.35, (0.95, 0.9, 0.85), 1.0, 2500, 0.9)
    rocher(ph / "boulder_01" / "boulder_01.gltf", ["boulder_01"], "mt_bloc", 1.4, 0.7)
    rocher(bay / "rock_moss_set_01" / "rock_moss_set_01.gltf", ["rock_moss_set_01_rock04"], "mt_caillou_b", 0.6, 0.8)
    rocher(bay / "rock_moss_set_01" / "rock_moss_set_01.gltf", ["rock_moss_set_01_rock03"], "mt_caillou_a", 0.3, 0.4)
    rocher(ph / "rock_moss_set_02" / "rock_moss_set_02.gltf", ["rock_moss_set_02_rock08"], "mt_galet", 0.55, 0.0, (0.85, 0.84, 0.82))
    rocher(ph / "rock_face_01" / "rock_face_01.gltf", ["rock_face_01"], "mt_paroi_a", 2.0, 0.35, (1.3, 1.28, 1.22))
    rocher(ph / "rock_face_02" / "rock_face_02.gltf", ["rock_face_02"], "mt_paroi_b", 2.6, 0.35, (1.3, 1.28, 1.22))
    gltf_ensemble(ph / "mountainside" / "mountainside.gltf", ["mountainside"], "mt_paroi_c", "mt_r3", "roche", rng, 1.15, mousse=0.2, teinte=[1.25, 1.22, 1.18])
    rocher(ph / "rock_face_01" / "rock_face_01.gltf", ["rock_face_01"], "mt_paroi_loin", 3.0, 0.2, (1.2, 1.18, 1.14))
    for n, src, obj, e in (("mt_souche", "tree_stump_01", "tree_stump_01", 1.0), ("mt_tronc", "dead_tree_trunk_02", "dead_tree_trunk_02", 1.5)):
        gltf_ensemble(bay / src / f"{src}.gltf", [obj], n, "mt_b", "roche", rng, e, mousse=0.8, teinte=[1, 1, 1])
    gltf_ensemble(bay / "dry_branches_medium_01" / "dry_branches_medium_01.gltf", ["dry_branches_medium_01_a", "dry_branches_medium_01_b", "dry_branches_medium_01_c"], "mt_branches", "mt_b", "roche", rng, 1.4, mousse=0.2,
                  teinte=[1, 1, 1])


def lot_batis():
    import montagne_batis
    montagne_batis.tout(sys.modules[__name__])


LOTS = dict(sol=lot_sol, eau=lot_eau, arbres=lot_arbres, couvert=lot_couvert, rochers=lot_rochers, batis=lot_batis)


def main():
    global APERCU
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lots = args[args.index("--lots") + 1].split(",") if "--lots" in args else list(LOTS)
    SORTIE.mkdir(parents=True, exist_ok=True)
    f = SORTIE / "matieres.json"
    if f.exists():
        MATIERES.update(json.loads(f.read_text(encoding="utf-8"))["matieres"])
    for lot in lots:
        LOTS[lot]()
        f.write_text(json.dumps(dict(matieres=MATIERES), indent=1), encoding="utf-8")
        log("lot fini :", lot)


if __name__ == "__main__":
    main()
