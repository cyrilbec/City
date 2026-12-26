"""Une bête = un objet avec : famille, sq, taille, texture, maillage(), peintre(robe=None), variantes_de_robe(), animations(), points(), vues(ao), cadre_anim().

Ajouter une famille : un module (maillage + animations), ses fiches, et une classe ici.
"""
import numpy as np

import anim_oiseau
import fiches_oiseaux
from oiseau import Oiseau


class BeteOiseau:
    famille = "oiseau"

    def __init__(self, fiche):
        self.fiche = fiche
        self.oi = Oiseau(fiche.dico())
        self.sq, self.taille = self.oi.sq, fiche.L
        self.texture = 1024

    def maillage(self):
        return self.oi.maillage()

    def peintre(self, robe=None):
        return self.oi.peintre(robe or self.fiche.robe)

    def variantes_de_robe(self):
        return dict(self.fiche.params.get("robes", {}))

    def animations(self):
        return anim_oiseau.animations(self.oi, self.fiche)

    def points(self):
        """Points d'accroche (m, repère Blender, au repos) : porter, caresser, nourrir, viser."""
        oi, L = self.oi, self.fiche.L
        r = lambda v: [round(float(x), 4) for x in v]
        return dict(corps=dict(os="bassin", m=r(oi.Ctr), rayon_m=round(.14 * L, 4), usage="prise en main (cueillir, porter), cible de tir"),
                    dos=dict(os="poitrine", m=r(oi.p(.04, .13)), usage="caresse"), bec=dict(os="tete", m=r(oi.bec_base + np.array([oi.f["bec"][0] * L, 0, 0])), usage="nourrir, picorer"),
                    tete=dict(os="tete", m=r(oi.H), rayon_m=round(.09 * L, 4)),
                    perchoir=dict(os="racine", m=[round(float(oi.patte_art["L"][3][0]), 4), 0, 0], usage="origine : à poser sur le dessus de la branche, du fil ou du sol"))

    def vues(self, ao):
        oi, L = self.oi, self.fiche.L
        c = oi.Ctr + np.array([-.04, 0, .03]) * L
        H = oi.H
        D = 3.1 * L
        return [("profil", "repos", 0, (0, -1, .06), c, D), ("trois quarts avant", "repos", 0, (.75, -.65, .25), c, D), ("face", "repos", 0, (1, -.02, .10), c, D),
                ("dos", "repos", 0, (-.65, .55, .55), c, D), ("tete", "repos", 0, (.45, -.9, .10), H + np.array([.03 * L, 0, 0]), .95 * L), ("tete face", "repos", 0, (1, -.35, .12), H, .95 * L),
                ("ailes dessus", None, 0, (.05, -.12, 1), c, 6.2 * L), ("vol", "vol_plane", 0, (.8, -.6, .30), c, 5.4 * L), ("pattes", "repos", 0, (.7, -.7, .15), np.array([.0, 0, .07 * L]), 1.3 * L)]

    def cadre_anim(self):
        oi, L = self.oi, self.fiche.L
        ib = oi.sq.i["bassin"]

        def suivre(pose, c):
            P = pose.monde("bassin")[1]
            return np.array([P[0], 0, .35 * (P[2] - oi.Ctr[2]) + c[2]])
        return oi.Ctr + np.array([-.05, 0, .02]) * L, 4.0 * L, suivre


# les quatre bêtes du secteur d'essai (village sur pilotis du bayou) ; les autres fiches restent des gabarits non produits
SECTEUR = ("chien_catahoula", "poule", "grand_heron", "alligator")


def bete(ident):
    """À appeler après outils_blender.vide() : certaines familles chargent un modèle."""
    if ident.startswith("chien"):
        import chien
        return chien.Chien(ident)
    if ident == "alligator":
        import alligator
        return alligator.Alligator()
    if ident in ("poule", "grand_heron"):
        import basse_cour
        return basse_cour.bete(ident)
    return BeteOiseau(fiches_oiseaux.OISEAUX[ident])


def groupe(nom):
    if nom in ("secteur", "tout"):
        return list(SECTEUR)
    return [nom]
