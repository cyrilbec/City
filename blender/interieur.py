"""Intérieur de la cathédrale Saint-Louis, placé dans la nef de la ville.

La coque est celle de references/cathedrale_st_louis/modele/build_coque.py, qui la lit dans plan_modelisation.json :
ce module l'appelle sans la recopier, place le résultat au seuil de la porte principale (repère de la nef de
cathedral.py : y = 0,5, z = 0,5 ; X du plan = s, Y du plan = d) et le rogne à l'enveloppe de la ville (murs,
toits, façade, tours), pour que rien ne sorte du bâtiment. Sans le dossier references/, la nef reste vide.
"""
import importlib.util
import itertools
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

import cathedral as C

DOSSIER = Path(__file__).resolve().parent.parent / "references" / "cathedrale_st_louis"
SCRIPT = DOSSIER / "modele" / "build_coque.py"
NOM = "Interieur_cathedrale"
SEUIL = (.5, .5)                  # (y, z) du seuil du plan dans le repère de la nef : revers de la façade, dessus du socle
MARGE = .05                       # jeu sous les toits de la ville
SOL = .003                        # le damier au-dessus du socle de la nef (même hauteur sinon)
RETIRES = ("COQ_mur_fond_entree",)            # mur d'entrée du plan (hypothèse) : remplacé par la façade et son revers (cathedral.entree)

# Enveloppe de la ville, dans le repère de la nef (valeurs de cathedral.py)
HR = C.FAITAGE - C.CORNICHE
EGOUT = 12.8 + .45                # nave() : bord des pans de toit
MUR_X = 12.8 - .35 - .01          # nave() : murs latéraux à ±12,8, embrasures de 0,35
FOND = C.NEF - .4 - .01           # nave() : chevet, embrasures de 0,4
FACADE = .5 - .001                # centre() : façade de 0,5 d'épaisseur devant la nef
TRAVEE = .85 + .01                # side_bay() : mur des travées latérales à d = 0,85
TOURS = [(s * 12., 2.35, 2.78 + .03) for s in (-1, 1)]      # corner_tower() : centre, rayon de l'octogone
CLOCHER = (-3.07, 3.07, .3, 6.3, 19.6 - MARGE)               # bell_tower() : emprise et pied, au-dessus du toit plat


def _pentes():
    """Demi-espaces n·p <= c sous les pans et la croupe du toit."""
    k, kh = HR / EGOUT, HR / (C.CROUPE - 1.4)
    top = C.CORNICHE + HR - MARGE
    return [((k, 0, 1), top), ((-k, 0, 1), top), ((0, -kh, 1), C.CORNICHE - 1.4 * kh - MARGE)]


def _boite(s0, s1, y0, y1, z0, z1):
    return [((1, 0, 0), s1), ((-1, 0, 0), -s0), ((0, 1, 0), y1), ((0, -1, 0), -y0), ((0, 0, 1), z1), ((0, 0, -1), -z0)]


def _octogone(cs, cd, r, z0=-2., z1=60.):
    a = r * math.cos(math.pi / 8)
    plans = [((math.cos(t), math.sin(t), 0), a + math.cos(t) * cs + math.sin(t) * cd) for t in (math.pi / 4 * k for k in range(8))]
    return plans + [((0, 0, 1), z1), ((0, 0, -1), -z0)]


PIECES = [                        # réunies : nef sous les toits, bande d'égout côté façade, avant-corps sous son toit plat
    _boite(-MUR_X, MUR_X, TRAVEE, FOND, -1, 60) + _pentes(),
    _boite(-MUR_X, MUR_X, TRAVEE, FOND, -1, C.CORNICHE - MARGE),
    _boite(-C.AVANT + .01, C.AVANT - .01, FACADE, C.VOUTE0, -1, C.L3_PLAT - MARGE),
]
CREUX = [_octogone(*t) for t in TOURS] + [_boite(*CLOCHER, 60)]        # ôtés


def _dedans(plans, p, e=1e-6):
    return all(Vector(n).dot(p) <= c + e for n, c in plans)


def dans_enveloppe(p):
    """p : point du repère de la nef."""
    return any(_dedans(P, p) for P in PIECES) and not any(_dedans(P, p, -1e-6) for P in CREUX)


def _polyedre(nom, plans, M, col):
    """Objet convexe {p : n·p <= c}, sommets par intersection des plans trois à trois."""
    pts = []
    for (n1, c1), (n2, c2), (n3, c3) in itertools.combinations(plans, 3):
        m = Matrix((n1, n2, n3))
        if abs(m.determinant()) > 1e-9:
            p = m.inverted() @ Vector((c1, c2, c3))
            if _dedans(plans, p):
                pts.append(p)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    h = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[g for g in h["geom_interior"] + h["geom_unused"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nom, me)
    ob.matrix_world = M
    col.objects.link(ob)
    return ob


def _booleen(cible, outil, op):
    m = cible.modifiers.new("rogne", "BOOLEAN")
    m.operation, m.object = op, outil
    m.solver = "EXACT"
    m.use_hole_tolerant = True
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(cible.evaluated_get(dg))
    ancien = cible.data
    cible.modifiers.clear()
    cible.data = me
    bpy.data.meshes.remove(ancien)
    me.name = cible.name


def enveloppe(M, col):
    """Volume intérieur disponible dans la nef de la ville (objet temporaire)."""
    env = _polyedre("TMP_enveloppe", PIECES[0], M, col)
    for k, P in enumerate(PIECES[1:]):
        _booleen(env, o := _polyedre(f"TMP_env{k}", P, M, col), "UNION")
        bpy.data.objects.remove(o)
    for k, P in enumerate(CREUX):
        _booleen(env, o := _polyedre(f"TMP_creux{k}", P, M, col), "DIFFERENCE")
        bpy.data.objects.remove(o)
    return env


def accorder(bc, col, MI):
    """Hypothèses du plan que l'avant-corps de la ville impose de changer (repère du plan, z au sol de la nef).

    Le plafond plat de la tribune (clé de voûte, 22 m) passe au-dessus du toit plat de l'avant-corps (19,8 m dans la
    nef, 19,3 m dans le plan) : il descend juste dessous, et un tympan ferme l'arc de tête de la voûte au-dessus de lui
    (on y verrait sinon le revers du clocher). Emplacement de la fresque d'anges et de David du plan."""
    plan, el = bc.charger_plan()
    g, H = plan["parametres_globaux"], bc.HYPOTHESES
    haut = C.L3_PLAT - MARGE - SEUIL[1]                         # dessus du plafond, sous le toit plat
    ob = col.objects.get("COQ_plafond_tribune")
    if ob:
        ob.matrix_world = Matrix.Translation(MI.to_3x3() @ Vector((0, 0, haut - g["cle_voute_m"] - H["epaisseur_voute"]))) @ ob.matrix_world
        ob["note_ville"] = f"descendu sous le toit plat de l'avant-corps : dessus a {haut:.2f} m (plan : {g['cle_voute_m'] + H['epaisseur_voute']:.2f} m)"
    vo = el["voute_berceau"]
    a, b, zv = vo["dimensions"]["largeur"] / 2, vo["dimensions"]["hauteur"], vo["position"]["z"]
    z0 = haut - H["epaisseur_voute"]                               # sous-face du plafond descendu
    y1 = vo["position"]["y"] - vo["dimensions"]["profondeur"] / 2   # tête de la voûte (y = 6)
    n = H["segments_voute"]
    t0 = math.asin(min(1., (z0 - zv) / (b + .05)))
    arc = [((a + .05) * math.cos(t0 + (math.pi - 2 * t0) * k / n), zv + (b + .05) * math.sin(t0 + (math.pi - 2 * t0) * k / n)) for k in range(n + 1)]
    o = (0, y1, z0)
    ty = bc.objet(col, "COQ_tympan_tribune", bc.bm_prisme(arc, y1 - H["epaisseur_voute"], y1, "Y", o), o, bpy.data.materials["M_stuc_voute"],
                  {"source_json": "voute_berceau", "confiance": "estimé",
                   "note": "tympan de l'arc de tete, au-dessus du plafond de tribune descendu (fresque d'anges et David, non peinte)"})
    ty.matrix_world = MI @ Matrix.Translation(o)


def _charger(script=SCRIPT, nom="build_coque"):
    spec = importlib.util.spec_from_file_location(nom, script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def vitraux_lumineux(col):
    """Dans la ville, les vitraux de la coque ont derrière eux le verre opaque des baies de la ville (ou un mur, ou le
    comble) : ils ne recevraient pas le jour. Leur verre devient émissif (rétroéclairé), à la force du ciel de la mise
    au point multipliée par facteur_lumiere() ; les plombs (alpha nul) restent opaques et sombres."""
    mats = {m for ob in col.objects if ob.type == "MESH" for m in ob.data.materials if m}
    for m in mats:
        if m.name.startswith("M_vitrail"):
            nt = m.node_tree
            tr = next((n for n in nt.nodes if n.type == "BSDF_TRANSPARENT"), None)
            tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
            if tr is None or tex is None:
                continue
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Strength"].default_value = JOUR_VITRAUX * facteur_lumiere()
            nt.links.new(tex.outputs["Color"], em.inputs["Color"])
            for lk in list(tr.outputs[0].links):
                nt.links.new(em.outputs[0], lk.to_socket)
            nt.nodes.remove(tr)
        elif m.name == "M_vitre_claire":                        # fenêtres hautes : ciel couvert derrière le verre
            nt = m.node_tree
            nt.nodes.clear()
            out, em = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (.74, .8, .9, 1.)
            em.inputs["Strength"].default_value = JOUR_VITRAUX * facteur_lumiere() * .9
            nt.links.new(em.outputs[0], out.inputs["Surface"])


def disponible():
    """Vrai si le modèle de l'intérieur est là (la nef sera meublée : le portail reçoit des vantaux ouvrables, blender/portes.py)."""
    return SCRIPT.exists() and (DOSSIER / "plan_modelisation.json").exists()


def build(F, parent, log=print):
    """F : repère de la nef (cathedral.cathedral) ; parent : collection où ranger l'intérieur."""
    if not disponible():
        log("intérieur de la cathédrale : references/cathedrale_st_louis absent, nef vide")
        return None
    bc = _charger()
    col = bc.construire()
    sc = bpy.context.scene
    col.name = NOM
    parent.children.link(col)
    sc.collection.children.unlink(col)
    MF = Matrix.Translation((*F.o[:2], F.o[2])) @ Matrix.Rotation(F.angle, 4, "Z")
    MI = MF @ Matrix.Translation((0, *SEUIL))
    for ob in list(col.objects):
        if ob.name.startswith(RETIRES):
            me = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(me)
            continue
        loc = Vector(ob.location) + (Vector((0, 0, SOL)) if ob.name == "COQ_sol_damier" else Vector())
        ob.matrix_world = MI @ Matrix.Translation(loc)
    accorder(bc, col, MI)
    env = enveloppe(MF, col)
    inv = MF.inverted()
    rognes = []
    for ob in list(col.objects):
        if ob is env:
            continue
        loc = inv @ ob.matrix_world
        if all(dans_enveloppe(loc @ v.co) for v in ob.data.vertices):
            continue
        _booleen(ob, env, "INTERSECT")
        rognes.append(ob.name)
        if not ob.data.polygons:
            me = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(me)
    me = env.data
    bpy.data.objects.remove(env)
    bpy.data.meshes.remove(me)
    # éclairage validé sur les rendus de la coque (references/.../modele/eclairage.py) : lustres, plafonniers des
    # bas-côtés, projecteurs du retable et de la chaire ; puissances ramenées à l'exposition des vues de la ville
    ecl = _charger(DOSSIER / "modele" / "eclairage.py", "eclairage")
    ecl.lampes(col, bc.charger_plan()[0], MI, facteur_lumiere(), "lampe_")
    vitraux_lumineux(col)
    log(f"intérieur de la cathédrale : {len(col.objects)} objets, rognés à l'enveloppe de la ville : {', '.join(rognes) or 'aucun'}")
    return col


# Exposition des vues intérieures de la ville (build_city.shots : entree, orgue ; + HDR avec le ciel photographié),
# fixée par build_city avant la construction. La coque a été mise au point à −0,25 (eclairage.LUMIERE["exposition"]) :
# même rendu si les puissances (lampes, vitraux émissifs) sont multipliées par 2^(−0,25 − EXPOSITION).
EXPOSITION = -2.4
JOUR_VITRAUX = 1.1                # force du ciel vu à travers les vitraux sur les rendus de la coque (LUMIERE["ciel_force"])


def facteur_lumiere():
    return 2 ** (-.25 - EXPOSITION)
