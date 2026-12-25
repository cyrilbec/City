"""Maillages de la route du fleuve (Blender) : relief, route, eau, canne, herbes, clôtures, bâtiments, bateau à aubes.

    blender -b --factory-startup --python-exit-code 1 -P tools/fleuve_export.py -- [--lots terrain,plantes,abords,magasin,maison,sucrerie,cases,fleuve] [--seul nom,nom]
    ... -- --apercu nom image.png        # vue rapide d'un maillage (contrôle)

Écrit out/fleuve/ue/fbx/fv_*.fbx et out/fleuve/ue/matieres.json (lus par unreal/scripts/fleuve.py). Mètres, z vers le haut.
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

SORTIE = RACINE / "out" / "fleuve" / "ue"
(SORTIE / "fbx").mkdir(parents=True, exist_ok=True)
TEX = RACINE / "assets" / "textures"
TEXB = RACINE / "assets" / "bayou" / "textures"
arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
lit = lambda n, d: arg[arg.index(n) + 1] if n in arg else d
LOTS = lit("--lots", "terrain,plantes,abords,magasin,maison,sucrerie,cases,fleuve").split(",")
SEUL = lit("--seul", "")
T0 = time.time()

# ------------------------------------------------------------------ matières
MATIERES, NOMS, FAITS = {}, [], {}


def _ajoute(nom, d):
    MATIERES[nom] = d
    NOMS.append(nom)
    return len(NOMS) - 1


def _facteur(f):
    """Ce que M_BTexture applique à la teinte pour une photo en gris=1."""
    im = bpy.data.images.load(str(f), check_existing=False)
    im.scale(64, 64)
    a = np.array(im.pixels[:], np.float32).reshape(-1, 4)[:, :3]
    bpy.data.images.remove(im)
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return .5 + .95 * float((a @ np.array((.35, .5, .15), np.float32)).mean())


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
SAULE = feuille("f_fv_saule", (.120, .170, .040), (.180, .230, .065), .45, (.40, .50, .10), balance=7.0)
LIERRE = feuille("f_fv_lierre", (.028, .062, .012), (.070, .110, .028), .35, (.30, .42, .08), balance=.3, fremir=.15)
FL_J = feuille("f_fleur_fv_jaune", (.60, .42, .012), (.70, .52, .03), .6)
FL_M = feuille("f_fleur_fv_mauve", (.22, .10, .45), (.34, .17, .55), .6)
ECORCE = tex("fv_ecorce", "jolcham_oak_bark_01", (.085, .065, .048), 1.0, gris=1.)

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
VITRE = uni("fv_vitre", (.012, .018, .020), .06, .25)
NOIR = uni("fv_noir", (.006, .006, .006), .8)
DRAP = uni("fv_drap", (.30, .28, .22), .85)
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


PARQUET = fane("fv_parquet_use", "gd_parquet", (.25, .20, .165), .35, .25, .5, 1.3)
M_SALON = fane("fv_papier_salon", "gd_papier_salon", (.52, .62, .52), .25, .6)
M_MANGER = fane("fv_papier_manger", "gd_papier_manger", (.58, .42, .36), .30, .65)
M_HALL = fane("fv_papier_hall", "gd_papier_hall", (.66, .63, .54), .35, .5)
PLATRE = tex("fv_platre_vieux", "damaged_plaster", (.50, .48, .42), .35, crasse=.3)
MOULURE = tex("fv_moulure_vieille", "white_planks_clean", (.52, .50, .43), .8, .6, crasse=.55)
MIROIR = uni("fv_miroir", (.055, .068, .066), .34, .45)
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
def monde(B, a, b, mat):
    """Boîte à UV en mètres projetées selon la face : les textures gardent leur échelle."""
    x0, y0, z0 = a
    x1, y1, z1 = b
    F = (([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], 0, 2), ([(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)], 0, 2),
         ([(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], 1, 2), ([(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], 1, 2),
         ([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], 0, 1), ([(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)], 0, 1))
    for V, u, v in F:
        B.faces(V, [(0, 1, 2, 3)], [[(p[u], p[v]) for p in V]], mat)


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


def troue(a0, a1, z0, z1, trous):
    coupes = sorted({a0, a1, *[v for c, w, _, _ in trous for v in (c - w / 2, c + w / 2) if a0 < v < a1]})
    for u, v in zip(coupes[:-1], coupes[1:]):
        m, z = (u + v) / 2, z0
        for zb, zt in sorted((zb, zt) for c, w, zb, zt in trous if abs(m - c) < w / 2):
            if zb > z + .005:
                yield u, v, z, min(zb, z1)
            z = max(z, zt)
        if z1 > z + .005:
            yield u, v, z, z1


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


def lierre_mur(B, g, axe, fixe, sens, a0, a1, z0, hmax, n=2200):
    """Lierre collé à un mur : plaques qui montent, plus denses en bas."""
    germes = [(g.uniform(a0, a1), g.uniform(z0, z0 + hmax)) for _ in range(8)] + [(g.uniform(a0, a1), z0) for _ in range(6)]
    for _ in range(n):
        u, z = germes[g.randrange(len(germes))]
        u += g.gauss(0, .28)
        z = max(z0, z + g.gauss(0, .34))
        if not (a0 <= u <= a1):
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
def grille_terrain(nom, x0, y0, pas, n=100):
    k = int(n / pas)
    xs, ys = x0 + np.arange(k + 1) * pas, y0 + np.arange(k + 1) * pas
    GX, GY = np.meshgrid(xs, ys)
    Z, C, T, Bo = PL.relief(GX, GY)
    V = np.c_[GX.ravel(), GY.ravel(), Z.ravel()]
    M = np.c_[C.ravel(), T.ravel(), Bo.ravel()]
    m = k + 1
    i = (np.arange(k)[:, None] * m + np.arange(k)[None]).ravel()
    F = np.c_[i, i + 1, i + m + 1, i + m]
    # jupes au bord des carreaux : pas de jour entre deux finesses
    bords = [np.arange(m), np.arange(m - 1, m * m, m), np.arange(m * m - 1, m * m - m - 1, -1), np.arange(m * (m - 1), -1, -m)]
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
    col = np.c_[M[F.ravel()], np.ones(F.size)]
    ecrit(nom, B, True, col)


def lot_terrain():
    i = 0
    for x0 in range(int(PL.X0), int(PL.X1), 100):
        for j, y0 in enumerate(range(int(PL.Y0), int(PL.Y1), 100)):
            pres = y0 < 170 and y0 + 100 > -340
            au_bord = y0 <= float(PL.route(x0 + 50)) < y0 + 100          # la rangée de la route : fossés et talus au mètre
            grille_terrain(f"fv_sol_{(x0 - int(PL.X0)) // 100}_{j}", x0, y0, 1.0 if au_bord else 2.0 if pres else 4.0)
    # au-delà de la carte, derrière le mur de cyprès : un sol plat, sinon on voit le vide entre les troncs
    B = Bois()
    for x0, x1, y0, y1 in ((-40000, 40000, -40000, PL.Y0), (-40000, PL.X0, PL.Y0, -60), (PL.X1, 40000, PL.Y0, -60)):
        B.faces([(x0, y0, -.55), (x1, y0, -.55), (x1, y1, -.55), (x0, y1, -.55)], [(0, 1, 2, 3)], [((x0, y0), (x1, y0), (x1, y1), (x0, y1))], SOL)
    ecrit("fv_sol_loin", B, True, np.tile((0., 0., 0., 1.), (12, 1)))
    # la route : ruban bombé, coupé en tronçons de 200 m
    for k, xa in enumerate(range(int(PL.X0), int(PL.X1), 200)):
        B = Bois()
        xs = np.arange(xa, xa + 200.1, 2.0)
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
        for i in range(17):
            y = -1.35 + 2.7 * (i + g.random() * .8) / 17
            x = g.gauss(0, .14)
            h = g.uniform(1.0, 1.5) if jeune else g.uniform(2.15, 2.95)
            m = TIGE_V if g.random() < .35 else TIGE
            q = tige(B, g, (x, y, 0), h, CANNE_J if jeune else m, .013 if jeune else g.uniform(.017, .024), (g.gauss(0, .22), g.gauss(0, .2)))
            for j in range(8 if jeune else 9):
                t = .18 + .80 * j / 8.5 + g.uniform(-.03, .03)
                sec = not jeune and t < .42
                a = g.uniform(0, 6.283)
                lame(B, q(min(t, .98)), a, g.uniform(.65, 1.15) * (1 - .25 * max(0, t - .75) * 4), g.uniform(.020, .033),
                     g.uniform(.35, .7) if sec else g.uniform(.75, 1.25), g.uniform(2.3, 3.0) if sec else g.uniform(1.4, 2.5), CANNE_S if sec else CANNE_J if jeune else CANNE, 5, g.uniform(-.7, .7))
            for j in range(3):                                          # le plumet du sommet, droit
                lame(B, q(.97), g.uniform(0, 6.283), g.uniform(.55, .9), .024, g.uniform(1.25, 1.5), g.uniform(.3, 1.0), CANNE_J if jeune else CANNE, 4)
        ecrit(nom, B)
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
            B.tube(P, [.13, .09, .06, .03, .015], ECORCE, 6)
            for j in range(1, 5):
                for _ in range(10):
                    bouts.append(P[j - 1] + (P[j] - P[j - 1]) * g.random() + np.array((g.gauss(0, .35), g.gauss(0, .35), g.uniform(-.1, .2))))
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
    if h > l:                                                          # portrait : fond sombre, buste, visage
        plaque(-L, L, -H, H, .025, SOMBRE)
        plaque(-L * .62, L * .62, -H, -H * .25, .028, ENCRE)
        def ovale(ca, cb, ra, rb, d, mat):
            for t in range(12):
                a0, a1 = t * math.tau / 12, (t + 1) * math.tau / 12
                pan(B, [p(ca, cb, d), p(ca + ra * math.cos(a0), cb + rb * math.sin(a0), d), p(ca + ra * math.cos(a1), cb + rb * math.sin(a1), d)], mat, True)
        ovale(0, H * .24, L * .36, H * .34, .030, TOILE_CHEVEUX)          # chevelure, visage, col, yeux
        ovale(0, H * .16, L * .25, H * .26, .032, TOILE_CHAIR)
        ovale(0, -H * .12, L * .11, H * .10, .0315, TOILE_CHAIR)
        for a in (-L * .09, L * .09):
            ovale(a, H * .21, L * .035, H * .02, .034, ENCRE)
        ovale(0, H * .06, L * .08, H * .012, .034, TOILE_CHEVEUX)
        pan(B, [p(-L * .24, -H * .2, .033), p(0, -H * .44, .033), p(L * .24, -H * .2, .033)], DRAP, True)
    else:                                                              # paysage : ciel, lisière, eau
        plaque(-L, L, -H * .05, H, .025, TOILE_CIEL)
        plaque(-L, L, -H, -H * .05, .025, TOILE_EAU)
        for i in range(14):
            a = -L + (i + .5) * l / 14
            hh = g.uniform(.12, .5) * H * (1.6 if i < 4 or i > 10 else .8)
            plaque(a - l / 24, a + l / 24, -H * .08, -H * .08 + hh, .028 + i * 1e-4, TOILE_BOIS)


def rideau(B, g, x, y, z0, z1, l, n, dechire=0.):
    """Pan d'étoffe à plis, pendu devant le mur (face vers n)."""
    nx, ny = n
    u = (-ny, nx)
    m = 14
    bas = [z0 + dechire * g.uniform(0, 1.0) + g.uniform(0, .04) for _ in range(m + 1)]
    def p(i, z):
        a = (i / m - .5) * l
        d = .07 + .045 * math.sin(i * 2.2) + g.uniform(-.004, .004)
        return (x + u[0] * a + nx * d, y + u[1] * a + ny * d, z)
    H = [p(i, z1) for i in range(m + 1)]
    Bs = [p(i, bas[i]) for i in range(m + 1)]
    for i in range(m):
        pan(B, [Bs[i], Bs[i + 1], H[i + 1], H[i]], RIDEAU, True)
    B.tube([(x - u[0] * (l / 2 + .1) + nx * .08, y - u[1] * (l / 2 + .1) + ny * .08, z1 + .02),
            (x + u[0] * (l / 2 + .1) + nx * .08, y + u[1] * (l / 2 + .1) + ny * .08, z1 + .02)], .018, LAITON, 8)


def amenagement(B, g):
    """Ce qui reste accroché et posé : portraits, paysages, rideaux fanés aux pignons, tapis, piano droit du hall."""
    xi, yi = MX - .26, MY - .26
    for s in (-1, 1):                                                  # pignons : de part et d'autre de la cheminée et au-dessus
        n = (-s, 0)
        if s > 0:
            tableau(B, g, s * (xi - .33), 0, ZP + 2.25, .95, .62, n)
        else:                                                          # trumeau piqué au-dessus de la cheminée du salon
            mx_ = s * (xi - .33)
            monde(B, (mx_ - .0, -.62, ZP + 1.5), (mx_ + .045, .62, ZP + 3.02), LAITON)
            monde(B, (mx_ + .045, -.52, ZP + 1.6), (mx_ + .05, .52, ZP + 2.92), MIROIR)
            monde(B, (mx_ + .045, -.74, ZP + 3.02), (mx_ + .06, .74, ZP + 3.10), SOMBRE)
        tableau(B, g, s * xi, -1.75, ZP + 2.0, .55, .75, n, g.uniform(-.02, .02))
        tableau(B, g, s * xi, 1.75, ZP + 2.0, .55, .75, n, g.uniform(-.09, .09))
        tableau(B, g, s * xi, -4.85, ZP + 1.9, .9, .62, n)
        for y in (-3.2, 3.2):
            for c, d in ((-.82, 0.), (.82, .9 if (s, y) == (1, 3.2) else 0.)):
                rideau(B, g, s * xi, y + c, ZP + .06 + (.0 if d == 0 else 1.0), ZP + 3.12, .42, n, d * .5)
    for x in (-7.4, -4.6, 4.6, 7.4):                                   # hauts rideaux fanés aux portes-fenêtres, devant et derrière
        for y, n in ((-yi, (0, 1)), (yi, (0, -1))):
            for c in (-.78, .78):
                pendu = g.random() < .16
                rideau(B, g, x + c, y, ZP + (.9 if pendu else .03), ZP + 3.3, .40, n, .5 if pendu else 0.)
    for x0, x1, y0, y1 in ((-8.0, -4.4, -.9, 2.5), (4.5, 7.9, -1.3, 2.4)):          # tapis : bordure, champ, médaillon
        for k, (r, mat) in enumerate(((0.0, RIDEAU), (.18, TAPIS_B), (.34, RIDEAU), (.5, TAPIS_C))):
            z = ZP + .004 + k * .0015
            pan(B, [(x0 + r, y0 + r, z), (x1 - r, y0 + r, z), (x1 - r, y1 - r, z), (x0 + r, y1 - r, z)], mat)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for k, (rx, ry, mat) in enumerate(((.75, 1.0, TAPIS_B), (.45, .62, RIDEAU), (.2, .28, TAPIS_B))):
            z = ZP + .012 + k * .0015
            pan(B, [(cx - rx, cy, z), (cx, cy - ry, z), (cx + rx, cy, z), (cx, cy + ry, z)], mat)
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
    lierre_mur(B, g, 0, -MY - .01, -1, -MX, -MX + 2.4, ZP, 5.5, 2600)
    lierre_mur(B, g, 1, -MX - .01, -1, -MY, -1.5, ZP, 6.5, 3200)
    lierre_mur(B, g, 1, MX + .01, 1, 2.0, MY, ZP, 3.5, 1200)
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
    # cheminées et manteaux
    for x, s in ((-xi, 1), (xi, -1)):
        for y in (.0,):
            fx = x + s * .02
            def bx(d0, d1, ya, yb, za, zb, m):
                monde(B, (min(fx + s * d0, fx + s * d1), y + ya, za), (max(fx + s * d0, fx + s * d1), y + yb, zb), m)
            bx(0, .42, -1.0, -.55, ZP, ZP + 1.35, MOULURE), bx(0, .42, .55, 1.0, ZP, ZP + 1.35, MOULURE)
            bx(0, .42, -1.0, 1.0, ZP + 1.0, ZP + 1.35, MOULURE), bx(0, .52, -1.15, 1.15, ZP + 1.35, ZP + 1.43, SOMBRE)
            bx(0, .05, -.55, .55, ZP, ZP + 1.0, NOIR), bx(0, .72, -.85, .85, ZP, ZP + .04, BRIQUE_SOL)
            bx(0, .3, -.85, .85, ZP + 1.43, zs, ENDUIT)
            for k in range(3):
                B.tube([(fx + s * .2, y - .35 + k * .12, ZP + .1 + k * .03), (fx + s * .25, y + .3 - k * .1, ZP + .12 + k * .03)], .045, SOMBRE, 6)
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
    def drap(cx, cy, lx, ly, h, seed):
        r = random.Random(seed)
        nx, ny = 36, 28
        P = {}
        for i in range(nx + 1):
            for j in range(ny + 1):
                u, v = i / nx * 2 - 1, j / ny * 2 - 1
                bord = max(abs(u), abs(v))
                chute = min(1.0, max(0.0, (bord - .62) / .38))
                pli = .030 * math.sin(u * 7 + v * 3 + seed) + .016 * math.sin(v * 8 + u * 3)
                z = h * (1 - chute ** 1.6) + pli * (1 - chute) + .004 * r.random() + (.14 * math.exp(-((u - .2) ** 2 + (v + .3) ** 2) * 6))
                evase = 1 + chute * (.10 + .07 * math.sin(13 * math.atan2(v, u) + seed))
                P[i, j] = (cx + u * lx / 2 * evase, cy + v * ly / 2 * evase, ZP + max(.012, z))
        for i in range(nx):
            for j in range(ny):
                pan(B, [P[i, j], P[i + 1, j], P[i + 1, j + 1], P[i, j + 1]], DRAP, True)
    drap(-6.6, -3.6, 2.2, 1.0, .9, 3)
    drap(-4.2, 3.6, 1.1, 1.1, 1.15, 5)
    drap(7.2, 4.3, 1.5, .8, 1.35, 8)
    drap(5.0, -4.3, 1.0, 1.0, .85, 11)
    B.tube([(-8.6, -2.0, ZP + .14), (-8.6, 1.0, ZP + .14)], .14, VERT, 12)          # tapis roulé
    amenagement(B, random.Random(47))
    for y in (-.6, 1.6):                                                              # lustre tombé du hall : chaîne seule
        pass
    B.tube([(0, 0, zs), (0, 0, zs - .7)], .012, FER, 5)
    B.tourne(0, 0, [(zs - .72, .02), (zs - .78, .18), (zs - .9, .05)], LAITON, 16)
    for k in range(9):                                                                # vaisselle et feuillets sur le parquet
        x, y = g.uniform(3.4, 8.4), g.uniform(-4.8, 4.8)
        B.tourne(x, y, [(ZP, .10), (ZP + .012, .12), (ZP + .02, .002)], MOULURE, 16)
    for k in range(60):
        x, y, a_ = g.uniform(-8.8, 8.8), g.uniform(-5.6, 5.6), g.uniform(0, 3.1)
        if abs(abs(x) - 2.6) > .5:
            dx, dy = .11 * math.cos(a_), .11 * math.sin(a_)
            pan(B, [(x - dx, y - dy, ZP + .004 + k * 1e-5), (x + dy * .7, y - dx * .7, ZP + .005), (x + dx, y + dy, ZP + .006), (x - dy * .7, y + dx * .7, ZP + .005)], DRAP)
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
    g, B = random.Random(64), Bois()                                  # caveaux hors sol
    for i, x in enumerate((-10.5, -6.6, -2.8, 2.9, 6.9, 10.6)):
        for j, y in enumerate((-7.0, -1.5, 4.5)):
            if (i * 3 + j) % 7 == 3:
                continue
            l, L, h = g.uniform(1.0, 1.5), g.uniform(2.0, 2.4), g.uniform(.9, 1.7)
            m = g.choice((CHAUX, CHAUX, ENDUIT, BRIQUE_V))
            dx, dy = x + g.uniform(-.4, .4), y + g.uniform(-.3, .3)
            monde(B, (dx - l / 2 - .1, dy - L / 2 - .1, -.1), (dx + l / 2 + .1, dy + L / 2 + .1, .18), BRIQUE_V)
            monde(B, (dx - l / 2, dy - L / 2, .18), (dx + l / 2, dy + L / 2, .18 + h), m)
            monde(B, (dx - l / 2 - .07, dy - L / 2 - .07, .18 + h), (dx + l / 2 + .07, dy + L / 2 + .07, .18 + h + .1), m)
            z = .28 + h
            for yy in (dy - L / 2 - .02, dy + L / 2 + .02):
                pan(B, [(dx - l / 2, yy, z), (dx + l / 2, yy, z), (dx, yy, z + .32)], m, True)
            pan(B, [(dx - l / 2 - .04, dy - L / 2 - .04, z), (dx - l / 2 - .04, dy + L / 2 + .04, z), (dx, dy + L / 2 + .04, z + .34), (dx, dy - L / 2 - .04, z + .34)], m, True)
            pan(B, [(dx, dy - L / 2 - .04, z + .34), (dx, dy + L / 2 + .04, z + .34), (dx + l / 2 + .04, dy + L / 2 + .04, z), (dx + l / 2 + .04, dy - L / 2 - .04, z)], m, True)
            B.boite((dx - .3, dy + L / 2, .5), (dx + .3, dy + L / 2 + .025, .5 + min(.7, h * .6)), PIERRE)
            texte(B, g.choice(("Famille Thibodeaux", "Famille Arnaud", "M. Delorme", "Famille Roussel", "A. Guidry", "Famille Batiste")), (dx, dy + L / 2 + .03, .85), (0, 1, 0), .075, ENCRE)
            if g.random() < .6:
                cz = z + .34
                B.boite((dx - .025, dy + L / 2 - .1, cz), (dx + .025, dy + L / 2 - .05, cz + .5), FER), B.boite((dx - .15, dy + L / 2 - .1, cz + .3), (dx + .15, dy + L / 2 - .05, cz + .35), FER)
            if g.random() < .5:
                feuillage(B, g, (dx, dy + L / 2 + .25, .25), (.18, .12, .09), 60, [FL_J, HERBE, FL_M], (.03, .07))
    ecrit("fv_caveaux", B)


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
    coque(.35, 1.25, 17.3, 4.6, BLANC, 7)
    B.tube([(-17.3, -4.62, .5), (10.3, -4.62, .5)], .09, ROUGE, 8), B.tube([(-17.3, 4.62, .5), (10.3, 4.62, .5)], .09, ROUGE, 8)
    for z0, L, l in ((1.25, 11.5, 3.5), (4.45, 9.5, 3.0)):
        monde(B, (-L, -l, z0), (L - 1.5, l, z0 + 2.7), BLANC)
        for x in np.arange(-L + .9, L - 2.2, 1.35):
            for s in (-1, 1):
                B.boite((x - .28, s * l - .02, z0 + .75), (x + .28, s * l + .02, z0 + 2.05), FENETRE if g.random() < .7 else VITRE)
                B.boite((x - .34, s * l - .04, z0 + 2.05), (x + .34, s * l + .04, z0 + 2.2), BOISERIE)
        monde(B, (-L - 3.2, -l - 1.3, z0 + 2.7), (L + 1.5, l + 1.3, z0 + 2.88), BLANC)
        monde(B, (-L - 3.0, -l - 1.2, z0 - .02), (L + 1.3, l + 1.2, z0 + .05), PLANCHER)
        for x in np.arange(-L - 2.8, L + 1.4, 1.9):
            for s in (-1, 1):
                B.tube([(x, s * (l + 1.15), z0), (x, s * (l + 1.15), z0 + 2.7)], .05, BOISERIE, 6)
                B.tube([(x, s * (l + 1.15), z0 + 2.45), (x + .4, s * (l + 1.15), z0 + 2.7)], .025, BOISERIE, 4)
        for s in (-1, 1):
            for z in (.55, .95):
                B.tube([(-L - 2.8, s * (l + 1.15), z0 + z), (L + 1.2, s * (l + 1.15), z0 + z)], .035, BOISERIE, 5)
            for x in np.arange(-L - 2.7, L + 1.1, .24):
                B.tube([(x, s * (l + 1.15), z0), (x, s * (l + 1.15), z0 + .95)], .014, BOISERIE, 3)
    monde(B, (2.0, -1.6, 7.33), (6.0, 1.6, 9.5), BLANC)                # timonerie
    for s in (-1, 1):
        B.boite((2.3, s * 1.6 - .02, 8.1), (5.7, s * 1.6 + .02, 9.1), FENETRE)
    B.boite((5.98, -1.3, 8.1), (6.03, 1.3, 9.1), FENETRE)
    monde(B, (1.6, -2.0, 9.5), (6.5, 2.0, 9.68), ROUGE)
    for y in (-1.9, 1.9):                                              # les deux cheminées couronnées
        B.tube([(8.2, y, 4.4), (8.2, y, 14.2)], .55, NOIR, 20)
        B.tube([(8.2, y, 14.2), (8.2, y, 14.55)], .72, NOIR, 20)
        for k in range(12):
            a = 2 * math.pi * k / 12
            B.tube([(8.2 + .7 * math.cos(a), y + .7 * math.sin(a), 14.5), (8.2 + .92 * math.cos(a), y + .92 * math.sin(a), 15.1)], .06, NOIR, 5)
        B.tube([(8.2 + .56 * math.cos(a), y + .56 * math.sin(a), 13.2) for a in np.linspace(0, 2 * math.pi, 25)], .09, ROUGE, 6, False)
    B.tube([(8.2, -1.9, 12.4), (8.2, 1.9, 12.4)], .07, FER, 6)
    texte(B, "LA BELLE ODILE", (-1.0, -5.0, 4.33), (0, -1, 0), .75, ROUGE)
    texte(B, "LA BELLE ODILE", (-1.0, 5.0, 4.33), (0, 1, 0), .75, ROUGE)
    for s in (-1, 1):
        B.poutre((-17.0, s * 3.4, 1.0), (-20.4, s * 3.4, 1.6), .25, .4, SOMBRE)
    B.tube([(15.0, 0, 1.25), (16.6, 0, 6.5)], .08, BOISERIE, 8)
    ecrit("fv_vapeur", B)
    g, B = random.Random(74), Bois()                                  # la roue à aubes, axe selon y, à l'origine
    for y in (-2.9, -1.0, 1.0, 2.9):
        roue(B, (0, y, 0), 2.6, ROUGE, 10, .1, "y", .09)
        roue(B, (0, y, 0), 1.5, ROUGE, 10, .1, "y", .05)
    for k in range(14):
        a = 2 * math.pi * k / 14
        d = np.array((math.cos(a), 0, math.sin(a)))
        B.poutre(d * 2.55 + (0, -3.0, 0), d * 2.55 + (0, 3.0, 0), .7, .08, ROUGE, haut=tuple(np.cross((0, 1, 0), d)))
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
