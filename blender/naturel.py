"""Correcteur de naturel : reprend une action de personnage image par image et ramène ce qu'un corps ne fait pas, en gardant le geste.

    import naturel ; naturel.corrige_action(armature, action, objet=points)      # dans la chaîne d'export, avant l'écriture du fichier
    blender -b --factory-startup -P blender/naturel.py -- [--rapport r.json] fichiers.glb      # essai : mesure avant / après, n'écrit aucun clip

Dans l'ordre : bassin relevé si un genou ou un pied passe sous le sol ; objet tenu basculé hors du sol ; clavicule levée avec le bras ;
chevilles et tête ramenées dans leur jeu ; pied posé qui glisse recalé ; mains trop brusques adoucies (avec l'objet) ; enfin les bras :
le coude tourne autour de l'axe épaule → main et la main roule autour de la prise, choisis sur tout le clip à la fois pour vriller et plier
le moins possible sans à-coup. La main reste sur sa prise. Les mesures sont celles de `controle_anim`, qui juge ensuite."""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)
import controle_anim as C  # noqa: E402

Z = Vector((0, 0, 1))
PIVOTS = np.radians(np.arange(-97.5, 97.6, 7.5))     # tour du coude autour de l'axe épaule → main
ROULIS = np.radians(np.arange(-80, 81, 10.0))        # roulis de la main autour de la prise (ou de l'avant-bras, main libre)


# ---------------------------------------------------------------- petite cinématique
class Pose:
    """Les matrices locales d'une image, composées à la demande (sans repasser par Blender)."""

    def __init__(self, arm, rel, parent, basis):
        self.mw, self.rel, self.parent, self.basis = arm.matrix_world.copy(), rel, parent, basis
        self.inv, self.echelle = self.mw.inverted(), self.mw.to_scale()
        self.cache, self.touches = {}, set()

    def arm_m(self, b):
        m = self.cache.get(b)
        if m is None:
            p = self.parent[b]
            m = (self.arm_m(p) @ self.rel[b] if p else self.rel[b]) @ self.basis[b]
            self.cache[b] = m
        return m

    def monde(self, b):
        return self.mw @ self.arm_m(b)

    def pos(self, b):
        return self.monde(b).translation.copy()

    def rot(self, b):
        return self.monde(b).to_quaternion()

    def place(self, b, q=None, p=None):
        """Impose à l'os une rotation et/ou une position dans le monde ; ses enfants gardent leur pose locale."""
        m = self.monde(b)
        cible = self.inv @ Matrix.LocRotScale(p if p is not None else m.translation, q if q is not None else m.to_quaternion(), m.to_scale())
        pa = self.parent[b]
        base = self.arm_m(pa) @ self.rel[b] if pa else self.rel[b]
        self.basis[b] = base.inverted() @ cible
        self.cache.clear()
        self.touches.add(b)


def perp(v, axe):
    w = v - axe * v.dot(axe)
    return w.normalized() if w.length > 1e-6 else axe.orthogonal().normalized()


def tourne(a0, n0, a1, n1):
    """Rotation qui mène le couple (direction, normale) a0,n0 sur a1,n1."""
    return (C.repere(a1, n1) @ C.repere(a0, n0).inverted()).to_quaternion()


def deux_os(S, H, L1, L2, pole):
    d = H - S
    mini = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(156)))
    dist = min(max(d.length, mini), L1 + L2 - .002)
    u = d.normalized()
    a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    return S + u * a + perp(pole, u) * math.sqrt(max(0.0, L1 * L1 - a * a)), S + u * dist


def angle_signe(a, b, axe):
    return math.atan2(a.cross(b).dot(axe), a.dot(b))


def suivi(angles):
    """Angles signés d'un clip : chacun reste entre -180° et 180°, sauf près du demi-tour où il garde le sens de l'image d'avant
    (sans cela un angle qui oscille autour de 180° fait sauter la correction d'un côté à l'autre). Jamais de tour accumulé."""
    a = np.array(angles, float)
    for i in range(1, len(a)):
        if abs(a[i]) > math.radians(145) and a[i] * a[i - 1] < 0:
            a[i] += math.copysign(2 * math.pi, a[i - 1])
    return a


def ecarte(S, H, L1, L2, pli=math.radians(153)):
    """La main à la distance de l'épaule en dessous de laquelle le coude se replierait plus qu'un coude."""
    mini = math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(pli))
    d = H - S
    return S + d.normalized() * mini if 1e-4 < d.length < mini else H


def lisse(v, sigma):
    """Moyenne gaussienne dans le temps d'un tableau (images, ...)."""
    if sigma <= 0 or len(v) < 3:
        return v
    r = int(3 * sigma) + 1
    g = np.exp(-.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    g /= g.sum()
    w = np.pad(v, [(r, r)] + [(0, 0)] * (v.ndim - 1), mode="edge")
    return np.stack([np.tensordot(g, w[i:i + 2 * r + 1], axes=1) for i in range(len(v))])


def enveloppe(v, fenetre=4, sigma=2.0):
    """Courbe douce qui reste au-dessus de v (une correction nécessaire à une image s'installe avant et se retire après)."""
    v = np.asarray(v, float)
    if not v.any():
        return v
    haut = np.array([v[max(0, i - fenetre):i + fenetre + 1].max() for i in range(len(v))])
    return np.maximum(lisse(haut, sigma), v)


# ---------------------------------------------------------------- le bras
def rotations(axe, angles):
    """Matrices de rotation (n, 3, 3) autour d'un axe."""
    x, y, z = axe
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    s, c = np.sin(angles)[:, None, None], np.cos(angles)[:, None, None]
    return np.eye(3) + s * K + (1 - c) * (K @ K)


def norme(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def perp_np(v, a):
    return norme(v - a * np.sum(v * a, axis=-1, keepdims=True))


def angle_np(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(a * b, axis=-1), -1, 1)))


def hors_capsules(p, capsules):
    """Coût d'enfoncement des points p (n, 3) dans les capsules (a, b, rayon)."""
    cout = np.zeros(len(p))
    for a, b, r in capsules:
        ab = b - a
        t = np.clip((p - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
        prof = r - np.linalg.norm(p - a - t[:, None] * ab, axis=1)
        cout += (np.maximum(prof - .005, 0) / .03) ** 2
    return cout


def cout_bras(sq, c, f):
    """Coût (pivot, roulis) d'une image pour le bras c, et de quoi reconstruire chaque choix."""
    r = sq.ref[c]
    S, H, G = (np.array(f[k]) for k in ("S", "H", "G"))
    axe_roulis = np.array(f["axe"])
    R = rotations(axe_roulis, ROULIS)                                          # (nr, 3, 3)
    Hs = G + (R @ (H - G))                                                     # position de la main par roulis
    pouce = R @ np.array(f["pouce"])
    doigts = R @ np.array(f["doigts"])
    L1, L2 = f["L1"], f["L2"]
    d = Hs - S
    dist = np.clip(np.linalg.norm(d, axis=1), math.sqrt(L1 * L1 + L2 * L2 + 2 * L1 * L2 * math.cos(math.radians(156))), L1 + L2 - .002)
    u = norme(d)
    a_ = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist)
    h_ = np.sqrt(np.maximum(L1 * L1 - a_ * a_, 0))
    pole = perp_np(np.broadcast_to(np.array(f["pole"]), u.shape), u)           # (nr, 3)
    cote = np.cross(u, pole)
    ct, st = np.cos(PIVOTS)[:, None, None], np.sin(PIVOTS)[:, None, None]
    p = ct * pole[None] + st * cote[None]                                      # (np, nr, 3)
    E = S + u[None] * a_[None, :, None] + p * h_[None, :, None]
    a1 = norme(E - S)
    b1 = norme(Hs[None] - E)
    porte = perp_np(np.cross(a1, b1), a1)                                      # charnière : plan du coude
    pli = angle_np(a1, b1)
    portes = rotations(norme(H - S), PIVOTS) @ np.array(f["porte"])            # (np, 3)
    droit = perp_np(np.broadcast_to(portes[:, None, :], a1.shape), a1)
    melange = np.clip((pli - 12) / 17, 0, 1)[..., None]                        # bras tendu : la charnière suit l'os du bras
    n1 = norme(porte * melange + droit * (1 - melange))
    nb = perp_np(n1, b1)
    c0 = np.array(C.repere(r["b0"], r["h0"]).inverted() @ r["neutre"])
    neutre = b1 * c0[0] + nb * c0[1] + np.cross(b1, nb) * c0[2]
    prono = angle_np(perp_np(neutre, b1), perp_np(np.broadcast_to(pouce[None], b1.shape), b1))
    poignet = np.maximum(angle_np(b1, np.broadcast_to(doigts[None], b1.shape)) - r["poignet0"], 0)
    cout = (np.maximum(prono - 85, 0) / 18) ** 2 + .12 * (prono / 90) ** 2 + (np.maximum(poignet - 65, 0) / 13) ** 2 + .1 * (poignet / 60) ** 2
    cout += .2 * (PIVOTS[:, None] / 1.0) ** 2 + (.35 if f["tient"] else .12) * (ROULIS[None, :] / .8) ** 2
    if not f["roule"]:
        cout += np.where(np.abs(ROULIS)[None, :] > 1e-6, 1e3, 0)
    # ni la main, ni l'avant-bras, ni le coude dans le corps
    n_p, n_r = len(PIVOTS), len(ROULIS)
    mains = np.broadcast_to(Hs[None] + doigts[None] * f["paume"], E.shape).reshape(-1, 3)
    milieu = ((E + Hs[None]) / 2).reshape(-1, 3)
    cout += (hors_capsules(mains, f["capsules"]) + hors_capsules(milieu, f["capsules"])
             + 3 * hors_capsules(E.reshape(-1, 3), [(f["capsules"][0][0], f["capsules"][0][1], f["rayon_coude"])])).reshape(n_p, n_r)
    if f["autre"]:                                                            # l'autre bras
        cout += 1.5 * (hors_capsules(E.reshape(-1, 3), f["autre"]) + hors_capsules(milieu, f["autre"]) + 2 * hors_capsules(mains, f["autre"])
                       + hors_capsules(((S + E) / 2).reshape(-1, 3), f["autre"])).reshape(n_p, n_r)
    cout += (np.maximum(f["sol"] + .02 - E[..., 2], 0) / .03) ** 2
    # le coude tombe : pas plus haut que l'épaule et la main, et le bras ne tourne pas sur lui-même au-delà d'un quart de tour
    haut = np.maximum(E[..., 2] - np.maximum(S[2], Hs[None, :, 2]) + .03, 0)
    cout += (haut / .07) ** 2 + .35 * (E[..., 2] - S[2] + .2) / .2
    a0, h0 = np.array(f["a0"]), np.array(f["h0"])
    axe_ = np.cross(a0, a1)
    c_ = np.clip(a1 @ a0, -.99, 1)[..., None]
    plie = h0 * c_ + np.cross(axe_, h0) + axe_ * (axe_ @ h0)[..., None] / (1 + c_)          # charnière sans rotation propre
    vrille = angle_np(perp_np(plie, a1), perp_np(n1, a1))
    cout += (np.maximum(vrille - 75, 0) / 25) ** 2
    derriere = np.degrees(np.arcsin(np.clip(-(a1 @ np.array(f["devant"])), -1, 1)))
    cout += (np.maximum(derriere - 22, 0) / 3.5) ** 2
    return cout


def choisit(couts, doux=.8, saut=np.radians(23)):
    """Le meilleur chemin (pivot, roulis) sur tout le clip : coût de chaque image plus celui du changement d'une image à l'autre."""
    P, R = np.meshgrid(PIVOTS, ROULIS, indexing="ij")
    P, R = P.ravel(), R.ravel()
    dp, dr = P[:, None] - P[None, :], R[:, None] - R[None, :]
    T = doux * ((dp / .17) ** 2 + (dr / .17) ** 2) + np.where((np.abs(dp) > saut) | (np.abs(dr) > saut), 1e4, 0)
    total = couts[0].ravel().copy()
    retour = []
    for c in couts[1:]:
        m = total[:, None] + T
        retour.append(np.argmin(m, axis=0))
        total = m[retour[-1], np.arange(len(total))] + c.ravel()
    chemin = [int(np.argmin(total))]
    for r in reversed(retour):
        chemin.append(int(r[chemin[-1]]))
    chemin.reverse()
    return np.stack([P[chemin], R[chemin]], axis=1)


# ---------------------------------------------------------------- pour un script d'export
_POINTS = {}


def points_en_place(nom):
    """Comme controle_anim.points_objet, sans vider la scène : le fichier de l'objet est chargé puis retiré."""
    if nom not in _POINTS:
        _POINTS[nom] = None
        for fichier, cle in (("data/armes/referentiel.json", "armes"), ("data/modeles/secteur_bayou.json", "objets")):
            with open(os.path.join(ICI, "..", fichier), encoding="utf-8") as f:
                fiche = json.load(f)[cle].get(nom)
            if not fiche or fiche.get("categorie") == "arme_de_position" or nom in ("fouet", "chaine", "fleau", "lasso"):
                continue
            glb = os.path.join(ICI, "..", fiche["fichiers"]["glb"])
            if not os.path.exists(glb):
                break
            avant = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=glb)
            bpy.context.view_layer.update()
            neufs = [o for o in bpy.data.objects if o not in avant]
            pts = [o.matrix_world @ v.co for o in neufs if o.type == "MESH" and o.name.split(".")[0] != "Icosphere" for v in o.data.vertices]
            for o in neufs:
                bpy.data.objects.remove(o)
            _POINTS[nom] = pts[::max(1, len(pts) // 150)] or None
            break
    return _POINTS[nom]


def naturalise(arm, act, nom, catalogue="armes"):
    """L'appel à mettre dans un export, juste après la création de l'action et avant de l'écrire. Rend les défauts qui restent."""
    reste = corrige_action(arm, act, objet=points_en_place(nom), roule=catalogue != "objets")
    arm.animation_data.action = None
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    return reste


# ---------------------------------------------------------------- le clip
GLISSE_MAX = 10.0         # cm : de combien une correction a le droit de déplacer une paume sur ce qu’elle tient (réorientée, elle bouge de 5)


def _courbes(act):
    return act.layers[0].strips[0].channelbag(act.slots[0]).fcurves


def _remet(act, copie):
    """Rend à `act` les courbes de `copie` (l'appelant garde la même action)."""
    courbes = _courbes(act)
    courbes.clear()
    for c in _courbes(copie):
        n = courbes.new(c.data_path, index=c.array_index)
        n.keyframe_points.add(len(c.keyframe_points))
        co = np.empty(2 * len(c.keyframe_points), dtype=np.float32)
        c.keyframe_points.foreach_get("co", co)
        n.keyframe_points.foreach_set("co", co)
        n.update()


def places(arm, act, sq):
    """Position de chaque paume dans le repère de l'objet tenu, image par image (mètres)."""
    arm.animation_data.action, arm.animation_data.action_slot = act, act.slots[0]
    out = []
    for k in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        bpy.context.scene.frame_set(k)
        obj = arm.matrix_world @ arm.pose.bones["objet"].matrix
        inverse, ligne = obj.inverted(), []
        for c in "dg":
            main_ = arm.matrix_world @ arm.pose.bones[sq.N[f"main_{c}"]].head
            majeur = arm.matrix_world @ arm.pose.bones[sq.N[f"majeur_{c}"]].head
            q = inverse @ main_.lerp(majeur, .8)
            ligne.append([x * e for x, e in zip(q, obj.to_scale())])
        out.append(ligne)
    return np.array(out)


def glisse_prise(tenait, avant, apres):
    """De combien (cm) une main qui tenait l'objet a changé de place dessus. La distance à l'objet ne le dit pas : une main
    peut glisser de 40 cm le long d'un manche sans le quitter."""
    return float((np.linalg.norm(apres - avant, axis=2) * tenait).max()) * 100


def corrige_action(arm, act, objet=None, roule=True):
    """Corrige `act` s'il est refusé (un geste que le contrôle accepte n'est pas touché) ; un second tour s'il l'est encore.
    Si une main change de place sur l'objet, on recommence sans basculer celui-ci, puis on renonce. Rend les défauts restants."""
    depart = C.verdict(C.mesure_action(arm, act, objet=objet))
    if not depart:
        return []
    tient = objet is not None and "objet" in arm.data.bones
    if tient:
        sq = C.Squelette(arm)
        tenait = prise(arm, act, sq, objet) < .08
        avant = places(arm, act, sq)
    copie = act.copy()
    for bascule in (True, False):
        for tour in range(2):
            _corrige(arm, act, objet, roule, tour > 0, bascule)
            reste = C.verdict(C.mesure_action(arm, act, objet=objet))
            if not reste:
                break
        glisse = glisse_prise(tenait, avant, places(arm, act, sq)) if tient else 0.0
        if glisse <= GLISSE_MAX:
            break
        print(f"NATUREL {act.name} : une main glisse de {glisse:.0f} cm, {'repris sans basculer l’objet' if bascule else 'correction abandonnée'}", flush=True)
        _remet(act, copie)
        reste = depart
    bpy.data.actions.remove(copie)
    return reste


def _corrige(arm, act, objet, roule, ferme, basculer=True):
    """Un tour de correction ; `ferme` (second tour) : la main cède plus tôt."""
    """Corrige `act` en place. `objet` : points de l'objet tenu dans son repère (controle_anim.points_objet) ; `roule` : la main peut
    tourner autour de l'axe x de l'objet (fût, manche) — faux pour les objets du quotidien, tenus par leurs faces."""
    sq = C.Squelette(arm)
    N = sq.N
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = act
    if getattr(act, "slots", None):
        ad.action_slot = act.slots[0]
    os_ = arm.data.bones
    parent = {b.name: b.parent.name if b.parent else None for b in os_}
    rel = {b.name: (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent else b.matrix_local.copy() for b in os_}
    debut, fin = (int(round(x)) for x in act.frame_range)
    poses = []
    for k in range(debut, fin + 1):
        bpy.context.scene.frame_set(k)
        poses.append(Pose(arm, rel, parent, {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}))
    n = len(poses)
    Q0 = {k: sq.repos[k].to_quaternion() for k in N}
    D = lambda f, k: f.rot(N[k]) @ Q0[k].inverted()
    a_objet = "objet" in os_ and objet is not None
    if "objet" in os_:
        obj0 = arm.matrix_world @ os_["objet"].matrix_local
        axes = Matrix((sq.devant, sq.gauche, Z)).transposed()
        obj0q = obj0.to_quaternion()
        pts_loc = [obj0.inverted() @ (obj0.translation + axes @ p) for p in objet] if a_objet else []
    L = {c: ((sq.repos[f"avant_{c}"].translation - sq.repos[f"bras_{c}"].translation).length,
             (sq.repos[f"main_{c}"].translation - sq.repos[f"avant_{c}"].translation).length,
             (sq.repos[f"jambe_{c}"].translation - sq.repos[f"cuisse_{c}"].translation).length,
             (sq.repos[f"pied_{c}"].translation - sq.repos[f"jambe_{c}"].translation).length) for c in "dg"}

    def jambe(f, c, cheville, genou_vers):
        """Place cuisse et mollet pour que la cheville soit à `cheville`, le genou du côté de `genou_vers` ; le pied garde son orientation."""
        r = sq.ref[c]
        S = f.pos(N[f"cuisse_{c}"])
        q_pied = f.rot(N[f"pied_{c}"])
        G, F = deux_os(S, cheville, L[c][2], L[c][3], genou_vers - S)
        u, v = (G - S).normalized(), (F - G).normalized()
        h = u.cross(v)
        h = h.normalized() if h.length > .05 else perp(D(f, f"cuisse_{c}") @ r["g0"], u)
        f.place(N[f"cuisse_{c}"], tourne(r["u0"], r["g0"], u, h) @ Q0[f"cuisse_{c}"])
        f.place(N[f"jambe_{c}"], tourne(r["v0"], r["g0"], v, perp(h, v)) @ Q0[f"jambe_{c}"])
        f.place(N[f"pied_{c}"], q_pied)

    # ---- mains et objet : relevés avant toute retouche du corps
    mains, objets = {}, []
    for c in "dg":
        mains[c] = [(f.pos(N[f"main_{c}"]), f.rot(N[f"main_{c}"])) for f in poses]
    if "objet" in os_:
        objets = [(f.pos("objet"), f.rot("objet") @ obj0q.inverted()) for f in poses]
    paume_loc = {c: Q0[f"main_{c}"].inverted() @ (sq.repos[f"majeur_{c}"].translation - sq.repos[f"main_{c}"].translation) * .8 for c in "dg"}
    paume = lambda c, k: mains[c][k][0] + mains[c][k][1] @ paume_loc[c]

    def points_de(k):
        p, q = objets[k]
        return [p + q @ (obj0q @ x) for x in pts_loc]

    tient = {c: [False] * n for c in "dg"}
    if a_objet:
        for k in range(n):
            pts = points_de(k)
            for c in "dg":
                G = paume(c, k)
                tient[c][k] = min((q - G).length for q in pts) < .11

    # où chaque paume est posée sur l'objet, avant toute retouche
    sur_objet = {c: [objets[k][1].inverted() @ (paume(c, k) - objets[k][0]) for k in range(n)] for c in "dg"} if a_objet else {}

    def reprend_prise(c):
        """La paume revient à sa place sur l'objet (bras replacé par le même coude, l'orientation de la main gardée)."""
        r = sq.ref[c]
        ecart = []
        for k, f in enumerate(poses):
            d = Vector((0, 0, 0))
            if tient[c][k]:
                H, q = f.pos(N[f"main_{c}"]), f.rot(N[f"main_{c}"])
                d = objets[k][0] + objets[k][1] @ sur_objet[c][k] - (H + q @ paume_loc[c])
                if d.length < .015:
                    d = Vector((0, 0, 0))
            ecart.append(list(d))
        ecart = lisse(np.array(ecart), 1.0)
        for f, d in zip(poses, ecart):
            d = Vector(d)
            if d.length < .004:
                continue
            S, E, H = (f.pos(N[x]) for x in (f"bras_{c}", f"avant_{c}", f"main_{c}"))
            q, q_bras, q_av = f.rot(N[f"main_{c}"]), f.rot(N[f"bras_{c}"]), f.rot(N[f"avant_{c}"])
            E2, H2 = deux_os(S, H + d, (E - S).length, (H - E).length, E - S)
            a0, a1 = (E - S).normalized(), (E2 - S).normalized()
            f.place(N[f"bras_{c}"], a0.rotation_difference(a1) @ q_bras)
            b0 = (f.pos(N[f"main_{c}"]) - f.pos(N[f"avant_{c}"])).normalized()
            f.place(N[f"avant_{c}"], b0.rotation_difference((H2 - E2).normalized()) @ f.rot(N[f"avant_{c}"]))
            f.place(N[f"main_{c}"], q)

    # ---- 1. le bassin : genoux et pieds hors du sol
    def creux(f):
        d = [sq.sol - .012 - f.pos(N[f"jambe_{c}"]).z for c in "dg"] + [sq.sol + sq.ref[c]["cheville_z"] - .02 - f.pos(N[f"pied_{c}"]).z for c in "dg"]
        return max(0.0, *d)
    for passe in range(3):
      montee = enveloppe([creux(f) for f in poses])
      for k, f in enumerate(poses):
        if montee[k] > .004:
            cibles = {c: (f.pos(N[f"pied_{c}"]), f.pos(N[f"jambe_{c}"])) for c in "dg"}
            f.place(N["bassin"], p=f.pos(N["bassin"]) + Z * float(montee[k]))
            for c in "dg":
                pied, genou = cibles[c]
                pied = Vector((pied.x, pied.y, max(pied.z, sq.sol + sq.ref[c]["cheville_z"] - .01)))
                jambe(f, c, pied, genou + Z * float(montee[k]))

    # ---- 2. l'objet tenu : basculé autour de la main pour sortir du sol
    if a_objet:
        sous = [max(0.0, sq.sol + .01 - min(q.z for q in points_de(k))) for k in range(n)]
        if basculer and max(sous) > .02:
            bascule, leve = np.zeros(n), np.zeros(n)
            pivots = []
            for k in range(n):
                tenants = [c for c in "dg" if tient[c][k]]
                G = paume(tenants[0], k) if tenants else objets[k][0]
                pivots.append(G)
                if not sous[k]:
                    continue
                pire = min(points_de(k), key=lambda q: q.z)
                bras_levier = (pire - G).xy.length
                if tenants and (pire - G).length > .25:
                    l = (pire - G).length
                    z = max(-1.0, min(1.0, (pire.z - G.z) / l))
                    vise = max(-1.0, min(1.0, (sq.sol + .01 - G.z) / l))
                    bascule[k] = max(0.0, min(math.radians(75), math.asin(vise) - math.asin(z))) if bras_levier > .03 else 0.0
            bascule = enveloppe(bascule)

            def bascule_objet(k):
                G = pivots[k]
                pire = min(points_de(k), key=lambda q: q.z)
                axe = (pire - G).cross(Z)
                if bascule[k] < .01 or axe.length < 1e-4:
                    return
                q = Quaternion(axe.normalized(), float(bascule[k]))
                objets[k] = (G + q @ (objets[k][0] - G), q @ objets[k][1])
                for c in "dg":
                    if tient[c][k]:
                        p, qm = mains[c][k]
                        mains[c][k] = (G + q @ (p - G), q @ qm)
            for k in range(n):
                bascule_objet(k)
            leve = enveloppe([max(0.0, sq.sol + .01 - min(q.z for q in points_de(k))) for k in range(n)])
            for k in range(n):
                d = Z * float(leve[k])
                objets[k] = (objets[k][0] + d, objets[k][1])
                for c in "dg":
                    if tient[c][k]:
                        mains[c][k] = (mains[c][k][0] + d, mains[c][k][1])

    # ---- 2 bis. une main sous le sol remonte, l'objet tenu avec elle
    for c in "dg":
        monte = enveloppe([max(0.0, sq.sol + .035 - mains[c][k][0].z) for k in range(n)], 3, 1.5)
        for k in range(n):
            if monte[k] > .003:
                d = Z * float(monte[k])
                mains[c][k] = (mains[c][k][0] + d, mains[c][k][1])
                if objets and tient[c][k]:
                    objets[k] = (objets[k][0] + d, objets[k][1])

    # ---- 3. les clavicules suivent le bras levé
    for k, f in enumerate(poses):
        haut = D(f, "torse") @ Z
        for c in "dg":
            S = f.pos(N[f"bras_{c}"])
            vers_main = (mains[c][k][0] - S).normalized()
            levee = math.degrees(vers_main.angle(-haut, 0.0))
            if levee > 100:
                de = min(16.0, (levee - 100) * .4)
                nom = N[f"clavicule_{c}"]
                axe = (S - f.pos(nom)).normalized().cross(haut)
                if axe.length > 1e-4:
                    f.place(nom, Quaternion(axe.normalized(), math.radians(de)) @ f.rot(nom))

    # ---- 4. pied posé qui glisse : marche sur place, même vitesse au sol pendant tout l'appui ; ailleurs, le pied qui se déplace se lève
    contact = {c: [] for c in "dg"}
    for f in poses:
        for c in "dg":
            z = f.pos(N[f"pied_{c}"]).z - sq.sol - sq.ref[c]["cheville_z"]
            o = f.pos(N[f"orteil_{c}"]).z - sq.sol - sq.ref[c]["orteil_z"]
            contact[c].append(z < .02 and o < .03)
    pieds = {c: [f.pos(N[f"pied_{c}"]) for f in poses] for c in "dg"}
    vit = [(pieds[c][k] - pieds[c][k - 1]).xy for c in "dg" for k in range(1, n) if contact[c][k] and contact[c][k - 1]]
    if vit:
        med = Vector((float(np.median([v.x for v in vit])), float(np.median([v.y for v in vit]))))
        marche = med.length > .006
        for c in "dg":
            if marche and max((v - med).length for v in vit) > .015:
                k = 0
                while k < n:
                    j = k
                    while contact[c][k] and j + 1 < n and contact[c][j + 1]:
                        j += 1
                    if j > k:
                        mil = (k + j) / 2
                        centre = sum((pieds[c][i].xy for i in range(k, j + 1)), Vector((0, 0))) / (j - k + 1)
                        for i in range(k, j + 1):
                            x, y = centre + med * (i - mil)
                            jambe(poses[i], c, Vector((x, y, pieds[c][i].z)), poses[i].pos(N[f"jambe_{c}"]))
                    k = j + 1
            elif not marche:
                bouge = [contact[c][k] and (pieds[c][k] - pieds[c][max(k - 1, 0)]).xy.length > .009 for k in range(n)]
                k = 1
                while k < n:
                    if not bouge[k]:
                        k += 1
                        continue
                    j = k
                    while j + 1 < n and (bouge[j + 1] or (j + 2 < n and bouge[j + 2])):
                        j += 1
                    haut = min(.08, max(.035, .25 * (pieds[c][j] - pieds[c][k - 1]).xy.length))
                    for i in range(k, j + 1):
                        u = (i - k + 1) / (j - k + 2)
                        jambe(poses[i], c, pieds[c][i] + Z * haut * min(1.0, 1.6 * math.sin(math.pi * u)), poses[i].pos(N[f"jambe_{c}"]))
                    k = j + 1

    # ---- 5. chevilles, orteils, genoux et tête dans leur jeu
    def cheville(f, c):
        r = sq.ref[c]
        v = (f.pos(N[f"pied_{c}"]) - f.pos(N[f"jambe_{c}"])).normalized()
        plante = (f.pos(N[f"orteil_{c}"]) - f.pos(N[f"pied_{c}"])).normalized()
        a = math.degrees(v.angle(plante, 0.0)) - r["cheville0"]
        axe = v.cross(plante)
        if abs(a) > 36 and axe.length > 1e-4:
            f.place(N[f"pied_{c}"], Quaternion(axe.normalized(), math.radians(-(a - math.copysign(36, a)))) @ f.rot(N[f"pied_{c}"]))

    def manque_orteil(f, c):
        return sq.sol + sq.ref[c]["orteil_z"] - .015 - f.pos(N[f"orteil_{c}"]).z
    for passe in range(3):
        for c in "dg":
            for f in poses:
                cheville(f, c)
            # un orteil encore sous le sol : la jambe remonte le pied (la cheville est déjà au bout de son jeu)
            monte = enveloppe([max(0.0, manque_orteil(f, c)) for f in poses], 2, 1.2)
            for f, h in zip(poses, monte):
                if h > .004:
                    jambe(f, c, f.pos(N[f"pied_{c}"]) + Z * float(h), f.pos(N[f"jambe_{c}"]) + Z * float(h) * .5)
        montee = enveloppe([creux(f) for f in poses])
        for k, f in enumerate(poses):
            if montee[k] > .004:
                cibles = {c: (f.pos(N[f"pied_{c}"]), f.pos(N[f"jambe_{c}"])) for c in "dg"}
                f.place(N["bassin"], p=f.pos(N["bassin"]) + Z * float(montee[k]))
                for c in "dg":
                    pied, genou = cibles[c]
                    jambe(f, c, pied, genou + Z * float(montee[k]))
    for f in poses:
        for c in "dg":
            cheville(f, c)
        rel_t = D(f, "torse").inverted() @ D(f, "tete")
        a = C.ecart_rot(rel_t)
        if a > 52:
            vise = 52 + 16 * math.tanh((a - 52) / 16)
            doux = D(f, "torse") @ Quaternion().slerp(rel_t if rel_t.w >= 0 else -rel_t, vise / a)
            f.place(N["tete"], doux @ Q0["tete"])

    # ---- 6. mains (et objet) trop brusques : adoucies là où cela arrive
    if n > 4:
        brusque = np.zeros(n)
        for c in "dg":
            for k in range(1, n):
                a = math.degrees(mains[c][k][1].rotation_difference(mains[c][k - 1][1]).angle) % 360
                d = (mains[c][k][0] - mains[c][k - 1][0]).length
                if min(a, 360 - a) > 30 or d > .14:
                    brusque[max(0, k - 3):k + 3] = 1
        if brusque.any():
            poids = np.clip(lisse(enveloppe(brusque, 2, 1.0), 1.0), 0, 1)

            def adoucit(suite):
                P = np.array([list(p) for p, _ in suite])
                q = np.array([list(x) for _, x in suite])
                for i in range(1, n):
                    if q[i] @ q[i - 1] < 0:
                        q[i] = -q[i]
                Ps, qs = lisse(P, 1.6), norme(lisse(q, 1.6))
                return [(Vector(P[i] + (Ps[i] - P[i]) * poids[i]), Quaternion(q[i]).slerp(Quaternion(qs[i]), float(poids[i]))) for i in range(n)]
            for c in "dg":
                mains[c] = adoucit(mains[c])
            if objets:
                objets = adoucit(objets)

    # ---- 7. les bras
    for c in "dg":
        r = sq.ref[c]
        cadres = []
        for k, f in enumerate(poses):
            S, E = f.pos(N[f"bras_{c}"]), f.pos(N[f"avant_{c}"])
            H, q = mains[c][k]
            Dm = q @ Q0[f"main_{c}"].inverted()
            L1, L2 = (E - S).length, (f.pos(N[f"main_{c}"]) - E).length
            H = ecarte(S, H, L1, L2)
            mains[c][k] = (H, q)
            u = (H - S).normalized()
            G = H + q @ paume_loc[c]
            a_ = (E - S).normalized()
            porte = D(f, f"bras_{c}") @ r["h0"]
            axe = (objets[k][1] @ sq.devant).normalized() if (tient[c][k] and roule) else (H - E).normalized()
            haut_tete = f.pos(N["tete"]) + D(f, "tete") @ Z * .055 * sq.h
            bassin, cou = f.pos(N["bassin"]), f.pos(N["cou"])
            caps = [(np.array(a), np.array(b), r_ * sq.h) for a, b, r_ in (
                (bassin, cou, .065), (f.pos(N["tete"]), haut_tete, .055),
                (f.pos(N["cuisse_d"]), f.pos(N["jambe_d"]), .040), (f.pos(N["cuisse_g"]), f.pos(N["jambe_g"]), .040))]
            o_ = "g" if c == "d" else "d"
            e_, a2, h2 = (f.pos(N[x]) for x in (f"avant_{o_}", f"bras_{o_}", f"main_{o_}"))
            d2 = f.pos(N[f"majeur_{o_}"])
            autre = [(np.array(a2.lerp(e_, .35)), np.array(e_), .052 * sq.h), (np.array(e_), np.array(h2), .047 * sq.h),
                     (np.array(h2), np.array(d2), .044 * sq.h)]
            tronc = D(f, "torse")
            cadres.append({"autre": autre, "sol": sq.sol, "a0": tronc @ r["a0"], "h0": tronc @ r["h0"], "S": S, "H": H, "G": G if tient[c][k] else H, "L1": L1, "L2": L2, "axe": axe, "pole": perp(E - S, u), "porte": porte,
                           "pouce": Dm @ r["pouce"], "doigts": Dm @ (sq.repos[f"majeur_{c}"].translation - sq.repos[f"main_{c}"].translation).normalized(),
                           "paume": (sq.repos[f"majeur_{c}"].translation - sq.repos[f"main_{c}"].translation).length, "tient": tient[c][k],
                           "roule": True, "capsules": caps,
                           "rayon_coude": .088 * sq.h, "devant": D(f, "torse") @ sq.devant})
        choix = choisit([cout_bras(sq, c, x) for x in cadres])
        finales = []
        for k, (f, x) in enumerate(zip(poses, cadres)):
            piv, rou = float(choix[k][0]), float(choix[k][1])
            S, H, q = x["S"], x["H"], mains[c][k][1]
            qr = Quaternion(x["axe"], rou)
            H2 = x["G"] + qr @ (H - x["G"])
            q2 = qr @ q
            u = (H2 - S).normalized()
            pole = Quaternion(u, piv) @ perp(x["pole"], u)
            E, H3 = deux_os(S, H2, x["L1"], x["L2"], pole)
            a1, b1 = (E - S).normalized(), (H3 - E).normalized()
            pli = math.degrees(a1.angle(b1, 0.0))
            w = min(max((pli - 12) / 17, 0), 1)
            droit = perp(x["porte"], a1)
            n1 = (perp(a1.cross(b1), a1) * w + droit * (1 - w)).normalized() if pli > 1 else droit
            finales.append((a1, b1, n1, H3, q2, pole))

        # ce qui dépasse encore : la main cède (torsion, puis poignet), autour de la paume
        def torsion(q_, b1, n1):
            charn = tourne(r["b0"], r["h0"], b1, perp(n1, b1))
            return angle_signe(perp(charn @ r["neutre"], b1), perp((q_ @ Q0[f"main_{c}"].inverted()) @ r["pouce"], b1), b1)
        doigts0 = (sq.repos[f"majeur_{c}"].translation - sq.repos[f"main_{c}"].translation).normalized()

        def rot_de(v):
            v = Vector(v)
            return Quaternion(v.normalized(), v.length) if v.length > 1e-5 else Quaternion()
        plis = []
        for a1, b1, n1, H3, q2, pole in finales:
            doigts = (q2 @ Q0[f"main_{c}"].inverted()) @ doigts0
            pliure = math.degrees(b1.angle(doigts, 0.0)) - r["poignet0"]
            axe_p = b1.cross(doigts)
            plis.append(axe_p.normalized() * -math.radians(max(0.0, pliure - (64 if ferme else 76))) if axe_p.length > 1e-4 else Vector())
        plis = lisse(np.array([list(v) for v in plis]), .8)
        pron = suivi([torsion(rot_de(v_) @ q2, b1, n1) for v_, (_, b1, n1, _, q2, _) in zip(plis, finales)])
        limite = math.radians(96 if ferme else 110)
        cedes = lisse(np.clip(pron, -limite, limite) - pron, 1.2)
        for _ in range(2):
            cedes = cedes + lisse(np.clip(pron + cedes, -limite, limite) - (pron + cedes), .6)
        roules = []
        for k, (f, t_, v_, (a1, b1, n1, H3, q2, pole)) in enumerate(zip(poses, cedes, plis, finales)):
            cede = Quaternion(b1, float(t_)) @ rot_de(v_)
            S = cadres[k]["S"]
            G_ = H3 + q2 @ paume_loc[c] if tient[c][k] else H3
            H4 = G_ + cede @ (H3 - G_)
            q3 = cede @ q2
            if (H4 - H3).length > .002:
                E, H4 = deux_os(S, H4, cadres[k]["L1"], cadres[k]["L2"], pole)
                a1, b1 = (E - S).normalized(), (H4 - E).normalized()
                if math.degrees(a1.angle(b1, 0.0)) > 20:
                    n1 = a1.cross(b1).normalized()
            roules.append((a1, b1, n1, q3))
        # l'avant-bras prend l'essentiel de la torsion de la main : sans os de vrille, ce qui reste au poignet le tord à la peau
        def a_prendre(q_, b1, n1):
            charn = tourne(r["b0"], r["h0"], b1, perp(n1, b1))
            return angle_signe(perp(charn @ r["pouce"], b1), perp((q_ @ Q0[f"main_{c}"].inverted()) @ r["pouce"], b1), b1)
        prise_av = lisse(np.clip(suivi([a_prendre(q3, b1, n1) for _, b1, n1, q3 in roules]) * .85, -math.radians(105), math.radians(105)), 1.5)
        for f, t_, (a1, b1, n1, q3) in zip(poses, prise_av, roules):
            f.place(N[f"bras_{c}"], tourne(r["a0"], r["h0"], a1, perp(n1, a1)) @ Q0[f"bras_{c}"])
            charn = tourne(r["b0"], r["h0"], b1, perp(n1, b1))
            ref = Quaternion(b1, float(t_)) @ perp(charn @ r["pouce"], b1)
            f.place(N[f"avant_{c}"], tourne(r["b0"], r["pouce"], b1, ref) @ Q0[f"avant_{c}"])
            f.place(N[f"main_{c}"], q3)

    if objets:
        for f, (p, q) in zip(poses, objets):
            f.place("objet", q @ obj0q, p)

    # ---- 8. aucune articulation ne claque : la rotation locale est lissée là où elle va plus vite qu'un corps
    for nom in [N[k] for c in "dg" for k in (f"bras_{c}", f"avant_{c}", f"main_{c}")] + [N["tete"]]:
        adoucis_os(poses, nom)
    if a_objet:
        for c in "dg":
            reprend_prise(c)
        for nom in [N[k] for c in "dg" for k in (f"bras_{c}", f"avant_{c}")]:
            adoucis_os(poses, nom)
    for c in "dg":
        pont(poses, sq, c)
        adoucis_os(poses, N[f"main_{c}"])
        if a_objet:
            reprend_prise(c)
            adoucis_os(poses, N[f"avant_{c}"])

    for c in "dg":
        charniere(poses, sq, c)
        adoucis_os(poses, N[f"bras_{c}"])
        if ferme:                                  # au premier tour il y a trop à céder : la paume quitterait sa prise
            borne_torsion(poses, sq, c)

    for c in "dg":
        decroise(poses, sq, c)

    # ---- 9. tenu d'une seule main, l'objet la suit : les lissages la font traîner derrière lui dans les gestes vifs (lancer)
    if a_objet:
        ecart = np.zeros((n, 3))
        seule = [None] * n
        for k, f in enumerate(poses):
            tenants = [c for c in "dg" if tient[c][k]]
            if len(tenants) == 1:
                c = seule[k] = tenants[0]
                G = f.pos(N[f"main_{c}"]) + f.rot(N[f"main_{c}"]) @ paume_loc[c]
                ecart[k] = list(G - (f.pos("objet") + (f.rot("objet") @ obj0q.inverted()) @ sur_objet[c][k]))
        tenues = [k for k in range(n) if seule[k]]
        if tenues and np.abs(ecart).max() > .015:
            for k in range(n):
                if not seule[k] and not any(tient[c][k] for c in "dg"):     # juste lâché : l'écart s'efface en quelques images
                    proche = min(tenues, key=lambda i: abs(i - k))
                    ecart[k] = ecart[proche] * max(0.0, 1 - abs(k - proche) / 6)
            for f, d in zip(poses, lisse(ecart, .6)):
                if np.linalg.norm(d) > .002:
                    f.place("objet", f.rot("objet"), f.pos("objet") + Vector(d))

    # ---- écriture
    touches = sorted({b for f in poses for b in f.touches})
    avant_q = {}
    for k, f in enumerate(poses):
        for b in touches:
            pb = arm.pose.bones[b]
            loc, q, _ = f.basis[b].decompose()
            if b in avant_q:
                q.make_compatible(avant_q[b])
            avant_q[b] = q
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=debut + k)
            if b in (N["bassin"], "objet"):
                pb.location = loc
                pb.keyframe_insert("location", frame=debut + k)
    return len(touches)


def pont(poses, sq, c, long_max=9):
    """Un défaut de main de quelques images (bras qui passe d'une pose à l'autre) : la main va tout droit
    de l'image saine d'avant à l'image saine d'après."""
    r, N, n = sq.ref[c], sq.N, len(poses)
    Q0 = {k: sq.repos[k].to_quaternion() for k in N}
    pouce_r = r["pouce"]
    doigts_r = (sq.repos[f"majeur_{c}"].translation - sq.repos[f"main_{c}"].translation).normalized()
    mauvais = []
    for f in poses:
        S, E, H = (f.pos(N[x]) for x in (f"bras_{c}", f"avant_{c}", f"main_{c}"))
        a, b = (E - S).normalized(), (H - E).normalized()
        D = f.rot(N[f"main_{c}"]) @ Q0[f"main_{c}"].inverted()
        porte = perp((f.rot(N[f"bras_{c}"]) @ Q0[f"bras_{c}"].inverted()) @ r["h0"], a)
        n1 = a.cross(b).normalized() if math.degrees(a.angle(b, 0.0)) > C.NEUTRE_SANS_PLI else porte
        charn = tourne(r["b0"], r["h0"], b, perp(n1, b))
        prono = math.degrees(perp(charn @ r["neutre"], b).angle(perp(D @ pouce_r, b), 0.0))
        plie = math.degrees(b.angle(D @ doigts_r, 0.0)) - r["poignet0"]
        mauvais.append(prono > 116 or plie > 83)
    k = 0
    while k < n:
        if not mauvais[k]:
            k += 1
            continue
        j = k
        while j + 1 < n and (mauvais[j + 1] or (j + 2 < n and mauvais[j + 2])):
            j += 1
        i0, i1 = max(k - 3, 0), min(j + 3, n - 1)
        if j - k < long_max and not (mauvais[i0] and mauvais[i1]):
            if mauvais[i0]:
                i0 = i1
            if mauvais[i1]:
                i1 = i0
            for nom in (N[f"main_{c}"],):
                qa, qb = poses[i0].basis[nom].to_quaternion(), poses[i1].basis[nom].to_quaternion()
                debut, fin_ = max(k - 2, 0), min(j + 2, n - 1)
                for i in range(debut, fin_ + 1):
                    u = 0.0 if i1 == i0 else min(max((i - i0) / (i1 - i0), 0.0), 1.0)
                    loc, _, ech = poses[i].basis[nom].decompose()
                    poses[i].basis[nom] = Matrix.LocRotScale(loc, qa.slerp(qb, u * u * (3 - 2 * u)), ech)
                    poses[i].cache.clear()
                    poses[i].touches.add(nom)
        k = j + 1


def borne_torsion(poses, sq, c, limite=math.radians(108)):
    """Dernier filet : ce que les lissages ont remis de torsion au-delà de la limite, la main le cède (autour de l'avant-bras)."""
    r, N = sq.ref[c], sq.N
    q_bras0, q_main0 = sq.repos[f"bras_{c}"].to_quaternion(), sq.repos[f"main_{c}"].to_quaternion()
    axes, tors = [], []
    for f in poses:
        S, E, H = (f.pos(N[x]) for x in (f"bras_{c}", f"avant_{c}", f"main_{c}"))
        a, b = (E - S).normalized(), (H - E).normalized()
        porte = perp((f.rot(N[f"bras_{c}"]) @ q_bras0.inverted()) @ r["h0"], a)
        n1 = a.cross(b).normalized() if math.degrees(a.angle(b, 0.0)) > C.NEUTRE_SANS_PLI else porte
        charn = tourne(r["b0"], r["h0"], b, perp(n1, b))
        D = f.rot(N[f"main_{c}"]) @ q_main0.inverted()
        axes.append(b)
        tors.append(angle_signe(perp(charn @ r["neutre"], b), perp(D @ r["pouce"], b), b))
    tors = suivi(tors)
    cede = lisse(np.clip(tors, -limite, limite) - tors, 1.0)
    cede = cede + lisse(np.clip(tors + cede, -limite, limite) - (tors + cede), .6)
    for f, b, t in zip(poses, axes, cede):
        if abs(t) > 1e-3:
            f.place(N[f"main_{c}"], Quaternion(b, float(t)) @ f.rot(N[f"main_{c}"]))


def decroise(poses, sq, c):
    """La main passe à travers l'avant-bras d'en face : le poignet s'en écarte de ce qu'il faut (quelques millimètres à un
    ou deux centimètres), sans à-coup. La main garde son orientation."""
    N, o = sq.N, "g" if c == "d" else "d"
    rayon = (C.RAYONS["main"] + C.RAYONS["avant-bras"]) * sq.h - .05           # le contrôle refuse à partir de 6 cm
    pousse = []
    for f in poses:
        H, M, E, W = (f.pos(N[x]) for x in (f"main_{c}", f"majeur_{c}", f"avant_{o}", f"main_{o}"))
        d = min((H.lerp(M, t / 4) - E.lerp(W, u / 12) for t in range(5) for u in range(13)), key=lambda v: v.length)
        pousse.append(list(d.normalized() * (rayon - d.length)) if 1e-4 < d.length < rayon else [0.0, 0.0, 0.0])
    if not np.any(pousse):
        return
    for f, v in zip(poses, lisse(np.array(pousse), 1.2) * 1.3):
        v = Vector(v)
        if v.length < .002:
            continue
        S, E, H = (f.pos(N[x]) for x in (f"bras_{c}", f"avant_{c}", f"main_{c}"))
        E2, H2 = deux_os(S, H + v, (E - S).length, (H - E).length, perp(E - S, (H - S).normalized()))
        garde = f.rot(N[f"main_{c}"])
        f.place(N[f"bras_{c}"], (E - S).rotation_difference(E2 - S) @ f.rot(N[f"bras_{c}"]))
        E, H = f.pos(N[f"avant_{c}"]), f.pos(N[f"main_{c}"])
        f.place(N[f"avant_{c}"], (H - E).rotation_difference(H2 - E) @ f.rot(N[f"avant_{c}"]))
        f.place(N[f"main_{c}"], garde)


def charniere(poses, sq, c, jeu=math.radians(14)):
    """Le bras tourne sur son axe pour que le coude plie dans son plan (les lissages l'en écartent un peu), sans à-coup."""
    r, N = sq.ref[c], sq.N
    q0 = sq.repos[f"bras_{c}"].to_quaternion()
    axes, tours = [], []
    for f in poses:
        S, E, H = (f.pos(N[x]) for x in (f"bras_{c}", f"avant_{c}", f"main_{c}"))
        a, b = (E - S).normalized(), (H - E).normalized()
        t = 0.0
        if math.degrees(a.angle(b, 0.0)) > C.NEUTRE_SANS_PLI - 4:
            porte = perp((f.rot(N[f"bras_{c}"]) @ q0.inverted()) @ r["h0"], a)
            ecart = angle_signe(porte, a.cross(b).normalized(), a)
            if abs(ecart) > jeu:
                t = ecart - math.copysign(jeu, ecart)
        axes.append(a)
        tours.append(t)
    tours = suivi(tours)
    if not np.any(tours):
        return
    tours = lisse(tours, 1.0)
    for f, a, t in zip(poses, axes, tours):
        if abs(t) < 1e-3:
            continue
        garde = f.rot(N[f"avant_{c}"]), f.rot(N[f"main_{c}"])
        f.place(N[f"bras_{c}"], Quaternion(a, float(t)) @ f.rot(N[f"bras_{c}"]))
        f.place(N[f"avant_{c}"], garde[0])
        f.place(N[f"main_{c}"], garde[1])


def adoucis_os(poses, nom, vmax=40.0, jmax=34.0):
    """Lisse la rotation locale de l'os autour des images où elle saute (vitesse ou à-coup au-delà d'un corps), le reste ne bouge pas."""
    n = len(poses)
    if n < 4:
        return
    q = np.array([list(f.basis[nom].to_quaternion()) for f in poses])
    for i in range(1, n):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    change = False
    for _ in range(6):
        pas = [Quaternion(q[i]).rotation_difference(Quaternion(q[i - 1])) for i in range(1, n)]
        vit = np.array([list(C.vecteur_rot(x)) for x in pas])
        v = np.linalg.norm(vit, axis=1)
        j = np.r_[0, np.linalg.norm(np.diff(vit, axis=0), axis=1)]
        trop = np.r_[0, (v > vmax) | (j > jmax)].astype(float)
        if not trop.any():
            break
        poids = np.clip(lisse(enveloppe(trop, 2, .8), .8), 0, 1)[:, None]
        q = norme(q + (lisse(q, 1.2) - q) * poids)
        change = True
    if change:
        for f, x in zip(poses, q):
            loc, _, ech = f.basis[nom].decompose()
            f.basis[nom] = Matrix.LocRotScale(loc, Quaternion(x), ech)
            f.cache.clear()
            f.touches.add(nom)


# ---------------------------------------------------------------- essai
def prise(arm, act, sq, points):
    """Distance de chaque paume à l'objet, image par image."""
    os_ = arm.data.bones["objet"]
    au_repos = arm.matrix_world @ os_.matrix_local
    axes = Matrix((sq.devant, sq.gauche, Z)).transposed()
    depart = [au_repos.translation + axes @ p for p in points]
    ad = arm.animation_data
    ad.action = act
    ad.action_slot = act.slots[0]
    out = []
    for k in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        bpy.context.scene.frame_set(k)
        m = arm.matrix_world @ arm.pose.bones["objet"].matrix @ au_repos.inverted()
        pts = [m @ q for q in depart]
        ligne = []
        for c in "dg":
            main_ = arm.matrix_world @ arm.pose.bones[sq.N[f"main_{c}"]].head
            majeur = arm.matrix_world @ arm.pose.bones[sq.N[f"majeur_{c}"]].head
            G = main_.lerp(majeur, .8)
            ligne.append(min((q - G).length for q in pts))
        out.append(ligne)
    return np.array(out)


def essai(fichiers, rapport=None):
    seuils = C.limites()
    bilan, compte = {}, {}
    for chemin in fichiers:
        base = os.path.basename(chemin)
        objet = C.points_objet(base[2:-4]) if base.startswith("A_") and base.lower().endswith(".glb") else None
        arm = C.ouvre(chemin)
        repos_actes = [(t.strips[0].action) for t in (arm.animation_data.nla_tracks if arm.animation_data else []) if t.strips]
        actes = repos_actes or list(bpy.data.actions)
        if arm.animation_data:
            for t in list(arm.animation_data.nla_tracks):
                arm.animation_data.nla_tracks.remove(t)
        for act in actes:
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix()
            avant = C.mesure_action(arm, act, objet=objet)
            suit = objet is not None and "objet" in arm.data.bones
            if suit:
                sq = C.Squelette(arm)
                tenait, r0 = prise(arm, act, sq, objet) < .08, places(arm, act, sq)
            corrige_action(arm, act, objet=objet, roule=not base.startswith("A_secteur"))
            apres = C.mesure_action(arm, act, objet=objet)
            cle = f"{base}|{act.name}"
            bilan[cle] = {"avant": avant, "apres": apres}
            if suit:
                bilan[cle]["prise_cm"] = round(glisse_prise(tenait, r0, places(arm, act, C.Squelette(arm))), 1)
            for k, v, s, *_ in C.verdict(avant, seuils):
                compte.setdefault(k, [0, 0])[0] += 1
            for k, v, s, *_ in C.verdict(apres, seuils):
                compte.setdefault(k, [0, 0])[1] += 1
        print(f"NATUREL {base} : {len(actes)} clips", flush=True)
    refus = [sum(1 for x in bilan.values() if C.verdict(x[q], seuils)) for q in ("avant", "apres")]
    for k, (a, b) in sorted(compte.items(), key=lambda t: -t[1][0]):
        print(f"NATUREL   {k:20s} {a:5d} -> {b:5d}")
    print(f"NATUREL {len(bilan)} clips, refusés : {refus[0]} -> {refus[1]}")
    prises = sorted(((x.get("prise_cm", 0), k) for k, x in bilan.items()), reverse=True)
    print(f"NATUREL prise : {sum(1 for v, _ in prises if v > 4)} clips où une main change de plus de 4 cm sa place sur l'objet ; pires {prises[:4]}")
    if rapport:
        with open(rapport, "w", encoding="utf-8") as fh:
            json.dump(bilan, fh, ensure_ascii=False)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    rap = None
    if a[:1] == ["--rapport"]:
        rap, a = a[1], a[2:]
    essai(a, rap)
