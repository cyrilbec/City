"""Générations TRELLIS.2 à la suite, une à la fois, reprise possible (un modèle déjà fait n'est pas refait).

    python tools/trellis/file.py E:/Cities/personnages/Abel/referentiel_travail.json [--seuls id,id] [--resolution 1024]

La liste : {"prefixe": "abel", "dossier": ..., "travaux": {id: {"image": chemin relatif, "hauteur_m": h, "resolution": r}}}.
Travail dans E:/TRELLIS-Studio/essais/<prefixe>_<id>_<resolution>, modèle copié dans elements/<id>/modele.glb."""
import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

APP = Path("E:/TRELLIS-Studio/app/TRELLIS-Studio-main")
ESSAIS = Path("E:/TRELLIS-Studio/essais")

ap = argparse.ArgumentParser()
ap.add_argument("liste")
ap.add_argument("--seuls", default="")
ap.add_argument("--resolution", type=int)
a = ap.parse_args()
L = json.loads(Path(a.liste).read_text(encoding="utf-8"))
base = Path(L["dossier"])
for nom, t in L["travaux"].items():
    if a.seuls and nom not in a.seuls.split(","):
        continue
    r = a.resolution or t["resolution"]
    d = ESSAIS / f"{L['prefixe']}_{nom}_{r}"
    d.mkdir(parents=True, exist_ok=True)
    src = base / t["image"]
    ent = d / "input.png"
    neuf = not (d / "model.glb").exists() or not ent.exists() or ent.read_bytes() != src.read_bytes()
    if neuf:
        shutil.copyfile(src, ent)
        (d / "model.glb").unlink(missing_ok=True)
        (d / "settings.json").write_text(json.dumps(dict(name=f"{L['prefixe']} {nom}", resolution=r, seed=t.get("graine", 7), height_m=t["hauteur_m"],
                                                         triangles=t.get("triangles", 200000), texture_size=2048, remove_bg=False, preset="detail")), encoding="utf-8")
        t0 = time.time()
        with open(d / "log.txt", "w", encoding="utf-8") as j:
            c = subprocess.run([str(APP / ".venv/Scripts/python.exe"), "-B", "worker.py", d.as_posix()], cwd=APP, stdout=j, stderr=j,
                               env=dict(os.environ, PYTHONUTF8="1")).returncode
        print(f"{nom} {r} code {c} {time.time() - t0:.0f} s", flush=True)
    if (d / "model.glb").exists():
        dst = base / "elements" / nom / "modele_brut.glb"
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(d / "model.glb", dst)
    else:
        print(f"ECHEC {nom} : voir {d / 'log.txt'}", flush=True)
