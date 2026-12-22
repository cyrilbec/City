"""Éclairage du Vieux Carré dans Unreal : soleil, atmosphère, ciel, nuages, brume, post-traitement, Lumen ; mode de nuit.

Appelé par importer.py (étape `lumiere`, et à la création du niveau) et par capture.py. Les acteurs sont retrouvés par leur nom (label) dans le
niveau ouvert, créés s'ils manquent : on peut donc rejouer sans reconstruire le niveau (dossier `Lumiere` de l'Outliner).

Échelle des unités : le soleil vaut 10 lux (comme dans les premiers essais) ; l'exposition manuelle (`EXPOSITION_JOUR`) la ramène à l'image. Les
émissions des matériaux (materiaux_ue.EM_UNITE) sont rapportées à cette échelle : une surface blanche au soleil à 45 degrés vaut 10 x cos(45) / pi = 2,25.
"""
import importlib
import json
import math
import os
from pathlib import Path

import unreal

ENV = os.environ
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
DOSSIER = "Lumiere"
MAT = "/Game/Ville/Materiaux"

def rgb(r, g, b):
    """Couleur 8 bits : le constructeur positionnel d'unreal.Color est dans l'ordre mémoire (b, g, r, a) : unreal.Color(255, 0, 0) est BLEU. On nomme donc les champs."""
    return unreal.Color(r=int(r), g=int(g), b=int(b), a=255)


# réglages (variables d'environnement pour les essais)
EXPOSITION_JOUR = float(ENV.get("VC_EXPOSITION") or 11.05)       # auto_exposure_bias (exposition manuelle) de jour : rues étroites (la plus grande part du quartier) ; place et altitude : volumes PP_Zone_* (optique_ue.py)
EXPOSITION_NUIT = float(ENV.get("VC_EXPOSITION_NUIT") or 10.15)
SOLEIL_LUX = float(ENV.get("VC_SOLEIL") or 10.0)
SOLEIL_NUIT = float(ENV.get("VC_SOLEIL_NUIT") or 1.2)
CIEL_JOUR = float(ENV.get("VC_CIEL") or 0.9)
CIEL_NUIT = float(ENV.get("VC_CIEL_NUIT") or 0.6)
COULEUR_CIEL_JOUR = rgb(255, 238, 215)           # le ciel de jour est réchauffé : l'ombre bleue de la première version était trop froide
COULEUR_CIEL_NUIT = rgb(255, 225, 200)           # lumière du ciel de nuit : neutre-chaude, sinon les murs sont bleus (Cycles : murs orangés par les lampes)
COULEUR_SOLEIL_NUIT = rgb(205, 215, 255)
COULEUR_SOLEIL_JOUR = rgb(255, 254, 252)         # presque neutre : un soleil franchement chaud donnait un jour sépia (b/r .34 pour .81 dans Cycles)
LAMPE_MULT = float(ENV.get("VC_LAMPES") or 2.0)               # facteur sur l'intensité des lampes (créées et rejouées par bascule) : une lampe par lanterne, depuis que les doublons (2 x 2187) sont supprimés, 2 = l'éclairage du jeu d'avant
# lampes de nuit : module -> (candelas, couleur, rayon d'atténuation cm). ~2300 K pour les lanternes, ~2200 K pour le gaz.
LAMPES = {"street_lantern": (350.0, (1.0, 0.7, 0.4), 1200.0), "gas_lamp": (140.0, (1.0, 0.62, 0.32), 800.0)}
# Étalonnage du 22/12 calé sur les photos de references/french_quarter (UNREAL.md, « Étalonnage sur les photos ») : noirs plus profonds, blancs plus clairs, dominante orange retirée.
# étalonnage de jour (tonemapper « filmic » réglé pour approcher AgX Medium High Contrast de Cycles : sommets moins brûlés, ombres relevées, couleurs moins saturées)
FILM = dict(film_slope=float(ENV.get("VC_FS") or 0.88), film_toe=float(ENV.get("VC_FT") or 0.55), film_shoulder=float(ENV.get("VC_FH") or 0.26),
            film_black_clip=0.0, film_white_clip=0.04)
SATURATION = float(ENV.get("VC_SAT") or 0.97)
CONTRASTE = float(ENV.get("VC_CON") or 1.08)
TEMPERATURE = float(ENV.get("VC_TEMP") or 6300)      # plus haut = image plus chaude
# Ombres : la lumière du ciel d'Unreal (capture temps réel) ignore la teinte de SkyLight.light_color et reste très bleue, là où Cycles a des ombres neutres-chaudes
# (rebonds multiples). On réchauffe donc le ciel capturé (facteur de luminance de l'atmosphère) et les ombres de l'image (gain des ombres du post-traitement).
LUMINANCE_JOUR = (1.0, 0.98, 0.96)
GAIN_OMBRES_JOUR, MAX_OMBRES_JOUR = tuple(float(v) for v in (ENV.get("VC_GAIN_OMBRES") or "1.3,1.27,1.22").split(",")), float(ENV.get("VC_MAX_OMBRES") or 0.3)    # ombres relevées : Lumen laisse les rues à l'ombre bien plus noires que Cycles
GAIN_OMBRES_NUIT, MAX_OMBRES_NUIT = (1.0, 1.0, 1.0), 0.45
SATURATION_NUIT = 0.92
LUMINANCE_NUIT = tuple(float(v) for v in (ENV.get("VC_LUMINANCE_NUIT") or "20,130,520").split(","))
BRUME_JOUR = float(ENV.get("VC_BRUME") or 0.003)
# Optique et exposition locale (comme blender/optique.py : voile sur les hautes lumières le jour, halos de nuit, vignettage léger, grain très fin, brume qui noie l'horizon).
# Réglages d'essai : variables VC_* ou variantes `o_*` de capture.py (voir optique_ue.essai) ; l'exposition selon le lieu est dans optique_ue.py (volumes PP_Zone_*).
GRAIN = float(ENV.get("VC_GRAIN") or 0.08)
OPTIQUE_JOUR = dict(bloom_intensity=0.45, vignette_intensity=0.38, film_grain_intensity=GRAIN, scene_fringe_intensity=0.2, sharpen=0.3)     # objectif : léger liseré de couleur aux bords, netteté
OPTIQUE_NUIT = dict(bloom_intensity=float(ENV.get("VC_BLOOM_NUIT") or 0.6), vignette_intensity=0.4, film_grain_intensity=GRAIN * 1.4)
if hasattr(unreal, "BloomMethod"):                       # halos par convolution (FFT) la nuit : étoiles et halos des lampes, plus proches des halos de Cycles que le bloom standard
    OPTIQUE_NUIT["bloom_method"] = unreal.BloomMethod.BM_FFT
    OPTIQUE_JOUR["bloom_method"] = unreal.BloomMethod.BM_SOG
# exposition locale du moteur : tasse les hautes lumières (ciel, murs au soleil) et relève les ombres (galeries, rues étroites) sans toucher aux tons moyens
EXPO_LOCALE_JOUR = dict(local_exposure_highlight_contrast_scale=float(ENV.get("VC_LXH") or 0.95), local_exposure_shadow_contrast_scale=float(ENV.get("VC_LXS") or 0.48),
                        local_exposure_detail_strength=1.0)
EXPO_LOCALE_NUIT = dict(local_exposure_highlight_contrast_scale=0.82, local_exposure_shadow_contrast_scale=0.82, local_exposure_detail_strength=1.0)
# brume d'horizon : la perspective aérienne de l'atmosphère est étirée (le fleuve et les faubourgs lointains prennent la couleur du ciel, comme la brume de Cycles : 1 200 à 4 000 m)
PERSPECTIVE_ECHELLE = float(ENV.get("VC_PERSPECTIVE") or 4.0)
NOM_PERSPECTIVE = next((p for p in dir(unreal.SkyAtmosphereComponent) if "aerial" in p and "view_distance_scale" in p), "aerial_pespective_view_distance_scale")   # (le moteur écrit « Pespective »)


def log(*a):
    print("[ciel]", *a, flush=True)
    unreal.log("[ciel] " + " ".join(str(x) for x in a))


def regle(obj, **props):
    for k, v in props.items():
        try:
            obj.set_editor_property(k, v)
        except Exception as e:
            log("propriété ignorée :", type(obj).__name__, k, str(e)[:70])


def trouve(cls, label):
    for a in EAS.get_all_level_actors():
        if isinstance(a, cls) and a.get_actor_label() == label:
            return a
    return None


def acteur(cls, label, loc=(0, 0, 0)):
    """L'acteur de ce nom s'il existe (mis à jour en place), sinon un nouvel acteur, toujours chargé."""
    a = trouve(cls, label)
    if a is None:
        a = EAS.spawn_actor_from_class(cls, unreal.Vector(*loc), unreal.Rotator(0, 0, 0))
        a.set_actor_label(label)
        a.set_folder_path(DOSSIER)
        try:
            a.set_editor_property("is_spatially_loaded", False)
        except Exception as e:
            log("is_spatially_loaded non réglé :", label, str(e)[:50])
    return a


def direction_soleil(elev, azim):
    """Direction (de la lumière) en lacet/tangage d'Unreal d'après l'élévation et l'azimut de Blender (azimut depuis +x, anti-horaire vu de dessus)."""
    ux, uy, uz = math.cos(math.radians(elev)) * math.cos(math.radians(azim)), -math.cos(math.radians(elev)) * math.sin(math.radians(azim)), math.sin(math.radians(elev))
    fx, fy, fz = -ux, -uy, -uz
    return math.degrees(math.asin(fz)), math.degrees(math.atan2(fy, fx))


def pp_regle(s, **kw):
    """Règle des champs d'un FPostProcessSettings : coche `override_<champ>` en même temps."""
    for k, v in kw.items():
        for nom, val in ((f"override_{k}", True), (k, v)):
            try:
                s.set_editor_property(nom, val)
            except Exception as e:
                log("post-traitement :", nom, "ignoré :", str(e)[:60])
                break


def applique_jour(cams, ref="square"):
    """Soleil d'après la vue `ref` de cameras.json, ciel, nuages, brume, post-traitement."""
    c0 = cams.get(ref) or next(iter(cams.values()), {})
    pitch, yaw = direction_soleil(c0.get("soleil_elevation_deg", 45.0), c0.get("soleil_azimut_deg", -143.0))
    soleil = acteur(unreal.DirectionalLight, "Soleil", (0, 0, 50000))
    soleil.set_actor_rotation(unreal.Rotator(0, pitch, yaw), False)
    c = soleil.get_component_by_class(unreal.DirectionalLightComponent)
    regle(c, mobility=unreal.ComponentMobility.MOVABLE, intensity=SOLEIL_LUX, light_color=COULEUR_SOLEIL_JOUR,
          atmosphere_sun_light=True, atmosphere_sun_light_index=0, cast_cloud_shadows=True, cast_shadows=True,
          light_source_angle=0.5357, light_source_soft_angle=1.0)
    atm = acteur(unreal.SkyAtmosphere, "Atmosphere")
    regle(atm.get_component_by_class(unreal.SkyAtmosphereComponent), multi_scattering_factor=1.0,
          sky_luminance_factor=unreal.LinearColor(LUMINANCE_JOUR[0], LUMINANCE_JOUR[1], LUMINANCE_JOUR[2], 1.0),
          **{NOM_PERSPECTIVE: PERSPECTIVE_ECHELLE})
    sl = acteur(unreal.SkyLight, "CielLumiere", (0, 0, 20000))
    slc = sl.get_component_by_class(unreal.SkyLightComponent)
    regle(slc, mobility=unreal.ComponentMobility.MOVABLE, real_time_capture=True, source_type=unreal.SkyLightSourceType.SLS_CAPTURED_SCENE,
          intensity=CIEL_JOUR, light_color=COULEUR_CIEL_JOUR, lower_hemisphere_is_black=False, cast_shadows=True)
    acteur(unreal.VolumetricCloud, "Nuages")
    fog = acteur(unreal.ExponentialHeightFog, "Brume")
    regle(fog.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=BRUME_JOUR, fog_height_falloff=0.25, start_distance=8000.0,
          enable_volumetric_fog=True, volumetric_fog_distance=12000.0)
    pp = acteur(unreal.PostProcessVolume, "PostTraitement")
    regle(pp, unbound=True)
    s = pp.get_editor_property("settings")
    pp_regle(s, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=EXPOSITION_JOUR,
             white_temp=TEMPERATURE, **OPTIQUE_JOUR, **EXPO_LOCALE_JOUR, **FILM)
    pp_regle(s, color_gain_shadows=unreal.Vector4(*GAIN_OMBRES_JOUR, 1.0), color_correction_shadows_max=MAX_OMBRES_JOUR)
    pp_regle(s, color_contrast=unreal.Vector4(1.0, 1.0, 1.0, CONTRASTE), color_saturation=unreal.Vector4(SATURATION, SATURATION, SATURATION, 1.0), reflection_method=getattr(unreal.ReflectionMethod, "LUMEN", None))
    pp_regle(s, lumen_scene_lighting_quality=2.0, lumen_final_gather_quality=2.0, lumen_reflection_quality=2.0,
             lumen_scene_detail=2.0, lumen_scene_view_distance=20000.0)
    pp.set_editor_property("settings", s)
    log("jour : soleil", round(pitch, 1), round(yaw, 1), "; exposition", EXPOSITION_JOUR)


def reglages_nuit(s):
    """Complète des réglages de post-traitement (copie de ceux du jour) avec ceux de la nuit : exposition, ombres, saturation, optique. Sert à `bascule` (éditeur) et au volume PP_Nuit (jeu)."""
    try:
        s = s.copy()        # get_editor_property("settings") renvoie une référence : sans copie, les réglages de nuit écrasaient ceux du volume de jour (PostTraitement)
    except AttributeError:
        pass
    pp_regle(s, auto_exposure_bias=EXPOSITION_NUIT, color_gain_shadows=unreal.Vector4(*GAIN_OMBRES_NUIT, 1.0), color_correction_shadows_max=MAX_OMBRES_NUIT,
             color_saturation=unreal.Vector4(*([SATURATION_NUIT] * 3), 1.0), **OPTIQUE_NUIT, **EXPO_LOCALE_NUIT)
    return s


def sans_ombre_plaques():
    """Les salissures de façade (`*_sal`) sont des plaques à 4 mm du mur : pas d'ombre portée (comme dans Blender, visible_shadow)."""
    n = 0
    lb = unreal.WorldPartitionBlueprintLibrary                    # niveau partitionné : charger tous les acteurs avant de les parcourir
    lb.load_actors([d.guid for d in lb.get_actor_descs()])
    for a in EAS.get_all_level_actors():
        if isinstance(a, unreal.StaticMeshActor) and a.get_actor_label().endswith("_sal"):
            comp = a.get_component_by_class(unreal.StaticMeshComponent)
            comp.set_editor_property("cast_shadow", False)
            n += 1
    log("plaques sans ombre :", n)


# ------------------------------------------------------------------ nuit
def lit_instances(chemin):
    """-> {nom de module: array('f') de n x 16 flottants} (même lecture que importer.py)."""
    import struct
    import sys
    from array import array
    with open(chemin, "rb") as f:
        f.read(8)
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        data0 = f.tell()
        res = {}
        for m in head["modules"]:
            if m["nom"] in ("street_lantern", "gas_lamp"):
                f.seek(data0 + m["decalage_octets"])
                a = array("f")
                a.frombytes(f.read(m["nombre"] * 64))
                if sys.byteorder != "little":
                    a.byteswap()
                res[m["nom"]] = a
    return res


def regle_nuit(valeur):
    """Valeur par défaut du paramètre `Nuit` de MPC_Ville (0 de jour, 1 de nuit) : les émissifs, vitres éclairées et lampes la lisent."""
    c = unreal.load_asset(f"{MAT}/MPC_Ville")
    ps = c.get_editor_property("scalar_parameters")
    for p in ps:
        if str(p.get_editor_property("parameter_name")) == "Nuit":
            p.set_editor_property("default_value", float(valeur))
    c.set_editor_property("scalar_parameters", ps)
    unreal.EditorAssetLibrary.save_loaded_asset(c)
    try:                                                     # et dans l'instance du monde ouvert (sinon la valeur n'est lue qu'au rechargement)
        mondes = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
        unreal.MaterialLibrary.set_scalar_parameter_value(mondes, c, "Nuit", float(valeur))
    except Exception as e:
        log("MPC non réglé dans le monde :", str(e)[:80])


def efface_lampes():
    n = 0
    lb = unreal.WorldPartitionBlueprintLibrary                    # niveau partitionné : les lampes d'une case non chargée ne seraient pas vues (doublons au rejeu)
    guids = [d.guid for d in lb.get_actor_descs() if str(d.folder_path) == f"{DOSSIER}/Lampes"]
    if guids:
        lb.load_actors(guids)
    for a in EAS.get_all_level_actors():
        if a.get_folder_path() == f"{DOSSIER}/Lampes":
            a.destroy_actor()
            n += 1
    return n


ETIQUETTE_LAMPES = "LampeNuit"
UES = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)


def classe_lampe():
    """`BP_LampeNuit` (graphisme.py : la lampe suit MPC_Ville.Nuit toute seule, aussi dans les cases chargées plus tard) ; à défaut un PointLight ordinaire."""
    bp = unreal.load_asset(f"/Game/Ville/BP_LampeNuit") if unreal.EditorAssetLibrary.does_asset_exist("/Game/Ville/BP_LampeNuit") else None
    return bp.generated_class() if bp else unreal.PointLight


def cree_lampes(export, centre_m, rayon_m):
    """Un point de lumière par lanterne et par réverbère à gaz à moins de `rayon_m` du point `centre_m` (lecture de instances.bin ; `centre_m` None : toute la ville).
    Les lampes sont éteintes (composant invisible) et portent l'étiquette `LampeNuit` : `bascule(True)` les allume."""
    inst = lit_instances(export / "instances.bin")
    reglages = {"street_lantern": 3.75, "gas_lamp": 0.1}
    n = 0
    for mod, dz in reglages.items():
        cd, col, rayon_att = LAMPES[mod]
        a = inst.get(mod)
        if a is None:
            continue
        for k in range(len(a) // 16):
            x, y, z = a[16 * k], a[16 * k + 1], a[16 * k + 2]
            if centre_m is not None and (x - centre_m[0]) ** 2 + (y - centre_m[1]) ** 2 > rayon_m ** 2:
                continue
            L = EAS.spawn_actor_from_class(classe_lampe(), unreal.Vector(x * 100, -y * 100, (z + dz) * 100))
            L.set_actor_label(f"Lampe_{mod}_{k}")
            L.set_folder_path(f"{DOSSIER}/Lampes")
            L.tags = [ETIQUETTE_LAMPES]
            c = L.get_component_by_class(unreal.PointLightComponent)
            regle(c, mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=cd * LAMPE_MULT,
                  light_color=rgb(255 * col[0], 255 * col[1], 255 * col[2]), attenuation_radius=rayon_att,
                  use_inverse_squared_falloff=True, source_radius=8.0, cast_shadows=True, allow_mega_lights=True)
            c.set_visibility(False)
            n += 1
    return n


def lampes_niveau(export, cams, rayon_m=None):
    """(Re)crée les lampes éteintes (toutes celles de la ville par défaut ; `VC_RAYON_LAMPES` limite à un rayon autour des vues `nuit` et `square`) : enregistrées avec le niveau."""
    rayon = rayon_m or float(ENV.get("VC_RAYON_LAMPES") or 0)               # 0 : toute la ville (MegaLights : les lampes ne coûtent que celles qui sont chargées)
    log("lampes déjà dans le niveau avant le rejeu :", efface_lampes())
    import projecteurs                                       # à part : un réglage de projecteur ne refait que l'étape `lampes`
    projecteurs = importlib.reload(projecteurs)
    n = 0
    if rayon <= 0:
        n = cree_lampes(export, None, 0)                                      # une seule passe : un point de lumière par lanterne et par réverbère de instances.bin
    else:
        for ref in ("nuit", "square"):
            lm = (cams.get(ref) or {}).get("lieu_m")
            if lm:
                n += cree_lampes(export, lm, rayon)
    log("lampes éteintes créées :", n, "; projecteurs des monuments :", projecteurs.cree(export))
    return n


# ------------------------------------------------------------------ bascule jour / nuit (aussi en jeu : touche N, voir bascule_nuit.py)
def _cams():
    export = Path(ENV.get("VC_EXPORT") or Path(unreal.Paths.project_dir()).parent.parent / "out" / "vieux_carre" / "unreal")
    return json.loads((export / "cameras.json").read_text(encoding="utf-8")), export


def monde():
    return UES.get_game_world() or UES.get_editor_world()


def lit_nuit(m=None):
    return unreal.MaterialLibrary.get_scalar_parameter_value(m or monde(), unreal.load_asset(f"{MAT}/MPC_Ville"), "Nuit")


def _tous(cls, m):
    return unreal.GameplayStatics.get_all_actors_of_class(m, cls)


def bascule(nuit, m=None):
    """Passe le monde `m` (jeu en cours, sinon éditeur) de jour à nuit ou l'inverse : soleil, ciel, atmosphère, exposition, MPC_Ville.Nuit, lampes."""
    m = m or monde()
    cams, _ = _cams()
    ref = "nuit" if nuit else "square"
    c0 = cams.get(ref) or {}
    pitch, yaw = direction_soleil(c0.get("soleil_elevation_deg", -4.0 if nuit else 45.0), c0.get("soleil_azimut_deg", 160 if nuit else -143.0))
    if nuit:                                         # sous l'horizon de 3 degrés : le crépuscule d'Unreal est plus clair que celui de la vue Cycles (-4)
        pitch, yaw = direction_soleil(float(ENV.get("VC_ELEV_NUIT") or -3.0), c0.get("soleil_azimut_deg", 160))
    for a in _tous(unreal.DirectionalLight, m):
        if a.get_actor_label() == "Soleil":
            a.set_actor_rotation(unreal.Rotator(0, pitch, yaw), False)
            c = a.get_component_by_class(unreal.DirectionalLightComponent)
            c.set_editor_property("intensity", SOLEIL_NUIT if nuit else SOLEIL_LUX)
            c.set_editor_property("light_color", COULEUR_SOLEIL_JOUR if not nuit else COULEUR_SOLEIL_NUIT)
    for a in _tous(unreal.SkyLight, m):
        c = a.get_component_by_class(unreal.SkyLightComponent)
        c.set_editor_property("intensity", CIEL_NUIT if nuit else CIEL_JOUR)
        c.set_editor_property("light_color", COULEUR_CIEL_NUIT if nuit else COULEUR_CIEL_JOUR)
        c.recapture_sky()
    for a in _tous(unreal.SkyAtmosphere, m):
        f = LUMINANCE_NUIT if nuit else LUMINANCE_JOUR
        a.get_component_by_class(unreal.SkyAtmosphereComponent).set_editor_property("sky_luminance_factor", unreal.LinearColor(f[0], f[1], f[2], 1.0))
    for a in _tous(unreal.PostProcessVolume, m):
        if a.get_actor_label().startswith("PP_Interieur"):       # volume de la nef (interieur.py) : son exposition ne change pas avec l'heure
            continue
        if a.get_actor_label().startswith("PP_Zone"):            # volumes d'exposition selon le lieu (optique_ue.py) : le jour seulement (en jeu PP_Nuit les couvre)
            a.set_editor_property("enabled", not nuit)
            continue
        if a.get_actor_label() == "PP_Nuit":
            continue
        st = a.get_editor_property("settings")
        pp_regle(st, auto_exposure_bias=EXPOSITION_NUIT if nuit else EXPOSITION_JOUR,
                 color_gain_shadows=unreal.Vector4(*(GAIN_OMBRES_NUIT if nuit else GAIN_OMBRES_JOUR), 1.0),
                 color_correction_shadows_max=MAX_OMBRES_NUIT if nuit else MAX_OMBRES_JOUR,
                 color_saturation=unreal.Vector4(*([SATURATION_NUIT if nuit else SATURATION] * 3), 1.0),
                 **(OPTIQUE_NUIT if nuit else OPTIQUE_JOUR), **(EXPO_LOCALE_NUIT if nuit else EXPO_LOCALE_JOUR))
        a.set_editor_property("settings", st)
    unreal.MaterialLibrary.set_scalar_parameter_value(m, unreal.load_asset(f"{MAT}/MPC_Ville"), "Nuit", 1.0 if nuit else 0.0)
    n = 0
    for a in unreal.GameplayStatics.get_all_actors_with_tag(m, ETIQUETTE_LAMPES):
        mod = next((k for k in LAMPES if k in a.get_actor_label()), None)
        for c in a.get_components_by_class(unreal.PointLightComponent):
            if mod:                                  # intensité, couleur et portée rejouées ici : on règle les lampes sans refaire le niveau
                cd, col, ray = LAMPES[mod]
                c.set_editor_property("intensity", cd * LAMPE_MULT)
                c.set_editor_property("light_color", rgb(255 * col[0], 255 * col[1], 255 * col[2]))
                c.set_editor_property("attenuation_radius", ray)
            c.set_visibility(bool(nuit))
        n += 1
    log("nuit" if nuit else "jour", ": lampes", n)


def applique_nuit(cams, ref="nuit", export=None):
    """Heure bleue dans l'éditeur (essais, captures) : crée les lampes si le niveau n'en a pas, puis `bascule(True)`."""
    if not unreal.GameplayStatics.get_all_actors_with_tag(monde(), ETIQUETTE_LAMPES):
        lampes_niveau(Path(export or ENV.get("VC_EXPORT") or "."), cams)
    regle_nuit(1.0)
    bascule(True)


def applique_mode_jour():
    regle_nuit(0.0)
    bascule(False)
