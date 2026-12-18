"""Captures haute définition du niveau aux points de vue de cameras.json, depuis l'éditeur (avec carte graphique).

Prendre d'abord le verrou de la carte graphique (voir docs/UNREAL.md), puis :
    UnrealEditor.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1600 -ResY=900
        -nosplash -NoLoadingScreen "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/capture.py"
    (pas -ExecutePythonScript : l'éditeur se ferme après la première image ; sous Git Bash, MSYS_NO_PATHCONV=1)

Variables d'environnement :
    VC_EXPORT   dossier de l'export (cameras.json)       VC_VUES      vues, séparées par des virgules (défaut : rue,angle,square,aerien)
    VC_SORTIE   dossier des images (défaut : <export>/captures)   VC_ATTENTE  secondes de calme avant chaque capture (défaut 15)
    VC_EXPOSITION  valeur de auto_exposure_bias à essayer (sinon celle du niveau)   VC_VARIANTES  essais de réglages (voir plus bas)
    VC_PREMIER  secondes d'attente avant la première (shaders, chargement ; défaut 60)   VC_RES  largeurxhauteur (défaut : celui de la vue)
Écrit <sortie>/ue_<vue>.png puis quitte l'éditeur. Le script est une machine à états appelée à chaque image : l'éditeur doit rester au premier plan.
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
VUES = [v for v in (ENV.get("VC_VUES") or "rue,angle,square,aerien").split(",") if v]
# VC_VARIANTES : essais de réglages dans une même session, « etiquette:e=11.2,g=0.45;etiquette2:... » (e = exposition, g = GammaCol) ;
# chaque vue est capturée pour chaque variante : ue_<vue>_<etiquette>.png
VARIANTES = []
for v in (ENV.get("VC_VARIANTES") or "").split(";"):
    if v.strip():
        nom, _, reg = v.partition(":")
        VARIANTES.append((nom.strip(), {k: float(x) for k, x in (kv.split("=") for kv in reg.split(",") if kv)}))
# une variante de nuit (n = 1) ne capture que la vue « nuit » (ou celles de VC_VUES_NUIT) ; les autres variantes ne capturent pas « nuit » (si des variantes sont demandées)
TRAVAUX = [(vue, var) for var in (VARIANTES or [(None, {})])
           for vue in (((ENV.get("VC_VUES_NUIT") or "nuit").split(",") if var[1].get("n", 0) > 0.5 else [v for v in VUES if v != "nuit"]) if VARIANTES else VUES)]
ATTENTE = float(ENV.get("VC_ATTENTE") or 15)
PREMIER = float(ENV.get("VC_PREMIER") or 60)
CAMS = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
if ENV.get("VC_CAM"):                  # vue d'essai « libre » : VC_CAM="x,y,z,pitch,yaw,fov" (cm Unreal, degrés), à demander par VC_VUES=libre
    cx, cy, cz, cp, cyw, cf = (float(v) for v in ENV["VC_CAM"].split(","))
    CAMS["libre"] = {"unreal": {"lieu_cm": [cx, cy, cz], "rotation_deg": {"pitch": cp, "yaw": cyw}}, "fov_horizontal_deg": cf, "resolution": [1280, 720]}
for v in (ENV.get("VC_LIBRES") or "").split(";"):        # plusieurs vues libres : VC_LIBRES="nom:x,y,z,pitch,yaw,fov;nom2:..." (cm Unreal, degrés) ; à demander dans VC_VUES
    if v.strip():
        nom, _, reg = v.partition(":")
        t = [float(x) for x in reg.split(",")]
        CAMS[nom.strip()] = {"unreal": {"lieu_cm": t[:3], "rotation_deg": {"pitch": t[3], "yaw": t[4]}}, "fov_horizontal_deg": t[5], "resolution": [1280, 720]}
SORTIE.mkdir(parents=True, exist_ok=True)
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
LES = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)

etat = {"i": -1, "phase": "debut", "t": time.time(), "n": 0}


def log(*a):
    unreal.log("[capture] " + " ".join(str(x) for x in a))


def pose(nom):
    c = CAMS[nom]
    u = c["unreal"]
    UES.set_level_viewport_camera_info(unreal.Vector(*u["lieu_cm"]),
                                       unreal.Rotator(0, u["rotation_deg"]["pitch"], u["rotation_deg"]["yaw"]))
    LES.set_level_viewport_fov(c["fov_horizontal_deg"], LES.get_active_viewport_config_key())


def applique(var):
    """Réglages d'un essai : e = exposition du volume de post-traitement, g = GammaCol des instances de matériau (rien n'est enregistré)."""
    if any(k in var for k in ("nc", "ns", "ne", "lm", "nr", "cr", "fs", "ft", "fh", "fb", "fw", "con", "gam", "gsr", "ms", "ngr", "ex", "lcr", "scr")):
        import sys
        sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
        import importlib
        import ciel
        importlib.reload(ciel)
        if "nc" in var: ciel.CIEL_NUIT = var["nc"]                    # nc, ns, ne : ciel, soleil et exposition de nuit ; lm : facteur des lampes ; nr,ng,nb : couleur du ciel de nuit
        if "ngr" in var: ciel.GAIN_OMBRES_NUIT, ciel.MAX_OMBRES_NUIT = (var["ngr"], var.get("ngg", 1.0), var.get("ngb", 1.0)), var.get("nms", 0.45)     # gain et limite des ombres de nuit
        if "lcr" in var:                                              # lcr,lcg,lcb : couleur des lanternes (0-1, essai de diagnostic)
            ciel.LAMPES["street_lantern"] = (ciel.LAMPES["street_lantern"][0], (var["lcr"], var.get("lcg", 0.0), var.get("lcb", 0.0)), ciel.LAMPES["street_lantern"][2])
            ciel.LAMPES["gas_lamp"] = (ciel.LAMPES["gas_lamp"][0], (var["lcr"], var.get("lcg", 0.0), var.get("lcb", 0.0)), ciel.LAMPES["gas_lamp"][2])
        if "scr" in var:                                              # scr,scg,scb : couleur du soleil de jour (0-255)
            ciel.COULEUR_SOLEIL_JOUR = ciel.rgb(var["scr"], var.get("scg", 255), var.get("scb", 255))
            for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
                if isinstance(a, unreal.DirectionalLight) and a.get_actor_label() == "Soleil":
                    a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("light_color", ciel.COULEUR_SOLEIL_JOUR)
        if "ex" in var: ciel.EXPOSITION_JOUR = var["ex"]
        if "ns" in var: ciel.SOLEIL_NUIT = var["ns"]
        if "ne" in var: ciel.EXPOSITION_NUIT = var["ne"]
        if "lm" in var: ciel.LAMPE_MULT = var["lm"]
        if "nr" in var: ciel.COULEUR_CIEL_NUIT = ciel.rgb(var["nr"], var.get("ng", 200), var.get("nb", 160))
        if "cr" in var:                                               # cr,cg,cb : couleur du ciel de jour (0-255)
            ciel.COULEUR_CIEL_JOUR = ciel.rgb(var["cr"], var.get("cg", 238), var.get("cb", 215))
            for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
                if isinstance(a, unreal.SkyLight):
                    a.get_component_by_class(unreal.SkyLightComponent).set_editor_property("light_color", ciel.COULEUR_CIEL_JOUR)
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():     # fs, ft, fh, fb, fw : pente, pied, épaule, noir, blanc du tonemapper ; con, gam : contraste, gamma
            if isinstance(a, unreal.PostProcessVolume):
                st = a.get_editor_property("settings")
                kw = {nom: var[k] for k, nom in (("fs", "film_slope"), ("ft", "film_toe"), ("fh", "film_shoulder"), ("fb", "film_black_clip"), ("fw", "film_white_clip")) if k in var}
                if "con" in var: kw["color_contrast"] = unreal.Vector4(var["con"], var["con"], var["con"], 1.0)
                if "gsr" in var: kw["color_gain_shadows"] = unreal.Vector4(var["gsr"], var.get("gsg", 1.0), var.get("gsb", 1.0), 1.0)    # gsr,gsg,gsb : gain des ombres ; ms : limite haute des ombres (luminance)
                if "ms" in var: kw["color_correction_shadows_max"] = var["ms"]
                if "gam" in var: kw["color_gamma"] = unreal.Vector4(var["gam"], var["gam"], var["gam"], 1.0)
                ciel.pp_regle(st, **kw)
                a.set_editor_property("settings", st)
        recharge = False
    else:
        recharge = True
    if "n" in var:                      # n = 1 : nuit (ciel du soir, MPC Nuit = 1, lampes autour de la vue « nuit ») ; l'état est remis à 0 à la fin
        import sys
        sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
        import importlib
        import ciel
        if recharge:
            importlib.reload(ciel)
        if var["n"] > 0.5:
            ciel.applique_nuit(CAMS, export=EXPORT)
        else:
            ciel.applique_mode_jour()
    if "el" in var or "sl" in var or "f" in var:       # essais de ciel : el = élévation du soleil (degrés, azimut de la vue « nuit »), sl = facteur de luminance du ciel (SkyAtmosphere)
        import sys
        sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
        import ciel
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            if "el" in var and isinstance(a, unreal.DirectionalLight) and a.get_actor_label() == "Soleil":
                pitch, yaw = ciel.direction_soleil(var["el"], (CAMS.get("nuit") or {}).get("soleil_azimut_deg", 160))
                a.set_actor_rotation(unreal.Rotator(0, pitch, yaw), False)
            if "sl" in var and isinstance(a, unreal.SkyAtmosphere):
                f = var["sl"]
                a.get_component_by_class(unreal.SkyAtmosphereComponent).set_editor_property("sky_luminance_factor", unreal.LinearColor(f, f * var.get("slg", 1.0), f * var.get("slb", 1.0), 1.0))
            if "f" in var and isinstance(a, unreal.ExponentialHeightFog):     # f : densité de la brume (essai)
                a.get_component_by_class(unreal.ExponentialHeightFogComponent).set_editor_property("fog_density", var["f"])
    if "e" in var or ENV.get("VC_EXPOSITION"):
        e = var.get("e", float(ENV.get("VC_EXPOSITION") or 0))
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            if isinstance(a, unreal.PostProcessVolume):
                st = a.get_editor_property("settings")
                st.set_editor_property("auto_exposure_bias", e)
                a.set_editor_property("settings", st)
        log("exposition :", e)
    if "t" in var or "sat" in var:                           # t : température de couleur (K) du post-traitement, sat : saturation (1 = neutre)
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            if isinstance(a, unreal.PostProcessVolume):
                st = a.get_editor_property("settings")
                if "t" in var:
                    st.set_editor_property("override_white_temp", True)
                    st.set_editor_property("white_temp", var["t"])
                if "sat" in var:
                    st.set_editor_property("override_color_saturation", True)
                    st.set_editor_property("color_saturation", unreal.Vector4(var["sat"], var["sat"], var["sat"], 1.0))
                a.set_editor_property("settings", st)
    for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():     # c : intensité du ciel, s : intensité du soleil (essais)
        if "c" in var and isinstance(a, unreal.SkyLight):
            a.get_component_by_class(unreal.SkyLightComponent).set_editor_property("intensity", var["c"])
        if "s" in var and isinstance(a, unreal.DirectionalLight) and a.get_actor_label() == "Soleil":
            a.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("intensity", var["s"])
    for cle, param in (("g", "GammaCol"), ("d", "DecodeCol")):       # d : 1 = les couleurs de sommet sont lues comme sRGB (voir materiaux_ue.decode_col)
        if cle in var:
            mel = unreal.MaterialEditingLibrary
            n = 0
            for chemin in unreal.EditorAssetLibrary.list_assets("/Game/Ville/Materiaux", recursive=True):
                mi = unreal.load_asset(chemin)
                if isinstance(mi, unreal.MaterialInstanceConstant):
                    mel.set_material_instance_scalar_parameter_value(mi, param, var[cle])
                    n += 1
            log(param, var[cle], "sur", n, "instances (essai, non enregistré)")
    if "brut" in var:                   # essai : M_Surface en texture brute (sans Col, sans patine, sans variation) pour les matériaux de VC_ISO
        mel = unreal.MaterialEditingLibrary
        for nom in ENV["VC_ISO"].replace(";", ",").split(","):
            mi = unreal.load_asset(f"/Game/Ville/Materiaux/MI_{nom}")
            if mi is None:
                continue
            for param, v in (("UseCol", 0.0), ("Patine", 0.0), ("Variation", 0.0), ("Eclats", 0.0), ("TintMode", 0.0), ("UseTex", 1.0)):
                mel.set_material_instance_scalar_parameter_value(mi, param, v)
            mel.set_material_instance_vector_parameter_value(mi, "Couleur", unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    if "isoc" in var:                   # essai : seulement la couleur (UseCol = 0, Couleur unie par groupe de VC_ISO), les masques des plaques restent
        mel = unreal.MaterialEditingLibrary
        pal = [(1, 0, 1), (0, 1, 1), (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (1, .5, 0), (0, 1, 0)]
        for i, g in enumerate(ENV["VC_ISO"].split(";")):
            for nom in g.split(","):
                mi = unreal.load_asset(f"/Game/Ville/Materiaux/MI_{nom}")
                if mi is not None:
                    mel.set_material_instance_scalar_parameter_value(mi, "UseCol", 0.0)
                    c = pal[i % len(pal)]
                    mel.set_material_instance_vector_parameter_value(mi, "Couleur", unreal.LinearColor(c[0], c[1], c[2], 1.0))
    if "iso" in var:                    # essai : chaque groupe de VC_ISO ("a,b;c,d") prend une couleur unie distincte (magenta, cyan, jaune, rouge, bleu, blanc...) pour le repérer
        mel = unreal.MaterialEditingLibrary
        pal = [(1, 0, 1), (0, 1, 1), (1, 1, 0), (1, 0, 0), (0, 0, 1), (1, 1, 1), (1, .5, 0), (0, 1, 0)]
        for i, g in enumerate(ENV["VC_ISO"].split(";")):
            for nom in g.split(","):
                mi = unreal.load_asset(f"/Game/Ville/Materiaux/MI_{nom}")
                if mi is None:
                    continue
                for param in ("UseTex", "UseCol", "UseTint", "UseTint2", "Variation", "Patine", "Macro", "Eclats"):
                    mel.set_material_instance_scalar_parameter_value(mi, param, 0.0)
                c = pal[i % len(pal)]
                mel.set_material_instance_vector_parameter_value(mi, "Couleur", unreal.LinearColor(c[0], c[1], c[2], 1.0))
                mel.set_material_instance_scalar_parameter_value(mi, "Amax", 6.0)
                for w in ("WCoul", "WPied", "WSel", "WGout", "WTrace", "WHuile", "WBase", "WTrait"):
                    mel.set_material_instance_scalar_parameter_value(mi, w, 1.0)
    for cle, mi_nom in (("kb", "bulb"), ("kf", "fairy"), ("kn", "neon"), ("kd", "display"), ("kl", "lampglass")):     # essais : EmNuit des instances MI_<nom> (non enregistré)
        if cle in var:
            unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(unreal.load_asset(f"/Game/Ville/Materiaux/MI_{mi_nom}"), "EmNuit", var[cle])
    if any(k.startswith("o_") for k in var):       # optique_ue.py : exposition par lieu, exposition locale, grain, halos, brume d'horizon, étoiles (clés o_*)
        import sys
        sys.path.insert(0, "E:/Cities/CityGame/unreal/scripts")
        import importlib
        import optique_ue
        importlib.reload(optique_ue)
        try:
            optique_ue.essai(var)
        except Exception as e:                      # un essai raté ne doit pas arrêter la série de captures
            log("essai o_* en erreur :", str(e)[:200])
    if "dbg" in var:                    # liste des lumières du niveau autres que les lampes de rue
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
            if isinstance(a, unreal.Light) and not a.get_actor_label().startswith("Lampe_"):
                c = a.get_components_by_class(unreal.LightComponent)[0]
                log("LUMIERE", a.get_actor_label(), a.get_class().get_name(), a.get_folder_path(), c.get_editor_property("intensity"), c.get_editor_property("light_color"), c.is_visible())
    if var.get("nuit") is not None:
        c = unreal.load_asset("/Game/Ville/Materiaux/MPC_Ville")
        unreal.MaterialLibrary.set_scalar_parameter_value(UES.get_editor_world(), c, "Nuit", var["nuit"])


def tick(dt):
    e = etat
    e["n"] += 1
    maintenant = time.time()
    if e["phase"] == "debut":
        lb = unreal.WorldPartitionBlueprintLibrary                # le niveau est partitionné : charger les acteurs (par défaut tous)
        descs = [d for d in lb.get_actor_descs() if ENV.get("VC_FOULE") == "1" or not str(d.folder_path).startswith("Foule") and not str(d.folder_path).startswith("HLOD")]
        # Pas de passants (dossier Foule : avec eux D3D12 dépasse son million de descripteurs) ni de HLOD (tout est chargé :
        # leurs aplats cuits se superposeraient à la vraie géométrie) ; VC_FOULE=1 charge tout.
        lb.load_actors([d.guid for d in descs])
        log("acteurs chargés :", len(descs))
        nh = 0
        for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():      # HLOD chargés quand même : on les masque
            if "HLOD" in a.get_class().get_name():
                a.set_is_temporarily_hidden_in_editor(True)
                nh += 1
        log("HLOD masqués :", nh)
        for cmd in [c for c in (ENV.get("VC_CMDS") or "").split(";") if c.strip()]:      # commandes console d'essai (ex. « wp.Runtime.HLOD 0 »)
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), cmd.strip())
            log("commande :", cmd)
        LES.editor_set_game_view(True)                       # sans icônes ni grille
        e.update(phase="calme", t=maintenant, i=0, delai=PREMIER, var=None)
        log("démarrage, attente", PREMIER, "s")
    elif e["phase"] == "calme":
        vue, (etiq, var) = TRAVAUX[e["i"]][0], TRAVAUX[e["i"]][1]
        if e["var"] != etiq:                                   # nouvelle variante : réglages, puis on attend que l'image se stabilise
            applique(var)
            e.update(var=etiq, t=maintenant, delai=max(e["delai"], ATTENTE))
        pose(vue)
        if maintenant - e["t"] >= e["delai"]:
            w, h = CAMS[vue]["resolution"]
            if ENV.get("VC_RES"):
                w, h = (int(x) for x in ENV["VC_RES"].lower().split("x"))
            f = SORTIE / (f"ue_{vue}_{etiq}.png" if etiq else f"ue_{vue}.png")
            if f.exists():
                f.unlink()
            unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), f'HighResShot {w}x{h} filename="{f.as_posix()}"')
            e.update(phase="ecriture", t=maintenant, fichier=f)
            log("capture demandée :", f)
    elif e["phase"] == "ecriture":
        f = e["fichier"]
        if (f.exists() and f.stat().st_size > 0 and maintenant - e["t"] > 3) or maintenant - e["t"] > 90:
            log("capture", "ok" if f.exists() else "ABSENTE", f)
            e["i"] += 1
            if e["i"] >= len(TRAVAUX):
                e["phase"] = "fin"
            else:
                e.update(phase="calme", t=maintenant, delai=ATTENTE)
    elif e["phase"] == "fin":
        unreal.unregister_slate_post_tick_callback(handle)
        if any("n" in v for _, v in TRAVAUX):
            import ciel
            ciel.regle_nuit(0.0)                        # la valeur par défaut de MPC_Ville est enregistrée : on la remet à 0 (jour)
        log("terminé")
        unreal.SystemLibrary.execute_console_command(UES.get_editor_world(), "QUIT_EDITOR")


handle = unreal.register_slate_post_tick_callback(tick)
