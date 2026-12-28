"""Import unique et incrémental des quartiers dans la grande carte L_Monde, par étapes nommées, reprenable.

    python tools/import_monde.py --a-blanc                      # ce qui serait fait, pourquoi, durée : rien n'est écrit ni lancé
    python tools/import_monde.py --zones garden,fleuve,monts,bayou
    python tools/import_monde.py --zones garden,bayou --depuis matieres      # ou --etapes matieres,maillages
    python tools/import_monde.py --retour C:/Sauvegardes/CityGame/avant_import_<date> --oui

--zones : les lots prêts (défaut : les quatre). --refaire : ignorer les empreintes des étapes demandées. --mailles-bayou a,b :
maillages du bayou changés en plus de la liste ci-dessous. --ignorer compilation : passer un contrôle préalable (à ses risques).
--nouvelle-sauvegarde : ne pas reprendre la précédente. --attente n : minutes d'attente des verrous (défaut 10).

Étapes : verifications, captures_avant, sauvegarde, garden_export, carte, donnees, vues, raccords, zones, socle_export,
matieres, maillages, niveaux, monde, controles, captures. Une étape qui échoue arrête tout ; relancer la même commande reprend
(état : out/import_monde/etat.json, journaux : out/import_monde/journaux/). Aucune étape ne réimporte la ville.
Avant la première écriture, tout ce qui sera modifié est copié dans C:/Sauvegardes/CityGame/ avec ses empreintes ;
--retour remet cet état (ce qui est plus récent est mis de côté dans la sauvegarde, rien n'est effacé).
"""
import argparse
import contextlib
import ctypes
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import secteurs                                            # noqa: E402
from commun import catalogue, secteur                      # noqa: E402
from commun.chemins import BLENDER, EDITEUR_CMD, RACINE    # noqa: E402

PROJET = RACINE / "unreal" / "VieuxCarre"
CONTENU = PROJET / "Content"
DATA = PROJET / "Data"
SORTIE = RACINE / "out" / "import_monde"
ETAT_F = SORTIE / "etat.json"
JOURNAUX = SORTIE / "journaux"
VERROUS = RACINE / "out" / "verrous"
SAUVEGARDES = Path("C:/Sauvegardes/CityGame")
SOCLE = RACINE / "out" / "carte" / "socle"
LOT_FLEUVE = RACINE / "out" / "migration" / "m5_fleuve"
LOT_MONTS = RACINE / "out" / "migration" / "m5_monts"
PY = [sys.executable, "-X", "utf8", "-B"]

ZONES = ("garden", "fleuve", "monts", "bayou")
ETAPES = ("verifications", "captures_avant", "sauvegarde", "garden_export", "carte", "donnees", "vues", "raccords", "zones", "socle_export",
          "matieres", "maillages", "niveaux", "monde", "controles", "captures")
SCRIPT = {"bayou": "bayou.py", "fleuve": "fleuve.py", "monts": "montagne.py", "garden": "garden.py"}
CLE = {"garden": "garden", "fleuve": "fleuve", "monts": "montagne", "bayou": "bayou"}          # clé des fiches de secteur
CARTE_A_PART = {"garden": "garden", "fleuve": "fleuve", "monts": "montagne", "bayou": "bayou"}     # noms de capture.py
GD_MAILLES = ["gd_rue", "gd_herbe_loin", "gd_monde_sols", "gd_monde_ferronnerie"] + ["gd_monde_jardins_" + k for k in "nsoe"]
NIVEAU_BAYOU = ("sol_", "eau", "village_", "pont", "passerelle", "chapelle", "tombes", "sucrerie", "epave", "cabane")   # posés par bayou.py
GD_MATIERES = ["gd_terre_chemin", "gd_gravier", "gd_orniere", "gd_terre_potager", "gd_caillou"]
# maîtres qui lisent la place du quartier (repere_zone.py) : sans les refaire, ni collection MPC ni matières justes dans L_Monde
FORCER = {"fleuve": "M_FSol,M_FRoute,M_FFleuve,M_FCanne,M_FCouchant",
          "monts": ",".join("M_M" + n for n in "Sol Tex Uni Flamme Vitre Feuillage Aiguille Plante Herbe Loin Lac Riviere Mousse Morte".split())}
MPC = {"fleuve": CONTENU / "Fleuve/Materiaux/MPC_Fleuve.uasset", "monts": CONTENU / "Montagne/Materiaux/MPC_Montagne.uasset"}
# secondes par maillage, d'après les journaux (voir SOURCE)
PAR_MAILLE = {"fleuve": 5.2, "monts": 3.0, "bayou": 5.0, "socle": 4.6}
SOURCE = {"fleuve": "out/fleuve/tranches.log (178 maillages en 925 s)", "monts": "out/montagne/import*.log (115 en 345 s)",
          "bayou": "sans journal : pris comme le fleuve", "socle": "journaux du socle (40 maillages en 184 s)"}
DEMARRAGE = 60          # s, ouverture d'une session Unreal sans fenêtre (journaux : « commandlet took » plus le chargement)


class Echec(Exception):
    pass


# ---------------------------------------------------------------- petits outils
def lire(f, defaut=None):
    f = Path(f)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


def ecrire(f, texte):
    f = Path(f)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_bytes(texte.encode("utf-8"))
    os.replace(tmp, f)


def sha(f):
    h = hashlib.sha1()
    with open(f, "rb") as s:
        for b in iter(lambda: s.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def pareil(a, b):
    return b.exists() and a.stat().st_size == b.stat().st_size and sha(a) == sha(b)


def empreinte(*fichiers, contenu=True):
    h = hashlib.sha1()
    for f in sorted(Path(x) for x in fichiers):
        h.update(str(f).encode())
        if f.exists():
            h.update(sha(f).encode() if contenu else ("%d %d" % (f.stat().st_size, f.stat().st_mtime_ns)).encode())
    return h.hexdigest()[:16]


def fichiers(base):
    base = Path(base)
    if base.is_file():
        return [base]
    return [Path(d) / n for d, _, noms in os.walk(base) for n in noms] if base.is_dir() else []


def go(octets):
    return "%.1f Go" % (octets / 2 ** 30)


def duree(s):
    return "%d s" % s if s < 90 else "%d min" % round(s / 60)


# ---------------------------------------------------------------- verrous et processus
@contextlib.contextmanager
def verrous(noms, attente):
    pris = []
    if noms:
        VERROUS.mkdir(parents=True, exist_ok=True)
        fin = time.time() + 60 * attente
        while True:                                       # tous ou aucun ; ne retire jamais celui d'un autre
            for n in noms:
                try:
                    (VERROUS / n).mkdir()
                    pris.append(VERROUS / n)
                except FileExistsError:
                    break
            if len(pris) == len(noms):
                break
            for v in pris:
                v.rmdir()
            pris = []
            if time.time() > fin:
                raise Echec("verrou pris depuis plus de %d min (%s dans %s) : une autre session tourne, ou un verrou est resté" % (attente, ", ".join(noms), VERROUS))
            time.sleep(5)
    try:
        yield
    finally:
        for v in pris:
            v.rmdir()


def lance(cmd, journal, env=None, limite=2700):
    """Lance un programme, journal dans un fichier ; au-delà de la limite, arrête ce processus (et ses enfants) seulement."""
    env = env or environnement()
    journal.parent.mkdir(parents=True, exist_ok=True)
    with open(journal, "w", encoding="utf-8", errors="replace") as j:
        p = subprocess.Popen([str(c) for c in cmd], cwd=RACINE, env=env, stdout=j, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            return p.wait(limite)
        except BaseException as e:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
            if isinstance(e, subprocess.TimeoutExpired):
                raise Echec("pas fini après %s, arrêté. Journal : %s" % (duree(limite), journal))
            raise


def environnement(**vc):
    """L'environnement sans aucune variable VC_* héritée (hors chemins) : une liste VC_FORCER_MAT ne passe pas d'une session à l'autre."""
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith("VC_") or k.upper() in ("VC_RACINE", "VC_UNREAL", "VC_BLENDER")}
    e.update({k: str(v) for k, v in vc.items()})
    return e


def queue(journal, n=12):
    return "\n".join(journal.read_text(encoding="utf-8", errors="replace").splitlines()[-n:])


def programme(nom, cmd, env=None, limite=2700):
    journal = JOURNAUX / (time.strftime("%H%M%S_") + nom + ".log")
    code = lance(cmd, journal, env, limite)
    if code:
        raise Echec("code %d. Journal : %s\n%s" % (code, journal, queue(journal)))
    return journal


def prise_de_vues(nom, cmd):
    """capture.py et socle_vues.py prennent les verrous eux-mêmes, sans limite d'attente : on vérifie d'abord qu'ils sont libres, et
    si on doit les arrêter on rend ceux qu'ils ont laissés."""
    with verrous(("verrou_ue", "verrou"), 10):
        pass
    debut = time.time()
    try:
        programme(nom, cmd, limite=1500)
    except Echec as e:
        if "arrêté" in str(e) and not any(p.lower().startswith("unrealeditor") for p in processus()):
            for n in ("verrou_ue", "verrou"):
                if (VERROUS / n).exists() and (VERROUS / n).stat().st_mtime >= debut - 1:
                    (VERROUS / n).rmdir()
        raise


def unreal(nom, script, attendus, supplements=(), **vc):
    """Une session Unreal sans fenêtre ni boîte de dialogue ; réussie si le journal montre les marques attendues et aucune erreur Python."""
    journal = JOURNAUX / (time.strftime("%H%M%S_") + nom + ".log")
    code = lance([EDITEUR_CMD, PROJET / "VieuxCarre.uproject", "-run=pythonscript", "-script=" + (PROJET.parent / "scripts" / script).as_posix(),
                  "-AllowCommandletRendering", "-unattended", "-nosplash", "-nopause", "-stdout", "-UTF8Output", *supplements], journal, environnement(**vc))
    texte = journal.read_text(encoding="utf-8", errors="replace")
    erreurs = [x for x in texte.splitlines() if re.search(r"Traceback \(most recent|LogPython: Error|Failed to compile Material|\[socle\] ÉCHEC", x)]
    manque = [m for m in attendus if m not in texte]
    if erreurs or manque:
        raise Echec("session %s (code %d)%s. Journal : %s\n%s" % (nom, code, " : marque absente « %s »" % "», « ".join(manque) if manque else "",
                                                               journal, "\n".join(erreurs[:12]) or queue(journal)))
    if code:
        print("    attention : code de sortie %d malgré les marques attendues (%s)" % (code, journal))
    return texte


# ---------------------------------------------------------------- copies préparées par les lots
def copies_meshes(lot, dest, prefixes, retires=()):
    """(à copier, à mettre de côté, empreintes fusionnées) entre l'export d'un lot et out/<zone>/ue. Seuls les maillages dont
    l'empreinte de géométrie change sont copiés : les autres gardent leur date et ne sont pas réimportés."""
    es, ed = lire(lot / "empreintes.json", {}), lire(dest / "empreintes.json", {})
    if not es:                                            # lot pas exporté : ne surtout rien écarter
        return [], [], ed
    copier = [(lot / "fbx" / (n + ".fbx"), dest / "fbx" / (n + ".fbx")) for n in sorted(es)
              if n not in retires and (lot / "fbx" / (n + ".fbx")).exists() and (es[n] != ed.get(n) or not (dest / "fbx" / (n + ".fbx")).exists())]
    perimes = [f for f in sorted((dest / "fbx").glob("*.fbx")) if f.stem in retires or (f.stem.startswith(prefixes) and f.stem not in es)]
    fusion = {k: v for k, v in {**ed, **es}.items() if k not in retires and k not in {f.stem for f in perimes}}
    return copier, perimes, fusion


def differents(src, dst):
    return [(f, dst / f.relative_to(src)) for f in fichiers(src) if not pareil(f, dst / f.relative_to(src))] if src.is_dir() else []


def lot_donnees(zone):
    """Tout ce que le lot apporte : {"copier": [(source, destination)], "ecarter": [fichiers], "textes": {destination: texte}}.
    Le résultat d'atelier (plat.json, lots binaires) va dans out/secteurs/<cle>/, d'où tools/secteurs.py fait la fiche ; vues et grille dans Data/."""
    r = {"copier": [], "ecarter": [], "textes": {}}
    if zone == "fleuve":
        src, ue, data, atelier = LOT_FLEUVE / "ue", RACINE / "out/fleuve/ue", DATA / "fleuve", secteur.atelier("fleuve")
        r["copier"] = [(LOT_FLEUVE / n, d) for n, d in (("fleuve.json", atelier / "plat.json"), ("grille.bin", data / "grille.bin"), ("vues.json", data / "vues.json"))
                       if (LOT_FLEUVE / n).exists() and not pareil(LOT_FLEUVE / n, d)]
        copier, r["ecarter"], fusion = copies_meshes(src, ue, ("fv_sol_", "fv_route", "fv_eau"), ("fv_sol_loin",))
    elif zone == "monts":
        src, ue, data = LOT_MONTS / "sortie" / "ue", RACINE / "out/montagne/ue", DATA / "montagne"
        atelier, lot = secteur.atelier("montagne"), LOT_MONTS / "sortie" / "Data"

        def place(f):
            rel = f.relative_to(lot)
            return atelier / "plat.json" if rel.as_posix() == "montagne.json" else (atelier if rel.parts[0] in ("inst", "inst_monde") else data) / rel
        r["copier"] = [(f, place(f)) for f in fichiers(lot) if not pareil(f, place(f))] + differents(LOT_MONTS / "sortie" / "plan", RACINE / "out/montagne/plan")
        neufs = {f.name for f in (LOT_MONTS / "sortie/Data/inst").glob("*.bin")}
        copier, r["ecarter"], fusion = copies_meshes(src, ue, ("mt_sol_", "mt_eau"))
        r["ecarter"] += [f for f in (atelier / "inst").glob("*.bin") if neufs and f.name not in neufs]
        restent = set(lire(src / "empreintes.json", {}))        # le socle pose tout SM_mt_sol_* et SM_mt_eau_* présent : les périmés s'en vont aussi
        r["ecarter"] += [f for f in sorted((CONTENU / "Montagne/Maillages").glob("SM_mt_*.uasset"))
                         if restent and f.stem[3:].startswith(("mt_sol_", "mt_eau")) and f.stem[3:] not in restent]
    else:
        return r
    r["copier"] += copier + differents(src / "toiles", ue / "toiles") + differents(src / "sons", ue / "sons")
    if (src / "matieres.json").exists():                  # les chemins de textures du lot suivent la copie
        t = (src / "matieres.json").read_text(encoding="utf-8")
        for a, b in ((json.dumps(str(src))[1:-1], json.dumps(str(ue))[1:-1]), (src.as_posix(), ue.as_posix())):
            t = t.replace(a, b)
        if not (ue / "matieres.json").exists() or (ue / "matieres.json").read_text(encoding="utf-8") != t:
            r["textes"][ue / "matieres.json"] = t
    if fusion != lire(ue / "empreintes.json", {}):
        r["textes"][ue / "empreintes.json"] = json.dumps(fusion, indent=0)          # en dernier : reprise sûre après coupure
    return r


FICHE = {"fleuve": ("12_route_du_fleuve", "route", LOT_FLEUVE / "zone_12.json"),
         "monts": ("04_monts_de_la_brume", "lac_aux_corbeaux", LOT_MONTS / "zone_04.json")}


def echelle_monts():
    m = re.search(r"^ECHELLE_SOL = (\d+)", (RACINE / "tools/montagne_plan.py").read_text(encoding="utf-8"), re.M)
    return int(m[1]) if m else 1


def place_du_lot(zone):
    """La place du quartier d'après le lot : sa fiche zone_NN.json, sinon son place.json."""
    _, secteur, fiche = FICHE[zone]
    if fiche.exists():
        return next((s["place"] for s in lire(fiche)["secteurs"] if s["id"] == secteur and isinstance(s["place"], dict)), None)
    j = lire((LOT_FLEUVE if zone == "fleuve" else LOT_MONTS) / "place.json")
    if not j:
        return None
    p = dict(j.get("place", j))
    if zone == "monts" and echelle_monts() > 1:          # la grille des monts est en pas de 2 cm
        p.setdefault("sol_echelle", echelle_monts())
    return p


def fiche_avec_place(zone):
    """(fiche du projet, nouveau texte) tant que le secteur n'y est pas posé ; une fiche déjà posée est gardée (elle fait foi)."""
    dossier, secteur, du_lot = FICHE[zone]
    place = place_du_lot(zone)
    if not place:
        return None
    f = RACINE / "monde/zones" / dossier / "zone.json"
    brut = f.read_bytes().decode("utf-8")
    s = next(x for x in json.loads(brut)["secteurs"] if x["id"] == secteur)
    if isinstance(s["place"], dict):
        if s["place"] != place:
            print("    attention : %s porte déjà une autre place que celle du lot ; la fiche est gardée" % f.relative_to(RACINE))
        return None
    if du_lot.exists():
        return f, du_lot.read_bytes().decode("utf-8")
    debut = brut.index('"id": "%s"' % secteur)
    m = re.compile(r'"place": null').search(brut, debut)
    if not m:
        raise Echec("%s : « place » du secteur %s introuvable" % (f, secteur))
    cle = "" if s.get("cle_unreal") else '"cle_unreal": %s,\n   ' % json.dumps({"fleuve": "fleuve", "monts": "montagne"}[zone])
    t = brut[:m.start()] + cle + '"place": ' + json.dumps(place, ensure_ascii=False) + brut[m.end():]
    neuf = t[:debut] + t[debut:].replace('"etat": "à part"', '"etat": "posé"', 1)
    json.loads(neuf)
    return f, neuf


# ---------------------------------------------------------------- calage du fleuve sur la carte, et ses vues
def ecart_calage():
    """Champs du calage du lot qui ne correspondent plus à la carte actuelle (refait en mémoire, environ 5 s)."""
    import numpy as np
    import fleuve_carte
    with tempfile.TemporaryDirectory() as d:
        fleuve_carte.calculer(Path(d))
        with np.load(Path(d) / "calage.npz") as a, np.load(LOT_FLEUVE / "calage.npz") as b:
            return [k for k in b.files if k not in a.files or a[k].shape != b[k].shape or
                    (b[k].dtype.kind in "fiu" and float(np.nanmax(np.abs(a[k].astype(float) - b[k]))) > 0.05)]


def deplace_vues(f):
    """Les vues de Data/fleuve/vues.json suivent la composition calée (même règle que out/migration/m5_fleuve/vues_blender.py) :
    une vue d'un lieu suit le lieu, les autres la route ; la hauteur au-dessus du sol est gardée."""
    import numpy as np
    import fleuve_plan as PL
    avant = dict(PL.S)
    PL.adapter(LOT_FLEUVE)
    with np.load(RACINE / "out/fleuve/plan/terrain.npz") as a, np.load(LOT_FLEUVE / "terrain.npz") as b:
        t0, t1 = a["z"], b["z"]

    def sol(t, x, y):
        i, j = min(max(y - PL.Y0, 0), t.shape[0] - 1.001), min(max(x - PL.X0, 0), t.shape[1] - 1.001)
        a, b = int(i), int(j)
        u, v = i - a, j - b
        return float((t[a, b] * (1 - v) + t[a, b + 1] * v) * (1 - u) + (t[a + 1, b] * (1 - v) + t[a + 1, b + 1] * v) * u)
    lieux = {"02": "magasin", "16": "magasin", "20": "magasin", "06": "maison", "07": "maison", "08": "maison", "15": "maison", "18": "maison",
             "09": "sucrerie", "10": "sucrerie", "11": "cases", "12": "cimetiere"}
    vues = []
    for v in lire(f)["vues"]:
        x, y, z = v["p"]
        lieu = lieux.get(v["nom"][:2])
        y2 = y + PL.S[lieu][1] - avant[lieu][1] if lieu else PL.depl(x, y)
        cap = v["cap"]
        if v["nom"].startswith(("01", "03", "04", "17", "19")):      # le long de la route : tournent avec elle
            pente = lambda r: math.degrees(math.atan2(float(r(x + 20)) - float(r(x - 20)), 40))
            cap += pente(PL.route) - pente(PL.route_a_part)
        vues.append(dict(v, p=[x, round(y2, 2), round(sol(t1, x, y2) + z - sol(t0, x, y), 2)], cap=round(cap, 1)))
    ecrire(f, '{"cale": true, "vues": [\n' + ",\n".join(" " + json.dumps(v, ensure_ascii=False) for v in vues) + "\n]}\n")


# ---------------------------------------------------------------- ce qui reste à importer
def fiche_a_ecrire(zone):
    """La fiche du secteur (ou la copie du jeu) ne correspond plus au résultat de son atelier."""
    try:
        return CLE[zone] in secteur.secteurs() and secteurs.a_ecrire(CLE[zone])
    except SystemExit as e:                               # objet absent du catalogue, lot binaire manquant
        raise Echec(str(e))


def en_attente(zone, simules=()):
    ue, sm = {"fleuve": (RACINE / "out/fleuve/ue", CONTENU / "Fleuve/Maillages"), "monts": (RACINE / "out/montagne/ue", CONTENU / "Montagne/Maillages")}[zone]
    vus = lire(ue / "importes.json", {})
    reste = set(simules)
    for f in (ue / "fbx").glob("*.fbx"):                  # même signature que fleuve.py et montagne.py
        sig = [f.stat().st_size, int(f.stat().st_mtime)] + (["uv32"] if zone == "monts" and f.stem.startswith("mt_eau") else [])
        if vus.get(f.stem) != sig or not (sm / ("SM_%s.uasset" % f.stem)).exists():
            reste.add(f.stem)
    return sorted(reste - ({"fv_sol_loin"} if zone == "fleuve" else set()))


def mailles_bayou(c):
    """Maillages du bayou et du Garden District à importer : les absents, et les changés que les lots annoncent."""
    voulus = set(c.args.mailles_bayou) | (set(GD_MAILLES) if "garden" in c.zones else set()) | ({"nappe_carte"} if "bayou" in c.zones else set())
    if not {"garden", "bayou"} & set(c.zones):
        voulus = set(c.args.mailles_bayou)
    fbx, sm, faits = RACINE / "out/bayou/ue/fbx", CONTENU / "Bayou/Maillages", c.etat.get("mailles_bayou", {})
    presents = {f.stem: f for f in fbx.glob("*.fbx")}
    if {"garden", "bayou"} & set(c.zones):
        voulus |= {n for n in presents if not (sm / ("SM_%s.uasset" % n)).exists()}
    res = []
    for n in sorted(voulus):
        if n not in presents:
            res.append(n)                                 # pas encore exporté (garden_export) ou oublié : contrôlé à l'exécution
        elif not (sm / ("SM_%s.uasset" % n)).exists() or faits.get(n) != empreinte(presents[n], contenu=False):
            res.append(n)
    return res


def blocs_touches(c):
    """Estimation des blocs du socle à refaire avant l'export : ceux que touchent les zones choisies."""
    man = lire(SOCLE / "manifeste.json", {"blocs": {}})
    R = man.get("repere")
    if not R:
        return 0
    ids = set()
    places = []
    for z in c.zones:
        if z == "garden":
            s = lire(RACINE / "monde/zones/13_garden_district/zone.json")["secteurs"][0]
            places.append(s["place"])
        elif z in FICHE and place_du_lot(z):
            places.append(place_du_lot(z))
        elif z == "bayou":
            a = lire(RACINE / "out/migration/m6_m7/avant/change_a_blanc.json", {})
            ids |= set(a) if isinstance(a, (dict, list)) else set()
    ct, st = math.cos(R["theta"]), math.sin(R["theta"])
    for P in places:
        ca, sa = math.cos(math.radians(P["cap"])), math.sin(math.radians(P["cap"]))
        x0, y0, x1, y1 = P["emprise"]
        m = P["fondu"]
        pts = []
        for x, y in ((x0 - m, y0 - m), (x1 + m, y0 - m), (x1 + m, y1 + m), (x0 - m, y1 + m)):
            u, v = P["u"] + x * ca - y * sa - R["c_ville"][0], P["v"] + x * sa + y * ca - R["c_ville"][1]
            pts.append((R["c_carte"][0] + u * ct - v * st, R["c_carte"][1] + u * st + v * ct))
        bx0, by0, bx1, by1 = min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)
        ids |= {i for i, b in man["blocs"].items() if b["boite"][0] < bx1 and b["boite"][2] > bx0 and b["boite"][1] < by1 and b["boite"][3] > by0}
    return len(ids)


def socle_en_attente():
    memo, etat = lire(SOCLE / "maillages.json", {}), lire(SOCLE / "ue_etat.json", {"maillages": {}})
    return sum(1 for k, v in memo.items() if etat["maillages"].get(k) != v["empreinte"])


# ---------------------------------------------------------------- contrôles préalables
def processus():
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace")
    return [x.split('","')[0].strip('"') for x in r.stdout.splitlines() if x]


def compilation_en_retard():
    """Modules dont la DLL est plus ancienne qu'un de ses .cpp ou qu'un en-tête du projet qu'ils incluent (directement ou non)."""
    modules = [(PROJET / "Source/VieuxCarre", PROJET / "Binaries/Win64")] + [(m, m.parents[1] / "Binaries/Win64") for m in PROJET.glob("Plugins/*/Source/*") if m.is_dir()]
    par_module = {src: [f for f in fichiers(src) if f.suffix in (".cpp", ".h", ".inl", ".cs")] for src, _ in modules}
    entetes = {f.name: f for L in par_module.values() for f in L if f.suffix in (".h", ".inl")}
    res = []
    for src, binaires in modules:
        a_voir, vus = [f for f in par_module[src] if f.suffix in (".cpp", ".cs")], set()
        while a_voir:
            f = a_voir.pop()
            if f in vus:
                continue
            vus.add(f)
            for nom in re.findall(r'^\s*#\s*include\s+"([^"]+)"', f.read_text(encoding="utf-8", errors="replace"), re.M):
                nom = nom.rsplit("/", 1)[-1]
                if nom in entetes:
                    a_voir.append(entetes[nom])
        dll = binaires / ("UnrealEditor-%s.dll" % src.name)
        if vus and (not dll.exists() or dll.stat().st_mtime < max(f.stat().st_mtime for f in vus)):
            res.append(src.name)
    return res


def socle_lit_la_grille(P):
    """Essai de tools/socle_export.py sur une grille d'épreuve : l'origine de la grille doit être le coin de l'emprise."""
    import numpy as np
    import socle_export

    class Faux:
        def local_zone(self, Z, x, y):
            return x, y
    g = np.arange(400, dtype=np.float32).reshape(20, 20)
    x0, y0 = P["emprise"][:2]
    Z = {"z": 0.0, "emprise": [x0, y0, x0 + 19, y0 + 19], "grille": (g, 1.0)}
    h = socle_export.Socle.sol_zone(Faux(), Z, np.array([x0 + 3.0]), np.array([y0 + 2.0]))
    return abs(float(h[0]) - float(g[2, 3])) < 1e-3


def problemes(c):
    """Liste de (contrôle, phrase) : vide si tout est prêt."""
    res = []
    libre_c, libre_e = shutil.disk_usage("C:/").free, shutil.disk_usage(RACINE.anchor).free
    besoin = 2 * sum(taille(x)[0] for x in elements(c.zones)) + 10 * 2 ** 30
    if libre_c < besoin:
        res.append(("disque", "C: %s libres, il en faut %s" % (go(libre_c), go(besoin))))
    if libre_e < 15 * 2 ** 30:
        res.append(("disque", "%s %s libres, il en faut 15 Go" % (RACINE.anchor, go(libre_e))))

    class Memoire(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("charge", ctypes.c_ulong)] + [(a, ctypes.c_ulonglong) for a in "tp ap tf af tv av ax".split()]
    m = Memoire()
    m.n = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    if m.ap < 12 * 2 ** 30:
        res.append(("memoire", "%s de mémoire disponible, il en faut 12 Go" % go(m.ap)))
    ouverts = sorted({p for p in processus() if p.lower().startswith("unrealeditor")})
    if ouverts:
        res.append(("editeur", "Unreal est ouvert (%s) : le fermer" % ", ".join(ouverts)))
    for n in ("verrou_ue", "verrou"):
        if (VERROUS / n).exists():
            res.append(("verrou", "%s est pris" % n))
    if not EDITEUR_CMD.exists() or not Path(BLENDER).exists():
        res.append(("programmes", "Unreal ou Blender introuvable (%s, %s)" % (EDITEUR_CMD, BLENDER)))
    r = compilation_en_retard()
    if r:
        res.append(("compilation", "modules dont les sources sont plus récentes que la DLL : %s (compiler d'abord)" % ", ".join(r)))
    s = subprocess.run(PY + ["tools/structure.py"], cwd=RACINE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if s.returncode:
        res.append(("structure", "tools/structure.py : " + " ; ".join(x.strip() for x in s.stdout.splitlines()[-6:])))
    # ---- les lots
    attendus = {"fleuve": [LOT_FLEUVE / n for n in ("zone_12.json", "fleuve.json", "grille.bin", "calage.npz", "terrain.npz", "ue/matieres.json",
                                                    "ue/empreintes.json", "ue/fbx")] + [RACINE / "out/fleuve/plan/terrain.npz"],
                "monts": [FICHE["monts"][2] if FICHE["monts"][2].exists() else LOT_MONTS / "place.json"] + [LOT_MONTS / n for n in ("sortie/Data/montagne.json", "sortie/Data/grille.bin", "sortie/Data/inst",
                                                  "sortie/ue/matieres.json", "sortie/ue/empreintes.json", "sortie/ue/fbx")],
                "garden": [RACINE / "tools/gd_export.py", RACINE / "out/bayou/ue/ajouts_garden.json"],
                "bayou": [RACINE / "out/bayou/ue/fbx/nappe_carte.fbx", RACINE / "out/raccords/raccords.json"]}
    for z in c.zones:
        absents = [p.relative_to(RACINE).as_posix() for p in attendus[z] if not p.exists()]
        if absents:
            res.append(("lot", "lot %s incomplet, absents : %s" % (z, ", ".join(absents))))
    schema = (RACINE / "monde/formats/zone.schema.json").read_text(encoding="utf-8")
    export = (RACINE / "tools/socle_export.py").read_text(encoding="utf-8")
    for z in c.zones:
        q = z in FICHE and place_du_lot(z)
        if not q:
            continue
        P = q
        if any(P["emprise"][:2]) and P.get("sol"):
            try:
                if not socle_lit_la_grille(P):
                    res.append(("socle", "tools/socle_export.py, sol_zone : lit la grille depuis (0, 0) et non depuis le coin de l'emprise %s : "
                                         "le sol sous le lot %s serait faux (out/migration/m5_fleuve/propositions.diff, no 1)" % (P["emprise"][:2], z)))
            except Exception as e:
                res.append(("socle", "essai de socle_export impossible : %r" % e))
        e = echelle_monts() if z == "monts" else 1
        manque = [n for n, ok in (("la fiche du lot", P.get("sol_echelle", 1) == e), ("socle_export.py", "sol_echelle" in export),
                                  ("zone.schema.json", "sol_echelle" in schema)) if e > 1 and not ok]
        if manque:
            res.append(("socle", "grille des monts en pas de %d cm (« sol_echelle ») pas prise en compte par %s : sol des monts faux" % (e, ", ".join(manque))))
    if "fleuve" in c.zones and (LOT_FLEUVE / "calage.npz").exists():
        ecart = ecart_calage()
        if ecart:
            res.append(("calage", "le lot fleuve ne correspond plus à la carte (%s) : refaire tools/fleuve_plan.py et l'export" % ", ".join(ecart)))
    if carte_a_refaire(c)[0]:
        g = subprocess.run(["git", "status", "--porcelain", "--"] + [f.relative_to(RACINE).as_posix() for f in entrees_carte() if f.exists()],
                           cwd=RACINE, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.split("\n")
        if any(g):
            res.append(("carte", "la carte serait refaite avec des changements non commités (%s) : les valider, ou --ignorer carte"
                        % ", ".join(x[3:] for x in g if x)))
    return res


# ---------------------------------------------------------------- sauvegarde et retour
def elements(zones):
    r = [CONTENU / "Monde", CONTENU / "__ExternalActors__/Monde", CONTENU / "__ExternalObjects__/Monde", DATA,
         RACINE / "out/carte/monde.json", RACINE / "out/carte/monde.npz", SOCLE, RACINE / "out/raccords"]
    if {"garden", "bayou"} & set(zones):
        r += [CONTENU / "Bayou", RACINE / "out/bayou/ue"]
    if "garden" in zones:
        r += [CONTENU / "Garden"]
    if "fleuve" in zones:
        r += [CONTENU / "Fleuve", RACINE / "out/fleuve/ue", RACINE / "monde/zones/12_route_du_fleuve/zone.json"]
    if "monts" in zones:
        r += [CONTENU / "Montagne", RACINE / "out/montagne/ue", RACINE / "out/montagne/plan", RACINE / "monde/zones/04_monts_de_la_brume/zone.json"]
    for z in zones:                                        # résultat d'atelier, fiche du secteur et ses binaires (la copie du jeu est dans DATA)
        if CLE[z] in secteur.secteurs():
            r += [secteur.atelier(CLE[z]), secteur.fichier(CLE[z])] + ([secteur.dossier(CLE[z])] if z in ("monts", "bayou") else [])
    return r


_TAILLES = {}


def taille(x):
    if x not in _TAILLES:
        f = fichiers(x)
        _TAILLES[x] = (sum(p.stat().st_size for p in f), len(f))
    return _TAILLES[x]


def copie_empreinte(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1()
    with open(src, "rb") as a, open(dst, "wb") as b:
        for bloc in iter(lambda: a.read(1 << 20), b""):
            h.update(bloc)
            b.write(bloc)
    shutil.copystat(src, dst)
    return h.hexdigest()


def sauvegarder(rels, dest, racine):
    """Copie dans dest/arbre les éléments pas encore pris (jamais deux fois : la première copie est l'état d'avant)."""
    man = lire(dest / "manifeste.json", {"elements": {}, "fichiers": {}})
    for x in rels:
        rel = x.relative_to(racine).as_posix()
        if rel in man["elements"]:
            continue
        for f in fichiers(x):
            r = f.relative_to(racine).as_posix()
            man["fichiers"][r] = [f.stat().st_size, copie_empreinte(f, dest / "arbre" / r)]
        man["elements"][rel] = "dossier" if x.is_dir() else "fichier" if x.is_file() else "absent"
        ecrire(dest / "manifeste.json", json.dumps(man))
    return man


def restaurer(dest, racine, a_blanc=False):
    """Remet les éléments sauvegardés. Contrôle toutes les empreintes avant de toucher à quoi que ce soit, puis après."""
    man = lire(dest / "manifeste.json")
    if not man:
        raise Echec("pas de manifeste.json dans %s" % dest)
    abimes = [r for r, (n, h) in man["fichiers"].items()
              if not (dest / "arbre" / r).is_file() or (dest / "arbre" / r).stat().st_size != n or sha(dest / "arbre" / r) != h]
    if abimes:
        raise Echec("sauvegarde abîmée, rien n'est touché : %d fichiers (%s...)" % (len(abimes), ", ".join(abimes[:5])))
    nouveaux, changes = [], []
    for rel in man["elements"]:
        nouveaux += [f.relative_to(racine).as_posix() for f in fichiers(racine / rel) if f.relative_to(racine).as_posix() not in man["fichiers"]]
    for r, (n, h) in man["fichiers"].items():
        f = racine / r
        if not f.is_file() or f.stat().st_size != n or sha(f) != h:
            changes.append(r)
    if not a_blanc:
        cote = dest / ("apres_retour_" + time.strftime("%Y%m%d_%H%M%S"))
        for r in nouveaux + [r for r in changes if (racine / r).is_file()]:
            (cote / r).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(racine / r), str(cote / r))
        for r in changes:
            if copie_empreinte(dest / "arbre" / r, racine / r) != man["fichiers"][r][1]:
                raise Echec("copie infidèle : " + r)
        faux = [r for r, (n, h) in man["fichiers"].items() if sha(racine / r) != h]
        if faux:
            raise Echec("après retour, %d fichiers diffèrent de la sauvegarde : %s" % (len(faux), ", ".join(faux[:5])))
    return len(changes), len(nouveaux)


# ---------------------------------------------------------------- étapes : chacune rend (actions, raison)
class Contexte:
    def __init__(s, args):
        s.args, s.zones, s.blanc, s.prevu = args, args.zones, args.a_blanc, set()
        s.etat = lire(ETAT_F, {})
        s.socle_touche = False                            # une étape prévue écrit-elle ce que l'export du socle lit ?

    def note(s):
        if not s.blanc:
            ecrire(ETAT_F, json.dumps(s.etat, indent=1, ensure_ascii=False))

    def fait(s, cle, sig):
        s.etat.setdefault("fait", {})[cle] = sig
        s.note()

    def deja(s, cle, sig, *avant):
        """Étape déjà faite avec ces entrées. En essai à blanc, pas si une étape qui les change est prévue."""
        if s.args.refaire or (s.blanc and any(a in s.prevu for a in avant)):
            return False
        return s.etat.get("fait", {}).get(cle) == sig


def A(titre, secondes, source, faire, noms=("verrou_ue", "verrou")):
    return dict(titre=titre, s=secondes, source=source, faire=faire, verrous=noms)


def e_captures_avant(c):
    if c.etat.get("captures_avant"):
        return [], "déjà prises"
    noms = vues_monde(c.zones)

    def faire():
        prise_de_vues("captures_avant", PY + ["tools/import_monde.py", "--vues-monde", "import_avant", "--zones", ",".join(c.zones)])
        c.etat["captures_avant"] = True
        c.note()
    return [A("L_Monde avant import (%d vues)" % len(noms), 60 + 35 * len(noms), "out/migration/reference/monde/jeu.log (6 vues en 255 s)", faire, ())], ""


def e_sauvegarde(c):
    dest = c.etat.get("sauvegarde")
    pris = lire(Path(dest) / "manifeste.json", {}).get("elements", {}) if dest else {}
    reste = [x for x in elements(c.zones) if x.relative_to(RACINE).as_posix() not in pris]
    if not reste:
        return [], "déjà faite : %s" % dest
    octets, nombre = sum(taille(x)[0] for x in reste), sum(taille(x)[1] for x in reste)
    cible = Path(dest) if dest else SAUVEGARDES / ("avant_import_" + time.strftime("%Y%m%d_%H%M"))

    def faire():
        c.etat["sauvegarde"] = str(cible)
        c.note()
        sauvegarder(reste, cible, RACINE)
        print("    sauvegarde : %s" % cible)
    return [A("%s, %d fichiers vers %s" % (go(octets), nombre, cible), 20 + octets / 1.2e8 + nombre * 0.01, "taille mesurée, débit supposé 120 Mo/s", faire)], ""


def e_garden_export(c):
    if "garden" not in c.zones:
        return [], "lot garden non choisi"
    ue = RACINE / "out/bayou/ue"
    outils = sorted((RACINE / "tools").glob("gd_*.py"))
    sig = empreinte(*outils, ue / "fbx/gd_monde_sols.fbx", ue / "gd_corrections.json")
    if (ue / "fbx/gd_monde_sols.fbx").exists() and c.deja("garden_export", sig):
        return [], "maillages gd_monde_* présents, outils inchangés"

    def faire():
        programme("gd_export", [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", "tools/gd_export.py"])
        programme("garden_donnees", PY + ["unreal/scripts/garden.py"], environnement(VC_GARDEN="donnees"))
        c.fait("garden_export", empreinte(*outils, ue / "fbx/gd_monde_sols.fbx", ue / "gd_corrections.json"))
    raison = "gd_monde_*.fbx absents" if not (ue / "fbx/gd_monde_sols.fbx").exists() else "outils gd_*.py changés"
    return [A("gd_export.py (Blender) puis garden.py donnees : " + raison, 300, "sans journal : supposé", faire, ("verrou",))], ""


def e_donnees(c):
    res = []
    for z in c.zones:
        if z not in ("fleuve", "monts"):
            continue
        d, fiche = lot_donnees(z), fiche_avec_place(z)
        n = len(d["copier"]) + len(d["ecarter"]) + len(d["textes"]) + (fiche is not None)
        # résultat d'atelier neuf : il suivra la copie ; sinon, la fiche est comparée à celui qui est déjà là
        neuf = any(dst.is_relative_to(secteur.atelier(CLE[z])) for _, dst in d["copier"]) or any(f.is_relative_to(secteur.atelier(CLE[z])) for f in d["ecarter"])
        refaire = neuf or (fiche is not None and (secteur.atelier(CLE[z]) / "plat.json").is_file()) or fiche_a_ecrire(z)
        if not n and not refaire:
            continue
        c.socle_touche |= fiche is not None or any(dst.name == "grille.bin" for _, dst in d["copier"])

        def faire(z=z, d=d, fiche=fiche, refaire=refaire):
            for src, dst in d["copier"]:
                dst.parent.mkdir(parents=True, exist_ok=True)
                (shutil.copyfile if dst.name == "grille.bin" else shutil.copy2)(src, dst)      # grille : sa date dit au socle qu'elle a changé
            for f in d["ecarter"]:                       # déplacés, jamais effacés
                cote = SORTIE / "ecartes" / z / f.name
                cote.parent.mkdir(parents=True, exist_ok=True)
                os.replace(f, cote)
            for f, t in d["textes"].items():
                ecrire(f, t)
            if fiche:
                ecrire(*fiche)
            if refaire:
                programme("secteur_" + z, PY + ["tools/secteurs.py", "ecrire", CLE[z]])
            if fiche or refaire:
                programme("structure", PY + ["tools/structure.py"])
        res.append(A("%s : %d fichiers à copier, %d à écarter%s%s%s" % (z, len(d["copier"]), len(d["ecarter"]),
                     " (%s)" % ", ".join(f.name for f in d["ecarter"][:4]) if d["ecarter"] else "", ", place à inscrire dans la fiche" if fiche else "",
                     ", fiche du secteur à écrire" if refaire else ""), 30, "supposé", faire, ("verrou",)))
    if "bayou" in c.zones or "garden" in c.zones:
        plan, atelier = RACINE / "out/bayou/plan", secteur.atelier("bayou")
        neufs = [f.name for f in fichiers(plan) if (f.name in ("grille.bin", "plan.json") or f.parent.name == "semis")
                 and (not (atelier / f.relative_to(plan)).exists() or f.stat().st_mtime > (atelier / f.relative_to(plan)).stat().st_mtime + 1)]
        if neufs:
            res.append(A("bayou : plan plus récent que la fiche (%s)" % ", ".join(neufs[:3]), 90, "supposé",
                         lambda: programme("bayou_donnees", PY + ["unreal/scripts/bayou.py"], environnement(VC_BAYOU="donnees")), ("verrou",)))
    return res, "copies et places déjà en place"


def e_raccords(c):
    r, outil = RACINE / "out/raccords/raccords.json", RACINE / "tools/raccords_fbx.py"
    if r.exists() and r.stat().st_mtime >= outil.stat().st_mtime:
        return [], "raccords.json à jour"
    return [A("raccords_fbx.py (berge et ceinture de la ville)", 60, "docstring de l'outil",
              lambda: programme("raccords", [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", "tools/raccords_fbx.py"]), ("verrou",))], ""


def entrees_carte():
    return [RACINE / "tools" / ("carte_%s.py" % n) for n in "monde bruit sud sentiers iles villages blocs".split()] + \
        sorted(RACINE.glob("monde/zones/*/lieux.json")) + [RACINE / "monde/commun" / n for n in ("zones_ajoutees.json", "iles_large.json")]


def carte_a_refaire(c):
    """(faut-il, pourquoi). « La carte validée fait foi » : refaite seulement si une de ses entrées a changé."""
    npz = RACINE / "out/carte/monde.npz"
    sig = empreinte(*entrees_carte())
    if "carte" not in c.etat.get("fait", {}):
        recents = [f.relative_to(RACINE).as_posix() for f in entrees_carte() if f.exists() and f.stat().st_mtime > npz.stat().st_mtime]
        if not recents and not c.args.refaire:
            return False, "monde.npz plus récent que toutes ses entrées"
        return True, "plus récents que monde.npz : " + ", ".join(recents[:3])
    if c.deja("carte", sig):
        return False, "entrées inchangées"
    return True, "entrées de la carte changées"


def e_carte(c):
    faut, raison = carte_a_refaire(c)
    if not faut:
        return [], raison

    def faire():
        sig = empreinte(*entrees_carte())
        programme("carte_monde", PY + ["tools/carte_monde.py"])
        c.fait("carte", sig)
        if "fleuve" in c.zones:
            ecart = ecart_calage()
            if ecart:
                raise Echec("la carte refaite ne correspond plus au lot fleuve (%s) : refaire tools/fleuve_plan.py et l'export avant de continuer" % ", ".join(ecart))
    return [A("carte_monde.py : " + raison, 250, "docs/CARTE.md (environ 4 min)", faire, ("verrou",))], ""


def e_vues(c):
    f = DATA / "fleuve/vues.json"
    if "fleuve" not in c.zones or (LOT_FLEUVE / "vues.json").exists():
        return [], "lot fleuve non choisi, ou vues fournies par le lot"
    if lire(f, {}).get("cale"):
        return [], "vues du fleuve déjà décalées"
    return [A("vues de capture du fleuve décalées avec la composition (Data/fleuve/vues.json)", 5, "règle de m5_fleuve/vues_blender.py",
              lambda: deplace_vues(f), ("verrou",))], ""


def e_zones(c):
    import structure
    cible = DATA / "zones.json"
    neuf = structure.texte_zones_unreal()
    if cible.exists() and cible.read_text(encoding="utf-8") == neuf and not (c.blanc and "donnees" in c.prevu):
        return [], "Data/zones.json à jour"

    def faire():
        programme("zones_unreal", PY + ["tools/structure.py", "zones-unreal"])
    return [A("structure.py zones-unreal (%s)" % (" ; ".join(structure.retard_unreal()) or "places du lot"), 3, "mesuré", faire, ("verrou",))], ""


def entrees_socle():
    """Les fichiers que tools/socle.py lit : fiches de zone et réglages communs (commun/donnees.py), sa chaîne, la carte, les grilles. Ni le contenu
    des secteurs, ni les fiches brutes du catalogue (le socle n'en voit que catalogue.modeles(), voir sig_socle)."""
    hors = ("regles_pose", "herbe", "nature_modeles")             # réglages communs lus par d'autres outils seulement
    return [*(f for n in ("zone", "lieux", "ambiance") for f in RACINE.glob("monde/zones/*/%s.json" % n)),
            *(f for f in RACINE.glob("monde/commun/**/*.json") if f.stem not in hors),
            *(RACINE / "tools" / ("socle%s.py" % n) for n in ("", "_export", "_vie", "_controle", "_maillages")),
            RACINE / "out/carte/monde.json", *DATA.glob("*/grille.bin")]


def sig_socle():
    try:
        modeles = json.dumps(catalogue.modeles(), sort_keys=True, ensure_ascii=False)
    except ValueError as e:
        raise Echec(str(e))
    return "v2:" + hashlib.sha1((empreinte(*entrees_socle()) + modeles).encode()).hexdigest()[:16]


def socle_inchange_depuis_export():
    """Pour reprendre une signature de l'ancienne formule : rien de ce que le socle lit n'a été écrit depuis son dernier export."""
    t = SOCLE / "dernier_changement.json"                          # récrit à chaque export, même sans changement
    if not t.exists():
        return False
    fiches = [f for f, a in catalogue.fichiers_fiches().items() if "carte" in a] + [catalogue.COMPTES]
    return all(f.stat().st_mtime <= t.stat().st_mtime for f in entrees_socle() + fiches if f.exists())


def e_socle_export(c):
    sig, avant = sig_socle(), c.etat.get("fait", {}).get("socle_export")
    if not c.args.refaire and not (c.blanc and ("carte" in c.prevu or c.socle_touche)):
        if avant == sig:
            return [], "fiches, carte, grilles, catalogue et exporteur inchangés"
        # signature d'avant : gardée telle quelle tant que rien n'est plus récent que le dernier export (la récrire ferait reprendre les captures)
        if avant and not avant.startswith("v2:") and socle_inchange_depuis_export():
            return [], "rien de ce que le socle lit n'a été écrit depuis le dernier export (ancienne signature)"

    def faire():
        programme("socle_export", PY + ["tools/socle.py", "--maillages"])
        c.fait("socle_export", sig_socle())
    n = blocs_touches(c)
    return [A("socle.py --maillages : export (1120 blocs), contrôles, maillages Blender (environ %d blocs touchés)" % n, 230 + 2 * n,
              "out/carte/socle_commande.log (export 210 s, contrôles 15 s)", faire, ("verrou",))], ""


def matieres_de(z):
    ue = RACINE / {"bayou": "out/bayou/ue", "garden": "out/bayou/ue", "fleuve": "out/fleuve/ue", "monts": "out/montagne/ue"}[z]
    return [PROJET.parent / "scripts" / SCRIPT["bayou" if z == "garden" else z], PROJET.parent / "scripts/repere_zone.py", *ue.glob("matieres*.json")]


def e_matieres(c):
    res = []
    lots = [z for z in c.zones if z in ("fleuve", "monts")]
    if {"garden", "bayou"} & set(c.zones):
        lots.insert(0, "bayou" if "bayou" in c.zones else "garden")
    for z in lots:
        if c.deja("matieres_" + z, empreinte(*matieres_de(z)), "donnees", "garden_export") and (z not in MPC or MPC[z].exists()):
            continue

        def faire(z=z):
            if z in ("garden", "bayou"):
                vc = dict(VC_BAYOU="materiaux", **({"VC_BAYOU_MAT": ",".join(GD_MATIERES)} if z == "garden" else {}))
                unreal("mat_bayou", "bayou.py", ["[bayou] étape finie : materiaux"], **vc)
            else:
                nom, var, s = ("fleuve", "VC_FLEUVE", "fleuve.py") if z == "fleuve" else ("montagne", "VC_MONTAGNE", "montagne.py")
                unreal("mat_" + z, s, ["[%s] étape finie : materiaux" % nom], **{var: "materiaux", "VC_FORCER_MAT": FORCER[z]})
                if not MPC[z].exists():
                    raise Echec("collection %s absente après les matières : la zone aurait de mauvaises coordonnées dans L_Monde" % MPC[z].stem)
            c.fait("matieres_" + z, empreinte(*matieres_de(z)))
        detail = "maîtres refaits : " + FORCER[z] if z in FORCER else "maîtres et instances" if z == "bayou" else "instances " + ", ".join(GD_MATIERES)
        res.append(A("%s (%s)" % (z, detail), DEMARRAGE + 120, "out/montagne/import*.log (9 à 62 s), compilation des shaders non mesurée", faire))
    return res, "matières inchangées"


def e_maillages(c):
    res = []
    if {"garden", "bayou"} & set(c.zones) or c.args.mailles_bayou:
        L = mailles_bayou(c)
        if L:
            def faire(L=L):
                liste = mailles_bayou(c)
                fbx = RACINE / "out/bayou/ue/fbx"
                absents = [n for n in liste if not (fbx / (n + ".fbx")).exists()]
                if absents:
                    raise Echec("maillages attendus sans FBX dans out/bayou/ue/fbx : " + ", ".join(absents))
                for i in range(0, len(liste), 150):
                    part = liste[i:i + 150]
                    unreal("mailles_bayou", "bayou.py", ["[bayou] étape finie : maillages"], VC_BAYOU="maillages", VC_BAYOU_MAILLES=",".join(part))
                    refuses = [n for n in part if not (CONTENU / "Bayou/Maillages" / ("SM_%s.uasset" % n)).exists()]
                    if refuses:
                        raise Echec("maillages non importés : " + ", ".join(refuses))
                    for n in part:
                        c.etat.setdefault("mailles_bayou", {})[n] = empreinte(fbx / (n + ".fbx"), contenu=False)
                    if any(n.startswith(NIVEAU_BAYOU) for n in part):
                        c.etat["niveau_bayou_a_refaire"] = True
                    c.note()
            res.append(A("bayou : %d maillages (%s%s)" % (len(L), ", ".join(L[:6]), "..." if len(L) > 6 else ""),
                         DEMARRAGE + PAR_MAILLE["bayou"] * len(L), SOURCE["bayou"], faire))
    for z in c.zones:
        if z not in ("fleuve", "monts"):
            continue
        simules = [dst.stem for _, dst in lot_donnees(z)["copier"] if dst.suffix == ".fbx"]
        L = en_attente(z, simules)
        if not L:
            continue

        def faire(z=z):
            nom, var, s = ("fleuve", "VC_FLEUVE", "fleuve.py") if z == "fleuve" else ("montagne", "VC_MONTAGNE", "montagne.py")
            reste = en_attente(z)
            while reste:                                  # par tranches de 250 (environ 20 min) ; importes.json garde l'avance
                vc = {var: "maillages", **({"VC_FLEUVE_MAX": 250} if z == "fleuve" else {})}
                unreal("mailles_" + z, s, ["[%s] étape finie : maillages" % nom], **vc)
                apres = en_attente(z)
                if len(apres) >= len(reste):
                    raise Echec("%d maillages refusés : %s" % (len(apres), ", ".join(apres[:10])))
                reste = apres
        res.append(A("%s : %d maillages" % (z, len(L)), DEMARRAGE * (1 + (len(L) - 1) // 250) + PAR_MAILLE[z] * len(L), SOURCE[z], faire))
    return res, "tous importés"


def entrees_niveau(z):
    if z == "garden":                                     # le niveau ne porte que le ciel et le départ : VCGarden pose le reste
        return [PROJET.parent / "scripts/garden.py"]
    dossier, motifs = {"fleuve": ("out/fleuve/ue/fbx", ("fv_sol_", "fv_route", "fv_eau")), "monts": ("out/montagne/ue/fbx", ("mt_sol_", "mt_eau")),
                       "bayou": ("out/bayou/ue/fbx", NIVEAU_BAYOU)}[z]
    noms = [f for f in (RACINE / dossier).glob("*.fbx") if f.stem.startswith(motifs)]
    donnee = secteur.fichier(CLE[z]) if z in ("fleuve", "monts") and CLE[z] in secteur.secteurs() else None
    return noms + ([donnee] if donnee else [])


def niveau_a_refaire(c, z):
    cle = "niveau_" + z
    if c.args.refaire:
        return True
    if z == "bayou":                                      # seulement si un maillage posé dans le niveau a changé
        return c.etat.get("niveau_bayou_a_refaire", False) or (c.blanc and any(n.startswith(NIVEAU_BAYOU) for n in mailles_bayou(c)))
    if z == "garden" and cle not in c.etat.get("fait", {}):
        umap = CONTENU / "Garden/L_GardenDistrict.umap"
        return not umap.exists() or any(f.stat().st_mtime > umap.stat().st_mtime for f in entrees_niveau(z))
    return not c.deja(cle, empreinte(*entrees_niveau(z), contenu=False), "donnees", "maillages")


def e_niveaux(c):
    res = []
    carte = {"garden": ("garden.py", "[garden] niveau enregistré", "VC_GARDEN", 90), "fleuve": ("fleuve.py", "[fleuve] étape finie : niveau", "VC_FLEUVE", 70),
             "monts": ("montagne.py", "[montagne] étape finie : niveau", "VC_MONTAGNE", 110), "bayou": ("bayou.py", "[bayou] étape finie : niveau", "VC_BAYOU", 120)}
    for z in c.zones:
        if not niveau_a_refaire(c, z):
            continue
        s, marque, var, secondes = carte[z]

        def faire(z=z, s=s, marque=marque, var=var):
            unreal("niveau_" + z, s, [marque], **{var: "niveau"})
            if z == "bayou":
                c.etat["niveau_bayou_a_refaire"] = False
            c.fait("niveau_" + z, empreinte(*entrees_niveau(z), contenu=False))
        res.append(A("carte à part %s" % CARTE_A_PART[z], secondes, "journaux d'import (niveau 4 à 48 s) plus le démarrage", faire))
    return res, "cartes à part à jour"


def sig_monde():
    return empreinte(SOCLE / "manifeste.json", DATA / "zones.json", PROJET.parent / "scripts/socle.py", RACINE / "out/raccords/raccords.json") + \
        empreinte(*[f for m in ("Fleuve/Maillages/SM_fv_[sre]*", "Montagne/Maillages/SM_mt_[se]*", "Bayou/Maillages/SM_gd_monde_*", "Bayou/Maillages/SM_nappe*")
                    for f in CONTENU.glob(m + ".uasset")], contenu=False)


def e_monde(c):
    if c.deja("monde", sig_monde(), "socle_export", "maillages", "raccords", "zones"):
        return [], "manifeste, zones, maillages et socle.py inchangés"
    n = socle_en_attente() or (2 * blocs_touches(c) if "socle_export" in c.prevu else 0)
    champs = ("-dpcvars=r.GenerateMeshDistanceFields=0",)          # comme tools/socle.py : import sans champs de distance

    def maillages():
        for _ in range(8):                                # 25 min au plus par session ; ue_etat.json garde l'avance
            t = unreal("socle_maillages", "socle.py", ["[socle] fini, 0 échecs"], champs, VC_SOCLE="materiaux,formes,maillages", VC_SOCLE_MINUTES=25)
            if "durée limite atteinte" not in t:
                return
        raise Echec("maillages du socle pas finis après 8 sessions")

    def niveau():
        unreal("socle_niveau", "socle.py", ["[socle] fini, 0 échecs"], champs, VC_SOCLE="ville,niveau,controles")
        c.fait("monde", sig_monde())
    return [A("socle : matières, formes, %d maillages au plus" % n, DEMARRAGE + 30 + PAR_MAILLE["socle"] * n, SOURCE["socle"], maillages),
            A("socle : ville (berge), L_Monde (blocs et zones changés), contrôles", DEMARRAGE + 40 + 100,
              "out/carte/socle_unreal_27.log (niveau entier : 102 s)", niveau)], ""


def e_controles(c):
    def faire():
        fautes = []
        import structure
        if (DATA / "zones.json").read_text(encoding="utf-8") != structure.texte_zones_unreal():
            fautes.append("Data/zones.json en retard sur les fiches")
        k = lire(SOCLE / "controles_ue.json", {})
        fautes += ["socle : %s" % e for e in k.get("echecs", [])[:5]]
        if socle_en_attente():
            fautes.append("%d maillages du socle pas importés" % socle_en_attente())
        for z in c.zones:
            if z in MPC and not MPC[z].exists():
                fautes.append("%s absente" % MPC[z].stem)
            if z in ("fleuve", "monts") and en_attente(z):
                fautes.append("%s : %d maillages pas importés" % (z, len(en_attente(z))))
        sm = CONTENU / "Bayou/Maillages"
        if "garden" in c.zones:
            fautes += ["garden : SM_%s absent" % n for n in GD_MAILLES if not (sm / ("SM_%s.uasset" % n)).exists()]
        if fautes:
            raise Echec("contrôles : " + " ; ".join(fautes))
        print("    contrôles dans le moteur : %s" % json.dumps(k, ensure_ascii=False)[:300])
    return [A("fiches, contrôles du moteur (controles_ue.json), imports complets", 5, "mesuré", faire, ())], ""


def e_captures(c):
    sig = json.dumps(c.etat.get("fait", {}), sort_keys=True)
    sig = hashlib.sha1(sig.encode()).hexdigest()[:16]
    if c.etat.get("captures_apres") == sig and not c.args.refaire and not c.prevu & {"monde", "niveaux"}:
        return [], "rien n'a changé depuis les dernières"
    res = []
    for z in c.zones + ["monde"]:
        carte = CARTE_A_PART.get(z, "monde")

        def faire(carte=carte):
            prise_de_vues("capture_" + carte, PY + ["out/migration/reference/capture.py", carte, str(SORTIE / "captures" / carte)])
        res.append(A("capture.py %s (référence : out/migration/reference/%s)" % (carte, carte), 250, "out/migration/reference/monde/jeu.log (255 s)", faire, ()))
    noms = vues_monde(c.zones)

    def faire():
        prise_de_vues("captures_apres", PY + ["tools/import_monde.py", "--vues-monde", "import_apres", "--zones", ",".join(c.zones)])
        c.etat["captures_apres"], c.etat["terminee"] = sig, True
        c.note()
    res.append(A("L_Monde après import (%d vues, comme « import_avant »)" % len(noms), 60 + 35 * len(noms), "comme captures_avant", faire, ()))
    return res, ""


# ---------------------------------------------------------------- vues de L_Monde (socle_vues.py, complété pour le fleuve et les monts)
def vues_monde(zones):
    par = {"garden": ["garden_abord", "garden", "garden_haut"], "bayou": ["zbayou_abord", "zbayou_village", "zbayou_haut"],
           "fleuve": ["zfleuve", "zfleuve_haut"], "monts": ["zmonts", "zmonts_haut"]}
    return [v for z in zones for v in par[z]] + ["survol", "esplanade"]


def lance_vues(nom, zones):
    import socle_vues as V
    ajout = {}
    for z, lot in (("fleuve", LOT_FLEUVE / "fleuve.json"), ("monts", LOT_MONTS / "sortie/Data/montagne.json")):
        if z not in zones:
            continue
        P, d = place_du_lot(z), (lire(lot) if lot.exists() else secteur.plat(CLE[z]))["depart"]
        a, b = math.radians(P["cap"]), math.radians(d["cap"])
        for suffixe, recul, haut, tangage in (("", 0, 0.8, -2), ("_haut", 180, 90.0, -18)):
            x, y = d["p"][0] - recul * math.cos(b), d["p"][1] - recul * math.sin(b)
            X = 100 * (P["u"] + x * math.cos(a) - y * math.sin(a))
            Y = -100 * (P["v"] + x * math.sin(a) + y * math.cos(a))
            Z, lacet = 100 * (P["z"] + d["p"][2]), -(P["cap"] + d["cap"])
            ajout["z" + z + suffixe] = dict(lieu=(X, Y, Z + 60, lacet), camera=[X, Y, Z + 100 * haut, lacet, tangage, 80], tangage=tangage, tour=0)
    base = V.lieux
    V.lieux = lambda: {**base(), **ajout}
    sys.argv = ["socle_vues.py", nom, "--vues", ",".join(vues_monde(zones))]
    V.main()


# ---------------------------------------------------------------- commande
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--zones", default=",".join(ZONES))
    a.add_argument("--etapes", default="")
    a.add_argument("--depuis", choices=ETAPES)
    a.add_argument("--a-blanc", action="store_true")
    a.add_argument("--refaire", action="store_true")
    a.add_argument("--retour")
    a.add_argument("--oui", action="store_true")
    a.add_argument("--mailles-bayou", default="")
    a.add_argument("--ignorer", default="")
    a.add_argument("--nouvelle-sauvegarde", action="store_true")
    a.add_argument("--attente", type=float, default=10)
    a.add_argument("--vues-monde", help=argparse.SUPPRESS)
    o = a.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    voulues = [z for z in o.zones.split(",") if z]
    o.zones = [z for z in ZONES if z in voulues]
    o.mailles_bayou = [x for x in o.mailles_bayou.split(",") if x]
    etapes = [x for x in o.etapes.split(",") if x]
    if set(voulues) - set(ZONES) or set(etapes) - set(ETAPES):
        a.error("zones : %s ; étapes : %s" % (", ".join(ZONES), ", ".join(ETAPES)))
    if o.vues_monde:
        return lance_vues(o.vues_monde, o.zones)

    if o.retour:
        dest = Path(o.retour)
        try:
            if not (dest / "manifeste.json").exists():
                raise Echec("pas de manifeste.json dans %s" % dest)
            ouverts = [p for p in processus() if p.lower().startswith("unrealeditor")]
            if ouverts and o.oui:
                raise Echec("Unreal est ouvert : le fermer avant le retour")
            with verrous(("verrou_ue", "verrou") if o.oui else (), o.attente):
                n, m = restaurer(dest, RACINE, a_blanc=not o.oui)
                if not o.oui:
                    print("retour à blanc : %d fichiers à remettre, %d plus récents à mettre de côté. Ajouter --oui pour le faire." % (n, m))
                    return 0
                if ETAT_F.exists():                       # l'état de reprise ne vaut plus
                    os.replace(ETAT_F, dest / ("etat_annule_%s.json" % time.strftime("%H%M%S")))
            print("retour fait : %d fichiers remis, %d mis de côté dans %s ; empreintes contrôlées." % (n, m, dest))
            return 0
        except Echec as e:
            print("ÉCHEC du retour : %s" % e)
            return 1

    c = Contexte(o)
    if o.nouvelle_sauvegarde or c.etat.get("terminee"):          # une campagne finie : la suivante repart d'une sauvegarde neuve
        for k in ("sauvegarde", "terminee", "captures_avant"):
            c.etat.pop(k, None)
    choisies = etapes or list(ETAPES[ETAPES.index(o.depuis) if o.depuis else 0:])
    choisies = [e for e in ETAPES if e in choisies]
    print("%s : zones %s" % ("ESSAI À BLANC (rien n'est écrit ni lancé)" if o.a_blanc else "IMPORT", ", ".join(o.zones)))
    total, etape = 0, "verifications"
    try:
        P = problemes(c)
        ignores = o.ignorer.split(",")
        print("\n[verifications] %s" % ("tout est prêt" if not P else "%d problème(s)" % len(P)))
        for cle, phrase in P:
            print("    %s %s : %s" % ("ignoré" if cle in ignores else "BLOQUE", cle, phrase))
        if not o.a_blanc and [1 for cle, _ in P if cle not in ignores]:
            raise Echec("contrôles préalables (voir ci-dessus) ; rien n'a été écrit")
        for etape in choisies:
            if etape == "verifications":
                continue
            actions, raison = globals()["e_" + etape](c)
            if not actions:
                print("\n[%s] sauté : %s" % (etape, raison))
                continue
            print("\n[%s]" % etape)
            c.prevu.add(etape)
            # rien n'est écrit sans sauvegarde de ce qui va changer, même avec --etapes ou --depuis
            if not o.a_blanc and etape not in ("captures_avant", "sauvegarde", "controles", "captures"):
                for x in e_sauvegarde(c)[0]:
                    print("    sauvegarde d'abord : %s" % x["titre"])
                    with verrous(x["verrous"], o.attente):
                        x["faire"]()
            for x in actions:
                total += x["s"]
                print("    %s\n      ~%s  (%s)" % (x["titre"], duree(x["s"]), x["source"]))
                if not o.a_blanc:
                    t = time.time()
                    with verrous(x["verrous"], o.attente):
                        x["faire"]()
                    print("      fait en %s" % duree(time.time() - t), flush=True)
    except (Echec, KeyboardInterrupt, Exception) as e:
        sauv = c.etat.get("sauvegarde")
        print("\nÉCHEC à l'étape « %s » : %s" % (etape, e if isinstance(e, Echec) else repr(e)))
        print("Reprendre : python tools/import_monde.py --zones %s --depuis %s" % (",".join(o.zones), etape))
        if sauv:
            print("Revenir en arrière : python tools/import_monde.py --retour \"%s\" --oui" % Path(sauv).as_posix())
        return 1
    print("\ntotal estimé : %s" % duree(total) if o.a_blanc else "\nimport terminé. Captures : %s et out/vieux_carre/unreal/perf/import_{avant,apres}" % (SORTIE / "captures"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
