"""Chantier M6 (suite) : collision de la promenade de la berge et portes ouvrables, vérifiées EN JEU (jeu dans l'éditeur, deux verrous) ;
voir docs/UNREAL.md, « Interactions du joueur (chantier M6) », « Portes ouvrables ».

    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen -DisablePlugins=VCReglages "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_berge_portes.py"

Sans plancher d'essai (celui de jeu_m6.py, VC_PLANCHER, n'est plus posé). Déroulé :
  berge     balayage de rayons verticaux sur toute la largeur de la berge (de la bordure de la rue au quai) autour de l'axe du square : premier
            sol touché, acteur, hauteur ; le joueur posé sur la promenade (hauteur des pieds), marche 6 m le long de la promenade, puis
            s'accoude à la rambarde la plus proche (F) et se redresse ; passants de la berge : hauteur de leurs pieds au-dessus du sol touché.
  portes    pour chaque baie essayée (VC_BAIES, défaut : le portail de la cathédrale, la porte d'angle et une porte-fenêtre du Napoléon) :
            fermée d'abord (sans animation), le joueur dehors face à la baie, F (`agir`) : main à la poignée, ouverture ; il entre et
            traverse la baie ; de l'intérieur, F : fermeture. Vues fixes de l'extérieur et de l'intérieur. Mesures : lacets des vantaux, rayon
            horizontal à 1 m au milieu de la baie (bloqué fermée, libre ouverte), écart main-poignée, passage du joueur (sa capsule a-t-elle
            franchi le plan de la baie), passants à moins de 60 cm d'un vantail fermé.
Sorties dans VC_SORTIE (défaut out/vieux_carre/unreal/captures/berge_portes) : captures PNG (converties en JPEG par planche_berge_portes.py),
berge_portes_trace.json, berge_portes_mesures.json. VC_PREMIER : attente des shaders (60 s). VC_BERGE=0 : portes seules (par exemple VC_BAIES=porte_com739).
VC_SALLES=739,555 : à la place, dans ces salles de commerces.json, le joueur essaie (F) chaque lampe et jusqu'à trois sièges ; un état et une image par essai.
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
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "berge_portes")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
BAIES = [x for x in (ENV.get("VC_BAIES") or "porte_cathedrale,porte_napoleon_angle,porte_napoleon_0_74").split(",") if x]
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
OBJETS = [unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY1, unreal.ObjectTypeQuery.OBJECT_TYPE_QUERY2]
BERGE = unreal.Vector(465.0, 38296.0, 440.0)          # rambarde de la berge dans l'axe du square (interactions.json)
SORTIE.mkdir(parents=True, exist_ok=True)
VC = unreal.VCInteractionSousSysteme

E = {"phase": "debut", "t": time.time(), "caps": [], "trace": [], "mes": {}, "gen": None, "attente": 0.0, "n_err": 0, "cams": {}}


def log(*a):
    unreal.log_warning("[jeu_berge_portes] " + " ".join(str(x) for x in a))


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


def regle(p, nom, v):
    snake = "".join("_" + c.lower() if c.isupper() else c for c in nom).lstrip("_")
    for n in (nom, snake):
        try:
            p.set_editor_property(n, v)
            return True
        except Exception:
            pass
    return False


def rayon(a, b, ign=()):
    r = unreal.SystemLibrary.line_trace_single_for_objects(monde(), a, b, OBJETS, True, list(ign), unreal.DrawDebugTrace.NONE, True)
    if r is None:
        return None
    t = r.to_tuple()          # (blocking, initial_overlap, time, distance, location, impact_point, normal, impact_normal, phys_mat, hit_actor, hit_component, ...)
    if not t[0]:
        return None
    loc, acteur = t[4], t[9]
    return {"z": round(loc.z, 1), "p": [round(loc.x), round(loc.y), round(loc.z, 1)], "acteur": acteur.get_actor_label() if acteur else None,
            "nz": round(t[7].z, 2)}


def vec(l):
    return unreal.Vector(l[0], l[1], l[2])


def corps():
    p = pion()
    for cac in p.get_components_by_class(unreal.ChildActorComponent):
        a = cac.get_editor_property("child_actor")
        if a:
            for sk in a.get_components_by_class(unreal.SkeletalMeshComponent):
                if sk.get_num_bones() > 50:
                    return sk
    return None


def pieds():
    sk = corps()
    if not sk:
        return None
    return [round(sk.get_socket_location(o).z, 1) for o in ("foot_l", "foot_r", "ball_l", "ball_r")]


def capture(nom):
    n = f"bp_{nom}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    E["caps"].append(n)


def vue(cle, pos, cible, fov=60.0):
    cam = E["cam"]
    cam.set_actor_location_and_rotation(pos, unreal.MathLibrary.find_look_at_rotation(pos, cible), False, True)
    c = cam.get_component_by_class(unreal.CameraComponent)
    if c:                                                    # déjà vu absent en cours de jeu : l'essai continue avec l'angle précédent
        c.set_editor_property("field_of_view", fov)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(cam, 0.0)


def place(pos, cap):
    p = pion()
    p.set_actor_location_and_rotation(pos, unreal.Rotator(0, 0, cap), False, True)
    unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -8, cap))
    for k in ("bCourse", "bLent", "bSprint"):
        regle(p, k, False)


def trace(etiquette, extra=None):
    s = lit_etat()
    p = pion()
    l = {"quoi": etiquette, "t": round(unreal.GameplayStatics.get_time_seconds(monde()), 2), "etat": s.get("etat"), "invite": s.get("invite"),
         "capsule": s.get("capsule"), "pieds": pieds(), "main_alpha": s.get("main_alpha"), "main_ecart": s.get("main_ecart"),
         "main_d": s.get("main_d"), "main_g": s.get("main_g"), "main_cible": s.get("main_cible"), "acc_alpha": s.get("acc_alpha"),
         "mode": s.get("mode")}
    if extra:
        l.update(extra)
    E["trace"].append(l)
    return l


# ------------------------------------------------------------------ scénario (générateur : rend le nombre de secondes à attendre)
def tj():
    """Temps du jeu (s) : les attentes du scénario se comptent en temps de jeu (les captures ralentissent l'éditeur à 0,3 fois le temps réel)."""
    return unreal.GameplayStatics.get_time_seconds(monde())


def vue_libre(c, ext, signe, cible):
    """Caméra du côté signe (+1 dehors, -1 dedans) de la baie, un peu de biais : la plus lointaine d'où l'on voit la baie sans obstacle."""
    lat = unreal.Vector(-ext.y, ext.x, 0)
    for d in (520.0, 430.0, 350.0, 280.0, 220.0):
        for l in (140.0, -140.0, 60.0, -60.0):
            pos = c + ext * (signe * d) + unreal.Vector(0, 0, 175) + lat * (signe * l)
            r = rayon(pos, cible, [pion()])
            if r is None or (r["acteur"] or "").startswith("Porte_"):
                return pos
    return c + ext * (signe * 220.0) + unreal.Vector(0, 0, 175)


def attendre_sol(q, maxi=40.0):
    """Tient le joueur au-dessus de q tant que la case du décor n'est pas chargée (rayon vers le bas qui touche quelque chose)."""
    t0 = time.time()
    while time.time() - t0 < maxi:
        r = rayon(q + unreal.Vector(0, 0, 300), q - unreal.Vector(0, 0, 300), [pion()])
        if r and r["z"] is not None and r["z"] > q.z - 250:
            return r, round(time.time() - t0, 1)
        yield 0.5
    return None, maxi


def scenario():
    mes = E["mes"]
    # ---------------- berge
    q = unreal.Vector(BERGE.x, BERGE.y - 150.0, BERGE.z)
    place(q + unreal.Vector(0, 0, 120), -90.0)
    sol, dt = yield from attendre_sol(q)
    log("berge : sol sous la promenade", sol, "après", dt, "s")
    yield 8.0                                                   # chargement des cases voisines
    # balayage : x de -60 m à +60 m (pas de 5 m), y de la bordure de la rue au quai (pas de 1 m)
    bal, defauts = [], []
    for ix in range(-12, 13):
        x = BERGE.x + ix * 500.0
        for iy in range(-52, 30):
            y = BERGE.y + iy * 100.0
            r = rayon(unreal.Vector(x, y, 2500), unreal.Vector(x, y, -400))
            bal.append({"x": round(x), "y": round(y), "r": r})
            if r is None or (r["z"] is not None and r["z"] < -3.0):
                defauts.append({"x": round(x), "y": round(y), "r": r})
    mes["balayage_berge"] = {"rayons": len(bal), "sans_sol_ou_sous_la_rue": len(defauts), "exemples": defauts[:20],
                             "z_par_y": {str(round(BERGE.y + iy * 100.0)): sorted({(b["r"] or {}).get("z") for b in bal if b["y"] == round(BERGE.y + iy * 100.0)} - {None})[:4]
                                         for iy in range(-52, 30, 4)}}
    log("balayage berge :", len(bal), "rayons,", len(defauts), "défauts")
    # Le joueur sur la promenade : pieds
    place(q + unreal.Vector(0, 0, 100), -90.0)
    yield 3.0
    l = trace("berge_pose")
    cap = l.get("capsule") or [0, 0, 0]
    mes["berge_pose"] = {"capsule_z": cap[2], "pieds_z": l["pieds"], "sol": sol, "mode": l["mode"]}
    vue("berge", unreal.Vector(q.x + 380, q.y - 420, q.z + 190), unreal.Vector(q.x, q.y, q.z + 80), 55.0)
    yield 0.5
    capture("berge_debout")
    # marche le long de la promenade (6 m vers +x)
    t0 = tj()
    zs = []
    while tj() - t0 < 5.0:
        pion().add_movement_input(unreal.Vector(1, 0, 0), 1.0, False)
        s = lit_etat()
        if s.get("capsule"):
            zs.append(s["capsule"][2])
        yield 0.0
    l = trace("berge_marche")
    mes["berge_marche"] = {"capsule_z_min": min(zs) if zs else None, "capsule_z_max": max(zs) if zs else None, "pieds_z": l["pieds"],
                           "capsule_fin": l["capsule"]}
    vue("berge2", vec(l["capsule"]) + unreal.Vector(-420, -380, 120), vec(l["capsule"]) + unreal.Vector(0, 0, -10), 55.0)
    yield 0.3
    capture("berge_marche")
    # accoudoir à la rambarde la plus proche, sans plancher d'essai
    pts = json.loads(appel("points", "rambarde", vec(l["capsule"]), 3000.0))
    ok = sorted([p for p in pts if p["ok"]], key=lambda p: p["dist"])
    mes["rambardes_utilisables_autour"] = {"recensees": len(pts), "ok": len(ok), "refus": sorted({p["raison"] for p in pts if not p["ok"]})}
    if ok:
        pt = ok[0]
        dep = vec(pt["depart"])
        place(dep - unreal.Vector(0, 260, 0) + unreal.Vector(0, 0, 100), 90.0)
        yield 2.0
        vue("rambarde", dep + unreal.Vector(300, -330, 140), dep + unreal.Vector(0, 60, 60), 55.0)
        log("viser rambarde", pt["i"], appel("viser", pt["i"]))
        t0 = tj()
        while tj() - t0 < 14.0:
            s = lit_etat()
            if s.get("etat") == "accoudee":
                break
            yield 0.2
        yield 1.5
        l = trace("accoudee", {"point": pt["i"], "lisse": lit_etat().get("lisse"), "penche": lit_etat().get("penche"), "mesure_bras": lit_etat().get("mesure_bras"),
                               "coude_g": lit_etat().get("coude_g"), "coude_d": lit_etat().get("coude_d")})
        capture("berge_accoudee")
        mes["accoudee"] = {"etat": l["etat"], "pieds_z": l["pieds"], "capsule": l["capsule"], "lisse": l.get("lisse"), "penche": l.get("penche"),
                           "coudes_au_dessus_lisse": [round(l["coude_g"][2] - l["lisse"][2], 1), round(l["coude_d"][2] - l["lisse"][2], 1)] if l.get("lisse") and l.get("coude_g") else None}
        appel("agir")
        yield 2.5
        trace("redressee")
    # passants sur la berge : pieds au-dessus du sol touché
    ps = []
    for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.Actor):
        if "Passant" not in a.get_class().get_name():
            continue
        for sk in a.get_components_by_class(unreal.SkeletalMeshComponent):
            c = sk.get_world_location()
            if abs(c.y - BERGE.y) < 4000 and abs(c.x - BERGE.x) < 8000:
                r = rayon(c + unreal.Vector(0, 0, 150), c - unreal.Vector(0, 0, 400), [a])
                ps.append({"acteur": a.get_actor_label(), "pieds": [round(c.x), round(c.y), round(c.z, 1)], "sol": r, "ecart": round(c.z - r["z"], 1) if r and r["z"] is not None else None})
            break
    mes["passants_berge"] = {"n": len(ps), "sur_promenade": sum(1 for p in ps if p["sol"] and p["sol"]["z"] and p["sol"]["z"] > 400),
                             "ecart_pieds_sol_max": max((abs(p["ecart"]) for p in ps if p["ecart"] is not None), default=None), "exemples": ps[:12]}
    log("passants berge :", json.dumps(mes["passants_berge"])[:400])
    if ps:
        sur = [p for p in ps if p["sol"] and p["sol"]["z"] and p["sol"]["z"] > 400] or ps
        c = vec(sur[0]["pieds"])
        vue("passants", c + unreal.Vector(-500, -450, 220), c + unreal.Vector(0, 0, 80), 55.0)
        yield 0.3
        capture("berge_passants")

    yield from scenario_portes(mes)


def scenario_salles(mes):
    salles = {s["id"]: s for s in json.loads((PROJET / "Data" / "commerces.json").read_text(encoding="utf-8"))["salles"]}
    for i in map(int, ENV["VC_SALLES"].split(",")):
        s, r_ = salles[i], []
        a = math.radians(s["lacet"])
        def ici(x, y, z=0.0):
            return unreal.Vector(s["origine"][0] + x * math.cos(a) - y * math.sin(a), s["origine"][1] + x * math.sin(a) + y * math.cos(a), s["origine"][2] + z)
        q = vec(s["porte"]) if len(s["porte"]) > 2 else unreal.Vector(s["porte"][0], s["porte"][1], s["origine"][2])
        q = q + (ici(0, -100) - ici(0, 0))
        place(q + unreal.Vector(0, 0, 100), s["lacet"] - 90)
        unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)
        t1 = time.time()
        while time.time() - t1 < 150 and not any(p["genre"] in ("lampe", "chaise") and abs(p["pos"][2] - s["origine"][2]) < 250
                                                 for p in json.loads(appel("points", "", ici(s["taille"][0] / 2, -s["taille"][1] / 2), 600.0))):
            yield 2.0                                                               # salle chargée, points relus
            if pion().get_actor_location().z < s["origine"][2] - 100:
                place(q + unreal.Vector(0, 0, 100), s["lacet"] - 90)
        yield 6.0
        place(q + unreal.Vector(0, 0, 100), s["lacet"] - 90)
        yield 5.0
        for genre in (ENV.get("VC_GENRES") or "lampe,banc,chaise").split(","):
            pts = [p for p in json.loads(appel("points", genre, ici(s["taille"][0] / 2, -s["taille"][1] / 2), 800.0))
                   if s["origine"][2] - 50 < p["pos"][2] < s["origine"][2] + 300]
            r_.append({"genre": genre, "points": len(pts), "raisons": sorted({p["raison"] for p in pts if not p["ok"]})})
            for n, p in enumerate(pts[:3]):
                pos = vec(p["pos"])
                la = math.radians(p["lacet"])
                essais = [pos + unreal.Vector(math.cos(la + b) * d, math.sin(la + b) * d, 0) for d in (95.0, 130.0) for b in (0, .8, -.8, 1.6, -1.6, 3.1)]
                p2 = None
                for e in essais:
                    e.z = s["origine"][2] + 100
                    cap = math.degrees(math.atan2(pos.y - e.y, pos.x - e.x))
                    place(e, cap)
                    yield 1.0
                    c = pion().get_actor_location()
                    if math.hypot(c.x - e.x, c.y - e.y) > 40 or min(pieds() or [0]) > s["origine"][2] + 25:      # repoussée, ou perchée sur un meuble
                        continue
                    p2 = next((k for k in json.loads(appel("points", genre, pos, 5.0)) if k["ok"]), None)
                    if p2:
                        break
                if not p2:
                    r_.append({"genre": genre, "i": p["i"], "refus": [k["raison"] for k in json.loads(appel("points", genre, pos, 5.0))][:1]})
                    continue
                vue("salle", ici(s["taille"][0] / 2, -s["taille"][1] / 2, 190) if n % 2 else e + (e - pos) * 1.2 + unreal.Vector(0, 0, 70), pos + unreal.Vector(0, 0, 20), 75.0)
                yield 2.0
                invite = lit_etat().get("invite")
                capture(f"{i}_{genre}{n}_avant")
                yield 1.0
                appel("viser", p2["i"])
                t0 = tj()
                while genre != "lampe" and tj() - t0 < 14.0 and lit_etat().get("etat") != "assise":
                    yield 0.2
                yield 2.5
                l = lit_etat()
                r_.append({"genre": genre, "i": p2["i"], "invite": invite, "etat": l.get("etat"), "invite_apres": l.get("invite"), "pieds": pieds(), "sol": s["origine"][2]})
                capture(f"{i}_{genre}{n}_apres")
                yield 1.0
                appel("viser", p2["i"]) if genre == "lampe" else appel("agir")
                yield 5.0
                r_[-1]["etat_fin"] = lit_etat().get("etat")
        mes.setdefault("salles", {})[i] = r_
        log("salle", i, json.dumps(r_, ensure_ascii=False)[:1500])


def scenario_portes(mes):
    for nom in BAIES:
        b = baie(nom)
        if not b:
            log("baie inconnue", nom)
            mes.setdefault("portes", {})[nom] = {"erreur": "inconnue"}
            continue
        c = vec(b["centre"])
        v0 = b["vantaux"][0]
        e2 = vec(v0["charniere"])
        # extérieur : de la poignée intérieure vers l'extérieure (vantail fermé)
        appel("porte", nom, False, True)
        place(c + unreal.Vector(0, 0, 400), 0.0)
        yield from attendre_sol(c + unreal.Vector(0, 0, 20))
        yield 4.0
        unreal.GameplayStatics.get_player_controller(monde(), 0).set_view_target_with_blend(pion(), 0.0)      # les salles se chargent autour de la caméra
        if nom.startswith("porte_com"):                        # commerces et appartements : la salle se charge à l'approche
            t1 = time.time()
            while time.time() - t1 < 120 and "poignee_ext" not in baie(nom)["vantaux"][0]:
                yield 1.0
            log(nom, "salle présente après", round(time.time() - t1), "s ; le joueur en", pion().get_actor_location().to_tuple())
            yield 1.0
            appel("porte", nom, False, True)
            yield 1.0
        b = baie(nom)
        v0 = b["vantaux"][0]
        pe, pi = vec(v0["poignee_ext"]), vec(v0["poignee_int"])
        ext = unreal.Vector(pe.x - pi.x, pe.y - pi.y, 0.0)
        ext = ext * (1.0 / max(ext.length(), 1e-3))
        cap_dedans = math.degrees(math.atan2(-ext.y, -ext.x))
        r_ = {"centre": b["centre"], "exterieur": [round(ext.x, 3), round(ext.y, 3)]}
        # rayon horizontal à 1 m au milieu de la baie, fermée
        h = unreal.Vector(0, 0, 100) + unreal.Vector(-ext.y, ext.x, 0) * 30.0     # à 1 m du seuil, 30 cm à côté du joint des vantaux
        r_["rayon_fermee"] = rayon(c + h + ext * 120, c + h - ext * 120, [pion()])
        dehors = c + ext * 72.0
        place(dehors + unreal.Vector(0, 0, 100), cap_dedans)
        yield 2.5
        cam_ext = vue_libre(c, ext, 1.0, c + unreal.Vector(0, 0, 140))
        cam_int = vue_libre(c, ext, -1.0, c + unreal.Vector(0, 0, 140))
        vue("ext", cam_ext, c + unreal.Vector(0, 0, 140))
        yield 0.5
        trace(nom + "_fermee")
        r_["invite_dehors"] = lit_etat().get("invite")
        capture(nom + "_1_fermee_dehors")
        appel("agir")
        t0 = tj()
        k = 0
        for dt_cap, et in ((0.4, "2_main"), (1.1, "3_ouverture"), (2.6, "4_ouverte_dehors")):
            while tj() - t0 < dt_cap:
                trace(nom + "_ouvre")
                yield 0.0
            capture(nom + "_" + et)
        l = trace(nom + "_ouverte")
        r_["main_ecart_cm"] = l.get("main_ecart")
        bo = baie(nom)
        r_["lacets_ouverte"] = [(v["nom"], v.get("lacet"), v["lacet_ouvert"], v["p"]) for v in bo["vantaux"]]
        r_["rayon_ouverte"] = rayon(c + h + ext * 120, c + h - ext * 120, [pion()])
        # collision du vantail ouvert : rayon vers le battant
        vb = bo["vantaux"][0]
        bat = vec(vb["battant"])
        ch = vec(vb["charniere"]) + unreal.Vector(0, 0, 100)
        mil = (bat + ch) * 0.5
        nrm = unreal.Vector(-(bat.y - ch.y), bat.x - ch.x, 0)
        nrm = nrm * (1.0 / max(nrm.length(), 1e-3))
        r_["rayon_sur_vantail_ouvert"] = rayon(mil + nrm * 60, mil - nrm * 60, [pion()])
        # elle entre
        t0 = tj()
        zs = []
        while tj() - t0 < 3.2:
            pion().add_movement_input(unreal.Vector(-ext.x, -ext.y, 0), 0.6, False)
            if tj() - t0 > 1.0 and "5" not in r_:
                r_["5"] = True
                capture(nom + "_5_passage")
            yield 0.0
        l = trace(nom + "_dedans")
        cc = vec(l["capsule"])
        r_["passage_cm_au_dela_du_plan"] = round(-((cc.x - c.x) * ext.x + (cc.y - c.y) * ext.y), 1)
        # de l'intérieur : se retourne, revient à 1,1 m, ferme
        dedans = c - ext * 100.0
        place(unreal.Vector(dedans.x, dedans.y, cc.z), math.degrees(math.atan2(ext.y, ext.x)))
        yield 1.5
        vue("int", cam_int, c + unreal.Vector(0, 0, 140))
        yield 0.4
        r_["invite_dedans"] = lit_etat().get("invite")
        capture(nom + "_6_ouverte_dedans")
        appel("agir")
        t0 = tj()
        for dt_cap, et in ((1.0, "7_fermeture"), (2.8, "8_fermee_dedans")):
            while tj() - t0 < dt_cap:
                trace(nom + "_ferme")
                yield 0.0
            capture(nom + "_" + et)
        bf = baie(nom)
        r_["lacets_fermee"] = [(v["nom"], v.get("lacet"), v["lacet_ferme"], v["p"], v["bloque"]) for v in bf["vantaux"]]
        r_["rayon_refermee"] = rayon(c + h - ext * 120, c + h + ext * 120, [pion()])
        r_.pop("5", None)
        # passants près d'un vantail fermé (ils ne passent pas les portes : rails du trottoir)
        prox = []
        for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.Actor):
            if "Passant" not in a.get_class().get_name():
                continue
            for sk in a.get_components_by_class(unreal.SkeletalMeshComponent):
                p_ = sk.get_world_location()
                d = math.hypot(p_.x - c.x, p_.y - c.y)
                if d < 400:
                    prox.append(round(d))
                break
        r_["passants_a_moins_de_4m"] = sorted(prox)
        mes.setdefault("portes", {})[nom] = r_
        log(nom, json.dumps(r_)[:600])
        # remet l'état par défaut
        appel("porte", nom, nom in ("porte_cathedrale", "porte_napoleon_angle"), True)
    return


# ------------------------------------------------------------------ boucle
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
        cam.tags = ["VC_bp"]
        LES.editor_set_game_view(True)
        E.update(phase="shaders", t=now)
    elif ph == "shaders":
        if now - E["t"] > PREMIER:
            LES.editor_request_begin_play()
            E.update(phase="jeu", t=now)
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - E["t"] > 20:
            for a in unreal.GameplayStatics.get_all_actors_of_class(monde(), unreal.CameraActor):
                if a.actor_has_tag("VC_bp"):
                    E["cam"] = a
            E.update(phase="scenario", t=now, gen=scenario_salles(E["mes"]) if ENV.get("VC_SALLES") else scenario() if ENV.get("VC_BERGE") != "0" else scenario_portes(E["mes"]), attente=0.0)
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
        (SORTIE / "berge_portes_trace.json").write_text(json.dumps(E["trace"]), encoding="utf-8")
        (SORTIE / "berge_portes_mesures.json").write_text(json.dumps(E["mes"], indent=1, ensure_ascii=False), encoding="utf-8")
        log("mesures :", json.dumps(E["mes"])[:3000])
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
