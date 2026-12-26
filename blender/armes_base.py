"""Gestes à partir des animations du mannequin d'Unreal : le corps vient d'Epic, les mains sont recalées sur nos armes (pilote :
carabine à levier). Les manœuvres que le fusil d'Epic n'a pas (levier, chargement par la fenêtre) sont ajoutées par-dessus.

    blender -b --factory-startup --python-exit-code 1 -P blender/armes_base.py -- [--clips visee,tirer,recharger,marche]
        [--passe 1] [--film 10] [--fbx] [--controle]

Entrées : out/pilote_carabine/base/*.fbx (`tools/armes_base_unreal.py`). Sorties : out/pilote_carabine/passes/pN/ et unreal/.
L'os `ik_hand_gun` porte la trajectoire de l'arme : c'est là qu'il faut l'attacher dans le jeu (la main droite la quitte)."""
import argparse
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
import gestes_animer as GA  # noqa: E402

DOSSIER = os.path.join(RACINE, "out", "pilote_carabine")
ARME = "carabine_levier"
IPS = 30
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
AV, GAUCHE = Vector((0, -1, 0)), Vector((1, 0, 0))              # le mannequin regarde vers -y
C = Quaternion(Z, math.radians(-90))                            # repère du personnage (x devant, y à gauche) → monde
DOIGTS = ("thumb", "index", "middle", "ring", "pinky")


def v(devant, gauche, haut):
    return AV * devant + GAUCHE * gauche + Z * haut


def mat(p, q):
    return Matrix.LocRotScale(p, q, None)


def lisse(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def piste(cles, t):
    """cles = [(t, valeur)] ; renvoie (avant, après, poids lissé)."""
    if t <= cles[0][0]:
        return cles[0][1], cles[0][1], 0.0
    for (t0, v0), (t1, v1) in zip(cles, cles[1:]):
        if t <= t1:
            return v0, v1, lisse((t - t0) / max(t1 - t0, 1e-6))
    return cles[-1][1], cles[-1][1], 0.0


def scalaire(cles, t):
    a, b, w = piste(cles, t)
    return a + (b - a) * w


# ---------------------------------------------------------------- squelette et clips

class Manny:
    def __init__(self):
        bpy.ops.import_scene.fbx(filepath=os.path.join(DOSSIER, "base", "SKM_Manny.fbx"))
        self.arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
        self.maillages = [o for o in bpy.data.objects if o.type == "MESH"]
        bpy.context.view_layer.update()
        # l'export d'Unreal est en centimètres sous un vide à l'échelle 0,01 : on met squelette et peau en mètres
        mondes = {o: o.matrix_world.copy() for o in [self.arm, *self.maillages]}
        for o, m in mondes.items():
            o.parent = None
            o.data.transform(m)
            o.matrix_world = Matrix()
        for o in [o for o in bpy.data.objects if o.type == "EMPTY"]:
            bpy.data.objects.remove(o)
        bpy.context.view_layer.update()
        self.ordre, self.parent, self.repos, self.repos_local = [], {}, {}, {}
        a_faire = [b for b in self.arm.data.bones if b.parent is None]
        while a_faire:
            b = a_faire.pop(0)
            a_faire = list(b.children) + a_faire
            m = self.arm.matrix_world @ b.matrix_local
            self.ordre.append(b.name)
            self.parent[b.name] = b.parent.name if b.parent else None
            self.repos[b.name] = mat(m.translation, m.to_quaternion())
        for n in self.ordre:
            p = self.parent[n]
            self.repos_local[n] = self.repos[p].inverted() @ self.repos[n] if p else self.repos[n].copy()
        for pb in self.arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        self.paume = {c: self._paume(c) for c in "rl"}
        self.creux = self._creux()

    def pos(self, n):
        return self.repos[n].translation

    def _paume(self, c):
        """(creux de la main, normale de la paume, direction des doigts) dans le repère de l'os de la main."""
        poignet = self.pos(f"hand_{c}")
        jointures = sum((self.pos(f"{d}_01_{c}") for d in DOIGTS[1:]), Vector()) / 4
        f = (jointures - poignet).normalized()
        a = self.pos(f"index_01_{c}") - self.pos(f"pinky_01_{c}")
        a = (a - f * a.dot(f)).normalized()
        n = a.cross(f) if c == "r" else f.cross(a)
        inv = self.repos[f"hand_{c}"].inverted()
        centre = poignet.lerp(jointures, .78) + n * .022
        R = inv.to_quaternion()
        return inv @ centre, R @ n, R @ f

    def _creux(self):
        """Creux de l'épaule droite, depuis l'articulation : (devant, vers la gauche, haut)."""
        ep = self.pos("upperarm_r")
        dedans, haut = .078, -.006
        loin = []
        for m in self.maillages:
            arbre = BVHTree.FromPolygons([m.matrix_world @ s.co for s in m.data.vertices], [list(q.vertices) for q in m.data.polygons])
            touche = arbre.ray_cast(ep + v(.5, dedans, haut), -AV, 1.0)[0]
            if touche:
                loin.append((touche - ep).dot(AV))
        return (max(loin) if loin else .07, dedans, haut)

    def lit_clip(self, nom):
        """[{os : transformation par rapport au parent}] à 30 images par seconde, sans le déplacement de la racine."""
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(DOSSIER, "base", nom + ".fbx"), anim_offset=0)
        neufs = [o for o in bpy.data.objects if o not in avant]
        src = next(o for o in neufs if o.type == "ARMATURE")
        debut, fin = (int(round(x)) for x in src.animation_data.action.frame_range)
        images, racine0 = [], None
        for k in range(debut, fin + 1):
            bpy.context.scene.frame_set(k)
            r = src.matrix_world.translation.copy()
            if racine0 is None:
                racine0 = r
            derive = Vector((r.x - racine0.x, r.y - racine0.y, 0))
            W = {}
            for pb in src.pose.bones:
                m = src.matrix_world @ pb.matrix
                W[pb.name] = mat(m.translation - derive, m.to_quaternion())
            L = {}
            for n in self.ordre:
                p = self.parent[n]
                if n not in W:
                    L[n] = self.repos_local[n]
                else:
                    L[n] = W[p].inverted() @ W[n] if p and p in W else W[n].copy()
            # comme Unreal (« translation retargeting » du squelette) : les os gardent leurs longueurs, seul le bassin se déplace
            for n in self.ordre:
                if self.parent[n] and n != "pelvis" and not n.startswith("ik_"):
                    L[n] = mat(self.repos_local[n].translation, L[n].to_quaternion())
            images.append(L)
        for o in neufs:
            bpy.data.objects.remove(o)
        return images

    def monde(self, L, impose=None):
        W = {}
        for n in self.ordre:
            p = self.parent[n]
            W[n] = W[p] @ L[n] if p else L[n].copy()
            if impose and n in impose:
                W[n] = impose[n](W[n])
        return W

    def base(self, W):
        """Transformations de pose Blender (rotations, translations) qui donnent les matrices W."""
        q, loc = {}, {}
        for n in self.ordre:
            p = self.parent[n]
            local = W[p].inverted() @ W[n] if p else W[n]
            b = self.repos_local[n].inverted() @ local
            q[n] = b.to_quaternion()
            if b.translation.length > 1e-5:
                loc[n] = b.translation.copy()
        return q, loc


def tourne(point, q):
    """Fait tourner un os (et donc sa descendance) autour de sa tête, rotation exprimée dans le monde."""
    return lambda m: mat(m.translation, q @ m.to_quaternion())


# ---------------------------------------------------------------- la carabine

class Carabine:
    def __init__(self):
        with open(os.path.join(RACINE, "data", "armes", "referentiel.json"), encoding="utf-8") as fh:
            self.fiche = json.load(fh)["armes"][ARME]
        self.os = {o["nom"]: o for o in self.fiche["os"]}
        m = lambda d: Vector(d["m"])
        self.crosse = m(self.fiche["tenue"]["appui_epaule"])
        self.hausse = m(self.fiche["tir_et_effets"]["visee"]["hausse"])
        self.fut = m(self.fiche["tenue"]["main_gauche"])
        self.levier_pivot = m(self.os["levier"]["pivot"])
        self.boucle = Vector((.012, 0, -.058))                 # creux de la boucle du levier, où passent les doigts
        self.fenetre = Vector((.085, -.024, .006))             # fenêtre de chargement, flanc droit du boîtier
        self.cartouche = self.boite = None

    def levier(self, angle):
        """Point de la boucle quand le levier est ouvert de `angle` degrés (négatif : vers le bas et l'avant)."""
        q = Quaternion(Y, math.radians(angle))
        return self.levier_pivot + q @ (self.boucle - self.levier_pivot), q

    def angle_levier(self, image):
        for p in self.fiche["animations"]["rearmer"]["pistes"]:
            if p["os"] == "levier":
                return scalaire([(k[0], k[1]) for k in p["cles"]], image)
        return 0.0


# ---------------------------------------------------------------- les gestes

class Atelier:
    def __init__(self, rig, arme):
        self.rig, self.arme = rig, arme
        self.clips = {}
        ads = self.clip("MF_Rifle_Idle_ADS")[0]
        W = rig.monde(ads)
        # prise d'Epic : l'arme tenue droit devant, poignée au creux de la main droite
        arme0 = mat(W["hand_r"] @ rig.paume["r"][0], C)
        self.prise_d = arme0.inverted() @ W["hand_r"]
        self.rot_g = C.inverted() @ W["hand_l"].to_quaternion()

    def clip(self, nom):
        if nom not in self.clips:
            self.clips[nom] = self.rig.lit_clip(nom)
        return self.clips[nom]

    # ---- épauler ----
    def epaule(self, L):
        """À partir d'une image de visée : épaule droite montée, cou penché et tête inclinée pour que l'œil tombe sur la ligne de
        visée d'une crosse calée au creux de l'épaule. Renvoie (rotations imposées aux os, pose de l'arme)."""
        rig, a = self.rig, self.arme
        clav = Quaternion(AV, math.radians(-5)) @ Quaternion(Z, math.radians(-8))
        repos_tete = rig.repos["head"].to_quaternion()
        oeil_local = rig.repos["head"].inverted() @ (rig.pos("head") + v(.092, -.032, .068))

        def essai(penche, incline):
            q = Quaternion(GAUCHE, math.radians(penche)) @ Quaternion(AV, math.radians(incline))
            impose = {"clavicle_r": tourne(None, clav), "neck_01": tourne(None, Quaternion().slerp(q, .6)),
                      "head": tourne(None, Quaternion().slerp(q, .35))}
            W = rig.monde(L, impose)
            ep = W["upperarm_r"].translation
            devant, dedans, haut = rig.creux
            creux = ep + v(devant + .006, dedans, haut)
            origine = creux - C @ a.crosse
            oeil = W["head"] @ oeil_local
            vise = origine + C @ Vector((0, 0, a.hausse.z + .006))
            return impose, origine, Vector(((oeil - vise).dot(GAUCHE), oeil.z - vise.z, 0))

        p, r = 10.0, 8.0
        for _ in range(12):
            f = essai(p, r)[2]
            dp, dr = essai(p + 1, r)[2] - f, essai(p, r + 1)[2] - f
            det = dp.x * dr.y - dr.x * dp.y
            if abs(det) < 1e-9:
                break
            p = min(max(p - (f.x * dr.y - dr.x * f.y) / det, -35.0), 35.0)
            r = min(max(r - (dp.x * f.y - f.x * dp.y) / det, -22.0), 22.0)
        impose, origine, ecart = essai(p, r)
        del repos_tete
        return impose, mat(origine, C), ecart

    # ---- bras ----
    def bras(self, W, c, poignet, q_main, coude_vers=None):
        """Deux os : amène la main `c` au point voulu avec l'orientation voulue ; le coude garde le côté qu'il avait chez Epic."""
        rig = self.rig
        bras, avant, main = f"upperarm_{c}", f"lowerarm_{c}", f"hand_{c}"
        S, E, H = (W[n].translation.copy() for n in (bras, avant, main))
        L1, L2 = (E - S).length, (H - E).length
        axe = poignet - S
        dist = min(max(axe.length, abs(L1 - L2) + .02), L1 + L2 - .003)
        u = axe.normalized()
        u0 = (H - S).normalized()
        pole0 = (E - S) - u0 * (E - S).dot(u0)
        pole = u0.rotation_difference(u) @ pole0
        if coude_vers is not None:
            pole = pole.normalized().lerp(coude_vers[0].normalized(), coude_vers[1])
        pole = (pole - u * pole.dot(u)).normalized()
        x = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
        h = math.sqrt(max(0.0, L1 * L1 - x * x))
        coude, fin = S + u * x + pole * h, S + u * dist
        plan0, plan1 = pole0, pole
        q1 = GA.vers(E - S, plan0, coude - S, plan1) @ W[bras].to_quaternion()
        nouveau = {bras: mat(S, q1)}

        def descend(racine, sauf):
            """Recompose la descendance d'un os déplacé en gardant ses transformations locales."""
            for n in rig.ordre:
                p = rig.parent[n]
                if p in nouveau and n not in sauf and p is not None and (p == racine or n not in nouveau):
                    if n not in nouveau:
                        nouveau[n] = nouveau[p] @ (W[p].inverted() @ W[n])
        descend(bras, {avant})
        av = nouveau[bras] @ (W[bras].inverted() @ W[avant])
        dir_av = (av @ (W[avant].inverted() @ W[main])).translation - av.translation
        q2 = dir_av.rotation_difference(fin - coude) @ av.to_quaternion()
        # torsion : l'avant-bras prend la moitié de ce que la main tourne autour de lui
        naturelle = q2 @ (W[avant].to_quaternion().inverted() @ W[main].to_quaternion())
        ecart = q_main @ naturelle.inverted()
        a_ = (fin - coude).normalized()
        projete = a_ * Vector((ecart.x, ecart.y, ecart.z)).dot(a_)
        torsion = Quaternion((ecart.w, projete.x, projete.y, projete.z))
        if torsion.magnitude > 1e-6:
            torsion.normalize()
            if torsion.w < 0:
                torsion.negate()
            q2 = Quaternion().slerp(torsion, .5) @ q2
        nouveau[avant] = mat(coude, q2)
        descend(avant, {main})
        nouveau[main] = mat(fin, q_main)
        descend(main, set())
        W.update(nouveau)
        return (fin - poignet).length

    def doigts(self, W, c, formes):
        """Plie les doigts à partir de la main ouverte : {doigt : (angles des trois phalanges)} ; les autres gardent la pose d'Epic."""
        rig = self.rig
        _, n_l, f_l = rig.paume[c]
        for doigt, angles, poids in formes:
            if poids <= 0:
                continue
            os_ = [f"{doigt}_0{i}_{c}" for i in (1, 2, 3)]
            d1 = (rig.pos(os_[1]) - rig.pos(os_[0])).normalized()
            q_main_repos = rig.repos[f"hand_{c}"].to_quaternion()
            n_w, f_w = q_main_repos @ n_l, q_main_repos @ f_l
            vers_ou = (n_w - (rig.pos(f"index_01_{c}") - rig.pos(f"pinky_01_{c}")).normalized() * .9).normalized() if doigt == "thumb" else n_w
            axe = d1.cross(vers_ou).normalized()
            cumul = 0.0
            for os_nom, angle in zip(os_, angles):
                cumul += angle
                p = rig.parent[os_nom]
                voulu = Quaternion(axe, math.radians(cumul)) @ rig.repos[os_nom].to_quaternion()   # dans le repère de la main au repos
                main_w = W[f"hand_{c}"].to_quaternion()
                q = main_w @ q_main_repos.inverted() @ voulu
                actuel = W[p] @ (W[p].inverted() @ W[os_nom])
                place = (W[p] @ rig.repos_local[os_nom]).translation
                nouveau = mat(place, actuel.to_quaternion().slerp(q, poids))
                delta = nouveau @ W[os_nom].inverted()
                # la phalange entraîne les suivantes
                pile = [os_nom]
                while pile:
                    courant = pile.pop()
                    W[courant] = delta @ W[courant]
                    pile += [e for e in rig.ordre if rig.parent[e] == courant]
            del f_w

    # ---- composition d'une image ----
    def image(self, L, impose, arme, droite, gauche, poignee=True):
        """droite / gauche : None (main d'Epic) ou (creux visé, orientation, coude)."""
        rig = self.rig
        W = rig.monde(L, impose)
        erreurs = {}
        for c, cible in (("r", droite), ("l", gauche)):
            if cible is None:
                continue
            creux, q, coude = cible
            poignet = creux - q @ rig.paume[c][0]
            if c == "l" and arme is not None:
                S = W["upperarm_l"].translation
                portee = (W["lowerarm_l"].translation - S).length + (W["hand_l"].translation - W["lowerarm_l"].translation).length - .012
                axe, recul = arme.to_quaternion() @ X, 0.0
                while (poignet - axe * recul - S).length > portee and recul < .10:
                    recul += .005
                poignet = poignet - axe * recul
            erreurs[c] = self.bras(W, c, poignet, q, coude)
        for n, m in (("ik_hand_gun", arme), ("ik_hand_r", W["hand_r"]), ("ik_hand_l", W["hand_l"])):
            if n in W:
                W[n] = m.copy()
        self.forme_fut(W)
        if droite is not None and poignee:
            self.forme_poignee(W)
        return W, erreurs

    def main_sur(self, c, centre, doigts, paume):
        """Orientation d'une main posée sur l'arme : (creux de la main, rotation monde de la main), le tout donné dans le repère de
        l'arme (x canon, y gauche, z haut)."""
        _, n_l, f_l = self.rig.paume[c]
        return centre, GA.vers(f_l, n_l, Vector(doigts).normalized(), Vector(paume).normalized())

    def a_la_poignee(self, arme, angle=0.0, coude=.0):
        """Main droite au poignet de crosse (droit), doigts dans la boucle ; `angle` : levier ouvert, la main part avec lui."""
        centre, q = self.main_sur("r", Vector((-.020, -.021, -.022)), (.78, .10, -.62), (.05, 1.0, .12))
        a = self.arme
        ql = Quaternion(Y, math.radians(angle))
        centre = a.levier_pivot + ql @ (centre - a.levier_pivot)
        q = Quaternion(Y, math.radians(angle * .72)) @ q
        return arme @ centre, arme.to_quaternion() @ q, (v(-.30, -.50, -.82), coude) if coude else None

    def au_fut(self, arme, coude=.55):
        """Main gauche en berceau sous le fût, paume vers le haut, doigts remontant sur le flanc droit."""
        centre, q = self.main_sur("l", self.arme.fut + Vector((0, .008, -.030)), (.50, -.86, .06), (-.05, -.12, 1.0))
        return arme @ centre, arme.to_quaternion() @ q, (v(.05, .25, -1.0), coude)

    def forme_poignee(self, W, poids=1.0, index=True):
        d = [("middle", (52, 66, 42), poids), ("ring", (58, 70, 42), poids), ("pinky", (64, 72, 42), poids), ("thumb", (10, 22, 26), poids)]
        d.append(("index", (18, 32, 28), poids) if index else ("index", (40, 58, 40), poids))
        self.doigts(W, "r", d)

    def forme_fut(self, W):
        self.doigts(W, "l", [("index", (20, 30, 22), 1), ("middle", (22, 34, 24), 1), ("ring", (24, 36, 26), 1), ("pinky", (26, 38, 28), 1),
                             ("thumb", (14, 20, 22), 1)])

    # ---- visée ----
    def visee(self):
        """La posture du début du tir (le passage visée → tir est sans saut), animée par la respiration de l'attente en joue d'Epic."""
        tir = self.clip("MM_Rifle_Fire")[0]
        idle = self.clip("MF_Rifle_Idle_ADS")
        impose, pose0, _ = self.epaule(tir)
        ancre = self.rig.monde(tir, impose)["spine_05"].inverted() @ pose0
        n = len(idle)
        for k, L0 in enumerate(idle):
            L = {}
            for os_, m in tir.items():
                d = idle[0][os_].inverted() @ L0[os_]
                L[os_] = m @ d
            arme = self.rig.monde(L, impose)["spine_05"] @ ancre
            # le canon décrit un petit huit : deux respirations et un tremblement, l'arme n'est jamais immobile
            u = k / (n - 1)
            haut = .32 * math.sin(4 * math.pi * u) + .07 * math.sin(26 * math.pi * u)
            cote = .26 * math.sin(2 * math.pi * u) + .05 * math.sin(34 * math.pi * u)
            q = Quaternion(GAUCHE, math.radians(-haut)) @ Quaternion(Z, math.radians(cote)) @ arme.to_quaternion()
            pivot = arme @ self.arme.crosse
            arme = mat(pivot - q @ self.arme.crosse, q)
            W, e = self.image(L, impose, arme, self.a_la_poignee(arme, coude=.7), self.au_fut(arme))
            yield {"W": W, "arme": arme, "erreurs": e, "levier": 0.0, "epaulee": True}

    # ---- tirer puis réarmer au levier ----
    def tirer(self):
        src = self.clip("MM_Rifle_Fire")
        impose, pose0, _ = self.epaule(src[0])
        brut = lambda W: W["hand_r"] @ self.prise_d.inverted()
        D = brut(self.rig.monde(src[0])).inverted() @ pose0
        depart = 15                                      # le levier s'ouvre une fois le recul encaissé
        duree = depart + 25 + 10
        for k in range(duree):
            L = src[min(k, len(src) - 1)]
            arme = brut(self.rig.monde(L, impose)) @ D
            # le recul d'Epic est discret : une carabine de chasse cabre davantage et pousse l'épaule
            choc = scalaire([(0, 0), (2, 0), (4, 1), (8, .45), (13, -.08), (18, 0), (99, 0)], k)
            q = Quaternion(GAUCHE, math.radians(-7.0 * choc)) @ arme.to_quaternion()
            pos = arme.translation - AV * .038 * choc + Z * .012 * choc
            # pendant le levier : la carabine bascule et roule un peu, portée par la main gauche
            m = scalaire([(0, 0), (depart - 3, 0), (depart + 9, 1), (depart + 13, .9), (depart + 24, 0), (99, 0)], k)
            q = Quaternion(GAUCHE, math.radians(5.0 * m)) @ Quaternion(AV, math.radians(12 * m)) @ q
            arme = mat(pos - Z * .026 * m + AV * .010 * m, q)
            image_levier = k - depart
            angle = self.arme.angle_levier(image_levier) if 0 <= image_levier <= 25 else 0.0
            L = dict(L)
            # le buste encaisse et le coude suit le levier
            secousse = Quaternion(X, math.radians(-3.2 * choc))
            W_ = self.rig.monde(L, impose)
            parent = W_["spine_02"].to_quaternion()                  # la secousse est dite dans le monde
            L["spine_03"] = mat(L["spine_03"].translation, parent.inverted() @ secousse @ parent @ L["spine_03"].to_quaternion())
            arme = mat(arme.translation - AV * .012 * choc, arme.to_quaternion())
            W, e = self.image(L, impose, arme, self.a_la_poignee(arme, angle, coude=.7), self.au_fut(arme))
            yield {"W": W, "arme": arme, "erreurs": e, "levier": angle, "image_levier": image_levier, "epaulee": True}

    # ---- chargement par la fenêtre, cartouche après cartouche ----
    def recharger(self):
        src = self.clip("MM_Rifle_Reload")
        impose, epaulee, _ = self.epaule(self.clip("MF_Rifle_Idle_ADS")[0])
        del impose
        brut = lambda W: W["hand_r"] @ self.prise_d.inverted()
        cartouches = 3
        debut, cycle = 24, 29
        duree = debut + cartouches * cycle + 30
        # le buste et la tête d'Epic, étirés : il se penche sur l'arme, y reste le temps de charger, puis se redresse
        temps = [(0, 0), (debut, 20), (debut + cycle, 27), (debut + 2 * cycle, 32), (debut + 3 * cycle, 40), (duree - 1, len(src) - 1)]
        W0 = self.rig.monde(src[0])
        arme0 = brut(W0)
        for k in range(duree):
            f = min(max(scalaire(temps, k), 0), len(src) - 1)
            i, w = int(f), f - int(f)
            j = min(i + 1, len(src) - 1)
            L = {n: mat(src[i][n].translation.lerp(src[j][n].translation, w), src[i][n].to_quaternion().slerp(src[j][n].to_quaternion(), w))
                 for n in src[i]}
            charge = scalaire([(0, 0), (4, 0), (debut - 2, 1), (duree - 22, 1), (duree - 4, 0), (999, 0)], k)
            W = self.rig.monde(L)
            torse = W["spine_05"]
            # l'arme descend à hauteur de poitrine, canon relevé vers la gauche, fenêtre tournée vers le haut
            centre = torse.translation + v(.27, -.13, -.085)
            q_bas = Quaternion(Z, math.radians(24)) @ C @ Quaternion(Y, math.radians(-14)) @ Quaternion(X, math.radians(-58))
            arme = mat(arme0.translation.lerp(centre, charge), arme0.to_quaternion().slerp(q_bas, charge))
            pg, qg, _ = self.a_la_poignee(arme)
            qa = arme.to_quaternion()
            fenetre = arme @ self.arme.fenetre
            dehors = qa @ Vector((0, -1, 0))
            ceinture = W["pelvis"].translation + v(.13, -.20, .10)
            q_pince = self.main_sur("r", Vector(), qa @ Vector((.42, .80, -.20)), qa @ Vector((.10, -.25, -1.0)))[1]
            q_poche = Quaternion(AV, math.radians(18)) @ Quaternion(GAUCHE, math.radians(42)) @ W0["hand_r"].to_quaternion()
            n = (k - debut) / cycle
            u = n - math.floor(n)
            hors = scalaire([(0, 0), (8, 0), (debut - 1, 1), (debut + cartouches * cycle - 8, 1), (debut + cartouches * cycle, 0), (999, 0)], k)
            prend = pince = 0.0
            pos, q = pg, qg
            if k < debut:
                u_ = lisse((k - 8) / (debut - 1 - 8))
                pos, q = pg.lerp(ceinture, u_) + dehors * .07 * math.sin(math.pi * u_), qg.slerp(q_poche, u_)
                pince = lisse((k - 16) / 7)
            elif k < debut + cartouches * cycle:
                approche = fenetre + dehors * .055 + (qa @ Vector((-.060, 0, .030)))
                pousse = fenetre + dehors * .022 + (qa @ Vector((-.008, 0, .004)))
                chemin = [(0, ceinture), (.36, approche), (.46, approche), (.60, pousse), (.68, pousse), (1.0, ceinture if n < cartouches - 1 else pg)]
                rots = [(0, q_poche), (.34, q_pince), (.70, q_pince), (1.0, q_poche if n < cartouches - 1 else qg)]
                a_, b_, w_ = piste(chemin, u)
                pos = a_.lerp(b_, w_) + dehors * .05 * math.sin(math.pi * min(u / .36, 1.0))
                a_, b_, w_ = piste(rots, u)
                q = a_.slerp(b_, w_)
                pince = 1.0 if n < cartouches - 1 or u < .7 else 1.0 - lisse((u - .7) / .3)
                prend = 1.0 if u < .62 else 0.0
            else:
                pince = 0.0
            droite = (pos, q, (v(-.55, -.75, -.25), .7 * hors))
            Wf, e = self.image(L, None, arme, droite, self.au_fut(arme, coude=.55 + .25 * charge), poignee=False)
            if hors < 1:
                self.forme_poignee(Wf, poids=1.0 - hors)
            if pince > 0:
                self.doigts(Wf, "r", [("thumb", (10, 22, 18), pince), ("index", (28, 42, 30), pince), ("middle", (45, 60, 35), pince),
                                      ("ring", (55, 70, 40), pince), ("pinky", (60, 75, 45), pince)])
            yield {"W": Wf, "arme": arme, "erreurs": e, "levier": 0.0, "cartouche": prend, "epaulee": False, "insertion": k >= debut and k < debut + cartouches * cycle and abs(((k - debut) % cycle) - round(.62 * cycle)) == 0}

    # ---- marche, l'arme basse ----
    def marche(self):
        src = self.clip("MF_Unarmed_Walk_Fwd")
        for k, L in enumerate(src):
            W = self.rig.monde(L, {"spine_02": tourne(None, Quaternion(GAUCHE, math.radians(-4))),
                                   "neck_01": tourne(None, Quaternion(GAUCHE, math.radians(-6))),
                                   "head": tourne(None, Quaternion(GAUCHE, math.radians(-6)))})
            torse = W["spine_05"].translation
            poitrine = W["spine_05"] @ self.rig.repos["spine_05"].inverted()
            # la carabine suit le buste, avec un léger balancement à chaque pas
            u = k / (len(src) - 1)
            pas = math.sin(4 * math.pi * u)
            tour = (poitrine.to_quaternion() @ v(1, 0, 0))
            lacet_buste = math.atan2(tour.dot(GAUCHE), tour.dot(AV))
            q = Quaternion(Z, lacet_buste * .5 + math.radians(27 + 2.0 * math.sin(2 * math.pi * u))) @ C \
                @ Quaternion(Y, math.radians(17 + 1.6 * pas)) @ Quaternion(X, math.radians(-14))
            arme = mat(torse + v(.200, -.098, -.248 + .006 * pas), q)
            releve = {"spine_02": tourne(None, Quaternion(GAUCHE, math.radians(-4))),
                      "neck_01": tourne(None, Quaternion(GAUCHE, math.radians(-6))), "head": tourne(None, Quaternion(GAUCHE, math.radians(-6)))}
            droite = self.a_la_poignee(arme)[:2] + ((v(-.35, -1.0, -.15), .85),)            # coude écarté : l'avant-bras passe hors de la crosse
            W, e = self.image(L, releve, arme, droite, self.au_fut(arme, coude=.3))
            yield {"W": W, "arme": arme, "erreurs": e, "levier": 0.0, "epaulee": False}


CLIPS = ("visee", "tirer", "recharger", "marche")


# ---------------------------------------------------------------- contrôle

def mesures(atelier, suite):
    rig, a = atelier.rig, atelier.arme
    oeil_local = rig.repos["head"].inverted() @ (rig.pos("head") + v(.092, -.032, .068))
    r = {"main_d_cm": 0.0, "main_g_cm": 0.0, "saut_cm": 0.0, "traverse_cm": 0.0, "tete_cm": 0.0, "oeil_visee_cm": 0.0}
    prec = None
    for k, im in enumerate(suite):
        W, arme = im["W"], im["arme"]
        for c, cle in (("r", "main_d_cm"), ("l", "main_g_cm")):
            r[cle] = max(r[cle], round(im["erreurs"].get(c, 0) * 100, 1))
        pts = [W[n].translation for n in ("hand_r", "hand_l")] + [arme.translation]
        if prec:
            sauts = [(p - q).length for p, q in zip(pts, prec)]
            if round(max(sauts) * 100, 1) > r["saut_cm"]:
                r["saut_cm"] = round(max(sauts) * 100, 1)
                r["saut_de"] = f'{("main_d", "main_g", "arme")[sauts.index(max(sauts))]} image {k}'
        prec = [p.copy() for p in pts]
        # l'arme dans le buste : points de la crosse au canon contre une capsule du tronc
        bas, haut = W["pelvis"].translation, W["spine_05"].translation
        for i in range(21):
            p = arme @ Vector((a.crosse.x + .03 + i * .045, 0, 0))
            r["traverse_cm"] = max(r["traverse_cm"], round(GA.dans_capsule(p, bas, haut, .10) * 100, 1))
        tete = W["head"] @ (rig.repos["head"].inverted() @ (rig.pos("head") + v(.015, 0, .075)))
        for i in range(30):
            p = arme @ Vector((a.crosse.x + i * .02, 0, -.02 if i < 10 else .02))
            r["tete_cm"] = max(r["tete_cm"], round(max(0.0, .082 - (p - tete).length) * 100, 1))
        if im["epaulee"]:
            oeil = W["head"] @ oeil_local
            ligne = arme @ Vector((oeil.x * 0, 0, a.hausse.z + .006))
            axe = arme.to_quaternion() @ X
            d = oeil - ligne
            r["oeil_visee_cm"] = max(r["oeil_visee_cm"], round((d - axe * d.dot(axe)).length * 100, 1))
    return r


# ---------------------------------------------------------------- images

VUES = {"trois_quarts": (v(2.2, -2.2, .7), 2.0, None), "profil": (v(0, -3, .25), 2.0, None),
        "gauche": (v(1.8, 2.4, .7), 2.0, None), "gros_plan": (v(.9, -1.6, .7), .85, "arme"),
        "mains": (v(.15, -1.0, .12), .52, "arme"), "dessous": (v(.3, .9, -.45), .60, "arme"), "devant": (v(2.0, -.35, .25), .95, "tete")}


def cadre(cam, vue, W, arme):
    direction, echelle, sur = VUES[vue]
    centre = arme @ Vector((.08, 0, -.01)) if sur == "arme" else W["head"].translation + v(.05, 0, -.08) if sur == "tete" else v(.2, 0, .95)
    cam.data.ortho_scale = echelle
    cam.location = centre + direction
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()


def cartouche():
    bpy.ops.mesh.primitive_cylinder_add(radius=.0058, depth=.064, vertices=12)
    o = bpy.context.object
    o.color = (.75, .55, .18, 1)
    return o


def main():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", default=",".join(CLIPS))
    ap.add_argument("--passe", type=int, default=1)
    ap.add_argument("--film", type=int, default=0, help="nombre d'images par geste et par vue")
    ap.add_argument("--vues", default="trois_quarts,profil,gauche,gros_plan")
    ap.add_argument("--video", action="store_true", help="toutes les images, pour un film à regarder (trois-quarts et gros plan)")
    ap.add_argument("--fbx", action="store_true")
    ap.add_argument("--controle", action="store_true")
    o = ap.parse_args(a)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = Manny()
    arme = Carabine()
    atelier = Atelier(rig, arme)
    noms = o.clips.split(",")
    suites = {n: list(getattr(atelier, n)()) for n in noms}
    sortie = os.path.join(DOSSIER, "passes", f"p{o.passe}")
    os.makedirs(sortie, exist_ok=True)

    if o.controle:
        bilan = {n: mesures(atelier, s) for n, s in suites.items()}
        for n, b in bilan.items():
            print("MESURE", n, len(suites[n]), "images", json.dumps(b))
        with open(os.path.join(sortie, "mesures.json"), "w", encoding="utf-8") as fh:
            json.dump(bilan, fh, indent=1)

    if o.film or o.video:
        cam = GA.studio()
        bpy.context.scene.render.resolution_x = bpy.context.scene.render.resolution_y = 420
        for m in rig.maillages:
            m.color = (.62, .58, .52, 1)
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(RACINE, arme.fiche["fichiers"]["glb"]))
        objets = [x for x in bpy.data.objects if x not in avant]
        for x in objets:
            x.animation_data_clear()
            x.color = (.13, .10, .08, 1)
        racine = next((x for x in objets if x.type == "ARMATURE" and x.parent is None), objets[0])
        balle = cartouche()
        for nom, suite in suites.items():
            vues = ("trois_quarts", "gros_plan") if o.video else o.vues.split(",")
            indices = range(len(suite)) if o.video else [round(i * (len(suite) - 1) / (o.film - 1)) for i in range(o.film)]
            for vue in vues:
                for rang, k in enumerate(indices):
                    im = suite[k]
                    W = im["W"]
                    q, loc = rig.base(W)
                    GA.applique(rig, q, loc)
                    clip = {"animation_objet": None}
                    if im.get("image_levier", -1) >= 0 and im.get("image_levier", 99) <= 25:
                        clip = {"animation_objet": {"nom": "rearmer", "depart_s": 0}}
                    elif nom == "tirer" and k < 7:
                        clip = {"animation_objet": {"nom": "tir", "depart_s": 0}}
                    t = im.get("image_levier", k) / IPS
                    GA.anime_arme(objets, arme.fiche, clip, t)
                    racine.matrix_world = im["arme"]
                    balle.hide_render = not im.get("cartouche")
                    if im.get("cartouche"):
                        pointe = im["arme"].to_quaternion() @ X
                        pince = (W["thumb_03_r"].translation + W["index_03_r"].translation) / 2
                        balle.matrix_world = mat(pince + pointe * .012, pointe.to_track_quat("Z", "Y"))
                    cadre(cam, vue, W, im["arme"])
                    dossier = "video" if o.video else "film"
                    bpy.context.scene.render.filepath = os.path.join(sortie, dossier, f"{nom}__{vue}__{rang:03d}.png")
                    bpy.ops.render.render(write_still=True)

    if o.fbx:
        arm = rig.arm
        for x in [x for x in bpy.data.objects if x != arm and x not in rig.maillages]:
            bpy.data.objects.remove(x)
        arm.name = "root"
        dossier = os.path.join(DOSSIER, "unreal")
        scene = bpy.context.scene
        # SK_Mannequin est en centimètres, os « root » à l'échelle 1 : sans cela Unreal garde l'échelle 100 à la racine et le personnage est géant
        scene.unit_settings.system, scene.unit_settings.scale_length = "METRIC", .01
        arm.data.transform(Matrix.Scale(100, 4))
        for nom, suite in suites.items():
            images = [(q, {n: l * 100 for n, l in loc.items()}) for q, loc in (rig.base(im["W"]) for im in suite)]
            act, slot = GA.action(f"A_{ARME}_{nom}", rig, images)
            arm.animation_data_create()
            arm.animation_data.action, arm.animation_data.action_slot = act, slot
            scene.render.fps, scene.frame_start, scene.frame_end = IPS, 0, len(images) - 1
            scene.name = f"A_{ARME}_{nom}"
            GA.fbx(os.path.join(dossier, f"A_{ARME}_{nom}.fbx"), [arm], True)
            arm.animation_data.action = None
            evenements, animations_arme = [], []
            if nom == "tirer":
                debut_levier = next(k for k, im in enumerate(suite) if im.get("image_levier") == 0)
                animations_arme = [{"nom": "tir", "image": 2}, {"nom": "rearmer", "image": debut_levier}]
                evenements = [{"image": 3, "nom": "coup", "son": "tir_carabine"}] + [
                    {"image": debut_levier + e_["image"], "nom": e_["nom"], "son": e_.get("son")}
                    for e_ in arme.fiche["animations"]["rearmer"]["evenements"] if e_["nom"] != "pret"]
            if nom == "recharger":
                evenements = [{"image": k, "nom": "cartouche_inseree"} for k, im in enumerate(suite) if im.get("insertion")]
            with open(os.path.join(dossier, f"A_{ARME}_{nom}.json"), "w", encoding="utf-8") as fh:
                json.dump({"images": len(images), "ips": IPS, "arme_sur_os": "ik_hand_gun", "evenements": evenements,
                           "animations_arme": animations_arme, "mains": [[list(im["W"][n].translation) for n in ("hand_r", "hand_l", "ik_hand_gun")] for im in suite[::10]]}, fh)
        print("FBX", dossier)


if __name__ == "__main__":
    main()
