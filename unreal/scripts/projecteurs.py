"""Projecteurs de nuit des monuments (étape `lampes`, appelé par ciel.lampes_niveau) : cathédrale, Cabildo, Presbytère, statue de Jackson."""
import json
import math
from pathlib import Path

import unreal

DOSSIER, ETIQUETTE = "Lumiere/Lampes", "LampeNuit"
EAS = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def _regle(o, **props):
    for k, v in props.items():
        try:
            o.set_editor_property(k, v)
        except Exception as e:
            unreal.log_warning(f"projecteurs : {k} ignoré ({str(e)[:80]})")


PROJECTEURS_CD = {"facade": 1300.0, "clocher": 3800.0, "tour": 1900.0, "arcade": 400.0, "statue": 250.0, "lanterneau": 1500.0}      # candelas au centre du faisceau
BLANC, DORE = (1.0, 0.86, 0.66), (1.0, 0.7, 0.38)


def liste(ville):
    """Projecteurs des monuments (relevé de blender/night.py::floodlights, sur les photos : cathédrale blanche, Cabildo et Presbytère dorés, statue en contre-jour).
    Rend [(genre, position m, cible m, couleur, ouverture deg, portée m)] dans le repère de la ville."""
    lm = {m["type"]: m for m in ville["landmarks"]}
    if "st_louis_cathedral" not in lm:
        return []

    def rep(m):
        (ox, oy), a = m["origin"], m["angle"]
        return lambda s, d, z: (ox + s * math.cos(a) - d * math.sin(a), oy + s * math.sin(a) + d * math.cos(a), z)
    F = rep(lm["st_louis_cathedral"])
    res = [("facade", F(x, -13, 4.2), F(x * 0.62, 4, 13), BLANC, 80, 45) for x in (-16, -8, 8, 16)]
    for s in (-1, 1):
        res.append(("clocher", F(s * 9, -15, 5), F(0, 8, 27), BLANC, 42, 75))
        res.append(("tour", F(s * 14, -11, 4), F(s * 12.5, 5, 21), BLANC, 45, 55))
        res += [("arcade", F(s * x, -1.8, 0.5), F(s * x, 2.6, 9), DORE, 110, 25) for x in (21, 30, 39)]
        res.append(("lanterneau", F(s * 29.5, 3.5, 17.5), F(s * 29.5, 10, 22), BLANC, 80, 20))
    if "jackson_square" in lm:
        S, D = rep(lm["jackson_square"]), lm["jackson_square"]["depth"]
        res += [("statue", S(x, D / 2 + d, 0.7), S(0, D / 2, 6.6), BLANC, 50, 18) for x, d in ((-3.2, -3.4), (3.2, -3.4))]
    return res


def cree(export):
    """Projecteurs éteints, étiquette `LampeNuit` : VCNatif et `bascule` les allument avec les lanternes. Toujours chargés : la cathédrale éclairée se voit de loin."""
    f = Path(export).parent / "city.json"
    if not f.exists():
        return 0
    n = 0
    for genre, o, c_, col, ouv, portee in liste(json.loads(f.read_text(encoding="utf-8"))):
        o, c_ = (unreal.Vector(v[0] * 100, -v[1] * 100, v[2] * 100) for v in (o, c_))
        L = EAS.spawn_actor_from_class(unreal.SpotLight, o, unreal.MathLibrary.find_look_at_rotation(o, c_))
        L.set_actor_label(f"Projecteur_{genre}_{n}")
        L.set_folder_path(f"{DOSSIER}")
        L.tags = [ETIQUETTE]
        L.set_editor_property("is_spatially_loaded", False)
        c = L.get_component_by_class(unreal.SpotLightComponent)
        _regle(c, mobility=unreal.ComponentMobility.MOVABLE, intensity_units=unreal.LightUnits.CANDELAS, intensity=PROJECTEURS_CD[genre], light_color=unreal.Color(r=int(255 * col[0]), g=int(255 * col[1]), b=int(255 * col[2]), a=255),
              attenuation_radius=portee * 100.0, use_inverse_squared_falloff=True, source_radius=15.0, outer_cone_angle=ouv / 2.0, inner_cone_angle=ouv * 0.12, cast_shadows=True,
              allow_mega_lights=True)
        c.set_visibility(False)
        n += 1
    return n
