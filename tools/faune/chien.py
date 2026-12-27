"""Famille des chiens : le squelette, le maillage et les allures du labrador déjà dans le projet (blender/animaux.py, lu sans le modifier),
repeint en catahoula (chien léopard de Louisiane), et les mouvements qui manquaient.

Le labrador regarde -y dans animaux.py ; tout est calculé là, puis tourné d'un quart de tour (la bête regarde +x, comme le reste de la faune).
Modèle d'origine : « Labrador Dog » de kenchoo, CC BY 4.0 (assets/CREDITS.md) : la mention reste obligatoire pour cette bête.
"""
import math
import sys

import bpy
import numpy as np

import commun as C
import outils_blender as O

sys.path.append(str(C.RACINE / "blender"))
import animaux as A              # noqa: E402  (lecture seule)
import animaux_robes as Rb       # noqa: E402  (lecture seule)

Q = C.rz(90)                     # -y -> +x
TAU = 2 * math.pi
rot, rx, rz, rad, mele, lisse, PATTES = A.rot, A.rx, A.rz, A.rad, A.mele, A.lisse, A.PATTES
J_QUEUE = ("queue1", "queue2", "queue3", "queue4", "queue5")
OEIL = (.0462, -.5510, .6298)                # centre de l'oeil gauche dans le repère du labrador (mesuré sur sa texture)


def clef(t, pts):
    return C.clef(t, pts)


def pic(t, c, l):
    return C.pics(t, [c], l)


class Chien:
    famille = "chien"
    texture = 2048
    taille = .62
    lods = (.40, .13)

    def __init__(self, ident="chien_catahoula"):
        self.ident = ident
        M, clips = A.prepare("labrador")             # charge le GLB, les poids, le collier, les clips de base
        self.M, self.base = M, {c.nom: c for c in clips}
        self._silhouette()
        self._collier()
        self._paupieres()
        self.J = M.J
        self.sq = C.Squelette([(o, M.parent[o], tuple(Q @ M.J[o])) for o in M.os])

    # ------------------------------------------------------------- paupières (le labrador n'en a pas)
    def _paupieres(self):
        """Deux calottes couleur poil, cachées dans la tête au repos ; l'os `paupiere_*` avance pour fermer l'oeil."""
        M = self.M
        self.normale = {}
        for c, sg in (("g", 1), ("d", -1)):
            centre = np.array((sg * OEIL[0], OEIL[1], OEIL[2]))
            n = np.array((sg * .72, -.69, .10))
            n /= np.linalg.norm(n)
            e1 = np.cross((0, 0, 1.), n)
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(n, e1)
            nom = "paupiere_" + c
            M.os.append(nom)
            M.parent[nom] = "tete"
            M.J[nom] = centre
            self.normale[c] = n
            src = np.array(sorted({i for f in M.F if f[2] == "corps" for i in f[0]}))
            uvs = {}
            for f in M.F:
                if f[2] == "corps":
                    for i, u in zip(f[0], f[1]):
                        uvs.setdefault(i, u)
            anneaux, segm = (0., .45, .75, 1.), 16
            V, UV = [], []
            for r in anneaux:
                for k in range(segm):
                    a = TAU * k / segm
                    q = centre - n * .0065 + e1 * math.cos(a) * .0122 * r + e2 * math.sin(a) * .0090 * r + n * (.0042 * (1 - r * r))
                    V.append(q)
                    # couleur : le poil juste au-dessus de l'oeil
                    but = centre + np.array((0, 0, .017)) + e1 * math.cos(a) * .006 * r + e2 * math.sin(a) * .004 * r
                    UV.append(uvs[int(src[np.argmin(((M.V[src] - but) ** 2).sum(1))])])
            base = len(M.V)
            M.V = np.concatenate([M.V, np.array(V)])
            W = np.zeros((len(V), len(M.os)))
            W[:, -1] = 1
            M.W = np.concatenate([np.concatenate([M.W, np.zeros((len(M.W), 1))], 1), W])
            for j in range(len(anneaux) - 1):
                for k in range(segm):
                    idx = [j * segm + k, (j + 1) * segm + k, (j + 1) * segm + (k + 1) % segm, j * segm + (k + 1) % segm]
                    M.F.append(([base + i for i in idx], [UV[i] for i in idx], "corps"))

    def _completer(self, p):
        """Les poses d'animaux.py ne connaissent pas les paupières : elles suivent la tête."""
        M = self.M
        for c in "gd":
            o = "paupiere_" + c
            if o not in p["R"] or o not in p["P"]:
                p["R"][o] = p["R"]["tete"]
                p["P"][o] = p["P"]["tete"] + p["R"]["tete"] @ (M.J[o] - M.J["tete"])
                p["S"][o] = p["G"][o] = 1.
        return p

    # ------------------------------------------------------------- silhouette : plus sec qu'un labrador
    def _silhouette(self):
        M = self.M
        V = M.V
        tq = M.W[:, [M.os.index(o) for o in J_QUEUE]].sum(1)
        pts = np.array([M.J[o] for o in J_QUEUE] + [M.J["queue5"] + (M.J["queue5"] - M.J["queue4"]) * 1.6])
        meilleur, proche = np.full(len(V), 1e9), np.zeros_like(V)
        for a, b in zip(pts[:-1], pts[1:]):
            ab = b - a
            t = np.clip((V - a) @ ab / (ab @ ab), 0, 1)
            p = a + t[:, None] * ab
            d = np.linalg.norm(V - p, axis=1)
            k = d < meilleur
            meilleur[k], proche[k] = d[k], p[k]
        V[:] = V + (proche - V) * (.30 * C.lisse(.2, .8, tq))[:, None]                     # fouet fin
        tronc = M.W[:, [M.os.index(o) for o in ("corps", "dos2", "croupe")]].sum(1)
        V[:, 0] *= 1 - .07 * tronc                                                           # flancs plus plats
        ventre = C.lisse(.02, .30, V[:, 1]) * C.lisse(.40, .30, V[:, 2]) * tronc
        V[:, 2] += .025 * ventre                                                             # ventre remonté

    # ------------------------------------------------------------- collier serré au cou
    def _collier(self):
        """animaux.py pose la sangle au rayon moyen du cou, oreilles comprises : ici elle flottait, un arceau devant le poitrail.
        Chaque section est ramenée sur la peau par un rayon parti de l'axe du cou (sans les oreilles) ; l'anneau de laisse suit."""
        from mathutils import Vector
        from mathutils.bvhtree import BVHTree
        M = self.M
        idx = sorted({i for f in M.F if f[2] == "collier" for i in f[0]})
        n = 40                                                   # sections de la sangle : 4 sommets chacune (voir animaux.collier)
        if len(idx) < 4 * n:
            return
        bande = np.array(idx[:4 * n])
        oreilles = M.W[:, [k for k, o in enumerate(M.os) if o.startswith("oreille")]].sum(1)
        faces = [list(f[0]) for f in M.F if f[2] == "corps" and oreilles[list(f[0])].max() < .25]
        arbre = BVHTree.FromPolygons([Vector(v) for v in M.V], faces)
        C0 = M.V[bande].mean(0)
        d = M.J["cou2"] - M.J["cou1"]
        d = d / np.linalg.norm(d)
        avant = M.V[bande].copy()
        rayons = np.full((n, 2), np.nan)
        for k in range(n):
            for j, (dedans, dehors) in enumerate(((0, 1), (3, 2))):
                p = M.V[bande[4 * k + dehors]]
                A_ = C0 + d * float((p - C0) @ d)
                u = (p - A_) / np.linalg.norm(p - A_)
                lieu = arbre.ray_cast(Vector(A_), Vector(u), .3)[0]
                r0 = float(np.linalg.norm(p - A_))
                r1 = float((np.array(lieu) - A_) @ u) if lieu is not None else r0
                rayons[k, j] = r1 if r1 < r0 + .03 else r0          # à la gorge la peau passait par-dessus la sangle
        rayons = np.where(np.isnan(rayons), np.nanmedian(rayons, 0), rayons)
        peau = rayons.copy()
        for _ in range(3):                                       # un cuir ne fait pas de crans
            rayons = .5 * rayons + .25 * (np.roll(rayons, 1, 0) + np.roll(rayons, -1, 0))
        rayons = np.maximum(rayons, peau - .001)
        for k in range(n):
            for j, (dedans, dehors) in enumerate(((0, 1), (3, 2))):
                for coin, ep in ((dedans, -.003), (dehors, .0062)):
                    i = bande[4 * k + coin]
                    p = M.V[i]
                    A_ = C0 + d * float((p - C0) @ d)
                    u = (p - A_) / np.linalg.norm(p - A_)
                    M.V[i] = A_ + u * (rayons[k, j] + ep)
        kn = n // 4                                              # nuque : l'anneau et le point d'attache suivent
        ecart = (M.V[bande[4 * kn + 1]] + M.V[bande[4 * kn + 2]] - avant[4 * kn + 1] - avant[4 * kn + 2]) / 2
        M.V[idx[4 * n:]] += ecart
        if getattr(M, "attache", None):
            M.attache = (M.attache[0], M.attache[1] + ecart)
        # les poids venaient aussi des oreilles, qui pendent contre le cou : en mouvement la sangle les suivait et bâillait
        orl = [k for k, o in enumerate(M.os) if o.startswith("oreille")]
        src = np.array(sorted({i for f in faces for i in f}))
        for i in idx:
            q = M.V[i] if i in set(idx[:4 * n]) else M.V[bande[4 * kn + 1]]          # l'anneau suit la nuque d'un bloc
            dd = ((M.V[src] - q) ** 2).sum(1)
            vs = np.argsort(dd)[:8]
            w = np.exp(-dd[vs] / .0006) + 1e-9
            poids = (M.W[src[vs]] * w[:, None]).sum(0) / w.sum()
            poids[orl] = 0
            M.W[i] = poids / poids.sum()

    # ------------------------------------------------------------- objet, matières, textures
    def construit_objet(self, ao, dossier):
        M = self.M
        V = M.V @ Q.T
        me = bpy.data.meshes.new("M_" + self.ident)
        me.from_pydata(V.tolist(), [], [list(f[0]) for f in M.F])
        uv = me.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", np.array([c for f in M.F for u in f[1] for c in u], "f"))
        me.polygons.foreach_set("use_smooth", np.ones(len(M.F), bool))
        ims = self._images()
        td = dossier / "textures"
        mats = self._textures(ims, td)
        noms = sorted({f[2] for f in M.F}, key=lambda n: n != "corps")
        for n in noms:
            me.materials.append(mats[n])
        me.polygons.foreach_set("material_index", [noms.index(f[2]) for f in M.F])
        me.update()
        o = O.lie(bpy.data.objects.new("M_" + self.ident, me))
        W = np.where(M.W >= np.sort(M.W, 1)[:, -4:-3], M.W, 0.)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        for i, n in enumerate(M.os):
            k = np.flatnonzero(W[:, i] > .004)
            if len(k):
                g = o.vertex_groups.new(name=n)
                for v in k:
                    g.add([int(v)], float(W[v, i]), "REPLACE")
        o.parent = ao
        md = o.modifiers.new("squelette", "ARMATURE")
        md.object = ao
        return o

    def _images(self):
        """Couleur et relief du labrador (images du GLB, déjà chargées par animaux.prepare)."""
        res = {}
        for m in bpy.data.materials:
            if not m.node_tree:
                continue
            for l in m.node_tree.links:
                im = getattr(l.from_node, "image", None)
                if im is None:
                    continue
                if l.to_node.type == "NORMAL_MAP":
                    res["relief"] = im
                elif l.to_socket.name == "Base Color":
                    res["couleur"] = im
        return res

    def _tableau(self, im, n):
        c = im.copy()
        c.colorspace_settings.name = "Non-Color"
        if c.size[0] != n:
            c.scale(n, n)
        a = np.empty(n * n * 4, "f")
        c.pixels.foreach_get(a)
        bpy.data.images.remove(c)
        return a.reshape(n, n, 4)[::-1, :, :3].copy()

    def _textures(self, ims, td):
        n = self.texture
        base = self._tableau(ims["couleur"], n)
        pos, fait = Rb.carte(self.M, n)
        h, s, v = Rb._hsv(base)
        poil = Rb._pas(h, 17, 24) * (1 - Rb._pas(h, 62, 80)) * Rb._pas(v, .16, .30)
        poil = Rb._flou(poil.astype("f"), 1)
        couleurs = {}
        for robe in ("gris", "rouge", "noir_feu"):
            c = Rb.etend(self._catahoula(base, pos, poil, robe).astype("f"), fait)
            suffixe = "" if robe == "gris" else "_" + robe
            couleurs[robe] = O.image(f"T_{self.ident}_couleur{suffixe}", c[::-1], td)
        relief = self._tableau(ims["relief"], n)[::-1] if "relief" in ims else np.full((n, n, 3), (.5, .5, 1.), "f")
        inor = O.image(f"T_{self.ident}_normale", relief, td, True)
        orm = np.zeros((n, n, 3), "f")
        orm[..., 0] = 1.
        orm[..., 1] = .80 - .48 * (1 - poil) * fait
        io_ = O.image(f"T_{self.ident}_orm", orm[::-1], td, True)
        corps = O.matiere(f"MI_{self.ident}", couleurs["gris"], inor, io_)
        cuir = np.zeros((64, 64, 3), "f")
        r = np.random.default_rng(11)
        cuir[:] = np.array((.20, .10, .05), "f") * (.8 + .4 * r.random((64, 64, 1)))
        cuir[:6] = cuir[-6:] = (.45, .33, .20)
        cuir[-1:, :] = (.55, .50, .42)
        ic = O.image(f"T_{self.ident}_collier", cuir, td)
        mc = bpy.data.materials.new(f"MI_{self.ident}_collier")
        mc.use_nodes = True
        t = mc.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = ic
        b = mc.node_tree.nodes["Principled BSDF"]
        mc.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = .5
        return {"corps": corps, "collier": mc}

    def _catahoula(self, base, P, poil, robe):
        """Robe léopard, dessinée dans l'espace (repère du labrador : regarde -y) puis multipliée par le grain du poil d'origine."""
        pas, mix, b3, s = Rb._pas, Rb._mix, Rb.bruit3, Rb._srgb
        x, y, z = P[..., 0], P[..., 1], P[..., 2]
        L = base @ np.array((.3, .59, .11), "f")
        g = np.clip(L / .58, .35, 1.35)
        plein = lambda h: np.broadcast_to(s(h), base.shape)
        fonds = {"gris": ("#5f5b58", "#98938c", "#121114", "#3b2b22"), "rouge": ("#8a5a36", "#c0906a", "#3f1d10", "#5f2f18"), "noir_feu": ("#121012", "#1d1a1b", "#0b0a0c", "#121012")}
        f1, f2, noir, brun = fonds[robe]
        n1, n2, n3, n4 = b3(P, .060, 1), b3(P, .022, 2), b3(P, .13, 3), b3(P, .008, 4)
        c = mix(plein(f1), s(f2), pas(n3 + .5 * (n2 - .5), .35, .70))
        dessus = pas(z, .44, .56)
        n5 = b3(P, .0035, 15)
        taches = pas(n1 + .45 * (n2 - .5) + .30 * (n4 - .5) + .16 * (n5 - .5) + .07 * dessus, .545, .625)
        dilue = pas(b3(P, .040, 21) + .3 * (n4 - .5) + .2 * (n5 - .5), .56, .66) * (1 - taches)
        c = mix(c, mix(plein(noir), s(f1), np.full(x.shape, .55, "f")), dilue * .8)
        c = mix(c, plein(noir), taches)
        petites = pas(b3(P, .026, 7) + .2 * (n4 - .5), .70, .74) * (1 - taches)
        c = mix(c, plein(brun), petites)
        feu = plein("#8d5a2c" if robe != "rouge" else "#b9844e")
        J = self.M.J
        yt, zt = J["tete"][1], J["tete"][2]
        bas_pattes = pas(z, .25, .17) * pas(n2, .15, .5)
        joues = pas(y, yt - .045, yt - .085) * pas(z, zt + .005, zt - .035)
        sourcils = pas(-np.hypot(np.abs(x) - .036, np.hypot(y - (yt - .052), z - (zt + .062))), -.024, -.012)
        c = mix(c, feu, np.clip(bas_pattes + joues + sourcils, 0, 1) * (.95 if robe == "noir_feu" else .75))
        blanc = plein("#d9d4ca")
        poitrail = pas(y + .05 * (n2 - .5), -.17, -.27) * pas(z + .06 * (n1 - .5), .45, .39) * pas(np.abs(x) + .03 * (n4 - .5), .085, .055)
        gorge = pas(y, yt + .10, yt + .02) * pas(z, zt - .045, zt - .085) * pas(np.abs(x), .06, .035)
        doigts = pas(z + .05 * (n2 - .5), .085, .060)
        bout = pas(y + .03 * (n4 - .5), .615, .65) * pas(z, .30, .36)
        liste = pas(np.abs(x) + .012 * (n4 - .5), .016, .008) * pas(y, yt - .02, yt - .05) * pas(z, zt - .02, zt + .02)
        bl = np.clip(poitrail + gorge + doigts + bout + liste * (robe != "rouge"), 0, 1)
        c = mix(c, blanc, bl)
        moucheture = pas(b3(P, .011, 12), .74, .80) * bl * (1 - liste)                # mouchetures dans le blanc
        c = mix(c, plein("#5c5650"), moucheture * .8)
        meche = b3(P * np.array((2.6, .7, 2.6), "f"), .0075, 31)                 # poils couchés, clairs et sombres, qui fondent les bords
        c = mix(c, plein(noir), pas(meche, .60, .80) * (1 - bl) * .35)
        c = mix(c, plein(f2), pas(meche, .42, .20) * (1 - bl) * taches * .30)
        c = c * (g * (.86 + .12 * n4 + .08 * n5 + .14 * meche))[..., None]
        out = mix(base, c.astype("f"), poil)
        if robe == "gris":                                              # yeux de verre : bleu pâle, pupille noire
            d = np.minimum(np.linalg.norm(P - np.array((OEIL[0], OEIL[1], OEIL[2]), "f"), axis=-1),
                           np.linalg.norm(P - np.array((-OEIL[0], OEIL[1], OEIL[2]), "f"), axis=-1))
            iris = pas(d, .0080, .0066) * (1 - poil)
            bleu = np.clip(np.array((.56, .76, .90), "f") * (.75 + 1.2 * L)[..., None], 0, 1)
            out = mix(out, bleu.astype("f"), iris * .92)
            out = mix(out, plein("#07080a"), pas(d, .0030, .0022) * (1 - poil))
        return np.clip(out, 0, 1)

    # ------------------------------------------------------------- conversion d'une pose d'animaux.py
    def conv(self, p, ferme=0., clos=0.):
        M, sq = self.M, self.sq
        p = self._completer(p)
        if clos:                                            # referme la gueule (le modèle est au repos gueule ouverte, il halète)
            p = dict(p, R=dict(p["R"]), P=dict(p["P"]))
            Rm, Pm = p["R"]["machoire"], p["P"]["machoire"]
            D = Rm @ rot(tangage=clos) @ Rm.T
            for o in M.os:
                a = o
                while a is not None and a != "machoire":
                    a = M.parent[a]
                if a == "machoire":
                    p["R"][o] = D @ p["R"][o]
                    p["P"][o] = Pm + D @ (p["P"][o] - Pm)
        res = C.Pose(sq)
        R = {o: Q @ p["R"][o] @ Q.T for o in M.os}
        P = {o: Q @ p["P"][o] for o in M.os}
        for k, o in enumerate(M.os):
            par = M.parent[o]
            if par is None:
                continue
            res.L[k] = R[par].T @ R[o]
            res.t[k] = R[par].T @ (P[o] - P[par]) / p["G"][par] - Q @ (M.J[o] - M.J[par])
        if ferme:
            for c in "gd":
                res.t[sq.i["paupiere_" + c]] += (Q @ self.normale[c]) * .0088 * min(1., ferme)
        return res

    # ------------------------------------------------------------- outils de pose
    def au_sol(self, q, z=-.004):
        """Remonte ou abaisse toute la pose pour que son point le plus bas touche le sol."""
        d = z - float(self.M.points(q)[:, 2].min())
        for o in self.M.os[1:]:
            q["P"][o] = q["P"][o] + np.array((0, 0, d))
        return q

    def debout(self, loc=None, dp=(0, 0, 0), rc=(0, 0, 0), pieds=None, r3=None, r4=None, om=0.):
        """Debout, pattes posées ; dp : déplacement du corps (repère d'origine) ; pieds : {patte: déplacement depuis l'aplomb}."""
        M, J = self.M, self.J
        q = M.pose(loc or {}, J["corps"] + np.array(dp, float) + np.array((0, 0, -.012 * J["corps"][2])), rot(*rc))
        A.epaules(M, q, {"g": om, "d": om})
        cib = {k: J[PATTES[k][3]] + np.array((pieds or {}).get(k, (0, 0, 0)), float) for k in PATTES}
        return A.pose_pattes(M, q, cib, r3, r4)

    def libre(self, loc, dp=(0, 0, 0), rc=(0, 0, 0), pieds=None, plis=None, om=0.):
        """En l'air ou dans l'eau : les pieds suivent le corps ; pieds : {patte: déplacement}, plis : {patte: (main, doigts)} en degrés."""
        M, J = self.M, self.J
        dp = np.array(dp, float)
        R = rot(*rc)
        q = M.pose(loc, J["corps"] + dp, R)
        A.epaules(M, q, {"g": om, "d": om})
        cib, r3, r4 = {}, {}, {}
        for k, ch in PATTES.items():
            off = np.array((pieds or {}).get(k, (0, 0, 0)), float)
            cib[k] = J["corps"] + dp + R @ (J[ch[3]] - J["corps"] + off)
            a3, a4 = (plis or {}).get(k, (0, 0))
            r3[k], r4[k] = R @ rx(rad(a3)), R @ rx(rad(a4))
        return A.pose_pattes(M, q, cib, r3, r4)

    def assis(self, loc=None, om=-8.):
        return A.monte(self.M, *A.assise(self.M, loc or {}), om=om)

    def sphinx(self, loc=None, u=0., souffle=1.):
        """Couché, avant-bras à plat, postérieurs repliés le long des flancs."""
        M, J = self.M, self.J
        s = math.sin(TAU * u)
        l = {"croupe": rot(tangage=12), "dos2": rot(tangage=4 + .7 * s * souffle), "cou1": rot(tangage=4), "cou2": rot(tangage=2), "tete": rot(tangage=-8)}
        for k, v in (loc or {}).items():
            l[k] = v
        pc = np.array((0, J["corps"][1], .175 + .002 * s * souffle))
        cib, r3, r4 = {}, {}, {}
        for c, sg in (("g", 1), ("d", -1)):
            cib["a" + c] = np.array((sg * .095, J["doigts_g"][1] - .155, .040))
            r3["a" + c] = rz(rad(sg * 4)) @ rx(rad(-72))
            r4["a" + c] = rx(rad(-4))
            d = J["doigtsa_" + c] - J["pied_" + c]
            r3["p" + c] = rz(rad(-sg * 12)) @ rx(rad(4) - math.atan2(-d[2], -d[1]))
            r4["p" + c] = rz(rad(-sg * 12))
            cib["p" + c] = np.array((sg * .165, J["doigtsa_g"][1] - .135, .035))
        return A.monte(M, l, pc, rot(tangage=2), cib, r3, r4, om=14.)

    def queue(self, l, f):
        A.queue(self.M, l, f)
        return l

    def remue(self, l, u, freq, ampl, releve=(12, 8, 5, 3, 0)):
        return self.queue(l, lambda k, n: (ampl * (.35 + .16 * k) * math.sin(TAU * freq * u - .5 * k), releve[k - 1]))

    def oreilles(self, l, arriere=0., ecart=0., flotte=0.):
        for c, s in (("g", 1), ("d", -1)):
            l[f"oreille_{c}1"] = rx(rad(arriere)) @ rot(roulis=s * ecart + flotte)
        return l

    def gueule(self, l, ouverte):
        l["machoire"] = rot(tangage=-ouverte)
        return l

    def fondu(self, a, b, u, dz=0.):
        """Entre deux poses, os par os (sans cinématique inverse)."""
        M = self.M
        la, lb = M.locaux(self._completer(a)), M.locaux(self._completer(b))
        loc = {o: mele(la[o], lb[o], u) for o in M.os[1:] if o != "corps"}
        pc = a["P"]["corps"] * (1 - u) + b["P"]["corps"] * u + np.array((0, 0, dz * math.sin(math.pi * u)))
        return M.pose(loc, pc, mele(a["R"]["corps"], b["R"]["corps"], u))

    def passage(self, T, cles, sol=None):
        """Clip passant par des poses : cles = [(t 0..1, pose, bosse en z)]."""
        n = int(round(T * A.IPS))
        res = []
        for i in range(n + 1):
            t = i / n
            k = 0
            while k < len(cles) - 2 and t > cles[k + 1][0]:
                k += 1
            (t0, a, *_), (t1, b, *h) = cles[k], cles[k + 1]
            u = lisse((t - t0) / max(t1 - t0, 1e-6))
            q = self.fondu(a, b, u, h[0] if h else 0.)
            if sol:
                q = self.au_sol(q) if sol(t) else q
            res.append(q)
        return res

    # ------------------------------------------------------------- galop
    def galop(self, v, T, ap, fuite=False):
        M, J = self.M, self.J
        S = v * T * ap
        ph = dict(pg=0., pd=.11, ag=.47, ad=.59)
        bout = {k: float(J[ch[3]][1] - M.V[M.W[:, M.os.index(ch[3])] > .6][:, 1].min()) for k, ch in PATTES.items()}

        def image(u):
            g = math.cos(TAU * (u - .90))                        # +1 : rassemblé (dos voûté), -1 : détendu
            l = {"croupe": rot(tangage=5 + 15 * g), "dos2": rot(tangage=-2 - 9 * g)}
            cou = -16 if fuite else -10
            l["cou1"], l["cou2"] = rot(tangage=cou + 4 * math.sin(TAU * (u - .2))), rot(tangage=cou * .5)
            l["tete"] = rot(tangage=-cou * 1.45 - 3 * math.sin(TAU * (u - .2)))
            self.gueule(l, 6 if fuite else 16 + 4 * math.sin(TAU * u * 1))
            self.oreilles(l, arriere=38 if fuite else 22, ecart=10 + 14 * math.sin(TAU * u))
            releve = (-34, -18, -8, 0, 6) if fuite else (16, 8, 4, 2, 2)
            self.queue(l, lambda k, n: (4 * math.sin(TAU * u - .5 * k), releve[k - 1] + 7 * math.sin(TAU * (u - .1 * k))))
            pc = J["corps"] + np.array((0, 0, -.052 + .034 * math.cos(2 * TAU * (u - .40))))
            p = M.pose(l, pc, rot(tangage=6.5 * math.sin(TAU * (u - .12))))
            cib, r3, r4, om = {}, {}, {}, {}
            for k, ch in PATTES.items():
                y, z, s, sol = A._pas((u + 1 - ph[k]) % 1., ap, S)
                j = J[ch[3]]
                av = k[0] == "a"
                decal = -.05 if av else -.03
                b = np.array((j[0] * .72, j[1] + decal - y, j[2] + (.15 if av else .17) * z))
                larg = math.degrees(math.atan2(-y, .45 * (.85 if av else .75)))
                if sol:
                    dec = 30 * max(0., (s - .6) / .4) ** 1.4
                    a3, a4 = larg * (.75 if av else .55) + dec, dec * .25
                    b[2] += .006 * dec / 30
                else:
                    f = math.sin(math.pi * min(1., s ** .75)) ** .9
                    fin, deb = max(0., (s - .6) / .4), max(0., 1 - s / .25)
                    a3 = larg * (.75 if av else .55) + (95 if av else 50) * f - 36 * fin ** 2 * (1 - fin) + 30 * deb
                    a4 = a3 * .7 * (1 - fin ** 2) * lisse(s / .3) + 8 * deb
                b[2] += max(0., math.sin(rad(a4))) * bout[k]
                cib[k], r3[k], r4[k] = b, rx(rad(a3)), rx(rad(a4))
                if av:
                    om[k[1]] = larg * .55
            A.epaules(M, p, om)
            return A.pose_pattes(M, p, cib, r3, r4)
        return A.boucle(T, image), sorted((v_, "pas") for v_ in ph.values())

    # ------------------------------------------------------------- tous les clips
    def clips(self):
        M, J = self.M, self.J
        res = []

        def clip(nom, poses, boucle=True, vitesse=0., ev=(), **info):
            res.append((nom, poses, boucle, vitesse, list(ev), info))

        def serie(T, f, boucle=True):
            n = max(4, int(round(T * A.IPS)))
            return [f(i / n) for i in range(n if boucle else n + 1)]

        B = self.base
        phases = lambda nom: [(v, "pas") for v in A.ALLURES[("labrador", nom)]["ph"].values()]
        clip("debout", B["debout"].poses, ev=[(.02, "halete"), (.5, "halete")])
        clip("marche", B["marche"].poses, vitesse=1.25, ev=phases("marche"))
        clip("trot", B["trot"].poses, vitesse=2.3, ev=phases("trot"))
        clip("marche_flaire", B["marche_flaire"].poses, vitesse=.8, ev=phases("marche_flaire") + [(.25, "flaire"), (.75, "flaire")])
        poses, ev = self.galop(5.5, .40, .23)
        clip("galop", poses, vitesse=5.5, ev=ev)
        poses, ev = self.galop(6.5, .34, .21, fuite=True)
        clip("fuite", poses, vitesse=6.5, ev=ev + [(.3, "couinement")])
        clip("assis", B["assis"].poses, ev=[(.05, "halete"), (.55, "halete")])
        clip("debout_assis", B["debout_assis"].poses, False, transitions=dict(de="debout", vers="assis"))
        clip("assis_debout", B["assis_debout"].poses, False, transitions=dict(de="assis", vers="debout"))

        stand = B["debout"].poses[0]
        neutre = self.debout()

        # ---------------- regard alentour
        def regard(u):
            v = C.saccade(u, [(0, (0, 0)), (.16, (42, 6)), (.42, (-8, -4)), (.62, (-46, 4)), (.86, (0, 0))], .09)
            l = {"cou1": rot(lacet=v[0] * .4, tangage=v[1]), "cou2": rot(lacet=v[0] * .35), "tete": rot(lacet=v[0] * .3, tangage=-v[1] * .5, roulis=-v[0] * .12)}
            self.gueule(l, 8 + 3 * math.sin(TAU * u * 14))
            self.remue(l, u, 3, 6)
            self.oreilles(l, arriere=-4 * abs(v[0]) / 46)
            return self.debout(l, dp=(0, 0, .002 * math.sin(TAU * u * 9)))
        clip("regarde", serie(6., regard))

        # ---------------- couché, endormi
        def couche(u):
            la = 16 * A.bruit(u, 31, 2)
            l = {"cou1": rot(tangage=6, lacet=la), "cou2": rot(tangage=2, lacet=la * .8), "tete": rot(tangage=-12 + 4 * A.bruit(u, 32), lacet=la * .6)}
            self.gueule(l, 9 + 5 * max(0, math.sin(TAU * u * 24)))
            self.remue(l, u, 2, 10 * max(0, A.bruit(u, 3)), (-4, -8, -4, 0, 2))
            return self.au_sol(self.sphinx(l, u * 2))
        clip("couche", serie(8., couche), ev=[(.1, "halete"), (.6, "halete")])

        def dort(u):
            l = {"cou1": rot(tangage=-30, lacet=10), "cou2": rot(tangage=-16, lacet=9), "tete": rot(tangage=30, lacet=8, roulis=10)}
            self.oreilles(l, arriere=6)
            tic = pic(u, .63, .03)
            l["oreille_g2"] = rot(roulis=22 * tic)
            self.queue(l, lambda k, n: (14 + 6 * k, (-6, -10, -4, 0, 2)[k - 1]))
            return self.au_sol(self.sphinx(l, u * 2, souffle=2.6))
        clip("dort", serie(7., dort), ev=[(.02, "ronflement"), (.52, "ronflement")], transitions=dict(entree="couche"))
        couche0 = couche(0.)
        clip("debout_couche", self.passage(1.3, [(0, neutre), (.45, B["assis"].poses[0]), (1, couche0)], sol=lambda t: t > .5), False,
             ev=[(.45, "pas"), (.92, "impact_sol")], transitions=dict(de="debout", vers="couche"))
        clip("couche_debout", self.passage(1.0, [(0, couche0), (.55, B["assis"].poses[0]), (1, neutre)], sol=lambda t: t < .5), False,
             ev=[(.6, "pas")], transitions=dict(de="couche", vers="debout"))

        # ---------------- manger, boire, flairer
        f = A.FLAIRE["labrador"]

        def tete_au_sol(u, mache, lape=0.):
            b = 4 * A.bruit(u, 9, 3)
            # angles cherchés pour que le bout du museau touche le sol en avant des pattes (et non sous le poitrail)
            l = {"dos2": rot(tangage=f[0] - 8), "cou1": rot(lacet=b, tangage=f[1] + 6), "cou2": rot(lacet=b * .6, tangage=f[2] + 16), "tete": rot(lacet=b * .4, tangage=f[3] - 2 + mache * 8)}
            self.gueule(l, 4 + mache * 20 + lape * 16)
            self.oreilles(l, arriere=-8)
            return l

        def manger(u):
            m = max(0., math.sin(TAU * u * 10)) * (1 if u < .72 else 0)
            leve = clef(u, [(0, 0), (.70, 0), (.80, 1), (.92, 1), (1, 0)])
            l = tete_au_sol(u, m)
            haut = {"dos2": rot(), "cou1": rot(tangage=2), "cou2": rot(), "tete": rot(tangage=-6, roulis=6)}
            for k in haut:
                l[k] = mele(l[k], haut[k], float(leve))
            self.gueule(l, 4 + 20 * m + float(leve) * 14 * max(0., math.sin(TAU * u * 30)))
            self.remue(l, u, 4, 9)
            return self.debout(l, dp=(0, .015, -.03 + .012 * float(leve)), rc=(0, -6 + 4 * float(leve), 0), om=-6)
        clip("manger", serie(4., manger), ev=[((i + .25) / 10, "mache") for i in range(0, 8, 1)] + [(.84, "deglutit")])

        def boire(u):
            lap = max(0., math.sin(TAU * u * 12))
            l = tete_au_sol(u, 0., lap)
            l["tete"] = l["tete"] @ rot(tangage=4 * lap)
            self.queue(l, lambda k, n: (3 * math.sin(TAU * u - k), (8, 6, 4, 2, 0)[k - 1]))
            return self.debout(l, dp=(0, .02, -.032), rc=(0, -6, 0), om=-6)
        clip("boire", serie(2.4, boire), ev=[((i + .25) / 12, "lape") for i in range(12)])

        def flaire(u):
            """La truffe au sol, qui balaie et tressaute."""
            l = tete_au_sol(u, 0.)
            va = math.sin(TAU * u * 2)
            l["cou1"] = rot(lacet=13 * va) @ l["cou1"]
            l["tete"] = rot(lacet=8 * va) @ l["tete"] @ rot(tangage=2.5 * max(0., math.sin(TAU * u * 22)))
            self.gueule(l, 3)
            self.remue(l, u, 4, 7)
            return self.debout(l, dp=(.008 * va, .015, -.028), rc=(3 * va, -6, 0), om=-6)
        clip("flaire", serie(4., flaire), ev=[(t, "flaire") for t in (.1, .35, .6, .85)])

        # ---------------- toilette : se gratter, se lécher, s'ébrouer, s'étirer
        def gratte(t):
            k = float(clef(t, [(0, 0), (.18, 1), (.82, 1), (1, 0)]))
            fr = math.sin(TAU * t * 17) * float(clef(t, [(.18, 0), (.24, 1), (.76, 1), (.82, 0)]))
            l = {"cou1": rot(lacet=-22 * k, tangage=-18 * k), "cou2": rot(lacet=-20 * k, tangage=-6 * k, roulis=18 * k), "tete": rot(lacet=-14 * k, tangage=4 * k, roulis=30 * k + 5 * fr),
                 "dos2": rot(roulis=8 * k)}
            self.oreilles(l, flotte=8 * fr)
            self.gueule(l, 6 * k)
            ll, pc, rc, cib, r3, r4 = A.assise(M, l)
            q = A.monte(M, ll, pc, rc, cib, r3, r4, om=-8.)
            but = q["P"]["tete"] + np.array((-.085, .035 + .025 * fr, -.035 + .035 * fr))
            cib = dict(cib)
            cib["pd"] = cib["pd"] * (1 - k) + but * k
            r3, r4 = dict(r3), dict(r4)
            r3["pd"] = mele(r3["pd"], rx(rad(-105 - 18 * fr)), k)
            r4["pd"] = mele(r4["pd"], rx(rad(-80 - 26 * fr)), k)
            return A.monte(M, ll, pc, rc @ rot(roulis=-9 * k), cib, r3, r4, om=-8.)
        clip("gratte", serie(3.2, gratte, False), False, ev=[(.26 + .06 * i, "grattage") for i in range(9)], transitions=dict(de="assis", vers="assis"))

        def leche(u):
            coup = max(0., math.sin(TAU * u * 9))
            l = {"cou1": rot(tangage=-38, lacet=12), "cou2": rot(tangage=-24, lacet=14), "tete": rot(tangage=16 + 12 * coup, lacet=14, roulis=-8)}
            self.gueule(l, 6 + 12 * coup)
            self.queue(l, lambda k, n: (14 + 6 * k, (-6, -10, -4, 0, 2)[k - 1]))
            return self.au_sol(self.sphinx(l, u))
        clip("leche_patte", serie(3., leche), ev=[((i + .25) / 9, "lechage") for i in range(9)], transitions=dict(entree="couche"))

        def ebroue(t):
            e = float(clef(t, [(0, 0), (.12, 1), (.72, 1), (.92, 0), (1, 0)]))
            om_ = TAU * t * 11
            w = lambda ph, a: a * e * math.sin(om_ - ph)
            l = {"tete": rot(roulis=w(0, 34), tangage=-6 * e), "cou2": rot(roulis=w(.7, 24), tangage=-4 * e), "cou1": rot(roulis=w(1.2, 16), tangage=-6 * e),
                 "dos2": rot(roulis=w(2.0, 17)), "croupe": rot(roulis=w(3.4, 24))}
            self.oreilles(l, arriere=10 * e, ecart=30 * e + w(.6, 40), flotte=w(.4, 26))
            self.queue(l, lambda k, n: (w(4. + .6 * k, 26), (10, 8, 5, 3, 0)[k - 1]))
            self.gueule(l, 5 * e)
            return self.debout(l, dp=(.006 * e * math.sin(om_ - 2.4), 0, -.02 * e), rc=(0, -3 * e, w(2.6, 13)))
        clip("ebroue", serie(1.7, ebroue, False), False, ev=[(.14, "ebrouement"), (.34, "gouttes"), (.6, "gouttes")], transitions=dict(de="debout", vers="debout"))

        def etire(t):
            e = float(clef(t, [(0, 0), (.3, 1), (.68, 1), (1, 0)]))
            v = .5 * math.sin(TAU * t * 26) * e
            b = float(clef(t, [(.3, 0), (.45, 1), (.6, 1), (.72, 0)]))
            l = {"croupe": rot(tangage=-9 * e), "dos2": rot(tangage=14 * e + v), "cou1": rot(tangage=14 * e), "cou2": rot(tangage=12 * e), "tete": rot(tangage=-2 * e + 8 * b)}
            self.gueule(l, 38 * b)
            self.oreilles(l, arriere=18 * e)
            self.queue(l, lambda k, n: (4 * math.sin(TAU * t * 2 - .5 * k), (12, 9, 6, 3, 0)[k - 1] + e * (30, 8, 6, 4, 4)[k - 1]))
            return self.debout(l, dp=(0, .045 * e, -.105 * e), rc=(0, -23 * e, 0), pieds={"ag": (0, -.14 * e, 0), "ad": (0, -.14 * e, 0)},
                               r3={k: rx(rad(-58 * e)) for k in ("ag", "ad")}, om=-24 * e)
        clip("etire", serie(3.4, etire, False), False, ev=[(.45, "baillement")], transitions=dict(de="debout", vers="debout"))

        # ---------------- alerte, voix, attaque
        def pose_alerte(u=0., k=1.):
            l = {"cou1": rot(tangage=13 * k), "cou2": rot(tangage=9 * k), "tete": rot(tangage=-18 * k)}
            self.oreilles(l, arriere=-16 * k, ecart=-4 * k)
            self.queue(l, lambda i, n: (2 * math.sin(TAU * u * 6 - i) * k, (12 + 36 * k, 8 + 14 * k, 5 + 8 * k, 3 + 4 * k, 2 * k)[i - 1]))
            return self.debout(l, dp=(0, -.012 * k, .008 * k), rc=(0, 2 * k, 0))

        def alerte(t):
            k = float(clef(t, [(0, 0), (.08, 1), (.9, 1), (1, 0)]))
            v = C.saccade(t, [(0, 0), (.3, 16), (.55, -12), (.8, 0)], .05)
            q_l = {"cou1": rot(tangage=13 * k, lacet=v * .5), "cou2": rot(tangage=9 * k, lacet=v * .3), "tete": rot(tangage=-18 * k, lacet=v * .4)}
            self.oreilles(q_l, arriere=-16 * k)
            self.queue(q_l, lambda i, n: (0, (12 + 36 * k, 8 + 14 * k, 5 + 8 * k, 3 + 4 * k, 2 * k)[i - 1]))
            return self.debout(q_l, dp=(0, -.012 * k, .008 * k), rc=(0, 2 * k, 0))
        clip("alerte", serie(2.6, alerte))

        def aboie(t):
            c = C.pics(t, [.20, .56], .085)
            prep = C.pics(t, [.10, .46], .09)
            l = {"cou1": rot(tangage=10 + 6 * c), "cou2": rot(tangage=8 + 6 * c - 5 * prep), "tete": rot(tangage=-12 + 14 * c - 6 * prep)}
            self.gueule(l, 3 + 30 * c)
            self.oreilles(l, arriere=-8 + 12 * c)
            self.remue(l, t, 4, 12, (36, 16, 10, 6, 2))
            return self.debout(l, dp=(0, -.02 * c + .008 * prep, -.012 * prep + .008 * c), rc=(0, 4 * c - 2 * prep, 0))
        clip("aboie", serie(1.4, aboie), ev=[(.18, "aboiement"), (.54, "aboiement")])

        def grogne(t):
            k = float(clef(t, [(0, 0), (.15, 1), (.88, 1), (1, 0)]))
            fr = math.sin(TAU * t * 30) * k
            l = {"cou1": rot(tangage=-26 * k), "cou2": rot(tangage=-12 * k), "tete": rot(tangage=28 * k, roulis=1.0 * fr)}
            self.gueule(l, 9 * k + 1.2 * fr)
            self.oreilles(l, arriere=46 * k)
            self.queue(l, lambda i, n: (1.5 * fr, (12 - 8 * k, 8 - 6 * k, 5 - 3 * k, 3 - 2 * k, 0)[i - 1]))
            return self.debout(l, dp=(0, .035 * k, -.045 * k), rc=(0, -5 * k, 0), pieds={"ag": (.02 * k, -.03 * k, 0), "ad": (-.02 * k, .02 * k, 0)})
        clip("grogne", serie(2.8, grogne, False), False, ev=[(.18, "grognement"), (.6, "grognement")], transitions=dict(de="alerte", vers="attaque ou debout"))

        def attaque(t):
            av = float(clef(t, [(0, 0), (.24, .06), (.50, -.34), (.62, -.34), (1, 0)]))          # avancée (vers -y)
            h = float(clef(t, [(0, 0), (.24, -.10), (.45, .10), (.56, .03), (.66, -.04), (1, 0)]))
            pente = float(clef(t, [(0, 0), (.24, -8), (.42, 20), (.55, -6), (1, 0)]))
            ouv = float(clef(t, [(0, 6), (.30, 16), (.46, 38), (.53, 2), (.62, 10), (.7, 2), (1, 4)]))
            air = float(clef(t, [(.28, 0), (.42, 1), (.52, .7), (.60, 0)]))
            l = {"cou1": rot(tangage=-20 + 22 * air), "cou2": rot(tangage=-10 + 8 * air), "tete": rot(tangage=18 - 16 * air, roulis=18 * pic(t, .56, .08))}
            self.gueule(l, ouv)
            self.oreilles(l, arriere=42)
            self.queue(l, lambda i, n: (8 * math.sin(TAU * t * 3 - i), (10, 4, 2, 2, 0)[i - 1]))
            dp = (0, av, h)
            pieds = {"ag": (0, av * air - .06 * air, .17 * air), "ad": (0, av * air - .02 * air, .13 * air)}
            suite = float(clef(t, [(0, 0), (.50, 0), (.62, -.26), (.78, -.26), (1, 0)]))
            for k in ("ag", "ad"):
                pieds[k] = (0, pieds[k][1] + suite * (1 - air), pieds[k][2])
            return self.debout(l, dp=dp, rc=(0, pente, 0), pieds=pieds, r3={k: rx(rad(70 * air)) for k in ("ag", "ad")}, om=-10 * air)
        clip("attaque", serie(1.2, attaque, False), False, ev=[(.04, "grognement"), (.53, "claquement"), (.6, "pas")], transitions=dict(de="grogne", vers="debout"))

        # ---------------- avec les gens
        def joie(u):
            k = 1.
            bond = abs(math.sin(TAU * u * 2))
            l = {"croupe": rot(tangage=-8), "dos2": rot(tangage=10), "cou1": rot(tangage=18), "cou2": rot(tangage=14), "tete": rot(tangage=-10, roulis=12 * math.sin(TAU * u))}
            self.gueule(l, 20 + 6 * math.sin(TAU * u * 8))
            self.oreilles(l, arriere=8, flotte=12 * math.sin(TAU * u * 4))
            self.queue(l, lambda i, n: ((10 + 5 * i) * math.sin(TAU * u * 6 - .5 * i), (42, 14, 8, 4, 2)[i - 1]))
            return self.debout(l, dp=(.02 * math.sin(TAU * u), .03, -.085 + .03 * bond), rc=(5 * math.sin(TAU * u), -19, 0),
                               pieds={"ag": (.03, -.14, .03 * bond), "ad": (-.03, -.14, .03 * bond)}, r3={c: rx(rad(-55)) for c in ("ag", "ad")}, om=-20 * k)
        clip("joie", serie(1.8, joie), ev=[(.06, "aboiement"), (.25, "pas"), (.75, "pas")])

        def caresse(u):
            s = math.sin(TAU * u * 2)
            l = {"cou1": rot(tangage=12 + 3 * s), "cou2": rot(tangage=8), "tete": rot(tangage=-8 + 4 * s, roulis=16 * math.sin(TAU * u), lacet=6 * math.sin(TAU * u))}
            self.gueule(l, 12 + 4 * math.sin(TAU * u * 12))
            self.oreilles(l, arriere=24 + 6 * s)
            self.queue(l, lambda i, n: ((8 + 4 * i) * math.sin(TAU * u * 9 - .5 * i), (14, 9, 6, 3, 0)[i - 1]))
            return self.debout(l, dp=(.012 * math.sin(TAU * u), 0, -.006), rc=(2.5 * math.sin(TAU * u * 9 - 2) * .4, 0, 4 * math.sin(TAU * u)))
        clip("caresse", serie(3.6, caresse), ev=[(.1, "halete"), (.6, "halete")], transitions=dict(entree="debout"))

        def caresse_assis(u):
            s = math.sin(TAU * u * 2)
            l = {"cou1": rot(tangage=6 + 3 * s), "tete": rot(tangage=-4 + 5 * s, roulis=18 * math.sin(TAU * u))}
            self.gueule(l, 10 + 4 * math.sin(TAU * u * 12))
            self.oreilles(l, arriere=26)
            self.queue(l, lambda i, n: ((6 + 3 * i) * math.sin(TAU * u * 8 - .5 * i) + 5, (44, 14, 6, 2, 0)[i - 1]))
            return self.assis(l)
        clip("caresse_assis", serie(3.6, caresse_assis), ev=[(.2, "halete")], transitions=dict(entree="assis"))

        def patte(t):
            k = float(clef(t, [(0, 0), (.3, 1), (.75, 1), (1, 0)]))
            sec = .02 * math.sin(TAU * t * 5) * float(clef(t, [(.3, 0), (.4, 1), (.65, 1), (.75, 0)]))
            l = {"tete": rot(tangage=-6 * k, roulis=-10 * k), "dos2": rot(roulis=6 * k)}
            self.gueule(l, 8 * k)
            self.queue(l, lambda i, n: ((5 + 2 * i) * math.sin(TAU * t * 8 - .5 * i) * k + 4, (44, 14, 6, 2, 0)[i - 1]))
            ll, pc, rc, cib, r3, r4 = A.assise(M, l)
            cib, r3, r4 = dict(cib), dict(r3), dict(r4)
            but = np.array((-.075, J["doigts_g"][1] - .20, .30 + sec))
            cib["ad"] = cib["ad"] * (1 - k) + but * k + np.array((0, 0, .06 * math.sin(math.pi * k)))
            r3["ad"] = mele(r3["ad"], rx(rad(35)), k)
            r4["ad"] = mele(r4["ad"], rx(rad(70)), k)
            return A.monte(M, ll, pc, rc, cib, r3, r4, om=-8.)
        clip("donne_patte", serie(2.6, patte, False), False, transitions=dict(de="assis", vers="assis"))

        def renifle(u):
            s = math.sin(TAU * u * 14)
            v = C.saccade(u, [(0, (0, 6)), (.25, (16, -10)), (.55, (-18, 12)), (.82, (0, 0))], .12)
            l = {"cou1": rot(lacet=v[0] * .6, tangage=v[1]), "cou2": rot(lacet=v[0] * .5, tangage=v[1] * .6), "tete": rot(lacet=v[0] * .4, tangage=-v[1] * .4 + 2 * s)}
            self.gueule(l, 2)
            self.remue(l, u, 4, 14)
            return self.debout(l, dp=(0, -.028, 0), rc=(0, 2, 0))
        clip("renifle", serie(3., renifle), ev=[(t, "flaire") for t in (.08, .3, .6, .86)], transitions=dict(entree="debout"))

        # ---------------- pontons et eau (le jeu déplace la bête ; les clips sont sur place)
        def saut_montee(t):
            h = float(clef(t, [(0, 0), (.26, -.13), (.40, .02), (.55, .07), (.72, -.02), (.82, -.07), (1, 0)]))
            pente = float(clef(t, [(0, 0), (.26, 8), (.40, 38), (.56, 14), (.70, -8), (.85, -2), (1, 0)]))
            air = float(clef(t, [(.30, 0), (.42, 1), (.66, 1), (.76, 0)]))
            ar = float(clef(t, [(.36, 0), (.46, 1), (.72, 1), (.83, 0)]))
            plie = float(clef(t, [(.42, 0), (.56, 1), (.70, 0)]))
            l = {"croupe": rot(tangage=float(clef(t, [(0, 0), (.26, 14), (.45, -10), (.62, 18), (.85, 6), (1, 0)]))),
                 "cou1": rot(tangage=float(clef(t, [(0, 0), (.26, 16), (.5, -6), (.8, 4), (1, 0)]))), "tete": rot(tangage=float(clef(t, [(0, 0), (.26, 8), (.5, -10), (1, 0)])))}
            self.gueule(l, 14 * air)
            self.oreilles(l, arriere=30 * air, ecart=20 * ar)
            self.queue(l, lambda i, n: (0, (14, 9, 6, 3, 0)[i - 1] + 22 * air * math.sin(TAU * t * 2 - i * .6)))
            pieds, r3 = {}, {}
            for k in ("ag", "ad"):
                pieds[k] = (0, -.02 * air - .10 * air * (1 - plie), (.10 + .10 * plie) * air + (.02 if k == "ag" else 0) * air)
                r3[k] = rx(rad(100 * plie * air - 20 * air * (1 - plie)))
            for k in ("pg", "pd"):
                pieds[k] = (0, .10 * ar * (1 - plie) - .06 * plie * ar, .13 * ar)
                r3[k] = rx(rad(45 * ar * (1 - plie) - 30 * plie))
            return self.debout(l, dp=(0, 0, h), rc=(0, pente, 0), pieds=pieds, r3=r3, om=-14 * air)
        clip("saut_montee", serie(1.0, saut_montee, False), False, ev=[(.30, "impulsion"), (.74, "reception")], transitions=dict(de="debout", vers="debout"))

        def saut_descente(t):
            h = float(clef(t, [(0, 0), (.2, -.07), (.40, .04), (.62, 0), (.74, -.10), (1, 0)]))
            pente = float(clef(t, [(0, 0), (.2, -14), (.42, -24), (.62, -16), (.76, 4), (1, 0)]))
            air = float(clef(t, [(.26, 0), (.40, 1), (.62, 1), (.72, 0)]))
            l = {"cou1": rot(tangage=float(clef(t, [(0, 0), (.2, -22), (.45, 8), (.75, -8), (1, 0)]))), "tete": rot(tangage=float(clef(t, [(0, 0), (.2, -8), (.45, 14), (1, 0)])))}
            self.oreilles(l, arriere=16 * air, ecart=28 * air)
            self.queue(l, lambda i, n: (0, (14, 9, 6, 3, 0)[i - 1] + 30 * air))
            pieds = {k: (0, -.10 * air, .03 * air) for k in ("ag", "ad")}
            pieds.update({k: (0, .05 * air, .14 * air) for k in ("pg", "pd")})
            return self.debout(l, dp=(0, 0, h), rc=(0, pente, 0), pieds=pieds, r3={k: rx(rad(-30 * air)) for k in ("ag", "ad")}, om=-12 * air)
        clip("saut_descente", serie(.85, saut_descente, False), False, ev=[(.24, "impulsion"), (.72, "reception")], transitions=dict(de="debout", vers="debout"))

        ZN = -.112                          # hauteur du corps sous la surface (origine du clip : surface de l'eau)

        def nage_pose(u, ampl=1., haut=0.):
            w = TAU * u
            l = {"croupe": rot(tangage=-4, lacet=4 * math.sin(w)), "cou1": rot(tangage=13 + haut), "cou2": rot(tangage=9 + haut), "tete": rot(tangage=-27 - 1.8 * haut + 2 * math.sin(2 * w))}
            self.gueule(l, 7 + 2 * math.sin(2 * w))
            self.oreilles(l, arriere=10, ecart=26)
            self.queue(l, lambda i, n: ((6 + 3 * i) * math.sin(w - .6 * i), (12, 0, -2, 0, 0)[i - 1]))
            pieds, plis = {}, {}
            for k, ph in (("ad", 0.), ("pg", .05), ("ag", .5), ("pd", .55)):
                v = TAU * (u + ph)
                av = k[0] == "a"
                pieds[k] = (0, (-.085 * math.cos(v) - (.06 if av else -.02)) * ampl, (-.05 * math.sin(v) + .055) * ampl)
                b = 26 * math.sin(v) + (44 if math.sin(v) < 0 else 10) * max(0., -math.sin(v))
                plis[k] = (b * ampl + (4 if av else 0), b * 1.2 * ampl)
            return self.libre(l, rc=(0, 9 + haut * .5 + 1.5 * math.sin(2 * w), 2.5 * math.sin(w)), pieds=pieds, plis=plis)

        def nage_u(u, ampl=1., haut=0.):
            q = nage_pose(u, ampl, haut)
            d = ZN - float(q["P"]["corps"][2]) + .006 * math.sin(2 * TAU * u)
            for o in M.os[1:]:
                q["P"][o] = q["P"][o] + np.array((0, 0, d))
            return q
        clip("nage", serie(.72, nage_u), vitesse=.75, ev=[(.05, "clapot"), (.55, "clapot")], eau=True)
        clip("nage_sur_place", serie(.95, lambda u: nage_u(u, .65, 8.)), ev=[(.1, "clapot"), (.6, "clapot")], eau=True)

        def saute_eau(t):
            vol = float(clef(t, [(.22, 0), (.36, 1), (.66, 1), (.80, 0)]))
            fin = float(clef(t, [(.66, 0), (.92, 1), (1, 1)]))
            h = float(clef(t, [(0, 0), (.22, -.11), (.40, .10), (.58, .08), (.76, -.33), (.88, -.65), (1, -.562)]))
            pente = float(clef(t, [(0, 0), (.22, 6), (.38, 24), (.60, -6), (.76, -18), (.90, 6), (1, 9)]))
            l = {"cou1": rot(tangage=float(clef(t, [(0, 0), (.4, 6), (.76, 16), (1, 13)]))), "cou2": rot(tangage=9 * fin), "tete": rot(tangage=-27 * fin - 8 * vol)}
            self.gueule(l, 16 * vol + 7 * fin)
            self.oreilles(l, arriere=30 * vol, ecart=36 * vol + 20 * fin)
            self.queue(l, lambda i, n: (0, (14, 9, 6, 3, 0)[i - 1] + 24 * vol))
            nage = [(-.085, .055), (.02, .02)]
            pieds, plis = {}, {}
            for k in PATTES:
                av = k[0] == "a"
                pieds[k] = (0, (-.14 if av else .15) * vol - (.06 if av else -.02) * fin, (.10 if av else .12) * vol + .055 * fin)
                plis[k] = ((-40 if av else 45) * vol, (-30 if av else 60) * vol)
            q = self.libre(l, dp=(0, 0, h), rc=(0, pente, 0), pieds=pieds, plis=plis)
            if t < .24:
                return self.debout(l, dp=(0, 0, h), rc=(0, pente, 0))
            return q
        clip("saute_eau", serie(1.15, saute_eau, False), False, ev=[(.24, "impulsion"), (.77, "plouf")], eau="sol_puis_eau", transitions=dict(de="debout", vers="nage"))

        def sortie_eau(t):
            """Les antérieurs agrippent le bord (à hauteur de l'eau + 25 cm), les postérieurs poussent."""
            k = float(clef(t, [(0, 0), (.3, .35), (.62, .75), (1, 1)]))
            dz = float(clef(t, [(0, ZN - J["corps"][2]), (.3, ZN - J["corps"][2] + .14), (.62, -.10), (.82, .02), (1, 0)]))
            pente = float(clef(t, [(0, 9), (.3, 36), (.62, 28), (.85, 4), (1, 0)]))
            grip = float(clef(t, [(0, 0), (.2, 1), (.6, 1), (.8, 0)]))
            pousse = float(clef(t, [(.25, 0), (.45, 1), (.62, 1), (.85, 0)]))
            l = {"cou1": rot(tangage=float(clef(t, [(0, 13), (.3, -8), (.8, 6), (1, 0)]))), "cou2": rot(tangage=9 * (1 - k)), "tete": rot(tangage=float(clef(t, [(0, -27), (.3, 0), (1, 0)])))}
            self.gueule(l, 14 * grip)
            self.oreilles(l, arriere=28 * grip, ecart=20 * (1 - k))
            self.queue(l, lambda i, n: (0, (12, 0, -2, 0, 0)[i - 1] * (1 - k) + (14, 9, 6, 3, 0)[i - 1] * k))
            pieds = {c: (0, -.14 * grip, .26 * grip + (.06 if c == "ag" else 0) * grip) for c in ("ag", "ad")}
            pieds.update({c: (0, .08 * pousse - .02, .03 * (1 - k)) for c in ("pg", "pd")})
            plis = {c: (-35 * grip, 0) for c in ("ag", "ad")}
            plis.update({c: (38 * pousse, 30 * pousse) for c in ("pg", "pd")})
            if t > .84:
                return self.debout(l, dp=(0, 0, dz), rc=(0, pente, 0), pieds={c: (0, pieds[c][1], max(0, pieds[c][2])) for c in PATTES})
            return self.libre(l, dp=(0, 0, dz), rc=(0, pente, 0), pieds=pieds, plis=plis)
        clip("sortie_eau", serie(1.5, sortie_eau, False), False, ev=[(.18, "griffes"), (.3, "eclaboussure"), (.52, "griffes"), (.86, "reception")], eau="eau_puis_sol",
             transitions=dict(de="nage", vers="ebroue"))

        # ---------------- touché, mort (sans sang ; chasse : à décider)
        def touche(t):
            k = float(clef(t, [(0, 0), (.16, 1), (.42, .55), (1, 0)]))
            l = {"cou1": rot(lacet=24 * k, tangage=8 * k), "cou2": rot(lacet=22 * k), "tete": rot(lacet=16 * k, roulis=-20 * k), "croupe": rot(tangage=14 * k)}
            self.gueule(l, 26 * k)
            self.oreilles(l, arriere=44 * k)
            self.queue(l, lambda i, n: (0, (14 - 52 * k, 9 - 24 * k, 6 - 10 * k, 3, 0)[i - 1]))
            return self.debout(l, dp=(.04 * k, .06 * k, -.07 * k), rc=(-8 * k, -4 * k, 9 * k), pieds={"ag": (.02 * k, 0, .10 * pic(t, .2, .18))})
        clip("touche", serie(.75, touche, False), False, ev=[(.1, "couinement")], transitions=dict(vers="fuite ou debout"))

        flanc = {"cou1": rot(tangage=-8, lacet=6, roulis=-8), "cou2": rot(tangage=-14, lacet=7), "tete": rot(tangage=-10, lacet=5, roulis=-12), "dos2": rot(tangage=-3), "croupe": rot(tangage=8),
                 "machoire": rot(tangage=-9)}
        for o, a in (("bras_g", 24), ("bras_d", 14), ("avantbras_g", -20), ("avantbras_d", -34), ("main_g", 18), ("main_d", 30), ("cuisse_g", -22), ("cuisse_d", -8),
                     ("jambe_g", 38), ("jambe_d", 18), ("pied_g", -34), ("pied_d", -18)):
            flanc[o] = rot(tangage=a)
        self.queue(flanc, lambda i, n: (-1.2 * i, (-4, -12, -8, -2, 0)[i - 1]))      # au sol, pas plantée dedans
        # couché sur le flanc : les membres du dessous à plat au sol, ceux du dessus retombent vers eux
        for o, a in (("bras_g", 9), ("cuisse_g", 13), ("bras_d", -11), ("cuisse_d", -8)):
            flanc[o] = rot(roulis=a) @ flanc[o]
        for c in "gd":
            flanc[f"oreille_{c}1"] = rot(roulis=14 if c == "g" else -14)
        couche_flanc = self.au_sol(M.pose(flanc, J["corps"] * np.array((1, 1, 0)) + np.array((0, 0, .2)), rot(roulis=86)), -.012)
        plie = self.au_sol(self.debout({"cou1": rot(tangage=-30), "tete": rot(tangage=-6)}, dp=(.02, .02, -.17), rc=(0, -8, 16), om=6))
        mort = self.passage(1.6, [(0, neutre), (.16, self.fondu(neutre, plie, .15), .0), (.45, plie), (.76, couche_flanc), (.88, couche_flanc, .025), (1, couche_flanc)],
                            sol=lambda t: .3 < t <= .45 or t >= .76)
        # la roulade : la hauteur du corps descend d'un trait et les pattes qui passeraient sous le sol se replient dessus
        # (recaler toute la pose sur son point bas faisait sauter le chien en l'air)
        z0, z1 = float(plie["P"]["corps"][2]), float(couche_flanc["P"]["corps"][2])
        for i in range(len(mort)):
            t = i / (len(mort) - 1)
            if not .45 < t < .76:
                continue
            u = lisse((t - .45) / .31)
            q = self.fondu(plie, couche_flanc, u)
            d = z0 + (z1 - z0) * u - float(q["P"]["corps"][2])
            for o in M.os[1:]:
                q["P"][o] = q["P"][o] + np.array((0, 0, d))
            for k, ch in PATTES.items():
                cible = q["P"][ch[3]].copy()
                mini = float(J[ch[3]][2])
                if cible[2] < mini:
                    cible[2] = mini
                    M.membre(q, ch, cible, q["R"][ch[2]], q["R"][ch[3]], A.pli(k))
            mort[i] = q
        clip("mort", mort, False, ev=[(.08, "couinement"), (.74, "chute")], transitions=dict(de="debout"), chasse="a_decider")
        return res

    def fermeture(self, nom, t):
        """Part de fermeture des paupières (0 ouvert, 1 fermé) au temps t (0..1) du clip."""
        clin = lambda *c, l=.012: C.pics(t, list(c), l)
        if nom == "dort":
            return 1.
        if nom == "mort":
            return float(C.lisse(.72, .86, t))
        if nom in ("debout", "assis"):
            return clin(.11, .34, .58, .81, l=.009)
        if nom in ("couche", "regarde"):
            return clin(.22, .47, .49, .78, l=.018)
        if nom in ("caresse", "caresse_assis"):
            return .55 + .35 * max(0., math.sin(TAU * t))
        if nom == "ebroue":
            return float(C.lisse(.08, .16, t) * C.lisse(.86, .74, t))
        if nom == "etire":
            return .9 * float(C.lisse(.40, .48, t) * C.lisse(.66, .58, t))
        if nom == "touche":
            return clin(.18, l=.14)
        if nom == "gratte":
            return .75 * float(C.lisse(.2, .3, t) * C.lisse(.8, .7, t))
        return 0.

    def gueule_close(self, nom, t):
        """Degrés dont la mâchoire se referme (0 : gueule ouverte, langue dehors ; 15 : fermée)."""
        entre = lambda a, b, l=.04: float(C.lisse(a - l, a + l, t) * C.lisse(b + l, b - l, t))
        if nom == "dort":
            return 15.
        if nom == "alerte":
            return 14. * entre(.08, .9)
        if nom in ("flaire", "marche_flaire", "renifle"):
            return 13.
        if nom in ("debout", "assis"):
            return 14. * max(entre(.22, .40), entre(.66, .84))
        if nom == "regarde":
            return 13. * entre(.30, .80, .08)
        if nom == "aboie":
            return 14. * (1 - C.pics(t, [.20, .56], .085))
        if nom == "attaque":
            return 14. * C.pics(t, [.54], .07)
        if nom == "gratte":
            return 8. * entre(.15, .85)
        if nom == "grogne":
            return 8. * entre(.12, .9)
        if nom == "leche_patte":
            return 5.
        if nom in ("nage", "nage_sur_place", "saut_montee", "saut_descente", "saute_eau", "sortie_eau"):
            return 8.
        if nom == "mort":
            return 7. * float(C.lisse(.5, .85, t))
        return 0.

    def animations(self):
        res = []
        for nom, poses, boucle, v, ev, info in self.clips():
            n = len(poses) if boucle else len(poses) - 1
            convs = [self.conv(p, self.fermeture(nom, t_), self.gueule_close(nom, t_)) for p, t_ in ((p, i / max(len(poses) - (0 if boucle else 1), 1)) for i, p in enumerate(poses))]
            f = (lambda cs, n, b: lambda t: cs[int(round(t * n)) % len(cs) if b else min(int(round(t * n)), len(cs) - 1)])(convs, n, boucle)
            a = C.Animation(nom, n / A.IPS, f, boucle=boucle, vitesse=v, evenements=ev, transitions=info.get("transitions"))
            a.eau = info.get("eau")
            a.chasse = info.get("chasse")
            res.append(a)
        return res

    # ------------------------------------------------------------- points de contact, vues de contrôle
    def points(self):
        J = self.J
        r = lambda v: [round(float(x), 4) for x in Q @ np.asarray(v, float)]
        att = getattr(self.M, "attache", None)
        d = {"tete": dict(os="tete", m=r(J["tete"] + np.array((0, -.02, .085))), usage="caresse (main à plat), cible"),
             "dos": dict(os="dos2", m=r((J["dos2"] + J["croupe"]) / 2 + np.array((0, 0, .11))), usage="caresse le long du dos"),
             "poitrail": dict(os="dos2", m=r(J["cou1"] + np.array((0, -.02, -.10))), usage="gratter, repousser"),
             "museau": dict(os="tete", m=r(J["tete"] + np.array((0, -.20, -.02))), usage="flaire la main, reçoit la nourriture"),
             "patte_avant_d": dict(os="doigts_d", m=r(J["doigts_d"]), usage="donne la patte"),
             "corps": dict(os="corps", m=r(J["corps"]), rayon_m=.18, usage="porter (dans les bras), cible de tir (chasse : à décider)")}
        if att:
            d["collier"] = dict(os=att[0], m=r(att[1]), usage="prendre au collier, attacher une laisse ou une corde")
        return d

    def vues(self, ao):
        c = np.array((.0, 0, .34))
        t = Q @ self.J["tete"]
        return [("profil", "debout", 0, (0, -1, .08), c, 4.0), ("trois quarts avant", "debout", 0, (.8, -.6, .28), c, 4.0), ("face", "debout", 0, (1, -.02, .12), c, 3.6),
                ("trois quarts arriere", "debout", 0, (-.75, .6, .45), c, 4.0), ("tete", "debout", 0, (.55, -.83, .10), t + np.array((.07, 0, .02)), 1.1),
                ("tete face", "debout", 0, (1, -.3, .10), t + np.array((.05, 0, .02)), 1.1), ("dessus", "debout", 0, (.05, -.2, 1), c, 3.8),
                ("assis", "assis", 0, (.75, -.65, .2), c, 3.6), ("galop", "galop", 3, (0, -1, .06), c, 4.2),
                ("couche", "couche", 0, (.75, -.65, .35), c * (1, 1, .5), 3.4), ("dort", "dort", 0, (.45, -.89, .25), c * (1, 1, .4) + np.array((.14, 0, 0)), 3.3), ("mort", "mort", 48, (.3, -.8, .55), c * (1, 1, .4), 3.6)]

    def cadre_anim(self):
        def suivre(pose, c):
            P = pose.monde("corps")[1]
            return np.array([P[0] * .6, 0, c[2] + (P[2] - .45) * .35])
        return np.array((0, 0, .33)), 4.6, suivre
