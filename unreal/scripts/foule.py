"""La ville qui vit : passants Rocketbox animés, voitures, figurants assis ou debout (voir docs/UNREAL.md, « Passants et circulation »).

Étape « foule » de importer.py ; peut aussi se lancer seule (sans interface) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/foule.py -nullrhi -unattended -nosplash -stdout

Trois sous-étapes (variable VC_FOULE, séparées par des virgules, défaut : toutes) :
    assets   importe dans /Game/Passants les squelettes, personnages (SKM_<nom>_v<q>), animations (A_<F|M>_<clip>), textures et matériaux ;
    agents   crée les Blueprints /Game/Foule/BP_Passant et BP_Voiture (suivent un chemin, s'arrêtent devant le promeneur) ;
    mules    ajoute à BP_Voiture un composant « Mule » (s'il manque) et pose la mule devant chaque calèche déjà placée (sans rien reconstruire) ;
    placer   retire du niveau les mannequins figés de l'export, y place les passants, les figurants et les voitures d'après vie.json
             (acteurs ordinaires du monde partitionné : ils sont chargés avec la case où ils se trouvent, rien d'autre à faire).
Réglages par variables d'environnement :
    VC_PASSANTS    dossier de l'export des passants (défaut : out/vieux_carre/passants)    VC_VIE  vie.json (défaut : out/vieux_carre/vie.json)
    VC_DENSITE     multiplicateur du nombre de passants qui marchent (défaut 0.3)         VC_VOITURES  multiplicateur des voitures (défaut 1)
    VC_FIGURANTS   multiplicateur des figurants assis ou debout (défaut 1)                VC_LIMITE   n'importer que les N premiers personnages (essais)
    VC_FORCE       1 : réimporter ce qui existe                                           VC_GRAINE   graine du tirage (défaut 7)
Tout est rejouable : les acteurs de la foule (dossier « Foule » du niveau) sont supprimés puis recréés.
"""
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
PASS = Path(ENV.get("VC_PASSANTS") or RACINE / "out" / "vieux_carre" / "passants")
VIE = Path(ENV.get("VC_VIE") or RACINE / "out" / "vieux_carre" / "vie.json")
SOUS = [e for e in (ENV.get("VC_FOULE") or "assets,agents,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
AGENTS = [e for e in (ENV.get("VC_AGENTS") or "").split(",") if e]     # n'agir que sur ces Blueprints de la sous-étape agents (ex. BP_Voiture) ; vide : tous
FORCE_ANIM = FORCE or ENV.get("VC_FORCE_ANIM") == "1"          # ne refait que les animations
LIMITE = int(ENV.get("VC_LIMITE") or 0)
DENSITE = float(ENV.get("VC_DENSITE") or 0.3)
VOITURES = float(ENV.get("VC_VOITURES") or 0.5)
FIGURANTS = float(ENV.get("VC_FIGURANTS") or 1.0)
GRAINE = int(ENV.get("VC_GRAINE") or 7)
EXPORT_INST = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal") / "instances.bin"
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
    unreal.log("[foule] " + " ".join(str(x) for x in a))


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
    if EAL.does_asset_exist(f"{chemin}/{nom}") and not FORCE:
        return unreal.load_asset(f"{chemin}/{nom}")
    sk = squelette(sexe)
    ui = options_personnage(sk)
    t = tache(PASS / p["fichier"], chemin, nom, ui, unreal.FbxFactory())
    AT.import_asset_tasks([t])
    mesh = next((o for o in t.get_objects() if isinstance(o, unreal.SkeletalMesh)), None)
    if mesh is None:
        log("ÉCHEC import", p["fichier"])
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


def maitre_passant(nom, masque=False, uni=False):
    """Matériau maître : texture de couleur (et relief) ; la tenue est reteinte d'après la couleur de sommet `zone`
    (R haut, G bas, B luminosité du tissu), la peau d'après `Teint`, comme blender/people.py (dye, tone)."""
    chemin = f"{P}/Materiaux"
    if EAL.does_asset_exist(f"{chemin}/{nom}"):
        if not FORCE:
            return unreal.load_asset(f"{chemin}/{nom}")
        EAL.delete_asset(f"{chemin}/{nom}")
    m = AT.create_asset(nom, chemin, unreal.Material, unreal.MaterialFactoryNew())
    L = MEL

    def n(cls, x, y):
        return L.create_material_expression(m, cls, x, y)

    def sp(nom_, val, y):
        e = n(unreal.MaterialExpressionScalarParameter, -900, y)
        e.set_editor_property("parameter_name", nom_)
        e.set_editor_property("default_value", val)
        return e

    def vp(nom_, val, y):
        e = n(unreal.MaterialExpressionVectorParameter, -900, y)
        e.set_editor_property("parameter_name", nom_)
        e.set_editor_property("default_value", unreal.LinearColor(*val))
        return e

    def tp(nom_, defaut, y, normal=False):
        e = n(unreal.MaterialExpressionTextureSampleParameter2D, -900, y)
        e.set_editor_property("parameter_name", nom_)
        e.set_editor_property("texture", unreal.load_asset(defaut))
        if normal:
            e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        return e
    if uni:
        coul = vp("Couleur", (.5, .5, .5, 1), 0)
        L.connect_material_property(coul, "", unreal.MaterialProperty.MP_BASE_COLOR)
    else:
        tex = tp("Couleur", "/Engine/EngineResources/WhiteSquareTexture", 0)
        rel = tp("Relief", "/Engine/EngineMaterials/DefaultNormal", 300, normal=True)
        L.connect_material_property(rel, "", unreal.MaterialProperty.MP_NORMAL)
        if masque:
            L.connect_material_property(tex, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
            L.connect_material_property(tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
            m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            m.set_editor_property("two_sided", True)
        else:
            cu = n(unreal.MaterialExpressionCustom, -500, 0)
            cu.set_editor_property("description", "Tenue et teint")
            cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            entrees = []
            for nom_ in ("Base", "Zone", "Haut", "Bas", "Teint"):
                ci = unreal.CustomInput()
                ci.set_editor_property("input_name", nom_)
                entrees.append(ci)
            cu.set_editor_property("inputs", entrees)
            cu.set_editor_property("code", HLSL_TENUE)
            vc = n(unreal.MaterialExpressionVertexColor, -900, 600)
            haut = vp("Haut", (1, 1, 1, 1), 700)
            bas = vp("Bas", (1, 1, 1, 1), 800)
            teint = vp("Teint", (1, 1, 1, 1), 900)
            L.connect_material_expressions(tex, "RGB", cu, "Base")
            L.connect_material_expressions(vc, "RGB", cu, "Zone")
            L.connect_material_expressions(haut, "", cu, "Haut")
            L.connect_material_expressions(bas, "", cu, "Bas")
            L.connect_material_expressions(teint, "", cu, "Teint")
            L.connect_material_property(cu, "", unreal.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(sp("Rugosite", .72, 1000), "", unreal.MaterialProperty.MP_ROUGHNESS)
    try:
        L.recompile_material(m)
    except RuntimeError as e:                                     # -nullrhi : compilé au premier démarrage avec carte graphique
        log("matériau non compilé (", str(e)[:60], ")")
    EAL.save_loaded_asset(m)
    return m


HLSL_TENUE = """
float3 c = Base;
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
float peau = ((h < 0.095) || (h > 0.985) ? 1.0 : 0.0) * (sat > 0.3 ? 1.0 : 0.0);
float tissu = 1.0 - peau;
float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
float pli = clamp(lum / max(Zone.b, 0.02), 0.0, 2.2);
float3 col = c;
float fh = Zone.r * tissu * (Haut.r > 0.995 ? 0.0 : 1.0);
col = lerp(col, Haut * pli, saturate(fh));
float fb = Zone.g * tissu * (Bas.r > 0.995 ? 0.0 : 1.0);
col = lerp(col, Bas * pli, saturate(fb));
// teint de la peau : seule la peau orangée est modifiée
float m = (1.0 - smoothstep(0.095, 0.125, rouge)) * smoothstep(0.14, 0.3, sat) * smoothstep(-0.06, -0.03, rouge);
col = lerp(col, col * Teint, saturate(m));
return col;
"""


def instance(nom, maitre, params, textures=None):
    chemin = f"{P}/Materiaux/{nom}"
    if EAL.does_asset_exist(chemin):
        if not FORCE:
            return unreal.load_asset(chemin)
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
        mi = instance("MI_" + slot, maitres["cheveux"] if partie == "opacity" else maitres["peau"], {}, tx)
        res[slot] = mi
    return res


def affecte(mesh, par_slot, maitres):
    """Matériaux des emplacements : textures du personnage ; accessoires fondus dans le maillage : M_acc_<ancien>_<hex> (couleur sRGB 8 bits dans le nom)."""
    sm = list(mesh.get_editor_property("materials"))
    for st in sm:
        nom = str(st.get_editor_property("material_slot_name"))
        mi = par_slot.get(nom)
        if mi is None:
            m = re.match(r"M_acc_.*_([0-9a-f]{6})$", nom)
            if m:                                           # accessoire : couleur unie
                h = m.group(1)
                c = [(int(h[k:k + 2], 16) / 255.0) ** 2.2 for k in (0, 2, 4)]
                mi = instance("MI_" + nom, maitres["uni"], {"Couleur": tuple(c), "Rugosite": .15 if "glass" in nom else .6})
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
        affecte(mesh, textures_faites[who], maitres)
        EAL.save_loaded_asset(mesh)
        n += 1
        if n % 10 == 0:
            log(f"  personnages : {n}/{len(liste)}")
            unreal.SystemLibrary.collect_garbage()
    log("personnages importés :", n)
    EAL.save_directory(P, only_if_is_dirty=True, recursive=True)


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


HAUTEUR_SABOTS = 5.0      # cm : la chaussée est à 5 cm au-dessus du z de la voie (mesuré avec jeu_mule.py, prises pattes_dz*) ; la mule est posée dessus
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
        for v in ("Dist", "Vitesse"):
            variable(bp, v)
        graphe_suiveur(bp, False, 90.0, 90.0)
        L.compile_blueprint(bp)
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
                                                          "box_extent": unreal.Vector(230, 105, 80), "hidden_in_game": True, "_profil": "BlockAllDynamic"})]
        ajoute_composants(bp, defs)
        for v in ("Dist", "Vitesse", "Attente", "TempsArret", "Marche"):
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
            types[e["a"]].add(e["type"])
            types[e["b"]].add(e["type"])
        self.z = {}
        for i, (x, y, z) in enumerate(self.N):
            t = types[i]
            self.z[i] = 0.0 if "rue_pietonne" in t and not (t & {"trottoir", "passage", "allee", "grille", "berge", "escalier", "rampe"}) else z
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


def pose_spline(actor, pts_ue, ferme=True, scales=None):
    """Donne à la spline `Chemin` de l'acteur les points (Vector Unreal, repère du monde), en segments droits."""
    sp = actor.get_component_by_class(unreal.SplineComponent)
    sp.set_spline_points(pts_ue, unreal.SplineCoordinateSpace.WORLD, False)
    for i in range(len(pts_ue)):
        sp.set_spline_point_type(i, unreal.SplinePointType.LINEAR, False)
    for i, sc in (scales or {}).items():
        sp.set_scale_at_spline_point(i, unreal.Vector(sc, 1.0, 1.0), False)
    sp.set_closed_loop(ferme, False)
    sp.update_spline()
    # sans ce drapeau, la spline héritée du Blueprint revient à ses deux points par défaut (200 cm) à la reconstruction de l'acteur
    sp.set_editor_property("spline_has_been_edited", True)
    return sp


# ------------------------------------------------------------------ voitures : circuits sur les voies
class Circulation:
    def __init__(self, vie):
        V = vie["voies"]
        self.voies = {l["id"]: l for l in V["voies"]}
        self.noeuds = {n["id"]: n for n in V["noeuds"]}
        self.cache = {}

    def long(self, l):
        return math.dist(*l["pts"])

    def cycle(self, l0):
        """Plus court circuit passant par la voie l0 (sans demi-tour), liste d'identifiants de voies, ou None."""
        import heapq
        if l0["id"] in self.cache:
            return self.cache[l0["id"]]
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
            nx = self.voies[ids[(k + 1) % n]]
            c, d = nx["pts"][0], nx["pts"][-1]
            L2 = math.dist(c, d) or 1.0
            u2 = ((d[0] - c[0]) / L2, (d[1] - c[1]) / L2)
            r1, r2 = min(r, 0.3 * L), min(r, 0.3 * L2)
            # zone d'arrêt : ligne d'arrêt juste avant l'arrondi
            s0 = L - r1 - arret - 0.6
            for dist_, flag in ((s0, 0.0), (s0 + 0.3, 1.0), (s0 + 0.3 + 1.6, 1.0), (s0 + 0.3 + 1.6 + 0.3, 0.0)):
                pts.append((a[0] + u[0] * dist_, a[1] + u[1] * dist_, 0.0))
                if flag:
                    zone[len(pts) - 1] = flag
            # arrondi entre la fin de la voie i et le début de la suivante (courbe quadratique)
            p0 = (b[0] - u[0] * r1, b[1] - u[1] * r1)
            p2 = (c[0] + u2[0] * r2, c[1] + u2[1] * r2)
            # contrôle : intersection des deux droites (ou milieu si parallèles)
            den = u[0] * u2[1] - u[1] * u2[0]
            if abs(den) > 1e-3:
                tt = ((c[0] - b[0]) * u2[1] - (c[1] - b[1]) * u2[0]) / den
                ctl = (b[0] + u[0] * tt, b[1] + u[1] * tt)
            else:
                ctl = ((p0[0] + p2[0]) / 2, (p0[1] + p2[1]) / 2)
            for j in range(0, 7):
                t = j / 6.0
                pts.append(((1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * ctl[0] + t * t * p2[0],
                            (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * ctl[1] + t * t * p2[1], 0.0))
        return pts, zone


# ------------------------------------------------------------------ placement dans le niveau
CLIPS_MARCHE = [("marche", .40), ("flanerie", .18), ("marche_lente", .10), ("walk_neutral_02", .12), ("walk_cool_01", .12), ("walk_fast_01", .08)]
CLIPS_SEUL = [("idle_neutral_01", 3), ("idle_neutral_02", 2), ("idle_waiting_01", 3), ("telephone", 2.5), ("idle_look_around_02", 1.5),
              ("attente", 1.5), ("cell_phone_talk_01", 1.2), ("hold_bag_idle_01", 1.0), ("drink_idle", 1.0)]
CLIPS_PARLE = [("discussion", 2), ("discussion_detendue", 2), ("gestic_talk_neutral_02", 1.5), ("gestic_talk_relaxed_02", 1.5)]
CLIPS_CHAISE = [("assis", 2), ("sit_chair_idle_neutral_01", 2)]
CLIPS_TABLE = [("sit_table_idle_neutral_01", 2), ("sit_table_idle_relaxed_01", 2)]
VOITURES_MODELES = [("car_sedan", 261), ("car_suv", 411), ("car_pickup", 218), ("car_van", 108), ("car_compact", 96), ("car_taxi", 34), ("car", 27)]
CALECHES = ("caleche_bleue", "caleche_rouge", "caleche_verte")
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


def habille(a, p, clip, rng, sexe, vitesse=None):
    """Donne le personnage `p` (entrée de passants.json), son échelle et son mouvement au composant Mesh de l'acteur."""
    m = composant(a, "Mesh")
    mesh = charge(f"{P}/Personnages/{p['personnage']}/SKM_{p['personnage']}_v{p['variante']}")
    anim = charge(f"{P}/Animations/{sexe}/A_{sexe}_{clip}")
    m.set_skeletal_mesh_asset(mesh)
    e = p["echelle"]
    m.set_relative_scale3d(unreal.Vector(e, e, e))
    m.override_animation_data(anim, True, True, rng.uniform(0.0, anim.get_editor_property("sequence_length")), 1.0)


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
    clips = {s: inv["clips"][s] for s in "FM"}
    par_nom = {(p["personnage"], p["variante"]): p for p in inv["personnages"]}
    cls_p = charge(f"{F}/BP_Passant").generated_class()
    cls_f = charge(f"{F}/BP_Figurant").generated_class()
    cls_v = charge(f"{F}/BP_Voiture").generated_class()
    net = Pietons(vie)
    compte = {"marcheurs": 0, "debout": 0, "assis": 0, "voitures": 0, "caleches": 0, "roles": 0}

    def une_personne(sexe=None, nom=None):
        if nom:
            ps = [p for p in inv["personnages"] if p["personnage"] == nom]
            p = rng.choice(ps)
            return p, p["sexe"]
        sexe = sexe or rng.choice("FFMM")
        return rng.choice(pool[sexe]), sexe

    def marcheur(x, y, cap, nom=None, clip=None, longueur=None, k_t=None):
        pr = k_t or net.proche(x, y, 5.0)
        if not pr:
            return False
        k, t, _ = pr
        p, sexe = une_personne(nom=nom)
        clip = clip or tire(rng, CLIPS_MARCHE, sexe, clips)
        pts = net.marche(rng, k, t, cap, longueur or rng.uniform(40, 110))
        w = rng.uniform(0.25, 0.5) * min(net.largeur(k), 3.0)
        route = route_aller_retour(pts, w)
        if not route or sum(math.dist(a[:2], b[:2]) for a, b in zip(route, route[1:])) < 30.0:
            return False                                    # chemin trop court (impasse) : pas de passant
        route = adoucit(route)
        pts_ue = [ue_vec(*q) for q in route]
        a0 = pts_ue[0]
        a = spawn_bp(cls_p, a0, unreal.Rotator(0, 0, 0), f"Passant_{compte['marcheurs']}", "Foule/Marcheurs")
        pose_spline(a, pts_ue, True)
        habille(a, p, clip, rng, sexe)
        L = a.get_component_by_class(unreal.SplineComponent).get_spline_length()
        a.set_editor_property("Dist", rng.uniform(0.0, L))
        a.set_editor_property("Vitesse", clips[sexe][clip]["vitesse_ms"] * 100.0 * p["echelle"])
        compte["marcheurs"] += 1
        return True

    def fige(x, y, z, cap, p, sexe, clip, assis=False, nom="Fige"):
        a = spawn_bp(cls_f, ue_vec(x, y, z), unreal.Rotator(0, 0, ue_cap(cap)), f"{nom}_{compte['debout'] + compte['assis']}", "Foule/Figes")
        habille(a, p, clip, rng, sexe)
        if assis:
            composant(a, "Capsule").set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)

    # ---- passants qui marchent : un figurant « marche » de la scène sur DENSITE, qui part dans son sens
    fig = vie["figurants_initiaux"]
    marche = [f for f in fig if f["etat"] == "marche"]
    rng.shuffle(marche)
    voulus = int(len(marche) * DENSITE)
    for f in marche:
        if compte["marcheurs"] >= voulus:
            break
        marcheur(f["x"], f["y"], f["cap"])
    log("passants qui marchent :", compte["marcheurs"], "sur", len(marche), "figurants de marche")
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
            fige(q["x"], q["y"], q["z"], cap, p, sexe, clip)
            compte["debout"] += 1
    # ---- assis : à table si une table est proche
    chaises = [a for a in vie["activites"] if a["type"] == "chaise"]
    ass = [f for f in fig if f["etat"] == "assis"]
    rng.shuffle(ass)
    for f in ass[:int(len(ass) * FIGURANTS)]:
        table = any(math.hypot(c["x"] - f["x"], c["y"] - f["y"]) < 0.6 and c.get("table") for c in chaises)
        p, sexe = une_personne()
        fige(f["x"], f["y"], f["z"], f["cap"], p, sexe, tire(rng, CLIPS_TABLE if table else CLIPS_CHAISE, sexe, clips), assis=True)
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
    # ---- voitures et calèches sur les voies
    circ = Circulation(vie)
    modules = [m for m, _ in VOITURES_MODELES] + list(CALECHES)
    copies = lit_copies(EXPORT_INST, set(modules))
    dens = vie["densites"]["rues"]
    lanes = [l for l in vie["voies"]["voies"]]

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
        pts_ue = [ue_vec(*q) for q in pts]
        a = spawn_bp(cls_v, pts_ue[0], unreal.Rotator(0, 0, 0), label, "Foule/Voitures")
        pose_spline(a, pts_ue, True, zone)
        c = composant(a, "Caisse")
        c.set_static_mesh(charge(f"{JEU}/Modules/SM_{module}"))
        c.set_num_custom_data_floats(7)
        c.add_instance(unreal.Transform())
        if module in CALECHES:
            pose_mule(a)
        cp = rng.choice(copies[module])
        for j in range(7):                                  # tint, tint2, rnd : mêmes réglages que les voitures garées
            c.set_custom_data_value(0, j, cp[9 + j])
        a.set_editor_property("Dist", rng.uniform(0.0, a.get_component_by_class(unreal.SplineComponent).get_spline_length()))
        a.set_editor_property("Vitesse", vitesse * 100.0)
        a.set_editor_property("TempsArret", arret)
        return True

    poids = [circ.long(l) * dens[l["rue"]]["voitures_par_100m"]["jour"] for l in lanes]
    visees = nb_voulus("voitures_par_100m", VOITURES)
    essais = 0
    while compte["voitures"] < visees and essais < visees * 6:
        essais += 1
        l0 = rng.choices(lanes, poids)[0]
        mod = rng.choices([m for m, _ in VOITURES_MODELES], [w for _, w in VOITURES_MODELES])[0]
        if voiture(l0, mod, l0["vitesse_ms"] * rng.uniform(0.85, 1.0), rng.uniform(1.5, 3.5), f"Voiture_{compte['voitures']}"):
            compte["voitures"] += 1
    poids_c = [circ.long(l) * dens[l["rue"]]["caleches_par_100m"]["jour"] for l in lanes]
    visees_c = max(0, int(nb_voulus("caleches_par_100m", VOITURES) * 0.3))
    essais = 0
    while compte["caleches"] < visees_c and essais < visees_c * 6 and sum(poids_c) > 0:
        essais += 1
        l0 = rng.choices(lanes, poids_c)[0]
        if voiture(l0, rng.choice(CALECHES), 2.2, rng.uniform(1.0, 2.5), f"Caleche_{compte['caleches']}"):
            compte["caleches"] += 1
    log("voitures :", compte["voitures"], "; calèches :", compte["caleches"])
    les.save_current_level()
    log("niveau enregistré ;", compte)
    return compte


def main():
    log("étapes :", SOUS)
    if "assets" in SOUS:
        etape_assets()
    if "agents" in SOUS:
        etape_agents()
    if "mules" in SOUS:
        etape_mules()
    if "placer" in SOUS:
        etape_placer()
    log("terminé")


if __name__ == "__main__":
    main()
