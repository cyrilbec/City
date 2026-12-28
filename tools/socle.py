"""Socle de la grande carte, en une commande.

    python tools/socle.py                  catalogue, export par blocs, contrôles, formes provisoires
    python tools/socle.py --a-blanc        dit ce qui changerait, n'écrit rien
    python tools/socle.py --maillages      en plus : les FBX de terrain et d'eau des blocs changés (Blender)
    python tools/socle.py --unreal         en plus : import et niveau /Game/Monde/L_Monde (prend les verrous ; jamais essayé)
    python tools/socle.py --blocs V21,W21  limite les maillages et Unreal à ces blocs (essai)

Voir docs/OUTILS_MONDE.md.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOCLE = RACINE / "out" / "carte" / "socle"
BLENDER = "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe"
UE = "C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
VERROUS = RACINE / "out" / "verrous"


def lance(cmd, env=None):
    t = time.time()
    r = subprocess.run(cmd, cwd=RACINE, env=env)
    print("  -> code %d, %.0f s" % (r.returncode, time.time() - t), flush=True)
    return r.returncode


def blender(*args):
    return lance([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", "tools/socle_maillages.py", "--", "--socle", str(SOCLE), *args])


def voie(*args):
    """Rails, viaducs, tunnels et gares des blocs traversés (rien si la carte n'a pas de train)."""
    if not any((SOCLE / "blocs").glob("*/voie.npz")):
        return 0
    return lance([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", "tools/voie_maillages.py", "--", "--voie", str(SOCLE), *args])


def lire(f, defaut=None):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


def a_refaire(choix):
    man = lire(SOCLE / "manifeste.json", {"blocs": {}})["blocs"]
    fait = lire(SOCLE / "maillages.json", {})
    pose = lire(SOCLE / "ue_etat.json", {"blocs": {}})["blocs"]
    ids = [i for i in man if not choix or i in choix]
    mailles = sum(1 for i in ids for p in ("terrain", "eau") if p in man[i]["empreintes"] and fait.get(i + "/" + p, {}).get("empreinte") != man[i]["empreintes"][p])
    blocs = sum(1 for i in ids if pose.get(i) != {k: v for k, v in man[i]["empreintes"].items() if k not in ("vie", "sons", "lumieres", "lignes")})
    return mailles, blocs


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--a-blanc", action="store_true")
    a.add_argument("--maillages", action="store_true")
    a.add_argument("--unreal", action="store_true")
    a.add_argument("--blocs", default="")
    a.add_argument("--fiches", nargs="*", default=[])
    o = a.parse_args()
    py = [sys.executable, "-X", "utf8"]
    choix = [b for b in o.blocs.split(",") if b]
    blanc = ["--a-blanc"] if o.a_blanc else []
    print("1. catalogue des modèles")
    if lance(py + ["tools/catalogue_modeles.py", *blanc]):
        return 1
    print("2. export par blocs")
    fiches = ["--fiches", *o.fiches] if o.fiches else []
    if lance(py + ["tools/socle_export.py", *blanc, *fiches]):
        return 1
    if o.a_blanc:
        change = lire(SOCLE / "dernier_changement.json", {})
        m, b = a_refaire(choix)
        print("à blanc : rien n'est écrit. D'après le dernier export écrit : %d maillages et %d blocs Unreal à refaire." % (m, b))
        return 0
    if lance(py + ["tools/socle_eaux.py"]):      # les textures d'eau (genres fondus, delta), lues par les matières
        return 1
    change = lire(SOCLE / "dernier_changement.json", {})
    print("   blocs changés : %d%s" % (len(change), " (%s...)" % ", ".join(sorted(change)[:12]) if change else ""))
    print("3. contrôles")
    code = lance(py + ["tools/socle_controle.py"])
    if code:
        print("ARRÊT : erreurs de contrôle (voir out/carte/socle/controles.json)")
        return code
    print("4. formes provisoires")
    if blender("--formes"):
        return 1
    if o.maillages or o.unreal:
        print("5. maillages de terrain et d'eau")
        quoi = ["--blocs", ",".join(choix)] if choix else ["--tous"]
        if blender(*quoi) or voie(*quoi):
            return 1
    m, b = a_refaire(choix)
    print("reste : %d maillages à refaire, %d blocs à poser dans Unreal" % (m, b))
    if not o.unreal:
        return 0
    print("6. Unreal")
    VERROUS.mkdir(parents=True, exist_ok=True)
    pris = []
    try:
        for nom in ("verrou_ue", "verrou"):               # pris par mkdir ; jamais retirés s'ils sont à un autre
            try:
                (VERROUS / nom).mkdir()
                pris.append(VERROUS / nom)
            except FileExistsError:
                print("ARRÊT : %s est pris (autre session Unreal). Réessayer plus tard." % nom)
                return 1
        env = dict(os.environ, VC_SOCLE_BLOCS=",".join(choix))
        return lance([UE, str(RACINE / "unreal/VieuxCarre/VieuxCarre.uproject"), "-run=pythonscript",
                      "-script=" + str(RACINE / "unreal/scripts/socle.py"), "-AllowCommandletRendering", "-unattended", "-nosplash", "-stdout",
                      "-dpcvars=r.GenerateMeshDistanceFields=0"], env)      # import sans champs de distance (Lumen matériel)
    finally:
        for v in pris:
            v.rmdir()


if __name__ == "__main__":
    sys.exit(main())
