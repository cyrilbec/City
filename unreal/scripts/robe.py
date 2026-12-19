"""Robe de Camille (chantier 6) : robe classique modélisée par script (`blender/robe_camille.py`), simulée en Chaos Cloth (jupe), qui suit le corps du MetaHuman.

Le Core Data n'a pas de robe : on la fabrique. Chaîne :
  1. `exporter`  : exporte le corps de Camille (maillage squelettique du MetaHuman assemblé) en FBX dans `out/camille/` (mesure pour Blender) ;
  2. Blender (hors Unreal) : `blender.exe -b -P blender/robe_camille.py` ajuste la robe sur ce corps -> `out/camille/robe.fbx` (corsage et manches suivent le corps, jupe libre) ;
  3. `importer`  : importe la robe et les chaussures, crée l'asset de tissu Chaos (`/Game/Camille/CA_Robe`) : graphe Dataflow, poids de distance maximale de la jupe, collisions ;
  4. `brancher`  : composant `Robe` (ChaosClothComponent) sur le promeneur, qui suit le corps de Camille (pose maître) ; `VC_ROBE_RETIRER=1` l'enlève.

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
    robe = importe_fbx(SORTIE / "robe.fbx", f"{DOSSIER}/Robe", "SM_Robe")
    chaus = importe_fbx(SORTIE / "chaussures.fbx", f"{DOSSIER}/Robe", "SM_Chaussures")
    for o in (robe, chaus):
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


SM_ROBE = f"{DOSSIER}/Robe/SM_Robe.SM_Robe"
SM_CHAUSS = f"{DOSSIER}/Robe/SM_Chaussures.SM_Chaussures"
CORPS_REF = CORPS + ".SKM_MHC_Camille_BodyMesh"
PHYS = ENV.get("VC_ROBE_PHYS") or "/Game/Characters/UEFN_Mannequin/Rigs/PA_UEFN_Mannequin.PA_UEFN_Mannequin"


def cree_graphe_vide(nom, modele="/ChaosClothAsset/DF_StaticMeshClothTemplate.DF_StaticMeshClothTemplate"):
    chemin = f"{DOSSIER}/{nom}"
    if EAL.does_asset_exist(chemin):
        EAL.delete_asset(chemin)
    ok, v = dsl(DF, "CreateDataflowCompatibleAssetFromTemplate", ClassName="ChaosClothAsset", Name=nom, Path=DOSSIER, TemplateId=modele)
    log("création", nom, ":", ok, v)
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


def construit_robe(nom="CA_Robe", sm_chemin=None, tout_fixe=False):
    sm_chemin = sm_chemin or SM_ROBE
    ca = cree_graphe_vide(nom)
    g = graphe(ca)
    base = g.get_path_name()
    sm = unreal.load_asset(sm_chemin)
    pts = positions_maillage(sm)
    zt = float(ENV.get("VC_ROBE_TAILLE") or 108.0)
    fixes = [i for i, p in enumerate(pts) if tout_fixe or p.z >= zt - 0.6]
    log("sommets cinématiques (corsage, manches, anneau de taille) :", len(fixes), "sur", len(pts))
    maj(base, "StaticMesh_SIM", {"StaticMesh": sm_chemin})
    maj(base, "StaticMesh_Render", {"StaticMesh": sm_chemin})
    maj(base, "TransferSkinWeights", {"SkeletalMesh": CORPS_REF})
    maj(base, "SetPhysicsAsset", {"PhysicsAsset": PHYS})
    ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSelectionNode_v2", NodeName="Cinematique", JsonParams=json.dumps({"OutputName": {"StringValue": "Cinematique"}, "Group": {"Name": "SimVertices3D"}, "Indices": fixes}), X=700, Y=700)
    log("AddNode Cinematique :", ok, str(v)[:200])
    ok, v = dsl(DF, "AddNode", Graph=base, TypeName="FChaosClothAssetSelectionToWeightMapNode", NodeName="CarteDistance", JsonParams=json.dumps({"WeightMapName": "MaxDistance", "UnselectedValue": 1.0, "SelectedValue": 0.0}), X=1000, Y=700)
    log("AddNode CarteDistance :", ok, str(v)[:200])
    delie(base, "TransferSkinWeights", "Collection", "WeightMap_MaxDistance", "Collection")
    delie(base, "WeightMap_MaxDistance", "Collection", "SimulationMaxDistanceConfig", "Collection")
    delie(base, "WeightMap_MaxDistance", "OutputName.StringValue", "SimulationMaxDistanceConfig", "MaxDistance.WeightMap")
    relie(base, "TransferSkinWeights", "Collection", "Cinematique", "Collection")
    relie(base, "Cinematique", "Collection", "CarteDistance", "Collection")
    relie(base, "Cinematique", "OutputName.StringValue", "CarteDistance", "SelectionName")
    relie(base, "CarteDistance", "Collection", "SimulationMaxDistanceConfig", "Collection")
    relie(base, "CarteDistance", "WeightMapName", "SimulationMaxDistanceConfig", "MaxDistance.WeightMap")
    EAL.save_asset(f"{DOSSIER}/{nom}")
    ca = unreal.load_asset(f"{DOSSIER}/{nom}")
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
    mel.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def lin(r, g, b):
    def c(x):
        x /= 255.0
        return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
    return (c(r), c(g), c(b))


def materiaux():
    EAL.make_directory(f"{DOSSIER}/Robe")
    m1 = cree_materiau("M_Robe", lin(28, 44, 86), 0.82, tissu=True)          # bleu marine
    m2 = cree_materiau("M_Chaussures", lin(205, 178, 142), 0.45)              # cuir beige
    for chemin, m in ((SM_ROBE, m1), (SM_CHAUSS, m2)):
        sm = unreal.load_asset(chemin)
        sm.set_material(0, m)
        EAL.save_loaded_asset(sm)
    log("matériaux posés")


BP_CAMILLE = "/Game/MetaHumans/MHC_Camille/BP_MHC_Camille"
PARTS = (("Robe", "CA_Robe"), ("Chaussures", "CA_Chaussures"))


def composants(bp):
    ss = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    res = {}
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        res[str(lib.get_variable_name(d))] = (h, lib.get_object_for_blueprint(d, bp))
    return res, ss, lib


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
        try:
            c.set_editor_property("bind_to_leader_component", True)
        except Exception as e:
            log("bind_to_leader_component :", str(e)[:100])
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        log("composant", nom, ":", c.get_editor_property("asset"))
    L.compile_blueprint(bp)
    dsl_bp = """(event `self.ReceiveBeginPlay`
  (`SkinnedMeshComponent.SetLeaderPoseComponent` (`self.Robe`) :`InLeaderPoseComponent` (`self.Body`) :`bForceUpdate` false)
  (`SkinnedMeshComponent.SetLeaderPoseComponent` (`self.Chaussures`) :`InLeaderPoseComponent` (`self.Body`) :`bForceUpdate` false))
"""
    ok, v = dsl("BlueprintToolsets.BlueprintDslToolset", "Write", AssetPath=f"{BP_CAMILLE}.BP_MHC_Camille", Dsl=dsl_bp, Scope="")
    log("BeginPlay écrit :", ok, str(v)[:1200].replace("\n", " "))
    L.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)


def main():
    if ENV.get("VC_ROBE_SONDE") == "1":
        sonde()
        return
    if "exporter" in ETAPES:
        exporter()
    if "fabriquer" in ETAPES:
        fabrique()
    if "materiaux" in ETAPES:
        materiaux()
    if "brancher" in ETAPES:
        branche()
    if "construire" in ETAPES:
        construit_robe()
        construit_robe("CA_Chaussures", SM_CHAUSS, tout_fixe=True)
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
