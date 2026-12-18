"""Vérification EN JEU des collisions du promeneur (jeu dans l'éditeur, comme jeu_foule.py) : il doit s'arrêter devant une table de terrasse,
une voiture garée, un figurant debout, un figurant assis et un marcheur (par derrière), et rester à sa place quand un passant ou une voiture
en mouvement s'arrête devant lui.
Prendre les verrous (projet et carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_collisions.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)

Variables : VC_ETIQ (« avant » ou « apres », défaut apres : suffixe des fichiers), VC_SORTIE (défaut out/vieux_carre/unreal/captures),
VC_PREMIER (s avant le jeu, shaders, défaut 45), VC_ATTENTE (s de chargement avant les mesures, défaut 25), VC_MESURE (s de mesure des images/s, défaut 10),
VC_CAPTURES (1 : captures au contact, défaut 1), VC_CIBLES (fichier des cibles : défaut <sortie>/collisions_cibles.json).
Le premier passage (« avant ») CHOISIT les cibles (objet le plus proche de la rue Bourbon dont le chemin d'approche est libre) et les écrit dans
collisions_cibles.json ; les passages suivants les reprennent à l'identique, ce qui rend la comparaison avant/après exacte.
Écrit <sortie>/collisions_mesures_<étiquette>.json (images/s, position finale devant chaque cible, trace des positions) et
<sortie>/collisions_<cible>_<étiquette>.png ; journal <sortie>/collisions_journal_<étiquette>.txt.
Le promeneur marche avec `add_movement_input` (marche 1,4 m/s) : « arrêté » veut dire que sa projection sur l'axe d'approche reste en deçà du centre de la cible.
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
ETIQ = ENV.get("VC_ETIQ") or "apres"
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
MESURE = float(ENV.get("VC_MESURE") or 10)
CAPTURES = (ENV.get("VC_CAPTURES") or "1") == "1"
CIBLES_F = Path(ENV.get("VC_CIBLES") or SORTIE / "collisions_cibles.json")
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

TABLES = re.compile(r"^M_(gueridon|table_nappe)__")
VOITURES = re.compile(r"^M_car(_[a-z]+)?__")
mes = {"etiquette": ETIQ, "images_par_s": {}, "cibles": {}, "tests": {}}
cibles = {}
g = None


def log(*a):
    ligne = "[jeu_collisions] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"collisions_journal_{ETIQ}.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def attend(s):
    t = time.time() + s
    while time.time() < t:
        yield


def va(x, y, z, yaw):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, -8, yaw))


def lieu_bourbon():
    c = CAMS["nuit"]["unreal"]
    x, y, _z = c["lieu_cm"]
    return x, y, 120.0, c["rotation_deg"]["yaw"]


def acteurs(nom_bp):
    cls = unreal.load_asset(f"/Game/Foule/{nom_bp}").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def corps(a):
    return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")


def pos_agent(a):
    try:
        return corps(a).get_world_location()
    except StopIteration:
        return a.get_actor_location()


def libre(a, b):
    """Vrai si une capsule de la taille du promeneur peut aller de a à b sans rien toucher (canal visibilité)."""
    r = unreal.SystemLibrary.capsule_trace_single(monde(), a, b, 30.0, 80.0, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()],
                                                  unreal.DrawDebugTrace.NONE, True)
    hit = r[0] if isinstance(r, (tuple, list)) else r
    return not hit


def instances_world(a):
    """[(centre monde, lacet)] des copies d'un acteur BP_Modules."""
    c = a.get_component_by_class(unreal.InstancedStaticMeshComponent)
    out = []
    for i in range(c.get_instance_count()):
        r = c.get_instance_transform(i, True)
        t = r[1] if isinstance(r, (tuple, list)) else r
        out.append((t.translation, t.rotation.rotator().yaw))
    return out


def choisit_approche(centre, ref, dist=330.0):
    """Cherche une direction d'approche libre vers `centre` (8 directions) ; rend (départ, direction unitaire) ou None."""
    meilleur = None
    for k in range(8):
        ang = math.radians(45.0 * k)
        d = (math.cos(ang), math.sin(ang))
        dep = unreal.Vector(centre.x - d[0] * dist, centre.y - d[1] * dist, centre.z + 110.0)
        arr = unreal.Vector(centre.x, centre.y, centre.z + 110.0)
        if libre(dep, arr):
            # préférence : le départ le plus proche de la rue (référence), pour éviter les cours
            score = math.hypot(dep.x - ref[0], dep.y - ref[1])
            if meilleur is None or score < meilleur[0]:
                meilleur = (score, dep, d)
    return (meilleur[1], meilleur[2]) if meilleur else None


def trouve_objet(motif, ref, limite=40):
    """Cible la plus proche de ref (x, y) parmi les copies des acteurs dont l'étiquette suit `motif`, dont l'approche est libre."""
    cls = unreal.load_asset("/Game/Ville/BP_Modules").generated_class()
    acs = [a for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), cls) if motif.match(a.get_actor_label())]
    cand = []
    for a in acs:
        for loc, yaw in instances_world(a):
            cand.append((math.hypot(loc.x - ref[0], loc.y - ref[1]), a.get_actor_label(), loc, yaw))
    cand.sort(key=lambda c: c[0])
    log("candidats", motif.pattern, ":", len(cand), "copies dans", len(acs), "acteurs")
    for dist, lab, loc, yaw in cand[:limite]:
        r = choisit_approche(loc, ref)
        if r:
            dep, d = r
            return {"etiquette": lab, "centre": [loc.x, loc.y, loc.z], "depart": [dep.x, dep.y, dep.z], "dir": list(d), "distance_bourbon_cm": round(dist)}
    return None


def trouve_agent(nom_bp, ref, assis, limite=40):
    cand = []
    for a in acteurs(nom_bp):
        cap = next((c for c in a.get_components_by_class(unreal.CapsuleComponent)), None)
        est_assis = bool(cap) and (cap.get_collision_enabled() == unreal.CollisionEnabled.NO_COLLISION or cap.get_editor_property("capsule_half_height") < 80.0)
        if nom_bp == "BP_Figurant" and est_assis != assis:          # (avant le correctif, un figurant assis a la capsule désactivée)
            continue
        l = pos_agent(a)
        cand.append((math.hypot(l.x - ref[0], l.y - ref[1]), a.get_actor_label(), l))
    cand.sort(key=lambda c: c[0])
    for dist, lab, l in cand[:limite]:
        r = choisit_approche(l, ref, 300.0)
        if r:
            dep, d = r
            return {"etiquette": lab, "centre": [l.x, l.y, l.z], "depart": [dep.x, dep.y, dep.z], "dir": list(d), "distance_bourbon_cm": round(dist)}
    return None


def capture(nom):
    if not CAPTURES:
        return
    n = f"collisions_{nom}_{ETIQ}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    t = time.time()
    while not (f.exists() and f.stat().st_size > 0 and time.time() - t > 3) and time.time() - t < 60:
        yield
    if f.exists():
        shutil.copyfile(f, SORTIE / n)
        log("capture", n)
    else:
        log("capture ABSENTE", n)


def marche_vers(nom, c, duree=7.0, capt=True):
    """Le promeneur part de c['depart'], marche vers le centre de la cible ; trace et position finale. Une cible mobile : c['mobile'] (acteur) non géré ici."""
    dep = unreal.Vector(*c["depart"])
    d = c["dir"]
    yaw = math.degrees(math.atan2(d[1], d[0]))
    va(dep.x, dep.y, dep.z, yaw)
    yield from attend(2.5)                                             # chute au sol, chargement
    p = pion()
    l0 = p.get_actor_location()
    cx, cy = c["centre"][0], c["centre"][1]
    trace = []
    t0 = time.time()
    while time.time() - t0 < duree:
        p.add_movement_input(unreal.Vector(d[0], d[1], 0.0), 1.0, False)
        t = time.time() - t0
        if int(t * 2) > len(trace):
            l = p.get_actor_location()
            trace.append([round(t, 1), round(l.x), round(l.y), round(l.z)])
        yield
    l1 = p.get_actor_location()
    proj = (l1.x - cx) * d[0] + (l1.y - cy) * d[1]                      # < 0 : en deçà du centre de la cible
    lat = -(l1.x - cx) * d[1] + (l1.y - cy) * d[0]
    parcouru = math.hypot(l1.x - l0.x, l1.y - l0.y)
    r = {"etiquette": c["etiquette"], "depart": [round(l0.x), round(l0.y), round(l0.z)], "fin": [round(l1.x), round(l1.y), round(l1.z)],
         "projection_cm": round(proj), "decalage_lateral_cm": round(lat), "parcouru_cm": round(parcouru), "distance_centre_cm": round(math.hypot(l1.x - cx, l1.y - cy)),
         "arrete": bool(proj < -15.0 and parcouru > 100.0), "trace": trace}
    mes["tests"][nom] = r
    log(nom, {k: v for k, v in r.items() if k != "trace"})
    if capt:
        yield from attend(1.0)
        yield from capture(nom)


def derriere_marcheur():
    """Un marcheur (BP_Passant) loin de tout : le promeneur démarre 2,2 m derrière lui et le suit en marchant (1,4 m/s contre 0,8) ; contrôle à 12 s."""
    ref = lieu_bourbon()
    pas = sorted(acteurs("BP_Passant"), key=lambda a: math.hypot(pos_agent(a).x - ref[0], pos_agent(a).y - ref[1]))
    for a in pas[:12]:
        c = corps(a)
        l = c.get_world_location()
        f = c.get_forward_vector()
        dep = unreal.Vector(l.x - 220 * f.x, l.y - 220 * f.y, l.z + 110)
        if libre(dep, unreal.Vector(l.x, l.y, l.z + 110)):
            break
    else:
        log("marcheur : aucun départ libre")
        return
    p = pion()
    yaw0 = math.degrees(math.atan2(f.y, f.x))
    va(dep.x, dep.y, dep.z, yaw0)
    yield from attend(2.0)
    trace, mini, depasse = [], 1e9, False
    t0 = time.time()
    sig = 0.0
    while time.time() - t0 < 12.0:
        l = pos_agent(a)
        f = corps(a).get_forward_vector()
        pl = p.get_actor_location()
        dx, dy = l.x - pl.x, l.y - pl.y
        n = math.hypot(dx, dy) or 1.0
        p.add_movement_input(unreal.Vector(dx / n, dy / n, 0.0), 1.0, False)
        sig = (pl.x - l.x) * f.x + (pl.y - l.y) * f.y                    # < 0 : le promeneur est derrière le marcheur
        mini = min(mini, math.hypot(dx, dy))
        if sig > 20.0:
            depasse = True
        if int((time.time() - t0) * 2) > len(trace):
            trace.append([round(time.time() - t0, 1), round(pl.x), round(pl.y), round(l.x), round(l.y), round(sig)])
        yield
    r = {"etiquette": a.get_actor_label(), "distance_min_cm": round(mini), "projection_finale_cm": round(sig), "depasse": depasse, "arrete": not depasse and mini > 35.0, "trace": trace}
    mes["tests"]["marcheur"] = r
    log("marcheur", {k: v for k, v in r.items() if k != "trace"})
    yield from capture("marcheur")


def devant(nom, bp, dist_cm, duree=4.0):
    """Le promeneur se place à dist_cm devant un agent en mouvement : il doit s'arrêter (comportement existant) sans être déplacé."""
    ref = lieu_bourbon()
    ags = sorted(acteurs(bp), key=lambda a: math.hypot(pos_agent(a).x - ref[0], pos_agent(a).y - ref[1]))
    for a in ags[:80]:
        c = corps(a)
        l = c.get_world_location()
        f = c.get_forward_vector()
        cible = unreal.Vector(l.x + dist_cm * f.x, l.y + dist_cm * f.y, l.z + 110)
        dep0 = 260.0 if bp == "BP_Voiture" else 60.0                       # hors de la boîte de l'agent (sinon la trace part de l'intérieur)
        if libre(unreal.Vector(l.x + dep0 * f.x, l.y + dep0 * f.y, l.z + 110), cible):
            break
    else:
        log(nom, ": aucun agent avec un espace libre devant")
        return
    p = pion()
    va(cible.x, cible.y, cible.z, math.degrees(math.atan2(-f.y, -f.x)))
    yield from attend(0.5)
    pl0 = p.get_actor_location()
    a0 = corps(a).get_world_location()
    d0 = a.get_editor_property("Dist")
    yield from attend(duree)
    pl1 = p.get_actor_location()
    a1 = corps(a).get_world_location()
    contre = None
    if bp == "BP_Voiture":                                               # la voiture est arrêtée devant lui : il marche dessus (3 s) ; la boîte (230 cm + 34 cm) l'arrête à ~2,6 m du centre
        t0 = time.time()
        while time.time() - t0 < 3.0:
            c1 = corps(a).get_world_location()
            pl = p.get_actor_location()
            dx, dy = c1.x - pl.x, c1.y - pl.y
            n = math.hypot(dx, dy) or 1.0
            p.add_movement_input(unreal.Vector(dx / n, dy / n, 0.0), 1.0, False)
            yield
        pl2, c2 = p.get_actor_location(), corps(a).get_world_location()
        contre = {"distance_centre_cm": round(math.hypot(pl2.x - c2.x, pl2.y - c2.y)), "deplacement_voiture_cm": round(math.hypot(c2.x - a1.x, c2.y - a1.y))}
    r = {"contre": contre, "etiquette": a.get_actor_label(), "deplacement_agent_cm": round(math.hypot(a1.x - a0.x, a1.y - a0.y)), "avance_sur_chemin_cm": round(a.get_editor_property("Dist") - d0),
         "deplacement_promeneur_cm": round(math.hypot(pl1.x - pl0.x, pl1.y - pl0.y)), "distance_finale_cm": round(math.hypot(pl1.x - a1.x, pl1.y - a1.y))}
    mes["tests"][nom] = r
    log(nom, r)
    yield from capture(nom)


def scenario():
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield from attend(PREMIER)
    LES.editor_request_begin_play()
    t = time.time()
    while not (monde() is not None and pion() is not None and time.time() - t > 20):
        yield
    x, y, z, yaw = lieu_bourbon()
    va(x, y, z, yaw)
    log("jeu démarré, promeneur rue Bourbon ; chargement", ATTENTE, "s")
    yield from attend(ATTENTE)
    p = pion()
    p.set_actor_hidden_in_game(False)
    # images par seconde au même endroit (immobile, comme jeu_foule.py)
    dts, t0, tprec = [], time.time(), time.time()
    while time.time() - t0 < MESURE:
        va(x, y, z, yaw) if len(dts) < 2 else None
        now = time.time()
        dts.append(now - tprec)
        tprec = now
        yield
    d = sorted(dts)
    mes["images_par_s"] = {"bourbon": {"images_par_s": round(len(d) / sum(d), 1), "mediane_ms": round(1000 * d[len(d) // 2], 1), "p95_ms": round(1000 * d[int(len(d) * .95)], 1), "images": len(d)}}
    log("images par seconde", mes["images_par_s"])
    cls_m = unreal.load_asset("/Game/Ville/BP_Modules").generated_class()
    for mot in (TABLES, VOITURES):                                          # nombre de copies chargées (contrôle : aucune copie perdue par l'étape collisions)
        acs = [a for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), cls_m) if mot.match(a.get_actor_label())]
        log("copies chargées", mot.pattern, ":", sum(a.get_component_by_class(unreal.InstancedStaticMeshComponent).get_instance_count() for a in acs), "dans", len(acs), "acteurs")
    # état du jour au démarrage ; les captures se font de jour (la mesure d'images par seconde reste dans l'état du niveau, comme avant)
    try:
        import sys
        sys.path.insert(0, str(PROJET.parent.parent / "unreal" / "scripts"))
        import ciel
        nuit = ciel.lit_nuit(monde())
        mes["nuit_au_depart"] = float(nuit)
        log("paramètre Nuit au départ :", nuit)
        if nuit >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour pour les captures")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    yield from attend(4.0)
    # choix des cibles (premier passage) ou reprise
    global cibles
    if CIBLES_F.exists() and ETIQ != "avant":
        cibles = json.loads(CIBLES_F.read_text(encoding="utf-8"))
        log("cibles reprises de", CIBLES_F.name)
        nv = trouve_agent("BP_Figurant", (x, y), True)           # la foule a été replacée depuis la mesure « avant » : nouveau figurant assis (table et voiture : mêmes copies)
        if nv:
            cibles["assis"] = nv
            log("figurant assis re-choisi :", nv["etiquette"])
    else:
        ref = (x, y)
        cibles = {"table": trouve_objet(TABLES, ref), "voiture": trouve_objet(VOITURES, ref),
                  "figurant": trouve_agent("BP_Figurant", ref, False), "assis": trouve_agent("BP_Figurant", ref, True)}
        CIBLES_F.write_text(json.dumps(cibles, indent=1), encoding="utf-8")
        log("cibles choisies :", {k: (v and v["etiquette"]) for k, v in cibles.items()})
    mes["cibles"] = cibles
    for nom in ("table", "voiture", "figurant", "assis"):
        c = cibles.get(nom)
        if not c:
            log("pas de cible", nom)
            continue
        yield from marche_vers(nom, c)
    yield from derriere_marcheur()
    yield from devant("passant_devant", "BP_Passant", 120.0)
    yield from devant("voiture_devant", "BP_Voiture", 300.0, 5.0)
    (SORTIE / f"collisions_mesures_{ETIQ}.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
    log("terminé")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


def tick(dt):
    global g
    try:
        if g is None:
            g = scenario()
        next(g)
    except StopIteration:
        pass
    except Exception:
        import traceback
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        (SORTIE / f"collisions_mesures_{ETIQ}.json").write_text(json.dumps(mes, indent=1), encoding="utf-8")
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
