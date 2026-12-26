#!/usr/bin/env python
"""Modèles du jeu à partir de fiches : une seule commande pour construire, vérifier et tout refaire.

    python tools/modele.py <id ou fiche.json> [...]     construit et vérifie (data/modeles/fiches/<id>.json)
    python tools/modele.py --gabarits [famille]         familles, ou paramètres d'une famille
    python tools/modele.py --suivante                   réserve la prochaine tâche de la file et crée sa fiche
    python tools/modele.py --abandon <id> "raison"      renonce à une tâche
    python tools/modele.py --file                       état de la file
    python tools/modele.py --preparer-file              ajoute à la file les modèles du catalogue couverts par un gabarit
    python tools/modele.py --planches                   planches de relecture par 30 (out/modeles/planches/)
    python tools/modele.py --tout [-j 2]                REFAIT TOUT depuis les sources du dépôt (fiches, exemples, kit 3D Builds, planches)

Sources (dans le dépôt) : data/modeles/fiches/, data/modeles/exemples/, data/modeles/file.json, tools/kit3d/.
Sorties (jetables, ignorées par git) : out/modeles/<id>/.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import textwrap
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
KIT = RACINE / "tools" / "kit3d"
DATA = RACINE / "data" / "modeles"
FICHES, EXEMPLES, ABANDONS, FILE = DATA / "fiches", DATA / "exemples", DATA / "abandons", DATA / "file.json"
SORTIE = RACINE / "out" / "modeles"
CATALOGUE = RACINE / "data" / "carte" / "catalogue_modeles.json"
sys.path.insert(0, str(KIT))
import gabarits  # noqa: E402

# modèle du catalogue -> famille de gabarit
DU_CATALOGUE = {"caisse": "caisse", "tonneau": "tonneau", "cloture_planches": "cloture", "petit_meuble": "meuble", "vitre": "vitre", "barque": "barque", "charrette": "charrette",
                "voiture": "vehicule", "camion": "vehicule", "puits": "puits", "grange": "grange", "maison": "maison", "cabane": "maison", "panneau": "enseigne", "shotgun": "maison", "manquant_barque_a_clins": "barque", "manquant_barque_de_peche": "barque", "manquant_charrette_a_mule": "charrette"}


def lit(chemin):
    return json.loads(Path(chemin).read_text(encoding="utf-8-sig"))


def ecrit(chemin, donnees):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, chemin)


def blender():
    for c in (os.environ.get("BLENDER"), "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe", shutil.which("blender")):
        if c and Path(c).exists():
            return c
    sys.exit("Blender introuvable : définir la variable d'environnement BLENDER.")


def chemin_fiche(nom):
    p = Path(nom)
    if p.suffix == ".json" and p.exists():
        return p.resolve()
    for d in (FICHES, EXEMPLES):
        if (d / f"{nom}.json").exists():
            return d / f"{nom}.json"
    sys.exit(f"Pas de fiche « {nom} » dans {FICHES}. Utiliser --suivante, ou créer le fichier.")


def construit(chemin, sans_assets=False):
    """Construit une fiche. Rend (ok, texte à afficher)."""
    chemin = Path(chemin)
    try:
        fiche = lit(chemin)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        return False, f"ECHEC {chemin.name} : ce n'est pas du JSON valide ({e}). Vérifier virgules, guillemets et accolades."
    erreurs = gabarits.valide(fiche)
    if not erreurs and chemin.parent in (FICHES, EXEMPLES) and fiche["id"] != chemin.stem:
        erreurs.append(f"\"id\" = {fiche['id']!r} mais le fichier s'appelle {chemin.name} : les deux doivent être identiques.")
    if erreurs:
        return False, f"ECHEC {chemin.stem} : fiche refusée\n" + "\n".join(f"  - {e}" for e in erreurs)
    dossier = SORTIE / fiche["id"]                              # id vérifié : lettres, chiffres, _
    if dossier.exists():
        shutil.rmtree(dossier)
    dossier.mkdir(parents=True)
    cmd = [blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(KIT / "atelier.py"), "--", str(chemin), str(dossier)] + (["--sans-assets"] if sans_assets else [])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        journal = r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        journal = "Temps dépassé (15 min) : réduire la taille du modèle."
    (dossier / "journal.txt").write_text(journal, encoding="utf-8")
    if not (dossier / "rapport.json").exists():
        fin = "\n".join(journal.strip().splitlines()[-12:])
        return False, f"ECHEC {fiche['id']} : erreur interne du gabarit (journal : {dossier / 'journal.txt'}). Ne pas modifier le code : abandonner.\n{fin}"
    rp = lit(dossier / "rapport.json")
    L = [f"{'OK' if rp['ok'] else 'ECHEC'} {rp['id']} ({rp['famille']}) : {' x '.join(f'{d:.2f}' for d in rp['dims'])} m, {rp['triangles']} triangles"
         + (f", {rp['morceaux']} morceaux" if rp["morceaux"] else "")]
    L += [f"  - {e}" for e in rp["erreurs"]] + [f"  (avertissement) {a}" for a in rp["avertissements"]]
    L.append(f"  vignette : {dossier / 'vignette.png'}")
    return rp["ok"], "\n".join(L)


# ------------------------------------------------------------------ file de tâches
def taches():
    return lit(FILE)["taches"] if FILE.exists() else []


def etat(t):
    i = t["id"]
    if (ABANDONS / f"{i}.txt").exists():
        return "abandonnée"
    rp = SORTIE / i / "rapport.json"
    if (FICHES / f"{i}.json").exists():
        if rp.exists():
            return "réussie" if lit(rp)["ok"] else "en échec"
        return "en cours" if (SORTIE / "reservations" / i).exists() else "à construire"
    return "en cours" if (SORTIE / "reservations" / i).exists() else "libre"


def suivante():
    res = SORTIE / "reservations"
    res.mkdir(parents=True, exist_ok=True)
    for t in taches():
        i = t["id"]
        if (ABANDONS / f"{i}.txt").exists() or (FICHES / f"{i}.json").exists():
            continue
        try:                                                    # réservation atomique : un seul agent l'obtient
            os.close(os.open(res / i, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError:
            continue
        fiche = {"id": i, "famille": t["famille"], "description": t["description"], "graine": t.get("graine", zlib.crc32(i.encode()) % 10000)}
        for k in ("zone", "catalogue"):
            if t.get(k):
                fiche[k] = t[k]
        fiche["parametres"] = {}
        ecrit(FICHES / f"{i}.json", fiche)
        print(f"TACHE {i}\nFiche créée : {FICHES / (i + '.json')}\nDescription : {t['description']}\n")
        print(gabarits.decrit(t["famille"]))
        print(f"\nRemplir \"parametres\" dans la fiche, puis : python tools/modele.py {i}")
        return
    print("PLUS DE TACHE libre dans la file.")


def abandon(i, raison):
    if not any(t["id"] == i for t in taches()) and not (FICHES / f"{i}.json").exists():
        sys.exit(f"Tâche inconnue : {i}")
    ABANDONS.mkdir(parents=True, exist_ok=True)
    (ABANDONS / f"{i}.txt").write_text(raison + "\n", encoding="utf-8")
    f = FICHES / f"{i}.json"
    if f.exists():                                              # la fiche ratée ne doit pas casser « --tout »
        os.replace(f, ABANDONS / f"{i}.json")
    print(f"Tâche {i} abandonnée : {raison}")


def etat_file():
    compte = {}
    for t in taches():
        e = etat(t)
        compte[e] = compte.get(e, 0) + 1
        extra = f" : {(ABANDONS / (t['id'] + '.txt')).read_text(encoding='utf-8').strip()}" if e == "abandonnée" else ""
        print(f"{t['id']:28s} {t['famille']:10s} {e}{extra}")
    print(", ".join(f"{n} {e}" for e, n in compte.items()) or "file vide")


def preparer_file():
    if not CATALOGUE.exists():
        sys.exit(f"Catalogue absent : {CATALOGUE}")
    liste = taches()
    connus = {t["id"] for t in liste}
    n = 0
    for nom, m in lit(CATALOGUE)["modeles"].items():
        i = f"cat_{nom}"
        if nom not in DU_CATALOGUE or i in connus or m.get("etat", "provisoire") != "provisoire":
            continue
        L, l, h = m["dim"]
        texte = f"{m.get('libelle') or nom.replace('_', ' ')} (catalogue « {nom} ») : environ {L} x {l} x {h} m (longueur x largeur x hauteur), matière {m['matiere']}. Décor de Louisiane, 1920-1926."
        liste.append(dict(id=i, famille=DU_CATALOGUE[nom], catalogue=nom, description=texte))
        n += 1
    ecrit(FILE, dict(note="File de tâches des modèles : une fiche par tâche dans data/modeles/fiches/. Voir docs/MODELES_CONSIGNE_HAIKU.md.", taches=liste))
    print(f"{n} tâche(s) ajoutée(s), {len(liste)} au total.")


# ------------------------------------------------------------------ planches de relecture
def planches():
    from PIL import Image, ImageDraw, ImageFont
    dossier = SORTIE / "planches"
    dossier.mkdir(parents=True, exist_ok=True)
    for f in dossier.glob("planche_*.png"):
        f.unlink()
    modeles = sorted(p.parent for p in SORTIE.glob("*/rapport.json"))
    try:
        police, gras = ImageFont.truetype("arial.ttf", 13), ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        police = gras = ImageFont.load_default()
    W, H, T = 400, 300, 92
    for k in range(0, len(modeles), 30):
        lot = modeles[k:k + 30]
        im = Image.new("RGB", (6 * W, ((len(lot) + 5) // 6) * (H + T)), (245, 243, 238))
        d = ImageDraw.Draw(im)
        for n, m in enumerate(lot):
            x, y = (n % 6) * W, (n // 6) * (H + T)
            rp = lit(m / "rapport.json")
            if (m / "vignette.png").exists():
                im.paste(Image.open(m / "vignette.png").convert("RGB").resize((W, H)), (x, y))
            man = lit(m / f"{rp['id']}.json") if (m / f"{rp['id']}.json").exists() else {}
            d.text((x + 6, y + H + 4), f"{rp['id']}  [{rp['famille']}]  {'OK' if rp['ok'] else 'ECHEC'}  {rp['triangles']} tri", font=gras, fill=(20, 110, 40) if rp["ok"] else (180, 30, 20))
            for j, ligne in enumerate(textwrap.wrap(man.get("description") or "", 62)[:4]):
                d.text((x + 6, y + H + 24 + j * 16), ligne, font=police, fill=(30, 30, 30))
            d.rectangle((x, y, x + W - 1, y + H + T - 1), outline=(170, 165, 155))
        chemin = dossier / f"planche_{k // 30 + 1:02d}.png"
        im.save(chemin)
        print("Planche :", chemin)


# ------------------------------------------------------------------ tout refaire
def tout(j, sans_assets, sans_kit):
    fiches = sorted(EXEMPLES.glob("*.json")) + sorted(FICHES.glob("*.json"))
    doubles = {f.stem for f in EXEMPLES.glob("*.json")} & {f.stem for f in FICHES.glob("*.json")}
    if doubles:
        sys.exit(f"Même id dans exemples et fiches : {sorted(doubles)}")
    echecs = []
    with ThreadPoolExecutor(j) as ex:
        for f, (ok, texte) in zip(fiches, ex.map(lambda f: construit(f, sans_assets), fiches)):
            print(texte, flush=True)
            if not ok:
                echecs.append(f.stem)
    if not sans_kit:
        cmd = [sys.executable, str(KIT / "kit_partdown.py")] + (["--sans-assets"] if sans_assets else [])
        if subprocess.run(cmd).returncode:
            echecs.append("kit_3dbuilds")
    planches()
    print(f"\n{len(fiches)} fiche(s) refaite(s) ; {len(echecs)} échec(s)" + (" : " + ", ".join(echecs) if echecs else ""))
    return 1 if echecs else 0


def main():
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("fiches", nargs="*")
    a.add_argument("--gabarits", nargs="?", const="", metavar="famille")
    a.add_argument("--suivante", action="store_true")
    a.add_argument("--abandon", nargs=2, metavar=("id", "raison"))
    a.add_argument("--file", action="store_true")
    a.add_argument("--preparer-file", action="store_true")
    a.add_argument("--planches", action="store_true")
    a.add_argument("--tout", action="store_true")
    a.add_argument("--sans-kit", action="store_true", help="avec --tout : sans le kit venu de 3D Builds")
    a.add_argument("--sans-assets", action="store_true", help="comme si le dossier assets/ était absent")
    a.add_argument("-j", type=int, default=2, help="constructions en parallèle avec --tout")
    o = a.parse_args()
    if o.gabarits is not None:
        if o.gabarits and o.gabarits not in gabarits.GABARITS:
            sys.exit(f"Famille inconnue : {o.gabarits}. Familles : {', '.join(gabarits.GABARITS)}")
        print(gabarits.decrit(o.gabarits or None))
    elif o.suivante:
        suivante()
    elif o.abandon:
        abandon(*o.abandon)
    elif o.file:
        etat_file()
    elif o.preparer_file:
        preparer_file()
    elif o.planches:
        planches()
    elif o.tout:
        sys.exit(tout(max(1, o.j), o.sans_assets, o.sans_kit))
    elif o.fiches:
        code = 0
        for n in o.fiches:
            ok, texte = construit(chemin_fiche(n), o.sans_assets)
            print(texte)
            code |= not ok
        sys.exit(code)
    else:
        a.print_help()


if __name__ == "__main__":
    main()
