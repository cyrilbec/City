"""Ce qu'une zone naturelle a de propre et qui n'est pas un modèle copié : pistes, fils des clôtures, mares, en FBX pour
Unreal, et les points d'accroche des papillons. Blender sans interface, quelques secondes.

    blender -b --factory-startup --python-exit-code 1 -P tools/nature/export_ouvrages.py -- <secteur.json>

Écrit <sortie>/ue/ouvrages/ : nat_piste.fbx, nat_fils.fbx, nat_mare.fbx (origine au centre du secteur, z = 0 au zéro de la
carte ; couleurs « Col », emplacements UE_piste, UE_fil, UE_eau) et points.json {arbre : {grappes, ecorce}}.
"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
sys.path.insert(0, str(ICI))
import modeles as MD  # noqa: E402
import rendu  # noqa: E402  (piste() et maillage() : la même géométrie que les images de référence)


def exporter(obs, chemin):
    sc = bpy.context.scene
    for o in sc.collection.objects:
        o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.modifiers.new("t", "TRIANGULATE")
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    print("[ouvrages]", chemin.name, len(ob.data.polygons), "faces", flush=True)
    bpy.data.objects.remove(ob)


def mat(nom):
    return bpy.data.materials.new(nom)


def main():
    secteur = json.loads((RACINE / sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    base = RACINE / secteur["sortie"]
    s = json.loads((base / "donnees" / "secteur.json").read_text(encoding="utf-8"))
    sortie = base / "ue" / "ouvrages"
    sortie.mkdir(parents=True, exist_ok=True)
    sol = np.load(base / "rendu" / "sol.npz")
    fine, Z = sol["fine"], sol["z"].astype(float)

    def sol_z(x, y):
        j = min(max(x - fine[0], 0), Z.shape[1] - 1.001)
        i = min(max(y - fine[1], 0), Z.shape[0] - 1.001)
        b, c = int(j), int(i)
        u, v = i - c, j - b
        return (Z[c, b] * (1 - v) + Z[c, b + 1] * v) * (1 - u) + (Z[c + 1, b] * (1 - v) + Z[c + 1, b + 1] * v) * u

    bx = secteur["boite"]
    O = np.array(((bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2, 0.0))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mp, mf, me = mat("UE_piste"), mat("UE_fil"), mat("UE_eau")

    obs = []
    for p in s["traces"]["pistes"]:
        o = rendu.piste(p, sol_z, mp)
        co = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", co)
        o.data.vertices.foreach_set("co", (co.reshape(-1, 3) - O.astype(np.float32)).ravel())
        o.data.update()
        obs.append(o)
    if obs:
        exporter(obs, sortie / "nat_piste.fbx")

    obs = []
    for f in s["traces"]["clotures"]:
        P = np.array(f) - O
        V, F = [], []
        for i in range(len(P) - 1):
            d = P[i + 1] - P[i]
            w = np.cross(d, (0, 0, 1.0))
            w /= np.linalg.norm(w) + 1e-9
            u = np.cross(w, d)
            u /= np.linalg.norm(u) + 1e-9
            mi = (P[i] + P[i + 1]) / 2 - (0, 0, 0.035)
            n = len(V)
            for p in (P[i], mi, P[i + 1]):
                V += [p + w * 0.004, p + u * 0.004, p - w * 0.004, p - u * 0.004]
            F += [(n + q * 4 + j, n + q * 4 + (j + 1) % 4, n + q * 4 + 4 + (j + 1) % 4, n + q * 4 + 4 + j) for q in range(2) for j in range(4)]
        if V:
            obs.append(rendu.maillage("fil", V, F, [mf], np.array([(0.075, 0.060, 0.048)] * len(V)), lisse=False))
    if obs:
        exporter(obs, sortie / "nat_fils.fbx")

    obs = []
    for m in s["propre"]["mares"]:
        V = np.array(m["contour"]) - O
        V[:, 2] = m["niveau"]
        n = len(V)
        if (V[:, 0] * np.roll(V[:, 1], -1) - np.roll(V[:, 0], -1) * V[:, 1]).sum() < 0:      # contour en sens direct : faces vers le ciel
            V = V[::-1]
        V = np.vstack([V, V.mean(axis=0)])
        obs.append(rendu.maillage("mare", V, [(i, (i + 1) % n, n) for i in range(n)], [me], np.array([(0.075, 0.068, 0.030)] * len(V)), lisse=False))
    if obs:
        exporter(obs, sortie / "nat_mare.fbx")

    catalogue = json.loads((RACINE / secteur["modeles"]).read_text(encoding="utf-8"))["modeles"]
    pts = {}
    for e in s["poses"]:
        if catalogue[e["asset"]]["fab"] != "chene_monarques":
            continue
        MD.MATS.clear()
        _, _, p = MD.build(e["asset"], catalogue[e["asset"]])
        pts[e["asset"]] = {"grappes": [[float(v) for v in q] for q, _ in p["grappes"]],
                           "ecorce": [[[float(v) for v in q], [float(v) for v in n]] for q, n in p["ecorce"]]}
    (sortie / "points.json").write_text(json.dumps(pts, separators=(",", ":")), encoding="utf-8")
    print("[ouvrages] points :", {k: (len(v["grappes"]), len(v["ecorce"])) for k, v in pts.items()}, flush=True)


main()
