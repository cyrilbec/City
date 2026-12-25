#!/usr/bin/env python3
"""Vérifie les histoires (unreal/VieuxCarre/Data/histoires/<id>/histoire.json) sans lancer Unreal.

    python tools/verif_histoires.py                 # toutes
    python tools/verif_histoires.py chien_qui_attend
    python tools/verif_histoires.py --chemins       # aussi les trajets contre les obstacles (niveau « ville »)

Code de retour 1 si une erreur est trouvée. Les types d'étape et leurs clés sont lus dans le C++ (VC_OBJECTIF).
"""
import argparse, json, math, re, sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
PROJET = RACINE / "unreal" / "VieuxCarre"
DOSSIER = PROJET / "Data" / "histoires"
SOURCES = PROJET / "Plugins"            # un type d'objectif peut venir de n'importe quel greffon (VCHistoires, VCCourse...)

EMOTIONS = {"neutre", "amuse", "chaleureux", "bougon", "mefiant", "trouble", "emu", "agace", "triste", "presse"}
GESTES = {"hoche_la_tete", "secoue_la_tete", "detourne_le_regard", "croise_les_bras", "montre_du_doigt",
          "soupire", "sourit", "rit", "signe_de_croix", "hausse_les_epaules", "se_retourne"}
HISTOIRE = {"titre", "ordre", "resume", "niveau", "duree", "genres", "debut", "depart", "decouverte", "compagnon",
            "masquer_rencontres", "noms", "acteurs", "voix_off", "etapes", "dialogues", "actes"}
COMMUNES = {"type", "niveau", "objectif", "moment", "meteo", "presents", "base", "entree", "retenir", "suite",
            "echec", "echec_texte", "reprise", "limite", "limite_nom"}
PRESENT = {"a", "vers", "cap", "anim", "regarde", "descente", "penche", "main", "os", "decale", "rot", "cache", "garder", "bord", "flot", "si", "sauf", "images"}
ACTION = {"t", "qui", "dit", "duree", "voix", "jeu", "jeu_tts", "emotion", "geste", "place", "cap", "va", "vitesse", "anim",
          "regarde", "tourne", "montre", "descente", "penche", "main", "os", "joueur", "son", "a", "volume",
          "portee", "retenir", "porter", "notifier", "bord", "flot", "eau", "chute", "si", "sauf", "images", "secoue"}
PLAN = {"duree", "de", "vers", "regarde", "regarde_fin", "champ", "champ_fin", "flou", "fondu", "actions", "hauteur", "lumiere", "expo", "noir", "si", "sauf", "images", "sobre"}
NIVEAUX = {"ville", "bayou", "garden"}
SPECIAUX = {"joueur", "narrateur", "camille", "compagnon", ""}


def objectifs():
    types = {}
    for f in SOURCES.glob("*/Source/**/*.cpp"):
        t = f.read_text(encoding="utf-8")
        for m in re.finditer(r'VC_OBJECTIF\("(\w+)",\s*\w+,\s*"([^"]*)",\s*"([^"]*)"\)', t):
            types[m[1]] = (set(m[2].split()), set(m[3].split()))
        for m in re.finditer(r'FVCInscriptionObjectif \w+\(TEXT\("(\w+)"\)', t):
            types[m[1]] = types.get("examiner", (set(), set()))
    return types


def actif(chemin):
    """/Game/X/Y -> le fichier existe-t-il dans Content ?"""
    p = PROJET / "Content" / chemin.split(".")[0][len("/Game/"):]
    return p.with_suffix(".uasset").exists() or p.with_suffix(".umap").exists()


class Verif:
    def __init__(self, dossier, types):
        self.d, self.id, self.types = dossier, dossier.name, types
        self.erreurs, self.avis = [], []
        self.conditions = set()
        self.clips = {p.stem.split("_", 2)[2] for p in (PROJET / "Content/Passants/Animations/M").glob("A_M_*.uasset")}

    def err(self, t): self.erreurs.append(t)
    def av(self, t): self.avis.append(t)

    def cles(self, ou, obj, permises):
        for k in obj:
            if k not in permises and not k.startswith("//"):
                self.av(f"{ou} : clé inconnue « {k} »")

    def texte(self, ou, t):
        for m in re.finditer(r"\{[^}]*\}?", t):
            if not re.fullmatch(r"\{[^{}|]*\|[^{}|]*\}|\{nom\}", m[0]):
                self.err(f"{ou} : accord mal formé « {m[0]} » (attendu {{féminin|masculin}} ou {{nom}})")

    def lire(self):
        f = self.d / "histoire.json"
        try:
            self.h = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            self.err(f"histoire.json illisible : {e}")
            return False
        return True

    def presents(self, nom, vus=()):
        e = self.etapes.get(nom, {})
        r = {}
        b = e.get("base")
        if b:
            if b in vus:
                self.err(f"{nom} : « base » en boucle")
            elif b in self.etapes:
                r = self.presents(b, (*vus, nom))
        for k, v in e.get("presents", {}).items():
            if isinstance(v, dict):
                r[k] = v
            else:
                r.pop(k, None)
        return r

    def ref(self, ou, qui, la):
        if qui in SPECIAUX:
            return
        if qui not in self.acteurs:
            self.err(f"{ou} : personnage inconnu « {qui} »")
        elif qui not in la:
            self.err(f"{ou} : « {qui} » n'est pas présent à cette étape (ajouter à « presents »)")

    def point(self, ou, v, la):
        if isinstance(v, str):
            self.ref(ou, v, la)
        elif isinstance(v, list) and len(v) >= 4 and isinstance(v[0], str):
            self.ref(ou, v[0], la)
        elif not (isinstance(v, list) and len(v) >= 3 and all(isinstance(x, (int, float)) for x in v[:3])):
            self.err(f"{ou} : lieu illisible {v!r} ([x, y, z] en cm, « acteur » ou [« acteur », devant, droite, haut])")
        elif abs(v[0]) > 2e5 or abs(v[1]) > 2e5:
            self.err(f"{ou} : lieu hors du monde {v}")

    def action(self, ou, a, la, cine=False):
        self.cles(ou, a, ACTION)
        self.conditions.update(a.get("si", []) + a.get("sauf", []))
        if "dit" in a:
            self.texte(ou, a["dit"])
            q = a.get("qui", "narrateur")
            if q not in SPECIAUX:
                self.ref(ou, q, set(self.acteurs))
                self.parlants.add(q)
            self.repliques += 1
            if not a.get("jeu"):
                self.sans_jeu += 1
            return
        q = a.get("qui")
        if q:
            self.ref(ou, q, la)
        for k in ("regarde", "tourne", "main"):
            if a.get(k):
                self.ref(f"{ou} {k}", a[k], la)
        for k in ("place", "joueur"):
            if k in a:
                self.point(f"{ou} {k}", a[k], la)
        for p in a.get("va", []):
            self.point(f"{ou} va", p, la)
        for k, permises, points in (("eau", {"a", "force", "duree", "rayon", "sang"}, ("a",)), ("chute", {"de", "vers", "cap", "bascule", "duree"}, ("de", "vers"))):
            if k in a:
                self.cles(f"{ou} {k}", a[k], permises)
                for c in points:
                    if c in a[k]:
                        self.point(f"{ou} {k}.{c}", a[k][c], la)
                    else:
                        self.err(f"{ou} : « {k} » sans « {c} »")
        if "anim" in a and q in self.acteurs:
            self.anim(ou, q, a["anim"])
        if str(a.get("son", "")).endswith(".wav"):
            if not (self.d / "sons" / a["son"]).exists() and not (PROJET / "Content" / "Sons" / a["son"]).exists():
                self.err(f"{ou} : son absent sons/{a['son']}")
        elif "son" in a and not actif(a["son"]):
            self.err(f"{ou} : son absent {a['son']}")

    def anim(self, ou, qui, clip):
        d = self.acteurs.get(qui, {})
        if d.get("genre", "personne") == "personne" and clip not in self.clips:
            self.err(f"{ou} : animation inconnue « {clip} »")
        if d.get("genre") == "bete" and clip not in {"assis", "assis_debout", "debout", "debout_assis", "flaire", "marche", "marche_flaire", "trot"}:
            self.err(f"{ou} : animation de bête inconnue « {clip} »")

    def verifier(self):
        if not self.lire():
            return
        h = self.h
        self.cles("histoire", h, HISTOIRE)
        for k in ("titre", "niveau", "debut", "etapes", "resume", "depart", "decouverte"):
            if k not in h:
                self.err(f"clé « {k} » manquante")
        self.etapes = h.get("etapes", {})
        self.acteurs = dict(h.get("acteurs", {}))
        if "compagnon" in h:
            self.acteurs.setdefault("compagnon", h["compagnon"])
        self.dialogues = h.get("dialogues", {})
        self.parlants, self.repliques, self.sans_jeu = set(), 0, 0
        niveau = h.get("niveau")
        if niveau not in NIVEAUX:
            self.err(f"niveau « {niveau} » (attendu : {', '.join(sorted(NIVEAUX))})")
        if h.get("debut") not in self.etapes:
            self.err("« debut » ne désigne aucune étape")

        for a, d in self.acteurs.items():
            g = d.get("genre", "personne")
            if g == "personne":
                c = d.get("corps", "")
                if not actif(f"/Game/Passants/Personnages/{c}/SKM_{c}_v0"):
                    self.err(f"acteur {a} : corps inconnu « {c} »")
                if d.get("sexe") not in ("F", "M"):
                    self.err(f"acteur {a} : « sexe » F ou M")
            elif g == "bete":
                e = d.get("espece", "")
                if not actif(f"/Game/Animaux/{e}/SK_{e}"):
                    self.err(f"acteur {a} : espèce inconnue « {e} »")
            elif g == "decor":
                for p in [d, *d.get("pieces", [])]:
                    if "mesh" in p and not actif(p["mesh"]):
                        self.err(f"acteur {a} : maillage absent {p['mesh']}")
            else:
                self.err(f"acteur {a} : genre « {g} »")

        for nom, d in (("decouverte", h.get("decouverte", {})),):
            la = set(d.get("presents", {}))
            if "a" in d:
                self.point(nom, d["a"], la)
            for k, v in d.get("presents", {}).items():
                self.cles(f"{nom}.{k}", v, PRESENT)
                self.ref(nom, k, la)

        rencontres = set()
        try:
            r = json.loads((PROJET / "Data/rencontres.json").read_text(encoding="utf-8"))
            rencontres = set(re.findall(r'"id"\s*:\s*"(\w+)"', json.dumps(r)))
        except Exception:
            pass
        for r in h.get("masquer_rencontres", []):
            if rencontres and r not in rencontres:
                self.av(f"masquer_rencontres : « {r} » introuvable dans rencontres.json")

        for k, x in enumerate(h.get("actes", [])):
            self.cles(f"acte {k + 1}", x, {"debut", "titre", "sous_titre", "n"})
            if x.get("debut") not in self.etapes:
                self.err(f"acte {k + 1} : « debut » inconnu « {x.get('debut')} »")
            if x.get("debut") in self.etapes and not self.etapes[x["debut"]].get("moment") and h.get("niveau") != "ville":
                self.av(f"acte {k + 1} : « {x['debut']} » sans « moment » : en reprenant l'acte, on le joue à l'heure du moment (souvent en plein jour)")
            if not x.get("titre"):
                self.err(f"acte {k + 1} : « titre » manquant")
            elif self.etapes.get(x.get("debut"), {}).get("titre"):
                self.av(f"acte {k + 1} : le cinéma de début d'acte a aussi un « titre » (le carton de l'acte suffit)")

        retenus = set()
        for nom, e in self.etapes.items():
            ou = f"étape {nom}"
            t = e.get("type")
            if t not in self.types:
                self.err(f"{ou} : type inconnu « {t} » (connus : {', '.join(sorted(self.types))})")
                continue
            requis, facultatifs = self.types[t]
            for k in requis - set(e):
                self.err(f"{ou} ({t}) : clé « {k} » manquante")
            self.cles(ou, e, COMMUNES | requis | facultatifs)
            if e.get("base") and e["base"] not in self.etapes:
                self.err(f"{ou} : base inconnue « {e['base']} »")
            la = set(self.presents(nom))
            if "compagnon" in h:
                la.add("compagnon")
            for k, v in e.get("presents", {}).items():
                if not isinstance(v, dict):
                    continue
                self.ref(ou, k, la)
                self.cles(f"{ou}.{k}", v, PRESENT)
                for c in ("a", "vers"):
                    if c in v:
                        self.point(f"{ou}.{k}", v[c], la)
                for c in ("main", "regarde"):
                    if v.get(c):
                        self.ref(f"{ou}.{k} {c}", v[c], la)
                if v.get("anim") and k in self.acteurs:
                    self.anim(f"{ou}.{k}", k, v["anim"])
            if t != "fin" and "suite" not in e:
                self.err(f"{ou} : pas de « suite »")
            if e.get("echec") and e["echec"] not in self.etapes:
                self.err(f"{ou} : « echec » désigne une étape inconnue")
            if t != "cinema" and t != "fin" and t != "scene" and not e.get("objectif"):
                self.av(f"{ou} : pas d'« objectif » affiché")
            for k in ("objectif", "echec_texte", "vu_texte", "invite", "texte"):
                if isinstance(e.get(k), str):
                    self.texte(f"{ou} {k}", e[k])
            for k in ("qui", "objet") if t != "rencontre" else ():
                if isinstance(e.get(k), str):
                    self.ref(f"{ou} {k}", e[k], la)
            for k in ("ou", "vers"):
                if k in e:
                    self.point(f"{ou} {k}", e[k], la)
            for k in ("chemin", "essai_chemin"):
                for p in e.get(k, []):
                    self.point(f"{ou} {k}", p, la)
            for a in e.get("entree", []) + e.get("actions", []):
                self.action(f"{ou} action", a, la, t == "cinema")
                if a.get("retenir"):
                    retenus.add(a["retenir"])
            for i, p in enumerate(e.get("pauses", [])):
                if not 0 <= p.get("i", -1) < len(e.get("chemin", [])):
                    self.err(f"{ou} : pause {i} hors du chemin")
                for a in p.get("actions", []):
                    self.action(f"{ou} pause {i}", a, la)
                if p.get("anim"):
                    self.anim(f"{ou} pause {i}", e.get("qui"), p["anim"])
            if "appel" in e:
                self.action(f"{ou} appel", e["appel"], la)
            if t == "cinema":
                duree = 0
                for i, p in enumerate(e.get("plans", [])):
                    self.cles(f"{ou} plan {i + 1}", p, PLAN)
                    self.conditions.update(p.get("si", []) + p.get("sauf", []))
                    if "sobre" in p:
                        self.cles(f"{ou} plan {i + 1} sobre", p["sobre"], PLAN - {"sobre", "si", "sauf", "images"})
                        for c in ("de", "vers", "regarde", "regarde_fin"):
                            if c in p["sobre"]:
                                self.point(f"{ou} plan {i + 1} sobre {c}", p["sobre"][c], la)
                        for a in p["sobre"].get("actions", []):
                            self.action(f"{ou} plan {i + 1} sobre", a, la, True)
                    for c in ("de", "regarde"):
                        if c not in p:
                            self.err(f"{ou} plan {i + 1} : « {c} » manquant")
                    for c in ("de", "vers", "regarde", "regarde_fin"):
                        if c in p:
                            self.point(f"{ou} plan {i + 1} {c}", p[c], la)
                    duree += p.get("duree", 6)
                    for a in p.get("actions", []):
                        self.action(f"{ou} plan {i + 1}", a, la, True)
                        if a.get("t", 0) >= p.get("duree", 6):
                            self.av(f"{ou} plan {i + 1} : action à {a['t']} s après la fin du plan")
                        if a.get("retenir"):
                            retenus.add(a["retenir"])
                if not 8 <= duree <= 90:
                    self.av(f"{ou} : scène de {duree} s (20 à 60 s recommandées)")
            if t in ("examiner", "chercher"):
                for o in e.get("objets", []):
                    self.cles(f"{ou} objet", o, {"a", "invite", "image", "titre", "texte", "retenir", "distance", "si", "sauf", "images"})
                    self.point(f"{ou} objet", o.get("a"), la)
                    for c in ("titre", "texte", "invite"):
                        self.texte(f"{ou} objet", o.get(c, ""))
                    if o.get("image") and not (self.d / "images" / o["image"]).exists():
                        self.err(f"{ou} : image absente images/{o['image']}")
                    if o.get("retenir"):
                        retenus.add(o["retenir"])
            if t == "rencontre" and rencontres and e.get("rencontre") not in rencontres:
                self.err(f"{ou} : rencontre inconnue « {e.get('rencontre')} »")
            if t == "parler":
                d = e.get("dialogue")
                if d not in self.dialogues:
                    self.err(f"{ou} : dialogue inconnu « {d} »")
            r = e.get("retenir")
            retenus.update([r] if isinstance(r, str) else (r or []))

        conditions = set()
        for nom, d in self.dialogues.items():
            ou = f"dialogue {nom}"
            noeuds = d.get("noeuds", {})
            if d.get("debut", "debut") not in noeuds:
                self.err(f"{ou} : « debut » introuvable")
            atteints, pile = set(), [d.get("debut", "debut")]
            while pile:
                n = pile.pop()
                if n in atteints or n not in noeuds:
                    continue
                atteints.add(n)
                x = noeuds[n]
                if "temps" in x and (not x.get("choix") or not x.get("sinon")):
                    self.err(f"{ou}.{n} : « temps » demande des « choix » et un « sinon »")
                for v in [x.get("vers"), x.get("sinon"), *[c.get("vers") for c in x.get("choix", [])]]:
                    if v:
                        if v not in noeuds:
                            self.err(f"{ou}.{n} : « vers » inconnu « {v} »")
                        pile.append(v)
            for n in set(noeuds) - atteints:
                self.err(f"{ou}.{n} : nœud jamais atteint")
            for n, x in noeuds.items():
                if not x.get("lignes") and not x.get("choix"):
                    self.err(f"{ou}.{n} : ni ligne ni choix")
                r = x.get("retenir")
                retenus.update([r] if isinstance(r, str) else (r or []))
                for l in x.get("lignes", []):
                    q, t = l.get("qui"), l.get("texte")
                    if not q or not t:
                        self.err(f"{ou}.{n} : réplique sans « qui » ou « texte »")
                        continue
                    if q not in self.acteurs and q not in SPECIAUX:
                        self.err(f"{ou}.{n} : qui parle ? « {q} »")
                    elif q not in SPECIAUX:
                        self.parlants.add(q)
                        if q not in h.get("noms", {}):
                            self.err(f"« noms » : pas de nom affiché pour « {q} »")
                    self.texte(f"{ou}.{n}", t)
                    self.texte(f"{ou}.{n}", l.get("texte_h", ""))
                    if l.get("emotion", "neutre") not in EMOTIONS:
                        self.av(f"{ou}.{n} : émotion « {l['emotion']} » sans effet (connues : {', '.join(sorted(EMOTIONS))})")
                    if l.get("geste") and l["geste"] not in GESTES:
                        self.av(f"{ou}.{n} : geste inconnu « {l['geste']} »")
                    self.conditions.update(l.get("si", []) + l.get("sauf", []))
                    self.repliques += 1
                    if not l.get("jeu"):
                        self.sans_jeu += 1
                for c in x.get("choix", []):
                    self.texte(f"{ou}.{n} choix", c.get("texte", ""))
                    conditions.update(c.get("si", []) + c.get("sauf", []))

        # enchaînement des étapes
        atteintes, pile = set(), [h.get("debut")]
        while pile:
            n = pile.pop()
            if n in atteintes or n not in self.etapes:
                continue
            atteintes.add(n)
            e = self.etapes[n]
            s = e.get("suite")
            cibles = []
            if isinstance(s, str):
                cibles = [s]
            elif isinstance(s, list):
                for c in s:
                    self.cles(f"étape {n} suite", c, {"si", "sauf", "issue", "moment", "pluie", "vers"})
                    cibles.append(c.get("vers"))
                    conditions.update(c.get("si", []) + c.get("sauf", []))
                if s and any(k in s[-1] for k in ("si", "sauf", "issue", "moment", "pluie")):
                    self.av(f"étape {n} : la dernière « suite » a une condition ; prévoir un cas par défaut")
            if e.get("echec"):
                cibles.append(e["echec"])
            for v in cibles:
                if v not in self.etapes:
                    self.err(f"étape {n} : « suite » inconnue « {v} »")
                pile.append(v)
        for n in set(self.etapes) - atteintes:
            self.err(f"étape {n} : inaccessible")
        if not any(self.etapes[n].get("type") == "fin" for n in atteintes):
            self.err("aucune étape « fin » atteignable")
        for c in conditions | self.conditions:
            if c.startswith(self.id + ".") and c not in retenus:
                self.err(f"souvenir « {c} » testé mais jamais retenu")
            if c.startswith("fini."):
                # « fini.<histoire> », « fini.<histoire>.fin.<fin> » ou « fini.<histoire>.<souvenir> »
                autre = c.split(".")[1]
                f = DOSSIER / autre / "histoire.json"
                reste = c[len("fini."):]
                if not f.exists():
                    self.av(f"« {c} » : pas d'histoire « {autre} »")
                elif reste != autre and ".fin." not in reste and f'"{reste}"' not in f.read_text(encoding="utf-8"):
                    self.av(f"« {c} » : « {reste} » n'est retenu nulle part dans « {autre} »")

        for q in self.parlants:
            d = self.acteurs.get(q, {})
            if d.get("genre", "personne") == "personne" and not d.get("voix"):
                self.av(f"acteur {q} : pas de description de « voix »")
        if self.sans_jeu:
            self.av(f"{self.sans_jeu} répliques sans indication de « jeu »")
        voix = len(list((self.d / "voix").glob("*.wav"))) if (self.d / "voix").is_dir() else 0
        self.bilan = f"{len(self.etapes)} étapes, {self.repliques} répliques, {voix} voix enregistrées"

    def chemins(self):
        """Trajets à pied contre les objets solides de la ville (niveau « ville » seulement)."""
        ville = RACINE / "out" / "vieux_carre"
        if self.h.get("niveau") != "ville" or not (ville / "unreal").is_dir():
            return
        sys.path.insert(0, str(PROJET.parent / "scripts"))
        from obstacles import Obstacles
        obs = Obstacles(str(ville / "unreal"), str(ville / "city.json"))
        for nom, e in self.etapes.items():
            pts = [p for p in e.get("chemin", []) if isinstance(p, list) and isinstance(p[0], (int, float))]
            for a, b in zip(pts, pts[1:]):
                ax, ay, bx, by = a[0] / 100, -a[1] / 100, b[0] / 100, -b[1] / 100
                n = int(math.dist((ax, ay), (bx, by)) / 0.25) + 1
                for k in range(n + 1):
                    x, y = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
                    if not obs.libre(x, y, a[2] / 100, 0.3):
                        self.av(f"étape {nom} : obstacle sur le chemin vers UE ({x * 100:.0f}, {-y * 100:.0f})")
                        break


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("histoires", nargs="*")
    a.add_argument("--chemins", action="store_true")
    a.add_argument("--dossier", default=str(DOSSIER))
    o = a.parse_args()
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8")
    types = objectifs()
    racine = Path(o.dossier)
    liste = [racine / n for n in o.histoires] or sorted(p for p in racine.iterdir() if p.is_dir())
    erreurs = 0
    for d in liste:
        v = Verif(d, types)
        v.verifier()
        if o.chemins and not v.erreurs:
            v.chemins()
        print(f"{d.name} : {getattr(v, 'bilan', '?')} — {len(v.erreurs)} erreur(s), {len(v.avis)} avis")
        for t in v.erreurs:
            print("  ERREUR ", t)
        for t in v.avis:
            print("  avis   ", t)
        erreurs += len(v.erreurs)
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
