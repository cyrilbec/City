"""Vérification EN JEU de Camille (héroïne MetaHuman de heros.py) : captures de face, de profil, de trois-quarts dos, en marche, en course, à l'arrêt, au demi-tour,
sur les marches du portail, et mesures de ses pieds (glissement, écart au sol par rapport au mannequin masqué qui joue ABP_Promeneur).
ÉCRIT SANS UNREAL (phase 1), JAMAIS LANCÉ : à corriger lors de la phase 2. Même principe que jeu_deplacement.py (jeu dans l'éditeur ; deux verrous, voir docs/UNREAL.md) :

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_heros.py"

Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures) : `heros_<nom><ETIQ>.png`, `heros_mesures<ETIQ>.json` (composants trouvés, glissement, écarts), `heros_trace<ETIQ>.json`.
Variables : VC_PERSO (0 Camille, 1 Rémy), VC_PREMIER (s d'attente des shaders, 60), VC_ETIQ, VC_NUIT=1 (touche N après le chargement : tout le parcours de nuit), VC_SEGMENTS (liste), VC_SORTIE.
Les paires « a » / « b » d'un même nom sont prises à 0,15 s d'écart pour voir bouger cheveux et tissu (arrêt brusque, demi-tour, course).
"""
import ctypes
import json
import math
import os
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ETIQ = ENV.get("VC_ETIQ") or ""
NUIT = ENV.get("VC_NUIT") == "1"
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
user32 = ctypes.windll.user32

DEPART = (1000.0, 29800.0, 220.0)       # square Jackson, ligne droite vers la cathédrale (-Y), comme jeu_deplacement.py
MARCHES = (535.0, 22300.0, 220.0)
AVANT, DROITE, ARRIERE = (0, -1, 0), (1, 0, 0), (0, 1, 0)

# (nom, durée s, direction, drapeaux, [(instant, capture, mode)], téléportation) ; modes : face, profil, trois_quarts (dos), arriere (caméra de jeu), cote
SEGMENTS = [
    ("repos", 8.0, None, {"bCourse": False, "bLent": False, "bSprint": False},
     [(1.2, "entier_face", "entier_face"), (1.8, "entier_profil", "entier_profil"), (2.6, "face", "face"), (3.2, "visage34", "visage34"), (3.8, "profil", "profil"),
      (4.2, "pieds", "pieds"), (4.9, "trois_quarts_repos", "trois_quarts"), (6.2, "repos_arriere", "arriere")], (DEPART, -90.0)),
    ("marche", 6.0, AVANT, {}, [(2.5, "marche_dos", "trois_quarts"), (3.5, "marche_cote", "cote"), (5.0, "marche_arriere", "arriere")], None),
    ("course", 9.0, AVANT, {"bSprint": True}, [(6.0, "course_a", "cote"), (6.15, "course_b", "cote"), (8.0, "course_dos", "trois_quarts")], None),
    ("arret", 4.0, None, {"bCourse": False, "bSprint": False}, [(0.15, "arret_a", "cote"), (0.3, "arret_b", "cote"), (1.2, "arret_c", "cote")], None),
    ("demitour", 4.0, ARRIERE, {}, [(0.5, "demitour_a", "arriere"), (0.65, "demitour_b", "arriere"), (1.2, "demitour_c", "cote")], None),
    ("arret2", 2.0, None, {}, [], None),
    ("marches", 22.0, AVANT, {}, [(8.0, "marches_a", "arriere"), (12.0, "marches_b", "cote"), (16.0, "marches_c", "trois_quarts")], (MARCHES, -90.0)),
]
LIBRE = ((1470.0, 27300.0, 220.0), -90.0)       # allée dégagée (2 000 cm sans obstacle vers -Y)


def seq(nom, t0, dt, n, mode):
    return [(t0 + dt * i, f"{nom}_{i}", mode) for i in range(n)]


if ENV.get("VC_PLANCHE") == "m1":              # posture (chantier M1, posture.py) : repos et marche de face et de profil, même cadrage avant et après
    SEGMENTS = [
        ("repos_m1", 6.0, None, {"bCourse": False, "bLent": False, "bSprint": False},
         [(3.0, "m1_repos_face", "m1_face"), (3.6, "m1_repos_profil", "m1_profil"), (4.2, "m1_repos_pieds", "m1_pieds"), (4.8, "m1_repos_dos", "m1_dos")], LIBRE),
        ("marche_m1f", 5.5, AVANT, {}, seq("m1_marche_face", 2.6, 0.25, 6, "m1_face"), LIBRE),
        ("arret_m1", 3.0, None, {}, [], None),
        ("marche_m1p", 5.5, AVANT, {}, seq("m1_marche_profil", 2.6, 0.25, 6, "m1_profil"), LIBRE),
        ("arret_m1b", 4.0, None, {}, [(3.2, "m1_arret_face", "m1_face"), (3.6, "m1_arret_pieds", "m1_pieds")], None),
    ]
elif ENV.get("VC_PLANCHE"):                     # séquences de contrôle : 8 images par mouvement, vues de derrière (caméra de jeu) puis de trois-quarts face
    SEGMENTS = SEGMENTS[:1] + [
        ("vent_p", 4.0, None, {"bCourse": False, "bSprint": False}, seq("sE_vent", 0.2, 0.45, 8, "tq_avant"), LIBRE),
        ("marche_p", 6.5, AVANT, {}, seq("sA_marche", 2.0, 0.5, 8, "arriere"), LIBRE),
        ("arret_p", 3.2, None, {"bCourse": False, "bSprint": False}, seq("sB_arret", 0.05, 0.4, 8, "arriere"), None),
        ("demitour_p", 4.2, ARRIERE, {}, seq("sC_demitour", 0.15, 0.5, 8, "arriere"), None),
        ("course_p", 7.0, AVANT, {"bSprint": True}, seq("sD_course", 3.0, 0.5, 8, "arriere"), LIBRE),
        ("arret_q", 2.5, None, {"bCourse": False, "bSprint": False}, [], None),
        ("marche_q", 6.5, AVANT, {}, seq("tA_marche", 2.0, 0.5, 8, "tq_avant"), LIBRE),
        ("course_q", 6.5, AVANT, {"bSprint": True}, seq("tB_course", 3.0, 0.5, 8, "tq_avant"), LIBRE),
    ]
    if ENV.get("VC_PLANCHE") == "2":           # robe portefeuille (20/12) : chaque mouvement vu de face, de profil et de dos (6 images à 0,3 s), plus le haut de près
        SEGMENTS = SEGMENTS[:1] + [("buste", 3.0, None, {"bCourse": False, "bSprint": False},
                                    [(0.5, "r2_buste_face", "buste"), (1.2, "r2_buste_tq", "buste_tq"), (1.9, "r2_buste_dos", "buste_dos"), (2.5, "r2_entier_face", "entier_face"),
                                     (2.9, "r2_entier_profil", "entier_profil")], LIBRE)]
        for vue, mode in (("f", "avant"), ("p", "cote"), ("d", "dos")):
            SEGMENTS += [
                (f"marche_{vue}", 5.0, AVANT, {"bCourse": False, "bSprint": False}, seq(f"r2_marche_{vue}", 2.6, 0.3, 6, mode), LIBRE),
                (f"arret_{vue}", 2.4, None, {}, seq(f"r2_arret_{vue}", 0.05, 0.3, 6, mode), None),
                (f"demitour_{vue}", 3.0, ARRIERE, {}, seq(f"r2_demitour_{vue}", 0.1, 0.3, 6, mode), None),
                (f"pause_{vue}", 1.5, None, {}, [], None),
                (f"course_{vue}", 5.0, AVANT, {"bSprint": True}, seq(f"r2_course_{vue}", 3.0, 0.3, 6, mode), LIBRE),
                (f"stop_{vue}", 2.0, None, {"bSprint": False}, [], None),
            ]
    if ENV.get("VC_SEGMENTS"):
        SEGMENTS = [s for s in SEGMENTS if s[0] in ENV["VC_SEGMENTS"].split(",") or s[0] == "repos"]
elif ENV.get("VC_SEGMENTS"):
    veut = ENV["VC_SEGMENTS"].split(",")
    SEGMENTS = [s for s in SEGMENTS if s[0] in veut or s[0] == "repos"]

SEGMENTS_SAUT = ("saut", 3.5, AVANT, {}, [(1.15, "saut_a", "cote"), (1.35, "saut_b", "cote"), (1.6, "saut_c", "cote"), (2.0, "saut_d", "cote")], LIBRE)
if "saut" in (ENV.get("VC_SEGMENTS") or ""):
    SEGMENTS = SEGMENTS + [SEGMENTS_SAUT]
if ENV.get("VC_REPOS_LIBRE"):                  # repos sur l'allée dégagée (sol plat sans haie)
    SEGMENTS = [s[:5] + (LIBRE,) if s[0] == "repos" else s for s in SEGMENTS]
if ENV.get("VC_SANS_TP"):                     # autre carte (bayou) : on reste au départ du niveau
    SEGMENTS = [s[:5] + (None,) for s in SEGMENTS]

etat = {"phase": "debut", "t": time.time(), "n": 0, "trace": [], "seg": 0, "t_seg": None, "caps": [], "demandees": set(), "cam": None, "info": {}}


def log(*a):
    unreal.log_warning("[jeu_heros] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    p = unreal.GameplayStatics.get_player_pawn(w, 0) if w else None
    return p


def regle(p, nom, v):
    snake = "".join("_" + c.lower() if c.isupper() else c for c in nom).lstrip("_")
    for n in (nom, snake):
        try:
            p.set_editor_property(n, v)
            return True
        except Exception:
            pass
    log("variable non réglée :", nom)
    return False


def touche(vk):
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(0.15)
    user32.keybd_event(vk, 0, 2, 0)


def camille(p):
    """(acteur enfant, composant Body, composant Face) ou None."""
    if "cac" not in etat["info"]:
        cac = None
        for c in p.get_components_by_class(unreal.ChildActorComponent):
            cac = c
        etat["info"]["cac"] = cac
    cac = etat["info"]["cac"]
    if cac is None:
        return None
    a = cac.get_editor_property("child_actor")
    if a is None:
        return None
    if etat["info"].get("acteur") != a.get_name():                 # le personnage a changé (vc.personnage)
        etat["info"].pop("body", None)
        etat["info"]["acteur"] = a.get_name()
    if "body" not in etat["info"]:
        smc = {str(c.get_name()): c for c in a.get_components_by_class(unreal.SkeletalMeshComponent)}
        etat["info"]["body"] = smc.get("Body")
        etat["info"]["face"] = smc.get("Face")
        etat["info"]["composants"] = {
            "skeletal": sorted(smc),
            "cloth": [str(c.get_name()) for c in a.get_components_by_class(unreal.ChaosClothComponent)] if hasattr(unreal, "ChaosClothComponent") else None,
            "chaos_cloth": [str(c.get_name()) for c in a.get_components_by_class(unreal.ChaosClothComponent)] if hasattr(unreal, "ChaosClothComponent") else None,
            "groom": [str(c.get_name()) for c in a.get_components_by_class(unreal.GroomComponent)] if hasattr(unreal, "GroomComponent") else None,
            "anim_class_corps": str(smc["Body"].get_editor_property("anim_class")) if "Body" in smc else None,
        }
        log("Camille :", json.dumps(etat["info"]["composants"]))
    return a, etat["info"]["body"], etat["info"]["face"]


def tete(p):
    c = camille(p)
    if c and c[1] is not None:
        return c[1].get_socket_location("head")
    return p.get_actor_location() + unreal.Vector(0, 0, 60)


def capture(nom, mode):
    p = pion()
    w, h = 1600, 900
    n = f"heros_{nom}{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    if mode != "arriere":
        loc, rot = p.get_actor_location(), p.get_actor_rotation()
        av, dr = rot.get_forward_vector(), rot.get_right_vector()
        t = tete(p)
        if mode in ("m1_face", "m1_profil", "m1_dos"):        # M1 : plein pied, objectif long, à hauteur des hanches
            k = {"m1_face": av, "m1_profil": dr, "m1_dos": av * -1.0}[mode]
            pos, cible, fov = loc + k * 600.0 + unreal.Vector(0, 0, -8), loc + unreal.Vector(0, 0, -8), 38.0
        elif mode == "m1_pieds":                               # M1 : jambes de face, de près
            pos, cible, fov = loc + av * 280.0 + unreal.Vector(0, 0, -55), loc + unreal.Vector(0, 0, -62), 34.0
        elif mode == "cote" and ENV.get("VC_PLANCHE") == "2":
            pos, cible, fov = loc + dr * 400.0 + unreal.Vector(0, 0, 25), loc + unreal.Vector(0, 0, -10), 40.0
        elif mode == "face":
            pos, cible, fov = t + av * 110.0 + unreal.Vector(0, 0, 5), t, 28.0
        elif mode == "profil":
            pos, cible, fov = t + dr * 110.0 + unreal.Vector(0, 0, 5), t, 28.0
        elif mode == "entier_face":
            pos, cible, fov = loc + av * 190.0 - dr * 190.0 + unreal.Vector(0, 0, 25), loc + unreal.Vector(0, 0, -5), 62.0
        elif mode == "entier_profil":
            pos, cible, fov = loc + dr * 380.0 + unreal.Vector(0, 0, 20), loc + unreal.Vector(0, 0, -5), 62.0
        elif mode == "pieds":
            pos, cible, fov = loc + av * 110.0 + dr * 80.0 + unreal.Vector(0, 0, -55), loc + unreal.Vector(0, 0, -85), 40.0
        elif mode == "tq_avant":
            pos, cible, fov = loc + av * 380.0 + dr * 250.0 + unreal.Vector(0, 0, 90), loc + unreal.Vector(0, 0, -5), 46.0
        elif mode == "avant":                                # de face, en suivant le mouvement
            pos, cible, fov = loc + av * 400.0 + unreal.Vector(0, 0, 25), loc + unreal.Vector(0, 0, -10), 40.0
        elif mode == "dos":
            pos, cible, fov = loc - av * 400.0 + unreal.Vector(0, 0, 25), loc + unreal.Vector(0, 0, -10), 40.0
        elif mode in ("buste", "buste_tq", "buste_dos"):
            k = {"buste": av, "buste_tq": av * 0.75 + dr * 0.66, "buste_dos": av * -1.0}[mode]
            pos, cible, fov = t + k * 150.0 + unreal.Vector(0, 0, -25), t + unreal.Vector(0, 0, -38), 30.0
        elif mode == "visage34":
            pos, cible, fov = t + (av * 0.8 + dr * 0.6) * 110.0 + unreal.Vector(0, 0, 5), t, 28.0
        elif mode == "trois_quarts":
            pos, cible, fov = loc + av * -260.0 + dr * 130.0 + unreal.Vector(0, 0, 70), loc + unreal.Vector(0, 0, 10), 45.0
        else:                                              # cote
            pos, cible, fov = loc + dr * 330.0 + unreal.Vector(0, 0, 10), loc + unreal.Vector(0, 0, -20), 50.0
        if etat["cam"] is None:
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_heros"):
                    etat["cam"] = a
        etat["cam"].get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
        etat["cam"].set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)
        pc.set_view_target_with_blend(etat["cam"], 0.0)
        etat["retour_cam"] = time.time() + 0.5
    unreal.AutomationLibrary.take_high_res_screenshot(w, h, n)
    etat["caps"].append(n)


def pt(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


def enregistre(nom_seg):
    p = pion()
    v = p.get_velocity()
    loc = p.get_actor_location()
    ligne = {"t": round(unreal.GameplayStatics.get_time_seconds(monde()), 3), "seg": nom_seg, "x": round(loc.x, 2), "y": round(loc.y, 2), "z": round(loc.z, 2),
             "vx": round(v.x, 2), "vy": round(v.y, 2)}
    mesh = p.get_editor_property("mesh")
    for nom, os_ in (("m_fl", "foot_l"), ("m_fr", "foot_r"), ("m_pel", "pelvis")):
        ligne[nom] = pt(mesh.get_socket_location(os_))            # mannequin masqué (anime ABP_Promeneur)
    c = camille(p)
    if c and c[1] is not None:
        for nom, os_ in (("c_fl", "foot_l"), ("c_fr", "foot_r"), ("c_pel", "pelvis"), ("c_tete", "head"), ("c_bl", "ball_l"), ("c_br", "ball_r"),
                         ("c_gl", "calf_l"), ("c_gr", "calf_r")):
            ligne[nom] = pt(c[1].get_socket_location(os_))
    rot = p.get_actor_rotation()
    ligne["av"], ligne["dr"] = pt(rot.get_forward_vector()), pt(rot.get_right_vector())
    cap = p.get_component_by_class(unreal.CapsuleComponent)
    ligne["sol"] = round(loc.z - cap.get_scaled_capsule_half_height(), 2) if cap else None
    etat["trace"].append(ligne)


def tick(dt):
    if monde() and not etat["info"].get("perso_regle"):          # VC_PERSO=1 : le héros masculin (réglage « Personnage »)
        etat["info"]["perso_regle"] = True
        unreal.SystemLibrary.execute_console_command(monde(), "vc.personnage " + (ENV.get("VC_PERSO") or "0"))
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 2:
            etat["phase"] = "fin"


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*DEPART), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_heros"]
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            p = pion()
            p.set_actor_location_and_rotation(unreal.Vector(*DEPART), unreal.Rotator(0, 0, -90.0), False, True)
            unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, -90.0))
            camille(p)
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            if NUIT:
                user32.SetForegroundWindow(user32.GetForegroundWindow())
                touche(0x4E)                                   # N : nuit
                log("nuit demandée")
                suite("nuit")
            else:
                e.update(phase="segment", debut_seg=True, t_seg=None)
    elif ph == "nuit":
        if now - e["t"] > 8:
            e.update(phase="segment", debut_seg=True, t_seg=None)
    elif ph == "segment":
        p = pion()
        nom, duree, direction, drapeaux, caps, tp = SEGMENTS[e["seg"]]
        if e.get("debut_seg"):
            e["debut_seg"] = False
            if tp:
                p.set_actor_location_and_rotation(unreal.Vector(*tp[0]), unreal.Rotator(0, 0, tp[1]), False, True)
                unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, tp[1]))
            for k, val in drapeaux.items():
                regle(p, k, val)
            log("segment", nom)
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj_prec") == tj:
            return
        e["tj_prec"] = tj
        if e["t_seg"] is None:
            e["t_seg"] = tj
        t = tj - e["t_seg"]
        if nom == "saut" and t >= 1.0 and not e.get("a_saute"):
            e["a_saute"] = True
            p.jump()
        if direction:
            p.add_movement_input(unreal.Vector(*direction), 1.0, False)
        enregistre(nom)
        for (ti, cn, mode) in caps:
            if t >= ti and cn not in e["demandees"]:
                e["demandees"].add(cn)
                capture(cn, mode)
        if e.get("retour_cam") and now > e["retour_cam"]:
            e["retour_cam"] = None
            unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(p, 0.0)
        if t >= duree:
            e["seg"] += 1
            if e["seg"] >= len(SEGMENTS):
                suite("ecriture")
            else:
                e.update(t_seg=None, demandees=set(), debut_seg=True)
    elif ph == "ecriture":
        if now - e["t"] > 6:
            suite("fin")
    elif ph == "fin":
        for n in e["caps"]:
            f = SHOTS / n
            if f.exists():
                shutil.copyfile(f, SORTIE / n)
            else:
                log("capture absente", n)
        try:
            mes = analyse(e["trace"])
        except Exception as ex:
            mes = {"erreur_analyse": str(ex)[:200]}
        mes["composants"] = e["info"].get("composants")
        (SORTIE / f"heros_trace{ETIQ}.json").write_text(json.dumps(e["trace"]), encoding="utf-8")
        (SORTIE / f"heros_mesures{ETIQ}.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
        log("mesures :", json.dumps(mes))
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


# ------------------------------------------------------------------ analyse
def glissement(tr, cle):
    """Vitesse horizontale (cm/s) d'un pied tant qu'il est posé (à moins de 3 cm de sa hauteur minimale du segment)."""
    zmin = min(l[cle][2] for l in tr)
    v = []
    for a, b in zip(tr, tr[1:]):
        dtt = b["t"] - a["t"]
        if dtt > 0 and b[cle][2] < zmin + 3.0 and a[cle][2] < zmin + 3.0:
            v.append(math.hypot(b[cle][0] - a[cle][0], b[cle][1] - a[cle][1]) / dtt)
    if not v:
        return None
    v.sort()
    return {"images_posees": len(v), "mediane_cm_s": round(v[len(v) // 2], 1), "p90_cm_s": round(v[int(0.9 * (len(v) - 1))], 1)}


def _lat(l, cle):
    """Coordonnée latérale (cm, vers la droite du personnage) d'un os par rapport au centre de la capsule."""
    return (l[cle][0] - l["x"]) * l["dr"][0] + (l[cle][1] - l["y"]) * l["dr"][1]


def _pointe(l, pied, bout, signe):
    """Ouverture de la pointe (degrés, > 0 vers l'extérieur) : direction cheville -> ball comparée à l'avant du personnage."""
    dx, dy = l[bout][0] - l[pied][0], l[bout][1] - l[pied][1]
    f = dx * l["av"][0] + dy * l["av"][1]
    d = dx * l["dr"][0] + dy * l["dr"][1]
    return math.degrees(math.atan2(d * signe, f))


def _moy(v):
    return round(sum(v) / len(v), 1) if v else None


def analyse_m1(tr):
    """Chantier M1 : écart des chevilles (os foot_l et foot_r, perpendiculairement à la marche), largeur du pas, ouverture des pointes, pieds sous le sol."""
    res = {}
    for seg in sorted({l["seg"] for l in tr}):
        s = [l for l in tr if l["seg"] == seg and "c_fl" in l and "dr" in l]
        if len(s) < 8:
            continue
        t0 = s[0]["t"]
        st = [l for l in s if l["t"] - t0 >= 1.5] or s                     # régime établi
        ecart = [abs(_lat(l, "c_fr") - _lat(l, "c_fl")) for l in st]
        r = {"images": len(st), "ecart_chevilles_cm": {"moyen": _moy(ecart), "min": round(min(ecart), 1), "max": round(max(ecart), 1)},
             "ecart_chevilles_mannequin_cm": _moy([abs(_lat(l, "m_fr") - _lat(l, "m_fl")) for l in st]),
             "ecart_genoux_cm": _moy([abs(_lat(l, "c_gr") - _lat(l, "c_gl")) for l in st]),
             "pointes_deg": {"gauche": _moy([_pointe(l, "c_fl", "c_bl", -1) for l in st]), "droite": _moy([_pointe(l, "c_fr", "c_br", 1) for l in st])}}
        if st[0].get("sol") is not None:
            r["cheville_min_au_dessus_du_sol_cm"] = round(min(min(l["c_fl"][2], l["c_fr"][2]) - l["sol"] for l in st), 1)
            r["ball_min_au_dessus_du_sol_cm"] = round(min(min(l["c_bl"][2], l["c_br"][2]) - l["sol"] for l in st), 1)
        if seg.startswith("marche"):
            pas = {}
            for cle, cote in (("c_fl", "g"), ("c_fr", "d")):                # pied posé : à moins de 3 cm de son point le plus bas
                zmin = min(l[cle][2] for l in st)
                pas[cote] = [_lat(l, cle) for l in st if l[cle][2] < zmin + 3.0]
            if pas["g"] and pas["d"]:
                r["largeur_du_pas_cm"] = round(abs(sum(pas["d"]) / len(pas["d"]) - sum(pas["g"]) / len(pas["g"])), 1)
            r["glissement_pied_gauche"] = glissement(st, "c_fl")
            r["glissement_pied_droit"] = glissement(st, "c_fr")
            r["bassin_lateral_amplitude_cm"] = round(max(_lat(l, "c_pel") for l in st) - min(_lat(l, "c_pel") for l in st), 1)
        res[seg] = r
    return res


def analyse(tr):
    if ENV.get("VC_PLANCHE") == "m1":
        return analyse_m1(tr)
    res = {}
    for seg in ("marche", "course", "marches", "marche_p", "course_p"):
        s = [l for l in tr if l["seg"] == seg and "c_fl" in l]
        if len(s) < 8:
            continue
        r = {"glissement_camille_pied_gauche": glissement(s, "c_fl"), "glissement_mannequin_pied_gauche": glissement(s, "m_fl")}
        r["ecart_hauteur_pieds_cm"] = {"moyen": round(sum((l["c_fl"][2] + l["c_fr"][2] - l["m_fl"][2] - l["m_fr"][2]) / 2 for l in s) / len(s), 2),
                                       "max_abs": round(max(abs((l["c_fl"][2] + l["c_fr"][2] - l["m_fl"][2] - l["m_fr"][2]) / 2) for l in s), 2)}
        r["saut_max_bassin_camille_cm"] = round(max(abs(b["c_pel"][2] - a["c_pel"][2]) for a, b in zip(s, s[1:])), 2)
        r["ecart_bassin_cm"] = round(max(math.dist(l["c_pel"], l["m_pel"]) for l in s), 1)
        res[seg] = r
    return res


handle = unreal.register_slate_post_tick_callback(tick)
