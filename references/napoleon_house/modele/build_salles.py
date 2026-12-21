"""Interieur du Napoleon (bar historique, 500 rue de Chartres) : salle du bar en enfilade, arriere-bar, arcs, arriere-salle.

Phase 1 : modele seul, hors de la ville, valide sur rendus Cycles (rendu_salles.py) face aux photos de reference
(../*.jpg). Toutes les cotes viennent de plan_salles.json ; les valeurs ajoutees pour un detail sont dans HYPOTHESES ou
commentees la ou elles servent. Aucune photo n'est utilisee comme texture ; les cadres et griffonnages sont inventes
(textures_salles.py : numpy, graines fixes, aucune oeuvre reelle, aucun texte lisible).

Repere (celui du JSON) : origine au coin interieur gauche du bar, X vers la rue de Chartres (mur de droite), Y vers le
fond, Z hauteur, metres.

Usage en ligne de commande :
  blender -b --factory-startup -P build_salles.py -- [--save salles.blend]
Dans un Blender ouvert : lancer le script ; il ne touche qu'aux collections NAP_SALLES et NAP_LUMIERES.
Les objets repetes (chaises, tables, bouteilles, cadres, lanternes...) sont des copies liees du meme maillage.
"""
import bmesh
import bpy
import json
import math
import os
import random
import sys

from mathutils import Matrix, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

import mat_salles as MS                                  # noqa: E402
import textures_salles as TX                             # noqa: E402

with open(os.path.join(ICI, "plan_salles.json"), encoding="utf-8") as _f:
    PLAN = json.load(_f)

S = PLAN["salle"]
LARGEUR = S["largeur"]
H_SOLIVE = S["dessous_solives"]
H_PLAFOND = S["plafond_planches"]
H_MUR = H_PLAFOND + 0.04
E_RUE = S["epaisseur_mur_rue"]
E_GAUCHE = S["epaisseur_mur_gauche"]
Y_FIN = S["arriere_salle"]["a"]
E_FOND = S.get("epaisseur_mur_fond", 0.5)                # v3 : murs du bout et du fond d'epaisseur propre (le mur du fond est contre la facade arriere de la ville)
E_BOUT = S.get("epaisseur_mur_bout", 0.5)
VILLE = PLAN.get("ville")                                # v3 : raccord a la facade de la ville (ville=True de construire) ; None : modele seul comme avant
Y_CL = PLAN["cloison_arc"]["y"]
Y_MF = PLAN["mur_fond"]["y"]
PORTES_OUVERTES = PLAN["portes_fenetres_rue"].get("portes_ouvertes", [])
# Vantaux des portes-fenetres de la rue faits a part (blender/portes.py, mis a vrai par blender/napoleon_int.py dans la ville) : ici seulement le
# dormant, la traverse et l'imposte de chaque baie ; les vantaux ouvrables (ouverts ou fermes) sont des objets de la collection Portes.
VANTAUX_A_PART = False

# ------------------------------------------------------------- hypotheses ajoutees
EVITER = []                      # positions (x, y) de camera a degager des figurants (renseigne par rendu_salles.py)
HYPOTHESES = {
    "arcs_segments": 20,
    "epaisseur_cadre": 0.042,
    "lanterne_w": 300.0, "lanterne_rgb": (1.0, 0.72, 0.46),
    "applique_w": 80.0, "applique_rgb": (1.0, 0.62, 0.32),
    "ciel_rgb": (0.62, 0.74, 1.0), "ciel_force": 1.35,
    "soleil_force": 5.0, "soleil_rgb": (1.0, 0.80, 0.55), "soleil_elevation_deg": 36.0,
    "bouteilles_prob_ledge": 0.7,
    "ventilateur_pitch_deg": 11.0,
}


# --------------------------------------------------------------------- constructeur
class MB:
    """Maillage en listes (sommets, faces, materiaux, UV) avec primitives."""

    def __init__(self, mats, lisse=False, ferme=True):
        self.mats = list(mats)
        self.lisse, self.ferme = lisse, ferme
        self.v, self.f, self.m, self.uv = [], [], [], []

    def add(self, p):
        self.v.append((float(p[0]), float(p[1]), float(p[2])))
        return len(self.v) - 1

    def face(self, idx, mat=0, uv=None):
        out, uo = [], []
        for k, i in enumerate(idx):
            if out and out[-1] == i:
                continue
            out.append(i)
            uo.append(uv[k] if uv else (0.0, 0.0))
        if len(out) > 1 and out[0] == out[-1]:
            out.pop()
            uo.pop()
        if len(out) < 3:
            return
        self.f.append(out)
        self.m.append(mat)
        self.uv.append(uo)

    def mesh(self, nom):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(self.v, [], self.f)
        for n in self.mats:
            me.materials.append(MS.mat(n))
        me.polygons.foreach_set("material_index", self.m)
        uvl = me.uv_layers.new(name="UVMap")
        flat = [c for fu in self.uv for p in fu for c in p]
        uvl.data.foreach_set("uv", flat)
        bm = bmesh.new()
        bm.from_mesh(me)
        if self.ferme:
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if self.lisse:
            for fc in bm.faces:
                fc.smooth = True
        bm.to_mesh(me)
        bm.free()
        me.update()
        return me


def box(mb, a0, a1, b0, b1, c0, c1, mat=0, P=None):
    """Boite dans l'espace (a, b, c) ; P transforme en monde (identite par defaut)."""
    P = P or (lambda a, b, c: (a, b, c))
    ps = [mb.add(P(a, b, c)) for a, b, c in
          ((a0, b0, c0), (a1, b0, c0), (a1, b1, c0), (a0, b1, c0), (a0, b0, c1), (a1, b0, c1), (a1, b1, c1), (a0, b1, c1))]
    for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)):
        mb.face([ps[i] for i in q], mat)


def box_m(mb, centre, taille, R, mat=0):
    """Boite orientee : R matrice 3x3 de rotation, taille (dx, dy, dz) locale."""
    hx, hy, hz = (t / 2 for t in taille)
    c = Vector(centre)
    ps = [mb.add(c + R @ Vector((sx * hx, sy * hy, sz * hz))) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
    # ordre : (-,-,-) (+,-,-) (-,+,-) (+,+,-) puis le haut
    for q in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        mb.face([ps[i] for i in q], mat)


def lathe(mb, prof, cx=0.0, cy=0.0, z0=0.0, segs=16, mat=0, sx=1.0, sy=1.0, seg_mats=None):
    """Solide de revolution autour de l'axe Z ; prof = [(rayon, z)...] ; seg_mats[i] : materiau du segment i."""
    anneaux = []
    for r, z in prof:
        if r < 1e-9:
            anneaux.append([mb.add((cx, cy, z0 + z))] * segs)
        else:
            anneaux.append([mb.add((cx + sx * r * math.cos(2 * math.pi * k / segs), cy + sy * r * math.sin(2 * math.pi * k / segs), z0 + z))
                            for k in range(segs)])
    for i in range(len(prof) - 1):
        mm = seg_mats[i] if seg_mats else mat
        for k in range(segs):
            k2 = (k + 1) % segs
            mb.face([anneaux[i][k], anneaux[i][k2], anneaux[i + 1][k2], anneaux[i + 1][k]], mm)
    # fermeture si le premier ou le dernier rayon n'est pas nul
    for idx in (0, -1):
        if prof[idx][0] > 1e-9:
            c = mb.add((cx, cy, z0 + prof[idx][1]))
            ring = anneaux[idx]
            for k in range(segs):
                mb.face([c, ring[k], ring[(k + 1) % segs]] if idx == 0 else [c, ring[(k + 1) % segs], ring[k]], mat)


def tube(mb, pts, r, sides=6, mat=0, ferme=False, caps=True):
    """Tube de section circulaire le long d'une polyligne (transport parallele)."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    tang = []
    for i in range(n):
        if ferme:
            t = pts[(i + 1) % n] - pts[i - 1]
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        tang.append(t.normalized())
    ref = Vector((0, 0, 1)) if abs(tang[0].z) < 0.9 else Vector((1, 0, 0))
    nrm = tang[0].cross(ref).normalized()
    anneaux = []
    for i in range(n):
        nrm = (nrm - tang[i] * nrm.dot(tang[i])).normalized()
        bi = tang[i].cross(nrm)
        rr = r[i] if isinstance(r, (list, tuple)) else r
        anneaux.append([mb.add(pts[i] + (nrm * math.cos(2 * math.pi * k / sides) + bi * math.sin(2 * math.pi * k / sides)) * rr) for k in range(sides)])
    rng = n if ferme else n - 1
    for i in range(rng):
        j = (i + 1) % n
        for k in range(sides):
            k2 = (k + 1) % sides
            mb.face([anneaux[i][k], anneaux[i][k2], anneaux[j][k2], anneaux[j][k]], mat)
    if caps and not ferme:
        for idx, rev in ((0, False), (n - 1, True)):
            c = mb.add(pts[idx])
            for k in range(sides):
                a, b = anneaux[idx][k], anneaux[idx][(k + 1) % sides]
                mb.face([c, b, a] if rev else [c, a, b], mat)


def cercle(c, r, plan="xy", n=18, a0=0.0, a1=2 * math.pi, centre_z=0.0):
    out = []
    for k in range(n + (0 if abs(a1 - a0 - 2 * math.pi) < 1e-6 else 1)):
        a = a0 + (a1 - a0) * k / n
        ca, sa = math.cos(a), math.sin(a)
        if plan == "xy":
            out.append((c[0] + r * ca, c[1] + r * sa, c[2]))
        elif plan == "yz":
            out.append((c[0], c[1] + r * ca, c[2] + r * sa))
        else:
            out.append((c[0] + r * ca, c[1], c[2] + r * sa))
    return out


# ------------------------------------------------------------ murs et arcs
def arche(mb, P, cx, a, vs, rise, haut, w0, w1, mat_f=0, mat_s=0, soffite_uv=False, n=None):
    """Pleine masse au-dessus d'un arc elliptique (demi-largeur a, naissance vs, fleche rise) jusqu'a la hauteur haut.
    Espace (u, v, w) : u le long du mur, v la hauteur, w l'epaisseur de w0 a w1. L'intrados est la face materiau mat_s."""
    n = n or HYPOTHESES["arcs_segments"]
    A, T = [], []
    for k in range(n + 1):
        th = math.pi * (1 - k / n)
        u, v = cx + a * math.cos(th), vs + rise * math.sin(th)
        A.append((u, v))
        T.append((u, max(haut, v + 1e-3 if k in (n // 2,) else haut)))
    ia0 = [mb.add(P(u, v, w0)) for u, v in A]
    ia1 = [mb.add(P(u, v, w1)) for u, v in A]
    it0 = [mb.add(P(u, haut, w0)) for u, _ in A]
    it1 = [mb.add(P(u, haut, w1)) for u, _ in A]
    s = 0.0
    arcs = [0.0]
    for k in range(n):
        s += math.hypot(A[k + 1][0] - A[k][0], A[k + 1][1] - A[k][1])
        arcs.append(s)
    for k in range(n):
        mb.face([ia0[k], ia0[k + 1], it0[k + 1], it0[k]], mat_f)
        mb.face([ia1[k + 1], ia1[k], it1[k], it1[k + 1]], mat_f)
        uv = [(arcs[k] / 1.6, 0.0), (arcs[k + 1] / 1.6, 0.0), (arcs[k + 1] / 1.6, abs(w1 - w0) / 1.6), (arcs[k] / 1.6, abs(w1 - w0) / 1.6)] if soffite_uv else None
        mb.face([ia0[k], ia1[k], ia1[k + 1], ia0[k + 1]], mat_s, uv)
    mb.face([it0[0], it0[n], it1[n], it1[0]], mat_f)
    mb.face([ia0[0], it0[0], it1[0], ia1[0]], mat_f)
    mb.face([ia0[n], ia1[n], it1[n], it0[n]], mat_f)


def mur(mb, P, U0, U1, V0, V1, w0, w1, ouvertures, mat=0, mat_s=0, soffite_uv=False):
    """Mur plein avec ouvertures rectangulaires ou en arc. ouverture : dict(u0, u1, bas, haut) ou
    dict(arc=True, cx, a, bas, naiss, fleche)."""
    cur = U0
    for o in sorted(ouvertures, key=lambda o: o["u0"] if "u0" in o else o["cx"] - o["a"]):
        if o.get("arc"):
            u0, u1 = o["cx"] - o["a"], o["cx"] + o["a"]
        else:
            u0, u1 = o["u0"], o["u1"]
        if u0 - cur > 1e-6:
            box(mb, cur, u0, V0, V1, w0, w1, mat, P)
        if o["bas"] > V0 + 1e-6:
            box(mb, u0, u1, V0, o["bas"], w0, w1, mat, P)
        if o.get("arc"):
            arche(mb, P, o["cx"], o["a"], o["naiss"], o["fleche"], V1, w0, w1, mat, o.get("mat_s", mat_s), o.get("uv", soffite_uv))
        else:
            box(mb, u0, u1, o["haut"], V1, w0, w1, mat, P)
        cur = u1
    if U1 - cur > 1e-6:
        box(mb, cur, U1, V0, V1, w0, w1, mat, P)


PX = lambda u, v, w: (w, u, v)        # mur de normale X : u = y, v = z, w = x
PY = lambda u, v, w: (u, w, v)        # mur de normale Y : u = x, v = z, w = y


# --------------------------------------------------------------------- scene
class Scene:
    def __init__(self):
        self.col = bpy.data.collections.get("NAP_SALLES")
        if self.col is None:
            self.col = bpy.data.collections.new("NAP_SALLES")
            bpy.context.scene.collection.children.link(self.col)
        else:
            for ob in list(self.col.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
        self.lum = bpy.data.collections.get("NAP_LUMIERES")
        if self.lum is None:
            self.lum = bpy.data.collections.new("NAP_LUMIERES")
            bpy.context.scene.collection.children.link(self.lum)
        else:
            for ob in list(self.lum.objects):
                bpy.data.objects.remove(ob, do_unlink=True)
        self.meshes = {}
        self.nb = 0

    def maillage(self, nom, mb):
        if nom not in self.meshes:
            self.meshes[nom] = mb.mesh("NAPM_" + nom)
        return self.meshes[nom]

    def objet(self, nom, me, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), color=None, mat_obj=None):
        ob = bpy.data.objects.new("NAP_" + nom, me)
        ob.location, ob.rotation_euler = loc, rot
        ob.scale = scale if isinstance(scale, (tuple, list)) else (scale,) * 3
        if color is not None:
            ob.color = color
        if mat_obj is not None:
            ob.material_slots[0].link = "OBJECT"
            ob.material_slots[0].material = mat_obj
        self.col.objects.link(ob)
        self.nb += 1
        return ob

    def unique(self, nom, mb, loc=(0, 0, 0)):
        return self.objet(nom, mb.mesh("NAPM_" + nom), loc)

    def lampe(self, nom, typ, loc, w, rgb, rayon=0.08, rot=None, taille=None):
        li = bpy.data.lights.new("NAP_" + nom, typ)
        li.energy, li.color = w, rgb
        if typ in ("POINT", "SPOT"):
            li.shadow_soft_size = rayon
        if typ == "AREA" and taille:
            li.shape = "RECTANGLE"
            li.size, li.size_y = taille
        ob = bpy.data.objects.new("NAP_" + nom, li)
        ob.location = loc
        if rot is not None:
            ob.rotation_euler = rot
        self.lum.objects.link(ob)
        return ob


# ------------------------------------------------------------ coque
def coque(sc):
    cx_rue = [(c - 0.5 * PLAN["portes_fenetres_rue"]["largeur"], c + 0.5 * PLAN["portes_fenetres_rue"]["largeur"])
              for c in PLAN["portes_fenetres_rue"]["centres_y"]]
    mb = MB(["enduit", "enduit"], ferme=True)
    pfr = PLAN["portes_fenetres_rue"]
    ops = [dict(u0=a, u1=b, bas=0.0, haut=pfr["hauteur_ouverture"]) for a, b in cx_rue]
    mur(mb, PX, -E_BOUT, Y_FIN + E_FOND, 0.0, H_MUR, LARGEUR, LARGEUR + E_RUE, ops)
    fg = PLAN["fenetres_gauche_bar"]
    opg = [dict(u0=c - w / 2, u1=c + w / 2, bas=fg["allege"], haut=fg["linteau"]) for c, w in zip(fg["centres_y"], fg["largeurs"])]
    mur(mb, PX, -E_BOUT, Y_FIN + E_FOND, 0.0, H_MUR, -E_GAUCHE, 0.0, opg)
    # mur du bout (y = 0) et mur de fond de l'arriere-salle
    pa = PLAN.get("ville", {}).get("porte_angle")
    if pa:       # v3 : entree d'angle (porte du retrait de la facade) dans le mur du bout
        mur(mb, PY, -E_GAUCHE, LARGEUR + E_RUE, 0.0, H_MUR, -E_BOUT, 0.0, [dict(u0=pa["x"][0], u1=pa["x"][1], bas=0.0, haut=pa["hauteur"])])
    else:
        box(mb, -E_GAUCHE, LARGEUR + E_RUE, -E_BOUT, 0.0, 0.0, H_MUR)
    af = PLAN["arriere_salle"]["porte_cour"]
    mur(mb, PY, -E_GAUCHE, LARGEUR + E_RUE, 0.0, H_MUR, Y_FIN, Y_FIN + E_FOND,
        [dict(u0=af["x"] - af["largeur"] / 2, u1=af["x"] + af["largeur"] / 2, bas=0.0, haut=af["hauteur"])])
    # cloison a grand arc epais (griffonnages)
    ca = PLAN["cloison_arc"]
    o = ca["ouverture"]
    mur(mb, PY, 0.0, LARGEUR, 0.0, H_MUR, ca["y"][0], ca["y"][1],
        [dict(arc=True, cx=0.5 * (o["x"][0] + o["x"][1]), a=0.5 * (o["x"][1] - o["x"][0]), bas=0.0, naiss=o["naissance"], fleche=o["rayon"],
              mat_s=1, uv=True)], 0, 1)
    # mur d'arcs du fond
    mf = PLAN["mur_fond"]
    arcs = []
    for a in mf["arcs"]:
        arcs.append(dict(arc=True, cx=a["x"], a=a["largeur"] / 2, bas=0.0, naiss=a["naissance"], fleche=a["largeur"] / 2 + 0.1,
                         mat_s=1 if a["griffonnages"] else 0, uv=a["griffonnages"]))
    mur(mb, PY, 0.0, LARGEUR, 0.0, H_MUR, mf["y"][0], mf["y"][1], arcs, 0, 0)
    mb.mats = ["enduit", "graf_creme"]
    sc.unique("murs", mb)

    # sol, plafond, solives
    mb = MB(["carreaux"])
    box(mb, -E_GAUCHE, LARGEUR + E_RUE, -E_BOUT, Y_FIN + E_FOND, -0.3, 0.0)
    sc.unique("sol", mb)
    mb = MB(["planches"])
    box(mb, -E_GAUCHE, LARGEUR + E_RUE, -E_BOUT, Y_FIN + E_FOND, H_PLAFOND, H_MUR)
    sc.unique("plafond", mb)
    mb = MB(["solive"])
    sv = PLAN["solives"]
    pm = sv["poutres_maitresses"]
    y = 0.45
    while y < Y_FIN:
        if all(abs(y - m) > 0.35 for m in pm["y"]):
            box(mb, 0.0, LARGEUR, y - sv["section"]["largeur"] / 2, y + sv["section"]["largeur"] / 2, H_SOLIVE, H_PLAFOND)
        y += sv["pas"]
    for m in pm["y"]:
        box(mb, 0.0, LARGEUR, m - pm["section"]["largeur"] / 2, m + pm["section"]["largeur"] / 2, H_PLAFOND - pm["section"]["hauteur"], H_PLAFOND)
    sc.unique("solives", mb)

    # pilier de bois couvert de griffonnages (pied-droit de la grande arche)
    mb = MB(["graf_bois", "thermostat", "metal_sombre", "plaque_percee"])
    p = ca["pilier_droit"]
    x0 = p["x"][0]
    box(mb, x0 - 0.03, p["x"][1] - 0.01, ca["y"][0] - 0.035, ca["y"][1] + 0.035, 0.0, 2.75, 0)
    box(mb, x0 - 0.03, p["x"][1] - 0.01, ca["y"][0] - 0.035, ca["y"][1] + 0.035, 2.75, 2.8, 2)       # bandeau
    box(mb, x0 + 0.65, x0 + 0.85, ca["y"][0] - 0.05, ca["y"][0] - 0.035, 1.95, 2.12, 1)             # thermostat
    pp = PLAN["griffonnages_pilier"]["plaque_perforee"]
    box(mb, pp["x"][0], pp["x"][1], ca["y"][0] - 0.07, ca["y"][0] - 0.035, pp["z"][0], pp["z"][1], 3)   # plaque noire a trous
    sc.unique("pilier_griffonne", mb)


# ------------------------------------------------------- portes-fenetres, fenetres
def vitrerie(mb, P, u0, u1, v0, v1, w, cols, rangs, epb=0.032, prof=0.07, mat=0):
    """Petits bois d'un vantail : cols x rangs carreaux."""
    for i in range(1, cols):
        u = u0 + (u1 - u0) * i / cols
        box(mb, u - epb / 2, u + epb / 2, v0, v1, w - prof / 2, w + prof / 2, mat, P)
    for j in range(1, rangs):
        v = v0 + (v1 - v0) * j / rangs
        box(mb, u0, u1, v - epb / 2, v + epb / 2, w - prof / 2, w + prof / 2, mat, P)


def vantaux_ouverts(mb, vit, c, ua, ub, xw, pfr, pb):
    """Porte-fenetre ouverte (v3) : deux vantaux de 0,49 m ouverts a 90 degres vers la salle, charnieres aux montants du dormant ;
    cadre, panneau plein du bas, petits bois et vitre comme les vantaux fermes."""
    wl = (ub - ua) / 2 - 0.02
    zb, zh = pfr["panneau_bas"], pfr["vitrage"][1]
    for sens, u_ch in ((1, ua), (-1, ub)):
        P = lambda a, v, w, sens=sens, u_ch=u_ch: (xw - 0.07 - a, u_ch + sens * (0.012 + w), v)
        for a0, a1 in ((0.0, 0.07), (wl - 0.07, wl)):
            box(mb, a0, a1, 0.0, zh, 0.0, 0.05, 0, P)
        box(mb, 0.07, wl - 0.07, zh - 0.07, zh, 0.0, 0.05, 0, P)
        box(mb, 0.07, wl - 0.07, zb - 0.04, zb + 0.03, 0.0, 0.05, 0, P)
        box(mb, 0.07, wl - 0.07, 0.0, zb - 0.04, 0.01, 0.04, 0, P)
        vitrerie(mb, P, 0.07, wl - 0.07, zb + 0.03, zh - 0.07, 0.025, 2, 5, epb=0.026)
        q = [vit.add(P(a, v, 0.025)) for a, v in ((0.07, zb + 0.03), (wl - 0.07, zb + 0.03), (wl - 0.07, zh - 0.07), (0.07, zh - 0.07))]
        vit.face(q, 0)


def fenetres(sc, ville=False):
    pfr = PLAN["portes_fenetres_rue"]
    pb = pfr["petits_bois"]
    larg = pfr["largeur"]
    xw = LARGEUR + E_RUE / 2            # plan du vitrage dans l'epaisseur du mur
    mb = MB(["bois_sombre"])
    vit = MB(["vitrage"], ferme=False)
    gri = MB(["grille"], ferme=False)
    for c in pfr["centres_y"]:
        u0, u1 = c - larg / 2, c + larg / 2
        ch = pfr["chambranle"]
        v1 = pfr["hauteur_ouverture"]
        # dormant
        box(mb, u0, u0 + ch, 0.0, v1, xw - 0.065, xw + 0.065, 0, PX)
        box(mb, u1 - ch, u1, 0.0, v1, xw - 0.065, xw + 0.065, 0, PX)
        box(mb, u0, u1, v1 - ch, v1, xw - 0.065, xw + 0.065, 0, PX)
        # traverse entre vantaux et imposte, traverse haute du panneau
        box(mb, u0, u1, pfr["vitrage"][1], pfr["imposte"][0], xw - 0.075, xw + 0.075, 0, PX)
        ouverte = VANTAUX_A_PART or any(abs(c - o) < 0.01 for o in PORTES_OUVERTES)
        if not ouverte:
            box(mb, u0, u1, pfr["panneau_bas"] - 0.05, pfr["panneau_bas"] + 0.03, xw - 0.08, xw + 0.08, 0, PX)
            # panneau plein du bas, avec deux cadres en relief
            box(mb, u0 + ch, u1 - ch, 0.0, pfr["panneau_bas"] - 0.05, xw - 0.025, xw + 0.025, 0, PX)
            for s in (-1, 1):
                cu = c + s * 0.33
                box(mb, cu - 0.24, cu + 0.24, 0.12, 0.82, xw - 0.04, xw - 0.025, 0, PX)
            # montant central et vantaux
            box(mb, c - 0.03, c + 0.03, pfr["panneau_bas"], pfr["vitrage"][1], xw - 0.065, xw + 0.065, 0, PX)
            for s0, s1 in ((u0 + ch, c - 0.03), (c + 0.03, u1 - ch)):
                vitrerie(mb, PX, s0, s1, pfr["panneau_bas"], pfr["vitrage"][1], xw, pb["vantail_colonnes"], pb["vantail_rangees"])
        elif not VANTAUX_A_PART:
            vantaux_ouverts(mb, vit, c, u0 + ch, u1 - ch, xw, pfr, pb)
        vitrerie(mb, PX, u0 + ch, u1 - ch, pfr["imposte"][0], v1 - ch, xw, pb["imposte_colonnes"], pb["imposte_rangees"])
        # vitres (un plan)
        for (a, b) in (((pfr["panneau_bas"], pfr["vitrage"][1]),) if not ouverte else ()) + ((pfr["imposte"][0], v1 - ch),):
            q = [vit.add(PX(u, v, xw)) for u, v in ((u0 + ch, a), (u1 - ch, a), (u1 - ch, b), (u0 + ch, b))]
            vit.face(q, 0)
        # grillage a mailles losange devant le vitrage
        if not ouverte:
            q = [gri.add(PX(u, v, xw + 0.16)) for u, v in ((u0 + ch, pfr["panneau_bas"]), (u1 - ch, pfr["panneau_bas"]), (u1 - ch, pfr["vitrage"][1]),
                                                           (u0 + ch, pfr["vitrage"][1]))]
            gri.face(q, 0)
            # cadre du grillage
            box(mb, u0 + ch, u1 - ch, pfr["panneau_bas"] - 0.02, pfr["panneau_bas"] + 0.02, xw + 0.15, xw + 0.17, 0, PX)
            box(mb, u0 + ch, u1 - ch, pfr["vitrage"][1] - 0.02, pfr["vitrage"][1] + 0.02, xw + 0.15, xw + 0.17, 0, PX)
    # fenetres basses derriere l'arriere-bar (mur gauche, plan du vitrage a x = -0.22)
    fg = PLAN["fenetres_gauche_bar"]
    for c, w in zip(fg["centres_y"], fg["largeurs"]):
        u0, u1, v0, v1 = c - w / 2, c + w / 2, fg["allege"], fg["linteau"]
        xg = -0.22
        ch = 0.07
        box(mb, u0, u0 + ch, v0, v1, xg - 0.04, xg + 0.04, 0, PX)
        box(mb, u1 - ch, u1, v0, v1, xg - 0.04, xg + 0.04, 0, PX)
        box(mb, u0, u1, v0, v0 + ch, xg - 0.04, xg + 0.06, 0, PX)
        box(mb, u0, u1, v1 - ch, v1, xg - 0.04, xg + 0.04, 0, PX)
        vitrerie(mb, PX, u0 + ch, u1 - ch, v0 + ch, v1 - ch, xg, max(2, round(w / 0.45)), 4)
        q = [vit.add(PX(u, v, xg)) for u, v in ((u0 + ch, v0 + ch), (u1 - ch, v0 + ch), (u1 - ch, v1 - ch), (u0 + ch, v1 - ch))]
        vit.face(q, 0)
    # volets a persiennes ouverts contre la facade (cote rue) : un vantail de chaque cote de chaque porte-fenetre
    vo = MB(["volet"])
    for c in pfr["centres_y"]:
        for s_ in (-1, 1):
            ub = c + s_ * (larg / 2 + 0.05)
            xo = LARGEUR + E_RUE
            box(vo, ub - 0.02, ub + 0.02, 0.0, pfr["hauteur_ouverture"] - 0.05, xo + 0.02, xo + 0.72, 0, PX)
            zz = 0.1
            while zz < pfr["hauteur_ouverture"] - 0.2:
                box(vo, ub - 0.032, ub + 0.032, zz, zz + 0.03, xo + 0.04, xo + 0.70, 0, PX)
                zz += 0.075
    if not ville:
        sc.unique("volets", vo)
    # persiennes a lames inclinees sur le bas des fenetres derriere l'arriere-bar
    pe = MB(["volet"])
    for c, w in zip(fg["centres_y"], fg["largeurs"]):
        zz = fg["allege"] + 0.1
        while zz < fg["allege"] + 0.1 + 0.5 * (fg["linteau"] - fg["allege"]):
            box_m(pe, (-0.30, c, zz), (0.07, w - 0.12, 0.014), Matrix.Rotation(math.radians(38), 3, "Y"), 0)
            zz += 0.075
    sc.unique("persiennes", pe)
    sc.unique("fenetres_bois", mb)
    sc.unique("fenetres_verre", vit)
    sc.unique("grilles", gri)


def exterieur(sc, ville=False):
    """Fond vu par les fenetres : facade d'en face, ciel, cour lumineuse derriere l'arriere-salle. v3 (ville) : seulement le puits de lumiere derriere les fenetres du mur gauche."""
    if ville:
        xc = VILLE["courette"]["x"]
        mb = MB(["cour"], ferme=False)
        q = [mb.add((xc, y, z)) for y, z in ((Y_CL[1] + 0.2, -0.3), (Y_MF[0] - 0.2, -0.3), (Y_MF[0] - 0.2, 5.2), (Y_CL[1] + 0.2, 5.2))]
        mb.face(q, 0)
        sc.unique("courette", mb)
        return
    mb = MB(["facade_ext"])
    box(mb, 12.5, 13.2, -8.0, 30.0, -0.5, 4.2)                      # facade en face de la rue de Chartres
    box(mb, -7.5, -6.8, -8.0, 30.0, -0.5, 2.4)                      # facade en face de la rue Saint-Louis
    box(mb, -7.5, 13.2, -0.5, 0.0, -0.8, -0.3)                       # chaussee (presque cachee)
    sc.unique("exterieur", mb)
    mb = MB(["cour"], ferme=False)
    q = [mb.add((x, Y_FIN + 2.6, z)) for x, z in ((0.5, -0.2), (6.3, -0.2), (6.3, 5.5), (0.5, 5.5))]
    mb.face(q, 0)
    sc.unique("cour_lumineuse", mb)
    # la cour : plantes en pots (placees avec le mobilier)


# ----------------------------------------------------------------------- bouteilles
BOUTEILLES = {
    "vin": ([(0, 0), (0.034, 0), (0.036, 0.02), (0.036, 0.17), (0.03, 0.205), (0.013, 0.24), (0.013, 0.30), (0.016, 0.305), (0.016, 0.318), (0, 0.318)],
            [0, 0, 1, 0, 0, 0, 2, 2, 2]),
    "rhum": ([(0, 0), (0.048, 0), (0.05, 0.02), (0.05, 0.12), (0.04, 0.15), (0.018, 0.18), (0.018, 0.23), (0.021, 0.235), (0.021, 0.25), (0, 0.25)],
             [0, 0, 1, 0, 0, 0, 2, 2, 2]),
    "mince": ([(0, 0), (0.03, 0), (0.032, 0.015), (0.032, 0.20), (0.027, 0.235), (0.012, 0.27), (0.012, 0.31), (0.015, 0.315), (0.015, 0.325), (0, 0.325)],
              [0, 0, 1, 0, 0, 0, 2, 2, 2]),
    "plate": ([(0, 0), (0.044, 0), (0.046, 0.015), (0.046, 0.12), (0.038, 0.14), (0.016, 0.16), (0.016, 0.2), (0.02, 0.204), (0.02, 0.22), (0, 0.22)],
              [0, 0, 1, 0, 0, 0, 2, 2, 2]),
    "carafe": ([(0, 0), (0.05, 0), (0.058, 0.04), (0.056, 0.11), (0.03, 0.16), (0.018, 0.19), (0.018, 0.24), (0.028, 0.26), (0.03, 0.29), (0.0, 0.30)],
               [0, 0, 0, 0, 0, 0, 0, 0, 0]),
}
TEINTES = [(0.04, 0.22, 0.07, 1), (0.40, 0.17, 0.02, 1), (0.75, 0.80, 0.72, 1), (0.08, 0.14, 0.40, 1), (0.40, 0.05, 0.04, 1),
           (0.30, 0.12, 0.02, 1), (0.55, 0.40, 0.06, 1), (0.05, 0.05, 0.05, 1)]


def bouteilles(sc):
    for nom, (prof, segm) in BOUTEILLES.items():
        mb = MB(["verre_bouteille", "etiquette", "bouchon"], lisse=True)
        lathe(mb, prof, 0, 0, 0, 12, 0, seg_mats=segm)
        sc.maillage("bt_" + nom, mb)


def buste(sc):
    mb = MB(["platre"], lisse=True)
    lathe(mb, [(0, 0), (0.1, 0), (0.1, 0.03), (0.085, 0.04), (0.085, 0.05), (0, 0.05)], 0, 0, 0, 12, 0)                    # socle
    lathe(mb, [(0, 0.05), (0.08, 0.06), (0.13, 0.11), (0.12, 0.17), (0.07, 0.21), (0.03, 0.23), (0, 0.23)], 0, 0, 0, 14, 0, sx=1.0, sy=0.62)   # torse
    lathe(mb, [(0, 0.20), (0.032, 0.20), (0.03, 0.27), (0, 0.27)], 0, 0, 0, 10, 0)                                         # cou
    tete = [(0, 0.255), (0.045, 0.265), (0.062, 0.30), (0.06, 0.34), (0.045, 0.375), (0.0, 0.39)]
    lathe(mb, tete, 0, 0, 0, 14, 0, sx=0.95, sy=1.1)
    lathe(mb, [(0, 0.36), (0.12, 0.365), (0.115, 0.385), (0.07, 0.40), (0.0, 0.405)], 0, 0, 0, 14, 0, sx=1.0, sy=0.55)      # coiffe
    sc.maillage("buste", mb)


# ----------------------------------------------------------------------- arriere-bar
def arriere_bar(sc):
    ab = PLAN["arriere_bar"]
    y0, y1 = ab["y"]
    xp = ab["x_profondeur"]
    zs = ab["socle"]["hauteur"]
    ent = ab["arcade"]["entablement"]
    mb = MB(["acajou", "acajou_sombre", "laiton", "plan_noir"])
    # socle et panneaux
    box(mb, 0.0, xp, y0, y1, 0.0, zs, 0)
    n = ab["socle"]["panneaux"]
    pas = (y1 - y0) / n
    for i in range(n):
        box(mb, xp, xp + 0.022, y0 + i * pas + 0.06, y0 + (i + 1) * pas - 0.06, 0.1, zs - 0.12, 1)
        box(mb, xp, xp + 0.035, y0 + i * pas + 0.04, y0 + (i + 1) * pas - 0.04, 0.07, 0.1, 0)
        box(mb, xp, xp + 0.035, y0 + i * pas + 0.04, y0 + (i + 1) * pas - 0.04, zs - 0.12, zs - 0.09, 0)
    for i in range(n):                          # tiroirs : une bande de deux tiroirs a poignees de laiton sur chaque panneau
        ya_, yb_ = y0 + i * pas + 0.09, y0 + (i + 1) * pas - 0.09
        ym = 0.5 * (ya_ + yb_)
        for zt0, zt1 in ((zs - 0.34, zs - 0.2), (zs - 0.18, zs - 0.06)):
            box(mb, xp + 0.02, xp + 0.05, ya_, yb_, zt0, zt1, 0)
            box(mb, xp + 0.05, xp + 0.056, ya_ + 0.025, yb_ - 0.025, zt0 + 0.02, zt1 - 0.02, 1)
            tube(mb, [(xp + 0.056, ym - 0.04, 0.5 * (zt0 + zt1)), (xp + 0.075, ym - 0.04, 0.5 * (zt0 + zt1)), (xp + 0.075, ym + 0.04, 0.5 * (zt0 + zt1)),
                      (xp + 0.056, ym + 0.04, 0.5 * (zt0 + zt1))], 0.006, 5, 2)
    box(mb, 0.0, xp + 0.12, y0 - 0.05, y1 + 0.05, zs, zs + 0.06, 0)                                     # plan de travail
    box(mb, 0.0, xp + 0.04, y0 - 0.03, y1 + 0.03, 0.0, 0.1, 1)                                         # plinthe
    # arcade
    z_arc0 = zs + 0.06
    colonnes = []
    for t in ab["arcade"]["travees"]:
        ua, ub = t["y"]
        if t["genre"] == "pilastre":
            box(mb, 0.28, xp, ua, ub, z_arc0, ent["z"][0], 0)
            box(mb, 0.26, xp + 0.04, ua - 0.02, ub + 0.02, z_arc0, z_arc0 + 0.1, 0)
            box(mb, 0.26, xp + 0.04, ua - 0.02, ub + 0.02, ent["z"][0] - 0.12, ent["z"][0], 0)
        elif t["genre"] == "colonne":
            colonnes.append(0.5 * (ua + ub))
        else:
            cx, a = 0.5 * (ua + ub), 0.5 * (ub - ua)
            arche(mb, PX, cx, a, t["naissance"], t["fleche"], ent["z"][0], 0.28, xp, 0, 1)
            # archivolte moulurée : tube le long du bord de l'arc, sur la face avant
            chemin = [(xp + 0.012, cx - a, z_arc0), (xp + 0.012, cx - a, t["naissance"])]
            for k in range(1, 20):
                th = math.pi * (1 - k / 20)
                chemin.append((xp + 0.012, cx + (a + 0.03) * math.cos(th), t["naissance"] + (t["fleche"] + 0.03) * math.sin(th)))
            chemin += [(xp + 0.012, cx + a, t["naissance"]), (xp + 0.012, cx + a, z_arc0)]
            tube(mb, chemin, 0.02, 6, 0)
            # tablettes
            for zt in ab["etageres_z"]:
                ra = t["fleche"]
                dz = max(0.0, zt - t["naissance"])
                demi = a * math.sqrt(max(0.0, 1 - (dz / ra) ** 2)) if ra > dz else 0.0
                if demi > 0.2:
                    box(mb, 0.04, xp - 0.04, cx - demi, cx + demi, zt, zt + 0.025, 0)
    # demi-colonnes tournees a chapiteau de chaque cote des arcs, en saillie sur la face avant
    prof_d = [(0, 0), (0.095, 0), (0.095, 0.04), (0.07, 0.07), (0.058, 0.12), (0.062, 0.4), (0.052, 0.85), (0.05, 1.3), (0.056, 1.75), (0.064, 2.0),
              (0.072, 2.06), (0.10, 2.1), (0.115, 2.15), (0.115, 2.22), (0, 2.22)]
    for t_ in ab["arcade"]["travees"]:
        if t_["genre"] != "arc":
            continue
        cxa, aa = 0.5 * (t_["y"][0] + t_["y"][1]), 0.5 * (t_["y"][1] - t_["y"][0])
        for s_ in (-1, 1):
            lathe(mb, prof_d, xp + 0.065, cxa + s_ * (aa + 0.06), z_arc0, 14, 0)
    # colonnes tournees (fut, base, chapiteau)
    prof = [(0, 0), (0.115, 0), (0.115, 0.03), (0.085, 0.05), (0.075, 0.1), (0.078, 0.35), (0.07, 0.9), (0.065, 1.4), (0.07, 1.9), (0.078, 2.05), (0.08, 2.1),
            (0.11, 2.14), (0.125, 2.18), (0.125, 2.24), (0, 2.24)]
    for yc in colonnes:
        lathe(mb, prof, 0.42, yc, z_arc0, 14, 0)
    # entablement : architrave, frise, denticules, corniche
    ya, yb = y0 - 0.1, y1 + 0.1
    box(mb, 0.24, xp + 0.04, ya, yb, ent["z"][0], ent["z"][0] + 0.15, 0)
    box(mb, 0.26, xp, ya, yb, ent["z"][0] + 0.15, ent["z"][0] + 0.4, 0)
    box(mb, 0.24, xp + 0.04, ya, yb, ent["z"][0] + 0.4, ent["z"][0] + 0.44, 0)
    dn = ent["denticules"]
    y = ya + 0.03
    while y < yb - 0.05:
        box(mb, xp + 0.04, xp + 0.04 + dn["taille"], y, y + dn["taille"], ent["z"][0] + 0.44, ent["z"][0] + 0.44 + dn["taille"] * 1.2, 0)
        y += dn["pas"]
    box(mb, 0.0, xp + ent["saillie_corniche"], ya - 0.03, yb + 0.03, ent["z"][0] + 0.44 + dn["taille"] * 1.2, ent["z"][1] - 0.04, 0)
    box(mb, 0.0, xp + ent["saillie_corniche"] + 0.04, ya - 0.04, yb + 0.04, ent["z"][1] - 0.04, ent["z"][1], 0)
    # repose-pieds etc. : comptoir de service pres de la porte (pas de modele plus fin)
    sc.unique("arriere_bar", mb)
    # bouteilles : etageres de chaque arc, plan de travail
    # objets d'etagere : cloches de verre, bocaux, seaux a glace, pyramides de verres, cruches
    md = MB(["verre_bouteille", "laiton", "acajou_sombre", "bouchon"], lisse=True)
    lathe(md, [(0, 0), (0.09, 0), (0.09, 0.015), (0.08, 0.02), (0.075, 0.2), (0.05, 0.27), (0.01, 0.3), (0, 0.31)], 0, 0, 0, 14, 0)
    sc.maillage("deco_cloche", md)
    md = MB(["verre_bouteille", "laiton", "acajou_sombre", "bouchon"], lisse=True)
    lathe(md, [(0, 0), (0.07, 0), (0.075, 0.01), (0.075, 0.2), (0.06, 0.22), (0.06, 0.235), (0.0, 0.235)], 0, 0, 0, 14, 0)
    lathe(md, [(0, 0.235), (0.065, 0.235), (0.065, 0.25), (0.02, 0.26), (0.015, 0.285), (0.0, 0.29)], 0, 0, 0, 12, 1)
    sc.maillage("deco_bocal", md)
    md = MB(["laiton", "acajou_sombre"], lisse=True)
    lathe(md, [(0, 0), (0.08, 0), (0.1, 0.22), (0.11, 0.24), (0.095, 0.24), (0.0, 0.2)], 0, 0, 0, 14, 0)
    sc.maillage("deco_seau", md)
    md = MB(["verre_bouteille"], lisse=True)
    for k, (zz, rr) in enumerate(((0.0, 0.04), (0.1, 0.04), (0.2, 0.04))):
        lathe(md, [(0, zz), (0.025, zz), (rr - 0.005, zz + 0.002), (rr, zz + 0.1), (rr - 0.003, zz + 0.1), (rr - 0.008, zz + 0.012), (0, zz + 0.008)], 0, 0, 0, 12, 0)
    sc.maillage("deco_verres", md)
    md = MB(["acajou_sombre", "laiton"], lisse=True)
    lathe(md, [(0, 0), (0.07, 0), (0.1, 0.1), (0.07, 0.22), (0.05, 0.26), (0.06, 0.3), (0.0, 0.3)], 0, 0, 0, 14, 0)
    sc.maillage("deco_cruche", md)
    DECOS = ["deco_cloche", "deco_bocal", "deco_seau", "deco_verres", "deco_cruche"]
    rnd = random.Random(21)
    bt = ab["bouteilles"]
    noms = list(BOUTEILLES)
    placees = 0
    for t in ab["arcade"]["travees"]:
        if t["genre"] != "arc":
            continue
        cx, a = 0.5 * (t["y"][0] + t["y"][1]), 0.5 * (t["y"][1] - t["y"][0])
        for zt in ab["etageres_z"]:
            for rang in range(bt["rangs"]):
                xb = 0.14 + 0.2 * rang
                zb = zt + 0.025
                ztop = zb + 0.3
                dz = max(0.0, ztop - t["naissance"])
                demi = a * math.sqrt(max(0.0, 1 - (dz / (t["fleche"] + 0.001)) ** 2)) if dz < t["fleche"] else 0
                demi = min(demi, a - 0.05) - 0.06
                if demi < 0.1:
                    continue
                y = cx - demi + rnd.uniform(0, 0.03) + 0.02 * rang
                while y < cx + demi:
                    if rnd.random() < 0.13:
                        sc.objet("deco", sc.meshes[rnd.choice(DECOS)], (xb + 0.02, y + 0.06, zb), (0, 0, rnd.uniform(0, 6.28)), rnd.uniform(0.9, 1.15),
                                 rnd.choice(TEINTES))
                        y += 0.17
                        continue
                    nom = rnd.choice(noms)
                    me = sc.meshes["bt_" + nom]
                    sc.objet("bouteille", me, (xb + rnd.uniform(-0.02, 0.02), y, zb), (0, 0, rnd.uniform(0, 6.28)),
                             rnd.uniform(0.92, 1.1), rnd.choice(TEINTES))
                    placees += 1
                    y += bt["pas"] * rnd.uniform(0.9, 1.25) + (0.02 if nom == "carafe" else 0)
    # plan de travail
    y = y0 + 0.1
    while y < y1 - 0.1:
        if rnd.random() < HYPOTHESES["bouteilles_prob_ledge"] and abs(y - ab["caisse"]["y"]) > 0.32:
            nom = rnd.choice(noms)
            sc.objet("bouteille", sc.meshes["bt_" + nom], (rnd.choice((0.3, 0.52)), y, zs + 0.06), (0, 0, rnd.uniform(0, 6.28)), rnd.uniform(0.92, 1.1),
                     rnd.choice(TEINTES))
            placees += 1
        y += rnd.uniform(0.11, 0.26)
    # caisse enregistreuse sur le plan de travail (ecran inclinee, tiroir, clavier)
    cq = ab["caisse"]
    mc = MB(["appareil", "metal_sombre", "cour"])
    yc = cq["y"]
    box(mc, 0.12, 0.12 + cq["profondeur"], yc - cq["largeur"] / 2, yc + cq["largeur"] / 2, zs + 0.06, zs + 0.2, 1)
    box_m(mc, (0.30, yc, zs + 0.27), (0.2, cq["largeur"] - 0.02, 0.03), Matrix.Rotation(math.radians(-20), 3, "Y"), 1)
    box_m(mc, (0.19, yc, zs + 0.45), (0.025, 0.3, 0.2), Matrix.Rotation(math.radians(-12), 3, "Y"), 1)
    box_m(mc, (0.178, yc, zs + 0.45), (0.01, 0.27, 0.17), Matrix.Rotation(math.radians(-12), 3, "Y"), 2)
    box(mc, 0.17, 0.21, yc - 0.03, yc + 0.03, zs + 0.2, zs + 0.34, 0)
    sc.unique("caisse", mc)
    for bu in ab["bustes"]:
        sc.objet("buste", sc.meshes["buste"], (0.28, bu["y"], bu["z"]), (0, 0, -math.pi / 2 + rnd.uniform(-0.2, 0.2)), 1.3)
    return placees


# ---------------------------------------------------------------------------- mobilier
def mobilier_modeles(sc):
    # chaise en bois cintre : assise ronde, quatre pieds, dossier annulaire (face = +X)
    mb = MB(["bois_cintre"], lisse=True)
    r_as, h_as = 0.2, 0.46
    lathe(mb, [(0, h_as), (r_as - 0.005, h_as), (r_as, h_as - 0.012), (r_as, h_as - 0.035), (r_as - 0.015, h_as - 0.04), (0, h_as - 0.04)], 0, 0, 0, 20, 0)
    tube(mb, cercle((0, 0, h_as - 0.07), 0.165, "xy", 18), 0.013, 5, 0, True)
    tube(mb, cercle((0, 0, 0.17), 0.15, "xy", 18), 0.011, 5, 0, True)
    for sx_ in (1, -1):
        for sy in (-1, 1):
            if sx_ > 0:
                tube(mb, [(0.20, sy * 0.15, 0.0), (0.17, sy * 0.125, 0.25), (0.135, sy * 0.10, h_as - 0.02)], 0.014, 5, 0)
            else:
                pts = [(-0.23, sy * 0.15, 0.0), (-0.20, sy * 0.13, 0.25), (-0.16, sy * 0.105, h_as - 0.03), (-0.15, sy * 0.10, 0.62), (-0.18, sy * 0.085, 0.80),
                       (-0.235, sy * 0.06, 0.915)]
                tube(mb, pts, 0.0135, 5, 0)
    tube(mb, [(-0.235, 0.06, 0.915), (-0.275, 0.03, 0.93), (-0.285, 0.0, 0.935), (-0.275, -0.03, 0.93), (-0.235, -0.06, 0.915)], 0.0135, 5, 0)    # lisse haute
    tube(mb, cercle((-0.2, 0, 0.71), 0.095, "yz", 16, a0=0, a1=2 * math.pi), 0.011, 5, 0, True)                                                # anneau du dossier
    tube(mb, [(-0.17, 0.105, 0.52), (-0.225, 0.07, 0.52), (-0.245, 0.0, 0.52), (-0.225, -0.07, 0.52), (-0.17, -0.105, 0.52)], 0.011, 5, 0)
    sc.maillage("chaise", mb)
    # tabouret de bar
    mb = MB(["bois_cintre", "metal_sombre"], lisse=True)
    hs = 0.78
    lathe(mb, [(0, hs), (0.155, hs), (0.16, hs - 0.015), (0.16, hs - 0.04), (0.14, hs - 0.045), (0, hs - 0.045)], 0, 0, 0, 18, 0)
    for sx_ in (-1, 1):
        for sy in (-1, 1):
            tube(mb, [(sx_ * 0.17, sy * 0.17, 0.0), (sx_ * 0.12, sy * 0.12, hs - 0.04)], 0.016, 5, 0)
    tube(mb, cercle((0, 0, 0.28), 0.15, "xy", 16), 0.011, 5, 1, True)
    sc.maillage("tabouret", mb)
    # table ronde : plateau de bois et pied de fonte a socle evase
    mb = MB(["bois_table", "fonte"], lisse=True)
    lathe(mb, [(0, 0.715), (0.395, 0.715), (0.4, 0.725), (0.4, 0.745), (0.39, 0.752), (0, 0.752)], 0, 0, 0, 28, 0)
    lathe(mb, [(0, 0), (0.25, 0), (0.255, 0.012), (0.22, 0.04), (0.1, 0.1), (0.058, 0.2), (0.045, 0.3), (0.042, 0.62), (0.07, 0.675), (0.08, 0.71), (0, 0.715)], 0, 0, 0, 18, 1)
    sc.maillage("table", mb)
    # verre
    mb = MB(["verre_bouteille"], lisse=True)
    lathe(mb, [(0, 0.004), (0.028, 0.004), (0.033, 0.12), (0.03, 0.12), (0.026, 0.01), (0, 0.01)], 0, 0, 0, 10, 0)
    sc.maillage("verre", mb)
    mb = MB(["terre", "plante"], lisse=True)
    lathe(mb, [(0, 0), (0.15, 0), (0.2, 0.3), (0.21, 0.32), (0.18, 0.32), (0, 0.30)], 0, 0, 0, 12, 0)
    rp = random.Random(5)
    for k in range(14):                       # palmes : arcs qui s'elevent puis retombent
        a = 2 * math.pi * k / 14 + rp.uniform(-0.2, 0.2)
        L = rp.uniform(0.7, 1.15)
        pts = [(0.03 * math.cos(a), 0.03 * math.sin(a), 0.3)]
        for i in range(1, 7):
            t = i / 6
            rad = L * 0.75 * t
            z = 0.32 + L * (1.05 * t - 0.95 * t * t) + 0.25
            pts.append((rad * math.cos(a), rad * math.sin(a), z))
        tube(mb, pts, [0.012 - 0.0015 * i for i in range(7)], 5, 1)
        for i in range(2, 7):                 # folioles : petites lames le long de la palme
            p = Vector(pts[i])
            for sg in (-1, 1):
                q = p + Vector((-math.sin(a) * sg, math.cos(a) * sg, -0.35)).normalized() * 0.16
                tube(mb, [p, q], [0.006, 0.002], 4, 1)
    sc.maillage("plante_pot", mb)


def disposer_tables(sc):
    tc = PLAN["tables_chaises"]
    rnd = random.Random(tc["graine"])
    positions = []
    for y in (1.3, 3.0, 4.7, 6.2):                    # salle avant
        for x in (2.4, 4.1, 5.8):
            if y == 1.3 and x > 5.0:                      # v3 : le passage de l'entree d'angle (x de 5,5 a 6,8, mur du bout)
                continue
            positions.append((x, y))
    for y in (9.6, 11.1, 12.6, 14.0):                 # salle du bar, cote rue
        for x in (4.4, 5.9):
            positions.append((x, y))
    positions = positions[: tc["nombre_tables"]]
    sc.sieges = []
    for (x, y) in positions:
        sc.objet("table", sc.meshes["table"], (x, y, 0.0), (0, 0, rnd.uniform(0, 6.28)), 1.0)
        n = rnd.choice((2, 3, 3, 4))
        a0 = rnd.uniform(0, 6.28)
        for k in range(n):
            a = a0 + k * 2 * math.pi / n + rnd.uniform(-0.25, 0.25)
            d = 0.52 + rnd.uniform(0.0, 0.08)
            cx_, cy_ = x + d * math.cos(a), y + d * math.sin(a)
            if cx_ > LARGEUR - 0.25 or cx_ < 0.8 or cy_ > Y_MF[0] - 0.9 or cy_ < 0.5 or Y_CL[0] - 0.1 < cy_ < Y_CL[1] + 0.1 or (cy_ > Y_CL[1] and cx_ < 2.4):
                continue
            if cx_ > LARGEUR - 0.95 and any(abs(cy_ - o) < 0.95 for o in PORTES_OUVERTES):      # v3 : vantaux ouverts des portes-fenetres de la rue
                continue
            if VANTAUX_A_PART and cx_ > LARGEUR - 0.6 and any(abs(cy_ - o) < 0.75 for o in PLAN["portes_fenetres_rue"]["centres_y"]):
                continue                                  # vantaux ouvrables : place pour les ouvrir (0,5 m dans la salle)
            if cy_ < 1.4 and cx_ > 5.2:
                continue
            rz = a + math.pi + rnd.uniform(-0.12, 0.12)
            sc.objet("chaise", sc.meshes["chaise"], (cx_, cy_, 0.0), (0, 0, rz), 1.0)
            sc.sieges.append(("chaise", cx_, cy_, rz))
        if rnd.random() < 0.7:
            sc.objet("verre", sc.meshes["verre"], (x + rnd.uniform(-0.2, 0.2), y + rnd.uniform(-0.2, 0.2), 0.752), (0, 0, 0), 1.0, (0.8, 0.85, 0.8, 1))
    # tabourets du comptoir (face au comptoir, a x = 2,58)
    cy0 = PLAN["comptoir"]["y"][0]
    for i in range(8):
        y = cy0 + 0.5 + 0.62 * i
        sc.objet("tabouret", sc.meshes["tabouret"], (2.58, y, 0.0), (0, 0, math.pi + rnd.uniform(-0.3, 0.3)), 1.0)
        sc.sieges.append(("tabouret", 2.58, y, math.pi))
    # arriere-salle
    ar = PLAN["arriere_salle"]
    for (x, y) in ar["tables"]:
        sc.objet("table", sc.meshes["table"], (x, y, 0.0), (0, 0, rnd.uniform(0, 6.28)), 1.0)
        n = rnd.choice((3, 4))
        a0 = rnd.uniform(0, 6.28)
        for k in range(n):
            a = a0 + k * 2 * math.pi / n
            cx_, cy_ = x + 0.55 * math.cos(a), y + 0.55 * math.sin(a)
            if not (0.5 < cx_ < 6.4 and Y_MF[1] + 0.15 < cy_ < Y_FIN - 0.2) or (cx_ < 1.9 and cy_ > Y_FIN - 1.1):
                continue
            sc.objet("chaise", sc.meshes["chaise"], (cx_, cy_, 0.0), (0, 0, a + math.pi), 1.0)
            sc.sieges.append(("chaise", cx_, cy_, a + math.pi))
        sc.objet("verre", sc.meshes["verre"], (x + 0.1, y, 0.752), (0, 0, 0), 1.0, (0.8, 0.85, 0.8, 1))
    # plantes en pots
    plantes = ((0.55, 17.1, 1.0), (6.25, 16.95, 0.9)) if VILLE else ((0.55, 16.5, 1.0), (6.25, 16.3, 0.9), (0.55, 20.3, 1.1), (6.25, 20.2, 1.0), (3.0, 20.3, 0.8), (2.7, Y_FIN + 1.7, 1.8), (4.3, Y_FIN + 1.4, 1.6))
    for (x, y, k) in plantes:
        sc.objet("plante_pot", sc.meshes["plante_pot"], (x, y, 0.0), (0, 0, rnd.uniform(0, 6.28)), k)


def mannequins_modeles(sc):
    """Figurants neutres (variante de rendu seulement) : volumes simples, sans visage, couleur de vetement par la couleur d'objet."""
    mb = MB(["mannequin", "platre"], lisse=True)
    for sy in (-1, 1):
        box_m(mb, (0.15, sy * 0.1, 0.56), (0.56, 0.17, 0.13), Matrix.Identity(3), 0)                       # cuisse
        tube(mb, [(0.4, sy * 0.1, 0.5), (0.42, sy * 0.1, 0.06)], 0.052, 8, 0)                              # jambe
        box_m(mb, (0.5, sy * 0.1, 0.03), (0.22, 0.1, 0.06), Matrix.Identity(3), 0)                         # pied
        tube(mb, [(-0.04, sy * 0.2, 1.05), (0.12, sy * 0.23, 0.8), (0.38, sy * 0.17, 0.78)], 0.04, 8, 0)    # bras
        lathe(mb, [(0, 0), (0.04, 0), (0.04, 0.09), (0, 0.09)], 0.4, sy * 0.17, 0.74, 8, 1)               # main
    lathe(mb, [(0, 0.55), (0.12, 0.55), (0.15, 0.65), (0.165, 0.85), (0.17, 1.0), (0.14, 1.1), (0.06, 1.14), (0, 1.14)], -0.05, 0.0, 0.0, 14, 0, sx=0.8, sy=1.5)
    tube(mb, [(-0.04, 0, 1.1), (-0.03, 0, 1.2)], 0.04, 8, 1)
    lathe(mb, [(0, 1.1), (0.075, 1.12), (0.095, 1.2), (0.085, 1.29), (0.04, 1.34), (0, 1.35)], -0.02, 0.0, 0.0, 12, 1, sx=0.95, sy=0.9)
    sc.maillage("assis", mb)
    mb = MB(["mannequin", "platre"], lisse=True)
    for sy in (-1, 1):
        tube(mb, [(0, sy * 0.1, 0.92), (0, sy * 0.1, 0.05)], 0.065, 8, 0)
        box_m(mb, (0.08, sy * 0.1, 0.03), (0.26, 0.11, 0.06), Matrix.Identity(3), 0)
        tube(mb, [(0, sy * 0.22, 1.42), (0.02, sy * 0.24, 1.15), (0.2, sy * 0.2, 1.0)], 0.04, 8, 0)
        lathe(mb, [(0, 0), (0.04, 0), (0.04, 0.09), (0, 0.09)], 0.2, sy * 0.2, 0.95, 8, 1)
    lathe(mb, [(0, 0.85), (0.14, 0.85), (0.17, 1.0), (0.18, 1.25), (0.15, 1.45), (0.06, 1.5), (0, 1.5)], 0, 0, 0, 14, 0, sx=0.8, sy=1.5)
    tube(mb, [(0, 0, 1.45), (0, 0, 1.56)], 0.04, 8, 1)
    lathe(mb, [(0, 1.5), (0.075, 1.52), (0.095, 1.6), (0.085, 1.69), (0.04, 1.74), (0, 1.75)], 0, 0, 0, 12, 1, sx=0.95, sy=0.9)
    sc.maillage("debout", mb)


def figurants(sc):
    rnd = random.Random(77)
    palette = [(0.02, 0.02, 0.025, 1), (0.75, 0.72, 0.68, 1), (0.55, 0.08, 0.06, 1), (0.10, 0.18, 0.40, 1), (0.85, 0.80, 0.70, 1), (0.25, 0.28, 0.20, 1),
               (0.60, 0.30, 0.10, 1), (0.8, 0.5, 0.55, 1), (0.30, 0.30, 0.34, 1)]
    n = 0
    for kind, x, y, rz in sc.sieges:
        if rnd.random() > (0.55 if kind == "chaise" else 0.6):
            continue
        if any(math.hypot(x - ex, y - ey) < 1.4 for ex, ey in EVITER):          # pas de figurant dans l'objectif
            continue
        z0 = 0.0 if kind == "chaise" else 0.32
        sc.objet("figurant", sc.meshes["assis"], (x - 0.02 * math.cos(rz), y - 0.02 * math.sin(rz), z0), (0, 0, rz), rnd.uniform(0.94, 1.06), rnd.choice(palette))
        n += 1
    cy0, cy1 = PLAN["comptoir"]["y"]
    for y in (cy0 + 1.3, cy0 + 3.6):
        sc.objet("barman", sc.meshes["debout"], (0.95, y, 0.0), (0, 0, 0.0), 1.0, (0.88, 0.86, 0.82, 1))
        n += 1
    return n

def comptoirs(sc):
    c = PLAN["comptoir"]
    x0, x1 = c["x"]
    y0, y1 = c["y"]
    h = c["hauteur"]
    ep = c["epaisseur_plateau"]
    mb = MB(["acajou", "acajou_sombre", "laiton", "plan_noir"])
    box(mb, x0, x1, y0, y1, 0.0, h - ep, 0)
    box(mb, x0 - 0.05, x1 + 0.1, y0 - 0.06, y1 + 0.06, h - ep, h, 1)
    box(mb, x1 + 0.1 - 0.03, x1 + 0.1, y0 - 0.06, y1 + 0.06, h - ep - 0.03, h - ep, 0)
    pas = c["panneaux"]["pas"]
    y = y0 + 0.05
    while y + pas < y1:
        box(mb, x1, x1 + 0.025, y + 0.05, y + pas - 0.05, 0.12, 0.12 + c["panneaux"]["hauteur"] - 0.1, 1)
        box(mb, x1, x1 + 0.04, y + 0.03, y + pas - 0.03, 0.08, 0.12, 0)
        y += pas
    box(mb, x1, x1 + 0.04, y0, y1, 0.0, 0.08, 1)
    # repose-pieds
    xr = x1 + 0.17
    tube(mb, [(xr, y0 + 0.03, c["repose_pieds_z"]), (xr, y1 - 0.03, c["repose_pieds_z"])], 0.026, 8, 2)
    yy = y0 + 0.3
    while yy < y1:
        tube(mb, [(x1, yy, c["repose_pieds_z"]), (xr, yy, c["repose_pieds_z"])], 0.013, 6, 2)
        yy += 1.2
    sc.unique("comptoir", mb)



# ---------------------------------------------------------------- luminaires
def luminaire_modeles(sc):
    lan = PLAN["luminaires"]["lanterne"]
    h, r = lan["hauteur"], lan["diametre"] / 2
    mb = MB(["laiton", "verre_lanterne", "bougie", "flamme"], lisse=False)
    lathe(mb, [(0, 0.0), (0.018, 0.0), (0.02, -0.03), (0.05, -0.05), (r * 0.9, -0.1), (r + 0.01, -0.115), (r * 0.2, -0.12), (0, -0.12)], 0, 0, 0, 12, 0)   # coiffe
    tube(mb, cercle((0, 0, 0.03), 0.03, "xz", 8), 0.007, 5, 0, True)                                                                                         # anneau
    zb = -h
    lathe(mb, [(0, zb - 0.04), (0.03, zb - 0.04), (0.04, zb), (r, zb + 0.07), (r + 0.01, zb + 0.09), (0.0, zb + 0.09)], 0, 0, 0, 12, 0)                    # fond
    for k in range(6):
        a = 2 * math.pi * k / 6
        tube(mb, [(r * math.cos(a), r * math.sin(a), zb + 0.09), (r * math.cos(a), r * math.sin(a), -0.115)], 0.0085, 5, 0)
    for k in range(6):
        a0, a1 = 2 * math.pi * k / 6, 2 * math.pi * (k + 1) / 6
        p = [mb.add((r * math.cos(a) * 0.985, r * math.sin(a) * 0.985, z)) for a, z in ((a0, zb + 0.09), (a1, zb + 0.09), (a1, -0.115), (a0, -0.115))]
        uvq = [(0, 0), (1, 0), (1, 1), (0, 1)]
        mb.face(p, 1, uvq)
        mb.face(p[::-1], 1, uvq[::-1])
    tube(mb, cercle((0, 0, zb + 0.2), r + 0.002, "xy", 18), 0.006, 4, 0, True)
    tube(mb, cercle((0, 0, -0.125), r + 0.012, "xy", 18), 0.007, 5, 0, True)
    tube(mb, cercle((0, 0, zb + 0.1), r + 0.012, "xy", 18), 0.007, 5, 0, True)
    # volutes de laiton aux six montants (spirale dans le plan radial), fleuron, pendeloque
    for k in range(6):
        a = 2 * math.pi * k / 6
        ca, sa = math.cos(a), math.sin(a)
        for sgn in (1, -1):
            pts = []
            for i in range(10):
                t = i / 9.0
                rad = r + 0.012 + 0.04 * math.sin(t * math.pi * 1.2)
                z = -0.2 + sgn * (0.02 + 0.06 * t) if sgn > 0 else zb + 0.2 - (0.02 + 0.06 * t)
                tang = (a + sgn * 0.17 * math.sin(t * 3.0))
                pts.append((rad * math.cos(tang), rad * math.sin(tang), z))
            tube(mb, pts, 0.0045, 4, 0, False, False)
    lathe(mb, [(0, 0.055), (0.012, 0.04), (0.02, 0.03), (0.012, 0.015), (0.0, 0.0)], 0, 0, 0.0, 8, 0)
    lathe(mb, [(0, zb - 0.04), (0.012, zb - 0.045), (0.02, zb - 0.07), (0.012, zb - 0.095), (0, zb - 0.105)], 0, 0, 0, 8, 0)
    for k in range(lan["bougies"]):
        a = 2 * math.pi * k / lan["bougies"] + 0.5
        bx, by = 0.06 * math.cos(a), 0.06 * math.sin(a)
        lathe(mb, [(0, zb + 0.09), (0.03, zb + 0.09), (0.03, zb + 0.105), (0.016, zb + 0.115), (0.013, zb + 0.13), (0.013, zb + 0.27), (0, zb + 0.27)], bx, by, 0, 8, 2)
        lathe(mb, [(0, zb + 0.27), (0.007, zb + 0.275), (0.0075, zb + 0.30), (0.003, zb + 0.322), (0, zb + 0.33)], bx, by, 0, 8, 3)
    sc.maillage("lanterne", mb)
    # chaine
    mb = MB(["metal_sombre"], lisse=True)
    tube(mb, [(0, 0, 0), (0, 0, -1.0)], 0.005, 5, 0)
    sc.maillage("chaine", mb)
    # applique : plaque ronde, bras, douille, ampoule-bougie (murale : plan du mur a y = 0, saillie vers -y)
    mb = MB(["laiton", "ampoule", "bougie"], lisse=True)
    # disque de 7,5 cm face a -y
    for k in range(16):
        a0, a1 = 2 * math.pi * k / 16, 2 * math.pi * (k + 1) / 16
        c0, c1 = mb.add((0, 0, 0)), mb.add((0, -0.032, 0))
        r0 = [mb.add((0.075 * math.cos(a), 0.0, 0.075 * math.sin(a))) for a in (a0, a1)]
        r1 = [mb.add((0.07 * math.cos(a), -0.03, 0.07 * math.sin(a))) for a in (a0, a1)]
        mb.face([r0[0], r0[1], r1[1], r1[0]], 0)
        mb.face([c1, r1[0], r1[1]], 0)
    tube(mb, [(0, -0.03, 0), (0, -0.09, 0.0), (0, -0.14, 0.05), (0, -0.15, 0.1)], 0.011, 6, 0)
    lathe(mb, [(0, 0.1), (0.022, 0.1), (0.02, 0.14), (0, 0.14)], 0, -0.15, 0.0, 8, 0)
    lathe(mb, [(0, 0.14), (0.016, 0.145), (0.02, 0.17), (0.01, 0.215), (0, 0.23)], 0, -0.15, 0.0, 10, 1)
    sc.maillage("applique", mb)
    # ventilateur de plafond : tige longue, moteur, quatre pales
    fv = PLAN["luminaires"]["ventilateur"]
    mb = MB(["metal_sombre", "bois_sombre"], lisse=True)
    lathe(mb, [(0, 0), (0.075, 0), (0.08, -0.04), (0.03, -0.06), (0, -0.06)], 0, 0, 0, 12, 0)
    tube(mb, [(0, 0, -0.04), (0, 0, -fv["tige"])], 0.012, 6, 0)
    zm = -fv["tige"]
    lathe(mb, [(0, zm + 0.01), (0.04, zm + 0.01), (0.1, zm - 0.03), (0.105, zm - 0.1), (0.07, zm - 0.14), (0.0, zm - 0.145)], 0, 0, 0, 14, 0)
    pit = math.radians(HYPOTHESES["ventilateur_pitch_deg"])
    for k in range(fv["pales"]):
        a = 2 * math.pi * k / fv["pales"]
        ca, sa = math.cos(a), math.sin(a)
        R = Matrix(((ca, -sa, 0), (sa, ca, 0), (0, 0, 1))) @ Matrix.Rotation(pit, 3, "X")     # pale : longueur selon X local, pas
        centre = Vector((ca * (0.13 + fv["envergure"] / 2 * 0.5 + 0.12), sa * (0.13 + fv["envergure"] / 2 * 0.5 + 0.12), zm - 0.1))
        box_m(mb, centre, (0.62, 0.21, 0.012), R, 1)
        # bras de fixation
        tube(mb, [(ca * 0.1, sa * 0.1, zm - 0.1), (ca * 0.2, sa * 0.2, zm - 0.1)], 0.01, 4, 0)
    sc.maillage("ventilateur", mb)
    # detecteur de fumee, enceinte
    mb = MB(["thermostat"], lisse=True)
    lathe(mb, [(0, 0), (0.055, 0), (0.055, -0.02), (0.03, -0.035), (0, -0.036)], 0, 0, 0, 12, 0)
    sc.maillage("detecteur", mb)
    mb = MB(["metal_sombre"])
    box(mb, -0.12, 0.12, -0.11, 0.0, -0.15, 0.15, 0)
    sc.maillage("enceinte", mb)


def luminaires(sc):
    L = PLAN["luminaires"]
    rnd = random.Random(33)
    lan = L["lanterne"]
    nl = 0
    for p in L["lanternes"]:
        top = p["z_haut"] - p["chaine"]
        sc.objet("chaine", sc.meshes["chaine"], (p["x"], p["y"], p["z_haut"]), (0, 0, 0), (1, 1, p["chaine"]))
        sc.objet("lanterne", sc.meshes["lanterne"], (p["x"], p["y"], top), (0, 0, rnd.uniform(0, 6.28)), 1.0)
        sc.lampe("lampe_lanterne", "POINT", (p["x"], p["y"], top - lan["hauteur"] * 0.6), HYPOTHESES["lanterne_w"], HYPOTHESES["lanterne_rgb"], 0.07)
        nl += 1
    for p in L["appliques"]:
        if p["mur"] == "gauche":
            loc, rz, ln = (0.0, p["y"], p["z"]), -math.pi / 2, (0.18, p["y"], p["z"] + 0.1)
        elif p["mur"] == "fond":
            loc, rz, ln = (p["x"], p["y"], p["z"]), 0.0, (p["x"], p["y"] - 0.18, p["z"] + 0.1)
        else:           # cloison (face avant ou arriere)
            front = p["y"] <= 0.5 * (Y_CL[0] + Y_CL[1])
            loc = (p["x"], p["y"], p["z"])
            rz = 0.0 if front else math.pi
            ln = (p["x"], p["y"] + (-0.18 if front else 0.18), p["z"] + 0.1)
        sc.objet("applique", sc.meshes["applique"], loc, (0, 0, rz), 1.0)
        sc.lampe("lampe_applique", "POINT", ln, HYPOTHESES["applique_w"], HYPOTHESES["applique_rgb"], 0.04)
    for p in L["ventilateurs"]:
        sc.objet("ventilateur", sc.meshes["ventilateur"], (p["x"], p["y"], H_SOLIVE), (0, 0, rnd.uniform(0, 6.28)), 1.0)
    for (x, y) in ((1.1, 3.0), (2.0, 12.4), (5.5, 14.2), (5.8, 9.5)):
        sc.objet("detecteur", sc.meshes["detecteur"], (x, y, H_SOLIVE), (0, 0, 0), 1.0)
    for (x, y, z, rz) in ((0.9, 14.88, 3.85, 0.0), (6.55, 9.8, 3.9, math.pi / 2)):
        sc.objet("enceinte", sc.meshes["enceinte"], (x, y, z), (0, 0, rz), 1.0)


def conduits(sc):
    C = PLAN["conduits"]
    mb = MB(["acier", "metal_sombre", "appareil"])
    for t in C["tuyaux"]:
        r = t["diametre"] / 2
        if t["axe"] == "y":
            a, b = (t["x"], t["y_de"], t["z"]), (t["x"], t["y_a"], t["z"])
            colliers = [(t["x"], y, t["z"]) for y in [t["y_de"] + 0.3 + 1.7 * i for i in range(9)] if y < t["y_a"]]
        else:
            a, b = (t["x_de"], t["y"], t["z"]), (t["x_a"], t["y"], t["z"])
            colliers = [(x, t["y"], t["z"]) for x in [t["x_de"] + 0.4 + 1.8 * i for i in range(4)] if x < t["x_a"]]
        tube(mb, [a, b], r, 8, 0)
        for c in colliers:
            tube(mb, [c, (c[0], c[1], H_SOLIVE)], 0.006, 4, 1)
            if t["axe"] == "y":
                tube(mb, [(c[0], c[1] - 0.012, c[2]), (c[0], c[1] + 0.012, c[2])], r + 0.012, 8, 1)
            else:
                tube(mb, [(c[0] - 0.012, c[1], c[2]), (c[0] + 0.012, c[1], c[2])], r + 0.012, 8, 1)
    g = C["gaine"]
    box(mb, g["x"][0], g["x"][1], g["y"][0], g["y"][1], g["z"][0], g["z"][1], 2)
    for yy in (g["y"][0] + 0.02, g["y"][1] - 0.02):
        box(mb, g["x"][0] - 0.02, g["x"][1] + 0.02, yy - 0.015, yy + 0.015, g["z"][0] - 0.02, g["z"][1] + 0.02, 2)
    # cable rouge le long d'un pan de mur : tube mince
    sc.unique("conduits", mb)


def conduits_supplementaires(sc):
    """Plafond charge comme sur les photos : chemins de cables, gaine ronde, tuyaux de cuivre et d'acier, cables noirs
    qui pendent entre les colliers, boitiers, gaines electriques blanches. Positions tirees avec une graine fixe."""
    rnd = random.Random(61)
    mb = MB(["acier", "metal_sombre", "appareil", "laiton", "platre"])
    zs = H_SOLIVE
    # chemins de cables (U en tole avec barreaux) le long de Y
    for (x, y0, y1, z) in ((3.15, 0.5, Y_CL[0] - 0.1, zs - 0.07), (5.55, Y_CL[1] + 0.2, Y_MF[0] - 0.1, zs - 0.08), (2.45, Y_MF[1] + 0.2, Y_FIN - 0.15, zs - 0.07)):
        box(mb, x - 0.11, x + 0.11, y0, y1, z - 0.045, z - 0.035, 0)
        box(mb, x - 0.11, x - 0.10, y0, y1, z - 0.045, z + 0.0, 0)
        box(mb, x + 0.10, x + 0.11, y0, y1, z - 0.045, z + 0.0, 0)
        n = int((y1 - y0) / 0.28)
        for i in range(n):
            yy = y0 + 0.14 + i * 0.28
            box(mb, x - 0.105, x + 0.105, yy - 0.006, yy + 0.006, z - 0.037, z - 0.030, 0)
        for yy in [y0 + 0.5 + 1.4 * k for k in range(int((y1 - y0) / 1.4))]:
            tube(mb, [(x, yy, z), (x, yy, zs)], 0.004, 4, 0)
        for k in range(5):                     # cables poses dedans
            xo = x - 0.08 + 0.04 * k
            tube(mb, [(xo, y0, z - 0.03 + 0.012 * (k % 2)), (xo, y1, z - 0.03 + 0.012 * (k % 2))], 0.007 + 0.002 * (k % 3), 6, 1)
    # gaine ronde a joints (acier galvanise) dans la salle d'entree, avec coude
    tube(mb, [(1.7, 0.4, zs - 0.22), (1.7, 5.4, zs - 0.22)], 0.13, 12, 0)
    for k in range(10):
        yy = 0.7 + k * 0.5
        tube(mb, [(1.7, yy - 0.012, zs - 0.22), (1.7, yy + 0.012, zs - 0.22)], 0.14, 12, 0)
    tube(mb, [(1.7, 5.4, zs - 0.22), (1.7, 5.9, zs - 0.12), (1.9, 6.3, zs - 0.0)], 0.13, 12, 0)
    # tuyaux de cuivre parallèles (paire) avec isolant noir, sur la salle du fond
    for dx, mat in ((-0.0, 3), (0.06, 1)):
        tube(mb, [(5.2 + dx, Y_MF[1] + 0.25, zs - 0.045), (5.2 + dx, Y_FIN - 0.15, zs - 0.045)], 0.014 if mat == 3 else 0.022, 8, mat)
    # grosse conduite d'eau en travers du bar, en X, avec un coude vers le haut
    tube(mb, [(0.15, 11.6, zs - 0.09), (6.5, 11.6, zs - 0.09)], 0.04, 10, 0)
    for xx in (1.0, 2.6, 4.2, 5.8):
        tube(mb, [(xx, 11.6, zs - 0.09), (xx, 11.6, zs)], 0.005, 4, 1)
        tube(mb, [(xx, 11.585, zs - 0.09), (xx, 11.615, zs - 0.09)], 0.05, 10, 1)
    # gaines electriques blanches avec boitiers de jonction
    for (x0, y0, x1, y1) in ((0.35, 1.0, 0.35, Y_CL[0] - 0.2), (6.45, Y_CL[1] + 0.2, 6.45, Y_MF[0] - 0.1), (0.3, Y_MF[1] + 0.2, 0.3, Y_FIN - 0.15)):
        tube(mb, [(x0, y0, zs - 0.02), (x1, y1, zs - 0.02)], 0.011, 6, 4)
        for k in range(4):
            f = (k + 0.5) / 4
            box_m = (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
            box(mb, box_m[0] - 0.045, box_m[0] + 0.045, box_m[1] - 0.045, box_m[1] + 0.045, zs - 0.06, zs - 0.01, 2)
    # cables noirs qui pendent en festons entre deux solives
    for _ in range(26):
        x = rnd.uniform(0.6, 6.2)
        y = rnd.uniform(0.8, Y_FIN - 0.4)
        ln = rnd.uniform(0.8, 2.4)
        sag = rnd.uniform(0.05, 0.22)
        ang = rnd.choice((0, math.pi / 2))
        pts = []
        for k in range(9):
            f = k / 8
            d = (f - 0.5) * ln
            pts.append((x + d * math.cos(ang), y + d * math.sin(ang), zs - 0.02 - sag * (1 - (2 * f - 1) ** 2)))
        tube(mb, pts, rnd.uniform(0.004, 0.008), 5, 1)
    # boitiers, transformateurs, petits projecteurs noirs
    for _ in range(9):
        x, y = rnd.uniform(0.6, 6.2), rnd.uniform(1.0, Y_FIN - 0.6)
        w = rnd.uniform(0.08, 0.2)
        box(mb, x - w, x + w, y - w * 0.7, y + w * 0.7, zs - rnd.uniform(0.06, 0.14), zs - 0.01, rnd.choice((1, 2)))
    sc.unique("conduits2", mb)


# ------------------------------------------------------------------------ cadres
def cadres(sc):
    cf = PLAN["cadres"]
    rnd = random.Random(cf["graine"])
    imgs = {"portrait": [], "paysage": []}

    def mk(nom, arr):
        h, w = arr.shape[:2]
        im = bpy.data.images.new("NAPIMG_" + nom, w, h, alpha=False)
        im.pixels.foreach_set(arr[::-1].ravel())
        im.pack()
        im.colorspace_settings.name = "sRGB"
        return MS.toile_peinte(im, nom)

    for i in range(26):
        imgs["portrait"].append(mk(f"portrait{i}", TX.portrait(i)))
    for i in range(8):
        imgs["portrait"].append(mk(f"affiche{i}", TX.affiche(i)))
    for i in range(4):
        imgs["portrait"].append(mk(f"groupe{i}", TX.photo_nb(10 + i, 150, 190)))
    for i in range(14):
        imgs["paysage"].append(mk(f"gravure{i}", TX.gravure(i)))
    for i in range(8):
        imgs["paysage"].append(mk(f"photo{i}", TX.photo_nb(i)))
    tailles = [("portrait", s) for s in cf["tailles_portrait"]] + [("paysage", s) for s in cf["tailles_paysage"]]
    b0, b1 = cf["bordure"]
    d = HYPOTHESES["epaisseur_cadre"]

    def maillage_cadre(w, h, bord):
        mb = MB(["bouchon"], ferme=True)
        W, Hh = w / 2 + bord, h / 2 + bord
        box(mb, -W, W, -d, 0.0, -Hh, -h / 2, 0)
        box(mb, -W, W, -d, 0.0, h / 2, Hh, 0)
        box(mb, -W, -w / 2, -d, 0.0, -h / 2, h / 2, 0)
        box(mb, w / 2, W, -d, 0.0, -h / 2, h / 2, 0)
        box(mb, -w / 2 - 0.006, w / 2 + 0.006, -d * 0.55, -d * 0.35, -h / 2 - 0.006, -h / 2, 0)
        return mb

    cm, pm = {}, {}
    for tnom, (w, h) in tailles:
        key = f"{tnom}_{w}_{h}"
        bord = b0 if w < 0.4 else b1
        cm[key] = sc.maillage("cadre_" + key, maillage_cadre(w, h, bord))
        cm[key].materials.clear()
        cm[key].materials.append(MS.mat("cadre"))
        mp = MB(["bouchon"], ferme=False)
        q = [mp.add(p) for p in ((-w / 2, -0.014, -h / 2), (w / 2, -0.014, -h / 2), (w / 2, -0.014, h / 2), (-w / 2, -0.014, h / 2))]
        mp.face(q, 0, [(0, 0), (1, 0), (1, 1), (0, 1)])
        pm[key] = sc.maillage("image_" + key, mp)
    arc_g, arc_d = PLAN["mur_fond"]["arcs"]
    surfaces = [
        dict(nom="gauche_avant", n=(1, 0), pos=lambda u: (0.0, u), u=(0.25, 6.85), z=(1.1, 3.95),
             trous=[(2.05, 2.35, 2.3, 2.7), (5.05, 5.35, 2.2, 2.6), (1.1, 1.9, 3.7, 4.1)], q=42),
        dict(nom="fond", n=(0, -1), pos=lambda u: (u, Y_MF[0]), u=(0.15, 6.65), z=(1.1, 3.95),
             trous=[(arc_g["x"] - 0.95, arc_g["x"] + 0.95, 0, 3.15), (arc_d["x"] - 0.95, arc_d["x"] + 0.95, 0, 3.15), (3.4, 3.8, 2.5, 3.1), (0.6, 1.2, 3.7, 4.1)], q=40),
        dict(nom="cloison_arriere", n=(0, 1), pos=lambda u: (u, Y_CL[1]), u=(0.1, 1.15), z=(1.1, 3.9), trous=[(0.4, 0.8, 2.5, 2.9)], q=12),
        dict(nom="cloison_arriere_d", n=(0, 1), pos=lambda u: (u, Y_CL[1]), u=(5.1, 6.7), z=(2.9, 3.9), trous=[], q=6),
        dict(nom="cloison_avant", n=(0, -1), pos=lambda u: (u, Y_CL[0]), u=(0.1, 1.15), z=(1.1, 3.9), trous=[(0.4, 0.8, 2.5, 2.9)], q=12),
        dict(nom="cloison_avant_d", n=(0, -1), pos=lambda u: (u, Y_CL[0]), u=(5.1, 6.7), z=(2.9, 3.9), trous=[(5.7, 6.1, 2.9, 3.4)], q=6),
        dict(nom="bout", n=(0, 1), pos=lambda u: (u, 0.0), u=(0.15, 6.7), z=(1.1, 3.95), trous=[(5.4, 6.9, 0, 3.4)] if VILLE else [], q=30),
        dict(nom="rue", n=(-1, 0), pos=lambda u: (LARGEUR, u), u=(0.0, Y_FIN - 0.1), z=(1.1, 3.95),
             trous=[(c - 0.8, c + 0.8, 0, 4.5) for c in PLAN["portes_fenetres_rue"]["centres_y"]], q=44),
        dict(nom="arriere_salle_g", n=(1, 0), pos=lambda u: (0.0, u), u=(Y_MF[1] + 0.1, Y_FIN - 0.05), z=(1.1, 3.9), trous=[], q=8),
        dict(nom="arriere_salle_fond", n=(0, -1), pos=lambda u: (u, Y_FIN), u=(0.15, 6.65), z=(1.1, 3.9),
             trous=[(PLAN["arriere_salle"]["porte_cour"]["x"] - 0.8, PLAN["arriere_salle"]["porte_cour"]["x"] + 0.8, 0, 2.6)], q=14),
    ]
    nb = 0
    couleurs = [((0.12, 0.055, 0.025, 0.0), 4), ((0.012, 0.010, 0.009, 0.0), 3), ((0.72, 0.48, 0.14, 0.9), 3), ((0.2, 0.06, 0.035, 0.0), 2), ((0.55, 0.52, 0.45, 0.0), 1)]
    poids = [c for c, w in couleurs for _ in range(w)]
    for sf in surfaces:
        rects = list(sf["trous"])
        nbs, tries = 0, 0
        n = sf["n"]
        rz = math.atan2(n[0], -n[1])      # local -Y -> n
        while nbs < sf["q"] and tries < 1800:
            tries += 1
            # gros cadres d'abord, puis on comble avec les petits
            tnom, (w, h) = rnd.choice(tailles if tries < 700 else [t for t in tailles if t[1][1] < 0.6])
            if w + 0.1 > sf["u"][1] - sf["u"][0] or h + 0.1 > sf["z"][1] - sf["z"][0]:
                continue
            bord = 0.04
            uc = rnd.uniform(sf["u"][0] + w / 2 + bord, sf["u"][1] - w / 2 - bord)
            zc = rnd.uniform(sf["z"][0] + h / 2 + bord, sf["z"][1] - h / 2 - bord)
            r = (uc - w / 2 - bord - 0.02, uc + w / 2 + bord + 0.02, zc - h / 2 - bord - 0.02, zc + h / 2 + bord + 0.02)
            if any(not (r[1] < a or r[0] > b or r[3] < c or r[2] > dd) for (a, b, c, dd) in rects):
                continue
            rects.append(r)
            key = f"{tnom}_{w}_{h}"
            x, y = sf["pos"](uc)
            tilt = rnd.uniform(-0.025, 0.025)
            sc.objet("cadre", cm[key], (x, y, zc), (0, tilt, rz), 1.0, rnd.choice(poids))
            sc.objet("image", pm[key], (x, y, zc), (0, tilt, rz), 1.0, None, rnd.choice(imgs[tnom]))
            nbs += 1
            nb += 1
    return nb


# ------------------------------------------------------------------------ monde, lumiere
def monde_et_lumiere(sc, ville=False):
    H = HYPOTHESES
    if not ville:        # en ville, le ciel et le soleil sont ceux de la ville
        w = bpy.data.worlds.get("NAP_ciel") or bpy.data.worlds.new("NAP_ciel")
        w.use_nodes = True
        bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
        bg.inputs[0].default_value = (*H["ciel_rgb"], 1.0)
        bg.inputs[1].default_value = H["ciel_force"]
        bpy.context.scene.world = w
        el = math.radians(H["soleil_elevation_deg"])
        d = Vector((-math.cos(el), -0.35 * math.cos(el), -math.sin(el)))
        so = sc.lampe("soleil", "SUN", (10, 5, 20), H["soleil_force"], H["soleil_rgb"], rot=d.to_track_quat("-Z", "Y").to_euler())
        so.data.angle = math.radians(1.0)
    dc = Y_CL[0] - 7.0                                   # v3 : tout ce qui est accroche a la cloison suit la cloison
    ici = lambda y: y < Y_FIN - 0.3                      # v3 : rien derriere le mur arriere
    # reflets chauds sous l'arcade de l'arriere-bar, eclairage de l'arriere-salle
    for yc in PLAN["fenetres_gauche_bar"]["centres_y"]:
        sc.lampe("fond_arriere_bar", "POINT", (0.3, yc, 1.9), 25.0, (1.0, 0.7, 0.4), 0.08)
    sc.lampe("arriere_salle", "POINT", (3.4, 17.5, 3.2), 120.0, (1.0, 0.68, 0.38), 0.1)
    if not ville:
        sc.lampe("arriere_salle3", "POINT", (1.8, 19.4, 2.6), 60.0, (1.0, 0.68, 0.38), 0.1)
        sc.lampe("arriere_salle2", "POINT", (3.5, 20.3, 2.2), 40.0, (0.9, 0.9, 0.7), 0.1)
    # lampes de remplissage cachees (rebonds que la caméra ne voit pas) : sous plafond, orangees, grande taille pour adoucir les ombres
    for (x, y, w) in ((3.4, 3.0, 45.0), (3.4, 5.6, 35.0), (3.4, 10.0, 55.0), (3.4, 13.0, 55.0), (3.4, 17.5, 45.0), (3.4, 19.8, 30.0),
                      (1.0, 11.4, 30.0), (5.8, 11.4, 30.0)):
        if ici(y):
            sc.lampe("remplissage", "POINT", (x, y, 3.95), w, (1.0, 0.90, 0.78), 0.35)
    # applique au-dessus de l'arc de la cloison d'entree : eclaire le dessus de la voute et le plafond
    sc.lampe("au_dessus_arc", "POINT", (3.1, 7.2 + dc, 4.0), 30.0, (1.0, 0.55, 0.20), 0.12)
    # applique jaune vif a l'angle haut de l'arc : sa lumiere frise l'intrados (griffonnages crème) et le jaunit
    sc.objet("applique_arc", sc.meshes["applique"], (4.98, 6.99 + dc, 3.35), (0, 0, 0.0), 1.15)
    sc.lampe("applique_arc", "POINT", (4.82, 6.80 + dc, 3.45), 220.0, (1.0, 0.70, 0.15), 0.05)
    sc.lampe("intrados", "POINT", (4.4, 7.5 + dc, 3.55), 200.0, (1.0, 0.72, 0.16), 0.10)
    sc.lampe("au_dessus_arc_b", "POINT", (3.1, 8.8 + dc, 4.0), 30.0, (1.0, 0.52, 0.18), 0.12)


def adapter_ville(sc):
    """v3 : met le modele a l'echelle de la ville. Le facteur kz (plan `ville`) ramene les 4,62 m de hauteur du modele a 4,11 m (le plancher du 1er
    etage de la facade est a 4,2 m) : les objets uniques (murs, plafond, solives, arriere-bar, comptoir...) sont ecrases, les objets repetes (chaises,
    tables, bouteilles, cadres, lanternes...) gardent leur taille et sont seulement deplaces ; les lampes suivent. Le decalage de sol, la rotation et la
    translation vers la facade sont ceux du parent (blender/napoleon_int.py)."""
    kz = VILLE["kz"]
    partages = {m.name for m in sc.meshes.values()}
    for ob in list(sc.col.objects) + list(sc.lum.objects):
        if ob.data is not None and ob.data.name in partages:
            ob.location.z *= kz
        elif ob.type == "LIGHT":
            ob.location.z *= kz
        else:
            ob.scale.z = kz
            ob.location.z *= kz


def construire(avec_figurants=False, ville=False):
    """ville=True (v3) : modele raccorde a la facade de la ville : pas de volets, de facade d'en face ni de ciel propre, hauteur ramenee par `kz`."""
    _griffonnages()
    sc = Scene()
    coque(sc)
    fenetres(sc, ville)
    exterieur(sc, ville)
    bouteilles(sc)
    buste(sc)
    n_bout = arriere_bar(sc)
    mobilier_modeles(sc)
    disposer_tables(sc)
    comptoirs(sc)
    luminaire_modeles(sc)
    luminaires(sc)
    conduits(sc)
    conduits_supplementaires(sc)
    n_cad = cadres(sc)
    monde_et_lumiere(sc, ville)
    if avec_figurants:
        mannequins_modeles(sc)
        print("[napoleon] figurants :", figurants(sc))
    if ville:
        adapter_ville(sc)
    print(f"[napoleon] objets : {sc.nb} ; bouteilles : {n_bout} ; cadres : {n_cad} ; maillages distincts : {len(sc.meshes)}")
    return sc


def lire_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    a = {"save": None}
    if "--save" in argv:
        a["save"] = argv[argv.index("--save") + 1]
    return a


def _griffonnages():
    """Images de griffonnages (feutre noir sur creme, feutre clair sur bois) : generees, jamais lues sur disque."""
    def mkimg(nom, arr):
        h, w = arr.shape[:2]
        im = bpy.data.images.new(nom, w, h, alpha=False)
        im.pixels.foreach_set(arr[::-1].ravel())
        im.pack()
        im.colorspace_settings.name = "sRGB"
        return im
    MS.CACHE["graf_creme"] = MS.griffonnage_uv("M_graf_creme", mkimg("NAPIMG_graf_creme", TX.griffonnages_creme()))
    MS.CACHE["graf_bois"] = MS.griffonnage("M_graf_bois", mkimg("NAPIMG_graf_bois", TX.griffonnages_bois()))


if __name__ == "__main__":
    args = lire_args()
    construire()
    if args["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=args["save"])
