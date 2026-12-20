"""Vérification EN JEU du dialogue (greffon VCDialogue, dialogue.dll ; voir docs/UNREAL.md, « Dialogue en jeu »).

Jeu dans l'éditeur : le promeneur est posé rue Bourbon, devant un passant étiqueté VC_Dialogue (de préférence un figurant debout, seul) ;
la touche E est envoyée à Slate comme le clavier (repli : appel direct si elle n'arrive pas), puis deux répliques de Camille sont tapées
caractère par caractère dans la ligne de saisie et validées par Entrée ; « fin » ferme la conversation. Captures de la vue AVEC l'interface
(CaptureEcran du sous-système : invite, saisie, « … », sous-titres, fermeture) et journal JSON (temps de chargement du modèle et de chaque
réponse, mémoire graphique par nvidia-smi, fiche du passant, textes, sauvegarde écrite).
Deux verrous (voir docs/UNREAL.md), puis (Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur au premier plan) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_dialogue.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/dialogue), VC_PREMIER (s avant le jeu, shaders, défaut 45),
VC_REPLIQUES (répliques séparées par « | »), VC_PARTIE (sous-dossier de Saved/Dialogue, défaut essai_jeu : l'essai n'écrit pas dans la partie
du joueur ; effacé au départ), VC_NUIT=1 (MPC_Ville.Nuit à 1 avant de parler),
VC_COUCHES_GPU (couches du modèle sur la carte) et VC_DIALOGUE_IPS (images/s du jeu pendant les calculs), lus par le greffon. Écrit dialogue_journal.json et quitte l'éditeur.
"""
import json
import math
import os
import shutil
import subprocess
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "dialogue")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
REPLIQUES = [r for r in (ENV.get("VC_REPLIQUES") or "Bonjour, vous êtes du quartier ?|"
             "Et la cathédrale Saint-Louis, vous y entrez parfois ? Je la trouve magnifique.").split("|") if r.strip()]
PARTIE = ENV.get("VC_PARTIE", "essai_jeu")
BOURBON = (-6400.0, 515.95, 190.0)            # touche F5 de graphisme.py
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
if PARTIE:
    os.environ["VC_DIALOGUE_PARTIE"] = PARTIE   # lu par le greffon (UVCDialogueReglages::DossierPartie)
    d = PROJET / "Saved" / "Dialogue" / PARTIE
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
etat = {"phase": "debut", "t": time.time(), "i": 0, "erreurs": 0}
J = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "couches_gpu": ENV.get("VC_COUCHES_GPU") or "réglage du projet (24 par défaut)", "ips_calcul": ENV.get("VC_DIALOGUE_IPS") or "réglage (0 : sans limite)", "repliques": [], "memoire_gpu_mio": {}, "captures": []}


def log(*a):
    unreal.log_warning("[jeu_dialogue] " + " ".join(str(x) for x in a))


def gpu():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10)
        u, t = [int(x) for x in r.stdout.strip().split(",")]
        return {"utilisee": u, "totale": t}
    except Exception as ex:
        return {"erreur": str(ex)[:80]}


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def ss():
    w = monde()
    return unreal.VCDialogueSousSysteme.obtenir(w) if w else None


def suite(p):
    etat.update(phase=p, t=time.time())


def capture(nom):
    f = SORTIE / f"dialogue_{len(J['captures']) + 1}_{nom}.png"
    ok = ss().capture_ecran(str(f))
    J["captures"].append({"nom": f.name, "ok": bool(ok), "etat": ss().get_etat_texte()})
    log("capture", f.name, "ok" if ok else "ÉCHEC")


def pieds(a):
    m = a.get_component_by_class(unreal.SkeletalMeshComponent)
    return m.get_world_location() if m else a.get_actor_location()


def etiq(a, cle):
    for t in a.tags:
        s = str(t)
        if s.startswith(cle + "="):
            return s[len(cle) + 1:]
    return ""


def choisir():
    """Figurant debout le plus proche de la rue Bourbon (seul de préférence), sinon un passant quelconque."""
    w = monde()
    o = unreal.Vector(*BOURBON)
    cand = []
    for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "VC_Dialogue"):
        p = pieds(a)
        d = math.hypot(p.x - o.x, p.y - o.y)
        act = etiq(a, "vc_activite")
        rang = {"attente": 0, "discussion": 1, "regarder": 2}.get(act, 5)
        cand.append((rang, d, a))
    cand.sort(key=lambda c: (c[0], c[1]))
    proches = [c for c in cand if c[1] < 9000]
    log("passants étiquetés chargés :", len(cand), "; à moins de 90 m :", len(proches))
    return (proches or cand or [(None, None, None)])[0][2]


def place_devant(a):
    """Camille à 1,4 m devant le passant (son avant est +X de l'acteur ou de son Corps), tournée vers lui."""
    p = pieds(a)
    corps = None
    for c in a.get_components_by_class(unreal.SceneComponent):
        if c.get_name() == "Corps":
            corps = c
    rot = corps.get_world_rotation() if corps else a.get_actor_rotation()
    yaw = math.radians(rot.yaw)
    x, y = p.x + 140 * math.cos(yaw), p.y + 140 * math.sin(yaw)
    cap = math.degrees(math.atan2(p.y - y, p.x - x))
    pi = pion()
    pi.set_actor_location_and_rotation(unreal.Vector(x, y, p.z + 95), unreal.Rotator(0, 0, cap), False, True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, -8, cap))
    return cap


def journal():
    J["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (SORTIE / "dialogue_journal.json").write_text(json.dumps(J, indent=1, ensure_ascii=False), encoding="utf-8")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["erreurs"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["erreurs"] >= 3:
            J["erreur"] = traceback.format_exc()
            suite("fin")


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    el = now - e["t"]
    if ph == "debut":
        LES.editor_set_game_view(True)
        log("attente des shaders", PREMIER, "s")
        suite("shaders")
    elif ph == "shaders":
        if el > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if pion() is not None and ss() is not None and el > 10:
            pion().set_actor_location_and_rotation(unreal.Vector(*BOURBON), unreal.Rotator(0, 0, 180), False, True)
            suite("chargement")
    elif ph == "chargement":
        if el > 40:
            if ENV.get("VC_NUIT") == "1":
                unreal.MaterialLibrary.set_scalar_parameter_value(monde(), unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville"), "Nuit", 1.0)
            a = choisir()
            if a is None:
                J["erreur"] = "aucun passant étiqueté VC_Dialogue chargé"
                suite("fin")
                return
            e["acteur"] = a
            cap = place_devant(a)
            J["passant"] = {"acteur": a.get_name(), "etiquettes": [str(t) for t in a.tags], "position": str(pieds(a)), "cap_camille": round(cap, 1)}
            log("passant choisi :", a.get_name(), J["passant"]["etiquettes"])
            suite("approche")
    elif ph == "approche":
        place_devant(e["acteur"])
        if el > 6:
            J["memoire_gpu_mio"]["avant_modele"] = gpu()
            proche = ss().personne_proche()
            J["personne_proche_est_le_passant"] = bool(proche and proche.get_name() == e["acteur"].get_name())
            J["lieu"] = ss().lieu_actuel()
            capture("invite")
            e["t_ouv"] = now
            ss().simuler_touche("E")
            suite("touche_e")
    elif ph == "touche_e":
        if ss().get_etat_texte() != "libre":
            J["ouverture_par_touche_e"] = True
            suite("ouverture")
        elif el > 2:
            J["ouverture_par_touche_e"] = False
            log("la touche E simulée n'a rien ouvert (focus ?) : appel direct de parler_a")
            ss().parler_a(e["acteur"])
            suite("ouverture")
    elif ph == "ouverture":
        s = ss()
        if not e.get("cap_charg") and s.get_etat_texte() == "chargement" and el > 2:
            e["cap_charg"] = True
            capture("chargement")
        if s.get_etat_texte() == "attente":
            J["chargement_modele_s"] = round(s.get_duree_chargement(), 2)
            J["ouverture_s"] = round(now - e["t_ouv"], 2)
            J["fiche"] = json.loads(s.get_fiche_json() or "{}").get("fiche")
            J["nom_affiche"] = s.get_nom_affiche()
            J["sauvegarde"] = s.get_sauvegarde()
            J["memoire_gpu_mio"]["modele_charge"] = gpu()
            J["interlocuteur"] = s.get_interlocuteur().get_name() if s.get_interlocuteur() else None
            J["situation"] = s.situation_json()
            log("ouverte en", J["ouverture_s"], "s ; modèle", J["chargement_modele_s"], "s ;", J["nom_affiche"])
            suite("pret")
        elif s.get_etat_texte() == "libre" and el > 3:
            J["erreur"] = "conversation fermée à l'ouverture : " + s.get_derniere_erreur()
            log(J["erreur"])
            suite("fin")
        elif el > 600:
            J["erreur"] = "ouverture trop longue"
            suite("fin")
    elif ph == "pret":
        if el > 2:
            capture("ouverte")
            r = REPLIQUES[e["i"]]
            ss().simuler_frappe(r)
            suite("frappe")
    elif ph == "frappe":
        if el > 1.5:
            capture("saisie")
            e["t_rep"] = now
            e["tours"] = ss().get_nombre_de_tours()
            ss().simuler_touche("Enter")
            suite("envoi")
    elif ph == "envoi":
        s = ss()
        if s.get_etat_texte() == "calcul":
            J.setdefault("entree_par_touche", []).append(True)
            suite("calcul")
        elif el > 2:
            J.setdefault("entree_par_touche", []).append(False)
            log("Entrée simulée sans effet : appel direct de dire")
            s.dire(REPLIQUES[e["i"]])
            suite("calcul")
    elif ph == "calcul":
        s = ss()
        if not e.get("cap_calc") and el > 0.6 and s.get_etat_texte() == "calcul":
            e["cap_calc"] = True
            capture("calcul")
        if s.get_nombre_de_tours() > e["tours"]:
            t = s.get_dernier_tour()
            rep = {"camille": REPLIQUES[e["i"]], "replique_vue": s.get_derniere_replique(), "texte": t.texte, "emotion": t.emotion, "geste": t.geste,
                   "jugement": t.jugement, "confiance": [t.confiance_avant, t.confiance_apres], "fin": bool(t.fin), "nouveaux_faits": list(t.nouveaux_faits),
                   "calcul_s": round(t.duree, 2), "attente_jeu_s": round(now - e["t_rep"], 2), "gpu": gpu()}
            J["repliques"].append(rep)
            log("réponse", e["i"] + 1, "en", rep["calcul_s"], "s :", rep["texte"])
            e["cap_calc"] = False
            suite("reponse")
        elif s.get_etat_texte() == "attente" and el > 5 and s.get_derniere_erreur():
            J.setdefault("erreurs_dialogue", []).append(s.get_derniere_erreur())
            log("erreur :", s.get_derniere_erreur())
            e["i"] += 1
            suite("pret" if e["i"] < len(REPLIQUES) else "fermer")
        elif el > 300:
            J["erreur"] = "réponse trop longue"
            suite("fermer")
    elif ph == "reponse":
        if el > 1.5:
            capture(f"reponse{e['i'] + 1}")
            e["i"] += 1
            fin = ss().get_etat_texte() != "attente"
            suite("fermer" if fin or e["i"] >= len(REPLIQUES) else "pret")
    elif ph == "fermer":
        s = ss()
        e["n_ferm"] = s.get_nombre_de_fermetures()
        e["t_ferm"] = now
        if s.get_etat_texte() == "attente":
            s.simuler_frappe("fin")
            s.simuler_touche("Enter")
        if s.get_etat_texte() != "libre":
            s.fermer()
        suite("fermeture")
    elif ph == "fermeture":
        s = ss()
        if s.get_nombre_de_fermetures() > e["n_ferm"]:
            f = Path(s.get_sauvegarde())
            J["fermeture_s"] = round(now - e["t_ferm"], 2)
            J["sauvegarde_ecrite"] = f.exists()
            J["sauvegarde_contenu"] = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
            J["memoire_fermeture"] = json.loads(s.get_memoire_fermeture() or "{}")
            J["memoire_gpu_mio"]["apres"] = gpu()
            log("fermée en", J["fermeture_s"], "s ; sauvegarde", f, "écrite" if f.exists() else "ABSENTE")
            suite("apres")
        elif el > 300:
            J["erreur"] = "fermeture trop longue"
            suite("fin")
    elif ph == "apres":
        if el > 1.0:
            capture("fermee")
            suite("fin")
    elif ph == "fin":
        journal()
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
