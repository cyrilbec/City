"""Fabrique les animations des personnages à partir des gestes décrits en données (`gestes.py`, catalogue `data/armes/gestes.json`).

    blender -b --factory-startup --python-exit-code 1 -P blender/gestes_animer.py -- [--armes revolver,fusil_verrou] [--gestes viser,tirer*]
        [--personnage Male_Adult_01 | chemin.fbx] [--squelette rocketbox] [--planche] [--sans-glb] [--out out/armes/gestes]

Cinématique inverse à deux os pour les bras et les jambes, mains orientées sur les prises de l'objet, doigts par formes, tronc et tête par
angles. Chaque geste devient une animation du squelette ; l'os ajouté `objet` porte la trajectoire de l'arme (l'y attacher dans le jeu).
`--planche` rend une image par geste avec le personnage et l'arme, pour contrôle."""
import argparse
import fnmatch
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
import gestes as G  # noqa: E402
import naturel  # noqa: E402
import passants  # noqa: E402
import roulis
import souple  # noqa: E402

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def rot(lacet=0.0, tangage=0.0, roulis=0.0):
    """Lacet vers la gauche, bout levé, autour de x (degrés)."""
    return Quaternion(Z, math.radians(lacet)) @ Quaternion(Y, -math.radians(tangage)) @ Quaternion(X, math.radians(roulis))


def repere(a, b):
    x = a.normalized()
    z = x.cross(b)
    if z.length < 1e-4:
        z = x.cross(Z if abs(x.z) < .9 else X)
    z.normalize()
    return Matrix((x, z.cross(x), z)).transposed()


def vers(a0, b0, a1, b1):
    """Rotation qui amène les directions (a0, b0) sur (a1, b1)."""
    return (repere(a1, b1) @ repere(a0, b0).transposed()).to_quaternion()


def lisse(u, allure="doux"):
    u = min(max(u, 0.0), 1.0)
    if allure == "sec":
        return 1 - (1 - u) ** 2
    if allure == "chute":
        return u * u
    if allure == "lin":
        return u
    if allure == "rebond":                          # dépasse un peu puis revient : une arme a un poids
        v = u - 1
        return 1 + v * v * (2.1 * v + 1.1)
    return u * u * (3 - 2 * u)


def melange_q(a, b, w):
    """Comme slerp, mais accepte de dépasser la cible (allure « rebond »)."""
    if w <= 1:
        return a.slerp(b, w)
    b = b.copy()
    b.make_compatible(a)
    axe, angle = (b @ a.inverted()).to_axis_angle()
    return Quaternion(axe, angle * w) @ a


def entre(cles, t):
    """(clé avant, clé après, poids) ; `cles` triées, chaque clé = (t, valeur, allure)."""
    if t <= cles[0][0]:
        return cles[0][1], cles[0][1], 0.0
    for (t0, v0, _), (t1, v1, al) in zip(cles, cles[1:]):
        if t <= t1:
            return v0, v1, lisse((t - t0) / max(t1 - t0, 1e-6), al)
    return cles[-1][1], cles[-1][1], 0.0


OEIL = Vector((.085, -.032, .07))                      # œil droit, depuis la base du crâne
# épaulé : haussement et avancée de l'épaule (degrés), limites du cou penché et de la tête inclinée, direction des coudes, plaque de couche
# « creux » : vers le sternum et au-dessus de l'articulation ; l'avant se mesure sur la peau du personnage (`Rig.creux_peau`)
EPAULE = {"monte": 14.0, "avance": 12.0, "penche": (-10.0, 42.0), "roulis": (-8.0, 18.0), "creux": (.08, .02), "jeu": .018, "couche": .035, "tendu": .85,
          "coudes": {"d": (-.2, -.75, -.65), "g": (.1, .2, -1.0)}, "torsion": .45}


class Rig:
    """Le squelette, ramené dans le repère du personnage (x devant, y à gauche, z en haut, mètres)."""

    def __init__(self, arm, roles):
        self.arm, self.r = arm, roles
        bpy.context.view_layer.update()
        mw = arm.matrix_world
        monde = lambda n: mw @ arm.data.bones[n].head_local
        gauche = monde(roles["main_g"]) - monde(roles["main_d"])
        gauche.z = 0
        gauche.normalize()
        devant = gauche.cross(Z).normalized()
        milieu = (monde(roles["pied_d"]) + monde(roles["pied_g"])) / 2
        base = monde(roles["bassin"])
        origine = Vector((base.x, base.y, milieu.z - .10))
        sol = min((mw @ b.head_local).z for b in arm.data.bones)
        origine.z = min(sol, milieu.z - .08)
        self.c2m = Matrix.Translation(origine) @ Matrix((devant, gauche, Z)).transposed().to_4x4()
        self.a2c = self.c2m.inverted() @ mw
        self.echelle = mw.to_scale().x
        # os « objet » : porte la trajectoire de l'arme, axes du personnage
        c2a = self.a2c.inverted()
        if "objet" not in arm.data.bones:
            bpy.context.view_layer.objects.active = arm
            bpy.ops.object.mode_set(mode="EDIT")
            eb = arm.data.edit_bones.new("objet")
            if "root" in arm.data.edit_bones:
                eb.parent = arm.data.edit_bones["root"]        # un seul os racine : exigé par les moteurs
            o = c2a @ Vector((0, 0, 0))
            axes = [(c2a.to_3x3() @ v).normalized() for v in (X, Y, Z)]
            eb.head, eb.tail = o, o + axes[1] * (.1 / self.echelle)
            eb.align_roll(axes[2])
            bpy.ops.object.mode_set(mode="OBJECT")
        self.ordre, self.parent, self.P, self.Q, self.off, self.rel = [], {}, {}, {}, {}, {}
        a_faire = [b for b in arm.data.bones if b.parent is None]
        while a_faire:
            b = a_faire.pop(0)
            a_faire = list(b.children) + a_faire
            m = self.a2c @ b.matrix_local
            n = b.name
            self.ordre.append(n)
            self.P[n], self.Q[n] = m.translation.copy(), m.to_quaternion()
            p = self.parent[n] = b.parent.name if b.parent else None
            if p:
                self.off[n] = self.Q[p].inverted() @ (self.P[n] - self.P[p])
                self.rel[n] = self.Q[p].inverted() @ self.Q[n]
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        R = self.r
        long = lambda a, b: (self.P[R[b]] - self.P[R[a]]).length
        self.L = {c: (long(f"bras_{c}", f"avant_{c}"), long(f"avant_{c}", f"main_{c}"), long(f"cuisse_{c}", f"jambe_{c}"), long(f"jambe_{c}", f"pied_{c}")) for c in "dg"}
        self.main = {}
        for c in "dg":
            d = R[f"doigts_{c}"]
            poignet = self.P[R[f"main_{c}"]]
            f = (self.P[d[2][0]] - poignet)
            a = self.P[d[1][0]] - self.P[d[4][0]]
            f_u = f.normalized()
            a_u = (a - f_u * a.dot(f_u)).normalized()
            n = a_u.cross(f_u) if c == "d" else f_u.cross(a_u)
            self.main[c] = (f_u, a_u, n.normalized(), f.length)
        self.objet_q = self.Q["objet"]
        self.creux = self.creux_peau()

    def creux_peau(self):
        """Creux de l'épaule droite au repos, depuis l'articulation : on vise la poitrine de face pour trouver la peau."""
        ep = self.P[self.r["bras_d"]]
        dedans, haut = EPAULE["creux"]
        depart = ep + Vector((.5, dedans, haut))
        loin = []
        for m in (x for x in self.arm.children if x.type == "MESH"):
            mw = self.c2m.inverted() @ m.matrix_world
            arbre = BVHTree.FromPolygons([mw @ v.co for v in m.data.vertices], [list(q.vertices) for q in m.data.polygons])
            touche = arbre.ray_cast(depart, Vector((-1, 0, 0)), 1.0)[0]
            if touche:
                loin.append(touche.x - ep.x)
        return Vector((max(loin) if loin else .06, dedans, haut))

    def creux_de(self, epaule, q_tronc):
        """Le creux de l'épaule posée, à un doigt devant la peau (la plaque de couche est plate, la poitrine tournée)."""
        # la profondeur est comptée le long du canon : tournée avec le buste, elle écarterait la crosse de l'œil
        # à plat ventre, ce qui est devant la crosse n'est plus la poitrine mais le dessus de l'épaule, moins loin
        couche = min(max((1 - (q_tronc @ Z).z) / .8, 0.0), 1.0)
        avant = (self.creux.x + EPAULE["jeu"]) * (1 - couche) + EPAULE["couche"] * couche
        return epaule + q_tronc @ Vector((0, self.creux.y, self.creux.z)) + Vector((avant, 0, 0))

    # ---- pose ----
    def pose(self, buste):
        """buste : dict calculé par `Scene.a_l_instant`. Renvoie (positions, rotations, écarts de rotation locale, translations locales)."""
        P, Q, basis, loc = {}, {}, {}, {}

        def place(n, voulu=None, position=None):
            p = self.parent[n]
            if p is None:
                base_p, base_q = self.P[n], self.Q[n]
            else:
                base_p, base_q = P[p] + Q[p] @ self.off[n], Q[p] @ self.rel[n]
            P[n] = position if position is not None else base_p
            Q[n] = voulu if voulu is not None else base_q
            if voulu is not None:
                basis[n] = base_q.inverted() @ Q[n]
            if position is not None:
                loc[n] = (base_q.inverted() @ (position - base_p)) / self.echelle

        return P, Q, basis, loc, place

    def deux_os(self, S, cible, L1, L2, pole):
        d = cible - S
        dist = min(max(d.length, abs(L1 - L2) + .02), L1 + L2 - .004)
        u = d.normalized()
        a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
        h = math.sqrt(max(0.0, L1 * L1 - a * a))
        p = pole - u * pole.dot(u)
        if p.length < 1e-3:
            p = Z.cross(u)
        p.normalize()
        return S + u * a + p * h, S + u * dist, p


class Scene:
    """Un geste appliqué à un squelette et à une arme."""

    def __init__(self, rig, fiche, geste):
        self.rig, self.fiche, self.g = rig, fiche, geste
        self.roule, self._reglages, self._demandes = roulis.concerne(fiche), None, None
        self.os = {o["nom"]: o for o in fiche["os"]}
        t = fiche["tir_et_effets"]
        bouche = Vector(t["bouche"]["m"]) if "bouche" in t else Vector((.2, 0, .04))
        hausse = Vector(t["visee"]["hausse"]["m"]) if t.get("visee") else Vector((bouche.x * .4, bouche.y, bouche.z + .02))
        crosse = fiche["tenue"].get("appui_epaule")
        crosse = Vector(crosse["m"]) if crosse else Vector((-.3, 0, -.05))
        self.points = {"visee": hausse, "crosse": crosse, "ligne": Vector((crosse.x, hausse.y, hausse.z)), "bouche": bouche, "prise": Vector((0, 0, 0))}
        if "main_droite" in self.os:
            self.points["prise"] = Vector(self.os["main_droite"]["pivot"]["m"])

    def point(self, p):
        if isinstance(p, (list, tuple)):
            return Vector(p)
        if p in self.points:
            return self.points[p].copy()
        o = self.os.get(p)
        if o is None:
            return self.points["prise"].copy()
        return Vector(o["piece"]["centre"]["m"] if o.get("mobile") and "piece" in o else o["pivot"]["m"])

    def deplace(self, P, nom, clip, t):
        """Position d'un point de la pièce `nom` à l'instant t du geste, l'animation de l'arme `clip` étant jouée."""
        anim = self.g.get("animation_objet")
        a = self.fiche["animations"].get(clip)
        if not a or not anim:
            return P
        image = min(max((t - anim["depart_s"]) * G.IPS, 0), a["images"])
        while nom in self.os:
            T, R = Vector((0, 0, 0)), Quaternion()
            for piste in a["pistes"]:
                if piste["os"] != nom:
                    continue
                v0, v1, w = entre([(k[0], k[1], "doux") for k in piste["cles"]], image)
                v = v0 + (v1 - v0) * w
                axe = {"x": X, "y": Y, "z": Z}[piste["axe"]]
                if piste["type"] == "rotation":
                    R = Quaternion(axe, math.radians(v)) @ R
                elif piste["type"] == "translation":
                    T += axe * v
            pivot = Vector(self.os[nom]["pivot"]["m"])
            if nom == "canons":
                P = pivot + (P - pivot) * .55       # on tient les canons près de la bascule, pas au milieu
            P = pivot + R @ (P - pivot) + T
            nom = self.os[nom]["parent"]
        return P

    def epauler(self, poids, q_bassin, bassin, q_buste, q_tete):
        """Arme épaulée : l'épaule monte et avance un peu, le cou se penche et la tête s'incline jusqu'à ce que l'œil droit tombe sur la
        ligne de visée d'une crosse calée au creux de l'épaule. Renvoie les rotations imposées (cou, tête, clavicules)."""
        rig, R = self.rig, self.rig.r
        colonne, cou, tete = list(R["colonne"]), R["cou"], R["tete"]
        clav = {c: rig.parent[R[f"bras_{c}"]] for c in "dg"}
        qt = q_buste(1)

        def quat(n):                                         # écart de rotation d'un os du tronc par rapport au repos
            if n in colonne:
                return q_buste((colonne.index(n) + 1) / len(colonne))
            return q_bassin if n == R["bassin"] else quat(rig.parent[n])

        def pos(n):
            if n == R["bassin"]:
                return bassin
            p = rig.parent[n]
            return pos(p) + (quat(p) @ rig.Q[p]) @ rig.off[n]

        base_cou = pos(cou)
        cou0 = qt.slerp(q_tete, .5)
        hausse = {"d": Quaternion(X, math.radians(-EPAULE["monte"])) @ Quaternion(Z, math.radians(EPAULE["avance"])),
                  "g": Quaternion(Z, math.radians(-EPAULE["avance"] * .5))}
        ecart = self.points["visee"] - self.points["crosse"]

        def essai(penche, roulis):
            qn = Quaternion(Y, math.radians(penche)) @ Quaternion(X, math.radians(roulis * .6)) @ cou0
            qh = Quaternion(Y, math.radians(penche * .2)) @ Quaternion(X, math.radians(roulis)) @ q_tete
            oeil = base_cou + (qn @ rig.Q[cou]) @ rig.off[tete] + qh @ OEIL
            qc = qt @ hausse["d"]
            ep = base_cou + (qn @ rig.Q[cou]) @ rig.off[clav["d"]] + (qc @ rig.Q[clav["d"]]) @ rig.off[R["bras_d"]]
            creux = rig.creux_de(ep, qt)
            return qn, qh, Vector((oeil.y - (creux.y + ecart.y), oeil.z - (creux.z + ecart.z + .008), 0))

        p, r = 10.0, 8.0
        for _ in range(8):                                   # deux inconnues (pencher, incliner), deux écarts : Newton
            f = essai(p, r)[2]
            dp, dr = (essai(p + 1, r)[2] - f), (essai(p, r + 1)[2] - f)
            det = dp.x * dr.y - dr.x * dp.y
            if abs(det) < 1e-9:
                break
            p = min(max(p - (f.x * dr.y - dr.x * f.y) / det, EPAULE["penche"][0]), EPAULE["penche"][1])
            r = min(max(r - (dp.x * f.y - f.x * dp.y) / det, EPAULE["roulis"][0]), EPAULE["roulis"][1])
        qn, qh, _ = essai(p, r)
        return {cou: cou0.slerp(qn, poids), tete: q_tete.slerp(qh, poids),
                **{clav[c]: cou0.slerp(qt @ hausse[c], poids) for c in "dg"}}

    def posture(self, t):
        g = self.g
        cles = [(k[0], G.POSTURES[k[1]], "doux") for k in g.get("postures", [[0, g["posture"]]])]
        a, b, w = entre(cles, t)

        def mele(k):
            u, v = a.get(k, 0), b.get(k, 0)
            if isinstance(u, (int, float)):
                return u + (v - u) * w
            if k.startswith("pied"):                     # hauteur non précisée : celle du pied au repos
                z = self.rig.P[self.rig.r[k]].z
                u, v = (*u[:2], z if u[2] is None else u[2]), (*v[:2], z if v[2] is None else v[2])
            return tuple(i + (j - i) * w for i, j in zip(u, v))
        return {k: mele(k) for k in {**a, **b}}

    def cle_libre(self, cles, t, n, defaut):
        if not cles:
            return defaut
        a, b, w = entre([(k[0], Vector(k[1:1 + n]), "doux") for k in cles], t)
        return a + (b - a) * w

    def reglage(self, c, t):
        """Roulis de la main, biais et pivot du coude à l'instant t ; choisis une fois sur tout le geste."""
        if self._reglages is None:
            ref = roulis.repos(self.rig)
            couts = {"d": [], "g": []}
            self._demandes = {}
            for k in range(max(2, round(self.g["duree_s"] * G.IPS) + 1)):
                self.a_l_instant(k / G.IPS)
                for c_, v in self._demandes.items():
                    couts[c_].append(roulis.couts(self.rig, ref[c_], c_, *v))
            self._demandes = None
            self._reglages = {c_: roulis.chemin(v, self.g["boucle"]) for c_, v in couts.items()}
        j = self._reglages[c]
        u = min(max(t * G.IPS, 0), len(j) - 1)
        i = int(u)
        k = min(i + 1, len(j) - 1)
        return [a + (b - a) * (u - i) for a, b in zip(j[i], j[k])]

    def a_l_instant(self, t):
        rig, g, R = self.rig, self.g, self.rig.r
        post = self.posture(t)
        d = g["duree_s"]
        souffle = math.sin(2 * math.pi * t / d) * g.get("respire", 0)
        buste = self.cle_libre(g["buste"], t, 3, Vector((0, 0, 0)))
        tete = self.cle_libre(g["tete"], t, 3, Vector((0, 0, 0)))
        P, Q, basis, loc, place = rig.pose(None)
        q_bassin = rot(post["lacet"]) @ Quaternion(Y, math.radians(post["bascule"]))
        p0 = rig.P[R["bassin"]]
        bassin = Vector((p0.x + post["bassin"][0], p0.y, p0.z * post["bassin"][1]))
        colonne = list(R["colonne"])

        def q_buste(f):
            return (q_bassin @ Quaternion(Z, math.radians(buste[1] * f)) @ Quaternion(Y, math.radians((post["buste"] + buste[0] + souffle * 1.1) * f))
                    @ Quaternion(X, math.radians(buste[2] * f)))
        q_tete = rot(tete[0] + post["lacet"] * 0.0, tete[1], tete[2])
        u, v, w = entre([(k["t"], k, k.get("allure", "doux")) for k in g["objet"]], t)
        epaule = min(max((u["ancre"] == "creux") * (1 - w) + (v["ancre"] == "creux") * w, 0.0), 1.0)
        impose = self.epauler(epaule, q_bassin, bassin, q_buste, q_tete) if epaule > 0 else {}
        jambes = {R[f"cuisse_{c}"]: c for c in "dg"}
        bas = {R[f"jambe_{c}"]: c for c in "dg"}
        pieds = {R[f"pied_{c}"]: c for c in "dg"}
        ik_jambe = {}
        membres = {R[f"{m}_{c}"] for c in "dg" for m in ("bras", "avant", "main")} | {n for c in "dg" for doigt in R[f"doigts_{c}"] for n in doigt} | {"objet"}
        for n in rig.ordre:
            if n in membres or (rig.parent[n] and rig.parent[n] not in P):
                continue                                    # les bras, leurs doigts et ce qui en descend viennent après
            if n in impose:
                place(n, impose[n] @ rig.Q[n])
            elif n == R["bassin"]:
                place(n, q_bassin @ rig.Q[n], bassin)
            elif n in colonne:
                place(n, q_buste((colonne.index(n) + 1) / len(colonne)) @ rig.Q[n])
            elif n == R["cou"]:
                place(n, q_buste(1).slerp(q_tete, .5) @ rig.Q[n])
            elif n == R["tete"]:
                place(n, q_tete @ rig.Q[n])
            elif n in jambes:
                c = jambes[n]
                place(n)
                cible = Vector(post[f"pied_{c}"]) + Z * post.get("talon", 0)      # talon levé : la cheville monte, les orteils restent
                S = P[n]
                genou, cheville, pole = rig.deux_os(S, cible, rig.L[c][2], rig.L[c][3], Vector(post["genou"]).normalized())
                rd = rig.P[R[f"jambe_{c}"]] - rig.P[n]
                place(n, vers(rd, X, genou - S, pole) @ rig.Q[n])
                ik_jambe[c] = (genou, cheville, pole)
            elif n in bas:
                c = bas[n]
                place(n)
                genou, cheville, pole = ik_jambe[c]
                rd = rig.P[R[f"pied_{c}"]] - rig.P[n]
                place(n, vers(rd, X, cheville - P[n], pole) @ rig.Q[n])
            elif n in pieds:
                c = pieds[n]
                pointe = max(75 * min(max((post["bascule"] - 40) / 30, 0), 1), min(75, max(0, (post[f"pied_{c}"][2] - rig.P[n].z - .012) * 2600)), post.get("pointe", 0))
                place(n, Quaternion(Z, math.radians(post.get(f"tourne_{c}", 0))) @ Quaternion(Y, math.radians(pointe)) @ rig.Q[n])
            else:
                place(n)

        # repères du corps
        yaw = rot(post["lacet"])
        haut = q_buste(1)
        col0, col1 = P[colonne[0]], P[colonne[-1]]
        ep_d, ep_g = (P[rig.parent[R[f"bras_{c}"]]] + Q[rig.parent[R[f"bras_{c}"]]] @ rig.off[R[f"bras_{c}"]] for c in "dg")
        q_vue = impose.get(R["tete"], q_tete)
        oeil = P[R["tete"]] + q_vue @ OEIL
        a = {"monde": Vector((0, 0, 0)), "sol": Vector((.30, -.18, 0)), "bassin": bassin,
             "hanche_d": bassin + yaw @ Vector((.02, -.17, .07)), "hanche_g": bassin + yaw @ Vector((.02, .17, .07)),
             "cuisse_d": bassin + yaw @ Vector((0, -.23, -.05)), "cuisse_g": bassin + yaw @ Vector((0, .23, -.05)),
             "ventre": col0 + haut @ Vector((.13, 0, .02)), "poitrine": col1 + haut @ Vector((.14, 0, .04)), "dos": col1 + haut @ Vector((-.11, 0, .10)),
             "epaule_d": ep_d, "epaule_g": ep_g, "creux": rig.creux_de(ep_d, haut), "tete": P[R["tete"]], "oeil": oeil, "menton": oeil + Vector((-.06, -.040, -.082)), "joue": Vector((ep_d.x + .05, oeil.y - .012, oeil.z - .008))}

        self.ancres = a

        # objet
        def pose_objet(k):
            q = rot(*k["rot"])
            point = self.point(k["point"]) if "point" in k else Vector((0, 0, 0))
            return a[k["ancre"]] + Vector(k["pos"]) - q @ point, q
        u, v, w = entre([(k["t"], k, k.get("allure", "doux")) for k in g["objet"]], t)
        (p0_, q0), (p1_, q1) = pose_objet(u), pose_objet(v)
        obj_p, obj_q = p0_ + (p1_ - p0_) * w, melange_q(q0, q1, w)
        obj_p = obj_p + Z * (.004 * souffle)

        # bras un peu court (posture tournée, autre gabarit) : l'arme tenue vient vers l'épaule, de 14 cm au plus
        u, v, w = entre([(k["t"], k, k.get("allure", "doux")) for k in g["droite"]], t)
        posee = self.g.get("arme_posee")                  # crosse au sol : l'arme ne bouge pas pour aider les mains
        part = (1 - w) * ("sur" in u) + w * ("sur" in v)    # en fondu quand la main prend ou lâche : sinon l'arme saute d'une image à l'autre
        if part > 0 and self.fiche["categorie"] != "arme_de_position" and obj_p.z > .3 and not posee:
            tient_ = v if "sur" in v else u
            f_ = (obj_q @ Vector(G.PRISES[tient_["prise"]][0])).normalized()
            vise = obj_p + obj_q @ self.point(tient_["sur"]) - f_ * (rig.main["d"][3] * .72)
            S_d = ep_d
            trop = (vise - S_d).length - (rig.L["d"][0] + rig.L["d"][1] - .015)
            if trop > 0:
                obj_p = obj_p - (vise - S_d).normalized() * min(trop, .14) * part
        u, v, w = entre([(k["t"], k, k.get("allure", "doux")) for k in g["gauche"]], t)
        if "suit" in v and not posee and obj_p.z > .3 and post["bascule"] < 45 and self.fiche["categorie"] != "arme_de_position":       # la pièce manœuvrée par la main gauche
            vise = obj_p + obj_q @ self.deplace(self.point(v["sur"]), v["sur"], v["suit"], t)
            trop = (vise - ep_g).length - (rig.L["g"][0] + rig.L["g"][1] + .02)
            if trop > 0:
                obj_p = obj_p - (vise - ep_g).normalized() * min(trop, .14)

        # mains
        erreurs, poignets = {}, {}
        for c, nom_cles in (("d", "droite"), ("g", "gauche")):
            f_r, a_r, n_r, paume = rig.main[c]

            def etat(k):
                if "sur" in k:
                    pt = self.point(k["sur"])
                    if "suit" in k:
                        pt = self.deplace(pt, k["sur"], k["suit"], t)
                    pt = pt + Vector(k.get("decalage", (0, 0, 0)))
                    fl, al = G.PRISES[k["prise"]]
                    f = (obj_q @ Vector(fl)).normalized()
                    al = obj_q @ Vector(al)
                    cote = True
                else:
                    pt = a[k["ancre"]] + Vector(k["pos"])
                    f = Vector(k["doigts"]).normalized()
                    al = Vector(k["pouce"])
                    cote = False
                al = al - f * al.dot(f)
                al.normalize()
                n = al.cross(f) if c == "d" else f.cross(al)
                if cote:
                    avance, creux = G.PAUMES.get(k["forme"], (.72, .028))
                    tenu = obj_p + obj_q @ pt
                    pt = tenu - f * (paume * avance) - n * creux
                return pt, vers(f_r, a_r, f, al), G.MAINS[k["forme"]], cote, tenu if cote else pt
            u, v, w = entre([(k["t"], k, k.get("allure", "doux")) for k in g[nom_cles]], t)
            e0, e1 = etat(u), etat(v)
            S_ = P[rig.parent[R[f"bras_{c}"]]] + Q[rig.parent[R[f"bras_{c}"]]] @ rig.off[R[f"bras_{c}"]]
            portee = rig.L[c][0] + rig.L[c][1] - .008

            def glisse(k, e):
                """Trop loin du fût : la main recule le long de l'arme jusqu'à pouvoir le tenir."""
                porte = portee * (1 - (1 - EPAULE["tendu"]) * epaule)      # épaulé : coude gauche plié, pas bras tendu
                poignee = bool(epaule) and c == "g" and "suit" in k          # pompe, levier : la main tient l'arrière de la pièce
                # arme de trait tendue : la main ne quitte pas la poignée, l'écart doit se voir
                if g.get("arme_posee") or not (k.get("sur") == "main_gauche" or poignee) or (e[0] - S_).length <= porte:
                    return e
                axe = obj_q @ X
                recul = 0.0
                butee = .05 if poignee else self.points["prise"].x + self.point("main_gauche").x - (.13 - .05 * epaule)
                while (e[0] - axe * recul - S_).length > porte and recul < butee:
                    recul += .01
                return (e[0] - axe * recul,) + e[1:4] + (e[4] - axe * recul,)
            e0, e1 = glisse(u, e0), glisse(v, e1)
            poignet, q_main = e0[0] + (e1[0] - e0[0]) * w, melange_q(e0[1], e1[1], w)
            forme = [[i + (j - i) * w for i, j in zip(x, y)] for x, y in zip(e0[2], e1[2])]
            bras, avant, main = R[f"bras_{c}"], R[f"avant_{c}"], R[f"main_{c}"]
            signe = -1 if c == "d" else 1
            place(bras)
            S = P[bras]
            if self.roule:                                 # main haute : la clavicule accompagne le bras
                d_ = poignet - S
                monte = min(max((math.degrees(d_.angle(-Z)) - 90) * .45, 0), 22)
                if monte > .5:
                    clav = rig.parent[bras]
                    place(clav, Quaternion(haut @ X, math.radians(monte * signe)) @ Q[clav])
                    place(bras)
                    S = P[bras]
            bas_ = min(max((S.z - poignet.z) / .30, 0), 1)
            pole = Vector((-.15, signe * 1.0, -.15)).lerp(Vector((-.28, signe * .55, -.78)), bas_)
            tient = e0[3] * (1 - w) + e1[3] * w             # main sur l'arme
            if self.roule and tient > 0:                    # la place du coude tourne avec le bras : pas de bascule quand la main passe de côté
                droit = 1 - min(max((post["bascule"] - 16) / 22, 0), 1)     # debout seulement : penché ou couché, la place habituelle
                pole = pole.lerp(roulis.coude(S, poignet, signe), tient * droit)
            if not self.roule and post["bascule"] > 45:    # à plat ventre, les coudes restent au sol
                pole = Vector((-.1, signe * .8, -.6))
            elif post["bascule"] > 55:                     # outils : on y vient sans saut
                pole = pole.lerp(Vector((-.1, signe * .8, -.6)), min((post["bascule"] - 55) / 25, 1))
            if epaule and post["bascule"] <= 45:           # épaulé : coude droit bas et un peu écarté, coude gauche sous le fût
                pole = pole.lerp(rot(post["lacet"]) @ Vector(EPAULE["coudes"][c]), epaule)
            if "coude" in u or "coude" in v:              # le geste dit où va le coude (main haute : le calcul par défaut le fait basculer)
                pu, pv = (rot(post["lacet"]) @ Vector(k["coude"]) if "coude" in k else pole for k in (u, v))
                pole = pu.lerp(pv, w)
            if self.roule:                                 # la main tourne autour du manche, le coude pivote (roulis.py)
                prise = e0[4] + (e1[4] - e0[4]) * w       # centre de rotation : le point tenu, glissé en continu jusqu'au poignet libre
                if self._demandes is not None:
                    tronc = (P[R["bassin"]], P[R["colonne"][-1]] + Vector((0, 0, .12)), .13)
                    crane = (P[R["tete"]] + Vector((.01, 0, .05)), P[R["tete"]] + Vector((.01, 0, .09)), .105)
                    cuisses = [(P[R[f"cuisse_{k_}"]], P[R[f"jambe_{k_}"]], .075) for k_ in "dg"]
                    self._demandes[c] = (S.copy(), prise, poignet, q_main, pole, (tronc, crane, *cuisses), haut @ X, haut @ Z, not (e0[3] or e1[3]))
                else:
                    r_, b_, p_ = self.reglage(c, t)       # tel que calculé : le doser par la prise déroulait le poignet d'un coup
                    poignet, q_main = roulis.applique(rig, c, prise, poignet, q_main, r_, b_)
                    pole = roulis.pivote(pole, S, poignet, p_)
            coude, fin, pl = rig.deux_os(S, poignet, rig.L[c][0], rig.L[c][1], pole)
            poignets[c] = (fin, q_main)
            if (fin - poignet).length > .001 and e0[3] and e1[3]:
                erreurs[c] = (fin - poignet).length

            q_bras = vers(rig.P[avant] - rig.P[bras], X, coude - S, -pl)
            place(bras, q_bras @ rig.Q[bras])
            place(avant)
            pouce = q_main @ a_r
            q_av = vers(rig.P[main] - rig.P[avant], a_r, fin - P[avant], pouce * .8 - pl * .2)
            if epaule:                                  # sans os de torsion, l'avant-bras n'en prend qu'une part : le coude ne s'écrase pas
                q_pli = (q_bras @ (rig.P[main] - rig.P[avant])).rotation_difference(fin - P[avant]) @ q_bras
                q_av = q_av.slerp(q_pli, epaule * (1 - EPAULE["torsion"]))
            if self.roule:                                 # la vrille de l'avant-bras suit la main : pas de bascule quand le pouce s'aligne avec lui
                q_av = (q_main @ (rig.P[main] - rig.P[avant])).rotation_difference(fin - P[avant]) @ q_main
            place(avant, q_av @ rig.Q[avant])
            place(main, q_main @ rig.Q[main])
            for i, doigt in enumerate(R[f"doigts_{c}"]):
                d1 = (rig.P[doigt[1]] - rig.P[doigt[0]]).normalized()
                vers_quoi = (n_r - a_r * .9).normalized() if i == 0 else n_r
                axe = d1.cross(vers_quoi).normalized()
                q = q_main
                for j, os_ in enumerate(doigt):
                    q = q @ Quaternion(axe, math.radians(forme[i][j]))
                    place(os_, q @ rig.Q[os_])
        place("objet", obj_q @ rig.Q["objet"], obj_p)
        for n in rig.ordre:
            if n not in P:
                place(n)
        self.dernier = (P, obj_p, obj_q)
        self.poignets = poignets
        return basis, loc, (obj_p, obj_q), erreurs


    def joints(self):
        """Joints simulés des pièces souples, image par image (repère de l'arme) ; calculés une fois par geste."""
        if getattr(self, "_joints", None) is None:
            images = []
            for k in range(max(2, round(self.g["duree_s"] * G.IPS) + 1)):
                self.a_l_instant(k / G.IPS)
                P, p, q = self.dernier
                images.append((p.copy(), q.copy(), souple._capsules(P, self.rig.r)))
            self._joints = souple.simule(self.fiche, self.g, images)
        return self._joints

    def joints_a(self, t):
        j = self.joints()
        u = min(max(t * G.IPS, 0), len(j) - 1)
        i = int(u)
        k = min(i + 1, len(j) - 1)
        return [a.lerp(b, u - i) for a, b in zip(j[i], j[k])]

    def souple_a(self, t):
        return souple.rotations(self.fiche, self.g, self.joints_a(t), t)

    def accessoire(self, t):
        """Flèche (ou carreau) montrée avec le geste à l'instant t, après `a_l_instant(t)` : (position du talon, rotation), ou None.
        En main : le talon au bout des doigts, la pointe dans leur sens ; encochée : le talon sur la corde, la hampe sur le repose-flèche."""
        acc = self.g.get("accessoire")
        ou = None
        for quand, lieu in (acc or {}).get("suit", []):
            if t >= quand - 1e-6:
                ou = lieu
        if ou is None:
            return None
        _, obj_p, obj_q = self.dernier
        if ou == "encoche":
            talon = self.deplace(self.point("encoche"), "encoche", (self.g.get("animation_objet") or {}).get("nom"), t)
            sens = self.point("bouche") - talon
            return obj_p + obj_q @ talon, obj_q @ X.rotation_difference(sens.normalized())
        fin, q_main = self.poignets["d"]
        f_r, a_r, n_r, _ = self.rig.main["d"]
        f, pouce = q_main @ f_r, q_main @ a_r
        along, side = G.TALON_EN_MAIN
        return fin + f * along + (q_main @ n_r) * side, vers(X, Z, f, pouce)


def dans_capsule(p, a, b, rayon):
    """Profondeur d'un point dans une capsule (0 si dehors)."""
    d = b - a
    u = min(max((p - a).dot(d) / max(d.length_squared, 1e-9), 0), 1)
    return max(0.0, rayon - (p - a - d * u).length)


class Mesures:
    """Défauts d'un geste, lus image par image : ce qu'une image fixe ne montre pas."""

    def __init__(self, sc):
        self.sc, self.prec = sc, None
        self.saut = self.glisse = self.dedans = self.coude = 0.0
        self.saut_os = ""
        boite = sc.fiche["maillage"]
        x0, x1 = boite["boite_min"]["m"][0], boite["boite_max"]["m"][0]
        z = (boite["boite_min"]["m"][2] + boite["boite_max"]["m"][2]) / 2
        self.axe = [Vector((x0 + (x1 - x0) * i / 14, 0, z)) for i in range(15)]

    def image(self, t):
        sc, rig, R = self.sc, self.sc.rig, self.sc.rig.r
        P, op, oq = sc.dernier
        Q = {}
        for n in (R[f"{m}_{c}"] for c in "dg" for m in ("bras", "avant", "main")):
            Q[n] = None
        # corps : tronc, tête, cuisses
        tronc = (P[R["bassin"]], P[R["colonne"][-1]] + Vector((0, 0, .12)), .11)
        tete = (P[R["tete"]] + Vector((.01, 0, .05)), P[R["tete"]] + Vector((.01, 0, .09)), .085)
        cuisses = [(P[R[f"cuisse_{c}"]], P[R[f"jambe_{c}"]], .065) for c in "dg"]
        if sc.fiche["categorie"] != "arme_de_position":
            for x in (sc.joints_a(t)[1:] if sc.g.get("souple") else self.axe):
                m = op + oq @ x
                for c in (tronc, tete, *cuisses):
                    self.dedans = max(self.dedans, dans_capsule(m, *c))
        pts = {n: P[R[n]] for n in ("main_d", "main_g", "avant_d", "avant_g", "pied_d", "pied_g")}
        pts["objet"] = op
        if self.prec:
            for n, p in pts.items():
                d = (p - self.prec[n]).length
                if d > self.saut:
                    self.saut, self.saut_os = d, n
            if not sc.g.get("postures"):
                self.glisse = max(self.glisse, *((pts[n] - self.depart[n]).length for n in ("pied_d", "pied_g")))
        else:
            self.depart = pts
        self.prec = pts

    def bilan(self):
        return {"saut_cm": round(self.saut * 100), "saut_de": self.saut_os, "traverse_cm": round(self.dedans * 100), "glisse_cm": round(self.glisse * 100, 1)}


def anime_arme(arme, fiche, g, t, sc=None):
    """Pièces de l'arme à l'instant t du geste (ses os ont les axes du monde au repos)."""
    squelette = next((x for x in arme if x.type == "ARMATURE"), None)
    if not squelette:
        return
    for pb in squelette.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion, pb.location, pb.scale = Quaternion(), Vector((0, 0, 0)), Vector((1, 1, 1))
    if g.get("souple") and sc is not None:
        souple.pose(squelette, sc.souple_a(t))
        return
    anim = g.get("animation_objet")
    a = fiche["animations"].get(anim["nom"]) if anim else None
    if not a:
        return
    image = min(max((t - anim["depart_s"]) * G.IPS, 0), a["images"])
    for piste in a["pistes"]:
        pb = squelette.pose.bones.get(piste["os"])
        if not pb:
            continue
        v0, v1, w = entre([(k[0], k[1], "doux") for k in piste["cles"]], image)
        v = v0 + (v1 - v0) * w
        axe = {"x": X, "y": Y, "z": Z}[piste["axe"]]
        repos = pb.bone.matrix_local.to_quaternion()
        if piste["type"] == "rotation":
            pb.rotation_quaternion = repos.inverted() @ Quaternion(axe, math.radians(v)) @ repos @ pb.rotation_quaternion
        elif piste["type"] == "echelle":
            local = repos.inverted() @ axe                      # axe du monde vu dans le repère de l'os
            pb.scale[max(range(3), key=lambda i: abs(local[i]))] *= v
        else:
            pb.location = pb.location + repos.inverted() @ (axe * v)


def applique(rig, basis, loc):
    for pb in rig.arm.pose.bones:
        pb.rotation_quaternion = basis.get(pb.name, Quaternion())
        pb.location = loc.get(pb.name, Vector((0, 0, 0)))


def action(nom, rig, images):
    """images : [(basis, loc)] à 30 images par seconde."""
    act = bpy.data.actions.new(nom)
    slot = act.slots.new(id_type="OBJECT", name="perso")
    bande = act.layers.new("geste").strips.new(type="KEYFRAME")
    sac = bande.channelbag(slot, ensure=True)
    n = len(images)

    def courbe(chemin, i, valeurs):
        fc = sac.fcurves.new(chemin, index=i)
        fc.keyframe_points.add(n)
        fc.keyframe_points.foreach_set("co", [x for k, v in enumerate(valeurs) for x in (float(k), v)])
        fc.keyframe_points.foreach_set("interpolation", [1] * n)
        fc.update()
    os_q = sorted({k for b, _ in images for k in b})
    for o in os_q:
        suite, prec = [], Quaternion()
        for b, _ in images:
            q = b.get(o, Quaternion()).copy()
            q.make_compatible(prec)
            suite.append(q)
            prec = q
        for i in range(4):
            courbe(f'pose.bones["{o}"].rotation_quaternion', i, [q[i] for q in suite])
    for o in sorted({k for _, l in images for k in l}):
        for i in range(3):
            courbe(f'pose.bones["{o}"].location', i, [l.get(o, Vector((0, 0, 0)))[i] for _, l in images])
    return act, slot


def fiches_armes():
    with open(os.path.join(RACINE, "data", "armes", "referentiel.json"), encoding="utf-8") as fh:
        base = json.load(fh)["armes"]
    with open(os.path.join(RACINE, "data", "armes", "gestes.json"), encoding="utf-8") as fh:
        gestes = json.load(fh)["armes"]
    variantes = {}
    chemin = os.path.join(RACINE, "out", "armes", "referentiel_variantes.json")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as fh:
            variantes = json.load(fh)["armes"]
    return base, gestes, variantes


def fiches_objets():
    """Objets du quotidien (`--catalogue objets`) : même forme que les armes ; `objets_gestes` ajoute ses postures et ses prises."""
    import objets_gestes as OG
    with open(os.path.join(OG.DATA, "gestes_secteur.json"), encoding="utf-8") as fh:
        return OG.lit(), json.load(fh)["objets"], {}


def fiche_de(nom, base, variantes):
    if nom in base:
        return base[nom], nom
    v = variantes[nom]
    b = json.loads(json.dumps(base[v["variante_de"]]))
    for o in b["os"]:
        if o["nom"] in v.get("pivots", {}):
            p = v["pivots"][o["nom"]]
            d = Vector(p["m"]) - Vector(o["pivot"]["m"])
            o["pivot"] = p
            if "piece" in o:
                o["piece"]["centre"]["m"] = list(Vector(o["piece"]["centre"]["m"]) + d)
    b["tir_et_effets"].update(v.get("tir_et_effets", {}))
    b["tenue"].update(v.get("tenue", {}))
    b["fichiers"], b["id"] = v["fichiers"], nom
    return b, v["variante_de"]


def charge_personnage(qui):
    chemin = qui if qui.lower().endswith(".fbx") else os.path.join(RACINE, "assets", "people", qui, qui + ".fbx")
    if not os.path.exists(chemin):
        sys.exit(f"personnage introuvable : {chemin}")
    bpy.ops.import_scene.fbx(filepath=chemin)
    importes = list(bpy.data.objects)
    source = next(o for o in importes if o.type == "ARMATURE")
    source.animation_data_clear()
    for pb in source.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()
    # Rocketbox est en centimètres avec une échelle d'objet de 0,01 : même squelette propre que les passants du jeu
    # (mètres, os « root »), sinon le personnage fait 1,7 cm dans Unreal
    arm = passants.clean_rig(source, "Armature_perso")
    peaux = [o for o in importes if o.type == "MESH"]
    peaux = [o for o in peaux if "hipoly" in o.name.lower()] or [max(peaux, key=lambda o: len(o.data.polygons))]
    corps = [passants.attach(arm, o, "perso_" + o.name) for o in peaux]
    for o in importes:
        bpy.data.objects.remove(o)
    arm.name = arm.data.name = "Armature"                      # nom ignoré par Unreal à l'import FBX
    return arm, corps


def fbx(chemin, objets, anim):
    """Mêmes réglages que les passants du jeu (tools/export_passants.py)."""
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for x in objets:
        x.select_set(True)
    bpy.context.view_layer.objects.active = objets[0]
    bpy.ops.export_scene.fbx(filepath=chemin, use_selection=True, object_types={"ARMATURE"} if anim else {"ARMATURE", "MESH"},
                             apply_scale_options="FBX_SCALE_ALL", add_leaf_bones=False, use_armature_deform_only=False, bake_anim=anim,
                             bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                             bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0., path_mode="RELATIVE",
                             colors_type="LINEAR", primary_bone_axis="Y", secondary_bone_axis="X", mesh_smooth_type="FACE")


def exporte_souple(glb, sortie, modele, gestes):
    """Les pièces souples de l'arme, un clip par geste (mêmes noms et mêmes durées que ceux du personnage)."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=glb)
    neufs = [x for x in bpy.data.objects if x not in avant]
    squelette = next(x for x in neufs if x.type == "ARMATURE")
    squelette.animation_data_clear()
    for pb in squelette.pose.bones:
        pb.rotation_mode = "QUATERNION"
    faites = []
    for ident, suite in gestes:
        images = []
        for rot_ in suite:
            souple.pose(squelette, rot_)
            images.append(({n: squelette.pose.bones[n].rotation_quaternion.copy() for n in rot_}, {}))
        act = bpy.data.actions.new(f"{modele}_arme__{ident}")
        slot = act.slots.new(id_type="OBJECT", name="arme")
        sac = act.layers.new("geste").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
        for os_ in images[0][0]:
            suite_q, prec = [], Quaternion()
            for q, _ in images:
                v = q[os_].copy()
                v.make_compatible(prec)
                suite_q.append(v)
                prec = v
            for i in range(4):
                fc = sac.fcurves.new(f'pose.bones["{os_}"].rotation_quaternion', index=i)
                fc.keyframe_points.add(len(suite_q))
                fc.keyframe_points.foreach_set("co", [x for k, v in enumerate(suite_q) for x in (float(k), v[i])])
                fc.update()
        piste = squelette.animation_data_create().nla_tracks.new()
        piste.name = ident
        bande = piste.strips.new(ident, 0, act)
        bande.action_slot = slot
        faites.append(act)
    for pb in squelette.pose.bones:
        pb.rotation_quaternion = Quaternion()
    bpy.ops.object.select_all(action="DESELECT")
    squelette.select_set(True)
    bpy.context.view_layer.objects.active = squelette
    bpy.ops.export_scene.gltf(filepath=sortie, export_format="GLB", use_selection=True, export_animations=True, export_animation_mode="NLA_TRACKS",
                              export_force_sampling=True, export_optimize_animation_size=True)
    for x in neufs:
        bpy.data.objects.remove(x)
    for act in faites:
        bpy.data.actions.remove(act)


def montre_accessoire(sc, t, objets, racine):
    """Place la flèche du geste pour le rendu, ou la cache."""
    if not objets:
        return
    ou = sc.accessoire(t)
    for x in objets:
        x.hide_render = ou is None
    if ou:
        echelle = sc.g["accessoire"].get("echelle", (1, 1, 1))
        racine.matrix_world = sc.rig.c2m @ Matrix.LocRotScale(ou[0], ou[1], Vector(echelle))


def cadre(cam, rig, nom_vue, g):
    vue = None if nom_vue in ("pres", "dessus") else {"droite": Vector((2.4, -2.4, .9)), "gauche": Vector((2.4, 2.4, .9)), "face": Vector((3, -.01, .4)), "profil": Vector((0, -3, .3)), "cible": Vector((3, -.01, .1)), "dos": Vector((-2.4, -1.6, 1.5))}[nom_vue]
    centre = Vector((.2, 0, .95 if g["posture"] != "couche" else .45))
    cam.data.ortho_scale = 2.15
    if nom_vue in ("pres", "dessus"):                      # tête et mains ; la ligne des épaules et des coudes vue d'en haut
        centre = Vector((.2, -.05, 1.42 if g["posture"] not in ("arc_genou", "arc_accroupi", "accroupi", "genou") else 1.0))
        cam.data.ortho_scale = .95 if nom_vue == "pres" else 1.5
        vue = Vector((.5, -3, .35)) if nom_vue == "pres" else Vector((.001, -.01, 3))
    cam.location = rig.c2m @ (centre + vue)
    cam.rotation_euler = ((rig.c2m @ centre) - cam.location).to_track_quat("-Z", "Y").to_euler()


def studio():
    s = bpy.context.scene
    s.render.engine = "BLENDER_WORKBENCH"
    s.display.shading.light = "STUDIO"
    s.display.shading.color_type = "OBJECT"
    s.display.shading.show_cavity = True
    s.render.resolution_x = s.render.resolution_y = 300
    s.world = bpy.data.worlds.new("fond")
    s.display.shading.background_type = "WORLD"
    s.world.color = (.35, .36, .38)
    s.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    s.camera = cam
    bpy.ops.mesh.primitive_plane_add(size=6)
    bpy.context.object.color = (.22, .2, .18, 1)
    bpy.context.object.name = "plancher"
    return cam


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--armes", default="")
    ap.add_argument("--gestes", default="*")
    ap.add_argument("--personnage", default="Male_Adult_01")
    ap.add_argument("--squelette", default="rocketbox", choices=sorted(G.SQUELETTES))
    ap.add_argument("--planche", action="store_true")
    ap.add_argument("--sans-glb", action="store_true")
    ap.add_argument("--avec-maillage", action="store_true", help="joindre le personnage au GLB (nécessaire pour un premier import dans un moteur)")
    ap.add_argument("--fbx", action="store_true", help="aussi en FBX pour Unreal : un fichier par geste, et le personnage (avec l'os « objet »)")
    ap.add_argument("--film", type=int, default=0, help="nombre d'images par geste, sous deux angles (out/.../film/)")
    ap.add_argument("--taille", type=int, default=300, help="côté des images, en pixels")
    ap.add_argument("--vues-film", default="droite,profil", help="angles du film : droite, gauche, face, profil, dos, cible, pres, dessus")
    ap.add_argument("--controle", default="", help="fichier JSON des défauts mesurés image par image")
    ap.add_argument("--vue", default="droite", choices=("droite", "gauche", "face", "profil"))
    ap.add_argument("--catalogue", default="armes", choices=("armes", "objets"), help="« objets » : ceux de data/modeles (--armes les nomme aussi)")
    ap.add_argument("--out", default="", help="défaut : out/armes/gestes (objets : out/modeles/gestes)")
    o = ap.parse_args(a)
    o.out = os.path.abspath(o.out or os.path.join(RACINE, "out", "modeles" if o.catalogue == "objets" else "armes", "gestes"))
    base, gestes, variantes = fiches_objets() if o.catalogue == "objets" else fiches_armes()
    noms = [n for n in o.armes.split(",") if n] or list(gestes)
    motifs = o.gestes.split(",")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm, corps = charge_personnage(o.personnage)
    rig = Rig(arm, G.SQUELETTES[o.squelette])
    cam = studio() if o.planche or o.film else None
    if cam:
        bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = o.taille
    for m in corps:
        m.color = (.72, .62, .55, 1)
    os.makedirs(o.out, exist_ok=True)
    dossier_fbx = os.path.join(o.out, "unreal")
    if o.fbx:
        fbx(os.path.join(dossier_fbx, f"SK_{o.personnage}.fbx"), [arm, *corps], False)
    pire, total, bilans, ecrits = [], 0, [], []
    for nom in noms:
        fiche, modele = fiche_de(nom, base, variantes)
        liste = [g for g in gestes[modele] if any(fnmatch.fnmatch(g["id"], m) for m in motifs)]
        arme = []
        if o.planche or o.film:
            avant = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=os.path.join(RACINE, fiche["fichiers"]["glb"]))
            arme = [x for x in bpy.data.objects if x not in avant]
            for x in arme:
                x.animation_data_clear()
                x.color = (.16, .17, .2, 1)
            racine_arme = next((x for x in arme if x.type == "ARMATURE" and x.parent is None), arme[0])
            autres, racine_autre = [], None
            modele_acc = next((g["accessoire"]["modele"] for g in liste if g.get("accessoire")), None)
            if modele_acc:
                avant = set(bpy.data.objects)
                bpy.ops.import_scene.gltf(filepath=os.path.join(RACINE, base[modele_acc]["fichiers"]["glb"]))
                autres = [x for x in bpy.data.objects if x not in avant]
                for x in autres:
                    x.animation_data_clear()
                    x.color = (.75, .55, .2, 1)
                racine_autre = next((x for x in autres if x.type == "ARMATURE" and x.parent is None), autres[0])
        pistes, souples_ = [], []
        for g in liste:
            sc = Scene(rig, fiche, g)
            mains_ = set()
            n = max(2, round(g["duree_s"] * G.IPS) + 1)
            images, err = [], 0.0
            if o.controle:
                m = Mesures(sc)
                par_main = {}
                for k in range(n):
                    _, _, _, e = sc.a_l_instant(k / G.IPS)
                    err = max([err, *e.values()])
                    for c_, v_ in e.items():
                        if round(v_ * 100) > par_main.get(c_, (0, 0))[0]:
                            par_main[c_] = (round(v_ * 100), round(k / G.IPS, 2))
                    if g.get("souple"):
                        sc.joints()
                        sc.a_l_instant(k / G.IPS)
                    m.image(k / G.IPS)
                bilans.append({"arme": nom, "geste": g["id"], "portee_cm": round(err * 100), "mains": par_main, **m.bilan()})
            if not o.sans_glb:
                for k in range(n):
                    basis, loc, _, e = sc.a_l_instant(k / G.IPS)
                    images.append((basis, loc))
                    err = max([err, *e.values()])
                    mains_.update(k_ for k_, v_ in e.items() if v_ > .03)
                act, slot = action(f"{modele}__{g['id']}", rig, images)
                # `dans_le_sol` : l'outil entre exprès dans l'eau ou la terre ; le correcteur l'en sortirait et décollerait une main
                reste = [] if g.get("dans_le_sol") else naturel.naturalise(arm, act, modele, o.catalogue)   # docs/ANIMATIONS_GARDE_FOUS.md
                if reste:
                    print(f"NATUREL {nom} {g['id']} : reste {reste}", flush=True)
                piste = arm.animation_data_create().nla_tracks.new()
                piste.name = g["id"]
                bande = piste.strips.new(g["id"], 0, act)
                bande.action_slot = slot
                piste.mute = True
                pistes.append((piste, act))
            total += 1
            if g.get("souple") and not o.sans_glb:
                souples_.append((g["id"], [souple.rotations(fiche, g, j, k / G.IPS) for k, j in enumerate(sc.joints())]))
            if o.fbx and not o.sans_glb:
                arm.animation_data.action, arm.animation_data.action_slot = act, slot
                sc_ = bpy.context.scene
                sc_.render.fps, sc_.frame_start, sc_.frame_end = G.IPS, 0, n - 1
                sc_.name = g["id"]                                 # l'exportateur nomme la prise d'après la scène
                fbx(os.path.join(dossier_fbx, nom, g["id"] + ".fbx"), [arm], True)
                arm.animation_data.action = None
                for pb in arm.pose.bones:
                    pb.rotation_quaternion, pb.location = Quaternion(), Vector((0, 0, 0))
            if o.film:
                for x in arme:
                    x.hide_render = bool(g.get("sans_objet"))
                for vue in o.vues_film.split(","):
                    for k in range(o.film):
                        u = k / (o.film if g["boucle"] else o.film - 1)
                        if g.get("souple"):
                            sc.joints()                        # calculés avant : ils rejouent le geste entier
                        basis, loc, (p, q), _ = sc.a_l_instant(u * g["duree_s"])
                        parti = next((ev[0] for ev in g["evenements"] if ev[1] in ("arme_lachee", "grenade_lachee")), None)
                        for x in arme:                      # lancée : après le lâcher, c'est au jeu de la faire voler
                            x.hide_render = bool(g.get("sans_objet")) or (parti is not None and g["famille"] != "transport" and u * g["duree_s"] > parti + .05)
                        applique(rig, basis, loc)
                        anime_arme(arme, fiche, g, u * g["duree_s"], *([sc] if g.get("souple") else []))
                        racine_arme.matrix_world = rig.c2m @ Matrix.LocRotScale(p, q, None)
                        montre_accessoire(sc, u * g["duree_s"], autres, racine_autre)
                        cadre(cam, rig, vue, g)
                        bpy.context.scene.render.filepath = os.path.join(o.out, "film", nom, f"{g['id']}__{vue}__{k:02d}.png")
                        bpy.ops.render.render(write_still=True)
            if o.planche:
                moment = next((ev[0] for ev in g["evenements"] if ev[1] in ("coup", "fenetre_d_impact", "impact", "grenade_lachee", "arme_au_sol", "mains_en_l_air")), None)
                if moment is None:
                    moment = g["duree_s"] * (.55 if not g["boucle"] else .25)
                basis, loc, (p, q), e = sc.a_l_instant(moment)
                err = max([err, *e.values()])
                mains_.update(k_ for k_, v_ in e.items() if v_ > .03)
                applique(rig, basis, loc)
                anime_arme(arme, fiche, g, moment, *([sc] if g.get("souple") else []))
                racine_arme.matrix_world = rig.c2m @ Matrix.LocRotScale(p, q, None)
                montre_accessoire(sc, moment, autres, racine_autre)
                cadre(cam, rig, o.vue, g)
                for x in arme:
                    x.hide_render = bool(g.get("sans_objet"))
                bpy.context.scene.render.filepath = os.path.join(o.out, "controle", nom, g["id"] + ".png")
                bpy.ops.render.render(write_still=True)
            if err > .03:
                pire.append((round(err * 100), nom, g["id"] + " " + "".join(sorted(mains_))))
        if pistes:
            for piste, _ in pistes:
                piste.mute = False
            for pb in arm.pose.bones:
                pb.rotation_quaternion, pb.location = Quaternion(), Vector((0, 0, 0))
            bpy.ops.object.select_all(action="DESELECT")
            arm.select_set(True)
            if o.avec_maillage:
                for x in corps:
                    x.select_set(True)
            bpy.context.view_layer.objects.active = arm
            bpy.ops.export_scene.gltf(filepath=os.path.join(o.out, f"A_{nom}.glb"), export_format="GLB", use_selection=True, export_animations=True,
                                      export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_optimize_animation_size=True)
            ecrits.append(os.path.join(o.out, f"A_{nom}.glb"))
            for piste, act in pistes:
                arm.animation_data.nla_tracks.remove(piste)
                bpy.data.actions.remove(act)
        for x in arme + (autres if o.planche or o.film else []):
            bpy.data.objects.remove(x)
        for bloc in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.actions):
            for x in [x for x in bloc if not x.users]:
                bloc.remove(x)
        if souples_:
            exporte_souple(os.path.join(RACINE, fiche["fichiers"]["glb"]), os.path.join(o.out, f"A_{nom}_arme.glb"), modele, souples_)
        print(f"GESTES {nom} : {len(liste)}", flush=True)
    if o.controle:
        with open(o.controle, "w", encoding="utf-8") as fh:
            json.dump(bilans, fh, ensure_ascii=False)
    pire.sort(reverse=True)
    print(f"TOTAL {total} gestes ; {len(pire)} avec une main à plus de 3 cm de sa prise")
    for e, nom, g in pire[:40]:
        print(f"HORS_PORTEE {e} cm {nom} {g}")
    if ecrits:                                           # docs/ANIMATIONS_GARDE_FOUS.md : un geste refusé n'est pas fini
        import controle_anim
        if not controle_anim.controle(ecrits):
            sys.exit("GARDE-FOU : des gestes sont refusés")


if __name__ == "__main__":
    main()
