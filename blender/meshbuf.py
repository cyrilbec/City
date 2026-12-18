"""Construction rapide de maillages : on accumule des faces, puis on crée l'objet en une fois."""
import math

import bpy
import numpy as np


def lin(hexcol):
    if not isinstance(hexcol, str):
        return tuple(hexcol)
    h = hexcol.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)


def shade(c, k):
    return tuple(max(0.0, min(1.0, x * k)) for x in lin(c))


class Frame:
    """Repère de façade : s le long du mur, d vers l'intérieur, z vers le haut."""

    def __init__(self, o=(0, 0, 0), u=(1, 0)):
        self.o = (o[0], o[1], o[2] if len(o) > 2 else 0.0)
        self.u = u
        self.v = (-u[1], u[0])

    def p(self, s, d, z):
        return (self.o[0] + self.u[0] * s + self.v[0] * d,
                self.o[1] + self.u[1] * s + self.v[1] * d, self.o[2] + z)

    def at(self, s, d=0, z=0, turn=0):
        a = self.angle + turn
        return Frame(self.p(s, d, z), (math.cos(a), math.sin(a)))

    @property
    def angle(self):
        return math.atan2(self.u[1], self.u[0])


ID = Frame()
NO_UV = {"leaf", "fern", "palmleaf", "banana", "blade", "iron", "gold", "water", "spray", "flame", "lampglass", "ironp", "display", "shopglass", "glossc", "alloy", "carpaint", "carglass", "rubber", "plumage", "bulb", "fairy", "neon", "crown", "canvas", "paintline", "headlight", "taillight", "sign", "cloth", "clothc", "leafc"}


def planar(pts):
    """Coordonnées de texture en mètres, projetées dans le plan de la face."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = pts[0], pts[len(pts) // 3 or 1], pts[2 * len(pts) // 3]
    ux, uy, uz, vx, vy, vz = bx - ax, by - ay, bz - az, cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    h = math.hypot(nx, ny)
    if h < abs(nz):
        return [(p[0], p[1]) for p in pts]
    tx, ty = -ny / (h or 1), nx / (h or 1)
    return [(p[0] * tx + p[1] * ty, p[2]) for p in pts]


class MeshBuf:
    def __init__(self):
        self.v, self.uv, self.col = [], [], []
        self.sizes, self.mat, self.smooth, self.mats = [], [], [], {}

    def face(self, pts, mat, col=(1, 1, 1), uv=None, smooth=False):
        self.v.extend(pts)
        self.uv.extend(uv if uv else [(0.0, 0.0)] * len(pts) if mat in NO_UV else planar(pts))
        self.col.extend([lin(col)] * len(pts))
        self.sizes.append(len(pts))
        self.mat.append(self.mats.setdefault(mat, len(self.mats)))
        self.smooth.append(smooth)

    def wall(self, F, s0, s1, z0, z1, mat, col, d=0.0):
        if s1 - s0 > 1e-3 and z1 - z0 > 1e-3:
            self.face([F.p(s0, d, z0), F.p(s1, d, z0), F.p(s1, d, z1), F.p(s0, d, z1)], mat, col,
                      [(s0, z0), (s1, z0), (s1, z1), (s0, z1)])

    def flat(self, F, s0, s1, d0, d1, z, mat, col=(1, 1, 1)):
        self.face([F.p(s0, d0, z), F.p(s1, d0, z), F.p(s1, d1, z), F.p(s0, d1, z)], mat, col,
                  [(s0, d0), (s1, d0), (s1, d1), (s0, d1)])

    def box(self, F, s0, s1, d0, d1, z0, z1, mat, col=(1, 1, 1)):
        P = F.p
        a, b, c, e = P(s0, d0, z0), P(s1, d0, z0), P(s1, d1, z0), P(s0, d1, z0)
        A, B, C, E = P(s0, d0, z1), P(s1, d0, z1), P(s1, d1, z1), P(s0, d1, z1)
        self.face([a, b, B, A], mat, col, [(s0, z0), (s1, z0), (s1, z1), (s0, z1)])
        self.face([b, c, C, B], mat, col, [(d0, z0), (d1, z0), (d1, z1), (d0, z1)])
        self.face([c, e, E, C], mat, col, [(s1, z0), (s0, z0), (s0, z1), (s1, z1)])
        self.face([e, a, A, E], mat, col, [(d1, z0), (d0, z0), (d0, z1), (d1, z1)])
        self.face([A, B, C, E], mat, col, [(s0, d0), (s1, d0), (s1, d1), (s0, d1)])
        self.face([e, c, b, a], mat, col, [(s0, d1), (s1, d1), (s1, d0), (s0, d0)])

    def frustum(self, F, s, d, r0, r1, z0, z1, n, mat, col=(1, 1, 1), smooth=False, cap=True, rot=None):
        rot = math.pi / n if rot is None else rot
        a = [rot + 2 * math.pi * k / n for k in range(n + 1)]
        lo = [F.p(s + r0 * math.cos(t), d + r0 * math.sin(t), z0) for t in a]
        hi = [F.p(s + r1 * math.cos(t), d + r1 * math.sin(t), z1) for t in a]
        sl = math.hypot(z1 - z0, r1 - r0)
        for k in range(n):
            w0, w1 = r0 * (a[k + 1] - a[k]) / 2, r1 * (a[k + 1] - a[k]) / 2
            if r1 < 1e-4:
                self.face([lo[k], lo[k + 1], hi[k]], mat, col, [(-w0, z0), (w0, z0), (0, z0 + sl)], smooth)
            else:
                self.face([lo[k], lo[k + 1], hi[k + 1], hi[k]], mat, col,
                          [(-w0, z0), (w0, z0), (w1, z0 + sl), (-w1, z0 + sl)], smooth)
        if cap and r1 > 1e-4:
            self.face(hi[:-1], mat, col, [(p[0], p[1]) for p in hi[:-1]])

    def tube(self, pts, r, mat, col=(1, 1, 1), n=4, r1=None, smooth=False):
        P = [np.array(p, float) for p in pts]
        rings = []
        for i, p in enumerate(P):
            t = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
            t /= np.linalg.norm(t) + 1e-9
            ref = np.array((0, 1, 0.)) if abs(t[1]) < .9 else np.array((1., 0, 0))
            a = np.cross(t, ref)
            a /= np.linalg.norm(a)
            b = np.cross(t, a)
            k = r if r1 is None else r + (r1 - r) * i / (len(P) - 1)
            rings.append([tuple(p + k * (math.cos(q) * a + math.sin(q) * b))
                          for q in (2 * math.pi * (j + .5) / n for j in range(n))])
        for i in range(len(rings) - 1):
            for j in range(n):
                m = (j + 1) % n
                self.face([rings[i][m], rings[i][j], rings[i + 1][j], rings[i + 1][m]], mat, col, smooth=smooth)

    def arch_wall(self, F, s0, s1, z0, z1, ops, mat, col, reveal=.35, d=0.0, seg=14):
        """Mur percé de baies en plein cintre. ops : (centre, largeur, bas, naissance de l'arc)."""
        x = s0
        for c, w, zb, zs in sorted(ops):
            a, b, r = c - w / 2, c + w / 2, w / 2
            self.wall(F, x, a, z0, z1, mat, col, d)
            self.wall(F, a, b, z0, zb, mat, col, d)
            arc = [(c - r * math.cos(math.pi * k / seg), zs + r * math.sin(math.pi * k / seg)) for k in range(seg + 1)]
            for (xa, za), (xb, zc) in zip(arc, arc[1:]):
                self.face([F.p(xa, d, za), F.p(xb, d, zc), F.p(xb, d, z1), F.p(xa, d, z1)], mat, col,
                          [(xa, za), (xb, zc), (xb, z1), (xa, z1)])
                self.face([F.p(xb, d, zc), F.p(xa, d, za), F.p(xa, d + reveal, za), F.p(xb, d + reveal, zc)], mat, col,
                          [(xb, 0), (xa, 0), (xa, reveal), (xb, reveal)])
            self.face([F.p(a, d, zb), F.p(a, d + reveal, zb), F.p(a, d + reveal, zs), F.p(a, d, zs)], mat, col,
                      [(0, zb), (reveal, zb), (reveal, zs), (0, zs)])
            self.face([F.p(b, d + reveal, zb), F.p(b, d, zb), F.p(b, d, zs), F.p(b, d + reveal, zs)], mat, col,
                      [(0, zb), (reveal, zb), (reveal, zs), (0, zs)])
            self.flat(F, a, b, d, d + reveal, zb, mat, col)
            x = b
        self.wall(F, x, s1, z0, z1, mat, col, d)

    def arch_fill(self, F, c, w, zb, zs, d, mat, col=(1, 1, 1), seg=14):
        r = w / 2
        H = zs + r - zb
        for k in range(seg):
            a, b = math.pi * k / seg, math.pi * (k + 1) / seg
            xa, za = c - r * math.cos(a), zs + r * math.sin(a)
            xb, zc = c - r * math.cos(b), zs + r * math.sin(b)
            pts = [F.p(xa, d, zb), F.p(xb, d, zb), F.p(xb, d, zc), F.p(xa, d, za)]
            if mat not in ("pane", "stained"):       # les vitrages veulent des coordonnées de 0 à 1
                self.face(pts, mat, col)
                continue
            self.face(pts, mat, col,
                      [((xa - c + r) / w, 0), ((xb - c + r) / w, 0), ((xb - c + r) / w, (zc - zb) / H),
                       ((xa - c + r) / w, (za - zb) / H)])

    def build(self, name, coll):
        me = bpy.data.meshes.new(name)
        nv = len(self.v)
        if nv:
            sz = np.array(self.sizes, np.int32)
            co, idx = np.array(self.v, np.float32), np.arange(nv, dtype=np.int32)
            round_ = np.repeat(np.array(self.smooth, bool), sz)
            if round_.any():                     # les surfaces courbes partagent leurs sommets : ombrage continu
                sel = np.nonzero(round_)[0]
                _, first, inv = np.unique(np.round(co[sel] * 5000).astype(np.int64), axis=0, return_index=True, return_inverse=True)
                idx[sel] = sel[first][inv.ravel()]
                keep, idx = np.unique(idx, return_inverse=True)
                co = co[keep]
            me.vertices.add(len(co))
            me.vertices.foreach_set("co", co.ravel())
            me.loops.add(nv)
            me.loops.foreach_set("vertex_index", idx.astype(np.int32))
            me.polygons.add(len(sz))
            me.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(sz)[:-1])).astype(np.int32))
            me.polygons.foreach_set("material_index", np.array(self.mat, np.int32))
            me.polygons.foreach_set("use_smooth", np.array(self.smooth, bool))
            me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(self.uv, np.float32).ravel())
            c = np.ones((nv, 4), np.float32)
            c[:, :3] = np.array(self.col, np.float32)
            me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", c.ravel())
            me.update(calc_edges=True)
        for m in self.mats:
            me.materials.append(bpy.data.materials[m])
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


# modules sans teinte propre : fusionnables sans changer leur aspect
FUSE = {"joist", "low_fence", "gate_post", "gate_leaf", "rail", "rail_plain", "frieze", "post", "column", "bracket", "console", "fence", "street_lantern", "chimney", "grass0", "grass1"}


class Instances:
    """Copies légères d'un module : un nuage de points + un nœud géométrique par module."""

    def __init__(self):
        self.pts = {}

    def add(self, module, pos, rot=0.0, scale=1.0, tint=(1, 1, 1), tint2=(1, 1, 1)):
        s = scale if isinstance(scale, tuple) else (scale,) * 3
        self.pts.setdefault(module, []).append((*pos, rot, *s, *lin(tint), *lin(tint2)))

    def build(self, modules, coll, light=None, fuse=()):
        for name, rows in self.pts.items():
            a = np.array(rows, np.float32)
            me = bpy.data.meshes.new("pts_" + name)
            me.vertices.add(len(a))
            me.vertices.foreach_set("co", a[:, :3].ravel())
            rot = np.zeros((len(a), 3), np.float32)
            rot[:, 2] = a[:, 3]
            for key, data in (("rot", rot), ("scl", a[:, 4:7]), ("tint", a[:, 7:10]), ("tint2", a[:, 10:13])):
                me.attributes.new(key, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", data.ravel())
            me.attributes.new("rnd", "FLOAT", "POINT").data.foreach_set("value", np.random.default_rng(len(a)).random(len(a), np.float32))
            ob = bpy.data.objects.new("inst_" + name, me)
            coll.objects.link(ob)
            g = bpy.data.node_groups.new("inst_" + name, "GeometryNodeTree")
            g.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
            g.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
            n, l = g.nodes, g.links
            gi, go, iop = n.new("NodeGroupInput"), n.new("NodeGroupOutput"), n.new("GeometryNodeInstanceOnPoints")
            oi = n.new("GeometryNodeObjectInfo")
            oi.inputs["Object"].default_value = modules[name]
            oi.inputs["As Instance"].default_value = True
            l.new(gi.outputs[0], iop.inputs["Points"])
            src = oi.outputs["Geometry"]
            if light and name in light:          # vue interactive : version allégée ; rendu : version fine
                o2, sw, iv = (n.new(t) for t in ("GeometryNodeObjectInfo", "GeometryNodeSwitch", "GeometryNodeIsViewport"))
                sw.input_type = "GEOMETRY"
                o2.inputs["Object"].default_value = light[name]
                o2.inputs["As Instance"].default_value = True
                l.new(iv.outputs[0], sw.inputs[0])
                l.new(src, sw.inputs[1])
                l.new(o2.outputs["Geometry"], sw.inputs[2])
                src = sw.outputs[0]
            l.new(src, iop.inputs["Instance"])
            for key, sock in (("rot", "Rotation"), ("scl", "Scale")):
                at = n.new("GeometryNodeInputNamedAttribute")
                at.data_type = "FLOAT_VECTOR"
                at.inputs["Name"].default_value = key
                l.new(at.outputs[0], iop.inputs[sock])
            end = iop.outputs[0]
            if name in FUSE or name in fuse:                     # vue interactive : un seul maillage au lieu de milliers de copies
                rz, sw, iv = (n.new(t) for t in ("GeometryNodeRealizeInstances", "GeometryNodeSwitch", "GeometryNodeIsViewport"))
                sw.input_type = "GEOMETRY"
                l.new(iv.outputs[0], sw.inputs[0])
                l.new(end, sw.inputs[1])
                cur = end
                for key in ("rot", "scl"):       # inutiles une fois les copies posées
                    rm = n.new("GeometryNodeRemoveAttribute")
                    rm.inputs["Name"].default_value = key
                    l.new(cur, rm.inputs[0])
                    cur = rm.outputs[0]
                l.new(cur, rz.inputs[0])
                l.new(rz.outputs[0], sw.inputs[2])
                end = sw.outputs[0]
            l.new(end, go.inputs[0])
            ob.modifiers.new("Instances", "NODES").node_group = g
