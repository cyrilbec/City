"""Découpe la grande carte en blocs de 500 m et tient leur spécification (voir docs/CARTE_FORMAT.md).

python tools/carte_blocs.py              # mesures de tous les blocs, fichiers manquants, plan quadrillé, vérifications
python tools/carte_blocs.py --fiche V21  # la fiche lisible d'un bloc

Lit out/carte/monde.json et monde.npz (refaits par tools/carte_monde.py).
out/carte/blocs_mesures.json est recalculé à chaque fois ; tout data/carte/ est écrit à la main
et n'est jamais remplacé (les fichiers manquants sont créés).
"""
import argparse
import ast
import json
import math
import sys
import unicodedata
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "out" / "carte"
DONNEES = RACINE / "data" / "carte"

TAILLE = 500                      # côté d'un bloc, en mètres
X0, Y0 = -8500, -7000             # coin sud-ouest de la grille d'origine (les noms des blocs en dépendent)
COLS, LIGS = 34, 29
# La grille déborde vers les îles du large sans renommer les blocs d'origine : colonnes ZU..ZZ à l'ouest,
# AI..AO à l'est, lignes 30 à 36 au sud.
COL_MIN, COL_MAX, LIG_MAX = -6, 41, 36
BORDS = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "O": (-1, 0)}   # colonne, ligne (ligne 1 au nord)

SAISONS = {1: "hiver", 2: "fin d'automne", 3: "été", 4: "automne", 5: "été", 6: "été", 7: "été", 8: "été",
           9: "printemps", 10: "été", 11: "été", 12: "été", 13: "printemps", 14: "été", 15: "été"}
# milieu dominant de monde.npz -> zone ; None : campagne de liaison, sans zone propre
MILIEUX = ["campagne", "alpin", "fjords", "geants", "monts", "gorges", "rouges", "lac", "pins", "prairies",
           "bayou", "delta", "plage", "champs", "ville", "sec", "mouille",
           "industrie", "faubourgs", "iles"]
ZONE_DE = {"alpin": 1, "fjords": 2, "geants": 3, "monts": 4, "gorges": 5, "rouges": 6, "lac": 7, "pins": 8,
           "prairies": 9, "bayou": 10, "delta": 11, "plage": 15, "champs": 12, "ville": 14, "sec": 6, "mouille": 6,
           "industrie": 16, "faubourgs": 17, "iles": 18}
EAUX = {1: "mer", 2: "fleuve", 3: "lac", 4: "rivière", 5: "bayou", 6: "gelé"}
ETATS = ["ébauche", "précisé", "validé", "construit"]
NIVEAUX = ["haut_lieu", "lieu", "decouverte"]
CLES_BLOC = {"id", "nom", "etat", "description", "vue", "sons", "accents", "chemins", "vues", "controle"}
CLES_ACCENT = {"nom", "xy", "ligne", "rayon", "fondu", "ce_qui_change"}
CLES_POI = {"id", "nom", "niveau", "zone", "xy", "rayon", "contenu", "vie", "etat"}
FONDU_MIN = 30                    # un accent ne commence jamais net
IMAGES_MIN = 55                   # images par seconde
# ce qu'un profil de zone doit préciser avant que l'un de ses blocs soit validé (« aucun » si sans objet)
COUCHES = ["sol", "arbres", "arbustes", "herbes", "litiere_bois_mort", "rochers", "eau", "vent", "meteo", "sons",
           "comportements_faune", "chemins"]
PART_CHEMINS = 0.80                              # part praticable d'une zone à portée d'un chemin (250 m, 500 m sauvage)


def nom_col(c):
    if c < 0:
        return "Z" + chr(65 + 26 + c)
    return (chr(64 + c // 26) if c >= 26 else "") + chr(65 + c % 26)


def nom_bloc(c, lig):
    return "%s%d" % (nom_col(c), lig)


def case(x, y):
    """Colonne et ligne du bloc qui contient un point (ligne 1 au nord)."""
    return int((x - X0) // TAILLE), LIGS - int((y - Y0) // TAILLE)


def boite(c, lig):
    x, y = X0 + c * TAILLE, Y0 + (LIGS - lig) * TAILLE
    return x, y, x + TAILLE, y + TAILLE


def slug(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return "_".join(t.split())


def ecrire(chemin, donnees):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def lire(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


def fiches_zones():
    """La liste ZONES de tools/carte_zones.py, sans lancer son dessin."""
    arbre = ast.parse((RACINE / "tools" / "carte_zones.py").read_text(encoding="utf-8"))
    for n in arbre.body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ZONES":
            return ast.literal_eval(n.value)
    sys.exit("ZONES introuvable dans tools/carte_zones.py")


def ajoutees():
    """Zones ajoutées après la carte v5 : un contour et un fondu, jamais une liste de blocs."""
    f = DONNEES / "zones_ajoutees.json"
    return lire(f) if f.exists() else []


def large():
    """La zone des îles du large (data/carte/iles_large.json) : sans contour, c'est le milieu « iles » qui la trace."""
    f = DONNEES / "iles_large.json"
    return [lire(f)["zone"]] if f.exists() else []


def poids_contour(points, contour, fondu):
    """1 dans le contour, puis décroît jusqu'à 0 sur « fondu » mètres."""
    p = np.asarray(points, float)
    c = np.asarray(contour, float)
    dedans = np.zeros(len(p), bool)
    d = np.full(len(p), np.inf)
    for a, b in zip(c, np.roll(c, -1, axis=0)):
        ab = b - a
        t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
        d = np.minimum(d, np.linalg.norm(p - a - t[:, None] * ab, axis=1))
        croise = (a[1] > p[:, 1]) != (b[1] > p[:, 1])
        xi = a[0] + (p[:, 1] - a[1]) * ab[0] / (ab[1] if ab[1] else 1e-9)
        dedans ^= croise & (p[:, 0] < xi)
    w = np.where(dedans, 1.0, np.clip(1 - d / fondu, 0, 1))
    return w * w * (3 - 2 * w)


def profils(monde):
    """Un profil par zone : ce qui s'étend sur de grandes surfaces (jamais écrit bloc par bloc)."""
    noms = {z["num"]: z["nom"] for z in monde["zones"]}
    fiches = [(num, noms[num], SAISONS[num], z[1], z[2], z[3], z[4]) for num, z in enumerate(fiches_zones(), 1)]
    fiches += [(z["num"], z["nom"], z["saison"], z["haut_lieu"], z["flore"], z["faune"], z["moment"]) for z in ajoutees() + large()]
    for num, nom, saison, lieu, flore, faune, moment in fiches:
        f = DONNEES / "profils" / ("%02d_%s.json" % (num, slug(nom)))
        if not f.exists():
            ecrire(f, {"zone": num, "nom": nom, "etat": "ébauche", "saison": saison, "haut_lieu": lieu,
                       "flore": [s.strip() for s in flore.split(",")], "faune": [s.strip() for s in faune.split(",")],
                       "moment": moment, "couches": {k: "" for k in COUCHES}, "references": []})


def catalogue(monde):
    f = DONNEES / "points_interet.json"
    if not f.exists():
        ecrire(f, [{"id": cle, "nom": v["nom"], "niveau": "haut_lieu" if v.get("haut") else "lieu",
                    "zone": v.get("zone"), "xy": [round(a) for a in v["xy"]], "rayon": 60, "contenu": "", "vie": "",
                    "etat": "ébauche"} for cle, v in monde["lieux"].items()])
    return lire(f)


def traversees(lignes):
    """Points où des tracés franchissent les limites des blocs : {bloc: {bord: [...]}}.

    Le même point sert aux deux blocs voisins : le raccord est exact par construction."""
    res = {}
    for genre, nom, pts in lignes:
        p = np.asarray(pts, float)[:, :2]
        for a, b in zip(p[:-1], p[1:]):
            ca, cb = case(*a), case(*b)
            if ca == cb:
                continue
            for axe, origine in ((0, X0), (1, Y0)):
                ka, kb = int((a[axe] - origine) // TAILLE), int((b[axe] - origine) // TAILLE)
                for k in range(min(ka, kb) + 1, max(ka, kb) + 1):
                    ligne = origine + k * TAILLE
                    q = a + (b - a) * (ligne - a[axe]) / (b[axe] - a[axe])
                    q[axe] = ligne
                    pas = np.zeros(2)
                    pas[axe] = 0.5
                    avant, apres = case(*(q - pas)), case(*(q + pas))
                    bords = ("E", "O") if axe == 0 else ("N", "S")
                    for bloc, bord in ((avant, bords[0]), (apres, bords[1])):
                        r = {"genre": genre, "nom": nom, "xy": [round(float(q[0]), 1), round(float(q[1]), 1)]}
                        liste = res.setdefault(nom_bloc(*bloc), {}).setdefault(bord, [])
                        if r not in liste:
                            liste.append(r)
    return res


def mesurer(monde, grille, pois):
    h, eau, genre, milieu = (grille[k] for k in ("h", "eau", "genre", "milieu"))
    pas, (bx0, by0) = monde["pas"], monde["boite"][:2]
    gy, gx = np.gradient(h, pas)
    pente = np.hypot(gx, gy)
    sec = np.isnan(eau)
    a_pied = sec & (h < 900) & (pente < 1.0)
    bati = grille["bati"]
    types = {v: k for k, v in monde["bati_types"].items()}
    lignes = [("route", "route", p) for p in monde["routes"]] + [("rail", "voie ferrée", p) for p in monde["rail"]]
    lignes += [("sentier", "sentier", p) for p in monde["sentiers"]]
    lignes += [("chemin", {"chemin": "chemin de terre"}.get(c["rang"], c["rang"]), c["pts"]) for c in monde.get("reseau", [])]
    lignes += [("chemin", "rue de village", p) for p in monde.get("rues_villages", [])]
    lignes += [("eau", r["nom"], r["pts"]) for r in monde["rivieres"]]
    raccords = traversees(lignes)
    presents = {}
    for genre_l, nom, pts in lignes:
        for x, y in np.asarray(pts, float)[:, :2]:
            presents.setdefault(case(x, y), set()).add((genre_l, nom))
    noms_zones = noms_des_zones(monde)
    saisons = {**SAISONS, **{z["num"]: z["saison"] for z in ajoutees() + large()}}
    gd = np.asarray(monde["ville"]["gd"], float)

    blocs = {}
    for lig in range(1, LIG_MAX + 1):
        for c in range(COL_MIN, COL_MAX):
            x0, y0, x1, y1 = boite(c, lig)
            j0, j1 = max(int(np.ceil((x0 - bx0) / pas)), 0), min(int(np.ceil((x1 - bx0) / pas)), h.shape[1])
            i0, i1 = max(int(np.ceil((y0 - by0) / pas)), 0), min(int(np.ceil((y1 - by0) / pas)), h.shape[0])
            if j0 >= j1 or i0 >= i1:
                continue
            f = np.s_[i0:i1, j0:j1]
            part_sec = float(sec[f].mean())
            pied = float(a_pied[f].mean())
            eaux = {n: round(float(((genre[f] == k) & ~sec[f]).mean()), 2) for k, n in EAUX.items()}
            eaux = {n: v for n, v in eaux.items() if v >= 0.01}
            interieure = sum(v for n, v in eaux.items() if n != "mer")
            if pied >= 0.05 or interieure >= 0.2:
                categorie = "jouable"
            elif part_sec >= 0.05:
                categorie = "décor"
            else:
                continue                                    # pleine mer : rien à spécifier
            ident = nom_bloc(c, lig)
            compte = np.bincount(milieu[f][sec[f]], minlength=len(MILIEUX)) if part_sec else np.zeros(len(MILIEUX))
            total = max(compte.sum(), 1)
            milieux = {MILIEUX[k]: round(float(n / total), 2) for k, n in enumerate(compte) if n / total >= 0.05}
            zones = {}
            centre = np.array(((x0 + x1) / 2, (y0 + y1) / 2))
            for m, v in milieux.items():
                z = ZONE_DE.get(m)
                if z == 14 and np.hypot(*(gd - centre).T).min() < 600:
                    z = 13
                if z:
                    zones[z] = round(zones.get(z, 0) + v, 2)
            if part_sec:
                pts = [(x0 + (u + 0.5) * TAILLE / 12, y0 + (v + 0.5) * TAILLE / 12) for u in range(12) for v in range(12)]
                for za in ajoutees():
                    part = float(poids_contour(pts, za["contour"], za["fondu"]).mean())
                    if part >= 0.05:
                        zones = {k: round(v * (1 - part), 2) for k, v in zones.items()}
                        zones[za["num"]] = round(part, 2)
            zones = {k: v for k, v in sorted(zones.items(), key=lambda kv: -kv[1]) if v >= 0.01}
            bx = bati[(bati[:, 1] >= x0) & (bati[:, 1] < x1) & (bati[:, 2] >= y0) & (bati[:, 2] < y1)]
            constructions = {types[int(k)]: int(n) for k, n in zip(*np.unique(bx[:, 0], return_counts=True))}
            sur_place = lambda p: x0 <= p[0] < x1 and y0 <= p[1] < y1
            blocs[ident] = {
                "id": ident, "boite": [x0, y0, x1, y1], "categorie": categorie,
                "altitude": [round(float(h[f].min())), round(float(h[f].max()))],
                "part_a_pied": round(pied, 2), "part_pente_forte": round(float((sec[f] & (pente[f] >= 1.0)).mean()), 2),
                "eaux": eaux, "milieux": milieux, "zones": {str(k): v for k, v in zones.items()},
                "saisons": sorted({saisons[z] for z, v in zones.items() if v >= 0.15}),
                "points_interet": [p["id"] for p in pois if sur_place(p["xy"])],
                "sommets": [s["nom"] for s in monde["sommets"] if sur_place(s["xy"])],
                "transitions": [t["nom"] for t in monde["transitions"] if sur_place(t["xy"])],
                "traces": sorted({"%s|%s" % t for t in presents.get((c, lig), ())}),
                "constructions": constructions,
                "decouvertes_visees": round(pied * TAILLE * TAILLE / 160000, 1),
                "raccords": raccords.get(ident, {}),
                "voisins": {b: nom_bloc(c + dc, lig + dl) for b, (dc, dl) in BORDS.items()
                            if COL_MIN <= c + dc < COL_MAX and 1 <= lig + dl <= LIG_MAX},
            }
    for b in blocs.values():
        b["resume"] = resume(b, noms_zones)
    return blocs


def noms_des_zones(monde):
    return {z["num"]: z["nom"] for z in monde["zones"] + ajoutees()}


def resume(b, noms):
    """Une phrase tirée des mesures, pour les blocs que personne n'a encore décrits."""
    zones = [noms[int(z)] for z, v in b["zones"].items() if v >= 0.15]
    morceaux = [" et ".join(zones[:2]) if zones else "campagne de liaison"]
    bas, haut = b["altitude"]
    dz = haut - max(bas, 0)
    morceaux.append("plat" if dz < 15 else "vallonné" if dz < 80 else "accidenté" if dz < 250 else "très escarpé")
    morceaux.append("de %d à %d m" % (bas, haut))
    for n, v in b["eaux"].items():
        if v >= 0.08:
            morceaux.append("%s %d %%" % (n, round(v * 100)))
    traces = sorted({t.split("|")[1] for t in b["traces"]})
    if traces:
        morceaux.append("traversé par : " + ", ".join(traces))
    n = sum(b["constructions"].values())
    if n:
        morceaux.append("%d constructions" % n)
    return ", ".join(morceaux) + "."


def saisons_opposees(blocs):
    """Règle 2 des saisons : jamais d'automne contre le printemps (même bloc ou bloc voisin)."""
    defauts = []
    for ident, b in blocs.items():
        for bord in ("N", "S", "E", "O", None):
            autre = blocs.get(b["voisins"].get(bord)) if bord else b
            if autre and "printemps" in b["saisons"] and {"automne", "fin d'automne"} & set(autre["saisons"]):
                defauts.append((ident, autre["id"]))
    return defauts


def verifier(blocs, pois):
    """Contrôle les fichiers écrits à la main ; renvoie la liste des défauts."""
    err = []
    ids = set()
    for p in pois:
        ou = "point d'intérêt %s" % p.get("id")
        err += ["%s : clé inconnue « %s »" % (ou, k) for k in set(p) - CLES_POI]
        if p.get("id") in ids:
            err.append("%s : identifiant en double" % ou)
        ids.add(p.get("id"))
        if p.get("niveau") not in NIVEAUX:
            err.append("%s : niveau inconnu" % ou)
        if nom_bloc(*case(*p["xy"])) not in blocs:
            err.append("%s : hors de tout bloc spécifié" % ou)
    prof = {d["zone"]: d for d in map(lire, sorted((DONNEES / "profils").glob("*.json")))}
    for f in sorted((DONNEES / "blocs").glob("*.json")):
        d = lire(f)
        ou = "bloc %s" % f.stem
        err += ["%s : clé « %s » interdite ou inconnue (sol, plantes, météo et saison vont dans le profil de zone)" % (ou, k)
                for k in set(d) - CLES_BLOC]
        if d.get("id") != f.stem or f.stem not in blocs:
            err.append("%s : identifiant sans bloc correspondant" % ou)
        if d.get("etat") not in ETATS:
            err.append("%s : état inconnu" % ou)
        if d.get("etat") in ("validé", "construit") and f.stem in blocs:
            for z, v in blocs[f.stem]["zones"].items():
                vides = [k for k in COUCHES if not prof[int(z)]["couches"].get(k)]
                if v >= 0.15 and vides:
                    err.append("%s : « %s » alors que le profil de la zone %s est incomplet (%s)" % (
                        ou, d["etat"], z, ", ".join(vides)))
        if d.get("etat") == "construit":
            c = d.get("controle", {})
            if not d.get("vues") or not c.get("captures") or c.get("images_par_seconde", 0) < IMAGES_MIN:
                err.append("%s : « construit » sans points de vue, captures et au moins %d images/s" % (ou, IMAGES_MIN))
        for a in d.get("accents", []):
            err += ["%s : accent, clé inconnue « %s »" % (ou, k) for k in set(a) - CLES_ACCENT]
            if a.get("fondu", 0) < FONDU_MIN:
                err.append("%s : accent « %s » sans fondu d'au moins %d m" % (ou, a.get("nom"), FONDU_MIN))
            if ("xy" in a) == ("ligne" in a):
                err.append("%s : accent « %s » doit avoir « xy » ou « ligne », un seul des deux" % (ou, a.get("nom")))
    return err


def verifier_chemins(monde, grille):
    """Part de chaque zone hors des villes à portée d'un chemin ; renvoie les défauts."""
    import carte_sentiers
    if "reseau" not in monde:
        return ["monde.json sans réseau de chemins : relancer tools/carte_monde.py"]
    res = carte_sentiers.couverture(monde, grille, ZONE_DE)
    print("zones à portée d'un chemin : " + ", ".join(
        "%s %d %%" % (z or "campagne", round(part * 100)) for z, (part, _) in sorted(res.items())))
    total = sum(math.dist(a[:2], b[:2]) for c in monde["routes"] + monde["sentiers"] + [r["pts"] for r in monde["reseau"]]
                for a, b in zip(c, c[1:]))
    print("chemins hors rues : %.0f km" % (total / 1000))
    return ["zone %s : %d %% seulement à portée d'un chemin" % (z or "campagne", round(part * 100))
            for z, (part, aire) in sorted(res.items()) if aire >= 0.2 and part < PART_CHEMINS]


def plan(monde, grille, blocs):
    h, eau, sol = grille["h"][::-1], grille["eau"][::-1], grille["sol"][::-1].astype(float)   # nord en haut
    pas, (bx0, by0) = monde["pas"], monde["boite"][:2]
    gy, gx = np.gradient(h, pas)
    ombre = np.clip(1.0 + (gx - gy) * -0.5, 0.55, 1.35)[..., None]
    img = np.clip(sol * ombre, 0, 255)
    img[~np.isnan(eau)] = (52, 92, 122)
    ech = 0.25                                                   # pixels par mètre
    fond = Image.fromarray(img.astype(np.uint8)).resize(
        (int(h.shape[1] * pas * ech), int(h.shape[0] * pas * ech)), Image.BILINEAR)
    ouest, nord = X0 + COL_MIN * TAILLE, Y0 + LIGS * TAILLE      # bords de la grille agrandie
    toile = Image.new("RGB", (int((COL_MAX - COL_MIN) * TAILLE * ech), int(LIG_MAX * TAILLE * ech)), (38, 68, 96))
    haut = by0 + (h.shape[0] - 1) * pas
    toile.paste(fond, (int((bx0 - ouest) * ech), int((nord - haut) * ech)))
    d = ImageDraw.Draw(toile, "RGBA")
    police = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
    cote = TAILLE * ech
    for ident, b in blocs.items():
        x0, y0 = b["boite"][0], b["boite"][1]
        px, py = (x0 - ouest) * ech, (nord - y0 - TAILLE) * ech
        jouable = b["categorie"] == "jouable"
        d.rectangle((px, py, px + cote, py + cote), outline=(255, 255, 255, 190 if jouable else 70), width=1)
        if jouable:
            d.text((px + 6, py + 3), ident, font=police, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
        if (DONNEES / "blocs" / (ident + ".json")).exists():
            d.rectangle((px + 2, py + 2, px + cote - 2, py + cote - 2), outline=(255, 208, 60, 255), width=4)
    coul = {16: (255, 120, 60), 17: (255, 214, 70)}
    en_px = lambda q: ((q[0] - ouest) * ech, (nord - q[1]) * ech)
    for za in ajoutees():
        pts = [en_px(q) for q in za["contour"]]
        c = coul.get(za["num"], (255, 90, 200))
        d.polygon(pts, fill=c + (70,), outline=c + (255,), width=4)
        milieu_x, milieu_y = np.mean(pts, axis=0)
        d.text((milieu_x, milieu_y), za["nom"].upper(), font=police, fill=(255, 255, 255), anchor="mm",
               stroke_width=3, stroke_fill=(0, 0, 0))
    toile.save(SORTIE / "grille_blocs.png")


def fiche(ident, monde, blocs, pois):
    b = blocs.get(ident)
    if not b:
        sys.exit("bloc inconnu ou en pleine mer : %s" % ident)
    noms = noms_des_zones(monde)
    f = DONNEES / "blocs" / (ident + ".json")
    d = lire(f) if f.exists() else {}
    t = ["# Bloc %s%s" % (ident, " : " + d["nom"] if d.get("nom") else ""), "",
         "État : %s. %s, de x %d à %d et de y %d à %d (mètres)." % (
             d.get("etat", "non décrit"), b["categorie"].capitalize(), b["boite"][0], b["boite"][2], b["boite"][1], b["boite"][3]),
         "", d.get("description") or b["resume"], "", "## Mesuré sur la carte", "",
         "- Zones : " + (", ".join("%s %d %%" % (noms[int(z)], round(v * 100)) for z, v in b["zones"].items()) or "campagne"),
         "- Saisons : " + (", ".join(b["saisons"]) or "été"),
         "- Altitude : %d à %d m ; à pied %d %% ; parois %d %%" % (
             b["altitude"][0], b["altitude"][1], round(b["part_a_pied"] * 100), round(b["part_pente_forte"] * 100))]
    for n, v in b["eaux"].items():
        t.append("- Eau (%s) : %d %%" % (n, round(v * 100)))
    if b["constructions"]:
        t.append("- Constructions : " + ", ".join("%d %s" % (v, k) for k, v in b["constructions"].items()))
    t += ["", "## Raccords avec les voisins", ""]
    for bord, nom in (("N", "nord"), ("E", "est"), ("S", "sud"), ("O", "ouest")):
        r = ", ".join("%s (%d, %d)" % (x["nom"], x["xy"][0], x["xy"][1]) for x in b["raccords"].get(bord, []))
        t.append("- %s, bloc %s : %s" % (nom.capitalize(), b["voisins"].get(bord, "aucun"), r or "terrain seul"))
    if d.get("vue") or d.get("sons"):
        t += ["", "## Ambiance", ""] + ["- %s : %s" % (n, d[k]) for n, k in (("Vue", "vue"), ("Sons", "sons")) if d.get(k)]
    if d.get("accents"):
        suite = lambda pts: " → ".join("(%d, %d)" % tuple(p) for p in pts)
        t += ["", "## Accents locaux", ""] + [
            "- **%s** %s, rayon %d m, fondu %d m : %s" % (
                a["nom"], "le long de " + suite(a["ligne"]) if "ligne" in a else suite([a["xy"]]),
                a["rayon"], a["fondu"], a["ce_qui_change"]) for a in d["accents"]]
    if d.get("vues"):
        t += ["", "## Vues", ""] + ["- De (%d, %d) vers (%d, %d) : %s" % (*v["depuis"], *v["vers"], v["ce_qu_on_voit"]) for v in d["vues"]]
    if d.get("chemins"):
        t += ["", "## Chemins", ""] + ["- %s : %s" % (c["nom"], " → ".join("(%d, %d)" % tuple(p) for p in c["points"]))
                                       for c in d["chemins"]]
    ici = [p for p in pois if p["id"] in b["points_interet"]]
    t += ["", "## Points d'intérêt (%d ; découvertes visées : %s)" % (len(ici), b["decouvertes_visees"]), ""]
    t += ["- **%s** [%s] (%d, %d) : %s %s" % (p["nom"], p["niveau"].replace("_", " "), p["xy"][0], p["xy"][1],
                                              p["contenu"] or "à décrire", p["vie"]) for p in ici] or ["- aucun"]
    return "\n".join(t) + "\n"


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--fiche", help="affiche la fiche d'un bloc (ex. V21)")
    args = a.parse_args()
    monde = lire(SORTIE / "monde.json")
    grille = np.load(SORTIE / "monde.npz")
    profils(monde)
    pois = catalogue(monde)
    blocs = mesurer(monde, grille, pois)
    if args.fiche:
        sys.stdout.reconfigure(encoding="utf-8")
        print(fiche(args.fiche.upper(), monde, blocs, pois))
        return
    (SORTIE / "blocs_mesures.json").write_text(
        "{\n" + ",\n".join(json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False) for k, v in blocs.items()) + "\n}\n",
        encoding="utf-8")
    plan(monde, grille, blocs)
    jouables = [b for b in blocs.values() if b["categorie"] == "jouable"]
    print("blocs : %d jouables, %d de décor" % (len(jouables), len(blocs) - len(jouables)))
    print("à pied : %.1f km2" % (sum(b["part_a_pied"] for b in blocs.values()) * TAILLE ** 2 / 1e6))
    print("découvertes visées : %d" % sum(b["decouvertes_visees"] for b in jouables))
    print("blocs de transition (deux zones ou plus) : %d" % sum(
        sum(v >= 0.15 for v in b["zones"].values()) >= 2 for b in jouables))
    print("points d'intérêt au catalogue : %d" % len(pois))
    opp = saisons_opposees(blocs)
    print("automne contre printemps : %d" % len(opp), opp[:10])
    err = verifier(blocs, pois) + verifier_chemins(monde, grille)
    print("défauts des fichiers : %d" % len(err))
    for e in err:
        print("  -", e)
    sys.exit(1 if err or opp else 0)


if __name__ == "__main__":
    main()
