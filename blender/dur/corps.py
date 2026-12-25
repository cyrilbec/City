"""Personnages des images dures : un passant à tête MetaHuman, peint (mort, fard, sang séché), posé sur ses os (corps et visage),
puis figé en maillage immobile ; fils cousus, mouches et larmes ajoutés sur la surface posée. Adultes inventés seulement.

    c = Corps("Male_Adult_03", tete="Walter", cheveux="Hair_S_SlickBack")
    c.peindre("farde", graine=3, trous=c.trous_bouche())
    c.poser("sit_chair_idle_neutral_01", os_=[("Head", "x", 12)], visage=dict(clin=(.4, .4)))
    ob = c.figer()                             # maillage immobile ; c.sommet(i), c.levres() : points de la surface posée
"""
import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

import materials
import passants as P
import people
import tetes_mh
import visage_mh

import lib

_CHOIX = tetes_mh.choix


class Corps:
    def __init__(self, who, tete, cheveux="Hair_S_Casual", teinte=(.03, .018, .011), iris=(.10, .05, .02), nom=None, epais=1.0, graine=1, cle="dur_x"):
        if not bpy.data.materials.get("clothc"):
            materials.make_all(False)
        self.who = who
        self.nom = nom or f"{who}_{tete}"
        self.femme = people.sex(who) == "F"
        if tete:                                                            # tête None : celle du passant animé de clé « cle »
            tetes_mh.choix = lambda *a: dict(nom=tete, autre=None, melange=0.0, cheveux=cheveux, teinte=teinte, iris=iris, graine=graine, epais=epais)
        try:
            v = P.build_variant(who, cle, "export", lib.COMMUN / "perso" / who)
        finally:
            tetes_mh.choix = _CHOIX
        self.rig, self.ob = v["rig"], v["mesh"]
        self.ob.name = self.nom
        me = self.ob.data
        self.R = {b.name[6:]: np.array(b.head_local) for b in self.rig.data.bones if b.name.startswith("Bip01 ")}
        self.repos = np.array([v.co for v in me.vertices])                  # positions au repos, par indice de sommet
        self.idx, self.tex = {}, {}
        for i, m in enumerate(me.materials):
            n = m.name
            role = "peau" if "_peau_" in n else "oeil" if "_oeil" in n else "cils" if "cils" in n else "poils" if "_poils_" in n else "tenue"
            self.idx.setdefault(role, []).append(i)
            d = {}
            for t in m.node_tree.nodes:
                if t.type == "TEX_IMAGE":
                    cle = "normale" if "normal" in t.image.filepath.lower() else "couleur"
                    d[cle] = bpy.path.abspath(t.image.filepath)
                elif t.type == "MIX":
                    d["teinte"] = tuple(t.inputs[7].default_value[:3])
            self.tex[i] = d
        self.yeux = float((self.R["LEye"][2] + self.R["REye"][2]) / 2)
        self.bouche = float((self.R["MUpperLip"][2] + self.R["MBottomLip"][2]) / 2)
        self.avant = float((self.R["MUpperLip"][1] + self.R["MBottomLip"][1]) / 2)     # profondeur des lèvres (les têtes diffèrent)

    # ------------------------------------------------------------ surface au repos
    def _sommets(self, role):
        S = set(self.idx[role])
        return sorted({v for p in self.ob.data.polygons if p.material_index in S for v in p.vertices})

    def _bande(self, z0, z1, xs):
        """Pour chaque abscisse de `xs`, l'indice du sommet de peau le plus en avant dans la bande [z0, z1]."""
        cand = self._sommets("peau")
        C = self.repos[cand]
        out = []
        for x in xs:
            m = (np.abs(C[:, 0] - x) < .0032) & (C[:, 2] >= z0) & (C[:, 2] < z1) & (C[:, 1] < self.avant + .043)
            if m.any():
                k = np.flatnonzero(m)
                out.append(cand[k[np.argmin(C[k, 1])]])
        return out

    def levres_repos(self, n=7, large=.021, ecart=.0065):
        xs = np.linspace(-large, large, n)
        b = self.bouche
        return self._bande(b + ecart * .45, b + ecart * 1.5, xs), self._bande(b - ecart * 1.6, b - ecart * .5, xs)

    def trous_bouche(self, n=7, **k):
        h, b = self.levres_repos(n, **k)
        return [self.repos[i] for i in h + b]

    # ------------------------------------------------------------ peinture
    def peindre(self, style, graine=1, trous=(), taches=(), larme=None, sang_bouche=0.0, fard=1.0, coups=(), vif=False):
        """style : « mort », « noye », « farde », « vivant ». taches : (centre au repos, rayon, couleur sRGB, humidité).
        coups : (centre au repos, rayon) de tuméfactions. larme : (+1 oeil gauche, -1 droit)."""
        me = self.ob.data
        R = self.R
        for i in self.idx["peau"]:
            src = lib.lire(self.tex[i]["couleur"])
            T = src.shape[0]
            faces = [p.index for p in me.polygons if p.material_index == i]
            idx, Q, N = lib.carte_uv(me, faces, T, self.repos)
            C = src.reshape(-1, 4)[idx, :3].astype(np.float64)
            x, y, z = Q[:, 0], Q[:, 1], Q[:, 2]
            yz, b = self.yeux, self.bouche
            lum = C @ (.3, .55, .15)
            d_oeil = np.minimum(np.linalg.norm((Q - R["LEye"]) * (1, .55, 1.25), axis=1), np.linalg.norm((Q - R["REye"]) * (1, .55, 1.25), axis=1))
            av = self.avant
            levre = lib.lisse(1.0 - np.sqrt((x / .0265) ** 2 + ((z - b) / (.0105 - .004 * np.clip(np.abs(x) / .027, 0, 1))) ** 2), 0, .22) * (y < av + .038)
            rug = np.full(len(C), .52)
            haut = np.zeros(len(C))                                             # relief ajouté (mm)

            def cadavre(C, force):
                gris = np.repeat(lum[:, None], 3, 1)
                C = lib.mel(C, gris * (.98, .99, .86), .55 * force)
                C = C * (1 - .06 * force)
                # lividité : plaques violacées, surtout en bas (mâchoire, cou)
                k = lib.lisse(lib.fbm(Q, 22, graine + 3), .47, .72) * (.35 + .65 * lib.lisse(z, b + .03, b - .07))
                C = lib.mel(C, (.36, .24, .30), k * .55 * force)
                k = lib.lisse(lib.fbm(Q, 34, graine + 8), .55, .75)
                C = lib.mel(C, (.42, .47, .30), k * .40 * force)
                # réseau veineux verdâtre
                v1 = np.abs(lib.fbm(Q, 38, graine + 11, 3) - .5)
                masque = lib.lisse(lib.fbm(Q, 17, graine + 12), .46, .62)
                C = lib.mel(C, (.22, .26, .24), (1 - lib.lisse(v1, .004, .022)) * masque * .62 * force)
                v2 = np.abs(lib.fbm(Q, 95, graine + 13, 2) - .5)
                C = lib.mel(C, (.28, .20, .26), (1 - lib.lisse(v2, .004, .02)) * masque * .35 * force)
                # orbites creusées, ailes du nez, lèvres
                C = lib.mel(C, (.24, .13, .15), lib.lisse(d_oeil, .034, .012) * .72 * force)
                C = lib.mel(C, (.40, .32, .24), lib.lisse(np.linalg.norm(Q - R["MNose"], axis=1), .028, .012) * .3 * force)
                C = lib.mel(C, (.30, .20, .28), levre * .88 * force)
                return C * (1 - .12 * force * lib.lisse(lib.fbm(Q, 160, graine + 5), .55, .8)[:, None])

            if style in ("mort", "noye"):
                C = cadavre(C, 1.0)
                if style == "noye":
                    gris = np.repeat(lum[:, None], 3, 1)
                    C = lib.mel(C, gris * (.95, 1.0, .93) + .08, .55)
                    C = lib.mel(C, (.30, .36, .27), lib.lisse(lib.fbm(Q, 27, graine + 21), .52, .66) * .75)
                    k2 = lib.lisse(lib.fbm(Q, 60, graine + 22), .62, .72)
                    C = lib.mel(C, (.55, .52, .46), k2 * .8)                   # peau qui se détache
                    haut += -.35 * k2
                    rug = np.full(len(C), .24)
                else:
                    rug = .40 + .18 * lib.fbm(Q, 70, graine + 6)
            elif style == "farde":
                if vif:                                                       # dessous, une peau vivante, rougie et en sueur
                    dessous = C * (1.04, .90, .87)
                    dessous = lib.mel(dessous, (.62, .26, .22), lib.lisse(lib.fbm(Q, 60, graine + 31), .45, .68) * .5)
                else:
                    dessous = cadavre(C.copy(), 1.0)
                    dessous = lib.mel(dessous, (.45, .39, .36), .35)
                    dessous = lib.mel(dessous, (.30, .17, .24), lib.lisse(lib.fbm(Q, 26, graine + 31), .46, .70) * .65)       # marbrures violettes
                    dessous = lib.mel(dessous, (.29, .30, .24), lib.lisse(lib.fbm(Q, 55, graine + 32), .55, .72) * .45)
                # le fond de teint, épais, posé au doigt
                trace = lib.fbm(Q * (1, 1, 3.2), 45, graine + 33)
                couche = np.array((.83, .75, .65)) * (.93 + .14 * trace)[:, None]
                k = np.full(len(C), .93 * fard) * (1 - .75 * lib.lisse(d_oeil, .016, .0105))
                F = lib.mel(C, couche, k)
                # joues et paupières
                for s in (1, -1):
                    c = np.array((s * .043, av + .030, self.yeux - .037))
                    d = np.linalg.norm((Q - c) * (1, .5, 1), axis=1) + .006 * (lib.fbm(Q, 120, graine + 34) - .5)
                    F = lib.mel(F, (.60, .33, .30), lib.lisse(d, .027, .004) * .45)
                F = lib.mel(F, (.33, .30, .42), lib.lisse(d_oeil, .024, .012) * .55)
                F = lib.mel(F, (.20, .09, .09), lib.lisse(d_oeil, .0165, .0125) * .6)
                # bouche peinte par-dessus, un peu à côté
                lx, lz = x - .0022, z - b - .0006
                rouge = lib.lisse(1.0 - np.sqrt((lx / .030) ** 2 + (lz / (.012 - .0055 * np.clip(np.abs(lx) / .030, 0, 1))) ** 2), 0, .25) * (y < av + .038)
                F = lib.mel(F, (.30, .055, .075), rouge * .90)
                for s in (1, -1):                                              # sourcils dessinés trop haut
                    xx = (s * x - .014) / .040
                    zz = yz + .026 + .006 * np.sin(np.clip(xx, 0, 1) * math.pi * .85)
                    F = lib.mel(F, (.13, .08, .06), ((xx > 0) & (xx < 1) & (y < av + .053)) * lib.lisse(np.abs(z - zz), .0018, .0005) * .6)
                # craquelures : grandes plaques là où le fard s'est décollé, faïençage fin ailleurs, fissures sans régularité
                gauchi = Q + .008 * np.stack([lib.fbm(Q, 130, graine + 41), lib.fbm(Q, 130, graine + 42), lib.fbm(Q, 130, graine + 43)], 1)
                bord, cel = lib.craquelures(gauchi, 92, graine + 44)
                fin, _ = lib.craquelures(gauchi, 290, graine + 45)
                gravite = lib.lisse(lib.fbm(Q, 23, graine + 46), .47, .66)
                largeur = .012 + .075 * lib.lisse(lib.fbm(Q, 41, graine + 47), .45, .75)
                coupe = lib.lisse(lib.fbm(Q, 75, graine + 51), .40, .52)          # les fissures s'interrompent
                fente = lib.lisse(bord, largeur * 1.6, largeur * .4) * gravite * (.35 + .65 * coupe)
                fente2 = lib.lisse(fin, .05, .012) * lib.lisse(lib.fbm(Q, 33, graine + 48), .40, .66) * (.35 + .65 * coupe)
                # écailles tombées : la chair dessous reparaît
                ecaille = lib.lisse(lib.fbm(gauchi, 29, graine + 49), .645, .657) * lib.lisse(lib.fbm(Q, 90, graine + 52), .34, .44)
                levee = lib.lisse(lib.fbm(gauchi, 29, graine + 49), .615, .645) * (1 - ecaille)
                F = lib.mel(F, F * .86, (cel < .18) * .5 * gravite)
                F = lib.mel(F, F * (1.10, 1.09, 1.05), np.clip(lib.lisse(bord, .15, .03) * (1 - fente) * .6 * gravite + levee * .7, 0, 1))
                F = lib.mel(F, dessous * .80, fente * .92 + fente2 * .55)
                F = lib.mel(F, dessous, ecaille)
                if not vif:
                    F = lib.mel(F, (.30, .12, .10), ecaille * lib.lisse(lib.fbm(Q, 120, graine + 53), .55, .72) * .7)    # chair à vif
                F = lib.mel(F, (.24, .17, .13), lib.lisse(lib.fbm(gauchi, 29, graine + 49), .635, .645) * (1 - ecaille) * .6)   # ombre du bord
                F = lib.mel(F, (.34, .23, .14), lib.lisse(lib.fbm(Q, 52, graine + 50), .66, .78) * .55)     # suint brun sous la couche
                C = F
                rug = .70 - .34 * ecaille - .22 * fente
                haut = .60 * (1 - ecaille) * fard - .45 * fente - .25 * fente2 + .25 * (trace - .5) + .35 * levee
            elif style == "vivant":
                gris = np.repeat(lum[:, None], 3, 1)
                C = lib.mel(C, gris, .12)
                C = lib.mel(C, (.46, .22, .22), lib.lisse(d_oeil, .028, .011) * .5)
                C = lib.mel(C, (.55, .30, .28), lib.lisse(lib.fbm(Q, 45, graine + 2), .52, .74) * .3)
                sueur = lib.lisse(lib.fbm(Q, 320, graine + 4), .68, .78)
                rug = .42 - .28 * sueur
                haut = .35 * sueur

            for c, r in coups:                                                 # tuméfactions : pourpre au centre, jaune au bord, peau tendue
                d = np.linalg.norm(Q - np.array(c), axis=1) / r + .5 * (lib.fbm(Q, 70, graine + 55) - .5)
                C = lib.mel(C, (.50, .40, .20), lib.lisse(d, 1.35, .8) * .45)
                C = lib.mel(C, (.34, .12, .24), lib.lisse(d, 1.0, .25) * .8)
                C = lib.mel(C, (.16, .05, .09), lib.lisse(d, .45, .1) * .6)
                C = lib.mel(C, (.30, .02, .02), lib.lisse(np.abs(lib.fbm(Q * (1, 1, 3), 120, graine + 56) - .5), .025, .004) * lib.lisse(d, .6, .2) * .9)
                rug = np.where(d < .7, .26, rug)
                haut += 1.6 * lib.lisse(d, 1.1, 0)
            for t in trous:                                                    # trous d'aiguille
                d = np.linalg.norm((Q - t) * (1, .3, 1), axis=1)
                C = lib.mel(C, (.36, .10, .09), lib.lisse(d, .0034, .0012) * .65)
                C = lib.mel(C, (.07, .02, .02), lib.lisse(d, .0013, .0006))
                haut += .7 * lib.lisse(d, .0034, .002) - 1.0 * lib.lisse(d, .0013, .0005)
            if sang_bouche:
                d = (x / .019) ** 2 + ((z - b + .016) / .022) ** 2
                k = lib.lisse(1 - d, 0, .5) * lib.lisse(lib.fbm(Q * (1, 1, .25), 260, graine + 61), .42, .6) * (y < self.avant + .053)
                C = lib.mel(C, (.16, .025, .018), k * sang_bouche)
                rug = np.where(k > .3, .22, rug)
            if larme:                                                          # sillon mouillé, de l'oeil à la bouche
                nu = src.reshape(-1, 4)[idx, :3] * (.96, .86, .84)
                for s in larme:
                    o = R["LEye" if s > 0 else "REye"]
                    u = np.clip((o[2] - z) / (o[2] - b + .012), 0, 1)
                    xc = o[0] + s * .006 * np.sin(u * 2.6) - s * .012 * u ** 2
                    d = np.abs(x - xc) + .0016 * (lib.fbm(Q, 260, graine + 62) - .5)
                    dans = (z < o[2] - .006) & (z > b - .012) & (y < self.avant + .058)
                    k = lib.lisse(d, .0036, .0010) * dans
                    C = lib.mel(C, nu, k * .9)
                    C = lib.mel(C, C * .62, lib.lisse(np.abs(d - .0032), .0016, .0003) * dans * .7)
                    rug = np.where(k > .2, .08, rug)
                    haut -= .6 * k
            C += (lib.bruit(Q, 1400, graine + 77) - .5)[:, None] * .035
            out = src.copy().reshape(-1, 4)
            out[idx, :3] = np.clip(C, 0, 1)
            f = lib.ecrire(lib.COMMUN / f"{self.nom}_peau.jpg", out.reshape(T, T, 4), 94)
            r = np.full((T * T, 4), 1.0)
            r[:, :3] = .55
            r[idx, :3] = np.clip(np.broadcast_to(rug, len(idx)), .04, 1)[:, None]
            fr = lib.ecrire(lib.COMMUN / f"{self.nom}_peau_r.jpg", r.reshape(T, T, 4))
            fn = self._relief(self.tex[i].get("normale"), idx, haut, T, f"{self.nom}_peau_n")
            me.materials[i] = lib.matiere(f"{self.nom}_peau", f, rug=.55, normale=fn, rugosite=fr, peau=True, spec=.35)
        for i in self.idx.get("oeil", []):
            self._oeil(i, "vivant" if vif else style, graine)
        for i in self.idx.get("cils", []):
            me.materials[i] = lib.matiere(f"{self.nom}_cils", self.tex[i]["couleur"], teinte=(.010, .007, .005), rug=.5, genre="masque")
        for i in self.idx.get("poils", []):
            t = self.tex[i].get("teinte", (.03, .02, .01))
            me.materials[i] = lib.matiere(f"{self.nom}_poils{i}", self.tex[i]["couleur"], teinte=t, rug=.35 if style == "noye" else .5, genre="masque")
        self._tenue(taches, "vivant" if vif else style, graine)

    def _relief(self, base, idx, haut, T, nom):
        """Ajoute le relief `haut` (mm, aux texels idx) à la carte de normales."""
        H = np.zeros(T * T)
        H[idx] = haut
        H = H.reshape(T, T)
        N = lib.lire(base, T)[..., :3] * 2 - 1 if base else np.dstack([np.zeros((T, T)), np.zeros((T, T)), np.ones((T, T))])
        k = .55 * T / 2048
        dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * k
        dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * k
        # carte à la convention du jeu (vert vers le bas, comme les textures d'origine)
        N = N + np.dstack([-dx, dy, np.zeros_like(dx)])
        N /= np.linalg.norm(N, axis=2)[..., None] + 1e-9
        return lib.ecrire(lib.COMMUN / f"{nom}.png", N * .5 + .5)

    def _oeil(self, i, style, graine):
        src = lib.lire(self.tex[i]["couleur"])
        T = src.shape[0]
        flat = src[..., :3].astype(np.float64).reshape(-1, 3)
        u, v = np.meshgrid((np.arange(T) + .5) / T, (np.arange(T) + .5) / T)
        P3 = np.stack([u.ravel(), v.ravel(), np.zeros(T * T)], 1)
        veine = lib.lisse(np.abs(lib.fbm(P3, 22, graine + 3, 3) - .5), .03, .004)
        rug = .06
        if style in ("mort", "noye"):
            gris = np.repeat((flat @ (.3, .55, .15))[:, None], 3, 1)
            flat = lib.mel(flat, gris * (.94, .96, .9), .7)
            flat = lib.mel(flat, (.72, .74, .72), .55 + .3 * (lib.fbm(P3, 9, graine) - .5))
            flat = lib.mel(flat, (.45, .33, .20), lib.lisse(lib.fbm(P3, 7, graine + 5), .52, .72) * .55)
            rug = .22
        else:
            blanc = lib.lisse(flat @ (.3, .55, .15), .3, .6)
            if style == "vivant":
                flat = lib.mel(flat, (.62, .14, .12), veine * blanc * .75)
                flat = lib.mel(flat, flat * (1.0, .86, .84), blanc)
            else:
                flat = lib.mel(flat, (.45, .42, .30), blanc * .45)
                flat = lib.mel(flat, (.60, .62, .60), .30)
                flat = lib.mel(flat, (.45, .12, .10), veine * blanc * .5)
                rug = .15
        f = lib.ecrire(lib.COMMUN / f"{self.nom}_oeil.png", flat.reshape(T, T, 3))
        self.ob.data.materials[i] = lib.matiere(f"{self.nom}_oeil", f, rug=rug, spec=.7)

    def _tenue(self, taches, style, graine):
        me = self.ob.data
        for i in self.idx.get("tenue", []):
            src = lib.lire(self.tex[i]["couleur"])
            if src.shape[0] > 2048:
                src = lib.lire(self.tex[i]["couleur"], 2048)
            T = src.shape[0]
            faces = [p.index for p in me.polygons if p.material_index == i]
            idx, Q, N = lib.carte_uv(me, faces, T, self.repos)
            C = src.reshape(-1, 4)[idx, :3].astype(np.float64)
            rug = np.full(len(C), .82)
            chair = (C[:, 0] > C[:, 1] * 1.18) & (C[:, 1] > C[:, 2] * 1.02) & (C[:, 0] > .3)
            if style in ("mort", "noye", "farde"):
                # les mains et le cou du corps meurent aussi
                extr = (np.abs(Q[:, 0]) > .22) | ((Q[:, 2] > self.R["Neck"][2] - .03) & (np.abs(Q[:, 0]) < .12))
                k = chair & extr
                gris = np.repeat((C @ (.3, .55, .15))[:, None], 3, 1)
                M = lib.mel(C, gris * (.96, .98, .86), .6)
                M = lib.mel(M, (.34, .24, .30), lib.lisse(lib.fbm(Q, 30, graine + 3), .46, .7) * .55)
                v1 = np.abs(lib.fbm(Q, 46, graine + 11, 3) - .5)
                M = lib.mel(M, (.34, .36, .38), lib.lisse(v1, .034, .0) * .32 * lib.lisse(lib.fbm(Q, 19, graine + 12), .44, .62))
                M = lib.mel(M, (.24, .15, .17), lib.lisse(np.abs(Q[:, 0]), .62, .68) * .55)             # bouts des doigts
                if style == "farde":
                    bord, cel = lib.craquelures(Q, 130, graine + 44)
                    F = lib.mel(M, (.79, .71, .61), .72 * (np.abs(Q[:, 0]) < .655))
                    M = lib.mel(F, M * .7, lib.lisse(bord, .07, .02))
                C[k] = M[k]
                rug[k] = .45
                sali = lib.lisse(lib.fbm(Q, 8, graine + 70), .42, .75)
                C = np.where(chair[:, None], C, C * (1 - .34 * sali[:, None]) * (.99, .97, .93))
            if style == "noye":
                C = np.where(chair[:, None], C, C * .52)
                rug = np.where(chair, rug, .18)
                C = lib.mel(C, (.16, .15, .08), lib.lisse(lib.fbm(Q, 11, graine + 71), .55, .70) * .75)
            for c, r, col, mouille in taches:
                d = np.linalg.norm(Q - np.array(c), axis=1) / r
                k = lib.lisse(1.35 - d - 1.1 * (lib.fbm(Q, 13, graine + 80) - .5), .25, .55)
                coule = (lib.lisse(lib.fbm(Q * (1, 1, .10), 90, graine + 81), .55, .66) * lib.lisse(np.linalg.norm((Q - np.array(c))[:, :2], axis=1), r, r * .4)
                         * (Q[:, 2] < c[2]) * (Q[:, 2] > c[2] - r * 3))
                k = np.clip(k + coule * .9, 0, 1)
                C = lib.mel(C, np.array(col) * (.75 + .5 * lib.fbm(Q, 60, graine + 82))[:, None], k * .93)
                rug = rug * (1 - k) + (.75 - .6 * mouille) * k
            C += (lib.bruit(Q, 700, graine + 77) - .5)[:, None] * .03
            out = src.copy().reshape(-1, 4)
            out[idx, :3] = np.clip(C, 0, 1)
            f = lib.ecrire(lib.COMMUN / f"{self.nom}_tenue{i}.jpg", out.reshape(T, T, 4))
            r = np.full((T * T, 4), 1.0)
            r[:, :3] = .82
            r[idx, :3] = np.clip(rug, .04, 1)[:, None]
            fr = lib.ecrire(lib.COMMUN / f"{self.nom}_tenue{i}_r.jpg", r.reshape(T, T, 4))
            me.materials[i] = lib.matiere(f"{self.nom}_tenue{i}", f, rug=.8, normale=self.tex[i].get("normale"), rugosite=fr, spec=.3)

    # ------------------------------------------------------------ pose
    def poser(self, clip=None, instant=0.3, os_=(), visage=None):
        """clip : mouvement Rocketbox dont on prend une image ; os_ : [(os, axe du monde « x », « y », « z » ou vecteur, degrés)], parents d'abord ;
        visage : réglages de visage_mh.pose."""
        rig = self.rig
        sc = bpy.context.scene
        if clip:
            P.available(people.sex(self.who))
            act, info = P.bake(rig, people.sex(self.who), clip, name=f"{clip}_{self.nom}", window=(1, 200))
            rig.animation_data.action = act
            sc.frame_set(1 + int(instant * (info["images"] - 1)))
            bpy.context.view_layer.update()
            val = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
            rig.animation_data.action = None
            for pb in rig.pose.bones:
                pb.matrix_basis = val[pb.name]
            bpy.context.view_layer.update()
        for nom, axe, deg in os_:
            self.tourner(nom, axe, deg)
        self._visage(visage or {})

    def tourner(self, nom, axe, deg):
        """Tourne l'os (et sa descendance) autour d'un axe du monde passant par sa tête."""
        pb = self.rig.pose.bones["Bip01 " + nom]
        a = Vector({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axe] if isinstance(axe, str) else axe)
        h = pb.matrix.translation.copy()
        pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, a) @ Matrix.Translation(-h) @ pb.matrix
        bpy.context.view_layer.update()

    def viser(self, nom, enfant, cible):
        """Oriente l'os `nom` pour que la tête de l'os `enfant` pointe vers `cible` (monde)."""
        pb, c = self.rig.pose.bones["Bip01 " + nom], self.rig.pose.bones["Bip01 " + enfant]
        h = pb.matrix.translation.copy()
        u, v = (c.matrix.translation - h).normalized(), (Vector(cible) - h).normalized()
        q = u.rotation_difference(v)
        pb.matrix = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h) @ pb.matrix
        bpy.context.view_layer.update()

    def bras(self, cote, main, coude_cote=1.0, coude_bas=1.0, coude_arriere=.4):
        """Cinématique inverse à deux os : amène la main `cote` (L ou R) au point `main`."""
        rig = self.rig
        U, F, H = (rig.pose.bones[f"Bip01 {cote} {n}"] for n in ("UpperArm", "Forearm", "Hand"))
        s = U.matrix.translation.copy()
        a, b = (F.matrix.translation - s).length, (H.matrix.translation - F.matrix.translation).length
        t = Vector(main)
        d = min((t - s).length, a + b - 1e-4)
        u = (t - s).normalized()
        x = (a * a - b * b + d * d) / (2 * d)
        h = math.sqrt(max(a * a - x * x, 0))
        sg = 1 if cote == "L" else -1
        pole = Vector((sg * coude_cote, coude_arriere, -coude_bas))
        pole = (pole - u * pole.dot(u)).normalized()
        coude = s + u * x + pole * h
        self.viser(f"{cote} UpperArm", f"{cote} Forearm", coude)
        self.viser(f"{cote} Forearm", f"{cote} Hand", t)

    def jambe(self, cote, pied, genou=(0, -1, .5)):
        """Même chose pour une jambe : amène la cheville au point `pied`."""
        rig = self.rig
        U, F, H = (rig.pose.bones[f"Bip01 {cote} {n}"] for n in ("Thigh", "Calf", "Foot"))
        s = U.matrix.translation.copy()
        a, b = (F.matrix.translation - s).length, (H.matrix.translation - F.matrix.translation).length
        t = Vector(pied)
        d = min((t - s).length, a + b - 1e-4)
        u = (t - s).normalized()
        x = (a * a - b * b + d * d) / (2 * d)
        h = math.sqrt(max(a * a - x * x, 0))
        pole = Vector(genou)
        pole = (pole - u * pole.dot(u)).normalized()
        self.viser(f"{cote} Thigh", f"{cote} Calf", s + u * x + pole * h)
        self.viser(f"{cote} Calf", f"{cote} Foot", t)

    def main(self, cote, direction, paume=(0, 0, -1)):
        """Oriente la main : doigts vers `direction`, paume vers `paume`."""
        rig = self.rig
        H = rig.pose.bones[f"Bip01 {cote} Hand"]
        h = H.matrix.translation.copy()

        def pos(n):
            return rig.pose.bones[f"Bip01 {cote} {n}"].matrix.translation
        u = (pos("Finger2") - h).normalized()
        t = (pos("Finger1") - pos("Finger4")).normalized()
        n = u.cross(t).normalized() * (1 if cote == "L" else -1)         # normale sortant de la paume
        d = Vector(direction).normalized()
        p = Vector(paume)
        p = (p - d * p.dot(d)).normalized()
        n = (n - u * n.dot(u)).normalized()
        src = Matrix((u, n, u.cross(n))).transposed()
        dst = Matrix((d, p, d.cross(p))).transposed()
        Q = (dst @ src.inverted()).to_4x4()
        H.matrix = Matrix.Translation(h) @ Q @ Matrix.Translation(-h) @ H.matrix
        bpy.context.view_layer.update()

    def doigts(self, cote, deg, pouce=0.3):
        """Referme les doigts (deg par phalange) autour de leur axe transversal."""
        rig = self.rig
        I, A = rig.pose.bones[f"Bip01 {cote} Finger1"], rig.pose.bones[f"Bip01 {cote} Finger4"]
        axe = (I.matrix.translation - A.matrix.translation).normalized() * (1 if cote == "L" else -1)
        for f in "1234":
            for ph in ("", "1", "2"):
                self.tourner(f"{cote} Finger{f}{ph}", tuple(axe), deg * (1 + .12 * (int(f) - 2)))
        for ph in ("1", "2"):
            self.tourner(f"{cote} Finger0{ph}", tuple(axe), deg * pouce)

    def _visage(self, v):
        D = visage_mh.pose(self.R, **v)
        rig = self.rig
        tete = rig.pose.bones["Bip01 Head"]
        dt = tete.matrix @ tete.bone.matrix_local.inverted()
        noms = [n for n in D if "Bip01 " + n in rig.data.bones]
        for n in sorted(noms, key=lambda n: len(rig.data.bones["Bip01 " + n].parent_recursive)):
            pb = rig.pose.bones["Bip01 " + n]
            R_, t = D[n]
            M = Matrix([[*R_[0], t[0]], [*R_[1], t[1]], [*R_[2], t[2]], [0, 0, 0, 1]])
            pb.matrix = dt @ M @ pb.bone.matrix_local
            bpy.context.view_layer.update()

    def os(self, nom):
        return self.rig.pose.bones["Bip01 " + nom].matrix.translation.copy()

    def figer(self, au_sol=True, centre="Pelvis"):
        """Cuit la pose dans le maillage et rend l'objet immobile. au_sol : pieds à z = 0 ; bassin au droit de l'origine."""
        ob = self.ob
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        co = np.array([v.co for v in me.vertices])
        t = Vector((0, 0, 0))
        if centre:
            c = self.os(centre)
            t.x, t.y = -c.x, -c.y
        if au_sol:
            t.z = -float(np.percentile(co[:, 2], 0.05))
        me.transform(Matrix.Translation(t))
        me.update()
        self.decal = t
        self.points = {b.name[6:]: b.matrix.translation + t for b in self.rig.pose.bones if b.name.startswith("Bip01 ")}
        ob.parent = None
        ob.modifiers.clear()
        ob.data = me
        ob.vertex_groups.clear()
        bpy.data.objects.remove(self.rig)
        self.rig = None
        self.co = np.array([v.co for v in me.vertices])
        return ob

    # ------------------------------------------------------------ surface posée
    def sommet(self, i):
        return self.ob.data.vertices[i].co.copy()

    def normale(self, i):
        return self.ob.data.vertices[i].normal.copy()

    def levres(self, n=7, **k):
        h, b = self.levres_repos(n, **k)
        return [(self.sommet(i), self.normale(i)) for i in h], [(self.sommet(i), self.normale(i)) for i in b]

    def proche(self, p, role="peau"):
        """Sommet au repos le plus proche d'un point au repos : son point et sa normale dans la pose."""
        cand = self._sommets(role)
        i = cand[int(np.argmin(np.linalg.norm(self.repos[cand] - np.array(p), axis=1)))]
        return self.sommet(i), self.normale(i)
