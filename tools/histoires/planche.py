"""Planches de captures.

    python tools/histoires/planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]   toutes les captures d'un essai
    python tools/histoires/planche.py --resume <id> [sortie.jpg]     toute une histoire en une ou deux pages, d'après out/essais/fab_<id>_*

Résumé : les captures presque identiques sont enlevées (d'un essai à l'autre aussi), les douteuses viennent en tête,
encadrées en rouge avec leur motif, puis le reste dans l'ordre de l'histoire.
"""
import glob, os, re, sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

RACINE = Path(__file__).resolve().parents[2]
COLONNES, LIGNES, LARGEUR, PAGES = 4, 6, 400, 2


def numero(q):
    n = os.path.basename(q).split("_")[0]
    return int(n) if n.isdigit() else 0


def pages(images, sortie, c, w, par):
    """images : [(fichier, légende, motif ou "")] -> fichiers écrits (sortie.jpg, sortie_2.jpg…)."""
    h = w * 9 // 16
    F = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
    nom, ext = os.path.splitext(str(sortie))
    for vieux in [str(sortie), *glob.glob(glob.escape(nom) + "_[0-9]*" + ext)]:
        if os.path.exists(vieux):
            os.remove(vieux)
    ecrits = []
    for page in range(0, len(images), par):
        ici = images[page:page + par]
        P = Image.new("RGB", (w * c, h * -(-len(ici) // c)), "black")
        for i, (q, t, motif) in enumerate(ici):
            try:
                im = Image.open(q).convert("RGB").resize((w, h), 1)
            except Exception:
                im, motif = Image.new("RGB", (w, h), (60, 0, 0)), motif or "image illisible"
            dr = ImageDraw.Draw(im)
            dr.rectangle((0, 0, dr.textlength(t, font=F) + 8, 19), fill="black")
            dr.text((4, 1), t, font=F, fill=(255, 220, 120))
            if motif:
                dr.rectangle((0, 0, w - 1, h - 1), outline=(255, 40, 40), width=4)
                dr.rectangle((0, h - 20, dr.textlength(motif, font=F) + 8, h), fill=(150, 0, 0))
                dr.text((4, h - 19), motif, font=F, fill="white")
            P.paste(im, (i % c * w, i // c * h))
        f = str(sortie) if page == 0 else f"{nom}_{page // par + 1}{ext}"
        P.save(f, quality=88)
        ecrits.append(f)
    return ecrits


def captures(dossier, motif="*.png"):
    return sorted(glob.glob(os.path.join(glob.escape(str(dossier)), motif)), key=lambda q: (numero(q), q))


def planche(dossier, sortie, motif="*.png", colonnes=3, largeur=640, par_page=0):
    f = captures(dossier, motif)
    if f:
        pages([(q, os.path.basename(q)[:-4], "") for q in f], sortie, colonnes, largeur, par_page or len(f))
    return len(f)


def resume(essais, sortie, maxi=COLONNES * LIGNES * PAGES):
    """essais : [(dossier, {nom de capture: [signalements]})]. Rend {total, douteuses, gardees, ecartees, pages}."""
    tout, rang = [], {}
    for dossier, signales in sorted(essais, key=lambda e: -len(captures(e[0]))):      # l'essai le plus long donne l'ordre
        avant = -1.0
        for q in captures(dossier):
            titre = re.sub(r"^\d+_", "", os.path.basename(q)[:-4])
            # une capture propre à une fin se range après celle qui la précède dans son essai
            if titre not in rang:
                rang[titre] = avant + 1e-4 * (len(rang) + 1) if avant >= 0 else float(len(rang))
            avant = rang[titre]
            try:
                v = Image.open(q).convert("L").resize((96, 54), 2)
            except Exception:
                v = Image.new("L", (96, 54), 0)
            tout.append({"f": q, "titre": titre, "groupe": re.sub(r"_(dialogue|choix|fiche|acte)$", "", titre), "v": v,
                         "s": ", ".join(signales.get(os.path.basename(q), [])), "essai": Path(dossier).name})

    def ecart(a, b):
        return ImageStat.Stat(ImageChops.difference(a["v"], b["v"])).mean[0]

    def pareille(x, y):
        # même vue d'un essai à l'autre : l'eau, les gestes et l'heure bougent ; dialogue et choix d'une étape se ressemblent
        seuil = 30 if x["titre"] == y["titre"] else 12 if x["groupe"] == y["groupe"] else 4
        return ecart(x, y) < seuil

    douteuses, vues = [], set()
    for x in tout:
        # « hors champ (calculé) » se répète à chaque essai : un exemplaire par vue et par motif
        cle = (x["titre"], re.sub(r"identique à \S+", "identique", x["s"]))
        if x["s"] and cle not in vues:
            vues.add(cle)
            douteuses.append(x)
    gardees = []
    for x in sorted((x for x in tout if not x["s"]), key=lambda x: rang[x["titre"]]):
        if not any(pareille(x, y) for y in douteuses + gardees):
            gardees.append(x)
    place = max(0, maxi - len(douteuses))
    ecartees = max(0, len(gardees) - place)
    if ecartees:
        # d'abord les fiches et le premier plan de chaque scène, puis le reste, réparti sur toute l'histoire
        def cle(x):
            return bool(re.search(r"_plan1$|_fiche$|^decouverte$|fin", x["titre"]))
        def repartir(l, n):
            return l if len(l) <= n else [l[int(i * len(l) / n)] for i in range(n)]
        tete = repartir([x for x in gardees if cle(x)], place)
        reste = repartir([x for x in gardees if not cle(x)], place - len(tete))
        gardees = sorted(tete + reste, key=lambda x: rang[x["titre"]])
    choix = (douteuses + gardees)[:maxi]
    court = lambda x: x["essai"].split("_fin_")[-1] if "_fin_" in x["essai"] else x["essai"]
    images = [(x["f"], x["titre"] + (f"  [{court(x)}]" if x["s"] else ""), x["s"].replace(" (calculé)", "")[:60]) for x in choix]
    ecrits = pages(images, sortie, COLONNES, LARGEUR, COLONNES * LIGNES) if images else []
    return {"total": len(tout), "douteuses": len(douteuses), "gardees": len(choix), "ecartees": ecartees + max(0, len(douteuses) - maxi), "pages": ecrits}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = sys.argv[1:]
    if a[:1] == ["--resume"] and len(a) >= 2:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import tri
        ident = a[1]
        essais = [(d, tri.analyser(d, ident, d.name.endswith("_sobre")))
                  for d in sorted((RACINE / "out" / "essais").glob(f"fab_{ident}_*")) if d.is_dir()]
        if not essais:
            sys.exit(f"aucun essai out/essais/fab_{ident}_*")
        sortie = Path(a[2]) if len(a) > 2 else RACINE / "out" / "fabrique" / ident / "resume.jpg"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        r = resume(essais, sortie)
        print(f"{r['total']} captures, {r['gardees']} gardées dont {r['douteuses']} douteuses, {r['ecartees']} non montrées")
        print("\n".join(r["pages"]))
        return
    if len(a) < 2:
        sys.exit("usage : planche.py <dossier> <sortie.jpg> [motif] [colonnes] [largeur] [par_page]  |  planche.py --resume <id> [sortie.jpg]")
    d, out = a[0], a[1]
    n = planche(d, out, a[2] if len(a) > 2 else "*.png", int(a[3]) if len(a) > 3 else 3,
                int(a[4]) if len(a) > 4 else 640, int(a[5]) if len(a) > 5 else 0)
    if not n:
        sys.exit("aucune image")
    print(n, "images")


if __name__ == "__main__":
    main()
