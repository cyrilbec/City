"""Vérification EN JEU du chantier M7 (quartier vivant ; voir docs/UNREAL.md, « Quartier vivant (chantier M7) »).

Jeu dans l'éditeur (deux verrous, éditeur au premier plan, Git Bash avec MSYS_NO_PATHCONV=1) :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_m7.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures/m7_vivant), VC_PREMIER (s de shaders, 45), VC_MESURE (s par segment du profileur, 15),
VC_SEULEMENT (défaut temps,ecart,hoche,signe,conversation,vitrine,groupe,promenade), VC_PAS (s entre deux images d'une séquence, 0,3).
Séquences (caméra fixe `VCCam_m7`) :
  ecart         le joueur sur la ligne d'un marcheur seul, 6,5 m devant lui ; deux passages, M7 coupé (vc.vivant 0 : comportement de M4) puis actif,
                même marcheur remis au même point ; écart, distance minimale, distance où l'écart commence ;
  hoche, signe  le joueur à 1,6 m de la ligne d'un marcheur qui arrive, tourné vers lui ; pour l'essai, tous les marcheurs le regardent
                (vc.regard.part 1) et le salut est imposé (vc.salut.hoche 1 / vc.salut.signe 1) ; caméra du côté du joueur, face au marcheur ;
  conversation  groupe de figurants en discussion le plus proche (état du greffon) : 24 s filmées, rôles et clips relevés ;
  vitrine       marcheur dont le chemin s'arrête devant une vitrine (zone d'arrêt de la spline, vitrine de regard_cibles.json à moins de 3,8 m),
                avancé à 4 m de l'arrêt, arrêt allongé à 6,5 s (TempsArret) ; caméra devant la vitrine, puis en plus serré ;
  groupe        groupe de deux ou trois marcheurs arrêté loin des vitrines : face à face, l'un parle ;
  promenade     le joueur marche 40 s rue Bourbon, réglages par défaut : passants qui s'écartent, regards, saluts, distance minimale ;
  temps         temps d'image (profileur CSV, rue Bourbon) : M7 actif, coupé (vc.vivant 0, vc.salut 0), actif.
Écrit <sortie>/m7_<séquence>_<k>.png, m7_mesures.json, m7_trace.json, m7_journal.txt, et quitte l'éditeur.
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
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "m7_vivant")
PREMIER = float(ENV.get("VC_PREMIER") or 45)
MESURE = float(ENV.get("VC_MESURE") or 15)
PAS = float(ENV.get("VC_PAS") or 0.3)
SEULEMENT = [e for e in (ENV.get("VC_SEULEMENT") or "temps,ecart,hoche,signe,conversation,vitrine,groupe,promenade").split(",") if e]
BOURBON = (-6400.0, 515.95, 190.0)
CSV_DIR = PROJET / "Saved" / "Profiling" / "CSV"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
CIBLES = json.loads((PROJET / "Data" / "regard_cibles.json").read_text(encoding="utf-8"))["cibles"]
mes = {"sequences": {}, "temps_image": {}}
if ENV.get("VC_SEULEMENT") and (SORTIE / "m7_mesures.json").exists():
    mes.update(json.loads((SORTIE / "m7_mesures.json").read_text(encoding="utf-8")))
trace = []
etat = {"gen": None, "attente": 0.0, "fin": False, "seq": None, "erreurs": 0, "marche": None, "suivi": None}


def log(*a):
    ligne = "[jeu_m7] " + " ".join(str(x) for x in a)
    unreal.log_warning(ligne)
    with open(SORTIE / "m7_journal.txt", "a", encoding="utf-8") as f:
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


def va(x, y, z, yaw, cache=False):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, yaw))
    p.set_actor_hidden_in_game(cache)


def camera(pos, vise, fov=50.0):
    w = monde()
    cams = [a for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.CameraActor.static_class()) if a.get_actor_label().startswith("VCCam_m7")]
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
    try:
        r = unreal.SystemLibrary.line_trace_single(monde(), a, b, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pion()] + list(ignorer), unreal.DrawDebugTrace.NONE, True)
        return not (r[0] if isinstance(r, (tuple, list)) else r)
    except Exception:
        return True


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


def tete(sk):
    for n in ("Bip01-Head", "Bip01_Head", "Bip01 Head"):
        try:
            if sk.get_bone_index(n) >= 0:
                return sk.get_socket_location(n)
        except Exception:
            pass
    return sk.get_world_location() + unreal.Vector(0, 0, 160)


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


def ecart_de(a):
    """Écart latéral (cm, + à droite) du corps par rapport à sa place sans évitement."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    s = (prop(a, "Dist", 0.0) + (prop(a, "Avance", 0.0) or 0.0)) % L
    p = sp.get_location_at_distance_along_spline(s, unreal.SplineCoordinateSpace.WORLD)
    f = sp.get_direction_at_distance_along_spline(s, unreal.SplineCoordinateSpace.WORLD)
    r = unreal.Vector(-f.y, f.x, 0.0)
    c = corps(a).get_world_location()
    return (c.x - p.x) * r.x + (c.y - p.y) * r.y - (prop(a, "Cote", 0.0) or 0.0)


# ------------------------------------------------------------------ séquences
def seq_ecart():
    """Le joueur sur la ligne d'un marcheur seul : M7 coupé puis actif, même marcheur, même départ."""
    p0 = pion().get_actor_location()
    choix = None
    for a in proches((p0.x, p0.y)):
        if not seul(a) or "vc_m4" not in tags(a) or not droit(a, 9):
            continue
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        d0 = prop(a, "Dist", 0.0)
        if all(max(sp.get_scale_at_distance_along_spline((d0 + 100 * k) % L).y, sp.get_scale_at_distance_along_spline((d0 + 100 * k) % L).z) >= 1.0 for k in range(9)):
            choix = a
            break
    if not choix:
        log("ecart : aucun marcheur seul, tout droit, avec de la place")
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
    mi = sp.get_location_at_distance_along_spline((d0 + 400) % L, unreal.SplineCoordinateSpace.WORLD)
    camp = unreal.Vector(pt.x + r.x * cote, pt.y + r.y * cote, pt.z + 100.0)
    vise = unreal.Vector(mi.x, mi.y, mi.z + 110)
    c = None
    for av, lat, h in ((320, 70, 200), (320, -70, 200), (450, 0, 260), (0, 420, 220), (0, -420, 220), (150, 300, 230), (150, -300, 230)):
        q = unreal.Vector(camp.x + f.x * av + r.x * lat, camp.y + f.y * av + r.y * lat, pt.z + h)
        if libre(q, vise) and libre(q, unreal.Vector(camp.x, camp.y, camp.z + 40)):
            c = q
            break
    c = c or unreal.Vector(camp.x + f.x * 320, camp.y + f.y * 320, pt.z + 200)
    res = {"marcheur": a.get_actor_label(), "passages": {}}
    for passe, val in (("m4", 0), ("m7", 1)):
        cmd(f"vc.vivant {val}")
        va(camp.x, camp.y, camp.z, yaw)
        yield 0.4
        camera(c, vise, 70.0)
        regle_dist([a], d0)
        etat["seq"] = f"ecart_{passe}"
        mes["sequences"][etat["seq"]] = {"marcheur": a.get_actor_label(), "captures": []}
        t0 = time.time()
        tr, dmin, debut, k = [], 1e9, None, 0
        caps = (1.5, 3.0, 4.2, 5.5)
        while time.time() - t0 < 10.0:
            l = corps(a).get_world_location()
            pl = pion().get_actor_location()
            dd = math.hypot(l.x - pl.x, l.y - pl.y)
            e = ecart_de(a)
            dmin = min(dmin, dd)
            if debut is None and abs(e) > 10:
                debut = dd
            eg = js(unreal.VCFouleSousSysteme.etat_groupe, a)
            tr.append([round(time.time() - t0, 2), round(dd), round(e, 1), eg.get("retenue"), eg.get("cause"), eg.get("ecarte_joueur")])
            if k < len(caps) and time.time() - t0 >= caps[k]:
                capture(f"m7_ecart_{passe}_{k}", {"distance_cm": round(dd), "ecart_cm": round(e, 1)})
                k += 1
            yield 0.0
        res["passages"][passe] = {"distance_min_cm": round(dmin), "ecart_max_cm": round(max((t[2] for t in tr), key=abs), 1),
                                  "distance_debut_ecart_cm": round(debut) if debut else None, "retenue_max": max((t[3] or 0 for t in tr), default=0), "trace": tr}
        log("ecart", passe, {k_: v for k_, v in res["passages"][passe].items() if k_ != "trace"})
        etat["seq"] = None
    cmd("vc.vivant 1")
    mes["sequences"]["ecart"] = res


def seq_salut(nom):
    """Un marcheur qui arrive vers le joueur, qui le regarde ; le salut (hochement ou signe) est imposé pour l'essai."""
    cmd("vc.regard.part 1")
    cmd(f"vc.salut.hoche {1 if nom == 'hoche' else 0}")
    cmd(f"vc.salut.signe {1 if nom == 'signe' else 0}")
    deja = []
    for essai in range(4):
        p0 = pion().get_actor_location()
        a = None
        for b in proches((p0.x, p0.y)):
            if b.get_name() in deja or not seul(b) or not prop(b, "EnMarche", True) or not droit(b, 10):
                continue
            if nom == "signe" and any(t == "vc_objet=telephone" or t.startswith("vc_objet=sac") or t.startswith("vc_objet=cabas") for t in tags(b)):
                continue
            a = b
            break
        if a is None:
            log(nom, ": aucun marcheur adapté")
            break
        deja.append(a.get_name())
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        d0 = prop(a, "Dist", 0.0)
        cote = prop(a, "Cote", 0.0) or 0.0
        av = 750.0
        pt = sp.get_location_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
        f = sp.get_direction_at_distance_along_spline((d0 + av) % L, unreal.SplineCoordinateSpace.WORLD)
        r = unreal.Vector(-f.y, f.x, 0.0)
        s = 1.0
        for s in (1.0, -1.0):
            cx, cy = pt.x + r.x * (cote + s * 160.0), pt.y + r.y * (cote + s * 160.0)
            if libre(unreal.Vector(pt.x, pt.y, pt.z + 120), unreal.Vector(cx, cy, pt.z + 120)):
                break
        # tournée vers le point de la ligne 4 m en amont : le marcheur arrive devant elle
        amont = sp.get_location_at_distance_along_spline((d0 + av - 400) % L, unreal.SplineCoordinateSpace.WORLD)
        yaw = math.degrees(math.atan2(amont.y - cy, amont.x - cx))
        va(cx, cy, pt.z + 100.0, yaw)
        yield 0.4
        # caméra : du côté du joueur, un peu après lui et en retrait, qui suit le marcheur qui arrive (son visage et son bras ; le joueur de dos
        # au bord du cadre)
        depuis = unreal.Vector(pt.x + f.x * 300 + r.x * (cote + s * 230.0), pt.y + f.y * 300 + r.y * (cote + s * 230.0), pt.z + 170)
        vise = unreal.Vector(pt.x - f.x * 230 + r.x * cote, pt.y - f.y * 230 + r.y * cote, pt.z + 140)
        camera(depuis, vise, 34.0)
        regle_dist([a], d0)
        unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
        seqn = f"{nom}{'' if essai == 0 else '_' + str(essai)}"
        etat["seq"] = seqn
        mes["sequences"][seqn] = {"marcheur": a.get_actor_label(), "captures": []}
        v = prop(a, "Vitesse", 120.0) or 120.0
        duree = av / v + 3.0
        k, t0 = 0, time.time()
        etat["suivi"] = a
        while time.time() - t0 < duree:
            rg = regard()
            mine = [c for c in rg.get("passants") or [] if c.get("acteur") == a.get_actor_label()]
            h = tete(mesh(a))
            camera(depuis, unreal.Vector(h.x, h.y, h.z - 45), 34.0)
            capture(f"m7_{seqn}_{k:02d}", {"coup": mine[0] if mine else None, "cible": (rg.get("cible") or {}).get("nom")})
            k += 1
            yield PAS
        etat["suivi"] = None
        rg = regard()
        mes["sequences"][seqn]["saluts"] = rg.get("saluts")
        mes["sequences"][seqn]["historique"] = rg.get("historique")
        ok = any(a.get_actor_label() in h and ("hochement" in h if nom == "hoche" else "signe" in h) for h in rg.get("saluts") or [])
        mes["sequences"][seqn]["salue"] = ok
        log(seqn, ": marcheur", a.get_actor_label(), "salue", ok, rg.get("saluts"))
        etat["seq"] = None
        if ok:
            break
        yield 1.0
    cmd("vc.regard.part 0.3")
    cmd("vc.salut.hoche 0.6")
    cmd("vc.salut.signe 0.25")


def seq_conversation():
    va(*BOURBON, 180.0)
    yield 3.0
    faits = 0
    essais = 0
    vus = []
    while faits < 2 and essais < 6:
        essais += 1
        st = vivant()
        p = pion().get_actor_location()
        convs = [c for c in st.get("conversations") or [] if 2 <= len(c["membres"]) <= 3 and c["centre"] not in vus]
        convs.sort(key=lambda c: math.hypot(c["centre"][0] - p.x, c["centre"][1] - p.y))
        if not convs:
            log("conversation : aucune près de", round(p.x), round(p.y), st.get("conversations_suivies"))
            va(BOURBON[0] - 3000 * essais, BOURBON[1], BOURBON[2], 180.0)
            yield 4.0
            continue
        c = convs[0]
        vus.append(c["centre"])
        cx, cy, cz = c["centre"]
        pos = None
        for k in range(16):
            an = math.radians(22.5 * k)
            q = unreal.Vector(cx + 380 * math.cos(an), cy + 380 * math.sin(an), cz + 170)
            if libre(q, unreal.Vector(cx, cy, cz + 150)) and not libre(q, unreal.Vector(q.x, q.y, cz - 300)):
                pos = q
                break
        if pos is None:
            continue
        # Le joueur derrière la caméra (à 7 m du groupe), caché : il ne gêne ni ne détourne personne
        bx, by = cx + (pos.x - cx) * 1.9, cy + (pos.y - cy) * 1.9
        va(bx, by, cz + 100, math.degrees(math.atan2(cy - by, cx - bx)), cache=True)
        yield 2.0
        camera(pos, unreal.Vector(cx, cy, cz + 130), 48.0)
        seqn = f"conversation_{faits}"
        etat["seq"] = seqn
        mes["sequences"][seqn] = {"centre": c["centre"], "captures": [], "roles": []}
        t0 = time.time()
        k = 0
        while time.time() - t0 < 24.0:
            st = vivant()
            moi = [x for x in st.get("conversations") or [] if x["centre"] == c["centre"]]
            mes["sequences"][seqn]["roles"].append([round(time.time() - t0, 1), moi[0]["membres"] if moi else None])
            capture(f"m7_{seqn}_{k:02d}", {"membres": moi[0]["membres"] if moi else None})
            k += 1
            yield 1.2
        st = vivant()
        moi = [x for x in st.get("conversations") or [] if x["centre"] == c["centre"]]
        orateurs = {m_[0] for _t, r in mes["sequences"][seqn]["roles"] if r for m_ in r if m_[1]}
        clips = {m_[2] for _t, r in mes["sequences"][seqn]["roles"] if r for m_ in r}
        mes["sequences"][seqn].update({"tours": moi[0]["tours"] if moi else None, "orateurs_differents": len(orateurs), "clips_differents": len(clips), "clips": sorted(clips)})
        log(seqn, ": orateurs", len(orateurs), "clips", len(clips), sorted(clips))
        etat["seq"] = None
        va(*BOURBON, 180.0)
        faits += 1
        yield 2.0


def arret_devant(a, vitrine):
    """(distance le long du chemin du prochain arrêt, point, vitrine (x, y, z, nx, ny) ou None) dans les 40 m."""
    sp = a.get_component_by_class(unreal.SplineComponent)
    L = sp.get_spline_length()
    d0 = prop(a, "Dist", 0.0)
    for k in range(6, 400, 2):
        d = (d0 + 10 * k) % L
        if sp.get_scale_at_distance_along_spline(d).x > 0.5:
            q = sp.get_location_at_distance_along_spline(d, unreal.SplineCoordinateSpace.WORLD)
            best = None
            for cb in CIBLES:
                if cb[5] > 1:
                    continue
                dx, dy = q.x - cb[0], q.y - cb[1]
                dd = math.hypot(dx, dy)
                if dd < 380 and (dx * cb[3] + dy * cb[4]) / max(dd, 1) > 0.2 and (best is None or dd < best[0]):
                    best = (dd, cb)
            if vitrine and best:
                return d, q, best[1]
            if not vitrine and not best:
                return d, q, None
            return None
    return None


def seq_arret(nom):
    """vitrine : un marcheur (seul ou en groupe) qui s'arrête devant une vitrine ; groupe : un groupe arrêté loin des vitrines."""
    va(*BOURBON, 180.0)
    yield 3.0
    tous = passants()
    p0 = pion().get_actor_location()
    faits = 0
    essais = 0
    for a in proches((p0.x, p0.y)):
        if faits >= (2 if nom == "vitrine" else 1) or essais >= 8:
            break
        g = groupe(a, tous)
        if a != g[0] or (nom == "groupe" and len(g) < 2) or not prop(a, "EnMarche", True):
            continue
        ar = arret_devant(a, nom == "vitrine")
        if not ar:
            continue
        d_arret, q, vit = ar
        sp = a.get_component_by_class(unreal.SplineComponent)
        L = sp.get_spline_length()
        if vit:
            vx, vy, vz, nx, ny, _gv = vit
            tx, ty = -ny, nx
            depuis = unreal.Vector(vx + nx * 430 + tx * 170, vy + ny * 430 + ty * 170, q.z + 165)
            if faits == 1:
                depuis = unreal.Vector(vx + nx * 300 - tx * 120, vy + ny * 300 - ty * 120, q.z + 160)
            vise = unreal.Vector(q.x, q.y, q.z + 120)
        else:
            f = sp.get_direction_at_distance_along_spline(d_arret, unreal.SplineCoordinateSpace.WORLD)
            r = unreal.Vector(-f.y, f.x, 0.0)
            depuis = None
            for lat in (380, -380, 300, -300):
                c_ = unreal.Vector(q.x + r.x * lat + f.x * 120, q.y + r.y * lat + f.y * 120, q.z + 165)
                if libre(c_, unreal.Vector(q.x, q.y, q.z + 120)):
                    depuis = c_
                    break
            vise = unreal.Vector(q.x, q.y, q.z + 120)
        essais += 1
        if depuis is None or not libre(depuis, vise, g):
            continue
        # Le joueur cachée derrière la caméra
        bx, by = q.x + (depuis.x - q.x) * 2.2, q.y + (depuis.y - q.y) * 2.2
        va(bx, by, q.z + 100, math.degrees(math.atan2(q.y - by, q.x - bx)), cache=True)
        yield 1.0
        camera(depuis, vise, 40.0 if faits == 0 else 30.0)
        v = prop(a, "Vitesse", 120.0) or 120.0
        regle_dist(g, (d_arret - 400) % L)
        for b in g:
            b.set_editor_property("TempsArret", 6.5)
        seqn = f"{nom}_{faits}"
        etat["seq"] = seqn
        mes["sequences"][seqn] = {"meneur": a.get_actor_label(), "membres": len(g), "vitrine": [round(x_, 2) for x_ in vit] if vit else None, "captures": []}
        t0 = time.time()
        k = 0
        orient = []
        while time.time() - t0 < 400.0 / v + 9.0:
            eg = js(unreal.VCFouleSousSysteme.etat_groupe, a)
            ang = []
            for b in g:
                fw = corps(b).get_forward_vector()
                l = corps(b).get_world_location()
                if vit:
                    cible = (vit[0] - l.x, vit[1] - l.y)
                else:
                    autres = [corps(o).get_world_location() for o in g if o != b]
                    cible = (sum(o.x for o in autres) / len(autres) - l.x, sum(o.y for o in autres) / len(autres) - l.y)
                n_ = math.hypot(*cible) or 1
                ang.append(round(math.degrees(math.acos(max(-1, min(1, (fw.x * cible[0] + fw.y * cible[1]) / n_)))), 1))
            orient.append([round(time.time() - t0, 2), eg.get("arret_m7"), eg.get("mode_arret"), ang, bool(prop(a, "EnMarche", True))])
            capture(f"m7_{seqn}_{k:02d}", {"arret_m7": eg.get("arret_m7"), "mode": eg.get("mode_arret"), "angles": ang})
            k += 1
            yield 0.5
        arrete = [o for o in orient if o[1]]
        mes["sequences"][seqn]["orientation"] = orient
        mes["sequences"][seqn]["arret_vu"] = bool(arrete)
        mes["sequences"][seqn]["angle_fin_arret"] = arrete[-1][3] if arrete else None
        log(seqn, ": arrêt vu", bool(arrete), "mode", arrete[-1][2] if arrete else None, "angles en fin d'arrêt", mes["sequences"][seqn]["angle_fin_arret"])
        etat["seq"] = None
        if arrete:
            faits += 1
        va(*BOURBON, 180.0)
        yield 2.0


def seq_promenade():
    va(*BOURBON, 180.0)
    vue_joueur()
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
    etat["seq"] = "promenade"
    mes["sequences"]["promenade"] = {"captures": []}
    etat["marche"] = unreal.Vector(-1, 0, 0)
    t0 = time.time()
    k = 0
    while time.time() - t0 < 40.0:
        if time.time() - t0 > 5 * k:
            capture(f"m7_promenade_{k:02d}")
            k += 1
        yield 0.2
    etat["marche"] = None
    v, r = vivant(), regard()
    mes["sequences"]["promenade"]["vivant"] = {k_: v.get(k_) for k_ in ("ecartes_joueur", "exemples_ecartes", "arretes_joueur", "faufiles_joueur", "dist_min_joueur", "dist_min_qui",
                                                                       "arrets_vitrine", "arrets_conversation", "conversations_actives", "tours_de_parole", "ms_moyen", "ms_max")}
    mes["sequences"]["promenade"]["regard"] = {k_: r.get(k_) for k_ in ("coups_d_oeil", "regards_mutuels", "hochements", "signes", "saluts", "choix")}
    log("promenade :", mes["sequences"]["promenade"]["vivant"], mes["sequences"]["promenade"]["regard"])
    etat["seq"] = None


def csv_lit(nom):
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


def segment(nom, actif):
    va(*BOURBON, 180.0)
    vue_joueur()
    cmd(f"vc.vivant {1 if actif else 0}")
    cmd(f"vc.salut {1 if actif else 0}")
    yield 3.0
    unreal.VCFouleSousSysteme.remise_a_zero_vivant(monde())
    unreal.VCFouleSousSysteme.remise_a_zero(monde())
    fichier = f"m7_{nom}"
    cmd(f"CsvProfile STARTFILE={fichier}.csv")
    cmd("CsvProfile START")
    yield MESURE
    cmd("CsvProfile STOP")
    v = vivant()
    yield 4.0
    mes["temps_image"][nom] = {"actif": actif, "csv": csv_lit(fichier), "vivant": {k: v.get(k) for k in ("ticks", "ms_moyen", "ms_max", "conversations_actives", "membres_conv", "tetes")},
                               "vcfoule": {k: v_ for k, v_ in js(unreal.VCFouleSousSysteme.bilan).items() if k in ("ms_moyen", "ms_max", "groupes")}}
    log("temps", nom, mes["temps_image"][nom]["csv"].get("FrameTime"), mes["temps_image"][nom]["vivant"])
    cmd("vc.vivant 1")
    cmd("vc.salut 1")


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
    yield 35.0
    try:
        import ciel
        if ciel.lit_nuit(monde()) >= 0.5:
            ciel.bascule(False, monde())
            log("passage de jour")
    except Exception as e:
        log("bascule de jour impossible :", str(e)[:120])
    cmd("vc.regard.journal 1")
    mes["depart"] = {k: v for k, v in vivant().items() if k != "conversations"}
    log("vivant au départ :", mes["depart"])
    if "temps" in SEULEMENT:
        yield from segment("actif", True)
        yield from segment("coupe", False)
        yield from segment("actif_2", True)
    if "ecart" in SEULEMENT:
        va(*BOURBON, 180.0)
        yield 3.0
        yield from seq_ecart()
    for nom in ("hoche", "signe"):
        if nom in SEULEMENT:
            va(*BOURBON, 180.0)
            yield 3.0
            yield from seq_salut(nom)
    if "conversation" in SEULEMENT:
        yield from seq_conversation()
    for nom in ("vitrine", "groupe"):
        if nom in SEULEMENT:
            yield from seq_arret(nom)
    if "promenade" in SEULEMENT:
        yield from seq_promenade()
    mes["fin"] = {k: v for k, v in vivant().items()}
    etat["fin"] = True


def tick(dt):
    try:
        if monde() is not None and pion() is not None:
            if etat["marche"] is not None:
                pion().add_movement_input(etat["marche"], 1.0, False)
            if etat["seq"]:
                r = regard()
                trace.append({"seq": etat["seq"], "t": round(unreal.GameplayStatics.get_time_seconds(monde()), 3), "passants": r.get("passants"),
                              "cible": (r.get("cible") or {}).get("nom"), "poids": r.get("poids")})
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
    (SORTIE / "m7_mesures.json").write_text(json.dumps(mes, indent=1, ensure_ascii=False), encoding="utf-8")
    (SORTIE / "m7_trace.json").write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")
    unreal.unregister_slate_post_tick_callback(handle)
    LES.editor_request_end_play()
    for a in EAS.get_all_level_actors():
        if a.get_actor_label().startswith("VCCam_m7"):
            EAS.destroy_actor(a)
    log("terminé")
    unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


_c = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(0, 0, 500), unreal.Rotator(0, 0, 0))
_c.set_actor_label("VCCam_m7")
_cc = _c.get_component_by_class(unreal.CameraComponent)
_cc.set_editor_property("aspect_ratio", 16.0 / 9.0)
_cc.set_editor_property("constrain_aspect_ratio", True)
handle = unreal.register_slate_post_tick_callback(tick)
