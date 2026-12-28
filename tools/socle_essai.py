"""Essai d'un morceau du socle dans Unreal, sans toucher à out/carte ni à L_Monde : quelques blocs d'une carte d'essai, dans /Game/MondeEssai/L_Essai.

    python -X utf8 tools/socle_essai.py --socle out/relief/socle32 --carte out/relief/p32 --blocs K6:P10 --mailles --unreal --vues passe_1

--socle : dossier écrit par `tools/socle_export.py --carte <carte> --sortie <socle>` (tous les blocs, sept minutes ; à faire avant).
--blocs K6:P10 (un rectangle) ou K6,K7. --mailles : terrain, eau et voie dans Blender. --unreal : import et pose (verrous pris et rendus).
--vues <nom> : images aux points de vue de la voie, dans <socle>/vues/<nom>/ (--seules a,b : quelques-unes). --neuf : efface d'abord l'essai précédent."""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

RACINE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RACINE / "tools"), str(RACINE / "unreal" / "scripts")]
import import_monde as IMP  # noqa: E402
import socle_voie  # noqa: E402

CONTENU = RACINE / "unreal" / "VieuxCarre" / "Content"


def colonnes(a, b):
    n = lambda t: 0 if not t else n(t[:-1]) * 26 + ord(t[-1]) - 64                     # noqa: E731
    l = lambda k: "" if not k else l((k - 1) // 26) + chr(65 + (k - 1) % 26)           # noqa: E731
    return [l(k) for k in range(n(a), n(b) + 1)]


def liste(texte, man):
    if ":" not in texte:
        return [b for b in texte.split(",") if b in man]
    (c0, r0), (c1, r1) = (re.match(r"([A-Z]+)(-?\d+)$", t).groups() for t in texte.split(":"))
    return [i for i in (f"{c}{r}" for r in range(int(r0), int(r1) + 1) for c in colonnes(c0, c1)) if i in man]


def points_de_vue(v, R, boites):
    """{nom: (x, y, z, cap en degrés de la carte, tangage, champ)} ; seulement dans les blocs de l'essai."""
    vues = {}
    sol = lambda x, y: max(float(v.sol(x, y)), float(v.monde.niveau(x, y)) if v.monde.mouille(x, y) else -1e9)          # noqa: E731
    dedans = lambda p: any(b[0] <= p[0] < b[2] and b[1] <= p[1] < b[3] for b in boites)                       # noqa: E731

    def regarde(nom, p, haut, cible, champ, absolu=None):
        if not dedans(p):
            return
        z = absolu if absolu is not None else sol(p[0], p[1]) + haut
        d = np.asarray(cible, float) - (p[0], p[1], z)
        vues[nom] = (p[0], p[1], z, math.degrees(math.atan2(d[1], d[0])), math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))), champ)

    def libre(p, cible):
        t = np.linspace(.02, .9, 40)[:, None]
        q = np.append(p[:2], sol(p[0], p[1]) + 3.0) * (1 - t) + np.asarray(cible, float) * t
        return float(np.min(q[:, 2] - v.sol(q[:, 0], q[:, 1])))

    for k, w in enumerate(sorted(v.viaducs, key=lambda w: w["s0"] - w["s1"])):
        l, m = v.ligne(w["ligne"]), (w["s0"] + w["s1"]) / 2
        lon = w["s1"] - w["s0"]
        if lon < 60:
            continue
        c = l.en(m)[0]
        cible = c - (0, 0, w.get("haut", 20) * .35)
        cote = max(((s, d) for s in (1, -1) for d in (.32 * lon + 40, .22 * lon + 30)), key=lambda q: min(libre(l.decale(m, q[0] * q[1]), cible), 6) + q[1] * .001)
        regarde(f"viaduc{k}_face", l.decale(m, cote[0] * cote[1]), 6.0, cible, 75)
        regarde(f"viaduc{k}_pied", l.decale(m, cote[0] * 22), 1.7, l.en(m + min(90, lon * .35))[0] - (0, 0, 4), 80)
        regarde(f"viaduc{k}_bord", l.en(w["s0"] - 35)[0], 0, l.en(w["s0"] + 60)[0], 80, absolu=max(float(l.en(w["s0"] - 35)[0][2]) + 3.1, sol(*l.en(w["s0"] - 35)[0][:2]) + 1.7))
    for k, p in enumerate(v.portails):
        q, l = np.asarray(p["xyz"], float), v.ligne(p["ligne"])
        s, dehors = p["s"], -p["sens"]
        d = l.decale(s + 26 * dehors, 3.4)
        regarde(f"tunnel{k}", d, 2.6, q + (0, 0, 4), 75)
    for g in v.gares:
        l = v.ligne(g["ligne"])
        p = l.decale(g["s"] - 14, -g["cote"] * 17)
        regarde("gare_" + re.sub(r"\W+", "_", g["nom"].lower()), p, 1.7, np.append(l.decale(g["s"], g["cote"] * 9), l.en(g["s"])[0][2] + 2.5), 80)
        if g.get("genre") == "ville":
            n, z = re.sub(r"\W+", "_", g["nom"].lower()), l.en(g["s"])[0][2]
            regarde("ville_rue_" + n, l.decale(g["s"] + 38, g["cote"] * 62), 1.7, np.append(l.decale(g["s"] - 6, g["cote"] * 18), z + 6), 75)
            regarde("ville_quai_" + n, l.decale(g["s"] - 36, g["cote"] * 5), 0, np.append(l.decale(g["s"] + 30, g["cote"] * 4), z + 2.6), 80, absolu=z + 2.7)
            regarde("ville_haut_" + n, l.decale(g["s"] - 95, g["cote"] * 80), 32, np.append(l.decale(g["s"], g["cote"] * 10), z), 65)
            regarde("ville_arrivee_" + n, l.en(g["s"] - 190)[0], 0, l.en(g["s"])[0] + (0, 0, 5), 60, absolu=z + 4)
        regarde("gare_large_" + re.sub(r"\W+", "_", g["nom"].lower()), l.decale(g["s"] - 60, -g["cote"] * 55), 7, l.en(g["s"])[0] + (0, 0, 3), 70)
    return vues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--socle", required=True)
    ap.add_argument("--carte", required=True)
    ap.add_argument("--blocs", required=True)
    ap.add_argument("--mailles", action="store_true")
    ap.add_argument("--unreal", action="store_true")
    ap.add_argument("--neuf", action="store_true")
    ap.add_argument("--forcer-mat", default="")
    ap.add_argument("--vues")
    ap.add_argument("--seules", default="")
    ap.add_argument("--mesure", action="store_true")
    o = ap.parse_args()
    socle, carte = RACINE / o.socle, RACINE / o.carte
    man = json.loads((socle / "manifeste.json").read_text(encoding="utf-8"))
    blocs = liste(o.blocs, man["blocs"])
    print(len(blocs), "blocs :", ",".join(blocs), flush=True)
    if o.mailles:
        subprocess.run([sys.executable, "-X", "utf8", "tools/socle_eaux.py", "--carte", str(carte), "--sortie", str(socle)], cwd=RACINE, check=True)
        for script, arg in (("socle_maillages.py", "--socle"), ("voie_maillages.py", "--voie")):
            IMP.programme("essai_" + script[:-3], [IMP.BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "-P", "tools/" + script, "--", arg, str(socle),
                                                   "--blocs", ",".join(blocs)])
            print(script, "fait", flush=True)
    if o.unreal:
        with IMP.verrous(("verrou_ue", "verrou"), 60):
            if o.neuf:                                    # l'essai seulement : jamais autre chose que /Game/MondeEssai
                for d in (CONTENU / "MondeEssai", CONTENU / "__ExternalActors__" / "MondeEssai", CONTENU / "__ExternalObjects__" / "MondeEssai"):
                    shutil.rmtree(d, ignore_errors=True)
                (socle / "ue_etat.json").unlink(missing_ok=True)
            texte = IMP.unreal("essai_socle", "socle.py", ["[socle] fini, 0 échecs"], ["-dpcvars=r.GenerateMeshDistanceFields=0"], VC_SOCLE="materiaux,maillages,niveau",
                               VC_SOCLE_ESSAI=o.socle, VC_SOCLE_BLOCS=",".join(blocs), **({"VC_FORCER_MAT": o.forcer_mat} if o.forcer_mat else {}))
        print("\n".join(x[-170:] for x in texte.splitlines() if "[socle]" in x))
    if o.vues:
        import perf
        R = man["repere"]
        v = socle_voie.charger(carte)
        vues = points_de_vue(v, R, [man["blocs"][b]["boite"] for b in blocs])
        c, s = math.cos(-R["theta"]), math.sin(-R["theta"])
        noms = [n for n in vues if not o.seules or n in o.seules.split(",")]
        for n in noms:
            x, y, z, cap, tan, champ = vues[n]
            dx, dy = x - R["c_carte"][0], y - R["c_carte"][1]
            X, Y = 100 * (R["c_ville"][0] + c * dx - s * dy), -100 * (R["c_ville"][1] + s * dx + c * dy)
            lacet = math.degrees(R["theta"]) - cap
            e, f = math.cos(math.radians(lacet)), math.sin(math.radians(lacet))
            perf.LIEUX[n] = dict(lieu=(X - 350 * e, Y - 350 * f, 100 * z + 60, lacet), camera=[X, Y, 100 * z, lacet, tan, champ], tangage=tan, tour=0)
        print("vues :", ", ".join(noms), flush=True)
        perf.PERF = socle / "vues"
        perf.lance(o.vues, argparse.Namespace(variantes=None, lieu=[], lieux=",".join(noms), preset=1, cvar=[], regle=[], fin=[], duree=10 if o.mesure else 1.5, pose=8 if o.mesure else 10,
                                              capture=True, csv=False, trace=False, exe=False, carte="/Game/MondeEssai/L_Essai", fenetre=False, res="3440x1440" if o.mesure else "1600x900",
                                              arg=["-VCSansMenu"], limite=1500))
        print("images :", perf.PERF / o.vues)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
