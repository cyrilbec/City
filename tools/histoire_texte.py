"""Noms et données globales de l'histoire : texte résolu, conversion des noms écrits en clair, passages à relire.

    python tools/histoire_texte.py resolu dp.p.2.e3.m2        le fichier, références remplacées (lecture)
    python tools/histoire_texte.py resolu tout --sortie DIR   tout l'arbre résolu, même arborescence (export vers le jeu)
    python tools/histoire_texte.py convertir                  ce qui serait converti (noms et années écrits en clair)
    python tools/histoire_texte.py convertir --ecrire [id…]   convertit ses propres fichiers, ou ceux nommés
    python tools/histoire_texte.py noms                       passages marqués « tient au nom », à relire après un changement
    python tools/histoire_texte.py globales                   les données globales et leur valeur calculée

Sans dépendance. Syntaxe des références : monde/histoire/LISEZMOI.md, « Noms et données globales ».
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from commun import histoire as H   # noqa: E402


def ecrire(f, d):
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("commande", choices=["resolu", "convertir", "noms", "globales"])
    p.add_argument("ids", nargs="*")
    p.add_argument("--histoire", default="dernieres_peaux")
    p.add_argument("--sortie", help="dossier où écrire l'arbre résolu (resolu tout)")
    p.add_argument("--ecrire", action="store_true", help="convertir : écrire les fichiers au lieu de compter")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    h = H.charger(a.histoire)
    code = 0
    for ou, quoi in h.noms.defauts:
        print("référence  %-22s %s" % (ou, quoi))
        code = 1
    if a.commande == "resolu":
        if a.ids == ["tout"]:
            if not a.sortie:
                p.error("resolu tout demande --sortie DOSSIER")
            racine = Path(a.sortie)
            for i, d in h.fiches.items():
                ecrire(racine / h.chemins[i].relative_to(h.dossier), d)
            for l, d in h.demandes.items():
                ecrire(racine / "demandes" / (l + ".json"), d)
            print("%d fichiers résolus dans %s" % (len(h.fiches) + len(h.demandes), racine))
        else:
            for i in a.ids:
                if i not in h.fiches:
                    print("fichier « %s » inconnu" % i)
                    code = 1
                else:
                    print(json.dumps(h.fiches[i], ensure_ascii=False, indent=1))
    elif a.commande == "convertir":
        total = 0
        for i, d in h.brut.items():
            if a.ids and i not in a.ids:
                continue
            neuf, n = H.convertir(h, i, d)
            if n:
                total += n
                print("%-24s %d chaînes" % (i, n))
                if a.ecrire:
                    ecrire(h.chemins[i], neuf)
        for l, d in h.demandes_brut.items():
            if a.ids and "demandes/" + l not in a.ids:
                continue
            neuf, n = H.convertir(h, "demandes/" + l, d)
            if n:
                total += n
                print("%-24s %d chaînes" % ("demandes/" + l, n))
                if a.ecrire:
                    ecrire(h.dossier / "demandes" / (l + ".json"), neuf)
        print("%d chaînes %s" % (total, "converties" if a.ecrire else "à convertir (--ecrire pour le faire)"))
    elif a.commande == "noms":
        n = 0
        for i, e in h.noms.globales.items():
            if "relire" in e:
                print("g:%-20s %s" % (i, e["relire"]))
        for i, d in h.brut.items():
            for t in d.get("tient_au_nom", []):
                n += 1
                print("%-24s {%s}  « %s »\n%26s%s" % (i, t["ref"], t["passage"], "", t["pourquoi"]))
        print("%d passages marqués « tient au nom »" % n)
    else:
        for i, e in h.noms.globales.items():
            print("%-18s %-28s %s" % (i, h.noms.globale(i), e.get("calcul", "")))
    return code


if __name__ == "__main__":
    sys.exit(main())
