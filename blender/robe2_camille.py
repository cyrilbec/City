"""Robe portefeuille de Camille (chantier 6) : « Dress » d'Andrew Lebedev (CC BY 4.0, `assets/dress/dress.glb`, voir assets/CREDITS.md) mise à sa taille.

Remplace la première robe faite par script (`robe_camille.py`, jugée raide). Chaîne Unreal : `unreal/scripts/robe.py` (étapes `fabriquer2`, `materiaux2`, `construire2`, `brancher2`).

Entrées : `out/camille/corps.fbx` (corps de Camille, rest pose, exporté par `VC_ROBE=exporter`), `assets/dress/dress.glb` (9 pièces sans squelette, mannequin plus grand).
Sorties (dans `out/camille/robe2/`) :
  `jupe_rendu.fbx`  trois pans de jupe (dos, dessous et dessus du portefeuille) + ceinture et ses pans noués : maillage affiché (détaillé) ;
  `jupe_sim.fbx`    tube régulier (64 x 30 sommets) tendu sur la surface extérieure de la jupe : maillage simulé, le maillage affiché le suit (déformeur de proxy) ;
  `haut_rendu.fbx`  corsage (dos, deux pans croisés) et manches ; `haut_sim.fbx` le même, allégé (cinématique dans Unreal : suit les os) ;
  `T_Robe2_N.png`   carte de normales d'origine (tissage) ; l'émission cuite et la carte d'occlusion de Sketchfab ne sont pas reprises ;
  `robe2_infos.json` (taille, ourlet, bande cinématique en cm), `robe2_face.png`, `_cote.png`, `_dos.png` (vues de contrôle avec le corps).

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup -P blender/robe2_camille.py -- [--corps f.fbx] [--robe f.glb] [--sortie dossier]

Méthode (rien n'est tiré au hasard ; mètres, z vers le haut, devant = -y, gauche de Camille = +x) :
  1. mise à l'échelle uniforme : la taille de la robe va à la taille de Camille, le haut des manches au-dessus de ses épaules ;
  2. les bras du corps sont baissés à l'angle des manches de la robe (rotation de l'arbre `upperarm_*`, poids du corps) ;
  3. ajustement : champ de déplacement lissé dans l'espace (grille de 2,5 cm) qui amène la couche la plus proche du corps à une aisance donnée ; les couches
     superposées (portefeuille, ceinture) bougent ensemble, les plis et l'épaisseur sont gardés ; sous les hanches, la jupe reprend le décalage horizontal des hanches ;
  4. les bras sont remis dans la pose de repos de Camille (rotation inverse pondérée par les poids du corps les plus proches, lissés) ;
  5. dernière passe : rien sous la peau (aisance minimale), couche par couche.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

RACINE = Path(__file__).resolve().parent.parent
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(nom, defaut):
    return args[args.index(nom) + 1] if nom in args else defaut


CORPS = opt("--corps", str(RACINE / "out" / "camille" / "corps.fbx"))
VISAGE = opt("--visage", str(RACINE / "out" / "camille" / "visage.fbx"))   # facultatif (cou) : `VC_ROBE=exporter` l'écrit aussi
ROBE = opt("--robe", str(RACINE / "assets" / "dress" / "dress.glb"))
SORTIE = Path(opt("--sortie", str(RACINE / "out" / "camille" / "robe2")))
SORTIE.mkdir(parents=True, exist_ok=True)
ARRET = int(opt("--arret", 9))   # mise au point : s'arrête après l'étape 1 à 4 de l'ajustement (vues seulement, rien d'exporté)

HAUT = ("B_Top", "L_F_Top", "R_F_Top", "L_Sleeve", "R_Sleeve")
MANCHES = ("L_Sleeve", "R_Sleeve")
JUPE = ("B_Skrt", "F_Skrt", "F_F_Skrt")
CEINTURE = "Belt"

# ---- réglages (mètres)
AISANCE_HAUT = 0.006          # corsage : jeu entre la peau et la couche intérieure
AISANCE_TAILLE = 0.008        # taille et hanches
AISANCE_COL = 0.010           # col montant : jeu autour du cou (approché, le cou n'est pas dans le maillage du corps)
AISANCE_MIN = 0.004           # dernière passe : rien plus près de la peau
AISANCE_COUDE = 0.014         # manches près du coude : le pli du bras en marche fait ressortir la peau au travers (tache au coude)
RAYON_COUDE = 0.11            # rayon autour de l'articulation du coude où cette aisance s'applique (fondu jusqu'à 1,5 fois)
EPAULE_SUR_OS = 0.045         # haut de l'épaule (surface) au-dessus de l'articulation upperarm
CELLULE = 0.025               # grille du champ de déplacement
SIGMA = 0.035                 # lissage du champ (écart type)
BAS_HANCHES = 0.17            # sous la taille, à partir de cette distance la jupe ne fait que suivre les hanches
OURLET = 0.36                 # hauteur visée de l'ourlet (le genou de Camille est à 0,47) : la jupe est raccourcie sous les hanches
TUBE_N, TUBE_K = 64, 30       # tube de simulation : sommets par anneau, anneaux (96 x 44 coûtait 10 ms par image au fil du jeu ; voir docs/UNREAL.md, Performances)
BANDE_CINE = 0.05             # bande cinématique de la jupe : jusqu'à 5 cm sous la taille
DECIM_HAUT_SIM = 0.10         # maillage de simulation du haut : 10 % des faces
DECIM_CEINTURE = 0.5          # ceinture affichée : moitié des faces (pièce fermée très dense)


# ------------------------------------------------------------------ chargement
def charge_corps():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=CORPS)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    corps = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("LOD0"))
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o is not corps:
            bpy.data.objects.remove(o)
    me = corps.data
    P = np.array([corps.matrix_world @ v.co for v in me.vertices], dtype=np.float64)
    noms = {g.index: g.name for g in corps.vertex_groups}
    os_ = {b.name: (np.array(arm.matrix_world @ b.head_local), np.array(arm.matrix_world @ b.tail_local)) for b in arm.data.bones}
    poids = {}
    for cote in ("l", "r"):
        b = arm.data.bones[f"upperarm_{cote}"]
        desc = {b.name} | {c.name for c in b.children_recursive}
        w = np.zeros(len(P))
        for v in me.vertices:
            for g in v.groups:
                if noms.get(g.group) in desc:
                    w[v.index] += g.weight
        poids[cote] = np.clip(w, 0.0, 1.0)
    bras = poids["l"] + poids["r"]
    visage = None
    if Path(VISAGE).exists():
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=VISAGE)
        nouveaux = [o for o in bpy.data.objects if o not in avant]
        visage = next((o for o in nouveaux if o.type == "MESH" and o.name.endswith("LOD0")), None) or next((o for o in nouveaux if o.type == "MESH"), None)
        if visage is not None:                         # copie figée dans le repère du monde (l'armature importée avec lui est retirée)
            me = visage.data.copy()
            me.transform(visage.matrix_world)
            fige = bpy.data.objects.new(visage.name, me)
            bpy.context.scene.collection.objects.link(fige)
        for o in nouveaux:
            bpy.data.objects.remove(o)
        if visage is not None:
            visage = fige
            visage.name = "SKM_MHC_Camille_FaceMesh_LOD0"
            visage.hide_render = True
            zs = [(visage.matrix_world @ v.co).z for v in visage.data.vertices]
            print(f"[robe2] visage : {visage.name}, {len(zs)} sommets, z {min(zs):.3f}..{max(zs):.3f}")
    else:
        print("[robe2] pas de visage.fbx : le col n'est pas ajusté au cou (seulement aux épaules)")
    return arm, corps, P, os_, poids, bras, visage


def charge_robe():
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=ROBE)
    pieces = {}
    for o in [o for o in bpy.data.objects if o not in avant]:
        if o.type == "MESH" and "_Dress_mtl" in o.name:
            nom = o.name.split("_Dress_mtl")[0]
            me = o.data.copy()
            me.transform(o.matrix_world)
            ob = bpy.data.objects.new(nom, me)
            bpy.context.scene.collection.objects.link(ob)
            pieces[nom] = ob
    for o in [o for o in bpy.data.objects if o not in avant and o not in pieces.values()]:
        bpy.data.objects.remove(o)
    mat = bpy.data.materials.new("M_Robe2")
    mat.diffuse_color = (0.18, 0.58, 0.65, 1.0)
    for ob in pieces.values():
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for p in ob.data.polygons:
            p.use_smooth = True
    return pieces


def coords(ob):
    a = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def pose_coords(ob, X):
    ob.data.vertices.foreach_set("co", X.reshape(-1).astype(np.float32))
    ob.data.update()


# ------------------------------------------------------------------ mesures
def tour(X, z, e=0.003):
    t = X[np.abs(X[:, 2] - z) < e]
    if len(t) < 12:
        return None, None
    return (np.ptp(t[:, 0]) + np.ptp(t[:, 1])), 0.5 * (t[:, 1].min() + t[:, 1].max())


def taille(X, z0, z1, e=0.003, lisse=0):
    """Hauteur du tour le plus fin entre z0 et z1, sur des tranches de ±e, profil moyenné sur 2·lisse+1 pas de 5 mm.
    Pour le corps (maillage clairsemé à la taille) : e = 6 mm et lisse = 2, sans quoi une tranche ne contient que
    quelques sommets, sous-estime la largeur et la taille saute d'une hauteur à l'autre."""
    zs = np.arange(z0, z1, 0.005)
    g = np.full(len(zs), np.nan)
    cys = np.zeros(len(zs))
    for i, z in enumerate(zs):
        v, cy = tour(X, z, e)
        if v is not None:
            g[i], cys[i] = v, cy
    gl = np.array([np.nanmean(g[max(0, i - lisse):i + lisse + 1]) for i in range(len(zs))])
    i = int(np.nanargmin(gl))
    return float(zs[i]), float(cys[i])


def rotation(a, b):
    """Matrice 3x3 de la plus petite rotation qui amène la direction a sur b."""
    q = Vector(a).normalized().rotation_difference(Vector(b).normalized())
    return np.array(q.to_matrix())


# ------------------------------------------------------------------ corps posé, arbre de recherche
def bvh_corps(corps, X, visage=None):
    """Arbre de recherche du corps aux positions X ; le maillage du corps s'arrête à la base du cou (le cou est dans celui du visage) : on y ajoute le visage s'il est donné."""
    bm = bmesh.new()
    bm.from_mesh(corps.data)
    bm.verts.ensure_lookup_table()
    for v, p in zip(bm.verts, X):
        v.co = Vector(p)
    if visage is not None:
        me = visage.data.copy()
        me.transform(visage.matrix_world)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bm.normal_update()
    return BVHTree.FromBMesh(bm), bm


def plus_proche(bvh, X):
    """Point le plus proche sur le corps, normale, distance signée (positive dehors)."""
    Q = np.zeros_like(X)
    N = np.zeros_like(X)
    for i, p in enumerate(X):
        r = bvh.find_nearest(Vector(p))
        Q[i] = r[0]
        N[i] = r[1]
    d = np.einsum("ij,ij->i", X - Q, N)
    return Q, N, d


# ------------------------------------------------------------------ champ lissé sur grille
class Grille:
    def __init__(self, X, pas=CELLULE):
        self.o = X.min(axis=0) - 3 * pas
        self.pas = pas
        self.dim = (np.ceil((X.max(axis=0) - self.o) / pas).astype(int) + 4)

    def idx(self, X):
        return np.floor((X - self.o) / self.pas).astype(int)

    def lisse(self, X, V, poids, sigma=SIGMA, plancher=0.3):
        """Moyenne pondérée lissée (gaussienne) de valeurs V déposées aux points X ; renvoie la valeur interpolée aux mêmes points et la fonction d'interpolation.
        Loin des données, la valeur tend vers 0 (plancher de poids)."""
        D = np.zeros(tuple(self.dim) + (V.shape[1],))
        W = np.zeros(tuple(self.dim))
        I = self.idx(X)
        np.add.at(D, (I[:, 0], I[:, 1], I[:, 2]), V * poids[:, None])
        np.add.at(W, (I[:, 0], I[:, 1], I[:, 2]), poids)
        r = int(math.ceil(2.5 * sigma / self.pas))
        k = np.exp(-0.5 * (np.arange(-r, r + 1) * self.pas / sigma) ** 2)
        for ax in range(3):
            D = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), ax, D)
            W = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), ax, W)
        self.champ = D / np.maximum(W, plancher)[..., None]

    def lit(self, X):
        f = (X - self.o) / self.pas - 0.5
        i0 = np.floor(f).astype(int)
        t = f - i0
        res = np.zeros((len(X), self.champ.shape[-1]))
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = (t[:, 0] if dx else 1 - t[:, 0]) * (t[:, 1] if dy else 1 - t[:, 1]) * (t[:, 2] if dz else 1 - t[:, 2])
                    ii = np.clip(i0 + np.array([dx, dy, dz]), 0, np.array(self.champ.shape[:3]) - 1)
                    res += w[:, None] * self.champ[ii[:, 0], ii[:, 1], ii[:, 2]]
        return res


def interieurs(X, d, pas=CELLULE):
    """Masque des sommets de la couche la plus proche du corps dans chaque cellule (à 3 mm près)."""
    I = np.floor((X - X.min(axis=0)) / pas).astype(int)
    cle = I[:, 0] * 1000003 + I[:, 1] * 1009 + I[:, 2]
    ordre = np.argsort(cle, kind="stable")
    dmin = {}
    for i in ordre:
        c = cle[i]
        if c not in dmin or d[i] < dmin[c]:
            dmin[c] = d[i]
    return np.array([d[i] <= dmin[cle[i]] + 0.003 for i in range(len(X))])


# ------------------------------------------------------------------ étapes
def main():
    arm, corps, P, os_, poids_bras, bras, visage = charge_corps()
    pieces = charge_robe()
    X = {n: coords(o) for n, o in pieces.items()}

    # 1. échelle uniforme et placement
    tronc_d = np.vstack([X[n] for n in ("B_Top", "L_F_Top", "R_F_Top") + JUPE])
    zdw, cyd = taille(tronc_d, 1.10, 1.36)
    zds = max(X[n][:, 2].max() for n in MANCHES)
    sans_bras = P[bras < 0.5]
    zcw, cyc = taille(sans_bras[np.abs(sans_bras[:, 0]) < 0.22], 0.98, 1.20, 0.006, 2)
    epaules = []
    for c in ("l", "r"):
        j = os_[f"upperarm_{c}"][0]
        pr = P[np.hypot(P[:, 0] - j[0], P[:, 1] - j[1]) < 0.025]
        epaules.append(pr[:, 2].max())
    zcs = float(np.mean(epaules))
    s = (zcs - zcw) / (zds - zdw)
    t = np.array([0.0, cyc, zcw]) - s * np.array([0.0, cyd, zdw])
    for n in X:
        X[n] = X[n] * s + t
    zh = zcw - BAS_HANCHES
    ourlet0 = min(X[n][:, 2].min() for n in JUPE)
    k = (zh - OURLET) / (zh - ourlet0)
    for n in JUPE + (CEINTURE,):
        bas = X[n][:, 2] < zh
        X[n][bas, 2] = zh - (zh - X[n][bas, 2]) * k
    print(f"[robe2] ourlet ramené de z={ourlet0:.3f} à {OURLET:.3f} (jupe raccourcie de {(1 - k) * 100:.0f} % sous les hanches)")
    print(f"[robe2] taille robe z={zdw:.3f} épaule robe z={zds:.3f} ; Camille taille z={zcw:.3f} épaule z={zcs:.3f} ; échelle {s:.4f} ; ourlet z={min(X[n][:, 2].min() for n in JUPE):.3f}")

    # 2. bras du corps à l'angle des manches
    R, J = {}, {}
    for c, manche in (("l", "L_Sleeve"), ("r", "R_Sleeve")):
        M = X[manche]
        m = M.mean(axis=0)
        u, sv, vt = np.linalg.svd(M - m, full_matrices=False)
        e = vt[0] if vt[0][2] < 0 else -vt[0]
        j = os_[f"upperarm_{c}"][0]
        a = os_[f"lowerarm_{c}"][0] - j
        R[c], J[c] = rotation(a, e), j
        ang = math.degrees(math.acos(max(-1, min(1, float(np.dot(a / np.linalg.norm(a), e))))))
        print(f"[robe2] bras {c} : Camille {np.round(a / np.linalg.norm(a), 3)} manche {np.round(e, 3)} écart {ang:.1f} degrés")

    def pose(Y, w, inverse=False):
        Z = Y.copy()
        for c in ("l", "r"):
            Rc = R[c].T if inverse else R[c]
            Z += w[c][:, None] * ((Y - J[c]) @ Rc.T + J[c] - Y)
        return Z

    Pp = pose(P, poids_bras)
    if ARRET <= 2:
        noms = list(X)
        return termine(noms, np.cumsum([0] + [len(X[n]) for n in noms]), np.vstack([X[n] for n in noms]), X, pieces, corps, zcw, cyc)
    bvh, bmc = bvh_corps(corps, Pp, visage)
    bvh_repos, bmr = bvh_corps(corps, P, visage)
    col_libre = visage is None                         # sans le cou, rien n'est poussé au-dessus des épaules

    # 3. ajustement par champ lissé (corps posé)
    noms = list(X)
    tout = np.vstack([X[n] for n in noms])
    bornes = np.cumsum([0] + [len(X[n]) for n in noms])
    piece_de = np.concatenate([[k] * len(X[n]) for k, n in enumerate(noms)])
    est_haut = np.isin(np.array(noms)[piece_de], HAUT)
    est_manche = np.isin(np.array(noms)[piece_de], MANCHES)
    z0 = tout[:, 2].copy()
    zone = z0 > zcw - BAS_HANCHES                      # corsage, taille, hanches : ajustés
    aisance = np.where(z0 > zcw + 0.04, AISANCE_HAUT, AISANCE_TAILLE)
    aisance = np.where(z0 > zcs - 0.01, AISANCE_COL, aisance)
    hors_col = ~(col_libre & (z0 > zcs - 0.015))
    D = np.zeros_like(tout)
    for passe, sig in enumerate((0.035, 0.025, 0.018)):            # plusieurs passes : le lissage n'écrase plus les fortes saillies (poitrine)
        Q, N, d = plus_proche(bvh, tout + D)
        inter = interieurs(tout + D, d)
        # les manches ne fixent pas le champ (elles flottent autour du bras) ; le reste : la couche intérieure va à l'aisance voulue
        donnees = zone & inter & ~est_manche & hors_col & (d > -0.06) & (d < 0.10)
        V = (aisance - d)[:, None] * N
        g = Grille(tout)
        g.lisse((tout + D)[donnees], V[donnees], np.ones(int(donnees.sum())), sigma=sig)
        D = D + g.lit(tout + D)
        print(f"[robe2] ajustement, passe {passe} : écart à l'aisance médian {np.median(np.abs(V[donnees, 0] ** 2 + V[donnees, 1] ** 2 + V[donnees, 2] ** 2) ** 0.5) * 1000:.1f} mm, max {np.abs(aisance - d)[donnees].max() * 1000:.1f} mm")
    z = z0
    # sous les hanches : décalage horizontal des hanches, selon l'angle autour de l'axe du corps
    cx, cy = 0.0, cyc
    th = np.arctan2(tout[:, 1] - cy, tout[:, 0] - cx)
    bande = donnees & (np.abs(z - (zcw - BAS_HANCHES + 0.01)) < 0.02)
    nb = 48
    bins = ((th + math.pi) / (2 * math.pi) * nb).astype(int) % nb
    table = np.zeros((nb, 3))
    for b in range(nb):
        sel = bande & (bins == b)
        if sel.any():
            table[b] = D[sel].mean(axis=0)
    for _ in range(3):
        table = 0.25 * np.roll(table, 1, 0) + 0.5 * table + 0.25 * np.roll(table, -1, 0)
    table[:, 2] = 0.0
    bas = z < zcw - BAS_HANCHES + 0.04
    f = np.clip((zcw - BAS_HANCHES + 0.04 - z) / 0.06, 0, 1)
    D[bas] = (1 - f[bas, None]) * D[bas] + f[bas, None] * table[bins[bas]]
    tout = tout + D
    if ARRET <= 3:
        return termine(noms, bornes, tout, X, pieces, corps, zcw, cyc)
    print("[robe2] déplacement d'ajustement : médian %.1f mm, max %.1f mm" % (np.median(np.linalg.norm(D, axis=1)) * 1000, np.linalg.norm(D, axis=1).max() * 1000))

    # 4. retour à la pose de repos : poids des bras pris sur le corps posé, lissés dans l'espace (haut seulement)
    kd = KDTree(len(Pp))
    for i, p in enumerate(Pp):
        kd.insert(Vector(p), i)
    kd.balance()
    idx = np.array([kd.find(Vector(p))[1] for p in tout])
    W = np.stack([poids_bras["l"][idx], poids_bras["r"][idx]], axis=1) * est_haut[:, None]
    g2 = Grille(tout)
    g2.lisse(tout[est_haut], W[est_haut], np.ones(int(est_haut.sum())), sigma=0.03, plancher=1e-6)
    W = np.clip(g2.lit(tout), 0, 1) * est_haut[:, None]
    tout = pose(tout, {"l": W[:, 0], "r": W[:, 1]}, inverse=True)
    if ARRET <= 4:
        return termine(noms, bornes, tout, X, pieces, corps, zcw, cyc)

    # 5. rien sous la peau (corps au repos), couche par couche
    est_manche = np.isin(np.array(noms)[piece_de], MANCHES)
    besoin = np.full(len(tout), AISANCE_MIN)
    profond = np.full(len(tout), -0.025)
    for c in ("l", "r"):
        dc = np.linalg.norm(tout - os_[f"lowerarm_{c}"][0], axis=1)
        f = np.clip((1.5 * RAYON_COUDE - dc) / (0.5 * RAYON_COUDE), 0, 1) * est_manche
        besoin = np.maximum(besoin, AISANCE_MIN + f * (AISANCE_COUDE - AISANCE_MIN))
        profond = np.where(f > 0, -0.045, profond)               # au coude, un sommet de manche entré de 2,5 à 4,5 cm est bien sous la peau (bras fin)
    for it in range(8):
        Q, N, d = plus_proche(bvh_repos, tout)
        inter = interieurs(tout, d)
        manque = np.where((d > profond) & ((not col_libre) | (tout[:, 2] < zcs - 0.015)), np.maximum(0.0, besoin - d), 0.0)
        sel = inter & (d > profond) & ((not col_libre) | (tout[:, 2] < zcs - 0.015))   # au-delà, la distance signée n'est pas fiable (trou du cou, creux de l'aisselle)
        if not (manque[sel] > 1e-4).any():
            break
        g3 = Grille(tout)
        g3.lisse(tout[sel], (manque[:, None] * N)[sel], np.ones(int(sel.sum())), sigma=0.012, plancher=1.0)
        Dp = g3.lit(tout)
        # les sommets encore dedans reçoivent au moins leur propre manque
        fort = sel & (manque > np.linalg.norm(Dp, axis=1))
        Dp[fort] = manque[fort, None] * N[fort]
        tout = tout + Dp
        print(f"[robe2] passe {it} : {int((manque > 1e-4).sum())} sommets trop près, manque max {manque.max() * 1000:.1f} mm")
    Q, N, d = plus_proche(bvh_repos, tout)
    print(f"[robe2] distance finale à la peau : min {d.min() * 1000:.1f} mm ; sommets sous la peau : {int((d < 0).sum())}")
    for k, n in enumerate(noms):
        dd = d[bornes[k]:bornes[k + 1]]
        zz = tout[bornes[k]:bornes[k + 1], 2]
        if (dd < 0).any():
            print(f"[robe2]   {n} : {int((dd < 0).sum())} sous la peau, z {zz[dd < 0].min():.3f}..{zz[dd < 0].max():.3f}, pire {dd.min() * 1000:.1f} mm")

    return termine(noms, bornes, tout, X, pieces, corps, zcw, cyc)


def termine(noms, bornes, tout, X, pieces, corps, zcw, cyc):
    for k, n in enumerate(noms):
        X[n] = tout[bornes[k]:bornes[k + 1]]
        pose_coords(pieces[n], X[n])
    return corps, pieces, X, zcw, cyc


# ------------------------------------------------------------------ maillages de sortie
def joint(nom, obs):
    bpy.ops.object.select_all(action="DESELECT")
    copies = []
    for o in obs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        copies.append(c)
    for c in copies:
        c.select_set(True)
    bpy.context.view_layer.objects.active = copies[0]
    if len(copies) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = nom
    ob.data.name = nom
    return ob


def decime(ob, ratio):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    m = ob.modifiers.new("decime", "DECIMATE")
    m.ratio = ratio
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="decime")


def tube(X, zcw, cyc):
    """Tube régulier sur la surface extérieure des trois pans de jupe : anneaux du haut de la jupe à l'ourlet (qui suit le bas de chaque pan)."""
    S = np.vstack([X[n] for n in JUPE])
    th = np.arctan2(S[:, 1] - cyc, S[:, 0])
    r = np.hypot(S[:, 0], S[:, 1] - cyc)
    b = ((th + math.pi) / (2 * math.pi) * TUBE_N).astype(int) % TUBE_N
    ztop = np.array([S[b == i, 2].max() for i in range(TUBE_N)])
    zbas = np.array([S[b == i, 2].min() for i in range(TUBE_N)])
    for _ in range(4):
        ztop = 0.25 * np.roll(ztop, 1) + 0.5 * ztop + 0.25 * np.roll(ztop, -1)
        zbas = 0.25 * np.roll(zbas, 1) + 0.5 * zbas + 0.25 * np.roll(zbas, -1)
    ztop -= 0.004
    zbas += 0.003
    u = (ztop[b] - S[:, 2]) / (ztop[b] - zbas[b])
    k = np.clip(np.round(u * (TUBE_K - 1)).astype(int), 0, TUBE_K - 1)
    Rg = np.full((TUBE_N, TUBE_K), np.nan)
    for i, kk, rr in zip(b, k, r):
        if np.isnan(Rg[i, kk]) or rr > Rg[i, kk]:
            Rg[i, kk] = rr
    for i in range(TUBE_N):                      # trous : interpolation le long de l'anneau vertical
        ligne = Rg[i]
        ok = ~np.isnan(ligne)
        Rg[i] = np.interp(np.arange(TUBE_K), np.flatnonzero(ok), ligne[ok])
    Rg = 0.25 * np.roll(Rg, 1, 0) + 0.5 * Rg + 0.25 * np.roll(Rg, -1, 0)
    bm = bmesh.new()
    vs = []
    for kk in range(TUBE_K):
        ligne = []
        for i in range(TUBE_N):
            a = -math.pi + (i + 0.5) / TUBE_N * 2 * math.pi
            zz = ztop[i] + (zbas[i] - ztop[i]) * kk / (TUBE_K - 1)
            ligne.append(bm.verts.new((Rg[i, kk] * math.cos(a), cyc + Rg[i, kk] * math.sin(a), zz)))
        vs.append(ligne)
    for kk in range(TUBE_K - 1):
        for i in range(TUBE_N):
            j = (i + 1) % TUBE_N
            bm.faces.new((vs[kk][i], vs[kk][j], vs[kk + 1][j], vs[kk + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    if sum(f.normal.dot(f.calc_center_median() - Vector((0, cyc, f.calc_center_median().z))) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for lp in f.loops:
            p = lp.vert.co
            lp[uv].uv = (math.atan2(p.y - cyc, p.x) * 0.3, p.z)
    me = bpy.data.meshes.new("JupeSim")
    bm.to_mesh(me)
    ob = bpy.data.objects.new("JupeSim", me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials["M_Robe2"])
    for p in me.polygons:
        p.use_smooth = True
    print(f"[robe2] tube de simulation : {len(me.vertices)} sommets, haut z {ztop.min():.3f}..{ztop.max():.3f}, ourlet z {zbas.min():.3f}..{zbas.max():.3f}")
    return ob, float(zbas.min()), float(zbas.max())


def exporte(objet, fichier):
    bpy.ops.object.select_all(action="DESELECT")
    objet.select_set(True)
    bpy.context.view_layer.objects.active = objet
    bpy.ops.export_scene.fbx(filepath=str(fichier), use_selection=True, object_types={"MESH"}, add_leaf_bones=False, mesh_smooth_type="FACE", path_mode="COPY", embed_textures=False)
    print("[robe2] export", fichier, len(objet.data.vertices), "sommets")


def texture_normales():
    for im in bpy.data.images:
        if im.size[0] and im.colorspace_settings.name == "Non-Color":
            px = np.array(im.pixels[:]).reshape(-1, 4)
            if abs(px[:, 2].mean() - 0.99) < 0.03 and abs(px[:, 0].mean() - 0.5) < 0.05:      # bleu dominant : la carte de normales (l'autre est l'ORM)
                im.filepath_raw = str(SORTIE / "T_Robe2_N.png")
                im.file_format = "PNG"
                im.save()
                print("[robe2] carte de normales :", im.name, tuple(im.size))
                return
    print("[robe2] carte de normales introuvable")


def vues(corps, obs):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 700, 1000
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "OBJECT"
    corps.color = (0.75, 0.55, 0.45, 1)
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o not in obs and o is not corps and "FaceMesh" not in o.name
            if "FaceMesh" in o.name:
                o.color = corps.color
    for o in obs:
        o.color = (0.18, 0.58, 0.65, 1)
    cam = bpy.data.cameras.new("c")
    cam.type = "ORTHO"
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co
    for suff, loc, rot in (("face", (0, -5, 0.85), (math.pi / 2, 0, 0)), ("cote", (5, 0, 0.85), (math.pi / 2, 0, math.pi / 2)), ("dos", (0, 5, 0.85), (math.pi / 2, 0, math.pi)),
                           ("tq", (3.5, -3.5, 1.6), (math.radians(80), 0, math.radians(45))), ("col", (0.0, -5, 1.38), (math.pi / 2, 0, 0)), ("coldos", (0.0, 5, 1.38), (math.pi / 2, 0, math.pi))):
        co.location, co.rotation_euler = loc, rot
        cam.ortho_scale = 0.5 if suff.startswith("col") else 1.9
        sc.render.filepath = str(SORTIE / f"robe2_{suff}.png")
        bpy.ops.render.render(write_still=True)


corps, pieces, X, zcw, cyc = main()
if ARRET < 9:
    vues(corps, list(pieces.values()))
    sys.exit(0)
texture_normales()
jupe_r = joint("JupeRendu", [pieces[n] for n in JUPE])
ceint = joint("Ceinture", [pieces[CEINTURE]])
decime(ceint, DECIM_CEINTURE)
bpy.ops.object.select_all(action="DESELECT")
jupe_r.select_set(True)
ceint.select_set(True)
bpy.context.view_layer.objects.active = jupe_r
bpy.ops.object.join()
jupe_s, hem_min, hem_max = tube(X, zcw, cyc)
haut_r = joint("HautRendu", [pieces[n] for n in HAUT])
haut_s = joint("HautSim", [pieces[n] for n in HAUT])
decime(haut_s, DECIM_HAUT_SIM)
for ob, f in ((jupe_r, "jupe_rendu.fbx"), (jupe_s, "jupe_sim.fbx"), (haut_r, "haut_rendu.fbx"), (haut_s, "haut_sim.fbx")):
    exporte(ob, SORTIE / f)
(SORTIE / "robe2_infos.json").write_text(json.dumps({
    "taille_z_cm": round(zcw * 100, 2), "cinematique_z_cm": round((zcw - BANDE_CINE) * 100, 2),
    "ourlet_z_cm": [round(hem_min * 100, 1), round(hem_max * 100, 1)], "centre_y_cm": round(cyc * 100, 2)}, indent=1), encoding="utf-8")
vues(corps, (jupe_r, haut_r))
