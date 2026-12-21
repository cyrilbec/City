"""Dépouille une mesure de jeu_dialogue_perf.py : temps d'image, du fil du jeu, du fil de rendu et de la carte graphique par fenêtre (profileur CSV
du moteur, Saved/Profiling/CSV/), et processeur de l'ordinateur et du processus Unreal (échantillonneur externe, facultatif).
    python unreal/scripts/analyse_perf_dialogue.py <étiquette> [fichier_echantillonneur.csv]
Écrit perf_<étiquette>_resume.json à côté du journal et affiche un tableau.
Le temps d'image est celui du profileur (« FrameTime »), pas le delta de Slate, que le moteur plafonne à 125 ms (8 images/s).
"""
import csv
import datetime
import json
import re
import statistics as st
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
SORTIE = RACINE / "out" / "vieux_carre" / "unreal" / "captures" / "dialogue_gemma"
CSV_DIR = RACINE / "unreal" / "VieuxCarre" / "Saved" / "Profiling" / "CSV"
COLS = ["FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime"]


def lire_segment(chemin):
    lignes = list(csv.reader(open(chemin, encoding="utf-8", errors="ignore")))
    if not lignes:
        return {}
    h = lignes[0]
    out = {}
    for c in COLS:
        if c in h:
            i = h.index(c)
            v = []
            for ligne in lignes[1:]:
                try:
                    v.append(float(ligne[i]))
                except (ValueError, IndexError):
                    pass
            out[c] = v
    return out


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(len(v) * p))]


def resume_colonne(v):
    return {"moy": round(st.mean(v), 1), "med": round(st.median(v), 1), "p99": round(pct(v, 0.99), 1), "max": round(max(v), 1)}


def stats(data):
    ft = data["FrameTime"]
    r = {"images": len(ft)}
    for c in COLS:
        if data.get(c):
            r[c] = resume_colonne(data[c])
    r["fps_moyen"] = round(1000.0 * len(ft) / sum(ft), 2)
    r["fps_1pct_lent"] = round(1000.0 / pct(ft, 0.99), 2)
    return r


def main():
    et = sys.argv[1]
    J = json.loads((SORTIE / f"perf_{et}.json").read_text(encoding="utf-8"))
    ech = None
    if len(sys.argv) > 2:
        lignes = list(csv.reader(open(sys.argv[2], encoding="utf-8", errors="ignore")))
        ech = (lignes[0], lignes[1:])
    R = {}
    brut = {}
    for nom, segs in J.get("csv", {}).items():
        data = {c: [] for c in COLS}
        for sg in segs:
            f = CSV_DIR / sg
            if f.exists():
                d = lire_segment(f)
                for c in COLS:
                    data[c] += d.get(c, [])[2:]   # les deux premières images d'un segment servent de mise en route
        if not data["FrameTime"]:
            continue
        brut[nom] = data
        r = stats(data)
        if nom in J.get("fenetres", {}) and ech:
            f = J["fenetres"][nom]
            h, rows = ech
            icpu = [i for i, x in enumerate(h) if "Processor(_Total)" in x]
            iue = [i for i, x in enumerate(h) if "Process(UnrealEditor)" in x]
            sel = [row for row in rows if f["debut_epoch"] <= datetime.datetime.strptime(row[0], "%m/%d/%Y %H:%M:%S.%f").timestamp() <= f["fin_epoch"]]
            if sel and icpu:
                r["cpu_total_pct"] = round(st.mean(float(x[icpu[0]] or 0) for x in sel), 1)
            if sel and iue:
                r["cpu_unreal_coeurs"] = round(st.mean(float(x[iue[0]] or 0) for x in sel) / 100.0, 2)
        R[nom] = r
    groupes = {"base (avant + après)": ["base_avant", "base_apres"], "repos (conversation ouverte, rien à calculer)": [n for n in brut if n.startswith("repos")],
               "calcul d'une réplique": [n for n in brut if n.startswith("calcul")], "préparation": ["preparation"], "chargement du modèle": ["chargement"],
               "fermeture (souvenir)": ["fermeture"]}
    G = {}
    for g, noms in groupes.items():
        noms = [n for n in noms if n in brut]
        if noms:
            G[g] = stats({c: sum((brut[n].get(c, []) for n in noms), []) for c in COLS})
    paires = []
    for n in brut:
        if n.startswith("calcul_"):
            k = n.split("_", 1)[1]
            rp = "repos_" + k
            if rp in brut:
                a, b = st.mean(brut[rp]["FrameTime"]), st.mean(brut[n]["FrameTime"])
                paires.append({"reponse": k, "repos_ms": round(a, 1), "calcul_ms": round(b, 1), "ecart_pct": round(100.0 * (b - a) / a, 1)})
    (SORTIE / f"perf_{et}_resume.json").write_text(json.dumps({"fenetres": R, "groupes": G, "paires": paires}, indent=1, ensure_ascii=False), encoding="utf-8")
    ent = f"{'':44} {'img':>5} {'fps':>6} {'1%':>6} {'trame ms':>9} {'jeu ms':>7} {'rendu':>6} {'GPU':>6} {'CPU %':>6} {'coeurs UE':>9}"
    print(ent)
    for nom, r in R.items():
        print(f"{nom:44} {r['images']:5d} {r['fps_moyen']:6.2f} {r['fps_1pct_lent']:6.2f} {r['FrameTime']['moy']:9.1f} {r['GameThreadTime']['moy']:7.1f} "
              f"{r['RenderThreadTime']['moy']:6.1f} {r['GPUTime']['moy']:6.1f} {r.get('cpu_total_pct', 0):6.1f} {r.get('cpu_unreal_coeurs', 0):9.2f}")
    print("--- groupes")
    for nom, r in G.items():
        print(f"{nom:44} {r['images']:5d} {r['fps_moyen']:6.2f} {r['fps_1pct_lent']:6.2f} {r['FrameTime']['moy']:9.1f} {r['GameThreadTime']['moy']:7.1f} "
              f"{r['RenderThreadTime']['moy']:6.1f} {r['GPUTime']['moy']:6.1f}")
    print("--- paires repos -> calcul (temps d'image moyen)")
    for p in paires:
        print(p)
    if paires:
        print("écart moyen :", round(st.mean(p["ecart_pct"] for p in paires), 1), "% ; médian :", round(st.median(p["ecart_pct"] for p in paires), 1), "%")


main()
