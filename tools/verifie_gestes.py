"""Vérifie la table des gestes (unreal/VieuxCarre/Data/gestes.json, chantier M8) contre l'export des passants et le moteur de dialogue.

    python tools/verifie_gestes.py [dossier des passants]      (défaut : out/vieux_carre/passants)

Code 1 si un clip de la table n'existe pour aucun sexe, si un geste du moteur (dialogue/src/moteur.rs) manque à la table
ou si la table nomme un geste ou une émotion que le moteur ne connaît pas. Les clips absents pour un seul sexe sont listés
(le jeu les saute pour ce sexe) ; un geste debout sans aucun clip pour un sexe est signalé.
"""
import json
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
TABLE = RACINE / "unreal" / "VieuxCarre" / "Data" / "gestes.json"
MOTEUR = RACINE / "dialogue" / "src" / "moteur.rs"


def liste_moteur(nom):
    """Valeurs JSON d'une énumération `liste!(Nom { Var = "json" / "libellé", ... })` de moteur.rs."""
    s = MOTEUR.read_text(encoding="utf-8")
    bloc = re.search(r"liste!\(" + nom + r" \{(.*?)\}\);", s, re.S).group(1)
    return re.findall(r'=\s*"([^"]+)"\s*/', bloc)


def clips_de(v):
    """Tous les noms de clips d'une entrée (liste, dictionnaire de listes, ou "os")."""
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str)]
    if isinstance(v, dict):
        return [c for k, x in v.items() if k not in ("note", "intensite") for c in clips_de(x)]
    return []


def main():
    dossier = Path(sys.argv[1]) if len(sys.argv) > 1 else RACINE / "out" / "vieux_carre" / "passants"
    t = json.loads(TABLE.read_text(encoding="utf-8"))
    inv = json.loads((dossier / "passants.json").read_text(encoding="utf-8"))
    dispo = {g: set(inv["clips"].get(g, {})) for g in "FM"}
    fautes, notes = [], []

    gestes, emotions = liste_moteur("Geste"), liste_moteur("Emotion")
    for g in gestes:
        if g != "aucun" and g not in t["gestes"]:
            fautes.append(f"geste du moteur absent de la table : {g}")
    for g in t["gestes"]:
        if g not in gestes:
            fautes.append(f"geste inconnu du moteur : {g}")
    for partie in ("parole", "ecoute"):
        for e in t[partie]:
            if e not in ("note", "cote") and e not in emotions:
                fautes.append(f"{partie} : émotion inconnue du moteur : {e}")
        for e in emotions:
            if e not in t[partie]:
                fautes.append(f"{partie} : pas de clips pour l'émotion {e}")

    entrees = [(f"gestes.{k}", v) for k, v in t["gestes"].items()] + [("reflexion", t["reflexion"])]
    entrees += [(f"{p}.{k}", v) for p in ("parole", "ecoute") for k, v in t[p].items() if k != "note"]
    tous = set()
    for ou, v in entrees:
        for c in clips_de(v):
            tous.add(c)
            manque = [g for g in "FM" if c not in dispo[g]]
            if len(manque) == 2:
                fautes.append(f"{ou} : clip introuvable : {c}")
            elif manque:
                notes.append(f"{ou} : {c} absent pour {manque[0]} (sauté)")
        if isinstance(v, dict):
            for posture in ("debout", "chaise", "table", "gauche", "droite"):
                cl = clips_de(v.get(posture, []))
                for g in "FM":
                    if cl and not any(c in dispo[g] for c in cl):
                        notes.append(f"{ou}.{posture} : aucun clip pour {g} (rotations d'os)")
        elif isinstance(v, list):
            for g in "FM":
                if v and not any(c in dispo[g] for c in v):
                    notes.append(f"{ou} : aucun clip pour {g} (repli sur l'ancien clip)")

    gestes_export = {c for g in "FM" for c, i in inv["clips"].get(g, {}).items() if i.get("geste")}
    inutiles = sorted(gestes_export - tous)
    print(f"{len(tous)} clips nommés dans la table ; gestes exportés : F {sum(1 for i in inv['clips'].get('F', {}).values() if i.get('geste'))}, "
          f"M {sum(1 for i in inv['clips'].get('M', {}).values() if i.get('geste'))}")
    if inutiles:
        print("gestes exportés que la table n'utilise pas :", ", ".join(inutiles))
    for n in notes:
        print("  note :", n)
    for f in fautes:
        print("FAUTE :", f)
    sys.exit(1 if fautes else 0)


if __name__ == "__main__":
    main()
