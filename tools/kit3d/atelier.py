"""Atelier commun des modèles du jeu (dans Blender) : pièces pleines et fermées, matières, UV, collisions, export FBX + manifeste, contrôles, vignette.

Utilisé par les gabarits (gabarits.py, lancés par tools/modele.py) et par le kit venu de 3D Builds (kit_maison.py).
Mètres, z vers le haut. Une « pièce » est un solide fermé, avec sa matière, son fil (UV) et son groupe de casse.

    blender -b --factory-startup --python-exit-code 1 -P tools/kit3d/atelier.py -- fiche.json dossier_de_sortie
"""
import contextlib
import json
import math
import random
import sys
import traceback
import unicodedata
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path[:0] = [str(RACINE / "blender"), str(ICI)]

import materials                      # noqa: E402  (matières du projet : la classe N)
import gabarits                       # noqa: E402
import prises                         # noqa: E402
from matieres import MATIERES         # noqa: E402

DOSSIERS_TEX = [RACINE / "assets" / a for a in ("textures", "montagne/textures", "bayou/textures")]
SANS_ASSETS = "--sans-assets" in sys.argv


def dossier_tex(nom):
    if SANS_ASSETS or not nom:
        return None
    return next((d / nom for d in DOSSIERS_TEX if (d / nom / "diff.jpg").exists()), None)


# ------------------------------------------------------------------ matières
def _image(n, chemin, donnees, vec):
    im = bpy.data.images.load(str(chemin), check_existing=True)
    if donnees:
        im.colorspace_settings.name = "Non-Color"
    t = n.new("ShaderNodeTexImage", image=im)
    n.set(t.inputs["Vector"], vec)
    return t.outputs["Color"]


def _moyenne(chemin):
    im = bpy.data.images.load(str(chemin), check_existing=True).copy()
    im.scale(64, 64)
    px = np.array(im.pixels[:]).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(im)
    return tuple(np.where(px <= .04045, px / 12.92, ((px + .055) / 1.055) ** 2.4).mean(0))


def _photo(n, d, tuile, tourne, teinte):
    """Couleur (ramenée à `teinte`, grain de la photo gardé), rugosité et normale d'un dossier de texture."""
    m = n.new("ShaderNodeMapping")
    n.set(m.inputs["Vector"], n.uv())
    m.inputs["Scale"].default_value = (1 / tuile,) * 3
    m.inputs["Rotation"].default_value = (0, 0, math.pi / 2 if tourne else 0)
    v = m.outputs[0]
    g = n.new("ShaderNodeMix", data_type="RGBA", blend_type="DIVIDE")
    g.inputs[0].default_value = 1
    n.set(g.inputs[6], _image(n, d / "diff.jpg", False, v))
    n.set(g.inputs[7], _moyenne(d / "diff.jpg"))
    col = n.mul(g.outputs[2], teinte)
    if (d / "arm.jpg").exists():
        rug = n.sep(_image(n, d / "arm.jpg", True, v), 1)
    else:
        rug = n.sep(_image(n, d / "rough.jpg", True, v), 0)
    nm = n.new("ShaderNodeNormalMap", uv_map="UVMap")
    if (d / "nor.jpg").exists():
        n.set(nm.inputs["Color"], _image(n, d / "nor.jpg", True, v))
    else:                                                       # carte DirectX : vert retourné
        c = _image(n, d / "nor_dx.jpg", True, v)
        r = n.new("ShaderNodeCombineColor")
        sp = n.new("ShaderNodeSeparateColor")
        n.set(sp.inputs[0], c)
        n.set(r.inputs[0], sp.outputs[0]); n.set(r.inputs[1], n.math("SUBTRACT", 1., sp.outputs[1])); n.set(r.inputs[2], sp.outputs[2])
        n.set(nm.inputs["Color"], r.outputs[0])
    return col, rug, nm.outputs[0]


def _tole_onde(n, q):
    """Tôle ondulée galvanisée et rouillée. UV « plan » posé par le gabarit : u en travers des ondes (crête à u = 0),
    v le long de la pente depuis l'égout ; creux sales, coulures, têtes de clous aux recouvrements."""
    uv, pos, piece = n.uv(), n.pos(), n.attr("Col")
    u, v = n.sep(uv, 0), n.sep(uv, 1)
    crete = n.math("COSINE", n.math("MULTIPLY", u, 2 * math.pi / q["pas"]))
    zinc = n.mix(n.noise(pos, 9, 5, .65), tuple(q["teinte"]), tuple(c * 1.55 for c in q["teinte"]))
    zinc = n.mix(n.ramp(n.noise(pos, .9, 5, .6), .42, .62), zinc, tuple(c * .62 for c in q["teinte"]))
    rouille = n.mix(n.ramp(n.noise(pos, 7, 6, .7), .35, .65), (.20, .072, .022), (.060, .027, .014))
    taches = n.math("ADD", n.noise(pos, 1.25, 8, .68), n.math("MULTIPLY", n.noise(pos, 8, 4), .22))
    coulures = n.noise(n.scale(uv, (16, .55, 1)), 1.0, 4, .6)
    seuil = q["rouille"]
    quantite = n.math("MAXIMUM", n.ramp(taches, seuil, seuil + .10), n.math("MULTIPLY", n.ramp(coulures, seuil - .06, seuil + .10), .75))
    quantite = n.math("MAXIMUM", quantite, n.math("MULTIPLY", n.ramp(v, .35, .0), .8))          # bas des tôles
    clou = n.math("MULTIPLY", n.ramp(n.math("ABSOLUTE", n.math("SUBTRACT", n.math("FRACT", n.math("DIVIDE", v, .72)), .5)), .030, .012), n.ramp(crete, .72, .92))
    sous = n.math("MULTIPLY", n.ramp(n.math("FRACT", n.math("SUBTRACT", n.math("DIVIDE", v, .72), .5)), .72, .98), n.ramp(crete, .55, .95))
    quantite = n.math("MAXIMUM", quantite, n.math("MAXIMUM", clou, n.math("MULTIPLY", sous, n.ramp(n.noise(pos, 3, 3), .45, .65))))
    couleur = n.mix(quantite, zinc, rouille)
    couleur = n.mul(couleur, n.mix(n.ramp(crete, -1.0, 1.0), (.46, .45, .44), (1.28, 1.28, 1.28)))     # ondes lisibles de loin
    couleur = n.mul(couleur, n.mix(n.ramp(n.noise(n.scale(uv, (2.2, 6, 1)), 1.0, 3), .40, .65), (1.0,) * 3, (.80, .78, .75)))
    couleur = n.mul(couleur, piece)
    rug = n.math("ADD", .40, n.math("MULTIPLY", quantite, .45))
    n.out(couleur, rug, None, Metallic=n.math("SUBTRACT", .65, n.math("MULTIPLY", quantite, .58)))
    return n.m


def nom_matiere(mat, salissure=None):
    return f"mk_{mat}_{salissure}" if salissure else f"mk_{mat}"


def _usure_vernis(n, couleur, rug, q, pos, arete, normale_z):
    """Tôle peinte passée : mate, délavée sur le dessus, griffée, écaillée aux arêtes jusqu'à la rouille, poussiéreuse."""
    base = tuple(q["peinture"])
    passe = tuple(min(1.0, c * 1.5 + .020) for c in base)
    delave = n.math("MULTIPLY", n.ramp(n.noise(pos, 1.7, 6, .65), .30, .80), n.ramp(normale_z, -.3, .9, .15, .65))
    couleur = n.mix(delave, base, n.mix(.5, base, passe))
    couleur = n.mul(couleur, n.mix(n.noise(pos, 24, 4, .6), (.90,) * 3, (1.10,) * 3))
    griffe = n.ramp(n.noise(n.scale(pos, (3, 3, 45)), 6.0, 5, .7), .66, .72)
    couleur = n.mix(n.math("MULTIPLY", griffe, .35), couleur, (.16, .14, .115))
    rug = n.math("ADD", .34, n.math("MULTIPLY", n.noise(pos, 3.0, 6, .7), .42))
    grain = n.noise(pos, 38, 5, .65)
    bord = n.math("MULTIPLY", arete, n.ramp(n.math("ADD", grain, n.math("MULTIPLY", n.noise(pos, 6, 4), .5)), .74, .82))
    eclat = n.ramp(n.math("ADD", n.math("MULTIPLY", n.noise(pos, 5.5, 6, .65), .7), n.math("MULTIPLY", grain, .35)), .665, .690)
    rouille = n.mix(n.noise(pos, 60, 4), (.14, .052, .016), (.045, .022, .012))
    use = n.math("MAXIMUM", bord, eclat)
    couleur = n.mix(use, couleur, rouille)
    rug = n.math("ADD", rug, n.math("MULTIPLY", use, .3))
    return couleur, rug, use


def _poussiere_et_boue(n, couleur, rug, sal, pos, obj_z, normale_z):
    """Variante salie : « route » (boue jusqu'à mi-hauteur, poussière dessus) ou « eau » (ligne de flottaison, vase)."""
    if isinstance(rug, float):
        rug = (rug,) * 3
    fin = n.noise(pos, 26, 6, .7)
    gros = n.noise(pos, 3.6, 5, .6)
    if sal == "route":
        # voile fin qui monte du bas, un peu sur les dessus ; pas de grandes taches
        grain = n.ramp(fin, .30, .72, .55, 1.0)
        haut = n.math("MULTIPLY", n.ramp(normale_z, .55, .98), .22)
        voile = n.math("ADD", n.math("MULTIPLY", n.ramp(obj_z, 1.40, .30), .32), .03)
        poussiere = n.math("MULTIPLY", n.math("ADD", voile, haut), n.math("MULTIPLY", grain, n.ramp(gros, .25, .75, .7, 1.15)))
        couleur = n.mix(poussiere, couleur, (.215, .170, .108))
        rug = n.mix(poussiere, rug, (.93,) * 3)
        # boue : éclaboussures serrées sous 70 cm, croûte tout en bas, coulures
        bas = n.ramp(obj_z, .78, .14)
        gicle = n.math("ADD", n.math("MULTIPLY", n.noise(pos, 55, 4, .6), .55), n.math("MULTIPLY", n.noise(pos, 13, 5, .65), .45))
        boue = n.ramp(n.math("ADD", gicle, n.math("MULTIPLY", bas, .22)), .665, .70)
        boue = n.math("MULTIPLY", boue, n.ramp(obj_z, .90, .60))
        coule = n.ramp(n.noise(n.scale(pos, (38, 38, 2.2)), 1.0, 3), .60, .68)
        boue = n.math("MAXIMUM", boue, n.math("MULTIPLY", coule, n.math("MULTIPLY", bas, .55)))
        teinte = n.mix(n.noise(pos, 17, 5), (.165, .118, .066), (.075, .053, .030))
    else:
        bas = n.ramp(obj_z, .17, .13)
        v = n.math("ADD", n.math("MULTIPLY", fin, .5), n.math("MULTIPLY", gros, .5))
        boue = n.math("MAXIMUM", n.math("MULTIPLY", bas, n.ramp(v, .30, .62)), n.ramp(n.math("ADD", v, n.math("MULTIPLY", n.ramp(obj_z, .34, .1), .2)), .70, .75))
        teinte = n.mix(n.noise(pos, 11, 5), (.050, .062, .026), (.085, .064, .036))
    couleur = n.mix(n.math("MULTIPLY", boue, .94), couleur, teinte)
    rug = n.mix(boue, rug, (.97,) * 3)
    return couleur, rug, boue


def matiere(mat, salissure=None):
    nom = nom_matiere(mat, salissure)
    if bpy.data.materials.get(nom):
        return bpy.data.materials[nom]
    q = MATIERES[mat]
    n = materials.N(nom)
    if q["genre"] == "onde":
        return _tole_onde(n, q)
    teinte = tuple(q["teinte"])
    obj = n.new("ShaderNodeTexCoord").outputs["Object"]
    pos = n.pos()
    piece = n.attr("Col")
    d = dossier_tex(q.get("tex"))
    if d:
        col, rug, normale = _photo(n, d, q["tuile"], q.get("tourne", False), teinte)
        rug = n.math("MULTIPLY", rug, q.get("rug", 1.0))
    else:                                                       # repli sans assets/ : grain calculé, étiré dans le fil
        uv = n.uv()
        etire = (30, 2.2, 1) if q["genre"] == "bois" else (9, 9, 1)
        grain = n.noise(n.scale(uv, etire), 1.0, 6, .7)
        clair, fonce = (1.35, 1.33, 1.3), (.62, .6, .58)
        if q["genre"] == "ceramique":            # émail ou terre : nuage dans l'espace (les UV par face font un damier)
            grain = n.noise(pos, 7.0, 6, .65)
            clair, fonce = (1.14, 1.13, 1.12), (.86, .85, .83)
        col = n.mul(teinte, n.mix(n.ramp(grain, .3, .7), fonce, clair))
        rug = q.get("rugosite", .8)
        normale = n.bump(grain, .35, .004)
    genre = q["genre"]
    att = n.new("ShaderNodeAttribute", attribute_name="Col")
    arete = att.outputs["Alpha"]                                   # 1 sur les chanfreins : là où la peinture part
    geo = n.new("ShaderNodeNewGeometry")
    normale_z = n.sep(geo.outputs["True Normal"], 2)
    obj_z = n.sep(obj, 2)
    relief = None
    if genre == "peint":
        # peinture sur bois : passée, écaillée par plaques et aux arêtes jusqu'au bois
        base = tuple(q["peinture"])
        p = n.scale(pos, (1, 1, .55))
        besoin = n.math("ADD", n.math("MULTIPLY", n.noise(p, 3.4, 6, .62), .75), n.math("MULTIPLY", n.noise(pos, 34, 4, .6), .28))
        besoin = n.math("ADD", besoin, n.math("MULTIPLY", arete, .085))
        ecaille = n.ramp(besoin, .66, .685)
        lave = n.mix(n.ramp(n.noise(n.scale(pos, (1, 1, .35)), 2.0, 5, .65), .42, .72, 0, .5), base, n.mul(base, (.66, .63, .57)))
        lave = n.mix(n.ramp(n.noise(n.scale(pos, (9, 9, .5)), 3.0, 3), .5, .75, 0, .22), lave, n.mul(col, (1.6, 1.6, 1.6)))
        couleur = n.mix(ecaille, lave, col)
        rug = n.math("ADD", n.math("MULTIPLY", ecaille, .35), q.get("rugosite", .5))
        relief = n.math("MULTIPLY", ecaille, -1.)
    elif genre == "email":
        couleur, rug, use = _usure_vernis(n, col, q.get("rugosite", .4), q, pos, arete, normale_z)
        relief = n.math("MULTIPLY", use, -1.)
    elif genre == "cuir":
        v = n.new("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
        n.set(v.inputs["Vector"], n.mix(.012, pos, n.noise(pos, 22, 4)))
        v.inputs["Scale"].default_value = 55
        fente = n.math("MULTIPLY", n.ramp(v.outputs["Distance"], .06, .0), n.ramp(n.noise(pos, 7, 5), .40, .62))
        couleur = n.mix(n.ramp(n.noise(pos, 5.0, 6, .65), .38, .70), col, n.mul(col, (1.9, 1.6, 1.35)))
        couleur = n.mix(fente, couleur, (.20, .125, .065))
        rug = n.math("ADD", q.get("rugosite", .5), n.math("MULTIPLY", n.noise(pos, 9, 4), .2))
        relief = n.math("ADD", n.math("MULTIPLY", fente, -1.), n.math("MULTIPLY", n.noise(pos, 130, 3), .25))
    else:
        couleur = col
        if genre == "metal":
            couleur = n.mix(n.math("MULTIPLY", arete, n.ramp(n.noise(pos, 20, 4), .45, .65)), couleur, n.mul(couleur, (2.2, 2.0, 1.8)))
            if q.get("tex") == "green_metal_rust":                  # fer forgé : taches de rouille vive et piqûres
                force = 1.0 if q["solidite"] < 7.5 else .45
                tache = n.math("MULTIPLY", n.ramp(n.noise(pos, 26, 6, .68), .50, .64), force)
                couleur = n.mix(tache, couleur, (.17, .058, .018))
                pique = n.ramp(n.noise(pos, 85, 3), .56, .70)
                couleur = n.mix(n.math("MULTIPLY", pique, .75), couleur, (.022, .012, .008))
                rug = n.math("ADD", rug, n.math("MULTIPLY", tache, .18))
    if relief is not None:
        b = n.new("ShaderNodeBump")
        n.set(b.inputs["Height"], relief)
        b.inputs["Distance"].default_value = .0018
        b.inputs["Strength"].default_value = .7
        if d and genre in ("peint", "cuir"):
            n.set(b.inputs["Normal"], normale)
        normale = b.outputs[0]
    couleur = n.mul(couleur, piece)
    if genre not in ("verre", "sombre"):
        # salissure au pied de l'objet et larges nuances
        if salissure:
            couleur, rug, boue = _poussiere_et_boue(n, couleur, rug, salissure, pos, obj_z, normale_z)
            b = n.new("ShaderNodeBump")
            n.set(b.inputs["Height"], n.math("MULTIPLY", boue, n.noise(pos, 45, 5, .7)))
            b.inputs["Distance"].default_value = .006
            n.set(b.inputs["Normal"], normale)
            normale = b.outputs[0]
        else:
            pied = n.math("MULTIPLY", n.ramp(obj_z, .55, .02), n.ramp(n.noise(pos, 4.0, 5), .35, .65))
            couleur = n.mix(n.math("MULTIPLY", pied, q.get("boue", .55)), couleur, (.09, .075, .052))
        couleur = n.mix(n.ramp(n.noise(pos, 1.3, 5, .6), .5, .75, 0, .35), couleur, n.mul(couleur, (.55, .53, .5)))
    n.out(couleur, rug, normale, Metallic=q.get("metal", 0.0))
    if genre == "verre":
        fr, gl, tr, mx = (n.new(t) for t in ("ShaderNodeFresnel", "ShaderNodeBsdfGlossy", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader"))
        fr.inputs["IOR"].default_value = 1.45
        gl.inputs["Roughness"].default_value = .03
        tr.inputs[0].default_value = (*q.get("filtre", (.95, .97, .96)), 1)
        n.set(gl.inputs["Normal"], n.bump(n.noise(pos, 2.5, 2), .10, .02))
        n.set(mx.inputs[0], n.math("MINIMUM", .5, n.math("MULTIPLY", fr.outputs[0], .9)))
        n.nt.links.new(tr.outputs[0], mx.inputs[1])
        n.nt.links.new(gl.outputs[0], mx.inputs[2])
        voile = n.new("ShaderNodeBsdfDiffuse")                     # pellicule de poussière, plus épaisse par plaques
        voile.inputs[0].default_value = (.30, .25, .17, 1)
        mv = n.new("ShaderNodeMixShader")
        n.set(mv.inputs[0], n.math("MULTIPLY", n.ramp(n.noise(pos, 3.0, 6, .65), .35, .80, .015, .07), n.ramp(n.noise(pos, 90, 2), .35, .65, .6, 1.4)))
        n.nt.links.new(mx.outputs[0], mv.inputs[1])
        n.nt.links.new(voile.outputs[0], mv.inputs[2])
        n.nt.links.new(mv.outputs[0], next(x for x in n.nt.nodes if x.type == "OUTPUT_MATERIAL").inputs["Surface"])
        n.m.surface_render_method = "BLENDED"
    return n.m


# ------------------------------------------------------------------ pièces
def _rot(angles):
    return Matrix.Rotation(angles[2], 3, "Z") @ Matrix.Rotation(angles[1], 3, "Y") @ Matrix.Rotation(angles[0], 3, "X")


class Piece:
    def __init__(self, V, F, mat, fil, teinte, biseau, lisse, groupe, casse, uv):
        self.V, self.F, self.mat, self.fil = [Vector(v) for v in V], [list(f) for f in F], mat, Vector(fil).normalized()
        self.teinte, self.biseau, self.lisse, self.groupe, self.casse, self.uv = teinte, biseau, lisse, groupe, casse, uv

    def bornes(self):
        a = np.array([tuple(v) for v in self.V])
        return a.min(0), a.max(0)


class Modele:
    """Un objet : ses pièces, ses collisions. Les primitives rendent la pièce créée."""

    def __init__(self, nom, graine=1, pivot="sol"):
        self.nom, self.pivot = nom, pivot
        self.r = random.Random(graine)
        self.pieces, self.colliders = [], []
        self.n_groupe = 0
        self.salissure, self.courant = None, None

    @contextlib.contextmanager
    def ensemble(self, nom):
        """Les pièces créées dans ce bloc forment un seul morceau à la casse."""
        avant, self.courant = self.courant, nom
        try:
            yield
        finally:
            self.courant = avant

    # -------- primitives
    def loft(self, sections, mat, boucle=False, **kw):
        """Solide passant par des sections successives (contours fermés de même nombre de points) ; boucle : la dernière rejoint la première."""
        n, k = len(sections[0]), len(sections)
        V = [p for sec in sections for p in sec]
        F = []
        for s in range(k if boucle else k - 1):
            a, b = s * n, ((s + 1) % k) * n
            F += [[a + i, a + (i + 1) % n, b + (i + 1) % n, b + i] for i in range(n)]
        if not boucle:
            F += [list(range(n))[::-1], [(k - 1) * n + i for i in range(n)]]
        kw.setdefault("fil", (0, 1, 0))
        return self.piece(V, F, mat, **kw)

    def anneau(self, exterieur, interieur, y0, y1, mat, **kw):
        """Cadre plein entre deux contours (x, z) de même nombre de points, de y0 à y1."""
        sections = [[(a, y0, b), (a, y1, b), (c, y1, d), (c, y0, d)] for (a, b), (c, d) in zip(exterieur, interieur)]
        kw.setdefault("fil", (0, 0, 1))
        return self.loft(sections, mat, boucle=True, **kw)

    def balayage(self, chemin, section, x, mat, **kw):
        """Tôle cintrée : chemin [(y, z)], section [(u en x, v selon la normale au chemin)] ou fonction(t) qui la rend."""
        sections = []
        for i, (y, z) in enumerate(chemin):
            a, b = chemin[max(i - 1, 0)], chemin[min(i + 1, len(chemin) - 1)]
            ty, tz = b[0] - a[0], b[1] - a[1]
            k = math.hypot(ty, tz) or 1.0
            ny, nz = -tz / k, ty / k                       # normale : à gauche du sens de parcours
            sec = section(i / (len(chemin) - 1)) if callable(section) else section
            sections.append([(x + u, y + ny * v, z + nz * v) for u, v in sec])
        return self.loft(sections, mat, **kw)

    def rivet(self, p, normale, mat="fer", r=0.007):
        p, n = Vector(p), Vector(normale).normalized()
        self.tube([p - n * 0.001, p + n * r * 0.55, p + n * r * 0.8], r, mat, 7, r1=r * 0.45, casse=False, var=0.05)

    def cabosse(self, debut, amplitude=0.004, echelle=7.0):
        """Bosses et gondolages : déplace les sommets (même point, même déplacement) des pièces créées depuis `debut`.
        Ondulations tirées de la graine de la fiche (le bruit de `mathutils.noise` change d'un lancement de Blender à l'autre)."""
        ondes = [[(Vector((self.r.uniform(-1, 1), self.r.uniform(-1, 1), self.r.uniform(-1, 1))).normalized() * echelle * self.r.uniform(2.0, 6.0),
                   self.r.uniform(0, 2 * math.pi)) for _ in range(3)] for _ in range(3)]

        def deplacement(v):
            return Vector([sum(math.sin(k.dot(v) + ph) for k, ph in axe) / 2.2 for axe in ondes]) * amplitude
        for p in self.pieces[debut:]:
            p.V = [v + deplacement(v) for v in p.V]

    def piece(self, V, F, mat, fil=(0, 0, 1), var=0.14, biseau=None, lisse=False, groupe=None, casse=True, uv=None, intact=True):
        q = MATIERES[mat]
        k = 1 + self.r.uniform(-var, var)
        teinte = (k * (1 + self.r.uniform(-.03, .03)), k, k * (1 + self.r.uniform(-.04, .02)))
        if groupe is None:
            groupe = self.courant
        if groupe is None:
            self.n_groupe += 1
            groupe = f"p{self.n_groupe}"
        p = Piece(V, F, mat, fil, teinte, q.get("biseau", 0.0) if biseau is None else biseau, lisse, groupe, casse, uv)
        p.intact = intact                      # False : n'existe que dans les morceaux (éclats)
        p.salissure = self.salissure
        self.pieces.append(p)
        return p

    def prisme(self, profil, a, b, plan, mat, **kw):
        """Extrude un contour (liste de points 2D) de a à b. plan « xz » : contour (x, z), extrudé en y ; « yz » : (y, z) en x ; « xy » : (x, y) en z."""
        n = len(profil)
        axe = {"yz": 0, "xz": 1, "xy": 2}[plan]
        V = []
        for t in (a, b):
            for p, q in profil:
                v = [0.0, 0.0, 0.0]
                v[axe] = t
                i, j = [k for k in (0, 1, 2) if k != axe]
                v[i], v[j] = p, q
                V.append(v)
        F = [list(range(n))[::-1], [n + i for i in range(n)]]
        F += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        if "fil" not in kw:
            d = [abs(b - a)] + [max(c) - min(c) for c in zip(*profil)]
            i, j = [k for k in (0, 1, 2) if k != axe]
            f = [0, 0, 0]
            f[(axe, i, j)[d.index(max(d))]] = 1
            kw["fil"] = f
        return self.piece(V, F, mat, **kw)

    def boite(self, x0, x1, y0, y1, z0, z1, mat, rot=None, centre=None, **kw):
        V = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        F = [[0, 2, 3, 1], [4, 5, 7, 6], [0, 1, 5, 4], [2, 6, 7, 3], [0, 4, 6, 2], [1, 3, 7, 5]]
        d = (x1 - x0, y1 - y0, z1 - z0)
        fil = kw.pop("fil", None) or [1 if k == d.index(max(d)) else 0 for k in range(3)]
        if rot:
            c = Vector(centre) if centre else Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
            R = _rot(rot)
            V = [c + R @ (Vector(v) - c) for v in V]
            fil = R @ Vector(fil)
        return self.piece(V, F, mat, fil=fil, **kw)

    def planche(self, p0, p1, large, epais, mat, dehors=(0, -1, 0), jeu=1.0, segments=3, coupe=0.004, **kw):
        """Planche de p0 à p1 (axe médian) : large dans le plan du mur, épaisse vers `dehors` ; bords un peu gauches, bouts de biais."""
        p0, p1 = Vector(p0), Vector(p1)
        axe = p1 - p0
        L = axe.length
        a = axe / L
        d = Vector(dehors)
        d = (d - a * d.dot(a)).normalized()
        w = a.cross(d).normalized()
        V = []
        for s in range(segments + 1):
            t = s / segments
            dw, dd = (self.r.uniform(-.0025, .0025) * jeu, self.r.uniform(-.002, .002) * jeu) if 0 < s < segments else (0, 0)
            larg = large / 2 * (1 + self.r.uniform(-.015, .015) * jeu)
            for sw, sd in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                biais = sw * self.r.uniform(-coupe, coupe) * jeu if s in (0, segments) else 0
                V.append(p0 + a * (L * t + biais) + w * (sw * larg + dw) + d * (sd * epais / 2 + dd))
        F = [[0, 1, 2, 3], [segments * 4 + k for k in (3, 2, 1, 0)]]
        for s in range(segments):
            for k in range(4):
                i, j = s * 4 + k, s * 4 + (k + 1) % 4
                F.append([i, i + 4, j + 4, j])
        return self.piece(V, F, mat, fil=a, **kw)

    def tour(self, profil, n, mat, centre=(0, 0, 0), a0=0.0, a1=2 * math.pi, axe="z", **kw):
        """Fait tourner un contour fermé [(rayon, hauteur)] ; entre a0 et a1 (secteur fermé par deux bouts) ou le tour complet. Rayon 0 autorisé."""
        complet = a1 - a0 >= 2 * math.pi - 1e-6
        k = n if complet else n + 1
        m = len(profil)
        V, idx = [], {}
        c = Vector(centre)
        for s in range(k):
            t = a0 + (a1 - a0) * s / n
            for i, (r, h) in enumerate(profil):
                if r < 1e-6 and s:
                    idx[s, i] = idx[0, i]
                    continue
                v = Vector((r * math.cos(t), r * math.sin(t), h))
                if axe == "x":
                    v = Vector((v.z, v.x, v.y))
                elif axe == "y":
                    v = Vector((v.y, v.z, v.x))
                idx[s, i] = len(V)
                V.append(c + v)
        F = []
        for s in range(n):
            s1 = (s + 1) % k
            for i in range(m):
                j = (i + 1) % m
                q = [idx[s, i], idx[s1, i], idx[s1, j], idx[s, j]]
                f = [v for h, v in enumerate(q) if v != q[h - 1]]
                if len(f) >= 3:
                    F.append(f)
        if not complet:
            F += [[idx[0, i] for i in range(m)][::-1], [idx[n, i] for i in range(m)]]
        kw.setdefault("fil", {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axe])
        return self.piece(V, F, mat, **kw)

    def cylindre(self, p0, p1, r, mat, n=16, r1=None, **kw):
        return self.tube([p0, p1], r, mat, n, r1=r1, **kw)

    def tube(self, points, r, mat, n=10, r1=None, **kw):
        P = [Vector(p) for p in points]
        V, F = [], []
        ref = Vector((0, 0, 1))
        a = None
        for i, p in enumerate(P):
            t = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
            if a is None:
                a = t.cross(ref if abs(t.z) < .9 else Vector((1, 0, 0))).normalized()
            else:
                a = (a - t * a.dot(t)).normalized()
            b = t.cross(a)
            k = r if r1 is None else r + (r1 - r) * i / (len(P) - 1)
            V += [p + (a * math.cos(q) + b * math.sin(q)) * k for q in (2 * math.pi * (j + .5) / n for j in range(n))]
        for i in range(len(P) - 1):
            for j in range(n):
                u, v = i * n + j, i * n + (j + 1) % n
                F.append([u, v, v + n, u + n])
        F += [list(range(n))[::-1], [(len(P) - 1) * n + j for j in range(n)]]
        kw.setdefault("fil", P[-1] - P[0] if (P[-1] - P[0]).length > 1e-6 else Vector((0, 0, 1)))
        kw.setdefault("lisse", True)
        return self.piece(V, F, mat, **kw)

    def pierre(self, centre, demi, mat, cap=0.0, bosse=0.12, **kw):
        """Une pierre brute : cube subdivisé, arrondi et bosselé."""
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=2.0)
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
        bm.verts.ensure_lookup_table()
        off = Vector((self.r.uniform(0, 50), self.r.uniform(0, 50), self.r.uniform(0, 50)))
        R = Matrix.Rotation(cap, 3, "Z")
        V = []
        for v in bm.verts:
            u = Vector([math.copysign(abs(c) ** 1.0, c) for c in v.co])
            s = u.normalized()
            u = u.lerp(s * 1.45, .28)
            u *= 1 + noise.noise(u * 1.3 + off) * bosse * 2
            V.append(Vector(centre) + R @ Vector((u.x * demi[0], u.y * demi[1], u.z * demi[2])))
        F = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        kw.setdefault("lisse", True)
        return self.piece(V, F, mat, fil=R @ Vector((1, 0, 0)), **kw)

    def texte(self, chaine, centre, hauteur, mat, largeur_max=None, epais=0.008, serif=True, **kw):
        """Lettres en relief, lisibles depuis -y, centrées sur `centre` (face arrière des lettres)."""
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body, cu.size, cu.extrude = chaine, hauteur / 0.7, epais / 2
        cu.align_x, cu.align_y, cu.resolution_u = "CENTER", "CENTER", 3
        for f in (("C:/Windows/Fonts/georgiab.ttf" if serif else "C:/Windows/Fonts/arialbd.ttf"),):
            if Path(f).exists():
                cu.font = bpy.data.fonts.load(f, check_existing=True)
        o = bpy.data.objects.new("txt", cu)
        bpy.context.scene.collection.objects.link(o)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        larg = max(v.co.x for v in bm.verts) - min(v.co.x for v in bm.verts)
        k = min(1.0, largeur_max / larg) if largeur_max else 1.0
        M = Matrix.Translation(Vector(centre) + Vector((0, -epais / 2, 0))) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Diagonal((k, k, 1, 1))
        # la conversion de la police ne rend pas toujours faces et sommets dans le même ordre : tout est trié
        cle = lambda v: (round(v.co.x, 5), round(v.co.y, 5), round(v.co.z, 5))
        vus, lettres = set(), []
        for depart in sorted(bm.verts, key=cle):     # un solide par lettre (ou par point, accent)
            if depart in vus:
                continue
            pile, groupe = [depart], []
            vus.add(depart)
            while pile:
                v = pile.pop()
                groupe.append(v)
                for e in v.link_edges:
                    w = e.other_vert(v)
                    if w not in vus:
                        vus.add(w)
                        pile.append(w)
            lettres.append(sorted(groupe, key=cle))
        for groupe in lettres:
            ids = {v: i for i, v in enumerate(groupe)}
            faces = []
            for f in {f for v in groupe for f in v.link_faces}:
                L = [ids[v] for v in f.verts]
                k = L.index(min(L))
                faces.append(L[k:] + L[:k])
            self.piece([M @ v.co for v in groupe], sorted(faces), mat, biseau=0.0, casse=False, **kw)
        bm.free()
        bpy.data.meshes.remove(me)
        bpy.data.objects.remove(o)
        bpy.data.curves.remove(cu)

    # -------- transformation d'un ensemble
    def depuis(self):
        return len(self.pieces)

    def transforme(self, debut, M):
        """Applique la matrice 4x4 aux pièces créées depuis `debut`."""
        R = M.to_3x3()
        retourne = R.determinant() < 0
        for p in self.pieces[debut:]:
            p.V = [M @ v for v in p.V]
            p.fil = (R @ p.fil).normalized()
            if isinstance(p.uv, tuple):
                p.uv = ((R @ p.uv[0]).normalized(), (R @ p.uv[1]).normalized(), M @ p.uv[2])
            if retourne:
                p.F = [f[::-1] for f in p.F]

    # -------- collisions (convexes)
    def collision(self, x0, x1, y0, y1, z0, z1):
        self.colliders.append([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])

    def collision_points(self, pts):
        self.colliders.append([tuple(p) for p in pts])

    def bornes(self):
        a = np.array([tuple(v) for p in self.pieces for v in p.V])
        return a.min(0), a.max(0)


# ------------------------------------------------------------------ du modèle au maillage
def _taille(p):
    """Solide fermé, orienté vers le dehors, arêtes vives biseautées : rend (V, F, défauts)."""
    bm = bmesh.new()
    V = [bm.verts.new(v) for v in p.V]
    for f in p.F:
        try:
            bm.faces.new([V[i] for i in f])
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    defauts = []
    ouvertes = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    if ouvertes:
        defauts.append(f"{ouvertes} arêtes ouvertes ou partagées par plus de deux faces")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    vol = bm.calc_volume(signed=True)
    if vol < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        vol = -vol
    if vol < 1e-9:
        defauts.append("volume nul")
    chanfreins = set()
    if p.biseau > 0 and not ouvertes:
        vives = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50)]
        lo, hi = p.bornes()
        mince = sorted(hi - lo)[0]
        w = min(p.biseau, max(mince, 0.004) * 0.22)
        chanfreins = set(bmesh.ops.bevel(bm, geom=vives, offset=w, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)["faces"])
    bmesh.ops.dissolve_degenerate(bm, dist=2e-5, edges=bm.edges[:])
    bm.verts.index_update()
    bm.normal_update()
    Vs = [v.co.copy() for v in bm.verts]
    Fs = [([v.index for v in f.verts], f.normal.copy(), 1.0 if f in chanfreins else 0.0) for f in bm.faces]
    bm.free()
    return Vs, Fs, vol, defauts


def _uv(p, co, n, decale):
    g = p.fil
    if isinstance(p.uv, tuple):                            # (axe u, axe v, origine) : motif continu d'une pièce à l'autre
        ua, va, o = p.uv
        w = ua.cross(va)
        if abs(n.dot(ua)) > 0.8:
            return [((c - o).dot(w), (c - o).dot(va)) for c in co]
        if abs(n.dot(va)) > 0.8:
            return [((c - o).dot(ua), (c - o).dot(w)) for c in co]
        return [((c - o).dot(ua), (c - o).dot(va)) for c in co]
    if p.uv == "cyl_z" and abs(n.z) < 0.7:                 # douves, fûts : u le long du tour
        lo, hi = p.bornes()
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        a = [math.atan2(c.y, c.x) for c in co]
        if max(a) - min(a) > math.pi:
            a = [x + 2 * math.pi if x < 0 else x for x in a]
        return [(x * math.hypot(c.x, c.y) + decale[0], c.z + decale[1]) for x, c in zip(a, co)]
    if abs(n.dot(g)) > 0.8:                                # bois de bout
        t = n.orthogonal().normalized()
        s = n.cross(t)
    else:
        t = n.cross(g).normalized()
        s = g - n * n.dot(g)
        s.normalize()
    return [(c.dot(t) + decale[0], c.dot(s) + decale[1]) for c in co]


class Maillage:
    def __init__(self):
        self.V, self.F, self.UV, self.COL, self.MI, self.LISSE, self.mats = [], [], [], [], [], [], []
        self.n_piece = 0

    def ajoute(self, p, Vs, Fs, decale):
        base = len(self.V)
        # chaque pièce est gonflée ou rentrée d'un rien, différemment de ses voisines : deux faces posées dans le même plan
        # ne se superposent jamais exactement (pas de scintillement dans le moteur)
        self.n_piece += 1
        d = ((self.n_piece * 5) % 7 - 3) * 0.0003
        normales = [Vector((0.0, 0.0, 0.0)) for _ in Vs]
        for f, n, _ in Fs:
            for i in f:
                normales[i] += n
        self.V.extend(v + n.normalized() * d for v, n in zip(Vs, normales))
        cle = (p.mat, p.salissure)
        if cle not in self.mats:
            self.mats.append(cle)
        mi = self.mats.index(cle)
        for f, n, arete in Fs:
            self.F.append([base + i for i in f])
            self.UV.extend(_uv(p, [Vs[i] for i in f], n, decale))
            self.COL.extend([(*p.teinte, arete)] * len(f))
            self.MI.append(mi)
            self.LISSE.append(p.lisse)

    def objet(self, nom, origine=(0, 0, 0)):
        o = Vector(origine)
        me = bpy.data.meshes.new(nom)
        me.from_pydata([tuple(v - o) for v in self.V], [], self.F)
        for mat, sal in self.mats:
            me.materials.append(matiere(mat, sal))
        me.polygons.foreach_set("material_index", np.array(self.MI, np.int32))
        me.uv_layers.new(name="UVMap").uv.foreach_set("vector", np.array(self.UV, np.float32).ravel())
        me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.array(self.COL, np.float32).ravel())
        me.polygons.foreach_set("use_smooth", np.array(self.LISSE, bool))
        me.update()
        me.set_sharp_from_angle(angle=math.radians(42))
        ob = bpy.data.objects.new(nom, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = o
        return ob


def triangles(ob):
    return sum(len(f.vertices) - 2 for f in ob.data.polygons)


def construit(m, origine=(0, 0, 0)):
    """Rend (objet intact, données par pièce, défauts)."""
    tout, pieces, defauts = Maillage(), [], []
    r = random.Random(97)
    for i, p in enumerate(m.pieces):
        Vs, Fs, vol, d = _taille(p)
        if d:
            defauts.append(f"pièce {i + 1} ({p.mat}) : " + ", ".join(d))
        decale = (r.uniform(0, 7), r.uniform(0, 7))
        if p.intact:
            tout.ajoute(p, Vs, Fs, decale)
        pieces.append((p, Vs, Fs, vol, decale))
    return tout.objet(m.nom, origine), pieces, defauts


def objets_morceaux(m, pieces):
    """Un objet par groupe de casse, origine au centre du morceau."""
    groupes = {}
    for p, Vs, Fs, vol, decale in pieces:
        if p.casse:
            groupes.setdefault(p.groupe, []).append((p, Vs, Fs, vol, decale))
    res = []
    for k, (g, L) in enumerate(groupes.items()):
        mm = Maillage()
        for p, Vs, Fs, vol, decale in L:
            mm.ajoute(p, Vs, Fs, decale)
        a = np.array([tuple(v) for v in mm.V])
        c = (a.min(0) + a.max(0)) / 2
        ob = mm.objet(f"{m.nom}_m{k:03d}", tuple(c))
        principal = max(L, key=lambda q: q[3])[0]
        q = MATIERES[principal.mat]
        vol = sum(x[3] for x in L)
        res.append((ob, dict(nom=ob.name, matiere=principal.mat, genre=q["genre_casse"], centre=[round(float(x), 4) for x in c],
                             dims=[round(float(x), 4) for x in a.max(0) - a.min(0)], volume_dm3=round(vol * 1000, 3), masse_kg=round(vol * q["densite"], 3))))
    return res


def objets_collision(m, nom):
    res = []
    for k, pts in enumerate(m.colliders):
        bm = bmesh.new()
        V = [bm.verts.new(p) for p in pts]
        g = bmesh.ops.convex_hull(bm, input=V)
        bmesh.ops.delete(bm, geom=list(set(g.get("geom_interior", [])) | set(g.get("geom_unused", []))), context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new(f"UCX_{nom}_{k:02d}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob.hide_render = True
        res.append(ob)
    return res


def fbx(chemin, objets):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    for o in objets:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=False,
                             colors_type="LINEAR", use_triangles=True, axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                             bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")


def decrit_matiere(nom, salissure=None):
    q = MATIERES[nom]
    d = dossier_tex(q.get("tex"))
    r = dict(genre=q["genre"], teinte=list(q["teinte"]), tuile_m=q.get("tuile", 1.0), rugosite=q.get("rugosite", .7), metal=q.get("metal", 0.0), solidite=q["solidite"])
    if "peinture" in q:
        r["peinture"] = list(q["peinture"])
    if d:
        r["textures"] = {k: str((d / f).relative_to(RACINE)).replace("\\", "/") for k, f in (("couleur", "diff.jpg"), ("arm", "arm.jpg"), ("rugosite", "rough.jpg"), ("normale_dx", "nor_dx.jpg"), ("normale_gl", "nor.jpg")) if (d / f).exists()}
    if salissure:
        r["salissure"] = salissure
    return r


def exporte(m, dossier, cassable, famille="", origine=(0, 0, 0), garde=False, extra=None):
    """Construit, exporte FBX (intact + UCX, et morceaux si cassable) et manifeste. Rend (objet, manifeste, défauts)."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    ob, pieces, defauts = construit(m)
    cols = objets_collision(m, "SM_" + m.nom) if m.colliders else []
    ob.name = "SM_" + m.nom
    fbx(dossier / f"{m.nom}.fbx", [ob] + cols)
    lo, hi = m.bornes()
    man = dict(nom=m.nom, famille=famille, fbx=f"{m.nom}.fbx", pivot=m.pivot, dims=[round(float(x), 3) for x in hi - lo], bornes=[[round(float(x), 3) for x in lo], [round(float(x), 3) for x in hi]],
               triangles=triangles(ob), matieres={nom_matiere(k, sa): decrit_matiere(k, sa) for k, sa in dict.fromkeys((p.mat, p.salissure) for p in m.pieces if p.intact or cassable)}, couleurs_sommets="RVB : nuance de la pièce ; A : 1 sur les arêtes (masque d'usure)", collisions=len(cols), cassable=bool(cassable), **(extra or {}))
    man["solidite"] = round(float(np.mean([MATIERES[p.mat]["solidite"] for p in m.pieces])), 2)
    if cassable:
        morc = objets_morceaux(m, pieces)
        fbx(dossier / f"{m.nom}_morceaux.fbx", [o for o, _ in morc])
        man["fbx_morceaux"] = f"{m.nom}_morceaux.fbx"
        man["morceaux"] = [d for _, d in morc]
        for o, _ in morc:
            bpy.data.meshes.remove(o.data)
    for c in cols:
        bpy.data.meshes.remove(c.data)
    ob.name = m.nom
    (dossier / f"{m.nom}.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    if not garde:
        bpy.data.meshes.remove(ob.data)
        ob = None
    return ob, man, defauts


# ------------------------------------------------------------------ rendu
def scene_vide():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for x in list(bpy.data.materials):          # le contrôle d'export laisse des matières vides du même nom
        bpy.data.materials.remove(x)


def reglages(echantillons=48, taille=(720, 540), ciel=True, force=0.9):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        for genre in ("OPTIX", "CUDA"):
            try:
                pr.compute_device_type = genre
                pr.get_devices()
                if any(d.type == genre for d in pr.devices):
                    for d in pr.devices:
                        d.use = d.type == genre
                    sc.cycles.device = "GPU"
                    break
            except TypeError:
                pass
    except (KeyError, AttributeError):
        pass
    sc.cycles.samples = echantillons
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = taille
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    W = sc.world or bpy.data.worlds.new("ciel")
    sc.world = W
    W.use_nodes = True
    hdr = None if SANS_ASSETS else next((RACINE / "assets" / "skies").glob("*.hdr"), None) if (RACINE / "assets" / "skies").exists() else None
    bg = next(n for n in W.node_tree.nodes if n.type == "BACKGROUND")
    if hdr and ciel:
        im = bpy.data.images.load(str(hdr), check_existing=True)
        env = W.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = im
        mp, co = W.node_tree.nodes.new("ShaderNodeMapping"), W.node_tree.nodes.new("ShaderNodeTexCoord")
        mp.inputs["Rotation"].default_value = (0, 0, math.radians(100))
        W.node_tree.links.new(co.outputs["Generated"], mp.inputs["Vector"])
        W.node_tree.links.new(mp.outputs[0], env.inputs["Vector"])
        W.node_tree.links.new(env.outputs[0], bg.inputs[0])
        bg.inputs["Strength"].default_value = force * 0.55
        soleil = 2.6
    else:
        bg.inputs[0].default_value = (.55, .68, .9, 1)
        bg.inputs["Strength"].default_value = force * 0.8
        soleil = 3.2
    s = bpy.data.lights.new("soleil", "SUN")
    s.energy, s.angle, s.color = soleil, math.radians(1.5), (1.0, .93, .82)
    o = bpy.data.objects.new("soleil", s)
    sc.collection.objects.link(o)
    o.rotation_euler = (math.radians(50), 0, math.radians(-38))


def sol(taille=60, z=0.0, couleur=(.14, .12, .085)):
    n = materials.N("mk_sol_rendu")
    p = n.pos()
    n.out(n.mix(n.ramp(n.noise(p, .9, 7, .7), .38, .66), couleur, (couleur[0] * .55, couleur[1] * .85, couleur[2] * .45)), .95, n.bump(n.noise(p, 30, 5, .7), .8, .03))
    me = bpy.data.meshes.new("sol")
    t = taille / 2
    me.from_pydata([(-t, -t, z), (t, -t, z), (t, t, z), (-t, t, z)], [], [[0, 1, 2, 3]])
    me.materials.append(n.m)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("sol", me))


def camera(cible, depuis, focale=50):
    sc = bpy.context.scene
    c = bpy.data.cameras.new("cam")
    c.lens = focale
    o = bpy.data.objects.new("cam", c)
    sc.collection.objects.link(o)
    o.location = depuis
    o.rotation_euler = (Vector(cible) - Vector(depuis)).to_track_quat("-Z", "Y").to_euler()
    sc.camera = o
    return o


def cadre_objet(lo, hi, azimut=-35, hauteur=18, focale=55, marge=1.12, aspect=4 / 3):
    """Place la caméra pour que la boîte [lo, hi] remplisse l'image."""
    c = (Vector(lo) + Vector(hi)) / 2
    a, h = math.radians(azimut), math.radians(hauteur)
    d = Vector((math.sin(a) * math.cos(h), -math.cos(a) * math.cos(h), math.sin(h)))
    avant = -d
    droite = avant.cross(Vector((0, 0, 1))).normalized()
    haut = droite.cross(avant)
    th = 18.0 / focale
    tv = th / aspect
    dist = 0.1
    for x in (lo[0], hi[0]):
        for y in (lo[1], hi[1]):
            for z in (lo[2], hi[2]):
                q = Vector((x, y, z)) - c
                dist = max(dist, abs(q.dot(droite)) * marge / th - q.dot(avant), abs(q.dot(haut)) * marge / tv - q.dot(avant))
    return camera(c, c + d * dist, focale)


def rend(chemin):
    sc = bpy.context.scene
    sc.render.filepath = str(chemin)
    bpy.ops.render.render(write_still=True)


def vues(sortie, lo, hi, tourne, petit):
    """vues.png : la vignette, la vue opposée et un gros plan de la face, côte à côte (contrôle des passes)."""
    az = 35 if tourne else -35
    cadre_objet(lo, hi, azimut=az + 180, hauteur=30 if petit else 24)
    rend(sortie / "_arriere.png")
    d = hi - lo
    demi = min(1.9, max(0.06, 0.2 * float(max(d))))
    c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2] + min(demi, float(d[2]) * 0.55)))
    if tourne:                                                    # face vers +x
        c.x, c.y = hi[0] - demi * 0.3, c.y + float(d[1]) * 0.12
    else:
        c.x, c.y = c.x + float(d[0]) * 0.12, lo[1] + demi * 0.3
    cadre_objet(c - Vector((demi,) * 3), c + Vector((demi,) * 3), azimut=(70 if tourne else -20), hauteur=26, focale=60, marge=0.85)
    rend(sortie / "_detail.png")
    bandes = []
    for f in ("vignette.png", "_arriere.png", "_detail.png"):
        im = bpy.data.images.load(str(sortie / f))
        w, h = im.size
        bandes.append(np.array(im.pixels[:], np.float32).reshape(h, w, 4))
        bpy.data.images.remove(im)
    a = np.concatenate(bandes, axis=1)
    out = bpy.data.images.new("vues", a.shape[1], a.shape[0], alpha=True)
    out.pixels = a.ravel()
    out.filepath_raw, out.file_format = str(sortie / "vues.png"), "PNG"
    out.save()
    bpy.data.images.remove(out)
    for f in ("_arriere.png", "_detail.png"):
        (sortie / f).unlink(missing_ok=True)


# ------------------------------------------------------------------ gabarit → modèle (ligne de commande)
TEINTES = {"vert": "peint_vert email_vert verre_vert", "bleu": "peint_bleu email_bleu faience_bleue", "rouge": "peint_rouge email_rouge toile_rayee mur_brique_sombre mur_brique", "blanc": "peint_blanc bois_blanchi brique_chaulee mur_brique_blanche faience toile_blanche",
           "ocre": "peint_ocre", "jaune": "peint_ocre peint_creme", "creme": "peint_creme faience", "gris": "peint_gris zinc ardoise", "noir": "email_noir fer charbon toile_noire", "tole": "tole tole_ondulee tole_rouillee", "bardeau": "bardeau"}


def verifie(m, fiche, man, defauts, gab, catalogue=None, tourne=False):
    """(erreurs, avertissements), en phrases claires et actionnables."""
    E, A = [], []
    for d in defauts[:5]:
        E.append(f"SOLIDE : {d}. C'est un défaut du gabarit, pas de la fiche : abandonner et le signaler.")
    lo, hi = m.bornes()
    dims = hi - lo
    attendu = gab.dimensions(gab.valeurs(fiche))
    if tourne:
        attendu = (attendu[1], attendu[0], attendu[2])
    for axe, mesure, voulu in zip(("longueur (x)", "profondeur (y)", "hauteur (z)"), dims, attendu):
        if voulu and not voulu * 0.75 <= mesure <= voulu * 1.3 + 0.05:
            E.append(f"DIMENSIONS : {axe} = {mesure:.2f} m pour environ {voulu:.2f} m attendus. Vérifier les paramètres de taille de la fiche.")
    if catalogue and catalogue.get("categorie") != "a_classer":      # « à classer » : dimensions du catalogue non renseignées
        cat = catalogue["dim"]
        controles = [("la plus grande dimension au sol", max(dims[0], dims[1]), max(cat[0], cat[1])), ("la hauteur", dims[2], cat[2])]
        if gab.hauteur_libre:                                        # ponts et quais : le catalogue donne l'épaisseur du tablier
            controles = controles[:1]
        for axe, mesure, voulu in controles:
            if not voulu * 0.65 <= mesure <= voulu * 1.45:
                E.append(f"CATALOGUE : {axe} fait {mesure:.2f} m, le catalogue demande environ {voulu:.2f} m pour « {fiche['catalogue']} ». Ajuster les paramètres de taille.")
    if m.pivot == "sol":
        if not -0.03 <= lo[2] <= 0.06:
            E.append(f"PIVOT : le bas du modèle est à z = {lo[2]:.3f} m au lieu de 0 (défaut du gabarit : abandonner).")
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        if abs(cx) > 0.18 * dims[0] + 0.05 or abs(cy) > 0.3 * dims[1] + 0.05:
            E.append(f"PIVOT : le centre du modèle est à ({cx:.2f}, {cy:.2f}) m du pivot (défaut du gabarit : abandonner).")
    if man["triangles"] > gab.budget:
        E.append(f"TRIANGLES : {man['triangles']} pour un budget de {gab.budget}. Réduire la taille, le nombre d'éléments ou les options de la fiche.")
    if gab.cassable:
        n = len(man.get("morceaux", []))
        if n < 4:
            E.append(f"CASSE : {n} morceau(x) seulement, il en faut au moins 4.")
    if man["collisions"] < 1:
        E.append("COLLISION : aucune boîte de collision (défaut du gabarit).")
    if not fiche.get("parametres"):
        E.append("FICHE : « parametres » est vide. Remplir au moins les paramètres qui répondent à la description.")
    mots = "".join(c if c.isalpha() else " " for c in unicodedata.normalize("NFD", fiche.get("description", "").lower()) if not unicodedata.combining(c)).split()
    utilisees = {p.mat for p in m.pieces}
    for mot, mats in TEINTES.items():
        if any(w in (mot, mot + "e", mot + "s", mot + "es") for w in mots) and not utilisees & set(mats.split()):
            A.append(f"La description dit « {mot} » mais aucune matière de ce genre ({mats.replace(' ', ', ')}) n'est employée.")
    return E, A


SKILLS = RACINE / ".claude" / "skills"      # contrôleurs tiers (EL4CTEO/blender-skills, MIT), facultatifs


def _outil(dossier, nom):
    chemin = SKILLS / dossier / "scripts"
    if not (chemin / f"{nom}.py").is_file():
        return None
    sys.path.append(str(chemin))
    return __import__(nom)


def controle_geometrie(ob):
    """Avertissements de qa_check : faces superposées (scintillement) et solides retournés."""
    qa = _outil("blender-asset-qa", "qa_check")
    if qa is None:
        return ["CONTROLE : blender-asset-qa absent, superpositions non vérifiées."]
    r = qa.run(objects=[ob.name], profile="game", eps=1e-4, tol=0.01)
    A = []
    paires = sum(z["tri_pairs"] for z in r["zfighting"])
    if paires > 150:
        A.append(f"GEOMETRIE : {paires} paires de faces superposées (scintillement possible). Défaut du gabarit, à signaler.")
    A += [f"GEOMETRIE : {e.split(': ', 1)[-1]}." for e in r["errors"] if "inward" in e or "winding" in e]
    return A


def controle_export(fbx, man):
    """Erreurs de check_export : le FBX livré est relu dans une scène vide (à lancer en dernier)."""
    ce = _outil("blender-export-pipelines", "check_export")
    if ce is None:
        return []
    r = ce.run(file=str(fbx), dimensions=[float(x) for x in man["dims"]], tolerance=0.05)
    f, E = r["imported"], []
    E += [f"EXPORT : {e}." for e in r["errors"] if "size" in e or "triangles" in e]
    for cle, mot in (("missing_uv", "UV"), ("missing_material", "matière")):
        manque = [n for n in f[cle] if not n.startswith("UCX_")]
        if manque:
            E.append(f"EXPORT : {mot} absente sur {manque[:3]} après relecture du FBX.")
    return E


def principal(fiche_chemin, sortie):
    fiche = json.loads(Path(fiche_chemin).read_text(encoding="utf-8-sig"))
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    gab = gabarits.GABARITS[fiche["famille"]]
    catalogue = None
    if fiche.get("catalogue"):
        f = RACINE / "data" / "carte" / "catalogue_modeles.json"
        if f.exists():
            catalogue = json.loads(f.read_text(encoding="utf-8-sig"))["modeles"].get(fiche["catalogue"])
    scene_vide()
    m = Modele(fiche["id"], fiche.get("graine", 1))
    m.salissure = gab.salissure
    gab.construire(m, gab.valeurs(fiche))
    tourne = gab.avant_x
    if not tourne and catalogue and catalogue.get("categorie") in ("bati", "public", "ouvrage", "decor"):
        # convention du catalogue : x = longueur. Un bâtiment plus profond que large tourne d'un quart, façade vers +x.
        lo, hi = m.bornes()
        cat = catalogue["dim"]
        tourne = cat[0] > cat[1] * 1.15 and (hi - lo)[1] > (hi - lo)[0] * 1.15
    lo, hi = m.bornes()                                          # données de gestes : points tirés des cotes, avant le quart de tour
    inter = prises.calcule(gab.nom, gab.valeurs(fiche), [float(x) for x in lo], [float(x) for x in hi], {p.groupe for p in m.pieces} if gab.cassable else (),
                           getattr(m, "decalage", (0, 0, 0)))
    inter = prises.dans_le_repere_exporte(inter, tourne, fiche.get("interaction"))
    if tourne:
        gabarits.place(m, 0, 0, Matrix.Rotation(math.pi / 2, 4, "Z"))
    ob, man, defauts = exporte(m, sortie, gab.cassable, gab.nom, garde=True,
                               extra=dict(description=fiche.get("description", ""), zone=fiche.get("zone"), catalogue=fiche.get("catalogue"), graine=fiche.get("graine", 1),
                                          **({"interaction": inter} if inter else {})))
    erreurs, avertis = verifie(m, fiche, man, defauts, gab, catalogue, tourne)
    avertis += controle_geometrie(ob)
    lo, hi = m.bornes()
    sol(max(120.0, float(max(hi - lo)) * 30), min(0.0, float(lo[2])))
    reglages(40, (640, 480))
    petit = float(max(hi - lo)) < 0.6
    cadre_objet(lo, hi, azimut=35 if tourne else -35, hauteur=14 if petit else 18)
    rend(sortie / "vignette.png")
    im = bpy.data.images.load(str(sortie / "vignette.png"))
    px = np.array(im.pixels[:], np.float32).reshape(-1, 4)[:, :3]
    if float(px.std()) < 0.03:
        erreurs.append("VIGNETTE : image uniforme, l'objet ne se voit pas.")
    vues(sortie, lo, hi, tourne, petit)
    for n in ("fbx", "fbx_morceaux"):
        if n in man and not (sortie / man[n]).stat().st_size > 1000:
            erreurs.append(f"EXPORT : {man[n]} est vide.")
    erreurs += controle_export(sortie / man["fbx"], man)
    if inter:
        erreurs += [f"INTERACTION : {e} (défaut du gabarit, à signaler)." for e in prises.verifie(inter, man["dims"])]
    (sortie / "rapport.json").write_text(json.dumps(dict(id=fiche["id"], famille=gab.nom, ok=not erreurs, erreurs=erreurs, avertissements=avertis, triangles=man["triangles"], dims=man["dims"],
                                                         morceaux=len(man.get("morceaux", []))), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    args = [a for a in sys.argv[sys.argv.index("--") + 1:] if a != "--sans-assets"]
    for chemin, sortie in zip(args[0::2], args[1::2]):          # plusieurs modèles possibles dans le même Blender
        try:
            principal(chemin, sortie)
        except Exception:                                       # un modèle en échec n'arrête pas les suivants
            traceback.print_exc()
