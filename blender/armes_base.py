"""Gestes à partir des animations du mannequin d'Unreal : le corps vient d'Epic, les mains sont recalées sur nos armes (pilote :
carabine à levier). Les manœuvres que le fusil d'Epic n'a pas (levier, chargement par la fenêtre) sont ajoutées par-dessus.

    blender -b --factory-startup --python-exit-code 1 -P blender/armes_base.py -- [--clips visee,tirer,recharger,marche]
        [--passe 1] [--film 10] [--fbx] [--controle] [--perso camille]

Entrées : out/pilote_carabine/base/*.fbx (`tools/armes_base_unreal.py`). Sorties : out/pilote_carabine/passes/pN/ et unreal/.
L'os `ik_hand_gun` porte la trajectoire de l'arme : c'est là qu'il faut l'attacher dans le jeu (la main droite la quitte).

`--perso camille` : les mains sont posées sur son squelette (animations de base retargetées, `tools/armes_camille_unreal.py`). Elle n'a pas
d'os `ik_hand_gun` : l'arme s'attache à sa main gauche, qui ne la lâche jamais (décalage constant écrit dans le .json)."""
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
import poignets as PO  # noqa: E402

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


# ---------------------------------------------------------------- les personnages

# oeil : depuis l'os de la tête (devant, gauche, haut) ; creux : de l'articulation de l'épaule vers le creux (dedans, haut) ;
# taille : réduit les places de l'arme données près du corps ; fut : la main gauche recule sur le fût quand le bras est plus court
# peau : mesurer aussi l'arme qui entre dans le corps et le visage (seulement pour un personnage à la forme précise)
PERSOS = {"manny": {"base": "base", "corps": "SKM_Manny.fbx", "oeil": (.092, -.032, .068), "creux": (.078, -.006),
                    "taille": 1.0, "fut": 1.0, "tete": .082, "buste": .10, "sortie": "", "coude_d": (-.30, -.50, -.82),
                    "hausse_epaule": 5, "regard": None, "plaque": (0,)},
          "camille": {"base": "base_camille", "corps": "corps.fbx", "oeil": (.0813, -.030, .0595), "creux": (.052, -.035),
                      "taille": .87, "fut": .65, "tete": .076, "buste": .085, "sortie": "camille",
                      # coude droit plus écarté (poitrine) ; l'arme portée par la main gauche, qui ne glisse donc jamais dessus
                      "coude_d": (-.26, -.66, -.70), "porte_gauche": True, "visage": "visage.fbx",
                      "hausse_epaule": 6, "epaule_g": 9, "regard": 12,      # épaules ménagées : à 15° la clavicule montait à 41° et l'œil ratait la mire
                       "plaque": (-.05, -.025, 0, .025),
                      # l'arme un peu écartée (devant, gauche, haut) : sinon la crosse entre dans la hanche et les côtes
                      "ecart_marche": (.11, -.13, .012), "coude_marche": (-.45, -.80, -.45), "ecart_charge": (.02, -.02, -.04),
                      # poignets (degrés au plus entre avant-bras et métacarpe) : à 80-100° la main faisait la griffe
                      "poignet_d": 65, "poignet_charge": 45, "poignet_fut": 55, "doigts_fut": (.75, -.66, .06),
                      # main gauche tournée sur le côté du fût : à plat dessous, la supination dépassait 80° et la main glissait
                      "roule_fut": 32,
                      # la pince qui pousse la cartouche, doigts souples (pouce, index, majeur, annulaire, auriculaire)
                      "pince": ((6, 14, 10), (18, 28, 20), (26, 36, 24), (32, 42, 28), (38, 46, 30)),
                      # marche (voir `allure`) : vitesse de marche du jeu (m/s) et images d'un tour de deux foulées (120 pas par minute) ;
                      # levee / tangage : part gardée de la levée du pied et de son inclinaison ; garde : hauteur (m) sous le pied en plein vol ; hanches : part gardée du lacet du bassin ;
                      # epaules : contre-rotation du buste (part du lacet du bassin) ; ecart_pieds : distance (m) du milieu à chaque cheville, au moins ;
                      # genou : la jambe d'appui s'allonge d'autant (m) ; roulis, souffle (tangage au rythme des pas), dos, cou, tete en degrés
                      "allure": {"vitesse": 1.40, "images": 60, "levee": .55, "garde": .03, "tangage": .6, "genou": .028, "hanches": .7,
                                 "ecart_pieds": .065, "epaules": .9, "roulis": 3.0, "souffle": 2.2, "dos": -4.0, "cou": -11.0, "tete": -8.0}}}

# ---------------------------------------------------------------- squelette et clips

class Manny:
    """Squelette d'un personnage aux noms d'os du mannequin (Manny, ou un MetaHuman)."""

    def __init__(self, fiche):
        self.fiche = fiche
        bpy.ops.import_scene.fbx(filepath=os.path.join(DOSSIER, fiche["base"], fiche["corps"]))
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
        self.visage = self._visage()
        self.paume = {c: self._paume(c) for c in "rl"}
        self.creux = self._creux()

    def _visage(self):
        """Le visage d'un MetaHuman est un maillage à part, avec la peau du cou et du décolleté ; il suit les mêmes os que le corps."""
        if not self.fiche.get("visage"):
            return []
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(DOSSIER, self.fiche["base"], self.fiche["visage"]))
        neufs = [x for x in bpy.data.objects if x not in avant]
        bpy.context.view_layer.update()
        peaux = [x for x in neufs if x.type == "MESH"]
        mondes = {x: x.matrix_world.copy() for x in peaux}
        os_visage = next(x for x in neufs if x.type == "ARMATURE").data.bones
        connus = set(self.arm.data.bones.keys())

        def porteur(nom):
            """L'os du corps qui porte un os propre au visage : son premier parent que le corps connaît."""
            b = os_visage.get(nom)
            while b is not None and b.name not in connus:
                b = b.parent
            return b.name if b is not None else "head"

        for x, m in mondes.items():
            x.parent = None
            x.modifiers.clear()
            x.data.transform(m)
            x.matrix_world = Matrix()
            x.color = (.72, .55, .46, 1)
            noms = {g.index: g.name for g in x.vertex_groups}
            poids = [{} for _ in x.data.vertices]
            for s_ in x.data.vertices:
                for g in s_.groups:
                    n = porteur(noms[g.group])
                    poids[s_.index][n] = poids[s_.index].get(n, 0.0) + g.weight
            x.vertex_groups.clear()
            for i, d in enumerate(poids):
                for n, w in d.items():
                    (x.vertex_groups.get(n) or x.vertex_groups.new(name=n)).add([i], w, "REPLACE")
            x.modifiers.new("corps", "ARMATURE").object = self.arm
        for x in [x for x in neufs if x not in peaux]:
            bpy.data.objects.remove(x)
        bpy.context.view_layer.update()
        return peaux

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
        dedans, haut = self.fiche["creux"]
        loin = []
        for m in self.maillages + self.visage:
            arbre = BVHTree.FromPolygons([m.matrix_world @ s.co for s in m.data.vertices], [list(q.vertices) for q in m.data.polygons])
            for dz in self.fiche["plaque"]:                   # toute la plaque de couche, pas seulement son milieu
                touche = arbre.ray_cast(ep + v(.5, dedans, haut + dz), -AV, 1.0)[0]
                if touche and (touche - ep).dot(AV) > 0:
                    loin.append((touche - ep).dot(AV) - (.008 if dz else 0))
        return (max(loin) if loin else .07, dedans, haut)

    def lit_clip(self, nom):
        """[{os : transformation par rapport au parent}] à 30 images par seconde, sans le déplacement de la racine."""
        avant = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(DOSSIER, self.fiche["base"], nom + ".fbx"), anim_offset=0)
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
    def __init__(self, avancee=1.0):
        with open(os.path.join(RACINE, "data", "armes", "referentiel.json"), encoding="utf-8") as fh:
            self.fiche = json.load(fh)["armes"][ARME]
        self.os = {o["nom"]: o for o in self.fiche["os"]}
        m = lambda d: Vector(d["m"])
        self.crosse = m(self.fiche["tenue"]["appui_epaule"])
        self.hausse = m(self.fiche["tir_et_effets"]["visee"]["hausse"])
        self.fut = m(self.fiche["tenue"]["main_gauche"])
        self.fut.x *= avancee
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


def metal_de_l_arme(fiche):
    """La surface de l'arme au repos, dans son repère (x canon, y gauche, z haut)."""
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(RACINE, fiche["fichiers"]["glb"]))
    neufs = [x for x in bpy.data.objects if x not in avant]
    for x in neufs:
        x.animation_data_clear()
    bpy.context.view_layer.update()
    racine = next((x for x in neufs if x.type == "ARMATURE" and x.parent is None), neufs[0])
    inv = racine.matrix_world.inverted()
    sommets, faces = [], []
    for x in neufs:
        if x.type == "MESH":
            e = x.evaluated_get(bpy.context.evaluated_depsgraph_get())
            n0 = len(sommets)
            sommets += [inv @ e.matrix_world @ s.co for s in e.data.vertices]
            faces += [[n0 + i for i in f.vertices] for f in e.data.polygons]
    for x in neufs:
        bpy.data.objects.remove(x)
    return BVHTree.FromPolygons(sommets, faces)


# ---------------------------------------------------------------- les gestes

class Atelier:
    def __init__(self, rig, arme):
        self.rig, self.arme = rig, arme
        self.clips = {}
        self.metal = metal_de_l_arme(arme.fiche)
        self.serrage, self.contact = {}, {}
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
        clav = Quaternion(AV, math.radians(-rig.fiche["hausse_epaule"])) @ Quaternion(Z, math.radians(-8))
        repos_tete = rig.repos["head"].to_quaternion()
        oeil_local = rig.repos["head"].inverted() @ (rig.pos("head") + v(*rig.fiche["oeil"]))

        def essai(penche, incline):
            q = Quaternion(GAUCHE, math.radians(penche)) @ Quaternion(AV, math.radians(incline))
            cou, tete = Quaternion().slerp(q, .6), Quaternion().slerp(q, .35)
            regard = rig.fiche["regard"]
            if regard is not None:        # le cou s'avance, la tête se redresse : le regard reste presque à l'horizontale
                cou = Quaternion(GAUCHE, math.radians(penche)) @ Quaternion(AV, math.radians(incline * .6))
                avant_ = rig.monde(L, {"clavicle_r": tourne(None, clav), "neck_01": tourne(None, cou)})["head"].to_quaternion()
                f_ = avant_ @ repos_tete.inverted() @ AV
                baisse = math.atan2(-f_.z, math.hypot(f_.x, f_.y))
                tete = Quaternion(GAUCHE, math.radians(regard) - baisse) @ Quaternion(AV, math.radians(incline * .4))
            impose = {"clavicle_r": tourne(None, clav), "neck_01": tourne(None, cou), "head": tourne(None, tete)}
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
        if rig.fiche["regard"] is not None:
            # la peau bouge avec la pose : on avance la crosse jusqu'à ce que toute la plaque affleure (8 mm dans les vêtements)
            W = rig.monde(L, impose)
            GA.applique(rig, *rig.base(W))
            graphe = bpy.context.evaluated_depsgraph_get()
            arbres = []
            for m in rig.maillages:
                e = m.evaluated_get(graphe)
                arbres.append(BVHTree.FromPolygons([e.matrix_world @ s_.co for s_ in e.data.vertices], [list(f.vertices) for f in e.data.polygons]))
            axe, pousse = C @ X, 0.0
            for dz in (-.05, -.025, 0, .025, .05):
                for dy in (-.016, .016):
                    point = origine + C @ (a.crosse + Vector((0, dy, dz)))
                    for arbre in arbres:
                        touche = arbre.ray_cast(point + axe * .16, -axe, .26)[0]
                        if touche:
                            pousse = max(pousse, (touche - point).dot(axe) - .008)
            origine = origine + axe * min(pousse, .06)
            print("EPAULE cou", round(p, 1), "incline", round(r, 1), "écart œil", round(ecart.length * 100, 1), "cm ; crosse avancée de", round(pousse * 100, 1), "cm")
        return impose, mat(origine, C), ecart

    # ---- bras ----
    def bras(self, W, c, poignet, q_main, coude_vers=None, chaine=("upperarm", "lowerarm", "hand")):
        """Deux os : amène la main `c` au point voulu avec l'orientation voulue ; le coude garde le côté qu'il avait chez Epic.
        Pour un bras, l'orientation des os et la place finale du coude suivent `poignets` (charnière, pronation limitée)."""
        rig = self.rig
        bras, avant, main = (f"{n}_{c}" for n in chaine)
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
        membre = chaine[0] == "upperarm"
        if membre:
            coude = PO.place_coude(rig, c, S, fin, coude, q_main)
            q1, q_av = PO.charniere(rig, c, S, coude, fin)
        else:
            q1 = GA.vers(E - S, pole0, coude - S, pole) @ W[bras].to_quaternion()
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
        if membre:
            q2 = q_av
        else:
            dir_av = (av @ (W[avant].inverted() @ W[main])).translation - av.translation
            q2 = dir_av.rotation_difference(fin - coude) @ av.to_quaternion()
        nouveau[avant] = mat(coude, q2)
        descend(avant, {main})
        nouveau[main] = mat(fin, q_main)
        descend(main, set())
        W.update(nouveau)
        if membre:
            PO.vrilles(rig, c, W)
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

    def chaine(self, W, c, doigt, angles):
        """Les points d'un doigt plié de `angles`, sans toucher à la pose : les deux dernières articulations et le bout."""
        rig = self.rig
        _, n_l, _ = rig.paume[c]
        os_ = [f"{doigt}_0{i}_{c}" for i in (1, 2, 3)]
        q_repos = rig.repos[f"hand_{c}"].to_quaternion()
        n_w = q_repos @ n_l
        vers_ou = (n_w - (rig.pos(f"index_01_{c}") - rig.pos(f"pinky_01_{c}")).normalized() * .9).normalized() if doigt == "thumb" else n_w
        axe = (rig.pos(os_[1]) - rig.pos(os_[0])).normalized().cross(vers_ou).normalized()
        main_q = W[f"hand_{c}"].to_quaternion()
        avant, cumul, points = W[rig.parent[os_[0]]], 0.0, []
        for os_nom, angle in zip(os_, angles):
            cumul += angle
            place = (avant @ rig.repos_local[os_nom]).translation
            q = main_q @ q_repos.inverted() @ Quaternion(axe, math.radians(cumul)) @ rig.repos[os_nom].to_quaternion()
            avant = mat(place, q)
            points.append(place)
        bout = rig.pos(os_[2]) + (rig.pos(os_[2]) - rig.pos(os_[1])) * .9
        points.append(avant @ (rig.repos[os_[2]].inverted() @ bout))
        return points

    def serre(self, W, c, formes, arme):
        """Referme chaque doigt jusqu'au contact de l'arme (facteur sur ses angles)."""
        rel = arme.inverted() @ W[f"hand_{c}"]
        cle = (c, tuple(round(x * 400) for x in rel.translation), tuple(round(x * 40) for x in rel.to_quaternion()))
        rendu = []
        for doigt, angles, poids in formes:
            if poids <= 0:
                rendu.append((doigt, angles, poids))
                continue
            k = self.serrage.get((*cle, doigt))
            if k is None:
                k = self.serrage[(*cle, doigt)] = self.facteur(W, c, doigt, angles, arme)
            # la main qui s'approche ou s'en va garde la forme d'Epic à proportion
            rendu.append((doigt, tuple(a * (1 + (k - 1) * poids) for a in angles), poids))
        return rendu

    def facteur(self, W, c, doigt, angles, arme):
        rayon = .0095 if doigt == "thumb" else .0075
        inv = arme.inverted()

        def jeu(k):
            """Distance (m) de la peau du doigt à l'arme ; négative : dedans."""
            pts = [inv @ p for p in self.chaine(W, c, doigt, [a * k for a in angles])]
            pire = 1.0
            for a_, b_ in zip(pts, pts[1:]):
                for t in (.25, .5, .75, 1.0):
                    p = a_.lerp(b_, t)
                    q, n, _, d = self.metal.find_nearest(p, .05)
                    if q is None:
                        continue
                    pire = min(pire, (-d if (p - q).dot(n) < 0 and d < .02 else d) - rayon)
            return pire

        debut = -.7 if doigt == "thumb" else .25                          # le pouce peut avoir à s'ouvrir
        essais = [debut + .07 * i for i in range(int((1.58 - debut) / .07) + 1)]
        jeux = [jeu(k) for k in essais]
        touche = next((i for i, g in enumerate(jeux) if g < -.0015), None)
        if touche is None:                                                # rien à serrer : au plus près, sans crispation
            i = min(range(len(essais)), key=lambda i: (abs(jeux[i]), abs(essais[i] - 1)))
        elif touche == 0:                                                 # la main elle-même est trop près : forme de base
            i = min(range(len(essais)), key=lambda i: abs(essais[i] - 1))
        else:
            i = touche - 1
        if jeux[i] < .03:                                                 # main au loin (rechargement) : pas une prise
            self.contact[(c, doigt)] = max(self.contact.get((c, doigt), -1.0), jeux[i] * 100)
        return essais[i]

    # ---- composition d'une image ----
    def image(self, L, impose, arme, droite, gauche, poignee=True):
        """droite / gauche : None (main d'Epic) ou (creux visé, orientation, coude)."""
        rig = self.rig
        W = rig.monde(L, impose)
        erreurs = {}
        porte = rig.fiche.get("porte_gauche") and arme is not None and gauche is not None
        if porte:
            S = W["upperarm_l"].translation
            portee = (W["lowerarm_l"].translation - S).length + (W["hand_l"].translation - W["lowerarm_l"].translation).length - .012
            bras_tendu = gauche[0] - gauche[1] @ rig.paume["l"][0] - S
            if bras_tendu.length > portee:
                # bras trop court : l'épaule gauche s'avance d'abord (`epaule_g` degrés au plus), l'arme ne recule que pour le reste
                C_ = W["clavicle_l"].translation
                levier = S - C_
                angle = min((bras_tendu.length - portee) / max(levier.length, .05), math.radians(rig.fiche.get("epaule_g", 16)))
                q_ = Quaternion(levier.cross(bras_tendu).normalized(), angle)
                epaule_g = {"clavicle_l"}
                for n_ in rig.ordre:
                    if n_ in epaule_g or rig.parent[n_] in epaule_g:
                        epaule_g.add(n_)
                        W[n_] = mat(C_ + q_ @ (W[n_].translation - C_), q_ @ W[n_].to_quaternion())
                S = W["upperarm_l"].translation
                bras_tendu = gauche[0] - gauche[1] @ rig.paume["l"][0] - S
            if bras_tendu.length > portee:
                decale = bras_tendu.normalized() * (portee - bras_tendu.length)
                arme.translation += decale                    # sur place : l'appelant garde la même matrice
                gauche = (gauche[0] + decale, *gauche[1:])
                if droite is not None and poignee:
                    droite = (droite[0] + decale, *droite[1:])
        for c, cible in (("r", droite), ("l", gauche)):
            if cible is None:
                continue
            creux, q, coude = cible[:3]
            limite = cible[3] if len(cible) > 3 else None       # angle de poignet à ne pas dépasser (radians)
            depart = dict(W)
            for _ in range(8):
                W.update(depart)
                poignet = creux - q @ rig.paume[c][0]
                if c == "l" and arme is not None and not porte:
                    S = W["upperarm_l"].translation
                    portee = (W["lowerarm_l"].translation - S).length + (W["hand_l"].translation - W["lowerarm_l"].translation).length - .012
                    axe, recul = arme.to_quaternion() @ X, 0.0
                    while (poignet - axe * recul - S).length > portee and recul < .10:
                        recul += .005
                    poignet = poignet - axe * recul
                erreurs[c] = self.bras(W, c, poignet, q, coude)
                # la main pivote autour du point de contact : d'abord la pronation, puis la pliure
                tourne_ = PO.reste(rig, c, W)
                if tourne_ is None and limite:
                    avant_bras = W[f"hand_{c}"].translation - W[f"lowerarm_{c}"].translation
                    paume_ = W[f"middle_01_{c}"].translation - W[f"hand_{c}"].translation
                    trop = avant_bras.angle(paume_) - limite
                    if trop > math.radians(1):
                        tourne_ = Quaternion(paume_.cross(avant_bras).normalized(), trop)
                if tourne_ is None:
                    break
                q = tourne_ @ q
        # les os d'IK suivent ce qu'ils désignent : l'arme, les mains et les pieds (le jeu y plante les pieds)
        for n, m in (("ik_hand_gun", arme), ("ik_hand_r", W["hand_r"]), ("ik_hand_l", W["hand_l"]),
                     ("ik_foot_l", W.get("foot_l")), ("ik_foot_r", W.get("foot_r"))):
            if n in W and m is not None:
                W[n] = m.copy()
        self.forme_fut(W, arme if gauche is not None else None)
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
        cible = arme @ centre, arme.to_quaternion() @ q, (v(*self.rig.fiche["coude_d"]), coude) if coude else None
        limite = self.rig.fiche.get("poignet_d")
        return cible + (math.radians(limite),) if limite and coude else cible

    def au_fut(self, arme, coude=.55, roule=0.0):
        """Main gauche en berceau sous le fût, paume vers le haut, doigts remontant sur le flanc droit. `roule` : degrés de roulis de l'arme
        que la main ne suit pas (l'arme tourne dans la paume, le poignet ne peut pas tout prendre)."""
        arme = mat(arme.translation, arme.to_quaternion() @ Quaternion(X, math.radians(roule + self.rig.fiche.get("roule_fut", 0))))
        centre, q = self.main_sur("l", self.arme.fut + Vector((0, .008, -.030)), self.rig.fiche.get("doigts_fut", (.50, -.86, .06)),
                                  (-.05, -.12, 1.0))
        cible = arme @ centre, arme.to_quaternion() @ q, (v(.05, .25, -1.0), coude)
        limite = self.rig.fiche.get("poignet_fut")
        return cible + (math.radians(limite),) if limite else cible

    def forme_poignee(self, W, poids=1.0, index=True):
        d = [("middle", (52, 66, 42), poids), ("ring", (58, 70, 42), poids), ("pinky", (64, 72, 42), poids), ("thumb", (10, 22, 26), poids)]
        d.append(("index", (18, 32, 28), poids) if index else ("index", (40, 58, 40), poids))
        self.doigts(W, "r", d)          # forme fixe : les doigts passent DANS la boucle du levier, que le serrage prendrait pour un obstacle

    def forme_fut(self, W, arme=None):
        d = [("index", (20, 30, 22), 1), ("middle", (22, 34, 24), 1), ("ring", (24, 36, 26), 1), ("pinky", (26, 38, 28), 1),
             ("thumb", (14, 20, 22), 1)]
        if arme is not None:
            d = self.serre(W, "l", d, arme)
        self.doigts(W, "l", d)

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
        brut = lambda W: W["hand_r"] @ self.prise_d.inverted()
        cartouches = 3
        rig_t = self.rig.fiche["taille"]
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
            centre = torse.translation + v(.27, -.13, -.085) * rig_t
            q_bas = Quaternion(Z, math.radians(24)) @ C @ Quaternion(Y, math.radians(-14)) @ Quaternion(X, math.radians(-58))
            arme = mat(arme0.translation.lerp(centre, charge) + v(*self.rig.fiche.get("ecart_charge", (0, 0, 0))), arme0.to_quaternion().slerp(q_bas, charge))
            pg, qg, _ = self.a_la_poignee(arme)
            qa = arme.to_quaternion()
            fenetre = arme @ self.arme.fenetre
            dehors = qa @ Vector((0, -1, 0))
            ceinture = W["pelvis"].translation + v(.13, -.20, .10) * rig_t
            # la cartouche poussée la paume tournée vers l'intérieur : paume vers le bas, il faudrait 150° de pronation
            q_pince = self.main_sur("r", Vector(), qa @ Vector((.83, .52, -.22)), qa @ Vector((-.48, .58, -.65)))[1]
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
            droite = (pos, q, (v(*self.rig.fiche.get("coude_charge", (-.55, -.75, -.25))), .7 * hors))
            if "poignet_charge" in self.rig.fiche and hors > 0:      # la limite vient avec le geste, sinon la prise saute
                droite += (math.radians(180 - (180 - self.rig.fiche["poignet_charge"]) * hors),)
            Wf, e = self.image(L, None, arme, droite, self.au_fut(arme, coude=.55 + .25 * charge, roule=30 * charge), poignee=False)
            if hors < 1:
                self.forme_poignee(Wf, poids=1.0 - hors)
            if pince > 0:
                formes = self.rig.fiche.get("pince", ((10, 22, 18), (28, 42, 30), (45, 60, 35), (55, 70, 40), (60, 75, 45)))
                self.doigts(Wf, "r", [(d, f, pince) for d, f in zip(("thumb", "index", "middle", "ring", "pinky"), formes)])
            yield {"W": Wf, "arme": arme, "erreurs": e, "levier": 0.0, "cartouche": prend, "epaulee": False, "insertion": k >= debut and k < debut + cartouches * cycle and abs(((k - debut) % cycle) - round(.62 * cycle)) == 0}

    # ---- marche, l'arme basse ----
    def lacet(self, W, n):
        """Lacet (radians, positif vers la gauche) d'un os du tronc par rapport au repos."""
        d = (W[n] @ self.rig.repos[n].inverted()).to_quaternion() @ AV
        return math.atan2(d.dot(GAUCHE), d.dot(AV))

    def allure(self, src, reg):
        """La marche d'Epic (pas d'un mètre, 160 pas par minute, buste presque fixe) refaite en pas posés : les pieds sont replacés (sans
        glisser : toute leur trajectoire est réduite d'un même facteur), les jambes recalculées, le bassin remis à la hauteur des genoux,
        et le buste tourne à l'opposé des hanches, le regard restant droit. Renvoie les images d'un tour (la dernière répète la première)."""
        rig, N = self.rig, reg["images"]
        memes = lambda i: all(abs(src[i][n].to_quaternion().dot(src[0][n].to_quaternion())) > .99999 for n in ("thigh_l", "thigh_r", "spine_01"))
        T = next((i for i in range(len(src) // 2, len(src)) if memes(i)), len(src) - 1)      # tour de la source

        def entre(k):
            x = k * T / N % T
            a, b, w = src[int(x)], src[(int(x) + 1) % T], x - int(x)
            return {n: mat(a[n].translation.lerp(b[n].translation, w), a[n].to_quaternion().slerp(b[n].to_quaternion(), w)) for n in rig.ordre}

        locaux = [entre(k) for k in range(N)]
        base = [rig.monde(L) for L in locaux]
        dev = lambda p: p.dot(AV)
        milieu = sum(dev(W["pelvis"].translation) for W in base) / N
        sous = {}            # talon et plante, dans le repère du pied
        for c in "lr":
            inv, cheville, plante = rig.repos[f"foot_{c}"].inverted(), rig.pos(f"foot_{c}"), rig.pos(f"ball_{c}")
            sous[c] = (inv.to_quaternion() @ (Vector((cheville.x, cheville.y, 0)) - AV * .055 - cheville),
                       inv.to_quaternion() @ (Vector((plante.x, plante.y, 0)) - cheville))
        appuis = []          # par image et par pied : (hauteur du point le plus bas, part de la plante, point d'appui, orientation)
        for W in base:
            d = {}
            for c in "lr":
                F, q = W[f"foot_{c}"].translation, W[f"foot_{c}"].to_quaternion()
                talon, plante = (F + q @ o for o in sous[c])
                part = lisse((talon.z - plante.z) / .02 + .5)
                d[c] = (max(min(talon.z, plante.z), 0.0), part, talon.lerp(plante, part), q, talon, plante)
            appuis.append(d)
        # vitesse de la source : médiane du recul des pieds posés
        reculs = sorted(dev(appuis[k][c][2]) - dev(appuis[(k + 1) % N][c][2]) for c in "lr" for k in range(N)
                        if appuis[k][c][0] < .008 and appuis[(k + 1) % N][c][0] < .008)
        v_source = reculs[len(reculs) // 2] * IPS
        facteur = reg["vitesse"] / v_source
        # la phase de vol (le point d'appui avance) : Epic rase le sol en fin de pas, ce qui se voit à pas court ; `garde` la relève
        garde = {c: [0.0] * N for c in "lr"}
        for c in "lr":
            vole = [dev(appuis[(k + 1) % N][c][2]) > dev(appuis[(k - 1) % N][c][2]) for k in range(N)]
            debut = next(k for k in range(N) if vole[k] and not vole[k - 1])
            k = 0
            while k < N:
                long_ = 0
                while long_ < N and vole[(debut + k + long_) % N]:
                    long_ += 1
                for i in range(long_):
                    garde[c][(debut + k + i) % N] = reg["garde"] * math.sin(math.pi * (i + 1) / (long_ + 1)) ** .6
                k += max(long_, 1)
        pieds = []           # par image et par pied : (cheville voulue, orientation voulue)
        for k in range(N):
            d = {}
            for c in "lr":
                bas, part, appui, q, talon, plante = appuis[k][c]
                long_ = plante - talon
                pente = math.atan2(long_.z, math.hypot(long_.x, long_.y))
                a_plat = Vector((long_.x, long_.y, 0)).normalized()
                q_ = Quaternion(a_plat.cross(Z), -pente * (1 - reg["tangage"])) @ q
                o_t, o_p = (q_ @ o for o in sous[c])
                lieu = appui + AV * (milieu + facteur * (dev(appui) - milieu) - dev(appui))
                F = lieu - o_t.lerp(o_p, part)
                cote = 1 if c == "l" else -1
                F.x = cote * max(cote * F.x, reg["ecart_pieds"])      # un pied devant l'autre sur une ligne : démarche de défilé
                F.z = max(bas * reg["levee"], garde[c][k]) - min(o_t.z, o_p.z)
                d[c] = (F, q_)
            pieds.append(d)
        # le buste : hanches moins tournées, épaules à l'opposé, regard droit
        s = [dev(p["l"][0]) - dev(p["r"][0]) for p in pieds]
        s = [x / max(map(abs, s)) for x in s]                  # +1 : pied gauche devant
        hanches = [self.lacet(W, "pelvis") for W in base]
        souffle = [W["pelvis"].translation.z for W in base]
        moyen = sum(souffle) / N
        souffle = [(x - moyen) / max(abs(y - moyen) for y in souffle) for x in souffle]
        corps = []
        for k in range(N):
            dh = (reg["hanches"] - 1) * hanches[k]
            voulu = -reg["epaules"] * reg["hanches"] * hanches[(k - 2) % N]
            de = voulu - self.lacet(base[k], "spine_05") - dh
            penche = math.radians(reg["dos"] - reg["souffle"] * souffle[(k - 3) % N])
            roulis = math.radians(reg["roulis"]) * s[(k - 2) % N]
            tete = -(dh + de) * .45
            impose = {"pelvis": tourne(None, Quaternion(Z, dh)),
                      "spine_01": tourne(None, Quaternion(GAUCHE, penche)),
                      "spine_02": tourne(None, Quaternion(Z, de / 4)),
                      "spine_03": tourne(None, Quaternion(Z, de / 4) @ Quaternion(AV, roulis)),
                      "spine_04": tourne(None, Quaternion(Z, de / 4)),
                      "spine_05": tourne(None, Quaternion(Z, de / 4)),
                      "neck_01": tourne(None, Quaternion(Z, tete) @ Quaternion(GAUCHE, math.radians(reg["cou"]) - penche * .5) @ Quaternion(AV, -roulis * .5)),
                      "head": tourne(None, Quaternion(Z, tete) @ Quaternion(GAUCHE, math.radians(reg["tete"]) - penche * .5) @ Quaternion(AV, -roulis * .5)),
                      "clavicle_l": tourne(None, Quaternion(AV, math.radians(2.5) * s[(k - 4) % N])),
                      "clavicle_r": tourne(None, Quaternion(AV, math.radians(2.5) * s[(k - 4) % N]))}
            corps.append(impose)
        # la hauteur du bassin : la jambe d'appui garde sa longueur (un peu plus tendue : `genou`), puis lissage
        longueur = lambda W, c: (W[f"calf_{c}"].translation - W[f"thigh_{c}"].translation).length + \
            (W[f"foot_{c}"].translation - W[f"calf_{c}"].translation).length
        dz = []
        for k in range(N):
            W = rig.monde(locaux[k], corps[k])
            essais = {}
            for c in "lr":
                H, F = W[f"thigh_{c}"].translation, pieds[k][c][0]
                d0 = min((base[k][f"foot_{c}"].translation - base[k][f"thigh_{c}"].translation).length + reg["genou"], longueur(W, c) - .004)
                plat = math.hypot(H.x - F.x, H.y - F.y)
                essais[c] = F.z + math.sqrt(max(d0 * d0 - plat * plat, 0)) - H.z
            poses = [essais[c] for c in "lr" if appuis[k][c][0] < .01]
            dz.append(min(max(min(poses or essais.values()), -.03), .05))
        for _ in range(3):
            dz = [(dz[(k - 2) % N] + 2 * dz[(k - 1) % N] + 3 * dz[k] + 2 * dz[(k + 1) % N] + dz[(k + 2) % N]) / 9 for k in range(N)]
        suite = []
        for k in range(N):
            dh, hauteur = corps[k]["pelvis"], Z * dz[k]
            corps[k]["pelvis"] = lambda m, f=dh, h=hauteur: mat(f(m).translation + h, f(m).to_quaternion())
            W = rig.monde(locaux[k], corps[k])
            for c in "lr":
                F, q_ = pieds[k][c]
                self.bras(W, c, F, q_, None, ("thigh", "calf", "foot"))
                orteil = f"ball_{c}"
                repos = rig.repos_local[orteil].to_quaternion()
                pli = repos.slerp(locaux[k][orteil].to_quaternion(), reg["tangage"])
                W[orteil] = W[f"foot_{c}"] @ mat(rig.repos_local[orteil].translation, pli)
            suite.append({n: W[rig.parent[n]].inverted() @ W[n] if rig.parent[n] else W[n].copy() for n in rig.ordre})
        # contrôle : un pied posé doit reculer à la vitesse voulue (sinon il glisse), et la longueur du pas
        ecarts, genoux, pas = [], [], 0.0
        mondes = [rig.monde(L) for L in suite]
        for k, W in enumerate(mondes):
            for c in "lr":
                talon, plante = ([M[f"foot_{c}"].translation + M[f"foot_{c}"].to_quaternion() @ o for M in (W, mondes[(k + 1) % N])] for o in sous[c])
                p0, p1 = talon if talon[0].z < plante[0].z else plante
                if p0.z < .006 and p1.z < .006:
                    ecarts.append(abs(dev(p0) - dev(p1) - reg["vitesse"] / IPS))
                h, g, f = (W[f"{x}_{c}"].translation for x in ("thigh", "calf", "foot"))
                genoux.append(math.degrees((g - h).angle(f - g)))
            pas = max(pas, abs(dev(W["foot_l"].translation) - dev(W["foot_r"].translation)))
        ecarts.sort()
        print("ALLURE source", round(v_source, 2), "m/s ; facteur", round(facteur, 2), "; pas", round(pas * 100), "cm ;", round(4 * 60 * IPS / N),
              "pas/min ; glissement par image (cm) médian", round(100 * ecarts[len(ecarts) // 2], 1), "max", round(100 * ecarts[-1], 1),
              "; genou", round(min(genoux)), "à", round(max(genoux)), "° ; bassin", round(100 * min(dz), 1), "à", round(100 * max(dz), 1), "cm")
        return suite + [suite[0]]

    def marche(self):
        src = self.clip("MF_Unarmed_Walk_Fwd")
        reg = self.rig.fiche.get("allure")
        releve = {"spine_02": tourne(None, Quaternion(GAUCHE, math.radians(-4))),
                  "neck_01": tourne(None, Quaternion(GAUCHE, math.radians(-6))), "head": tourne(None, Quaternion(GAUCHE, math.radians(-6)))}
        if reg:
            src, releve = self.allure(src, reg), {}
        mondes = [self.rig.monde(L, releve) for L in src]
        n = len(src) - 1
        for k, L in enumerate(src):
            W = mondes[k]
            u = k / n
            if reg:     # l'arme a son poids : elle suit le buste avec un temps de retard et rebondit après chaque pas
                retard = mondes[(k - 3) % n]
                torse = W["spine_05"].translation.lerp(retard["spine_05"].translation, .7)
                lacet_buste = self.lacet(retard, "spine_05")
                haut = [M["pelvis"].translation.z for M in mondes]
                moyen = sum(haut) / len(haut)
                pas = (haut[(k - 4) % n] - moyen) / max(abs(x - moyen) for x in haut)
                cote = (retard["foot_l"].translation - retard["foot_r"].translation).dot(AV)
                cote /= max(abs((M["foot_l"].translation - M["foot_r"].translation).dot(AV)) for M in mondes)
                suit, lancer, rebond, pique = .9, 3.5 * cote, .012, 3.0
            else:
                torse = W["spine_05"].translation
                lacet_buste = self.lacet(W, "spine_05")
                pas = math.sin(4 * math.pi * u)
                cote, suit, lancer, rebond, pique = 0.0, .5, 2.0 * math.sin(2 * math.pi * u), .006, 1.6
            # la carabine suit le buste, avec un léger balancement à chaque pas
            q = Quaternion(Z, lacet_buste * suit + math.radians(27 + lancer)) @ C \
                @ Quaternion(Y, math.radians(17 + pique * pas)) @ Quaternion(X, math.radians(-14))
            arme = mat(torse + v(.200, -.098, -.248 + rebond * pas) * self.rig.fiche["taille"] + v(*self.rig.fiche.get("ecart_marche", (0, 0, 0))), q)
            coude = v(*self.rig.fiche.get("coude_marche", (-.35, -1.0, -.15))) + AV * .2 * cote
            droite = self.a_la_poignee(arme)[:2] + ((coude, 1.0),)            # coude écarté : l'avant-bras passe hors de la crosse
            # coudes placés par nous : ceux de la marche d'Epic suivent un bras qui balance, et la prise n'en finit pas de tourner
            W, e = self.image(L, releve, arme, droite, self.au_fut(arme, coude=1.0))
            yield {"W": W, "arme": arme, "erreurs": e, "levier": 0.0, "epaulee": False}


CLIPS = ("visee", "tirer", "recharger", "marche")


# ---------------------------------------------------------------- contrôle

def mesures(atelier, suite):
    rig, a = atelier.rig, atelier.arme
    oeil_local = rig.repos["head"].inverted() @ (rig.pos("head") + v(*rig.fiche["oeil"]))
    r = {"main_d_cm": 0.0, "main_g_cm": 0.0, "saut_cm": 0.0, "traverse_cm": 0.0, "tete_cm": 0.0, "oeil_visee_cm": 0.0}
    prec = socle = None
    crosse = []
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
        # le poignet cassé : angle entre l'avant-bras et le métacarpe (au-delà de 60°, la main fait « griffe »)
        for c in "rl":
            cle = f"pronation_{'d' if c == 'r' else 'g'}_deg"
            r[cle] = max(r.get(cle, 0), round(abs(PO.pronation(rig, c, W))))
            avant_bras = W[f"hand_{c}"].translation - W[f"lowerarm_{c}"].translation
            angle = math.degrees(avant_bras.angle(W[f"middle_01_{c}"].translation - W[f"hand_{c}"].translation))
            cle = f"poignet_{'d' if c == 'r' else 'g'}_deg"
            r[cle] = max(r.get(cle, 0), round(angle))
        # l'arme dans le buste : points de la crosse au canon contre une capsule du tronc
        bas, haut = W["pelvis"].translation, W["spine_05"].translation
        for i in range(21):
            p = arme @ Vector((a.crosse.x + .03 + i * .045, 0, 0))
            r["traverse_cm"] = max(r["traverse_cm"], round(GA.dans_capsule(p, bas, haut, rig.fiche["buste"]) * 100, 1))
        tete = W["head"] @ (rig.repos["head"].inverted() @ (rig.pos("head") + v(.015, 0, .075)))
        for i in range(30):
            p = arme @ Vector((a.crosse.x + i * .02, 0, -.02 if i < 10 else .02))
            r["tete_cm"] = max(r["tete_cm"], round(max(0.0, rig.fiche["tete"] - (p - tete).length) * 100, 1))
        porte = W["hand_l"].inverted() @ arme
        socle = socle or porte
        r["prise_g_varie_cm"] = max(r.get("prise_g_varie_cm", 0.0), round((porte.translation - socle.translation).length * 100, 1))
        if im["epaulee"]:
            crosse.append((arme @ a.crosse - W["upperarm_r"].translation).length)
            oeil = W["head"] @ oeil_local
            ligne = arme @ Vector((oeil.x * 0, 0, a.hausse.z + .006))
            axe = arme.to_quaternion() @ X
            d = oeil - ligne
            r["oeil_visee_cm"] = max(r["oeil_visee_cm"], round((d - axe * d.dot(axe)).length * 100, 1))
    if crosse:
        r["crosse_epaule_cm"] = round(100 * sum(crosse) / len(crosse), 1)
    return r


def dans_la_peau(rig, suite, arme_objets, racine, peaux, pas=4, au_dessus=None):
    """Profondeur (cm) dont l'arme entre dans le corps ou le visage, hors des deux mains qui la tiennent.
    Les deux peaux sont ouvertes (au cou) : un point est dedans si presque tous les rayons qui en partent touchent la peau."""
    directions = [Vector(d) for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    pire, ou = 0.0, ""
    for k in range(0, len(suite), pas):
        W = suite[k]["W"]
        GA.applique(rig, *rig.base(W))
        racine.matrix_world = suite[k]["arme"]
        graphe = bpy.context.evaluated_depsgraph_get()
        sommets, faces = [], []
        for x in peaux["corps"] + peaux["visage"]:
            e = x.evaluated_get(graphe)
            n0 = len(sommets)
            sommets += [e.matrix_world @ s_.co for s_ in e.data.vertices]
            faces += [[n0 + i for i in f.vertices] for f in e.data.polygons]
        arbre = BVHTree.FromPolygons(sommets, faces)
        mains = [(W[f"hand_{c}"].translation + W[f"middle_01_{c}"].translation) / 2 for c in "rl"]
        for x in arme_objets:
            if x.type != "MESH":
                continue
            e = x.evaluated_get(graphe)
            for s_ in list(e.data.vertices)[::5]:
                p = e.matrix_world @ s_.co
                if min((p - h).length for h in mains) < .11 or au_dessus and p.z < W[au_dessus].translation.z:
                    continue
                d = arbre.find_nearest(p, .09)[3]
                if d is None or d <= pire or sum(arbre.ray_cast(p, r_, .5)[0] is not None for r_ in directions) < 5:
                    continue
                pire = d
                ici = suite[k]["arme"].inverted() @ p
                ou = f"image {k}, sur l'arme à x {ici.x * 100:.0f} y {ici.y * 100:.0f} z {ici.z * 100:.0f} cm"
    return round(pire * 100, 1), ou


# ---------------------------------------------------------------- images

VUES = {"trois_quarts": (v(2.2, -2.2, .7), 2.0, None), "profil": (v(0, -3, .25), 2.0, None),
        "gauche": (v(1.8, 2.4, .7), 2.0, None), "gros_plan": (v(.9, -1.6, .7), .85, "arme"),
        "mains": (v(.15, -1.0, .12), .52, "arme"), "dessous": (v(.3, .9, -.45), .60, "arme"), "devant": (v(2.0, -.35, .25), .95, "tete"),
        "dessus": (v(-.15, .02, 1.6), .80, "tete"), "epaule": (v(-1.2, -.7, 1.0), .70, "tete"), "joue": (v(.5, 2.0, .15), .60, "tete")}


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
    ap.add_argument("--perso", default="manny", choices=PERSOS)
    o = ap.parse_args(a)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    fiche = PERSOS[o.perso]
    rig = Manny(fiche)
    arme = Carabine(fiche["fut"])
    atelier = Atelier(rig, arme)
    noms = o.clips.split(",")
    suites = {n: list(getattr(atelier, n)()) for n in noms}
    print("DOIGTS écart à l'arme (cm, peau à métal)", {f"{d}_{c}": round(v, 1) for (c, d), v in sorted(atelier.contact.items())})
    sortie = os.path.join(DOSSIER, fiche["sortie"], "passes", f"p{o.passe}")
    os.makedirs(sortie, exist_ok=True)

    peau = o.controle and fiche.get("visage")
    if o.film or o.video or peau:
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
        peaux = {"corps": rig.maillages, "visage": rig.visage}
        for nom, suite in (suites.items() if o.film or o.video else ()):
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

    if o.controle:
        bilan = {n: mesures(atelier, s) for n, s in suites.items()}
        if peau:
            for n, b in bilan.items():
                b["peau_cm"], b["peau_ou"] = dans_la_peau(rig, suites[n], objets, racine, peaux)
                # la joue contre la crosse : ce qui entre dans le visage, au-dessus du cou
                b["joue_cm"] = dans_la_peau(rig, suites[n], objets, racine, {"corps": [], "visage": rig.visage}, au_dessus="neck_02")[0]
        for n, b in bilan.items():
            print("MESURE", n, len(suites[n]), "images", json.dumps(b))
        with open(os.path.join(sortie, "mesures.json"), "w", encoding="utf-8") as fh:
            json.dump(bilan, fh, indent=1)

    if o.fbx:
        # aucun clip ne sort si un bras dépasse ce qu'un corps fait : c'est ce qui empêche le défaut de revenir
        for nom, suite in suites.items():
            for k, im in enumerate(suite):
                for c in "rl":
                    t = PO.pronation(rig, c, im["W"])
                    if abs(t) > PO.LIMITE + 2:
                        raise SystemExit(f"REFUS {nom} image {k} : pronation de la main {c} à {t:.0f}° (limite {PO.LIMITE:.0f}°)")
        arm = rig.arm
        for x in [x for x in bpy.data.objects if x != arm and x not in rig.maillages]:
            bpy.data.objects.remove(x)
        arm.name = "root"
        dossier = os.path.join(DOSSIER, fiche["sortie"], "unreal")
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
            porte = suite[0]["W"]["hand_l"].inverted() @ suite[0]["arme"]
            attache = {"arme_sur_os": "ik_hand_gun"} if "ik_hand_gun" in rig.ordre else {
                "arme_sur_os": "hand_l", "decalage_m": [round(x, 4) for x in porte.translation], "rotation_wxyz": [round(x, 5) for x in porte.to_quaternion()]}
            with open(os.path.join(dossier, f"A_{ARME}_{nom}.json"), "w", encoding="utf-8") as fh:
                allure_ = {"vitesse_cm_s": round(100 * fiche["allure"]["vitesse"])} if nom == "marche" and fiche.get("allure") else {}
                json.dump({"images": len(images), "ips": IPS, **attache, **allure_, "evenements": evenements,
                           "animations_arme": animations_arme, "mains": [[list(im["W"][n].translation) for n in ("hand_r", "hand_l")] + [list(im["arme"].translation)] for im in suite[::10]]}, fh)
        print("FBX", dossier)
        # garde-fous (blender/controle_anim.py) : un clip refusé ne doit pas pouvoir être importé
        import controle_anim
        ecrits = [os.path.join(dossier, f"A_{ARME}_{nom}.fbx") for nom in suites]
        if not controle_anim.controle(ecrits, repos=os.path.join(DOSSIER, fiche["base"], fiche["corps"])):
            for f in ecrits:
                os.replace(f, f + ".refuse")
            raise SystemExit("REFUS des garde-fous : voir les lignes CONTROLE ci-dessus ; les clips sont mis de côté en .fbx.refuse")


if __name__ == "__main__":
    main()
