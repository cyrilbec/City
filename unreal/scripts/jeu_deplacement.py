"""Vérification EN JEU du déplacement du promeneur (jeu dans l'éditeur, même principe que jeu_interieur.py).

Le promeneur part de la place devant la cathédrale et enchaîne : repos, départ, petite course, course, virage à 90° en course, arrêt, demi-tour à la marche,
montée des marches du portail. Les entrées sont envoyées par `add_movement_input` (direction du monde, plein stick) et par les variables du Blueprint
(`bCourse` : touche Maj, `bLent` : Ctrl). À chaque image : vitesse, accélération, cap, hauteur de la capsule et du maillage, positions des pieds (os foot_l,
foot_r) ; en fin de jeu, mesures dans `captures/deplacement_mesures.json` : temps de mise en vitesse, distance et temps d'arrêt, rayon de virage, glissement
des pieds (vitesse horizontale d'un pied tant qu'il est posé), saut de hauteur du maillage sur les marches. Captures `deplacement_<nom>.png` (caméra de jeu
« arriere », ou caméra latérale « cote » posée à droite du promeneur).
Deux verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_deplacement.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures), VC_PREMIER (s avant le jeu, 60), VC_ETIQ (suffixe des fichiers), VC_SEGMENTS (liste de segments à jouer).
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
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ETIQ = ENV.get("VC_ETIQ") or ""
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)

DEPART = (1000.0, 29800.0, 220.0)       # sable du square Jackson, à 5,3 m de l axe : ligne droite vers la cathédrale (-Y) ; à vérifier sur les captures
MARCHES = (535.0, 22300.0, 220.0)       # 15 m avant les marches
AVANT, GAUCHE, DROITE, ARRIERE = (0, -1, 0), (-1, 0, 0), (1, 0, 0), (0, 1, 0)

# segment : (nom, durée s, direction ou None, drapeaux {variable: valeur}, [(instant, nom de capture, "arriere"|"cote")], téléportation (lieu, lacet) ou None)
SEGMENTS = [
    ("repos", 6.0, None, {"bCourse": False, "bLent": False, "bSprint": False}, [(5.0, "repos", "arriere"), (5.6, "repos_cote", "cote")], (DEPART, -90.0)),
    ("depart", 5.0, AVANT, {}, [(0.3, "depart1", "cote"), (0.7, "depart2", "cote"), (1.2, "depart3", "cote"), (4.6, "marche", "arriere"), (4.9, "marche_cote", "cote")], None),
    ("trot", 4.0, AVANT, {"bCourse": True}, [(3.4, "trot", "arriere"), (3.8, "trot_cote", "cote")], None),
    ("course", 5.5, AVANT, {}, [(4.8, "course", "arriere"), (5.2, "course_cote", "cote")], None),
    ("virage", 4.0, DROITE, {}, [(0.9, "virage1", "arriere"), (1.5, "virage2", "arriere"), (2.2, "virage3", "arriere")], None),
    ("arret", 5.0, None, {"bCourse": False, "bSprint": False}, [(0.4, "arret1", "cote"), (1.2, "arret2", "cote"), (4.5, "arret3", "arriere")], None),
    ("marche2", 4.0, AVANT, {"@FauxPas": 0.0}, [(3.0, "marche2", "cote")], None),
    ("marcheB", 4.0, AVANT, {"@FauxPas": 1.0}, [(3.0, "marcheB", "cote")], None),
    ("lent", 4.0, AVANT, {"@FauxPas": 0.0, "bLent": True}, [(3.4, "lent", "cote")], None),
    ("pad", 5.0, AVANT, {"bLent": False}, [(4.2, "pad", "cote")], None),
    ("arret0", 2.5, None, {"bLent": False}, [], None),
    ("demitour", 4.0, ARRIERE, {}, [(0.5, "demitour1", "cote"), (1.0, "demitour2", "cote"), (1.8, "demitour3", "cote")], None),
    ("arret2", 3.0, None, {}, [], None),
    ("marches", 22.0, AVANT, {}, [(8.0, "marches1", "arriere"), (12.0, "marches2", "cote"), (14.0, "marches3", "cote"), (16.0, "marches4", "arriere"), (18.0, "marches5", "cote")], (MARCHES, -90.0)),
]
if ENV.get("VC_SEGMENTS"):
    veut = ENV["VC_SEGMENTS"].split(",")
    SEGMENTS = [s for s in SEGMENTS if s[0] in veut or s[0] == "repos"]

etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0, "trace": [], "seg": 0, "t_seg": 0.0, "caps": [], "demandees": set(), "cam": None}


def log(*a):
    unreal.log_warning("[jeu_deplacement] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    if not w:
        return None
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    if p is None:
        pc = unreal.GameplayStatics.get_player_controller(w, 0)
        p = pc.get_controlled_pawn() if pc else None
    return p


def prop(p, *noms, defaut=None):
    for n in noms:
        try:
            return p.get_editor_property(n)
        except Exception as e:
            if not etat.get("err_prop"):
                etat["err_prop"] = 1
                log("propriété illisible :", n, str(e)[:200])
    return defaut


def regle(p, nom, v):
    snake = "".join("_" + c.lower() if c.isupper() else c for c in nom).lstrip("_")
    err = ""
    for n in (nom, snake):
        try:
            p.set_editor_property(n, v)
            return True
        except Exception as e:
            err = str(e)[:200]
    log("variable non réglée :", nom, err)
    return False


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 2:
            etat["phase"] = "fin"


def capture(nom, mode):
    p = pion()
    w, h = 1600, 900
    n = f"deplacement_{nom}{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    if mode == "cote":
        loc, rot = p.get_actor_location(), p.get_actor_rotation()
        droite = rot.get_right_vector()
        pos = loc + droite * 330.0 + unreal.Vector(0, 0, 10)
        cible = loc + unreal.Vector(0, 0, -20)
        look = unreal.MathLibrary.find_look_at_rotation(pos, cible)
        if etat["cam"] is None:
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_dep"):
                    etat["cam"] = a
        etat["cam"].set_actor_location_and_rotation(pos, look, False, True)
        pc.set_view_target_with_blend(etat["cam"], 0.0)
        etat["retour_cam"] = time.time() + 0.4
    unreal.AutomationLibrary.take_high_res_screenshot(w, h, n)
    etat["caps"].append(n)


def enregistre(t_seg, nom_seg):
    p = pion()
    w = monde()
    mesh = prop(p, "mesh")
    v = p.get_velocity()
    loc, rot = p.get_actor_location(), p.get_actor_rotation()
    cmc = prop(p, "character_movement")
    ligne = {"t": round(unreal.GameplayStatics.get_time_seconds(w), 3), "seg": nom_seg,
             "x": round(loc.x, 2), "y": round(loc.y, 2), "z": round(loc.z, 2), "vx": round(v.x, 2), "vy": round(v.y, 2), "yaw": round(rot.yaw, 2),
             "vmax": round(cmc.get_editor_property("max_walk_speed"), 1) if cmc else None,
             "mdz": round(prop(p, "mesh_dz", "MeshDZ", defaut=0.0), 2), "fp": round(prop(p, "fact_pente", "FactPente", defaut=1.0), 3)}
    if mesh:
        ai = mesh.get_anim_instance()
        if ai:
            for n in ("AnimSpeed", "AnimY", "AnimRate", "StrideScale", "Roulis", "Tangage", "YawRate", "Direction", "GroundSpeed", "ShouldMove"):
                try:
                    v_ = ai.get_editor_property(n)
                    ligne["a_" + n] = round(v_, 3) if isinstance(v_, float) else v_
                except Exception as e:
                    if not etat.get("err_abp"):
                        etat["err_abp"] = 1
                        log("variable d'animation illisible :", n, str(e)[:120])
        for nom, os_ in (("fl", "foot_l"), ("fr", "foot_r"), ("pel", "pelvis")):
            q = mesh.get_socket_location(os_)
            ligne[nom] = [round(q.x, 2), round(q.y, 2), round(q.z, 2)]
    etat["trace"].append(ligne)


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        try:
            txt = []
            for ts, sc in (("AnimBlueprintToolset.AnimBlueprintDslToolset", "AnimGraph"), ("AnimBlueprintToolset.AnimBlueprintDslToolset", "Locomotion"),
                           ("BlueprintToolsets.BlueprintDslToolset", "")):
                r = unreal.ToolsetRegistry.execute_tool(ts, "Read", json.dumps({"AssetPath": "/Game/Promeneur/ABP_Promeneur.ABP_Promeneur", "Scope": sc, "bIncludePositions": False}), None)
                for _ in range(3000):
                    if r.is_complete:
                        break
                    time.sleep(0.01)
                txt.append("### " + sc + "\n" + (str(r.error or "") or json.loads(r.value)["returnValue"]["dsl"]))
            (SORTIE / f"deplacement_abp{ETIQ}.txt").write_text("\n".join(txt), encoding="utf-8")
        except Exception as ex:
            log("lecture du Blueprint d'animation impossible :", str(ex)[:200])
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*DEPART), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_dep"]
        cam.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", 50.0)
        LES.editor_set_game_view(True)
        log("attente", PREMIER, "s (shaders)")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            suite("chargement")
            seg = SEGMENTS[0]
            p = pion()
            p.set_actor_location_and_rotation(unreal.Vector(*DEPART), unreal.Rotator(0, 0, -90.0), False, True)
            pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
            pc.set_control_rotation(unreal.Rotator(0, -8, -90.0))
            log("jeu démarré, pion", p.get_name())
    elif ph == "chargement":
        if now - e["t"] > 40:                            # cases chargées autour du portail
            suite("segment")
            e["seg"] = 0
            e["t_seg"] = None
            e["demandees"] = set()
            e["debut_seg"] = True
    elif ph == "segment":
        p = pion()
        nom, duree, direction, drapeaux, caps, tp = SEGMENTS[e["seg"]]
        if e.get("debut_seg"):
            e["debut_seg"] = False
            if tp:
                p.set_actor_location_and_rotation(unreal.Vector(*tp[0]), unreal.Rotator(0, 0, tp[1]), False, True)
                pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
                pc.set_control_rotation(unreal.Rotator(0, -8, tp[1]))
            for k, val in drapeaux.items():
                if k.startswith("@"):
                    try:
                        prop(p, "mesh").get_anim_instance().set_editor_property(k[1:], val)
                    except Exception as ex:
                        log("variable d'animation non réglée :", k, str(ex)[:150])
                else:
                    regle(p, k, val)
            log("segment", nom)
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj_prec") == tj:
            return
        e["tj_prec"] = tj
        if e["t_seg"] is None:
            e["t_seg"] = tj
        t = tj - e["t_seg"]
        if direction:
            p.add_movement_input(unreal.Vector(*direction), 0.5 if nom == "pad" else 1.0, False)
        enregistre(t, nom)
        for (ti, cn, mode) in caps:
            if t >= ti and cn not in e["demandees"]:
                e["demandees"].add(cn)
                capture(cn, mode)
        if e.get("retour_cam") and now > e["retour_cam"]:
            e["retour_cam"] = None
            pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
            pc.set_view_target_with_blend(p, 0.0)
        if t >= duree:
            e["seg"] += 1
            if e["seg"] >= len(SEGMENTS):
                suite("ecriture")
            else:
                e["t_seg"] = None
                e["demandees"] = set()
                e["debut_seg"] = True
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
        (SORTIE / f"deplacement_trace{ETIQ}.json").write_text(json.dumps(e["trace"]), encoding="utf-8")
        (SORTIE / f"deplacement_mesures{ETIQ}.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
        log("mesures :", json.dumps(mes))
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


# ------------------------------------------------------------------ analyse
def vit(l):
    return math.hypot(l["vx"], l["vy"])


def analyse(tr):
    """Mesures à partir de la trace (temps de jeu, positions en cm)."""
    res = {}
    seg = lambda n: [l for l in tr if l["seg"] == n]

    def temps_pour(lignes, cible):
        if not lignes:
            return None
        t0 = lignes[0]["t"]
        for l in lignes:
            if vit(l) >= cible:
                return round(l["t"] - t0, 2)
        return None

    d = seg("depart")
    if d:
        plateau = max(vit(l) for l in d)
        res["depart"] = {"vitesse_plateau_cm_s": round(plateau, 1), "t_10pct": temps_pour(d, 0.1 * plateau), "t_90pct": temps_pour(d, 0.9 * plateau),
                         "t_premier_mouvement": temps_pour(d, 5.0)}
    for n in ("trot", "course"):
        s = seg(n)
        if s:
            res[n] = {"vitesse_fin_cm_s": round(vit(s[-1]), 1), "t_90pct_du_max": temps_pour(s, 0.9 * max(vit(l) for l in s)), "vitesse_max": round(max(vit(l) for l in s), 1)}
    # virage : direction de la vitesse, rayon = vitesse / vitesse angulaire de la direction
    v = seg("virage")
    if len(v) > 4:
        cap = [math.degrees(math.atan2(l["vy"], l["vx"])) for l in v]
        vv = [vit(l) for l in v]
        rayons = []
        for i in range(2, len(v) - 2):
            dtt = v[i + 2]["t"] - v[i - 2]["t"]
            dc = (cap[i + 2] - cap[i - 2] + 180) % 360 - 180
            if dtt > 0 and abs(dc) > 1.0:
                rayons.append(vv[i] / math.radians(abs(dc) / dtt))
        t90 = None
        c0 = cap[0]
        for l, c in zip(v, cap):
            if abs((c - c0 + 180) % 360 - 180) >= 85:
                t90 = round(l["t"] - v[0]["t"], 2)
                break
        res["virage"] = {"rayon_min_cm": round(min(rayons), 0) if rayons else None, "rayon_median_cm": round(sorted(rayons)[len(rayons) // 2], 0) if rayons else None,
                         "vitesse_entree_cm_s": round(vv[0], 0), "t_pour_90deg": t90,
                         "roulis_max_deg": None}
    a = seg("arret")
    if a:
        v0 = vit(a[0])
        t0 = a[0]["t"]
        ts = None
        for l in a:
            if vit(l) < 5.0:
                ts = round(l["t"] - t0, 2)
                break
        dist = math.hypot(a[-1]["x"] - a[0]["x"], a[-1]["y"] - a[0]["y"])
        res["arret"] = {"vitesse_initiale_cm_s": round(v0, 1), "t_arret_s": ts, "distance_cm": round(dist, 0)}
    dm = seg("demitour")
    if dm:
        yaws = [l["yaw"] for l in dm]
        t_demi = None
        for l in dm:
            if abs((l["yaw"] - yaws[0] + 180) % 360 - 180) > 170:
                t_demi = round(l["t"] - dm[0]["t"], 2)
                break
        res["demitour"] = {"t_cap_180_s": t_demi, "vitesse_min_cm_s": round(min(vit(l) for l in dm), 1)}
    m = seg("marches")
    m = [l for l in m if l["t"] - m[0]["t"] > 2.0] if m else m      # on ignore la chute après la téléportation
    if m:
        zs = [l["z"] for l in m]
        res["marches"] = {"z_min": min(zs), "z_max": max(zs), "montee_cm": round(max(zs) - min(zs), 1), "mdz_min_cm": min(l["mdz"] for l in m),
                          "saut_max_capsule_par_image_cm": round(max(abs(zs[i + 1] - zs[i]) for i in range(len(zs) - 1)), 1),
                          "saut_max_pied_par_image_cm": None, "facteur_pente_min": min(l["fp"] for l in m),
                          "vitesse_min_cm_s": round(min(vit(l) for l in m if l["t"] - m[0]["t"] > 1.0), 1)}
        # saut du pelvis (hauteur monde) d'une image à l'autre : le maillage doit rester lisse alors que la capsule monte d'un coup
        pel = [l["pel"][2] for l in m if "pel" in l]
        if len(pel) > 3:
            res["marches"]["saut_max_pelvis_par_image_cm"] = round(max(abs(pel[i + 1] - pel[i]) for i in range(len(pel) - 1)), 1)
    # glissement des pieds : par segment de marche à vitesse stable, vitesse horizontale d'un pied tant qu'il est posé (z proche du minimum) ; comparée à la vitesse du sol
    glis = {}
    for n in ("depart", "trot", "course", "marche2", "marcheB", "lent", "pad"):
        s = [l for l in seg(n) if "fl" in l]
        s = s[3:] if n not in ("trot", "course") else s[len(s) // 2:]
        if len(s) < 10:
            continue
        stats = {}
        for pied in ("fl", "fr"):
            vs_ = sorted(math.hypot(s[i][pied][0] - s[i - 1][pied][0], s[i][pied][1] - s[i - 1][pied][1]) / (s[i]["t"] - s[i - 1]["t"])
                         for i in range(1, len(s)) if 0 < s[i]["t"] - s[i - 1]["t"] < 0.4)
            if len(vs_) > 5:
                stats[pied + "_quantiles_5_25_50_75"] = [round(vs_[int(len(vs_) * q)]) for q in (0.05, 0.25, 0.5, 0.75)]
        for pied in ("fl", "fr"):
            zmin = min(l[pied][2] for l in s)
            vs = []
            for i in range(1, len(s)):
                dt_ = s[i]["t"] - s[i - 1]["t"]
                if dt_ <= 0:
                    continue
                if s[i][pied][2] < zmin + 5.0 and s[i - 1][pied][2] < zmin + 5.0:
                    vp = math.hypot(s[i][pied][0] - s[i - 1][pied][0], s[i][pied][1] - s[i - 1][pied][1]) / dt_
                    vs.append(vp)
            if vs:
                stats[pied] = {"vitesse_pied_pose_moy_cm_s": round(sum(vs) / len(vs), 1), "n": len(vs)}
        moy = sum(vit(l) for l in s) / len(s)
        stats["vitesse_sol_cm_s"] = round(moy, 1)
        glis[n] = stats
    res["glissement_pieds"] = glis
    return res


handle = unreal.register_slate_post_tick_callback(tick)
