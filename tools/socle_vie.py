"""Ce qui peuple le socle, bloc par bloc : sous-étage et rochers, animaux, habitants et passants, sons, lumières.

Appelé par tools/socle_export.py ; recettes dans data/carte/recettes.json, espèces dans data/carte/faune.json.

    python tools/socle_vie.py --faune     (re)dresse la table des espèces à partir des listes de zones (garde les retouches)

Les animaux et les habitants sont des places et des intentions : aucun comportement n'est codé. Les enfants sont
invulnérables et ne peuvent pas être pris pour cible : c'est écrit dans chaque enregistrement et contrôlé.
"""
import json
import math
import re
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

RACINE = Path(__file__).resolve().parent.parent
DONNEES = RACINE / "data" / "carte"
FAUNE = DONNEES / "faune.json"


def graine(t):
    return zlib.crc32(t.encode())


def lire(n):
    return json.loads((DONNEES / n).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ table des espèces (classement par mots, à retoucher)
CLASSES = [
    ("insecte", r"moustique|luciole|cigale|sauterelle|abeille|fourmi|papillon|monarque|[eé]ph[eé]m|puces|br[uû]lots|mouches|blattes|charan|gu[eê]pe|araign|libellule|demoiselle|criquet|coccinelle|scarab|termite|tiques|ao[uû]tat|taons|simulie|scorpion|tarentule|escargot|limace"),
    ("domestique", r"^chiens?\b|^chats?\b|poules|^coq|de ferme|cochons|vaches|^mules?\b|chevaux|b[œo]ufs|bovins|^ch[eè]vres\b(?! des)|moutons|^oies|pintades|pigeons de colombier|en cage|mule de"),
    ("mer", r"dauphin|marsouin|orques|otarie|caouanne|kemp|tortues marines|m[eé]duses|hu[iî]tres|moules|crevettes$|bernard|crabe|[eé]toiles de mer|phoque|lamantin|baleine"),
    ("poisson", r"l[eé]pisost|choupique|barbue|perchaude|achigan|spatulaire|brochet|carpe\b|esturgeon|touladi|omble|lotte|tambour|truite|tarpon|pompano|^mulet|requin|^raie|saumon|poisson|hareng|fl[eé]tan|chevrettes|[eé]crevisses"),
    ("amphibien", r"ouaouaron|rainette|grenouille|crapaud|salamandre|amphiume|triton|m[eé]nopome"),
    ("reptile", r"alligator|serpent|couleuvre|mocassin|crotale|tortue|anole|l[eé]zard|monstre de"),
    ("grand", r"cerf|\bours\b|puma|origna|grizzly|mouflon|ch[eè]vres des neiges|loups?\b|wapiti|bison|porc marron|sanglier|antilo|mustang|cheval en libert|[aâ]ne marron|caribou|cougar"),
    ("oiseau", r"h[eé]ron|aigrette|ibis|spatule|anhinga|canard|balbuzard|pygargue|urubu|milan|martin|paruline|cardina|moqueur|tourterelle|carouge|r[aâ]le|\bpics?\b|engoulevent|colibri|chouette|chev[eê]che|aigle|lagop[eè]de|corbeau|cassenoix|m[eé]sang|t[eé]tras|cincle|huard|gr[eè]be|butor|bihoreau|cormoran|foulque|bernache|sterne|go[eé]land|buse|busard|faucon|effraie|duc\b|colin|corneille|geai|hirondelle|moineau|martinet|pigeon|pluvier|maub[eè]che|b[eé]casse|p[eé]lican|mouette|hu[iî]trier|bec-en|fr[eé]gate|sturnelle|alouette|merle|grive|pie\b|pie-|dindon|vautour|cygne|grue|flamant|guillemot|macareux|g[eé]linotte|g[eé]ocoucou|roitelet|troglodyte|sittelle|tyran|quiscale"),
]
REGLES = {                      # habitat, groupe min-max, activité, rayon du territoire (m), groupes visés par km²
    "grand": ("terre", [1, 4], "aube_soir", 180, 1.0), "moyen": ("terre", [1, 3], "nuit", 90, 3.0),
    "oiseau": ("air", [1, 7], "jour", 140, 6.0), "poisson": ("eau", [3, 14], "toujours", 60, 5.0),
    "mer": ("eau", [1, 6], "toujours", 120, 1.5), "reptile": ("berge", [1, 2], "jour", 40, 2.5),
    "amphibien": ("berge", [3, 12], "nuit", 25, 3.0), "insecte": ("ambiance", [0, 0], "selon", 0, 0),
    "domestique": ("ferme", [1, 6], "jour", 25, 0),
}


def classer(nom):
    n = nom.lower()
    for c, motif in CLASSES:
        if re.search(motif, n):
            return c
    return "moyen"


def table_faune():
    noms = set()
    for f in (DONNEES / "profils").glob("*.json"):
        noms |= set(json.loads(f.read_text(encoding="utf-8"))["faune"])
    for z in lire("faune_campagne.json") if isinstance(lire("faune_campagne.json"), list) else [lire("faune_campagne.json")]:
        noms |= set(z["faune"])
    noms |= set(lire("recettes.json")["faune_iles"])
    ancien = json.loads(FAUNE.read_text(encoding="utf-8"))["especes"] if FAUNE.exists() else {}
    res = {}
    for nom in sorted(noms):
        if nom in ancien and ancien[nom].get("retouche"):
            res[nom] = ancien[nom]
            continue
        c = classer(nom)
        hab, groupe, act, rayon, densite = REGLES[c]
        res[nom] = {"classe": c, "habitat": hab, "groupe": groupe, "activite": act, "rayon_m": rayon, "par_km2": densite,
                    "vulnerable": c not in ("insecte",), "modele": None, "comportement": None}
    FAUNE.write_text(json.dumps({"note": "Classement fait par mots (tools/socle_vie.py --faune) : corriger ici et mettre \"retouche\": true. "
                                         "modele et comportement : à fournir (Unreal).", "especes": res}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    par = {}
    for e in res.values():
        par[e["classe"]] = par.get(e["classe"], 0) + 1
    print("espèces : %d (%s)" % (len(res), ", ".join("%s %d" % kv for kv in sorted(par.items()))))


class Vie:
    """s : le Socle de tools/socle_export.py (champs de la carte, plans des villages, poses)."""

    def __init__(self, s):
        self.s = s
        self.R = lire("recettes.json")
        if not FAUNE.exists():
            table_faune()
        self.especes = json.loads(FAUNE.read_text(encoding="utf-8"))["especes"]
        self.milieux = s.monde["milieux"]
        self.zones = {}
        for f in (DONNEES / "profils").glob("*.json"):
            d = json.loads(f.read_text(encoding="utf-8"))
            self.zones[d["zone"]] = d
        fc = lire("faune_campagne.json")
        self.campagne = fc["faune"] if isinstance(fc, dict) else fc[0]["faune"]
        self.arbre_bati = s.arbre_bati
        self._villages()
        esp = s.monde["especes"]
        self.arbres = cKDTree(s.veg[:, 1:3]) if len(s.veg) else None
        self.esp = esp

    # ------------------------------------------------------------- habitants, bêtes de ferme, passants
    def _villages(self):
        s = self.s
        self.gens, self.betes = [], []
        for ident in sorted(s.plans):
            plan, v = s.plans[ident], s.fiches.get(ident)
            if not v or not plan["maisons"]:
                continue
            rng = np.random.default_rng(graine("habitants " + ident))
            publics = {p[0]: (p[2], p[3]) for p in plan["publics"]}
            champs = [np.mean(q, axis=0) for _, q in plan["parcelles"]]
            metiers = v.get("metiers") or ["fermiers"]
            for k, m in enumerate(plan["maisons"]):
                x, y, ang = m[1], m[2], m[4]
                porte = [round(float(x + math.sin(ang) * (m[6] / 2 + 1.0)), 1), round(float(y - math.cos(ang) * (m[6] / 2 + 1.0)), 1)]
                foyer = "%s_%03d" % (ident, k)
                for a in range(int(rng.integers(1, 3))):
                    metier = metiers[int(rng.integers(len(metiers)))]
                    if publics and rng.random() < 0.35:
                        lieu = sorted(publics)[int(rng.integers(len(publics)))]
                        travail = [lieu, round(float(publics[lieu][0]), 1), round(float(publics[lieu][1]), 1)]
                    elif champs:
                        c = champs[int(rng.integers(len(champs)))]
                        travail = ["champ", round(float(c[0]), 1), round(float(c[1]), 1)]
                    else:
                        travail = ["maison", *porte]
                    self.gens.append({"id": "%s_a%d" % (foyer, a), "age": "adulte", "village": ident, "foyer": foyer, "chez": porte,
                                      "metier": metier, "travail": travail, "vulnerable": True, "ciblable": True, "vie": None, "blessure": None, "reaction": None})
                for e in range(int(rng.choice([0, 0, 1, 2, 3]))):
                    self.gens.append({"id": "%s_e%d" % (foyer, e), "age": "enfant", "village": ident, "foyer": foyer, "chez": porte,
                                      "vulnerable": False, "invulnerable": True, "ciblable": False, "vie": None, "blessure": None, "reaction": None})
            bas = v.get("betes") or []
            for i, nom in enumerate(bas):
                for g in range(1 + len(plan["maisons"]) // 12):
                    m = plan["maisons"][int(rng.integers(len(plan["maisons"])))]
                    a, r = rng.uniform(0, 6.283), rng.uniform(9, 22)
                    self.betes.append({"id": "%s_b%d_%d" % (ident, i, g), "espece": nom, "xy": [round(float(m[1] + r * math.cos(a)), 1), round(float(m[2] + r * math.sin(a)), 1)],
                                       "nombre": int(rng.integers(1, 6)), "rayon": 20, "activite": "jour", "domestique": True, "vulnerable": True, "ciblable": True,
                                       "vie": None, "blessure": None, "reaction": None})

    def passants(self, ident, boite, lignes):
        """Départs de passants le long des chemins du bloc : densité selon le rang de la voie."""
        rng = np.random.default_rng(graine("passants " + ident))
        par_km = {"route": 1.2, "rue": 2.0, "chemin": 0.5, "sentier": 0.15, "sente": 0.05}
        res = []
        for l in lignes:
            if l["genre"] not in par_km:
                continue
            p = np.array(l["pts"])
            long = float(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1).sum())
            for _ in range(rng.poisson(par_km[l["genre"]] * long / 1000.0)):
                k = int(rng.integers(len(p)))
                res.append({"xy": [round(float(p[k, 0]), 1), round(float(p[k, 1]), 1)], "voie": l["genre"],
                            "monture": str(rng.choice(["a_pied", "a_pied", "a_pied", "charrette", "cheval"])), "age": "adulte",
                            "vulnerable": True, "ciblable": True})
        return res

    # ------------------------------------------------------------- un bloc
    def champs(self, boite, rng, n):
        s = self.s
        x = rng.uniform(boite[0], boite[2], n)
        y = rng.uniform(boite[1], boite[3], n)
        return x, y

    def vegetation(self, ident, boite):
        s = self.s
        x0, y0, x1, y1 = boite
        ha = (x1 - x0) * (y1 - y0) / 1e4
        res = {}
        rng = np.random.default_rng(graine("plantes du bloc " + ident))
        gx, gy = np.meshgrid(np.linspace(x0 + 25, x1 - 25, 10), np.linspace(y0 + 25, y1 - 25, 10))
        i, j = s.gi(gx.ravel(), gy.ravel())
        i = np.clip(np.round(i).astype(int), 0, s.NY - 1)
        j = np.clip(np.round(j).astype(int), 0, s.NX - 1)
        presents = sorted({self.milieux[m] for m in s.milieu[i, j]})
        regles = [(m, r) for m in presents for r in self.R["vegetation"].get(m, [])]
        regles += [(None, r) for r in self.R["partout"]]
        for n_regle, (milieu, (espece, par_ha, o)) in enumerate(regles):
            rng = np.random.default_rng(graine("%s|%s|%s|%s" % (ident, milieu, espece, o.get("nom", n_regle))))
            groupe = o.get("bouquet", 1)
            nb = rng.poisson(par_ha * ha / groupe)
            if nb == 0:
                continue
            x, y = self.champs(boite, rng, nb)
            if groupe > 1:
                x = np.repeat(x, groupe) + rng.normal(0, 1.2 + groupe * 0.25, nb * groupe)
                y = np.repeat(y, groupe) + rng.normal(0, 1.2 + groupe * 0.25, nb * groupe)
            ech = rng.uniform(*o.get("ech", [0.7, 1.3]), len(x))
            cap = rng.uniform(0, 6.283, len(x))
            garde = (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
            if milieu is not None:
                i, j = s.gi(x, y)
                i = np.clip(np.round(i).astype(int), 0, s.NY - 1)
                j = np.clip(np.round(j).astype(int), 0, s.NX - 1)
                garde &= s.milieu[i, j] == self.milieux.index(milieu)
            mouille = s.lin(s.mouille, x, y) > 0.5
            dist = np.where(mouille, -1.0, s.lin(s.d_eau, x, y))
            if "eau" in o:
                if o["eau"][0] < 0:                                      # distance au rivage, côté eau
                    large = s.lin(s.d_terre, x, y)
                    dist = np.where(mouille, -large, dist)
                garde &= (dist >= o["eau"][0]) & (dist <= o["eau"][1])
            else:
                garde &= ~mouille
            if "pente" in o:
                p = s.lin(s.pente, x, y)
                garde &= (p >= o["pente"][0]) & (p <= o["pente"][1])
            h = s.brut(x, y)
            if "alt" in o:
                garde &= (h >= o["alt"][0]) & (h <= o["alt"][1])
            q = np.column_stack([x, y])
            garde &= ~s.dans_emprise(x, y)
            garde &= s.tous_chemins.query(q)[0] > 3.0
            garde &= self.arbre_bati.query(q)[0] > 9.0
            for _, culture, coins in s.parcelles:
                if coins[:, 0].max() < x0 or coins[:, 0].min() > x1 or coins[:, 1].max() < y0 or coins[:, 1].min() > y1:
                    continue
                c = coins[0]
                u, v = coins[1] - c, coins[3] - c
                lu, lv = np.linalg.norm(u), np.linalg.norm(v)
                a, b = (q - c) @ (u / lu), (q - c) @ (v / lv)
                garde &= ~((a > -1) & (a < lu + 1) & (b > -1) & (b < lv + 1))
            if not garde.any():
                continue
            x, y, h, mouille, ech, cap = x[garde], y[garde], h[garde], mouille[garde], ech[garde], cap[garde]
            z = np.where(mouille, s.lin(s.niveau, x, y), s.abaisse(h, x, y))
            res.setdefault(espece, []).extend(np.round(np.column_stack([x, y, z, cap, ech]), 2).tolist())
        return {k: sorted(v) for k, v in sorted(res.items())}

    def faune(self, ident, boite, zones):
        s = self.s
        rng = np.random.default_rng(graine("faune " + ident))
        noms = (self.zones.get(zones[0], {}).get("faune") if zones else None) or (self.R["faune_iles"] if 18 in zones else self.campagne)
        km2 = (boite[2] - boite[0]) * (boite[3] - boite[1]) / 1e6
        par = {}
        for n in noms:
            e = self.especes.get(n)
            if e and e["habitat"] not in ("ambiance", "ferme"):
                par.setdefault(e["classe"], []).append(n)
        res = []
        for classe in sorted(par):
            _, groupe, act, rayon, densite = REGLES[classe]
            for k in range(rng.poisson(densite * km2 * 4)):              # x4 : des groupes assez fréquents pour être croisés
                nom = par[classe][int(rng.integers(len(par[classe])))]
                e = self.especes[nom]
                x, y = self.champs(boite, rng, 60)
                mouille = s.lin(s.mouille, x, y) > 0.5
                if e["habitat"] == "eau":
                    ok = mouille
                elif e["habitat"] == "berge":
                    ok = ~mouille & (s.lin(s.d_eau, x, y) < 25)
                elif e["habitat"] == "air":
                    ok = np.ones(len(x), bool)
                else:
                    ok = ~mouille & (s.lin(s.pente, x, y) < 0.8) & (self.arbre_bati.query(np.column_stack([x, y]))[0] > 70)
                ok &= ~s.dans_emprise(x, y)
                if not ok.any():
                    continue
                i = int(np.flatnonzero(ok)[0])
                res.append({"id": "%s_f%d_%d" % (ident, len(res), k), "espece": nom, "classe": classe, "xy": [round(float(x[i]), 1), round(float(y[i]), 1)],
                            "nombre": int(rng.integers(e["groupe"][0], e["groupe"][1] + 1)), "rayon": e["rayon_m"], "activite": e["activite"],
                            "domestique": False, "vulnerable": e["vulnerable"], "ciblable": e["vulnerable"], "vie": None, "blessure": None, "reaction": None})
        return res

    def dans(self, liste, boite, cle="xy"):
        x0, y0, x1, y1 = boite
        return [g for g in liste if x0 <= g[cle][0] < x1 and y0 <= g[cle][1] < y1]

    def sons(self, ident, boite, poses):
        s = self.s
        x0, y0, x1, y1 = boite
        gx, gy = np.meshgrid(np.linspace(x0 + 25, x1 - 25, 10), np.linspace(y0 + 25, y1 - 25, 10))
        i, j = s.gi(gx.ravel(), gy.ravel())
        i = np.clip(np.round(i).astype(int), 0, s.NY - 1)
        j = np.clip(np.round(j).astype(int), 0, s.NX - 1)
        noms, compte = np.unique(s.milieu[i, j], return_counts=True)
        fond = {}
        for m, c in zip(noms, compte):
            for moment, l in self.R["sons"].get(self.milieux[m], {}).items():
                for son in l:
                    fond.setdefault(moment, {}).setdefault(son, 0)
                    fond[moment][son] = round(fond[moment][son] + c / 100.0, 2)
        sources = []
        for modele, (son, portee, quand) in sorted(self.R["sources_sonores"].items()):
            for p in poses.get(modele, []):
                sources.append({"son": son, "xyz": [p[0], p[1], p[2]], "portee": portee, "quand": quand})
        return {"fond": fond, "sources": sources}

    def lumieres(self, ident, boite, poses):
        rng = np.random.default_rng(graine("lumieres " + ident))
        L = self.R["lumieres"]
        res = []
        maisons = [m for m in ("maison", "shotgun", "cabane", "pilotis", "brique", "manoir", "commerce", "flottante") if m in poses]
        for m in maisons:
            for x, y, z, cap, lx, ly, h in poses[m]:
                if rng.random() < L["fenetre"]["part_des_maisons"]:
                    res.append(["fenetre", round(x + math.sin(cap) * (ly / 2 + 0.1), 2), round(y - math.cos(cap) * (ly / 2 + 0.1), 2), round(z + 1.7, 2)])
        for m, l in poses.items():
            if m.startswith("public_") and m != "public_puits":
                for x, y, z, cap, lx, ly, h in l:
                    res.append(["lanterne_publique", round(x + math.sin(cap) * (ly / 2 + 0.3), 2), round(y - math.cos(cap) * (ly / 2 + 0.3), 2), round(z + 2.6, 2)])
        for m in ("feu_de_camp", "phare"):
            for p in poses.get(m, []):
                res.append([m, p[0], p[1], round(p[2] + (0.6 if m == "feu_de_camp" else p[6] - 1.5), 2)])
        return res


if __name__ == "__main__":
    if "--faune" in sys.argv:
        table_faune()
    else:
        print(__doc__)
