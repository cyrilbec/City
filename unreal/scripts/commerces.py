"""Intérieurs des commerces et des appartements : import des maillages et données du greffon VCCommerces. Rejouable ; ne touche pas au niveau.
    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/commerces.py -nullrhi -unattended
Entrée : out/<ville>/unreal/commerces/ (tools/commerces_blender.py). Sortie : `/Game/Ville/Commerces/SM_*` et `Data/commerces.json`.
VC_BUDGET=500 : s'arrête après 500 s d'import, à relancer jusqu'au bout ; les salles déjà là fonctionnent.
Seuls les maillages dont l'empreinte a changé sont réimportés. Voir docs/UNREAL.md, « Commerces et appartements »."""
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import unreal

PROJET = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
RACINE = PROJET.parent.parent
sys.path.insert(0, str(RACINE / "unreal" / "scripts"))
import interieur as INT
import interieur_mat as IM
import portes as PO

EXPORT = Path(os.environ.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal") / "commerces"
DOSSIER = "/Game/Ville/Commerces"
EAL = unreal.EditorAssetLibrary
# exposition (compensation, jour et nuit), balance des blancs, facteur des lampes (candelas = 100 x force x facteur)
AMBIANCE = {"bar": (9.9, 9.6, 3650, .2), "patisserie": (10.0, 9.7, 3350, .14), "chapelier": (10.0, 9.7, 3500, .17), "galerie": (10.0, 9.7, 3900, .2),
            "disquaire": (10.0, 9.7, 3300, .19), "fleuriste": (10.0, 9.7, 3600, .2), "appartement": (9.9, 9.6, 3000, .14),
            "librairie": (10.0, 9.7, 3300, .19), "curiosites": (9.9, 9.6, 3500, .3), "antiquaire": (10.0, 9.7, 3250, .19)}
VENDEURS = {"bar": ("M", "Male_Adult_14", "vtablier"), "patisserie": ("F", "Female_Adult_01", "vtablier"), "chapelier": ("F", "Business_Female_01", "v0"),
            "galerie": ("M", "Business_Male_02", "v0"), "disquaire": ("M", "Male_Adult_05", "v1"), "fleuriste": ("F", "Female_Adult_07", "v0"),
            "librairie": ("M", "Business_Male_02", "v0"), "curiosites": ("F", "Female_Adult_07", "v0"), "antiquaire": ("F", "Business_Female_01", "v0")}
RUES = ("Bourbon St", "Royal St", "Chartres St", "Decatur St")
GESTES = {"bar": "essuie_comptoir", "patisserie": "range_comptoir", "antiquaire": "gestic_thoughtful_01"}                      # ailleurs : l'un ou l'autre ; tools/pose_vie.py
AUTRES = (("M", "Male_Adult_14", "vtablier"), ("F", "Female_Adult_01", "vtablier"), ("F", "Business_Female_01", "v0"), ("M", "Business_Male_02", "v0"), ("M", "Male_Adult_05", "v1"), ("F", "Female_Adult_07", "v0"))      # d'une boutique à l'autre, pas toujours la même personne


def log(*a):
    unreal.log("[commerces] " + " ".join(map(str, a)))
    print("[commerces]", *a, flush=True)


def maillages(man):
    corr = INT.lit_json(PROJET / "Data" / "correspondance_materiaux.json")
    par_slot = {}
    for f in corr.values():
        par_slot[f["slot"]] = par_slot[INT.norm(f["slot"])] = f["asset"]
    EAL.make_directory(DOSSIER)
    par_slot.update(IM.prepare(man, EXPORT))                                                  # matières d'intérieur, et vitres à traces
    n = echecs = reste = 0
    t0, budget = time.time(), float(os.environ.get("VC_BUDGET") or 1e9)
    rang = {f"salle_{s['id']}": 1 if s["rue"] in RUES else 2 for s in man["salles"]}          # meubles et vantaux d'abord, puis les rues les plus parcourues
    rang.update({f"salle_{i}": .5 for i in os.environ.get("VC_PREMIERS", "").split(",")})        # salles à regarder tout de suite
    for nom, info in sorted(man["maillages"].items(), key=lambda x: rang.get(x[0], 0)):
        if time.time() - t0 > budget:
            reste += 1
            continue
        chemin = f"{DOSSIER}/SM_{nom}"
        fp = info["empreinte"] + info["collision"] + ("m1" if nom.startswith(("salle_", "vantail_")) else "m2")          # m1 : vitres à traces ; m2 : meubles nets dès l'arrivée
        if EAL.does_asset_exist(chemin):
            if EAL.get_metadata_tag(unreal.load_asset(chemin), "vc_empreinte") == fp and os.environ.get("VC_FORCE") != "1":
                continue
            INT.import_fbx_propre(chemin)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = str(EXPORT / f"{nom}.fbx"), DOSSIER, "SM_" + nom
        t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
        t.factory, t.options = unreal.FbxFactory(), INT.options_fbx()
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        mesh = unreal.load_asset(chemin)
        if not isinstance(mesh, unreal.StaticMesh):
            log("ÉCHEC d'import :", nom)
            echecs += 1
            continue
        ns = mesh.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", not {"shopglass", "i_vitre"} & set(info["materiaux"]))
        ns.set_editor_property("position_precision", 6)
        if not nom.startswith(("salle_", "vantail_")):                                          # sans cela, bouteilles et tabourets restent grossiers plusieurs secondes
            ns.set_editor_property("target_minimum_residency_in_kb", 256)
        mesh.set_editor_property("nanite_settings", ns)
        if info["collision"] == "boite":
            PO.boite(mesh)
        elif info["collision"] == "complexe":
            mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        manque = []
        mats = list(mesh.get_editor_property("static_materials"))
        for i, st in enumerate(mats):
            slot = str(st.material_slot_name)
            a = par_slot.get(slot) or par_slot.get(INT.norm(slot))
            mi = unreal.load_asset(a) if a else None
            if mi:
                st.set_editor_property("material_interface", mi)
                mats[i] = st
            else:
                manque.append(slot)
        mesh.set_editor_property("static_materials", mats)                                   # d'un coup : set_material refait le champ de distance à chaque matière (une dizaine de fois par salle)
        if manque:
            log("sans matériau :", nom, manque)
        EAL.set_metadata_tag(mesh, "vc_empreinte", fp)
        EAL.save_loaded_asset(mesh)
        n += 1
    if not reste and len(man["salles"]) > 1000:                                               # maillages d'une version précédente
        for a in EAL.list_assets(DOSSIER, recursive=False):
            if a.split("/")[-1].startswith("SM_") and a.split("/")[-1].split(".")[0][3:] not in man["maillages"]:
                EAL.delete_asset(a)
    log(reste, "maillages remis à la prochaine fois ;", n, "maillages importés,", len(man["maillages"]) - n - echecs - reste, "à jour,", echecs, "échecs")


def prechauffe():
    """VC_PRECHAUFFE=1 : calcule d'avance ce que l'éditeur calculerait à la première approche de chaque salle (champ de distance, cartes de Lumen), gardé dans son cache ; sans effet sur un paquet."""
    t0, budget, n = time.time(), float(os.environ.get("VC_BUDGET") or 1e9), 0
    L = sorted(a for a in EAL.list_assets(DOSSIER, recursive=False) if "/SM_" in a)
    prem = {f"SM_salle_{i}" for i in os.environ.get("VC_PREMIERS", "").split(",")}               # salles à préparer avant les autres
    L.sort(key=lambda a: (a.split(".")[-1] not in prem, a))
    debut = int(os.environ.get("VC_DEBUT") or 0)
    journal = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_log_dir())) / "VieuxCarre.log"
    faits = lambda: journal.read_bytes().count(b" build in ")                                 # « Finished distance field build in », « Finished mesh card build in »
    for i in range(debut, len(L), 45):
        lot = [unreal.load_asset(a) for a in L[i:i + 45]]                                   # calculs lancés en tâches de fond ; aucune attente possible depuis Python : on suit le journal
        for m in lot:
            m.get_num_lods(), m.get_num_triangles(0)                                         # termine la construction du maillage, ce qui lance les deux calculs
        vu, calme = faits(), time.time()
        while time.time() - calme < 20:
            time.sleep(2)
            if faits() != vu:
                vu, calme = faits(), time.time()
        n += len(lot)
        log("préchauffage", debut + n, "/", len(L), round(time.time() - t0), "s")
        if time.time() - t0 > budget:
            break
    log("préchauffé jusqu'à", debut + n, "sur", len(L))


def profil(nom):
    return f"{IM.TEXI}/IES_{nom}.IES_{nom}"


# répartition de la lumière, part de l'intensité par angle (0 : vers le bas, 180 : vers le plafond) : les plafonds ne brûlent plus au-dessus des lampes
PROFILS = {"abat": ((0, 1.), (45, .95), (62, .7), (78, .42), (95, .3), (130, .16), (180, .1)), "lustre": ((0, .75), (40, .95), (75, 1.), (100, .85), (125, .42), (150, .2), (180, .14)),
           "plafonnier": ((0, 1.), (50, .95), (72, .65), (86, .3), (95, .12), (180, .05)), "pied": ((0, 1.), (32, .95), (50, .5), (80, .34), (115, .34), (140, .55), (158, .62), (180, .6))}


def profils():
    """Écrit et importe les quatre profils photométriques (.ies fabriqués ici, rien de téléchargé)."""
    d = PROJET / "Intermediate" / "VC_tex"
    d.mkdir(parents=True, exist_ok=True)
    for nom, P in PROFILS.items():
        angles = list(range(0, 181, 5))
        def val(a):
            for (a0, v0), (a1, v1) in zip(P, P[1:]):
                if a <= a1:
                    return v0 + (v1 - v0) * (a - a0) / (a1 - a0)
            return P[-1][1]
        f, chemin = d / f"IES_{nom}.ies", f"{IM.TEXI}/IES_{nom}"
        texte = ("IESNA:LM-63-2002\n[TEST] VC\n[MANUFAC] CityGame\nTILT=NONE\n" + f"1 1000 1 {len(angles)} 1 1 2 0 0 0\n1 1 100\n" + " ".join(map(str, angles)) + "\n0\n"
                 + " ".join(f"{1000 * val(a):.1f}" for a in angles) + "\n")
        if f.exists() and f.read_text() == texte and EAL.does_asset_exist(chemin):
            continue
        f.write_text(texte)
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = str(f), IM.TEXI, f"IES_{nom}"
        t.automated, t.save, t.replace_existing = True, True, True
        unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
        log("profil", nom, type(unreal.load_asset(chemin)).__name__)


def lampes(s, facteur):
    """[x, y, z, candelas, kelvins, rayon, profil, rayon de la source] : la répartition de la lumière suit ce qui est pendu ou posé là (abat-jour, lustre, plafonnier, lampe à pied)."""
    L = []
    for x, y, z, force, k, rayon in s["lampes"]:
        nom = min(s["objets"], key=lambda o: math.hypot(o[1] - x, o[2] - y) + (0 if ("lamp" in o[0] or "lustre" in o[0] or "plafonnier" in o[0] or "ventil" in o[0] or "chevet" in o[0]) else 50))[0]
        p, src = ("pied", 7) if z < 1.95 else ("lustre", 16) if "lustre" in nom or "ventil" in nom else ("abat", 8) if "com_lampe" in nom else ("plafonnier", 10)
        if p == "pied":
            force *= .5                                                                       # à trente centimètres d'un mur : il ne brûle plus
        if p == "lustre":
            z -= .22                                                                          # sous les bras du lustre, qui ne se projettent plus en croix sur les murs
        L.append([round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1), round(100 * force * facteur, 1), k, 100 * rayon, profil(p), src])
    return L


class Gens:
    """Tirage des personnes d'une salle parmi les passants du projet, sans doublon dans la même salle."""

    def __init__(self):
        self.p = [p for p in INT.lit_json(RACINE / "out" / "vieux_carre" / "passants" / "passants.json")["personnages"]
                  if EAL.does_asset_exist(self.maillage(p)) and (p["personnage"].startswith(("Male_Adult", "Female_Adult", "Business"))) and p["personnage"] not in ("Female_Adult_06", "Male_Adult_15", "Male_Adult_21")]      # drap, grand sac ou tenue de voyage : pas au comptoir d'un bar
        f = PROJET / "Data" / "clips_vie.json"
        self.clips = INT.lit_json(f) if f.exists() else {}
        self.la = {}

    @staticmethod
    def maillage(p):
        return f"/Game/Passants/Personnages/{p['personnage']}/SKM_{p['personnage']}_v{p['variante']}"

    def clip(self, sexe, nom):
        a = f"/Game/Passants/Animations/{sexe}/A_{sexe}_{nom}"
        if a not in self.la:
            self.la[a] = EAL.does_asset_exist(a)
        return a if self.la[a] else None

    def fiche(self, maillage, sexe, clip, x, y, z, rot, graine, teint=(1, 1, 1), echelle=1., assis=False):
        a = self.clip(sexe, clip) or self.clip(sexe, "sit_table_idle_neutral_01" if assis else "attente")
        if not a or not EAL.does_asset_exist(maillage):
            log("personne absente :", maillage, clip)
            return None
        f = {"maillage": f"{maillage}.{maillage.split('/')[-1]}", "anim": f"{a}.{a.split('/')[-1]}", "pose": [round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1), round(90 - rot, 1)],
             "teint": teint, "echelle": echelle, "assis": assis, "debut": round(graine % 997 / 997, 3)}
        o = self.clips.get(clip, {})
        if o.get("objet") and a.endswith(clip) and EAL.does_asset_exist(f"/Game/Passants/Vie/SM_{o['objet']}"):
            f["objet"] = {"maillage": f"/Game/Passants/Vie/SM_{o['objet']}.SM_{o['objet']}", "decalage": o.get("decalage_" + sexe, o["decalage"]), "rotation": o["rotation"]}
        return f

    def salle(self, s):
        r, res, pris = random.Random(s["id"] * 7 + 3), [], set()
        if s.get("vendeur") and s["genre"] in VENDEURS:
            sexe, qui, v = VENDEURS[s["genre"]] if s["id"] % 2 or s["genre"] in ("bar", "patisserie") else AUTRES[2 + s["id"] // 2 % 4]
            geste = GESTES.get(s["genre"]) or ("range_comptoir", "essuie_comptoir", "range_comptoir")[s["id"] % 3]
            teint = next((p["teint"] for p in self.p if p["personnage"] == qui), (1, 1, 1))
            res.append(self.fiche(f"/Game/Passants/Personnages/{qui}/SKM_{qui}_{v}", sexe, geste, *s["vendeur"], s["id"] * 131, teint))
            pris.add(qui)
        for g in s.get("gens", []):
            for _ in range(20):
                p = r.choice(self.p)
                if p["personnage"] not in pris:
                    break
            pris.add(p["personnage"])
            res.append(self.fiche(self.maillage(p), p["sexe"], g["clips"][g["rnd"] % len(g["clips"])], g["x"], g["y"], g["z"], g["rot"], g["rnd"], p["teint"], p["echelle"], g["genre"] == "assis"))
        return [f for f in res if f]


def donnees(man):
    gens = Gens()
    modules = {}
    def chemin(nom):
        if nom not in modules:
            for d in (DOSSIER, "/Game/Ville/Modules"):
                if EAL.does_asset_exist(f"{d}/SM_{nom}"):
                    modules[nom] = f"{d}/SM_{nom}.SM_{nom}"
                    break
            else:
                raise RuntimeError("maillage absent : " + nom)
        return modules[nom]
    salles, vantaux = [], []
    for s in man["salles"]:
        o, th = s["origine"], math.radians(s["angle"])
        monde = lambda x, y, z: [round(100 * (o[0] + x * math.cos(th) - y * math.sin(th)), 2), round(-100 * (o[1] + x * math.sin(th) + y * math.cos(th)), 2), round(100 * (o[2] + z), 2)]
        lacet = -s["angle"]
        if not EAL.does_asset_exist(f"{DOSSIER}/SM_salle_{s['id']}"):                          # import en plusieurs fois (VC_BUDGET, en secondes)
            continue
        ex = AMBIANCE[s["genre"]]
        coins = [monde(x, y, 0) for x in (0, s["largeur"]) for y in (.15, s["profondeur"])]
        S = {"id": s["id"], "genre": s["genre"], "rue": s["rue"], "origine": monde(0, 0, 0), "lacet": round(lacet, 4), "porte": monde(s["porte"][0], 0, 0),
             "taille": [round(100 * s["largeur"], 1), round(100 * s["profondeur"], 1), round(100 * s["hauteur"], 1)], "coque": chemin(f"salle_{s['id']}"),
             "boite": [min(c[0] for c in coins), min(c[1] for c in coins), coins[0][2] - 20, max(c[0] for c in coins), max(c[1] for c in coins), coins[0][2] + 100 * s["hauteur"]],
             "expo": ex[:2], "blancs": ex[2], "objets": [], "lampes": [], "vantaux": [], "remplace": [monde(x[1], x[2] if len(x) > 2 else 0, 0)[:2] for x in s["remplace"]]}
        par = {}
        for nom, x, y, z, rot, ech in s["objets"]:
            par.setdefault(nom, []).append([round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1), -rot, ech])
        for nom, L in par.items():
            S["objets"].append({"maillage": chemin(nom), "teinte": man["teintes"].get(nom), "solide": man["maillages"].get(nom, {}).get("collision") == "boite", "copies": L})
        S["lampes"] = lampes(s, ex[3])
        S["gens"] = gens.salle(s)
        S["sieges"] = [[round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1), round(90 - rot, 1), round(100 * h, 1)] for x, y, z, rot, h, _ in s.get("sieges", [])]
        S["interrupteurs"] = [{"maillage": chemin(n), "pos": [round(100 * x, 1), round(-100 * y, 1), round(100 * z, 1)], "lampes": k} for n, x, y, z, k in s.get("interrupteurs", [])]
        for w in s["vantaux"]:
            ferme = lacet + (0 if w["sens"] > 0 else 180)
            S["vantaux"].append({"nom": w["nom"], "maillage": chemin(w.get("maillage", w["nom"]))})
            vantaux.append({"nom": w["nom"], "acteur": w["nom"], "batiment": s["genre"], "charniere": monde(*w["gond"]), "lacet_ferme": ferme, "lacet_ouvert": ferme - 88 * w["sens"],
                            "ouverte": any("ouverte" in x[0] for x in s["remplace"] if len(x) < 3 and abs(x[1] - s["porte"][0]) < .05), "largeur": round(100 * w["largeur"], 1),
                            "hauteur": round(100 * w["hauteur"], 1), "epaisseur": 4.5, "poignee": PO.cm_local(w["poignee"]), "poignee_int": PO.cm_local(w["poignee_int"])})
        salles.append(S)
    f = PROJET / "Data" / "commerces.json"
    f.write_text(json.dumps({"unites": "cm, degrés, repère Unreal ; objets, lampes, gens et sièges dans le repère de la salle", "salles": salles}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # à part, pour les greffons qui n'ont besoin que des portes (VCInteractions) ou des volumes (VCMeteo)
    (PROJET / "Data" / "commerces_portes.json").write_text(json.dumps({"salles": [{"boite": S["boite"]} for S in salles], "vantaux": vantaux}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(len(salles), "salles,", len(vantaux), "vantaux :", f)


def lit_manifeste():
    """Manifeste unique, ou parts écrites par plusieurs processus de commerces_blender.py (--part=k/n)."""
    parts = sorted(EXPORT.glob("manifest_*.json"))
    if not parts:
        return INT.lit_json(EXPORT / "manifest.json")
    man = INT.lit_json(parts[0])
    for f in parts[1:]:
        m = INT.lit_json(f)
        man["maillages"].update(m["maillages"])
        man["teintes"].update(m["teintes"])
        man.setdefault("textures", {}).update(m.get("textures", {}))
        man["salles"] += m["salles"]
    man["salles"].sort(key=lambda s: s["id"])
    return man


man = lit_manifeste()
if os.environ.get("VC_PRECHAUFFE") == "1":
    prechauffe()
else:
    maillages(man)
    profils()
    donnees(man)
log("terminé")
