"""Chantier M6 : interactions du joueur (s'asseoir sur un banc, se relever, s'accouder à la rambarde de la berge) vérifiées EN JEU (jeu dans
l'éditeur, deux verrous) ; voir docs/UNREAL.md, « Interactions du joueur (chantier M6) ».

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_m6.py"

Prises (une par vue, caméra fixe de face puis de profil) :
  banc      le joueur est posé à 3 m du point de départ d'un banc libre du square Jackson (le plus proche du centre, VC_BANC : indice imposé),
            l'interaction est lancée comme par la touche F (`VCInteractionSousSysteme.viser`) : approche, demi-tour, s'asseoir ; assise 3 s, puis
            F (`agir`) : se relever.
  rambarde  même chose à la rambarde de la berge la plus proche de l'axe du square ; accoudée 3 s, puis F : se redresser.
Une image toutes les VC_PAS s (0,5) ; trace de l'état du greffon (`etat`) à chaque image : m6_trace.json ; recensement des points (libres,
occupés, encombrés) : m6_points.json ; mesures : m6_mesures.json. Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures/m6_interactions).
VC_PRISES (défaut banc_face,banc_profil,rambarde_face,rambarde_profil), VC_PREMIER (60 s de shaders). Planche : `python unreal/scripts/planche_m6.py`.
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
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m6_interactions")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
PAS = float(ENV.get("VC_PAS") or 0.5)
PLANCHER = ENV.get("VC_PLANCHER", "0") == "1"         # plancher d'essai sous la promenade (inutile depuis le 21/12 : faces de la berge retournées, voir alentours.riverfront)
PRISES = [x for x in (ENV.get("VC_PRISES") or "banc_face,banc_profil,rambarde_face,rambarde_profil").split(",") if x]
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
OBJETS = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]
JACKSON = unreal.Vector(465.0, 27286.0, 20.0)       # place_jackson de lieux.json
BERGE = unreal.Vector(465.0, 38296.0, 440.0)
SORTIE.mkdir(parents=True, exist_ok=True)
VC = unreal.VCInteractionSousSysteme

etat = {"candidats": {}, "sans_sol": [], "phase": "debut", "t": time.time(), "n": 0, "i": 0, "trace": [], "caps": [], "cam": None, "info": {}, "points": {}}


def log(*a):
    unreal.log_warning("[jeu_m6] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def appel(nom, *args):
    return getattr(VC, nom)(monde(), *args)


def lit_etat():
    try:
        return json.loads(appel("etat"))
    except Exception as ex:
        log("etat illisible", ex)
        return {}


def regle(p, nom, v):
    snake = "".join("_" + c.lower() if c.isupper() else c for c in nom).lstrip("_")
    for n in (nom, snake):
        try:
            p.set_editor_property(n, v)
            return True
        except Exception:
            pass
    return False


def libre(a, b, ign):
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), a, b, OBJETS, True, ign, unreal.DrawDebugTrace.NONE, True)
    return not (r[0] if isinstance(r, tuple) else (r is not None))


def vec(l):
    return unreal.Vector(l[0], l[1], l[2])


def choisit(genre):
    """Point le plus proche du square (banc) ou de son axe sur la berge (rambarde) que le greffon juge utilisable."""
    centre, rayon = (JACKSON, 6000.0) if genre == "banc" else (BERGE, 8000.0)
    pts = json.loads(appel("points", genre, centre, rayon))
    raisons = {}
    for p in pts:
        k = "ok" if p["ok"] else p["raison"].split(" (")[0]
        raisons[k] = raisons.get(k, 0) + 1
    etat["points"][genre] = {"recenses": len(pts), "raisons": raisons, "exemples_refus": [p for p in pts if not p["ok"]][:12]}
    log(genre, ":", len(pts), "points, raisons :", raisons)
    ok = [p for p in pts if p["ok"]]
    force = ENV.get("VC_BANC" if genre == "banc" else "VC_RAMBARDE")
    if force:
        ok = [p for p in pts if p["i"] == int(force)] or ok
    if not ok:
        raise RuntimeError("aucun point utilisable : " + genre)
    ok.sort(key=lambda p: p["dist"])
    etat["candidats"][genre] = ok[1:]
    return ok[0]


def camera(pt, vue, ign):
    """Caméra fixe : de face (devant le siège ou la place, un peu de côté) ou de profil ; la première place d'où l'on voit le bassin, la tête
    et les pieds sans obstacle."""
    lac = math.radians(pt["lacet"])
    f = unreal.Vector(math.cos(lac), math.sin(lac), 0.0)
    r = unreal.Vector(-math.sin(lac), math.cos(lac), 0.0)
    base = vec(pt["bassin"] if pt["genre"] != "rambarde" else pt["depart"])
    if pt["genre"] == "rambarde":
        base = vec(pt["depart"]) + unreal.Vector(0, 0, 0)
        f = f * -1.0                                     # « de face » à la rambarde : depuis la promenade, derrière elle, de trois quarts
    z0 = pt["pos"][2]
    cibles = [unreal.Vector(base.x, base.y, z0 + h) for h in (10.0, 60.0, 100.0, 150.0)]
    if vue == "face":
        essais = [(d, a) for d in (420.0, 360.0, 500.0, 300.0) for a in (20.0, -20.0, 30.0, -30.0, 10.0, -10.0, 40.0, -40.0)]
    else:
        essais = [(d, a) for d in (400.0, 340.0, 480.0, 280.0) for a in (90.0, -90.0, 75.0, -75.0, 105.0, -105.0, 60.0, -60.0)]
    meilleur = None
    for d, a in essais:
        th = math.radians(a)
        dirc = f * math.cos(th) + r * math.sin(th)
        pos = unreal.Vector(base.x, base.y, z0 + 125.0) + dirc * d
        vus = sum(1 for q in cibles if libre(pos, q, ign) and libre(q, pos, ign))
        if vus == len(cibles):
            return pos, unreal.Vector(base.x, base.y, z0 + 80.0), (d, a)
        if meilleur is None or vus > meilleur[0]:
            meilleur = (vus, pos, d, a)
    log("pas de place entièrement dégagée pour la caméra", vue, meilleur[0])
    return meilleur[1], unreal.Vector(base.x, base.y, z0 + 80.0), (meilleur[2], meilleur[3])


def capture(nom):
    n = f"m6_{nom}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat["caps"].append(n)


def suite(phase):
    etat.update(phase=phase, t=time.time())


def tick(dt):
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
    if w and os.environ.get("VC_PERSO") and not etat.get("perso_regle"):   # héros masculin (réglage « Personnage », VCReglages actif)
        etat["perso_regle"] = True
        unreal.SystemLibrary.execute_console_command(w, "vc.personnage " + os.environ["VC_PERSO"])
    try:
        tick_interne()
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def debut_prise():
    e = etat
    nom = PRISES[e["i"]]
    genre, vue = nom.split("_")
    p = pion()
    acteur = e["info"].get("acteur")
    ign = [p] + ([acteur] if acteur else [])
    if genre not in e["info"]:
        e["info"][genre] = choisit(genre)
    pt = e["info"][genre]
    lac = math.radians(pt["lacet_depart"] if genre == "banc" else pt["lacet"])
    dep = vec(pt["depart"])
    # 3 m avant le départ, dans l'axe de la marche d'arrivée (banc : elle vient de face au siège ; rambarde : de la promenade)
    if genre == "banc":
        f = unreal.Vector(math.cos(math.radians(pt["lacet"])), math.sin(math.radians(pt["lacet"])), 0.0)
        pos = dep + f * 260.0
        cap = pt["lacet"] + 180.0
    else:
        f = unreal.Vector(math.cos(lac), math.sin(lac), 0.0)
        pos = dep - f * 260.0
        cap = pt["lacet"]
    p.set_actor_location_and_rotation(unreal.Vector(pos.x, pos.y, pt["pos"][2] + 100.0), unreal.Rotator(0, 0, cap), False, True)
    e["pose"] = (unreal.Vector(pos.x, pos.y, pt["pos"][2]), unreal.Rotator(0, 0, cap), time.time())
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, -8, cap))
    for k in ("bCourse", "bLent", "bSprint"):
        regle(p, k, False)
    cpos, cib, choix = camera(pt, vue, ign)
    cam = e["cam"]
    cam.set_actor_location_and_rotation(cpos, unreal.MathLibrary.find_look_at_rotation(cpos, cib), False, True)
    cam.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", 50.0)
    pc.set_view_target_with_blend(cam, 0.0)
    e.update(t0=None, lance=False, agi=False, t_etat=None, etat_prec=None, k=set(), fin=None, prise=nom, genre=genre)
    log("prise", nom, "point", pt["i"], json.dumps(pt)[:400], "caméra", choix)


def tick_interne():
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(465.0, 27000.0, 300.0), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_m6"]
        if PLANCHER:
            # plancher d'essai invisible sous la promenade de la berge (6 m x 3,3 m, dessus à 4,40 m), devant la rambarde la plus proche de l'axe
            # du square : en jeu, la promenade s'affiche mais n'arrête pas le joueur (constaté le 21/12 sur les 54 places de la berge) ; posé
            # dans le monde de l'éditeur, jamais enregistré (l'éditeur quitte sans sauver)
            pl = EAS.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(92.0, 38195.0, 430.0), unreal.Rotator(0, 0, 0))
            pl.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
            pl.set_actor_scale3d(unreal.Vector(6.0, 3.3, 0.2))
            pl.set_actor_hidden_in_game(True)
            pl.tags = ["VC_m6"]
        LES.editor_set_game_view(True)
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            p = pion()
            p.set_actor_location_and_rotation(unreal.Vector(465.0, 27900.0, 120.0), unreal.Rotator(0, 0, -90.0), False, True)
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_m6"):
                    e["cam"] = a
            for cac in p.get_components_by_class(unreal.ChildActorComponent):
                a = cac.get_editor_property("child_actor")
                if a:
                    e["info"]["acteur"] = a
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            e["debut"] = True
            suite("prise")
    elif ph == "prise":
        if e.get("debut"):
            e["debut"] = False
            debut_prise()
            return
        if e.get("pose"):
            # la case du décor (berge : 380 m du square) se charge après la téléportation : la tenir en l'air tant que le sol n'est pas là
            q, rot, t_pose = e["pose"]
            r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), q + unreal.Vector(0, 0, 150), q - unreal.Vector(0, 0, 150), OBJETS, True,
                                                                   [pion()], unreal.DrawDebugTrace.NONE, True)
            if not (r[0] if isinstance(r, tuple) else r is not None) and time.time() - t_pose > 10 and e["candidats"].get(e["genre"]):
                # pas de sol solide sous ce point (vu sur la berge : la promenade s'affiche, le joueur passe au travers) : point suivant
                g = e["genre"]
                e["sans_sol"].append(e["info"][g]["i"])
                log("pas de sol sous le point", e["info"][g]["i"], ": essai du suivant")
                e["info"][g] = e["candidats"][g].pop(0)
                e["debut"] = True
                return
            if (r[0] if isinstance(r, tuple) else r is not None) or time.time() - t_pose > 30:
                e["pose"] = None
                log("sol trouvé après", round(time.time() - t_pose, 1), "s")
            pion().set_actor_location_and_rotation(q + unreal.Vector(0, 0, 100), rot, False, True)
            return
        tj = unreal.GameplayStatics.get_time_seconds(monde())
        if e.get("tj_prec") == tj:
            return
        e["tj_prec"] = tj
        if e["t0"] is None:
            e["t0"] = tj
        t = tj - e["t0"]
        if t >= 1.5 and not e["lance"]:
            e["lance"] = True
            ok = appel("viser", e["info"][e["genre"]]["i"])
            log("viser :", ok)
            if not ok:
                e["fin"] = t
        s = lit_etat()
        st = s.get("etat")
        if st != e["etat_prec"]:
            e["etat_prec"], e["t_etat"] = st, t
            log(e["prise"], round(t, 2), "->", st, s.get("mot"))
        l = {"prise": e["prise"], "t": round(t, 3), "fps": round(1.0 / max(dt_prec(tj), 1e-3), 1)}
        l.update({k: s.get(k) for k in ("etat", "t_anim", "alpha", "acc_alpha", "off_z", "penche", "signe_penche", "mesure_bras", "bassin", "bassin_vise",
                                         "capsule", "lacet", "lacet_cible", "ecart_depart", "ecart_lacet", "mode", "main_g", "main_d", "coude_g",
                                         "coude_d", "lisse", "tete", "rapport_jambes", "invite")})
        e["trace"].append(l)
        if e["lance"] and t >= 1.5:
            k = int((t - 1.5) / PAS)
            if k not in e["k"] and (e["fin"] is None or t - e["fin"] < 1.0):
                e["k"].add(k)
                capture(f"{e['prise']}_{len(e['k']) - 1:02d}")
        attente = 3.0
        if not e["agi"] and st in ("assise", "accoudee") and t - e["t_etat"] >= attente:
            e["agi"] = True
            appel("agir")
            log("agir (F)")
        if e["lance"] and e["fin"] is None and ((e["agi"] and st == "libre") or t > 45.0):
            e["fin"] = t
        if e["fin"] is not None and t - e["fin"] >= 1.0:
            e["i"] += 1
            if e["i"] >= len(PRISES):
                suite("ecriture")
            else:
                e["debut"] = True
    elif ph == "ecriture":
        if now - e["t"] > 6:
            suite("fin")
    elif ph == "fin":
        for n in e["caps"]:
            f = SHOTS / n
            if f.exists():
                shutil.move(str(f), str(SORTIE / n))
            else:
                log("capture absente", n)
        (SORTIE / "m6_trace.json").write_text(json.dumps(e["trace"]), encoding="utf-8")
        (SORTIE / "m6_points.json").write_text(json.dumps({"points": e["points"], "sans_sol": e["sans_sol"], "choisis": {g: e["info"].get(g) for g in ("banc", "rambarde")}},
                                                          indent=1, ensure_ascii=False), encoding="utf-8")
        mes = mesures(e["trace"])
        (SORTIE / "m6_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
        log("mesures :", json.dumps(mes)[:3000])
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def dt_prec(tj):
    a = etat.get("tj_avant")
    etat["tj_avant"] = tj
    return (tj - a) if a is not None else 1.0


def mesures(tr):
    res = {}
    for nom in PRISES:
        w = [l for l in tr if l["prise"] == nom]
        if not w:
            continue
        r = {"images_par_s_mediane": sorted(l["fps"] for l in w)[len(w) // 2], "etats": []}
        for l in w:
            if not r["etats"] or r["etats"][-1][0] != l["etat"]:
                r["etats"].append([l["etat"], l["t"]])
        assis = [l for l in w if l["etat"] == "assise" and l.get("bassin") and l.get("bassin_vise")]
        if assis:
            dz = [l["bassin"][2] - l["bassin_vise"][2] for l in assis]
            dxy = [math.hypot(l["bassin"][0] - l["bassin_vise"][0], l["bassin"][1] - l["bassin_vise"][1]) for l in assis]
            r["assise"] = {"bassin_au_dessus_assise_cm": [round(min(dz), 1), round(max(dz), 1)], "bassin_ecart_xy_cm": [round(min(dxy), 1), round(max(dxy), 1)],
                           "off_z_cm": round(assis[-1]["off_z"], 1), "lacet_ecart_deg": round(abs(((assis[-1]["lacet"] - assis[-1]["lacet_cible"]) + 540) % 360 - 180), 1)}
        e0 = [l for l in w if l["etat"] == "entree"]
        if e0:
            r["recalage_depart"] = {"cm": round(e0[0].get("ecart_depart") or 0, 1), "deg": round(e0[0].get("ecart_lacet") or 0, 1)}
        # sauts de la capsule d'une image à l'autre (téléportation de la mise en place exclue)
        cz = [(l["t"], l["capsule"]) for l in w if l.get("capsule") and l["t"] > 1.6]
        if len(cz) > 2:
            r["capsule_saut_max_cm_par_image"] = round(max(math.dist(a[1], b[1]) for a, b in zip(cz, cz[1:])), 1)
        acc = [l for l in w if l["etat"] == "accoudee"]
        if acc:
            l = acc[-1]
            r["accoudee"] = {"penche_deg": round(l["penche"], 1), "signe": l["signe_penche"], "bras_ecart_cm": round(l["mesure_bras"], 1),
                             "coude_au_dessus_lisse_cm": [round(l["coude_g"][2] - l["lisse"][2], 1), round(l["coude_d"][2] - l["lisse"][2], 1)],
                             "main_au_dessus_lisse_cm": [round(l["main_g"][2] - l["lisse"][2], 1), round(l["main_d"][2] - l["lisse"][2], 1)]}
        res[nom] = r
    return res


handle = unreal.register_slate_post_tick_callback(tick)
