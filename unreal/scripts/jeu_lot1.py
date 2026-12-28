"""Lot 1 des corrections (21/12), vérifié EN JEU (jeu dans l'éditeur, deux verrous) : grillage des portes-fenêtres du Napoléon, porte qui se
referme seule, vues lointaines de la cathédrale et de la berge après reconstruction des HLOD. Voir docs/UNREAL.md, « Portes ouvrables ».

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_lot1.py"

Déroulé :
  grillage  porte-fenêtre fermée par défaut (VC_BAIE, défaut porte_napoleon_0_74) : vue rapprochée de la rue, fermée ; le joueur dehors, F :
            ouverture ; vues de la rue et de la salle, vantaux ouverts (le grillage a tourné avec eux).
  refermer  le joueur reste dans l'embrasure au-delà du délai tiré (vc.porte.refermer 20 s + 0 à 10 s) : la porte doit rester ouverte ; elle
            s'éloigne de 3 m sur le trottoir : la porte doit se refermer seule, doucement (captures pendant et après). Les autres baies (cathédrale,
            portes ouvertes par défaut) ne doivent pas avoir bougé.
  loin      vues lointaines (pion à plus d'un kilomètre : cathédrale et berge hors de la distance de chargement, donc en HLOD).
Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures/lot1) : captures PNG (converties en JPEG par planche_lot1.py), lot1_mesures.json,
lot1_trace.json. VC_PREMIER : attente des shaders (60 s).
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
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "lot1")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
BAIE = ENV.get("VC_BAIE") or "porte_napoleon_0_74"
SEULEMENT = ENV.get("VC_SEULEMENT") or ""                 # "loin" : seulement les vues lointaines ; "portes" : sans elles (mesures du fichier existant gardées)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
OBJETS = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]
CATHEDRALE = unreal.Vector(485.0, 20786.0, 80.0)      # milieu du portail (Data/portes.json)
BERGE = unreal.Vector(465.0, 38296.0, 440.0)          # rambarde de la berge dans l'axe du square
SORTIE.mkdir(parents=True, exist_ok=True)
VC = unreal.VCInteractionSousSysteme

E = {"phase": "debut", "t": time.time(), "caps": [], "trace": [], "mes": {}, "gen": None, "attente": 0.0, "n_err": 0}


def log(*a):
    unreal.log_warning("[jeu_lot1] " + " ".join(str(x) for x in a))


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
    except Exception:
        return {}


def portes():
    return json.loads(appel("portes"))


def baie(nom):
    for b in portes():
        if b["baie"] == nom:
            return b
    return None


def console(cmd):
    unreal.SystemLibrary.execute_console_command(monde(), cmd)


def rayon(a, b, ign=()):
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), a, b, OBJETS, True, list(ign), unreal.DrawDebugTrace.NONE, True)
    if r is None:
        return None
    t = r.to_tuple()
    if not t[0]:
        return None
    return {"z": round(t[4].z, 1), "acteur": t[9].get_actor_label() if t[9] else None}


def vec(l):
    return unreal.Vector(l[0], l[1], l[2])


def capture(nom):
    n = f"l1_{nom}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    E["caps"].append(n)


def cliche(nom, avant=2.0, apres=2.0):
    """Capture prise après `avant` s (rendu de la vue posée) ; on attend encore `apres` s avant de changer de vue (la capture est différée)."""
    yield avant
    capture(nom)
    yield apres


def vue(pos, cible, fov=60.0):
    cam = E["cam"]
    cam.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)
    cam.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(cam, 0.0)


def place(pos, cap):
    p = pion()
    p.set_actor_location_and_rotation(pos, unreal.Rotator(0, 0, cap), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, cap))


def tj():
    return unreal.GameplayStatics.get_time_seconds(monde())


def etat_baies():
    return {b["baie"]: {"vise": b["vise"], "defaut": b.get("defaut"), "refermer": round(b.get("refermer", -1), 2), "gene": b.get("gene"),
                        "p": [round(v["p"], 3) for v in b["vantaux"]], "lacets": [round(v.get("lacet") or 0, 1) for v in b["vantaux"]]}
            for b in portes()}


def trace(quoi):
    b = etat_baies().get(BAIE, {})
    s = lit_etat()
    l = {"quoi": quoi, "t": round(tj(), 2), "capsule": s.get("capsule"), "baie": b}
    E["trace"].append(l)
    return l


def vue_libre(c, ext, signe, cible, lat_pref=(140.0, -140.0, 60.0, -60.0)):
    """Caméra du côté signe (+1 dehors, -1 dedans) de la baie, un peu de biais : la plus lointaine d'où l'on voit la baie sans obstacle."""
    lat = unreal.Vector(-ext.y, ext.x, 0)
    for d in (430.0, 350.0, 280.0, 220.0, 160.0):
        for l in lat_pref:
            pos = c + ext * (signe * d) + unreal.Vector(0, 0, 165) + lat * (signe * l)
            r = rayon(pos, cible, [pion()])
            if r is None or (r["acteur"] or "").startswith("Porte_"):
                return pos
    return c + ext * (signe * 160.0) + unreal.Vector(0, 0, 165)


def attendre_sol(q, maxi=40.0):
    t0 = time.time()
    while time.time() - t0 < maxi:
        r = rayon(q + unreal.Vector(0, 0, 300), q - unreal.Vector(0, 0, 300), [pion()])
        if r and r["z"] is not None and r["z"] > q.z - 250:
            return r
        yield 0.5
    return None


def scenario():
    mes = E["mes"]
    if SEULEMENT == "loin":
        f = SORTIE / "lot1_mesures.json"
        if f.exists():
            mes.update(json.loads(f.read_text(encoding="utf-8")))
        yield from vues_loin(mes)
        return
    console("vc.porte.refermer 20")
    console("vc.porte.refermer.alea 10")
    avant = etat_baies()
    mes["baies_au_depart"] = avant
    b = baie(BAIE)
    c = vec(b["centre"])
    appel("porte", BAIE, False, True)
    place(c + unreal.Vector(0, 0, 400), 0.0)
    yield from attendre_sol(c + unreal.Vector(0, 0, 20))
    yield 6.0
    b = baie(BAIE)
    v0 = b["vantaux"][0]
    pe, pi = vec(v0["poignee_ext"]), vec(v0["poignee_int"])
    ext = unreal.Vector(pe.x - pi.x, pe.y - pi.y, 0.0)
    ext = ext * (1.0 / max(ext.length(), 1e-3))
    lat = unreal.Vector(-ext.y, ext.x, 0.0)
    cap_dedans = math.degrees(math.atan2(-ext.y, -ext.x))
    # ---------------- grillage, fermée : le joueur hors du cadre
    place(c + ext * 500.0 + lat * 600.0 + unreal.Vector(0, 0, 100), cap_dedans)
    yield 2.0
    vue(c + ext * 230.0 + lat * 70.0 + unreal.Vector(0, 0, 150), c + unreal.Vector(0, 0, 150), 55.0)
    yield from cliche("1_grillage_fermee")
    vue(c + ext * 70.0 + lat * 25.0 + unreal.Vector(0, 0, 140), c + unreal.Vector(0, 0, 140), 50.0)
    yield from cliche("2_grillage_fermee_pres")
    # ---------------- ouverture par le joueur
    place(c + ext * 72.0 + unreal.Vector(0, 0, 100), cap_dedans)
    yield 2.5
    vue(c + ext * 330.0 + lat * 140.0 + unreal.Vector(0, 0, 175), c + unreal.Vector(0, 0, 130), 60.0)
    appel("agir")
    t_ouvre = tj()
    while tj() - t_ouvre < 3.0:
        trace("ouverture")
        yield 0.0
    l = trace("ouverte")
    mes["ouverte"] = l["baie"]
    mes["delai_tire_s"] = l["baie"].get("refermer")
    # Le joueur s'écarte (hors du délai : l'embrasure n'est pas encore occupée), vues des vantaux ouverts et de leur grillage
    place(c + ext * 420.0 + lat * 380.0 + unreal.Vector(0, 0, 100), 0.0)
    vue(c + ext * 140.0 + lat * 75.0 + unreal.Vector(0, 0, 150), c - ext * 30.0 - lat * 40.0 + unreal.Vector(0, 0, 135), 55.0)
    yield from cliche("3_ouverte_rue", 1.5, 1.5)
    cible = c - ext * 30.0 + unreal.Vector(0, 0, 140)
    vue(vue_libre(c, ext, -1.0, cible, (-150.0, 150.0, -80.0, 80.0)), cible, 60.0)
    yield from cliche("4_ouverte_salle", 1.5, 1.5)
    # ---------------- le joueur dans l'embrasure au-delà du délai
    place(c + ext * 10.0 + unreal.Vector(0, 0, 100), cap_dedans)
    yield 1.0
    t_emb = tj()
    gene = []
    while tj() - t_ouvre < 36.0:
        l = trace("embrasure")
        gene.append(l["baie"].get("gene"))
        yield 0.5
    b_emb = etat_baies()[BAIE]
    mes["dans_embrasure"] = {"duree_s": round(tj() - t_ouvre, 1), "vise": b_emb["vise"], "p": b_emb["p"], "refermer": b_emb["refermer"],
                             "gene_toujours": all(gene)}
    vue(c + ext * 330.0 + lat * 140.0 + unreal.Vector(0, 0, 175), c + unreal.Vector(0, 0, 130), 60.0)
    yield from cliche("5_embrasure_ouverte_36s", 1.0, 1.0)
    # ---------------- elle s'éloigne : la porte se referme seule
    place(c + ext * 280.0 - lat * 420.0 + unreal.Vector(0, 0, 100), 0.0)        # de l'autre côté de la caméra : elle ne masque pas la baie
    t_part = tj()
    t_debut, t_fin = None, None
    caps = 0
    while tj() - t_part < 8.0:
        l = trace("eloignee")
        p = l["baie"].get("p") or [1, 1]
        if t_debut is None and max(p) < 0.999:
            t_debut = tj()
        if t_debut is not None and caps == 0 and max(p) < 0.6:
            capture("6_se_referme")
            caps = 1
        if t_fin is None and max(p) <= 0.0:
            t_fin = tj()
        yield 0.0
    yield from cliche("7_refermee_seule", 1.0, 1.0)
    b_fin = etat_baies()[BAIE]
    mes["refermee_seule"] = {"apres_depart_s": round(t_debut - t_part, 2) if t_debut else None,
                             "duree_fermeture_s": round(t_fin - t_debut, 2) if t_debut and t_fin else None,
                             "depuis_ouverture_s": round(t_debut - t_ouvre, 1) if t_debut else None, "p": b_fin["p"], "lacets": b_fin["lacets"],
                             "rayon_milieu": rayon(c + unreal.Vector(0, 0, 100) + lat * 30.0 + ext * 120.0,
                                                   c + unreal.Vector(0, 0, 100) + lat * 30.0 - ext * 120.0, [pion()])}
    apres = etat_baies()
    mes["autres_baies_inchangees"] = {k: (v["vise"], avant[k]["vise"], v["p"]) for k, v in apres.items() if k != BAIE}
    mes["autres_baies_ok"] = all(v["vise"] == avant[k]["vise"] and v["refermer"] < 0 for k, v in apres.items() if k != BAIE)
    log("refermer :", json.dumps({k: mes[k] for k in ("delai_tire_s", "dans_embrasure", "refermee_seule", "autres_baies_ok")}))
    # cathédrale fermée puis rouverte par script : ouverte par défaut, jamais refermée seule
    appel("porte", "porte_cathedrale", False, True)
    appel("porte", "porte_cathedrale", True, True)
    mes["cathedrale_rouverte"] = etat_baies()["porte_cathedrale"]
    if SEULEMENT == "portes":
        f = SORTIE / "lot1_mesures.json"
        if f.exists() and "loin" in json.loads(f.read_text(encoding="utf-8")):
            mes["loin"] = json.loads(f.read_text(encoding="utf-8"))["loin"]
        return
    yield from vues_loin(mes)


def vues_loin(mes):
    """Vues lointaines (HLOD) : le pion vole 8 m derrière la caméra, à plus de 900 m de la cathédrale."""
    for nom, pos_pion, cam, cible, fov in (
            ("8_loin_fleuve", unreal.Vector(465.0, 160000.0, 3000.0), unreal.Vector(-9000.0, 118000.0, 9000.0), CATHEDRALE + unreal.Vector(0, 6000, 1500), 32.0),
            ("9_loin_haut", unreal.Vector(-120000.0, -60000.0, 3000.0), unreal.Vector(-70000.0, 95000.0, 26000.0), (CATHEDRALE + BERGE) * 0.5, 34.0),
            ("10_loin_rue", unreal.Vector(465.0, -110000.0, 3000.0), unreal.Vector(6000.0, -95000.0, 14000.0), CATHEDRALE + unreal.Vector(0, 9000, 0), 22.0)):
        dirc = unreal.Vector(cam.x - cible.x, cam.y - cible.y, 0.0)
        pos_pion = cam + dirc * (800.0 / max(dirc.length(), 1.0))   # le pion vole 8 m derrière la caméra : elle reste dans la zone chargée
        place(pos_pion, 0.0)
        mv = pion().get_component_by_class(unreal.CharacterMovementComponent)
        if mv:
            mv.set_movement_mode(unreal.MovementMode.MOVE_FLYING)
        yield 12.0
        vue(cam, cible, fov)
        yield 4.0
        d = math.hypot(pos_pion.x - CATHEDRALE.x, pos_pion.y - CATHEDRALE.y) / 100.0
        mes.setdefault("loin", {})[nom] = {"pion_a_m_de_la_cathedrale": round(d), "camera_a_m": round(math.hypot(cam.x - CATHEDRALE.x, cam.y - CATHEDRALE.y) / 100.0)}
        yield from cliche(nom, 0.5, 2.0)
    return


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        E["n_err"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if E["n_err"] >= 3:
            E["phase"] = "fin"


def tick_interne():
    now = time.time()
    ph = E["phase"]
    if ph == "debut":
        cam = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(465.0, 27000.0, 300.0), unreal.Rotator(0, 0, 0))
        cam.tags = ["VC_l1"]
        try:
            cam.set_editor_property("is_spatially_loaded", False)     # toujours chargée en jeu, où que soit le pion (vues lointaines)
        except Exception as e:
            log("caméra :", str(e)[:80])
        LES.editor_set_game_view(True)
        E.update(phase="shaders", t=now)
    elif ph == "shaders":
        if now - E["t"] > PREMIER:
            LES.editor_request_begin_play()
            E.update(phase="jeu", t=now)
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - E["t"] > 20:
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_l1"):
                    E["cam"] = a
            E.update(phase="scenario", t=now, gen=scenario(), attente=0.0)
    elif ph == "scenario":
        if now < E["attente"]:
            return
        try:
            w = next(E["gen"])
            E["attente"] = now + (w or 0.0)
        except StopIteration:
            E.update(phase="ecriture", t=now)
    elif ph == "ecriture":
        if now - E["t"] > 6:
            E["phase"] = "fin"
    elif ph == "fin":
        for n in E["caps"]:
            f = SHOTS / n
            if f.exists():
                shutil.move(str(f), str(SORTIE / n))
            else:
                log("capture absente", n)
        (SORTIE / "lot1_trace.json").write_text(json.dumps(E["trace"]), encoding="utf-8")
        (SORTIE / "lot1_mesures.json").write_text(json.dumps(E["mes"], indent=1, ensure_ascii=False), encoding="utf-8")
        log("mesures :", json.dumps(E["mes"])[:3000])
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
