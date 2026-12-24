"""Génère une ville.

python generate.py presets/vieux_carre.json             plan seul (city.json, plan.svg)
python generate.py presets/vieux_carre.json --3d        + scène Blender
python generate.py presets/vieux_carre.json --vues all  + rendus (ou : rue,nuit...)
python generate.py presets/vieux_carre.json --3d --nuit + la même ville de nuit (ville_nuit.blend)
python generate.py presets/vieux_carre.json --vues rue --meteo pluie    soleil (défaut), couvert, pluie ou brume
python generate.py presets/vieux_carre.json --ouvrir    ouvre la scène déjà construite (avec --nuit : celle de nuit)
python generate.py presets/vieux_carre.json --vie       + vie.json : graphe piéton, voies, places, activités, densités (pour Unreal)
python generate.py presets/vieux_carre.json --passants  + export des personnages et mouvements pour Unreal (dossier passants/, long)
python generate.py presets/vieux_carre.json --sons      + sons.json : fonds par zone, sources placées, cloches, sols des pas (docs/SONS.md)
python generate.py presets/vieux_carre.json --apercu-vie  + rendu de la vue « rue » à trois instants avec des passants animés
python generate.py presets/vieux_carre.json --unreal    (--hlod : puis construit les HLOD) plan -> Blender (si les sources ont changé) -> export -> import Unreal, INCRÉMENTAL : ne refait que ce qui a changé
                                                            --a-blanc : montre ce qui serait refait ; --init-etat : enregistre l'état actuel sans rien réimporter ; --complet, --forcer-maillages : tout refaire
                                                            (docs/UNREAL.md) ; avec --zone x0,y0,x1,y1 : région d'essai
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from cityforge import config, plan
from cityforge import vie as vie_plan
from cityforge.generator import City


ROOT = Path(__file__).resolve().parent
JOUR = ["cathedrale", "photo", "statue", "facade", "square", "artistes", "angle", "rue", "orleans", "aerien", "aerien2", "berge"]
NUIT = ["nuit", "nuit_cathedrale", "nuit_place", "nuit_berge", "couchant"]


def blender():
    found = sorted(Path("C:/Program Files/Blender Foundation").glob("*/blender.exe"))
    if not found:
        sys.exit("Blender est introuvable dans C:/Program Files/Blender Foundation.")
    return str(found[-1])


def lance_blender(script, args, fond=True):
    r = subprocess.run([blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / script), "--", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join(x for x in r.stdout.splitlines() if x.startswith("[")))
    if r.returncode:
        print("Blender a échoué :\n" + (r.stderr or r.stdout)[-2000:])
    return r.returncode


UNREAL = Path("C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe")
UPROJET = ROOT / "unreal" / "VieuxCarre" / "VieuxCarre.uproject"
ETAPES_RENDU = {"animaux", "ambiance"}      # étapes d'importer.py qui ont besoin de la carte graphique
PROCESSUS_EXPORT = 3          # processus Blender en parallèle pour un export complet (chacun ouvre ville.blend : environ 6 Go de mémoire)


# Empreinte des sources de ville.blend. Les fichiers que la construction écrit elle-même dans assets/ ou references/ (textures peintes de
# build_coque.py, pyc des modules importés) n'en sont pas : sinon chaque reconstruction rend la suivante périmée (constaté le 21/12).
#  - __pycache__, .pyc et assets/CREDITS.md (la liste des sources, que la construction ne lit pas) sont ignorés ; les sources texte (.py, .json...) sont lues en entier, les autres fichiers comptent par leur taille ;
#  - une image écrite pendant la construction est notée « dérivée » dans etat_build.json et ignorée ensuite : elle est refaite par un script
#    dont le texte, lui, est compté. Les autres fichiers sont pris tels qu'ils étaient avant la construction : un fichier modifié pendant
#    qu'elle tournait reste vu comme changé.
TEXTES = {".py", ".json", ".txt", ".csv", ".md", ".glsl", ".osl"}
# scripts de blender/ qui ne fabriquent pas la ville : les changer ne reconstruit pas ville.blend
HORS_VILLE = {"export_unreal.py", "robe_camille.py", "robe2_camille.py", "passants.py", "tetes_mh.py", "visage_mh.py", "animaux.py", "animaux_robes.py"}
IMAGES = {".png", ".jpg", ".jpeg", ".exr", ".tif", ".tiff", ".tga", ".hdr", ".webp"}
# dossiers de assets/ que la construction ne lit pas (sons et leur générateur, meubles des intérieurs) : les remplir ne reconstruit pas ville.blend
HORS_VILLE_ASSETS = {"assets/sons", "assets/generateur_sons", "assets/voix", "assets/generateur_voix", "assets/interieurs", "assets/bayou"}


def fichiers_ressources():
    """Fichiers de assets/ et references/ qui peuvent servir à la ville, sans entrer dans HORS_VILLE_ASSETS."""
    import os
    for d in ("assets", "references"):
        for base, dossiers, noms in os.walk(ROOT / d):
            rel = Path(base).relative_to(ROOT).as_posix()
            dossiers[:] = sorted(x for x in dossiers if x != "__pycache__" and f"{rel}/{x}" not in HORS_VILLE_ASSETS)
            for n in sorted(noms):
                yield Path(base) / n


def fichiers_sources(preset):
    """{chemin relatif : empreinte} de tout ce qui fabrique ville.blend : plan (cityforge), scripts Blender (sauf l'export vers Unreal), fiche, assets, références."""
    import hashlib
    res = {}
    for f in sorted(ROOT.glob("cityforge/**/*.py")) + sorted(p for p in (ROOT / "blender").glob("*.py") if p.name not in HORS_VILLE) + [Path(preset)]:
        f = Path(f).resolve()
        cle = f.relative_to(ROOT).as_posix() if f.is_relative_to(ROOT) else f.name
        res[cle] = hashlib.blake2b(f.read_bytes(), digest_size=12).hexdigest()
    for f in fichiers_ressources():
        if f.suffix.lower() == ".pyc" or f.name == "CREDITS.md":
            continue
        cle = f.relative_to(ROOT).as_posix()
        res[cle] = (hashlib.blake2b(f.read_bytes(), digest_size=12).hexdigest() if f.suffix.lower() in TEXTES else f"t{f.stat().st_size}")
    return res


def combine_sources(fichiers, seed, derives=()):
    import hashlib
    h = hashlib.blake2b(digest_size=12)
    ignores = set(derives)
    for cle in sorted(fichiers):
        if cle not in ignores:
            h.update(f"{cle}:{fichiers[cle]}\n".encode())
    h.update(str(seed).encode())
    return h.hexdigest()


def derives_ecrits(depuis_ns):
    """Images de assets/ et references/ écrites depuis depuis_ns (pendant la construction) : chemins relatifs."""
    return sorted(f.relative_to(ROOT).as_posix() for f in fichiers_ressources() if f.suffix.lower() in IMAGES and f.stat().st_mtime_ns >= depuis_ns)


def lit_etat_build(out):
    f = out / "etat_build.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def sources_hash(preset, seed, derives=None):
    """Empreinte de tout ce qui fabrique ville.blend (voir fichiers_sources), sans les fichiers dérivés."""
    return combine_sources(fichiers_sources(preset), seed, derives or ())


def etat_blender(out, preset, seed):
    """(à jour ?, empreinte, fichiers) : ville.blend est à jour si les sources n'ont pas changé depuis sa construction.
    fichiers : empreintes par fichier prises maintenant (avant une éventuelle construction), à passer à note_build."""
    scene = out / "ville.blend"
    e = lit_etat_build(out)
    fichiers = fichiers_sources(preset)
    h = combine_sources(fichiers, seed, e.get("derives", ()))
    ok = scene.exists() and e.get("sources") == h and e.get("taille") == scene.stat().st_size and e.get("mtime_ns") == scene.stat().st_mtime_ns
    return ok, (h, fichiers, seed)


def note_build(out, hs, depuis_ns=None):
    """Enregistre ville.blend comme construite d'après les sources hs (de etat_blender, prises avant la construction).
    depuis_ns : début de la construction ; les images écrites depuis sont notées dérivées et sorties de l'empreinte."""
    _h, fichiers, seed = hs
    scene = out / "ville.blend"
    derives = set(lit_etat_build(out).get("derives", ()))
    if depuis_ns is not None:
        derives |= set(derives_ecrits(depuis_ns))
    derives = sorted(d for d in derives if (ROOT / d).exists())
    h = combine_sources(fichiers, seed, derives)
    (out / "etat_build.json").write_text(json.dumps({"sources": h, "derives": derives, "taille": scene.stat().st_size,
                                                     "mtime_ns": scene.stat().st_mtime_ns}, ensure_ascii=False, indent=0), encoding="utf-8")


def lance_export(out, exp, zone, complet, partie_n):
    """Export Blender incrémental (blender/export_unreal.py) : un FBX n'est réécrit que si son empreinte a changé. Plusieurs processus pour un export complet."""
    base = [str(out), "--out", str(exp), *(["--zone=" + zone] if zone else []), *(["--complet"] if complet else [])]
    if partie_n <= 1:
        return lance_blender("blender/export_unreal.py", base)
    procs = [subprocess.Popen([blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "blender" / "export_unreal.py"), "--", *base,
                               "--partie", f"{k}/{partie_n}"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
             for k in range(partie_n)]
    code = 0
    for k, p in enumerate(procs):
        sortie, _ = p.communicate()
        if k == 0:
            print("\n".join(x for x in sortie.splitlines() if x.startswith("[")))
        if p.returncode:
            print(f"Blender a échoué (partie {k}) :\n" + sortie[-1500:])
            code = p.returncode
    part = exp / "manifest.json.part"
    if not code and part.exists():
        part.replace(exp / "manifest.json")
    return code


def premier_export(exp):
    f = exp / "manifest.json"
    if not f.exists():
        return True
    try:
        m = json.loads(f.read_text(encoding="utf-8"))
    except ValueError:
        return True
    tous = [v for g in ("modules", "meshes") for v in m[g].values()]
    return sum(1 for v in tous if v.get("empreinte")) < len(tous) / 2          # presque rien d'enregistré : export complet, en parallèle


def vie_perimee(out):
    """vie.json existe mais date d'avant ville.blend (les sièges et figurants de la scène ont pu bouger)."""
    v, b = out / "vie.json", out / "ville.blend"
    return v.exists() and b.exists() and v.stat().st_mtime < b.stat().st_mtime


def vers_unreal(a, out, preset=None, seed=None):
    """Option --unreal : plan -> Blender (seulement si les sources ont changé) -> export incrémental -> import Unreal incrémental -> HLOD si des cases ont changé.
    Ne refait que ce qui a changé (docs/UNREAL.md, « Règle : ne refaire que ce qui a changé »). --a-blanc : montre ce qui serait refait, sans rien lancer.
    --complet : reconstruit tout le niveau (VC_COMPLET=1) ; --forcer-maillages : réimporte tous les maillages (VC_FORCE=1). ville.blend est lu, jamais modifié à la main."""
    import os
    sys.path.insert(0, str(ROOT / "tools"))
    import etat_unreal
    t0 = time.time()
    exp = out / ("unreal_essai" if a.zone else "unreal")
    complet = a.complet or os.environ.get("VC_COMPLET") == "1"
    forcer = a.forcer_maillages or os.environ.get("VC_FORCE") == "1"
    ok_blend, hs = etat_blender(out, preset, seed)
    refait, saute = [], []
    if a.init_etat:
        if a.a_blanc:
            print("à blanc : l'état serait enregistré d'après l'export actuel (rien n'est lancé).")
            return 0
        scene = out / "ville.blend"
        if scene.exists() and not ok_blend:                 # ville.blend plus récente que tous ses sources : on enregistre qu'elle est à jour
            fichiers = list(ROOT.glob("cityforge/**/*.py")) + [p for p in (ROOT / "blender").glob("*.py") if p.name not in HORS_VILLE] + [Path(preset)]
            plus_recent = max(f.stat().st_mtime for f in fichiers)
            if scene.stat().st_mtime > plus_recent:
                note_build(out, hs)
                print("ville.blend plus récente que ses sources : enregistrée comme à jour.")
            else:
                print("ATTENTION : des sources sont plus récentes que ville.blend : elle sera reconstruite à la prochaine commande.")
        _e, rap = etat_unreal.init(exp)
        print("état enregistré, rien réimporté :", {k: (v if not isinstance(v, list) else len(v)) for k, v in rap.items()})
        return 0
    if a.a_blanc:
        print("À BLANC : rien n'est lancé.")
        print(f"  Blender : {'ville.blend à jour (sources inchangées) : pas de reconstruction' if ok_blend and not a.scene else 'ville.blend sera reconstruite (sources changées ou --3d)'}")
        if vie_perimee(out):
            print("  vie.json : plus ancien que ville.blend : il sera recalculé (puis l'étape foule refaite)")
        print("  export  : incrémental ; il ne réécrit que les FBX dont l'empreinte change (le plan ci-dessous date du dernier export)")
        if (exp / "manifest.json").exists() and not premier_export(exp):
            p = etat_unreal.plan(exp, forcer, complet)
            print(etat_unreal.resume(p))
        else:
            print("  export complet nécessaire (pas d'empreintes dans le manifeste) ; puis état de référence : python generate.py <fiche> --unreal --init-etat")
        return 0
    # 1. Blender : seulement si les sources ont changé (ou --3d, déjà fait plus haut)
    if not (out / "ville.blend").exists() or not ok_blend:
        if not a.scene:
            print("Blender : sources changées ou ville.blend absente : reconstruction (sans rendus).")
            debut_ns = time.time_ns()
            code = lance_blender("blender/build_city.py", [str(out), "--shots", ""])
            if code:
                return code
            refait.append("Blender (scène)")
            note_build(out, hs, debut_ns)
        else:                                  # --3d : construite plus haut ; sources prises avant cette construction
            avant = getattr(a, "sources_avant", None)
            note_build(out, avant[1] if avant else hs, avant[0] if avant else None)
    else:
        saute.append("Blender (ville.blend à jour)")
    # 1b. vie.json : ses chaises, bancs et figurants viennent de ville.blend ; s'il est plus ancien qu'elle, les passants assis de foule.py
    #     tombent à côté des sièges (20/12 : 139 assis dans le vide). On le recalcule comme --vie, ce qui fait rejouer l'étape foule.
    if vie_perimee(out):
        code = lance_blender("blender/vie.py", ["enrichir", str(out)])
        if code:
            return code
        refait.append("vie.json (plus ancien que ville.blend)")
    # 2. export incrémental
    n = PROCESSUS_EXPORT if premier_export(exp) else 1
    code = lance_export(out, exp, a.zone, False, n)
    if code:
        return code
    refait.append(f"export Blender incrémental ({n} processus)")
    # 3. plan de l'import
    p = etat_unreal.plan(exp, forcer, complet)
    print(etat_unreal.resume(p))
    if etat_unreal.rien_a_faire(p):
        saute.append("import Unreal (rien n'a changé)")
        print(f"Refait : {', '.join(refait)}. Sauté : {', '.join(saute)}. Durée {time.time() - t0:.0f} s.")
        return 0
    if not UNREAL.exists():
        print("UnrealEditor-Cmd.exe introuvable :", UNREAL)
        return 1
    code = 0
    if p["etapes"] or p["meshes"]["supprimer"]:
        fich = exp / "plan_import.json"
        etat_unreal.ecrit_json(fich, p)
        env = dict(os.environ, VC_EXPORT=str(exp), VC_PLAN=str(fich))
        # ces étapes compilent des matériaux : impossible sans carte graphique (prendre aussi le verrou de la carte, voir docs/UNREAL.md)
        rendu = "-AllowCommandletRendering" if ETAPES_RENDU & set(p["etapes"]) else "-nullrhi"
        r = subprocess.run([str(UNREAL), str(UPROJET), "-run=pythonscript", f"-script={ROOT / 'unreal' / 'scripts' / 'importer.py'}", rendu,
                            "-unattended", "-nosplash", "-stdout", "-FullStdOutLogOutput"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (exp / "dernier_import.log").write_text(r.stdout, encoding="utf-8")
        print("\n".join(x[x.index("[importer"):] for x in r.stdout.splitlines() if "[importer" in x and "LogPython" not in x))
        if r.returncode:
            print("Unreal a échoué (code", r.returncode, ") :\n" + "\n".join(x for x in r.stdout.splitlines() if "Error" in x)[-2000:])
            return r.returncode
        refait.append("import Unreal : " + ", ".join(p["etapes"] or ["suppressions"]))
        # la mule et les calèches du plan sont remplacées en place par tools/mule_vraie.py : à remettre après tout réimport de ces modules
        if (out / "mule" / "mule.fbx").exists() and any(str(x[1]) == "mule" or str(x[1]).startswith("caleche") for x in p["meshes"]["importer"]):
            r = subprocess.run([str(UNREAL), str(UPROJET), "-run=pythonscript", f"-script={ROOT / 'unreal' / 'scripts' / 'mule_vraie.py'}", "-AllowCommandletRendering",
                                "-unattended", "-nosplash", "-SCCProvider=None", "-stdout"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if r.returncode:
                print("vraie mule : échec (code", r.returncode, ") ; rejouer unreal/scripts/mule_vraie.py")
                return r.returncode
            refait.append("vraie mule")
    else:
        saute.append("import Unreal (rien n'a changé)")
    if p["hlod"] and a.hlod:                         # vues lointaines : carte graphique (prendre le verrou, voir docs/UNREAL.md)
        r = subprocess.run([str(UNREAL), str(UPROJET), "/Game/Ville/L_VieuxCarre", "-run=WorldPartitionBuilderCommandlet", "-Builder=WorldPartitionHLODsBuilder",
                            "-AllowCommandletRendering", "-unattended", "-nosplash", "-SCCProvider=None", "-stdout"], capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("HLOD :", "construites" if not r.returncode else f"échec (code {r.returncode})")
        if r.returncode:
            return r.returncode
        e = etat_unreal.charge_etat()
        e["hlod_a_refaire"] = False
        etat_unreal.ecrit_json(etat_unreal.ETAT, e)
        refait.append("HLOD")
    elif p["hlod"]:
        print("HLOD à reconstruire (ajouter --hlod, carte graphique : prendre le verrou).")
    else:
        saute.append("HLOD (à jour)")
    print(f"Refait : {', '.join(refait)}. Sauté : {', '.join(saute) or 'rien'}. Durée {time.time() - t0:.0f} s.")
    return 0


def sons(out):
    """Option --sons : sons.json d'après le plan, puis d'après ville.blend si elle existe (tools/sons.py, docs/SONS.md)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import sons as sons_ville
    code = sons_ville.main(out)
    if not code and (out / "ville.blend").exists():
        code = lance_blender("tools/sons.py", [str(out.resolve())])
    return code


def vie_et_passants(a, out, d):
    """Options --vie, --passants, --apercu-vie : voir blender/vie.py, tools/export_passants.py, docs/UNREAL.md."""
    if a.vie:
        vie = vie_plan.build(d)
        defauts = vie_plan.check(vie)
        (out / "vie.json").write_text(json.dumps(vie, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"vie.json : {len(vie['pietons']['noeuds'])} noeuds piétons, {len(vie['voies']['voies'])} voies, "
              f"{len(vie['stationnement'])} places de stationnement ({'aucun défaut' if not defauts else str(len(defauts)) + ' défauts'})")
        for e in defauts[:10]:
            print("  -", e)
        scene = out / "ville.blend"
        if scene.exists():
            code = lance_blender("blender/vie.py", ["enrichir", str(out)])
            if code:
                return code
        else:
            print("ville.blend absente : vie.json n'est pas enrichi (bancs, chaises, vitrines, portes) ; lancer --3d puis --vie.")
        if defauts:
            return 1
    if a.passants:
        code = lance_blender("tools/export_passants.py", [str(out / "passants"), "--verifier"])
        if code:
            return code
    if a.apercu:
        code = lance_blender("blender/vie.py", ["apercu", str(out), "--vue", "rue"])
        if code:
            return code
    return 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("preset")
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out")
    ap.add_argument("--3d", dest="scene", action="store_true")
    ap.add_argument("--vues", default="")
    ap.add_argument("--nuit", action="store_true")
    ap.add_argument("--ouvrir", action="store_true")
    ap.add_argument("--vie", action="store_true", help="écrit vie.json (graphe piéton, voies, stationnement, activités, densités) ; l'enrichit d'après ville.blend si elle existe")
    ap.add_argument("--passants", action="store_true", help="exporte personnages et mouvements pour Unreal (dossier passants/ de la ville)")
    ap.add_argument("--sons", action="store_true", help="écrit sons.json (fonds, sources, cloches, sols des pas : tools/sons.py) ; avec les points de ville.blend si elle existe")
    ap.add_argument("--apercu-vie", dest="apercu", action="store_true", help="rend la vue « rue » à trois instants avec des passants animés (n'enregistre rien d'autre)")
    ap.add_argument("--unreal", action="store_true", help="exporte la ville vers Unreal (out/<ville>/unreal/) puis l'importe dans unreal/VieuxCarre (voir docs/UNREAL.md)")
    ap.add_argument("--hlod", action="store_true", help="avec --unreal : construit aussi les HLOD du niveau (carte graphique : prendre le verrou)")
    ap.add_argument("--a-blanc", dest="a_blanc", action="store_true", help="avec --unreal : montre ce qui serait refait, sans rien lancer")
    ap.add_argument("--complet", action="store_true", help="avec --unreal : reconstruit tout le niveau (VC_COMPLET=1) ; à n'utiliser que si le niveau est corrompu ou l'état perdu")
    ap.add_argument("--forcer-maillages", dest="forcer_maillages", action="store_true", help="avec --unreal : réimporte tous les maillages (VC_FORCE=1, une heure)")
    ap.add_argument("--init-etat", dest="init_etat", action="store_true", help="avec --unreal : enregistre l'état actuel du projet Unreal comme référence, sans rien réimporter")
    ap.add_argument("--zone", help="avec --unreal : x0,y0,x1,y1 en mètres, n'exporte que cette région d'essai")
    ap.add_argument("--meteo", default="soleil", choices=("soleil", "couvert", "pluie", "brume"), help="ambiance de jour des rendus et de la scène")
    a = ap.parse_args()
    out = Path(a.out or ROOT / "out" / Path(a.preset).stem)
    if a.ouvrir:
        f = out / ("ville_nuit.blend" if a.nuit else "ville.blend" if a.meteo == "soleil" else f"ville_{a.meteo}.blend")
        if not f.exists():
            sys.exit("Scène pas encore construite : relancez avec --3d" + (" --nuit." if a.nuit else "."))
        subprocess.Popen([blender(), str(f)])
        return 0
    try:
        cfg = config.load(a.preset)
    except (config.ConfigError, json.JSONDecodeError) as e:
        sys.exit(f"Préréglage invalide : {e}")
    if a.seed is not None:
        cfg["seed"] = a.seed
    t = time.time()
    city = City(cfg).generate()
    errs = city.check()
    out.mkdir(parents=True, exist_ok=True)
    d = city.to_dict()
    (out / "city.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    (out / "plan.svg").write_text(plan.svg(d), encoding="utf-8")
    print(f"{cfg['name']} : {len(city.blocks)} îlots, {len(city.parcels)} parcelles, "
          f"{len(city.buildings)} bâtiments, {len(city.props)} éléments de mobilier ({time.time() - t:.1f} s)")
    print(f"Contrôle : {'aucun défaut' if not errs else str(len(errs)) + ' défauts'}")
    for e in errs[:10]:
        print("  -", e)
    if errs:
        return 1
    if a.vie or a.passants or a.apercu:
        code = vie_et_passants(a, out, d)
        if code or not (a.scene or a.vues or a.sons):
            return code
    if a.sons:
        code = sons(out)
        if code or not (a.scene or a.vues):
            return code
    if not (a.scene or a.vues):
        return vers_unreal(a, out, a.preset, cfg.get("seed")) if a.unreal else 0
    # Les vues de nuit changent l'éclairage des matériaux : elles sont rendues à part.
    jobs = [["--shots", ""]] if a.scene else []
    jobs += [["--nuit", "--shots", ""]] if a.scene and a.nuit else []
    vues = [v for v in a.vues.split(",") if v]
    if vues == ["all"]:
        vues = JOUR + NUIT if d["landmarks"] else ["aerien", "rue"]
    jour = [v for v in vues if v not in NUIT]
    noir = [v for v in vues if v in NUIT]
    jobs += [["--no-save", "--shots", ",".join(jour)]] if jour else []
    jobs += [["--no-save", "--samples", "320", "--shots", ",".join(noir)]] if noir else []
    if a.unreal and a.scene:
        a.sources_avant = (time.time_ns(), etat_blender(out, a.preset, cfg.get("seed"))[1])
    for j in jobs:
        j += ["--meteo", a.meteo] if a.meteo != "soleil" else []
        r = subprocess.run([blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                            str(ROOT / "blender" / "build_city.py"), "--", str(out), *j],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print("\n".join(x for x in r.stdout.splitlines() if x.startswith("[")))
        if r.returncode:
            sys.exit("Blender a échoué :\n" + (r.stderr or r.stdout)[-2000:])
    return vers_unreal(a, out, a.preset, cfg.get("seed")) if a.unreal else 0


if __name__ == "__main__":
    sys.exit(main())
