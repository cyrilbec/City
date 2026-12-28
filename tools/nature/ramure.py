"""Ramure des arbres et buissons : des rameaux (brindille et vraies feuilles) construits une fois, copiés des milliers de
fois sur le bois par un modificateur Geometry Nodes ; écorce creusée et moussue des vieux chênes.

Le feuillage d'un arbre est donc une liste de poses (point, rotation, échelle, variante) : la même donnée sert au rendu et à
l'export (tools/nature/export_fbx.py écrit les rameaux à part, à poser en copies dans le jeu).
"""
import math
import zlib

import bpy
import numpy as np

# feuille : longueur (m), demi-largeur / longueur, rameau : rayon (m), feuilles ; couleurs linéaires sombre et claire
ESPECES = {
    # chêne vert : petites feuilles allongées de 5 à 8 cm, vert sombre et mat
    "chene": dict(L=(0.052, 0.082), w=0.21, R=0.36, n=92, c=((0.022, 0.044, 0.014), (0.050, 0.088, 0.024), (0.095, 0.140, 0.035), (0.033, 0.064, 0.020))),
    "peuplier": dict(L=(0.060, 0.090), w=0.38, R=0.34, n=64, c=((0.070, 0.125, 0.025), (0.120, 0.200, 0.040), (0.200, 0.280, 0.060), (0.095, 0.160, 0.032))),
    "aubepine": dict(L=(0.036, 0.055), w=0.33, R=0.26, n=80, c=((0.030, 0.062, 0.018), (0.060, 0.110, 0.030), (0.110, 0.170, 0.045), (0.045, 0.085, 0.024))),
    "pommier": dict(L=(0.050, 0.075), w=0.33, R=0.28, n=64, c=((0.045, 0.085, 0.022), (0.085, 0.140, 0.038), (0.140, 0.210, 0.055), (0.062, 0.110, 0.030))),
    "rosier": dict(L=(0.028, 0.044), w=0.30, R=0.17, n=58, c=((0.026, 0.058, 0.018), (0.052, 0.100, 0.030), (0.100, 0.150, 0.040), (0.040, 0.078, 0.024))),
    "sumac": dict(L=(0.085, 0.130), w=0.13, R=0.30, n=54, c=((0.040, 0.085, 0.020), (0.085, 0.145, 0.030), (0.150, 0.200, 0.040), (0.062, 0.115, 0.025))),
    # séquoia à feuilles d'if : des rameaux plats, aiguilles en deux rangs (L : longueur d'une aiguille ; n : par rameau)
    "sequoia": dict(L=(0.060, 0.090), w=0.19, R=0.74, n=300, forme="aiguilles", c=((0.014, 0.034, 0.011), (0.030, 0.064, 0.018), (0.066, 0.112, 0.026), (0.022, 0.048, 0.015))),
    "erable": dict(L=(0.130, 0.210), w=0.46, R=0.46, n=40, c=((0.050, 0.100, 0.018), (0.105, 0.185, 0.030), (0.200, 0.290, 0.050), (0.075, 0.140, 0.022))),
    "myrtillier": dict(L=(0.018, 0.028), w=0.33, R=0.20, n=110, c=((0.060, 0.135, 0.028), (0.110, 0.220, 0.040), (0.200, 0.310, 0.060), (0.085, 0.175, 0.032))),
    "rhodo": dict(L=(0.090, 0.150), w=0.17, R=0.30, n=44, c=((0.018, 0.050, 0.018), (0.035, 0.085, 0.026), (0.075, 0.140, 0.035), (0.026, 0.065, 0.022))),
}
VARIANTES = 4          # une par couleur : 0 cœur sombre ... 2 jeunes pousses claires
_G = {}


def _rng(nom):
    return np.random.default_rng(zlib.crc32(nom.encode()))


def gerbe(espece, k, loin, M, mats):
    """Un rameau : trois brindilles et leurs feuilles (2 triangles, légèrement pliées), dans une boule aplatie."""
    cle = (espece, k, loin)
    ob = _G.get(cle)
    if ob is not None:
        try:
            ob.name
            return ob
        except ReferenceError:
            pass
    E = ESPECES[espece]
    rng = _rng("gerbe|%s|%d" % (espece, k))
    x = M()
    R = E["R"]
    base = np.array(E["c"][k])
    if E.get("forme") == "aiguilles":
        _rameaux_plats(x, E, rng, base, loin)
        ob = x.objet("nat_rameau_%s_%d%s" % (espece, k, "_loin" if loin else ""), mats, False)
        _G[cle] = ob
        return ob
    brins = []
    for b in range(5):
        a = b * 1.2566 + rng.uniform(-0.4, 0.4)
        d = np.array((math.cos(a) * 0.8, math.sin(a) * 0.8, rng.uniform(-0.25, 0.55)))
        P = [np.zeros(3), d * R * 0.45 + rng.normal(0, 0.03, 3), d * R * 0.95 + rng.normal(0, 0.05, 3)]
        brins.append(P)
        if not loin:
            x.tube(P, [0.008, 0.005, 0.002], 3, np.array((0.06, 0.04, 0.025)), 1)
    n = 15 if loin else E["n"]
    gros = 2.9 if loin else 1.0
    for i in range(n):
        P = brins[i % 5]
        t = rng.uniform(0.15, 1.12)
        o = P[0] + (P[1] - P[0]) * min(t, 0.5) * 2 + (P[2] - P[1]) * max(t - 0.5, 0) * 2 + rng.normal(0, R * 0.11, 3)
        a = rng.uniform(0, 6.283)
        d = np.array((math.cos(a), math.sin(a), rng.uniform(-0.7, 0.5)))
        d /= np.linalg.norm(d)
        nor = np.array((rng.normal(0, 0.55), rng.normal(0, 0.55), 1.0))
        t_ = np.cross(d, nor)
        t_ /= np.linalg.norm(t_) + 1e-9
        nor = np.cross(t_, d)
        L = rng.uniform(*E["L"]) * gros
        w = L * E["w"]
        milieu = o + d * L * 0.52 - nor * w * 0.22
        V = [o, milieu + t_ * w + nor * w * 0.3, o + d * L, milieu - t_ * w + nor * w * 0.3]
        x.ajoute(V, [(0, 1, 2), (0, 2, 3)], base * rng.uniform(0.78, 1.28), 0)
    ob = x.objet("nat_rameau_%s_%d%s" % (espece, k, "_loin" if loin else ""), mats, False)
    _G[cle] = ob
    return ob


def _rameaux_plats(x, E, rng, base, loin):
    """Une touffe de résineux : des rameaux plats en éventail, un peu retombants, chacun une côte et deux rangs d'aiguilles."""
    R = E["R"]
    n = 7
    paires = max(4, E["n"] // (2 * n))
    for b in range(n):
        a = b * 6.2832 / n + rng.uniform(-0.45, 0.45)
        d = np.array((math.cos(a), math.sin(a), rng.uniform(-0.12, 0.34)))
        d /= np.linalg.norm(d)
        t = np.cross(d, (0, 0, 1.0))
        t /= np.linalg.norm(t) + 1e-9
        L = R * rng.uniform(0.65, 1.12)
        z0 = rng.normal(0, 0.07)
        P = lambda q: d * L * q + np.array((0, 0, z0 - 0.30 * L * q * q))
        ton = base * rng.uniform(0.8, 1.22)
        if loin:
            w = L * 0.36
            x.ajoute([P(0.02), P(0.5) + t * w - (0, 0, w * 0.15), P(1.05), P(0.5) - t * w - (0, 0, w * 0.15)], [(0, 1, 2), (0, 2, 3)], ton, 0)
            continue
        x.tube([P(0), P(0.5), P(1.0)], [0.006, 0.004, 0.0015], 3, np.array((0.055, 0.032, 0.020)), 1)
        for i in range(paires):
            q = 0.07 + 0.93 * (i + rng.uniform(0.2, 0.8)) / paires
            p = P(q)
            e = P(min(q + 0.05, 1.05)) - p
            e /= np.linalg.norm(e) + 1e-9
            for s in (1, -1):
                l = rng.uniform(*E["L"]) * (1.15 - 0.55 * q) * 1.35
                u = t * s * 0.82 + e * 0.57 + np.array((0, 0, rng.normal(-0.05, 0.14)))
                u /= np.linalg.norm(u)
                w = e * l * E["w"]
                x.ajoute([p - w, p + w, p + u * l], [(0, 1, 2)], ton * rng.uniform(0.85, 1.18) * (1.18 if q > 0.78 else 1.0), 0)
        x.ajoute([P(0.95) - t * 0.012, P(0.95) + t * 0.012, P(1.10)], [(0, 1, 2)], ton * 1.35, 0)


def feuillage(ob, espece, loin, poses, M, mats):
    """Accroche les rameaux au bois « ob ». poses : liste de (point, rotation Euler, échelle, variante)."""
    if not poses:
        return ob
    me = bpy.data.meshes.new(ob.name + "_points")
    me.vertices.add(len(poses))
    me.vertices.foreach_set("co", np.array([p[0] for p in poses], np.float32).ravel())
    me.attributes.new("rot", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array([p[1] for p in poses], np.float32).ravel())
    me.attributes.new("ech", "FLOAT", "POINT").data.foreach_set("value", np.array([p[2] for p in poses], np.float32))
    me.attributes.new("var", "INT", "POINT").data.foreach_set("value", np.array([p[3] for p in poses], np.int32))
    me.update()
    pts = bpy.data.objects.new(ob.name + "_points", me)
    g = bpy.data.node_groups.new("ramure_" + ob.name, "GeometryNodeTree")
    g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = g.nodes
    e, s, src, joint = n.new("NodeGroupInput"), n.new("NodeGroupOutput"), n.new("GeometryNodeObjectInfo"), n.new("GeometryNodeJoinGeometry")
    src.inputs["Object"].default_value = pts

    def attr(nom_, type_):
        a = n.new("GeometryNodeInputNamedAttribute")
        a.data_type = type_
        a.inputs["Name"].default_value = nom_
        return a.outputs["Attribute"]

    g.links.new(e.outputs[0], joint.inputs[0])
    rot, ech, var = attr("rot", "FLOAT_VECTOR"), attr("ech", "FLOAT"), attr("var", "INT")
    r = n.new("FunctionNodeEulerToRotation")
    g.links.new(rot, r.inputs["Euler"])
    vec = n.new("ShaderNodeCombineXYZ")
    for c in range(3):
        g.links.new(ech, vec.inputs[c])
    for k in range(VARIANTES):
        o = n.new("GeometryNodeObjectInfo")
        o.inputs["Object"].default_value = gerbe(espece, k, loin, M, mats)
        egal = n.new("FunctionNodeCompare")
        egal.data_type, egal.operation = "INT", "EQUAL"
        ea, eb = [x for x in egal.inputs if x.type == "INT"][:2]
        g.links.new(var, ea)
        eb.default_value = k
        i = n.new("GeometryNodeInstanceOnPoints")
        g.links.new(src.outputs["Geometry"], i.inputs["Points"])
        g.links.new(egal.outputs["Result"], i.inputs["Selection"])
        g.links.new(o.outputs["Geometry"], i.inputs["Instance"])
        g.links.new(r.outputs["Rotation"], i.inputs["Rotation"])
        g.links.new(vec.outputs[0], i.inputs["Scale"])
        g.links.new(i.outputs["Instances"], joint.inputs[0])
    g.links.new(joint.outputs[0], s.inputs[0])
    md = ob.modifiers.new("ramure", "NODES")
    md.node_group = g
    tri = [sum(len(p.vertices) - 2 for p in gerbe(espece, k, loin, M, mats).data.polygons) for k in range(VARIANTES)]
    ob["tris_rameaux"] = int(sum(tri[p[3]] for p in poses))
    ob["rameaux"] = len(poses)
    ob["espece"] = espece
    ob["poses"] = np.array([[*p[0], *p[1], p[2], p[3]] for p in poses], np.float32).ravel().tolist()
    return ob


# ------------------------------------------------------------------ écorce
def sillons(a, z, k):
    """Creux (0 à 1) d'une écorce fissurée : sillons verticaux sinueux qui se recoupent, autour de l'angle a, à la hauteur z."""
    u = a * k + 2.2 * np.sin(z * 1.9 + a * 3) + 0.9 * np.sin(z * 5.3 - a * 7)
    v = a * (k * 1.9) + 1.7 * np.sin(z * 3.1 + a * 5) + 2.0
    c1 = np.clip(1 - np.abs(np.sin(u * 0.5)) * 2.4, 0, 1)
    c2 = np.clip(1 - np.abs(np.sin(v * 0.5)) * 3.2, 0, 1) * 0.6
    cran = np.clip(1 - np.abs(np.sin(z * 9.0 + 3 * np.sin(a * 11))) * 5.0, 0, 1) * 0.45
    return np.maximum(np.maximum(c1, c2), cran)


def bois(x, P, R, cotes, ton, profondeur, k, mat=2, tuile=1.6, pas=0.14, base=None):
    """Tube d'écorce le long de P, recoupé tous les « pas » mètres et creusé de sillons plus sombres."""
    P, R = np.asarray(P, float), np.asarray(R, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    t = np.linspace(0, s[-1], max(int(s[-1] / pas), len(P) - 1) + 1)
    Q = np.column_stack([np.interp(t, s, P[:, i]) for i in range(3)])
    r = np.interp(t, s, R)
    a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    creux = sillons(a[None, :], t[:, None] + float(np.sum(Q[0])), k)
    bosse = 1 - creux * np.minimum(profondeur / r, 0.16)[:, None]
    if base is not None:
        bosse = bosse * np.array([base(q[2], a) for q in Q])
    ton = np.asarray(ton, float)
    C = ton[None, None, :] * (1.0 - 0.62 * creux[..., None])
    avant = x.n
    x.tube(Q, r, cotes, ton, mat, tuile, bosse)
    x.c[-1] = C.reshape(-1, 3)
    return avant


def mat_ecorce(MD, nom="nat_ecorce_chene"):
    """Écorce photographiée, couverte de mousse par plaques sur le dessus des branches, au nord et au pied."""
    m = MD.scanne(nom, MD.ASSETS / "montagne" / "textures" / "bark_brown_02", zoom=1.0, relief=2.6)
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    lien = b.inputs["Base Color"].links[0]
    couleur = lien.from_socket
    tc = t.nodes.new("ShaderNodeTexCoord")
    geo = t.nodes.new("ShaderNodeNewGeometry")

    def bruit(ech):
        n = t.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = ech, 6.0
        t.links.new(tc.outputs["Object"], n.inputs["Vector"])
        return n.outputs["Fac"]

    sep = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(geo.outputs["Normal"], sep.inputs[0])

    def calc(op, a, c=0.0):
        n = t.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, c)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                t.links.new(v, n.inputs[i])
        return n.outputs[0]

    expose = calc("ADD", calc("MULTIPLY", sep.outputs["Z"], 0.35), calc("MULTIPLY", sep.outputs["Y"], 0.12))
    masque = calc("ADD", calc("MULTIPLY", calc("SUBTRACT", bruit(1.3), 0.5), 5.0), calc("SUBTRACT", expose, 0.12))
    masque = calc("MULTIPLY", masque, calc("GREATER_THAN", bruit(14.0), 0.47))
    masque = calc("MINIMUM", calc("MAXIMUM", masque, 0.0), 0.92)
    teinte = MD._mel(t, bruit(30.0), (0.030, 0.052, 0.008), (0.095, 0.130, 0.020))
    t.links.new(MD._mel(t, masque, couleur, teinte), b.inputs["Base Color"])
    return m
