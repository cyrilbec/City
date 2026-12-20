"""Vérification EN JEU du soleil à travers les vitraux (jeu dans l'éditeur, comme jeu_interieur.py) : captures de la nef de jour, avec et sans les projecteurs, et de nuit.
Prendre les verrous (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/jeu_vitraux.py"
Variables : VC_SORTIE (défaut out/vieux_carre/unreal/captures), VC_PREMIER (s avant le jeu, 60), VC_ATTENTE (s avant chaque capture, 25), VC_ETIQ (préfixe de fichier, « vit »),
VC_VUES (noms, défaut : entree,g_large,patch_a,patch_b,patch_h,rais), VC_VUE_LIBRE="nom=px,py,pz,tx,ty,tz,fov[;autre=...]" (repère Blender en mètres : position, cible ; plusieurs séparées par des points-virgules),
VC_SPAWN=1 (crée les projecteurs dans l'éditeur avant le jeu : essai sans refaire le niveau ; sinon on prend ceux du niveau),
VC_VARIANTES="nom:cd=1.0,brume=6,cone=1,nuit=0,sans=0;..." (réglages rejoués dans le jeu entre deux séries de captures : cd = facteur d'intensité, brume = diffusion dans l'air,
cone = facteur d'angle, nuit = 1 (MPC_Ville.Nuit), sans = 1 (projecteurs éteints)). Écrit <sortie>/<etiq>_<variante>_<vue>.png puis quitte l'éditeur.
"""
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
EXPORT = Path(ENV.get("VC_INTERIEUR") or RACINE / "out" / "vieux_carre" / "unreal_interieur")
SORTIE = Path(ENV.get("VC_SORTIE") or RACINE / "out" / "vieux_carre" / "unreal" / "captures")
PREMIER = float(ENV.get("VC_PREMIER") or 60)
ATTENTE = float(ENV.get("VC_ATTENTE") or 25)
ETIQ = ENV.get("VC_ETIQ") or "vit"
MAN = json.loads((EXPORT / "manifest.json").read_text(encoding="utf-8"))
SHOTS = PROJET / "Saved" / "Screenshots" / "WindowsEditor"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
SORTIE.mkdir(parents=True, exist_ok=True)
etat = {"phase": "debut", "t": time.time(), "i": 0, "n": 0, "v": 0}
ZSOL = MAN["sol_z_m"]


def fov_h(v):
    return math.degrees(2 * math.atan(v["capteur_mm"] / 2 / v["focale_mm"]))


def vers(pos_b, cible_b):
    """(lieu cm Unreal, pitch, yaw) d'une caméra posée en pos_b (m, Blender) et visant cible_b."""
    dx, dy, dz = (cible_b[0] - pos_b[0]), -(cible_b[1] - pos_b[1]), (cible_b[2] - pos_b[2])
    return ([100 * pos_b[0], -100 * pos_b[1], 100 * pos_b[2]], math.degrees(math.atan2(dz, math.hypot(dx, dy))), math.degrees(math.atan2(dy, dx)))


VUES = {}
u = MAN["vues"]["entree"]["unreal"]
VUES["entree"] = (u["lieu_cm"], u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"], fov_h(MAN["vues"]["entree"]))
for nom, (pos, cible, fv) in {
        "g_large": ((9.0, -197.0, 2.8), (-2.0, -178.0, 1.5), 85.0),
        "g_sol": ((6.5, -168.0, 2.5), (-3.0, -182.0, 0.9), 75.0),
        "g_fen": ((11.0, -181.0, 2.3), (-7.5, -181.0, 3.6), 70.0),
        "patch_a": ((3.0, -188.0, 2.4), (-5.2, -174.0, 1.2), 70.0),
        "patch_b": ((-1.5, -195.0, 3.5), (-5.3, -176.0, 1.0), 75.0),
        "patch_h": ((2.0, -172.0, 6.0), (-5.5, -175.0, 1.0), 70.0),
        "aisle": ((8.5, -192.0, 3.0), (2.5, -176.0, 0.8), 75.0),
        "tribune": ((4.8, -203.2, 8.5), (4.8, -160.0, 6.0), 75.0),
        "tribune2": ((4.8, -203.2, 8.5), (4.8, -160.0, 6.3), 70.0),
        "tribune3": ((4.8, -203.2, 8.5), (4.8, -160.0, 5.6), 80.0),
        "gal_g": ((10.5, -200.0, 5.5), (-7.5, -186.0, 9.0), 80.0),
        "gal_haut": ((-1.5, -190.0, 8.7), (-7.5, -183.0, 9.3), 75.0),
        "gal_d": ((4.8, -176.0, 2.0), (17.0, -181.0, 7.4), 75.0),
        "trib_a": ((4.8, -203.0, 9.4), (4.8, -160.0, 6.5), 75.0),
        "trib_b": ((4.8, -202.0, 10.2), (4.8, -160.0, 5.5), 80.0),
        "sol_g": ((2.0, -185.0, 5.5), (-3.5, -179.0, 0.8), 70.0),
        "rais": ((-5.5, -196.0, 2.2), (0.0, -176.0, 3.5), 80.0)}.items():
    l, p, y = vers(pos, cible)
    VUES[nom] = (l, p, y, fv)
for libre in (ENV.get("VC_VUE_LIBRE") or "").split(";"):          # plusieurs vues libres séparées par des points-virgules
    if libre.strip():
        nom, _, v = libre.strip().partition("=")
        a = [float(x) for x in v.split(",")]
        l, p, y = vers(a[0:3], a[3:6])
        VUES[nom] = (l, p, y, a[6])
ORDRE = [v for v in (ENV.get("VC_VUES") or "entree,g_large,patch_a,patch_b,patch_h,rais").split(",") if v]
VARIANTES = []
for v in (ENV.get("VC_VARIANTES") or "jour:cd=1").split(";"):
    if v.strip():
        nom, _, reg = v.partition(":")
        VARIANTES.append((nom.strip(), {k: float(x) for k, x in (kv.split("=") for kv in reg.split(",") if kv)}))
DEPART = (VUES["entree"][0][0], VUES["entree"][0][1] + 300.0, 170.0)


def log(*a):
    unreal.log_warning("[jeu_vitraux] " + " ".join(str(x) for x in a))


def monde():
    return UES.get_game_world()


def pion():
    w = monde()
    if not w:
        return None
    p = unreal.GameplayStatics.get_player_pawn(w, 0)
    if p is None:
        pc = unreal.GameplayStatics.get_player_controller(w, 0)
        p = pc.get_controlled_pawn() if pc else None
    return p


def place(loc, yaw):
    p = pion()
    p.set_actor_location_and_rotation(unreal.Vector(*loc), unreal.Rotator(0, 0, yaw), False, True)
    p.set_actor_hidden_in_game(True)


def suite(phase):
    etat.update(phase=phase, t=time.time())


def regle_variante(reg):
    """Rejoue dans le jeu les réglages d'une variante sur les projecteurs de vitraux (acteurs étiquetés) et MPC_Ville.Nuit."""
    w = monde()
    n = 0
    for a in unreal.GameplayStatics.get_all_actors_with_tag(w, "VitrailSoleil"):
        c = a.get_component_by_class(unreal.SpotLightComponent)
        base = etat.setdefault("base", {}).setdefault(a.get_name(), (c.get_editor_property("intensity"), c.get_editor_property("outer_cone_angle")))
        c.set_editor_property("intensity", base[0] * reg.get("cd", 1.0))
        if "brume" in reg:
            c.set_editor_property("volumetric_scattering_intensity", reg["brume"])
        if "cone" in reg:
            c.set_editor_property("outer_cone_angle", min(80.0, base[1] * reg["cone"]))
        c.set_visibility(reg.get("sans", 0.0) < 0.5)
        orig = etat.setdefault("lf", {}).setdefault(a.get_name(), c.get_editor_property("light_function_material"))
        if reg.get("diag", 0.0) > 0.5 and etat.get("diag"):
            c.set_editor_property("light_function_material", etat["diag"])
        else:
            c.set_editor_property("light_function_material", orig)
        if "vise" in reg:                                       # essai : viser le dallage de l'allée centrale (tangage en degrés, vers l'est)
            a.set_actor_rotation(unreal.Rotator(0, reg["vise"], 0), False)
        for k in ("allow_mega_lights", "mega_lights_shadow_method"):
            if k == "allow_mega_lights" and "mega" in reg:
                try:
                    c.set_editor_property(k, reg["mega"] > 0.5)
                except Exception as e:
                    log("propriété ignorée :", k, str(e)[:80])
        n += 1
    if "expo" in reg:                                           # essai : exposition manuelle de la nef (PP_Interieur)
        for a in unreal.GameplayStatics.get_all_actors_of_class(w, unreal.PostProcessVolume):
            if a.get_actor_label() == "PP_Interieur":
                st = a.get_editor_property("settings")
                st.set_editor_property("auto_exposure_bias", reg["expo"])
                if "temp" in reg:
                    st.set_editor_property("white_temp", reg["temp"])
                a.set_editor_property("settings", st)
                log("exposition de la nef :", reg["expo"])
    unreal.MaterialLibrary.set_scalar_parameter_value(w, unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville"), "Nuit", reg.get("nuit", 0.0))
    log("variante : projecteurs de vitraux", n, reg)


def capture(nom):
    n = f"{ETIQ}_{VARIANTES[etat['v']][0]}_{nom}.png"
    f = SHOTS / n
    if f.exists():
        f.unlink()
    unreal.AutomationLibrary.take_high_res_screenshot(1600, 900, n)
    etat.update(fichier=f, nom=n)
    suite("ecriture")


def tick(dt):
    try:
        tick_interne(dt)
    except Exception:
        import traceback
        etat["n"] += 1
        log("ERREUR", traceback.format_exc().replace("\n", " | "))
        if etat["n"] >= 3:
            etat["phase"] = "fin"


def tick_interne(dt):
    e, now = etat, time.time()
    ph = e["phase"]
    if ph == "debut":
        for nom in VUES:
            loc, pitch, yaw, fv = VUES[nom]
            a = EAS.spawn_actor_from_class(unreal.CameraActor, unreal.Vector(*loc), unreal.Rotator(0, pitch, yaw))
            a.set_actor_label("VCCam_" + nom)
            a.set_editor_property("tags", [unreal.Name("VCCam_" + nom)])
            c = a.get_component_by_class(unreal.CameraComponent)
            c.set_editor_property("field_of_view", fv)
            c.set_editor_property("aspect_ratio", 16 / 9)
            c.set_editor_property("constrain_aspect_ratio", True)
        if ENV.get("VC_SPAWN") == "1":
            import vitraux
            import importlib
            importlib.reload(vitraux)
            for a in EAS.get_all_level_actors():
                if str(a.get_folder_path()).startswith("Interieur/Vitraux"):
                    EAS.destroy_actor(a)
            vitraux.lumieres(lambda cls, loc, rot, label, dossier: (lambda a: (a.set_actor_label(label), a.set_folder_path(dossier), a)[2])(EAS.spawn_actor_from_class(cls, loc, rot)))
        if any(v[1].get("diag", 0) > 0.5 for v in VARIANTES):      # matériau de diagnostic : couleur = coordonnées de la fonction de lumière
            import graphe_mat as gm
            import materiaux_ue as mu
            m = mu.nouveau("M_LF_Diag", deux_faces=False, material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION)
            g = gm.Graphe(m)
            uv = g.uv()
            g.sortie("emis", g.app(g.app(uv.r, uv.g_), 0.0) * 1.0)
            mu.fin(m)
            etat["diag"] = m
        LES.editor_set_game_view(True)
        log("caméras créées ; attente", PREMIER, "s (shaders)")
        suite("shaders")
    elif ph == "shaders":
        if now - e["t"] > PREMIER:
            LES.editor_request_begin_play()
            suite("jeu")
    elif ph == "jeu":
        if monde() is not None and pion() is not None and now - e["t"] > 20:
            place(DEPART, -90.0)
            log("jeu démarré")
            suite("chargement")
    elif ph == "chargement":
        if now - e["t"] > 40:
            regle_variante(VARIANTES[0][1])
            suite("vues")
    elif ph == "vues":
        if e["i"] >= len(ORDRE):
            e["v"] += 1
            e["i"] = 0
            if e["v"] >= len(VARIANTES):
                suite("fin")
                return
            regle_variante(VARIANTES[e["v"]][1])
            e["t"] = now
            suite("variante")
            return
        nom = ORDRE[e["i"]]
        loc, pitch, yaw, fv = VUES[nom]
        place(loc, yaw)
        pc = unreal.GameplayStatics.get_player_controller(monde(), 0)
        cams = unreal.GameplayStatics.get_all_actors_with_tag(monde(), "VCCam_" + nom)
        if cams:
            pc.set_view_target_with_blend(cams[0], 0.0)
        e["vue"] = nom
        e["t"] = now
        suite("calme")
    elif ph == "variante":
        if now - e["t"] > 8:
            suite("vues")
    elif ph == "calme":
        loc, pitch, yaw, fv = VUES[e["vue"]]
        place(loc, yaw)
        if now - e["t"] > (ATTENTE if (e["i"] == 0 and e["v"] == 0) else 10):
            capture(e["vue"])
    elif ph == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and now - e["t"] > 3) or now - e["t"] > 90:
            if f.exists():
                shutil.copyfile(f, SORTIE / e["nom"])
            log("capture", "ok" if f.exists() else "ABSENTE", e["nom"])
            e["i"] += 1
            suite("vues")
    elif ph == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        LES.editor_request_end_play()
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")
        log("terminé")


handle = unreal.register_slate_post_tick_callback(tick)
