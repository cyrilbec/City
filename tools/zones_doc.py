"""Documentation des zones : carte d'ensemble, puis une page et un plan par zone.

    python tools/zones_doc.py               docs/zones/README.md, une page par zone, plans dans docs/zones/cartes/
    python tools/zones_doc.py 13 14         seulement ces zones (et l'index)
    python tools/zones_doc.py --texte       sans redessiner les plans
    python tools/zones_doc.py 99 --ensemble seulement les deux cartes d'ensemble

Tout vient des données : monde/zones/, ambiances, villages, points d'intérêt, out/carte/. Ne pas corriger les pages à la main.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs as B  # noqa: E402
import carte_territoires as T  # noqa: E402
import structure as S  # noqa: E402
from carte_habillage import COULEURS, CREME, ENCRE, OR, police  # noqa: E402

DOC = RACINE / "docs" / "zones"
COULEURS.setdefault(19, (170, 96, 120))
NIVEAUX = (("haut_lieu", "Haut lieu", "H"), ("lieu", "Lieux", "L"), ("decouverte", "Découvertes", "D"))
TITRES = {"sol": "Sol", "arbres": "Arbres", "arbustes": "Arbustes", "herbes": "Herbes et fleurs", "litiere_bois_mort": "Litière et bois mort", "rochers": "Rochers",
          "eau": "Eau", "vent": "Vent", "meteo": "Météo", "sons": "Sons", "comportements_faune": "Comportement des bêtes", "chemins": "Chemins", "bati": "Bâti"}


def donnees():
    """Villages, points d'intérêt et ambiances {numéro: profil}, où qu'ils soient rangés."""
    if (RACINE / "tools/commun/donnees.py").is_file():
        from commun import donnees as d
        villages, points, prof = d.villages(), d.points_interet(), d.profils()
    else:
        c = RACINE / "data" / "carte"
        villages, points = B.lire(c / "villages.json"), B.lire(c / "points_interet.json")
        prof = [B.lire(f) for f in sorted((c / "profils").glob("*.json"))]
    prof = prof.values() if isinstance(prof, dict) else prof
    return villages, points, {p["zone"]: p for p in prof}


def fr(x, n=1):
    return ("%.*f" % (n, x)).replace(".", ",")


MOTS = {"espece": "espèce", "matiere": "matière", "matieres": "matières", "ou": "où", "par_ha": "par hectare", "portee_m": "portée (m)", "genre": "genre", "saison_visible": "saison visible",
        "activite": "activité", "materiaux": "matériaux", "repere": "repère", "metiers": "métiers", "betes": "bêtes", "communaute": "communauté", "apres_midi": "après-midi", "degage": "dégagé",
        "temperature_c": "température (°C)", "lumiere": "lumière", "densite": "densité", "debut": "début", "hauteur_m": "hauteur (m)", "especes": "espèces", "modele": "modèle", "tenue": "tenue"}


def mot(k):
    if k in MOTS:
        return MOTS[k]
    return str(k).replace("_pct", " (%)").replace("_cm", " (cm)").replace("_ha", " (par ha)").replace("_m", " (m)").replace("_c", " (°C)").replace("_", " ")


def dit(v):
    """Une valeur en clair, sans rien qui casse un tableau."""
    if v is None or v == "" or v == []:
        return ""
    if isinstance(v, bool):
        return "oui" if v else "non"
    if isinstance(v, float):
        return ("%g" % v).replace(".", ",")
    if isinstance(v, dict):
        return " ; ".join("%s : %s" % (mot(k), dit(x)) for k, x in v.items() if dit(x))
    if isinstance(v, list):
        if len(v) == 2 and all(isinstance(q, (int, float)) for q in v):
            return "%s à %s" % (dit(v[0]), dit(v[1]))
        return ", ".join(dit(q) for q in v)
    return str(v).replace("|", "/").replace("\n", " ")


def table(lignes, cles=None):
    if cles is None:
        cles = list(dict.fromkeys(k for q in lignes for k in q))
    cles = [k for k in cles if any(dit(q.get(k)) for q in lignes)]
    return ["| " + " | ".join(mot(k)[:1].upper() + mot(k)[1:] for k in cles) + " |", "|" + "---|" * len(cles)] + \
           ["| " + " | ".join(dit(q.get(k)) for k in cles) + " |" for q in lignes] + [""]


def couche(v):
    """N'importe quelle couche d'une ambiance : liste de fiches -> tableau, le reste -> liste."""
    if isinstance(v, list) and v and all(isinstance(q, dict) for q in v):
        return table(v)
    if isinstance(v, dict):
        res = ["- **%s** : %s" % (mot(k), dit(x)) for k, x in v.items() if dit(x) and not (isinstance(x, list) and x and isinstance(x[0], dict))]
        res += [""] if res else []
        for k, x in v.items():
            if isinstance(x, list) and x and isinstance(x[0], dict):
                res += ["*%s*" % mot(k), ""] + table(x)
        return res
    return [dit(v), ""] if dit(v) else []


def longueurs(g):
    """Kilomètres de tracés par zone, segment par segment."""
    res = {}
    genres = [("route", p) for p in T.M["routes"]] + [("voie ferrée", p) for p in T.M["rail"]] + [("rue de village", p) for p in T.M.get("rues_villages", [])]
    genres += [("sentier" if r["rang"] != "chemin" else "chemin de terre", r["pts"]) for r in T.M["reseau"]] + [("sentier", p) for p in T.M["sentiers"]]
    for nom, pts in genres:
        p = np.asarray(pts, float)[:, :2]
        for a, b in zip(p[:-1], p[1:]):
            z = g.get(B.case(*((a + b) / 2)))
            if z:
                res.setdefault(z, {}).setdefault(nom, 0.0)
                res[z][nom] += float(np.hypot(*(b - a))) / 1000
    return res


def mesures(z):
    """Terre, altitudes et milieux dans les rectangles d'une zone."""
    terre, hs, mil = 0, [], np.zeros(len(T.M["milieux"]))
    for x0, y0, x1, y1 in z["boites"]:
        j0, j1 = (max(int(np.ceil((x - T.X0) / T.PAS)), 0) for x in (x0, x1))
        i0, i1 = (max(int(np.ceil((y - T.Y0) / T.PAS)), 0) for y in (y0, y1))
        f = np.s_[i0:i1, j0:j1]
        sec = np.isnan(T.G["eau"][f])
        terre += sec.sum()
        hs.append(T.G["h"][f][sec])
        mil += np.bincount(T.G["milieu"][f][sec], minlength=len(mil))
    h = np.concatenate(hs)
    part = sorted(((m / max(mil.sum(), 1), T.M["milieux"][i]) for i, m in enumerate(mil)), reverse=True)
    return terre * T.PAS ** 2 / 1e6, (float(h.min()), float(h.max())) if len(h) else (0, 0), [(n, p) for p, n in part if p >= 0.01]


def plan(z, num, villages, points, fond, larg=1700):
    """Un plan par rectangle, avec 250 m de marge voilée ; les numéros renvoient aux tableaux de la page."""
    fichiers = []
    for i, (x0, y0, x1, y1) in enumerate(z["boites"]):
        marge = 250
        im, P = T.extrait(fond, np.zeros(fond.shape[:2], np.uint8), (x0 - marge, y0 - marge, x1 + marge, y1 + marge), larg)
        voile = Image.new("RGBA", im.size, (18, 24, 34, 130))
        a, b = P((x0, y1)), P((x1, y0))
        ImageDraw.Draw(voile).rectangle((*a, *b), fill=(0, 0, 0, 0))
        im = Image.alpha_composite(im.convert("RGBA"), voile).convert("RGB")
        d = ImageDraw.Draw(im)
        e = larg / (x1 - x0 + 2 * marge)
        pas = B.TAILLE
        for x in np.arange(x0, x1 + 1, pas):
            d.line([P((x, y0)), P((x, y1))], fill=(255, 255, 255), width=1)
        for y in np.arange(y0, y1 + 1, pas):
            d.line([P((x0, y)), P((x1, y))], fill=(255, 255, 255), width=1)
        c0, l0, c1, l1 = z["rects"][i]
        f = police(max(15, min(24, 0.06 * pas * e)))
        for c in range(c0, c1 + 1):
            for lig in range(l0, l1 + 1):
                bx, by, _, bh = B.boite(c, lig)
                q = P((bx, bh))
                d.text((q[0] + 9, q[1] + 8), B.nom_bloc(c, lig), font=f, fill=(255, 255, 255), stroke_width=1, stroke_fill=ENCRE)
        for r in T.M["reseau"]:
            p = np.asarray(r["pts"], float)[:, :2]
            if (p[:, 0].max() > x0 and p[:, 0].min() < x1 and p[:, 1].max() > y0 and p[:, 1].min() < y1):
                d.line([P(q) for q in p], fill=(120, 84, 54), width=2)
        T.traces(d, P, 1.3)
        for s in z["secteurs"]:
            p = S.place(s)
            if p:
                T.cadre(d, P, S.coins(p), 1.0)
        d.rectangle((*a, *b), outline=COULEURS[num], width=7)

        def marque(xy, texte, genre):
            x, y = P(xy)
            f2 = police(19, "g")
            if genre == "V":
                r = 17
                d.rectangle((x - r, y - r, x + r, y + r), fill=(120, 40, 36), outline=CREME, width=2)
            elif genre == "D":
                r = 13
                f2 = police(15, "g")
                d.ellipse((x - r, y - r, x + r, y + r), fill=(38, 54, 78), outline=CREME, width=1)
            else:
                r = 19 if genre == "L" else 25
                d.ellipse((x - r, y - r, x + r, y + r), fill=(196, 120, 40) if genre == "L" else OR, outline=ENCRE, width=3)
            d.text((x, y), texte, font=f2, fill=ENCRE if genre == "H" else (255, 255, 255), anchor="mm")

        dans = lambda p: x0 <= p[0] < x1 and y0 <= p[1] < y1
        for niveau, _, lettre in reversed(NIVEAUX):                  # les hauts lieux par-dessus
            for k, p in enumerate(points[niveau], 1):
                if dans(p["xy"]):
                    marque(p["xy"], str(k) if lettre == "D" else lettre + str(k), lettre)
            if niveau == "lieu":
                for k, v in enumerate(villages, 1):
                    if dans(v["xy"]):
                        marque(v["xy"], "V%d" % k, "V")
        nom = "%02d_%s%s.jpg" % (num, z["id"], "_%d" % (i + 1) if len(z["boites"]) > 1 else "")
        im.save(DOC / "cartes" / nom, quality=82, optimize=True)
        fichiers.append(nom)
    return fichiers


def page(z, ctx):
    n = z["numero"]
    villages = sorted((v for v in ctx["villages"] if ctx["g"].get(B.case(*v["xy"])) == n), key=lambda v: (("bourg", "hameau", "ferme").index(v["rang"]), v["nom"]))
    ici = [p for p in ctx["points"] if ctx["g"].get(B.case(*p["xy"])) == n]
    points = {k: sorted((p for p in ici if p["niveau"] == k), key=lambda p: p["nom"]) for k, _, _ in NIVEAUX}
    cartes = plan(z, n, villages, points, ctx["fond"]) if ctx["dessine"] else [f.name for f in sorted((DOC / "cartes").glob("%02d_*.jpg" % n))]
    terre, alt, milieux = mesures(z)
    total = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in z["boites"]) / 1e6
    A = ctx["ambiances"].get(n)
    t = ["# %d. %s" % (n, z["nom"]), "", "[Toutes les zones](README.md). Page engendrée par `python tools/zones_doc.py` : corriger les données, pas la page.", ""]
    for f in cartes:
        t += ["![Plan de la zone %s](cartes/%s)" % (z["nom"], f), ""]
    t += ["Carrés rouges : villages et fermes (V). Or : haut lieu (H). Orange : lieux (L). Bleu : découvertes, par leur numéro. Quadrillage : blocs de 500 m."
          + (" Cadre doré : partie détaillée et posée." if any(s["place"] for s in z["secteurs"]) else ""), ""]
    t += ["## Fiche", "", "| | |", "|---|---|"]
    for (a, b), (x0, y0, x1, y1) in zip(z["blocs"], z["boites"]):
        t.append("| Rectangle | blocs %s à %s, soit %s x %s km ; x de %d à %d, y de %d à %d (mètres de la carte) |" % (a, b, dit((x1 - x0) / 1000), dit((y1 - y0) / 1000), x0, x1, y0, y1))
    t += ["| Surface | %s km², dont %s de terre |" % (fr(total), fr(terre)), "| Altitude | de %d à %d m |" % alt,
          "| Milieux naturels (sur terre) | %s |" % ", ".join("%s %d %%" % (m, round(100 * p)) for m, p in milieux),
          "| Chemins | %s |" % (", ".join("%s %s km" % (k, fr(v)) for k, v in sorted(ctx["longueurs"].get(n, {}).items(), key=lambda q: -q[1]) if v >= 0.05) or "aucun"),
          "| Habitat | %s |" % (", ".join("%d %s%s" % (c, r, "x" if c > 1 and r == "hameau" else "s" if c > 1 else "") for r in ("bourg", "hameau", "ferme") if (c := sum(v["rang"] == r for v in villages))) or "aucun village"),
          "| Points d'intérêt | %d |" % len(ici), "| Contenu dans Unreal | %s |" % {"maquette": "relief et formes provisoires", "partiel": "une partie détaillée, le reste provisoire", "ville": "ville détaillée", "complet": "complet"}[z["contenu"]],
          "| Migration | %s |" % z["migration"], "| Fiche | `%s` |" % z["fichier"].relative_to(RACINE).as_posix(), ""]
    t += ["## Voisines", ""]
    bords = {}
    for (c, lig), k in ctx["g"].items():
        if k == n:
            for dc, dl in B.BORDS.values():
                v = ctx["g"].get((c + dc, lig + dl))
                if v and v != n:
                    bords[v] = bords.get(v, 0) + B.TAILLE / 1000
    dits = {q.get("vers_zone"): q for q in (A or {}).get("transitions", []) if isinstance(q, dict)}
    L = [{"zone": "[%s](%s.md)" % (ctx["noms"][v], ctx["pages"][v]), "limite commune": fr(km) + " km", "fondu_m": dits.get(v, {}).get("largeur_m"), "ce qui change": dits.get(v, {}).get("ce_qui_change")}
         for v, km in sorted(bords.items(), key=lambda q: -q[1])]
    t += table(L)
    loin = [q for v, q in dits.items() if v not in bords and v in ctx["noms"]]
    if loin:
        t += ["Transitions prévues avec des zones qui ne touchent pas ce rectangle : " + " ; ".join("%s (%s m), %s" % (ctx["noms"][q["vers_zone"]], q.get("largeur_m"), dit(q.get("ce_qui_change"))) for q in loin) + ".", ""]
    if z["secteurs"]:
        t += ["## Parties détaillées", ""]
        for s in z["secteurs"]:
            p, o = S.place(s), s.get("origine", {})
            t += ["### " + s["nom"], "", "- État : %s dans la grande carte" % ("posé" if p else "**pas encore posé**")]
            if p:
                x0, y0, x1, y1 = p["emprise"]
                cx, cy = np.mean(S.coins(p), axis=0)
                t += ["- Emprise : %s x %s m, cap %s°, centre à (%d, %d) sur la carte" % (dit(x1 - x0), dit(y1 - y0), dit(p["cap"]), cx, cy)]
            else:
                t += ["- Taille : %s x %s m" % tuple(map(dit, s["taille_m"]))]
            for k, nom in (("carte_essai", "Carte d'essai"), ("atelier", "Fabriqué par"), ("donnees", "Données"), ("importeur", "Importé par"), ("greffons", "Greffons"), ("doc", "Documentation")):
                if o.get(k):
                    t.append("- %s : %s" % (nom, ", ".join("`%s`" % q for q in ([o[k]] if isinstance(o[k], str) else o[k]))))
            t.append("")
    t += ["## Ambiance", ""]
    if A:
        t += ["- **Saison** : %s" % dit(A.get("saison")), "- **Plus beau moment** : %s" % dit(A.get("moment")), "- **Haut lieu** : %s" % dit(A.get("haut_lieu")),
              "- **Flore** : %s" % dit(A.get("flore")), "- **Faune** : %s" % dit(A.get("faune")), "- **État de la fiche** : %s" % dit(A.get("etat")), ""]
        for k, v in A.get("couches", {}).items():
            r = couche(v)
            if r:
                t += ["### " + TITRES.get(k, mot(k)), ""] + r
        for k in ("gens", "bati", "references"):
            if A.get(k):
                t += ["### " + {"gens": "Habitants et passants", "bati": "Bâti", "references": "Références"}[k], ""] + couche(A[k])
    else:
        t += ["À écrire.", ""]
    if villages:
        t += ["## Villages et fermes", ""] + table([{"n°": "V%d" % k, "nom": v["nom"], "rang": v["rang"], "bloc": B.nom_bloc(*B.case(*v["xy"])), "x, y": "%d, %d" % tuple(v["xy"]), "maisons": v.get("maisons"), "type": v.get("type"), "activité": v.get("activite")}
                                                for k, v in enumerate(villages, 1)])
        for k, v in enumerate(villages, 1):
            t += ["<details><summary>V%d %s</summary>" % (k, v["nom"]), ""]
            t += ["- **%s** : %s" % (mot(c), dit(x)) for c, x in v.items() if c not in ("nom", "rang", "zone", "xy", "milieu", "bati", "ordre") and dit(x)]
            t += ["", "</details>", ""]
    for niveau, titre, lettre in NIVEAUX:
        if points[niveau]:
            t += ["## " + titre, ""] + table([{"n°": (lettre if lettre != "D" else "") + str(k), "nom": p["nom"], "bloc": B.nom_bloc(*B.case(*p["xy"])), "x, y": "%d, %d" % tuple(p["xy"]), "rayon_m": p.get("rayon"), "contenu": p.get("contenu"),
                                               "vie": p.get("vie"), "état": p.get("etat")} for k, p in enumerate(points[niveau], 1)])
    BM = ctx["blocs"]
    L = [{"bloc": b, "genre": BM[b]["categorie"], "altitude_m": BM[b]["altitude"], "à pied": "%d %%" % round(100 * BM[b]["part_a_pied"]),
          "milieux": ", ".join("%s %d %%" % (m, round(100 * p)) for m, p in BM[b]["milieux"].items()), "eaux": ", ".join("%s %d %%" % (m, round(100 * p)) for m, p in BM[b]["eaux"].items())}
         for (c, lig), k in sorted(ctx["g"].items(), key=lambda q: (q[0][1], q[0][0])) if k == n and (b := B.nom_bloc(c, lig)) in BM]
    if L:
        t += ["## Blocs", "", "<details><summary>%d blocs construits (les autres sont en pleine mer)</summary>" % len(L), ""] + table(L) + ["</details>", ""]
    (DOC / (ctx["pages"][n] + ".md")).write_text("\n".join(t).rstrip() + "\n", encoding="utf-8", newline="\n")
    return {"n°": n, "zone": "[%s](%s.md)" % (z["nom"], ctx["pages"][n]), "blocs": " ".join("%s:%s" % tuple(b) for b in z["blocs"]), "km²": fr(total), "terre": fr(terre), "altitude_m": "%d à %d" % alt,
            "saison": (A or {}).get("saison"), "haut lieu": (A or {}).get("haut_lieu"), "villages": len(villages), "points": len(ici), "contenu": z["contenu"]}


def main(args):
    dessine = "--texte" not in args
    choix = {int(a) for a in args if a.isdigit()}
    (DOC / "cartes").mkdir(parents=True, exist_ok=True)
    Z = S.zones()
    g, err = S.pavage(Z)
    if err:
        sys.exit("\n".join(err))
    villages, points, ambiances = donnees()
    ctx = dict(g=g, villages=villages, points=points, ambiances=ambiances, longueurs=longueurs(g), noms={z["numero"]: z["nom"] for z in Z},
               pages={z["numero"]: "%02d_%s" % (z["numero"], z["id"]) for z in Z}, blocs=B.lire(RACINE / "out/carte/blocs_mesures.json"), dessine=dessine, fond=T.fond() if dessine else None)
    index = []
    for z in Z:
        ctx["dessine"] = dessine and (not choix or z["numero"] in choix)
        index.append(page(z, ctx))
    perdus = [p["id"] for p in points if g.get(B.case(*p["xy"])) is None] + [v["id"] for v in villages if g.get(B.case(*v["xy"])) is None]
    if perdus:
        sys.exit("hors de toute zone : " + ", ".join(perdus))
    if dessine and (not choix or "--ensemble" in args):
        T.main()                                                     # avant l'autre, qui ajoute la zone 19 aux noms
        T.rectangles()
        for source, nom in (("monde_rectangles.png", "ensemble.jpg"), ("monde_territoires.png", "milieux.jpg")):
            im = Image.open(T.SORTIE / source).convert("RGB")
            im.resize((2400, round(im.height * 2400 / im.width)), Image.LANCZOS).save(DOC / "cartes" / nom, quality=84, optimize=True)
    t = ["# Les zones de la grande carte", "", "Dix-neuf zones rectangulaires, faites de blocs entiers de 500 m, sans trou ni chevauchement. Une page par zone : plan, limites, voisines, ambiance, villages, lieux et blocs.",
         "Règles et structure : [STRUCTURE.md](../STRUCTURE.md). Carte et transitions : [CARTE.md](../CARTE.md). Tout est engendré par `python tools/zones_doc.py` : corriger les données, pas les pages.", "",
         "![Les dix-neuf zones de travail](cartes/ensemble.jpg)", ""] + table(index, ["n°", "zone", "blocs", "km²", "terre", "altitude_m", "saison", "haut lieu", "villages", "points", "contenu"])
    t += ["Total : %d villages et fermes, %d points d'intérêt. « Terre » en km². Contenu : « maquette » veut dire relief et formes provisoires." % (len(villages), len(points)), "",
          "## Repère", "", "- Mètres, x vers l'est, y vers le nord, z vers le haut ; origine dans le Grand lac.",
          "- Blocs : une lettre de colonne (ZU à ZZ, puis A à AO, d'ouest en est) et un numéro de ligne (1 au nord, 36 au sud). A1 a son coin nord-ouest en (-8500, 7500).",
          "- Trouver la zone d'un point : `python tools/structure.py ou 902 -3100`.",
          "- Vers Unreal : le repère est celui du Vieux Carré ; passage dans `tools/structure.py` (`ville_vers_carte`), puis X = 100 u, Y = -100 v, en centimètres.", "",
          "## Paysages naturels", "", "Les rectangles disent qui s'occupe de quoi. En jeu, le paysage suit les milieux naturels, avec des fondus de 500 à 800 m :", "", "![Étendue des milieux naturels](cartes/milieux.jpg)", ""]
    (DOC / "README.md").write_text("\n".join(t).rstrip() + "\n", encoding="utf-8", newline="\n")
    print("docs/zones : %d pages, %d plans, %d points, %d villages" % (len(Z) + 1, len(list((DOC / "cartes").glob("*.jpg"))), len(points), len(villages)))


if __name__ == "__main__":
    main(sys.argv[1:])
