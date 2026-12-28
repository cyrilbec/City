"""Chantier M29 : ragdoll actif vérifié EN JEU (jeu dans l'éditeur, deux verrous) ; voir docs/UNREAL.md, « Ragdoll actif ».

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -RenderOffScreen -unattended -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_physique.py"

Prises (VC_PRISES, caméra de côté qui suit le joueur) :
  marche   marche puis arrêt net          mur      elle court contre un mur             choc     choc d'épaule (VCPhysique.choc)
  gros     choc fort : déséquilibre       chute    lâchée de 7,5 m : à terre, relevé   dos      projetée en arrière : relevé de l'autre côté
  coupe    même marche avec vc.physique 0
Une image toutes les VC_PAS s de temps de jeu, trace de `etat` à chaque image : physique_trace.json. Sorties : VC_SORTIE
(défaut out/vieux_carre/unreal/captures/physique).
"""
import json
import math
import os
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
SORTIE = Path(ENV.get("VC_SORTIE") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal" / "captures" / "physique")
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
PREMIER = float(ENV.get("VC_PREMIER") or 40)
PAS = float(ENV.get("VC_PAS") or 0.25)
PRISES = [x for x in (ENV.get("VC_PRISES") or "marche,mur,choc,gros,chute,dos,passant,marches,coupe").split(",") if x]
LIEU = [float(v) for v in (ENV.get("VC_LIEU") or "-6400,516,190,180").split(",")]     # x, y, z, cap : rue Bourbon, dégagée
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
OBJETS = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1]
e = {"phase": "debut", "t": time.time(), "i": 0, "trace": [], "cam": None, "err": 0}


def log(*a):
    unreal.log_warning("[jeu_physique] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def cmd(c):
    unreal.SystemLibrary.execute_console_command(monde(), c)


def etat():
    try:
        return json.loads(unreal.VCPhysiqueSousSysteme.etat(monde()))
    except Exception as ex:
        return {"erreur": str(ex)[:100]}


def trace(a, b):
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), a, b, OBJETS, True, [pion()], unreal.DrawDebugTrace.NONE, True)
    if isinstance(r, tuple):
        return r[1] if r[0] else None
    return r


def cherche_mur(depart):
    """Cap d'un mur vertical entre 2,5 et 9 m, à hauteur d'épaule et de hanche."""
    meilleur = None
    for k in range(36):
        a = math.radians(k * 10)
        d = unreal.Vector(math.cos(a), math.sin(a), 0)
        dist = []
        for h in (-20.0, 40.0):
            q = depart + unreal.Vector(0, 0, h)
            r = trace(q, q + d * 1500.0)
            dist.append(1e9 if r is None else r.to_tuple()[3])
        if abs(dist[0] - dist[1]) < 15 and 250 < dist[1] < 1500 and (meilleur is None or dist[1] < meilleur[0]):
            meilleur = (dist[1], k * 10)
    return meilleur


def pose(x, y, z, cap):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, cap), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -10, cap))


def passant():
    """Maillage de passant le plus proche (à moins de 60 m)."""
    p = pion().get_actor_location()
    meilleur = None
    for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.Actor):
        if a == pion() or a.get_attach_parent_actor() == pion():
            continue
        for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
            if m.is_visible() and (m.get_bone_index("Bip01-L-UpperArm") >= 0 or m.get_bone_index("upperarm_l") >= 0):
                d = (m.get_world_location() - p).length()
                if 200 < d < 6000 and (meilleur is None or d < meilleur[0]):
                    meilleur = (d, m)
    log("passant :", meilleur and (meilleur[0], meilleur[1].get_owner().get_name()))
    return meilleur and meilleur[1]


def marches():
    """Portail de la cathédrale : on la lâche de 2,5 m au-dessus des marches (cherchées par rayons)."""
    x, haut = 535.0, []
    pose(x, 22600.0, 220.0, -90.0)
    prec = None
    for y in range(21200, 20200, -10):
        r = trace(unreal.Vector(x, y, 400), unreal.Vector(x, y, -100))
        z = None if r is None else r.to_tuple()[5].z
        if z is not None and prec is not None and 6 < z - prec < 22:
            haut.append((y, z))
        prec = z
    log("marches :", haut[:8])
    if haut:
        y, z = haut[len(haut) // 2]
        pose(x, y, z + 320.0, -90.0)
        e["cap"] = -90.0


def capture(nom):
    f = SHOTS / nom
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(960, 540, nom)
    e["caps"].append(nom)


def dvec(cap):
    a = math.radians(cap)
    return unreal.Vector(math.cos(a), math.sin(a), 0)


def camera(cap, dist=330.0):
    p = pion().get_actor_location()
    cote = dvec(cap + 70)
    for s in (1, -1):
        pos = p + cote * (dist * s) + unreal.Vector(0, 0, 40)
        if trace(p + unreal.Vector(0, 0, 40), pos) is None:
            break
    e["offset"] = pos - p


def debut_prise():
    nom = PRISES[e["i"]]
    cmd("vc.physique %d" % (0 if nom == "coupe" else 1))
    cmd("vc.physique.journal 1")
    x, y, z, cap = LIEU
    pose(x, y, z, cap)
    e.update(prise=nom, t0=None, faits=set(), caps=[], k=-1, cap=cap)
    log("prise", nom)


DUREES = {"marche": 4.5, "coupe": 4.5, "mur": 6.0, "choc": 4.0, "gros": 4.8, "chute": 13.0, "dos": 11.0, "passant": 4.0, "marches": 12.0}


def une_fois(k):
    if k in e["faits"]:
        return False
    e["faits"].add(k)
    return True


def joue(nom, t):
    """Actions de la prise à l'instant t (s de jeu) ; rend vrai quand il faut photographier."""
    p = pion()
    cap = e["cap"]
    if t < 1.0:
        if une_fois("cam"):
            if nom == "mur":
                m = cherche_mur(p.get_actor_location())
                log("mur :", m)
                if m:
                    e["cap"] = cap = float(m[1])
                    p.set_actor_rotation(unreal.Rotator(0, 0, cap), False)
                    if m[0] > 450:
                        p.set_actor_location(p.get_actor_location() + dvec(cap) * (m[0] - 400), False, True)
            if nom == "passant":
                e["cible"] = passant()
                if e["cible"]:
                    q = e["cible"].get_world_location()
                    e["cap"] = cap = float(LIEU[3])
                    d = dvec(cap)
                    pose(q.x - d.x * 230, q.y - d.y * 230, q.z + 100, cap)
            if nom == "marches":
                marches()
                cap = e["cap"]
            camera(cap, 420.0 if nom in ("chute", "dos", "marches") else 260.0)
            if nom == "mur":
                # derrière elle, un peu de côté : en courant vers le mur, la caméra reste dans la rue
                e["offset"] = dvec(cap) * -230 + dvec(cap + 90) * 130 + unreal.Vector(0, 0, 70)
        return False
    t -= 1.0
    if nom in ("marche", "coupe"):
        try:
            p.set_editor_property("bCourse", True)
        except Exception:
            pass
        if t < 1.8:
            p.add_movement_input(dvec(cap), 1.0, False)
        return t > 1.2
    if nom == "mur":
        try:
            p.set_editor_property("bCourse", True)
        except Exception:
            pass
        if t < 3.0:
            p.add_movement_input(dvec(cap), 1.0, False)
        return t > 0.6
    if nom in ("choc", "gros"):
        if t > 2.0 and une_fois("choc"):
            d = dvec(cap + 90)
            v = 220.0 if nom == "choc" else 480.0
            unreal.VCPhysiqueSousSysteme.choc(monde(), p.get_actor_location() - d * 30 + unreal.Vector(0, 0, 40), d * v)
        return t > 1.9
    if nom == "chute":
        if une_fois("haut"):
            q = p.get_actor_location()
            p.set_actor_location(q + unreal.Vector(0, 0, 750), False, True)
        return True
    if nom == "passant":
        m = e.get("cible")
        if m and t < 2.0 and "touche" not in e["faits"]:
            v = m.get_world_location() - p.get_actor_location()
            n = math.hypot(v.x, v.y)
            if n < 60:
                e["faits"].add("touche")
            elif n > 1:
                p.add_movement_input(unreal.Vector(v.x / n, v.y / n, 0), 1.0, False)
        return t > 0.3
    if nom == "marches":
        return True
    if nom == "dos":
        if une_fois("lance"):
            unreal.VCPhysiqueSousSysteme.tomber(monde(), dvec(cap) * -350 + unreal.Vector(0, 0, 150))
        return True
    return False


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        e["err"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if e["err"] >= 3:
            e["phase"] = "fin"


def suite(ph):
    e.update(phase=ph, t=time.time())


def tick_interne():
    now, ph = time.time(), e["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(465.0, 27000.0, 300.0), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_phys"]
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 15:
            x, y, z, cap = LIEU
            pose(x, y, z, cap)
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_phys"):
                    e["cam"] = a
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 30:
            debut_prise()
            suite("prise")
    elif ph == "prise":
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj") == tj:
            return
        e["tj"] = tj
        if e["t0"] is None:
            e["t0"] = tj
        t = tj - e["t0"]
        nom = e["prise"]
        photo = joue(nom, t)
        if "offset" in e:
            q = pion().get_actor_location()
            pos = q + e["offset"]
            cam = e["cam"]
            cam.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, q - unreal.Vector(0, 0, 10)), False, True)
            pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
            if une_fois("vue"):
                cam.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", 55.0)
                pc.set_view_target_with_blend(cam, 0.0)
        s = etat()
        s.update(prise=nom, t=round(t, 3))
        e["trace"].append(s)
        k = int(t / PAS)
        if photo and k != e["k"]:
            e["k"] = k
            capture("phys_%s_%02d.png" % (nom, len(e["caps"])))
        if t > DUREES.get(nom, 4.0):
            log(nom, "fin :", json.dumps(s))
            e["i"] += 1
            if e["i"] >= len(PRISES):
                suite("ecriture")
            else:
                e["offset"] = e["offset"]
                debut_prise()
    elif ph == "ecriture":
        if now - e["t"] > 8:
            n = 0
            for f in SHOTS.glob("phys_*.png"):
                shutil.copy2(f, SORTIE / f.name)
                f.unlink()
                n += 1
            (SORTIE / "physique_trace.json").write_text(json.dumps(e["trace"]), encoding="utf-8")
            log(n, "images dans", SORTIE)
            suite("fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(e["cb"])
        LES.editor_request_end_play()
        unreal.SystemLibrary.quit_editor()


e["cb"] = unreal.register_slate_post_tick_callback(tick)
