"""Vérification EN JEU du chantier M3 (regard du joueur et des passants ; voir docs/UNREAL.md, « Regard du joueur et des passants »).

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_regard.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/m3_regard), VC_PREMIER (s de shaders, 45), VC_MESURE (s par segment du profileur, 15),
VC_SEULEMENT (défaut temps,passant,regardeur,musicien,vitrine,d4,promenade,pigeon), VC_PAS (s entre deux images d'une séquence, 0,4).
Séquences (caméra fixe `VCCam_m3`, le joueur immobile, rien n'est forcé : le greffon choisit lui-même ce qu'il regarde) :
  passant    le joueur à 1,6 m de la ligne d'un marcheur, tourné vers sa ligne ; caméra en face de lui, de l'autre côté de la ligne ;
  regardeur  idem avec un marcheur de la part qui regarde le joueur (VCFouleSousSysteme.est_regardeur), caméra du côté du joueur, tournée vers le marcheur qui arrive ;
  musicien   le joueur à 4 m d'un musicien, qui est à 60 degrés sur sa gauche ;
  (caméra des séquences du joueur : devant lui, décalée de 30 degrés du côté opposé à la cible, qui est dans le cadre)
  vitrine    le joueur sur le trottoir, une vitrine de vie.json à 50 degrés devant lui ; caméra en face de lui, puis en gros plan sur le visage ;
  pigeon     le joueur marche vers le pigeon posé le plus proche, qui s'envole à 3,8 m de lui ;
  d4         conversation d'essai (OuvrirEssai, sans modèle) avec un figurant debout : le regard M3 doit s'effacer (poids 0) pendant toute la scène
             et 3 s après ; images de la scène ;
  promenade  le joueur marche 30 s rue Bourbon : relevé des cibles choisies (genres, durées, fins) ;
  temps      temps d'image (profileur CSV, le joueur immobile rue Bourbon) : regard actif, coupé (vc.regard 0, vc.regard.passants 0), actif.
Écrit <sortie>/m3_<séquence>_<k>.png, m3_trace.json (état du regard à chaque image), m3_mesures.json, m3_journal.txt, et quitte l'éditeur.
"""
import csv
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m3_regard")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MESURE = float(ENV.get("VC_MESURE") or 15)
PAS = float(ENV.get("VC_PAS") or 0.4)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "temps,passant,regardeur,musicien,vitrine,d4,promenade,pigeon").split(",") if e]
BOURBON = (-6400.0, 515.95, 190.0)
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
CIBLES = json.loads((PROJET / "Data" / "regard_cibles.json").read_text(encoding="utf-8"))["cibles"]
VIE = json.loads((RACINE / "out" / "vieux_carre" / "vie.json").read_text(encoding="utf-8"))
mes = {"sequences": {}, "temps_image": {}}
if ENV.get("VC_SEULEMENT") and (SORTIE / "m3_mesures.json").exists():
    # séquences choisies : on complète les mesures du passage complet précédent au lieu de les effacer
    mes.update(json.loads((SORTIE / "m3_mesures.json").read_text(encoding="utf-8")))
trace = []
etat = {"gen": None, "attente": 0.0, "fin": False, "seq": None, "erreurs": 0, "marche": None}


def log(*a):
    ligne = "[jeu_regard] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "m3_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def ss():
    w = monde()
    return unreal.VCDialogueSousSysteme.obtenir(w) if w else None


def cmd(c):
    unreal.SystemLibrary.execute_console_command(monde(), c)


def regard():
    try:
        return json.loads(unreal.VCFouleSousSysteme.etat_regard(monde()))
    except Exception as e:
        return {"erreur": str(e)[:120]}


def corps_joueur():
    if "body" not in etat:
        etat["body"] = etat["face"] = None
        for cac in pion().get_components_by_class(unreal.ChildActorComponent):
            a = cac.get_editor_property("child_actor")
            if a:
                for c in a.get_components_by_class(unreal.SkeletalMeshComponent):
                    if str(c.get_name()) == "Body":
                        etat["body"] = c
                    elif str(c.get_name()) == "Face":
                        etat["face"] = c
        log("le joueur :", etat["body"], etat["face"])
    return etat["body"], etat["face"]


def va(x, y, z, yaw):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))


def camera(pos, vise, fov=40.0):
    w = monde()
    cams = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.CameraActor.static_class()) if a.get_actor_label().startswith("VCCam_m3")]
    c = cams[0]
    c.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, vise), False, True)
    c.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(w, 0).set_view_target_with_blend(c, 0.0)


def cadre(c, x, yaw, fov=60.0, dist=380.0, poids=0.4):
    """Caméra devant le joueur (tête `c`), décalée de 30 degrés du côté opposé à la cible `x`, visant entre lui et la cible : on voit son
    visage se tourner et ce qu'elle regarde dans le même cadre."""
    a0 = math.radians(yaw)
    ax = math.atan2(x.y - c.y, x.x - c.x)
    d = (ax - a0 + math.pi) % (2 * math.pi) - math.pi
    ac = a0 - math.copysign(math.radians(30), d)
    pos = unreal.Vector(c.x + dist * math.cos(ac), c.y + dist * math.sin(ac), c.z + 15)
    vise = unreal.Vector(c.x + (x.x - c.x) * poids, c.y + (x.y - c.y) * poids, c.z - 10)
    camera(pos, vise, fov)


def vue_joueur():
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)


def capture(nom):
    f = SORTIE / f"{nom}.png"
    ok = ss().capture_ecran(str(f))
    r = regard()
    mes["sequences"].setdefault(etat["seq"] or "?", {}).setdefault("captures", []).append(
        {"image": f.name, "ok": bool(ok), "cible": r.get("cible"), "voulu": r.get("voulu"), "tete": r.get("tete"), "yeux": r.get("yeux"),
         "poids": r.get("poids"), "passants": r.get("passants")})
    log("capture", f.name, (r.get("cible") or {}).get("genre"), (r.get("cible") or {}).get("nom"), "tête", r.get("tete"), "yeux", r.get("yeux"), "passants", len(r.get("passants") or []))


def libre(a, b):
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()], unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return True


def passants():
    cls = unreal.load_asset("/Game/Foule/BP_Passant").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def corps(a):
    return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")


def prop(a, nom, defaut=None):
    try:
        return a.get_editor_property(nom)
    except Exception:
        return defaut


def tags(a):
    return [str(t) for t in a.get_editor_property("tags")]


def seul(a):
    return all(not t.startswith("vc_avec=") or t == "vc_avec=1" for t in tags(a))


def oeil():
    """Rotation de l'oeil gauche du visage (repère du composant) : bouge-t-il avec les courbes ?"""
    _b, f = corps_joueur()
    if f is None:
        return None
    for nom in ("FACIAL_L_Eye", "FACIAL_L_EyeParallel", "FACIAL_L_Eye_none"):
        try:
            if f.get_bone_index(nom) >= 0:
                t = f.get_socket_transform(nom, unreal.RelativeTransformSpace.RTS_COMPONENT)
                h = f.get_socket_transform("head", unreal.RelativeTransformSpace.RTS_COMPONENT)
                r = unreal.MathLibrary.make_relative_transform(t, h).rotation.rotator()
                return [nom + "/head", round(r.pitch, 2), round(r.yaw, 2), round(r.roll, 2)]
        except Exception:
            continue
    return None


def echantillon():
    r = regard()
    if etat["seq"]:
        r["seq"] = etat["seq"]
        r["oeil_visage"] = oeil()
        r.pop("historique", None)
        r["t_jeu"] = round(unreal.GameplayStatics.get_time_seconds(monde()), 3)
        trace.append(r)


# ------------------------------------------------------------------ séquences
def marcheur_droit(ref, condition, deja=()):
    """Marcheur chargé, seul, sur une ligne droite de 10 m devant lui, place libre ; le plus proche de ref."""
    tous = passants()
    for a in sorted(tous, key=lambda b: math.hypot(corps(b).get_world_location().x - ref[0], corps(b).get_world_location().y - ref[1])):
        if a.get_name() in deja or not condition(a) or not seul(a) or not prop(a, "EnMarche", True):
            continue
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        d0 = prop(a, "Dist", 0.0)
        dirs = [sp.get_direction_at_distance_along_spline((d0 + 100 * k) % L, unreal.SplineCoordinateSpace.WORLD) for k in (0, 5, 10)]
        if any(sp.get_scale_at_distance_along_spline((d0 + 100 * k) % L).x > 0.5 for k in range(11)):
            continue                                          # arrêt (vitrine) sur le chemin
        if all(abs(dv.x * dirs[0].x + dv.y * dirs[0].y) > 0.985 for dv in dirs):
            return a
    return None


def seq_passant(nom, regardeur):
    """Le joueur à 1,6 m de la ligne d'un marcheur, 7 m devant lui, tourné vers sa ligne."""
    x0, y0 = pion().get_actor_location().x, pion().get_actor_location().y
    essais = []
    for essai in range(3):
        cond = (lambda a: unreal.VCFouleSousSysteme.est_regardeur(a)) if regardeur else (lambda a: True)
        a = marcheur_droit((x0, y0), cond, essais)
        if a is None:
            log(nom, ": aucun marcheur adapté")
            return
        essais.append(a.get_name())
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        d0 = prop(a, "Dist", 0.0)
        cote = prop(a, "Cote", 0.0) or 0.0
        av = 700.0
        pt = sp.get_location_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
        f = sp.get_direction_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
        r = unreal.Vector(-f.y, f.x, 0.0)
        # côté libre : à droite ou à gauche de la ligne, celui où le joueur n'est pas dans un mur
        for s in (1.0, -1.0):
            cx, cy = pt.x + r.x * (cote + s * 160.0), pt.y + r.y * (cote + s * 160.0)
            if libre(unreal.Vector(pt.x, pt.y, pt.z + 120), unreal.Vector(cx, cy, pt.z + 120)):
                break
        yaw = math.degrees(math.atan2(-r.y * s, -r.x * s))           # tourné vers la ligne
        va(cx, cy, pt.z + 100.0, yaw)
        p = pion()
        yield 0.4
        pc = p.get_actor_location()
        tete = unreal.Vector(pc.x, pc.y, pc.z + 55)
        fw = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        if regardeur:
            # du côté du joueur, un peu après lui et en retrait de la ligne, tourné vers le marcheur qui arrive : son visage de face,
            # Le joueur de trois quarts dos au premier plan
            depuis = unreal.Vector(pt.x + f.x * 260 + r.x * (cote + s * 240.0), pt.y + f.y * 260 + r.y * (cote + s * 240.0), pt.z + 170)
            vise = unreal.Vector(pt.x - f.x * 250 + r.x * cote, pt.y - f.y * 250 + r.y * cote, pt.z + 150)
            camera(depuis, vise, 40.0)
        else:
            # devant elle, décalée du côté opposé au marcheur : son visage et le marcheur qui arrive dans le même cadre
            cadre(tete, unreal.Vector(pt.x - f.x * 300, pt.y - f.y * 300, pt.z + 150), yaw)
        etat["seq"] = f"{nom}{'' if essai == 0 else '_' + str(essai)}"
        mes["sequences"][etat["seq"]] = {"marcheur": a.get_actor_label(), "regardeur": bool(unreal.VCFouleSousSysteme.est_regardeur(a)),
                                         "joueur": [round(pc.x), round(pc.y), round(yaw)], "captures": []}
        # le marcheur arrive à hauteur du joueur au bout de av / vitesse
        v = prop(a, "Vitesse", 120.0) or 120.0
        duree = av / v + 3.5
        log(etat["seq"], ": marcheur", a.get_actor_label(), "à", round(av / v, 1), "s, regardeur", mes["sequences"][etat["seq"]]["regardeur"])
        k, t0 = 0, time.time()
        while time.time() - t0 < duree:
            capture(f"m3_{etat['seq']}_{k:02d}")
            k += 1
            yield PAS
        r_ = regard()
        hist = r_.get("historique") or []
        mes["sequences"][etat["seq"]]["historique"] = hist
        vu = any(a.get_name() in h and ("passant" in h) for h in hist)
        mes["sequences"][etat["seq"]]["joueur_l_a_regarde"] = vu
        mes["sequences"][etat["seq"]]["il_l_a_regardee"] = any(a.get_actor_label() in h and "la regarde" in h for h in hist)
        log(etat["seq"], ": le joueur l'a regardé", vu, "; il l'a regardée", mes["sequences"][etat["seq"]]["il_l_a_regardee"])
        etat["seq"] = None
        ok = mes["sequences"][f"{nom}{'' if essai == 0 else '_' + str(essai)}"]["il_l_a_regardee" if regardeur else "joueur_l_a_regarde"]
        if ok:
            return
        yield 1.0


def acteurs_tag(motif):
    return [a for a in unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VC_Dialogue") if any(re.match(motif, t) for t in tags(a))]


def seq_musicien():
    mus = [a for a in VIE["activites"] if a.get("type") == "musicien"]
    x0, y0 = pion().get_actor_location().x, pion().get_actor_location().y
    mus.sort(key=lambda a: math.hypot(100 * a["x"] - x0, -100 * a["y"] - y0))
    for i, m_ in enumerate(mus[:3]):
        mx, my = 100 * m_["x"], -100 * m_["y"]
        va(mx + 450, my, 200.0, 180.0)
        yield 12.0                                            # chargement des cases
        cand = [a for a in acteurs_tag(r"^vc_(activite|profil)=musicien$") if math.hypot(a.get_actor_location().x - mx, a.get_actor_location().y - my) < 600]
        if not cand:
            log("musicien", i, ": pas d'acteur près de", round(mx), round(my))
            continue
        a = cand[0]
        q = a.get_actor_location()
        # Le joueur à 4 m, le musicien à 60 degrés sur sa gauche ; on essaie plusieurs directions (ligne de vue dégagée)
        for k in range(12):
            ang = math.radians(30 * k)
            cx, cy = q.x + 400 * math.cos(ang), q.y + 400 * math.sin(ang)
            if libre(unreal.Vector(q.x, q.y, q.z + 60), unreal.Vector(cx, cy, q.z + 60)) and not libre(unreal.Vector(cx, cy, q.z + 60), unreal.Vector(cx, cy, q.z - 200)):
                break
        vers = math.degrees(math.atan2(q.y - cy, q.x - cx))
        yaw = vers + 60.0                                     # lacet + : vers la droite ; le musicien est donc à 60 degrés à gauche
        va(cx, cy, q.z + 20.0, yaw)
        yield 0.5
        pc = pion().get_actor_location()
        cadre(unreal.Vector(pc.x, pc.y, pc.z + 55), unreal.Vector(q.x, q.y, q.z + 60), yaw)
        etat["seq"] = f"musicien{'' if i == 0 else '_' + str(i)}"
        mes["sequences"][etat["seq"]] = {"musicien": a.get_actor_label(), "captures": []}
        k, t0 = 0, time.time()
        while time.time() - t0 < 8.0:
            capture(f"m3_{etat['seq']}_{k:02d}")
            k += 1
            yield PAS
        hist = regard().get("historique") or []
        mes["sequences"][etat["seq"]]["historique"] = hist
        vu = any("musicien" in h and "fin" not in h for h in hist[-8:])
        mes["sequences"][etat["seq"]]["joueur_l_a_regarde"] = vu
        log(etat["seq"], ": le joueur a regardé le musicien", vu)
        etat["seq"] = None
        if vu:
            return


def seq_vitrine():
    x0, y0 = pion().get_actor_location().x, pion().get_actor_location().y
    vit = [c for c in CIBLES if c[5] == 0]
    vit.sort(key=lambda c: math.hypot(c[0] - x0, c[1] - y0))
    faits = 0
    for i, c in enumerate(vit[:40]):
        if faits >= 2:
            return
        x, y, z, nx, ny, _g = c
        tx, ty = -ny, nx                                      # le long de la façade
        cx, cy = x + nx * 200 - tx * 180, y + ny * 200 - ty * 180
        if not libre(unreal.Vector(cx, cy, z), unreal.Vector(x + nx * 45, y + ny * 45, z)):
            continue
        yaw = math.degrees(math.atan2(ty, tx))
        va(cx, cy, z - 35.0, yaw)
        yield 1.0
        pc = pion().get_actor_location()
        if faits == 0:
            cadre(unreal.Vector(pc.x, pc.y, pc.z + 55), unreal.Vector(x, y, z), yaw)
        else:
            # gros plan sur le visage (yeux d'abord, tête ensuite)
            fw = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
            camera(unreal.Vector(pc.x + fw.x * 140 + nx * 25, pc.y + fw.y * 140 + ny * 25, pc.z + 62), unreal.Vector(pc.x, pc.y, pc.z + 58), 30.0)
        etat["seq"] = f"vitrine_{faits}"
        mes["sequences"][etat["seq"]] = {"vitrine": [round(x), round(y), round(z)], "captures": []}
        k, t0 = 0, time.time()
        while time.time() - t0 < 7.0:
            capture(f"m3_{etat['seq']}_{k:02d}")
            k += 1
            yield PAS if faits == 0 else 0.15
        hist = regard().get("historique") or []
        mes["sequences"][etat["seq"]]["historique"] = hist
        vu = any(" vitrine " in h for h in hist[-8:])
        mes["sequences"][etat["seq"]]["joueur_l_a_regardee"] = vu
        log(etat["seq"], ": vitrine regardée", vu)
        etat["seq"] = None
        if vu:
            faits += 1
        yield 0.5


def seq_pigeon():
    """Le joueur marche vers le pigeon posé le plus proche (il s'envole à 3,8 m de lui) ; caméra fixe devant lui."""
    yield 1.0
    cls = unreal.load_asset("/Game/Oiseaux/BP_Pigeon").generated_class()
    p = pion().get_actor_location()
    pg = [a for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), cls) if (prop(a, "Etat", 0.0) or 0.0) < 0.5]
    pg.sort(key=lambda a: math.hypot(a.get_actor_location().x - p.x, a.get_actor_location().y - p.y))
    for i, a in enumerate(pg[:12]):
        q = a.get_actor_location()
        for k in range(8):
            yaw = 45.0 * k
            ang = math.radians(yaw + 180 - 22)              # départ à 8 m, le pigeon à 22 degrés sur sa droite
            cx, cy = q.x + 800 * math.cos(ang), q.y + 800 * math.sin(ang)
            if libre(unreal.Vector(cx, cy, q.z + 120), unreal.Vector(q.x, q.y, q.z + 120)) and libre(unreal.Vector(cx, cy, q.z + 120), unreal.Vector(cx + 900 * math.cos(math.radians(yaw)), cy + 900 * math.sin(math.radians(yaw)), q.z + 120)):
                break
        else:
            continue
        va(cx, cy, q.z + 100.0, yaw)
        yield 0.6
        pc = pion().get_actor_location()
        cadre(unreal.Vector(pc.x, pc.y, pc.z + 55), q, yaw, fov=60.0, dist=900.0, poids=0.5)
        etat["seq"] = f"pigeon{'' if i == 0 else '_' + str(i)}"
        mes["sequences"][etat["seq"]] = {"pigeon": a.get_actor_label(), "captures": []}
        etat["marche"] = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        k, t0 = 0, time.time()
        while time.time() - t0 < 7.0:
            capture(f"m3_{etat['seq']}_{k:02d}")
            k += 1
            if time.time() - t0 > 4.5:
                etat["marche"] = None
            yield PAS
        etat["marche"] = None
        hist = regard().get("historique") or []
        mes["sequences"][etat["seq"]]["historique"] = hist
        vu = any(" oiseau " in h for h in hist[-6:])
        mes["sequences"][etat["seq"]]["envol"] = (prop(a, "Etat", 0.0) or 0.0) > 0.5
        mes["sequences"][etat["seq"]]["joueur_l_a_regarde"] = vu
        log(etat["seq"], ": envol", mes["sequences"][etat["seq"]]["envol"], "; regardé", vu)
        etat["seq"] = None
        if vu:
            return
        yield 1.0


def seq_d4():
    """Conversation d'essai : M3 doit rester à zéro pendant la scène D4 et 3 s après."""
    p = pion().get_actor_location()
    cand = []
    for a in acteurs_tag(r"^vc_activite=(attente|regarder)$"):
        if any(t.startswith("vc_groupe=") for t in tags(a)):
            continue
        q = a.get_actor_location()
        cand.append((math.hypot(q.x - p.x, q.y - p.y), a))
    if not cand:
        log("d4 : aucun figurant debout")
        return
    cand.sort(key=lambda c: c[0])
    a = cand[0][1]
    q = a.get_actor_location()
    va(q.x + 380, q.y, q.z + 20, 180.0)
    vue_joueur()
    yield 2.0
    etat["seq"] = "d4"
    mes["sequences"]["d4"] = {"figurant": a.get_actor_label(), "captures": [], "poids": []}
    s = ss()
    s.bloquer_clavier(True)
    s.regler_delai_essai(3.0)
    s.programmer_tour("Bonjour ! Oui, je suis du quartier.", "amuse", "sourit", False)
    s.programmer_tour("Bonne journée, mademoiselle.", "chaleureux", "hoche_la_tete", True)
    s.ouvrir_essai(a)
    t0 = time.time()
    k = 0
    while time.time() - t0 < 30 and not s.scene_est_prete():
        mes["sequences"]["d4"]["poids"].append([round(time.time() - t0, 2), regard().get("poids"), regard().get("conversation")])
        yield 0.3
    capture(f"m3_d4_{k:02d}"); k += 1
    s.dire("Bonjour, vous êtes du quartier ?")
    t1 = time.time()
    while time.time() - t1 < 9:
        mes["sequences"]["d4"]["poids"].append([round(time.time() - t0, 2), regard().get("poids"), regard().get("conversation")])
        if int((time.time() - t1) / 3) >= k:
            capture(f"m3_d4_{k:02d}"); k += 1
        yield 0.3
    s.fermer()
    t2 = time.time()
    while time.time() - t2 < 9:
        r = regard()
        mes["sequences"]["d4"]["poids"].append([round(time.time() - t0, 2), r.get("poids"), r.get("conversation")])
        yield 0.3
    capture(f"m3_d4_{k:02d}")
    s.bloquer_clavier(False)
    pw = [x[1] for x in mes["sequences"]["d4"]["poids"] if x[2]]
    mes["sequences"]["d4"]["poids_max_pendant"] = max(pw) if pw else None
    log("d4 : poids du regard M3 pendant la conversation, au plus", mes["sequences"]["d4"]["poids_max_pendant"])
    etat["seq"] = None


def seq_promenade():
    """Le joueur marche 30 s rue Bourbon (entrée simulée) : relevé des cibles."""
    va(*BOURBON, 180.0)
    vue_joueur()
    yield 2.0
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    etat["seq"] = "promenade"
    mes["sequences"]["promenade"] = {"captures": []}
    etat["marche"] = unreal.Vector(-1, 0, 0)
    yield 30.0
    etat["marche"] = None
    r = regard()
    mes["sequences"]["promenade"]["historique"] = r.get("historique")
    mes["sequences"]["promenade"]["bilan"] = {k: r.get(k) for k in ("choix", "coups_d_oeil", "traces", "ms_moyen", "ms_max", "ticks")}
    genres = {}
    for h in r.get("historique") or []:
        m = re.match(r"^[0-9.]+ (\w+) ", h)
        if m and m.group(1) != "fin":
            genres[m.group(1)] = genres.get(m.group(1), 0) + 1
    mes["sequences"]["promenade"]["genres"] = genres
    log("promenade :", genres, mes["sequences"]["promenade"]["bilan"])
    etat["seq"] = None


def csv_lit(nom):
    fs = sorted(CSV_DIR.glob(f"*{nom}*.csv"), key=lambda p: p.stat().st_mtime)
    if not fs:
        return {"fichier": None}
    rows = list(csv.reader(open(fs[-1], encoding="utf-8", errors="ignore")))
    h = rows[0]
    res = {"fichier": fs[-1].name, "images": len(rows) - 1}
    for col in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime"):
        if col in h:
            i = h.index(col)
            v = sorted(float(r[i]) for r in rows[1:] if len(r) > i and re.match(r"^[0-9.]+$", r[i]))
            if v:
                res[col] = {"mediane": round(v[len(v) // 2], 2), "p95": round(v[int(len(v) * .95)], 2), "moyenne": round(sum(v) / len(v), 2)}
    return res


def segment(nom, actif):
    va(*BOURBON, 180.0)
    vue_joueur()
    cmd(f"vc.regard {1 if actif else 0}")
    cmd(f"vc.regard.passants {1 if actif else 0}")
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    fichier = f"m3_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    yield MESURE
    cmd("CsvProfile STOP")
    r = regard()
    yield 4.0
    mes["temps_image"][nom] = {"actif": actif, "csv": csv_lit(fichier), "regard": {k: r.get(k) for k in ("ticks", "ms_moyen", "ms_max", "traces", "choix", "coups_d_oeil")},
                               "vcfoule": json.loads(unreal.VCFouleSousSysteme.bilan(monde()))}
    log("temps", nom, mes["temps_image"][nom]["csv"].get("FrameTime"), mes["temps_image"][nom]["regard"])
    cmd("vc.regard 1")
    cmd("vc.regard.passants 1")


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    while pion() is None or ss() is None:
        yield 1.0
    yield 8.0
    va(*BOURBON, 180.0)
    yield 35.0
    try:
        import ciel
        if ciel.lit_nuit(monde()) >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    cmd("vc.regard.journal 1")
    corps_joueur()
    mes["depart"] = regard()
    log("regard au départ :", {k: v for k, v in mes["depart"].items() if k != "historique"})
    if "temps" in SEULEMENT:
        yield from segment("actif", True)
        yield from segment("coupe", False)
        yield from segment("actif_2", True)
    for nom in ("passant", "regardeur"):
        if nom in SEULEMENT:
            va(*BOURBON, 180.0)
            yield 3.0
            yield from seq_passant(nom, nom == "regardeur")
    if "vitrine" in SEULEMENT:
        va(*BOURBON, 180.0)
        yield 2.0
        yield from seq_vitrine()
    if "d4" in SEULEMENT:
        va(*BOURBON, 180.0)
        yield 3.0
        yield from seq_d4()
    if "promenade" in SEULEMENT:
        yield from seq_promenade()
    if "musicien" in SEULEMENT:
        yield from seq_musicien()
    if "pigeon" in SEULEMENT:
        yield from seq_pigeon()
    etat["fin"] = True


def tick(dt):
    try:
        if monde() is not None and pion() is not None:
            if etat["marche"] is not None:
                pion().add_movement_input(etat["marche"], 1.0, False)
            echantillon()
        if time.time() >= etat["attente"]:
            if etat["gen"] is None:
                etat["gen"] = scenario()
            try:
                etat["attente"] = time.time() + (next(etat["gen"]) or 0.0)
            except StopIteration:
                etat["fin"] = True
    except Exception:
        import traceback
        etat["erreurs"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["erreurs"] >= 3:
            etat["fin"] = True
    if etat["fin"]:
        terminer()


def terminer():
    if etat.get("termine"):
        return
    etat["termine"] = True
    (SORTIE / "m3_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    (SORTIE / "m3_trace.json").write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_m3"):
            EAS.destroy_actor(a)
    log("terminé")
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_m3")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
