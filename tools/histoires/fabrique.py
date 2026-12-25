"""La fabrique : tout ce qui se répète après l'écriture d'une histoire, en une commande, sans agent qui attend.

    python tools/histoires/fabrique.py <id>… [options]
    python tools/histoires/fabrique.py --tout --sauf betes_arceneaux

Contrôle (verif_histoires.py), modèles, images et sons manquants (modeles.sh), voix manquantes, un essai dans Unreal
par fin (chemins.py), tri des captures, planches, catalogue des lieux, rapport court dans out/fabrique/<id>/rapport.txt,
planche résumé out/fabrique/<id>/resume.jpg, et une ligne par histoire dans out/fabrique/resume.txt.
Relancée, elle ne refait que ce qui a échoué, manque, ou dépend d'un histoire.json changé.
Sans surveillance : une histoire en échec n'arrête pas les autres ; un essai bloqué est arrêté au bout d'un délai
(seuls les processus lancés ici le sont) et le verrou est rendu.

    --tout            toutes les histoires            --sauf a,b        sauf celles-là
    --plan            montre ce qui serait lancé, sans rien faire d'autre que le contrôle
    --sans-voix       ne génère pas les voix          --sans-essais     ne lance pas Unreal
    --sans-modeles    ne construit ni n'importe rien
    --sans-attendre   ne fait rien sur la carte graphique tant que le verrou Unreal est pris
    --complet         chaque essai part du début (sinon : du dernier acte qui donne la même suite)
    --fins a,b        seulement ces fins (étape ou nom)
    --sobre           ajoute un essai avec les images dures coupées
    --chemins         contrôle aussi les trajets contre les obstacles
    --refaire         oublie les essais déjà réussis  (à faire après une compilation)
    --forcer          essaie même si le contrôle trouve des erreurs
    --delai s         durée maximale d'un essai (sinon : deux fois l'estimation, au moins 20 min ; ou VC_DELAI)
    --attente-max h   heures d'attente d'un verrou avant d'abandonner la tâche (4)
"""
import argparse, ctypes, hashlib, json, os, re, shutil, signal, subprocess, sys, tempfile, time, traceback
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from chemins import RACINE, DOSSIER, Sim, charger, toutes   # noqa: E402
import tri          # noqa: E402
import catalogue    # noqa: E402
import duree        # noqa: E402
import planche      # noqa: E402

ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
VERROUS = Path(os.environ.get("VC_VERROUS") or RACINE / "out" / "verrous")
VERROU_UE = VERROUS / "verrou_ue"
FABRIQUE = RACINE / "out" / "fabrique"
DUR = RACINE / "out" / "dur"


def bash():
    """Le bash de Git : sous Windows, « bash » seul peut désigner celui de WSL."""
    if os.environ.get("BASH_EXE"):
        return os.environ["BASH_EXE"]
    git = shutil.which("git")
    if git and os.name == "nt":
        for d in Path(git).resolve().parents:
            if (d / "bin" / "bash.exe").exists():
                return str(d / "bin" / "bash.exe")
    return shutil.which("bash") or "bash"


class Arbre:
    """Un processus lancé ici et tous ceux qu'il lance, pour n'arrêter que ceux-là (objet « job » sous Windows)."""

    def __init__(self, args, **kw):
        self.job = None
        if os.name != "nt":
            self.p = subprocess.Popen(args, start_new_session=True, **kw)
            return
        from ctypes import wintypes
        k = self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.p = subprocess.Popen(args, **kw)
        job = k.CreateJobObjectW(None, None)
        if job and k.AssignProcessToJobObject(job, int(self.p._handle)):
            self.job = job

    def arreter(self):
        if self.job:
            self.k.TerminateJobObject(self.job, 1)
        elif os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.p.pid)], capture_output=True)
        elif self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGKILL)
        try:
            self.p.wait(30)
        except subprocess.TimeoutExpired:
            pass


def lancer(*args, delai=900, attente=0, env=None):
    """(code, sortie). « attente » > 0 : le script prend un verrou ; « delai » court à partir de là, et « attente »
    secondes sont tolérées avant. Arrêté : code « delai » ou « verrou », et le verrou qu'il tenait est rendu."""
    FABRIQUE.mkdir(parents=True, exist_ok=True)
    marque = FABRIQUE / f"_verrou_{os.getpid()}.txt"
    marque.unlink(missing_ok=True)
    env = {**ENV, **(env or {}), "VC_MARQUE": marque.as_posix()}
    with tempfile.TemporaryFile() as sortie:          # pas de tube : un processus resté derrière le tiendrait ouvert
        a = Arbre([str(x) for x in args], cwd=RACINE, env=env, stdin=subprocess.DEVNULL, stdout=sortie, stderr=subprocess.STDOUT)
        t0, tenu, arret = time.time(), None, None
        try:
            while a.p.poll() is None:
                time.sleep(1)
                if attente and tenu is None and marque.exists():
                    tenu = time.time()
                debut = tenu if attente else t0
                if debut and time.time() - debut > delai:
                    arret = "delai"
                elif attente and tenu is None and time.time() - t0 > attente:
                    arret = "verrou"
                if arret:
                    break
        finally:                                      # délai dépassé, ou interruption au clavier
            if a.p.poll() is None:
                a.arreter()
            if marque.exists():
                nom = marque.read_text(encoding="utf-8", errors="replace").strip()
                if nom in ("verrou", "verrou_ue"):
                    try:
                        (VERROUS / nom).rmdir()
                    except OSError:
                        pass
                marque.unlink(missing_ok=True)
        sortie.seek(0)
        texte = sortie.read().decode("utf-8", errors="replace")
    return arret or a.p.returncode, texte


def generateurs():
    """{(histoire, fichier sous images/ ou sons/): (outil, nom à lui passer)}, lu dans les scripts eux-mêmes."""
    r = {}
    for bloc in re.split(r"(?m)^def ", (RACINE / "blender" / "dur" / "images.py").read_text(encoding="utf-8")):
        for h, n in re.findall(r'rendre\("(\w+)",\s*"(\w+)"', bloc):
            r[h, n + ".png"] = ("rendu", re.match(r"\w+", bloc)[0])
    for h, n in re.findall(r'HIST / "(\w+)" / "images" / "(\w+)\.png"', (RACINE / "tools" / "dur_images.py").read_text(encoding="utf-8")):
        r[h, n + ".png"] = ("plat", n)
    texte = (RACINE / "tools" / "dur_sons.py").read_text(encoding="utf-8")
    table = re.search(r"(?ms)^SONS = \{(.*?)^\}", texte)
    for h, noms in re.findall(r'"(\w+)": \(([^)]*)\)', table[1] if table else ""):
        for n in re.findall(r"\w+", noms):
            r[h, n + ".wav"] = ("son", f"{h}/{n}")
    return r


def voix_manquantes(ident):
    """(répliques à générer, personnages sans « voix_en »). Ne passe pas par « generer_voix.py --liste », qui efface
    au passage les prises des textes disparus."""
    sys.path.insert(0, str(RACINE / "tools"))
    try:
        from generer_voix import repliques
        lignes, voix = repliques(DOSSIER / ident)
    except Exception as e:
        return None, [str(e)]
    try:
        prises = json.loads((DOSSIER / ident / "voix" / "prises.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        prises = {}
    n, sans = 0, set()
    for nom, (qui, texte, jeu) in lignes.items():
        desc, graine = voix.get(qui, (None, 1))
        if not desc:
            sans.add(qui)
            continue
        # même empreinte que generer_voix.py : la prise est refaite si la voix, le jeu, le texte ou la graine changent
        sha = hashlib.sha1(f"{desc}|{jeu}|{texte}|{graine}".encode("utf-8")).hexdigest()[:12]
        n += prises.get(nom, {}).get("sha") != sha or not (DOSSIER / ident / "voix" / f"{nom}.wav").exists()
    return n, sorted(sans)


def lire_journal(dossier, x):
    """Résultat d'un essai : (réussi, [remarques])."""
    j, log = dossier / "journal.txt", dossier.parent / (dossier.name + ".log")
    notes = []
    if log.exists():
        graves = sorted({l.strip()[:200] for l in log.read_text(encoding="utf-8", errors="replace").splitlines()
                         if re.search(r"Fatal|Assertion failed|Unhandled Exception|LogVCHistoire: (Warning|Error)", l)})
        notes += [re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", l) for l in graves[:5]]
    if not j.exists():
        return False, ["le jeu n'a pas écrit de journal (voir " + log.relative_to(RACINE).as_posix() + ")"] + notes
    lignes = [re.sub(r"^\s*[\d.]+\s+", "", l) for l in j.read_text(encoding="utf-8", errors="replace").splitlines()]
    etapes = [m[1] for l in lignes if (m := re.match(r"== étape (\S+)", l))]
    ok = x["fin"] in etapes and any(l.startswith("FIN ") for l in lignes)
    if not ok:
        fin = next((l for l in reversed(lignes) if l.startswith("état final")), "")
        notes.insert(0, f"fin « {x['fin']} » non atteinte, dernière étape « {etapes[-1] if etapes else '?'} » {fin}".strip())
    for motif, texte in (("ÉCHEC DE L'ESSAI", None), ("essai : abandonné", None), ("BARQUE REPOSÉE", "barque reposée : revoir le « chemin »"),
                         ("essai : bloqué", "joueur bloqué puis replacé"), ("ECHEC : ", None if x["rate"] else "échec en jeu")):
        n = [l for l in lignes if motif in l]
        if n and (texte or motif != "ECHEC : "):
            notes.append(f"{texte or n[0][:160]} (×{len(n)})" if len(n) > 1 else texte or n[0][:160])
            if motif == "ÉCHEC DE L'ESSAI":
                ok = False
    return ok, notes


class Fabrique:
    bloques = set()          # verrous qu'on a fini d'attendre en vain : la file ne les réattend pas à chaque tâche

    def __init__(self, o, ident):
        self.o, self.id = o, ident
        self.d = FABRIQUE / self.id
        self.d.mkdir(parents=True, exist_ok=True)
        try:
            self.etat = json.loads((self.d / "etat.json").read_text(encoding="utf-8"))
        except Exception:
            self.etat = {}
        self.rapport = [f"Fabrique « {self.id} », {time.strftime('%d/%m %H:%M')}"]
        self.attente = max(1, int(o.attente_max * 3600))
        self.bilan = {}
        self.durees = {}

    def noter(self):
        if self.o.plan:
            return
        (self.d / "etat.json").write_text(json.dumps(self.etat, ensure_ascii=False, indent=1), encoding="utf-8")
        (self.d / "rapport.txt").write_text("\n".join(self.rapport) + "\n", encoding="utf-8")

    def occupe(self):
        return self.o.sans_attendre and VERROU_UE.exists()

    def script(self, nom, *args, delai, env=None):
        """Un de nos scripts bash (ils prennent un verrou), surveillé."""
        verrou = "verrou_ue" if nom == "essai.sh" or args[:1] == ("importer",) else "verrou"
        attente = min(self.attente, 120) if verrou in self.bloques else self.attente
        code, t = lancer(bash(), (ICI / nom).as_posix(), *args, delai=delai, attente=attente, env=env)
        if code == "verrou":
            self.bloques.add(verrou)
        else:
            self.bloques.discard(verrou)
        return code, t

    def controle(self):
        args = [sys.executable, RACINE / "tools" / "verif_histoires.py", self.id] + (["--chemins"] if self.o.chemins else [])
        code, t = lancer(*args)
        (self.d / "controle.txt").write_text(t, encoding="utf-8")
        return code == 0, t

    def modeles(self, controle):
        """Construit et importe ce que le contrôle dit absent, et rien d'autre. Vrai s'il faut recontrôler."""
        maillages = sorted(set(re.findall(r"maillage absent /Game/Histoires/Dur/(\w+)", controle)))
        absents = sorted(set(re.findall(r"(?:image absente images|son absent sons)/(\S+)", controle)))
        if not (maillages or absents):
            return False
        g, a_faire, main = generateurs(), {}, []
        for f in absents:
            if (self.id, f) in g:
                outil, nom = g[self.id, f]
                a_faire.setdefault(outil, []).append(nom)
            else:
                main.append(f)
        construire = [m for m in maillages if not ((DUR / m / f"{m}.fbx").exists() and (DUR / m / "fiche.json").exists())]
        liste = ", ".join(maillages + [f for f in absents if f not in main])
        if main:
            self.rapport.append("Modèles : aucun script ne fabrique " + ", ".join(main))
        if not liste:
            return False
        if self.o.plan or self.o.sans_modeles or self.occupe():
            self.rapport.append(f"Modèles à construire ou importer (pas fait) : {liste}")
            return False
        journal = []

        def note(quoi, res):
            code, t = res
            journal.append(f"== {quoi} : {code}\n{t}")
            if code != 0:
                self.rapport.append(f"  {quoi} : échec ({code}), voir modeles.txt")

        if a_faire.get("plat"):
            note("documents à plat", lancer(sys.executable, RACINE / "tools" / "dur_images.py", *a_faire["plat"]))
        if a_faire.get("son"):
            note("sons", lancer(sys.executable, RACINE / "tools" / "dur_sons.py", *a_faire["son"]))
        if a_faire.get("rendu"):
            note("images rendues", self.script("modeles.sh", "images", *a_faire["rendu"], delai=600 + 900 * len(a_faire["rendu"])))
        if construire:
            note("modèles", self.script("modeles.sh", "construire", *construire, delai=900 + 600 * len(construire)))
        importer = [m for m in maillages if (DUR / m / f"{m}.fbx").exists() and (DUR / m / "fiche.json").exists()]
        if importer and self.o.sans_essais:
            self.rapport.append("  pas importés (--sans-essais) : " + ", ".join(importer))
        elif importer:
            note("import dans Unreal", self.script("modeles.sh", "importer", *importer, delai=2400 + 120 * len(importer)))
        (self.d / "modeles.txt").write_text("\n".join(journal), encoding="utf-8")
        self.rapport.append(f"Modèles construits ou importés : {liste}")
        return True

    def voix(self):
        n, sans = voix_manquantes(self.id)
        if n is None:
            self.rapport.append(f"Voix : impossible de les compter {sans}")
            return
        if n and not (self.o.sans_voix or self.o.plan or self.occupe()):
            code, t = self.script("voix.sh", self.id, delai=1200 + 90 * n)
            (self.d / "voix.txt").write_text(t, encoding="utf-8")
            reste, sans = voix_manquantes(self.id)
            arret = {"delai": " ; arrêtée, trop longue", "verrou": " ; pas lancée, carte graphique occupée"}.get(code, "")
            self.rapport.append(f"Voix : {n - (reste or 0)} générée(s), {reste} manquante(s){arret} (détail : voix.txt)")
        else:
            self.rapport.append(f"Voix : {n} à générer" + (" (pas fait)" if n else ""))
        if sans:
            self.rapport.append("  sans « voix_en » : " + ", ".join(sans))
        try:
            prises = json.loads((DOSSIER / self.id / "voix" / "prises.json").read_text(encoding="utf-8"))
            mauvaises = [k for k, v in prises.items() if not v.get("conforme", True)]
            if mauvaises:
                self.rapport.append(f"  {len(mauvaises)} prise(s) hors norme à réécouter : {', '.join(mauvaises[:6])}{'…' if len(mauvaises) > 6 else ''}")
        except (OSError, ValueError):
            pass

    def liste_essais(self):
        h = charger(self.id)
        essais = Sim(h).essais(self.o.complet)
        for x in essais:
            x["cle"], x["sobre"] = re.sub(r"\W", "_", x["fin"]), False
        texte = json.dumps(h, ensure_ascii=False)
        if self.o.sobre and ('"sobre"' in texte or '"images": "' in texte):
            x = min(Sim(h, True).essais(True), key=lambda x: (x["injouable"], len(x["etapes"])))
            essais.append({**x, "cle": "sobre", "sobre": True})
        return essais

    def options(self, x, depart, choix):
        r = []
        if choix:
            r.append("-VCHistoireChoix=" + ",".join(map(str, choix)))
        if depart:
            r.append("-VCHistoireEtape=" + depart)
        if x["rate"]:
            r.append("-VCHistoireRate")
        if x["sobre"]:
            r.append("-VCImagesDures=0")
        return r

    def cle(self, x):
        """Ce dont dépend un essai : histoire.json et les options. Les voix n'en font pas partie."""
        source = (DOSSIER / self.id / "histoire.json").read_bytes()
        opts = self.options(x, x["depart"], x["choix"])
        return hashlib.sha1(source + " ".join(opts).encode()).hexdigest()[:12]

    def delai(self, x):
        """Secondes laissées au jeu."""
        if self.o.delai or os.environ.get("VC_DELAI"):
            return int(self.o.delai or os.environ["VC_DELAI"])
        if "essai" not in self.durees:
            self.durees["essai"] = duree.Duree(self.id, duree.ESSAI).fins()
        prevu = sum(self.durees["essai"].get(x["fin"], {}).values())
        return int(min(3700, max(1200, 2 * prevu + 420)))

    def jouer(self, nom, dossier, x, depart, choix):
        """Un lancement du jeu : (réussi, remarques, arrêté au délai)."""
        delai = self.delai(x)
        log = dossier.parent / (nom + ".log")
        log.unlink(missing_ok=True)
        code, t = self.script("essai.sh", nom, self.id, *self.options(x, depart, choix), delai=delai + 180, env={"VC_DELAI": str(delai)})
        if code == "verrou":
            return False, [f"pas lancé : verrou Unreal pris depuis plus de {self.o.attente_max:g} h"], True
        trop = code == "delai" or bool(re.search(r"(?m)^code (124|137)\s*$", t))
        ok, notes = lire_journal(dossier, x)
        if trop:
            notes.insert(0, f"essai arrêté au bout de {delai // 60} min (bloqué ?)")
        return ok, notes, trop

    def essai(self, x):
        """Un essai, repris depuis le début s'il échoue après un départ en cours de route."""
        nom = f"fab_{self.id}_{x['cle']}"
        dossier = RACINE / "out" / "essais" / nom
        cle = self.cle(x)
        ancien = self.etat.get(x["cle"], {})
        if ancien.get("cle") == cle and ancien.get("ok") and not self.o.refaire and dossier.is_dir():
            sig = tri.analyser(dossier, self.id, x["sobre"])      # le tri a pu s'améliorer depuis
            return {**ancien, "signales": sig, "deja": True}
        if self.occupe():
            return None
        t0 = time.time()
        ok, notes, trop = self.jouer(nom, dossier, x, x["depart"], x["choix"])
        if not ok and not trop and x["depart"] and (dossier / "journal.txt").exists() and not self.occupe():
            entier = next((y for y in Sim(charger(self.id), x["sobre"]).essais(True) if y["fin"] == x["fin"]), None)
            if entier:
                ok, notes, trop = self.jouer(nom, dossier, x, None, entier["choix"])
                notes.insert(0, f"échec en partant de « {x['depart']} », relancé depuis le début")
        r = {"cle": cle, "ok": ok, "notes": notes, "dossier": dossier.relative_to(RACINE).as_posix(),
             "minutes": round((time.time() - t0) / 60, 1), "journal": (dossier / "journal.txt").exists(), "trop": trop}
        images = list(dossier.glob("*.png"))
        r["images"] = len(images)
        if images:
            r["signales"] = tri.analyser(dossier, self.id, x["sobre"])
            planche.planche(dossier, dossier / "planche.jpg", colonnes=4, largeur=480, par_page=24)
            if not x["sobre"]:
                r["vus"] = catalogue.captures(dossier, self.id)
        return r

    def essais(self):
        essais = self.liste_essais()
        if self.o.fins:
            voulues = set(self.o.fins.split(","))
            essais = [x for x in essais if {x["fin"], x["nom_fin"]} & voulues]
        self.rapport.append(f"Essais : {len(essais)} chemin(s)")
        for x in essais:
            titre = f"  {x['fin']} ({x['nom_fin']}{', sobre' if x['sobre'] else ''})"
            joueur = self.durees.get("joueur", {}).get(x["fin"])
            if joueur:
                titre += f" ≈ {duree.minutes(joueur):.0f} min de jeu"
            opts = " ".join(self.options(x, x["depart"], x["choix"]))
            if x["injouable"]:
                self.rapport.append(f"{titre} : PAS JOUABLE par l'essai (étape à laisser expirer ou voiture à abîmer), à voir à la main")
                continue
            if self.o.plan:
                self.rapport.append(f"{titre} : {len(x['etapes'])} étapes, {opts or 'sans option'}, délai {self.delai(x) // 60} min"
                                    + ("" if x["verifie"] else " (rejeu incertain)"))
                continue
            r = self.essai(x)
            if r is None:
                self.rapport.append(f"{titre} : pas lancé, verrou Unreal pris")
                continue
            deja = r.pop("deja", False)
            self.etat[x["cle"]] = r
            sig = r.get("signales", {})
            fait = " (déjà fait)" if deja else f", essai de {r['minutes']} min"
            self.rapport.append(f"{titre} : {'ok' if r['ok'] else 'ÉCHEC'}{fait}, "
                                f"{r.get('images', 0)} captures, {len(sig)} signalée(s) — {r['dossier']}/planche.jpg")
            self.rapport += [f"    {n}" for n in r.get("notes", [])[:5]]
            self.rapport += [f"    {k} : {', '.join(v)}" for k, v in list(sig.items())[:6]]
            self.noter()
            if not r.get("journal") and not r.get("images") and not r.get("trop"):
                self.rapport.append("  arrêt : le jeu ne démarre pas, inutile d'essayer les autres fins")
                break
        sim = Sim(charger(self.id))
        atteignables = sim.fins()
        perdues = [n for n, e in sim.etapes.items() if e.get("type") == "fin" and n not in atteignables]
        if perdues:
            self.rapport.append("  fins qu'aucune suite de choix n'atteint : " + ", ".join(perdues))

    def planche_resume(self):
        """Toute l'histoire en une ou deux pages, les captures douteuses en tête."""
        h = charger(self.id)
        connus = {n for n, e in h.get("etapes", {}).items() if e.get("type") == "fin"} | {"sobre"}
        dossiers = [(RACINE / v["dossier"], v.get("signales", {})) for k, v in self.etat.items()
                    if k in connus and v.get("dossier") and (RACINE / v["dossier"]).is_dir()]
        if not dossiers:
            return
        r = planche.resume(dossiers, self.d / "resume.jpg")
        self.bilan["douteuses"] = r["douteuses"]
        if r["pages"]:
            self.rapport.append(f"À regarder : {', '.join(Path(f).relative_to(RACINE).as_posix() for f in r['pages'])} "
                                f"({r['gardees']} captures sur {r['total']}, {r['douteuses']} douteuses en tête"
                                + (f", {r['ecartees']} non montrées" if r["ecartees"] else "") + ")")

    def atteintes(self):
        """(fins réussies par un essai à jour, fins de l'histoire, fins que l'essai ne sait pas jouer)."""
        fins = [n for n, e in charger(self.id)["etapes"].items() if e.get("type") == "fin"]
        essais = {x["cle"]: x for x in self.liste_essais()}
        ok = sum(1 for n in fins if (x := essais.get(n)) and self.etat.get(n, {}).get("ok") and self.etat[n].get("cle") == self.cle(x))
        return ok, len(fins), sum(1 for n in fins if essais.get(n, {}).get("injouable"))

    def faire(self):
        sain, texte = self.controle()
        if self.modeles(texte):
            sain, texte = self.controle()
        lignes = texte.strip().splitlines()
        tete = next((l for l in lignes if l.startswith(f"{self.id} : ")), lignes[-1] if lignes else "?")
        self.rapport.append("Contrôle : " + tete.split("—")[-1].strip())
        self.rapport += ["  " + l.strip() for l in lignes if l.strip().startswith(("ERREUR", "Traceback"))][:8]
        self.bilan["controle"] = sain
        try:
            self.durees["joueur"] = duree.Duree(self.id).fins()
            self.bilan["duree"] = duree.resumer(self.id)
            self.rapport.append(f"Durée de jeu estimée : {self.bilan['duree']} (cible {duree.CIBLE[0]} à {duree.CIBLE[1]} min)")
        except Exception as e:
            self.rapport.append(f"Durée de jeu : pas estimée ({type(e).__name__} : {e})")
        douteux = tri.plans_douteux(self.id)
        if douteux:
            self.rapport.append(f"Cadrages à vérifier (calculés) : {len(douteux)}")
            self.rapport += [f"  {e} plan {n} : {', '.join(s)}" for e, n, s in douteux[:8]]
        if not sain and not (self.o.forcer or self.o.plan):
            self.rapport.append("Arrêt : corriger les erreurs du contrôle (ou --forcer).")
            return 1
        self.voix()
        self.noter()
        if not self.o.sans_essais:
            self.essais()
        rates = [k for k, v in self.etat.items() if not v.get("ok")]
        if not self.o.plan:
            self.planche_resume()
        if not self.o.plan and not self.o.sans_essais:
            catalogue.ecrire_vus(catalogue.lire_vus())
            lancer(sys.executable, ICI / "catalogue.py")
            self.rapport.append("Reste à faire par le modèle : regarder resume.jpg, puis catalogue.py --valider / --rejeter, et la ligne du journal.")
        return 1 if rates or not sain else 0

    def consigner(self, erreur=""):
        """La ligne de l'histoire dans out/fabrique/resume.txt."""
        if self.o.plan:
            return
        if erreur:
            self.bilan["erreur"] = erreur
        try:
            self.bilan["fins"] = self.atteintes()
        except Exception:
            pass
        self.bilan["date"] = time.strftime("%d/%m %H:%M")
        (self.d / "bilan.json").write_text(json.dumps(self.bilan, ensure_ascii=False), encoding="utf-8")


def resume():
    """out/fabrique/resume.txt : une ligne par histoire passée à la fabrique."""
    lignes = []
    for f in sorted(FABRIQUE.glob("*/bilan.json")):
        try:
            b = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ok, total, injouables = b.get("fins", (0, 0, 0))
        l = (f"{f.parent.name} : fins {ok}/{total}" + (f" (dont {injouables} pas jouables par l'essai)" if injouables else "")
             + f", {b.get('douteuses', '?')} capture(s) douteuse(s), {b.get('duree', 'durée ?')}, "
             + f"{(f.parent / 'rapport.txt').relative_to(RACINE).as_posix()} [{b.get('date', '?')}]")
        if b.get("controle") is False:
            l += " — CONTRÔLE EN ÉCHEC"
        if b.get("erreur"):
            l += f" — ERREUR : {b['erreur']}"
        lignes.append(l)
    if lignes:
        (FABRIQUE / "resume.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    return lignes


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("histoires", nargs="*")
    for k in ("tout", "plan", "sans-voix", "sans-essais", "sans-modeles", "sans-attendre", "complet", "sobre", "chemins", "refaire", "forcer"):
        a.add_argument("--" + k, action="store_true")
    a.add_argument("--fins", default="")
    a.add_argument("--sauf", default="")
    a.add_argument("--delai", type=int, default=0)
    a.add_argument("--attente-max", type=float, default=4.0)
    o = a.parse_args()
    ids = list(dict.fromkeys(o.histoires + (toutes() if o.tout else [])))
    ids = [i for i in ids if i not in o.sauf.split(",")]
    if not ids:
        a.error("donner au moins une histoire, ou --tout")
    for i in ids:
        if not (DOSSIER / i / "histoire.json").exists():
            sys.exit(f"pas d'histoire « {i} » dans {DOSSIER}")
    code = 0
    for n, ident in enumerate(ids, 1):
        if len(ids) > 1:
            print(f"== {ident} ({n}/{len(ids)}), {time.strftime('%H:%M')}", flush=True)
        f, erreur, stop = None, "", False
        try:
            f = Fabrique(o, ident)
            code |= f.faire()
        except KeyboardInterrupt:
            code, erreur, stop = 130, "interrompue au clavier", True
        except Exception as e:                  # une histoire qui casse n'arrête pas les autres
            code, erreur = 1, f"{type(e).__name__} : {e}"[:200]
            if f:
                f.rapport.append("ERREUR de la fabrique :\n" + traceback.format_exc())
            else:
                print(traceback.format_exc())
        if f:
            f.consigner(erreur)
            f.noter()
            if len(ids) == 1:
                print("\n".join(f.rapport))
                if not o.plan:
                    print(f"Rapport : {(f.d / 'rapport.txt').relative_to(RACINE).as_posix()}")
            elif o.plan:
                print("\n".join(f.rapport[1:]))
        if not o.plan:
            resume()                            # à chaque histoire : il reste quelque chose si la file est coupée
        if stop:
            break
    if not o.plan:
        lignes = resume()
        if len(ids) > 1:
            print("\n".join(l for l in lignes if l.split(" : ")[0] in ids))
        print(f"Résumé : {(FABRIQUE / 'resume.txt').relative_to(RACINE).as_posix()}")
    return code


if __name__ == "__main__":
    sys.exit(main())
