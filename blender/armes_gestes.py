"""Catalogue des gestes du personnage, construit pour chaque arme à partir de son entrée du référentiel (catégorie, animations de l'arme,
pièces que les mains accompagnent). Python pur. Une arme ajoutée au référentiel reçoit ses gestes sans rien écrire ici.

    python blender/armes_gestes.py          # écrit data/armes/gestes.json et résume les gestes dans data/armes/referentiel.json"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import armes_gestes_outils as outils  # noqa: E402
import armes_gestes_trait as trait  # noqa: E402
import gestes as G  # noqa: E402
from gestes import IPS, ballant_d, ballant_g, corps, geste, objet, sur  # noqa: E402

POSTURES_TIR = (("", None), ("_accroupi", "accroupi"), ("_genou", "genou"), ("_couche", "couche"))


def son(fiche, role):
    return role if role in fiche["sons"] else None


def os_de(fiche):
    return {o["nom"] for o in fiche["os"]}


# ---------- poses de l'objet selon la famille ----------
SANS_EPAULE = {"lance_flammes"}             # à deux mains mais sans crosse : se tient et vise à la hanche


def poses(cat, ident=None, fiche=None):
    if ident in trait.A_CORDE and fiche:
        return trait.poses(fiche)
    if ident in outils.OUTILS and fiche:
        return outils.poses(fiche)
    if cat == "arme_d_epaule":
        p = {"vise": ("creux", (0, 0, 0), (0, 0, 0), "crosse"), "hanche": ("hanche_d", (.20, .06, .06), (3, 1, 0)),
                "bas": ("ventre", (.06, -.10, .02), (26, -30, 0)), "porte": ("poitrine", (.10, -.10, -.18), (50, 36, 0)),
                "manie": ("ventre", (.14, -.11, .12), (22, 14, 0)), "range": ("dos", (.02, -.14, -.22), (90, 66, 0)),
                "epaule": ("epaule_d", (.18, -.01, -.14), (180, 34, 0))}
        if ident == "arbalete":                 # l'arc à plat contre le dos, à hauteur d'épaules, sans le traverser
            p["range"] = ("dos", (-.06, -.10, -.34), (0, 70, 0))
        if ident in SANS_EPAULE:
            p["vise"] = p["hanche"]
        return p
    if cat == "arme_de_poing":
        return {"vise": ("oeil", (.42, -.02, 0), (0, 0, 0), "visee"), "hanche": ("hanche_d", (.27, .04, .09), (4, 2, 0)),
                "bas": ("hanche_d", (.24, .03, -.02), (8, -55, 0)), "porte": ("poitrine", (.20, -.10, -.08), (15, 55, 0)),
                "manie": ("poitrine", (.28, -.08, -.06), (28, 18, -20)), "range": ("hanche_d", (.01, -.035, -.06), (0, -82, 0)),
                "epaule": ("epaule_d", (.12, -.06, .02), (0, 75, 0))}
    garde = ("ventre", (.26, -.16, .02), (12, 28, 0))
    return {"vise": garde, "hanche": garde, "bas": ("cuisse_d", (.06, -.09, .08), (0, -65, 0)), "porte": ("hanche_d", (.16, -.05, .02), (8, 30, 0)),
            "manie": ("poitrine", (.28, -.08, -.10), (50, 20, 0)), "range": ("hanche_d", (.04, -.05, -.04), (0, -75, 0)),
            "epaule": ("epaule_d", (.14, -.05, -.02), (175, 40, 0))}


def P(t, pose, allure="doux", dpos=(0, 0, 0), drot=(0, 0, 0)):
    ancre, pos, rot = pose[:3]
    return objet(t, ancre, [a + b for a, b in zip(pos, dpos)], [a + b for a, b in zip(rot, drot)], pose[3] if len(pose) > 3 else None, allure)


class Tenue:
    """Les deux mains sur l'objet, selon la famille."""

    def __init__(self, fiche):
        self.cat = fiche["categorie"]
        self.outil = fiche["id"] in outils.DEUX_MAINS        # pelle, pioche, faux, rame : les deux mains au manche
        self.deux = self.cat == "arme_d_epaule" or self.outil
        self.poignee = fiche["id"] in trait.A_CORDE          # arc, lance-pierre : la droite les porte par la poignée, pas par la corde

    def droite(self, t, forme=None, **kw):
        if self.poignee:
            return sur(t, "main_gauche", "poignee_verticale_d", "ouverte" if forme == "ouverte" else "poing", **kw)
        prise = {"arme_de_poing": "pistolet", "arme_d_epaule": "crosse", "explosif": "pistolet"}.get(self.cat, "manche")
        defaut = {"arme_de_poing": "pontet", "arme_d_epaule": "pontet", "explosif": "boule"}.get(self.cat, "poing")
        return sur(t, "prise", kw.pop("prise", prise), forme or defaut, **kw)

    def gauche(self, t, **kw):
        if self.outil:
            return sur(t, "main_gauche", "manche", "poing", **kw)
        if self.cat == "arme_d_epaule":
            return sur(t, "main_gauche", "fut", "fut", **kw)
        if self.cat == "arme_de_poing":
            return sur(t, "prise", "soutien", "poignee", decalage=(.012, .022, -.02), **kw)
        return ballant_g(t)

    def les_deux(self, duree, forme=None, gauche=None):
        """Clés des mains restant en place pendant tout le geste."""
        g = self.deux if gauche is None else gauche
        return {"droite": [self.droite(0, forme), self.droite(duree, forme)],
                "gauche": [self.gauche(0), self.gauche(duree)] if g else [ballant_g(0), ballant_g(duree)]}


def transports(fiche):
    """Sortir, porter, ranger, poser, donner... : communs à tout ce qui se tient à la main."""
    cat, T, p = fiche["categorie"], Tenue(fiche), poses(fiche["categorie"], fiche["id"], fiche)
    long_ = cat == "arme_d_epaule" or fiche["id"] in outils.DEUX_MAINS
    leve = 2.15 if fiche["id"] in outils.OUTILS else 2.0          # se rendre : un manche long met plus de temps à être posé
    en_dos = fiche["id"] == "arc"                                   # le lance-pierre, lui, va à la ceinture
    rang = "dans le dos" if long_ or en_dos else "à la ceinture"
    lent = 1.35 if en_dos else 1.0                                  # l'arc est grand : le passer par-dessus l'épaule prend plus de temps
    degage, rentre = trait.sortie(fiche) if en_dos else (None, None)          # l'arc passe à côté du buste
    if long_:
        degage = [objet(.5, "epaule_d", (-.10, -.20, -.30), (60, 62, 0)), objet(.66, "epaule_d", (.16, -.17, -.26), (48, 45, 0))]
        rentre = [objet(.24, "epaule_d", (.16, -.17, -.26), (48, 45, 0)), objet(.42, "epaule_d", (-.10, -.20, -.30), (60, 62, 0))]
    if fiche["id"] == "arbalete":
        degage = [objet(.5, "epaule_d", (-.12, -.24, -.36), (20, 62, 0)), objet(.66, "epaule_d", (.16, -.19, -.28), (30, 45, 0))]
        rentre = [objet(.24, "epaule_d", (.16, -.19, -.28), (30, 45, 0)), objet(.42, "epaule_d", (-.12, -.24, -.36), (20, 62, 0))]
    out = [
        geste("repos", "Tenir au repos", "Idle", "transport", 4.0, boucle=True, haut_du_corps=True, respire=1.0, objet_=[P(0, p["bas"])], **T.les_deux(4.0)),
        geste("porter", "Porter en marchant", "Carry", "transport", 1.2, boucle=True, haut_du_corps=True, respire=.6,
              objet_=[P(0, p["porte"]), P(.3, p["porte"], dpos=(0, 0, -.012)), P(.6, p["porte"]), P(.9, p["porte"], dpos=(0, 0, -.012)), P(1.2, p["porte"])], **T.les_deux(1.2)),
        geste("courir", "Porter en courant", "Sprint carry", "transport", .7, boucle=True, haut_du_corps=True,
              objet_=[P(0, p["porte"], drot=(8, 0, 0)), P(.175, p["porte"], dpos=(.02, 0, -.04)), P(.35, p["porte"], drot=(-8, 0, 0)), P(.525, p["porte"], dpos=(.02, 0, -.04)), P(.7, p["porte"], drot=(8, 0, 0))],
              buste=[(0, 14, -8, 0), (.35, 14, 8, 0), (.7, 14, -8, 0)], **T.les_deux(.7)),
        geste("sortir", f"Sortir (rangée {rang})", "Draw", "transport", .9, haut_du_corps=True,
              objet_=[P(0, p["range"]), P(.33, p["range"])] + (degage or [P(.62, p["porte"], dpos=(-.06, -.06, .04))]) + [P(.9, p["bas"], "rebond")],
              droite=[ballant_d(0), T.droite(.33), T.droite(.9)], gauche=[ballant_g(0), ballant_g(.5), T.gauche(.85) if T.deux else ballant_g(.85)],
              tete=[(0, 0, 0, 0), (.25, -25, -12, 0), (.9, 0, 0, 0)], evenements=[(.33, "main_saisit_l_arme", son(fiche, "sortir"))]),
        geste("ranger", f"Ranger {rang}", "Holster", "transport", .9, haut_du_corps=True,
              objet_=[P(0, p["bas"])] + (rentre or [P(.28, p["porte"], dpos=(-.06, -.06, .04))]) + [P(.6, p["range"]), P(.9, p["range"])],
              droite=[T.droite(0), T.droite(.6), ballant_d(.9)], gauche=[T.gauche(0) if T.deux else ballant_g(0), ballant_g(.4), ballant_g(.9)],
              evenements=[(0, "debut", son(fiche, "ranger")), (.6, "arme_rangee", None)]),
        geste("porter_a_l_epaule", "Porter sur l'épaule", "Shoulder carry", "transport", 1.2, boucle=True, haut_du_corps=True, respire=.5,
              objet_=[P(0, p["epaule"])], droite=[T.droite(0, "poing"), T.droite(1.2, "poing")], gauche=[ballant_g(0), ballant_g(1.2)]),
    ]
    if not (long_ or fiche["id"] in ("hachette", "coupe_canne", "matraque") or (cat == "arme_contondante")):
        out.pop()                           # seules les armes longues et les outils se portent à l'épaule
    if T.poignee:                           # main derrière l'épaule : sans indication, le coude bascule d'une image à l'autre
        for g in out:
            if g["id"] in ("sortir", "ranger"):
                for k in g["droite"]:
                    k["coude"] = [.15, -.6, -1.0]
    if lent != 1.0:
        for g in out:
            if g["id"] in ("sortir", "ranger"):
                g["duree_s"] = round(g["duree_s"] * lent, 3)
                for c in ("objet", "droite", "gauche"):
                    g[c] = [{**k, "t": round(k["t"] * lent, 3)} for k in g[c]]
                for c in ("buste", "tete", "evenements"):
                    g[c] = [[round(k[0] * lent, 3), *k[1:]] for k in g[c]]
    sol = ("sol", (-.04, -.10, .075), (20, 0, 90))
    if T.poignee:                           # posé par la poignée, là où la main le prend
        sol = ("sol", (-.15, -.04, .08), sol[2], trait.prise(fiche))
    elif fiche["id"] == "fleche":
        sol = ("sol", (-.14, -.05, .06), sol[2])
    out += [
        geste("ramasser", "Ramasser au sol", "Pick up", "transport", 1.6, objet_=[P(0, sol), P(.75, sol), P(1.6, p["bas"])],
              postures=[(0, "debout"), (.65, "ramasse"), (.85, "ramasse"), (1.6, "debout")], droite=[ballant_d(0), T.droite(.72), T.droite(1.6)],
              gauche=[ballant_g(0), ballant_g(.9), T.gauche(1.4) if T.deux else ballant_g(1.4)], tete=[(0, 0, 0, 0), (.65, -6, -58, 0), (.85, -6, -58, 0), (1.6, 0, 0, 0)],
              evenements=[(.72, "main_saisit_l_arme", son(fiche, "sortir"))]),
        geste("poser", "Poser au sol", "Put down", "transport", 1.6, objet_=[P(0, p["bas"]), P(.85, sol), P(1.6, sol)],
              postures=[(0, "debout"), (.75, "ramasse"), (.95, "ramasse"), (1.6, "debout")], droite=[T.droite(0), T.droite(.9), ballant_d(1.5)],
              gauche=[T.gauche(0) if T.deux else ballant_g(0), ballant_g(.8), ballant_g(1.6)], tete=[(0, 0, 0, 0), (.75, -6, -58, 0), (.95, -6, -58, 0), (1.6, 0, 0, 0)],
              evenements=[(.88, "arme_au_sol", son(fiche, "chute"))]),
        geste("lacher", "Laisser tomber", "Drop", "transport", .7, objet_=[P(0, p["bas"]), P(.15, p["bas"]), P(.6, sol, "chute")],
              droite=[T.droite(0), T.droite(.14, "ouverte"), ballant_d(.6)], gauche=[T.gauche(0) if T.deux else ballant_g(0), ballant_g(.5)],
              evenements=[(.15, "arme_lachee", None), (.6, "arme_au_sol", son(fiche, "chute"))]),
    ]
    devant = ("poitrine", (.36, -.10, -.14), (80, 0, 0))
    out += [
        geste("donner", "Tendre à quelqu'un", "Hand over", "social", 1.6, objet_=[P(0, p["bas"]), P(.7, devant), P(1.1, devant), P(1.6, devant)],
              droite=[T.droite(0), T.droite(1.0), T.droite(1.12, "ouverte"), ballant_d(1.6)], gauche=[T.gauche(0) if T.deux else ballant_g(0), T.gauche(1.0) if T.deux else ballant_g(1.0), ballant_g(1.6)],
              evenements=[(1.05, "arme_remise", None)]),
        geste("recevoir", "Recevoir de quelqu'un", "Receive", "social", 1.2, objet_=[P(0, devant), P(.55, devant), P(1.2, p["bas"])],
              droite=[ballant_d(0), T.droite(.5), T.droite(1.2)], gauche=[ballant_g(0), T.gauche(.6) if T.deux else ballant_g(.6), T.gauche(1.2) if T.deux else ballant_g(1.2)],
              evenements=[(.5, "main_saisit_l_arme", son(fiche, "sortir"))]),
        geste("inspecter", "Examiner", "Inspect", "entretien", 3.6, haut_du_corps=True,
              objet_=[P(0, p["bas"]), P(.7, p["manie"], drot=(10, 0, 45)), P(1.5, p["manie"], drot=(10, 0, 45)), P(2.2, p["manie"], drot=(-5, 10, -70)),
                      P(2.9, p["manie"], drot=(-5, 10, -70)), P(3.6, p["bas"])],
              tete=[(0, 0, 0, 0), (.7, -8, -22, 8), (1.6, 4, -20, -6), (2.4, -8, -22, 6), (3.6, 0, 0, 0)], **T.les_deux(3.6, gauche=T.deux)),
        geste("essuyer", "Essuyer avec un chiffon", "Wipe down", "entretien", 2.8, objet_=[P(0, p["manie"] if T.deux or cat == "arme_de_poing" else ("poitrine", (.12, -.17, -.14), (82, 8, 0)))], respire=.3,
              droite=[T.droite(0), T.droite(2.8)],
              gauche=[sur(t_, pt, "dessus", "pince") for t_, pt in zip((0, .7, 1.4, 2.1, 2.8), (("main_gauche", [.16, 0, .06]) * 3 if T.deux else ("bouche", "prise") * 3 if cat == "arme_de_poing" else ([.17, 0, .18], [.15, 0, .34]) * 3 if fiche["id"] == "arc" else ([.182, 0, .07], [.182, 0, .02]) * 3 if T.poignee else ([.11, 0, .012], [.05, 0, .012]) * 3))],
              tete=[(0, -10, -22, 0)]),
        geste("se_rendre", "Poser l'arme et lever les mains", "Surrender", "social", 2.4, objet_=[P(0, p["bas"]), P(.9, sol), P(2.4, sol)],
              postures=[(0, "debout"), (.8, "ramasse"), (1.0, "ramasse"), (1.7, "debout")],
              droite=[T.droite(0), T.droite(.95), corps(leve, "tete", (.06, -.24, .02), (0, -.1, 1), (0, 1, 0), "ouverte"), corps(2.4, "tete", (.06, -.24, .02), (0, -.1, 1), (0, 1, 0), "ouverte")],
              gauche=[T.gauche(0) if T.deux else ballant_g(0), ballant_g(.8), corps(leve, "tete", (.06, .24, .02), (0, .1, 1), (0, -1, 0), "ouverte"), corps(2.4, "tete", (.06, .24, .02), (0, .1, 1), (0, -1, 0), "ouverte")],
              tete=[(0, 0, 0, 0), (.8, -6, -58, 0), (1.0, -6, -58, 0), (1.7, 0, 0, 0), (2.4, 0, 0, 0)],
              evenements=[(.92, "arme_au_sol", son(fiche, "chute")), (2.0, "mains_en_l_air", None)]),
        geste("franchir_l_eau", "Lever au-dessus de la tête (gué)", "Hold overhead while wading", "transport", 1.6, boucle=True, haut_du_corps=True, respire=1.0,
              objet_=[objet(0, "tete", (.16, -.16, .22), (65, 0, 0))], **T.les_deux(1.6, "poing")),
    ]
    for ident, fr, en, a, b in (("se_baisser", "S'accroupir", "Crouch down", "debout", "accroupi"), ("se_relever", "Se relever", "Stand up", "accroupi", "debout"),
                                ("se_mettre_a_genou", "Mettre un genou à terre", "Kneel", "debout", "genou"), ("se_coucher", "Se coucher", "Go prone", "accroupi", "couche"),
                                ("se_redresser", "Se redresser de la position couchée", "Get up from prone", "couche", "accroupi")):
        out.append(geste(ident, fr, en, "deplacement", .9, posture=a, objet_=[P(0, p["bas"]), P(.9, p["bas"])], postures=[(0, a), (.9, b)], **T.les_deux(.9)))
    return out


def par_la_bouche(fiche):
    """Fusil à baguette : on le recharge crosse au sol, canon dressé devant soi (à l'horizontale, la bouche est à un mètre des mains)."""
    return "baguette" in os_de(fiche) and fiche["categorie"] == "arme_d_epaule"


# par posture : (avance, hauteur de la prise, inclinaison du canon). Debout l'arme est droite contre soi ; plus bas, la crosse part en avant
# et le canon revient vers la poitrine (plus de 90°), sinon la baguette sortirait hors de portée au-dessus de la tête
BOUCHE_AU_SOL = {"debout": (-.31, .45, 84, 0), "genou": (.25, .30, 110, 0), "accroupi": (.25, .30, 110, 0), "couche": (.25, .30, 110, 0)}


Y_BOUCHE = .02


def recharger_par_la_bouche(fiche, ident, fr, en, pose, posture):
    a, T = fiche["animations"]["recharger"], Tenue(fiche)
    av = ap = .9
    d = av + a["duree_s"] + ap
    avance, haut, penche, tourne = BOUCHE_AU_SOL[posture]
    sol = ("sol", (avance, Y_BOUCHE, haut), (tourne, penche, 0))  # « sol » est déjà en avant de la main droite
    seg = next(x for x in a["mains_du_personnage"] if x["suit_os"] == "baguette")
    t0, t1 = av + seg["de_image"] / IPS, av + seg["a_image"] / IPS
    fut = lambda t: sur(t, "main_gauche", "fut", "fut", decalage=(.28, 0, 0))
    droite = [T.droite(0), corps(av - .2, "hanche_d", (.12, 0, -.02), (.3, .3, -1), (1, 0, 0), "pince"),
              sur(t0, "baguette", "cote_d", "pince", suit="recharger"), sur(t1, "baguette", "cote_d", "pince", suit="recharger"),
              corps(d - ap + .15, "hanche_d", (.16, -.02, .10), (.6, .2, -.7), (.3, 0, 1), "repos"), T.droite(d)]     # la poignée est encore trop basse
    gauche = [T.gauche(0), fut(av), fut(d - ap), T.gauche(d)]
    ev = [(round(av + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]
    for cles, ou in ((droite, (.3, -1.0, -.35)), (gauche, (-.1, .8, -.6))):
        for k in cles:
            k["coude"] = list(ou)
    kw = {}
    if posture == "couche":                     # impossible à plat ventre : on se met à genoux le temps de charger
        kw["postures"] = [(0, "couche"), (av, "genou"), (d - ap, "genou"), (d, "couche")]
    g = geste(ident, fr, en, "rechargement", d, posture=posture, objet_=[P(0, pose), P(av, sol), P(d - ap, sol), P(d, pose)], evenements=ev,
                 animation_objet=("recharger", av), tete=[(0, 0, 0, 0), (av, -8, -18, 0), (d - ap, -8, -18, 0), (d, 0, 0, 0)],
                 haut_du_corps=False, droite=droite, gauche=gauche, **kw)
    g["arme_posee"] = True
    return g


def manoeuvre(fiche, clip, ident, fr, en, pose, posture="debout", tient_droite=True, famille="rechargement"):
    """Une animation de l'arme jouée avec les mains : elles accompagnent les pièces citées par le référentiel, et vont chercher à la ceinture ce
    qui doit entrer dans l'arme."""
    if clip == "recharger" and par_la_bouche(fiche):
        return recharger_par_la_bouche(fiche, ident, fr, en, pose, posture)
    a, T = fiche["animations"][clip], Tenue(fiche)
    av, ap = .3, .35
    d = av + a["duree_s"] + ap
    mains = {"droite": [T.droite(0, "detente" if clip == "tir" else None)], "gauche": [T.gauche(0) if T.deux else ballant_g(0)]}
    besoin = [e["temps_s"] for e in a["evenements"] if e["son"] in ("cartouches", "chargeur_entre", "obus_entre", "obus_tube")]
    for seg in a.get("mains_du_personnage", []):
        cote, t0, t1 = seg["main"], av + seg["de_image"] / IPS, av + seg["a_image"] / IPS
        prise, forme = ("cote_d", "pince") if cote == "droite" else ("dessus", "pince")
        if seg["suit_os"] == "pompe":
            prise, forme = "fut", "fut"
        if seg["suit_os"] == "levier" and cote == "droite" and seg["a_image"] - seg["de_image"] > 8:
            prise, forme = "crosse", "poignee"
        mains[cote].append(sur(t0, seg["suit_os"], prise, forme, suit=clip))
        for tb in besoin:
            if t0 + .5 < av + tb < t1 + .3:
                mains[cote].append(corps(av + tb - .45, "hanche_g" if cote == "gauche" else "hanche_d", (.12, 0, -.02), (.3, -.3 if cote == "gauche" else .3, -1), (1, 0, 0), "pince"))
        mains[cote].append(sur(t1, seg["suit_os"], prise, forme, suit=clip))
    # une main qui n'a rien à suivre mais doit apporter les munitions
    if besoin and not a.get("mains_du_personnage"):
        tb = av + besoin[0]
        mains["gauche"] += [corps(max(.2, tb - .55), "hanche_g", (.12, 0, -.02), (.3, -.3, -1), (1, 0, 0), "pince"), sur(tb, "prise", "dessus", "pince", (.05, 0, .06))]
    mains["droite"].append(T.droite(d, "detente" if clip == "tir" else None))
    mains["gauche"].append(T.gauche(d) if T.deux else ballant_g(d))
    for cote in mains:
        mains[cote].sort(key=lambda k: k["t"])
    ev = [(round(av + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]
    tete = [(0, 0, 0, 0), (av, -6, -16, 0), (d - ap, -6, -16, 0), (d, 0, 0, 0)] if famille == "rechargement" else []
    return geste(ident, fr, en, famille, d, posture=posture, objet_=[P(0, pose)], evenements=ev, animation_objet=(clip, av), tete=tete,
                 haut_du_corps=posture == "debout", droite=mains["droite"], gauche=mains["gauche"])


def pose_de_rechargement(fiche, p, post):
    if post == "couche":
        return ("ventre", (.30, -.12, .0), (25, 8, 0))
    if "canons" in os_de(fiche) and fiche["categorie"] == "arme_d_epaule":      # les canons basculent vers le bas : on tient l'arme plus haut
        return ("ventre", (.14, -.11, .24), (26, 20, 0))
    return p["manie"]


def a_feu(fiche):
    cat, T, p = fiche["categorie"], Tenue(fiche), poses(fiche["categorie"], fiche["id"])
    long_ = cat == "arme_d_epaule"
    recul = min(1.0, fiche["jeu"].get("degats_0_100", 40) / 100.0 + (.25 if long_ else 0))
    clips = fiche["animations"]
    out = []
    tete_vise = (0, -6, 13) if long_ and fiche["id"] not in SANS_EPAULE else (0, 0, 0)     # joue sur la crosse
    t_tir = f"tir_{fiche['id']}" if False else None
    for suffixe, post in POSTURES_TIR:
        posture = post or ("en_garde" if long_ else "debout")
        quoi = "" if not post else f" ({G.NOMS_POSTURES[post][0]})"
        what = "" if not post else f" ({G.NOMS_POSTURES[post][1]})"
        hd = not post
        deux = long_ or post in ("genou", "couche", "accroupi")

        def G_(t):
            return T.gauche(t) if deux else ballant_g(t)

        bas = ("ventre", (.34, -.12, .02), (8, 0, 0)) if post == "couche" else p["bas"]

        def vise_tete(duree):
            return [(0, *tete_vise), (duree, *tete_vise)]
        out += [
            geste("viser" + suffixe, "Mettre en joue" + quoi, "Aim" + what, "combat", .55, posture=posture, haut_du_corps=hd, objet_=[P(0, bas), P(.55, p["vise"], "rebond")],
                  droite=[T.droite(0, "pontet"), T.droite(.55, "detente")], gauche=[T.gauche(0) if long_ else G_(0) if post == "couche" else ballant_g(0), G_(.55)], tete=[(0, 0, 0, 0), (.4, *tete_vise)]),
            geste("visee" + suffixe, "Tenir en joue" + quoi, "Aim idle" + what, "combat", 3.0, posture=posture, boucle=True, haut_du_corps=hd,
                  respire=1.4 if fiche["id"] == "fusil_antichar" and post == "genou" else .5,     # 16 kg à bout de bras : le tireur respire fort
                  objet_=[P(0, p["vise"])], droite=[T.droite(0, "detente"), T.droite(3, "detente")], gauche=[G_(0), G_(3)], tete=vise_tete(3)),
            geste("baisser" + suffixe, "Baisser l'arme" + quoi, "Lower" + what, "combat", .4, posture=posture, haut_du_corps=hd, objet_=[P(0, p["vise"]), P(.4, bas)],
                  droite=[T.droite(0, "detente"), T.droite(.4, "pontet")], gauche=[G_(0), T.gauche(.4) if long_ else G_(.4) if post == "couche" else ballant_g(.4)], tete=[(0, *tete_vise), (.4, 0, 0, 0)]),
        ]
        for clip, nom_c, fr_c, en_c in (("tir", "tirer", "Tirer", "Fire"), ("tir_second", "tirer_second_coup", "Tirer le second coup", "Fire second barrel")):
            if clip not in clips:
                continue
            a = clips[clip]
            coup = next((e["temps_s"] for e in a["evenements"] if e["son"] and e["son"].startswith("tir_")), .1)
            d = max(.55, coup + .45)
            kick = P(coup + .07, p["vise"], "sec", dpos=(-.025 - .045 * recul, 0, .006 + .016 * recul), drot=(0, 2 + 8 * recul * (1 if long_ else 1.6), 0))
            out.append(geste(nom_c + suffixe, fr_c + quoi, en_c + what, "combat", d, posture=posture, haut_du_corps=hd,
                             objet_=[P(0, p["vise"]), P(coup, p["vise"]), kick, P(d, p["vise"], "doux")],
                             droite=[T.droite(0, "detente"), T.droite(d, "detente")], gauche=[G_(0), G_(d)], tete=vise_tete(d),
                             buste=[(0, 0, 0, 0), (coup, 0, 0, 0), (coup + .09, -7 * recul, -5 * recul, 0), (d, 0, 0, 0)],
                             evenements=[(e["temps_s"], e["nom"], e["son"]) for e in a["evenements"]], animation_objet=(clip, 0)))
        out.append(geste("tirer_a_vide" + suffixe, "Clic à vide" + quoi, "Dry fire" + what, "combat", .6, posture=posture, haut_du_corps=hd,
                         objet_=[P(0, p["vise"])], droite=[T.droite(0, "detente"), T.droite(.6, "detente")], gauche=[G_(0), G_(.6)], tete=vise_tete(.6),
                         evenements=[(.1, "percuteur", son(fiche, "percussion_a_vide"))]))
        if "rearmer" in clips:
            out.append(manoeuvre(fiche, "rearmer", "rearmer_en_joue" + suffixe, "Réarmer sans quitter la cible" + quoi, "Cycle while aiming" + what, p["vise"], posture, famille="combat"))
        if "recharger" in clips:
            out.append(manoeuvre(fiche, "recharger", "recharger" + suffixe, "Recharger" + quoi, "Reload" + what,
                                 pose_de_rechargement(fiche, p, post), post or "debout"))
    # sans visée, à la hanche
    out += [
        geste("viser_hanche", "Braquer à la hanche", "Hip aim", "combat", 2.0, posture="en_garde", boucle=True, haut_du_corps=True, respire=.6,
              objet_=[P(0, p["hanche"])], droite=[T.droite(0, "detente"), T.droite(2, "detente")], gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(2) if long_ else ballant_g(2)]),
        geste("tirer_hanche", "Tirer à la hanche", "Hip fire", "combat", .55, posture="en_garde", haut_du_corps=True,
              objet_=[P(0, p["hanche"]), P(.1, p["hanche"]), P(.18, p["hanche"], "sec", dpos=(-.05 - .05 * recul, 0, .03 * recul), drot=(0, 6 + 18 * recul, 0)), P(.55, p["hanche"])],
              droite=[T.droite(0, "detente"), T.droite(.55, "detente")], gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(.55) if long_ else ballant_g(.55)],
              animation_objet=("tir", 0) if "tir" in clips else None, evenements=[(e["temps_s"], e["nom"], e["son"]) for e in clips.get("tir", {}).get("evenements", [])]),
    ]
    if "rearmer" in clips:
        out.append(manoeuvre(fiche, "rearmer", "rearmer", "Réarmer à la hanche", "Cycle", p["manie"], "debout"))
    for suffixe, fr, en, incl in (("_penche_gauche", "penché à gauche", "lean left", -20), ("_penche_droite", "penché à droite", "lean right", 24)):
        out.append(geste("viser" + suffixe, f"Viser {fr} (à couvert)", f"Aim, {en}", "combat", 1.0, posture="en_garde", objet_=[P(0, p["bas"]), P(.5, p["vise"]), P(1.0, p["vise"])],
                         droite=[T.droite(0, "pontet"), T.droite(1, "detente")], gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(1) if long_ else ballant_g(1)],
                         buste=[(0, 0, 0, 0), (.5, 0, 0, incl), (1, 0, 0, incl)], tete=[(0, 0, 0, 0), (.5, *tete_vise), (1, *tete_vise)]))
    out += [
        geste("tirer_par_dessus", "Se lever à couvert et viser", "Pop up and aim", "combat", 1.2, posture="accroupi", objet_=[P(0, p["porte"]), P(.55, p["vise"]), P(1.2, p["vise"])],
              postures=[(0, "accroupi"), (.55, "en_garde")], droite=[T.droite(0, "pontet"), T.droite(1.2, "detente")],
              gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(1.2) if long_ else ballant_g(1.2)], tete=[(0, 0, 0, 0), (.55, *tete_vise)]),
        geste("tirer_a_l_aveugle", "Tirer à l'aveugle par-dessus un abri", "Blind fire", "combat", 1.2, posture="accroupi",
              objet_=[P(0, p["porte"]), objet(.5, "tete", (.30, -.12, .24), (0, -4, 0)), objet(1.2, "tete", (.30, -.12, .24), (0, -4, 0))],
              droite=[T.droite(0, "detente"), T.droite(1.2, "detente")], gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(1.2) if long_ else ballant_g(1.2)],
              tete=[(0, 0, 0, 0), (.5, 0, 12, 0)]),
        geste("menacer", "Tenir en respect", "Hold at gunpoint", "social", 2.4, posture="en_garde", boucle=True, respire=1.0,
              objet_=[P(0, p["vise"], dpos=(0, 0, -.05), drot=(0, -3, 0)), P(1.2, p["vise"], dpos=(0, .02, -.04), drot=(5, -3, 0)), P(2.4, p["vise"], dpos=(0, 0, -.05), drot=(0, -3, 0))],
              droite=[T.droite(0, "detente"), T.droite(2.4, "detente")], gauche=[T.gauche(0) if long_ else ballant_g(0), T.gauche(2.4) if long_ else ballant_g(2.4)]),
        geste("enrayage", "Débloquer l'arme enrayée", "Clear a jam", "rechargement", 2.0, haut_du_corps=True,
              objet_=[P(0, p["vise"]), P(.35, p["manie"], drot=(0, 0, 35)), P(1.5, p["manie"], drot=(0, 0, 35)), P(2.0, p["bas"])],
              droite=[T.droite(0, "detente"), T.droite(2, "pontet")],
              gauche=[T.gauche(0) if long_ else ballant_g(0), sur(.45, "prise", "dessus", "pince", (.06, .02, .06)), sur(.65, "prise", "dessus", "pince", (.0, .02, .06), allure="sec"),
                      sur(.85, "prise", "dessus", "plate", (.06, .02, .05)), sur(1.0, "prise", "dessus", "plate", (.06, .02, .03), allure="sec"), sur(1.4, "prise", "dessus", "pince", (.06, .02, .06)),
                      T.gauche(2.0) if long_ else ballant_g(2.0)],
              tete=[(0, 0, 0, 0), (.4, -8, -20, 0), (1.6, -8, -20, 0), (2, 0, 0, 0)], evenements=[(.35, "enrayage_constate", None), (.65, "piece_liberee", son(fiche, "percussion_a_vide")), (1.6, "pret", None)]),
    ]
    if long_:
        out.append(geste("coup_de_crosse", "Coup de crosse", "Butt strike", "corps_a_corps", .8, posture="en_garde",
                         objet_=[P(0, p["porte"]), objet(.28, "ventre", (.06, -.17, .06), (10, 62, 0)), objet(.46, "poitrine", (.24, -.15, .02), (0, 118, 0), allure="sec"), P(.85, p["porte"])],
                         buste=[(0, 0, 0, 0), (.28, 0, -22, 0), (.44, 10, 24, 0), (.8, 0, 0, 0)], evenements=[(.3, "elan", son(fiche, "sortir")), (.44, "impact", None)], **T.les_deux(.8, "poing")))
        if "baionnette" in os_de(fiche):
            out.append(geste("estoc_baionnette", "Coup de baïonnette", "Bayonet thrust", "corps_a_corps", .9, posture="en_garde",
                             objet_=[P(0, p["hanche"]), P(.3, p["hanche"], dpos=(-.16, -.02, .04)), P(.45, p["hanche"], "sec", dpos=(.28, .02, .12)), P(.9, p["hanche"])],
                             buste=[(0, 0, 0, 0), (.3, -4, -16, 0), (.45, 16, 14, 0), (.9, 0, 0, 0)], evenements=[(.45, "impact", None)], **T.les_deux(.9, "poing")))
    else:
        out.append(geste("coup_de_crosse", "Frapper avec l'arme", "Pistol whip", "corps_a_corps", .7, posture="en_garde",
                         objet_=[P(0, p["bas"]), objet(.25, "epaule_d", (.0, -.14, .10), (-20, 70, 60)), objet(.4, "poitrine", (.44, .0, -.04), (25, -10, 70), allure="sec"), P(.7, p["bas"])],
                         droite=[T.droite(0, "poignee"), T.droite(.7, "poignee")], gauche=[ballant_g(0), ballant_g(.7)], buste=[(0, 0, 0, 0), (.25, 0, -20, 0), (.4, 8, 22, 0), (.7, 0, 0, 0)],
                         evenements=[(.4, "impact", None)]))
    for clip in clips:                      # animations propres à une arme (bipied, etc.)
        if clip not in ("tir", "tir_second", "rearmer", "recharger"):
            pose = ("hanche_d", (.16, .0, .10), (68, 8, 0)) if clip == "deployer" else p["manie"]          # le bipied, au bout du canon, vient à la main gauche
            out.append(manoeuvre(fiche, clip, clip, f"Manœuvrer : {clip}", f"Operate: {clip}", pose, famille="rechargement"))
    return out


# ---------- lames et outils ----------
def _frappe(fiche, ident, fr, en, cles, t_coup, buste=(), famille="corps_a_corps", posture="en_garde", prise="manche", retour=None):
    """Une frappe : garde -> clés (t, ancre, pos, rot, allure) -> garde."""
    p = poses(fiche["categorie"], fiche["id"])
    lent = 1.45
    cles = [(c[0] * lent, *c[1:]) for c in cles]
    buste = [(b[0] * lent, *b[1:]) for b in buste]
    t_coup *= lent
    d = cles[-1][0] + .35
    T = Tenue(fiche)
    elan = cles[0][0]
    poids = [(0, posture), (elan, "arme_d_elan"), (t_coup, "fente"), (d, posture)] if posture == "en_garde" else ()      # le poids passe d'une jambe à l'autre
    return geste(ident, fr, en, famille, d, posture=posture, postures=poids,
                 objet_=[P(0, retour or p["vise"])] + [objet(c[0], c[1], c[2], c[3], allure=c[4] if len(c) > 4 else "doux") for c in cles] + [P(d, retour or p["vise"])],
                 droite=[T.droite(0, prise=prise), T.droite(d, prise=prise)],
                 gauche=[corps(0, "poitrine", (.22, .18, -.08), (.7, -.3, .5), (0, -.3, 1), "repos"), corps(d, "poitrine", (.22, .18, -.08), (.7, -.3, .5), (0, -.3, 1), "repos")],
                 buste=list(buste), evenements=[(max(0, t_coup - .12), "elan", son(fiche, "coup_dans_le_vide")), (t_coup, "fenetre_d_impact", None)])


def au_contact(fiche):
    p = poses(fiche["categorie"], fiche["id"])
    T = Tenue(fiche)
    ident = fiche["id"]
    lourd = fiche["categorie"] == "arme_contondante" or ident in ("coupe_canne",)
    k = 1.35 if lourd else 1.0
    tour = lambda a, b: [(0, 0, 0, 0), (.2 * k, 0, a, 0), (.36 * k, 8, b, 0), (.6 * k + .3, 0, 0, 0)]
    out = [
        geste("garde", "En garde", "Guard", "combat", 2.4, posture="en_garde", boucle=True, respire=1.0, objet_=[P(0, p["vise"])],
              droite=[T.droite(0), T.droite(2.4)], gauche=[corps(0, "poitrine", (.22, .18, -.08), (.7, -.3, .5), (0, -.3, 1), "repos"), corps(2.4, "poitrine", (.22, .18, -.08), (.7, -.3, .5), (0, -.3, 1), "repos")]),
        _frappe(fiche, "taille_droite", "Coup de droite à gauche", "Forehand slash", [(.22 * k, "epaule_d", (.04, -.16, .02), (-75, 25, 70)), (.36 * k, "poitrine", (.42, -.05, -.10), (5, -5, 75), "sec"), (.52 * k, "ventre", (.26, .16, .02), (80, -20, 80))], .36 * k, tour(-24, 24)),
        _frappe(fiche, "revers", "Revers", "Backhand", [(.22 * k, "epaule_g", (.16, .0, -.02), (80, 25, -70)), (.36 * k, "poitrine", (.42, -.10, -.10), (0, -5, -75), "sec"), (.52 * k, "hanche_d", (.18, -.18, .08), (-70, -15, -70))], .36 * k, tour(20, -22)),
        _frappe(fiche, "coup_de_haut", "Coup de haut en bas", "Overhead", [(.26 * k, "tete", (.02, -.20, .14), (0, 118, 0)), (.42 * k, "poitrine", (.46, -.10, -.06), (0, -10, 0), "sec"), (.56 * k, "ventre", (.32, -.12, -.06), (0, -55, 0))], .42 * k, [(0, 0, 0, 0), (.26 * k, -10, -12, 0), (.45 * k, 24, 8, 0), (.56 * k + .3, 0, 0, 0)]),
        _frappe(fiche, "coup_de_bas", "Coup remontant", "Rising strike", [(.22 * k, "cuisse_d", (.02, -.14, .06), (0, -60, 0)), (.38 * k, "poitrine", (.42, -.10, .02), (0, 45, 0), "sec"), (.52 * k, "epaule_d", (.22, -.08, .10), (0, 80, 0))], .38 * k, tour(-18, 14)),
        geste("parer_haut", "Parer au-dessus de la tête", "High block", "corps_a_corps", .9, posture="en_garde", objet_=[P(0, p["vise"]), objet(.18, "tete", (.34, .02, .06), (80, 8, 0), allure="sec"), objet(.6, "tete", (.34, .02, .06), (80, 8, 0)), P(.9, p["vise"])],
              droite=[T.droite(0), T.droite(.9)], gauche=[ballant_g(0), corps(.18, "tete", (.30, .20, .06), (0, -1, .2), (1, 0, 0), "plate"), corps(.6, "tete", (.30, .20, .06), (0, -1, .2), (1, 0, 0), "plate"), ballant_g(.9)], evenements=[(.18, "parade_ouverte", None), (.6, "parade_fermee", None)]),
        geste("parer_devant", "Parer devant soi", "Mid block", "corps_a_corps", .8, posture="en_garde", objet_=[P(0, p["vise"]), objet(.15, "poitrine", (.34, -.14, -.04), (70, 25, 0), allure="sec"), objet(.55, "poitrine", (.34, -.14, -.04), (70, 25, 0)), P(.8, p["vise"])],
              droite=[T.droite(0), T.droite(.8)], gauche=[ballant_g(0), ballant_g(.8)], evenements=[(.15, "parade_ouverte", None), (.55, "parade_fermee", None)]),
        _frappe(fiche, "lancer", "Lancer", "Throw", [(.34, "tete", (-.08, -.22, .06), (0, 128, 0)), (.50, "epaule_d", (.50, -.06, .02), (0, -5, 0), "sec"), (.70, "ventre", (.34, .02, .02), (10, -50, 0))], .50, [(0, 0, 0, 0), (.34, -8, -28, 0), (.52, 18, 18, 0), (1.0, 0, 0, 0)]),
    ]
    jet = out[-1]
    jet["evenements"] = [[.44, "elan", son(fiche, "coup_dans_le_vide")], [.65, "arme_lachee", None]]
    jet["objet"] = jet["objet"][:3] + [objet(jet["duree_s"], "epaule_d", (.50, -.06, .02), (0, -5, 0))]
    jet["droite"] = [T.droite(0), T.droite(.64), corps(.88, "ventre", (.34, .02, .02), (.5, .5, -.7), (0, 0, 1), "ouverte"), ballant_d(jet["duree_s"])]
    if ident not in ("rasoir",):
        out.append(_frappe(fiche, "estoc", "Coup d'estoc", "Thrust", [(.22, "hanche_d", (.02, -.04, .12), (0, 4, 0)), (.34, "poitrine", (.55, -.08, -.14), (0, 0, 0), "sec"), (.46, "poitrine", (.40, -.10, -.14), (0, 0, 0))], .34,
                           [(0, 0, 0, 0), (.22, 0, -18, 0), (.34, 14, 16, 0), (.76, 0, 0, 0)]))
    if fiche["categorie"] == "arme_blanche":
        out.append(_frappe(fiche, "frappe_lame_en_bas", "Frappe la lame vers le bas", "Reverse grip stab", [(.26, "tete", (.06, -.20, .08), (0, 55, 0)), (.40, "poitrine", (.40, -.06, -.14), (0, -20, 0), "sec")], .40, tour(-16, 18), prise="manche_inverse"))
    if ident == "couteau_tranchee":
        out.append(_frappe(fiche, "coup_de_poing_arme", "Coup de poing avec la garde", "Knuckle punch", [(.20, "epaule_d", (.08, -.14, -.10), (90, 0, 0)), (.32, "poitrine", (.55, -.04, -.02), (90, 0, 0), "sec")], .32, tour(-22, 20)))
    if ident in ("hachette", "coupe_canne"):
        out.append(geste("couper", "Couper (bois, canne)", "Chop", "travail", 1.2, posture="en_garde", boucle=True,
                         objet_=[P(0, p["vise"]), objet(.5, "epaule_d", (.04, -.12, .14), (-10, 100, 0)), objet(.72, "ventre", (.44, -.06, -.10), (10, -35, 0), allure="sec"), objet(.85, "ventre", (.44, -.06, -.10), (10, -35, 0)), P(1.2, p["vise"])],
                         droite=[T.droite(0), T.droite(1.2)], gauche=[ballant_g(0), ballant_g(1.2)], buste=[(0, 0, 0, 0), (.5, -6, -14, 0), (.72, 30, 8, 0), (1.2, 0, 0, 0)],
                         evenements=[(.6, "elan", son(fiche, "coup_dans_le_vide")), (.72, "impact", son(fiche, "impact_bois"))]))
    for clip, fr, en in (("ouvrir", "Ouvrir la lame", "Open blade"), ("fermer", "Fermer la lame", "Close blade")):
        if clip in fiche["animations"]:
            a = fiche["animations"][clip]
            d = a["duree_s"] + .4
            out.append(geste(clip, fr, en, "entretien", d, haut_du_corps=True, objet_=[P(0, p["manie"])], droite=[T.droite(0), T.droite(d)],
                             gauche=[sur(0, "bouche", "dessus", "pince", (-.07, .06, .02)), sur(.2, "bouche", "dessus", "pince", (-.015, 0, .012)), sur(d - .1, "bouche", "dessus", "pince", (-.015, 0, .012)), sur(d, "bouche", "dessus", "pince", (-.07, .06, .02))],
                             tete=[(0, 0, 0, 0), (.2, -8, -20, 0), (d, 0, 0, 0)], animation_objet=(clip, .2), evenements=[(round(.2 + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]))
    if fiche["categorie"] == "arme_blanche":
        out.append(geste("depecer", "Dépecer un gibier", "Skin game", "travail", 1.8, posture="genou", boucle=True,
                         objet_=[objet(0, "sol", (-.02, -.02, .40), (30, -30, 40)), objet(.55, "sol", (.12, .08, .34), (55, -34, 40)), objet(.9, "sol", (.13, .12, .36), (62, -28, 55)), objet(1.8, "sol", (-.02, -.02, .40), (30, -30, 40))],
                         droite=[T.droite(0), T.droite(1.8)], gauche=[corps(0, "sol", (.10, .24, .38), (1, -.2, -.3), (0, -1, 0), "pince"), corps(1.8, "sol", (.10, .24, .38), (1, -.2, -.3), (0, -1, 0), "pince")],
                         buste=[(0, 50, -4, 0), (.55, 58, 6, 0), (1.8, 50, -4, 0)], tete=[(0, 0, -36, 0)]))
    return out


# ---------- grenades et jets ----------
def a_lancer(fiche):
    p = {"bas": ("poitrine", (.24, -.12, -.10), (0, 0, 0))}
    T = Tenue(fiche)
    goupille = "goupille" if "goupille" in os_de(fiche) else [0, 0, .11]
    out = []
    if "degoupiller" in fiche["animations"]:
        a = fiche["animations"]["degoupiller"]
        d = a["duree_s"] + .5
        out.append(geste("degoupiller", "Dégoupiller", "Pull the pin", "combat", d, haut_du_corps=True, objet_=[P(0, p["bas"])], droite=[T.droite(0), T.droite(d)],
                         gauche=[ballant_g(0), sur(.3, goupille, "dessus", "pince"), sur(.3 + a["duree_s"], goupille, "dessus", "pince", (0, .09, .02), allure="sec"), ballant_g(d)],
                         animation_objet=("degoupiller", .3), evenements=[(round(.3 + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]))
    for suffixe, post in POSTURES_TIR:
        quoi = "" if not post else f" ({G.NOMS_POSTURES[post][0]})"
        what = "" if not post else f" ({G.NOMS_POSTURES[post][1]})"
        out.append(geste("lancer" + suffixe, "Lancer par-dessus l'épaule" + quoi, "Overarm throw" + what, "combat", 1.1, posture=post or "en_garde",
                         objet_=[P(0, p["bas"]), objet(.45, "epaule_d", (-.30, -.14, .02), (0, 35, 0)), objet(.65, "tete", (.36, -.20, .14), (0, -20, 0), allure="sec"), objet(1.1, "tete", (.36, -.20, .14), (0, -20, 0))],
                         droite=[T.droite(0), T.droite(.64), corps(.85, "ventre", (.34, .02, -.02), (.5, .5, -.7), (0, 0, 1), "ouverte"), ballant_d(1.1)],
                         gauche=[ballant_g(0), corps(.45, "poitrine", (.55, .18, .06), (1, 0, 0), (0, 0, 1), "plate"), corps(.7, "hanche_g", (.05, .08, 0), (0, 0, -1), (1, 0, 0), "repos"), ballant_g(1.1)],
                         buste=[(0, 0, 0, 0), (.45, -10, -30, 0), (.68, 20, 22, 0), (1.1, 0, 0, 0)], evenements=[(.66, "grenade_lachee", son(fiche, "coup_dans_le_vide")), (.66, "cuillere", None)]))
    for ident, fr, en, posture, depart, arrivee in (("lancer_par_dessous", "Lancer par en dessous", "Underhand lob", "en_garde", ("cuisse_d", (-.30, -.08, .08), (0, -20, 0)), ("hanche_d", (.48, -.02, .06), (0, 10, 0))),
                                                    ("faire_rouler", "Faire rouler au sol", "Roll", "penche", ("cuisse_d", (-.10, -.06, .02), (0, 0, 0)), ("sol", (.06, -.02, .12), (0, 0, 0)))):
        out.append(geste(ident, fr, en, "combat", 1.0, posture=posture, objet_=[P(0, p["bas"]), objet(.4, *depart), objet(.62, *arrivee, allure="sec"), objet(1.0, *arrivee)],
                         droite=[T.droite(0), T.droite(.61), corps(.8, "ventre", (.4, -.1, -.05), (1, 0, 0), (0, 0, 1), "ouverte"), ballant_d(1.0)], gauche=[ballant_g(0), ballant_g(1.0)],
                         buste=[(0, 0, 0, 0), (.4, 6, -22, 0), (.62, 16, 16, 0), (1.0, 0, 0, 0)], evenements=[(.62, "grenade_lachee", None)]))
    out.append(geste("attendre_apres_degoupillage", "Tenir dégoupillée, cuillère serrée", "Cook", "combat", 1.6, posture="en_garde", boucle=True, respire=1.0,
                     objet_=[objet(0, "epaule_d", (.12, -.10, -.04), (0, 10, 0))], droite=[T.droite(0, "poing"), T.droite(1.6, "poing")], gauche=[ballant_g(0), ballant_g(1.6)]))
    return out


# ---------- armes de position ----------
def de_position(fiche):
    # pour ces pièces, `main_droite` est à l'origine, au sol : les deux mains se placent autour de `main_gauche`, seule prise réelle
    mg = next(o["pivot"]["m"] for o in fiche["os"] if o["nom"] == "main_gauche")
    pd, pg = [mg[0], mg[1] - .09, mg[2]], [mg[0], mg[1] + .03, mg[2]]
    posture = "genou" if mg[2] < .75 else "accroupi"
    ici = ("monde", (.30 - mg[0], -mg[1] - .02, 0), (0, 0, 0))
    d_ = lambda t: sur(t, pd, "poignee_verticale_d", "poignee")
    g_ = lambda t: sur(t, pg, "poignee_verticale_g", "poignee")
    clips = fiche["animations"]
    tenue = lambda d: {"droite": [d_(0), d_(d)], "gauche": [g_(0), g_(d)]}
    regard = [(0, 0, -8, 0)]
    out = [
        geste("servir", "En place à la pièce", "Man the weapon", "combat", 3.0, posture=posture, boucle=True, respire=.6, objet_=[P(0, ici)], tete=regard, **tenue(3.0)),
        geste("prendre_position", "Se mettre à la pièce", "Take position", "transport", 1.4, posture="debout", objet_=[P(0, ici)], postures=[(0, "debout"), (1.0, posture)],
              droite=[ballant_d(0), d_(1.2), d_(1.4)], gauche=[ballant_g(0), g_(1.2), g_(1.4)]),
        geste("quitter_la_piece", "Quitter la pièce", "Leave position", "transport", 1.2, posture=posture, objet_=[P(0, ici)], postures=[(0, posture), (1.0, "debout")],
              droite=[d_(0), ballant_d(.7), ballant_d(1.2)], gauche=[g_(0), ballant_g(.7), ballant_g(1.2)]),
        geste("se_boucher_les_oreilles", "Se boucher les oreilles", "Cover ears", "combat", 2.0, posture=posture, boucle=True, objet_=[P(0, ici)],
              droite=[corps(0, "tete", (.0, -.11, .06), (-.2, .2, 1), (1, 0, 0), "plate"), corps(2, "tete", (.0, -.11, .06), (-.2, .2, 1), (1, 0, 0), "plate")],
              gauche=[corps(0, "tete", (.0, .11, .06), (-.2, -.2, 1), (1, 0, 0), "plate"), corps(2, "tete", (.0, .11, .06), (-.2, -.2, 1), (1, 0, 0), "plate")], tete=[(0, 20, -18, 0)]),
    ]
    for clip, a in clips.items():
        av = .3
        d = av + a["duree_s"] + .35
        noms = {"tir": ("tirer", "Tirer", "Fire", "combat"), "recharger": ("recharger", "Recharger", "Reload", "rechargement"), "balayer": ("balayer", "Balayer", "Traverse", "combat"),
                "rouler": ("pousser", "Pousser la pièce", "Push", "transport"), "pointer": ("pointer", "Pointer", "Lay", "combat")}
        ident, fr, en, famille = noms.get(clip, (clip, clip, clip, "combat"))
        if clip == "recharger" and any(e["son"] == "obus_tube" for e in a["evenements"]):
            lache = av + next(e["temps_s"] for e in a["evenements"] if e["son"] == "obus_tube")
            d = lache + 1.0
            prise_obus = lambda t: corps(t, "sol", (.06, -.30, .38), (.4, .3, -1), (1, 0, 0), "boule")
            out.append(geste(ident, fr, en, famille, d, posture="accroupi", objet_=[P(0, ici)], animation_objet=(clip, av), tete=regard,
                             droite=[d_(0), prise_obus(max(.45, lache - .75)), sur(lache - .08, "bouche", "dessus", "boule", (0, -.02, .12)), sur(lache + .1, "bouche", "dessus", "ouverte", (0, -.06, .10)), d_(d)],
                             gauche=[g_(0), g_(d)], buste=[(0, 0, 0, 0), (max(.45, lache - .75), 26, -18, 0), (lache - .08, -4, 0, 0), (lache + .25, 14, 14, 0), (d, 0, 0, 0)],
                             evenements=[(round(av + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]))
            continue
        mains = {"droite": [d_(0)], "gauche": [g_(0)]}
        obus = next((e["temps_s"] for e in a["evenements"] if e["son"] == "obus_entre"), None)     # un canon : culasse, obus, culasse
        for seg in a.get("mains_du_personnage", []):
            c = seg["main"]
            if c == "gauche" and obus is not None:
                culasse = lambda t: sur(t, seg["suit_os"], "culasse_g", "pince", suit=clip)
                ouverte = next(e["temps_s"] for e in a["evenements"] if e["son"] == "culasse_canon_ouvre")
                # l'obus est pris des mains du second servant, à hauteur de poitrine : pas d'aller-retour au sol en un sixième de seconde
                mains[c] += [culasse(av), culasse(av + ouverte), corps(av + (ouverte + obus) / 2, "poitrine", (.16, .28, -.22), (1, -.15, .1), (0, -.3, 1), "boule"),
                             sur(av + obus, [-.62, 0, .975], "culasse_g", "boule"), culasse(av + seg["a_image"] / IPS - .33), culasse(av + seg["a_image"] / IPS)]
                for k in mains[c][1:]:                              # le coude gauche tombe, il ne part pas à l'horizontale
                    k["coude"] = [-.3, .55, -.8]
                continue
            for im in (seg["de_image"], seg["a_image"]):
                mains[c].append(sur(av + im / IPS, seg["suit_os"], "cote_d" if c == "droite" else "dessus", "pince", suit=clip))
        besoin = [e["temps_s"] for e in a["evenements"] if e["son"] in ("cartouches", "chargeur_entre", "obus_entre", "obus_tube")]
        for tb in besoin[:1] if obus is None else []:
            mains["gauche"].append(corps(max(.15, av + tb - .5), "sol", (.10, .34, .14), (.3, -.3, -1), (1, 0, 0), "pince"))
            mains["gauche"].append(sur(av + tb, "bouche" if any(e["son"] == "obus_tube" for e in a["evenements"]) else pg, "dessus", "pince"))
        mains["droite"].append(d_(d))
        mains["gauche"].append(g_(d))
        for c in mains:
            mains[c].sort(key=lambda k: k["t"])
        buste = [(0, 0, 0, 0), (d / 2, 6, 0, 0), (d, 0, 0, 0)] if clip == "rouler" else []
        pst = "accroupi" if any(e["son"] == "obus_tube" for e in a["evenements"]) else posture      # la bouche du mortier est haute
        out.append(geste(ident, fr, en, famille, d, posture=pst, objet_=[P(0, ici)], animation_objet=(clip, av), tete=regard, buste=buste, droite=mains["droite"], gauche=mains["gauche"],
                         evenements=[(round(av + e["temps_s"], 3), e["nom"], e["son"]) for e in a["evenements"]]))
    # le second servant : apporter et tendre les munitions
    charge = ("sol", (.20, .0, .18), (0, 0, 0))
    out.append(geste("servant_porter_munitions", "Second servant : apporter les munitions", "Loader carries ammunition", "rechargement", 2.2, objet_=[P(0, ici)],
                     postures=[(0, "accroupi"), (.7, "accroupi"), (1.6, "genou")],
                     droite=[corps(0, "sol", (.24, -.16, .16), (.6, .3, -.7), (0, 1, 0), "boule"), corps(.7, "sol", (.24, -.16, .16), (.6, .3, -.7), (0, 1, 0), "boule"), corps(1.6, "poitrine", (.34, -.12, -.14), (1, .2, 0), (0, 0, 1), "boule"), corps(2.2, "poitrine", (.48, -.10, -.10), (1, .1, 0), (0, 0, 1), "boule")],
                     gauche=[corps(0, "sol", (.24, .16, .16), (.6, -.3, -.7), (0, -1, 0), "boule"), corps(.7, "sol", (.24, .16, .16), (.6, -.3, -.7), (0, -1, 0), "boule"), corps(1.6, "poitrine", (.34, .12, -.14), (1, -.2, 0), (0, 0, 1), "boule"), corps(2.2, "poitrine", (.48, .10, -.10), (1, -.1, 0), (0, 0, 1), "boule")],
                     evenements=[(.6, "munition_saisie", None), (2.1, "munition_tendue", None)]))
    out[-1]["sans_objet"] = True            # le second servant ne touche pas la pièce : la caler à l'écart
    return out


def gestes_arme(fiche):
    """Tous les gestes d'une arme (entrée du référentiel de base ou d'une variante reconstituée)."""
    cat = fiche["categorie"]
    if fiche["id"] in outils.DEUX_MAINS:
        liste = outils.deux_mains(fiche, transports(fiche))
    elif fiche["id"] in outils.SOUPLES:
        liste = outils.souples(fiche, transports(fiche))
    elif fiche["id"] in trait.A_CORDE:
        liste = trait.a_corde(fiche, transports(fiche))
    elif fiche["id"] == "arbalete":
        # elle s'épaule comme une arme longue : ses gestes sont calculés comme tels, avec un recul faible
        long_ = {**fiche, "categorie": "arme_d_epaule", "jeu": {**fiche["jeu"], "degats_0_100": 10}, "animations": {"tir": fiche["animations"]["tirer"]}}
        liste = trait.arbalete(fiche, transports(long_), a_feu(long_), Tenue(long_), poses("arme_d_epaule", "arbalete"))
    elif fiche["id"] == "fleche":
        liste = transports(fiche)             # la munition : ses gestes de tir sont ceux de l'arc, qui la montre
    elif cat == "arme_de_position":
        liste = de_position(fiche)
    elif cat in ("arme_de_poing", "arme_d_epaule"):
        liste = transports(fiche) + a_feu(fiche)
    elif cat == "explosif":
        liste = transports(fiche) + a_lancer(fiche)
    else:
        liste = transports(fiche) + au_contact(fiche)
    for g in liste:
        g["action"] = f"{fiche['id']}__{g['id']}"
    return liste


def ecrire():
    racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dossier = os.path.join(racine, "data", "armes")
    with open(os.path.join(dossier, "referentiel.json"), encoding="utf-8") as fh:
        ref = json.load(fh)
    tout = {}
    for nom, fiche in ref["armes"].items():
        liste = gestes_arme(fiche)
        tout[nom] = liste
        fiche["gestes"] = [{"id": g["id"], "nom": g["nom"], "famille": g["famille"], "posture": g["posture"], "duree_s": g["duree_s"], "boucle": g["boucle"],
                            "haut_du_corps": g["haut_du_corps"], "action": g["action"], "animation_arme": g.get("animation_objet"),
                            "evenements": [{"t_s": e[0], "nom": e[1], "son": e[2]} for e in g["evenements"]]} for g in liste]
        fiche["tenue"].pop("animations_personnage_a_creer", None)
    ref["gestes"] = {"donnees": "data/armes/gestes.json (trajets complets de l'objet et des mains)", "format": "docs/GESTES.md",
                     "fabrication": "blender/gestes_animer.py", "variantes": "mêmes gestes que `variante_de` : les points de prise sont relus sur la variante"}
    with open(os.path.join(dossier, "referentiel.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(ref, fh, ensure_ascii=False, indent=1)
    entete = {"version": 1, "format": "docs/GESTES.md", "images_par_seconde": IPS, "postures": G.POSTURES, "mains": G.MAINS, "prises": G.PRISES, "ancres": G.ANCRES,
              "squelettes": G.SQUELETTES}
    with open(os.path.join(dossier, "gestes.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({**entete, "nombre": sum(map(len, tout.values())), "armes": tout}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"gestes : {len(tout)} armes, {sum(map(len, tout.values()))} gestes")


if __name__ == "__main__":
    ecrire()
