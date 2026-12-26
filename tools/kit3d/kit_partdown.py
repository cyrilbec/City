#!/usr/bin/env python
"""Refait le kit « maison créole » venu de 3D Builds, depuis ses sources du dépôt.

    python tools/kit3d/kit_partdown.py [--sans-assets]

1. partdown.py (source éditable) écrit les fichiers Partdown dans data/modeles/partdown/kit_maison/.
2. Le noyau de 3D Builds (s'il est sur la machine) en tire les maillages ; l'export est gardé, compressé, dans le dépôt.
   Sans noyau, l'export gardé sert tel quel, à condition que les sources n'aient pas changé.
3. Blender (blender_kit.py) en fait les FBX, les manifestes et les images, dans out/modeles/kit_maison_creole/.

Le noyau n'est PAS dans le dépôt (code de 3D Builds, environ 18 Mo, obtenu par l'outil d'artefacts de Claude) :
CAD_3DBUILDS=<dossier contenant cli.mjs>, ou ~/.cache/cad-3dbuilds/artifact-type/.
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(ICI.parent))
import modele  # noqa: E402  (chemin de Blender)

DATA = RACINE / "data" / "modeles" / "partdown"
SOURCES, GARDE = DATA / "kit_maison", DATA / "kit_maison_export.json.gz"
TRAVAIL = RACINE / "out" / "kit3d"
SHA_CLI = "5ede108862ac5fc6a7500345ca785344521ebf00087ac9e9c1bc72bba71d0d7d"          # version du noyau essayée


def noyau():
    for d in (os.environ.get("CAD_3DBUILDS"), Path.home() / ".cache" / "cad-3dbuilds" / "artifact-type"):
        if d and (Path(d) / "cli.mjs").exists():
            cli = Path(d) / "cli.mjs"
            if hashlib.sha256(cli.read_bytes()).hexdigest() != SHA_CLI:
                print(f"Noyau 3D Builds ignoré : {cli} n'a pas l'empreinte attendue.")
                continue
            node = shutil.which("node") or next(iter(sorted((Path.home() / ".cache" / "cad-node").glob("*/node.exe"))), None)
            if node:
                return str(node), str(cli)
    return None


def empreinte():
    h = hashlib.sha256()
    for f in sorted(SOURCES.glob("*.txt")):
        h.update(f.name.encode() + b"\0" + f.read_text(encoding="utf-8").replace("\r\n", "\n").encode() + b"\0")
    return h.hexdigest()


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    SOURCES.mkdir(parents=True, exist_ok=True)
    for f in SOURCES.glob("*.part.txt"):
        f.unlink()
    subprocess.run([sys.executable, str(ICI / "partdown.py"), str(SOURCES)], check=True)
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    built = TRAVAIL / "built.json"
    somme = empreinte()
    outil = noyau()
    if outil:
        projet = TRAVAIL / "projet"
        shutil.rmtree(projet, ignore_errors=True)
        shutil.copytree(SOURCES, projet)                       # le noyau écrit à côté des sources : pas dans le dépôt
        (projet / "manifest.txt").write_text('{"kernel":3,"assets":1}\n', encoding="utf-8")
        built.unlink(missing_ok=True)
        r = subprocess.run([outil[0], outil[1], str(projet), "++built", str(built), "++minutes", "20"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1500)
        (TRAVAIL / "construction.log").write_text(r.stdout + r.stderr, encoding="utf-8")
        if not built.exists():
            sys.exit(f"3D Builds n'a rien exporté (journal : {TRAVAIL / 'construction.log'}).\n" + (r.stdout + r.stderr)[-1500:])
        d = json.loads(built.read_text(encoding="utf-8"))
        d = {k: d[k] for k in ("format", "up", "bodies", "shapes")}
        d["bodies"] = [{k: b[k] for k in ("file", "shape", "material")} for b in d["bodies"]]
        d["shapes"] = {k: {c: s[c] for c in ("positions", "indices")} for k, s in d["shapes"].items()}
        d["sources"] = somme
        with gzip.GzipFile(GARDE, "wb", mtime=0) as f:
            f.write(json.dumps(d, sort_keys=True).encode())
        print("Kit reconstruit par le noyau 3D Builds.")
    else:
        if not GARDE.exists():
            sys.exit("Ni noyau 3D Builds, ni export gardé : le kit ne peut pas être refait.")
        d = json.loads(gzip.decompress(GARDE.read_bytes()))
        if d.get("sources") != somme:
            sys.exit("partdown.py a changé depuis l'export gardé, et le noyau 3D Builds est absent : impossible de refaire la géométrie (voir docs/MODELES_3DBUILDS.md).")
        print("Noyau 3D Builds absent : l'export gardé dans le dépôt est repris (sources inchangées).")
    if not outil:
        built.write_text(json.dumps(d), encoding="utf-8")
    sortie = RACINE / "out" / "modeles" / "kit_maison_creole"
    shutil.rmtree(sortie, ignore_errors=True)
    sortie.mkdir(parents=True)
    cmd = [modele.blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ICI / "blender_kit.py"), "--", str(built), str(sortie)]
    r = subprocess.run(cmd + (["--sans-assets"] if "--sans-assets" in sys.argv else []), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800)
    (sortie / "journal.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
    for ligne in r.stdout.splitlines():
        if ligne.startswith("KIT "):
            print(ligne)
    if r.returncode or "KIT FINI" not in r.stdout:
        sys.exit("Échec de l'étage Blender :\n" + (r.stdout + r.stderr)[-2000:])
    planches_pieces(sortie)


def planches_pieces(sortie):
    """Les vignettes des modules en une image, avec leurs noms."""
    from PIL import Image, ImageDraw, ImageFont
    fichiers = sorted((sortie / "vignettes").glob("*.png"))
    im = Image.new("RGB", (6 * 320, (len(fichiers) + 5) // 6 * 262), (245, 243, 238))
    d = ImageDraw.Draw(im)
    try:
        police = ImageFont.truetype("arialbd.ttf", 15)
    except OSError:
        police = ImageFont.load_default()
    for k, f in enumerate(fichiers):
        x, y = k % 6 * 320, k // 6 * 262
        im.paste(Image.open(f).convert("RGB"), (x, y))
        d.text((x + 8, y + 243), f.stem, font=police, fill=(30, 30, 30))
    im.save(sortie / "pieces.png")
    print("Images :", sortie)


if __name__ == "__main__":
    main()
