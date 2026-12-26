"""Bruitages d'une scène filmée, fabriqués ici par le générateur local (tools/generer_sons.py), sans import dans Unreal :
le jeu lit directement Data/histoires/<id>/sons/<nom>.wav (action « son » : "<nom>.wav").

    python tools/histoires/sons_scene.py <id> candidats [nom,nom]    -> out/sons_<id>/<nom>_<graine>.wav (carte graphique : pas pendant une partie)
    python tools/histoires/sons_scene.py <id> poser                  choisit, coupe les silences, règle le niveau, copie dans le dossier de l'histoire

La fiche des sons est dans tools/histoires/sons_<id>.json : {nom: [durée s, "description en anglais", crête (0 à 1), graine choisie ou null]}.
Le choix sans graine : le candidat dont l'attaque est la plus nette et le fond le plus bas. Écouter reste nécessaire : ce tri n'a pas d'oreille.
"""
import json, os, subprocess, sys, wave
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[2]
GEN = RACINE / "assets/generateur_sons/venv/Scripts/python.exe"


def lire(f):
    with wave.open(str(f)) as w:
        s = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float).reshape(-1, w.getnchannels()).mean(1) / 32768
        return s, w.getframerate()


def niveau(s, f, pas=.02):
    n = max(1, int(f * pas))
    return np.sqrt(np.array([(s[i:i + n] ** 2).mean() for i in range(0, max(len(s) - n, 1), n)]) + 1e-12)


def couper(s, f):
    """Garde ce qui dépasse 6 % du maximum, avec un peu d'air, et adoucit les bords."""
    r = niveau(s, f)
    la = np.where(r > .06 * r.max())[0]
    a, b = max(0, int((la[0] * .02 - .03) * f)), min(len(s), int((la[-1] * .02 + .15) * f))
    s = s[a:b].copy()
    d, q = int(.008 * f), min(len(s) // 3, int(.12 * f))
    s[:d] *= np.linspace(0, 1, d)
    s[-q:] *= np.linspace(1, 0, q) ** 1.5
    return s


def note(s, f):
    r = niveau(s, f)
    return float(np.percentile(r, 95) / (np.percentile(r, 15) + 1e-4))


def main():
    id_, quoi = sys.argv[1], sys.argv[2]
    fiche = json.loads((RACINE / f"tools/histoires/sons_{id_}.json").read_text(encoding="utf-8"))
    sortie, dest = RACINE / f"out/sons_{id_}", RACINE / f"unreal/VieuxCarre/Data/histoires/{id_}/sons"
    if quoi == "candidats":
        noms = sys.argv[3].split(",") if len(sys.argv) > 3 else list(fiche)
        liste = sortie / "liste.json"
        sortie.mkdir(parents=True, exist_ok=True)
        liste.write_text(json.dumps({n: fiche[n][:2] for n in noms}), encoding="utf-8")
        sys.exit(subprocess.run([str(GEN), str(RACINE / "tools/generer_sons.py"), "--fiche", str(liste), "--liste", "tout", "--graines", "3", "--sortie", str(sortie)]).returncode)
    dest.mkdir(parents=True, exist_ok=True)
    manque = 0
    for n, (_, _, crete, graine) in fiche.items():
        cand = {f.stem.rsplit("_", 1)[1]: f for f in sortie.glob(f"{n}_*.wav")}
        if not cand:
            print("absent :", n); manque += 1; continue
        notes = {g: note(*lire(f)) for g, f in cand.items()}
        g = str(graine) if graine is not None else max(notes, key=notes.get)
        s, f = lire(cand[g])
        s = couper(s, f)
        s *= crete / max(np.abs(s).max(), 1e-6)
        with wave.open(str(dest / f"{n}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(f)
            w.writeframes((np.clip(s, -1, 1) * 32767).astype("<i2").tobytes())
        print(f"{n:18} graine {g}  {len(s) / f:.1f} s  notes", {k: round(v, 1) for k, v in notes.items()})
    sys.exit(1 if manque else 0)


main()
