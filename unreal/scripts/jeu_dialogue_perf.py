"""Mesure EN JEU de l'effet du dialogue sur les images par seconde (greffon VCDialogue, Gemma sur processeur seul ; voir docs/UNREAL.md,
« Dialogue en jeu »).

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_dialogue_perf.py"
Scénario « reel » de jeu_scene.py : le policier de la rue Bourbon (sinon une personne debout), le joueur à 3,8 m, face à lui, touche E, deux
répliques tapées au clavier simulé. Fenêtres de mesure (temps de trame de chaque image du jeu, hors images où le script lui-même travaille) :
  base_avant   30 s, sans conversation, le joueur et la caméra à la place du départ, le policier immobile
  chargement   ouverture de la conversation jusqu'à la fiche (modèle chargé)
  preparation  calcul d'avance de la fiche et des consignes, pendant que le joueur « tape »
  repos        20 s conversation ouverte, rien à calculer (témoin : même caméra de scène, même interface)
  calcul_1, calcul_2   de l'envoi de la réplique à la réponse affichée
  fermeture    souvenir calculé à la fermeture
  base_apres   30 s, sans conversation, le joueur là où il s'est arrêté
L'éditeur se limite à 8 images/s quand sa fenêtre n'est pas au premier plan (session verrouillée, autre fenêtre) : lancer avec
-unattended, qui supprime cette limitation (UEditorEngine::ShouldThrottleCPUUsage) sans rien écrire dans les réglages de l'éditeur.
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/dialogue_gemma), VC_PREMIER (shaders, 45 s), VC_REPLIQUES (séparées par « | »),
VC_BASE (durée des fenêtres de base, 30 s), VC_REPOS (20 s), VC_ENVOI_TOT=1 (la première réplique part pendant la préparation : elle doit
attendre son tour), VC_ETIQUETTE (nom du dossier de sortie et des fichiers), VC_DIALOGUE_FILS / VC_COUCHES_GPU (lus par le greffon).
Écrit perf_<étiquette>.json (avec les horodatages de chaque fenêtre pour croiser avec l'échantillonneur externe) et quitte l'éditeur.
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
ETIQUETTE = ENV.get("VC_ETIQUETTE") or "gemma"
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "dialogue_gemma")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
BASE = float(ENV.get("VC_BASE") or 30)
REPOS = float(ENV.get("VC_REPOS") or 10)
ENVOI_TOT = ENV.get("VC_ENVOI_TOT") == "1"
TEMOIN = ENV.get("VC_TEMOIN") == "1"   # témoin : mise en scène complète (caméra, interface) mais mode d'essai du sous-système, sans modèle ni calcul
REPLIQUES = [r for r in (ENV.get("VC_REPLIQUES") or "Bonjour, vous êtes du quartier ?|Et la cathédrale Saint-Louis, vous y entrez parfois ? Je la trouve magnifique.|"
                                                  "Vous patrouillez ici toute la journée ? Ça doit être fatigant avec cette chaleur.|Savez-vous où je pourrais trouver un bon café, pas trop loin ?|"
                                                  "Il y a toujours autant de monde dans cette rue ?|Et la musique, elle ne s'arrête jamais ?|"
                                                  "Vous habitez près d'ici ?|Merci, c'est gentil de m'avoir renseignée.").split("|") if r.strip()]
PARTIE = "essai_perf_" + ETIQUETTE
BOURBON = (-6400.0, 515.95, 190.0)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
os.environ["VC_DIALOGUE_PARTIE"] = PARTIE
d = PROJET / "Saved" / "Dialogue" / PARTIE
if d.exists():
    shutil.rmtree(d, ignore_errors=True)
PID = os.getpid()
J = {"debut": time.strftime("%Y-%m-%d %H:%M:%S"), "etiquette": ETIQUETTE, "pid": PID, "fils": ENV.get("VC_DIALOGUE_FILS") or "réglage (4)",
     "couches_gpu": ENV.get("VC_COUCHES_GPU") or "réglage (0)", "fenetres": {}, "repliques": [], "captures": [], "gpu": {}, "evenements": []}
etat = {"erreurs": 0, "attente": 0.0, "fin": False, "fenetre": None, "dts": [], "exclure": 0, "t_fen": 0.0}


def log(*a):
    unreal.log_warning("[jeu_dialogue_perf] " + " ".join(str(x) for x in a))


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


def premier_plan():
    """Vrai si la fenêtre de l'éditeur est au premier plan (sinon il peut se limiter à 8 images/s) ; ne force rien."""
    try:
        import ctypes
        u = ctypes.windll.user32
        pid = ctypes.c_ulong()
        u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value == PID
    except Exception as ex:
        log("premier plan illisible :", ex)
        return False


def cmd(c):
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), c)


def csv_segment():
    """Nouveau segment du profileur CSV (temps du fil du jeu, du fil de rendu et de la carte graphique, image par image)."""
    if etat["fenetre"] and not etat.get("csv_actif"):
        etat["seg"] = etat.get("seg", 0) + 1
        nom = f"dialogue_perf_{ETIQUETTE}_{etat['fenetre']}_{etat['seg']}.csv"
        cmd("CsvProfile STARTFILE=" + nom)
        cmd("CsvProfile START")
        etat["csv_actif"] = True
        J.setdefault("csv", {}).setdefault(etat["fenetre"], []).append(nom)


def csv_arret():
    if etat.get("csv_actif"):
        cmd("CsvProfile STOP")
        etat["csv_actif"] = False


def lourd(n=3):
    """Le script va travailler (capture, sous-processus) : cette image et les suivantes ne comptent pas dans la mesure."""
    etat["exclure"] = max(etat["exclure"], n)
    csv_arret()
    etat["csv_reprise"] = max(etat.get("csv_reprise", 0), n + 2)


def powershell(cmd):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=30)
        return r.stdout.strip()
    except Exception as ex:
        return "erreur : " + str(ex)[:100]


def gpu(nom):
    """Mémoire graphique : nvidia-smi (carte entière) et compteurs Windows « GPU Process Memory » du processus Unreal."""
    lourd(6)
    g = {}
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        u, t = [int(x) for x in r.stdout.strip().split(",")]
        g["carte_utilisee_mio"], g["carte_totale_mio"] = u, t
    except Exception as ex:
        g["erreur_nvidia_smi"] = str(ex)[:80]
    txt = powershell(
        "$s=(Get-Counter '\\GPU Process Memory(pid_%d*)\\Dedicated Usage','\\GPU Process Memory(pid_%d*)\\Shared Usage' -ErrorAction SilentlyContinue).CounterSamples;"
        "foreach($x in $s){ '{0}={1}' -f $x.Path,[math]::Round($x.CookedValue/1MB,1) }" % (PID, PID))
    for ligne in txt.splitlines():
        if "=" in ligne:
            k, v = ligne.rsplit("=", 1)
            g.setdefault("processus_unreal_mio", {})[("dedie" if "dedicated" in k.lower() else "partage")] = round(g.get("processus_unreal_mio", {}).get(("dedie" if "dedicated" in k.lower() else "partage"), 0.0) + float(v.replace(",", ".")), 1)
    J["gpu"][nom] = g
    log("gpu", nom, g)


def modules():
    """Bibliothèques du dialogue chargées dans le processus Unreal (ggml-vulkan.dll ne doit pas y être)."""
    lourd(6)
    txt = powershell("(Get-Process -Id %d).Modules | Where-Object { $_.ModuleName -match 'ggml|llama|libomp|dialogue|vulkan' } | ForEach-Object { $_.ModuleName }" % PID)
    J["modules_dialogue"] = sorted(set(x.strip() for x in txt.splitlines() if x.strip()))
    J["vulkan_ggml_charge"] = any("ggml-vulkan" in m.lower() for m in J["modules_dialogue"])
    log("modules", J["modules_dialogue"])


def capture(nom):
    lourd(6)
    f = SORTIE / f"{ETIQUETTE}_{len(J['captures']) + 1:02d}_{nom}.png"
    ok = ss().capture_ecran(str(f))
    J["captures"].append({"nom": f.name, "ok": bool(ok), "etat": ss().get_etat_texte(), "texte_partiel": ss().get_texte_partiel()})
    log("capture", f.name, "ok" if ok else "ÉCHEC")


def ouvrir_fenetre(nom):
    fermer_fenetre()
    etat["fenetre"] = nom
    etat["dts"] = []
    etat["t_fen"] = time.time()
    etat["seg"] = 0
    csv_segment()


def fermer_fenetre():
    nom = etat["fenetre"]
    if not nom:
        return
    csv_arret()
    dts = sorted(etat["dts"])
    n = len(dts)
    duree = time.time() - etat["t_fen"]
    f = {"debut_epoch": round(etat["t_fen"], 3), "fin_epoch": round(time.time(), 3), "duree_s": round(duree, 1), "images": n}
    if n >= 5:
        somme = sum(dts)
        p99 = dts[min(n - 1, int(math.ceil(n * 0.99)) - 1)]
        p999 = dts[min(n - 1, int(math.ceil(n * 0.999)) - 1)]
        f.update({"fps_moyen": round(n / somme, 2), "trame_moyenne_ms": round(1000 * somme / n, 2), "trame_mediane_ms": round(1000 * dts[n // 2], 2),
                  "trame_p99_ms": round(1000 * p99, 2), "fps_1pct_lent": round(1 / p99, 2), "trame_max_ms": round(1000 * dts[-1], 2),
                  "images_plus_de_50ms": sum(1 for x in dts if x > 0.05), "images_plus_de_100ms": sum(1 for x in dts if x > 0.1)})
        # moyenne des 1 % les plus lentes (convention « 1 % low » des bancs d'essai)
        k = max(1, int(n * 0.01))
        f["fps_moyenne_1pct_lent"] = round(k / sum(dts[-k:]), 2)
    J["fenetres"][nom] = f
    log("fenêtre", nom, f)
    etat["fenetre"] = None


def cap_vers(a, b):
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x))


def choisir():
    w = monde()
    o = unreal.Vector(*BOURBON)
    cand = []
    for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "VC_Dialogue"):
        p = pieds(a)
        dd = math.hypot(p.x - o.x, p.y - o.y)
        act = etiq(a, "vc_activite")
        grp = etiq(a, "vc_groupe")
        pers = etiq(a, "vc_personnage")
        if ("Police" in pers) or (act in ("attente", "regarder") and not grp):
            cand.append((0 if "Police" in pers else 1, dd, a))
    cand.sort(key=lambda c: (c[0], c[1]))
    log("candidats :", [(c[2].get_name(), round(c[1])) for c in cand[:5]])
    return cand[0][2] if cand else None


def libre(depart, arrivee):
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), depart, arrivee, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [], unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, tuple) else r)
    except Exception:
        return True


def placer_joueur(a, distance=380.0):
    p = pieds(a)
    meilleur = None
    for k in range(16):
        ang = math.radians(k * 22.5)
        x, y = p.x + distance * math.cos(ang), p.y + distance * math.sin(ang)
        haut = unreal.Vector(p.x, p.y, p.z + 140)
        if libre(haut, unreal.Vector(x, y, p.z + 140)) and libre(unreal.Vector(x, y, p.z + 140), unreal.Vector(x, y, p.z - 30)) is False:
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


def envoyer(s, r):
    s.simuler_frappe(r)
    return r


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    J["premier_plan_au_depart"] = premier_plan()
    for c in ("t.MaxFPS 0", "r.VSync 0"):
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), c)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    while pion() is None or ss() is None:
        yield 1.0
    yield 10.0
    pion().set_actor_location_and_rotation(unreal.Vector(*BOURBON), unreal.Rotator(0, 0, 180), False, True)
    yield 40.0
    a = choisir()
    if a is None:
        J["erreur"] = "aucune personne trouvée"
        etat["fin"] = True
        return
    J["personne"] = {"acteur": a.get_name(), "etiquettes": [str(t) for t in a.tags], "position": str(pieds(a))}
    x, y, cap = placer_joueur(a, 380.0)
    J["depart_joueur"] = {"x": x, "y": y, "cap": cap}
    s = ss()
    s.bloquer_clavier(TEMOIN)
    # le policier reste en place pendant la mesure de départ (même cadrage) ; son pas est rendu juste avant E
    a.set_actor_tick_enabled(False)
    yield 8.0
    gpu("avant_jeu_mesure")
    yield 1.0
    capture("depart")
    # ---- mesure de base, avant
    log("mesure de base avant :", BASE, "s")
    ouvrir_fenetre("base_avant")
    yield BASE
    fermer_fenetre()
    a.set_actor_tick_enabled(True)
    # ---- conversation
    t_e = time.time()
    if TEMOIN:
        s.regler_delai_essai(8.0)
        for tx in ("Bonjour, cher.", "La cathédrale, oui, magnifique, cher.", "Au revoir."):
            s.programmer_tour(tx, "chaleureux", "hoche_la_tete", False)
        s.ouvrir_essai(a)
        while not s.scene_est_prete() and time.time() - t_e < 60:
            yield 0.25
        yield 2.0
        gpu("scene_ouverte_temoin")
        for k, r in enumerate(REPLIQUES):
            ouvrir_fenetre(f"repos_{k + 1}")
            yield REPOS
            fermer_fenetre()
            ouvrir_fenetre(f"calcul_{k + 1}")
            n0 = s.get_nombre_de_tours()
            s.dire(r)
            t_env = time.time()
            mots = "Oh oui, depuis toujours, cher. Mon père tenait la quincaillerie au coin de Dumaine, et moi je fais la patrouille ici depuis dix ans.".split()
            while s.get_nombre_de_tours() == n0 and time.time() - t_env < 60:
                # texte partiel simulé (comme vc_dialogue_partiel) : mêmes changements de mise en scène et d'interface, aucun calcul de modèle
                n = int((time.time() - t_env) / 0.45)
                if 3.0 < time.time() - t_env and n > 0:
                    s.replic_partielle(" ".join(mots[:min(n - 6, len(mots))]))
                yield 0.1
            fermer_fenetre()
            yield 1.0
        gpu("fin_temoin")
        n_ferm = s.get_nombre_de_fermetures()
        s.fermer()
        yield 8.0
        while s.est_occupe() or s.get_etat_texte() != "libre":
            yield 0.5
        yield 6.0
        capture("apres")
        ouvrir_fenetre("base_apres")
        yield BASE
        fermer_fenetre()
        etat["fin"] = True
        return
    s.simuler_touche("E")
    yield 1.5
    if s.get_etat_texte() == "libre":
        log("touche E sans effet : appel direct de parler_a")
        s.parler_a(a)
    ouvrir_fenetre("chargement")
    while s.get_etat_texte() in ("chargement", "ouverture"):
        if time.time() - t_e > 300:
            break
        yield 0.25
    if s.get_etat_texte() == "libre":
        J["erreur"] = "conversation fermée à l'ouverture : " + s.get_derniere_erreur()
        etat["fin"] = True
        return
    J["chargement_modele_s"] = round(s.get_duree_chargement(), 2)
    J["ouverture_jusqu_a_fiche_s"] = round(time.time() - t_e, 2)
    J["nom_affiche"] = s.get_nom_affiche()
    ouvrir_fenetre("preparation")
    t_prep = time.time()
    modules()
    if ENVOI_TOT:
        # le joueur est rapide : la réplique part avant la fin de la préparation et doit attendre son tour sans être perdue
        while not s.scene_est_prete() and time.time() - t_prep < 60:
            yield 0.25
        yield 1.0
        J["evenements"].append({"envoi_tot_apres_s": round(time.time() - t_prep, 1), "occupe": bool(s.est_occupe())})
    else:
        capture_pendant = False
        while s.est_occupe():
            if not capture_pendant and time.time() - t_prep > 5:
                capture_pendant = True
                capture("preparation")
            if time.time() - t_prep > 400:
                break
            yield 0.25
        J["preparation_s"] = round(time.time() - t_prep, 1)
        fermer_fenetre()
        gpu("modele_charge_repos")
        while not s.scene_est_prete():
            yield 0.25
    # ---- répliques
    for k, r in enumerate(REPLIQUES):
        if s.get_etat_texte() in ("libre", "adieu"):
            break
        while s.get_etat_texte() == "attente" and not s.scene_est_prete():
            yield 0.25
        if not (k == 0 and ENVOI_TOT):
            # repos juste avant chaque calcul : mesures appariées (la charge des autres programmes de l'ordinateur varie)
            ouvrir_fenetre(f"repos_{k + 1}")
            yield REPOS
            fermer_fenetre()
        s.simuler_frappe(r)
        yield 1.2
        capter = k < 2 or k == len(REPLIQUES) - 1   # les autres répliques ne sont que des mesures : ni capture ni relevé de mémoire graphique
        if capter:
            capture(f"saisie_{k + 1}")
        n0 = s.get_nombre_de_tours()
        occupe_avant = bool(s.est_occupe())
        t_env = time.time()
        if k == 0 and ENVOI_TOT:
            ouvrir_fenetre("calcul_1_pendant_preparation")
        else:
            ouvrir_fenetre(f"calcul_{k + 1}")
        s.simuler_touche("Enter")
        yield 0.3
        if s.get_etat_texte() != "calcul":
            s.dire(r)
        journal = []
        dernier = None
        caps = {"debut": False, "milieu": False}
        gpu_pris = False
        while s.get_nombre_de_tours() == n0 and time.time() - t_env < 400:
            tp = s.get_texte_partiel()
            if tp != dernier:
                dernier = tp
                journal.append([round(time.time() - t_env, 2), tp])
                if tp and not caps["debut"] and capter:
                    caps["debut"] = True
                    capture(f"partiel_debut_{k + 1}")
                elif len(tp) > 70 and not caps["milieu"] and capter:
                    caps["milieu"] = True
                    capture(f"partiel_milieu_{k + 1}")
            if not gpu_pris and capter and time.time() - t_env > 4:
                gpu_pris = True
                gpu(f"pendant_calcul_{k + 1}")
            yield 0.1
        fermer_fenetre()
        t = s.get_dernier_tour()
        J["repliques"].append({"joueur": r, "occupe_a_l_envoi": occupe_avant, "attente_totale_s": round(time.time() - t_env, 2), "calcul_s": round(t.duree, 2),
                               "premier_mot_s": round(s.get_delai_premier_mot(), 2), "texte": t.texte, "emotion": t.emotion, "geste": t.geste,
                               "fin": bool(t.fin), "partiel": journal})
        log("réponse", k + 1, "attente", J["repliques"][-1]["attente_totale_s"], "s ; premier mot", J["repliques"][-1]["premier_mot_s"], "s :", t.texte)
        yield 1.0
        if capter:
            capture(f"reponse_{k + 1}")
        if ENVOI_TOT and k == 0:
            J["preparation_s"] = round(time.time() - t_prep, 1)
        yield 1.5
    # ---- fermeture
    if s.get_etat_texte() == "adieu":
        while s.get_etat_texte() != "libre":
            yield 0.5
    elif s.get_etat_texte() != "libre":
        n_ferm = s.get_nombre_de_fermetures()
        ouvrir_fenetre("fermeture")
        t_f = time.time()
        s.fermer()
        while s.get_nombre_de_fermetures() == n_ferm and time.time() - t_f < 300:
            yield 0.25
        fermer_fenetre()
        J["fermeture_s"] = round(time.time() - t_f, 1)
    # attente de la fin de la scène (le joueur et le policier se relâchent), puis mesure de base d'après
    while s.est_occupe():
        yield 0.5
    yield 6.0
    gpu("apres_conversation")
    capture("apres")
    log("mesure de base après :", BASE, "s")
    ouvrir_fenetre("base_apres")
    yield BASE
    fermer_fenetre()
    modules()
    etat["fin"] = True


GEN = scenario()
etat["attente"] = time.time()


def tick(dt):
    if etat["fenetre"]:
        if etat["exclure"] > 0:
            etat["exclure"] -= 1
        else:
            etat["dts"].append(dt)
        if etat.get("csv_reprise", 0) > 0:
            etat["csv_reprise"] -= 1
            if etat["csv_reprise"] == 0:
                csv_segment()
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
    if now - etat.get("t_pp", 0.0) > 3.0:
        etat["t_pp"] = now
        pp = premier_plan()
        J.setdefault("premier_plan", []).append([round(now, 1), etat["fenetre"], bool(pp)])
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
    fermer_fenetre()
    J["fin"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (SORTIE / f"perf_{ETIQUETTE}.json").write_text(json.dumps(J, indent=1, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
    log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
