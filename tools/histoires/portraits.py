"""Portraits d'essai d'un personnage, dans Blender, sans Unreal ni envoi : mélanges de visages inventés d'Epic, peau, cheveux et barbe.
À montrer à l'utilisateur AVANT de fabriquer la tête (personnage_mh.sh ; « rig » envoie le visage choisi à Epic, avec son accord).

    blender -b --factory-startup --python-exit-code 1 -P tools/histoires/portraits.py -- <fiche.json> <sortie.png> [largeur d'un portrait]

Fiche : {nom: {"visage": {"Walter": .5, "Victor": .5}, "peau": "Bruce", "teinte": [r, g, b], "cheveux": "Hair_S_SlickBack", "barbe": "Beard_S_Full",
"couleur": [r, g, b], "couleur_barbe": [r, g, b], "gris": 0.3, "iris": [r, g, b], "angle": 28, "rides": 1.0, "racines": false}}
« racines » : faux si les racines peintes font des taches au bord des cheveux longs
« relief » : la tête dont on prend les rides (toutes ont le même dépliage). « visage » accepte des poids négatifs (éloigner d'un trait) ; leur somme est ramenée à 1. Aperçu : les mèches sont des cartes, le jeu aura de vrais poils.
"""
import json, math, sys
from pathlib import Path

import bpy
import numpy as np

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "blender"))
import tetes_mh as M
from mathutils import Vector

A = sys.argv[sys.argv.index("--") + 1:]
FICHE, SORTIE, LARGE = json.loads(Path(A[0]).read_text(encoding="utf-8")), Path(A[1]), int(A[2]) if len(A) > 2 else 760
SORTIE.parent.mkdir(parents=True, exist_ok=True)


_fiche = M.fiche_coiffures


def coiffures():
    """La fiche des coiffures, plus les barbes écrites sur le disque qui n'y figurent pas."""
    d = _fiche()
    for x in (M.MH / "coiffures").iterdir():
        if x.is_dir() and x.name not in d:
            tx = {"0": f"{x.name}_CardsAtlas_Tangent", "1": f"{x.name}_CardsAtlas_Attribute"}
            d[x.name] = [dict(groupe=0, lod=i, maillage=f"{x.name}_CardsMesh_Group0_LOD{i}", textures=tx) for i in range(5)]
    return d


M.fiche_coiffures = coiffures
_image, _reference = M._image, M.reference


def image(chemin, taille, mode=None):
    """Atlas de barbe plus petits que ceux des cheveux : ramenés à la taille demandée."""
    px = _image(chemin, taille, mode)
    k = taille // px.shape[0]
    return np.repeat(np.repeat(px, k, 0), k, 1) if k > 1 else px


M._image = image


def brut(n, lod):
    return M.brute(M.MH / n / f"MHC_{n}_Head.fbx", lod)


def melange(poids, lod=1):
    """La tête mêlée, calée sur les yeux : (dictionnaire comme `brute`)."""
    yeux = lambda b: M.morceau(b, {"eyeLeft": "o", "eyeRight": "o"})[0].mean(0)
    s = sum(poids.values())
    noms = sorted(poids, key=lambda n: -poids[n])
    b = brut(noms[0], lod)
    o = yeux(b)
    p = sum((poids[n] / s) * (brut(n, lod)["p"] - yeux(brut(n, lod))) for n in noms) + o
    return {**b, "p": p}


def poils(nom, coul, gris, rug=.45):
    """Matière des cartes : une part des mèches grise, tirée de la graine de chaque mèche."""
    m = bpy.data.materials.new("poils")
    m.use_nodes = True
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(M.texture_cheveux(nom, 1024)), check_existing=True)
    # la part de gris est posée sommet par sommet (attribut « gris » : plus forte aux tempes), mèche par mèche grâce au bruit
    no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 220; no.inputs["Detail"].default_value = 2
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "gris"
    d = nt.nodes.new("ShaderNodeMath"); d.operation = "SUBTRACT"
    r = nt.nodes.new("ShaderNodeValToRGB")
    r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .42, .72
    r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*coul, 1), (.30, .285, .27, 1)
    d.operation = "ADD"
    nt.links.new(at.outputs["Fac"], d.inputs[1])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"; mx.inputs[0].default_value = 1
    nt.links.new(no.outputs[0], d.inputs[0]); nt.links.new(d.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], mx.inputs[6]); nt.links.new(t.outputs[0], mx.inputs[7])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = rug
    return m


def maille(nom, p, f, uv, mat, lisse=True):
    me = bpy.data.meshes.new(nom)
    me.from_pydata(p.tolist(), [], f.tolist())
    me.uv_layers.new().data.foreach_set("uv", uv.reshape(-1, 2).ravel().astype("f4"))
    me.polygons.foreach_set("use_smooth", [lisse] * len(f))
    me.materials.append(mat); me.update()
    o = bpy.data.objects.new(nom, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def peau(nom, k, T):
    n = k.get("peau") or max(k["visage"], key=k["visage"].get)
    dst = SORTIE.parent / f"peau_{SORTIE.stem}_{nom}.png"
    dst.unlink(missing_ok=True)
    coul = np.array(k.get("couleur", (.03, .02, .012))) * .8 + .03 * k.get("gris", 0)
    M.peinture(n, k.get("cheveux") if k.get("racines", True) else None, tuple(coul), dst, graine=k.get("graine", 2), epais=k.get("sourcils", 1.0), homme=True)
    if k.get("cicatrice"):
        cicatrice(dst, k["cicatrice"][0])
    m = M.matiere("peau_" + nom, dst, M.MH / k.get("relief", n) / "T_Face_Normal.png", teinte=k.get("teinte", (1, 1, 1)), rug=.46)
    nt, b = m.node_tree, m.node_tree.nodes["Principled BSDF"]
    b.inputs["Subsurface Weight"].default_value, b.inputs["Subsurface Scale"].default_value = .12, .012
    b.inputs["Subsurface Radius"].default_value = (1, .5, .35)
    b.inputs["Specular IOR Level"].default_value = .4
    N = next(x for x in nt.nodes if x.type == "NORMAL_MAP"); N.inputs["Strength"].default_value = k.get("rides", 1.0)
    # la normale d'Epic est au format DirectX : vert inversé
    s = nt.nodes.new("ShaderNodeSeparateColor"); c = nt.nodes.new("ShaderNodeCombineColor"); i = nt.nodes.new("ShaderNodeMath"); i.operation = "SUBTRACT"; i.inputs[0].default_value = 1
    t = N.inputs["Color"].links[0].from_node
    nt.links.new(t.outputs[0], s.inputs[0]); nt.links.new(s.outputs[1], i.inputs[1]); nt.links.new(s.outputs[0], c.inputs[0]); nt.links.new(i.outputs[0], c.inputs[1]); nt.links.new(s.outputs[2], c.inputs[2]); nt.links.new(c.outputs[0], N.inputs["Color"])
    cav = M.MH / k.get("relief", n) / "T_Face_Cavity.png"
    if cav.exists():                                                     # creux des pores et des rides, plus sombres
        tc = nt.nodes.new("ShaderNodeTexImage"); tc.image = bpy.data.images.load(str(cav)); tc.image.colorspace_settings.name = "Non-Color"
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type, mx.blend_type = "RGBA", "MULTIPLY"; mx.inputs[0].default_value = min(1, .4 * k.get("rides", 1.0))
        nt.links.new(b.inputs["Base Color"].links[0].from_socket, mx.inputs[6]); nt.links.new(tc.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    return m


def tete(nom, k, x):
    b = melange(k["visage"])
    T = {"head": M.morceau(b, {"head": "p"})[:4]}
    obs = []
    p, f, uv, _ = T["head"]
    o = maille("tete", p, f, uv, peau(nom, k, T)); obs.append(o)
    q, g, v, _, _ = M.morceau(b, {"eyeLeft": "o", "eyeRight": "o"})
    ir = k.get("iris", (.16, .08, .03))
    im = SORTIE.parent / ("oeil_%02x%02x%02x.png" % tuple(int(255 * c) for c in ir))
    me = M.matiere("oeil_" + nom, M.oeil(ir, im), rug=.05)
    maille("yeux", q, g, v, me).parent = o
    q, g, v, _, _ = M.morceau(b, {"eyelashes": "c"})
    mc = M.matiere("cils_" + nom, M.cils(SORTIE.parent / f"cils_{SORTIE.stem}.png"), alpha=True, teinte=(.02, .015, .01))
    maille("cils", q, g, M.uv_cils(q, g), mc).parent = o
    T2 = {"head": T["head"]}
    c0 = p[p[:, 2] > p[:, 2].max() - .15].mean(0)
    for cle, teinte, gr in (("cheveux", k.get("couleur", (.03, .02, .012)), k.get("gris", 0)), ("barbe", k.get("couleur_barbe", k.get("couleur", (.03, .02, .012))), k.get("gris_barbe", k.get("gris", 0)))):
        if k.get(cle):
            P, F, U = M._cartes(k[cle], 1)
            femme = cle == "cheveux" and P[:, 2].max() < 1.7          # une barbe s'arrête plus bas que le crâne : ne pas la croire de femme
            M.reference = lambda h, f=femme: _reference(not f)
            q = M.vers_tete(P, T2)
            M.reference = _reference
            if cle == "cheveux" and k.get("avance"):                     # racine des cheveux plus basse sur le front (mètres : avant, bas)
                q = q + np.array([0, -k["avance"][0], -k["avance"][1]]) * np.clip((c0[1] - q[:, 1]) / .06, 0, 1)[:, None]
            q = decolle(q, p, f, k.get("epaisseur_" + cle, .0045 if cle == "barbe" else .002))
            h = maille(cle, q, F, U, poils(k[cle], teinte, gr)); h.parent = o
            bas = np.clip((p[:, 2].max() - .055 - q[:, 2]) / .07, 0, 1) if cle == "cheveux" else np.full(len(q), .6)
            h.data.attributes.new("gris", "FLOAT", "POINT").data.foreach_set("value", (gr * (.15 + .85 * bas) - .22).astype("f4"))
    c = p[p[:, 2] > p[:, 2].max() - .24].mean(0)
    pull(p, f, k).parent = o
    for h in pilosite(p, f, uv, k):
        h.parent = o
    return o, c, p[:, 2].max()


JOUES = ((66, 135), (80, 135), (90, 178), (122, 203), (146, 195), (160, 187), (180, 191), (200, 187), (214, 195), (238, 203), (270, 178), (280, 135), (294, 135), (290, 200),
         (265, 248), (225, 270), (180, 276), (135, 270), (95, 248), (70, 200))            # barbe de quelques jours, dans le dépliage commun (sur 360, y vers le bas)


def zone_barbe(u, v, rng):
    """Vrai là où pousse la barbe (UV de 0 à 1), bord irrégulier, lèvres à nu."""
    x, y = u * 360 + rng.normal(0, 3.5, len(u)), (1 - v) * 360 + rng.normal(0, 3.5, len(u))
    ok = np.zeros(len(u), bool)
    for (a, b), (c, d) in zip(JOUES, JOUES[1:] + JOUES[:1]):
        ok ^= ((b > y) != (d > y)) & (x < (c - a) * (y - b) / (d - b + 1e-9) + a)
    return ok & (((x - 180) / 38) ** 2 + ((y - 211) / 14.5) ** 2 > 1)


def brins(nom, p, f, uv, n, dans, longueur, sens, couleurs, part_gris, rayon, rng):
    """Vrais poils courts plantés dans la peau : `dans(u, v)` choisit où, `sens(point, normale)` la direction."""
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    nn = np.cross(b - a, c - a); aire = np.linalg.norm(nn, axis=1); nn /= aire[:, None] + 1e-15
    k = rng.choice(len(f), n, p=aire / aire.sum())
    w = rng.random((n, 2)); s = w.sum(1) > 1; w[s] = 1 - w[s]; w = np.c_[1 - w.sum(1), w]
    P, U, N = (p[f[k]] * w[:, :, None]).sum(1), (uv[k] * w[:, :, None]).sum(1), nn[k]
    ok = dans(U[:, 0], U[:, 1]); P, N = P[ok], N[ok]
    if not len(P):
        return []
    D = sens(P, N) + rng.normal(0, .22, P.shape); D /= np.linalg.norm(D, axis=1)[:, None]
    L = longueur * rng.uniform(.5, 1.2, len(P))
    pts = np.stack([P - N * .0003, P + D * (L / 2)[:, None], P + (D * .9 - N * .15) * L[:, None]], 1)
    gris = rng.random(len(P)) < part_gris
    obs = []
    for i, (sel, coul) in enumerate(((~gris, couleurs[0]), (gris, couleurs[1]))):
        if not sel.any():
            continue
        h = bpy.data.hair_curves.new(nom); h.add_curves([3] * int(sel.sum()))
        h.points.foreach_set("position", pts[sel].ravel().astype("f4"))
        h.points.foreach_set("radius", np.tile([rayon, rayon * .8, rayon * .2], int(sel.sum())).astype("f4"))
        m = bpy.data.materials.new(nom); m.use_nodes = True
        q = m.node_tree.nodes["Principled BSDF"]; q.inputs["Base Color"].default_value, q.inputs["Roughness"].default_value = (*coul, 1), .4
        h.materials.append(m)
        o = bpy.data.objects.new(nom, h); bpy.context.scene.collection.objects.link(o); obs.append(o)
    return obs


def pilosite(p, f, uv, k):
    """Barbe de quelques jours (« jours » : longueur en mm) et sourcils, en vrais brins."""
    rng = np.random.default_rng(5)
    noir, clair = tuple(k.get("couleur", (.03, .02, .012))), (.42, .40, .37)
    obs = []
    if k.get("jours"):
        g = k.get("gris_barbe", .4)
        obs += brins("jours", p, f, uv, 420000, lambda u, v: zone_barbe(u, v, rng), k["jours"] / 1000, lambda P, N: N * .55 + np.array([0, -.1, -.8]), (noir, clair), g, .00005, rng)
    if k.get("brins_sourcils", 1):
        M_ = M.sourcils(1024, k.get("graine", 2), k.get("sourcils", 1.2) * 1.3, True)
        cic = k.get("cicatrice")

        def dans(u, v):
            i, j = np.clip((v * 1024).astype(int), 0, 1023), np.clip((u * 1024).astype(int), 0, 1023)
            ok = (M_[i, j] > .25) & (rng.random(len(u)) < .85)
            if cic:                                                      # la cicatrice coupe le sourcil
                x = cic[0] + (v - .676) * .35
                ok &= np.abs(u - x) > .0075
            return ok
        obs += brins("sourcils", p, f, uv, 900000, dans, .0072, lambda P, N: N * .32 + np.c_[np.sign(P[:, 0]) * .75, np.zeros(len(P)), np.full(len(P), .28)], (noir, clair), .06, .00006, rng)
    return obs


def cicatrice(dst, u0):
    """Trait pâle et rosé du front à la pommette, par-dessus le sourcil."""
    t = 2048
    px = M._image(dst, t)[..., :3].copy()
    v, u = (np.mgrid[0:t, 0:t] + .5) / t
    x = u0 + (v - .676) * .35 + .0016 * np.sin(v * 160) + .0009 * np.sin(v * 420)
    l = np.exp(-((u - x) / .0034) ** 2) * M.lisse((v - .575) / .02) * M.lisse((.735 - v) / .025) * (np.abs(v - .632) > .017)
    b = np.exp(-((u - x) / .009) ** 2) * M.lisse((v - .575) / .02) * M.lisse((.735 - v) / .025) * (np.abs(v - .632) > .017)
    px *= 1 - .16 * b[..., None] * np.array([.2, 1, .9])
    px += (np.array([.86, .68, .62]) - px) * (.8 * l)[..., None]
    M._ecrit(dst, px.astype(np.float32))


def decolle(q, p, f, d):
    """Éloigne les cartes de la peau : posées sur un autre crâne, elles s'y enfonçaient par endroits. Rien n'est plus près de la peau que `d`."""
    from mathutils.bvhtree import BVHTree
    a = BVHTree.FromPolygons([tuple(x) for x in p], [tuple(int(i) for i in x) for x in f])
    s = q.copy()
    for i, x in enumerate(q):
        h, n, _, _ = a.find_nearest(x, .03)
        if h is not None:
            e = (Vector(x) - h).dot(n)
            if e < d:
                s[i] = np.array(x) + np.array(n) * (d - e) * .8
    return s


def pull(p, f, k):
    """Un col roulé sombre tiré du cou lui-même : le regard reste sur le visage."""
    haut = p[:, 2].max() - k.get("col", .285)
    N = np.zeros_like(p)
    fn = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    for i in range(3):
        np.add.at(N, f[:, i], fn)
    N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
    g = f[(p[f][:, :, 2] < haut).any(1)]
    m = bpy.data.materials.new("pull"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*k.get("pull", (.012, .013, .016)), 1), .9
    q = p + N * (.006 + .010 * np.clip((haut - p[:, 2]) / .05, 0, 1))[:, None]
    q[:, 2] = np.minimum(q[:, 2], haut + .004)
    u, inv = np.unique(g, return_inverse=True)
    o = maille("pull", q[u], inv.reshape(-1, 3), np.zeros((len(g), 3, 2)), m)
    s = o.modifiers.new("s", "SOLIDIFY"); s.thickness, s.offset = .006, 1
    return o


def lampe(genre, energie, pos, vise, taille, coul):
    l = bpy.data.lights.new("l", "AREA"); l.energy, l.size, l.color = energie, taille, coul
    o = bpy.data.objects.new("l", l); o.location = pos
    d = np.array(vise) - np.array(pos)
    o.rotation_euler = Vector(d).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def main():
    S = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    n = len(FICHE)
    S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = int(A[3]) if len(A) > 3 else 96; S.cycles.use_denoising = True
    S.cycles.transparent_max_bounces = 24
    S.render.resolution_x, S.render.resolution_y = LARGE, int(LARGE * 1.2)
    S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.view_settings.exposure = .55
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.055, .06, .07, 1)
    images = []
    for nom, k in FICHE.items():
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        o, c, haut = tete(nom, k, 0)
        for vue, ang in k.get("vues") or ((("face", k.get("angle", 24)), ("trois_quarts", -52)) if k.get("deux", True) else (("face", k.get("angle", 24)),)):
            serre = vue == "cinema"                                      # gros plan, une seule lampe chaude de côté, contre-jour froid : la nuit du cimetière
            for l in [x for x in bpy.data.objects if x.type in ("LIGHT", "CAMERA")]:
                bpy.data.objects.remove(l)
            a = math.radians(ang)
            d = 1.25
            av = np.array([math.sin(a), -math.cos(a), 0])
            dr = np.array([math.cos(a), math.sin(a), 0])
            vise = np.array([c[0], c[1], haut - (.135 if serre else .125)])
            cam = bpy.data.cameras.new("c"); cam.lens = 112 if serre else 92; cam.sensor_width = 24; cam.sensor_fit = "HORIZONTAL"
            cam.dof.use_dof, cam.dof.aperture_fstop, cam.dof.focus_distance = True, 2.0 if serre else 4.0, d - .085
            co = bpy.data.objects.new("c", cam); S.collection.objects.link(co); S.camera = co
            co.location = vise + av * d + np.array([0, 0, .02])
            co.rotation_euler = Vector(vise - np.array(co.location)).to_track_quat("-Z", "Y").to_euler()
            lampe("", 15 if serre else 17, vise + av * .75 - dr * .75 + np.array([0, 0, .45]), vise, .45, (1, .91, .80))
            lampe("", 1.6 if serre else 6, vise + av * .9 + dr * .9 + np.array([0, 0, .1]), vise, .9, (.72, .84, 1))
            lampe("", 13 if serre else 16, vise - av * .8 + dr * .55 + np.array([0, 0, .45]), vise, .35, (.70, .84, 1))
            S.render.resolution_y = int(LARGE * (.5625 if serre else 1.2))
            cam.sensor_width = 36 if serre else 24
            w.node_tree.nodes["Background"].inputs[0].default_value = (.006, .008, .012, 1) if serre else (.055, .06, .07, 1)
            S.render.filepath = str(SORTIE.with_name(f"{SORTIE.stem}_{nom}_{vue}.png"))
            bpy.ops.render.render(write_still=True)
            images.append(S.render.filepath)
            print("[portrait]", S.render.filepath, flush=True)


main()
