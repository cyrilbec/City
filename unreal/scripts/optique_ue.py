"""Exposition selon le lieu, ciel étoilé et lune, densité des lampes : ce que Cycles fait par vue (exposition de -3,5 place, -2,2 rue) et que le niveau n'avait pas.

Appelé par `ciel.py` (rien) ; se lance seul, avec carte graphique (le matériau du ciel ne se compile pas en `-nullrhi`) :
    UnrealEditor.exe VieuxCarre.uproject /Game/Ville/L_VieuxCarre -windowed -ResX=1280 -ResY=720 -nosplash "-ExecCmds=py E:/Cities/CityGame/unreal/scripts/optique_ue.py"
(variables : VC_ZONES=0 pour ne pas poser les volumes d'exposition, VC_ETOILES=0 pour ne pas poser le ciel étoilé ; l'éditeur se ferme à la fin, le niveau est enregistré.)
Rejouable : les acteurs sont retrouvés par leur nom (dossier `Lumiere`), les assets sont recréés.

Contenu :
  - volumes de post-traitement `PP_Zone_<nom>` (priorité 0,2 : au-dessus du volume global, sous `PP_Nuit` 0,5 et `PP_Interieur` 1) : exposition manuelle décalée par lieu
    (place Jackson, altitude) ; le fondu (`blend_radius`) donne l'adaptation de l'oeil quand on passe d'une zone à l'autre ; l'exposition locale du moteur (ciel.EXPO_LOCALE_*) est dans
    le volume global. La nuit, `PP_Nuit` et `ciel.bascule` les écartent.
  - `M_CielEtoile` et l'acteur `CielEtoile` : sphère de 8 km, matériau additif sans éclairage : étoiles procédurales (plus visibles loin des lampes : texture `T_DensiteLampes` lue à la
    position de la caméra), lune, ; tout est multiplié par `MPC_Ville.Nuit` (invisible le jour).
  - `essai(var)` : variantes `o_*` de capture.py pour régler tout cela sans rien enregistrer.
"""
import json
import math
import os
import struct
import sys
import time
import zlib
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ciel                                        # noqa: E402

ENV = os.environ
T0 = time.time()
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
MAT = "/Game/Ville/Materiaux"
EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

# ------------------------------------------------------------------ zones d'exposition (cm Unreal : x comme Blender, y = -y de Blender)
# (nom, boîte x0 y0 z0 x1 y1 z1, décalage d'exposition par rapport à ciel.EXPOSITION_JOUR (+ = plus clair), fondu cm)
DELTA_PLACE = float(ENV.get("VC_DELTA_PLACE") or -0.85)
DELTA_ALTITUDE = float(ENV.get("VC_DELTA_ALT") or -0.8)
ALTITUDE_LX = dict(local_exposure_highlight_contrast_scale=float(ENV.get("VC_ALT_LXH") or 0.7))      # vue aérienne : le ciel et les toits au soleil sont tassés davantage
ZONES = [
    # place Jackson : îlot du square (Blender x -42..52, y -320..-225) et ses rues, de la façade de la cathédrale à Decatur
    ("Place", (-5400.0, 21300.0, -1000.0, 6400.0, 33200.0, 9000.0), DELTA_PLACE, 1500.0, None),
    # vue aérienne : au-dessus des toits (35 m), toute la ville ; le fondu vertical suit la montée
    ("Altitude", (-400000.0, -400000.0, 3500.0, 400000.0, 400000.0, 200000.0), DELTA_ALTITUDE, 2500.0, ALTITUDE_LX),
]
PRIORITE_ZONE = 0.2


def log(*a):
    print(f"[optique_ue {time.time() - T0:6.1f}s]", *a, flush=True)
    unreal.log("[optique_ue] " + " ".join(str(x) for x in a))


def zone(nom, boite, delta, fondu, extra=None, priorite=PRIORITE_ZONE):
    x0, y0, z0, x1, y1, z1 = boite
    centre = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    a = ciel.acteur(unreal.PostProcessVolume, f"PP_Zone_{nom}", centre)
    a.set_actor_location(unreal.Vector(*centre), False, True)
    a.set_actor_scale3d(unreal.Vector((x1 - x0) / 200.0, (y1 - y0) / 200.0, (z1 - z0) / 200.0))     # le volume neuf est un cube de 2 m
    ciel.regle(a, unbound=False, priority=priorite, blend_radius=float(fondu), blend_weight=1.0, enabled=True)
    s = a.get_editor_property("settings")
    ciel.pp_regle(s, auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=ciel.EXPOSITION_JOUR + delta, **(extra or {}))
    a.set_editor_property("settings", s)
    return a


def pose_zones(deltas=None, extra=None):
    """(Re)pose les volumes d'exposition ; `deltas` {nom: décalage} remplace ceux de ZONES (essais)."""
    n = 0
    for nom, boite, delta, fondu, ex in ZONES:
        zone(nom, boite, (deltas or {}).get(nom, delta), fondu, {**(ex or {}), **((extra or {}).get(nom) or {})})
        n += 1
    log("volumes d'exposition :", n)


def refait_pp_nuit():
    """Copie les réglages du jour dans le volume `PP_Nuit` (jeu) avec ceux de la nuit : à rejouer quand le jour change (optique, exposition locale)."""
    jour = ciel.trouve(unreal.PostProcessVolume, "PostTraitement")
    nuit = next((x for x in EAS.get_all_level_actors() if x.get_actor_label() == "PP_Nuit"), None)
    if jour is None or nuit is None:
        log("PP_Nuit ou PostTraitement absent : rien refait")
        return
    c = nuit.get_component_by_class(unreal.PostProcessComponent)
    c.set_editor_property("settings", ciel.reglages_nuit(jour.get_editor_property("settings")))
    log("PP_Nuit remis à jour")


# ------------------------------------------------------------------ densité des lampes (texture lue par le ciel étoilé)
# couverture : x -800..800 m, y -400..400 m (cm Unreal : y = -y de Blender) ; 256 x 128 cases de 6,25 m
TEX_X0, TEX_X1, TEX_Y0, TEX_Y1 = -80000.0, 80000.0, -40000.0, 40000.0
TEX_W, TEX_H = 256, 128


def png_gris(chemin, w, h, octets):
    brut = b"".join(b"\x00" + bytes(octets[y * w:(y + 1) * w]) for y in range(h))

    def bloc(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin).write_bytes(b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(brut)) + bloc(b"IEND", b""))


def densite_lampes():
    """Nombre de lampes (lanternes + gaz) par case, flou gaussien d'environ 70 m, normalisé (le 97e centile vaut 1) : écrit une image grise et la rend importable."""
    inst = ciel.lit_instances(EXPORT / "instances.bin")
    g = [0.0] * (TEX_W * TEX_H)
    for a in inst.values():
        for k in range(len(a) // 16):
            x, y = a[16 * k] * 100.0, -a[16 * k + 1] * 100.0
            i = int((x - TEX_X0) / (TEX_X1 - TEX_X0) * TEX_W)
            j = int((y - TEX_Y0) / (TEX_Y1 - TEX_Y0) * TEX_H)
            if 0 <= i < TEX_W and 0 <= j < TEX_H:
                g[j * TEX_W + i] += 1.0
    for _ in range(4):                                       # 4 passes de flou en boîte de 7 cases (43 m), séparables : environ une gaussienne de 70 m
        for axe in (0, 1):
            h = [0.0] * len(g)
            for j in range(TEX_H):
                for i in range(TEX_W):
                    s = 0.0
                    for d in range(-3, 4):
                        ii, jj = (i + d, j) if axe == 0 else (i, j + d)
                        if 0 <= ii < TEX_W and 0 <= jj < TEX_H:
                            s += g[jj * TEX_W + ii]
                    h[j * TEX_W + i] = s / 7.0
            g = h
    vals = sorted(v for v in g if v > 0)
    ref = vals[int(0.97 * len(vals))] if vals else 1.0
    octets = [min(255, int(255 * v / ref)) for v in g]
    f = PROJET / "Intermediate" / "VC_tex" / "densite_lampes.png"
    png_gris(f, TEX_W, TEX_H, octets)
    log("densité des lampes :", len(vals), "cases non vides, référence", round(ref, 2))
    return f


def importe_densite():
    f = densite_lampes()
    chemin = f"{MAT}/T_DensiteLampes"
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(f), MAT, "T_DensiteLampes"
    t.automated, t.save, t.replace_existing = True, False, True
    AT.import_asset_tasks([t])
    tex = unreal.load_asset(chemin)
    for k, v in dict(srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_DEFAULT, mip_gen_settings=unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS,
                     address_x=unreal.TextureAddress.TA_CLAMP, address_y=unreal.TextureAddress.TA_CLAMP, filter=unreal.TextureFilter.TF_BILINEAR).items():
        try:
            tex.set_editor_property(k, v)
        except Exception as e:
            log("réglage de texture ignoré :", k, str(e)[:60])
    EAL.save_loaded_asset(tex)
    return chemin


# ------------------------------------------------------------------ matériau du ciel étoilé
# Direction D (unitaire, du regard vers le point de la sphère), M direction de la lune, P pollution lumineuse (0 à 1, texture de densité des lampes à la position de la caméra),
# N = MPC_Ville.Nuit, V visibilité générale des étoiles, K taille angulaire de la lune (rayon, radians), PH phase (-1 nouvelle, 1 pleine ; décale le terminateur).
CODE_CIEL = """
float3 d = normalize(D);
float3 m = normalize(M);
float haut = saturate((d.z - 0.02) / 0.40);
haut = haut * haut * (3.0 - 2.0 * haut);                 // fondu vers l'horizon : la brume basse éteint les étoiles
// étoiles : cellules 3D sur la sphère unité (donc les étoiles ne bougent pas avec la caméra)
float3 p = d * DENS;
float3 c = floor(p);
float3 f = p - c;
float h1 = frac(sin(dot(c, float3(12.9898, 78.233, 37.719))) * 43758.5453);
float h2 = frac(sin(dot(c, float3(39.346, 11.135, 83.155))) * 24634.6345);
float h3 = frac(sin(dot(c, float3(73.156, 52.235, 9.151))) * 12345.6789);
float h4 = frac(sin(dot(c, float3(27.783, 91.514, 46.367))) * 51234.5678);
float3 o = float3(h1, h2, h3) * 0.5 + 0.25;
float r2 = dot(f - o, f - o);
float mag = h4 * h4;                                     // la plupart des étoiles sont faibles
float seuil = P * 0.9;                                   // sous les lampes, seules les plus brillantes restent
float vis = saturate((mag - seuil) / max(1.0 - seuil, 0.05));
float taille = 0.016 + 0.030 * mag;
float etoile = exp(-r2 / taille) * step(PR, frac(h2 * 13.7 + h3 * 5.1)) * vis;
float3 teinte = lerp(float3(0.75, 0.85, 1.0), float3(1.0, 0.88, 0.7), frac(h3 * 9.3));
float3 col = teinte * etoile * (0.15 + 1.1 * mag) * V * haut;
// lune : disque, terminateur (phase), halo
float ca = dot(d, m);
float ang = acos(clamp(ca, -1.0, 1.0));
float3 t1 = normalize(cross(m, float3(0, 0, 1)));
float3 t2 = cross(m, t1);
float3 u = d - m * ca;
float ux = dot(u, t1) / K;
float uy = dot(u, t2) / K;
float disque = 1.0 - smoothstep(K * 0.94, K * 1.0, ang);
float rr = sqrt(saturate(1.0 - uy * uy));
float lum = smoothstep(-0.05, 0.05, ux - PH * rr) * 0.988 + 0.012;     // face éclairée, face cendrée
float3 lune = float3(1.0, 0.96, 0.88) * disque * lum * LUNE;
float halo = pow(saturate(ca), 2500.0) * 0.25 + pow(saturate(ca), 200.0) * 0.04;
lune += float3(0.85, 0.9, 1.0) * halo * LUNE;
col += (lune * (1.0 - 0.6 * P) + 0.0) * saturate(d.z * 6.0 + 0.5);
return col;
"""


def materiau_etoiles(chemin_densite):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import importlib
    import graphe_mat
    importlib.reload(graphe_mat)
    from graphe_mat import Graphe, X
    nom = "M_CielEtoile"
    chemin = f"{MAT}/{nom}"
    if EAL.does_asset_exist(chemin):
        m = unreal.load_asset(chemin)
        MEL.delete_all_material_expressions(m)
    else:
        m = AT.create_asset(nom, MAT, unreal.Material, unreal.MaterialFactoryNew())
    for k, v in (("shading_model", unreal.MaterialShadingModel.MSM_UNLIT), ("blend_mode", unreal.BlendMode.BLEND_ADDITIVE), ("two_sided", True)):
        try:
            m.set_editor_property(k, v)
        except Exception as e:
            log("propriété du matériau ignorée :", k, str(e)[:60])
    for k, v in (("apply_fogging", False), ("disable_depth_test", False), ("allow_negative_emissive_color", False)):
        try:
            m.set_editor_property(k, v)
        except Exception as e:
            log("propriété du matériau ignorée :", k, str(e)[:60])
    g = Graphe(m)
    cam = X(g, g.n("CameraVectorWS"))
    dirv = cam * -1.0
    # pollution lumineuse : texture lue à la position de la caméra
    cp = X(g, g.n(unreal.MaterialExpressionCameraPositionWS))
    uv = (cp.rg - (TEX_X0, TEX_Y0)) / (TEX_X1 - TEX_X0, TEX_Y1 - TEX_Y0)
    dens = g.tex("Densite", chemin_densite, "lin", uv=uv, groupe="Ciel")
    pol = g.sat(dens.r * g.sp("Pollution", 0.7, "Ciel"))
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    az, el = (float(v) for v in (ENV.get("VC_LUNE") or "175,14").split(","))           # azimut (Blender, depuis +x anti-horaire) et élévation de la lune
    ux, uy, uz = math.cos(math.radians(el)) * math.cos(math.radians(az)), -math.cos(math.radians(el)) * math.sin(math.radians(az)), math.sin(math.radians(el))
    lune_dir = g.vp("LuneDir", (ux, uy, uz), "Ciel")
    code = CODE_CIEL.replace("DENS", "160.0")
    e = g.custom(code, {"D": dirv, "M": lune_dir, "P": pol, "V": g.sp("Etoiles", 1.5, "Ciel"), "K": g.sp("LuneRayon", 0.0105, "Ciel"), "PH": g.sp("LunePhase", -0.4, "Ciel"),
                        "LUNE": g.sp("LuneEclat", 4.0, "Ciel"), "PR": g.sp("Presence", 0.97, "Ciel")}, 3, "ciel_etoile")
    g.sortie("emis", e * nuit)
    try:
        MEL.recompile_material(m)
    except Exception as ex:
        log("matériau non compilé :", str(ex)[:80])
    EAL.save_loaded_asset(m)
    if graphe_mat.ECHECS:
        log("échecs du graphe :", graphe_mat.ECHECS[-8:])
    return m


# ------------------------------------------------------------------ acteur : sphère du ciel
# ------------------------------------------------------------------ brume d'horizon (vue aérienne : la bande d'eau du fleuve se noie dans la brume, comme dans Cycles avec optique.py)
# Brume exponentielle existante (acteur « Brume », créé par ciel.py) : voile humide dès 100 m, qui détache les plans d'une rue comme sur les photos (0,035 essayé : trop épais, surtout la nuit).
BRUME_LOINTAINE = dict(fog_density=float(ENV.get("VC_BRUME_LOIN") or 0.015), start_distance=float(ENV.get("VC_BRUME_DEBUT") or 10000.0),
                       fog_height_falloff=float(ENV.get("VC_BRUME_CHUTE") or 0.15),
                       # la brume prend la couleur de l'atmosphère, trop bleue et sombre : bande bleue à l'horizon vue d'en haut. Blanchie jusqu'à la clarté du ciel bas (22/12)
                       sky_atmosphere_ambient_contribution_color_scale=unreal.LinearColor(*(float(v) for v in (ENV.get("VC_BRUME_TEINTE") or "3.8,2.5,1.55").split(",")), 1.0))


def pose_brume():
    for a in EAS.get_all_level_actors():
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), **BRUME_LOINTAINE)
            log("brume d'horizon :", BRUME_LOINTAINE)


def pose_etoiles():
    chemin_d = importe_densite()
    m = materiau_etoiles(chemin_d)
    a = ciel.acteur(unreal.StaticMeshActor, "CielEtoile", (0, 0, 0))
    comp = a.get_component_by_class(unreal.StaticMeshComponent)
    comp.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    a.set_actor_scale3d(unreal.Vector(16000.0, 16000.0, 16000.0))                    # rayon 50 cm x 16 000 = 8 km
    comp.set_material(0, m)
    ciel.regle(comp, cast_shadow=False, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, affect_distance_field_lighting=False,
               visible_in_ray_tracing=False, visible_in_real_time_sky_captures=False, visible_in_reflection_captures=False, can_character_step_up_on=unreal.CanBeCharacterBase.ECB_NO,
               generate_overlap_events=False, receives_decals=False)
    comp.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    try:
        a.set_editor_property("hlod_layer", None)
    except Exception as e:
        log("hlod_layer non réglé :", str(e)[:60])
    log("ciel étoilé posé")
    return a


# ------------------------------------------------------------------ profondeur de champ très légère, préréglage Photo (F3) seulement
# Le préréglage F3 est une suite de commandes de console de BP_Promeneur (graphisme.py) : on ne touche pas à ce graphe. `BP_OptiquePhoto` (acteur neuf, volume de post-traitement
# `PP_Photo` désactivé au départ) lit deux fois par seconde `r.ScreenPercentage` : à 100 (DLAA de F3, F1 et F2 sont à 50 et 67) il active le volume.
DOF = dict(depth_of_field_fstop=float(ENV.get("VC_DOF_F") or 1.6), depth_of_field_focal_distance=float(ENV.get("VC_DOF_DIST") or 900.0),
           depth_of_field_sensor_width=24.576, depth_of_field_blade_count=7, depth_of_field_min_fstop=1.2)


def bp_photo():
    import graphisme as G
    bp, neuf = G.bp_vide("BP_OptiquePhoto", unreal.Actor)
    if not neuf and EAL.get_metadata_tag(bp, "VC_optique") != "1":
        raise RuntimeError("BP_OptiquePhoto existe mais son graphe est incomplet : supprimer Content/Ville/BP_OptiquePhoto.uasset")
    if neuf:
      try:
          sub = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
          handles = sub.k2_gather_subobject_data_for_blueprint(bp)
          h, _ = sub.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.PostProcessComponent, blueprint_context=bp))
          sub.rename_subobject(h, "Photo")
          gr = G.Graphe(bp)
          gr.debut("entry self.ReceiveBeginPlay", 0)
          gr.suite("self.SetActorTickInterval", TickInterval="0.5")
          gr.debut("entry self.ReceiveTick", 400)
          c = gr.pur("Actor.GetComponentByClass", ComponentClass="/Script/Engine.PostProcessComponent")
          k = gr.suite("cast PostProcessComponent")
          G.lie(G.pin(c, "ReturnValue"), G.pin(k, "Object"))
          v = gr.pur("KismetSystemLibrary.GetConsoleVariableFloatValue", VariableName="r.ScreenPercentage")
          plus = gr.pur("KismetMathLibrary.GreaterEqual_DoubleDouble")
          G.lie(G.pin(v, "ReturnValue"), G.pin(plus, "A"))
          G.pin(plus, "B").set_pin_value("99.0")
          e = gr.suite("set PostProcessComponent.bEnabled")
          G.lie(G.pin(k, debut="As"), G.pin(e, "self"))
          G.lie(G.pin(plus, "ReturnValue"), G.pin(e, "bEnabled"))
          G.L.compile_blueprint(bp)
          EAL.set_metadata_tag(bp, "VC_optique", "1")
          G.sauve(bp)
          log("BP_OptiquePhoto créé")
      except Exception:
        EAL.delete_loaded_asset(bp)                               # un graphe à moitié écrit ne doit pas être enregistré
        raise
    return bp


def pose_photo():
    bp = bp_photo()
    a = ciel.trouve(bp.generated_class(), "PP_Photo")
    if a is None:
        a = EAS.spawn_actor_from_class(bp.generated_class(), unreal.Vector(0, 0, 0))
        a.set_actor_label("PP_Photo")
        a.set_folder_path("Lumiere")
        ciel.regle(a, is_spatially_loaded=False)
    c = a.get_component_by_class(unreal.PostProcessComponent)
    ciel.regle(c, unbound=True, priority=0.6, enabled=False)
    s = c.get_editor_property("settings")
    ciel.pp_regle(s, **DOF)
    c.set_editor_property("settings", s)
    log("PP_Photo prêt (profondeur de champ, activé par F3)")


# ------------------------------------------------------------------ essais (capture.py : variantes `o_*`)
def decouvre():
    """Journalise les noms de réglages de post-traitement utiles de cette version du moteur."""
    mots = ("local_exposure", "film_grain", "depth_of_field", "bloom", "vignette", "auto_exposure", "lens_flare", "scene_fringe", "sharpen")
    noms = sorted({p for p in dir(unreal.PostProcessSettings) if not p.startswith("_") and any(k in p for k in mots) and not p.startswith("override_")})
    log("RÉGLAGES", ", ".join(noms))
    log("ATMOSPHÈRE", ", ".join(p for p in dir(unreal.SkyAtmosphereComponent) if not p.startswith("_") and any(m in p for m in ("aerial", "fog", "scale", "distance"))))
    log("BRUME", ", ".join(p for p in dir(unreal.ExponentialHeightFogComponent) if not p.startswith("_") and any(m in p for m in ("fog", "start", "cutoff", "inscatter", "opacity", "color"))))


def essai(var):
    """Variantes `o_*` de VC_VARIANTES (capture.py) : exposition par lieu, exposition locale, grain, halos, brume d'horizon, étoiles, lune. Rien n'est enregistré."""
    k = lambda nom, defaut=None: var.get("o_" + nom, defaut)
    if k("dump"):
        decouvre()
        lampes = unreal.GameplayStatics.get_all_actors_with_tag(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world(), ciel.ETIQUETTE_LAMPES)
        classes = {}
        for a in lampes:
            classes[a.get_class().get_name()] = classes.get(a.get_class().get_name(), 0) + 1
        log("LAMPES du niveau (étiquette LampeNuit) :", len(lampes), classes)
        log("acteurs PP :", [(a.get_actor_label(), a.get_editor_property("priority")) for a in EAS.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume)])
    if k("bias") is not None:                                    # o_bias : exposition globale de jour (les volumes de zone la suivent : bias + décalage)
        ciel.EXPOSITION_JOUR = k("bias")
        for a in EAS.get_all_level_actors():
            if isinstance(a, unreal.PostProcessVolume) and a.get_actor_label() == "PostTraitement":
                st = a.get_editor_property("settings")
                ciel.pp_regle(st, auto_exposure_bias=k("bias"))
                a.set_editor_property("settings", st)
    if k("zones") is not None:                                   # o_zones=1 : volumes d'exposition (o_zp, o_za : décalages de la place et de l'altitude ; o_zah : tassement des hautes lumières en altitude)
        d = {"Place": k("zp", DELTA_PLACE), "Altitude": k("za", DELTA_ALTITUDE)}
        ex = {"Altitude": {"local_exposure_highlight_contrast_scale": k("zah", ALTITUDE_LX["local_exposure_highlight_contrast_scale"])}}
        pose_zones(d if k("zones") > 0.5 else {"Place": 0.0, "Altitude": 0.0}, ex if k("zones") > 0.5 else None)
    if k("zoff") is not None:                                    # o_zoff=1 : volumes d'exposition coupés (essais d'exposition automatique)
        for a in EAS.get_all_level_actors():
            if isinstance(a, unreal.PostProcessVolume) and a.get_actor_label().startswith("PP_Zone"):
                a.set_editor_property("enabled", k("zoff") < 0.5)
    pps = [a for a in EAS.get_all_level_actors() if isinstance(a, unreal.PostProcessVolume) and a.get_actor_label() == "PostTraitement"]
    kw = {}
    for cle, nom in (("lxh", "local_exposure_highlight_contrast_scale"), ("lxs", "local_exposure_shadow_contrast_scale"), ("lxd", "local_exposure_detail_strength"),
                     ("lxb", "local_exposure_blurred_luminance_blend"), ("lxk", "local_exposure_blurred_luminance_kernel_size_percent"), ("lxg", "local_exposure_middle_grey_bias"),
                     ("gr", "film_grain_intensity"), ("grt", "film_grain_texel_size"), ("vg", "vignette_intensity"), ("bl", "bloom_intensity"), ("blt", "bloom_threshold"),
                     ("aemin", "auto_exposure_min_brightness"), ("aemax", "auto_exposure_max_brightness"), ("aeup", "auto_exposure_speed_up"),
                     ("aedn", "auto_exposure_speed_down"), ("aebias", "auto_exposure_bias"), ("blk", "bloom_size_scale")):
        if k(cle) is not None:
            kw[nom] = k(cle)
    if k("ae") is not None:                                      # o_ae=1 : exposition automatique (histogramme), 0 : manuelle
        kw["auto_exposure_method"] = unreal.AutoExposureMethod.AEM_HISTOGRAM if k("ae") > 0.5 else unreal.AutoExposureMethod.AEM_MANUAL
    if k("lxm") is not None:
        kw["local_exposure_method"] = unreal.LocalExposureMethod.LEM_FUSION if k("lxm") > 0.5 else unreal.LocalExposureMethod.LEM_BILATERAL
    if k("bm") is not None:                                      # o_bm=1 : halos par convolution (FFT), 0 : standard
        kw["bloom_method"] = unreal.BloomMethod.BM_FFT if k("bm") > 0.5 else unreal.BloomMethod.BM_SOG
    for a in pps:
        if kw:
            st = a.get_editor_property("settings")
            ciel.pp_regle(st, **kw)
            a.set_editor_property("settings", st)
    for a in EAS.get_all_level_actors():
        if isinstance(a, unreal.SkyAtmosphere):
            c = a.get_component_by_class(unreal.SkyAtmosphereComponent)
            if k("ap") is not None:
                ciel.regle(c, **{ciel.NOM_PERSPECTIVE: k("ap")})
            if k("aps") is not None:
                ciel.regle(c, aerial_perspective_start_depth=k("aps"))
            if k("hfc") is not None:
                ciel.regle(c, height_fog_contribution=k("hfc"))
        if isinstance(a, unreal.ExponentialHeightFog):
            c = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            for cle, nom in (("fd", "fog_density"), ("fsd", "start_distance"), ("ffo", "fog_height_falloff"), ("fmo", "fog_max_opacity"), ("fvd", "volumetric_fog_distance")):
                if k(cle) is not None:
                    ciel.regle(c, **{nom: k(cle)})
        if isinstance(a, unreal.StaticMeshActor) and a.get_actor_label() == "CielEtoile":
            for cle, nom in (("et", "Etoiles"), ("pol", "Pollution"), ("lr", "LuneRayon"), ("lph", "LunePhase"), ("le", "LuneEclat"), ("pr", "Presence")):
                if k(cle) is not None:
                    mi = a.get_component_by_class(unreal.StaticMeshComponent).get_material(0)
                    if isinstance(mi, unreal.Material):                  # pas d'instance : on crée une instance dynamique (essai)
                        mi = a.get_component_by_class(unreal.StaticMeshComponent).create_dynamic_material_instance(0, mi)
                    mi.set_scalar_parameter_value(nom, k(cle))
    if k("dof") is not None:                                     # o_dof=1 : volume de profondeur de champ actif (essai de capture), 0 : coupé ; o_df : ouverture, o_dd : distance de mise au point (cm)
        pose_photo()
        for a in EAS.get_all_level_actors():
            if a.get_actor_label() == "PP_Photo":
                c = a.get_component_by_class(unreal.PostProcessComponent)
                st = c.get_editor_property("settings")
                ciel.pp_regle(st, depth_of_field_fstop=k("df", DOF["depth_of_field_fstop"]), depth_of_field_focal_distance=k("dd", DOF["depth_of_field_focal_distance"]))
                c.set_editor_property("settings", st)
                c.set_editor_property("enabled", k("dof") > 0.5)
    if k("final"):                                               # o_final=1 : applique tout et enregistre (o_lampes=1 : refait aussi les lampes de nuit)
        applique_tout(lampes=bool(k("lampes")), sauve=True)
    if k("etoiles"):                                             # o_etoiles=1 : pose le ciel étoilé (matériau compilé dans la session)
        pose_etoiles()


def etat_pp():
    """Valeurs (et cases « override ») lues dans les volumes de post-traitement et la brume du niveau : sert à vérifier ce qui est réellement enregistré (écrit dans optique_etat.json)."""
    cles = ["auto_exposure_bias", "auto_exposure_method", "local_exposure_highlight_contrast_scale", "local_exposure_shadow_contrast_scale", "local_exposure_detail_strength",
            "local_exposure_method", "film_grain_intensity", "vignette_intensity", "bloom_intensity", "bloom_method"]
    sortie = {}
    for a in EAS.get_all_level_actors():
        if isinstance(a, unreal.PostProcessVolume):
            st = a.get_editor_property("settings")
            d = {"priorite": a.get_editor_property("priority"), "sans_limite": a.get_editor_property("unbound"), "actif": a.get_editor_property("enabled")}
            for k in cles:
                try:
                    d[k] = [str(st.get_editor_property(k)), bool(st.get_editor_property("override_" + k))]
                except Exception as e:
                    d[k] = "ERR " + str(e)[:50]
            sortie[a.get_actor_label()] = d
        if isinstance(a, unreal.ExponentialHeightFog):
            c = a.get_component_by_class(unreal.ExponentialHeightFogComponent)
            sortie["Brume"] = {k: str(c.get_editor_property(k)) for k in ("fog_density", "start_distance", "fog_height_falloff")}
    return sortie


def applique_tout(lampes=False, sauve=True):
    """Pose tout et enregistre le niveau : volumes d'exposition, ciel étoilé, optique et exposition locale du jour (ciel.applique_jour), volume PP_Nuit du jeu, lampes de nuit si demandé."""
    cams = json.loads((EXPORT / "cameras.json").read_text(encoding="utf-8"))
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    etat = {"avant": etat_pp()}
    if ENV.get("VC_ZONES") != "0":
        pose_zones()
    if ENV.get("VC_ETOILES") != "0":
        pose_etoiles()
    if ENV.get("VC_DOF") == "1":
        try:
            pose_photo()
        except Exception as e:                                   # la profondeur de champ est facultative
            log("profondeur de champ non posée :", str(e)[:200])
    ciel.applique_jour(cams)                                     # optique et exposition locale du jour (ciel.OPTIQUE_JOUR, EXPO_LOCALE_JOUR), perspective aérienne
    pose_brume()                                                 # après applique_jour, qui remet la brume de base (0,003)
    refait_pp_nuit()
    etat["apres"] = etat_pp()
    (EXPORT / "optique_etat.json").write_text(json.dumps(etat, indent=1, ensure_ascii=False), encoding="utf-8")
    if lampes:
        ciel.lampes_niveau(EXPORT, cams)                         # une seule passe : un point de lumière par lanterne et par réverbère (étaient doublés avant)
    if sauve:
        les.save_current_level()
        EAL.save_directory(MAT, only_if_is_dirty=True, recursive=False)
        EAL.save_directory("/Game/Ville", only_if_is_dirty=True, recursive=False)
    log("terminé : niveau enregistré" if sauve else "terminé (rien enregistré)")


def main():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Ville/L_VieuxCarre")     # en commandlet (sans éditeur ouvert) le niveau n'est pas chargé
    applique_tout(lampes=ENV.get("VC_LAMPES_NIVEAU") == "1")


if __name__ == "__main__" or ENV.get("VC_OPTIQUE_MAIN") == "1":
    main()
