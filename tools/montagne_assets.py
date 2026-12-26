"""Nature de la zone montagneuse (accord de l'utilisateur du 26/12/2026, « tu peux télécharger si cela améliore le rendu ») : Poly Haven, CC0,
dans assets/montagne/ (que la construction de la ville ne lit pas). Données seules (glTF, images), sans compte.

python tools/montagne_assets.py            liste et tailles, sans rien télécharger
python tools/montagne_assets.py --fetch    télécharge ; chaque fichier est vérifié par son MD5
"""
import sys
from concurrent.futures import ThreadPoolExecutor

import assets as A

# nom : résolution des textures du glTF
MODELES = dict(fir_tree_01="2k", fir_sapling="2k", fir_sapling_medium="2k", pine_sapling_medium="2k", island_tree_02="2k", island_tree_03="2k",
               rock_moss_set_02="2k", boulder_01="2k", rock_face_01="2k", rock_face_02="2k", mountainside="2k", rock_07="2k", rock_09="2k")
MATIERES = """forest_leaves_02 forest_leaves_04 forrest_ground_01 mossy_rock aerial_grass_rock cliff_side rock_face_03 gray_rocks rocky_trail_02
dry_river_pebbles weathered_brown_planks wood_planks_grey rustic_stone_wall rusty_corrugated_iron pine_bark bark_brown_02
rough_wood rock_boulder_dry lichen_rock hessian_230 river_small_rocks""".split()


def voulus():
    with ThreadPoolExecutor(8) as ex:
        mod, mat = list(ex.map(A.api, MODELES)), list(ex.map(A.api, MATIERES))
    for n, d in zip(MODELES, mod):
        g = d["gltf"][MODELES[n]]["gltf"]
        yield "modèle", n, f"montagne/models/{n}/{n}.gltf", g
        for rel, f in g["include"].items():
            yield "modèle", n, f"montagne/models/{n}/{rel}", f
    for n, d in zip(MATIERES, mat):
        for cle, court in (("Diffuse", "diff"), ("nor_dx", "nor_dx"), ("arm", "arm"), ("Displacement", "disp")):
            if cle in d:
                yield "matière", n, f"montagne/textures/{n}/{court}.jpg", d[cle]["2k"]["jpg"]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    items = list(voulus())
    tailles = {}
    for _, n, _, f in items:
        tailles[n] = tailles.get(n, 0) + f["size"]
    for n, t in tailles.items():
        print(f"{n:28s} {t / 1e6:8.1f} Mo")
    print(len(MODELES), "modèles,", len(MATIERES), "matières,", len(items), "fichiers,", round(sum(i[3]["size"] for i in items) / 1e6, 1), "Mo")
    if "--fetch" in sys.argv:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(A.fetch, items))
        print("Téléchargés et vérifiés dans", A.OUT / "montagne")
