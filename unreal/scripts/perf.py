"""Parcours de mesure des performances (chantier P1, docs/UNREAL.md, « Performances »), hors éditeur. Python ordinaire (pas celui d'Unreal).

    python unreal/scripts/perf.py reference                       # tous les lieux, préréglage Qualité (défaut du jeu)
    python unreal/scripts/perf.py essai --lieux bourbon,jackson --preset 0 --cvar "r.X 1" --regle echelle=50 --csv --capture
    python unreal/scripts/perf.py essai --lieux bourbon --trace --duree 4  puis  perf.py profil essai bourbon --fils GameThread   # temps par fonction
    python unreal/scripts/perf.py rapport reference apres         # tableau comparé
Options : --exe (paquet au lieu de l'éditeur en -game), --res 3440x1440, --duree, --pose, --variantes fichier.json ([{"nom", "preset", "commandes", "reglages"}] : chacune
est jouée à chaque lieu dans la même session, sans relancer le jeu). Rendu hors écran : juste même si la session Windows est verrouillée.
Prend et rend lui-même les deux verrous (VC_VERROUS : leur dossier). Sorties : out/vieux_carre/unreal/perf/<nom>/ (plan, mesures.json, images, csv, jeu.log).
"""
import argparse
import csv
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
PERF = RACINE / "out" / "vieux_carre" / "unreal" / "perf"
PROJET = RACINE / "unreal" / "VieuxCarre" / "VieuxCarre.uproject"
EDITEUR = Path("C:/Users/Cyril/Epic Games/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe")
EXE = Path(os.environ.get("VC_EXE") or RACINE / "out/vieux_carre/jeu/Windows/VieuxCarre/Binaries/Win64/VieuxCarre.exe")
# x, y, z, lacet (cm d'Unreal) ; tour : la caméra fait un tour complet pendant la mesure ; course : 5,2 m/s en ligne droite (chargement des cases)
LIEUX = {
    "bourbon": dict(lieu=(-6400, 515.95, 190, 180)), "jackson": dict(lieu=(518, 30000, 190, -90)), "portail": dict(lieu=(535, 21600, 190, -90)),
    "fanfare": dict(lieu=(-900, 32500, 190, -90)), "nef": dict(lieu=(485, 19300, 260, -90)), "berge": dict(lieu=(465, 38146, 540, -90)),
    "bourbon_nuit": dict(lieu=(-6400, 515.95, 190, 180), nuit=1), "jackson_nuit": dict(lieu=(518, 30000, 190, -90), nuit=1),
    # vues des photos de référence (comparaison d'image, chantier graphique)
    "angle": dict(lieu=(5280, 11532, 190, -37.5), tangage=6), "rue": dict(lieu=(-35700, 11352, 190, -1.5), tangage=0), "aerien": dict(lieu=(-5762, 41474, 6200, -70.8), tangage=-15, vitesse=1, cap=-70.8, tour=0), "angle_nuit": dict(lieu=(5280, 11532, 190, -37.5), tangage=6, nuit=1),
    # gros plans (champ étroit, le joueur cachée) : détail de près, chantier graphique
    "gp_fanfare": dict(lieu=(-900, 32500, 190, -90), champ=26, tangage=0, tour=0), "gp_mur": dict(lieu=(-6400, 515.95, 190, 215), champ=38, tangage=4, tour=0),
    "gp_brique": dict(lieu=(-6400, 515.95, 190, 128), champ=45, tangage=12, tour=0), "gp_angle": dict(lieu=(5280, 11532, 190, -37.5), champ=22, tangage=0, tour=0),
    "gp_palmier": dict(lieu=(518, 30000, 190, -62), champ=26, tangage=2, tour=0), "gp_passants": dict(lieu=(-6400, 515.95, 190, 180), champ=16, tangage=-2, tour=0),
    "gp_sol": dict(lieu=(-6400, 515.95, 190, 160), champ=45, tangage=-30, tour=0), "gp_voitures": dict(lieu=(5280, 11532, 190, -20), champ=24, tangage=-3, tour=0),
    "course": dict(lieu=(-30000, 515.95, 190, 0), vitesse=520, cap=0, duree=40, tour=0),
}
# Garden District (--carte /Game/Garden/L_GardenDistrict --lieux gd_...) : caméra libre fixe, mêmes points avant et après l'agrandissement
# nom : x, y, z (m du plan), cap (degrés du plan), tangage
for _n, (_x, _y, _z, _c, _t) in dict(gd_avenue=(-30, -2.5, 1.75, 10, 2), gd_est=(44, -2.6, 1.8, 180, 2), gd_voie=(40, -10.6, 2.3, 180, 0), gd_haute=(-60, -40, 28, 38, -24),
                                     gd_cafe=(56, -2.5, 1.8, 40, 3), gd_cimetiere=(-23, 40, 2.6, 90, -4), gd_jardin=(13, 1, 2.0, 60, -6), gd_salon=(-12.6, 11.0, 2.9, 40, -8),
                                     gd_bout_est=(92, -2.5, 1.8, 0, 2), gd_bout_ouest=(-92, -2.5, 1.8, 180, 2),
                                     gd_manoirs=(150, -1.7, 1.75, 10, 4), gd_dentelle=(130, -3, 1.75, 60, 8), gd_square=(-162, 39, 1.9, 90, 0), gd_nuit=(164.5, 12.7, 2.75, 38, -3)).items():
    LIEUX[_n] = dict(lieu=(100 * _x - 300 * math.cos(math.radians(-_c)), -100 * _y - 300 * math.sin(math.radians(-_c)), 190, -_c), camera=[100 * _x, -100 * _y, 100 * _z, -_c, _t, 80], tangage=_t, tour=0)
LIEUX["gd_course"] = dict(lieu=(-9000, 200, 190, 0), vitesse=520, cap=0, duree=34, tour=0, tangage=-4)


def champ(d):
    """Gros plan : champ de la caméra réduit et promeneuse cachée (VCEssai.cpp), remis à chaque étape."""
    return ["vc.essai.retour", f"vc.champ {d.get('champ', 0)}"] + (["vc.essai BP_Promeneur bHiddenInGame True"] if "champ" in d or "camera" in d else [])


def plan(nom, a):
    variantes = json.loads(Path(a.variantes).read_text(encoding="utf-8")) if a.variantes else [{"nom": ""}]
    et = []
    if a.lieu:                                                # points de vue libres : nom:x:y:z:cap:champ:tangage
        for t in a.lieu:
            n, *v = t.split(":")
            x, y, z, cap, ch, ta = map(float, v)
            c, s = math.cos(math.radians(cap)), math.sin(math.radians(cap))       # la promeneuse, cachée, attend 3 m derrière la caméra libre
            LIEUX[n] = dict(lieu=(x - 300 * c, y - 300 * s, 190, cap), camera=[x, y, z, cap, ta, ch], tangage=ta, tour=0, nuit=int(n.endswith("_nuit")))
        a.lieux = ",".join(([a.lieux] if a.lieux else []) + [t.split(":")[0] for t in a.lieu])
    lieux = a.lieux.split(",") if a.lieux else [k for k, v in LIEUX.items() if "tangage" not in v]
    for li in lieux:
        d = LIEUX[li]
        for k, v in enumerate(variantes):
            duree = d.get("duree", a.duree)
            et.append({"nom": li + ("_" + v["nom"] if v["nom"] else ""), "lieu": d["lieu"], "nuit": d.get("nuit", 0), "preset": v.get("preset", a.preset),
                       "reglages": {**{r.split("=")[0]: float(r.split("=")[1]) for r in a.regle}, **v.get("reglages", {})}, "commandes": champ(d) + d.get("commandes", []) + a.cvar + v.get("commandes", []),
                       "pose": a.pose, "duree": duree, "tour": d.get("tour", 360 / duree), "vitesse": d.get("vitesse", 0), "cap": d.get("cap", 0), "tangage": d.get("tangage", -6), "capture": int(a.capture), "csv": int(a.csv)})
            if d.get("marche"):
                et[-1]["marche"] = 1
            if d.get("camera"):
                et[-1]["camera"] = d["camera"]
            if v.get("fin") or a.fin:
                et[-1]["fin"] = a.fin + v.get("fin", [])
            if a.trace:                                          # profil par fonction (perf.py profil <nom> <étape>)
                f = (PERF / nom / (et[-1]["nom"] + ".utrace")).as_posix()
                et[-1].update(debut=[f"Trace.File {f} cpu,frame"], fin=["Trace.Stop"])
    d = PERF / nom
    d.mkdir(parents=True, exist_ok=True)
    (d / "plan.json").write_text(json.dumps({"sortie": d.as_posix(), "etapes": et}, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


class Verrous:
    def __init__(self):
        self.d = Path(os.environ.get("VC_VERROUS") or RACINE / "out" / "verrous")
        self.pris = []

    def __enter__(self):
        while True:          # les deux ou aucun : ne jamais garder l'un en attendant l'autre
            try:
                for n in ("verrou_ue", "verrou"):
                    (self.d / n).mkdir()
                    self.pris.append(self.d / n)
                return self
            except FileExistsError:
                self.__exit__()
                time.sleep(5)

    def __exit__(self, *_):
        for p in reversed(self.pris):
            p.rmdir()
        self.pris = []


def temps_cpu(poignee=None):
    """Secondes de processeur utilisées depuis le démarrage par toute la machine (sans l'inactivité), ou par un processus."""
    t = [ctypes.c_ulonglong() for _ in range(4)]
    k = ctypes.windll.kernel32
    if poignee is None:
        k.GetSystemTimes(*(ctypes.byref(x) for x in t[:3]))                # inactif, noyau (inactif compris), utilisateur
        return (t[1].value + t[2].value - t[0].value) / 1e7
    k.GetProcessTimes(ctypes.c_void_p(int(poignee)), *(ctypes.byref(x) for x in t))
    return (t[2].value + t[3].value) / 1e7


def lance(nom, a):
    d = plan(nom, a)
    (d / "mesures.json").unlink(missing_ok=True)
    w, h = a.res.split("x")
    cmd = ([str(EXE)] if a.exe else [str(EDITEUR), str(PROJET), a.carte, "-game"]) + [
        f"-VCPerf={(d / 'plan.json').as_posix()}", *(["-VCFocus"] if a.fenetre else ["-RenderOffScreen"]), "-windowed", f"-ResX={w}", f"-ResY={h}", "-ForceRes", "-nosplash", "-unattended", "-NoSound", "-NoVSync",
        f"-abslog={(d / 'jeu.log').as_posix()}"] + a.arg
    with Verrous():
        t = time.time()
        p = subprocess.Popen(cmd)
        vram, autres = 0, []
        av = (time.time(), temps_cpu(), 0.0)
        while p.poll() is None:
            time.sleep(5)
            ap = (time.time(), temps_cpu(), temps_cpu(p._handle))
            autres.append(max(0.0, (ap[1] - av[1] - ap[2] + av[2]) / (ap[0] - av[0])))
            av = ap
            try:
                vram = max(vram, int(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.split()[0]))
            except (ValueError, IndexError, OSError):
                pass
            if time.time() - t > a.limite:
                p.kill()                                         # seulement le jeu lancé ici
                print("ARRÊTÉ après", a.limite, "s")
        print("code", p.returncode, "durée", round(time.time() - t), "s, mémoire vidéo au plus", vram, "Mo")
        autres = sorted(autres) or [0.0]
        print(f"fils de processeur pris par d'autres programmes : médiane {autres[len(autres) // 2]:.1f}, au plus {autres[-1]:.1f}")
        if autres[len(autres) // 2] > 2.0 or autres[int(len(autres) * 0.8)] > 4.0:
            print("ATTENTION : la machine travaillait pour un autre programme, les temps « jeu » et « rendu » de cette série ne valent rien (le temps « gpu » reste valable)")
    rapport([nom])


def lit(nom):
    return {m["nom"]: m for m in json.loads((PERF / nom / "mesures.json").read_text(encoding="utf-8"))}


def rapport(noms):
    for nom in noms:
        print(f"== {nom}")
        print(f"{'étape':34}{'i/s':>7}{'méd':>7}{'p95':>7}{'p99':>7}{'max':>7}{'>33':>5}{'jeu':>7}{'rendu':>7}{'rhi':>6}{'gpu':>7}  charge")
        for m in lit(nom).values():
            print(f"{m['nom']:34}{m['ips']:7.1f}{m['mediane_ms']:7.1f}{m['p95_ms']:7.1f}{m['p99_ms']:7.1f}{m['max_ms']:7.0f}{m['sup_33ms']:5.0f}{m['jeu_ms']:7.1f}{m['rendu_ms']:7.1f}{m['rhi_ms']:6.1f}"
                  f"{m['gpu_ms']:7.1f}  {m['chargement_s']:.0f} s  {m['taille']}" + (f"  affichées {m['affichees']:.0f}" if m.get("affichees") else ""))


def colonnes(nom, etape, n=30):
    """Moyenne des colonnes d'un CSV du moteur, les plus grandes d'abord."""
    with open(PERF / nom / f"{etape}.csv", encoding="utf-8", errors="replace") as f:
        L = list(csv.reader(f))
    t = L[0]
    som, nb = [0.0] * len(t), 0
    for r in L[1:]:
        if len(r) < len(t) - 2 or r[:1] == ["[HasHeaderRowAtEnd]"] or r[0] == t[0]:
            continue
        try:
            v = [float(x or 0) if i else 0 for i, x in enumerate(r[:len(t)])]
        except ValueError:
            continue
        som = [a + b for a, b in zip(som, v + [0] * (len(t) - len(v)))]
        nb += 1
    for v, k in sorted(((s / max(nb, 1), k) for s, k in zip(som, t)), reverse=True)[:n]:
        print(f"{v:12.3f}  {k}")


def profil(nom, etape, n=45, fils="GameThread"):
    """Temps par fonction (ms par image) d'une trace, par UnrealInsights sans fenêtre ; fils : noms de fils séparés par des virgules, * admis."""
    f = PERF / nom / (etape + ".utrace")
    s = PERF / nom / f"{etape}_{re.sub(r'[^A-Za-z]', '', fils)}.csv"
    s.unlink(missing_ok=True)
    subprocess.run(f'"{EDITEUR.with_name("UnrealInsights.exe").as_posix()}" -OpenTraceFile="{f.as_posix()}" -NoUI -AutoQuit -ABSLOG="{(PERF / nom / "insights.log").as_posix()}" '
                   f'-ExecOnAnalysisCompleteCmd="TimingInsights.ExportTimerStatistics {s.as_posix()} -threads={fils}"', capture_output=True)
    images = lit(nom)[etape]["images"]
    g = {}
    for r in csv.DictReader(open(s, encoding="utf-8-sig")):
        k = re.sub(r"_UAID.*|_C_\d+$|_\d+$", "", r["Name"])
        v = g.setdefault(k, [0.0, 0.0, 0])
        v[0] += float(r["Incl"]) * 1000 / images
        v[1] += float(r["Excl"]) * 1000 / images
        v[2] += int(r["Count"]) / images
    for c, t in ((0, "INCLUS"), (1, "EXCLUS")):
        print(f"-- {t} (ms par image : inclus, exclus, appels) {fils}")
        for k, v in sorted(g.items(), key=lambda x: -x[1][c])[:n]:
            print(f"{v[0]:8.2f}{v[1]:8.2f}{v[2]:9.1f}  {k[:110]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("nom")
    ap.add_argument("suite", nargs="*")
    ap.add_argument("--carte", default="/Game/Ville/L_VieuxCarre")                # autre carte : avec --lieu (les LIEUX nommés sont ceux de la ville)
    ap.add_argument("--lieux")
    ap.add_argument("--lieu", action="append", default=[], help="point de vue libre : nom:x:y:z:cap:champ:tangage (cm, degres) ; nom en _nuit : le soir")
    ap.add_argument("--preset", type=int, default=1)
    ap.add_argument("--cvar", action="append", default=[])
    ap.add_argument("--regle", action="append", default=[])
    ap.add_argument("--arg", action="append", default=[])
    ap.add_argument("--fin", action="append", default=[], help="commande de console en fin de mesure (ex. rhi.DumpResourceMemory summary)")
    ap.add_argument("--variantes")
    ap.add_argument("--res", default="3440x1440")
    ap.add_argument("--duree", type=float, default=12)
    ap.add_argument("--pose", type=float, default=8)
    ap.add_argument("--limite", type=float, default=1800)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--fils", default="GameThread")
    for o in ("csv", "capture", "exe", "trace", "fenetre"):
        ap.add_argument("--" + o, action="store_true")
    a = ap.parse_args()
    if a.nom == "rapport":
        rapport(a.suite)
    elif a.nom == "colonnes":
        colonnes(a.suite[0], a.suite[1], a.n)
    elif a.nom == "profil":
        profil(a.suite[0], a.suite[1], a.n, a.fils)
    else:
        lance(a.nom, a)
