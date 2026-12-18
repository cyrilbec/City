"""Lecture d'un préréglage : valeurs par défaut, fusion et contrôle.

C'est cette fiche JSON qu'une IA (ou une personne) remplit. Toute clé inconnue
est refusée avec un message précis, pour qu'une erreur se voie tout de suite.
"""
import copy
import json
from pathlib import Path

DEFAULTS = {
    "name": "Ville",
    "seed": 1,
    "north_deg": 0,             # direction du nord, en degrés depuis +y (sens trigo)
    "layout": "grid",           # grid | organic | radial
    "widths": {"main": 20, "minor": 12},   # emprise de façade à façade, en m
    "sidewalk": {"main": 4, "minor": 2.2},
    "grid": {
        "x_streets": [], "y_streets": [],  # noms des rues (sinon : columns/rows)
        "columns": 6, "rows": 6, "x_prefix": "Rue ", "y_prefix": "Avenue ",
        "block_w": 90, "block_h": 90, "jitter": 0,
        "main": [], "main_every": 0, "street_widths": {}, "partial_streets": [],
    },
    "organic": {"radius": 300, "block_size": 60, "irregularity": 0.6, "relax": 1, "nuclei": 5},
    "radial": {"plaza_radius": 60, "ring_step": 130, "rings": 3, "spokes": 8, "block_size": 90},
    "water": {"side": "none", "distance": 60, "width": 600, "promenade": True},
    "parks": {"share": 0.0},    # part d'îlots transformés en parcs
    "districts": [],
    "styles": {},
    "landmarks": [],
    "props": {"lamp_spacing": 28, "tree_spacing": 0, "lamp": "lantern",
              "signs": "none",       # none | us (plaques de rue, STOP, sens unique, passages piétons)
              "skyline": "none",     # none | north | south | east | west : gratte-ciel au loin
              "outskirts": "none",   # none | houses | blocks : faubourgs au-delà de la ville (maisons ou immeubles)
              "crowd": 1.0},         # densité de passants (0 = ville déserte)
    "courtyard_trees": 0.3,
}

DISTRICT = {
    "name": "Quartier",
    "zone": {"type": "all"},    # all | radius{max} | band{axis,min,max} | along{streets}
    "frontage": [8, 14],        # largeur des parcelles sur rue
    "depth": 30,                # profondeur des parcelles
    "styles": {},               # style -> poids
    "empty": 0.0,               # part de parcelles non bâties (jardins)
    "shops": 0.2,               # part de rez-de-chaussée commerciaux
}

# Grammaire de façade : ces réglages suffisent à décrire un type de bâtiment.
STYLE = {
    "floors": [2, 3],
    "ground_h": [3.6, 4.2],
    "floor_h": [3.0, 3.4],
    "setback": [0, 0],
    "side_gap": 0,
    "depth": [10, 14],
    "bay": [2.4, 3.0],          # entraxe des fenêtres
    "window": {"type": "sash", "w": 1.1, "h": 1.8},   # french | sash | casement | curtain
    "ground": "doors",          # doors | windows | arcade
    "shutters": 0.0,            # part de bâtiments à volets
    "gallery": {"gallery": 0.0, "balcony": 0.0},      # sur poteaux / en encorbellement
    "balcony_floors": "all",    # all | french (étages nobles à la parisienne)
    "roof": {"gable": 1.0},     # gable | hip | flat | mansard
    "pitch": 35,
    "dormers": 0.0,
    "chimneys": 0.5,
    "cornice": 0.35,
    "wall": {"stucco": 1.0},    # stucco | brick | stone | wood | glass | timber
    "wall_colors": ["#d9cdb4"],
    "brick_colors": ["#8a4a36"],
    "trim_colors": ["#e9e4d6"],
    "shutter_colors": ["#23402f"],
    "roof_colors": ["#4a4c50"],
    "rear_wing": 0.0,           # aile arrière sur cour
    "tiers": [],                # retraits successifs : [[fraction d'étages, retrait m], ...]
}


class ConfigError(ValueError):
    pass


def merge(base, over, path, free=()):
    out = copy.deepcopy(base)
    for k, v in over.items():
        here = f"{path}.{k}" if path else k
        if k.startswith("_"):
            continue
        if k not in base:
            raise ConfigError(f"Clé inconnue « {here} ». Clés possibles : {', '.join(sorted(base))}")
        if isinstance(base[k], dict) and isinstance(v, dict) and k not in free:
            out[k] = merge(base[k], v, here, free)
        else:
            out[k] = copy.deepcopy(v)
    return out


FREE = ("styles", "street_widths", "zone", "roof", "wall", "districts")


def load(path):
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return build(raw)


def build(raw):
    cfg = merge(DEFAULTS, raw, "", FREE)
    lib = json.loads((Path(__file__).parent / "styles.json").read_text(encoding="utf-8"))
    styles = {}
    for name, st in {**lib, **cfg["styles"]}.items():
        parent = st.get("extends")
        st = {k: v for k, v in st.items() if k != "extends"}
        base = STYLE
        if parent:
            if parent not in styles:
                raise ConfigError(f"Le style « {name} » hérite de « {parent} », qui n'existe pas avant lui.")
            base = styles[parent]
        styles[name] = merge(base, st, f"styles.{name}", FREE)
    cfg["styles"] = styles
    cfg["districts"] = [merge(DISTRICT, d, f"districts[{i}]", FREE)
                        for i, d in enumerate(cfg["districts"])]

    if cfg["layout"] not in ("grid", "organic", "radial"):
        raise ConfigError(f"layout « {cfg['layout']} » inconnu : grid, organic ou radial.")
    if not cfg["districts"]:
        raise ConfigError("Il faut au moins un quartier dans « districts ».")
    if cfg["districts"][-1]["zone"].get("type") != "all":
        raise ConfigError("Le dernier quartier doit avoir la zone « all » pour couvrir toute la ville.")
    for d in cfg["districts"]:
        if not d["styles"]:
            raise ConfigError(f"Le quartier « {d['name']} » n'a aucun style.")
        for s in d["styles"]:
            if s not in styles:
                raise ConfigError(f"Style inconnu « {s} » (quartier « {d['name']} »). "
                                  f"Styles : {', '.join(sorted(styles))}")
        if not 2 <= d["frontage"][0] <= d["frontage"][1]:
            raise ConfigError(f"frontage invalide dans « {d['name']} » : {d['frontage']}")
    for cls in ("main", "minor"):
        if cfg["widths"][cls] - 2 * cfg["sidewalk"][cls] < 2.5:
            raise ConfigError(f"Rues « {cls} » : chaussée trop étroite une fois les trottoirs retirés.")
    return cfg
