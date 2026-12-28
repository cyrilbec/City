"""Import en parallèle des maillages de terrain et d'eau de la grande carte.

  python tools/socle_import.py --a-blanc      combien de maillages restent à importer
  python tools/socle_import.py                import par 4 projets jetables (out/socle_imports/P1 à P4), puis copie dans le projet du jeu

À lancer après `python tools/socle.py --maillages` (FBX refaits) ; ensuite poser les blocs : unreal/scripts/socle.py, étapes niveau,controles.
Quatre fois plus vite qu'un seul Unreal : environ 3 s par maillage au lieu de 12. Prend les deux verrous. Reprise : relancer la même commande.
Les anciens .uasset sont gardés dans --sauvegarde s'il est donné.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import import_monde as I           # noqa: E402

SOCLE, TRAVAIL = RACINE / "out/carte/socle", RACINE / "out/socle_imports"
DEST = RACINE / "unreal/VieuxCarre/Content/Monde/Maillages/Blocs"
UE = "C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
PROJET = {"FileVersion": 3, "EngineAssociation": "5.9", "Plugins": [{"Name": n, "Enabled": True} for n in ("PythonScriptPlugin", "EditorScriptingUtilities", "Interchange", "InterchangeEditor")]}


def lire(f, defaut=None):
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


def nom(cle):
    ident, partie = cle.split("/")
    return "SM_%s_%s" % (partie, ident.replace("-", "m"))


def reste():
    fait = lire(SOCLE / "ue_etat.json", {}).get("maillages", {})
    return [k for k, v in sorted(lire(SOCLE / "maillages.json", {}).items()) if fait.get(k) != v["empreinte"] or not (DEST / (nom(k) + ".uasset")).exists()]


def dans_unreal():
    """Partie jouée dans chaque projet jetable : importe la liste W_LISTE avec les fonctions de unreal/scripts/socle.py."""
    import unreal
    src = RACINE / "unreal/scripts/socle.py"
    g = {"__file__": str(src), "__name__": "socle_importe"}
    exec(compile(src.read_text(encoding="utf-8"), str(src), "exec"), g)          # __name__ n'est pas __main__ : rien ne se lance
    for n, cle in enumerate(lire(Path(os.environ["W_LISTE"])), 1):
        partie = cle.split("/")[1]
        ok = g["importe"](g["SOCLE"] / "fbx" / f"{nom(cle)}.fbx", g["SM"] + "/Blocs", nom(cle), nanite=partie == "terrain", sol=partie == "terrain")
        with open(os.environ["W_FAIT"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"cle": cle, "ok": bool(ok), "empreinte": g["MEMO_M"][cle]["empreinte"]}) + "\n")
        if n % 20 == 0:
            unreal.SystemLibrary.collect_garbage()


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--a-blanc", action="store_true")
    a.add_argument("--projets", type=int, default=4)
    a.add_argument("--sauvegarde", type=Path)
    o = a.parse_args()
    L = reste()
    print("%d maillages à importer" % len(L), flush=True)
    if o.a_blanc or not L:
        return 0
    with I.verrous(("verrou_ue", "verrou"), 60):
        t, ps = time.time(), []
        for i in range(1, o.projets + 1):
            d = TRAVAIL / ("P%d" % i)
            d.mkdir(parents=True, exist_ok=True)
            if not (d / "SocleImport.uproject").exists():
                (d / "SocleImport.uproject").write_text(json.dumps(PROJET), encoding="utf-8")
            (TRAVAIL / ("fait%d.jsonl" % i)).unlink(missing_ok=True)
            (TRAVAIL / ("liste%d.json" % i)).write_text(json.dumps(L[i - 1::o.projets]), encoding="utf-8")
            env = dict(os.environ, W_LISTE=str(TRAVAIL / ("liste%d.json" % i)), W_FAIT=str(TRAVAIL / ("fait%d.jsonl" % i)))
            ps.append(subprocess.Popen([UE, str(d / "SocleImport.uproject"), "-run=pythonscript", "-script=" + str(Path(__file__).resolve()), "-nullrhi", "-unattended",
                                        "-nosplash", "-dpcvars=r.GenerateMeshDistanceFields=0", "-abslog=" + str(TRAVAIL / ("imp%d.log" % i))],
                                       env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        for p in ps:
            p.wait()
        etat = lire(SOCLE / "ue_etat.json")
        n = rates = 0
        for i in range(1, o.projets + 1):
            f = TRAVAIL / ("fait%d.jsonl" % i)
            for l in f.read_text(encoding="utf-8").splitlines() if f.exists() else ():
                d = json.loads(l)
                src = TRAVAIL / ("P%d/Content/Monde/Maillages/Blocs/%s.uasset" % (i, nom(d["cle"])))
                if not d["ok"] or not src.exists():
                    rates += 1
                    continue
                if o.sauvegarde and (DEST / src.name).exists():
                    o.sauvegarde.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(DEST / src.name, o.sauvegarde / src.name)
                shutil.move(str(src), DEST / src.name)
                etat["maillages"][d["cle"]] = d["empreinte"]
                n += 1
        (SOCLE / "ue_etat.json").write_text(json.dumps(etat), encoding="utf-8")
    print("importés %d, ratés %d, restent %d ; %.0f min" % (n, rates, len(reste()), (time.time() - t) / 60))
    return int(bool(rates or reste()))


if __name__ == "__main__":
    if "W_LISTE" in os.environ:
        dans_unreal()
    else:
        sys.exit(main())
