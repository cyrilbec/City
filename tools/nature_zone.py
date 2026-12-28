"""Secteur naturel de la grande carte : sa description -> les copies, les ouvrages, la couleur du sol vu de loin, les
contrôles et un plan vu de dessus. Python seul, sans Blender ni Unreal ; lit le terrain du socle (out/carte/socle/blocs/).

    python tools/nature_zone.py monde/zones/09_prairies_fleuries/nature/monarques.json [--verifie]

Sortie (clé « sortie » de la description, out/zones/09) : donnees/secteur.json, donnees/copies/<modèle>.bin (float32 :
x, y, z, angle, échelle en coordonnées de la carte, rangées par bloc), donnees/sol_fleurs.png, apercu.png, controles.json.
Code 1 si un contrôle échoue. --verifie : construit deux fois et compare les empreintes.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import carte_blocs  # noqa: E402
from nature import fond, ouvrages, pour_rendu, semis  # noqa: E402
from nature.taches import Taches  # noqa: E402
from nature.terrain import Terrain  # noqa: E402

TEINTES = {"lupin": (92, 100, 206), "coreopsis": (250, 200, 40), "rudbeckie": (222, 122, 34), "marguerite": (232, 226, 214)}
ACCOTEMENT = {"nat_tapis_a": 3.0, "nat_litiere_a": 3.0, "nat_tapis_b": 3.0, "nat_herbe_moy_a": 3.1, "nat_herbe_moy_b": 3.1, "nat_herbe_moy_c": 3.1}       # distance à l'axe de la route
BORDURE = ("nat_bordure_a", "nat_couchee_a", "nat_gravier_a")          # semées exprès à cheval sur le bord des chemins
UNIQUES = 400          # au-delà, les copies d'un modèle vont dans un fichier binaire
# modèles faits pour entrer dans le sol (racines, empattement, pierres) : ni « flottants » ni « enterrés » à leur centre
ENFOUIS = ("sequoia", "cepee", "souche", "grume", "tronc_creux", "roc", "gres_arche", "gres_bloc", "gres_dalle", "gres_cheminee",
           "genevrier", "genevrier_mort", "josue")


def lire(f):
    return json.loads((RACINE / f).read_text(encoding="utf-8"))


def construire(secteur, modeles):
    t = Terrain(secteur["boite"], secteur.get("retouches_relief", []))
    x0, y0, x1, y1 = secteur["boite"]
    m = secteur.get("marge_fond_m", 80.0)
    taches = Taches(secteur, (x0 - m, y0 - m, x1 + m, y1 + m))
    arbres = ouvrages.arbres(secteur, t)
    mares = ouvrages.mares(secteur, t)
    piquets, fils = ouvrages.clotures(secteur, t)
    buttes, sommets = ouvrages.colonies(secteur, t)
    obstacles = [(a[1], a[2], a[6]) for a in arbres] + [(b[1], b[2], 0.9 * b[5]) for b in buttes] + [(p[1], p[2], 0.12) for p in piquets]
    eau = lambda x, y: ouvrages.profondeur(mares, t, x, y)
    ctx = semis.Contexte(t, secteur, taches, secteur.get("aires", {}), obstacles, eau)

    lots = {}
    for c in secteur["couches"]:
        c = dict(c)
        if "chemin_max" in c:
            c.setdefault("_pres", c["chemin_max"])
        for nom, l in semis.semer(ctx, c):
            if "_pres" in c and len(l):
                l = l[t.chemin(l[:, 0], l[:, 1]) < c["_pres"]]
            lots.setdefault(nom, []).append(l)
            if c.get("obstacle"):                     # un arbre semé écarte les couches suivantes de son tronc
                ctx.obstacles += [(p[0], p[1], c["obstacle"] * p[4]) for p in l]
    for liste in (arbres, piquets, buttes):
        for a in liste:
            lots.setdefault(a[0], []).append(np.array([a[1:6]], float))
    res = {}
    for nom in sorted(lots):
        if nom not in modeles:
            raise SystemExit("modèle inconnu : %s" % nom)
        a = np.concatenate(lots[nom]).astype(np.float64)
        if not len(a):
            continue
        a = np.round(a, 3)
        c = np.floor((a[:, 0] - carte_blocs.X0) / carte_blocs.TAILLE).astype(int)
        lig = carte_blocs.LIGS - np.floor((a[:, 1] - carte_blocs.Y0) / carte_blocs.TAILLE).astype(int)
        ordre = np.lexsort((a[:, 0], a[:, 1], c, lig))
        blocs = {}
        for i, k in enumerate(ordre):
            b = carte_blocs.nom_bloc(int(c[k]), int(lig[k]))
            blocs.setdefault(b, [i, 0])[1] += 1
        res[nom] = (a[ordre], blocs)
    loin = {}
    if secteur.get("fond"):
        monde = lire("out/carte/monde.json")
        eau_carte = np.load(RACINE / "out/carte/monde.npz")["eau"]
        X0, Y0, P = monde["boite"][0], monde["boite"][1], monde["pas"]

        def au_sec(x, y):
            j = np.clip(np.round((x - X0) / P).astype(int), 0, eau_carte.shape[1] - 1)
            i = np.clip(np.round((y - Y0) / P).astype(int), 0, eau_carte.shape[0] - 1)
            return np.nan_to_num(eau_carte[i, j], nan=-999.0) <= -900

        loin = fond.lointains(secteur, Terrain(secteur["boite"], [], marge=secteur["fond"]["rayon_m"] + 20), au_sec)
    return dict(loin=loin, t=t, taches=taches, ctx=ctx, copies=res, fils=fils, mares=mares, sommets=sommets,
                pistes=ouvrages.pistes(secteur, t), eau=eau, arbres=arbres)


def couleur_sol(secteur, r):
    """Couleur des fleurs vue de loin, un pixel par mètre (nord en haut) : RVB de la coulée, A = part couverte."""
    t, taches, ctx = r["t"], r["taches"], r["ctx"]
    x0, y0, x1, y1 = secteur["boite"]
    m = secteur.get("marge_fond_m", 80.0) + 40
    x = np.arange(x0 - m, x1 + m, 1.0) + 0.5
    y = np.arange(y1 + m, y0 - m, -1.0) - 0.5
    X, Y = np.meshgrid(x, y)
    nom, force = taches.lire(X, Y)
    for c in secteur["couches"]:
        if "fleur" not in c:
            continue
        k = taches.noms.index(c["fleur"])
        for a_nom, mult in c.get("aires", {}).items():
            for a in ctx.aires.get(a_nom, []):
                w = semis.aire(X, Y, a, semis.graine_de(secteur["graine"], c["id"]))
                force = np.where(nom == k, force * (1 + (min(mult, 1.0) - 1) * w), force)
    d = t.chemin(X, Y)
    force = force * np.clip((d - 0.2) / 1.2, 0, 1) * (r["eau"](X, Y) < -0.02)
    force = force * semis.fondu_bord(X, Y, secteur["boite"], secteur.get("marge_fond_m", 80.0), secteur.get("bord_fondu_m", 40.0), secteur["graine"])
    img = np.zeros(X.shape + (4,), np.uint8)
    for k, n in enumerate(taches.noms):
        img[nom == k, :3] = TEINTES[n]
    img[..., 3] = np.round(np.clip(force, 0, 1) * 255)
    return Image.fromarray(img, "RGBA"), [float(x0 - m), float(y0 - m), float(x1 + m), float(y1 + m)]


def ecrire(secteur, modeles, r, dossier):
    d = dossier / "donnees"
    (d / "copies").mkdir(parents=True, exist_ok=True)
    for f in (d / "copies").glob("*.bin"):
        f.unlink()                               # ne contient que ce que ce script écrit
    poses = []
    for nom, (a, blocs) in r["copies"].items():
        e = {"asset": nom, "mode": "echelle", "nombre": len(a), "blocs": blocs,
             "affichage_m": [modeles[nom]["proche"], modeles[nom]["loin"]]}
        if len(a) > UNIQUES:
            (d / "copies" / (nom + ".bin")).write_bytes(a.astype("<f4").tobytes())
            e["fichier"] = "copies/%s.bin" % nom
        else:
            e["poses"] = [[p[0], p[1], p[2], p[3], p[4], p[4], p[4]] for p in a.tolist()]
        poses.append(e)
    img, geo = couleur_sol(secteur, r)
    img.save(d / "sol_fleurs.png")
    s = {"format": 1, "zone": secteur["zone"], "secteur": secteur["secteur"], "repere": "grande carte (x est, y nord, mètres)",
         "boite": secteur["boite"], "retouches_relief": secteur.get("retouches_relief", []), "poses": poses,
         "traces": {"pistes": r["pistes"], "clotures": [[[round(v, 3) for v in p] for p in f] for f in r["fils"]]},
         "propre": {"mares": r["mares"], "sommets_buttes": r["sommets"],
                    "sol_fleurs": {"image": "sol_fleurs.png", "emprise": geo, "m_par_pixel": 1.0}},
         "vie": {"animaux": animaux(secteur, r)}, "sons": secteur.get("sons", [])}
    if r["loin"]:
        dans, hors = fond.separer(secteur, r["loin"])
        note = "arbres et haies du paysage, hors du secteur : modèle -> [x, y, z, angle, échelle] ; version « _loin » suffisante"
        for chemin, lot in ((d / "fond.json", dans), (dossier / "rendu" / "fond_hors_zone.json", hors)):
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_text(json.dumps({"note": note, "poses": {k: [[round(float(v), 2) for v in p] for p in a] for k, a in lot.items()}},
                                         ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    (d / "secteur.json").write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")


def animaux(secteur, r):
    res = []
    for n, a in enumerate(secteur.get("animaux", [])):
        a = dict(a)
        g = semis.graine_de(secteur["graine"], "animal", n)
        if a["espece"] == "chien de prairie":
            s = r["sommets"]
            a["places"] = [[round(v, 2) for v in s[i % len(s)]] for i in range(a["nombre"])]
        elif a.get("sur") == "piquets":
            P = r["copies"]["nat_piquet_a"][0]
            k = [int(semis.hache(n, i, g, 1) * len(P)) for i in range(a["nombre"])]
            a["places"] = [[round(float(P[i, 0]), 2), round(float(P[i, 1]), 2), round(float(P[i, 2] + 1.3 * P[i, 4]), 2)] for i in k]
        elif a["nombre"] <= 40 and "hauteur" not in a:
            places, k = [], 0
            while len(places) < a["nombre"] and k < 500:
                q, ang = np.sqrt(semis.hache(n, k, g, 2)) * a["rayon"], semis.hache(n, k, g, 3) * 2 * np.pi
                x, y = a["xy"][0] + q * np.cos(ang), a["xy"][1] + q * np.sin(ang)
                k += 1
                if a["espece"] not in ("grenouilles",) and (float(r["eau"](x, y)) > 0 or float(r["t"].chemin(x, y)) < 0.5):
                    continue
                places.append([round(float(x), 2), round(float(y), 2), round(float(r["t"].z(x, y)), 2)])
            a["places"] = places
        res.append(a)
    return res


def controles(secteur, modeles, r, dossier):
    t = r["t"]
    res, erreurs = {"copies": {}, "total": 0}, []
    hors = {"nat_jonc_a"}
    pire = {"flottant_cm": 0.0, "enfoui_cm": 0.0, "sur_chemin": 0, "dans_l_eau": 0}
    for nom, (a, blocs) in r["copies"].items():
        x, y, z, ech = a[:, 0], a[:, 1], a[:, 2], a[:, 4]
        sol = t.z(x, y)
        rp = np.minimum(modeles[nom]["rayon"] * ech * 0.45, 1.2)
        bas = sol.copy()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            bas = np.minimum(bas, t.z(x + dx * rp, y + dy * rp))
        arbre = modeles[nom]["fab"] in ("arbre", "chene_monarques")
        enfouis = modeles[nom]["fab"] in ENFOUIS
        # « controle_au_centre » : sur les parois raides, une plante tient par son pied, pas par le bord de sa touffe
        au_centre = arbre or enfouis or secteur.get("controle_au_centre", False)
        flotte = float(np.max(z - (sol if au_centre else bas + 0.02 * ech)))       # un arbre a ses racines sous le sol
        enfoui = 0.0 if enfouis else float(np.max(sol - z))
        sur_c = t.chemin(x, y) <= 0.0
        if nom in ACCOTEMENT and "route" in t.chemins:            # herbe rase des accotements : au-delà de la piste, sous 25 cm
            axe = t.chemin(x, y, "route") + t.demi["route"]
            sur_c &= ~((axe >= ACCOTEMENT[nom] - 0.005) & (axe < t.demi["route"] + 0.4) & (ech < 0.8))
            autres = np.ones(len(x), bool)
            for g in t.chemins:
                if g != "route":
                    autres &= t.chemin(x, y, g) > 0.0
            sur_c |= ~autres
        sur = 0 if nom in BORDURE or modeles[nom].get("traversable") else int(sur_c.sum())
        eau = 0 if nom in hors else int((r["eau"](x, y) > 0.0).sum())
        pire["flottant_cm"] = max(pire["flottant_cm"], round(flotte * 100, 1))
        pire["enfoui_cm"] = max(pire["enfoui_cm"], round(enfoui * 100, 1))
        pire["sur_chemin"] += sur
        pire["dans_l_eau"] += eau
        res["copies"][nom] = len(a)
        res["total"] += len(a)
    if pire["flottant_cm"] > 6:
        erreurs.append("copies flottantes : %.1f cm" % pire["flottant_cm"])
    if pire["enfoui_cm"] > 30:
        erreurs.append("copies enterrées : %.1f cm" % pire["enfoui_cm"])
    if pire["sur_chemin"]:
        erreurs.append("%d copies sur un chemin" % pire["sur_chemin"])
    if pire["dans_l_eau"]:
        erreurs.append("%d copies dans l'eau" % pire["dans_l_eau"])
    for m in r["mares"]:
        c = np.array(m["contour"])
        fuite = int((t.z(c[:, 0], c[:, 1]) < m["niveau"] - 0.12).sum())
        if fuite > len(c) * 0.2:
            erreurs.append("mare ouverte : %d points du bord sous l'eau" % fuite)
    pf = np.array([p for f in r["fils"] for p in f])
    pire["fils_sur_chemin_au_sol"] = 0
    ha = (secteur["boite"][2] - secteur["boite"][0]) * (secteur["boite"][3] - secteur["boite"][1]) / 1e4
    x0, y0, x1, y1 = secteur["boite"]
    dedans = sum(int(((a[:, 0] >= x0) & (a[:, 0] < x1) & (a[:, 1] >= y0) & (a[:, 1] < y1)).sum()) for a, _ in r["copies"].values())
    res.update(ecarts=pire, hectares=round(ha, 1), copies_dans_le_secteur=dedans, par_hectare=int(dedans / ha),
               piquets_points_de_fil=len(pf), erreurs=erreurs)
    tri = dossier / "modeles_tri.json"
    if tri.is_file():
        res["triangles"] = budget(secteur, modeles, r, json.loads(tri.read_text(encoding="utf-8")))
    return res


def budget(secteur, modeles, r, tri):
    """Triangles affichés depuis quelques points, avec les distances du catalogue (tous azimuts, sans le champ de la caméra)."""
    unique = sum(tri.get(n, [0, 0])[0] for n in r["copies"])
    vues = secteur.get("budget_vues") or {"arrivee": (-2262, -948), "sous_le_chene": (-2150, -952), "piste_sud": (-2284, -1150), "colonie": (-2126, -1055)}
    res = {"modeles_uniques": unique, "vues": {}}
    for v, (cx, cy) in vues.items():
        total = 0
        for n, (a, _) in r["copies"].items():
            d = np.hypot(a[:, 0] - cx, a[:, 1] - cy)
            p, l = modeles[n]["proche"], modeles[n]["loin"]
            t0, t1 = tri.get(n, [0, 0])
            total += int((d < p).sum()) * t0
            total += int(((d >= p) & (d < (1e9 if l is None else l))).sum()) * t1
        res["vues"][v] = total
    res["tout_en_entier"] = sum(len(a) * tri.get(n, [0, 0])[0] for n, (a, _) in r["copies"].items())
    return res


def apercu(secteur, r, fichier, px=2.0):
    """Plan vu de dessus : relief, coulées, copies, clôtures, pistes, mare, arbres."""
    t = r["t"]
    x0, y0, x1, y1 = secteur["boite"]
    m = 60
    x, y = np.arange(x0 - m, x1 + m, 1 / px), np.arange(y1 + m, y0 - m, -1 / px)
    X, Y = np.meshgrid(x, y)
    n = t.normale(X, Y)
    ombre = np.clip((n @ np.array([-0.6, 0.6, 0.53])) * 1.6, 0.35, 1.25)
    base = np.zeros(X.shape + (3,)) + (106, 128, 58)
    base[t.chemin(X, Y) < 0] = (168, 138, 92)
    base[r["eau"](X, Y) > 0] = (80, 100, 110)
    im = Image.fromarray(np.clip(base * ombre[..., None], 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    P = lambda a, b: (float((a - (x0 - m)) * px), float((y1 + m - b) * px))
    coul = {"herbe_courte": (126, 148, 66), "herbe_moy": (100, 122, 48), "herbe_haute": (176, 172, 96), "herbe_seche": (184, 164, 106),
            "lupin": (100, 108, 224), "coreopsis": (255, 210, 40), "rudbeckie": (236, 128, 30), "marguerite": (244, 242, 232),
            "onagre": (232, 128, 170), "asclepiade": (230, 130, 150), "eglantier": (220, 70, 130), "jonc": (60, 90, 40),
            "butte": (196, 164, 112), "piquet": (60, 46, 30), "poteau": (20, 10, 0), "caillou": (150, 150, 140), "bouse": (80, 60, 40),
            "branche": (100, 80, 60)}
    ap = secteur.get("apercu", {})
    if "couleurs" in ap:
        coul = {k: tuple(v) for k, v in ap["couleurs"].items()}
    rayons = ap.get("rayons", {"nat_chene_monarques": 16.5, "nat_chene_prairie_a": 8.5, "nat_chene_prairie_b": 7, "nat_peuplier_a": 4.5})
    for nom, (a, _) in r["copies"].items():
        c = next((v for k, v in coul.items() if k in nom), None)
        if c is None:
            continue
        ix = ((a[:, 0] - (x0 - m)) * px).astype(int)
        iy = ((y1 + m - a[:, 1]) * px).astype(int)
        ok = (ix >= 0) & (iy >= 0) & (ix < im.width - 1) & (iy < im.height - 1)
        arr = np.array(im)
        for dx, dy in ((0, 0), (1, 0), (0, 1)):
            arr[iy[ok] + dy, ix[ok] + dx] = c
        im = Image.fromarray(arr)
    d = ImageDraw.Draw(im)
    for f in r["fils"]:
        d.line([P(p[0], p[1]) for p in f], fill=(60, 46, 30), width=1)
    for nom, x_, y_, z, cap, e, rt in r["arbres"]:
        R = rayons.get(nom, 2.7) * e
        a, b = P(x_, y_)
        d.ellipse([a - R * px, b - R * px, a + R * px, b + R * px], outline=(20, 50, 10), width=3,
                  fill=(232, 134, 42) if "monarques" in nom else (50, 90, 30))
    d.rectangle([*P(x0, y1), *P(x1, y0)], outline=(255, 255, 255))
    for nom, xy in ap.get("etiquettes", (("chêne aux monarques", (-2136, -915)), ("chiens de prairie", (-2095, -1052)), ("mare", (-2105, -808)))):
        d.text(P(*xy), nom, fill=(255, 255, 255))
    im.save(fichier)


def empreinte(dossier):
    h = hashlib.sha1()
    for f in sorted((dossier / "donnees").rglob("*")):
        if f.is_file():
            h.update(f.name.encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("secteur")
    a.add_argument("--verifie", action="store_true")
    a = a.parse_args()
    secteur = lire(a.secteur)
    modeles = lire(secteur["modeles"])["modeles"]
    dossier = RACINE / secteur["sortie"]
    r = construire(secteur, modeles)
    ecrire(secteur, modeles, r, dossier)
    c = controles(secteur, modeles, r, dossier)
    if a.verifie:
        e1 = empreinte(dossier)
        ecrire(secteur, modeles, construire(secteur, modeles), dossier)
        c["meme_graine_memes_fichiers"] = e1 == empreinte(dossier)
        if not c["meme_graine_memes_fichiers"]:
            c["erreurs"].append("deux constructions diffèrent")
    (dossier / "controles.json").write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    apercu(secteur, r, dossier / "apercu.png")
    pour_rendu.exporter(secteur, r, dossier)
    print(json.dumps(c, ensure_ascii=False, indent=1))
    sys.exit(1 if c["erreurs"] else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
