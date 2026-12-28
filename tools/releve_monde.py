"""Relevé de tout ce que les quartiers posent en jeu (copies, places, ombres, distances, collisions, lampes, sons), et comparaison de deux relevés.

    python tools/releve_monde.py prendre avant                        # L_Monde et les quatre cartes à part (greffon VCMonde, -VCReleve)
    python tools/releve_monde.py prendre apres --cartes monde --zones garden
    python tools/releve_monde.py comparer avant apres                 # code 1 si un quartier diffère

Sorties : out/releves/<nom>/<carte>/<zone>.{tsv,bin}. Les gens, les bêtes et les véhicules bougent : pour eux, seuls le nombre et les réglages comptent.
Prend et rend les deux verrous (out/verrous).
"""
import argparse
import csv
import re
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "unreal" / "scripts")]
SORTIE = RACINE / "out" / "releves"
CARTES = {"monde": "/Game/Monde/L_Monde", "garden": "/Game/Garden/L_GardenDistrict", "fleuve": "/Game/Fleuve/L_RouteFleuve",
          "montagne": "/Game/Montagne/L_Montagne", "bayou": "/Game/Bayou/L_Bayou"}
BOUGE = ("SkeletalMeshComponent", "PoseableMeshComponent", "AudioComponent", "StaticMeshComponent")          # une place relevée au vol n'y dit rien


def prendre(nom, cartes, zones):
    import import_monde as I
    import perf
    with I.verrous(("verrou_ue", "verrou"), 60):
        for c in cartes:
            d = SORTIE / nom / c
            d.mkdir(parents=True, exist_ok=True)
            for f in (*d.glob("*.tsv"), *d.glob("*.bin")):
                f.unlink()
            cmd = [str(perf.EDITEUR), str(perf.PROJET), CARTES[c], "-game", "-RenderOffScreen", "-windowed", "-ResX=640", "-ResY=360", "-ForceRes", "-nosplash", "-unattended",
                   "-NoSound", "-VCSansMenu", "-VCReleve=" + d.as_posix(), "-ABSLOG=" + (d / "jeu.log").as_posix()]
            if zones:
                cmd.append("-VCReleveZones=" + zones)
            t = time.time()
            p = subprocess.Popen(cmd)
            try:
                p.wait(900)
            except subprocess.TimeoutExpired:
                p.kill()
                print(c, ": arrêté après 15 min")
            print("%s : %.0f s, code %s, %s" % (c, time.time() - t, p.returncode, ", ".join(sorted(f.stem for f in d.glob("*.tsv"))) or "RIEN"), flush=True)


def lire(f):
    """{(classe, objet): [(réglages, matières, tableau des copies)]}"""
    V = np.fromfile(f.with_suffix(".bin"), dtype=np.float32)
    L = list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE))
    res = defaultdict(list)
    for q, s in zip(L, L[1:] + [None]):
        n, a, b = int(q["n"]), int(q["debut"]), int(s["debut"]) if s else len(V)
        res[q["classe"], q["objet"]].append((reglages(q["reglages"]), q["matieres"], V[a:b].reshape(n, -1) if n and b > a else np.zeros((n, 0), np.float32)))
    return res


def ecart(A, B):
    """Plus grands écarts de place (cm) et du reste entre deux paquets de copies de même taille : chaque copie de A avec sa plus proche de B
    (la rotation et l'échelle départagent celles qui sont au même endroit)."""
    from scipy.spatial import cKDTree
    _, i = cKDTree(B).query(A)
    return float(np.linalg.norm(A[:, :3] - B[i, :3], axis=1).max()), float(np.abs(A[:, 3:] - B[i, 3:]).max()) if A.shape[1] > 3 else 0.0


def ensemble(L):
    """Toutes les copies d'un objet, complétées par des zéros quand un lot porte plus de valeurs par copie qu'un autre."""
    n = max(t.shape[1] for _, _, t in L)
    return np.concatenate([np.pad(t, ((0, 0), (0, n - t.shape[1]))) for _, _, t in L])


def reglages(r):
    """Une ombre coupée par l'un ou l'autre des deux réglages est coupée."""
    return re.sub(r"ombre=(\d),(\d)", lambda m: "ombre=%d" % (m[1] == m[2] == "1"), r)


def comparer(a, b, tolerance=0.05):
    faute = 0
    for fa in sorted((SORTIE / a).glob("*/*.tsv")):
        fb = SORTIE / b / fa.relative_to(SORTIE / a)
        if not fb.exists():
            continue
        A, B = lire(fa), lire(fb)
        pb, total = [], 0
        for cle in sorted(set(A) | set(B)):
            na, nb = (sum(len(t) for _, _, t in X.get(cle, [])) for X in (A, B))
            total += na
            if na != nb:
                pb.append("%s %s : %d -> %d" % (*cle, na, nb))
                continue
            for k, quoi in ((0, "réglages"), (1, "matières")):
                ra, rb = ({(q[k], len(q[2])) if cle[0] not in ("InstancedStaticMeshComponent",) else (q[k],) for q in X[cle]} for X in (A, B))
                if ra != rb:
                    pb.append("%s %s, %s : %s -> %s" % (*cle, quoi, sorted(ra - rb)[:2], sorted(rb - ra)[:2]))
            if cle[0] in BOUGE or not na:
                continue
            ta, tb = (ensemble(X[cle]) for X in (A, B))
            if ta.shape != tb.shape:
                pb.append("%s %s : valeurs par copie %s -> %s" % (*cle, ta.shape, tb.shape))
            elif ta.shape[1]:
                d, r = ecart(ta, tb)
                if d > tolerance or r > 2e-3:
                    pb.append("%s %s : écart de place %.2f cm, de rotation ou d'échelle %.4f" % (*cle, d, r))
        faute += len(pb)
        print("%-24s %7d éléments : %s" % (fa.parent.name + "/" + fa.stem, total, "identique" if not pb else "%d différences" % len(pb)))
        for p in pb[:40]:
            print("    " + p[:260])
    return faute


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="quoi", required=True)
    p = s.add_parser("prendre")
    p.add_argument("nom")
    p.add_argument("--cartes", default=",".join(CARTES))
    p.add_argument("--zones", default="")
    p = s.add_parser("comparer")
    p.add_argument("a")
    p.add_argument("b")
    o = a.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if o.quoi == "prendre":
        prendre(o.nom, o.cartes.split(","), o.zones)
    else:
        sys.exit(1 if comparer(o.a, o.b) else 0)
