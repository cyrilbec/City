"""Import dans Unreal de l'export Blender (blender/export_unreal.py) : maillages, matériaux provisoires, niveau.

Lancé sans interface (voir docs/UNREAL.md) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript
        -script=E:/Cities/CityGame/unreal/scripts/importer.py -nullrhi -unattended -nosplash -stdout

Réglages par variables d'environnement (aucun argument n'est transmis à -script) :
    VC_EXPORT   dossier de l'export Blender          (défaut : out/vieux_carre/unreal)
    VC_ETAPES   étapes à jouer, séparées par des virgules : materiaux, meshes, reaffecter, niveau, lumiere, balade, foule, oiseaux, tissus, collisions, fontaine, interieur, interieur_nap, portes (défaut : materiaux,meshes,niveau,balade,gestes,foule,oiseaux,animaux,tissus,collisions,fontaine,interieur,interieur_nap,portes)
    VC_FORCE    1 : réimporter même ce qui existe déjà (défaut : on saute les maillages déjà importés)
    VC_LOT      taille des lots d'import FBX (défaut 40)
    VC_LIMITE   n'importer que les N premiers modules (essais)
    VC_SEULEMENT  expression régulière : n'importer que les modules ou maillages dont le nom lui correspond (avec VC_FORCE=1 : réimport ciblé)
    VC_CASE, VC_PORTEE, VC_HLOD_CASE, VC_HLOD_PORTEE   grille World Partition et HLOD, en cm (défauts : 12800, 38400, 51200, 600000)
    VC_PLAN     plan JSON écrit par tools/etat_unreal.py (generate.py --unreal le fait) : MODE INCRÉMENTAL. Seules les étapes du plan sont jouées ;
                les maillages dont l'empreinte a changé sont réimportés, seules les cases modifiées du niveau sont refaites, et l'état
                (unreal/VieuxCarre/Data/etat_import.json) est mis à jour au fur et à mesure. Sans plan : comportement historique ci-dessous.
    VC_ETAPE_VERIFIER  avec l'étape `verifier` : compare les acteurs du niveau à ce que l'état annonce (contrôle avant `etat_unreal.py init`)

Tout est rejouable : les assets sont remplacés, le niveau est recréé. Les noms des assets :
    /Game/Ville/Modules/SM_<module>         un maillage par module fin
    /Game/Ville/Meshes/SM_<maillage>        un maillage par maillage unique (sol, îlots, monuments, fils)
    /Game/Ville/Materiaux/M_Provisoire*     matériaux maîtres provisoires
    /Game/Ville/Materiaux/MI_<matériau>     une instance par matériau Blender
    /Game/Ville/L_VieuxCarre                le niveau
    /Game/Ville/BP_Modules                  acteur portant un composant d'instances (un acteur par module dans le niveau)
    /Game/Ville/BP_Promeneur, BP_ModeBalade personnage à hauteur d'homme et mode de jeu
La correspondance nom Blender -> instance de matériau est écrite dans unreal/VieuxCarre/Data/correspondance_materiaux.json :
c'est le fichier à reprendre pour brancher les vrais matériaux (étape `materiaux` puis `meshes` ou `reaffecter`).
"""
import importlib
import json
import math
import os
import re
import struct
import sys
import time
from array import array
from pathlib import Path

import unreal

T0 = time.time()
ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())                     # .../unreal/VieuxCarre/
RACINE = PROJET.parent.parent                                 # E:/Cities/CityGame
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
ETAPES = [e for e in (ENV.get("VC_ETAPES") or "materiaux,meshes,niveau,balade,gestes,foule,oiseaux,animaux,tissus,ambiance,collisions,fontaine,interieur,interieur_nap,portes,sons").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
LOT = int(ENV.get("VC_LOT") or 40)
LIMITE = int(ENV.get("VC_LIMITE") or 0)
SEULEMENT = ENV.get("VC_SEULEMENT") or ""
CORRESP = PROJET / "Data" / "correspondance_materiaux.json"
JEU = "/Game/Ville"
# modules à collision (poteaux de galerie, colonnes, bornes, arbres, mobilier) ; les autres copies n'en ont pas (280 000 corps seraient trop lourds)
AVEC_COLLISION = re.compile(r"^(post|column|gate_post|bollard|hydrant|street_lantern|gas_lamp|tree|oak|bench|fence|low_fence|rail)")
# autres modules solides (tables, chaises, voitures, bacs, palmiers... : forme simple écrite sur le maillage) : voir collisions.py ; AVEC_COLLISION garde sa collision complexe
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import collisions
# décor lointain (faubourgs, `blender/alentours.py`) : ses copies sont posées en mobilité « statique », sinon les HLOD l'ignorent (UStaticMeshComponent::IsHLODRelevant
# refuse les composants mobiles) ; tools/etat_unreal.py (SALE_POSE) ajoute une version de pose à l'empreinte de leurs cases
STATIQUE_HLOD = re.compile(r"^loin_")
# coin sud-est des faubourgs (x >= 1536 m, y <= -1024 m, repère Blender : la case de 512 m X3_Y2 de la couche HLOD « Merged ») : 15 maisons et le sol, trop peu pour
# l'approximation de maillage, qui plante (« DestImage.IsImageInfoValid() » dans MeshMergeUtilities, 20/12) ; ces maisons restent hors HLOD (enable_auto_lod_generation faux)
HLOD_SANS_LOIN = lambda ci, cj: ci >= 12 and cj <= -9
# figurants figés de l'export (modules marche_<n>_<q>, debout_..., assis_...) : l'étape foule les remplace par des personnages animés ; VC_GARDER_FIGES=1 les garde
FIGE = re.compile(r"^(marche|debout|assis)_\d+_\d+$")
# World Partition : cases de la grille de streaming (cm) et distance de chargement ; HLOD (vue lointaine) : cases et distance
CASE_CM = float(ENV.get("VC_CASE") or 12800)           # 128 m, comme les cases de l'export
PORTEE_CM = float(ENV.get("VC_PORTEE") or 38400)       # 384 m autour du promeneur
HLOD_CASE_CM = float(ENV.get("VC_HLOD_CASE") or 51200)
HLOD_PORTEE_CM = float(ENV.get("VC_HLOD_PORTEE") or 600000)   # 6 km : toute la ville vue d'en haut

AT = unreal.AssetToolsHelpers.get_asset_tools()
EAL = unreal.EditorAssetLibrary
MEL = unreal.MaterialEditingLibrary


def log(*a):
    print(f"[importer {time.time() - T0:7.1f}s]", *a, flush=True)
    unreal.log("[importer] " + " ".join(str(x) for x in a))


# ------------------------------------------------------------------ repères

def ue_vec(x, y, z):
    """Mètres Blender -> centimètres Unreal : X = 100 x, Y = -100 y, Z = 100 z."""
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def ue_lacet(rad):
    """Lacet Blender (rad, anti-horaire vu de dessus) -> lacet Unreal (degrés) : l'axe Y est inversé."""
    return -math.degrees(rad)


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ état « déjà importé » (voir tools/etat_unreal.py)

ETAT_CHEMIN = PROJET / "Data" / "etat_import.json"
PLAN = lit_json(ENV["VC_PLAN"]) if ENV.get("VC_PLAN") else None


def etat_lit():
    if ETAT_CHEMIN.exists():
        return lit_json(ETAT_CHEMIN)
    return {"version": 1, "maillages": {"Modules": {}, "Meshes": {}}, "cases": {}, "uniques": [], "materiaux": None, "etapes": {}, "hlod_a_refaire": False}


def etat_ecrit(e):
    ETAT_CHEMIN.parent.mkdir(parents=True, exist_ok=True)
    tmp = ETAT_CHEMIN.with_name(ETAT_CHEMIN.name + ".tmp")
    tmp.write_text(json.dumps(e, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    os.replace(tmp, ETAT_CHEMIN)


# ------------------------------------------------------------------ matériaux

def etape_materiaux(man):
    """Textures, matériaux maîtres (M_Surface, M_BoisPeint, M_Plaque, M_Vegetal, M_Verre, M_Vitrine, M_Emissif), instances MI_<matériau>
    et fichier de correspondance : tout est dans materiaux_ue.py (graphes décrits en Python)."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import importlib
    import graphe_mat
    import materiaux_ue
    importlib.reload(graphe_mat)
    importlib.reload(materiaux_ue)
    avant = CORRESP.read_bytes() if CORRESP.exists() else b""
    materiaux_ue.etape_materiaux(man, CORRESP, FORCE)
    if PLAN:
        e = etat_lit()
        e["materiaux"] = PLAN["cibles"]["materiaux"]
        etat_ecrit(e)
        if (CORRESP.read_bytes() if CORRESP.exists() else b"") != avant:
            return True                                      # la correspondance emplacement -> instance a changé : réaffecter les maillages
    return False


# ------------------------------------------------------------------ maillages

def options_fbx():
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_as_skeletal", False)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    regle_import_statique(ui.static_mesh_import_data)
    return ui


def regle_import_statique(sm):
    sm.set_editor_property("build_nanite", True)
    sm.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    sm.set_editor_property("generate_lightmap_u_vs", False)
    sm.set_editor_property("auto_generate_collision", False)
    sm.set_editor_property("combine_meshes", True)
    sm.set_editor_property("convert_scene", True)
    sm.set_editor_property("convert_scene_unit", True)
    sm.set_editor_property("force_front_x_axis", False)
    sm.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sm.set_editor_property("remove_degenerates", True)
    sm.set_editor_property("build_reversed_index_buffer", False)
    sm.set_editor_property("import_uniform_scale", 1.0)


def import_fbx_propre(chemin):
    """Avant de réimporter un maillage en place (V12) : lui remet des options d'import FBX « couleurs de sommet : Replace ».
    Sur un asset existant, Unreal 5.9 ne lit pas `AssetImportTask.options` mais les options mémorisées dans l'asset (`asset_import_data`) :
    le premier réimport passe par Interchange (qui convertit ces options, couleurs lues) et laisse un `InterchangeAssetImportData` ; les suivants
    n'y trouvent pas d'options FBX, en recréent par défaut (couleurs : Ignore, celles du fichier ne sont plus lues, les anciennes restent) et les
    mémorisent. Rend vrai si l'asset a été corrigé."""
    mesh = unreal.load_asset(chemin)
    if mesh is None:
        return False
    ai = mesh.get_editor_property("asset_import_data")
    if isinstance(ai, unreal.FbxStaticMeshImportData) and ai.get_editor_property("vertex_color_import_option") == unreal.VertexColorImportOption.REPLACE:
        return False
    neuf = unreal.new_object(unreal.FbxStaticMeshImportData, outer=mesh)
    regle_import_statique(neuf)
    for i, fichier in enumerate(ai.extract_filenames() if ai else []):   # le fichier source : sans lui le réimport attend qu'on lui désigne un fichier
        neuf.scripted_add_filename(fichier, i, "")
    mesh.set_editor_property("asset_import_data", neuf)
    return True


def norm(s):
    return "".join(ch for ch in str(s).lower() if ch.isalnum())


def libere_emplacements(mesh):
    """Un réimport garde les anciens emplacements de matériau, même sans triangle : une vitre translucide oubliée là suffit à priver tout le maillage de Nanite
    (devantures, 22/12). L'emplacement inutile reçoit la matière du premier emplacement utile."""
    S = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.get_default_object(unreal.StaticMeshEditorSubsystem)      # None en ligne de commande
    utiles = {S.get_lod_material_slot(mesh, 0, k) for k in range(mesh.get_num_sections(0))}
    morts = [i for i in range(len(mesh.get_editor_property("static_materials"))) if i not in utiles]
    if utiles and morts:
        mi = mesh.get_material(min(utiles))
        for i in morts:
            mesh.set_material(i, mi)
    return morts


def affecte_materiaux(mesh, corr, par_slot):
    """Remplace les matériaux par défaut par les instances de la correspondance, d'après le nom de l'emplacement."""
    sm = mesh.get_editor_property("static_materials")
    manque = []
    for i, st in enumerate(sm):
        slot = str(st.material_slot_name)
        nom = par_slot.get(slot) or par_slot.get(norm(slot))
        if not nom:
            manque.append(slot)
            continue
        asset = corr[nom]["asset"]
        mi = unreal.load_asset(asset)
        if mi:
            mesh.set_material(i, mi)
        else:
            manque.append(slot)
    libere_emplacements(mesh)
    try:                                                      # drapeaux, stores, parasols... : instances de M_Tissu (mouvement au vent), voir tissus.py
        import tissus
        tissus.applique(mesh)
    except Exception as e:
        log("tissus :", str(e)[:100])
    return manque


# grands arbres : le repli de Nanite (lancer de rayons, reflets) gardait leurs millions de feuilles, 350 Mo de mémoire graphique à deux (22/12)
REPLI_ARBRES = {"SM_oak": .2, "SM_tree_small": .2}


def reglages_maillage(mesh, collision, precision=None, nanite=True):
    """Nanite pour tous. Maillages à collision (sol, îlots, monuments) : le maillage de repli de Nanite sert de collision complexe,
    on le garde donc à 100 % des triangles (sinon le sol de 19 000 triangles tombe à 250)."""
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", nanite)                 # vitres à part (`__verre`, export_unreal.py) : translucides, donc sans Nanite et avec tous leurs triangles
    if precision is not None:                                 # maillages uniques : sinon Nanite écrase les plaques de sol de 1 à 4 mm (precision_nanite.py)
        ns.set_editor_property("position_precision", precision)
    if collision:
        try:
            ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", 1.0)
        except Exception as e:
            log("repli Nanite non réglé :", e)
    elif mesh.get_name() in REPLI_ARBRES:
        ns.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES)
        ns.set_editor_property("fallback_percent_triangles", REPLI_ARBRES[mesh.get_name()])
    mesh.set_editor_property("nanite_settings", ns)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag",
                               unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE if collision else unreal.CollisionTraceFlag.CTF_USE_DEFAULT)


def etape_meshes(man, corr):
    par_slot = {}
    for nom, f in corr.items():
        par_slot[f["slot"]] = nom
        par_slot[norm(f["slot"])] = nom
    for chem in ("Modules", "Meshes"):
        EAL.make_directory(f"{JEU}/{chem}")
    liste = [("Modules", k, v, bool(AVEC_COLLISION.match(k))) for k, v in man["modules"].items()] + [("Meshes", k, v, True) for k, v in man["meshes"].items()]
    if LIMITE:
        liste = liste[:LIMITE]
    emp = {}
    if PLAN:                                              # incrémental : exactement les maillages du plan (empreinte changée, ou asset absent)
        voulus = {(d, n): e for d, n, _s, e in PLAN["meshes"]["importer"]}
        a_faire = [x for x in liste if (x[0], x[1]) in voulus]
        emp = {(d, n): e for (d, n), e in voulus.items()}
    else:
        a_faire = [x for x in liste if FORCE or not EAL.does_asset_exist(f"{JEU}/{x[0]}/SM_{x[2]['safe']}")]
    if SEULEMENT:                                      # VC_SEULEMENT : expression régulière sur le nom du module ou du maillage
        a_faire = [x for x in a_faire if re.search(SEULEMENT, x[1])]
    log("maillages :", len(liste), "dont", len(a_faire), "à importer")
    manquants, echecs, t_lot = {}, [], time.time()
    nets = 0
    etat = etat_lit() if PLAN else None
    for i in range(0, len(a_faire), LOT):
        lot = a_faire[i:i + LOT]
        tasks = []
        for dossier, nom, info, coll in lot:
            if EAL.does_asset_exist(f"{JEU}/{dossier}/SM_{info['safe']}") and import_fbx_propre(f"{JEU}/{dossier}/SM_{info['safe']}"):
                nets += 1
            t = unreal.AssetImportTask()
            t.filename = str(EXPORT / info["fbx"])
            t.destination_path = f"{JEU}/{dossier}"
            t.destination_name = "SM_" + info["safe"]
            t.automated = True
            t.save = False
            t.replace_existing = True
            t.replace_existing_settings = True
            t.factory = unreal.FbxFactory()
            t.options = options_fbx()                         # une instance par tâche : un réimport remplace les options de l'instance par celles de l'asset (V12)
            tasks.append(t)
        AT.import_asset_tasks(tasks)
        for t, (dossier, nom, info, coll) in zip(tasks, lot):
            objs = [o for o in t.get_objects() if isinstance(o, unreal.StaticMesh)]
            if not objs:
                echecs.append(nom)
                continue
            mesh = objs[0]
            reglages_maillage(mesh, coll, 6 if dossier == "Meshes" else None, not nom.endswith("__verre"))
            if dossier == "Modules":
                collisions.applique_maillage(mesh, nom)           # forme simple des modules solides (tables, voitures...) : sans effet pour les autres
            m = affecte_materiaux(mesh, corr, par_slot)
            if m:
                manquants[nom] = m
            EAL.save_loaded_asset(mesh)
            if PLAN:
                etat["maillages"][dossier][info["safe"]] = emp[(dossier, nom)]
        if PLAN:
            etat["hlod_a_refaire"] = True
            etat_ecrit(etat)                                  # enregistré à chaque lot : une interruption ne perd pas le travail fait
        log(f"  lot {i // LOT + 1}/{(len(a_faire) + LOT - 1) // LOT} : {i + len(lot)}/{len(a_faire)} ({time.time() - t_lot:.0f} s)")
        unreal.SystemLibrary.collect_garbage()
    for dossier, nom, info, coll in ([] if PLAN else liste):   # les maillages déjà importés prennent aussi la collision demandée (hors mode incrémental)
        if coll and dossier == "Modules" and not any(nom == x[1] for x in a_faire):
            mesh = unreal.load_asset(f"{JEU}/{dossier}/SM_{info['safe']}")
            if mesh:
                reglages_maillage(mesh, True)
                EAL.save_loaded_asset(mesh)
    if nets:
        log("options d'import FBX remises à Replace avant réimport :", nets, "maillages")
    log("maillages importés ; échecs :", echecs[:20], "; emplacements sans matériau connu :", dict(list(manquants.items())[:10]))
    return echecs, manquants


def etape_reaffecter(man, corr):
    """Réapplique la correspondance de matériaux aux maillages déjà importés (après changement du fichier)."""
    par_slot = {}
    for nom, f in corr.items():
        par_slot[f["slot"]] = nom
        par_slot[norm(f["slot"])] = nom
    n = 0
    for dossier, groupe in (("Modules", man["modules"]), ("Meshes", man["meshes"])):
        for nom, info in groupe.items():
            mesh = unreal.load_asset(f"{JEU}/{dossier}/SM_{info['safe']}")
            if mesh:
                affecte_materiaux(mesh, corr, par_slot)
                EAL.save_loaded_asset(mesh)
                n += 1
    log("matériaux réaffectés sur", n, "maillages")


# ------------------------------------------------------------------ copies

def lit_instances(chemin):
    """-> {nom de module: array('f') de n x 16 flottants}. Format : docs/UNREAL.md."""
    with open(chemin, "rb") as f:
        if f.read(8) != b"CFINST01":
            raise RuntimeError("instances.bin : mauvais en-tête")
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        data0 = f.tell()
        res = {}
        for m in head["modules"]:
            f.seek(data0 + m["decalage_octets"])
            a = array("f")
            a.frombytes(f.read(m["nombre"] * 64))
            if sys.byteorder != "little":
                a.byteswap()
            res[m["nom"]] = a
    return res


def bp_modules():
    """Acteur BP_Modules : un composant d'instances nommé « Instances » (créé une fois, sert à tous les modules)."""
    chemin = f"{JEU}/BP_Modules"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset("BP_Modules", JEU, unreal.Blueprint, f)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    p = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.InstancedStaticMeshComponent, blueprint_context=bp)
    h, _ = sub.add_new_subobject(p)
    sub.rename_subobject(h, "Instances")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return bp


# ------------------------------------------------------------------ personnage (troisième personne)

GABARIT = Path(unreal.Paths.engine_dir()).parent / "Templates"     # gabarit « Third Person » du moteur (en local, rien à télécharger)
MARCHE_CM_S = float(ENV.get("VC_MARCHE") or 140)      # 1,4 m/s
COURSE_CM_S = float(ENV.get("VC_COURSE") or 350)      # 3,5 m/s, touche Maj
BRAS_CM = float(ENV.get("VC_BRAS") or 280)            # distance de la caméra derrière le personnage
L = unreal.BlueprintEditorLibrary
V = unreal.Vector2D


def copie_gabarit():
    """Recopie dans Content les morceaux du gabarit Third Person, aux mêmes chemins (les références des Blueprints tiennent) :
    Characters/Mannequins, Input, ThirdPerson/Blueprints. Rien n'est écrasé s'il existe déjà."""
    import shutil
    src = [(GABARIT / "TemplateResources/High/Characters/Content/Mannequins", PROJET / "Content/Characters/Mannequins"),
           (GABARIT / "TemplateResources/High/Input/Content", PROJET / "Content/Input"),
           (GABARIT / "TP_ThirdPersonBP/Content/ThirdPerson/Blueprints", PROJET / "Content/ThirdPerson/Blueprints"),
           (GABARIT / "TP_ThirdPersonBP/Content/ThirdPerson/MI_ThirdPersonColWay.uasset", PROJET / "Content/ThirdPerson/MI_ThirdPersonColWay.uasset")]
    neuf = False
    for de, vers in src:
        if vers.exists():
            continue
        vers.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if de.is_dir() else shutil.copy2)(de, vers)
        neuf = True
    if neuf:
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Characters", "/Game/Input", "/Game/ThirdPerson"], True)
        log("gabarit Third Person copié dans le projet")


def pin(node, nom=None, debut=None):
    for p in L.list_all_pins(node):
        n = str(p.get_pin_name())
        if (nom is not None and n == nom) or (debut is not None and n.startswith(debut)):
            return p
    raise KeyError(f"broche {nom or debut} absente de {L.get_node_reference(node)} : {[str(p.get_pin_name()) for p in L.list_all_pins(node)]}")


def lie(a, b):
    if not a.try_create_connection(b):
        raise RuntimeError(f"connexion impossible : {a.get_pin_name()} -> {b.get_pin_name()}")


def graphe_promeneur(bp, marche=140.0, course=350.0, bras=280.0, bras_min=100.0, bras_max=700.0, pas=40.0):
    """Ajoute au Blueprint du personnage : Maj = course, molette = zoom du bras de caméra. Rend la liste des noeuds créés."""
    g = L.find_event_graph(bp)
    x = [0]

    def noeud(ref, y, entree=False):
        pos = V(x[0], y)
        n = L.create_entry_point(g, ref, pos) if entree else L.create_node_from_reference(g, ref, pos)
        if n is None:
            raise RuntimeError("noeud non créé : " + ref)
        return n

    cree = []

    def vitesse(touche, evenement, valeur, y):
        ev = noeud("entry Key|" + touche, y, True)
        x[0] = 300
        mv = noeud("Pawn.GetMovementComponent", y + 200)
        cast = noeud("cast CharacterMovementComponent", y)
        setv = noeud("set CharacterMovementComponent.MaxWalkSpeed", y)
        x[0] = 0
        lie(mv_ret := pin(mv, "ReturnValue"), pin(cast, "Object"))
        lie(pin(ev, evenement), pin(cast, "execute"))
        lie(pin(cast, "then"), pin(setv, "execute"))
        lie(pin(cast, debut="As"), pin(setv, "self"))
        pin(setv, "MaxWalkSpeed").set_pin_value(str(valeur))
        cree.extend([ev, mv, cast, setv])

    # Maj, Ctrl, Alt : allures gérées par deplacement.py (Tick de BP_Promeneur), plus de vitesse fixe ici

    def zoom(touche, signe, y):
        ev = noeud("entry Key|" + touche, y, True)
        x[0] = 300
        comp = noeud("Actor.GetComponentByClass", y + 300)
        cast = noeud("cast SpringArmComponent", y)
        x[0] = 600
        lire = noeud("SpringArmComponent.TargetArmLength", y + 300)
        calc = noeud("KismetMathLibrary.Add_DoubleDouble" if signe > 0 else "KismetMathLibrary.Subtract_DoubleDouble", y + 300)
        cl = noeud("KismetMathLibrary.FClamp", y + 300)
        arm = noeud("set SpringArmComponent.TargetArmLength", y)
        x[0] = 0
        pin(comp, "ComponentClass").set_pin_value("/Script/Engine.SpringArmComponent")
        lie(pin(comp, "ReturnValue"), pin(cast, "Object"))
        lie(pin(ev, "Pressed"), pin(cast, "execute"))
        lie(pin(cast, "then"), pin(arm, "execute"))
        lie(pin(cast, debut="As"), pin(arm, "self"))
        lie(pin(cast, debut="As"), pin(lire, "self"))
        sortie = [p for p in L.list_all_pins(lire) if str(p.get_pin_name()) != "self"][0]
        lie(sortie, pin(calc, "A"))
        pin(calc, "B").set_pin_value(str(pas))
        lie(pin(calc, "ReturnValue"), pin(cl, "Value"))
        pin(cl, "Min").set_pin_value(str(bras_min))
        pin(cl, "Max").set_pin_value(str(bras_max))
        lie(pin(cl, "ReturnValue"), pin(arm, "TargetArmLength"))
        cree.extend([ev, comp, cast, lire, calc, cl, arm])

    zoom("MouseScrollUp", -1, 1000)
    zoom("MouseScrollDown", +1, 1700)
    L.compile_blueprint(bp)
    return cree


def touches_francaises():
    """IMC_Default : ajoute Z et Q (clavier français) en plus de W et A ; le gabarit a déjà WASD, flèches et manette."""
    imc = unreal.load_asset("/Game/Input/IMC_Default")
    dm = imc.get_editor_property("default_key_mappings")
    ms = list(dm.get_editor_property("mappings"))
    dispo = {str(m.get_editor_property("key").get_editor_property("key_name")) for m in ms}
    if "Z" in dispo and "Q" in dispo:
        return
    modele = {str(m.get_editor_property("key").get_editor_property("key_name")): m for m in ms
              if m.get_editor_property("action").get_name() == "IA_Move"}
    for nouvelle, ancienne in (("Z", "W"), ("Q", "A")):
        if nouvelle in dispo:
            continue
        m = modele[ancienne].copy()
        k = unreal.Key()
        k.set_editor_property("key_name", nouvelle)
        m.set_editor_property("key", k)
        m.set_editor_property("modifiers", [unreal.new_object(type(x), imc) for x in modele[ancienne].get_editor_property("modifiers")])
        ms.append(m)
    dm.set_editor_property("mappings", ms)
    imc.set_editor_property("default_key_mappings", dm)
    EAL.save_loaded_asset(imc)
    log("clavier français : Z et Q ajoutés à IMC_Default")


def bp_promeneur():
    """`BP_Promeneur` : enfant du personnage du gabarit Third Person (mannequin provisoire). Marche 1,4 m/s, Maj = course 3,5 m/s, molette = zoom,
    bras de caméra avec collision. Pour changer de personnage : changer le parent (`Reparent Blueprint`) ou `default_pawn_class` de `BP_ModeBalade`."""
    copie_gabarit()
    touches_francaises()
    parent = unreal.load_asset("/Game/ThirdPerson/Blueprints/BP_ThirdPersonCharacter")
    chemin = f"{JEU}/BP_Promeneur"
    if EAL.does_asset_exist(chemin):
        bp = unreal.load_asset(chemin)                   # (un Blueprint chargé ne se supprime pas : on le garde, on le rattache au bon parent)
        if L.get_blueprint_parent_class(bp) != parent.generated_class():
            L.reparent_blueprint(bp, parent.generated_class())
    else:
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", parent.generated_class())
        bp = AT.create_asset("BP_Promeneur", JEU, unreal.Blueprint, f)
    if EAL.get_metadata_tag(bp, "VC_graphe") != "1":                 # le graphe (Maj, molette) n'est ajouté qu'une fois
        graphe_promeneur(bp, MARCHE_CM_S, COURSE_CM_S, BRAS_CM)
        EAL.set_metadata_tag(bp, "VC_graphe", "1")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    # réglages du modèle (CDO) du personnage compilé : vitesse et bras de caméra (à faire après la dernière compilation)
    cdo = unreal.get_default_object(bp.generated_class())
    cdo.get_editor_property("character_movement").set_editor_property("max_walk_speed", MARCHE_CM_S)
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    bras = []
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        if lib.get_variable_name(d) == "CameraBoom":
            bras.append(lib.get_object_for_blueprint(d, bp))                     # le modèle propre à BP_Promeneur, pas celui du parent
    for arm in bras:
        arm.set_editor_property("target_arm_length", BRAS_CM)
        arm.set_editor_property("socket_offset", unreal.Vector(0, 35, 40))       # un peu par-dessus l'épaule droite
        arm.set_editor_property("do_collision_test", True)                       # la caméra se rapproche au lieu de traverser murs et poteaux
        arm.set_editor_property("probe_size", 14.0)
        arm.set_editor_property("use_pawn_control_rotation", True)
    if not bras:
        log("ATTENTION : bras de caméra introuvable")
    EAL.save_loaded_asset(bp)
    if not EAL.does_asset_exist(f"{JEU}/BP_ModeBalade"):
        f = unreal.BlueprintFactory()
        f.set_editor_property("parent_class", unreal.GameModeBase)
        gm = AT.create_asset("BP_ModeBalade", JEU, unreal.Blueprint, f)
    else:
        gm = unreal.load_asset(f"{JEU}/BP_ModeBalade")
    g = unreal.get_default_object(gm.generated_class())
    g.set_editor_property("default_pawn_class", bp.generated_class())
    g.set_editor_property("player_controller_class", unreal.load_asset("/Game/ThirdPerson/Blueprints/BP_ThirdPersonPlayerController").generated_class())
    unreal.BlueprintEditorLibrary.compile_blueprint(gm)
    EAL.save_loaded_asset(gm)
    return bp, gm


def etape_balade():
    bp, gm = bp_promeneur()
    log("personnage (troisième personne) et mode de jeu prêts")
    return bp, gm


# ------------------------------------------------------------------ niveau

def spawn(cls, loc=None, rot=None, label=None, dossier=None, partout=False):
    """Fait apparaître un acteur. `partout` : toujours chargé (lumières, ciel, point de départ), sinon chargé par World Partition selon la distance."""
    a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(cls, loc or unreal.Vector(0, 0, 0), rot or unreal.Rotator(0, 0, 0))
    if label:
        a.set_actor_label(label)
    if dossier:
        a.set_folder_path(dossier)
    if partout:
        toujours_charge(a)
    return a


def lumiere(cams, man):
    """Soleil, ciel, nuages, brume, post-traitement (voir ciel.py ; les acteurs existants sont mis à jour en place)."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import importlib
    import ciel
    importlib.reload(ciel)
    ciel.applique_jour(cams)


def etape_lumiere():
    """Réapplique l'éclairage au niveau existant, sans le reconstruire (VC_MODE=nuit pour le mode de nuit)."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import importlib
    import ciel
    importlib.reload(ciel)
    cams = lit_json(EXPORT / "cameras.json")
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(f"{JEU}/L_VieuxCarre")
    ciel.applique_jour(cams)
    ciel.sans_ombre_plaques()
    ciel.regle_nuit(0.0)                                    # jour par défaut ; la touche N bascule en jeu (ciel.bascule, bascule_nuit.py)
    ciel.lampes_niveau(EXPORT, cams)                        # lampes éteintes, étiquette LampeNuit
    if ENV.get("VC_MODE") == "nuit":
        ciel.applique_nuit(cams)
    les.save_current_level()
    log("éclairage enregistré")


def etape_lampes():
    """Recrée seulement les lampes de nuit (lanternes et réverbères à gaz proches des vues), sans reprendre le ciel ni parcourir tout le niveau."""
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import importlib
    import ciel
    importlib.reload(ciel)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(f"{JEU}/L_VieuxCarre")
    ciel.lampes_niveau(EXPORT, lit_json(EXPORT / "cameras.json"))
    les.save_current_level()
    log("lampes de nuit recréées")


def point_depart(cams, zone):
    """Place de départ : rue Bourbon (vue `nuit`) si elle est dans la zone exportée, sinon la vue `square`."""
    for nom in ("nuit", "square", "rue"):
        c = cams.get(nom)
        if not c:
            continue
        x, y, _ = c["lieu_m"]
        if zone and not (zone[0] <= x <= zone[2] and zone[1] <= y <= zone[3]):
            continue
        yaw = c["unreal"]["rotation_deg"]["yaw"]
        return unreal.Vector(100 * x, -100 * y, 95.0), unreal.Rotator(0, 0, yaw), nom
    return unreal.Vector(0, 0, 200), unreal.Rotator(0, 0, 0), "origine"


def regle_world_partition(nom_niveau):
    """Grille de streaming de World Partition (partition « MainPartition ») et couche HLOD par défaut.
    Rend la couche HLOD (asset `HLODLayer`) à donner aux acteurs, ou None.
    Les réglages ne sont pas exposés par `World` : on passe par `ObjectIterator` pour retrouver le « hash set » du niveau."""
    couche = None
    for o in unreal.ObjectIterator(unreal.WorldPartitionRuntimeHashSet):
        if nom_niveau not in o.get_path_name():
            continue
        rp = o.get_editor_property("runtime_partitions")[0]
        g = rp.get_editor_property("main_layer")
        g.set_editor_property("cell_size", CASE_CM)
        g.set_editor_property("loading_range", PORTEE_CM)
        log(f"grille de streaming : cases de {CASE_CM / 100:.0f} m, chargées jusqu'à {PORTEE_CM / 100:.0f} m")
        for st in rp.get_editor_property("hlod_setups"):
            pl = st.get_editor_property("partition_layer")
            if str(st.get_editor_property("name")) == "HLODLayer_Instanced":
                pl.set_editor_property("cell_size", HLOD_CASE_CM)
                pl.set_editor_property("loading_range", HLOD_PORTEE_CM)
                couche = st.get_editor_property("hlod_layers")[0]
                log(f"HLOD instancié : cases de {HLOD_CASE_CM / 100:.0f} m, chargées jusqu'à {HLOD_PORTEE_CM / 100:.0f} m ;", couche.get_name())
        break
    return couche


def efface_niveau(nom):
    import shutil
    c = PROJET / "Content"
    for f in (c / "Ville" / f"{nom}.umap",):
        if f.exists():
            f.unlink()
    for d in (c / "__ExternalActors__" / "Ville" / nom, c / "__ExternalObjects__" / "Ville" / nom):
        if d.exists():
            shutil.rmtree(d)
    unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Ville"], True)


def toujours_charge(a):
    try:
        a.set_editor_property("is_spatially_loaded", False)
    except Exception as e:
        log("is_spatially_loaded non réglé :", a.get_actor_label(), str(e)[:60])


def pose_module(nom, info, a16, cls, mesh, hlod, case_m, seulement=None):
    """Un acteur BP_Modules par case de `case_m` mètres portant les copies du module. `seulement` : ensemble de (i, j), les autres cases sont ignorées.
    -> (acteurs créés, copies du module)."""
    n = len(a16) // 16
    cases = {}                                       # copies groupées par case de la grille (repère Blender)
    for k in range(n):
        cases.setdefault((math.floor(a16[16 * k] / case_m), math.floor(a16[16 * k + 1] / case_m)), []).append(k)
    na = 0
    for (ci, cj), ks in cases.items():
        if seulement is not None and (ci, cj) not in seulement:
            continue
        # l'acteur est posé au centre de ses copies : sinon sa boîte englobante irait jusqu'à l'origine (le composant racine y est)
        # et World Partition le rangerait dans toutes les cases entre l'origine et lui
        cx = sum(a16[16 * k] for k in ks) / len(ks)
        cy = sum(a16[16 * k + 1] for k in ks) / len(ks)
        centre = ue_vec(cx, cy, 0.0)
        acteur = spawn(cls, centre, label=f"M_{info['safe']}__{ci}_{cj}", dossier="Modules")
        if STATIQUE_HLOD.match(nom):                 # copies « statiques » : un composant mobile n'entre jamais dans les HLOD (V11 : horizon sans maisons)
            acteur.root_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
            acteur.get_component_by_class(unreal.InstancedStaticMeshComponent).set_editor_property("mobility", unreal.ComponentMobility.STATIC)
        c = acteur.get_component_by_class(unreal.InstancedStaticMeshComponent)       # (changer la mobilité recrée le composant : relire la référence ensuite)
        c.set_static_mesh(mesh)
        if AVEC_COLLISION.match(nom):                # poteaux, colonnes, arbres... : le personnage et la caméra butent dessus
            c.set_collision_profile_name("BlockAll")
        elif collisions.solide(nom):                 # tables, chaises, voitures, bacs, palmiers... : forme simple du maillage (collisions.py)
            collisions.regle_composant(c)
        else:
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        # régler can_character_step_up_on (collisions.regle_composant) recrée aussi le composant : sans cette relecture,
        # les copies partaient dans l'ancien composant et les acteurs des modules solides restaient vides (constaté le 20/12)
        c = acteur.get_component_by_class(unreal.InstancedStaticMeshComponent)
        # (autres modules : copies « mobiles », sans conséquence ici ; les régler en statique après coup vide le composant, avant la pose c'est possible : voir STATIQUE_HLOD)
        c.set_num_custom_data_floats(7)
        tr, cd = [], array("f")
        for k in ks:
            o = k * 16
            tr.append(unreal.Transform(ue_vec(a16[o], a16[o + 1], a16[o + 2]), unreal.Rotator(0, 0, ue_lacet(a16[o + 5])),
                                       unreal.Vector(a16[o + 6], a16[o + 7], a16[o + 8])))
            cd.extend(a16[o + 9:o + 15])
            cd.append(a16[o + 15])
        c.add_instances(tr, False, True)             # transformations dans le repère du monde
        for k in range(len(ks)):                     # (écrire le tableau d'un coup avec set_editor_property efface les copies)
            for j in range(7):
                c.set_custom_data_value(k, j, cd[7 * k + j])
        relu = acteur.get_component_by_class(unreal.InstancedStaticMeshComponent).get_instance_count()
        if relu != len(ks):
            raise RuntimeError(f"pose_module : {acteur.get_actor_label()} porte {relu} copies au lieu de {len(ks)}")
        if hlod:
            acteur.set_editor_property("hlod_layer", hlod)
        if STATIQUE_HLOD.match(nom) and HLOD_SANS_LOIN(ci, cj):
            acteur.set_editor_property("enable_auto_lod_generation", False)       # (hlod_layer à None ne suffit pas : l'acteur prend alors la couche HLOD par défaut du monde)
        na += 1
    return na, n


def pose_unique(info, hlod):
    mesh = unreal.load_asset(f"{JEU}/Meshes/SM_{info['safe']}")
    if not mesh:
        return None
    a = spawn(unreal.StaticMeshActor, label="U_" + info["safe"], dossier="Maillages/" + info.get("collection", ""))
    comp = a.get_component_by_class(unreal.StaticMeshComponent)
    comp.set_static_mesh(mesh)
    comp.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    comp.set_collision_profile_name("BlockAll")
    if hlod:
        a.set_editor_property("hlod_layer", hlod)
    return a


def etape_niveau(man, corr, gm):
    cams = lit_json(EXPORT / "cameras.json")
    niveau = f"{JEU}/L_VieuxCarre"
    if EAL.does_asset_exist(niveau):
        EAL.delete_asset(niveau)
    efface_niveau("L_VieuxCarre")                        # (le fichier et les acteurs externes d'un ancien niveau peuvent rester sur le disque)
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.new_level(niveau, True):                 # monde partitionné (World Partition) dès le départ
        raise RuntimeError("niveau non créé")
    hlod = regle_world_partition("L_VieuxCarre")
    bp = bp_modules()
    cls = bp.generated_class()
    inst = lit_instances(EXPORT / "instances.bin")
    case_m = man.get("cellule_m", 128.0)
    t_nv, nb_mod, nb_acteurs, nb_copies, rate = time.time(), 0, 0, 0, []
    for nom, info in man["modules"].items():
        if FIGE.match(nom) and not ENV.get("VC_GARDER_FIGES"):    # mannequins figés (marche_, debout_, assis_) : remplacés par la foule animée (étape foule)
            continue
        a16 = inst.get(nom)
        mesh = unreal.load_asset(f"{JEU}/Modules/SM_{info['safe']}")
        if a16 is None or mesh is None:
            rate.append(nom)
            continue
        na, n = pose_module(nom, info, a16, cls, mesh, hlod, case_m)
        nb_acteurs += na
        nb_mod += 1
        nb_copies += n
        if nb_mod % 100 == 0:
            log(f"  niveau : {nb_mod} modules, {nb_acteurs} acteurs, {nb_copies} copies ({time.time() - t_nv:.0f} s)")
    log("modules placés :", nb_mod, "; acteurs :", nb_acteurs, "; copies :", nb_copies, "; sans maillage ou sans copies :", rate[:10])
    # maillages uniques (sol, fils... déjà découpés par case à l'export)
    for nom, info in man["meshes"].items():
        pose_unique(info, hlod)
    log("maillages uniques placés :", len(man["meshes"]))
    lumiere(cams, man)
    loc, rot, d = point_depart(cams, man.get("zone"))
    ps = spawn(unreal.PlayerStart, loc, rot, "Depart_" + d, "Jeu")
    toujours_charge(ps)
    # caméras des points de vue
    for nom, c in cams.items():
        u = c["unreal"]
        cc = spawn(unreal.CineCameraActor, unreal.Vector(*u["lieu_cm"]),
                   unreal.Rotator(0, u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"]), "Vue_" + nom, "Vues")
        toujours_charge(cc)
        comp = cc.get_cine_camera_component()
        w, h = c["resolution"]
        fb = comp.get_editor_property("filmback")
        sensor = c["capteur_mm"]
        fb.set_editor_property("sensor_width", sensor if w >= h else sensor * w / h)
        fb.set_editor_property("sensor_height", sensor * h / w if w >= h else sensor)
        comp.set_editor_property("filmback", fb)
        comp.set_editor_property("current_focal_length", c["focale_mm"])
    # mode de jeu du niveau
    ws = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_world_settings()
    ws.set_editor_property("default_game_mode", gm.generated_class())
    les.save_current_level()
    log("niveau enregistré :", niveau)
    if PLAN:
        e = etat_lit()
        e["cases"], e["uniques"], e["hlod_a_refaire"] = dict(PLAN["cases"]["cible"]), list(PLAN["uniques"]["cible"]), True
        etat_ecrit(e)


def acteurs_par_etiquette(etiquettes):
    """Charge dans l'éditeur les acteurs (World Partition) dont l'étiquette est dans `etiquettes` ; -> la liste des acteurs chargés."""
    lb = unreal.WorldPartitionBlueprintLibrary
    guids = [d.guid for d in lb.get_actor_descs() if str(d.label) in etiquettes]
    if guids:
        lb.load_actors(guids)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return [a for a in eas.get_all_level_actors() if a.get_actor_label() in etiquettes]


def etape_niveau_incremental(man, corr):
    """Niveau existant : ne refait que les acteurs des cases modifiées, ajoutées ou supprimées (plan PLAN), les maillages uniques ajoutés ou retirés.
    Les autres acteurs (reste de la ville, foule, oiseaux, intérieur, lumières, ciel) ne sont pas touchés."""
    cases = PLAN["cases"]
    niveau = f"{JEU}/L_VieuxCarre"
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if not les.load_level(niveau):
        raise RuntimeError("niveau introuvable : VC_COMPLET=1 pour le reconstruire")
    hlod = regle_world_partition("L_VieuxCarre")
    cls = bp_modules().generated_class()
    case_m = man.get("cellule_m", 128.0)

    def etiq(safe, i, j):
        return f"M_{safe}__{i}_{j}"

    a_poser = {}                                           # nom Blender du module -> {(i, j)}
    for nom, safe, i, j in cases["modifiees"] + cases["ajoutees"]:
        a_poser.setdefault(nom, set()).add((int(i), int(j)))
    etiquettes = {etiq(m[1], m[2], m[3]) for m in cases["modifiees"] + cases["ajoutees"]}
    etiquettes |= {etiq(*c) for c in cases["supprimees"]}
    etiquettes |= {"U_" + s for s in PLAN["uniques"]["supprimer"] + PLAN["uniques"]["ajouter"]}     # (au cas où un acteur du même nom existerait déjà)
    t0 = time.time()
    anciens = acteurs_par_etiquette(etiquettes) if etiquettes else []
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in anciens:
        eas.destroy_actor(a)
    log(f"acteurs retirés : {len(anciens)} ({time.time() - t0:.0f} s)")
    inst = lit_instances(EXPORT / "instances.bin")
    na = nc = 0
    for nom, cellules in a_poser.items():
        info = man["modules"][nom]
        mesh = unreal.load_asset(f"{JEU}/Modules/SM_{info['safe']}")
        if mesh is None or inst.get(nom) is None:
            log("ATTENTION : module sans maillage ou sans copies :", nom)
            continue
        a, n = pose_module(nom, info, inst[nom], cls, mesh, hlod, case_m, cellules)
        na += a
        nc += n
    for s in PLAN["uniques"]["ajouter"]:
        info = next(v for v in man["meshes"].values() if v["safe"] == s)
        pose_unique(info, hlod)
    les.save_current_level()
    log(f"niveau mis à jour : {na} acteurs recréés, {len(cases['supprimees'])} cases supprimées, uniques +{len(PLAN['uniques']['ajouter'])} -{len(PLAN['uniques']['supprimer'])}")
    e = etat_lit()
    e["cases"], e["uniques"], e["hlod_a_refaire"] = dict(cases["cible"]), list(PLAN["uniques"]["cible"]), True
    etat_ecrit(e)


def etape_verifier(man):
    """Contrôle sans rien modifier : les acteurs du niveau (étiquettes) contre ce que l'export annonce (PLAN : `etat_unreal.py verifier`),
    et le nombre de copies d'un échantillon de cases. Écrit <export>/verification_niveau.json."""
    import random
    cases, nombres = PLAN["cases"]["cible"], PLAN["cases"]["nombres"]
    attendus = {f"M_{k.split('|')[0]}__{k.split('|')[1]}_{k.split('|')[2]}": k for k in cases}
    attendus.update({"U_" + s: None for s in PLAN["uniques"]["cible"]})
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(f"{JEU}/L_VieuxCarre")
    lb = unreal.WorldPartitionBlueprintLibrary
    presentes = {}
    for d in lb.get_actor_descs():
        presentes[str(d.label)] = d.guid
    manquants = sorted(k for k in attendus if k not in presentes)
    inconnus = sorted(k for k in presentes if re.match(r"^(M|U)_", k) and k not in attendus)
    rng = random.Random(7)
    choix = [k for k in attendus if k in presentes and attendus[k]]
    echant = rng.sample(choix, min(int(ENV.get("VC_ECHANTILLON") or 150), len(choix)))
    lb.load_actors([presentes[k] for k in echant])
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    par_nom = {a.get_actor_label(): a for a in eas.get_all_level_actors()}
    faux = []
    for k in echant:
        a = par_nom.get(k)
        c = a.get_component_by_class(unreal.InstancedStaticMeshComponent) if a else None
        if c is None or c.get_instance_count() != nombres[attendus[k]]:
            faux.append([k, None if c is None else c.get_instance_count(), nombres[attendus[k]]])
    ecarts_mesh = []                                       # boîte englobante de chaque maillage importé contre la boîte de l'export (cm, repère Unreal)
    for dossier, groupe in (("Modules", man["modules"]), ("Meshes", man["meshes"])):
        for nom, info in groupe.items():
            m = unreal.load_asset(f"{JEU}/{dossier}/SM_{info['safe']}")
            if m is None:
                ecarts_mesh.append([dossier, nom, "absent"])
                continue
            bb = m.get_bounds()
            (x0, y0, z0), (x1, y1, z1) = info["boite"]
            att = ((100 * (x0 + x1) / 2, -100 * (y0 + y1) / 2, 100 * (z0 + z1) / 2), (50 * (x1 - x0), 50 * (y1 - y0), 50 * (z1 - z0)))
            o, e = bb.origin, bb.box_extent
            d = max(abs(o.x - att[0][0]), abs(o.y - att[0][1]), abs(o.z - att[0][2]), abs(e.x - att[1][0]), abs(e.y - att[1][1]), abs(e.z - att[1][2]))
            if d > 2.0 + 0.002 * max(att[1]):
                ecarts_mesh.append([dossier, nom, round(d, 1)])
    rap = {"maillages_verifies": len(man["modules"]) + len(man["meshes"]), "ecarts_maillages": ecarts_mesh[:400], "n_ecarts_maillages": len(ecarts_mesh), "attendus": len(attendus), "presents": len(presentes), "manquants": manquants[:50], "n_manquants": len(manquants),
           "inconnus": inconnus[:50], "n_inconnus": len(inconnus), "echantillon": len(echant), "echantillon_faux": faux[:20]}
    (EXPORT / "verification_niveau.json").write_text(json.dumps(rap, ensure_ascii=False, indent=1), encoding="utf-8")
    log("vérification du niveau :", {k: v for k, v in rap.items() if not isinstance(v, list)}, "; écarts :", faux[:5], manquants[:5], inconnus[:5])


def nettoyage_maillages(man):
    """Supprime les assets dont le maillage a disparu de l'export, après vérification : aucun acteur (état du niveau) ne l'utilise plus."""
    e = etat_lit()
    utilises = {k.split("|")[0] for k in e["cases"]} | set(e["uniques"])
    for dossier, safe in PLAN["meshes"]["supprimer"]:
        chemin = f"{JEU}/{dossier}/SM_{safe}"
        if safe in utilises:
            log("suppression refusée (encore utilisé par le niveau) :", chemin)
            continue
        if EAL.does_asset_exist(chemin):
            EAL.delete_asset(chemin)
            log("asset supprimé :", chemin)
        e["maillages"][dossier].pop(safe, None)
    etat_ecrit(e)


def sauve_etape(nom):
    if PLAN:
        e = etat_lit()
        e["etapes"][nom] = PLAN["cibles"]["etapes"][nom]
        if nom in ("foule", "oiseaux"):
            e["hlod_a_refaire"] = True
        etat_ecrit(e)


def main():
    etapes = PLAN["etapes"] if PLAN else ETAPES
    log("export :", EXPORT, "; étapes :", etapes, "(incrémental)" if PLAN else "")
    man = lit_json(EXPORT / "manifest.json")
    if PLAN and (PLAN["meshes"]["importer"] or PLAN["meshes"]["supprimer"] or "niveau" in etapes or "materiaux" in etapes):
        e = etat_lit()
        e["hlod_a_refaire"] = True                         # posé avant toute modification : une interruption ne perd pas l'information
        etat_ecrit(e)
    reaffecter = "reaffecter" in etapes
    if "materiaux" in etapes:
        reaffecter = bool(etape_materiaux(man)) or reaffecter
    corr = lit_json(CORRESP) if CORRESP.exists() else {}
    if "meshes" in etapes:
        etape_meshes(man, corr)
    if reaffecter:
        etape_reaffecter(man, corr)
    gm = None
    if "balade" in etapes or "niveau" in etapes:
        _bp, gm = etape_balade()
    if "niveau" in etapes:
        if PLAN and not PLAN["complet"]:
            etape_niveau_incremental(man, corr)
        else:
            etape_niveau(man, corr, gm)
    if "graphisme" in etapes:                              # touches F1 à F4, N, lampes et volume de nuit : voir graphisme.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import graphisme
        graphisme.main()
        sauve_etape("graphisme")
    if "deplacement" in etapes:                            # allures, inertie, caméra, animation du promeneur : voir deplacement.py et docs/UNREAL.md « Déplacement »
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import deplacement
        deplacement.main()
        sauve_etape("deplacement")
    if PLAN and PLAN["meshes"]["supprimer"]:
        nettoyage_maillages(man)
    if "verifier" in etapes:
        etape_verifier(man)
    if "lumiere" in etapes:
        etape_lumiere()
        sauve_etape("lumiere")
        sauve_etape("lampes")
    elif "lampes" in etapes:
        etape_lampes()
        sauve_etape("lampes")
    if "gestes" in etapes:                                 # clips et objets tenus de la vie du quartier : avant « foule », qui s'en sert au placement ; voir gestes_vie.py
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import gestes_vie
        gestes_vie.main()
        sauve_etape("gestes")
    if "foule" in etapes:                                  # passants, voitures, figurants : voir foule.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import foule
        foule.main()
        sauve_etape("foule")
    if "oiseaux" in etapes:                                # pigeons animés, groupes en vol : voir oiseaux.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import oiseaux
        oiseaux.main()
        sauve_etape("oiseaux")
    if "animaux" in etapes:                                # chiens en laisse, chats, pigeons proches, mouettes : greffon VCAnimaux, voir animaux.py
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import animaux
        animaux = importlib.reload(animaux)
        animaux.main()
        sauve_etape("animaux")
    if "tissus" in etapes:                                 # drapeaux, fanions, stores, parasols, nappes, portants : mouvement au vent (matériau M_Tissu), voir tissus.py
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import tissus
        tissus.main()
        sauve_etape("tissus")
    if "ambiance" in etapes:                               # feuilles, poussière, insectes, vapeur, gouttes, ventilateurs, néons : greffon VCAmbiance, voir ambiance.py
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import ambiance
        ambiance = importlib.reload(ambiance)
        ambiance.main()
        sauve_etape("ambiance")
    if "collisions" in etapes:                             # le promeneur ne traverse plus tables, voitures, passants... : voir collisions.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import importlib
        importlib.reload(collisions)
        collisions.main()
        sauve_etape("collisions")
    if "fontaine" in etapes:                               # eau de la fontaine du square Jackson (blender d'abord pour les FBX) : voir fontaine.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import fontaine
        fontaine.main()
        sauve_etape("fontaine")
    if "interieur" in etapes:                              # intérieur de la cathédrale (export --interieur-seul) : voir interieur.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import interieur
        interieur.main()
        sauve_etape("interieur")
    if "interieur_nap" in etapes:                          # intérieur du Napoléon (export --interieur-napoleon-seul) : voir interieur_nap.py et docs/UNREAL.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import interieur_nap
        interieur_nap.main()
        sauve_etape("interieur_nap")
    if "portes" in etapes:                                 # vantaux ouvrables de la cathédrale et du Napoléon (export de la ville, portes/) : voir portes.py
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import portes
        portes.main()
        sauve_etape("portes")
    if "sons" in etapes:                                   # WAV en /Game/Sons et Data/sons.json, joués par le greffon VCSons : voir sons.py et docs/SONS.md
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))     # tools/sons.py porte le même nom : ce dossier passe devant
        import sons
        sons.main()
        sauve_etape("sons")
    log("terminé")


main()
