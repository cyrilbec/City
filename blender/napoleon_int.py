"""Intérieur du Napoléon (bar historique), placé derrière la façade de blender/napoleon.py.

Le modèle est celui de references/napoleon_house/modele/ (build_salles.py, plan_salles.json, mat_salles.py) : ce module l'appelle sans le
recopier (comme interieur.py pour la cathédrale), puis le met dans le repère de la façade. Raccord (plan `ville` du JSON) :
- la grande salle longe la façade de St. Louis (7 travées de 2,83 m) : son mur de rue est derrière celle-ci, face extérieure au fond des
  tableaux de 17 cm ; ses baies ont les entraxes, la largeur (1,30 m) et la hauteur (3,16 m) de celles du rez-de-chaussée de la façade ;
- le mur du bout est derrière le retrait d'angle (porte de l'entrée d'angle à s = 0,55 .. 1,85), le mur du fond derrière le mur arrière de la
  parcelle (porte de la cour au milieu) ; sol à 6 cm au-dessus du trottoir, hauteur ramenée de 4,62 à 4,17 m (facteur `kz`) ;
- le plan du modèle est en miroir : sa rue est à droite en regardant vers le fond, celle de la ville (St. Louis, vue de l'angle) est à gauche.
Collection `Interieur_napoleon` (jamais exportée avec la ville : `blender/export_unreal.py --interieur-napoleon-seul`). Sans le dossier
references/, la façade garde ses vitrines à faux intérieur (`disponible` rend faux).
"""
import importlib
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

DOSSIER = Path(__file__).resolve().parent.parent / "references" / "napoleon_house" / "modele"
NOM = "Interieur_napoleon"
BATIE = 22.                        # profondeur du bâtiment pour laquelle le plan est calé (lm["batie"])


def disponible(lm):
    """Vrai si le modèle est là et si le bâtiment de la fiche a la profondeur pour laquelle le plan est calé."""
    return (DOSSIER / "build_salles.py").exists() and (DOSSIER / "plan_salles.json").exists() and abs(min(lm.get("batie", 22.), lm["depth"] - 5.) - BATIE) < .01


def _charger():
    if str(DOSSIER) not in sys.path:
        sys.path.insert(0, str(DOSSIER))
    for nom in ("build_salles", "mat_salles", "textures_salles"):          # un second appel de build() repart de modules neufs
        sys.modules.pop(nom, None)
    import mat_salles
    mat_salles.PREFIXE = "NAP_"                                            # M_acajou... sont aussi des noms de la cathédrale
    return importlib.import_module("build_salles")


def build(C, lm, parent, log=print):
    """C : repère de la façade sur la rue `facing` (napoleon.Napoleon.C : s le long de Chartres depuis l'angle, d vers St. Louis, z au dessus du
    trottoir) ; parent : collection où ranger l'intérieur."""
    if not disponible(lm):
        log("intérieur du Napoléon : references/napoleon_house absent ou bâtiment de profondeur différente de 22 m, façade à vitrines")
        return None
    BS = _charger()
    BS.VANTAUX_A_PART = True                                               # vantaux ouvrables : blender/portes.py (posés par napoleon.py)
    BS.construire(False, True)
    sc = bpy.context.scene
    col = bpy.data.collections.new(NOM)
    parent.children.link(col)
    for nom in ("NAP_SALLES", "NAP_LUMIERES"):
        c = bpy.data.collections[nom]
        for ob in list(c.objects):
            c.objects.unlink(ob)
            col.objects.link(ob)
        sc.collection.children.unlink(c)
        bpy.data.collections.remove(c)
    V = BS.VILLE
    u, v = Vector((C.u[0], C.u[1], 0.)), Vector((C.v[0], C.v[1], 0.))
    loc = Vector(C.o) + V["x_s"] * u + V["y0_d"] * v + Vector((0., 0., V["sol_z"]))
    M = Matrix.Translation(loc) @ Matrix.Rotation(C.angle, 4, "Z") @ Matrix.Scale(-1., 4, (1., 0., 0.))        # x du plan -> -s, y -> d (miroir)
    rep = bpy.data.objects.new("NAP_repere", None)
    col.objects.link(rep)
    rep.matrix_world = M
    for ob in col.objects:
        if ob is not rep:
            ob.parent = rep
    log(f"intérieur du Napoléon : {len(col.objects) - 1} objets, repère en ({loc.x:.1f}, {loc.y:.1f}), angle {C.angle:.3f}")
    return col


def plan():
    """plan_salles.json du modèle (portes-fenêtres de la rue, raccord à la ville) : lu par blender/portes.py."""
    import json
    return json.loads((DOSSIER / "plan_salles.json").read_text(encoding="utf-8"))
