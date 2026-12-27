"""Garde-fous des animations de personnages : mesure chaque image de chaque clip et refuse ce qu'un corps ne fait pas.

    blender -b --factory-startup --python-exit-code 1 -P blender/controle_anim.py -- [options] fichiers.glb|.fbx ...
      --repos squelette.fbx    squelette au repos (obligatoire pour les FBX d'animation seule : sans maillage, Blender prend
                               la première image pour repos)
      --rapport sortie.json    mesures de chaque clip
      --dette dette.json       défauts déjà connus : seuls un défaut nouveau ou aggravé fait échouer
      --ecrit-dette dette.json enregistre l'état présent comme dette connue (ne corrige rien)
      --revue dossier          planche de chaque clip refusé (mannequin schématique, deux angles, pire image)
      --etalonne sortie.json   distribution des mesures (sur des mouvements captés) pour régler les seuils

Code 1 si un clip est refusé. Squelettes reconnus : Rocketbox (passants) et noms du mannequin (Manny, MetaHuman).
Les seuils sont dans `data/anim/limites.json` ; ce que chaque mesure attrape est décrit dans `docs/ANIMATIONS_GARDE_FOUS.md`."""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

ICI = os.path.dirname(os.path.abspath(__file__))
FICHIER_LIMITES = os.path.join(ICI, "..", "data", "anim", "limites.json")
DETTE = os.path.join(ICI, "..", "data", "anim", "dette.json")
Z = Vector((0, 0, 1))
IPS = 30

# mesure -> (ce qu'elle dit, unité, sens) ; sens "max" : refus au-dessus du seuil
MESURES = {
    "pronation": ("avant-bras vrillé (pronation depuis le neutre du coude)", "°", "max"),
    "poignet_pli": ("poignet cassé", "°", "max"),
    "coude_pli": ("coude replié au-delà du possible", "°", "max"),
    "coude_travers": ("coude plié de travers ou à l'envers", "°", "max"),
    "genou_pli": ("genou replié au-delà du possible", "°", "max"),
    "genou_travers": ("genou plié de travers ou à l'envers", "°", "max"),
    "tete": ("cou et tête trop tournés par rapport au buste", "°", "max"),
    "colonne": ("buste trop tordu ou plié par rapport au bassin", "°", "max"),
    "epaule_arriere": ("bras passé derrière le dos", "°", "max"),
    "epaule_morte": ("bras levé haut sans que l'épaule monte", "°", "max"),
    "hanche_arriere": ("cuisse passée trop en arrière", "°", "max"),
    "cheville": ("cheville tordue", "°", "max"),
    "vitesse": ("membre qui claque (vitesse d'une articulation)", "°/image", "max"),
    "a_coup": ("à-coup (changement brusque de vitesse)", "°/image²", "max"),
    "glisse": ("pied posé qui glisse", "cm/image", "max"),
    "sous_sol": ("partie du corps sous le sol", "cm", "max"),
    "dans_le_corps": ("main ou avant-bras à travers le corps", "cm", "max"),
    "membres_croises": ("un membre passe à travers un autre (ou un coude, une jambe dans le buste)", "cm", "max"),
    "objet_dans_le_corps": ("l'objet tenu traverse le corps", "cm", "max"),
    "objet_sous_sol": ("l'objet tenu s'enfonce dans le sol", "cm", "max"),
    "desequilibre": ("debout immobile, poids hors des pieds", "cm", "max"),
    "fige": ("corps totalement figé (ni souffle ni balancement)", "s", "max"),
}
NEUTRE_SANS_PLI = 30.0      # sous ce pli du coude, le plan du coude ne se lit plus sur les positions : on suit l'os du bras


# rayons des membres, en parts de la hauteur à la base du crâne
RAYONS = {"bras": .028, "coude": .026, "avant-bras": .023, "main": .020, "cuisse": .040, "tibia": .030, "pied": .022, "buste": .060,
          "tête": .050}


def paires():
    """Couples de parties qui ne doivent pas se traverser. Exclus : main contre main (prises à deux mains), bras contre son propre côté,
    cuisse contre buste (assis, accroupi), et ce que mesure déjà `dans_le_corps` (mains et avant-bras dans buste, tête et cuisses)."""
    out = []
    bras, jambes = ("bras", "avant-bras", "main"), ("cuisse", "tibia", "pied")
    out += [(f"{a} d", f"{b} g") for a in bras for b in bras if not (a == b == "main")]
    out += [(f"{a} d", f"{b} g") for a in jambes for b in jambes]
    out += [(f"{a} {c}", "buste") for a in ("tibia", "pied", "coude") for c in "dg"]
    out += [(f"{a} {c}", f"tibia {j}") for a in ("main", "avant-bras") for c in "dg" for j in "dg"]
    return out


PAIRES = paires()


def ecart_segments(p1, q1, p2, q2):
    """Plus courte distance entre deux segments."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1.length_squared, d2.length_squared, d2.dot(r)
    if a <= 1e-9:
        s, t = 0.0, max(0.0, min(1.0, f / e)) if e > 1e-9 else 0.0
    else:
        c = d1.dot(r)
        if e <= 1e-9:
            s, t = max(0.0, min(1.0, -c / a)), 0.0
        else:
            b = d1.dot(d2)
            den = a * e - b * b
            s = max(0.0, min(1.0, (b * f - c * e) / den)) if den > 1e-9 else 0.0
            t = (b * s + f) / e
            if t < 0.0:
                s, t = max(0.0, min(1.0, -c / a)), 0.0
            elif t > 1.0:
                s, t = max(0.0, min(1.0, (b - c) / a)), 1.0
    return (p1 + d1 * s - (p2 + d2 * t)).length


def parties(P, haut_tete):
    d = {"buste": (P["bassin"].lerp(P["cou"], .1), P["bassin"].lerp(P["cou"], .85)), "tête": (P["tete"], haut_tete)}
    for c in "dg":
        d[f"bras {c}"] = (P[f"bras_{c}"].lerp(P[f"avant_{c}"], .35), P[f"avant_{c}"])
        d[f"coude {c}"] = (P[f"avant_{c}"], P[f"avant_{c}"])
        d[f"avant-bras {c}"] = (P[f"avant_{c}"], P[f"main_{c}"])
        d[f"main {c}"] = (P[f"main_{c}"], P[f"majeur_{c}"])
        d[f"cuisse {c}"] = (P[f"cuisse_{c}"].lerp(P[f"jambe_{c}"], .45), P[f"jambe_{c}"])
        d[f"tibia {c}"] = (P[f"jambe_{c}"], P[f"pied_{c}"])
        d[f"pied {c}"] = (P[f"pied_{c}"], P[f"orteil_{c}"])
    return d


def tolerances():
    """Ce que chaque couple s'enfonce déjà, sans défaut, dans les mouvements captés (capsules approchées)."""
    with open(FICHIER_LIMITES, encoding="utf-8") as f:
        return json.load(f).get("tolerances_paires", {})


def points_objet(nom):
    """Points du maillage de l'objet tenu dans A_<nom>.glb (repère de l'objet), ou None : arme inconnue, souple ou posée sur affût."""
    for fichier, cle in (("data/armes/referentiel.json", "armes"), ("data/modeles/secteur_bayou.json", "objets")):
        chemin = os.path.join(ICI, "..", fichier)
        if not os.path.exists(chemin):
            continue
        with open(chemin, encoding="utf-8") as f:
            fiche = json.load(f)[cle].get(nom)
        if not fiche or fiche.get("categorie") == "arme_de_position" or nom in ("fouet", "chaine", "fleau", "lasso"):
            continue
        glb = os.path.join(ICI, "..", fiche["fichiers"]["glb"])
        if not os.path.exists(glb):
            return None
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=glb)
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in bpy.data.objects if o.type == "MESH" and o.name != "Icosphere" for v in o.data.vertices]
        return pts[::max(1, len(pts) // 150)] or None
    return None


def limites(niveau="seuil"):
    """Seuils de refus (`seuil`) ou de relecture (`alerte`)."""
    with open(FICHIER_LIMITES, encoding="utf-8") as f:
        return {k: v[niveau] for k, v in json.load(f)["mesures"].items()}


def noms(os_):
    """Rôle -> nom d'os, ou None si le squelette n'est pas reconnu."""
    if "Bip01 Pelvis" in os_:
        d = {"bassin": "Bip01 Pelvis", "torse": "Bip01 Spine2", "cou": "Bip01 Neck", "tete": "Bip01 Head"}
        for c, k in (("d", "R"), ("g", "L")):
            d.update({f"clavicule_{c}": f"Bip01 {k} Clavicle", f"bras_{c}": f"Bip01 {k} UpperArm", f"avant_{c}": f"Bip01 {k} Forearm",
                      f"main_{c}": f"Bip01 {k} Hand", f"index_{c}": f"Bip01 {k} Finger1", f"majeur_{c}": f"Bip01 {k} Finger2",
                      f"petit_{c}": f"Bip01 {k} Finger4", f"cuisse_{c}": f"Bip01 {k} Thigh", f"jambe_{c}": f"Bip01 {k} Calf",
                      f"pied_{c}": f"Bip01 {k} Foot", f"orteil_{c}": f"Bip01 {k} Toe0"})
    elif "pelvis" in os_:
        d = {"bassin": "pelvis", "torse": "spine_04", "cou": "neck_01", "tete": "head"}
        for c, k in (("d", "r"), ("g", "l")):
            d.update({f"clavicule_{c}": f"clavicle_{k}", f"bras_{c}": f"upperarm_{k}", f"avant_{c}": f"lowerarm_{k}", f"main_{c}": f"hand_{k}",
                      f"index_{c}": f"index_01_{k}", f"majeur_{c}": f"middle_01_{k}", f"petit_{c}": f"pinky_01_{k}",
                      f"cuisse_{c}": f"thigh_{k}", f"jambe_{c}": f"calf_{k}", f"pied_{c}": f"foot_{k}", f"orteil_{c}": f"ball_{k}"})
    else:
        return None
    return d if all(v in os_ for v in d.values()) else None


def angle(a, b):
    return math.degrees(a.angle(b, 0.0))


def perp(v, axe):
    return (v - axe * v.dot(axe)).normalized()


def repere(a, n):
    n = perp(n, a)
    return Matrix((a, n, a.cross(n))).transposed()


def ecart_rot(q):
    a = math.degrees(q.angle) % 360
    return min(a, 360 - a)


def vecteur_rot(q):
    """Rotation en vecteur (axe × degrés), par le plus court chemin."""
    q = q.normalized()
    if q.w < 0:
        q = -q
    v = Vector((q.x, q.y, q.z))
    return v.normalized() * math.degrees(2 * math.atan2(v.length, q.w)) if v.length > 1e-7 else Vector()


def dans_capsule(p, a, b, rayon):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return rayon - (p - (a + ab * t)).length


class Squelette:
    """Ce qu'on lit une fois sur le squelette au repos (debout, jambes droites)."""

    def __init__(self, arm, repos=None):
        self.arm, self.N = arm, noms(arm.data.bones.keys())
        mw = arm.matrix_world.copy()
        self.repos = {k: (repos[v] if repos else mw @ arm.data.bones[v].matrix_local) for k, v in self.N.items()}
        self.mw = mw
        P = {k: m.translation for k, m in self.repos.items()}
        gauche = P["main_g"] - P["main_d"]
        gauche.z = 0
        self.gauche = gauche.normalized()
        self.devant = self.gauche.cross(Z).normalized()
        self.sol = min(P["orteil_d"].z, P["orteil_g"].z) - .015
        self.h = P["tete"].z - self.sol                      # hauteur à la base du crâne
        self.ref = {}
        for c in "dg":
            a0 = (P[f"avant_{c}"] - P[f"bras_{c}"]).normalized()
            b0 = (P[f"main_{c}"] - P[f"avant_{c}"]).normalized()
            u0 = (P[f"jambe_{c}"] - P[f"cuisse_{c}"]).normalized()
            v0 = (P[f"pied_{c}"] - P[f"jambe_{c}"]).normalized()
            # charnière au repos : lue sur le squelette s'il a le coude (le genou) plié, sinon d'après l'anatomie
            h0 = a0.cross(b0).normalized() if angle(a0, b0) > 10 else a0.cross(self.devant).normalized()
            g0 = u0.cross(v0).normalized() if angle(u0, v0) > 10 else u0.cross(-self.devant).normalized()
            self.ref[c] = {"a0": a0, "b0": b0, "h0": h0, "u0": u0, "v0": v0, "g0": g0,
                           "pouce": perp(P[f"index_{c}"] - P[f"petit_{c}"], b0), "neutre": perp(h0.cross(b0), b0),
                           "poignet0": angle(b0, (P[f"majeur_{c}"] - P[f"main_{c}"]).normalized()),
                           "cheville0": angle(v0, (P[f"orteil_{c}"] - P[f"pied_{c}"]).normalized()),
                           "cheville_z": P[f"pied_{c}"].z - self.sol, "orteil_z": P[f"orteil_{c}"].z - self.sol}

    def image(self):
        """(position, rotation depuis le repos) de chaque os suivi, à l'image courante."""
        W = {k: self.mw @ self.arm.pose.bones[v].matrix for k, v in self.N.items()}
        P = {k: m.translation.copy() for k, m in W.items()}
        D = {k: (W[k].to_quaternion() @ self.repos[k].to_quaternion().inverted()).normalized() for k in W}
        return P, D


class Clip:
    """Les mesures d'un clip : pour chacune la pire valeur et son image."""

    ARTICULATIONS = (("torse", "bassin"), ("tete", "torse"), ("bras_d", "torse"), ("bras_g", "torse"), ("avant_d", "bras_d"),
                     ("avant_g", "bras_g"), ("main_d", "avant_d"), ("main_g", "avant_g"), ("cuisse_d", "bassin"), ("cuisse_g", "bassin"),
                     ("jambe_d", "cuisse_d"), ("jambe_g", "cuisse_g"))

    def __init__(self, sq):
        self.sq = sq
        self.pire = {k: [0.0, 0, ""] for k in MESURES}
        self.avant = self.vit = None
        self.pieds = []
        self.immobile, self.debut_immobile = 0, 0
        self.croise, self.tol = {}, tolerances()

    def note(self, cle, v, k, ou=""):
        if v > self.pire[cle][0]:
            self.pire[cle] = [v, k, ou]

    def ajoute(self, k, P, D, objet=None):
        sq = self.sq
        devant_t = D["torse"] @ sq.devant
        haut_t = D["torse"] @ Z
        for c in "dg":
            r = sq.ref[c]
            cote = "droite" if c == "d" else "gauche"
            a = (P[f"avant_{c}"] - P[f"bras_{c}"]).normalized()
            b = (P[f"main_{c}"] - P[f"avant_{c}"]).normalized()
            pli = angle(a, b)
            self.note("coude_pli", pli, k, cote)
            porte = perp(D[f"bras_{c}"] @ r["h0"], a)        # charnière portée par l'os du bras
            n1 = a.cross(b).normalized() if pli > 8 else porte
            if pli > NEUTRE_SANS_PLI:
                self.note("coude_travers", angle(porte, n1), k, cote)
            else:
                n1 = porte
            charn = (repere(b, n1) @ repere(r["b0"], r["h0"]).inverted()).to_quaternion()
            self.note("pronation", angle(perp(charn @ r["neutre"], b), perp(D[f"main_{c}"] @ r["pouce"], b)), k, cote)
            doigts = (P[f"majeur_{c}"] - P[f"main_{c}"]).normalized()
            self.note("poignet_pli", max(0.0, angle(b, doigts) - r["poignet0"]), k, cote)
            # épaule : bras derrière le plan du dos, bras levé sans la clavicule
            if a.dot(-haut_t) < .5:
                self.note("epaule_arriere", math.degrees(math.asin(max(0.0, min(1.0, -a.dot(devant_t))))), k, cote)
            levee = angle(a, -haut_t)
            clav = ecart_rot(D["torse"].inverted() @ D[f"clavicule_{c}"])
            if levee > 120 and clav < 8:
                self.note("epaule_morte", levee - 120, k, cote)
            u = (P[f"jambe_{c}"] - P[f"cuisse_{c}"]).normalized()
            v = (P[f"pied_{c}"] - P[f"jambe_{c}"]).normalized()
            pg = angle(u, v)
            self.note("genou_pli", pg, k, cote)
            if pg > NEUTRE_SANS_PLI:
                self.note("genou_travers", angle(perp(D[f"cuisse_{c}"] @ r["g0"], u), u.cross(v).normalized()), k, cote)
            devant_b = D["bassin"] @ sq.devant
            if u.dot(-(D["bassin"] @ Z)) > .5:
                self.note("hanche_arriere", math.degrees(math.asin(max(0.0, min(1.0, -u.dot(devant_b))))), k, cote)
            plante = (P[f"orteil_{c}"] - P[f"pied_{c}"]).normalized()
            self.note("cheville", abs(angle(v, plante) - r["cheville0"]), k, cote)
        self.note("tete", ecart_rot(D["torse"].inverted() @ D["tete"]), k)
        self.note("colonne", ecart_rot(D["bassin"].inverted() @ D["torse"]), k)

        # ---- le sol
        for nom in ("main_d", "main_g", "majeur_d", "majeur_g", "jambe_d", "jambe_g", "avant_d", "avant_g", "tete", "bassin"):
            self.note("sous_sol", (sq.sol - P[nom].z) * 100, k, nom)
        for c in "dg":
            for nom, z0 in ((f"pied_{c}", "cheville_z"), (f"orteil_{c}", "orteil_z")):
                self.note("sous_sol", (sq.sol + sq.ref[c][z0] - P[nom].z - .02) * 100, k, nom)

        # ---- à travers le corps : capsules approchées (rayons en parts de la hauteur)
        h = sq.h
        haut_tete = P["tete"] + D["tete"] @ Z * .055 * h
        capsules = (("buste", P["bassin"], P["cou"], .060 * h), ("tête", P["tete"], haut_tete, .050 * h),
                    ("cuisse droite", P["cuisse_d"], P["jambe_d"], .038 * h), ("cuisse gauche", P["cuisse_g"], P["jambe_g"], .038 * h))
        for c in "dg":
            for nom, p in (("main", P[f"majeur_{c}"]), ("poignet", P[f"main_{c}"]), ("avant-bras", P[f"avant_{c}"].lerp(P[f"main_{c}"], .5))):
                for zone, a_, b_, rayon in capsules:
                    self.note("dans_le_corps", dans_capsule(p, a_, b_, rayon) * 100, k, f"{nom} {c} dans {zone}")

        # ---- les membres entre eux
        seg = parties(P, haut_tete)
        for a_, b_ in PAIRES:
            r = (RAYONS[a_.split()[0]] + RAYONS[b_.split()[0]]) * h
            prof = (r - ecart_segments(*seg[a_], *seg[b_])) * 100
            nom = f"{a_} / {b_}"
            if prof > self.croise.get(nom, 0.0):
                self.croise[nom] = prof
            self.note("membres_croises", prof - self.tol.get(nom, 0.0), k, nom)

        # ---- l'objet tenu (une image sur deux)
        if objet is not None and k % 2 == 0:
            for q in objet:
                self.note("objet_sous_sol", (sq.sol - q.z) * 100, k)
                for zone in ("buste", "tête", "cuisse d", "cuisse g", "tibia d", "tibia g"):
                    self.note("objet_dans_le_corps", dans_capsule(q, *seg[zone], RAYONS[zone.split()[0]] * h) * 100, k, zone)

        # ---- le mouvement
        rel = {n: D[p].inverted() @ D[n] for n, p in self.ARTICULATIONS}
        if self.avant:
            vit = {n: vecteur_rot(rel[n] @ self.avant["rel"][n].inverted()) for n in rel}
            for n, w in vit.items():
                self.note("vitesse", w.length, k, n)
                if self.vit:
                    self.note("a_coup", (w - self.vit[n]).length, k, n)
            self.vit = vit
            calme = all(vit[n].length < .04 for n in ("torse", "tete", "bras_d", "bras_g"))
            if calme:
                self.immobile += 1
                self.note("fige", self.immobile / IPS, k)
            else:
                self.immobile = 0
            # poids du corps : seulement debout, les deux pieds posés, bassin arrêté
            posed = all(P[f"pied_{c}"].z - sq.sol < sq.ref[c]["cheville_z"] + .025 for c in "dg")
            debout = P["bassin"].z - sq.sol > .48 * h
            if posed and debout and (P["bassin"] - self.avant["P"]["bassin"]).length < .004:
                self.note("desequilibre", self._hors_appui(P) * 100, k)
        self.pieds.append({c: (P[f"pied_{c}"].copy(), P[f"pied_{c}"].z - sq.sol - sq.ref[c]["cheville_z"],
                               P[f"orteil_{c}"].z - sq.sol - sq.ref[c]["orteil_z"]) for c in "dg"})
        self.avant = {"rel": rel, "P": P}

    def _hors_appui(self, P):
        """Distance (m) du centre de masse, vu de dessus, à la surface que couvrent les deux pieds."""
        masses = (("bassin", "torse", .25), ("torse", "cou", .30), ("tete", "tete", .08), ("cuisse_d", "jambe_d", .10),
                  ("cuisse_g", "jambe_g", .10), ("jambe_d", "pied_d", .055), ("jambe_g", "pied_g", .055), ("bras_d", "avant_d", .028),
                  ("bras_g", "avant_g", .028), ("avant_d", "main_d", .022), ("avant_g", "main_g", .022))
        com = sum((P[a].lerp(P[b], .5) * m for a, b, m in masses), Vector()) / sum(m for *_, m in masses)
        pts = []
        for c in "dg":
            talon, bout = P[f"pied_{c}"].xy, P[f"orteil_{c}"].xy
            axe = (bout - talon).normalized() if (bout - talon).length > 1e-4 else self.sq.devant.xy
            cote = axe.orthogonal() * .045
            for q in (talon - axe * .05, bout + axe * .05):
                pts += [q + cote, q - cote]
        return hors_enveloppe(com.xy, pts)

    def bilan(self):
        # glissement : un pied posé va à la vitesse commune des pieds posés (0 sur place, celle du sol pour une marche sur place)
        vitesses = []
        for k in range(1, len(self.pieds)):
            for c in "dg":
                (p0, z0, o0), (p1, z1, o1) = self.pieds[k - 1][c], self.pieds[k][c]
                if max(z0, z1) < .012 and max(o0, o1) < .02:
                    vitesses.append((k, c, (p1 - p0).xy))
        if vitesses:
            xs, ys = sorted(v.x for *_, v in vitesses), sorted(v.y for *_, v in vitesses)
            med = Vector((xs[len(xs) // 2], ys[len(ys) // 2]))
            for k, c, v in vitesses:
                self.note("glisse", (v - med).length * 100, k, "droit" if c == "d" else "gauche")
        return {k: {"v": round(v, 2), "image": i, "ou": ou} for k, (v, i, ou) in self.pire.items()}


def hors_enveloppe(p, points):
    """Distance de p à l'enveloppe convexe des points (0 dedans), en 2D."""
    pts = sorted({(round(q.x, 5), round(q.y, 5)) for q in points})

    def croix(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    bas, haut = [], []
    for liste, suite in ((bas, pts), (haut, pts[::-1])):
        for q in suite:
            while len(liste) > 1 and croix(liste[-2], liste[-1], q) <= 0:
                liste.pop()
            liste.append(q)
    env = bas[:-1] + haut[:-1]
    x = (p.x, p.y)
    if all(croix(env[i], env[(i + 1) % len(env)], x) >= 0 for i in range(len(env))):
        return 0.0
    d = 1e9
    for i in range(len(env)):
        a, b = Vector(env[i]), Vector(env[(i + 1) % len(env)])
        t = max(0.0, min(1.0, (p - a).dot(b - a) / max((b - a).length_squared, 1e-12)))
        d = min(d, (p - a - (b - a) * t).length)
    return d


def mesure_action(arm, act, repos=None, images=None, objet=None):
    """Mesures d'une action posée sur l'armature `arm` (elle doit déjà être dans une scène à 30 images par seconde)."""
    sq = Squelette(arm, repos)
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = act
    if getattr(act, "slots", None):
        ad.action_slot = act.slots[0]
    debut, fin = (int(round(x)) for x in act.frame_range)
    clip = Clip(sq)
    os_objet = arm.data.bones.get("objet") if objet else None
    if os_objet:
        au_repos = arm.matrix_world @ os_objet.matrix_local
        axes = Matrix((sq.devant, sq.gauche, Z)).transposed()      # repère du personnage -> monde
        depart = [au_repos.translation + axes @ p for p in objet]
    for k in range(debut, fin + 1):
        bpy.context.scene.frame_set(k)
        ici = None
        if os_objet:
            m = arm.matrix_world @ arm.pose.bones["objet"].matrix @ au_repos.inverted()
            ici = [m @ q for q in depart]
        clip.ajoute(k, *sq.image(), objet=ici)
        if images is not None:
            images.append({n: arm.matrix_world @ pb.head for n, pb in ((n, arm.pose.bones[v]) for n, v in sq.N.items())})
    bilan = clip.bilan()
    bilan["paires"] = {n: round(v, 1) for n, v in clip.croise.items()}
    return bilan


def verdict(mesures, seuils=None):
    """Liste des défauts : (mesure, valeur, seuil, image, où)."""
    seuils = seuils or limites()
    return [(k, m["v"], seuils[k], m["image"], m["ou"]) for k, m in mesures.items() if k in seuils and m["v"] > seuils[k]]     # « paires » : hors seuils


def phrase(d):
    k, v, s, image, ou = d
    return f"{MESURES[k][0]} : {v:g}{MESURES[k][1]} (seuil {s:g}), image {image}" + (f", {ou}" if ou else "")


def ouvre(chemin):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = IPS
    if chemin.lower().endswith((".glb", ".gltf")):
        bpy.ops.import_scene.gltf(filepath=chemin)
    else:
        bpy.ops.import_scene.fbx(filepath=chemin, anim_offset=0)
    bpy.context.scene.render.fps = IPS
    return next((o for o in bpy.data.objects if o.type == "ARMATURE" and noms(o.data.bones.keys())), None)


def repos_de(chemin):
    arm = ouvre(chemin)
    return {b.name: (arm.matrix_world @ b.matrix_local).copy() for b in arm.data.bones}


def planche(images, defauts, sortie, titre):
    """Mannequin schématique : une rangée par angle, huit images réparties plus les pires ; les mains montrent leur paume."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "OBJECT"
    sc.render.resolution_x = sc.render.resolution_y = 320
    sc.world = bpy.data.worlds.new("fond")
    sc.world.color = (.3, .31, .33)
    sc.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.3
    bpy.ops.mesh.primitive_plane_add(size=4)
    bpy.context.object.color = (.2, .2, .2, 1)

    def barre(a, b, r, couleur):
        m = bpy.data.meshes.new("b")
        v = b - a
        if v.length < 1e-4:
            return None
        x = v.orthogonal().normalized() * r
        y = v.normalized().cross(x)
        coins = [p + x * i + y * j for p in (a, b) for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        m.from_pydata(coins, [], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
        o = bpy.data.objects.new("b", m)
        o.color = couleur
        sc.collection.objects.link(o)
        return o

    peau, droite, gauche = (.75, .65, .55, 1), (.85, .35, .25, 1), (.25, .5, .85, 1)
    liens = [("bassin", "torse", .09, peau), ("torse", "cou", .08, peau), ("cou", "tete", .04, peau)]
    for c, col in (("d", droite), ("g", gauche)):
        liens += [("cou", f"bras_{c}", .035, peau), (f"bras_{c}", f"avant_{c}", .04, col), (f"avant_{c}", f"main_{c}", .03, col),
                  ("bassin", f"cuisse_{c}", .05, peau), (f"cuisse_{c}", f"jambe_{c}", .055, col), (f"jambe_{c}", f"pied_{c}", .04, col),
                  (f"pied_{c}", f"orteil_{c}", .03, col)]
    pires = sorted({max(0, min(len(images) - 1, d[3])) for d in defauts})[:4]
    choix = sorted({round(i * (len(images) - 1) / 7) for i in range(8)} | set(pires))
    centre = sum((images[0]["bassin"], images[-1]["bassin"]), Vector()) / 2
    centre.z = .9
    avant = Vector((0, -1, 0))
    fichiers = []
    for r, vue in enumerate((Vector((2.2, -2.4, 1.0)), Vector((-3.2, -.2, .3)))):
        for i in choix:
            P = images[i]
            objets = [barre(P[a], P[b], e, col) for a, b, e, col in liens]
            objets.append(barre(P["tete"], P["tete"] + Vector((0, 0, .17)), .075, peau))
            for c, col in (("d", droite), ("g", gauche)):
                m, maj = P[f"main_{c}"], P[f"majeur_{c}"]
                doigts = maj - m
                large = P[f"index_{c}"] - P[f"petit_{c}"]
                for t in (-.5, 0, .5):
                    objets.append(barre(m + large * t, maj + large * t + doigts * .8, .009, col))
                objets.append(barre(m + large * .5, P[f"index_{c}"] + large * .6 - doigts * .2, .012, (.95, .85, .2, 1)))     # pouce
            cam.location = centre + vue
            cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = f"{sortie}.{r}.{i:04d}.png"
            bpy.ops.render.render(write_still=True)
            fichiers.append((r, i, sc.render.filepath, i in pires))
            for o in objets:
                if o:
                    bpy.data.objects.remove(o)
    # assemblage par Blender (pas de dépendance) : une image par case
    n, L = len(choix), 320
    grand = bpy.data.images.new("planche", n * L, 2 * L)
    px = [0.0] * (n * L * 2 * L * 4)
    for r, i, f, pire in fichiers:
        im = bpy.data.images.load(f)
        src = list(im.pixels)
        col = choix.index(i)
        for y in range(L):
            d = ((1 - r) * L + y) * n * L * 4 + col * L * 4
            px[d:d + L * 4] = src[y * L * 4:(y + 1) * L * 4]
            if pire:                                                # liseré rouge sur les images fautives
                px[d:d + 24] = [1.0, .1, .1, 1.0] * 6
        os.remove(f)
    grand.pixels = px
    grand.filepath_raw = sortie + ".png"
    grand.file_format = "PNG"
    grand.save()


def etalonnage(rapport):
    """Distribution, sur les clips donnés, de la pire valeur de chaque mesure."""
    out = {}
    for k in MESURES:
        v = sorted(r[k]["v"] for r in rapport.values())
        q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
        out[k] = {"clips": len(v), "mediane": q(.5), "p90": q(.9), "p98": q(.98), "max": v[-1]}
    return out


def controle(fichiers, repos=None, revue=None):
    """Pour un script d'export : contrôle les fichiers écrits dans un Blender à part (la scène en cours n'est pas touchée). Les défauts connus
    (`data/anim/dette.json`) passent ; rend False au moindre défaut nouveau ou aggravé."""
    import subprocess
    args = [bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1", "-P", os.path.abspath(__file__), "--",
            "--dette", DETTE]
    args += (["--repos", repos] if repos else []) + (["--revue", revue] if revue else []) + list(fichiers)
    fin = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join(x for x in fin.stdout.splitlines() if x.startswith("CONTROLE")))
    if fin.returncode and "CONTROLE" not in fin.stdout:
        print(fin.stdout[-2000:])
    return fin.returncode == 0


def main(argv):
    opts, fichiers = {}, []
    i = 0
    while i < len(argv):
        if argv[i].startswith("--"):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            fichiers.append(argv[i])
            i += 1
    repos = repos_de(opts["repos"]) if opts.get("repos") else None
    seuils = None if "etalonne" in opts else limites()
    dette = {}
    if opts.get("dette") and os.path.exists(opts["dette"]):
        with open(opts["dette"], encoding="utf-8") as f:
            dette = json.load(f)
    rapport, refus, nouvelle_dette, revues, a_voir = {}, [], {}, [], {}
    alertes = None if seuils is None else limites("alerte")
    for chemin in fichiers:
        base = os.path.basename(chemin)
        objet = points_objet(base[2:-4]) if base.startswith("A_") and base.lower().endswith(".glb") else None
        arm = ouvre(chemin)
        if not arm:
            print("CONTROLE squelette non reconnu :", chemin)
            continue
        for act in list(bpy.data.actions):
            dossier = os.path.basename(os.path.dirname(os.path.abspath(chemin)))
            cle = f"{dossier}/{os.path.basename(chemin)}|{act.name.split('|')[-1]}"
            images = [] if opts.get("revue") else None
            m = mesure_action(arm, act, repos, images, objet)
            rapport[cle] = m
            if seuils is None:
                continue
            defauts = verdict(m, seuils)
            douteux = [d for d in verdict(m, alertes) if d[0] not in {x[0] for x in defauts}]
            if douteux:
                a_voir[cle] = douteux
            if defauts:
                nouvelle_dette[cle] = {d[0]: d[1] for d in defauts}
            neufs = [d for d in defauts if d[1] > dette.get(cle, {}).get(d[0], -1) * 1.02]
            if neufs:
                refus.append((cle, neufs))
                if images:
                    revues.append((cle, images, neufs))
    if opts.get("rapport"):
        with open(opts["rapport"], "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False)
    if opts.get("etalonne"):
        with open(opts["etalonne"], "w", encoding="utf-8") as f:
            json.dump(etalonnage(rapport), f, ensure_ascii=False, indent=1)
        print("CONTROLE étalonnage sur", len(rapport), "clips")
        return 0
    if opts.get("ecrit-dette"):
        with open(opts["ecrit-dette"], "w", encoding="utf-8") as f:
            json.dump(nouvelle_dette, f, ensure_ascii=False, indent=0, sort_keys=True)
        print("CONTROLE dette enregistrée :", len(nouvelle_dette), "clips sur", len(rapport))
        return 0
    for cle, images, defauts in revues[:40]:
        os.makedirs(opts["revue"], exist_ok=True)
        planche(images, defauts, os.path.join(os.path.abspath(opts["revue"]), cle.replace("/", "__").replace("|", "__").replace(".", "_")), cle)
    bavard = len(fichiers) <= 8
    if bavard:
        for cle, defauts in a_voir.items():
            print("CONTROLE à regarder", cle)
            for d in defauts:
                print("CONTROLE    -", phrase((d[0], d[1], d[2], d[3], d[4])))
    for cle, defauts in refus:
        print("CONTROLE REFUS", cle)
        for d in defauts:
            print("CONTROLE    -", phrase(d))
    for k in MESURES:
        n = sum(1 for _, ds in refus if any(d[0] == k for d in ds))
        if n:
            print(f"CONTROLE total  {n:5d} clips : {MESURES[k][0]}")
    print(f"CONTROLE {len(rapport)} clips, {len(refus)} refusés, {len(a_voir)} avec un point à regarder" + (f", {len(nouvelle_dette) - len(refus)} en dette connue" if dette else ""))
    return 1 if refus else 0


if __name__ == "__main__" and "--" in sys.argv:
    code = main(sys.argv[sys.argv.index("--") + 1:])
    if code:
        sys.exit(code)
