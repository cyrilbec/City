"""Vérification EN JEU de l'intérieur du Napoléon (jeu dans l'éditeur, comme jeu_vitraux.py) :
  1. le promeneur part du trottoir de la rue St. Louis, face à une porte-fenêtre ouverte, et marche (add_movement_input) vers l'intérieur : on note sa position
     chaque seconde (`entre` vaut vrai s'il a franchi le seuil de plus de 50 cm ; un obstacle l'arrête un peu plus loin) ; capture `<etiq>_<variante>_marche.png` (caméra du promeneur) ;
  2. captures libres (trottoir à travers les portes, seuil, deux vues de la salle, fond, dehors) posées par une caméra de jeu.
Prendre les verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_napoleon_int.py"
Variables : VC_NAPOLEON (export, défaut out/vieux_carre/unreal_interieur_napoleon), VC_SORTIE (défaut out/vieux_carre/unreal/captures/napoleon_int), VC_PREMIER (s avant le jeu, 60),
VC_ATTENTE (s avant la première capture, 25), VC_ETIQ (préfixe de fichier, « nap »), VC_VUES (noms, défaut : trottoir,seuil,bar,salle,fond,dehors),
VC_VARIANTES="nom:lum=1.0,expo=12,temp=4600,nuit=0;..." (lum : facteur d'intensité des lampes du bar, expo et temp : volume PP_InterieurNap, nuit : MPC_Ville.Nuit),
VC_MARCHE=0 pour sauter la marche. Les vues sont données dans le repère du plan de l'intérieur (x vers la rue, y vers le fond, z depuis le sol), converties par la matrice
`repere_monde` du manifeste. Écrit aussi napoleon_marche.json et quitte l'éditeur.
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
EXPORT = Path(ENV.get("VC_NAPOLEON") or RACINE / "out" / "vieux_carre" / "unreal_interieur_napoleon")
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "napoleon_int")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
ETIQ = ENV.get("VC_ETIQ") or "nap"
MARCHE = ENV.get("VC_MARCHE") != "0"
MAN = json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))
M = MAN["repere_monde"]
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0, "v": 0, "marche": [], "t_marche": 0.0}


def monde_b(p):
    """Point du plan (x, y, z) -> repère Blender de la ville (m)."""
    return [M[r][0] * p[0] + M[r][1] * p[1] + M[r][2] * p[2] + M[r][3] for r in range(3)]


def vers(pos, cible):
    """(lieu cm Unreal, pitch, yaw) d'une caméra posée en pos et visant cible (repère du plan, m)."""
    a, b = monde_b(pos), monde_b(cible)
    dx, dy, dz = b[0] - a[0], -(b[1] - a[1]), b[2] - a[2]
    return ([100 * a[0], -100 * a[1], 100 * a[2]], math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))


Y_PORTE = MAN["portes_ouvertes"][0] if MAN.get("portes_ouvertes") else 9.23
for q in MAN.get("portes_ouvertes", []):
    if abs(q - 9.23) < 0.01:
        Y_PORTE = q
VUES = {}
for nom, (pos, cible, fv) in {
        "trottoir": ((11.2, Y_PORTE - 0.6, 1.65), (3.0, Y_PORTE, 1.5), 78.0),
        "seuil": ((7.4, Y_PORTE - 0.3, 1.65), (0.5, Y_PORTE + 0.2, 1.6), 80.0),
        "bar": ((5.7, 1.4, 1.65), (2.4, 13.0, 1.6), 82.0),
        "salle": ((6.0, 11.0, 1.65), (2.5, 4.0, 1.9), 85.0),
        "fond": ((3.4, 17.9, 1.65), (3.4, 1.0, 1.7), 82.0),
        "dehors": ((14.5, 5.0, 3.2), (0.0, 7.0, 2.0), 70.0),
        "arc": ((4.6, 9.0, 1.65), (3.6, 14.0, 1.8), 82.0)}.items():
    l, p, y = vers(pos, cible)
    VUES[nom] = (l, p, y, fv)
ORDRE = [v for v in (ENV.get("VC_VUES") or "trottoir,seuil,bar,salle,fond,dehors").split(",") if v]
VARIANTES = []
for v in (ENV.get("VC_VARIANTES") or "jour:lum=1").split(";"):
    if v.strip():
        nom, _, reg = v.partition(":")
        VARIANTES.append((nom.strip(), {k: float(x) for k, x in (kv.split("=") for kv in reg.split(",") if kv)}))
# marche : départ sur le trottoir, à 0,23 m de l'axe de la porte (l'ouverture fait 1,3 m : la capsule du promeneur, 0,7 m, doit y passer ; le poteau de la marquise est de l'autre côté), direction : vers l'intérieur (x décroissant)
D0 = monde_b((11.2, Y_PORTE - 0.23, 0.0))
D1 = monde_b((0.5, Y_PORTE - 0.23, 0.0))
DEPART = (100 * D0[0], -100 * D0[1], 100 * (D0[2] + 1.0))
DIR = (D1[0] - D0[0], -(D1[1] - D0[1]))
YAW_MARCHE = math.degrees(math.atan2(DIR[1], DIR[0]))
X_SEUIL = monde_b((7.18, Y_PORTE, 0.0))[0] * 100


def log(*a):
    unreal.log_warning("[jeu_napoleon_int] " + " ".join(str(x) for x in a))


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


def place(loc, yaw, cache=True):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(*loc), unreal.Rotator(0, 0, yaw), False, True)
    p.set_actor_hidden_in_game(cache)


def suite(phase):
    etat.update(phase=phase, t=time.time())


def regle_variante(reg):
    """Rejoue dans le jeu les réglages d'une variante : intensité des lampes (facteur), volume PP_InterieurNap (expo, temp), MPC_Ville.Nuit."""
    w = monde()
    n = 0
    for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "LumiereNapInterieur"):
        c = a.get_component_by_class(unreal.PointLightComponent)
        base = etat.setdefault("base", {}).setdefault(a.get_name(), c.get_editor_property("intensity"))
        c.set_editor_property("intensity", base * reg.get("lum", 1.0))
        n += 1
    if "expo" in reg or "temp" in reg:
        for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume):
            if a.get_actor_label() == "PP_InterieurNap":
                st = a.get_editor_property("settings")
                if "expo" in reg:
                    st.set_editor_property("auto_exposure_bias", reg["expo"])
                if "temp" in reg:
                    st.set_editor_property("white_temp", reg["temp"])
                a.set_editor_property("settings", st)
    unreal.MaterialLibrary.set_scalar_parameter_value(w, unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville"), "Nuit", reg.get("nuit", 0.0))
    log("variante : lampes", n, reg)


def diagnostic(p):
    """Si le promeneur est arrêté : ce que des rayons tirés devant lui (plusieurs hauteurs et décalages) touchent, et sa capsule."""
    try:
        cap = p.get_component_by_class(unreal.CapsuleComponent)
        log("capsule : rayon", cap.get_scaled_capsule_radius(), "demi-hauteur", cap.get_scaled_capsule_half_height())
    except Exception as ex:
        log("capsule non lue :", str(ex)[:80])
    l = p.get_actor_location()
    n = math.hypot(*DIR)
    dx, dy = DIR[0] / n, DIR[1] / n
    for r in (35.0, 20.0, 5.0):                                      # capsules de plus en plus fines : à quel rayon le passage s'ouvre
        a = unreal.Vector(l.x, l.y, l.z)
        b = unreal.Vector(l.x + dx * 200.0, l.y + dy * 200.0, l.z)
        try:
            h = unreal.SystemLibrary.capsule_trace_single(monde(), a, b, r, 90.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [p], unreal.DrawDebugTrace.NONE, True)
            t = h.to_tuple() if h else None
            if t and t[0]:
                c = t[10]
                log("capsule r", r, ": touche", c.get_name() if c else "?", "de", (c.get_owner().get_actor_label() if c and c.get_owner() else "?"), "à", round(t[3], 1), "cm, point", t[5])
            else:
                log("capsule r", r, ": libre sur 200 cm")
        except Exception as ex:
            log("capsule non tirée :", str(ex)[:100])
    for dz in (-60.0, 60.0):
        for dl in (-30.0, 0.0, 30.0):
            a = unreal.Vector(l.x - dy * dl, l.y + dx * dl, l.z + dz)
            b = unreal.Vector(a.x + dx * 200.0, a.y + dy * 200.0, a.z)
            try:
                h = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [p], unreal.DrawDebugTrace.NONE, True)
                t = h.to_tuple() if h else None
                if t and t[0]:
                    c = t[10]
                    log("rayon dz", dz, "dl", dl, ": touche", c.get_name() if c else "?", "de", (c.get_owner().get_actor_label() if c and c.get_owner() else "?"), "à", round(t[3], 1), "cm")
                else:
                    log("rayon dz", dz, "dl", dl, ": rien sur 200 cm")
            except Exception as ex:
                log("rayon non tiré :", str(ex)[:100])
                return


def capture(nom):
    n = f"{ETIQ}_{VARIANTES[etat['v']][0]}_{nom}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat.update(fichier=f, nom=n)
    suite("ecriture")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        for nom in VUES:
            loc, pitch, yaw, fv = VUES[nom]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc), unreal.Rotator(0, pitch, yaw))
            a.set_actor_label("VCCam_" + nom)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", fv)
            c.set_editor_property("aspect_ratio", 16 / 9)
            c.set_editor_property("constrain_aspect_ratio", True)
        LES.editor_set_game_view(True)
        log("caméras créées ; attente", PREMIER, "s (shaders) ; départ", DEPART, "; cap", round(YAW_MARCHE, 1))
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            place(DEPART, YAW_MARCHE, False)
            log("jeu démarré")
            suite("chargement")
    elif ph == "chargement":
        place(DEPART, YAW_MARCHE, False)
        if now - e["t"] > 45:
            regle_variante(VARIANTES[0][1])
            e["t_marche"] = now
            suite("marche" if MARCHE else "vues")
    elif ph == "marche":
        p = pion()
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        pc.set_control_rotation(unreal.Rotator(0, 0, YAW_MARCHE))
        p.add_movement_input(unreal.Vector(DIR[0], DIR[1], 0), 1.0, False)
        t = now - e["t_marche"]
        if int(t) > len(e["marche"]):
            l = p.get_actor_location()
            e["marche"].append([round(t, 1), round(l.x, 1), round(l.y, 1), round(l.z, 1)])
        if t > 16:
            l = p.get_actor_location()
            e["fin_marche"] = [round(l.x, 1), round(l.y, 1), round(l.z, 1)]
            log("fin de marche :", e["fin_marche"], "; trace :", e["marche"])
            diagnostic(p)
            pc.set_view_target_with_blend(p, 0.0)
            e["vue"] = "marche"
            e["t"] = now
            suite("calme_marche")
    elif ph == "calme_marche":
        if now - e["t"] > 6:
            capture("marche")
    elif ph == "vues":
        if e["i"] >= len(ORDRE):
            e["v"] += 1
            e["i"] = 0
            if e["v"] >= len(VARIANTES):
                suite("fin")
                return
            regle_variante(VARIANTES[e["v"]][1])
            e["t"] = now
            suite("variante")
            return
        nom = ORDRE[e["i"]]
        loc, pitch, yaw, fv = VUES[nom]
        place(loc, yaw)
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + nom)
        if cams:
            pc.set_view_target_with_blend(cams[0], 0.0)
        e["vue"] = nom
        e["t"] = now
        suite("calme")
    elif ph == "variante":
        if now - e["t"] > 8:
            suite("vues")
    elif ph == "calme":
        loc, pitch, yaw, fv = VUES[e["vue"]]
        place(loc, yaw)
        if now - e["t"] > (ATTENTE if (e["i"] == 0 and e["v"] == 0) else 10):
            capture(e["vue"])
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            if e.get("vue") == "marche" and "marche_ecrite" not in e:
                e["marche_ecrite"] = True
                fin = e.get("fin_marche")
                mes = {"depart_cm": list(DEPART), "seuil_x_cm": X_SEUIL, "trace": e["marche"], "fin": fin, "yaw": YAW_MARCHE,
                       "entre": bool(fin and abs(fin[0] - DEPART[0]) > abs(X_SEUIL - DEPART[0]) + 50.0)}
                (SORTIE / "napoleon_marche.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
                log("mesures :", mes)
                suite("vues")
                return
            e["i"] += 1
            suite("vues")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
