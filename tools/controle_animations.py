"""Garde-fou d'ensemble : contrôle toutes les animations de personnages du projet (blender/controle_anim.py, docs/ANIMATIONS_GARDE_FOUS.md).

    python tools/controle_animations.py                  # code 1 si un défaut nouveau ou aggravé
    python tools/controle_animations.py armes objets     # certains groupes seulement
    python tools/controle_animations.py --revue <dossier>  # avec les planches des clips refusés
    python tools/controle_animations.py --ecrit-dette    # enregistre l'état présent des groupes comme dette connue

La dette (data/anim/dette.json) liste les défauts d'avant le garde-fou : ils passent tant qu'ils ne s'aggravent pas, et doivent diminuer.
Un défaut n'entre dans la dette qu'avec l'accord de l'utilisateur."""
import glob
import json
import os
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = os.environ.get("BLENDER", "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
CONTROLE = os.path.join(RACINE, "blender", "controle_anim.py")
DETTE = os.path.join(RACINE, "data", "anim", "dette.json")
PASSANT = "out/vieux_carre/passants/Personnages/{0}/SK_{0}_v0.fbx"
# groupe -> (fichiers, squelette au repos s'il n'est pas dans les fichiers)
GROUPES = {
    "armes": ("out/armes/gestes/*.glb", None),
    "objets": ("out/modeles/gestes/*.glb", None),
    "passantes": ("out/vieux_carre/passants/Animations/F/*.fbx", PASSANT.format("Business_Female_01")),
    "passants": ("out/vieux_carre/passants/Animations/M/*.fbx", PASSANT.format("Business_Male_01")),
    "carabine": ("out/pilote_carabine/camille/unreal/*.fbx", "out/pilote_carabine/base_camille/corps.fbx"),
}


def main(argv):
    ecrit = "--ecrit-dette" in argv
    revue = argv[argv.index("--revue") + 1] if "--revue" in argv else None
    choisis = [a for a in argv if a in GROUPES] or list(GROUPES)
    inconnus = [a for a in argv if not a.startswith("--") and a not in GROUPES and a != revue]
    if inconnus:
        sys.exit(f"groupes inconnus : {inconnus} ; connus : {list(GROUPES)}")
    dette = json.load(open(DETTE, encoding="utf-8")) if os.path.exists(DETTE) else {}
    echec = False
    for nom in choisis:
        motif, repos = GROUPES[nom]
        fichiers = sorted(glob.glob(os.path.join(RACINE, motif)))
        if not fichiers:
            print(f"== {nom} : rien à contrôler")
            continue
        args = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", CONTROLE, "--"]
        args += ["--repos", os.path.join(RACINE, repos)] if repos else []
        neuve = os.path.join(tempfile.mkdtemp(), "dette.json")
        args += ["--ecrit-dette", neuve] if ecrit else ["--dette", DETTE]
        args += ["--revue", os.path.join(revue, nom)] if revue else []
        print(f"== {nom} ({len(fichiers)} fichiers)", flush=True)
        # par paquets : la ligne de commande de Windows est bornée
        for i in range(0, len(fichiers), 60):
            fin = subprocess.run(args + fichiers[i:i + 60], capture_output=True, text=True, encoding="utf-8", errors="replace")
            print("\n".join(x[9:] for x in fin.stdout.splitlines() if x.startswith("CONTROLE")))
            if fin.returncode:
                echec = True
                if "CONTROLE" not in fin.stdout:
                    print(fin.stdout[-2000:])
            if ecrit and os.path.exists(neuve):
                if i == 0:                      # les anciennes entrées des fichiers contrôlés sont remplacées
                    noms = {f"{os.path.basename(os.path.dirname(f))}/{os.path.basename(f)}" for f in fichiers}
                    dette = {k: v for k, v in dette.items() if k.split("|")[0] not in noms}
                dette.update(json.load(open(neuve, encoding="utf-8")))
    if ecrit:
        with open(DETTE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(dette, f, ensure_ascii=False, indent=0, sort_keys=True)
        print("dette connue :", len(dette), "clips")
    return 1 if echec else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
