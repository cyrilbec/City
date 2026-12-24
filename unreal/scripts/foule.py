"""La ville qui vit : passants Rocketbox animés, voitures, figurants assis ou debout (voir docs/UNREAL.md, « Passants et circulation »).

Étape « foule » de importer.py ; peut aussi se lancer seule (sans interface) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/foule.py -nullrhi -unattended -nosplash -stdout

Trois sous-étapes (variable VC_FOULE, séparées par des virgules, défaut : toutes) :
    assets   importe dans /Game/Passants les squelettes, personnages (SKM_<nom>_v<q>), animations (A_<F|M>_<clip>), textures et matériaux ;
    agents   crée les Blueprints /Game/Foule/BP_Passant et BP_Voiture (suivent un chemin, s'arrêtent devant le promeneur) ;
    mules    ajoute à BP_Voiture un composant « Mule » (s'il manque) et pose la mule devant chaque calèche déjà placée (sans rien reconstruire) ;
    bachees  remplace, sans rien reconstruire, les voitures qui roulent sous leur bâche (module « car ») par de vraies voitures ;
    placer   retire du niveau les mannequins figés de l'export, y place les passants, les figurants et les voitures d'après vie.json
             (acteurs ordinaires du monde partitionné : ils sont chargés avec la case où ils se trouvent, rien d'autre à faire).
Réglages par variables d'environnement :
    VC_PASSANTS    dossier de l'export des passants (défaut : out/vieux_carre/passants)    VC_VIE  vie.json (défaut : out/vieux_carre/vie.json)
    VC_DENSITE     multiplicateur du nombre de passants qui marchent (défaut 0.3)         VC_VOITURES  multiplicateur des voitures (défaut 1)
    VC_FIGURANTS   multiplicateur des figurants assis ou debout (défaut 1)                VC_LIMITE   n'importer que les N premiers personnages (essais)
    VC_FORCE       1 : réimporter ce qui existe                                           VC_GRAINE   graine du tirage (défaut 7)
Tout est rejouable : les acteurs de la foule (dossier « Foule » du niveau) sont supprimés puis recréés.
"""
import hashlib
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import obstacles                                     # objets solides vus d'en haut : vérification et correction des trajets (M4), Python pur
import metiers                                       # serveurs, livreurs, balayeurs (M7) : lieux et trajets, Python pur
import trafic                                        # voitures et calèches : gabarits, voies libres, départs espacés (même règle que VCTrafic.cpp), Python pur
import scenes                                        # scènes de rue, galeries, public, heures de présence : lieux et trajets, Python pur

ENV = os.environ
T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
PASS = Path(ENV.get("VC_PASSANTS") or RACINE / "out" / "vieux_carre" / "passants")
VIE = Path(ENV.get("VC_VIE") or RACINE / "out" / "vieux_carre" / "vie.json")
SOUS = [e for e in (ENV.get("VC_FOULE") or "assets,poses,accessoires,agents,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
AGENTS = [e for e in (ENV.get("VC_AGENTS") or "").split(",") if e]     # n'agir que sur ces Blueprints de la sous-étape agents (ex. BP_Voiture) ; vide : tous
FORCE_ANIM = FORCE or ENV.get("VC_FORCE_ANIM") == "1"          # ne refait que les animations
LIMITE = int(ENV.get("VC_LIMITE") or 0)
COIFFES = ENV.get("VC_COIFFES") in ("1", "F", "M")        # sous-étape assets : ne réimporter que les personnages à coiffe (F ou M : un seul sexe) ; chaque maillage est supprimé puis importé à neuf
DENSITE = float(ENV.get("VC_DENSITE") or 0.3)
VOITURES = float(ENV.get("VC_VOITURES") or 0.5)
FIGURANTS = float(ENV.get("VC_FIGURANTS") or 1.0)
GRAINE = int(ENV.get("VC_GRAINE") or 7)
EXPORT_INST = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal") / "instances.bin"
M4 = ENV.get("VC_M4") != "0"                   # trajets vérifiés et corrigés contre les objets solides (obstacles.py) ; 0 : ancien placement (mesure « avant »)
REMPLACE = ENV.get("VC_REMPLACE") != "0"            # (lot 2) trajets retirés remplacés sur place, figurants décalés jusqu'à 3,5 m ; 0 : comme M4
M4_GARDE = M4 and ENV.get("VC_M4_GARDE") != "0"  # un seul trajet ou figurant qui touche un objet après correction : l'étape échoue, rien n'est enregistré
SCENES = ENV.get("VC_SCENES") != "0"            # scènes de rue, galeries, public, heures (scenes.py, jouées par VCScenes.cpp) ; 0 : aucune
METIERS = ENV.get("VC_METIERS") != "0"          # (M7) serveurs, livreurs et balayeurs (metiers.py, joués par VCMetiers.cpp) ; 0 : aucun
P = "/Game/Passants"            # personnages, animations, textures, matériaux
F = "/Game/Foule"               # Blueprints des agents
JEU = "/Game/Ville"
AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary

# figurants figés de l'export Blender : modules marche_<n>_<q>, debout_..., assis_... (remplacés ici par des personnages animés)
FIGE = re.compile(r"^(marche|debout|assis)_\d+_\d+$")


def log(*a):
    print(f"[foule {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log_warning("[foule] " + " ".join(str(x) for x in a))


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def regle(expr, **props):
    for k, v in props.items():
        for nom in (k, k + "_value", "const_" + k):
            try:
                expr.set_editor_property(nom, v)
                break
            except Exception:
                pass
        else:
            log("propriété d'expression introuvable :", type(expr).__name__, k)


# ------------------------------------------------------------------ import : squelettes, personnages, animations
def tache(fichier, dossier, nom, ui, usine):
    t = unreal.AssetImportTask()
    t.filename = str(fichier)
    t.destination_path = dossier
    t.destination_name = nom
    t.automated = True
    t.save = False
    t.replace_existing = True
    t.replace_existing_settings = True
    t.factory = usine
    t.options = ui
    return t


def options_personnage(squelette=None):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("create_physics_asset", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    if squelette:
        ui.set_editor_property("skeleton", squelette)
    d = ui.skeletal_mesh_import_data
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)   # couleur de sommet `zone` : haut, bas, luminosité
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("import_uniform_scale", 1.0)
    return ui


def options_animation(squelette):
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", True)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("skeleton", squelette)
    d = ui.anim_sequence_import_data
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    d.set_editor_property("import_uniform_scale", 1.0)
    return ui


def squelette(sexe):
    return unreal.load_asset(f"{P}/Squelettes/SK_Passant_{sexe}")


def importe_personnage(inv, p, premier):
    """Un personnage skinné. `premier` : (sexe) sans squelette encore, on en crée un, renommé SK_Passant_<sexe>."""
    sexe, who, q = p["sexe"], p["personnage"], p["variante"]
    chemin = f"{P}/Personnages/{who}"
    nom = f"SKM_{who}_v{q}"
    if EAL.does_asset_exist(f"{chemin}/{nom}") and not FORCE and not COIFFES and not (TETES and p.get("mh")):
        return unreal.load_asset(f"{chemin}/{nom}")
    sk = squelette(sexe)
    if (COIFFES or TETES) and EAL.does_asset_exist(f"{chemin}/{nom}"):
        # un réimport par-dessus l'ancien maillage donne des tailles fausses (x100 ou x0,01 selon la session) : suppression, puis import neuf
        EAL.delete_asset(f"{chemin}/{nom}")
    ui = options_personnage(sk)
    t = tache(PASS / p["fichier"], chemin, nom, ui, unreal.FbxFactory())
    AT.import_asset_tasks([t])
    mesh = next((o for o in t.get_objects() if isinstance(o, unreal.SkeletalMesh)), None)
    for essai in range(3):                               # taille contrôlée : l'import FBX change parfois d'échelle en cours de session (un corps de 184 m, 22/12)
        demi = mesh.get_bounds().box_extent.z if mesh else 90.0
        if 60.0 < demi < 130.0:
            break
        # premier réessai tel quel : l'écart ne touche souvent qu'un import, et le corriger fausse le suivant (23/12)
        ech = 1.0 if essai == 0 else 0.01 if demi > 1000.0 else 100.0 if demi < 5.0 else 90.0 / demi
        log("taille fausse", nom, round(demi, 2), "cm : réimport, échelle", ech)
        del mesh
        EAL.delete_asset(f"{chemin}/{nom}")
        ui = options_personnage(sk)
        ui.skeletal_mesh_import_data.set_editor_property("import_uniform_scale", ech)
        t = tache(PASS / p["fichier"], chemin, nom, ui, unreal.FbxFactory())
        AT.import_asset_tasks([t])
        mesh = next((o for o in t.get_objects() if isinstance(o, unreal.SkeletalMesh)), None)
    if mesh is None or not 60.0 < mesh.get_bounds().box_extent.z < 130.0:
        log("ÉCHEC import", p["fichier"], mesh and mesh.get_bounds().box_extent.z)
        return None
    if sk is None:                                       # premier personnage de ce sexe : son squelette devient celui de tous
        s = mesh.get_editor_property("skeleton")
        EAL.make_directory(f"{P}/Squelettes")
        EAL.rename_asset(s.get_path_name().split(".")[0], f"{P}/Squelettes/SK_Passant_{sexe}")
        log("squelette", sexe, "créé :", f"{P}/Squelettes/SK_Passant_{sexe}")
    return mesh


def corrige_racine(a):
    """L'os `root` du squelette porte l'échelle 100 (mètres vers centimètres) ; la piste `root` des clips n'a pas d'échelle et la remet à 1 :
    le personnage fait alors 1,7 cm (invisible). On réécrit la piste avec l'échelle 100 sur toutes les images. Rend vrai si la piste a été changée."""
    AL = unreal.AnimationLibrary
    n = AL.get_num_keys(a)
    t_fin = a.get_editor_property("sequence_length")
    pose = [AL.get_bone_pose_for_time(a, "root", t_fin * i / max(n - 1, 1), False) for i in range(n)]
    if abs(pose[0].scale3d.x - 100.0) < 1.0:
        return False
    pos = [t.translation for t in pose]
    rot = [t.rotation for t in pose]
    ech = [unreal.Vector(100.0, 100.0, 100.0)] * n
    a.controller.set_bone_track_keys("root", pos, rot, ech, False)
    return True


def importe_animations(inv):
    n = 0
    for sexe in ("F", "M"):
        sk = squelette(sexe)
        a_faire = []
        for nom, info in inv["clips"][sexe].items():
            dest = f"{P}/Animations/{sexe}"
            if EAL.does_asset_exist(f"{dest}/A_{sexe}_{nom}") and not FORCE_ANIM:
                continue
            a_faire.append(tache(PASS / info["fichier"], dest, f"A_{sexe}_{nom}", options_animation(sk), unreal.FbxFactory()))
        if a_faire:
            AT.import_asset_tasks(a_faire)
            for t in a_faire:
                objs = [o for o in t.get_objects() if isinstance(o, unreal.AnimSequence)]
                if not objs:
                    log("ÉCHEC animation", t.filename)
                    continue
                corrige_racine(objs[0])
                EAL.save_loaded_asset(objs[0])
                n += 1
    log("animations importées :", n)


# ------------------------------------------------------------------ textures et matériaux
def importe_textures(who):
    """Textures d'un personnage (couleur sRGB, relief en carte de normales). Rend {(partie, 'color'|'normal'): texture}."""
    dossier = PASS / "Personnages" / who / "textures"
    res, taches = {}, []
    for f in sorted(dossier.glob("*")):
        m = re.match(r".*?_([a-z0-9]+)_(color|normal)\.(jpg|png)$", f.name.lower())
        if not m:
            continue
        nom = "T_" + f.stem
        dest = f"{P}/Textures/{who}"
        chemin = f"{dest}/{nom}"
        if not EAL.does_asset_exist(chemin) or FORCE:
            t = tache(f, dest, nom, None, unreal.TextureFactory())
            t.options = None
            taches.append((t, m.group(2)))
        res[(m.group(1), m.group(2))] = chemin
    if taches:
        AT.import_asset_tasks([t for t, _ in taches])
        for t, genre in taches:
            for o in t.get_objects():
                if isinstance(o, unreal.Texture2D):
                    if genre == "normal":
                        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                        o.set_editor_property("srgb", False)
                    EAL.save_loaded_asset(o)
    return res


FORCE_MAT = FORCE or ENV.get("VC_FORCE_MAT") == "1"        # reconstruit les matériaux maîtres en place (les instances et leurs textures restent)
FORCE_POSES = FORCE or ENV.get("VC_FORCE_POSES") == "1"    # refait les animations ajoutées (marche au téléphone, sac, instruments, peintre)
# Données primitives personnalisées du composant Mesh de chaque personne (écrites par `habille`, lues par M_Passant) :
# 0-2 couleur du haut, 3-5 couleur du bas (blanc = tenue d'origine), 6-8 teint de la peau (multiplicateur).
CPD = ("HautR", "HautG", "HautB", "BasR", "BasG", "BasB", "TeintR", "TeintG", "TeintB")


def maitre_passant(nom, masque=False, uni=False):
    """Matériau maître. Corps et visages (`M_Passant`) : texture de couleur et de relief ; la tenue est reteinte d'après la couleur de sommet `zone`
    (R haut, G bas, B luminosité du tissu), la peau d'après le teint, comme blender/people.py (dye, tone) ; les couleurs viennent des données
    primitives personnalisées du composant (une même instance sert à toute la foule). Modèle d'ombrage « Subsurface » : la peau diffuse la lumière
    (sous-couleur rouge, force donnée par le masque de peau), les tissus sont très rugueux avec un léger voile de bord (sheen) et une trame fine
    visible de près, le cuir et les chaussures (sous 7 cm du sol) sont plus lisses. `M_Passant_Cheveux` : masque d'opacité, reflet adouci, anisotropie.
    `M_Passant_Uni` : accessoires fondus dans le maillage (couleur unie)."""
    chemin = f"{P}/Materiaux"
    existe = EAL.does_asset_exist(f"{chemin}/{nom}")
    if existe:
        m = unreal.load_asset(f"{chemin}/{nom}")
        if "V10" in [str(x) for x in MEL.get_scalar_parameter_names(m)] and not FORCE_MAT:
            return m
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(nom, chemin, unreal.Material, unreal.MaterialFactoryNew())
    L = MEL

    def n(cls, x, y, **p):
        e = L.create_material_expression(m, cls, x, y)
        regle(e, **p)
        return e

    def sp(nom_, val, y, **p):
        return n(unreal.MaterialExpressionScalarParameter, -1300, y, parameter_name=nom_, default_value=val, **p)

    def vp(nom_, val, y):
        return n(unreal.MaterialExpressionVectorParameter, -1300, y, parameter_name=nom_, default_value=unreal.LinearColor(*val))

    def tp(nom_, defaut, y, normal=False):
        e = n(unreal.MaterialExpressionTextureSampleParameter2D, -1300, y, parameter_name=nom_, texture=unreal.load_asset(defaut))
        if normal:
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        return e

    def custom(desc, code, entrees, x, y, sortie):
        c = n(unreal.MaterialExpressionCustom, x, y, description=desc, output_type=sortie, code=code)
        liste = []
        for nom_ in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", nom_)
            liste.append(ci)
        c.set_editor_property("inputs", liste)
        return c

    def lie(a, sa, b, eb):
        L.connect_material_expressions(a, sa, b, eb)

    def masque_comp(src, r, g, b, a, x, y):
        c = n(unreal.MaterialExpressionComponentMask, x, y, r=r, g=g, b=b, a=a)
        lie(src, "", c, "")
        return c

    def vec3(trois, x, y):
        ab = n(unreal.MaterialExpressionAppendVector, x, y)
        lie(trois[0], "", ab, "A")
        lie(trois[1], "", ab, "B")
        abc = n(unreal.MaterialExpressionAppendVector, x + 150, y)
        lie(ab, "", abc, "A")
        lie(trois[2], "", abc, "B")
        return abc
    FL3, FL4, FL1 = unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT4, unreal.CustomMaterialOutputType.CMOT_FLOAT1
    sp("V10", 0.0, -1500)                                           # repère de version : sans lui, le matériau est reconstruit
    if uni:
        coul = vp("Couleur", (.5, .5, .5, 1), 0)
        L.connect_material_property(coul, "", unreal.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(sp("Rugosite", .6, 200), "", unreal.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(sp("Metal", 0.0, 300), "", unreal.MaterialProperty.MP_METALLIC)
    elif masque:
        tex = tp("Couleur", "/Engine/EngineResources/WhiteSquareTexture", 0)
        rel = tp("Relief", "/Engine/EngineMaterials/DefaultNormal", 300, normal=True)
        L.connect_material_property(rel, "", unreal.MaterialProperty.MP_NORMAL)
        nw = n(unreal.MaterialExpressionPixelNormalWS, -1300, 600)
        cv = n(unreal.MaterialExpressionCameraVectorWS, -1300, 700)
        ch = custom("Cheveux", HLSL_CHEVEUX, ("Base", "N", "CV"), -700, 0, FL3)
        lie(tex, "RGB", ch, "Base")
        lie(nw, "", ch, "N")
        lie(cv, "", ch, "CV")
        L.connect_material_property(ch, "", unreal.MaterialProperty.MP_BASE_COLOR)
        L.connect_material_property(tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
        regle(m, blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True)
        L.connect_material_property(sp("Rugosite", .42, 400), "", unreal.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(sp("Spec", .55, 500), "", unreal.MaterialProperty.MP_SPECULAR)
        try:
            L.connect_material_property(sp("Aniso", .6, 600), "", unreal.MaterialProperty.MP_ANISOTROPY)
        except Exception as e:
            log("anisotropie non branchée :", str(e)[:70])
    else:
        tex = tp("Couleur", "/Engine/EngineResources/WhiteSquareTexture", 0)
        rel = tp("Relief", "/Engine/EngineMaterials/DefaultNormal", 300, normal=True)
        flou = tp("Couleur", "/Engine/EngineResources/WhiteSquareTexture", -300)
        flou.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_MIP_BIAS)
        flou.set_editor_property("const_mip_value", 4)
        vc = n(unreal.MaterialExpressionVertexColor, -1300, 600)
        uv = n(unreal.MaterialExpressionTextureCoordinate, -1300, 700)
        wp = n(unreal.MaterialExpressionWorldPosition, -1300, 800)
        # hauteur dans le maillage, au repos : ObjectPositionWS est le CENTRE des limites, pas les pieds (tout le bas du corps prenait la rugosité du cuir)
        ps = n(unreal.MaterialExpressionPreSkinnedPosition, -1300, 900)
        op = n(unreal.MaterialExpressionVertexInterpolator, -1100, 900)
        lie(ps, "", op, "")
        pd = n(unreal.MaterialExpressionPixelDepth, -1300, 1000)
        nw = n(unreal.MaterialExpressionPixelNormalWS, -1300, 1100)
        cv = n(unreal.MaterialExpressionCameraVectorWS, -1300, 1200)
        tete = sp("Tete", 0.0, 1300)
        cpd = [sp(nom_, 1.0, 1400 + 100 * i, use_custom_primitive_data=True, primitive_data_index=i) for i, nom_ in enumerate(CPD)]
        haut, bas, teint = vec3(cpd[0:3], -1100, 1400), vec3(cpd[3:6], -1100, 1700), vec3(cpd[6:9], -1100, 2000)
        force = sp("Force", 0.0, 2300, use_custom_primitive_data=True, primitive_data_index=9)          # 1 : tout le tissu prend la couleur du haut (rite)
        tenue = custom("Tenue et teint", HLSL_TENUE, ("Base", "Zone", "Haut", "Bas", "Teint", "Tete", "Flou", "Part", "Force"), -700, 0, FL4)
        for src, so, ent in ((tex, "RGB", "Base"), (vc, "RGB", "Zone"), (haut, "", "Haut"), (bas, "", "Bas"), (teint, "", "Teint"), (tete, "", "Tete"), (flou, "RGB", "Flou"), (vc, "A", "Part"), (force, "", "Force")):
            lie(src, so, tenue, ent)
        # voile de bord du tissu : calculé à part (la normale de pixel ne peut pas entrer dans la chaîne qui produit la normale)
        voile = custom("Voile du tissu", HLSL_VOILE, ("Col", "N", "CV"), -700, -300, FL3)
        for src, so, ent in ((tenue, "", "Col"), (nw, "", "N"), (cv, "", "CV")):
            lie(src, so, voile, ent)
        prop = custom("Rugosité et lustre", HLSL_PROPS, ("Col", "H"), -700, 400, FL4)
        for src, ent in ((tenue, "Col"), (op, "H")):
            lie(src, "", prop, ent)
        nor = custom("Trame du tissu", HLSL_TRAME, ("Rel", "UV", "D", "Col", "Prop"), -700, 800, FL3)
        for src, so, ent in ((rel, "RGB", "Rel"), (uv, "", "UV"), (pd, "", "D"), (tenue, "", "Col"), (prop, "", "Prop")):
            lie(src, so, nor, ent)
        rgb = voile
        L.connect_material_property(rgb, "", unreal.MaterialProperty.MP_BASE_COLOR)
        sous = n(unreal.MaterialExpressionMultiply, -300, 100)
        peau_seule = n(unreal.MaterialExpressionMultiply, -420, 60)      # la lumière ne traverse que la peau : sur le tissu, elle dessinait un liseré blanc au soleil
        lie(rgb, "", peau_seule, "A")
        lie(masque_comp(tenue, False, False, False, True, -560, 60), "", peau_seule, "B")
        lie(peau_seule, "", sous, "A")
        sous.set_editor_property("const_b", 1.0)
        # Cette couleur s'ajoute à la lumière diffuse : à pleine force (1 ; 0,55 ; 0,42), mains et jambes étaient 1,5 fois plus claires que le visage et orange au soleil (23/12)
        rouge = n(unreal.MaterialExpressionConstant3Vector, -450, 150, constant=unreal.LinearColor(0.12, 0.09, 0.075, 1.0))
        lie(rouge, "", sous, "B")
        L.connect_material_property(sous, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        opa = n(unreal.MaterialExpressionConstant, -300, 250, r=0.8)
        L.connect_material_property(opa, "", unreal.MaterialProperty.MP_OPACITY)
        L.connect_material_property(masque_comp(prop, True, False, False, False, -450, 400), "", unreal.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(masque_comp(prop, False, True, False, False, -450, 500), "", unreal.MaterialProperty.MP_SPECULAR)
        L.connect_material_property(nor, "", unreal.MaterialProperty.MP_NORMAL)
        regle(m, shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE)
    try:
        L.recompile_material(m)
    except RuntimeError as e:                                     # -nullrhi : compilé au premier démarrage avec carte graphique
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.save_loaded_asset(m)
    return m


HLSL_TENUE = """
float3 c = Flou;                                                       // peau ou tissu : jugé sur la texture floue (mip + 4), sinon les tissus bruns ressortent en damiers
float mx = max(c.r, max(c.g, c.b));
float mn = min(c.r, min(c.g, c.b));
float d = mx - mn;
float sat = mx > 0.0001 ? d / mx : 0.0;
float h = 0.0;
if (d > 0.0001)
{
    if (mx == c.r) h = fmod((c.g - c.b) / d + 6.0, 6.0);
    else if (mx == c.g) h = (c.b - c.r) / d + 2.0;
    else h = (c.r - c.g) / d + 4.0;
    h /= 6.0;
}
float rouge = h > 0.5 ? h - 1.0 : h;                                   // teinte centrée sur le rouge
float peau0 = (1.0 - smoothstep(0.085, 0.105, rouge)) * smoothstep(0.24, 0.36, sat) * smoothstep(-0.025, -0.01, rouge);
peau0 = lerp(peau0, Part < 0.5 ? 1.0 : 0.0, smoothstep(0.12, 0.3, abs(Part - 0.5)));                 // Part : face de peau (0) ou de tissu (1), décidée dans Blender (tissu_faces)
float tissu = 1.0 - peau0;
c = Base;
float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
float pli = pow(clamp(lum / max(Zone.b, 0.02), 0.03, 2.2), 0.55);       // plis adoucis : les motifs de la tenue d'origine ressortaient en mouchetures
float3 col = c;
float fh = Zone.r * tissu * (Haut.r > 0.995 && Haut.g > 0.995 && Haut.b > 0.995 ? 0.0 : 1.0);
col = lerp(col, Haut * pli, saturate(fh));
float fb = Zone.g * tissu * (Bas.r > 0.995 && Bas.g > 0.995 && Bas.b > 0.995 ? 0.0 : 1.0);
col = lerp(col, Bas * pli, saturate(fb));
col = lerp(col, Haut * pli, saturate(Force * tissu * (1.0 - Tete) * (1.0 - fh - fb)));
// peau : seule la peau orangée du corps ; tout le visage (sauf les yeux, sourcils et cils sombres)
float m = (1.0 - smoothstep(0.095, 0.125, rouge)) * smoothstep(0.14, 0.3, sat) * smoothstep(-0.06, -0.03, rouge);
m *= lerp(1.0, Part < 0.5 ? 1.0 : 0.0, smoothstep(0.12, 0.3, abs(Part - 0.5)));
float peau = saturate(max(m, Tete * smoothstep(0.02, 0.08, lum)));
float3 pe = col * Teint;
float lp = dot(pe, float3(0.2126, 0.7152, 0.0722));
pe = lerp(pe, float3(lp, lp, lp), 0.36);                               // 0,22 est déjà compensé dans le teint (passants.teint_mh) : reste 18 %, comme les visages (M_MH_Peau)
col = lerp(col, pe, peau);
// un tissu blanc renvoie au plus 80 % de la lumière : au-dessus, la tenue semblait éclairée de l'intérieur (22/12)
float hautc = max(col.r, max(col.g, col.b));
col *= hautc > 0.6 ? (0.6 + 0.2 * (1.0 - exp(-(hautc - 0.6) * 2.0))) / hautc : 1.0;
return float4(col, peau);
"""
HLSL_VOILE = """
// voile du tissu : bords légèrement éclaircis (sheen), jamais sur la peau
float nv = saturate(dot(normalize(N), normalize(CV)));
return Col.rgb + Col.rgb * pow(1.0 - nv, 3.0) * (1.0 - Col.a) * 0.2;
"""
HLSL_PROPS = """
float peau = Col.a;
float lum = dot(Col.rgb, float3(0.2126, 0.7152, 0.0722));
float tissu = 1.0 - peau;
float h = H.z;                                                          // hauteur au-dessus de la plante des pieds, en cm, au repos
float chaus = (1.0 - smoothstep(5.0, 9.0, h)) * tissu;
float rp = 0.64 - 0.12 * saturate((lum - 0.4) * 2.5);                   // peau : un peu plus lustrée là où elle est claire (front, nez)
float rug = lerp(0.9, rp, peau);
rug = lerp(rug, 0.4, chaus);
float spec = lerp(0.3, 0.33, peau);
spec = lerp(spec, 0.5, chaus);
return float4(rug, spec, chaus, 0.0);
"""
HLSL_TRAME = """
float2 g = UV * 380.0 * 6.2832;
float2 w = float2(cos(g.x) * sin(g.y), sin(g.x) * cos(g.y));
float f = (1.0 - Col.a) * (1.0 - Prop.z) * (1.0 - smoothstep(60.0, 180.0, D));
return normalize(Rel + float3(w * 0.22 * f, 0.0));
"""
HLSL_CHEVEUX = """
float nv = saturate(dot(normalize(N), normalize(CV)));
return Base * (1.0 + pow(1.0 - nv, 2.5) * 0.7);
"""


def instance(nom, maitre, params, textures=None):
    """Instance de matériau `nom` (créée si besoin) ; ses paramètres sont toujours réécrits (les instances existantes suivent les changements de réglage)."""
    chemin = f"{P}/Materiaux/{nom}"
    if EAL.does_asset_exist(chemin) and not FORCE:
        mi = unreal.load_asset(chemin)
    else:
        if EAL.does_asset_exist(chemin):
            EAL.delete_asset(chemin)
        mi = AT.create_asset(nom, f"{P}/Materiaux", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, maitre)
    for k, v in (params or {}).items():
        if isinstance(v, (tuple, list)):
            MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0) if len(v) == 3 else unreal.LinearColor(*v))
        else:
            MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    for k, v in (textures or {}).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, unreal.load_asset(v))
    EAL.save_loaded_asset(mi)
    return mi


def materiaux_personnage(who, textures, maitres):
    """Instances pour les emplacements d'un personnage : M_<who>_<partie> (corps, tête, cheveux...). Rend {emplacement: instance}."""
    res = {}
    for (partie, genre), chemin in textures.items():
        if genre != "color":
            continue
        slot = f"M_{who}_{'hair' if partie == 'opacity' else partie}"
        rel = textures.get((partie, "normal"))
        tx = {"Couleur": chemin}
        if rel:
            tx["Relief"] = rel
        par = {"Tete": 1.0} if partie == "head" else {}
        mi = instance("MI_" + slot, maitres["cheveux"] if partie == "opacity" else maitres["peau"], par, tx)
        res[slot] = mi
    return res


# Accessoires dont la teinte est celle du matériau Blender (materials.py), pas celle des faces : l'export les nomme « ffffff » (lunettes de soleil blanches sinon).
ACC_FIXES = {"carglass": ((.012, .014, .016), .06), "rubber": ((.016, .016, .017), .5)}


def params_acc(nom):
    """Couleur et rugosité d'un accessoire fondu dans le maillage, d'après son emplacement M_acc_<ancien>_<hex> ; None si ce n'en est pas un."""
    m = re.match(r"M_acc_(.*)_([0-9a-f]{6})$", nom)
    if not m:
        return None
    if m.group(1) in ACC_FIXES:
        c, rug = ACC_FIXES[m.group(1)]
    else:
        c, rug = tuple((int(m.group(2)[k:k + 2], 16) / 255.0) ** 2.2 for k in (0, 2, 4)), .6
    return {"Couleur": c, "Rugosite": rug}


def lunettes_sombres():
    """Remet la teinte des accessoires fixes dans les instances déjà importées (sans réimporter les personnages)."""
    uni = unreal.load_asset(f"{P}/Materiaux/M_Passant_Uni")
    for ancien in ACC_FIXES:
        nom = f"M_acc_{ancien}_ffffff"
        if uni and EAL.does_asset_exist(f"{P}/Materiaux/MI_{nom}"):
            instance("MI_" + nom, uni, params_acc(nom))
            log("accessoire fondu, teinte :", nom)


# ------------------------------------------------------------------ têtes MetaHuman (blender/tetes_mh.py) : peau, œil, cils, cheveux en cartes
MH_DOSSIER = PASS.parent / "mh"
TETES = ENV.get("VC_TETES") in ("1", "F", "M")                 # réimporte les personnages à tête MetaHuman (après export_passants.py --tetes)


def maitre_mh(genre):
    """Matériaux maîtres des têtes. Peau : profil de diffusion d'Epic (celui de Camille), relief des pores, rugosité tirée du relief et de la couleur ;
    cheveux et cils : modèle « Hair », couverture adoucie par un tramage temporel ; œil : cornée lisse."""
    nom, chemin = {"peau": "M_MH_Peau", "poils": "M_MH_Cheveux", "cils": "M_MH_Cheveux", "oeil": "M_MH_Oeil"}[genre], f"{P}/Materiaux"
    if EAL.does_asset_exist(f"{chemin}/{nom}"):
        m = unreal.load_asset(f"{chemin}/{nom}")
        if "V3" in [str(x) for x in MEL.get_scalar_parameter_names(m)] and not FORCE_MAT:
            return m
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(nom, chemin, unreal.Material, unreal.MaterialFactoryNew())
    L, MP = MEL, unreal.MaterialProperty

    def n(cls, x, y, **par):
        e = L.create_material_expression(m, cls, x, y)
        regle(e, **par)
        return e

    def sp(nom_, val, y):
        return n(unreal.MaterialExpressionScalarParameter, -900, y, parameter_name=nom_, default_value=val)

    def code(texte, entrees, y, sortie=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
        c = n(unreal.MaterialExpressionCustom, -400, y, output_type=sortie, code=texte)
        L_ = []
        for k in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", k)
            L_.append(ci)
        c.set_editor_property("inputs", L_)
        for k, (e, so) in entrees.items():
            L.connect_material_expressions(e, so, c, k)
        return c
    FL3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
    sp("V3", 0., -900)
    tex = n(unreal.MaterialExpressionTextureSampleParameter2D, -900, 0, parameter_name="Couleur", texture=unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture"))
    if genre == "peau":
        rel = n(unreal.MaterialExpressionTextureSampleParameter2D, -900, 300, parameter_name="Relief", texture=unreal.load_asset("/Engine/EngineMaterials/DefaultNormal"),
                sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        # visages et corps trop orange au soleil (mesuré le 23/12 : rouge/vert 5,4 et 5,7 à l'image) : même désaturation de 18 % des deux côtés
        doux = code("return lerp(C, dot(C, float3(0.2126, 0.7152, 0.0722)).xxx, 0.18);", {"C": (tex, "RGB")}, -100, FL3)
        L.connect_material_property(doux, "", MP.MP_BASE_COLOR)
        L.connect_material_property(rel, "RGB", MP.MP_NORMAL)
        # lèvres et zones rouges plus lustrées ; creux des pores plus mats
        rug = code("float rouge = saturate((C.r - C.g) * 5.0 - 0.35); return clamp(Rug + (1.0 - N.z) * 0.5 - rouge * 0.1, 0.25, 0.8);",
                   {"C": (tex, "RGB"), "N": (rel, "RGB"), "Rug": (sp("Rugosite", .54, 600), "")}, 500)
        L.connect_material_property(rug, "", MP.MP_ROUGHNESS)
        L.connect_material_property(sp("Specular", .32, 700), "", MP.MP_SPECULAR)
        L.connect_material_property(sp("Diffusion", .9, 800), "", MP.MP_OPACITY)
        regle(m, shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE,
              subsurface_profile=unreal.load_asset("/MetaHumanCharacter/Lookdev_UHM/Skin/Materials/SSP_skin_unified"))
    elif genre == "oeil":
        L.connect_material_property(tex, "RGB", MP.MP_BASE_COLOR)
        L.connect_material_property(sp("Rugosite", .07, 600), "", MP.MP_ROUGHNESS)
        L.connect_material_property(sp("Specular", .5, 700), "", MP.MP_SPECULAR)
    else:
        teinte = n(unreal.MaterialExpressionVectorParameter, -900, 300, parameter_name="Teinte", default_value=unreal.LinearColor(.05, .03, .02, 1))
        coul = code("return clamp(T * (0.35 + 1.1 * C), 0.0, 0.6);", {"C": (tex, "RGB"), "T": (teinte, "")}, 0, FL3)
        L.connect_material_property(coul, "", MP.MP_BASE_COLOR)
        tr = n(unreal.MaterialExpressionCustom, -400, 300, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
               code="float b = InterleavedGradientNoise(Parameters.SvPosition.xy, ResolvedView.StateFrameIndexMod8); return A * 1.35 - 0.1 + (b - 0.5) * 0.45;")
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", "A")
        tr.set_editor_property("inputs", [ci])
        L.connect_material_expressions(tex, "A", tr, "A")
        L.connect_material_property(tr, "", MP.MP_OPACITY_MASK)
        L.connect_material_property(sp("Rugosite", .42, 600), "", MP.MP_ROUGHNESS)
        L.connect_material_property(sp("Specular", .25, 700), "", MP.MP_SPECULAR)
        L.connect_material_property(sp("Diffusion", .12, 800), "", MP.MP_METALLIC)                   # « Scatter » du modèle Hair
        L.connect_material_property(n(unreal.MaterialExpressionConstant3Vector, -900, 900, constant=unreal.LinearColor(0, 1, 0, 1)), "", MP.MP_NORMAL)     # sens de la mèche
        regle(m, blend_mode=unreal.BlendMode.BLEND_MASKED, two_sided=True, shading_model=unreal.MaterialShadingModel.MSM_HAIR, opacity_mask_clip_value=.33)
    m.set_editor_property("used_with_skeletal_mesh", True)
    try:
        L.recompile_material(m)
    except RuntimeError as e:
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.save_loaded_asset(m)
    return m


def textures_mh(noms):
    """Importe les images de out/vieux_carre/mh citées ; rend {chemin relatif: asset}."""
    dest, res, taches = f"{P}/Textures/MH", {}, []
    for rel in sorted(noms):
        f = MH_DOSSIER / rel
        nom = f.stem if f.stem.startswith("T_MH_") else f"T_MH_{f.parent.name}_{f.stem}".replace("-", "_")
        nom = nom.replace("-", "_")
        res[rel] = f"{dest}/{nom}"
        if not EAL.does_asset_exist(res[rel]) or FORCE:
            t = tache(f, dest, nom, None, unreal.TextureFactory())
            t.options = None
            taches.append((t, "Normal" in f.stem))
    if taches:
        AT.import_asset_tasks([t for t, _ in taches])
        for t, normale in taches:
            for o in t.get_objects():
                if isinstance(o, unreal.Texture2D):
                    if normale:
                        o.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                        o.set_editor_property("srgb", False)
                    EAL.save_loaded_asset(o)
        log("textures de têtes importées :", len(taches))
    return res


def materiaux_mh(p):
    """Instances des emplacements M_MH_* d'un personnage."""
    fiche = p["mh"]["matieres"]
    tx = textures_mh({d[k] for d in fiche.values() for k in ("couleur", "relief") if k in d})
    res = {}
    for slot, d in fiche.items():
        par = {"Teinte": tuple(d["teinte"])} if d["genre"] in ("poils", "cils") else {}
        if d["genre"] == "cils":                            # cils : jamais brillants (ils paraissaient blancs au soleil)
            par.update(Teinte=tuple(min(.02, float(v)) for v in d["teinte"][:3]), Specular=.0, Diffusion=.0, Rugosite=.9)
        t = {"Couleur": tx[d["couleur"]]}
        if d["genre"] == "peau" and "relief" in d:
            t["Relief"] = tx[d["relief"]]
        res[slot] = instance("MI_" + slot.replace("-", "_"), maitre_mh(d["genre"]), par, t)
    return res


def niveaux(mesh):
    """Niveaux de détail d'un personnage : une tête réelle a trois fois plus de triangles, ils ne servent qu'à quelques mètres."""
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    if sub.get_lod_count(mesh) < 4:
        ok = sub.regenerate_lod(mesh, 4, False, False)
        log("niveaux de détail", mesh.get_name(), ok, [sub.get_num_verts(mesh, i) for i in range(sub.get_lod_count(mesh))])


def affecte(mesh, par_slot, maitres):
    """Matériaux des emplacements : textures du personnage ; accessoires fondus dans le maillage : M_acc_<ancien>_<hex> (couleur sRGB 8 bits dans le nom)."""
    sm = list(mesh.get_editor_property("materials"))
    for st in sm:
        nom = str(st.get_editor_property("material_slot_name"))
        mi = par_slot.get(nom)
        if mi is None:
            par = params_acc(nom)
            if par:                                         # accessoire : couleur unie
                mi = instance("MI_" + nom, maitres["uni"], par)
        if mi is not None:
            st.set_editor_property("material_interface", mi)
        else:
            log("emplacement sans matériau :", mesh.get_name(), nom)
    mesh.set_editor_property("materials", sm)


def etape_assets():
    inv = lit_json(PASS / "passants.json")
    EAL.make_directory(f"{P}/Materiaux")
    maitres = {"peau": maitre_passant("M_Passant"), "cheveux": maitre_passant("M_Passant_Cheveux", masque=True),
               "uni": maitre_passant("M_Passant_Uni", uni=True)}
    for m in maitres.values():                             # sans cet usage, un matériau n'est pas compilé pour un maillage squelettique : gris par défaut en jeu
        if not m.get_editor_property("used_with_skeletal_mesh"):
            m.set_editor_property("used_with_skeletal_mesh", True)
            EAL.save_loaded_asset(m)
    liste = inv["personnages"][:LIMITE] if LIMITE else inv["personnages"]
    if COIFFES:                                            # seules les variantes à coiffe sont réimportées (après people.HAT_DROP ; export_passants.py --coiffes)
        liste = [p for p in liste if any(a in ("casquette", "paille", "feutre") for a in p["accessoires"]) and ENV.get("VC_COIFFES") in ("1", p["sexe"])]
        log("coiffes : réimport de", len(liste), "personnages")
    if TETES:                                              # têtes MetaHuman réimportées, seules (VC_TETES=F ou M : un sexe ; VC_PERSOS : quelques noms)
        qui = [x for x in (ENV.get("VC_PERSOS") or "").split(",") if x]
        liste = [p for p in liste if p.get("mh") and ENV.get("VC_TETES") in ("1", p["sexe"]) and (not qui or p["personnage"] in qui)]
        log("têtes MetaHuman : réimport de", len(liste), "personnages")
    for sexe in ("F", "M"):                                # d'abord un personnage de chaque sexe : il crée le squelette
        ref = inv["squelettes"][sexe]["reference"]
        p0 = next(p for p in inv["personnages"] if p["personnage"] == ref and p["variante"] == 0)
        if squelette(sexe) is None or FORCE:
            importe_personnage(inv, p0, True)
    importe_animations(inv)
    n = 0
    textures_faites = {}
    for p in liste:
        who = p["personnage"]
        if who not in textures_faites:
            tx = importe_textures(who)
            textures_faites[who] = materiaux_personnage(who, tx, maitres)
        mesh = importe_personnage(inv, p, False)
        if mesh is None:
            continue
        affecte(mesh, {**textures_faites[who], **(materiaux_mh(p) if p.get("mh") else {})}, maitres)
        if p.get("mh"):
            niveaux(mesh)
        EAL.save_loaded_asset(mesh)
        n += 1
        if n % 10 == 0:
            log(f"  personnages : {n}/{len(liste)}")
            unreal.SystemLibrary.collect_garbage()
    log("personnages importés :", n)
    EAL.save_directory(P, only_if_is_dirty=True, recursive=True)


# ------------------------------------------------------------------ animations ajoutées : haut du corps (téléphone, sac) et instruments
# Rocketbox n'a ni « marche au téléphone », ni « marche avec un sac », ni mouvement de musicien ou de peintre : on les fabrique à partir des clips existants.
# `fabrique_anim` duplique un clip (la marche, un repos...), y recopie à l'identique la pose d'un bras prise dans un autre clip à un instant donné
# (`copies`), puis ajoute des rotations (`mods`) exprimées dans le repère du personnage (composant) : x vers sa gauche, y vers l'avant, z vers le haut ;
# angle = deg + amp x sin(2 pi (t / per + ph)). Chaque rotation tourne l'os et tout ce qu'il porte autour de l'origine de l'os.
PARENT = {"Bip01-Pelvis": "root", "Bip01-Spine": "Bip01-Pelvis", "Bip01-Spine1": "Bip01-Spine", "Bip01-Spine2": "Bip01-Spine1", "Bip01-Neck": "Bip01-Spine2",
          "Bip01-Head": "Bip01-Neck"}
for _c in "RL":
    PARENT.update({f"Bip01-{_c}-Clavicle": "Bip01-Neck", f"Bip01-{_c}-UpperArm": f"Bip01-{_c}-Clavicle", f"Bip01-{_c}-Forearm": f"Bip01-{_c}-UpperArm",
                   f"Bip01-{_c}-Hand": f"Bip01-{_c}-Forearm"})
    for _k in range(5):
        PARENT[f"Bip01-{_c}-Finger{_k}"] = f"Bip01-{_c}-Hand"
        PARENT[f"Bip01-{_c}-Finger{_k}1"] = f"Bip01-{_c}-Finger{_k}"
        PARENT[f"Bip01-{_c}-Finger{_k}2"] = f"Bip01-{_c}-Finger{_k}1"


def bras(cote, doigts=True):
    """Os du bras d'un côté (R ou L), de l'épaule aux doigts."""
    os_ = [f"Bip01-{cote}-{x}" for x in ("Clavicle", "UpperArm", "Forearm", "Hand")]
    if doigts:
        os_ += [f"Bip01-{cote}-Finger{k}{j}" for k in range(5) for j in ("", "1", "2")]
    return os_


def qmul(a, b):
    """Produit de quaternions (x, y, z, w) : `a * b` applique b puis a."""
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx, aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def qinv(q):
    return (-q[0], -q[1], -q[2], q[3])


def qaxe(axe, deg):
    n = math.sqrt(sum(c * c for c in axe)) or 1.0
    s, c = math.sin(math.radians(deg) / 2), math.cos(math.radians(deg) / 2)
    return (axe[0] / n * s, axe[1] / n * s, axe[2] / n * s, c)


# Clips masculins dont le bras actif est le gauche (les pistes du bras droit n'existent pas) : on y copie le bras gauche.
COTE_SOURCE = {}


def main_de(sexe, clip):
    """Côté (R ou L) du bras qui travaille dans le clip source `clip` pour ce sexe."""
    return COTE_SOURCE.get((sexe, clip), "R")


def fabrique_anim(sexe, nom, base, copies=(), mods=(), nom_complet=None):
    """Crée `A_<sexe>_<nom>` (si absent) : clip `base`, avec les os de `copies` = [(clip source, instant en s, [os])] figés dans la pose de la source,
    puis les rotations `mods` = [{"os", "axe": (x, y, z), "deg", "amp", "per", "ph"}] appliquées dans l'ordre (`cycles` au lieu de `per` :
    nombre entier d'oscillations dans le clip, qui boucle alors sans saut). Rend l'animation."""
    AL = unreal.AnimationLibrary
    dest = nom_complet or f"{P}/Animations/{sexe}/A_{sexe}_{nom}"
    if EAL.does_asset_exist(dest):
        if not FORCE_POSES:
            return unreal.load_asset(dest)
        EAL.delete_asset(dest)
    src = unreal.load_asset(f"{P}/Animations/{sexe}/A_{sexe}_{base}")
    if src is None:
        raise RuntimeError(f"clip de base introuvable : {sexe} {base}")
    EAL.duplicate_asset(src.get_path_name().split(".")[0], dest)
    a = unreal.load_asset(dest)
    n = AL.get_num_keys(a)
    T = a.get_editor_property("sequence_length")
    temps = [T * i / max(n - 1, 1) for i in range(n)]
    loc = {}                                                    # os -> [(position, quaternion, échelle)] par image

    def lit(os_):
        if os_ not in loc:
            loc[os_] = [(t.translation, (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w), t.scale3d) for t in (AL.get_bone_pose_for_time(a, os_, ti, False) for ti in temps)]
        return loc[os_]
    modifies = set()
    for clip, t_src, liste in copies:
        sa = unreal.load_asset(f"{P}/Animations/{sexe}/A_{sexe}_{clip}") if EAL.does_asset_exist(f"{P}/Animations/{sexe}/A_{sexe}_{clip}") else None
        if sa is None:                                          # ex. hold_bag_idle_01 n'existe que pour le squelette féminin : on garde le bras de la marche
            log("clip source absent :", sexe, clip)
            continue
        t_src = min(t_src, sa.get_editor_property("sequence_length"))
        if main_de(sexe, clip) == "L":                          # bras gauche actif dans ce clip : on copie l'os homologue gauche
            liste = [o.replace("Bip01-R-", "Bip01-L-") for o in liste]
        for os_ in liste:
            t = AL.get_bone_pose_for_time(sa, os_, t_src, False)
            loc[os_] = [(t.translation, (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w), t.scale3d)] * n
            modifies.add(os_)
    for m in mods:
        os_ = m["os"]
        chaine = []
        o = PARENT.get(os_)
        while o:
            chaine.append(o)
            o = PARENT.get(o)
        chaine.reverse()                                       # de la racine au parent direct
        lit(os_)
        for o in chaine:
            lit(o)
        for i, ti in enumerate(temps):
            cp = (0.0, 0.0, 0.0, 1.0)
            for o in chaine:
                cp = qmul(cp, loc[o][i][1])
            per = T / m["cycles"] if "cycles" in m else m.get("per", 1.0)
            ang = m.get("deg", 0.0) + m.get("amp", 0.0) * math.sin(2 * math.pi * (ti / per + m.get("ph", 0.0)))
            nq = qmul(qinv(cp), qmul(qaxe(m["axe"], ang), qmul(cp, loc[os_][i][1])))
            p0, _, s0 = loc[os_][i]
            loc[os_][i] = (p0, nq, s0)
        modifies.add(os_)
    for os_ in modifies:
        pos = [unreal.Vector(v[0].x, v[0].y, v[0].z) for v in loc[os_]]
        rot = [unreal.Quat(v[1][0], v[1][1], v[1][2], v[1][3]) for v in loc[os_]]
        ech = [unreal.Vector(v[2].x, v[2].y, v[2].z) for v in loc[os_]]
        a.controller.set_bone_track_keys(os_, pos, rot, ech, False)
    EAL.save_loaded_asset(a)
    return a


MARCHES = ("marche", "flanerie", "marche_lente", "walk_neutral_02", "walk_cool_01", "walk_fast_01")
# (clip source, instant en s) de la pose du bras qui tient le téléphone à l'oreille, et du bras qui tient un sac ; main qui porte (R ou L)
POSE_TEL = ("cell_phone_talk_01", 6.0, "R")
POSE_SAC = ("hold_bag_idle_01", 6.0, "R")
# peintre : bras et rotations tirés à l'essai (voir foule_poses.py) ; chaque entrée : base, copies, mods. Les musiciens : `fabrique_jeu`.
BUSTE = [f"Bip01-{x}" for x in ("Spine", "Spine1", "Spine2", "Neck", "Head")]
POSES_JEU = {
    "peint": ("idle_neutral_01", [], [{"os": "Bip01-L-Forearm", "axe": (1, 0, 0), "deg": 80.0}, {"os": "Bip01-L-UpperArm", "axe": (1, 0, 0), "deg": 10.0},
                                       {"os": "Bip01-R-Forearm", "axe": (1, 0, 0), "deg": 75.0, "amp": 10.0, "per": 1.6}, {"os": "Bip01-R-UpperArm", "axe": (1, 0, 0), "deg": 35.0}]),
}


# Musiciens : poses, objets portés et distribution, écrits par tools/pose_musiciens.py (cinématique inverse dans Blender) ; vide : la ville garde ses passants, sans musiciens.
MUSICIENS = lit_json(PROJET / "Data" / "musiciens.json") if (PROJET / "Data" / "musiciens.json").exists() else {}
# balancement du buste (l'instrument et les mains suivent) : rotations de Bip01-Spine, en cycles entiers sur le clip ; 6 cycles : un balancement pour quatre temps
BALANCE = [{"axe": (0, 1, 0), "amp": 2.2, "cycles": 6}, {"axe": (1, 0, 0), "amp": 0.9, "cycles": 12}]
VERSION_JEU = 1


def qmix(a, b, u):
    """Du quaternion a au quaternion b (chemin court), u de 0 à 1."""
    d = sum(x * y for x, y in zip(a, b))
    if d < 0:
        b, d = tuple(-x for x in b), -d
    if d > 0.9995:
        q = tuple(x + (y - x) * u for x, y in zip(a, b))
    else:
        t = math.acos(d)
        q = tuple((math.sin((1 - u) * t) * x + math.sin(u * t) * y) / math.sin(t) for x, y in zip(a, b))
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def fabrique_jeu(nom, d):
    """`A_<sexe>_<nom>` d'un musicien : buste, tête et bras figés à t = 0 du clip de base (l'instrument est rigide : bouche et mains ne glissent pas dessus), jambes et
    bassin vivants ; les mains passent d'une position à l'autre (`cles`, dans l'ordre `suite`, `cycles` fois par clip ; `transition` : part du temps passée à bouger).
    À t = 0 : première position, celle où les objets sont modelés. Refait quand les réglages changent (étiquette VC_jeu)."""
    AL, sexe = unreal.AnimationLibrary, d["sexe"]
    dest, base = f"{P}/Animations/{sexe}/A_{sexe}_{nom}", f"{P}/Animations/{sexe}/A_{sexe}_{d['base']}"
    marque = hashlib.sha1(json.dumps([VERSION_JEU, BALANCE, {k: d[k] for k in ("base", "cles", "suite", "cycles", "transition")}], sort_keys=True).encode()).hexdigest()[:16]
    if EAL.does_asset_exist(dest):
        if not FORCE_POSES and EAL.get_metadata_tag(unreal.load_asset(dest), "VC_jeu") == marque:
            return False
        EAL.delete_asset(dest)
    EAL.duplicate_asset(base, dest)
    a = unreal.load_asset(dest)
    n, T = AL.get_num_keys(a), a.get_editor_property("sequence_length")
    temps = [T * i / max(n - 1, 1) for i in range(n)]
    quat = lambda t: (t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w)
    figes = BUSTE + bras("R") + bras("L")
    T0 = {o: AL.get_bone_pose_for_time(a, o, 0.0, False) for o in {"root", "Bip01-Pelvis", *figes}}
    rot0 = {o: quat(t) for o, t in T0.items()}

    def parent_comp(o, rot):
        q, ch = (0.0, 0.0, 0.0, 1.0), []
        o = PARENT.get(o)
        while o:
            ch.append(o)
            o = PARENT.get(o)
        for x in reversed(ch):
            q = qmul(q, rot[x])
        return q

    def tourne(rot, o, axe, deg):
        cp = parent_comp(o, rot)
        rot[o] = qmul(qinv(cp), qmul(qaxe(axe, deg), qmul(cp, rot[o])))
    poses = []
    for mods in d["cles"]:
        rot = dict(rot0)
        for m in mods:
            tourne(rot, m["os"], m["axe"], m["deg"])
        poses.append(rot)
    suite_, tr = d["suite"], d["transition"]
    pistes = {o: [] for o in figes}
    bassin = [(quat(AL.get_bone_pose_for_time(a, "root", t, False)), quat(AL.get_bone_pose_for_time(a, "Bip01-Pelvis", t, False))) for t in temps]
    for i, t in enumerate(temps):
        u = (i / max(n - 1, 1) * d["cycles"] * len(suite_)) % len(suite_)
        k, f = int(u), u % 1.0
        x = max(0.0, (f - (1 - tr)) / tr)
        x = x * x * (3 - 2 * x)
        A, B = poses[suite_[k]], poses[suite_[(k + 1) % len(suite_)]]
        rot = {o: qmix(A[o], B[o], x) if x > 0 else A[o] for o in figes}
        rot["root"], rot["Bip01-Pelvis"] = bassin[i]
        for m in BALANCE:
            tourne(rot, "Bip01-Spine", m["axe"], m["amp"] * math.sin(2 * math.pi * m["cycles"] * t / T))
        for o in figes:
            q = rot[o]
            if pistes[o] and sum(x_ * y_ for x_, y_ in zip(q, pistes[o][-1])) < 0:
                q = tuple(-x_ for x_ in q)
            pistes[o].append(q)
    for o in figes:
        p, e = T0[o].translation, T0[o].scale3d
        a.controller.set_bone_track_keys(o, [unreal.Vector(p.x, p.y, p.z)] * n, [unreal.Quat(*q) for q in pistes[o]], [unreal.Vector(e.x, e.y, e.z)] * n, False)
    EAL.set_metadata_tag(a, "VC_jeu", marque)
    EAL.save_loaded_asset(a)
    return True


def etape_poses():
    """Animations ajoutées (voir plus haut) pour les deux sexes : `<marche>_tel`, `<marche>_sac` et les poses de jeu de POSES_JEU."""
    n = 0
    for sexe in "FM":
        for clip in MARCHES:
            if not EAL.does_asset_exist(f"{P}/Animations/{sexe}/A_{sexe}_{clip}"):
                continue
            for suf, (src, t, cote) in (("tel", POSE_TEL), ("sac", POSE_SAC)):
                fabrique_anim(sexe, f"{clip}_{suf}", clip, [(src, t, bras(cote))])
                n += 1
        for nom, (base, copies, mods) in POSES_JEU.items():
            if EAL.does_asset_exist(f"{P}/Animations/{sexe}/A_{sexe}_{base}"):
                fabrique_anim(sexe, nom, base, copies, mods)
                n += 1
    faites = [nom for nom, d in MUSICIENS.items() if fabrique_jeu(nom, d)]
    EAL.save_directory(f"{P}/Animations", only_if_is_dirty=True, recursive=True)
    log("animations ajoutées (téléphone, sac, peintre) :", n, "; musiciens :", len(MUSICIENS), "dont refaites :", faites)


# ------------------------------------------------------------------ accessoires tenus en main (tools/export_accessoires.py)
ACCESSOIRES = ("sac_kraft", "sac_blanc", "sac_noir", "sac_violet", "sac_vert", "cabas_toile", "palette", "pinceau", "etui")
FORCE_ACC = FORCE or ENV.get("VC_FORCE_ACC") == "1"
# Où chaque accessoire est attaché : os, décalage (cm, dans le repère de l'os), rotation (tangage, lacet, roulis en degrés), échelle.
# L'os `root` porte l'échelle 100 : `attache` remet l'échelle du monde à 1 (l'échelle relative vaut donc 0,01).
ACC = {
    # tirés à l'essai dans le banc de poses (foule_poses.py) : (os, décalage cm, (tangage, lacet, roulis) en degrés, échelle)
    "sac_kraft": ("Bip01-R-Hand", (0.0, 0.0, 0.0), (90.0, 0.0, 0.0), 1.0),            # le sac pend de la main, anses en haut
    "palette": ("Bip01-L-Hand", (0.0, 0.0, 0.0), (0.0, 90.0, 0.0), 1.0),
    "pinceau": ("Bip01-R-Hand", (0.0, 0.0, 0.0), (0.0, 0.0, 90.0), 1.0),
    "etui": ("root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 100.0),                        # posé au sol, pas porté : taille réelle
}
for _s in ("sac_blanc", "sac_noir", "sac_violet", "sac_vert", "cabas_toile"):
    ACC[_s] = ACC["sac_kraft"]


# Instruments, modelés autour du corps (origine entre les pieds, comme le personnage) : objet -> réglages de musiciens.json (os qui le porte, FBX, décalage) et pose
# dont l'instant 0 sert de référence. La position relative à l'os est calculée (`repere_porte`), pas réglée à la main. La sangle suit les épaules : une version par corps.
PORTES = {o: {**v, "sexe": d["sexe"], "pose": nom} for nom, d in MUSICIENS.items() for objs in d["corps"].values() for o, v in objs.items()}


def repere_porte(nom):
    """(os, décalage en cm, rotation (tangage, lacet, roulis)) qui superposent l'origine de l'accessoire porté `nom` à celle du personnage dans la pose de référence."""
    v = PORTES[nom]
    os_ = v["os"]
    a = unreal.load_asset(f"{P}/Animations/{v['sexe']}/A_{v['sexe']}_{v['pose']}")
    chaine, o = [os_], PARENT.get(os_)
    while o:
        chaine.append(o)
        o = PARENT.get(o)
    q, p, e = (0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.0), 1.0
    tourne = lambda q_, v_: qmul(qmul(q_, (*v_, 0.0)), qinv(q_))[:3]
    for o in reversed(chaine):
        x = unreal.AnimationLibrary.get_bone_pose_for_time(a, o, 0.0, False)
        d = tourne(q, (x.translation.x * e, x.translation.y * e, x.translation.z * e))
        p = tuple(p[i] + d[i] for i in range(3))
        q = qmul(q, (x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w))
        e *= x.scale3d.x                                          # l'os `root` porte l'échelle 100
    r = unreal.Quat(*qinv(q)).rotator()
    dx, dy, dz = v["decale"]                                      # mètres, repère de Blender (y retourné dans Unreal)
    d = tourne(qinv(q), (100 * dx - p[0], -100 * dy - p[1], 100 * dz - p[2]))
    log("accessoire porté", nom, ":", os_, "à", [round(x, 2) for x in p], "cm ; décalage", [round(x, 2) for x in d], "rotation", [round(x, 2) for x in (r.pitch, r.yaw, r.roll)])
    return os_, d, (r.pitch, r.yaw, r.roll), 1.0


def reglage_acc(nom):
    """(os, décalage cm, rotation, échelle) d'un accessoire ; calculé une fois pour les accessoires portés."""
    if nom in PORTES and nom not in ACC:
        ACC[nom] = repere_porte(nom)
    return ACC.get(nom, ("Bip01-R-Hand", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), 1.0))


def tr_acc(loc, rot, ech):
    """Réglage de la table -> transformation dans le repère de l'os (l'os `root` porte l'échelle 100, d'où le / 100)."""
    return unreal.Transform(location=unreal.Vector(*[v / 100.0 for v in loc]), rotation=unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]), scale=unreal.Vector(ech, ech, ech))


def controle_repere(sm, nom, avant):
    """Le décalage est-il bien dans le maillage ? `avant` : sommets du même FBX importé sans décalage. Écart maximal en cm, exception au-delà de 0,1 mm."""
    tr = tr_acc(*reglage_acc(nom)[1:])
    apres = sommets(sm)
    if len(apres) != len(avant):
        raise RuntimeError(f"accessoire {nom} : {len(avant)} sommets sans décalage, {len(apres)} avec")
    pas = max(1, len(apres) // 400)
    e = max((unreal.MathLibrary.transform_location(tr, a) - b).length() for a, b in zip(avant[::pas], apres[::pas])) * 100.0
    log("décalage dans le maillage :", nom, len(apres), "sommets, écart maximal", round(e, 4), "cm")
    if e > 0.01:
        raise RuntimeError(f"accessoire {nom} : décalage mal appliqué ({e:.3f} cm)")


def sommets(sm):
    d = sm.get_static_mesh_description(0)
    return [d.get_vertex_position(unreal.VertexID(i)) for i in range(d.get_vertex_count())]


def maitre_accessoire():
    """`M_Accessoire` : couleur de sommet (`Col`, déjà linéaire) x teinte, rugosité et métal en paramètres (les cuivres sont des instances métalliques)."""
    chemin = f"{P}/Accessoires"
    EAL.make_directory(chemin)
    if EAL.does_asset_exist(f"{chemin}/M_Accessoire"):
        return unreal.load_asset(f"{chemin}/M_Accessoire")
    m = AT.create_asset("M_Accessoire", chemin, unreal.Material, unreal.MaterialFactoryNew())
    vc = MEL.create_material_expression(m, unreal.MaterialExpressionVertexColor, -600, 0)
    MEL.connect_material_property(vc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    for nom, val, prop, y in (("Rugosite", .7, unreal.MaterialProperty.MP_ROUGHNESS, 200), ("Metal", 0.0, unreal.MaterialProperty.MP_METALLIC, 300)):
        e = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, y)
        regle(e, parameter_name=nom, default_value=val)
        MEL.connect_material_property(e, "", prop)
    regle(m, two_sided=True)
    try:
        MEL.recompile_material(m)
    except RuntimeError as e:
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.save_loaded_asset(m)
    return m


def etape_accessoires():
    """Importe les FBX de `passants/Accessoires` en maillages statiques `/Game/Passants/Accessoires/SM_<nom>` avec leurs matériaux."""
    dossier = PASS / "Accessoires"
    if not dossier.exists():
        log("pas d'accessoires :", dossier, "(blender -b -P tools/export_accessoires.py)")
        return
    lunettes_sombres()
    maitre = maitre_accessoire()
    mats = {"clothc": instance("MI_Acc_Tissu", maitre, {"Rugosite": .85, "Metal": 0.0}),
            "acc_mat": instance("MI_Acc_Mat", maitre, {"Rugosite": .6, "Metal": 0.0}),
            "acc_laiton": instance("MI_Acc_Laiton", maitre, {"Rugosite": .25, "Metal": 1.0}),
            "acc_cuir": instance("MI_Acc_Cuir", maitre, {"Rugosite": .5, "Metal": 0.0})}
    for k, v in mats.items():                                     # les instances sont rangées avec les matériaux des passants
        pass
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    d = ui.static_mesh_import_data
    d.set_editor_property("build_nanite", False)
    d.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    d.set_editor_property("remove_degenerates", False)            # à l'échelle 0,01, les petits triangles (tuyaux fins, boutons, clés) passaient pour dégénérés
    d.set_editor_property("generate_lightmap_u_vs", False)
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("convert_scene", True)
    d.set_editor_property("convert_scene_unit", True)
    # V10 : l'os `root` du squelette porte l'échelle 100 (en jeu comme dans l'éditeur) et l'échelle relative d'un accessoire attaché à un os ne survit pas à
    # l'enregistrement du niveau (relue à 1) : sacs et instruments sortaient x100 (grands plans colorés). L'échelle 0,01 est donc dans le maillage même.
    d.set_editor_property("import_uniform_scale", 0.01)
    # Le décalage et la rotation ne survivent pas non plus au rechargement (voir `attache`) : ils sont mis dans le maillage à l'import. L'étiquette VC_decalage
    # garde le réglage : un accessoire dont le réglage de la table ACC a changé (ou importé avant le 22/12, sans décalage) est réimporté tout seul.
    # Elle garde aussi l'empreinte du FBX : un objet remodelé est réimporté.
    n = 0
    for nom in (*ACCESSOIRES, *PORTES):
        f = dossier / f"{PORTES[nom]['fbx'] if nom in PORTES else nom}.fbx"
        chemin = f"{P}/Accessoires/SM_{nom}"
        if not f.exists():
            log("accessoire absent :", f)
            continue
        os_, loc, rot, ech = reglage_acc(nom)
        marque = json.dumps([os_, [round(v, 3) for v in loc], [round(v, 3) for v in rot], ech, hashlib.sha1(f.read_bytes()).hexdigest()[:12]])
        if EAL.does_asset_exist(chemin) and (FORCE_ACC or EAL.get_metadata_tag(unreal.load_asset(chemin), "VC_decalage") != marque):
            EAL.delete_asset(chemin)                              # un réimport par-dessus donne des échelles x100 ou x0,01 selon la session
        if not EAL.does_asset_exist(chemin):
            d.set_editor_property("import_uniform_scale", 0.01)
            d.set_editor_property("import_translation", unreal.Vector(0, 0, 0))
            d.set_editor_property("import_rotation", unreal.Rotator(0, 0, 0))
            AT.import_asset_tasks([tache(f, "/Game/Tmp/Accessoires", f"SM_{nom}", ui, unreal.FbxFactory())])
            brut = sommets(unreal.load_asset(f"/Game/Tmp/Accessoires/SM_{nom}"))
            d.set_editor_property("import_uniform_scale", 0.01 * ech)
            d.set_editor_property("import_translation", unreal.Vector(*[v / 100.0 for v in loc]))
            d.set_editor_property("import_rotation", unreal.Rotator(roll=rot[2], pitch=rot[0], yaw=rot[1]))
            AT.import_asset_tasks([tache(f, f"{P}/Accessoires", f"SM_{nom}", ui, unreal.FbxFactory())])
            controle_repere(unreal.load_asset(chemin), nom, brut)
            EAL.set_metadata_tag(unreal.load_asset(chemin), "VC_decalage", marque)
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC import accessoire", nom)
            continue
        for i, st in enumerate(mesh.get_editor_property("static_materials")):
            mi = mats.get(str(st.material_slot_name))
            if mi:
                mesh.set_material(i, mi)
            else:
                log("emplacement sans matériau :", nom, st.material_slot_name)
        EAL.save_loaded_asset(mesh)
        n += 1
    if EAL.does_directory_exist("/Game/Tmp/Accessoires"):
        EAL.delete_directory("/Game/Tmp/Accessoires")
    log("accessoires importés :", n)


def attache(a, nom, os_=None, loc=None, rot=None, ech=None, etiquette=None, dossier="Foule/Accessoires", comp=None):
    """Un accessoire (acteur de maillage statique) attaché à un os du composant Mesh de l'acteur `a` (ou du composant `comp`). Valeurs par défaut : table ACC.
    Le décalage de la table est DANS le maillage (étape `accessoires`) : l'objet est posé à zéro sur l'os. Un décalage relatif ne survit pas au rechargement du niveau
    (Unreal relance la construction du Blueprint du passant et recolle ses objets par SnapToTargetIncludingScale, ActorConstruction.cpp). `loc`, `rot`, `ech` : essais au banc."""
    d_os, d_loc, d_rot, d_ech = reglage_acc(nom)
    os_ = os_ or d_os
    rel = unreal.Transform()
    if loc is not None or rot is not None or ech is not None:
        rel = unreal.MathLibrary.compose_transforms(unreal.MathLibrary.invert_transform(tr_acc(d_loc, d_rot, d_ech)), tr_acc(loc or d_loc, rot or d_rot, ech or d_ech))
    m = comp or composant(a, "Mesh")
    sm = charge(f"{P}/Accessoires/SM_{nom}")
    if sm is None:
        return None
    s = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, m.get_world_location(), unreal.Rotator(0, 0, 0))
    c = s.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(sm)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_cast_shadow(True)
    c.attach_to_component(m, os_, unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.SNAP_TO_TARGET, unreal.AttachmentRule.KEEP_WORLD, False)
    c.set_relative_transform(rel, False, False)                    # échelle 1 : le x0,01 de l'os `root` est dans le maillage (voir `accessoires`)
    if etiquette:
        s.set_actor_label(etiquette)
    if dossier:
        s.set_folder_path(dossier)
    return s


# ------------------------------------------------------------------ Blueprints des agents
L = unreal.BlueprintEditorLibrary
V2 = unreal.Vector2D
SUB = None


def sous():
    return unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)


def est_entree(pin):
    return "INPUT" in str(pin.get_pin_direction()).upper()


class Graphe:
    """Aide à la construction du graphe d'événements d'un Blueprint : noeuds par référence, broches par nom."""

    def __init__(self, bp):
        self.bp = bp
        self.g = L.find_event_graph(bp)
        self.x = 0

    def n(self, ref, y=0, dx=240):
        self.x += dx
        pos = V2(self.x, y)
        nd = L.create_entry_point(self.g, ref, pos) if ref.startswith("entry ") else L.create_node_from_reference(self.g, ref, pos)
        if nd is None:
            raise RuntimeError("noeud non créé : " + ref)
        return nd

    def broche(self, nd, nom, sortie=None):
        for p in L.list_all_pins(nd):
            if str(p.get_pin_name()) == nom and (sortie is None or sortie != est_entree(p)):
                return p
        raise KeyError(f"broche {nom} absente de {L.get_node_reference(nd)} : {[str(p.get_pin_name()) for p in L.list_all_pins(nd)]}")

    def lie(self, a, nom_a, b, nom_b):
        """Relie la sortie `nom_a` du noeud a à l'entrée `nom_b` du noeud b."""
        pa, pb = self.broche(a, nom_a, True), self.broche(b, nom_b, False)
        if not pa.try_create_connection(pb):
            raise RuntimeError(f"connexion impossible : {L.get_node_reference(a)}.{nom_a} -> {L.get_node_reference(b)}.{nom_b}")

    def val(self, nd, nom, valeur):
        self.broche(nd, nom, False).set_pin_value(str(valeur))

    def exec(self, a, b):
        self.lie(a, "then", b, "execute")


def ajoute_composants(bp, defs):
    """defs : [(nom, classe, parent ou None, {propriété: valeur})] ; la racine du Blueprint est le parent par défaut.
    Rend {nom: modèle du composant}."""
    ss = sous()
    hs = {"racine": ss.k2_gather_subobject_data_for_blueprint(bp)[0]}
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h0 in ss.k2_gather_subobject_data_for_blueprint(bp)[1:]:           # composants déjà présents (ajout à un Blueprint existant)
        hs.setdefault(lib.get_object_for_blueprint(lib.get_data(h0), bp).get_name().replace("_GEN_VARIABLE", ""), h0)
    for nom, cls, parent, props in defs:
        pr = unreal.AddNewSubobjectParams(parent_handle=hs[parent or "racine"], new_class=cls, blueprint_context=bp)
        h, err = ss.add_new_subobject(pr)
        ss.rename_subobject(h, nom)
        hs[nom] = h
        obj = lib.get_object_for_blueprint(lib.get_data(h), bp)
        for k, v in props.items():
            try:
                if k == "_collision":
                    obj.set_collision_enabled(v)
                elif k == "_profil":
                    obj.set_collision_profile_name(v)
                    # la caméra du promeneur (bras à ressort) ne doit pas se coller au personnage devant un passant ou une voiture
                    obj.set_collision_response_to_channel(unreal.CollisionChannel.ECC_CAMERA, unreal.CollisionResponseType.ECR_IGNORE)
                else:
                    obj.set_editor_property(k, v)
            except Exception as e:
                log("propriété ignorée", nom, k, str(e)[:80])
        res[nom] = obj
    return res


def variable(bp, nom, genre="double", editable=True, defaut=None):
    t = L.get_basic_type_by_name(genre)
    if not L.add_member_variable(bp, nom, t):
        log("variable non créée :", nom)
    if editable:
        L.set_blueprint_variable_instance_editable(bp, nom, True)


def nouveau_bp(nom, parent=unreal.Actor):
    if AGENTS and nom not in AGENTS:
        return None
    chemin = f"{F}/{nom}"
    if EAL.does_asset_exist(chemin):
        if not FORCE:
            return None
        EAL.delete_asset(chemin)
        fichier = PROJET / "Content" / "Foule" / (nom + ".uasset")          # (un Blueprint chargé ou référencé ne se supprime pas : on retire le fichier)
        if EAL.does_asset_exist(chemin) and fichier.exists():
            fichier.unlink()
            unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous([F], True)
    EAL.make_directory(F)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", parent)
    return AT.create_asset(nom, F, unreal.Blueprint, f)


PATIENCE, PASSE = 15.0, 3.0          # voitures (V9) : attente maximale derrière une autre voiture, puis temps où l'on passe quand même
SONDE_VOITURE = (unreal.Vector(460, 0, 80), unreal.Vector(220, 60, 60))      # boîte « Sonde » : de 240 à 680 cm devant le centre, 1,2 m de large


def graphe_suiveur(bp, voiture, portee, rayon):
    """Tick : avance de `Vitesse` cm/s le long du chemin `Chemin` (spline fermée) sauf si le promeneur est dans la zone sondée devant l'agent
    (disque de `rayon` cm centré à `portee` cm devant) ; pour une voiture, s'arrête aussi `TempsArret` s dans les zones d'arrêt du chemin
    (là où l'échelle X de la spline vaut 1 : les carrefours). Pose le corps au point du chemin, tourné dans le sens de la marche."""
    G = Graphe(bp)
    tick = G.n("entry self.ReceiveTick")
    ch, co = G.n("self.Chemin", 300), G.n("self.Corps", 300)
    lg = G.n("SplineComponent.GetSplineLength", 300)
    G.lie(ch, "Chemin", lg, "self")
    pos, av, mul, sonde = G.n("SceneComponent.K2_GetComponentLocation", 500), G.n("SceneComponent.GetForwardVector", 650), G.n("KismetMathLibrary.Multiply_VectorFloat", 650), G.n("KismetMathLibrary.Add_VectorVector", 500)
    G.lie(co, "Corps", pos, "self")
    G.lie(co, "Corps", av, "self")
    G.lie(av, "ReturnValue", mul, "A")
    G.val(mul, "B", portee)
    G.lie(pos, "ReturnValue", sonde, "A")
    G.lie(mul, "ReturnValue", sonde, "B")
    pawn, jpos, dist = G.n("GameplayStatics.GetPlayerPawn", 800), G.n("self.K2_GetActorLocation", 800), G.n("KismetMathLibrary.Vector_Distance2D", 700)
    G.lie(pawn, "ReturnValue", jpos, "self")
    G.lie(sonde, "ReturnValue", dist, "V1")
    G.lie(jpos, "ReturnValue", dist, "V2")
    bloque = G.n("KismetMathLibrary.Less_DoubleDouble", 700)
    G.lie(dist, "ReturnValue", bloque, "A")
    G.val(bloque, "B", rayon)
    libre = G.n("KismetMathLibrary.Not_PreBool", 700)
    G.lie(bloque, "ReturnValue", libre, "A")
    dernier = tick
    if voiture:
        dd, att, tmp = G.n("self.Dist", 1000), G.n("self.Attente", 1100), G.n("self.TempsArret", 1200)
        ech = G.n("SplineComponent.GetScaleAtDistanceAlongSpline", 1000)
        G.lie(ch, "Chemin", ech, "self")
        G.lie(dd, "Dist", ech, "Distance")
        bx = G.n("KismetMathLibrary.BreakVector", 1000)
        G.lie(ech, "ReturnValue", bx, "InVec")
        enzone = G.n("KismetMathLibrary.Greater_DoubleDouble", 1000)
        G.lie(bx, "X", enzone, "A")
        G.val(enzone, "B", 0.5)
        attp = G.n("KismetMathLibrary.Add_DoubleDouble", 1100)
        G.lie(att, "Attente", attp, "A")
        G.lie(tick, "DeltaSeconds", attp, "B")
        attn = G.n("KismetMathLibrary.SelectFloat", 1100)
        G.lie(attp, "ReturnValue", attn, "A")
        G.val(attn, "B", 0.0)
        G.lie(enzone, "ReturnValue", attn, "bPickA")
        set_att = G.n("set self.Attente", 0)
        G.lie(attn, "ReturnValue", set_att, "Attente")
        G.exec(dernier, set_att)
        dernier = set_att
        att2 = G.n("self.Attente", 1300)
        attendu = G.n("KismetMathLibrary.Greater_DoubleDouble", 1300)
        G.lie(att2, "Attente", attendu, "A")
        G.lie(tmp, "TempsArret", attendu, "B")
        hors = G.n("KismetMathLibrary.Not_PreBool", 1300)
        G.lie(enzone, "ReturnValue", hors, "A")
        ok = G.n("KismetMathLibrary.BooleanOR", 1300)
        G.lie(hors, "ReturnValue", ok, "A")
        G.lie(attendu, "ReturnValue", ok, "B")
        et = G.n("KismetMathLibrary.BooleanAND", 1300)
        G.lie(libre, "ReturnValue", et, "A")
        G.lie(ok, "ReturnValue", et, "B")
        libre = et
        # (V9) une autre voiture dans la boîte « Sonde » (devant le capot, étroite : pas la voie d'en face) : on attend derrière elle ;
        # au bout de `PATIENCE` s d'attente on passe `PASSE` s (pas d'interblocage à quatre à un carrefour), puis on regarde de nouveau
        so = G.n("self.Sonde", 1400)
        ov = G.n("PrimitiveComponent.GetOverlappingActors", 1400)
        G.lie(so, "Sonde", ov, "self")
        G.val(ov, "ClassFilter", f"{F}/BP_Voiture.BP_Voiture_C")
        if any(str(p.get_pin_name()) == "execute" for p in L.list_all_pins(ov)):
            G.exec(dernier, ov)
            dernier = ov
        nb = G.n("KismetArrayLibrary.Array_Length", 1400)
        G.lie(ov, "OverlappingActors", nb, "TargetArray")
        vu = G.n("KismetMathLibrary.Greater_IntInt", 1400)
        G.lie(nb, "ReturnValue", vu, "A")
        G.val(vu, "B", 0)
        bo = G.n("self.Bouchon", 1450)
        bop = G.n("KismetMathLibrary.Add_DoubleDouble", 1450)
        G.lie(bo, "Bouchon", bop, "A")
        G.lie(tick, "DeltaSeconds", bop, "B")
        bom = G.n("KismetMathLibrary.FMod", 1450)
        G.lie(bop, "ReturnValue", bom, "Dividend")
        G.val(bom, "Divisor", PATIENCE + PASSE)
        bos = G.n("KismetMathLibrary.SelectFloat", 1450)
        G.lie(bom, "Remainder", bos, "A")
        G.val(bos, "B", 0.0)
        G.lie(vu, "ReturnValue", bos, "bPickA")
        set_bo = G.n("set self.Bouchon", 0)
        G.lie(bos, "ReturnValue", set_bo, "Bouchon")
        G.exec(dernier, set_bo)
        dernier = set_bo
        bo2 = G.n("self.Bouchon", 1500)
        patient = G.n("KismetMathLibrary.Less_DoubleDouble", 1500)
        G.lie(bo2, "Bouchon", patient, "A")
        G.val(patient, "B", PATIENCE)
        gene = G.n("KismetMathLibrary.BooleanAND", 1500)
        G.lie(vu, "ReturnValue", gene, "A")
        G.lie(patient, "ReturnValue", gene, "B")
        passe = G.n("KismetMathLibrary.Not_PreBool", 1500)
        G.lie(gene, "ReturnValue", passe, "A")
        et2 = G.n("KismetMathLibrary.BooleanAND", 1500)
        G.lie(libre, "ReturnValue", et2, "A")
        G.lie(passe, "ReturnValue", et2, "B")
        libre = et2
    fac = G.n("KismetMathLibrary.Conv_BoolToDouble", 1500)
    G.lie(libre, "ReturnValue", fac, "InBool")
    vit, d0 = G.n("self.Vitesse", 1600), G.n("self.Dist", 1700)
    pas = G.n("KismetMathLibrary.Multiply_DoubleDouble", 1600)
    G.lie(vit, "Vitesse", pas, "A")
    G.lie(tick, "DeltaSeconds", pas, "B")
    pas2 = G.n("KismetMathLibrary.Multiply_DoubleDouble", 1600)
    G.lie(pas, "ReturnValue", pas2, "A")
    G.lie(fac, "ReturnValue", pas2, "B")
    somme = G.n("KismetMathLibrary.Add_DoubleDouble", 1700)
    G.lie(d0, "Dist", somme, "A")
    G.lie(pas2, "ReturnValue", somme, "B")
    fm = G.n("KismetMathLibrary.FMod", 1700)
    G.lie(somme, "ReturnValue", fm, "Dividend")
    G.lie(lg, "ReturnValue", fm, "Divisor")
    set_d = G.n("set self.Dist", 0)
    G.lie(fm, "Remainder", set_d, "Dist")
    G.exec(dernier, set_d)
    dernier = set_d
    if not voiture:                                   # mannequin animé : on fige la marche pendant que le promeneur passe
        mesh = G.n("self.Mesh", 1900)
        rate = G.n("SkeletalMeshComponent.SetPlayRate", 0)
        G.lie(mesh, "Mesh", rate, "self")
        G.lie(fac, "ReturnValue", rate, "Rate")
        G.exec(dernier, rate)
        dernier = rate
    # position et cap d'après la distance (variable relue après sa mise à jour)
    d1 = G.n("self.Dist", 2100)
    loc = G.n("SplineComponent.GetLocationAtDistanceAlongSpline", 2100)
    dr = G.n("SplineComponent.GetDirectionAtDistanceAlongSpline", 2300)
    for nd in (loc, dr):
        G.lie(ch, "Chemin", nd, "self")
        G.lie(d1, "Dist", nd, "Distance")
        G.val(nd, "CoordinateSpace", "World")
    bv = G.n("KismetMathLibrary.BreakVector", 2300)
    G.lie(dr, "ReturnValue", bv, "InVec")
    mv = G.n("KismetMathLibrary.MakeVector", 2300)
    G.lie(bv, "X", mv, "X")
    G.lie(bv, "Y", mv, "Y")
    rot = G.n("KismetMathLibrary.MakeRotFromX", 2300)
    G.lie(mv, "ReturnValue", rot, "X")
    cur = G.n("SceneComponent.K2_GetComponentRotation", 2500)
    G.lie(co, "Corps", cur, "self")
    ri = G.n("KismetMathLibrary.RInterpTo", 2500)
    G.lie(cur, "ReturnValue", ri, "Current")
    G.lie(rot, "ReturnValue", ri, "Target")
    G.lie(tick, "DeltaSeconds", ri, "DeltaTime")
    G.val(ri, "InterpSpeed", 8.0)
    pose = G.n("SceneComponent.K2_SetWorldLocationAndRotation", 0)
    G.lie(co, "Corps", pose, "self")
    G.lie(loc, "ReturnValue", pose, "NewLocation")
    G.lie(ri, "ReturnValue", pose, "NewRotation")
    G.val(pose, "bTeleport", "true")
    G.exec(dernier, pose)
    if voiture:                                       # pattes de la mule (calèches) : phase et amplitude envoyées au matériau
        marche_mule(G, tick, fac, pose)


def graphe_marcheur(bp):
    """Tick du passant qui marche (BP_Passant). Un groupe partage un chemin (spline fermée : l'axe du groupe), une distance `Dist` et une vitesse ;
    chaque membre est posé `Avance` cm devant et `Cote` cm à droite de ce point. Les membres font exactement les mêmes calculs : ils restent
    ensemble. Le groupe s'arrête (1) si le promeneur est à moins de `RayonSonde` cm du point du chemin situé `Tete` cm devant lui, (2) `TempsArret` s
    dans chaque zone d'arrêt du chemin (échelle X de la spline > 0,5 : vitrine, coup d'œil). À l'arrêt, chacun joue `AnimArret` (attente,
    discussion, téléphone) au lieu de figer sa marche, et reprend `Anim` au départ. La marche est jouée à `Cadence` (vitesse du groupe / vitesse
    propre de son clip) : les pieds ne glissent pas quand on marche au pas d'un autre."""
    G = Graphe(bp)
    tick = G.n("entry self.ReceiveTick")
    ch, co = G.n("self.Chemin", 300), G.n("self.Corps", 300)
    lg = G.n("SplineComponent.GetSplineLength", 300)
    G.lie(ch, "Chemin", lg, "self")

    def modulo(a, pa, b, pb, y):                      # (a + b) mod longueur du chemin : broche Remainder
        s_ = G.n("KismetMathLibrary.Add_DoubleDouble", y)
        G.lie(a, pa, s_, "A")
        G.lie(b, pb, s_, "B")
        fm_ = G.n("KismetMathLibrary.FMod", y)
        G.lie(s_, "ReturnValue", fm_, "Dividend")
        G.lie(lg, "ReturnValue", fm_, "Divisor")
        return fm_

    def du_chemin(ref, d, pd, y):                     # point ou direction du chemin (monde) à une distance
        nd = G.n(ref, y)
        G.lie(ch, "Chemin", nd, "self")
        G.lie(d, pd, nd, "Distance")
        G.val(nd, "CoordinateSpace", "World")
        return nd

    def suite(a, pa, b):                              # exécution : broche de sortie `pa` (then, else...) de a vers l'entrée de b
        (G.broche(a, pa, True) if isinstance(pa, str) else pa).try_create_connection(L.find_execute_pin(b))

    # (1) promeneur devant le groupe
    d0, tete = G.n("self.Dist", 500), G.n("self.Tete", 500)
    sonde = du_chemin("SplineComponent.GetLocationAtDistanceAlongSpline", modulo(d0, "Dist", tete, "Tete", 500), "Remainder", 500)
    pawn, jpos, dist = G.n("GameplayStatics.GetPlayerPawn", 700), G.n("self.K2_GetActorLocation", 700), G.n("KismetMathLibrary.Vector_Distance2D", 700)
    G.lie(pawn, "ReturnValue", jpos, "self")
    G.lie(sonde, "ReturnValue", dist, "V1")
    G.lie(jpos, "ReturnValue", dist, "V2")
    rs = G.n("self.RayonSonde", 700)
    bloque = G.n("KismetMathLibrary.Less_DoubleDouble", 700)
    G.lie(dist, "ReturnValue", bloque, "A")
    G.lie(rs, "RayonSonde", bloque, "B")
    libre = G.n("KismetMathLibrary.Not_PreBool", 700)
    G.lie(bloque, "ReturnValue", libre, "A")
    # (2) zones d'arrêt (comme les voitures aux carrefours)
    dd, att, tmp = G.n("self.Dist", 1000), G.n("self.Attente", 1100), G.n("self.TempsArret", 1200)
    ech = G.n("SplineComponent.GetScaleAtDistanceAlongSpline", 1000)            # (pas de repère pour l'échelle)
    G.lie(ch, "Chemin", ech, "self")
    G.lie(dd, "Dist", ech, "Distance")
    bx = G.n("KismetMathLibrary.BreakVector", 1000)
    G.lie(ech, "ReturnValue", bx, "InVec")
    enzone = G.n("KismetMathLibrary.Greater_DoubleDouble", 1000)
    G.lie(bx, "X", enzone, "A")
    G.val(enzone, "B", 0.5)
    attp = G.n("KismetMathLibrary.Add_DoubleDouble", 1100)
    G.lie(att, "Attente", attp, "A")
    G.lie(tick, "DeltaSeconds", attp, "B")
    attn = G.n("KismetMathLibrary.SelectFloat", 1100)
    G.lie(attp, "ReturnValue", attn, "A")
    G.val(attn, "B", 0.0)
    G.lie(enzone, "ReturnValue", attn, "bPickA")
    set_att = G.n("set self.Attente", 0)
    G.lie(attn, "ReturnValue", set_att, "Attente")
    G.exec(tick, set_att)
    att2 = G.n("self.Attente", 1300)
    attendu = G.n("KismetMathLibrary.Greater_DoubleDouble", 1300)
    G.lie(att2, "Attente", attendu, "A")
    G.lie(tmp, "TempsArret", attendu, "B")
    hors = G.n("KismetMathLibrary.Not_PreBool", 1300)
    G.lie(enzone, "ReturnValue", hors, "A")
    ok = G.n("KismetMathLibrary.BooleanOR", 1300)
    G.lie(hors, "ReturnValue", ok, "A")
    G.lie(attendu, "ReturnValue", ok, "B")
    et = G.n("KismetMathLibrary.BooleanAND", 1300)
    G.lie(libre, "ReturnValue", et, "A")
    G.lie(ok, "ReturnValue", et, "B")
    libre = et
    # avance du groupe
    fac = G.n("KismetMathLibrary.Conv_BoolToDouble", 1500)
    G.lie(libre, "ReturnValue", fac, "InBool")
    vit, d1 = G.n("self.Vitesse", 1600), G.n("self.Dist", 1700)
    pas = G.n("KismetMathLibrary.Multiply_DoubleDouble", 1600)
    G.lie(vit, "Vitesse", pas, "A")
    G.lie(tick, "DeltaSeconds", pas, "B")
    pas2 = G.n("KismetMathLibrary.Multiply_DoubleDouble", 1600)
    G.lie(pas, "ReturnValue", pas2, "A")
    G.lie(fac, "ReturnValue", pas2, "B")
    fm = modulo(d1, "Dist", pas2, "ReturnValue", 1700)
    set_d = G.n("set self.Dist", 0)
    G.lie(fm, "Remainder", set_d, "Dist")
    G.exec(set_att, set_d)
    # changement d'allure : marche <-> arrêt, une seule fois à chaque changement
    mesh = G.n("self.Mesh", 1900)
    en = G.n("self.EnMarche", 1900)
    diff = G.n("KismetMathLibrary.NotEqual_BoolBool", 1900)
    G.lie(libre, "ReturnValue", diff, "A")
    G.lie(en, "EnMarche", diff, "B")
    br1 = G.n("|IfThenElse", 1900)
    G.broche(diff, "ReturnValue", True).try_create_connection(L.find_condition_pin(br1))
    suite(set_d, "then", br1)
    br2 = G.n("|IfThenElse", 2000)
    G.broche(libre, "ReturnValue", True).try_create_connection(L.find_condition_pin(br2))
    suite(br1, L.find_then_pin(br1), br2)
    an, ar, ps = G.n("self.Anim", 2100), G.n("self.AnimArret", 2200), G.n("self.AnimPos", 2100)
    pm = G.n("SkeletalMeshComponent.PlayAnimation", 2100)
    G.lie(mesh, "Mesh", pm, "self")
    G.lie(an, "Anim", pm, "NewAnimToPlay")
    G.val(pm, "bLooping", "true")
    suite(br2, L.find_then_pin(br2), pm)
    sp = G.n("SkeletalMeshComponent.SetPosition", 2100)
    G.lie(mesh, "Mesh", sp, "self")
    G.lie(ps, "AnimPos", sp, "InPos")
    G.exec(pm, sp)
    pa = G.n("SkeletalMeshComponent.PlayAnimation", 2200)
    G.lie(mesh, "Mesh", pa, "self")
    G.lie(ar, "AnimArret", pa, "NewAnimToPlay")
    G.val(pa, "bLooping", "true")
    suite(br2, L.find_else_pin(br2), pa)
    set_en = G.n("set self.EnMarche", 2000)
    G.lie(libre, "ReturnValue", set_en, "EnMarche")
    G.exec(sp, set_en)
    suite(pa, "then", set_en)
    cad = G.n("self.Cadence", 2300)
    sel = G.n("KismetMathLibrary.SelectFloat", 2300)
    G.lie(cad, "Cadence", sel, "A")
    G.val(sel, "B", 1.0)
    G.lie(libre, "ReturnValue", sel, "bPickA")
    rate = G.n("SkeletalMeshComponent.SetPlayRate", 2300)
    G.lie(mesh, "Mesh", rate, "self")
    G.lie(sel, "ReturnValue", rate, "Rate")
    G.exec(set_en, rate)
    suite(br1, L.find_else_pin(br1), rate)
    # place du membre : `Avance` cm devant le point du groupe, `Cote` cm à sa droite
    d2, av = G.n("self.Dist", 2500), G.n("self.Avance", 2500)
    dm = modulo(d2, "Dist", av, "Avance", 2500)
    loc = du_chemin("SplineComponent.GetLocationAtDistanceAlongSpline", dm, "Remainder", 2500)
    dr = du_chemin("SplineComponent.GetDirectionAtDistanceAlongSpline", dm, "Remainder", 2700)
    bv = G.n("KismetMathLibrary.BreakVector", 2700)
    G.lie(dr, "ReturnValue", bv, "InVec")
    mv = G.n("KismetMathLibrary.MakeVector", 2700)
    G.lie(bv, "X", mv, "X")
    G.lie(bv, "Y", mv, "Y")
    rot = G.n("KismetMathLibrary.MakeRotFromX", 2700)
    G.lie(mv, "ReturnValue", rot, "X")
    droite = G.n("KismetMathLibrary.GetRightVector", 2900)
    G.lie(rot, "ReturnValue", droite, "InRot")
    cote = G.n("self.Cote", 2900)
    dec = G.n("KismetMathLibrary.Multiply_VectorFloat", 2900)
    G.lie(droite, "ReturnValue", dec, "A")
    G.lie(cote, "Cote", dec, "B")
    place = G.n("KismetMathLibrary.Add_VectorVector", 2900)
    G.lie(loc, "ReturnValue", place, "A")
    G.lie(dec, "ReturnValue", place, "B")
    cur = G.n("SceneComponent.K2_GetComponentRotation", 3100)
    G.lie(co, "Corps", cur, "self")
    ri = G.n("KismetMathLibrary.RInterpTo", 3100)
    G.lie(cur, "ReturnValue", ri, "Current")
    G.lie(rot, "ReturnValue", ri, "Target")
    G.lie(tick, "DeltaSeconds", ri, "DeltaTime")
    G.val(ri, "InterpSpeed", 8.0)
    pose = G.n("SceneComponent.K2_SetWorldLocationAndRotation", 0)
    G.lie(co, "Corps", pose, "self")
    G.lie(place, "ReturnValue", pose, "NewLocation")
    G.lie(ri, "ReturnValue", pose, "NewRotation")
    G.val(pose, "bTeleport", "true")
    G.exec(rate, pose)


HAUTEUR_SABOTS = 0.0      # cm : la vraie mule (23/12) a ses semelles à l'origine et le sol mesuré est à 0 (l'ancienne était posée à 5)
FOULEE_MULE = 150.0       # cm de chemin parcouru par cycle de patte de la mule (un cycle = une foulée complète de chaque patte ; voir mule.py)


def marche_mule(G, tick, fac, pose, foulee=FOULEE_MULE):
    """Fin du graphe de Tick de BP_Voiture (variable `Marche` créée avant) : `Marche` rejoint 1 quand la voiture avance (`fac`) et 0 quand elle s'arrête (lissé, 3 / s),
    puis la phase de la foulée (Dist / foulée, en cycles) et `Marche` sont envoyées au composant « Mule » par ses données primitives personnalisées 0 et 1, que lit
    M_Mule (mule.py). Chaînée après le noeud `pose` (placement du corps)."""
    mar0 = G.n("self.Marche", 2700)
    interp = G.n("KismetMathLibrary.FInterpTo", 2700)
    G.lie(mar0, "Marche", interp, "Current")
    G.lie(fac, "ReturnValue", interp, "Target")
    G.lie(tick, "DeltaSeconds", interp, "DeltaTime")
    G.val(interp, "InterpSpeed", 3.0)
    set_m = G.n("set self.Marche", 2900)
    G.lie(interp, "ReturnValue", set_m, "Marche")
    G.exec(pose, set_m)
    # phase continue au bouclage de la spline : la foulée effective est L / N, avec N = nombre entier de foulées de `foulee` cm qui tiennent dans la longueur L
    # du circuit (phase = Dist x N / L) ; Dist repasse de L à 0 sans saut de phase (N cycles entiers)
    dd = G.n("self.Dist", 2900)
    ch2 = G.n("self.Chemin", 2700)
    lg2 = G.n("SplineComponent.GetSplineLength", 2800)
    G.lie(ch2, "Chemin", lg2, "self")
    nb = G.n("KismetMathLibrary.Divide_DoubleDouble", 2800)
    G.lie(lg2, "ReturnValue", nb, "A")
    G.val(nb, "B", foulee)
    nr = G.n("KismetMathLibrary.Round", 2800)
    G.lie(nb, "ReturnValue", nr, "A")
    nd = G.n("KismetMathLibrary.Conv_IntToDouble", 2800)
    G.lie(nr, "ReturnValue", nd, "InInt")
    nm = G.n("KismetMathLibrary.FMax", 2800)
    G.lie(nd, "ReturnValue", nm, "A")
    G.val(nm, "B", 1.0)
    pr = G.n("KismetMathLibrary.Multiply_DoubleDouble", 2900)
    G.lie(dd, "Dist", pr, "A")
    G.lie(nm, "ReturnValue", pr, "B")
    ph = G.n("KismetMathLibrary.Divide_DoubleDouble", 2900)
    G.lie(pr, "ReturnValue", ph, "A")
    G.lie(lg2, "ReturnValue", ph, "B")
    mu = G.n("self.Mule", 3100)
    c0 = G.n("PrimitiveComponent.SetCustomPrimitiveDataFloat", 3100)
    G.lie(mu, "Mule", c0, "self")
    G.val(c0, "DataIndex", 0)
    G.lie(ph, "ReturnValue", c0, "Value")
    G.exec(set_m, c0)
    mar1 = G.n("self.Marche", 3300)
    mu2 = G.n("self.Mule", 3300)
    c1 = G.n("PrimitiveComponent.SetCustomPrimitiveDataFloat", 3300)
    G.lie(mu2, "Mule", c1, "self")
    G.val(c1, "DataIndex", 1)
    G.lie(mar1, "Marche", c1, "Value")
    G.exec(c0, c1)


def pose_mule(a, copie=None):
    """Mule attelée à une calèche animée : composant « Mule » (instancié) de BP_Voiture, 3,55 m devant la caisse (repère du maillage : +Y Unreal)."""
    c = composant(a, "Mule")
    if c is None:
        return False
    c.set_static_mesh(charge(f"{JEU}/Modules/SM_mule"))
    c.set_num_custom_data_floats(7)
    if c.get_instance_count() == 0:
        c.add_instance(unreal.Transform(unreal.Vector(0.0, 355.0, HAUTEUR_SABOTS)))
    else:
        c.update_instance_transform(0, unreal.Transform(unreal.Vector(0.0, 355.0, HAUTEUR_SABOTS)), False, True, True)
    for j in range(7):
        c.set_custom_data_value(0, j, copie[9 + j] if copie else 0.0)
    c.set_editor_property("instancing_random_seed", 1 + sum(ord(x) * (i + 7) for i, x in enumerate(str(a.get_actor_label()))) % 9973)      # sa robe (M_MuleVraie)
    return True


def etape_mules():
    """Sans cette étape, les calèches animées n'avaient pas de mule (le module caleche_* n'en contient pas) : attelage vide, « chevaux transparents »."""
    bp = charge(f"{F}/BP_Voiture")
    if bp is None:
        raise RuntimeError("BP_Voiture introuvable : étape agents d'abord")
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    noms = [lib.get_object_for_blueprint(lib.get_data(h), bp).get_name() for h in sous().k2_gather_subobject_data_for_blueprint(bp)]
    if not any(n.startswith("Mule") for n in noms):
        ajoute_composants(bp, [("Mule", unreal.InstancedStaticMeshComponent, "Corps", {"mobility": unreal.ComponentMobility.MOVABLE, "relative_rotation": unreal.Rotator(0, 0, -90),
                                                                                 "_collision": unreal.CollisionEnabled.NO_COLLISION})])
        L.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        log("composant Mule ajouté à BP_Voiture :", etat(bp))
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(f"{JEU}/L_VieuxCarre")
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = [d.guid for d in lb.get_actor_descs() if re.match(r"^Caleche_\d+$", str(d.label))]
    lb.load_actors(cibles)
    n = 0
    for a in acteurs().get_all_level_actors():
        if re.match(r"^Caleche_\d+$", a.get_actor_label()) and pose_mule(a):
            n += 1
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level()
    log("mules posées sur", n, "calèches")


def etat(bp):
    try:
        return str(bp.get_editor_property("status"))
    except Exception:
        return "?"


def graphe_teinte(bp):
    """BeginPlay : écrit dans les données primitives du maillage (indices 0 à 8 : haut, bas, teint) les neuf valeurs enregistrées dans les variables de l'acteur
    (HautR... TeintB, posées par `habille`). Un acteur chargé depuis le niveau reçoit un rendu aux données vides (peau, haut et bas tout noirs) et seule une
    écriture à l'exécution les lui donne ; elle doit porter sur chaque indice lu (écrire l'indice 9 ne change rien : essayé) et changer la valeur du composant,
    qui reste donc vide dans le niveau (la propriété `custom_primitive_data` n'est plus écrite)."""
    G = Graphe(bp)
    ev = G.n("entry self.ReceiveBeginPlay")
    m = G.n("self.Mesh", 300)
    dernier = ev
    for i, nom in enumerate(CPD):
        v = G.n(f"self.{nom}", 300 + 120 * i)
        st = G.n("PrimitiveComponent.SetCustomPrimitiveDataFloat", 300)
        G.lie(m, "Mesh", st, "self")
        G.val(st, "DataIndex", i)
        G.lie(v, nom, st, "Value")
        G.exec(dernier, st)
        dernier = st
    # animation : `AnimationData` du composant ne s'enregistre pas avec l'acteur (relu à None au chargement), les variables Anim et AnimPos, si
    an, ps = G.n("self.Anim", 300 + 120 * len(CPD)), G.n("self.AnimPos", 300 + 120 * len(CPD))
    ov = G.n("SkeletalMeshComponent.PlayAnimation", 300)
    G.lie(m, "Mesh", ov, "self")
    G.lie(an, "Anim", ov, "NewAnimToPlay")
    G.val(ov, "bLooping", "true")
    G.exec(dernier, ov)
    sp = G.n("SkeletalMeshComponent.SetPosition", 300)
    G.lie(m, "Mesh", sp, "self")
    G.lie(ps, "AnimPos", sp, "InPos")
    G.exec(ov, sp)


def variable_anim(bp):
    """Variable `Anim` (référence à une animation) : l'animation de l'acteur, lue par le BeginPlay."""
    t = L.get_object_reference_type(unreal.AnimationAsset)
    if not L.add_member_variable(bp, "Anim", t):
        log("variable non créée : Anim")
    L.set_blueprint_variable_instance_editable(bp, "Anim", True)
    variable(bp, "AnimPos")


def etape_agents():
    """BP_Passant (mannequin animé qui suit un chemin), BP_Voiture (idem, s'arrête aux carrefours), BP_Figurant (immobile)."""
    MOV = unreal.ComponentMobility.MOVABLE
    cmd = unreal.Rotator(0, 0, -90)                                # maillage regardant +Y -> avant de l'acteur = +X
    bp = nouveau_bp("BP_Passant")
    if bp:
        defs = [("Corps", unreal.SceneComponent, None, {"mobility": MOV}),
                ("Chemin", unreal.SplineComponent, None, {"mobility": MOV}),
                ("Mesh", unreal.SkeletalMeshComponent, "Corps", {"mobility": MOV, "relative_rotation": cmd,
                                                                   "animation_mode": unreal.AnimationMode.ANIMATION_SINGLE_NODE,
                                                                   "visibility_based_anim_tick_option": unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED,
                                                                   "_collision": unreal.CollisionEnabled.NO_COLLISION}),
                ("Capsule", unreal.CapsuleComponent, "Corps", {"mobility": MOV, "relative_location": unreal.Vector(0, 0, 90),
                                                               "capsule_half_height": 90.0, "capsule_radius": 28.0, "hidden_in_game": True, "_profil": "Pawn"})]
        ajoute_composants(bp, defs)
        for v in ("Dist", "Vitesse", "Cote", "Avance", "Tete", "RayonSonde", "Cadence", "Attente", "TempsArret"):
            variable(bp, v)
        variable(bp, "EnMarche", "bool")
        t = L.get_object_reference_type(unreal.AnimationAsset)
        if not L.add_member_variable(bp, "AnimArret", t):
            log("variable non créée : AnimArret")
        L.set_blueprint_variable_instance_editable(bp, "AnimArret", True)
        for v in CPD:
            variable(bp, v)
        variable_anim(bp)
        graphe_marcheur(bp)
        graphe_teinte(bp)
        L.compile_blueprint(bp)
        cdo = unreal.get_default_object(bp.generated_class())          # valeurs d'un marcheur seul, sans arrêt
        for v, d in (("Cadence", 1.0), ("Tete", 90.0), ("RayonSonde", 90.0), ("TempsArret", 4.0), ("EnMarche", True)):
            cdo.set_editor_property(v, d)
        EAL.save_loaded_asset(bp)
        log("BP_Passant :", etat(bp))
    bp = nouveau_bp("BP_Voiture")
    if bp:
        defs = [("Corps", unreal.SceneComponent, None, {"mobility": MOV}),
                ("Chemin", unreal.SplineComponent, None, {"mobility": MOV}),
                ("Caisse", unreal.InstancedStaticMeshComponent, "Corps", {"mobility": MOV, "relative_rotation": cmd,
                                                                  "_collision": unreal.CollisionEnabled.NO_COLLISION}),
                ("Mule", unreal.InstancedStaticMeshComponent, "Corps", {"mobility": MOV, "relative_rotation": cmd,
                                                                  "_collision": unreal.CollisionEnabled.NO_COLLISION}),
                ("Volume", unreal.BoxComponent, "Corps", {"mobility": MOV, "relative_location": unreal.Vector(0, 0, 80),
                                                          "box_extent": unreal.Vector(230, 105, 80), "hidden_in_game": True, "_profil": "BlockAllDynamic",
                                                          "generate_overlap_events": True}),
                ("Sonde", unreal.BoxComponent, "Corps", {"mobility": MOV, "relative_location": SONDE_VOITURE[0], "box_extent": SONDE_VOITURE[1],
                                                         "hidden_in_game": True, "_profil": "OverlapAllDynamic", "generate_overlap_events": True})]
        ajoute_composants(bp, defs)
        for v in ("Dist", "Vitesse", "Attente", "TempsArret", "Marche", "Bouchon"):
            variable(bp, v)
        graphe_suiveur(bp, True, 480.0, 420.0)
        L.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        log("BP_Voiture :", etat(bp))
    bp = nouveau_bp("BP_Figurant")
    if bp:
        defs = [("Mesh", unreal.SkeletalMeshComponent, None, {"relative_rotation": cmd,
                                                              "animation_mode": unreal.AnimationMode.ANIMATION_SINGLE_NODE,
                                                              "visibility_based_anim_tick_option": unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED,
                                                              "_collision": unreal.CollisionEnabled.NO_COLLISION}),
                ("Capsule", unreal.CapsuleComponent, None, {"relative_location": unreal.Vector(0, 0, 90), "capsule_half_height": 90.0,
                                                            "capsule_radius": 28.0, "hidden_in_game": True, "_profil": "Pawn"})]
        ajoute_composants(bp, defs)
        for v in CPD:
            variable(bp, v)
        variable_anim(bp)
        graphe_teinte(bp)
        L.compile_blueprint(bp)
        EAL.save_loaded_asset(bp)
        log("BP_Figurant :", etat(bp))


# ------------------------------------------------------------------ chemins d'après vie.json
def ue_vec(x, y, z):
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def ue_cap(cap_deg):
    """Cap de vie.json (degrés, 0 = +x, vers +y) -> lacet Unreal (degrés)."""
    return -cap_deg


def seg_proche(x, y, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    L2 = vx * vx + vy * vy or 1e-9
    t = max(0.0, min(1.0, ((x - a[0]) * vx + (y - a[1]) * vy) / L2))
    return t, math.hypot(x - a[0] - t * vx, y - a[1] - t * vy)


class Pietons:
    """Graphe piéton de vie.json. z des noeuds : la chaussée des rues fermées aux voitures est au sol (0), les trottoirs à 0,16 m."""

    def __init__(self, vie):
        P = vie["pietons"]
        self.N = [(n["x"], n["y"], n["z"]) for n in P["noeuds"]]
        self.E = P["aretes"]
        self.adj = {i: [] for i in range(len(self.N))}
        types = {i: set() for i in range(len(self.N))}
        for k, e in enumerate(self.E):
            self.adj[e["a"]].append((k, e["b"]))
            self.adj[e["b"]].append((k, e["a"]))
            # les trois rues fermées qui bordent la place Jackson sont dallées à hauteur de trottoir (blender/square.py : 0,155 m), Bourbon est au niveau de la chaussée
            t = "rue_dallee" if e["type"] == "rue_pietonne" and e.get("rue") != "Bourbon St" and math.hypot((self.N[e["a"]][0] + self.N[e["b"]][0]) / 2 - 4.65, (self.N[e["a"]][1] + self.N[e["b"]][1]) / 2 + 272.2) < 90.0 else e["type"]
            types[e["a"]].add(t)
            types[e["b"]].add(t)
        self.z = {}
        for i, (x, y, z) in enumerate(self.N):
            t = types[i]
            self.z[i] = 0.0 if "rue_pietonne" in t and not (t & {"trottoir", "passage", "allee", "grille", "berge", "escalier", "rampe", "rue_dallee"}) else z
        self.cases = {}
        for k, e in enumerate(self.E):
            a, b = self.N[e["a"]], self.N[e["b"]]
            for cx in range(int(min(a[0], b[0]) // 20), int(max(a[0], b[0]) // 20) + 1):
                for cy in range(int(min(a[1], b[1]) // 20), int(max(a[1], b[1]) // 20) + 1):
                    self.cases.setdefault((cx, cy), []).append(k)

    def proche(self, x, y, portee=4.0):
        """(arête, t, distance) la plus proche de (x, y), ou None."""
        best = None
        for cx in range(int((x - portee) // 20), int((x + portee) // 20) + 1):
            for cy in range(int((y - portee) // 20), int((y + portee) // 20) + 1):
                for k in self.cases.get((cx, cy), ()):
                    e = self.E[k]
                    t, d = seg_proche(x, y, self.N[e["a"]], self.N[e["b"]])
                    if d < portee and (best is None or d < best[2]):
                        best = (k, t, d)
        return best

    def pt(self, i):
        x, y, _ = self.N[i]
        return (x, y, self.z[i])

    def marche(self, rng, k, t, cap, longueur):
        """Marche au hasard à partir du point t de l'arête k dans le sens du cap : liste de points (x, y, z) ; va tout droit de préférence."""
        e = self.E[k]
        A, B = self.N[e["a"]], self.N[e["b"]]
        dx, dy = B[0] - A[0], B[1] - A[1]
        avant = dx * math.cos(math.radians(cap)) + dy * math.sin(math.radians(cap)) >= 0
        a, b = (e["a"], e["b"]) if avant else (e["b"], e["a"])
        pa, pb = self.pt(a), self.pt(b)
        u = t if avant else 1 - t
        p0 = tuple(pa[j] + (pb[j] - pa[j]) * u for j in range(3))
        pts, total, prec, cur, arete = [p0], 0.0, a, b, k
        self.larg_min = e["largeur"]                          # largeur de l'arête la plus étroite du trajet : borne le décalage latéral (marcheur)
        pts.append(pb)
        total += math.dist(p0[:2], pb[:2])
        while total < longueur:
            vers = [(kk, n) for kk, n in self.adj[cur] if kk != arete]
            if not vers:
                break
            A0, B0 = self.N[prec], self.N[cur]
            h = math.atan2(B0[1] - A0[1], B0[0] - A0[0])
            w = []
            for kk, n in vers:
                C = self.N[n]
                h2 = math.atan2(C[1] - B0[1], C[0] - B0[0])
                da = abs((h2 - h + math.pi) % (2 * math.pi) - math.pi)
                tp = self.E[kk]["type"]
                w.append((math.exp(-da / 0.6) + 0.04) * (0.25 if tp in ("escalier", "rampe", "grille") else 1.0))
            kk, n = rng.choices(vers, w)[0]
            pts.append(self.pt(n))
            self.larg_min = min(self.larg_min, self.E[kk]["largeur"])
            total += math.dist(self.N[cur][:2], self.N[n][:2])
            prec, cur, arete = cur, n, kk
        return pts

    def largeur(self, k):
        return self.E[k]["largeur"]


def decale(pts, w):
    """Décale une ligne brisée de w mètres à droite du sens de marche (repère x est, y nord)."""
    n = len(pts)
    out = []
    for i, p in enumerate(pts):
        if i == 0:
            d1 = d2 = (pts[1][0] - p[0], pts[1][1] - p[1])
        elif i == n - 1:
            d1 = d2 = (p[0] - pts[i - 1][0], p[1] - pts[i - 1][1])
        else:
            d1, d2 = (p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]), (pts[i + 1][0] - p[0], pts[i + 1][1] - p[1])
        l1, l2 = math.hypot(*d1) or 1.0, math.hypot(*d2) or 1.0
        n1, n2 = (d1[1] / l1, -d1[0] / l1), (d2[1] / l2, -d2[0] / l2)
        sx, sy = n1[0] + n2[0], n1[1] + n2[1]
        k = 1 + n1[0] * n2[0] + n1[1] * n2[1]
        if k < 0.3:
            sx, sy, k = n1[0], n1[1], 1.0
        out.append((p[0] + w * sx / k, p[1] + w * sy / k, p[2]))
    return out


def dedouble(pts, mini=0.05):
    res = [pts[0]]
    for p in pts[1:]:
        if math.dist(p[:2], res[-1][:2]) > mini or abs(p[2] - res[-1][2]) > 0.02:
            res.append(p)
    return res


# Zones où personne ne marche ni ne se tient (x, y en mètres Blender, rayon) : bassin de la fontaine du square Jackson (blender/square.py : margelle à 2,7 m
# du centre ; la fontaine est à 31,5 m du centre du jardin sur l'axe de la cathédrale, soit environ (4,7 ; -240,7)) plus une marge de 0,7 m.
# et massif circulaire du socle de la statue (9,6 m de rayon : buis, rosiers, grille basse, fleurs ; centre du jardin, `densites.zones` jackson_square).
INTERDITS = [(4.71, -240.7, 3.4), (4.65, -272.2, 9.6)]


def interdit(x, y, marge=0.0):
    return any(math.hypot(x - ix, y - iy) < ir + marge for ix, iy, ir in INTERDITS)


def route_interdite(route, pas=0.25):
    """Vrai si la route (points x, y en mètres) entre dans une zone interdite."""
    for a, b in zip(route, route[1:] + route[:1]):
        n = max(1, int(math.dist(a[:2], b[:2]) / pas))
        for i in range(n):
            if interdit(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n):
                return True
    return False


def route_aller_retour(pts, w):
    """Aller à droite, retour (autre côté du trottoir) : liste de points pour une spline fermée."""
    pts = dedouble(pts)
    if len(pts) < 2:
        return None
    aller = decale(pts, w)
    retour = decale(pts[::-1], w)
    return aller + retour[:]


def adoucit(pts, rayon=0.8):
    """Coupe les angles d'une ligne brisée fermée : remplace chaque sommet anguleux par deux points à `rayon` mètres."""
    n = len(pts)
    out = []
    for i in range(n):
        p, a, b = pts[i], pts[i - 1], pts[(i + 1) % n]
        l1, l2 = math.dist(p[:2], a[:2]), math.dist(p[:2], b[:2])
        u1 = ((a[0] - p[0]) / (l1 or 1), (a[1] - p[1]) / (l1 or 1))
        u2 = ((b[0] - p[0]) / (l2 or 1), (b[1] - p[1]) / (l2 or 1))
        cos = u1[0] * u2[0] + u1[1] * u2[1]
        if cos > 0.97 or l1 < 0.3 or l2 < 0.3:
            out.append(p)
            continue
        r1, r2 = min(rayon, 0.4 * l1), min(rayon, 0.4 * l2)
        out.append((p[0] + u1[0] * r1, p[1] + u1[1] * r1, p[2] + (a[2] - p[2]) * r1 / (l1 or 1)))
        out.append((p[0] + u2[0] * r2, p[1] + u2[1] * r2, p[2] + (b[2] - p[2]) * r2 / (l2 or 1)))
    return out


# ------------------------------------------------------------------ groupes et arrêts des marcheurs
ECART_COTE = 0.65                           # m entre deux voisins qui marchent côte à côte
ECART_FILE = 1.1                            # m entre deux personnes qui marchent l'une derrière l'autre (voie trop étroite)
FENETRE_PAUSE = ((-0.2, 0.0), (0.0, 1.0), (0.4, 1.0), (0.6, 0.0))   # points insérés autour d'un arrêt (m le long du chemin, échelle X) : zone d'environ 0,6 m
GROUPES_TOURISTES = (0.50, 0.35, 0.15)      # part des unités de 1, 2 ou 3 personnes : place Jackson et ses abords, Bourbon, berge
GROUPES_AILLEURS = (0.70, 0.25, 0.05)
CLIPS_ARRET = [("idle_neutral_01", 3), ("idle_neutral_02", 2), ("idle_waiting_01", 2), ("idle_look_around_02", 2.5), ("attente", 1.5)]


def disposition(n, larg, rng):
    """Places des n membres d'un groupe autour de l'axe de leur chemin, [(côté, avance)] en mètres (côté : à droite du sens de marche ;
    avance : devant le point du groupe), le meneur d'abord ; côte à côte si la voie le permet (`larg` : sa partie la plus étroite), sinon
    en file. Rend aussi la demi-largeur du groupe (0 en file ou seul)."""
    if n == 1:
        return [(0.0, 0.0)], 0.0
    demi = (n - 1) * ECART_COTE / 2
    if min(larg, 3.0) >= 4 * demi + 0.4:
        places = [((i - (n - 1) / 2) * ECART_COTE, rng.uniform(0.0, 0.25)) for i in range(n)]
        rng.shuffle(places)
        return places, demi
    return [(0.0, (n - 1 - i) * ECART_FILE) for i in range(n)], 0.0


def insere_pauses(route, lieux, rng, p_lieu=0.35, p_hasard=0.5, ecart=15.0):
    """Arrêts d'un marcheur sur son chemin fermé `route` : devant une vitrine ou un étal à moins de 3 m (`lieux`, avec la chance `p_lieu`),
    plus un arrêt au hasard (chance `p_hasard`) ; au moins `ecart` m entre deux. Chaque arrêt est une fenêtre de points d'échelle 1
    (FENETRE_PAUSE), insérés sur un segment assez long sans changer le tracé ; tous les autres points ont l'échelle 0.
    Rend (points, {indice: échelle} pour tous les points, nombre d'arrêts)."""
    n = len(route)
    segs, total = [], 0.0
    for i in range(n):
        lg = math.dist(route[i][:2], route[(i + 1) % n][:2])
        segs.append((total, lg))
        total += lg
    voulus = []
    for x, y in lieux:
        best = None
        for i in range(n):
            t, d = seg_proche(x, y, route[i], route[(i + 1) % n])
            if d < 3.0 and (best is None or d < best[0]):
                best = (d, segs[i][0] + t * segs[i][1])
        if best and rng.random() < p_lieu:
            voulus.append(best[1])
    if total > 0 and rng.random() < p_hasard:
        voulus.append(rng.uniform(0.0, total))
    retenus = []
    for v in sorted(voulus):
        if all(min(abs(v - r), total - abs(v - r)) >= ecart for r in retenus):
            retenus.append(v)
    pts, echelles, faits = [], {}, 0
    for i in range(n):
        a, b = route[i], route[(i + 1) % n]
        debut, lg = segs[i]
        echelles[len(pts)] = 0.0
        pts.append(a)
        for v in retenus:
            u = v - debut
            if 0.0 <= u < lg and lg >= 1.2:
                u = min(max(u, 0.3), lg - 0.7)
                for dec, ech in FENETRE_PAUSE:
                    t = (u + dec) / lg
                    echelles[len(pts)] = ech
                    pts.append(tuple(a[j] + (b[j] - a[j]) * t for j in range(3)))
                faits += 1
    return pts, echelles, faits


def pose_spline(actor, pts_ue, ferme=True, scales=None):
    """Donne à la spline `Chemin` de l'acteur les points (Vector Unreal, repère du monde), en segments droits."""
    sp = actor.get_component_by_class(unreal.SplineComponent)
    sp.set_spline_points(pts_ue, unreal.SplineCoordinateSpace.WORLD, False)
    for i in range(len(pts_ue)):
        sp.set_spline_point_type(i, unreal.SplinePointType.LINEAR, False)
    for i, sc in (scales or {}).items():                 # X : zone d'arrêt (1) ; Y, Z : place libre à gauche et à droite, en m (évitement du jeu, M4)
        sx, sy, sz = sc if isinstance(sc, tuple) else (sc, 1.0, 1.0)
        sp.set_scale_at_spline_point(i, unreal.Vector(sx, sy, sz), False)
    sp.set_closed_loop(ferme, False)
    sp.update_spline()
    # sans ce drapeau, la spline héritée du Blueprint revient à ses deux points par défaut (200 cm) à la reconstruction de l'acteur
    sp.set_editor_property("spline_has_been_edited", True)
    return sp


def etape_bachees():
    """Les voitures en circulation qui portent le module « car » (voiture bâchée) reçoivent un autre modèle qui passe entre les véhicules garés de
    leur circuit ; seuls ces acteurs sont modifiés et enregistrés."""
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level(f"{JEU}/L_VieuxCarre")
    lb = unreal.WorldPartitionBlueprintLibrary
    lb.load_actors([d.guid for d in lb.get_actor_descs() if re.match(r"^Voiture_\d+$", str(d.label))])
    voitures = [a for a in acteurs().get_all_level_actors() if re.match(r"^Voiture_\d+$", a.get_actor_label())]
    immobiles = trafic.garees(EXPORT_INST.parent)
    copies = lit_copies(EXPORT_INST, {m for m, _ in VOITURES_MODELES})
    paquets = []
    for a in sorted(voitures, key=lambda x: int(x.get_actor_label().split("_")[1])):
        c = composant(a, "Caisse")
        if c is None or c.static_mesh is None or c.static_mesh.get_name() != "SM_car":
            continue
        sp = a.get_component_by_class(unreal.SplineComponent)
        pts = [sp.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD) for i in range(sp.get_number_of_spline_points())]
        chemin = trafic.Chemin([(p.x, -p.y) for p in pts], [])
        pres = [g for g in immobiles if any(math.hypot(g[2][0] - x, g[2][1] - y) < 2000.0 for x, y in chemin.pts)]

        def touches(module):
            v = trafic.Vehicule(0, chemin, trafic.GABARITS[module], 1.0, 0.0, 0.0)
            n = 0
            for k in range(v.ch.n):
                for x, y, ux, uy, hl, hw in v.emprise(k * v.ch.pas, False):
                    n += any(trafic.touche((x, y, ux, uy, hl, hw), q) for _n, bs, c0 in pres if abs(c0[0] - x) < 1000.0 and abs(c0[1] - y) < 1000.0 for q in bs)
            return n

        t = {m: touches(m) for m, _ in VOITURES_MODELES if m in copies}
        permis_ = [(m, w) for m, w in VOITURES_MODELES if m in t and t[m] <= touches("car")] or [(min(t, key=t.get), 1)]
        rng = random.Random(a.get_actor_label())
        module = rng.choices([m for m, _ in permis_], [w for _, w in permis_])[0]
        a.modify()
        c.modify()
        c.set_static_mesh(charge(f"{JEU}/Modules/SM_{module}"))
        cp = rng.choice(copies[module])
        for j in range(7):
            c.set_custom_data_value(0, j, cp[9 + j])
        verre = f"{JEU}/Modules/SM_{module}__verre"
        if EAL.does_asset_exist(verre):
            v = composant(a, "Mule")
            v.modify()
            v.set_static_mesh(charge(verre))
            v.set_num_custom_data_floats(7)
            if v.get_instance_count() == 0:
                v.add_instance(unreal.Transform())
            for j in range(7):
                v.set_custom_data_value(0, j, cp[9 + j])
        paquets.append(a.get_package() if hasattr(a, "get_package") else a.get_outermost())
        log("voiture bâchée remplacée :", a.get_actor_label(), "->", module, "; frôlements des garées", t[module])
    ok = unreal.EditorLoadingAndSavingUtils.save_packages(paquets, False) if paquets else True
    log("voitures bâchées remplacées :", len(paquets), "; enregistrées :", ok)


# ------------------------------------------------------------------ voitures : circuits sur les voies
class Circulation:
    def __init__(self, vie, reglages=None, immobiles=()):
        """`reglages` (trafic.regle_voies) : chaque voie est décalée pour passer entre les véhicules garés ; une voie barrée par un attelage à l'arrêt
        n'est dans aucun circuit. `immobiles` (trafic.garees) : les arrondis des carrefours les évitent."""
        V = vie["voies"]
        self.voies = {l["id"]: dict(l) for l in V["voies"]}
        self.noeuds = {n["id"]: n for n in V["noeuds"]}
        self.cache, self.barrees, self.large = {}, set(), {}
        self.immobiles, self.arrondis, self.charge = immobiles, {}, {}
        for i, (dec, large, barree) in (reglages or {}).items():
            l = self.voies[i]
            a, b = l["pts"][0], l["pts"][-1]
            L = math.dist(a, b) or 1.0
            nx, ny = -(b[1] - a[1]) / L * dec, (b[0] - a[0]) / L * dec
            l["pts"] = [[p[0] + nx, p[1] + ny] for p in l["pts"]]
            self.large[i] = large
            if barree:
                self.barrees.add(i)

    def long(self, l):
        return math.dist(*l["pts"])

    def cycle(self, l0):
        """Plus court circuit passant par la voie l0 (sans demi-tour), liste d'identifiants de voies, ou None."""
        import heapq
        if l0["id"] in self.cache:
            return self.cache[l0["id"]]
        if l0["id"] in self.barrees:
            return None
        goal, pq, vus, pere = l0["noeud_debut"], [(0.0, 0, l0["noeud_fin"], l0["id"])], {}, {}
        cnt, res = 1, None
        while pq:
            d, _, n, prev = heapq.heappop(pq)
            if n == goal:
                chemin, c = [], prev
                while c is not None:
                    chemin.append(c)
                    c = pere.get(c)
                res = chemin[::-1]
                break
            if vus.get((n, prev), 1e18) <= d:
                continue
            vus[(n, prev)] = d
            P = self.voies[prev]
            for sid in self.noeuds[n]["sorties"]:
                S = self.voies[sid]
                if sid in self.barrees:
                    continue
                if S["noeud_fin"] == P["noeud_debut"] and S["noeud_debut"] == P["noeud_fin"]:
                    continue
                if sid not in pere and sid != l0["id"]:
                    pere[sid] = prev
                heapq.heappush(pq, (d + self.long(S), cnt, S["noeud_fin"], sid))
                cnt += 1
        if res is not None:
            res = [l0["id"]] + res[1:] if res[0] != l0["id"] else res
        self.cache[l0["id"]] = res
        return res

    def reserve(self, ids, maxi):
        """Vrai si le circuit `ids` peut recevoir un véhicule de plus sans dépasser `maxi` véhicules par 100 m (part de temps passée sur chaque voie) ;
        sa charge est alors comptée. Une voie saturée bloque les carrefours, puis tout le tour."""
        L = sum(self.long(self.voies[i]) for i in ids) or 1.0
        if any(self.charge.get(i, 0.0) + 100.0 / L > maxi for i in ids):
            return False
        for i in ids:
            self.charge[i] = self.charge.get(i, 0.0) + 100.0 / L
        return True

    def arrondi(self, i, j, r):
        """Longueurs (avant, après) de l'arrondi entre les voies i et j : (r, r), ou les plus proches qui ne frôlent aucun véhicule garé."""
        if (i, j) not in self.arrondis:
            A, B = self.voies[i], self.voies[j]
            large = min(self.large.get(i, 1e9), self.large.get(j, 1e9)) - 2.0
            gabs = [(((-269, 269, min(124.0, large)),), (-156, 156)), trafic.CALECHE]
            (nx, ny), res = B["pts"][0], None
            pres = [g for g in self.immobiles if math.hypot(g[2][0] - 100.0 * nx, g[2][1] - 100.0 * ny) < 3500.0]
            for ra, rb in [(r, r), (r, r + 2), (r - 2, r), (r, r - 2), (r - 2, r - 2), (r + 2, r), (r + 2, r + 2), (r - 3, r + 2), (r + 2, r - 3), (r - 3, r - 3), (r, r + 5), (r + 5, r), (r + 5, r + 5), (r - 3, r + 5), (r + 2, r + 5),
                           (r + 5, r + 9), (r, r + 9), (r + 9, r + 5), (r + 9, r + 9), (r + 9, r)]:
                rc = trafic.arrondi_libre(A["pts"], B["pts"], self.courbe(A, B, ra, rb), gabs, pres)
                if res is None or rc < res[0]:
                    res = (rc, ra, rb)
                if rc == 0:
                    break
            self.arrondis[(i, j)] = res
        return self.arrondis[(i, j)][1:]

    @staticmethod
    def courbe(A, B, ra, rb):
        """Sept points de l'arrondi (courbe quadratique) de la fin de la voie A au début de la voie B."""
        a, b, c, d = A["pts"][0], A["pts"][-1], B["pts"][0], B["pts"][-1]
        L, L2 = math.dist(a, b) or 1.0, math.dist(c, d) or 1.0
        u, u2 = ((b[0] - a[0]) / L, (b[1] - a[1]) / L), ((d[0] - c[0]) / L2, (d[1] - c[1]) / L2)
        r1, r2 = min(ra, 0.3 * L), min(rb, 0.3 * L2)
        p0 = (b[0] - u[0] * r1, b[1] - u[1] * r1)
        p2 = (c[0] + u2[0] * r2, c[1] + u2[1] * r2)
        # contrôle : intersection des deux droites, ou milieu si elles sont presque parallèles (l'intersection serait très loin)
        den = u[0] * u2[1] - u[1] * u2[0]
        if abs(den) > 0.2:
            tt = ((c[0] - b[0]) * u2[1] - (c[1] - b[1]) * u2[0]) / den
            ctl = (b[0] + u[0] * tt, b[1] + u[1] * tt)
        else:
            ctl = ((p0[0] + p2[0]) / 2, (p0[1] + p2[1]) / 2)
        res = []
        for j in range(0, 7):
            t = j / 6.0
            res.append(((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * ctl[0] + t * t * p2[0], (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * ctl[1] + t * t * p2[1], 0.0))
        return res

    def circuit(self, ids, r=7.0, arret=3.0):
        """Points (x, y, z) d'une spline fermée suivant les voies `ids` ; angles arrondis aux carrefours, zone d'arrêt avant chacun.
        Rend (points, {indice: 1.0 pour les points de la zone d'arrêt})."""
        pts, zone = [], {}
        n = len(ids)
        for k, i in enumerate(ids):
            l = self.voies[i]
            a, b = l["pts"][0], l["pts"][-1]
            L = math.dist(a, b) or 1.0
            u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
            suiv = ids[(k + 1) % n]
            ra, rb = self.arrondi(i, suiv, r)
            r1 = min(ra, 0.3 * L)
            # zone d'arrêt : ligne d'arrêt juste avant l'arrondi
            s0 = L - r1 - arret - 0.6
            for dist_, flag in ((s0, 0.0), (s0 + 0.3, 1.0), (s0 + 0.3 + 1.6, 1.0), (s0 + 0.3 + 1.6 + 0.3, 0.0)):
                pts.append((a[0] + u[0] * dist_, a[1] + u[1] * dist_, 0.0))
                if flag:
                    zone[len(pts) - 1] = flag
            # arrondi entre la fin de la voie i et le début de la suivante (toujours 7 points : trafic.Chemin et VCTrafic.cpp les comptent)
            pts += self.courbe(l, self.voies[suiv], ra, rb)
        return pts, zone


# ------------------------------------------------------------------ placement dans le niveau
CLIPS_MARCHE = [("marche", .40), ("flanerie", .18), ("marche_lente", .10), ("walk_neutral_02", .12), ("walk_cool_01", .12), ("walk_fast_01", .08), ("walk_slow_02", .07), ("walk_stroll_02", .04)]
CLIPS_SEUL = [("idle_neutral_01", 3), ("idle_neutral_02", 2), ("idle_waiting_01", 3), ("telephone", 2.5), ("idle_look_around_02", 1.5),
              ("attente", 1.5), ("cell_phone_talk_01", 1.2), ("hold_bag_idle_01", 1.0), ("drink_idle", 1.0)]
CLIPS_PARLE = [("discussion", 2), ("discussion_detendue", 2), ("gestic_talk_neutral_02", 1.5), ("gestic_talk_relaxed_02", 1.5)]
CLIPS_CHAISE = [("assis", 2), ("sit_chair_idle_neutral_01", 2)]
CLIPS_TABLE = [("sit_table_idle_neutral_01", 2), ("sit_table_idle_relaxed_01", 2)]
VOITURES_MODELES = [("car_sedan", 165), ("car_sedan_b", 90), ("car_sedan_c", 10), ("car_suv", 247), ("car_suv_b", 164), ("car_pickup", 218), ("car_van", 108), ("car_compact", 96), ("car_taxi", 34)]
# « car » (covered_car de Poly Haven : une voiture sous une bâche sombre) reste garée dans la ville mais ne roule pas (« une voiture avec un drap noir », 24/12)
CHARGE_VOIE = float(ENV.get("VC_CHARGE_VOIE") or 3.0)          # véhicules par 100 m de voie, au plus (Circulation.reserve ; essais : tools/banc_trafic.cpp)
CALECHES = ("caleche_bleue", "caleche_rouge", "caleche_verte", "caleche_noire")
CLIPS_PUBLIC = [("attente", 2), ("idle_neutral_01", 2), ("idle_waiting_01", 1), ("claphands_01", 1.6), ("drink_idle", .8), ("idle_look_around_02", 1), ("discussion_detendue", .8)]
SACS = ["sac_kraft", "sac_kraft", "sac_blanc", "sac_noir", "sac_violet", "sac_vert", "cabas_toile"]
PART_SAC, PART_TEL = 0.14, 0.06                           # part des marcheurs avec un sac de courses ; qui téléphonent
# Spectacle de rue : une fanfare et sept solistes, assez loin les uns des autres (90 m au moins) pour qu'on n'en entende qu'un à la fois.
# Les autres points `musicien` de vie.json restent vides. (point de vie.json, pose, rang du corps dans musiciens.json, avancée en m)
SOLISTES = [(6, "joue_trompette", 1, 0.3), (20, "joue_saxophone", 1, 0.0), (11, "joue_saxophone", 2, 0.6), (8, "joue_guitare", 0, 0.0), (13, "joue_guitare", 1, 0.0),
            (4, "chante", 0, 0.0), (18, "chante_f", 0, 0.3)]
# Fanfare : devant la grille de la place Jackson, côté Decatur, la cathédrale dans l'axe derrière elle ; tournée vers le trottoir.
FANFARE = {"x": -9.0, "y": -317.3, "z": 0.16, "cap": -90.0, "rayon": 2.2, "spectateurs": 10}
# (pose, rang du corps, avant, gauche en m, angle vers la droite en degrés) : les vents devant, le soubassophone entre les deux tambours derrière
PUPITRES = [("joue_trompette", 0, 0.75, 1.35, 14.0), ("joue_trombone", 0, 0.75, -1.35, -14.0), ("joue_saxophone", 0, 0.95, 0.0, 0.0), ("joue_souba", 0, -0.95, 0.0, 0.0),
            ("joue_tambour", 0, -0.75, 1.3, 10.0), ("joue_grosse_caisse", 0, -0.75, -1.35, -8.0)]
OBJET_MUSICIEN = "musicien"                  # nom des disques réservés aux musiciens dans les obstacles : les marcheurs les contournent
CACHE = {}


def charge(chemin):
    if chemin not in CACHE:
        CACHE[chemin] = unreal.load_asset(chemin)
    return CACHE[chemin]


def tire(rng, liste, sexe, clips):
    """Tirage pondéré dans (nom, poids) en gardant les mouvements qui existent pour ce sexe."""
    ok = [(n, w) for n, w in liste if n in clips[sexe]]
    return rng.choices([n for n, _ in ok], [w for _, w in ok])[0]


def lit_copies(chemin, noms):
    """Copies (16 flottants) de quelques modules dans instances.bin : {module: [[...], ...]} ; pour les couleurs des voitures."""
    import struct
    from array import array
    res = {}
    with open(chemin, "rb") as f:
        f.read(8)
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        d0 = f.tell()
        for m in head["modules"]:
            if m["nom"] in noms:
                f.seek(d0 + m["decalage_octets"])
                a = array("f")
                a.frombytes(f.read(m["nombre"] * 64))
                res[m["nom"]] = [a[i * 16:(i + 1) * 16] for i in range(m["nombre"])]
    return res


def acteurs():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def spawn_bp(cls, loc, rot=None, label=None, dossier=None):
    a = acteurs().spawn_actor_from_class(cls, loc, rot or unreal.Rotator(0, 0, 0))
    if label:
        a.set_actor_label(label)
    if dossier:
        a.set_folder_path(dossier)
    return a


def composant(a, nom):
    for c in a.get_components_by_class(unreal.SceneComponent):
        if c.get_name() == nom:
            return c
    return None


PALETTE = {}
NOIR_MIN = 0.03                                  # plancher linéaire des couleurs de tenue (sRGB environ 0,19)
RNG_T = random.Random(GRAINE + 11)              # tirage des couleurs de tenue : à part, pour ne pas modifier le placement des personnes


def lin_hex(h):
    """Couleur « #rrggbb » (sRGB) -> triplet linéaire."""
    h = h.lstrip("#")
    return tuple(((int(h[i:i + 2], 16) / 255.0) ** 2.2) for i in (0, 2, 4))


def couleurs_tenue(p):
    """Neuf valeurs pour les données primitives personnalisées de M_Passant : haut, bas (blanc = tenue d'origine), teint de la peau."""
    if not PALETTE:
        PALETTE.update(lit_json(PASS / "passants.json")["variations"]["tenue"])
    if p["metier"]:                                       # uniformes : on garde la tenue d'origine
        haut = bas = (1.0, 1.0, 1.0)
    else:
        haut, bas = lin_hex(RNG_T.choice(PALETTE["haut"])), lin_hex(RNG_T.choice(PALETTE["bas"]))
        # les vêtements photographiés (carreaux, coutures, imprimés) sont plus vrais que les couleurs unies : trois personnes sur cinq gardent toute leur tenue,
        # les autres n'ont qu'une pièce reteinte, dans un ton un peu passé
        sort = RNG_T.random()
        passe = lambda c: tuple(max(.75 * x + .25 * sum(c) / 3, NOIR_MIN) for x in c)       # un noir franc se voit comme un trou : charbon
        haut = passe(haut) if .6 <= sort < .82 else (1.0, 1.0, 1.0)
        bas = passe(bas) if sort >= .82 else (1.0, 1.0, 1.0)
    return haut + bas + tuple(p["teint"])


TETES_POSEES = []


def habille(a, p, clip, rng, sexe, vitesse=None, pos=None):
    """Donne le personnage `p` (entrée de passants.json), sa tenue, son échelle et son mouvement au composant Mesh de l'acteur."""
    m = composant(a, "Mesh")
    mesh = charge(f"{P}/Personnages/{p['personnage']}/SKM_{p['personnage']}_v{p['variante']}")
    anim = charge(f"{P}/Animations/{sexe}/A_{sexe}_{clip}")
    m.set_skeletal_mesh_asset(mesh)
    e = p["echelle"]
    m.set_relative_scale3d(unreal.Vector(e, e, e))
    # Couleurs de la tenue et du teint : variables de l'acteur (HautR... TeintB), recopiées dans les données primitives par le BeginPlay du Blueprint (graphe_teinte).
    # (Ni `set_custom_primitive_data_float` ni la propriété `custom_primitive_data` du composant ne suffisent : le rendu d'un acteur chargé depuis le niveau part
    # avec des données vides, et une valeur identique à celle du composant n'est pas retransmise.)
    for nom_c, v in zip(CPD, couleurs_tenue(p)):
        a.set_editor_property(nom_c, float(v))
    # L'animation : `override_animation_data` (état de la session) et la structure `animation_data` écrite par la propriété ne s'enregistrent pas avec l'acteur ;
    # les variables Anim et AnimPos, si : le BeginPlay du Blueprint les applique (graphe_teinte).
    if pos is None:
        pos = rng.uniform(0.0, anim.get_editor_property("sequence_length"))
    m.override_animation_data(anim, True, True, pos, 1.0)
    a.set_editor_property("Anim", anim)
    a.set_editor_property("AnimPos", float(pos))


# ------------------------------------------------------------------ étiquettes pour le dialogue
APPARENCES = RACINE / "dialogue" / "personnages" / "apparences.json"
AGES = {}


def age_vu(who):
    """Âge apparent (min, max) du personnage `who`, d'après dialogue/personnages/apparences.json ; None si inconnu."""
    if not AGES:
        AGES.update(lit_json(APPARENCES)["ages"] if APPARENCES.exists() else {"": [0, 0]})
    return AGES.get(who)


CASE_IDENT = 2.0                                         # m : un passant reste le même s'il revient à moins d'une case de sa place


def ident_passant(p, activite, x, y, pris):
    """Identifiant stable du passant pour le dialogue (graine de sa fiche, nom de sa sauvegarde) : empreinte du corps
    (personnage, variante), de l'activité et de la place (case de CASE_IDENT m). Replacer la foule ne le change pas tant que
    le même corps revient au même endroit ; sinon c'est une autre personne, qui ne se souvient de rien. Deux passants
    identiques sur la même case : le second prend l'empreinte suivante. `pris` : identifiants déjà donnés."""
    cle = f"{p['personnage']}|{p['variante']}|{activite}|{round(x / CASE_IDENT)}|{round(y / CASE_IDENT)}"
    n = 0
    while True:
        g = int(hashlib.sha1(f"{cle}|{n}".encode()).hexdigest()[:15], 16)   # 60 bits : tient dans le u64 du dialogue
        if g not in pris:
            pris.add(g)
            return g
        n += 1


def etiquette_dialogue(a, p, graine, activite, profil=None):
    """Étiquettes (Tags) que le jeu lit sur le passant abordé pour ouvrir sa conversation (dialogue.dll, vc_dialogue_ouvrir_passant) :
    la fiche tirée de `graine` ressemble alors au corps (sexe, âge apparent, tenue, objets visibles). Voir dialogue/LISEZMOI.md."""
    t = ["VC_Dialogue", f"vc_graine={graine}", f"vc_personnage={p['personnage']}", f"vc_sexe={p['sexe']}", f"vc_activite={activite}"]
    if profil:
        t.append(f"vc_profil={profil}")
    t += [f"vc_objet={o}" for o in p.get("accessoires", [])]
    a.set_editor_property("tags", [unreal.Name(x) for x in t])


def ajoute_objet(a, nom):
    """Objet attaché après coup (sac, téléphone, instrument, palette) : ajouté aux étiquettes du dialogue."""
    t = list(a.get_editor_property("tags"))
    t.append(unreal.Name(f"vc_objet={nom}"))
    a.set_editor_property("tags", t)


def supprime_ancien():
    """Retire du niveau les mannequins figés de l'export (modules marche_/debout_/assis_) et les acteurs d'une précédente foule."""
    lb = unreal.WorldPartitionBlueprintLibrary
    cibles = []
    for d in lb.get_actor_descs():
        lab, dos = str(d.label), str(d.folder_path)
        if dos.startswith("Foule") or re.match(r"^M_(marche|debout|assis)_\d+_\d+__", lab):
            cibles.append(d.guid)
    if not cibles:
        return 0
    lb.load_actors(cibles)
    n = 0
    for a in acteurs().get_all_level_actors():
        lab, dos = a.get_actor_label(), str(a.get_folder_path())
        if dos.startswith("Foule") or re.match(r"^M_(marche|debout|assis)_\d+_\d+__", lab):
            acteurs().destroy_actor(a)
            n += 1
    return n


class TrajetsFautifs(RuntimeError):
    """Garde de l'étape placer (M4) : un trajet ou un figurant touche encore un objet solide après correction ; rien n'est enregistré."""


PAS_SPLINE = 3.0                                 # m : longueur maximale d'un segment de la spline d'un marcheur (place libre latérale, M4)
# (M7) corps des métiers (passants.json) ; serveurs : variante à tablier si elle est importée (vivant.py, étape metiers)
METIERS_CORPS = {"serveur": ("Male_Adult_14", "Female_Adult_01", "Male_Adult_16", "Female_Adult_15"),
                 "livreur": ("Delivery_Male_01", "Male_Adult_03", "Delivery_Male_01", "Male_Adult_13", "Delivery_Male_01", "Male_Adult_07"),
                 "balayeur": ("Construction_Male_01", "Construction_Male_02")}
# tenues (linéaires : haut, bas) par (genre, uniforme d'origine) : serveurs en chemise blanche et pantalon noir ; livreurs en civil, tons de travail
METIERS_TENUES = {("serveur", False): (0.80, 0.80, 0.76, 0.035, 0.035, 0.04), ("livreur", False): (0.12, 0.10, 0.08, 0.06, 0.07, 0.09)}
ASSIS_SUR = re.compile(r"^(chaise|bench|caleche_\w+|mule)$")      # sièges : un figurant assis est dedans par définition
TABLES = re.compile(r"^(gueridon|table_nappe)$")  # tables : un figurant assis à table a les genoux dessous
ECART_GENS = 0.45                                    # m entre les axes de deux figurants debout (largeur d'épaules)
LIGNE_LIBRE = 0.75                                     # m entre un figurant debout et la ligne d'un marcheur


def reserve_musiciens(vie, obs, par_nom):
    """Places de la fanfare et des solistes, étui ouvert compris : décalées ensemble (3 m au plus) si l'une touche un objet, puis réservées dans les obstacles.
    Rend [{nom, x, y, z, cap, membres: [(pose, rang, x, y, cap)], etui, spectateurs, r_public, r_min, arc}]."""
    if not MUSICIENS or not EAL.does_asset_exist(f"{P}/Accessoires/SM_etui"):
        log("pas de musiciens : Data/musiciens.json ou les instruments manquent")
        return []
    spect = [a for a in vie["activites"] if a["type"] == "musicien"]
    voulus = [dict(FANFARE, nom="fanfare", pupitres=PUPITRES, etui=(1.95, 0.0), r_public=5.6, r_min=2.7, arc=55.0)]
    for i, pose, rang, av in SOLISTES:
        if i < len(spect):
            m, c = spect[i], math.radians(spect[i]["cap"])
            voulus.append({"nom": f"solo{i}", "x": m["x"] + av * math.cos(c), "y": m["y"] + av * math.sin(c), "z": m["z"], "cap": m["cap"], "rayon": 0.45, "pupitres": [(pose, rang, 0.0, 0.0, 0.0)],
                           "etui": (1.15, 0.25), "spectateurs": max(int(m.get("spectateurs", 3)), 3), "r_public": max(float(m.get("rayon_public", 3.5)), 3.2), "r_min": 1.6, "arc": 88.0})
    res = []
    for g in voulus:
        manque = [q for pose, rang, *_ in g["pupitres"] for q in [tuple(list(MUSICIENS[pose]["corps"])[rang].split(":"))] if (q[0], int(q[1])) not in par_nom]
        if manque:
            log("musiciens sans corps :", g["nom"], manque)
            continue
        c = math.radians(g["cap"])
        monde = lambda x0, y0, av, ga: (x0 + av * math.cos(c) - ga * math.sin(c), y0 + av * math.sin(c) + ga * math.cos(c))
        essais = [(0.0, 0.0)] + [(0.2 * k * math.cos(math.radians(22.5 * j)), 0.2 * k * math.sin(math.radians(22.5 * j))) for k in range(1, 16) for j in range(16)]
        for ex, ey in essais:
            x0, y0 = g["x"] + ex, g["y"] + ey
            pts = [monde(x0, y0, av, ga) for _, _, av, ga, _ in g["pupitres"]]
            if all(obs.libre(x, y, g["z"], 0.55) and not interdit(x, y) for x, y in pts) and obs.libre(*monde(x0, y0, *g["etui"]), g["z"], 0.4):
                break
        else:
            log("musiciens sans place libre :", g["nom"], round(g["x"], 1), round(g["y"], 1))
            continue
        g.update(x=x0, y=y0, etui=monde(x0, y0, *g["etui"]), membres=[(pose, rang, *q, g["cap"] - tourne) for (pose, rang, _, _, tourne), q in zip(g["pupitres"], pts)])
        res.append(g)
        if ex or ey:
            log("musiciens décalés :", g["nom"], "de", round(math.hypot(ex, ey), 1), "m")
    for g in res:                                        # après toutes les recherches : un groupe ne gêne pas la recherche du suivant
        for k, (x, y, r_) in enumerate([(g["x"], g["y"], g["rayon"]), (*g["etui"], 0.4)]):
            obs._range(obstacles.Obstacle("disque", OBJET_MUSICIEN, (x, y, r_), 0.0, 2.2, None, f"{g['nom']}#{k}"))
    return res


def etape_placer():
    rng = random.Random(GRAINE)
    vie = lit_json(VIE)
    inv = lit_json(PASS / "passants.json")
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(f"{JEU}/L_VieuxCarre"):
        raise RuntimeError("niveau introuvable : lancer d'abord l'étape niveau de importer.py")
    n = supprime_ancien()
    log("acteurs retirés du niveau (mannequins figés, ancienne foule) :", n)
    pool = {s: [p for p in inv["personnages"] if p["sexe"] == s and not p["metier"] and EAL.does_asset_exist(f"{P}/Personnages/{p['personnage']}/SKM_{p['personnage']}_v{p['variante']}")] for s in "FM"}
    if 2 * sum(1 for p in inv["personnages"] if p.get("mh")) >= len(inv["personnages"]):      # vraies têtes livrées : les quelques corps qui n'en ont pas ne sont plus tirés
        pool = {s: [p for p in L if p.get("mh")] or L for s, L in pool.items()}
    clips = {s: inv["clips"][s] for s in "FM"}
    par_nom = {(p["personnage"], p["variante"]): p for p in inv["personnages"]}
    cls_p = charge(f"{F}/BP_Passant").generated_class()
    cls_f = charge(f"{F}/BP_Figurant").generated_class()
    cls_v = charge(f"{F}/BP_Voiture").generated_class()
    net = Pietons(vie)
    t_obs = time.time()
    obs = obstacles.Obstacles(EXPORT_INST.parent, VIE.parent / "city.json")
    log("objets solides (M4) :", len(obs.liste), "en", round(time.time() - t_obs, 1), "s")
    musique = reserve_musiciens(vie, obs, par_nom)       # avant les marcheurs, qui contournent les musiciens
    m4 = {"trajets_verifies": 0, "trajets_fautifs_avant": 0, "corriges": 0, "en_file": 0, "raccourcis": 0, "retires": 0, "remplaces_sur_place": 0,
          "figurants_verifies": 0, "figurants_fautifs_avant": 0, "figurants_deplaces": 0, "figurants_retires": 0, "figurants_sur_trajets": 0, "figurants_decales_trajets": 0, "figurants_retires_trajets": 0, "objets_touches_avant": {}}
    m4_exemples = []                                     # trajets fautifs avant correction (pour le journal) : position, objet, ce qu'on en a fait
    m4_routes = []                                       # (étiquette, ligne du membre, décalage) de chaque marcheur posé : garde finale
    m4_figes = []                                        # (étiquette, x, y, z, dégagement, filtre) de chaque figurant posé

    def permis(x, y):
        """Le point est sur une voie du graphe piéton (trottoir, allée, passage...), corps compris (débord de 15 cm au plus)."""
        pr = net.proche(x, y, 4.0)
        return bool(pr) and pr[2] <= max(net.largeur(pr[0]) / 2 - 0.15, 0.5)

    def verifie_trajet(route, places, demi, n, premier=True):
        """Trajet d'une unité de marcheurs : vérifié contre les objets solides (chaque membre sur sa ligne), corrigé s'il en touche un
        (écarts latéraux, au besoin en file). Rend (route, places, demi) ou None si la correction échoue."""
        lignes = sorted({c for c, _ in places})
        f0 = [f for c in lignes for f in obstacles.fautes(obs, route, cote=c)]
        if premier:
            m4["trajets_verifies"] += 1
        if not f0:
            return route, places, demi
        if premier:
            m4["trajets_fautifs_avant"] += 1
            for f in f0:
                m4["objets_touches_avant"][f[3].nom] = m4["objets_touches_avant"].get(f[3].nom, 0) + 1
            m4_exemples.append({"x": round(f0[0][0], 2), "y": round(f0[0][1], 2), "objets": [f[3].decrit() for f in f0[:6]], "personnes": n})
        if not M4:
            return route, places, demi
        for p_ in (permis, None):                        # d'abord en restant sur la voie, sinon contre les seuls objets
            r2 = obstacles.corrige_sur(obs, route, obstacles.DEGAGEMENT, p_, lignes=lignes)
            if r2 is not None and not route_interdite(r2):
                return r2, places, demi
            if demi > 0:                                 # côte à côte impossible : en file (sans tirage)
                r2 = obstacles.corrige_sur(obs, route, obstacles.DEGAGEMENT, p_, lignes=[0.0])
                if r2 is not None and not route_interdite(r2):
                    m4["en_file"] += 1
                    return r2, [(0.0, (n - 1 - i) * ECART_FILE) for i in range(n)], 0.0
        if premier and obstacles.ECHEC:
            mot, pt = obstacles.ECHEC
            d_, ob_ = obs.plus_proche(pt[0], pt[1], pt[2])
            m4_exemples[-1]["echec"] = {"motif": mot, "x": round(pt[0], 2), "y": round(pt[1], 2), "objet": ob_.nom if ob_ else None}
        return None
    routes = []                                          # routes (m) des marcheurs : relevé des zones interdites en fin d'étape
    temoins = []                                         # un exemple de chaque cas (position en m, cap) : out/<ville>/unreal/foule_temoins.json, pour les vues d'essai
    groupes = {"seuls": 0, "deux": 0, "trois": 0, "en_file": 0, "arrets": 0}
    compte = {"marcheurs": 0, "debout": 0, "assis": 0, "voitures": 0, "caleches": 0, "roles": 0, "sacs": 0, "tel": 0, "musiciens": 0, "peintres": 0, "public": 0, "dialogue": 0}

    idents = set()

    def graine(p, activite, x, y):
        """Identifiant stable du passant pour le dialogue (voir ident_passant)."""
        compte["dialogue"] += 1
        return ident_passant(p, activite, x, y, idents)
    rng_a = random.Random(GRAINE + 29)                    # tirages des accessoires et du spectacle de rue, à part
    rng_vieux = random.Random(GRAINE + 41)                # corps âgés des peintres, à part
    avec_sup = {(sx, c) for sx in "FM" for c in MARCHES if EAL.does_asset_exist(f"{P}/Animations/{sx}/A_{sx}_{c}_sac") and EAL.does_asset_exist(f"{P}/Animations/{sx}/A_{sx}_{c}_tel")}
    sacs_ok = EAL.does_asset_exist(f"{P}/Accessoires/SM_sac_kraft")

    def une_personne(sexe=None, nom=None):
        if nom:
            ps = [p for p in inv["personnages"] if p["personnage"] == nom]
            p = rng.choice(ps)
            return p, p["sexe"]
        sexe = sexe or rng.choice("FFMM")
        return rng.choice(pool[sexe]), sexe

    rng_g = random.Random(GRAINE + 53)                    # groupes et arrêts des marcheurs, à part : le reste du placement ne bouge pas
    vitrines = [(v["x"], v["y"]) for v in vie["activites"] if v["type"] == "regarder" and v.get("objet") != "chevalet"]
    cases_v = {}
    for vx, vy in vitrines:
        cases_v.setdefault((int(vx // 20), int(vy // 20)), []).append((vx, vy))

    def vitrines_pres(route):
        xs, ys = [q[0] for q in route], [q[1] for q in route]
        return [v for cx in range(int((min(xs) - 3) // 20), int((max(xs) + 3) // 20) + 1)
                for cy in range(int((min(ys) - 3) // 20), int((max(ys) + 3) // 20) + 1) for v in cases_v.get((cx, cy), ())]

    def taille_groupe(k, x, y):
        e = net.E[k]
        touriste = e.get("rue") == "Bourbon St" or e["type"] in ("berge", "allee", "grille") or math.hypot(x - 4.65, y + 272.2) < 120.0
        return rng_g.choices((1, 2, 3), GROUPES_TOURISTES if touriste else GROUPES_AILLEURS)[0]

    def compagnons(p0, sexe0, n):
        """n - 1 personnes de plus (corps différents) ; un couple mixte une fois sur deux."""
        res, pris_ = [], {p0["personnage"]}
        for _ in range(n - 1):
            sx = ("M" if sexe0 == "F" else "F") if n == 2 and rng_g.random() < 0.5 else rng_g.choice("FFMM")
            choix = [q for q in pool[sx] if q["personnage"] not in pris_] or pool[sx]
            q = rng_g.choice(choix)
            pris_.add(q["personnage"])
            res.append((q, sx))
        return res

    # (scènes) allures, chiens et gobelets : tirages à part, les autres ne bougent pas
    rng_v = random.Random(GRAINE + 71)
    posees = []                                           # figurants posés : fiche pour scenes.py
    marcheurs_v = []                                      # marcheurs posés : (étiquette, groupe, x, y) pour les heures de présence
    acteurs_v = {}                                        # étiquette -> acteur
    chiens = []

    def anim_vie(sx, nom_, repli):
        """Clip de la vie de quartier (clips_vie.json) s'il est importé, sinon son repli."""
        return nom_ if EAL.does_asset_exist(f"{P}/Animations/{sx}/A_{sx}_{nom_}") else repli

    def allure_proche(sx, q, vise, defaut):
        """Une autre démarche de même allure à 15 % près, pour que deux voisins ne marchent pas du même pas."""
        ok = [c_ for c_, _w in CLIPS_MARCHE if c_ in clips[sx] and .87 < vise / max(clips[sx][c_]["vitesse_ms"] * 100.0 * q["echelle"], 1.0) < 1.13]
        return rng_v.choice(ok) if ok else defaut

    def marcheur(x, y, cap, nom=None, clip=None, longueur=None, k_t=None):
        """Un passant qui marche, ou un groupe de deux ou trois (couple, amis) qui avance ensemble, côte à côte ou en file ; une part porte un
        sac de courses (main droite) ou téléphone en marchant (animations `<clip>_sac`, `<clip>_tel`). Les passants ordinaires s'arrêtent
        parfois devant une vitrine ou un étal, ou au hasard (insere_pauses), et jouent alors une attente ou une discussion (graphe_marcheur) ;
        les personnages de métier (`nom` donné) vont seuls et sans s'arrêter. Rend le nombre de personnes posées (0 : aucun chemin)."""
        pr = k_t or net.proche(x, y, 5.0)
        if not pr:
            return 0
        k, t, _ = pr
        p, sexe = une_personne(nom=nom)
        clip = clip or tire(rng, CLIPS_MARCHE, sexe, clips)
        pts = net.marche(rng, k, t, cap, longueur or rng.uniform(40, 110))
        larg = min(net.largeur(k), net.larg_min, 3.0)
        w = rng.uniform(0.25, 0.5) * larg       # décalage à droite borné par l'arête la plus étroite du trajet (contournement du bassin : 1,2 m)
        n = 1 if nom else taille_groupe(k, x, y)
        membres = [(p, sexe)] + (compagnons(p, sexe, n) if n > 1 else [])
        places, demi = disposition(n, larg, rng_g)
        if demi > 0:
            w = min(max(w, demi + 0.1), 0.5 * larg - demi - 0.1)
        if M4:                                  # (M4) pas plus près du bord de la voie (façade, bordure) que le dégagement du corps (même tirage)
            w = min(w, max(0.5 * larg - obstacles.DEGAGEMENT - 0.05 - demi, 0.1))
        route = route_aller_retour(pts, w)
        if not route or sum(math.dist(a[:2], b[:2]) for a, b in zip(route, route[1:])) < 30.0:
            return 0                                        # chemin trop court (impasse) : pas de passant
        route = adoucit(route)
        if route_interdite(route):
            return 0
        if demi > 0 and any(c and route_interdite(decale(route, c)) for c, _ in places):
            places, demi = disposition(n, 0.0, rng_g)          # trop près de la fontaine côte à côte : en file
        # (M4) trajet vérifié contre les objets solides, corrigé, sinon raccourci (chemin du graphe coupé avant l'obstacle), sinon retiré
        res = verifie_trajet(route, places, demi, n)
        if res is not None and res[0] is not route:
            m4["corriges"] += 1
            m4_exemples[-1]["devenu"] = "corrigé" + (" (en file)" if res[2] == 0 and demi > 0 else "")
        if res is None:
            for k_ in range(len(pts) - 1, 1, -1):
                r_ = route_aller_retour(pts[:k_], w)
                if not r_ or sum(math.dist(a[:2], b[:2]) for a, b in zip(r_, r_[1:])) < 30.0:
                    break
                r_ = adoucit(r_)
                if not route_interdite(r_):
                    res = verifie_trajet(r_, places, demi, n, premier=False)
                    if res is not None:
                        m4["raccourcis"] += 1
                        m4_exemples[-1]["devenu"] = f"raccourci ({len(pts) - k_} arêtes du graphe en moins)"
                        break
            if res is None:
                m4["retires"] += 1
                m4_exemples[-1]["devenu"] = "retiré"
                return 0
        route, places, demi = res
        if M4:
            route = obstacles.densifie(route, PAS_SPLINE)    # segments de 3 m au plus : la place libre latérale (échelle Y, Z de la spline) reste fine
        if nom:
            pts_p, echelles, nb_arrets = route, {i: 0.0 for i in range(len(route))}, 0
        else:
            pts_p, echelles, nb_arrets = insere_pauses(route, vitrines_pres(route), rng_g)
        if M4:                                             # place libre à gauche (Y) et à droite (Z) de l'axe, en m, pour l'évitement du jeu (VCFoule)
            mg = obstacles.marges(obs, pts_p, obstacles.DEGAGEMENT, permis, emax=1.2, lignes=sorted({c for c, _ in places}))
            echelles = {i: (echelles.get(i, 0.0), round(g, 2), round(d, 2)) for i, (g, d) in enumerate(mg)}
        pts_ue = [ue_vec(*q) for q in pts_p]
        # vitesse du groupe : celle du plus lent ; chacun garde son pas (Cadence), avec un léger écart personnel quand il est seul
        def naturelle(q, sx, c):
            return clips[sx][c]["vitesse_ms"] * 100.0 * q["echelle"]
        clips_m = [clip] + [clip if clip in clips[sx] else "marche" for _, sx in membres[1:]]
        vitesse = min(naturelle(q, sx, c) for (q, sx), c in zip(membres, clips_m))
        if n == 1 and not nom:
            e_ = rng_g.uniform(0.94, 1.05)
            vitesse *= 1.0 + 1.8 * (e_ - 1.0) if SCENES else e_
        chien = None
        if SCENES and not nom:
            clips_m = clips_m[:1] + [allure_proche(sx, q, vitesse, c) for (q, sx), c in list(zip(membres, clips_m))[1:]]
            t_c = rng_v.random()
            if n == 1 and t_c < 0.10 and len(chiens) < 12 and all(math.hypot(x - cx_, y - cy_) > 60.0 for cx_, cy_ in chiens) \
                    and not obstacles.fautes(obs, route, 0.30, cote=0.55):      # le chien trotte à droite : sa ligne est libre aussi
                chien = rng_v.choice(("shiba", "labrador"))
                chiens.append((x, y))
                clips_m = ["marche"]
                vitesse = min(vitesse, 0.98 * naturelle(p, sexe, "marche"))
                vitesse = max(vitesse, 0.85 * naturelle(p, sexe, "marche"))
        arret = rng_g.uniform(2.5, 7.0)
        tete = max(av for _, av in places) * 100.0 + 90.0
        gid = None
        L0 = None
        for m, ((q, sx), c, (cote, avance)) in enumerate(zip(membres, clips_m, places)):
            a = spawn_bp(cls_p, pts_ue[0], unreal.Rotator(0, 0, 0), f"Passant_{compte['marcheurs']}", "Foule/Marcheurs")
            pose_spline(a, pts_ue, True, echelles)
            rg = rng if m == 0 else rng_g                  # le meneur garde les tirages d'avant les groupes (même corps, même place)
            sup = None
            if not q["metier"] and (sx, c) in avec_sup:
                tir = rng_a.random() if m == 0 else rng_g.random()
                part_tel = PART_TEL if n == 1 else 0.0
                sup = "sac" if tir < PART_SAC else ("tel" if tir < PART_SAC + part_tel else None)
            gobelet = False
            if SCENES and not nom:
                t_g = rng_v.random()
                if chien:
                    sup = None
                elif sup is None and t_g < (0.32 if net.E[k].get("rue") == "Bourbon St" else 0.05) and 0.8 < vitesse / naturelle(q, sx, "marche") < 1.2:
                    gobelet, c = True, "marche"
            habille(a, q, f"{c}_{sup}" if sup else anim_vie(sx, "promene_chien", c) if chien else anim_vie(sx, "marche_gobelet", c) if gobelet else c, rg, sx)
            ident = graine(q, "marche", x, y)
            etiquette_dialogue(a, q, ident, "marche")
            if M4:                                         # spline avec la place libre latérale (échelles Y, Z) : le greffon VCFoule peut écarter ce marcheur
                a.set_editor_property("tags", list(a.get_editor_property("tags")) + [unreal.Name("vc_m4")])
            if chien or gobelet:
                a.set_editor_property("tags", list(a.get_editor_property("tags")) + [unreal.Name(f"vc_chien={chien}" if chien else "vc_tient=gobelet")])
                compte["chiens" if chien else "gobelets"] = compte.get("chiens" if chien else "gobelets", 0) + 1
            if n > 1:
                gid = gid or ident
                tg = list(a.get_editor_property("tags"))
                tg += [unreal.Name(f"vc_groupe={gid}"), unreal.Name(f"vc_avec={n - 1}")]
                a.set_editor_property("tags", tg)
            if sup == "sac":
                if sacs_ok:
                    sac = (rng_a if m == 0 else rng_g).choice(SACS)
                    attache(a, sac, etiquette=f"Sac_{compte['sacs']}")
                    ajoute_objet(a, sac)
                    compte["sacs"] += 1
            elif sup == "tel":
                ajoute_objet(a, "telephone")
                compte["tel"] += 1
            if sup == "sac":
                c_arret = tire(rng_g, [("hold_bag_idle_01", 1.0), ("attente", 0.01)], sx, clips)
            elif sup == "tel":
                c_arret = tire(rng_g, [("telephone", 1.0), ("cell_phone_talk_01", 1.0)], sx, clips)
            else:
                c_arret = tire(rng_g, CLIPS_PARLE if n > 1 else CLIPS_ARRET, sx, clips)
            if gobelet:
                c_arret = anim_vie(sx, "boit_debout", c_arret)
            a.set_editor_property("AnimArret", charge(f"{P}/Animations/{sx}/A_{sx}_{c_arret}"))
            cas_t = sup or ("groupe" if n > 1 else ("passant" if not q["metier"] else None))
            if m == 0 and cas_t and sum(1 for t_ in temoins if t_["cas"] == cas_t) < (3 if sup else 2):
                temoins.append({"cas": cas_t, "x": route[0][0], "y": route[0][1], "z": route[0][2] if len(route[0]) > 2 else 0.0, "nom": a.get_actor_label(), "sexe": sx})
            if L0 is None:
                L0 = a.get_component_by_class(unreal.SplineComponent).get_spline_length()
                d_depart = rng.uniform(0.0, L0)
            a.set_editor_property("Dist", d_depart)
            a.set_editor_property("Vitesse", vitesse)
            a.set_editor_property("Cadence", max(0.8, min(1.2, vitesse / naturelle(q, sx, c))))
            a.set_editor_property("Cote", cote * 100.0)
            a.set_editor_property("Avance", avance * 100.0)
            a.set_editor_property("Tete", tete)
            # (M4) le greffon VCFoule s'occupe du promeneur (il s'écarte, sinon ralentit et s'arrête) : l'arrêt du Blueprint, jugé sur la ligne et non sur le
            # corps écarté, l'arrêterait à côté de lui ; rayon 0 = jamais
            a.set_editor_property("RayonSonde", 0.0 if M4 else 90.0 + demi * 100.0)
            a.set_editor_property("TempsArret", arret)
            a.set_editor_property("EnMarche", True)
            routes.append(decale(route, cote) if cote else route)
            m4_routes.append((a.get_actor_label(), route, cote))
            marcheurs_v.append((a.get_actor_label(), str(gid or ident), x, y))
            acteurs_v[a.get_actor_label()] = a
            compte["marcheurs"] += 1
        groupes[{1: "seuls", 2: "deux", 3: "trois"}[n]] += 1
        groupes["en_file"] += int(n > 1 and demi == 0)
        groupes["arrets"] += nb_arrets
        return n

    lignes_m4 = {}                                       # case de 2 m -> points des lignes des marcheurs déjà posés (M4)
    assis_table = []                                     # (M7) clients assis à une table : terrasses occupées, servies par les serveurs
    debout_poses = {}                                    # case de 1 m -> figurants debout déjà posés : deux corps ne se traversent pas

    def pres_gens(x, y, z):
        cx, cy = int(x // 1.0), int(y // 1.0)
        return any(abs(z - qz) < 1.0 and (qx - x) ** 2 + (qy - y) ** 2 < ECART_GENS ** 2
                   for i in (cx - 1, cx, cx + 1) for j in (cy - 1, cy, cy + 1) for qx, qy, qz in debout_poses.get((i, j), ()))

    def pres_ligne(x, y, rayon):
        """Un point d'une ligne de marcheur (membre de groupe compris) à moins de `rayon` m : un figurant debout là le bloquerait."""
        if not lignes_m4 and m4_routes:
            for _lab, route_, cote_ in m4_routes:
                for q in obstacles.echantillons(route_, 0.25, True, cote_):
                    lignes_m4.setdefault((int(q[0] // 2.0), int(q[1] // 2.0)), []).append((q[0], q[1]))
            lignes_m4[None] = []
        cx, cy = int(x // 2.0), int(y // 2.0)
        r2 = rayon * rayon
        for i in (cx - 1, cx, cx + 1):
            for j in (cy - 1, cy, cy + 1):
                for qx, qy in lignes_m4.get((i, j), ()):
                    if (qx - x) ** 2 + (qy - y) ** 2 < r2:
                        return True
        return False

    def fige(x, y, z, cap, p, sexe, clip, assis=False, nom="Fige", activite="attente", profil=None, ancre=None, pos=None):
        """`ancre` : la place qui fait l'identité du passant (le spectacle pour son public), à défaut sa position. `pos` : instant de départ du clip ; donné pour un musicien,
        dont la place a été réservée avant les marcheurs (`reserve_musiciens`) et ne bouge plus."""
        if interdit(x, y):
            return None
        reserve = activite == "musicien"
        # (M4) pas dans un objet : un assis n'est jugé ni sur son siège ni (à table) sur la table ; sinon on le décale (moins d'1 m), sinon on ne le pose pas
        deg = 0.15 if assis else 0.30
        filtre = (lambda ob: bool(ASSIS_SUR.match(ob.nom) or (activite == "table" and TABLES.match(ob.nom)))) if assis else (lambda ob: ob.nom == OBJET_MUSICIEN) if reserve else None
        m4["figurants_verifies"] += 1
        d0, ob0 = obs.plus_proche(x, y, z, filtre)
        if d0 < deg:
            m4["figurants_fautifs_avant"] += 1
            m4["objets_touches_avant"][ob0.nom] = m4["objets_touches_avant"].get(ob0.nom, 0) + 1
            if M4:
                place = None
                for r_ in [0.1 * k for k in range(1, 11)]:
                    for k in range(16):
                        an = math.radians(cap + 22.5 * k)
                        qx, qy = x + r_ * math.cos(an), y + r_ * math.sin(an)
                        if obs.libre(qx, qy, z, deg + 0.03, filtre) and not interdit(qx, qy):
                            place = (qx, qy)
                            break
                    if place:
                        break
                if place is None:
                    m4["figurants_retires"] += 1
                    m4_exemples.append({"figurant": nom, "x": round(x, 2), "y": round(y, 2), "objets": [ob0.decrit()], "devenu": "retiré"})
                    return None
                m4["figurants_deplaces"] += 1
                m4_exemples.append({"figurant": nom, "x": round(x, 2), "y": round(y, 2), "objets": [ob0.decrit()], "devenu": f"décalé de {math.dist(place, (x, y)):.1f} m"})
                x, y = place
        # (M4) debout, pas sur la ligne d'un marcheur (corps + corps + jeu = 0,72 m, comme le greffon VCFoule) : il l'arrêterait pour de bon
        if M4 and not assis and not reserve and m4_routes and pres_ligne(x, y, LIGNE_LIBRE):
            m4["figurants_sur_trajets"] += 1
            place = None
            for r_ in [0.1 * k for k in range(1, 26 if not REMPLACE else 36)]:      # jusqu'à 2,5 m ; (lot 2) 3,5 m plutôt que de le retirer
                for k in range(16):
                    an = math.radians(cap + 22.5 * k)
                    qx, qy = x + r_ * math.cos(an), y + r_ * math.sin(an)
                    if not pres_ligne(qx, qy, LIGNE_LIBRE) and obs.libre(qx, qy, z, deg + 0.03) and not interdit(qx, qy):
                        place = (qx, qy)
                        break
                if place:
                    break
            if place is None:
                m4["figurants_retires_trajets"] += 1
                return None
            m4["figurants_decales_trajets"] += 1
            x, y = place
        # deux figurants debout à la même place (la scène en met parfois l'un sur l'autre) : le second se range à côté
        if not assis and not reserve:
            if pres_gens(x, y, z):
                place = next(((qx, qy) for r_ in (0.1 * k for k in range(3, 16)) for k in range(16)
                              for qx, qy in [(x + r_ * math.cos(math.radians(cap + 22.5 * k)), y + r_ * math.sin(math.radians(cap + 22.5 * k)))]
                              if not pres_gens(qx, qy, z) and obs.libre(qx, qy, z, deg + 0.03) and not interdit(qx, qy) and not (M4 and m4_routes and pres_ligne(qx, qy, LIGNE_LIBRE))), None)
                if place is None:
                    return None
                x, y = place
        if not assis:
            debout_poses.setdefault((int(x // 1.0), int(y // 1.0)), []).append((x, y, z))
        a = spawn_bp(cls_f, ue_vec(x, y, z), unreal.Rotator(0, 0, ue_cap(cap)), f"{nom}_{len(m4_figes)}", "Foule/Figes")
        m4_figes.append((a.get_actor_label(), x, y, z, deg, filtre))
        posees.append({"acteur": a.get_actor_label(), "x": x, "y": y, "z": z, "cap": cap, "sexe": sexe, "clip": clip, "activite": activite, "profil": profil, "assis": assis,
                       "nom": nom, "ancre": ancre, "echelle": p["echelle"], "metier": bool(p["metier"])})
        acteurs_v[a.get_actor_label()] = a
        if activite == "table":
            assis_table.append((x, y))
        habille(a, p, clip, rng, sexe, pos=pos)
        if p.get("mh") and os.environ.get("VC_HORS_UNREAL") != "1":   # où regarder une tête réelle de près (perf.py --lieu)
            q_, r_ = a.get_actor_location(), a.get_actor_rotation()
            TETES_POSEES.append({"qui": p["personnage"], "v": p["variante"], "mh": p["mh"]["nom"], "clip": clip, "lieu": [round(q_.x), round(q_.y), round(q_.z)], "cap": round(r_.yaw)})
        ax, ay = ancre or (x, y)
        etiquette_dialogue(a, p, graine(p, activite, ax, ay), activite, profil)
        if assis:
            composant(a, "Capsule").set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return a

    # ---- passants qui marchent : un figurant « marche » de la scène sur DENSITE, qui part dans son sens
    fig = vie["figurants_initiaux"]
    marche = [f for f in fig if f["etat"] == "marche"]
    rng.shuffle(marche)
    voulus = int(len(marche) * DENSITE)
    for f in marche:
        if compte["marcheurs"] >= voulus:
            break
        retires = m4["retires"]
        if marcheur(f["x"], f["y"], f["cap"]) or not (M4 and REMPLACE) or m4["retires"] == retires:
            continue
        # (lot 2) trajet retiré (il touchait un objet sans correction possible) : d'autres trajets partis du même endroit, tirés à part (graine
        # fixe d'après la place), pour que les rues encombrées (Bourbon) gardent leur monde au lieu de le céder aux rues dégagées ; les tirages
        # ordinaires sont rendus ensuite tels quels (les autres marcheurs ne changent pas)
        etats = (rng.getstate(), rng_g.getstate(), rng_a.getstate())
        fait = 0
        for essai in range(1, 7):
            g_ = GRAINE * 1000003 + int(round(f["x"] * 10)) * 7919 + int(round(f["y"] * 10)) * 104729 + essai
            rng.seed(g_)
            rng_g.seed(g_ + 53)
            rng_a.seed(g_ + 29)
            fait = marcheur(f["x"], f["y"], f["cap"] + (180.0 if essai % 2 == 0 else 0.0))
            if fait:
                break
        rng.setstate(etats[0])
        rng_g.setstate(etats[1])
        rng_a.setstate(etats[2])
        m4["retires"] = retires + (0 if fait else 1)
        m4["remplaces_sur_place"] += 1 if fait else 0
    log("passants qui marchent :", compte["marcheurs"], "sur", len(marche), "figurants de marche ; unités :", groupes)
    compte["groupes"] = dict(groupes)
    # Tirages suivants (figurants, spectacle, métiers, voitures) indépendants du nombre de marcheurs posés : changer les marcheurs
    # (groupes, densité) ne change plus le reste de la foule. (Introduit avec les groupes le 19/12 : le reste a changé une fois.)
    rng.seed(GRAINE + 1)
    # ---- figurants debout : groupes qui discutent (moins de 1,4 m) ou personnes seules
    deb = [f for f in fig if f["etat"] == "debout"]
    rng.shuffle(deb)
    deb = deb[:int(len(deb) * FIGURANTS)]
    pris = set()
    for i, f in enumerate(deb):
        if i in pris:
            continue
        g = [i]
        for j, f2 in enumerate(deb):
            if j != i and j not in pris and math.hypot(f2["x"] - f["x"], f2["y"] - f["y"]) < 1.4 and len(g) < 4:
                g.append(j)
        pris.update(g)
        cx = sum(deb[j]["x"] for j in g) / len(g)
        cy = sum(deb[j]["y"] for j in g) / len(g)
        parle = len(g) >= 2
        for j in g:
            q = deb[j]
            p, sexe = une_personne()
            if parle:
                cap = math.degrees(math.atan2(cy - q["y"], cx - q["x"])) if math.hypot(cx - q["x"], cy - q["y"]) > 0.15 else q["cap"]
                clip = tire(rng, CLIPS_PARLE, sexe, clips)
            else:
                cap, clip = q["cap"], tire(rng, CLIPS_SEUL, sexe, clips)
            fige(q["x"], q["y"], q["z"], cap, p, sexe, clip, activite="discussion" if parle else "attente")
            compte["debout"] += 1
    # ---- assis : à table si une table est proche
    chaises = [a for a in vie["activites"] if a["type"] == "chaise"]
    ass = [f for f in fig if f["etat"] == "assis"]
    rng.shuffle(ass)
    for f in ass[:int(len(ass) * FIGURANTS)]:
        table = any(math.hypot(c["x"] - f["x"], c["y"] - f["y"]) < 0.6 and c.get("table") for c in chaises)
        p, sexe = une_personne()
        fige(f["x"], f["y"], f["z"], f["cap"], p, sexe, tire(rng, CLIPS_TABLE if table else CLIPS_CHAISE, sexe, clips), assis=True, activite="table" if table else "chaise")
        compte["assis"] += 1
    log("figurants debout :", compte["debout"], "; assis :", compte["assis"])
    # ---- personnages de métier (vie.json, densites.roles)
    D = vie["densites"]["roles"]
    for r in D.get("police", {}).get("presents", {}).get("soir", 0) and range(D["police"]["presents"]["soir"]) or ():
        edges = [k for k, e in enumerate(net.E) if e["type"] == "rue_pietonne" and e["rue"] == "Bourbon St"]
        if edges:
            k = rng.choice(edges)
            e = net.E[k]
            A, B = net.N[e["a"]], net.N[e["b"]]
            t = rng.uniform(.2, .8)
            p, sexe = une_personne(nom="Police_Male_01")
            fige(A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t, 0.0, rng.uniform(-180, 180), p, sexe, "idle_waiting_01", nom="Police")
            compte["roles"] += 1
    for nom, clip, k_edge, nb in (("Delivery_Male_01", "walk_fast_01", None, 4), ("Sports_Male_01", "walk_fast_01", "berge", 2), ("Sports_Female_01", "walk_fast_01", "berge", 2)):
        for _ in range(nb):
            cand = [k for k, e in enumerate(net.E) if (k_edge is None and e["type"] == "trottoir") or e["type"] == k_edge]
            k = rng.choice(cand)
            e = net.E[k]
            A = net.N[e["a"]]
            if marcheur(A[0], A[1], rng.uniform(-180, 180), nom=nom, clip=clip, longueur=rng.uniform(60, 130), k_t=(k, rng.random(), 0.0)):
                compte["roles"] += 1
    log("personnages de métier :", compte["roles"])
    # ---- spectacle de rue : musiciens (activités `musicien` de vie.json) avec leur public, peintres devant leur chevalet (`regarder`, objet `chevalet`)
    def sur_trottoir(x, y):
        pr = net.proche(x, y, 3.5)
        return bool(pr) and pr[2] < min(net.largeur(pr[0]), 3.5) / 2 + 0.25 and net.E[pr[0]]["type"] != "passage"

    def public(x, y, z, cap_vers, n, rayon, arc=55.0, rmin=1.7, face_a=None):
        """n spectateurs en demi-cercle autour de (x, y) (cap_vers : direction du centre du public, en degrés), tournés vers (x, y) ; seulement sur le trottoir."""
        poses = 0
        for _ in range(n * 8):
            if poses >= n:
                break
            ang = math.radians(cap_vers + rng_a.uniform(-arc, arc))
            r = rng_a.uniform(rmin, max(rmin + 0.3, rayon))
            px, py = x + r * math.cos(ang), y + r * math.sin(ang)
            if not sur_trottoir(px, py):
                continue
            p_, sx = une_personne()
            clip = tire(rng_a, CLIPS_PUBLIC, sx, clips)
            vers = math.degrees(math.atan2((face_a[1] if face_a else y) - py, (face_a[0] if face_a else x) - px)) + rng_a.uniform(-15, 15)
            fige(px, py, z, vers, p_, sx, clip, nom="Public", activite="regarder", ancre=(x, y))
            poses += 1
            compte["public"] += 1
        return poses
    ordre_pub = lambda g: (g["x"], g["y"], g["z"], g["cap"])
    for k, g in enumerate(musique):
        for pose, rang, x, y, cap in g["membres"]:
            d = MUSICIENS[pose]
            corps = list(d["corps"])[rang]
            objets = list(d["corps"][corps])
            who, var = corps.split(":")
            nom_i = "micro" if pose.startswith("chante") else re.sub(r"_\d+$", "", objets[0])            # nom de l'instrument pour le dialogue
            a = fige(x, y, g["z"], cap, par_nom[(who, int(var))], d["sexe"], pose, nom=f"Musicien_{nom_i}", activite="musicien", profil="musicien", pos=0.0)
            if a is None:
                raise RuntimeError(f"musicien sans place : {pose} à {x:.1f}, {y:.1f}")
            for o in objets:
                if attache(a, o, etiquette=f"Instrument_{k}_{o}") is None:
                    raise RuntimeError(f"instrument absent : {o} (sous-étape accessoires)")
            ajoute_objet(a, nom_i)
            compte["musiciens"] += 1
            temoins.append({"cas": "musicien", "style": f"{g['nom']}_{nom_i}", "objet": objets[0], "x": round(x, 2), "y": round(y, 2), "z": g["z"], "cap": round(cap, 1),
                            "nom": a.get_actor_label(), "sexe": d["sexe"]})
        ex, ey = g["etui"]
        s_ = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, ue_vec(ex, ey, g["z"]), unreal.Rotator(0, 0, ue_cap(g["cap"]) - 90.0))     # ouvert vers le public
        s_.static_mesh_component.set_static_mesh(charge(f"{P}/Accessoires/SM_etui"))
        s_.set_actor_label(f"Etui_{k}")
        s_.set_folder_path("Foule/Accessoires")
        n_pub = public(*ordre_pub(g), g["spectateurs"], g["r_public"], arc=g["arc"], rmin=g["r_min"])
        log("musique :", g["nom"], len(g["membres"]), "musicien(s) à", round(g["x"], 1), round(g["y"], 1), "; public :", n_pub)
    temoins += [{"cas": "groupe", "style": g["nom"], "x": g["x"], "y": g["y"], "z": g["z"], "cap": g["cap"]} for g in musique if len(g["membres"]) > 1]
    for k, v in enumerate([a for a in vie["activites"] if a["type"] == "regarder" and a.get("objet") == "chevalet"]):
        if rng_a.random() > 0.7:
            continue
        c = math.radians(v["cap"])
        dx, dy = math.cos(c), math.sin(c)
        ex, ey = v["x"] + 1.5 * dx, v["y"] + 1.5 * dy                      # le chevalet
        px, py = ex - 0.8 * dx - 0.3 * dy, ey - 0.8 * dy + 0.3 * dx        # le peintre : devant la toile, un peu de côté
        p_, sx = une_personne()
        # Un peintre de la place a vécu l'été 1996 (rumeur du verrier) : corps d'au moins 50 ans d'apparence, tiré à part pour ne pas décaler les autres tirages.
        if (age_vu(p_["personnage"]) or [0])[0] < 50:
            vieux = [q for s_ in "FM" for q in pool[s_] if (age_vu(q["personnage"]) or [0])[0] >= 50]
            if vieux:
                p_ = rng_vieux.choice(vieux)
                sx = p_["sexe"]
        anim = "peint" if EAL.does_asset_exist(f"{P}/Animations/{sx}/A_{sx}_peint") else "idle_neutral_01"
        a = fige(px, py, v["z"], v["cap"] + 12.0, p_, sx, anim, nom="Peintre", activite="regarder", profil="peintre")
        if sacs_ok and a is not None:
            attache(a, "palette", etiquette=f"Palette_{k}")
            attache(a, "pinceau", etiquette=f"Pinceau_{k}")
            ajoute_objet(a, "palette")
        compte["peintres"] += 1
        if a is not None and sum(1 for t_ in temoins if t_["cas"] == "peintre") < 2:
            temoins.append({"cas": "peintre", "x": px, "y": py, "z": v["z"], "cap": v["cap"] + 12.0, "nom": a.get_actor_label(), "sexe": sx})
        public(ex, ey, v["z"], v["cap"] + 180.0, rng_a.randint(0, 2), 3.0, arc=70.0, rmin=1.5)
    # ---- voitures et calèches sur les voies
    immobiles = trafic.garees(EXPORT_INST.parent)
    circ = Circulation(vie, trafic.regle_voies(vie["voies"]["voies"], immobiles), immobiles)
    trafic.ecrit_passages(vie, PROJET / "Data" / "trafic.json")
    circulation = trafic.Trafic()            # départs : aucun véhicule n'apparaît dans un autre, ni dans un carrefour
    circulation.passages = trafic.passages(vie)
    modules = [m for m, _ in VOITURES_MODELES] + list(CALECHES)
    copies = lit_copies(EXPORT_INST, set(modules))
    dens = vie["densites"]["rues"]
    lanes = [l for l in circ.voies.values() if l["id"] not in circ.barrees]

    def nb_voulus(cle, facteur):
        return int(sum(dens[r]["longueur"] / 100 * dens[r][cle]["jour"] for r in dens) * facteur)

    def voiture(l0, module, vitesse, arret, label):
        ids = circ.cycle(l0)
        if not ids:
            return False
        pts, zone = circ.circuit(ids)
        L = sum(math.dist(pts[i][:2], pts[(i + 1) % len(pts)][:2]) for i in range(len(pts)))
        if L > 1500:
            return False
        # le modèle passe-t-il entre les véhicules garés des rues de son circuit ? Sinon un modèle moins large, tiré avec les mêmes poids
        large = min(circ.large[i] for i in ids) - 2.0
        if module not in CALECHES and trafic.GABARITS[module][0][0][2] > large:
            etroits = [(m, w) for m, w in VOITURES_MODELES if m in copies and trafic.GABARITS[m][0][0][2] <= large]
            if not etroits:
                return False
            module = rng.choices([m for m, _ in etroits], [w for _, w in etroits])[0]
        chemin = trafic.Chemin([(100.0 * p[0], 100.0 * p[1]) for p in pts], sorted(zone))
        depart = trafic.Vehicule(len(circulation.v), chemin, trafic.GABARITS[module], vitesse * 100.0, arret, rng.uniform(0.0, chemin.L))
        if not circ.reserve(ids, CHARGE_VOIE) or not circulation.ajoute(depart):
            return False
        pts_ue = [ue_vec(*q) for q in pts]
        a = spawn_bp(cls_v, pts_ue[0], unreal.Rotator(0, 0, 0), label, "Foule/Voitures")
        pose_spline(a, pts_ue, True, zone)
        c = composant(a, "Caisse")
        c.set_static_mesh(charge(f"{JEU}/Modules/SM_{module}"))
        c.set_num_custom_data_floats(7)
        c.add_instance(unreal.Transform())
        if module in CALECHES:
            pose_mule(a)
        verre = f"{JEU}/Modules/SM_{module}__verre"         # vitres à part (export_unreal.py, separe_vitres) : dans le composant « Mule », libre pour une voiture
        if EAL.does_asset_exist(verre):
            v = composant(a, "Mule")
            v.set_static_mesh(charge(verre))
            v.set_num_custom_data_floats(7)
            v.add_instance(unreal.Transform())
        cp = rng.choice(copies[module])
        for j in range(7):                                  # tint, tint2, rnd : mêmes réglages que les voitures garées
            c.set_custom_data_value(0, j, cp[9 + j])
        a.set_editor_property("Dist", depart.D)
        a.set_editor_property("Vitesse", vitesse * 100.0)
        a.set_editor_property("TempsArret", arret)
        return True

    # les calèches d'abord : les voitures remplissent ensuite les voies jusqu'à CHARGE_VOIE
    poids_c = [circ.long(l) * dens[l["rue"]]["caleches_par_100m"]["jour"] for l in lanes]
    visees_c = max(0, int(nb_voulus("caleches_par_100m", VOITURES) * 0.3))
    essais = 0
    while compte["caleches"] < visees_c and essais < visees_c * 6 and sum(poids_c) > 0:
        essais += 1
        l0 = rng.choices(lanes, poids_c)[0]
        if voiture(l0, rng.choice(CALECHES), 2.2, rng.uniform(1.0, 2.5), f"Caleche_{compte['caleches']}"):
            compte["caleches"] += 1
    poids = [circ.long(l) * dens[l["rue"]]["voitures_par_100m"]["jour"] for l in lanes]
    visees = nb_voulus("voitures_par_100m", VOITURES)
    essais = 0
    while compte["voitures"] < visees and essais < visees * 12:
        essais += 1
        l0 = rng.choices(lanes, poids)[0]
        mod = rng.choices([m for m, _ in VOITURES_MODELES], [w if m in copies else 0 for m, w in VOITURES_MODELES])[0]      # variantes absentes sans assets/voitures
        if voiture(l0, mod, l0["vitesse_ms"] * rng.uniform(0.85, 1.0), rng.uniform(1.5, 3.5), f"Voiture_{compte['voitures']}"):
            compte["voitures"] += 1
    log("voitures :", compte["voitures"], "; calèches :", compte["caleches"], "; voies barrées par un attelage arrêté :", len(circ.barrees))
    # ---- (M7) métiers de la rue : serveurs des terrasses occupées, livreurs au diable, balayeurs du caniveau de Bourbon (metiers.py ; tirages
    # à part : le reste de la foule ne change pas). Les trajets sont contrôlés contre les objets et la garde finale les reprend.
    poses_metiers = []
    if METIERS:
        rng_m = random.Random(GRAINE + 61)
        debout = [(x_, y_) for _l, x_, y_, _z, deg_, _f in m4_figes if deg_ >= 0.3]
        ms, bilan_m = metiers.planifie(vie, net, obs, permis, debout, assis_table, interdit, rng_m)
        metiers.marges_serveurs(obs, permis, ms)
        par_genre = {"serveur": [], "livreur": [], "balayeur": []}
        for m in ms:
            par_genre[m["genre"]].append(m)
        donnees = []
        for genre, liste in par_genre.items():
            for i, m in enumerate(liste):
                who = METIERS_CORPS[genre][i % len(METIERS_CORPS[genre])]
                p = next(q for q in inv["personnages"] if q["personnage"] == who and q["variante"] == 0)
                if genre == "serveur" and EAL.does_asset_exist(f"{P}/Personnages/{who}/SKM_{who}_vtablier"):
                    p = dict(p, variante="tablier")
                if genre == "serveur":
                    d0 = m["_tables"][0]["chemin"]
                    depart, vers = m["porte"], (d0[1][0] - d0[0][0], d0[1][1] - d0[0][1])
                elif genre == "livreur":
                    depart, vers = m["_chemin"][0], (m["_chemin"][1][0] - m["_chemin"][0][0], m["_chemin"][1][1] - m["_chemin"][0][1])
                else:
                    depart, vers = m["_boucle"][0], (m["_boucle"][1][0] - m["_boucle"][0][0], m["_boucle"][1][1] - m["_boucle"][0][1])
                label = f"Metier_{genre}_{i}"
                m["acteur"] = label
                cap = math.degrees(math.atan2(vers[1], vers[0]))
                a = spawn_bp(cls_f, ue_vec(*depart), unreal.Rotator(0, 0, ue_cap(cap)), label, "Foule/Metiers")
                habille(a, p, "idle_neutral_01", rng_m, p["sexe"])
                tenue = METIERS_TENUES.get((genre, bool(p["metier"])), ())
                for nom_c, v in zip(CPD, tenue):
                    a.set_editor_property(nom_c, float(v))
                act, prof = {"serveur": ("porte", "serveur"), "livreur": ("porte", "livreur"), "balayeur": ("attente", None)}[genre]
                etiquette_dialogue(a, p, graine(p, act, depart[0], depart[1]), act, prof)
                a.set_editor_property("tags", list(a.get_editor_property("tags")) + [unreal.Name(f"vc_metier={genre}"), unreal.Name(f"vc_metier_id={len(donnees)}")])
                d = metiers.vers_ue(m)
                d.update({"id": len(donnees), "acteur": label, "personnage": who, "sexe": p["sexe"], "echelle": p["echelle"],
                          "v_marche": round(100 * p["echelle"] * clips[p["sexe"]]["marche"]["vitesse_ms"], 1),
                          "v_lente": round(100 * p["echelle"] * clips[p["sexe"]]["marche_lente"]["vitesse_ms"], 1)})
                donnees.append(d)
                poses_metiers.append(m)
                compte["metiers"] = compte.get("metiers", 0) + 1
        compte["metiers_detail"] = {g: len(v) for g, v in par_genre.items()}
        compte["metiers_bilan"] = bilan_m
        log("métiers (M7) :", compte["metiers_detail"], bilan_m)
        if os.environ.get("VC_HORS_UNREAL") != "1":
            (PROJET / "Data" / "metiers.json").write_text(json.dumps({"format": "metiers/1", "graine": GRAINE + 61, "metiers": donnees}, ensure_ascii=False, indent=1), encoding="utf-8")
    # ---- scènes de rue, galeries, public des musiciens, heures de présence (scenes.py ; tirages à part, GRAINE + 83)
    scenes_posees = []
    if SCENES:
        ctx = {"vie": vie, "net": net, "obs": obs, "permis": permis, "interdit": interdit, "routes": m4_routes, "marcheurs": marcheurs_v, "posees": posees, "musique": musique,
               "metiers": poses_metiers, "export": EXPORT_INST.parent, "city": VIE.parent / "city.json", "graine": GRAINE + 83, "clips": clips,
               "corps": {s: [{"personnage": q["personnage"], "variante": q["variante"], "echelle": q["echelle"]} for q in pool[s]] for s in "FM"}}
        if ENV.get("VC_SCENES_CACHE"):                    # essais rapides de scenes.py sans rejouer tout le placement (tools/verif_scenes.py)
            import pickle
            with open(ENV["VC_SCENES_CACHE"], "wb") as f_:
                pickle.dump({"routes": m4_routes, "marcheurs": marcheurs_v, "posees": posees, "musique": musique, "corps": ctx["corps"], "metiers": poses_metiers}, f_)
        plan_s = scenes.planifie(ctx)
        for m in plan_s["nouveaux"]:
            q = dict(par_nom[(m["personnage"], m["variante"])])
            a = spawn_bp(cls_f, ue_vec(m["x"], m["y"], m["z"]), unreal.Rotator(0, 0, ue_cap(m["cap"])), m["acteur"], "Foule/Scenes")
            habille(a, q, anim_vie(m["sexe"], m["clip"], scenes.repli(m["clip"], m["sexe"], clips)), rng_v, m["sexe"])
            etiquette_dialogue(a, q, graine(q, m["activite"], m["x"], m["y"]), m["activite"])
            acteurs_v[m["acteur"]] = a
        for lab, tags in plan_s["etiquettes"].items():
            a = acteurs_v.get(lab)
            if a is not None:
                a.set_editor_property("tags", list(a.get_editor_property("tags")) + [unreal.Name(t_) for t_ in tags])
        scenes_posees = plan_s["scenes"]
        compte["scenes"] = plan_s["bilan"]
        log("scènes :", plan_s["bilan"])
        if os.environ.get("VC_HORS_UNREAL") != "1":
            scenes.ecrit(plan_s, PROJET / "Data" / "scenes_vie.json")
    # (M4) garde finale : chaque marcheur posé (sur sa ligne) et chaque figurant, contre tous les objets solides
    restants = []
    for lab, route_, cote_ in m4_routes:
        for x_, y_, d_, ob_ in obstacles.fautes(obs, route_, cote=cote_):
            restants.append({"acteur": lab, "x": round(x_, 2), "y": round(y_, 2), "distance_m": round(d_, 2), **{k: v for k, v in ob_.decrit().items() if k not in ("x", "y")}})
    for lab, x_, y_, z_, deg_, filtre_ in m4_figes:
        d_, ob_ = obs.plus_proche(x_, y_, z_, filtre_)
        if d_ < deg_:
            restants.append({"acteur": lab, "x": round(x_, 2), "y": round(y_, 2), "distance_m": round(d_, 2), **{k: v for k, v in ob_.decrit().items() if k not in ("x", "y")}})
    for m in poses_metiers:                              # (M7) métiers : corps, plateau, diable, chariot, balai le long de leurs trajets
        restants += metiers.controle(obs, m)
    if scenes_posees:
        restants += scenes.controle(ctx, plan_s)
    m4["metiers_controles"] = len(poses_metiers)
    m4["restants"] = len(restants)
    globals()["_M4_DERNIER"] = (obs, m4_routes, restants)        # (pour l'examen hors Unreal)
    m4["marcheurs_poses"] = len(m4_routes)
    m4["figurants_poses"] = len(m4_figes)
    compte["m4"] = m4
    (EXPORT_INST.parent / "captures").mkdir(exist_ok=True)
    (EXPORT_INST.parent / "captures" / ("foule_obstacles.json" if M4 else "foule_obstacles_avant.json")).write_text(
        json.dumps({"bilan": m4, "degagement_m": obstacles.DEGAGEMENT, "objets_solides": len(obs.liste), "restants": restants, "fautifs_avant": m4_exemples},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    log("M4 : trajets et figurants contre les objets solides :", {k: v for k, v in m4.items() if k != "objets_touches_avant"})
    log("M4 : objets touchés avant correction :", m4["objets_touches_avant"])
    if restants and M4_GARDE:
        for r_ in restants[:40]:
            log("  FAUTIF", r_)
        raise TrajetsFautifs(f"{len(restants)} passants touchent encore un objet solide après correction (voir captures/foule_obstacles.json) : niveau non enregistré")
    if os.environ.get("VC_HORS_UNREAL") == "1":       # rejeu hors Unreal (tools/verif_trajets_obstacles.py) : rien à enregistrer
        return compte
    les.save_current_level()
    releve = {"zones_interdites": INTERDITS, "marcheurs": len(routes), "points_releves": 0, "marge_min_m": {}, "points_dans_une_zone": 0}
    for i, (zx, zy, zr) in enumerate(INTERDITS):
        pire = 1e9
        for route in routes:
            for a_, b_ in zip(route, route[1:] + route[:1]):
                n_ = max(1, int(math.dist(a_[:2], b_[:2]) / 0.25))
                for j in range(n_):
                    d_ = math.hypot(a_[0] + (b_[0] - a_[0]) * j / n_ - zx, a_[1] + (b_[1] - a_[1]) * j / n_ - zy) - zr
                    pire = min(pire, d_)
                    if i == 0:
                        releve["points_releves"] += 1
                    if d_ < 0:
                        releve["points_dans_une_zone"] += 1
        releve["marge_min_m"][f"zone_{i}"] = round(pire, 2)
    (EXPORT_INST.parent / "captures").mkdir(exist_ok=True)
    (EXPORT_INST.parent / "captures" / "foule_releve_zones.json").write_text(json.dumps(releve, ensure_ascii=False, indent=1), encoding="utf-8")
    log("relevé des zones interdites :", releve)
    (EXPORT_INST.parent / "foule_temoins.json").write_text(json.dumps(temoins, ensure_ascii=False, indent=1), encoding="utf-8")
    (EXPORT_INST.parent / "foule_tetes.json").write_text(json.dumps(TETES_POSEES, ensure_ascii=False), encoding="utf-8")
    log("niveau enregistré ;", compte, "; témoins :", len(temoins))
    return compte


def main():
    log("étapes :", SOUS)
    if "assets" in SOUS:
        etape_assets()
    if "poses" in SOUS:
        etape_poses()
    if "accessoires" in SOUS:
        etape_accessoires()
    if "agents" in SOUS:
        etape_agents()
    if "mules" in SOUS:
        etape_mules()
    if "bachees" in SOUS:
        etape_bachees()
    if "placer" in SOUS:
        etape_placer()
    log("terminé")


if __name__ == "__main__":
    main()
