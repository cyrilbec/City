"""Vérification EN JEU du lot 2 de l'évitement (voir docs/UNREAL.md, « Évitement, lot 2 ») : croisements face à face, écart anticipé, voitures qui
voient les piétons et Camille, serveur qui s'écarte, densité de la rue Bourbon, distance minimale à Camille.

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_lot2.py"
Variables : VC_ETIQ (étiquette des fichiers, « avant » : foule placée avant le lot 2, « apres »), VC_SORTIE (défaut
out/vieux_carre/unreal/captures/lot2), VC_PREMIER (s de shaders, 45), VC_MESURE (s par segment du profileur, 15), VC_RELEVE (s de relevé, 25),
VC_SEULEMENT (défaut densite,temps,releve,face,croise,voiture,camille_voiture,serveur,promenade).
Chaque séquence de comportement est jouée deux fois, avec l'ancien comportement (vc.foule.lot2 0) puis le nouveau (1), mêmes acteurs, même départ :
  densite        rue Bourbon, trois points : marcheurs chargés, à moins de 30 m de Camille ; deux vues (lot2_bourbon_<étiquette>_<k>) ;
  temps          temps d'image (profileur CSV) et coût du greffon, rue Bourbon : lot 2, ancien, lot 2 ;
  releve         rue Bourbon puis rue de Chartres, VC_RELEVE s, Camille immobile à l'écart : traversées entre passants (corps à moins de 40 cm),
                 frôlements (50 cm), distance de début d'écart face à face, sorties de blocage, contacts marcheur-objet (obstacles.py),
                 voitures arrêtées pour un piéton ;
  face           deux marcheurs seuls remis face à face (7 m chacun) là où le trottoir est étroit : distance minimale entre eux, qui cède ;
  croise         la même chose là où il y a de la place : distance à laquelle l'écart commence ;
  voiture        un marcheur qui traverse la chaussée devant une voiture recalée pour arriver 1,2 s après lui ;
  camille_voiture  Camille debout sur la voie, 25 m devant une voiture ;
  serveur        Camille marche vers un serveur sur son trajet (comme jeu_m7_metiers.py) ;
  promenade      Camille marche 40 s rue Bourbon : distance minimale à un marcheur (corps affiché) et sa géométrie.
Toute la durée, l'état des métiers est relevé deux fois par seconde (lot2_metiers_trace.json, même format que m7m_trace.json :
python tools/verif_metiers.py <fichier>). Écrit <sortie>/lot2_<séquence>_<passe>_<k>.png, lot2_mesures_<étiquette>.json, lot2_journal_<étiquette>.txt.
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
import obstacles  # noqa: E402

EXPORT = RACINE / "out" / "vieux_carre" / "unreal"
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures" / "lot2")
ETIQ = ENV.get("VC_ETIQ") or "apres"
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MESURE = float(ENV.get("VC_MESURE") or 15)
RELEVE = float(ENV.get("VC_RELEVE") or 25)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "densite,temps,releve,face,croise,voiture,camille_voiture,serveur,promenade").split(",") if e]
BOURBON = (-6400.0, 515.95, 190.0)
CHARTRES = None           # trouvé au passage : une rue avec voitures et marcheurs
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
METIERS = json.loads((PROJET / "Data" / "metiers.json").read_text(encoding="utf-8"))["metiers"]
mes = {"etiquette": ETIQ, "sequences": {}, "temps_image": {}, "releve": {}, "densite": {}}
trace_m = []
etat = {"gen": None, "attente": 0.0, "fin": False, "seq": None, "erreurs": 0, "marche": None, "vmarche": 1.0, "releve_m": 0.0}
OBS = None


def log(*a):
    ligne = "[jeu_lot2] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / f"lot2_journal_{ETIQ}.txt", "a", encoding="utf-8") as f:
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


def js(f, *a):
    try:
        return json.loads(f(monde(), *a))
    except Exception as e:
        return {"erreur": str(e)[:120]}


def bilan():
    return js(unreal.VCFouleSousSysteme.bilan)


def lot2(v):
    cmd(f"vc.foule.lot2 {v}")
    cmd(f"vc.foule.voitures {v}")


def va(x, y, z, yaw, cache=False):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))
    p.set_actor_hidden_in_game(cache)


def camera(pos, vise, fov=50.0):
    w = monde()
    cams = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.CameraActor.static_class()) if a.get_actor_label().startswith("VCCam_lot2")]
    c = cams[0]
    c.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, vise), False, True)
    c.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(w, 0).set_view_target_with_blend(c, 0.0)


def vue_joueur():
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)


def capture(nom, extra=None):
    f = SORTIE / f"{nom}.png"
    ok = ss().capture_ecran(str(f))
    seq = mes["sequences"].setdefault(etat["seq"] or "?", {})
    seq.setdefault("captures", []).append({"image": f.name, "ok": bool(ok), "t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), **(extra or {})})


def libre(a, b, ignorer=()):
    """Segment de caméra hors des murs et des objets solides (obstacles.py : les murs des bâtiments n'arrêtent pas les rayons du moteur)."""
    if OBS is not None:
        sol = (b.z - 110.0) / 100.0
        for k in range(13):
            t = k / 12.0
            x, y = (a.x + (b.x - a.x) * t) / 100.0, -(a.y + (b.y - a.y) * t) / 100.0
            d, ob = OBS.plus_proche(x, y, sol)
            if ob is not None and d < (0.35 if k == 0 else 0.05):
                return False
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()] + list(ignorer), unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return True


def classe(nom):
    return unreal.load_asset(f"/Game/Foule/{nom}").generated_class()


def passants():
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), classe("BP_Passant")))


def voitures():
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), classe("BP_Voiture")))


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
    return not any(t.startswith("vc_groupe=") for t in tags(a))


def xy(v):
    return (v.x, v.y)


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def m(v):
    return (v.x / 100.0, -v.y / 100.0, v.z / 100.0)


def echantillons(a, pas=100.0):
    """Points (x, y, distance, direction) de toute la spline d'un acteur."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    res = []
    d = 0.0
    while d < L:
        p = sp.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
        f = sp.get_direction_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
        res.append((p.x, p.y, d, f.x, f.y, p.z))
        d += pas
    return res, L, sp


def au(sp, d, L):
    p = sp.get_location_at_distance_along_spline(d % L, unreal.SplineCoordinateSpace.WORLD)
    return (p.x, p.y, p.z)


def regle(a, d):
    a.set_editor_property("Dist", float(d))
    a.set_editor_property("Attente", 0.0)


def place_camera(c, f, z, lat=520.0):
    """Caméra de côté sur le point c (direction f du croisement) : libre de murs, sinon plus haut et en biais."""
    r = (-f[1], f[0])
    vise = unreal.Vector(c[0], c[1], z + 110)
    for lt, av, h in ((lat, 0, 180), (-lat, 0, 180), (lat * 0.8, 250, 260), (-lat * 0.8, 250, 260), (lat * 0.6, -300, 330), (-lat * 0.6, -300, 330), (0, 650, 420)):
        q = unreal.Vector(c[0] + r[0] * lt + f[0] * av, c[1] + r[1] * lt + f[1] * av, z + h)
        if libre(q, vise):
            return q, vise
    return unreal.Vector(c[0] + r[0] * lat, c[1] + r[1] * lat, z + 500), vise


# ------------------------------------------------------------------ densité et relevés
def seq_densite():
    etat["seq"] = "densite"
    res = []
    for k, (dx, yaw) in enumerate(((0.0, 180.0), (-6000.0, 0.0), (6000.0, 180.0))):
        va(BOURBON[0] + dx, BOURBON[1], BOURBON[2], yaw)
        vue_joueur()
        yield 6.0
        p = pion().get_actor_location()
        ps = passants()
        pres = [a for a in ps if dist(xy(corps(a).get_world_location()), xy(p)) < 3000]
        b = bilan()
        res.append({"lieu": [round(p.x), round(p.y)], "marcheurs_charges": len(ps), "a_moins_de_30_m": len(pres), "groupes": b.get("groupes"), "figurants": b.get("figurants")})
        if k < 2:
            capture(f"lot2_bourbon_{ETIQ}_{k}", res[-1])
        log("densité", res[-1])
    mes["densite"] = {"points": res, "a_moins_de_30_m": sum(r["a_moins_de_30_m"] for r in res)}
    etat["seq"] = None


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
                res[col] = {"mediane": round(v[len(v) // 2], 2), "p95": round(v[int(len(v) * .95)], 2)}
    return res


def segment(nom, v):
    va(*BOURBON, 180.0)
    vue_joueur()
    lot2(v)
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    fichier = f"lot2_{ETIQ}_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    yield MESURE
    cmd("CsvProfile STOP")
    b = bilan()
    yield 4.0
    mes["temps_image"][nom] = {"lot2": v, "csv": csv_lit(fichier), "vcfoule": {k: b.get(k) for k in ("ms_moyen", "ms_max", "groupes", "marcheurs", "voitures")}}
    log("temps", nom, mes["temps_image"][nom])


def releve(lieu, pos, v):
    """Camille immobile (cachée) : traversées, frôlements, début d'écart, contacts avec les objets pendant RELEVE s."""
    va(pos[0], pos[1], pos[2], 90.0, cache=True)
    vue_joueur()
    lot2(v)
    yield 4.0
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    ps = passants()
    contacts, n, pires, t0, tn = 0, 0, {}, time.time(), 0.0
    arr_v = []
    while time.time() - t0 < RELEVE:
        if time.time() >= tn:
            tn = time.time() + 0.25
            for a in ps:
                try:
                    x, y, z = m(corps(a).get_world_location())
                except Exception:
                    continue
                n += 1
                d, ob = OBS.plus_proche(x, y, z)
                if ob is not None and d < obstacles.RAYON_CORPS:
                    contacts += 1
                    pires.setdefault(ob.nom, round(d, 2))
            arr_v.append(bilan().get("voitures_arretees_pietons", 0))
        yield 0.0
    b = bilan()
    r = {"lot2": v, "marcheurs": len(ps), "releves": n, "contacts_objets": contacts, "objets": pires,
         "bilan": {k: b.get(k) for k in ("groupes", "marcheurs", "traversees", "frolements", "dist_min_paire", "debut_ecart_face", "sorties_de_blocage", "gardes", "cedes", "reculs", "profils",
                                         "impasses", "ms_moyen", "ms_max", "arretes_par", "gap_min_voiture", "voitures", "heurts", "heurts_camille", "exemples_impasses")},
         "voitures_arretees_pietons_max": max(arr_v or [0])}
    mes["releve"][f"{lieu}_{v}"] = r
    log("relevé", lieu, v, r)
    va(pos[0], pos[1], pos[2], 90.0, cache=False)


# ------------------------------------------------------------------ croisements face à face
def cherche_paires(etroit):
    """Paires de marcheurs qui se voient l'un l'autre en face (VCFouleSousSysteme.croisements), à 6,5-9 m : (a, b, place, distance)."""
    cr = js(unreal.VCFouleSousSysteme.croisements).get("croisements", [])
    par = {}
    for a_, b_, fd, pg, pd, *rest in cr:
        par[a_] = (b_, fd, pg + pd, abs(rest[-1]))
    noms = {a.get_name(): a for a in passants()}
    res = []
    for a_, (b_, fd, pl, _la) in par.items():
        if a_ < b_ and par.get(b_, (None,))[0] == a_ and 550 < fd < 1000 and a_ in noms and b_ in noms and min(par[a_][3], par[b_][3]) < 50:      # presque sur la même ligne
            res.append((noms[a_], noms[b_], pl + par[b_][2], fd))
    res = [r for r in res if (r[2] < 2 * 75 if etroit else r[2] > 2 * 100)]
    res.sort(key=lambda r: r[2] if etroit else -r[2])
    return res


def joue_paire(nom, r, v, da, db):
    a, b, place, fd = r
    lot2(v)
    regle(a, da)
    regle(b, db)
    yield 0.05
    pa, pb = xy(corps(a).get_world_location()), xy(corps(b).get_world_location())
    c = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, corps(a).get_world_location().z)
    n = math.hypot(pb[0] - pa[0], pb[1] - pa[1]) or 1.0
    f = ((pb[0] - pa[0]) / n, (pb[1] - pa[1]) / n)
    cpos, vise = place_camera(c, f, c[2] - 90)
    camera(cpos, vise, 62.0)
    etat["seq"] = f"{nom}_{v}"
    mes["sequences"][etat["seq"]] = {"a": a.get_actor_label(), "b": b.get_actor_label(), "place_cm": round(place), "distance_depart_cm": round(fd), "captures": []}
    t0 = time.time()
    tr, dmin, debut, k, deja_min, d = [], 1e9, None, 0, False, n
    while time.time() - t0 < 11.0:
        pa, pb = xy(corps(a).get_world_location()), xy(corps(b).get_world_location())
        d = dist(pa, pb)
        ea, eb = js(unreal.VCFouleSousSysteme.etat_groupe, a), js(unreal.VCFouleSousSysteme.etat_groupe, b)
        if debut is None and (abs(ea.get("ecart", 0) or 0) > 8 or abs(eb.get("ecart", 0) or 0) > 8):
            debut = d
        dmin = min(dmin, d)
        tr.append([round(time.time() - t0, 2), round(d), ea.get("ecart"), eb.get("ecart"), ea.get("ecart_cible"), eb.get("ecart_cible"), ea.get("retenue"), eb.get("retenue"),
                   ea.get("cede"), eb.get("cede"), ea.get("recule"), eb.get("recule"), ea.get("profil"), eb.get("profil"), ea.get("face_dist"), ea.get("cause"), eb.get("cause")])
        seuils = (600, 350, 180)
        if k < len(seuils) and d < seuils[k]:
            capture(f"lot2_{nom}_{v}_{k}", {"distance_cm": round(d)})
            k += 1
        elif k >= 3 and not deja_min and d > dmin + 30:
            capture(f"lot2_{nom}_{v}_3", {"distance_cm": round(d), "dmin": round(dmin)})
            deja_min = True
        yield 0.0
    if not deja_min:
        capture(f"lot2_{nom}_{v}_3", {"distance_cm": round(d), "dmin": round(dmin)})
    s = mes["sequences"][etat["seq"]]
    s.update({"distance_min_cm": round(dmin), "debut_ecart_cm": round(debut) if debut else None, "trace": tr,
              "cede": any(t[8] or t[9] for t in tr), "recul": any(t[10] or t[11] for t in tr), "profil": any(t[12] or t[13] for t in tr)})
    log(nom, v, {k_: v_ for k_, v_ in s.items() if k_ not in ("trace", "captures")})
    etat["seq"] = None


def seq_paire(nom, etroit):
    paires = []
    for dx in (0.0, -5000.0, 5000.0, -10000.0, 10000.0):
        va(BOURBON[0] + dx, BOURBON[1], BOURBON[2], 180.0, cache=True)      # Camille cachée, au milieu de la rue
        lot2(1)
        t0 = time.time()
        while time.time() - t0 < 20.0 and not paires:
            paires = cherche_paires(etroit)
            yield 0.2
        if paires:
            break
    if not paires:
        mes["sequences"][nom] = {"erreur": "aucune paire"}
        log(nom, "aucune paire")
        return
    r = paires[0]
    a, b = r[0], r[1]
    da, db = prop(a, "Dist"), prop(b, "Dist")
    log(nom, "paire", a.get_actor_label(), b.get_actor_label(), "place", round(r[2]), "distance", round(r[3]))
    for v in (0, 1):
        yield from joue_paire(nom, r, v, da, db)
        yield 0.5
    lot2(1)
    va(*BOURBON, 180.0, cache=False)


# ------------------------------------------------------------------ voitures
def seq_voiture():
    """Une voiture qui freine pour un marcheur sur sa trajectoire (VCFouleSousSysteme.croisements) : quatre vues de côté en 3 s."""
    noms_v = None
    trouve = None
    for dx, dy in ((0.0, 0.0), (-2500.0, 3500.0), (-2500.0, -3500.0), (3000.0, 4000.0), (-9000.0, 3500.0), (6000.0, 0.0)):
        va(BOURBON[0] + dx, BOURBON[1] + dy, BOURBON[2] + 200, 180.0, cache=True)
        lot2(1)
        t0 = time.time()
        while time.time() - t0 < 25.0 and not trouve:
            for nv, gap, ret, qui in js(unreal.VCFouleSousSysteme.croisements).get("voitures", []):
                if qui >= 0 and 250 < gap < 900 and ret < 0.5:
                    noms_v = noms_v or {v.get_name(): v for v in voitures()}
                    v = noms_v.get(nv)
                    if v is not None and (js(unreal.VCFouleSousSysteme.etat_voiture, v).get("vitesse") or 0) > 200:
                        trouve = v
                        break
            yield 0.1
        if trouve:
            break
    if not trouve:
        mes["sequences"]["voiture"] = {"erreur": "aucune voiture qui freine pour un piéton"}
        log("voiture : aucune")
        return
    v = trouve
    pv = corps(v).get_world_location()
    global CHARTRES
    CHARTRES = (pv.x, pv.y, pv.z + 100)
    fv = corps(v).get_forward_vector()
    # derrière et au-dessus de la voiture, vers l'avant : la voiture et le piéton devant elle
    cpos = unreal.Vector(pv.x - fv.x * 650 - fv.y * 150, pv.y - fv.y * 650 + fv.x * 150, pv.z + 380)
    camera(cpos, unreal.Vector(pv.x + fv.x * 700, pv.y + fv.y * 700, pv.z + 60), 66.0)
    etat["seq"] = "voiture_1"
    mes["sequences"][etat["seq"]] = {"voiture": v.get_actor_label(), "captures": []}
    t0, tr_, kk = time.time(), [], 0
    while time.time() - t0 < 7.0:
        e = js(unreal.VCFouleSousSysteme.etat_voiture, v)
        tr_.append([round(time.time() - t0, 2), e.get("gap"), e.get("vitesse"), e.get("retenue"), e.get("qui")])
        if kk < 4 and time.time() - t0 > [0.2, 1.2, 2.2, 4.5][kk]:
            capture(f"lot2_voiture_1_{kk}", {"gap_cm": e.get("gap"), "vitesse": e.get("vitesse"), "retenue": e.get("retenue")})
            kk += 1
        yield 0.0
    arr = [t for t in tr_ if t[2] is not None and t[2] < 20 and any(u[2] and u[2] > 100 for u in tr_ if u[0] < t[0])]   # arrêtée après avoir roulé (0 est une vitesse)
    mes["sequences"][etat["seq"]].update({"arret": bool(arr), "gap_a_l_arret_cm": arr[0][1] if arr else None, "trace": tr_})
    log("voiture", {k_: v_ for k_, v_ in mes["sequences"][etat["seq"]].items() if k_ not in ("trace", "captures")})
    etat["seq"] = None
    vue_joueur()
    va(*BOURBON, 180.0, cache=False)


def seq_camille_voiture():
    va(*BOURBON, 180.0)
    yield 3.0
    p0 = xy(pion().get_actor_location())
    vs = sorted([v for v in voitures() if "caleche" not in v.get_actor_label().lower()], key=lambda v: dist(xy(corps(v).get_world_location()), p0))
    choix = None
    for v in vs[:80]:
        spv = v.get_component_by_class(unreal.SplineComponent)
        Lv = spv.get_spline_length()
        for dv in [Lv * j / 12.0 for j in range(12)]:
            dirs = [spv.get_direction_at_distance_along_spline((dv + 100 * k) % Lv, unreal.SplineCoordinateSpace.WORLD) for k in range(0, 34, 3)]
            pm = au(spv, dv + 1200, Lv)                      # pas d'autre voiture sur les lieux : elle s'arrêterait derrière et non pour Camille
            if any(o is not v and dist(xy(corps(o).get_world_location()), pm[:2]) < 4500.0 for o in vs):
                continue
            if all(abs(x.x * dirs[0].x + x.y * dirs[0].y) > 0.97 for x in dirs):
                choix = (v, spv, Lv, dv)
                break
        if choix:
            break
    if not choix:
        mes["sequences"]["camille_voiture"] = {"erreur": "aucune voiture en ligne droite"}
        log("camille_voiture : aucune voiture en ligne droite")
        return
    v, spv, Lv, dv = choix
    ev = js(unreal.VCFouleSousSysteme.etat_voiture, v)
    demi = ev.get("demi_long", 230.0) or 230.0
    for passe in (1, 0):                                     # le nouveau comportement d'abord : à la seconde passe, la file formée derrière la voiture peut la gêner
        lot2(passe)
        q = au(spv, dv + 2800, Lv)
        f = spv.get_direction_at_distance_along_spline((dv + 2800) % Lv, unreal.SplineCoordinateSpace.WORLD)
        regle(v, dv)
        va(q[0], q[1], q[2] + 100, math.degrees(math.atan2(-f.y, -f.x)))
        yield 0.3
        regle(v, dv)
        cpos, vise = place_camera(au(spv, dv + 2300, Lv), (f.x, f.y), q[2], 750.0)
        camera(cpos, vise, 62.0)
        etat["seq"] = f"camille_voiture_{passe}"
        mes["sequences"][etat["seq"]] = {"voiture": v.get_actor_label(), "captures": []}
        t0, tr_, kk = time.time(), [], 0
        while time.time() - t0 < 24.0:
            pv = xy(corps(v).get_world_location())
            fv_ = corps(v).get_forward_vector()
            pc = xy(pion().get_actor_location())
            av = (pc[0] - pv[0]) * fv_.x + (pc[1] - pv[1]) * fv_.y - demi
            e = js(unreal.VCFouleSousSysteme.etat_voiture, v)
            tr_.append([round(time.time() - t0, 2), round(av), e.get("vitesse"), e.get("retenue"), e.get("reprend")])
            if kk < 3 and time.time() - t0 > [4.0, 8.0, 20.0][kk]:
                capture(f"lot2_camille_voiture_{passe}_{kk}", {"avant_cm": round(av), "vitesse": e.get("vitesse")})
                kk += 1
            yield 0.0
        arr = [t for t in tr_ if t[2] is not None and t[2] < 20 and any(u[2] and u[2] > 100 for u in tr_ if u[0] < t[0])]   # arrêtée après avoir roulé (0 est une vitesse)
        # décélération : plus forte baisse de vitesse sur 0,3 s
        dec = 0.0
        for i in range(len(tr_)):
            for j in range(i + 1, len(tr_)):
                if tr_[j][0] - tr_[i][0] >= 0.3:
                    dec = max(dec, ((tr_[i][2] or 0) - (tr_[j][2] or 0)) / (tr_[j][0] - tr_[i][0]))
                    break
        mes["sequences"][etat["seq"]].update({"arret_a_cm": arr[0][1] if arr else None, "deceleration_max_cm_s2": round(dec), "trace": tr_})
        log("camille_voiture", passe, {k_: v_ for k_, v_ in mes["sequences"][etat["seq"]].items() if k_ not in ("trace", "captures")})
        etat["seq"] = None
    lot2(1)


# ------------------------------------------------------------------ serveur (jeu_m7_metiers.py, croisement)
def un(ident):
    e = js(unreal.VCFouleSousSysteme.etat_metiers)
    r = next((m_ for m_ in e.get("metiers", []) if m_["id"] == ident), None)
    if r is None and not etat.get(f"absent_{ident}"):
        etat[f"absent_{ident}"] = True
        log("métier", ident, "absent (pas encore chargé) :", str(e)[:200])
    return r


def attend_etape(ident, etape, maxi=60.0):
    t0 = time.time()
    while time.time() - t0 < maxi:
        m_ = un(ident)
        if m_ and m_["etape"] == etape:
            return m_
        yield 0.2
    return None


def seq_serveur():
    serveurs = [d for d in METIERS if d["genre"] == "serveur"]
    if not serveurs:
        return
    # le serveur du rapport M7 (rang 0) : marges étroites près d'une poubelle
    d = serveurs[int(ENV.get("VC_SERVEUR") or 0)]
    ident = d["id"]
    for passe in (0, 1):
        lot2(passe)
        px, py, pz = d["porte"]
        x0, y0, z0 = d["tables"][0]["chemin"][len(d["tables"][0]["chemin"]) // 2]      # près de ses tables : qu'il soit chargé
        va(x0, y0, z0 + 100, 0, True)
        t0 = time.time()
        while un(ident) is None and time.time() - t0 < 30.0:
            yield 0.5
        unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=aller")
        m_ = yield from attend_etape(ident, "aller", 20)
        t = d["tables"][(m_ or {}).get("table", 0)]["chemin"]
        unreal.VCFouleSousSysteme.remise_a_zero_metiers(monde())
        k = int(len(t) * 0.75) % len(t)
        x, y, z = t[k]
        x2, y2, _ = t[k - 3]
        yaw = math.degrees(math.atan2(y2 - y, x2 - x))
        va(x, y, z + 100, yaw)
        yield 0.5
        etat["seq"] = f"serveur_{passe}"
        mes["sequences"][etat["seq"]] = {"acteur": d["acteur"], "captures": []}
        dmin, t0, parti, pris, tr_ = 1e9, time.time(), False, 0, []
        etat["marche"] = None
        while time.time() - t0 < 18.0:
            m_ = un(ident)
            if not m_:
                break
            p = pion().get_actor_location()
            dc = math.hypot(m_["pos"][0] - p.x, m_["pos"][1] - p.y)
            dmin = min(dmin, dc)
            tr_.append([round(time.time() - t0, 2), round(dc), m_["etape"], m_["ecart"], m_["retenue"], m_.get("cede"), m_.get("recule")])
            if not parti and dc < 900 and m_["etape"] in ("aller", "retour"):
                etat["marche"] = unreal.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
                etat["vmarche"] = 0.6
                parti = True
            if etat["marche"] is not None and dc < 150:
                etat["marche"] = None
            if pris < 4 and dc < 330 and time.time() - etat.get("dern_cap", 0) > 0.8:
                mx, my = (m_["pos"][0] + p.x) / 2, (m_["pos"][1] + p.y) / 2
                l = math.radians(yaw)
                camera(unreal.Vector(mx - math.sin(l) * 520, my + math.cos(l) * 520, m_["pos"][2] + 190), unreal.Vector(mx, my, m_["pos"][2] + 90), 55.0)
                yield 0.15
                capture(f"lot2_serveur_{passe}_{pris}", {"dist_camille": round(dc), "etape": m_["etape"], "ecart": m_["ecart"], "retenue": m_["retenue"], "cede": m_.get("cede")})
                etat["dern_cap"] = time.time()
                pris += 1
            yield 0.1
        etat["marche"] = None
        m_ = un(ident) or {}
        mes["sequences"][etat["seq"]].update({"dist_min_cm": round(dmin), "ecartes": m_.get("ecartes"), "arrets": m_.get("arrets"), "reculs": m_.get("reculs"),
                                              "ecart_max": max((abs(t_[3] or 0) for t_ in tr_), default=0), "trace": tr_})
        log("serveur", passe, {k_: v_ for k_, v_ in mes["sequences"][etat["seq"]].items() if k_ not in ("trace", "captures")})
        etat["seq"] = None
        vue_joueur()
    lot2(1)


def seq_promenade():
    for passe in (0, 1):
        lot2(passe)
        va(*BOURBON, 180.0)
        vue_joueur()
        yield 3.0
        unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
        unreal.VCFouleSousSysteme.remise_a_zero(monde())
        etat["seq"] = f"promenade_{passe}"
        mes["sequences"][etat["seq"]] = {"captures": []}
        etat["marche"] = unreal.Vector(-1, 0, 0)
        etat["vmarche"] = 1.0
        yield 40.0
        etat["marche"] = None
        vv, b = js(unreal.VCFouleSousSysteme.etat_vivant), bilan()
        mes["sequences"][etat["seq"]].update({"vivant": {k_: vv.get(k_) for k_ in ("ecartes_camille", "arretes_camille", "faufiles_camille", "dist_min_camille", "dist_min_qui", "dist_min_detail")},
                                              "bilan": {k_: b.get(k_) for k_ in ("traversees", "frolements", "dist_min_paire", "gardes", "cedes", "reculs", "debut_ecart_face", "heurts", "heurts_camille")}})
        log("promenade", passe, mes["sequences"][etat["seq"]])
        etat["seq"] = None
    lot2(1)


def scenario():
    global OBS
    OBS = obstacles.Obstacles(EXPORT, RACINE / "out" / "vieux_carre" / "city.json")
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
    mes["depart"] = bilan()
    log("bilan au départ :", mes["depart"])
    if "densite" in SEULEMENT:
        yield from seq_densite()
    if "temps" in SEULEMENT:
        yield from segment("lot2", 1)
        yield from segment("ancien", 0)
        yield from segment("lot2_bis", 1)
        lot2(1)
    if "voiture" in SEULEMENT:
        yield from seq_voiture()
    if "releve" in SEULEMENT:
        for v in (0, 1):
            yield from releve("bourbon", BOURBON, v)
        if CHARTRES:
            for v in (0, 1):
                yield from releve("traversee", CHARTRES, v)
        lot2(1)
    if "face" in SEULEMENT:
        yield from seq_paire("face", True)
    if "croise" in SEULEMENT:
        yield from seq_paire("croise", False)
    if "camille_voiture" in SEULEMENT:
        yield from seq_camille_voiture()
    if "serveur" in SEULEMENT:
        yield from seq_serveur()
    if "promenade" in SEULEMENT:
        yield from seq_promenade()
    mes["fin"] = bilan()
    etat["fin"] = True


def tick(dt):
    try:
        if monde() is not None and pion() is not None:
            if etat["marche"] is not None:
                pion().add_movement_input(etat["marche"], etat["vmarche"], False)
            if time.time() >= etat["releve_m"]:
                etat["releve_m"] = time.time() + 0.5
                e = js(unreal.VCFouleSousSysteme.etat_metiers)
                p = pion().get_actor_location()
                trace_m.append({"t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), "seq": etat["seq"], "camille": [round(p.x), round(p.y), round(p.z)],
                                "metiers": [{k: m_[k] for k in ("id", "genre", "etape", "pos", "lacet", "essieu", "inclinaison", "mode", "objets")} for m_ in e.get("metiers", [])]})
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
    (SORTIE / f"lot2_mesures_{ETIQ}.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    (SORTIE / f"lot2_metiers_trace_{ETIQ}.json").write_text(json.dumps(trace_m, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_lot2"):
            EAS.destroy_actor(a)
    log("terminé")
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_lot2")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
