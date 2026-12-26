#!/usr/bin/env python
"""Modèles du jeu à partir de fiches : une seule commande pour construire, vérifier et tout refaire.

    python tools/modele.py <id ou fiche.json> [...]     construit et vérifie (data/modeles/fiches/<id>.json)
    python tools/modele.py <id> -m "correction faite"   construit et enregistre une passe (4 passes au moins pour qu'une fiche soit finie)
    python tools/modele.py --gabarits [famille]         familles, ou paramètres d'une famille
    python tools/modele.py --suivante                   réserve la prochaine tâche de la file et crée sa fiche
    python tools/modele.py --abandon <id> "raison"      renonce à une tâche
    python tools/modele.py --file                       état de la file
    python tools/modele.py --preparer-file              ajoute à la file les modèles du catalogue couverts par un gabarit
    python tools/modele.py --planches                   planches de relecture par 30 (out/modeles/planches/)
    python tools/modele.py --tout [-j 2]                REFAIT TOUT depuis les sources du dépôt (fiches, exemples, kit 3D Builds, planches)

Sources (dans le dépôt) : data/modeles/fiches/, data/modeles/exemples/, data/modeles/file.json, tools/kit3d/.
Sorties (jetables, ignorées par git) : out/modeles/<id>/ ; images de chaque passe : out/modeles_passes/<id>/passe_N.png.
Liste des corrections de chaque passe (dans le dépôt) : data/modeles/passes/<id>.json.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
KIT = RACINE / "tools" / "kit3d"
DATA = RACINE / "data" / "modeles"
FICHES, EXEMPLES, ABANDONS, FILE = DATA / "fiches", DATA / "exemples", DATA / "abandons", DATA / "file.json"
SORTIE = RACINE / "out" / "modeles"
PASSES = DATA / "passes"
IMAGES = RACINE / "out" / "modeles_passes"        # hors de out/modeles, que chaque construction vide
MIN_PASSES = 4
CATALOGUE = RACINE / "data" / "carte" / "catalogue_modeles.json"
sys.path.insert(0, str(KIT))
import gabarits  # noqa: E402
import prises    # noqa: E402

REFERENTIEL = DATA / "interactions.json"
ENTETE = dict(note="Données d'entrée des gestes des objets manipulables, produites par tools/modele.py depuis les fiches. Ne pas modifier à la main.",
              reperes="Blender : mètres, z en haut ; points dans le repère de l'objet (origine : pivot du FBX, au sol). Unreal : cm, (100x, -100y, 100z), à vérifier au premier import. "
                      "Rotations en degrés autour des axes Blender. 30 images par seconde. Objet porté : bloc « porte », origine dans la main droite.",
              gestes=prises.GESTES, animations_existantes=[a for a in prises.ANIMS if a != "à créer"])

# famille de gabarit -> modèles du catalogue qu'elle sait faire
PAR_FAMILLE = {
    "shotgun": "shotgun",
    "maison": "maison cabane pilotis",
    "batiment": ("brique commerce entrepot hangar usine ecole public_ecole public_forge public_magasin_general public_magasin_de public_magasin "
             "public_armurier public_bureau_de_poste public_banque public_assurance public_comptoir public_buvette public_cantine public_salle "
             "public_relais public_atelier public_scierie public_halle public_table_d_ecaillage public_sechoirs_a public_abri_de_tonte "
             "public_fumoir public_glaciere public_gare public_halte_du_train public_debarcadere public_moulin public_bocard"),
    "grange": "grange",
    "manoir": "manoir",
    "eglise": "eglise_bois public_eglise public_chapelle",
    "foyer": "public_four feu_de_camp",
    "cheminee": "public_chaudieres cheminee",
    "pylone": "public_chevalement grue",
    "reservoir": "public_chateau_d_eau chateau_eau",
    "phare": "phare",
    "ruine": "ruine manquant_ruines_detaillees_colonnes_marches_voute",
    "tente": "tente",
    "tablier": ("pont_route pont_rail pont_sentier passerelle manquant_passerelle_suspendue "
             "manquant_passerelle_de_planches_sur_pieux_elements_repetables manquant_caillebotis_de_planches"),
    "quai": "quai ponton",
    "voie": "voie_ferree",
    "wagon": "wagon",
    "barque": "barque manquant_barque_a_clins manquant_barque_de_peche",
    "bateau": ("bac manquant_bac_a_cable manquant_bac_a_la_perche manquant_bac_a_vapeur_1920 flottante coque manquant_coque_sur_cale_et_madriers "
             "manquant_epave_de_bois"),
    "charrette": "charrette manquant_charrette_a_mule",
    "vehicule": "voiture camion",
    "tramway": "tramway",
    "caleche": "caleche",
    "cloture": "cloture_planches",
    "meuble": "petit_meuble",
    "tonneau": "tonneau",
    "caisse": "caisse",
    "vitre": "vitre",
    "recipient": "lanterne pot bocal vaisselle bouteille",
    "menage": "manquant_jouets_de_1920",
    "tas": ("bois_empile sac manquant_balle_de_coton_cerclee_sacs_regimes_de_bananes manquant_tas_de_charbon_et_ferraille "
             "manquant_cairn_3_tailles manquant_paille_de_canne"),
    "puits": "puits",
    "sechoir": "filet_sechoir manquant_linge_etendu_vent",
    "tombe": "tombe",
    "outil": "outil",
    "enseigne": "panneau",
    "indicateur": "manquant_poteau_indicateur_a_planchettes",
    "poulailler": "manquant_poulailler_citerne_de_bois_baquet_a_lessive",
}
DU_CATALOGUE = {nom: famille for famille, noms in PAR_FAMILLE.items() for nom in noms.split()}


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


def construit(chemin, sans_assets=False, note=None):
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
    if dossier.exists():                                        # "pret/" (livrables de tools/kit3d/pret.py) est gardé
        for x in dossier.iterdir():
            if x.name != "pret":
                shutil.rmtree(x) if x.is_dir() else x.unlink()
    dossier.mkdir(parents=True, exist_ok=True)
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
    if rp["ok"] and chemin.parent in (FICHES, EXEMPLES):
        inscrit(chemin, fiche, dossier)
    L = [f"{'OK' if rp['ok'] else 'ECHEC'} {rp['id']} ({rp['famille']}) : {' x '.join(f'{d:.2f}' for d in rp['dims'])} m, {rp['triangles']} triangles"
         + (f", {rp['morceaux']} morceaux" if rp["morceaux"] else "")]
    L += [f"  - {e}" for e in rp["erreurs"]] + [f"  (avertissement) {a}" for a in rp["avertissements"]]
    L.append(f"  vignette : {dossier / 'vignette.png'}")
    if (dossier / "vues.png").exists():
        L.append(f"  vues (deux côtés et gros plan, à regarder à chaque passe) : {dossier / 'vues.png'}")
    if rp["ok"] and chemin.parent == FICHES:
        L.append("  " + passe(fiche, dossier, note))
    return rp["ok"], "\n".join(L)


# ------------------------------------------------------------------ passes (itérations)
def passes(i):
    f = PASSES / f"{i}.json"
    return lit(f)["passes"] if f.exists() else []


def passe(fiche, dossier, note):
    """Enregistre une passe si le modèle a changé et que la correction est dite. Rend la phrase à afficher."""
    i = fiche["id"]
    man = lit(dossier / f"{i}.json")
    trace = hashlib.sha1(json.dumps([fiche.get("parametres"), fiche.get("graine"), man["triangles"], man["bornes"], sorted(man["matieres"])], sort_keys=True).encode()).hexdigest()[:12]
    L = passes(i)
    etat_ = lambda n: f"FINIE ({n} passes)" if n >= MIN_PASSES else f"PAS FINIE : {n} passe(s) sur {MIN_PASSES}"
    if any(p["trace"] == trace for p in L):
        return f"Passe non comptée (modèle identique à une passe déjà faite). {etat_(len(L))}."
    if L and not note:
        return f"Passe non comptée : redire la commande avec -m \"ce qui a été corrigé\". {etat_(len(L))}."
    n = len(L) + 1
    dst = IMAGES / i
    dst.mkdir(parents=True, exist_ok=True)
    if (dossier / "vues.png").exists():
        shutil.copyfile(dossier / "vues.png", dst / f"passe_{n}.png")
    L.append(dict(passe=n, corrections=note or "première construction", trace=trace, triangles=man["triangles"], parametres=fiche.get("parametres")))
    ecrit(PASSES / f"{i}.json", dict(id=i, passes=L))
    return f"Passe {n} enregistrée. {etat_(n)}."


# ------------------------------------------------------------------ référentiel des gestes d'objets
def inscrit(chemin, fiche, dossier):
    """Met à jour l'entrée de la fiche dans data/modeles/interactions.json (verrou : plusieurs agents en parallèle)."""
    if fiche["id"].startswith("secteur_"):                     # secteur d'essai : entrée écrite par blender/objets_gestes.py (GLB, parties mobiles, gestes)
        return
    man = lit(dossier / f"{fiche['id']}.json")
    entree = man.get("interaction")
    if entree:
        genre = fiche.get("parametres", {}).get("genre")
        entree = dict(famille=fiche["famille"], **({"genre": genre} if genre else {}), fiche=Path(chemin).relative_to(RACINE).as_posix(),
                      fbx=man["fbx"], dimensions_m=man["dims"], **entree)
    verrou = SORTIE / "interactions.verrou"
    for _ in range(600):
        try:
            os.close(os.open(verrou, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except (FileExistsError, PermissionError):
            if verrou.exists() and time.time() - verrou.stat().st_mtime > 60:     # verrou abandonné par un programme arrêté
                verrou.unlink(missing_ok=True)
            time.sleep(0.2)
    else:
        print(f"ATTENTION : référentiel des gestes occupé, entrée de {fiche['id']} non écrite (relancer la fiche).")
        return
    try:
        objets = lit(REFERENTIEL)["objets"] if REFERENTIEL.exists() else {}
        if entree:
            objets[fiche["id"]] = entree
        elif objets.pop(fiche["id"], None) is None:
            return
        ecrit(REFERENTIEL, dict(ENTETE, objets=dict(sorted(objets.items()))))
    finally:
        verrou.unlink(missing_ok=True)


def elague(ids):
    """Retire du référentiel les objets dont la fiche n'existe plus."""
    if REFERENTIEL.exists():
        d = lit(REFERENTIEL)
        ecrit(REFERENTIEL, dict(ENTETE, objets={k: v for k, v in d["objets"].items() if k in ids}))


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
            if not lit(rp)["ok"]:
                return "en échec"
            n = len(passes(i))
            return "finie" if n >= MIN_PASSES else f"à itérer ({n}/{MIN_PASSES})"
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
        if t.get("interaction"):
            fiche["interaction"] = t["interaction"]
        ecrit(FICHES / f"{i}.json", fiche)
        print(f"TACHE {i}\nFiche créée : {FICHES / (i + '.json')}\nDescription : {t['description']}\n")
        print(gabarits.decrit(t["famille"]))
        if t["famille"] in prises.FAMILLES or t["famille"] in prises.RECENTREES:
            print("\nObjet manipulable : les points de prise sont calculés seuls. Bloc « interaction » facultatif (voir la consigne).")
        print(f"\nRemplir \"parametres\" dans la fiche, puis : python tools/modele.py {i}")
        print(f"Au moins {MIN_PASSES} passes : regarder vues.png, corriger, relancer avec -m \"correction\" jusqu'à « FINIE ».")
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
    servis = {t.get("catalogue") for t in liste}
    n = 0
    for nom, m in lit(CATALOGUE)["modeles"].items():
        i = f"cat_{nom}"
        if nom not in DU_CATALOGUE or i in connus or nom in servis or m.get("etat", "provisoire") != "provisoire":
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
    elague({f.stem for f in fiches})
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
    a.add_argument("-m", "--note", help="correction apportée depuis la passe précédente (enregistre une passe)")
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
            ok, texte = construit(chemin_fiche(n), o.sans_assets, o.note)
            print(texte)
            code |= not ok
        sys.exit(code)
    else:
        a.print_help()


if __name__ == "__main__":
    main()
