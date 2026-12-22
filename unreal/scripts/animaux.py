"""Chiens, chats, pigeons et mouettes à squelette (chantier M10, greffon VCAnimaux ; voir docs/UNREAL.md, « Animaux »).

Étape « animaux » de importer.py, après `oiseaux` et `foule` ; seule, sans interface (avec carte graphique pour que les matériaux se compilent) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/animaux.py
        -unattended -nosplash -stdout
Avant : `blender -b --factory-startup -P tools/export_animaux.py -- out/vieux_carre/animaux`, et le greffon VCAnimaux compilé.
Sous-étapes (VC_ANIMAUX, défaut : toutes) : donnees, assets, placer. VC_FORCE=1 : tout réimporter.
Sans Unreal (places à graine fixe, et carte de contrôle) :
    python unreal/scripts/animaux.py --donnees [--carte carte.png] [--sortie fichier.json]

`donnees` écrit unreal/VieuxCarre/Data/animaux.json : inventaire de l'export (clips, robes, articulations), places des chats et leurs refuges, perchoirs et
cercles de vol des mouettes. Les chiens n'ont pas de place : ils suivent les marcheurs étiquetés `vc_chien=<race>` par foule.py. Les pigeons
remplacent, près de la caméra, les BP_Pigeon posés par oiseaux.py. Sans export (assets/ absent) : rien n'est importé, le fichier est vide d'espèces
et le greffon ne fait rien.
"""
import json
import math
import os
import random
import sys
import time
from pathlib import Path

ENV = os.environ
T0 = time.time()
try:
    import unreal
    if not hasattr(unreal, "Paths"):             # (lancé depuis la racine du projet : le dossier unreal/ n'est pas le module de l'éditeur)
        raise ImportError
    PROJET = Path(unreal.Paths.project_dir())
    RACINE = PROJET.parent.parent
except ImportError:
    unreal = None
    RACINE = Path(__file__).resolve().parents[2]
    PROJET = RACINE / "unreal" / "VieuxCarre"
sys.path.insert(0, str(Path(__file__).resolve().parent))
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
SRC = EXPORT.parent / "animaux"
DONNEES = PROJET / "Data" / "animaux.json"
SOUS = [e for e in (ENV.get("VC_ANIMAUX") or "donnees,assets,placer").split(",") if e]
FORCE = ENV.get("VC_FORCE") == "1"
AN = "/Game/Animaux"
GRAINE = 23
MAX_CHATS = 20
CREST_Z, WHARF_Z = 4.4, 1.0            # berge (blender/alentours.py)


def log(*a):
    print(f"[animaux {time.time() - T0:7.1f}s]", *a, flush=True)
    if unreal:
        unreal.log_warning("[animaux] " + " ".join(str(x) for x in a))


def lit_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


# ==================================================================== places (Python pur)
def ue(x, y, z):
    return [round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1)]


def lacet_ue(cap):
    return round((-cap + 180) % 360 - 180, 1)


def refuges(obs, x, y, z, ux, uy, nx, ny, rng):
    """Trajets de fuite le long du mur : (ux, uy) longe la façade, (nx, ny) s'en éloigne. -> listes de points libres d'obstacles."""
    import obstacles
    res = []
    for s in (1, -1):
        for d in (rng.uniform(9, 14), rng.uniform(6, 9), 5.0):
            ok = None
            for off in (.0, .35, .75, 1.2):
                pts = [(x, y, z), (x + ux * s * 1.2 + nx * off, y + uy * s * 1.2 + ny * off, z), (x + ux * s * d + nx * off, y + uy * s * d + ny * off, z)]
                if not obstacles.fautes(obs, pts[1:], .13, ferme=False):
                    ok = pts
                    break
            if ok:
                res.append([ue(*p) for p in ok[1:]])
                break
    return res


def chats(city, vie, obs, rng):
    """Une vingtaine de chats au plus : seuils de porte, tonneaux, dessous de banc, cours. Écartés de 45 m au moins les uns des autres."""
    import obstacles
    res = []
    robes = ["noir", "tigre", "roux", "bicolore", "gris", "calico"]

    def loin(x, y, d):
        return all(math.hypot(x - c["_x"], y - c["_y"]) > d for c in res)

    def ajoute(x, y, z, cap, support, postures, fuites):
        r = [q for q in robes if q not in [c["robe"] for c in res[-3:]]]
        res.append({"_x": x, "_y": y, "pos": ue(x, y, z), "lacet": lacet_ue(cap), "robe": rng.choice(r), "support": support, "postures": postures,
                    "echelle": round(rng.uniform(.92, 1.08), 3), "fuites": fuites})

    calmes = {"Bourbon St": .15, "Canal St": 0., "Decatur St": .4}
    # seuils : le long du mur, à côté de la porte (cap : la personne qui entre regarde la façade)
    portes = [a for a in vie["activites"] if a["type"] == "porte"]
    rng.shuffle(portes)
    n = 0
    for a in portes:
        if n >= 9:
            break
        if rng.random() > calmes.get(a.get("rue"), 1.) or math.hypot(a["x"], a["y"] + 150) > 420:
            continue
        c = math.radians(a["cap"])
        ix, iy = math.cos(c), math.sin(c)                       # vers la façade
        s = rng.choice((-1, 1)) * rng.uniform(.95, 1.25)
        sx, sy = a.get("seuil", (a["x"] + .7 * ix, a["y"] + .7 * iy))[:2]
        x, y = sx - iy * s - ix * .28, sy + ix * s - iy * .28
        z = a["z"]
        if not loin(x, y, 45) or not .17 < obs.plus_proche(x, y, z)[0] < .75:
            continue
        f = refuges(obs, x, y, z, -iy, ix, -ix, -iy, rng)
        if not f:
            continue
        ajoute(x, y, z, a["cap"] + 180 + rng.uniform(-50, 50), "seuil", rng.choice((["assis", "toilette"], ["couche", "dort"], ["assis", "couche"])), f)
        n += 1
    # sur un tonneau debout
    c = obstacles.lit_instances(EXPORT / "instances.bin", {"tonneau", "bench"})
    ton = [t for t in c.get("tonneau", []) if abs(t[3]) < .02 and abs(t[4]) < .02 and t[2] < 1.]
    rng.shuffle(ton)
    n = 0
    for t in ton:
        if n >= 4:
            break
        x, y, z = t[0], t[1], t[2]
        if not loin(x, y, 45) or math.hypot(x, y + 150) > 420:
            continue
        dessus = z + .871 * t[8]
        # vers où descendre : le côté le plus dégagé
        best = max((k * math.pi / 8 for k in range(16)), key=lambda q: min(obs.plus_proche(x + r * math.cos(q), y + r * math.sin(q), z)[0] for r in (.75, 1.1, 1.5)))
        nx, ny = math.cos(best), math.sin(best)
        f = refuges(obs, x + .8 * nx, y + .8 * ny, z, -ny, nx, nx, ny, rng)
        if not f:
            continue
        ajoute(x, y, dessus, math.degrees(best) + rng.uniform(-30, 30), "tonneau", ["assis", "toilette"] if n % 2 else ["assis", "couche"], f)
        n += 1
    # à l'ombre d'un banc
    bancs = list(c.get("bench", []))
    rng.shuffle(bancs)
    n = 0
    for t in bancs:
        if n >= 2:
            break
        x, y, z, rz = t[0], t[1], t[2], t[5]
        dx, dy = -math.sin(rz), math.cos(rz)                    # +y du module
        x, y = x - .2 * dx, y - .2 * dy
        if not loin(x, y, 45):
            continue
        f = refuges(obs, x - 1.0 * dx, y - 1.0 * dy, z, math.cos(rz), math.sin(rz), -dx, -dy, rng)
        if f:
            ajoute(x, y, z, math.degrees(rz) - 90 + rng.uniform(-60, 60), "banc", ["couche", "dort"], f)
            n += 1
    # cours : le long d'un mur, à l'intérieur des îlots bâtis
    ilots = [b["land"]["pts"] for b in city["blocks"] if b["kind"] == "built"]
    n = 0
    for _ in range(6000):
        if n >= 5 or len(res) >= MAX_CHATS:
            break
        P = rng.choice(ilots)
        x, y, z = rng.uniform(min(q[0] for q in P), max(q[0] for q in P)), rng.uniform(min(q[1] for q in P), max(q[1] for q in P)), .16
        if math.hypot(x, y + 150) > 420 or not obstacles._dans_poly(x, y, P) or not loin(x, y, 45):
            continue
        if min(obstacles._dist_seg(x, y, *u[:2], *v[:2]) for u, v in zip(P, P[1:] + P[:1])) < 6.:
            continue
        dm, ob = obs.plus_proche(x, y, z)
        if ob is None or ob.nom != "batiment" or not .3 < dm < .8:
            continue
        q = max((k * math.pi / 8 for k in range(16)), key=lambda q: min(obs.plus_proche(x + r * math.cos(q), y + r * math.sin(q), z)[0] for r in (.5, 1., 1.5, 2.2)))
        if min(obs.plus_proche(x + r * math.cos(q), y + r * math.sin(q), z)[0] for r in (.5, 1., 1.5, 2.2)) < .5:
            continue                                             # renfoncement trop étroit
        f = refuges(obs, x, y, z, -math.sin(q), math.cos(q), math.cos(q), math.sin(q), rng)
        if f:
            ajoute(x, y, z, math.degrees(q) + rng.uniform(-40, 40), "cour", rng.choice((["assis", "couche"], ["couche", "dort"], ["assis", "toilette"])), f)
            n += 1
    for r in res:
        del r["_x"], r["_y"]
    return res[:MAX_CHATS]


def mouettes(vie, rng):
    """Perchoirs (garde-corps de la crête, bord du quai) et cercles de vol au-dessus de la berge."""
    b = vie.get("berge")
    if not b:
        return {"perchoirs": [], "vols": []}
    ys, D, (x0, x1), xc = b["ys"], b["D"], b["zone"], b["xc"]
    per, x = [], x0 + 12
    while x < x1 - 12:
        g = rng.choice((1, 1, 2, 3))
        rail = rng.random() < .6
        for k in range(g):
            px = x + k * rng.uniform(.55, 1.5)
            if rail:
                # sur la lisse : seulement au droit d'un poteau ou entre deux, tournée vers le fleuve ou la promenade
                per.append(ue(px, ys - (D["crest"] - .5), CREST_Z + 1.08) + [lacet_ue(rng.choice((-90, -90, 90)) + rng.uniform(-14, 14))])
            else:
                per.append(ue(px, ys - (D["wharf"] - rng.uniform(.25, .8)), WHARF_Z) + [lacet_ue(-90 + rng.uniform(-60, 60))])
        x += rng.uniform(14, 34)
    vols = []
    for i in range(10):
        vols.append({"centre": ue(x0 + (x1 - x0) * (i + .5) / 10 + rng.uniform(-10, 10), ys - rng.uniform(D["crest"] + 6, D["wharf"] + 22), 0.),
                     "rayon": round(100 * rng.uniform(11, 22)), "hauteur": round(100 * rng.uniform(9.5, 17)), "vitesse": round(100 * rng.uniform(7.5, 10)),
                     "sens": rng.choice((-1, 1)), "phase": round(rng.uniform(0, 1), 3)})
    vols.sort(key=lambda v: abs(v["centre"][0] - 100 * xc))
    return {"perchoirs": per, "vols": vols}


def donnees(sortie=DONNEES, carte=None):
    fj = SRC / "animaux.json"
    d = {"format": 1, "especes": {}, "chats": [], "mouettes": {"perchoirs": [], "vols": []}}
    if not fj.is_file():
        log("pas d'export", fj, ": aucun animal (les oiseaux de oiseaux.py restent)")
    else:
        inv = lit_json(fj)
        for e, q in inv["especes"].items():
            d["especes"][e] = {k: q[k] for k in ("attache", "clips", "robes") if k in q}
            d["especes"][e]["robes"] = list(q["robes"])
        import obstacles
        city, vie = lit_json(EXPORT.parent / "city.json"), lit_json(EXPORT.parent / "vie.json")
        obs = obstacles.Obstacles(EXPORT, city)
        d["chats"] = chats(city, vie, obs, random.Random(GRAINE))
        d["mouettes"] = mouettes(vie, random.Random(GRAINE + 1))
        if carte:
            dessine(city, d, carte)
    Path(sortie).write_text(json.dumps(d, ensure_ascii=False, indent=None, separators=(",", ":")).replace('{"pos"', '\n{"pos"').replace('"mouettes"', '\n"mouettes"') + "\n", encoding="utf-8")
    from collections import Counter
    log(f"{sortie} : {len(d['chats'])} chats", dict(Counter(c["support"] for c in d["chats"])), dict(Counter(c["robe"] for c in d["chats"])),
        f"; {len(d['mouettes']['perchoirs'])} perchoirs, {len(d['mouettes']['vols'])} vols")
    return d


def dessine(city, d, chemin):
    from PIL import Image, ImageDraw
    k = 1.6
    W, H = 1500, 1300
    im = Image.new("RGB", (W, H), "#f4f1ea")
    g = ImageDraw.Draw(im)
    p = lambda x, y: (W / 2 + x * k, H / 2 - (y + 60) * k)
    for b in city["buildings"]:
        for v in b["volumes"]:
            g.polygon([p(*q[:2]) for q in v["poly"]["pts"]], fill="#cfc6b6")
    col = {"seuil": "#c0392b", "tonneau": "#8e44ad", "banc": "#2471a3", "cour": "#1e8449"}
    for i, c in enumerate(d["chats"]):
        x, y = c["pos"][0] / 100, -c["pos"][1] / 100
        for f in c["fuites"]:
            g.line([p(x, y)] + [p(q[0] / 100, -q[1] / 100) for q in f], fill="#e67e22", width=2)
        a, b = p(x, y)
        g.ellipse((a - 5, b - 5, a + 5, b + 5), fill=col[c["support"]])
        g.text((a + 7, b - 6), f"{i} {c['robe']}", fill="black")
    for q in d["mouettes"]["perchoirs"]:
        a, b = p(q[0] / 100, -q[1] / 100)
        g.ellipse((a - 2, b - 2, a + 2, b + 2), fill="#17a589")
    im.save(chemin)


# ==================================================================== import
def regle(o, **props):
    for k, v in props.items():
        o.set_editor_property(k, v)


def tache(fichier, dossier, nom, ui, usine):
    t = unreal.AssetImportTask()
    regle(t, filename=str(fichier), destination_path=dossier, destination_name=nom, automated=True, replace_existing=True, save=False, factory=usine)
    if ui is not None:
        t.set_editor_property("options", ui)
    return t


def options(squelette=None, animation=False):
    ui = unreal.FbxImportUI()
    regle(ui, import_mesh=not animation, import_textures=False, import_materials=False, import_as_skeletal=not animation, import_animations=animation,
          automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_ANIMATION if animation else unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    if squelette:
        ui.set_editor_property("skeleton", squelette)
    if not animation:
        ui.set_editor_property("create_physics_asset", False)
    d = ui.anim_sequence_import_data if animation else ui.skeletal_mesh_import_data
    regle(d, convert_scene=True, convert_scene_unit=False, import_uniform_scale=1.0)       # le fichier est déjà en centimètres
    return ui


def importe_maillage(e, inv):
    """SK_<espece> et son squelette ; la hauteur est comparée à celle des articulations (l'import FBX change parfois d'échelle en cours de session)."""
    EAL, AT = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
    dos, nom = f"{AN}/{e}", f"SK_{e}"
    if EAL.does_asset_exist(f"{dos}/{nom}"):
        if not FORCE:
            return unreal.load_asset(f"{dos}/{nom}")
        for a in EAL.list_assets(dos, recursive=True):          # maillage, squelette et clips ensemble : un réimport par-dessus fausse les tailles
            if "/T_" not in a:
                EAL.delete_asset(a.split(".")[0])
    art = inv["articulations"]
    attendu = max(abs(a[1] - b[1]) for a in art.values() for b in art.values())            # longueur entre articulations extrêmes (cm)
    ech, mesh = 1.0, None
    for _ in range(3):
        ui = options()
        ui.skeletal_mesh_import_data.set_editor_property("import_uniform_scale", ech)
        t = tache(SRC / e / f"SK_{e}.fbx", dos, nom, ui, unreal.FbxFactory())
        AT.import_asset_tasks([t])
        mesh = next((o for o in t.get_objects() if isinstance(o, unreal.SkeletalMesh)), None)
        if mesh is None:
            raise RuntimeError(f"import raté : {e}")
        lon = 2 * mesh.get_bounds().box_extent.y
        if .7 * attendu < lon < 5 * attendu:          # (de 1,1 à 2 fois cette longueur d'après les FBX : queue et bec dépassent)
            break
        r = lon / attendu
        ech *= .01 if r > 20 else 100. if r < .05 else 1.5 / r
        log("taille fausse", nom, round(lon, 2), "cm pour", round(attendu, 1), ": réimport, échelle", ech)
        sk = mesh.get_editor_property("skeleton").get_path_name().split(".")[0]
        del mesh
        EAL.delete_asset(f"{dos}/{nom}")
        EAL.delete_asset(sk)
        mesh = None
    if mesh is None:
        raise RuntimeError(f"échelle introuvable : {e}")
    if ech != 1.0:
        log("ATTENTION", e, ": échelle d'import", ech, "; les clips sont importés avec la même")
    inv["_echelle"] = ech
    return mesh


def importe_clips(e, inv, mesh):
    EAL, AT = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
    sk = mesh.get_editor_property("skeleton")
    ts = []
    for c in inv["clips"]:
        if EAL.does_asset_exist(f"{AN}/{e}/A_{e}_{c}") and not FORCE:
            continue
        ui = options(sk, True)
        ui.anim_sequence_import_data.set_editor_property("import_uniform_scale", inv.get("_echelle", 1.0))
        ts.append(tache(SRC / e / f"{c}.fbx", f"{AN}/{e}", f"A_{e}_{c}", ui, unreal.FbxFactory()))
    if ts:
        AT.import_asset_tasks(ts)
        for t in ts:
            a = next((o for o in t.get_objects() if isinstance(o, unreal.AnimSequence)), None)
            if a is None:
                log("ÉCHEC clip", t.filename)
                continue
            n = Path(t.filename).stem
            d = a.get_editor_property("sequence_length")
            if abs(d - inv["clips"][n]["duree"]) > .07:
                log("durée inattendue", e, n, round(d, 3), "au lieu de", inv["clips"][n]["duree"])
            EAL.save_loaded_asset(a)
    log(e, ": clips importés", len(ts))


def maitre(nom, genre):
    """M_Animal (poil, relief en option), M_AnimalPlume (double face), M_AnimalMoustache (masqué), M_AnimalCuir (collier, laisse)."""
    EAL, AT, MEL = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialEditingLibrary
    ch = f"{AN}/Materiaux/{nom}"
    if EAL.does_asset_exist(ch):
        if not FORCE:
            return unreal.load_asset(ch)
        EAL.delete_asset(ch)
    m = AT.create_asset(nom, f"{AN}/Materiaux", unreal.Material, unreal.MaterialFactoryNew())
    regle(m, used_with_skeletal_mesh=True, two_sided=genre in ("plume", "moustache"))
    MP = unreal.MaterialProperty

    def n(cls, x, y, **p):
        q = MEL.create_material_expression(m, cls, x, y)
        regle(q, **p)
        return q
    tei = n(unreal.MaterialExpressionVectorParameter, -900, 200, parameter_name="Teinte", default_value=unreal.LinearColor(1, 1, 1, 1))
    rug = n(unreal.MaterialExpressionScalarParameter, -400, 300, parameter_name="Rugosite", default_value=.72)
    MEL.connect_material_property(rug, "", MP.MP_ROUGHNESS)
    spe = n(unreal.MaterialExpressionScalarParameter, -400, 380, parameter_name="Speculaire", default_value=.28)
    MEL.connect_material_property(spe, "", MP.MP_SPECULAR)
    if genre == "cuir":
        MEL.connect_material_property(tei, "", MP.MP_BASE_COLOR)
    else:
        blanc = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
        tex = n(unreal.MaterialExpressionTextureSampleParameter2D, -900, -100, parameter_name="Couleur", texture=blanc)
        mul = n(unreal.MaterialExpressionMultiply, -600, 0)
        MEL.connect_material_expressions(tex, "RGB", mul, "A")
        MEL.connect_material_expressions(tei, "", mul, "B")
        if genre == "moustache":
            m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            m.set_editor_property("opacity_mask_clip_value", .35)
            MEL.connect_material_property(tex, "A", MP.MP_OPACITY_MASK)
            MEL.connect_material_property(tei, "", MP.MP_BASE_COLOR)
        else:
            MEL.connect_material_property(mul, "", MP.MP_BASE_COLOR)
        if genre == "poil":
            plat = unreal.load_asset("/Engine/EngineMaterials/DefaultNormal")
            rel = n(unreal.MaterialExpressionTextureSampleParameter2D, -900, 500, parameter_name="Relief", texture=plat, sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
            MEL.connect_material_property(rel, "RGB", MP.MP_NORMAL)
            # liseré doux des poils à contre-jour : le bord s'éclaircit et perd son reflet
            fr = n(unreal.MaterialExpressionFresnel, -600, 650, exponent=4.0, base_reflect_fraction=0.0)
            k = n(unreal.MaterialExpressionScalarParameter, -600, 780, parameter_name="Duvet", default_value=.35)
            f2 = n(unreal.MaterialExpressionMultiply, -420, 680)
            MEL.connect_material_expressions(fr, "", f2, "A")
            MEL.connect_material_expressions(k, "", f2, "B")
            un = n(unreal.MaterialExpressionAdd, -280, 640, const_a=1.0)
            MEL.connect_material_expressions(f2, "", un, "B")
            fin = n(unreal.MaterialExpressionMultiply, -150, 60)
            MEL.connect_material_expressions(mul, "", fin, "A")
            MEL.connect_material_expressions(un, "", fin, "B")
            MEL.connect_material_property(fin, "", MP.MP_BASE_COLOR)
    MEL.recompile_material(m)
    EAL.save_loaded_asset(m)
    return m


def instance(nom, parent, tex=None, vec=None, sca=None):
    EAL, AT, MEL = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.MaterialEditingLibrary
    ch = f"{AN}/Materiaux/{nom}"
    mi = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else AT.create_asset(nom, f"{AN}/Materiaux", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for k, v in (tex or {}).items():
        MEL.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in (vec or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, k, unreal.LinearColor(*v, 1.0))
    for k, v in (sca or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, k, v)
    EAL.save_loaded_asset(mi)
    return mi


def textures(e, inv):
    EAL, AT = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools()
    fic = sorted({f for r in inv["robes"].values() for f in r.values()} | set(inv["communes"].values()))
    ts = []
    for f in fic:
        nom = Path(f).stem
        if FORCE or not EAL.does_asset_exist(f"{AN}/{e}/{nom}"):
            ts.append(tache(SRC / e / f, f"{AN}/{e}", nom, None, unreal.TextureFactory()))
    if ts:
        AT.import_asset_tasks(ts)
        for t in ts:
            for o in t.get_objects():
                if "relief" in str(o.get_name()):          # glTF : vert vers le haut ; Unreal attend l'inverse
                    regle(o, srgb=False, compression_settings=unreal.TextureCompressionSettings.TC_NORMALMAP, flip_green_channel=True)
                EAL.save_loaded_asset(o)
    return {f: unreal.load_asset(f"{AN}/{e}/{Path(f).stem}") for f in fic}


COLLIERS = {"rouge": (.26, .02, .018), "bleu": (.02, .06, .20), "cuir": (.10, .045, .02), "vert": (.03, .12, .05)}


def etape_assets():
    EAL = unreal.EditorAssetLibrary
    fj = SRC / "animaux.json"
    if not fj.is_file():
        log("pas d'export : rien à importer")
        return
    ms = {g: maitre(n, g) for g, n in (("poil", "M_Animal"), ("plume", "M_AnimalPlume"), ("moustache", "M_AnimalMoustache"), ("cuir", "M_AnimalCuir"))}
    for k, c in COLLIERS.items():
        instance(f"MI_collier_{k}", ms["cuir"], vec={"Teinte": c}, sca={"Rugosite": .5})
    sme = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    for e, inv in lit_json(fj)["especes"].items():
        neuf = FORCE or not EAL.does_asset_exist(f"{AN}/{e}/SK_{e}")
        mesh = importe_maillage(e, inv)
        importe_clips(e, inv, mesh)
        tx = textures(e, inv)
        for r, f in inv["robes"].items():
            t = {"Couleur": tx[f["corps"]]}
            if "relief" in inv["communes"]:
                t["Relief"] = tx[inv["communes"]["relief"]]
            instance(f"MI_{e}_{r}", ms["poil"], t)
            if "plumes" in f:
                instance(f"MI_{e}_plumes_{r}", ms["plume"], {"Couleur": tx[f["plumes"]]})
        if "moustaches" in inv["communes"]:
            for k, c in (("noires", (.03, .028, .026)), ("claires", (.72, .70, .66))):
                instance(f"MI_{e}_moustaches_{k}", ms["moustache"], {"Couleur": tx[inv["communes"]["moustaches"]]}, {"Teinte": c})
        # emplacements par défaut : première robe
        r0 = next(iter(inv["robes"]))
        mats = []
        for sm in mesh.get_editor_property("materials"):
            s = str(sm.get_editor_property("imported_material_slot_name"))
            mi = "collier_rouge" if s.endswith("collier") else f"{e}_moustaches_noires" if s.endswith("moustaches") else f"{e}_plumes_{r0}" if s.endswith("plumes") else f"{e}_{r0}"
            sm.set_editor_property("material_interface", unreal.load_asset(f"{AN}/Materiaux/MI_{mi}"))
            mats.append(sm)
        mesh.set_editor_property("materials", mats)
        if neuf:
            try:
                sme.regenerate_lod(mesh, 4, False, False)
            except Exception as x:
                log("niveaux de détail non créés", e, str(x)[:80])
        EAL.save_loaded_asset(mesh)
        EAL.save_loaded_asset(mesh.get_editor_property("skeleton"))
        log(e, ": prêt")


def etape_placer():
    """Un acteur VCAnimauxActeur, toujours chargé, qui porte les références ; le greffon crée les animaux en jeu, d'après Data/animaux.json."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if "L_VieuxCarre" not in str(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_name()):
        if not les.load_level("/Game/Ville/L_VieuxCarre"):
            raise RuntimeError("niveau introuvable")
    lb = unreal.WorldPartitionBlueprintLibrary
    g = [d.guid for d in lb.get_actor_descs() if str(d.folder_path) == "Animaux"]
    if g:
        lb.load_actors(g)
    for a in eas.get_all_level_actors():
        if str(a.get_folder_path()) == "Animaux":
            eas.destroy_actor(a)
    d = lit_json(DONNEES)
    if d["especes"]:
        cls = unreal.load_class(None, "/Script/VCAnimaux.VCAnimauxActeur")
        if cls is None:
            raise RuntimeError("greffon VCAnimaux non compilé")
        a = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
        a.set_actor_label("Animaux")
        a.set_folder_path("Animaux")
        regle(a, is_spatially_loaded=False)
        mail, clips, mats = {}, {}, {}
        for e, q in d["especes"].items():
            mail[e] = unreal.load_asset(f"{AN}/{e}/SK_{e}")
            for c in q["clips"]:
                clips[f"{e}/{c}"] = unreal.load_asset(f"{AN}/{e}/A_{e}_{c}")
        for ch in unreal.EditorAssetLibrary.list_assets(f"{AN}/Materiaux", recursive=False):
            n = ch.split(".")[-1]
            if n.startswith("MI_"):
                mats[n[3:]] = unreal.load_asset(ch.split(".")[0])
        manque = [k for t in (mail, clips, mats) for k, v in t.items() if v is None]
        if manque:
            log("ressources manquantes :", manque)
        a.set_editor_property("maillages", {k: v for k, v in mail.items() if v})
        a.set_editor_property("clips", {k: v for k, v in clips.items() if v})
        a.set_editor_property("materiaux", {k: v for k, v in mats.items() if v})
        log("acteur Animaux :", len(mail), "espèces,", len(clips), "clips,", len(mats), "matériaux")
    les.save_current_level()
    unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)


def main():
    log("étapes :", SOUS)
    if "donnees" in SOUS:
        donnees()
    if "assets" in SOUS:
        etape_assets()
    if "placer" in SOUS:
        etape_placer()
    log("terminé")


if __name__ == "__main__":
    if unreal is not None:
        main()
    elif "--donnees" in sys.argv:
        opt = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
        donnees(opt("--sortie", DONNEES), opt("--carte"))
    else:
        print(__doc__)
