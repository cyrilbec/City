"""Fiches des oiseaux percheurs : proportions (fractions de L), allure et robes (couleurs sRGB peintes d'après les zones du corps).

c : s (le long du corps, croupion négatif, poitrine positive), k (vers le dos), y, th (0 = dos, 180 = ventre),
hx, hy, hz (autour du centre du crâne, en rayons de tête, hx vers le bec), dh (distance), oeil (distance à l'oeil en rayons d'oeil).
"""
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

import commun as C

L_ = C.lisse
mel = C.melange


def aplat(c, coul):
    return np.tile(np.asarray(coul, float), (c["n"], 1))


def zone(rgb, coul, masque):
    return mel(rgb, coul, masque)


def tete(c):
    return L_(1.45, 1.15, c["dh"])


def raies(c, pas=.026, seuil=.25, g=0):
    """Stries le long du corps (dos brun rayé)."""
    a = np.arctan2(c["y"], np.maximum(c["k"], -.05) + .10) * .12
    v = np.sin(a / pas * np.pi * 2 + 1.7 * np.sin(c["s"] * 41 + g) + g)
    w = np.sin(c["s"] * 150 + 5 * np.sin(a * 300) + g)
    return L_(seuil, seuil + .3, v) * L_(-.75, -.2, w)


@dataclass
class Robe:
    corps: Callable
    plume: dict
    bec_base: tuple
    bec_bout: tuple
    patte: tuple
    iris: tuple = (.20, .09, .05)
    paupiere: tuple = (.45, .40, .36)
    tour_oeil: tuple = (.16, .13, .12)
    crete: tuple = (.70, .08, .07)


def plumes_unies(base, **k):
    noms = ["prim", "sec", "tert", "couvg", "couvm", "rectc", "recte", "sous"]
    res = {n: dict(base=base) for n in noms}
    for n, v in k.items():
        res[n] = v
    return res


# ------------------------------------------------------------------ cardinal rouge (mâle)
def corps_cardinal(c):
    rgb = aplat(c, (.67, .065, .048))
    rgb = zone(rgb, (.52, .10, .09), L_(75, 40, c["th"]) * L_(.20, .06, c["s"]))       # dos plus terne
    rgb = zone(rgb, (.76, .15, .085), L_(70, 120, c["th"]) * L_(-.10, .08, c["s"]))     # poitrine vive
    rgb = zone(rgb, (.66, .14, .12), L_(.0, -.16, c["s"]) * L_(100, 140, c["th"]))
    t = tete(c)
    rgb = zone(rgb, (.72, .07, .048), t)
    # masque noir : autour de la base du bec, jusqu'aux yeux, et la bavette
    face = L_(.30, .55, c["hx"]) * L_(.48, .26, c["hz"]) * L_(-1.05, -.75, c["hz"])
    bavette = L_(.05, .35, c["hx"]) * L_(-.25, -.50, c["hz"]) * L_(.78, .55, c["hy"]) * L_(-1.55, -1.25, c["hz"])
    rgb = zone(rgb, (.035, .022, .022), np.maximum(face, bavette) * L_(1.9, 1.6, c["dh"]))
    return rgb


CARDINAL = Robe(corps_cardinal, {
    "prim": dict(base=(.42, .10, .09), bord=(.70, .13, .09), interne=(.26, .12, .11), rachis=(.20, .05, .04)),
    "sec": dict(base=(.50, .10, .09), bord=(.74, .14, .09), interne=(.32, .12, .11)),
    "tert": dict(base=(.54, .12, .11), bord=(.72, .16, .12)),
    "couvg": dict(base=(.55, .10, .09), bord=(.72, .12, .08)),
    "couvm": dict(base=(.68, .08, .07)),
    "rectc": dict(base=(.60, .08, .07), rachis=(.28, .04, .04)),
    "recte": dict(base=(.56, .08, .07), bord=(.70, .10, .07), rachis=(.28, .04, .04)),
    "sous": dict(base=(.62, .22, .18)),
}, (.95, .42, .13), (.80, .22, .10), (.40, .27, .23), paupiere=(.10, .06, .06), tour_oeil=(.04, .025, .025))


# ------------------------------------------------------------------ geai bleu
def corps_geai(c):
    rgb = aplat(c, (.35, .50, .74))
    rgb = zone(rgb, (.44, .50, .66), L_(30, 75, c["th"]) * L_(.02, .14, c["s"]))
    rgb = zone(rgb, (.79, .79, .80), L_(78, 105, c["th"]))                                # ventre gris pâle
    rgb = zone(rgb, (.90, .90, .91), L_(115, 150, c["th"]) * L_(-.02, -.12, c["s"]))
    rgb = zone(rgb, (.23, .38, .68), L_(70, 45, c["th"]) * L_(-.10, -.16, c["s"]))      # croupion
    t = tete(c)
    face = aplat(c, (.90, .90, .92))
    face = zone(face, (.34, .50, .78), L_(.20, .42, c["hz"]))                             # calotte bleue
    face = zone(face, (.34, .50, .78), L_(-.45, -.75, c["hx"]) * L_(-.2, .1, c["hz"]))
    # trait noir du bec à la nuque par l'oeil
    yeux = L_(.17, .09, np.abs(c["hz"] - .10 + .16 * c["hx"])) * L_(.18, .35, c["hy"]) * L_(-.55, -.3, c["hx"])
    front = L_(.66, .82, c["hx"]) * L_(.10, .25, c["hz"]) * L_(.56, .40, c["hz"])
    face = zone(face, (.035, .035, .045), np.maximum(yeux, front))
    face = zone(face, (.55, .65, .85), L_(.25, .38, c["hz"]) * L_(.50, .40, c["hz"]) * L_(.3, .5, c["hx"]))
    rgb = mel(rgb, face, t)
    # collier noir : de la nuque au haut de la poitrine
    q = c["hz"] - (-1.05 - .55 * c["hx"] + .85 * np.maximum(-c["hx"] - .35, 0))
    collier = L_(.34, .20, np.abs(q)) * L_(2.6, 2.1, c["dh"]) * L_(.95, 1.15, c["dh"])
    rgb = zone(rgb, (.04, .04, .055), collier)
    return rgb


GEAI = Robe(corps_geai, {
    "prim": dict(base=(.28, .44, .74), bord=(.45, .60, .85), interne=(.14, .16, .24), bout=((.10, .11, .16), .80), rachis=(.05, .05, .08)),
    "sec": dict(base=(.29, .46, .78), barres=((.04, .05, .10), 4.6, .28), bout=((.93, .93, .95), .87), interne=(.14, .17, .26)),
    "tert": dict(base=(.30, .47, .78), barres=((.04, .05, .10), 4.6, .28), bout=((.93, .93, .95), .88)),
    "couvg": dict(base=(.30, .48, .80), barres=((.04, .05, .10), 3.4, .25), bout=((.94, .94, .96), .80)),
    "couvm": dict(base=(.34, .50, .80)),
    "rectc": dict(base=(.33, .50, .80), barres=((.04, .05, .11), 6.5, .12), rachis=(.05, .06, .10)),
    "recte": dict(base=(.31, .48, .78), barres=((.04, .05, .11), 6.5, .12), bout=((.94, .94, .96), .83), rachis=(.05, .06, .10)),
    "sous": dict(base=(.55, .60, .68)),
}, (.055, .055, .065), (.04, .04, .05), (.11, .10, .10), iris=(.09, .06, .05), paupiere=(.75, .75, .78))


# ------------------------------------------------------------------ moqueur polyglotte
def corps_moqueur(c):
    rgb = aplat(c, (.50, .51, .52))
    rgb = zone(rgb, (.80, .78, .74), L_(72, 108, c["th"]))
    rgb = zone(rgb, (.87, .86, .83), L_(125, 160, c["th"]))
    rgb = zone(rgb, (.40, .40, .41), L_(55, 30, c["th"]) * L_(-.08, -.18, c["s"]))
    t = tete(c)
    face = aplat(c, (.53, .54, .55))
    face = zone(face, (.82, .81, .78), L_(-.05, -.35, c["hz"]))
    face = zone(face, (.80, .80, .79), L_(.12, .07, np.abs(c["hz"] - .48)) * L_(-.2, .1, c["hx"]))       # sourcil pâle
    face = zone(face, (.13, .13, .14), L_(.17, .09, np.abs(c["hz"] - .12 + .08 * c["hx"])) * L_(.2, .4, c["hy"]) * L_(-.7, -.45, c["hx"]))
    face = zone(face, (.30, .30, .31), L_(.09, .05, np.abs(c["hz"] + .45)) * L_(.3, .5, c["hx"]) * L_(.25, .45, c["hy"]))
    return mel(rgb, face, t)


MOQUEUR = Robe(corps_moqueur, {
    "prim": dict(base=(.19, .19, .20), bord=(.40, .40, .40), barres=((.90, .89, .86), .5, .02), bout=((.17, .17, .18), .36), rachis=(.08, .08, .08)),
    "sec": dict(base=(.18, .18, .19), bord=(.55, .54, .52), rachis=(.08, .08, .08)),
    "tert": dict(base=(.24, .24, .25), bord=(.62, .61, .58)),
    "couvg": dict(base=(.20, .20, .21), bout=((.92, .91, .88), .80)),
    "couvm": dict(base=(.30, .30, .31), bout=((.90, .89, .86), .78)),
    "rectc": dict(base=(.17, .17, .18), rachis=(.07, .07, .07)),
    "recte": dict(base=(.90, .89, .87), rachis=(.55, .54, .52), interne=(.95, .94, .92)),
    "sous": dict(base=(.80, .79, .76)),
}, (.20, .17, .15), (.06, .055, .055), (.17, .15, .13), iris=(.70, .52, .12), paupiere=(.55, .55, .55))


# ------------------------------------------------------------------ passereau type (bruant chanteur : brun rayé)
def corps_passereau(c):
    rgb = aplat(c, (.50, .37, .24))
    rgb = zone(rgb, (.83, .79, .70), L_(80, 112, c["th"]))
    rgb = zone(rgb, (.66, .54, .38), L_(70, 95, c["th"]) * L_(130, 100, c["th"]))          # flancs chamois
    rgb = zone(rgb, (.19, .12, .08), raies(c, .030, .15) * L_(72, 50, c["th"]))            # stries du dos
    st = raies(c, .022, .45, 3) * L_(85, 110, c["th"]) * L_(160, 130, c["th"]) * L_(-.02, .08, c["s"])
    rgb = zone(rgb, (.24, .15, .09), st)
    tache = L_(.050, .025, np.hypot(c["s"] - .115, c["y"] * 1.2)) * L_(130, 150, c["th"])
    rgb = zone(rgb, (.20, .12, .08), tache * .9)
    t = tete(c)
    face = aplat(c, (.62, .57, .50))
    face = zone(face, (.45, .24, .12), L_(.30, .50, c["hz"]))                                # calotte rousse
    face = zone(face, (.70, .66, .58), L_(.13, .06, c["hy"]) * L_(.5, .7, c["hz"]))          # ligne médiane
    face = zone(face, (.70, .68, .62), L_(.13, .07, np.abs(c["hz"] - .34 + .05 * c["hx"])))  # sourcil
    face = zone(face, (.30, .18, .11), L_(.11, .06, np.abs(c["hz"] - .08 + .06 * c["hx"])) * L_(.35, -.05, c["hx"]))
    face = zone(face, (.84, .80, .72), L_(-.28, -.42, c["hz"]))                              # gorge
    face = zone(face, (.24, .15, .09), L_(.09, .05, np.abs(c["hz"] + .42 - .1 * c["hx"])) * L_(.2, .4, c["hy"]) * L_(.95, .6, c["hx"]))
    return mel(rgb, face, t)


PASSEREAU = Robe(corps_passereau, {
    "prim": dict(base=(.30, .22, .15), bord=(.58, .42, .26), rachis=(.14, .09, .06)),
    "sec": dict(base=(.28, .19, .13), bord=(.62, .42, .24), rachis=(.12, .08, .05)),
    "tert": dict(base=(.18, .12, .08), bord=(.70, .52, .32), force_bord=1.0),
    "couvg": dict(base=(.24, .16, .10), bord=(.60, .40, .22), bout=((.80, .70, .52), .86)),
    "couvm": dict(base=(.30, .19, .12), bout=((.78, .68, .50), .82)),
    "rectc": dict(base=(.36, .25, .16), rachis=(.16, .10, .06), barres=((.29, .20, .13), 9, .1)),
    "recte": dict(base=(.33, .23, .15), bord=(.50, .38, .24), rachis=(.16, .10, .06)),
    "sous": dict(base=(.74, .68, .58)),
}, (.55, .42, .32), (.24, .18, .14), (.62, .42, .34), paupiere=(.62, .55, .45), tour_oeil=(.55, .50, .42))


# ------------------------------------------------------------------ serin (oiseau en cage)
def corps_serin(c):
    rgb = aplat(c, (.93, .78, .16))
    rgb = zone(rgb, (.97, .87, .34), L_(80, 120, c["th"]))
    rgb = zone(rgb, (.72, .62, .16), L_(65, 40, c["th"]) * L_(.18, .05, c["s"]))
    rgb = zone(rgb, (.55, .47, .14), raies(c, .03, .35, 1) * L_(60, 40, c["th"]) * .7)
    rgb = zone(rgb, (.97, .88, .40), L_(150, 175, c["th"]) * L_(-.05, -.15, c["s"]))
    return rgb


SERIN = Robe(corps_serin, plumes_unies(
    (.86, .74, .20),
    prim=dict(base=(.66, .58, .24), bord=(.93, .83, .30), rachis=(.36, .30, .10)), sec=dict(base=(.62, .54, .20), bord=(.94, .82, .24)),
    rectc=dict(base=(.80, .68, .20), rachis=(.42, .34, .10)), recte=dict(base=(.84, .72, .22), bord=(.96, .86, .34), rachis=(.42, .34, .10)),
    couvg=dict(base=(.74, .62, .18), bord=(.96, .84, .24)), couvm=dict(base=(.92, .77, .18)), sous=dict(base=(.95, .86, .45))),
    (.94, .66, .56), (.78, .48, .42), (.88, .58, .52), iris=(.06, .035, .03), paupiere=(.92, .80, .30), tour_oeil=(.80, .62, .30))


# ------------------------------------------------------------------ fiches
@dataclass
class Fiche:
    id: str
    modele: str
    nom: str
    latin: str
    L: float
    robe: Robe
    bec: tuple                       # longueur, hauteur, demi-largeur, crochet (fractions de L)
    params: dict = field(default_factory=dict)
    variante: str = ""
    especes: tuple = ()
    saute: bool = True               # sautille (sinon marche)
    battement_hz: float = 7.5
    chant: str = ""

    def dico(self):
        return dict(id=self.id, L=self.L, bec=self.bec, **self.params)


OISEAUX = {f.id: f for f in [
    Fiche("passereau", "M:passereau", "passereau (bruant chanteur)", "Melospiza melodia", .165, PASSEREAU, (.078, .050, .027, .25),
          dict(queue=.40, tete=1.02, aile=.88), especes=("alouette hausse-col", "sittelle à tête brune", "roitelets et troglodytes des forêts", "mésanges",
                                                          "troglodyte des canyons et des cactus", "grive à collier et grive solitaire", "cincle d'Amérique")),
    Fiche("cardinal", "bayou:cardinal", "cardinal rouge", "Cardinalis cardinalis", .220, CARDINAL, (.088, .066, .036, .35),
          dict(queue=.45, huppe=.075, tete=1.0, aile=.92, oeil=.95, gros=1.05), especes=("cardinal rouge",)),
    Fiche("geai_bleu", "bayou:geai", "geai bleu", "Cyanocitta cristata", .275, GEAI, (.108, .046, .028, .25),
          dict(queue=.44, huppe=.080, tete=1.03, aile=1.04, pattes=1.05), especes=("geai bleu",), battement_hz=6.),
    Fiche("moqueur", "M:passereau", "moqueur polyglotte", "Mimus polyglottos", .250, MOQUEUR, (.095, .034, .021, .45),
          dict(queue=.50, tete=.92, aile=.92, pattes=1.25, gros=.90, forme_queue="ronde", queue_inc=14.), variante="longue queue",
          especes=("moqueur polyglotte", "tyran à longue queue", "pie-grièche")),
    Fiche("serin", "M:passereau", "serin en cage", "Serinus canaria", .135, SERIN, (.070, .055, .030, .25),
          dict(queue=.38, tete=1.05, aile=.86), variante="cage", especes=("oiseaux en cage (serin, perroquet)",)),
]}
