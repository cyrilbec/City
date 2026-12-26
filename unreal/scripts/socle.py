"""Grande carte : matériaux, maillages et niveau /Game/Monde/L_Monde, d'après out/carte/socle (tools/socle_export.py, socle_maillages.py).

    python tools/socle.py --unreal          (prend les verrous, lance ceci, les rend)

À la main, sous verrou_ue et verrou :
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/socle.py -AllowCommandletRendering
    VC_SOCLE=materiaux,formes,maillages,niveau,controles (défaut : tout) ; VC_SOCLE_BLOCS=V21,W21 : seulement ces blocs.
Captures aux points fixes de data/carte/socle.json (fenêtre) : UnrealEditor.exe VieuxCarre.uproject /Game/Monde/L_Monde "-ExecCmds=py .../socle.py" avec VC_SOCLE=captures.

JAMAIS ESSAYÉ DANS UNREAL au 26/12/2026 : écrit d'après importer.py et montagne.py, à essayer d'abord sur quelques blocs.

Incrémental : out/carte/socle/ue_etat.json garde l'empreinte de chaque maillage importé et de chaque bloc posé.
Le niveau Vieux Carré n'est pas modifié : il est inséré comme niveau instancié, à l'origine. Ne touche à rien hors de /Game/Monde.
"""
import hashlib
import json
import math
import os
import shutil
import time
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parents[2]
PROJET = RACINE / "unreal" / "VieuxCarre"
SOCLE = RACINE / "out" / "carte" / "socle"
DONNEES = RACINE / "data" / "carte"
JEU, MAT, SM = "/Game/Monde", "/Game/Monde/Materiaux", "/Game/Monde/Maillages"
NIVEAU = JEU + "/L_Monde"
EAL, MEL, AT = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary, unreal.AssetToolsHelpers.get_asset_tools()
ENV = os.environ
T0 = time.time()
ETAPES = [e for e in (ENV.get("VC_SOCLE") or "materiaux,formes,maillages,ville,niveau,controles").split(",") if e]
CASE_CM, PORTEE_CM = 12800.0, 38400.0            # grille de streaming de la ville (le Vieux Carré instancié la garde telle quelle)
CHOIX = [b for b in (ENV.get("VC_SOCLE_BLOCS") or "").split(",") if b]
ECHECS = []


def log(*a):
    unreal.log_warning("[socle] " + " ".join(map(str, a)) + f" ({time.time() - T0:.0f} s)")


def lire(f, defaut=None):
    f = Path(f)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


MAN = lire(SOCLE / "manifeste.json")
CAT = lire(DONNEES / "catalogue_modeles.json")["modeles"]
CFG = lire(DONNEES / "socle.json")
ETAT = lire(SOCLE / "ue_etat.json", {"maillages": {}, "formes": {}, "blocs": {}})
R = MAN["repere"]


def note_etat():
    (SOCLE / "ue_etat.json").write_text(json.dumps(ETAT), encoding="utf-8")


def ue(x, y, z):
    """Coordonnées de la carte (m) -> monde Unreal (cm). L'origine et les axes d'Unreal restent ceux du Vieux Carré."""
    c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
    dx, dy = x - R["c_carte"][0], y - R["c_carte"][1]
    u, v = R["c_ville"][0] + c * dx - s * dy, R["c_ville"][1] + s * dx + c * dy
    return unreal.Vector(100 * u, -100 * v, 100 * z)


def cap_ue(cap):
    return unreal.Rotator(roll=0, pitch=0, yaw=math.degrees(R["theta"] - cap))


# ------------------------------------------------------------------ matériaux simples (aucune texture : aucun téléchargement)
# couleurs des 9 couches du sol, dans l'ordre du manifeste ; les textures viendront par zone (data/carte/profils)
SOL = [(0.055, 0.095, 0.022), (0.05, 0.038, 0.018), (0.12, 0.082, 0.047), (0.11, 0.10, 0.09), (0.30, 0.235, 0.125), (0.035, 0.035, 0.02),
       (0.70, 0.73, 0.78), (0.20, 0.155, 0.045), (0.09, 0.078, 0.07)]
PROV = {"bois": (0.28, 0.17, 0.08), "brique": (0.32, 0.09, 0.05), "pierre": (0.3, 0.29, 0.27), "metal": (0.16, 0.17, 0.18),
        "tole": (0.05, 0.06, 0.08), "verre": (0.45, 0.6, 0.62), "ceramique": (0.55, 0.3, 0.16), "tissu": (0.55, 0.5, 0.38),
        "vegetal": (0.07, 0.17, 0.04), "caoutchouc": (0.02, 0.02, 0.02), "aucune": (1.0, 0.0, 1.0)}


def expr(m, classe, x, y, **props):
    e = MEL.create_material_expression(m, classe, x, y)
    for k, v in props.items():
        e.set_editor_property(k, v)
    return e


def maitre(nom, **props):
    ch = f"{MAT}/{nom}"
    if EAL.does_asset_exist(ch) and not ENV.get("VC_FORCER_MAT"):
        return None
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m


def uni(nom, couleur, rugosite=0.8):
    m = maitre(nom, used_with_nanite=True, used_with_instanced_static_meshes=True)
    if m is None:
        return
    c = expr(m, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(*couleur, 1))
    r = expr(m, unreal.MaterialExpressionConstant, -400, 200, r=rugosite)
    MEL.connect_material_property(c, "", unreal.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)


# bruit de valeur à une échelle donnée (mètres), éteint quand il devient plus fin que le pixel ; rend une valeur entre -1 et 1
BRUIT = ("float2 u=q/(E); float2 g=floor(u), f=frac(u); f=f*f*(3-2*f);\n"
         " float4 h=frac(sin(float4(dot(g,float2(127.1,311.7)),dot(g+float2(1,0),float2(127.1,311.7)),"
         "dot(g+float2(0,1),float2(127.1,311.7)),dot(g+float2(1,1),float2(127.1,311.7))))*43758.5453);\n"
         " float att=saturate(1-length(fwidth(u))*1.2);\n"
         " float n=att*(lerp(lerp(h.x,h.y,f.x),lerp(h.z,h.w,f.x),f.y)-0.5)*2;")


def bruit(nom, echelle):
    return "float %s; { %s %s=n; }\n" % (nom, BRUIT.replace("(E)", "%.3f" % echelle), nom)


def materiaux():
    m = maitre("M_SocleSol", used_with_nanite=True)
    if m is not None:
        uvs = [expr(m, unreal.MaterialExpressionTextureCoordinate, -1800, 200 * k, coordinate_index=k + 1) for k in range(4)]
        code = "float w[9]; w[1]=a.x; w[2]=a.y; w[3]=b.x; w[4]=b.y; w[5]=c.x; w[6]=c.y; w[7]=d.x; w[8]=d.y;\n"
        code += "w[0]=saturate(1-(w[1]+w[2]+w[3]+w[4]+w[5]+w[6]+w[7]+w[8]));\n"
        code += "float3 k[9]={" + ",".join("float3(%.3f,%.3f,%.3f)" % c for c in SOL) + "};\n"
        code += "float2 q=pos.xy*0.01;\n"                   # mètres
        code += "".join(bruit(n, e) for n, e in (("n40", 40.0), ("n8", 7.0), ("n2", 1.7), ("n05", 0.45), ("n01", 0.11)))
        # touffes d'herbe qui mordent sur la terre, et herbe jaunie par plaques
        code += "float t=w[2]*saturate((n2*0.6+n8*0.6+n05*0.4)*2.0)*0.75; w[2]-=t; w[0]+=t;\n"
        code += "float3 r=0; for(int i=0;i<9;i++) r+=w[i]*k[i];\n"
        code += "r+=w[0]*saturate(n8*1.5+n40)*float3(0.045,0.028,-0.002);\n"
        code += "r=lerp(r, r*saturate(teinte*2.2), 0.35*(1-w[6]));\n"
        code += "float v=0.22*n40+0.16*n8+0.18*n2+0.22*n05+0.34*n01;\n"
        code += "return max(r*(1+v*(1-0.8*w[6])),0);"
        noms = ("a", "b", "c", "d", "teinte", "pos")

        def noeud(code, y, entrees):
            n = expr(m, unreal.MaterialExpressionCustom, -900, y, code=code, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
            l = []
            for nom in entrees:
                e = unreal.CustomInput()
                e.set_editor_property("input_name", nom)
                l.append(e)
            n.set_editor_property("inputs", l)
            return n

        n = noeud(code, 0, noms)
        vc = expr(m, unreal.MaterialExpressionVertexColor, -1800, 900)
        for k, nom in enumerate(("a", "b", "c", "d")):
            MEL.connect_material_expressions(uvs[k], "", n, nom)
        MEL.connect_material_expressions(vc, "", n, "teinte")
        wp = expr(m, unreal.MaterialExpressionWorldPosition, -1800, 1100)
        MEL.connect_material_expressions(wp, "", n, "pos")
        # relief du grain (mottes, cailloux) : normale tirée de la pente du même bruit à 1,7 m, 45 cm et 11 cm
        relief = "float2 q0=pos.xy*0.01; float2 pente=0;\n"
        for ech, haut in ((1.7, 0.05), (0.45, 0.025), (0.11, 0.008)):
            relief += ("{ float c[3]; float2 dec[3]={float2(0,0),float2(%.3f,0),float2(0,%.3f)};\n for(int i=0;i<3;i++){ float2 q=q0+dec[i]; "
                       % (ech / 8, ech / 8)) + BRUIT.replace("(E)", "%.3f" % ech) + " c[i]=n; }\n" + \
                      " pente+=float2(c[1]-c[0],c[2]-c[0])*%.4f; }\n" % (haut / (ech / 8))
        relief += "return normalize(float3(-pente.x,-pente.y,1));"
        nn = noeud(relief, 500, ("pos",))
        MEL.connect_material_expressions(wp, "", nn, "pos")
        r = expr(m, unreal.MaterialExpressionConstant, -400, 300, r=0.95)
        sp = expr(m, unreal.MaterialExpressionConstant, -400, 420, r=0.15)     # le sol nu ne brille pas
        MEL.connect_material_property(n, "", unreal.MaterialProperty.MP_BASE_COLOR)
        MEL.connect_material_property(nn, "", unreal.MaterialProperty.MP_NORMAL)
        MEL.connect_material_property(r, "", unreal.MaterialProperty.MP_ROUGHNESS)
        MEL.connect_material_property(sp, "", unreal.MaterialProperty.MP_SPECULAR)
        MEL.recompile_material(m)
        EAL.save_loaded_asset(m)
    uni("M_SocleEau", (0.015, 0.06, 0.075), 0.08)
    for nom, c in PROV.items():
        uni("M_prov_" + nom, c)
    log("matériaux prêts")


def materiau_de(emplacement):
    if emplacement.startswith("socle_sol"):
        return unreal.load_asset(MAT + "/M_SocleSol")
    if emplacement.startswith("socle_eau"):
        return unreal.load_asset(MAT + "/M_SocleEau")
    if emplacement.startswith("prov_"):
        return unreal.load_asset(MAT + "/M_" + emplacement.split(".")[0])
    return None


# ------------------------------------------------------------------ import
def importe(fichier, dossier, nom, nanite=True, sol=False):
    exec_import = {}
    src = (RACINE / "unreal" / "scripts" / "importer.py").read_text(encoding="utf-8")
    exec_import["unreal"] = unreal
    exec(src[src.index("def options_fbx"):src.index("def norm(")], exec_import)
    exec_import["import_fbx_propre"](f"{dossier}/{nom}")
    t = unreal.AssetImportTask()
    ui = exec_import["options_fbx"]()
    ui.static_mesh_import_data.set_editor_property("build_nanite", nanite)
    for k, v in (("filename", str(fichier)), ("destination_path", dossier), ("destination_name", nom), ("automated", True),
                 ("replace_existing", True), ("save", False), ("options", ui)):
        t.set_editor_property(k, v)
    AT.import_asset_tasks([t])
    mesh = unreal.load_asset(f"{dossier}/{nom}")
    if mesh is None:
        ECHECS.append("import " + nom)
        return False
    # aucun réglage qui reconstruise le maillage (une reconstruction de tuile de sol prend autant que son import) :
    # la collision de repli par défaut suit le relief à 1 cm près (essai sur 225 points : médiane 0,2 cm, au plus 6 cm)
    muet = unreal.PropertyAccessChangeNotifyMode.NEVER
    emplacements = mesh.get_editor_property("static_materials")
    for sm in emplacements:
        m = materiau_de(str(sm.get_editor_property("imported_material_slot_name")))
        if m:
            sm.set_editor_property("material_interface", m)
    mesh.set_editor_property("static_materials", emplacements, muet)
    corps = mesh.get_editor_property("body_setup")
    if corps and sol:                                      # le terrain se heurte par ses triangles
        corps.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE, muet)
    nan = mesh.get_editor_property("nanite_settings")
    if nan.get_editor_property("enabled") != nanite:       # normalement déjà réglé par les options d'import
        nan.set_editor_property("enabled", nanite)
        mesh.set_editor_property("nanite_settings", nan)
    EAL.save_loaded_asset(mesh)
    return True


def formes():
    memo = lire(SOCLE / "formes.json", {})
    n = 0
    for nom, e in CAT.items():
        if e["categorie"] == "a_classer":
            continue
        if e.get("fichier"):
            f = RACINE / e["fichier"]
            cle = "modele:%s:%d" % (e["fichier"], f.stat().st_mtime_ns if f.exists() else 0)
        else:
            f = SOCLE / "formes" / f"SM_prov_{nom}.fbx"
            cle = memo.get(nom, "")
        if not f.exists():
            ECHECS.append("forme absente : " + nom)
            continue
        if ETAT["formes"].get(nom) == cle and EAL.does_asset_exist(f"{SM}/Modeles/SM_{nom}"):
            continue
        if importe(f, SM + "/Modeles", "SM_" + nom, nanite=e["categorie"] != "vegetation" or bool(e.get("fichier"))):
            ETAT["formes"][nom] = cle
            n += 1
    note_etat()
    log("modèles importés :", n)


def priorite(ident):
    """Les blocs proches de la ville et des points de vue d'abord."""
    b = MAN["blocs"].get(ident)
    if not b:
        return 1e9
    x, y = (b["boite"][0] + b["boite"][2]) / 2, (b["boite"][1] + b["boite"][3]) / 2
    return min(math.hypot(x - px, y - py) for px, py in [R["c_carte"]] + [v["xy"] for v in CFG["vues"]])


MEMO_M = lire(SOCLE / "maillages.json", {})


def maillages_prets(ident):
    return all(ETAT["maillages"].get(f"{ident}/{p}") == MEMO_M[f"{ident}/{p}"]["empreinte"]
               for p in ("terrain", "eau") if f"{ident}/{p}" in MEMO_M)


def maillages():
    memo = lire(SOCLE / "maillages.json", {})
    n = 0
    limite = time.time() + 60.0 * float(ENV.get("VC_SOCLE_MINUTES") or 1e6)     # durée limite : on reprend au lancement suivant
    for cle, info in sorted(memo.items(), key=lambda c: (priorite(c[0].split("/")[0]), c[0])):
        ident, partie = cle.split("/")
        if CHOIX and ident not in CHOIX:
            continue
        if time.time() > limite:
            log("durée limite atteinte : relancer la même commande pour continuer")
            break
        nom = "SM_%s_%s" % (partie, ident.replace("-", "m"))
        if ETAT["maillages"].get(cle) == info["empreinte"] and EAL.does_asset_exist(f"{SM}/Blocs/{nom}"):
            continue
        if importe(SOCLE / "fbx" / f"{nom}.fbx", SM + "/Blocs", nom, nanite=partie == "terrain", sol=partie == "terrain"):
            ETAT["maillages"][cle] = info["empreinte"]
            n += 1
        if n and n % 40 == 0:
            note_etat()
            unreal.SystemLibrary.collect_garbage()
            log("maillages importés :", n)
    note_etat()
    log("maillages importés :", n)


# ------------------------------------------------------------------ le Vieux Carré sans son décor lointain
VILLE_COPIE = JEU + "/L_VieuxCarre_Monde"


def empreinte_ville(source):
    d = PROJET / "Content" / "__ExternalActors__" / source.replace("/Game/", "")
    l = sorted((str(f.relative_to(d)), f.stat().st_size) for f in d.rglob("*.uasset"))
    return hashlib.sha1(json.dumps(l).encode()).hexdigest()[:16]


def ville():
    """Copie de L_VieuxCarre sans ses lointains (sol à 14 km, faubourgs, arbres) qui recouvriraient la grande carte.
    Le niveau d'origine n'est pas enregistré ; aucun maillage n'est réimporté. Refaite quand la ville a changé."""
    v = CFG["vieux_carre"]
    if not v["actif"]:
        return
    cle = empreinte_ville(v["niveau"])
    if ETAT.get("ville") == cle and EAL.does_asset_exist(VILLE_COPIE):
        log("Vieux Carré : copie à jour")
        return
    x0, y0, x1, y1 = v["emprise_terre"]
    E = (100 * x0, -100 * y1, 100 * x1, -100 * v["emprise_eau"][1])          # cm Unreal (y vers le sud)

    def garde(d):
        nom = str(d.get_editor_property("label"))
        if nom.startswith("M_loin") or "HLODLayer" in nom:
            return False
        b = d.get_editor_property("bounds")
        cx, cy = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2
        dehors = not (E[0] <= cx <= E[2] and E[1] <= cy <= E[3])
        if nom.startswith("U_sol"):                    # les grandes plaques du sol et du fleuve (plus de 5 km) restent chez la ville
            return max(b.max.x - b.min.x, b.max.y - b.min.y) <= 500000 and not dehors
        if nom.startswith("M_"):
            return not dehors
        return True

    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if ETAT.get("ville_source") != cle or not EAL.does_asset_exist(VILLE_COPIE):
        if EAL.does_asset_exist(VILLE_COPIE):
            EAL.delete_asset(VILLE_COPIE)
        for d in ("__ExternalActors__", "__ExternalObjects__"):
            shutil.rmtree(PROJET / "Content" / d / VILLE_COPIE.replace("/Game/", ""), ignore_errors=True)
        les.load_level(v["niveau"])                      # « enregistrer sous » : l'original n'est ni modifié ni enregistré
        monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        if not unreal.EditorLoadingAndSavingUtils.save_map(monde, VILLE_COPIE):
            ECHECS.append("copie du Vieux Carré non enregistrée")
            return
        ETAT["ville_source"] = cle
        note_etat()
        log("Vieux Carré copié")
    n = supprime_acteurs(VILLE_COPIE, garde)
    log("Vieux Carré (copie) : acteurs retirés", n, "; restent", len(descs_du_niveau()))
    ETAT["ville"] = cle
    note_etat()


def descs_du_niveau():
    d = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    return d[-1] if isinstance(d, tuple) else d


# ------------------------------------------------------------------ niveau
def acteurs():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def bp_instances():
    chemin = JEU + "/BP_SocleInstances"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    f = unreal.BlueprintFactory()
    f.set_editor_property("parent_class", unreal.Actor)
    bp = AT.create_asset("BP_SocleInstances", JEU, unreal.Blueprint, f)
    sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    p = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.HierarchicalInstancedStaticMeshComponent, blueprint_context=bp)
    h, _ = sub.add_new_subobject(p)
    sub.rename_subobject(h, "Instances")
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    EAL.save_loaded_asset(bp)
    return bp


def objet(mesh, lieu, rotation):
    """Acteur maillage (spawn_actor_from_object ne fait rien en commandlet)."""
    a = acteurs().spawn_actor_from_class(unreal.StaticMeshActor, lieu, rotation)
    a.static_mesh_component.set_static_mesh(mesh)
    return a


def toujours_charge(a):
    a.set_editor_property("is_spatially_loaded", False)


def etiquette(a, ident, nom):
    a.set_actor_label(f"socle_{ident}_{nom}")
    a.set_folder_path(f"Socle/{ident}")


def instances(ident, nom, mesh, transforms, collision=True, visible=True, pietons_seuls=False):
    """transforms : liste de (position Unreal, rotation, échelle)."""
    cx = sum(t[0].x for t in transforms) / len(transforms)
    cy = sum(t[0].y for t in transforms) / len(transforms)
    cz = sum(t[0].z for t in transforms) / len(transforms)
    origine = unreal.Vector(cx, cy, cz)
    a = acteurs().spawn_actor_from_class(bp_instances().generated_class(), origine)
    classe = unreal.HierarchicalInstancedStaticMeshComponent
    c = a.get_component_by_class(classe)
    c.set_static_mesh(mesh)
    # changer la collision recrée le composant : relire la référence après chaque réglage, sinon les copies partent dans l'ancien
    c = a.get_component_by_class(classe)
    if not collision:
        c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    elif pietons_seuls:                                # seul le canal Pawn est arrêté : les bateaux (canal Vehicle) passent
        c.set_collision_profile_name("BlockAll")
        c.set_collision_response_to_all_channels(unreal.CollisionResponseType.ECR_IGNORE)
        c.set_collision_response_to_channel(unreal.CollisionChannel.ECC_PAWN, unreal.CollisionResponseType.ECR_BLOCK)
    else:
        c.set_collision_profile_name("BlockAll")
    c = a.get_component_by_class(classe)
    if not visible:
        c.set_visibility(False)
        c.set_hidden_in_game(True)
    c = a.get_component_by_class(classe)
    c.add_instances([unreal.Transform(location=unreal.Vector(p.x - cx, p.y - cy, p.z - cz), rotation=r, scale=s) for p, r, s in transforms], False, False)
    relu = a.get_component_by_class(classe).get_instance_count()
    if relu != len(transforms):
        ECHECS.append(f"{ident} {nom} : {relu} copies au lieu de {len(transforms)}")
    etiquette(a, ident, nom)
    return a


def supprime_acteurs(niveau, garder):
    """Retire d'un niveau World Partition les acteurs refusés par `garder(desc)` en supprimant leurs fichiers, le niveau déchargé
    (destroy_actor suivi d'un enregistrement ne supprime rien en commandlet). -> nombre d'acteurs retirés ; le niveau est rouvert."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    les.load_level(niveau)
    paquets = [str(d.get_editor_property("actor_package")) for d in descs_du_niveau() if not garder(d)]
    if paquets:
        les.load_level("/Engine/Maps/Entry")
        unreal.SystemLibrary.collect_garbage()
        for p in paquets:
            if not p.startswith("/Game/__ExternalActors__/Monde/"):
                raise RuntimeError("suppression refusée hors de la grande carte : " + p)
            (PROJET / "Content" / (p.replace("/Game/", "") + ".uasset")).unlink(missing_ok=True)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/__ExternalActors__/Monde"], True)
        les.load_level(niveau)
    return len(paquets)


def efface_blocs(ids):
    """Retire les acteurs des blocs à refaire."""
    voulus = tuple(f"socle_{i}_" for i in ids)
    return supprime_acteurs(NIVEAU, lambda d: not str(d.get_editor_property("label")).startswith(voulus))


def pose_bloc(ident):
    b = MAN["blocs"][ident]
    d = SOCLE / "blocs" / ident
    x0, y0, x1, y1 = b["boite"]
    n = 0
    for partie in ("terrain", "eau"):
        if partie not in b["empreintes"]:
            continue
        mesh = unreal.load_asset(f"{SM}/Blocs/SM_{partie}_{ident.replace('-', 'm')}")
        if mesh is None:
            continue
        a = objet(mesh, ue(x0, y0, 0), cap_ue(0.0))
        toujours_charge(a)                             # le relief et l'eau se voient de loin ; Nanite en fait les niveaux de détail
        if partie == "eau":
            a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        etiquette(a, ident, partie)
        n += 1
    poses = lire(d / "poses.json", {})
    for modele, l in lire(d / "vegetation.json", {}).items():
        poses["sous_etage_" + modele] = {"mode": "echelle", "modele": modele, "poses": [[x, y, z, cap, e, e, e] for x, y, z, cap, e in l]}
    for nom, grp in poses.items():
        modele = grp.get("modele", nom)
        e = CAT.get(modele)
        mesh = unreal.load_asset(f"{SM}/Modeles/SM_{modele}")
        if e is None or mesh is None:
            ECHECS.append(f"{ident} : pas de maillage pour {modele}")
            continue
        T = []
        for x, y, z, cap, a_, b_, c_ in grp["poses"]:
            if grp["mode"] == "dim":
                ech = unreal.Vector(a_ / e["dim"][0], b_ / e["dim"][1], c_ / e["dim"][2])
            else:
                ech = unreal.Vector(a_, a_, a_)
            T.append((ue(x, y, z), cap_ue(cap), ech))
        instances(ident, nom, mesh, T, collision=e["collision"] and not nom.startswith("sous_etage"))
        n += 1
    lim = lire(d / "limites.json", [])
    if lim:                        # murs invisibles de profondeur : arrêtent le marcheur, laissent passer les bateaux
        cube = unreal.load_asset("/Engine/BasicShapes/Cube")
        T = [(ue(x, y, (bas + haut) / 2), cap_ue(ang), unreal.Vector(lon, 0.5, haut - bas)) for x, y, ang, lon, bas, haut in lim]
        instances(ident, "limites", cube, T, visible=False, pietons_seuls=True)
        n += 1
    return n


def empreintes_de(ident):
    e = dict(MAN["blocs"][ident]["empreintes"])
    for k in ("vie", "sons", "lumieres", "lignes"):                 # données seules : pas d'acteur à refaire
        e.pop(k, None)
    return e


def copie_donnees():
    """Vie, sons, lumières et objets cassables de chaque bloc, pour le jeu : Data/monde/."""
    d = PROJET / "Data" / "monde"
    d.mkdir(parents=True, exist_ok=True)
    for ident, b in MAN["blocs"].items():
        src = SOCLE / "blocs" / ident
        casse = {m: {"ids": g["ids"], "poses": g["poses"]} for m, g in lire(src / "poses.json", {}).items() if "ids" in g}
        data = {"vie": lire(src / "vie.json"), "sons": lire(src / "sons.json"), "lumieres": lire(src / "lumieres.json"), "cassables": casse}
        texte = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        f = d / f"{ident}.json"
        if not f.exists() or f.read_text(encoding="utf-8") != texte:
            f.write_text(texte, encoding="utf-8")
    for f in d.glob("*.json"):
        if f.stem not in MAN["blocs"] and f.stem != "monde":
            f.unlink()
    (d / "monde.json").write_text(json.dumps({"repere": R, "meteo": MAN.get("meteo"), "limites": MAN.get("limites"),
                                              "destruction": lire(DONNEES / "destruction.json")}, ensure_ascii=False), encoding="utf-8")


def fixes():
    """Ce qui ne dépend pas des blocs : Vieux Carré instancié, mer lointaine, bord du monde, départ, lumière."""
    # tout ce que le niveau contient, chargé ou non : un acteur spatial déjà posé ne doit pas être posé deux fois
    present = {str(d.get_editor_property("label")) for d in descs_du_niveau()}
    v = CFG["vieux_carre"]
    if v["actif"] and "socle_fixe_vieux_carre" not in present:
        try:
            a = acteurs().spawn_actor_from_class(unreal.LevelInstance, unreal.Vector(0, 0, 0))
            a.set_editor_property("world_asset", unreal.load_asset(VILLE_COPIE if EAL.does_asset_exist(VILLE_COPIE) else v["niveau"]))
            a.set_actor_label("socle_fixe_vieux_carre")    # laisser « spatially loaded » : sinon toute la ville resterait chargée partout
        except Exception as e:
            ECHECS.append("Vieux Carré non instancié : " + str(e)[:150])
    if "socle_fixe_depart" not in present:       # au bord de la grande carte, près de la ville
        q = CFG["vues"][0]
        a = acteurs().spawn_actor_from_class(unreal.PlayerStart, ue(q["xy"][0], q["xy"][1], 12.0), cap_ue(0))
        a.set_editor_property("is_spatially_loaded", False)
        a.set_actor_label("socle_fixe_depart")
    x0, y0, x1, y1 = MAN["limites"]["bord_du_monde"]
    cube = unreal.load_asset("/Engine/BasicShapes/Cube")
    if "socle_fixe_bord_0" not in present:
        for i, (x, y, lon, ang) in enumerate((((x0 + x1) / 2, y0, x1 - x0, 0.0), ((x0 + x1) / 2, y1, x1 - x0, 0.0),
                                              (x0, (y0 + y1) / 2, y1 - y0, math.pi / 2), (x1, (y0 + y1) / 2, y1 - y0, math.pi / 2))):
            a = objet(cube, ue(x, y, 400), cap_ue(ang))
            a.set_actor_scale3d(unreal.Vector(lon, 2, 1000))
            a.static_mesh_component.set_collision_profile_name("BlockAll")
            a.set_actor_hidden_in_game(True)
            a.static_mesh_component.set_visibility(False)
            toujours_charge(a)
            a.set_actor_label(f"socle_fixe_bord_{i}")
    if "socle_fixe_mer" not in present:          # la mer lointaine, sous les maillages d'eau des blocs ; à comparer au décor de la ville
        plan = unreal.load_asset("/Engine/BasicShapes/Plane")
        a = objet(plan, ue((x0 + x1) / 2, (y0 + y1) / 2, -1.5), cap_ue(0.0))
        a.set_actor_scale3d(unreal.Vector((x1 - x0) * 1.5, (y1 - y0) * 1.5, 1))
        a.static_mesh_component.set_material(0, unreal.load_asset(MAT + "/M_SocleEau"))
        a.static_mesh_component.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        a.set_editor_property("is_spatially_loaded", False)
        a.set_actor_label("socle_fixe_mer")
    if not v["actif"] and "socle_fixe_soleil" not in present:
        s = acteurs().spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 50000), unreal.Rotator(roll=0, pitch=-42, yaw=35))
        s.set_actor_label("socle_fixe_soleil")
        for classe, nom in ((unreal.SkyAtmosphere, "ciel"), (unreal.SkyLight, "ambiance")):
            acteurs().spawn_actor_from_class(classe, unreal.Vector(0, 0, 0)).set_actor_label("socle_fixe_" + nom)


def niveau():
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    if EAL.does_asset_exist(NIVEAU) and not ETAT.get("niveau_commence"):      # reste d'un essai interrompu avant tout réglage
        (PROJET / "Content" / (NIVEAU.replace("/Game/", "") + ".umap")).unlink(missing_ok=True)
        for d in ("__ExternalActors__", "__ExternalObjects__"):
            shutil.rmtree(PROJET / "Content" / d / NIVEAU.replace("/Game/", ""), ignore_errors=True)
        unreal.AssetRegistryHelpers.get_asset_registry().scan_paths_synchronous(["/Game/Monde"], True)
    neuf = not EAL.does_asset_exist(NIVEAU)
    if neuf:
        les.new_level(NIVEAU, True)
        ETAT["blocs"] = {}
        for o in unreal.ObjectIterator(unreal.WorldPartitionRuntimeHashSet):
            if "L_Monde.L_Monde" not in o.get_path_name():
                continue
            g = o.get_editor_property("runtime_partitions")[0].get_editor_property("main_layer")
            g.set_editor_property("cell_size", int(CASE_CM))
            g.set_editor_property("loading_range", int(PORTEE_CM))
            log("streaming : cases de %d m, chargées jusqu'à %d m" % (CASE_CM / 100, PORTEE_CM / 100))
        les.save_current_level()
        ETAT["niveau_commence"] = True
        note_etat()
    a_faire = [i for i in sorted(MAN["blocs"], key=priorite) if (not CHOIX or i in CHOIX) and ETAT["blocs"].get(i) != empreintes_de(i)]
    attente = [i for i in a_faire if not maillages_prets(i)]
    if attente:
        log("blocs qui attendent leurs maillages :", len(attente))
    a_faire = [i for i in a_faire if i not in set(attente)]
    partis = [i for i in ETAT["blocs"] if i not in MAN["blocs"]]
    refaits = [] if neuf else partis + a_faire          # y compris les restes d'une pose interrompue
    if refaits:
        log("acteurs retirés :", efface_blocs(refaits))
    elif not neuf:
        les.load_level(NIVEAU)
    for i in partis:
        del ETAT["blocs"][i]
    log("blocs à poser :", len(a_faire), "sur", len(MAN["blocs"]))
    fixes()
    for k, ident in enumerate(a_faire, 1):
        pose_bloc(ident)
        ETAT["blocs"][ident] = empreintes_de(ident)
        if k % 25 == 0 or k == len(a_faire):
            les.save_current_level()
            unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
            note_etat()
            unreal.SystemLibrary.collect_garbage()
            log("blocs posés :", k)
    les.save_current_level()
    note_etat()
    copie_donnees()


# ------------------------------------------------------------------ contrôles dans le moteur
def controles():
    """Sol présent sous les points de vue, objets posés au-dessus du vide, acteurs par bloc, lumières en double."""
    monde = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    res = {"sol_sous_les_vues": {}, "soleils": 0, "echecs": ECHECS}
    descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    descs = descs[-1] if isinstance(descs, tuple) else descs
    res["acteurs"] = len(descs)
    for v in CFG["vues"]:
        p = ue(v["xy"][0], v["xy"][1], 0)
        ident = next((i for i, b in MAN["blocs"].items() if b["boite"][0] <= v["xy"][0] < b["boite"][2] and b["boite"][1] <= v["xy"][1] < b["boite"][3]), None)
        if ident:
            guids = [d.get_editor_property("guid") for d in descs if str(d.get_editor_property("label")).startswith(f"socle_{ident}_terrain")]
            if guids:
                unreal.WorldPartitionBlueprintLibrary.load_actors(guids)
        hit = unreal.SystemLibrary.line_trace_single(monde, unreal.Vector(p.x, p.y, 200000), unreal.Vector(p.x, p.y, -50000),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
        res["sol_sous_les_vues"][v["id"]] = round(hit.to_tuple()[4].z / 100.0, 2) if hit else None
    res["soleils"] = sum(isinstance(a, unreal.DirectionalLight) for a in acteurs().get_all_level_actors())
    (SOCLE / "controles_ue.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log("contrôles :", json.dumps(res, ensure_ascii=False)[:600])


# ------------------------------------------------------------------ captures (éditeur avec fenêtre)
def captures():
    sortie = SOCLE / "captures"
    sortie.mkdir(parents=True, exist_ok=True)
    vues = list(CFG["vues"])
    sub = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    etat = {"i": 0, "t": 0}

    def tic(dt):
        etat["t"] += 1
        i, t = etat["i"], etat["t"]
        if i >= len(vues):
            unreal.unregister_slate_post_tick_callback(poignee)
            unreal.SystemLibrary.quit_editor()
            return
        v = vues[i]
        monde = sub.get_editor_world()
        p = ue(v["xy"][0], v["xy"][1], 0)
        if t == 2:
            unreal.WorldPartitionBlueprintLibrary.load_actors([d.get_editor_property("guid") for d in descs
                                                               if str(d.get_editor_property("label")).startswith(proches(v["xy"]))])
        elif t == 120:
            hit = unreal.SystemLibrary.line_trace_single(monde, unreal.Vector(p.x, p.y, 200000), unreal.Vector(p.x, p.y, -50000),
                                                         unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], unreal.DrawDebugTrace.NONE, True)
            z = (hit.to_tuple()[4].z if hit else 0) + v["hauteur"] * 100
            sub.set_level_viewport_camera_info(unreal.Vector(p.x, p.y, z), unreal.Rotator(roll=0, pitch=-20 if v["hauteur"] > 50 else 0,
                                                                                          yaw=math.degrees(R["theta"]) - v["cap"]))
        elif t == 400:
            unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, str(sortie / (v["id"] + ".png")))
        elif t == 520:
            etat["i"], etat["t"] = i + 1, 0

    def proches(xy):
        return tuple(f"socle_{i}_" for i, b in MAN["blocs"].items()
                     if abs((b["boite"][0] + 250) - xy[0]) < 1300 and abs((b["boite"][1] + 250) - xy[1]) < 1300)

    descs = unreal.WorldPartitionBlueprintLibrary.get_actor_descs()
    descs = descs[-1] if isinstance(descs, tuple) else descs
    poignee = unreal.register_slate_post_tick_callback(tic)


def main():
    if MAN is None:
        raise RuntimeError("pas de manifeste : lancer python tools/socle.py d'abord")
    for nom, f in (("materiaux", materiaux), ("formes", formes), ("maillages", maillages), ("ville", ville), ("niveau", niveau), ("controles", controles),
                   ("captures", captures)):
        if nom in ETAPES:
            f()
    for e in ECHECS[:30]:
        log("ÉCHEC", e)
    log("fini,", len(ECHECS), "échecs")


main()
