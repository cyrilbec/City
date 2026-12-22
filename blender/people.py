"""Passants : personnages Microsoft Rocketbox (licence MIT) figés dans des poses naturelles.

Chaque personnage est animé avec un mouvement capté, arrêté à un instant donné, puis enregistré comme
un maillage immobile dans assets/passants.blend. La préparation n'a lieu qu'une fois.
"""
import math
import random
import re
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from meshbuf import Frame, MeshBuf
from photo import ASSETS

SRC, JPG = ASSETS / "people", ASSETS / "people" / "jpg"
CACHE = ASSETS / "passants_v2.blend"                   # v2 : poses variées, regards détournés, nuit sans lunettes de soleil, personnages de métier
# poses : (mouvement du corps sans le préfixe f_/m_, part de l'animation, mouvement du haut du corps ou None)
# Le haut du corps (colonne, bras, tête) d'un autre mouvement donne des poses « marche en tapant sur un téléphone », « assis qui discute »...
WALK = (("walk_neutral_01", .22, None), ("walk_stroll_01", .35, None), ("walk_neutral_02", .7, None), ("walk_slow_01", .6, None),
        ("walk_cool_01", .4, None), ("walk_neutral_01", .45, "cell_phone_textmessage"), ("walk_stroll_02", .8, "gestic_talk_relaxed_01"),
        ("walk_slow_02", .2, "cell_phone_talk_01"), ("walk_fast_01", .5, None), ("walk_neutral_02", .1, "drink_drinking"))
TALK = (("gestic_talk_neutral_01", .3, None), ("gestic_talk_relaxed_01", .55, None), ("idle_look_around_01", .4, None), ("cell_phone_textmessage", .5, None),
        ("idle_waiting_01", .6, None), ("cell_phone_talk_01", .5, None), ("gestic_talk_neutral_02", .35, None), ("idle_look_around_02", .7, None),
        ("idle_neutral_02", .3, None), ("gestic_talk_relaxed_02", .5, None), ("idle_neutral_01", .5, "gestic_talk_relaxed_01"), ("drink_drinking", .5, None))
SIT = (("sit_chair_idle_relaxed_01", .3, None), ("sit_chair_idle_neutral_01", .5, None), ("sit_chair_idle_relaxed_01", .62, "cell_phone_textmessage"),
       ("sit_chair_idle_relaxed_01", .8, "gestic_talk_relaxed_01"), ("sit_chair_idle_neutral_01", .2, "gestic_talk_neutral_01"))
KINDS = (("marche", WALK, 4), ("debout", TALK, 3), ("assis", SIT, 2))
# personnages de métier : rares, placés à part (place_roles) et non tirés au hasard par la vie de rue. rôle -> (personnage, pose « debout », pose « marche »)
ROLES = {"police": ("Police_Male_01", "idle_waiting_01", "walk_cool_01"), "livraison": ("Delivery_Male_01", "idle_neutral_01", "walk_fast_01"),
         "sport": ("Sports_Female_01", "idle_breathe_01", "walk_fast_01"), "sport_h": ("Sports_Male_01", "idle_breathe_01", "walk_fast_01")}
EXCLUDE = {"Female_Adult_10", "Male_Adult_19", "Male_Adult_21", "Police_Female_01"}   # burqa, keffieh et thawb, fusils : peu plausibles à La Nouvelle-Orléans (exclus de la foule, exportés quand même)
EXTRA = ("Business_", "Female_Party_")                  # tenues ordinaires : mêlées aux adultes
LIGHT = 1100                                           # triangles à l'écran
NIGHT_SHOTS = {"nuit", "nuit_cathedrale", "nuit_place", "nuit_berge", "couchant"}     # mêmes vues que generate.NUIT


def sex(who):
    """F ou M, d'après le squelette (préfixe des textures : f001, m157) et non le nom : Police_Female_01 est bâtie sur un squelette masculin."""
    t = next((SRC / who).glob("*_body_color.tga"), None)
    return t.stem[0].upper() if t else ("F" if "Female" in who else "M")


def names(tous=False):
    """Personnages complets (squelette, couleur et relief du corps et de la tête) de assets/people.
    Par défaut : adultes, tenues d'affaires et de soirée, pour la foule ; tous=True : aussi les personnages de métier (export Unreal, rôles)."""
    if not SRC.exists():
        return []
    ok = lambda p: any(p.glob("*.fbx")) and all(any(p.glob(f"*_{k}.tga")) for k in ("body_color", "body_normal", "head_color", "head_normal"))
    pool = sorted(p.name for p in SRC.iterdir() if p.is_dir() and p.name not in ("jpg", "moves") and (tous or p.name not in EXCLUDE) and ok(p))
    return pool if tous else [n for n in pool if "_Adult_" in n or n.startswith(EXTRA)]


def is_night():
    """Vrai si la scène en construction est de nuit : option --nuit de build_city.py, ou seulement des vues de nuit."""
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--nuit" in a:
        return True
    shots = a[a.index("--shots") + 1].split(",") if "--shots" in a and a.index("--shots") + 1 < len(a) else []
    shots = [s for s in shots if s]
    return bool(shots) and all(s in NIGHT_SHOTS for s in shots)


def everything():
    """Toutes les poses du cache : clé -> (personnage, mouvement, instant, accessoires, haut du corps, regard).
    Les personnes aux lunettes de soleil existent aussi sans elles (clé + « n ») : on ne porte pas de lunettes de soleil la nuit."""
    out = {}
    for i, who in enumerate(names()):
        g, rng = sex(who).lower(), random.Random(100 + i)

        def wear(hand):
            """Accessoires tirés au sort : coiffe, lunettes, sac à dos, sac de courses."""
            k = []
            if who != "Male_Adult_04" and rng.random() < .34:
                k.append(rng.choice(("casquette", "casquette", "casquette", "paille", "paille", "feutre")))
            if rng.random() < .38:
                k.append("lunettes")
            if rng.random() < .22:
                k.append("dos")
            if hand and rng.random() < .34:
                k.append("sac")
            return tuple(k)
        for kind, moves, n in KINDS:
            for q in range(n):
                m, t, up = moves[(i * 3 + q * 2 + (i * q) % 3) % len(moves)]
                r = random.Random(f"regard{i}{kind}{q}")
                # regard : tête tournée de 30 à 75 degrés d'un côté (jamais droit devant), parfois baissée
                look = (r.choice((-1, 1)) * r.uniform(.5, 1.3), r.uniform(.12, .4) if r.random() < .45 else 0.)
                if m.startswith(("idle_look", "cell_phone", "drink")) or up in ("cell_phone_textmessage", "cell_phone_talk_01", "drink_drinking"):
                    look = (look[0] * .5, look[1])        # ces mouvements ont déjà un regard propre
                acc = wear(kind == "marche")
                k = f"{kind}_{i}_{q}"
                tt = (t + .17 * i + .31 * q) % 1
                out[k] = (who, f"{g}_{m}", tt, acc, f"{g}_{up}" if up else None, look)
                if "lunettes" in acc:
                    out[k + "n"] = (who, f"{g}_{m}", tt, tuple(a for a in acc if a != "lunettes"), f"{g}_{up}" if up else None, look)
    have = set(names(True))
    for role, (who, idle, walk) in ROLES.items():       # métiers : une pose debout, deux poses de marche
        if who in have:
            g = sex(who).lower()
            out[f"pro_{role}_0"] = (who, f"{g}_{idle}", .4, (), None, (.5, 0.))
            out[f"pro_{role}_1"] = (who, f"{g}_{walk}", .2, (), None, (-.45, 0.))
            out[f"pro_{role}_2"] = (who, f"{g}_{walk}", .65, (), None, (.4, .15))
    return out


def catalogue(night=None):
    """module -> (personnage, mouvement, instant, accessoires, haut du corps, regard). De jour, les lunettes de soleil sont permises ;
    de nuit (détectée d'après la ligne de commande si night est None), les poses « n » les remplacent. Les poses de métier (pro_*) ne sont
    jamais tirées par la vie de rue : place_roles les met en scène."""
    night = is_night() if night is None else night
    al = everything()
    pick = lambda k: k + "n" if night and k + "n" in al else k
    return {pick(k): al[pick(k)] for k in al if not k.endswith("n")}


def jpeg(path, colour):
    """Convertit une texture TGA en JPEG de 2048 pixels au plus."""
    JPG.mkdir(exist_ok=True)
    dst = JPG / (path.stem + ".jpg")
    if not dst.exists():
        im = bpy.data.images.load(str(path))
        if max(im.size) > 2048:
            im.scale(2048, 2048)
        im.file_format = "JPEG"
        im.save(filepath=str(dst), quality=92)
        bpy.data.images.remove(im)
    im = bpy.data.images.load(str(dst), check_existing=True)
    if not colour:
        im.colorspace_settings.name = "Non-Color"
    return im


def dye(nt, col):
    """Reteint le haut (`tint`) et le bas (`tint2`) des vêtements ; la peau et les plis d'origine sont gardés."""
    N, L = nt.nodes.new, nt.links.new

    def math_(op, a, c):
        n = N("ShaderNodeMath"); n.operation = op; n.use_clamp = op != "DIVIDE"
        for k, v in enumerate((a, c)):
            if isinstance(v, (int, float)):
                n.inputs[k].default_value = v
            else:
                L(v, n.inputs[k])
        return n.outputs[0]
    zone = N("ShaderNodeAttribute"); zone.attribute_name = "zone"
    zs = N("ShaderNodeSeparateXYZ"); L(zone.outputs["Vector"], zs.inputs[0])
    hsv = N("ShaderNodeSeparateColor"); hsv.mode = "HSV"; L(col, hsv.inputs[0])
    lum = N("ShaderNodeRGBToBW"); L(col, lum.inputs[0])
    # peau : teinte orangée, saturation moyenne
    warm = math_("ADD", math_("LESS_THAN", hsv.outputs[0], .095), math_("GREATER_THAN", hsv.outputs[0], .985))
    peau = math_("MULTIPLY", warm, math_("GREATER_THAN", hsv.outputs[1], .3))
    tissu = math_("SUBTRACT", 1., peau)
    fold = N("ShaderNodeMath"); fold.operation = "DIVIDE"; L(lum.outputs[0], fold.inputs[0]); L(zs.outputs[2], fold.inputs[1])
    fold2 = N("ShaderNodeClamp"); L(fold.outputs[0], fold2.inputs[0]); fold2.inputs[2].default_value = 2.2
    for k, name in enumerate(("tint", "tint2")):
        both = N("ShaderNodeVectorMath"); both.operation = "ADD"       # copies séparées (rendu) ou fusionnées (vue interactive)
        ats = []
        for kind in ("INSTANCER", "GEOMETRY", "OBJECT"):               # OBJECT : passants animés de vie.py, un objet par personne
            at = N("ShaderNodeAttribute"); at.attribute_name, at.attribute_type = name, kind
            ats.append(at.outputs["Vector"])
        L(ats[0], both.inputs[0]); L(ats[1], both.inputs[1])
        more = N("ShaderNodeVectorMath"); more.operation = "ADD"
        L(both.outputs[0], more.inputs[0]); L(ats[2], more.inputs[1])
        both = more
        s = N("ShaderNodeSeparateXYZ"); L(both.outputs[0], s.inputs[0])
        plain = math_("GREATER_THAN", s.outputs[0], .995)               # blanc pur : tenue d'origine
        fac = math_("MULTIPLY", math_("MULTIPLY", zs.outputs[k], tissu), math_("SUBTRACT", 1., plain))
        new = N("ShaderNodeVectorMath"); new.operation = "SCALE"
        L(both.outputs[0], new.inputs[0]); L(fold2.outputs[0], new.inputs["Scale"])
        mx = N("ShaderNodeMix"); mx.data_type = "RGBA"
        L(fac, mx.inputs[0]); L(col, mx.inputs[6]); L(new.outputs[0], mx.inputs[7])
        col = mx.outputs[2]
    return col


TONES = ((1, 1, 1), (1.05, .99, .94), (.93, .85, .78), (.84, .72, .62), (.7, .55, .45), (.52, .38, .3))
DARK = {"Male_Adult_04", "Male_Adult_12"}              # peau foncée à l'origine : on ne peut que l'éclaircir un peu
FAIR = {"Male_Adult_16", "Female_Adult_01", "Female_Adult_13", "Female_Adult_17"}      # cheveux blonds
LEGACY = {"Female_Adult_02", "Female_Adult_03", "Female_Adult_05", "Female_Adult_08", "Male_Adult_01", "Male_Adult_02", "Male_Adult_08", "Male_Adult_11", "Male_Adult_14"}
DARKSET = ((1, 1, 1), (1.18, 1.16, 1.14), (.88, .85, .83))


def skin_level(who):
    """Clarté moyenne de la peau d'origine (luminance linéaire des pixels de teinte chair de la texture du visage)."""
    im = jpeg(next((SRC / who).glob("*_head_color.tga")), True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)[::4, ::4, :3] ** 2.2
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    m = (r > g * 1.1) & (g > b * 1.02) & (r > .02)
    return float((px[m] @ np.array([.2126, .7152, .0722])).mean()) if m.any() else .3


def tones_for(who):
    """Teintes de peau permises : les personnages déjà réglés gardent leurs listes ; les autres sont classés d'après leur peau d'origine."""
    if who in DARK:
        return DARKSET
    if who in FAIR:
        return TONES[:4]
    if who in LEGACY:
        return TONES
    lvl = skin_level(who)
    return DARKSET if lvl < DARK_LEVEL else TONES[:4] if lvl > FAIR_LEVEL else TONES


DARK_LEVEL, FAIR_LEVEL = .125, .30


def tone(nt, col):
    """Teint de peau propre à chaque personne (attribut `teint`)."""
    N, L = nt.nodes.new, nt.links.new
    hsv = N("ShaderNodeSeparateColor"); hsv.mode = "HSV"; L(col, hsv.inputs[0])

    def ramp(v, a, c):
        n = N("ShaderNodeMapRange"); n.interpolation_type = "SMOOTHSTEP"
        n.inputs[1].default_value, n.inputs[2].default_value = min(a, c), max(a, c)
        n.inputs[3].default_value, n.inputs[4].default_value = (0, 1) if a < c else (1, 0)
        L(v, n.inputs[0])
        return n.outputs[0]
    red = N("ShaderNodeMath"); red.operation = "WRAP"; red.inputs[1].default_value, red.inputs[2].default_value = .5, -.5
    L(hsv.outputs[0], red.inputs[0])                   # teinte centrée sur le rouge
    m = N("ShaderNodeMath"); m.operation = "MULTIPLY"
    L(ramp(red.outputs[0], .125, .095), m.inputs[0]); L(ramp(hsv.outputs[1], .14, .3), m.inputs[1])
    m2 = N("ShaderNodeMath"); m2.operation = "MULTIPLY"
    L(m.outputs[0], m2.inputs[0]); L(ramp(red.outputs[0], -.06, -.03), m2.inputs[1])
    at = N("ShaderNodeAttribute"); at.attribute_name = "teint"
    mx = N("ShaderNodeMix"); mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"
    L(m2.outputs[0], mx.inputs[0]); L(col, mx.inputs[6]); L(at.outputs["Vector"], mx.inputs[7])
    return mx.outputs[2]


class Body:
    """Corps au repos d'un personnage : `shape` en tire une personne différente (visage et silhouette)."""

    def __init__(self, arm, fine):
        self.fine, self.parts = fine, []
        for o in fine:
            M = np.array(o.matrix_world)
            co = np.empty(len(o.data.vertices) * 3, np.float32); o.data.vertices.foreach_get("co", co)
            no = np.empty(len(co), np.float32); o.data.vertices.foreach_get("normal", no)
            co, no = co.reshape(-1, 3), no.reshape(-1, 3)
            P = co @ M[:3, :3].T + M[:3, 3]
            n = no @ M[:3, :3].T
            n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
            w = {k: np.zeros(len(P)) for k in ("torse", "cuisse", "mollet", "bras", "avant", "tete", "cou")}
            name = {g.index: g.name for g in o.vertex_groups}
            of = (("Spine", "torse"), ("Pelvis", "torse"), ("Clavicle", "torse"), ("Thigh", "cuisse"), ("Calf", "mollet"), ("UpperArm", "bras"), ("Forearm", "avant"), ("Neck", "cou"))
            face = ("Head", "Eye", "Jaw", "Lip", "Mouth", "Brow", "Cheek", "Nose", "Tongue", "Lid")
            for v in o.data.vertices:
                for g in v.groups:
                    t = name.get(g.group, "")
                    k = next((b for a, b in of if a in t), "tete" if any(f in t for f in face) else None)
                    if k:
                        w[k][v.index] += g.weight
            self.parts.append((o, M, co.copy(), P, n, w))
        H = np.concatenate([P[w["tete"] > .6] for _, _, _, P, _, w in self.parts])
        eye = [p for p in arm.pose.bones if p.name.endswith(("REye", "LEye"))]
        self.top = H[:, 2].max()
        self.eye = float(np.mean([(arm.matrix_world @ e.bone.matrix_local.translation).z for e in eye])) if eye else self.top - .12
        self.cx, self.cy = (H[:, 0].min() + H[:, 0].max()) / 2, (H[:, 1].min() + H[:, 1].max()) / 2
        N = H[(H[:, 2] < self.eye - .02) & (H[:, 2] > self.eye - .065) & (abs(H[:, 0] - self.cx) < .015)]
        self.nose = N[N[:, 1].argmin()] if len(N) else np.array([self.cx, H[:, 1].min(), self.eye - .045])
        T = np.concatenate([P[w["torse"] > .6] for _, _, _, P, _, w in self.parts])
        self.navel = T[:, 2].min() + .42 * (T[:, 2].max() - T[:, 2].min())

    def shape(self, rng, female):
        """Déforme le maillage ; renvoie l'échelle de la personne."""
        u = rng.uniform
        fat = rng.choice((u(-.6, 0), u(-.3, .3), u(0, .7), u(.5, 1.5)))
        build, belly = u(-1, 1), max(0., fat) * u(.4, 1.2) * (.6 if female else 1.)
        wide, long_, jaw, chin, nose, nw, brow, cheek = (u(-1, 1) for _ in range(8))
        e, c = self.eye, np.array([self.cx, self.cy])
        s01 = lambda x: np.clip(x, 0, 1) ** 2 * (3 - 2 * np.clip(x, 0, 1))
        for o, M, co, P, n, w in self.parts:
            Q = P.copy()
            amt = fat * (.026 * w["torse"] + .024 * w["cuisse"] + .01 * w["mollet"] + .014 * w["bras"] + .007 * w["avant"] + .008 * w["cou"])
            Q += n * amt[:, None]
            front = np.clip(-n[:, 1], 0, 1) * np.exp(-((P[:, 2] - self.navel) / .13) ** 2) * w["torse"]
            Q[:, 1] -= .085 * belly * front
            Q[:, 0] += np.sign(P[:, 0]) * .016 * build * (w["bras"] + w["avant"]) + P[:, 0] * .05 * build * w["torse"] * s01((P[:, 2] - self.navel) / .25)
            t = w["tete"]
            x, y, z = P[:, 0] - c[0], P[:, 1] - c[1], P[:, 2] - e
            face = s01(-y / .06)                          # 1 sur le visage, 0 derrière les oreilles
            low = s01((-z - .03) / .07)
            X = x * (1 + .05 * wide) * (1 + (.085 * jaw + .07 * max(0., fat)) * low)
            Z = np.where(z < 0, z * (1 + .05 * long_) - .012 * chin * low * face, z * (1 + .03 * long_))
            Y = y - .007 * chin * low * face
            d = P - self.nose
            g = np.exp(-(d[:, 0] / .014) ** 2 - (d[:, 1] / .022) ** 2 - (d[:, 2] / .02) ** 2)
            Y -= .0075 * nose * g
            X += d[:, 0] * .38 * nw * g
            Z -= .0035 * (nose + nw) * g
            Y -= .004 * brow * np.exp(-((z - .022) / .01) ** 2) * face
            g = np.exp(-((abs(x) - .042) / .018) ** 2 - ((z + .045) / .022) ** 2) * face
            X += np.sign(x) * (.004 * cheek + .007 * max(0., fat)) * g
            Y -= (.003 * cheek + .003 * max(0., fat)) * g
            Q = Q * (1 - t)[:, None] + np.stack([X + c[0], Y + c[1], Z + e], 1) * t[:, None]
            I = np.linalg.inv(M)
            o.data.vertices.foreach_set("co", (Q @ I[:3, :3].T + I[:3, 3]).astype(np.float32).ravel())
            o.data.update()
        return rng.gauss(1., .035)

    def reset(self):
        for o, _, co, *_ in self.parts:
            o.data.vertices.foreach_set("co", co.ravel())
            o.data.update()


def zones(ob, folder):
    """Attribut `zone` par face : (haut, bas, luminosité moyenne du tissu), décidé par morceau de patron (îlot UV)."""
    me = ob.data
    uv = np.empty(len(me.loops) * 2, np.float32); me.uv_layers.active.data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", vi)
    nf = len(me.polygons)
    start, mat = np.empty(nf, np.int32), np.empty(nf, np.int32)
    me.polygons.foreach_get("loop_start", start); me.polygons.foreach_get("material_index", mat)
    up, low = np.zeros(len(me.vertices)), np.zeros(len(me.vertices))
    kind = {g.index: (1 if any(k in g.name for k in ("Spine", "Clavicle", "UpperArm", "Forearm")) else 2 if any(k in g.name for k in ("Pelvis", "Thigh", "Calf")) else 0) for g in ob.vertex_groups}
    for v in me.vertices:
        for g in v.groups:
            k = kind.get(g.group, 0)
            if k == 1:
                up[v.index] += g.weight
            elif k == 2:
                low[v.index] += g.weight
    key = {}
    par = list(range(len(me.loops)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for l in range(len(vi)):
        k = (vi[l], round(float(uv[l, 0]), 4), round(float(uv[l, 1]), 4))
        if k in key:
            par[find(l)] = find(key[k])
        else:
            key[k] = l
    for p in me.polygons:
        a = p.loop_start
        for q in range(1, p.loop_total):
            par[find(a + q)] = find(a)
    isl = np.array([find(int(a)) for a in start])
    body = np.array(["body" in (m.name.lower() if m else "") for m in me.materials] or [False])[mat]
    im = jpeg(next(folder.glob("*_body_color.tga")), True)
    w, h = im.size
    px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[:, :, :3] ** 2.2
    cen = np.array([uv[p.loop_start:p.loop_start + p.loop_total].mean(0) for p in me.polygons]) % 1
    c = px[(cen[:, 1] * (h - 1)).astype(int), (cen[:, 0] * (w - 1)).astype(int)]
    lum = c @ np.array([.2126, .7152, .0722])
    area = np.array([p.area for p in me.polygons])
    skin_like = (c[:, 0] > c[:, 1] * 1.25) & (c[:, 1] > c[:, 2] * 1.05) & (c[:, 0] < c[:, 2] * 9)
    fu, fl = (np.array([x[vi[p.loop_start:p.loop_start + p.loop_total]].mean() for p in me.polygons]) for x in (up, low))
    z = np.zeros((nf, 3), np.float32)
    z[:, 2] = .2
    for k in np.unique(isl[body]):
        f = (isl == k) & body
        a = area[f].sum() + 1e-9
        u, l, sk = (fu[f] * area[f]).sum() / a, (fl[f] * area[f]).sum() / a, (skin_like[f] * area[f]).sum() / a
        if sk > .6:
            continue
        ok = f & ~skin_like
        if u > l and folder.name in ("Female_Adult_01", "Female_Adult_05"):      # tissu trop proche de la peau
            continue
        if u > .45 or (u > .25 and u > l * .5):
            z[f, 0] = 1
        elif l > .5:
            z[f, 1] = 1
        z[f, 2] = max(.02, float(np.average(lum[ok], weights=area[ok] + 1e-9)) if ok.any() else .2)
    me.attributes.new("zone", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", z.ravel())


TAU = 2 * math.pi


def hat(kind, rng, rx, ry):
    """Coiffe centrée sur l'axe de la tête, z = 0 à la base de la calotte, avant vers -y."""
    b = MeshBuf()
    n = 28
    if kind == "casquette":
        col = rng.choice(("#1b2436", "#7a2430", "#d9d4c8", "#1c1c1e", "#1c1c1e", "#3a2f4a", "#8a7a5c", "#33473a"))
        prof = [(.99, -.022), (.995, .01), (.96, .045), (.85, .077), (.62, .1), (.3, .111), (.02, .113)]
        brim = None
    else:
        col = rng.choice(("#d9c08a", "#e2cf9f", "#c9a968")) if kind == "paille" else rng.choice(("#2a2420", "#4a4238", "#23262e", "#6d5a44"))
        prof = [(1.02, 0), (1., .05), (.94, .1), (.86, .118), (.6, .108), (.02, .1)]
        brim = (.085, .012) if kind == "paille" else (.06, .016)
    P = lambda f, a, z, e=0.: ((rx * f + e) * math.cos(a), (ry * f + e) * math.sin(a), z)
    for (f0, z0), (f1, z1) in zip(prof, prof[1:]):
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            b.face([P(f0, a, z0), P(f0, e, z0), P(f1, e, z1), P(f1, a, z1)], "clothc", col, smooth=True)
    if brim:
        w, lift = brim
        wav = lambda a: lift * (1 + 1.2 * math.cos(2 * a))
        for k in range(n):
            a, e = TAU * k / n, TAU * (k + 1) / n
            for dz, rev in ((0., False), (-.004, True)):
                q = [P(1, a, dz), P(1, a, wav(a) + dz, w), P(1, e, wav(e) + dz, w), P(1, e, dz)]
                b.face(q if rev else q[::-1], "clothc", col, smooth=True)
            b.face([P(1.03, a, .004), P(1.03, e, .004), P(1.02, e, .034), P(1.02, a, .034)], "clothc", "#1d1a18" if kind == "paille" else "#14110f", smooth=True)
    else:                                                  # visière cintrée, à tranche, qui meurt sur le bandeau ; bouton et coutures des six pans
        m = 18
        ang = [-1.06 + 2.12 * k / m for k in range(m + 1)]
        l = lambda t: .076 * max(0., math.cos(t * math.pi / 2.12)) ** .5
        V = lambda t, u, dz: P(.985, t - math.pi / 2, -.012 - u * min(1., l(t) / .03) * (.007 + .02 * t * t) + dz, l(t) * u)
        for t, e in zip(ang, ang[1:]):
            for u, w in ((0., .5), (.5, 1.)):
                b.face([V(t, u, .0015), V(t, w, .0015), V(e, w, .0015), V(e, u, .0015)][::-1], "clothc", col, smooth=True)
                b.face([V(t, u, -.0015), V(t, w, -.0015), V(e, w, -.0015), V(e, u, -.0015)], "clothc", col, smooth=True)
            b.face([V(t, 1., -.0015), V(e, 1., -.0015), V(e, 1., .0015), V(t, 1., .0015)], "clothc", col)
        for k in range(6):
            a = TAU * k / 6 + math.pi / 6
            b.tube([P(f * 1.004, a, z + .0004) for f, z in prof[:-1]], .0009, "clothc", col, n=4)
        b.tube([(0, 0, .111), (0, 0, .1165)], .0075, "clothc", col, n=10, r1=.004)
    return b


def glasses(rng, d):
    """Lunettes de soleil ; origine entre les deux yeux, d = demi-écart des yeux. Monture carrée adoucie ou goutte, verres bombés, galbe du visage."""
    b, n = MeshBuf(), 28
    goutte = rng.random() < .4
    a, h, r = (.0255, .0215, .0011) if goutte else (.0245, .0185, .0021)
    gal = lambda x: 2.9 * max(0., abs(x) - .012) ** 2                                       # recul vers les tempes
    pw = lambda v, e: math.copysign(abs(v) ** e, v)

    def pt(s, t, k=1., y=0.):
        c, z = math.cos(t), math.sin(t)
        x, z = (a * c * (1. - (.16 * max(0., -z) if goutte else -.05 * z)), h * z) if goutte else (a * pw(c, .62) * (1 + .06 * z), h * pw(z, .7))
        x = s * (d + .001 + x * k)
        return (x, gal(x) - .002 + y, -.005 + z * k)
    for s in (-1, 1):
        an = [s * TAU * q / n for q in range(n)]
        R = [[pt(s, t, k, y) for t in an] for k, y in ((1., 0.), (.62, -.0016), (.25, -.0026))]
        for u, v in zip(R, R[1:]):
            for q in range(n):
                b.face([u[q - 1], u[q], v[q], v[q - 1]], "carglass", smooth=True)
        b.face(R[2], "carglass", smooth=True)
        b.face([(x, y + .0012, z) for x, y, z in R[0][::-1]], "rubber")
        b.tube(R[0] + [R[0][0]], r, "rubber", n=6)
        x = s * (d + a)
        b.tube([(x, gal(x) - .001, .006), (s * (d + a + .009), gal(x) + .008, .006), (s * (d + a + .013), .045, .005), (s * (d + a + .013), .09, .001), (s * (d + a + .011), .105, -.012)],
               r * .9, "rubber", n=6)
    x = d - a + .003
    b.tube([(-x, gal(x) - .002, .003), (0, -.0045, .006), (x, gal(x) - .002, .003)], r, "rubber", n=6)
    if goutte:
        b.tube([(-x, gal(x) - .002, .012), (0, -.004, .013), (x, gal(x) - .002, .012)], r, "rubber", n=6)
    return b


def backpack(rng):
    """Sac à dos : origine au milieu du dos, contre le vêtement, +y vers l'arrière."""
    b = MeshBuf()
    col = rng.choice(("#23262b", "#2c3f57", "#6b3a2a", "#4c5a3a", "#7a2230", "#8a8378"))
    n, m = 20, 10
    P = lambda a, j, g=1.: (.15 * g * math.copysign(abs(math.cos(a)) ** .6, math.cos(a)), .06 + .075 * g * math.copysign(abs(math.sin(a)) ** .7, math.sin(a)), -.22 + .44 * j / m)
    f = lambda j: (1 - abs(2 * j / m - 1) ** 5 * .55)
    for k in range(n):
        a, e = TAU * k / n, TAU * (k + 1) / n
        for j in range(m):
            b.face([P(a, j, f(j)), P(e, j, f(j)), P(e, j + 1, f(j + 1)), P(a, j + 1, f(j + 1))], "clothc", col, smooth=True)
    for j, up in ((0, False), (m, True)):
        q = [P(TAU * k / n, j, f(j)) for k in range(n)]
        b.face(q if up else q[::-1], "clothc", col)
    b.box(Frame((0, 0, 0)), -.1, .1, .12, .16, -.16, .03, "clothc", col)
    return b


def bag(rng):
    """Sac de courses en papier à poignées ; origine dans la main."""
    b = MeshBuf()
    col = rng.choice(("#b89468", "#b89468", "#e9e5dc", "#1e1d20", "#5b2180", "#3c6b5a"))
    F = Frame((0, 0, 0), (0, 1))
    b.box(F, -.15, .15, -.06, .06, -.42, -.08, "clothc", col)
    b.wall(F, -.07, .07, -.3, -.2, "clothc", "#e6d9b8" if col != "#e9e5dc" else "#8c1f2c", -.061)
    for d in (-.055, .055):
        b.tube([(d, -.06, -.09), (d * .4, -.025, .015), (d * .4, .025, .015), (d, .06, -.09)], .005, "clothc", "#5a4630", n=4)
    return b


# Hauteur de la base de la calotte sous le sommet de la tête (m). Une casquette repose sur le front : bord juste au-dessus des sourcils
# (les yeux sont à environ 0,12 m sous le sommet), visière comprise ; un feutre ou une paille, au bord plus large, s'enfonce un peu plus.
HAT_DROP = {"casquette": .074, "paille": .088, "feutre": .088}


def dress(key, acc, arm, fine, shift, hands):
    """Crée les accessoires d'une pose, placés d'après les os de la tête, du dos et de la main."""
    rng, W, out = random.Random(key), arm.matrix_world, []
    bone = lambda end: next((p for p in arm.pose.bones if p.name.endswith(end)), None)
    follow = lambda p: W @ p.matrix @ p.bone.matrix_local.inverted() @ W.inverted()
    pts = []                                               # tête au repos
    for o in fine:
        g = next((g.index for g in o.vertex_groups if g.name.endswith("Head")), None)
        if g is not None:
            pts += [tuple(o.matrix_world @ v.co) for v in o.data.vertices if any(q.group == g and q.weight > .9 for q in v.groups)]
    H = np.array(pts)
    top = H[:, 2].max()
    crown = H[(H[:, 2] > top - .1) & (H[:, 2] < top - .06)]
    lo, hi = crown.min(0), crown.max(0)
    eyes = [bone("REye"), bone("LEye")]

    def add(b, M, nm="acc"):
        ob = b.build(nm, bpy.context.scene.collection)
        ob.data.transform(Matrix.Translation(shift) @ M)
        out.append(ob)
    for k in acc:
        if k in ("casquette", "paille", "feutre"):
            c = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, top - HAT_DROP[k]))
            add(hat(k, rng, (hi[0] - lo[0]) / 2 + .008, (hi[1] - lo[1]) / 2 + .008), follow(bone("Head")) @ Matrix.Translation(c) @ Matrix.Rotation(math.radians(-6), 4, "X"), k)
        elif k == "lunettes" and all(eyes):
            e = [W @ q.bone.matrix_local.translation for q in eyes]
            front = H[(H[:, 2] > e[0].z - .02) & (H[:, 2] < e[0].z + .02)][:, 1].min()
            add(glasses(rng, abs(e[0].x - e[1].x) / 2), follow(bone("Head")) @ Matrix.Translation(((e[0].x + e[1].x) / 2, front + .004, e[0].z)), k)
        elif k == "dos":
            sp = bone("Spine2") or bone("Spine1")
            z = (W @ sp.bone.matrix_local.translation).z - .02
            ys = [(o.matrix_world @ v.co) for o in fine for v in o.data.vertices]
            y = max(p.y for p in ys if abs(p.x) < .1 and abs(p.z - z) < .15)
            add(backpack(rng), follow(sp) @ Matrix.Translation((0, y - .01, z)), k)
        elif k == "sac":
            add(bag(rng), Matrix.Translation(hands[rng.randrange(2)]), k)
    return out


def part_of(m, folder):
    """Morceau texturé d'un matériau Rocketbox (m220_body, m220_helmet...) : le texte après le préfixe, s'il a une texture ; sinon le corps."""
    n = re.sub(r"\.\d+$", "", m.name)                  # Blender ajoute .001 aux noms répétés
    k = n.split("_", 1)[1].lower() if "_" in n else "body"
    return k if any(p.stem.lower().endswith(k + "_color") for p in folder.glob("*.tga")) else "body"


def skin(m, folder):
    """Matériau : couleur et relief photographiés, découpe des cheveux."""
    part = part_of(m, folder)
    tex = {p.stem.lower(): p for p in folder.glob("*.tga")}
    col = next((p for k, p in tex.items() if k.endswith(part + "_color")), None)
    nor = next((p for k, p in tex.items() if k.endswith(part + "_normal")), None)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(b.outputs[0], out.inputs[0])
    b.inputs["Roughness"].default_value = .72 if part == "body" else .55
    if part == "opacity" and col:                      # cheveux, cils : on garde la transparence d'origine
        im = bpy.data.images.load(str(col), check_existing=True)
        if max(im.size) > 1024:
            im.scale(1024, 1024)
        im.pack()
    elif col:
        im = jpeg(col, True)
    if col:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = im
        nt.links.new(tone(nt, dye(nt, t.outputs[0]) if part == "body" else t.outputs[0]) if part != "opacity" else t.outputs[0], b.inputs["Base Color"])
        if part == "opacity":
            nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if nor and part != "opacity":
        t, nm = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeNormalMap")
        t.image = jpeg(nor, False)
        nt.links.new(t.outputs[0], nm.inputs["Color"])
        nt.links.new(nm.outputs[0], b.inputs["Normal"])


def load(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), use_anim=True)
    return [o for o in bpy.data.objects if o not in before]


def drop(obs):
    for o in obs:
        bpy.data.objects.remove(o)


LOWER = ("Pelvis", "Thigh", "Calf", "Foot", "Toe")


def sample(path, t, keep):
    """Orientation absolue (repère de l'armature du mouvement, monde) de chaque os de `keep` à l'instant t (0 à 1) du mouvement."""
    obs = load(path)
    src = next(o for o in obs if o.type == "ARMATURE")
    f0, f1 = src.animation_data.action.frame_range
    bpy.context.scene.frame_set(int(f0 + (f1 - f0) * t))
    bpy.context.view_layer.update()
    out = {q.name: (src.matrix_world @ q.matrix).to_quaternion() for q in src.pose.bones if q.name in keep}
    drop(obs)
    return out


def take(arm, path, t, upper=None, look=(0., 0.)):
    """Donne à `arm` la pose du mouvement `path` à l'instant t (0 à 1).

    Les deux squelettes ont les mêmes os mais pas la même pose de repos : on recopie donc
    l'orientation absolue de chaque os, en gardant les longueurs d'os du personnage.
    upper : autre mouvement (chemin) dont on prend le haut du corps (colonne, bras, tête) à l'instant t.
    look : (lacet, tangage) en radians de la tête par rapport au corps, pour que les passants ne fixent pas tous l'objectif."""
    inv, new = arm.matrix_world.inverted(), {}
    keep = {p.name for p in arm.pose.bones}
    rots = sample(path, t, keep)
    if upper:
        up = sample(upper, t, keep)
        rots.update({k: v for k, v in up.items() if not any(w in k for w in LOWER)})
    if arm.animation_data:
        arm.animation_data_clear()
    for pb in arm.pose.bones:                          # parents d'abord
        rest, par = pb.bone.matrix_local, pb.parent
        M = new[par.name] @ par.bone.matrix_local.inverted() @ rest if par else rest.copy()
        q = rots.get(pb.name)
        if q:
            rot = (inv.to_quaternion() @ q)
            chain = {pb.name} | {a.name for a in pb.bone.parent_recursive}
            k = (.4 if "Bip01 Neck" in chain else 0.) + (.6 if "Bip01 Head" in chain else 0.)
            if k and any(look):                        # le haut du cou et la tête se tournent ensemble ; les yeux suivent la tête
                rot = Quaternion((0, 0, 1), look[0] * k) @ Quaternion((0, 1, 0), look[1] * k) @ rot
            loc = M.to_translation()
            M = rot.to_matrix().to_4x4()
            M.translation = loc
        new[pb.name] = M
        kw = {"parent_matrix": new[par.name], "parent_matrix_local": par.bone.matrix_local} if par else {}
        pb.matrix_basis = pb.bone.convert_local_to_pose(M, rest, invert=True, **kw)


def prepare(log, only=None):
    cat = everything()
    made = set()
    sc = bpy.context.scene
    for who in names(True):
        if only and who not in only:
            continue
        folder = SRC / who
        obs = load(next(folder.glob("*.fbx")))
        arm = next(o for o in obs if o.type == "ARMATURE")
        # le personnage est livré en plusieurs niveaux de détail : on garde le plus fin
        skins = [o for o in obs if o.type == "MESH"]
        fine = [o for o in skins if "hipoly" in o.name.lower()] or [max(skins, key=lambda o: len(o.data.polygons))]
        for m in {m for o in fine for m in o.data.materials if m}:
            skin(m, folder)
        for o in fine:
            zones(o, folder)
        body = Body(arm, fine)
        for key, (w, mv, t, acc, up, look) in cat.items():
            if w != who:
                continue
            base = key[:-1] if key.endswith("n") else key           # la version de nuit est la même personne, sans lunettes de soleil
            rng = random.Random(base + who)
            size = body.shape(rng, sex(who) == "F")
            skin_tone = rng.choice(tones_for(who))
            take(arm, SRC / "moves" / f"{mv}.fbx", t, SRC / "moves" / f"{up}.fbx" if up else None, look)
            bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            parts = []
            for o in fine:
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
                me.transform(o.matrix_world)
                me.attributes.new("teint", "FLOAT_VECTOR", "FACE").data.foreach_set("vector", np.tile(np.array(skin_tone, np.float32), len(me.polygons)))
                ob = bpy.data.objects.new(key, me)
                sc.collection.objects.link(ob)
                parts.append(ob)
            bpy.ops.object.select_all(action="DESELECT")
            hands = []                                 # milieu de chaque main, mesuré sur le maillage en pose
            for side in (" R ", " L "):
                P = []
                for o, ob in zip(fine, parts):
                    g = {q.index for q in o.vertex_groups if side in q.name and "Finger" in q.name}
                    P += [tuple(ob.data.vertices[v.index].co) for v in o.data.vertices if any(q.group in g and q.weight > .6 for q in v.groups)]
                hands.append(Vector(np.mean(P, axis=0)) if P else Vector((0, 0, .8)))
            parts += dress(base, acc, arm, fine, Vector((0, 0, 0)), hands)
            body.reset()
            for ob in parts:
                ob.select_set(True)
            bpy.context.view_layer.objects.active = parts[0]
            if len(parts) > 1:
                bpy.ops.object.join()
            ob = bpy.context.view_layer.objects.active
            me = ob.data
            co = np.empty(len(me.vertices) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            lo, hi = co.min(0), co.max(0)
            co = (co - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]) * size
            me.vertices.foreach_set("co", co.ravel())
            me.shade_smooth()
            ob.name = me.name = key
            lt = ob.copy()
            lt.data = me.copy()
            lt.name = key + "_leger"
            sc.collection.objects.link(lt)
            d = lt.modifiers.new("d", "DECIMATE")
            n = sum(len(p.vertices) - 2 for p in me.polygons)
            d.ratio = min(1., LIGHT / n)
            bpy.ops.object.select_all(action="DESELECT")
            lt.select_set(True)
            bpy.context.view_layer.objects.active = lt
            bpy.ops.object.modifier_apply(modifier="d")
            made |= {ob, lt}
            log(f"{key} : {who}, {mv}, {n} triangles, taille {hi[2] - lo[2]:.2f} m, emprise {hi[0] - lo[0]:.2f} x {hi[1] - lo[1]:.2f}")
        drop([o for o in obs])
    bpy.data.libraries.write(str(CACHE), made, path_remap="ABSOLUTE", compress=True)
    for o in made:
        bpy.data.objects.remove(o)


def place_roles(used, log):
    """Personnages de métier, rares : on convertit quelques passants déjà placés (même position, même direction).
    Policiers sur Bourbon Street (5 la nuit, 1 le jour), livreur devant les vitrines, sportifs sur la promenade de la berge.
    `used` est le dictionnaire des copies de la scène (inst.pts) ; la ville est lue dans <dossier>/city.json (argument de build_city.py)."""
    import json
    from pathlib import Path
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    f = Path(a[0]) / "city.json" if a else None
    if not isinstance(used, dict) or not f or not f.exists():
        return
    city = json.loads(f.read_text(encoding="utf-8"))
    night, rng = is_night(), random.Random(77)
    have = set(catalogue(night))
    cand = [(k, r) for k, v in used.items() if k.startswith(("marche_", "debout_")) for r in v]

    def convert(role, near, n):
        """Convertit n passants d'une liste de candidats : debout -> pose debout du rôle, marche -> pose de marche."""
        pool = [c for c in cand if near(c[1][0], c[1][1])]
        rng.shuffle(pool)
        done = 0
        for k, r in pool:
            if done >= n or f"pro_{role}_0" not in have or r not in used.get(k, ()):
                continue
            used[k].remove(r)
            key = f"pro_{role}_0" if k.startswith("debout") else f"pro_{role}_{rng.choice((1, 2))}"
            used.setdefault(key, []).append((*r[:3], r[3], 1., 1., 1., 1., 1., 1., 1., 1., 1.))      # tenue d'origine
            done += 1
        return done
    seg = [(p, q) for c in city["centerlines"] if c["street"] == "Bourbon St" for p, q in zip(c["pts"], c["pts"][1:])]

    def d_seg(x, y):
        """Distance au plus proche tronçon de l'axe de Bourbon Street."""
        best = 1e9
        for p, q in seg:
            L2 = (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2 or 1.
            t = max(0., min(1., ((x - p[0]) * (q[0] - p[0]) + (y - p[1]) * (q[1] - p[1])) / L2))
            best = min(best, math.hypot(x - p[0] - t * (q[0] - p[0]), y - p[1] - t * (q[1] - p[1])))
        return best
    got = {"police": convert("police", lambda x, y: d_seg(x, y) < 6., 5 if night else 1)}
    shops = [(r[0], r[1]) for k, v in used.items() if k.startswith(("shop_", "arch_shop")) for r in v]
    got["livraison"] = convert("livraison", lambda x, y: any(abs(x - a) < 3.5 and abs(y - b) < 3.5 for a, b in shops), 1 if night else 2)
    try:
        from cityforge import vie as plan
        pr = plan.promenade(city)                       # bande de la crête de la berge, la même que celle du graphe piéton
    except ImportError:
        pr = None
    if pr:
        bande = lambda x, y: pr[0] < x < pr[1] and pr[2] < y < pr[3]
        for role in ("sport", "sport_h"):
            n = 1                                      # un joggeur et une joggeuse sur toute la promenade : l'occasionnel
            k = convert(role, bande, n)
            for _ in range(n - k):                      # pas assez de promeneurs à convertir : on ajoute le sportif sur la promenade
                if f"pro_{role}_1" in have:
                    sens = rng.choice((-1., 1.))
                    used.setdefault(f"pro_{role}_{rng.choice((1, 2))}", []).append(
                        (rng.uniform(pr[0], pr[1]), (pr[2] + pr[3]) / 2 + rng.uniform(-1.5, 1.5), 4.4, sens * math.pi / 2, 1., 1., 1., 1., 1., 1., 1., 1., 1.))
                    k += 1
            got[role] = k
    log("personnages de métier :", ", ".join(f"{k} {v}" for k, v in got.items() if v) or "aucun")


def load_people(coll, used, log):
    """Renvoie (modules fins, modules légers) pour les poses utilisées."""
    place_roles(used, log)
    want = [k for k in catalogue() if k in used]
    with bpy.data.libraries.load(str(CACHE)) as (src, dst):
        dst.objects = [k for n in want for k in (n, n + "_leger") if k in src.objects]
    got = {o.name.split(".")[0]: o for o in dst.objects}
    for o in dst.objects:
        coll.objects.link(o)
    return {k: got[k] for k in want}, {k: got[k + "_leger"] for k in want if k + "_leger" in got}


def ready(log):
    """Vrai si des passants sont disponibles (les prépare au besoin)."""
    if not names():
        return False
    if not CACHE.exists():
        log("préparation des passants (une seule fois, une dizaine de minutes)")
        prepare(log)
    return True
