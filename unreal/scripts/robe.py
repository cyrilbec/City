"""Tenue de Camille (chantier 6) : ensemble deux pièces (bustier et boléro de dentelle turquoise, longue jupe de mousseline, sandales) modélisé par script (`blender/robe_camille.py`), jupe simulée en Chaos Cloth, qui suit le corps du MetaHuman.

Le Core Data n'a pas de robe : on la fabrique. Chaîne :
  1. `exporter`  : exporte le corps de Camille (maillage squelettique du MetaHuman assemblé) en FBX dans `out/camille/` (mesure pour Blender) ;
  2. Blender (hors Unreal) : `blender.exe -b -P blender/robe_camille.py` ajuste la robe sur ce corps -> `out/camille/dentelle.fbx` (bustier + boléro), `jupe.fbx` (mousseline + doublure), `sandales.fbx` ;
  3. `importer`  : importe la robe et les chaussures, crée l'asset de tissu Chaos (`/Game/Camille/CA_Robe`) : graphe Dataflow, poids de distance maximale de la jupe, collisions ;
  4. `brancher`  : composant `Robe` (ChaosClothComponent) sur le promeneur, qui suit le corps de Camille (pose maître) ; `VC_ROBE_RETIRER=1` l'enlève.

Robe portefeuille (« Dress », Andrew Lebedev, CC BY 4.0, 20/12), qui remplace la première : `blender/robe2_camille.py` écrit `out/camille/robe2/` ;
  `visage`      : exporte aussi le maillage du visage (le cou) en FBX, pour ajuster le col montant (`out/camille/visage.fbx`) ;
  `fabriquer2`  : importe jupe (affichée + tube simulé), haut (affiché + allégé) et la carte de normales ; sans fenêtre ;
  `materiaux2`  : matériau `M_Robe2` (tissu turquoise, reflet velouté, normales d'origine, sans émission) ; avec fenêtre ;
  `construire2` : `CA_Robe2` (jupe, ceinture et pans noués : tube simulé, bande de taille cinématique) et `CA_Robe2Haut` (corsage et manches : cinématiques) ; sans fenêtre ;
  Jupe du 23/12 (`CA_Robe3`), portée par le bassin et les jambes, simulée seulement autour de cette base ; l'ancienne (`CA_Robe2`) reste intacte :
  `corps2`      : `SKM_Camille_Habillee`, le corps sans la peau cachée par la robe (liste de `blender/robe2_masque.py`) ;
  `jupe3`       : `physique2,jupe2,poids2,construire2jupe` d'un coup (capsules, maillages, poids et cartes, tissu) ; sans fenêtre ;
  `simuler`     : met `CA_Robe3` et ce corps dans BP_MHC_Camille ; `VC_ROBE_ANCIENNE=1` revient à `CA_Robe2` et au corps entier ;
  `brancher2`   : met la jupe sur le composant `Robe` et le haut sur `Haut` de BP_MHC_Camille (avec fenêtre) ; `VC_ROBE_MODELE=1` avec `brancher` rend l'ancienne robe.
  `haut4`       : après `blender/robe2_haut.py`, corsage et manches en maillage de peau `SKM_Camille_Haut` (sans fenêtre) ; `haut4bp` le met dans BP_MHC_Camille
                  à la place du tissu `Dentelle`.
Sous-étapes : `VC_ROBE=exporter,importer,brancher`. Même mode de lancement que `heros.py` (éditeur, verrous du dossier de travail des agents).
Autres : `VC_ROBE_SONDE=1` écrit dans le journal les types de nœuds Dataflow et les modèles de tissu disponibles (ne modifie rien).
"""
import json
import os
import re
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = RACINE / "out" / "camille"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
AR = unreal.AssetRegistryHelpers.get_asset_registry()
L = unreal.BlueprintEditorLibrary
DF = "DataflowAgent.DataflowAgentToolset"
CORPS = "/Game/MetaHumans/MHC_Camille/Body/SKM_MHC_Camille_BodyMesh"
DOSSIER = "/Game/Camille"
ETAPES = [e for e in (ENV.get("VC_ROBE") or "exporter").split(",") if e]


def log(*a):
    unreal.log_warning("[robe] " + " ".join(str(x) for x in a))


def dsl(toolset, outil, **args):
    r = unreal.ToolsetRegistry.execute_tool(toolset, outil, json.dumps(args), None)
    for _ in range(6000):
        if r.is_complete:
            break
        time.sleep(0.01)
    err = str(r.error or "")
    if err:
        return False, err
    try:
        return True, json.loads(r.value).get("returnValue")
    except Exception:
        return True, str(r.value)


def exporte(obj, fichier):
    t = unreal.AssetExportTask()
    t.object = obj
    t.filename = str(fichier)
    t.automated = True
    t.prompt = False
    t.replace_identical = True
    t.exporter = None
    ok = unreal.Exporter.run_asset_export_task(t)
    log("export", obj.get_name(), "->", fichier, ok)
    return ok


def sonde():
    for nom, args in (("ListDataflowCompatibleAssetTypes", {}), ("ListDataflowTemplatesForAssetClass", {"ClassName": "ChaosClothAsset", "bIncludeBlank": True}),
                      ("ListNodeTypes", {"bCommonOnly": False})):
        ok, v = dsl(DF, nom, **args)
        txt = v if isinstance(v, str) else json.dumps(v)
        if nom == "ListNodeTypes":
            noms = re.findall(r'"(?:name|Name|typeName)"\s*:\s*"([^"]+)"', txt)
            log(nom, ok, len(txt), "caractères,", len(noms), "types")
            cloth = [n for n in noms if re.search("cloth|weight|skin|simul|collision|import|physics|max|dist|transfer|resize|proxy|outfit", n, re.I)]
            log("types utiles :", cloth)
            (SORTIE).mkdir(parents=True, exist_ok=True)
            (SORTIE / "noeuds_dataflow.json").write_text(txt, encoding="utf-8")
        else:
            log(nom, ok, txt[:3000].replace("\n", " "))


def exporter():
    SORTIE.mkdir(parents=True, exist_ok=True)
    corps = unreal.load_asset(ENV.get("VC_ROBE_CORPS") or CORPS)
    if corps is None:
        raise RuntimeError("corps de Camille introuvable : assembler d'abord (heros.py) ou donner VC_ROBE_CORPS")
    exporte(corps, SORTIE / "corps.fbx")
    sk = corps.get_editor_property("skeleton") if hasattr(corps, "get_editor_property") else None
    log("squelette :", sk.get_path_name() if sk else None)


def exporte_visage():
    SORTIE.mkdir(parents=True, exist_ok=True)
    v = unreal.load_asset(ENV.get("VC_ROBE_VISAGE") or "/Game/MetaHumans/MHC_Camille/Face/SKM_MHC_Camille_FaceMesh")
    if v is None:
        raise RuntimeError("visage de Camille introuvable")
    exporte(v, SORTIE / "visage.fbx")


def importe_texture(fichier, dossier, nom, normales=False):
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", str(fichier))
    t.set_editor_property("destination_path", dossier)
    t.set_editor_property("destination_name", nom)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    AT.import_asset_tasks([t])
    tex = unreal.load_asset(f"{dossier}/{nom}")
    if tex is not None and normales:
        tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", True)            # carte glTF (OpenGL, +Y) -> convention d'Unreal (DirectX)
        EAL.save_loaded_asset(tex)
    log("texture", fichier, "->", tex.get_path_name() if tex else None)
    return tex


def importe_fbx(fichier, dossier, nom):
    """Importe un FBX comme maillage statique (un seul maillage, matériaux de la scène source)."""
    ui = unreal.FbxImportUI()
    ui.set_editor_property("automated_import_should_detect_type", False)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("import_animations", False)
    d = ui.get_editor_property("static_mesh_import_data")
    d.set_editor_property("combine_meshes", True)
    d.set_editor_property("auto_generate_collision", False)
    d.set_editor_property("generate_lightmap_u_vs", False)
    t = unreal.AssetImportTask()
    t.set_editor_property("filename", str(fichier))
    t.set_editor_property("destination_path", dossier)
    t.set_editor_property("destination_name", nom)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", True)
    t.set_editor_property("options", ui)
    AT.import_asset_tasks([t])
    obj = unreal.load_asset(f"{dossier}/{nom}")
    log("import", fichier, "->", obj.get_path_name() if obj else None)
    return obj


def fabrique():
    EAL.make_directory(f"{DOSSIER}/Robe")
    pieces = []
    for fbx, nom in (("jupe.fbx", "SM_Robe"), ("dentelle.fbx", "SM_Dentelle"), ("sandale_g.fbx", "SM_SandaleG"), ("sandale_d.fbx", "SM_SandaleD")):
        pieces.append(importe_fbx(SORTIE / fbx, f"{DOSSIER}/Robe", nom))
    for o in pieces:
        if o is not None:
            b = o.get_bounds()
            log("limites", o.get_name(), "centre", b.origin, "demi-taille", b.box_extent, "sections", o.get_num_sections(0) if hasattr(o, "get_num_sections") else "?")
    chemin = f"{DOSSIER}/CA_Robe"
    if not EAL.does_asset_exist(chemin):
        ok, v = dsl(DF, "CreateDataflowCompatibleAssetFromTemplate", ClassName="ChaosClothAsset", Name="CA_Robe", Path=DOSSIER, TemplateId="/ChaosClothAsset/DF_StaticMeshClothTemplate.DF_StaticMeshClothTemplate")
        log("création CA_Robe :", ok, v)
    EAL.save_asset(chemin)
    ca = unreal.load_asset(chemin)
    log("CA_Robe :", ca, [k for k in dir(ca) if not k.startswith("_") and re.search("dataflow|graph|physics|skeleton|mesh|lod", k, re.I)])
    for k in ("dataflow_instance", "dataflow_asset", "dataflow"):
        try:
            o = ca.get_editor_property(k)
            log("propriété", k, "=", o, getattr(o, "get_path_name", lambda: "")())
        except Exception as e:
            log("propriété", k, "illisible :", str(e)[:80])


def graphe(ca):
    """Objet Dataflow embarqué dans l'asset de tissu (ou None)."""
    di = ca.get_editor_property("dataflow_instance")
    for k in ("dataflow_asset", "dataflow", "dataflow_graph"):
        try:
            g = di.get_editor_property(k)
            if g is not None:
                return g
        except Exception:
            pass
    log("champs du DataflowInstance :", [k for k in dir(di) if not k.startswith("_")])
    return None


def lire_graphe():
    ca = unreal.load_asset(f"{DOSSIER}/CA_Robe")
    g = graphe(ca)
    log("graphe :", g, g.get_path_name() if g else None)
    if g is not None:
        ok, v = dsl(DF, "GetGraphStructure", Graph=g.get_path_name())
        SORTIE.mkdir(parents=True, exist_ok=True)
        (SORTIE / "graphe_robe.json").write_text(v if isinstance(v, str) else json.dumps(v), encoding="utf-8")
    for t in ("FChaosClothAssetProceduralSelectionNode", "FChaosClothAssetCopySimulationToRenderMeshNode", "FChaosClothAssetSelectionToWeightMapNode", "FChaosClothAssetSimulationAnimDriveConfigNode", "FChaosClothAssetAttributeNode_v2", "FChaosClothAssetSimulationBackstopConfigNode", "FChaosClothAssetSimulationAerodynamicsConfigNode", "FChaosClothAssetSkinningBlendNode", "FChaosClothAssetProxyDeformerNode_v3", "FChaosClothAssetApplyProxyDeformerNode", "FChaosClothAssetMergeClothCollectionsNode_v2", "FChaosClothAssetSimulationDefaultConfigNode",
              "FChaosClothAssetStaticMeshImportNode_v2", "FChaosClothAssetTransferSkinWeightsNode", "FChaosClothAssetSetPhysicsAssetNode", "FChaosClothAssetSimulationDefaultConfigNode",
              "FChaosClothAssetSimulationMaxDistanceConfigNode", "FChaosClothAssetWeightMapNode", "FChaosClothAssetSimulationCollisionConfigNode", "FChaosClothAssetTerminalNode_v2",
              "FChaosClothAssetSelectionNode_v2", "FChaosClothAssetSimulationBendingConfigNode", "FChaosClothAssetSimulationStretchConfigNode", "FChaosClothAssetSimulationGravityConfigNode",
              "FChaosClothAssetSimulationDampingConfigNode", "FChaosClothAssetSimulationSolverConfigNode", "FChaosClothAssetSimulationLongRangeAttachmentConfigNode_v2",
              "FChaosClothAssetSimulationAnimDriveConfigNode", "FChaosClothAssetSimulationMassConfigNode", "FChaosClothAssetSelectionToWeightMapNode", "FChaosClothAssetSimulationSelfCollisionConfigNode_v2"):
        ok, v = dsl(DF, "GetNodeTypeSchema", TypeName=t)
        log("schéma", t, ok)
        (SORTIE / f"schema_{t}.json").write_text(v if isinstance(v, str) else json.dumps(v), encoding="utf-8")


def sonde_noeuds():
    ca = unreal.load_asset(f"{DOSSIER}/CA_Robe")
    g = graphe(ca)
    ns = []
    ok, v = dsl(DF, "AddNode", Graph=g.get_path_name(), TypeName="FChaosClothAssetSimulationGravityConfigNode", NodeName="SondeGravite", JsonParams="", X=0, Y=900)
    log("AddNode :", ok, str(v)[:300])
    ok2, v2 = dsl(DF, "GetNodeInfo", Node=str(v))
    log("GetNodeInfo (retour AddNode) :", ok2, str(v2)[:800].replace("\n", " "))
    base = g.get_path_name()
    for cand in ("TransferSkinWeights", "DataflowEdNode_0", "EdNode_TransferSkinWeights", "SimulationMaxDistanceConfig"):
        o = unreal.find_object(None, f"{base}.{cand}")
        log("find_object", cand, o)
        if o:
            ok3, v3 = dsl(DF, "GetNodeInfo", Node=o.get_path_name())
            log("   info", ok3, str(v3)[:400].replace("\n", " "))
    log("noeuds du graphe :", len(ns))
    for n in ns[:30]:
        log("  ", n.get_name(), n.get_path_name(), [k for k in dir(n) if "name" in k or "guid" in k][:12])
        ok, v = dsl(DF, "GetNodeInfo", Node=n.get_path_name())
        log("   info :", ok, str(v)[:500].replace("\n", " "))
        break
    for k in sorted(set(x.get_name() for x in ns)):
        pass
    log("noms :", [x.get_name() for x in ns])
    for a in AR.get_assets_by_path("/Game/MetaHumans/Common", recursive=True):
        if re.search("physics", str(a.asset_class_path.asset_name), re.I) or re.search("physics|PA_", str(a.asset_name), re.I):
            log("physique :", a.package_name)
    for a in AR.get_assets_by_path("/Game/Characters", recursive=True):
        if re.search("PhysicsAsset", str(a.asset_class_path.asset_name)):
            log("physique projet :", a.package_name)


def positions_maillage(sm):
    """Positions (cm) des sommets 3D du maillage statique, dans l'ordre des identifiants de sommet de sa description de maillage."""
    d = sm.get_static_mesh_description(0)
    n = d.get_vertex_count()
    pts = []
    for i in range(n):
        pts.append(d.get_vertex_position(unreal.VertexID(i)))
    return pts


def sonde_maillage():
    sm = unreal.load_asset(f"{DOSSIER}/Robe/SM_Robe")
    try:
        pts = positions_maillage(sm)
        log("sommets du maillage statique :", len(pts), "premiers :", [(round(p.x, 1), round(p.y, 1), round(p.z, 1)) for p in pts[:3]], "z max", max(p.z for p in pts))
    except Exception as e:
        log("description de maillage illisible :", str(e)[:200])
        log([k for k in dir(sm) if "descr" in k.lower() or "vert" in k.lower()])


SORTIE2 = Path(ENV.get("VC_ROBE2_DOSSIER") or SORTIE / "robe2")
SUFF = ENV.get("VC_ROBE2_SUFFIXE") or ""        # essai : écrit CA_Robe3<suffixe>, PA_Robe3<suffixe>, SM_Robe3_Jupe<suffixe>… sans toucher à la robe du jeu (voir essai_robe.py)
ROBE2 = f"{DOSSIER}/Robe2"
SM2 = {"jupe_rendu.fbx": "SM_Robe3_Jupe", "jupe_sim.fbx": "SM_Robe3_JupeSim", "haut_rendu.fbx": "SM_Robe2_Haut", "haut_sim.fbx": "SM_Robe2_HautSim"}


def sm2(fbx):
    n = SM2[fbx] + (SUFF if fbx.startswith("jupe") else "")
    return f"{ROBE2}/{n}.{n}"


def fabrique2():
    EAL.make_directory(ROBE2)
    for fbx, nom in SM2.items():
        o = importe_fbx(SORTIE2 / fbx, ROBE2, nom)
        if o is not None:
            b = o.get_bounds()
            log("limites", nom, "centre", b.origin, "demi-taille", b.box_extent)
    importe_texture(SORTIE2 / "T_Robe2_N.png", ROBE2, "T_Robe2_N", normales=True)


SM_ROBE = f"{DOSSIER}/Robe/SM_Robe.SM_Robe"
SM_CHAUSS = f"{DOSSIER}/Robe/SM_SandaleG.SM_SandaleG"
SM_CHAUSS_D = f"{DOSSIER}/Robe/SM_SandaleD.SM_SandaleD"
SM_DENTELLE = f"{DOSSIER}/Robe/SM_Dentelle.SM_Dentelle"
CORPS_REF = CORPS + ".SKM_MHC_Camille_BodyMesh"
PHYS_CAMILLE = f"{DOSSIER}/PA_Camille.PA_Camille"
PHYS = ENV.get("VC_ROBE_PHYS") or (PHYS_CAMILLE if EAL.does_asset_exist(f"{DOSSIER}/PA_Camille") else "/Game/Characters/UEFN_Mannequin/Rigs/PA_UEFN_Mannequin.PA_UEFN_Mannequin")


def cree_graphe_vide(nom, modele="/ChaosClothAsset/DF_StaticMeshClothTemplate.DF_StaticMeshClothTemplate"):
    chemin = f"{DOSSIER}/{nom}"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    ok, v = dsl(DF, "CreateDataflowCompatibleAssetFromTemplate", ClassName="ChaosClothAsset", Name=nom, Path=DOSSIER, TemplateId=modele)
    log("création", nom, ":", ok, v)
    if f"{chemin}." not in str(v):                           # l'ancien n'a pas pu être supprimé (encore référencé) : le moteur crée un autre nom et les réglages s'empileraient sur l'ancien graphe
        raise RuntimeError(f"{chemin} existe encore ; créé à la place : {v}. Fermer Unreal et retirer le fichier, ou choisir un autre nom (VC_ROBE2_NOM)")
    EAL.save_asset(chemin)
    return unreal.load_asset(chemin)


def maj(base, noeud, params):
    ok, v = dsl(DF, "UpdateNode", Node=f"{base}.{noeud}", JsonParams=json.dumps(params))
    log("UpdateNode", noeud, list(params), "->", ok, str(v)[:200] if not ok or v else "")
    return ok


def relie(base, de, pin_de, vers, pin_vers):
    ok, v = dsl(DF, "ConnectNodePins", FromNode=f"{base}.{de}", FromPin=pin_de, ToNode=f"{base}.{vers}", ToPin=pin_vers)
    log("relie", de, pin_de, "->", vers, pin_vers, ok, str(v)[:150] if not ok else "")


def delie(base, de, pin_de, vers, pin_vers):
    ok, v = dsl(DF, "DisconnectNodePins", FromNode=f"{base}.{de}", FromPin=pin_de, ToNode=f"{base}.{vers}", ToPin=pin_vers)
    log("délie", de, pin_de, "->", vers, pin_vers, ok, str(v)[:150] if not ok else "")


def construit_robe(nom="CA_Robe", sm_chemin=None, tout_fixe=False, mousseline=False, sm_rendu=None, portefeuille=False):
    """Asset de tissu Chaos d'après le graphe modèle (maillage statique simulé + maillage statique affiché, qui le suit par le déformeur de proxy par défaut).
    `portefeuille` : réglages de la robe portefeuille (crêpe de viscose, jupe en tube simulé, bande de taille cinématique, voir robe2_infos.json)."""
    sm_chemin = sm_chemin or SM_ROBE
    sm_rendu = sm_rendu or sm_chemin
    ca = cree_graphe_vide(nom)
    g = graphe(ca)
    base = g.get_path_name()
    sm = unreal.load_asset(sm_chemin)
    pts = positions_maillage(sm)
    try:
        if portefeuille:
            zt = float(json.loads((SORTIE2 / "robe2_infos.json").read_text(encoding="utf-8"))["cinematique_z_cm"]) + 0.6
        else:
            zt = float(json.loads((SORTIE / "robe_infos.json").read_text(encoding="utf-8"))["taille_z_cm"])
    except Exception:
        zt = float(ENV.get("VC_ROBE_TAILLE") or 108.0)
    fixes = [i for i, p in enumerate(pts) if tout_fixe or p.z >= zt - 0.6]
    doublure = []
    if mousseline and sm.get_static_mesh_description(0).get_polygon_group_count() > 1:   # sommets de la doublure (section 1), hors anneau de taille
        d = sm.get_static_mesh_description(0)
        fix = set(fixes)
        vs = set()
        for pg in d.get_polygon_group_polygons(unreal.PolygonGroupID(1)) if hasattr(unreal, "PolygonGroupID") else []:
            for v in d.get_polygon_vertices(pg):
                vs.add(int(v.id_value) if hasattr(v, "id_value") else int(v))
        doublure = sorted(vs - fix)
        log("sommets de la doublure :", len(doublure))
    log("sommets cinématiques (corsage, manches, anneau de taille) :", len(fixes), "sur", len(pts))
    maj(base, "StaticMesh_SIM", {"StaticMesh": sm_chemin})
    maj(base, "StaticMesh_Render", {"StaticMesh": sm_rendu})
    maj(base, "TransferSkinWeights", {"SkeletalMesh": f"{ROBE2}/SK_Robe3_Poids{SUFF}.SK_Robe3_Poids{SUFF}", "TransferMethod": "ClosestPointOnSurface"} if portefeuille else {"SkeletalMesh": CORPS_REF})
    pa_robe = "PA_Robe3" + (SUFF if EAL.does_asset_exist(f"{DOSSIER}/PA_Robe3{SUFF}") else "")
    phys = f"{DOSSIER}/{pa_robe}.{pa_robe}" if portefeuille and not ENV.get("VC_ROBE_PHYS") and EAL.does_asset_exist(f"{DOSSIER}/{pa_robe}") else PHYS
    maj(base, "SetPhysicsAsset", {"PhysicsAsset": phys})
    log("collisions :", phys)
    if mousseline:                                          # tissu très léger : peu rigide, peu lourd, prend l'air
        maj(base, "SimulationBendingConfig", {"BendingStiffness": {"Low": 0.04, "High": 0.04}, "BucklingStiffness": {"Low": 0.3, "High": 0.3}})
        maj(base, "SimulationMassConfig", {"DensityWeighted": {"Low": 0.07, "High": 0.07}})
        maj(base, "SimulationAerodynamicsConfig", {"Drag": {"Low": float(ENV.get("VC_ROBE_TRAINEE") or 0.35)}, "Lift": {"Low": float(ENV.get("VC_ROBE_PORTANCE") or 0.15)}})
        maj(base, "SimulationDampingConfig", {"DampingCoefficientWeighted": {"Low": 0.03, "High": 0.03}})
        maj(base, "SimulationCollisionConfig", {"CollisionThicknessImported": {"ImportedValue": float(ENV.get("VC_ROBE_EPAISSEUR") or 3.0)}, "bUseCCD": True})
        maj(base, "SimulationSolverConfig LOD0", {"NumIterations": int(ENV.get("VC_ROBE_ITER") or 3), "NumSubstepsImported": {"ImportedValue": int(ENV.get("VC_ROBE_SOUSPAS") or 2)}})
    if portefeuille:                                        # crêpe de viscose : tombe et flotte, ne garde pas une forme de cloche
        f = lambda k, d: float(ENV.get(k) or d)
        maj(base, "SimulationMassConfig", {"DensityWeighted": {"Low": f("VC_ROBE2_DENSITE", 0.14), "High": f("VC_ROBE2_DENSITE", 0.14)}})
        maj(base, "SimulationBendingConfig", {"BendingStiffness": {"Low": f("VC_ROBE2_FLEXION", 0.03), "High": f("VC_ROBE2_FLEXION", 0.03)},
                                              "BucklingStiffness": {"Low": f("VC_ROBE2_FLAMBAGE", 0.25), "High": f("VC_ROBE2_FLAMBAGE", 0.25)}})
        maj(base, "SimulationAerodynamicsConfig", {"Drag": {"Low": f("VC_ROBE2_TRAINEE", 0.2)}, "Lift": {"Low": f("VC_ROBE2_PORTANCE", 0.08)}})
        maj(base, "SimulationDampingConfig", {"DampingCoefficientWeighted": {"Low": f("VC_ROBE2_AMORTI", 0.05), "High": f("VC_ROBE2_AMORTI", 0.05)}})
        # bUseCCD : arrête seulement un sommet qui FRANCHIT une surface ; déjà dedans (deux capsules qui se chevauchent, départ trop près), il n'est plus jamais repoussé : les cuisses sortaient
        maj(base, "SimulationCollisionConfig", {"CollisionThicknessImported": {"ImportedValue": f("VC_ROBE2_EPAISSEUR", 1.0)}, "bUseCCD": ENV.get("VC_ROBE2_CCD") == "1",
                                                "FrictionCoefficientWeighted": {"Low": f("VC_ROBE2_FROTTEMENT", 0.1), "High": f("VC_ROBE2_FROTTEMENT", 0.1)}})
        maj(base, "SimulationSolverConfig LOD0", {"NumIterations": int(f("VC_ROBE2_ITER", 4)), "NumSubstepsImported": {"ImportedValue": int(f("VC_ROBE2_SOUSPAS", 3))}})
        maj(base, "SimulationLongRangeAttachmentConfig", {"TetherScale": {"Low": f("VC_ROBE2_TETHER", 1.03)}})
        # inertie : part du déplacement et de la rotation du corps ressentie par le tissu (retard de la jupe dans les virages)
        ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSimulationVelocityScaleConfigNode", NodeName="Inertie", X=3170, Y=700, JsonParams=json.dumps({
            "LinearVelocityScale": dict.fromkeys("XYZ", f("VC_ROBE2_INERTIE", 0.7)), "AngularVelocityScale": f("VC_ROBE2_ROTATION", 1.0),
            "bEnableLinearAccelerationClamping": True, "MaxLinearAcceleration": dict.fromkeys("XYZ", f("VC_ROBE2_ACCEL", 6000.0))}))
        log("AddNode Inertie :", ok, str(v)[:200])
        delie(base, "SimulationDampingConfig", "Collection", "SimulationSelfCollisionSpheresConfig", "Collection")
        relie(base, "SimulationDampingConfig", "Collection", "Inertie", "Collection")
        relie(base, "Inertie", "Collection", "SimulationSelfCollisionSpheresConfig", "Collection")
    if portefeuille:                                        # distance permise : carte `MaxDistance` portée par le tube (étape poids2) ; 0 = sommet tenu par les os
        delie(base, "TransferSkinWeights", "Collection", "WeightMap_MaxDistance", "Collection")
        delie(base, "WeightMap_MaxDistance", "Collection", "SimulationMaxDistanceConfig", "Collection")
        delie(base, "WeightMap_MaxDistance", "OutputName.StringValue", "SimulationMaxDistanceConfig", "MaxDistance.WeightMap")
        # butée : un sommet ne rentre pas de plus de VC_ROBE2_BUTEE cm vers le corps par rapport à la base portée par les os, qui contient les jambes
        ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSimulationBackstopConfigNode", NodeName="Butee", X=1000, Y=700, JsonParams=json.dumps({
            "BackstopDistance": {"Low": f("VC_ROBE2_BUTEE", 4.0), "High": f("VC_ROBE2_BUTEE", 4.0)}, "BackstopRadius": {"Low": 20.0, "High": 20.0}}))
        log("AddNode Butee :", ok, str(v)[:200])
        relie(base, "TransferSkinWeights", "Collection", "Butee", "Collection")
        relie(base, "Butee", "Collection", "SimulationMaxDistanceConfig", "Collection")
        ecart = f("VC_ROBE2_ECART", 17.0)
        maj(base, "SimulationMaxDistanceConfig", {"MaxDistance": {"Low": 0.0, "High": ecart, "WeightMap": "MaxDistance"}})
    else:
        ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSelectionNode_v2", NodeName="Cinematique", JsonParams=json.dumps({"OutputName": {"StringValue": "Cinematique"}, "Group": {"Name": "SimVertices3D"}, "Indices": fixes}), X=700, Y=700)
        log("AddNode Cinematique :", ok, str(v)[:200])
        carte = {"WeightMapName": "MaxDistance", "UnselectedValue": 1.0, "SelectedValue": 0.0}
        derniere = "Cinematique"
        if mousseline and doublure:                             # la doublure ne s'écarte que de 12 cm du corps ; la taille est cinématique (InKinematic) ; le voile est libre
            ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSelectionNode_v2", NodeName="Doublure", JsonParams=json.dumps({"OutputName": {"StringValue": "Doublure"}, "Group": {"Name": "SimVertices3D"}, "Indices": doublure}), X=850, Y=700)
            log("AddNode Doublure :", ok, str(v)[:200])
            carte = {"WeightMapName": "MaxDistance", "UnselectedValue": 1.0, "SelectedValue": 0.12}
            derniere = "Doublure"
        ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSelectionToWeightMapNode", NodeName="CarteDistance", JsonParams=json.dumps(carte), X=1000, Y=700)
        log("AddNode CarteDistance :", ok, str(v)[:200])
        delie(base, "TransferSkinWeights", "Collection", "WeightMap_MaxDistance", "Collection")
        delie(base, "WeightMap_MaxDistance", "Collection", "SimulationMaxDistanceConfig", "Collection")
        delie(base, "WeightMap_MaxDistance", "OutputName.StringValue", "SimulationMaxDistanceConfig", "MaxDistance.WeightMap")
        relie(base, "TransferSkinWeights", "Collection", "Cinematique", "Collection")
        if mousseline and doublure:
            relie(base, "Cinematique", "Collection", "Doublure", "Collection")
        if mousseline or portefeuille:
            relie(base, "Cinematique", "OutputName.StringValue", "SimulationMaxDistanceConfig", "InKinematic.StringValue")
        relie(base, derniere, "Collection", "CarteDistance", "Collection")
        relie(base, derniere, "OutputName.StringValue", "CarteDistance", "SelectionName")
        relie(base, "CarteDistance", "Collection", "SimulationMaxDistanceConfig", "Collection")
        relie(base, "CarteDistance", "WeightMapName", "SimulationMaxDistanceConfig", "MaxDistance.WeightMap")
    EAL.save_asset(f"{DOSSIER}/{nom}")
    ca = unreal.load_asset(f"{DOSSIER}/{nom}")
    try:
        r = unreal.DataflowBlueprintLibrary.regenerate_asset_from_dataflow(ca)
        log("regenerate_asset_from_dataflow", nom, "->", r)
    except Exception as e:
        log("regenerate_asset_from_dataflow a échoué :", str(e)[:300])
    EAL.save_asset(f"{DOSSIER}/{nom}")
    log("méthodes utiles de l'asset :", [k for k in dir(ca) if re.search("build|bake|dataflow|material|lod|mesh|skeleton|physics", k, re.I)])
    ok, v = dsl(DF, "GetGraphStructure", Graph=base)
    (SORTIE / f"graphe_{nom}_apres.json").write_text(v if isinstance(v, str) else json.dumps(v), encoding="utf-8")


def cree_materiau(nom, couleur, rugosite, tissu=False):
    chemin = f"{DOSSIER}/Robe/{nom}"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    m = AT.create_asset(nom, f"{DOSSIER}/Robe", unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 0)
    c.set_editor_property("constant", unreal.LinearColor(*couleur, 1.0))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 200)
    r.set_editor_property("r", rugosite)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("two_sided", True)
    if tissu:
        try:
            m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLOTH)
            f = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, 400)
            f.set_editor_property("constant", unreal.LinearColor(couleur[0] * 1.6 + 0.02, couleur[1] * 1.6 + 0.02, couleur[2] * 1.6 + 0.04, 1.0))
            mel.connect_material_property(f, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
            cl = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -500, 600)
            cl.set_editor_property("r", 0.55)
            mel.connect_material_property(cl, "", unreal.MaterialProperty.MP_CUSTOM_DATA0)
        except Exception as e:
            log("modèle de nuance tissu non réglé :", str(e)[:120])
    usages(m)
    mel.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def lin(r, g, b):
    def c(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b))


def noeud(m, cls, x, y, **props):
    n = unreal.MaterialEditingLibrary.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def lie(a, sortie, b, entree):
    unreal.MaterialEditingLibrary.connect_material_expressions(a, sortie, b, entree)


def motif_dentelle(m, K=14.0):
    """Masque de dentelle guipure : fleurs à pétales reliées par un filet en croix, petites fleurs aux coins des mailles. UV en mètres : une maille fait 1/K m (7 cm).
    Bords doux (gain 24) pour limiter le scintillement ; la maquette du motif est calculée hors Unreal (blender/robe_camille.py ne s'en sert pas)."""
    E = unreal
    X = {"x": 0}

    def N(cls, *ins, noms=("A", "B"), **props):
        X["x"] += 1
        n = noeud(m, cls, -1800 + 120 * (X["x"] % 14), -600 + 90 * (X["x"] // 14), **props)
        for i, e in enumerate(ins):
            lie(e, "", n, noms[i] if len(ins) > 1 or noms[0] != "A" else "")
        return n

    def un(cls, e, **p):            # nœud à une seule entrée (entrée sans nom)
        n = noeud(m, cls, -1800 + 120 * (X["x"] % 14), -600 + 90 * (X["x"] // 14), **p)
        X["x"] += 1
        lie(e, "", n, "")
        return n

    def bi(cls, a_, b_, **p):       # deux entrées A et B
        n = noeud(m, cls, -1800 + 120 * (X["x"] % 14), -600 + 90 * (X["x"] // 14), **p)
        X["x"] += 1
        lie(a_, "", n, "A"); lie(b_, "", n, "B")
        return n

    def mul(a_, c):
        n = noeud(m, E.MaterialExpressionMultiply, -1800 + 120 * (X["x"] % 14), -600 + 90 * (X["x"] // 14), const_b=c)
        X["x"] += 1
        lie(a_, "", n, "A")
        return n

    def add(a_, c):
        n = noeud(m, E.MaterialExpressionAdd, -1800 + 120 * (X["x"] % 14), -600 + 90 * (X["x"] // 14), const_b=c)
        X["x"] += 1
        lie(a_, "", n, "A")
        return n

    def sat(a_):
        return un(E.MaterialExpressionSaturate, a_)

    def flocon(x, y, R, A, n_p, trou):
        """Fleur à n_p pétales, rayon moyen R, centre ajouré."""
        r = un(E.MaterialExpressionSquareRoot, bi(E.MaterialExpressionAdd, bi(E.MaterialExpressionMultiply, x, x), bi(E.MaterialExpressionMultiply, y, y)))
        th = noeud(m, E.MaterialExpressionArctangent2, -1000, -700 + 90 * X["x"] % 600)
        X["x"] += 1
        lie(y, "", th, "Y"); lie(x, "", th, "X")
        pet = add(mul(un(E.MaterialExpressionCosine, mul(th, float(n_p)), period=6.283185), A), R)                # R + A cos(n theta)
        plein = sat(mul(bi(E.MaterialExpressionSubtract, pet, r), 24.0))
        centre = sat(mul(add(mul(r, -1.0), trou), 24.0))                                                     # 1 dans le trou central
        return bi(E.MaterialExpressionMultiply, plein, un(E.MaterialExpressionOneMinus, centre))

    tc = noeud(m, E.MaterialExpressionTextureCoordinate, -2000, 0)
    u = noeud(m, E.MaterialExpressionComponentMask, -1900, -100, r=True, g=False, b=False, a=False); lie(tc, "", u, "")
    v = noeud(m, E.MaterialExpressionComponentMask, -1900, 100, r=False, g=True, b=False, a=False); lie(tc, "", v, "")
    a_, b_ = mul(u, K), mul(v, K)
    x = add(un(E.MaterialExpressionFrac, a_), -0.5)
    y = add(un(E.MaterialExpressionFrac, b_), -0.5)
    x2 = add(un(E.MaterialExpressionFrac, add(a_, 0.5)), -0.5)
    y2 = add(un(E.MaterialExpressionFrac, add(b_, 0.5)), -0.5)
    grande = flocon(x, y, 0.27, 0.14, 7, 0.07)
    petite = flocon(x2, y2, 0.20, 0.05, 8, 0.04)
    d1 = un(E.MaterialExpressionAbs, bi(E.MaterialExpressionSubtract, x, y))
    d2 = un(E.MaterialExpressionAbs, bi(E.MaterialExpressionAdd, x, y))
    dm = bi(E.MaterialExpressionMin, d1, d2)
    filet = sat(mul(add(mul(dm, -1.0), 0.085), 24.0))
    return bi(E.MaterialExpressionMax, bi(E.MaterialExpressionMax, grande, petite), filet)


def materiau_vide(nom):
    chemin = f"{DOSSIER}/Robe/{nom}"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    return AT.create_asset(nom, f"{DOSSIER}/Robe", unreal.Material, unreal.MaterialFactoryNew())


def usages(m):
    """Un matériau d'objet animé doit déclarer ces usages, sinon le jeu le remplace par le matériau par défaut (gris)."""
    for k in ("used_with_skeletal_mesh", "used_with_clothing", "used_with_morph_targets", "used_with_nanite"):
        try:
            m.set_editor_property(k, True if k != "used_with_nanite" else False)
        except Exception as e:
            log("usage", k, "non réglé :", str(e)[:80])


def termine(m):
    usages(m)
    unreal.MaterialEditingLibrary.recompile_material(m)
    EAL.save_loaded_asset(m)


def materiau_dentelle(nom, couleur, masque):
    """Dentelle guipure : boléro = masque d'opacité ajouré (peau visible à travers) ; bustier = opaque, fils plus clairs que le fond."""
    m = materiau_vide(nom)
    mel = unreal.MaterialEditingLibrary
    op = motif_dentelle(m)
    c = noeud(m, unreal.MaterialExpressionConstant3Vector, 100, -300, constant=unreal.LinearColor(*couleur, 1.0))
    if masque:
        m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property("opacity_mask_clip_value", 0.5)
        mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
        mel.connect_material_property(op, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    else:
        k = noeud(m, unreal.MaterialExpressionMultiply, 350, 100, const_b=0.35); lie(op, "", k, "A")
        k2 = noeud(m, unreal.MaterialExpressionAdd, 500, 100, const_b=0.65); lie(k, "", k2, "A")
        cc = noeud(m, unreal.MaterialExpressionMultiply, 650, -100); lie(c, "", cc, "A"); lie(k2, "", cc, "B")
        mel.connect_material_property(cc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    r = noeud(m, unreal.MaterialExpressionConstant, 100, -150, r=0.52)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("two_sided", True)
    termine(m)
    return m


def materiaux():
    EAL.make_directory(f"{DOSSIER}/Robe")
    turquoise = lin(79, 184, 204)                      # #4FB8CC, tissu du modèle donné
    m_mous = cree_materiau("M_Robe", turquoise, 0.55)                                 # mousseline
    m_doub = cree_materiau("M_Doublure", tuple(c * 0.85 for c in turquoise), 0.72)
    m_sand = cree_materiau("M_Chaussures", lin(226, 200, 170), 0.40)                  # cuir crème / nude
    m_corsage = materiau_dentelle("M_DentelleCorsage", turquoise, False)
    m_bolero = materiau_dentelle("M_DentelleBolero", turquoise, True)
    for chemin, ms in ((SM_ROBE, (m_mous, m_doub)), (SM_DENTELLE, (m_corsage, m_bolero)), (SM_CHAUSS, (m_sand,)), (SM_CHAUSS_D, (m_sand,))):
        sm = unreal.load_asset(chemin)
        for i, m in enumerate(ms):
            if i < len(sm.static_materials):
                sm.set_material(i, m)
        EAL.save_loaded_asset(sm)
    log("matériaux posés")


def materiau_robe2():
    """Crêpe turquoise de la robe portefeuille : modèle de nuance tissu (reflet velouté en lisière), carte de normales d'origine (tissage), aucune émission
    (l'éclairage cuit par Sketchfab et l'occlusion d'origine ne sont pas repris : la robe bouge)."""
    EAL.make_directory(ROBE2)
    chemin = f"{ROBE2}/M_Robe2"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    m = AT.create_asset("M_Robe2", ROBE2, unreal.Material, unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary
    teinte = lin(*[int(x) for x in (ENV.get("VC_ROBE2_TEINTE") or "36,138,152").split(",")])     # turquoise profond et doux
    c = noeud(m, unreal.MaterialExpressionVectorParameter, -600, -200, parameter_name="Teinte", default_value=unreal.LinearColor(*teinte, 1.0))
    mel.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    tex = unreal.load_asset(f"{ROBE2}/T_Robe2_N")
    if tex is not None:
        t = noeud(m, unreal.MaterialExpressionTextureSample, -900, 200, texture=tex, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        k = noeud(m, unreal.MaterialExpressionScalarParameter, -900, 420, parameter_name="ForceNormales", default_value=0.8)
        plat = noeud(m, unreal.MaterialExpressionConstant3Vector, -900, 100, constant=unreal.LinearColor(0.0, 0.0, 1.0, 1.0))
        fl = noeud(m, unreal.MaterialExpressionLinearInterpolate, -600, 250)
        lie(plat, "", fl, "A")
        lie(t, "RGB", fl, "B")
        lie(k, "", fl, "Alpha")
        mel.connect_material_property(fl, "", unreal.MaterialProperty.MP_NORMAL)
    r = noeud(m, unreal.MaterialExpressionScalarParameter, -600, 0, parameter_name="Rugosite", default_value=0.78)
    mel.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    sp = noeud(m, unreal.MaterialExpressionConstant, -600, 80, r=0.35)
    mel.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
    m.set_editor_property("two_sided", True)
    try:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLOTH)
        fz = noeud(m, unreal.MaterialExpressionVectorParameter, -600, 500, parameter_name="Velours",
                   default_value=unreal.LinearColor(min(1, teinte[0] * 2.2 + 0.04), min(1, teinte[1] * 1.8 + 0.05), min(1, teinte[2] * 1.8 + 0.06), 1.0))
        mel.connect_material_property(fz, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        cl = noeud(m, unreal.MaterialExpressionScalarParameter, -600, 650, parameter_name="Tissu", default_value=0.45)
        mel.connect_material_property(cl, "", unreal.MaterialProperty.MP_CUSTOM_DATA0)
    except Exception as e:
        log("modèle de nuance tissu non réglé :", str(e)[:120])
    termine(m)
    for fbx in SM2:
        sm = unreal.load_asset(sm2(fbx))
        if sm is not None:
            for i in range(len(sm.static_materials)):
                sm.set_material(i, m)
            EAL.save_loaded_asset(sm)
    log("matériau M_Robe2 :", teinte)
    return m


BP_CAMILLE = "/Game/MetaHumans/MHC_Camille/BP_MHC_Camille"
PARTS1 = (("Robe", "CA_Robe"), ("Dentelle", "CA_Dentelle"))
MATS1 = {"Robe": ("Robe/M_Robe", "Robe/M_Doublure"), "Dentelle": ("Robe/M_DentelleCorsage", "Robe/M_DentelleBolero")}
PARTS2 = (("Robe", "CA_Robe3"),)       # le corsage et les manches sont un maillage de peau (composant « Haut », étape haut4), plus un tissu
MATS2 = {"Robe": ("Robe2/M_Robe2",)}
PARTS, MATS = (PARTS1, MATS1) if ENV.get("VC_ROBE_MODELE") == "1" else (PARTS2, MATS2)
SANDALES = (("SandaleG", SM_CHAUSS, "foot_l"), ("SandaleD", SM_CHAUSS_D, "foot_r"))


def composants(bp):
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        res[str(lib.get_variable_name(d))] = (h, lib.get_object_for_blueprint(d, bp))
    return res, ss, lib


def simule():
    """Étape `simuler` : met la jupe `CA_Robe3` et le corps sans peau cachée dans BP_MHC_Camille et rend sa simulation à la jupe (voir `branche`), sans rien rebrancher d'autre.
    `VC_ROBE_ANCIENNE=1` remet la jupe du 20/12 (`CA_Robe2`, portée par les os) et le corps entier."""
    ancienne = ENV.get("VC_ROBE_ANCIENNE") == "1"
    bp = unreal.load_asset(BP_CAMILLE)
    comp, _ss, _lib = composants(bp)
    c = comp["Robe"][1]
    c.set_editor_property("asset", unreal.load_asset(f"{DOSSIER}/{'CA_Robe2' if ancienne else 'CA_Robe3'}"))
    c.set_editor_property("bind_to_leader_component", ancienne)
    c.set_material(0, unreal.load_asset(f"{DOSSIER}/{MATS2['Robe'][0]}"))
    corps = comp["Body"][1]
    corps.set_editor_property("skeletal_mesh_asset", unreal.load_asset(CORPS if ancienne else f"{ROBE2}/SKM_Camille_Habillee"))
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    comp, _ss, _lib = composants(bp)
    c = comp["Robe"][1]
    log("Robe :", c.get_editor_property("asset").get_name(), "; liée au meneur", c.get_editor_property("bind_to_leader_component"), "; simulation", c.get_editor_property("enable_simulation"),
        "; téléportation au-delà de", c.get_editor_property("teleport_distance_threshold"), "cm ; corps", comp["Body"][1].get_editor_property("skeletal_mesh_asset").get_name())


def branche():
    """Composants de tissu `Robe` et `Chaussures` sur le corps du MetaHuman assemblé (BP_MHC_Camille) ; le BeginPlay les met à la pose du corps (pose maîtresse)."""
    bp = unreal.load_asset(BP_CAMILLE)
    if bp is None:
        raise RuntimeError("BP_MHC_Camille introuvable : assembler d'abord (heros.py)")
    comp, ss, lib = composants(bp)
    log("composants de BP_MHC_Camille :", sorted(comp))
    for nom, asset in PARTS:
        if nom not in comp:
            params = unreal.AddNewSubobjectParams(parent_handle=comp["Body"][0], new_class=unreal.ChaosClothComponent, blueprint_context=bp)
            h, raison = ss.add_new_subobject(params)
            log("ajout", nom, ":", raison)
            ss.rename_subobject(h, nom)
            comp, ss, lib = composants(bp)
        c = comp[nom][1]
        ca = unreal.load_asset(f"{DOSSIER}/{asset}")
        c.set_editor_property("asset", ca)
        # Surtout pas True : ce réglage remplace la simulation par celle du composant meneur ; le corps n'étant pas un tissu, la jupe était calculée puis jetée (19 au 23/12)
        c.set_editor_property("bind_to_leader_component", False)
        if nom != "Robe":                                       # corsage et manches entièrement attachés aux os : les simuler doublait le coût du tissu pour rien (P2)
            c.set_editor_property("enable_simulation", False)
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        for i, nm in enumerate(MATS[nom]):
            mat = unreal.load_asset(f"{DOSSIER}/{nm}")
            if mat is not None and i < c.get_num_materials():
                c.set_material(i, mat)                      # le matériau n'est pas repris du maillage statique : on le force sur le composant
        log("composant", nom, ":", c.get_editor_property("asset"), [str(x) for x in c.get_materials()])
    # sandales : maillages statiques rigides collés aux os des pieds (le tissu cinématique ne suivait pas les pieds) ; transformation relative = inverse de la pose de repos de l'os
    if "Chaussures" in comp:
        try:
            ok = ss.delete_subobject(comp["Body"][0], comp["Chaussures"][0], bp)
            log("ancien composant Chaussures supprimé :", ok)
        except Exception as e:
            log("suppression de Chaussures impossible :", str(e)[:120])
        comp, ss, lib = composants(bp)
    corps_sk = unreal.load_asset(CORPS)
    acteur = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0))
    mesh_c = acteur.get_editor_property("skeletal_mesh_component")
    mesh_c.set_skinned_asset_and_update(corps_sk)
    repos = {}
    for _n, _sm, os_ in SANDALES:
        repos[os_] = mesh_c.get_socket_transform(os_, unreal.RelativeTransformSpace.RTS_COMPONENT)
        log("pose de repos", os_, repos[os_].translation, repos[os_].rotation.rotator())
    acteur.destroy_actor()
    for nom, smc, os_ in SANDALES:
        if nom not in comp:
            params = unreal.AddNewSubobjectParams(parent_handle=comp["Body"][0], new_class=unreal.StaticMeshComponent, blueprint_context=bp)
            h, raison = ss.add_new_subobject(params)
            log("ajout", nom, ":", raison)
            ss.rename_subobject(h, nom)
            comp, ss, lib = composants(bp)
        c = comp[nom][1]
        c.set_editor_property("static_mesh", unreal.load_asset(smc))
        c.set_material(0, unreal.load_asset(f"{DOSSIER}/Robe/M_Chaussures"))
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        c.set_cast_shadow(True)
        inv = repos[os_].inverse()
        c.set_editor_property("relative_location", inv.translation)
        c.set_editor_property("relative_rotation", inv.rotation.rotator())
        c.set_editor_property("relative_scale3d", inv.scale3d)
        log("sandale", nom, "-> os", os_, "relatif", inv.translation, inv.rotation.rotator())
    if hasattr(unreal, "WindDirectionalSourceComponent"):          # souffle léger permanent autour de Camille (le tissu Chaos lit le vent du monde)
        comp, ss, lib = composants(bp)
        if "Vent" not in comp:
            params = unreal.AddNewSubobjectParams(parent_handle=comp["Root"][0], new_class=unreal.WindDirectionalSourceComponent, blueprint_context=bp)
            h, raison = ss.add_new_subobject(params)
            log("ajout Vent :", raison)
            ss.rename_subobject(h, "Vent")
            comp, ss, lib = composants(bp)
        w = comp["Vent"][1]
        for k, v in (("strength", float(ENV.get("VC_VENT_FORCE") or 0.5)), ("speed", float(ENV.get("VC_VENT_VITESSE") or 0.6)), ("min_gust_amount", 0.1), ("max_gust_amount", 0.6)):
            try:
                w.set_editor_property(k, v)
            except Exception as e:
                log("vent", k, "non réglé :", str(e)[:80])
        w.set_editor_property("point_wind", False)
        try:
            w.set_editor_property("relative_rotation", unreal.Rotator(0, 0, 35.0))
        except Exception as e:
            log("rotation du vent non réglée :", str(e)[:80])
        log("vent :", w.get_editor_property("strength"), w.get_editor_property("speed"))
    L.compile_blueprint(bp)
    base_bp = """(event `self.ReceiveBeginPlay`
  (`SkinnedMeshComponent.SetLeaderPoseComponent` :`self` (`self.Robe`) :`NewLeaderBoneComponent` (`self.Body`) :`bForceUpdate` false)
  (`SkinnedMeshComponent.SetLeaderPoseComponent` :`self` (`self.%s`) :`NewLeaderBoneComponent` (`self.Body`) :`bForceUpdate` false)
%s)
"""
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    ok = False
    for regle in ('"KeepRelative"',):
        attaches = "".join('  (`SceneComponent.K2_AttachToComponent` :`self` (`self.%s`) :`Parent` (`self.Body`) :`SocketName` "%s" :`LocationRule` %s :`RotationRule` %s :`ScaleRule` %s :`bWeldSimulatedBodies` false)\n' % (n, os_, regle, regle, regle) for n, _sm, os_ in SANDALES)
        ok, v = dsl("BlueprintToolsets.BlueprintDslToolset", "Write", AssetPath=f"{BP_CAMILLE}.BP_MHC_Camille", Dsl=base_bp % ("Dentelle" if PARTS is PARTS1 else "Haut", attaches), Scope="")
        log("BeginPlay (règle", regle, ") :", ok, str(v)[:300].replace("\n", " "))
        if ok:
            break
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)


def physique():
    """Physics Asset du corps de Camille (capsules sur tous les os) : le tissu de la jupe collisionne dessus (le projet n'avait que celui du mannequin)."""
    corps = unreal.load_asset(CORPS)
    chemin = f"{DOSSIER}/PA_Camille"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    r = sub.create_physics_asset_at_path(corps, chemin, False)
    log("PA_Camille :", r)
    pa = unreal.load_asset(chemin)
    if pa is None:
        raise RuntimeError("PA_Camille non créé")
    EAL.save_loaded_asset(pa)


MAINS = {"hand_l": 4.5, "hand_r": 4.5}


def copie_de(source, chemin):
    """Copie d'un asset, ou la copie déjà faite : la supprimer échoue sans bruit tant qu'un tissu s'en sert, et la copie suivante aussi."""
    o = unreal.load_asset(chemin) if EAL.does_asset_exist(chemin) else EAL.duplicate_asset(source, chemin)
    if o is None:
        raise RuntimeError(f"copie impossible : {source} -> {chemin}")
    return o


def physique_jupe():
    """`PA_Robe3` : ce que la jupe touche, et rien d'autre : bassin, deux capsules coniques par cuisse, deux du genou à la cheville (ajustées à la peau par `blender/robe2_camille.py`,
    `robe2_infos.json`), une par main. Copie de `PA_Camille` dont les formes sont remplacées ; les autres os restent sans forme."""
    chemin = f"{DOSSIER}/PA_Robe3{SUFF}"
    pa = copie_de(f"{DOSSIER}/PA_Camille", chemin)
    acteur = unreal.EditorLevelLibrary.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0))
    comp = acteur.get_editor_property("skeletal_mesh_component")
    comp.set_skinned_asset_and_update(unreal.load_asset(CORPS))
    formes = {}
    for c in json.loads((SORTIE2 / "robe2_infos.json").read_text(encoding="utf-8"))["capsules"]:
        t = comp.get_socket_transform(c["os"], unreal.RelativeTransformSpace.RTS_COMPONENT)       # pose de repos
        a, b = (unreal.MathLibrary.inverse_transform_location(t, unreal.Vector(*c[k])) for k in ("p0", "p1"))
        axe = a - b
        rot = unreal.MathLibrary.make_rot_from_z(axe)
        m = (a + b) * 0.5
        formes.setdefault(c["os"], []).append(
            f"(Center=(X={m.x:.3f},Y={m.y:.3f},Z={m.z:.3f}),Rotation=(Pitch={rot.pitch:.3f},Yaw={rot.yaw:.3f},Roll={rot.roll:.3f}),Radius0={c['r0']},Radius1={c['r1']},Length={axe.length():.3f})")
    acteur.destroy_actor()
    gardes = []
    for b in unreal.ObjectIterator(unreal.BodySetup):
        if b.get_outer() != pa:
            continue
        os_ = str(b.get_editor_property("bone_name"))
        g = unreal.KAggregateGeom()
        if os_ in formes:
            g.import_text("(TaperedCapsuleElems=(%s))" % ",".join(formes.pop(os_)))
        elif os_ in MAINS:
            sp = b.get_editor_property("agg_geom").export_text().split("SphylElems=(")[1].split("),ConvexElems")[0]
            g.import_text("(SphylElems=(%s))" % re.sub(r"Radius=[0-9.]+", f"Radius={MAINS[os_]}", sp))
        b.set_editor_property("agg_geom", g)
        if os_ in MAINS or "Radius0" in g.export_text():
            gardes.append((os_, g.export_text().count("Radius")))
    log("PA_Robe3" + SUFF, ": formes", gardes, "; os sans corps :", list(formes))
    EAL.save_asset(chemin, only_if_is_dirty=False)


def gs_lit(maillage, squelettique=False, lod=0):
    """Copie d'un maillage dans un DynamicMesh de Geometry Script ; rend le maillage et la position de ses sommets."""
    dm = unreal.DynamicMesh()
    f = unreal.GeometryScript_AssetUtils
    o = unreal.GeometryScriptCopyMeshFromAssetOptions()
    q = unreal.GeometryScriptMeshReadLOD(lod_index=lod) if squelettique or lod else unreal.GeometryScriptMeshReadLOD()
    (f.copy_mesh_from_skeletal_mesh if squelettique else f.copy_mesh_from_static_mesh_v2)(maillage, dm, o, q)
    l = unreal.GeometryScript_MeshQueries.get_all_vertex_positions(dm, False)
    l = l[1] if isinstance(l[0], unreal.DynamicMesh) else l[0]
    return dm, list(unreal.GeometryScript_List.convert_vector_list_to_array(l))


def gs_carte(dm, nom, valeurs):
    f = unreal.GeometryScript_WeightMaps
    h = f.find_or_add_mesh_weight_map(dm, nom)
    h = h[1] if isinstance(h, tuple) else h
    f.set_mesh_weight_map_values(dm, unreal.GeometryScript_List.convert_array_to_scalar_list(valeurs), h, False)


def poids2():
    """Étape `poids2`, après `jupe2` : cartes de poids écrites DANS le tube simulé, et `SK_Robe3_Poids`, le même tube pondéré sur le bassin et les jambes (source des poids de la jupe).
    À l'import le moteur renumérote les sommets du tube (parcours des triangles) : une sélection par numéros, comme celle qui tenait la taille jusqu'au 23/12, prenait des sommets au hasard ;
    un attribut porté par le maillage, lui, suit chaque sommet."""
    import importlib
    import sys
    if str(PROJET.parent / "scripts") not in sys.path:
        sys.path.insert(0, str(PROJET.parent / "scripts"))
    import robe_poids
    importlib.reload(robe_poids)
    sm = unreal.load_asset(sm2("jupe_sim.fbx"))
    dm, pts = gs_lit(sm)
    gs_carte(dm, "MaxDistance", [robe_poids.distance(p.z) for p in pts])
    ecrit = unreal.GeometryScriptCopyMeshToAssetOptions()
    unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dm, sm, ecrit, unreal.GeometryScriptMeshWriteLOD())
    EAL.save_loaded_asset(sm)
    log("carte MaxDistance :", len(pts), "sommets, dont tenus", sum(robe_poids.distance(p.z) <= 0 for p in pts))
    chemin = f"{ROBE2}/SK_Robe3_Poids{SUFF}"
    sk = copie_de(CORPS, chemin)
    B = unreal.GeometryScript_BoneWeights
    corps, _ = gs_lit(unreal.load_asset(CORPS), True)
    B.copy_bones_from_mesh(corps, dm)
    B.mesh_create_bone_weights(dm, True)
    os_ = {}
    for o in robe_poids.OS:
        v = B.get_bone_index(dm, o)
        os_[o] = [x for x in (v if isinstance(v, tuple) else (v,)) if isinstance(x, int) and not isinstance(x, bool)][0]
    corps_pts = gs_lit(unreal.load_asset(CORPS), True)[1]
    cherche = proches([(q.x, q.y, q.z) for q in corps_pts], 3.0)
    ceinture = 0
    for i, p in enumerate(pts):
        base = {os_[o]: w for o, w in zip(robe_poids.OS, robe_poids.poids(p.x, p.y, p.z))}
        t = robe_poids.lisse(robe_poids.TAILLE_BAS, robe_poids.TAILLE_HAUT, p.z)
        if t > 0:                                   # à la ceinture, la jupe plie avec le buste comme le corsage (jour à la taille quand elle se penchait)
            v = B.get_vertex_bone_weights(corps, cherche(p.x, p.y, p.z))
            v = next(x for x in v if isinstance(x, unreal.Array)) if isinstance(v, tuple) else v
            base = {k: (1 - t) * w for k, w in base.items()}
            for q in v:
                base[q.bone_index] = base.get(q.bone_index, 0.0) + t * q.weight
            ceinture += 1
        l = sorted(((w, k) for k, w in base.items() if w > 0.001), reverse=True)[:8]
        s = sum(w for w, _k in l)
        B.set_vertex_bone_weights(dm, i, [unreal.GeometryScriptBoneWeight(bone_index=k, weight=w / s) for w, k in l])
    log("ceinture : poids du corps sur", ceinture, "sommets")
    unreal.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(dm, sk, ecrit, unreal.GeometryScriptMeshWriteLOD())
    EAL.save_loaded_asset(sk)
    log("source des poids :", chemin, os_, "sommets", len(gs_lit(sk, True)[1]))


def proches(points, pas=2.0):
    """Recherche du point le plus proche (grille) : rend une fonction (x, y, z) -> indice."""
    grille = {}
    cl = lambda x, y, z: (int(x // pas), int(y // pas), int(z // pas))
    for i, (x, y, z) in enumerate(points):
        grille.setdefault(cl(x, y, z), []).append((x, y, z, i))

    def cherche(x, y, z):
        k = cl(x, y, z)
        for r in (1, 2, 4, 8):
            v = range(-r, r + 1)
            l = [q for a in v for b in v for c in v for q in grille.get((k[0] + a, k[1] + b, k[2] + c), ())]
            if l:
                return min(l, key=lambda q: (q[0] - x) ** 2 + (q[1] - y) ** 2 + (q[2] - z) ** 2)[3]
        raise RuntimeError(f"aucun point près de {x:.1f} {y:.1f} {z:.1f}")
    return cherche


def indice_os(dm, nom):
    v = unreal.GeometryScript_BoneWeights.get_bone_index(dm, nom)
    return [x for x in (v if isinstance(v, tuple) else (v,)) if isinstance(x, int) and not isinstance(x, bool)][0]


HAUT4 = f"{ROBE2}/SKM_Camille_Haut"


def haut4():
    """Étape `haut4`, après `blender/robe2_haut.py` : corsage et manches en maillage de peau `SKM_Camille_Haut` (poids du corps lissés, coutures fermées), à la place du
    tissu `CA_Robe2Haut` dont le maillage simulé, troué, déchirait l'affichage à l'épaule, aux coudes et au dos."""
    d = json.loads((SORTIE2 / "haut_poids.json").read_text(encoding="utf-8"))
    sm = importe_fbx(SORTIE2 / "haut_peau.fbx", ROBE2, "SM_Robe4_Haut")
    mat = unreal.load_asset(f"{ROBE2}/M_Robe2")
    for i in range(len(sm.static_materials)):
        sm.set_material(i, mat)
    EAL.save_loaded_asset(sm)
    dm, pts = gs_lit(sm)
    origine = unreal.load_asset(CORPS)
    corps, _ = gs_lit(origine, True)
    B = unreal.GeometryScript_BoneWeights
    B.copy_bones_from_mesh(corps, dm)
    B.mesh_create_bone_weights(dm, True)
    os_ = {}
    cherche = proches([tuple(v[:3]) for v in d["sommets"]])
    loin = 0.0
    for i, p in enumerate(pts):
        v = d["sommets"][cherche(p.x, p.y, p.z)]
        loin = max(loin, abs(v[0] - p.x) + abs(v[1] - p.y) + abs(v[2] - p.z))
        l = []
        for k in range(3, len(v), 2):
            j = int(v[k])
            if j not in os_:
                os_[j] = indice_os(dm, d["os"][j])
            l.append(unreal.GeometryScriptBoneWeight(bone_index=os_[j], weight=v[k + 1]))
        B.set_vertex_bone_weights(dm, i, l)
    log("poids du haut :", len(pts), "sommets,", len(os_), "os ; écart de position max", round(loin, 3), "cm")
    if loin > 0.2:
        raise RuntimeError("haut_peau.fbx et haut_poids.json ne se correspondent pas")
    if EAL.does_asset_exist(HAUT4):        # garde les os de l'asset en place ; pour les refaire, retirer le fichier Unreal fermé
        sk = unreal.load_asset(HAUT4)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(dm, sk, unreal.GeometryScriptCopyMeshToAssetOptions(), unreal.GeometryScriptMeshWriteLOD())
    else:
        o = unreal.GeometryScriptCreateNewSkeletalMeshAssetOptions()
        o.set_editor_property("use_mesh_bone_proportions", True)      # os du corps de Camille, pas ceux du squelette commun : sinon le haut se détache d'elle
        unreal.GeometryScript_NewAssetUtils.create_new_skeletal_mesh_asset_from_mesh(dm, origine.get_editor_property("skeleton"), HAUT4, o)
        sk = unreal.load_asset(HAUT4)
    mats = list(sk.get_editor_property("materials"))
    for m in mats:
        m.set_editor_property("material_interface", mat)
    sk.set_editor_property("materials", mats)
    EAL.save_loaded_asset(sk)
    log("haut :", HAUT4, "sommets", len(gs_lit(sk, True)[1]), "matériaux", len(mats))


def haut_bp():
    """Composant `Haut` (maillage de peau qui suit le corps) dans BP_MHC_Camille, à la place du tissu `Dentelle`. Le BeginPlay est relu et seul le nom change."""
    bp = unreal.load_asset(BP_CAMILLE)
    comp, ss, lib = composants(bp)
    if "Haut" not in comp:
        params = unreal.AddNewSubobjectParams(parent_handle=comp["Body"][0], new_class=unreal.SkeletalMeshComponent, blueprint_context=bp)
        h, raison = ss.add_new_subobject(params)
        log("ajout Haut :", raison)
        ss.rename_subobject(h, "Haut")
        comp, ss, lib = composants(bp)
    c = comp["Haut"][1]
    c.set_editor_property("skeletal_mesh_asset", unreal.load_asset(HAUT4))
    c.set_material(0, unreal.load_asset(f"{DOSSIER}/{MATS2['Robe'][0]}"))
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    c.set_editor_property("use_attach_parent_bound", True)
    L.compile_blueprint(bp)
    ok, texte = dsl("BlueprintToolsets.BlueprintDslToolset", "Read", AssetPath=f"{BP_CAMILLE}.BP_MHC_Camille", Scope="")
    if isinstance(texte, dict):
        texte = texte.get("dsl", "")
    log("BeginPlay actuel :", ok, str(texte).replace("\n", " / "))
    if "self.Dentelle" in str(texte):
        ok, v = dsl("BlueprintToolsets.BlueprintDslToolset", "Write", AssetPath=f"{BP_CAMILLE}.BP_MHC_Camille", Dsl=str(texte).replace("self.Dentelle", "self.Haut"), Scope="")
        log("BeginPlay avec Haut :", ok, str(v)[:300].replace("\n", " "))
        if not ok:
            raise RuntimeError("BeginPlay non réécrit : composant Dentelle gardé")
        L.compile_blueprint(bp)
        comp, ss, lib = composants(bp)
    if "Dentelle" in comp:
        log("composant Dentelle retiré :", ss.delete_subobject(comp["Body"][0], comp["Dentelle"][0], bp))
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    comp, _ss, _lib = composants(bp)
    log("composants :", sorted(comp))


def corps2():
    """Étape `corps2` : `SKM_Camille_Habillee`, copie du corps du MetaHuman sans la peau que la robe cache (`corps_masque.json`, écrit par `blender/robe2_masque.py`) : rien ne peut plus traverser à la taille, aux hanches ni sous le corsage.
    Le corps d'origine n'est pas modifié ; squelette, matériaux et niveaux de détail sont gardés."""
    caches = json.loads((SORTIE2 / "corps_masque.json").read_text(encoding="utf-8"))["caches"]
    pas, grille = 3.0, {}
    chemin = f"{ROBE2}/SKM_Camille_Habillee"
    sk, origine = copie_de(CORPS, chemin), unreal.load_asset(CORPS)
    sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    cl = lambda p: (int(p[0] // pas), int(p[1] // pas), int(p[2] // pas))
    vus = {(round(x, 1), round(y, 1), round(z, 1)) for x, y, z in caches}
    proche = lambda p: any((round(p.x + a, 1), round(p.y + b, 1), round(p.z + c, 1)) in vus for a in (-0.04, 0.04) for b in (-0.04, 0.04) for c in (-0.04, 0.04))
    _dm, ref = gs_lit(origine, True, 0)
    etat0 = [proche(p) for p in ref]
    for p, h in zip(ref, etat0):
        grille.setdefault(cl((p.x, p.y, p.z)), []).append((p.x, p.y, p.z, h))

    def masque(p):                                          # niveaux simplifiés : état du sommet le plus proche du niveau 0
        k = cl((p.x, p.y, p.z))
        l = [q for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) for q in grille.get((k[0] + a, k[1] + b, k[2] + c), ())]
        return min(l, key=lambda q: (q[0] - p.x) ** 2 + (q[1] - p.y) ** 2 + (q[2] - p.z) ** 2)[3] if l else False
    Q, LI = unreal.GeometryScript_MeshQueries, unreal.GeometryScript_List
    for lod in range(sub.get_lod_count(origine)):
        dm, pts = gs_lit(origine, True, lod)
        h = etat0 if lod == 0 else [masque(p) for p in pts]
        tris = Q.get_all_triangle_indices(dm, False)
        tris = LI.convert_triangle_list_to_array(next(x for x in tris if isinstance(x, unreal.GeometryScriptTriangleList)))
        ote = [i for i, t in enumerate(tris) if min(t.x, t.y, t.z) >= 0 and h[t.x] and h[t.y] and h[t.z]]
        unreal.GeometryScript_MeshEdits.delete_triangles_from_mesh(dm, LI.convert_array_to_index_list(ote, unreal.GeometryScriptIndexType.TRIANGLE))
        w = unreal.GeometryScriptMeshWriteLOD()
        w.set_editor_property("lod_index", lod)
        unreal.GeometryScript_AssetUtils.copy_mesh_to_skeletal_mesh(dm, sk, unreal.GeometryScriptCopyMeshToAssetOptions(), w)
        log("corps habillé, niveau", lod, ": sommets", len(pts), "cachés", sum(h), "; triangles ôtés", len(ote), "sur", len(tris))
    EAL.save_loaded_asset(sk)


def main():
    if ENV.get("VC_ROBE_SONDE") == "1":
        sonde()
        return
    if "jupe3" in ETAPES:
        ETAPES.extend(("physique2", "jupe2", "poids2", "construire2jupe"))
    if "exporter" in ETAPES:
        exporter()
    if "visage" in ETAPES:
        exporte_visage()
    if "fabriquer2" in ETAPES:
        fabrique2()
    if "materiaux2" in ETAPES:
        materiau_robe2()
    if "physique2" in ETAPES:
        physique_jupe()
    if "jupe2" in ETAPES:                                       # seulement la jupe, affichée et simulée (après un changement de tube, d'ampleur ou de capsules)
        for fbx in ("jupe_sim.fbx", "jupe_rendu.fbx"):
            sm = importe_fbx(SORTIE2 / fbx, ROBE2, SM2[fbx] + SUFF)
            for i in range(len(sm.static_materials)):
                sm.set_material(i, unreal.load_asset(f"{ROBE2}/M_Robe2"))
            EAL.save_loaded_asset(sm)
    if "corps2" in ETAPES:
        corps2()
    if "poids2" in ETAPES:
        poids2()
    if "construire2" in ETAPES or "construire2jupe" in ETAPES:
        construit_robe((ENV.get("VC_ROBE2_NOM") or "CA_Robe3") + SUFF, sm2("jupe_sim.fbx"), sm_rendu=sm2("jupe_rendu.fbx"), portefeuille=True)
    if "construire2" in ETAPES:
        construit_robe("CA_Robe2Haut", sm2("haut_sim.fbx"), sm_rendu=sm2("haut_rendu.fbx"), tout_fixe=True)
    if "haut4" in ETAPES:
        haut4()
    if "haut4bp" in ETAPES:
        haut_bp()
    if "brancher2" in ETAPES:
        haut_bp()                  # le composant Haut doit exister avant le BeginPlay
        branche()
    if "simuler" in ETAPES:
        simule()
    if "fabriquer" in ETAPES:
        fabrique()
    if "physique" in ETAPES:
        physique()
    if "materiaux" in ETAPES:
        materiaux()
    if "brancher" in ETAPES:
        branche()
    if "construire" in ETAPES:
        construit_robe("CA_Robe", SM_ROBE, mousseline=True)
        construit_robe("CA_Dentelle", SM_DENTELLE, tout_fixe=True)
    if "maillage" in ETAPES:
        sonde_maillage()
    if "noeuds" in ETAPES:
        sonde_noeuds()
    if "graphe" in ETAPES:
        lire_graphe()


try:
    main()
except Exception:
    import traceback
    log("ERREUR", traceback.format_exc().replace("\n", " | "))
if ENV.get("VC_ROBE_QUITTER") == "1":
    unreal.SystemLibrary.execute_console_command(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), "QUIT_EDITOR")
