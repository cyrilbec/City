"""Géométrie 2D : polygones convexes dont chaque arête porte une étiquette.

Toute la ville est obtenue en découpant des polygones convexes par des droites.
Un découpage ne peut ni créer de trou ni de chevauchement : la cohérence du plan
est donc garantie par construction.

Un polygone est (pts, labels), sens trigonométrique ; labels[i] décrit l'arête
pts[i] -> pts[i+1] (nom de rue, ou None pour une limite mitoyenne).
"""
import math

EPS = 1e-6


class Poly:
    __slots__ = ("pts", "labels")

    def __init__(self, pts, labels=None):
        self.pts = [tuple(p) for p in pts]
        self.labels = list(labels) if labels else [None] * len(self.pts)
        if len(self.pts) > 2 and signed_area(self.pts) < 0:
            n = len(self.pts)
            self.pts = self.pts[::-1]
            self.labels = [self.labels[(n - 2 - i) % n] for i in range(n)]

    def __len__(self):
        return len(self.pts)

    def edges(self):
        n = len(self.pts)
        for i in range(n):
            yield i, self.pts[i], self.pts[(i + 1) % n], self.labels[i]

    @property
    def area(self):
        return abs(signed_area(self.pts)) if len(self.pts) > 2 else 0.0

    @property
    def centroid(self):
        a = signed_area(self.pts)
        if abs(a) < EPS:
            n = max(1, len(self.pts))
            return (sum(p[0] for p in self.pts) / n, sum(p[1] for p in self.pts) / n)
        cx = cy = 0.0
        for i in range(len(self.pts)):
            x0, y0 = self.pts[i]
            x1, y1 = self.pts[(i + 1) % len(self.pts)]
            c = x0 * y1 - x1 * y0
            cx += (x0 + x1) * c
            cy += (y0 + y1) * c
        return (cx / (6 * a), cy / (6 * a))

    def clip(self, nx, ny, c, label=None):
        """Garde la partie n·p <= c ; la nouvelle arête reçoit `label`."""
        out, lab = [], []
        n = len(self.pts)
        for i in range(n):
            p, q = self.pts[i], self.pts[(i + 1) % n]
            dp = nx * p[0] + ny * p[1] - c
            dq = nx * q[0] + ny * q[1] - c
            if dp <= EPS:
                out.append(p)
                if dq > EPS:
                    if dp < -EPS:
                        lab.append(self.labels[i])
                        t = dp / (dp - dq)
                        out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                    lab.append(label)
                else:
                    lab.append(self.labels[i])
            elif dq < -EPS:
                t = dp / (dp - dq)
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
                lab.append(self.labels[i])
        return _clean(out, lab)

    def split(self, nx, ny, c, label=None):
        return self.clip(nx, ny, c, label), self.clip(-nx, -ny, -c, label)

    def inset(self, dist):
        """Décale chaque arête vers l'intérieur. `dist` : nombre ou fonction(label)."""
        res = Poly(self.pts, self.labels)
        for _, a, b, lab in list(self.edges()):
            d = dist(lab) if callable(dist) else dist
            ux, uy, ln = unit(a, b)
            if ln < EPS:
                continue
            nx, ny = uy, -ux  # normale sortante
            res = res.clip(nx, ny, nx * a[0] + ny * a[1] - d, lab)
            if len(res) < 3:
                return Poly([])
        return res

    def extent(self, ux, uy):
        v = [p[0] * ux + p[1] * uy for p in self.pts]
        return min(v), max(v)

    def longest_axis(self):
        """Direction de l'arête qui donne la boîte englobante la plus petite."""
        best = None
        for _, a, b, _l in self.edges():
            ux, uy, ln = unit(a, b)
            if ln < EPS:
                continue
            e0, e1 = self.extent(ux, uy)
            f0, f1 = self.extent(-uy, ux)
            w, h = e1 - e0, f1 - f0
            if best is None or w * h < best[0]:
                best = (w * h, (ux, uy, w, h) if w >= h else (-uy, ux, h, w))
        return best[1]


def _clean(pts, labs):
    out, lab = [], []
    n = len(pts)
    for i in range(n):
        q = pts[(i + 1) % n]
        if math.hypot(pts[i][0] - q[0], pts[i][1] - q[1]) > 1e-4:
            out.append(pts[i])
            lab.append(labs[i])
    p = Poly([])
    if len(out) >= 3:
        p.pts, p.labels = out, lab
    return p


def signed_area(pts):
    return 0.5 * sum(
        pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
        for i in range(len(pts))
    )


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    ln = math.hypot(dx, dy)
    return (dx / ln, dy / ln, ln) if ln > EPS else (0.0, 0.0, 0.0)


def overlap_depth(p, q):
    """Profondeur de pénétration de deux convexes (<= 0 : disjoints)."""
    best = float("inf")
    for poly in (p, q):
        n = len(poly)
        for i in range(n):
            ux, uy, ln = unit(poly[i], poly[(i + 1) % n])
            if ln < EPS:
                continue
            nx, ny = uy, -ux
            a = [nx * x + ny * y for x, y in p]
            b = [nx * x + ny * y for x, y in q]
            best = min(best, min(max(a), max(b)) - max(min(a), min(b)))
            if best <= 0:
                return best
    return best


def contains(outer, pts, tol=0.02):
    n = len(outer)
    for i in range(n):
        ux, uy, ln = unit(outer[i], outer[(i + 1) % n])
        if ln < EPS:
            continue
        c = uy * outer[i][0] - ux * outer[i][1]
        if any(uy * x - ux * y > c + tol for x, y in pts):
            return False
    return True


def rect(x0, y0, x1, y1, labels=None):
    return Poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], labels)
