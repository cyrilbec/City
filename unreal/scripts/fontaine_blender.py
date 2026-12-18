"""Maillages de l'eau de la fontaine du square Jackson (voir docs/UNREAL.md, « Fontaine du square Jackson »).

    "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python-exit-code 1 -P unreal/scripts/fontaine_blender.py -- [dossier]

Écrit un FBX par pièce dans <dossier> (défaut out/vieux_carre/unreal/fontaine/), en mètres, z vers le haut, origine = centre de la fontaine au niveau du sol du jardin.
Les cotes sont celles de blender/square.py (`fountain`, échelle 0,885 ; vasques décalées de 0,07 m) : ne pas modifier ce fichier-là, il reconstruirait la ville.
Ce script ne dépend ni de la ville ni de `generate.py` : il ne touche à aucun .blend de out/.
Pièces : eau (surface du bassin et des trois vasques), fond (sol et paroi du bassin, sous l'eau), mouille (bande mouillée du rebord), nappes (trois rideaux
d'eau tombant des vasques), jet (colonne centrale et arcs retombants), ecume (anneaux d'écume là où l'eau tombe), goutte (quadrilatère support des gouttes et des embruns).
"""
import math
import sys
from pathlib import Path

import bpy
import bmesh

K = 0.885
TAU = 2 * math.pi
DOSSIER = Path(sys.argv[sys.argv.index("--") + 1]) if "--" in sys.argv and len(sys.argv) > sys.argv.index("--") + 1 else Path(__file__).resolve().parents[2] / "out" / "vieux_carre" / "unreal" / "fontaine"

# niveaux (m au-dessus du jardin) et rayons de l'eau
Z_BASSIN = 0.56 * K
Z_FOND = 0.10 * K
R_BASSIN = 2.03
VASQUES = [(.07 + 1.86 * K, (.445 - .03) * K), (.07 + 2.6 * K, (.285 - .03) * K), (.07 + 3.03 * K, (.185 - .03) * K)]        # (z, rayon de l'eau)
LEVRES = [(.46 * K, .07 + 1.87 * K), (.295 * K, .07 + 2.61 * K), (.195 * K, .07 + 3.04 * K)]                                   # (rayon, z) des lèvres d'où l'eau tombe
Z_BUSE = .07 + 3.28 * K


class Piece:
    def __init__(self, nom, matieres):
        self.nom, self.matieres = nom, matieres
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, pts, uvs, mat=0):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs)
        f.material_index = mat
        for lo, uv in zip(f.loops, uvs):
            lo[self.uv].uv = uv
        return f

    def grille(self, pt, nu, nv, mat=0, ferme=True, retourne=False):
        """Surface paramétrée : pt(i/nu, j/nv) -> (x, y, z) ; u = i/nu, v = j/nv."""
        for i in range(nu if ferme else nu):
            for j in range(nv):
                c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                if retourne:
                    c = c[::-1]
                self.face([pt(a / nu, b / nv) for a, b in c], [(a / nu, b / nv) for a, b in c], mat)

    def ecrit(self):
        me = bpy.data.meshes.new(self.nom)
        self.bm.normal_update()
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.matieres:
            mat = bpy.data.materials.get(m) or bpy.data.materials.new(m)
            me.materials.append(mat)
        ob = bpy.data.objects.new(self.nom, me)
        bpy.context.scene.collection.objects.link(ob)
        DOSSIER.mkdir(parents=True, exist_ok=True)
        for o in bpy.data.objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=str(DOSSIER / f"{self.nom}.fbx"), use_selection=True, global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                 object_types={"MESH"}, mesh_smooth_type="OFF", use_triangles=True, colors_type="LINEAR", add_leaf_bones=False, bake_anim=False,
                                 axis_forward="-Y", axis_up="Z", path_mode="STRIP", bake_space_transform=False)
        n = [sum(q.normal[i] for q in me.polygons) / max(1, len(me.polygons)) for i in range(3)]
        print("écrit", self.nom, len(me.polygons), "faces ; normale moyenne", tuple(round(v, 2) for v in n))


def disque(p, z, r, n=96, anneaux=3, r0=0.0, mat=0, bas=False):
    """Disque (ou anneau de r0 à r) à la hauteur z, dessus vers le haut ; UV planaires (0..1 sur le diamètre `2 * R_BASSIN`)."""
    def pt(u, v):
        a, rr = u * TAU, r0 + (r - r0) * v
        return (rr * math.cos(a), rr * math.sin(a), z)
    p.grille(pt, n, anneaux, mat, retourne=not bas)         # (u = angle, v = rayon : l'ordre direct donne une normale vers le bas)


def paroi(p, f_r, z0, z1, n=96, rangs=4, mat=0, vers_centre=True):
    """Cylindre ouvert (rayon variable f_r(z)) de z0 à z1, normales vers l'axe."""
    def pt(u, v):
        a, z = u * TAU, z0 + (z1 - z0) * v
        return (f_r(z) * math.cos(a), f_r(z) * math.sin(a), z)
    p.grille(pt, n, rangs, mat, retourne=vers_centre)       # (u = angle, v = hauteur : l'ordre direct donne une normale vers l'extérieur)


def r_paroi(z):
    return (2.28 + .02 * (z / K - .10) / .62) * K - .004


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    # 1. surfaces d'eau : bassin et trois vasques (un seul maillage, un seul matériau : le matériau lit sa distance au centre)
    p = Piece("SM_Fontaine_Eau", ["eau"])
    disque(p, Z_BASSIN, R_BASSIN, 128, 8)
    for z, r in VASQUES:
        disque(p, z, r, 64, 3)
    p.ecrit()
    # 2. fond du bassin et paroi sous l'eau (calcaire, reflets dansants), vasques : fond sous l'eau
    p = Piece("SM_Fontaine_Fond", ["fond"])
    disque(p, Z_FOND + .004, 2.016, 96, 6)
    paroi(p, r_paroi, Z_FOND + .004, Z_BASSIN + .002, 96, 6)
    p.ecrit()
    # 3. bande mouillée au-dessus de l'eau (le matériau l'estompe vers le haut)
    p = Piece("SM_Fontaine_Mouille", ["mouille"])
    paroi(p, lambda z: r_paroi(z) - .001, Z_BASSIN - .002, Z_BASSIN + .075, 96, 3)
    p.ecrit()
    # 4. nappes : rideaux d'eau tombant des lèvres (parabole : vitesse horizontale vh, chute libre) sur l'eau de la vasque en dessous
    cibles = [Z_BASSIN, VASQUES[0][0], VASQUES[1][0]]
    vh = [.30, .22, .12]
    p = Piece("SM_Fontaine_Nappes", ["nappe1", "nappe2", "nappe3"])
    for k, ((r0, z0), zc) in enumerate(zip(LEVRES, cibles)):
        T = math.sqrt((z0 - zc) / 4.9)

        def pt(u, v, r0=r0, z0=z0, T=T, vh=vh[k]):
            t = T * v
            r = r0 + vh * t + .004 * math.sin(v * 3.1416)
            a = u * TAU
            return (r * math.cos(a), r * math.sin(a), z0 - 4.9 * t * t)
        p.grille(pt, 96, 14, k)
        print("nappe", k + 1, "lèvre r =", round(r0, 3), "z =", round(z0, 3), "chute", round(z0 - zc, 3), "m en", round(T, 3), "s ; tombe en r =", round(r0 + vh[k] * T, 3))
    p.ecrit()
    # 5. jet central : colonne conique, puis arcs qui retombent dans la vasque supérieure (rubans croisés, deux plans par arc)
    p = Piece("SM_Fontaine_Jet", ["jet"])
    haut = .62

    def colonne(u, v):
        a, z = u * TAU, Z_BUSE + haut * v
        r = .004 + .004 * v + .003 * v * v
        return (r * math.cos(a), r * math.sin(a), z)
    p.grille(colonne, 10, 10, 0)
    narcs = 18
    for k in range(narcs):
        a = TAU * (k + (k % 2) * .37) / narcs
        h = .05 + .07 * ((k * 7) % 5) / 4                 # rayon où l'arc retombe : dans la vasque supérieure (eau de rayon 0,137 m)
        hk = haut * (.72 + .28 * ((k * 3) % 4) / 3)       # hauteur atteinte
        zf = VASQUES[2][0]
        vzk = math.sqrt(2 * 9.81 * hk)
        tb = (vzk + math.sqrt(vzk * vzk + 2 * 9.81 * (Z_BUSE - zf))) / 9.81     # temps pour retomber à la hauteur de l'eau
        vr = h / tb
        for plan in (0, 1):
            ca, sa = math.cos(a), math.sin(a)
            lat = (-sa, ca)
            w = .006

            def pt(u, v, ca=ca, sa=sa, lat=lat, w=w, plan=plan, vzk=vzk, tb=tb, vr=vr):
                t = tb * v
                r = vr * t
                z = Z_BUSE + vzk * t - 4.905 * t * t
                s = (u - .5) * 2 * w
                if plan == 0:
                    return (r * ca + lat[0] * s, r * sa + lat[1] * s, z)
                return (r * ca, r * sa, z + s)
            p.grille(pt, 1, 22, 0)
    p.ecrit()
    # 6. écume : anneaux sur l'eau, là où l'eau tombe
    p = Piece("SM_Fontaine_Ecume", ["ecume"])
    anneaux = [(Z_BASSIN, .36, .86), (VASQUES[0][0], .22, VASQUES[0][1]), (VASQUES[1][0], .12, VASQUES[1][1]), (VASQUES[2][0], .0, VASQUES[2][1])]
    for z, r0, r1 in anneaux:
        disque(p, z + .006, r1, 96, 3, r0=r0)
    p.ecrit()
    # 7. gouttes : un quadrilatère vertical de 6 m x 8 m (UV 0..1). Il ne sert que de support : les copies sont placées et orientées par le matériau
    #    (décalage des sommets) ; la grande taille donne à l'ensemble une boîte englobante qui couvre la fontaine, jet compris.
    p = Piece("SM_Fontaine_Goutte", ["goutte"])
    p.face([(-3, 0, 0), (3, 0, 0), (3, 0, 8), (-3, 0, 8)], [(0, 0), (1, 0), (1, 1), (0, 1)])
    p.ecrit()


main()
