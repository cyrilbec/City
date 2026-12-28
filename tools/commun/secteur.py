"""Contenu des quartiers (« secteurs ») au format commun : écrit par les ateliers, lu par le jeu et par les outils. Python pur (sert aussi dans Unreal).

    from commun import secteur
    secteur.atelier("garden")                  out/secteurs/<cle> (hors dépôt) : le résultat de l'atelier, plat.json (voir tools/secteurs.py)
    secteur.ecrire("garden", plat, binaires)   range ce qu'un atelier produit dans monde/zones/<NN>/<secteur>.json, puis le copie pour le jeu
    secteur.lire("garden")                     la fiche telle quelle (monde/formats/contenu.schema.json)
    secteur.plat("garden", monde=True)         la même à plat, comme un atelier la produit : copies {nom: [[x, y, z, angle, échelle…]]}, boites, vie…

« plat » est le dictionnaire d'un atelier (clés courtes). La section d'arrivée de chaque clé est dans monde/formats/correspondance.json, les règles
d'affichage dans monde/commun/regles_pose.json. Le jeu lit Data/secteurs/<cle>.json et ses fichiers binaires : une copie exacte, jamais retouchée.
"""
import json
import math
import shutil
from pathlib import Path

from commun import catalogue, donnees

RACINE = Path(__file__).resolve().parents[2]
MONDE, DATA = RACINE / "monde", RACINE / "unreal" / "VieuxCarre" / "Data"
FORMATS = MONDE / "formats"
ATELIERS = RACINE / "out" / "secteurs"
COLONNES = {"montagne": ["x", "y", "z", "angle_deg", "e", "teinte", "tangage_deg"], "bayou": ["x", "y", "z", "angle", "e", "roulis", "tangage"]}


def _lire(f):
    return json.loads(Path(f).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- où est quoi
def secteurs():
    """{clé Unreal: (dossier de la zone, zone, secteur)} des quartiers qui ont une place à eux."""
    res = {}
    for f in sorted(donnees.ZONES.glob("*/zone.json")):
        z = _lire(f)
        for s in z["secteurs"]:
            if s.get("cle_unreal") and isinstance(s["place"], dict):
                res[s["cle_unreal"]] = (f.parent, z, s)
    return res


def fichier(cle):
    d, _, s = secteurs()[cle]
    return d / (s["id"] + ".json")


def dossier(cle):
    """Les fichiers binaires du secteur."""
    return fichier(cle).with_suffix("")


def atelier(cle):
    """Ce que l'atelier du quartier produit, à plat (plat.json ; monts : inst/ et inst_monde/), avant d'être mis au format commun."""
    return ATELIERS / cle


def _destinations(cle):
    """{clé d'atelier: section} du quartier (monde/formats/correspondance.json)."""
    return next(t for f, t in _lire(FORMATS / "correspondance.json").items() if f != "note" and f.startswith("unreal/VieuxCarre/Data/%s/" % cle))


# ---------------------------------------------------------------- noms et règles
def nom_court(nom):
    """« /Game/…/SM_xxx » ou « xxx » -> nom au catalogue."""
    n = nom.rsplit("/", 1)[-1]
    return (n[3:] if n.startswith("SM_") else n).lower()


def _ids():
    """Nom de maillage ou chemin complet -> id de la fiche qui porte ce maillage (le nom seul peut désigner aussi un autre objet)."""
    chemins = catalogue.maillages()
    ids = {a["fichiers"]["unreal"]: a["id"] for a in catalogue.fiches().values() if a.get("fichiers", {}).get("unreal")}

    def cherche(nom):
        c = nom if nom.startswith("/Game/") else chemins.get(nom)
        if c not in ids:
            raise SystemExit("objet absent du catalogue : %s (python tools/catalogue_quartiers.py)" % nom)
        return ids[c]
    return cherche


def regles(cle, asset, tables=None):
    """Règles d'affichage d'un asset dans un quartier, sans celles qui valent la valeur par défaut."""
    r = {}
    for q in (tables or _lire(MONDE / "commun" / "regles_pose.json"))[cle]["poses"]:
        cond = [k for k in ("nom", "debut", "contient") if k in q]
        if not cond or asset in q.get("nom", ()) or asset.startswith(tuple(q.get("debut", ()))) or any(x in asset for x in q.get("contient", ())):
            r.update({k: v for k, v in q.items() if k not in ("nom", "debut", "contient")})
    return _nettes(r)


def _nettes(r):
    defaut = dict(ombre=True, rayons=True, champ=True, indirect=True, solide=False, seul=False)
    return {k: v for k, v in r.items() if v != defaut.get(k, 0)}


def _regle_atelier(asset, table):
    """« regles » d'un atelier (fleuve) : {préfixe: {cull, wpo, col, ombre, lumen}}, au plus long préfixe."""
    k = max((k for k in table if asset.startswith((k, "fv_" + k))), key=len, default=None)
    q, r = table.get(k, {}), {}
    if "cull" in q:
        r["cull"] = [round(q["cull"] * .85, 4), q["cull"]]
    if "wpo" in q:
        r["vent"] = q["wpo"]
    if "col" in q:
        r["solide"] = q["col"]
    if "ombre" in q:
        r["ombre"] = q["ombre"]
    if "lumen" in q:
        r.update(champ=q["lumen"], rayons=q["lumen"], indirect=q["lumen"])
    return r


# ---------------------------------------------------------------- de l'atelier au format commun
def _pose(q):
    """[x, y, z, angle, échelle, allongement] -> [x, y, z, angle, ex, ey, ez], ou une seule échelle si elles sont égales."""
    if len(q) == 6:
        return [*q[:4], q[4]] if q[5] == 1 else [*q[:4], round(q[4] * q[5], 6), q[4], q[4]]
    return list(q)


def _hors(q, capsules):
    """Le point est-il hors des capsules (x0, y0, x1, y1, rayon) ?"""
    for x0, y0, x1, y1, r in capsules:
        dx, dy = x1 - x0, y1 - y0
        t = max(0., min(1., ((q[0] - x0) * dx + (q[1] - y0) * dy) / ((dx * dx + dy * dy) or 1)))
        if math.hypot(q[0] - x0 - t * dx, q[1] - y0 - t * dy) < r:
            return False
    return True


def compose(cle, plat, binaires=None):
    """Le contenu commun d'un secteur. `binaires` : [(asset, fichier relatif, « carte » | « monde » | None, règles en plus)]."""
    _, z, s = secteurs()[cle]
    sections = _lire(FORMATS / "contenu.schema.json")["properties"]
    ou_va = _destinations(cle)
    tables, ids = _lire(MONDE / "commun" / "regles_pose.json"), _ids()
    C = {"format": 1, "zone": z["numero"], "secteur": s["id"], "poses": []}

    def ajoute(nom, ou=None, extra=None, **suite):
        n = nom_court(nom)                                                         # les règles vont par nom de maillage
        r = regles(cle, n, tables)
        if "regles" in plat:
            r = {**r, **_regle_atelier(n, plat["regles"])}
        r = _nettes({**r, **(extra or {})})
        C["poses"].append({"asset": ids(nom), **({"ou": ou} if ou else {}), **({"regles": r} if r else {}), **suite})

    for asset, f, ou, extra in binaires or ():
        ajoute(asset, ou, extra, fichier=f, colonnes=COLONNES[cle])
    degage = plat.get("degage", [])
    for nom, copies in plat.get("copies", {}).items():
        copies = [_pose(q) for q in copies]
        if cle == "garden" and nom.endswith("_loin"):                              # décor de la carte à part : au-delà, c'est la grande carte
            ajoute(nom, "carte", poses=copies)
            continue
        retires = [q for q in copies if not _hors(q, degage)] if "chene" in nom or "cypres" in nom else []
        gardes = [q for q in copies if q not in retires] if retires else copies
        if gardes:
            ajoute(nom, poses=gardes)
        if retires:                                                                # tombés sur une route de la grande carte
            ajoute(nom, "carte", poses=retires)
    for ou in ("monde", "carte"):
        for nom, copies in plat.get("copies_" + ou, {}).items():
            ajoute(nom, ou, poses=[_pose(q) for q in copies])

    hors = set(plat.get("boites_hors_monde", ()))
    C["collisions"] = [b for i, b in enumerate(plat.get("boites", [])) if i not in hors]
    if hors:
        C["collisions_carte"] = [plat["boites"][i] for i in sorted(hors)]
    if plat.get("boites_monde"):
        C["collisions_monde"] = plat["boites_monde"]

    genres = tables[cle].get("lampes", {})
    for q in plat.get("lampes", []):
        q = {("g" if k == "n" else k): v for k, v in q.items()}
        C.setdefault("lampes", []).append({**genres.get("tous", {}), **genres.get(q.get("g"), {}), **q})

    plat = {**plat, "vie": dict(plat["vie"])} if "vie" in plat else dict(plat)
    sons = plat.pop("sons", []) + (plat["vie"].pop("sons", []) if "vie" in plat else [])
    if sons:
        C["sons"] = [{**tables[cle].get("sons", {}), **q} for q in sons]

    faites = {"format", "copies", "copies_monde", "copies_carte", "boites", "boites_monde", "boites_hors_monde", "degage", "regles", "lampes"}
    for k, v in plat.items():
        if k in faites:
            continue
        sec = ou_va[k]                                                             # clé inconnue : erreur franche, rien ne se perd
        if sections[sec]["type"] == "array":
            C.setdefault(sec, []).extend(v)
        elif k == sec:
            C.setdefault(sec, {}).update(v)
        else:
            C.setdefault(sec, {})[k] = v
    return {k: C[k] for k in sections if k in C}


def texte(C):
    """Une ligne par lot, par lampe, par lieu : un changement se lit dans l'historique."""
    court = lambda v: json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    L = []
    for k, v in C.items():
        if isinstance(v, list):
            L.append('"%s":[\n%s\n]' % (k, ",\n".join(map(court, v))) if v else '"%s":[]' % k)
        elif isinstance(v, dict):
            L.append('"%s":{\n%s\n}' % (k, ",\n".join('%s:%s' % (court(q), court(w)) for q, w in v.items())) if v else '"%s":{}' % k)
        else:
            L.append('"%s":%s' % (k, court(v)))
    return "{\n" + ",\n".join(L) + "\n}\n"


def ecrire(cle, plat, binaires=None, sources=None):
    """Écrit la fiche du secteur, range ses fichiers binaires (`sources` : {fichier relatif: chemin}) et la publie pour le jeu."""
    f, d = fichier(cle), dossier(cle)
    C = compose(cle, plat, binaires)
    if sources is not None:
        d.mkdir(exist_ok=True)
        for vieux in d.rglob("*.bin"):
            if vieux.relative_to(d).as_posix() not in sources:
                vieux.unlink()
        for rel, src in sources.items():
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            if not (d / rel).exists() or (d / rel).read_bytes() != Path(src).read_bytes():
                shutil.copy2(src, d / rel)
    f.write_text(texte(C), encoding="utf-8", newline="\n")
    publier(cle)
    return C


# ---------------------------------------------------------------- pour le jeu
def _paires(cle):
    f, d, dest = fichier(cle), dossier(cle), DATA / "secteurs"
    return [(f, dest / (cle + ".json"))] + [(b, dest / cle / b.relative_to(d)) for b in sorted(d.rglob("*.bin"))]


def en_retard(cle):
    """Fichiers du jeu qui ne sont pas la copie exacte de la fiche."""
    return [b for a, b in _paires(cle) if a.exists() and (not b.exists() or a.read_bytes() != b.read_bytes())]


def publier(cle):
    paires = _paires(cle)
    for a, b in paires:
        if a.exists() and (not b.exists() or a.read_bytes() != b.read_bytes()):
            b.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(a, b)
    gardes = {b for _, b in paires}
    for b in (DATA / "secteurs" / cle).rglob("*.bin"):
        if b not in gardes:
            b.unlink()
    publier_catalogue()


def publier_catalogue(simule=False):
    """Data/catalogue.json : nom d'un asset -> maillage d'Unreal. Rend True s'il change."""
    t = json.dumps({"note": "Engendré par tools/structure.py depuis monde/catalogue : ne pas corriger à la main.", "maillages": dict(sorted(catalogue.maillages().items()))},
                   ensure_ascii=False, indent=0) + "\n"
    f = DATA / "catalogue.json"
    if f.exists() and f.read_text(encoding="utf-8") == t:
        return False
    if not simule:
        f.write_text(t, encoding="utf-8", newline="\n")
    return True


# ---------------------------------------------------------------- pour les outils
def lire(cle):
    return _lire(fichier(cle))


def plat(cle, monde=True):
    """La fiche à plat, pour un outil : ce qu'on trouve dans la grande carte (monde) ou sur la carte à part. Les lots binaires sont laissés de côté."""
    C = lire(cle)
    ici = "monde" if monde else "carte"
    res = {"copies": {}, "boites": C.get("collisions", []) + C.get("collisions_" + ici, [])}
    for p in C.get("poses", []):
        if p.get("ou", ici) == ici and "poses" in p:
            res["copies"].setdefault(p["asset"], []).extend(p["poses"])
    for k, v in C.items():
        if k in ("vehicules", "effets", "traces", "propre"):
            res.update(v)
        elif not k.startswith(("collisions", "poses")):
            res["maisons" if k == "batiments" else k] = v
    if "vie" not in _destinations(cle):                                            # fleuve, monts : gens, marcheurs… à la racine
        res.update(res.pop("vie", {}))
    return res
