"""La fabrique : tout ce qui se répète après l'écriture d'une histoire, en une commande, sans agent qui attend.

    python tools/histoires/fabrique.py <id> [options]

Contrôle (verif_histoires.py), voix manquantes, un essai dans Unreal par fin (chemins.py), tri des captures, planches,
catalogue des lieux, rapport court dans out/fabrique/<id>/rapport.txt. Relancée, elle ne refait que ce qui a échoué,
manque, ou dépend d'un histoire.json changé. Verrous : ceux de voix.sh et essai.sh.

    --plan            montre ce qui serait lancé, sans rien faire d'autre que le contrôle
    --sans-voix       ne génère pas les voix          --sans-essais     ne lance pas Unreal
    --sans-attendre   ne fait ni voix ni essais tant que le verrou Unreal est pris
    --complet         chaque essai part du début (sinon : du dernier acte qui donne la même suite)
    --fins a,b        seulement ces fins (étape ou nom)
    --sobre           ajoute un essai avec les images dures coupées
    --chemins         contrôle aussi les trajets contre les obstacles
    --refaire         oublie les essais déjà réussis  (à faire après une compilation)
    --forcer          essaie même si le contrôle trouve des erreurs
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
from chemins import RACINE, DOSSIER, Sim, charger   # noqa: E402
import tri          # noqa: E402
import catalogue    # noqa: E402

ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}
VERROU_UE = Path(os.environ.get("VC_VERROUS") or RACINE / "out" / "verrous") / "verrou_ue"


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


def lancer(*args):
    r = subprocess.run([str(a) for a in args], cwd=RACINE, env=ENV, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, r.stdout + r.stderr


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
    def __init__(self, o):
        self.o, self.id = o, o.histoire
        self.d = RACINE / "out" / "fabrique" / self.id
        self.d.mkdir(parents=True, exist_ok=True)
        try:
            self.etat = json.loads((self.d / "etat.json").read_text(encoding="utf-8"))
        except Exception:
            self.etat = {}
        self.rapport = [f"Fabrique « {self.id} », {time.strftime('%d/%m %H:%M')}"]

    def noter(self):
        if self.o.plan:
            return
        (self.d / "etat.json").write_text(json.dumps(self.etat, ensure_ascii=False, indent=1), encoding="utf-8")
        (self.d / "rapport.txt").write_text("\n".join(self.rapport) + "\n", encoding="utf-8")

    def occupe(self):
        return self.o.sans_attendre and VERROU_UE.exists()

    def controle(self):
        args = [sys.executable, RACINE / "tools" / "verif_histoires.py", self.id] + (["--chemins"] if self.o.chemins else [])
        code, t = lancer(*args)
        (self.d / "controle.txt").write_text(t, encoding="utf-8")
        lignes = t.strip().splitlines()
        self.rapport.append("Contrôle : " + (lignes[0].split("—")[-1].strip() if lignes else "?"))
        self.rapport += ["  " + l.strip() for l in lignes if l.strip().startswith(("ERREUR", "Traceback"))][:8]
        return code == 0

    def voix(self):
        n, sans = voix_manquantes(self.id)
        if n is None:
            self.rapport.append(f"Voix : impossible de les compter {sans}")
            return
        if n and not (self.o.sans_voix or self.o.plan or self.occupe()):
            code, t = lancer(bash(), (ICI / "voix.sh").as_posix(), self.id)
            (self.d / "voix.txt").write_text(t, encoding="utf-8")
            reste, sans = voix_manquantes(self.id)
            self.rapport.append(f"Voix : {n - (reste or 0)} générée(s), {reste} manquante(s) (détail : voix.txt)")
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
        if self.o.fins:
            voulues = set(self.o.fins.split(","))
            essais = [x for x in essais if {x["fin"], x["nom_fin"]} & voulues]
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

    def essai(self, x):
        """Un essai, repris depuis le début s'il échoue après un départ en cours de route."""
        nom = f"fab_{self.id}_{x['cle']}"
        dossier = RACINE / "out" / "essais" / nom
        opts = self.options(x, x["depart"], x["choix"])
        source = (DOSSIER / self.id / "histoire.json").read_bytes()
        cle = hashlib.sha1(source + " ".join(opts).encode()).hexdigest()[:12]
        ancien = self.etat.get(x["cle"], {})
        if ancien.get("cle") == cle and ancien.get("ok") and not self.o.refaire and dossier.is_dir():
            sig = tri.analyser(dossier, self.id, x["sobre"])      # le tri a pu s'améliorer depuis
            return {**ancien, "signales": sig, "deja": True}
        if self.occupe():
            return None
        t0 = time.time()
        lancer(bash(), (ICI / "essai.sh").as_posix(), nom, self.id, *opts)
        ok, notes = lire_journal(dossier, x)
        if not ok and x["depart"] and (dossier / "journal.txt").exists() and not self.occupe():
            debut = Sim(charger(self.id), x["sobre"])
            entier = next((y for y in debut.essais(True) if y["fin"] == x["fin"]), None)
            if entier:
                lancer(bash(), (ICI / "essai.sh").as_posix(), nom, self.id, *self.options(x, None, entier["choix"]))
                ok, notes = lire_journal(dossier, x)
                notes.insert(0, f"échec en partant de « {x['depart']} », relancé depuis le début")
        r = {"cle": cle, "ok": ok, "notes": notes, "dossier": dossier.relative_to(RACINE).as_posix(),
             "minutes": round((time.time() - t0) / 60, 1), "journal": (dossier / "journal.txt").exists()}
        images = list(dossier.glob("*.png"))
        r["images"] = len(images)
        if images:
            r["signales"] = tri.analyser(dossier, self.id, x["sobre"])
            lancer(sys.executable, ICI / "planche.py", dossier, dossier / "planche.jpg", "*.png", "4", "480", "24")
            if not x["sobre"]:
                r["vus"] = catalogue.captures(dossier, self.id)
        return r

    def essais(self):
        essais = self.liste_essais()
        self.rapport.append(f"Essais : {len(essais)} chemin(s)")
        for x in essais:
            titre = f"  {x['fin']} ({x['nom_fin']}{', sobre' if x['sobre'] else ''})"
            opts = " ".join(self.options(x, x["depart"], x["choix"]))
            if x["injouable"]:
                self.rapport.append(f"{titre} : PAS JOUABLE par l'essai (étape à laisser expirer ou voiture à abîmer), à voir à la main")
                continue
            if self.o.plan:
                self.rapport.append(f"{titre} : {len(x['etapes'])} étapes, {opts or 'sans option'}" + ("" if x["verifie"] else " (rejeu incertain)"))
                continue
            r = self.essai(x)
            if r is None:
                self.rapport.append(f"{titre} : pas lancé, verrou Unreal pris")
                continue
            deja = r.pop("deja", False)
            self.etat[x["cle"]] = r
            sig = r.get("signales", {})
            duree = " (déjà fait)" if deja else f", {r['minutes']} min"
            self.rapport.append(f"{titre} : {'ok' if r['ok'] else 'ÉCHEC'}{duree}, "
                                f"{r.get('images', 0)} captures, {len(sig)} signalée(s) — {r['dossier']}/planche.jpg")
            self.rapport += [f"    {n}" for n in r.get("notes", [])[:5]]
            self.rapport += [f"    {k} : {', '.join(v)}" for k, v in list(sig.items())[:6]]
            self.noter()
            if not r.get("journal"):
                self.rapport.append("  arrêt : le jeu ne démarre pas, inutile de lancer la suite")
                break
        perdues = [n for n, e in charger(self.id)["etapes"].items() if e.get("type") == "fin" and n not in Sim(charger(self.id)).fins()]
        if perdues:
            self.rapport.append("  fins qu'aucune suite de choix n'atteint : " + ", ".join(perdues))

    def faire(self):
        sain = self.controle()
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
        if not self.o.plan and not self.o.sans_essais:
            catalogue.ecrire_vus(catalogue.lire_vus())
            lancer(sys.executable, ICI / "catalogue.py")
            self.rapport.append("Reste à faire par le modèle : regarder les planches, puis catalogue.py --valider / --rejeter, et la ligne du journal.")
        return 1 if rates or not sain else 0


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("histoire")
    for k in ("plan", "sans-voix", "sans-essais", "sans-attendre", "complet", "sobre", "chemins", "refaire", "forcer"):
        a.add_argument("--" + k, action="store_true")
    a.add_argument("--fins", default="")
    o = a.parse_args()
    if not (DOSSIER / o.histoire / "histoire.json").exists():
        sys.exit(f"pas d'histoire « {o.histoire} » dans {DOSSIER}")
    f = Fabrique(o)
    code = f.faire()
    f.noter()
    print("\n".join(f.rapport))
    if not o.plan:
        print(f"Rapport : {(f.d / 'rapport.txt').relative_to(RACINE).as_posix()}")
    return code


if __name__ == "__main__":
    sys.exit(main())
