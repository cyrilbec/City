"""Vues de près des passants dans l'éditeur (sans jeu), de jour puis de nuit : visage, tissus, mains, sac de courses, téléphone, musicien et son public, peintre.

Verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe .../VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900 -nosplash -NoLoadingScreen "-ExecCmds=py .../foule_pres.py"
Lit out/<ville>/unreal/foule_temoins.json (écrit par l'étape `placer` de foule.py : un exemple de chaque cas), charge les acteurs de la foule à moins de VC_RAYON cm
(3500) de chacun, photographie : out/<ville>/unreal/captures/pres_<jour|nuit>_<cas>_<n>.png ; journal pres_journal.txt. VC_MOMENTS=jour,nuit ; VC_CAS=sac,tel,musicien,peintre,passant ;
VC_STYLE=soubassophone,trompette : seulement ces musiciens.
"""
import json
import math
import os
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = EXPORT / "captures"
RAYON = float(ENV.get("VC_RAYON") or 3500)
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MOMENTS = [m for m in (ENV.get("VC_MOMENTS") or "jour,nuit").split(",") if m]
CAS = [c for c in (ENV.get("VC_CAS") or "sac,tel,musicien,peintre,passant").split(",") if c]
STYLES = [s for s in (ENV.get("VC_STYLE") or "").split(",") if s]
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
TEMOINS = [t for t in json.loads((EXPORT / "foule_temoins.json").read_text(encoding="utf-8")) if not STYLES or t.get("style") in STYLES]
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
DIAG = ENV.get("VC_DIAG") == "1"              # une vue du premier passant répétée sous des réglages différents (cherche pourquoi les personnages sont sombres)
VARIANTES = ["base", "bpteint1", "bptout1", "bpteintreel"]
etat = {"phase": "debut", "t": time.time(), "i": 0, "cibles": [], "moment": 0}


def log(*a):
    ligne = "[pres] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "pres_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def tous():
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()


def ue(x, y, z):
    return unreal.Vector(x * 100.0, -y * 100.0, z * 100.0)


def libre(base, dz, cap, ang, d, h):
    """Position de caméra à la distance d (cm) et à la hauteur h du témoin dans la direction cap + ang, la première (en tournant de plus en plus et en se rapprochant)
    dont la vue vers sa tête n'est pas coupée par un mur, un véhicule ou un arbre (tir de rayon de visibilité)."""
    monde = UES.get_editor_world()
    cible = unreal.Vector(base.x, base.y, base.z + dz)
    for da in (0, 20, -20, 40, -40, 65, -65, 90, -90, 125, -125, 180):
        for k in (1.0, 0.8, 0.62):
            r = math.radians(cap + ang + da)
            cam = unreal.Vector(base.x + d * k * math.cos(r), base.y + d * k * math.sin(r), base.z + h)
            v = cible - cam
            fin = cam + v * (1.0 - 50.0 / max(v.length(), 60.0))
            try:
                res = unreal.SystemLibrary.line_trace_single(monde, cam, fin, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
                touche = res[0] if isinstance(res, tuple) else bool(res)
            except Exception as ex:
                log("tir de rayon impossible :", str(ex)[:80])
                return cam, 0
            if not touche:
                return cam, da
    log("aucune vue libre autour de", base)
    r = math.radians(cap + ang)
    return unreal.Vector(base.x + d * math.cos(r), base.y + d * math.sin(r), base.z + h), None


def monte_vues():
    """Liste (nom, caméra, rotation) d'après les témoins ; les acteurs sont retrouvés par leur étiquette."""
    par_nom = {a.get_actor_label(): a for a in tous()}
    vues = []
    for t in TEMOINS:
        if t["cas"] not in CAS:
            continue
        a = par_nom.get(t["nom"])
        if a is None:
            log("acteur absent :", t["nom"])
            continue
        m = next((c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Mesh"), a.root_component)
        loc = m.get_world_location()
        fwd = m.get_right_vector()
        # le mesh regarde +Y en repère local, le composant est tourné de -90 degrés : l'avant du composant est la direction du regard
        cap = math.degrees(math.atan2(fwd.y, fwd.x))
        n = sum(1 for v in vues if v[0].startswith(t["cas"]))
        cas = t["cas"] + (("_" + t["style"]) if t.get("style") else "")
        base = unreal.Vector(loc.x, loc.y, loc.z)
        if t["cas"] in ("sac", "tel", "passant"):
            for suf, d, h, dz, ang in (("trois_quarts", 280, 140, 105, 35), ("visage", 120, 165, 160, 20)):
                cam, da = libre(base, dz, cap, ang, d, h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
        elif t["cas"] == "musicien":
            grand = (("entier", 480, 170, 125, -20),) if t.get("style") == "soubassophone" else ()      # le pavillon monte à 2,5 m
            for suf, d, h, dz, ang in (("public", 420, 160, 90, 25), ("proche", 230, 150, 120, -25), *grand):
                cam, da = libre(base, dz, cap, ang, d, h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
        elif t["cas"] == "peintre":
            for suf, d, h, dz, ang in (("trois_quarts", 330, 160, 100, 150), ("proche", 210, 150, 120, 120)):
                cam, da = libre(base, dz, cap, ang, d, h)
                vues.append((f"{cas}_{n}_{suf}", cam, base.z + dz, base))
    if DIAG:
        v = next((x for x in vues if x[0].startswith("passant") and x[0].endswith("visage")), None)
        vues = [(f"diag_{k}_{v[0]}", v[1], v[2], v[3]) for k in VARIANTES] if v else []
    return vues


def bp_neuf(base, cam):
    """Un BP_Passant tout neuf (créé maintenant) avec le maillage du premier passant, de l'autre côté : le noir vient-il du Blueprint ou des acteurs enregistrés ?"""
    cible = next(a for a in tous() if a.get_actor_label() == "Passant_0")
    m = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
    cls = unreal.load_object(None, "/Game/Foule/BP_Passant.BP_Passant_C")
    v = unreal.Vector(base.x - cam.x, base.y - cam.y, 0)
    n = math.hypot(v.x, v.y) or 1.0
    pos = unreal.Vector(base.x + v.y / n * 70, base.y - v.x / n * 70, base.z)
    a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(cls, pos, cible.get_actor_rotation())
    a.set_actor_label("BPneuf_diag")
    c = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent))
    c.set_skeletal_mesh_asset(m.get_editor_property("skeletal_mesh_asset"))
    c.set_relative_scale3d(unreal.Vector(0.9575, 0.9575, 0.9575))
    c.override_animation_data(unreal.load_asset("/Game/Passants/Animations/M/A_M_marche"), True, True, 0.4, 1.0)
    a.set_actor_location(base, False, False)
    cp = unreal.CustomPrimitiveData()
    cp.set_editor_property("data", [1, 1, 1, 1, 1, 1, 0.84, 0.72, 0.62])
    c.set_editor_property("custom_primitive_data", cp)
    cible.set_is_temporarily_hidden_in_editor(True)
    log("BP neuf posé", pos, [str(x.get_name()) for x in c.get_materials()], "echelle", c.get_world_scale())


def clone(base, cam, anim_clone=False):
    """Un SkeletalMeshActor ordinaire (comme dans le banc d'essai) avec le même maillage que le premier passant, à 70 cm de lui sur le côté, pour savoir si le noir vient de la scène ou de l'acteur."""
    cible = next(a for a in tous() if a.get_actor_label() == "Passant_0")
    m = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
    sm = m.get_editor_property("skeletal_mesh_asset")
    v = unreal.Vector(base.x - cam.x, base.y - cam.y, 0)
    n = math.hypot(v.x, v.y) or 1.0
    pos = unreal.Vector(base.x - v.y / n * 70, base.y + v.x / n * 70, base.z)
    a = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SkeletalMeshActor, pos, unreal.Rotator(0, 0, 0))
    a.set_actor_label("Clone_diag")
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sm)
    c.set_world_rotation(m.get_world_rotation(), False, False)
    c.set_world_scale3d(m.get_world_scale())
    cp = unreal.CustomPrimitiveData()
    cp.set_editor_property("data", [1, 1, 1, 1, 1, 1, 0.84, 0.72, 0.62])
    c.set_editor_property("custom_primitive_data", cp)
    if anim_clone:
        ad = m.get_editor_property("animation_data")
        an = ad.get_editor_property("anim_to_play")
        log("animation du passant :", an.get_name() if an else None)
        c.override_animation_data(an, True, False, 0.4, 0.0)
    log("clone posé", pos, [str(x.get_name()) for x in c.get_materials()])


def variante(nom):
    """Applique la variante de diagnostic `nom` au premier passant (matériau uni, MegaLights coupée...) ; chaque variante annule la précédente."""
    cmd = lambda c: unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), c)
    cmd("r.MegaLights 1")
    pas = [a for a in tous() if a.get_actor_label().startswith(("Passant", "Fige"))]
    for a in pas:
        m = next((c for c in a.get_components_by_class(unreal.SkeletalMeshComponent)), None)
        if m is None:
            continue
        if nom == "gris":
            gris = unreal.load_asset("/Engine/EngineMaterials/WorldGridMaterial")
            for i in range(len(m.get_materials())):
                m.set_material(i, gris)
        else:
            sm = m.get_editor_property("skeletal_mesh_asset")
            for i, st in enumerate(sm.get_editor_property("materials")):
                m.set_material(i, st.get_editor_property("material_interface"))
        cp = unreal.CustomPrimitiveData()
        if nom == "cpd1":
            cp.set_editor_property("data", [1, 1, 1, 1, 1, 1, 0.7, 0.55, 0.45])
            m.set_editor_property("custom_primitive_data", cp)
        elif nom == "cpd0":
            cp.set_editor_property("data", [0.0] * 9)
            m.set_editor_property("custom_primitive_data", cp)
        elif nom == "teint":
            cp.set_editor_property("data", [1, 1, 1, 1, 1, 1, 1, 1, 1])
            m.set_editor_property("custom_primitive_data", cp)
        if a.get_actor_label() == "Passant_0" and nom == "base":
            log("CPD de", a.get_actor_label(), list(m.get_editor_property("custom_primitive_data").get_editor_property("data")), "x", round(a.get_actor_location().x))
        if nom == "chaine1":
            try:
                m.set_editor_property("lighting_channels", unreal.LightingChannels(channel0=True, channel1=True, channel2=False))
            except Exception as ex:
                log("canaux de lumière :", str(ex)[:80])
    if nom == "mega0":
        cmd("r.MegaLights 0")
    log("variante :", nom, "sur", len(pas), "acteurs")


def tick(dt):
    e = etat
    now = time.time()
    if e["phase"] == "debut":
        SORTIE.mkdir(parents=True, exist_ok=True)
        lb = unreal.WorldPartitionBlueprintLibrary
        pts = [ue(t["x"], t["y"], 0) for t in TEMOINS]                   # tous les témoins : les limites d'un agent englobent son chemin, son centre n'est pas sa position
        guids = []
        for d in lb.get_actor_descs():
            fp = str(d.folder_path)
            if fp.startswith("HLOD"):
                continue
            if fp.startswith("Foule"):
                b = d.bounds
                cx, cy = (b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2
                if not any(math.hypot(cx - p.x, cy - p.y) < RAYON for p in pts):
                    continue
            guids.append(d.guid)
        lb.load_actors(guids)
        LES.editor_set_game_view(True)
        log("acteurs chargés :", len(guids), "; témoins :", len(pts))
        e.update(phase="attente", t=now)
    elif e["phase"] == "attente":
        if now - e["t"] > PREMIER:
            e["cibles"] = monte_vues()
            log("vues :", [c[0] for c in e["cibles"]])
            e.update(phase="vise" if e["cibles"] else "fin", t=now, i=0)
    elif e["phase"] == "vise":
        nom, cam, zc, base = e["cibles"][e["i"]]
        if DIAG and e.get("appl") != e["i"]:
            variante(nom.split("_")[1])
            k = nom.split("_")[1]
            cible = next((a for a in tous() if a.get_actor_label() == "Passant_0"), None)
            if k == "cloneanim":
                clone(base, cam, False)
            elif k == "cloneici" and cible:
                mm = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
                cible.set_is_temporarily_hidden_in_editor(True)
                cl = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).spawn_actor_from_class(unreal.SkeletalMeshActor, cible.get_actor_location(), unreal.Rotator(0, 0, 0))
                cl.set_actor_label("CloneIci_diag")
                cc = cl.skeletal_mesh_component
                cc.set_skeletal_mesh_asset(mm.get_editor_property("skeletal_mesh_asset"))
                cc.set_world_location(mm.get_world_location(), False, False)
                cc.set_world_rotation(mm.get_world_rotation(), False, False)
                cc.set_world_scale3d(mm.get_world_scale())
                cp = unreal.CustomPrimitiveData()
                cp.set_editor_property("data", list(mm.get_editor_property("custom_primitive_data").get_editor_property("data")))
                cc.set_editor_property("custom_primitive_data", cp)
                log("clone au même endroit", mm.get_world_location())
            elif k in ("bpteint1", "bptout1", "bpteintreel") and cible:
                mm = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
                if k == "bpteint1":
                    vals = {6: 1.0, 7: 1.0, 8: 1.0}
                elif k == "bptout1":
                    vals = {i: 1.0 for i in range(9)}
                else:
                    vals = {6: 0.84, 7: 0.72, 8: 0.62}
                for i, v in vals.items():
                    mm.set_custom_primitive_data_float(i, v)
                log("CPD poussé :", k, vals)
            elif k in ("cicoll", "ciprof"):
                cc = next(a for a in tous() if a.get_actor_label() == "CloneIci_diag").skeletal_mesh_component
                if k == "cicoll":
                    cc.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
                else:
                    cc.set_collision_profile_name("NoCollision")
                log("clone modifié :", k)
            elif k in ("cianim", "ciechelle", "ciflag"):
                cc = next(a for a in tous() if a.get_actor_label() == "CloneIci_diag").skeletal_mesh_component
                if k == "cianim":
                    cc.override_animation_data(unreal.load_asset("/Game/Passants/Animations/M/A_M_marche"), True, True, 0.4, 1.0)
                elif k == "ciechelle":
                    cc.set_relative_scale3d(unreal.Vector(0.9575, 0.9575, 0.9575))
                else:
                    cc.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ONLY_TICK_POSE_WHEN_RENDERED)
                log("clone modifié :", k)
            elif k == "bpfresh":
                bp_neuf(base, cam)
            elif k == "bpechelle1" and cible:
                mm = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
                mm.set_relative_scale3d(unreal.Vector(1, 1, 1))
            elif k == "bpsansanim" and cible:
                mm = next(c for c in cible.get_components_by_class(unreal.SkeletalMeshComponent))
                mm.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT)
            e["appl"] = e["i"]
            e["t"] = now
        yaw = math.degrees(math.atan2(base.y - cam.y, base.x - cam.x))
        pitch = math.degrees(math.atan2(zc - cam.z, math.hypot(base.x - cam.x, base.y - cam.y)))
        UES.set_level_viewport_camera_info(cam, unreal.Rotator(0, pitch, yaw))
        LES.set_level_viewport_fov(45 if nom.endswith("visage") else 60, LES.get_active_viewport_config_key())
        if now - e["t"] > 5:
            f = SORTIE / f"pres_{MOMENTS[e['moment']]}_{nom}.png"
            if f.exists():
                f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot 1600x900 filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=now, fichier=f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            log("capture", "ok" if f.exists() else "ABSENTE", f.name)
            e["i"] += 1
            e.update(phase="vise" if e["i"] < len(e["cibles"]) else "suite", t=now)
    elif e["phase"] == "suite":
        e["moment"] += 1
        if e["moment"] >= len(MOMENTS):
            e["phase"] = "fin"
            return
        sys.path.insert(0, str(Path("E:/Cities/CityGame/unreal/scripts")))
        import ciel
        if MOMENTS[e["moment"]] == "nuit":
            ciel.applique_nuit(CAMS, export=EXPORT)
        else:
            ciel.applique_mode_jour()
        log("moment :", MOMENTS[e["moment"]])
        e.update(phase="vise", i=0, t=now + 25)             # le temps que lumières et ciel se stabilisent
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        if "nuit" in MOMENTS:
            sys.path.insert(0, str(Path("E:/Cities/CityGame/unreal/scripts")))
            import ciel
            ciel.regle_nuit(0.0)
        log("terminé")
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def tick_sur(dt):
    try:
        tick(dt)
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick_sur)
