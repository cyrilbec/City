"""Eclairage artificiel de l'interieur, valide par l'utilisateur sur les rendus de la coque (rendu_cycles.py).

Partage par rendu_cycles.py (coque seule, avec le ciel et le soleil de la mise au point) et par blender/interieur.py
(coque placee dans la ville) : une seule source pour les positions, puissances et teintes.
  - une lampe ponctuelle par lustre (instances 'lustres' et 'lustre_cristal' du JSON), teinte bougie ;
  - plafonniers des bas-cotes (bandes sous le plancher des galeries, photo AngelShellBowl) ;
  - projecteurs du retable (depuis les galeries) et de la chaire (November_2025_-_13).
Les ampoules et flammes de la coque (materiaux emissifs) ne sont que leur aspect : pas de lampe en plus.
"""
import math

import bpy
from mathutils import Matrix, Vector

# Reglages de lumiere (mise au point sur les vues de rendu_cycles.py)
LUMIERE = {
    # v2 (demande de l'utilisateur : plus chaud et plus contraste, comme les photos) : ciel moins bleu, soleil plus fort
    # et plus chaud (taches nettes), lampes a incandescence plus ambrees, exposition baissee
    "ciel_rgb": (0.80, 0.85, 0.98), "ciel_force": 1.1,
    "soleil_force": 6.5, "soleil_rgb": (1.0, 0.86, 0.66), "soleil_elevation_deg": 38.0, "soleil_azimut_deg": 115.0,
    "lustre_w": 450.0, "lustre_rgb": (1.0, 0.68, 0.38), "lustre_rayon": 0.7,
    "cristal_w": 600.0,
    "plafonnier_w": 55.0, "plafonnier_rgb": (1.0, 0.80, 0.55),
    "projecteur_w": 2800.0, "projecteur_rgb": (1.0, 0.80, 0.55),
    # v3 : projecteur de la chaire (vue 05 trop sombre ; sur November_2025_-_13 la chaire est eclairee par un projecteur
    # accroche a la galerie d'en face ; ne touche que la chaire et l'estrade)
    "projecteur_chaire_w": 950.0, "projecteur_chaire_pos": (-3.0, 47.5, 9.0),
    "exposition": -0.25,
    "aspect": "AgX - High Contrast",
}


def lampe(col, nom, typ, loc, energie, rgb=(1, 1, 1), rayon=0.1, rot=None, taille=None):
    li = bpy.data.lights.new(nom, typ)
    li.energy, li.color = energie, rgb
    if typ in ("POINT", "SPOT"):
        li.shadow_soft_size = rayon
    if typ == "AREA" and taille:
        li.shape = "RECTANGLE"
        li.size, li.size_y = taille
    ob = bpy.data.objects.new(nom, li)
    ob.location = loc
    if rot is not None:
        ob.rotation_euler = rot
    col.objects.link(ob)
    return ob


def viser(ob, cible):
    d = Vector(cible) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def lampes(col, plan, M=None, facteur=1.0, prefixe="RENDU_"):
    """Lampes de l'interieur. plan : contenu de plan_modelisation.json ; M : matrice du repere du plan vers la scene
    (identite pour la coque seule) ; facteur : multiplie toutes les puissances (ecart d'exposition de la scene)."""
    M = M or Matrix()
    R = M.to_quaternion()
    el = {e["id"]: e for e in plan["elements"]}
    L = LUMIERE
    P = lambda x, y, z: M @ Vector((x, y, z))
    obs = []
    # Lustres
    for k, p in enumerate(el.get("lustres", {}).get("instances", [])):
        h = el["lustres"]["dimensions"]["hauteur"]
        obs.append(lampe(col, f"{prefixe}lustre_{k + 1:02d}", "POINT", P(p["x"], p["y"], p["z"] + 0.55 * h),
                         L["lustre_w"] * facteur, L["lustre_rgb"], L["lustre_rayon"]))
    lc = el.get("lustre_cristal")
    if lc:
        p = lc["position"]
        obs.append(lampe(col, f"{prefixe}lustre_cristal", "POINT", P(p["x"], p["y"], p["z"] + 0.4 * lc["dimensions"]["hauteur"]),
                         L["cristal_w"] * facteur, (1.0, 0.9, 0.75), 0.5))
    # Plafonniers des bas-cotes : bandes lumineuses sous le plancher des galeries (photo AngelShellBowl)
    gp = el["galeries_plancher"]
    z_sous = gp["instances"][0]["z"] - 0.02
    for p in gp["instances"]:
        for k, y in enumerate(plan["colonnes_y"][:-1]):
            yc = y + (plan["colonnes_y"][k + 1] - y) / 2
            ob = lampe(col, f"{prefixe}plafonnier_{'G' if p['x'] < 0 else 'D'}{k + 1}", "AREA", P(p["x"], yc, z_sous),
                       L["plafonnier_w"] * facteur, L["plafonnier_rgb"], taille=(0.3, 3.5))
            ob.rotation_euler = R.to_euler()                                # bande dans l'axe de la nef, tournee vers le bas
            obs.append(ob)
    # Projecteurs du retable (depuis les galeries, de part et d'autre)
    rt = el["retable"]
    cible = P(rt["position"]["x"], rt["position"]["y"] - 1.0, 5.0)
    for s in (-1, 1):
        sp = lampe(col, f"{prefixe}projecteur_retable_{'G' if s < 0 else 'D'}", "SPOT", P(s * 5.6, 47.0, 9.5),
                   L["projecteur_w"] * facteur, L["projecteur_rgb"], 0.25)
        sp.data.spot_size = math.radians(40)
        sp.data.spot_blend = 0.6
        viser(sp, cible)
        obs.append(sp)
    # Projecteur de la chaire
    ch = el.get("chaire_coquille")
    if ch:
        p = ch["position"]
        sp = lampe(col, f"{prefixe}projecteur_chaire", "SPOT", P(*L["projecteur_chaire_pos"]), L["projecteur_chaire_w"] * facteur,
                   L["projecteur_rgb"], 0.2)
        sp.data.spot_size = math.radians(34)
        sp.data.spot_blend = 0.7
        viser(sp, P(p["x"], p["y"], p["z"] + 2.3))
        obs.append(sp)
    return obs
