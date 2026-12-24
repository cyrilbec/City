"""État de l'import Unreal et plan incrémental : ne refaire que ce qui a changé (docs/UNREAL.md, « Règle : ne refaire que ce qui a changé »).

Fichier d'état : unreal/VieuxCarre/Data/etat_import.json = ce qui est réellement dans le projet Unreal :
    maillages  {Modules|Meshes: {nom sûr: empreinte du FBX importé}}
    cases      {"<module sûr>|<i>|<j>": empreinte des copies de cette case de 128 m}   (les acteurs M_<module>__<i>_<j> du niveau)
    uniques    [noms sûrs des acteurs U_<maillage> du niveau]
    materiaux  empreinte des matériaux (description Blender + materiaux_ue.py + textures cuites)
    etapes     {lumiere, lampes, graphisme, deplacement, foule, oiseaux, tissus, collisions, fontaine, interieur, interieur_nap, portes : empreinte de leurs entrées}
    hlod_a_refaire   vrai tant que les HLOD ne sont pas reconstruites depuis le dernier changement du niveau

Commandes (python tools/etat_unreal.py ...) :
    plan [--export DIR] [--ecrire FICHIER]   compare l'export (manifest.json, instances.bin) à l'état et dit ce qui serait refait
    init [--export DIR] [--reference DIR --candidats DIR...]   enregistre l'état actuel du projet comme référence, SANS rien réimporter
    etat                                      résumé de l'état
    verifier [--ecrire F]                     écrit un plan de vérification : lancer l'importeur avec VC_PLAN=F, il écrit verification_niveau.json
    hlod-fait                                 les HLOD viennent d'être reconstruites
    marquer ETAPE                             une étape (interieur, interieur_nap, portes, foule, oiseaux, tissus, collisions, fontaine, lumiere, lampes, graphisme, deplacement) vient d'être refaite à la main : l'enregistre comme à jour
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
PROJET = ROOT / "unreal" / "VieuxCarre"
ETAT = PROJET / "Data" / "etat_import.json"
CONTENU = PROJET / "Content"
EXPORT = ROOT / "out" / "vieux_carre" / "unreal"
SCRIPTS = ROOT / "unreal" / "scripts"
FIGE = re.compile(r"^(marche|debout|assis)_\d+_\d+$")        # figurants figés : jamais posés dans le niveau (remplacés par la foule)
PIGEON_SOL = re.compile(r"^pigeon\d+$")                      # pigeons au sol : posés puis remplacés par des BP_Pigeon (étape oiseaux)
OISEAU = re.compile(r"^(pigeon\d+|vol\d+|mouette\d+)$")      # modules dont dépend l'étape oiseaux
LAMPES = ("street_lantern", "gas_lamp")                      # modules qui donnent des lampes de nuit (ciel.cree_lampes)
RAYON_LAMPES = 99999.0                                         # toute la ville (ciel.lampes_niveau, VC_RAYON_LAMPES)
ETAPES_ORDRE = ["materiaux", "meshes", "balade", "niveau", "graphisme", "deplacement", "lumiere", "lampes", "gestes", "foule", "oiseaux", "animaux", "tissus", "ambiance", "collisions", "fontaine", "interieur", "interieur_nap", "portes", "sons"]


# ------------------------------------------------------------------ outils

def lit_json(p, defaut=None):
    p = Path(p)
    if not p.exists():
        return defaut
    return json.loads(p.read_text(encoding="utf-8"))


def ecrit_json(p, d, indent=None):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=indent, sort_keys=True), encoding="utf-8")
    os.replace(tmp, p)


def h_octets(*morceaux):
    h = hashlib.blake2b(digest_size=12)
    for m in morceaux:
        h.update(m if isinstance(m, bytes) else str(m).encode("utf-8"))
        h.update(b"|")
    return h.hexdigest()


def h_fichiers(*chemins):
    h = hashlib.blake2b(digest_size=12)
    for c in chemins:
        c = Path(c)
        h.update(c.name.encode())
        h.update(c.read_bytes() if c.exists() else b"absent")
    return h.hexdigest()


def etat_vide():
    return {"version": 1, "maillages": {"Modules": {}, "Meshes": {}}, "cases": {}, "uniques": [], "materiaux": None,
            "etapes": {}, "hlod_a_refaire": False}


def charge_etat():
    e = lit_json(ETAT)
    return e if e and e.get("version") == 1 else etat_vide()


def lit_instances(chemin):
    """-> {nom Blender du module: tableau (n, 16) float32}."""
    with open(chemin, "rb") as f:
        if f.read(8) != b"CFINST01":
            raise RuntimeError("instances.bin : mauvais en-tête")
        (n,) = struct.unpack("<I", f.read(4))
        tete = json.loads(f.read(n).decode("utf-8"))
        d0 = f.tell()
        res = {}
        for m in tete["modules"]:
            f.seek(d0 + m["decalage_octets"])
            res[m["nom"]] = np.frombuffer(f.read(m["nombre"] * 64), dtype="<f4").reshape(-1, 16)
    return res


# version de pose des copies du décor lointain (`loin_*`, voir STATIQUE_HLOD de importer.py) : ajoutée à l'empreinte de leurs cases, donc changer la valeur
# fait recréer ces cases-là seulement (v1, 20/12 : copies en mobilité statique pour entrer dans les HLOD ; v2 et v3 : sans HLOD dans le coin sud-est, voir HLOD_SANS_LOIN)
SALE_POSE = b"|pose:statique-hlod-v3"


def hash_cases(man, inst):
    """-> ({clé "<sûr>|i|j": empreinte}, {clé: nombre de copies}, {clé: nom Blender}) pour les modules posés dans le niveau,
    et {clé: empreinte} pour les modules de l'étape oiseaux. La case est celle de l'importeur : floor(x / cellule_m), floor(y / cellule_m)."""
    case = float(man.get("cellule_m", 128.0))
    cases, nombres, noms, oiseaux = {}, {}, {}, {}
    for nom, a in inst.items():
        info = man["modules"].get(nom)
        if info is None or not len(a):
            continue
        ci = np.floor(a[:, 0] / case).astype(np.int64)
        cj = np.floor(a[:, 1] / case).astype(np.int64)
        ordre = np.lexsort((cj, ci))                      # stable : l'ordre des copies dans une case reste celui de l'export
        si, sj = ci[ordre], cj[ordre]
        coupures = np.nonzero((np.diff(si) != 0) | (np.diff(sj) != 0))[0] + 1
        for g in np.split(ordre, coupures):
            cle = f"{info['safe']}|{int(ci[g[0]])}|{int(cj[g[0]])}"
            e = h_octets(a[g].tobytes() + (SALE_POSE if nom.startswith("loin_") else b""))
            if FIGE.match(nom):
                continue
            if PIGEON_SOL.match(nom):
                oiseaux[cle] = e
                continue
            if OISEAU.match(nom):
                oiseaux[cle] = e
            cases[cle] = e
            nombres[cle] = int(len(g))
            noms[cle] = nom
    return cases, nombres, noms, oiseaux


def empreinte_materiaux(man):
    """Description des matériaux (export), scripts qui les écrivent, textures cuites : un changement refait l'étape materiaux."""
    base = man.get("empreinte_materiaux") or h_octets(json.dumps({k: {a: b for a, b in v.items() if a != "utilise_par"}
                                                                   for k, v in man["materiaux"].items()}, sort_keys=True, default=str))
    tex = []
    for p in sorted((EXPORT / "textures").rglob("*")) if (EXPORT / "textures").exists() else []:
        if p.is_file():
            tex.append((p.relative_to(EXPORT).as_posix(), p.stat().st_size))
    return h_octets(base, h_fichiers(SCRIPTS / "materiaux_ue.py", SCRIPTS / "graphe_mat.py", SCRIPTS / "vent_vegetal.py", SCRIPTS / "meteo.py"), tex)


def empreintes_etapes(export, man, inst, oiseaux, cams):
    """Empreinte des entrées de chaque étape qui n'est pas pilotée par une case ou un maillage."""
    ville = export.parent
    res = {}
    lamp = []
    for ref in ("nuit", "square"):
        c = (cams.get(ref) or {}).get("lieu_m")
        if not c:
            continue
        for mod in LAMPES:
            a = inst.get(mod)
            if a is not None and len(a):
                k = (a[:, 0] - c[0]) ** 2 + (a[:, 1] - c[1]) ** 2 <= RAYON_LAMPES ** 2
                lamp.append((ref, mod, h_octets(a[k].tobytes())))
    res["lumiere"] = h_octets(h_fichiers(SCRIPTS / "ciel.py", export / "cameras.json"))        # ciel, soleil, post-traitement, ombres (étape lourde)
    res["lampes"] = h_octets(h_fichiers(export / "cameras.json", SCRIPTS / "projecteurs.py"), lamp)                          # lampes de nuit seules (lanternes et gaz à moins de 180 m des vues)
    res["deplacement"] = h_octets(h_fichiers(SCRIPTS / "deplacement.py"))                          # allures, inertie, caméra et animation du promeneur (Blueprints écrits par script)
    # étapes hors plan incrémental (session avec fenêtre ou connexion Epic, lancées à la main puis `marquer`) : motion matching du promeneur, héros MetaHuman
    res["mouvement"] = h_octets(h_fichiers(SCRIPTS / "mouvement.py"))
    res["heros"] = h_octets(h_fichiers(SCRIPTS / "heros.py"))
    res["graphisme"] = h_octets(h_fichiers(SCRIPTS / "graphisme.py"))                              # touches, lampes et volume de nuit (Blueprints écrits par script)
    # (M4) foule.py vérifie et corrige les trajets contre les objets solides (obstacles.py) : copies des modules solides et bâtiments de city.json
    # (lot 3 du quartier vivant) metiers.py (lieux et trajets des serveurs, livreurs, balayeurs, appelé par foule.py) en fait partie
    sys.path.insert(0, str(SCRIPTS))
    import obstacles
    famille, avec = obstacles._famille_collisions()
    solides = sorted(n for n in inst if famille(n) or avec.match(n))
    pas = ville / "passants"
    res["gestes"] = h_octets(h_fichiers(SCRIPTS / "gestes_vie.py", pas / "clips_vie.json", *sorted((pas / "Accessoires" / "Vie").glob("*.fbx"))))      # clips et objets tenus (tools/pose_vie.py, objets_tenus.py)
    res["foule"] = h_octets(res["gestes"], h_fichiers(SCRIPTS / "foule.py", SCRIPTS / "mule.py", SCRIPTS / "obstacles.py", SCRIPTS / "metiers.py", SCRIPTS / "scenes.py", SCRIPTS / "trafic.py", SCRIPTS.parent / "VieuxCarre" / "Data" / "clips_vie.json", SCRIPTS.parent / "VieuxCarre" / "Data" / "musiciens.json", ville / "vie.json", ville / "passants" / "passants.json", ville / "city.json"),
                            [(n, h_octets(np.ascontiguousarray(inst[n][:, :9]).tobytes())) for n in solides])
    res["oiseaux"] = h_octets(h_fichiers(SCRIPTS / "oiseaux.py"), sorted(oiseaux.items()))
    res["animaux"] = h_octets(h_fichiers(SCRIPTS / "animaux.py", SCRIPTS / "obstacles.py", ville / "animaux" / "animaux.json", ville / "vie.json", ville / "city.json", export / "instances.bin"))      # chiens, chats, pigeons proches, mouettes (VCAnimaux)
    res["tissus"] = h_octets(h_fichiers(SCRIPTS / "tissus.py", export / "textures" / "abri" / "abri_vent.png"))                                  # drapeaux, stores, parasols... au vent (matériau M_Tissu, rattachement aux maillages)
    res["ambiance"] = h_octets(h_fichiers(SCRIPTS / "ambiance.py", SCRIPTS / "ambiance_blender.py", export / "instances.bin", export.parent / "city.json"))      # petites choses animées (VCAmbiance)
    res["sons"] = h_octets(h_fichiers(SCRIPTS / "sons.py", ville / "sons.json", *(SCRIPTS.parent.parent / "tools" / f"{x}.py" for x in ("synthese_sons", "son_modeles", "son_objets", "son_musique"))))
    res["collisions"] = h_octets(h_fichiers(SCRIPTS / "collisions.py"), res["foule"])          # collisions des modules solides et des Blueprints de la foule (refaites quand la foule l'est)
    res["fontaine"] = h_octets(h_fichiers(SCRIPTS / "fontaine.py", SCRIPTS / "fontaine_blender.py"))      # eau de la fontaine du square Jackson (matériaux, chutes, gouttes)
    inte = ville / "unreal_interieur"
    fbx = [(p.name, p.stat().st_size) for p in sorted((inte / "meshes").glob("*.fbx"))] if (inte / "meshes").exists() else []
    res["interieur"] = h_octets(h_fichiers(SCRIPTS / "interieur.py", SCRIPTS / "vitraux.py", inte / "manifest.json"), fbx)
    nap = ville / "unreal_interieur_napoleon"                                                      # intérieur du Napoléon (export --interieur-napoleon-seul)
    fbx_nap = [(p.name, p.stat().st_size) for p in sorted((nap / "meshes").glob("*.fbx"))] if (nap / "meshes").exists() else []
    png_nap = [(p.name, p.stat().st_size) for p in sorted((nap / "textures").glob("*.png"))] if (nap / "textures").exists() else []
    res["interieur_nap"] = h_octets(h_fichiers(SCRIPTS / "interieur_nap.py", nap / "manifest.json"), fbx_nap, png_nap)
    # vantaux ouvrables (blender/portes.py, exportés avec la ville dans portes/) : maillages par empreinte, acteurs mobiles, Data/portes.json
    res["portes"] = h_octets(h_fichiers(SCRIPTS / "portes.py", export / "portes" / "manifest.json"))
    return res


# ------------------------------------------------------------------ plan

def asset_existe(dossier, safe):
    return (CONTENU / "Ville" / dossier / f"SM_{safe}.uasset").exists()


def plan(export=None, forcer=False, complet=False):
    """Compare l'export à l'état et rend le plan de l'import (ce que l'importeur doit faire, et seulement cela)."""
    export = Path(export or EXPORT)
    man = lit_json(export / "manifest.json")
    if not man:
        raise SystemExit("manifest.json absent : lancer l'export Blender d'abord.")
    etat = charge_etat()
    cams = lit_json(export / "cameras.json", {})
    inst = lit_instances(export / "instances.bin")
    cases, nombres, noms, oiseaux = hash_cases(man, inst)
    p = {"export": str(export), "complet": False, "raisons": {}, "etapes": [], "meshes": {"importer": [], "supprimer": []},
         "cases": {"modifiees": [], "ajoutees": [], "supprimees": [], "cible": cases, "nombres": nombres},
         "uniques": {"ajouter": [], "supprimer": [], "cible": []}, "cibles": {"etapes": {}}, "stats": {}}
    p["sans_empreinte"] = [k for g in ("modules", "meshes") for k, v in man[g].items() if not v.get("empreinte")]     # FBX périmés : l'export les réécrit
    # --- maillages
    for dossier, groupe in (("Modules", man["modules"]), ("Meshes", man["meshes"])):
        deja = etat["maillages"].get(dossier, {})
        for nom, info in groupe.items():
            s = info["safe"]
            if forcer or not info.get("empreinte") or deja.get(s) != info["empreinte"] or not asset_existe(dossier, s):
                p["meshes"]["importer"].append([dossier, nom, s, info.get("empreinte") or "?"])
        vivants = {i["safe"] for i in groupe.values()}
        for s in deja:
            if s not in vivants:
                p["meshes"]["supprimer"].append([dossier, s])
    # --- matériaux
    p["cibles"]["materiaux"] = empreinte_materiaux(man)
    if p["cibles"]["materiaux"] != etat.get("materiaux"):
        p["etapes"].append("materiaux")
        p["raisons"]["materiaux"] = "description Blender, scripts ou textures cuites changés" if etat.get("materiaux") else "jamais enregistrés"
    if p["meshes"]["importer"] or p["meshes"]["supprimer"]:
        p["etapes"].append("meshes")
        p["raisons"]["meshes"] = f"{len(p['meshes']['importer'])} à importer, {len(p['meshes']['supprimer'])} à supprimer"
    # --- niveau
    vieilles = etat.get("cases") or {}
    niveau_ok = (CONTENU / "Ville" / "L_VieuxCarre.umap").exists() and bool(vieilles)
    p["complet"] = bool(complet or not niveau_ok)
    p["uniques"]["cible"] = sorted(i["safe"] for i in man["meshes"].values())
    if p["complet"]:
        p["raisons"]["niveau"] = "reconstruction complète demandée (VC_COMPLET=1)" if complet else "pas de niveau ou pas d'état de référence"
        p["etapes"] += ["balade", "niveau"]
    else:
        for cle, e in cases.items():
            if cle not in vieilles:
                p["cases"]["ajoutees"].append([noms[cle], *cle.split("|")])
            elif vieilles[cle] != e:
                p["cases"]["modifiees"].append([noms[cle], *cle.split("|")])
        for cle in vieilles:
            if cle not in cases:
                p["cases"]["supprimees"].append(cle.split("|"))
        anciens, nouveaux = set(etat.get("uniques", [])), set(p["uniques"]["cible"])
        p["uniques"]["ajouter"] = sorted(nouveaux - anciens)
        p["uniques"]["supprimer"] = sorted(anciens - nouveaux)
        n = len(p["cases"]["modifiees"]) + len(p["cases"]["ajoutees"]) + len(p["cases"]["supprimees"]) + len(p["uniques"]["ajouter"]) + len(p["uniques"]["supprimer"])
        if n:
            p["etapes"].append("niveau")
            p["raisons"]["niveau"] = (f"{len(p['cases']['modifiees'])} cases modifiées, {len(p['cases']['ajoutees'])} ajoutées, {len(p['cases']['supprimees'])} supprimées ; "
                                      f"maillages uniques : +{len(p['uniques']['ajouter'])} -{len(p['uniques']['supprimer'])}")
        # mobilier de la balade absent (premier import) : on le crée
        if not all((CONTENU / "Ville" / f"{b}.uasset").exists() for b in ("BP_Promeneur", "BP_ModeBalade", "BP_Modules")):
            p["etapes"].append("balade")
            p["raisons"]["balade"] = "Blueprints de la balade absents"
    # --- étapes qui dépendent d'autres entrées
    cibles = empreintes_etapes(export, man, inst, oiseaux, cams)
    p["cibles"]["etapes"] = cibles
    for e in ("lumiere", "lampes", "graphisme", "deplacement", "gestes", "foule", "oiseaux", "animaux", "tissus", "ambiance", "collisions", "fontaine", "interieur", "interieur_nap", "portes", "sons"):
        if e == "lampes" and "lumiere" in p["etapes"]:
            continue                                       # l'étape lumiere recrée aussi les lampes
        if p["complet"]:
            p["etapes"].append(e)
            p["raisons"][e] = "niveau reconstruit"
        elif cibles[e] != etat.get("etapes", {}).get(e):
            p["etapes"].append(e)
            p["raisons"][e] = "entrées changées" if e in etat.get("etapes", {}) else "jamais enregistrée"
    p["etapes"] = [e for e in ETAPES_ORDRE if e in p["etapes"]]
    # --- HLOD
    change_niveau = bool(p["meshes"]["importer"] or p["meshes"]["supprimer"] or "niveau" in p["etapes"] or "materiaux" in p["etapes"]
                         or "foule" in p["etapes"] or "oiseaux" in p["etapes"])
    p["hlod"] = bool(etat.get("hlod_a_refaire") or change_niveau)
    p["stats"] = {"maillages": len(man["modules"]) + len(man["meshes"]), "cases": len(cases)}
    return p


def resume(p):
    """Texte lisible : ce qui sera refait, ce qui est sauté."""
    s = p["stats"]
    fait, saute = [], []
    for e in ETAPES_ORDRE:
        (fait if e in p["etapes"] else saute).append(e)
    l = []
    nm = len(p["meshes"]["importer"])
    l.append(f"  maillages : {nm} à importer, {len(p['meshes']['supprimer'])} à supprimer, {s['maillages'] - nm} inchangés"
             + (f" ({len(p['sans_empreinte'])} FBX périmés, réécrits par l'export : {', '.join(p['sans_empreinte'][:4])})" if p.get("sans_empreinte") else ""))
    if p["complet"]:
        l.append(f"  niveau : RECONSTRUCTION COMPLÈTE ({p['raisons'].get('niveau')})")
    else:
        c = p["cases"]
        l.append(f"  niveau : {len(c['modifiees'])} cases modifiées, {len(c['ajoutees'])} ajoutées, {len(c['supprimees'])} supprimées sur {s['cases']} ; "
                 f"maillages uniques +{len(p['uniques']['ajouter'])} -{len(p['uniques']['supprimer'])}")
        for k in c["modifiees"][:6] + c["ajoutees"][:6]:
            l.append(f"      case {k[1]} ({k[2]}, {k[3]})  module {k[0]}")
    l.append("  étapes refaites : " + (", ".join(f"{e} ({p['raisons'].get(e, '')})" for e in fait) or "aucune"))
    l.append("  étapes sautées  : " + (", ".join(saute) or "aucune"))
    l.append("  HLOD : " + ("à reconstruire" if p["hlod"] else "à jour"))
    return "\n".join(l)


def rien_a_faire(p):
    return not p["etapes"] and not p["meshes"]["supprimer"] and not p["hlod"]


def plan_verification(export=None):
    """Plan sans importer quoi que ce soit : l'étape `verifier` de l'importeur compare les acteurs du niveau à instances.bin (avant `init`)."""
    export = Path(export or EXPORT)
    man = lit_json(export / "manifest.json")
    cases, nombres, _n, _o = hash_cases(man, lit_instances(export / "instances.bin"))
    return {"export": str(export), "complet": False, "etapes": ["verifier"], "raisons": {}, "meshes": {"importer": [], "supprimer": []},
            "cases": {"modifiees": [], "ajoutees": [], "supprimees": [], "cible": cases, "nombres": nombres},
            "uniques": {"ajouter": [], "supprimer": [], "cible": sorted(i["safe"] for i in man["meshes"].values())}, "cibles": {"etapes": {}}, "hlod": False}


# ------------------------------------------------------------------ initialisation sans réimport

def signature_fbx(chemin):
    """Empreinte du contenu d'un FBX binaire : les tableaux (sommets, indices, UV, couleurs, normales...) décompressés, sans les chaînes ni les
    entiers isolés (dates, identifiants, chemin du fichier : ils changent à chaque export)."""
    import zlib
    b = Path(chemin).read_bytes()
    gros = struct.unpack_from("<I", b, 23)[0] >= 7500
    ent, taille = ("<QQQB", 25) if gros else ("<IIIB", 13)
    h = hashlib.blake2b(digest_size=12)
    fixe = {b"Y": 2, b"C": 1, b"I": 4, b"F": 4, b"D": 8, b"L": 8}

    def liste(pos, fin):
        while pos < fin:
            e, npr, _pl, nl = struct.unpack_from(ent, b, pos)
            if e == 0:
                return
            pp = pos + taille + nl
            for _ in range(npr):
                t = b[pp:pp + 1]
                pp += 1
                if t in fixe:
                    pp += fixe[t]
                elif t in (b"S", b"R"):
                    pp += 4 + struct.unpack_from("<I", b, pp)[0]
                else:                                              # tableau f d i l b : nombre, codage, longueur
                    n, enc, ln = struct.unpack_from("<III", b, pp)
                    d = b[pp + 12:pp + 12 + ln]
                    h.update(zlib.decompress(d) if enc else d)
                    pp += 12 + ln
            liste(pp, e)
            pos = e

    liste(27, len(b))
    return h.hexdigest()


def meme_fbx(a, b):
    """Deux FBX de même contenu (voir signature_fbx)."""
    a, b = Path(a), Path(b)
    return a.exists() and b.exists() and signature_fbx(a) == signature_fbx(b)


def init(export=None, reference=None, candidats=(), ecrire=True, scene=None):
    """Enregistre l'état actuel du projet comme référence, sans rien réimporter.
    Règle : un maillage est « déjà importé » si son asset existe et est plus récent que le FBX dont il vient (le FBX de l'export ; avec --reference,
    un FBX de `candidats` ou de l'export dont le contenu est celui de la référence). Les copies du niveau sont celles d'instances.bin (niveau plus récent)."""
    export = Path(export or EXPORT)
    scene = Path(scene) if scene else export.parent / "ville.blend"
    ref = Path(reference) if reference else None
    man = lit_json(export / "manifest.json")
    rman = lit_json(ref / "manifest.json") if ref else man
    cand = [export] + [Path(c) for c in candidats]
    etat = etat_vide()
    rap = {"enregistres": 0, "asset_absent": [], "fbx_different": [], "asset_plus_ancien": []}
    obsoletes = set()
    for dossier, g in (("Modules", "modules"), ("Meshes", "meshes")):
        for nom, info in rman[g].items():
            s = info["safe"]
            asset = CONTENU / "Ville" / dossier / f"SM_{s}.uasset"
            if not asset.exists():
                rap["asset_absent"].append(nom)
                continue
            rel = info["fbx"]
            valides = []
            for c in cand:
                f = c / rel
                if ref is None or meme_fbx(f, ref / rel):
                    if f.exists():
                        valides.append(f)
            if ref and not meme_fbx(export / rel, ref / rel):
                obsoletes.add((g, nom))                       # le FBX du dossier d'export n'est pas celui de la référence : à réécrire
            if not valides:
                rap["fbx_different"].append(nom)
                continue
            if asset.stat().st_mtime < max(f.stat().st_mtime for f in valides) - 1:
                # asset plus ancien que le FBX actuel (l'export a été refait sans réimport) : accepté s'il date d'après la construction de ville.blend,
                # donc d'un export de la même scène, dont le FBX actuel a le même contenu
                if not (scene and scene.exists() and asset.stat().st_mtime >= scene.stat().st_mtime):
                    rap["asset_plus_ancien"].append(nom)
                    continue
                rap["asset_ancien_accepte"] = rap.get("asset_ancien_accepte", 0) + 1
            if not info.get("empreinte"):
                rap["fbx_different"].append(nom)
                continue
            etat["maillages"][dossier][s] = info["empreinte"]
            rap["enregistres"] += 1
            if ref and (g, nom) in obsoletes and ecrire:       # l'asset vient d'un FBX d'un autre dossier (candidat) : le FBX de l'export est remplacé par la référence
                import shutil
                shutil.copy2(ref / rel, export / rel)
                obsoletes.discard((g, nom))
                rap["fbx_remplaces"] = rap.get("fbx_remplaces", 0) + 1
    if ref:                                                   # le manifeste de l'export devient celui de la référence, sans empreinte pour les FBX périmés
        for g, nom in obsoletes:
            rman[g][nom].pop("empreinte", None)
            rman[g][nom].pop("empreinte_objet", None)
        if ecrire:
            avant = export / "manifest.avant_empreintes.json"
            if not avant.exists() and (export / "manifest.json").exists():
                (export / "manifest.json").replace(avant)
            ecrit_json(export / "manifest.json", rman, indent=1)
        man = rman
    inst = lit_instances(export / "instances.bin")
    if ref and (ref / "instances.bin").exists() and (ref / "instances.bin").read_bytes() != (export / "instances.bin").read_bytes():
        raise SystemExit("instances.bin de la référence différent de celui de l'export : la ville a changé depuis l'import.")
    cases, _n, _noms, oiseaux = hash_cases(man, inst)
    niveau = CONTENU / "Ville" / "L_VieuxCarre.umap"
    if not niveau.exists():
        raise SystemExit("niveau L_VieuxCarre absent : rien à enregistrer pour les cases.")
    if niveau.stat().st_mtime < (export / "instances.bin").stat().st_mtime:
        raise SystemExit("le niveau est plus ancien que instances.bin : il n'a pas été construit depuis cet export. Refaire l'étape niveau.")
    etat["cases"] = cases
    etat["uniques"] = sorted(i["safe"] for i in man["meshes"].values())
    etat["materiaux"] = empreinte_materiaux(man)
    etat["etapes"] = empreintes_etapes(export, man, inst, oiseaux, lit_json(export / "cameras.json", {}))
    etat["hlod_a_refaire"] = False
    rap["cases"] = len(cases)
    rap["uniques"] = len(etat["uniques"])
    if ecrire:
        ecrit_json(ETAT, etat, indent=0)
    return etat, rap


# ------------------------------------------------------------------ ligne de commande

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("commande", choices=("plan", "init", "etat", "hlod-fait", "marquer", "verifier"))
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--export")
    ap.add_argument("--ecrire", help="plan : fichier JSON du plan")
    ap.add_argument("--reference")
    ap.add_argument("--candidats", nargs="*", default=[])
    ap.add_argument("--forcer", action="store_true")
    ap.add_argument("--complet", action="store_true")
    a = ap.parse_args()
    if a.commande == "plan":
        p = plan(a.export, a.forcer or os.environ.get("VC_FORCE") == "1", a.complet or os.environ.get("VC_COMPLET") == "1")
        if a.ecrire:
            ecrit_json(a.ecrire, p)
        print(resume(p))
    elif a.commande == "init":
        _e, rap = init(a.export, a.reference, a.candidats)
        print(json.dumps({k: (v if not isinstance(v, list) else f"{len(v)} (ex. {v[:4]})") for k, v in rap.items()}, ensure_ascii=False, indent=1))
    elif a.commande == "verifier":
        ecrit_json(a.ecrire or Path(a.export or EXPORT) / "plan_verification.json", plan_verification(a.export))
    elif a.commande == "etat":
        e = charge_etat()
        print(f"{len(e['maillages']['Modules'])} modules, {len(e['maillages']['Meshes'])} maillages uniques, {len(e['cases'])} cases, "
              f"{len(e['uniques'])} acteurs uniques ; HLOD à refaire : {e['hlod_a_refaire']} ; étapes : {sorted(e['etapes'])}")
    elif a.commande == "hlod-fait":
        e = charge_etat()
        e["hlod_a_refaire"] = False
        ecrit_json(ETAT, e, indent=0)
    elif a.commande == "marquer":
        p = plan(a.export)
        e = charge_etat()
        if a.arg == "materiaux":                           # l'empreinte des matériaux n'est pas dans cibles.etapes
            e["materiaux"] = p["cibles"]["materiaux"]
        else:
            e["etapes"][a.arg] = p["cibles"]["etapes"][a.arg]
        ecrit_json(ETAT, e, indent=0)


if __name__ == "__main__":
    main()
