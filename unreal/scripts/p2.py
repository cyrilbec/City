"""Carte grise de P1 et P2 de l'histoire : /Game/Essais/L_P2, d'après out/p2 (tools/p2_relief.py).

    bash tools/histoire_essais/carte.sh            # relief, maillages changés, niveau

Étapes (VC_P2) : materiaux, maillages, niveau. Un maillage n'est réimporté que si son FBX a changé (out/p2/importes.json). Rien hors de /Game/Essais
n'est modifié : la grande carte ne prête que ses blocs de relief lointain, ses matières et les arbres de la montagne. Coordonnées de la grande carte.
"""
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

import unreal

RACINE = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(RACINE / "unreal/scripts")]
SORTIE = RACINE / "out/p2"
CARTE_NOM, SM, MAT = "/Game/Essais/L_P2", "/Game/Essais/P2/Maillages", "/Game/Essais/P2/Materiaux"
SOCLE = Path(os.environ.get("VC_CARTE", "E:/Cities/CityGame/out/carte")) / "socle"
REMPLACES = {"O7", "P7", "Q7", "R7", "O8", "P8", "Q8", "R8"}
FORMES = {"cube": "Cube", "cylindre": "Cylinder", "cone": "Cone", "sphere": "Sphere"}
EAL = unreal.EditorAssetLibrary
D = json.loads((SORTIE / "decor.json").read_text(encoding="utf-8"))
R = D["repere"]
if "theta" not in R:
    R = json.loads((SOCLE / "manifeste.json").read_text(encoding="utf-8"))["repere"]
COS, SIN, TOUR = math.cos(-R["theta"]), math.sin(-R["theta"]), math.degrees(R["theta"])


def log(*a):
    unreal.log_warning("[p2] " + " ".join(str(x) for x in a))


def ue(x, y, z):
    dx, dy = x - R["c_carte"][0], y - R["c_carte"][1]
    return unreal.Vector(100 * (R["c_ville"][0] + COS * dx - SIN * dy), -100 * (R["c_ville"][1] + SIN * dx + COS * dy), 100 * z)


def materiaux():
    from graphe_mat import nouveau, fini
    m, g = nouveau(MAT, "M_P2_Uni", two_sided=True)
    c = g.vp("Couleur", (.5, .5, .5))
    g.sortie("base", c), g.sortie("rug", g.sp("Rugosite", .85)), g.sortie("emis", c * g.sp("Eclat", 0.))
    fini(m, ("used_with_nanite", "used_with_instanced_static_meshes", "used_with_skeletal_mesh"))
    m, g = nouveau(MAT, "M_P2_Fumee", two_sided=True, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT)
    g.sortie("base", g.vp("Couleur", (.5, .52, .55))), g.sortie("rug", 1.0), g.sortie("opacite", g.sp("Voile", .22))
    fini(m, ("used_with_instanced_static_meshes",))


def matiere(couleur, nom):
    if nom == "fumee":
        return unreal.load_asset(f"{MAT}/M_P2_Fumee")
    n = "MI_P2_" + "_".join("%03d" % round(1000 * v) for v in couleur)
    ch = f"{MAT}/{n}"
    if EAL.does_asset_exist(ch):
        return unreal.load_asset(ch)
    mi = unreal.AssetToolsHelpers.get_asset_tools().create_asset(n, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    ML = unreal.MaterialEditingLibrary
    ML.set_material_instance_parent(mi, unreal.load_asset(f"{MAT}/M_P2_Uni"))
    ML.set_material_instance_vector_parameter_value(mi, "Couleur", unreal.LinearColor(*couleur, 1))
    if couleur[0] >= 1:
        ML.set_material_instance_scalar_parameter_value(mi, "Eclat", 12.0)
    EAL.save_loaded_asset(mi)
    return mi


def maillages():
    import import_maillage
    memoire = SORTIE / "importes.json"
    avant = json.loads(memoire.read_text()) if memoire.exists() else {}
    faire = []
    for f in sorted((SORTIE / "fbx").glob("*.fbx")):
        # le FBX porte la date de sa création : l'empreinte est celle des données de la tuile
        nom = f.stem[6:]
        t = SORTIE / "tuiles" / nom / "terrain.npz"
        cle = hashlib.md5((t if t.exists() else SORTIE / "glace.npz").read_bytes()).hexdigest()
        if avant.get(f.stem) != cle or not EAL.does_asset_exist(f"{SM}/{f.stem}"):
            faire.append((f, cle))
    if faire:
        import_maillage.importe([(f, SM, f.stem) for f, _ in faire], lambda n: True)
    for f, cle in faire:
        m = unreal.load_asset(f"{SM}/{f.stem}")
        if not m:
            raise RuntimeError("non importé : " + f.stem)
        m.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)          # le maillage de repli de Nanite suit le relief à quelques centimètres
        m.set_material(0, unreal.load_asset("/Game/Monde/Materiaux/M_Socle" + ("Eau_gele" if "glace" in f.stem else "Sol")))
        EAL.save_loaded_asset(m)
        avant[f.stem] = cle
        memoire.write_text(json.dumps(avant))
    log(len(faire), "maillages importés")


def copies(eas, nom, mesh, transforms, solide, mat):
    """Un acteur de copies (le BP de la grande carte). Chaque réglage recrée le composant : relire la référence à chaque fois."""
    centre = transforms[0][0]
    a = eas.spawn_actor_from_class(unreal.load_asset("/Game/Monde/BP_SocleInstances").generated_class(), centre)
    comp = lambda: a.get_component_by_class(unreal.HierarchicalInstancedStaticMeshComponent)
    a.root_component.set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    comp().set_editor_property("mobility", unreal.ComponentMobility.STATIC)
    comp().set_static_mesh(mesh)
    if solide:
        comp().set_collision_profile_name("BlockAll")
    else:
        comp().set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    if mat:
        comp().set_material(0, mat)
    comp().add_instances([unreal.Transform(location=p - centre, rotation=r, scale=s) for p, r, s in transforms], False, False)
    if comp().get_instance_count() != len(transforms):
        raise RuntimeError(f"{nom} : {comp().get_instance_count()} copies au lieu de {len(transforms)}")
    a.set_actor_label(nom), a.set_folder_path("Decor")


def niveau():
    import ciel
    les, eas = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    editeur = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    les.load_level("/Game/Bayou/L_Bayou")
    mode = editeur.get_editor_world().get_world_settings().get_editor_property("default_game_mode")
    if EAL.does_asset_exist(CARTE_NOM):
        les.load_level(CARTE_NOM)
        for a in eas.get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(CARTE_NOM, False)
    ws = editeur.get_editor_world().get_world_settings()
    ciel.regle(ws, default_game_mode=mode, kill_z=20000.)
    ciel.applique_jour({"square": dict(soleil_elevation_deg=14, soleil_azimut_deg=-40)})
    centre = ue(-600, 3750, 840)
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.ExponentialHeightFog):
            a.set_actor_location(centre, False, False)
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=.0009, fog_height_falloff=.03, start_distance=6000., enable_volumetric_fog=False)
        if isinstance(a, unreal.VolumetricCloud):
            ciel.regle(a.get_component_by_class(unreal.VolumetricCloudComponent), layer_bottom_altitude=2.6, layer_height=3.0)

    def maille(mesh, lieu, nom, dossier, collision=True, tour=TOUR):
        a = eas.spawn_actor_from_class(unreal.StaticMeshActor, lieu, unreal.Rotator(roll=0, pitch=0, yaw=tour))
        a.set_actor_label(nom), a.set_folder_path(dossier)
        c = a.static_mesh_component
        c.set_static_mesh(mesh)
        ciel.regle(c, mobility=unreal.ComponentMobility.STATIC)
        if not collision:
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
        return c

    for t in D["tuiles"]:
        maille(unreal.load_asset(f"{SM}/SM_p2_{t['nom']}"), ue(*t["xy"], 0), "sol_" + t["nom"], "Relief")
    maille(unreal.load_asset(f"{SM}/SM_p2_glace"), ue(-1500, 3500, D["glace"]), "glace", "Relief")
    loin = 0
    for ident, b in json.loads((SOCLE / "manifeste.json").read_text(encoding="utf-8"))["blocs"].items():
        x0, y0, x1, y1 = b["boite"]
        if ident in REMPLACES or math.hypot((x0 + x1) / 2 + 500, (y0 + y1) / 2 - 3900) > 4500:
            continue
        for partie in ("terrain", "eau"):
            ch = f"/Game/Monde/Maillages/Blocs/SM_{partie}_{ident.replace('-', 'm')}"
            if partie not in b["empreintes"] or not EAL.does_asset_exist(ch):
                continue
            c = maille(unreal.load_asset(ch), ue(x0, y0, 0), f"loin_{partie}_{ident}", "Lointain", partie == "terrain")
            if partie == "terrain":
                c.set_material(0, unreal.load_asset("/Game/Monde/Materiaux/M_SocleSol"))
            else:
                for k, nom in enumerate(c.get_material_slot_names()):
                    mm = unreal.load_asset("/Game/Monde/Materiaux/M_SocleEau_" + str(nom).split(".")[0].replace("socle_eau_", ""))
                    if mm:
                        c.set_material(k, mm)
            loin += 1
    groupes = defaultdict(list)
    for o in D["objets"]:
        fumee = o["nom"] == "fumee"
        groupes[(o["forme"], tuple(o["couleur"]), o["solide"], fumee)].append(o)
    n = 0
    for (forme, couleur, solide, fumee), L in groupes.items():
        kit = forme.startswith("mesh:")
        mesh = unreal.load_asset("/Game/Montagne/Maillages/" + forme[5:] if kit else "/Engine/BasicShapes/" + FORMES[forme])
        if not mesh:
            raise RuntimeError("maillage absent : " + forme)
        tr = []
        for o in L:
            if "poutre" in o:
                a, b = ue(*o["poutre"][0]), ue(*o["poutre"][1])
                p, r = (a + b) * 0.5, unreal.MathLibrary.make_rot_from_z(b - a)
            else:
                p = ue(*o["xy"], o["z"] + (0 if kit else o["dim"][2] / 2))
                r = unreal.Rotator(roll=-o["roulis"], pitch=o["tangage"], yaw=TOUR - o["cap"])
            tr.append((p, r, unreal.Vector(*o["dim"])))
        copies(eas, f"{forme[5:] if kit else forme}_{L[0]['nom']}_{n}", mesh, tr, solide, None if kit else matiere(couleur, "fumee" if fumee else ""))
        n += 1
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, ue(-941, 3619.4, 894.7), unreal.Rotator(roll=0, pitch=0, yaw=TOUR))
    ps.set_actor_label("Depart")
    log("niveau enregistré :", les.save_current_level(), ";", len(D["tuiles"]), "tuiles,", loin, "blocs lointains,", len(D["objets"]), "objets en", n, "groupes")


for q in os.environ.get("VC_P2", "materiaux,maillages,niveau").split(","):
    globals()[q]()
    log("étape finie :", q)
