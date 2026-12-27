"""Inventaire des scripts et des assets : lecture seule, rien n'est déplacé ni modifié hors de docs/inventaire/. Python ordinaire, moins d'une minute.

    python tools/inventaire.py [scripts] [ressources] [unreal]      défaut : les trois

Écrit docs/inventaire/ : scripts.csv, fonctions_copiees.csv ; ressources.csv, fichiers_doubles.csv ; unreal_dossiers.csv, unreal_doubles.csv.
Un « usage » est une citation du nom dans le code, les données ou les documents : un nom fabriqué à l'exécution échappe à la recherche, un mot courant
en crée de faux. À vérifier à la main avant toute suppression. La synthèse écrite est dans docs/INVENTAIRE.md.
"""
import ast
import csv
import hashlib
import os
import re
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "docs" / "inventaire"
CONTENU = RACINE / "unreal" / "VieuxCarre" / "Content"
TEXTE = {".py", ".md", ".sh", ".ps1", ".json", ".cpp", ".h", ".inl", ".cs", ".ini", ".csv", ".rs", ".txt"}
CODE = {".py", ".sh", ".ps1", ".cpp", ".h", ".inl", ".cs", ".ini", ".json", ".rs"}
ZONES = [      # premier motif trouvé dans le chemin : la zone que sert le fichier
    ("bayou", r"bayou"), ("garden", r"/gd_|garden"), ("fleuve", r"fleuve"), ("montagne", r"montagne"), ("monde", r"/carte|socle|catalogue_modeles"),
    ("histoires", r"histoires|/dur|royal|ecrit_recit"), ("armes", r"armes"), ("faune", r"faune|animaux|oiseaux|mule"),
    ("personnages", r"heros|remy|camille|robe|visage|mh_|_mh|tetes|personnage|passants|people|regard|posture|pieds|poignets|expressions|os_ik"),
    ("modeles", r"kit3d|/modele"), ("references", r"^references")]


def suivis():
    r = subprocess.run(["git", "ls-files", "-z"], cwd=RACINE, capture_output=True, check=True).stdout.decode("utf-8")
    return [f for f in r.split("\0") if f and not f.startswith((".claude/", "docs/inventaire/", "docs/INVENTAIRE.md", "tools/inventaire.py")) and (RACINE / f).is_file()]


def ecrit(nom, entete, lignes):
    SORTIE.mkdir(parents=True, exist_ok=True)
    with open(SORTIE / nom, "w", encoding="utf-8", newline="") as f:
        e = csv.writer(f, delimiter=";", lineterminator="\n")
        e.writerow(entete)
        e.writerows(lignes)
    print("%-26s %5d lignes" % (nom, len(lignes)), flush=True)


def zone(f):
    return next((z for z, m in ZONES if re.search(m, f)), "commun" if f.startswith(("tools/", "unreal/")) else "ville")


def genre(f, src, imports, principal):
    n = Path(f).stem
    if re.match(r"(jeu_|planche|capture|sonde|essai_|test_)|.*(_essai|_test|_vues?|_vue|_apercu|_passes|_comparaison|_planche)$|apercu_", n):
        return "essai ou capture"
    if re.match(r"(verif|controle|simule_|precision_|ecarts)|.*_controle$|valider$", n):
        return "contrôle"
    if re.search(r"_assets$|^assets$", n):
        return "téléchargement"
    if re.search(r"sons|sonores|voix|^son_", n):
        return "sons"
    if "unreal" in imports:
        return "Unreal"
    if "bpy" in imports:
        return "Blender" if principal else "Blender, module"
    return "Python" if principal else "module"


def dates():
    """Dernier commit de chaque fichier, en une seule lecture du journal."""
    r = subprocess.run(["git", "-c", "core.quotepath=off", "log", "--format=@%as", "--name-only"], cwd=RACINE, capture_output=True, check=True).stdout.decode("utf-8")
    d, jour = {}, ""
    for li in r.splitlines():
        if li.startswith("@"):
            jour = li[1:]
        elif li:
            d.setdefault(li, jour)
    return d


def scripts(fichiers):
    textes = {f: (RACINE / f).read_text(encoding="utf-8", errors="replace") for f in fichiers if Path(f).suffix in TEXTE and (RACINE / f).stat().st_size < 3e6}
    mots = {f: set(re.findall(r"\w+", t)) for f, t in textes.items()}
    quand, lignes, fonctions = dates(), [], defaultdict(list)
    cibles = [f for f in fichiers if f.endswith((".py", ".sh", ".ps1"))]
    for f in cibles:
        src, n = textes[f], Path(f).stem
        doc, imports, principal = "", set(), True
        if f.endswith(".py"):
            try:
                arbre = ast.parse(src)
            except SyntaxError as e:
                doc = "ERREUR DE SYNTAXE : %s" % e
            else:
                doc = (ast.get_docstring(arbre) or "").strip().split("\n")[0]
                for a in ast.walk(arbre):
                    if isinstance(a, ast.Import):
                        imports |= {x.name.split(".")[0] for x in a.names}
                    elif isinstance(a, ast.ImportFrom) and a.module:
                        imports.add(a.module.split(".")[0])
                    if isinstance(a, ast.FunctionDef) and a.end_lineno - a.lineno >= 5:
                        corps = a.body[1:] if ast.get_docstring(a) else a.body
                        cle = hashlib.md5((ast.dump(a.args) + "".join(ast.dump(b) for b in corps)).encode()).hexdigest()
                        fonctions[cle].append((a.name, a.end_lineno - a.lineno + 1, f, a.lineno))
                principal = "__main__" in src or "sys.argv" in src or "unreal" in imports or any(isinstance(b, (ast.Expr, ast.For)) and not isinstance(getattr(b, "value", None), ast.Constant) for b in arbre.body)
        else:
            doc = next((x.lstrip("# ") for x in src.splitlines() if x.startswith("#") and not x.startswith("#!")), "")
        citent = [g for g in textes if g != f and n in mots[g] and (len(n) > 6 or re.search(r"\b%s\.(py|sh|ps1)\b|(import|from)\s+(\w+\.)?%s\b|import .*\b%s\b" % (n, n, n), textes[g]))]
        if n.startswith("gd_lieux_"):                    # chargés par nom composé (importlib) : la recherche ne les voit pas
            citent.append("tools/gd_lieux.py")
        code = [g for g in citent if Path(g).suffix in CODE]
        docs = [g for g in citent if Path(g).suffix not in CODE]
        lignes.append([f, zone(f), genre(f, src, imports, principal), src.count("\n") + 1, quand.get(f, "non commité"), len(code), len(docs), " ".join(code[:4]), " ".join(docs[:3]), doc[:200]])
    ecrit("scripts.csv", ["script", "zone", "genre", "lignes", "dernier_commit", "cite_par_code", "cite_par_docs", "exemples_code", "exemples_docs", "role"], sorted(lignes))
    copies = [[v[0][0], v[0][1], len(v), v[0][1] * (len(v) - 1), " ".join("%s:%d" % (x[2], x[3]) for x in v)] for v in fonctions.values() if len(v) > 1]
    ecrit("fonctions_copiees.csv", ["fonction", "lignes", "copies", "lignes_en_trop", "ou"], sorted(copies, key=lambda x: -x[3]))
    return textes


# ------------------------------------------------------------------ assets/
BLOCS = {"generateur_sons", "generateur_voix"}          # outils entiers : comptés, jamais fouillés
TELECHARGEURS = ("tools/assets.py", "tools/bayou_assets.py", "tools/montagne_assets.py", "assets/CREDITS.md")


def unites(base):
    """Une ligne par ressource : dossier d'un modèle, d'une matière, d'un personnage, d'une voiture ; les sons par dossier."""
    for d in sorted(base.iterdir()):
        if d.is_file():
            if d.name != "CREDITS.md":
                yield d
        elif d.name in BLOCS | {"skies", "statue", "dress", "voix", "references"}:
            yield d
        elif d.name in ("bayou", "interieurs", "montagne"):
            for s in sorted(d.iterdir()):
                yield from sorted(s.iterdir())
        elif d.name == "models":
            for s in sorted(d.iterdir()):
                yield from (sorted(s.iterdir()) if s.name == "faune" else [s])
        else:
            yield from sorted(d.iterdir())


def ressources(textes):
    code = {f: x for f, x in textes.items() if Path(f).suffix in CODE and f not in TELECHARGEURS}
    cite = lambda nom, x: nom in x if len(nom) > 5 else re.search(r"(?<!\w)%s(?!\w)" % re.escape(nom), x) is not None
    base, lignes, tailles = RACINE / "assets", [], defaultdict(list)
    credits = textes["assets/CREDITS.md"]
    for u in unites(base):
        rel = u.relative_to(base).as_posix()
        if u.name in BLOCS:
            fs = None
        else:
            fs = [u] if u.is_file() else [x for x in u.rglob("*") if x.is_file()]
            for x in fs:
                tailles[x.stat().st_size].append(x)
        nom = u.stem if u.is_file() else u.name
        base_nom = re.sub(r"_(diff|nor_gl|nor_dx|arm|rough|disp|ao|spec|alpha|[1248]k)\b.*", "", nom)
        citent = [f for f, x in code.items() if cite(base_nom, x)]
        listes = [f for f in TELECHARGEURS if cite(base_nom, textes.get(f, ""))]
        lignes.append([rel, rel.split("/")[0], len(fs) if fs else "", round(sum(x.stat().st_size for x in fs) / 1e6, 2) if fs else "",
                       "oui" if cite(base_nom, credits) else "par dossier ou non", " ".join(listes), len(citent), " ".join(citent[:4])])
    ecrit("ressources.csv", ["ressource", "famille", "fichiers", "mo", "nommee_dans_credits", "listes", "cite_par_code", "exemples"], lignes)
    doubles = []
    for t, fs in tailles.items():
        if t > 4096 and len(fs) > 1:
            par = defaultdict(list)
            for x in fs:
                with open(x, "rb") as fh:
                    par[hashlib.file_digest(fh, "md5").hexdigest()].append(x.relative_to(base).as_posix())
            doubles += [[round(t / 1e6, 3), len(v), round(t * (len(v) - 1) / 1e6, 3), " | ".join(v)] for v in par.values() if len(v) > 1]
    ecrit("fichiers_doubles.csv", ["mo", "copies", "mo_en_trop", "fichiers"], sorted(doubles, key=lambda x: -x[2]))


# ------------------------------------------------------------------ Content/ d'Unreal (hors dépôt)
def unreal():
    par_dossier, par_nom = defaultdict(lambda: [0, 0]), defaultdict(list)
    for d, _, fs in os.walk(CONTENU):
        rel = Path(d).relative_to(CONTENU).as_posix()
        if rel.startswith("__") or rel == ".":
            continue
        for f in fs:
            if f.endswith(".uasset"):
                t = os.stat(os.path.join(d, f)).st_size
                k = par_dossier["/".join(rel.split("/")[:2])]
                k[0] += 1
                k[1] += t
                par_nom[f[:-7].lower()].append((rel, t))
    ecrit("unreal_dossiers.csv", ["dossier", "assets", "mo"], [[k, v[0], round(v[1] / 1e6, 1)] for k, v in sorted(par_dossier.items())])
    d = [[n, len(v), round((sum(t for _, t in v) - max(t for _, t in v)) / 1e6, 2), " | ".join("%s (%.2f Mo)" % (r, t / 1e6) for r, t in v)]
         for n, v in par_nom.items() if len({r.split("/")[0] for r, _ in v}) > 1]
    ecrit("unreal_doubles.csv", ["nom", "copies", "mo_en_trop_possible", "ou"], sorted(d, key=lambda x: -x[2]))


def main():
    choix = sys.argv[1:] or ["scripts", "ressources", "unreal"]
    t = time.time()
    if {"scripts", "ressources"} & set(choix):
        fichiers = suivis()
        textes = scripts(fichiers)
        if "ressources" in choix:
            ressources(textes)
    if "unreal" in choix:
        unreal()
    print("%.0f s" % (time.time() - t))


if __name__ == "__main__":
    main()
