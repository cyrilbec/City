"""Export FBX des modèles d'une zone naturelle : modèle entier et « _loin », origine au pied. Ne pose rien dans Unreal.

    blender -b --factory-startup --python-exit-code 1 -P tools/nature/export_fbx.py -- <secteur.json> [--modeles a,b]
                                                      [--tout] [--duree 150]

Le secteur est la description (monde/zones/…/nature/*.json) : on lit son catalogue et les modèles qu'il a semés
(out/zones/…/donnees/secteur.json). Écrit <sortie>/ue/fbx/*.fbx et <sortie>/ue/manifeste.json.
Reprend là où il s'est arrêté : un FBX plus récent que le code et le catalogue n'est pas refait (--tout : tout refaire).
Les arbres dont le feuillage ferait un FBX énorme sont livrés en bois + rameaux + poses (à copier dans le jeu).
Mêmes réglages d'axes et d'unités que tools/bayou_export.py. Couleurs par sommet « Col », linéaires.
"""
import json
import sys
import time
from pathlib import Path

import bmesh
import bpy

ICI = Path(__file__).resolve().parent
RACINE = ICI.parents[1]
sys.path.insert(0, str(ICI))
import modeles as MD                                        # noqa: E402
import ramure                                               # noqa: E402

T0 = time.time()
REALISE_AU_PLUS = 650_000          # triangles : au-delà, le bois et les rameaux sont livrés séparément
MATIERES = {"nat_feuille": "UE_vegetal", "nat_petale": "UE_petale", "nat_aile": "UE_aile", "nat_mat": "UE_herbe_seche",
            "nat_terre": "UE_terre", "nat_feuille_chene": "UE_feuille_chene", "nat_ecorce_chene": "UE_ecorce_chene",
            "nat_ecorce": "UE_ecorce", "nat_bois_gris": "UE_bois_gris", "nat_roche": "UE_roche", "nat_sable": "UE_sable"}
PAPILLONS = {"nat_monarques_grappe0": lambda r: MD.grappe_monarques("nat_monarques_grappe0", r),
             "nat_monarques_grappe1": lambda r: MD.grappe_monarques("nat_monarques_grappe1", r),
             "nat_monarques_grappe2": lambda r: MD.grappe_monarques("nat_monarques_grappe2", r),
             "nat_monarques_plaque": lambda r: MD.plaque_monarques("nat_monarques_plaque", r),
             "nat_monarque_vol": lambda r: MD.volant("nat_monarque_vol", r)}


def a_l_envers(ob):
    """Un maillage fermé dont le volume est négatif a ses faces tournées vers le dedans : invisible dans Blender, il est creux dans Unreal."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    ferme = len(bm.faces) > 0 and sum(not e.is_manifold for e in bm.edges) < 0.001 * len(bm.edges)
    v = bm.calc_volume(signed=True) if ferme else 1.0
    bm.free()
    return v < 0


def exporter(ob, chemin):
    if a_l_envers(ob):
        raise RuntimeError("%s : faces tournées vers le dedans, le modèle serait creux dans Unreal" % ob.name)
    sc = bpy.context.scene
    sc.collection.objects.link(ob)
    for o in sc.collection.objects:
        o.select_set(o == ob)
    bpy.context.view_layer.objects.active = ob
    t = ob.modifiers.new("t", "TRIANGULATE")
    bpy.ops.export_scene.fbx(filepath=str(chemin), use_selection=True, object_types={"MESH"}, use_mesh_modifiers=True, mesh_smooth_type="OFF", use_tspace=False, colors_type="LINEAR",
                             axis_forward="-Z", axis_up="Y", global_scale=1.0, apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", bake_space_transform=False, add_leaf_bones=False, bake_anim=False, path_mode="AUTO")
    ob.modifiers.remove(t)
    sc.collection.objects.unlink(ob)


def realise(ob):
    """Les copies de rameaux deviennent de la vraie géométrie dans le maillage exporté."""
    g = ob.modifiers["ramure"].node_group
    sortie = next(n for n in g.nodes if n.type == "GROUP_OUTPUT")
    lien = sortie.inputs[0].links[0]
    r = g.nodes.new("GeometryNodeRealizeInstances")
    g.links.new(lien.from_socket, r.inputs[0])
    g.links.new(r.outputs[0], sortie.inputs[0])


def une(ob, nom, ue, fiche_m, cle, realiser=False):
    """Écrit un niveau de détail ; renvoie les triangles du FBX."""
    n = MD.triangles(ob)
    # « realise » (catalogue) : un arbre de forêt, semé par centaines, part en un seul maillage (Nanite) et non en rameaux
    if ob.get("tris_rameaux", 0) and n > REALISE_AU_PLUS and not realiser:
        espece, plat = ob["espece"], list(ob["poses"])
        poses = [[round(float(v), 3) for v in plat[i:i + 8]] for i in range(0, len(plat), 8)]
        ob.modifiers.remove(ob.modifiers["ramure"])
        rameaux = []
        for k in range(ramure.VARIANTES):
            g = ramure.gerbe(espece, k, cle.endswith("_loin"), MD.M, [MD.mats()["chene" if espece == "chene" else "feuille"], MD.mats()["mat"]])
            exporter(g, ue / "fbx" / (g.name + ".fbx"))
            rameaux.append({"fbx": g.name, "triangles": sum(len(p.vertices) - 2 for p in g.data.polygons)})
        (ue / (nom + "_rameaux.json")).write_text(json.dumps({"rameaux": rameaux, "poses": "x, y, z (m), rx, ry, rz (Euler XYZ, rad), échelle, variante ; repère Blender du modèle",
                                                              "n": len(poses), "liste": poses}, separators=(",", ":")), encoding="utf-8")
        fiche_m["rameaux" + ("_loin" if cle.endswith("_loin") else "")] = nom + "_rameaux.json"
        bois = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        exporter(ob, ue / "fbx" / (nom + ".fbx"))
        fiche_m[cle], fiche_m["triangles" + ("_loin" if cle.endswith("_loin") else "")] = nom, bois
        fiche_m["triangles_avec_rameaux" + ("_loin" if cle.endswith("_loin") else "")] = n
        return
    if ob.get("tris_rameaux", 0):
        realise(ob)
    exporter(ob, ue / "fbx" / (nom + ".fbx"))
    fiche_m[cle], fiche_m["triangles" + ("_loin" if cle.endswith("_loin") else "")] = nom, n


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    s = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    opt = lambda n, d: args[args.index(n) + 1] if n in args else d
    sortie = RACINE / s["sortie"]
    ue = sortie / "ue"
    (ue / "fbx").mkdir(parents=True, exist_ok=True)
    catalogue_chemin = RACINE / s["modeles"]
    catalogue = json.loads(catalogue_chemin.read_text(encoding="utf-8"))["modeles"]
    semes = json.loads((sortie / "donnees" / "secteur.json").read_text(encoding="utf-8"))
    noms = opt("--modeles", None)
    if noms:
        noms = noms.split(",")
    else:
        noms = sorted(n for n in catalogue if '"%s"' % n in json.dumps(semes))
        if any(catalogue[n]["fab"] == "chene_monarques" for n in noms):      # les papillons n'accompagnent que leur chêne
            noms += list(PAPILLONS)
    age = max(p.stat().st_mtime for p in (ICI / "modeles.py", ICI / "foret.py", ICI / "desert.py", ICI / "desert_plantes.py", ICI / "ramure.py", catalogue_chemin, ICI / "export_fbx.py"))
    manifeste_chemin = ue / "manifeste.json"
    manifeste = json.loads(manifeste_chemin.read_text(encoding="utf-8")) if manifeste_chemin.exists() else {"modeles": {}}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for m in MD.mats().values():
        m.name = MATIERES.get(m.name, m.name)
    manifeste["repere"] = "origine au pied, +z vers le haut, mètres (FBX en cm comme tools/bayou_export.py) ; couleurs de sommet Col linéaires"
    manifeste["matieres"] = {"UE_ecorce_chene": "assets/montagne/textures/bark_brown_02 x couleur de sommet, mousse sur le dessus et au nord",
                             "UE_ecorce": "assets/montagne/textures/bark_brown_02 x couleur de sommet", "UE_bois_gris": "assets/montagne/textures/wood_planks_grey x couleur de sommet",
                             "UE_vegetal, UE_feuille_chene, UE_petale, UE_aile, UE_herbe_seche": "couleur de sommet, deux faces, translucidité 0,3 à 0,4 (herbe sèche : aucune)",
                             "UE_terre": "couleur de sommet, mouchetée",
                             "UE_roche, UE_sable": "couleur de sommet x photo projetée selon les trois axes (rock_face_03 ; bayou damp_sand)"}
    reste = []
    delai = float(opt("--duree", "150"))
    for nom in noms:
        fbx = ue / "fbx" / (nom + ".fbx")
        if "--tout" not in args and fbx.exists() and fbx.stat().st_mtime > age and nom in manifeste["modeles"]:
            continue
        if time.time() - T0 > delai:
            reste.append(nom)
            continue
        f = {}
        if nom in PAPILLONS:
            ob = PAPILLONS[nom](MD.rngd(nom)).objet(nom, [MD.mats()["aile"], MD.mats()["petale"], MD.mats()["mat"]], True)
            une(ob, nom, ue, f, "fbx")
        else:
            fiche = catalogue[nom]
            f.update({"proche_m": fiche["proche"], "loin_m": fiche["loin"], "aligne_sur_la_pente": bool(fiche.get("aligne"))})
            ob, loin, _ = MD.build(nom, fiche)
            une(ob, nom, ue, f, "fbx", fiche.get("realise", False))
            if loin is not None:
                une(loin, nom + "_loin", ue, f, "fbx_loin", fiche.get("realise", False))
        manifeste["modeles"][nom] = f
        manifeste_chemin.write_text(json.dumps(manifeste, ensure_ascii=False, indent=1), encoding="utf-8")
        print("[export %5.1f s] %s %s" % (time.time() - T0, nom, {k: v for k, v in f.items() if k.startswith("tri")}), flush=True)
    poids = sum(p.stat().st_size for p in (ue / "fbx").glob("*.fbx")) / 1e6
    print("[export] %d modèles, %.0f Mo ; restent : %s" % (len(manifeste["modeles"]), poids, ",".join(reste) or "aucun"), flush=True)


main()
