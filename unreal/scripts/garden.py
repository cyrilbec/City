"""Garden District praticable (chantier M38) : données du greffon VCGarden et niveau /Game/Garden/L_GardenDistrict.

    python unreal/scripts/garden.py                                   # données (après tools/gd_export.py et tools/gd_lieux.py) :
                                                                      # out/secteurs/garden/plat.json, puis la fiche (tools/secteurs.py)
    VC_GARDEN=niveau UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/garden.py -AllowCommandletRendering

Les matières et maillages gd_* passent par bayou.py (VC_BAYOU=materiaux,maillages VC_BAYOU_MAILLES=gd_...), voir docs/GARDEN.md."""
import json
import math
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
UE = RACINE / "out" / "bayou" / "ue"


def donnees():
    Q = json.load(open(UE / "ajouts_garden.json", encoding="utf-8"))
    # cimetière, café, maisons, hôtel (tools/gd_lieux.py), puis les manoirs de l'agrandissement (tools/gd_extension.py)
    for f in (UE / "ajouts_garden2.json", UE / "ajouts_garden3.json"):
        if not f.exists():
            continue
        L = json.load(open(f, encoding="utf-8"))
        for n, c in L["copies"].items():
            Q["copies"].setdefault(n, []).extend(c)
        for k in ("boites", "lampes", "lieux", "portes", "maisons"):
            Q.setdefault(k, []).extend(L.get(k, []))
        for k, v in L.get("vie", {}).items():
            Q["vie"].setdefault(k, []).extend(v)
    # pièces des lieux où l'on entre : la pose s'y adapte (comme dans les maisons)
    Q["maisons"] += [dict(nom="cafe", min=[59.4, 2.0, 0.], max=[74., 14.6, 3.4]), dict(nom="hotel", min=[-101.5, 9.0, 0.], max=[-82., 18.8, 4.6])]
    # places et collisions corrigées d'après le contrôle (tools/gd_controle.py --corrige, à partir de données non corrigées : l'effacer d'abord)
    f = RACINE / "out" / "bayou" / "ue" / "gd_corrections.json"
    if f.exists():
        K = json.load(open(f, encoding="utf-8"))
        for cle, p in K["personnes"].items():
            liste, i = cle.split(":")
            Q["vie"][liste][int(i)]["p"] = p
        for cle in K["retire"]:                                       # sous terre plutôt qu'ôté : le rang des autres ne change pas
            liste, i = cle.split(":")
            Q["vie"][liste][int(i)]["p"][2] = -50.
        for cle, pts in K["trajets"].items():
            liste, i = cle.split(":")
            Q["vie"][liste][int(i)]["pts"] = pts
        for cle, z in K["meubles"].items():
            nom, i = cle.rsplit(":", 1)
            Q["copies"][nom][int(i)][2] = z
        Q["boites"] += K["boites"]
    for l in Q["lieux"]:
        l.pop("cap_rad", None)
    # herbe en touffes sur les pelouses (points relevés par gd_export.py, recopiés avec chaque copie du jardin)
    f = UE / "gazon_garden.json"
    if f.exists():
        herbe = [[], [], []]
        G = json.load(open(f, encoding="utf-8"))
        g3 = UE / "gazon_garden3.json"
        if g3.exists():
            G.update(json.load(open(g3, encoding="utf-8")))
        for nom, pts in G.items():
            if nom == "gd_rue":                            # le terre-plein seulement, entre les deux chaussées
                pts = [q for q in pts if -19.5 < q[1] < -6.2 and abs(q[0]) < 190]
            for x, y, z, a, *reste in Q["copies"].get(nom, [[0, 0, 0, 0]] if nom == "gd_rue" else []):
                c, s = math.cos(a), math.sin(a)
                for k, (px, py, pz, pa, e) in enumerate(pts):
                    herbe[k % 3].append([round(x + c * px - s * py, 2), round(y + s * px + c * py, 2), round(z + pz - .01, 3), round(a + pa, 2), e])
        for k in range(3):
            Q["copies"][f"gazon{k}"] = herbe[k]
    sys.path.append(str(RACINE / "tools"))                  # append : tools/ a des noms qui sont aussi ici (sons.py)
    import secteurs
    from commun import secteur
    d = secteur.atelier("garden")
    d.mkdir(parents=True, exist_ok=True)
    json.dump(Q, open(d / "plat.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    secteurs.ecrire("garden")
    print("[garden] données :", sum(map(len, Q["copies"].values())), "copies,", len(Q["boites"]), "boîtes,", len(Q["lampes"]), "lampes")


def niveau():
    import unreal
    sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
    import ciel
    EAL = unreal.EditorAssetLibrary
    les, eas = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem), unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ch = "/Game/Garden/L_GardenDistrict"
    if EAL.does_asset_exist(ch):
        les.load_level(ch)
        for a in eas.get_all_level_actors():
            if not isinstance(a, (unreal.WorldSettings, unreal.Brush)):
                a.destroy_actor()
    else:
        les.new_level(ch, False)
    ciel.applique_jour({"square": dict(soleil_elevation_deg=40, soleil_azimut_deg=160)})
    for a in eas.get_all_level_actors():
        if isinstance(a, unreal.VolumetricCloud):
            ciel.regle(a.get_component_by_class(unreal.VolumetricCloudComponent), layer_bottom_altitude=2.2, layer_height=4.0)
        if isinstance(a, unreal.ExponentialHeightFog):
            ciel.regle(a.get_component_by_class(unreal.ExponentialHeightFogComponent), fog_density=.006, fog_height_falloff=.12, start_distance=0., volumetric_fog=True, enable_volumetric_fog=True, volumetric_fog_distance=12000.)
    et = ciel.acteur(unreal.StaticMeshActor, "CielEtoile", (0, 0, 0))
    c = et.get_component_by_class(unreal.StaticMeshComponent)
    c.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Sphere.Sphere"))
    et.set_actor_scale3d(unreal.Vector(16000., 16000., 16000.))
    c.set_material(0, unreal.load_asset("/Game/Ville/Materiaux/M_CielEtoile"))
    ciel.regle(c, cast_shadow=False, mobility=unreal.ComponentMobility.MOVABLE, affect_dynamic_indirect_lighting=False, visible_in_ray_tracing=False, visible_in_real_time_sky_captures=False, generate_overlap_events=False)
    c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    ps = eas.spawn_actor_from_class(unreal.PlayerStart, unreal.Vector(-1360, 200, 120), unreal.Rotator(0, 0, -90))
    ps.set_actor_label("Depart")
    w = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    ciel.regle(w.get_world_settings(), kill_z=-3000.)
    les.save_current_level()
    unreal.log_warning("[garden] niveau enregistré")


if __name__ == "__main__":
    for q in os.environ.get("VC_GARDEN", "donnees").split(","):
        globals()[q]()
