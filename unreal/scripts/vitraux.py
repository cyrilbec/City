"""Soleil à travers les vitraux de la cathédrale Saint-Louis (Unreal) : projecteurs à « fonction de lumière » (image du vitrail).

Pourquoi pas le vrai soleil : les vitraux sont des plaques opaques (M_Vitrail, émissives) dans une coque dont l'extérieur est la cathédrale de la
ville et ses voisins (ruelles de 5 m) ; le soleil ne passe donc pas et ne serait de toute façon pas coloré. Une `SpotLight` par vitrail exposé au soleil,
posée 5 cm à l'intérieur de la baie, visant dans la direction du soleil (celle de ciel.py, cameras.json, vue `square`), projette l'image du vitrail
(fonction de lumière : `M_LF_Vitrail` et ses instances `MI_LF_<vitrail>`, couleur x alpha de l'image, plombs sombres) sur le dallage, les bancs et les piliers,
avec les ombres du moteur (Lumen, ombres virtuelles). La fonction lit `MPC_Ville.Nuit` : éteinte la nuit, sans Blueprint, donc aussi dans le .exe.

Utilisation : `interieur.py` (sous-étape `vitraux`, ou `placer` qui les recrée avec le reste) appelle `lumieres(spawn)` ; `jeu_vitraux.py` l'essaie en jeu.
Réglages (variables d'environnement) : VC_VIT_CD (intensité en candelas, 1400), VC_VIT_PROJ (taille de l'image à 4,5 m, en fenêtres : 1,0),
VC_VIT_BRUME (diffusion dans l'air, 6), VC_VIT_ECLAT (émission de la fonction, 1,0), VC_SOLEIL = "élévation,azimut" (Blender, degrés ; défaut : la vue `square`).
Fenêtres : table FENETRES (mesurée dans out/vieux_carre/ville.blend : objets `COQ_vitrail_*`, repère Blender en mètres).
"""
import json
import math
import os
from pathlib import Path

import unreal

ENV = os.environ
PROJET = Path(unreal.Paths.project_dir())
RACINE = PROJET.parent.parent
JEU = "/Game/Ville"
MAT = f"{JEU}/Materiaux"
TEXD = f"{JEU}/Interieur/Textures"
DOSSIER = "Interieur/Vitraux"
ETIQUETTE = "VitrailSoleil"
LF_MAITRE = "M_LF_Vitrail"

CD = float(ENV.get("VC_VIT_CD") or 1400.0)
PROJ = float(ENV.get("VC_VIT_PROJ") or 1.0)
BRUME = float(ENV.get("VC_VIT_BRUME") or 6.0)
ECLAT = float(ENV.get("VC_VIT_ECLAT") or 1.0)
MEGA = ENV.get("VC_VIT_MEGA") == "1"          # MegaLights (projet) : par défaut non pour ces lumières, la fonction de lumière (l'image) y est mal prise en compte
DIST_REF = 450.0              # cm : distance de projection où l'image a la taille de la baie (dallage à 4,5 m pour une baie à 4 m)
REMPLISSAGE = 0.88            # part de la largeur du cône occupée par l'image (les coins de l'image restent dans le cône circulaire)
def nom_photo(v, taille):
    """Même règle que modele/build_coque.py (nom_vitrail_photo) : vue v de 0 à 9 = photo v % 5 + 1, en miroir si v >= 5 ; taille lat (bas-côtés) ou gal (galeries)."""
    return f"vitrail_p{v % 5 + 1}{'m' if v >= 5 else ''}_{taille}"


ASPECT_IMAGE = {"vitrail_bleu_1": 440 / 360, "vitrail_bleu_2": 440 / 360, "vitrail_bleu_3": 440 / 360}
for _v in range(10):
    ASPECT_IMAGE[nom_photo(_v, "lat")] = 1.5 / 3.8
ASPECT_IMAGE["vitrail_galerie_1"] = ASPECT_IMAGE["vitrail_galerie_2"] = 1.7 / 3.35
SOL_Z = 0.813                 # m : sol de la nef dans la ville (manifest.json de l'intérieur : sol_z_m)
DECALAGE = (4.8265, -207.85, SOL_Z)       # repère du plan de l'intérieur (JSON) -> repère de la ville (Blender, m) : x + 4,8265 ; y - 207,85 ; z + 0,813


def _fen(nom, tex, c, l, h, n):
    return dict(nom=nom, tex=tex, centre=c, largeur=l, hauteur=h, normale=n)


# Baies (repère Blender, m) : centre, largeur, hauteur, normale vers l'extérieur de la nef. L'image de chacune est celle de build_coque.py :
# les baies sont triées par (x, y) et la vue de la i-ième est (3 i) % 10 (bas-côtés) ou (3 i + 1) % 10 (galeries).
FENETRES = []
_ys_g = (-187.496, -181.746, -176.0, -170.246, -164.496, -158.746)
_ys_d = (-198.976, -193.226, -187.476, -181.726, -175.976, -170.226, -164.476, -158.726)
for _i, _y in enumerate(_ys_g):
    FENETRES.append(_fen(f"G{_i}", nom_photo((3 * _i) % 10, "lat"), (-7.5165, _y, 4.01), 1.5, 3.8, (-1.0, 0.0, 0.0)))
for _i, _y in enumerate(_ys_d):
    FENETRES.append(_fen(f"D{_i}", nom_photo((3 * (len(_ys_g) + _i)) % 10, "lat"), (17.1765, _y, 4.01), 1.5, 3.8, (1.0, 0.0, 0.0)))
# Fenêtres des galeries (1er étage, JSON `vitraux_galeries`, d'après photo de l'utilisateur) : 1,7 x 3,35 m, base 7,4 m dans le plan de l'intérieur ; une par travée
for _s, _n, _x, _i0 in ((-1, "GG", -12.35, 0), (1, "GD", 12.35, 8)):
    for _k in range(8):
        FENETRES.append(_fen(f"{_n}{_k}", f"vitrail_galerie_{(_i0 + _k) % 2 + 1}", (_x + DECALAGE[0], 8.875 + 5.75 * _k + DECALAGE[1], 7.4 + 3.35 / 2 + DECALAGE[2]), 1.7, 3.35, (float(_s), 0.0, 0.0)))
for _i, (_x, _t) in enumerate(zip((2.4, 4.8, 7.2), ("vitrail_bleu_1", "vitrail_bleu_2", "vitrail_bleu_3"))):
    FENETRES.append(_fen(f"F{_i}", _t, (_x, -145.7625, 10.26), 1.1, 0.9, (0.0, 1.0, 0.0)))


def log(*a):
    unreal.log("[vitraux] " + " ".join(str(x) for x in a))
    print("[vitraux]", *a, flush=True)


def vers_soleil(elev=None, azim=None):
    """Vecteur unitaire vers le soleil, repère Blender (azimut depuis +x, anti-horaire vu de dessus : même convention que ciel.direction_soleil)."""
    if elev is None:
        if ENV.get("VC_SOLEIL"):
            elev, azim = (float(v) for v in ENV["VC_SOLEIL"].split(","))
        else:
            export = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
            c0 = json.loads((export / "cameras.json").read_text(encoding="utf-8")).get("square", {})
            elev, azim = c0.get("soleil_elevation_deg", 45.0), c0.get("soleil_azimut_deg", -143.0)
    e, a = math.radians(elev), math.radians(azim)
    return (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))


# ------------------------------------------------------------------ matériau : fonction de lumière
def maitre_lf(mu, gm, tb):
    """Fonction de lumière : image du vitrail (couleur x alpha ; alpha 0 = plomb) projetée par le cône, éteinte la nuit (MPC_Ville.Nuit)."""
    m = mu.nouveau(LF_MAITRE, deux_faces=False, material_domain=unreal.MaterialDomain.MD_LIGHT_FUNCTION, force_compatible_with_light_function_atlas=True)   # sans cet indicateur, le décalage des UV rend la fonction « incompatible » : repli sur l'ancien chemin, en niveaux de gris
    g = gm.Graphe(m)
    uv = g.uv()
    rempl = g.sp("Remplissage", REMPLISSAGE)
    larg = g.sp("LargeurRel", 0.395)                              # largeur / hauteur de l'image : le cône est carré, l'image est mise à l'échelle dedans
    u2 = (uv.r - 0.5) / (rempl * larg) + 0.5
    v2 = (uv.g_ - 0.5) / rempl + 0.5
    uv2 = g.app(u2, v2)
    t = g.tex("TexC", tb, "color", uv=uv2)
    a = gm.X(g, t.e, "A")
    dedans = g.custom("return (u.x >= 0.0 && u.x <= 1.0 && u.y >= 0.0 && u.y <= 1.0) ? 1.0 : 0.0;", {"u": uv2}, sortie=1, nom="Dedans")
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    force = g.sp("Eclat", 1.0, "Emission") * (1.0 - nuit)
    g.sortie("emis", t * a * dedans * force)
    mu.fin(m)
    return m


def etape_materiaux(mu, gm, force=False):
    tb, tm, tn = mu.textures_defaut()
    maitre = maitre_lf(mu, gm, tb)
    n = 0
    for k, asp in ASPECT_IMAGE.items():
        tex = f"{TEXD}/T_{k}"
        if not unreal.EditorAssetLibrary.does_asset_exist(tex):
            log("texture absente (lancer la sous-étape materiaux de interieur.py) :", tex)
            continue
        mu.instance(f"MI_LF_{k}", maitre, {"Eclat": ECLAT, "LargeurRel": asp, "Remplissage": REMPLISSAGE}, {"TexC": tex})
        n += 1
    log("fonctions de lumière :", n)


# ------------------------------------------------------------------ lumières
def _vit(a, b):
    return sum(x * y for x, y in zip(a, b))


def lumieres(spawn, soleil=None, cd=None):
    """Une SpotLight par vitrail dont la face extérieure regarde le soleil. `spawn(cls, loc, rot, label, dossier)` crée l'acteur. Rend le nombre de lumières."""
    s = soleil or vers_soleil()
    cd = CD if cd is None else cd
    n = 0
    for f in FENETRES:
        cosi = _vit(s, f["normale"])
        if cosi < 0.12:                                           # le soleil est derrière ou rasant : pas de tache
            continue
        mi = unreal.load_asset(f"{MAT}/MI_LF_{f['tex']}")
        if mi is None:
            log("fonction de lumière absente :", f["tex"])
            continue
        cx, cy, cz = f["centre"]
        nx, ny, nz = f["normale"]
        # position (repère Unreal, cm) : 5 cm à l'intérieur de la baie
        px, py, pz = 100 * (cx - 0.05 * nx), -100 * (cy - 0.05 * ny), 100 * (cz - 0.05 * nz)
        # direction de la lumière = -s (Blender) -> Unreal (x, -y, z)
        dx, dy, dz = -s[0], s[1], -s[2]
        pitch = math.degrees(math.asin(dz))
        yaw = math.degrees(math.atan2(dy, dx))
        grand = max(f["largeur"], f["hauteur"]) * 100.0
        dist = max((cz - SOL_Z) / max(s[2], 0.2), 2.0) * 100.0          # distance (cm) jusqu'au dallage le long du rayon : l'image y a la taille de la baie
        t = (grand / 2.0 * PROJ) / (REMPLISSAGE * dist)
        a = spawn(unreal.SpotLight, unreal.Vector(px, py, pz), unreal.Rotator(0, pitch, yaw), "Vitrail_" + f["nom"], DOSSIER)
        c = a.get_component_by_class(unreal.SpotLightComponent)
        c.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        c.set_editor_property("intensity_units", unreal.LightUnits.CANDELAS)
        c.set_editor_property("intensity", cd * cosi * (dist / DIST_REF) ** 2)        # même éclairement au sol quelle que soit la hauteur de la baie
        c.set_editor_property("use_inverse_squared_falloff", True)
        c.set_editor_property("attenuation_radius", max(3000.0, 2.5 * dist))
        c.set_editor_property("outer_cone_angle", min(math.degrees(math.atan(t)), 80.0))
        c.set_editor_property("inner_cone_angle", 0.0)
        c.set_editor_property("source_radius", 3.0)
        c.set_editor_property("cast_shadows", True)
        c.set_editor_property("light_color", unreal.Color(r=255, g=250, b=240, a=255))
        c.set_editor_property("light_function_material", mi)
        c.set_editor_property("light_function_fade_distance", 100000.0)
        for k, v in (("volumetric_scattering_intensity", BRUME), ("allow_mega_lights", MEGA)):
            try:
                c.set_editor_property(k, v)
            except Exception as e:
                log("propriété ignorée :", k, str(e)[:60])
        a.tags = [unreal.Name(ETIQUETTE)]
        n += 1
    log("lumières de vitraux :", n, "; soleil (vers) :", [round(v, 3) for v in s])
    return n
