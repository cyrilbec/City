"""Catalogue des lieux et cadrages déjà employés par les histoires, tiré des histoire.json.

    python tools/histoires/catalogue.py                          réécrit docs/LIEUX_HISTOIRES.md
    python tools/histoires/catalogue.py --pres <x> <y> [niveau] [rayon_m]   cadrages autour d'un point (cm Unreal), à recopier
    python tools/histoires/catalogue.py --captures <dossier d'essai> <id>   note « vu en jeu » les plans capturés sans signalement
    python tools/histoires/catalogue.py --valider <capture.png>  après l'avoir regardée : cadrage bon
    python tools/histoires/catalogue.py --rejeter <capture.png>  après l'avoir regardée : à ne pas reprendre

« vu » : une capture sans signalement le montre (rien n'est dit de sa beauté). « validé » : quelqu'un l'a regardée.
L'état est dans docs/lieux_vus.json ; un cadrage modifié dans son histoire le perd.
"""
import datetime, json, math, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemins import RACINE, Sim, charger, toutes, point   # noqa: E402

VUS = RACINE / "docs" / "lieux_vus.json"
SORTIE = RACINE / "docs" / "LIEUX_HISTOIRES.md"


def lire_vus():
    try:
        return json.loads(VUS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def ecrire_vus(v):
    VUS.write_text(json.dumps(v, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def cle(niveau, c):
    r = lambda p: ",".join(str(int(round(x / 25))) for x in p)
    return f"{niveau}|{r(c['cam'])}|{r(c['cible'])}|{round(c['champ'])}|{c['moment']}"


def releve(ident):
    """(niveau, cadrages, lieux d'action [(point, usage, moment, étape)]) d'une histoire."""
    h = charger(ident)
    niveau = h.get("niveau", "ville")
    cadrages = Sim(h).cadrages()
    actions = []
    for k in ("depart", "decouverte"):
        if h.get(k, {}).get("a"):
            actions.append((h[k]["a"][:3], k, "", k))
    for nom, e in h.get("etapes", {}).items():
        t, moment = e.get("type"), e.get("moment", "")
        if t == "parler":
            qui = e.get("qui")
            v = e.get("presents", {}).get(qui) or h.get("etapes", {}).get(e.get("base"), {}).get("presents", {}).get(qui)
            p = point((v or {}).get("a"), {}, None)
            if p:
                actions.append((p, "parler", moment, nom))
        for o in e.get("objets", []):
            p = point(o.get("a"), {}, None)
            if p:
                actions.append((p, t, moment, nom))
        p = point(e.get("but"), {}, None) if t == "infiltrer" else point(e.get("ou"), {}, None) if t == "aller" else None
        if p:
            actions.append((p, t, moment, nom))
    return niveau, cadrages, actions


def lieux(vus):
    """Regroupe à 10 m près : {niveau: [lieu]}."""
    r = {}

    def ajoute(niveau, p, ident, usage, moment, k=None):
        ici = next((x for x in r.setdefault(niveau, []) if math.dist(x["p"][:2], p[:2]) < 1000 and abs(x["p"][2] - p[2]) < 300), None)
        if not ici:
            ici = {"p": list(p), "histoires": set(), "usages": set(), "moments": set(), "cadrages": set(), "vus": set(), "valides": set()}
            r[niveau].append(ici)
        ici["histoires"].add(ident)
        ici["usages"].add(usage)
        if moment:
            ici["moments"].add(str(moment))
        if k:
            ici["cadrages"].add(k)
            etat = vus.get(k, {}).get("etat")
            if etat in ("vu", "validé"):
                ici["vus"].add(k)
            if etat == "validé":
                ici["valides"].add(k)

    for ident in toutes():
        niveau, cadrages, actions = releve(ident)
        for p, usage, moment, _ in actions:
            ajoute(niveau, p, ident, usage, moment)
        for c in cadrages:
            ajoute(niveau, c["cible"], ident, "cinéma", c["moment"], cle(niveau, c))
    return r


def ecrire():
    vus = lire_vus()
    t = ["# Lieux déjà employés par les histoires", "",
         "Fichier écrit par `python tools/histoires/catalogue.py` : ne pas le corriger à la main.",
         "Pour reprendre un cadrage : `python tools/histoires/catalogue.py --pres <x> <y> <niveau>`.",
         "Positions en cm Unreal, à 10 m près. « vus » : plans dont une capture existe sans signalement ; « validés » : regardés.", ""]
    for niveau, l in sorted(lieux(vus).items()):
        t += [f"## {niveau}", "", "| x, y, z | histoires | usages | moments | plans | vus | validés |", "|---|---|---|---|---|---|---|"]
        for x in sorted(l, key=lambda x: (x["p"][0], x["p"][1])):
            t.append(f"| {', '.join(str(int(round(v, -1))) for v in x['p'])} | {', '.join(sorted(x['histoires']))} | {', '.join(sorted(x['usages']))} "
                     f"| {', '.join(sorted(x['moments'])) or '-'} | {len(x['cadrages'])} | {len(x['vus'])} | {len(x['valides'])} |")
        t.append("")
    SORTIE.write_text("\n".join(t), encoding="utf-8", newline="\n")
    print(f"{SORTIE.relative_to(RACINE)} : {sum(len(l) for l in lieux(vus).values())} lieux")


def pres(x, y, niveau=None, rayon=10.0):
    vus, n = lire_vus(), 0
    for ident in toutes():
        niv, cadrages, _ = releve(ident)
        if niveau and niv != niveau:
            continue
        for c in cadrages:
            if math.dist((x, y), c["cible"][:2]) > rayon * 100:
                continue
            etat = vus.get(cle(niv, c), {})
            plan = {k: c["plan"][k] for k in ("de", "vers", "regarde", "regarde_fin", "champ", "champ_fin", "hauteur", "flou", "lumiere", "duree") if k in c["plan"]}
            qui = {q: [round(v) for v in a[0]] + [round(a[1])] for q, a in c["acteurs"].items() if a and math.dist(a[0][:2], c["cible"][:2]) < 600}
            print(f"{niv} {ident}/{c['etape']} plan {c['n']} [{etat.get('etat', 'jamais vu')}{' ' + etat['capture'] if etat else ''}] "
                  f"moment {c['moment'] or '-'}\n  {json.dumps(plan, ensure_ascii=False)}\n  acteurs [x,y,z,cap] : {json.dumps(qui)}")
            n += 1
    print(f"{n} cadrage(s)")


def captures(dossier, ident):
    """Note les plans capturés et sans signalement. Rend leur nombre."""
    from tri import analyser
    dossier = Path(dossier).resolve()
    niveau, cadrages, _ = releve(ident)
    signales = analyser(dossier, ident)
    vus, n = lire_vus(), 0
    for f in dossier.glob("*.png"):
        m = re.fullmatch(r"\d+_cine_(.*)_plan(\d+)", f.stem)
        if not m or f.name in signales:
            continue
        c = [c for c in cadrages if c["nom"] == m[1] and c["n"] == int(m[2])]
        if len(c) != 1:                     # deux scènes du même nom : on ne sait pas laquelle c'était
            continue
        k = cle(niveau, c[0])
        if vus.get(k, {}).get("etat") not in ("validé", "rejeté"):
            chemin = f.relative_to(RACINE).as_posix() if f.is_relative_to(RACINE) else f.as_posix()
            vus[k] = {"etat": "vu", "capture": chemin, "histoire": ident, "date": datetime.date.today().isoformat()}
            n += 1
    ecrire_vus(vus)
    return n


def juger(capture, etat):
    nom = Path(capture).resolve()
    vus = lire_vus()
    trouves = [k for k, v in vus.items() if (RACINE / v["capture"]).resolve() == nom]
    if not trouves:
        sys.exit("capture inconnue du catalogue (passer d'abord --captures)")
    for k in trouves:
        vus[k]["etat"] = etat
    ecrire_vus(vus)
    print(f"{nom.name} : {etat}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if not a:
        ecrire()
    elif a[0] == "--pres" and len(a) >= 3:
        pres(float(a[1]), float(a[2]), a[3] if len(a) > 3 else None, float(a[4]) if len(a) > 4 else 10.0)
    elif a[0] == "--captures" and len(a) == 3:
        print(f"{captures(a[1], a[2])} plan(s) notés « vus »")
        ecrire()
    elif a[0] in ("--valider", "--rejeter") and len(a) == 2:
        juger(a[1], "validé" if a[0] == "--valider" else "rejeté")
        ecrire()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
