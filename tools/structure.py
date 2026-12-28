"""Structure cible du projet (monde/) : lecture des zones rectangulaires et contrôle des fiches. Voir docs/STRUCTURE.md.

    python tools/structure.py                contrôle tout ; code 1 s'il y a une erreur
    python tools/structure.py zones          tableau des zones : rectangle, surface, contenu, état
    python tools/structure.py ou 902 1242    zone, bloc et voisines d'un point de la carte (mètres)
    python tools/structure.py secteurs-unreal
                                             recopie les fiches des secteurs et le catalogue des maillages dans Data/ (secteurs/, catalogue.json)
    python tools/structure.py zones-unreal [--sortie f.json]
                                             engendre unreal/VieuxCarre/Data/zones.json depuis les fiches (au moment de l'import)

Lecture seule, sauf « zones-unreal » et « secteurs-unreal ».
Un rectangle est fait de blocs entiers de 500 m (tools/carte_blocs.py) : chaque bloc du monde a une zone et une seule.
"""
import json
import math
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs as B  # noqa: E402
from commun import catalogue, donnees, secteur  # noqa: E402

MONDE = RACINE / "monde"
ZONES_UNREAL = RACINE / "unreal/VieuxCarre/Data/zones.json"        # engendré : lu par le jeu (VCZones.h) et unreal/scripts/socle.py
NOTE_UNREAL = ("ENGENDRÉ par « python tools/structure.py zones-unreal » depuis les fiches monde/zones/*/zone.json : ne pas corriger ici. "
               "Zones faites à part et posées dans la grande carte (docs/CARTE.md, lot C2). u, v, z : place de l'origine du plan de la zone, "
               "en mètres dans le repère de la ville ; cap : degrés, sens direct vu de dessus ; emprise : x0, y0, x1, y1 dans le plan de la zone ; "
               "fondu : largeur où le terrain de la carte rejoint celui de la zone ; rayon : distance à laquelle le contenu est posé ; "
               "raccords : points du plan d'où partent les chemins vers le réseau de la carte ; sol : grille des hauteurs de la zone ; "
               "maillages : ceux de sa carte à poser dans L_Monde.")


def lire(f):
    return json.loads((RACINE / f).read_text(encoding="utf-8"))


def colonne(nom):
    """Inverse de carte_blocs.nom_col : A = 0, AA = 26, ZZ = -1."""
    for c in range(B.COL_MIN, B.COL_MAX):
        if B.nom_col(c) == nom:
            return c
    raise ValueError("colonne inconnue : " + nom)


def bloc(nom):
    c, lig = re.fullmatch(r"([A-Z]+)(\d+)", nom).groups()
    return colonne(c), int(lig)


def zones():
    """Les fiches, avec « rects » (colonne, ligne, colonne, ligne) et « boites » (x0, y0, x1, y1 en mètres)."""
    res = []
    for f in sorted((MONDE / "zones").glob("*/zone.json")):
        z = json.loads(f.read_text(encoding="utf-8"))
        z["fichier"] = f
        z["rects"] = [(*bloc(a), *bloc(b)) for a, b in z["blocs"]]
        z["boites"] = []
        for c0, l0, c1, l1 in z["rects"]:
            x0, _, _, y1 = B.boite(c0, l0)
            _, y0, x1, _ = B.boite(c1, l1)
            z["boites"].append((x0, y0, x1, y1))
        res.append(z)
    return res


def pavage(Z):
    """{(colonne, ligne): numéro} et les erreurs : bloc sans zone, bloc à deux zones, rectangle à l'envers."""
    g, err = {}, []
    for z in Z:
        for c0, l0, c1, l1 in z["rects"]:
            if c0 > c1 or l0 > l1:
                err.append("%s : rectangle à l'envers" % z["nom"])
            for c in range(c0, c1 + 1):
                for lig in range(l0, l1 + 1):
                    if (c, lig) in g:
                        err.append("bloc %s dans deux zones : %d et %d" % (B.nom_bloc(c, lig), g[c, lig], z["numero"]))
                    g[c, lig] = z["numero"]
    vides = [B.nom_bloc(c, lig) for c in range(B.COL_MIN, B.COL_MAX) for lig in range(1, B.LIG_MAX + 1) if (c, lig) not in g]
    if vides:
        err.append("%d blocs sans zone : %s" % (len(vides), " ".join(vides[:12])))
    return g, err


def place(s):
    """Place d'un secteur : dict u, v, z, cap, emprise (et le reste de la fiche) ; None si elle n'est pas choisie. La ville renvoie
    à ses réglages (« fichier#clé ») : son repère est celui d'Unreal."""
    p = s["place"]
    if not isinstance(p, str):
        return p
    f, cle = p.split("#")
    d = lire(f)[cle]
    return {"u": 0.0, "v": 0.0, "z": d["altitude_sol_m"], "cap": 0.0, "emprise": d["emprise_terre"]}


def texte_zones_unreal():
    """Le contenu de Data/zones.json, tiré des fiches."""
    corps = ",\n".join('  %s: {\n%s\n  }' % (json.dumps(nom), ",\n".join(
        "   %s: %s" % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in p.items())) for nom, p in donnees.places().items())
    return '{\n "note": %s,\n "zones": {\n%s\n }\n}\n' % (json.dumps(NOTE_UNREAL, ensure_ascii=False), corps)


def retard_unreal():
    """Ce qui diffère entre le fichier lu par le jeu et les fiches : liste de phrases, vide s'il est à jour."""
    ancien = json.loads(ZONES_UNREAL.read_text(encoding="utf-8"))["zones"] if ZONES_UNREAL.is_file() else {}
    neuf = donnees.places()
    res = []
    for nom in sorted(set(ancien) | set(neuf)):
        a, b = ancien.get(nom), neuf.get(nom)
        if a != b:
            res.append("%s (%s)" % (nom, "absent du fichier" if a is None else "absent des fiches" if b is None else
                                    ", ".join(sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)))))
    return res


def ville_vers_carte(u, w):
    """Repère de la ville (et d'Unreal, au signe de y près) -> carte."""
    cfg = donnees.socle()["vieux_carre"]
    cx, cy, ang = lire("out/carte/monde.json")["ville"]["cathedrale"]
    t = ang - cfg["cap_cathedrale_ville_rad"]
    du, dw = u - cfg["cathedrale_ville"][0], w - cfg["cathedrale_ville"][1]
    return cx + math.cos(t) * du - math.sin(t) * dw, cy + math.sin(t) * du + math.cos(t) * dw


def coins(p):
    """Emprise d'un secteur posé, en mètres de la carte."""
    x0, y0, x1, y1 = p["emprise"]
    c, s = math.cos(math.radians(p["cap"])), math.sin(math.radians(p["cap"]))
    return [ville_vers_carte(p["u"] + a * c - b * s, p["v"] + a * s + b * c) for a, b in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def depasse(boite, pts):
    x0, y0, x1, y1 = boite
    return max(max(x0 - x, x - x1, y0 - y, y - y1, 0.0) for x, y in pts)


def schema(nom, donnees, ou):
    try:
        import jsonschema
    except ImportError:
        return []
    v = jsonschema.Draft7Validator(json.loads((MONDE / "formats" / nom).read_text(encoding="utf-8")))
    return ["%s : %s (%s)" % (ou, e.message[:160], "/".join(map(str, e.path)) or "racine") for e in v.iter_errors(donnees)]


def controle_zones(Z):
    err, note = [], []
    for z in Z:
        ou = z["fichier"].parent.name
        err += schema("zone.schema.json", json.loads(z["fichier"].read_text(encoding="utf-8")), ou)
        if ou != "%02d_%s" % (z["numero"], z["id"]):
            err.append("%s : le dossier ne correspond pas au numéro et à l'identifiant" % ou)
        fiche = z["fichier"].parent / "ambiance.json"
        if z["ambiance"] is None:
            note.append("%s : ambiance à écrire" % ou)
            if fiche.is_file():
                err.append("%s : ambiance.json présent, mais « ambiance » vaut null" % ou)
        elif not (RACINE / z["ambiance"]).is_file():
            err.append("%s : ambiance absente, %s" % (ou, z["ambiance"]))
        elif (RACINE / z["ambiance"]) != fiche:
            err.append("%s : l'ambiance n'est pas rangée dans le dossier de la zone" % ou)
        elif lire(z["ambiance"])["zone"] != z["numero"]:
            err.append("%s : l'ambiance est celle d'une autre zone" % ou)
    numeros = [z["numero"] for z in Z]
    err += ["numéro de zone en double : %d" % n for n in set(numeros) if numeros.count(n) > 1]
    g, e = pavage(Z)
    err += e
    noms = {z["numero"]: z["nom"] for z in Z}
    ailleurs = 0
    for p in donnees.points_interet():
        ici = g.get(B.case(*p["xy"]))
        if p.get("zone") and ici != p["zone"]:
            ailleurs += 1
            if p["niveau"] == "haut_lieu":
                err.append("haut lieu %s : dans le rectangle de %s, pas dans celui de %s" % (p["id"], noms.get(ici), noms.get(p["zone"])))
    note.append("%d points d'intérêt ont pour milieu une autre zone que celle qui les contient (la position fait foi pour le rangement)" % ailleurs)
    return err + controle_lieux(Z, g), note


def controle_lieux(Z, g):
    """Chaque village et chaque point est rangé dans la zone qui contient sa position ; identifiants et rangs uniques."""
    err, vus = [], set()
    for z in Z:
        f, ou = z["fichier"].parent / "lieux.json", z["fichier"].parent.name
        if not f.is_file():
            continue
        d = json.loads(f.read_text(encoding="utf-8"))
        err += ["%s : lieux.json, clé inconnue « %s »" % (ou, k) for k in d if k not in donnees.CLES]
        for cle in donnees.CLES:
            for e in d.get(cle, []):
                if g.get(B.case(*e["xy"])) != z["numero"]:
                    err.append("%s : « %s » est dans le rectangle d'une autre zone" % (ou, e["id"]))
                for champ in ("id", "ordre"):
                    if (cle, champ, e.get(champ)) in vus and e.get(champ) is not None:
                        err.append("%s : %s, « %s » en double (%s)" % (ou, cle, champ, e[champ]))
                    vus.add((cle, champ, e.get(champ)))
    return err


def controle_contenu(cle, f, C, assets):
    """La fiche d'un secteur : chaque asset a un maillage, les fichiers binaires sont entiers, la copie du jeu est à jour."""
    err, note, ou = [], [], f.relative_to(MONDE / "zones").as_posix()
    for n in sorted({p["asset"] for p in C.get("poses", [])}):
        if n not in assets:
            err.append("%s : « %s » n'est pas au catalogue" % (ou, n))
        elif not assets[n].get("fichiers", {}).get("unreal"):
            err.append("%s : « %s » n'a pas de maillage au catalogue (python tools/catalogue_quartiers.py)" % (ou, n))
    lots = [p for p in C.get("poses", []) if "fichier" in p]
    if lots and not f.with_suffix("").is_dir():
        note.append("%s : fichiers binaires absents de ce disque (hors dépôt, refaits par l'atelier)" % ou)
    elif lots:
        for p in lots:
            b, pas = f.with_suffix("") / p["fichier"], 4 * len(p.get("colonnes", []))
            if not b.is_file():
                err.append("%s : fichier absent, %s" % (ou, p["fichier"]))
            elif not pas or b.stat().st_size % pas:
                err.append("%s : %s ne fait pas un nombre entier de copies (colonnes : %d)" % (ou, p["fichier"], pas // 4))
    if cle and secteur.en_retard(cle):
        note.append("%s : la copie lue par le jeu est en retard (%d fichiers) ; « secteurs-unreal »" % (ou, len(secteur.en_retard(cle))))
    return err, note


def controle_secteurs(Z):
    err, note, assets = [], [], catalogue.fiches()
    if secteur.publier_catalogue(simule=True):
        note.append("Data/catalogue.json (lu par le jeu) est en retard sur le catalogue ; « secteurs-unreal »")
    monde = (RACINE / "out/carte/monde.json").is_file()
    for z in Z:
        for s in z["secteurs"]:
            ou = "%s/%s" % (z["fichier"].parent.name, s["id"])
            o = s.get("origine", {})
            for f in o.get("atelier", []) + o.get("donnees", []) + o.get("importeur", []) + ([o["doc"]] if "doc" in o else []):
                if not (RACINE / f).exists():
                    err.append("%s : source absente, %s" % (ou, f))
            for g in o.get("greffons", []):
                if not (RACINE / "unreal/VieuxCarre/Plugins" / g).is_dir():
                    err.append("%s : greffon absent, %s" % (ou, g))
            if (s["etat"] == "posé") != (s["place"] is not None):
                err.append("%s : « posé » et « place » se contredisent" % ou)
            if isinstance(s["place"], dict):
                if not s.get("cle_unreal"):
                    err.append("%s : « cle_unreal » manque, le secteur n'irait pas dans Data/zones.json" % ou)
                sol = s["place"].get("sol")
                if sol and not (RACINE / "unreal/VieuxCarre" / sol).is_file():
                    err.append("%s : grille du sol absente, %s" % (ou, sol))
            if s["place"] is None:
                x0, y0, x1, y1 = z["boites"][0]
                a, b = s["taille_m"]
                if max(a, b) > max(x1 - x0, y1 - y0) or min(a, b) > min(x1 - x0, y1 - y0):
                    err.append("%s : trop grand pour le rectangle de sa zone" % ou)
                note.append("%s : place à choisir dans la zone" % ou)
            elif monde:
                d = min(depasse(b, coins(place(s))) for b in z["boites"])
                if d > s["debord_m"]:
                    err.append("%s : dépasse du rectangle de %.0f m (%.0f permis)" % (ou, d, s["debord_m"]))
                elif d > 0:
                    note.append("%s : dépasse de %.0f m, prévu" % (ou, d))
            f = z["fichier"].parent / (s["id"] + ".json")
            if f.is_file():
                C = json.loads(f.read_text(encoding="utf-8"))
                err += schema("contenu.schema.json", C, ou)
                e, n = controle_contenu(s.get("cle_unreal"), f, C, assets)
                err += e
                note += n
            elif z["migration"] == "faite" and z["contenu"] != "ville":          # la ville garde son niveau Unreal et sa chaîne (blender/)
                err.append("%s : zone migrée sans son contenu %s" % (ou, f.name))
    cles = [s["cle_unreal"] for z in Z for s in z["secteurs"] if s.get("cle_unreal")]
    err += ["« cle_unreal » en double : %s" % c for c in set(cles) if cles.count(c) > 1]
    retard = retard_unreal()
    if retard:
        note.append("Data/zones.json (lu par le jeu) est en retard sur les fiches : %s ; « zones-unreal » au moment de l'import" % " ; ".join(retard))
    if not monde:
        note.append("out/carte/monde.json absent : emprises non contrôlées (python tools/carte_monde.py)")
    return err, note


def controle_correspondance():
    """Chaque clé d'un atelier a une section d'arrivée : on lit son résultat (out/secteurs/<cle>/plat.json)."""
    err = []
    sections = set(json.loads((MONDE / "formats/contenu.schema.json").read_text(encoding="utf-8"))["properties"])
    for f, t in json.loads((MONDE / "formats/correspondance.json").read_text(encoding="utf-8")).items():
        if f == "note":
            continue
        cle = f.split("/")[-2]                              # la table garde les noms d'avant : unreal/VieuxCarre/Data/<cle>/…
        source = secteur.atelier(cle) / "plat.json"
        if not source.is_file():
            continue
        err += ["%s : clé « %s » sans destination" % (source.relative_to(RACINE).as_posix(), k) for k in lire(source) if k not in t]
        err += ["%s : « %s » envoyé vers une section inconnue, %s" % (f, k, v) for k, v in t.items() if v not in sections]
    return err


def controle_catalogue():
    err, note, vus, n = [], [], {}, 0
    for f in sorted((MONDE / "catalogue").glob("*/*.json")):
        a, n = json.loads(f.read_text(encoding="utf-8")), n + 1
        ou = "catalogue/%s/%s" % (f.parent.name, f.stem)
        err += schema("asset.schema.json", a, ou)
        if (a["famille"], a["id"]) != (f.parent.name, f.stem):
            err.append("%s : rangé sous un autre nom ou une autre famille" % ou)
        for nom in {a["id"], *a.get("alias", [])}:
            if nom in vus:
                err.append("%s : le nom « %s » est déjà pris par %s" % (ou, nom, vus[nom]))
            vus[nom] = ou
        src = a["source"]
        if "fabrique" in src and not (RACINE / src["fabrique"]).exists():
            err.append("%s : source absente, %s" % (ou, src["fabrique"]))
        for p in [src.get("dossier"), a.get("fichiers", {}).get("fbx")]:      # hors dépôt : absent sur une autre machine
            if p and not (RACINE / p).exists():
                note.append("%s : %s absent de ce disque" % (ou, p))
    note.append("%d assets au catalogue" % n)
    return err, note


def controle():
    Z = zones()
    err, note = controle_zones(Z)
    for e, n in (controle_secteurs(Z), (controle_correspondance(), []), controle_catalogue()):
        err += e
        note += n
    for n in note:
        print("  note   ", n)
    for e in err:
        print("  ERREUR ", e)
    print("%d zones, %d blocs, %d secteurs : %s" % (len(Z), len(pavage(Z)[0]), sum(len(z["secteurs"]) for z in Z), "%d erreurs" % len(err) if err else "tout est bon"))
    return 1 if err else 0


def tableau():
    for z in zones():
        km2 = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in z["boites"]) / 1e6
        x0, y0, x1, y1 = z["boites"][0]
        t = "%.1f x %.1f km" % ((x1 - x0) / 1000, (y1 - y0) / 1000) if len(z["boites"]) == 1 else "%d rectangles" % len(z["boites"])
        print("%2d  %-22s %-24s %-15s %6.1f km²  %-9s %s" % (z["numero"], z["nom"], " ".join("%s:%s" % tuple(b) for b in z["blocs"]), t, km2, z["contenu"], z["migration"]))


def ou(x, y):
    Z = zones()
    g, noms = pavage(Z)[0], {z["numero"]: z["nom"] for z in Z}
    c, lig = B.case(x, y)
    n = g.get((c, lig))
    if n is None:
        sys.exit("hors du monde")
    z = next(q for q in Z if q["numero"] == n)
    voisines = {g.get((a + dc, b + dl)) for (a, b), k in g.items() if k == n for dc, dl in B.BORDS.values()} - {n, None}
    print("bloc %s, zone %d %s (%s)" % (B.nom_bloc(c, lig), n, z["nom"], z["fichier"].relative_to(RACINE).as_posix()))
    print("voisines : " + ", ".join(noms[v] for v in sorted(voisines)))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["ou"]:
        ou(float(a[1]), float(a[2]))
    elif a[:1] == ["zones"]:
        tableau()
    elif a == ["secteurs-unreal"]:
        import secteurs
        print("publié : %s ; Data/catalogue.json à jour" % ", ".join(secteurs.publier()))
    elif a[:1] == ["zones-unreal"] and (len(a) == 1 or len(a) == 3 and a[1] == "--sortie"):
        f = Path(a[2]) if len(a) == 3 else ZONES_UNREAL
        f.write_text(texte_zones_unreal(), encoding="utf-8", newline="\n")
        print("%s : %s" % (f, ", ".join(donnees.places())))
    elif a:
        sys.exit(__doc__)
    else:
        sys.exit(controle())
