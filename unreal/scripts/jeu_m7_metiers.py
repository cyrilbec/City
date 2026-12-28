"""Vérification EN JEU des métiers de la rue (chantier M7 : serveurs, livreurs, balayeurs ; voir docs/UNREAL.md, « Serveurs, livreurs, balayeurs »).

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_m7_metiers.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/m7_metiers), VC_PREMIER (s de shaders, 45), VC_MESURE (s par segment du profileur, 15),
VC_SEULEMENT (défaut serveur,livreur,balayeur,temps), VC_SERVEUR, VC_LIVREUR, VC_BALAYEUR (rang du métier choisi, 0).
Séquences (caméra fixe `VCCam_m7m`) :
  serveur   un serveur relancé à sa porte : il va à une table, sert (images serrées), revient ; puis le joueur marche vers lui sur son trajet ;
  livreur   un livreur relancé au véhicule : il pousse le diable chargé, livre à la porte, ramène le diable en le tirant ; puis le joueur sur son trajet ;
  balayeur  un balayeur : il balaie (images serrées), range le balai, pousse son chariot ; puis le joueur sur sa boucle, devant le chariot ;
  temps     temps d'image rue Bourbon (profileur CSV) : métiers actifs, figés (vc.metiers 0), actifs ; coût du greffon (EtatMetiers).
Toute la durée, l'état de tous les métiers est relevé deux fois par seconde (corps, objets) : tools/verif_metiers.py y compte les contacts.
Écrit <sortie>/m7m_<séquence>_<k>.jpg, m7m_mesures.json, m7m_trace.json, m7m_journal.txt, et quitte l'éditeur.
"""
import csv
import json
import math
import os
import re
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_metiers")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MESURE = float(ENV.get("VC_MESURE") or 15)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "serveur,livreur,balayeur,temps").split(",") if e]
BOURBON = (-6400.0, 515.95, 190.0)
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
DONNEES = json.loads((PROJET / "Data" / "metiers.json").read_text(encoding="utf-8"))["metiers"]
mes = {"sequences": {}, "temps_image": {}}
trace = []
etat = {"gen": None, "attente": 0.0, "fin": False, "seq": None, "erreurs": 0, "marche": None, "releve": 0.0, "suivi": None}
GENRES = {0: "serveur", 1: "livreur", 2: "balayeur"}


def log(*a):
    ligne = "[jeu_m7m] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "m7m_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def cmd(c):
    unreal.SystemLibrary.execute_console_command(monde(), c)


def etat_metiers():
    try:
        return json.loads(unreal.VCFouleSousSysteme.etat_metiers(monde()))
    except Exception as e:
        return {"erreur": str(e)[:120]}


def un(ident):
    return next((m for m in etat_metiers().get("metiers", []) if m["id"] == ident), None)


def va(x, y, z, yaw, cache=False):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))
    p.set_actor_hidden_in_game(cache)


def camera(pos, vise, fov=50.0):
    w = monde()
    c = next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.CameraActor.static_class()) if a.get_actor_label().startswith("VCCam_m7m"))
    c.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, vise), False, True)
    c.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(w, 0).set_view_target_with_blend(c, 0.0)


def vue_joueur():
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)


def capture(nom, extra=None):
    png = SORTIE / f"{nom}.png"
    ok = unreal.VCDialogueSousSysteme.obtenir(monde()).capture_ecran(str(png))
    seq = mes["sequences"].setdefault(etat["seq"] or "?", {})
    seq.setdefault("captures", []).append({"image": f"{nom}.jpg", "ok": bool(ok), "t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), **(extra or {})})


def libre(a, b):
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()], unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return True


def filme(m, cote=1.0, dist=380.0, haut=150.0, fov=45.0, avance=0.0, vise_z=95.0):
    """Caméra de côté sur le métier m (état du greffon), à `dist` cm, un peu en avant de lui ; du côté demandé si la vue est dégagée (rayon de
    la caméra à la cible et à 1,2 m de chaque côté de la caméra), sinon de l'autre, sinon plus près ou plus haut."""
    x, y, z = m["pos"]
    l = math.radians(m["lacet"])
    fx, fy = math.cos(l), math.sin(l)
    vise = unreal.Vector(x + fx * avance, y + fy * avance, z + vise_z)
    essais = [(c, d_, h) for d_, h in ((dist, haut), (dist * 0.7, haut), (dist, haut + 150)) for c in (cote, -cote)]
    for c, d_, h in essais:
        rx, ry = -fy * c, fx * c
        pos = unreal.Vector(x + rx * d_ + fx * (avance + 0.3 * d_), y + ry * d_ + fy * (avance + 0.3 * d_), z + h)
        près = unreal.Vector(x + rx * 40, y + ry * 40, z + 160)
        if libre(pos, vise) and libre(vise, pos) and libre(pos, près) and libre(près, pos):
            camera(pos, vise, fov)
            return c
    camera(pos, vise, fov)
    return None


def attend(ident, etape, maxi=60.0):  # noqa: E302
    t0 = time.time()
    while time.time() - t0 < maxi:
        m = un(ident)
        if m and m["etape"] == etape:
            return m
        yield 0.1
    log("attente trop longue :", ident, etape)


def choisit(genre, rang):
    l = [d for d in DONNEES if d["genre"] == genre]
    return l[min(rang, len(l) - 1)] if l else None


def dist_joueur(ident):
    m = un(ident)
    p = pion().get_actor_location()
    return math.hypot(m["pos"][0] - p.x, m["pos"][1] - p.y) if m else None


def croise(nom, ident, chemin, k, attente_etape):
    """Le joueur sur le trajet devant le métier (point k du trajet), puis il marche vers lui ; images, distance minimale, écarts et arrêts."""
    unreal.VCFouleSousSysteme.remise_a_zero_metiers(monde())
    k = k % len(chemin)
    x, y, z = chemin[k]
    x2, y2, _ = chemin[k - 3]
    yaw = math.degrees(math.atan2(y2 - y, x2 - x))            # face au métier qui arrive
    va(x, y, z + 100, yaw)
    yield 0.5
    seq = mes["sequences"].setdefault(etat["seq"], {})
    dmin, dobj, pris = 1e9, 1e9, 0
    t0 = time.time()
    etat["marche"] = None
    parti = False
    while time.time() - t0 < 18.0:
        m = un(ident)
        if not m:
            break
        dc = dist_joueur(ident)
        p = pion().get_actor_location()
        do = min([math.hypot(o[0] - p.x, o[1] - p.y) for o in (m.get("objets") or [])[:1]] or [1e9])
        dmin, dobj = min(dmin, dc), min(dobj, do)
        if not parti and dc < 900 and m["etape"] in attente_etape:
            etat["marche"] = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
            parti = True
        if etat["marche"] is not None and (dc < 150 or do < 95):
            etat["marche"] = None
        if pris < 4 and dc < 330 and time.time() - etat.get("dern_cap", 0) > 0.8:
            p = pion().get_actor_location()
            mx, my = (m["pos"][0] + p.x) / 2, (m["pos"][1] + p.y) / 2
            l = math.radians(yaw)
            camera(unreal.Vector(mx - math.sin(l) * 520, my + math.cos(l) * 520, m["pos"][2] + 190), unreal.Vector(mx, my, m["pos"][2] + 90), 55.0)
            yield 0.15
            capture(f"m7m_{nom}_croise_{pris}", {"dist_joueur": round(dc), "etape": m["etape"], "ecart": m["ecart"], "retenue": m["retenue"], "cause": m["cause"]})
            etat["dern_cap"] = time.time()
            pris += 1
        yield 0.1
    etat["marche"] = None
    m = un(ident) or {}
    seq["croisement"] = {"dist_min_cm": round(dmin), "dist_min_objet_cm": round(dobj), "dist_min_greffon_cm": m.get("dist_min_joueur"), "ecartes": m.get("ecartes"), "arrets": m.get("arrets")}
    log(nom, "croisement :", seq["croisement"])
    va(x + 3000, y, z + 2000, 0, True)                          # Le joueur loin
    yield 0.5


def seq_serveur():
    etat["seq"] = "serveur"
    d = choisit("serveur", int(ENV.get("VC_SERVEUR") or 0))
    if not d:
        return
    ident = d["id"]
    seq = mes["sequences"].setdefault("serveur", {})
    seq["acteur"] = d["acteur"]
    px, py, pz = d["porte"]
    va(px + 3000, py, pz + 2000, 0, True)
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=aller")
    m = yield from attend(ident, "aller", 45)
    if m:
        yield 1.0
        filme(un(ident), 1.0, 420, 170, 45, 60)
        yield 0.15
        capture("m7m_serveur_marche", {"etape": "aller"})
    m = yield from attend(ident, "sert", 60)
    if m:
        for i, t in enumerate((0.3, 1.0, 1.25, 1.6, 2.6)):
            while (un(ident) or {}).get("t", 9) < t and (un(ident) or {}).get("etape") == "sert":
                yield 0.03
            m = un(ident)
            filme(m, -1.0 if i % 2 else 1.0, 230, 165, 40, 35)
            yield 0.03
            capture(f"m7m_serveur_sert_{i}", {"t_etape": m["t"], "penche": m["penche"], "mains": m["mains"], "verres": m["verres"]})
    m = yield from attend(ident, "retour", 20)
    if m:
        yield 1.2
        filme(un(ident), 1.0, 420, 170, 45, 60)
        yield 0.15
        capture("m7m_serveur_retour")
    yield from attend(ident, "porte", 40)
    seq["service"] = {k: (un(ident) or {}).get(k) for k in ("faits", "verres", "table")}
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=aller")
    m = yield from attend(ident, "aller", 20)
    t = DONNEES[ident]["tables"][(m or {}).get("table", 0)]["chemin"]
    yield from croise("serveur", ident, t, int(len(t) * 0.75), ("aller", "retour"))


def seq_livreur():
    etat["seq"] = "livreur"
    d = choisit("livreur", int(ENV.get("VC_LIVREUR") or 0))
    if not d:
        return
    ident = d["id"]
    seq = mes["sequences"].setdefault("livreur", {})
    seq["acteur"] = d["acteur"]
    x, y, z = d["chemin"][0]
    va(x + 1500, y, z + 300, 0, True)
    t0 = time.time()
    while un(ident) is None and time.time() - t0 < 30:
        yield 0.5
    yield 3.0
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=charge")
    yield 1.6
    m = un(ident)
    filme(m, 1.0, 330, 160, 45, 40)
    yield 0.15
    capture("m7m_livreur_charge", {"etape": m["etape"]})
    m = yield from attend(ident, "pousse", 20)
    if m:
        yield 2.0
        filme(un(ident), 1.0, 380, 160, 45, 80)
        yield 0.15
        capture("m7m_livreur_pousse", {"inclinaison": un(ident)["inclinaison"]})
    m = yield from attend(ident, "livre", 60)
    if m:
        yield 1.6
        filme(un(ident), -1.0, 330, 170, 45, 60)
        yield 0.15
        capture("m7m_livreur_livre")
    m = yield from attend(ident, "tire", 30)
    if m:
        yield 2.0
        filme(un(ident), 1.0, 380, 160, 45, -60)
        yield 0.15
        capture("m7m_livreur_tire", {"inclinaison": un(ident)["inclinaison"]})
    yield from attend(ident, "charge", 60)
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=pousse")
    yield from croise("livreur", ident, d["chemin"], int(len(d["chemin"]) * 0.8), ("pousse",))


def seq_balayeur():
    etat["seq"] = "balayeur"
    d = choisit("balayeur", int(ENV.get("VC_BALAYEUR") or 0))
    if not d:
        return
    ident = d["id"]
    seq = mes["sequences"].setdefault("balayeur", {})
    seq["acteur"] = d["acteur"]
    x, y, z = d["boucle"][0]
    va(x + 1500, y, z + 300, 0, True)                         # Le joueur à 15 m : la cellule du balayeur se charge
    t0 = time.time()
    while un(ident) is None and time.time() - t0 < 30:
        yield 0.5
    m = un(ident)
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=coups")
    for i, t in enumerate((1.0, 1.5, 1.9, 2.6)):
        while (un(ident) or {}).get("t", 9) < t and (un(ident) or {}).get("etape") == "coups":
            yield 0.03
        m = un(ident)
        filme(m, 1.0 if i < 2 else -1.0, 320, 130, 50, 70, 60)
        yield 0.03
        capture(f"m7m_balayeur_balaie_{i}", {"coup": m["coup"], "mode": m["mode"], "penche": m["penche"]})
    m = yield from attend(ident, "pousse_chariot", 90)
    if m:
        yield 1.5
        filme(un(ident), 1.0, 380, 160, 45, 60)
        yield 0.15
        capture("m7m_balayeur_chariot")
    m = yield from attend(ident, "revient", 30)
    if m:
        yield 1.2
        filme(un(ident), -1.0, 380, 160, 45, 0)
        yield 0.15
        capture("m7m_balayeur_porte_balai")
    yield from attend(ident, "pousse_chariot", 90)
    # Le joueur sur la boucle, à 5 m devant le chariot
    m = un(ident)
    b = d["boucle"]
    k = min(range(len(b)), key=lambda i: math.hypot(b[i][0] - m["pos"][0], b[i][1] - m["pos"][1]))
    yield from croise("balayeur", ident, b, k + 24, ("pousse_chariot",))


def csv_lit(nom):
    fs = sorted(CSV_DIR.glob(f"*{nom}*.csv"), key=lambda p: p.stat().st_mtime)
    if not fs:
        return {"fichier": None}
    rows = list(csv.reader(open(fs[-1], encoding="utf-8", errors="ignore")))
    h = rows[0]
    res = {"fichier": fs[-1].name, "images": len(rows) - 1}
    for col in ("FrameTime", "GameThreadTime"):
        if col in h:
            i = h.index(col)
            v = sorted(float(r[i]) for r in rows[1:] if len(r) > i and re.match(r"^[0-9.]+$", r[i]))
            if v:
                res[col] = {"mediane": round(v[len(v) // 2], 2), "p95": round(v[int(len(v) * .95)], 2), "moyenne": round(sum(v) / len(v), 2)}
    return res


def segment(nom, actif):
    va(*BOURBON, 180.0)
    vue_joueur()
    cmd(f"vc.metiers {1 if actif else 0}")
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero_metiers(monde())
    fichier = f"m7m_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    yield MESURE
    cmd("CsvProfile STOP")
    e = etat_metiers()
    yield 4.0
    mes["temps_image"][nom] = {"actif": actif, "csv": csv_lit(fichier), "metiers": {k: e.get(k) for k in ("ticks", "ms_moyen", "ms_max", "charges")}}
    log("temps", nom, mes["temps_image"][nom])
    cmd("vc.metiers 1")


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    while pion() is None:
        yield 1.0
    yield 8.0
    va(*BOURBON, 180.0)
    yield 25.0
    try:
        import sys
        sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
        import ciel
        if ciel.lit_nuit(monde()) >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    e = etat_metiers()
    mes["depart"] = {k: e.get(k) for k in ("serveurs", "livreurs", "balayeurs", "charges")}
    log("métiers au départ :", mes["depart"])
    for nom, f in (("serveur", seq_serveur), ("livreur", seq_livreur), ("balayeur", seq_balayeur)):
        if nom in SEULEMENT:
            yield from f()
    etat["seq"] = None
    if "temps" in SEULEMENT:
        yield from segment("actif", True)
        yield from segment("fige", False)
        yield from segment("actif_2", True)
    e = etat_metiers()
    mes["fin"] = {k: e.get(k) for k in ("serveurs", "livreurs", "balayeurs", "charges", "ticks", "ms_moyen", "ms_max", "dist_min_joueur", "dist_min_qui")}
    mes["fin"]["etapes"] = {m["acteur"]: [m["etape"], m.get("faits")] for m in e.get("metiers", [])}
    etat["fin"] = True


def tick(dt):
    try:
        if monde() is not None and pion() is not None:
            if etat["marche"] is not None:
                pion().add_movement_input(etat["marche"], 0.6, False)
            if time.time() >= etat["releve"]:
                etat["releve"] = time.time() + 0.5
                e = etat_metiers()
                p = pion().get_actor_location()
                trace.append({"t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), "seq": etat["seq"], "joueur": [round(p.x), round(p.y), round(p.z)],
                              "metiers": [{k: m[k] for k in ("id", "genre", "etape", "pos", "lacet", "essieu", "inclinaison", "mode", "objets")} for m in e.get("metiers", [])]})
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
    (SORTIE / "m7m_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    (SORTIE / "m7m_trace.json").write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_m7m"):
            EAS.destroy_actor(a)
    log("terminé")
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_m7m")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
