"""Famille des oiseaux percheurs : maillage (corps sculpté, plumes en lames, bec, pattes, yeux), squelette, poids, peinture, animations.

Une fiche (fiches_oiseaux.py) donne les proportions et la robe ; la même chaîne sert à tout le passage des passereaux aux corneilles.
Longueurs en fraction de L (bout du bec au bout de la queue). Repère du corps : d = axe du corps incliné, u = dos.
"""
import math

import numpy as np

import commun as C
import maillage as M

PRIMAIRES = [.27, .29, .31, .33, .345, .355, .35, .32, .26]
DOIGTS = ((-32, .080), (0, .098), (32, .080), (180, .068))        # angle (degrés, 0 = avant), longueur
# cases de l'atlas
K_PRIM, K_SEC, K_TERT, K_COUVG, K_COUVM, K_RECTC, K_RECTE, K_SOUS, K_IRIS, K_PAUP = range(10)


def axe_angle(axe, deg):
    a = C.unite(axe)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    r = math.radians(deg)
    return np.eye(3) + math.sin(r) * K + (1 - math.cos(r)) * (K @ K)


def joints_ecailles(Q, L):
    """0..1 : les sillons entre les écussons d'une patte d'oiseau."""
    u = Q[:, 2] + .85 * np.hypot(Q[:, 0], .6 * np.abs(Q[:, 1])) + .0022 * L * np.sin(Q[:, 1] / (L * .006))
    return np.exp(-np.sin(math.pi * u / (L * .0105)) ** 2 / .07)


class Oiseau:
    def __init__(self, fiche):
        self.f = f = fiche
        L = self.L = f["L"]
        self.gros = f.get("gros", 1.)
        self.inc = f.get("inc", 32.)
        self.patte = f.get("pattes", 1.)
        inc = math.radians(self.inc)
        self.d = np.array([math.cos(inc), 0, math.sin(inc)])
        self.u = np.array([-math.sin(inc), 0, math.cos(inc)])
        g = self.gros
        self.Ctr = np.array([0, 0, f.get("hauteur", .155 * self.patte + .115 * g) * L])
        # profil du corps : (s, k, demi-largeur, demi-hauteur)
        self.profil = [(-.235, .018, .030, .028), (-.165, .004, .076, .074), (-.07, -.010, .110, .110), (.035, -.014, .120, .128), (.125, -.002, .102, .112), (.19, .022, .068, .080)]
        self.profil = [(s, k * g, w * g, h * g) for s, k, w, h in f.get("profil", self.profil)]
        self.rt = .080 * f.get("tete", 1.)
        self.H = self.p(*f.get("tete_pos", (.232, .082 + .10 * (g - 1)))) + np.array([.018 * L, 0, 0])          # centre du crâne
        if "tete_xz" in f:
            self.H = self.xz(*f["tete_xz"])
        self.oe = self.H + np.array([.50 * self.rt, .78 * self.rt, .14 * self.rt]) * L
        self.r_oeil = .235 * self.rt * f.get("oeil", 1.) * L
        lb, hb, wb, croc = f["bec"]
        self.bec_base = self.H + np.array([.88 * self.rt, 0, -.10 * self.rt]) * L
        self._ailes()
        self._squelette()

    # ------------------------------------------------------------- géométrie de référence
    def xz(self, x, z):
        """Point donné par son écart horizontal et vertical au centre du corps."""
        return self.Ctr + np.array([x, 0, z]) * self.L

    def p(self, s, k=0., y=0.):
        return self.Ctr + (self.d * s + self.u * k) * self.L + np.array([0, y * self.L, 0])

    def prof(self, s):
        P = np.array(self.profil)
        return [float(np.interp(s, P[:, 0], P[:, i])) for i in (1, 2, 3)]

    def flanc(self, s, k, ecart=0.):
        """Demi-largeur de la peau du corps à (s, k), plus l'écart voulu."""
        kc, w, h = self.prof(s)
        q = min(1., abs(k - kc) / max(h, 1e-6))
        w = max(w, .045)
        return w * math.sqrt(max(.20, 1 - q * q)) + ecart

    # ------------------------------------------------------------- ailes : positions déployées et repliées
    def _ailes(self):
        L, env = self.L, self.f.get("aile", 1.)
        self.lisse = self.f.get("plumage_lisse", False)
        d, u = self.d, self.u
        dos = -d
        self.plumes = []          # dict(nom, os, cote, racine, axe, normale, long, large, forme, case)
        self.pli = {}             # os -> (racine repliée, axe replié, normale repliée)
        self.art = {}
        for s, c in ((1, "L"), (-1, "R")):
            y = np.array([0, s, 0.])
            se, ke, ye = f.get("epaule", (.115, .052, .078 * self.gros)) if (f := self.f) else (0, 0, 0)
            ep = self.p(se, ke, s * ye)
            co = ep + (y * .105 + dos * .045) * L * env
            po = co + (y * .125 - dos * .040) * L * env
            bt = po + (y * .075 + dos * .012) * L * env
            self.art[c] = (ep, co, po, bt)
            dr = lambda phi: C.unite(dos * math.cos(math.radians(phi)) + y * math.sin(math.radians(phi)))
            mil = lambda a, b, t: a + (b - a) * t

            def aj(nom, os_, racine, phi, long, large, forme, case, dn, envers=False):
                if self.lisse and forme == "couverture":
                    forme = "ronde"
                    jeu = C.rng("tectrice", self.f["id"], nom)          # implantation irrégulière : alignées, les tectrices font des bourrelets
                    racine = racine - dos * jeu.uniform(-.009, .009) * L
                    phi = phi + jeu.uniform(-5, 5)
                    long = long * jeu.uniform(.86, 1.16)
                n = -u if envers else u
                self.plumes.append(dict(nom=nom, os=os_, cote=s, racine=racine + u * dn * L, axe=dr(phi), normale=n, long=long * L * env, large=large * L, forme=forme, case=case, phi=phi))

            for i in range(9):
                aj(f"p{c}{i}", f"p_{c}{i}", mil(po, bt, i / 8), 12 + 8.4 * i, PRIMAIRES[i] * self.f.get("prim_long", 1.), .033 - .0009 * i, "remige", K_PRIM, -.0011 * i)
            for j in range(7):
                aj(f"s{c}{j}", f"s_{c}{j}", mil(co, po, (j + .5) / 7), -9 + 2.6 * j, .225, .036, "secondaire", K_SEC, .0022 - .0004 * j)
            for k in range(3):
                aj(f"t{c}{k}", f"t_{c}{k}", mil(ep, co, .35 + .28 * k), -16 + 4 * k, .19 + .012 * k, .036, "secondaire", K_TERT, .0034 + .0006 * k)
            for j in range(8):
                aj(f"cg{c}{j}", f"ca_{c}", mil(co, po, (j + .3) / 8) - dos * .008 * L, -5 + j, .118, .027, "couverture", K_COUVG, .0062)
                aj(f"cm{c}{j}", f"ca_{c}", mil(co, po, (j + .1) / 8) - dos * .022 * L, -3 + j, .076, .023, "couverture", K_COUVM, .0100)
            for j in range(5):
                aj(f"mg{c}{j}", f"cm_{c}", mil(po, bt, j / 5) - dos * .010 * L, 16 + 10 * j, .100 - .006 * j, .022, "couverture", K_COUVG, .0052)
                aj(f"mm{c}{j}", f"cm_{c}", mil(po, bt, j / 5) - dos * .020 * L, 14 + 10 * j, .062, .018, "couverture", K_COUVM, .0088)
                aj(f"bb{c}{j}", f"cb_{c}", mil(ep, co, (j + .2) / 5) - dos * .016 * L, -10, .110 * self.f.get("scap_long", 1.), .033 * self.f.get("scap_large", 1.),
                   self.f.get("scap_forme", "couverture"), K_COUVM, .0080)
            if self.lisse:                  # deux rangs de petites tectrices de plus : l'épaule est faite d'écailles souples, pas de lattes
                for j in range(9):
                    aj(f"cp{c}{j}", f"ca_{c}", mil(co, po, j / 8) - dos * .034 * L, -2 + j, .058, .019, "couverture", K_COUVM, .0118)
                    aj(f"cq{c}{j}", f"ca_{c}", mil(ep, po, (j + .5) / 9) - dos * .046 * L, -6 + j, .046, .018, "couverture", K_COUVM, .0132)
            for j in range(6):
                aj(f"ua{c}{j}", f"ca_{c}", mil(co, po, (j + .3) / 6) - dos * .006 * L, -4, .10, .029, "couverture", K_SOUS, -.0075, True)
            for j in range(4):
                aj(f"um{c}{j}", f"cm_{c}", mil(po, bt, j / 4) - dos * .006 * L, 20 + 12 * j, .085, .022, "couverture", K_SOUS, -.0075, True)

            # ---- pose repliée : où va chaque plume sur le flanc
            bs, ks = self.f.get("repli", (1., self.gros))

            def pt(s_, k_, ecart):
                s_, k_ = s_ * bs, k_ * ks
                return self.p(s_, k_, s * self.flanc(s_, k_, ecart))

            def fold(os_, r0, t1, long):
                a = C.unite(t1 - r0)
                racine = t1 - a * long
                n = C.unite(np.array([0, s * 1., .30]))
                self.pli[os_] = (racine, a, n)

            for i in range(9):
                lg = PRIMAIRES[i] * self.f.get("prim_long", 1.) * L * env
                fold(f"p_{c}{i}", pt(-.02 - .004 * i, (-.052 + .005 * i), .014 - .0008 * i), pt(-.305 - .011 * i, (.062 - .0045 * i), .010 - .0007 * i), lg)
            for j in range(7):
                fold(f"s_{c}{j}", pt(.045, (.068 - .019 * j), .019 - .001 * j), pt(-.195 - .008 * j, (.074 - .0155 * j), .017 - .001 * j), .225 * L * env)
            for k in range(3):
                fold(f"t_{c}{k}", pt(.035, (.100 - .012 * k), .018 + .0012 * k), pt(-.185 - .016 * k, (.092 - .007 * k), .014 + .001 * k), (.19 + .012 * k) * L * env)

            def groupe(os_, centre_s, centre_k, ecart, vers_s, vers_k):
                racines = np.mean([q["racine"] for q in self.plumes if q["os"] == os_ and q["case"] != K_SOUS], 0)
                axe = C.unite(np.sum([q["axe"] for q in self.plumes if q["os"] == os_ and q["case"] != K_SOUS], 0))
                r0 = pt(centre_s, centre_k, ecart)
                a = C.unite(pt(vers_s, vers_k, ecart) - r0)
                n = C.unite(np.array([0, s * 1., .25]))
                R = C.aligne(axe, u, a, n)
                self.pli[os_] = (r0 - R @ (racines - self.tete_os(os_, c)), a, n, R)

            self._c = c
            groupe(f"cb_{c}", .092, .058, .017, -.06, .052)
            groupe(f"ca_{c}", .082, .012, .017, -.07, .004)
            groupe(f"cm_{c}", .098, -.040, .014, -.05, -.052)
            # bras repliés (cachés sous les couvertures)
            a0 = self.art[c]
            vers = lambda s_, k_: self.p(s_ * bs, k_ * ks, s * .7 * self.f.get("epaule", (0, 0, .078 * self.gros))[2])
            n = C.unite(np.array([0, s * 1., .2]))
            self.pli[f"aile_bras_{c}"] = C.aligne(C.unite(a0[1] - a0[0]), u, C.unite(vers(-.02, .025) - vers(.115, .05)), n)
            self.pli[f"aile_avant_{c}"] = C.aligne(C.unite(a0[2] - a0[1]), u, C.unite(vers(.105, -.01) - vers(-.02, .025)), n)
            self.pli[f"aile_main_{c}"] = C.aligne(C.unite(a0[3] - a0[2]), u, C.unite(vers(-.01, -.04) - vers(.105, -.01)), n)

    def tete_os(self, os_, c):
        ep, co, po, bt = self.art[c]
        return {"cb": ep, "ca": co, "cm": po}[os_[:2]]

    # ------------------------------------------------------------- squelette
    def _squelette(self):
        L, g, f = self.L, self.gros, self.f
        p, d = self.p, self.d
        H = self.H
        pts = [self.xz(*q) for q in f["cou_xz"]] if "cou_xz" in f else [p(*q) for q in f.get("cou", [(.155, .035)])]
        self.cou = ["cou"] if len(pts) == 1 else [f"cou{i + 1}" for i in range(len(pts))]
        tete = H - np.array([.45 * self.rt * L, 0, .15 * self.rt * L])
        qb = f.get("queue_pos", (-.195, .022))
        o = [("racine", None, (0, 0, 0)), ("bassin", "racine", self.Ctr), ("poitrine", "bassin", p(*f.get("poitrine", (.07, .0))))]
        o += [(n, "poitrine" if i == 0 else self.cou[i - 1], q) for i, (n, q) in enumerate(zip(self.cou, pts))]
        o += [("tete", self.cou[-1], tete), ("bec_bas", "tete", self.bec_base - np.array([.015 * L, 0, .012 * L])),
              ("huppe", "tete", H + np.array([-.1 * self.rt, 0, .7 * self.rt]) * L),
              ("queue", "bassin", p(*qb))]
        o += [("queue_L", "queue", p(qb[0] - .005, qb[1], .012)), ("queue_R", "queue", p(qb[0] - .005, qb[1], -.012))]
        for s, c in ((1, "L"), (-1, "R")):
            ep, co, po, bt = self.art[c]
            o += [(f"oeil_{c}", "tete", self.oe * [1, s, 1]), (f"aile_bras_{c}", "poitrine", ep), (f"aile_avant_{c}", f"aile_bras_{c}", co), (f"aile_main_{c}", f"aile_avant_{c}", po),
                  (f"cb_{c}", f"aile_bras_{c}", ep), (f"ca_{c}", f"aile_avant_{c}", co), (f"cm_{c}", f"aile_main_{c}", po)]
            for pl in self.plumes:
                if pl["cote"] == s and pl["os"][0] in "pst":
                    par = {"p": "aile_main", "s": "aile_avant", "t": "aile_bras"}[pl["os"][0]]
                    o.append((pl["os"], f"{par}_{c}", pl["racine"]))
            (hx, hz), (gx, gz), (cx, cz), (px, pz), py = f.get("patte_pts", ((-.02, -.050), (.072, -.098), (-.022, .115 * self.patte), (.022, .016), .066))
            x0, z0 = self.Ctr[0], self.Ctr[2]
            hanche = np.array([x0 + hx * L, s * py * .83 * L, z0 + hz * L])
            genou = np.array([x0 + gx * L, s * py * 1.03 * L, z0 + gz * L])
            cheville = np.array([x0 + cx * L, s * py * .97 * L, cz * L])
            pied = np.array([x0 + px * L, s * py * 1.06 * L, pz * L])
            self.patte_art = getattr(self, "patte_art", {})
            self.patte_art[c] = (hanche, genou, cheville, pied)
            o += [(f"cuisse_{c}", "bassin", hanche), (f"jambe_{c}", f"cuisse_{c}", genou), (f"tarse_{c}", f"jambe_{c}", cheville), (f"pied_{c}", f"tarse_{c}", pied),
                  (f"doigts_{c}", f"pied_{c}", pied + np.array([.012 * L, 0, 0])), (f"pouce_{c}", f"pied_{c}", pied - np.array([.010 * L, 0, 0]))]
        self.sq = C.Squelette(o)

    # ------------------------------------------------------------- maillage
    def maillage(self):
        f, L, g = self.f, self.L, self.gros
        p, u, d, H, sq = self.p, self.u, self.d, self.H, self.sq
        rng = C.rng("oiseau", f["id"])
        ma = M.Maillage(sq)
        rt = self.rt * L
        huppe = f.get("huppe", 0.)
        # ---- corps sculpté
        bas = np.array([-.34 * L, -.19 * L * g, self.Ctr[2] - .24 * L])
        haut = np.array([H[0] + .14 * L, .19 * L * g, H[2] + (.14 + huppe) * L])
        S = M.Sculpture(bas, haut, L / f.get("finesse", 165))
        S.tube([(*p(s, k), w * L, h * L) for s, k, w, h in self.profil], .045 * L, "corps", haut=u)
        if len(self.cou) == 1:
            S.tube([(*p(.11, .010), .082 * L * g, .088 * L * g), (*(p(.19, .050) * .5 + H * .5), rt * .92, rt * .95), (*H, rt * .90, rt * .92)], .04 * L, "cou")
        else:
            r_ = f["cou_rayons"]
            pts = [p(.11, .012)] + [sq.tete[sq.i[n]] for n in self.cou] + [H]
            S.tube([(*q, r_[i] * L * .92, r_[i] * L) for i, q in enumerate(pts)], .03 * L, "cou", n=34)
        S.oeuf(H, (rt * 1.06, rt * .92, rt * .95), .03 * L, "tete")
        S.oeuf(H + np.array([rt * .46, 0, -rt * .08]), (rt * .66, rt * .60, rt * .60), .025 * L, "tete")
        cu = f.get("cuisses", 1.)
        for s in (1, -1):
            h, ge, ch, _ = self.patte_art["L" if s > 0 else "R"]
            S.tube([(*(h + [0, -s * .012 * L, .025 * L]), .046 * L * cu, .050 * L * cu), (*ge, .030 * L * cu, .032 * L * cu), (*(ge * .45 + ch * .55), .016 * L * cu, .016 * L * cu)], .025 * L, "cuisse")
            S.oeuf(self.oe * [1, s, 1] + [0, s * .25 * self.r_oeil, 0], (self.r_oeil * 1.12,) * 3, .006 * L, "x", False, creuse=True)
        if huppe:
            S.tube([(*(H + [rt * .30, 0, rt * .62]), rt * .42, rt * .34), (*(H + [-rt * .45, 0, rt * .80 + huppe * L * .45]), rt * .26, rt * .24),
                    (*(H + [-rt * 1.15, 0, rt * .75 + huppe * L * .85]), rt * .06, rt * .06)], .03 * L, "huppe")
        P = S.maillage(3)
        V, E = P.V, P.E
        noms = np.array(P.noms, dtype=object)
        et = noms[P.q]
        H_ = sq.tete
        os_ = lambda n: sq.tete[sq.i[n]]
        chaine = [os_(n) for n in self.cou] + [os_("tete")]
        seg_cou = {n: (chaine[i], chaine[i + 1], f.get("cou_poids", .08) * L) for i, n in enumerate(self.cou)}
        regles = {
            "corps": {"bassin": (p(-.16, 0), p(.02, 0), .11 * L), "poitrine": (p(.06, 0), p(.14, .02), .10 * L), "queue": (p(-.27, .02), p(-.21, .02), .045 * L), self.cou[0]: (chaine[0], chaine[1], .05 * L)},
            "cou": {"poitrine": (p(.05, 0), p(.10, .01), .07 * L), **seg_cou, "tete": (H, H + [rt * .3, 0, 0], .06 * L)},
            "tete": {"tete": (os_("tete"), H + [rt, 0, 0], .09 * L), self.cou[-1]: (chaine[-2], os_("tete") - [rt * .5, 0, rt * .2], .04 * L)},
            "huppe": {"huppe": (H + [-rt * .2, 0, rt * 1.0], H + [-rt * 1.2, 0, rt + huppe * L], .05 * L), "tete": (H, H + [rt * .3, 0, 0], .03 * L)},
        }
        W = M.poids_peau(sq, V, E, np.where(et == "cuisse", "corps", et), {k: v for k, v in regles.items()}, lisse=8)
        # le crâne suit l'os de tête seul : l'oeil, le bec et la crête sont rigides, une peau restée en partie sur le cou les laisse sortir
        a_tete = C.lisse(rt * 1.45, rt * 1.05, M.dist_segment(V, H, H + np.array([rt * .5, 0, -rt * .1])))[:, None]
        W = W * (1 - a_tete)
        W[:, sq.i["tete"]] += a_tete[:, 0]
        for c, s in (("L", 1), ("R", -1)):
            i = np.flatnonzero((et == "cuisse") & (V[:, 1] * s > 0))
            if not len(i):
                continue
            h, ge, ch, _ = self.patte_art[c]
            W[i] = 0
            t = C.lisse(h[2] + .015 * L, ge[2] - .01 * L, V[i, 2])          # du corps (haut) à la jambe (bas)
            b = C.lisse(ge[2] + .012 * L, ge[2] - .028 * L, V[i, 2])
            W[i, sq.i["bassin"]] = 1 - t
            W[i, sq.i[f"cuisse_{c}"]] = t * (1 - b)
            W[i, sq.i[f"jambe_{c}"]] = t * b
        nf = len(P.F)
        ma.ajoute("corps", V, P.F, W)
        ma.sommets_corps, ma.etiquettes = len(V), et

        # ---- duvet : petites plumes qui brisent la silhouette, à la couleur de la peau qu'elles couvrent
        Fq = P.F4
        a, b_, c_ = V[Fq[:, 0]], V[Fq[:, 1]], V[Fq[:, 2]]
        aire = np.linalg.norm(np.cross(b_ - a, c_ - a), axis=1)
        centre = V[Fq].mean(1)
        normales = C.unite(P.N[Fq].sum(1))
        hb_ = (centre - self.bec_base) @ np.array([1., 0, 0])
        aire = aire * (np.linalg.norm(np.abs(centre) - np.abs(self.oe), axis=1) > self.r_oeil * 2.0) * (hb_ < -.035 * L)
        q_ = (centre - self.Ctr) / L                                         # pas de duvet sous l'aile repliée
        sc_, kc_ = q_ @ d, q_ @ u
        bs_, ks_ = f.get("repli", (1., g))
        sous_aile = (sc_ > -.22 * bs_) & (sc_ < .12 * bs_) & (kc_ > -.055 * ks_) & (kc_ < .10 * ks_) & (np.abs(q_[:, 1]) > .055 * ks_)
        aire = aire * np.where(sous_aile, .08, 1.)
        n_c = f.get("duvet", 1500)
        idx = rng.choice(nf, n_c, p=aire / aire.sum())
        sens_de = lambda q: C.unite(-d - .12 * u) if np.linalg.norm(q - H) > rt * 1.35 else C.unite(C.unite(q - (H + [rt * 1.1, 0, 0])) - d * .3)
        for i in idx:
            pts = V[Fq[i]]
            w = rng.dirichlet((1, 1, 1, 1))
            q, n = w @ pts, normales[i]
            sens = sens_de(q)
            sens = C.unite(sens - n * (sens @ n) + rng.normal(0, .06, 3))
            tete_ = np.linalg.norm(q - H) < rt * 1.35
            lg = L * (f.get("duvet_tete", .019) if tete_ else f.get("duvet_corps", .033)) * rng.uniform(.75, 1.25)
            la = lg * f.get("duvet_large", .24)
            cote = np.cross(sens, n)
            base = q - n * (.0016 if tete_ else .0028) * L - sens * lg * .34
            bout = q + sens * lg * .66 + n * lg * (0. if tete_ else .012)
            Vc = [base - cote * la * .6, base + cote * la * .6, q + sens * lg * .20 + cote * la + n * lg * .006, bout, q + sens * lg * .20 - cote * la + n * lg * .006]
            poids = w @ W[Fq[i]]
            ma.ajoute("duvet", Vc, [(0, 1, 2, 4), (4, 2, 3)], np.tile(poids, (5, 1)))
            ma.uv[-1] = ("r", int(i))
            ma.uv[-2] = ("r", int(i))

        # ---- bec : deux mandibules
        lb, hb, wb, croc = f["bec"]
        b0 = self.bec_base
        t = np.linspace(0, 1, 7)
        pr = (1 - t ** 1.5) ** .85
        axe = np.stack([b0[0] - .020 * L + (lb + .020) * L * t, 0 * t, b0[2] + hb * L * .14 * (1 - t) - lb * L * croc * .5 * t ** 3 - .004 * L * t], 1)
        Vb, Fb, _ = M.tube(axe, wb * L * pr * 1.10 + .0012 * L, hb * L * .55 * pr + .0012 * L, 12, ecrase_bas=.25, n=9)
        ma.ajoute("bec", Vb, Fb, "tete")
        axe = np.stack([b0[0] - .020 * L + (lb * .91 + .020) * L * t, 0 * t, b0[2] - hb * L * .22 * (1 - t) - lb * L * croc * .34 * t ** 3 - .005 * L], 1)
        Vb, Fb, _ = M.tube(axe, wb * L * pr * .98 + .001 * L, hb * L * .36 * pr + .001 * L, 10, n=9)
        ma.ajoute("bec_inf", Vb, Fb, "bec_bas")

        # ---- yeux (la face arrière du globe porte la paupière : l'oeil se ferme en se retournant)
        for s, c in ((1, "L"), (-1, "R")):
            oe = self.oe * [1, s, 1] - [0, s * self.r_oeil * .30, 0]
            regard = C.unite([.30, s * 1., .06])
            Vo, Fo, uvo = M.globe(oe, self.r_oeil, regard, K_IRIS, 14, 11)
            arr = (Vo - oe) @ regard < -1e-6
            u0, v0, u1, v1 = M.case(K_PAUP)
            w_ = C.unite(np.cross(regard, (0, 0, 1)))
            q = Vo - oe
            uvo = uvo.copy()
            uvo[arr, 0] = (u0 + u1) / 2 + (q[arr] @ w_) / self.r_oeil * (v1 - v0) / 2
            uvo[arr, 1] = (v0 + v1) / 2 + q[arr, 2] / self.r_oeil * (v1 - v0) / 2
            ma.ajoute("oeil", Vo, Fo, f"oeil_{c}", uvo)

        # ---- pattes et doigts
        pat = f.get("grosseur_patte", 1.)
        for s, c in ((1, "L"), (-1, "R")):
            h, ge, ch, pi = self.patte_art[c]
            axe = np.array([ge * .55 + ch * .45, ge * .2 + ch * .8, ch, ch * .5 + pi * .5, pi])
            r = np.array(f.get("tarse_rayons", [.0135, .0105, .0140, .0090, .0118])) * L * pat
            Vt, Ft, ft = M.tube(axe, r, r, 8, haut=(1, 0, 0), n=17, bouts=(True, True))
            Wt = np.zeros((len(Vt), len(sq)), np.float32)
            sous = C.lisse(.30, .50, ft)
            Wt[:, sq.i[f"jambe_{c}"]] = 1 - sous
            Wt[:, sq.i[f"tarse_{c}"]] = sous
            ma.ajoute("patte", Vt, Ft, Wt)
            for ang, lg in f.get("doigts", DOIGTS):
                a = math.radians(ang)
                e = np.array([math.cos(a), math.sin(a) * s, 0])
                bas_ = lambda q: np.array([q[0], q[1], max(q[2], .004 * L)])
                pts = [pi, pi + e * lg * L * .36 + [0, 0, -.001 * L], pi + e * lg * L * .70 + [0, 0, -.006 * L], pi + e * lg * L + [0, 0, -.006 * L]]
                pts = [bas_(q) for q in pts]
                Vd, Fd, _ = M.tube(pts, np.array([.0100, .0082, .0075, .0062]) * L * pat, None, 7, n=10)
                os_d = f"pouce_{c}" if ang == 180 else f"doigts_{c}"
                ma.ajoute("patte", Vd, Fd, os_d)
                bout = pts[-1]
                Vg, Fg, _ = M.tube([bout, bout + e * .016 * L + [0, 0, .001 * L], bout + e * .026 * L + [0, 0, -(bout[2] - .001 * L)]], np.array([.0052, .0036, .0006]) * L, None, 6, n=6)
                ma.ajoute("griffe", Vg, Fg, os_d)

        # ---- os des ailes (bord d'attaque)
        for s, c in ((1, "L"), (-1, "R")):
            ep, co, po, bt = self.art[c]
            pts = [ep, co, po, bt]
            Va, Fa, fa = M.tube(pts, np.array([.028, .020, .014, .005]) * L, np.array([.017, .012, .008, .003]) * L, 8, haut=u, n=19)
            Wa = np.zeros((len(Va), len(sq)), np.float32)
            a_ = C.lisse(.27, .40, fa)
            b2 = C.lisse(.61, .72, fa)
            Wa[:, sq.i[f"aile_bras_{c}"]] = 1 - a_
            Wa[:, sq.i[f"aile_avant_{c}"]] = a_ * (1 - b2)
            Wa[:, sq.i[f"aile_main_{c}"]] = b2
            ma.ajoute("aile", Va, Fa, Wa)

        # ---- plumes des ailes
        flanc = self.carte_flanc(V[et != "cuisse"]) if self.lisse else None
        dessus_corps = self.carte_dos(V[et == "corps"]) if self.lisse else None
        for pl in self.plumes:
            Vp, Fp, uvp = M.plume(pl["racine"] - pl["axe"] * pl["long"] * .04, pl["axe"], pl["normale"], pl["long"] * 1.04, pl["large"], pl["forme"], pl["case"], courbure=.02, creux=.10)
            if self.lisse and pl["case"] != K_SOUS:
                Vp, Fp, uvp = self.epouse(pl, Vp, uvp, flanc, dessus_corps)
            ma.ajoute("plume", Vp, Fp, pl["os"], uvp)
        # ---- queue : douze rectrices, les centrales dessus
        lq = f.get("queue", .42) * L
        base = p(*f.get("queue_pos", (-.195, .022)))
        ti = math.radians(f.get("queue_inc", 20.))
        axe0 = np.array([-math.cos(ti), 0, -math.sin(ti)])
        up0 = np.array([-math.sin(ti), 0, math.cos(ti)])
        forme_q = f.get("forme_queue", "ronde")
        for k in range(6):
            for s, c in ((1, "L"), (-1, "R")):
                q = (k + .5) / 6
                if forme_q == "toit":                       # poule : deux pans dressés, pointes vers le haut et l'arrière
                    ang = math.radians(f.get("queue_inc", -40.) + 9 * k)
                    ax = C.unite(np.array([-math.cos(ang), s * (.05 + .015 * k), -math.sin(ang)]))
                    nrm = C.unite(np.array([0, s * 1., .35]))
                    racine = base + np.array([-.004 * k * L, s * (.008 + .009 * k) * L, (-.004 - .009 * k) * L])
                    Vp, Fp, uvp = M.plume(racine, ax, nrm, lq * (1. - .05 * k), f.get("queue_large", .052) * L, "ronde" if self.lisse else "rectrice", K_RECTC if k < 3 else K_RECTE,
                                          courbure=.10, creux=.06)
                    ma.ajoute("plume", Vp, Fp, "queue" if k == 0 else f"queue_{c}", uvp)
                    if self.lisse and k < 5:            # couvertures de la queue : la base de l'éventail disparaît sous des plumes rondes du dos
                        for r_, (lg, dk, ecart) in enumerate(((.62, .010, .016), (.44, -.022, .020))):
                            a2 = C.unite(ax + np.array([0, s * .05, -.10 - .10 * r_]))
                            q_ = racine + np.array([.012 * L, s * ecart * L * (1 - .10 * k), (dk - .006 * k) * L])
                            Vp, Fp, uvp = M.plume(q_, a2, nrm, lq * lg * (1. - .06 * k), .030 * L, "ronde", K_COUVM, courbure=.16, creux=.10)
                            ma.ajoute("plume", Vp, Fp, "queue" if k == 0 else f"queue_{c}", uvp)
                    continue
                ax = C.unite(axe0 + np.array([0, s * .022 * k, 0]))
                lg = lq * (1.0 - (.16 if forme_q == "ronde" else .02 if forme_q == "droite" else -.10) * q ** 2)
                racine = base + np.array([0, s * (.004 + .0062 * k) * L, 0]) + up0 * (.010 - .0022 * k) * L
                os_q = "queue" if k == 0 else f"queue_{c}"
                Vp, Fp, uvp = M.plume(racine, ax, up0, lg, .030 * L, "rectrice", K_RECTC if k < 2 else K_RECTE, courbure=.03, creux=.08)
                ma.ajoute("plume", Vp, Fp, os_q, uvp)
            # couvertures de la queue
        for k in range(7):
            q = (k - 3) / 3
            for n_, dk, lg in ((up0, .020, .17), (-up0, -.014, .13)):
                ax = C.unite(axe0 + np.array([0, q * .10, 0]))
                long_ = lg * L * f.get("couv_queue", 1.) * f.get("couv_court", 1.)
                Vp, Fp, uvp = M.plume(base + p(.03, -.004 + dk * .8, q * .030) - self.Ctr, ax, n_, long_, .026 * L, "ronde" if self.lisse else "couverture",
                                      K_COUVM if dk > 0 else K_SOUS, courbure=.16 if self.lisse else .05, creux=.20)
                ma.ajoute("plume", Vp, Fp, "queue", uvp)
        self.ornements(ma)
        return ma

    def carte_flanc(self, Vb):
        """Demi-largeur de la peau du corps vue de côté : grille (x, z) -> |y| maximal."""
        pas = self.L * .012
        x0, z0 = Vb[:, 0].min() - 2 * pas, Vb[:, 2].min() - 2 * pas
        nx, nz = int((Vb[:, 0].max() - x0) / pas) + 4, int((Vb[:, 2].max() - z0) / pas) + 4
        G = np.zeros((nx, nz))
        np.maximum.at(G, (((Vb[:, 0] - x0) / pas).astype(int), ((Vb[:, 2] - z0) / pas).astype(int)), np.abs(Vb[:, 1]))
        for _ in range(2):                                       # comble les trous et arrondit
            G2 = G.copy()
            for ax in (0, 1):
                for dc in (-1, 1):
                    G2 = np.maximum(G2, np.roll(G, dc, ax) * .93)
            G = G2
        return x0, z0, pas, G

    def carte_dos(self, Vb):
        """Hauteur du dos le long du corps (sans le cou) : aucune plume repliée ne doit se dresser au-dessus."""
        pas = self.L * .025
        x0 = Vb[:, 0].min()
        H = np.full(int((Vb[:, 0].max() - x0) / pas) + 1, -1e9)
        np.maximum.at(H, ((Vb[:, 0] - x0) / pas).astype(int), Vb[:, 2])
        return x0 + pas / 2 + pas * np.arange(len(H)), H

    def epouse(self, pl, Vp, uvp, flanc, dos_):
        """Repliées, les plumes sont des lames rigides posées à des écartements différents : un escalier de lattes. Chaque lame est subdivisée
        puis courbée pour coller au flanc une fois l'aile au repos (la pose repliée est rigide : on la prévoit et on revient en arrière)."""
        L = self.L
        n = len(Vp) // 3
        A = np.asarray(Vp, float).reshape(n, 3, 3)
        T = np.asarray(uvp, float).reshape(n, 3, 2)
        fin = lambda X: np.stack([X[:, 0], (X[:, 0] + X[:, 1]) / 2, X[:, 1], (X[:, 1] + X[:, 2]) / 2, X[:, 2]], 1)
        long_ = lambda X: np.concatenate([np.stack([X[:-1], (X[:-1] + X[1:]) / 2], 1).reshape(-1, *X.shape[1:]), X[-1:]])
        A, T = fin(A), fin(T)                                      # en travers seulement : le long, la lame a déjà ses stations
        m = len(A)
        V = A.reshape(-1, 3)
        pli = self.pli[pl["os"]]
        R = pli[3] if len(pli) > 3 else C.aligne(pl["axe"], pl["normale"], pli[1], pli[2])
        tete = self.sq.tete[self.sq.i[pl["os"]]]
        W = pli[0] + (V - tete) @ R.T
        x0, z0, pas, G = flanc
        xd, Hd = dos_
        haut = np.interp(W[:, 0], xd, Hd) + .012 * L
        W[:, 2] = np.where((W[:, 0] > xd[0]) & (W[:, 0] < xd[-1]), np.minimum(W[:, 2], haut + (W[:, 2] - haut).clip(0) * .12), W[:, 2])
        gx = np.clip((W[:, 0] - x0) / pas - .5, 0, G.shape[0] - 1.001)
        gz = np.clip((W[:, 2] - z0) / pas - .5, 0, G.shape[1] - 1.001)
        i, k = gx.astype(int), gz.astype(int)
        fx, fz = gx - i, gz - k
        surf = (G[i, k] * (1 - fx) * (1 - fz) + G[i + 1, k] * fx * (1 - fz) + G[i, k + 1] * (1 - fx) * fz + G[i + 1, k + 1] * fx * fz)
        nom = pl["nom"][:-1]
        couche = {"p": .005, "s": .0085, "t": .0105, "cg": .012, "mg": .012, "cm": .0135, "mm": .0135, "bb": .015, "cp": .0150, "cq": .0162}
        ep = next(v for k_, v in sorted(couche.items(), key=lambda q: -len(q[0])) if nom.startswith(k_))
        rang = int(pl["nom"][-1])
        ep = (ep - .00025 * rang) * L
        dessus = np.tile(np.array((0, .5, 1., .5, 0)), m) * .0009 * L                  # nervure à peine relevée
        cote = pl["cote"]
        y = cote * np.maximum(surf + ep + dessus, .004 * L)
        sur_le_corps = np.clip(surf / (.035 * L), 0, 1)           # au-delà du corps (bout des rémiges), la lame garde sa place
        W[:, 1] = W[:, 1] * (1 - sur_le_corps) + y * sur_le_corps
        V = tete + (W - pli[0]) @ R
        F = [(a * 5 + b, (a + 1) * 5 + b, (a + 1) * 5 + b + 1, a * 5 + b + 1) for a in range(m - 1) for b in range(4)]
        return V, F, T.reshape(-1, 2)

    def ornements(self, ma):
        """Crête et barbillons (gallinacés), aigrettes et brins (échassiers)."""
        f, L, H = self.f, self.L, self.H
        rt = self.rt * L
        if f.get("crete"):
            h = f["crete"]                                    # hauteur de la crête (en rayons de tête)
            xs = np.array([1.05, .80, .62, .42, .22, .02, -.18, -.40, -.62, -.80])
            zs = np.array([.62, .84, .92, .98, .96, .92, .80, .66, .45, .25])
            dents = np.array([.02, .45, .08, .66, .10, .72, .12, .55, .05, .10]) * h
            V, F = [], []
            for x, z, dn in zip(xs, zs, dents):
                for y, q in ((.075, 0), (.050, .55), (0, 1.), (-.050, .55), (-.075, 0)):
                    V.append(H + np.array([x * rt, y * rt * (1.6 - q), (z - .10 + (dn + .10) * q) * rt]))
            for i in range(len(xs) - 1):
                for j in range(4):
                    a = 5 * i + j
                    F.append((a, a + 5, a + 6, a + 1))
            ma.ajoute("crete", V, F, "huppe")
            for s in (1, -1):
                pts = [H + np.array([.92, s * .16, -.40]) * rt, H + np.array([.90, s * .20, -.85]) * rt, H + np.array([.82, s * .22, -1.35]) * rt, H + np.array([.74, s * .20, -1.62]) * rt]
                V, F, _ = M.tube(pts, np.array([.09, .17, .25, .06]) * rt * h, np.array([.07, .09, .11, .05]) * rt, 8, haut=(0, 0, 1), n=9)
                ma.ajoute("crete", V, F, "tete")
                V, F, _ = M.tube([H + np.array([-.05, s * .86, -.34]) * rt, H + np.array([-.16, s * .90, -.52]) * rt, H + np.array([-.20, s * .84, -.78]) * rt], np.array([.14, .17, .04]) * rt, np.array([.07, .08, .03]) * rt, 8, haut=(1, 0, 0), n=7)
                ma.ajoute("crete", V, F, "tete")
        if f.get("aigrettes"):
            p, rng = self.p, C.rng("brins", f["id"])
            for s in (1, -1):                                 # deux plumes noires effilées, de l'arrière de l'oeil vers la nuque
                for k, (lg, dz) in enumerate(((.13, .0), (.09, .012))):
                    a = H + np.array([-.55 * rt, s * (.52 - .1 * k) * rt, (.55 - .2 * k) * rt])
                    pts = [a + np.array([.6 * rt, 0, .05 * rt]), a, a + np.array([-.45 * lg, s * .004, .004 - dz]) * L, a + np.array([-lg, s * .006, -.030 - dz]) * L]
                    V, F, _ = M.tube(pts, np.array([.004, .0045, .0026, .0003]) * L, np.array([.0012, .0014, .0010, .0002]) * L, 6, n=10)
                    ma.ajoute("brin_noir", V, F, "tete")
            cou0 = self.sq.tete[self.sq.i[self.cou[0]]]
            for k in range(46):                              # brins du jabot, qui pendent
                a = cou0 + np.array([rng.uniform(.012, .045), rng.uniform(-.026, .026), rng.uniform(-.045, .055)]) * L
                lg = rng.uniform(.055, .11)
                pts = [a, a + np.array([.012, rng.normal(0, .006), -lg * .5]) * L, a + np.array([.002, rng.normal(0, .010), -lg]) * L]
                V, F, _ = M.tube(pts, np.array([.0028, .0018, .0002]) * L, np.array([.0008, .0006, .0001]) * L, 4, n=6, bouts=(False, False))
                ma.ajoute("brin_clair" if k % 3 else "brin_noir", V, F, "poitrine")
            for k in range(54):                              # longues plumes du dos, couchées sur les ailes
                a = p(rng.uniform(-.02, .09), rng.uniform(.052, .078) * 1., rng.normal(0, .030))
                lg = rng.uniform(.10, .20)
                e = C.unite(-self.d + np.array([0, rng.normal(0, .14), -.05]))
                pts = [a, a + e * lg * .5 * L + [0, 0, .012 * L], a + e * lg * L + [0, 0, -.004 * L]]
                V, F, _ = M.tube(pts, np.array([.0035, .0028, .0003]) * L, np.array([.0009, .0008, .0001]) * L, 4, n=7, bouts=(False, False))
                ma.ajoute("brin_dos", V, F, "poitrine" if k % 2 else "bassin")

    # ------------------------------------------------------------- peinture
    def peintre(self, robe):
        return Peintre(self, robe)


class Peintre:
    """Couleurs, rugosité et relief d'un oiseau. robe : fiches_oiseaux.Robe (couleurs sRGB par zone anatomique)."""
    force_atlas = 1.0

    def __init__(self, oi, robe):
        self.oi, self.robe = oi, robe
        self.pas_relief = oi.L * .0022

    def coords(self, P, N):
        o = self.oi
        L = o.L
        q = (P - o.Ctr) / L
        s, k, y = q @ o.d, q @ o.u, q[:, 1]
        kc = np.interp(s, [a[0] for a in o.profil], [a[1] for a in o.profil])
        th = np.degrees(np.arctan2(np.abs(y), k - kc))
        h = (P - o.H) / (o.rt * L)
        # cou : distance à la chaîne (en fraction de L), place le long (0 base -> 1 tête), devant (+) ou derrière (-)
        ch = [o.p(.11, .012)] + [o.sq.tete[o.sq.i[n]] for n in o.cou] + [o.H]
        dc, fc, av = np.full(len(P), 1e9), np.zeros(len(P)), np.zeros(len(P))
        for i, (a, b) in enumerate(zip(ch[:-1], ch[1:])):
            ab = b - a
            t = np.clip((P - a) @ ab / max(ab @ ab, 1e-12), 0, 1)
            v = P - (a + t[:, None] * ab)
            d = np.linalg.norm(v, axis=1) / L
            m = d < dc
            devant = C.unite(np.array([ab[2], 0, -ab[0]]))
            dc[m], fc[m], av[m] = d[m], (i + t[m]) / (len(ch) - 1), (v[m] @ devant) / L
        hanche, genou = o.patte_art["L"][:2]
        M_ = np.stack([P[:, 0], np.abs(P[:, 1]), P[:, 2]], 1)          # distance à la cuisse (un côté suffit)
        t = np.clip((M_ - hanche) @ (genou - hanche) / max((genou - hanche) @ (genou - hanche), 1e-12), 0, 1)
        dcu = np.linalg.norm(M_ - (hanche + t[:, None] * (genou - hanche)), axis=1) / L
        return dict(dcu=dcu, dc=dc, fc=fc, av=av, s=s, k=k, y=y, th=th, hx=h[:, 0], hy=np.abs(h[:, 1]), hz=h[:, 2], dh=np.linalg.norm(h, axis=1),
                    oeil=np.linalg.norm((np.abs(P) - np.abs(o.oe)) / o.r_oeil, axis=1), nz=N[:, 2], n=len(P))

    def plumage(self, P, part, noms):
        """Écailles de plumes couchées : (ombrage multiplicatif, relief 0..1)."""
        o = self.oi
        L = o.L
        h = (P - o.H) / L
        tete = np.linalg.norm(h, axis=1) < o.rt * 1.35
        q = (P - o.Ctr) / L
        # corps : (abscisse le long de l'axe, arc autour) ; tête : autour de l'axe du bec
        a = np.where(tete, -h[:, 0] / .032, -(q @ o.d) / .046)
        ang = np.where(tete, np.arctan2(h[:, 1], h[:, 2]) * o.rt / .011, np.arctan2(q[:, 1], q @ o.u) * .11 / .024)
        br = C_bruit(P, 37. / L * .17, 3)
        a = a + .35 * br
        ang = ang + .5 * np.floor(a) + .3 * C_bruit(P, 37. / L * .17, 9)
        fa, fb = a - np.floor(a), ang - np.floor(ang) - .5
        bord = C.lisse(.62, 1.0, fa + 1.3 * fb * fb)
        tirage = C_alea(np.floor(a), np.floor(ang))
        barbe = np.sin((ang * 9 + fa * 4) * math.pi) * .5 + .5
        ombre = (1 + .12 * (tirage - .5)) * (1 - .10 * bord) * (1 + .09 * (barbe - .5)) * (1 + .07 * (fa - .4)) * (1 + .09 * C_bruit(P, 14. / L * .17, 5))
        relief = fa * (1 - bord) + .18 * barbe * (1 - bord)
        ras = np.where(tete, .3, 1.)                  # sur la tête, les plumes sont rases : sans cela on voit des côtes comme un tricot
        return 1 + (ombre - 1) * np.where(tete, .45, 1.), relief * ras

    def corps(self, P, N, part, noms):
        o, R = self.oi, self.robe
        n = len(P)
        nom = np.array(noms, dtype=object)[part]
        c = self.coords(P, N)
        rgb = np.zeros((n, 3))
        rug = np.full(n, .76 if o.lisse else .62)
        ombre, _ = self.plumage(P, part, noms)
        m = np.isin(nom, ["corps", "duvet", "aile", "plume"])
        rgb = R.corps(c) * ombre[:, None]
        # anneau nu autour de l'oeil
        a = C.lisse(1.55, 1.15, c["oeil"])
        rgb = C.melange(rgb, R.tour_oeil, a)
        L = o.L
        cr = nom == "crete"
        if cr.any():
            rgb[cr] = np.asarray(R.crete) * (1 + .16 * C_bruit(P[cr], 230 / L * .17, 6))[:, None]
            rug[cr] = .45
        for bn, coul_ in (("brin_noir", (.05, .05, .07)), ("brin_clair", (.82, .82, .80)), ("brin_dos", (.55, .60, .66))):
            i_ = nom == bn
            rgb[i_] = coul_
        bec = np.isin(nom, ["bec", "bec_inf"])
        if bec.any():
            t = np.clip((P[bec, 0] - o.bec_base[0]) / (o.f["bec"][0] * L), 0, 1)
            coul = C.melange(R.bec_base, R.bec_bout, C.lisse(.35, 1.0, t)) * np.where(nom[bec] == "bec_inf", .84, 1.)[:, None]
            haut = P[bec, 2] - (o.bec_base[2] - o.f["bec"][1] * L * .05)
            coul = coul * (1 - .20 * C.lisse(.012 * L, -.002 * L, np.abs(haut)))[:, None] * (1 + .12 * C_bruit(P[bec], 300 / L * .17, 2))[:, None]
            narine = np.linalg.norm((np.abs(P[bec]) - np.abs(o.bec_base + [.012 * L, .016 * L, .012 * L])) / L, axis=1) < .0065
            coul[narine] = coul[narine] * .35
            rgb[bec] = coul
            rug[bec] = .30
        pat = np.isin(nom, ["patte", "griffe"])
        if pat.any():
            Q = P[pat]
            joint = joints_ecailles(Q, L)                    # écussons en bandes en travers du tarse et des doigts
            coul = np.asarray(R.patte) * (1 - .26 * joint + .14 * C_bruit(Q, 260 / L * .17, 4) + .08 * C_bruit(Q, 700 / L * .17, 5))[:, None]
            coul[nom[pat] == "griffe"] = np.asarray(R.patte) * .45
            rgb[pat] = coul
            rug[pat] = .45
        return rgb, rug

    def relief(self, P, part, noms):
        o = self.oi
        nom = np.array(noms, dtype=object)[part]
        L = o.L
        _, rel = self.plumage(P, part, noms)
        h = rel * L * .0036
        pat = np.isin(nom, ["patte", "griffe"])
        if pat.any():
            Q = P[pat]
            h[pat] = (1 - joints_ecailles(Q, L) + .35 * C_bruit(Q, 700 / L * .17, 5)) * L * .0012
        cr = nom == "crete"
        h[cr] = C_bruit(P[cr], 260 / L * .17, 7) * L * .0015
        h[np.char.startswith(nom.astype(str), "brin")] = 0
        bec = np.isin(nom, ["bec", "bec_inf"])
        h[bec] = C_bruit(P[bec], 120 / L * .17, 8) * L * .0004
        return h

    def atlas(self, t, a, case):
        R = self.robe
        n = len(t)
        if case == K_IRIS:
            # disque : centre au milieu de la case ; a : vertical normalisé, t : horizontal sur toute la demi-largeur
            u0, v0, u1, v1 = M.case(case)
            x = (t - .5) * (u1 - u0) / ((v1 - v0) / 2)
            r = np.hypot(x, a * .92)
            rgb = C.melange(np.tile(R.iris, (n, 1)), np.asarray(R.iris) * .45, C.lisse(.45, .85, r))
            rgb[r < .42] = (.015, .012, .012)
            rgb = C.melange(rgb, (.05, .04, .035), C.lisse(.82, .95, r))
            return rgb, np.full(n, .06), np.zeros(n)
        if case == K_PAUP:
            u0, v0, u1, v1 = M.case(case)
            x = (t - .5) * (u1 - u0) / ((v1 - v0) / 2)
            rgb = np.tile(np.asarray(R.paupiere, float), (n, 1))
            rgb *= (1 - .65 * C.lisse(.11, .03, np.abs(a * .92 + .10 * x * x)))[:, None]
            return rgb, np.full(n, .6), np.zeros(n)
        kind = ["prim", "sec", "tert", "couvg", "couvm", "rectc", "recte", "sous"][case]
        st = R.plume[kind]
        rgb = np.tile(np.asarray(st["base"], float), (n, 1))
        aa = np.abs(a)
        if "bord" in st:                                    # liseré clair sur la marge externe
            rgb = C.melange(rgb, st["bord"], C.lisse(.45, .85, a) * st.get("force_bord", 1.) * C.lisse(.06, .3, t) * (.55 if self.oi.lisse else 1.))
        if "barres" in st:
            coul, pas, depuis = st["barres"]
            b = C.lisse(.55, .75, np.sin((t - .02 * aa) * pas * math.pi * 2)) * C.lisse(depuis, depuis + .08, t)
            rgb = C.melange(rgb, coul, b)
        if "bout" in st:
            coul, depuis = st["bout"]
            rgb = C.melange(rgb, coul, C.lisse(depuis, depuis + .03, t + .03 * aa))
        rgb = C.melange(rgb, np.asarray(st.get("interne", st["base"])) * .82, C.lisse(-.2, -.8, a) * .6)
        barbes = np.sin((t * 46 - aa * 9) * math.pi)
        rachis = C.lisse(.11, .03, aa) * C.lisse(1.0, .75, t)
        doux = self.oi.lisse
        rgb = rgb * (1 + (.05 if doux else .09) * barbes * C.lisse(.08, .2, aa))[:, None] * (1 - (.03 if doux else .10) * C.lisse(.75, 1.0, aa))[:, None]
        if doux and case in (K_COUVG, K_COUVM, K_TERT, K_SEC):   # base à l'ombre, bout éclairé : des écailles souples, pas des raies
            rgb = rgb * (.93 + .13 * C.lisse(.15, .85, t))[:, None]
        rgb = C.melange(rgb, np.asarray(st.get("rachis", np.asarray(st["base"]) * .45)), rachis * (.40 if doux else .85))
        rug = np.full(n, .74 if doux else .55)
        relief = .35 * barbes * C.lisse(.08, .2, aa) + 1.4 * rachis
        if doux:
            relief = relief * .35
        return rgb, rug, relief


# ------------------------------------------------------------------ bruits vectorisés
_T = np.random.default_rng(1920).random((32, 32, 32)).astype(np.float32)


def C_bruit(P, f, g=0):
    """Bruit de valeur lissé, -1 .. 1."""
    q = np.asarray(P) * f + g * 7.31 + 100.
    i = np.floor(q).astype(int)
    fr = q - i
    fr = fr * fr * (3 - 2 * fr)
    res = 0.
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (fr[:, 0] if a else 1 - fr[:, 0]) * (fr[:, 1] if b else 1 - fr[:, 1]) * (fr[:, 2] if c else 1 - fr[:, 2])
                res = res + w * _T[(i[:, 0] + a) % 32, (i[:, 1] + b) % 32, (i[:, 2] + c) % 32]
    return res * 2 - 1


def C_alea(a, b):
    return _T[a.astype(int) % 32, b.astype(int) % 32, (a.astype(int) * 7 + b.astype(int) * 3) % 32]
