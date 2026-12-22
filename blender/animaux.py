"""Animaux animés du quartier (chantier M10) : chiens en laisse, chats, pigeons et mouettes de près.

Modèles : `assets/animaux/` (Sketchfab, CC BY, voir assets/CREDITS.md). Ce module ne garde d'eux que le maillage, la texture et, quand ils
sont bons, leurs mouvements ; il refait le reste :
  - échelle réelle (mètres), tous tournés vers -y, pattes au sol, origine entre les pattes ;
  - squelette réduit et commun (`SQUELETTES`) : 191 os du shiba -> 41 ; tous les os ont l'orientation du modèle (axes x gauche, y arrière,
    z haut), ce qui permet au jeu d'ajouter un regard ou une inclinaison sans connaître l'espèce ;
  - articulations absentes de l'original : genou et poignet du labrador, ailes ouvertes du pigeon, pattes et ailes repliées de la mouette ;
  - clips en boucle calculés (marche, trot, assis, couché, vol...) : pattes par cinématique inverse, pieds fixes au sol à la vitesse du clip.

Une pose est un dict : R (os -> rotation globale 3 x 3, depuis le repos), P (os -> position de l'articulation), S (échelle propre).
`tools/export_animaux.py` écrit les FBX, les textures de robe et `animaux.json`. Rien ici n'est appelé par la ville de Blender.
"""
import json
import math
from pathlib import Path

import numpy as np

ICI = Path(__file__).resolve().parent
ASSETS = ICI.parent / "assets" / "animaux"
IPS = 30

FICHIERS = {"labrador": "labrador/labrador_dog.glb", "shiba": "shiba/animated_dog_shiba_inu.glb", "chat": "chat/an_animated_cat.glb",
            "pigeon": "pigeon/pigeon.glb", "mouette": "mouette/seagull.glb"}
CHIENS = ("labrador", "shiba")
QUADRUPEDES = ("labrador", "shiba", "chat")


def disponible(espece=None):
    """Vrai si les modèles sont là (sinon la ville garde ses oiseaux d'origine, sans chiens ni chats)."""
    return all((ASSETS / f).is_file() for e, f in FICHIERS.items() if espece in (None, e))


# ------------------------------------------------------------------ rotations
def rx(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((1, 0, 0), (0, c, -s), (0, s, c)), float)


def ry(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)), float)


def rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)), float)


def rad(d):
    return d * math.pi / 180.


def rot(lacet=0., tangage=0., roulis=0.):
    """Rotation en degrés : lacet + vers la gauche de l'animal, tangage + vers le haut, roulis + penché à droite."""
    return rz(rad(lacet)) @ rx(rad(-tangage)) @ ry(rad(roulis))


def lisse(u):
    u = min(1., max(0., u))
    return u * u * (3 - 2 * u)


def rampe(t, a, b):
    return lisse((t - a) / (b - a))


def quat(R):
    """Matrice 3 x 3 -> quaternion (w, x, y, z)."""
    m = R
    t = m[0, 0] + m[1, 1] + m[2, 2]
    if t > 0:
        s = math.sqrt(t + 1.) * 2
        q = (.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s)
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1e-12, 1. + m[i, i] - m[j, j] - m[k, k])) * 2
        q = [0.] * 4
        q[0] = (m[k, j] - m[j, k]) / s
        q[1 + i] = .25 * s
        q[1 + j] = (m[j, i] + m[i, j]) / s
        q[1 + k] = (m[k, i] + m[i, k]) / s
    q = np.array(q)
    return q / np.linalg.norm(q)


def matrice(q):
    w, x, y, z = q
    return np.array(((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
                     (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
                     (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y))))


def mele(A, B, u):
    """Interpolation sphérique de deux rotations."""
    a, b = quat(A), quat(B)
    d = float(a @ b)
    if d < 0:
        b, d = -b, -d
    if d > .9995:
        q = a + (b - a) * u
    else:
        th = math.acos(min(1., d))
        q = (math.sin((1 - u) * th) * a + math.sin(u * th) * b) / math.sin(th)
    return matrice(q / np.linalg.norm(q))


def orthonormee(M):
    U, _, Vt = np.linalg.svd(M)
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    return R


def repere(dir_, plan):
    """Base orthonormée : axe 0 = dir, axe 2 = normale du plan de flexion."""
    a = dir_ / np.linalg.norm(dir_)
    c = plan - (plan @ a) * a
    c /= np.linalg.norm(c)
    return np.stack((a, np.cross(c, a), c), 1)


# ------------------------------------------------------------------ squelettes réduits
# os : (nom, parent, articulation (nom d'un os d'origine ou coordonnées de l'original), os d'origine dont il prend les poids ; le premier donne son mouvement)
LAB = [
    ("racine", None, (0, 0, 0), []),
    ("corps", "racine", (0, .40, 1.75), ["Torso_23", "Body_43"]),
    ("croupe", "corps", (0, .95, 1.93), ["Back_38", "BackShoulder.L_27", "BackShoulder.R_31"]),
    ("queue1", "croupe", (0, 1.36, 1.93), ["Tail1_37"]),
    ("queue2", "queue1", (0, 1.54, 1.79), ["Tail2_36"]),
    ("queue3", "queue2", (0, 1.79, 1.65), ["Tail3_35"]),
    ("queue4", "queue3", (0, 2.05, 1.58), ["Tail4_34"]),
    ("queue5", "queue4", (0, 2.36, 1.59), ["Tail6_32", "Tail5_33"]),
    ("dos2", "corps", (0, -.33, 1.80), ["Torso2_22", "Torso3_15"]),
    ("cou1", "dos2", (0, -1.10, 1.88), ["Neck1_14"]),
    ("cou2", "cou1", (0, -1.45, 2.12), ["Neck2_13", "Neck3_12"]),
    ("tete", "cou2", (0, -1.74, 2.40), ["Head_1", "Neck3.001_11"]),
    ("machoire", "tete", (0, -1.86, 2.27), ["Neck3.002_10"]),
    ("oreille_g1", "tete", (.31, -1.70, 2.66), ["Ear1.L_5"]),
    ("oreille_g2", "oreille_g1", (.40, -1.78, 2.55), ["Ear2.L_4", "Ear3.L_3", "Ear4.L_2"]),
    ("oreille_d1", "tete", (-.31, -1.70, 2.66), ["Ear1.R_9"]),
    ("oreille_d2", "oreille_d1", (-.40, -1.78, 2.55), ["Ear2.R_8", "Ear3.R_7", "Ear4.R_6"]),
    ("epaule_g", "dos2", (.26, -.72, 1.98), ["FrontShoulder.L_18"]),
    ("bras_g", "epaule_g", (.34, -1.08, 1.42), ["FrontUpperLeg.L_17"]),
    ("avantbras_g", "bras_g", (.39, -.86, 1.05), ["FrontLowerLeg.L_16"]),
    ("main_g", "avantbras_g", (.41, -1.00, .44), []),
    ("doigts_g", "main_g", (.44, -1.16, .14), ["FF.L_46", "IKFrontLeg.L_47"]),
    ("epaule_d", "dos2", (-.26, -.72, 1.98), ["FrontShoulder.R_21"]),
    ("bras_d", "epaule_d", (-.34, -1.08, 1.42), ["FrontUpperLeg.R_20"]),
    ("avantbras_d", "bras_d", (-.39, -.86, 1.05), ["FrontLowerLeg.R_19"]),
    ("main_d", "avantbras_d", (-.41, -1.00, .44), []),
    ("doigts_d", "main_d", (-.44, -1.16, .14), ["FF.R_50", "IKFrontLeg.R_51"]),
    ("cuisse_g", "croupe", (.34, 1.10, 1.68), ["BackLeg.L_26"]),
    ("jambe_g", "cuisse_g", (.42, .74, 1.20), ["BackUpperLeg.L_25"]),
    ("pied_g", "jambe_g", (.45, 1.40, .58), ["BackLowerLeg.L_24"]),
    ("doigtsa_g", "pied_g", (.47, 1.22, .13), ["FFB.L_44", "IKBackLeg.L_45"]),
    ("cuisse_d", "croupe", (-.34, 1.10, 1.68), ["BackLeg.R_30"]),
    ("jambe_d", "cuisse_d", (-.42, .74, 1.20), ["BackUpperLeg.R_29"]),
    ("pied_d", "jambe_d", (-.45, 1.40, .58), ["BackLowerLeg.R_28"]),
    ("doigtsa_d", "pied_d", (-.47, 1.22, .13), ["FFB.R_48", "IKBackLeg.R_49"]),
]

SHI = [
    ("racine", None, (0, 0, 0), []),
    ("corps", "racine", (0, 2.86, 58.3), ["spine_1_jnt", "COG_jnt", "breathe_jnt"]),
    ("croupe", "corps", (0, 9.8, 59.2), ["pelvis_jnt", "central_corrective"]),
    ("queue1", "croupe", "tail_1_jnt", ["tail_1_jnt"]),
    ("queue2", "queue1", "tail_2_jnt", ["tail_2_jnt"]),
    ("queue3", "queue2", "tail_3_jnt", ["tail_3_jnt"]),
    ("queue4", "queue3", "tail_4_jnt", ["tail_4_jnt"]),
    ("queue5", "queue4", "tail_5_jnt", ["tail_5_jnt"]),
    ("queue6", "queue5", "tail_6_jnt", ["tail_6_jnt", "tail_7_jnt"]),
    ("dos2", "corps", (0, -12.85, 60.25), ["chest_jnt", "spine_2_jnt"]),
    ("cou1", "dos2", "neck_base_jnt", ["neck_base_jnt", "neck_fat_jnt"]),
    ("cou2", "cou1", "neck_mid_jnt", ["neck_mid_jnt"]),
    ("tete", "cou2", "head_jnt", ["head_jnt"]),
    ("machoire", "tete", "jaw_jnt", ["jaw_jnt", "R_lower_lip", "L_lower_lip"]),
    ("langue1", "machoire", "tongue_1_jnt", ["tongue_2_jnt", "tongue_1_jnt", "tongue_3_jnt"]),
    ("langue2", "langue1", "tongue_4_jnt", ["tongue_5_jnt", "tongue_4_jnt", "tongue_6_jnt"]),
    ("oreille_g1", "tete", "L_ear_base_jnt", ["L_ear_base_jnt"]),
    ("oreille_g2", "oreille_g1", "L_ear_tip_jnt", ["L_ear_tip_jnt"]),
    ("oreille_d1", "tete", "R_ear_base_jnt", ["R_ear_base_jnt"]),
    ("oreille_d2", "oreille_d1", "R_ear_tip_jnt", ["R_ear_tip_jnt"]),
    ("paupiere_g", "tete", "L_eye_jnt", ["L_upper_lid"]),
    ("paupiere_d", "tete", "R_eye_jnt", ["R_upper_lid"]),
    ("epaule_g", "dos2", (8.84, -18.0, 62.), ["L_clavicle_jnt"]),
    ("bras_g", "epaule_g", "L_shoulder_jnt", ["L_shoulder_jnt"]),
    ("avantbras_g", "bras_g", "L_elbow_jnt", ["L_elbow_jnt"]),
    ("main_g", "avantbras_g", "L_wrist_jnt", ["L_wrist_jnt"]),
    ("doigts_g", "main_g", "L_hand_jnt", ["L_hand_jnt", "LF_"]),
    ("epaule_d", "dos2", (-8.84, -18.0, 62.), ["R_clavicle_jnt"]),
    ("bras_d", "epaule_d", "R_shoulder_jnt", ["R_shoulder_jnt"]),
    ("avantbras_d", "bras_d", "R_elbow_jnt", ["R_elbow_jnt"]),
    ("main_d", "avantbras_d", "R_wrist_jnt", ["R_wrist_jnt"]),
    ("doigts_d", "main_d", "R_hand_jnt", ["R_hand_jnt", "RF_"]),
    ("cuisse_g", "croupe", "L_hip_jnt", ["L_hip_jnt"]),
    ("jambe_g", "cuisse_g", "L_knee_jnt", ["L_knee_jnt", "l_leg_corrective"]),
    ("pied_g", "jambe_g", "L_ankle_jnt", ["L_ankle_jnt"]),
    ("doigtsa_g", "pied_g", "L_foot_jnt", ["L_foot_jnt", "LB_"]),
    ("cuisse_d", "croupe", "R_hip_jnt", ["R_hip_jnt"]),
    ("jambe_d", "cuisse_d", "R_knee_jnt", ["R_knee_jnt", "r_leg_corrective"]),
    ("pied_d", "jambe_d", "R_ankle_jnt", ["R_ankle_jnt"]),
    ("doigtsa_d", "pied_d", "R_foot_jnt", ["R_foot_jnt", "RB_"]),
]

CHA = [
    ("racine", None, (0, 0, 0), []),
    ("corps", "racine", (-3.0, 0, 13.5), ["j_spine_2_02", "j_spine_2", "j_spine_1"]),
    ("croupe", "corps", (-7.17, 0, 13.79), ["j_hips"]),
    ("queue1", "croupe", "j_tail_1", ["j_tail_1"]),
    ("queue2", "queue1", "j_tail_2", ["j_tail_2"]),
    ("queue3", "queue2", "j_tail_3", ["j_tail_3"]),
    ("queue4", "queue3", "j_tail_4", ["j_tail_4"]),
    ("queue5", "queue4", "j_tail_5", ["j_tail_5"]),
    ("queue6", "queue5", "j_tail_6", ["j_tail_6"]),
    ("dos2", "corps", "j_spine_3", ["j_spine_4", "j_spine_3", "j_chest"]),
    ("cou1", "dos2", "j_neck_base", ["j_neck_base"]),
    ("cou2", "cou1", "j_neck_1", ["j_neck_1"]),
    ("tete", "cou2", "j_head", ["j_head"]),
    ("machoire", "tete", "j_jaw", ["j_jaw", "j_tongue"]),
    ("oreille_g1", "tete", "j_l_ear", ["j_l_ear"]),
    ("oreille_d1", "tete", "j_r_ear", ["j_r_ear"]),
    ("paupiere_g", "tete", "j_l_eye", ["j_l_upper_eyelid"]),
    ("paupiere_d", "tete", "j_r_eye", ["j_r_upper_eyelid"]),
    ("epaule_g", "dos2", "j_l_scap", ["j_l_scap"]),
    ("bras_g", "epaule_g", "j_l_humerous", ["j_l_humerous"]),
    ("avantbras_g", "bras_g", "j_l_elbow", ["j_l_elbow", "j_l_forearm"]),
    ("main_g", "avantbras_g", "j_l_wrist", ["j_l_wrist"]),
    ("doigts_g", "main_g", "j_l_palm", ["j_l_palm", "j_l_finger"]),
    ("epaule_d", "dos2", "j_r_scap", ["j_r_scap"]),
    ("bras_d", "epaule_d", "j_r_humerous", ["j_r_humerous"]),
    ("avantbras_d", "bras_d", "j_r_elbow", ["j_r_elbow", "j_r_forearm"]),
    ("main_d", "avantbras_d", "j_r_wrist", ["j_r_wrist"]),
    ("doigts_d", "main_d", "j_r_palm", ["j_r_palm", "j_r_finger"]),
    ("cuisse_g", "croupe", "j_l_femur", ["j_l_femur"]),
    ("jambe_g", "cuisse_g", "j_l_knee", ["j_l_knee"]),
    ("pied_g", "jambe_g", "j_l_ankle", ["j_l_ankle"]),
    ("doigtsa_g", "pied_g", "j_l_ball", ["j_l_ball", "j_l_toe"]),
    ("cuisse_d", "croupe", "j_r_femur", ["j_r_femur"]),
    ("jambe_d", "cuisse_d", "j_r_knee", ["j_r_knee"]),
    ("pied_d", "jambe_d", "j_r_ankle", ["j_r_ankle"]),
    ("doigtsa_d", "pied_d", "j_r_ball", ["j_r_ball", "j_r_toe"]),
]

PIG = [
    ("racine", None, (0, 0, 0), []),
    ("corps", "racine", (0, .03, .27), ["Chicken_ROOT"]),
    ("queue1", "corps", (0, .16, .235), ["Chicken_Tail_01_01"]),
    ("queue2", "queue1", (0, .29, .19), ["Chicken_Tail_01_02", "Chicken_Tail_01_03"]),
    ("poitrine", "corps", (0, -.04, .27), ["Chicken_Chest_01_02", "Chicken_Chest_01_01"]),
    ("cou1", "poitrine", (0, -.10, .39), ["Chicken_Chest_01_03"]),
    ("cou2", "cou1", (0, -.12, .45), ["Chicken_Neck_01_01"]),
    ("cou3", "cou2", (0, -.13, .51), ["Chicken_Neck_01_02"]),
    ("tete", "cou3", (0, -.145, .56), ["Chicken_Neck_01_03", "Chicken_Head"]),
    ("cuisse_g", "corps", (.055, .03, .20), ["Chicken_l_Leg_Hip"]),
    ("tarse_g", "cuisse_g", (.05, .042, .095), ["Chicken_l_Leg_Knee"]),
    ("doigts_g", "tarse_g", (.05, .015, .022), ["Chicken_l_Leg_Ankle", "Chicken_l_Toe"]),
    ("cuisse_d", "corps", (-.055, .03, .20), ["Chicken_r_Leg_Hip"]),
    ("tarse_d", "cuisse_d", (-.05, .042, .095), ["Chicken_r_Leg_Knee"]),
    ("doigts_d", "tarse_d", (-.05, .015, .022), ["Chicken_r_Leg_Ankle", "Chicken_r_Toe"]),
    ("aile_g1", "corps", (.085, -.045, .385), []),
    ("aile_g2", "aile_g1", (.285, -.075, .385), []),
    ("aile_g3", "aile_g2", (.47, -.105, .385), []),
    ("aile_d1", "corps", (-.085, -.045, .385), []),
    ("aile_d2", "aile_d1", (-.285, -.075, .385), []),
    ("aile_d3", "aile_d2", (-.47, -.105, .385), []),
]

MOU = [
    ("racine", None, (0, 0, 0), []),
    ("corps", "racine", (.49, 0, .13), ["Bn-Back-2", "Bn-Back-1"]),
    ("queue1", "corps", (.66, 0, .11), ["Bn-Tail"]),
    ("cou1", "corps", (.30, 0, .13), ["Bn-Back-3"]),
    ("cou2", "cou1", (.20, 0, .13), ["Bn-Neck"]),
    ("tete", "cou2", (.115, 0, .11), ["Bn-Head"]),
    ("aile_g1", "corps", (.24, -.07, .12), ["Bn-L-Wing-1"]),
    ("aile_g2", "aile_g1", (.17, -.37, .15), ["Bn-L-Wing-2"]),
    ("aile_g3", "aile_g2", (.25, -.61, .15), ["Bn-L-Wing-3"]),
    ("aile_g4", "aile_g3", (.32, -.83, .15), ["Bn-L-Wing-4"]),
    ("aile_d1", "corps", (.24, .07, .11), ["Bn-R-Wing-1"]),
    ("aile_d2", "aile_d1", (.17, .38, .13), ["Bn-R-Wing-2"]),
    ("aile_d3", "aile_d2", (.25, .61, .12), ["Bn-R-Wing-3"]),
    ("aile_d4", "aile_d3", (.32, .83, .11), ["Bn-R-Wing-4"]),
    ("repliee_g", "corps", (.30, -.06, .15), []),
    ("repliee_d", "corps", (.30, .06, .15), []),
    ("patte_g", "corps", (.50, -.045, .05), []),
    ("doigts_g", "patte_g", (.50, -.045, -.13), []),
    ("patte_d", "corps", (.50, .045, .05), []),
    ("doigts_d", "patte_d", (.50, .045, -.13), []),
]

SQUELETTES = {"labrador": LAB, "shiba": SHI, "chat": CHA, "pigeon": PIG, "mouette": MOU}
ECHELLE = {"labrador": .257, "shiba": .0064, "chat": .0158, "pigeon": .385, "mouette": .56}
TOURNE = {"labrador": 0., "shiba": 0., "chat": -90., "pigeon": 0., "mouette": 90.}
# maillages d'origine écartés : poils de museau du labrador (5 590 triangles, plaqués, sans poids)
ECARTES = {"labrador": ("Object_18",)}
MATIERES = {"chat": {"Material_81": "corps", "Material_105": "corps", "Material_93": "moustaches"}}
BUDGET = {"labrador": 26000}                    # triangles du niveau 0 (Unreal fait les suivants)


class Modele:
    """Maillage au repos, poids réduits, squelette. V (n, 3) ; F liste de (indices, uv, matière) ; W (n, os)."""

    def __init__(self, espece):
        self.espece = espece
        self.os = [l[0] for l in SQUELETTES[espece]]
        self.parent = {l[0]: l[1] for l in SQUELETTES[espece]}
        self.J = {}
        self.sources = {}
        self.originaux = {}                 # nom de l'action -> liste de poses à IPS images par seconde

    def enfants(self, o):
        return [x for x in self.os if self.parent[x] == o]

    # -------------------------------------------------- cinématique directe
    def pose(self, loc=None, corps=None, rcorps=None, ech=None, rglob=None):
        """loc : os -> rotation relative au parent ; corps, rcorps : position et rotation du corps ; rglob : rotations globales imposées."""
        loc, ech, rglob = loc or {}, ech or {}, rglob or {}
        R, P, S, G = {"racine": np.eye(3)}, {"racine": np.zeros(3)}, {"racine": 1.}, {"racine": 1.}
        for o in self.os[1:]:
            p = self.parent[o]
            P[o] = P[p] + G[p] * (R[p] @ (self.J[o] - self.J[p]))
            if o == "corps":
                if corps is not None:
                    P[o] = np.asarray(corps, float)
                R[o] = rcorps if rcorps is not None else np.eye(3)
            elif o in rglob:
                R[o] = rglob[o]
            else:
                R[o] = R[p] @ loc[o] if o in loc else R[p]
            S[o] = ech.get(o, 1.)
            G[o] = G[p] * S[o]
        return {"R": R, "P": P, "S": S, "G": G}

    def suite(self, pose, depuis):
        """Recalcule les descendants de `depuis` (rotations globales gardées telles qu'écrites dans pose["R"], positions refaites)."""
        for o in self.os[self.os.index(depuis) + 1:]:
            p = self.parent[o]
            if self.sous(o, depuis):
                pose["P"][o] = pose["P"][p] + pose["G"][p] * (pose["R"][p] @ (self.J[o] - self.J[p]))

    def sous(self, o, a):
        while o is not None:
            if o == a:
                return True
            o = self.parent[o]
        return False

    def locaux(self, pose):
        return {o: pose["R"][self.parent[o]].T @ pose["R"][o] for o in self.os[1:]}

    def membre(self, pose, chaine, cible, r3, r4, plie):
        """Patte de quatre os : (haut, bas, main, doigts). La main reçoit la rotation globale r3, les doigts r4, l'articulation des doigts
        est à `cible` ; haut et bas par cinématique inverse, pli vers `plie` (vecteur)."""
        a, b, c, d = chaine
        J, P, R = self.J, pose["P"], pose["R"]
        R[c], R[d] = r3, r4
        cib = np.asarray(cible, float)
        C = cib - r3 @ (J[d] - J[c])
        A = P[a]
        l1, l2 = np.linalg.norm(J[b] - J[a]), np.linalg.norm(J[c] - J[b])
        v = C - A
        L = np.linalg.norm(v)
        lim = (l1 + l2) * .9985
        if L > lim:                                       # hors de portée : la main s'approche du but sans étirer la patte
            C = A + v / L * lim
            v = C - A
            L = lim
        L = max(L, abs(l1 - l2) * 1.02)
        x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
        h = math.sqrt(max(0., l1 * l1 - x * x))
        e = v / np.linalg.norm(v)
        pl = np.asarray(plie, float)
        n = pl - (pl @ e) * e
        n /= np.linalg.norm(n)
        B = A + e * x + n * h
        # normale du plan de flexion, au repos et maintenant
        nr = np.cross(J[c] - J[a], J[b] - J[a])
        nr = np.array((1., 0, 0)) * (1 if nr[0] >= 0 else -1) if np.linalg.norm(nr) < 1e-9 else nr
        nm = np.cross(e, n)
        if nm @ nr < 0:
            nr = -nr
        R[a] = repere(B - A, nm) @ repere(J[b] - J[a], nr).T
        R[b] = repere(C - B, nm) @ repere(J[c] - J[b], nr).T
        P[b], P[c], P[d] = B, C, C + r3 @ (J[d] - J[c])
        return pose

    def points(self, pose):
        """Sommets déformés par la pose (contrôles)."""
        res = np.zeros_like(self.V)
        for i, o in enumerate(self.os):
            w = self.W[:, i]
            k = w > 1e-5
            if k.any():
                res[k] += w[k, None] * ((self.V[k] - self.J[o]) @ (pose["R"][o].T * pose["G"][o]) + pose["P"][o])
        return res


# ------------------------------------------------------------------ lecture des modèles
def _glb(espece):
    import bpy
    avant = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / FICHIERS[espece]))
    objs = [o for o in bpy.data.objects if o not in avant]
    for o in list(objs):
        if o.name.startswith("Icosphere"):
            objs.remove(o)
            bpy.data.objects.remove(o)
    return objs


def _trouve(noms, motif):
    """Os d'origine dont le nom est `motif` ou commence par lui (nom exact d'abord)."""
    ex = [n for n in noms if n == motif]
    if ex:
        return ex
    res = [n for n in noms if n.startswith(motif)]
    return [n for n in res if "_end_" not in n] or res


def charge(espece, originaux=None):
    """Lit le GLB et rend un `Modele`. originaux : {nom : (filtre de l'action, première image, dernière image)} à échantillonner."""
    import bpy
    from mathutils import Matrix
    M = Modele(espece)
    objs = _glb(espece)
    arm = next(o for o in objs if o.type == "ARMATURE")
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    ech, rz_ = ECHELLE[espece], rz(rad(TOURNE[espece]))
    Mw = np.array(arm.matrix_world)
    noms = [b.name for b in arm.data.bones]
    tete = {b.name: (Mw @ np.append(np.array(b.head_local), 1.))[:3] for b in arm.data.bones}
    # ---- articulations et affectation des os d'origine
    vers, pris = {}, {}
    for nom, par, art, src in SQUELETTES[espece]:
        lst = []
        for s in src:
            lst += [n for n in _trouve(noms, s) if n not in lst]
        M.sources[nom] = lst
        for n in lst:
            pris[n] = nom
        if isinstance(art, str):
            art = tete[_trouve(noms, art)[0]]
        M.J[nom] = np.array(art, float)
    par0 = {b.name: b.parent.name if b.parent else None for b in arm.data.bones}
    for n in noms:                                        # les autres os d'origine suivent leur plus proche ancêtre retenu
        q = n
        while q is not None and q not in pris:
            q = par0[q]
        vers[n] = pris.get(q, "corps")
    if espece in ("shiba", "chat", "pigeon", "mouette"):  # os de droite exactement opposés à ceux de gauche
        for nom in M.os:
            if nom.endswith("_d") or nom[:-1].endswith("_d"):
                g = nom.replace("_d", "_g")
                cote = np.array((-1., 1, 1)) if espece not in ("chat", "mouette") else np.array((1., -1, 1))
                m = (M.J[g] + M.J[nom] * cote) / 2
                M.J[g], M.J[nom] = m, m * cote
    # ---- maillages
    V, W, F, base = [], [], [], 0
    for o in objs:
        if o.type != "MESH" or o.name in ECARTES.get(espece, ()):
            continue
        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, "f")
        (me.shape_keys.key_blocks[0].data if me.shape_keys else me.vertices).foreach_get("co", co)
        mw = np.array(o.matrix_world)
        co = co.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
        w = np.zeros((n, len(M.os)))
        col = {g.index: M.os.index(vers.get(g.name, "corps")) for g in o.vertex_groups}
        for v in me.vertices:
            for g in v.groups:
                w[v.index, col[g.group]] += g.weight
        V.append(co)
        W.append(w)
        uv = me.uv_layers[0].data
        noms_m = [m.name for m in me.materials]
        t = MATIERES.get(espece, {})
        for p in me.polygons:
            F.append(([base + i for i in p.vertices], [tuple(uv[l].uv) for l in p.loop_indices], t.get(noms_m[p.material_index], "corps")))
        base += n
    M.V, M.W, M.F = np.concatenate(V).astype(float), np.concatenate(W), F
    _soude(M)
    if espece == "chat":                                 # touffes de poil noir en cartes, collées aux joues : une tache sur les robes claires (les moustaches restent)
        M.F = [f for f in M.F if not (f[2] == "moustaches" and max(u[0] for u in f[1]) < .5)]
    if espece == "labrador":
        _poids_labrador(M)
    M.W[M.W.sum(1) < 1e-6, M.os.index("corps")] = 1.
    M.W /= M.W.sum(1, keepdims=True)
    # ---- mouvements d'origine
    acts = {a.name: a for a in bpy.data.actions}
    for nom, (filtre, t0, t1) in (originaux or {}).items():
        a = next(x for k, x in acts.items() if filtre in k)
        arm.data.pose_position = "POSE"
        arm.animation_data_create()
        arm.animation_data.action = a
        arm.animation_data.action_slot = a.slots[0]
        sc = bpy.context.scene
        nb = max(2, int(round((t1 - t0) / 24. * IPS)))
        poses = []
        inv = {n: np.linalg.inv(Mw @ np.array(arm.data.bones[n].matrix_local)) for n in noms}
        for i in range(nb):
            t = t0 + (t1 - t0) * i / nb                   # (dernière image = première : non répétée ici)
            sc.frame_set(int(math.floor(t)), subframe=t - math.floor(t))
            D = {}
            for o in M.os:
                src = M.sources[o]
                if src:
                    D[o] = Mw @ np.array(arm.pose.bones[src[0]].matrix) @ inv[src[0]]
            poses.append(D)
        M.originaux[nom] = poses
    # ---- repère commun : mètres, vers -y, entre les pattes
    M.V = M.V @ rz_.T * ech
    for o in M.os:
        M.J[o] = rz_ @ M.J[o] * ech
    pieds = [o for o in M.os if o.startswith("doigts")]
    dy = np.mean([M.J[o][1] for o in pieds]) if pieds else 0.
    dz = 0.
    if espece == "mouette":
        dz = M.J["doigts_g"][2] - .008
    dep = np.array((0, dy, dz))
    M.V -= dep
    for o in M.os[1:]:
        M.J[o] = M.J[o] - dep
    for nom, poses in M.originaux.items():
        res = []
        for D in poses:
            R, P, S, G = {"racine": np.eye(3)}, {"racine": np.zeros(3)}, {}, {}
            for o in M.os[1:]:
                p = M.parent[o]
                if o in D:
                    A = D[o]
                    R[o] = rz_ @ orthonormee(A[:3, :3]) @ rz_.T
                    j = rz_.T @ ((M.J[o] + dep) / ech)    # articulation dans l'original
                    P[o] = rz_ @ (A[:3, :3] @ j + A[:3, 3]) * ech - dep
                else:
                    R[o] = R[p]
                    P[o] = P[p] + R[p] @ (M.J[o] - M.J[p])
            for o in M.os:
                S[o] = G[o] = 1.
            res.append({"R": R, "P": P, "S": S, "G": G})
        M.originaux[nom] = res
    for o in objs:
        bpy.data.objects.remove(o)
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    return M


def _soude(M):
    """Réunit les sommets doublés aux coutures de la texture (sinon l'ombrage y montre un trait et la décimation y ouvre des fentes)."""
    q = np.round(M.V / (np.ptp(M.V) * 2e-5)).astype(np.int64)
    _, prem, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    W = np.zeros((len(prem), M.W.shape[1]))
    np.add.at(W, inv, M.W)
    M.V, M.W = M.V[prem], W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    F = []
    for f, uv, m in M.F:
        g = [int(inv[i]) for i in f]
        if len(set(g)) == len(g):
            F.append((g, uv, m))
    M.F = F


def _adoucit(M, zone, os_, n):
    """Moyenne les poids de proche en proche, sur les sommets de `zone` et entre les os `os_`."""
    ar = np.array(sorted({(min(a, b), max(a, b)) for f, _, _ in M.F for a, b in zip(f, f[1:] + f[:1])}))
    nb = np.zeros(len(M.V))
    np.add.at(nb, ar[:, 0], 1)
    np.add.at(nb, ar[:, 1], 1)
    c = [M.os.index(o) for o in os_]
    tot = M.W[:, c].sum(1)
    k = zone & (tot > .98)
    for _ in range(n):
        S = np.zeros((len(M.V), len(c)))
        np.add.at(S, ar[:, 0], M.W[ar[:, 1]][:, c])
        np.add.at(S, ar[:, 1], M.W[ar[:, 0]][:, c])
        S /= np.maximum(nb, 1)[:, None]
        M.W[np.ix_(k, c)] = .5 * M.W[np.ix_(k, c)] + .5 * S[k]


def _poids_labrador(M):
    """Genoux et poignets absents de l'original ; coussinets arrière, sans côté dans l'original, rendus à leur patte."""
    i = M.os.index
    V, W = M.V, M.W
    bas = (V[:, 2] < .1) & (V[:, 1] > .85) & (V[:, 1] < 1.1) & (W[:, i("corps")] > .5)
    for c, s in (("g", 1), ("d", -1)):
        k = bas & (V[:, 0] * s > 0)
        W[k] = 0.
        W[k, i("doigtsa_" + c)] = 1.
        # genou : la moitié haute de « BackUpperLeg » va à la cuisse ; le plan passe par le genou, selon la bissectrice
        ho, ge, ja = M.J["cuisse_" + c], M.J["jambe_" + c], M.J["pied_" + c]
        n = (ge - ho) / np.linalg.norm(ge - ho) + (ja - ge) / np.linalg.norm(ja - ge)
        n /= np.linalg.norm(n)
        d = (V - ge) @ n
        u = np.clip(d / .34 + .5, 0, 1)
        u = u * u * (3 - 2 * u)
        w = W[:, i("jambe_" + c)].copy()
        W[:, i("jambe_" + c)] = w * u
        W[:, i("cuisse_" + c)] += w * (1 - u)
        # poignet : sous z = 0,44, « FrontLowerLeg » va à la main
        u = np.clip((M.J["main_" + c][2] - V[:, 2]) / .16 + .5, 0, 1)
        u = u * u * (3 - 2 * u)
        w = W[:, i("avantbras_" + c)].copy()
        W[:, i("avantbras_" + c)] = w * (1 - u)
        W[:, i("main_" + c)] += w * u
    W[W.sum(1) < 1e-6, i("corps")] = 1.
    W /= W.sum(1, keepdims=True)
    pat = [f"{o}_{c}" for o in ("cuisse", "jambe", "bras", "avantbras", "epaule") for c in "gd"]
    _adoucit(M, V[:, 2] > .95, ["corps", "croupe", "dos2", "cou1", "queue1", *pat], 24)


# ------------------------------------------------------------------ plumes ajoutées (ailes ouvertes du pigeon, ailes repliées et pattes de la mouette)
def _ajoute(M, V, F, poids, matiere):
    """V (n, 3) en repère commun ; F : (indices, uv) ; poids : fonction (indice) -> {os: poids}."""
    b = len(M.V)
    W = np.zeros((len(V), len(M.os)))
    for k in range(len(V)):
        for o, w in poids(k).items():
            W[k, M.os.index(o)] = w
    M.V = np.concatenate((M.V, np.array(V, float)))
    M.W = np.concatenate((M.W, W))
    for f, uv in F:
        M.F.append(([b + i for i in f], uv, matiere))


def ailes_pigeon(M):
    """Ailes ouvertes : couvertures, rémiges secondaires puis primaires, une plume = une lame légèrement creusée. Cachées (échelle 0,01) au sol.
    Texture `plumes` (robes) : u = envergure (0 épaule, 1 bout), v = corde (0 bord d'attaque, 1 bord de fuite) ; moitié basse : dessous."""
    for c, s in (("g", 1), ("d", -1)):
        j1, j2, j3 = (M.J[f"aile_{c}{k}"] for k in (1, 2, 3))
        bout = j3 + np.array((s * .115, .035, 0))
        E = abs(bout[0] - j1[0])

        def axe(u):                                       # point du bras (bord d'attaque) à la fraction u d'envergure
            x = abs(j1[0]) + u * E
            pts = [j1, j2, j3, bout]
            for a, b in zip(pts, pts[1:]):
                if x <= abs(b[0]) + 1e-9:
                    t = (x - abs(a[0])) / (abs(b[0]) - abs(a[0]))
                    return a + (b - a) * t
            return bout

        def os_de(u):
            x = abs(j1[0]) + u * E
            w1 = 1 - lisse((x - abs(j2[0])) / .03 + .5)
            w3 = lisse((x - abs(j3[0])) / .03 + .5)
            return {f"aile_{c}1": w1, f"aile_{c}2": max(0., 1 - w1 - w3), f"aile_{c}3": w3}
        V, F, P = [], [], []

        def grille(pt, nu, nv, uvf, ref):
            for face in (0, 1):                           # dessus, puis dessous
                b = len(V)
                for i in range(nu + 1):
                    for j in range(nv + 1):
                        p, r = pt(i / nu, j / nv), ref(i / nu, j / nv)
                        V.append(p + np.array((0, 0, -.0014 * face)))
                        P.append(os_de(r))
                for i in range(nu):
                    for j in range(nv):
                        q = [b + i * (nv + 1) + j, b + (i + 1) * (nv + 1) + j, b + (i + 1) * (nv + 1) + j + 1, b + i * (nv + 1) + j + 1]
                        cs = [(i / nu, j / nv), ((i + 1) / nu, j / nv), ((i + 1) / nu, (j + 1) / nv), (i / nu, (j + 1) / nv)]
                        uv = [uvf(*x) for x in cs]
                        uv = [(a, .5 + v / 2) if face == 0 else (a, v / 2) for a, v in uv]
                        if (s > 0) == (face == 0):
                            q, uv = q[::-1], uv[::-1]
                        F.append((q, uv))
        # rémiges : 9 primaires au bout, 11 secondaires ; elles s'ouvrent en éventail vers le bout
        n = 20
        for k in range(n):
            u0 = .06 + .93 * k / (n - 1)
            prim = max(0., (u0 - .60) / .40)
            ang = math.radians(4 + 74 * prim ** 1.25)     # 0 : vers l'arrière ; 90 : vers le bout
            L = .150 + .020 * math.sin(math.pi * min(1, u0 / .6)) + .075 * prim ** .8 - .03 * max(0, prim - .8) / .2
            larg = .030 if prim <= 0 else .024
            o = axe(u0) + np.array((0, .012, .004 - .0007 * k))
            d = np.array((s * math.sin(ang), math.cos(ang), 0))
            t = np.array((s * math.cos(ang), -math.sin(ang), 0))

            def pt(a, b, o=o, d=d, t=t, L=L, larg=larg):
                l = larg * (1 - .55 * max(0, (b - .72) / .28) ** 2.2)
                return o + d * (b * L) + t * ((a - .5) * l) + np.array((0, 0, -.010 * b * b + .0022 * math.cos((a - .5) * 3)))
            grille(pt, 2, 5, lambda a, b, u0=u0, larg=larg: (min(.995, max(.005, u0 + (a - .5) * larg / E * .8)), .30 + .69 * b), lambda a, b, u0=u0: u0)
        # couvertures : peau épaisse le long du bras, qui recouvre la base des rémiges

        def cv(a, b):
            q = axe(a)
            corde = .105 * (1 - .62 * a ** 1.6)
            ep = .010 * (1 - a * .6)
            return q + np.array((0, -.014 + b * corde, .012 * (1 - a * .5) * math.sin(math.pi * min(1, .25 + b * .75)) + ep * .3))
        grille(cv, 12, 5, lambda a, b: (min(.995, .005 + .99 * a), .01 + .45 * b), lambda a, b: a)
        _ajoute(M, V, F, lambda k, P=P: P[k], "plumes")


def collier(M):
    """Sangle ajustée au cou d'un chien, avec son anneau ; elle suit la peau (poids des sommets voisins). Rend le point d'attache de la laisse."""
    J = M.J
    d = J["cou2"] - J["cou1"]
    d = d / np.linalg.norm(d)
    C = J["cou1"] + (J["cou2"] - J["cou1"]) * (.62 if M.espece == "labrador" else .45)
    e1 = np.array((1., 0, 0))
    e2 = np.cross(d, e1)                                  # vers la gorge ou la nuque selon le sens
    if e2[2] < 0:
        e2 = -e2
    larg, ep, n = .024, .0045, 40
    co = [M.os.index(o) for o in ("cou1", "cou2", "dos2", "tete", "corps")]
    ok = (M.W[:, co].sum(1) > .6) & np.array([True] * len(M.V))
    vu = np.zeros(len(M.V), bool)
    for f, _, m in M.F:
        if m == "corps":
            vu[f] = True
    ok &= vu
    R = M.V - C
    t = R @ d
    bande = ok & (np.abs(t) < .05) & (np.linalg.norm(R, axis=1) < .22)
    ang, ray, tt = np.arctan2(R[bande] @ e2, R[bande] @ e1), np.hypot(R[bande] @ e1, R[bande] @ e2), t[bande]
    prof = np.zeros((2, n))
    for b in range(2):
        for k in range(n):
            a = 2 * math.pi * k / n
            da = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
            w = np.exp(-(da / .16) ** 2 - ((tt - (b - .5) * larg) / .012) ** 2)
            prof[b, k] = (w * ray).sum() / max(w.sum(), 1e-9) if w.sum() > 1e-4 else np.nan
    m = np.nanmean(prof, 0)
    m = np.where(np.isnan(m), np.nanmean(m), m)
    prof = np.where(np.isnan(prof), m, prof)
    for _ in range(2):
        prof = .5 * prof + .25 * (np.roll(prof, 1, 1) + np.roll(prof, -1, 1))
    pt = lambda b, k, e: C + d * (b - .5) * larg + (e1 * math.cos(2 * math.pi * k / n) + e2 * math.sin(2 * math.pi * k / n)) * (prof[b, k % n] + e)
    V, F = [], []
    for k in range(n):
        V += [pt(0, k, -.004), pt(0, k, ep), pt(1, k, ep), pt(1, k, -.004)]
    for k in range(n):
        a, b = 4 * k, 4 * ((k + 1) % n)
        for i in range(3):
            q = [a + i, b + i, b + i + 1, a + i + 1]
            F.append((q, [(k / n, i / 3), ((k + 1) / n, i / 3), ((k + 1) / n, (i + 1) / 3), (k / n, (i + 1) / 3)]))
    # sens des faces : vers l'extérieur
    A = np.array(V)
    q = F[1][0]
    nm = np.cross(A[q[1]] - A[q[0]], A[q[2]] - A[q[1]])
    if nm @ (A[q].mean(0) - C) < 0:
        F = [(q[::-1], uv[::-1]) for q, uv in F]
    # anneau sur la nuque : c'est là que se prend la laisse
    kn = n // 4
    base = (pt(0, kn, ep) + pt(1, kn, ep)) / 2
    cen, i0 = base + e2 * .011, len(V)
    nr, ns = 14, 5
    for i in range(nr):
        a = 2 * math.pi * i / nr
        r_ = e1 * math.cos(a) + e2 * math.sin(a)
        for j in range(ns):
            b = 2 * math.pi * j / ns
            V.append(cen + r_ * (.0105 + .0018 * math.cos(b)) + d * .0018 * math.sin(b))
    for i in range(nr):
        for j in range(ns):
            F.append(([i0 + i * ns + j, i0 + i * ns + (j + 1) % ns, i0 + (i + 1) % nr * ns + (j + 1) % ns, i0 + (i + 1) % nr * ns + j], [(.5, .99)] * 4))
    src = np.nonzero(ok)[0]
    def poids(k):
        dd = ((M.V[src] - (V[k] if k < i0 else base)) ** 2).sum(1)
        i = np.argsort(dd)[:6]
        w = np.exp(-dd[i] / .0004) + 1e-9
        p = (M.W[src[i]] * w[:, None]).sum(0) / w.sum()
        return {o: float(p[j]) for j, o in enumerate(M.os) if p[j] > .004}
    P = [poids(k) for k in range(len(V))]
    _ajoute(M, V, F, lambda k: P[k], "collier")
    M.attache = ("cou2" if P[i0].get("cou2", 0) > P[i0].get("cou1", 0) else "cou1", cen + e2 * .008)


def posee_mouette(M):
    """Ailes repliées (deux coques le long du corps, pointes noires croisées sur la queue) et pattes : visibles seulement posée."""
    J = M.J
    for c, s in (("g", 1), ("d", -1)):
        V, F = [], []
        nu, nv = 14, 7
        y0, y1 = J["corps"][1] - .155, J["corps"][1] + .30
        z0 = J["corps"][2]
        for i in range(nu + 1):
            u = i / nu
            y = y0 + (y1 - y0) * u
            h = .070 * math.sin(math.pi * min(1., .10 + .62 * u ** .7)) * (1 - .80 * u ** 3) + .004       # hauteur de l'aile sur le flanc
            for j in range(nv + 1):
                v = j / nv
                a = math.radians(78 - 128 * v)                                         # du dos vers le flanc
                r = .055 * (1 - .72 * u ** 2.2) * min(1., .55 + 3.2 * u)
                x = s * (max(.004, r * 1.02 * math.cos(a)) - .012 * u ** 3)
                z = z0 + .004 + .012 * math.sin(math.pi * u) + h * math.sin(a) * .92 - .012 * u
                V.append((x, y, z))
        for i in range(nu):
            for j in range(nv):
                q = [i * (nv + 1) + j, (i + 1) * (nv + 1) + j, (i + 1) * (nv + 1) + j + 1, i * (nv + 1) + j + 1]
                uv = [(i / nu, 1 - j / nv * .5), ((i + 1) / nu, 1 - j / nv * .5), ((i + 1) / nu, 1 - (j + 1) / nv * .5), (i / nu, 1 - (j + 1) / nv * .5)]
                if s < 0:
                    q, uv = q[::-1], uv[::-1]
                F.append((q, uv))
        _ajoute(M, V, F, lambda k, c=c: {"repliee_" + c: 1.}, "plumes")
        # patte : tarse et trois doigts palmés
        V, F, P = [], [], []
        a, b = J["patte_" + c] + np.array((0, 0, .02)), J["doigts_" + c]

        def tube(p, q, r0, r1, o0, o1):
            i0 = len(V)
            d = (q - p) / np.linalg.norm(q - p)
            e1 = np.cross(d, (1., 0, .01))
            e1 /= np.linalg.norm(e1)
            e2 = np.cross(d, e1)
            for pt, r, o in ((p, r0, o0), ((p + q) / 2, (r0 + r1) * .46, o0), (q, r1, o1)):
                for k in range(6):
                    t = k * math.pi / 3
                    V.append(tuple(pt + (e1 * math.cos(t) + e2 * math.sin(t)) * r))
                    P.append({o: 1.})
            for l in range(2):
                for k in range(6):
                    k2 = (k + 1) % 6
                    F.append(([i0 + l * 6 + k, i0 + l * 6 + k2, i0 + (l + 1) * 6 + k2, i0 + (l + 1) * 6 + k], [(.05 + .1 * k / 6, .03)] * 4))
        tube(a, b, .0065, .0038, "patte_" + c, "doigts_" + c)
        i0 = len(V)
        pal = [b + np.array((0, .004, .002)), b + np.array((s * .020, -.036, -.005)), b + np.array((s * .010, -.036, -.005)), b + np.array((0, -.046, -.005)),
               b + np.array((-s * .010, -.036, -.005)), b + np.array((-s * .017, -.034, -.005))]
        for e in (0., -.0025):
            for q in pal:
                V.append(tuple(q + np.array((0, 0, e))))
                P.append({"doigts_" + c: 1.})
        for k in range(1, 5):
            for f in ([i0, i0 + k, i0 + k + 1], [i0 + 6, i0 + 6 + k + 1, i0 + 6 + k]):
                F.append((f if s > 0 else f[::-1], [(.08, .03)] * 3))
        for q in (pal[1], pal[3], pal[5]):
            tube(b, q, .0034, .0018, "doigts_" + c, "doigts_" + c)
        _ajoute(M, V, F, lambda k, P=P: P[k], "plumes")


# ------------------------------------------------------------------ clips : outils
class Clip:
    def __init__(self, nom, poses, boucle=True, vitesse=0., note=""):
        self.nom, self.poses, self.boucle, self.vitesse, self.note = nom, poses, boucle, vitesse, note

    @property
    def duree(self):
        return len(self.poses) / IPS if self.boucle else (len(self.poses) - 1) / IPS


def boucle(T, f):
    """Images d'une boucle de T secondes : f(u), u de 0 (compris) à 1 (exclu)."""
    n = max(4, int(round(T * IPS)))
    return [f(i / n) for i in range(n)]


def onde(u, k=1, ph=0.):
    return math.sin(2 * math.pi * (k * u + ph))


def bruit(u, graine, n=3):
    """Somme de quelques ondes entières : hasard doux et bouclé, entre -1 et 1."""
    r = np.random.default_rng(graine)
    return sum(math.sin(2 * math.pi * ((k + 1) * u + r.random())) * r.uniform(.4, 1) / (k + 1) for k in range(n)) / 1.4


PATTES = {"ag": ("bras_g", "avantbras_g", "main_g", "doigts_g"), "ad": ("bras_d", "avantbras_d", "main_d", "doigts_d"),
          "pg": ("cuisse_g", "jambe_g", "pied_g", "doigtsa_g"), "pd": ("cuisse_d", "jambe_d", "pied_d", "doigtsa_d")}
ARRIERE, AVANT = np.array((0, 1., 0)), np.array((0, -1., 0))


def pli(k):
    return ARRIERE if k[0] == "a" else AVANT


def pose_pattes(M, pose, cibles, r3=None, r4=None):
    """Pattes posées : cibles {patte: position de l'articulation des doigts}, r3 / r4 {patte: rotation globale}."""
    for k, ch in PATTES.items():
        c = cibles.get(k, M.J[ch[3]])
        M.membre(pose, ch, c, (r3 or {}).get(k, np.eye(3)), (r4 or {}).get(k, np.eye(3)), pli(k))
    return pose


def epaules(M, pose, ang):
    """Rotation des omoplates (degrés, + vers l'arrière) avant la pose des pattes avant."""
    for c in "gd":
        o = "epaule_" + c
        pose["R"][o] = pose["R"]["dos2"] @ rx(rad(ang.get(c, 0.)))
        M.suite(pose, o)


def visage(M, loc, u, halete=0., cligne=(), graine=1, oreilles=1.):
    """Mâchoire, langue, oreilles, paupières (rotations relatives)."""
    if halete:
        w = .5 + .5 * math.sin(2 * math.pi * halete * u)
        loc["machoire"] = rot(tangage=-(13. + 4. * w))
        if "langue1" in M.os:
            loc["langue1"] = rot(tangage=-4 + 5 * w)
            loc["langue2"] = rot(tangage=-16 - 10 * w)
    for c, s in (("g", 1), ("d", -1)):
        if "oreille_" + c + "1" in M.os:
            loc["oreille_" + c + "1"] = rot(lacet=s * 7 * oreilles * max(0, bruit(u, graine + s, 4)), roulis=s * 3 * oreilles * bruit(u, graine + 5 + s, 4))
        if "paupiere_" + c in M.os:
            f = max((max(0., 1 - abs(u - t) / d) for t, d in cligne), default=0.)
            loc["paupiere_" + c] = rx(rad((62 if M.espece == "chat" else 40) * lisse(f * 1.6)))


def rq(la, ta):
    """Os de queue : relevé de `ta` degrés (+ vers le haut), puis tourné de `la` degrés dans le plan ainsi obtenu."""
    return rx(rad(ta)) @ rz(rad(la))


def queue(M, loc, f):
    """f(k, n) -> (lacet, relevé) de l'os de queue k (1..n)."""
    n = sum(o.startswith("queue") for o in M.os)
    for k in range(1, n + 1):
        loc[f"queue{k}"] = rq(*f(k, n))


# ------------------------------------------------------------------ quadrupèdes : allures
ALLURES = {
    # T : durée du cycle (s) ; v : vitesse (m/s) ; appui : part du cycle au sol ; phases ; leve : hauteur du pas ; bond : oscillation du corps
    ("labrador", "marche"): dict(v=1.25, T=.72, appui=.62, ph=dict(pg=0., ag=.25, pd=.5, ad=.75), leve=.060, bond=.008, main=52, pied=26, tete=2.0, cou=0.),
    ("labrador", "trot"): dict(v=2.3, T=.50, appui=.44, ph=dict(pg=0., ad=.0, pd=.5, ag=.5), leve=.085, bond=.016, main=70, pied=40, tete=1.2, cou=4.),
    ("labrador", "marche_flaire"): dict(v=.80, T=.86, appui=.67, ph=dict(pg=0., ag=.25, pd=.5, ad=.75), leve=.045, bond=.005, main=45, pied=22, tete=1.5, cou=-1.),
    ("shiba", "marche"): dict(v=1.20, T=.54, appui=.58, ph=dict(pg=0., ag=.22, pd=.5, ad=.72), leve=.046, bond=.006, main=55, pied=28, tete=2.0, cou=0.),
    ("shiba", "trot"): dict(v=2.1, T=.42, appui=.43, ph=dict(pg=0., ad=.0, pd=.5, ag=.5), leve=.062, bond=.012, main=70, pied=42, tete=1.2, cou=4.),
    ("shiba", "marche_flaire"): dict(v=.70, T=.70, appui=.66, ph=dict(pg=0., ag=.25, pd=.5, ad=.75), leve=.034, bond=.004, main=45, pied=22, tete=1.5, cou=-1.),
    ("chat", "marche"): dict(v=.55, T=.80, appui=.66, ph=dict(pg=0., ag=.22, pd=.5, ad=.72), leve=.030, bond=.004, main=50, pied=22, tete=.8, cou=-8.),
    ("chat", "trot"): dict(v=2.4, T=.36, appui=.36, ph=dict(pg=0., ad=.03, pd=.5, ag=.53), leve=.045, bond=.010, main=65, pied=45, tete=.6, cou=-14.),
}


def _pas(u, appui, S):
    """Avance du pied (m, + vers l'avant, autour de l'aplomb) et hauteur relative à la phase u du cycle ; vitesse constante à l'appui."""
    if u < appui:
        return S / 2 - S * u / appui, 0., u / appui, True
    w = (u - appui) / (1 - appui)
    # Hermite : pentes de départ et d'arrivée égales à celle de l'appui (le pied quitte et retrouve le sol sans à-coup)
    m = -S / appui * (1 - appui) * .4                    # (repli du pied avant de se poser, atténué)
    h = -S / 2 * (2 * w ** 3 - 3 * w ** 2 + 1) + m * (w ** 3 - 2 * w ** 2 + w) + S / 2 * (-2 * w ** 3 + 3 * w ** 2) + m * (w ** 3 - w ** 2)
    return h, math.sin(math.pi * w ** .82) ** 1.15, w, False


def allure(M, nom):
    A = ALLURES[(M.espece, nom)]
    chat = M.espece == "chat"
    v, T, ap = A["v"], A["T"], A["appui"]
    S = v * T * ap                                        # course du pied au sol
    H = M.J["corps"][2]
    flaire = nom == "marche_flaire"
    bout = {k: float(M.J[ch[3]][1] - M.V[M.W[:, M.os.index(ch[3])] > .6][:, 1].min()) for k, ch in PATTES.items()}

    def image(u):
        loc = {}
        w = 2 * math.pi * u
        baisse = (.045 if chat else .022) * H + (.05 * H if nom == "trot" else 0.)
        pc = M.J["corps"] + np.array((.006 * math.sin(w + .6) * (H / .45), 0, -baisse + A["bond"] * math.cos(2 * w + .5)))
        rc = rot(lacet=1.6 * math.sin(w + .3), tangage=.8 * math.sin(2 * w), roulis=1.6 * math.sin(w))
        loc["croupe"] = rot(lacet=-5.0 * math.sin(w + .2), roulis=3.2 * math.sin(w + .4), tangage=1.2 * math.sin(2 * w + 1))
        loc["dos2"] = rot(lacet=4.0 * math.sin(w - .3), roulis=-2.4 * math.sin(w))
        d = 2.2 * math.sin(2 * w + 1.2)
        tb = A["tete"] * math.sin(2 * w + .4)
        if flaire:                                        # nez à quelques centimètres du sol, il balaie
            b = 7 * math.sin(w)
            f = FLAIRE[M.espece]
            loc["dos2"] = loc["dos2"] @ rot(tangage=f[0])
            loc["cou1"], loc["cou2"] = rot(lacet=b, tangage=f[1] + tb), rot(lacet=b * .7, tangage=f[2])
            loc["tete"] = rot(lacet=b * .4, tangage=f[3] - tb)
        else:
            loc["cou1"], loc["cou2"] = rot(lacet=-1.6 * math.sin(w), tangage=A["cou"] + tb), rot(tangage=A["cou"] * .5 - tb * .4)
            loc["tete"] = rot(lacet=-.8 * math.sin(w - .3), tangage=-A["cou"] * 1.4 - tb * .7 - d * .2)
        visage(M, loc, u, halete=0 if chat or flaire else max(1, round(T * 3.6)), oreilles=.25)
        if chat:                                          # queue portée haut, le bout en crosse
            courbe = (34, 24, 14, 2, -14, -20) if nom == "marche" else (-6, 4, 6, 4, 0, 0)
            queue(M, loc, lambda k, n: (5 * math.sin(w - .55 * k), courbe[k - 1] + 2 * math.sin(2 * w - .5 * k)))
        elif M.espece == "shiba":
            queue(M, loc, lambda k, n: ((3 + k) * math.sin(w - .3 * k), QUEUE_SHIBA[k - 1] + 1.5 * math.sin(2 * w)))
        else:
            queue(M, loc, lambda k, n: ((5 + 2.2 * k) * math.sin(w - .45 * k), (14, 9, 6, 3, 0)[k - 1] + 2 * math.sin(2 * w - .4 * k)))
        p = M.pose(loc, pc, rc)
        cib, r3, r4, om = {}, {}, {}, {}
        for k, ch in PATTES.items():
            y, z, s, au_sol = _pas((u + 1 - A["ph"][k]) % 1., ap, S)
            j = M.J[ch[3]]
            av = k[0] == "a"
            decal = (-.02 if av else .02) * H             # aplomb légèrement ouvert
            serre = .72 if chat else (.86 if nom != "trot" else .74)          # les pas tombent près de la ligne du corps
            b = np.array((j[0] * serre, j[1] + decal - y, j[2] + A["leve"] * z))
            larg = math.degrees(math.atan2(-y, H * (.85 if av else .75)))     # + : pied en arrière de l'aplomb
            if au_sol:
                dec = 24 * max(0., (s - .74) / .26) ** 1.6                    # le talon se lève en fin d'appui
                a3 = larg * (.80 if av else .62) + dec
                a4 = 0. + dec * .25
                b[2] += .012 * H * (dec / 24)
            else:
                f = math.sin(math.pi * min(1., s ** .75)) ** .9
                fin, deb = max(0., (s - .6) / .4), max(0., 1 - s / .25)
                a3 = larg * (.80 if av else .62) + A["main" if av else "pied"] * f - (9 if av else 4) * fin ** 2 * (1 - fin) * 4 + 24 * deb
                a4 = a3 * .72 * (1 - fin ** 2) * lisse(s / .3) + 6 * deb
            b[2] += max(0., math.sin(rad(a4))) * bout[k]                      # le pied pivote sur le bout des doigts, jamais dans le sol
            cib[k], r3[k], r4[k] = b, rx(rad(a3)), rx(rad(a4))
            if av:
                om[k[1]] = larg * .42
        epaules(M, p, om)
        return pose_pattes(M, p, cib, r3, r4)
    return Clip(nom, boucle(T, image), True, v)


FLAIRE = {"labrador": (-13, -56, -36, 58), "shiba": (-14, -56, -32, 58)}      # tangage (degrés) du dos2, du cou, de la tête, nez au sol
QUEUE_SHIBA = (38, 52, 52, 46, 40, 30)                                       # queue enroulée sur le dos


# ------------------------------------------------------------------ quadrupèdes : postures
def extrait(M, pose):
    """Posture d'une pose : ce qui suffit à la refaire par cinématique inverse (transitions sans glissement des pattes)."""
    return {"pc": pose["P"]["corps"], "rc": pose["R"]["corps"], "loc": M.locaux(pose),
            "cib": {k: pose["P"][ch[3]] for k, ch in PATTES.items()},
            "r3": {k: pose["R"][ch[2]] for k, ch in PATTES.items()}, "r4": {k: pose["R"][ch[3]] for k, ch in PATTES.items()}}


def refait(M, q):
    loc = {o: r for o, r in q["loc"].items() if o != "corps"}
    p = M.pose(loc, q["pc"], q["rc"])
    return pose_pattes(M, p, q["cib"], q["r3"], q["r4"])


def entre(M, a, b, u, uc=None, dz=0.):
    """Posture intermédiaire ; uc : avancement propre du corps ; dz : creux ou bosse de la trajectoire du corps."""
    uc = u if uc is None else uc
    q = {"pc": a["pc"] + (b["pc"] - a["pc"]) * uc + np.array((0, 0, dz * math.sin(math.pi * uc))), "rc": mele(a["rc"], b["rc"], uc),
         "loc": {o: mele(a["loc"][o], b["loc"][o], u) for o in a["loc"]}, "cib": {}, "r3": {}, "r4": {}}
    for k in PATTES:
        d = b["cib"][k] - a["cib"][k]
        q["cib"][k] = a["cib"][k] + d * u + np.array((0, 0, min(.03, .25 * np.linalg.norm(d[:2])) * math.sin(math.pi * u)))
        q["r3"][k], q["r4"][k] = mele(a["r3"][k], b["r3"][k], u), mele(a["r4"][k], b["r4"][k], u)
    return q


def transition(M, nom, pa, pb, T, dz=0., avance=0.):
    """Clip d'une pose à l'autre. Les clips d'origine étirent un peu leurs os : l'écart entre la pose vraie et la pose refaite est rendu aux deux bouts,
    pour que l'enchaînement avec le clip suivant ne saute pas."""
    a, b = extrait(M, pa), extrait(M, pb)
    ra, rb = refait(M, a), refait(M, b)
    n = int(round(T * IPS))
    res = []
    for i in range(n + 1):
        u = lisse(i / n)
        q = refait(M, entre(M, a, b, u, lisse(min(1., i / n * (1 + avance))), dz))
        for vrai, ref, w in ((pa, ra, 1 - u), (pb, rb, u)):
            for o in M.os:
                q["P"][o] = q["P"][o] + w * (vrai["P"][o] - ref["P"][o])
                q["R"][o] = q["R"][o] @ mele(np.eye(3), ref["R"][o].T @ vrai["R"][o], w)
        res.append(q)
    return Clip(nom, res, False)


def paupieres(M, poses, cligne):
    """Paupières refaites (celles des clips d'origine du shiba s'envolent) : fixées à la tête, avec quelques clignements."""
    n = len(poses)
    for i, p in enumerate(poses):
        l = {}
        visage(M, l, i / n, cligne=cligne)
        for c in "gd":
            o = "paupiere_" + c
            p["R"][o] = p["R"]["tete"] @ l[o]
            p["P"][o] = p["P"]["tete"] + p["R"]["tete"] @ (M.J[o] - M.J["tete"])
            p["S"][o], p["G"][o] = p["S"]["tete"], p["G"]["tete"]


def assise(M, loc=None):
    """Posture assise : bassin au sol, métatarses à plat, antérieurs droits. Rend (pose, corps, rotation du corps, cibles, r3, r4)."""
    p = ASSISE[M.espece]
    J = M.J
    rc = rot(tangage=p["pente"])
    hz = p["bassin"]
    # le bassin (articulation des hanches) est à hz du sol, à p["recul"] derrière les antérieurs
    hanche = np.array((0, J["doigts_g"][1] + p["recul"], hz))
    l = {"croupe": rot(tangage=p["croupe"]), "dos2": rot(tangage=p["dos2"]), "cou1": rot(tangage=p["cou1"]), "cou2": rot(tangage=p["cou2"]), "tete": rot(tangage=p["tete"])}
    for o, r in (loc or {}).items():
        l[o] = l[o] @ r if o in l else r
    h0 = (J["cuisse_g"] + J["cuisse_d"]) / 2
    avant = {}
    for _ in range(14):                                   # le dos se couche jusqu'à ce que les antérieurs, presque droits, touchent le sol
        q = M.pose(l, hanche - rc @ (J["croupe"] - J["corps"]) - rc @ l["croupe"] @ (h0 - J["croupe"]), rc)
        epaules(M, q, {"g": -10., "d": -10.})
        long_ = sum(np.linalg.norm(J[a] - J[b]) for a, b in (("bras_g", "avantbras_g"), ("avantbras_g", "main_g")))
        rm = rx(rad(p["main"]))
        for c in "gd":                                    # la patte se pose sous l'épaule, un peu en avant
            avant[c] = np.array((J["doigts_" + c][0] * .8, q["P"]["bras_" + c][1] + p.get("avance", 0.), J["doigts_" + c][2])) + rm @ (J["doigts_g"] - J["main_g"]) * np.array((0, 1, 0))
        if np.linalg.norm(q["P"]["bras_g"] - (avant["g"] - rm @ (J["doigts_g"] - J["main_g"]))) < .985 * long_:
            break
        rc = rc @ rot(tangage=-1.)
    rcr = rc @ l["croupe"]
    pc = hanche - rc @ (J["croupe"] - J["corps"]) - rcr @ (h0 - J["croupe"])
    cib, r3, r4 = {}, {}, {}
    for c, s in (("g", 1), ("d", -1)):
        cib["a" + c] = avant[c]
        r3["a" + c] = rx(rad(p["main"]))
        r4["a" + c] = np.eye(3)
        d = J["doigtsa_" + c] - J["pied_" + c]                   # métatarse couché : du jarret (au sol) vers l'avant
        a0 = math.atan2(-d[2], -d[1])
        r3["p" + c] = rz(rad(s * -p["ouvre"])) @ rx(rad(p["pied"]) - a0)
        r4["p" + c] = rz(rad(s * -p["ouvre"]))
        cib["p" + c] = np.array((s * p["ecart"], J["doigts_g"][1] + p["pieds"], J["doigtsa_" + c][2]))
    return l, pc, rc, cib, r3, r4


ASSISE = {
    "labrador": dict(pente=45, croupe=14, dos2=-4, cou1=-8, cou2=-12, tete=-28, bassin=.122, recul=.40, main=-4, pied=7, ouvre=12, ecart=.125, pieds=.185),
    "shiba": dict(pente=44, croupe=12, dos2=-4, cou1=-8, cou2=-10, tete=-28, bassin=.105, recul=.27, main=-4, pied=7, ouvre=12, ecart=.095, pieds=.135),
    "chat": dict(pente=50, croupe=22, dos2=-8, cou1=-6, cou2=-10, tete=-34, bassin=.062, recul=.135, main=-6, pied=5, ouvre=8, ecart=.046, pieds=.062),
}


def monte(M, l, pc, rc, cib, r3, r4, om=None):
    p = M.pose(l, pc, rc)
    if om is not None:
        epaules(M, p, {"g": om, "d": om})
    return pose_pattes(M, p, cib, r3, r4)


def neutre(M, dz=None):
    """Debout, pattes à l'aplomb, corps à peine baissé (articulations jamais tendues)."""
    q = M.pose({}, M.J["corps"] + np.array((0, 0, -.012 * M.J["corps"][2] if dz is None else dz)), np.eye(3))
    epaules(M, q, {})
    return pose_pattes(M, q, {})


# ------------------------------------------------------------------ chiens
def clips_chien(M):
    lab = M.espece == "labrador"
    res = [allure(M, "marche"), allure(M, "trot"), allure(M, "marche_flaire")]
    rap = M.originaux["debout"]
    n = len(rap)
    if not lab:
        paupieres(M, rap, ((.12, .012), (.37, .012), (.55, .012), (.83, .02)))
        paupieres(M, M.originaux["assis"], ((.08, .012), (.31, .02), (.64, .012), (.9, .012)))
    T = n / IPS
    dq = (lambda k, u, f, am: (am * (.35 + .16 * k) * math.sin(2 * math.pi * f * u - .5 * k)))

    # debout : mouvement d'origine (respiration, regard, oreilles), queue qui remue par moments, halètement
    deb = []
    for i, p in enumerate(rap):
        u = i / n
        l = M.locaux(p)
        am = 34 * max(0., bruit(u, 7, 3)) ** .7
        if lab:
            queue_ = (12, 8, 5, 3, 0)
            for k in range(1, 6):
                l[f"queue{k}"] = rq(dq(k, u, round(T * 2.1), am), queue_[k - 1])
            w = .5 + .5 * math.sin(2 * math.pi * round(T * 3.8) * u)
            f = lisse((bruit(u, 3, 2) + .55) * 1.6)
            l["machoire"] = rot(tangage=-(2 + f * (9 + 4 * w)))
        else:
            for k in range(1, 7):
                l[f"queue{k}"] = l[f"queue{k}"] @ rot(lacet=dq(k, u, round(T * 2.4), am * .55))
        q = M.pose({o: r for o, r in l.items() if o != "corps"}, p["P"]["corps"], p["R"]["corps"])
        ex = extrait(M, p)
        deb.append(pose_pattes(M, q, ex["cib"], ex["r3"], ex["r4"]))
    res.append(Clip("debout", deb))

    # assis : le shiba a son clip d'origine ; le labrador reçoit la posture calculée et la tête de son clip debout
    if lab:
        ass = []
        for i, p in enumerate(rap):
            u = i / n
            lo = M.locaux(p)
            l0 = {o: mele(np.eye(3), lo[o], .8) for o in ("cou1", "cou2", "tete")}
            l0.update({o: lo[o] for o in M.os if o.startswith("oreille")})
            w = .5 + .5 * math.sin(2 * math.pi * round(T * 3.9) * u)
            l0["machoire"] = rot(tangage=-(10 + 4.5 * w))
            am = 26 * max(0., bruit(u, 17, 3)) ** .8
            for k in range(1, 6):
                l0[f"queue{k}"] = rq(dq(k, u, round(T * 1.7), am) + 5, (44, 14, 6, 2, 0)[k - 1])
            l0["dos2"] = rot(tangage=.6 * math.sin(2 * math.pi * round(T * .5) * u) + .25 * w)
            ass.append(monte(M, *assise(M, l0), om=-8.))
        res.append(Clip("assis", ass))
    else:
        res.append(Clip("assis", M.originaux["assis"]))
        ass = res[-1].poses

    # flaire : arrêté, nez au sol
    def flaire(u):
        f = FLAIRE[M.espece]
        b, c = 11 * bruit(u, 4, 4), 3 * bruit(u, 9, 5)
        l = {"dos2": rot(tangage=f[0] - 5), "cou1": rot(lacet=b, tangage=f[1] + c), "cou2": rot(lacet=b * .8, tangage=f[2]),
             "tete": rot(lacet=b * .6, tangage=f[3] - c + 1.5 * onde(u, 14) * max(0, onde(u, 2)), roulis=4 * bruit(u, 6))}
        visage(M, l, u, graine=5)
        if lab:
            queue(M, l, lambda k, m: (dq(k, u, 7, 20), (10, 8, 5, 3, 0)[k - 1]))
        else:
            queue(M, l, lambda k, m: (dq(k, u, 8, 9), QUEUE_SHIBA[k - 1]))
        h = M.J["corps"][2]
        q = M.pose(l, M.J["corps"] + np.array((.008 * bruit(u, 2, 2), -.02 * h, -.045 * h)), rot(tangage=-3.5))
        epaules(M, q, {"g": -4, "d": -4})
        return pose_pattes(M, q, {})
    res.append(Clip("flaire", boucle(4.2, flaire)))
    res.append(transition(M, "debout_assis", deb[0], ass[0], .85, avance=.15))
    res.append(transition(M, "assis_debout", ass[0], deb[0], .70, avance=.25))
    return res


# ------------------------------------------------------------------ chat
def clips_chat(M):
    res = [allure(M, "marche"), allure(M, "trot")]
    J = M.J
    H = J["corps"][2]

    # debout
    def debout(u):
        l = {"cou1": rot(lacet=9 * bruit(u, 1), tangage=2 * bruit(u, 2)), "cou2": rot(lacet=7 * bruit(u, 1)), "tete": rot(lacet=8 * bruit(u, 1), tangage=-2 + 4 * bruit(u, 3))}
        visage(M, l, u, cligne=((.31, .03), (.74, .03)), graine=2)
        queue(M, l, lambda k, n: ((3 + 2.5 * k) * math.sin(2 * math.pi * 2 * u - .6 * k), (26, 20, 12, 2, -12, -18)[k - 1]))
        q = M.pose(l, J["corps"] + np.array((0, 0, -.02 * H + .002 * onde(u, 3))), np.eye(3))
        epaules(M, q, {})
        return pose_pattes(M, q, {})
    res.append(Clip("debout", boucle(6., debout)))

    # queue enroulée le long du flanc, posée au sol
    def queue_sol(u, l, leve=0.):
        a = 5 * max(0, bruit(u, 12, 4))
        queue(M, l, lambda k, n: ((14, 34, 38, 36, 34, 26)[k - 1] + a * (k / 6) ** 2 * math.sin(2 * math.pi * 5 * u - .5 * k), QUEUE_ASSIS[k - 1]))

    def assis(u):
        l = {"cou1": rot(lacet=10 * bruit(u, 21, 2)), "cou2": rot(lacet=9 * bruit(u, 21, 2)), "tete": rot(lacet=10 * bruit(u, 21, 2), tangage=4 * bruit(u, 22)),
             "dos2": rot(tangage=.7 * onde(u, 3))}
        visage(M, l, u, cligne=((.22, .025), (.52, .06), (.86, .025)), graine=8, oreilles=1.3)
        queue_sol(u, l)
        return monte(M, *assise(M, l), om=-10.)
    ass = boucle(8., assis)
    res.append(Clip("assis", ass))

    # toilette : clip d'origine, posé au sol ; queue enroulée (l'originale flotte devant le chat)
    toi = []
    org = M.originaux["toilette"]
    n = len(org)
    q0 = M.locaux(ass[0])
    for i, p in enumerate(org):
        l = M.locaux(p)
        for k in range(1, 7):
            l[f"queue{k}"] = q0[f"queue{k}"] @ rot(lacet=3 * math.sin(2 * math.pi * 2 * i / n - .5 * k) * k / 6)
        d = {"R": dict(p["R"]), "P": {o: v + np.array((0, 0, .0095)) for o, v in p["P"].items()}, "S": p["S"], "G": p["G"]}
        d["P"]["racine"] = np.zeros(3)
        for k in range(1, 7):
            o = f"queue{k}"
            d["R"][o] = d["R"][M.parent[o]] @ l[o]
            if k > 1:
                d["P"][o] = d["P"][M.parent[o]] + d["R"][M.parent[o]] @ (J[o] - J[M.parent[o]])
        toi.append(d)
    res.append(Clip("toilette", toi))

    # couché en sphinx, avant-bras à plat, pattes arrière repliées contre le ventre
    def couche(u, dort=False):
        s = onde(u, 2 if dort else 3)
        l = {"croupe": rot(tangage=10), "dos2": rot(tangage=5 + .5 * s)}
        if dort:                                          # tête posée sur les pattes
            l.update(cou1=rot(tangage=-58, lacet=7), cou2=rot(tangage=-26, lacet=7), tete=rot(tangage=62, lacet=6, roulis=6))
        else:
            la = 13 * bruit(u, 31, 2)
            l.update(cou1=rot(tangage=4, lacet=la), cou2=rot(tangage=2, lacet=la * .8), tete=rot(tangage=-10 + 3 * bruit(u, 32), lacet=la * .8))
        visage(M, l, u, cligne=((.5, 9.),) if dort else ((.2, .03), (.45, .10), (.8, .03)), graine=9, oreilles=.5 if dort else 1.2)
        queue_c = (-16, -8, -2, 2, 4, 4)
        queue(M, l, lambda k, n: ((20, 30, 34, 32, 28, 22)[k - 1] + 3 * (k / 6) ** 2 * onde(u, 4, -.1 * k), queue_c[k - 1] + QUEUE_COUCHE))
        pc = np.array((0, J["corps"][1], .098 + .0012 * s))
        cib, r3, r4 = {}, {}, {}
        for c, sg in (("g", 1), ("d", -1)):
            cib["a" + c] = np.array((sg * .030, J["doigts_g"][1] - .062, J["doigts_g"][2]))
            r3["a" + c] = rz(rad(sg * 4)) @ rx(rad(-68))
            r4["a" + c] = rx(rad(-4))
            d = J["doigtsa_" + c] - J["pied_" + c]
            r3["p" + c] = rz(rad(-sg * 8)) @ rx(rad(4) - math.atan2(-d[2], -d[1]))
            r4["p" + c] = rz(rad(-sg * 8))
            cib["p" + c] = np.array((sg * .046, J["doigtsa_g"][1] - .070, J["doigtsa_g"][2]))
        return monte(M, l, pc, rot(tangage=2), cib, r3, r4, om=14.)
    cou = boucle(8., couche)
    dort = boucle(6., lambda u: couche(u, True))
    res += [Clip("couche", cou), Clip("dort", dort)]

    # étirement : l'avant s'abaisse, pattes tendues loin devant, croupe haute, puis retour
    def etire(t):
        e = rampe(t, .3, 1.3) * (1 - rampe(t, 2.6, 3.5))
        v = .4 * math.sin(2 * math.pi * 7 * t) * e
        l = {"croupe": rot(tangage=-10 * e), "dos2": rot(tangage=16 * e + v), "cou1": rot(tangage=14 * e), "cou2": rot(tangage=12 * e), "tete": rot(tangage=2 * e),
             "machoire": rot(tangage=-24 * rampe(t, 1.3, 1.7) * (1 - rampe(t, 2.2, 2.6)))}
        visage(M, l, t / 4, cligne=((.47, .22),))
        queue(M, l, lambda k, n: (4 * math.sin(3 * t - .5 * k), (26, 20, 12, 2, -12, -18)[k - 1] + e * (14, 6, 4, 4, 6, 6)[k - 1]))
        q = M.pose(l, J["corps"] + np.array((0, .028 * e, -.02 * H - .048 * e)), rot(tangage=-23 * e))
        epaules(M, q, {"g": -26 * e, "d": -26 * e})
        cib = {"a" + c: J["doigts_" + c] + np.array((0, -.075 * e, 0)) for c in "gd"}
        return pose_pattes(M, q, cib, {"a" + c: rx(rad(-42 * e)) for c in "gd"})
    res.append(Clip("etire", [etire(i / IPS) for i in range(int(3.8 * IPS) + 1)], False))
    deb = res[2].poses
    res.append(transition(M, "assis_debout", ass[0], deb[0], .65, avance=.2))
    res.append(transition(M, "debout_assis", deb[0], ass[0], .80, avance=.1))
    res.append(transition(M, "couche_debout", cou[0], deb[0], .90, avance=.2))
    res.append(transition(M, "debout_couche", deb[0], cou[0], 1.1))
    return res


QUEUE_ASSIS = (38, 14, 6, 2, 0, 0)
QUEUE_COUCHE = 0.


# ------------------------------------------------------------------ oiseaux
CACHE = .01


def _ailes_pigeon(M, ouvert, h1, h2, h3, av=0., vrille=0.):
    """Rotations (degrés) : h = élévation de chaque segment, av = avancée de l'aile, vrille = incidence."""
    loc, ech = {}, {}
    for c, s in (("g", 1), ("d", -1)):
        loc[f"aile_{c}1"] = rz(rad(-s * av)) @ ry(rad(-s * h1)) @ rx(rad(-vrille))
        loc[f"aile_{c}2"] = rz(rad(s * av * .5)) @ ry(rad(-s * h2))
        loc[f"aile_{c}3"] = ry(rad(-s * h3)) @ rx(rad(-vrille * .6))
        ech[f"aile_{c}1"] = ouvert
    return loc, ech


def clips_pigeon(M):
    J = M.J
    H = J["corps"][2]
    PP = {"g": ("cuisse_g", "tarse_g", "doigts_g"), "d": ("cuisse_d", "tarse_d", "doigts_d")}

    def pattes(p, cib, inc=None):
        """Pattes à deux segments : cuisse et tarse par cinématique inverse vers l'articulation des doigts."""
        for c, (a, b, d) in PP.items():
            A, D = p["P"][a], np.asarray(cib[c], float)
            l1, l2 = np.linalg.norm(J[b] - J[a]), np.linalg.norm(J[d] - J[b])
            v = D - A
            L = min(np.linalg.norm(v), (l1 + l2) * .998)
            v = v / np.linalg.norm(v)
            D = A + v * L
            x = (l1 * l1 - l2 * l2 + L * L) / (2 * L)
            h = math.sqrt(max(0, l1 * l1 - x * x))
            n = ARRIERE - (ARRIERE @ v) * v
            B = A + v * x + n / np.linalg.norm(n) * h
            nr, nm = np.cross(J[d] - J[a], J[b] - J[a]), np.cross(v, n)
            if nr @ nm < 0:
                nr = -nr
            p["R"][a] = repere(B - A, nm) @ repere(J[b] - J[a], nr).T
            p["R"][b] = repere(D - B, nm) @ repere(J[d] - J[b], nr).T
            p["R"][d] = rx(rad((inc or {}).get(c, 0.)))
            p["P"][b], p["P"][d] = B, D
        return p

    def tete_stable(M, l, pc, rc, avance, tang=0., lacet=0.):
        """Cou : la tête avance de `avance` m par rapport au repos (le cou s'étire vers l'avant), et garde son assiette."""
        a = math.degrees(math.atan2(avance, .5 * (J["tete"][2] - J["cou1"][2]) * 2))
        l["cou1"] = rot(tangage=-a * .9)
        l["cou2"] = rot(tangage=-a * .35)
        l["cou3"] = rot(tangage=a * .35, lacet=lacet * .4)
        l["tete"] = rot(tangage=a * .9 + tang, lacet=lacet * .6)

    _, cache = _ailes_pigeon(M, CACHE, 0, 0, 0)

    def debout(u):
        # regards par saccades : tenue, puis tour de tête en 80 ms
        def sacc(t, seq):
            n = len(seq)
            i = int(t * n) % n
            f = t * n - int(t * n)
            return seq[i] + (seq[(i + 1) % n] - seq[i]) * lisse((f - .82) / .18)
        la, ta = sacc(u, (0, 34, 34, -8, -46, -46, 12, 0)), sacc(u, (0, 4, -6, 3, 6, 0, -8, 0))
        l = {"poitrine": rot(tangage=.8 * onde(u, 5)), "queue1": rot(tangage=1.2 * onde(u, 3))}
        tete_stable(M, l, None, None, .004 * onde(u, 2), ta, la)
        p = M.pose(l, J["corps"] + np.array((0, 0, -.003)), rot(tangage=1.), cache)
        return pattes(p, {c: J["doigts_" + c] for c in "gd"})

    def picore(u):
        # trois coups de bec par boucle, puis la tête se relève
        k = max(0., 1 - abs(u - .16) / .075), max(0., 1 - abs(u - .34) / .075), max(0., 1 - abs(u - .50) / .075)
        bas = rampe(u, .02, .12) * (1 - rampe(u, .60, .74))
        c = lisse(max(k))
        l = {}
        b = 24 * bas + 26 * c
        l["poitrine"] = rot(tangage=-b * .42)
        l["cou1"], l["cou2"] = rot(tangage=-b * .95, lacet=8 * onde(u, 1, .1) * bas), rot(tangage=-b * .62)
        l["cou3"], l["tete"] = rot(tangage=-b * .20), rot(tangage=b * .55 - 12 * c)
        l["queue1"] = rot(tangage=5 * bas + 3 * c)
        p = M.pose(l, J["corps"] + np.array((0, -.006 * bas, -.010 * bas - .003)), rot(tangage=-15 * bas - 9 * c), cache)
        return pattes(p, {c_: J["doigts_" + c_] for c_ in "gd"})

    V, T = .26, .44                                       # deux pas par boucle ; la tête reste fixe dans l'espace, puis bondit en avant

    def marche(u):
        S = V * T * .60
        p2 = (2 * u) % 1.
        av = -V * T / 2 * (p2 if p2 < .68 else .68 * (1 - lisse((p2 - .68) / .32))) + V * T / 2 * .34
        l = {"poitrine": rot(tangage=1. * onde(u, 2)), "queue1": rot(tangage=1.5 * onde(u, 2, .2), lacet=1.5 * onde(u, 1))}
        tete_stable(M, l, None, None, av * 1.5, 0.)
        p = M.pose(l, J["corps"] + np.array((.004 * onde(u, 1, .1), 0, -.006 + .003 * onde(u, 2, .1))), rot(roulis=2.5 * onde(u, 1), lacet=2.5 * onde(u, 1, .2), tangage=-2), cache)
        cib, inc = {}, {}
        for c, ph in (("g", 0.), ("d", .5)):
            y, z, s, sol = _pas((u + 1 - ph) % 1, .60, S)
            j = J["doigts_" + c]
            cib[c] = np.array((j[0] * .72, j[1] - y, j[2] + .022 * z + (0.006 * max(0, (s - .8) / .2) if sol else 0)))
            inc[c] = (22 * max(0, (s - .75) / .25)) if sol else 22 * (1 - s) + 34 * math.sin(math.pi * s)
            cib[c][2] += .018 * math.sin(rad(inc[c]))
        return pattes(p, cib, inc)

    def vol(u, f1, pente, av0, amp, pat, tete, pique=0.):
        """Un battement : l'aile s'abaisse étendue et vers l'avant, se relève à demi pliée."""
        a = 2 * math.pi * u
        h = amp * math.cos(a) + 6
        rem = max(0., math.sin(a - math.pi))                                    # 1 pendant la remontée
        loc, ech = _ailes_pigeon(M, 1., h, .42 * amp * math.cos(a - .55) - 26 * rem, .50 * amp * math.cos(a - 1.0) - 34 * rem, av0 * math.sin(a) + 4, 14 * math.sin(a))
        l = dict(loc)
        l["queue1"], l["queue2"] = rot(tangage=-4 + pique), rot(tangage=-6 + pique)
        b = pente
        l["cou1"], l["cou2"], l["cou3"], l["tete"] = rot(tangage=-34 - .10 * b), rot(tangage=-18 - .2 * b), rot(tangage=6 - .3 * b), rot(tangage=tete - .4 * b)
        l["poitrine"] = rot(tangage=-4)
        for c in "gd":
            l["cuisse_" + c] = rx(rad(pat[0]))
            l["tarse_" + c] = rx(rad(pat[1]))
            l["doigts_" + c] = rx(rad(pat[2]))
        return M.pose(l, J["corps"] + np.array((0, 0, -.018 * math.cos(a - .3) * (amp / 55))), rot(tangage=pente), ech)
    plie, tendu = (52, 42, 30), (-26, -22, -18)
    res = [Clip("debout", boucle(8., debout)), Clip("picore", boucle(2.6, picore)), Clip("marche", boucle(T, marche), True, V),
           Clip("envol", boucle(.10 * 2, lambda u: vol((2 * u) % 1., 1, 42, 26, 66, (20, 20, 20), 44)), True, 3.5),
           Clip("vol", boucle(.15 * 2, lambda u: vol((2 * u) % 1., 1, 7, 14, 50, plie, 46)), True, 10.),
           Clip("pose", boucle(.115 * 2, lambda u: vol((2 * u) % 1., 1, 48, 30, 58, tendu, 40, -20)), True, 2.5)]

    def plane(u):
        l, e = _ailes_pigeon(M, 1., 16 + 1.5 * onde(u), -3, -4 + 2 * onde(u, 2), -4)
        l.update(queue1=rot(tangage=-2), queue2=rot(tangage=-4), cou1=rot(tangage=-34), cou2=rot(tangage=-18), cou3=rot(tangage=6), tete=rot(tangage=44), poitrine=rot(tangage=-4))
        for c in "gd":
            l["cuisse_" + c], l["tarse_" + c], l["doigts_" + c] = (rx(rad(x)) for x in plie)
        return M.pose(l, J["corps"], rot(tangage=3), e)
    res.append(Clip("plane", boucle(2., plane), True, 9.))
    return res


def clips_mouette(M):
    J = M.J
    vol_ = {}
    for nom in ("plane", "battement"):
        poses = []
        for p in M.originaux[nom]:
            q = {"R": dict(p["R"]), "P": dict(p["P"]), "S": dict(p["S"]), "G": dict(p["G"])}
            for o in ("repliee_g", "repliee_d", "patte_g", "patte_d", "doigts_g", "doigts_d"):
                q["R"][o] = q["R"]["corps"]
                q["P"][o] = q["P"]["corps"] + q["R"]["corps"] @ (J["patte_g" if "patte" in o or "doigts" in o else "corps"] - J["corps"])
                q["S"][o] = CACHE if not o.startswith("doigts") else 1.
                q["G"][o] = CACHE
            poses.append(q)
        vol_[nom] = poses
    ech = {"aile_g1": CACHE, "aile_d1": CACHE}

    def posee(u, crie=False):
        def sacc(t, seq):
            n = len(seq)
            i = int(t * n) % n
            f = t * n - int(t * n)
            return seq[i] + (seq[(i + 1) % n] - seq[i]) * lisse((f - .7) / .3)
        la = sacc(u, (0, 40, 40, 10, -35, -35, -10, 0))
        cr = rampe(u, .30, .38) * (1 - rampe(u, .66, .74)) if crie else 0.
        l = {"cou1": rot(tangage=34 + 6 * cr, lacet=la * .1), "cou2": rot(tangage=30 + 10 * cr, lacet=la * .3), "tete": rot(tangage=-62 - 2 * cr + 26 * cr + 3 * onde(u, 26) * cr, lacet=la * .6),
             "queue1": rot(tangage=-4 + 1.5 * onde(u, 3))}
        for c in "gd":
            l["patte_" + c] = rot(tangage=-10)
            l["doigts_" + c] = np.eye(3)
        rc = rot(tangage=10 + .5 * onde(u, 4))
        p = M.pose(l, J["corps"] + np.array((0, .0, -.004)), rc, ech)
        for c in "gd":                                    # pattes verticales, doigts à plat
            p["R"]["patte_" + c] = np.eye(3)
            M.suite(p, "patte_" + c)
            p["R"]["doigts_" + c] = np.eye(3)
            dz = p["P"]["doigts_" + c][2] - J["doigts_" + c][2]
        for o in M.os[1:]:
            p["P"][o] = p["P"][o] - np.array((0, 0, dz))
        return p
    return [Clip("plane", vol_["plane"], True, 9.), Clip("battement", vol_["battement"], True, 9.),
            Clip("posee", boucle(9., posee)), Clip("posee_crie", boucle(5., lambda u: posee(u, True)))]


ORIGINAUX = {"labrador": {"debout": ("Animation", 1, 314)},
             "shiba": {"debout": ("standing", 0, 288), "assis": ("sitting", 0, 288)},
             "chat": {"toilette": ("Take", 0, 144)},
             "pigeon": {}, "mouette": {"battement": ("Armature", 2, 32), "plane": ("Armature", 92, 142)}}


def prepare(espece):
    """-> (Modele complet, liste de Clip)."""
    M = charge(espece, ORIGINAUX[espece])
    if espece == "pigeon":
        ailes_pigeon(M)
    if espece == "mouette":
        posee_mouette(M)
    if espece in CHIENS:
        collier(M)
    f = {"chat": clips_chat, "pigeon": clips_pigeon, "mouette": clips_mouette}.get(espece, clips_chien)
    return M, f(M)


# ------------------------------------------------------------------ objets de Blender
def _mats(noms, espece):
    import bpy
    res = []
    for n in noms:
        k = f"M_{espece}_{n}"
        res.append(bpy.data.materials.get(k) or bpy.data.materials.new(k))
    return res


def construit(M, unite=1.):
    """Armature « Armature » et maillage skinné. unite : 100 pour l'export (centimètres, échelle 1 partout dans Unreal)."""
    import bpy
    ad = bpy.data.armatures.new("Armature")
    ao = bpy.data.objects.new("Armature", ad)
    bpy.context.scene.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    for o in M.os:
        b = ad.edit_bones.new(o)
        b.head = M.J[o] * unite
        b.tail = (M.J[o] + np.array((0, .02 if M.espece in ("pigeon", "mouette") else .04, 0))) * unite
        b.roll = 0.
        if M.parent[o]:
            b.parent = ad.edit_bones[M.parent[o]]
    bpy.ops.object.mode_set(mode="OBJECT")
    me = bpy.data.meshes.new("SK_" + M.espece)
    me.from_pydata((M.V * unite).tolist(), [], [f[0] for f in M.F])
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", np.array([c for f in M.F for c in f[1]], "f").ravel())
    ms = sorted({f[2] for f in M.F})
    for m in _mats(ms, M.espece):
        me.materials.append(m)
    me.polygons.foreach_set("material_index", [ms.index(f[2]) for f in M.F])
    me.polygons.foreach_set("use_smooth", [True] * len(M.F))
    me.update()
    ob = bpy.data.objects.new("SK_" + M.espece, me)
    bpy.context.scene.collection.objects.link(ob)
    W = np.where(M.W >= np.sort(M.W, 1)[:, -4:-3], M.W, 0.)                    # quatre os au plus par sommet
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for i, o in enumerate(M.os):
        g = ob.vertex_groups.new(name=o)
        w = W[:, i]
        for k in np.nonzero(w > .004)[0]:
            g.add([int(k)], float(w[k]), "REPLACE")
    ob.parent = ao
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = ao
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    bud = BUDGET.get(M.espece)
    if bud and n > bud:                                   # maillage trop lourd : décimation, tête mieux gardée que le corps
        g = ob.vertex_groups.new(name="_decime")
        t = M.W[:, [M.os.index(o) for o in ("tete", "machoire") if o in M.os]].sum(1)
        fixe = np.zeros(len(M.V), bool)
        for f in M.F:
            if f[2] == "collier":
                fixe[f[0]] = True
        for k in range(len(M.V)):
            g.add([k], 0. if fixe[k] else float(1. - .3 * t[k]), "REPLACE")
        dm = ob.modifiers.new("Decime", "DECIMATE")
        dm.ratio = bud / n
        dm.vertex_group = "_decime"
        dm.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        while ob.modifiers[0].name != "Decime":
            bpy.ops.object.modifier_move_up(modifier="Decime")
        bpy.ops.object.modifier_apply(modifier="Decime")
        ob.vertex_groups.remove(ob.vertex_groups["_decime"])
        for m in ob.data.polygons:
            m.use_smooth = True
    return ao, ob


def anime(ao, M, clip, unite=1.):
    """Écrit le clip dans une action de l'armature ; rend (action, dernière image)."""
    import bpy
    poses = clip.poses + ([clip.poses[0]] if clip.boucle else [])
    n = len(poses)
    a = bpy.data.actions.new(clip.nom)
    ao.animation_data_create()
    ao.animation_data.action = a
    t = np.arange(n, dtype="f")
    for o in M.os:
        ao.pose.bones[o].rotation_mode = "QUATERNION"
        p = M.parent[o]
        L, Q, E = np.zeros((n, 3)), np.zeros((n, 4)), np.ones((n, 3))
        for i, x in enumerate(poses):
            if p:
                Rp = x["R"][p]
                L[i] = Rp.T @ (x["P"][o] - x["P"][p]) / x["G"][p] - (M.J[o] - M.J[p])
                Q[i] = quat(Rp.T @ x["R"][o])
            else:
                Q[i] = (1, 0, 0, 0)
            if i and Q[i] @ Q[i - 1] < 0:
                Q[i] = -Q[i]
            E[i] = x["S"][o]
        for prop, A in (("location", L * unite), ("rotation_quaternion", Q), ("scale", E)):
            for k in range(A.shape[1]):
                fc = a.fcurve_ensure_for_datablock(ao, f'pose.bones["{o}"].{prop}', index=k)
                fc.keyframe_points.add(n)
                fc.keyframe_points.foreach_set("co", np.stack((t, A[:, k].astype("f")), 1).ravel())
                fc.keyframe_points.foreach_set("interpolation", [1] * n)
                fc.update()
    if ao.animation_data.action_slot is None:
        ao.animation_data.action_slot = a.slots[0]
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 0, n - 1
    return a, n - 1


def fiche(M, clips):
    """Ce que le jeu doit savoir de l'espèce (repère d'Unreal : centimètres, y inversé)."""
    ue = (lambda v: [round(float(v[0]) * 100, 2), round(float(-v[1]) * 100, 2), round(float(v[2]) * 100, 2)])
    att = getattr(M, "attache", None)
    return {**({"attache": {"os": att[0], "pos": ue(att[1])}} if att else {}), "os": M.os, "articulations": {o: ue(M.J[o]) for o in M.os},
            "clips": {c.nom: {"duree": round(c.duree, 4), "boucle": c.boucle, "vitesse_ms": c.vitesse, "images": len(c.poses)} for c in clips}}


if __name__ == "__main__":
    print(json.dumps({"disponible": disponible()}))
