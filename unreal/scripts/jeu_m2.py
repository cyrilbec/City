"""Chantier M2 : départs, arrêts, virages sur place (90 et 180 degrés), demi-tours de Camille, vérifiés EN JEU (jeu dans l'éditeur, deux verrous).

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_m2.py"

Chaque mouvement part de l'allée dégagée du square Jackson (celle de `jeu_heros.py`), est joué deux fois (caméra de face puis de profil, axes
fixés au début du mouvement, la caméra suit le personnage en translation seulement) et filmé en séquence (une image toutes les 0,2 s).
Suivent 12 cycles marche / arrêt (dont petite course et marche lente) pour compter les arrêts où le mannequin masqué piétine sur place.

Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures/m2_departs) : `m2_<mouvement>_<vue>_<i><ETIQ>.png`, `m2_trace<ETIQ>.json`
(à chaque image : capsule, pieds du mannequin et de Camille, base de poses active et animation choisie par le motion matching),
`m2_mesures<ETIQ>.json` (glissement des pieds par phase, piétinement après chaque arrêt). Variables : VC_ETIQ (ex. `_avant`), VC_PREMIER (60 s de
shaders), VC_SEGMENTS (noms à garder), VC_SANS_IMAGES=1 (mesures seules), VC_CYCLES (12).
L'analyse se relance hors d'Unreal : `python unreal/scripts/jeu_m2.py --analyse <trace.json>` (écrit le fichier de mesures à côté).
"""
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

ENV = os.environ
ETIQ = ENV.get("VC_ETIQ") or ""

AV, DR, AR, GA = "av", "dr", "ar", "ga"          # directions dans les axes du personnage au début du mouvement
LIBRE = ((1470.0, 27300.0, 220.0), -90.0)        # allée dégagée (2 000 cm sans obstacle vers -Y), comme jeu_heros.py
PAS_IMG = 0.2


def seq(t0, n):
    return [round(t0 + PAS_IMG * i, 3) for i in range(n)]


# (nom, durée s, [(début, fin, direction)], drapeaux, instants de capture, phases mesurées [(nom, début, fin)])
MOUVEMENTS = [
    ("depart", 4.0, [(1.0, 4.0, AV)], {}, seq(0.9, 9), [("depart", 1.0, 2.6)]),
    ("arret", 6.5, [(0.5, 4.0, AV)], {}, seq(3.9, 9), [("arret", 4.0, 5.6)]),
    ("tour90", 4.5, [(1.0, 2.6, DR)], {}, seq(0.9, 10), [("tour90", 1.0, 2.6)]),
    ("tour180", 5.0, [(1.0, 3.0, AR)], {}, seq(0.9, 11), [("tour180", 1.0, 3.0)]),
    ("demitour", 7.5, [(0.5, 3.5, AV), (3.5, 6.0, AR)], {}, seq(3.3, 11), [("demitour", 3.5, 5.5)]),
]
SEGMENTS = [("repos", 3.0, [], {"bCourse": False, "bLent": False, "bSprint": False}, [], [], None, LIBRE)]
for vue in ("face", "profil"):
    for nom, duree, entrees, drap, caps, phases in MOUVEMENTS:
        SEGMENTS.append((f"{nom}_{vue}", duree, entrees, drap, caps, phases, vue, LIBRE))
# cycles marche / arrêt : (durée de l'entrée s, drapeaux) ; la petite course passe d'elle-même à la course après 1,6 s (deplacement.py)
CYCLES = [(5.0, {})] * 8 + [(2.5, {})] * 4 + [(1.3, {"bCourse": True})] * 3 + [(3.0, {"bCourse": True})] * 2 + [(4.0, {"bLent": True})] * 3
for k, (te, drap) in enumerate(CYCLES[:int(ENV.get("VC_CYCLES") or len(CYCLES))]):
    d = {"bCourse": False, "bLent": False, "bSprint": False}
    d.update(drap)
    SEGMENTS.append((f"cycle{k:02d}", 0.8 + te + 4.0, [(0.8, 0.8 + te, AV)], d, [], [], None, LIBRE))
if ENV.get("VC_SEGMENTS"):
    veut = ENV["VC_SEGMENTS"].split(",")
    SEGMENTS = [s for s in SEGMENTS if s[0] in veut or s[0] == "repos" or s[0].rsplit("_", 1)[0] in veut]


# ------------------------------------------------------------------ analyse (aussi hors d'Unreal)
def _axes(l0):
    return l0["av"], l0["dr"]


def _rel(l, cle, ax):
    return (l[cle][0] - l["x"]) * ax[0] + (l[cle][1] - l["y"]) * ax[1]


def glisse(s, cle):
    """Pied posé (cheville à moins de 3 cm et pointe à moins de 1,5 cm de leur point le plus bas sur la phase) : vitesse horizontale médiane et p90 (cm/s), distance glissée en tout (cm)."""
    if len(s) < 3:
        return None
    zmin = min(l[cle][2] for l in s)
    bout = cle[:-1].replace("f", "b") + cle[-1]                 # os ball du même pied (c_fl -> c_bl)
    avec_bout = bout in s[0]
    bmin = min(l[bout][2] for l in s) if avec_bout else 0.0

    def pose(l):                                               # cheville près du sol et, si on l'a, pointe (ball) à plat au sol
        return l[cle][2] < zmin + 3.0 and (not avec_bout or l[bout][2] < bmin + 1.5)
    v, d = [], 0.0
    for a, b in zip(s, s[1:]):
        dt = b["t"] - a["t"]
        if dt > 0 and pose(a) and pose(b):
            dd = math.hypot(b[cle][0] - a[cle][0], b[cle][1] - a[cle][1])
            v.append(dd / dt)
            d += dd
    if not v:
        return None
    v.sort()
    return {"images": len(v), "mediane_cm_s": round(v[len(v) // 2], 1), "p90_cm_s": round(v[int(0.9 * (len(v) - 1))], 1), "distance_cm": round(d, 1)}


def analyse(tr):
    res = {"phases": {}, "arrets": [], "images_par_s": None}
    if len(tr) > 2:
        res["images_par_s"] = round((len(tr) - 1) / max(tr[-1]["t"] - tr[0]["t"], 1e-3), 1)
    par_seg = {}
    for l in tr:
        par_seg.setdefault(l["seg"], []).append(l)
    defs = {s[0]: s for s in SEGMENTS}
    for nom_seg, s in par_seg.items():
        d = defs.get(nom_seg)
        if d is None:
            base = nom_seg.rsplit("_", 1)[0]
            d = next((x for x in SEGMENTS if x[0].startswith(base)), None)
        if d is None:
            continue
        t0 = s[0]["t"]
        for (ph, a, b) in d[5]:
            w = [l for l in s if a <= l["t"] - t0 <= b]
            r = {}
            for qui, pre in (("camille", "c_"), ("mannequin", "m_")):
                if w and pre + "fl" in w[0]:
                    r[qui] = {"gauche": glisse(w, pre + "fl"), "droit": glisse(w, pre + "fr")}
            r["bases"] = sorted({l.get("db", "") for l in w})
            r["animations"] = sorted({l.get("anim", "") for l in w if l.get("anim")})
            res["phases"][nom_seg] = r
        if d[2]:                                        # arrêt : fin de la dernière entrée
            t_arret = max(e[1] for e in d[2])
            if "e" in s[0]:                                 # instant réel de la dernière entrée, lu dans la trace
                t_arret = max([l["t"] - t0 for l in s if l["e"]] or [t_arret])
            arret_t = next((l["t"] - t0 for l in s if l["t"] - t0 > t_arret and math.hypot(l["vx"], l["vy"]) < 1.0), None)
            debut = max(t_arret + 1.5, (arret_t or t_arret) + 1.0)          # le pas d'arrêt est fini : capsule immobile depuis 1 s
            fen = [l for l in s if l["t"] - t0 >= debut]
            if len(fen) >= 4:
                ax = _axes(fen[0])
                ampl = {}
                for qui, pre in (("mannequin", "m_"), ("camille", "c_")):
                    if pre + "fl" in fen[0]:
                        ampl[qui] = round(max(max(_rel(l, pre + c, ax[0]) for l in fen) - min(_rel(l, pre + c, ax[0]) for l in fen) for c in ("fl", "fr")), 1)
                vcap = max(math.hypot(l["vx"], l["vy"]) for l in fen)
                res["arrets"].append({"segment": nom_seg, "amplitude_pieds_cm": ampl, "vitesse_capsule_max": round(vcap, 1), "vitesse_avant_arret": round(max([math.hypot(l["vx"], l["vy"]) for l in s if t_arret - 0.6 <= l["t"] - t0 <= t_arret] or [0]), 0),
                                      "pietine": ampl.get("mannequin", 0) > 15.0, "temps_arret_s": round(arret_t - t_arret, 2) if arret_t else None,
                                      "bases": sorted({l.get("db", "") for l in fen}), "animations": sorted({l.get("anim", "") for l in fen if l.get("anim")})})
    n = len(res["arrets"])
    res["resume"] = {"arrets": n, "pietinements": sum(1 for a in res["arrets"] if a["pietine"])}
    return res


if __name__ == "__main__" and "--analyse" in sys.argv:
    f = Path(sys.argv[sys.argv.index("--analyse") + 1])
    m = analyse(json.loads(f.read_text(encoding="utf-8")))
    if "m2_trace" not in f.name:
        sys.exit("trace attendue : m2_trace<ETIQ>.json")
    sortie = f.with_name(f.name.replace("m2_trace", "m2_mesures"))
    sortie.write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(m["resume"]), sortie)
    sys.exit(0)

# ------------------------------------------------------------------ jeu (dans Unreal)
import ctypes  # noqa: E402

import unreal  # noqa: E402

PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m2_departs")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
IMAGES = ENV.get("VC_SANS_IMAGES") != "1"
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)

etat = {"phase": "debut", "t": time.time(), "n": 0, "trace": [], "seg": 0, "t_seg": None, "caps": [], "faites": set(), "cam": None, "info": {}}


def log(*a):
    unreal.log_warning("[jeu_m2] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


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


def corps_camille(p):
    if "body" not in etat["info"]:
        body = None
        for cac in p.get_components_by_class(unreal.ChildActorComponent):
            a = cac.get_editor_property("child_actor")
            if a:
                for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                    if str(c.get_name()) == "Body":
                        body = c
        etat["info"]["body"] = body
        log("corps de Camille :", body)
    return etat["info"]["body"]


def lit_anim(mesh):
    ai = mesh.get_anim_instance()
    out = {}
    if ai is None:
        return out
    for cle, var in (("db", "DbActive"), ("anim", "AnimChoisie"), ("etat", "EtatMM")):
        try:
            v = ai.get_editor_property(var)
            out[cle] = v.get_name() if hasattr(v, "get_name") else str(v)
        except Exception:
            pass
    return out


def pt(v):
    return [round(v.x, 2), round(v.y, 2), round(v.z, 2)]


def enregistre(nom_seg):
    p = pion()
    v, loc, rot = p.get_velocity(), p.get_actor_location(), p.get_actor_rotation()
    l = {"t": round(unreal.GameplayStatics.get_time_seconds(monde()), 3), "seg": nom_seg, "x": round(loc.x, 2), "y": round(loc.y, 2), "z": round(loc.z, 2),
         "vx": round(v.x, 2), "vy": round(v.y, 2), "yaw": round(rot.yaw, 1)}
    mesh = p.get_editor_property("mesh")
    for nom, os_ in (("m_fl", "foot_l"), ("m_fr", "foot_r"), ("m_bl", "ball_l"), ("m_br", "ball_r"), ("m_pel", "pelvis"), ("m_root", "root")):
        l[nom] = pt(mesh.get_socket_location(os_))
    l.update(lit_anim(mesh))
    b = corps_camille(p)
    if b is not None:
        for nom, os_ in (("c_fl", "foot_l"), ("c_fr", "foot_r"), ("c_bl", "ball_l"), ("c_br", "ball_r"), ("c_pel", "pelvis")):
            l[nom] = pt(b.get_socket_location(os_))
    seg = etat.get("axes0")
    l["av"], l["dr"] = seg if seg else (pt(rot.get_forward_vector()), pt(rot.get_right_vector()))
    etat["trace"].append(l)


def direction(code):
    av, dr = etat["axes0"]
    k = {AV: (1, 0), AR: (-1, 0), DR: (0, 1), GA: (0, -1)}[code]
    return unreal.Vector(av[0] * k[0] + dr[0] * k[1], av[1] * k[0] + dr[1] * k[1], 0.0)


def place_camera(vue):
    p = pion()
    loc = p.get_actor_location()
    av, dr = etat["axes0"]
    k = av if vue == "face" else dr
    pos = loc + unreal.Vector(k[0], k[1], 0) * 650.0 + unreal.Vector(0, 0, -8)
    cible = loc + unreal.Vector(0, 0, -8)
    cam = etat["cam"]
    cam.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)


def capture(nom):
    n = f"m2_{nom}{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat["caps"].append(n)


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*LIBRE[0]), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_m2"]
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            p = pion()
            p.set_actor_location_and_rotation(unreal.Vector(*LIBRE[0]), unreal.Rotator(0, 0, LIBRE[1]), False, True)
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_m2"):
                    e["cam"] = a
            e["cam"].get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", 38.0)
            corps_camille(p)
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            e.update(phase="segment", debut_seg=True, t_seg=None)
    elif ph == "segment":
        p = pion()
        nom, duree, entrees, drap, caps, phases, vue, tp = SEGMENTS[e["seg"]]
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        if e.get("debut_seg"):
            e["debut_seg"] = False
            if tp:
                p.set_actor_location_and_rotation(unreal.Vector(*tp[0]), unreal.Rotator(0, 0, tp[1]), False, True)
                pc.set_control_rotation(unreal.Rotator(0, -8, tp[1]))
            rot = p.get_actor_rotation()
            e["axes0"] = (pt(rot.get_forward_vector()), pt(rot.get_right_vector()))
            for k, val in drap.items():
                regle(p, k, val)
            if vue and IMAGES:
                place_camera(vue)
                pc.set_view_target_with_blend(e["cam"], 0.0)
            else:
                pc.set_view_target_with_blend(p, 0.0)
            log("segment", nom)
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj_prec") == tj:
            return
        e["tj_prec"] = tj
        if e["t_seg"] is None:
            e["t_seg"] = tj
        t = tj - e["t_seg"]
        entree = 0
        for (a, b, code) in entrees:
            if a <= t < b:
                p.add_movement_input(direction(code), 1.0, False)
                entree = 1
        enregistre(nom)
        etat["trace"][-1]["e"] = entree
        if vue and IMAGES:
            place_camera(vue)
            for i, ti in enumerate(caps):
                cle = f"{nom}_{i}"
                if t >= ti and cle not in e["faites"]:
                    e["faites"].add(cle)
                    capture(cle)
                    break
        if t >= duree:
            e["seg"] += 1
            if e["seg"] >= len(SEGMENTS):
                suite("ecriture")
            else:
                e.update(t_seg=None, faites=set(), debut_seg=True)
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
        (SORTIE / f"m2_trace{ETIQ}.json").write_text(json.dumps(e["trace"]), encoding="utf-8")
        try:
            mes = analyse(e["trace"])
        except Exception as ex:
            mes = {"erreur_analyse": str(ex)[:300]}
        (SORTIE / f"m2_mesures{ETIQ}.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
        log("mesures :", json.dumps(mes.get("resume")))
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
