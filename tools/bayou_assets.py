"""Éléments de nature du bayou (M21, accord de l'utilisateur du 23/12/2026) : Poly Haven, CC0, dans assets/bayou/ (que la construction de la ville ne lit pas).

python tools/bayou_assets.py            liste et tailles, sans rien télécharger
python tools/bayou_assets.py --fetch    télécharge ; chaque fichier est vérifié par son MD5
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import assets as A

MODELES = """root_cluster_01 root_cluster_02 single_root pine_roots dead_tree_trunk dead_tree_trunk_02 tree_stump_01 tree_stump_02 dry_branches_medium_01 moss_01 rock_moss_set_01
modular_wooden_pier pachira_aquatica_01 grass_medium_02 grass_bermuda_01 shrub_02 shrub_03 nettle_plant shrub_sorrel_01 searsia_lucida celandine_01""".split()
MATIERES = """metasequoia_bark japanese_cedar_bark bark_willow mud_forest brown_mud_leaves_01 brown_mud_03 forest_leaves_03 moss_wood park_dirt damp_sand""".split()


def voulus():
    with ThreadPoolExecutor(8) as ex:
        mod, mat = list(ex.map(A.api, MODELES)), list(ex.map(A.api, MATIERES))
    for n, d in zip(MODELES, mod):
        g = (d["gltf"].get("2k") or d["gltf"]["1k"])["gltf"]
        yield "modèle", n, f"bayou/models/{n}/{n}.gltf", g
        for rel, f in g["include"].items():
            yield "modèle", n, f"bayou/models/{n}/{rel}", f
    for n, d in zip(MATIERES, mat):
        for cle, court in (("Diffuse", "diff"), ("nor_dx", "nor_dx"), ("arm", "arm"), ("Displacement", "disp")):
            if cle in d:
                yield "matière", n, f"bayou/textures/{n}/{court}.jpg", d[cle]["2k"]["jpg"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    items = list(voulus())
    print(len(MODELES), "modèles,", len(MATIERES), "matières,", len(items), "fichiers,", round(sum(i[3]["size"] for i in items) / 1e6, 1), "Mo")
    if "--fetch" in sys.argv:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(A.fetch, items))
        print("Téléchargés et vérifiés dans", A.OUT / "bayou")
