"""Jeu dans l'éditeur (PIE) : captures et contrôle des oiseaux animés (voir docs/UNREAL.md, « Oiseaux »).

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_oiseaux.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures), VC_PREMIER (s avant le jeu, défaut 45), VC_ATTENTE (s avant chaque capture, défaut 10).
Écrit <sortie>/oiseaux_jackson.png (place Jackson), oiseaux_sol.png (pigeons de près), oiseaux_envol.png (en plein envol), oiseaux_vol.png (groupe en vol),
oiseaux_mesures.json et oiseaux_journal.txt ; le contrôle d'envol mesure le déplacement d'un pigeon quand le promeneur s'approche à 2,5 m.
"""
import json
import math
import os
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 10)
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
etat = {"phase": "debut", "t": time.time(), "mesures": {}, "n": 0}


def log(*a):
    ligne = "[jeu_oiseaux] " + " ".join(str(x) for x in a)
    unreal.log(ligne)
    with open(SORTIE / "oiseaux_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def place(x, y, z, yaw, pitch=-4.0):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, pitch, yaw))


def pigeons():
    cls = unreal.load_asset("/Game/Oiseaux/BP_Pigeon").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def cap_vers(p, c):
    return math.degrees(math.atan2(c.y - p.y, c.x - p.x))


def capture(nom):
    f = SHOTS / nom
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, nom)
    etat["fichier"] = f


def fichier_pret(now):
    f = etat["fichier"]
    ok = (f.exists() and f.stat().st_size > 0 and now - etat["t"] > 3) or now - etat["t"] > 60
    if ok:
        import shutil
        if f.exists():
            shutil.copyfile(f, SORTIE / f.name)
        log("capture", f.name, "ok" if f.exists() else "ABSENTE")
    return ok


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            c = CAMS["square"]["unreal"]
            x, y, z = c["lieu_cm"]
            e["jackson"] = (x, y, 120.0, c["rotation_deg"]["yaw"])
            place(*e["jackson"])
            log("jeu démarré ; promeneur place Jackson")
            suite("jackson")
    elif ph == "jackson":
        place(*e["jackson"], pitch=2.0)
        if now - e["t"] > ATTENTE:
            capture("oiseaux_jackson.png")
            suite("ecr_jackson")
    elif ph == "ecr_jackson":
        if fichier_pret(now):
            ps = pigeons()
            log("pigeons chargés :", len(ps))
            e["mesures"]["pigeons_charges"] = len(ps)
            # le groupe de pigeons le plus fourni (voisins à moins de 3 m), de 15 à 60 m du point de vue de la place
            c = e["jackson"]
            cam = unreal.Vector(c[0], c[1], 0)
            locs = [(a, a.get_actor_location()) for a in ps]
            def score(t):
                d = t[1].distance(cam)
                return sum(1 for _, l in locs if l.distance(t[1]) < 300.0) if 1500.0 < d < 6000.0 else -1
            cible, L = max(locs, key=score)
            e["cible"], e["L0"] = cible, L
            ang = math.atan2(L.y - cam.y, L.x - cam.x)            # le promeneur vient de la place : vue dégagée
            P = unreal.Vector(L.x - 800.0 * math.cos(ang), L.y - 800.0 * math.sin(ang), 120.0)
            e["P8"], e["ang"] = P, ang
            log("groupe de pigeons :", cible.get_actor_label(), "voisins", score((cible, L)))
            place(P.x, P.y, P.z, math.degrees(ang), -6.0)
            suite("sol")
    elif ph == "sol":
        P = e["P8"]
        place(P.x, P.y, P.z, math.degrees(e["ang"]), -6.0)
        if now - e["t"] > ATTENTE:
            capture("oiseaux_sol.png")
            suite("ecr_sol")
    elif ph == "ecr_sol":
        if fichier_pret(now):
            capture("oiseaux_sol2.png")
            suite("ecr_sol2")
    elif ph == "ecr_sol2":
        if fichier_pret(now):
            a = e["cible"]
            e["voisins"] = sorted(pigeons(), key=lambda b: b.get_actor_location().distance(e["L0"]))[:6]
            e["p0"] = [(b.get_actor_label(), b.get_actor_location(), b.get_editor_property("Etat")) for b in e["voisins"]]
            # approche à 2,5 m
            L = e["L0"]
            ang = e["ang"]
            Q = unreal.Vector(L.x - 250.0 * math.cos(ang), L.y - 250.0 * math.sin(ang), 120.0)
            e["Q"] = Q
            place(Q.x, Q.y, Q.z, math.degrees(ang), -8.0)
            log("promeneur à 2,5 m de", a.get_actor_label(), "; état avant :", [round(p[2]) for p in e["p0"]])
            suite("envol")
    elif ph == "envol":
        Q = e["Q"]
        place(Q.x, Q.y, Q.z, math.degrees(e["ang"]), -8.0)
        if now - e["t"] > 1.8 and "cap_envol" not in e:
            e["cap_envol"] = True
            capture("oiseaux_envol.png")
            suite("ecr_envol")
    elif ph == "ecr_envol":
        if fichier_pret(now):
            a = e["cible"]
            l1 = a.get_actor_location()
            m = {"deplacement_cm_apres_2s": round(e["L0"].distance(l1)), "hauteur_cm": round(l1.z - e["L0"].z), "etat": round(a.get_editor_property("Etat"))}
            e["mesures"]["envol"] = m
            log("après 2 s :", m, "; voisins :", [(b.get_actor_label(), round(p0[1].distance(b.get_actor_location())), round(b.get_editor_property("Etat"))) for b, p0 in zip(e["voisins"], e["p0"])])
            suite("repos")
    elif ph == "repos":
        Q = e["Q"]
        place(Q.x - 2500.0 * math.cos(e["ang"]), Q.y - 2500.0 * math.sin(e["ang"]), 120.0, math.degrees(e["ang"]), -4.0)       # le promeneur s'éloigne
        if now - e["t"] > 9:
            a = e["cible"]
            l1 = a.get_actor_location()
            m = {"deplacement_cm_apres_9s_de_plus": round(e["L0"].distance(l1)), "etat": round(a.get_editor_property("Etat")), "hauteur_cm": round(l1.z - e["L0"].z)}
            e["mesures"]["repos"] = m
            log("posé plus loin :", m)
            suite("vol")
    elif ph == "vol":
        # un groupe en vol : l'oiseau en vol le plus proche du point de vue de la place, vu de 12 m, par en dessous
        if "vue_vol" not in e:
            import struct
            from array import array
            cam = e["jackson"]
            pts = []
            with open(EXPORT / "instances.bin", "rb") as f:
                f.read(8)
                (n,) = struct.unpack("<I", f.read(4))
                head = json.loads(f.read(n).decode("utf-8"))
                d0 = f.tell()
                for m in head["modules"]:
                    if m["nom"] in ("vol0", "vol1"):
                        f.seek(d0 + m["decalage_octets"])
                        a16 = array("f")
                        a16.frombytes(f.read(m["nombre"] * 64))
                        pts += [(100 * a16[o], -100 * a16[o + 1], 100 * a16[o + 2]) for o in range(0, len(a16), 16)]
            bx, by, bz = min((p for p in pts if math.hypot(p[0] - cam[0], p[1] - cam[1]) > 1800), key=lambda p: math.hypot(p[0] - cam[0], p[1] - cam[1]))
            d = math.hypot(bx - cam[0], by - cam[1])
            ang = math.atan2(by - cam[1], bx - cam[0])
            px, py = cam[0] + (d - 1200) * math.cos(ang), cam[1] + (d - 1200) * math.sin(ang)
            e["vue_vol"] = (px, py, 120.0, math.degrees(ang), math.degrees(math.atan2(bz - 120.0, 1200.0)))
            log("vue du vol : oiseau attaché en", round(bx), round(by), round(bz), "; promeneur en", round(px), round(py))
        v = e["vue_vol"]
        place(v[0], v[1], v[2], v[3], v[4])
        if now - e["t"] > ATTENTE:
            capture("oiseaux_vol.png")
            suite("ecr_vol")
    elif ph == "ecr_vol":
        if fichier_pret(now):
            suite("fin")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        (SORTIE / "oiseaux_mesures.json").write_text(json.dumps(e["mesures"], indent=1), encoding="utf-8")
        log("terminé", e["mesures"])
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
