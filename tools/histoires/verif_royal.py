"""Contrôle les contenus de « Long Live Royal » (docs/royal), sans Unreal.

    python tools/histoires/verif_royal.py [dossier]

Vérifie que chaque lettre, rumeur, rencontre et casse a ses champs et ses
rubriques (bible, section 12), que les quarante casses sont bien quarante,
dans l'ordre des années, avec des présences possibles, et que les renvois
entre fichiers (L07, R02, T10, C3, X5, « n° 21 ») désignent quelque chose,
et que chaque croisée de DILEMMES.md a sa situation, ce qu'elle oppose et au
moins deux options. Vérifie aussi les langues (voix en anglais, sous-titres
français) : dans les fiches (`FICHES`), les lettres, rumeurs, rencontres et derniers
coups, toute phrase citée a son
anglais devant (« "English." [FR : « français »] »), tout couplet est en deux
blocs, l'anglais puis `FR` puis le français ; dans scenes/, chaque réplique
numérotée est suivie de sa ligne `FR`, qui tient dans un sous-titre.
Code 1 si un défaut est trouvé.
"""
import re
import sys
from pathlib import Path

RACINE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "docs" / "royal"

# type de contenu -> (dossier, préfixe, nombre attendu, champs d'en-tête, rubriques)
FORMATS = {
    "lettre": ("lettres", "L", 20,
               ["type", "demandeur", "quartier", "disponible", "vengeance", "légende", "rumeur"],
               ["Texte de la lettre", "Service demandé", "Étapes", "Issue en force",
                "Issue en finesse", "Couplet gagné", "Suite"]),
    "rumeur": ("rumeurs", "R", 10, ["type", "qui", "où", "condition"], ["Texte", "Note"]),
    "rencontre": ("rencontres", "T", 10, ["type", "lieu", "personnage", "disponible"],
                  ["Situation", "Issue A", "Issue B", "Retour possible"]),
    "casse": ("casses", "C", 4,
              ["type", "région", "complice", "cible", "butin", "légende", "rumeur"],
              ["Repérage", "Trois approches", "Imprévu", "Fuite",
               "Passager et conversation du retour", "Suite"]),
}
JAUGE = re.compile(r"force\s*([+−-]?\d+)\s*/\s*finesse\s*([+−-]?\d+)")
BORNES = {"légende": 15, "rumeur": 20}   # effet maximal d'un contenu, en valeur absolue

defauts = []


def defaut(ou, quoi):
    defauts.append(f"{ou} : {quoi}")


def nombre(texte):
    return int(texte.replace("−", "-"))


def lire(fichier):
    texte = fichier.read_text(encoding="utf-8")
    champs = dict(re.findall(r"^- ([^:\n]+?)s? : (.+)$", texte, re.M))
    rubriques = [r.strip() for r in re.findall(r"^## (.+)$", texte, re.M)]
    return texte, champs, rubriques


def contenus():
    connus = set()
    for genre, (dossier, prefixe, attendu, champs_voulus, rubriques_voulues) in FORMATS.items():
        fichiers = sorted((RACINE / "contenus" / dossier).glob("*.md"))
        if len(fichiers) != attendu:
            defaut(dossier, f"{len(fichiers)} fichiers, {attendu} attendus")
        for rang, fichier in enumerate(fichiers, 1):
            code = fichier.name.split("_")[0]
            largeur = 1 if prefixe == "C" else 2
            if code != f"{prefixe}{rang:0{largeur}d}":
                defaut(fichier.name, f"numéro attendu : {prefixe}{rang:0{largeur}d}")
            connus.add(code)
            texte, champs, rubriques = lire(fichier)
            if not texte.startswith(f"# {code} · "):
                defaut(fichier.name, "le titre doit commencer par « # " + code + " · »")
            for champ in champs_voulus:
                if champ not in champs:
                    defaut(fichier.name, f"champ manquant : {champ}")
            if genre != "rumeur" and champs.get("type") != genre:
                defaut(fichier.name, f"type « {champs.get('type')} », attendu « {genre} »")
            if genre == "rumeur" and champs.get("type") not in ("rumeur", "couplet"):
                defaut(fichier.name, "type attendu : rumeur ou couplet")
            for rubrique in rubriques_voulues:
                if not any(r.startswith(rubrique) for r in rubriques):
                    defaut(fichier.name, f"rubrique manquante : {rubrique}")
            for jauge, borne in BORNES.items():
                if jauge in champs_voulus and jauge in champs:
                    m = JAUGE.search(champs[jauge])
                    if not m:
                        defaut(fichier.name, f"{jauge} : écrire « force X / finesse Y »")
                    elif max(abs(nombre(m[1])), abs(nombre(m[2]))) > borne:
                        defaut(fichier.name, f"{jauge} : effet au-delà de ±{borne}")
    return connus


# Qui peut être présent à quel casse (numéros inclus), d'après QUARANTE_CASSES.md
PRESENCES = {"Dell": (1, 35), "Moses": (2, 29), "Ruby": (3, 40), "Doc": (4, 40), "Pearl": (7, 37)}


def quarante_casses():
    texte = (RACINE / "QUARANTE_CASSES.md").read_text(encoding="utf-8")
    blocs = re.split(r"^### ", texte, flags=re.M)[1:]
    if len(blocs) != 40:
        defaut("QUARANTE_CASSES.md", f"{len(blocs)} casses, 40 attendus")
    annee_avant, banques = 0, 0
    for rang, bloc in enumerate(blocs, 1):
        m = re.match(r"(\d\d) · (\d{4}) · ", bloc)
        if not m or int(m[1]) != rang:
            defaut("QUARANTE_CASSES.md", f"casse {rang} : titre attendu « {rang:02d} · année · cible »")
            continue
        annee = int(m[2])
        ou = f"casse {rang:02d}"
        if not 1958 <= annee <= 1975 or annee < annee_avant:
            defaut(ou, f"année {annee} hors de 1958–1975 ou hors d'ordre")
        annee_avant = annee
        for champ in ("Type", "Présents", "Version embellie", "Version vraie", "Révèle"):
            if f"**{champ}**" not in bloc:
                defaut(ou, f"champ manquant : {champ}")
        banques += "**Type** : banque" in bloc
        presents = re.search(r"\*\*Présents\*\* : (.+)", bloc)
        noms = presents[1] if presents else ""
        if "Jack" not in noms:
            defaut(ou, "Jack absent")
        if "Gus" in noms:
            defaut(ou, "Gus n'est jamais sur place")
        for nom, (debut, fin) in PRESENCES.items():
            if nom in noms and not debut <= rang <= fin:
                defaut(ou, f"{nom} ne peut pas être là (présent de {debut} à {fin})")
        if "Ruby" in noms and (annee == 1962 or rang == 9):
            defaut(ou, "Ruby est absente de la fin de 1961 à 1962")
    if banques != 29:
        defaut("QUARANTE_CASSES.md", f"{banques} banques ; le texte en annonce 29")


def croisees():
    """Les choix sans bonne réponse : X1, X2… dans l'ordre, chacun complet."""
    fichier = RACINE / "DILEMMES.md"
    if not fichier.exists():
        return set()
    texte = fichier.read_text(encoding="utf-8")
    connus = set()
    for rang, bloc in enumerate(re.split(r"^### ", texte, flags=re.M)[1:], 1):
        code = f"X{rang}"
        if not bloc.startswith(code + " · "):
            defaut("DILEMMES.md", f"croisée {rang} : titre attendu « {code} · titre »")
            continue
        connus.add(code)
        for champ in ("Où", "Situation", "Ce qui s'oppose", "Canon"):
            if f"- **{champ}**" not in bloc:
                defaut(code, f"champ manquant : {champ}")
        options = re.findall(r"^- \*\*([A-D])\. ", bloc, re.M)
        if len(options) < 2 or options != list("ABCD")[:len(options)]:
            defaut(code, "il faut au moins deux options, A, B… dans l'ordre")
        if f"| {code} |" not in texte:
            defaut(code, "absente du tableau de tête")
    return connus


BILINGUES = ("lettres", "rumeurs", "rencontres", "casses")
# fiches où toute réplique citée a son anglais ; leurs six premières lignes citent l'utilisateur
FICHES = ("PERSONNAGES.md", "MISSIONS.md", "DILEMMES.md", "MEMOIRE.md", "PREPARATIONS.md",
          "QUARANTE_CASSES.md")
CITATION_LONGUE = 30      # en dessous, un mot cité dans une explication n'est pas une réplique
SOUS_TITRE = 84           # deux lignes d'environ quarante caractères


def citations(nom, texte):
    """Toute phrase citée d'au moins trente caractères a son anglais devant elle."""
    for m in re.finditer(r"«[^»]*»", texte):
        devant = texte[max(0, m.start() - 8):m.start()]
        if devant.endswith("[FR : "):
            if not devant.endswith('" [FR : '):
                defaut(nom, f"pas d'anglais devant {m.group()[:40]}")
        elif len(m.group()) >= CITATION_LONGUE:
            defaut(nom, f"en français seulement : {m.group()[:40]}")


def langues():
    """Voix en anglais, sous-titres français : rien de dit ou d'écrit en français seul."""
    for nom in FICHES:
        if (RACINE / nom).exists():
            lignes = (RACINE / nom).read_text(encoding="utf-8").split("\n")
            citations(nom, "\n".join(lignes[6:]))
    for dossier in BILINGUES:
        for fichier in sorted((RACINE / "contenus" / dossier).glob("*.md")):
            texte = fichier.read_text(encoding="utf-8")
            citations(fichier.name, "\n".join(l for l in texte.split("\n") if not l.startswith(">")))
            # couplets : des blocs « > », par paires séparées d'une ligne `FR`
            blocs, dedans = [], False
            lignes = texte.split("\n")
            for n, ligne in enumerate(lignes):
                if ligne.startswith(">") and not dedans:
                    blocs.append(n)
                dedans = ligne.startswith(">")
            if len(blocs) % 2:
                defaut(fichier.name, "un couplet n'a pas ses deux langues")
            for debut in blocs[1::2]:
                if "`FR`" not in lignes[max(0, debut - 3):debut]:
                    defaut(fichier.name, f"ligne {debut + 1} : couplet français sans `FR` au-dessus")
            if dossier in ("lettres", "rumeurs") and "[FR : " not in texte and not blocs:
                defaut(fichier.name, "aucun texte anglais")
    for fichier in sorted((RACINE / "scenes").glob("*.md")):
        lignes = fichier.read_text(encoding="utf-8").split("\n")
        attendu = 1
        for n, ligne in enumerate(lignes):
            m = re.match(r"`(\d\d)` \*\*", ligne)
            if m:
                if int(m[1]) != attendu:
                    defaut(fichier.name, f"réplique {m[1]} : numéro {attendu:02d} attendu")
                attendu = int(m[1]) + 1
                if not (n + 1 < len(lignes) and lignes[n + 1].startswith("`FR` ")):
                    defaut(fichier.name, f"réplique {m[1]} sans ligne `FR`")
            if ligne.startswith("`FR` "):
                for carte in ligne[5:].split(" / "):
                    if len(carte) > SOUS_TITRE:
                        defaut(fichier.name, f"sous-titre de {len(carte)} caractères : {carte[:30]}…")
        if attendu == 1:
            defaut(fichier.name, "aucune réplique numérotée")


def renvois(connus):
    for fichier in sorted(RACINE.rglob("*.md")):
        if fichier.name == "BIBLE.md":
            continue
        texte = fichier.read_text(encoding="utf-8")
        for code in set(re.findall(r"\b(?:[LRT]\d\d|[CX][1-9])\b", texte)):
            if code not in connus:
                defaut(fichier.name, f"renvoi à {code}, qui n'existe pas")
        for numero in re.findall(r"(?:n° |casses? )(\d{1,2})\b", texte):
            if not 1 <= int(numero) <= 40:
                defaut(fichier.name, f"renvoi au casse {numero}, hors de 1 à 40")


if __name__ == "__main__":
    renvois(contenus() | croisees())
    quarante_casses()
    langues()
    for ligne in defauts:
        print(ligne)
    print(f"{len(defauts)} défaut(s) dans {RACINE}")
    sys.exit(1 if defauts else 0)
