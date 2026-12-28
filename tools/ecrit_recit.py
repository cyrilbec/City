"""Répliques d'ambiance de la rue -> unreal/VieuxCarre/Data/recit/chapitre1.json, avec contrôle.
L'histoire du jeu, « Les Dernières Peaux », est ailleurs (monde/histoire/) : rien d'elle ici.

python tools/ecrit_recit.py [--voix]        --voix : liste les répliques à enregistrer (identifiant, personnage, jeu, texte)

Une conversation est une suite de nœuds. n(nom, répliques, choix=[...] ou vers="...") ; ni choix ni vers : la conversation finit là.
Réplique : l(qui, texte, émotion, geste, indication de jeu) ; son identifiant est <conversation>_<nœud>_<rang>. Le texte est toujours affiché en sous-titre ;
le son est /Game/Recit/Voix/<identifiant>, s'il existe.
Choix : c(texte court, vers, si=[], sauf=[], une_fois=True, mini=0). `si`, `sauf` : souvenirs ; `mini` : n'apparaît qu'après ce nombre de sujets abordés ici.
Émotions et gestes : ceux du greffon VCDialogue (VCSuperposition.cpp, VCGesteDepuisId)."""
import json
import sys
from pathlib import Path

SORTIE = Path(__file__).resolve().parent.parent / "unreal" / "VieuxCarre" / "Data" / "recit" / "chapitre1.json"
GESTES = {"", "hoche_la_tete", "secoue_la_tete", "detourne_le_regard", "croise_les_bras", "montre_du_doigt", "soupire", "sourit", "rit", "signe_de_croix",
          "agite_les_clefs", "hausse_les_epaules", "se_retourne", "salut", "reflechit"}
QUI = {"camille": "Camille", "passant": "", "musicien": "Le musicien", "police": "La police"}
CONV = {}


def l(qui, texte, emotion="neutre", geste="", jeu=""):
    return {"id": "", "qui": qui, "texte": texte, "emotion": emotion, "geste": geste, "jeu": jeu}


def c(texte, vers, si=(), sauf=(), une_fois=True, mini=0):
    return {"texte": texte, "vers": vers, **({"si": list(si)} if si else {}), **({"sauf": list(sauf)} if sauf else {}), **({} if une_fois else {"une_fois": False}),
            **({"mini": mini} if mini else {})}


def n(nom, lignes, choix=(), vers=None, retenir=()):
    return nom, {"lignes": list(lignes), **({"choix": list(choix)} if choix else {}), **({"vers": vers} if vers else {}), **({"retenir": list(retenir)} if retenir else {})}


def conv(ident, *noeuds):
    for nom, d in noeuds:
        for k, r in enumerate(d["lignes"], 1):
            r["id"] = f"{ident}_{nom}_{k}"
    CONV[ident] = {"debut": noeuds[0][0], "noeuds": dict(noeuds)}


# ------------------------------------------------------------------ gens de la rue (E devant n'importe qui) ; « passant » n'est ni homme ni femme : les textes conviennent aux deux
conv("rue_1", n("debut", [l("passant", "Bonjour ! Vous cherchez quelque chose ?", "chaleureux", "sourit")],
                [c("Un bon endroit où manger ?", "manger"), c("C'est à vendre, par ici ?", "vendre"), c("Non, je me promène.", "promene")]),
     n("manger", [l("camille", "Un bon endroit où manger ?"), l("passant", "Suivez votre nez. S'il y a la queue et pas de nappe, c'est là.", "amuse", "rit")], [c("Merci !", "merci"), c("Vous êtes d'ici ?", "ici")]),
     n("vendre", [l("camille", "C'est à vendre, par ici ?"), l("passant", "Tout est à vendre, si on y met le prix. Des maisons entières changent de main, paraît-il.", "mefiant", "hausse_les_epaules")], [c("Et ceux qui y vivent ?", "vivent"), c("Merci.", "merci")]),
     n("vivent", [l("camille", "Et ceux qui y vivent ?"), l("passant", "Certains pleurent. D'autres signent en courant. Demandez à un toit qui fuit ce qu'il vaut.", "neutre", "reflechit")]),
     n("promene", [l("camille", "Non, je me promène."), l("passant", "Alors vous avez tout compris à cette ville.", "chaleureux", "hoche_la_tete")], [c("Vous êtes d'ici ?", "ici"), c("Bonne journée.", "merci")]),
     n("ici", [l("camille", "Vous êtes d'ici ?"), l("passant", "Depuis toujours. L'eau monte, on reste.", "neutre", "hausse_les_epaules")]),
     n("merci", [l("passant", "Bonne promenade !", "chaleureux", "salut")]))
conv("rue_2", n("debut", [l("passant", "Quelle chaleur. On se croirait déjà dans l'orage.", "neutre", "soupire")],
                [c("Un orage est annoncé ?", "ouragan"), c("Vous partirez ?", "partir"), c("Courage !", "courage")]),
     n("ouragan", [l("camille", "Un orage est annoncé ?", "inquiet"), l("passant", "Mes genoux disent que oui. Ils se trompent rarement, et jamais en ma faveur.", "amuse", "secoue_la_tete")], [c("Vous partirez ?", "partir"), c("Prenez soin de vous.", "courage")]),
     n("partir", [l("camille", "Vous partirez ?"), l("passant", "Partir ? Pour aller où ? J'ai mes volets, une lampe et des voisins.", "neutre", "hausse_les_epaules")],
       [c("Et si l'eau monte ?", "ou"), c("Bon courage.", "courage")]),
     n("ou", [l("camille", "Et si l'eau monte ?"), l("passant", "On monte avec elle, d'un étage. Avec le chat.", "chaleureux", "sourit")]),
     n("courage", [l("passant", "Restez à l'ombre !", "chaleureux", "salut")]))
conv("rue_3", n("debut", [l("passant", "Oui ? Je suis un peu en retard…", "neutre", "")],
                [c("Une seule question.", "question"), c("Je ne vous retiens pas.", "file")]),
     n("question", [l("camille", "Une seule question, promis."), l("passant", "Allez-y, mais vite.", "amuse", "hoche_la_tete")], [c("À quelle heure joue la fanfare ?", "fanfare"), c("Il y a une fête, ce soir ?", "fete")]),
     n("fanfare", [l("camille", "À quelle heure joue la fanfare ?"), l("passant", "Quand elle est réveillée. Et surveillez votre sac : on m'a pris le mien pendant un solo.", "amuse", "montre_du_doigt")]),
     n("fete", [l("camille", "Il y a une fête, ce soir ?"), l("passant", "Il y en a toujours une. Suivez le bruit, et laissez votre montre chez vous.", "chaleureux", "sourit")]),
     n("file", [l("passant", "C'est gentil. Bonne journée !", "chaleureux", "salut")]))
conv("rue_revu", n("debut", [l("passant", "Tiens, encore vous ! Vous vous plaisez ici ?", "chaleureux", "sourit")],
                   [c("Je me plais bien.", "oui"), c("Je ne sais pas encore.", "bof"), c("À bientôt !", "fin")]),
     n("oui", [l("camille", "Je me plais bien."), l("passant", "Attention : on vient pour une semaine, et on y vieillit.", "chaleureux", "hoche_la_tete")]),
     n("bof", [l("camille", "Je ne sais pas encore."), l("passant", "La ville non plus ne sait pas encore, pour vous.", "neutre", "hoche_la_tete")]),
     n("fin", [l("passant", "À bientôt !", "chaleureux", "salut")]))
conv("rue_musicien", n("debut", [l("musicien", "Une demande spéciale ? Je joue tout, sauf les airs tristes. Enfin… pas avant la nuit.", "amuse", "")],
                       [c("Un air triste, alors.", "triste"), c("Quelque chose de gai !", "gai"), c("Vous jouez ici tous les jours ?", "jours")]),
     n("triste", [l("camille", "Un air triste, alors."), l("musicien", "Il y en a un que je tiens de ma mère. Je ne le joue pas à n'importe qui.", "triste", "")]),
     n("gai", [l("camille", "Quelque chose de gai !", "amuse"), l("musicien", "Ça, c'est mon métier.", "chaleureux", "sourit")]),
     n("jours", [l("camille", "Vous jouez ici tous les jours ?"), l("musicien", "Tant que le trottoir est à l'ombre et que personne ne me chasse.", "amuse", "")]))
conv("rue_police", n("debut", [l("police", "Bonjour, madame. Tout va bien ?", "neutre", "")],
                     [c("Tout va bien, merci.", "bien"), c("Le quartier est-il sûr, la nuit ?", "nuit"), c("Vous cherchez quelqu'un ?", "cherche")]),
     n("bien", [l("camille", "Tout va bien, merci.", "neutre", "", "un peu trop aimable"), l("police", "Gardez votre sac devant vous. Bonne journée.", "neutre", "hoche_la_tete")]),
     n("nuit", [l("camille", "Le quartier est-il sûr, la nuit ?"), l("police", "Là où il y a de la musique, oui. Quand elle s'arrête, rentrez.", "neutre", "")]),
     n("cherche", [l("camille", "Vous cherchez quelqu'un ?"), l("police", "Un chapeau parti avec le vent, et son propriétaire derrière. Vous n'auriez rien vu ?", "mefiant", "reflechit")], [c("Non, désolée.", "menti"), c("Il est parti vers le fleuve.", "fleuve")]),
     n("menti", [l("camille", "Non, désolée."), l("police", "Il repassera. Ils repassent toujours.", "neutre", "soupire")]),
     n("fleuve", [l("camille", "Il est parti vers le fleuve.", "neutre"), l("police", "Alors il est perdu pour tout le monde. Merci quand même.", "chaleureux", "salut")]))

# Qui dit quoi dans la rue : première règle qui convient ; « revu » : on lui a déjà parlé.
RUE = [{"personnage": "Police", "conv": ["rue_police"]}, {"objet": ["saxophone", "trompette", "trombone", "soubassophone", "grosse_caisse", "caisse_claire", "banjo", "guitare", "violon", "accordeon",
                                                                    "clarinette", "washboard", "contrebasse"], "conv": ["rue_musicien"]},
       {"conv": ["rue_1", "rue_2", "rue_3"], "revu": ["rue_revu"]}]


# Héros masculin (réglage « Personnage » du menu, vc.personnage = 1) : mêmes répliques, « Rémy » ; le prénom est remplacé partout, les accords par cette table
# (texte écrit pour Camille -> texte pour Rémy). Le résultat va dans le champ « texte_h », seulement quand il diffère.
HOMME = "Rémy"
ACCORDS = {
    "Bonjour, madame. Tout va bien ?": "Bonjour, monsieur. Tout va bien ?",
    "Non, désolée.": "Non, désolé.",
}


def pour_homme():
    """Ajoute « texte_h » aux répliques et aux choix qui changent ; rend les accords de la table restés sans emploi."""
    pris = set()
    for v in CONV.values():
        for d in v["noeuds"].values():
            for x in list(d["lignes"]) + list(d.get("choix", [])):
                pris.add(x["texte"])
                h = ACCORDS.get(x["texte"], x["texte"]).replace("Camille", HOMME)
                if h != x["texte"]:
                    x["texte_h"] = h
    return [t for t in ACCORDS if t not in pris]


def controle():
    """Impasses, cibles inconnues, nœuds inaccessibles, identifiants en double, souvenirs attendus que rien n'écrit."""
    maux, vus, ecrits, attendus = [], {}, set(), set()
    for k, v in CONV.items():
        N = v["noeuds"]
        atteints, pile, fin = set(), [v["debut"]], False
        while pile:
            x = pile.pop()
            if x in atteints:
                continue
            if x not in N:
                maux.append(f"{k} : nœud inconnu {x}")
                continue
            atteints.add(x)
            d = N[x]
            ecrits |= set(d.get("retenir", ()))
            ch = d.get("choix", [])
            fin |= not ch and "vers" not in d
            if ch and "vers" in d:
                maux.append(f"{k}/{x} : choix et suite à la fois")
            if ch:
                surs = [y for y in ch if not y.get("si") and not y.get("sauf")]
                if len(surs) < 2:
                    maux.append(f"{k}/{x} : moins de deux choix toujours offerts")
                if len(ch) > 5:
                    maux.append(f"{k}/{x} : plus de cinq choix")
                if x == "sujets" and not any(y.get("une_fois") is False for y in ch):
                    maux.append(f"{k}/{x} : aucun choix permanent, impasse possible")
            for y in ch:
                attendus |= set(y.get("si", ())) | set(y.get("sauf", ()))
                if len(y["texte"]) > 52:
                    maux.append(f"{k}/{x} : choix trop long « {y['texte']} »")
            pile += [y["vers"] for y in ch] + ([d["vers"]] if "vers" in d else [])
        maux += [f"{k} : nœud jamais atteint {x}" for x in N if x not in atteints]
        if not fin:
            maux.append(f"{k} : ne finit jamais")
        if not any(d.get("choix") for d in N.values()):
            maux.append(f"{k} : aucun choix")
        for x, d in N.items():
            for r in d["lignes"]:
                if r["id"] in vus:
                    maux.append(f"identifiant en double {r['id']}")
                vus[r["id"]] = r
                if r["qui"] not in QUI or r["geste"] not in GESTES:
                    maux.append(f"{r['id']} : personnage ou geste inconnu")
                if len(r["texte"]) > 150:
                    maux.append(f"{r['id']} : sous-titre trop long ({len(r['texte'])} signes)")
    maux += [f"souvenir attendu que rien n'écrit : {x}" for x in attendus - ecrits]
    for r in RUE:
        maux += [f"rue : conversation inconnue {x}" for x in r["conv"] + r.get("revu", []) if x not in CONV]
    return maux, vus


if __name__ == "__main__":
    maux, vus = controle()
    maux += [f"accord sans réplique : {t}" for t in pour_homme()]
    if "--voix" in sys.argv:
        for r in vus.values():
            print(r["id"], r["qui"], r["jeu"], r["texte"], sep="\t")
    print(f"{len(CONV)} conversations, {len(vus)} répliques, {sum(len(r['texte'].split()) for r in vus.values())} mots, "
          f"{sum(len(d.get('choix', [])) for v in CONV.values() for d in v['noeuds'].values())} choix")
    for m in maux:
        print("DÉFAUT", m)
    if maux:
        sys.exit(1)
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps({"_note": "Écrit par tools/ecrit_recit.py : ne pas corriger à la main.", "noms": QUI, "nom_h": HOMME, "rue": RUE, "conversations": CONV}, ensure_ascii=False, indent=1), encoding="utf-8")
