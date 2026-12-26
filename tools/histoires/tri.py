"""Tri des captures d'un essai : signale ce qu'il faut regarder en premier. Il ne juge pas la beauté, et ne dispense
pas de regarder la planche.

    python tools/histoires/tri.py <dossier d'essai> <id> [--sobre]    captures noires, surexposées, unies, en double, figées, hors champ, tête coupée
    python tools/histoires/tri.py --plans <id> [--sobre]              sans Unreal : plans dont la caméra rate celui qui parle

« Hors champ » est calculé depuis histoire.json (places et focale à 55 % du plan, sans les murs) : à confirmer à l'image.
"""
import math, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chemins import Sim, charger   # noqa: E402

MUETS = {"narrateur", "", None}


def hors_champ(c, p):
    """Le point (cm) est-il hors de l'image de ce cadrage (16:9, bandes noires comprises) ?"""
    f = [b - a for a, b in zip(c["cam"], c["cible"])]
    n = math.hypot(*f) or 1.0
    f = [x / n for x in f]
    plat = math.hypot(f[0], f[1]) or 1e-6
    d = (-f[1] / plat, f[0] / plat, 0.0)                                   # droite
    h = (f[1] * d[2] - f[2] * d[1], f[2] * d[0] - f[0] * d[2], f[0] * d[1] - f[1] * d[0])
    if h[2] < 0:
        h = [-x for x in h]
    v = [b - a for a, b in zip(c["cam"], p)]
    z = sum(a * b for a, b in zip(v, f))
    if z <= 10:
        return True
    t = math.tan(math.radians(c["champ"]) / 2)
    return abs(sum(a * b for a, b in zip(v, d))) / z > t * 1.03 or abs(sum(a * b for a, b in zip(v, h))) / z > t * 9 / 16 * 0.85


def cadrage_douteux(c, personnes):
    """Signalements sur un plan, d'après les seules données."""
    p = c["plan"]
    if p.get("noir"):
        return []
    r = []
    tete = lambda q: 118 if q in c["assis"] else 160
    attendus = [q for q in c["parlent"] if q not in MUETS]
    if isinstance(p.get("regarde"), str):
        attendus.append(p["regarde"].removeprefix("tete:"))
    for q in dict.fromkeys(attendus):
        a = c["joueur"] if q in ("joueur", "camille") else c["acteurs"].get(q)
        if not a:
            continue
        x, y, z = a[0]
        if all(hors_champ(c, (x, y, z + k)) for k in (40, 100, 165)):
            r.append(f"{q} hors champ (calculé)")
    for q, a in c["acteurs"].items():
        # plan rapproché où le buste est dans l'image et pas la tête (peut être voulu : visage caché)
        if q in personnes and a and math.dist(c["cam"][:2], a[0][:2]) < 300:
            x, y, z = a[0]
            if not hors_champ(c, (x, y, z + tete(q) * 0.65)) and hors_champ(c, (x, y, z + tete(q))):
                r.append(f"tête de {q} hors cadre (calculé)")
        if q in personnes and a and math.dist(c["cam"], (a[0][0], a[0][1], a[0][2] + tete(q))) < 35:
            r.append(f"caméra dans la tête de {q} (calculé)")
    return r


def vignette(f):
    from PIL import Image
    return Image.open(f).convert("L").resize((96, 54), 2)


def quantile(histo, q):
    """Valeur (0 à 255) sous laquelle se trouve la part `q` de l'image."""
    n, reste = 0, q * sum(histo)
    while n < 255 and reste > histo[n]:
        reste -= histo[n]
        n += 1
    return n


def personnes(h):
    """Les acteurs en chair et en os (ni bêtes ni décors)."""
    return {k for k, v in h.get("acteurs", {}).items() if v.get("genre", "personne") == "personne"}


def analyser(dossier, ident, sobre=False):
    """{nom de capture: [signalements]} pour un dossier d'essai."""
    from PIL import ImageChops, ImageStat
    dossier = Path(dossier)
    h = charger(ident)
    sim = Sim(h, sobre)
    plans = {}
    films = {}
    for c in sim.cadrages():
        if c.get("film"):
            films.setdefault(c["nom"], []).append(c)           # capture « plan_<nom> », puis « plan_<nom>_2 »…
        else:
            plans.setdefault((c["nom"], c["n"]), []).append(c)
    noirs_voulus = {(e.get("nom", "x"), n) for e in sim.etapes.values() if e.get("type") == "cinema"
                    for n, p in enumerate(sim.plans(e, frozenset()), 1) if p.get("noir")}
    gens = personnes(h)
    r, avant, meme = {}, None, 0
    for f in sorted(dossier.glob("*.png"), key=lambda f: int(f.name.split("_")[0]) if f.name.split("_")[0].isdigit() else 0):
        try:
            im = vignette(f)
        except Exception:
            r[f.name] = ["image illisible"]
            continue
        titre = re.sub(r"^\d+_", "", f.stem)
        m = re.fullmatch(r"cine_(.*)_plan(\d+)", titre)
        cle = (m[1], int(m[2])) if m else None
        milieu = im.crop((0, 7, 96, 47))                       # sans les bandes noires du cinéma
        histo = milieu.histogram()
        total, haut = 0, 255
        for v in range(255, -1, -1):
            total += histo[v]
            if total >= 40:                                    # le centième le plus clair
                haut = v
                break
        stat = ImageStat.Stat(milieu)
        s = []
        if haut < 28:
            if cle not in noirs_voulus and not titre.endswith("_acte"):      # le carton d'acte est noir
                s.append("image noire")
        elif stat.mean[0] < 9 and not titre.endswith(("_acte", "fin")):
            s.append("très sombre")
        elif titre.startswith("plan_") and quantile(histo, .90) < 40:
            s.append("trop sombre pour voir l'action")
        elif sum(histo[238:]) > 0.15 * sum(histo):
            s.append("surexposée")
        elif stat.stddev[0] < 3:
            s.append("image unie")
        if titre == "echec":
            s.append("échec en jeu")
        # en double : même image que la précédente (le dialogue et les choix d'une même étape se ressemblent, c'est normal)
        groupe = re.sub(r"_(dialogue|choix|fiche|acte)$", "", titre)
        if avant and haut >= 28 and ImageStat.Stat(ImageChops.difference(im, avant[0])).mean[0] < 1.2:
            meme += 1
            if groupe != avant[1]:
                s.append(f"identique à {avant[2]}")
            if meme >= 2:
                s.append("jeu figé ?")
        else:
            meme = 0
        avant = (im, groupe, f.name)
        du_film = []
        if titre.startswith("plan_"):
            nom, k = titre[5:].removesuffix("_fin") if titre.endswith("_fin") and titre[5:] not in films else titre[5:], 1
            if nom not in films and (q := re.fullmatch(r"(.*)_(\d+)", nom)):
                nom, k = q[1], int(q[2])
            du_film = [] if titre.endswith("_fin") else films.get(nom, [])[k - 1:k]
        for c in plans.get(cle, [])[:1] + du_film:
            s += cadrage_douteux(c, gens)
        if s:
            r[f.name] = s
    return r


def plans_douteux(ident, sobre=False):
    """[(étape, plan, signalements)] sans lancer le jeu."""
    r, h = [], charger(ident)
    for c in Sim(h, sobre).cadrages():
        s = cadrage_douteux(c, personnes(h))
        if s:
            r.append((c["etape"], c["n"], s))
    return r


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    sobre = "--sobre" in sys.argv
    if "--plans" in sys.argv and a:
        r = plans_douteux(a[0], sobre)
        for etape, n, s in r:
            print(f"{etape} plan {n} : {', '.join(s)}")
        print(f"{a[0]} : {len(r)} plan(s) à vérifier")
        return
    if len(a) < 2:
        sys.exit("usage : tri.py <dossier d'essai> <id> [--sobre]  |  tri.py --plans <id>")
    r = analyser(a[0], a[1], sobre)
    for nom, s in r.items():
        print(f"{nom} : {', '.join(s)}")
    print(f"{len(r)} capture(s) signalée(s) sur {len(list(Path(a[0]).glob('*.png')))}")


if __name__ == "__main__":
    main()
