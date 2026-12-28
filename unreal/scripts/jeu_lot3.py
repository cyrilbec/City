"""Vérification EN JEU du lot 3 du quartier vivant (docs/UNREAL.md, « Quartier vivant, lot 3 ») : saluts, hochement, groupes en cercle ouvert,
figurants tournés vers leur groupe, cartons du livreur, second balayeur, coût du greffon.

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_lot3.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/lot3), VC_PREMIER (s de shaders, 45), VC_MESURE (s par segment du profileur, 15),
VC_SEULEMENT (défaut temps,saluts,hoche,groupe,figurants,livreur,balayeur,promenade), VC_NB_SALUTS (marcheurs de la série, 20),
VC_LIVREUR (rang du livreur, 0).
Chaque séquence est jouée avec le comportement de M7 (vc.vivant.lot3 0, passe « m7 ») puis le lot 3 (1, passe « lot3 »), mêmes acteurs :
  temps      rue Bourbon : coût du greffon (bilan M4, regard, vivant, métiers) et temps d'image (profileur CSV), lot 3 / M7 / lot 3 ;
  saluts     série de marcheurs seuls qui arrivent vers le joueur (1,6 m de leur ligne, tourné vers eux), réglages par défaut : part qui la
             regarde, regards croisés, saluts (taux par croisement) ;
  hoche      le même marcheur, salut imposé (vc.regard.part 1, vc.salut.hoche 1) : caméra serrée sur la tête et les épaules, images avant
             et au plus bas du hochement ; descente des yeux et des épaules mesurée sur les os (cm) ;
  groupe     un groupe de trois ou quatre marcheurs arrêté loin des vitrines (arrêt allongé) : angles entre chaque corps et le milieu des
             autres, vue d'en haut ;
  figurants  groupes de figurants en discussion près de la rue Bourbon et de la place : membres de côté ou de dos (angles) ;
  livreur    un livreur relancé au véhicule : chargement, poussée, livraison à la porte, retour ; pile (cartons) par rapport au flanc du
             véhicule et à la porte ; caméra choisie hors des murs et des objets (obstacles.py), vue dégagée ;
  balayeur   le balayeur ajouté par le lot 3 (trottoir d'une autre rue que Bourbon) : balayage, chariot (passe lot 3 seulement) ;
  promenade  le joueur marche 60 s rue Bourbon : croisements, coups d'oeil, regards croisés, saluts.
Écrit <sortie>/lot3_<séquence>_<passe>_<k>.png, lot3_mesures.json, lot3_journal.txt, et quitte l'éditeur. Puis : python unreal/scripts/planche_lot3.py.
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

SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "lot3")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MESURE = float(ENV.get("VC_MESURE") or 15)
NB_SALUTS = int(ENV.get("VC_NB_SALUTS") or 20)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "temps,saluts,hoche,groupe,figurants,livreur,balayeur,promenade").split(",") if e]
BOURBON = (-6400.0, 515.95, 190.0)
PLACE = (470.0, 27200.0, 190.0)
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
CIBLES = json.loads((PROJET / "Data" / "regard_cibles.json").read_text(encoding="utf-8"))["cibles"]
METIERS = json.loads((PROJET / "Data" / "metiers.json").read_text(encoding="utf-8"))["metiers"]
OBS = obstacles.Obstacles(RACINE / "out" / "vieux_carre" / "unreal", RACINE / "out" / "vieux_carre" / "city.json")
mes = {"sequences": {}, "temps_image": {}}
if ENV.get("VC_SEULEMENT") and (SORTIE / "lot3_mesures.json").exists():
    mes.update(json.loads((SORTIE / "lot3_mesures.json").read_text(encoding="utf-8")))
etat = {"gen": None, "attente": 0.0, "fin": False, "seq": None, "erreurs": 0, "marche": None}
PASSES = (("m7", 0), ("lot3", 1))


def log(*a):
    ligne = "[jeu_lot3] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "lot3_journal.txt", "a", encoding="utf-8") as f:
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


def vivant():
    return js(unreal.VCFouleSousSysteme.etat_vivant)


def regard():
    return js(unreal.VCFouleSousSysteme.etat_regard)


def metiers():
    return js(unreal.VCFouleSousSysteme.etat_metiers)


def un(ident):
    return next((m for m in metiers().get("metiers", []) if m["id"] == ident), None)


def va(x, y, z, yaw, cache=False):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))
    p.set_actor_hidden_in_game(cache)


def camera(pos, vise, fov=50.0):
    w = monde()
    c = next(a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.CameraActor.static_class()) if a.get_actor_label().startswith("VCCam_lot3"))
    c.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, vise), False, True)
    c.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(w, 0).set_view_target_with_blend(c, 0.0)


def vue_joueur():
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)


def capture(nom, extra=None):
    f = SORTIE / f"{nom}.png"
    ok = ss().capture_ecran(str(f))
    seq = mes["sequences"].setdefault(etat["seq"] or "?", {})
    seq.setdefault("captures", []).append({"image": f.stem, "ok": bool(ok), "t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), **(extra or {})})


def trace_libre(a, b, ignorer=()):
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()] + list(ignorer), unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return True


def trace_dist(a, b):
    """Distance (cm) du premier obstacle du moteur de a vers b (canal de visibilité, le joueur ignorée), None si rien."""
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()], unreal.DrawDebugTrace.NONE, True)
        hits = [x for x in (r if isinstance(r, (tuple, list)) else [r]) if isinstance(x, unreal.HitResult)]
        bools = [x for x in (r if isinstance(r, (tuple, list)) else [r]) if isinstance(x, bool)]
        if hits:
            h = hits[0]
            try:
                if not h.get_editor_property("blocking_hit"):
                    return None
                return float(h.get_editor_property("distance"))
            except Exception:
                pass
        if bools:
            return 0.0 if bools[0] else None
        return None
    except Exception:
        return None


def m_de(v):
    return v[0] / 100.0, -v[1] / 100.0, v[2] / 100.0


def vue_degagee(cam, cible, z_sol, garde=0.9):
    """Caméra hors des murs et des objets (obstacles.py : bâtiments de city.json, objets solides), et segment caméra -> cible libre (sauf le
    dernier `garde` m, près de la cible) ; puis les deux rayons du moteur."""
    cx, cy, _ = m_de((cam.x, cam.y, cam.z))
    tx, ty, _ = m_de((cible.x, cible.y, cible.z))
    zs = z_sol / 100.0
    if not OBS.libre(cx, cy, zs, 0.35):
        return False
    d = math.hypot(tx - cx, ty - cy)
    n = max(1, int(d / 0.1))
    for i in range(n + 1):
        t = i / n
        if d * (1 - t) < garde:
            break
        if not OBS.libre(cx + (tx - cx) * t, cy + (ty - cy) * t, zs, 0.06):
            return False
    h = trace_dist(cam, cible)
    tot = math.dist((cam.x, cam.y, cam.z), (cible.x, cible.y, cible.z))
    return h is None or h > tot - garde * 100.0


def choisit_vue(cible, z_sol, cap=None, dists=(420, 330, 520), hauts=(170, 230), ouverture=180, pas=15, garde=0.9):
    """Première position dégagée autour de la cible ; `cap` (degrés, monde) : direction préférée depuis la cible, explorée de part et d'autre
    jusqu'à `ouverture`."""
    angles = [0]
    for k in range(1, int(ouverture / pas) + 1):
        angles += [k * pas, -k * pas]
    base = cap if cap is not None else 0.0
    for d in dists:
        for h in hauts:
            for da in angles:
                a = math.radians(base + da)
                q = unreal.Vector(cible.x + d * math.cos(a), cible.y + d * math.sin(a), z_sol + h)
                if vue_degagee(q, cible, z_sol, garde):
                    return q
    return None


def passants():
    cls = unreal.load_asset("/Game/Foule/BP_Passant").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def corps(a):
    return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")


def mesh(a):
    return next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Mesh")


def prop(a, nom, defaut=None):
    try:
        return a.get_editor_property(nom)
    except Exception:
        return defaut


def tags(a):
    return [str(t) for t in a.get_editor_property("tags")]


def groupe(a, tous):
    gid = next((t for t in tags(a) if t.startswith("vc_groupe=")), None)
    return [a] if not gid else [b for b in tous if gid in tags(b)]


def seul(a):
    return not any(t.startswith("vc_groupe=") for t in tags(a))


def regle_dist(membres, d):
    for b in membres:
        b.set_editor_property("Dist", float(d))
        b.set_editor_property("Attente", 0.0)


def os_pos(sk, nom):
    for n in (nom.replace(" ", "-"), nom.replace(" ", "_"), nom):
        try:
            if sk.get_bone_index(n) >= 0:
                return sk.get_socket_location(n)
        except Exception:
            pass
    return None


def tete(sk):
    return os_pos(sk, "Bip01 Head") or sk.get_world_location() + unreal.Vector(0, 0, 160)


def droit(a, metres=10, sans_arret=True):
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    d0 = prop(a, "Dist", 0.0)
    if sans_arret and any(sp.get_scale_at_distance_along_spline((d0 + 100 * k) % L).x > 0.5 for k in range(metres + 1)):
        return False
    dirs = [sp.get_direction_at_distance_along_spline((d0 + 100 * k) % L, unreal.SplineCoordinateSpace.WORLD) for k in (0, metres // 2, metres)]
    return all(abs(dv.x * dirs[0].x + dv.y * dirs[0].y) > 0.98 for dv in dirs)


def proches(ref):
    return sorted(passants(), key=lambda b: math.hypot(corps(b).get_world_location().x - ref[0], corps(b).get_world_location().y - ref[1]))


# ------------------------------------------------------------------ croisement préparé (série des saluts, hochement)
def prepare_croisement(a, d0, av=700.0):
    """Le joueur à 1,6 m de la ligne du marcheur, `av` cm devant lui, tournée vers l'amont ; renvoie (point de la ligne, direction, droite, côté)."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    cote = prop(a, "Cote", 0.0) or 0.0
    pt = sp.get_location_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
    f = sp.get_direction_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
    r = unreal.Vector(-f.y, f.x, 0.0)
    s = 1.0
    cx = cy = 0.0
    for s in (1.0, -1.0):
        cx, cy = pt.x + r.x * (cote + s * 160.0), pt.y + r.y * (cote + s * 160.0)
        if trace_libre(unreal.Vector(pt.x, pt.y, pt.z + 120), unreal.Vector(cx, cy, pt.z + 120)) and OBS.libre(cx / 100.0, -cy / 100.0, pt.z / 100.0, 0.3):
            break
    amont = sp.get_location_at_distance_along_spline((d0 + av - 400) % L, unreal.SplineCoordinateSpace.WORLD)
    yaw = math.degrees(math.atan2(amont.y - cy, amont.x - cx))
    va(cx, cy, pt.z + 100.0, yaw)
    regle_dist([a], d0)
    return pt, f, r, s, cote


def candidats_marcheurs(n, deja=()):
    p0 = pion().get_actor_location()
    res = []
    for b in proches((p0.x, p0.y)):
        if len(res) >= n:
            break
        if b.get_name() in deja or not seul(b) or not prop(b, "EnMarche", True) or not droit(b, 9):
            continue
        res.append(b)
    return res


def seq_saluts():
    """Série de croisements de près, réglages par défaut : M7 puis lot 3, mêmes marcheurs, même départ."""
    va(*BOURBON, 180.0)
    yield 3.0
    choix = candidats_marcheurs(NB_SALUTS)
    if len(choix) < NB_SALUTS:
        va(BOURBON[0] - 4000, BOURBON[1], BOURBON[2], 180.0)
        yield 4.0
        choix += candidats_marcheurs(NB_SALUTS - len(choix), [b.get_name() for b in choix])
    departs = [(b, prop(b, "Dist", 0.0)) for b in choix]
    res = {"marcheurs": len(departs), "passes": {}}
    for passe, val in PASSES:
        cmd(f"vc.vivant.lot3 {val}")
        etat["seq"] = f"saluts_{passe}"
        lignes = []
        for a, d0 in departs:
            prepare_croisement(a, d0)
            yield 0.3
            unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
            v = prop(a, "Vitesse", 120.0) or 120.0
            t0 = time.time()
            regarde = False
            while time.time() - t0 < 700.0 / v + 2.5:
                rg = regard()
                regarde |= any(c.get("acteur") == a.get_actor_label() for c in rg.get("passants") or [])
                yield 0.1
            rg = regard()
            sal = [h for h in rg.get("saluts") or [] if a.get_actor_label() in h]
            lignes.append({"marcheur": a.get_actor_label(), "regardeur": bool(unreal.VCFouleSousSysteme.est_regardeur(a)), "coup_d_oeil": regarde,
                           "regard_croise": int(rg.get("regards_mutuels") or 0) > 0, "mutuel_face": int(rg.get("mutuels_face") or 0),
                           "salut": "signe" if any("signe" in h for h in sal) else ("hochement" if any("hochement" in h for h in sal) else None),
                           "croisements": rg.get("croisements")})
        n = len(lignes)
        resume = {"croisements": n, "coups_d_oeil": sum(x["coup_d_oeil"] for x in lignes), "regards_croises": sum(x["regard_croise"] for x in lignes),
                  "hochements": sum(x["salut"] == "hochement" for x in lignes), "signes": sum(x["salut"] == "signe" for x in lignes)}
        resume["taux_salut"] = round((resume["hochements"] + resume["signes"]) / max(n, 1), 3)
        resume["taux_salut_sur_regards_croises"] = round((resume["hochements"] + resume["signes"]) / max(resume["regards_croises"], 1), 3)
        res["passes"][passe] = {"resume": resume, "detail": lignes}
        log("saluts", passe, resume)
    cmd("vc.vivant.lot3 1")
    etat["seq"] = None
    mes["sequences"]["saluts"] = res


def seq_hoche():
    """Salut imposé (hochement) : M7 puis lot 3, même marcheur ; caméra serrée, images avant et au plus bas ; os mesurés."""
    cmd("vc.regard.part 1")
    cmd("vc.salut.hoche 1")
    cmd("vc.salut.signe 0")
    va(*BOURBON, 180.0)
    yield 3.0
    res = {}
    choix = candidats_marcheurs(6)
    a = None
    for b in choix:
        if not any(t == "vc_objet=telephone" for t in tags(b)):
            a = b
            break
    if a is None:
        log("hoche : aucun marcheur")
        return
    d0 = prop(a, "Dist", 0.0)
    res["marcheur"] = a.get_actor_label()
    for passe, val in PASSES:
        cmd(f"vc.vivant.lot3 {val}")
        for essai in range(6 if passe == "m7" else 3):
            pt, f, r, s, cote = prepare_croisement(a, d0)
            yield 0.4
            unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
            seqn = f"hoche_{passe}"
            etat["seq"] = seqn
            mes["sequences"][seqn] = {"marcheur": a.get_actor_label(), "captures": [], "essai": essai}
            v = prop(a, "Vitesse", 120.0) or 120.0
            t0 = time.time()
            courbe, pris, t_salut = [], set(), None
            sk = mesh(a)
            while time.time() - t0 < 700.0 / v + 3.0:
                rg = regard()
                mine = [c for c in rg.get("passants") or [] if c.get("acteur") == a.get_actor_label()]
                h = tete(sk)
                # caméra serrée : devant le marcheur, du côté opposé au joueur, à 2,6 m de lui, à hauteur des yeux ; tête et épaules dans le cadre
                fw = corps(a).get_forward_vector()
                lx, ly = -fw.y * (-s), fw.x * (-s)
                cam = None
                for lat, av in ((110, 240), (60, 260), (-50, 260), (150, 200)):
                    q_ = unreal.Vector(h.x + fw.x * av + lx * lat, h.y + fw.y * av + ly * lat, h.z + 5)
                    if vue_degagee(q_, h, pt.z, garde=0.5):
                        cam = q_
                        break
                cam = cam or unreal.Vector(h.x + fw.x * 240 + lx * 110, h.y + fw.y * 240 + ly * 110, h.z + 5)
                camera(cam, unreal.Vector(h.x, h.y, h.z - 12), 30.0)
                ts = mine[0].get("t_salut") if mine else None
                oeil = os_pos(sk, "Bip01 LEye") or h
                cou = os_pos(sk, "Bip01 Neck") or h
                epaule = os_pos(sk, "Bip01 L UpperArm") or h
                bassin = os_pos(sk, "Bip01 Pelvis") or h
                fx, fy = fw.x, fw.y
                courbe.append([round(time.time() - t0, 2), ts, round(oeil.z - cou.z, 2), round((oeil.x - cou.x) * fx + (oeil.y - cou.y) * fy, 2),
                               round(epaule.z - bassin.z, 2), round((epaule.x - bassin.x) * fx + (epaule.y - bassin.y) * fy, 2)])
                if mine and mine[0].get("salut") == 1 and ts is not None and ts >= 0:
                    if t_salut is None:
                        t_salut = time.time()
                    if "bas" not in pris and ts >= 0.33:
                        capture(f"lot3_hoche_{passe}_1", {"t_salut": ts, "role": "au plus bas"})
                        pris.add("bas")
                elif "avant" not in pris and mine and mine[0].get("poids", 0) > 0.6 and ts is not None and ts < 0:
                    capture(f"lot3_hoche_{passe}_0", {"role": "avant le salut (il la regarde)"})
                    pris.add("avant")
                if t_salut and time.time() - t_salut > 1.4:
                    break
                yield 0.0
            # descente mesurée : écart entre la valeur la plus basse pendant le salut et la valeur juste avant
            # moyenne des 0,8 s avant le salut (il marche : la pose oscille) contre la moyenne au plus bas (0,25 à 0,5 s du salut)
            t_deb = next((c[0] for c in courbe if c[1] is not None and c[1] >= 0), None)
            av_ = [c for c in courbe if c[1] is not None and c[1] < 0 and t_deb is not None and t_deb - 0.8 <= c[0] < t_deb]
            pdt = [c for c in courbe if c[1] is not None and 0.25 <= c[1] <= 0.5]
            mesure = None
            if av_ and pdt:
                moy = lambda L, i: sum(c[i] for c in L) / len(L)
                mesure = {"yeux_descente_cm": round(moy(av_, 2) - moy(pdt, 2), 2), "yeux_avancee_cm": round(moy(pdt, 3) - moy(av_, 3), 2),
                          "epaules_descente_cm": round(moy(av_, 4) - moy(pdt, 4), 2), "epaules_avancee_cm": round(moy(pdt, 5) - moy(av_, 5), 2),
                          "images": [len(av_), len(pdt)]}
            mes["sequences"][seqn].update({"salue": t_salut is not None, "mesure_os": mesure, "courbe": courbe})
            log(seqn, "essai", essai, "salut", t_salut is not None, mesure)
            etat["seq"] = None
            res[passe] = mesure
            if t_salut is not None and len(pris) >= 2:
                break
            yield 26.0                                    # (un passant ne la regarde qu'une fois toutes les 25 s)
        yield 26.0
    cmd("vc.regard.part 0.3")
    cmd("vc.salut.hoche 0.6")
    cmd("vc.salut.signe 0.25")
    cmd("vc.vivant.lot3 1")
    mes["sequences"]["hoche"] = res


# ------------------------------------------------------------------ groupe de trois arrêté
def arret_sans_vitrine(a):
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    d0 = prop(a, "Dist", 0.0)
    for k in range(6, 400, 2):
        d = (d0 + 10 * k) % L
        if sp.get_scale_at_distance_along_spline(d).x > 0.5:
            q = sp.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
            for cb in CIBLES:
                if cb[5] > 1:
                    continue
                dx, dy = q.x - cb[0], q.y - cb[1]
                dd = math.hypot(dx, dy)
                if dd < 380 and (dx * cb[3] + dy * cb[4]) / max(dd, 1) > 0.2:
                    return None
            return d, q
    return None


def angles_python(g):
    out = []
    for b in g:
        fw = corps(b).get_forward_vector()
        l = corps(b).get_world_location()
        autres = [corps(o).get_world_location() for o in g if o != b]
        cx, cy = sum(o.x for o in autres) / len(autres) - l.x, sum(o.y for o in autres) / len(autres) - l.y
        n_ = math.hypot(cx, cy) or 1
        out.append(round(math.degrees(math.acos(max(-1, min(1, (fw.x * cx + fw.y * cy) / n_)))), 1))
    return out


def candidats_groupes(n=6):
    res, vus = [], set()
    for lieu in (BOURBON, (BOURBON[0] - 5000, BOURBON[1], BOURBON[2]), (BOURBON[0] + 5000, BOURBON[1], BOURBON[2]), PLACE):
        va(*lieu, 180.0)
        yield 4.0
        tous = passants()
        p0 = pion().get_actor_location()
        for a in proches((p0.x, p0.y))[:200]:
            g = groupe(a, tous)
            if a != g[0] or len(g) < 3 or a.get_name() in vus or not prop(a, "EnMarche", True):
                continue
            ar = arret_sans_vitrine(a)
            if ar:
                vus.add(a.get_name())
                res.append((a, g, ar))
                if len(res) >= n:
                    return res
    return res


def joue_groupe(a, g, d_arret, q, depuis, vise, passe, val, prises=True):
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    cmd(f"vc.vivant.lot3 {val}")
    bx, by = q.x + (depuis.x - q.x) * 2.4, q.y + (depuis.y - q.y) * 2.4
    va(bx, by, q.z + 100, math.degrees(math.atan2(q.y - by, q.x - bx)), cache=True)
    yield 1.0
    camera(depuis, vise, 42.0)
    regle_dist(g, (d_arret - 400) % L)
    for b in g:
        b.set_editor_property("TempsArret", 8.0)
    seqn = f"groupe_{passe}"
    etat["seq"] = seqn
    mes["sequences"][seqn] = {"captures": [], "meneur": a.get_actor_label()}
    v = prop(a, "Vitesse", 120.0) or 120.0
    t0 = time.time()
    orient, k, vu, suivi = [], 0, None, []
    while time.time() - t0 < 400.0 / v + 10.0:
        eg = js(unreal.VCFouleSousSysteme.etat_groupe, a)
        ang = angles_python(g)
        suivi.append([round(time.time() - t0, 1), eg.get("arret_m7"), eg.get("mode_arret"), bool(prop(a, "EnMarche", True)), round(prop(a, "Dist", 0.0)), eg.get("erreur")])
        if eg.get("arret_m7"):
            vu = vu or time.time()
            st = vivant()
            mine = [x for x in st.get("groupes_angles") or [] if x.get("genre") == "arret" and x.get("meneur") == a.get_name()]
            orient.append([round(time.time() - t0, 2), ang, mine[0] if mine else None])
            if prises and k < 3 and time.time() - vu > (1.5, 4.0, 7.0)[k]:
                capture(f"lot3_groupe_{passe}_{k}", {"angles": ang})
                k += 1
        yield 0.25
    etat["seq"] = None
    mes["sequences"][seqn]["suivi"] = suivi[::4]
    fin = orient[-1][1] if orient else None
    r = {"arret_vu": bool(orient), "mode": orient and orient[-1][2] and orient[-1][2].get("rond"), "angles_fin_arret": fin,
         "dos_tourne": sum(1 for x in (fin or []) if x > 120), "detail_fin": orient[-1][2] if orient else None}
    log("groupe", passe, a.get_actor_label(), r, "suivi", suivi[::8][:12])
    return r


def seq_groupe():
    cands = yield from candidats_groupes()
    if not cands:
        log("groupe : aucun groupe de trois loin des vitrines")
        return
    res = {"essais": []}
    for a, g, (d_arret, q) in cands:
        sp = a.get_component_by_class(unreal.SplineComponent)
        vise = unreal.Vector(q.x, q.y, q.z + 100)
        f = sp.get_direction_at_distance_along_spline(d_arret, unreal.SplineCoordinateSpace.WORLD)
        cap = math.degrees(math.atan2(f.x, -f.y))                 # de côté
        depuis = choisit_vue(vise, q.z, cap, dists=(400, 330, 480), hauts=(330, 260, 190), ouverture=180, pas=20, garde=1.4)
        if depuis is None:
            log("groupe : pas de vue dégagée pour", a.get_actor_label())
            continue
        r7 = yield from joue_groupe(a, g, d_arret, q, depuis, vise, "m7", 0)
        res["essais"].append(a.get_actor_label())
        if not r7["arret_vu"]:
            yield 2.0
            continue
        yield 3.0
        r3 = yield from joue_groupe(a, g, d_arret, q, depuis, vise, "lot3", 1)
        res.update({"meneur": a.get_actor_label(), "membres": len(g), "passes": {"m7": r7, "lot3": r3}})
        break
    cmd("vc.vivant.lot3 1")
    mes["sequences"]["groupe"] = res


def seq_figurants():
    res = {}
    for passe, val in PASSES:
        cmd(f"vc.vivant.lot3 {val}")
        tous = []
        for lieu in (BOURBON, PLACE, (BOURBON[0] - 5000, BOURBON[1], BOURBON[2])):
            va(*lieu, 180.0, cache=True)
            yield 5.0
            for x in vivant().get("groupes_angles") or []:
                if x.get("genre") == "figurants" and x.get("etat") == 3 and x["meneur"] not in [y["meneur"] for y in tous]:
                    tous.append(x)          # (etat 3 : conversation animée, à moins de vc.vivant.rayon du joueur)
        angs = [a_ for x in tous for a_ in x["angles"]]
        res[passe] = {"groupes": len(tous), "membres": len(angs), "plus_de_60": sum(1 for a_ in angs if a_ > 60), "plus_de_120": sum(1 for a_ in angs if a_ > 120),
                      "tournes": vivant().get("figurants_tournes"), "exemples": [x for x in tous if any(a_ > 60 for a_ in x["angles"])][:6]}
        log("figurants", passe, {k: v for k, v in res[passe].items() if k != "exemples"})
    cmd("vc.vivant.lot3 1")
    mes["sequences"]["figurants"] = res


# ------------------------------------------------------------------ livreur
def seq_livreur():
    rang = int(ENV.get("VC_LIVREUR") or 0)
    ls = [d for d in METIERS if d["genre"] == "livreur"]
    if not ls:
        return
    d = ls[min(rang, len(ls) - 1)]
    ident = d["id"]
    porte = d["porte"]
    lp = math.radians(d["lacet_porte"])
    n_out = (-math.cos(lp), -math.sin(lp))                      # lacet_porte : vers la porte ; normale sortante : l'inverse
    ch = d["chargement"]
    x, y, z = d["chemin"][0]
    res = {"acteur": d["acteur"], "vehicule": d.get("vehicule"), "passes": {}}
    for passe, val in PASSES:
        cmd(f"vc.vivant.lot3 {val}")
        va(x + 1500, y, z + 300, 0, True)
        t0 = time.time()
        while un(ident) is None and time.time() - t0 < 30:
            yield 0.5
        yield 2.0
        unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=charge")
        etat["seq"] = f"livreur_{passe}"
        mes["sequences"][etat["seq"]] = {"captures": []}
        mesu = {"pile_min_au_flanc_cm": 1e9, "pile_min_a_la_porte_cm": 1e9, "bavette_min_a_la_porte_cm": 1e9, "pile_cachee": 0, "releves": 0}
        pris, t0 = set(), time.time()
        vues = {}
        while time.time() - t0 < 75:
            m = un(ident)
            if not m:
                yield 0.2
                continue
            ob = m.get("objets") or []
            if len(ob) >= 2:
                pp = ob[1]
                mesu["releves"] += 1
                mesu["pile_cachee"] += 0 if pp[3] else 1
                if pp[3]:
                    mesu["pile_min_au_flanc_cm"] = min(mesu["pile_min_au_flanc_cm"], math.hypot(pp[0] - ch[0], pp[1] - ch[1]))
                    # la pile s'étend 36 cm devant son origine (l'essieu), dans le sens du diable ; la bavette, 24 cm
                    if m["etape"] in ("redresse", "livre", "demi_tour", "bascule_tire"):
                        dd = (pp[0] - porte[0]) * n_out[0] + (pp[1] - porte[1]) * n_out[1]
                        mesu["pile_min_a_la_porte_cm"] = min(mesu["pile_min_a_la_porte_cm"], dd - 36.0)
                        mesu["bavette_min_a_la_porte_cm"] = min(mesu["bavette_min_a_la_porte_cm"], dd - 24.0)
            e = m["etape"]
            moment = {"charge": "charge", "pousse": "pousse", "livre": "livre", "tire": "tire"}.get(e)
            if moment and moment not in pris and (m["t"] > {"charge": 1.2, "pousse": 2.5, "livre": 2.0, "tire": 2.5}[moment]):
                ess = m.get("essieu") or m["pos"]
                cible = unreal.Vector((m["pos"][0] + ess[0]) / 2, (m["pos"][1] + ess[1]) / 2, m["pos"][2] + 85)
                if moment in ("charge",):
                    cap = math.degrees(math.atan2(ess[1] - ch[1], ess[0] - ch[0]))        # du côté opposé au véhicule
                elif moment == "livre":
                    cap = math.degrees(math.atan2(n_out[1], n_out[0])) + 35
                else:
                    cap = m["lacet"] + 90
                q = vues.get(moment) or choisit_vue(cible, m["pos"][2], cap, dists=(380, 300, 470), hauts=(175, 240), ouverture=150, pas=15)
                if q is None:
                    log("livreur : pas de vue dégagée pour", moment)
                    pris.add(moment)
                else:
                    vues[moment] = q
                    camera(q, cible, 50.0)
                    yield 0.15
                    capture(f"lot3_livreur_{passe}_{len(pris)}", {"etape": e, "moment": moment, "pile_visible": bool(ob[1][3]) if len(ob) >= 2 else None})
                    pris.add(moment)
            if "tire" in pris:
                break
            yield 0.1
        for k_ in ("pile_min_au_flanc_cm", "pile_min_a_la_porte_cm", "bavette_min_a_la_porte_cm"):
            mesu[k_] = round(mesu[k_]) if mesu[k_] < 1e8 else None
        res["passes"][passe] = mesu
        res.setdefault("vues", {})[passe] = {k: [round(v.x), round(v.y), round(v.z)] for k, v in vues.items()}
        log("livreur", passe, mesu)
        etat["seq"] = None
    cmd("vc.vivant.lot3 1")
    mes["sequences"]["livreur"] = res


def seq_balayeur():
    bs = [d for d in METIERS if d["genre"] == "balayeur"]
    res = {"balayeurs": len(bs), "noms": [d["acteur"] for d in bs]}
    if len(bs) < 2:
        log("balayeur : un seul balayeur dans metiers.json")
        mes["sequences"]["balayeur"] = res
        return
    d = bs[1]
    ident = d["id"]
    x, y, z = d["boucle"][0]
    res["acteur"] = d["acteur"]
    res["depart"] = d["boucle"][0]
    va(x + 1500, y, z + 300, 0, True)
    t0 = time.time()
    while un(ident) is None and time.time() - t0 < 30:
        yield 0.5
    etat["seq"] = "balayeur_lot3"
    mes["sequences"][etat["seq"]] = {"captures": []}
    unreal.VCFouleSousSysteme.commande_metier(monde(), ident, "etape=coups")
    for i, t in enumerate((1.0, 1.9)):
        while (un(ident) or {}).get("t", 9) < t and (un(ident) or {}).get("etape") == "coups":
            yield 0.03
        m = un(ident)
        cible = unreal.Vector(m["pos"][0], m["pos"][1], m["pos"][2] + 80)
        q = choisit_vue(cible, m["pos"][2], m["lacet"] + 60 + 60 * i, dists=(380, 300, 460), hauts=(170, 230), ouverture=150, pas=15)
        if q:
            camera(q, cible, 45.0)
            yield 0.05
            capture(f"lot3_balayeur_lot3_{i}", {"etape": m["etape"], "coup": m["coup"]})
    m = yield from attend(ident, "pousse_chariot", 60)
    if m:
        yield 1.5
        m = un(ident)
        cible = unreal.Vector(m["pos"][0], m["pos"][1], m["pos"][2] + 80)
        q = choisit_vue(cible, m["pos"][2], m["lacet"] + 70, dists=(420, 330), hauts=(180, 240), ouverture=150, pas=15)
        if q:
            camera(q, cible, 45.0)
            yield 0.15
            capture("lot3_balayeur_lot3_2", {"etape": m["etape"]})
    e = un(ident) or {}
    res["etat"] = {k: e.get(k) for k in ("etape", "passes", "pos")}
    etat["seq"] = None
    mes["sequences"]["balayeur"] = res


def attend(ident, etape, maxi=60.0):
    t0 = time.time()
    while time.time() - t0 < maxi:
        m = un(ident)
        if m and m["etape"] == etape:
            return m
        yield 0.1
    return None


# ------------------------------------------------------------------ promenade, temps
def seq_promenade():
    res = {}
    for passe, val in PASSES:
        cmd(f"vc.vivant.lot3 {val}")
        va(*BOURBON, 180.0)
        vue_joueur()
        yield 3.0
        unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
        etat["seq"] = f"promenade_{passe}"
        mes["sequences"][etat["seq"]] = {"captures": []}
        p0 = pion().get_actor_location()
        etat["marche"] = unreal.Vector(-1, 0, 0)
        yield 60.0
        etat["marche"] = None
        p1 = pion().get_actor_location()
        r = regard()
        res[passe] = {k: r.get(k) for k in ("croisements", "coups_d_oeil", "regards_mutuels", "mutuels_face", "hochements", "signes", "saluts")}
        res[passe]["parcours_m"] = round(math.hypot(p1.x - p0.x, p1.y - p0.y) / 100.0, 1)
        c = max(1, r.get("croisements") or 0)
        res[passe]["taux_salut_par_croisement"] = round(((r.get("hochements") or 0) + (r.get("signes") or 0)) / c, 3)
        log("promenade", passe, res[passe])
        etat["seq"] = None
    cmd("vc.vivant.lot3 1")
    mes["sequences"]["promenade"] = res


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


def segment(nom, val):
    va(*BOURBON, 180.0)
    vue_joueur()
    cmd(f"vc.vivant.lot3 {val}")
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
    unreal.VCFouleSousSysteme.remise_a_zero_metiers(monde())
    fichier = f"lot3_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    etat["marche"] = unreal.Vector(-1, 0, 0)                     # Le joueur marche : regards et saluts tournent
    yield MESURE
    etat["marche"] = None
    cmd("CsvProfile STOP")
    b, v, r, m = js(unreal.VCFouleSousSysteme.bilan), vivant(), regard(), metiers()
    yield 4.0
    tot = sum(float(x.get("ms_moyen") or 0) for x in (b, v, r))
    mes["temps_image"][nom] = {"lot3": val, "csv": csv_lit(fichier), "ms": {"evitement": b.get("ms_moyen"), "regard": r.get("ms_moyen"), "vivant": v.get("ms_moyen"),
                                                                           "metiers": m.get("ms_moyen"), "total_hors_metiers": round(tot, 3)},
                               "max": {"evitement": b.get("ms_max"), "regard": r.get("ms_max"), "vivant": v.get("ms_max"), "metiers": m.get("ms_max")}}
    log("temps", nom, mes["temps_image"][nom]["ms"], mes["temps_image"][nom]["csv"].get("FrameTime"))
    cmd("vc.vivant.lot3 1")


def scenario():
    yield 1.0
    LES.editor_set_game_view(True)
    log("attente des shaders", PREMIER, "s")
    yield PREMIER
    LES.editor_request_begin_play()
    while pion() is None or ss() is None:
        yield 1.0
    yield 8.0
    va(*BOURBON, 180.0)
    yield 30.0
    try:
        import ciel
        if ciel.lit_nuit(monde()) >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    mes["depart"] = {"metiers": {k: metiers().get(k) for k in ("serveurs", "livreurs", "balayeurs")}, "balayeurs_json": [d["acteur"] for d in METIERS if d["genre"] == "balayeur"]}
    log("départ :", mes["depart"])
    if "temps" in SEULEMENT:
        yield from segment("lot3", 1)
        yield from segment("m7", 0)
        yield from segment("lot3_2", 1)
    for nom, f in (("saluts", seq_saluts), ("hoche", seq_hoche), ("groupe", seq_groupe), ("figurants", seq_figurants), ("livreur", seq_livreur),
                   ("balayeur", seq_balayeur), ("promenade", seq_promenade)):
        if nom in SEULEMENT:
            try:
                yield from f()
            except Exception:
                import traceback
                log("ERREUR dans", nom, traceback.format_exc().replace("\n", " | "))
                etat["marche"] = None
            (SORTIE / "lot3_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    etat["fin"] = True


def tick(dt):
    try:
        if monde() is not None and pion() is not None and etat["marche"] is not None:
            pion().add_movement_input(etat["marche"], 1.0, False)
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
    (SORTIE / "lot3_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_lot3"):
            EAS.destroy_actor(a)
    log("terminé")
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_lot3")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
