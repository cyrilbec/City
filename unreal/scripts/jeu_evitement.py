"""Vérification EN JEU du chantier M4 (jeu dans l'éditeur) : les passants ne traversent plus les objets et s'écartent devant Camille.
Prendre les deux verrous (projet et carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_evitement.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)

Variables : VC_ETIQ (« avant » : foule d'avant M4, choisit les vues ; « apres » : les reprend), VC_SORTIE (défaut out/vieux_carre/unreal/captures/m4_evitement),
VC_PREMIER (s de shaders avant le jeu, 45), VC_ATTENTE (s de chargement, 25), VC_MESURE (s par segment de mesure du temps d'image, 15),
VC_SURVEILLE (s de relevé des contacts, 20).
Déroulé : (1) temps d'image rue Bourbon, promeneur immobile, profileur CSV (après : évitement actif puis coupé, `vc.foule.evitement`) ;
(2) relevé des contacts : toutes les 0,2 s, la place de chaque marcheur chargé est comparée aux objets solides (obstacles.py, mêmes données
que foule.py) ; (3) vues « table » et « voiture » : avant, un marcheur dont le trajet traverse une table de terrasse (une voiture garée) est
recalé pour y passer devant une caméra fixe ; après, à la même vue, le marcheur qui passe le plus près du même objet ; (4) vue « camille » :
le promeneur se tient sur le chemin d'un marcheur, une caméra de côté filme le croisement (écart et retenue relevés à chaque image).
Écrit dans <sortie> : m4_vues.json (choisies au passage « avant »), m4_mesures_<étiquette>.json, m4_journal_<étiquette>.txt,
m4_<vue>_<étiquette>_<k>.png ; fichiers CSV du profileur dans Saved/Profiling/CSV (m4_<étiquette>_<segment>.csv, dépouillés ici).
"""
import csv
import json
import math
import os
import re
import shutil
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import obstacles

EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures" / "m4_evitement")
ETIQ = ENV.get("VC_ETIQ") or "apres"
PREMIER = float(ENV.get("VC_PREMIER") or 45)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
MESURE = float(ENV.get("VC_MESURE") or 15)
SURVEILLE = float(ENV.get("VC_SURVEILLE") or 20)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "temps,contacts,table,voiture,camille").split(",") if e]
VUES_F = SORTIE / "m4_vues.json"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
FAMILLES = {"table": re.compile(r"^(gueridon|table_nappe)$"), "voiture": re.compile(r"^car(_[a-z]+)?$")}
mes = {"etiquette": ETIQ, "temps_image": {}, "contacts": {}, "vues": {}, "camille": {}}
OBS = None
g = None
cam = None


def log(*a):
    ligne = "[jeu_evitement] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"m4_journal_{ETIQ}.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def cmd(c):
    unreal.SystemLibrary.execute_console_command(monde(), c)


def attend(s):
    t = time.time() + s
    while time.time() < t:
        yield


def ue(x, y, z):
    return unreal.Vector(100.0 * x, -100.0 * y, 100.0 * z)


def m(v):
    return (v.x / 100.0, -v.y / 100.0, v.z / 100.0)


def va(x, y, z, yaw, cache=False):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))
    p.set_actor_hidden_in_game(cache)


def lieu_bourbon():
    c = CAMS["nuit"]["unreal"]
    x, y, _z = c["lieu_cm"]
    return x, y, 120.0, c["rotation_deg"]["yaw"]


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


def chemin(a):
    """Ligne (m, repère de city.json) de la spline du marcheur et sa longueur (cm)."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    n = sp.get_number_of_spline_points()
    return [m(sp.get_location_at_spline_point(i, unreal.SplineCoordinateSpace.WORLD)) for i in range(n)], sp.get_spline_length()


def groupe(a, tous):
    tg = [str(t) for t in a.get_editor_property("tags")]
    gid = next((t for t in tg if t.startswith("vc_groupe=")), None)
    if not gid:
        return [a]
    return [b for b in tous if gid in [str(t) for t in b.get_editor_property("tags")]]


def regle_dist(membres, d):
    for b in membres:
        b.set_editor_property("Dist", float(d))
        b.set_editor_property("Attente", 0.0)


def capture(nom):
    f = SHOTS / nom
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, nom)
    t = time.time()
    while not (f.exists() and f.stat().st_size > 0 and time.time() - t > 2) and time.time() - t < 60:
        yield
    if f.exists():
        shutil.copyfile(f, SORTIE / nom)
        log("capture", nom)
    else:
        log("capture ABSENTE", nom)


def pose_camera(c, vise):
    global cam
    w = monde()
    cls = unreal.CameraActor.static_class()
    cams = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, cls) if a.get_actor_label().startswith("VCCam_m4")]
    cam = cams[0]
    rot = unreal.MathLibrary.find_look_at_rotation(c, vise)
    cam.set_actor_location_and_rotation(c, rot, False, True)
    cc = cam.get_component_by_class(unreal.CameraComponent)
    cc.set_editor_property("field_of_view", 70.0)
    unreal.GameplayStatics.get_player_controller(w, 0).set_view_target_with_blend(cam, 0.0)


def vue_joueur():
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)


def visible(a, b):
    r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()], unreal.DrawDebugTrace.NONE, True)
    hit = r[0] if isinstance(r, (tuple, list)) else r
    if not hit:
        return True
    try:
        d = hit.to_tuple()[3] if hasattr(hit, "to_tuple") else None
    except Exception:
        d = None
    return False


# ------------------------------------------------------------------ mesures
def csv_lit(nom):
    """Temps d'image, du fil du jeu, de rendu, de la carte (ms) d'un fichier du profileur : médiane et 95e centile."""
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


def segment(nom, duree):
    x, y, z, yaw = lieu_bourbon()
    va(x, y, z, yaw)
    vue_joueur()
    yield from attend(3.0)
    fichier = f"m4_{ETIQ}_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    try:
        unreal.VCFouleSousSysteme.remise_a_zero(monde())
    except Exception:
        pass
    dts, t0, tp = [], time.time(), time.time()
    while time.time() - t0 < duree:
        now = time.time()
        dts.append(now - tp)
        tp = now
        yield
    cmd("CsvProfile STOP")
    yield from attend(4.0)
    r = {"slate": {"images_par_s": round(len(dts) / sum(dts), 2), "mediane_ms": round(1000 * sorted(dts)[len(dts) // 2], 1)}, "csv": csv_lit(fichier)}
    try:
        r["vcfoule"] = json.loads(unreal.VCFouleSousSysteme.bilan(monde()))
    except Exception as e:
        r["vcfoule"] = "absent : " + str(e)[:80]
    mes["temps_image"][nom] = r
    log("temps d'image", nom, r)


def surveille(lieu, duree):
    """Relevé des contacts : chaque marcheur chargé, toutes les 0,2 s, contre les objets solides (corps de 0,30 m)."""
    ps = passants()
    log("relevé des contacts", lieu, ":", len(ps), "marcheurs chargés")
    contacts, pires, n, t0, tn = 0, {}, 0, time.time(), 0.0
    while time.time() - t0 < duree:
        if time.time() >= tn:
            tn = time.time() + 0.2
            for a in ps:
                try:
                    x, y, z = m(corps(a).get_world_location())
                except Exception:
                    continue
                n += 1
                d, ob = OBS.plus_proche(x, y, z)
                if ob is not None and d < obstacles.RAYON_CORPS:
                    contacts += 1
                    k = ob.ident
                    if k not in pires or d < pires[k]["distance_m"]:
                        pires[k] = {"acteur": a.get_actor_label(), "objet": ob.nom, "x": round(x, 2), "y": round(y, 2), "distance_m": round(d, 2)}
        yield
    r = {"marcheurs": len(ps), "releves": n, "contacts": contacts, "objets_touches": len(pires), "exemples": sorted(pires.values(), key=lambda q: q["distance_m"])[:30]}
    mes["contacts"][lieu] = r
    log("contacts", lieu, {k: v for k, v in r.items() if k != "exemples"})


# ------------------------------------------------------------------ vues
def cherche_faute(famille, ref):
    """(avant) Le marcheur chargé dont la ligne entre le plus dans un objet de la famille, le plus près de ref (cm) : vue à enregistrer."""
    mot = FAMILLES[famille]
    best = None
    tous = passants()
    for a in tous:
        l = corps(a).get_world_location()
        if math.hypot(l.x - ref[0], l.y - ref[1]) > 9000:
            continue
        route, _L = chemin(a)
        cote = (prop(a, "Cote", 0.0) or 0.0) / 100.0
        for x, y, z, i, s in obstacles.echantillons(route, 0.2, True, cote):
            d, ob = OBS.plus_proche(x, y, z, None)
            if ob is not None and d < -0.15 and mot.match(ob.nom):
                cx, cy = ob.centre()
                score = math.hypot(100 * cx - ref[0], -100 * cy - ref[1]) / 100.0 + 10 * d
                if best is None or score < best[0]:
                    a_, b_ = route[i], route[(i + 1) % len(route)]
                    f = (b_[0] - a_[0], b_[1] - a_[1])
                    lf = math.hypot(*f) or 1.0
                    best = (score, a, s, ob, (f[0] / lf, f[1] / lf), z)
                break
    return best


def place_camera(ob, f, z):
    """Caméra fixe à 5 m de l'objet, du côté d'où vient le marcheur ou de face, ligne de vue dégagée."""
    cx, cy = ob.centre()
    vise = ue(cx, cy, z + 0.9)
    r = (f[1], -f[0])
    for av, cote in ((4.5, 2.0), (4.5, -2.0), (-4.5, 2.0), (-4.5, -2.0), (3.0, 3.5), (3.0, -3.5)):
        c = ue(cx + f[0] * av + r[0] * cote, cy + f[1] * av + r[1] * cote, z + 2.0)
        if visible(c, ue(cx + f[0] * av * 0.15 + r[0] * cote * 0.15, cy + f[1] * av * 0.15 + r[1] * cote * 0.15, z + 1.4)):
            return c, vise
    return ue(cx + f[0] * 4.5, cy + f[1] * 4.5, z + 2.5), vise


def joue_vue(nom, a, s_m, vue):
    """Recale le groupe de `a` pour qu'il soit à l'abscisse s_m de son chemin dans 2,5 s, puis trois captures (-0,7 s, 0, +0,7 s)."""
    tous = passants()
    membres = groupe(a, tous)
    _r, L = chemin(a)
    v = prop(a, "Vitesse", 100.0) or 100.0
    av = prop(a, "Avance", 0.0) or 0.0
    T = 2.5
    regle_dist(membres, (s_m * 100.0 - av - v * T) % L)
    c = unreal.Vector(*vue["camera_cm"])
    vise = unreal.Vector(*vue["vise_cm"])
    pose_camera(c, vise)
    trace = []
    t0 = time.time()
    k = 0
    for dt_cap in (T - 0.7, T, T + 0.7):
        while time.time() - t0 < dt_cap:
            x, y, z = m(corps(a).get_world_location())
            d, ob = OBS.plus_proche(x, y, z)
            trace.append([round(time.time() - t0, 2), round(x, 2), round(y, 2), round(d, 2), ob.nom if ob else None, round(ecart_de(a), 1)])
            yield
        yield from capture(f"m4_{nom}_{ETIQ}_{k}.png")
        k += 1
    dmin = min((t[3] for t in trace if t[4] and (FAMILLES.get(nom) and FAMILLES[nom].match(t[4]))), default=None)
    mes["vues"][nom] = {"acteur": a.get_actor_label(), "membres": len(membres), "abscisse_m": round(s_m, 2), "trace": trace,
                         "distance_min_objet_m": dmin, "objet": vue["objet"]}
    log("vue", nom, a.get_actor_label(), "distance minimale à l'objet de la famille :", dmin)


def ecart_de(a):
    """Écart latéral (cm) du corps par rapport à sa place sur la ligne (point du chemin à Dist + Avance, plus Cote à droite) :
    ce que le greffon VCFoule ajoute (il repose le corps, le Blueprint n'a pas de variable pour ça)."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length() if sp else 0.0
    if not sp or L <= 0:
        return 0.0
    s_ = ((prop(a, "Dist", 0.0) or 0.0) + (prop(a, "Avance", 0.0) or 0.0)) % L
    P = sp.get_location_at_distance_along_spline(s_, unreal.SplineCoordinateSpace.WORLD)
    D = sp.get_direction_at_distance_along_spline(s_, unreal.SplineCoordinateSpace.WORLD)
    n = math.hypot(D.x, D.y) or 1.0
    l = corps(a).get_world_location()
    return (l.x - P.x) * (-D.y / n) + (l.y - P.y) * (D.x / n) - (prop(a, "Cote", 0.0) or 0.0)


def vue_objet(nom, ref):
    vues = json.loads(VUES_F.read_text(encoding="utf-8")) if VUES_F.exists() else {}
    if ETIQ == "avant" or nom not in vues:
        b = cherche_faute(nom, ref)
        if not b:
            log("vue", nom, ": aucun marcheur chargé ne traverse un objet de cette famille")
            return
        _score, a, s, ob, f, z = b
        c, vise = place_camera(ob, f, z)
        vues[nom] = {"objet": ob.decrit(), "camera_cm": [c.x, c.y, c.z], "vise_cm": [vise.x, vise.y, vise.z], "z_m": z}
        VUES_F.write_text(json.dumps(vues, indent=1, ensure_ascii=False), encoding="utf-8")
        log("vue", nom, "choisie :", vues[nom])
        # le promeneur, caché, reste à 20 m (les cases restent chargées ; il n'arrête personne)
        p = pion()
        va(c.x + 1500, c.y, c.z, 0.0, cache=True)
        yield from joue_vue(nom, a, s, vues[nom])
        return
    vue = vues[nom]
    ox, oy = vue["objet"]["x"], vue["objet"]["y"]
    c = unreal.Vector(*vue["camera_cm"])
    va(c.x + 1500, c.y, c.z, 0.0, cache=True)
    yield from attend(3.0)
    best = None
    for a in passants():
        route, _L = chemin(a)
        cote = (prop(a, "Cote", 0.0) or 0.0) / 100.0
        for x, y, z, i, s in obstacles.echantillons(route, 0.2, True, cote):
            d = math.hypot(x - ox, y - oy)
            if best is None or d < best[0]:
                best = (d, a, s)
    if not best or best[0] > 4.0:
        log("vue", nom, ": aucun marcheur ne passe à moins de 4 m de l'objet", best and round(best[0], 2))
        return
    log("vue", nom, ": marcheur", best[1].get_actor_label(), "passe à", round(best[0], 2), "m du centre de l'objet")
    yield from joue_vue(nom, best[1], best[2], vue)


def vue_camille(ref):
    """Le promeneur se tient sur la ligne d'un marcheur seul, 6 m devant lui ; caméra de côté ; écart et retenue relevés."""
    tous = passants()
    choix = None
    for a in sorted(tous, key=lambda b: math.hypot(corps(b).get_world_location().x - ref[0], corps(b).get_world_location().y - ref[1])):
        if len(groupe(a, tous)) > 1 or "vc_m4" not in [str(t) for t in a.get_editor_property("tags")] and ETIQ != "avant":
            continue
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        d0 = prop(a, "Dist", 0.0)
        ok = True
        for k in range(0, 9):
            sc = sp.get_scale_at_distance_along_spline((d0 + 100 * k) % L)
            if ETIQ != "avant" and max(sc.y, sc.z) < 0.9 or sc.x > 0.5:         # place pour s'écarter ; pas de zone d'arrêt (vitrine) devant
                ok = False
        dirs = [sp.get_direction_at_distance_along_spline((d0 + 100 * k) % L, unreal.SplineCoordinateSpace.WORLD) for k in (0, 4, 8)]
        if ok and all(abs(dv.x * dirs[0].x + dv.y * dirs[0].y) > 0.98 for dv in dirs):       # tout droit sur 8 m
            choix = a
            break
    if not choix:
        log("camille : aucun marcheur seul avec de la place sur 8 m tout droit")
        return
    a = choix
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    d0 = prop(a, "Dist", 0.0)
    cote = prop(a, "Cote", 0.0) or 0.0
    pt = sp.get_location_at_distance_along_spline((d0 + 650) % L, unreal.SplineCoordinateSpace.WORLD)
    f = sp.get_direction_at_distance_along_spline((d0 + 650) % L, unreal.SplineCoordinateSpace.WORLD)
    r = unreal.Vector(-f.y, f.x, 0.0)
    yaw = math.degrees(math.atan2(-f.y, -f.x))
    p = pion()
    va(pt.x + r.x * cote, pt.y + r.y * cote, pt.z + 100.0, yaw)
    yield from attend(0.3)
    mi = sp.get_location_at_distance_along_spline((d0 + 400) % L, unreal.SplineCoordinateSpace.WORLD)
    # caméra : derrière Camille (par-dessus son épaule, face au marcheur qui arrive), sinon de côté ; ligne de vue dégagée
    pc = p.get_actor_location()
    vise = unreal.Vector(mi.x, mi.y, mi.z + 110)
    c = None
    for av, lat, h in ((320, 70, 200), (320, -70, 200), (450, 0, 260), (0, 420, 220), (0, -420, 220), (150, 300, 230), (150, -300, 230)):
        q = unreal.Vector(pc.x + f.x * av + r.x * lat, pc.y + f.y * av + r.y * lat, pt.z + h)
        if visible(q, vise) and visible(q, unreal.Vector(pc.x, pc.y, pc.z + 40)):
            c = q
            break
    c = c or unreal.Vector(pc.x + f.x * 320, pc.y + f.y * 320, pt.z + 200)
    pose_camera(c, vise)
    regle_dist(groupe(a, tous), d0)
    trace, t0, k = [], time.time(), 0
    caps = (1.5, 3.0, 4.2, 5.5)
    dmin = 1e9
    v = prop(a, "Vitesse", 100.0) or 100.0
    dprec, tprec = prop(a, "Dist", 0.0) or 0.0, time.time()
    while time.time() - t0 < 10.0:
        l = corps(a).get_world_location()
        dcur, tcur = prop(a, "Dist", 0.0) or 0.0, time.time()
        dD = dcur - dprec
        if dD < -0.5 * L:
            dD += L
        retenue = max(0.0, min(1.0, 1.0 - dD / max(v * (tcur - tprec), 1e-3))) if tcur > tprec else 0.0
        dprec, tprec = dcur, tcur
        pl = p.get_actor_location()
        dd = math.hypot(l.x - pl.x, l.y - pl.y)
        dmin = min(dmin, dd)
        x, y, z = m(l)
        do, ob = OBS.plus_proche(x, y, z)
        try:
            etat = json.loads(unreal.VCFouleSousSysteme.etat_groupe(monde(), a))
        except Exception:
            etat = {}
        etat["en_marche"] = bool(prop(a, "EnMarche", True))
        trace.append([round(time.time() - t0, 2), round(dd), round(ecart_de(a), 1), round(retenue, 2), round(dcur), round(do, 2), ob.nom if ob else None, etat])
        if k < len(caps) and time.time() - t0 >= caps[k]:
            yield from capture(f"m4_camille_{ETIQ}_{k}.png")
            k += 1
        yield
    ecarts = [t[2] for t in trace]
    mes["camille"] = {"acteur": a.get_actor_label(), "distance_min_cm": round(dmin), "ecart_max_cm": round(max(ecarts, key=abs), 1) if ecarts else 0,
                      "retenue_max": max((t[3] for t in trace), default=0), "objet_le_plus_proche_min_m": min((t[5] for t in trace), default=None), "trace": trace}
    log("camille", {k_: v for k_, v in mes["camille"].items() if k_ != "trace"})


def scenario():
    global OBS
    OBS = obstacles.Obstacles(EXPORT, RACINE / "out" / "vieux_carre" / "city.json")
    log("objets solides :", len(OBS.liste))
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
    try:
        import ciel
        if ciel.lit_nuit(monde()) >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    yield from attend(3.0)
    try:
        mes["vcfoule_depart"] = json.loads(unreal.VCFouleSousSysteme.bilan(monde()))
    except Exception as e:
        mes["vcfoule_depart"] = "absent : " + str(e)[:80]
    log("VCFoule :", mes["vcfoule_depart"])
    if "temps" not in SEULEMENT:
        pass
    elif ETIQ == "avant":
        yield from segment("base", MESURE)
    else:
        cmd("vc.foule.evitement 1")
        yield from segment("evitement", MESURE)
        cmd("vc.foule.evitement 0")
        yield from segment("sans_evitement", MESURE)
        cmd("vc.foule.evitement 1")
        yield from segment("evitement_2", MESURE)
    va(x, y, z, yaw)
    if "contacts" in SEULEMENT:
        yield from surveille("bourbon", SURVEILLE)
    for nom in ("table", "voiture"):
        if nom in SEULEMENT:
            yield from vue_objet(nom, (x, y))
    va(x, y, z, yaw)
    yield from attend(2.0)
    if "camille" in SEULEMENT:
        yield from vue_camille((x, y))
    ancien = SORTIE / f"m4_mesures_{ETIQ}.json"
    if ancien.exists() and len(SEULEMENT) < 5:            # passage partiel : on complète le relevé précédent
        av = json.loads(ancien.read_text(encoding="utf-8"))
        for k_, v_ in mes.items():
            if v_:
                av[k_] = v_
        mes.clear()
        mes.update(av)
    (SORTIE / f"m4_mesures_{ETIQ}.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    log("terminé")
    fin()


def fin():
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_m4"):
            EAS.destroy_actor(a)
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
        (SORTIE / f"m4_mesures_{ETIQ}.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
        fin()


# caméra temporaire, posée dans le monde de l'éditeur avant le jeu (copiée dans le monde du jeu), retirée à la fin
_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_m4")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
