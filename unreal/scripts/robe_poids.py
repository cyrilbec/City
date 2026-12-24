"""Poids et cartes de la jupe de Camille, en Python pur : lu par `robe.py` (dans Unreal) et par `tools/robe_base.py` (essais hors d'Unreal).

Repère du composant dans Unreal, en cm : x vers sa gauche, y devant, z en haut. La jupe est portée par le bassin et les deux cuisses, un peu par les mollets en bas ;
la simulation ne fait qu'ajouter du mouvement autour de cette base, dans la limite de `distance`."""

OS = ("pelvis", "thigh_l", "thigh_r", "calf_l", "calf_r")
# bassin -> cuisse entre z_haut et z_bas ; gauche / droite fondues sur +-large ; mollet sous le genou (derrière surtout)
REGLAGES = {"z_haut": 97.0, "z_bas": 82.0, "large": 8.5, "mollet": 0.5, "mollet_haut": 72.0, "mollet_bas": 36.0, "devant": 0.0, "arriere_a": -12.5, "arriere_b": 1.5}   # trouvés par tools/robe_base.py
TAILLE_BAS, TAILLE_HAUT = 98.0, 105.0   # entre les deux, la jupe passe aux poids du corps (buste) ; au-dessus, comme le corsage
TENU, OURLET = 98.0, 37.0           # au-dessus de TENU la jupe suit les os sans simulation ; l'écart permis à l'ourlet est VC_ROBE2_ECART dans robe.py


def lisse(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def poids(x, y, z, r=None):
    """Poids sur OS d'un point de la jupe."""
    r = {**REGLAGES, **(r or {})}
    cuisse = 1 - lisse(r["z_bas"], r["z_haut"], z)
    g = lisse(-r["large"], r["large"], x)
    arriere = 1 - lisse(r["arriere_a"], r["arriere_b"], y)
    c = (1 - lisse(r["mollet_bas"], r["mollet_haut"], z)) * (r["devant"] + (r["mollet"] - r["devant"]) * arriere)
    return 1 - cuisse, cuisse * g * (1 - c), cuisse * (1 - g) * (1 - c), cuisse * g * c, cuisse * (1 - g) * c


def distance(z):
    """Part (0 à 1) de l'écart permis autour de la base."""
    return max(0.0, min(1.0, (TENU - z) / (TENU - OURLET))) ** 1.2
