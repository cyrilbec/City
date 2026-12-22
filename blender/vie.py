"""Vie de la ville : enrichit `vie.json` avec la scène, et aperçu animé des passants.

blender -b --factory-startup -P blender/vie.py -- enrichir out/vieux_carre [--blend out/vieux_carre/ville.blend]
blender -b --factory-startup -P blender/vie.py -- apercu out/vieux_carre [--vue rue] [--agents 40] [--instants 0,3,6] [--samples 64] [--scale 50]

`enrichir` lit les nuages de points `pts_*` de ville.blend (sans ouvrir toute la scène) : bancs, chaises, chevalets, portes,
vitrines, voitures garées, passants de la scène, lampes. Il complète vie.json (calculé par cityforge/vie.py).
`apercu` construit la ville comme build_city.py (rien n'y est changé), remplace les passants figés par des passants animés qui
suivent le graphe de vie.json, et rend la même vue à plusieurs instants. Aucun effet sur les rendus par défaut.
"""
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

import numpy as np  # noqa: E402

from cityforge import vie as plan  # noqa: E402

# module -> (type d'activité, objet regardé, distance devant l'objet)
REGARDER = {"shop_": ("vitrine", 1.1), "arch_shop": ("vitrine", 1.1), "etal_fruits": ("etal", 1.2), "etal_fleurs": ("etal", 1.2), "portant": ("etal", 1.0),
            "bac_livres": ("etal", 1.0), "bac_disques": ("etal", 1.0), "chalkboard": ("menu", 1.0), "menu": ("menu", .9), "cartes": ("etal", .9),
            "toiles": ("toile", 1.5), "chevalet": ("chevalet", 1.5)}
VOITURES = ("car_sedan", "car_suv", "car_pickup", "car_van", "car", "car_compact", "car_taxi", "car_sedan_b", "car_sedan_c", "car_suv_b")
LAMPES = ("street_lantern", "gas_lamp", "modern_lamp")


def cap_of(rot):
    """Un module à la rotation `rot` regarde vers -y tourné de rot : cap = rot - 90°."""
    return (round(math.degrees(rot) - 90., 1) + 180.) % 360. - 180.


def face(rot):
    return math.sin(rot), -math.cos(rot)


def lire_points(blend, noms=None):
    """module -> tableau (n, 4) : x, y, z, rot. Ne charge que les nuages de points."""
    import bpy
    with bpy.data.libraries.load(str(blend)) as (src, dst):
        dst.meshes = [n for n in src.meshes if n.startswith("pts_") and (noms is None or n[4:] in noms or any(n[4:].startswith(p) for p in noms))]
    out = {}
    for me in list(bpy.data.meshes):
        if not me.name.startswith("pts_") or not len(me.vertices):
            continue
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        rot = np.zeros(n * 3, np.float32)
        if "rot" in me.attributes:
            me.attributes["rot"].data.foreach_get("vector", rot)
        out[me.name[4:].split(".")[0]] = np.column_stack((co.reshape(-1, 3), rot.reshape(-1, 3)[:, 2]))
    return out


def enrichir(vie, pts, ville):
    """Ajoute à `vie` les activités, les places occupées, les passants de la scène et les lampes."""
    act = [a for a in vie["activites"] if a["type"] in ("musicien", "gradins", "garde_corps")]
    nb = {}

    def add(t, x, y, z, rot=None, **kw):
        a = {"type": t, "x": round(float(x), 2), "y": round(float(y), 2), "z": round(float(z), 3)}
        if rot is not None:
            a["cap"] = cap_of(rot)
        a.update(kw)
        act.append(a)
        nb[t] = nb.get(t, 0) + 1
        return a
    # sièges : un banc a deux places, de part et d'autre du centre ; une chaise une place, tournée vers la table
    for x, y, z, r in pts.get("bench", ()):
        fx, fy = face(r)
        lx, ly = math.cos(r), math.sin(r)
        add("banc", x, y, z, r, places=[[round(float(x + s * .4 * lx), 2), round(float(y + s * .4 * ly), 2)] for s in (-1, 1)], hauteur_assise=.45)
    tables = [(x, y) for k in ("gueridon", "table_nappe") for x, y, *_ in pts.get(k, ())]
    for x, y, z, r in pts.get("chaise", ()):
        fx, fy = face(r)
        lieu = "berge" if vie.get("berge") and y < vie["berge"]["ys"] + 1 else "ville"
        add("chaise", x - .12 * fx, y - .12 * fy, z, r, hauteur_assise=.45, lieu=lieu, table=any(math.hypot(x - a, y - b) < 1.0 for a, b in tables))
    for k in ("gueridon", "table_nappe"):
        for x, y, z, r in pts.get(k, ()):
            add("table", x, y, z, r, genre="cafe" if k == "gueridon" else "voyante")
    # à regarder : vitrines, étals, menus, toiles des artistes, chevalets
    for k, arr in pts.items():
        t = next((v for p, v in REGARDER.items() if k.startswith(p)), None)
        if not t:
            continue
        for x, y, z, r in arr:
            fx, fy = face(r)
            add("regarder", x + fx * t[1], y + fy * t[1], z if z < .5 else Z_TROTTOIR, r + math.pi, objet=t[0], module=k)
    # entrées : portes du rez-de-chaussée, le piéton sort ou entre à 0,7 m devant
    for k in [k for k in pts if k.startswith(("door", "arch_door", "nap_porte"))]:       # nap_porte : portes vitrées du Napoléon
        for x, y, z, r in pts.get(k, ()):
            if z < .6:
                fx, fy = face(r)
                add("porte", x + fx * .7, y + fy * .7, Z_TROTTOIR, r + math.pi, seuil=[round(float(x), 2), round(float(y), 2)])
    for k in pts:
        if k.startswith("caleche_"):
            for x, y, z, r in pts[k]:
                add("arret_caleche", x, y, z, r, module=k)
    # places de stationnement occupées : la voiture de la scène la plus proche (à 2,4 m)
    cars = [(x, y, k) for k in VOITURES for x, y, *_ in pts.get(k, ())]
    occ = 0
    if cars:
        C = np.array([(c[0], c[1]) for c in cars])
        for sp in vie["stationnement"]:
            d = np.hypot(C[:, 0] - sp["x"], C[:, 1] - sp["y"])
            i = int(d.argmin())
            sp["occupe"] = bool(d[i] < 2.4)
            sp["vehicule"] = cars[i][2].removesuffix("_b").removesuffix("_c") if sp["occupe"] else None      # variantes d'autos.py : même genre
            occ += sp["occupe"]
    # passants de la scène : figurants de départ, et groupes de discussion
    fig, talk = [], []
    for k, arr in pts.items():
        kind = k.split("_")[0]
        if kind in ("marche", "debout", "assis") and k.count("_") == 2 and k.split("_")[1].isdigit():
            for x, y, z, r in arr:
                fig.append({"etat": kind, "x": round(float(x), 2), "y": round(float(y), 2), "z": round(float(z), 3), "cap": cap_of(r) if kind != "assis" else cap_of(r)})
                if kind == "debout":
                    talk.append((float(x), float(y), float(z), r))
    used, groups = set(), []
    for i, (x, y, z, r) in enumerate(talk):             # grappes de personnes debout à moins de 1,4 m l'une de l'autre
        if i in used:
            continue
        g = [i]
        used.add(i)
        for j, (a, b, *_ ) in enumerate(talk):
            if j not in used and math.hypot(a - x, b - y) < 1.4:
                g.append(j)
                used.add(j)
        groups.append(g)
    for g in groups:
        cx = sum(talk[i][0] for i in g) / len(g)
        cy = sum(talk[i][1] for i in g) / len(g)
        if len(g) >= 2:
            add("discussion", cx, cy, talk[g[0]][2], None, membres=len(g), rayon=.55)
        else:
            add("attente", cx, cy, talk[g[0]][2], talk[g[0]][3] + math.pi)
    lampes = [{"type": k, "x": round(float(x), 2), "y": round(float(y), 2), "z": round(float(z), 3)} for k in LAMPES for x, y, z, _ in pts.get(k, ())]
    vie["activites"] = act
    vie["figurants_initiaux"] = fig
    vie["lampes"] = lampes
    vie["scene"] = {"source": ville, "activites_par_type": nb, "places_occupees": occ, "places": len(vie["stationnement"])}
    return vie


Z_TROTTOIR = plan.Z0


def main_enrichir(d, blend):
    sys.path.insert(0, str(HERE))
    import alentours
    assert all(abs(alentours.RF[k] - plan.RF[k]) < 1e-9 for k in plan.RF) and alentours.CREST_Z == plan.CREST_Z, "berge : constantes de cityforge/vie.py et alentours.py différentes"
    city = json.loads((d / "city.json").read_text(encoding="utf-8"))
    f = d / "vie.json"
    vie = json.loads(f.read_text(encoding="utf-8")) if f.exists() else plan.build(city)
    if "scene" in vie:                                  # on repart du plan, pas d'un fichier déjà enrichi
        vie = plan.build(city)
    pts = lire_points(blend)
    vie = enrichir(vie, pts, str(blend.name))
    f.write_text(json.dumps(vie, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("[vie] enrichi :", vie["scene"], f"{f.stat().st_size // 1024} Ko")


def cli():
    a = sys.argv[sys.argv.index("--") + 1:]
    mode, d = a[0], Path(a[1])
    opt = {}
    for i, t in enumerate(a[2:], 2):
        if t.startswith("--"):
            opt[t[2:]] = a[i + 1] if i + 1 < len(a) and not a[i + 1].startswith("--") else ""
    if mode == "enrichir":
        main_enrichir(d, Path(opt.get("blend", d / "ville.blend")))
    elif mode == "apercu":
        import apercu_vie
        apercu_vie.main(d, opt)


if __name__ == "__main__":
    cli()
