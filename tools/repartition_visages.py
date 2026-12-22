"""Répartit les visages MetaHuman entre les passants : sans cela, le tirage visage par visage donnait onze fois le même.

    blender -b --factory-startup --python-exit-code 1 -P tools/repartition_visages.py

Écrit `blender/tetes_repartition.json` {"personnage|pose": visage}, lu par `tetes_mh.choix` (qui tire lui-même si l'entrée manque). Pour chaque passant de
out/vieux_carre/passants/passants.json : la peau et l'âge les plus proches, avec une pénalité par emploi déjà fait. Refaire ensuite l'export des têtes
(`export_passants.py --tetes`)."""
import collections
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "blender"), str(ROOT)]
import bpy  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
import passants as P  # noqa: E402
import people  # noqa: E402
import tetes_mh as T  # noqa: E402

fiches = [p for p in json.loads((ROOT / "out/vieux_carre/passants/passants.json").read_text(encoding="utf-8"))["personnages"] if p.get("mh")]
lum = lambda c: float(c[0] * .2126 + c[1] * .7152 + c[2] * .0722)
presents = T.noms()
clair = {n: lum(T.peau_mh(n)) for n in presents}
corps = {w: lum(T.clarte(P.peau_corps(P.SRC / w))) for w in sorted({p["personnage"] for p in fiches})}


# les textures MetaHuman sont dans l'ensemble plus sombres que celles des corps : on compare chacun à sa propre moyenne (le corps prend ensuite le teint du visage)
moy = lambda d: sum(math.log(max(v, .01)) for v in d.values()) / len(d)
m_clair, m_corps = moy(clair), moy(corps)


def ecart(who, n):
    a0, a1 = T.ages_corps(who)
    return .6 * abs(math.log(max(clair[n], .01)) - m_clair - math.log(max(corps[who], .01)) + m_corps) + .05 * max(0, a0 - T.AGES.get(n, 35) - 4, T.AGES.get(n, 35) - a1 - 4)


res, emplois = {}, collections.Counter()
# les corps difficiles à servir d'abord ; les deux variantes d'un même corps ont toujours deux visages
liste = lambda p: [n for n in (T.FEMMES if p["sexe"] == "F" else T.HOMMES) if n in presents]
for p in sorted(fiches, key=lambda p: (-sorted(ecart(p["personnage"], n) for n in liste(p))[2], p["personnage"], p["source"])):
    who = p["personnage"]
    deja = {v for k, v in res.items() if k.split("|")[0] == who}
    n = min((n for n in liste(p) if n not in deja), key=lambda n: (ecart(who, n) + .13 * emplois[n], n))
    res[f"{who}|{p['source']}"] = n
    emplois[n] += 1
(ROOT / "blender/tetes_repartition.json").write_text(json.dumps(dict(sorted(res.items())), ensure_ascii=False, indent=1), encoding="utf-8")
print("CLAIR", {n: round(v, 3) for n, v in sorted(clair.items(), key=lambda x: x[1])})
print("CORPS", {n: round(v, 3) for n, v in sorted(corps.items(), key=lambda x: x[1])})
print("REPARTITION", len(res), dict(emplois.most_common()))
e = sorted(((ecart(*[k.split("|")[0], v]), k, v) for k, v in res.items()), reverse=True)
print("PLUS LOIN", [(round(a, 2), k, v) for a, k, v in e[:10]])
