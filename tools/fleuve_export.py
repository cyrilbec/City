"""Maillages de la route du fleuve (Blender) : relief, route, eau, canne, herbes, clôtures, bâtiments, bateau à aubes.

    blender -b --factory-startup --python-exit-code 1 -P tools/fleuve_export.py -- [--lots terrain,plantes,abords,magasin,maison,sucrerie,cases,fleuve] [--seul nom,nom]
    ... -- --apercu nom image.png        # vue rapide d'un maillage (contrôle)

    ... -- --plan <dossier> --sortie <dossier>   # plan calé sur la carte lu là (calage.npz, fleuve.json de fleuve_plan.py), maillages écrits là
    ... -- --ancien --sortie <dossier>           # les maillages du plan à part, comme avant le calage
Écrit <sortie>/fbx/fv_*.fbx et <sortie>/matieres.json (sortie : out/fleuve/ue, lue par unreal/scripts/fleuve.py ; plan : out/fleuve/carte). Mètres, z vers le haut.
Repère d'un bâtiment : façade côté -y, origine au sol au milieu. Lieux inventés ; rien n'est téléchargé (assets/textures et assets/bayou)."""
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
from bayou_lieux import Bois          # noqa: E402  (boîtes, poutres, tubes, profils tournés)
import fleuve_plan as PL              # noqa: E402
from commun.maillage import facteur_photo as _facteur, feuillage, monde, troue          # noqa: E402

if __name__ == "__main__":                      # fleuve_salon importe ce module : lui donner celui qui tourne
    sys.modules.setdefault("fleuve_export", sys.modules[__name__])

arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
lit = lambda n, d: arg[arg.index(n) + 1] if n in arg else d
SORTIE = Path(lit("--sortie", str(RACINE / "out" / "fleuve" / "ue"))).resolve()
(SORTIE / "fbx").mkdir(parents=True, exist_ok=True)
TEX = RACINE / "assets" / "textures"
TEXB = RACINE / "assets" / "bayou" / "textures"
# le plan calé sur la grande carte (dossier de calage.npz et fleuve.json, voir tools/fleuve_plan.py) ; --ancien : le plan à part
PLAN = Path(lit("--plan", str(RACINE / "out" / "fleuve" / "carte"))).resolve()
CALE = "--ancien" not in arg
if CALE:
    PL.adapter(PLAN)
LOTS = lit("--lots", "terrain,plantes,abords,magasin,maison,sucrerie,cases,chenes,fleuve").split(",")
SEUL = lit("--seul", "")
T0 = time.time()

# ------------------------------------------------------------------ matières
MATIERES, NOMS, FAITS = {}, [], {}


def _ajoute(nom, d):
    MATIERES[nom] = d
    NOMS.append(nom)
    return len(NOMS) - 1


def tex(nom, dossier, c, zoom=.5, rug=-1., crasse=0., gris=1.):
    d = TEX / dossier
    if (d / "diff.jpg").exists():
        t = [min(1.6, q / _facteur(d / "diff.jpg")) for q in c] if gris else list(c)
        return _ajoute(nom, dict(genre="tex", im=dict(C=str(d / "diff.jpg"), N=str(d / "nor.jpg"), R=str(d / "rough.jpg")), teinte=t, gris=gris, zoom=zoom, rug=rug, crasse=crasse))
    return uni(nom, c, .7)


def uni(nom, c, rug=.5, metal=0., emis=0.):
    return _ajoute(nom, dict(genre="uni", c=list(c), rug=rug, metal=metal, emis=emis))


def feuille(nom, clair, sombre, rug=.5, lum=(.3, .4, .08), **k):
    return _ajoute(nom, dict(genre="feuille", clair=list(clair), sombre=list(sombre), rug=rug, lum=list(lum), **k))


def canne(nom, clair, sombre, rug=.5, lum=(.35, .45, .08), travers=1.2):
    return _ajoute(nom, dict(genre="canne", clair=list(clair), sombre=list(sombre), rug=rug, lum=list(lum), travers=travers))


def emprunte(nom):
    """Matière déjà faite ailleurs (/Game/Bayou/Materiaux) : seul le nom compte."""
    NOMS.append(nom)
    return len(NOMS) - 1


SOL = _ajoute("fv_sol", dict(genre="sol"))
ROUTE = _ajoute("fv_route", dict(genre="route"))
EAU = _ajoute("fv_fleuve", dict(genre="fleuve"))
TIGE = canne("fv_tige", (.19, .17, .045), (.10, .085, .030), .35, (.10, .09, .02), .2)
TIGE_V = canne("fv_tige_violette", (.11, .045, .055), (.16, .12, .040), .35, (.08, .05, .02), .2)
CANNE = canne("fv_canne", (.075, .150, .022), (.150, .230, .040), .42)
CANNE_J = canne("fv_canne_jeune", (.095, .190, .025), (.165, .260, .045), .42)
CANNE_S = canne("fv_canne_seche", (.36, .25, .095), (.21, .13, .050), .7, (.30, .20, .06), .7)
HERBE = feuille("f_fv_herbe", (.085, .130, .028), (.150, .175, .045), .6, (.30, .38, .06), balance=3.0)
HERBE_S = feuille("f_fv_herbe_seche", (.30, .23, .080), (.20, .16, .055), .7, (.30, .22, .06), balance=3.0)
GAZON = feuille("f_fv_gazon", (.082, .104, .040), (.112, .122, .056), .7, (.21, .25, .09), balance=3.0)
GAZON_S = feuille("f_fv_gazon_sec", (.22, .19, .095), (.16, .15, .07), .75, (.26, .22, .08), balance=3.0)
LENTILLE = feuille("f_fv_lentilles", (.13, .22, .035), (.075, .14, .025), .35, (.25, .40, .06), balance=.1, fremir=.02)
NENUPHAR = feuille("f_fv_nenuphar", (.060, .110, .028), (.095, .130, .035), .25, (.22, .34, .07), balance=.1, fremir=.02)
FL_B = feuille("f_fleur_fv_blanche", (.70, .68, .60), (.60, .55, .40), .6)
SAULE = feuille("f_fv_saule", (.120, .170, .040), (.180, .230, .065), .45, (.40, .50, .10), balance=7.0)
LIERRE = feuille("f_fv_lierre", (.028, .062, .012), (.070, .110, .028), .35, (.30, .42, .08), balance=.3, fremir=.15)
FL_J = feuille("f_fleur_fv_jaune", (.60, .42, .012), (.70, .52, .03), .6)
FL_M = feuille("f_fleur_fv_mauve", (.22, .10, .45), (.34, .17, .55), .6)
ECORCE = tex("fv_ecorce", "jolcham_oak_bark_01", (.085, .065, .048), 1.0, gris=1.)
ECORCE_CV = tex("fv_ecorce_chene", "jolcham_oak_bark_01", (1.45, 1.36, 1.25), .8, crasse=.2, gris=0.)          # la photo telle quelle, éclaircie : ses sillons se lisent
FEUILLE_CV = feuille("f_fv_chene", (.092, .130, .046), (.048, .072, .028), .45, (.40, .52, .12), balance=.25, fremir=.35)
MOUSSE_CV = feuille("f_fv_mousse_chene", (.300, .325, .255), (.165, .190, .145), .95, (.46, .50, .34), balance=.9, fremir=.12, specular=.08, travers=1.5)     # gris-vert, la lumière passe à travers

GRIS = tex("fv_bois_gris", "weathered_planks", (.20, .175, .145), .7, crasse=.55)
GRIS_C = tex("fv_bois_clair", "weathered_planks", (.34, .28, .20), .8, crasse=.4)
SOMBRE = tex("fv_bois_sombre", "dark_wood", (.085, .050, .030), .8, .55)
CREOSOTE = tex("fv_creosote", "weathered_planks", (.070, .052, .038), .9, .75)
BLANC = tex("fv_blanc_ecaille", "peeling_painted_wall", (.54, .52, .46), .45, crasse=.9)
CLINS = tex("fv_clins_ecailles", "wood_peeling_paint_weathered", (.50, .47, .40), .55, crasse=.8)
CLINS_V = tex("fv_clins_verts", "distressed_painted_planks", (.16, .24, .20), .6, crasse=.8)
VOLET = tex("fv_volet", "distressed_painted_planks", (.045, .100, .080), .9, crasse=.7)
BOISERIE = tex("fv_boiserie", "white_planks_clean", (.52, .50, .44), .8, .6, crasse=.8)
PLANCHER = tex("fv_plancher", "weathered_planks", (.19, .155, .115), .6, crasse=.4)
BRIQUE = tex("fv_brique", "brick_wall_09", (.30, .125, .075), .55, crasse=.8)
BRIQUE_V = tex("fv_brique_vieille", "brick_wall_02", (.26, .14, .095), .5, crasse=.9)
BRIQUE_SOL = tex("fv_brique_sol", "herringbone_brick", (.22, .11, .07), .5, crasse=.3)
ENDUIT = tex("fv_enduit", "damaged_plaster", (.46, .40, .30), .4, crasse=.85)
TOLE = tex("fv_tole", "green_metal_rust", (.23, .105, .050), .5, crasse=.3, gris=1.)
TOLE_G = tex("fv_tole_grise", "green_metal_rust", (.24, .23, .21), .5, crasse=.4)
BARDEAU = tex("fv_bardeau", "roof_slates_03", (.12, .095, .075), .5, crasse=.5)
ROUILLE = tex("fv_rouille", "metal_plate_02", (.16, .062, .028), .9, .7, crasse=.3)
FONTE = tex("fv_fonte", "metal_plate_02", (.050, .036, .028), .9, .5)
FER = uni("fv_fer", (.012, .011, .011), .45, .6)
FIL = uni("fv_fil_fer", (.11, .085, .065), .5, .8)
BETON = tex("fv_beton", "concrete_floor_worn_001", (.28, .27, .24), .5, crasse=.6)
PIERRE = tex("fv_pierre", "concrete_wall_003", (.50, .48, .42), .8, crasse=.7)
CHAUX = tex("fv_chaux", "white_stucco", (.56, .54, .48), .8, crasse=.95)
CHAUX_B = tex("fv_chaux_blanche", "white_stucco", (.66, .65, .59), .8, crasse=1.0)
VITRE = uni("fv_vitre", (.012, .018, .020), .06, .25)
NOIR = uni("fv_noir", (.006, .006, .006), .8)
PEINT_B = uni("fv_bateau_blanc", (.80, .80, .76), .4)
MARBRE_N = uni("fv_marbre_noir", (.018, .018, .022), .12)
DRAP = uni("fv_drap", (.33, .31, .25), .9)
NAPPE = uni("fv_nappe", (.40, .34, .22), .9)
MARBRE = uni("fv_marbre", (.50, .49, .45), .3)
CRISTAL = uni("fv_cristal", (.55, .60, .62), .06, .75)
PORCELAINE = uni("fv_porcelaine", (.52, .50, .42), .12)
PORCELAINE_B = uni("fv_porcelaine_bleue", (.05, .10, .22), .14)
ARGENT = uni("fv_argent_terni", (.22, .20, .16), .3, 1.)
RIDEAU = uni("fv_rideau", (.105, .048, .036), .92)
TAPIS_B = uni("fv_tapis_ocre", (.21, .16, .09), .95)
TAPIS_C = uni("fv_tapis_bleu", (.050, .060, .078), .95)
TOILE_CIEL = uni("fv_toile_ciel", (.36, .38, .34), .7)
TOILE_EAU = uni("fv_toile_eau", (.10, .12, .085), .7)
TOILE_BOIS = uni("fv_toile_bois", (.030, .050, .024), .7)
TOILE_CHAIR = uni("fv_toile_chair", (.26, .14, .085), .7)
TOILE_CHEVEUX = uni("fv_toile_cheveux", (.030, .018, .010), .7)
CUIVRE = uni("fv_cuivre", (.20, .075, .035), .38, 1.)
LAITON = uni("fv_laiton", (.45, .30, .08), .35, 1.)
ROUGE = uni("fv_peinture_rouge", (.22, .022, .014), .45)
VERT = uni("fv_peinture_verte", (.020, .075, .050), .45)
BLEU = uni("fv_peinture_bleue", (.025, .060, .10), .45)
CREME = uni("fv_peinture_creme", (.52, .45, .26), .5)
ENCRE = uni("fv_encre", (.015, .012, .010), .6)
AMBRE = uni("fv_lampe", (1., .55, .18), .2, 0., 30.)
FENETRE = uni("fv_fenetre_eclairee", (1., .60, .24), .15, 0., 5.)
CIRE = uni("fv_cire", (.55, .50, .38), .4)
FLAMME = uni("fv_flamme", (1., .48, .10), .5, 0., 60.)
CORDE = uni("fv_corde", (.20, .15, .085), .9)



def fane(nom, dossier, teinte, gris=.4, crasse=.6, zoom=1., rug=1.):
    """Papier peint ou parquet du Garden District (dessinés par le projet), passé, sali : la maison est abandonnée."""
    d = RACINE / "out" / "bayou" / "ue" / "textures_gd" / dossier
    if not (d / "diff.png").exists():
        return uni(nom, [q * .4 for q in teinte], .8)
    im = dict(C=str(d / "diff.png"))
    for q, repli in (("N", "nor"), ("R", "rough")):
        f = d / f"{repli}.png"
        im[q] = str(f if f.exists() else TEX / "painted_plaster_wall" / f"{repli}.jpg")
    return _ajoute(nom, dict(genre="tex", im=im, teinte=list(teinte), gris=gris, zoom=zoom, rug=rug, crasse=crasse))


PARQUET = fane("fv_parquet_use", "gd_parquet", (.150, .085, .048), .25, .22, .5, .26)          # ciré : il renvoie les fenêtres
M_SALON = fane("fv_papier_salon", "gd_papier_salon", (.50, .59, .50), .30, .82)
M_MANGER = fane("fv_papier_manger", "gd_papier_manger", (.55, .40, .34), .34, .85)
M_HALL = fane("fv_papier_hall", "gd_papier_hall", (.62, .59, .50), .40, .75)
PLATRE = tex("fv_platre_vieux", "damaged_plaster", (.50, .48, .42), .35, crasse=.3)
MOULURE = tex("fv_moulure_vieille", "white_planks_clean", (.52, .50, .43), .8, .6, crasse=.55)
BRIQUE_ALLEE = tex("fv_brique_allee", "herringbone_brick", (.165, .100, .072), .5, crasse=.55)
LABOUR = _ajoute("fv_labour", dict(genre="tex", im=dict(C=str(TEXB / "brown_mud_03" / "diff.jpg"), N=str(TEXB / "brown_mud_03" / "nor_dx.jpg"), R=str(TEX / "painted_plaster_wall" / "rough.jpg")),
                                   teinte=[min(1.6, q / _facteur(TEXB / "brown_mud_03" / "diff.jpg")) for q in (.092, .058, .036)], gris=1., zoom=.7, rug=1., crasse=.35))
MIROIR = uni("fv_miroir", (.74, .77, .75), .02, 1.)
CYPRES = tex("fv_cypres", "weathered_planks", (.29, .285, .265), .7, crasse=.3)
CYPRES_C = tex("fv_cypres_clair", "weathered_planks", (.38, .37, .34), .8, crasse=.3)
FEUILLE_MORTE = uni("fv_feuille_morte", (.085, .050, .018), .85)


# ------------------------------------------------------------------ écriture
def veut(nom):
    return not SEUL or nom in SEUL.split(",")


EMPREINTES = SORTIE / "empreintes.json"
VUES = json.load(open(EMPREINTES)) if EMPREINTES.exists() else {}


def ecrit(nom, B, lisse=False, col=None, uv_libre=False):
    if not veut(nom) or not B.f:
        return
    h = hashlib.md5()
    for q in (np.round(np.concatenate(B.v), 4), np.asarray(B.uv, np.float32), col if col is not None else 0):
        h.update(np.ascontiguousarray(q).tobytes())
    h.update(repr((B.f, [NOMS[i] for i in B.m], lisse)).encode())
    h = h.hexdigest()
    if VUES.get(nom) == h and (SORTIE / "fbx" / f"{nom}.fbx").exists():          # inchangé : ne pas réécrire, Unreal ne réimportera pas
        FAITS[nom] = len(B.f)
        return
    VUES[nom] = h
    me = bpy.data.meshes.new(nom)
    me.from_pydata(np.concatenate(B.v).tolist(), [], B.f)
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(B.uv, np.float32).ravel())
    utiles = sorted(set(B.m))
    for i in utiles:
        me.materials.append(bpy.data.materials.get("UE_" + NOMS[i]) or bpy.data.materials.new("UE_" + NOMS[i]))
    rang = {m: k for k, m in enumerate(utiles)}
    me.polygons.foreach_set("material_index", np.array([rang[m] for m in B.m], np.int32))
    if lisse:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.update()
    C = col if col is not None else np.tile(np.array((.5, .5, .5, 1.), np.float32), (len(me.loops), 1))
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.asarray(C, np.float32).ravel())
    ob = bpy.data.objects.new(nom, me)
    bpy.context.collection.objects.link(ob)
    FAITS[nom] = len(me.polygons)
    ob.modifiers.new("t", "TRIANGULATE")
    for o in bpy.context.collection.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    print(f"[fleuve] {nom} : {FAITS[nom]} faces, {time.time() - T0:.0f} s", flush=True)


# ------------------------------------------------------------------ pièces communes
def pan(B, P, mat, double=False):
    P = [np.asarray(p, float) for p in P]
    u = P[1] - P[0]
    u /= np.linalg.norm(u) + 1e-9
    n = np.cross(u, P[-1] - P[0])
    v = np.cross(n, u)
    v /= np.linalg.norm(v) + 1e-9
    uv = [(float((p - P[0]) @ u), float((p - P[0]) @ v)) for p in P]
    B.faces(P, [tuple(range(len(P)))], [uv], mat)
    if double:
        B.faces(P[::-1], [tuple(range(len(P)))], [uv[::-1]], mat)


def mur(B, axe, fixe, ep, a0, a1, z0, z1, mat, trous=()):
    """Mur percé le long de x (axe 0) ou de y (axe 1), de `fixe` à `fixe + ep`."""
    for u, v, zb, zt in troue(a0, a1, z0, z1, trous):
        a, b = ((u, fixe, zb), (v, fixe + ep, zt)) if axe == 0 else ((fixe, u, zb), (fixe + ep, v, zt))
        monde(B, a, b, mat)


def texte(B, chaine, c, n, h, mat):
    """Lettres en relief centrées en c, lues de face contre la normale n."""
    cu = bpy.data.curves.new("t", "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.resolution_u = chaine, h, "CENTER", "CENTER", 2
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


def lierre_mur(B, g, axe, fixe, sens, a0, a1, z0, hmax, n=2200, sauf=()):
    """Lierre collé à un mur : plaques qui montent, plus denses en bas."""
    germes = [(g.uniform(a0, a1), g.uniform(z0, z0 + hmax)) for _ in range(8)] + [(g.uniform(a0, a1), z0) for _ in range(6)]
    for _ in range(n):
        u, z = germes[g.randrange(len(germes))]
        u += g.gauss(0, .28)
        z = max(z0, z + g.gauss(0, .34))
        if not (a0 <= u <= a1) or any(b0 < u < b1 and c0 < z < c1 for b0, b1, c0, c1 in sauf):
            continue
        p = [u, fixe + sens * g.uniform(.015, .09), z] if axe == 0 else [fixe + sens * g.uniform(.015, .09), u, z]
        feuillage(B, g, p, (.04, .04, .04), 1, [LIERRE], (.07, .13))


def debris(B, g, x0, x1, y0, y1, z, n, mats, taille=(.06, .35)):
    for _ in range(n):
        x, y = g.uniform(x0, x1), g.uniform(y0, y1)
        l, a = g.uniform(*taille), g.uniform(0, 6.283)
        B.poutre((x, y, z + l * .1), (x + l * math.cos(a), y + l * math.sin(a), z + l * .1 + g.uniform(0, l * .35)), l * g.uniform(.25, .6), l * g.uniform(.1, .35), g.choice(mats), roulis=g.uniform(-.6, .6))


def volet(B, x, y, z, w, h, mat, ouvert=0., penche=0., cote=1):
    """Persienne : cadre et lames, à plat contre le mur (ouvert) ; penche : sortie d'un gond."""
    c, s = math.cos(penche), math.sin(penche)
    P = lambda u, v: (x + u * c - v * s, y, z + u * s + v * c)
    for u in (0, w - .06):
        B.poutre(P(u + .03, 0), P(u + .03, h), .06, .04, mat, haut=(0, 1, 0))
    for v in (.03, h * .5, h - .03):
        B.poutre(P(0, v), P(w, v), .045, .08, mat, haut=(0, 1, 0))
    for v in np.arange(.12, h - .08, .085):
        if random.Random(int(x * 91 + v * 317)).random() > .06:
            B.poutre(P(.05, v), P(w - .05, v), .012, .05, mat, haut=(0, .8, .6))


def porte_fenetre(B, V, g, x, y, z, w=1.15, h=3.0, etat=0):
    """Haute porte vitrée à la créole, chambranle et persiennes. etat : 0 entière, 1 volet pendant, 2 condamnée, 3 carreaux cassés."""
    for s in (-1, 1):
        B.boite((x + s * (w / 2 + .07) - .07, y - .08, z), (x + s * (w / 2 + .07) + .07, y + .04, z + h + .05), BOISERIE)
    B.boite((x - w / 2 - .22, y - .12, z + h + .02), (x + w / 2 + .22, y + .04, z + h + .2), BOISERIE)
    if etat == 2:
        for k in range(7):
            zz = z + .15 + k * (h - .3) / 6.5
            B.poutre((x - w / 2 - .06, y - .05, zz + g.uniform(-.05, .05)), (x + w / 2 + .06, y - .05, zz + g.uniform(-.05, .05)), .03, .2, GRIS, haut=(0, 0, 1))
        B.boite((x - w / 2, y + .05, z), (x + w / 2, y + .08, z + h), NOIR)
        return
    for k in (0, 1):
        for i in range(4):
            if etat == 3 and g.random() < .45:
                continue
            x0, z0 = x - w / 2 + k * w / 2, z + .55 + i * (h - .6) / 4
            V.faces([(x0 + .04, y + .02, z0 + .03), (x0 + w / 2 - .04, y + .02, z0 + .03), (x0 + w / 2 - .04, y + .02, z0 + (h - .6) / 4 - .03), (x0 + .04, y + .02, z0 + (h - .6) / 4 - .03)],
                    [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE)
    B.boite((x - w / 2, y - .02, z), (x + w / 2, y + .05, z + .55), BOISERIE)
    for xx in (x - w / 2 + .03, x, x + w / 2 - .03):
        B.boite((xx - .03, y - .01, z + .5), (xx + .03, y + .04, z + h), BOISERIE)
    for i in range(5):
        B.boite((x - w / 2, y - .01, z + .52 + i * (h - .6) / 4), (x + w / 2, y + .04, z + .57 + i * (h - .6) / 4), BOISERIE)
    lv = w / 2
    for s in (-1, 1):
        x0 = x + s * (w / 2 + .14) - (lv if s < 0 else 0)
        if etat == 1 and s > 0:
            volet(B, x0 + .05, y - .1, z + .05, lv, h - .1, VOLET, penche=-.16)
        elif not (etat == 3 and s < 0):
            volet(B, x0, y - .09, z + .02, lv, h - .04, VOLET)


# ------------------------------------------------------------------ terrain, route, eau
def grille_terrain(nom, x0, y0, pas, n=100, ny=None):
    k, kk = int(n / pas), int((ny or n) / pas)
    xs, ys = x0 + np.arange(k + 1) * pas, y0 + np.arange(kk + 1) * pas
    GX, GY = np.meshgrid(xs, ys)
    Z, C, T, Bo = PL.relief(GX, GY)
    V = np.c_[GX.ravel(), GY.ravel(), Z.ravel()]
    M = np.c_[C.ravel(), T.ravel(), Bo.ravel()]
    m = k + 1
    i = (np.arange(kk)[:, None] * m + np.arange(k)[None]).ravel()
    F = np.c_[i, i + 1, i + m + 1, i + m]
    # jupes au bord des carreaux : pas de jour entre deux finesses
    bords = [np.arange(m), np.arange(m - 1, m * (kk + 1), m), np.arange(m * (kk + 1) - 1, m * (kk + 1) - m - 1, -1), np.arange(m * kk, -1, -m)]
    U = V[:, :2].copy()
    for b in bords:          # sommets à part pour la jupe : sinon le lissage couche les normales du bord (coutures visibles entre carreaux)
        n0, nb = len(V), len(b)
        haut, bas = V[b].copy(), V[b].copy()
        bas[:, 2] -= .6
        V, M = np.r_[V, haut, bas], np.r_[M, M[b], M[b]]
        U = np.r_[U, haut[:, :2], bas[:, :2] + .6]
        q = np.arange(nb - 1)
        F = np.r_[F, np.c_[n0 + q, n0 + nb + q, n0 + nb + q + 1, n0 + q + 1]]
    B = Bois()
    B.v = [V]
    B.f = F.tolist()
    B.uv = U[F.ravel()].tolist()
    B.m = [SOL] * len(F)
    # alpha : 1 partout sur le plan à part ; calé, 1 sur la crête de la digue seulement (les chemins hauts ne doivent pas blanchir avec elle)
    alpha = PL.crete(V[:, 0], V[:, 1])[F.ravel()] if CALE else np.ones(F.size)
    col = np.c_[M[F.ravel()], alpha]
    ecrit(nom, B, True, col)


def ruban(nom, pts, larg, v, leve=.028):
    """Chaussée bombée posée sur le relief le long des points ; v : abscisse de texture de chaque point."""
    B = Bois()
    T = np.array((0., .06, .25, .5, .75, .94, 1.))
    d = np.gradient(pts, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    xx, yy = pts[:, 0, None] - (T - .5) * larg * d[:, 1, None], pts[:, 1, None] + (T - .5) * larg * d[:, 0, None]
    z = PL.relief(xx, yy)[0] + leve + .035 * np.sin(math.pi * T)          # tous les profils d'un coup
    z[:, [0, -1]] -= .025
    P = np.stack([xx, yy, z], 2)
    m = len(T)
    for i in range(len(pts) - 1):
        for j in range(m - 1):
            V = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
            B.faces(V, [(0, 1, 2, 3)], [((float(T[j]), float(v[i])), (float(T[j]), float(v[i + 1])), (float(T[j + 1]), float(v[i + 1])), (float(T[j + 1]), float(v[i])))], ROUTE)
    ecrit(nom, B, True)


def nappes(B, xs, ys, garde, niveau):
    """Carrés d'eau de la grille xs, ys là où garde(GX, GY) est vrai quelque part (échantillons 3x3), au niveau(x, y) de leurs coins."""
    pas_x, pas_y = xs[1] - xs[0], ys[1] - ys[0]
    for j in range(len(ys) - 1):
        fx = np.concatenate([xs[:-1] + pas_x * f for f in (0, .5, 1)])
        fy = np.array([ys[j], ys[j] + pas_y / 2, ys[j + 1]])
        ok = garde(*np.meshgrid(fx, fy)).reshape(3, 3, len(xs) - 1).any((0, 1))
        z0, z1 = niveau(xs, np.full(len(xs), ys[j])), niveau(xs, np.full(len(xs), ys[j + 1]))
        for i in np.nonzero(ok)[0]:
            V = [(xs[i], ys[j], z0[i]), (xs[i + 1], ys[j], z0[i + 1]), (xs[i + 1], ys[j + 1], z1[i + 1]), (xs[i], ys[j + 1], z1[i])]
            B.faces(V, [(0, 1, 2, 3)], [[(v[0], v[1]) for v in V]], EAU)


def eau_calee():
    """L'eau du plan calé, d'un seul maillage : le fleuve et la lagune de la carte à 0, les fossés et l'arrière-marais 45 cm sous leur sol."""
    B = Bois()
    fleuve = lambda X, Y: (PL.CAL.mouille(X, Y) > .05) & (PL.relief(X, Y)[0] < PL.EAU + .2)
    nappes(B, np.arange(PL.X0 - 10, PL.X1 + 11, 10.), np.arange(PL.Y0, PL.Y1 + 11, 10.), fleuve, lambda x, y: np.full(x.shape, PL.EAU - .01))
    sec = lambda X, Y: PL.CAL.mouille(X, Y) < .3
    fosse = lambda X, Y: PL.assise(X, Y) - .45
    Q = []
    for s_ in (-9.0, 9.0):                                              # les deux fossés suivent la route, au mètre en travers
        xs = np.arange(PL.X0, PL.FC.X_FIN + 6.0, 2.0)
        u = np.arange(-4.0, 4.01, 1.0)
        for a, b in zip(u[:-1], u[1:]):
            x = np.stack([xs[:-1], xs[1:], xs[1:], xs[:-1]], 1)
            w = np.array([a, a, b, b])
            Q.append(np.stack([x, PL.route(x) + (s_ + w) * PL.biais(x)], 2))
    Q = np.concatenate(Q)                                                # tous les carrés d'un coup : le relief coûte cher point par point
    m = Q.mean(1)
    mx, my = np.c_[Q[..., 0], m[:, 0]], np.c_[Q[..., 1], m[:, 1]]
    mouille_ = ((PL.relief(mx, my)[0] < fosse(mx, my) - .02).any(1)) & sec(mx, my).all(1)
    Q = Q[mouille_]
    for q, z in zip(Q, fosse(Q[..., 0], Q[..., 1])):
        V = [(q[k, 0], q[k, 1], z[k]) for k in range(4)]
        B.faces(V, [(0, 1, 2, 3)], [[(v[0], v[1]) for v in V]], EAU)
    marais = lambda X, Y: (PL.relief(X, Y)[0] < fosse(X, Y) - .02) & sec(X, Y) & (Y < PL.bord_foret(X) + 6)
    nappes(B, np.arange(PL.X0, PL.X1 + 1, 4.), np.arange(PL.Y0 + 4, PL.FOND[0] + 9, 4.), marais, fosse)
    ecrit("fv_eau", B)


def lot_terrain():
    X0, X1, Y0, Y1 = int(PL.X0), int(PL.X1), int(PL.Y0), int(PL.Y1)
    for x0 in range(X0, X1, 100):
        for j, y0 in enumerate(range(Y0, Y1, 100)):
            pres = y0 < 170 and y0 + 100 > -340
            au_bord = y0 <= float(PL.route(x0 + 50)) < y0 + 100          # la rangée de la route : fossés et talus au mètre
            if CALE:
                yr = PL.route(np.arange(x0, x0 + 101, 10.0))
                au_bord = x0 < PL.FC.X_FIN + 20 and y0 - 20 < yr.max() and yr.min() < y0 + 115
                pres = (y0 < 240 and y0 + 100 > -340) or any(x0 - 8 < q < x0 + 108 and y0 < w + 8 for q, w in PL.bretelle())
            grille_terrain(f"fv_sol_{(x0 - X0) // 100}_{j}", x0, y0, 1.0 if au_bord else 2.0 if pres else 4.0, ny=min(100, Y1 - y0) if CALE else None)     # a part : des carreaux entiers, comme avant
    if not CALE:
        # au-delà de la carte, derrière le mur de cyprès : un sol plat, sinon on voit le vide entre les troncs
        B = Bois()
        for x0, x1, y0, y1 in ((-40000, 40000, -40000, PL.Y0), (-40000, PL.X0, PL.Y0, -60), (PL.X1, 40000, PL.Y0, -60)):
            B.faces([(x0, y0, -.55), (x1, y0, -.55), (x1, y1, -.55), (x0, y1, -.55)], [(0, 1, 2, 3)], [((x0, y0), (x1, y0), (x1, y1), (x0, y1))], SOL)
        ecrit("fv_sol_loin", B, True, np.tile((0., 0., 0., 1.), (12, 1)))
    # la route : ruban bombé, coupé en tronçons de 200 m
    bout = int(PL.FC.X_FIN) if CALE else X1
    for k, xa in enumerate(range(X0, bout, 200)):
        xs = np.arange(xa, min(xa + 200, bout) + .1, 2.0)
        if CALE:
            ruban(f"fv_route_{k}", np.c_[xs, PL.route(xs)], 7.2, xs)
            continue
        B = Bois()
        T = np.array((0., .06, .25, .5, .75, .94, 1.))
        larg = 7.2
        P = []
        for x in xs:
            y = float(PL.route(x))
            pente = float(PL.route(x + .5) - PL.route(x - .5))
            n = np.array((-pente, 1.0))
            n /= np.linalg.norm(n)
            ys = y + (T - .5) * larg * n[1]
            xx = x + (T - .5) * larg * n[0]
            z = PL.relief(xx, ys)[0] + .028 + .035 * np.sin(math.pi * T)
            z[0] -= .025
            z[-1] -= .025
            P.append(np.c_[xx, ys, z])
        m = len(T)
        for i in range(len(xs) - 1):
            for j in range(m - 1):
                V = [P[i][j], P[i + 1][j], P[i + 1][j + 1], P[i][j + 1]]
                B.faces(V, [(0, 1, 2, 3)], [((float(T[j]), float(xs[i])), (float(T[j]), float(xs[i + 1])), (float(T[j + 1]), float(xs[i + 1])), (float(T[j + 1]), float(xs[i])))], ROUTE)
        ecrit(f"fv_route_{k}", B, True)
    if CALE:
        # la bretelle : de l'axe de la route au bord du quartier, où la route de la carte la reprend
        P = np.asarray(PL.bretelle())
        P = np.r_[P[P[:, 1] > PL.Y0], [[float(np.interp(PL.Y0, P[::-1, 1], P[::-1, 0])), float(PL.Y0)]]]
        s_ = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
        u = np.r_[np.arange(3.0, s_[-1], 2.0), s_[-1]]
        Q = np.c_[np.interp(u, s_, P[:, 0]), np.interp(u, s_, P[:, 1])]
        for k, a in enumerate(range(0, len(Q) - 1, 100)):
            ruban(f"fv_route_bretelle_{k}", Q[a:a + 101], 5.6, u[a:a + 101], .022)
        eau_calee()
        return
    B = Bois()
    xs, ys = np.arange(-1700, 1701, 40.), np.arange(-520, 921, 40.)
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            V = [(xs[i], ys[j], PL.EAU), (xs[i + 1], ys[j], PL.EAU), (xs[i + 1], ys[j + 1], PL.EAU), (xs[i], ys[j + 1], PL.EAU)]
            B.faces(V, [(0, 1, 2, 3)], [[(v[0], v[1]) for v in V]], EAU)
    ecrit("fv_eau", B)


# ------------------------------------------------------------------ plantes
def lame(B, p, a, long_, larg, monte, tombe, mat, n=5, vrille=0.):
    """Feuille en lanière : part en montant, retombe sous son poids."""
    dx, dy = math.cos(a), math.sin(a)
    P, x, z = [], 0.0, 0.0
    ang = monte
    for i in range(n + 1):
        P.append((x, z))
        x += math.cos(ang) * long_ / n
        z += math.sin(ang) * long_ / n
        ang -= tombe / n * (0.4 + 1.2 * i / n)
    V, UV = [], []
    for i, (x, z) in enumerate(P):
        w = larg * (1 - (i / (n + .15)) ** 1.6) * (0.55 if i == 0 else 1)
        t = vrille * i / n
        cx, cy, cz = p[0] + dx * x, p[1] + dy * x, p[2] + z
        V.append((cx - dy * w * math.cos(t), cy + dx * w * math.cos(t), cz + w * math.sin(t)))
        V.append((cx + dy * w * math.cos(t), cy - dx * w * math.cos(t), cz - w * math.sin(t)))
    F = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
    U = [((0, i / n), (1, i / n), (1, (i + 1) / n), (0, (i + 1) / n)) for i in range(n)]
    B.faces(V, F, U, mat)


def tige(B, g, pied, h, mat, r=.018, penche=(0, 0), cotes=4):
    n = 6
    P = [(pied[0] + penche[0] * (i / n) ** 2, pied[1] + penche[1] * (i / n) ** 2, pied[2] + h * i / n) for i in range(n + 1)]
    B.tube(P, [r * (1 - .35 * i / n) for i in range(n + 1)], mat, cotes, False)
    return lambda t: (pied[0] + penche[0] * t * t, pied[1] + penche[1] * t * t, pied[2] + h * t)


def lot_plantes():
    for k in range(4):
        jeune = k == 3
        nom = "fv_canne_jeune" if jeune else f"fv_canne{k}"
        g, B = random.Random(100 + k), Bois()
        for yc in (-.66, .66):                                          # deux souches par module : des touffes dressées, le sillon libre entre les rangs
            yc += g.uniform(-.12, .12)
            for i in range(9 if jeune else 17):                         # cannes : serrées au pied, en gerbe vers le haut
                x, y = g.gauss(0, .10), yc + g.gauss(0, .20)
                h = g.uniform(1.0, 1.5) if jeune else g.uniform(2.7, 3.7)
                m = TIGE_V if g.random() < .35 else TIGE
                penche = (x * g.uniform(1.0, 2.2) + g.gauss(0, .08), (y - yc) * g.uniform(.6, 1.4) + g.gauss(0, .10))
                q = tige(B, g, (x, y, 0), h, CANNE_J if jeune else m, .013 if jeune else g.uniform(.018, .028), penche)
                for j in range(7 if jeune else 10):                     # feuilles longues et raides, la pointe seule retombe
                    t = .20 + .78 * j / (6.5 if jeune else 9.5) + g.uniform(-.03, .03)
                    sec = not jeune and t < .40
                    a = g.uniform(0, 6.283) if g.random() < .5 else g.choice((1.5708, -1.5708)) + g.gauss(0, .7)
                    lame(B, q(min(t, .98)), a, g.uniform(.85, 1.45) * (1 - .2 * max(0, t - .8) * 5), g.uniform(.017, .028),
                         g.uniform(.3, .8) if sec else g.uniform(1.15, 1.48), g.uniform(2.4, 3.0) if sec else g.uniform(1.0, 2.7), CANNE_S if sec else CANNE_J if jeune else CANNE, 6, g.uniform(-.7, .7))
                for j in range(3 if jeune else 5):                      # le plumet du sommet
                    lame(B, q(.97), g.uniform(0, 6.283), g.uniform(.6, 1.0) * (1 if jeune else 1.3), .020, g.uniform(1.25, 1.55), g.uniform(.5, 2.2), CANNE_J if jeune else CANNE, 6)
            for i in range(14 if jeune else 46):                        # jeunes pousses et feuilles basses : la fontaine au pied
                x, y = g.gauss(0, .13), yc + g.gauss(0, .24)
                lame(B, (x, y, g.uniform(.0, .5)), math.atan2(y - yc, x) + g.uniform(-.8, .8), g.uniform(.5, 1.5) * (.6 if jeune else 1.0), g.uniform(.012, .022), g.uniform(1.0, 1.5), g.uniform(.6, 2.4), CANNE_J if jeune else CANNE, 5, g.uniform(-.6, .6))
            if not jeune:                                               # paille sèche en jupe au pied de la souche
                for i in range(70):
                    x, y = g.gauss(0, .11), yc + g.gauss(0, .24)
                    lame(B, (x, y, g.uniform(.1, .9)), math.atan2(y - yc, x) + g.uniform(-.9, .9), g.uniform(.4, .95), g.uniform(.010, .019), g.uniform(-.4, .8), g.uniform(1.4, 2.8), CANNE_S, 4)
        ecrit(nom, B)
    # billons : la terre labourée relevée sous chaque rang, mottes comprises ; le bout descend vers la fourrière
    for k, bout in ((0, False), (1, False), (2, True)):
        g, B = random.Random(520 + k), Bois()
        nx, ny, Lm = 18, 26, 2.6
        ph = [g.uniform(0, 6.28) for _ in range(8)]
        jit = [[(g.uniform(-.022, .022), g.uniform(-.025, .025), g.uniform(-.035, .035)) for _ in range(nx + 1)] for _ in range(ny)]
        def sommet(i, j):
            u, y = -.95 + 1.9 * i / nx, -Lm / 2 + Lm * j / ny
            f = 1.0 if not bout else max(0.0, min(1.0, (Lm / 2 - y) / 1.3)) ** .7
            a = abs(u) / .95
            prof = max(0.0, math.cos(min(1.0, a * 1.08) * math.pi / 2)) ** .8 if a < .92 else 0.0
            bosse = .030 * math.sin(2 * math.pi * y / Lm * 2 + ph[0] + u * 5) + .018 * math.sin(2 * math.pi * y / Lm * 5 + ph[1] - u * 11)
            dx, dy, dz = jit[j % ny][i]
            bord = i in (0, nx)
            z = -.03 + f * (.33 * prof + (0 if bord else (bosse + dz) * (.35 + prof)))
            return (u + (0 if bord else dx), y + (0 if j in (0, ny) else dy), z)
        for j in range(ny):
            for i in range(nx):
                P = [sommet(i, j), sommet(i + 1, j), sommet(i + 1, j + 1), sommet(i, j + 1)]
                B.faces(P, [(0, 1, 2, 3)], [[(q[0], q[1]) for q in P]], LABOUR)
        def motte(x, y, z, r):
            S = [(x + r * g.uniform(.7, 1.3), y, z), (x, y + r * g.uniform(.7, 1.3), z), (x - r * g.uniform(.7, 1.3), y, z), (x, y - r * g.uniform(.7, 1.3), z)]
            haut = (x + g.uniform(-.3, .3) * r, y + g.uniform(-.3, .3) * r, z + r * g.uniform(.5, 1.0))
            for i in range(4):
                B.faces([S[i], S[(i + 1) % 4], haut], [(0, 1, 2)], [[(x, y), (x + r, y), (x, y + r)]], LABOUR)
        for _ in range(260):
            u, y = g.uniform(-.9, .9), g.uniform(-Lm / 2, Lm / 2)
            f = 1.0 if not bout else max(0.0, min(1.0, (Lm / 2 - y) / 1.3)) ** .7
            a = abs(u) / .95
            z = -.035 + f * .33 * (max(0.0, math.cos(min(1.0, a * 1.08) * math.pi / 2)) ** .8 if a < .92 else 0.0)
            motte(u, y, z, g.uniform(.012, .045) if g.random() > .04 else g.uniform(.05, .085))
        for _ in range(26):                                             # brins de paille et de canne tombés
            u, y = g.uniform(-.8, .8), g.uniform(-Lm / 2, Lm / 2)
            a = abs(u) / .95
            lame(B, (u, y, -.02 + (.34 * math.cos(a * math.pi / 2) if not bout else .06)), g.uniform(0, 6.3), g.uniform(.15, .5), g.uniform(.006, .014), g.uniform(0, .2), g.uniform(0, .5), CANNE_S, 3)
        ecrit(f"fv_billon{k}", B)
    g, B = random.Random(9), Bois()                                   # chaume : souches coupées et paille
    for i in range(46):
        x, y = g.gauss(0, .16), g.uniform(-1.3, 1.3)
        tige(B, g, (x, y, 0), g.uniform(.08, .28), CANNE_S, .016, (g.gauss(0, .03), g.gauss(0, .03)))
    for i in range(90):
        lame(B, (g.gauss(0, .5), g.uniform(-1.3, 1.3), g.uniform(.01, .08)), g.uniform(0, 6.3), g.uniform(.3, .8), g.uniform(.012, .022), g.uniform(0, .35), g.uniform(0, .6), CANNE_S, 3)
    ecrit("fv_chaume", B)
    # herbes hautes : trois touffes (verte, mêlée, sèche), graminées à épis
    for k, (mats, h) in enumerate((((HERBE,), .55), ((HERBE, HERBE, HERBE_S), .75), ((HERBE_S, HERBE_S, HERBE), .9))):
        g, B = random.Random(200 + k), Bois()
        for i in range(110):
            x, y = g.gauss(0, .2), g.gauss(0, .2)
            lame(B, (x, y, 0), math.atan2(y, x) + g.uniform(-.8, .8), g.uniform(.45, 1.15) * h, g.uniform(.004, .009), g.uniform(1.0, 1.55), g.uniform(.3, 1.8), g.choice(mats), 4, g.uniform(-.8, .8))
        for i in range(9 if k else 3):
            x, y, l = g.gauss(0, .16), g.gauss(0, .16), g.uniform(.85, 1.3) * h
            q = tige(B, g, (x, y, 0), l, mats[-1], .0035, (g.gauss(0, .14), g.gauss(0, .14)), 3)
            for j in range(10):
                lame(B, q(.86 + .014 * j), g.uniform(0, 6.3), g.uniform(.03, .07), .005, g.uniform(.5, 1.2), 1.0, HERBE_S, 2)
        ecrit(f"fv_herbe{k}", B)
    for k, mat in enumerate((FL_J, FL_M)):
        g, B = random.Random(300 + k), Bois()
        for i in range(16):
            x, y, l = g.gauss(0, .2), g.gauss(0, .2), g.uniform(.25, .65)
            q = tige(B, g, (x, y, 0), l, HERBE, .004, (g.gauss(0, .1), g.gauss(0, .1)), 3)
            c = q(1.0)
            for j in range(9):
                lame(B, c, j * .698 + i, g.uniform(.022, .034), .009, g.uniform(0, .5), .7, mat, 2)
            for j in range(4):
                lame(B, q(g.uniform(.15, .7)), g.uniform(0, 6.3), g.uniform(.1, .2), .012, g.uniform(.6, 1.2), 1.4, HERBE, 3)
        ecrit(f"fv_fleurs{k}", B)
    for k in range(3):                                                 # gazon tondu, vert éteint
        g, B = random.Random(230 + k), Bois()
        for i in range(150):
            x, y = g.gauss(0, .24), g.gauss(0, .24)
            lame(B, (x, y, -.005), g.uniform(0, 6.3), g.uniform(.06, .16), g.uniform(.004, .008), g.uniform(.8, 1.5), g.uniform(.2, 1.4), GAZON_S if g.random() < .12 else GAZON, 3, g.uniform(-.8, .8))
        ecrit(f"fv_gazon{k}", B)
    for k in range(2):                                                 # fossés : nappes de lentilles d'eau, nénuphars
        g, B = random.Random(240 + k), Bois()
        for _ in range(9):
            cx, cy, etale = g.gauss(0, .45), g.gauss(0, .3), g.uniform(.1, .32)
            for i in range(130):
                x, y, a, q = cx + g.gauss(0, etale), cy + g.gauss(0, etale * .7), g.uniform(0, 6.3), g.uniform(.008, .022)
                pan(B, [(x + q * math.cos(a + t), y + q * math.sin(a + t), g.uniform(0, .004)) for t in (0, 1.7, 3.1, 4.6)], LENTILLE)
        for i in range(5 if k else 2):
            cx, cy, R, a0 = g.uniform(-.7, .7), g.uniform(-.45, .45), g.uniform(.09, .17), g.uniform(0, 6.3)
            P = [(cx + R * math.cos(a0 + .25 + t), cy + R * math.sin(a0 + .25 + t), .014 + .012 * math.sin(t * 3)) for t in np.linspace(0, 5.8, 14)]
            for u, v in zip(P, P[1:]):
                pan(B, [(cx, cy, .012), u, v], NENUPHAR, True)
            if g.random() < .4:
                for j in range(9):
                    lame(B, (cx, cy, .02), j * .7, .06, .016, .8, .2, FL_B, 3)
        ecrit(f"fv_lentilles{k}", B)
    # saules : tronc penché, charpentières, chevelure de rameaux tombants
    for k in range(2):
        g, B = random.Random(400 + k), Bois()
        H = 7.5 + k
        pied = [(0, 0, -.2), (g.gauss(0, .2), g.gauss(0, .2), 1.4), (g.gauss(0, .5), g.gauss(0, .5), 3.0)]
        B.tube(pied, [.34, .26, .2], ECORCE, 9)
        bouts = []
        for i in range(9):
            a, p = i * .72 + g.uniform(-.2, .2), np.array(pied[-1], float)
            R = g.uniform(1.5, 3.4)
            P = [p + np.array((math.cos(a) * R * t, math.sin(a) * R * t, (H - p[2]) * math.sin(t * 2.0) * g.uniform(.75, 1.0))) for t in (0, .25, .55, .85, 1.0)]
            B.tube(P, [.095, .062, .038, .020, .008], ECORCE, 6)
            for j in range(1, 5):
                for _ in range(17):
                    bouts.append(P[j - 1] + (P[j] - P[j - 1]) * g.random() + np.array((g.gauss(0, .45), g.gauss(0, .45), g.uniform(-.1, .35))))
        for p in bouts:
            L = min(p[2] - .7, g.uniform(1.2, 4.2))
            a = math.atan2(p[1], p[0]) + g.uniform(-.6, .6)
            n = int(L / .085)
            q = p.copy()
            fil = [q.copy()]
            for i in range(n):
                t = i / max(1, n)
                q = q + np.array((math.cos(a) * .055 * (1 - t), math.sin(a) * .055 * (1 - t), -.085))
                fil.append(q.copy())
                b = g.uniform(0, 6.3)
                u = np.array((math.cos(b) * .5, math.sin(b) * .5, -.85)) * g.uniform(.09, .15)
                v = np.array((-math.sin(b), math.cos(b), 0)) * g.uniform(.009, .016)
                B.faces([q, q + u * .45 + v, q + u, q + u * .45 - v], [(0, 1, 2, 3)], [((0, .5), (.45, 1), (1, .5), (.45, 0))], SAULE)
            if len(fil) > 2:
                B.tube(fil[::3] if len(fil) > 6 else fil, .005, SAULE, 3, False)
        for p in bouts:                                                # la couronne : petites feuilles qui couvrent les branches
            for _ in range(24):
                c = p + np.array((g.gauss(0, .30), g.gauss(0, .30), g.gauss(.08, .20)))
                b = g.uniform(0, 6.3)
                u = np.array((math.cos(b) * .7, math.sin(b) * .7, g.uniform(-.7, .2))) * g.uniform(.08, .14)
                v = np.array((-math.sin(b), math.cos(b), 0)) * g.uniform(.014, .024)
                B.faces([c, c + u * .45 + v, c + u, c + u * .45 - v], [(0, 1, 2, 3)], [((0, .5), (.45, 1), (1, .5), (.45, 0))], SAULE)
        ecrit(f"fv_saule{k}", B)


# ------------------------------------------------------------------ abords : clôtures, poteaux, boîtes, panneaux, petits objets
def roue(B, c, R, mat, rais=12, ep=.1, axe="x", jante=.07):
    c = np.asarray(c, float)
    u, v = (np.array((0., 1, 0)), np.array((0., 0, 1))) if axe == "x" else (np.array((1., 0, 0)), np.array((0., 0, 1)))
    w = np.cross(u, v)
    P = [c + (u * math.cos(a) + v * math.sin(a)) * R for a in np.linspace(0, 2 * math.pi, 33)]
    B.tube(P, jante, mat, 6, False)
    for k in range(rais):
        a = 2 * math.pi * k / rais
        B.tube([c, c + (u * math.cos(a) + v * math.sin(a)) * R], jante * .55, mat, 5)
    B.tube([c - w * ep, c + w * ep], jante * 2.2, mat, 10)


def lot_abords():
    g = random.Random(21)
    B = Bois()                                                        # clôture de planches, 3 m
    for x in (-1.5, 0.0):
        B.poutre((x, 0, -.3), (x + g.uniform(-.03, .03), g.uniform(-.03, .03), 1.28), .12, .12, BLANC, haut=(0, 1, 0))
    for z in (.42, .78, 1.12):
        B.poutre((-1.55, -.075, z + g.uniform(-.03, .03)), (1.53, -.075, z + g.uniform(-.05, .05)), .03, .11, BLANC, haut=(0, 0, 1))
    ecrit("fv_cloture", B)
    B = Bois()
    for x in (-1.5, -.5, .5):
        B.tube([(x, 0, -.3), (x + g.uniform(-.04, .04), g.uniform(-.04, .04), g.uniform(1.0, 1.25))], g.uniform(.045, .065), GRIS, 7)
    for z in (.4, .7, .98):
        P = [(x, .055, z - .025 * math.sin(math.pi * ((x + 1.5) % 1.0))) for x in np.linspace(-1.5, 1.5, 16)]
        B.tube(P, .006, FIL, 3, False)
        for x in np.arange(-1.4, 1.5, .28):
            B.tube([(x - .022, .055, z - .022), (x + .022, .055, z + .022)], .004, FIL, 3)
            B.tube([(x - .022, .055, z + .022), (x + .022, .055, z - .022)], .004, FIL, 3)
    ecrit("fv_barbele", B)
    B = Bois()                                                        # grille du cimetière
    for x in np.arange(-1.5, 1.5, .14):
        B.tube([(x, 0, -.1), (x, 0, 1.15)], .009, FER, 4)
        B.tourne(x, 0, [(1.15, .022), (1.20, .014), (1.26, .002)], FER, 4)
    for z in (.18, 1.0):
        B.boite((-1.5, -.012, z), (1.5, .012, z + .035), FER)
    B.boite((-1.53, -.035, -.2), (-1.47, .035, 1.3), FER)
    ecrit("fv_grille", B)
    B = Bois()                                                        # poteau télégraphique
    B.tube([(0, 0, -.5), (.02, 0, 4.0), (0, .02, 8.6)], [.16, .135, .10], CREOSOTE, 9)
    for z, l in ((8.3, 1.0), (7.75, .75)):
        B.boite((-.05, -l, z - .05), (.05, l, z + .05), CREOSOTE)
        for y in (-l + .1, -l * .45, l * .45, l - .1):
            B.tourne(0, y, [(z + .05, .012), (z + .11, .035), (z + .17, .028), (z + .2, .006)], VITRE, 8)
    B.boite((-.135, -.06, 2.2), (-.125, .06, 2.42), TOLE_G)
    ecrit("fv_poteau", B)
    B = Bois()                                                        # fils d'une portée de 42 m (le long de +x)
    for y, z in ((-.9, 8.45), (-.4, 8.45), (.9, 8.45), (.65, 7.9)):
        B.tube([(x, y, z - .55 * math.sin(math.pi * x / 42.0)) for x in np.linspace(0, 42, 29)], .009, NOIR, 3, False)
    ecrit("fv_fil", B)
    if CALE:                                                           # les mêmes, penchés d'un dénivelé au décimètre (voir fleuve_plan)
        for n in sorted(json.load(open(PLAN / "fleuve.json", encoding="utf-8"))["copies"]):
            if n.startswith("fv_fil_"):
                d = int(n[8:]) * (.1 if n[7] == "h" else -.1)
                B = Bois()
                for y, z in ((-.9, 8.45), (-.4, 8.45), (.9, 8.45), (.65, 7.9)):
                    B.tube([(x, y, z + d * x / 42.0 - .55 * math.sin(math.pi * x / 42.0)) for x in np.linspace(0, 42, 29)], .009, NOIR, 3, False)
                ecrit(n, B)
    for k, (m, pen) in enumerate(((TOLE_G, 0.0), (ROUILLE, .06), (VERT, -.04))):
        B = Bois()
        B.poutre((0, 0, -.3), (pen, 0, 1.05), .09, .09, GRIS, haut=(0, 1, 0))
        P = [(-.11, 1.05)] + [(.11 * math.cos(a), 1.17 + .11 * math.sin(a)) for a in np.linspace(0, math.pi, 9)][::1] + [(-.11, 1.05)]
        P = [(.11, 1.05)] + [(.11 * math.cos(a), 1.17 + .11 * math.sin(a)) for a in np.linspace(0, math.pi, 9)] + [(-.11, 1.05)]
        for (x0, z0), (x1, z1) in zip(P, P[1:] + P[:1]):
            pan(B, [(x0 + pen, -.24, z0), (x1 + pen, -.24, z1), (x1 + pen, .24, z1), (x0 + pen, .24, z0)], m, True)
        for y in (-.24, .24):
            pan(B, [(x + pen, y, z) for x, z in P], m, True)
        B.boite((pen + .112, -.14, 1.12), (pen + .124, .04, 1.34 if k else 1.2), ROUGE)
        texte(B, ("BELLEROSE", "R.F.D. 2", "THIBODEAUX")[k], (pen - .115, 0, 1.15), (-1, 0, 0), .055, ENCRE)
        ecrit(f"fv_boite{k}", B)

    def panneau(nom, lignes, L, H, fond=CREME, encre=ENCRE, h=.2, fleche=0):
        B = Bois()
        for x in (-L * .38, L * .38):
            B.poutre((x, .04, -.4), (x, .04, 1.3 + H), .11, .11, CREOSOTE, haut=(0, 1, 0))
        monde(B, (-L / 2, -.04, 1.25), (L / 2, .02, 1.25 + H), fond)
        for i, (t, e) in enumerate(lignes):
            z = 1.25 + H - (i + .65) * H / (len(lignes) + .25)
            for y, n in ((-.043, (0, -1, 0)),):
                texte(B, t, (0, y, z), n, e, encre)
        if fleche:
            z = 1.30
            B.boite((-.35, -.05, z), (.35, -.042, z + .035), encre)
            x = .35 * fleche
            pan(B, [(x, -.052, z - .05), (x + .14 * fleche, -.052, z + .017), (x, -.052, z + .085)], encre, True)
        ecrit(nom, B)
    panneau("fv_panneau_ville", [("NOUVELLE-ORLÉANS", .19), ("VIEUX CARRÉ   12 milles", .14)], 2.3, .7, fleche=-1)
    panneau("fv_panneau_bayou", [("BAYOU SAINT-JEAN", .2), ("la piste des cyprès   6 milles", .12)], 2.3, .7, fleche=1)
    panneau("fv_panneau_habitation", [("HABITATION", .15), ("BELLEROSE", .27)], 1.8, .66, fond=BLANC)
    panneau("fv_panneau_sucrerie", [("SUCRERIE BELLEROSE", .17), ("défense d'entrer — murs fragiles", .10)], 1.9, .55, fond=TOLE_G)
    B = Bois()
    monde(B, (-.16, -.1, -.2), (.16, .1, .55), PIERRE)
    B.tourne(0, 0, [(.55, .16), (.62, .12), (.66, .02)], PIERRE, 12)
    texte(B, "N.O.", (0, -.103, .38), (0, -1, 0), .085, ENCRE)
    texte(B, "12", (0, -.103, .24), (0, -1, 0), .13, ENCRE)
    ecrit("fv_borne", B)
    B = Bois()                                                        # tonneau
    prof = [(0, .24), (.12, .285), (.3, .315), (.45, .325), (.6, .315), (.78, .285), (.9, .24)]
    B.tourne(0, 0, prof, SOMBRE, 16)
    for z, r in ((.08, .278), (.27, .316), (.63, .316), (.82, .278)):
        B.tube([(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 25)], .013, ROUILLE, 4, False)
    ecrit("fv_tonneau", B)
    B = Bois()
    for x, y, z, l, a in ((0, 0, 0, .62, .05), (.68, .05, 0, .55, -.2), (.2, 0, .46, .5, .3)):
        c, s = math.cos(a), math.sin(a)
        for i in range(5):
            zz = z + i * .09
            for dx, dy, lx, ly in ((0, -l / 2, l, .03), (0, l / 2, l, .03), (-l / 2, 0, .03, l), (l / 2, 0, .03, l)):
                u0, u1 = (-lx / 2, lx / 2) if lx > ly else (0, 0)
                v0, v1 = (0, 0) if lx > ly else (-ly / 2, ly / 2)
                P = lambda u, v: (x + c * u - s * v, y + s * u + c * v, zz + .04)
                B.poutre(P(dx + u0, dy + v0), P(dx + u1, dy + v1), .022, .07, GRIS_C)
    ecrit("fv_caisses", B)
    B = Bois()                                                        # banc de galerie (dos vers +y)
    for x in (-.8, .8):
        B.boite((x - .04, -.22, 0), (x + .04, -.14, .44), SOMBRE), B.boite((x - .04, .16, 0), (x + .04, .24, .95), SOMBRE)
        B.boite((x - .035, -.24, .62), (x + .035, .2, .67), SOMBRE)
    for k in range(4):
        B.boite((-.88, -.24 + k * .11, .44), (.88, -.15 + k * .11, .47), GRIS_C)
    for z in (.62, .76, .88):
        B.boite((-.86, .16, z), (.86, .19, z + .09), GRIS_C)
    ecrit("fv_banc", B)
    B = Bois()                                                        # charrette à canne, une ridelle tombée
    for x in (-.95, .95):
        roue(B, (x, .2, .72), .72, SOMBRE, 12, .14, "x", .06)
        B.tube([(x + .03 * (1 if x > 0 else -1), .2 + .72 * math.cos(a), .72 + .72 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 33)], .022, ROUILLE, 4, False)
    B.tube([(-1.1, .2, .72), (1.1, .2, .72)], .06, ROUILLE, 8)
    for x in np.arange(-.72, .75, .18):
        B.poutre((x, -1.35, .86), (x, 1.55, .9), .16, .045, GRIS)
    for x in (-.75, .75):
        B.poutre((x, -1.35, .8), (x, 1.6, .84), .09, .12, SOMBRE)
        B.poutre((x * .7, -1.35, .82), (x * .35, -3.0, .12), .08, .09, SOMBRE)
        for y in np.arange(-1.3, 1.6, .48):
            B.poutre((x, y, .9), (x * 1.08, y, 1.5), .06, .06, GRIS, haut=(0, 1, 0))
    B.poutre((-.81, -1.4, 1.42), (-.81, 1.6, 1.46), .05, .1, GRIS)
    B.poutre((.82, -1.4, 1.44), (1.15, 1.2, .9), .05, .1, GRIS)
    for i in range(70):
        p = np.array((g.uniform(-.6, .6), g.uniform(-1.2, 1.4), g.uniform(.94, 1.12)))
        B.tube([p, p + (g.gauss(0, .1), g.uniform(.3, .9), g.gauss(0, .04))], .016, CANNE_S, 4)
    ecrit("fv_charrette", B)
    B = Bois()                                                        # pompe à essence à globe, rouillée
    monde(B, (-.32, -.22, -.05), (.32, .22, .14), BETON)
    B.boite((-.23, -.16, .14), (.23, .16, 1.45), ROUGE)
    B.boite((-.27, -.19, 1.45), (.27, .19, 2.05), TOLE)
    for y, n in ((-.195, (0, -1, 0)), (.195, (0, 1, 0))):
        B.boite((-.19, y - .004, 1.55), (.19, y + .004, 1.95), CREME)
        texte(B, "GALLONS", (0, y + .008 * n[1], 1.62), n, .055, ENCRE)
        texte(B, "0 0 0 . 0", (0, y + .008 * n[1], 1.80), n, .08, ENCRE)
    B.tourne(0, 0, [(2.05, .06), (2.12, .05), (2.18, .14), (2.28, .185), (2.38, .14), (2.44, .02)], CREME, 14)
    B.tube([(.24, 0, 1.3), (.42, 0, .7), (.40, -.1, .35), (.28, -.18, .8), (.26, -.17, 1.15)], .022, NOIR, 6)
    B.boite((.23, -.21, 1.12), (.3, -.13, 1.26), FONTE)
    ecrit("fv_pompe", B)
    B = Bois()
    for i in range(3):
        x, y, h = g.uniform(-.14, .14), g.uniform(-.14, .14), g.uniform(.05, .16)
        B.tourne(x, y, [(0, .022), (h, .02), (h + .005, .002)], CIRE, 8)
        B.tourne(x, y, [(h + .008, .006), (h + .025, .009), (h + .05, .001)], FLAMME, 6)
    ecrit("fv_bougie", B)


# ------------------------------------------------------------------ l'épicerie au bord de la route
def lot_magasin():
    g, B, V = random.Random(31), Bois(), Bois()
    W, y0, y1, Z = 10.0, -2.6, 4.4, .42
    x0, x1 = -W / 2, W / 2
    H = 3.3
    for x in np.arange(x0 + .2, x1, 1.6):                            # piles de brique sous le plancher
        for y in (y0 - 2.6, y0, (y0 + y1) / 2, y1 - .2):
            monde(B, (x - .17, y - .17, -.1), (x + .17, y + .17, Z - .14), BRIQUE_V)
    monde(B, (x0 - .2, y0, Z - .14), (x1 + .2, y1, Z), PLANCHER)
    monde(B, (x0 - .2, y0 - 2.7, Z - .14), (x1 + .2, y0, Z - .01), GRIS)
    for k in range(2):
        monde(B, (-1.4, y0 - 2.7 - .34 * (2 - k), -.05), (1.4, y0 - 2.7 - .34 * (1 - k), Z * (k + 1) / 3), GRIS)
    facade = [(0.0, 1.5, Z - .15, Z + 2.55), (-3.1, 1.9, Z + .8, Z + 2.4), (3.1, 1.9, Z + .8, Z + 2.4)]
    mur(B, 0, y0, .14, x0, x1, Z, Z + H, CLINS_V, facade)
    mur(B, 0, y1 - .14, .14, x0, x1, Z, Z + H, CLINS_V, [(2.6, 1.1, Z + 1.0, Z + 2.3)])
    for xx in (x0, x1 - .14):
        mur(B, 1, xx, .14, y0 + .14, y1 - .14, Z, Z + H, CLINS_V, [(1.0, 1.2, Z + 1.0, Z + 2.3)])
    for z in np.arange(Z + .12, Z + H, .2):                          # recouvrement des clins
        for u, v, zb, zt in troue(x0, x1, z - .09, z + .09, facade):
            B.poutre((u, y0 - .014, (zb + zt) / 2), (v, y0 - .014, (zb + zt) / 2), .022, max(.02, zt - zb), CLINS_V, roulis=.07)
    for cx, w in ((-3.1, 1.9), (3.1, 1.9)):
        for i in range(3):
            xa = cx - w / 2 + i * w / 3
            if not (cx > 0 and i == 2):
                V.faces([(xa + .03, y0 + .05, Z + .83), (xa + w / 3 - .03, y0 + .05, Z + .83), (xa + w / 3 - .03, y0 + .05, Z + 2.37), (xa + .03, y0 + .05, Z + 2.37)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE)
            B.boite((xa - .025, y0 - .02, Z + .8), (xa + .025, y0 + .08, Z + 2.4), BOISERIE)
        for zz in (Z + .78, Z + 1.6, Z + 2.4):
            B.boite((cx - w / 2 - .06, y0 - .05, zz - .03), (cx + w / 2 + .06, y0 + .1, zz + .04), BOISERIE)
    # vantail ouvert vers l'intérieur
    B.poutre((-.75, y0 + .14, Z + 1.27), (-.55, y0 + 1.55, Z + 1.27), .05, 2.5, VOLET)
    B.boite((-.86, y0 - .06, Z), (-.76, y0 + .16, Z + 2.62), BOISERIE), B.boite((.76, y0 - .06, Z), (.86, y0 + .16, Z + 2.62), BOISERIE)
    B.boite((-.9, y0 - .1, Z + 2.55), (.9, y0 + .16, Z + 2.7), BOISERIE)
    # galerie, toit de tôle
    for x in (x0, x0 + 2.55, -1.4, 1.4, x1 - 2.55, x1):
        B.poutre((x, y0 - 2.55, Z), (x + g.uniform(-.02, .02), y0 - 2.55, Z + 2.85), .12, .12, BLANC, haut=(0, 1, 0))
        B.poutre((x, y0 - 2.55, Z + 2.45), (x, y0 - 2.1, Z + 2.85), .06, .08, BLANC)
    B.boite((x0 - .1, y0 - 2.66, Z + 2.82), (x1 + .1, y0 - 2.44, Z + 2.98), BLANC)
    for x in np.arange(x0 - .3, x1 + .3, .62):
        dz = g.uniform(-.02, .02)
        pan(B, [(x, y0 - 2.9, Z + 2.90 + dz), (x + .66, y0 - 2.9, Z + 2.88 + dz), (x + .66, y0 + .05, Z + 3.35), (x, y0 + .05, Z + 3.37)], TOLE if g.random() < .7 else TOLE_G, True)
        B.tube([(x + .33, y0 - 2.9, Z + 2.91 + dz), (x + .33, y0 + .05, Z + 3.385)], .025, TOLE, 5)
    for x in np.arange(x0, x1 + .1, 1.0):
        B.poutre((x, y0 - 2.7, Z + 2.86), (x, y0, Z + 3.3), .07, .1, GRIS)
    # fausse façade et enseigne
    monde(B, (x0 - .15, y0 - .04, Z + 3.3), (x1 + .15, y0 + .1, Z + 4.6), CLINS)
    monde(B, (x0 - .3, y0 - .1, Z + 4.6), (x1 + .3, y0 + .14, Z + 4.74), BOISERIE)
    monde(B, (-3.7, y0 - .09, Z + 3.5), (3.7, y0 - .045, Z + 4.45), CREME)
    texte(B, "ÉPICERIE THIBODEAUX", (0, y0 - .095, Z + 4.14), (0, -1, 0), .46, ROUGE)
    texte(B, "denrées  ·  essence  ·  appâts", (0, y0 - .095, Z + 3.70), (0, -1, 0), .23, ENCRE)
    for i in range(8):                                               # toit principal à deux pentes
        xa, xb = x0 - .35 + i * (W + .7) / 8, x0 - .35 + (i + 1) * (W + .7) / 8
        ym = (y0 + y1) / 2
        pan(B, [(xa, y0 + .1, Z + H + .05), (xb, y0 + .1, Z + H + .05), (xb, ym, Z + H + 1.25), (xa, ym, Z + H + 1.25)], TOLE_G if i % 3 == 0 else TOLE, True)
        pan(B, [(xb, y1 + .35, Z + H - .05), (xa, y1 + .35, Z + H - .05), (xa, ym, Z + H + 1.25), (xb, ym, Z + H + 1.25)], TOLE, True)
    for xx in (x0 + .02, x1 - .02):
        pan(B, [(xx, y0 + .14, Z + H), (xx, y1 - .14, Z + H), (xx, (y0 + y1) / 2, Z + H + 1.2)], CLINS_V, True)
    # dedans : comptoir, rayonnages, bocaux et boîtes
    monde(B, (x0 + .14, y0 + .14, Z + H - .06), (x1 - .14, y1 - .14, Z + H), GRIS)
    B.boite((-4.0, 1.5, Z), (-.4, 2.15, Z + 1.0), SOMBRE), B.boite((-4.1, 1.42, Z + 1.0), (-.3, 2.2, Z + 1.06), GRIS_C)
    def rayon_(xa, xb, y, sens):
        for z in (Z + .5, Z + 1.05, Z + 1.6, Z + 2.15):
            B.boite((xa, min(y, y + sens * .42), z), (xb, max(y, y + sens * .42), z + .035), GRIS_C)
            x = xa + .08
            while x < xb - .1:
                if g.random() < .72:
                    r, h = g.uniform(.035, .075), g.uniform(.1, .3)
                    B.tourne(x, y + sens * .2, [(z + .035, r), (z + .035 + h * .8, r), (z + .035 + h, r * .45), (z + .045 + h, .004)], g.choice((ROUGE, VERT, BLEU, CREME, VITRE, LAITON, ROUILLE)), 10)
                x += g.uniform(.12, .26)
        for x in np.arange(xa, xb + .01, (xb - xa) / 3):
            B.boite((x - .02, min(y, y + sens * .42), Z), (x + .02, max(y, y + sens * .42), Z + 2.2), SOMBRE)
    rayon_(-4.8, -.6, y1 - .14, -1)
    rayon_(.9, 4.8, y1 - .14, -1)
    for x, y in ((3.9, .2), (4.3, 1.0), (-4.3, -1.5), (3.6, -1.7)):
        B.tourne(x, y, [(Z, .24), (Z + .35, .31), (Z + .7, .24)], SOMBRE, 14)
        B.tourne(x, y, [(Z + .7, .2), (Z + .72, .002)], CORDE, 12)
    B.tube([(.2, .6, Z + H - .06), (.2, .6, Z + 2.75)], .006, FER, 4)
    B.tourne(.2, .6, [(Z + 2.62, .02), (Z + 2.66, .06), (Z + 2.74, .04), (Z + 2.76, .008)], AMBRE, 10)
    B.tourne(.2, .6, [(Z + 2.73, .2), (Z + 2.83, .03)], VERT, 16)
    B.tourne(-2.0, y0 - 2.0, [(Z + 2.6, .02), (Z + 2.64, .055), (Z + 2.71, .035), (Z + 2.74, .006)], AMBRE, 10)
    B.tube([(-2.0, y0 - 2.0, Z + 2.74), (-2.0, y0 - 2.0, Z + 2.92)], .006, FER, 4)
    lierre_mur(B, g, 1, x0 - .02, -1, y0 + 1, y1, Z, 2.8, 900)
    # réclames de tôle, roue de charrette, banc et glacière sous la galerie
    for x, z, r, fond, mot, encre in ((-4.3, Z + 3.95, .40, ROUGE, "CAFÉ", CREME), (4.35, Z + 3.95, .40, BLEU, "SODA", CREME), (-1.15, Z + 2.9, .0, None, "", None)):
        if r:
            B.tube([(x, y0 - .06, z), (x, y0 - .11, z)], r, fond, 20)
            texte(B, mot, (x, y0 - .115, z - .08), (0, -1, 0), .20, encre)
    for xa, xb, z0_, z1_, fond, mot, encre in ((-4.85, -4.15, Z + 1.0, Z + 1.55, CREME, "APPÂTS", ROUGE), (4.2, 4.9, Z + 1.3, Z + 1.8, BLEU, "BIÈRE\nFRAÎCHE", CREME),
                                             (1.5, 2.05, Z + 1.95, Z + 2.45, ROUGE, "POSTE", CREME)):
        B.boite((xa, y0 - .07, z0_), (xb, y0 - .045, z1_), fond)
        texte(B, mot, ((xa + xb) / 2, y0 - .075, z1_ - .22), (0, -1, 0), .13, encre)
    B.boite((1.9, y0 - .85, Z), (3.3, y0 - .2, Z + .95), BLANC), B.boite((1.86, y0 - .89, Z + .95), (3.34, y0 - .18, Z + 1.02), BOISERIE)
    texte(B, "GLACE", (2.6, y0 - .86, Z + .42), (0, -1, 0), .30, BLEU)
    B.boite((-4.0, y0 - .75, Z + .42), (-2.0, y0 - .32, Z + .48), SOMBRE)
    B.boite((-4.0, y0 - .36, Z + .48), (-2.0, y0 - .30, Z + .95), SOMBRE)
    for x in (-3.9, -2.14):
        B.boite((x, y0 - .72, Z), (x + .05, y0 - .34, Z + .42), FER)
    roue(B, (0.0, y0 - .12, Z + 3.02), .26, SOMBRE, 10, .05, "y", .035)
    ecrit("fv_magasin", B)
    ecrit("fv_magasin_vitres__verre", V)


# ------------------------------------------------------------------ la maison de l'habitation (rez-de-chaussée ouvert)
ZP, H1, H2 = .52, 3.9, 3.5
MX, MY, GAL = 9.4, 6.2, 2.9                                            # demi-largeur, demi-profondeur, galerie


def colonne_brique(B, x, y, z0, z1, mat=ENDUIT, penche=0.):
    B.boite((x - .3, y - .3, z0 - .1), (x + .3, y + .3, z0 + .16), BRIQUE_V)
    P = [(x + penche * t, y, z0 + .16 + (z1 - z0 - .3) * t) for t in np.linspace(0, 1, 5)]
    B.tube(P, [.245, .245, .235, .22, .21], mat, 16)
    B.boite((x + penche - .29, y - .29, z1 - .15), (x + penche + .29, y + .29, z1), BOISERIE)


def rambarde(B, g, x0, x1, y, z, manque=.12, axe=0):
    P = (lambda u, w: (u, y, w)) if axe == 0 else (lambda u, w: (y, u, w))
    B.poutre(P(x0, z + .95), P(x1, z + .95 - (g.uniform(.1, .3) if g.random() < manque else 0)), .09, .07, BOISERIE)
    B.poutre(P(x0, z + .1), P(x1, z + .1), .07, .06, BOISERIE)
    for u in np.arange(x0 + .12, x1 - .05, .17):
        if g.random() > manque:
            q = P(u, 0)
            B.tourne(q[0], q[1], [(z + .13, .028), (z + .3, .045), (z + .48, .022), (z + .82, .022), (z + .93, .032)], BOISERIE, 6)


# ------------------------------------------------------------------ les toiles : peintes par le projet (portraits et paysages vernis, craquelés)
def _bruit2(g, h, w, pas_x, pas_y):
    nx, ny = int(w / pas_x) + 3, int(h / pas_y) + 3
    G = g.random((ny, nx))
    x, y = np.arange(w) / pas_x, np.arange(h) / pas_y
    ix, iy = x.astype(int), y.astype(int)
    fx, fy = x - ix, (y - iy)[:, None]
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = G[iy][:, ix], G[iy][:, ix + 1]
    c, d = G[iy + 1][:, ix], G[iy + 1][:, ix + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _toile(k, portrait):
    """Image (h, w, 3), ligne 0 en haut."""
    g = np.random.default_rng(900 + k * 2 + portrait)
    w, h = (256, 344) if portrait else (384, 256)
    X, Y = np.meshgrid(np.arange(w), np.arange(h))
    u, v = (X - w / 2) / (w / 2), (h / 2 - Y) / (w / 2)                 # v vers le haut

    def mele(img, masque, couleur):
        return img + (np.array(couleur, float) - img) * np.clip(masque, 0, 1)[..., None]

    def rond(cu, cv, ru, rv, doux=.06):
        return np.clip((1 - np.sqrt(((u - cu) / ru) ** 2 + ((v - cv) / rv) ** 2)) / doux + .5, 0, 1)

    def tache(cu, cv, ru, rv):
        return np.exp(-(((u - cu) / ru) ** 2 + ((v - cv) / rv) ** 2))

    fond = _bruit2(g, h, w, 30, 30)
    if portrait:
        femme = k % 2 == 0
        img = np.zeros((h, w, 3)) + (.13, .095, .065)
        img = mele(img, tache(-.3, .45, .85, .9) * .9, (.33, .25, .155))
        habit = ((.13, .20, .16), (.07, .065, .075), (.30, .10, .09), (.085, .085, .10))[k % 4]
        chev = ((.09, .055, .035), (.055, .04, .035), (.24, .14, .065), (.33, .31, .28))[k % 4]
        chair = np.array((.74, .55, .42)) * g.uniform(.9, 1.04)
        if femme:                                                      # chignon derrière la tête
            img = mele(img, rond(.02, .70, .24, .20, .1), chev)
        img = mele(img, rond(0, .30, .43, .55, .05) * (v > -.02 if femme else v > .22), chev)
        epaules = np.clip((1 - ((np.abs(u) / .86) ** 2.6 + (np.clip(v + 1.45, 0, 9) / 1.02) ** 2.2)) * 7, 0, 1)
        img = mele(img, epaules, habit)
        img = mele(img, epaules * tache(-.5, -.75, .25, .4) * .5, np.array(habit) * 2.2)
        img = mele(img, rond(0, -.20, .15, .30) * (v < .02), chair * .78)        # cou, dans l'ombre du menton
        col = np.clip((.30 - np.abs(u) - (-.34 - v) * .75) * 14, 0, 1) * (v < -.33) * (v > -.72)
        img = mele(img, col, (.80, .76, .65))
        img = mele(img, col * tache(.12, -.5, .1, .15), (.52, .48, .40))
        if not femme:
            img = mele(img, ((np.abs(u) < .06 + (-.52 - v) * .08) & (v < -.46) & (v > -.95)).astype(float), (.05, .045, .05))   # cravate
        else:
            img = mele(img, rond(0, -.62, .045, .06, .25), (.62, .46, .18))        # broche
        visage = rond(0, .22, .31, .43, .05)
        img = mele(img, visage, chair)
        img = mele(img, visage * np.clip((u + .02) / .36, 0, 1) * .85, chair * (.62, .55, .54))      # joue dans l'ombre
        img = mele(img, visage * tache(-.12, .48, .14, .12) * .7, chair * 1.14)
        for cu in (-.165, .09):
            img = mele(img, visage * tache(cu, .08, .085, .06) * .5, (.66, .30, .24))              # joues
        for cu in (-.125, .125):
            img = mele(img, visage * tache(cu, .29, .105, .07) * .75, chair * (.55, .45, .42))    # orbite
            img = mele(img, rond(cu, .272, .062, .026, .25), (.66, .60, .52))
            img = mele(img, rond(cu + .008, .272, .026, .028, .3), (.09, .055, .035))
            img = mele(img, rond(cu - .004, .281, .007, .007, .6), (.9, .88, .8))
            img = mele(img, tache(cu, .306, .07, .011) * .9, (.22, .11, .08))                      # paupière
            img = mele(img, tache(cu * 1.05, .365, .09, .013) * .85, np.array(chev) * 1.1)          # sourcil
        img = mele(img, tache(.035, .17, .022, .13) * .75, chair * (.60, .48, .45))                # arête du nez
        img = mele(img, tache(-.012, .17, .016, .12) * .7, chair * 1.16)
        img = mele(img, tache(.008, .06, .06, .018) * .8, chair * (.55, .40, .36))
        img = mele(img, rond(0, -.035, .10, .030, .4), (.55, .24, .20))
        img = mele(img, tache(0, -.035, .10, .007), (.26, .09, .08))
        img = mele(img, tache(0, -.09, .08, .018) * .6, chair * (.62, .5, .46))
        meche = rond(0, .56, .36, .17, .12) * (1 - rond(-.05, .36, .29, .24, .1)) + rond(-.31, .30, .085, .27, .2) + rond(.31, .30, .085, .27, .2)
        img = mele(img, meche, chev)
        img = mele(img, meche * np.clip(_bruit2(g, h, w, 3, 14) - .5, 0, 1) * 1.3, np.array(chev) * 2.4)
    else:
        hz = -.06
        t = np.clip((v - hz) / .7, 0, 1)
        img = np.array((.86, .68, .42)) * (1 - t)[..., None] + np.array((.34, .42, .48)) * t[..., None]
        nu = np.clip((_bruit2(g, h, w, 60, 16) * .65 + _bruit2(g, h, w, 18, 7) * .35 - .5) * 3.2, 0, 1) * (v > hz)
        img = mele(img, nu * .7, (.90, .80, .62))
        lisiere = hz + .06 + .16 * _bruit2(g, h, w, 40, 999)[0] + .09 * _bruit2(g, h, w, 9, 999)[0]
        bois = (v < lisiere) & (v > hz)
        img = mele(img, bois * .95, (.14, .17, .10))
        img = mele(img, bois * np.clip(_bruit2(g, h, w, 6, 5) - .45, 0, 1), (.30, .30, .14))
        eau = v <= hz
        ref = img[np.clip(2 * int(h / 2 - hz * w / 2) - Y, 0, h - 1), np.clip(X + ((_bruit2(g, h, w, 24, 3) - .5) * 9).astype(int), 0, w - 1)]
        img = np.where(eau[..., None], ref * (.66, .64, .58), img)
        img = mele(img, eau * np.clip((_bruit2(g, h, w, 30, 2) - .66) * 4, 0, 1) * .6, (.72, .62, .42))
        img = mele(img, ((v < -.48 + .09 * _bruit2(g, h, w, 25, 999)[0]) | ((np.abs(u) > .78) & (v < -.3))).astype(float), (.075, .085, .04))
        for cu, ht in zip(g.uniform(-.95, -.5, 2).tolist() + [g.uniform(.6, .92)], (.62, .5, .55)):        # cyprès et leur mousse
            tronc = (np.abs(u - cu - .012 * np.sin(v * 9)) < .016 + .03 * np.clip(-.3 - v, 0, 1)) & (v < ht) & (v > -.45)
            img = mele(img, tronc.astype(float), (.10, .075, .05))
            for _ in range(9):
                du, dv = g.uniform(-.16, .16), g.uniform(ht - .28, ht + .06)
                m = rond(cu + du, dv, g.uniform(.07, .16), g.uniform(.03, .06), .8) * np.clip(_bruit2(g, h, w, 3, 9) * 1.8 - .4, 0, 1)
                img = mele(img, m, (.13, .16, .09) if g.random() < .6 else (.34, .36, .28))
        img = mele(img, rond(.14, hz - .1, .13, .022, .3), (.11, .07, .04))      # pirogue et passeur
        img = mele(img, rond(.17, hz - .045, .018, .055, .4), (.16, .09, .06))
    # la touche, le vernis jauni, les craquelures, l'ombre du cadre
    img = img * (1 + (_bruit2(g, h, w, 9, 3) - .5)[..., None] * .16 + (_bruit2(g, h, w, 2, 2) - .5)[..., None] * .10 + (fond - .5)[..., None] * .14)
    n = max(24, w * h // 700)
    C = np.c_[g.uniform(0, w, n), g.uniform(0, h, n)]
    D = np.sqrt((X[..., None] + (_bruit2(g, h, w, 7, 7) * 6)[..., None] - C[:, 0]) ** 2 + (Y[..., None] + (_bruit2(g, h, w, 7, 7) * 6)[..., None] - C[:, 1]) ** 2)
    D = np.partition(D, 1, axis=2)
    fente = np.clip(1.4 - (D[..., 1] - D[..., 0]), 0, 1) * np.clip(_bruit2(g, h, w, 40, 40) * 1.6 - .3, 0, 1)
    img = img * (1 - .28 * fente)[..., None]
    img = img * (1.0, .93, .74)
    img = img * (1 - .45 * np.clip((np.maximum(np.abs(u), np.abs(v) * w / h) - .72) / .28, 0, 1))[..., None]
    return np.clip(img, 0, 1)


TOILES = {}
ACCROCHES = {True: 0, False: 0}


def peinte(k, portrait):
    """Matière d'une toile : image écrite dans out/fleuve/ue/toiles, texture Unreal du même nom."""
    nom = f"fv_toile_{'portrait' if portrait else 'paysage'}{k}"
    d = SORTIE / "toiles" / nom
    f = d / "diff.png"
    buste = SORTIE / "toiles" / f"portrait{k}" / "diff.png"            # tools/fleuve_portraits.py
    if portrait and buste.exists():
        nom, f = f"fv_portrait_b{k}", buste
    if not f.exists():
        d.mkdir(parents=True, exist_ok=True)
        img = _toile(k, portrait)
        h, w, _ = img.shape
        im = bpy.data.images.new(nom, w, h, alpha=False)
        im.pixels.foreach_set(np.c_[img[::-1].reshape(-1, 3), np.ones(h * w)].astype(np.float32).ravel())
        im.filepath_raw, im.file_format = str(f), "PNG"
        im.save()
        bpy.data.images.remove(im)
    return _ajoute(nom, dict(genre="tex", im=dict(C=str(f), N=str(TEX / "painted_plaster_wall" / "nor.jpg"), R=str(TEX / "painted_plaster_wall" / "rough.jpg")),
                             teinte=[.9, .9, .9], gris=0., zoom=1., rug=.55, crasse=.12))


def tableau(B, g, x, y, z, l, h, n, penche=0.):
    """Cadre doré terni et toile peinte (paysage de bayou ou portrait), accroché au point (x, y), face vers n = (nx, ny)."""
    nx, ny = n
    u = (-ny, nx)
    def p(a, b, d):
        a2, b2 = a * math.cos(penche) - b * math.sin(penche), a * math.sin(penche) + b * math.cos(penche)
        return (x + u[0] * a2 + nx * d, y + u[1] * a2 + ny * d, z + b2)
    def plaque(a0, a1, b0, b1, d, mat):
        pan(B, [p(a0, b0, d), p(a1, b0, d), p(a1, b1, d), p(a0, b1, d)], mat, True)
    L, H = l / 2, h / 2
    for a0, a1, b0, b1 in ((-L - .07, L + .07, H, H + .07), (-L - .07, L + .07, -H - .07, -H), (-L - .07, -L, -H, H), (L, L + .07, -H, H)):
        for d in (.02, .05):
            plaque(a0, a1, b0, b1, d, LAITON if d > .03 else SOMBRE)
    portrait = h > l                                                   # la toile : une des images peintes, choisie par la place
    ACCROCHES[portrait] += 1                                            # à la suite : deux voisins ne montrent jamais la même
    mat = TOILES[portrait][ACCROCHES[portrait] % len(TOILES[portrait])]
    Q = [p(-L, -H, .028), p(L, -H, .028), p(L, H, .028), p(-L, H, .028)]
    B.faces(Q, [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], mat)


# ------------------------------------------------------------------ le mobilier qui reste : lustres, miroirs, bibelots, table mise, draps
def _cristal(B, x, y, z, l=.05, w=.011):
    """Pendeloque taillée : un losange à huit faces."""
    E = [(x + w, y, z), (x, y + w, z), (x - w, y, z), (x, y - w, z)]
    for i in range(4):
        pan(B, [E[i], E[(i + 1) % 4], (x, y, z + l * .4)], CRISTAL)
        pan(B, [E[(i + 1) % 4], E[i], (x, y, z - l * .6)], CRISTAL)


def _anneau(B, x, y, z, r, ep, mat, n=28):
    B.tube([(x + r * math.cos(a), y + r * math.sin(a), z) for a in np.linspace(0, math.tau, n + 1)], ep, mat, 6, False)


def rosace(B, x, y, z):
    """Rosace de plâtre au plafond."""
    for r, ep in ((.62, .030), (.50, .016), (.30, .026), (.16, .02)):
        _anneau(B, x, y, z - ep * .6, r, ep, MOULURE, 36)
    for i in range(16):
        a = math.tau * i / 16
        B.tube([(x + .17 * math.cos(a), y + .17 * math.sin(a), z - .012), (x + .34 * math.cos(a + .12), y + .34 * math.sin(a + .12), z - .02), (x + .48 * math.cos(a), y + .48 * math.sin(a), z - .006)], [.008, .028, .006], MOULURE, 5)


def glace(B, x, y, z0, l, h, n):
    """Grand miroir à cadre doré : moulures, perles et fronton à volutes. (x, y) sur le mur, face vers n."""
    nx, ny = n
    u = (-ny, nx)
    def p(a, z, d):
        return (x + u[0] * a + nx * d, y + u[1] * a + ny * d, z)
    L = l / 2
    pan(B, [p(-L, z0, .025), p(L, z0, .025), p(L, z0 + h, .025), p(-L, z0 + h, .025)], MIROIR, True)
    for marge, ep, d in ((0.0, .022, .040), (.05, .038, .045), (.105, .020, .035)):
        a, zb, zt = L + marge, z0 - marge, z0 + h + marge
        B.tube([p(-a, zb, d), p(a, zb, d), p(a, zt, d), p(-a, zt, d), p(-a, zb, d)], ep, LAITON, 8, False)
    for k in range(int(l / .055)):                                     # rang de perles
        q = p(-L + .03 + k * .055, z0 + h + .105, .055)
        B.tourne(q[0], q[1], [(q[2] - .016, .004), (q[2], .017), (q[2] + .016, .004)], LAITON, 6)
    haut = z0 + h + .12
    for s in (-1, 1):                                                  # fronton : deux volutes et une coquille
        B.tube([p(s * L * .9, haut, .045), p(s * L * .55, haut + .05, .05), p(s * L * .25, haut + .2, .05), p(s * .05, haut + .26, .05)], [.015, .03, .04, .03], LAITON, 8)
        B.tube([p(s * (L * .9 - .09 * math.cos(t) * (1 - t / 9)), haut + .07 + .07 * math.sin(t) * (1 - t / 9), .05) for t in np.linspace(0, 6.6, 18)], .013, LAITON, 6)
    for k in range(9):
        a = math.pi * (k + .5) / 9
        B.tube([p(0, haut + .22, .055), p(.17 * math.cos(a), haut + .22 + .19 * math.sin(a), .045)], [.012, .026], LAITON, 6)


def vase(B, x, y, z, h, mat, forme=0):
    pr = (((0, .045), (.03, .075), (.12, .03), (.3, .10), (.55, .115), (.75, .06), (.88, .035), (1.0, .075)),
          ((0, .07), (.08, .10), (.35, .135), (.6, .10), (.8, .045), (.92, .05), (1.0, .065)),
          ((0, .06), (.05, .045), (.2, .02), (.45, .055), (.7, .085), (1.0, .10)))[forme % 3]
    T_, R_ = np.array([t for t, _ in pr]), np.array([r for _, r in pr])          # profil adouci : une courbe, pas des troncs de cône
    t = np.linspace(0, 1, 34)
    R = np.interp(t, T_, R_)
    R[1:-1] = np.convolve(R, (.25, .5, .25), "same")[1:-1]
    B.tourne(x, y, [(z + h * a, b * h / .34) for a, b in zip(t, R)], mat, 36)


def bouquet_sec(B, g, x, y, z, n=22, h=.45):
    """Fleurs mortes : tiges brunes, têtes affaissées."""
    for i in range(n):
        a, e, l = g.uniform(0, 6.3), g.uniform(.1, .75), h * g.uniform(.5, 1.0)
        c, s = math.cos(a), math.sin(a)
        P = [(x, y, z), (x + c * l * e * .35, y + s * l * e * .35, z + l * .7), (x + c * l * e, y + s * l * e, z + l * (.9 - e * .4))]
        B.tube(P, .0028, FEUILLE_MORTE, 4, False)
        q = P[-1]
        for k in range(5):
            dx, dy = g.gauss(0, .02), g.gauss(0, .02)
            pan(B, [q, (q[0] + dx - .014, q[1] + dy, q[2] - .02), (q[0] + dx * 1.6, q[1] + dy * 1.6, q[2] - .045), (q[0] + dx + .014, q[1] + dy, q[2] - .02)], FEUILLE_MORTE, True)


def candelabre(B, g, x, y, z, axe=(1, 0), h=.42):
    B.tourne(x, y, [(z, .075), (z + .02, .08), (z + .05, .025), (z + h * .55, .016), (z + h * .65, .032), (z + h * .7, .012), (z + h * .92, .016)], LAITON, 12)
    u = np.array((axe[0], axe[1], 0.))
    for s in (-1, 0, 1):
        q = np.array((x, y, z + h * .92 + (0 if s else .06))) + u * .13 * s
        if s:
            B.tube([(x, y, z + h * .66), tuple((np.array((x, y, z + h * .68)) + u * .10 * s)), tuple(q)], .009, LAITON, 6, False)
        B.tourne(q[0], q[1], [(q[2], .008), (q[2] + .012, .03), (q[2] + .02, .011)], LAITON, 8)
        if g.random() < .8:
            B.tourne(q[0], q[1], [(q[2] + .02, .010), (q[2] + .02 + g.uniform(.04, .17), .009)], CIRE, 8)


def pendule(B, x, y, z, n):
    """Pendule de cheminée sous globe disparu."""
    nx, ny = n
    u = (-ny, nx)
    def bt(a0, a1, z0, z1, d, mat):
        P = [(x + u[0] * a + nx * q, y + u[1] * a + ny * q) for a in (a0, a1) for q in (-d, d)]
        monde(B, (min(p[0] for p in P), min(p[1] for p in P), z + z0), (max(p[0] for p in P), max(p[1] for p in P), z + z1), mat)
    bt(-.16, .16, 0, .05, .07, SOMBRE), bt(-.11, .11, .05, .30, .045, LAITON), bt(-.13, .13, .30, .33, .06, SOMBRE)
    for r, mat, d in ((.085, CIRE, .048), (.004, ENCRE, .052)):
        c = (x + nx * d, y + ny * d, z + .19)
        for t in range(16):
            a0, a1 = t * math.tau / 16, (t + 1) * math.tau / 16
            pan(B, [c, (c[0] + u[0] * r * math.cos(a0), c[1] + u[1] * r * math.cos(a0), c[2] + r * math.sin(a0)), (c[0] + u[0] * r * math.cos(a1), c[1] + u[1] * r * math.cos(a1), c[2] + r * math.sin(a1))], mat, True)
    B.tube([(x + nx * .055, y + ny * .055, z + .19), (x + nx * .055 + u[0] * .045, y + ny * .055 + u[1] * .045, z + .225)], .004, ENCRE, 4)
    B.tourne(x, y, [(z + .33, .03), (z + .37, .045), (z + .42, .012), (z + .47, .004)], LAITON, 10)


def livres(B, g, x, y, z, n=4, a=0.):
    for i in range(n):
        l, w, e = g.uniform(.17, .28), g.uniform(.12, .19), g.uniform(.025, .055)
        t = a + g.uniform(-.35, .35)
        c, s = math.cos(t), math.sin(t)
        B.poutre((x - c * l / 2, y - s * l / 2, z + e / 2), (x + c * l / 2, y + s * l / 2, z + e / 2), w, e, g.choice((RIDEAU, TAPIS_C, VERT, SOMBRE)))
        B.poutre((x - c * (l / 2 - .006), y - s * (l / 2 - .006), z + e / 2), (x + c * (l / 2 + .002), y + s * (l / 2 + .002), z + e / 2), w * .94, e * .7, CIRE)
        z += e


def assiette(B, x, y, z, r=.125):
    B.tourne(x, y, [(z, r * .62), (z + .006, r * .66), (z + .02, r), (z + .024, r * .98), (z + .012, r * .6), (z + .011, .002)], PORCELAINE, 20)


def verre(B, x, y, z, couche=None):
    if couche is not None:                                             # renversé
        B.tube([(x, y, z + .032), (x + .09 * math.cos(couche), y + .09 * math.sin(couche), z + .022), (x + .16 * math.cos(couche), y + .16 * math.sin(couche), z + .03)], [.032, .006, .03], CRISTAL, 10, False)
        return
    B.tourne(x, y, [(z, .032), (z + .006, .028), (z + .012, .005), (z + .08, .005), (z + .10, .026), (z + .145, .034), (z + .17, .032)], CRISTAL, 12)


def table_mise(B, g, x, y, z):
    """Restes d'un dernier couvert : chemin de table (voir les draps), assiettes, verres, carafe, candélabres, fleurs mortes."""
    for dx, dy, a in ((-.47, -.72, 0), (-.47, .02, 0), (-.47, .74, 0), (.47, -.70, 3.1416), (.47, .72, 3.1416)):
        px, py = x + dx + g.uniform(-.03, .03), y + dy + g.uniform(-.05, .05)
        assiette(B, px, py, z)
        if g.random() < .5:
            assiette(B, px, py, z + .016, .09)
        verre(B, px - math.copysign(.02, dx), py + .19, z, g.uniform(0, 6.3) if g.random() < .2 else None)
        for k, d in enumerate((-.175, .175)):                          # couverts
            B.poutre((px - .07, py + d, z + .004), (px + .07, py + d + g.uniform(-.02, .02), z + .004), .012, .004, ARGENT)
    for dy in (-.45, .50):
        candelabre(B, g, x, y + dy, z, (0, 1), .46)
    vase(B, x, y + .03, z, .26, PORCELAINE_B, 2)
    bouquet_sec(B, g, x, y + .03, z + .22, 30, .42)
    B.tourne(x + .16, y - .2, [(z, .07), (z + .03, .09), (z + .12, .085), (z + .19, .022), (z + .27, .018), (z + .29, .028)], CRISTAL, 14)     # carafe
    assiette(B, x - .1, y + .28, z, .17)


def cheminee_garnie(B, g, fx, s, z):
    """Tablette de la cheminée (dessus en z) : vases, candélabres, pendule, cadres."""
    x = fx + s * .27
    pendule(B, x, 0., z, (s, 0))
    for t in (-1, 1):
        candelabre(B, g, x, t * .52, z, (0, 1), .36)
        for i in range(10):
            a = math.tau * i / 10
            _cristal(B, x + .06 * math.cos(a), t * .52 + .06 * math.sin(a), z + .17, .11, .009)
        vase(B, x + s * .03, t * .92, z, .34, PORCELAINE_B if t > 0 else PORCELAINE, 0)
        if t > 0:
            bouquet_sec(B, g, x + s * .03, t * .92, z + .3, 14, .3)
    vase(B, x, -.27, z, .16, PORCELAINE, 1)
    tableau(B, g, x - s * .06, .29, z + .11, .13, .17, (s, 0), .04)


def etoffe(B, boites, cx, cy, lx, ly, z, graine, frais=80, mat=None):
    """Drap jeté sur des meubles : simulation de tissu dans Blender (collision avec des boîtes et le plancher), figée en maillage.
    boites : (x0, y0, z0, x1, y1, z1) ; z : hauteur d'où on le laisse tomber."""
    if not veut("fv_maison_draps"):
        return
    sc = bpy.context.scene
    objets = []

    def objet(nom, V, F):
        me = bpy.data.meshes.new(nom)
        me.from_pydata(V, [], F)
        o = bpy.data.objects.new(nom, me)
        sc.collection.objects.link(o)
        objets.append(o)
        return o

    for i, (x0, y0, z0, x1, y1, z1) in enumerate(list(boites) + [(cx - 4, cy - 4, ZP - .2, cx + 4, cy + 4, ZP + .006)]):
        V = [(x, y, w) for w in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        o = objet(f"col{i}", V, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (1, 3, 7, 5), (0, 4, 6, 2)])
        o.modifiers.new("c", "COLLISION")
        o.collision.thickness_outer = .018
        o.collision.cloth_friction = 12.
    g = random.Random(graine)
    nx, ny = max(8, int(lx / .045)), max(8, int(ly / .045))
    a = g.uniform(-.12, .12)
    c, s = math.cos(a), math.sin(a)
    V = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = (i / nx - .5) * lx, (j / ny - .5) * ly
            V.append((cx + c * u - s * v, cy + s * u + c * v, z + .002 * g.random()))
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]
    o = objet("drap", V, F)
    m = o.modifiers.new("t", "CLOTH")
    r = m.settings
    r.quality, r.mass, r.air_damping = 8, .3, 2.0
    r.tension_stiffness = r.compression_stiffness = 12
    r.shear_stiffness, r.bending_stiffness = 6, .35
    k = m.collision_settings
    k.collision_quality, k.distance_min = 3, .008
    k.use_self_collision, k.self_distance_min = True, .006
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frais
    for f in range(1, frais + 1):
        sc.frame_set(f)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    P = np.array([v.co[:] for v in me.vertices])
    N = np.array([v.normal[:] for v in me.vertices])
    ev.to_mesh_clear()
    for o_ in objets:
        d = o_.data
        bpy.data.objects.remove(o_)
        bpy.data.meshes.remove(d)
    sc.frame_set(1)
    UV = [[(V[i][0], V[i][1]) for i in f] for f in F]
    mat = DRAP if mat is None else mat
    B.faces(P, F, UV, mat)
    B.faces(P - N * .004, [f[::-1] for f in F], [u[::-1] for u in UV], mat)


def lambeau(B, g, x, y, z, n, l, h, papier):
    """Papier peint arraché : l'enduit à nu en tache déchiquetée, le lé qui pend en se recourbant, une auréole d'humidité au-dessus."""
    nx, ny = n
    u = (-ny, nx)
    p = lambda a, b, d: (x + u[0] * a + nx * d, y + u[1] * a + ny * d, z + b)
    m = 26
    bord = []
    for i in range(m):
        t = math.tau * i / m
        k = g.uniform(.55, 1.12) * (1 + .25 * math.sin(3 * t + z))
        bord.append((l / 2 * k * math.cos(t), h / 2 * k * math.sin(t)))
    for i in range(m):
        (a0, b0), (a1, b1) = bord[i], bord[(i + 1) % m]
        pan(B, [p(0, 0, .012), p(a0, b0, .012), p(a1, b1, .012)], ENDUIT, True)
        pan(B, [p(a0, b0, .012), p(a0 * 1.07, b0 * 1.07, .010), p(a1 * 1.07, b1 * 1.07, .010), p(a1, b1, .012)], PLATRE, True)
    haut, w = h * .42, l * g.uniform(.26, .40)                          # le lé décollé, qui retombe en boucle
    prof = [(haut, .014), (haut - .05, .07), (haut - .16, .13), (haut - .32, .16), (haut - .48, .14), (haut - .56, .09), (haut - .57, .06)]
    dx = g.uniform(-.15, .15) * l
    for i, ((b0, d0), (b1, d1)) in enumerate(zip(prof, prof[1:])):
        w0, w1 = w * (1 - .09 * i), w * (1 - .09 * (i + 1))
        pan(B, [p(dx - w0 / 2, b0, d0), p(dx + w0 / 2, b0, d0), p(dx + w1 / 2 + .01, b1, d1), p(dx - w1 / 2 - .02, b1, d1)], papier if i < 2 else MOULURE, True)


def draps_maison():
    """Les meubles sous leurs draps, le chemin de table : maillage à part, lissé."""
    B = Bois()
    def m(cx, cy, dx, dy, z0, z1):
        return (cx + dx[0], cy + dy[0], ZP + z0, cx + dx[1], cy + dy[1], ZP + z1)
    # canapé
    etoffe(B, [m(-6.6, -3.6, (-.8, .8), (-.34, .36), .1, .46), m(-6.6, -3.6, (-.8, .8), (-.36, -.16), .46, .95), m(-6.6, -3.6, (-.82, -.62), (-.3, .36), .46, .68), m(-6.6, -3.6, (.62, .82), (-.3, .36), .46, .68)],
           -6.6, -3.58, 2.5, 1.75, ZP + 1.02, 3)
    # fauteuil à haut dossier
    etoffe(B, [m(-4.2, 3.6, (-.38, .38), (-.36, .36), .1, .48), m(-4.2, 3.6, (-.34, .34), (.2, .36), .48, 1.18), m(-4.2, 3.6, (-.42, -.28), (-.3, .3), .48, .7), m(-4.2, 3.6, (.28, .42), (-.3, .3), .48, .7)],
           -4.2, 3.55, 1.85, 1.95, ZP + 1.24, 5)
    # secrétaire
    etoffe(B, [m(7.2, 4.3, (-.62, .62), (-.28, .28), 0, 1.12), m(7.2, 4.3, (-.5, .5), (.0, .26), 1.12, 1.42)], 7.2, 4.28, 2.0, 1.7, ZP + 1.48, 8)
    # guéridon et ce qu'on y a laissé
    etoffe(B, [m(5.0, -4.3, (-.36, .36), (-.36, .36), .70, .76), m(5.0, -4.3, (-.06, .06), (-.06, .06), 0, .72), m(5.12, -4.22, (-.08, .08), (-.08, .08), .76, 1.08)], 5.0, -4.3, 1.55, 1.55, ZP + 1.14, 11)
    # chemin de table jauni, qui retombe aux deux bouts
    etoffe(B, [(6.2 - .66, .6 - 1.76, ZP + .72, 6.2 + .66, .6 + 1.76, ZP + .79)], 6.2, .6, .56, 4.3, ZP + .815, 21, 60, NAPPE)
    ecrit("fv_maison_draps", B, True)


def amenagement(B, T, g, FS):
    """Ce qui reste accroché et posé : portraits, paysages, rideaux fanés aux pignons, tapis, piano droit du hall."""
    xi, yi = MX - .26, MY - .26
    for s in (-1, 1):                                                  # pignons : de part et d'autre de la cheminée et au-dessus
        n = (-s, 0)
        if s > 0:
            tableau(B, g, s * (xi - .33), 0, ZP + 2.25, .95, .62, n)
        else:                                                          # trumeau au cadre doré au-dessus de la cheminée du salon
            glace(B, -xi + .325, 0., ZP + 1.52, 1.12, 1.6, n)
        tableau(B, g, s * xi, -1.75, ZP + 2.0, .55, .75, n, g.uniform(-.02, .02))
        tableau(B, g, s * xi, 1.75, ZP + 2.0, .55, .75, n, g.uniform(-.09, .09))
        tableau(B, g, s * xi, -4.85, ZP + 1.9, .9, .62, n)
    baies = [(x, y, n) for x in (-7.4, -4.6, 4.6, 7.4) for y, n in ((-yi, (0, 1)), (yi, (0, -1)))]
    baies += [(s * xi, y, (-s, 0)) for s in (-1, 1) for y in (-3.2, 3.2)]
    for x, y, (nx, ny) in baies:                                       # velours relevés par des embrasses, cantonnières à festons
        u = (-ny, nx)
        tissu = FS.VELOURS_V if x < 0 else FS.VELOURS_G
        for c in (-.66, .66):
            cote = math.copysign(1, c) * (u[0] if u[0] else u[1])
            tombe = (x, y, c) == (7.4, yi, .66)                        # un rideau arraché d'un côté
            rideau_ = FS.rideau
            rideau_(T, g, x + u[0] * abs(c) * (cote), y + u[1] * abs(c) * (cote), ZP + (.75 if tombe else .02), ZP + 3.36, .60, (nx, ny), cote, tissu, .9 if tombe else 0.)
        FS.feston(T, g, x, y, ZP + 3.46, 1.75, (nx, ny), tissu)
    salon = FS.tapis("fv_tapis_salon", 4.2, 5.2, (.70, .60, .43), (.42, .09, .10), (.80, .72, .55), (.11, .17, .33), 5)
    manger = FS.tapis("fv_tapis_manger", 4.0, 5.4, (.36, .08, .08), (.10, .13, .24), (.70, .56, .32), (.55, .22, .12), 8)
    FS.pose_tapis(B, salon, -8.3, -4.1, -2.0, 3.2, True)
    FS.pose_tapis(B, manger, 4.2, 8.2, -2.1, 3.3)
    px, py = -6.0, -yi + .34                                           # piano droit contre le mur de façade, côté salon
    monde(B, (px - .75, py - .3, ZP), (px + .75, py, ZP + 1.25), SOMBRE)
    monde(B, (px - .78, py - .33, ZP + 1.25), (px + .78, py + .03, ZP + 1.30), SOMBRE)
    monde(B, (px - .72, py, ZP + .66), (px + .72, py + .28, ZP + .72), SOMBRE)
    monde(B, (px - .68, py + .02, ZP + .72), (px + .68, py + .24, ZP + .745), MOULURE)
    for i in range(34):
        if i % 7 not in (2, 6):
            x = px - .66 + i * .039
            monde(B, (x, py + .02, ZP + .745), (x + .022, py + .15, ZP + .765), ENCRE)
    for x in (px - .72, px + .68):
        monde(B, (x, py + .2, ZP), (x + .05, py + .27, ZP + .66), SOMBRE)
    for x, y, a in ((-2.5, 1.6, (1, 0)), (2.5, -.2, (-1, 0))):         # hall : un grand portrait de chaque côté, entre les portes
        tableau(B, g, x, y, ZP + 2.15, .72, 1.0, a)


def lot_maison():
    TOILES[True] = [peinte(k, True) for k in range(5)]
    TOILES[False] = [peinte(k, False) for k in range(3)]
    g, B, V, I = random.Random(41), Bois(), Bois(), Bois()
    z1, z2 = ZP + H1, ZP + H1 + H2
    # soubassement bas et perron
    for xa, xb, ya, yb in ((-MX - .3, MX + .3, -MY - GAL, MY + GAL),):
        monde(B, (xa, ya, -.15), (xb, yb, ZP - .06), BRIQUE_V)
        monde(B, (xa - .06, ya - .06, ZP - .1), (xb + .06, -MY, ZP), BRIQUE_SOL)
        monde(B, (xa - .06, MY, ZP - .1), (xb + .06, yb + .06, ZP), BRIQUE_SOL)
    for s in (-1, 1):
        for y, sens in ((-MY - GAL, -1), (MY + GAL, 1)):
            for k in range(2):
                ya, yb = sorted((y + sens * .36 * (k + 1), y + sens * .36 * k))
                monde(B, (-2.2, ya, -.1), (2.2, yb, ZP * (2 - k) / 3), BRIQUE_SOL)
    # façades : cinq baies à chaque niveau, l'entrée au milieu
    X = (-7.4, -4.6, 0.0, 4.6, 7.4)
    avant = [(x, 1.2, ZP, ZP + 3.05) for x in X if x] + [(0.0, 1.9, ZP - .1, ZP + 3.15)]
    haut = [(x, 1.15, z1 + .1, z1 + 2.85) for x in X]
    cote = [(y, 1.15, ZP + .8, ZP + 3.0) for y in (-3.2, 3.2)] + [(y, 1.1, z1 + .7, z1 + 2.8) for y in (-3.2, 3.2)]
    for y, sens in ((-MY, 1), (MY - .25, -1)):
        mur(B, 0, y, .25, -MX, MX, ZP, z1, ENDUIT, avant)
        mur(B, 0, y, .25, -MX, MX, z1, z2, BLANC, haut)
    for x in (-MX, MX - .25):
        mur(B, 1, x, .25, -MY + .25, MY - .25, ZP, z1, ENDUIT, cote[:2])
        mur(B, 1, x, .25, -MY + .25, MY - .25, z1, z2, BLANC, cote[2:])
    etats = iter([0, 1, 0, 3, 2, 0, 0, 3, 1, 0, 2, 0, 0, 0, 1, 3])
    for x in X:
        if x:
            porte_fenetre(B, V, g, x, -MY - .0, ZP, 1.2, 3.05, next(etats, 0))
        porte_fenetre(B, V, g, x, -MY - .0, z1 + .1, 1.15, 2.75, next(etats, 0))
    for x in X:                                                        # arrière : mêmes baies, retournées
        for zz, h, w in ((ZP, 3.05, 1.2), (z1 + .1, 2.75, 1.15)):
            if zz == ZP and x == 0:
                continue
            etat = next(etats, 0)
            Ba, Va = Bois(), Bois()
            porte_fenetre(Ba, Va, g, -x, -MY, zz, w, h, etat)
            for src, dst in ((Ba, B), (Va, V)):
                if src.v:
                    P = np.concatenate(src.v).copy()
                    P[:, :2] *= -1
                    n0 = dst.n
                    dst.v.append(P)
                    dst.f += [[i + n0 for i in f] for f in src.f]
                    dst.uv += src.uv
                    dst.m += src.m
                    dst.n += len(P)
    for s, xx in ((-1, -MX), (1, MX)):                                 # pignons : fenêtres à persiennes
        for y, w, zb, zt in cote:
            # face tournée vers le dehors des deux côtés : de l'intérieur la vitre ne se voit pas, on regarde au travers
            V.faces([(xx - s * .1, y - s * w / 2, zb), (xx - s * .1, y + s * w / 2, zb), (xx - s * .1, y + s * w / 2, zt), (xx - s * .1, y - s * w / 2, zt)], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE)
            B.boite((xx - .14, y - .68, zt), (xx + .14, y + .68, zt + .14), BOISERIE), B.boite((xx - .16, y - .68, zb - .1), (xx + .16, y + .68, zb), BOISERIE)
            for zz in (zb, (zb + zt) / 2, zt - .04):
                B.boite((xx - .1, y - w / 2, zz), (xx + .02 if s > 0 else xx + .1, y + w / 2, zz + .04), BOISERIE)
            B.boite((xx - .06, y - .025, zb), (xx + .06, y + .025, zt), BOISERIE)
            for t in (-1, 1):
                if g.random() < .7:
                    B.poutre((xx + s * .04, y + t * (w / 2 + .3), zb), (xx + s * .04, y + t * (w / 2 + .3) + g.uniform(-.1, .1), zt), .5, .045, VOLET, haut=(1, 0, 0))
    # galeries avant et arrière : colonnes de brique enduite en bas, colonnettes de bois en haut
    cols = (-9.2, -6.0, -2.4, 2.4, 6.0, 9.2)
    for y in (-MY - GAL + .3, MY + GAL - .3):
        for i, x in enumerate(cols):
            colonne_brique(B, x, y, ZP, z1 - .28, ENDUIT if (i + (y > 0)) % 4 else BRIQUE_V, .07 if (x, y < 0) == (6.0, True) else 0.0)
            B.tube([(x, y, z1), (x + g.uniform(-.03, .03), y, z2 - .2)], .085, BOISERIE, 10)
            B.tourne(x, y, [(z1, .14), (z1 + .28, .1), (z1 + .34, .085)], BOISERIE, 10)
            B.tourne(x, y, [(z2 - .5, .085), (z2 - .34, .12), (z2 - .2, .14)], BOISERIE, 10)
        for a, b in zip(cols[:-1], cols[1:]):
            rambarde(B, g, a + .1, b - .1, y, z1, .5 if (a, y < 0) == (2.4, True) else .09)
    for y in (-MY - GAL, MY):                                          # plancher de galerie et plafonds
        monde(B, (-MX - .2, y, z1 - .14), (MX + .2, y + GAL, z1), PLANCHER)
        B.boite((-MX - .26, y - .02 if y < 0 else y + GAL - .2, z1 - .3), (MX + .26, y + .2 if y < 0 else y + GAL + .02, z1 - .02), BOISERIE)
        for x in np.arange(-MX, MX + .1, .9):
            B.boite((x - .05, y + .05, z1 - .24), (x + .05, y + GAL - .05, z1 - .14), GRIS_C)
    B.boite((-MX - .3, -MY - GAL, z2 - .2), (MX + .3, MY + GAL, z2 + .08), BOISERIE)
    # grand toit à croupes et lucarnes, tôles remplacées et un trou
    ex, ey, zt, hf = MX + .75, MY + GAL + .45, z2 + .05, 4.3
    rx = ex - ey * .78
    S0, S1 = np.array((-rx, 0, zt + hf)), np.array((rx, 0, zt + hf))
    def versant(p0, p1, q1, q0, trou=False):
        n, m = 14, 6
        for i in range(n):
            for j in range(m):
                u0, u1, v0, v1 = i / n, (i + 1) / n, j / m, (j + 1) / m
                P = lambda u, v: (p0 + (p1 - p0) * u) * (1 - v) + (q0 + (q1 - q0) * u) * v
                if trou and (i, j) in ((9, 2), (10, 2), (9, 3)):
                    for k in range(4):
                        B.poutre(P(u0, v0 + k * (v1 - v0) / 4), P(u1, v0 + k * (v1 - v0) / 4), .08, .06, GRIS)
                    continue
                r = random.Random(i * 31 + j * 7 + int(p0[0] * 3 + p0[1]))
                pan(B, [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)], TOLE if r.random() < .09 else BARDEAU)
    a, b, c, d = (np.array(p, float) for p in ((-ex, -ey, zt), (ex, -ey, zt), (ex, ey, zt), (-ex, ey, zt)))
    versant(a, b, S1, S0, True), versant(c, d, S0, S1), versant(b, c, S1, S1), versant(d, a, S0, S0)
    B.tube([S0, S1], .09, TOLE_G, 8)
    for p, q in ((a, S0), (d, S0), (b, S1), (c, S1)):
        B.tube([p, q], .07, TOLE_G, 6)
    for x, s in ((-4.6, -1), (0, -1), (4.6, -1), (-2.6, 1), (2.6, 1)):
        y = s * ey * .62
        z = zt + hf * .38 - .1
        B.boite((x - .6, y - .2 if s < 0 else y - 1.4, z), (x + .6, y + 1.4 if s < 0 else y + .2, z + 1.35), CLINS)
        yf = y + s * .21
        V.faces([(x - .36, yf, z + .25), (x + .36, yf, z + .25), (x + .36, yf, z + 1.15), (x - .36, yf, z + 1.15)][::1 if s < 0 else -1], [(0, 1, 2, 3)], [((0, 0), (1, 0), (1, 1), (0, 1))], VITRE)
        B.poutre((x, yf + s * .02, z + .25), (x, yf + s * .02, z + 1.15), .04, .03, BOISERIE), B.poutre((x - .36, yf + s * .02, z + .7), (x + .36, yf + s * .02, z + .7), .03, .04, BOISERIE)
        y_ar, y_av = y - s * 1.7, y + s * .45
        for sx in (-1, 1):
            pan(B, [(x + sx * .78, y_av, z + 1.28), (x + sx * .78, y_ar, z + 1.28), (x, y_ar, z + 1.95), (x, y_av, z + 1.95)], BARDEAU, True)
        pan(B, [(x - .6, yf, z + 1.35), (x + .6, yf, z + 1.35), (x, yf, z + 1.85)], CLINS, True)
    for x in (-6.4, 6.4):                                             # souches de cheminée
        monde(B, (x - .45, 1.6, zt), (x + .45, 2.3, zt + hf + .9), BRIQUE_V)
        monde(B, (x - .55, 1.5, zt + hf + .9), (x + .55, 2.4, zt + hf + 1.1), BRIQUE_V)
    lierre_mur(B, g, 0, -MY - .01, -1, -MX, -MX + 2.4, ZP, 5.5, 2600, [(-8.05, -6.75, ZP - .1, ZP + 3.1), (-8.05, -6.75, z1, z1 + 2.95)])
    lierre_mur(B, g, 1, -MX - .01, -1, -MY, -1.5, ZP, 6.5, 3200, [(y - .7, y + .7, zb - .1, zt + .1) for y, w, zb, zt in cote])
    lierre_mur(B, g, 1, MX + .01, 1, 2.0, MY, ZP, 3.5, 1200, [(y - .7, y + .7, zb - .1, zt + .1) for y, w, zb, zt in cote])
    for y in (-MY - GAL + .3,):                                        # lierre enroulé sur une colonne
        for k in range(500):
            t = k / 500
            a_ = t * 26
            feuillage(B, g, (-9.2 + .27 * math.cos(a_), y + .27 * math.sin(a_), ZP + t * 3.0), (.04, .04, .06), 2, [LIERRE], (.06, .11))
    debris(B, g, -MX, MX, -MY - GAL - .8, -MY - GAL + .2, .02, 70, [BRIQUE_V, BARDEAU, GRIS], (.06, .3))
    for k in range(3):                                                 # une colonnette et des lames tombées
        B.tube([(3.5 + k, -MY - GAL - 1.3 - k * .4, .1), (5.9 + k * .5, -MY - GAL - 1.8 - k * .3, .12)], .08, BOISERIE, 8)
    ecrit("fv_maison", B)
    ecrit("fv_maison_vitres__verre", V)

    # ---- le rez-de-chaussée
    B = I
    xi, yi = MX - .25, MY - .25
    zs = ZP + H1 - .2
    monde(B, (-xi, -yi, ZP - .08), (xi, yi, ZP), PARQUET)
    for y in (-MY, MY - .25):                                          # seuils
        monde(B, (-.95, y, ZP - .06), (.95, y + .25, ZP - .005), PLANCHER)
    for y in (-MY - 0, MY - .25):
        pass
    monde(B, (-xi, -yi, zs), (xi, yi, zs + .08), PLATRE)
    def habille(axe, fixe, sens, a0, a1, mat, trous):
        mur(B, axe, fixe if sens > 0 else fixe - .02, .02, a0, a1, ZP, zs, mat, trous)
        f = fixe + sens * .02
        for zz, ep, h in ((ZP, .045, .22), (ZP + 1.02, .035, .07), (zs - .2, .07, .2)):
            for u, v, zb, zt in troue(a0, a1, zz, zz + h, trous):
                a, b = ((u, min(f, f + sens * ep), zb), (v, max(f, f + sens * ep), zt)) if axe == 0 else ((min(f, f + sens * ep), u, zb), (max(f, f + sens * ep), v, zt))
                monde(B, a, b, MOULURE)
    baies_av = [(x, 1.2, ZP, ZP + 3.05) for x in X if x] + [(0.0, 1.9, ZP - .1, ZP + 3.15)]
    cote_bas = cote[:2]
    for y, sens in ((-yi, 1), (yi, -1)):
        habille(0, y, sens, -xi, -2.6, M_SALON if True else None, baies_av)
        habille(0, y, sens, -2.6, 2.6, M_HALL, baies_av)
        habille(0, y, sens, 2.6, xi, M_MANGER, baies_av)
    habille(1, -xi, 1, -yi, yi, M_SALON, cote_bas)
    habille(1, xi, -1, -yi, yi, M_MANGER, cote_bas)
    portes = [(-2.6, 2.2, ZP - .1, ZP + 3.0), (2.8, 1.3, ZP - .1, ZP + 2.7)]
    for x, m_ext, m_hall, se in ((-2.6, M_SALON, M_HALL, 1), (2.6, M_MANGER, M_HALL, -1)):
        mur(B, 1, x - .09, .18, -yi, yi, ZP, zs, PLATRE, portes)
        habille(1, x - .09 * se, -se, -yi, yi, m_ext, portes)
        habille(1, x + .09 * se, se, -yi, yi, m_hall, portes)
        for c, w, zb, zt in portes:
            for t in (-1, 1):
                B.boite((x - .13, c + t * (w / 2 + .06) - .06, ZP), (x + .13, c + t * (w / 2 + .06) + .06, zt), MOULURE)
            B.boite((x - .15, c - w / 2 - .18, zt), (x + .15, c + w / 2 + .18, zt + .16), MOULURE)
    # cheminées de marbre
    import fleuve_salon as FS
    T = Bois()                                                        # ce qui est lissé : tissus, bois tournés, moulures rondes
    m_noir = FS.marbre("fv_marbre_veine_noir", (.085, .085, .10), (.72, .72, .70), 11)
    m_blanc = FS.marbre("fv_marbre_veine_blanc", (.80, .78, .72), (.42, .41, .43), 12, .85)
    for x, sens, m, clair in ((-xi, 1, m_noir, m_blanc), (xi, -1, m_blanc, m_noir)):
        fx = x + sens * .02
        FS.cheminee(B, T, fx, sens, m, clair, g)
        monde(B, (min(fx, fx + sens * .3), -.85, ZP + 1.33), (max(fx, fx + sens * .3), .85, zs), ENDUIT)
    # escalier du fond du hall : effondré à mi-hauteur, barré par les gravats
    n = 20
    for k in range(n):
        za = ZP + k * (H1 - .2) / n
        y = -.2 + k * .26
        if k in (7, 8, 9, 10):
            continue
        t = g.uniform(-.05, .05) if k > 10 else 0
        B.boite((.9, y, za + .16 + t), (2.4, y + .30, za + .2 + t), SOMBRE)
        B.boite((.9, y + .26, za), (2.4, y + .29, za + .17), MOULURE)
        if k % 2 == 0:
            B.tube([(.94, y + .1, za + .2), (.94, y + .1, za + 1.05)], .022, MOULURE, 6)
    B.poutre((.94, -.1, ZP + 1.0), (.94, 1.7, ZP + 2.35), .07, .06, SOMBRE)
    B.tourne(.94, -.22, [(ZP, .09), (ZP + .2, .06), (ZP + 1.02, .055), (ZP + 1.12, .085), (ZP + 1.2, .03)], SOMBRE, 10)
    B.poutre((.95, 1.5, ZP + .02), (2.35, 3.6, ZP + .9), .3, .06, SOMBRE, roulis=.4)
    debris(B, g, 1.0, 2.4, 1.4, 3.2, ZP, 90, [SOMBRE, PLATRE, GRIS], (.1, .6))
    # plâtras, lattes à nu, papiers, meubles sous des draps
    debris(B, g, -xi + .3, -xi + 2.0, 2.8, yi - .2, ZP, 90, [PLATRE, PLATRE, GRIS], (.05, .28))
    debris(B, g, -2.3, 2.3, -yi + .3, yi - .3, ZP, 45, [PLATRE, GRIS], (.02, .08))
    for k in range(12):
        B.boite((-8.9 + k * .0, 3.0 + k * .16, zs - .012), (-6.4, 3.08 + k * .16, zs - .004), GRIS)
    for x, y in ((-8.75, 4.75), (8.7, -4.85), (8.7, 4.8)):              # sellettes des bustes
        B.tourne(x, y, [(ZP, .2), (ZP + .06, .2), (ZP + .1, .11), (ZP + .9, .09), (ZP + .98, .17), (ZP + 1.04, .18)], MARBRE, 16)
    amenagement(B, T, random.Random(47), FS)
    for x, y, z, n, l, h_, papier in ((-8.65, yi, 2.55, (0, -1), .85, 1.25, M_SALON), (-3.25, -yi, 3.05, (0, 1), .7, .9, M_SALON), (-xi, 4.85, 2.2, (1, 0), .9, 1.4, M_SALON),
                                      (8.6, yi, 2.7, (0, -1), .8, 1.1, M_MANGER), (3.3, yi, 1.9, (0, -1), .65, .9, M_MANGER), (xi, 4.8, 2.6, (-1, 0), .9, 1.0, M_MANGER),
                                      (-2.49, -.8, 2.75, (1, 0), .7, 1.1, M_HALL), (2.49, -2.3, 1.7, (-1, 0), .6, .8, M_HALL),
                                      (-xi, 1.75, 3.42, (1, 0), .75, .55, M_SALON), (xi, -1.75, 3.4, (-1, 0), .7, .6, M_MANGER)):
        lambeau(B, g, x, y, ZP + z, n, l, h_, papier)
    h = random.Random(53)
    FS.lustre(B, T, h, -6.4, .9, zs, .92, 10, .52)                      # salon
    FS.lustre(B, T, h, 6.2, .6, zs, 1.0, 8, .46, .05)                   # salle à manger : un peu de travers
    FS.lustre(B, T, h, 0.0, .4, zs, .72, 6, .34)                        # hall
    for x, y, z0, l, ht, n in ((-6.0, yi - .02, ZP + 1.05, 1.0, 2.0, (0, -1)), (6.0, yi - .02, ZP + 1.25, 1.0, 1.75, (0, -1)), (6.0, -yi + .02, ZP + 1.45, .95, 1.5, (0, 1))):   # la cheminée de la salle à manger porte un paysage, pas de glace
        glace(B, x, y, z0, l, ht, n)
    for x, s in ((-xi, 1), (xi, -1)):
        cheminee_garnie(B, h, x + s * .02, s, ZP + 1.33)
    FS.table_longue(B, T, 6.2, .6, 1.3, 3.5, .79)
    table_mise(B, h, 6.2, .6, ZP + .795)
    for k, t in enumerate((-1.2, -.4, .4, 1.2)):                        # huit chaises et les deux bouts ; l'une reculée, l'une renversée
        for c in (-1, 1):
            if (k, c) == (3, -1):
                FS.chaise(B, T, 4.55, 2.55, (6.2, 2.0), FS.VELOURS_R, z=ZP + .25, gite=1.5, cap=.5)
                continue
            d = .98 if (k, c) != (0, -1) else 1.45
            FS.chaise(B, T, 6.2 + c * d + g.uniform(-.05, .05), .6 + t + g.uniform(-.06, .06), (6.2, .6 + t + g.uniform(-.2, .2)), FS.VELOURS_R)
    FS.chaise(B, T, 6.2, .6 - 2.15, (6.2, .6), FS.VELOURS_R, fauteuil=True)
    FS.chaise(B, T, 6.25, .6 + 2.15, (6.2, .6), FS.VELOURS_R, fauteuil=True)
    # salon : guéridon de marbre, fauteuils bleus, tabouret, commode, miroir bombé
    FS.gueridon(B, T, -6.4, .9, m_noir, .58, .76)
    for x, y, fauteuil, vers in ((-7.65, .75, True, (-6.4, .9)), (-5.15, 1.05, True, (-6.4, .9)), (-6.55, 2.0, False, (-6.4, .9)), (-5.0, -1.75, True, (-6.2, .9))):
        FS.chaise(B, T, x, y, vers, FS.VELOURS_B, fauteuil)
    FS.chaise(B, T, -7.9, -1.6, (-7, 0), FS.VELOURS_B, z=ZP + .25, gite=1.52, cap=2.3)
    FS.tabouret(B, T, -6.35, -1.3, FS.VELOURS_B, .5)
    FS.commode(B, T, -6.0, yi - .32, (0, -1), m_blanc)
    pendule(B, -6.0, yi - .34, ZP + .98, (0, -1))
    for t in (-.42, .42):
        candelabre(B, h, -6.0 + t, yi - .33, ZP + .98, (1, 0), .36)
    FS.miroir_rond(B, T, -6.0, -yi + .02, ZP + 2.42, (0, 1), .30)
    FS.corniche(B, -xi, -2.71, -yi, yi, zs)
    FS.corniche(B, 2.71, xi, -yi, yi, zs)
    FS.corniche(B, -2.49, 2.49, -yi, yi, zs)
    # buffet de la salle à manger, contre la façade : portes, argenterie, carafes
    bx, by = 6.0, -yi + .33
    monde(B, (bx - .9, by - .28, ZP + .08), (bx + .9, by + .26, ZP + .95), SOMBRE)
    monde(B, (bx - .96, by - .31, ZP + .95), (bx + .96, by + .30, ZP + 1.0), SOMBRE)
    for k in (-1, 0, 1):
        monde(B, (bx + k * .58 - .24, by + .26, ZP + .18), (bx + k * .58 + .24, by + .28, ZP + .82), PARQUET)
        B.tourne(bx + k * .58 + .17, by + .30, [(ZP + .5, .008), (ZP + .52, .018), (ZP + .54, .008)], LAITON, 8)
    for s in (-1, 1):
        for t in (-1, 1):
            B.tourne(bx + s * .82, by + t * .2, [(ZP, .03), (ZP + .09, .045)], SOMBRE, 8)
        candelabre(B, h, bx + s * .68, by, ZP + 1.0, (1, 0), .4)
    vase(B, bx - .32, by, ZP + 1.0, .3, PORCELAINE_B, 1)
    B.tourne(bx + .18, by, [(ZP + 1.0, .06), (ZP + 1.02, .02), (ZP + 1.06, .02), (ZP + 1.1, .11), (ZP + 1.2, .12), (ZP + 1.24, .07), (ZP + 1.27, .015)], ARGENT, 18)
    for k in range(3):
        verre(B, bx + .42 + k * .09, by + .05, ZP + 1.0)
    for k in range(4):
        x = bx - .75 + k * .5
        B.tube([(x, by - .26, ZP + 1.02), (x, by - .22, ZP + 1.22)], [.10, .10], PORCELAINE, 3)
    # table basse et console : livres, porcelaine
    livres(B, h, -6.65, .8, ZP + .76, 4)
    vase(B, -6.2, 1.15, ZP + .76, .34, PORCELAINE, 0)
    bouquet_sec(B, h, -6.2, 1.15, ZP + 1.06, 24, .45)
    assiette(B, -6.3, .62, ZP + .76, .11)
    verre(B, -6.55, 1.12, ZP + .76), verre(B, -6.08, .8, ZP + .76, 2.1)
    livres(B, h, -1.78, 1.15, ZP + .95, 3, 1.57)
    vase(B, -1.75, 2.1, ZP + .95, .42, PORCELAINE_B, 0)
    bouquet_sec(B, h, -1.75, 2.1, ZP + 1.33, 26, .55)
    # piano : partitions, photographie, candélabre
    candelabre(B, h, -6.55, -yi + .3, ZP + 1.30, (1, 0), .34)
    tableau(B, h, -5.6, -yi + .2, ZP + 1.45, .2, .26, (0, 1), -.03)
    livres(B, h, -5.95, -yi + .34, ZP + 1.30, 2)
    # un cadre décroché, posé contre le mur
    tableau(B, h, 2.72, 4.4, ZP + .36, .62, .82, (1, 0), .06)
    for k in range(60):                                                               # feuillets sur le parquet
        x, y, a_ = g.uniform(-8.8, 8.8), g.uniform(-5.6, 5.6), g.uniform(0, 3.1)
        if abs(abs(x) - 2.6) > .5:
            dx, dy = .075 * math.cos(a_), .075 * math.sin(a_)
            pan(B, [(x - dx, y - dy, ZP + .004 + k * 1e-5), (x + dy * .7, y - dx * .7, ZP + .005), (x + dx, y + dy, ZP + .006), (x - dy * .7, y + dx * .7, ZP + .005)], NAPPE)
    for k in range(700):                                              # feuilles mortes et poussière entrées par les portes
        cx, cy = g.choice(((0, -5.4), (0, 5.4), (-7.4, -5.4), (4.6, 5.4), (-4.6, 5.4), (7.4, -5.4)))
        x, y, a_ = cx + g.gauss(0, .55), max(-5.85, min(5.85, cy - math.copysign(abs(g.gauss(0, .9)), cy) + .2)), g.uniform(0, 6.3)
        dx, dy = .045 * math.cos(a_), .045 * math.sin(a_)
        z = ZP + .006 + (k % 9) * .0007
        pan(B, [(x - dx, y - dy, z), (x + dy * .6, y - dx * .6, z), (x + dx, y + dy, z + .006), (x - dy * .6, y + dx * .6, z)], FEUILLE_MORTE)
    # vantaux de l'entrée, entrouverts
    for s in (-1, 1):
        B.poutre((s * .95, -MY + .25, ZP + 1.52), (s * .72, -MY + 1.15, ZP + 1.52), .06, 3.0, SOMBRE)
        B.poutre((s * .95, MY - .25, ZP + 1.52), (s * .9, MY - 1.2, ZP + 1.52), .06, 3.0, SOMBRE)
    ecrit("fv_maison_interieur", B)
    ecrit("fv_maison_tissus", T, True)
    draps_maison()

    # ---- dépendances
    g, B = random.Random(43), Bois()                                  # garçonnière : petit pavillon à étage, clos
    monde(B, (-3.4, -3.0, -.1), (3.4, 3.0, .25), BRIQUE_V)
    facade = [(0, 1.2, .25, 2.75), (-2.1, .9, 1.0, 2.5), (2.1, .9, 1.0, 2.5), (-1.6, .9, 3.7, 5.0), (1.6, .9, 3.7, 5.0)]
    mur(B, 0, -2.8, .2, -3.2, 3.2, .25, 5.4, ENDUIT, facade)
    mur(B, 0, 2.6, .2, -3.2, 3.2, .25, 5.4, ENDUIT)
    for x in (-3.2, 3.0):
        mur(B, 1, x, .2, -2.6, 2.6, .25, 5.4, ENDUIT)
    for cx, w, zb, zt in facade:
        B.boite((cx - w / 2, -2.68, zb), (cx + w / 2, -2.62, zt), NOIR)
        for s in (-1, 1):
            if g.random() < .7:
                volet(B, cx + s * w / 2 - (w / 2 if s < 0 else 0) if g.random() < .5 else cx - (w / 2 if s < 0 else 0), -2.84, zb, w / 2, zt - zb, VOLET, penche=g.uniform(-.05, .05) if g.random() < .8 else -.2)
        B.boite((cx - w / 2 - .08, -2.86, zt), (cx + w / 2 + .08, -2.76, zt + .14), BOISERIE)
    S = (0, 0, 7.9)
    C = [(-3.7, -3.3, 5.35), (3.7, -3.3, 5.35), (3.7, 3.3, 5.35), (-3.7, 3.3, 5.35)]
    for a, b in zip(C, C[1:] + C[:1]):
        pan(B, [a, b, S], BARDEAU, True)
        B.tube([a, S], .06, TOLE_G, 6)
    B.boite((-3.45, -3.05, 5.22), (3.45, 3.05, 5.4), BOISERIE)
    lierre_mur(B, g, 0, -2.81, -1, -3.2, -1.0, .25, 4.0, 1200)
    lierre_mur(B, g, 1, 3.21, 1, -2.6, 2.6, .25, 4.5, 1800)
    ecrit("fv_garconniere", B)
    g, B = random.Random(44), Bois()                                  # pigeonnier octogonal
    A = [(2.0 * math.cos(a), 2.0 * math.sin(a)) for a in np.linspace(math.pi / 8, 2 * math.pi + math.pi / 8, 9)]
    for p, q in zip(A[:-1], A[1:]):
        pan(B, [(*p, 0), (*q, 0), (*q, 5.2), (*p, 5.2)], CHAUX)
        pan(B, [(p[0] * 1.25, p[1] * 1.25, 5.15), (q[0] * 1.25, q[1] * 1.25, 5.15), (0, 0, 7.6)], BARDEAU, True)
        B.tube([(*p, 3.0), (*q, 3.0)], .06, BOISERIE, 5)
        m = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        for k in (-1, 0, 1):
            for z in (4.0, 4.5):
                d = np.array((q[0] - p[0], q[1] - p[1], 0.))
                d /= np.linalg.norm(d)
                c = np.array((m[0] * 1.004, m[1] * 1.004, z)) + d * k * .3
                pan(B, [c - d * .09, c + d * .09, c + d * .09 + (0, 0, .22), c - d * .09 + (0, 0, .22)], NOIR)
        B.tube([(*p, 0), (*p, 5.2)], .035, BOISERIE, 5)
    B.tube([(0, 0, 7.5), (0, 0, 8.3)], .03, FER, 5)
    B.boite((-.45, -2.0, .0), (.45, -1.86, 1.9), SOMBRE)
    ecrit("fv_pigeonnier", B)
    g, B = random.Random(45), Bois()                                  # citerne de cyprès sur ses piles
    for x in (-1.1, 1.1):
        for y in (-1.1, 1.1):
            monde(B, (x - .22, y - .22, -.1), (x + .22, y + .22, 1.5), BRIQUE_V)
    monde(B, (-1.5, -1.5, 1.5), (1.5, 1.5, 1.65), SOMBRE)
    for k in range(40):
        a, b = 2 * math.pi * k / 40, 2 * math.pi * (k + 1) / 40
        r0, r1 = 1.45, 1.22
        pan(B, [(r0 * math.cos(a), r0 * math.sin(a), 1.65), (r0 * math.cos(b), r0 * math.sin(b), 1.65), (r1 * math.cos(b), r1 * math.sin(b), 4.9 + g.uniform(-.03, .03)), (r1 * math.cos(a), r1 * math.sin(a), 4.9)], GRIS)
    for z, r in ((1.9, 1.445), (3.0, 1.36), (4.1, 1.285), (4.75, 1.245)):
        B.tube([(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, 2 * math.pi, 49)], .025, ROUILLE, 4, False)
    B.tourne(0, 0, [(4.85, 1.3), (5.5, .5), (5.75, .04)], TOLE, 24)
    ecrit("fv_citerne", B)


# ------------------------------------------------------------------ la sucrerie
def arche(B, axe, fixe, ep, c, w, zn, mat):
    """Remplit les écoinçons d'une baie cintrée (naissance zn) et pose le rouleau de briques."""
    r = w / 2
    n = 10
    for i in range(n):
        a0, a1 = -r + w * i / n, -r + w * (i + 1) / n
        z = lambda a: zn + math.sqrt(max(0, r * r - a * a)) * .6
        for f in (fixe, fixe + ep):
            P = [(c + a0, f, z(a0)), (c + a1, f, z(a1)), (c + a1, f, zn + r * .6 + .02), (c + a0, f, zn + r * .6 + .02)]
            if axe:
                P = [(p[1], p[0], p[2]) for p in P]
            pan(B, P, mat, True)
    for t in np.linspace(0, math.pi, 17):
        a, z = r * math.cos(t), zn + r * math.sin(t) * .6
        p, q = (c + a, fixe - .04, z), (c + a, fixe + ep + .04, z)
        if axe:
            p, q = (p[1], p[0], p[2]), (q[1], q[0], q[2])
        B.poutre(p, q, .24, .13, BRIQUE_V, haut=(math.cos(t) if not axe else 0, math.cos(t) if axe else 0, math.sin(t)))


def lot_sucrerie():
    g, B = random.Random(51), Bois()
    LX, LY, H = 16.0, 7.5, 6.2
    monde(B, (-LX, -LY, -.12), (LX, LY, .02), BRIQUE_SOL)
    portes = [(-9.0, 3.0), (0.0, 3.6), (9.0, 3.0)]
    fen = [(-13.4, 1.4), (-4.6, 1.4), (4.6, 1.4), (13.4, 1.4)]
    # murs nord et sud : baies cintrées, couronnement ruiné vers l'est
    def ruine(x):
        return H - max(0, x - 6) * .24 * (1 + .5 * math.sin(x * 2.1)) - (.35 if math.sin(x * 3.7) > .8 else 0)
    for y, nord in ((LY - .5, True), (-LY, False)):
        trous = [(c, w, -.2, 3.0 + w * .3) for c, w in portes] if nord else [(c, 1.4, 1.2, 3.8) for c, w in fen + portes[::2]]
        if nord:
            trous += [(c, w, 1.3, 3.9) for c, w in fen]
        x = -LX
        while x < LX - .01:
            xb = min(x + .5, LX)
            coupes = sorted({x, xb, *[v for c, w, _, _ in trous for v in (c - w / 2, c + w / 2) if x < v < xb]})
            for u, v in zip(coupes[:-1], coupes[1:]):
                for ua, va, zb, zt in troue(u, v, -.1, max(.6, ruine((u + v) / 2)), [(c, w, a, b + w * .3 if a > 0 else b) for c, w, a, b in trous]):
                    monde(B, (ua, y, zb), (va, y + .5, zt), BRIQUE)
            x = xb
        for c, w, zb, zt in trous:
            if ruine(c) > zt + w * .3 + .3:
                arche(B, 0, y, .5, c, w, zt, BRIQUE)
                if zb > 0:
                    B.boite((c - w / 2 - .12, y - .08, zb - .12), (c + w / 2 + .12, y + .58, zb), PIERRE)
    # pignons
    for s, x in ((-1, -LX), (1, LX - .5)):
        n = 30
        for i in range(n):
            a, b = -LY + .5 + i * (2 * LY - 1) / n, -LY + .5 + (i + 1) * (2 * LY - 1) / n
            m = (a + b) / 2
            zt = H + (1 - abs(m) / LY) * 3.4
            if s > 0:
                zt = min(zt, ruine(LX) + 1.2 * math.sin(m * 1.3) + .8)
            trous = [(0.0, 3.4, -.2, 4.1), (-4.8, 1.3, 1.4, 3.8), (4.8, 1.3, 1.4, 3.8), (0, 1.2, 6.6, 7.8)]
            for ua, va, zb, z1 in troue(a, b, -.1, max(.5, zt), trous):
                monde(B, (x, ua, zb), (x + .5, va, z1), BRIQUE)
        arche(B, 1, x, .5, 0.0, 3.4, 3.1, BRIQUE)
    # contreforts
    for x in (-15.6, -6.6, 6.6, 15.6):
        for y, s in ((LY, 1), (-LY, -1)):
            for k, (z, d) in enumerate(((0, .55), (1.6, .42), (3.2, .28))):
                monde(B, (x - .35, min(y, y + s * d), z - (.1 if not k else 0)), (x + .35, max(y, y + s * d), z + 1.6 + (.0 if k < 2 else .5)), BRIQUE_V)
    # fermes de charpente et couverture de tôle : entière à l'ouest, tombée à l'est
    for k, x in enumerate(np.arange(-12, 13, 4.0)):
        if x > 7:
            continue
        casse = x > 3
        z0, zf = H - .1, H + 3.3
        B.poutre((x, -LY + .3, z0), (x, LY - .3, z0 - (1.6 if casse else 0)), .2, .26, SOMBRE)
        B.poutre((x, -LY + .3, z0), (x, 0, zf), .16, .2, SOMBRE)
        if not casse:
            B.poutre((x, 0, zf), (x, LY - .3, z0), .16, .2, SOMBRE)
            B.poutre((x, 0, z0), (x, 0, zf), .14, .14, SOMBRE, haut=(0, 1, 0))
            for s in (-1, 1):
                B.poutre((x, 0, z0 + .2), (x, s * LY * .45, z0 + 1.75), .12, .12, SOMBRE)
    for y, z in ((-LY + .6, H + .25), (-LY * .5, H + 1.85), (0, H + 3.4), (LY * .5, H + 1.85), (LY - .6, H + .25)):
        B.poutre((-LX + .4, y, z), (3.0 if y > -1 else 7.0, y, z), .12, .16, SOMBRE)
    for s in (-1, 1):
        x = -LX + .2
        while x < 8:
            for j in range(3):
                y0_, y1_ = s * LY * (1 - j / 3), s * LY * (1 - (j + 1) / 3)
                z0_, z1_ = H + .15 + 3.4 * j / 3, H + .15 + 3.4 * (j + 1) / 3
                p = .93 if x < -4 else .55 if x < 2 else .18
                if s > 0:
                    p *= .85 if x < -4 else .5
                if g.random() < p:
                    pan(B, [(x, y0_ * 1.06, z0_ - .1 + g.uniform(-.04, .04)), (x + 1.1, y0_ * 1.06, z0_ - .1), (x + 1.1, y1_, z1_ + .06), (x, y1_, z1_ + .06)], TOLE if g.random() < .65 else TOLE_G, True)
                    for u in (.25, .55, .85):
                        B.tube([(x + u * 1.1, y0_ * 1.06, z0_ - .08), (x + u * 1.1, y1_, z1_ + .08)], .022, TOLE, 4, False)
            x += 1.06
    # poutres et tôles tombées, gravats
    for i in range(7):
        x, y = g.uniform(7, 14), g.uniform(-5.5, 4.5)
        B.poutre((x, y, .1), (x + g.uniform(-3, 3), y + g.uniform(-2, 2), g.uniform(.2, 2.6)), .18, .22, SOMBRE, roulis=g.uniform(-1, 1))
    for i in range(9):
        x, y, a = g.uniform(6, 14.5), g.uniform(-6, 6), g.uniform(0, 3.1)
        u, v = np.array((math.cos(a), math.sin(a), g.uniform(-.1, .35))), np.array((-math.sin(a), math.cos(a), g.uniform(-.05, .1)))
        p = np.array((x, y, .12))
        pan(B, [p, p + u * 1.8, p + u * 1.8 + v * .9, p + v * .9], TOLE, True)
    debris(B, g, 8, LX - .7, -LY + .7, LY - .7, .02, 260, [BRIQUE, BRIQUE_V, BRIQUE_V, GRIS], (.08, .4))
    debris(B, g, -LX + .7, 8, -LY + .7, -LY + 2.0, .02, 90, [BRIQUE_V, GRIS], (.05, .25))
    debris(B, g, -LX, LX, LY, LY + 1.4, .02, 70, [BRIQUE, BRIQUE_V], (.08, .3))
    texte(B, "BELLEROSE  1854", (0, LY + .04, 5.55), (0, 1, 0), .5, PIERRE)
    lierre_mur(B, g, 0, LY + .0, 1, -LX, -11.0, 0, 6.0, 2600)
    lierre_mur(B, g, 0, -LY - .0, -1, -3, 10, 0, 4.2, 3200)
    lierre_mur(B, g, 1, LX + .0, 1, -LY, LY, 0, 5.5, 3600)
    lierre_mur(B, g, 1, LX - .5, -1, -LY, -1.5, 0, 3.5, 1400)
    lierre_mur(B, g, 0, LY - .5, -1, 10, LX, 0, 3.0, 900)
    ecrit("fv_sucrerie", B)
    g, B = random.Random(52), Bois()                                  # la cheminée
    monde(B, (-1.6, -1.6, -.2), (1.6, 1.6, 3.4), BRIQUE_V)
    monde(B, (-1.75, -1.75, 3.4), (1.75, 1.75, 3.7), BRIQUE)
    n = 8
    prof = [(3.7, 1.35), (8, 1.2), (13, 1.04), (18, .9), (22.6, .78), (23.0, .98), (23.35, .98), (23.5, .84), (24.3, .84), (24.45, .96), (24.7, .72)]
    for (za, ra), (zb, rb) in zip(prof[:-1], prof[1:]):
        for i in range(n):
            a, b = 2 * math.pi * (i + .5) / n, 2 * math.pi * (i + 1.5) / n
            P = [(ra * math.cos(a), ra * math.sin(a), za), (ra * math.cos(b), ra * math.sin(b), za), (rb * math.cos(b), rb * math.sin(b), zb + (g.uniform(-.25, .15) if zb > 24.5 else 0)),
                 (rb * math.cos(a), rb * math.sin(a), zb + (g.uniform(-.25, .15) if zb > 24.5 else 0))]
            pan(B, P, BRIQUE if za < 22.6 else BRIQUE_V, True)
    for z in (8, 14, 19.5):
        r = 1.36 - (z - 3.7) * .030
        B.tube([(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(math.pi / 8, 2 * math.pi + math.pi / 8, 9)], .04, ROUILLE, 5, False)
    B.boite((-.6, 1.55, -.05), (.6, 1.66, 1.5), NOIR)
    arche(B, 0, 1.5, .2, 0, 1.2, 1.5, BRIQUE)
    for i in range(3000):
        a, z = g.gauss(-2.0, .7), g.random() ** 1.7 * 11.0
        r = (1.66 if z < 3.6 else 1.36 - (z - 3.7) * .030) + .04
        p = (r * math.cos(a), r * math.sin(a), z) if z >= 3.6 else (max(-1.65, min(1.65, 2.3 * math.cos(a))), max(-1.65, min(1.65, 2.3 * math.sin(a))), z)
        feuillage(B, g, p, (.05, .05, .08), 1, [LIERRE], (.08, .15))
    ecrit("fv_cheminee", B)
    g, B = random.Random(53), Bois()                                  # le moulin à trois rouleaux et sa grande roue dentée
    monde(B, (-2.0, -1.5, -.05), (2.0, 1.5, .55), BRIQUE_V)
    for x in (-1.25, 1.25):
        monde(B, (x - .12, -1.0, .55), (x + .12, -.55, 2.35), FONTE), monde(B, (x - .12, .55, .55), (x + .12, 1.0, 2.35), FONTE)
        monde(B, (x - .16, -1.05, 2.25), (x + .16, 1.05, 2.45), FONTE)
    for y, z in ((-.46, 1.15), (.46, 1.15), (0.0, 1.86)):
        B.tube([(-1.1, y, z), (1.1, y, z)], .42, ROUILLE, 24)
        for x in np.linspace(-1.0, 1.0, 9):
            B.tube([(x, y + .43 * math.cos(a), z + .43 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 25)], .012, FONTE, 4, False)
        B.tube([(-1.55, y, z), (1.9, y, z)], .09, FONTE, 10)
    def engrenage(c, R, dents, ep, mat):
        roue(B, c, R * .9, mat, 8, ep, "x", .09)
        for k in range(dents):
            a = 2 * math.pi * k / dents
            p = np.array(c, float) + (0, math.cos(a) * R * .93, math.sin(a) * R * .93)
            q = np.array(c, float) + (0, math.cos(a) * R * 1.07, math.sin(a) * R * 1.07)
            B.poutre(p, q, ep * 1.6, .09, mat, haut=(1, 0, 0))
    engrenage((1.75, 0, 1.86), 1.35, 44, .08, ROUILLE)
    engrenage((1.75, -1.75, 1.0), .55, 18, .08, FONTE)
    B.tube([(1.75, -1.75, -.05), (1.75, -1.75, 1.0)], .12, FONTE, 8)
    pan(B, [(-1.1, .7, 1.45), (1.1, .7, 1.45), (1.1, 3.6, .75), (-1.1, 3.6, .75)], GRIS, True)      # tablier d'amenée des cannes
    for x in (-1.12, 1.12):
        B.poutre((x, .7, 1.5), (x, 3.6, .8), .08, .2, SOMBRE)
        B.poutre((x, 3.4, -.05), (x, 3.4, .8), .1, .1, SOMBRE, haut=(0, 1, 0))
    for i in range(50):
        p = np.array((g.uniform(-.9, .9), g.uniform(1.0, 3.3), 0.))
        p[2] = 1.50 - (p[1] - .7) * .24
        B.tube([p, p + (g.gauss(0, .08), g.uniform(.3, .8), -.1)], .018, CANNE_S, 4)
    ecrit("fv_moulin", B)
    g, B = random.Random(54), Bois()                                  # chaudière, volant et tuyaux
    for x in (-2.0, 0.0, 2.0):
        monde(B, (x - .3, -.85, -.05), (x + .3, .85, .75), BRIQUE_V)
    B.tube([(-2.9, 0, 1.55), (2.9, 0, 1.55)], .92, ROUILLE, 32)
    for x in (-2.9, -1.5, 0, 1.5, 2.9):
        B.tube([(x, .93 * math.cos(a), 1.55 + .93 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 41)], .03, FONTE, 5, False)
        for a in np.linspace(0, 2 * math.pi, 29):
            B.tube([(x + .08, .93 * math.cos(a), 1.55 + .93 * math.sin(a)), (x + .08, .97 * math.cos(a), 1.55 + .97 * math.sin(a))], .022, FONTE, 6)
    B.tube([(-1.0, 0, 2.4), (-1.0, 0, 3.0)], .32, ROUILLE, 16)
    B.tourne(-1.0, 0, [(3.0, .36), (3.15, .2), (3.2, .02)], FONTE, 16)
    B.tube([(1.2, 0, 2.4), (1.2, 0, 4.6), (3.6, .2, 4.6), (5.2, .4, 3.0)], .13, ROUILLE, 12)
    roue(B, (4.2, 1.6, 1.65), 1.75, FONTE, 6, .2, "y", .11)
    monde(B, (3.85, 1.2, -.05), (4.55, 2.0, .5), BRIQUE_V)
    B.tube([(4.2, 1.2, 1.65), (4.2, 2.1, 1.65)], .09, ROUILLE, 8)
    B.boite((4.05, 1.25, .5), (4.35, 1.45, 1.65), FONTE)
    ecrit("fv_chaudieres", B)
    g, B = random.Random(55), Bois()                                  # le « train » de chaudrons sur son fourneau de brique
    monde(B, (-5.2, -1.0, -.05), (5.2, 1.0, .9), BRIQUE_V)
    monde(B, (-5.3, -1.1, .9), (5.3, 1.1, .98), BRIQUE)
    x = -4.2
    for R in (1.0, .88, .74, .6, .52):
        prof = [(.99, R * 1.06), (1.08, R * 1.06), (1.1, R), (.92, R * .86), (.70, R * .55), (.56, R * .08)]
        for (za, ra), (zb, rb) in zip(prof[:-1], prof[1:]):
            for i in range(28):
                a, b = 2 * math.pi * i / 28, 2 * math.pi * (i + 1) / 28
                pan(B, [(x + ra * math.cos(a), ra * math.sin(a), za), (x + ra * math.cos(b), ra * math.sin(b), za), (x + rb * math.cos(b), rb * math.sin(b), zb), (x + rb * math.cos(a), rb * math.sin(a), zb)],
                    CUIVRE if R == .52 else ROUILLE, True)
        for y in (-1.12, 1.12):
            B.boite((x - .25, y - .03, .1), (x + .25, y + .03, .55), NOIR)
        x += R + .92 + .14
    B.tube([(-3.0, -.4, 1.15), (-.6, .9, 1.2)], .03, SOMBRE, 8)
    ecrit("fv_cuves", B)


# ------------------------------------------------------------------ les cases, la stèle, les caveaux
def bardage(B, g, axe, fixe, a0, a1, z0, z1, trous=(), pas=.24):
    """Paroi de planches verticales posées une à une (teintes, jeux et bouts inégaux), percée des baies `trous`."""
    u = a0
    while u < a1 - .02:
        v = min(a1, u + g.uniform(pas * .8, pas * 1.25))
        mat = g.choice((CYPRES, CYPRES, CYPRES, CYPRES_C, CYPRES_C))
        dec = g.uniform(-.014, .014)
        for p, q, zb, zt in troue(u + .004, v - .004, z0, z1, trous):
            zb2 = zb - (g.uniform(0, .07) if zb <= z0 + .01 else 0)
            a, b = ((p, fixe + dec, zb2), (q, fixe + dec + .06, zt)) if axe == 0 else ((fixe + dec, p, zb2), (fixe + dec + .06, q, zt))
            monde(B, a, b, mat)
        u = v


def lot_cases():
    for k in range(2):
        g, B = random.Random(61 + k), Bois()
        Z = .55
        for x in (-2.4, -.8, .8, 2.4):                                # piliers de brique, inégaux
            for y in (-1.8, 0, 1.8):
                monde(B, (x - .19, y - .19, -.1), (x + .19, y + .19, Z - .2 - g.uniform(0, .02)), BRIQUE_V)
        for y in (-1.95, 0, 1.95):                                    # lambourdes
            B.poutre((-2.65, y, Z - .14), (2.65, y, Z - .14), .14, .14, CREOSOTE)
        monde(B, (-2.6, -2.0, Z - .07), (2.6, 2.1, Z), PLANCHER)
        porte = -.85 if k else 0
        fen = (1.45 if k else -1.65, .8, Z + .85, Z + 1.8)
        facade = [(porte, 1.0, Z - .05, Z + 2.1), fen] + ([(1.55, .7, Z + .85, Z + 1.75)] if not k else [])
        bardage(B, g, 0, -2.02, -2.6, 2.6, Z, Z + 2.55, facade)
        bardage(B, g, 0, 2.02, -2.6, 2.6, Z, Z + 2.55)
        for x in (-2.62, 2.54):
            bardage(B, g, 1, x, -1.96, 2.02, Z, Z + 2.55, [(0, .8, Z + .9, Z + 1.8)])
        for x in (-2.6, 2.6):                                         # poteaux d'angle et sablières
            for y in (-2.0, 2.06):
                B.poutre((x, y, Z - .1), (x, y, Z + 2.6), .12, .12, CREOSOTE, haut=(0, 1, 0))
        for y in (-2.0, 2.06):
            B.poutre((-2.7, y, Z + 2.55), (2.7, y, Z + 2.55), .12, .1, CREOSOTE)
        for c, w, zb, zt in facade:                                   # chambranles
            for sx in (-1, 1):
                monde(B, (c + sx * (w / 2 + .03) - .04, -2.07, zb), (c + sx * (w / 2 + .03) + .04, -2.0, zt + .03), CYPRES_C)
            monde(B, (c - w / 2 - .1, -2.09, zt), (c + w / 2 + .1, -1.99, zt + .11), CREOSOTE)
        monde(B, (porte - .5, -1.9, Z), (porte + .5, -1.86, Z + 2.1), SOMBRE)          # porte à planches et ses traverses
        for q in np.arange(porte - .46, porte + .47, .185):
            monde(B, (q - .085, -1.945 - g.uniform(0, .008), Z + .02), (q + .085, -1.9, Z + 2.07), CYPRES)
        for zz in (Z + .28, Z + 1.75):
            monde(B, (porte - .46, -1.975, zz), (porte + .46, -1.945, zz + .12), CYPRES_C)
        B.poutre((porte - .44, -1.97, Z + .4), (porte + .44, -1.97, Z + 1.75), .025, .11, CYPRES_C, haut=(0, 0, 1))
        for c, w, zb, zt in facade[1:]:                               # fenêtres sans vitre : volets de planches ouverts
            monde(B, (c - w / 2, -1.86, zb), (c + w / 2, -1.83, zt), NOIR)
            monde(B, (c - w / 2 - .08, -2.11, zb - .07), (c + w / 2 + .08, -1.99, zb), CREOSOTE)
            for sx in (-1, 1):
                x0 = c + sx * (w / 2 + .09) - (w / 2 if sx < 0 else 0)
                penche = -.14 if (sx > 0 and k) else g.uniform(-.03, .03)
                volet(B, x0, -2.11 - (.03 if penche < -.1 else 0), zb, w / 2, zt - zb, CYPRES_C if g.random() < .4 else CYPRES, penche=penche)
        ym, zf = .05, Z + 4.05
        couv = (BARDEAU, BARDEAU) if not k else (TOLE, TOLE_G)
        for y0, sy in ((-2.35, -1), (2.45, 1)):                       # deux pans en bandes légèrement décalées, chevrons apparents
            xa = -2.9
            while xa < 2.85:
                lx = g.uniform(.34, .6) if not k else .66
                dz = g.uniform(-.02, .025)
                mat = couv[0] if g.random() < .75 else couv[1]
                P = [(xa, y0, Z + 2.47 + dz), (xa + lx + .02, y0, Z + 2.46 + dz), (xa + lx + .02, ym, zf + dz * .3), (xa, ym, zf + dz * .3)]
                pan(B, P if sy < 0 else [P[1], P[0], P[3], P[2]], mat, True)
                xa += lx
            for x in np.arange(-2.6, 2.7, .65):
                B.poutre((x, y0 + .05 * -sy, Z + 2.42), (x, ym, zf - .07), .07, .09, CREOSOTE)
            for x in (-2.93, 2.9):
                B.poutre((x, y0, Z + 2.46), (x, ym, zf + .01), .04, .14, CYPRES)
        B.poutre((-2.93, ym, zf + .03), (2.9, ym, zf + .03), .16, .05, CREOSOTE)
        for x in (-2.58, 2.58):                                       # pignons en planches
            u = -2.0
            while u < 2.05:
                v = min(2.1, u + g.uniform(.2, .3))
                m = (u + v) / 2
                zt = Z + 2.55 + (zf - Z - 2.62) * max(0.0, 1 - abs(m - ym) / 2.1)
                if zt > Z + 2.6:
                    monde(B, (x - .03, u + .004, Z + 2.55), (x + .03, v - .004, zt), g.choice((CYPRES, CYPRES, CYPRES_C, CREOSOTE)))
                u = v
        for x in (-2.45, -.82, .82, 2.45):                            # galerie : poteaux, sablière, chevrons, couverture, plancher
            B.poutre((x, -3.32, -.1), (x + g.uniform(-.04, .04), -3.32, Z + 1.98), .1, .1, CREOSOTE, haut=(0, 1, 0))
        B.poutre((-2.65, -3.32, Z + 1.98), (2.65, -3.32, Z + 1.98), .11, .11, CREOSOTE)
        for x in np.arange(-2.5, 2.6, .62):
            B.poutre((x, -3.55, Z + 1.99), (x, -2.02, Z + 2.44), .06, .08, CREOSOTE)
        xa = -2.75
        while xa < 2.65:
            lx = g.uniform(.3, .55)
            dz = g.uniform(-.02, .03)
            pan(B, [(xa, -3.62, Z + 2.04 + dz), (xa + lx + .015, -3.62, Z + 2.03 + dz), (xa + lx + .015, -2.02, Z + 2.52), (xa, -2.02, Z + 2.52)], couv[0], True)
            xa += lx
        x = -2.62
        while x < 2.6:
            lx = g.uniform(.19, .27)
            monde(B, (x, -3.42 + g.uniform(-.04, .03), Z - .1), (min(2.62, x + lx - .012), -2.02, Z - .04), g.choice((CYPRES, CYPRES, CYPRES_C)))
            x += lx
        for x in (-2.45, 0, 2.45):
            monde(B, (x - .17, -3.45, -.1), (x + .17, -3.15, Z - .1), BRIQUE_V)
        for j in range(3):                                            # marches
            monde(B, (porte - .6, -4.35 + .31 * j, -.05), (porte + .6, -3.43, (Z - .1) * (j + 1) / 3.5), CYPRES)
        cx = 2.62 if k else -2.62                                     # cheminée de brique en pignon, chaque case en a une
        s_ = 1 if k else -1
        monde(B, (min(cx, cx + s_ * .62), -.6, -.1), (max(cx, cx + s_ * .62), .7, 1.9), BRIQUE_V)
        monde(B, (min(cx, cx + s_ * .52), -.42, 1.9), (max(cx, cx + s_ * .52), .52, 2.4), BRIQUE_V)
        monde(B, (min(cx + s_ * .08, cx + s_ * .46), -.22, 2.4), (max(cx + s_ * .08, cx + s_ * .46), .32, zf + .75), BRIQUE_V)
        monde(B, (min(cx + s_ * .03, cx + s_ * .51), -.27, zf + .75), (max(cx + s_ * .03, cx + s_ * .51), .37, zf + .86), BRIQUE_SOL)
        tx = 1.85 if porte < 0 else -1.9                              # sous la galerie : tonneau, banc, cuve, bois fendu
        B.tourne(tx, -2.55, [(Z - .04, .25), (Z + .2, .31), (Z + .55, .31), (Z + .76, .25)], CREOSOTE, 14)
        for zz in (Z + .12, Z + .62):
            B.tourne(tx, -2.55, [(zz, .318), (zz + .035, .318)], ROUILLE, 14)
        bx = porte + (1.3 if porte < .5 else -1.3)
        monde(B, (bx - .65, -2.45, Z + .36), (bx + .65, -2.12, Z + .41), CYPRES_C)
        for q in (-.55, .55):
            monde(B, (bx + q - .03, -2.43, Z - .04), (bx + q + .03, -2.15, Z + .36), CYPRES)
        B.tourne(-cx * 1.12, .9 - 1.6 * k, [(.02, .34), (.34, .40), (.36, .37)], ROUILLE, 16)
        for n in range(34):
            yy, zz = 1.0 + (n % 9) * .14, .06 + (n // 9) * .11
            B.tube([(cx + s_ * .12, yy + g.uniform(-.02, .02), zz), (cx + s_ * .62, yy + g.uniform(-.02, .02), zz + g.uniform(-.01, .01))], g.uniform(.045, .06), SOMBRE if n % 3 else CYPRES_C, 7)
        ecrit(f"fv_case{k}", B)
    g, B = random.Random(66), Bois()                                   # chaudière à sucre en fonte, seule dans l'herbe, eau croupie
    def jatte(profil, mat):
        for (z0_, r0), (z1_, r1) in zip(profil[:-1], profil[1:]):
            for k in range(28):
                a, b = math.tau * k / 28, math.tau * (k + 1) / 28
                pan(B, [(r0 * math.cos(a), r0 * math.sin(a), z0_), (r0 * math.cos(b), r0 * math.sin(b), z0_), (r1 * math.cos(b), r1 * math.sin(b), z1_), (r1 * math.cos(a), r1 * math.sin(a), z1_)], mat, True)
    jatte([(.02, .30), (.12, .68), (.30, .93), (.52, 1.06), (.60, 1.09), (.62, 1.19), (.66, 1.19)], ROUILLE)
    jatte([(.66, 1.19), (.62, 1.04), (.48, .98), (.26, .82), (.12, .45), (.09, .02)], FONTE)
    jatte([(.40, .93), (.40, .02)], VITRE)
    ecrit("fv_chaudron", B, True)
    B = Bois()                                                        # la stèle
    monde(B, (-1.25, -.5, -.15), (1.25, .45, .12), BRIQUE_SOL)
    monde(B, (-.95, -.02, .1), (.95, .22, .32), PIERRE)
    monde(B, (-.85, .02, .32), (.85, .18, 1.75), PIERRE)
    for t in np.linspace(0, math.pi, 13)[:-1]:
        a0, a1 = t, t + math.pi / 12
        P = [(.85 * math.cos(a0), 1.75 + .22 * math.sin(a0)), (.85 * math.cos(a1), 1.75 + .22 * math.sin(a1))]
        for y in (.02, .18):
            pan(B, [(P[0][0], y, 1.75), (P[0][0], y, P[0][1]), (P[1][0], y, P[1][1]), (P[1][0], y, 1.75)], PIERRE, True)
        pan(B, [(P[0][0], .02, P[0][1]), (P[1][0], .02, P[1][1]), (P[1][0], .18, P[1][1]), (P[0][0], .18, P[0][1])], PIERRE, True)
    for i, (t, h) in enumerate((("À la mémoire", .14), ("des femmes, des hommes", .105), ("et des enfants", .105), ("réduits en esclavage", .12), ("qui ont bâti cette maison,", .085), ("coupé cette canne,", .085),
                                ("et sont morts sur cette terre.", .085), ("", .05), ("Ils avaient des noms.", .11))):
        if t:
            texte(B, t, (0, .012, 1.66 - i * .148), (0, -1, 0), h, ENCRE)
    g = random.Random(63)
    for k in range(60):
        x, y = g.gauss(.2, .3), g.gauss(-.22, .1)
        B.tube([(x, y, .12), (x + g.gauss(0, .06), y + g.gauss(0, .05), .16 + g.random() * .06)], .005, HERBE, 3)
        feuillage(B, g, (x, y, .19), (.03, .03, .02), 6, [FL_M if k % 3 else FL_J], (.02, .045))
    ecrit("fv_stele", B)
    g, B = random.Random(64), Bois()                                  # le cimetière : de hauts caveaux blancs le long d'une allée de coquilles
    NOMS_F = ("Famille Thibodeaux", "Famille Arnaud", "M. Delorme", "Famille Roussel", "A. Guidry", "Famille Batiste", "Vve Chauvin", "Famille Lemaire", "J. B. Fortier")

    def caveau(cx, cy, f, genre, l, L, h, m):
        """f : côté de la façade (+1 ou -1 selon x). l : largeur le long de l'allée, L : profondeur, h : hauteur du corps."""
        def bt(u0, u1, v0, v1, z0, z1, mat):
            x0, x1 = sorted((cx + f * v0, cx + f * v1))
            y0, y1 = sorted((cy + f * u0, cy + f * u1))
            monde(B, (x0, y0, z0), (x1, y1, z1), mat)
        P = lambda u, v, z: (cx + f * v, cy + f * u, z)
        a, b = l / 2, L / 2
        bt(-a - .14, a + .14, -b - .14, b + .24, -.12, .14, BRIQUE_V)
        bt(-a - .07, a + .07, -b - .07, b + .12, .14, .30, m)
        z = .30 + h
        bt(-a, a, -b, b, .30, z, m)
        bt(-a - .06, a + .06, -b - .06, b + .09, z, z + .07, m)
        bt(-a - .11, a + .11, -b - .11, b + .14, z + .07, z + .16, m)
        z += .16
        for s_ in (-1, 1):                                             # pilastres d'angle
            bt(s_ * a - .07, s_ * a + .07, b, b + .05, .30, .30 + h, m)
            bt(s_ * a - .09, s_ * a + .09, b, b + .07, .30 + h - .1, .30 + h, m)
        pw, ph = min(.42, a - .18), min(h * .62, 1.05)                  # porte du caveau : encadrement, dalle de marbre, noms
        bt(-pw - .07, pw + .07, b, b + .025, .38, .38 + ph + .07, m)
        bt(-pw, pw, b + .025, b + .045, .42, .42 + ph, MARBRE)
        nom = g.choice(NOMS_F)
        texte(B, nom, P(0, b + .052, .42 + ph - .16), (f, 0, 0), min(.085, pw * 1.7 / max(8, len(nom)) * 1.7), ENCRE)
        for k in range(3):
            texte(B, g.choice(("1831 - 1878", "1847 - 1853", "1809 - 1867", "1852 - 1891", "ici reposent", "1866 - 1867")), P(0, b + .052, .42 + ph - .34 - k * .14), (f, 0, 0), .05, ENCRE)

        def croix(u, v, zc, hc=.5):
            bt(u - .022, u + .022, v - .025, v + .025, zc, zc + hc, FER)
            bt(u - .15, u + .15, v - .025, v + .025, zc + hc * .62, zc + hc * .62 + .045, FER)

        if genre == "fronton":
            for v in (b + .09, -b - .06):
                pan(B, [P(-a - .11, v, z), P(a + .11, v, z), P(0, v, z + .52)], m, True)
            for s_ in (-1, 1):
                pan(B, [P(s_ * (a + .15), -b - .1, z), P(s_ * (a + .15), b + .15, z), P(0, b + .15, z + .57), P(0, -b - .1, z + .57)], m, True)
                B.tube([P(s_ * (a + .14), b + .16, z + .01), P(0, b + .16, z + .59)], .035, m, 6)
            croix(0, b, z + .55)
            for s_ in (-1, 1):
                vase(B, *P(s_ * (a - .02), b + .14, 0)[:2], .30, .34, m, 1)
        elif genre == "voute":
            n = 14
            for k in range(n):
                t0, t1 = math.pi * k / n, math.pi * (k + 1) / n
                A0, A1 = (math.cos(t0) * a, math.sin(t0) * a * .72), (math.cos(t1) * a, math.sin(t1) * a * .72)
                pan(B, [P(A0[0], -b, z + A0[1]), P(A1[0], -b, z + A1[1]), P(A1[0], b - .1, z + A1[1]), P(A0[0], b - .1, z + A0[1])], m, True)
                for v in (b + .02, -b):                                # parapets
                    pan(B, [P(A0[0] * 1.1, v, z), P(A0[0] * 1.1, v, z + A0[1] * 1.22), P(A1[0] * 1.1, v, z + A1[1] * 1.22), P(A1[0] * 1.1, v, z)], m, True)
                B.tube([P(A0[0] * 1.12, b + .04, z + A0[1] * 1.23), P(A1[0] * 1.12, b + .04, z + A1[1] * 1.23)], .045, m, 6)
            croix(0, b, z + a * .88, .55)
        elif genre == "obelisque":
            bt(-a * .7, a * .7, -b * .5, b * .5, z, z + .28, m)
            bt(-.3, .3, -.3, .3, z + .28, z + .62, m)
            B.tube([P(0, 0, z + .62), P(0, 0, z + 2.05), P(0, 0, z + 2.3)], [.25, .14, .004], m, 4)
            for s_ in (-1, 1):
                vase(B, *P(s_ * a * .8, b * .7, 0)[:2], z, .42, m, 0)
        elif genre == "societe":                                       # tombeau de société : deux rangs d'enfeus
            for k, u in enumerate((-a * .52, a * .52)):
                if abs(u) - .42 < pw + .08:
                    continue
                for zz in (.42, .42 + h * .48):
                    bt(u - .36, u + .36, b, b + .02, zz, zz + h * .4, MARBRE)
                    texte(B, g.choice(NOMS_F), P(u, b + .028, zz + h * .22), (f, 0, 0), .045, ENCRE)
            pan(B, [P(-a * .7, b + .1, z), P(a * .7, b + .1, z), P(0, b + .1, z + .62)], m, True)
            bt(-a * .7, a * .7, -b * .6, b * .1, z, z + .2, m)
            croix(0, b, z + .6, .65)
            vase(B, *P(a - .15, b - .05, 0)[:2], z, .45, m, 0)
            vase(B, *P(-a + .15, b - .05, 0)[:2], z, .45, m, 0)
        else:                                                          # basse, de brique, l'enduit tombé
            for _ in range(9):
                u, zz = g.uniform(-a + .1, a - .25), g.uniform(.32, .30 + h - .2)
                if abs(u) > pw + .05:
                    bt(u, u + g.uniform(.15, .4), b, b + .012, zz, zz + g.uniform(.1, .25), BRIQUE_V)
            bt(-a - .02, a + .02, -b, b, z, z + .08, BRIQUE_V)
            if g.random() < .7:
                croix(0, b - .2, z + .08)
        if g.random() < .45:                                           # fleurs, fraîches ou fanées
            u = g.choice((-1, 1)) * (a - .15)
            q = P(u, b + .24, .14)
            vase(B, q[0], q[1], .14, .24, BRIQUE_V if g.random() < .5 else m, 2)
            if g.random() < .5:
                bouquet_sec(B, g, q[0], q[1], .34, 14, .3)
            else:
                feuillage(B, g, (q[0], q[1], .46), (.09, .09, .07), 40, [FL_J, HERBE, FL_M], (.03, .06))

    genres = ("fronton", "voute", "fronton", "obelisque", "societe", "basse", "voute", "fronton", "societe")
    k = 0
    for f in (1, -1):                                                  # f = +1 : à l'ouest de l'allée, tourné vers elle
        y = 9.4
        while y > -8.6:                                                # premier rang, serré le long de l'allée
            genre = genres[(k * 2) % len(genres)]
            l = g.uniform(2.3, 2.8) if genre == "societe" else g.uniform(1.35, 1.75)
            L, h = g.uniform(2.1, 2.5), g.uniform(1.0, 1.25) if genre == "basse" else g.uniform(1.75, 2.35)
            caveau(-f * (2.05 + L / 2 + g.uniform(0, .25)), y - l / 2, f, genre, l, L, h, g.choice((CHAUX_B, CHAUX_B, CHAUX, CHAUX)) if genre != "basse" else ENDUIT)
            y -= l + g.uniform(.5, .9)
            k += 1
        y = 8.6
        while y > -8.0:                                                # second rang, plus lâche
            genre = genres[(k * 5 + 1) % len(genres)]
            l, L, h = g.uniform(1.3, 1.7), g.uniform(2.0, 2.4), g.uniform(1.0, 1.9)
            caveau(-f * g.uniform(8.4, 11.6), y - l / 2, f, genre, l, L, h, g.choice((CHAUX_B, CHAUX, ENDUIT)))
            y -= l + g.uniform(1.2, 2.6)
            k += 1
    # au fond : le mur des enfeus
    for x0, x1 in ((-13.6, -1.6), (1.6, 13.6)):
        monde(B, (x0, -12.5, -.1), (x1, -11.6, 2.55), CHAUX)
        monde(B, (x0 - .08, -12.58, 2.55), (x1 + .08, -11.5, 2.72), CHAUX_B)
        x = x0 + .2
        while x + 1.0 < x1:
            for zz in (.25, 1.0, 1.75):
                monde(B, (x + .05, -11.6, zz), (x + .93, -11.57, zz + .66), CHAUX_B)
                monde(B, (x + .14, -11.57, zz + .06), (x + .84, -11.55, zz + .52), MARBRE if g.random() < .8 else BRIQUE_V)
                if g.random() < .6:
                    texte(B, g.choice(NOMS_F), (x + .49, -11.545, zz + .36), (0, 1, 0), .045, ENCRE)
            x += 1.05
    # l'entrée : deux piliers, l'arche de fer et sa croix
    for s_ in (-1, 1):
        monde(B, (s_ * 2.0 - .28, 11.72, -.1), (s_ * 2.0 + .28, 12.28, 2.5), CHAUX)
        monde(B, (s_ * 2.0 - .36, 11.64, 2.5), (s_ * 2.0 + .36, 12.36, 2.64), CHAUX_B)
        vase(B, s_ * 2.0, 12.0, 2.64, .4, CHAUX_B, 0)
        for t in range(9):                                             # vantaux ouverts
            y = 12.3 + t * .19
            B.tube([(s_ * (1.72 + t * .02), y, .08), (s_ * (1.72 + t * .02), y, 2.0 - t * .04)], .013, FER, 5)
        for zz in (.2, 1.75):
            B.tube([(s_ * 1.72, 12.3, zz), (s_ * 1.9, 13.82, zz - .2 if zz > 1 else zz)], .018, FER, 5)
    for r_, z0 in ((2.0, 2.5), (1.82, 2.45)):
        B.tube([(r_ * math.cos(t), 12.0, z0 + .75 * r_ / 2 * math.sin(t)) for t in np.linspace(0, math.pi, 20)], .022, FER, 6, False)
    for t in np.linspace(.2, math.pi - .2, 12):
        B.tube([(1.82 * math.cos(t), 12.0, 2.45 + .68 * math.sin(t)), (2.0 * math.cos(t), 12.0, 2.5 + .75 * math.sin(t))], .01, FER, 4)
    B.tube([(0, 12, 3.25), (0, 12, 3.95)], .025, FER, 6), B.tube([(-.22, 12, 3.7), (.22, 12, 3.7)], .022, FER, 6)
    ecrit("fv_caveaux", B)


# ------------------------------------------------------------------ les chênes verts de l'allée
def _chemin(r, depart, azimut, hauteur, portee, onde, n):
    """Charpentière sinueuse : part vers le haut, s'étale, ondule. hauteur(t), t de 0 à 1 : montée au-dessus du départ."""
    u = np.array((math.cos(azimut), math.sin(azimut), 0.))
    w = np.array((-u[1], u[0], 0.))
    f1, f2, p1, p2 = r.uniform(5., 9.), r.uniform(9., 15.), r.uniform(0, 6.3), r.uniform(0, 6.3)
    P = []
    for i in range(n + 1):
        t = i / n
        a = min(1., t * 4)
        P.append(np.asarray(depart, float) + u * portee * t + w * a * onde * (math.sin(t * f1 + p1) * .8 + math.sin(t * f2 + p2) * .35)
                 + np.array((0, 0, hauteur(t) + a * onde * .45 * math.sin(t * f2 + p1))))
    return np.array(P)


def _branche(B, g, P, R, cotes, creux=.10, noeuds=0, ecorce=0.):
    """Tube d'écorce. ecorce > 0 : relief vrai, de cette profondeur en mètres (crêtes en long, gerçures en travers, fond des sillons sombre) ;
    sinon de simples renflements (les petites branches)."""
    P, R = np.asarray(P, float), np.asarray(R, float)
    R = R * (1 + g.normal(0, .05, len(P)))
    for _ in range(noeuds):
        i = int(g.integers(2, max(3, len(P) - 2)))
        R[i] *= g.uniform(1.12, 1.24)
    if ecorce:                                                         # rangs serrés le long de la branche
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
        t = np.linspace(0, d[-1], max(len(P), int(d[-1] / .085) + 1))
        P, R = np.stack([np.interp(t, d, P[:, k]) for k in range(3)], 1), np.interp(t, d, R)
    n = len(P)
    base, debut = B.n, len(B.f)
    B.tube(P, R, ECORCE_CV, cotes, False)
    V = B.v[-1].reshape(n, cotes, 3)
    a = np.linspace(0, math.tau, cotes, endpoint=False)
    c = V.mean(1, keepdims=True)
    if not ecorce:
        f = 1 + creux * np.sin(a * (cotes // 3) + 1.7 * np.sin(np.arange(n) * .8)[:, None] + g.uniform(0, 6)) + g.normal(0, creux * .55, (n, cotes))
        B.v[-1] = (c + (V - c) * f[..., None]).reshape(-1, 3)
        return
    z = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))][:, None]
    ph = g.uniform(0, 6.3, 6)
    k = max(7, int(math.tau * float(R.mean()) / .17))                   # une crête tous les 17 cm de tour
    tord = .9 * np.sin(z * 1.7 + 2 * a + ph[0]) + .35 * np.sin(z * 4.3 - 3 * a + ph[1]) + .5 * np.sin(z * .8 + a + ph[2])
    crete = np.abs(np.sin(a * (k / 2) + tord)) ** .55
    gercure = np.clip((np.sin(z * 17 + 2.5 * np.sin(a * 7 + z * 3 + ph[3]) + ph[4]) - .78) / .22, 0, 1)
    v = np.clip(crete - .4 * gercure + g.normal(0, .06, (n, cotes)), 0, 1)
    ray = np.linalg.norm(V - c, axis=2)
    prof = np.minimum(ecorce, ray * .28)
    f = 1 + (v - .72) * prof / (ray + 1e-6) + creux * .45 * np.sin(a * 3 + z * 1.3 + ph[5])
    B.v[-1] = (c + (V - c) * f[..., None]).reshape(-1, 3)


def chene_vert(k):
    """Vieux chêne vert : fût court et massif, charpentières basses qui s'étalent ; celles de +x passent au-dessus de l'allée."""
    r = random.Random(400 + k)
    B = Bois()
    haut = r.uniform(2.3, 2.8)
    gb = np.random.default_rng(600 + k)
    dx, dy = r.uniform(-.15, .15), r.uniform(-.15, .15)
    _branche(B, gb, [(0, 0, -.35), (0, 0, .05), (dx * .2, dy * .2, .3), (dx * .4, dy * .4, .55), (dx * .7, dy * .7, .95), (dx, dy, 1.4), (dx, dy, 1.9), (dx, dy, haut), (dx, dy, haut + .55)],
             [1.85, 1.50, 1.28, 1.16, 1.06, 1.01, 1.02, 1.06, .55], 84, .12, ecorce=.15)
    for i in range(7):                                                 # contreforts et racines qui courent sur l'herbe
        a = math.tau * i / 7 + r.uniform(-.3, .3)
        c, s, l = math.cos(a), math.sin(a), r.uniform(1.8, 2.9)
        _branche(B, gb, [(c * .55, s * .55, .85), (c * 1.05, s * 1.05, .22), (c * 1.55 - s * .2, s * 1.55 + c * .2, .06), (c * l, s * l, -.12)], [.46, .33, .18, .05], 18, .14, ecorce=.06)
    troncs = []                                                        # (chemin, rayon à la base)
    for az, vers in ((-.62, True), (-.05, True), (.55, True), (1.65, False), (2.75, False), (3.75, False), (4.75, False)):
        az += r.uniform(-.18, .18)
        d = (dx + .45 * math.cos(az), dy + .45 * math.sin(az), haut - r.uniform(.1, .7))
        if vers:                                                       # la voûte : monte à une dizaine de mètres puis s'étale
            h, portee, ray = r.uniform(6.4, 8.8), r.uniform(12.5, 15.5), r.uniform(.56, .68)
            f = lambda t, h=h: h * math.sin(min(1., t * 1.3) * math.pi / 2) - 1.2 * max(0., t - .75) * 4
        else:                                                          # dehors : basses, certaines retombent presque au sol puis se relèvent
            h, portee, ray = r.uniform(2.2, 5.6), r.uniform(10., 14.5), r.uniform(.46, .62)
            bas = r.uniform(.45, 1.05)
            f = lambda t, h=h, bas=bas: h * math.sin(min(1., t * 1.9) * math.pi / 2) * (1 - bas * max(0., math.sin((t - .35) * math.pi / .75)) * (t > .35))
        P = _chemin(r, d, az, f, portee, r.uniform(1.3, 2.1), 30)
        P[2:] += np.cumsum(gb.normal(0, .07, (len(P) - 2, 3)), 0)               # le bois a poussé par à-coups : des coudes
        t = np.linspace(0, 1, len(P))
        _branche(B, gb, P, ray * (1 - t) ** .72 + .05, 30, .09, 3, ecorce=.09)
        troncs.append((P, ray, vers))
    bouts, mousse, dessus = [], [], []
    for P, ray, vers in troncs:
        n = len(P) - 1
        for i in range(6, n + 1, 2):
            t = i / n
            az = math.atan2(*(P[i] - P[i - 1])[1::-1]) + r.choice((-1, 1)) * r.uniform(.6, 1.5)
            monte, l = r.uniform(.6, 2.6), r.uniform(2.6, 5.2) * (1.15 - .4 * t)
            Q = _chemin(r, P[i], az, lambda s, m=monte: m * s, l, .7, 7)
            _branche(B, gb, Q, np.linspace(.20 * (1 - .5 * t), .035, len(Q)), 7, .07)
            mousse.append((Q[r.randrange(2, 7)], 1.))
            for j in (2, 3, 4, 5, 7):                                  # rameaux
                a2 = az + r.choice((-1, 1)) * r.uniform(.5, 1.4)
                R_ = _chemin(r, Q[j], a2, lambda s, m=r.uniform(-.1, 1.1): m * s, r.uniform(.9, 2.0), .2, 4)
                B.tube(R_, np.linspace(.04, .012, len(R_)), ECORCE_CV, 4, False)
                bouts += [R_[i_] + np.array((r.uniform(-.3, .3), r.uniform(-.3, .3), r.uniform(-.05, .3))) for i_ in (1, 2, 3, 4, 4)]
                bouts.append(R_[4] + np.array((r.uniform(-.7, .7), r.uniform(-.7, .7), r.uniform(0, .7))))
            bouts += [Q[j] + np.array((r.uniform(-.6, .6), r.uniform(-.6, .6), r.uniform(.15, .8))) for j in (3, 4, 5, 6, 7)]
        mousse += [(P[i] - (0, 0, ray * (1 - i / n) ** .72), .9 if vers else .6) for i in range(8, n, 3)]
        dessus += [P[i] + (0, 0, ray * (1 - i / n) ** .75) for i in range(2, int(n * .6))]
    # feuillage : bouquets de petites feuilles (celles du chêne vert), des trouées laissent passer le soleil
    g = np.random.default_rng(500 + k)

    def feuilles(centres, n_, etale, lon, larg, mat):
        C = np.repeat(np.array(centres), n_, 0) + g.normal(0, 1, (len(centres) * n_, 3)) * etale
        m = len(C)
        U = g.normal(0, 1, (m, 3)) * (1, 1, .55)
        U /= np.linalg.norm(U, axis=1)[:, None]
        W = np.cross(U, g.normal(0, 1, (m, 3)) * (.45, .45, .25) + (0, 0, 1))
        W /= np.linalg.norm(W, axis=1)[:, None] + 1e-9
        L = g.uniform(*lon, m)[:, None]
        V = np.stack([C, C + U * L * .45 + W * L * larg, C + U * L, C + U * L * .45 - W * L * larg], 1).reshape(-1, 3)
        uv = [(0, .5), (.45, 1), (1, .5), (.45, 0)]
        B.faces(V, [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(m)], [uv] * m, mat)

    mousse += [(q - (0, 0, .15), .45) for q in bouts[::23]]
    feuilles(bouts, 40, (.33, .33, .20), (.10, .155), .30, FEUILLE_CV)
    feuilles(dessus, 9, (.09, .09, .03), (.07, .12), .24, LIERRE)     # fougères de résurrection sur le dessus des grosses branches
    pend_mousse(B, np.random.default_rng(700 + k), mousse, troncs)
    return B


def _barbe(B, g, p, longueur, large):
    """Une barbe de mousse espagnole : deux ou trois fils qui serpentent et, tout du long, des brins courts et frisés qui s'en écartent.
    Renflements, étranglements et bout effiloché : ébouriffée, trouée, jamais deux fois la même largeur."""
    n = max(4, int(longueur / .07))
    t = np.linspace(0, 1, n + 1)
    derive = np.cumsum(g.normal(0, .020, (n + 1, 2)), 0) + np.outer(np.sin(t * g.uniform(3, 8) + g.uniform(0, 6)), g.normal(0, .045, 2)) * min(1., longueur)
    axe = np.c_[p[0] + derive[:, 0] - derive[0, 0], p[1] + derive[:, 1] - derive[0, 1], p[2] - t * longueur]
    epais = large * (.30 + .70 * np.abs(np.sin(t * g.uniform(1.2, 1.2 + 3.5 * longueur) * math.pi + g.uniform(0, 3)))) * (1 - .8 * t ** 2.5)
    for _ in range(int(g.integers(1, 4))):                             # les fils porteurs, qui ne s'arrêtent pas ensemble
        m = int(g.integers(max(3, n // 2), n + 1))
        P = axe[:m] + g.normal(0, .016, (m, 3))
        cote = g.normal(0, 1, (m, 3)) * (1, 1, .1)
        cote *= (.0055 / np.linalg.norm(cote, axis=1))[:, None]
        V = np.stack([P - cote, P + cote], 1).reshape(-1, 3)
        B.faces(V, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(m - 1)], [[(0, 0), (1, 0), (1, 1), (0, 1)]] * (m - 1), MOUSSE_CV)
    m = int(longueur * g.uniform(170, 280) * (large / .06) ** .7) + 24    # les brins
    s = g.uniform(0, 1, m)
    q = np.stack([np.interp(s, t, axe[:, i]) for i in range(3)], 1) + g.normal(0, 1, (m, 3)) * np.interp(s, t, epais)[:, None] * (.75, .75, .4)
    d = g.normal(0, 1, (m, 3)) * (1, 1, .6) - (0, 0, .7)
    d /= np.linalg.norm(d, axis=1)[:, None]
    lon = g.uniform(.05, .15, m)[:, None]
    cote = np.cross(d, g.normal(0, 1, (m, 3)))
    cote *= (g.uniform(.0032, .0062, m) / (np.linalg.norm(cote, axis=1) + 1e-9))[:, None]
    V = []
    for k, w in enumerate((1., .9, .7, .2)):                             # trois coudes : la mousse est faite de boucles, pas de brins d'herbe
        V += [q - cote * w, q + cote * w]
        d = d + g.normal(0, .75, (m, 3))
        d /= np.linalg.norm(d, axis=1)[:, None]
        q = q + d * lon / 3 - (0, 0, .08) * lon
    V = np.stack(V, 1).reshape(-1, 3)
    B.faces(V, [(8 * i + j, 8 * i + j + 1, 8 * i + j + 3, 8 * i + j + 2) for i in range(m) for j in (0, 2, 4)], [[(0, j / 3), (1, j / 3), (1, (j + 1) / 3), (0, (j + 1) / 3)] for j in range(3)] * m, MOUSSE_CV)


def pend_mousse(B, g, attaches, troncs):
    """Les touffes de mousse d'un chêne : grappes de barbes de longueurs très inégales, certaines branches chargées, d'autres nues."""
    ph = g.uniform(0, 6.3, 3)

    def richesse(p):
        return float(np.clip(.50 + .80 * math.sin(p[0] * .83 + ph[0]) * math.sin(p[1] * .71 + ph[1]) + .4 * math.sin((p[0] + p[1]) * .39 + p[2] * .8 + ph[2]), .02, 1.))

    cand = [(p, poids) for p, poids in attaches]
    for P, ray, vers in troncs:                                        # sous et contre les charpentières
        n = len(P) - 1
        for i in range(5, n + 1):
            if g.random() < .8:
                q = P[i] + (P[i - 1] - P[i]) * g.random()
                cand.append((q - (0, 0, ray * (1 - i / n) ** .72) + g.normal(0, .2, 3) * (1, 1, .3), 1. if vers else .7))
    for p, poids in cand:
        r = richesse(p)
        if g.random() > r * (.45 + .55 * poids):
            continue
        for _ in range(min(8, 1 + int(g.exponential(.4 + 3.0 * r * r)))):     # ici un paquet, là un fil
            q = p + g.normal(0, 1, 3) * (.27, .27, .07)
            u = g.random()
            lon = g.uniform(.2, .45) if u < .38 else g.uniform(.45, 1.0) if u < .76 else g.uniform(1.0, 2.1)
            lon = min(lon * (.6 + .4 * poids), q[2] - 3.2)                # au-dessus des têtes
            if lon > .14:
                _barbe(B, g, q, lon, (.03 + .11 * g.random() ** 2) * (.75 + .35 * lon))
        if g.random() < .3 and p[2] > 3.6:                             # un paquet court accroché sur la branche
            _barbe(B, g, p + (0, 0, .08), g.uniform(.14, .3), g.uniform(.10, .17))


def lot_chenes():
    for k in range(3):
        ecrit(f"fv_chene{k}", chene_vert(k))
    B = Bois()                                                         # l'allée de brique, de la route au perron
    y0, y1 = PL.depl(0.0, -217.0), float(PL.route(0.0)) - 9.6 * PL.bk(0.0)
    ys = np.arange(y0, y1 + .01, 1.0)
    for a, b in zip(ys[:-1], ys[1:]):
        P = [(x, y, float(PL.relief(np.array([x]), np.array([y]))[0][0]) + .035) for x, y in ((-1.55, a), (1.55, a), (1.55, b), (-1.55, b))]
        B.faces(P, [(0, 1, 2, 3)], [[(p[0], p[1]) for p in P]], BRIQUE_ALLEE)
        for s in (-1, 1):                                              # bordure de briques sur chant
            Q = [(s * x, y, float(PL.relief(np.array([s * x]), np.array([y]))[0][0]) + z) for x, y, z in ((1.55, a, .05), (1.72, a, .0), (1.72, b, .0), (1.55, b, .05))]
            B.faces(Q[::s], [(0, 1, 2, 3)], [[(p[0], p[1]) for p in Q[::s]]], BRIQUE_SOL)
    ecrit("fv_allee_brique", B)


# ------------------------------------------------------------------ le fleuve : ponton, cabane de pêche, bateau à aubes, rive d'en face
def lot_fleuve():
    g, B = random.Random(71), Bois()                                  # ponton le long de +x, plancher à 0,87 m au-dessus de l'eau
    for x in np.arange(0.4, 13.2, 2.1):
        for y in (-1.0, 1.0):
            B.tube([(x + g.gauss(0, .03), y, -3.0), (x, y + g.gauss(0, .03), .84 + (.5 if x > 10 else 0))], g.uniform(.11, .15), CREOSOTE, 9)
        B.boite((x - .09, -1.1, .68), (x + .09, 1.1, .8), CREOSOTE)
    for y in (-.85, .85):
        B.boite((0, y - .07, .72), (13.0, y + .07, .82), CREOSOTE)
    x = 0.0
    while x < 13.0:
        w = g.uniform(.19, .27)
        if not (7.4 < x < 7.65):
            B.boite((x, -1.05 + g.uniform(-.07, .05), .82), (x + w - .02, 1.05 + g.uniform(-.05, .07), .87 + g.uniform(-.008, .008)), GRIS)
        x += w
    for x in (11.2, 12.9):
        B.tube([(x, -1.0, .87), (x, -1.0, 1.15)], .07, CREOSOTE, 8)
        B.tube([(x + .09 * math.cos(a), -1.0 + .09 * math.sin(a), 1.0) for a in np.linspace(0, 6 * math.pi, 40)], .022, CORDE, 6)
    B.tube([(12.7, .9, .87), (12.7, .9, 2.4), (12.95, .9, 2.55)], .035, FER, 8)
    for k in range(26):                                               # casier de bambou et filet
        a, x = 2 * math.pi * k / 26, 3.0
        B.tube([(x, .72 + .24 * math.cos(a), 1.11 + .24 * math.sin(a)), (x + .7, .72 + .24 * math.cos(a), 1.11 + .24 * math.sin(a))], .007, CORDE, 3)
    for x in (8.7, 10.9, 13.2):                                       # l'abri à bateau : la darse, son chemin de planches et son toit de tôle
        for y in (-1.25, 3.55):
            B.tube([(x + g.gauss(0, .02), y, -3.0), (x, y, 3.15 + (.0 if y < 0 else -.0))], .1, CREOSOTE, 9)
        B.boite((x - .06, -1.3, 2.95), (x + .06, 3.6, 3.08), CREOSOTE)
        B.tube([(x, -1.25, 3.05), (x, 1.15, 3.72), (x, 3.55, 3.05)], .05, CREOSOTE, 6)
        B.tube([(x, 2.9, -3.0), (x, 2.9, .84)], .1, CREOSOTE, 8)
    def caisse(x, y, z, l, w, h, mat, couvercle):
        monde(B, (x - l / 2, y - w / 2, z), (x + l / 2, y + w / 2, z + h), mat)
        monde(B, (x - l / 2 - .015, y - w / 2 - .015, z + h), (x + l / 2 + .015, y + w / 2 + .015, z + h + .055), couvercle)
    caisse(1.6, .72, .87, .62, .34, .30, BLEU, PEINT_B)                 # glacières, seaux, chaise, cordages
    caisse(2.35, .76, .87, .48, .32, .26, ROUGE, PEINT_B)
    for x, y, mat in ((5.0, .78, PEINT_B), (5.35, .62, VERT), (9.6, 3.3, PEINT_B), (12.2, -.6, ROUILLE)):
        B.tube([(x, y, .87), (x, y, 1.17)], [.11, .135], mat, 14, False)
        B.tube([(x - .135, y, 1.17), (x, y, 1.33), (x + .135, y, 1.17)], .006, FER, 4)
    for x, y in ((4.2, -.72), (10.0, 3.15), (11.4, -.75)):
        for k in range(5):
            B.tube([(x + (.2 - k * .012) * math.cos(a), y + (.2 - k * .012) * math.sin(a), .885 + k * .022) for a in np.linspace(0, math.tau, 25)], .014, CORDE, 6, False)
    for k in range(3):                                                  # casiers à crabes empilés (fil de fer)
        cx, cy, cz = 6.3 + (k == 2) * .25, -.6, .87 + (k == 2) * .36 + (k == 1) * 0
        cx += (k == 1) * .52
        for z in (cz, cz + .34):
            B.tube([(cx - .24, cy - .24, z), (cx + .24, cy - .24, z), (cx + .24, cy + .24, z), (cx - .24, cy + .24, z), (cx - .24, cy - .24, z)], .009, ROUILLE, 4, False)
        for t in np.linspace(-.24, .24, 6):
            for a, b in (((cx + t, cy - .24), (cx + t, cy - .24)), ((cx + t, cy + .24), (cx + t, cy + .24)), ((cx - .24, cy + t), (cx - .24, cy + t)), ((cx + .24, cy + t), (cx + .24, cy + t))):
                B.tube([(a[0], a[1], cz), (b[0], b[1], cz + .34)], .004, FIL, 3)
            B.tube([(cx - .24, cy + t, cz + .34), (cx + .24, cy + t, cz + .34)], .004, FIL, 3)
        B.tube([(cx, cy, cz + .34), (cx + .1, cy, cz + .5)], .01, CORDE, 4)
    for x, y in ((8.7, -1.35), (13.2, -1.35), (10.9, 3.66)):            # bouées et flotteurs pendus aux poteaux
        B.tube([(x + .19 * math.cos(a), y, 2.0 + .19 * math.sin(a)) for a in np.linspace(0, math.tau, 29)], .055, ROUGE if x < 12 else PEINT_B, 8, False)
        B.tube([(x, y, 2.19), (x, y + .08, 2.5)], .008, CORDE, 3)
    for k in range(9):
        x, z = 3.6 + g.uniform(-.1, .1), 1.5 + g.uniform(-.2, .25)
        B.tourne(9.2 + k * .14, -1.36, [(2.2 + .1 * math.sin(k), .02), (2.27 + .1 * math.sin(k), .06), (2.34 + .1 * math.sin(k), .02)], (ROUGE, PEINT_B, BLEU)[k % 3], 10)
    for y0 in (-.98,):                                                  # filet qui sèche sur une perche, avec ses lièges
        B.tube([(3.4, y0, .87), (3.4, y0, 2.5)], .035, GRIS, 7), B.tube([(6.0, y0, .87), (6.0, y0, 2.5)], .035, GRIS, 7)
        B.tube([(3.3, y0, 2.45), (6.1, y0, 2.45)], .03, GRIS, 7)
        for k in range(27):
            x = 3.4 + k * .1
            bas = 1.15 + .25 * math.sin(k / 26 * math.pi) * -1 + g.uniform(-.04, .04)
            for i in range(8):
                z0, z1 = 2.45 - (2.45 - bas) * i / 8, 2.45 - (2.45 - bas) * (i + 1) / 8
                B.tube([(x, y0 + .02 * math.sin(k + i), z0), (x + .1, y0 + .02 * math.sin(k + i + 2), z1)], .0035, CORDE, 3)
                B.tube([(x + .1, y0 + .02 * math.sin(k + i + 1), z0), (x, y0 + .02 * math.sin(k + i + 3), z1)], .0035, CORDE, 3)
            if k % 3 == 0:
                B.tourne(x, y0, [(bas - .04, .012), (bas - .015, .035), (bas + .01, .012)], GRIS_C, 8)
    for k, x in enumerate((7.9, 8.1, 8.3)):                             # cannes à pêche contre la lisse, rames
        B.tube([(x, .95, .87), (x + .15, 1.35 + k * .05, 2.6)], [.012, .004], SOMBRE, 5)
        B.tube([(x + .012, .99, 1.12), (x + .05, .95, 1.12)], .03, FER, 8)
    for y in (.45, .62):
        B.tube([(10.0, y, .9), (12.3, y + .1, .9)], .022, GRIS_C, 6)
        monde(B, (12.25, y + .03, .875), (12.75, y + .17, .9), GRIS_C)
    for x, y in ((11.8, .55),):                                         # la chaise du pêcheur
        for s in (-1, 1):
            for t in (-1, 1):
                B.tube([(x + s * .2, y + t * .18, .87), (x + s * .18, y + t * .16, 1.3)], .022, GRIS, 6)
            B.tube([(x - .19, y + s * .17, 1.3), (x - .3, y + s * .18, 2.0)], .022, GRIS, 6)
        monde(B, (x - .22, y - .2, 1.29), (x + .22, y + .2, 1.34), GRIS)
        for z in (1.6, 1.8, 1.96):
            monde(B, (x - .3, y - .2, z), (x - .26, y + .2, z + .09), GRIS)
    monde(B, (.02, -1.02, 1.55), (.07, .02, 2.05), CREME)               # l'écriteau à l'entrée
    B.tube([(.05, -1.0, .87), (.05, -1.0, 1.6)], .035, GRIS, 6), B.tube([(.05, .0, .87), (.05, .0, 1.6)], .035, GRIS, 6)
    texte(B, "APPÂTS\nGLACE", (.0, -.5, 1.8), (-1, 0, 0), .15, ENCRE)
    x = 8.6
    while x < 13.3:
        B.boite((x, 2.75, .76), (x + .2, 3.6 + g.uniform(-.04, .05), .82), GRIS)
        x += .23
    for y in (2.8, 3.55):
        B.boite((8.6, y - .05, .66), (13.3, y + .05, .77), CREOSOTE)
    for cote, (y0, y1) in enumerate(((-1.6, 1.15), (3.9, 1.15))):
        x = 8.35
        while x < 13.5:
            dz = .025 if int((x - 8.35) / .24) % 2 else 0.                 # tôle ondulée : une bande sur deux en relief
            pan(B, [(x, y0, 3.08 + dz), (x + .26, y0, 3.08 + dz), (x + .26, y1, 3.76 + dz), (x, y1, 3.76 + dz)][::1 if cote == 0 else -1], TOLE_G if g.random() < .82 else TOLE, True)
            x += .24
    B.tube([(8.35, 1.15, 3.78), (13.5, 1.15, 3.78)], .05, TOLE_G, 6)
    for x, y in ((2.1, 1.0), (6.3, -1.0), (8.7, 3.55), (13.2, -1.25)):    # pneus contre les pieux
        B.tube([(x + .26 * math.cos(a), y + (.14 if y > 0 else -.14), .35 + .26 * math.sin(a)) for a in np.linspace(0, math.tau, 20)], .085, NOIR, 8, False)
    for x, y, h in ((5.0, 2.6, 1.3), (7.0, -2.4, 1.0), (14.6, .4, 1.6), (15.2, 3.0, 1.2), (3.2, -2.8, .7)):     # vieux pieux d'amarrage
        B.tube([(x, y, -3.0), (x + g.gauss(0, .06), y, h * .5), (x + g.gauss(0, .1), y + g.gauss(0, .08), h)], [.16, .14, .1], CREOSOTE, 8)
    for x, y, z in ((5.2, -.72, .87), (5.3, -.7, 1.27), (9.6, 3.2, .82)):   # casiers à crabes en fil de fer
        for dz in (0, .36):
            B.tube([(x - .3, y - .25, z + dz), (x + .3, y - .25, z + dz), (x + .3, y + .25, z + dz), (x - .3, y + .25, z + dz), (x - .3, y - .25, z + dz)], .009, FIL, 4, False)
        for k in range(9):
            u = -.3 + k * .075
            for s_ in (-.25, .25):
                B.tube([(x + u, y + s_, z), (x + u, y + s_, z + .36)], .004, FIL, 3)
            B.tube([(x + u, y - .25, z + .36), (x + u, y + .25, z + .36)], .004, FIL, 3)
        B.tube([(x + .2, y, z + .4), (x + .2, y, z + .5)], .05, ROUGE, 8)
    for i in range(40):                                                # filet en tas
        a, b = g.uniform(0, 6.3), g.uniform(0, 6.3)
        B.tube([(10.0 + .4 * math.cos(a), -.55 + .25 * math.sin(a), .88), (10.0 + g.gauss(0, .15), -.55 + g.gauss(0, .1), .9 + g.uniform(0, .18)), (10.0 + .4 * math.cos(b), -.55 + .25 * math.sin(b), .88)], .004, CORDE, 3)
    for x in (9.4, 12.2):
        B.tube([(x, .2, 3.5), (x, .2, 2.75)], .006, FER, 4)
        B.tourne(x, .2, [(2.52, .06), (2.56, .1), (2.58, .07), (2.72, .08), (2.76, .11), (2.8, .02)], FER, 10)
        B.tourne(x, .2, [(2.59, .065), (2.71, .075)], FENETRE, 10)
    ecrit("fv_ponton", B)
    g, B = random.Random(72), Bois()                                  # cabane de pêcheur sur pilotis
    Z = .9
    for x in (-2.0, 0, 2.0):
        for y in (-2.8, -1.4, 1.6):
            B.tube([(x, y, -1.0), (x, y, Z - .1)], .1, CREOSOTE, 8)
    monde(B, (-2.3, -3.0, Z - .1), (2.3, 1.8, Z), GRIS)
    facade = [(-.7, .9, Z - .05, Z + 2.0), (1.0, .9, Z + .8, Z + 1.7)]
    mur(B, 0, -1.4, .1, -2.1, 2.1, Z, Z + 2.3, CLINS, facade)
    mur(B, 0, 1.6, .1, -2.1, 2.1, Z, Z + 2.3, GRIS)
    for x in (-2.1, 2.0):
        mur(B, 1, x, .1, -1.3, 1.6, Z, Z + 2.3, GRIS, [(0, .7, Z + .9, Z + 1.7)])
    B.boite((-1.15, -1.36, Z), (-.25, -1.32, Z + 2.0), SOMBRE)
    B.boite((.55, -1.34, Z + .8), (1.45, -1.3, Z + 1.7), FENETRE)
    B.poutre((1.0, -1.38, Z + .8), (1.0, -1.38, Z + 1.7), .04, .03, GRIS), B.poutre((.55, -1.38, Z + 1.25), (1.45, -1.38, Z + 1.25), .03, .04, GRIS)
    for xa in np.arange(-2.4, 2.35, .53):
        pan(B, [(xa, -3.2, Z + 2.05 + g.uniform(-.03, .03)), (xa + .56, -3.2, Z + 2.03), (xa + .56, .1, Z + 3.0), (xa, .1, Z + 3.0)], TOLE if g.random() < .75 else TOLE_G, True)
        pan(B, [(xa + .56, 2.0, Z + 2.2), (xa, 2.0, Z + 2.2), (xa, .1, Z + 3.0), (xa + .56, .1, Z + 3.0)], TOLE, True)
    for x in (-2.09, 2.09):
        pan(B, [(x, -1.4, Z + 2.3), (x, 1.7, Z + 2.3), (x, .1, Z + 2.95)], GRIS, True)
    for x in (-2.15, 2.15):
        B.poutre((x, -2.9, Z), (x, -2.9, Z + 2.1), .1, .1, CREOSOTE, haut=(0, 1, 0))
    for i in range(3):
        monde(B, (.9, -3.0 - .32 * (3 - i), -.1), (1.9, -3.0 - .32 * (2 - i), Z * (i + 1) / 4), GRIS)
    for i in range(16):                                               # filet qui sèche
        B.tube([(-1.9 + i * .07, -2.95, Z + 1.9), (-1.9 + i * .07 + .2, -2.9, Z + .6)], .004, CORDE, 3)
        B.tube([(-1.9 + i * .07, -2.95, Z + .6), (-1.9 + i * .07 + .2, -2.9, Z + 1.9)], .004, CORDE, 3)
    ecrit("fv_cabanon", B)
    g, B = random.Random(73), Bois()                                  # bateau à aubes : proue vers +x, ligne d'eau à 0
    def coque(z0, z1, L, l, m, avant=6.0):
        P = [(-L, -l), (L - avant, -l), (L - avant * .45, -l * .78), (L, 0), (L - avant * .45, l * .78), (L - avant, l), (-L, l)]
        for (xa, ya), (xb, yb) in zip(P, P[1:] + P[:1]):
            pan(B, [(xa, ya, z0), (xb, yb, z0), (xb, yb, z1), (xa, ya, z1)], m, True)
        pan(B, [(x, y, z1) for x, y in P], PLANCHER)
    coque(-.6, .35, 17, 4.4, NOIR, 7)
    coque(.35, 1.25, 17.3, 4.6, PEINT_B, 7)
    B.tube([(-17.3, -4.62, .5), (10.3, -4.62, .5)], .09, ROUGE, 8), B.tube([(-17.3, 4.62, .5), (10.3, 4.62, .5)], .09, ROUGE, 8)
    for z0, L, l in ((1.25, 11.5, 3.5), (4.45, 9.5, 3.0)):
        monde(B, (-L, -l, z0), (L - 1.5, l, z0 + 2.7), PEINT_B)
        for x in np.arange(-L + .9, L - 2.2, 1.35):
            for s in (-1, 1):
                B.boite((x - .28, s * l - .02, z0 + .75), (x + .28, s * l + .02, z0 + 2.05), FENETRE if g.random() < .18 else VITRE)
                B.boite((x - .34, s * l - .04, z0 + 2.05), (x + .34, s * l + .04, z0 + 2.2), PEINT_B)
        monde(B, (-L - 3.2, -l - 1.3, z0 + 2.7), (L + 1.5, l + 1.3, z0 + 2.88), PEINT_B)
        monde(B, (-L - 3.0, -l - 1.2, z0 - .02), (L + 1.3, l + 1.2, z0 + .05), PLANCHER)
        for x in np.arange(-L - 2.8, L + 1.4, 1.9):
            for s in (-1, 1):
                B.tube([(x, s * (l + 1.15), z0), (x, s * (l + 1.15), z0 + 2.7)], .05, PEINT_B, 6)
                B.tube([(x, s * (l + 1.15), z0 + 2.45), (x + .4, s * (l + 1.15), z0 + 2.7)], .025, PEINT_B, 4)
        for s in (-1, 1):
            for z in (.55, .95):
                B.tube([(-L - 2.8, s * (l + 1.15), z0 + z), (L + 1.2, s * (l + 1.15), z0 + z)], .035, PEINT_B, 5)
            for x in np.arange(-L - 2.7, L + 1.1, .24):
                B.tube([(x, s * (l + 1.15), z0), (x, s * (l + 1.15), z0 + .95)], .014, PEINT_B, 3)
    for z, L, l in ((3.93, 14.7, 4.8), (7.13, 12.7, 4.3)):           # lisses rouges au bord des ponts, frise découpée dessous
        for s in (-1, 1):
            B.tube([(-L, s * l, z + .04), (L - 3.2 + .0, s * l, z + .04)], .075, ROUGE, 6)
            for x in np.arange(-L + .2, L - 3.4, .42):
                pan(B, [(x, s * l, z), (x + .34, s * l, z), (x + .17, s * l, z - .26)], PEINT_B, True)
    for s in (-1, 1):                                                  # pont supérieur : lisse et mâts à fanions
        for z in (7.85, 8.25):
            B.tube([(-12.4, s * 4.1, z), (10.6, s * 4.1, z)], .035, PEINT_B, 4)
        for x in np.arange(-12.4, 10.7, 1.15):
            B.tube([(x, s * 4.1, 7.33), (x, s * 4.1, 8.25)], .022, PEINT_B, 4)
    for x, h, mat in ((-12.0, 3.4, ROUGE), (-6.0, 2.4, BLEU), (-1.0, 2.6, ROUGE), (13.0, 3.8, BLEU), (11.0, 2.4, PEINT_B)):
        B.tube([(x, 0, 7.3), (x, 0, 7.3 + h + 1.0)], .04, PEINT_B, 5)
        pan(B, [(x, 0, 7.3 + h + .95), (x - 1.5, 0, 7.3 + h + .7), (x, 0, 7.3 + h + .4)], mat, True)
    monde(B, (-9.0, -1.9, 7.33), (1.6, 1.9, 9.0), PEINT_B)                 # le rouf des officiers
    for s in (-1, 1):
        for x in np.arange(-8.4, 1.0, 1.1):
            B.boite((x - .25, s * 1.9 - .02, 7.9), (x + .25, s * 1.9 + .02, 8.7), VITRE)
    monde(B, (-9.3, -2.2, 9.0), (1.9, 2.2, 9.12), ROUGE)
    monde(B, (2.0, -1.6, 7.33), (6.0, 1.6, 9.5), PEINT_B)                # timonerie
    for s in (-1, 1):
        B.boite((2.3, s * 1.6 - .02, 8.1), (5.7, s * 1.6 + .02, 9.1), FENETRE)
    B.boite((5.98, -1.3, 8.1), (6.03, 1.3, 9.1), FENETRE)
    monde(B, (1.6, -2.0, 9.5), (6.5, 2.0, 9.68), ROUGE)
    for y in (-1.9, 1.9):                                              # les deux cheminées couronnées
        B.tube([(8.2, y, 4.4), (8.2, y, 15.2)], .6, NOIR, 20)
        B.tube([(8.2, y, 15.2), (8.2, y, 15.55)], .78, NOIR, 20)
        for k in range(12):
            a = 2 * math.pi * k / 12
            B.tube([(8.2 + .7 * math.cos(a), y + .7 * math.sin(a), 15.5), (8.2 + .92 * math.cos(a), y + .92 * math.sin(a), 16.2)], .06, NOIR, 5)
        B.tube([(8.2 + .56 * math.cos(a), y + .56 * math.sin(a), 13.2) for a in np.linspace(0, 2 * math.pi, 25)], .09, ROUGE, 6, False)
    B.tube([(8.2, -1.9, 12.4), (8.2, 1.9, 12.4)], .07, FER, 6)
    texte(B, "LA BELLE ODILE", (-1.0, -5.0, 4.33), (0, -1, 0), .75, ROUGE)
    texte(B, "LA BELLE ODILE", (-1.0, 5.0, 4.33), (0, 1, 0), .75, ROUGE)
    for s in (-1, 1):
        B.poutre((-17.0, s * 3.4, 1.0), (-20.4, s * 3.4, 1.6), .25, .4, SOMBRE)
    B.tube([(15.0, 0, 1.25), (16.6, 0, 6.5)], .08, PEINT_B, 8)
    ecrit("fv_vapeur", B)
    g, B = random.Random(74), Bois()                                  # la roue à aubes, axe selon y, à l'origine
    for y in (-2.9, -1.0, 1.0, 2.9):
        roue(B, (0, y, 0), 3.2, ROUGE, 12, .14, "y", .13)
        roue(B, (0, y, 0), 2.0, ROUGE, 12, .12, "y", .09)
    for k in range(14):
        a = 2 * math.pi * k / 14
        d = np.array((math.cos(a), 0, math.sin(a)))
        B.poutre(d * 3.1 + (0, -3.3, 0), d * 3.1 + (0, 3.3, 0), 1.0, .12, ROUGE, haut=tuple(np.cross((0, 1, 0), d)))
    B.tube([(0, -3.5, 0), (0, 3.5, 0)], .22, FONTE, 12)
    ecrit("fv_vapeur_roue", B)
    g, B = random.Random(75), Bois()                                  # maison de l'autre rive (silhouette)
    monde(B, (-6, -4, -1), (6, 4, 4.2), CHAUX)
    for x in np.arange(-6.6, 6.8, 2.2):
        B.tube([(x, -5.6, -1), (x, -5.6, 3.4)], .14, BOISERIE, 6)
    for x in np.arange(-4.6, 5, 2.3):
        B.boite((x - .45, -4.03, 1.0), (x + .45, -3.98, 3.0), FENETRE if g.random() < .3 else VITRE)
    C = [(-7.2, -6.2, 3.4), (7.2, -6.2, 3.4), (7.2, 4.8, 4.2), (-7.2, 4.8, 4.2)]
    pan(B, [C[0], C[1], (3.5, 0, 7.4), (-3.5, 0, 7.4)], TOLE, True), pan(B, [C[2], C[3], (-3.5, 0, 7.4), (3.5, 0, 7.4)], TOLE, True)
    pan(B, [C[1], C[2], (3.5, 0, 7.4)], TOLE, True), pan(B, [C[3], C[0], (-3.5, 0, 7.4)], TOLE, True)
    ecrit("fv_loin_maison", B)


def apercu(nom, image):
    """Contrôle rapide d'un maillage exporté (Workbench)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SORTIE / "fbx" / f"{nom}.fbx"))
    obs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    P = np.array([o.matrix_world @ v.co for o in obs for v in o.data.vertices])
    mn, mx = P.min(0), P.max(0)
    mats = json.load(open(SORTIE / "matieres.json", encoding="utf-8"))["matieres"]
    for o in obs:
        for m in o.data.materials:
            d = mats.get(m.name[3:].split(".")[0], {})
            c = d.get("c") or d.get("clair") or (d.get("teinte") if d.get("genre") == "tex" else None) or (.4, .35, .3)
            m.diffuse_color = (*[min(1, q) ** (1 / 1.4) for q in c[:3]], 1)
    import mathutils
    c = mathutils.Vector(((mn + mx) / 2).tolist())
    R = float(np.linalg.norm(mx - mn))
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    bpy.context.scene.collection.objects.link(cam)
    d = mathutils.Vector((-.55, -1.0, .45)).normalized()
    cam.location = c + d * R * 1.15
    cam.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.display.shading.show_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    sc.render.filepath = image
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--apercu" in arg:
        i = arg.index("--apercu")
        apercu(arg[i + 1], arg[i + 2])
    else:
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        for q in LOTS:
            globals()["lot_" + q]()
        f = SORTIE / "matieres.json"
        vieux = json.load(open(f, encoding="utf-8"))["modules"] if f.exists() else {}
        vieux.update(FAITS)
        json.dump(dict(matieres=MATIERES, modules=vieux), open(f, "w", encoding="utf-8"), indent=0)
        json.dump(VUES, open(EMPREINTES, "w"))
        print("[fleuve] fini", len(FAITS), "maillages,", sum(FAITS.values()), "faces,", round(time.time() - T0), "s", flush=True)
