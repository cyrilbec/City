"""Vérification EN JEU de la mise en scène des conversations (greffon VCDialogue, VCScene ; voir docs/UNREAL.md,
« Mise en scène des conversations »).

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_scene.py"
Variables :
  VC_SCENARIO  debout (défaut) | assis | groupe | marcheur | reel (modèle de dialogue, personne étiquetée ; « police » si un agent est chargé)
  VC_SORTIE    dossier des captures (défaut out/vieux_carre/unreal/captures/dialogue_scene/<scénario>)
  VC_PREMIER   secondes d'attente des shaders (défaut 45)
  VC_SEQUENCE  1 : une image toutes les VC_PAS secondes (défaut 0,35) dans <sortie>/seq, pour la vidéo
  VC_REPLIQUES répliques de Camille séparées par « | »
Les scénarios sans « reel » utilisent le mode d'essai du sous-système (OuvrirEssai : aucun modèle, aucune mémoire graphique) avec des
réponses programmées (émotion, geste) après un délai ; « reel » passe par E et le vrai moteur (≈ 48 s par réponse).
Écrit scene_journal.json (états de la scène à chaque capture) et quitte l'éditeur.
"""
import json
import math
import os
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SCENARIO = ENV.get("VC_SCENARIO") or "debout"
SCENARIO_GESTES = SCENARIO == "gestes"
if SCENARIO_GESTES:
    SCENARIO = "debout"
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "dialogue_scene" / ("gestes" if SCENARIO_GESTES else SCENARIO))
PREMIER = float(ENV.get("VC_PREMIER") or 45)
SEQUENCE = ENV.get("VC_SEQUENCE") == "1"
PAS = float(ENV.get("VC_PAS") or 0.35)
REPLIQUES = [r for r in (ENV.get("VC_REPLIQUES") or "Bonjour, vous êtes du quartier ?|Et la cathédrale, vous y entrez parfois ?|Merci, bonne journée.").split("|") if r.strip()]
BOURBON = (-6400.0, 515.95, 190.0)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
(SORTIE / "seq").mkdir(exist_ok=True)
J = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "scenario": SCENARIO, "captures": [], "evenements": []}
etat = {"t": time.time(), "erreurs": 0, "seq": 0, "dern_seq": 0.0, "gen": None, "attente": 0.0, "pret": False, "fin": False}


def log(*a):
    unreal.log_warning("[jeu_scene] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def ss():
    w = monde()
    return unreal.VCDialogueSousSysteme.obtenir(w) if w else None


def pieds(a):
    m = a.get_component_by_class(unreal.SkeletalMeshComponent)
    return m.get_world_location() if m else a.get_actor_location()


def etiq(a, cle):
    for t in a.tags:
        s = str(t)
        if s.startswith(cle + "="):
            return s[len(cle) + 1:]
    return ""


def capture(nom):
    f = SORTIE / f"{len(J['captures']) + 1:02d}_{nom}.png"
    ok = ss().capture_ecran(str(f))
    J["captures"].append({"nom": f.name, "ok": bool(ok), "etat": ss().get_etat_texte(), "scene": ss().scene_resume()})
    log("capture", f.name, "ok" if ok else "ÉCHEC", "|", ss().scene_resume()[:160])


def cap_vers(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x))


def choisir():
    """Passant du scénario le plus proche de la rue Bourbon."""
    w = monde()
    o = unreal.Vector(*BOURBON)
    cand = []
    for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "VC_Dialogue"):
        p = pieds(a)
        d = math.hypot(p.x - o.x, p.y - o.y)
        act = etiq(a, "vc_activite")
        grp = etiq(a, "vc_groupe")
        pers = etiq(a, "vc_personnage")
        ok = False
        if SCENARIO == "debout":
            ok = act in ("attente", "regarder") and not grp
        elif SCENARIO == "assis":
            ok = act in ("chaise", "table")
        elif SCENARIO == "groupe":
            ok = bool(grp) and act in ("discussion", "attente", "marche")
        elif SCENARIO == "marcheur":
            ok = act == "marche" and not grp
        elif SCENARIO == "reel":
            ok = ("Police" in pers) or (act in ("attente", "regarder") and not grp)
        if ok:
            rang = 0 if ("Police" in pers) else 1
            cand.append((rang, d, a))
    cand.sort(key=lambda c: (c[0], c[1]))
    log("candidats :", len(cand), [(c[2].get_name(), round(c[1])) for c in cand[:5]])
    return cand[0][2] if cand else None


def libre(depart, arrivee):
    """Vrai si rien (visibilité) entre les deux points à hauteur de torse."""
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), depart, arrivee, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, tuple) else r)
    except Exception as ex:
        log("trace impossible :", ex)
        return True


def placer_camille(a, distance=420.0):
    """Camille debout à `distance` de la personne, du côté dégagé (là d'où la scène sera la plus lisible), tournée vers elle."""
    p = pieds(a)
    meilleur = None
    for k in range(16):
        ang = math.radians(k * 22.5)
        x, y = p.x + distance * math.cos(ang), p.y + distance * math.sin(ang)
        haut = unreal.Vector(p.x, p.y, p.z + 140)
        if libre(haut, unreal.Vector(x, y, p.z + 140)) and libre(unreal.Vector(x, y, p.z + 140), unreal.Vector(x, y, p.z - 30)) is False:
            # préférence : le devant du passant (+X de son Corps)
            corps = [c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps"]
            rot = corps[0].get_world_rotation() if corps else a.get_actor_rotation()
            ecart = abs((math.degrees(ang) - rot.yaw + 180) % 360 - 180)
            if meilleur is None or ecart < meilleur[0]:
                meilleur = (ecart, x, y)
    if meilleur is None:
        meilleur = (0, p.x + distance, p.y)
    _, x, y = meilleur
    cap = cap_vers(unreal.Vector(x, y, 0), p)
    pi = pion()
    pi.set_actor_location_and_rotation(unreal.Vector(x, y, p.z + 95), unreal.Rotator(0, 0, cap), False, True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, -8, cap))
    return (x, y, cap)


def attendre(s):
    """Pause en secondes (le générateur rend la main au tick)."""
    return float(s)


def recit(s, a):
    """Dialogue écrit à choix (VC_RECIT=<conversation>, VC_CHOIX=1,2,1… : rangs tapés au clavier, le premier quand la liste est finie)."""
    choix = [int(x) for x in (ENV.get("VC_CHOIX") or "").split(",") if x.strip()]
    touches = ["One", "Two", "Three", "Four", "Five"]
    ok = s.ouvrir_recit(a, ENV["VC_RECIT"])
    J["evenements"].append({"ouvert": bool(ok)})
    souv = PROJET / "Saved" / "Recit" / "souvenirs.json"             # les choix de l'essai ne restent pas dans la partie du joueur
    garde = souv.read_bytes() if souv.exists() else None
    vu, t0, n = "", time.time(), 0
    while time.time() - t0 < float(ENV.get("VC_DUREE") or 150):
        yield 0.2
        e = str(s.recit_etat())
        if not e:
            if time.time() - t0 > 4:
                break
            continue
        if e == vu:
            continue
        vu = e
        J["evenements"].append({"t": round(time.time() - t0, 1), "etat": e})
        yield 1.0
        n += 1
        capture(f"recit_{n:02d}")
        if "choix 1" in e:
            yield 1.0
            k = choix.pop(0) if choix else 1
            for _ in range(k - 1 if n % 2 else 0):          # une fois sur deux aux flèches, sinon au chiffre
                s.simuler_touche("Down")
                yield 0.3
            capture(f"recit_{n:02d}_choix")
            s.simuler_touche("Enter" if n % 2 else touches[k - 1])
            yield 0.3
            J["evenements"].append({"touche": k, "apres": str(s.recit_etat())[:80]})
    J["souvenirs"] = souv.read_text(encoding="utf-8") if souv.exists() else ""
    if garde is not None:
        souv.write_bytes(garde)
    elif souv.exists():
        souv.unlink()
    J["evenements"].append({"fini": s.get_etat_texte(), "duree": round(time.time() - t0, 1)})
    yield 2.5
    capture("apres")
    yield 1.0
    etat["fin"] = True


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    while pion() is None or ss() is None:
        yield 1.0
    yield 10.0
    pion().set_actor_location_and_rotation(unreal.Vector(*BOURBON), unreal.Rotator(0, 0, 180), False, True)
    yield 40.0   # chargement du quartier autour de Camille
    if ENV.get("VC_NUIT") == "1":
        unreal.MaterialLibrary.set_scalar_parameter_value(monde(), unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville"), "Nuit", 1.0)
    a = choisir()
    if a is None:
        J["erreur"] = "aucune personne adaptée au scénario " + SCENARIO
        etat["fin"] = True
        return
    J["personne"] = {"acteur": a.get_name(), "etiquettes": [str(t) for t in a.tags], "position": str(pieds(a))}
    log("personne :", a.get_name(), J["personne"]["etiquettes"])
    x, y, cap = placer_camille(a, 380.0 if SCENARIO != "assis" else 330.0)
    J["depart_camille"] = {"x": x, "y": y, "cap": cap}
    yield 3.0   # le temps que le monde se pose et que la caméra de Camille se règle
    capture("depart")
    s = ss()
    s.bloquer_clavier(SCENARIO != "reel")   # une frappe égarée ne doit pas ouvrir une vraie conversation pendant l'essai
    if ENV.get("VC_RECIT"):
        yield from recit(s, a)
        return
    if SCENARIO == "reel":
        s.simuler_touche("E")
        yield 2.0
        if s.get_etat_texte() == "libre":
            log("touche E sans effet : appel direct de parler_a")
            s.parler_a(a)
    else:
        s.regler_delai_essai(float(ENV.get("VC_DELAI") or 5.0))
        s.programmer_tour("Du quartier ? Oh oui, depuis toujours. Mon père tenait la quincaillerie au coin de Dumaine.", "amuse", "sourit", False)
        s.programmer_tour("La cathédrale ? Je n'y mets plus les pieds. Trop de monde, trop de bruit pour ce qu'on y dit.", "bougon", "croise_les_bras", False)
        s.programmer_tour("Allez, faites attention aux marches. Bonne journée, mademoiselle.", "chaleureux", "hoche_la_tete", True)
        s.ouvrir_essai(a)
    # l'approche
    t0 = time.time()
    for i in range(1, 40):
        yield 0.6
        if i in (1, 3, 5, 8, 11):
            capture(f"approche_{i}")
        if s.scene_est_prete() or time.time() - t0 > 25:
            break
    yield 1.5
    capture("en_place")
    J["evenements"].append({"approche_s": round(time.time() - t0, 1), "prete": bool(s.scene_est_prete())})
    if ENV.get("VC_AXES") == "1":
        # calibrage des axes du squelette de l'interlocuteur : un os à la fois, de face (plan large) ; rôles : 8 bras D, 10 avant-bras D, 4 tête
        s.scene_plan(2)
        yield 3.0
        poses = {
            "A_clefs_statique": [(8, 0, 24, 6), (10, 0, 88, 0)],
            "B_haussement_statique": [(6, 0, 0, 15), (5, 0, 0, -15), (8, 0, 6, 12), (7, 0, 6, -12), (10, 0, 52, 0), (9, 0, 52, 0), (12, 0, 0, 24), (11, 0, 0, -24)],
            "C_croise_statique": [(8, 0, 8, -14), (7, 0, 8, 14), (10, -50, 78, 0), (9, 50, 78, 0)],
            "D_bras_croises_serres": [(8, 0, 18, -22), (7, 0, 18, 22), (10, -70, 95, 0), (9, 70, 95, 0)],
        }
        for nom, lst in poses.items():
            for role, y, p_, r in lst:
                s.scene_essai_os(role, y, p_, r)
            yield 1.8
            capture("pose_" + nom)
            for role, y, p_, r in lst:
                s.scene_essai_os(role, 0, 0, 0)
            yield 1.0
        s.fermer()
        yield 3.0
        etat["fin"] = True
        return
    if SCENARIO_GESTES:
        s.scene_plan(2)
        yield 3.0
        capture("plan_large")
        for g in ("hoche_la_tete", "secoue_la_tete", "detourne_le_regard", "croise_les_bras", "montre_du_doigt", "soupire", "sourit", "rit",
                  "signe_de_croix", "agite_les_clefs", "hausse_les_epaules", "salut", "c:hoche_la_tete", "c:salut", "c:hausse_les_epaules"):
            if g.startswith("c:") and not etat.get("plan3"):
                etat["plan3"] = True
                s.scene_plan(3)
                yield 3.0
            s.scene_geste(g)
            yield 1.0
            capture("geste_" + g.replace(":", "_") + "_a")
            yield 0.9
            capture("geste_" + g.replace(":", "_") + "_b")
            yield 1.6
        s.fermer()
        yield 3.0
        etat["fin"] = True
        return
    for k, r in enumerate(REPLIQUES):
        if s.get_etat_texte() in ("libre", "adieu"):
            break
        if SCENARIO == "reel":
            # le modèle se charge à la première conversation (une minute) : pendant ce temps la saisie est refusée, Camille attend en place
            tc = time.time()
            while s.get_etat_texte() in ("chargement", "ouverture") and time.time() - tc < 240:
                yield 1.0
            J["evenements"].append({"attente_modele_s": round(time.time() - tc, 1)})
            capture(f"modele_pret_{k + 1}")
            yield 1.0
        if SCENARIO == "reel":
            s.simuler_frappe(r)
            yield 1.2
            capture(f"saisie_{k + 1}")
            s.simuler_touche("Enter")
            yield 0.5
            if s.get_etat_texte() != "calcul":
                s.dire(r)
        else:
            s.dire(r)
        n0 = s.get_nombre_de_tours()
        t1 = time.time()
        yield 1.2
        capture(f"replique_{k + 1}_camille")
        yield 2.2
        capture(f"replique_{k + 1}_attente")
        while s.get_nombre_de_tours() == n0 and time.time() - t1 < 400:
            yield 1.0
            if int(time.time() - t1) in (12, 25, 40):
                capture(f"replique_{k + 1}_attente_{int(time.time() - t1)}s")
        t = s.get_dernier_tour()
        J["evenements"].append({"reponse": k + 1, "attente_s": round(time.time() - t1, 1), "emotion": t.emotion, "geste": t.geste, "texte": t.texte, "fin": bool(t.fin)})
        yield 0.9
        capture(f"replique_{k + 1}_reponse_a")
        yield 1.4
        capture(f"replique_{k + 1}_reponse_b")
        yield 2.0
        capture(f"replique_{k + 1}_reponse_c")
        yield 2.2
        capture(f"replique_{k + 1}_reaction")   # plan de réaction sur Camille, fin de la réponse
        yield 1.8
    if s.get_etat_texte() not in ("libre",):
        if s.get_etat_texte() == "adieu":
            yield 2.0
            capture("adieu")
            while s.get_etat_texte() != "libre":
                yield 0.5
        else:
            s.fermer()
    yield 0.5
    capture("sortie_0")
    yield 1.0
    capture("sortie_1")
    yield 2.0
    capture("sortie_2")
    yield 4.0
    capture("apres")
    etat["fin"] = True


GEN = scenario()
etat["attente"] = time.time()


def tick(dt):
    try:
        tick_interne()
    except Exception:
        import traceback
        etat["erreurs"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["erreurs"] >= 3:
            J["erreur"] = traceback.format_exc()
            etat["fin"] = True
    if etat["fin"]:
        terminer()


def tick_interne():
    now = time.time()
    if SEQUENCE and ss() is not None and monde() is not None and ss().get_etat_texte() != "libre" and now - etat["dern_seq"] > PAS:
        etat["dern_seq"] = now
        etat["seq"] += 1
        ss().capture_ecran(str(SORTIE / "seq" / f"s_{etat['seq']:05d}.png"))
    if now < etat["attente"]:
        return
    try:
        pause = next(GEN)
        etat["attente"] = now + (pause or 0.0)
    except StopIteration:
        etat["fin"] = True


def terminer():
    if etat.get("termine"):
        return
    etat["termine"] = True
    J["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (SORTIE / "scene_journal.json").write_text(json.dumps(J, indent=1, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
    log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
