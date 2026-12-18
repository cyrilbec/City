"""Jeu dans l'éditeur (PIE) : captures de la mule d'une calèche, de jour, de près et en marche (voir docs/UNREAL.md, « Mule »).

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_mule.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)
Variables : VC_EXPORT, VC_SORTIE (défaut <export>/captures), VC_PREMIER (s avant le jeu, défaut 45), VC_ATTENTE (s avant chaque capture, défaut 3),
VC_PREFIXE (défaut « mule »), VC_PRISES (liste de prises, voir PRISES), VC_NUIT=1 (ajoute une prise de nuit).
Principe : la calèche la plus proche d'un point de départ est suivie par une caméra temporaire (le promeneur, invisible, reste à 40 m pour ne pas la
faire arrêter). Prises « figées » : la vitesse de la calèche est mise à zéro et `Dist` réglé à un point du cycle (la phase de la foulée est Dist / 150 cm),
ce qui montre les pattes à quatre moments d'un cycle ; prises « réelles » : la calèche roule à sa vitesse, deux images à 0,35 s d'écart.
Écrit <sortie>/<préfixe>_<prise>.png, <préfixe>_mesures.json et <préfixe>_journal.txt.
"""
import json
import math
import os
import re
import shutil
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 3)
PREFIXE = ENV.get("VC_PREFIXE") or "mule"
FOULEE = 150.0
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# prise : (nom, mode, phase du cycle [mode figé], (avant, droite, haut) de la caméra en cm par rapport au corps de la calèche, (avant, droite, haut) du point visé, champ horizontal)
# l'avant de la mule est à +355 cm du corps de la calèche ; le milieu de son corps à +385 cm, 105 cm de haut
PRISES = {
    "cote_0": ("figee", 0.00, (385, 380, 250), (385, 0, 95), 42),
    "cote_25": ("figee", 0.25, (385, 380, 250), (385, 0, 95), 42),
    "cote_50": ("figee", 0.50, (385, 380, 250), (385, 0, 95), 42),
    "cote_75": ("figee", 0.75, (385, 380, 250), (385, 0, 95), 42),
    "pres_trois_quarts": ("figee", 0.10, (560, 230, 190), (390, 0, 105), 50),
    "pres_poil": ("figee", 0.30, (420, 230, 170), (400, 0, 120), 34),
    "pres_tete": ("figee", 0.30, (500, 150, 200), (470, 0, 160), 36),
    "pres_pattes": ("figee", 0.55, (400, 300, 160), (400, 0, 40), 36),
    "pres_face": ("figee", 0.30, (720, 60, 190), (480, 0, 170), 34),
    "pres_pattes_av": ("figee", 0.10, (520, 150, 60), (415, 0, 35), 40),
    "pres_pattes_ar": ("figee", 0.10, (230, 180, 70), (285, 0, 40), 40),
    "nuit_cote": ("figee", 0.25, (385, 380, 250), (385, 0, 95), 42),
    "marche_a": ("reelle", 0.0, (385, 380, 250), (385, 0, 95), 42),
    "marche_b": ("reelle", 0.0, (385, 380, 250), (385, 0, 95), 42),
}
for _k in range(10):                                     # série de gros plans de la tête, une image toutes les 0,5 s : les oreilles bougent
    PRISES[f"oreilles_{_k}"] = ("figee", 0.30, (560, 140, 215), (480, 0, 180), 30)
DZ = {"pattes_dz0": 0.0, "pattes_dz3": 3.0, "pattes_dz5": 5.0, "pattes_dz7": 7.0}       # hauteur ajoutée à la mule (cm) : cherche à quelle hauteur les sabots sont posés
for _n in DZ:
    PRISES[_n] = ("figee", 0.10, (520, 150, 40), (415, 0, 15), 40)
ATTENTES = {f"oreilles_{_k}": 0.5 for _k in range(10)}
ORDRE = [p for p in (ENV.get("VC_PRISES") or "cote_0,cote_25,cote_50,cote_75,pres_trois_quarts,pres_poil,pres_tete,pres_face,pres_pattes,pres_pattes_av,pres_pattes_ar,oreilles_0,oreilles_1,oreilles_2,oreilles_3,oreilles_4,oreilles_5,oreilles_6,oreilles_7,marche_a,marche_b,nuit_cote").split(",") if p]
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0, "mesures": {}}


def log(*a):
    ligne = "[jeu_mule] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"{PREFIXE}_journal.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def corps(a):
    return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")


def caleches():
    cls = unreal.load_asset("/Game/Foule/BP_Voiture").generated_class()
    return [a for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), cls) if re.match(r"^Caleche_\d+$", a.get_actor_label())]


def repere(c):
    """(origine du corps, avant, droite) de la calèche, à plat."""
    f, r = c.get_forward_vector(), c.get_right_vector()
    nf, nr = math.hypot(f.x, f.y) or 1.0, math.hypot(r.x, r.y) or 1.0
    return c.get_world_location(), unreal.Vector(f.x / nf, f.y / nf, 0), unreal.Vector(r.x / nr, r.y / nr, 0)


def sabots(a):
    """Hauteur du sol sous chacun des quatre sabots de la mule, par un rayon vers le bas, et hauteur du bas du maillage (z du corps de la calèche = 0)."""
    mu = next(c for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent) if c.get_name() == "Mule")
    t = mu.get_instance_transform(0, True)
    z0 = corps(a).get_world_location().z
    c0 = corps(a).get_world_location()
    r0 = unreal.SystemLibrary.line_trace_single(monde(), unreal.Vector(c0.x, c0.y, c0.z + 80.0), unreal.Vector(c0.x, c0.y, c0.z - 80.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [a],
                                                unreal.DrawDebugTrace.NONE, True)
    try:
        h0 = r0[1] if isinstance(r0, tuple) else r0
        z0 = (z0, h0.to_tuple()[5].z)
    except Exception as ex:
        log("rayon corps :", str(ex)[:100])
    res = {"z_corps_puis_sol": z0}
    for nom, (x, y) in {"av_g": (-11.5, 60.5), "av_d": (11.5, 60.5), "ar_g": (-14.0, -64.5), "ar_d": (14.0, -64.5)}.items():
        p = t.transform_location(unreal.Vector(x, y, 0.0))
        r = unreal.SystemLibrary.line_trace_single(monde(), unreal.Vector(p.x, p.y, p.z + 80.0), unreal.Vector(p.x, p.y, p.z - 80.0), unreal.TraceTypeQuery.TRACE_TYPE_QUERY1,
                                                   True, [a], unreal.DrawDebugTrace.NONE, True)
        sol = None
        try:
            touche, h = (r[0], r[1]) if isinstance(r, tuple) else (True, r)
            if touche:
                sol = h.to_tuple()[5].z
        except Exception as ex:
            log("rayon :", str(ex)[:100])
        res[nom] = {"sabot_z": round(p.z, 2), "sol_z": None if sol is None else round(sol, 2), "ecart": None if sol is None else round(sol - p.z, 2)}
    return res


def donnees(a):
    """Données primitives personnalisées 0 et 1 (phase, Marche) du composant Mule, si le moteur les rend à Python."""
    mu = next(c for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent) if c.get_name() == "Mule")
    try:
        d = mu.get_editor_property("custom_primitive_data")
        return [round(x, 4) for x in list(d.get_editor_property("data"))[:2]]
    except Exception as ex:
        return "illisible : " + str(ex)[:80]


def suit():
    """Place la caméra temporaire, et le promeneur à 40 m de la calèche."""
    e = etat
    if "cible" not in e or "prise" not in e:
        return
    mode, ph, cam, vis, fov = PRISES[e["prise"]]
    o, f, r = repere(corps(e["cible"]))
    pt = lambda t: o + f * t[0] + r * t[1] + unreal.Vector(0, 0, t[2])
    pc, pv = pt(cam), pt(vis)
    d = pv - pc
    rot = unreal.MathLibrary.find_look_at_rotation(pc, pv)
    e["camera"].set_actor_location_and_rotation(pc, rot, False, True)
    e["camera"].get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", float(fov))
    p = pion()
    if p:
        q = o + r * 4000.0
        p.set_actor_location_and_rotation(unreal.Vector(q.x, q.y, o.z + 100.0), unreal.Rotator(0, 0, 0), False, True)
        p.set_actor_hidden_in_game(True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(e["camera"], 0.0)


def capture(nom):
    f = SHOTS / nom
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, nom)
    return f


def copie(f):
    if f.exists() and f.stat().st_size > 0:
        shutil.copyfile(f, SORTIE / f.name)
        return True
    return False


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
        lb = unreal.WorldPartitionBlueprintLibrary
        guids = [d.guid for d in lb.get_actor_descs() if re.match(r"^Caleche_\d+$", str(d.label))]
        lb.load_actors(guids)
        cs = [a for a in EAS.get_all_level_actors() if re.match(r"^Caleche_\d+$", a.get_actor_label())]
        if not cs:
            raise RuntimeError("aucune calèche dans le niveau : lancer foule.py (VC_FOULE=placer)")
        cs.sort(key=lambda a: a.get_actor_label())
        e["depart"] = corps(cs[int(ENV.get("VC_CALECHE") or 0) % len(cs)]).get_world_location()
        a = EAS.spawn_actor_from_class(unreal.CameraActor, e["depart"], unreal.Rotator(0, 0, 0))
        a.set_actor_label("VCCam_mule")
        c = a.get_component_by_class(unreal.CameraComponent)
        c.set_editor_property("aspect_ratio", 16.0 / 9.0)
        c.set_editor_property("constrain_aspect_ratio", True)
        e["camera"] = a
        LES.editor_set_game_view(True)
        log("calèches :", len(cs), "; départ", e["depart"])
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 15:
            suite("cherche")
    elif ph == "cherche":
        d = e["depart"]
        p = pion()
        p.set_actor_location_and_rotation(unreal.Vector(d.x + 3000, d.y, d.z + 100), unreal.Rotator(0, 0, 0), False, True)
        p.set_actor_hidden_in_game(True)
        cs = sorted(caleches(), key=lambda a: corps(a).get_world_location().distance(d))
        if cs:
            e["cible"] = cs[0]
            e["vitesse"] = cs[0].get_editor_property("Vitesse")
            e["dist0"] = cs[0].get_editor_property("Dist")
            log("calèche suivie :", cs[0].get_actor_label(), "; vitesse", round(e["vitesse"]), "cm/s ; Dist", round(e["dist0"]), "; Marche", round(cs[0].get_editor_property("Marche"), 2))
            e["mesures"]["sabots"] = sabots(cs[0])
            e["mesures"]["donnees"] = donnees(cs[0])
            try:
                e["mesures"]["bp_voiture"] = str(unreal.load_asset("/Game/Foule/BP_Voiture").get_editor_property("status"))
            except Exception as ex:
                e["mesures"]["bp_voiture"] = "?" + str(ex)[:60]
            log("sabots (z du sol - z du corps de la calèche, cm) :", e["mesures"]["sabots"])
            e["prise"] = ORDRE[0]
            suite("prise")
        elif now - e["t"] > 120:
            raise RuntimeError("calèche non chargée dans le jeu")
    elif ph == "prise":
        suit()
        nom = e["prise"]
        mode, phase = PRISES[nom][0], PRISES[nom][1]
        a = e["cible"]
        if nom.startswith("nuit") and not e.get("nuit"):                      # heure bleue : ciel, soleil, MPC_Ville.Nuit (voir ciel.py)
            import sys
            sys.path.insert(0, str(PROJET.parent.parent / "unreal" / "scripts"))
            import ciel
            ciel.bascule(True, monde())
            e["nuit"] = True
            suite("prise")
            return
        if nom in DZ:
            mu = next(c for c in a.get_components_by_class(unreal.InstancedStaticMeshComponent) if c.get_name() == "Mule")
            mu.update_instance_transform(0, unreal.Transform(unreal.Vector(0.0, 355.0, DZ[nom])), False, True, True)
        if mode == "figee":
            a.set_editor_property("Vitesse", 0.0)
            a.set_editor_property("Dist", (e["dist0"] + phase * FOULEE) % 1e6)
        else:
            a.set_editor_property("Vitesse", e["vitesse"])
        if now - e["t"] > ATTENTES.get(nom, ATTENTE) + (2 if e["i"] == 0 else 0):
            e["fichier"] = capture(f"{PREFIXE}_{nom}.png")
            e["mesures"][nom] = {"Dist": round(a.get_editor_property("Dist"), 1), "Marche": round(a.get_editor_property("Marche"), 3), "t_jeu": round(unreal.GameplayStatics.get_time_seconds(monde()), 3)}
            if mode == "reelle":
                e["rel"] = e.get("rel", 0) + 1
            suite("ecr")
    elif ph == "ecr":
        suit()
        f = e["fichier"]
        mode = PRISES[e["prise"]][0]
        ok = (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60
        if mode == "reelle" and e["prise"] == "marche_a" and now - e["t"] > 0.35:      # la seconde image de la paire part 0,35 s plus tard, sans attendre l'écriture de la première
            e["prise"] = "marche_b"
            e["i"] += 1
            e["fichier_a"] = f
            e["fichier"] = capture(f"{PREFIXE}_marche_b.png")
            a = e["cible"]
            e["mesures"]["marche_b"] = {"Dist": round(a.get_editor_property("Dist"), 1), "Marche": round(a.get_editor_property("Marche"), 3), "t_jeu": round(unreal.GameplayStatics.get_time_seconds(monde()), 3)}
            suite("ecr")
            return
        if ok:
            copie(f)
            if "fichier_a" in e:
                copie(e["fichier_a"])
            log("capture", f.name, "ok" if f.exists() else "ABSENTE", e["mesures"].get(e["prise"]))
            e["i"] += 1
            if e["i"] >= len(ORDRE):
                suite("fin")
            else:
                e["prise"] = ORDRE[e["i"]]
                suite("prise")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        (SORTIE / f"{PREFIXE}_mesures.json").write_text(json.dumps(e["mesures"], indent=1), encoding="utf-8")
        log("terminé", e["mesures"])
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
