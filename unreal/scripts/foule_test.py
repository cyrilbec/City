"""Essai de visibilité des personnages dans l'éditeur : quatre variantes alignées sur la place Jackson, vues de face (foulevue_test.png)."""
import json, math, os, time
from pathlib import Path
import unreal
PROJET = Path(unreal.Paths.project_dir())
EXPORT = PROJET.parent.parent / "out" / "vieux_carre" / "unreal"
SORTIE = EXPORT / "captures"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
ACT = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
etat = {"phase": "debut", "t": time.time(), "n": 0}
def log(*a):
    l = "[foule_test] " + " ".join(str(x) for x in a)
    unreal.log(l)
    with open(SORTIE / "foulevue_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + l + "\n")
def tick(dt):
    e = etat; now = time.time()
    if e["phase"] == "debut":
        SORTIE.mkdir(parents=True, exist_ok=True)
        lb = unreal.WorldPartitionBlueprintLibrary
        lb.load_actors([d.guid for d in lb.get_actor_descs() if not str(d.folder_path).startswith(("Foule", "HLOD"))])
        LES.editor_set_game_view(True)
        u = CAMS["square"]["unreal"]
        cam = unreal.Vector(*u["lieu_cm"])
        yaw = u["rotation_deg"]["yaw"]
        e.update(phase="spawn", t=now, cam=cam, yaw=yaw)
    elif e["phase"] == "spawn":
        if now - e["t"] < 40:
            return
        cam, yaw = e["cam"], e["yaw"]
        r = math.radians(yaw); fx, fy = math.cos(r), math.sin(r); dx, dy = -fy, fx
        sm = unreal.load_asset("/Game/Passants/Personnages/Female_Party_02/SKM_Female_Party_02_v0")
        anim = unreal.load_asset("/Game/Passants/Animations/F/A_F_attente")
        bp = unreal.load_asset("/Game/Foule/BP_Figurant").generated_class()
        sol = cam.z - 165
        res = unreal.SystemLibrary.line_trace_single(UES.get_editor_world(), unreal.Vector(cam.x + fx * 400, cam.y + fy * 400, cam.z + 500), unreal.Vector(cam.x + fx * 400, cam.y + fy * 400, cam.z - 2000),
                                                     unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        log("trace sol", res)
        try:
            sol = res.to_tuple()[4].z if hasattr(res, "to_tuple") else sol
        except Exception as ex:
            log("trace", ex)
        log("sol", sol, "cam", cam)
        rot = unreal.Rotator(0, 0, yaw + 180)
        for k in range(4):
            loc = unreal.Vector(cam.x + fx * 450 + dx * (k - 1.5) * 90, cam.y + fy * 450 + dy * (k - 1.5) * 90, sol)
            if k < 3:
                a = ACT.spawn_actor_from_class(unreal.SkeletalMeshActor, loc, rot)
                c = a.skeletal_mesh_component
                c.set_skeletal_mesh_asset(sm)
                c.set_world_rotation(unreal.Rotator(0, 0, yaw + 90), False, False)
                if k == 1:
                    c.override_animation_data(anim, True, True, 0.5, 1.0)
                if k == 2:
                    for i in range(len(c.get_materials())):
                        c.set_material(i, unreal.load_asset("/Engine/EngineMaterials/WorldGridMaterial"))
                log("variante", k, [m.get_name() if m else None for m in c.get_materials()])
            else:
                a = ACT.spawn_actor_from_class(bp, loc, rot)
                m = next(x for x in a.get_components_by_class(unreal.SceneComponent) if x.get_name() == "Mesh")
                m.set_skeletal_mesh_asset(sm)
                m.override_animation_data(anim, True, True, 0.5, 1.0)
                log("variante BP", m.get_world_location(), m.get_world_rotation(), m.get_world_scale())
        e.update(phase="vise", t=now)
    elif e["phase"] == "vise":
        UES.set_level_viewport_camera_info(e["cam"], unreal.Rotator(0, -8, e["yaw"]))
        LES.set_level_viewport_fov(60, LES.get_active_viewport_config_key())
        if now - e["t"] > 10:
            f = SORTIE / "foulevue_test.png"
            if f.exists(): f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot 1600x900 filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=now, f=f)
    elif e["phase"] == "ecriture":
        if (e["f"].exists() and now - e["t"] > 4) or now - e["t"] > 60:
            log("capture", e["f"].exists())
            unreal.unregister_slate_post_tick_callback(h)
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
def sur(dt):
    try: tick(dt)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(h)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
h = unreal.register_slate_post_tick_callback(sur)
