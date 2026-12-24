"""Exporte les passants Rocketbox en FBX pour Unreal : personnages sur squelette commun, clips nommés, variantes.

blender -b --factory-startup -P tools/export_passants.py -- <dossier de sortie> [--perso Female_Adult_01,Male_Adult_02] [--variantes 3]
        [--clips marche,assis] [--verifier] [--coiffes] [--ajouter]

Écrit dans <dossier> :
  Personnages/<personnage>/SK_<personnage>_v<q>.fbx   maillage animable + squelette (v0, v1... : silhouette, visage, teint, accessoires)
  Personnages/<personnage>/textures/                  couleur et relief (JPEG), cheveux (PNG)
  Animations/<F ou M>/<clip>.fbx                      un clip par fichier, squelette seul : les 8 clips nommés (marche, flanerie, marche_lente, attente, discussion,
                                                      discussion_detendue, telephone, assis) puis tous les autres mouvements Rocketbox sous leur nom d'origine
  passants.json                                       squelettes, clips (durée, vitesse de marche...), personnages, variations de tenue et de teint
  --coiffes : ne réécrit que les FBX des personnages dont la variante porte une coiffe (casquette, paille, feutre), sans toucher aux clips ni à
              passants.json (après un changement de `people.HAT_DROP` ou de `people.hat`)
  --tetes : ne réécrit que les FBX des personnages (tous, ou ceux de --perso) et leur ligne de passants.json : à faire quand les têtes
              MetaHuman (`blender/tetes_mh.py`) changent ; plusieurs processus peuvent se partager les personnages par --perso
  --teints : ne recalcule que `teint` (peau du corps ramenée à celle du visage) dans passants.json, sans réécrire de FBX ; ensuite, `VC_FOULE=placer`
  --ajouter : n'exporte que les clips absents de passants.json (ou ceux de --clips), sans toucher aux personnages, et les ajoute
              au manifeste existant (gestes de conversation de `people/gestes/`, chantier M8) ; foule.py n'importera que ceux-là
  verification.json                                   avec --verifier : réimport de chaque fichier dans Blender (os, clips, points)

Les personnages d'un même sexe ont exactement le même squelette (80 os Biped + un os `root` à l'origine) : un squelette Unreal par sexe, et
les clips recalés sur le personnage de référence conviennent à tous. Mètres dans Blender, le personnage regarde vers -y ; export avec les axes
par défaut de Blender (le FBX est en centimètres). Voir docs/UNREAL.md.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path += [str(ROOT / "blender"), str(ROOT)]

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import passants as P  # noqa: E402
import people  # noqa: E402


def options():
    a = sys.argv[sys.argv.index("--") + 1:]
    o = {"dir": Path(a[0]).resolve(), "perso": None, "variantes": 2, "clips": None, "tous": True, "verifier": False, "coiffes": False, "ajouter": False, "tetes": False, "teints": False}
    i = 1
    while i < len(a):
        t = a[i]
        if t == "--perso":
            o["perso"] = a[i + 1].split(",")
            i += 1
        elif t == "--variantes":
            o["variantes"] = int(a[i + 1])
            i += 1
        elif t == "--clips":
            o["clips"] = a[i + 1].split(",")
            i += 1
        elif t == "--coiffes":
            o["coiffes"] = True
        elif t == "--ajouter":
            o["ajouter"] = True
        elif t == "--tetes":
            o["tetes"] = True
        elif t == "--teints":
            o["teints"] = True
        elif t == "--verifier":
            o["verifier"] = True
        i += 1
    return o


def fbx(path, objs, anim=False):
    """Export FBX pour Unreal : axes par défaut de Blender, unités FBX (centimètres), pas d'os feuilles, animation cuite sans simplification."""
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kw = dict(filepath=str(path), use_selection=True, object_types={"ARMATURE"} if anim else {"ARMATURE", "MESH"},
              apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, use_armature_deform_only=False, bake_anim=anim,
              bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
              bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0., path_mode="RELATIVE",
              colors_type="LINEAR", primary_bone_axis="Y", secondary_bone_axis="X", mesh_smooth_type="FACE")
    ok = bpy.ops.export_scene.fbx.get_rna_type().properties.keys()
    bpy.ops.export_scene.fbx(**{k: v for k, v in kw.items() if k in ok})


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions):
        for d in list(coll):
            coll.remove(d)


def export_anims(g, who, out, clips, tous, log):
    """Recale chaque clip sur le personnage de référence du sexe `g` et l'exporte seul avec le squelette."""
    folder, obs, arm, fine = P.import_char(who)
    rig = P.clean_rig(arm, f"Armature_{g}")
    P.drop(obs)
    info = {}
    todo = [c for c in P.available(g) if not clips or c in clips]
    for c in todo:
        act, i = P.bake(rig, g, c, window=(1, 900))                               # 30 s au plus : les assis en durent 37
        rig.animation_data.action = act
        sc = bpy.context.scene
        sc.frame_start, sc.frame_end, sc.name = 1, i["images"], c      # l'exportateur cuit la plage de la scène et nomme la prise d'après la scène
        f = out / "Animations" / g / f"{c}.fbx"
        fbx(f, [rig], anim=True)
        i.update({"fichier": str(f.relative_to(out)).replace("\\", "/"), "libelle": P.LABEL[c], "mouvement_source": P.CLIPS[c][0]})
        if c in P.GESTES:
            i["geste"] = True
        info[c] = i
        rig.animation_data.action = None
        log(f"clip {g}/{c} : {i['images']} images, {i['duree_s']} s, vitesse {i['vitesse_ms']} m/s")
    nb = len(rig.data.bones)
    clear()
    return info, nb


def export_people(who, out, count, log, seulement=None):
    import materials
    if not bpy.data.materials.get("clothc"):           # matières calculées nécessaires aux accessoires avant leur remplacement
        materials.make_all(False)
    res = []
    for key in P.variant_keys(who, count):
        if seulement and not seulement(people.everything()[key][3] if key in people.everything() else ()):
            continue
        q = int(key.split("_")[2]) if key.count("_") == 2 and key.split("_")[2].isdigit() else 0
        q = q if key.startswith("marche_") else 0
        v = P.build_variant(who, key, "export", out / "Personnages" / who)
        f = out / "Personnages" / who / f"SK_{who}_v{q}.fbx"
        v["mesh"].name = f"SK_{who}_v{q}"
        v["rig"].name = "Armature"
        fbx(f, [v["rig"], v["mesh"]])
        res.append({"fichier": str(f.relative_to(out)).replace("\\", "/"), "variante": q, "sexe": people.sex(who), "personnage": who, "metier": not (who in people.names()), "echelle": round(v["echelle"], 4),
                    "teint": [round(x, 3) for x in v["teint"]], "accessoires": v["accessoires"], "triangles": v["triangles"], "source": key, **({"mh": v["mh"]} if v["mh"] else {})})
        log(f"{f.name} : {v['triangles']} triangles, échelle {v['echelle']:.3f}, accessoires {v['accessoires']}")
        clear()
    return res


def teints(out, who_all, log):
    """`teint` de chaque personnage à tête MetaHuman, d'après la peau de ses mains (passants.peau_mains)."""
    f = out / "passants.json"
    m = json.loads(f.read_text(encoding="utf-8"))
    for who in who_all:
        ps = [p for p in m["personnages"] if p["personnage"] == who and p.get("mh")]
        if not ps:
            continue
        clear()
        dossier = ROOT / "assets" / "people" / who
        obs = people.load(next(dossier.glob("*.fbx")))
        mesh = max((o for o in obs if o.type == "MESH"), key=lambda o: len(o.data.polygons))
        nue = P.peau_mains(mesh, dossier)
        if nue is None:
            log(who, ": mains couvertes, teint gardé")
            continue
        for p in ps:
            t = P.teint_mh(p["mh"]["nom"], nue)
            log(p["personnage"], p["variante"], p["teint"], "->", list(t), "clarté x%.2f" % (sum(a * b for a, b in zip(t, nue)) / max(1e-6, sum(a * b for a, b in zip(p["teint"], nue)))))
            p["teint"] = list(t)
    f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


def verifier(out, manifest, log):
    """Réimporte chaque FBX dans une scène vide : nombre d'os, clips, plage d'images, sommets, groupes de sommets."""
    rep = {"personnages": [], "animations": []}
    for g, d in manifest["clips"].items():
        for c, i in d.items():
            clear()
            bpy.ops.import_scene.fbx(filepath=str(out / i["fichier"]), use_anim=True)
            arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
            act = arm.animation_data.action if arm.animation_data else None
            fr = tuple(int(x) for x in act.frame_range) if act else None
            rep["animations"].append({"fichier": i["fichier"], "os": len(arm.data.bones), "action": act.name if act else None, "images": fr, "ok": bool(act) and fr[1] - fr[0] + 1 >= i["images"] - 1})
    for p in manifest["personnages"]:
        clear()
        bpy.ops.import_scene.fbx(filepath=str(out / p["fichier"]), use_anim=False)
        arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        me = next(o for o in bpy.data.objects if o.type == "MESH")
        h = max((me.matrix_world @ v.co).z for v in me.data.vertices)
        rep["personnages"].append({"fichier": p["fichier"], "os": len(arm.data.bones), "sommets": len(me.data.vertices), "groupes": len(me.vertex_groups),
                                   "materiaux": len(me.data.materials), "hauteur_m": round(h, 3), "ok": len(arm.data.bones) >= 81 and len(me.vertex_groups) >= 60})
    rep["tout_ok"] = all(r["ok"] for r in rep["animations"] + rep["personnages"])
    (out / "verification.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    log("vérification :", "tout est lisible" if rep["tout_ok"] else "DÉFAUTS, voir verification.json", f"({len(rep['animations'])} clips, {len(rep['personnages'])} personnages)")
    return rep


def ajouter(o, out, who_all, log):
    """Ajoute à passants.json les clips qui y manquent (ou ceux de --clips), recalés sur le même personnage de référence."""
    f = out / "passants.json"
    manifest = json.loads(f.read_text(encoding="utf-8"))
    n = 0
    for g in "FM":
        ref = manifest["squelettes"][g]["reference"]
        deja = manifest["clips"].setdefault(g, {})
        todo = [c for c in P.available(g) if (c in o["clips"] if o["clips"] else c not in deja)]
        if not todo:
            continue
        info, nb = export_anims(g, ref, out, todo, o["tous"], log)
        if nb != manifest["squelettes"][g]["os"]:
            raise SystemExit(f"squelette {g} : {nb} os au lieu de {manifest['squelettes'][g]['os']}, rien n'est écrit")
        deja.update(info)
        n += len(info)
        f.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")   # après chaque sexe : un arrêt ne perd pas tout
    log(f"{n} clips ajoutés -> {f}")


def main():
    o = options()
    out = o["dir"]
    out.mkdir(parents=True, exist_ok=True)
    log = lambda *a: print("[passants]", *a, flush=True)
    who_all = o["perso"] or people.names(tous=True)
    if o["ajouter"]:
        ajouter(o, out, who_all, log)
        return
    if o["teints"]:
        teints(out, who_all, log)
        return
    if o["tetes"]:                                    # personnages seuls (têtes MetaHuman), part par part : passants.json n'est touché que pour eux
        import os
        import time
        neufs = []
        for who in who_all:
            neufs += export_people(who, out, o["variantes"], log)
        verrou = out / "passants.verrou"
        while True:                                   # plusieurs processus se partagent les personnages
            try:
                os.close(os.open(verrou, os.O_CREAT | os.O_EXCL))
                break
            except FileExistsError:
                time.sleep(.2)
        try:
            f = out / "passants.json"
            m = json.loads(f.read_text(encoding="utf-8"))
            cle = lambda p: (p["personnage"], p["variante"])
            d = {cle(p): p for p in neufs}
            m["personnages"] = [d.pop(cle(p), p) for p in m["personnages"]] + list(d.values())
            f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        finally:
            verrou.unlink()
        log(f"{len(neufs)} personnages réécrits")
        return
    if o["coiffes"]:
        coiffe = lambda acc: any(a in ("casquette", "paille", "feutre") for a in acc)
        n = sum(len(export_people(who, out, o["variantes"], log, coiffe)) for who in who_all)
        log(f"{n} fichiers de personnages à coiffe réécrits -> {out}")
        return
    manifest = {"format": "passants/1", "unites": "FBX en centimètres (Blender en mètres, échelle FBX_SCALE_ALL), 30 images par seconde",
                "orientation": "personnage face à -y dans Blender : même convention que Y inversé de la ville ; dans Unreal, tourner la maille de -90 degrés en lacet comme le mannequin du modèle Third Person",
                "squelettes": {}, "clips": {}, "personnages": [], "variations": {}}
    for g in "FM":
        refs = [w for w in who_all if people.sex(w) == g]
        if not refs:
            continue
        info, nb = export_anims(g, refs[0], out, o["clips"], o["tous"], log)
        manifest["clips"][g] = info
        manifest["squelettes"][g] = {"os": nb, "reference": refs[0], "racine": "root", "bassin": P.PELVIS,
                                     "note": "mêmes os et mêmes positions de repos pour tous les personnages de ce sexe ; Unreal : un asset Skeleton par sexe"}
    for who in who_all:
        manifest["personnages"] += export_people(who, out, o["variantes"], log)
    try:
        from street import PANTS, TOPS      # palettes de tenues de la ville
    except Exception as e:                  # street.py importe toute la chaîne de construction
        log("palettes de street.py illisibles :", e)
        TOPS = PANTS = ()
    hexa = lambda c: c if isinstance(c, str) else "#%02x%02x%02x" % tuple(int(255 * x) for x in c)
    manifest["variations"] = {
        "peau": {"teints_multiplicateurs": [list(t) for t in people.TONES], "sombres": sorted(people.DARK), "clairs": sorted(people.FAIR),
                 "usage": "Base Color de la peau multipliée par `teint` (déjà choisi pour chaque variante) ; seule la peau orangée est teintée (voir people.tone)"},
        "tenue": {"haut": [hexa(c) for c in TOPS], "bas": [hexa(c) for c in PANTS], "blanc": "#ffffff = tenue d'origine",
                  "couleur_de_sommet": "canal R = vêtement du haut, G = vêtement du bas, B = luminosité moyenne du tissu d'origine ; la teinte choisie remplace la couleur d'origine du tissu, "
                                       "en gardant ses plis (couleur d'origine / B, puis multipliée par la teinte ; voir people.dye)"},
        "accessoires": "casquette, paille, feutre, lunettes de soleil, sac à dos : fondus dans le maillage et liés à la tête ou à la colonne. Le sac de courses (people.bag) n'est pas exporté : "
                       "à attacher à la socket de la main (Bip01 R Hand)",
        "echelle": "taille de la personne (1 +- 3,5 %) : à appliquer au composant maillage, pas au squelette",
    }
    (out / "passants.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"{len(manifest['personnages'])} fichiers de personnages, {sum(len(v) for v in manifest['clips'].values())} clips -> {out}")
    if o["verifier"]:
        verifier(out, manifest, log)


main()
