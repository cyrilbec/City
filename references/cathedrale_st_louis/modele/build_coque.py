"""Interieur de la cathedrale Saint-Louis (Nouvelle-Orleans) : coque (phase 1) et mobilier, decor (phase 2).

Phase 1 : sol en damier, bas-cotes, murs, deux ordres de colonnes (basses toscanes sous la galerie, hautes
ioniques sur la galerie), entablements, galeries (plancher, parapet plein, plafond), mur haut de la nef perce des
fenetres hautes, voute en berceau percee de lunettes, tribune et facade d'orgue (buffet et tuyaux).
Phase 2 : bases et chapiteaux, voute peinte, fresques et inscriptions, vitraux, lambris, retable, bancs, lustres,
chaire en coquille, statues, chapelle BVM, niche de sainte Therese, sieges episcopaux, cierges votifs.

Toutes les cotes viennent de ../plan_modelisation.json ; les seules constantes ajoutees sont dans HYPOTHESES
ci-dessous, ou commentees a l'endroit ou elles servent (proportions de detail d'un objet : profils de statues,
de lustres, de bancs...). Textures peintes : textures_peintes.py (numpy, graines fixes, aucun telechargement).

Repere (celui du JSON) : origine au seuil d'entree, X a droite en regardant le sanctuaire,
Y vers le sanctuaire, Z hauteur, metres.

Contraintes venues de blender/interieur.py (projet ville), qui appelle construire() :
  - la collection ne contient que des objets MAILLAGE (ni lampe, ni vide, ni courbe) : pas de lumiere ici, les
    lampes de rendu sont dans rendu_cycles.py ;
  - interieur.py ne garde que la position des objets (pas de rotation ni d'echelle) : toute rotation est
    appliquee au maillage ;
  - il rogne a l'enveloppe de la ville les objets qui en sortent, en remplacant leur maillage : les copies liees
    (meme maillage) sont reservees aux objets loin des murs et des toits (bancs, corps des lustres, vitraux) ;
  - noms prefixes COQ_, materiau M_stuc_voute, fonctions charger_plan, objet, bm_prisme, HYPOTHESES conserves.

Usage en ligne de commande :
  blender -b --factory-startup --python build_coque.py -- --nouveau \
          --save modele/phase1_coque.blend --glb modele/phase1_coque.glb
Dans un Blender ouvert : lancer le script ; il ne touche qu'a la collection COQUE_PHASE1
(qu'il vide et reconstruit), jamais aux autres objets.
"""
import bpy
import bmesh
import importlib.util
import json
import math
import os
import random
import sys

from mathutils import Matrix, Vector

# --------------------------------------------------------------------------- chemins
DOSSIER_REF = r"e:\Cities\CityGame\references\cathedrale_st_louis"
try:
    _ici = os.path.dirname(os.path.abspath(__file__))
    if os.path.isfile(os.path.join(_ici, "..", "plan_modelisation.json")):
        DOSSIER_REF = os.path.normpath(os.path.join(_ici, ".."))
except NameError:
    pass
JSON_PLAN = os.path.join(DOSSIER_REF, "plan_modelisation.json")
DOSSIER_TEX = os.path.join(DOSSIER_REF, "modele", "textures")
SCRIPT_TEX = os.path.join(DOSSIER_REF, "modele", "textures_peintes.py")

NOM_COLLECTION = "COQUE_PHASE1"

# ------------------------------------------------------------- hypotheses ajoutees
# Valeurs absentes du JSON, necessaires pour fermer la coque ou dessiner un detail. A valider.
HYPOTHESES = {
    "epaisseur_mur": 0.6,          # murs exterieurs, murs de fond, murs hauts de la nef
    "epaisseur_voute": 0.3,        # coque de la voute et plafonds
    "segments_voute": 48,          # demi-ellipse
    "segments_colonne": 32,
    "segments_lunette": 24,
    "talon_voute": 0.5,            # coque de voute prolongee sous la naissance (cachee dans l'entablement) : evite les faces coplanaires des booleens
    "garde_corps_tribune": 1.0,    # garde-corps de la tribune, cote nef (y = 6)
    "garde_corps_epaisseur": 0.15, # comme les balustrades de galerie
    "carreau_damier": 0.35,        # repris du champ 'materiau' du sol (0,35 m, estime)
    "damier_repetition": 8,        # carreaux par repetition de la texture du sol (8 x 8 carreaux tous differents)
    "damier_diagonal": True,       # damier pose a 45 degres (photos Cathedral_in_New_Orleans_-_Interior_2011, central_view)
    "marches_estrade": 2,          # description : estrade a deux marches
    "giron_marche": 0.4,
    # phase 2
    "lambris_hauteur": 1.2,        # lambris gris des bas-cotes, sous les vitraux (StLouisCath9Jul07AngelShellBowl)
    "cadre_vitrail": 0.16,         # largeur du chambranle blanc autour des vitraux lateraux
    "petits_bois": (4, 3),         # fenetres hautes : 4 x 3 carreaux (champ 'materiau' du JSON)
    "jeanne_recul": 0.3,           # statue avancee de 0,3 m vers la nef : a x = -5,9 elle traverserait l'entablement bas (face a -5,95)
    "console_statue": 0.35,        # epaisseur des consoles sous les statues murales
    "socle_ange": 0.95,            # socle-colonne gris des anges-benitiers (proportion par rapport aux bancs, AngelShellBowl)
    # abat-voix : 1,7 m de large ; charniere au-dessus de l'estrade ; le haut (4,4 m au-dessus de la nef) reste sous
    # l'entablement bas (4,5 m), comme sur central_view (November_2025_-_13 pour les proportions)
    "chaire_coquille": {"hauteur_charniere": 2.45, "rayon": 0.85, "saillie": 0.4, "lobes": 9},
    # cuve de la chaire (November_2025_-_13, New_Orleans_St_Louis_Cathedral_pulpit ; echelle : appui du garde-corps a ~1 m
    # au-dessus du plancher du predicateur) : pied evase, corps a colonnettes, plancher du predicateur, escalier
    "chaire_cuve": {"rayon": 0.6, "pied": 0.75, "corps": 0.95, "appui": 0.18, "plancher": 0.9, "marches": 6, "giron": 0.28},
    "lustre_tige_rayon": 0.012,
    "texture_px_m": 50,            # resolution de la voute peinte
    "retrait_verre": 0.15,         # verres des vitraux a 0,15 m dans le mur (et non au milieu) : restent dans l'enveloppe
                                   # interieure de la ville (x = +/-12,44), qu'interieur.py ne rogne donc pas (copies liees)
    "tribune_galbe": {                # garde-corps de la tribune (November_2025_-_15) : caisson d'environ 2,2 m de haut
        "demi_largeur": 5.95,         # jusqu'aux colonnes (face a 5,95 m)
        "demi_largeur_galbe": 5.2, "saillie": 0.85, "exposant": 3.0, "avancee": 0.1,
        "z_bas": 4.95, "z_bandeau": 6.15, "z_haut": 7.15, "pas_panneaux": 1.15,
        "horloge_attique": 1.3, "horloge_rayon": 0.42,
        "frise_x": (4.75, 6.4), "frise_z": (12.3, 12.95), "frise_avancee": 1.2,
    },
    "niche_profondeur": 0.22,      # enfoncement de la niche Therese, idem (12,2 + 0,22 < 12,44)
    "niche_plaques_ecart": 1.5,    # plaques Bienville et Jaricot de part et d'autre de la niche (entre deux vitraux)
}


# ------------------------------------------------------------------ utilitaires
def lire_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    args = {"nouveau": False, "save": None, "glb": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--nouveau":
            args["nouveau"] = True
        elif a in ("--save", "--glb") and i + 1 < len(argv):
            args[a[2:]] = argv[i + 1]
            i += 1
        i += 1
    return args


def charger_plan():
    with open(JSON_PLAN, encoding="utf-8") as f:
        plan = json.load(f)
    elements = {e["id"]: e for e in plan["elements"]}
    return plan, elements


def preparer_collection():
    col = bpy.data.collections.get(NOM_COLLECTION)
    if col is None:
        col = bpy.data.collections.new(NOM_COLLECTION)
        bpy.context.scene.collection.children.link(col)
    else:
        # Rejouable : on ne supprime que ce que ce script a cree.
        for ob in list(col.objects):
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me is not None and me.users == 0:
                bpy.data.meshes.remove(me)
    return col


def principled(mat):
    return next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def entree(node, *noms):
    for nom in noms:
        if nom in node.inputs:
            return node.inputs[nom]
    return None


def materiau(nom, rgb, rugosite=0.5, metal=0.0):
    mat = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    mat.use_nodes = True
    bsdf = principled(mat)
    entree(bsdf, "Base Color").default_value = (*rgb, 1.0)
    entree(bsdf, "Roughness").default_value = rugosite
    entree(bsdf, "Metallic").default_value = metal
    mat.diffuse_color = (*rgb, 1.0)
    return mat


def _vider_noeuds(mat, garder=("BSDF_PRINCIPLED", "OUTPUT_MATERIAL")):
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type not in garder:
            nt.nodes.remove(n)
    return nt


def _regler(node, nom, val):
    if nom in node.inputs:
        node.inputs[nom].default_value = val


def mat_proc(nom, rgb, rugosite=0.5, metal=0.0, genre=None, rgb2=None, echelle=1.0, rug2=None, relief=0.0):
    """Materiau a variation procedurale (ne sort pas en glTF : seule la couleur de base y passe).
    genre : 'bois' (veines), 'marbre' (veines claires), 'enduit' (legere marbrure), 'dore' (dorure usee), None (uni).
    rug2 : rugosite atteinte dans les zones claires du motif (variation de brillance) ;
    relief : force d'un relief (bump) : fil du bois, grain de l'enduit, martelage de la dorure."""
    mat = materiau(nom, rgb, rugosite, metal)
    nt = _vider_noeuds(mat)
    if genre is None:
        return mat
    b = principled(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    el = ramp.color_ramp.elements
    el[0].color = (*(rgb2 or rgb), 1.0)
    el[1].color = (*rgb, 1.0)
    if genre == "bois":                              # fil du bois : bruit etire le long de X (veinage irregulier)
        tex = nt.nodes.new("ShaderNodeTexNoise")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (0.8 * echelle, 22.0 * echelle, 22.0 * echelle)
        _regler(tex, "Scale", 1.0)
        _regler(tex, "Detail", 6.0)
        _regler(tex, "Roughness", 0.62)
        _regler(tex, "Distortion", 1.4)
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        el[0].position, el[1].position = 0.36, 0.64
    else:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        _regler(tex, "Scale", {"marbre": 2.0, "dore": 4.0}.get(genre, 3.0) * echelle)
        _regler(tex, "Detail", 8.0)
        _regler(tex, "Distortion", {"marbre": 0.6, "dore": 0.3}.get(genre, 0.0))
        el[0].position, el[1].position = {"marbre": (0.42, 0.52), "dore": (0.35, 0.68)}.get(genre, (0.3, 0.75))
    nt.links.new((mp.outputs["Vector"] if genre == "bois" else tc.outputs["Object"]), tex.inputs["Vector"])
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], entree(b, "Base Color"))
    if rug2 is not None:                                  # brillance variable : creux ternis, reliefs frottes
        mr = nt.nodes.new("ShaderNodeMapRange")
        _regler(mr, "From Min", el[0].position)
        _regler(mr, "From Max", el[1].position)
        _regler(mr, "To Min", rugosite)
        _regler(mr, "To Max", rug2)
        nt.links.new(tex.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], entree(b, "Roughness"))
    if relief > 0:
        if genre == "bois":
            src = tex.outputs["Fac"]
        else:                                             # grain fin, independant des taches de couleur
            fin = nt.nodes.new("ShaderNodeTexNoise")
            _regler(fin, "Scale", {"enduit": 60.0, "dore": 120.0}.get(genre, 40.0))
            _regler(fin, "Detail", 6.0)
            nt.links.new(tc.outputs["Object"], fin.inputs["Vector"])
            src = fin.outputs["Fac"]
        bp = nt.nodes.new("ShaderNodeBump")
        _regler(bp, "Strength", relief)
        _regler(bp, "Distance", 0.002)
        nt.links.new(src, bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], entree(b, "Normal"))
    return mat


def mat_peint(nom, rgb, rugosite=0.8, metal=0.0, variation=0.07, rgb_creux=None, rug2=None):
    """Polychromie des statues (platre ou bois peint, ou dorure et argenture usees) : couleur legerement inegale
    (bruit), assombrie dans les creux (occlusion ambiante de Cycles : usure et crasse), brillance variable.
    Ne sort pas en glTF au-dela de la couleur de base."""
    mat = materiau(nom, rgb, rugosite, metal)
    nt = _vider_noeuds(mat)
    b = principled(mat)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    _regler(nz, "Scale", 18.0)
    _regler(nz, "Detail", 5.0)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    _regler(ao, "Distance", 0.04)
    ramp = nt.nodes.new("ShaderNodeValToRGB")                  # creux -> couleur sombre
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.35, 0.95
    ramp.color_ramp.elements[0].color = (*(rgb_creux or tuple(0.45 * c for c in rgb)), 1.0)
    ramp.color_ramp.elements[1].color = (*rgb, 1.0)
    nt.links.new(ao.outputs["AO"], ramp.inputs["Fac"])
    var = nt.nodes.new("ShaderNodeMapRange")
    _regler(var, "To Min", 1.0 - variation)
    _regler(var, "To Max", 1.0 + variation)
    nt.links.new(nz.outputs["Fac"], var.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    nt.links.new(ramp.outputs["Color"], mul.inputs[0])
    nt.links.new(var.outputs["Result"], mul.inputs["Scale"])
    nt.links.new(mul.outputs["Vector"], entree(b, "Base Color"))
    if rug2 is not None:
        mr = nt.nodes.new("ShaderNodeMapRange")
        _regler(mr, "To Min", rugosite)
        _regler(mr, "To Max", rug2)
        nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], entree(b, "Roughness"))
    return mat


def mat_emission(nom, rgb, force):
    mat = materiau(nom, rgb, 0.5)
    _vider_noeuds(mat)
    b = principled(mat)
    entree(b, "Emission Color", "Emission").default_value = (*rgb, 1.0)
    entree(b, "Emission Strength").default_value = force
    return mat


def mat_verre(nom, rgb, rugosite=0.02, ior=1.45):
    """Verre (godets de cierges, pampilles) : Principled transmissif."""
    mat = materiau(nom, rgb, rugosite)
    _vider_noeuds(mat)
    b = principled(mat)
    entree(b, "Transmission Weight", "Transmission").default_value = 1.0
    entree(b, "IOR").default_value = ior
    return mat


def mat_vitre(nom, rgb, diffus):
    """Vitre de fenetre : transparente (laisse passer jour et soleil sans refraction), un peu laiteuse."""
    mat = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs[0].default_value = (*rgb, 1.0)
    di = nt.nodes.new("ShaderNodeBsdfDiffuse")
    di.inputs[0].default_value = (0.9, 0.9, 0.88, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = diffus
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(di.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    mat.diffuse_color = (*rgb, 0.4)
    return mat


def image_np(nom, tableau, fichier=None, donnees=False):
    """Image Blender a partir d'un tableau numpy (h, w, 4), enregistree dans modele/textures et empaquetee.
    donnees : rugosite ou normales (espace 'Non-Color')."""
    h, w = tableau.shape[:2]
    img = bpy.data.images.get(nom)
    if img is not None:
        bpy.data.images.remove(img)
    img = bpy.data.images.new(nom, w, h, alpha=True)
    if donnees:
        img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(tableau.astype("float32").ravel())
    chemin = os.path.join(DOSSIER_TEX, (fichier or nom) + ".png")
    os.makedirs(DOSSIER_TEX, exist_ok=True)
    img.filepath_raw = chemin
    img.file_format = "PNG"
    img.save()
    img.filepath = chemin
    img.pack()
    return img


def mat_image(nom, img, rugosite=0.7, metal=0.0):
    mat = materiau(nom, (0.8, 0.8, 0.8), rugosite, metal)
    nt = _vider_noeuds(mat)
    b = principled(mat)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.location = (b.location.x - 350, b.location.y)
    nt.links.new(tex.outputs[0], entree(b, "Base Color"))
    return mat


def nom_vitrail_photo(v, taille):
    """Fichier (sans extension) de la vue v (0 a 9) : photo v % 5 + 1, en miroir si v >= 5 ; taille : lat (bas-cotes) ou gal (galeries). Voir vitraux_photos.py."""
    return f"vitrail_p{v % 5 + 1}{'m' if v >= 5 else ''}_{taille}"


def image_photo(nom):
    """Image d'un vitrail tire d'une photo (modele/textures/<nom>.png, ecrite par vitraux_photos.py), empaquetee."""
    img = bpy.data.images.get(nom)
    if img is None:
        chemin = os.path.join(DOSSIER_TEX, nom + ".png")
        if not os.path.exists(chemin):
            raise FileNotFoundError(f"{chemin} : lancer modele/vitraux_photos.py")
        img = bpy.data.images.load(chemin)
        img.name = nom
        img.pack()
    return img


def mat_vitrail(nom, img):
    """Vitrail : verre colore transparent (couleur de l'image), plombs opaques (alpha = 0)."""
    mat = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    pl = nt.nodes.new("ShaderNodeBsdfDiffuse")
    pl.inputs[0].default_value = (0.02, 0.02, 0.02, 1.0)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Color"], tr.inputs[0])
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(pl.outputs[0], mix.inputs[1])
    nt.links.new(tr.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    mat.diffuse_color = (0.3, 0.4, 0.8, 0.8)
    return mat


def textures():
    spec = importlib.util.spec_from_file_location("textures_peintes", SCRIPT_TEX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def objet(col, nom, bm, origine, mat, meta=None, lisse=False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if lisse:
        for f in bm.faces:
            f.smooth = len(f.verts) == 4
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(nom, me)
    ob.location = origine
    col.objects.link(ob)
    for k, v in (meta or {}).items():
        ob[k] = v
    return ob


def bm_boite(x0, x1, y0, y1, z0, z1, o):
    bm = bmesh.new()
    pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
           (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    v = [bm.verts.new((p[0] - o[0], p[1] - o[1], p[2] - o[2])) for p in pts]
    for idx in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([v[i] for i in idx])
    return bm


def boite(col, nom, x0, x1, y0, y1, z0, z1, mat, meta=None, origine=None):
    """Boite alignee sur les axes ; origine par defaut = centre de l'emprise, a la base."""
    o = origine or ((x0 + x1) / 2, (y0 + y1) / 2, z0)
    return objet(col, nom, bm_boite(x0, x1, y0, y1, z0, z1, o), o, mat, meta)


def emprise(pos, dim):
    """Convention du JSON : position = centre au sol (x, y), z = base."""
    return (pos["x"] - dim["largeur"] / 2, pos["x"] + dim["largeur"] / 2,
            pos["y"] - dim["profondeur"] / 2, pos["y"] + dim["profondeur"] / 2,
            pos["z"], pos["z"] + dim["hauteur"])


def meta_de(el, **extra):
    m = {"source_json": el["id"], "confiance": el.get("confiance", ""),
         "materiau_ref": el.get("materiau", "")}
    m.update(extra)
    return m


def profil_ellipse(a, b, n):
    return [(a * math.cos(math.pi * i / n), b * math.sin(math.pi * i / n)) for i in range(n + 1)]


def polygone_demi_ellipse(a, b, n, z_bas=0.0):
    """Contour ferme (u, z) d'une demi-ellipse pleine ; prolonge sous la naissance si z_bas < 0."""
    pts = profil_ellipse(a, b, n)
    if z_bas < 0:
        pts = pts + [(-a, z_bas), (a, z_bas)]
    return pts


def bm_prisme(contour, t0, t1, axe, o):
    """Prisme plein : contour (u, z) extrude de t0 a t1 selon l'axe 'Y' (u = x) ou 'X' (u = y)."""
    bm = bmesh.new()

    def p(u, z, t):
        x, y = (u, t) if axe == "Y" else (t, u)
        return (x - o[0], y - o[1], z - o[2])
    a = [bm.verts.new(p(u, z, t0)) for u, z in contour]
    b = [bm.verts.new(p(u, z, t1)) for u, z in contour]
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    n = len(contour)
    for k in range(n):
        bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    return bm


def appliquer_booleen(cible, outils, operation):
    """Booleen exact : outils = objets temporaires (lies a la scene), supprimes ensuite."""
    for outil in outils:
        m = cible.modifiers.new("BOOL", "BOOLEAN")
        m.operation = operation
        m.object = outil
        try:
            m.solver = "EXACT"
        except TypeError:
            pass
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(cible.evaluated_get(dg))
    ancien = cible.data
    cible.modifiers.clear()
    cible.data = me
    bpy.data.meshes.remove(ancien)
    me.name = cible.name
    for outil in outils:
        m_ = outil.data
        bpy.data.objects.remove(outil, do_unlink=True)
        bpy.data.meshes.remove(m_)


def uv_cylindre(bm, r, h):
    """UV en metres pour un fut : u = longueur d'arc, v = hauteur (V8 : la photo de marbre garde ses proportions ; les UV de create_cone,
    normalises de 0 a 1, etiraient la texture de 1 a 50)."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        cote = abs(f.normal.z) < 0.5
        a = [math.atan2(lp.vert.co.y, lp.vert.co.x) for lp in f.loops]
        if cote and max(a) - min(a) > math.pi:
            a = [t + 2 * math.pi if t < 0 else t for t in a]
        for lp, t in zip(f.loops, a):
            c = lp.vert.co
            lp[uv].uv = (t * r, c.z) if cote else (c.x, c.y)


def cylindre(col, nom, x, y, z, r, h, mat, meta, seg):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                          radius1=r, radius2=r, depth=h)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, h / 2))
    bm.normal_update()
    uv_cylindre(bm, r, h)
    return objet(col, nom, bm, (x, y, z), mat, meta, lisse=True)


# ------------------------------------------------------------------ phase 2 : outils de modelage
class Geo:
    """Maillage en construction : primitives en coordonnees du plan (ou locales si o = 0), indice de materiau
    courant self.m. Les faces courbes (cylindres, revolutions, spheres) sont lissees."""

    def __init__(self, o=(0.0, 0.0, 0.0)):
        self.bm = bmesh.new()
        self.o = Vector(o)
        self.m = 0

    def _fin(self, faces, lisse=False):
        for f in faces:
            f.material_index = self.m
            if lisse:
                f.smooth = len(f.verts) <= 4
        return faces

    def _p(self, x, y, z):
        return (x - self.o.x, y - self.o.y, z - self.o.z)

    def boite(self, x0, x1, y0, y1, z0, z1):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        pts = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
               (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        v = [self.bm.verts.new(self._p(*p)) for p in pts]
        return self._fin([self.bm.faces.new([v[i] for i in idx]) for idx in
                          [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]])

    def _cone(self, M, r0, r1, h, seg):
        res = bmesh.ops.create_cone(self.bm, cap_ends=True, cap_tris=False, segments=seg,
                                    radius1=r0, radius2=r1, depth=h, matrix=M)
        return self._fin({f for v in res["verts"] for f in v.link_faces}, True)

    def cyl(self, x, y, z0, z1, r0, r1=None, seg=16):
        r1 = r0 if r1 is None else r1
        return self._cone(Matrix.Translation(self._p(x, y, (z0 + z1) / 2)), r0, r1, z1 - z0, seg)

    def segment(self, p0, p1, r, seg=6, r1=None):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        if d.length < 1e-6:
            return []
        q = d.normalized().to_track_quat("Z", "Y")
        M = Matrix.Translation(Vector(self._p(*((p0 + p1) / 2)))) @ q.to_matrix().to_4x4()
        return self._cone(M, r, r if r1 is None else r1, d.length, seg)

    def tube(self, pts, r, seg=6):
        for a, b in zip(pts, pts[1:]):
            self.segment(a, b, r, seg)

    def sphere(self, c, r, seg=12, ech=(1.0, 1.0, 1.0)):
        M = Matrix.Translation(self._p(*c)) @ Matrix.Diagonal((*ech, 1.0))
        res = bmesh.ops.create_uvsphere(self.bm, u_segments=seg, v_segments=max(4, seg // 2), radius=r, matrix=M)
        return self._fin({f for v in res["verts"] for f in v.link_faces}, True)

    def tour(self, x, y, profil, seg=24, ech=(1.0, 1.0), cannelures=0, prof=0.0, phi0=0.0, phi1=None, lisse=True):
        """Solide de revolution : profil [(r, z)] de bas en haut ; ech aplatit la section (x, y) ;
        cannelures : n creux de profondeur relative prof ; phi0, phi1 : secteur seulement (ouvert)."""
        ferme = phi1 is None
        n = seg if ferme else seg + 1
        span = 2 * math.pi if ferme else phi1 - phi0

        def rayon(r, k):
            if cannelures:
                return r * (1 - prof * (0.5 - 0.5 * math.cos(cannelures * (phi0 + span * k / seg))))
            return r
        anneaux = []
        for r, z in profil:
            if r < 1e-6:
                anneaux.append([self.bm.verts.new(self._p(x, y, z))])
            else:
                anneaux.append([self.bm.verts.new(self._p(
                    x + ech[0] * rayon(r, k) * math.cos(phi0 + span * k / seg),
                    y + ech[1] * rayon(r, k) * math.sin(phi0 + span * k / seg), z)) for k in range(n)])
        fs = []
        bouts = range(n) if ferme else range(n - 1)
        for A, B in zip(anneaux, anneaux[1:]):
            if len(A) == 1 and len(B) == 1:
                continue
            for k in bouts:
                k1 = (k + 1) % n
                if len(A) == 1:
                    fs.append(self.bm.faces.new((A[0], B[k], B[k1])))
                elif len(B) == 1:
                    fs.append(self.bm.faces.new((A[k], A[k1], B[0])))
                else:
                    fs.append(self.bm.faces.new((A[k], A[k1], B[k1], B[k])))
        if ferme:
            if len(anneaux[0]) > 1:
                fs.append(self.bm.faces.new(list(reversed(anneaux[0]))))
            if len(anneaux[-1]) > 1:
                fs.append(self.bm.faces.new(anneaux[-1]))
        return self._fin(fs, lisse)

    def prisme(self, contour, t0, t1, axe="Y"):
        """Contour plan extrude : axe 'Y' -> contour (x, z) ; 'X' -> (y, z) ; 'Z' -> (x, y)."""
        def p(u, v, t):
            if axe == "Y":
                return self._p(u, t, v)
            if axe == "X":
                return self._p(t, u, v)
            return self._p(u, v, t)
        A = [self.bm.verts.new(p(u, v, t0)) for u, v in contour]
        B = [self.bm.verts.new(p(u, v, t1)) for u, v in contour]
        fs = [self.bm.faces.new(A), self.bm.faces.new(list(reversed(B)))]
        n = len(contour)
        fs += [self.bm.faces.new((A[k], A[(k + 1) % n], B[(k + 1) % n], B[k])) for k in range(n)]
        return self._fin(fs)

    def tourner(self, angle, centre=(0.0, 0.0, 0.0)):
        """Rotation autour de Z (appliquee au maillage : interieur.py ne garde pas la rotation des objets)."""
        bmesh.ops.rotate(self.bm, verts=self.bm.verts, cent=Vector(centre) - self.o, matrix=Matrix.Rotation(angle, 3, "Z"))


def repere(d, haut=(0.0, 0.0, 1.0)):
    """Base orthonormee (ax, ay, az) avec ax selon d, az au plus pres de 'haut'."""
    ax = Vector(d).normalized()
    h = Vector(haut)
    if abs(ax.dot(h.normalized())) > 0.98:
        h = Vector((0.0, 1.0, 0.0)) if abs(ax.y) < 0.9 else Vector((1.0, 0.0, 0.0))
    ay = h.cross(ax).normalized()
    az = ax.cross(ay).normalized()
    return ax, ay, az


def _fusionner_maillage(G, me, m, lisse=True):
    """Ajoute le maillage 'me' (coordonnees du plan) a la Geo G, avec le materiau m."""
    me.transform(Matrix.Translation(-G.o))
    G.bm.faces.ensure_lookup_table()
    n0 = len(G.bm.faces)
    G.bm.from_mesh(me)
    G.bm.faces.ensure_lookup_table()
    for f in G.bm.faces[n0:]:
        f.material_index = m
        f.smooth = lisse


class Pate:
    """Terre a modeler : formes organiques (corps, visages, plis, plumes) faites de metaballs qui se fondent les unes
    dans les autres, puis converties en maillage et ajoutees a une Geo (vers_geo). Tous les rayons sont des rayons
    visibles, en metres (une boule isolee de rayon d'element r apparait avec un rayon 0,575 r : seuil 0,6, raideur 2)."""
    K = 0.575
    grossier = 1.0           # > 1 : maillage plus grossier (statues vues de loin : retable, attique, niche)

    def __init__(self):
        self.el = []

    def boule(self, c, R, ech=(1.0, 1.0, 1.0), axes=None, neg=False, raideur=2.0):
        """Boule ou ellipsoide (demi-axes R * ech le long des axes donnes, sinon x, y, z)."""
        t = "BALL" if tuple(ech) == (1.0, 1.0, 1.0) else "ELLIPSOID"
        self.el.append((t, Vector(c), R / self.K, tuple(ech), axes, neg, raideur))

    def baton(self, p, q, R, neg=False, raideur=2.0):
        """Capsule de p a q (bouts arrondis), rayon R."""
        p, q = Vector(p), Vector(q)
        d = q - p
        if d.length < 1e-5:
            return self.boule(p, R, neg=neg, raideur=raideur)
        self.el.append(("CAPSULE", (p + q) / 2, R / self.K, (d.length / 2, 1.0, 1.0), repere(d), neg, raideur))

    def membre(self, pts, rayons, pas=None, raideur=2.0):
        """Suite de capsules le long d'une polyligne, rayon interpole d'un point a l'autre (membres effiles)."""
        for (a, ra), (b, rb) in zip(zip(pts, rayons), zip(pts[1:], rayons[1:])):
            a, b = Vector(a), Vector(b)
            n = 1 if abs(ra - rb) < 0.3 * max(ra, rb) else 2               # peu de capsules : pas de perles aux jointures
            for i in range(n):
                t0, t1 = i / n, (i + 1) / n
                self.baton(a.lerp(b, t0), a.lerp(b, t1), ra + (rb - ra) * (t0 + t1) / 2, raideur=raideur)

    def plaque(self, c, longueur, largeur, epaisseur, axe_long, normale, raideur=2.0):
        """Ellipsoide plat (plume, pan d'etoffe) : longueur selon axe_long, epaisseur selon normale."""
        ax = Vector(axe_long).normalized()
        az = Vector(normale)
        az = (az - az.dot(ax) * ax).normalized()
        ay = az.cross(ax)
        self.boule(c, epaisseur / 2, (longueur / epaisseur, largeur / epaisseur, 1.0), (ax, ay, az), raideur=raideur)

    def bloc(self, c, longueur, largeur, epaisseur, axe_long, normale, raideur=2.0):
        """Pave a bords arrondis (metaball CUBE) : pan d'etoffe ou plaque d'armure a bout franc (pas de pointe)."""
        ax = Vector(axe_long).normalized()
        az = Vector(normale)
        az = (az - az.dot(ax) * ax).normalized()
        ay = az.cross(ax)
        e2 = epaisseur / 2
        self.el.append(("CUBE", Vector(c), e2 / self.K, (max(longueur / 2 - e2, 1e-4), max(largeur / 2 - e2, 1e-4), 1e-4),
                        (ax, ay, az), False, raideur))

    def vers_geo(self, G, m, resolution=0.01):
        if not self.el:
            return
        mb = bpy.data.metaballs.new("PATE_tmp")
        mb.resolution = mb.render_resolution = resolution * Pate.grossier
        mb.threshold = 0.6
        for t, c, r, ech, axes, neg, raideur in self.el:
            e = mb.elements.new(type=t)
            e.co, e.radius, e.use_negative, e.stiffness = c, r, neg, raideur
            if t != "BALL":
                e.size_x, e.size_y, e.size_z = ech
            if axes is not None:
                e.rotation = Matrix((axes[0], axes[1], axes[2])).transposed().to_quaternion()
        ob = bpy.data.objects.new("PATE_tmp", mb)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        oe = ob.evaluated_get(dg)
        me = bpy.data.meshes.new_from_object(oe)
        bpy.data.objects.remove(ob)
        bpy.data.metaballs.remove(mb)
        _fusionner_maillage(G, me, m)
        bpy.data.meshes.remove(me)
        self.el = []


def uv_boite(bm, o, echelle=1.0):
    """Projection cubique (1 m = 1 unite UV) : UV utilisables dans Unreal."""
    uv = bm.loops.layers.uv.verify()
    bm.normal_update()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            c = lp.vert.co + o
            lp[uv].uv = ((c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y))
            lp[uv].uv = (lp[uv].uv[0] * echelle, lp[uv].uv[1] * echelle)


def objet_geo(col, nom, G, mats, meta=None, loc=None, uv=None):
    """Objet a partir d'une Geo ; mats = liste (indice = G.m) ; uv = fonction (x, y, z) -> (u, v) ou None (cubique)."""
    bm = G.bm
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if uv is None:
        uv_boite(bm, G.o)
    else:
        lay = bm.loops.layers.uv.verify()
        for f in bm.faces:
            for lp in f.loops:
                lp[lay].uv = uv(*(lp.vert.co + G.o))
    me = bpy.data.meshes.new(nom)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(nom, me)
    ob.location = loc if loc is not None else G.o
    col.objects.link(ob)
    for k, v in (meta or {}).items():
        ob[k] = v
    return ob


def copie_liee(col, nom, src, loc):
    """Copie liee (meme maillage) : reservee aux objets loin de l'enveloppe de la ville (voir en-tete)."""
    ob = bpy.data.objects.new(nom, src.data)
    ob.location = loc
    col.objects.link(ob)
    for k in src.keys():
        ob[k] = src[k]
    return ob


def texte(col, nom, chaine, taille, centre, mat, meta=None, face="-Y", epaisseur=0.012):
    """Lettres en relief (police integree de Blender) converties en maillage, sur un mur.
    face : direction ou regarde le lecteur ('-Y' : texte lu depuis la nef en regardant vers +Y)."""
    cu = bpy.data.curves.new("TMP_texte", "FONT")
    cu.body = chaine
    cu.size = taille
    cu.extrude = epaisseur
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    tmp = bpy.data.objects.new("TMP_texte", cu)
    bpy.context.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(cu)
    rot = {"-Y": Matrix.Rotation(math.pi / 2, 4, "X"),
           "+Y": Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")}[face]
    me.transform(rot)
    me.name = nom
    me.materials.append(mat)
    ob = bpy.data.objects.new(nom, me)
    ob.location = centre
    col.objects.link(ob)
    for k, v in (meta or {}).items():
        ob[k] = v
    return ob


# ------------------------------------------------------------------ construction
def construire():
    plan, el = charger_plan()
    g = plan["parametres_globaux"]
    H = HYPOTHESES
    col = preparer_collection()
    ep, ev = H["epaisseur_mur"], H["epaisseur_voute"]

    xn = g["largeur_nef_m"] / 2            # 6,4 : axe des colonnes / face de la nef
    xm = g["mur_exterieur_x"]              # 12,2 : face interieure du mur exterieur
    L = g["longueur_totale_m"]             # 62
    z_nais = g["naissance_voute_m"]        # 13,5
    z_cle = g["cle_voute_m"]               # 22
    z_plaf_gal = g["plafond_galerie_m"]    # 12,3 : sous-face du plafond des galeries
    y_trib = plan["travees"]["zone_entree_tribune"]["a"]          # 6
    z_toit_nef = z_cle + ev

    # Materiaux : couleurs relevees sur les photos (AgX), variation procedurale legere
    M = {
        "mur": mat_proc("M_mur_creme", (0.82, 0.74, 0.56), 0.85, genre="enduit", rgb2=(0.78, 0.70, 0.52), relief=0.08),
        # murs des bas-cotes : jaune plus soutenu que la nef (November_2025_-_13, central_view, AngelShellBowl)
        "mur_bas_cote": mat_proc("M_mur_jaune", (0.84, 0.67, 0.36), 0.85, genre="enduit", rgb2=(0.79, 0.62, 0.33), relief=0.08),
        # murs des galeries (au-dessus du sol des galeries) : creme clair, B/R 0,60 a 0,66 sur les photos (le jaune soutenu est celui des bas-cotes)
        "mur_galerie": mat_proc("M_mur_galerie", (0.80, 0.73, 0.55), 0.85, genre="enduit", rgb2=(0.76, 0.69, 0.52), relief=0.08),
        "marbre": mat_proc("M_marbre_blanc", (0.80, 0.77, 0.68), 0.35, genre="enduit", rgb2=(0.76, 0.73, 0.64), rug2=0.5),
        "stuc": materiau("M_stuc_voute", (0.86, 0.80, 0.66), 0.7),
        "bois_peint": mat_proc("M_bois_peint", (0.85, 0.81, 0.70), 0.6),
        "balustre": mat_proc("M_balustre_blanc", (0.90, 0.88, 0.82), 0.5),
        "tapis": mat_proc("M_tapis_rouge", (0.38, 0.03, 0.04), 0.95, genre="enduit", rgb2=(0.32, 0.02, 0.03), echelle=8),
        "dore": mat_proc("M_stuc_dore", (0.95, 0.72, 0.36), 0.28, 1.0, genre="dore", rgb2=(0.84, 0.62, 0.30), rug2=0.36,
                         relief=0.06),     # dorure frottee : reflets inegaux, creux brunis
        "orgue": mat_proc("M_orgue_facade", (0.88, 0.83, 0.66), 0.6),
        "etain": materiau("M_tuyaux_etain", (0.80, 0.79, 0.76), 0.22, 1.0),
        "plafond": mat_proc("M_plafond_galerie", (0.88, 0.87, 0.84), 0.8),
        "entablement": mat_proc("M_entablement", (0.86, 0.81, 0.68), 0.6),
        "vitre": mat_vitre("M_vitre_claire", (0.92, 0.94, 0.92), 0.12),
    }
    sol = el["sol_damier"]
    T = textures()
    coul, rug, nrm = T.damier(H["damier_repetition"])
    M["sol"] = mat_damier(image_np("T_damier", coul, "damier_couleur"), image_np("T_damier_rugosite", rug, "damier_rugosite", True),
                          image_np("T_damier_normale", nrm, "damier_normale", True))

    # ---- Sol en damier (plan, dessus a z = 0, UV : 1 repetition = n x n carreaux tous differents ; pose a 45 degres)
    x0, x1, y0, y1, _, _ = emprise(sol["position"], sol["dimensions"])
    bm = bmesh.new()
    v = [bm.verts.new((x - 0, y - sol["position"]["y"], 0)) for x, y in
         [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]]
    f = bm.faces.new(v)
    uv = bm.loops.layers.uv.new("UVMap")
    rep = H["damier_repetition"] * H["carreau_damier"]
    for lp in f.loops:
        x, y = lp.vert.co.x, lp.vert.co.y + sol["position"]["y"]
        if H["damier_diagonal"]:
            x, y = (x + y) / math.sqrt(2), (y - x) / math.sqrt(2)
        lp[uv].uv = (x / rep, y / rep)
    objet(col, "COQ_sol_damier", bm, (0, sol["position"]["y"], 0), M["sol"],
          meta_de(sol, carreau_m=H["carreau_damier"], note="dessus du sol a z=0 ; damier a 45 degres (photos)"))

    # ---- Murs exterieurs (bas-cotes), de y = -ep a L + ep, jusqu'au-dessus du plafond des galeries
    for cote, nom in ((-1, "gauche"), (1, "droit")):
        a, b = sorted((cote * xm, cote * (xm + ep)))
        boite(col, f"COQ_mur_exterieur_{nom}", a, b, -ep, L + ep, 0, z_plaf_gal + ev, M["mur_bas_cote"],
              meta_de(el[f"bas_cote_{nom}"], note="mur exterieur, epaisseur hypothese"))

    # ---- Murs de fond : entree (y<0) et sanctuaire (y>L) ; partie nef haute + parties bas-cotes
    for nom, ya, yb in (("entree", -ep, 0.0), ("sanctuaire", L, L + ep)):
        boite(col, f"COQ_mur_fond_{nom}_nef", -(xn + ep), xn + ep, ya, yb, 0, z_toit_nef + ev,
              M["mur"], meta_de(el["nef"], note="mur de fond, hypothese"))
        for cote, c in ((-1, "gauche"), (1, "droit")):
            a, b = sorted((cote * (xn + ep), cote * (xm + ep)))
            boite(col, f"COQ_mur_fond_{nom}_{c}", a, b, ya, yb, 0, z_plaf_gal + ev, M["mur_bas_cote"],
                  meta_de(el[f"bas_cote_{c}"], note="mur de fond, hypothese"))

    # ---- Plafonds plats des galeries (instances du JSON)
    gpl = el["galeries_plafond"]
    for p in gpl["instances"]:
        x0, x1, y0, y1, z0, z1 = emprise(p, gpl["dimensions"])
        boite(col, f"COQ_galerie_plafond_{'gauche' if p['x'] < 0 else 'droit'}",
              x0, x1, y0, y1, z0, z1, M["plafond"], meta_de(gpl))

    # ---- Colonnes basses (toscanes) et hautes (ioniques) : instances du JSON
    for cle, suffixe, mat in (("colonnes_basses", "bas", M["marbre"]), ("colonnes_hautes", "haut", M["marbre"])):
        cc = el[cle]
        r, h = cc["dimensions"]["largeur"] / 2, cc["dimensions"]["hauteur"]
        compte = {"G": 0, "D": 0}
        for p in sorted(cc["instances"], key=lambda q: (q["x"], q["y"])):
            cote = "G" if p["x"] < 0 else "D"
            compte[cote] += 1
            cylindre(col, f"COQ_colonne_{suffixe}_{cote}{compte[cote]:02d}", p["x"], p["y"], p["z"],
                     r, h, mat, meta_de(cc), H["segments_colonne"])

    # ---- Entablements bas (sous la galerie) et haut (naissance de la voute)
    for cle in ("entablement_bas", "entablement_haut"):
        en = el[cle]
        for p in en["instances"]:
            x0, x1, y0, y1, z0, z1 = emprise(p, en["dimensions"])
            boite(col, f"COQ_{cle}_{'gauche' if p['x'] < 0 else 'droit'}",
                  x0, x1, y0, y1, z0, z1, M["entablement"], meta_de(en))

    # ---- Galeries : planchers et parapets pleins (instances du JSON)
    gp = el["galeries_plancher"]
    for p in gp["instances"]:
        x0, x1, y0, y1, z0, z1 = emprise(p, gp["dimensions"])
        boite(col, f"COQ_galerie_plancher_{'gauche' if p['x'] < 0 else 'droit'}",
              x0, x1, y0, y1, z0, z1, M["bois_peint"], meta_de(gp))
    gb = el["galeries_balustrade"]
    for p in gb["instances"]:
        x0, x1, y0, y1, z0, z1 = emprise(p, gb["dimensions"])
        boite(col, f"COQ_galerie_parapet_{'gauche' if p['x'] < 0 else 'droit'}",
              x0, x1, y0, y1, z0, z1, M["balustre"], meta_de(gb, note="parapet plein"))

    # ---- Mur haut de la nef (tympans des lunettes), perce des fenetres hautes
    mh, fh = el["mur_haut_nef"], el["fenetres_hautes"]
    fd = fh["dimensions"]
    for p in mh["instances"]:
        cote = -1 if p["x"] < 0 else 1
        nom = "gauche" if cote < 0 else "droit"
        x0, x1, y0, y1, z0, z1 = emprise(p, mh["dimensions"])
        fen = sorted((q for q in fh["instances"] if (q["x"] < 0) == (cote < 0)), key=lambda q: q["y"])
        zf0 = min(q["z"] for q in fen)
        zf1 = zf0 + fd["hauteur"]
        meta = meta_de(mh, note="perce des fenetres hautes")
        boite(col, f"COQ_mur_haut_nef_{nom}_bas", x0, x1, y0, y1, z0, zf0, M["mur"], meta)
        boite(col, f"COQ_mur_haut_nef_{nom}_haut", x0, x1, y0, y1, zf1, z1, M["mur"], meta)
        ya = y0
        for k, q in enumerate(fen):
            yb = q["y"] - fd["profondeur"] / 2
            boite(col, f"COQ_mur_haut_nef_{nom}_trumeau_{k + 1:02d}", x0, x1, ya, yb, zf0, zf1, M["mur"], meta)
            ya = q["y"] + fd["profondeur"] / 2
        boite(col, f"COQ_mur_haut_nef_{nom}_trumeau_{len(fen) + 1:02d}", x0, x1, ya, y1, zf0, zf1, M["mur"], meta)
    # vitrages (minces, au milieu de l'epaisseur du mur)
    for q in fh["instances"]:
        cote = -1 if q["x"] < 0 else 1
        xc = cote * (xn + ep / 2)
        boite(col, f"COQ_fenetre_haute_{'G' if cote < 0 else 'D'}_{q['y']:05.2f}",
              xc - 0.02, xc + 0.02, q["y"] - fd["profondeur"] / 2, q["y"] + fd["profondeur"] / 2,
              q["z"], q["z"] + fd["hauteur"], M["vitre"], meta_de(fh))

    # ---- Fermetures laterales (hypotheses)
    for cote, nom in ((-1, "gauche"), (1, "droit")):
        a, b = sorted((cote * xn, cote * (xn + ep)))
        # zone de la tribune (y 0-6) : mur du plafond des galeries au plafond plat de la tribune
        boite(col, f"COQ_mur_haut_tribune_{nom}", a, b, 0, y_trib, z_plaf_gal, z_toit_nef + ev,
              M["mur"], meta_de(el["tribune_orgue"], note="hypothese : plafond plat au-dessus de la tribune"))
        # sanctuaire : separation pleine nef / bas-cote au-dela de la derniere colonne, jusqu'a l'entablement haut
        cb = el["colonnes_basses"]
        y_der = max(q["y"] for q in cb["instances"]) + cb["dimensions"]["profondeur"] / 2
        z_eh = el["entablement_haut"]["instances"][0]["z"]
        gs = el.get("galeries_sanctuaire")
        if gs is None:
            boite(col, f"COQ_mur_sanctuaire_{nom}", a, b, y_der, L, 0, z_eh, M["mur"],
                  meta_de(el["sanctuaire_estrade"], confiance="estimé",
                          note="hypothese : sanctuaire ferme lateralement au-dela de la derniere colonne"))
        else:   # pilier carre (appui de la chaire), travee ouverte, puis mur jusqu'au fond (galeries_sanctuaire)
            boite(col, f"COQ_mur_sanctuaire_{nom}", a, b, y_der, gs["baie_y"][0], 0, z_eh, M["mur"],
                  meta_de(gs, note="pilier carre entre la derniere colonne et la travee ouverte du sanctuaire"))
            boite(col, f"COQ_mur_sanctuaire_{nom}_fond", a, b, gs["baie_y"][1], L, 0, z_eh, M["mur"],
                  meta_de(gs, note="mur entre la travee ouverte et le fond du sanctuaire"))

    # ---- Voute en berceau (demi-ellipse) percee de lunettes : booleens exacts
    vo, lu = el["voute_berceau"], el["lunettes"]
    a = vo["dimensions"]["largeur"] / 2
    b = vo["dimensions"]["hauteur"]
    yv0 = vo["position"]["y"] - vo["dimensions"]["profondeur"] / 2
    yv1 = vo["position"]["y"] + vo["dimensions"]["profondeur"] / 2
    zv = vo["position"]["z"]
    n = H["segments_voute"]
    o = (0, vo["position"]["y"], zv)
    hw, mt = lu["profil"]["demi_ouverture_m"], lu["profil"]["montee_m"]
    nl = H["segments_lunette"]
    # coque pleine exterieure
    pz = lambda pts: [(u, z + zv) for u, z in pts]     # profils relatifs -> absolus
    ob = objet(col, "COQ_voute_berceau",
               bm_prisme(pz(polygone_demi_ellipse(a + ev, b + ev, n, -H["talon_voute"])), yv0, yv1, "Y", o), o, M["stuc"],
               meta_de(vo, a=a, b=b, naissance=zv, y0=yv0, y1=yv1, lunettes=len(lu["instances"])), lisse=True)
    # coques exterieures des lunettes (du mur vers l'axe, jusqu'au-dela de leur rencontre avec la voute)
    x_in = a * math.sqrt(max(0.0, 1 - ((mt + ev) / b) ** 2)) - 0.5
    tmp_union, tmp_vide = [], []
    for q in lu["instances"]:
        s = 1 if q["x"] > 0 else -1
        ext = [(q["y"] + u, z) for u, z in polygone_demi_ellipse(hw + ev, mt + ev, nl, -0.3)]
        t0, t1 = sorted((s * x_in, s * (xn + 0.05)))
        tmp_union.append(objet(col, "TMP_lunette_ext", bm_prisme(pz(ext), t0, t1, "X", o), o, M["stuc"]))
        vide = [(q["y"] + u, z) for u, z in polygone_demi_ellipse(hw, mt, nl, -1.0)]
        t0, t1 = sorted((0.0, s * (xn + 0.2)))
        tmp_vide.append(objet(col, "TMP_lunette_vide", bm_prisme(pz(vide), t0, t1, "X", o), o, M["stuc"]))
    appliquer_booleen(ob, tmp_union, "UNION")
    vide_nef = objet(col, "TMP_voute_vide", bm_prisme(pz(polygone_demi_ellipse(a, b, n, -1.0)),
                                                       yv0 - 1, yv1 + 1, "Y", o), o, M["stuc"])
    appliquer_booleen(ob, [vide_nef] + tmp_vide, "DIFFERENCE")
    for f_ in ob.data.polygons:
        f_.use_smooth = False
    pin = profil_ellipse(a, b, n)

    # ---- Diaphragme a y = 6 : ferme les ecoincons entre la voute et le plafond de la tribune
    bm = bmesh.new()
    ox, oy, oz = 0, yv0, zv
    # contour : rectangle exterieur puis intrados (de gauche a droite par le haut)
    contour = [(xn + ep, 0.0), (xn + ep, z_toit_nef + ev - zv), (-(xn + ep), z_toit_nef + ev - zv),
               (-(xn + ep), 0.0)] + [(x, z) for x, z in reversed(pin)]
    av = [bm.verts.new((x, -ev, z)) for x, z in contour]
    face = bm.faces.new(av)
    ext = bmesh.ops.extrude_face_region(bm, geom=[face])
    nv = [g_ for g_ in ext["geom"] if isinstance(g_, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=nv, vec=(0, ev, 0))
    objet(col, "COQ_diaphragme_tribune", bm, (ox, oy, oz), M["stuc"],
          meta_de(vo, confiance="estimé", note="hypothese : arc de tete de la voute cote tribune"))

    # ---- Plafond plat au-dessus de la tribune (y 0 - 6), sous-face = cle de voute
    boite(col, "COQ_plafond_tribune", -(xn + ep), xn + ep, 0, y_trib - ev, z_cle, z_toit_nef,
          M["stuc"], meta_de(el["tribune_orgue"], confiance="estimé",
                             note="hypothese : la voute ne couvre pas la tribune"))

    # ---- Tribune de l'orgue : plancher + garde-corps cote nef
    tr = el["tribune_orgue"]
    x0, x1, y0, y1, z0, z1 = emprise(tr["position"], tr["dimensions"])
    boite(col, "COQ_tribune_plancher", x0, x1, y0, y1, z0, z1, M["bois_peint"], meta_de(tr))
    # garde-corps : caisson galbe, voir tribune_detail (phase 2)

    # ---- Facade d'orgue : buffet et tuyaux de facade (tourelles du JSON), sinon bloc simple
    og = el["orgue_facade"]
    if "tuyaux" in og:
        orgue(col, og, M)
    else:
        x0, x1, y0, y1, z0, z1 = emprise(og["position"], og["dimensions"])
        boite(col, "COQ_orgue_facade", x0, x1, y0, y1, z0, z1, M["orgue"], meta_de(og))

    # ---- Estrade du sanctuaire (marches en avant, cote nef)
    es = el["sanctuaire_estrade"]
    x0, x1, y0, y1, z0, z1 = emprise(es["position"], es["dimensions"])
    nm, gm = H["marches_estrade"], H["giron_marche"]
    for k in range(nm):
        boite(col, f"COQ_estrade_marche_{k + 1}", x0, x1, y0 + k * gm, y1, z0,
              z0 + (k + 1) * (z1 - z0) / nm, M["tapis"],
              meta_de(es, note="marches : hypothese (2 marches, giron 0,4 m)"))

    # ================================================================ phase 2
    M.update(materiaux_phase2())
    ornements_colonnes(col, el, M)
    voute_peinte(col, plan, el, M, T, ob)
    fresques(col, el, M, T)
    lambris(col, plan, el, M)
    vitraux(col, el, M, T)
    retable(col, el, M)
    bancs(col, el, M)
    lustres(col, el, M)
    if "drapeaux" in el:
        drapeaux(col, el, M)
    tribune_detail(col, el, M)
    if "galeries_sanctuaire" in el:
        sanctuaire_galeries(col, el, M)
    chaire(col, el, M)
    font_baptismal(col, el, M)
    statues(col, el, M)
    chapelle_bvm(col, el, M, T)
    niche_therese(col, el, M)
    sieges(col, el, M)
    cierges(col, el, M)
    moulures_interieur(col, plan, el, M)
    return col


def moulures_interieur(col, plan, el, M):
    """Moulures (entablements, corniches a denticules, parapets, voute, plafonds des galeries, murs) : modele/moulures.py, qui prend
    les fonctions de ce module (module charge sans etre inscrit dans sys.modules par blender/interieur.py : on lui passe un espace de noms)."""
    import types
    ici = os.path.dirname(os.path.abspath(__file__))
    if ici not in sys.path:
        sys.path.insert(0, ici)
    import moulures
    moulures.construire(types.SimpleNamespace(**globals()), col, plan, el, M)


def mat_damier(img, img_rug=None, img_nrm=None):
    """Marbre poli du sol : couleur, rugosite (canal vert, montage reconnu par l'export glTF) et carte de normales."""
    mat = bpy.data.materials.get("M_sol_damier") or bpy.data.materials.new("M_sol_damier")
    mat.use_nodes = True
    nt = _vider_noeuds(mat)
    bsdf = principled(mat)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.location = (bsdf.location.x - 350, bsdf.location.y)
    nt.links.new(tex.outputs[0], entree(bsdf, "Base Color"))
    entree(bsdf, "Roughness").default_value = 0.12   # marbre poli
    if img_rug is not None:
        tr = nt.nodes.new("ShaderNodeTexImage")
        tr.image = img_rug
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tr.outputs[0], sep.inputs[0])
        nt.links.new(sep.outputs[1], entree(bsdf, "Roughness"))
    if img_nrm is not None:
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = img_nrm
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = 1.0
        nt.links.new(tn.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], entree(bsdf, "Normal"))
    mat.diffuse_color = (0.45, 0.45, 0.45, 1.0)
    return mat


def orgue(col, og, M):
    """Buffet (corps bas, tourelles, couronnements) et tuyaux de facade, d'apres og['tuyaux'].

    Chaque tourelle : centre x, largeur, nombre de tuyaux, plus grand tuyau (au milieu) et decroissance
    vers les bords ; pieds des tuyaux a og['tuyaux']['pied_z'] ; le couronnement de chaque tourelle
    coiffe son plus grand tuyau."""
    tu = og["tuyaux"]
    pos, dim = og["position"], og["dimensions"]
    x0, x1, y0, y1, z0, _ = emprise(pos, dim)
    yt = y1 - tu["retrait_front_m"]                     # axe des tuyaux, en retrait de la face avant
    zp = tu["pied_z"]
    cour = tu["couronnement_m"]
    meta_b = meta_de(og, note="buffet : proportions estimees")
    # corps bas du buffet, derriere les tuyaux
    boite(col, "COQ_orgue_buffet_corps", x0, x1, y0, yt - 0.35, z0, z0 + tu["hauteur_corps_m"], M["orgue"], meta_b)
    bm, fut = bmesh.new(), bmesh.new()
    o = (pos["x"], yt, zp)

    def boite_bm(cible, a, b, c, d, e, f):
        pts = [(a, c, e), (b, c, e), (b, d, e), (a, d, e), (a, c, f), (b, c, f), (b, d, f), (a, d, f)]
        v = [cible.verts.new((p[0] - o[0], p[1] - o[1], p[2] - o[2])) for p in pts]
        for idx in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            cible.faces.new([v[i] for i in idx])

    for t in tu["tourelles"] + tu.get("plates_faces", []):
        xc, w, n, hmax, pas = t["x"], t["largeur"], t["nombre"], t["plus_grand_m"], t["decroissance_m"]
        haut = zp + hmax
        # fond et montants de la tourelle, couronnement
        boite_bm(bm, xc - w / 2, xc + w / 2, yt - 0.45, yt - 0.3, z0, haut)
        for s in (-1, 1):
            boite_bm(bm, xc + s * w / 2 - (0.18 if s > 0 else 0), xc + s * w / 2 + (0.18 if s < 0 else 0),
                     yt - 0.45, yt + 0.3, z0, haut)
        boite_bm(bm, xc - w / 2 - 0.12, xc + w / 2 + 0.12, yt - 0.5, yt + 0.4, haut, haut + cour)
        boite_bm(bm, xc - w / 2, xc + w / 2, yt - 0.45, yt + 0.3, z0, zp + 0.02)
        # tuyaux : le plus grand au milieu, decroissance reguliere vers les bords
        utile = w - 0.36
        for k in range(n):
            i = abs(k - (n - 1) / 2)
            h = hmax - pas * i
            r = min(utile / n * 0.44, tu["rayon_max_m"] * math.sqrt(h / tu["plus_grand_m"]))
            x = xc - utile / 2 + utile * (k + 0.5) / n
            pied = 0.13 * h
            for ra, rb, za, zb in ((r * 0.25, r, 0.0, pied), (r, r, pied, h)):    # pied conique, corps
                bmesh.ops.create_cone(fut, cap_ends=True, cap_tris=False, segments=16, radius1=ra, radius2=rb,
                                      depth=zb - za, matrix=Matrix.Translation((x - o[0], 0, (za + zb) / 2)))
    objet(col, "COQ_orgue_buffet", bm, o, M["orgue"], meta_b)
    objet(col, "COQ_orgue_tuyaux", fut, o, M["etain"],
          meta_de(og, note="plus grand tuyau 9,8 m (source : utilisateur) ; autres tuyaux estimes"), lisse=True)


# ================================================================== phase 2 : elements
def materiaux_phase2():
    """Couleurs relevees sur les photos de reference (nommees en commentaire)."""
    return {
        "creme_retable": mat_proc("M_retable_creme", (0.86, 0.80, 0.64), 0.45, genre="enduit", rgb2=(0.83, 0.76, 0.60)),
        "laiton": materiau("M_laiton", (0.92, 0.72, 0.42), 0.22, 1.0),                 # lustres (Nov_2025_13)
        "laiton_sombre": materiau("M_laiton_patine", (0.20, 0.15, 0.08), 0.55, 1.0),  # tiges de suspension (central_view)
        "bougie": materiau("M_bougie", (0.93, 0.91, 0.85), 0.4),
        "ampoule": mat_emission("M_ampoule_flamme", (1.0, 0.78, 0.50), 25.0),
        "flamme": mat_emission("M_flamme_cierge", (1.0, 0.62, 0.25), 40.0),
        "bois_banc": mat_proc("M_bois_banc", (0.24, 0.13, 0.055), 0.32, genre="bois", rgb2=(0.19, 0.10, 0.04), rug2=0.5, relief=0.03),   # bancs (AngelShellBowl)
        "acajou": mat_proc("M_acajou", (0.15, 0.05, 0.03), 0.25, genre="bois", rgb2=(0.11, 0.035, 0.02), echelle=1.5, rug2=0.42),  # chaire (Nov_2025_13)
        "lambris": mat_proc("M_lambris_gris", (0.55, 0.58, 0.53), 0.6, genre="enduit", rgb2=(0.50, 0.53, 0.48)),     # Nov_2025_13
        "marbre_gris": mat_proc("M_marbre_gris", (0.32, 0.33, 0.33), 0.25, genre="marbre", rgb2=(0.5, 0.5, 0.5)),     # socles des anges
        "marbre_statue": mat_proc("M_marbre_statue", (0.86, 0.82, 0.74), 0.3, genre="marbre", rgb2=(0.74, 0.70, 0.62), rug2=0.45),
        "marbre_autel": mat_proc("M_marbre_autel", (0.84, 0.80, 0.74), 0.15, genre="marbre", rgb2=(0.66, 0.60, 0.55), rug2=0.3),
        "nappe": materiau("M_nappe_blanche", (0.90, 0.90, 0.88), 0.8),
        "moulure": mat_proc("M_moulure_ocre", (0.70, 0.60, 0.42), 0.6),                 # reliefs du garde-corps de tribune
        "nuee": materiau("M_nuee_gris_bleu", (0.74, 0.76, 0.78), 0.8),                    # nuees du retable (Nov_2025_14)
        "velours": materiau("M_velours_creme", (0.82, 0.74, 0.55), 0.9),
        "moquette_bleue": mat_proc("M_moquette_bleue", (0.16, 0.22, 0.38), 0.95, genre="enduit", rgb2=(0.13, 0.18, 0.32), echelle=8),
        "moquette_bordeaux": mat_proc("M_moquette_bordeaux", (0.30, 0.04, 0.06), 0.95, genre="enduit", rgb2=(0.24, 0.03, 0.05), echelle=8),
        "bleu_niche": materiau("M_fond_bleu_niche", (0.55, 0.70, 0.82), 0.7),             # Shrine_to_Our_Lady
        "argent": mat_peint("M_armure_argent", (0.66, 0.65, 0.62), 0.38, 1.0, 0.08, (0.2, 0.19, 0.17), 0.6),   # Jeanne : argent mat use (JoanA)
        "or_statue": mat_peint("M_or_statue", (0.80, 0.58, 0.27), 0.36, 1.0, 0.08, (0.3, 0.2, 0.08), 0.55),   # dorure des statues
        "rouge": mat_peint("M_peint_rouge", (0.50, 0.07, 0.05), 0.75),          # polychromie mate (platre peint)
        "bleu": mat_peint("M_peint_bleu", (0.10, 0.20, 0.45), 0.75),
        "vert": mat_peint("M_peint_vert", (0.17, 0.36, 0.24), 0.75),
        "brun": mat_peint("M_peint_brun", (0.30, 0.19, 0.11), 0.8),
        "rose": mat_peint("M_peint_rose", (0.58, 0.38, 0.34), 0.75),
        "blanc": mat_peint("M_peint_blanc", (0.84, 0.82, 0.76), 0.75, rgb_creux=(0.5, 0.47, 0.42)),
        "peau": mat_peint("M_carnation", (0.68, 0.54, 0.44), 0.65, variation=0.05, rgb_creux=(0.42, 0.3, 0.24)),
        "verre_bleu": mat_verre("M_verre_bleu", (0.05, 0.12, 0.55), 0.05),               # Votive_Candles (n'est plus utilise : le godet est incolore)
        "verre_godet": mat_verre("M_verre_godet", (0.97, 0.98, 1.0), 0.03, 1.5),         # godets des cierges votifs : verre incolore (correction de l'utilisateur)
        "cire_bleue": mat_proc("M_cire_bleue", (0.01, 0.055, 0.40), 0.32),               # cierge votif bleu cobalt dans le godet (Votive_Candles)
        "cristal": mat_verre("M_cristal", (0.95, 0.95, 0.95), 0.0, 1.5),
        "metal_noir": materiau("M_metal_sombre", (0.05, 0.05, 0.05), 0.4, 1.0),
    }


def ornements_colonnes(col, el, M, suffixe=""):
    """Bases et chapiteaux : toscans (anneau et echine dores, tailloir creme) ; ioniques (volutes dorees).
    Proportions classiques en fonction du rayon du JSON ; dorures d'apres les photos (Sanctuary_and_Galleries)."""
    for cle, nom in (("colonnes_basses", "toscan"), ("colonnes_hautes", "ionique")):
        cc = el[cle]
        r, h = cc["dimensions"]["largeur"] / 2, cc["dimensions"]["hauteur"]
        G = Geo((0, 0, 0))
        GVs = {-1: Geo((0, 0, 0)), 1: Geo((0, 0, 0))}
        for p in cc["instances"]:
            x, y, z = p["x"], p["y"], p["z"]
            GV = GVs[-1 if x < 0 else 1]
            # base : plinthe carree, tore
            G.m = 0
            G.boite(x - 1.25 * r, x + 1.25 * r, y - 1.25 * r, y + 1.25 * r, z, z + 0.25 * r)
            G.tour(x, y, [(0.0, z + 0.25 * r), (1.12 * r, z + 0.25 * r), (1.19 * r, z + 0.30 * r), (1.2 * r, z + 0.36 * r), (1.13 * r, z + 0.42 * r),   # base attique : tore,
                          (1.03 * r, z + 0.44 * r), (0.97 * r, z + 0.47 * r), (0.98 * r, z + 0.52 * r), (1.03 * r, z + 0.55 * r),                      # scotie entre filets,
                          (1.09 * r, z + 0.59 * r), (1.12 * r, z + 0.65 * r), (1.08 * r, z + 0.71 * r), (1.0 * r, z + 0.74 * r), (0.0, z + 0.74 * r)], seg=32)   # tore
            zc = z + h
            if nom == "toscan":
                G.m = 1
                G.tour(x, y, [(0.0, zc - 1.0 * r), (1.04 * r, zc - 1.0 * r), (1.08 * r, zc - 0.95 * r), (1.08 * r, zc - 0.89 * r), (1.03 * r, zc - 0.86 * r),   # astragale du colletin
                              (1.0 * r, zc - 0.82 * r), (1.0 * r, zc - 0.64 * r), (1.04 * r, zc - 0.61 * r), (1.04 * r, zc - 0.57 * r),                          # colletin, filet
                              (1.1 * r, zc - 0.55 * r), (1.19 * r, zc - 0.49 * r), (1.27 * r, zc - 0.42 * r), (1.31 * r, zc - 0.36 * r), (0.0, zc - 0.36 * r)], seg=32)   # echine
                G.m = 0
                G.boite(x - 1.35 * r, x + 1.35 * r, y - 1.35 * r, y + 1.35 * r, zc - 0.35 * r, zc - 0.07 * r)
                G.m = 1
                G.boite(x - 1.4 * r, x + 1.4 * r, y - 1.4 * r, y + 1.4 * r, zc - 0.36 * r, zc - 0.32 * r)                # filet doré sous le tailloir
                G.boite(x - 1.38 * r, x + 1.38 * r, y - 1.38 * r, y + 1.38 * r, zc - 0.07 * r, zc - 0.02 * r)            # doucine dorée
                G.m = 0
                G.boite(x - 1.41 * r, x + 1.41 * r, y - 1.41 * r, y + 1.41 * r, zc - 0.02 * r, zc)
            else:
                G.m = 1
                G.tour(x, y, [(0.0, zc - 0.7 * r), (1.04 * r, zc - 0.7 * r), (1.1 * r, zc - 0.55 * r), (1.15 * r, zc - 0.4 * r),
                              (0.0, zc - 0.4 * r)], seg=32)
                for s in (-1, 1):       # volutes, axe selon X (vues depuis la nef et la galerie)
                    G.segment((x - 1.1 * r, y + s * 1.05 * r, zc - 0.5 * r), (x + 1.1 * r, y + s * 1.05 * r, zc - 0.5 * r), 0.42 * r, 16)
                    G.m = 0
                    G.segment((x - 1.12 * r, y + s * 1.05 * r, zc - 0.5 * r), (x + 1.12 * r, y + s * 1.05 * r, zc - 0.5 * r), 0.16 * r, 12)
                    G.m = 1
                G.boite(x - 1.25 * r, x + 1.25 * r, y - 1.5 * r, y + 1.5 * r, zc - 0.22 * r, zc - 0.10 * r)          # canal des volutes
                G.m = 0
                G.boite(x - 1.3 * r, x + 1.3 * r, y - 1.52 * r, y + 1.52 * r, zc - 0.10 * r, zc - 0.03 * r)          # doucine
                G.boite(x - 1.34 * r, x + 1.34 * r, y - 1.56 * r, y + 1.56 * r, zc - 0.03 * r, zc)                  # tailloir
                # volutes en relief (spirale sur chaque face, deux tours), oves sous l'echine : objet a part (limite de 20000 faces par objet)
                for sg in (-1, 1):
                    for fx in (-1, 1):
                        xs = x + fx * 1.1 * r
                        sp = [(xs, y + sg * 1.05 * r + 0.40 * r * (1 - 0.82 * k / 24) * math.cos(4 * math.pi * k / 24 * fx * sg),
                               zc - 0.5 * r + 0.40 * r * (1 - 0.82 * k / 24) * math.sin(4 * math.pi * k / 24 * fx * sg)) for k in range(25)]
                        GV.m = 1
                        GV.tube(sp, 0.035 * r, 4)
                        GV.m = 0
                        GV.sphere((xs + fx * 0.02 * r, y + sg * 1.05 * r, zc - 0.5 * r), 0.07 * r, 6)                   # oeil
                for k in range(14):
                    f = 2 * math.pi * k / 14
                    GV.m = 1
                    GV.sphere((x + 1.13 * r * math.cos(f), y + 1.13 * r * math.sin(f), zc - 0.55 * r), 0.075 * r, 6, (1, 1, 1.5))
        objet_geo(col, f"COQ_ornements_colonnes_{nom}{suffixe}", G, [M["marbre"], M["dore"]],
                  meta_de(cc, note="bases et chapiteaux : proportions classiques (hypothese), dorures d'apres photos"))
        if nom == "ionique":
            for sg, cote in ((-1, "G"), (1, "D")):
                if GVs[sg].bm.verts:
                    objet_geo(col, f"COQ_ornements_colonnes_volutes{suffixe}_{cote}", GVs[sg], [M["marbre"], M["dore"]],
                              meta_de(cc, note="volutes en spirale et oves des chapiteaux ioniques (photo de l'utilisateur, galeries)"))
                else:
                    GVs[sg].bm.free()


def sanctuaire_galeries(col, el, M):
    """Cotes du sanctuaire ouverts sur les bas-cotes (galeries_sanctuaire du JSON) : une travee de colonnes basses et
    hautes, plancher de galerie prolonge jusqu'au mur du fond, balustrade a balustres (November_2025_-_14,
    November_2025_-_13, Sanctuary_and_Galleries)."""
    gs = el["galeries_sanctuaire"]
    cb, ch = el["colonnes_basses"], el["colonnes_hautes"]
    meta = meta_de(gs)
    inst_b = [{"x": s * abs(cb["instances"][0]["x"]), "y": y, "z": 0} for s in (-1, 1) for y in gs["colonnes_y"]]
    inst_h = [{"x": s * abs(ch["instances"][0]["x"]), "y": y, "z": ch["instances"][0]["z"]} for s in (-1, 1) for y in gs["colonnes_y"]]
    for cle, inst, suf in (("colonnes_basses", inst_b, "bas"), ("colonnes_hautes", inst_h, "haut")):
        cc = el[cle]
        for p in inst:
            cylindre(col, f"COQ_colonne_{suf}_sanctuaire_{'G' if p['x'] < 0 else 'D'}_{p['y']:05.2f}", p["x"], p["y"], p["z"],
                     cc["dimensions"]["largeur"] / 2, cc["dimensions"]["hauteur"], M["marbre"], meta, HYPOTHESES["segments_colonne"])
    ornements_colonnes(col, {"colonnes_basses": {**cb, "instances": inst_b}, "colonnes_hautes": {**ch, "instances": inst_h}}, M,
                       suffixe="_sanctuaire")
    gp = el["galeries_plancher"]
    z0p = gp["instances"][0]["z"] - gp["dimensions"]["hauteur"] / 2
    z1p = z0p + gp["dimensions"]["hauteur"]
    xn = abs(cb["instances"][0]["x"])
    xm = el["bas_cote_droit"]["position"]["x"] + el["bas_cote_droit"]["dimensions"]["largeur"] / 2
    y_fin_nef = gp["instances"][0]["y"] + gp["dimensions"]["profondeur"] / 2
    G = Geo((0, 0, 0))
    B = Geo((0, 0, 0))
    zb0, zb1 = gs["balustrade"]["z"]
    pas = gs["balustrade"]["pas_balustres"]
    for s in (-1, 1):
        G.m = 0
        G.boite(s * xn, s * xm, y_fin_nef, gs["y_fin"], z0p, z1p)                    # plancher
        y0, y1 = gs["baie_y"]
        G.m = 1
        e = 0.18
        G.boite(s * (xn - e), s * (xn + e), y0, y1, zb0, zb0 + 0.14)                    # socle
        G.boite(s * (xn - e - 0.03), s * (xn + e + 0.03), y0, y1, zb1 - 0.12, zb1)     # main courante
        for yd in (y0 + 0.15, y1 - 0.15):
            G.boite(s * (xn - e), s * (xn + e), yd - 0.15, yd + 0.15, zb0, zb1)        # des d'extremite
        nb_ = int((y1 - y0 - 0.5) / pas)
        for k in range(nb_ + 1):
            yb = y0 + 0.25 + (y1 - y0 - 0.5) * k / max(1, nb_)
            za, zt = zb0 + 0.14, zb1 - 0.12
            hh = zt - za
            B.tour(s * xn, yb, [(0.0, za), (0.07, za), (0.07, za + 0.05), (0.045, za + 0.1), (0.075, za + 0.32 * hh),
                                (0.04, za + 0.62 * hh), (0.03, za + 0.82 * hh), (0.05, zt - 0.06), (0.06, zt), (0.0, zt)], seg=12)
    objet_geo(col, "COQ_galeries_sanctuaire", G, [M["bois_peint"], M["balustre"]], meta)
    objet_geo(col, "COQ_balustres_sanctuaire", B, [M["balustre"]], meta)


def voute_peinte(col, plan, el, M, T, ob):
    """Decor peint de la voute (textures_peintes.voute) ; UV calculees sur la coque apres les booleens :
    u = angle sur l'ellipse / pi, v = position le long de la nef."""
    vo, lu = el["voute_berceau"], el["lunettes"]
    a, b = vo["dimensions"]["largeur"] / 2, vo["dimensions"]["hauteur"]
    y0 = vo["position"]["y"] - vo["dimensions"]["profondeur"] / 2
    y1 = vo["position"]["y"] + vo["dimensions"]["profondeur"] / 2
    zv = vo["position"]["z"]
    md = el["medaillon_central"]
    ys_l = sorted({q["y"] for q in lu["instances"]})
    img = image_np("T_voute_peinte", T.voute(a, b, y0, y1, ys_l, lu["profil"]["demi_ouverture_m"], lu["profil"]["montee_m"],
                                             plan["colonnes_y"], md["position"]["y"], md["dimensions"]["largeur"] / 2,
                                             HYPOTHESES["texture_px_m"]), "voute_peinte")
    mat = mat_image("M_voute_peinte", img, 0.75)
    me = ob.data
    lay = me.uv_layers.new(name="UVMap")
    o = ob.location
    for poly in me.polygons:
        for li in poly.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co + o
            th = math.atan2(max(0.0, c.z - zv) / b, c.x / a)
            lay.data[li].uv = (min(1.0, max(0.0, th / math.pi)), (c.y - y0) / (y1 - y0))
    me.materials.clear()
    me.materials.append(mat)
    for poly in me.polygons:
        poly.material_index = 0
    ob["decor"] = "voute peinte : textures/voute_peinte.png (procedural, d'apres les photos)"


def panneau_demi_ellipse(col, nom, y, a, b, z0, mat, meta, face):
    """Panneau plan (epaisseur nulle) en demi-ellipse, dans le plan y, UV = (x + a) / 2a, (z - z0) / b."""
    G = Geo((0, y, z0))
    pts = profil_ellipse(a, b, 48)
    v = [G.bm.verts.new((x, 0, z)) for x, z in pts]
    f = G.bm.faces.new(v if face == "-Y" else list(reversed(v)))
    f.material_index = 0
    sens = 1 if face == "-Y" else -1
    return objet_geo(col, nom, G, [mat], meta, uv=lambda x, yy, z: ((sens * x + a) / (2 * a), (z - z0) / b))


def fresques(col, el, M, T):
    """Fresque de la croisade (mur du sanctuaire), fresque des anges (au-dessus de l'orgue), bandeau EGO SUM."""
    vo = el["voute_berceau"]
    a, b = vo["dimensions"]["largeur"] / 2, vo["dimensions"]["hauteur"]
    for cle, genre, face in (("fresque_arc", "croisade", "-Y"), ("fresque_orgue", "anges", "+Y")):
        fr = el[cle]
        img = image_np(f"T_{cle}", T.fresque(genre, a, b, fr["dimensions"]["largeur"] - 0.8, fr["dimensions"]["hauteur"]), cle)
        mat = mat_image(f"M_{cle}", img, 0.8)
        # le panneau suit l'intrados de la voute (a, b), legerement en retrait pour ne pas la toucher
        panneau_demi_ellipse(col, f"COQ_{cle}", fr["position"]["y"], a - 0.01, b - 0.01, fr["position"]["z"], mat,
                             meta_de(fr, inscription=fr.get("inscription", "")), face)
    ins = el["inscription_sanctuaire"]
    x0, x1, y0, y1, z0, z1 = emprise(ins["position"], ins["dimensions"])
    boite(col, "COQ_bandeau_ego_sum", x0, x1, y0, y1, z0, z1, M["entablement"], meta_de(ins))
    boite(col, "COQ_bandeau_ego_sum_filet", x0, x1, y0 - 0.02, y0, z0 + 0.05, z0 + 0.1, M["dore"], meta_de(ins))
    texte(col, "COQ_inscription_ego_sum", ins["inscription"], 0.45, (0, y0 - 0.015, (z0 + z1) / 2 + 0.03), M["dore"],
          meta_de(ins), "-Y")
    # moulures du bandeau : corniche a denticules au-dessus (sous la fresque), cordon au-dessous
    G = Geo((0, 0, 0))
    G.m = 0
    xe = x1
    zc0, zc1 = z1, el["fresque_arc"]["position"]["z"]
    G.boite(-xe, xe, y0 - 0.06, y1, zc0, zc1)                               # frise de la corniche
    G.boite(-xe, xe, y0 - 0.2, y1, zc1 - 0.08, zc1)                         # larmier
    for k in range(int(2 * xe / 0.2)):
        xd = -xe + 0.2 * (k + 0.25)
        G.boite(xd, xd + 0.1, y0 - 0.14, y0 - 0.06, zc1 - 0.2, zc1 - 0.08)  # denticules
    G.boite(-xe, xe, y0 - 0.1, y1, z0 - 0.12, z0)                           # cordon sous le bandeau
    objet_geo(col, "COQ_entablement_fond_sanctuaire", G, [M["entablement"]],
              meta_de(ins, confiance="estimé", note="corniche a denticules et cordon du bandeau, cotes estimees (Nov_2025_14)"))


def lambris(col, plan, el, M):
    """Lambris gris a panneaux le long des murs des bas-cotes (sous les vitraux), avec cimaise."""
    g = plan["parametres_globaux"]
    xm, L, hl = g["mur_exterieur_x"], g["longueur_totale_m"], HYPOTHESES["lambris_hauteur"]
    nt = el["niche_therese"]
    yn0 = nt["position"]["y"] - nt["dimensions"]["profondeur"] / 2 - 0.25
    yn1 = nt["position"]["y"] + nt["dimensions"]["profondeur"] / 2 + 0.25
    for s, nom in ((-1, "gauche"), (1, "droit")):
        G = Geo((s * xm, L / 2, 0))
        troncons = [(0.0, L)] if s < 0 else [(0.0, yn0), (yn1, L)]
        for ya, yb in troncons:
            G.m = 0
            G.boite(s * xm, s * (xm - 0.03), ya, yb, 0, hl)
            G.boite(s * xm, s * (xm - 0.06), ya, yb, hl - 0.06, hl)          # cimaise
            G.boite(s * xm, s * (xm - 0.05), ya, yb, 0, 0.15)                # plinthe
            k = int((yb - ya) / 1.0)
            for i in range(k):                                              # moulures des panneaux
                yc = ya + (yb - ya) * (i + 0.5) / k
                for dz in (0.3, hl - 0.2):
                    G.boite(s * (xm - 0.03), s * (xm - 0.045), yc - 0.4, yc + 0.4, dz - 0.02, dz)
                for dy in (-0.4, 0.38):
                    G.boite(s * (xm - 0.03), s * (xm - 0.045), yc + dy, yc + dy + 0.02, 0.3, hl - 0.2)
        objet_geo(col, f"COQ_lambris_{nom}", G, [M["lambris"]],
                  {"source_json": f"bas_cote_{nom}", "confiance": "estimé",
                   "note": f"lambris gris des bas-cotes, hauteur {hl} m (hypothese, photos AngelShellBowl et Nov_2025_13)"})


def contour_arc(w, h, z0, n=16):
    """Contour (u, z) d'une baie en plein cintre centree en u = 0 : largeur w, hauteur totale h, base z0."""
    r = w / 2
    zc = z0 + h - r
    pts = [(-r, z0), (r, z0)]
    pts += [(r * math.cos(math.pi * k / n), zc + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    return pts


def vitraux(col, el, M, T):
    """Vitraux lateraux en plein cintre (baies percees dans les murs des bas-cotes, chambranle blanc, verre a
    trois motifs alternes), vitraux bleus du sanctuaire, petits bois des fenetres hautes."""
    H = HYPOTHESES
    ep = H["epaisseur_mur"]
    vl = el["vitraux_lateraux"]
    w, h = vl["dimensions"]["profondeur"], vl["dimensions"]["hauteur"]
    z0 = vl.get("base_z", vl["instances"][0]["z"])
    variantes = {}

    def variante_lat(v):
        """Modele de vitrail d'une des 10 vues (5 photos de l'utilisateur, normales ou en miroir) ; créé à la demande, les autres baies en sont des copies liées."""
        if v not in variantes:
            nom = nom_vitrail_photo(v, "lat")
            mat = mat_vitrail("M_" + nom, image_photo(nom))
            G = Geo((0, 0, 0))
            G.prisme([(u, z - z0) for u, z in contour_arc(w, h, z0, 24)], -0.01, 0.01, "X")
            variantes[v] = objet_geo(col, f"COQ_vitrail_modele_{nom}", G, [mat], meta_de(vl, note="d'apres photos de l'utilisateur (vitraux/)"),
                                     loc=(0, 0, 0), uv=lambda x, y, z: ((y + w / 2) / w, z / h))
        return variantes[v]
    murs = {s: bpy.data.objects[f"COQ_mur_exterieur_{nom}"] for s, nom in ((-1, "gauche"), (1, "droit"))}
    trous = {-1: [], 1: []}
    cadre = Geo((0, 0, 0))
    larg = H["cadre_vitrail"]
    places = set()
    for i, p in enumerate(sorted(vl["instances"], key=lambda q: (q["x"], q["y"]))):
        s = -1 if p["x"] < 0 else 1
        xm = abs(p["x"])
        # baie : traverse le mur
        tmp = Geo((0, 0, 0))
        tmp.prisme([(p["y"] + u, z) for u, z in contour_arc(w, h, z0, 24)], s * (xm - 0.1), s * (xm + ep + 0.1), "X")
        trous[s].append(objet_geo(col, "TMP_baie", tmp, [M["mur"]]))
        # verre au milieu du mur ; le premier objet de chaque variante sert de modele, les autres sont des copies liees
        v = (3 * i) % 10                                    # voisines toujours differentes (5 photos x miroir)
        src = variante_lat(v)
        loc = (s * (xm + H["retrait_verre"]), p["y"], z0)
        nom = f"COQ_vitrail_{'G' if s < 0 else 'D'}_{p['y']:05.2f}"
        if v in places:
            copie_liee(col, nom, src, loc)
        else:
            src.location = loc
            src.name = nom
            src.data.name = f"ME_vitrail_{nom_vitrail_photo(v, 'lat')}"
            places.add(v)
        # chambranle sur la face interieure : deux montants et l'arc
        r = w / 2
        zc = z0 + h - r
        xa, xb = s * xm, s * (xm - 0.05)
        for u in (-1, 1):
            cadre.boite(xa, xb, p["y"] + u * r, p["y"] + u * (r + larg), z0 - 0.08, zc)
        cadre.boite(xa, xb, p["y"] - r - larg, p["y"] + r + larg, z0 - 0.12, z0)          # appui
        n = 16
        for k in range(n):
            a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
            q = [(p["y"] + r * math.cos(a0), zc + r * math.sin(a0)), (p["y"] + (r + larg) * math.cos(a0), zc + (r + larg) * math.sin(a0)),
                 (p["y"] + (r + larg) * math.cos(a1), zc + (r + larg) * math.sin(a1)), (p["y"] + r * math.cos(a1), zc + r * math.sin(a1))]
            cadre.prisme(q, xa, xb, "X")
    for s, ob in murs.items():
        appliquer_booleen(ob, trous[s], "DIFFERENCE")
        ob["note_baies"] = "baies des vitraux lateraux percees (booleen)"
    objet_geo(col, "COQ_vitraux_chambranles", cadre, [M["balustre"]], meta_de(vl, note="chambranles : largeur hypothese"))

    # fenetres des galeries (1er etage) : d'apres photo de l'utilisateur, hautes baies en plein cintre dans le mur exterieur au-dessus des
    # vitraux des bas-cotes, une par travee et par cote (JSON `vitraux_galeries`), memes axes que l'exterieur de la ville (cathedral.nave)
    vg = el.get("vitraux_galeries")
    if vg:
        wg, hg = vg["dimensions"]["profondeur"], vg["dimensions"]["hauteur"]
        zg = vg["base_z"]
        modeles = {}

        def variante_gal(v):
            """Verre des galeries : clair et pale, quelques losanges de couleur (photo de l'utilisateur, premier etage) ; 2 modeles en alternance."""
            if v not in modeles:
                k = v % 2 + 1
                img = image_np(f"T_vitrail_galerie_{k}", T.vitrail_galerie(wg, hg, 21 + k), f"vitrail_galerie_{k}")
                G = Geo((0, 0, 0))
                G.prisme([(u, z - zg) for u, z in contour_arc(wg, hg, zg, 24)], -0.01, 0.01, "X")
                modeles[v] = objet_geo(col, f"COQ_vitrail_galerie_modele_{k}", G, [mat_vitrail(f"M_vitrail_galerie_{k}", img)],
                                       meta_de(vg), loc=(0, 0, 0), uv=lambda x, y, z: ((y + wg / 2) / wg, z / hg))
            return modeles[v]
        trous = {-1: [], 1: []}
        cadre = Geo((0, 0, 0))
        places = set()
        r = wg / 2
        zc = zg + hg - r
        for i, p in enumerate(sorted(vg["instances"], key=lambda q: (q["x"], q["y"]))):
            s = -1 if p["x"] < 0 else 1
            xm = abs(p["x"])
            tmp = Geo((0, 0, 0))
            tmp.prisme([(p["y"] + u, z) for u, z in contour_arc(wg, hg, zg, 24)], s * (xm - 0.1), s * (xm + ep + 0.1), "X")
            trous[s].append(objet_geo(col, "TMP_baie", tmp, [M["mur"]]))
            v = i % 2                                       # deux modeles de verre pale en alternance
            src = variante_gal(v)
            loc = (s * (xm + H["retrait_verre"]), p["y"], zg)
            nom = f"COQ_vitrail_galerie_{'G' if s < 0 else 'D'}_{p['y']:05.2f}"
            if v in places:
                copie_liee(col, nom, src, loc)
            else:
                src.location = loc
                src.name = nom
                src.data.name = f"ME_vitrail_galerie_{v + 1}"
                places.add(v)
            xa, xb = s * xm, s * (xm - 0.05)
            for u in (-1, 1):
                cadre.boite(xa, xb, p["y"] + u * r, p["y"] + u * (r + larg), zg - 0.08, zc)
            cadre.boite(xa, xb, p["y"] - r - larg, p["y"] + r + larg, zg - 0.12, zg)
            n = 16
            for k in range(n):
                a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
                q = [(p["y"] + r * math.cos(a0), zc + r * math.sin(a0)), (p["y"] + (r + larg) * math.cos(a0), zc + (r + larg) * math.sin(a0)),
                     (p["y"] + (r + larg) * math.cos(a1), zc + (r + larg) * math.sin(a1)), (p["y"] + r * math.cos(a1), zc + r * math.sin(a1))]
                cadre.prisme(q, xa, xb, "X")
        for s, ob in murs.items():
            appliquer_booleen(ob, trous[s], "DIFFERENCE")
            ob["note_baies_galeries"] = "baies des fenetres de galerie percees (booleen), d'apres photo de l'utilisateur"
        objet_geo(col, "COQ_vitraux_galeries_chambranles", cadre, [M["balustre"]], meta_de(vg, note="chambranles : largeur hypothese (cadre_vitrail)"))

    # murs des bas-cotes et des galeries : un seul objet par mur, mais deux matieres (jaune soutenu en bas, creme au niveau des galeries) ;
    # le mur est coupe au sol des galeries apres les percements, les faces du dessus passent a M_mur_galerie
    z_gal = el["galeries_plancher"]["instances"][0]["z"]          # dessous du plancher des galeries (5,6 m)
    for nom_mur in [f"COQ_mur_exterieur_{n}" for n in ("gauche", "droit")] + [f"COQ_mur_fond_{n}_{c}" for n in ("entree", "sanctuaire") for c in ("gauche", "droit")]:
        ob = bpy.data.objects.get(nom_mur)
        if ob is None:
            continue
        zl = z_gal - ob.location.z
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zl), plane_no=(0, 0, 1))
        ob.data.materials.append(M["mur_galerie"])
        idx = len(ob.data.materials) - 1
        for f in bm.faces:
            if f.calc_center_median().z > zl:
                f.material_index = idx
        bm.to_mesh(ob.data)
        bm.free()
        ob["note_matieres"] = "faces au-dessus du sol des galeries : M_mur_galerie"

    # vitraux bleus du sanctuaire : baies dans le mur du fond, au-dessus du retable
    vb = el["vitraux_bleus_sanctuaire"]
    dims = vb["dimensions"]
    mur = bpy.data.objects["COQ_mur_fond_sanctuaire_nef"]
    trous = []
    for k, p in enumerate(vb["instances"]):
        x0, x1 = p["x"] - dims["largeur"] / 2, p["x"] + dims["largeur"] / 2
        tmp = Geo((0, 0, 0))
        tmp.boite(x0, x1, p["y"] - 1.0, p["y"] + 1.0, p["z"], p["z"] + dims["hauteur"])
        trous.append(objet_geo(col, "TMP_baie", tmp, [M["mur"]]))
        img = image_np(f"T_vitrail_bleu_{k + 1}", T.vitrail_bleu(dims["largeur"], dims["hauteur"], 30 + k), f"vitrail_bleu_{k + 1}")
        G = Geo((p["x"], p["y"], p["z"]))
        G.boite(x0, x1, p["y"] - 0.01, p["y"] + 0.01, p["z"], p["z"] + dims["hauteur"])
        objet_geo(col, f"COQ_vitrail_bleu_{k + 1}", G, [mat_vitrail(f"M_vitrail_bleu_{k + 1}", img)], meta_de(vb),
                  uv=lambda x, y, z, x0=x0, p=p: ((x - x0) / dims["largeur"], (z - p["z"]) / dims["hauteur"]))
    appliquer_booleen(mur, trous, "DIFFERENCE")

    # fenetres hautes : petits bois (4 x 3 carreaux), cote interieur du vitrage
    fh = el["fenetres_hautes"]
    fd = fh["dimensions"]
    nx, nz = H["petits_bois"]
    xn = abs(fh["instances"][0]["x"])
    G = Geo((0, 0, 0))
    for q in fh["instances"]:
        s = -1 if q["x"] < 0 else 1
        xa, xb = s * (xn + ep / 2 - 0.08), s * (xn + ep / 2 - 0.02)
        ya, yb = q["y"] - fd["profondeur"] / 2, q["y"] + fd["profondeur"] / 2
        za, zb = q["z"], q["z"] + fd["hauteur"]
        for i in range(nx + 1):
            yy = ya + (yb - ya) * i / nx
            G.boite(xa, xb, yy - 0.03, yy + 0.03, za, zb)
        for j in range(nz + 1):
            zz = za + (zb - za) * j / nz
            G.boite(xa, xb, ya, yb, zz - 0.03, zz + 0.03)
    objet_geo(col, "COQ_fenetres_hautes_petits_bois", G, [M["balustre"]], meta_de(fh, note="petits bois 4 x 3 (champ materiau)"))


# ------------------------------------------------------------------ figures sculptees
def _V(x, y, z, k):
    return lambda a, b, c: Vector((x + a * k, y + b * k, z + c * k))


def main_statue(P, poignet, d, l, t, prise=0.0):
    """Main de statue : paume aplatie, doigts groupes en un bloc legerement plie (sillons peu profonds entre eux),
    pouce detache. d : direction de l'avant-bras, l : largeur de la main, t : longueur totale (~0,19 m a 1,8 m).
    prise : 0 main ouverte, 1 main fermee sur un objet."""
    d = Vector(d).normalized()
    l = Vector(l)
    l = (l - l.dot(d) * d).normalized()
    n = d.cross(l)                                   # dos de la main
    w = Vector(poignet)
    P.baton(w - d * (0.05 * t), w + d * (0.05 * t), 0.17 * t)                     # poignet
    c = w + d * (0.24 * t)
    P.plaque(c, 0.5 * t, 0.46 * t, 0.17 * t, d, n)                                 # paume
    pl = (0.35 + 0.45 * prise)
    b = c + d * (0.22 * t)
    m1 = b + (d * math.cos(pl) - n * math.sin(pl)) * (0.2 * t)
    P.plaque(b.lerp(m1, 0.5), 0.3 * t, 0.42 * t, 0.13 * t, m1 - b, n)   # phalanges
    m2 = m1 + (d * math.cos(2 * pl) - n * math.sin(2 * pl)) * (0.17 * t)
    P.plaque(m1.lerp(m2, 0.5), 0.24 * t, 0.38 * t, 0.11 * t, m2 - m1, n)
    for e in (-0.1, 0.0, 0.1):                                                     # sillons entre les doigts
        P.baton(b + l * (e * t) + n * (0.06 * t), m1 + l * (e * t) + n * (0.05 * t), 0.018 * t, neg=True, raideur=1.0)
    pb = w + d * (0.1 * t) + l * (0.2 * t)
    P.membre([pb, pb + d * (0.17 * t) + l * (0.1 * t) - n * (0.06 * t),
              pb + d * (0.3 * t) + l * (0.06 * t) - n * ((0.1 + 0.12 * prise) * t)], [0.08 * t, 0.065 * t, 0.055 * t])


def tete_statue(P, C, f, u, t, feminin=False):
    """Visage modele doucement (plans du front, des pommettes, de la machoire), sans traits soulignes."""
    f = Vector(f).normalized()
    u = Vector(u)
    u = (u - u.dot(f) * f).normalized()
    l = f.cross(u)
    C = Vector(C)

    def q(a, b, c):
        return C + l * (a * t) + f * (b * t) + u * (c * t)
    jw = 0.88 if feminin else 1.0
    A = (l, f, u)
    P.boule(q(0, -0.04, 0.2), t, (0.66, 0.76, 0.8), A)                           # crane
    P.boule(q(0, 0.25, -0.05), t, (0.56, 0.6, 0.55), A)                            # masse du visage
    P.boule(q(0, 0.3, -0.5), t, (0.46 * jw, 0.5, 0.42), A)                         # machoire
    P.boule(q(0, 0.64, -0.78), 0.16 * t * jw, raideur=1.8)                         # menton
    P.boule(q(0, -0.3, -0.25), t, (0.5, 0.48, 0.45), A)                            # occiput
    P.boule(q(0, 0.66, 0.16), t, (0.48, 0.17, 0.11), A, raideur=1.6)               # arcades
    for s in (-1, 1):
        P.boule(q(s * 0.36, 0.52, -0.1), 0.2 * t, raideur=1.6)                    # pommettes
        P.boule(q(s * 0.41 * jw, 0.02, -0.42), 0.2 * t, raideur=1.8)              # branches de la machoire
        P.boule(q(s * 0.27, 0.95, 0.02), t, (0.17, 0.12, 0.11), A, neg=True, raideur=1.0)   # orbites
        P.boule(q(s * 0.27, 0.67, -0.01), t, (0.13, 0.12, 0.08), A, raideur=1.8)   # globes
        P.boule(q(s * 0.27, 0.74, 0.045), t, (0.13, 0.04, 0.03), A, raideur=1.8)  # paupieres
        P.boule(q(s * 0.63, 0.0, -0.1), t, (0.07, 0.14, 0.25), A)                # oreilles
        P.boule(q(s * 0.085, 0.84, -0.34), 0.065 * t, raideur=1.8)                 # ailes du nez
    P.baton(q(0, 0.83, 0.08), q(0, 0.96, -0.29), 0.065 * t, raideur=1.8)           # nez
    P.boule(q(0, 0.94, -0.31), 0.085 * t, raideur=1.8)
    P.boule(q(0, 0.82, -0.5), t, (0.15, 0.055, 0.045), A, raideur=1.6)             # levres
    P.boule(q(0, 0.79, -0.6), t, (0.12, 0.06, 0.045), A, raideur=1.6)
    P.baton(q(-0.12, 0.86, -0.548), q(0.12, 0.86, -0.548), 0.012 * t, neg=True, raideur=1.0)
    return l, f, u


def meches(P, C, f, u, t, n, graine, longueur=1.0, longs=False, barbe=False):
    """Chevelure : calotte posee en retrait du front (ligne des cheveux), boucles peu saillantes a sa surface ;
    longs : nappe dans le dos et meches larges sur les epaules ; barbe : meches sur la machoire et le menton."""
    f, u = Vector(f).normalized(), Vector(u).normalized()
    l = f.cross(u)
    C = Vector(C)
    A = (l, f, u)
    alea = random.Random(graine)

    def q(a, b, c):
        return C + l * (a * t) + f * (b * t) + u * (c * t)
    P.boule(q(0, -0.16, 0.3), t, (0.72, 0.8, 0.78), A)                              # calotte
    P.boule(q(0, -0.42, -0.2), t, (0.6, 0.45, 0.45), A)                             # nuque
    k_ = 0
    while k_ < n:
        d = Vector((alea.uniform(-1, 1), alea.uniform(-1, 1), alea.uniform(-1, 1)))
        if d.length > 1 or d.length < 0.2:
            continue
        d.normalize()
        a, b, c = d.dot(l), d.dot(f), d.dot(u)
        if c < -0.45 or (b > 0.1 and c < 0.7) or (abs(a) > 0.6 and c < 0.2):
            continue
        k_ += 1
        p = q(a * 0.72, -0.16 + b * 0.8, 0.3 + c * 0.78)
        dirm = (-u * 0.6 - f * 0.6 + l * (a * 0.4)).normalized()
        P.plaque(p, 0.34 * t * longueur, 0.24 * t, 0.12 * t, dirm, d, raideur=1.8)
    if longs:
        P.bloc(q(0, -0.55, -0.6), 1.6 * t, 1.25 * t, 0.3 * t, -u - f * 0.25, -f, raideur=1.6)   # nappe dans le dos
        for s in (-1, 1):
            for j, (a0, b0) in enumerate(((0.6, -0.45), (0.66, -0.2))):
                p0 = q(s * a0, b0, 0.25)
                p1 = p0 - u * (1.0 * t) + l * (s * 0.15 * t) - f * (0.08 * t)
                p2 = p1 - u * (0.8 * t) - f * ((0.15 + 0.1 * j) * t)
                P.membre([p0, p1, p2], [0.2 * t, 0.17 * t, 0.12 * t], raideur=1.6)
    if barbe:
        for i in range(16):
            a = alea.uniform(-1.0, 1.0)
            b = alea.uniform(-1.15, -0.5)
            p = C + l * (a * 0.52 * t) + f * ((0.45 + 0.35 * (1 - abs(a))) * t) + u * (b * t)
            P.plaque(p, 0.42 * t, 0.2 * t, 0.12 * t, -u * 0.9 + f * 0.25 - l * (a * 0.2), f + l * a)
        P.baton(C + l * (-0.3 * t) + f * (0.88 * t) + u * (-0.36 * t), C + l * (0.3 * t) + f * (0.88 * t) + u * (-0.36 * t), 0.06 * t)


def pli(P, haut, bas, larg, ep, normale, creux=True, raideur=1.6):
    """Pli de drape tombant d'un point d'appui : arete (fuseau plus large vers le bas) et creux voisin."""
    haut, bas = Vector(haut), Vector(bas)
    P.bloc(haut.lerp(bas, 0.5), (bas - haut).length, larg, ep, bas - haut, normale, raideur=raideur)
    if creux:
        lat = (bas - haut).cross(Vector(normale)).normalized()
        P.baton(haut.lerp(bas, 0.15) + lat * (0.62 * larg) + Vector(normale).normalized() * (0.35 * ep),
                bas + lat * (0.62 * larg) + Vector(normale).normalized() * (0.35 * ep), 0.22 * ep, neg=True, raideur=1.0)


def _lisse01(a, b, t):
    """Smoothstep de a a b."""
    if b == a:
        return 1.0 if t >= b else 0.0
    u = min(1.0, max(0.0, (t - a) / (b - a)))
    return u * u * (3 - 2 * u)


def _interp_cles(cles, zz):
    """Interpolation douce (cubique de Hermite monotone simplifiee) d'une liste [(z, a, b, ...)] triee par z decroissant."""
    if zz >= cles[0][0]:
        return cles[0][1:]
    for c0, c1 in zip(cles, cles[1:]):
        if c1[0] <= zz <= c0[0]:
            t = (c0[0] - zz) / (c0[0] - c1[0])
            t = t * t * (3 - 2 * t) * 0.5 + t * 0.5
            return tuple(p + (q - p) * t for p, q in zip(c0[1:], c1[1:]))
    return cles[-1][1:]


def nappe(G, m, grille, dehors, ep, ferme=False, bords=(True, True, True, True)):
    """Etoffe epaisse a partir d'une grille de points [rang][colonne] (rangs de haut en bas) : surface exterieure,
    doublure decalee de 'ep' vers l'interieur et bords roules (demi-cylindres) ; ferme : colonnes en anneau.
    dehors[r][c] : direction approximative de l'exterieur (oriente les normales). bords : haut, bas, gauche, droite."""
    nr, nc = len(grille), len(grille[0])
    N = [[None] * nc for _ in range(nr)]
    for r in range(nr):
        for c in range(nc):
            r0, r1 = max(r - 1, 0), min(r + 1, nr - 1)
            if ferme:
                c0, c1 = (c - 1) % nc, (c + 1) % nc
            else:
                c0, c1 = max(c - 1, 0), min(c + 1, nc - 1)
            n = (grille[r1][c] - grille[r0][c]).cross(grille[r][c1] - grille[r][c0])
            if n.length < 1e-9:
                n = Vector(dehors[r][c])
            n.normalize()
            if n.dot(Vector(dehors[r][c])) < 0:
                n = -n
            N[r][c] = n
    o = G.o
    V_ext = [[G.bm.verts.new(grille[r][c] - o) for c in range(nc)] for r in range(nr)]
    V_int = [[G.bm.verts.new(grille[r][c] - N[r][c] * ep - o) for c in range(nc)] for r in range(nr)]
    fs = []
    cols = range(nc) if ferme else range(nc - 1)
    for r in range(nr - 1):
        for c in cols:
            c1 = (c + 1) % nc
            fs.append(G.bm.faces.new((V_ext[r][c], V_ext[r + 1][c], V_ext[r + 1][c1], V_ext[r][c1])))
            fs.append(G.bm.faces.new((V_int[r][c], V_int[r][c1], V_int[r + 1][c1], V_int[r + 1][c])))

    def ourlet(idx, sortie):
        """Bord roule le long d'une suite d'indices (r, c), 'sortie' : direction vers l'exterieur du bord."""
        mil = []
        for (r, c) in idx:
            s = sortie(r, c)
            mil.append(G.bm.verts.new(grille[r][c] - N[r][c] * (ep / 2) + s * (ep * 0.6) - o))
        for i in range(len(idx) - 1):
            (ra, ca), (rb, cb) = idx[i], idx[i + 1]
            fs.append(G.bm.faces.new((V_ext[ra][ca], V_ext[rb][cb], mil[i + 1], mil[i])))
            fs.append(G.bm.faces.new((mil[i], mil[i + 1], V_int[rb][cb], V_int[ra][ca])))

    def sortie_rang(sens):
        def f(r, c):
            r2 = r - sens
            d = grille[r][c] - grille[r2][c]
            return d.normalized() if d.length > 1e-9 else Vector((0, 0, -sens))
        return f

    def sortie_col(sens):
        def f(r, c):
            d = grille[r][c] - grille[r][c - sens]
            return d.normalized() if d.length > 1e-9 else Vector((0, 0, 0))
        return f
    tour = list(range(nc)) + ([0] if ferme else [])
    if bords[0]:
        ourlet([(0, c) for c in tour], sortie_rang(-1))
    if bords[1]:
        ourlet([(nr - 1, c) for c in tour], sortie_rang(1))
    if not ferme:
        if bords[2]:
            ourlet([(r, 0) for r in range(nr)], sortie_col(-1))
        if bords[3]:
            ourlet([(r, nc - 1) for r in range(nr)], sortie_col(1))
    for f in fs:
        f.material_index = m
        f.smooth = True
    return N


def _plis(theta, v, plis):
    """Relief des plis en (theta, v) : chaque pli (th0, th1, v0, amp, w0, w1) part de th0 a la hauteur v0 (point
    d'appui), derive vers th1 en bas, s'elargit de w0 a w1 ; amp > 0 arete, amp < 0 creux (plus etroit)."""
    d = 0.0
    for pl in plis:
        th0, th1, v0, amp, w0, w1 = pl[:6]
        if v < v0 or (len(pl) > 6 and v > pl[6]):
            continue
        if len(pl) > 6:
            amp *= 1.0 - _lisse01(pl[6] * 0.4, pl[6], v)
        t = (v - v0) / max(1e-6, 1.0 - v0)
        tc = th0 + (th1 - th0) * (t * (2 - t))
        w = w0 + (w1 - w0) * t
        x = (theta - tc + math.pi) % (2 * math.pi) - math.pi
        x /= w
        if abs(x) < 1.0:
            g = math.cos(math.pi * x / 2) ** 2
            if amp < 0:
                g = g ** 1.6
            d += amp * g * _lisse01(v0, v0 + 0.18, v)
    return d


def plis_auto(sources, graine, amp, w0=0.12, w1=0.32, creux=0.8):
    """Plis rayonnant depuis des points d'appui : sources = [(theta source, v0, [theta en bas...])] ; un creux
    est insere entre deux aretes voisines d'une meme source. amp : amplitude moyenne (m)."""
    alea = random.Random(graine)
    plis = []
    for th_s, v0, bas in sources:
        bas = sorted(bas)
        for tb in bas:
            a = amp * alea.uniform(0.65, 1.25)
            plis.append((th_s + (tb - th_s) * 0.15, tb, v0 + alea.uniform(0.0, 0.08), a,
                         w0 * alea.uniform(0.8, 1.2), w1 * alea.uniform(0.75, 1.3)))
        for ta, tb in zip(bas, bas[1:]):
            tm = (ta + tb) / 2 + alea.uniform(-0.04, 0.04)
            plis.append((th_s + (tm - th_s) * 0.15, tm, v0 + 0.06, -amp * creux * alea.uniform(0.7, 1.2),
                         w0 * 0.6, (tb - ta) * 0.45))
    return plis


def drape_tour(G, m, centre, cles, th_a, th_b, plis, ep, nr=64, nc=110, ferme=False, bosses=(), ourlet_bas=None,
               evase=0.0, bords=(True, True, True, True), haut_th=None):
    """Etoffe autour du corps (robe, jupe, manteau) : rangs de section elliptique interpoles entre les 'cles'
    [(z, a, b)] (z decroissant, en metres absolus), colonnes de theta = th_a(v) a th_b(v) (fonctions de v, ou
    constantes) ; x = cx + a cos theta, y = cy + b sin theta (face vers -Y : theta = -pi/2 devant).
    plis : relief _plis ; bosses : [(theta, z, amp, s_theta, s_haut, s_bas)] (genou, coude sous l'etoffe) ;
    ourlet_bas(theta) : decalage de l'ourlet (m) ; evase : elargissement relatif au ras de l'ourlet.
    haut_th(theta) : decalage en z du rang du haut (encolure sur les epaules). Retourne (grille, normales)."""
    z_h, z_b = cles[0][0], cles[-1][0]
    nr, nc = max(10, int(nr / Pate.grossier)), max(12, int(nc / Pate.grossier))
    fa = th_a if callable(th_a) else (lambda v, a=th_a: a)
    fb = th_b if callable(th_b) else (lambda v, b=th_b: b)
    grille, dehors = [], []
    for r in range(nr):
        v = r / (nr - 1)
        rang, dh = [], []
        for c in range(nc):
            u = c / nc if ferme else c / (nc - 1)
            th = fa(v) + (fb(v) - fa(v)) * u
            zz0 = z_h + (z_b - z_h) * v
            if haut_th is not None:
                zz0 += haut_th(th) * (1 - v) ** 2
            if ourlet_bas is not None:
                zz0 += ourlet_bas(th) * _lisse01(0.55, 1.0, v)
            a, b = _interp_cles(cles, zz0)
            e = 1.0 + evase * _lisse01(0.82, 1.0, v)
            rad = Vector((math.cos(th) / max(a, 1e-4), math.sin(th) / max(b, 1e-4), 0.0)).normalized()
            d = _plis(th, v, plis)
            for tb, zb, amp, sth, sh, sb in bosses:
                x = (th - tb + math.pi) % (2 * math.pi) - math.pi
                s = sh if zz0 > zb else sb
                d += amp * math.exp(-(x / sth) ** 2 - ((zz0 - zb) / s) ** 2)
            p = Vector((centre[0] + a * e * math.cos(th), centre[1] + b * e * math.sin(th), zz0)) + rad * d
            rang.append(p)
            dh.append(rad)
        grille.append(rang)
        dehors.append(dh)
    N = nappe(G, m, grille, dehors, ep, ferme=ferme, bords=bords)
    return grille, N


def _catmull(pts, t):
    """Point d'une courbe de Catmull-Rom passant par pts, t de 0 a 1."""
    n = len(pts) - 1
    s = min(n - 1e-6, max(0.0, t * n))
    i = int(s)
    u = s - i
    p0 = pts[max(i - 1, 0)]
    p1, p2 = pts[i], pts[i + 1]
    p3 = pts[min(i + 2, n)]
    return 0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3)


def ruban(G, m, axe, largeurs, normales, ep, nplis=3, amp=0.01, courbure=0.0, nr=48, nc=18, ourlet_zigzag=0.0, graine=0):
    """Pan d'etoffe le long d'une courbe (echarpe de manteau, cascade, banniere) : largeur et normale (cote vu)
    interpolees le long de l'axe ; plis dans le sens de la longueur, resserres la ou le ruban est etroit
    (point d'appui) ; courbure : bords ramenes vers l'arriere ; ourlet_zigzag : bout en dents de plis."""
    axe = [Vector(p) for p in axe]
    nr, nc = max(8, int(nr / Pate.grossier)), max(6, int(nc / Pate.grossier))
    alea = random.Random(graine)
    ph = [alea.uniform(-0.5, 0.5) for _ in range(nplis + 2)]
    grille, dehors = [], []
    for r in range(nr):
        t = r / (nr - 1)
        p = _catmull(axe, t)
        T = (_catmull(axe, min(1, t + 0.01)) - _catmull(axe, max(0, t - 0.01))).normalized()
        n_ = _catmull([Vector(n) for n in normales], t).normalized()
        n_ = (n_ - n_.dot(T) * T).normalized()
        W = n_.cross(T).normalized()
        lg = _catmull([Vector((l, 0, 0)) for l in largeurs], t).x
        rang, dh = [], []
        for c in range(nc):
            w = -1 + 2 * c / (nc - 1)
            d = amp * math.sin(math.pi * (nplis * (w + 1) / 2 + ph[0] * t)) * (lg / max(largeurs))
            d -= courbure * w * w * lg
            dz = 0.0
            if ourlet_zigzag and r == nr - 1:
                dz = ourlet_zigzag * abs(math.sin(math.pi * nplis * (w + 1) / 2))
            q = p + W * (w * lg / 2) + n_ * d - T * dz
            rang.append(q)
            dh.append(n_)
        grille.append(rang)
        dehors.append(dh)
    return nappe(G, m, grille, dehors, ep), grille


def figure(G, h, robe, manteau, peau, attributs=(), mats=None, x=0.0, y=0.0, z=0.0):
    """Statue debout, face vers -Y, pieds en (x, y, z), hauteur h ; modelee en metaballs (Pate) : corps en leger
    contrapposto (appui sur la jambe x > 0), tete = 1/7,2 de la hauteur, epaules et cou issus du torse, robe et
    manteau dont les plis tombent des epaules, de la ceinture, du genou libre et des avant-bras, mains aux doigts
    groupes, visage modele doucement. robe, manteau, peau : indices de materiau ; attributs : 'livre', 'cles',
    'croix', 'enfant', 'banniere', 'ancre', 'couronne', 'aureole', 'bouclier', 'roses', 'calice', 'barbe',
    'cheveux_longs', 'bras_tendu', 'armure' (Jeanne d'Arc), 'putto' (anges-benitiers) ; mats : indices des
    materiaux des attributs (dict : or, blanc, vert, bois, cheveux, pieds...)."""
    mats = mats or {}
    if "putto" in attributs:
        return putto(G, h, robe, mats, x, y, z)
    if "armure" in attributs:
        return jeanne(G, h, robe, manteau, peau, attributs, mats, x, y, z)
    k = h / 1.8
    V = _V(x, y, z, k)
    cheveux = mats.get("cheveux", peau)
    fem = "cheveux_longs" in attributs
    alea = random.Random(int(h * 1000) % 89 + len(attributs))
    res = 0.0065 * k
    t_tete = 0.122
    C = V(0.0, -0.01, 1.8 - t_tete)
    # ---- mains (avant tout : les plis des manches y aboutissent)
    mains = [V(-0.15, -0.26, 1.06), V(0.15, -0.26, 1.06)]
    coudes = [V(-0.23, -0.06, 1.15), V(0.23, -0.06, 1.15)]
    if "bras_tendu" in attributs:                                          # saint Pierre : bras droit tendu vers l'axe
        coudes[0] = V(-0.36, -0.12, 1.34)
        mains[0] = V(-0.58, -0.3, 1.42)
    epaules = [V(-0.19, 0.0, 1.455), V(0.19, 0.0, 1.44)]
    poignets = [m_ - (m_ - c_).normalized() * (0.07 * k) for m_, c_ in zip(mains, coudes)]
    # ---- corps sous l'etoffe (buste, epaules), cordon de ceinture, manches : Pate
    P = Pate()
    P.boule(V(0.0, 0.0, 1.29), k, (0.165, 0.11, 0.2))                             # buste
    P.boule(V(0.01, 0.0, 1.07), k, (0.146, 0.103, 0.12))                           # taille
    for s, e_ in zip((-1, 1), epaules):
        P.baton(V(s * 0.06, 0.01, 1.49), e_, 0.055 * k)                           # trapezes
        P.boule(e_, 0.066 * k)
    ceint = [V(0.153 * math.cos(2 * math.pi * i / 16), 0.108 * math.sin(2 * math.pi * i / 16), 1.02 - 0.012 * math.sin(2 * math.pi * i / 16))
             for i in range(17)]
    for a_, b_ in zip(ceint, ceint[1:]):
        P.baton(a_, b_, 0.014 * k)                                                 # cordon
    col_ = [V(0.078 * math.cos(2 * math.pi * i / 14), 0.005 + 0.066 * math.sin(2 * math.pi * i / 14), 1.475 - 0.012 * math.sin(2 * math.pi * i / 14))
            for i in range(15)]
    for a_, b_ in zip(col_, col_[1:]):
        P.baton(a_, b_, 0.013 * k)                                                 # encolure roulee
    for e_ in (-1.4, 0.3, 1.6):                                                    # fronces du corsage, de l'encolure a la ceinture
        P.membre([V(0.022 * e_, -0.07, 1.455), V(0.035 * e_, -0.108, 1.33), V(0.045 * e_, -0.108, 1.18), V(0.05 * e_, -0.104, 1.04)],
                 [0.005 * k, 0.008 * k, 0.008 * k, 0.006 * k], raideur=1.4)
    for s_, (e_, c_, w_) in zip((-1, 1), zip(epaules, coudes, poignets)):          # manches, evasees au poignet
        P.membre([e_, c_, w_ - (w_ - c_).normalized() * (0.02 * k)], [0.05 * k, 0.046 * k, 0.056 * k])
    P.vers_geo(G, robe, res)
    for s_, (c_, w_) in zip((-1, 1), zip(coudes, poignets)):                       # pan de manche pendant
        d_ = (w_ - c_).normalized()
        ruban(G, robe, [c_ + Vector((0, 0, -0.035 * k)), c_.lerp(w_, 0.6) + Vector((0, 0, -0.07 * k)), w_ + Vector((0, 0, -0.13 * k)) - d_ * (0.03 * k)],
              [0.06 * k, 0.09 * k, 0.11 * k], [(s_, -0.2, 0), (s_, -0.2, 0), (s_, -0.3, 0)], 0.012 * k, nplis=2, amp=0.008 * k,
              courbure=0.25, nr=16, nc=10, ourlet_zigzag=0.02 * k, graine=3 + s_)
    # ---- robe : tombe de la ceinture (fronces), plis droits cote appui, plis de tension depuis le genou libre
    graine = int(h * 1000) % 97 + len(attributs)
    cles_r = [(z + c * k, a * k, b * k) for c, a, b in ((1.04, 0.148, 0.104), (0.92, 0.168, 0.114), (0.7, 0.18, 0.121),
                                                       (0.45, 0.194, 0.129), (0.2, 0.21, 0.14), (0.008, 0.232, 0.153))]
    plis_r = plis_auto([(-1.15, 0.04, [-1.32, -0.95, -0.6, -0.25]),                # jambe d'appui (x > 0)
                        (math.pi / 2, 0.04, [0.3, 0.8, 1.3, 1.8, 2.3, 2.8]),        # dos
                        (-2.7, 0.06, [-2.42, -2.85, -3.3]),                         # cote libre
                        (-2.05, 0.5, [-1.82, -2.3])], graine, 0.024 * k)            # depuis le genou libre
    plis_r += [(th, th, -0.2, 0.006 * k, 0.1, 0.1, 0.35) for th in [i * 2 * math.pi / 22 for i in range(22)]]   # fronces
    plis_r.append((-1.62, -1.68, 0.1, -0.022 * k, 0.08, 0.13))                    # creux entre les jambes
    drape_tour(G, robe, (x, y), cles_r, -math.pi, math.pi, plis_r, 0.012 * k, nr=72, nc=128, ferme=True,
               bosses=[(-2.08, z + 0.52 * k, 0.036 * k, 0.42, 0.09 * k, 0.5 * k)], evase=0.1, bords=(True, True, False, False))
    # ---- pieds (pointes des chaussures sous l'ourlet)
    P = Pate()
    for s, avance in ((-1, 0.07), (1, 0.0)):
        P.boule(V(s * 0.08, -0.15 - avance, 0.028), k, (0.045, 0.1, 0.035), (Vector((1, s * 0.15, 0)).normalized(), Vector((-s * 0.15, 1, 0)).normalized(), Vector((0, 0, 1))))
    P.vers_geo(G, mats.get("pieds", mats.get("brun", robe)), res)
    # ---- manteau : pose sur les epaules, plis rayonnant des epaules et du milieu du dos, devant ouvert
    def ouv(v):
        return 0.78 + 0.34 * _lisse01(0.0, 0.3, v) - 0.18 * _lisse01(0.45, 1.0, v)
    cles_m = [(z + c * k, a * k, b * k) for c, a, b in ((1.548, 0.14, 0.092), (1.532, 0.2, 0.12), (1.49, 0.262, 0.14), (1.42, 0.284, 0.15),
                                                       (1.15, 0.29, 0.165), (0.8, 0.275, 0.172), (0.22, 0.272, 0.185))]
    plis_m = plis_auto([(0.0, 0.12, [-0.5, -0.12, 0.25, 0.62]), (math.pi, 0.12, [math.pi - 0.62, math.pi - 0.25, math.pi + 0.12, math.pi + 0.5]),
                        (math.pi / 2, 0.1, [1.1, 1.57, 2.05])], graine + 1, 0.026 * k, w0=0.1, w1=0.3)
    drape_tour(G, manteau, (x, y + 0.012 * k), cles_m, lambda v: -math.pi / 2 + ouv(v), lambda v: 1.5 * math.pi - ouv(v), plis_m,
               0.013 * k, nr=72, nc=96, ourlet_bas=lambda th: -0.09 * k * max(0.0, -math.sin(th)) ** 2)
    if "voile" in attributs:                                                       # voile pose sur la tete (Vierge)
        tv = t_tete * k
        cles_v = [(C.z + 1.12 * tv, 0.2 * tv, 0.25 * tv), (C.z + 0.98 * tv, 0.8 * tv, 0.98 * tv), (C.z + 0.3 * tv, 0.98 * tv, 1.1 * tv),
                  (C.z - 0.6 * tv, 0.96 * tv, 1.06 * tv), (z + 1.5 * k, 0.21 * k, 0.13 * k), (z + 1.38 * k, 0.27 * k, 0.15 * k)]
        plis_v = plis_auto([(math.pi / 2, 0.35, [1.0, 1.57, 2.1]), (0.0, 0.5, [-0.2, 0.3]), (math.pi, 0.5, [math.pi + 0.2, math.pi - 0.3])],
                           graine + 2, 0.012 * k, w0=0.12, w1=0.3)
        drape_tour(G, manteau, (C.x, C.y + 0.1 * tv), cles_v, lambda v: -math.pi / 2 + 0.95 - 0.15 * v, lambda v: 1.5 * math.pi - 0.95 + 0.15 * v,
                   plis_v, 0.01 * k, nr=40, nc=64)
    if "enfant" in attributs:                                                      # pan de manteau en tablier sous l'Enfant
        ruban(G, manteau, [V(0.2, -0.1, 1.08), V(0.1, -0.19, 0.93), V(-0.05, -0.2, 0.8), V(-0.18, -0.16, 0.74), V(-0.27, -0.06, 0.76)],
              [0.12 * k, 0.24 * k, 0.28 * k, 0.24 * k, 0.16 * k], [(0.2, -1, 0.3), (0, -1, 0.2), (0, -1, 0.1), (-0.5, -1, 0), (-1, -0.4, 0)],
              0.013 * k, nplis=4, amp=0.014 * k, courbure=0.12, nr=44, nc=22, graine=graine)
        ruban(G, manteau, [V(0.23, -0.12, 1.06), V(0.26, -0.13, 0.85), V(0.27, -0.12, 0.5)], [0.1 * k, 0.16 * k, 0.2 * k],
              [(0.4, -1, 0)] * 3, 0.013 * k, nplis=3, amp=0.012 * k, courbure=0.2, nr=36, nc=16, ourlet_zigzag=0.018 * k, graine=graine + 5)
    else:                                                                          # echarpe : de l'epaule droite a l'avant-bras gauche
        ruban(G, manteau, [V(-0.2, -0.02, 1.5), V(-0.12, -0.125, 1.34), V(0.0, -0.152, 1.2), V(0.12, -0.16, 1.13), V(0.2, -0.13, 1.17),
                           V(0.255, -0.12, 1.02), V(0.265, -0.12, 0.62)],
              [0.07 * k, 0.18 * k, 0.24 * k, 0.22 * k, 0.16 * k, 0.17 * k, 0.2 * k],
              [(-0.3, -1, 0.5), (0, -1, 0.3), (0, -1, 0.2), (0.1, -1, 0.3), (0.4, -1, 0.6), (0.4, -1, 0), (0.3, -1, 0)],
              0.012 * k, nplis=3, amp=0.016 * k, courbure=0.06, nr=60, nc=20, ourlet_zigzag=0.018 * k, graine=graine)
    # ---- chair : mains, cou, tete
    P = Pate()
    for s_, (w_, c_) in zip((-1, 1), zip(poignets, coudes)):
        main_statue(P, w_, w_ - c_, (s_ * 0.3, 0, 1), 0.19 * k, prise=0.6)
    P.baton(V(0.0, 0.0, 1.47), C + Vector((0, 0.01 * k, -0.08 * k)), 0.052 * k)
    regard = Vector((0.0, -1.0, -0.08))
    l, f, u = tete_statue(P, C, regard, (0, 0, 1), t_tete * k, feminin=fem)
    P.vers_geo(G, peau, 0.0045 * k)
    P = Pate()
    meches(P, C, f, u, t_tete * k, 34, 7, longs=fem, barbe="barbe" in attributs)
    P.vers_geo(G, cheveux, 0.0055 * k)
    mg, md = [tuple(m_) for m_ in mains]
    attributs_statue(G, k, x, y, z, attributs, mats, robe, peau, cheveux, mg, md, C)


def attributs_statue(G, k, x, y, z, attributs, mats, robe, peau, cheveux, mg, md, C):
    """Objets tenus ou portes (livre, cles, croix, ancre, banniere, calice, Enfant, couronne, aureole, roses)."""
    if "livre" in attributs:
        G.m = mats.get("rouge", robe)
        G.boite(mg[0] - 0.1 * k, mg[0] + 0.04 * k, mg[1] - 0.05 * k, mg[1] + 0.05 * k, mg[2] - 0.14 * k, mg[2] + 0.06 * k)
    if "cles" in attributs:
        G.m = mats.get("or", robe)
        for dz in (0.0, 0.06 * k):
            G.boite(md[0] - 0.01 * k, md[0] + 0.02 * k, md[1] - 0.04 * k, md[1] - 0.01 * k, md[2] - 0.25 * k + dz, md[2] + dz)
            G.segment((md[0], md[1] - 0.025 * k, md[2] + dz + 0.03 * k), (md[0], md[1] - 0.025 * k, md[2] + dz + 0.06 * k), 0.035 * k, 10)
    if "croix" in attributs or "banniere" in attributs or "ancre" in attributs:
        G.m = mats.get("bois", mats.get("or", robe))
        G.cyl(md[0] + 0.03 * k, md[1], z, z + (2.15 if "banniere" in attributs else 1.95) * k, 0.018 * k, seg=8)
        if "croix" in attributs:
            G.boite(md[0] - 0.12 * k, md[0] + 0.18 * k, md[1] - 0.015 * k, md[1] + 0.015 * k, z + 1.72 * k, z + 1.76 * k)
        if "ancre" in attributs:
            ax_ = md[0] + 0.03 * k                                                # bras courbes et pattes de l'ancre
            arc = [(ax_ + 0.17 * k * t_, z + (0.1 + 0.13 * t_ * t_) * k) for t_ in (-1, -0.6, -0.25, 0, 0.25, 0.6, 1)]
            for (u0, v0), (u1, v1) in zip(arc, arc[1:]):
                G.segment((u0, md[1], v0), (u1, md[1], v1), 0.016 * k, 8)
            for u0, v0 in (arc[0], arc[-1]):
                G.sphere((u0, md[1], v0 + 0.015 * k), 0.03 * k, 8, (0.6, 0.4, 1.3))
            ann = [(ax_ + 0.035 * k * math.sin(2 * math.pi * i / 12), z + (1.99 + 0.035 * math.cos(2 * math.pi * i / 12)) * k) for i in range(13)]
            for (u0, v0), (u1, v1) in zip(ann, ann[1:]):                         # organeau
                G.segment((u0, md[1], v0), (u1, md[1], v1), 0.009 * k, 6)
            G.boite(md[0] - 0.12 * k, md[0] + 0.18 * k, md[1] - 0.02 * k, md[1] + 0.02 * k, z + 1.75 * k, z + 1.79 * k)
    if "calice" in attributs:
        G.m = mats.get("or", robe)
        G.tour(mg[0], mg[1], [(0.0, mg[2]), (0.05 * k, mg[2]), (0.012 * k, mg[2] + 0.03 * k), (0.012 * k, mg[2] + 0.1 * k),
                              (0.06 * k, mg[2] + 0.18 * k), (0.0, mg[2] + 0.18 * k)], seg=12)
    if "enfant" in attributs:                                              # l'Enfant assis sur l'avant-bras gauche
        b = Vector((x + 0.12 * k, y - 0.21 * k, z + 1.1 * k))

        def e(a, b_, c_):
            return b + Vector((a * k, b_ * k, c_ * k))
        P = Pate()                                                         # tunique : torse et cuisses
        P.boule(e(0, 0, 0.1), k, (0.078, 0.064, 0.105))
        P.boule(e(0, -0.01, 0.0), k, (0.08, 0.07, 0.05))
        for s in (-1, 1):
            P.membre([e(s * 0.04, -0.02, -0.01), e(s * 0.05, -0.14, -0.01)], [0.042 * k, 0.038 * k])
        P.vers_geo(G, mats.get("blanc", robe), 0.0035 * k)
        P = Pate()                                                         # chair : tete, bras, jambes, mains
        Ce = e(-0.01, -0.015, 0.27)
        regard = (-0.3, -1.0, 0.05)
        P.baton(e(0, 0, 0.19), Ce - Vector((0, 0, 0.05 * k)), 0.026 * k)
        tete_statue(P, Ce, regard, (0, 0, 1), 0.062 * k)
        P.boule(Ce + Vector((0, 0.01 * k, -0.02 * k)), k, (0.05, 0.05, 0.04))            # joues pleines d'enfant
        for s in (-1, 1):
            P.membre([e(s * 0.05, -0.15, -0.01), e(s * 0.06, -0.17, -0.15)], [0.032 * k, 0.026 * k])
            P.boule(e(s * 0.06, -0.2, -0.17), k, (0.022, 0.04, 0.02))
        bras = [(e(-0.07, 0, 0.18), e(-0.12, -0.06, 0.12), e(-0.1, -0.12, 0.22), (0, 0, 1)),    # droit : benediction
                (e(0.07, 0, 0.18), e(0.11, -0.05, 0.09), e(0.08, -0.12, 0.1), (0, -1, 0))]      # gauche : globe
        for sh, el_, w_, dl in bras:
            P.membre([sh, el_, w_], [0.03 * k, 0.026 * k, 0.022 * k])
            main_statue(P, w_, w_ - el_, dl, 0.075 * k, prise=0.5)
        P.vers_geo(G, peau, 0.003 * k)
        G.m = mats.get("or", robe)
        G.sphere(tuple(e(0.085, -0.165, 0.12)), 0.035 * k, 12)
        P = Pate()
        cheveux_boucles(P, Ce, regard, (0, 0, 1), 0.062 * k, 0.018 * k, 26, 4)
        P.vers_geo(G, cheveux, 0.0035 * k)
    if "couronne" in attributs:
        G.m = mats.get("couronne", mats.get("or", robe))
        zc = C.z + 0.085 * k
        G.cyl(C.x, C.y, zc, zc + 0.04 * k, 0.095 * k, 0.1 * k, seg=16)              # bandeau
        P = Pate()
        for i in range(8):                                                     # fleurons en feuilles
            a_ = 2 * math.pi * i / 8
            rad = Vector((math.cos(a_), math.sin(a_), 0.0))
            pc = Vector((C.x, C.y, zc)) + rad * (0.1 * k)
            P.plaque(pc + Vector((0, 0, 0.065 * k)) + rad * (0.008 * k), 0.075 * k, 0.045 * k, 0.012 * k, (rad.x * 0.15, rad.y * 0.15, 1), rad)
            P.boule(pc + Vector((0, 0, 0.115 * k)) + rad * (0.012 * k), 0.012 * k)
            P.baton(pc + Vector((0, 0, 0.1 * k)) + rad * (0.01 * k), Vector((C.x, C.y, zc + 0.17 * k)) + rad * (0.03 * k), 0.007 * k)   # arceaux
        P.boule(Vector((C.x, C.y, zc + 0.18 * k)), 0.02 * k)
        P.vers_geo(G, G.m, 0.003 * k)
    if "aureole" in attributs:
        G.m = mats.get("or", robe)
        G.segment((C.x, C.y + 0.12 * k, C.z + 0.03 * k), (C.x, C.y + 0.135 * k, C.z + 0.03 * k), 0.2 * k, 24)
    if "roses" in attributs:
        G.m = mats.get("rouge", robe)
        for i in range(7):
            G.sphere((x + (i % 3 - 1) * 0.05 * k, y - 0.27 * k, z + (1.05 + 0.04 * (i // 3)) * k), 0.035 * k, 8)


def jeanne(G, h, robe, metal, peau, attributs, mats, x, y, z):
    """Jeanne d'Arc (StLouisCath9Jul07JoanA, JoanB) : armure de plates argent mat a filets d'or (plastron bombe a
    arete, gorgerin, faltes, tassettes, epaulieres a lames, cubitieres et genouilleres a ailerons, gantelets,
    solerets), jupe rouge ouverte devant bordee d'or, ceinturon cloute en echarpe, epee au cote gauche, tete levee
    et longs cheveux auburn. La hampe de la banniere est dans la main droite (cote x < 0), la main gauche pose sur
    le bouclier vert a la couronne et a la fleur de lis, le heaume a ses pieds."""
    k = h / 1.8
    V = _V(x, y, z, k)
    orm = mats.get("or", metal)
    cheveux = mats.get("cheveux", peau)
    res = 0.0055 * k

    def piece(construire, m, r=res):
        P = Pate()
        construire(P)
        P.vers_geo(G, m, r)
    # jambes : droite (x < 0) d'aplomb, gauche (x > 0) avancee, genou plie
    jambes = [(V(-0.085, 0.0, 0.92), V(-0.09, -0.04, 0.5), V(-0.09, -0.02, 0.08), V(-0.1, -0.2, 0.025)),
              (V(0.085, -0.02, 0.92), V(0.1, -0.12, 0.52), V(0.11, -0.09, 0.09), V(0.13, -0.29, 0.03))]
    for hanche, genou, cheville, pointe in jambes:
        piece(lambda P: P.membre([hanche, genou], [0.075 * k, 0.058 * k]), metal)             # cuissot
        piece(lambda P: (P.membre([genou, genou.lerp(cheville, 0.3) + Vector((0, 0.015 * k, 0)), cheville],
                                  [0.052 * k, 0.056 * k, 0.04 * k])), metal)                 # greve, mollet
        G.m = orm                                                                      # filets d'or
        for t0, t1, r_, a_, b_ in ((0.78, 0.8, 0.063, hanche, genou), (0.14, 0.16, 0.057, genou, cheville), (0.86, 0.88, 0.044, genou, cheville)):
            G.segment(a_.lerp(b_, t0), a_.lerp(b_, t1), r_ * k, 16)
        s = 1 if hanche.x > x else -1

        def genouillere(P, g=genou, s=s):
            P.boule(g + Vector((0, -0.03 * k, 0)), k, (0.06, 0.045, 0.065))
            P.plaque(g + Vector((s * 0.055 * k, -0.01 * k, 0)), 0.09 * k, 0.07 * k, 0.012 * k, (0, 0, 1), (s, -0.4, 0))
        piece(genouillere, metal)
        d_ = pointe - cheville

        def soleret(P, c0=cheville, d_=d_):
            for i in range(5):                                                                 # lames
                t_ = i / 4
                P.plaque(c0 + d_ * (0.1 + 0.85 * t_) + Vector((0, 0, (0.035 - 0.03 * t_) * k)), 0.07 * k,
                         (0.075 - 0.035 * t_) * k, (0.05 - 0.02 * t_) * k, d_, (0, 0, 1), raideur=2.4)
        piece(soleret, metal)
    # jupe rouge ouverte devant (plis depuis les hanches), bordee d'or
    cles_j = [(z + c * k, a * k, b * k) for c, a, b in ((0.94, 0.168, 0.12), (0.75, 0.2, 0.142), (0.55, 0.232, 0.165), (0.34, 0.258, 0.185))]
    plis_j = plis_auto([(0.0, 0.05, [-0.45, -0.1, 0.25, 0.6]), (math.pi, 0.05, [math.pi - 0.6, math.pi - 0.25, math.pi + 0.1, math.pi + 0.45]),
                        (math.pi / 2, 0.05, [1.15, 1.57, 2.0])], 17, 0.02 * k, w0=0.12, w1=0.3)

    def ouv_j(v):
        return 0.5 + 0.22 * v
    grille, Nj = drape_tour(G, robe, (x, y), cles_j, lambda v: -math.pi / 2 + ouv_j(v), lambda v: 1.5 * math.pi - ouv_j(v), plis_j,
                            0.011 * k, nr=48, nc=90, ourlet_bas=lambda th: -0.04 * k * max(0.0, -math.sin(th)) ** 2)
    P = Pate()                                                                     # galon d'or sur les bords et l'ourlet
    bord = [grille[r][0] + Nj[r][0] * (0.003 * k) for r in range(0, len(grille), 3)] + \
           [grille[-1][c] + Nj[-1][c] * (0.003 * k) for c in range(0, len(grille[0]), 3)] + \
           [grille[r][-1] + Nj[r][-1] * (0.003 * k) for r in range(len(grille) - 1, -1, -3)]
    for a_, b_ in zip(bord, bord[1:]):
        P.baton(a_, b_, 0.008 * k)
    P.vers_geo(G, orm, 0.004 * k)
    # faltes (lames superposees) et tassettes, filets d'or
    for i, (z0, z1, r0, r1) in enumerate(((1.01, 0.95, 0.15, 0.165), (0.96, 0.9, 0.163, 0.178), (0.91, 0.85, 0.176, 0.19))):
        G.m = orm
        G.tour(x, y, [(r0 * k, z + z0 * k), (r1 * k, z + z1 * k), (r1 * k * 0.97, z + (z1 + 0.012) * k), (r0 * k * 0.95, z + (z0 - 0.005) * k)],
               seg=40, ech=(1.0, 0.72))
        G.m = orm
        G.tour(x, y, [(r1 * k * 1.005, z + (z1 + 0.012) * k), (r1 * k * 1.01, z + z1 * k), (r1 * k * 0.97, z + (z1 + 0.004) * k)],
               seg=40, ech=(1.0, 0.72))
    for ph0, ph1 in ((-1.45, -0.72), (-2.42, -1.69)):                             # tassettes : trois lames cintrees
        for j in range(3):
            za, zb = 0.865 - 0.065 * j, 0.795 - 0.065 * j
            ra, rb = (0.188 + 0.008 * j) * k, (0.2 + 0.008 * j) * k
            G.m = metal
            G.tour(x, y, [(rb, z + zb * k), (ra, z + za * k), (ra - 0.006 * k, z + za * k), (rb - 0.006 * k, z + zb * k)],
                   seg=10, ech=(1.0, 0.78), phi0=ph0, phi1=ph1)
            G.m = orm
            G.tour(x, y, [(rb + 0.002 * k, z + (zb + 0.012) * k), (rb + 0.002 * k, z + zb * k), (rb - 0.004 * k, z + zb * k)],
                   seg=10, ech=(1.0, 0.78), phi0=ph0, phi1=ph1)
    # plastron bombe a arete, dossiere, gorgerin
    def plastron(P):
        P.boule(V(0.0, -0.015, 1.27), k, (0.165, 0.125, 0.2))
        P.boule(V(0.0, -0.01, 1.07), k, (0.14, 0.105, 0.1))
        P.boule(V(0.0, -0.095, 1.24), k, (0.035, 0.05, 0.15), raideur=1.6)              # arete mediane, adoucie
    G.bm.faces.ensure_lookup_table()
    n0 = len(G.bm.faces)
    piece(plastron, metal)
    G.bm.faces.ensure_lookup_table()
    for f in G.bm.faces[n0:]:                                                     # peinture du plastron (JoanA) :
        c_ = f.calc_center_median() + G.o                                        # or sur le sein gauche et sous la taille
        lx, lz = (c_.x - x) / k, (c_.z - z) / k
        if (lx > 0.012 and 1.12 < lz < 1.43 and c_.y - y < 0.02 * k) or lz < 1.06:
            f.material_index = orm

    def filets_plastron(P):
        P.membre([V(-0.13, -0.08, 1.04), V(0.0, -0.118, 1.02), V(0.13, -0.08, 1.04)], [0.009 * k] * 3)   # bas du plastron
    piece(filets_plastron, orm)
    G.m = metal
    G.tour(x, y - 0.005 * k, [(0.085 * k, z + 1.43 * k), (0.07 * k, z + 1.48 * k), (0.056 * k, z + 1.51 * k), (0.05 * k, z + 1.51 * k)],
           seg=24, ech=(1.0, 0.85))                                                             # gorgerin
    # ceinturon cloute en echarpe et epee
    def ceinturon(P):
        pts = [V(-0.17, -0.02, 1.02), V(-0.08, -0.115, 0.97), V(0.05, -0.12, 0.9), V(0.17, -0.04, 0.84)]
        P.membre(pts, [0.016 * k] * 4)
    piece(ceinturon, mats.get("brun", robe))

    def clous(P):
        pts = [V(-0.17, -0.02, 1.02), V(-0.08, -0.115, 0.97), V(0.05, -0.12, 0.9), V(0.17, -0.04, 0.84)]
        for a_, b_ in zip(pts, pts[1:]):
            for i in range(4):
                p = a_.lerp(b_, (i + 0.5) / 4)
                P.boule(p + Vector((0, -0.012 * k, 0)), 0.011 * k)
    piece(clous, orm)
    G.m = orm
    G.segment(V(0.2, -0.02, 0.86), V(0.24, -0.05, 1.02), 0.014 * k, 8)                     # fusee de l'epee
    G.segment(V(0.15, -0.06, 0.84), V(0.27, 0.0, 0.88), 0.01 * k, 6)                       # quillons
    # bras : droit (x < 0) tient la hampe a hauteur de poitrine, gauche (x > 0) pose sur le bouclier
    epaules = [V(-0.2, 0.0, 1.44), V(0.2, 0.0, 1.425)]
    coudes = [V(-0.27, -0.05, 1.17), V(0.27, -0.02, 1.12)]
    poignets = [V(-0.19, -0.17, 1.25), V(0.3, -0.07, 0.86)]
    for s, e_, c_, w_ in zip((-1, 1), epaules, coudes, poignets):
        piece(lambda P, e_=e_, c_=c_: P.membre([e_, c_], [0.055 * k, 0.047 * k]), metal)        # brassard
        piece(lambda P, c_=c_, w_=w_: P.membre([c_, w_], [0.045 * k, 0.038 * k]), metal)        # avant-bras

        def cubitiere(P, c_=c_, s=s):
            P.boule(c_ + Vector((0, 0.01 * k, 0)), 0.05 * k)
            P.plaque(c_ + Vector((s * 0.045 * k, 0.0, 0.0)), 0.09 * k, 0.08 * k, 0.012 * k, (0, 0, 1), (s, 0.3, 0))
        piece(cubitiere, metal)

        def epauliere(P, e_=e_, s=s):
            for j in range(3):
                P.boule(e_ + Vector((s * (0.01 + 0.01 * j) * k, 0.0, (0.015 - 0.035 * j) * k)), k,
                        (0.075 - 0.006 * j, 0.085 - 0.006 * j, 0.045 - 0.004 * j), raideur=2.6)
        piece(epauliere, metal)
        d_ = (w_ - c_).normalized()
        piece(lambda P, w_=w_, d_=d_: P.baton(w_ - d_ * (0.06 * k), w_ + d_ * (0.01 * k), 0.048 * k), metal)   # manchette du gantelet
        piece(lambda P, w_=w_, d_=d_, s=s: main_statue(P, w_ + d_ * (0.01 * k), d_, (s * 0.2, 0, 1), 0.2 * k, prise=1.0), metal)
        G.m = orm                                                                  # filets d'or des lames
        for p_, q_, r_ in ((c_.lerp(e_, 0.22), c_.lerp(e_, 0.24), 0.05), (c_.lerp(w_, 0.25), c_.lerp(w_, 0.27), 0.047),
                           (w_ - d_ * (0.062 * k), w_ - d_ * (0.054 * k), 0.05)):
            G.segment(p_, q_, r_ * k, 16)
    # tete levee, cheveux auburn longs
    t_t = 0.12
    C = V(0.0, -0.005, 1.8 - t_t)

    def chair(P):
        P.baton(V(0.0, 0.0, 1.5), C + Vector((0, 0.01 * k, -0.08 * k)), 0.048 * k)
        tete_statue(P, C, (0.0, -1.0, 0.38), (0, 0, 1), t_t * k, feminin=True)
    piece(chair, peau, 0.0045 * k)
    f_ = Vector((0.0, -1.0, 0.38)).normalized()
    u_ = (Vector((0, 0, 1)) - Vector((0, 0, 1)).dot(f_) * f_).normalized()
    piece(lambda P: meches(P, C, f_, u_, t_t * k, 34, 11, longs=True), cheveux, 0.0055 * k)
    # hampe et banniere blanche a fleurs de lis (main droite)
    G.m = mats.get("bois", metal)
    d0 = (poignets[0] - coudes[0]).normalized()
    pm = poignets[0] + d0 * (0.06 * k)                                            # la hampe passe dans le poing
    hx, hy = pm.x, pm.y
    G.cyl(hx, hy, z, z + 2.2 * k, 0.017 * k, seg=10)
    G.m = orm
    G.sphere((hx, hy, z + 2.22 * k), 0.03 * k, 10)
    G.m = mats.get("blanc", robe)
    ruban(G, mats.get("blanc", robe), [Vector((hx - 0.19 * k, hy, z + 2.14 * k)), Vector((hx - 0.2 * k, hy - 0.01 * k, z + 1.8 * k)),
                                       Vector((hx - 0.17 * k, hy - 0.02 * k, z + 1.45 * k))],
          [0.36 * k, 0.37 * k, 0.32 * k], [(0.15, -1, 0)] * 3, 0.008 * k, nplis=3, amp=0.025 * k, courbure=0.05, nr=36, nc=20,
          ourlet_zigzag=0.012 * k, graine=5)
    G.m = orm
    for (a_, b_) in ((0.1, 2.0), (0.28, 1.92), (0.12, 1.72), (0.3, 1.6)):                  # fleurs de lis
        G.sphere((hx - a_ * k, hy - 0.04 * k, z + b_ * k), 0.028 * k, 8, (1.0, 0.4, 1.4))
    # bouclier (ecu vert, bord, couronne et fleur de lis d'or), pose contre la jambe gauche, main gauche dessus
    cbx, cby = x + 0.31 * k, y - 0.06 * k
    w2, ht = 0.2 * k, 0.74 * k
    contour = [(cbx - w2, z + ht), (cbx + w2, z + ht), (cbx + w2, z + 0.42 * ht), (cbx + 0.6 * w2, z + 0.16 * ht), (cbx, z + 0.02 * k),
               (cbx - 0.6 * w2, z + 0.16 * ht), (cbx - w2, z + 0.42 * ht)]
    G.m = mats.get("vert", robe)
    G.prisme(contour, cby, cby + 0.03 * k, "Y")
    G.m = orm
    cont2 = [((u - cbx) * 1.06 + cbx, (v - z - 0.45 * ht) * 1.04 + z + 0.45 * ht) for u, v in contour]
    G.prisme(cont2, cby + 0.006 * k, cby + 0.024 * k, "Y")
    G.m = mats.get("vert", robe)
    G.prisme(contour, cby - 0.004 * k, cby + 0.006 * k, "Y")
    G.m = orm
    G.boite(cbx - 0.1 * k, cbx + 0.1 * k, cby - 0.012 * k, cby - 0.004 * k, z + 0.6 * ht, z + 0.66 * ht)   # couronne
    for i in range(5):
        G.sphere((cbx + (i - 2) * 0.045 * k, cby - 0.008 * k, z + 0.69 * ht), 0.014 * k, 6)
    G.sphere((cbx, cby - 0.008 * k, z + 0.42 * ht), 0.03 * k, 8, (0.8, 0.4, 1.6))           # fleur de lis
    for s in (-1, 1):
        G.sphere((cbx + s * 0.035 * k, cby - 0.008 * k, z + 0.4 * ht), 0.022 * k, 8, (1.4, 0.4, 0.8))
    # heaume a ses pieds (cote de la hampe, en arriere)
    def heaume(P):
        c_ = V(-0.25, 0.08, 0.1)
        P.boule(c_, k, (0.095, 0.115, 0.085))                                            # timbre de la salade
        P.boule(c_ + Vector((0, 0.08 * k, -0.05 * k)), k, (0.1, 0.08, 0.03))               # couvre-nuque
        P.boule(c_ + Vector((0, -0.02 * k, 0.07 * k)), k, (0.012, 0.1, 0.03), raideur=1.6)  # crete
        P.baton(c_ + Vector((-0.07 * k, -0.1 * k, 0.0)), c_ + Vector((0.07 * k, -0.1 * k, 0.0)), 0.01 * k, neg=True, raideur=1.0)   # fente de vue
    piece(heaume, metal)


def tete_sculptee(P, C, f, u, t, enfant=False, yeux_creux=True):
    """Tete sculptee (metaballs) : crane, machoire, pommettes, arcades, orbites creusees, nez, levres, menton,
    oreilles. C centre du crane, f regard, u haut, t taille (demi-hauteur du crane). Rend le repere (l, f, u)."""
    f = Vector(f).normalized()
    u = Vector(u)
    u = (u - u.dot(f) * f).normalized()
    l = f.cross(u)
    C = Vector(C)

    def q(a, b, c):
        return C + l * (a * t) + f * (b * t) + u * (c * t)
    joue = 1.15 if enfant else 1.0
    P.boule(C, t, (0.78, 0.9, 1.0), (l, f, u))                                        # crane
    P.boule(q(0, 0.42, -0.5), t, (0.56 * joue, 0.5, 0.48), (l, f, u))                 # machoire, bas du visage
    for s in (-1, 1):
        P.boule(q(s * 0.4, 0.66, -0.2), 0.27 * t * joue)                                # pommettes, joues
        P.baton(q(s * 0.12, 0.82, 0.3), q(s * 0.52, 0.72, 0.32), 0.12 * t)              # arcades
        if yeux_creux:
            P.boule(q(s * 0.34, 0.95, 0.12), 0.13 * t, neg=True)                         # orbites
        P.boule(q(s * 0.34, 0.74, 0.12), 0.13 * t)                                      # globes (paupieres)
        P.boule(q(s * 0.8, 0.0, 0.0), 0.15 * t, (0.45, 0.8, 1.3), (l, f, u))             # oreilles
    nez = 0.75 if enfant else 1.0
    P.baton(q(0, 0.86, 0.12), q(0, 1.02 * nez + 0.02, -0.25), 0.075 * t)               # nez
    P.boule(q(0, 0.97 * nez, -0.27), 0.1 * t * nez)                                    # bout du nez
    P.baton(q(-0.17, 0.86, -0.47), q(0.17, 0.86, -0.47), 0.065 * t)                     # levre superieure
    P.baton(q(-0.13, 0.83, -0.58), q(0.13, 0.83, -0.58), 0.075 * t)                     # levre inferieure
    P.boule(q(0, 0.98, -0.52), 0.045 * t, neg=True)                                    # commissure
    P.boule(q(0, 0.74, -0.82), 0.2 * t * (1.1 if enfant else 1.0))                     # menton
    return l, f, u


def cheveux_boucles(P, C, f, u, t, R, n, graine, longs=False, frange=True):
    """Boucles sur le crane (pas sur le visage) ; longs : meches jusqu'aux epaules."""
    f, u = Vector(f).normalized(), Vector(u).normalized()
    l = f.cross(u)
    alea = random.Random(graine)
    k = 0
    while k < n:
        d = Vector((alea.uniform(-1, 1), alea.uniform(-1, 1), alea.uniform(-1, 1)))
        if d.length > 1 or d.length < 0.2:
            continue
        d.normalize()
        a, b, c = d.dot(l), d.dot(f), d.dot(u)
        if c < -0.35 or (b > 0.25 and c < (0.55 if frange else 0.7)):
            continue
        k += 1
        P.boule(Vector(C) + l * (a * 0.8 * t) + f * (b * 0.92 * t) + u * (c * 1.0 * t), R * alea.uniform(0.8, 1.2))
    if longs:
        for s in (-1, 0, 1):
            for e in (-0.6, 0.6):
                p0 = Vector(C) + l * ((s * 0.55 + e * 0.15) * t) - f * (0.35 * t) + u * (0.3 * t)
                P.membre([p0, p0 - u * (1.0 * t) - f * (0.25 * t) + l * (s * 0.25 * t), p0 - u * (2.0 * t) - f * (0.2 * t) + l * (s * 0.35 * t)],
                         [0.28 * t, 0.25 * t, 0.16 * t])


def main_sculptee(P, poignet, d, l, t, serree=False):
    """Main : paume aplatie dans le prolongement de l'avant-bras d, doigts en deux phalanges, pouce. t = longueur."""
    d = Vector(d).normalized()
    l = Vector(l)
    l = (l - l.dot(d) * d).normalized()
    n = d.cross(l)
    w = Vector(poignet)
    c = w + d * (0.32 * t)
    P.boule(c, 0.3 * t, (1.15, 0.95, 0.42), (d, l, n))
    for i, e in enumerate((-0.3, -0.1, 0.1, 0.3)):
        b = c + d * (0.3 * t) + l * (e * t * 0.85)
        lg = (0.33, 0.38, 0.36, 0.28)[i] * t
        m1 = b + d * (lg * 0.55) - n * (0.05 * t if not serree else 0.2 * t)
        m2 = m1 + d * (lg * 0.45) - n * (0.12 * t if not serree else 0.3 * t)
        P.membre([b, m1, m2], [0.08 * t, 0.072 * t, 0.06 * t])
    pb = w + d * (0.15 * t) + l * (0.32 * t)
    P.membre([pb, pb + d * (0.25 * t) + l * (0.15 * t) - n * (0.12 * t), pb + d * (0.42 * t) + l * (0.1 * t) - n * (0.22 * t)],
             [0.11 * t, 0.085 * t, 0.07 * t])


def aile_plumes(P, racine, s, L, avant=(0.0, -1.0, 0.0)):
    """Aile repliee au dos (cote s) : bord d'attaque montant vers l'arriere, remiges pendantes de plus en plus
    longues vers la pointe, rangs de couvertures par-dessus. L : hauteur de l'aile."""
    R0 = Vector(racine)
    arr = -Vector(avant).normalized()                 # vers le dos
    Z = Vector((0.0, 0.0, 1.0))
    lat = Vector((s, 0.0, 0.0))
    bord = [R0 + Z * (L * 0.55 * t) + arr * (L * (0.2 * t + 0.28 * t * t)) + lat * (L * 0.12 * t) for t in [i / 8 for i in range(9)]]
    P.membre(bord, [0.07 * L] * 3 + [0.06 * L] * 3 + [0.05 * L] * 3)
    normale = lat
    for i, b in enumerate(bord):
        t = i / 8
        dir_ = (-Z * 1.0 + arr * (0.45 + 0.3 * t)).normalized()
        lg = L * (0.35 + 0.55 * t)
        for rang, (fl, ep, dx) in enumerate(((1.0, 0.025, 0.0), (0.62, 0.03, 0.025), (0.34, 0.035, 0.05))):
            c = b + dir_ * (lg * fl * 0.5) + lat * (L * dx) + arr * (L * 0.02 * rang)
            P.plaque(c, lg * fl, L * (0.11 + 0.03 * rang), L * ep, dir_, normale, raideur=1.6)


def coquille_benitier(G, m, c, A, B, D, ep, n=9, graine=0):
    """Grande coquille (tridacne) : cuvette ovale, cotes rayonnantes et bord festonne, epaisseur ep (solidify)."""
    bm = bmesh.new()
    nr, nphi = 14, 9 * 12
    c = Vector(c)
    centre = bm.verts.new(c + Vector((0.0, 0.0, -D)))
    anneaux = []
    for i in range(1, nr + 1):
        r = i / nr
        ann = []
        for j in range(nphi):
            ph = 2 * math.pi * j / nphi
            ond = math.cos(n * ph)
            rr = r * (1 + 0.04 * ond * r ** 2)
            ond = math.copysign(abs(ond) ** 0.6, ond)                       # festons arrondis
            z = -D + D * r ** 1.7 + 0.16 * D * ond * r ** 2.5 + 0.08 * D * (1 if math.sin(ph) > 0 else 0.5) * r ** 2
            ann.append(bm.verts.new(c + Vector((A * rr * math.cos(ph), B * rr * math.sin(ph), z))))
        anneaux.append(ann)
    for j in range(nphi):
        bm.faces.new((centre, anneaux[0][j], anneaux[0][(j + 1) % nphi]))
    for A_, B_ in zip(anneaux, anneaux[1:]):
        for j in range(nphi):
            j1 = (j + 1) % nphi
            bm.faces.new((A_[j], B_[j], B_[j1], A_[j1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=ep)
    me = bpy.data.meshes.new("COQUILLE_tmp")
    bm.to_mesh(me)
    bm.free()
    _fusionner_maillage(G, me, m)
    bpy.data.meshes.remove(me)


def putto(G, h, mat, mats, x, y, z):
    """Ange-benitier (StLouisCath9Jul07AngelShellBowl, Angel_atatue-Saint_Louis_Cathedral) : garcon d'environ six ans
    en marbre (tete = 1/5,5 de la hauteur), hanchement, tete penchee vers la coquille, cheveux boucles, drape tombant
    de la hanche gauche au rocher, ailes repliees a plumes en relief, grande tridacne tenue a deux mains sur son cote
    droit, un pied pose sur un dauphin. Tout en metaballs (formes fondues), resolution ~5 mm."""
    H = h
    def P_(a, b, c):
        return Vector((x + a * H, y + b * H, z + c * H))
    res = 0.0045 * H / 1.15
    # ---- corps
    P = Pate()
    P.boule(P_(0, 0.0, 0.655), 0.1 * H, (1.05, 0.68, 1.0))                  # thorax
    for s in (-1, 1):
        P.boule(P_(s * 0.045, -0.045, 0.685), 0.045 * H, (1.0, 0.7, 0.8))     # pectoraux
        P.boule(P_(s * 0.1, 0.0, 0.725), 0.04 * H)                           # epaules
        P.boule(P_(s * 0.045, 0.035, 0.435), 0.052 * H)                      # fesses
    P.boule(P_(0, -0.03, 0.56), 0.078 * H, (1.1, 0.85, 1.0))                # ventre
    P.boule(P_(0, -0.06, 0.545), 0.008 * H, neg=True)                       # nombril
    P.boule(P_(0, 0.0, 0.47), 0.09 * H, (1.15, 0.78, 0.75))                 # bassin
    P.baton(P_(0, 0.0, 0.74), P_(-0.01, -0.01, 0.8), 0.036 * H)             # cou
    # jambes : la gauche (x > 0) porte, la droite (x < 0) avance, le pied sur la tete du dauphin
    for hanche, genou, cheville, orteil in (((0.05, 0.0, 0.44), (0.055, -0.01, 0.255), (0.05, 0.0, 0.065), (0.055, -0.075, 0.03)),
                                           ((-0.055, -0.01, 0.44), (-0.075, -0.075, 0.275), (-0.08, -0.06, 0.115), (-0.085, -0.135, 0.085))):
        P.membre([P_(*hanche), P_(*genou)], [0.055 * H, 0.034 * H])
        P.boule(P_(genou[0], genou[1] - 0.006, genou[2]), 0.034 * H)                   # rotule
        mol = P_(genou[0], genou[1] + 0.012, genou[2] - 0.06)
        P.membre([P_(*genou), mol, P_(*cheville)], [0.033 * H, 0.038 * H, 0.022 * H])  # mollet
        P.membre([P_(*cheville), P_(*orteil)], [0.024 * H, 0.018 * H])                 # pied
    # bras : les deux mains tiennent le bord arriere de la coquille, a sa droite (x < 0)
    mains = []
    for epaule, coude, poignet in (((-0.105, 0.0, 0.72), (-0.15, -0.05, 0.6), (-0.15, -0.13, 0.57)),
                                   ((0.105, 0.0, 0.72), (0.11, -0.07, 0.6), (0.03, -0.13, 0.56))):
        P.membre([P_(*epaule), P_(*coude), P_(*poignet)], [0.033 * H, 0.025 * H, 0.019 * H])
        mains.append((P_(*poignet), (P_(*poignet) - P_(*coude))))
    for (w, d) in mains:
        main_sculptee(P, w, d, (0, 0, 1), 0.075 * H, serree=True)
    # tete penchee vers la coquille
    C = P_(-0.015, -0.015, 0.885)
    regard = Vector((-0.25, -1.0, -0.45))
    l, f, u = tete_sculptee(P, C, regard, (0.0, 0.1, 1.0), 0.095 * H, enfant=True)
    P.vers_geo(G, mat, res)
    # cheveux boucles (objet a part : boucles nettes)
    P = Pate()
    cheveux_boucles(P, C, f, u, 0.095 * H, 0.019 * H, 70, 5)
    P.vers_geo(G, mat, res)
    # drape : tombe de la hanche gauche jusqu'au rocher, derriere la jambe ; ceint les reins
    P = Pate()
    alea = random.Random(9)
    for i in range(4):
        dx = 0.1 + 0.014 * i
        pts = [P_(dx - 0.01, 0.02 + 0.012 * i, 0.5), P_(dx + 0.01, 0.05 + 0.01 * i, 0.36), P_(dx + 0.02, 0.07 + 0.008 * i, 0.2),
               P_(dx + 0.02 + alea.uniform(-0.01, 0.01), 0.08 + 0.01 * i, 0.04)]
        P.membre(pts, [0.011 * H, 0.012 * H, 0.013 * H, 0.016 * H])
    for j, dz in enumerate((0.0, 0.02)):
        P.membre([P_(-0.1, 0.02, 0.475 + dz), P_(-0.05, -0.065, 0.46 + dz), P_(0.04, -0.07, 0.47 + dz), P_(0.1, -0.01, 0.5 + dz)],
                 [0.011 * H] * 4)
    P.vers_geo(G, mat, res)
    # ailes repliees, plumes en relief
    P = Pate()
    for s in (-1, 1):
        aile_plumes(P, P_(s * 0.065, 0.055, 0.73), s, 0.42 * H)
    P.vers_geo(G, mat, res)
    # rocher et dauphin
    P = Pate()
    alea = random.Random(3)
    for i in range(9):
        P.boule(P_(alea.uniform(-0.1, 0.12), alea.uniform(-0.08, 0.1), 0.0), alea.uniform(0.05, 0.08) * H, (1.4, 1.2, 0.55))
    P.membre([P_(0.12, 0.1, 0.22), P_(0.08, 0.1, 0.12), P_(0.0, 0.03, 0.08), P_(-0.07, -0.06, 0.075)],
             [0.015 * H, 0.035 * H, 0.05 * H, 0.055 * H])                      # corps du dauphin
    P.membre([P_(-0.07, -0.06, 0.075), P_(-0.1, -0.15, 0.05), P_(-0.11, -0.2, 0.04)], [0.05 * H, 0.025 * H, 0.016 * H])   # rostre
    P.boule(P_(-0.1, -0.1, 0.11), 0.03 * H)                                  # front bombe
    for s in (-1, 1):
        P.boule(P_(-0.085 + s * 0.04, -0.12, 0.085), 0.014 * H)               # yeux
    P.plaque(P_(0.13, 0.11, 0.26), 0.12 * H, 0.06 * H, 0.012 * H, (1.0, 0.2, 0.3), (0.0, 1.0, 0.0))   # queue
    P.vers_geo(G, mats.get("marbre", mat), res * 1.3)
    # coquille (tridacne), largeur ~0,42 h comme sur la photo
    coquille_benitier(G, mats.get("marbre", mat), P_(-0.075, -0.235, 0.545), 0.19 * H, 0.14 * H, 0.09 * H, 0.009 * H)


def statue(col, nom, pos, h, faces, parts, attributs=(), console=None, socle=None, el=None, note="", grossier=1.0):
    """Objet statue (figure + console ou socle), tourne vers 'faces' ('-Y', '+X', '-X', '+Y').
    parts : (materiaux, robe, manteau, peau, mats des attributs)."""
    mats, robe, manteau, peau, am = parts
    G = Geo((0, 0, 0))
    z0 = 0.0
    if socle:
        G.m = socle[0]
        G.tour(0, 0, socle[1], seg=24)
        z0 = socle[1][-1][1]
    if console:
        im, haut = console[:2]
        dl = console[2] if len(console) > 2 else 0.32                  # demi-largeur du plateau
        G.m = im
        G.boite(-dl, dl, -0.1, 0.32, -haut, 0.0)
        G.boite(-dl - 0.04, dl + 0.04, -0.14, 0.34, -0.06, 0.0)
        G.boite(-0.12, 0.12, 0.0, 0.32, -haut - 0.45, -haut)
    Pate.grossier = grossier
    figure(G, h, robe, manteau, peau, attributs, am, 0.0, 0.0, z0)
    Pate.grossier = 1.0
    ang = {"-Y": 0.0, "+X": math.pi / 2, "+Y": math.pi, "-X": -math.pi / 2}[faces]
    G.tourner(ang)
    meta = meta_de(el, note=note) if el else {"note": note}
    return objet_geo(col, nom, G, mats, meta, loc=pos)


def statues(col, el, M):
    """Jeanne d'Arc, saint Joseph, anges-benitiers, Vierge doree (volumes simples, couleurs des photos)."""
    H = HYPOTHESES
    std = [M["blanc"], M["rouge"], M["bleu"], M["vert"], M["brun"], M["peau"], M["or_statue"], M["argent"], M["acajou"],
           M["marbre_statue"], M["marbre_gris"], M["rose"]]
    I = {nom: i for i, nom in enumerate(["blanc", "rouge", "bleu", "vert", "brun", "peau", "or", "argent", "bois",
                                         "marbre", "marbre_gris", "rose"])}
    # Jeanne d'Arc : armure argent, manteau rouge, banniere blanche, bouclier vert ; console en bois (JoanA, JoanB)
    ja = el["jeanne_arc"]
    p = ja["position"]
    s = -1 if p["x"] < 0 else 1
    statue(col, "COQ_jeanne_arc", (p["x"] - s * H["jeanne_recul"], p["y"], p["z"]), ja["dimensions"]["hauteur"],
           "+X" if s < 0 else "-X", (std, I["rouge"], I["argent"], I["peau"], {**I, "cheveux": I["brun"], "or": I["or"]}),
           ("banniere", "bouclier", "armure", "cheveux_longs"), console=(I["bois"], H["console_statue"], 0.6), el=ja,
           note=f"x avance de {H['jeanne_recul']} m vers la nef (hypothese jeanne_recul)")
    # Saint Joseph et l'Enfant : robe brune, manteau dore pale, console grise (Nov_2025_13, Nov_2025_16)
    sj = el["saint_joseph"]
    p = sj["position"]
    statue(col, "COQ_saint_joseph", (p["x"], p["y"], p["z"]), sj["dimensions"]["hauteur"], "-X" if p["x"] > 0 else "+X",
           (std, I["brun"], I["or"], I["peau"], {**I, "cheveux": I["brun"]}), ("enfant", "aureole", "barbe"), console=(I["marbre_gris"], H["console_statue"]), el=sj)
    # Anges-benitiers : enfant aile en marbre tenant une coquille, sur socle-colonne gris (AngelShellBowl, Nov_2025_12)
    ab = el["ange_benitier"]
    hs = H["socle_ange"]
    socle = [(0.0, 0.0), (0.25, 0.0), (0.25, 0.1), (0.2, 0.16), (0.19, hs - 0.1), (0.24, hs - 0.05), (0.24, hs), (0.0, hs)]
    for k, p in enumerate(ab["instances"]):
        statue(col, f"COQ_ange_benitier_{k + 1}", (p["x"], p["y"], p["z"]), ab["dimensions"]["hauteur"] * 0.85, "-Y",
               (std, I["marbre"], I["marbre"], I["marbre"], {**I, "blanc": I["marbre"]}), ("putto",),
               socle=(I["marbre_gris"], socle), el=ab, note="socle 0,95 m (hypothese) ; tourne vers l'entree (central_view)")
    # Vierge doree couronnee sur piedestal (chapelle BVM, Nov_2025_17)
    sb = el["statue_bvm"]
    p = sb["position"]
    pied = [(0.0, 0.0), (0.38, 0.0), (0.38, 0.12), (0.28, 0.2), (0.26, p["z"] - 0.12), (0.36, p["z"] - 0.06), (0.36, p["z"]), (0.0, p["z"])]
    statue(col, "COQ_vierge_doree", (p["x"], p["y"], 0.0), sb["dimensions"]["hauteur"], "+X",
           ([M["or_statue"], M["marbre_autel"], M["argent"]], 0, 0, 0, {"or": 0, "couronne": 2}), ("couronne", "voile", "enfant"),
           socle=(1, pied), el=sb,
           note="piedestal jusqu'a la base du JSON")


# ------------------------------------------------------------------ retable
def colonne_cannelee(G, x, y, z, h, r, i_fut, i_or, n):
    """Colonne corinthienne simplifiee : base doree, fut cannele (tiers inferieur dore), chapiteau en cloche dore."""
    G.m = i_or
    G.tour(x, y, [(0.0, z), (1.35 * r, z), (1.35 * r, z + 0.08), (1.25 * r, z + 0.1), (1.25 * r, z + 0.17), (1.08 * r, z + 0.2), (0.0, z + 0.2)], seg=24)
    zf0, zf1 = z + 0.2, z + h - 0.55
    zt = zf0 + (zf1 - zf0) / 3
    G.tour(x, y, [(0.0, zf0), (r, zf0), (r, zt), (0.0, zt)], seg=4 * n, cannelures=n, prof=0.12)
    G.m = i_fut
    G.tour(x, y, [(0.0, zt), (r, zt), (0.92 * r, zf1), (0.0, zf1)], seg=4 * n, cannelures=n, prof=0.12)
    G.m = i_or
    G.tour(x, y, [(0.0, zf1), (0.98 * r, zf1), (1.0 * r, zf1 + 0.05), (1.05 * r, zf1 + 0.2), (1.3 * r, zf1 + 0.42), (1.5 * r, zf1 + 0.45), (0.0, zf1 + 0.45)],
           seg=24, cannelures=8, prof=0.18)
    G.boite(x - 1.55 * r, x + 1.55 * r, y - 1.55 * r, y + 1.55 * r, zf1 + 0.45, z + h)


def retable(col, el, M):
    """Retable d'apres retable.detail (JSON) : socles, colonnes cannelees par paires, entablements, fronton au
    coeur rayonnant, frise ECCE PANIS ANGELORUM, niche en arc a rayons dores et nuees, tabernacle, autel,
    chandeliers, apotres et statues de l'attique (photos November_2025_-_14, StLouisCath9Jul07SanctAltar)."""
    rt = el["retable"]
    d = rt["detail"]
    W = rt["dimensions"]["largeur"]
    yf = rt["position"]["y"] - rt["dimensions"]["profondeur"] / 2          # face avant (60)
    yb = yf + rt["dimensions"]["profondeur"]                               # mur du fond (62)
    z0 = rt["position"]["z"]
    zs = d["socle_haut_z"]
    xi, xe = d["socle_interieur_x"], W / 2
    r = d["diametre_colonne"] / 2
    G = Geo((0, yf, z0))
    C, O, MA = 0, 1, 2
    meta = meta_de(rt, note=d["source"])
    for s in (-1, 1):
        G.m = C
        G.boite(s * xi, s * xe, yf - 0.35, yb, z0, zs - 0.15)                          # socle lateral
        G.boite(s * (xi - 0.05), s * (xe + 0.05), yf - 0.42, yb, zs - 0.15, zs)        # corniche du socle
        G.m = O                                                                        # filet dore du panneau
        xa_, xb_, za_, zb_ = s * (xi + 0.25), s * (xe - 0.25), z0 + 0.55, zs - 0.45
        for (u0, u1, w0, w1) in ((xa_, xb_, za_, za_ + 0.04), (xa_, xb_, zb_ - 0.04, zb_),
                                 (xa_, xa_ + s * 0.04, za_, zb_), (xb_ - s * 0.04, xb_, za_, zb_)):
            G.boite(u0, u1, yf - 0.37, yf - 0.35, w0, w1)
        G.m = MA
        G.boite(s * xi, s * xe, yf - 0.37, yb, z0, z0 + 0.35)                          # plinthe de marbre
        # colonnes exterieures (paire) et interieure
        for xc in d["colonnes_exterieures_x"]:
            colonne_cannelee(G, s * xc, yf - 0.1, zs, d["sommet_colonnes_exterieures_z"] - zs, r, C, O, d["cannelures"])
        colonne_cannelee(G, s * d["colonne_interieure_x"], yf + 0.15, zs, d["sommet_colonnes_interieures_z"] - zs, r, C, O, d["cannelures"])
        # entablement exterieur, au-dessus de la paire
        e0, e1 = d["entablement_exterieur_z"]
        G.m = C
        G.boite(s * 3.35, s * 4.95, yf - 0.35, yb, e0, e0 + 0.35)
        G.boite(s * 3.35, s * 4.95, yf - 0.32, yb, e0 + 0.35, e1 - 0.3)
        G.boite(s * 3.2, s * 5.1, yf - 0.5, yb, e1 - 0.3, e1)
        G.m = O
        G.boite(s * 3.35, s * 4.95, yf - 0.37, yf - 0.35, e0 + 0.3, e0 + 0.35)
        for k in range(12):                                                            # denticules
            xx = 3.25 + k * 0.155
            G.boite(s * xx, s * (xx + 0.08), yf - 0.42, yf - 0.32, e1 - 0.42, e1 - 0.3)
        # attique et socle de statue
        a0, a1 = d["attique_z"]
        G.m = C
        G.boite(s * 3.4, s * 4.9, yf + 0.0, yb, e1, a1)
        xs = d["socles_statues_hautes"]["x"][0 if s < 0 else 2]
        zt = d["socles_statues_hautes"]["dessus_z"][0 if s < 0 else 2]
        G.boite(xs - 0.5, xs + 0.5, yf + 0.05, yf + 1.05, e1, zt)
        G.boite(xs - 0.58, xs + 0.58, yf - 0.03, yf + 1.1, zt - 0.12, zt)
        # mur creme entre colonnes (fond)
        G.boite(s * xi, s * xe, yb - 0.3, yb, zs, e0)
    # partie centrale : predelle, fond de niche, encadrement en arc
    G.m = MA
    G.boite(-xi, xi, yf + 0.2, yb, z0, d["niche_bas_z"])                               # gradin de marbre
    G.m = C
    nb, nz, nw = d["niche_bas_z"], d["niche_naissance_z"], d["niche_demi_largeur"]
    fz0, fz1 = d["frise_centrale_z"]
    cont = [(-xi, nb), (-nw, nb)] + [(nw * math.cos(math.pi - math.pi * k / 24), nz + nw * math.sin(math.pi - math.pi * k / 24)) for k in range(25)] + \
           [(nw, nb), (xi, nb), (xi, fz0), (-xi, fz0)]
    G.prisme(cont, yf + 0.25, yf + 0.55, "Y")
    G.m = O
    G.prisme([(nw * math.cos(math.pi * k / 24) * (1 + 0.12 * (k2)), nz + nw * math.sin(math.pi * k / 24) * (1 + 0.12 * k2))
              for k2, rng_k in ((0, range(25)), (1, range(24, -1, -1))) for k in rng_k], yf + 0.2, yf + 0.25, "Y")   # archivolte doree
    for sx in (-1, 1):                                                                 # pieds-droits dores
        G.boite(sx * nw, sx * (nw + 0.18), yf + 0.2, yf + 0.25, nb, nz)
        G.prisme([(sx * 0.75 * nw, fz0 - 0.08), (sx * (xi - 0.05), fz0 - 0.08), (sx * (xi - 0.05), nz + 0.25)][::sx],
                 yf + 0.2, yf + 0.25, "Y")                                             # ecoincons dores
    nd = yf + 0.25 + d["niche_profondeur"]
    G.m = C
    for sx in (-1, 1):                                                                 # joues et plafond de la niche
        G.boite(sx * nw, sx * (nw + 0.06), yf + 0.55, nd, nb, nz + nw)
    G.boite(-nw - 0.06, nw + 0.06, yf + 0.55, nd, nz + nw, nz + nw + 0.06)
    G.m = O
    G.boite(-nw, nw, nd - 0.05, nd, nb, nz + nw)                                       # fond de niche dore
    for k in range(15):                                                                # rayons
        ang = math.radians(-62 + 124 * k / 14)
        L = 3.4 if k % 2 == 0 else 2.6
        cx, cz = 0.0, nz + nw * 0.85
        if abs(math.sin(ang)) > 1e-6:                                                  # rayons dans la niche
            L = min(L, (nw - 0.08) / abs(math.sin(ang)))                               # (sinon ils sortaient a cote
        L = min(L, (cz - nb - 0.05) / max(1e-6, math.cos(ang)))                        # des colonnes interieures)
        ex, ez = cx + L * math.sin(ang), cz - L * math.cos(ang)
        nx, nzz = math.cos(ang), math.sin(ang)
        G.prisme([(cx, cz), (ex - 0.07 * nx, ez - 0.07 * nzz), (ex + 0.07 * nx, ez + 0.07 * nzz)], nd - 0.12, nd - 0.05, "Y")
    G.m = 7                                                                            # nuees : deux rideaux gonfles
    alea = random.Random(11)                                                           # le long de l'intrados puis des
    rc = 0.84 * nw                                                                     # joues de la niche (Nov_2025_14)
    z_fin = nz - 0.45 * (nz - nb)
    l_arc, l_droit = rc * math.radians(84), nz - z_fin
    PP = [Pate(), Pate(), Pate()]                                                      # trois couches de boules fondues :
    #                                                                                  rouleau continu + bouillons distincts
    for sx in (-1, 1):
        n_st = int((l_arc + l_droit) / 0.08)
        for i in range(n_st + 1):
            u = i / n_st * (l_arc + l_droit)
            if u < l_arc:
                th = math.radians(88) - u / rc
                cx, cz = sx * rc * math.cos(th), nz + rc * math.sin(th)
            else:
                cx, cz = sx * rc, nz - (u - l_arc)
            t = u / (l_arc + l_droit)
            rb = (0.1 + 0.28 * min(1.0, t * 2.2)) * (1.0 - 0.5 * max(0.0, (t - 0.82) / 0.18))
            rb *= 0.7 + 0.55 * abs(math.sin(2.4 * u + (0.0 if sx < 0 else 1.3)))     # gonflements irreguliers
            if i % 2:
                continue
            for j in range(3):                                                         # boules de tailles tres
                rr = rb * alea.uniform(0.45, 1.25)                                     # inegales, decalees vers
                dl = alea.uniform(-0.1, 0.32) * (j > 0)                                # l'interieur : bord gonfle
                PP[j].boule((cx - sx * dl, nd - 0.3 + alea.uniform(-0.08, 0.06), cz + alea.uniform(-0.1, 0.1)),
                        rr * 0.78, (alea.uniform(0.9, 1.25), 0.5, alea.uniform(0.8, 1.15)), raideur=2.4)
            if i % 8 == 0 and t > 0.15:                                                # grosses volutes de nuee
                PP[0].boule((cx - sx * 0.12, nd - 0.32, cz), rb * 1.05, (1.1, 0.5, 1.0), raideur=2.4)
    for P in PP:
        P.vers_geo(G, 7, 0.02)
    G.m = O                                                                            # colombe
    G.sphere((0, nd - 0.35, nz + nw * 0.98), 0.12, 8, (1.6, 0.6, 0.7))
    # tabernacle, anges adorateurs
    G.tour(0, yf + 0.7, [(0.0, nb), (0.45, nb), (0.45, nb + 1.2), (0.5, nb + 1.25), (0.3, nb + 1.55), (0.06, nb + 1.75), (0.0, nb + 1.9)], seg=8, ech=(1.0, 0.6))
    G.m = 4
    for sx in (-1, 1):
        G.sphere((sx * 0.85, yf + 0.65, nb + 0.45), 0.25, 10, (0.8, 0.8, 1.6))
        G.sphere((sx * 0.85, yf + 0.6, nb + 0.95), 0.12, 10)
    # frise centrale (ECCE PANIS ANGELORUM) et fronton
    G.m = C
    G.boite(-xi, xi, yf - 0.05, yf + 0.55, fz0, fz1)
    G.m = O
    G.boite(-xi, xi, yf - 0.07, yf - 0.05, fz0 + 0.05, fz0 + 0.1)
    pz0, pz1 = d["fronton_z"]
    pw = d["fronton_demi_largeur"]
    G.m = C
    G.boite(-pw, pw, yf - 0.15, yf + 0.6, fz1, pz0)                                    # corniche horizontale
    G.prisme([(-pw, pz0), (pw, pz0), (0, pz1)], yf - 0.05, yf + 0.6, "Y")             # tympan
    G.prisme([(-pw - 0.15, pz0 - 0.02), (-pw, pz0 - 0.02), (0, pz1 - 0.02), (0, pz1 + 0.18)], yf - 0.18, yf + 0.6, "Y")
    G.prisme([(pw, pz0 - 0.02), (pw + 0.15, pz0 - 0.02), (0, pz1 + 0.18), (0, pz1 - 0.02)], yf - 0.18, yf + 0.6, "Y")
    G.m = O
    for k in range(13):                                                                # gloire doree du tympan
        ang = math.radians(-75 + 150 * k / 12)
        cx, cz = 0.0, pz0 + 0.32
        G.prisme([(cx, cz), (cx + 0.9 * math.sin(ang) - 0.04, cz + 0.55 * math.cos(ang)), (cx + 0.9 * math.sin(ang) + 0.04, cz + 0.55 * math.cos(ang))],
                 yf - 0.08, yf - 0.05, "Y")
    G.m = 5
    G.sphere((0, yf - 0.1, pz0 + 0.32), 0.14, 10)                                      # coeur
    # attique central et socle de la statue du sommet
    a0, a1 = d["attique_z"]
    G.m = C
    G.boite(-3.4, 3.4, yf + 0.6, yf + 0.9, pz0, a1)
    zt = d["socles_statues_hautes"]["dessus_z"][1]
    G.boite(-0.42, 0.42, yf + 0.0, yf + 0.85, pz1 - 0.3, zt)
    G.boite(-0.5, 0.5, yf - 0.05, yf + 0.9, zt - 0.1, zt)
    # autel (table de marbre, nappe) et chandeliers
    au = d["autel"]
    G.m = MA
    G.boite(-au["demi_largeur"], au["demi_largeur"], au["y"][0], au["y"][1], z0, z0 + au["hauteur"] - 0.05)
    G.m = 3
    G.boite(-au["demi_largeur"] - 0.03, au["demi_largeur"] + 0.03, au["y"][0] - 0.03, au["y"][1] + 0.02,
            z0 + au["hauteur"] - 0.05, z0 + au["hauteur"])
    G.boite(-au["demi_largeur"] - 0.03, au["demi_largeur"] + 0.03, au["y"][0] - 0.04, au["y"][0] - 0.03,
            z0 + au["hauteur"] - 0.35, z0 + au["hauteur"])
    ch = d["chandeliers"]
    for sx in (-1, 1):
        for xc in ch["x"]:
            zb = nb
            G.m = O
            G.tour(sx * xc, yf + 0.45, [(0.0, zb), (0.12, zb), (0.1, zb + 0.06), (0.03, zb + 0.12), (0.05, zb + 0.3), (0.025, zb + 0.4),
                                        (0.05, zb + 0.6), (0.025, zb + 0.7), (0.025, zb + ch["hauteur"] - 0.08),
                                        (0.08, zb + ch["hauteur"]), (0.0, zb + ch["hauteur"])], seg=12)
            G.m = 6
            G.cyl(sx * xc, yf + 0.45, zb + ch["hauteur"], zb + ch["hauteur"] + ch["cierge"], 0.025, seg=10)
    objet_geo(col, "COQ_retable", G, [M["creme_retable"], M["dore"], M["marbre_autel"], M["blanc"], M["marbre_statue"],
                                      M["rouge"], M["bougie"], M["nuee"]], meta)
    texte(col, "COQ_retable_inscription", d["inscription_frise"], 0.3, (0, yf - 0.07, (fz0 + fz1) / 2), M["dore"], meta, "-Y")
    # statues : apotres sur les socles, trois statues sur l'attique
    std = [M["blanc"], M["rouge"], M["bleu"], M["vert"], M["brun"], M["peau"], M["or_statue"], M["rose"], M["acajou"]]
    I = {nom: i for i, nom in enumerate(["blanc", "rouge", "bleu", "vert", "brun", "peau", "or", "rose", "bois"])}
    ap = d["apotres"]
    IC = {**I, "cheveux": I["brun"]}
    statue(col, "COQ_retable_saint_paul", (-ap["x"], yf + 0.15, zs), ap["hauteur"], "-Y", (std, I["rose"], I["vert"], I["peau"], IC),
           ("livre", "barbe"), el=rt, note=ap["notes"], grossier=1.35)
    statue(col, "COQ_retable_saint_pierre", (ap["x"], yf + 0.15, zs), ap["hauteur"], "-Y", (std, I["vert"], I["rose"], I["peau"], IC),
           ("cles", "barbe", "bras_tendu"), el=rt, note=ap["notes"], grossier=1.35)
    hs = d["statues_hautes_hauteur"]
    for k, (nom, robe, manteau, attr) in enumerate((("esperance", "blanc", "rouge", ("ancre",)), ("foi", "blanc", "bleu", ("croix", "calice")),
                                                    ("charite", "rose", "or", ("enfant",)))):
        xs = d["socles_statues_hautes"]["x"][k]
        zt = d["socles_statues_hautes"]["dessus_z"][k]
        statue(col, f"COQ_retable_statue_{nom}", (xs, yf + 0.5, zt), hs[k], "-Y", (std, I[robe], I[manteau], I["peau"], IC),
               attr + ("cheveux_longs",), el=rt, note="statue de l'attique (identification estimee)", grossier=1.8)


# ------------------------------------------------------------------ bancs
def bancs(col, el, M):
    """Un modele de banc (joues a croix sculptee servant d'accoudoirs, assise, dossier incline, tablette,
    agenouilloir), puis des copies liees en rangees (bancs.rangees du JSON)."""
    bn = el["bancs"]
    rg, b = bn["rangees"], bn["banc"]
    Lb = rg["x_nef"][1] - rg["x_nef"][0]
    ej, hd, ha = b["epaisseur_joue"], b["hauteur_dossier"], b["hauteur_assise"]
    G = Geo((0, 0, 0))
    G.m = 0
    joue = [(-0.34, 0.0), (0.30, 0.0), (0.30, 0.64), (0.24, 0.72), (0.06, 0.74), (-0.08, 0.80), (-0.22, hd),
            (-0.34, hd)]
    for s in (-1, 1):
        xa, xb = s * (Lb / 2 - ej), s * Lb / 2
        G.prisme(joue, xa, xb, "X")
        G.boite(xa - s * 0.01, xb + s * 0.01, 0.05, 0.32, 0.70, 0.74)                       # accoudoir
        xc = xb + s * 0.006                                                                # croix en relief
        G.boite(xb, xc, -0.07, -0.03, 0.46, 0.74)
        G.boite(xb, xc, -0.13, 0.03, 0.62, 0.66)
    xi = Lb / 2 - ej
    G.boite(-xi, xi, -0.18, 0.28, ha - 0.04, ha)                                           # assise
    G.boite(-xi, xi, 0.22, 0.28, ha - 0.14, ha - 0.04)                                     # bandeau avant
    G.prisme([(-0.20, ha), (-0.16, ha), (-0.23, hd - 0.03), (-0.27, hd - 0.03)], -xi, xi, "X")   # dossier
    G.boite(-xi, xi, -0.33, -0.21, hd - 0.03, hd)                                          # chapeau du dossier
    G.boite(-xi, xi, -0.37, -0.27, 0.70, 0.72)                                             # tablette a livres
    G.boite(-xi, xi, -0.37, -0.35, 0.72, 0.78)
    G.boite(-xi, xi, -0.62, -0.48, 0.10, 0.15)                                             # agenouilloir
    for s in (-1, 1):
        G.boite(s * (xi - 0.05), s * xi, -0.6, -0.3, 0.10, 0.15)
    G.boite(-xi, xi, -0.10, -0.06, 0.05, 0.12)                                             # traverse basse
    modele = None
    n = 0
    blocs = [("nef_G", -sum(rg["x_nef"]) / 2, rg["y_premiere"]), ("nef_D", sum(rg["x_nef"]) / 2, rg["y_premiere"]),
             ("bas_cote_G", -sum(rg["x_bas_cotes"]) / 2, rg["y_premiere_bas_cote_gauche"]),
             ("bas_cote_D", sum(rg["x_bas_cotes"]) / 2, rg["y_premiere"])]
    y_der = rg["y_premiere"] + (rg["nombre"] - 1) * rg["pas"]
    for nom, xc, y_dep in blocs:
        k = 0
        while True:
            y = rg["y_premiere"] + k * rg["pas"]
            k += 1
            if y > y_der + 1e-6:
                break
            if y < y_dep - 1e-6:
                continue
            libre = rg.get("y_libre_bas_cote_droit")                  # devant la niche de sainte Therese
            if nom == "bas_cote_D" and libre and libre[0] < y < libre[1]:
                continue
            n += 1
            nm = f"COQ_banc_{nom}_{k:02d}"
            if modele is None:
                modele = objet_geo(col, nm, G, [M["bois_banc"]],
                                   meta_de(bn, note="copies liees d'un meme maillage ; dimensions : bancs.banc"), loc=(xc, y, 0))
            else:
                copie_liee(col, nm, modele, (xc, y, 0))
    modele.data.name = "ME_banc"
    print(f"[coque] bancs : {n} copies liees")


# ------------------------------------------------------------------ lustres
def lustre_geo(dims, etages):
    """Lustre en laiton a etages de bras en S (proportions de November_2025_-_13) ; materiaux 0 laiton,
    1 bougie, 2 flamme. Origine au bas du lustre."""
    h = dims["hauteur"]
    G = Geo((0, 0, 0))
    G.m = 0
    G.tour(0, 0, [(0.0, 0.0), (0.04, 0.02), (0.07, 0.1), (0.15, 0.22), (0.19, 0.33), (0.16, 0.43), (0.05, 0.5), (0.025, 0.55),
                  (0.025, 0.85), (0.11, 0.92), (0.12, 0.98), (0.06, 1.04), (0.02, 1.08), (0.02, h - 0.05), (0.05, h - 0.02),
                  (0.05, h), (0.0, h)], seg=24)
    for et in etages:
        n, R, zb = et["bras"], et["rayon_m"], et["z_bougie"]
        z_dep = 0.48 if zb < 0.9 else 1.0
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * (zb > 0.9)) / n
            c, s = math.cos(a), math.sin(a)
            prof = [(0.04, z_dep), (0.18 * R / 0.85, z_dep - 0.1), (0.45 * R, z_dep - 0.13), (0.72 * R, z_dep - 0.08),
                    (0.92 * R, zb - 0.12), (R, zb - 0.04)]
            G.m = 0
            G.tube([(r * c, r * s, z) for r, z in prof], HYPOTHESES["lustre_tige_rayon"], 6)
            G.cyl(R * c, R * s, zb - 0.05, zb, 0.012, 0.055, seg=10)                     # bobeche
            G.m = 1
            G.cyl(R * c, R * s, zb, zb + 0.16, 0.017, seg=8)                              # bougie
            G.m = 2
            G.sphere((R * c, R * s, zb + 0.19), 0.02, 8, (1.0, 1.0, 1.5))                 # ampoule-flamme
    return G


def drapeaux(col, el, M):
    """Drapeaux de la nef (element 'drapeaux' du JSON) : hampes en laiton depuis les parapets des galeries, toiles
    ondulees pendant sous la hampe (guindant le long de celle-ci), dessins dans un atlas peint (textures_peintes)."""
    dr = el["drapeaux"]
    T = textures()
    img, cases = T.atlas_drapeaux()
    mat = mat_image("M_drapeaux", image_np("T_drapeaux", img, "drapeaux_atlas"), 0.85)
    hp, tl = dr["hampe"], dr["toile"]
    a = math.radians(hp["inclinaison_deg"])
    org = (0.0, dr["position"]["y"], dr["position"]["z"])
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    H = Geo(org)
    H.m = 0
    alea = random.Random(23)
    nt, nu = 14, 18
    for sx, cote in ((-1, "gauche"), (1, "droite")):
        for y, nom in zip(dr["y"], dr[cote]):
            pied = (sx * hp["x_pied"], y, hp["z_pied"])
            dirn = (-sx * math.cos(a), 0.0, math.sin(a))
            bout = tuple(pied[i] + hp["longueur"] * dirn[i] for i in range(3))
            H.boite(pied[0] - 0.06, pied[0] + 0.06, y - 0.06, y + 0.06, pied[2] - 0.05, pied[2] + 0.04)   # patte
            H.segment(pied, bout, hp["rayon"], 8)
            H.sphere(bout, 2.5 * hp["rayon"], 10)                                                       # pomme
            u0, v0, du, dv = cases[nom]
            ph, amp = alea.uniform(0, 6.28), alea.uniform(0.05, 0.09)
            grille = []
            for i in range(nt + 1):
                t = i / nt
                d = tl["debut_sur_hampe"] + t * tl["guindant"]
                ligne = []
                for j in range(nu + 1):
                    u = j / nu
                    ond = amp * math.sin(2 * math.pi * (1.4 * t + 0.35 * u) + ph) * (0.2 + 0.8 * u) \
                        + 0.03 * math.sin(2 * math.pi * 3.1 * t + 2 * ph) * u
                    px = pied[0] + d * dirn[0] + sx * 0.04 * u * u
                    pz = pied[2] + d * dirn[2] - hp["rayon"] - u * tl["battant"]
                    ligne.append(bm.verts.new((px - org[0], y + ond - org[1], pz - org[2])))
                grille.append(ligne)
            for i in range(nt):
                for j in range(nu):
                    f = bm.faces.new((grille[i][j], grille[i][j + 1], grille[i + 1][j + 1], grille[i + 1][j]))
                    for lp, (ii, jj) in zip(f.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                        lp[uv].uv = (u0 + du * jj / nu, v0 + dv * ii / nt)   # U le long du battant, V du guindant
                    f.smooth = True
    meta = meta_de(dr, note="toiles : atlas textures/drapeaux_atlas.png ; ordre et dessins estimes (notes du JSON)")
    objet(col, "COQ_drapeaux", bm, org, mat, meta, lisse=True)
    objet_geo(col, "COQ_drapeaux_hampes", H, [M["laiton"]], meta)


def lustres(col, el, M):
    """Lustres en laiton aux instances du JSON (corps en copies liees, tiges jusqu'a la voute dans un objet a
    part, que la ville peut rogner), lustre de cristal du sanctuaire."""
    lu = el["lustres"]
    vo = el["voute_berceau"]
    a, b, zv = vo["dimensions"]["largeur"] / 2, vo["dimensions"]["hauteur"], vo["position"]["z"]
    G = lustre_geo(lu["dimensions"], lu["etages"])
    mats = [M["laiton"], M["bougie"], M["ampoule"]]
    modele = None
    tiges = Geo((0, 0, 0))
    tiges.m = 0
    for k, p in enumerate(lu["instances"]):
        nom = f"COQ_lustre_{k + 1:02d}"
        loc = (p["x"], p["y"], p["z"])
        if modele is None:
            modele = objet_geo(col, nom, G, mats, meta_de(lu, note="corps : copies liees ; tiges : COQ_lustres_tiges"), loc=loc)
            modele.data.name = "ME_lustre"
        else:
            copie_liee(col, nom, modele, loc)
        z_haut = zv + b * math.sqrt(max(0.0, 1 - (p["x"] / a) ** 2))
        tiges.cyl(p["x"], p["y"], p["z"] + lu["dimensions"]["hauteur"], z_haut + 0.1, 0.008, seg=6)
    objet_geo(col, "COQ_lustres_tiges", tiges, [M["laiton_sombre"]], meta_de(lu, note="tiges de suspension jusqu'a l'intrados"))
    # lustre de cristal : cloche de pampilles, couronne doree
    lc = el["lustre_cristal"]
    p, dh, dr = lc["position"], lc["dimensions"]["hauteur"], lc["dimensions"]["largeur"] / 2
    C = Geo((0, 0, 0))
    C.m = 1
    C.tour(0, 0, [(0.0, 0.0), (0.12 * dr, 0.05 * dh), (0.6 * dr, 0.3 * dh), (0.95 * dr, 0.62 * dh), (dr, 0.75 * dh),
                  (0.0, 0.75 * dh)], seg=32, cannelures=16, prof=0.15)
    C.m = 0
    C.tour(0, 0, [(0.0, 0.73 * dh), (1.05 * dr, 0.73 * dh), (1.05 * dr, 0.8 * dh), (0.5 * dr, 0.95 * dh), (0.05 * dr, dh), (0.0, dh)], seg=32)
    C.m = 2
    C.sphere((0, 0, 0.45 * dh), 0.08, 10)
    C.m = 3                                                    # tige de suspension : laiton patine, fine (photo central_view)
    C.cyl(0, 0, dh, zv + b + 0.1 - p["z"], 0.008, seg=6)
    objet_geo(col, "COQ_lustre_cristal", C, [M["dore"], M["cristal"], M["ampoule"], M["laiton_sombre"]], meta_de(lc),
              loc=(p["x"], p["y"], p["z"]))


# ------------------------------------------------------------------ chaire
def tribune_detail(col, el, M):
    """Tribune de l'orgue (November_2025_-_15, St._Louis_Cathedral_Organ) : garde-corps galbe en caisson (bandeau bas a
    losanges, bandeau haut a panneaux, corniche), horloge dans un attique a volutes au sommet du buffet, pilastres et
    frise GLORIA / HONOR de part et d'autre de l'orgue. Cotes : HYPOTHESES['tribune_galbe']."""
    tr, og = el["tribune_orgue"], el["orgue_facade"]
    tg = HYPOTHESES["tribune_galbe"]
    meta = meta_de(tr, confiance="estimé", note="garde-corps galbe d'apres November_2025_-_15 ; cotes : hypothese tribune_galbe")
    y_bord = tr["position"]["y"] + tr["dimensions"]["profondeur"] / 2          # bord de la tribune (6,0)
    xl, W, D, pw = tg["demi_largeur"], tg["demi_largeur_galbe"], tg["saillie"], tg["exposant"]
    yf0, yb = y_bord + tg["avancee"], y_bord - 0.2
    z0, z1, zm = tg["z_bas"], tg["z_haut"], tg["z_bandeau"]
    # courbe de la face : droite aux extremites, galbee (super-ellipse) au milieu
    xs = [-xl + 2 * xl * i / 160 for i in range(161)]
    yf = [yf0 + (D * (1 - abs(x / W) ** pw) ** (1 / pw) if abs(x) < W else 0.0) for x in xs]
    nrm = []
    for i in range(len(xs)):
        a, b = max(0, i - 1), min(len(xs) - 1, i + 1)
        tx, ty = xs[b] - xs[a], yf[b] - yf[a]
        L = math.hypot(tx, ty)
        nrm.append((-ty / L, tx / L))
    profil = [(-0.04, z0), (0.0, z0 + 0.05), (0.06, z0 + 0.1), (0.06, z0 + 0.18), (0.0, z0 + 0.22), (0.0, zm - 0.1),
              (0.05, zm - 0.05), (0.05, zm + 0.05), (0.0, zm + 0.1), (0.0, z1 - 0.2), (0.06, z1 - 0.15), (0.12, z1 - 0.07),
              (0.12, z1)]
    G = Geo((0, 0, 0))
    G.m = 0
    anneaux = []
    for o, z in profil:
        pts = [(x + o * n[0], y + o * n[1], z) for x, y, n in zip(xs, yf, nrm)] + [(xl, yb, z), (-xl, yb, z)]
        anneaux.append([G.bm.verts.new(p) for p in pts])
    nn = len(anneaux[0])
    for A, B in zip(anneaux, anneaux[1:]):
        for i in range(nn):
            G.bm.faces.new((A[i], A[(i + 1) % nn], B[(i + 1) % nn], B[i]))
    G.bm.faces.new(list(reversed(anneaux[0])))
    G.bm.faces.new(anneaux[-1])
    # decor : losanges (bandeau bas) et panneaux (bandeau haut), poses le long de la courbe
    G.m = 1
    lg = [0.0]
    for i in range(1, len(xs)):
        lg.append(lg[-1] + math.hypot(xs[i] - xs[i - 1], yf[i] - yf[i - 1]))
    pas = tg["pas_panneaux"]
    npan = int(lg[-1] / pas)
    marge = (lg[-1] - npan * pas) / 2
    zl, zh = (z0 + 0.22 + zm - 0.1) / 2, (zm + 0.1 + z1 - 0.2) / 2
    for j in range(npan):
        sc = marge + (j + 0.5) * pas
        i = min(range(len(lg)), key=lambda q: abs(lg[q] - sc))
        ang = math.atan2(nrm[i][1], nrm[i][0]) - math.pi / 2
        demi = 0.42 * pas
        hl = 0.42 * (zm - z0 - 0.32)
        orienter(G, G.prisme([(-demi, zl), (0.0, zl - hl), (demi, zl), (0.0, zl + hl)], 0.0, 0.025, "Y"), ang, xs[i], yf[i])
        for u0, u1, v0, v1 in ((-demi, demi, zh + 0.2, zh + 0.24), (-demi, demi, zh - 0.24, zh - 0.2),
                               (-demi, -demi + 0.04, zh - 0.24, zh + 0.24), (demi - 0.04, demi, zh - 0.24, zh + 0.24),
                               (pas / 2 - 0.02, pas / 2 + 0.02, z0 + 0.22, zm - 0.1)):
            orienter(G, G.prisme([(u0, v0), (u1, v0), (u1, v1), (u0, v1)], 0.0, 0.02, "Y"), ang, xs[i], yf[i])
    objet_geo(col, "COQ_tribune_garde_corps", G, [M["orgue"], M["moulure"]], meta)

    # horloge au sommet du buffet (attique a volutes, cadran blanc cercle d'or)
    tu = og["tuyaux"]
    yt = og["position"]["y"] + og["dimensions"]["profondeur"] / 2 - tu["retrait_front_m"]
    centre = max(tu["tourelles"], key=lambda t: t["plus_grand_m"])
    zb = tu["pied_z"] + centre["plus_grand_m"] + tu["couronnement_m"]
    hh, rh = tg["horloge_attique"], tg["horloge_rayon"]
    yfa = yt + 0.3
    G = Geo((0, 0, 0))
    G.m = 0
    G.boite(-0.85, 0.85, yt - 0.4, yfa, zb, zb + hh)
    G.boite(-1.0, 1.0, yt - 0.45, yfa + 0.08, zb + hh, zb + hh + 0.15)
    G.prisme([(-0.95, zb + hh + 0.15), (0.95, zb + hh + 0.15), (0.0, zb + hh + 0.55)], yt - 0.4, yfa + 0.05, "Y")
    for sx in (-1, 1):                                                         # ailerons a volutes
        G.prisme([(sx * 0.85, zb), (sx * 1.55, zb), (sx * 0.85, zb + 0.75 * hh)][::sx], yt - 0.3, yfa - 0.05, "Y")
        G.segment((sx * 1.45, yfa - 0.05, zb + 0.12), (sx * 1.45, yt - 0.3, zb + 0.12), 0.12, 14)
    zc = zb + 0.5 * hh
    G.m = 1
    G.segment((0, yfa, zc), (0, yfa + 0.04, zc), rh + 0.06, 32)
    G.m = 2
    G.segment((0, yfa + 0.04, zc), (0, yfa + 0.055, zc), rh, 32)
    G.m = 3
    for k in range(12):
        a = 2 * math.pi * k / 12
        G.boite(0.82 * rh * math.sin(a) - 0.015, 0.82 * rh * math.sin(a) + 0.015, yfa + 0.055, yfa + 0.065,
                zc + 0.82 * rh * math.cos(a) - 0.015, zc + 0.82 * rh * math.cos(a) + 0.015)
    for L_, a in ((0.75 * rh, math.radians(120)), (0.5 * rh, math.radians(-60))):   # aiguilles
        G.segment((0, yfa + 0.07, zc), (L_ * math.sin(a), yfa + 0.07, zc + L_ * math.cos(a)), 0.012, 4)
    objet_geo(col, "COQ_orgue_horloge", G, [M["orgue"], M["dore"], M["blanc"], M["metal_noir"]],
              meta_de(og, confiance="estimé", note="horloge S. Fournier (photo St._Louis_Cathedral_Organ) ; cotes : hypothese tribune_galbe"))

    # pilastres et frise GLORIA / HONOR, de part et d'autre du buffet, contre le revers du mur d'entree
    x_a, x_b = tg["frise_x"]
    zf0, zf1 = tg["frise_z"]
    G = Geo((0, 0, 0))
    G.m = 0
    for sx in (-1, 1):
        a_, b_ = sorted((sx * x_a, sx * x_b))
        xc = sx * (x_a + x_b) / 2
        fa = tg["frise_avancee"]                                                       # en avant du revers du mur :
        G.boite(xc - 0.3, xc + 0.3, 0.0, fa - 0.1, tu["pied_z"], zf0)                  # visible a cote du buffet
        G.boite(a_, b_, 0.0, fa, zf0, zf1)                                             # frise
        G.boite(a_ - 0.05, b_ + 0.05, 0.0, fa + 0.15, zf1, zf1 + 0.18)                 # corniche
        G.boite(a_ - 0.03, b_ + 0.03, 0.0, fa + 0.05, zf0 - 0.1, zf0)                  # architrave
    objet_geo(col, "COQ_tribune_frise_gloria_honor", G, [M["entablement"]],
              meta_de(tr, confiance="estimé", note="frise GLORIA / HONOR (November_2025_-_15, St._Louis_Cathedral_Organ)"))
    for sx, mot in ((1, "GLORIA"), (-1, "HONOR")):                         # lu depuis la nef : GLORIA a gauche (+X)
        texte(col, f"COQ_inscription_{mot.lower()}", mot, 0.26, (sx * (x_a + x_b) / 2, tg["frise_avancee"] + 0.01, (zf0 + zf1) / 2), M["dore"],
              meta_de(tr, confiance="estimé", note="lettres dorees (photo : brun-or)"), "+Y")


def orienter(G, faces, ang, dx=0.0, dy=0.0):
    """Tourne autour de Z (puis decale) les sommets des faces donnees : decor pose sur une face de polygone."""
    vs = list({v for f in faces for v in f.verts})
    bmesh.ops.rotate(G.bm, verts=vs, cent=Vector((0.0, 0.0, 0.0)), matrix=Matrix.Rotation(ang, 3, "Z"))
    if dx or dy:
        bmesh.ops.translate(G.bm, verts=vs, vec=(dx, dy, 0.0))


def chaire(col, el, M):
    """Chaire d'apres November_2025_-_13 et New_Orleans_St_Louis_Cathedral_pulpit : sur l'estrade du sanctuaire,
    adossee au pilier droit ; pied octogonal evase, cuve a colonnettes et panneaux en arc, appui, pupitre cote
    nef ; escalier a balustres le long du mur, cote sanctuaire ; abat-voix en coquille Saint-Jacques fixe au mur
    au-dessus de la cuve (console a volutes). Repere local : +X vers le mur d'appui, +Y vers le sanctuaire."""
    ch = el["chaire_coquille"]
    p = ch["position"]
    hc = ch["dimensions"]["hauteur"]
    cv = HYPOTHESES["chaire_cuve"]
    s = 1 if p["x"] > 0 else -1
    xp = abs(ch["appui_x"]) - abs(p["x"])          # du centre de la cuve a la face du mur d'appui
    r, zp = cv["rayon"], cv["pied"]
    zc = zp + cv["corps"]
    za = zc + cv["appui"]
    ap = r * math.cos(math.pi / 8)
    octo = dict(seg=8, phi0=math.pi / 8, lisse=False)
    G = Geo((0, 0, 0))
    G.m = 0
    G.tour(0, 0, [(0.0, 0.0), (1.0 * r, 0.0), (1.0 * r, 0.1), (0.92 * r, 0.14), (0.78 * r, 0.2), (0.72 * r, 0.3),
                  (0.78 * r, 0.34), (0.78 * r, 0.4), (1.02 * r, zp - 0.12), (1.1 * r, zp - 0.08), (1.1 * r, zp), (0.0, zp)], **octo)
    G.tour(0, 0, [(0.0, zp), (r, zp), (r, zc), (0.0, zc)], **octo)
    G.tour(0, 0, [(0.0, zc), (1.08 * r, zc), (1.08 * r, za - 0.05), (1.14 * r, za - 0.03), (1.14 * r, za), (0.0, za)], **octo)
    for k in range(8):                                                     # colonnettes aux angles (sauf contre le mur)
        a = math.pi / 8 + 2 * math.pi * k / 8
        if math.cos(a) > 0.9:
            continue
        G.tour(1.04 * r * math.cos(a), 1.04 * r * math.sin(a),
               [(0.0, zp), (0.07, zp), (0.07, zp + 0.06), (0.05, zp + 0.1), (0.045, zc - 0.12), (0.06, zc - 0.08),
                (0.07, zc - 0.03), (0.07, zc), (0.0, zc)], seg=12)
    for k in range(1, 8):                                                  # panneaux en arc et quadrilobes
        ang = 2 * math.pi * k / 8 - math.pi / 2
        orienter(G, G.prisme(contour_arc(0.26, cv["corps"] - 0.36, zp + 0.08, 10), ap, ap + 0.025, "Y"), ang)
        orienter(G, G.segment((0.0, ap, zc - 0.15), (0.0, ap + 0.03, zc - 0.15), 0.06, 12), ang)
        orienter(G, G.prisme([(-0.2, zc + 0.04), (0.2, zc + 0.04), (0.2, zc + 0.07), (-0.2, zc + 0.07)],
                             1.08 * ap, 1.08 * ap + 0.02, "Y"), ang)       # filet de la frise
    G.boite(-0.55, -0.2, -0.3, 0.3, za, za + 0.06)                         # pupitre, cote nef
    G.prisme([(-0.62, za + 0.06), (-0.2, za + 0.06), (-0.2, za + 0.24)], -0.32, 0.32, "Y")
    G.boite(0.5 * ap, xp, -0.42, 0.42, 0.0, za)                            # dosseret contre le mur
    # escalier le long du mur, montant vers la cuve depuis le sanctuaire
    n, gi, hpl = cv["marches"], cv["giron"], cv["plancher"]
    y0, xa, xb = ap - 0.05, 0.08, xp - 0.02
    yL = y0 + n * gi
    for k in range(n):
        G.boite(xa, xb, y0 + k * gi, y0 + (k + 1) * gi, 0.0, hpl * (n - k) / n)
    G.prisme([(y0, 0.0), (yL, 0.0), (yL, hpl / n + 0.12), (y0, hpl + 0.12)], xa - 0.04, xa, "X")   # limon
    z_r0, z_r1 = hpl + 0.95, hpl / n + 0.95
    G.segment((xa - 0.02, y0 + 0.05, z_r0), (xa - 0.02, yL - 0.05, z_r1), 0.035, 8)              # main courante
    G.tour(xa - 0.02, yL - 0.05, [(0.0, 0.0), (0.07, 0.0), (0.07, 0.12), (0.05, 0.16), (0.05, z_r1), (0.07, z_r1 + 0.05),
                                  (0.0, z_r1 + 0.14)], seg=12)                                    # pilastre de depart
    yb = y0 + 0.2
    while yb < yL - 0.15:
        k = int((yb - y0) / gi)
        zb = hpl * (n - k) / n + 0.12
        zt = z_r0 + (z_r1 - z_r0) * (yb - y0 - 0.05) / (yL - y0 - 0.1)
        G.tour(xa - 0.02, yb, [(0.0, zb), (0.03, zb), (0.03, zb + 0.05), (0.018, zb + 0.1), (0.035, zb + 0.3),
                               (0.016, zt - 0.1), (0.028, zt - 0.03), (0.0, zt)], seg=8)
        yb += 0.2
    # abat-voix en coquille : nappe en eventail depuis la charniere, creuse vers la nef, epaissie
    cq = HYPOTHESES["chaire_coquille"]
    zh, R, sail, nlob = cq["hauteur_charniere"], cq["rayon"], cq["saillie"], cq["lobes"]
    nphi, nt = 72, 14
    phis = [math.radians(-86 + 172 * i / nphi) for i in range(nphi + 1)]
    grille = []
    for ph in phis:
        dcz = 0.95 * R * math.cos(ph)
        Lr = dcz + math.sqrt(max(0.0, dcz ** 2 - (0.95 * R) ** 2 + R ** 2))
        lob = abs(math.cos(math.pi * nlob * (ph - phis[0]) / (phis[-1] - phis[0])))
        Lr *= 0.94 + 0.06 * lob
        ligne = []
        for j in range(nt + 1):
            t = j / nt
            x = xp - 0.08 - sail * t ** 1.6 - 0.07 * t * lob
            ligne.append(G.bm.verts.new((x, math.sin(ph) * t * Lr, zh + math.cos(ph) * t * Lr)))
        grille.append(ligne)
    G.m = 0
    faces = []
    for i in range(nphi):
        for j in range(nt):
            a_, b_, c_, d_ = grille[i][j], grille[i + 1][j], grille[i + 1][j + 1], grille[i][j + 1]
            faces.append(G.bm.faces.new((a_, c_, d_)) if j == 0 else G.bm.faces.new((a_, b_, c_, d_)))
    for f in faces:
        f.material_index = 0
        f.smooth = True
    res = bmesh.ops.solidify(G.bm, geom=faces, thickness=0.04)
    for f in res["geom"]:
        if isinstance(f, bmesh.types.BMFace):
            f.material_index = 0
    # console sculptee a la charniere : palmette, deux volutes, culot
    G.boite(xp - 0.26, xp, -0.13, 0.13, zh - 0.3, zh + 0.32)
    for sy in (-1, 1):
        G.segment((xp - 0.04, sy * 0.3, zh + 0.04), (xp - 0.3, sy * 0.3, zh + 0.04), 0.1, 14)
    G.sphere((xp - 0.14, 0, zh - 0.38), 0.12, 10, (1.0, 1.6, 0.8))
    G.boite(xp - 0.05, xp - 0.03, -0.25, 0.25, zh + 0.75, zh + 1.0)        # cartouche sculpte au milieu de la coquille
    if s < 0:                                                              # chaire sur le pilier gauche : symetrie
        bmesh.ops.scale(G.bm, vec=(-1, 1, 1), verts=G.bm.verts)
        bmesh.ops.reverse_faces(G.bm, faces=G.bm.faces)
    objet_geo(col, "COQ_chaire", G, [M["acajou"]],
              meta_de(ch, note=f"cuve : appui a {za:.2f} m au-dessus de l'estrade, plancher du predicateur a {hpl} m ; "
                               f"coquille de {2 * R:.1f} m, charniere a {zh} m (hypotheses chaire_cuve, chaire_coquille) ; "
                               f"hauteur JSON {hc} m"),
              loc=(p["x"], p["y"], p["z"]))


def font_baptismal(col, el, M):
    """Font baptismal : cuve de marbre blanc sur fut, couvercle en dome de laiton, tapis bleu (Nov_2025_16)."""
    fb = el["font_baptismal"]
    p, h = fb["position"], fb["dimensions"]["hauteur"]
    r = fb["dimensions"]["largeur"] / 2
    G = Geo((0, 0, 0))
    G.m = 0
    G.tour(0, 0, [(0.0, 0.0), (0.7 * r, 0.0), (0.7 * r, 0.1), (0.45 * r, 0.2), (0.3 * r, 0.3), (0.3 * r, 0.6 * h),
                  (0.8 * r, 0.7 * h), (0.92 * r, 0.82 * h), (0.0, 0.82 * h)], seg=32)
    G.m = 1
    G.tour(0, 0, [(0.0, 0.82 * h), (0.93 * r, 0.82 * h), (0.85 * r, 0.9 * h), (0.5 * r, 0.98 * h), (0.1 * r, h - 0.08),
                  (0.06, h - 0.02), (0.0, h)], seg=32)
    G.sphere((0, 0, h + 0.04), 0.05, 10)
    G.m = 2
    G.boite(-1.0, 1.0, -1.0, 1.0, 0.0, 0.01)
    objet_geo(col, "COQ_font_baptismal", G, [M["marbre_statue"], M["laiton"], M["moquette_bleue"]],
              meta_de(fb, note="profil d'apres November_2025_-_16 ; tapis 2 x 2 m (hypothese)"), loc=(p["x"], p["y"], p["z"]))


# ------------------------------------------------------------------ chapelles et mobilier
def chapelle_bvm(col, el, M, T):
    """Chapelle BVM (bas-cote gauche, fond de nef) : estrade de marbre a moquette bleue, lambris gris a deux
    portes, tableau en arc MATER CHRISTI, autel de marbre a medaillon vert, chandeliers (Nov_2025_17, (New_Orleans)_10)."""
    cb, ab = el["chapelle_bvm"], el["autel_bvm"]
    x0, x1, y0, y1, z0, z1 = emprise(cb["position"], cb["dimensions"])
    s = -1 if cb["position"]["x"] < 0 else 1
    xw = x0 if s < 0 else x1                                         # face du mur exterieur
    G = Geo((0, 0, 0))
    G.m = 0                                                          # lambris gris jusqu'a la hauteur de la chapelle
    G.boite(xw, xw - s * 0.04, y0, y1, 0, z1)
    G.boite(xw, xw - s * 0.07, y0, y1, z1 - 0.12, z1)
    for yc in (y0 + 0.7, y1 - 0.7):                                  # deux portes grises
        G.boite(xw - s * 0.04, xw - s * 0.07, yc - 0.45, yc + 0.45, 0, 2.2)
        G.boite(xw - s * 0.07, xw - s * 0.09, yc - 0.52, yc + 0.52, 2.2, 2.32)
    G.m = 1                                                          # estrade de marbre, moquette bleue
    G.boite(x0 if s < 0 else x1, s * (abs(ab["position"]["x"]) - 1.6), y0, y1, 0, 0.18)
    G.m = 2
    G.boite(x0 if s < 0 else x1, s * (abs(ab["position"]["x"]) - 1.55), y0 + 0.05, y1 - 0.05, 0.18, 0.19)
    # autel et gradin
    ax0, ax1, ay0, ay1, az0, az1 = emprise(ab["position"], ab["dimensions"])
    G.m = 1
    G.boite(ax0, ax1, ay0, ay1, 0.18, az1 + 0.18)
    G.boite(xw - s * 0.04, xw - s * 0.45, ay0 - 0.2, ay1 + 0.2, az1 + 0.18, az1 + 0.45)   # gradin
    G.m = 3
    G.boite(ax0 - 0.03, ax1 + 0.03, ay0 - 0.03, ay1 + 0.03, az1 + 0.18, az1 + 0.2)        # nappe
    G.boite(ax1 if s < 0 else ax0, (ax1 + 0.04) if s < 0 else (ax0 - 0.04), ay0 - 0.03, ay1 + 0.03, az1 - 0.12, az1 + 0.2)
    G.m = 4
    xa = ax1 + 0.01 if s < 0 else ax0 - 0.01
    G.segment((xa, ab["position"]["y"], 0.65), (xa + s * -0.02, ab["position"]["y"], 0.65), 0.2, 20)   # medaillon vert BVM
    G.m = 5
    for k in range(6):                                               # six chandeliers dores
        yy = ay0 - 0.05 + (ay1 - ay0 + 0.1) * k / 5
        xx = xw - s * 0.3
        zb = az1 + 0.45
        G.tour(xx, yy, [(0.0, zb), (0.07, zb), (0.02, zb + 0.08), (0.03, zb + 0.3), (0.02, zb + 0.45), (0.05, zb + 0.5), (0.0, zb + 0.5)], seg=10)
        G.m = 6
        G.cyl(xx, yy, zb + 0.5, zb + 0.75, 0.018, seg=8)
        G.m = 5
    objet_geo(col, "COQ_chapelle_bvm", G, [M["lambris"], M["marbre_autel"], M["moquette_bleue"], M["nappe"],
                                           M["vert"], M["dore"], M["bougie"]], meta_de(cb, note="d'apres Nov_2025_17"))
    # tableau en arc au-dessus de l'autel
    lw, lh = 2.6, 3.2
    img = image_np("T_tableau_bvm", T.tableau_vierge(lw, lh), "tableau_bvm")
    zb = 2.0
    P = Geo((0, 0, 0))
    P.m = 0
    xp = xw - s * 0.05
    P.prisme([(ab["position"]["y"] + u, z) for u, z in contour_arc(lw, lh, zb, 24)], xp, xp - s * 0.02, "X")
    yb0 = ab["position"]["y"] - lw / 2
    objet_geo(col, "COQ_chapelle_bvm_tableau", P, [mat_image("M_tableau_bvm", img, 0.6)], meta_de(cb, note="MATER CHRISTI ORA PRO NOBIS"),
              uv=lambda x, y, z: ((y - yb0) / lw if s < 0 else 1 - (y - yb0) / lw, (z - zb) / lh))
    F = Geo((0, 0, 0))
    r = lw / 2
    zc = zb + lh - r
    for u in (-1, 1):
        F.boite(xp, xp - s * 0.06, ab["position"]["y"] + u * r, ab["position"]["y"] + u * (r + 0.12), zb - 0.1, zc)
    F.boite(xp, xp - s * 0.06, ab["position"]["y"] - r - 0.12, ab["position"]["y"] + r + 0.12, zb - 0.12, zb)
    for k in range(16):
        a0, a1 = math.pi * k / 16, math.pi * (k + 1) / 16
        yc = ab["position"]["y"]
        F.prisme([(yc + r * math.cos(a0), zc + r * math.sin(a0)), (yc + (r + 0.12) * math.cos(a0), zc + (r + 0.12) * math.sin(a0)),
                  (yc + (r + 0.12) * math.cos(a1), zc + (r + 0.12) * math.sin(a1)), (yc + r * math.cos(a1), zc + r * math.sin(a1))],
                 xp, xp - s * 0.06, "X")
    objet_geo(col, "COQ_chapelle_bvm_cadre", F, [M["dore"]], meta_de(cb))


def niche_therese(col, el, M):
    """Niche de sainte Therese : enfoncement en arc dans le mur du bas-cote droit, fond bleu clair, deux colonnes
    de marbre gris, statue (robe brune, manteau blanc, roses), plaques (Shrine_to_Our_Lady)."""
    nt = el["niche_therese"]
    p, dm = nt["position"], nt["dimensions"]
    s = 1 if p["x"] > 0 else -1
    xm = el["bas_cote_droit"]["position"]["x"] + el["bas_cote_droit"]["dimensions"]["largeur"] / 2 if s > 0 else \
        el["bas_cote_gauche"]["position"]["x"] - el["bas_cote_gauche"]["dimensions"]["largeur"] / 2
    w, h, z0 = dm["profondeur"] - 0.6, dm["hauteur"], p["z"]     # baie : 2,2 m moins les colonnes
    prof = HYPOTHESES["niche_profondeur"]                        # enfoncement dans le mur de 0,6 m (hypothese)
    mur = bpy.data.objects[f"COQ_mur_exterieur_{'droit' if s > 0 else 'gauche'}"]
    tmp = Geo((0, 0, 0))
    tmp.prisme([(p["y"] + u, z) for u, z in contour_arc(w, h, z0, 24)], xm - s * 0.1, xm + s * prof, "X")
    appliquer_booleen(mur, [objet_geo(col, "TMP_niche", tmp, [M["mur"]])], "DIFFERENCE")
    G = Geo((0, 0, 0))
    G.m = 0
    G.prisme([(p["y"] + u, z) for u, z in contour_arc(w, h, z0, 24)], xm + s * (prof - 0.02), xm + s * prof, "X")
    G.m = 1
    for u in (-1, 1):
        yc = p["y"] + u * (w / 2 + 0.15)
        G.cyl(xm - s * 0.12, yc, z0, z0 + h - w / 2, 0.11, seg=20)
        G.boite(xm - s * 0.26, xm, yc - 0.16, yc + 0.16, z0 - 0.1, z0)
        G.boite(xm - s * 0.26, xm, yc - 0.16, yc + 0.16, z0 + h - w / 2, z0 + h - w / 2 + 0.14)
    G.boite(xm - s * 0.3, xm, p["y"] - w / 2 - 0.35, p["y"] + w / 2 + 0.35, z0 - 0.18, z0)       # tablette
    G.m = 2
    for u in (-1, 1):                                                                            # plaques de marbre
        e_ = HYPOTHESES["niche_plaques_ecart"]
        G.boite(xm, xm - s * 0.03, p["y"] + u * e_ - 0.45, p["y"] + u * e_ + 0.45, 1.3, 2.3)
    objet_geo(col, "COQ_niche_therese", G, [M["bleu_niche"], M["marbre_gris"], M["marbre_statue"]], meta_de(nt, note="enfoncement : HYPOTHESES niche_profondeur"))
    std = [M["brun"], M["blanc"], M["peau"], M["rouge"], M["or_statue"], M["acajou"]]
    statue(col, "COQ_sainte_therese", (xm + s * (prof - 0.25), p["y"], z0), 1.25, "-X" if s > 0 else "+X",
           (std, 0, 1, 2, {"rouge": 3, "or": 4, "bois": 5}), ("roses", "croix"), el=nt, note="statue 1,25 m (hypothese)", grossier=1.35)


def sieges(col, el, M):
    """Sieges episcopaux : bois sculpte, assise et dossier de velours creme, cimier en arc, sur estrade bordeaux
    (StLouisCath9Jul07BishopChair). Tournes vers l'axe du sanctuaire."""
    se = el["sieges_episcopaux"]
    dm = se["dimensions"]
    hd = dm["hauteur"]
    w, d = dm["profondeur"], dm["largeur"]          # tournes vers l'axe : largeur du siege selon Y
    xs = [p["x"] for p in se["instances"]]
    ys = [p["y"] for p in se["instances"]]
    zb = se["instances"][0]["z"]
    s = 1 if xs[0] > 0 else -1
    E = Geo((0, 0, 0))
    E.boite(min(xs) - d / 2 - 0.3, max(xs) + d / 2 + 0.15, min(ys) - w / 2 - 0.4, max(ys) + w / 2 + 0.4, zb, zb + 0.12)
    objet_geo(col, "COQ_sieges_estrade", E, [M["moquette_bordeaux"]], meta_de(se, note="estrade bordeaux (hypothese : 0,12 m)"))
    for k, p in enumerate(se["instances"]):
        G = Geo((0, 0, 0))
        z0 = 0.12
        G.m = 0
        for u in (-1, 1):
            for v_ in (-1, 1):
                G.boite(v_ * d / 2 - 0.05 * (v_ > 0), v_ * d / 2 + 0.05 * (v_ < 0), u * w / 2 - 0.05 * (u > 0), u * w / 2 + 0.05 * (u < 0), z0, z0 + 0.45)
            G.boite(-d / 2, d / 2, u * w / 2 - 0.06 * (u > 0), u * w / 2 + 0.06 * (u < 0), z0 + 0.66, z0 + 0.72)   # accoudoirs
            G.boite(-d / 2 + 0.05, -d / 2 + 0.11, u * w / 2 - 0.06 * (u > 0), u * w / 2 + 0.06 * (u < 0), z0 + 0.45, z0 + 0.72)
        G.boite(-d / 2, d / 2, -w / 2, w / 2, z0 + 0.4, z0 + 0.46)
        G.boite(d / 2 - 0.1, d / 2, -w / 2, w / 2, z0 + 0.46, hd - 0.15)                      # dossier
        G.prisme([(-w / 2, hd - 0.15), (w / 2, hd - 0.15), (0.0, hd + 0.05)], d / 2 - 0.1, d / 2, "X")   # cimier
        for u in (-1, 1):
            G.cyl(d / 2 - 0.05, u * (w / 2 - 0.03), z0 + 0.46, hd - 0.1, 0.035, seg=10)
            G.sphere((d / 2 - 0.05, u * (w / 2 - 0.03), hd - 0.05), 0.06, 10)
        G.m = 1
        G.boite(-d / 2 + 0.03, d / 2 - 0.1, -w / 2 + 0.05, w / 2 - 0.05, z0 + 0.46, z0 + 0.52)
        G.boite(d / 2 - 0.12, d / 2 - 0.1, -w / 2 + 0.1, w / 2 - 0.1, z0 + 0.55, hd - 0.35)
        if s < 0:
            bmesh.ops.scale(G.bm, vec=(-1, 1, 1), verts=G.bm.verts)
            bmesh.ops.reverse_faces(G.bm, faces=G.bm.faces)
        objet_geo(col, f"COQ_siege_episcopal_{k + 1}", G, [M["acajou"], M["velours"]], meta_de(se), loc=(p["x"], p["y"], zb))


def cierges(col, el, M):
    """Racks de cierges votifs : pietement metallique dore, trois gradins de godets en verre incolore contenant un cierge bleu cobalt,
    quelques cierges allumes (Votive_Candles)."""
    cv = el["cierges_votifs"]
    dm = cv["dimensions"]
    w, d = dm["largeur"], dm["profondeur"]
    for k, p in enumerate(cv["instances"]):
        G = Geo((0, 0, 0))
        zb = p["z"]
        G.m = 0
        for u in (-1, 1):
            for v_ in (-1, 1):
                G.cyl(u * (w / 2 - 0.03), v_ * (d / 2 - 0.03), 0, zb, 0.015, seg=8)
        n_col, rangs = 10, 3
        allumes = (k * 7 + 3) % 17
        # godet votif (photos *Votive_Candles*) : cloche de VERRE INCOLORE a parois minces de 3 mm, evasee en collerette ; le cierge (cire bleu cobalt)
        # remplit le bas du godet ; flamme en goutte allongee sur les cierges allumes
        cierge = [(0, 0.007), (0.0205, 0.007), (0.0245, 0.012), (0.0255, 0.028), (0.0235, 0.033), (0.006, 0.0325), (0.0015, 0.034), (0, 0.037)]
        godet = [(0, 0), (0.024, 0), (0.029, 0.006), (0.032, 0.020), (0.033, 0.040), (0.032, 0.052), (0.037, 0.058), (0.044, 0.064),
                 (0.047, 0.068), (0.0475, 0.0705), (0.046, 0.072),
                 (0.0445, 0.0715), (0.0435, 0.067), (0.037, 0.0615), (0.030, 0.0555), (0.0295, 0.045), (0.0285, 0.030), (0.025, 0.012),
                 (0.020, 0.006), (0, 0.006)]
        goutte = [(0, 0), (0.0035, 0.003), (0.0052, 0.009), (0.0045, 0.015), (0.0028, 0.021), (0.0010, 0.026), (0, 0.030)]
        for j in range(rangs):
            yy = -d / 2 + d * (j + 0.5) / rangs
            zz = zb + 0.11 * j
            G.m = 0
            G.boite(-w / 2, w / 2, yy - d / rangs / 2, yy + d / rangs / 2, zz - 0.02, zz)
            for i in range(n_col):
                xx = -w / 2 + w * (i + 0.5) / n_col
                G.m = 1
                G.tour(xx, yy, [(r, zz + z) for r, z in godet], seg=16)                  # godet : verre incolore, collerette comprise
                G.m = 2
                G.tour(xx, yy, [(r, zz + z) for r, z in cierge], seg=14)                 # cierge bleu cobalt au fond du godet
                allume = (i * 3 + j * 5) % 17 < allumes // 3 + 2
                if allume:
                    G.m = 3
                    G.tour(xx, yy, [(r, zz + 0.034 + z) for r, z in goutte], seg=8)
        objet_geo(col, f"COQ_cierges_votifs_{k + 1}", G, [M["dore"], M["verre_godet"], M["cire_bleue"], M["flamme"]],
                  meta_de(cv, note=cv.get("notes_v3", "")), loc=(p["x"], p["y"], 0.0))


def exporter_glb(col, chemin):
    lc = bpy.context.view_layer.layer_collection.children[col.name]
    bpy.context.view_layer.active_layer_collection = lc
    kw = dict(filepath=chemin, export_yup=True, export_apply=True, export_extras=True,
              use_active_collection=True, use_active_collection_with_nested=True)
    try:
        bpy.ops.export_scene.gltf(export_format="GLB", **kw)
    except TypeError as err:
        print("export_format GLB refuse :", err)
        bpy.ops.export_scene.gltf(**kw)


def main():
    args = lire_args()
    if args["nouveau"]:
        bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    col = construire()
    n_mesh = len({ob.data.name for ob in col.objects})
    print(f"[coque] {len(col.objects)} objets dans {col.name} ({n_mesh} maillages distincts)")
    autres = [ob.name for ob in col.objects if ob.type != "MESH"]
    if autres:
        raise RuntimeError(f"objets non maillage dans la coque : {autres}")
    if args["save"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args["save"]))
        print("[coque] .blend :", os.path.abspath(args["save"]))
    if args["glb"]:
        exporter_glb(col, os.path.abspath(args["glb"]))
        print("[coque] .glb :", os.path.abspath(args["glb"]))


if __name__ == "__main__":
    main()
