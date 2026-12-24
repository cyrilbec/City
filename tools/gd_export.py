"""Quartier du Garden District (chantier M38), niveau /Game/Garden/L_GardenDistrict : quatre maisons inventées avec leurs intérieurs, grilles, jardins,
rues, voie et tramway. Maillages `gd_*` écrits à côté de ceux du bayou (import par unreal/scripts/bayou.py) ; description du quartier (copies, portes,
boîtes de collision, lampes, vie) dans out/bayou/ue/ajouts_garden.json, réunie par unreal/scripts/garden.py ; vie et tramway par le greffon VCGarden.

    blender -b --factory-startup -P tools/gd_export.py
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
from bayou_lieux import Bois          # noqa: E402  (boîtes, poutres, tubes, profils tournés)

SORTIE = RACINE / "out" / "bayou" / "ue"
TEX = RACINE / "assets" / "textures"
MEUBLES = RACINE / "assets" / "interieurs" / "models"
INTER = RACINE / "assets" / "interieurs" / "textures"

# ------------------------------------------------------------------ matières
MATIERES, NOMS = {}, []


def _facteur(f):
    """Ce que M_BTexture applique à la teinte pour une photo en gris=1 : lerp(.5, 1.45, luminance linéaire moyenne)."""
    im = bpy.data.images.load(str(f), check_existing=False)
    im.scale(64, 64)
    a = np.array(im.pixels[:], np.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(im)
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return .5 + .95 * float((a @ np.array((.35, .5, .15), np.float32)).mean())


def plafonne(nom, c):
    """Aucun blanc peint au-dessus d'un albédo de 0,6 : sous le soleil, au-delà, tout brûle."""
    k = min(1., .60 / max(c)) if min(c) > .45 and not nom.startswith(("gd_int_", "gd_porcelaine", "gd_faience", "gd_fleur")) else 1.
    return tuple(q * k for q in c)


SALI = ("gd_blanc", "gd_creme", "gd_clin", "gd_chaux", "gd_enduit", "gd_pierre", "gd_brique")


def dessin(nom, dossier, zoom, rug=1., c=(.4, .4, .4), teinte=(1., 1., 1.)):
    """Texture dessinée par tools/gd_textures.py (papier peint, parquet, tableau, pelouse) ; unie si elle manque."""
    d = SORTIE / "textures_gd" / dossier
    if not (d / "diff.png").exists():
        return uni(nom, c, .8)
    im = dict(C=str(d / "diff.png"))
    for q, f, repli in (("N", "nor.png", TEX / "painted_plaster_wall" / "nor.jpg"), ("R", "rough.png", TEX / "painted_plaster_wall" / "rough.jpg")):
        f = d / f if (d / f).exists() else repli
        if f.exists():
            im[q] = str(f)
    MATIERES[nom] = dict(genre="tex", im=im, teinte=list(teinte), gris=0., zoom=zoom, rug=rug)
    NOMS.append(nom)
    return len(NOMS) - 1


def tex(nom, dossier, c, zoom=.5, rug=-1.):
    if nom == "gd_mur_hall":                                    # hall de l'hôtel (gd_lieux) : papier rayé au lieu d'un aplat
        return dessin(nom, "gd_papier_hotel", 1., .95, c, (.85, .85, .85))
    c = plafonne(nom, c)
    d = TEX / dossier
    if (d / "diff.jpg").exists():
        MATIERES[nom] = dict(genre="tex", im=dict(C=str(d / "diff.jpg"), N=str(d / "nor.jpg"), R=str(d / "rough.jpg")), teinte=[min(1.6, q / _facteur(d / "diff.jpg")) for q in c], gris=1., zoom=zoom, rug=rug)
        if nom.startswith(SALI):
            MATIERES[nom]["crasse"] = .6
    else:
        MATIERES[nom] = dict(genre="uni", c=c, rug=.6, metal=0., emis=0.)
    NOMS.append(nom)
    return len(NOMS) - 1


def uni(nom, c, rug=.5, metal=0., emis=0.):
    if not emis and not metal:
        c = plafonne(nom, c)
    MATIERES[nom] = dict(genre="uni", c=c, rug=rug, metal=metal, emis=emis)
    NOMS.append(nom)
    return len(NOMS) - 1


def inter(nom, dossier, c, zoom=.5, gris=1.):
    """Matière des intérieurs (assets/interieurs/textures : couleur, normale DirectX, occlusion-rugosité-métal) ; unie si absente."""
    d = INTER / dossier
    C = next(iter(d.glob("*diff*.jpg")), None) or next(iter(d.glob("*col*.jpg")), None) if d.exists() else None
    if C:
        N, A = next(iter(d.glob("*nor*.jpg")), None), next(iter(d.glob("*arm*.jpg")), None)
        MATIERES[nom] = dict(genre="tex", im=dict(C=str(C), N=str(N) if N else "", A=str(A) if A else ""), teinte=[min(1.8, q / .5) for q in c], gris=gris, zoom=zoom, rug=-1.)
    else:
        MATIERES[nom] = dict(genre="uni", c=c, rug=.5, metal=0., emis=0.)
    NOMS.append(nom)
    return len(NOMS) - 1


def feuille(nom, clair, sombre, rug=.5):
    MATIERES[nom] = dict(genre="feuille", clair=clair, sombre=sombre, rug=rug, lum=(.3, .4, .08))
    NOMS.append(nom)
    return len(NOMS) - 1


BLANC = tex("gd_blanc", "white_stucco", (.74, .72, .66), .5)
CREME = tex("gd_creme", "worn_plaster_wall", (.62, .52, .34), .35)
CLIN_IVOIRE = tex("gd_clin_ivoire", "white_planks_clean", (.66, .60, .44), .6, .6)
CLIN_ROSE = tex("gd_clin_rose", "white_planks_clean", (.62, .30, .28), .6, .6)
BOISERIE = tex("gd_boiserie", "white_planks_clean", (.76, .74, .68), .8, .45)
VOLET_VERT = uni("gd_volet_vert", (.020, .060, .038), .42)
VOLET_TURQ = uni("gd_volet_turquoise", (.010, .23, .27), .4)
VOLET_NOIR = uni("gd_volet_noir", (.012, .014, .016), .35)
FER_VERT = uni("gd_fer_vert", (.030, .085, .070), .4, .5)
FER = uni("gd_fer", (.010, .010, .012), .38, .7)
PLAFOND = uni("gd_plafond_bleu", (.20, .40, .42), .55)
ARDOISE = tex("gd_ardoise", "roof_slates_03", (.13, .14, .16), .45)
ARDOISE_BRUNE = tex("gd_ardoise_brune", "roof_slates_03", (.095, .060, .048), .45)
PLANCHER = tex("gd_plancher", "weathered_planks", (.28, .25, .22), .6)
BRIQUE = tex("gd_brique", "red_brick_03", (.36, .15, .10), .6)
PAVE = tex("gd_pave_brique", "herringbone_brick", (.34, .17, .12), .55)
BITUME = tex("gd_bitume", "asphalt_02", (.075, .075, .078), .25)
BETON = tex("gd_beton", "concrete_pavement", (.40, .39, .36), .4)
HERBE = dessin("gd_pelouse", "gd_pelouse_tex", .25, 1., (.048, .078, .026), (.55, .60, .55))
VITRE = uni("gd_vitre", (.015, .022, .028), .04, .2)
VITRE_D = uni("gd_vitre_porte", (.10, .12, .12), .05, .4)
LUMIERE = uni("gd_fenetre_eclairee", (.36, .20, .08), .12, 0., 1.4)
LAITON = uni("gd_laiton", (.55, .36, .10), .25, 1.)
ACIER = uni("gd_acier", (.30, .30, .31), .3, 1.)
TRAM_VERT = uni("gd_tram_vert", (.014, .085, .040), .22)
TRAM_ROUGE = uni("gd_tram_rouge", (.26, .014, .010), .28)
TRAM_CREME = uni("gd_tram_creme", (.66, .55, .30), .35)
ACAJOU = tex("gd_acajou", "dark_wood", (.20, .075, .030), .8, .3)
BUIS = feuille("f_lierre_gd_buis", (.024, .058, .012), (.062, .105, .024))
GAZON = feuille("f_lierre_gd_herbe", (.050, .105, .020), (.105, .150, .038), .6)
FL_ROSE = feuille("f_fleur_gd_rose", (.55, .045, .20), (.72, .16, .34))
FL_BLANC = feuille("f_fleur_gd_blanc", (.80, .78, .70), (.82, .80, .62))

PARQUET = dessin("gd_int_parquet", "gd_parquet", .5, 1.3, (.20, .10, .045), (.82, .80, .78))
CARREAUX = inter("gd_int_marbre", "marble_tiles", (.55, .52, .47), .5)
MUR_HALL = dessin("gd_int_hall", "gd_papier_hall", 1., .95, (.66, .58, .42), (.85, .85, .85))
MUR_SALON = dessin("gd_int_salon", "gd_papier_salon", 1., .95, (.20, .34, .28), (.85, .85, .85))
MUR_MANGER = dessin("gd_int_manger", "gd_papier_manger", 1., .95, (.38, .10, .07), (.85, .85, .85))
MUR_CHAMBRE = dessin("gd_int_chambre", "gd_papier_chambre", 1., .95, (.36, .45, .58), (.85, .85, .85))
MUR_BUREAU = dessin("gd_int_bureau", "gd_papier_bureau", 1., .95, (.52, .38, .20), (.85, .85, .85))
TOILES = [dessin(f"gd_toile_{k}", f"gd_toile_{k}", 1., .6, (.2, .2, .15)) for k in "abc"]
VELOURS = inter("gd_int_velours", "velour_velvet", (.30, .025, .035), 1.5)
VELOURS_VERT = inter("gd_int_velours_vert", "velour_velvet", (.03, .13, .09), 1.5)
TAPIS_T = inter("gd_int_tapis", "quatrefoil_jacquard_fabric", (.36, .09, .07), 1.2)
CUIR = inter("gd_int_cuir", "brown_leather", (.22, .10, .05), 1.)
PLATRE = uni("gd_int_platre", (.70, .67, .60), .75)
MOULURE = uni("gd_int_moulure", (.74, .72, .66), .4)
LINGE = uni("gd_linge", (.72, .70, .66), .85)
IVOIRE = uni("gd_ivoire", (.70, .66, .55), .25)
LAQUE = uni("gd_laque_noire", (.006, .006, .007), .06)
PORCELAINE = uni("gd_porcelaine", (.80, .80, .78), .08)
ABATJOUR = uni("gd_abatjour", (.75, .55, .28), .7, 0., 2.2)
FEU = uni("gd_feu", (.9, .34, .06), .8, 0., 6.)
VERNIS = tex("gd_bois_verni", "dark_wood", (.32, .13, .045), 1.2, .16)
CHENE_V = tex("gd_chene_verni", "weathered_planks", (.42, .25, .10), .9, .2)
CANNAGE = uni("gd_cannage", (.45, .30, .12), .45)
NOIR_MAT = uni("gd_noir", (.008, .008, .009), .7)
PHARE = uni("gd_phare", (1., .85, .55), .1, 0., 7.)
FEU_ROUGE = uni("gd_feu_rouge", (.6, .01, .01), .2, 0., 3.)
PERLE_V = uni("gd_perle_violette", (.14, .01, .24), .12, .9)
PERLE_O = uni("gd_perle_or", (.60, .38, .04), .12, 1.)
PERLE_M = uni("gd_perle_verte", (.01, .24, .05), .12, .9)
EMAIL_BLEU = uni("gd_email_bleu", (.008, .018, .09), .12)
EMAIL_BLANC = uni("gd_email_blanc", (.75, .74, .70), .15)
PIERRE = tex("gd_pierre", "concrete_pavement", (.50, .48, .42), .8)
EAU_V = uni("gd_eau_vasque", (.010, .045, .045), .02, .3)
JET = uni("gd_eau_jet", (.55, .65, .68), .05, .2)
RACINE_M = uni("gd_racine", (.055, .038, .024), .95)
MAGNOLIA = feuille("f_lierre_gd_magnolia", (.014, .042, .012), (.040, .075, .020), .2)
BANANE = feuille("f_lierre_gd_banane", (.060, .150, .022), (.140, .230, .050), .4)
FL_ROUGE = feuille("f_fleur_gd_rouge", (.45, .004, .02), (.62, .02, .06))
FL_MAUVE = feuille("f_fleur_gd_mauve", (.30, .06, .42), (.48, .14, .55))
POIL = uni("gd_ecureuil", (.11, .075, .048), .95)
VENTRE = uni("gd_ecureuil_ventre", (.45, .38, .28), .85)

FAITS = {}
(SORTIE / "fbx").mkdir(parents=True, exist_ok=True)


GAZONS = {}                                                  # maillage -> touffes d'herbe (x, y, z, lacet, échelle), repère du maillage


def touffes(nom, B, par_m2=4.5):
    """Points tirés sur la pelouse (matière gd_pelouse), là où rien ne la recouvre : allées, margelles, rails, massifs."""
    V = np.concatenate(B.v)
    T = [(V[f[0]], V[f[k]], V[f[k + 1]], m) for f, m in zip(B.f, B.m) for k in range(1, len(f) - 1)]
    P = np.array([t[:3] for t in T], float)
    herbe = np.array([t[3] == HERBE for t in T])
    n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    A = .5 * np.linalg.norm(n, axis=1)
    plat = np.abs(n[:, 2]) > 1.6 * A                          # à peu près horizontale
    zm = P[:, :, 2].mean(1)
    autres = np.where(plat & ~herbe & (zm > -.05) & (zm < .9))[0]
    O = P[autres]
    bas, haut = O[:, :, :2].min(1), O[:, :, :2].max(1)
    r, sortie = np.random.default_rng(len(T)), []
    for i in np.where(herbe & plat & (n[:, 2] > 0) & (zm > -.3))[0]:
        a, b, c = P[i]
        k = int(A[i] * par_m2 + r.random())
        if not k:
            continue
        u, v = r.random(k), r.random(k)
        u, v = np.where(u + v > 1, 1 - u, u), np.where(u + v > 1, 1 - v, v)
        Q = a + u[:, None] * (b - a) + v[:, None] * (c - a)
        for q in Q:
            s = np.where(((bas - .06) <= q[:2]).all(1) & ((haut + .06) >= q[:2]).all(1) & (O[:, :, 2].mean(1) > q[2] + .002))[0]
            couvert = False
            for t in O[s]:
                d = [(t[(j + 1) % 3][0] - t[j][0]) * (q[1] - t[j][1]) - (t[(j + 1) % 3][1] - t[j][1]) * (q[0] - t[j][0]) for j in range(3)]
                couvert |= min(d) >= -1e-6 or max(d) <= 1e-6
            if not couvert:
                sortie.append([round(float(q[0]), 2), round(float(q[1]), 2), round(float(q[2]), 3), round(float(r.uniform(0, 6.28)), 2), round(float(r.uniform(.45, .8)), 2)])
    return sortie


def ecrit(nom, B, lisse=False):
    if not B.f:
        return
    if nom.startswith(("gd_jardin", "gd_rue")):
        GAZONS[nom] = touffes(nom, B, 4.5 if nom != "gd_rue" else 2.5)
    me = bpy.data.meshes.new(nom)
    me.from_pydata(np.concatenate(B.v).tolist(), [], B.f)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(B.uv, np.float32).ravel())
    utiles = sorted(set(B.m))
    for i in utiles:
        me.materials.append(bpy.data.materials.get("UE_" + NOMS[i]) or bpy.data.materials.new("UE_" + NOMS[i]))
    rang = {m: k for k, m in enumerate(utiles)}
    me.polygons.foreach_set("material_index", [rang[m] for m in B.m])
    if lisse:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", [.5, .5, .5, 1.] * len(me.loops))
    ob = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(ob)
    exporte(ob, nom)


def exporte(ob, nom):
    faces = len(ob.data.polygons)
    ob.modifiers.new("t", "TRIANGULATE")
    for o in bpy.context.collection.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    FAITS[nom] = faces
    bpy.data.objects.remove(ob)
    print(f"[gd] {nom} : {faces} faces", flush=True)


# ------------------------------------------------------------------ pièces
def monde(B, a, b, mat):
    """Boîte à UV en mètres projetées selon la face : les textures gardent leur échelle sur les murs, les sols et les toits."""
    x0, y0, z0 = a
    x1, y1, z1 = b
    F = (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0, 2), ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], 0, 2),
         ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], 1, 2), ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 1, 2),
         ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0, 1), ([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], 0, 1))
    for V, u, v in F:
        B.faces(V, [(0, 1, 2, 3)], [[(p[u], p[v]) for p in V]], mat)


def pan(B, P, mat):
    """Pan de toit ou pignon : quadrilatère ou triangle, UV en mètres le long de la pente."""
    P = [np.asarray(p, float) for p in P]
    u = P[1] - P[0]
    u /= np.linalg.norm(u) + 1e-9
    n = np.cross(u, P[-1] - P[0])
    v = np.cross(n, u)
    v /= np.linalg.norm(v) + 1e-9
    B.faces(P, [tuple(range(len(P)))], [[(float((p - P[0]) @ u), float((p - P[0]) @ v)) for p in P]], mat)


def feuillage(B, g, centre, rayons, n, mats, taille):
    for _ in range(n):
        while True:
            q = np.array([g.uniform(-1, 1) for _ in range(3)])
            if q @ q <= 1:
                break
        p = np.asarray(centre, float) + q * rayons
        a, l = g.uniform(0, 6.283), g.uniform(*taille)
        u, v = np.array([math.cos(a), math.sin(a), g.uniform(-.8, .8)]) * l, np.array([-math.sin(a), math.cos(a), g.uniform(-.8, .8)]) * l * .42
        B.faces([p, p + u * .5 + v, p + u, p + u * .5 - v], [(0, 1, 2, 3)], [((0, .5), (.5, 1), (1, .5), (.5, 0))], g.choice(mats))


def haie(B, g, x0, x1, y, h=.62, l=.55, z=0.):
    B.boite((x0 + .08, y - l * .32, z), (x1 - .08, y + l * .32, z + h - .12), BUIS)
    for x in np.arange(x0 + .15, x1 - .1, .25):
        feuillage(B, g, (x, y, z + h * .55), (.22, l * .55, h * .5), 170, [BUIS], (.035, .065))


def anneau(B, c, r, mat, ep=.011, n=12):
    B.tube([(c[0] + r * math.cos(a), c[1], c[2] + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, n + 1)], ep, mat, 4)


def garde_fer(B, x0, x1, y, z, mat, h=.95):
    """Garde-corps de fonte : lisses, montants, rosaces et volutes."""
    n = max(1, int((x1 - x0) / .34))
    pas = (x1 - x0) / n
    for zz, ep in ((.08, .028), (h * .80, .018), (h, .045)):
        B.poutre((x0, y, z + zz), (x1, y, z + zz), .05, ep, mat)
    for i in range(n + 1):
        B.tube([(x0 + i * pas, y, z), (x0 + i * pas, y, z + h)], .008, mat, 4)
    for i in range(n):
        cx = x0 + (i + .5) * pas
        anneau(B, (cx, y, z + h * .45), pas * .40, mat, .007, 18), anneau(B, (cx, y, z + h * .45), pas * .10, mat, .006, 8)
        anneau(B, (cx, y, z + h * .90), h * .070, mat, .005, 10)
        for k in range(4):                                  # quatre-feuilles dans la rosace
            a = k * math.pi / 2
            anneau(B, (cx + pas * .2 * math.cos(a), y, z + h * .45 + pas * .2 * math.sin(a)), pas * .11, mat, .0045, 8)
        for s in (-1, 1):
            for zz, sz in ((h * .16, 1), (h * .72, -1)):     # volutes en S
                t = np.linspace(0, 1.6 * math.pi, 14)
                B.tube([(cx + s * (pas * .30 - pas * .17 * (1 - q / 6.5) * math.cos(q)), y, z + zz + sz * pas * .17 * (1 - q / 6.5) * math.sin(q)) for q in t], .0055, mat, 4)


def dentelle(B, x, y, z, sx, mat, L=.75):
    """Écoinçon de fonte sous une galerie, du poteau vers la travée (sx = ±1)."""
    for t, r in ((.16, .13), (.40, .095), (.60, .07), (.75, .045)):
        anneau(B, (x + sx * t * L / .75, y, z - r - .03 - .25 * max(0, .30 - t)), r, mat, .009, 10)
    B.tube([(x + sx * L * u, y, z - .62 * (1 - u) ** 2 - .02) for u in np.linspace(0, 1, 9)], .014, mat, 4)
    for u in (.12, .3, .5):
        B.tube([(x + sx * L * u, y, z), (x + sx * L * u, y, z - .62 * (1 - u) ** 2)], .008, mat, 4)


def colonne(B, x, y, z0, z1, r=.17):
    H = z1 - z0
    B.boite((x - r * 1.35, y - r * 1.35, z0), (x + r * 1.35, y + r * 1.35, z0 + .14), BOISERIE)
    B.tourne(x, y, [(z0 + .14, r * 1.18), (z0 + .24, r), (z0 + H * .35, r * .99), (z1 - .30, r * .82), (z1 - .26, r * .95), (z1 - .12, r * 1.2)], BOISERIE, 20)
    B.boite((x - r * 1.3, y - r * 1.3, z1 - .12), (x + r * 1.3, y + r * 1.3, z1), BOISERIE)


def balustres(B, x0, x1, y, z, h=.85):
    B.poutre((x0, y, z + h), (x1, y, z + h), .10, .07, BOISERIE), B.poutre((x0, y, z + .09), (x1, y, z + .09), .08, .06, BOISERIE)
    for x in np.arange(x0 + .1, x1 - .05, .16):
        B.tourne(x, y, [(z + .12, .035), (z + .22, .052), (z + .36, .024), (z + h - .12, .022), (z + h - .03, .036)], BOISERIE, 8)


def vitre(V, x0, x1, y, z0, z1, mat=None):
    V.faces([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE if mat is None else mat)


def vitre_y(V, x, y0, y1, z0, z1):
    V.faces([(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE)


def fenetre(B, g, x, y, z, w, h, volet, lum=False, arc=False, V=None):
    """Haute fenêtre à six carreaux, chambranle, appui et persiennes ouvertes ; façade en y, regard vers -y. La vitre va dans V (maillage à part)."""
    vitre(B if V is None else V, x - w / 2, x + w / 2, y + .03, z, z + h)
    for s in (-1, 1):
        B.boite((x + s * (w / 2 + .09) - .09, y - .09, z - .02), (x + s * (w / 2 + .09) + .09, y + .03, z + h + .02), BOISERIE)
    B.boite((x - w / 2 - .26, y - .15, z + h), (x + w / 2 + .26, y + .03, z + h + .17), BOISERIE)
    B.boite((x - w / 2 - .30, y - .19, z + h + .17), (x + w / 2 + .30, y - .02, z + h + .22), BOISERIE)
    B.boite((x - w / 2 - .22, y - .17, z - .10), (x + w / 2 + .22, y + .03, z), BOISERIE)
    for s in (-1, 1):
        B.boite((x + s * (w / 2 - .03) - .04, y - .12, z - .22), (x + s * (w / 2 - .03) + .04, y - .04, z - .10), BOISERIE)
    B.poutre((x, y + .01, z), (x, y + .01, z + h), .045, .03, BOISERIE)
    for k in (1, 2, 3):
        B.poutre((x - w / 2, y + .01, z + h * k / 4), (x + w / 2, y + .01, z + h * k / 4), .03, .035, BOISERIE)
    if arc:
        a = np.linspace(0, math.pi, 13)
        B.tube([(x + (w / 2 + .1) * math.cos(t), y - .09, z + h + .12 + .30 * math.sin(t)) for t in a], .055, BOISERIE, 6)
    for s in (-1, 1):
        cx, wv = x + s * (w / 2 + .20 + w / 4), w / 2
        B.boite((cx - wv / 2, y - .075, z), (cx - wv / 2 + .065, y - .035, z + h), volet), B.boite((cx + wv / 2 - .065, y - .075, z), (cx + wv / 2, y - .035, z + h), volet)
        for zz in (z, z + h * .5 - .04, z + h - .08):
            B.boite((cx - wv / 2, y - .075, zz), (cx + wv / 2, y - .035, zz + .08), volet)
        for zz in np.arange(z + .11, z + h - .1, .075):
            B.poutre((cx - wv / 2 + .06, y - .05, zz), (cx + wv / 2 - .06, y - .05, zz), .055, .012, volet, roulis=.55)
        for zz in (z + .25, z + h - .3):
            B.boite((cx - s * wv / 2 - .05, y - .09, zz), (cx - s * wv / 2 + .05, y - .035, zz + .05), FER)


def porte(B, x, y, z, volet, w=1.35, h=2.9, V=None):
    """Chambranle d'une porte d'entrée (le vantail est un maillage à part, qui s'ouvre) : pilastres, imposte vitrée en éventail, fronton."""
    for s in (-1, 1):
        cx = x + s * (w / 2 + .14)
        B.boite((cx - .12, y - .14, z), (cx + .12, y + .03, z + h + .55), BOISERIE)
        B.boite((cx - .15, y - .17, z), (cx + .15, y - .02, z + .22), BOISERIE), B.boite((cx - .15, y - .17, z + h + .38), (cx + .15, y - .02, z + h + .55), BOISERIE)
        for k in (-.05, .03):
            B.boite((cx + k, y - .155, z + .3), (cx + k + .02, y - .14, z + h + .3), BOISERIE)
    vitre(B if V is None else V, x - w / 2, x + w / 2, y + .02, z + h + .06, z + h + .46, LUMIERE)
    B.boite((x - w / 2, y - .04, z + h - .02), (x + w / 2, y + .06, z + h + .08), BOISERIE)
    for k in range(-3, 4):
        B.poutre((x, y - .02, z + h + .06), (x + k * w * .155, y - .02, z + h + .46), .022, .022, BOISERIE)
    B.tube([(x + .3 * math.cos(t), y - .03, z + h + .06 + .28 * math.sin(t)) for t in np.linspace(0, math.pi, 11)], .014, BOISERIE, 5)
    B.boite((x - w / 2 - .35, y - .22, z + h + .55), (x + w / 2 + .35, y + .03, z + h + .72), BOISERIE)
    B.boite((x - w / 2 - .42, y - .28, z + h + .72), (x + w / 2 + .42, y + .03, z + h + .78), BOISERIE)


def vantail(nom, w=1.35, h=2.9):
    """Vantail d'acajou à panneaux et deux vitres ovales : charnière à l'origine, le battant vers +x."""
    B = Bois()
    B.boite((0, -.025, 0), (w, .025, .9), VERNIS), B.boite((0, -.025, h - .18), (w, .025, h), VERNIS)
    for x0, x1 in ((0, .14), (w / 2 - .06, w / 2 + .06), (w - .14, w)):
        B.boite((x0, -.025, .9), (x1, .025, h - .18), VERNIS)
    for x0 in (.14, w / 2 + .06):
        x1 = x0 + w / 2 - .20
        for y in (-.036, .036):
            B.boite((x0 + .05, y - .008, .2), (x1 - .05, y + .008, .72), VERNIS)
            B.tube([(x0 + .02, y, .12), (x1 - .02, y, .12), (x1 - .02, y, .8), (x0 + .02, y, .8), (x0 + .02, y, .12)], .008, VERNIS, 4)
        vitre(B, x0, x1, 0, .9, h - .18, VITRE_D)
        cx, cz = (x0 + x1) / 2, (h + .72) / 2
        B.tube([(cx + (x1 - x0) * .42 * math.cos(t), -.012, cz + (h - 1.3) * .5 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 25)], .016, VERNIS, 5)
        B.poutre((cx, -.012, .92), (cx, -.012, h - .2), .012, .012, LAITON), B.poutre((x0, -.012, cz), (x1, -.012, cz), .012, .012, LAITON)
    for s in (-1, 1):
        B.tube([(w - .1, s * .025, 1.12), (w - .1, s * .07, 1.12)], .012, LAITON, 8)
        B.tourne(w - .1, s * .095, [(1.085, .012), (1.10, .03), (1.12, .036), (1.14, .03), (1.155, .012)], LAITON, 10)
    B.boite((.2, -.04, .06), (w - .2, -.025, .16), LAITON)
    ecrit(nom, B)


def texte(B, chaine, c, n, h, mat):
    """Lettres en relief : centrées en c, lues de face par qui regarde contre la normale n (horizontale), de hauteur h."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = chaine, h, "CENTER", "CENTER", 3
    ob = bpy.data.objects.new("t", cu)
    bpy.context.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    n = np.asarray(n, float)
    droite = np.cross((0., 0, 1), n)
    V = [np.asarray(c, float) + droite * v.co.x + np.array((0., 0, v.co.y)) for v in me.vertices]
    F = [tuple(p.vertices) for p in me.polygons]
    if F:
        B.faces(V, F, [[(0, 0)] * len(f) for f in F], mat)
    bpy.data.objects.remove(ob), bpy.data.curves.remove(cu), bpy.data.meshes.remove(me)


def lanterne(B, x, y, z):
    B.tube([(x, y, z + .55), (x, y, z + .2)], .008, FER, 4)
    B.boite((x - .09, y - .09, z - .12), (x + .09, y + .09, z + .12), LUMIERE)
    for sx in (-1, 1):
        for sy in (-1, 1):
            B.tube([(x + sx * .11, y + sy * .11, z - .15), (x + sx * .11, y + sy * .11, z + .15)], .014, FER, 4)
    B.tourne(x, y, [(z + .15, .17), (z + .24, .06), (z + .28, .015)], FER, 4)


def fauteuil(B, x, y, z, a):
    c, s = math.cos(a), math.sin(a)
    P = lambda u, v, w: (x + c * u - s * v, y + s * u + c * v, z + w)
    for u in (-.27, .27):
        B.tube([P(u, v, .03 + .22 * (v / .5) ** 2) for v in np.linspace(-.42, .46, 7)], .022, BOISERIE, 5)
        B.tube([P(u, -.22, .05), P(u, -.22, .63)], .022, BOISERIE, 5), B.tube([P(u, .2, .05), P(u, .34, 1.12)], .024, BOISERIE, 5)
        B.tube([P(u, -.26, .64), P(u, .26, .66)], .026, BOISERIE, 5)
    for k in range(6):
        B.poutre(P(-.27, -.2 + .08 * k, .42), P(.27, -.2 + .08 * k, .42), .065, .022, BOISERIE)
    for u in (-.17, -.085, 0, .085, .17):
        B.poutre(P(u, .235, .46), P(u, .33, 1.06), .045, .015, BOISERIE)
    B.tube([P(-.27, .34, 1.1), P(0, .36, 1.15), P(.27, .34, 1.1)], .03, BOISERIE, 6)


def toit_croupe(B, x0, x1, y0, y1, z, h, mat, deb=.45):
    x0, x1, y0, y1 = x0 - deb, x1 + deb, y0 - deb, y1 + deb
    cy, r = (y0 + y1) / 2, max(0., (x1 - x0) / 2 - (y1 - y0) / 2)
    cx = (x0 + x1) / 2
    S0, S1 = (cx - r, cy, z + h), (cx + r, cy, z + h)
    pan(B, [(x0, y0, z), (x1, y0, z), S1, S0], mat), pan(B, [(x1, y1, z), (x0, y1, z), S0, S1], mat)
    pan(B, [(x1, y0, z), (x1, y1, z), S1], mat), pan(B, [(x0, y1, z), (x0, y0, z), S0], mat)
    B.tube([S0, S1], .07, FER, 6)
    for p, q in (((x0, y0, z), S0), ((x0, y1, z), S0), ((x1, y0, z), S1), ((x1, y1, z), S1)):
        B.tube([p, q], .055, mat, 5)
    B.boite((x0, y0, z - .06), (x1, y1, z), BOISERIE)


def corniche(B, x0, x1, y0, y1, z):
    B.boite((x0 - .12, y0 - .12, z - .42), (x1 + .12, y1 + .12, z - .26), BOISERIE)
    B.boite((x0 - .34, y0 - .34, z - .12), (x1 + .34, y1 + .34, z + .06), BOISERIE)
    for x in np.arange(x0, x1 + .01, .22):
        B.boite((x - .055, y0 - .26, z - .26), (x + .055, y0 - .12, z - .12), BOISERIE)


def cheminee(B, x, y, z0, z1):
    monde(B, (x - .34, y - .28, z0), (x + .34, y + .28, z1), BRIQUE)
    monde(B, (x - .42, y - .36, z1), (x + .42, y + .36, z1 + .14), BRIQUE)
    for s in (-1, 1):
        B.tourne(x + s * .16, y, [(z1 + .14, .11), (z1 + .5, .09)], BRIQUE, 10)


def lucarne(B, x, y, z, mat):
    B.boite((x - .55, y, z), (x + .55, y + 1.5, z + 1.25), BOISERIE)
    B.boite((x - .34, y - .02, z + .22), (x + .34, y, z + 1.08), VITRE)
    B.poutre((x, y - .04, z + .22), (x, y - .04, z + 1.08), .03, .02, BOISERIE), B.poutre((x - .34, y - .04, z + .65), (x + .34, y - .04, z + .65), .02, .03, BOISERIE)
    pan(B, [(x - .72, y - .18, z + 1.2), (x, y - .18, z + 1.85), (x, y + 1.7, z + 1.85), (x - .72, y + 1.7, z + 1.2)], mat)
    pan(B, [(x, y - .18, z + 1.85), (x + .72, y - .18, z + 1.2), (x + .72, y + 1.7, z + 1.2), (x, y + 1.7, z + 1.85)], mat)
    pan(B, [(x - .55, y - .01, z + 1.25), (x + .55, y - .01, z + 1.25), (x, y - .01, z + 1.75)], BOISERIE)


def soubassement(B, x0, x1, y0, y1, h, marches_x, larg=2.2):
    monde(B, (x0, y0, 0), (x1, y1, h - .12), BRIQUE)
    for x in np.arange(x0 + .9, x1 - .6, 1.6):               # soupiraux grillés du vide sanitaire
        if abs(x - marches_x) > larg / 2 + .3:
            B.boite((x - .25, y0 - .012, .24), (x + .25, y0, .52), NOIR_MAT)
            for k in range(-4, 5):
                B.tube([(x + k * .055, y0 - .02, .24), (x + k * .055, y0 - .02, .52)], .006, FER, 4)
    n = max(3, int(h / .17))
    for k in range(n):
        monde(B, (marches_x - larg / 2, y0 - .32 * (n - k), 0), (marches_x + larg / 2, y0 - .32 * (n - k - 1), h * (k + 1) / n), BOISERIE)
    for s in (-1, 1):
        x = marches_x + s * (larg / 2 + .06)
        B.poutre((x, y0 - .32 * n + .1, .95), (x, y0, h + .9), .07, .05, FER)
        for k in range(0, n, 2):
            yy = y0 - .32 * (n - k) + .16
            B.tube([(x, yy, h * (k + 1) / n), (x, yy, h * (k + 1) / n + .86)], .014, FER, 4)


# ------------------------------------------------------------------ collisions : boîtes [cx, cy, cz, demi x, demi y, demi z, lacet, tangage] ; mètres, radians
def coll(a, b, L):
    (x0, y0, z0), (x1, y1, z1) = a, b
    if x1 - x0 > .01 and y1 - y0 > .01 and z1 - z0 > .01:
        L.append([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2, 0., 0.])


def rampe(x0, x1, y0, y1, z0, z1, L):
    """Rampe de collision le long de y, de (y0, z0) à (y1, z1) : on monte un escalier sans à-coups. La boîte est couchée selon l'axe y (lacet pi/2)."""
    d, h = y1 - y0, z1 - z0
    a, e = math.atan2(h, abs(d)), .08
    s = 1 if d > 0 else -1
    L.append([(x0 + x1) / 2, (y0 + y1) / 2 + s * math.sin(a) * e, (z0 + z1) / 2 - math.cos(a) * e, math.hypot(d, h) / 2, (x1 - x0) / 2, e, s * math.pi / 2, a])


def troue(a0, a1, z0, z1, trous):
    """Découpe un mur [a0,a1] x [z0,z1] en rectangles autour des trous (centre, largeur, bas, haut)."""
    coupes = sorted({a0, a1, *[v for c, w, _, _ in trous for v in (c - w / 2, c + w / 2) if a0 < v < a1]})
    for u, v in zip(coupes[:-1], coupes[1:]):
        m, z = (u + v) / 2, z0
        for zb, zt in sorted((zb, zt) for c, w, zb, zt in trous if abs(m - c) < w / 2):
            if zb > z + .005:
                yield u, v, z, min(zb, z1)
            z = max(z, zt)
        if z1 > z + .005:
            yield u, v, z, z1


def mur(B, axe, fixe, ep, a0, a1, z0, z1, mat, trous=(), L=None):
    """Mur percé le long de x (axe 0) ou de y (axe 1), de la cote `fixe` à `fixe + ep` ; boîtes de collision dans L."""
    for u, v, zb, zt in troue(a0, a1, z0, z1, trous):
        a, b = ((u, fixe, zb), (v, fixe + ep, zt)) if axe == 0 else ((fixe, u, zb), (fixe + ep, v, zt))
        if B is not None:
            monde(B, a, b, mat)
        if L is not None:
            coll(a, b, L)


# ------------------------------------------------------------------ maisons : façade en y = 0, regard vers -y
MAISONS = {}                                                 # nom -> plan de l'intérieur (lu par gd_interieur.py)


def maison(nom, W, D, G, mur_ext, volet, style, seed):
    """style : « fonte » (italianisante à deux galeries de fonte), « colonnes » (néo-grecque), « tourelle » (Queen Anne)."""
    g, B, V, K = random.Random(seed), Bois(), Bois(), []
    Z0, H1, H2 = 1.15, 4.1, 3.8
    Z1, Z2 = Z0 + H1, Z0 + H1 + H2
    x0, x1, y0, y1 = -W / 2, W / 2, G, G + D
    mx = 0 if style != "fonte" else -W * .2
    soubassement(B, x0, x1, 0, y1, Z0, mx)
    n = 5 if W > 11 else 3
    X = [float(v) for v in np.linspace(x0 + 1.35, x1 - 1.35, n)]
    ip = n // 2 if style != "fonte" else 1
    px = X[ip]
    avant = [(px, 1.35, Z0 - .2, Z0 + 3.38)]
    for etage, z in enumerate((Z0, Z1)):
        for i, x in enumerate(X):
            if etage == 0 and i == ip:
                porte(B, x, y0 - .02, z, volet, V=V)
            else:
                h = 2.55 if etage == 0 else 2.4
                fenetre(B, g, x, y0 - .02, z + .32, 1.05, h, volet, g.random() < .45, style == "fonte" and etage == 0, V)
                avant.append((x, 1.05, z + .32, z + .32 + h))
    mur(B, 0, y0, .18, x0, x1, Z0 - .12, Z2, mur_ext, avant)
    cote = [(float(y), 1.1, z, z + 2.2) for z in (Z0 + .5, Z1 + .4) for y in np.linspace(y0 + 1.8, y1 - 1.8, 3)]
    arriere = [(x, 1.05, z, z + 2.2) for z in (Z0 + .5, Z1 + .4) for x in X]
    mur(B, 0, y1 - .18, .18, x0, x1, Z0 - .12, Z2, mur_ext, arriere)
    mur(B, 1, x0, .18, y0 + .18, y1 - .18, Z0 - .12, Z2, mur_ext, cote)
    mur(B, 1, x1 - .18, .18, y0 + .18, y1 - .18, Z0 - .12, Z2, mur_ext, cote)
    for s, xx in ((-1, x0), (1, x1)):                        # fenêtres des pignons
        for y, w, z, zt in cote:
            vitre_y(V, xx - s * .09, y - w / 2, y + w / 2, z, zt)
            B.boite((xx - .09, y - .68, zt), (xx + .09, y + .68, zt + .15), BOISERIE), B.boite((xx - .11, y - .68, z - .1), (xx + .11, y + .68, z), BOISERIE)
            for k in (-1, 0, 1):
                B.poutre((xx - s * .05, y + k * .55, z), (xx - s * .05, y + k * .55, zt), .05, .05, BOISERIE)
            B.poutre((xx - s * .05, y - .55, z + 1.1), (xx - s * .05, y + .55, z + 1.1), .04, .05, BOISERIE)
    for x, w, z, zt in arriere:
        vitre(V, x - w / 2, x + w / 2, y1 - .09, z, zt)
        B.boite((x - w / 2 - .1, y1 - .02, z - .08), (x + w / 2 + .1, y1 + .08, z), BOISERIE), B.boite((x - w / 2 - .1, y1 - .02, zt), (x + w / 2 + .1, y1 + .08, zt + .12), BOISERIE)
        B.poutre((x, y1 - .05, z), (x, y1 - .05, zt), .04, .04, BOISERIE), B.poutre((x - w / 2, y1 - .05, (z + zt) / 2), (x + w / 2, y1 - .05, (z + zt) / 2), .04, .04, BOISERIE)
    for s, xx in ((-1, x0), (1, x1)):                        # chaînes d'angle, descentes d'eau
        for k, z in enumerate(np.arange(Z0, Z2 - .4, .36)):
            L = .5 if k % 2 else .3
            if style != "tourelle":
                B.boite((min(xx + s * .03, xx - s * L), y0 - .03, z), (max(xx + s * .03, xx - s * L), y0, z + .32), BOISERIE)
        B.tube([(xx + s * .08, y1 - .3, Z2), (xx + s * .08, y1 - .3, .35), (xx + s * .35, y1 - .3, .08)], .05, FER_VERT, 8)
    if style == "tourelle":                                  # clins en relief
        for z in np.arange(Z0 + .1, Z2, .19):
            for u, v, zb, zt in troue(x0, x1, z - .085, z + .085, avant):
                B.poutre((u, y0 - .014, (zb + zt) / 2), (v, y0 - .014, (zb + zt) / 2), .022, max(.02, zt - zb), mur_ext, roulis=.07)
    # collisions de la coque et des galeries
    mur(None, 0, y0, .18, x0, x1, 0, Z2, None, [(px, 1.35, Z0 - .02, Z0 + 2.95)], K)
    coll((x0, y1 - .18, 0), (x1, y1, Z2), K), coll((x0, y0, 0), (x0 + .18, y1, Z2), K), coll((x1 - .18, y0, 0), (x1, y1, Z2), K)
    for a, b in ((x0, mx - 1.1), (mx + 1.1, x1)):
        coll((a, -.02, 0), (b, .14, Z0 + .95), K)
    coll((x0 - .1, -.02, 0), (x1 + .1, y0 + .2, Z0), K)
    coll((x0 - .1, 0, 0), (x0, y0, Z0 + .95), K), coll((x1, 0, 0), (x1 + .1, y0, Z0 + .95), K)
    ny = max(3, int(Z0 / .17))
    rampe(mx - 1.1, mx + 1.1, -.32 * ny - .2, 0, 0, Z0, K)
    for s in (-1, 1):
        coll((mx + s * 1.16 - .05, -.32 * ny, 0), (mx + s * 1.16 + .05, 0, Z0 + .9), K)
    MAISONS[nom] = dict(W=W, D=D, G=G, Z0=Z0, Z1=Z1, Z2=Z2, px=px, mx=mx, porte=dict(p=[px - .675, y0 + .09, Z0], w=1.35, maille="gd_porte"),
                        style=style, seed=seed, boites=K, avant=avant, cote=cote, arriere=arriere, X=X, fauteuils=[X[0] if style != "fonte" else X[-1], X[-1] if style != "fonte" else X[-2]])
    # galeries
    for z in (Z0, Z1):
        monde(B, (x0 - .1, -.05, z - .14), (x1 + .1, y0, z), PLANCHER)
        B.boite((x0 - .14, -.12, z - .30), (x1 + .14, .02, z - .02), BOISERIE)
    B.boite((x0, .02, Z1 - .34), (x1, y0, Z1 - .30), PLAFOND), B.boite((x0, .02, Z2 - .24), (x1, y0, Z2 - .20), PLAFOND)
    P = np.linspace(x0 + .12, x1 - .12, n + 1)
    if style == "colonnes":
        for x in P:
            colonne(B, x, .14, Z0, Z1 - .30, .19), colonne(B, x, .14, Z1, Z2 - .42, .16)
        for a, b in zip(P[:-1], P[1:]):
            balustres(B, a + .2, b - .2, .14, Z1)
        B.boite((x0 - .2, -.1, Z2 - .42), (x1 + .2, .35, Z2), BOISERIE)
    else:
        fer = FER_VERT if style == "fonte" else BOISERIE
        for z, zt in ((Z0, Z1 - .30), (Z1, Z2 - .20)):
            for i, x in enumerate(P):
                B.tube([(x, .08, z), (x, .08, zt)], .045 if style == "fonte" else .075, fer, 8)
                B.tourne(x, .08, [(z, .11), (z + .25, .085), (z + .30, .05)], fer, 8), B.tourne(x, .08, [(zt - .22, .05), (zt - .1, .09), (zt, .11)], fer, 8)
                for s in (-1, 1):
                    if 0 <= i + s <= n:
                        dentelle(B, x, .08, zt - .03, s, fer, min(.85, (P[1] - P[0]) * .42))
            for a, b in zip(P[:-1], P[1:]):
                if z > Z0 or style == "tourelle" or abs((a + b) / 2 + W * .2) > 1.4:
                    garde_fer(B, a + .07, b - .07, .08, z, fer)
            if style == "fonte":
                for s, xx in ((-1, x0 - .05), (1, x1 + .05)):
                    for y in np.arange(.2, y0, .34):
                        B.tube([(xx, y, z), (xx, y, z + .95)], .012, fer, 4)
                    B.poutre((xx, .05, z + .95), (xx, y0, z + .95), .05, .045, fer)
    for x in (P[1:-1:2] if n > 3 else P[1:-1]):
        lanterne(B, x + (P[1] - P[0]) * .5, y0 * .5, Z1 - .95)
    # fougères suspendues et pots
    for i, (a, b) in enumerate(zip(P[:-1], P[1:])):
        x = (a + b) / 2
        for z in (Z1 - .75, Z2 - .75):
            if g.random() < .55:
                B.tube([(x, .2, z + .45), (x, .2, z + .1)], .006, FER, 3)
                feuillage(B, g, (x, .2, z - .02), (.34, .30, .20), 150, [BUIS, GAZON], (.08, .17))
                B.tourne(x, .2, [(z - .08, .09), (z + .08, .15)], BRIQUE, 10)
    corniche(B, x0, x1, y0 if style != "colonnes" else 0, y1, Z2 + .12)
    if style == "fonte":                                    # consoles sous l'avant-toit
        for x in np.arange(x0 + .2, x1, .9):
            B.boite((x - .07, y0 - .30, Z2 - .42), (x + .07, y0 - .02, Z2 - .10), BOISERIE), B.boite((x - .055, y0 - .18, Z2 - .62), (x + .055, y0 - .02, Z2 - .42), BOISERIE)
        monde(B, (x0 - .1, y0 - .1, Z2 + .18), (x1 + .1, y1 + .1, Z2 + .75), mur_ext)
        toit_croupe(B, x0, x1, y0, y1, Z2 + .78, 1.5, ARDOISE, .2)
    else:
        mat = ARDOISE_BRUNE if style == "tourelle" else ARDOISE
        toit_croupe(B, x0, x1, 0, y1, Z2 + .2, 2.7, mat)
        for x in ((-W * .26, 0, W * .26) if style == "colonnes" else (-W * .2,)):
            lucarne(B, x, 1.0 if style == "colonnes" else 1.4, Z2 + .95, mat)
    cheminee(B, x0 + 1.4, y0 + D * .62, Z2, Z2 + 3.4), cheminee(B, x1 - 1.4, y0 + D * .35, Z2, Z2 + 3.2)
    if style == "tourelle":                                 # tour polygonale à l'angle, toit en poivrière
        cx, cy, R = x1 - .3, y0 - .2, 2.0
        A = np.linspace(-math.pi, math.pi, 9) + math.pi / 8
        for a, b in zip(A[:-1], A[1:]):
            p, q = (cx + R * math.cos(a), cy + R * math.sin(a)), (cx + R * math.cos(b), cy + R * math.sin(b))
            pan(B, [(*p, 0), (*q, 0), (*q, Z2 + 1.0), (*p, Z2 + 1.0)], mur_ext)
            d = np.array([q[0] - p[0], q[1] - p[1], 0.])
            d /= np.linalg.norm(d)
            m = np.array([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.])
            nn = np.array([d[1], -d[0], 0.])
            for z in (Z0 + .55, Z1 + .45, Z2 - .05):
                h = 2.1 if z < Z2 - .1 else .8
                B.poutre(m - d * .42 + nn * .02 + (0, 0, z + h / 2), m + d * .42 + nn * .02 + (0, 0, z + h / 2), .02, h, LUMIERE if g.random() < .3 else VITRE)
                for dz in (0, h / 2, h):
                    B.poutre(m - d * .5 + nn * .05 + (0, 0, z + dz), m + d * .5 + nn * .05 + (0, 0, z + dz), .06, .09, BOISERIE)
                for s in (-.47, 0, .47):
                    B.poutre(m + d * s + nn * .05 + (0, 0, z), m + d * s + nn * .05 + (0, 0, z + h), .05, .07, BOISERIE)
            for z in (Z0 - .1, Z1 - .15, Z2 - .3, Z2 + .95):
                B.poutre((p[0] * 1, p[1], z), (q[0], q[1], z), .12, .16, BOISERIE)
            pan(B, [(cx + 1.22 * (p[0] - cx), cy + 1.22 * (p[1] - cy), Z2 + 1.0), (cx + 1.22 * (q[0] - cx), cy + 1.22 * (q[1] - cy), Z2 + 1.0), (cx, cy, Z2 + 4.6)], ARDOISE_BRUNE)
        B.tube([(cx, cy, Z2 + 4.5), (cx, cy, Z2 + 5.4)], .03, FER, 6), anneau(B, (cx, cy, Z2 + 5.1), .12, FER)
    ecrit(nom, B)
    vitres(nom.replace("maison", "vitre"), V)


def vitres(nom, V):
    ecrit(nom + "__verre", V)                                # vitres claires des maisons qu'on visite
    V.m[:] = [VITRE if m != LUMIERE else LUMIERE for m in V.m]
    ecrit(nom, V)                                            # vitres sombres des copies d'en face


def cottage(nom, W=10.5, D=9.0, G=1.9):
    """Cottage créole : un niveau sur vide sanitaire, toit à deux pentes qui couvre la galerie, deux lucarnes, volets turquoise."""
    g, B, V, K = random.Random(11), Bois(), Bois(), []
    Z0, H = .75, 3.7
    x0, x1, y1 = -W / 2, W / 2, G + D
    X = [float(x) for x in np.linspace(x0 + 1.3, x1 - 1.3, 4)]
    soubassement(B, x0, x1, 0, y1, Z0, 0, 1.8)
    avant = [(X[0], 1.0, Z0 - .2, Z0 + 2.95)]
    for i, x in enumerate(X):
        if i == 0:
            porte(B, x, G - .03, Z0, VOLET_TURQ, 1.0, 2.55, V)
        elif i == 3:                                          # seconde porte, persiennes closes
            porte(B, x, G - .03, Z0, VOLET_TURQ, 1.0, 2.55, V)
            B.boite((x - .5, G - .02, Z0), (x + .5, G + .02, Z0 + 2.55), VOLET_TURQ)
            for zz in np.arange(Z0 + .12, Z0 + 2.45, .09):
                B.poutre((x - .43, G - .035, zz), (x + .43, G - .035, zz), .05, .012, VOLET_TURQ, roulis=.55)
            avant.append((x, 1.0, Z0, Z0 + 2.95))
        else:
            fenetre(B, g, x, G - .03, Z0 + .45, 1.0, 2.2, VOLET_TURQ, i == 1, False, V)
            avant.append((x, 1.0, Z0 + .45, Z0 + 2.65))
    cote = [(float(y), 1.0, Z0 + .6, Z0 + 2.7) for y in (G + 2.0, G + D - 2.0)]
    arriere = [(x, 1.0, Z0 + .6, Z0 + 2.7) for x in X]
    mur(B, 0, G, .18, x0, x1, Z0 - .12, Z0 + H, CLIN_ROSE, avant)
    mur(B, 0, y1 - .18, .18, x0, x1, Z0 - .12, Z0 + H, CLIN_ROSE, arriere)
    for s, xx in ((-1, x0), (1, x1 - .18)):
        mur(B, 1, xx, .18, G + .18, y1 - .18, Z0 - .12, Z0 + H, CLIN_ROSE, cote)
        xv = xx + .09
        for y, w, z, zt in cote:
            vitre_y(V, xv, y - w / 2, y + w / 2, z, zt)
            B.boite((xx - .02, y - .6, zt), (xx + .2, y + .6, zt + .12), BOISERIE), B.boite((xx - .02, y - .6, z - .08), (xx + .2, y + .6, z), BOISERIE)
            B.poutre((xv, y, z), (xv, y, zt), .05, .05, BOISERIE), B.poutre((xv, y - w / 2, (z + zt) / 2), (xv, y + w / 2, (z + zt) / 2), .05, .05, BOISERIE)
    for x, w, z, zt in arriere:
        vitre(V, x - w / 2, x + w / 2, y1 - .09, z, zt)
        B.poutre((x, y1 - .05, z), (x, y1 - .05, zt), .04, .04, BOISERIE), B.poutre((x - w / 2, y1 - .05, (z + zt) / 2), (x + w / 2, y1 - .05, (z + zt) / 2), .04, .04, BOISERIE)
    for z in np.arange(Z0 + .1, Z0 + H, .19):
        for u, v, zb, zt in troue(x0, x1, z - .085, z + .085, avant):
            B.poutre((u, G - .012, (zb + zt) / 2), (v, G - .012, (zb + zt) / 2), .022, max(.02, zt - zb), CLIN_ROSE, roulis=.07)
    mur(None, 0, G, .18, x0, x1, 0, Z0 + H, None, [(X[0], 1.0, Z0 - .02, Z0 + 2.6)], K)
    coll((x0, y1 - .18, 0), (x1, y1, Z0 + H), K), coll((x0, G, 0), (x0 + .18, y1, Z0 + H), K), coll((x1 - .18, G, 0), (x1, y1, Z0 + H), K)
    coll((x0 - .1, -.02, 0), (x1 + .1, G + .2, Z0), K)
    n = max(3, int(Z0 / .17))
    rampe(-.9, .9, -.32 * n - .2, 0, 0, Z0, K)
    for a, b in ((x0, -.9), (.9, x1)):
        coll((a, -.02, 0), (b, .14, Z0 + .8), K)
    coll((x0 - .1, 0, 0), (x0, G, Z0 + .9), K), coll((x1, 0, 0), (x1 + .1, G, Z0 + .9), K)
    MAISONS[nom] = dict(W=W, D=D, G=G, Z0=Z0, Z1=Z0 + H, Z2=Z0 + H, px=X[0], mx=0, porte=dict(p=[X[0] - .5, G + .09, Z0], w=1.0, maille="gd_porte_cottage"),
                        style="cottage", seed=11, boites=K, avant=avant, cote=cote, arriere=arriere, X=X, fauteuils=[-1.6, 2.2])
    monde(B, (x0 - .1, -.05, Z0 - .14), (x1 + .1, G, Z0), PLANCHER)
    for x in np.linspace(x0 + .15, x1 - .15, 6):
        B.boite((x - .08, .05, Z0), (x + .08, .21, Z0 + H - .28), BOISERIE)
    B.boite((x0 - .1, .0, Z0 + H - .28), (x1 + .1, .26, Z0 + H), BOISERIE)
    for x in np.arange(x0, x1, .22):
        pan(B, [(x, -.01, Z0 + H - .28), (x + .18, -.01, Z0 + H - .28), (x + .09, -.01, Z0 + H - .46)], BOISERIE)
    B.boite((x0, .2, Z0 + H - .06), (x1, G, Z0 + H - .02), PLAFOND)
    ym, F = (y1 - .45) / 2, 3.3
    zt = Z0 + H
    pan(B, [(x0 - .4, -.45, zt - .05), (x1 + .4, -.45, zt - .05), (x1 + .4, ym, zt + F), (x0 - .4, ym, zt + F)], ARDOISE_BRUNE)
    pan(B, [(x1 + .4, y1 + .45, zt - .05), (x0 - .4, y1 + .45, zt - .05), (x0 - .4, ym, zt + F), (x1 + .4, ym, zt + F)], ARDOISE_BRUNE)
    for x in (x0, x1):
        pan(B, [(x, -.0, zt), (x, y1, zt), (x, ym, zt + F - .12)], CLIN_ROSE)
    for x in (-2.3, 2.3):
        lucarne(B, x, 1.55, zt + .85, ARDOISE_BRUNE)
    cheminee(B, 0, ym, zt + F - .5, zt + F + 1.1)
    lanterne(B, 0, G * .5, Z0 + H - .9)
    ecrit(nom, B)
    vitres("gd_vitre_cottage", V)


import gd_interieur, gd_abords, gd_tram                       # noqa: E402,E401
sys.modules["gd_export"] = sys.modules[__name__]


def main():
    T = sys.modules[__name__]
    T.gd_tram = gd_tram
    maison("gd_maison_fonte", 13.0, 11.0, 2.4, CREME, VOLET_NOIR, "fonte", 1)
    maison("gd_maison_colonnes", 14.5, 11.0, 2.8, BLANC, VOLET_VERT, "colonnes", 2)
    maison("gd_maison_tourelle", 12.0, 10.5, 2.5, CLIN_IVOIRE, VOLET_VERT, "tourelle", 3)
    cottage("gd_cottage")
    vantail("gd_porte"), vantail("gd_porte_cottage", 1.0, 2.55)
    meubles = gd_interieur.meubles(T)
    interieurs = {n: gd_interieur.interieur(T, n, m, meubles) for n, m in MAISONS.items()}
    gd_tram.tramway(T)
    Q = gd_abords.quartier(T, interieurs, meubles)
    for k in ("gd_blanc", "gd_creme", "gd_clin_ivoire", "gd_clin_rose", "gd_boiserie", "gd_brique", "gd_beton", "gd_pave_brique", "gd_ardoise", "gd_ardoise_brune", "gd_pierre"):
        MATIERES.get(k, {})["crasse"] = .55               # patine : coulures et taches des façades et des sols
    json.dump(dict(matieres=MATIERES, modules=FAITS), open(SORTIE / "matieres_garden.json", "w"), indent=0)
    json.dump(Q, open(SORTIE / "ajouts_garden.json", "w"))
    json.dump(GAZONS, open(SORTIE / "gazon_garden.json", "w"), separators=(",", ":"))
    print("[gd] herbe :", {k: len(v) for k, v in GAZONS.items()}, flush=True)
    print("[gd] fini", sum(FAITS.values()), "faces,", len(Q["boites"]), "boîtes", flush=True)


main()
