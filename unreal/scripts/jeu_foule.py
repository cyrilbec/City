"""Jeu dans l'éditeur (PIE) : captures de la foule et mesure des images par seconde, sans rien optimiser.

Prendre les verrous (projet, carte graphique : voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_foule.py"
    (sous Git Bash : MSYS_NO_PATHCONV=1 ; l'éditeur doit rester au premier plan)

Variables d'environnement : VC_EXPORT (dossier de l'export, défaut out/vieux_carre/unreal), VC_SORTIE (images, défaut <export>/captures),
VC_LIEUX (liste « nom,nom », défaut bourbon,bourbon_est,jackson,jackson_nord), VC_ATTENTE (s de calme avant chaque capture, défaut 12),
VC_MESURE (s de mesure des images par seconde, défaut 10), VC_PREMIER (s avant de lancer le jeu, shaders, défaut 45), VC_RES (défaut 1600x900).
Écrit <sortie>/foule_<lieu>.png et <sortie>/foule_mesures.json, puis quitte l'éditeur.
Contrôle du comportement : au premier lieu, relève les positions de quelques passants et voitures à deux instants, puis place le promeneur
devant un passant et vérifie qu'il s'arrête (écrit dans le journal, lignes « [jeu_foule] ») ; groupes (D9) : écart entre membres d'un même
`vc_groupe` et nombre de passants à l'arrêt devant une vitrine ou au hasard (leur clip d'attente avance, ils comptent donc parmi « avancent ») ;
voitures (V9) : caisses qui se chevauchent et voitures arrêtées derrière une autre.
"""
import json
import math
import os
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
EXPORT = Path(ENV.get("VC_EXPORT") or PROJET.parent.parent / "out" / "vieux_carre" / "unreal")
SORTIE = Path(ENV.get("VC_SORTIE") or EXPORT / "captures")
ATTENTE = float(ENV.get("VC_ATTENTE") or 12)
MESURE = float(ENV.get("VC_MESURE") or 10)
PREMIER = float(ENV.get("VC_PREMIER") or 45)
RES = ENV.get("VC_RES") or "1600x900"
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
SORTIE.mkdir(parents=True, exist_ok=True)
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"            # où le moteur écrit les images demandées par nom simple
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)


# Vues libres autour de la fontaine du square Jackson (centre UE 471, 24070 cm ; la cathédrale est vers -Y, le fleuve vers +Y) : x, y, z, lacet, tangage
LIBRES = {"fontaine": (1450.0, 24950.0, 120.0, -148.0, -4.0), "fontaine_dessus": (471.0, 25400.0, 1100.0, -90.0, -52.0),
          "fontaine_cote": (-900.0, 23700.0, 120.0, 12.0, -4.0), "fontaine_nord": (471.0, 22700.0, 120.0, 90.0, -4.0),
          "fontaine_s": (-100.0, 24400.0, 120.0, -30.0, -3.0), "fontaine_e": (1150.0, 24070.0, 120.0, 180.0, -3.0)}
# vue de côté et d'en haut (V10) : le bassin et les marcheurs qui le contournent, vus de 4 m de haut
for _n in ("fontaine_haut", "fontaine_haut_b", "fontaine_haut_c"):
    LIBRES[_n] = (-450.0, 24600.0, 420.0, -28.0, -14.0)
for _n in ("fontaine_marche", "fontaine_marche_b", "fontaine_marche_c"):          # même vue ; la première prépare les marcheurs (prepare_marche)
    LIBRES[_n] = (-450.0, 24600.0, 120.0, -28.0, -3.0)
FONTAINE = (471.0, 24070.0)
RAYON_MARCHE = float(ENV.get("VC_RAYON_MARCHE") or 650.0)          # cm : chemins qui passent à moins de cette distance du centre de la fontaine
NB_MARCHE = int(ENV.get("VC_NB_MARCHE") or 6)


def lieu(nom):
    """(x, y, z cm du promeneur, lacet) d'après les points de vue de cameras.json."""
    if nom in LIBRES:
        return LIBRES[nom][:4]
    c = CAMS[{"bourbon": "nuit", "bourbon_est": "nuit", "jackson": "square", "jackson_nord": "square", "cathedrale": "cathedrale"}[nom]]["unreal"]
    x, y, z = c["lieu_cm"]
    yaw = c["rotation_deg"]["yaw"]
    if nom in ("bourbon_est", "jackson_nord"):
        yaw += 180.0 if nom == "bourbon_est" else 0.0
    return x, y, 120.0, yaw


LIEUX = [v for v in (ENV.get("VC_LIEUX") or "bourbon,bourbon_est,jackson").split(",") if v]
etat = {"i": -1, "phase": "debut", "t": time.time(), "dts": [], "mesures": {}, "controle": False}


def log(*a):
    ligne = "[jeu_foule] " + " ".join(str(x) for x in a)
    unreal.log(ligne)
    with open(SORTIE / "foule_journal.txt", "a", encoding="utf-8") as f:                   # le journal de l'éditeur est écrasé par la session suivante
        f.write(time.strftime("%H:%M:%S ") + ligne + "\n")


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    return unreal.GameplayStatics.get_player_pawn(w, 0) if w else None


def teleporte(nom):
    x, y, z, yaw = lieu(nom)
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(x, y, z), unreal.Rotator(0, 0, yaw), False, True)
    pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
    pc.set_control_rotation(unreal.Rotator(0, LIBRES[nom][4] if nom in LIBRES else -4, yaw))


def agents(nom_bp):
    cls = unreal.load_asset(f"/Game/Foule/{nom_bp}").generated_class()
    return list(unreal.GameplayStatics.get_all_actors_of_class(monde(), cls))


def prepare_marche():
    """Passants chargés dont le chemin passe à moins de 6,5 m du centre de la fontaine : on les replace 14 m avant leur point le plus proche
    (le chemin est fermé), pour les voir contourner le bassin pendant les captures suivantes. Journal : distance minimale au centre de chaque chemin
    et, pour les marcheurs choisis, au long des 40 m suivants (doit rester au-dessus du rayon du bassin, 2,7 m, plus la marge de 0,6 m)."""
    CS = unreal.SplineCoordinateSpace.WORLD
    choisis = []
    for a in agents("BP_Passant"):
        sp = next((c for c in a.get_components_by_class(unreal.SplineComponent) if c.get_name() == "Chemin"), None)
        if sp is None:
            continue
        L = sp.get_spline_length()
        best = (1e9, 0.0)
        d = 0.0
        while d < L:
            p = sp.get_location_at_distance_along_spline(d, CS)
            r = math.hypot(p.x - FONTAINE[0], p.y - FONTAINE[1])
            if r < best[0]:
                best = (r, d)
            d += 50.0
        if best[0] < RAYON_MARCHE:
            choisis.append((best[0], best[1], a, sp, L))
    choisis.sort(key=lambda t: t[0])
    log("marcheurs dont le chemin passe près de la fontaine :", len(choisis), [round(c[0]) for c in choisis[:8]])
    etat["marcheurs"] = []
    for r, d, a, sp, L in choisis[:NB_MARCHE]:
        a.set_editor_property("Dist", (d - 1400.0) % L)
        etat["marcheurs"].append((a, sp, L))
        mini = 1e9
        for k in range(0, 4000, 25):
            p = sp.get_location_at_distance_along_spline((d - 1400.0 + k) % L, CS)
            mini = min(mini, math.hypot(p.x - FONTAINE[0], p.y - FONTAINE[1]))
        log("  marcheur", a.get_name()[:20], "distance minimale au centre sur 40 m :", round(mini), "cm")


def releve(liste):
    return {a.get_name(): a.get_actor_location() for a in liste}


def inventaire(rayon=4000.0):
    """Journal : pour les passants et figurants chargés à moins de `rayon` cm du promeneur, longueur des données primitives, mode d'animation et position de lecture
    (un personnage sans données est tout noir ; sans animation il reste en T)."""
    pl = pion().get_actor_location()
    res = {"ok": 0, "sans_donnees": [], "sans_anim": [], "longueurs": {}}
    for nom_bp in ("BP_Passant", "BP_Figurant"):
        for a in agents(nom_bp):
            if a.get_actor_location().distance(pl) > rayon:
                continue
            for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
                if m.get_name() != "Mesh":
                    continue
                d = m.get_editor_property("custom_primitive_data").get_editor_property("data")
                res["longueurs"][len(d)] = res["longueurs"].get(len(d), 0) + 1
                mode = str(m.get_animation_mode()).split(".")[-1]
                pos = m.get_position()
                info = (a.get_actor_label(), nom_bp, round(a.get_actor_location().distance(pl)), len(d), mode, round(pos, 2), m.is_visible())
                if m.get_editor_property("animation_data").get_editor_property("anim_to_play") is None:
                    res["sans_anim"].append(info)
                else:
                    res["ok"] += 1
    proches = []
    for nom_bp in ("BP_Passant", "BP_Figurant"):
        proches += [(a.get_actor_location().distance(pl), a, nom_bp) for a in agents(nom_bp)]
    for dist, a, nom_bp in sorted(proches, key=lambda t: t[0])[:6]:
        m = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Mesh")
        try:
            d9 = list(m.get_editor_property("custom_primitive_data").get_editor_property("data"))[9:]
            ad = m.get_editor_property("animation_data")
            anim = ad.get_editor_property("anim_to_play")
            info = [nom_bp, round(dist), "maillage", m.get_skeletal_mesh_asset().get_name() if hasattr(m, "get_skeletal_mesh_asset") else "?", "anim", anim.get_name() if anim else None,
                    "pos", round(m.get_position(), 2), "joue", m.is_playing(), "taux", m.get_play_rate(), "mode", str(m.get_animation_mode()).split(".")[-1],
                    "donnees_anim", {k: str(ad.get_editor_property(k)) for k in ("saved_looping", "saved_playing", "saved_position", "saved_play_rate")},
                    "materiaux", [x.get_name() for x in m.get_materials()][:4], "cpd", len(m.get_editor_property("custom_primitive_data").get_editor_property("data")),
                    "tick", m.is_component_tick_enabled(), "visible", m.is_visible(), "echelle", round(m.get_editor_property("relative_scale3d").x, 2), "d9", d9]
        except Exception as e:
            info = [nom_bp, round(dist), "erreur", str(e)[:120]]
        log("  proche", info)
    log("inventaire : longueurs des données primitives", res["longueurs"], "; ok", res["ok"], "; sans données", len(res["sans_donnees"]), "; sans animation", len(res["sans_anim"]))
    for i in res["sans_donnees"][:8] + res["sans_anim"][:8]:
        log("  ", i)


def controle_debut():
    """Positions de passants et de voitures à t0 (la comparaison se fait 3 s plus tard)."""
    p = pion()
    pl = p.get_actor_location()
    pas = sorted(agents("BP_Passant"), key=lambda a: a.get_actor_location().distance(pl))[:6]
    voi = sorted(agents("BP_Voiture"), key=lambda a: a.get_actor_location().distance(pl))[:4]
    # la position de l'acteur reste à son point de départ : on lit celle du composant Corps
    def corps(a):
        return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")
    etat["ctl"] = [(a, corps(a), corps(a).get_world_location(), a.get_editor_property("Dist")) for a in pas + voi]
    tous_p = [a for a in agents("BP_Passant") if a.get_actor_location().distance(pl) < 4000.0]
    etat["anim0"] = [(a, next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Mesh").get_position()) for a in tous_p]
    etat["tjeu0"] = unreal.GameplayStatics.get_time_seconds(monde())
    inventaire()
    log("tick actif :", [a.is_actor_tick_enabled() for a in pas + voi])
    log("agents chargés autour du promeneur : passants", len(agents("BP_Passant")), "voitures", len(agents("BP_Voiture")), "figurants", len(agents("BP_Figurant")))


def bilan_groupes(pl, rayon=6000.0):
    """D9 : membres d'un même groupe (étiquette vc_groupe) restés ensemble, et part des passants à l'arrêt (EnMarche faux)."""
    def corps(a):
        return next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")
    groupes, arret, n = {}, 0, 0
    for a in agents("BP_Passant"):
        if a.get_actor_location().distance(pl) > rayon:
            continue
        n += 1
        try:
            arret += not a.get_editor_property("EnMarche")
        except Exception:
            pass
        g = next((str(t)[10:] for t in a.get_editor_property("tags") if str(t).startswith("vc_groupe=")), None)
        if g:
            groupes.setdefault(g, []).append(corps(a).get_world_location())
    ecarts = sorted(max(p.distance(q) for p in P for q in P) for P in groupes.values() if len(P) > 1)
    if ecarts:
        log("groupes à moins de", round(rayon / 100), "m :", len(ecarts), "; écart maximal entre membres (cm) : médiane", round(ecarts[len(ecarts) // 2]),
            ", pire", round(ecarts[-1]), "; groupes de plus de 3 m :", sum(e > 300 for e in ecarts))
    else:
        log("aucun groupe à moins de", round(rayon / 100), "m (BP_Passant sans étiquette vc_groupe : étape foule pas encore rejouée ?)")
    log("passants à l'arrêt :", arret, "sur", n)


def bilan_voitures(pl, rayon=15000.0):
    """V9 : voitures chargées dont les caisses se chevauchent (centres à moins de 4 m, même cap à 30° près, ou moins de 2,2 m quel que soit le cap),
    voitures arrêtées derrière une autre (Bouchon > 0), pire attente."""
    vs = []
    for a in agents("BP_Voiture"):
        if a.get_actor_location().distance(pl) > rayon:
            continue
        c = next(c for c in a.get_components_by_class(unreal.SceneComponent) if c.get_name() == "Corps")
        try:
            bo = a.get_editor_property("Bouchon")
        except Exception:
            bo = None
        vs.append((a, c.get_world_location(), c.get_world_rotation().yaw, bo))
    chev = []
    for i in range(len(vs)):
        for j in range(i + 1, len(vs)):
            (a, p, y, _), (b, q, z, _) = vs[i], vs[j]
            d = math.hypot(p.x - q.x, p.y - q.y)
            dc = abs((y - z + 180) % 360 - 180)
            if d < 220 or (d < 400 and dc < 30):
                chev.append((round(d), round(dc), a.get_actor_label() or a.get_name()[-10:], b.get_actor_label() or b.get_name()[-10:]))
    bos = [v[3] for v in vs if v[3] is not None]
    log("voitures à moins de", round(rayon / 100), "m :", len(vs), "; chevauchements :", len(chev), chev[:8],
        "; arrêtées derrière une autre :", sum(b > 0 for b in bos), "; pire attente (s) :", round(max(bos), 1) if bos else "-",
        "" if bos else "(pas de variable Bouchon : BP_Voiture antérieur à V9)")


def controle_fin():
    bilan_groupes(pion().get_actor_location())
    bilan_voitures(pion().get_actor_location())
    log("temps de jeu écoulé :", round(unreal.GameplayStatics.get_time_seconds(monde()) - etat["tjeu0"], 2), "s pour 3 s réelles ; dilatation", unreal.GameplayStatics.get_global_time_dilation(monde()))
    for a, c, l0, d0 in etat["ctl"]:
        l1 = c.get_world_location()
        log("mouvement 3 s de", a.get_name()[:14], ":", round(l0.distance(l1)), "cm ; distance sur le chemin", round(d0), "->", round(a.get_editor_property("Dist")), "; vitesse", round(a.get_editor_property("Vitesse")), "; en marche", a.get_editor_property("EnMarche") if "Passant" in a.get_class().get_name() else "-", "; longueur spline", round(a.get_component_by_class(unreal.SplineComponent).get_spline_length()), "; distance au promeneur", round(pion().get_actor_location().distance(l1)))
    bilan = {"vus_avancent": 0, "vus_fixes": 0, "caches_avancent": 0, "caches_fixes": 0}
    for a, p0 in etat["anim0"]:                         # l'animation avance-t-elle ? (position de lecture ; vu = affiché depuis moins d'une demi-seconde)
        m = next(c for c in a.get_components_by_class(unreal.SkeletalMeshComponent) if c.get_name() == "Mesh")
        vu = m.was_recently_rendered(0.5)
        av = abs(m.get_position() - p0) > 0.01
        bilan[("vus_" if vu else "caches_") + ("avancent" if av else "fixes")] += 1
        if vu and not av:
            an = m.get_editor_property("animation_data").get_editor_property("anim_to_play")
            log("  vu mais fixe :", a.get_name()[-10:], an.get_name() if an else None, "position", round(p0, 2), "->", round(m.get_position(), 2), "taux", m.get_play_rate(), "joue", m.is_playing())
    log("animations des passants à moins de 40 m :", bilan)
    # blocage : le promeneur se place 1,2 m devant le premier passant
    a, c, _, _ = etat["ctl"][0]
    # données primitives du premier passant en jeu : 9 valeurs (haut, bas, teint) + 1 si la relance du BeginPlay a joué
    try:
        for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
            d = [round(x, 2) for x in m.get_editor_property("custom_primitive_data").get_editor_property("data")]
            log("données primitives du passant :", len(d), d)
            if ENV.get("VC_POKE"):
                m.set_custom_primitive_data_float(9, 0.0)
                log("écriture forcée depuis Python")
    except Exception as e:
        log("données primitives illisibles :", e)
    f = c.get_forward_vector()
    p = pion()
    cible = c.get_world_location() + f * 120.0
    p.set_actor_location(unreal.Vector(cible.x, cible.y, cible.z + 100.0), False, True)
    etat["bloc"] = (a, c, c.get_world_location())


def diag_figurant():
    """Le promeneur est déjà devant le premier passant (controle_fin) : on tourne la caméra vers lui pour une vue rapprochée."""
    a, c, _ = etat["bloc"]
    f = c.get_forward_vector()                              # avant du composant Corps (= avant de l'acteur)
    f = a.get_actor_forward_vector()
    return None, math.degrees(math.atan2(-f.y, -f.x))


def controle_blocage():
    a, c, l0 = etat["bloc"]
    log("passant devant le promeneur : déplacement en 2 s =", round(l0.distance(c.get_world_location())), "cm (proche de 0 s'il s'arrête)")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["erreurs"] = etat.get("erreurs", 0) + 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["erreurs"] >= 3:
            etat["phase"] = "fin"


def tick_interne(dt):
    e = etat
    now = time.time()
    if e["phase"] == "debut":
        LES.editor_set_game_view(True)
        e.update(phase="shaders", t=now)
        log("attente des shaders", PREMIER, "s")
    elif e["phase"] == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            e.update(phase="jeu", t=now)
            log("jeu demandé")
    elif e["phase"] == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            e.update(i=0, phase="place", t=now)
            teleporte(LIEUX[0])
            log("jeu démarré ;", LIEUX[0])
            for nom_bp in [x for x in (ENV.get("VC_CACHER") or "").split(",") if x]:          # essai : cacher tous les acteurs d'un Blueprint de la foule
                for a in agents(nom_bp):
                    a.set_actor_hidden_in_game(True)
                log("cachés :", nom_bp, len(agents(nom_bp)))
            for c in (ENV.get("VC_CMD") or "").split(";"):                    # essais : commandes de console au démarrage du jeu (ex. ShowFlag.SkeletalMeshes 0)
                if c.strip():
                    unreal.SystemLibrary.execute_console_command(monde(), c.strip())
                    log("commande :", c.strip())
    elif e["phase"] == "place":
        teleporte(LIEUX[e["i"]])
        if LIEUX[e["i"]] in ("fontaine_marche", "fontaine_haut") and not e.get("marche"):
            e["marche"] = True
            prepare_marche()
            e["t"] = now
            return
        if now - e["t"] > ATTENTE:
            if not e["controle"]:
                controle_debut()
                e.update(phase="controle", t=now)
            else:
                e.update(phase="mesure", t=now, dts=[])
    elif e["phase"] == "controle":
        if now - e["t"] > 3:
            controle_fin()
            e.update(phase="controle2", t=now)
    elif e["phase"] == "controle2":
        if now - e["t"] > 2:
            controle_blocage()
            e.update(controle=True, phase="diag" if ENV.get("VC_DIAG") else "place", t=now)
    elif e["phase"] == "diag":
        if "diag" not in e:
            e["diag"] = diag_figurant()
        if e["diag"]:
            yaw = e["diag"][1]
            unreal.GameplayStatics.get_player_controller(monde(), 0).set_control_rotation(unreal.Rotator(0, -3, yaw))
            if now - e["t"] > 8:
                nom_f = e.get("diag_nom", "foule_proche.png")
                e["fichier"] = SHOTS / nom_f
                if e["fichier"].exists():
                    e["fichier"].unlink()
                unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, nom_f)
                e.update(phase="ecriture_diag", t=now)
        else:
            e.update(phase="place", t=now)
    elif e["phase"] == "ecriture_diag":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60:
            import shutil
            if f.exists():
                shutil.copyfile(f, SORTIE / f.name)
            log("capture diag", "ok" if f.exists() else "ABSENTE")
            pion().set_actor_hidden_in_game(False)
            essais = [x for x in (ENV.get("VC_REECRIT") or "").split(",") if x]       # kick, reecrit : essais de réécriture des données primitives des agents à moins de 15 m
            if essais and e.get("n_essai", 0) < len(essais):
                essai = essais[e.get("n_essai", 0)]
                e["n_essai"] = e.get("n_essai", 0) + 1
                pl = pion().get_actor_location()
                n = 0
                for nom_bp in ("BP_Passant", "BP_Figurant"):
                    for a in agents(nom_bp):
                        if a.get_actor_location().distance(pl) > 1500.0:
                            continue
                        for m in a.get_components_by_class(unreal.SkeletalMeshComponent):
                            if m.get_name() != "Mesh":
                                continue
                            d = list(m.get_editor_property("custom_primitive_data").get_editor_property("data"))
                            if essai == "kick":
                                m.set_custom_primitive_data_float(9, 0.0)
                            elif essai == "anim":
                                sx = "F" if "Female" in m.get_skeletal_mesh_asset().get_name() else "M"
                                m.override_animation_data(unreal.load_asset(f"/Game/Passants/Animations/{sx}/A_{sx}_marche"), True, True, 0.0, 1.0)
                            else:
                                for i, v in enumerate(d):
                                    m.set_custom_primitive_data_float(i, v + 0.37)
                                for i, v in enumerate(d):
                                    m.set_custom_primitive_data_float(i, v)
                            n += 1
                log("essai", essai, ":", n, "composants")
                e.update(phase="diag", t=now)
                e["diag_nom"] = f"foule_proche_{essai}.png"
                return
            e.update(phase="place", t=now)
    elif e["phase"] == "mesure":
        teleporte(LIEUX[e["i"]]) if len(e["dts"]) < 2 or LIEUX[e["i"]] in LIBRES else None
        e["dts"].append(dt)
        if now - e["t"] > MESURE:
            d = sorted(e["dts"])
            r = {"images_par_s": round(len(d) / sum(d), 1), "mediane_ms": round(1000 * d[len(d) // 2], 1), "p95_ms": round(1000 * d[int(len(d) * .95)], 1), "images": len(d)}
            e["mesures"][LIEUX[e["i"]]] = r
            log("mesure", LIEUX[e["i"]], r)
            f = SHOTS / f"foule_{LIEUX[e['i']]}.png"
            if f.exists():
                f.unlink()
            w, h = RES.lower().split("x")
            unreal.AutomationLibrary.take_high_res_screenshot(int(w), int(h), f"foule_{LIEUX[e['i']]}.png")
            e.update(phase="ecriture", t=now, fichier=f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 60:
            if f.exists():
                import shutil
                shutil.copyfile(f, SORTIE / f.name)
            log("capture", "ok" if f.exists() else "ABSENTE", f)
            e["i"] += 1
            if e["i"] >= len(LIEUX):
                e["phase"] = "fin"
            else:
                e.update(phase="place", t=now)
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        (SORTIE / "foule_mesures.json").write_text(json.dumps(e["mesures"], indent=1), encoding="utf-8")
        log("terminé", e["mesures"])
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
