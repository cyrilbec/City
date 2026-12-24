"""Banc d'essai de la robe de Camille (chantier 6), dans un niveau vide : aucune case de la ville n'est chargée, rien n'est enregistré. Mesure la peau des jambes visible au travers de la jupe
et prend des vues de contrôle. Le lanceur (verrous, éditeur hors écran, planches et tableau) est `essai_robe.py` ; ce fichier-ci s'exécute dans l'éditeur (`-ExecCmds="py ..."`).

Variables : VC_SORTIE (dossier), VC_VARIANTES (`nom=CA_Robe2,autre=CA_...` : chaque tissu de /Game/Camille joue tout le parcours dans la même session), VC_SEGMENTS (liste), VC_VUES=1 (vues éclairées).
Un tissu peut être suivi de `!coupe` (simulation coupée, témoin) : `nom=CA_Robe2!coupe`. VC_CORPS=SKM_Camille_Habillee (corps masqué), VC_POSES=1 (os seulement, `poses.json`), VC_COMMANDES (`a;b` : commandes de console, par exemple `p.ChaosCloth.DebugDrawCollision 1` et
`p.ChaosCloth.DebugDrawPhysMeshWired 1` pour voir les capsules et le tube simulé). VC_LIE=1 / 0 : force en mémoire, sans enregistrer, le lien « prendre le résultat du composant meneur »
(`bind_to_leader_component`) dans le Blueprint avant de jouer ; avec ce lien la simulation est jetée (défaut du 19 au 23/12).
VC_CHEVEUX=`nom:mélanine:rougeur,...` : après le premier `repos`, tête de près (dos, trois quarts, face) pour chaque teinte, sans rien enregistrer.
VC_FILM=1 (`essai_robe.py --film`) : parcours continu FILM, une image toutes les deux images de jeu (30 par seconde), caméra qui suit ; `film.json` donne le mouvement de chaque image.
Pas de temps fixe (`-UseFixedTimeStep -FPS=40`) : même parcours d'une variante à l'autre. Vues orthographiques à hauteur de hanche (droite, gauche, face, dos), bras masqués, en couleur de base (sans lumière) :
une peau qui a du tissu au-dessus ET au-dessous d'elle dans la même colonne traverse la jupe."""
import json
import math
import os
import time
from pathlib import Path

import unreal

ENV = os.environ
SORTIE = Path(ENV["VC_SORTIE"])
SORTIE.mkdir(parents=True, exist_ok=True)
VARIANTES = [v.split("=") for v in (ENV.get("VC_VARIANTES") or "actuelle=CA_Robe2").split(",")]
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
RL = unreal.RenderingLibrary
ARR = {"bCourse": False, "bLent": False, "bSprint": False}
# nom, durée (s), cap(t) en degrés ou None (immobile), drapeaux, début et pas des relevés, vues éclairées (instants)
SEGMENTS = [
    ("repos", 4.0, None, ARR, (2.0, 1.0), (3.5,)),
    ("marche_lente", 4.5, lambda t: 0, {**ARR, "bLent": True}, (1.5, 0.125), (3.0,)),
    ("arret_lent", 1.5, None, ARR, (0.0, 0.125), ()),
    ("marche", 5.0, lambda t: 0, ARR, (1.0, 0.1), (3.0, 3.25)),
    ("arret", 2.0, None, ARR, (0.0, 0.1), (0.4,)),
    ("demitour", 2.5, lambda t: 180, ARR, (0.0, 0.1), (0.5, 0.8, 1.1)),
    ("virage", 4.0, lambda t: 180 + 100 * t, ARR, (0.2, 0.1), (1.5, 2.5)),
    ("arret_virage", 2.5, None, ARR, (0.0, 0.125), (0.3, 0.7, 1.5)),
    ("petite_course", 4.0, lambda t: 0, {**ARR, "bCourse": True}, (0.5, 0.1), (2.0, 2.15)),
    ("arret_pc", 1.5, None, ARR, (0.0, 0.1), ()),
    ("course", 4.0, lambda t: 180, {**ARR, "bSprint": True}, (0.5, 0.1), (2.5, 2.65)),
    ("arret_course", 2.5, None, ARR, (0.0, 0.1), (0.5,)),
    ("escalier", 6.0, lambda t: 0, ARR, (0.5, 0.1), (2.5, 3.5)),
    ("arret_fin", 1.0, None, ARR, (0.0, 0.25), ()),
]
if ENV.get("VC_SEGMENTS"):
    SEGMENTS = [s for s in SEGMENTS if s[0] in ENV["VC_SEGMENTS"].split(",")]
# parcours filmé : nom affiché, durée, vitesse de virage (degrés/s, None : immobile), virage immédiat, drapeaux, angle de la caméra (0 : de face, 90 : à sa droite, 180 : de dos)
FILM = [("Repos", 1.5, None, 0, ARR, 35), ("Marche", 4.0, 0, 0, ARR, 60), ("Marche, vue de dos", 3.0, 0, 0, ARR, 150), ("Virage en marchant", 4.0, 80, 0, ARR, 60), ("Demi-tour", 2.2, 0, 180, ARR, 40),
        ("Arrêt", 1.5, None, 0, ARR, 35), ("Petite course", 3.5, 0, 0, {**ARR, "bCourse": True}, 80), ("Virage en courant", 3.0, 90, 0, {**ARR, "bCourse": True}, 60),
        ("Course", 3.5, 0, 0, {**ARR, "bSprint": True}, 90), ("Course, vue de dos", 2.5, 0, 0, {**ARR, "bSprint": True}, 150), ("Arrêt après la course", 2.5, None, 0, ARR, 35)]
DEPART = unreal.Vector(0, 0, 100)
ESCALIER = unreal.Vector(6000, 0, 100)
LARGEUR, RES = 200.0, 400
etat = {"ph": "debut", "t": time.time(), "v": 0, "s": 0, "rel": [], "err": 0}


def log(*a):
    unreal.log_warning("[jeu_robe] " + " ".join(str(x) for x in a))


def bloc(x, y, z, sx, sy, sz):
    a = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(x, y, z))
    a.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
    a.set_actor_scale3d(unreal.Vector(sx, sy, sz))


def decor():
    unreal.EditorLoadingAndSavingUtils.new_blank_map(False)
    bloc(0, 0, -50, 400, 400, 1)
    for i in range(14):                                          # escalier : marches de 15 x 32 cm, puis un palier
        bloc(6200 + 32 * i + 400, 0, 7.5 + 15 * i - 7.5 * i, 8, 6, 0.15 * (i + 1))
    s = EAS.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(0, -42, 50))
    s.light_component.set_editor_property("intensity", 8.0)
    s.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    EAS.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0))
    k = EAS.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 500))
    k.light_component.set_mobility(unreal.ComponentMobility.MOVABLE)
    k.light_component.set_editor_property("real_time_capture", True)
    if ENV.get("VC_FILM"):
        k.light_component.set_editor_property("intensity", 3.0)
    EAS.spawn_actor_from_class(unreal.PlayerStart, DEPART)
    for nom in ("VC_mesure", "VC_vue"):
        c = EAS.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 0, 200))
        c.tags = [nom]
        cc = c.get_component_by_class(unreal.SceneCaptureComponent2D)
        cc.set_editor_property("capture_every_frame", False)
        cc.set_editor_property("capture_on_movement", False)
        if nom == "VC_mesure":
            cc.set_editor_property("projection_type", unreal.CameraProjectionMode.ORTHOGRAPHIC)
            cc.set_editor_property("ortho_width", LARGEUR)
            cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_BASE_COLOR)
        else:
            cc.set_editor_property("fov_angle", 30.0)
            cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
            cc.set_editor_property("always_persist_rendering_state", True)


def temoin():
    """Matériau de mesure, jamais enregistré : endroit du tissu vert-bleu, envers bleu pur (une jambe vue sous l'ourlet se détache sur l'envers du pan opposé, une jambe qui traverse sur l'endroit)."""
    mel = unreal.MaterialEditingLibrary
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(f"M_Temoin{int(time.time())}", "/Game/Camille", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", True)
    for k in ("used_with_skeletal_mesh", "used_with_clothing"):
        m.set_editor_property(k, True)
    s = mel.create_material_expression(m, unreal.MaterialExpressionTwoSidedSign, -700, 0)
    l = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -300, 0)
    k = mel.create_material_expression(m, unreal.MaterialExpressionSaturate, -500, 0)
    for v, entree, y in (((0.0, 0.02, 0.9), "A", 200), ((0.0, 0.5, 0.3), "B", 400)):
        c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -500, y)
        c.set_editor_property("constant", unreal.LinearColor(*v, 1.0))
        mel.connect_material_expressions(c, "", l, entree)
    mel.connect_material_expressions(s, "", k, "")
    mel.connect_material_expressions(k, "", l, "Alpha")
    mel.connect_material_property(l, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.recompile_material(m)
    etat["temoin"] = m


def lien():
    """Composants de tissu du Blueprint de Camille : lien au meneur forcé en mémoire (rien n'est enregistré)."""
    ss, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
    bp = unreal.load_asset("/Game/MetaHumans/MHC_Camille/BP_MHC_Camille")
    for h in ss.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        if str(lib.get_variable_name(d)) == "Robe":
            c = lib.get_object_for_blueprint(d, bp)
            if ENV.get("VC_LIE"):
                c.set_editor_property("bind_to_leader_component", ENV["VC_LIE"] == "1")
                unreal.BlueprintEditorLibrary.compile_blueprint(bp)
            log("lié au meneur :", c.get_editor_property("bind_to_leader_component"))
            return


def monde():
    return UES.get_game_world()


def prepare():
    w = monde()
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    cac = [c for c in p.get_components_by_class(unreal.ChildActorComponent) if c.get_editor_property("child_actor")]
    a = cac[0].get_editor_property("child_actor")
    comps = {str(c.get_name()): c for c in a.get_components_by_class(unreal.SkinnedMeshComponent)}
    robe = [c for c in a.get_components_by_class(unreal.ChaosClothComponent) if str(c.get_name()) == "Robe"][0]
    corps = comps["Body"]
    if ENV.get("VC_CORPS"):                                       # corps sans la peau cachée (étape corps2 de robe.py), essayé sans toucher au Blueprint
        corps.set_skinned_asset_and_update(unreal.load_asset(ENV["VC_CORPS"] if ENV["VC_CORPS"].startswith("/Game") else f"/Game/Camille/Robe2/{ENV['VC_CORPS']}"), False)
    for o in () if ENV.get("VC_VUES") == "1" else ("upperarm_l", "upperarm_r"):
        corps.hide_bone_by_name(o, unreal.PhysBodyOp.PBO_NONE)
    caps = {str(c.tags[0]): c for c in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.SceneCapture2D)}
    for nom, c in caps.items():
        rt = RL.create_render_target2d(w, RES if nom == "VC_mesure" else (960 if ENV.get("VC_FILM") else 700), RES if nom == "VC_mesure" else (1080 if ENV.get("VC_FILM") else 900), unreal.TextureRenderTargetFormat.RTF_RGBA8)
        c.get_component_by_class(unreal.SceneCaptureComponent2D).set_editor_property("texture_target", rt)
    etat.update(p=p, corps=corps, robe=robe, caps=caps, acteur=a)
    for c in filter(None, (ENV.get("VC_COMMANDES") or "").split(";")):
        unreal.SystemLibrary.execute_console_command(w, c)
    log("composants", sorted(comps), "robe", robe.get_cloth_asset().get_path_name(), "simulation", robe.is_simulation_enabled(), "suspendue", robe.is_simulation_suspended(),
        "distance de téléportation", robe.get_editor_property("teleport_distance_threshold"))


def prend(cam, pos, cible, nom):
    c = etat["caps"][cam]
    cc = c.get_component_by_class(unreal.SceneCaptureComponent2D)
    c.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)
    cc.capture_scene()
    RL.export_render_target(monde(), cc.get_editor_property("texture_target"), str(SORTIE), nom + ".png")


def poses(seg, t):
    """VC_POSES=1 : pose de tous les os du corps (repère du composant), sans image ; `tools/robe_base.py` y essaie les poids de la jupe hors d'Unreal."""
    c = etat["corps"]
    if "os" not in etat:
        etat["os"] = [str(c.get_bone_name(i)) for i in range(c.get_num_bones())]
        a = monde().get_name() and unreal.GameplayStatics.get_player_pawn(monde(), 0)
        log("poses :", len(etat["os"]), "os", a.get_name())
        etat["poses"] = []
    l = []
    for o in etat["os"]:
        x = c.get_socket_transform(o, unreal.RelativeTransformSpace.RTS_COMPONENT)
        l.append([round(v, 4) for v in (x.translation.x, x.translation.y, x.translation.z)] + [round(v, 6) for v in (x.rotation.x, x.rotation.y, x.rotation.z, x.rotation.w)] + [round(x.scale3d.x, 4)])
    etat["poses"].append([seg, round(t, 3), l])


def releve(var, seg, n, t):
    if ENV.get("VC_POSES") == "1":
        return poses(seg, t)
    p, corps = etat["p"], etat["corps"]
    b = corps.get_socket_location("pelvis")
    av, dr = p.get_actor_forward_vector(), p.get_actor_right_vector()
    c = unreal.Vector(b.x, b.y, b.z - 25)
    v = p.get_velocity()
    for nom, k in (("d", dr), ("g", dr * -1.0), ("f", av), ("a", av * -1.0)):
        prend("VC_mesure", c + k * 300.0, c, f"m_{var}_{seg}_{n:03d}_{nom}")
    etat["rel"].append({"var": var, "seg": seg, "n": n, "t": round(t, 3), "vit": round(math.hypot(v.x, v.y), 1), "bassin": round(b.z - c.z, 1),
                        "genou": [round(corps.get_socket_location(o).z - c.z, 1) for o in ("calf_l", "calf_r")]})


def vue(var, seg, i):
    p = etat["p"]
    c = etat["corps"].get_socket_location("pelvis") + unreal.Vector(0, 0, -12)
    av, dr = p.get_actor_forward_vector(), p.get_actor_right_vector()
    for nom, k in (("cote", dr), ("tq", av * 0.7 + dr * 0.7), ("dos", av * -0.8 + dr * -0.6)):
        prend("VC_vue", c + k * 370.0 + unreal.Vector(0, 0, 22), c, f"v_{var}_{seg}_{i}_{nom}")


def teintes():
    """Têtes de près, une teinte par image (matériaux dynamiques : rien n'est écrit dans les assets)."""
    p = etat["p"]
    t = etat["corps"].get_socket_location("head") + unreal.Vector(0, 0, 8)
    av, dr = p.get_actor_forward_vector(), p.get_actor_right_vector()
    k = etat.setdefault("teinte", 0)
    liste = [x.split(":") for x in ENV["VC_CHEVEUX"].split(",")]
    if k >= 2 * len(liste):
        return True
    nom, m, r = liste[k // 2]
    if k % 2 == 0:
        for g in etat["acteur"].get_components_by_class(unreal.GroomComponent):
            plus = {"Eyebrows": (0.15, 0.8), "Eyelashes": (0.3, 0.6)}.get(str(g.get_name()), (0.0, 1.0))
            for i in range(g.get_num_materials()):
                if g.get_material(i):
                    d = g.create_dynamic_material_instance(i)
                    d.set_scalar_parameter_value("hairMelanin", min(1.0, float(m) + plus[0]))
                    d.set_scalar_parameter_value("hairRedness", float(r) * plus[1])
    elif etat.get("attente_teinte", 0) < 6:                       # laisse passer quelques images
        etat["attente_teinte"] = etat.get("attente_teinte", 0) + 1
        return False
    else:
        for vue_, d in (("dos", av * -0.8 + dr * -0.6), ("tq", av * 0.6 + dr * 0.8), ("face", av)):
            prend("VC_vue", t + d * 85.0 + unreal.Vector(0, 0, 8), t, f"t_{nom}_{vue_}")
        etat["attente_teinte"] = 0
    etat["teinte"] = k + 1
    return False


def film():
    """Une image de jeu du parcours filmé ; rend vrai quand il est fini."""
    e, p = etat, etat["p"]
    tj = unreal.GameplayStatics.get_time_seconds(monde())
    f = e.get("film")
    if f is None:
        p.set_actor_location_and_rotation(DEPART, unreal.Rotator(0, 0, 0), False, True)
        f = e["film"] = {"i": 0, "t0": tj, "t": tj, "cap": 0.0, "cam": 35.0, "k": 0, "n": 0, "images": [], "neuf": True}
    dt = tj - f["t"]
    if dt <= 0 and f["k"]:
        return False
    f["t"] = tj
    nom, duree, vit, saut, drap, angle = FILM[f["i"]]
    if f["neuf"]:
        for k, v in drap.items():
            p.set_editor_property(k, v)
        f["cap"] += saut
        f["neuf"] = False
    if vit is not None:
        f["cap"] += vit * dt
        c = math.radians(f["cap"])
        p.add_movement_input(unreal.Vector(math.cos(c), math.sin(c), 0), 1.0, False)
    vise = p.get_actor_rotation().yaw + angle
    f["cam"] += ((vise - f["cam"] + 180) % 360 - 180) * min(1.0, 1.6 * dt)
    if f["k"] % 2 == 0 and (f["i"] or tj - f["t0"] > 0.7):
        a = math.radians(f["cam"])
        b = etat["corps"].get_socket_location("pelvis")
        cible = unreal.Vector(b.x, b.y, p.get_actor_location().z - 4)
        prend("VC_vue", cible + unreal.Vector(math.cos(a) * 410, math.sin(a) * 410, 30), cible, f"f_{f['n']:04d}")
        for so in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.DirectionalLight):      # toujours éclairée de trois quarts, vue de la caméra
            so.set_actor_rotation(unreal.Rotator(0, -38, f["cam"] + 180 + 42), False)
        f["images"].append(nom)
        f["n"] += 1
    f["k"] += 1
    if tj - f["t0"] >= duree + (0.7 if f["i"] == 0 else 0):
        f.update(i=f["i"] + 1, t0=tj, neuf=True)
    if f["i"] >= len(FILM):
        (SORTIE / "film.json").write_text(json.dumps(f["images"], ensure_ascii=False), encoding="utf-8")
        return True
    return False


def tick_interne():
    e, now = etat, time.time()
    if e["ph"] == "debut":
        decor()
        e.update(ph="lance", t=now)
    elif e["ph"] == "lance" and now - e["t"] > 3:
        lien()
        if ENV.get("VC_VUES") != "1":
            temoin()
        LES.editor_request_begin_play()
        e.update(ph="jeu", t=now)
    elif e["ph"] == "jeu" and monde() is not None and now - e["t"] > 12:
        prepare()
        e.update(ph="var")
    elif e["ph"] == "var":
        nom, ca = VARIANTES[e["v"]]
        ca, *options = ca.split("!")
        a = unreal.load_asset(f"/Game/Camille/{ca}")
        if a is None:
            raise RuntimeError(f"tissu absent : {ca}")
        if e["robe"].get_cloth_asset() != a:
            e["robe"].set_cloth_asset(a)
        for i in range(e["robe"].get_num_materials()):
            e["robe"].set_material(i, unreal.load_asset("/Game/Camille/Robe2/M_Robe2") if ENV.get("VC_VUES") == "1" else e["temoin"])
        e["robe"].set_enable_simulation("coupe" not in options)
        e["robe"].recreate_cloth_simulation_proxy()
        e.update(ph="seg", s=0, neuf=True)
        log("variante", nom, ca, options, "lié", e["robe"].get_editor_property("bind_to_leader_component"), "simulation", e["robe"].is_simulation_enabled())
    elif e["ph"] == "seg" and ENV.get("VC_FILM") == "1":
        if film():
            e.update(ph="fin", t=now)
    elif e["ph"] == "seg":
        var = VARIANTES[e["v"]][0]
        seg, duree, cap, drap, (t0, pas), vues = SEGMENTS[e["s"]]
        p = e["p"]
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e["neuf"]:
            if seg in ("repos", "marche_lente", "marche", "petite_course", "course", "escalier"):
                p.set_actor_location_and_rotation(ESCALIER if seg == "escalier" else DEPART, unreal.Rotator(0, 0, cap(0) if cap else 0), False, True)
            for k, v in drap.items():
                p.set_editor_property(k, v)
            e.update(neuf=False, tj0=tj, n=0, nv=0)
        t = tj - e["tj0"]
        if cap:
            c = math.radians(cap(t))
            p.add_movement_input(unreal.Vector(math.cos(c), math.sin(c), 0), 1.0, False)
        if t >= t0 + pas * e["n"]:
            releve(var, seg, e["n"], t)
            e["n"] += 1
        if ENV.get("VC_VUES") == "1" and e["nv"] < len(vues) and t >= vues[e["nv"]]:
            vue(var, seg, e["nv"])
            e["nv"] += 1
        if ENV.get("VC_CHEVEUX") and seg == "repos" and t > duree - 0.5 and not e.get("teintes_faites"):
            e["teintes_faites"] = teintes()
            return
        if t >= duree:
            e.update(s=e["s"] + 1, neuf=True)
            ecrit()
            if e["s"] >= len(SEGMENTS):
                e["v"] += 1
                e.update(ph="var" if e["v"] < len(VARIANTES) else "fin", t=now)
    elif e["ph"] == "fin":
        fin()


def ecrit():
    (SORTIE / "releves.json").write_text(json.dumps({"largeur_cm": LARGEUR, "res": RES, "releves": etat["rel"]}), encoding="utf-8")


def fin():
    ecrit()
    if etat.get("poses"):
        (SORTIE / "poses.json").write_text(json.dumps({"os": etat["os"], "poses": etat["poses"]}), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(poignee)
    log("fini", len(etat["rel"]))
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def tick(_dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        etat["err"] += 1
        if etat["err"] > 3:
            fin()


poignee = unreal.register_slate_post_tick_callback(tick)
