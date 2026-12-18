"""Enseignes, plaques de rue et panneaux : lettres en vrai relief, lisibles de près."""
import math
import os

import bpy

from meshbuf import ID, Frame, MeshBuf

FONTS = {"serif": ("georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf"), "sans": ("arialbd.ttf", "segoeuib.ttf", "DejaVuSans-Bold.ttf"),
         "script": ("BRUSHSCI.TTF", "Gabriola.ttf", "segoescb.ttf", "georgiaz.ttf"), "black": ("impact.ttf", "ariblk.ttf", "arialbd.ttf"),
         "roman": ("georgia.ttf", "times.ttf")}
DIRS = (os.path.expandvars(r"%WINDIR%\Fonts"), "/usr/share/fonts/truetype/dejavu", "/Library/Fonts", "/System/Library/Fonts/Supplemental")
_fonts, _text = {}, {}


def font(kind):
    if kind not in _fonts:
        path = next((os.path.join(d, f) for f in FONTS[kind] for d in DIRS if os.path.exists(os.path.join(d, f))), None)
        _fonts[kind] = bpy.data.fonts.load(path) if path else None
    return _fonts[kind]


def outline(txt, kind):
    """Polygones du texte, centrés, pour une hauteur de capitale de 1 ; renvoie (faces, largeur)."""
    if (txt, kind) not in _text:
        cu = bpy.data.curves.new("t", "FONT")
        cu.body, cu.resolution_u = txt, 3
        if font(kind):
            cu.font = font(kind)
        ob = bpy.data.objects.new("t", cu)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        co = [tuple(v.co)[:2] for v in me.vertices]
        cap = .7
        x0, x1 = (min(c[0] for c in co), max(c[0] for c in co)) if co else (0, 1)
        _text[txt, kind] = ([[((co[i][0] - (x0 + x1) / 2) / cap, co[i][1] / cap) for i in p.vertices] for p in me.polygons], (x1 - x0) / cap)
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)
        bpy.data.curves.remove(cu)
    return _text[txt, kind]


def write(b, F, txt, kind, s, z, h, d, col, mat="glossc", fit=None, flat=False):
    """Écrit un texte dans le plan (s, z) de F, base à la hauteur z ; fit : largeur maximale."""
    faces, w = outline(txt, kind)
    k = min(h, fit / w) if fit else h
    z += (h - k) / 2
    for f in faces:
        pts = [(s + x * k, z + y * k) for x, y in f]
        b.face([F.p(x, y, d) if flat else F.p(x, d, y) for x, y in pts], mat, col)
    return w * k


def outline_rect(b, F, w, h, z, d, t, col):
    for a, e, p, q in ((-w, w, z - h, z - h + t), (-w, w, z + h - t, z + h), (-w, -w + t, z - h + t, z + h - t), (w - t, w, z - h + t, z + h - t)):
        b.wall(F, a, e, p, q, "glossc", col, d)


def oval(b, F, w, h, z, d, col, mat="glossc", n=36):
    b.face([F.p(w * math.cos(2 * math.pi * k / n), d, z + h * math.sin(2 * math.pi * k / n)) for k in range(n)], mat, col)


# (nom, sous-titre, forme, fond, lettres, police). Commerces inventés.
SHOPS = [("Magnolia & Fils", "Antiquités", "oval", "#1f3b30", "#e9dcae", "serif"), ("Crescent Moon", "BOOKS", "rect", "#171c2b", "#e6c772", "serif"),
         ("Café Bayou", "coffee & pralines", "rect", "#6d1f1d", "#f2e6c8", "script"), ("Maison Delacroix", "ART GALLERY", "rect", "#efe8d6", "#2a2520", "roman"),
         ("The Brass Pelican", "JAZZ CLUB", "oval", "#15130f", "#d8a53a", "serif"), ("Madame Odile", "TAROT · TEA · CANDLES", "rect", "#3d1c52", "#e8c96a", "script"),
         ("Gumbo Corner", "EST. 1921", "rect", "#b8431f", "#fff3d6", "black"), ("Lafitte Masks", "& feathers", "oval", "#4c1c63", "#f0c94b", "script"),
         ("Royal Clockworks", "REPAIRS", "rect", "#2b2a27", "#cfc5aa", "serif"), ("Levee Oyster Bar", "RAW · FRIED · GRILLED", "rect", "#14455a", "#f4efdf", "black"),
         ("Le Petit Jardin", "fleuriste", "oval", "#e8e1cc", "#2f5a3c", "script"), ("Vieux Carré Hats", "CUSTOM FIT", "rect", "#20242a", "#e2d6b8", "serif"),
         ("Beignets", "HOT ALL DAY", "oval", "#f1e6c6", "#8a3518", "black"), ("Sazerac Street", "SPIRITS", "rect", "#35200f", "#e0b452", "serif"),
         ("Pontchartrain", "JEWELRY", "rect", "#0f2f2b", "#d9c58b", "roman"), ("Blue Heron Records", "VINYL", "rect", "#1d4f86", "#ffffff", "black"),
         ("Hôtel St. Claude", "", "oval", "#24211d", "#e8dcb8", "serif"), ("Praline Queen", "sweets", "oval", "#a8325a", "#fdebd0", "script")]


def shop_sign(k):
    """Enseigne en drapeau, suspendue à une potence ; lisible des deux côtés."""
    name, sub, form, bg, fg, kind = SHOPS[k]
    b = MeshBuf()
    b.tube([(0, 0, .5), (0, -1.28, .5)], .015, "iron", n=6)
    b.tube([(0, 0, .86), (0, -.4, .8), (0, -.9, .53)], .01, "iron")
    for y in (-.4, -1.05):
        b.tube([(0, y, .5), (0, y, .36)], .006, "iron")
    C = Frame((0, -.72, 0), (0, -1))
    W, H = .52, .34
    for F in (C, C.at(0, 0, 0, math.pi)):
        if form == "oval":
            oval(b, F, W, H, 0, -.02, fg)
            oval(b, F, W - .025, H - .025, 0, -.022, bg)
        else:
            b.wall(F, -W, W, -H, H, "glossc", bg, -.02)
            outline_rect(b, F, W - .025, H - .025, 0, -.024, .012, fg)
        fit = 1.5 * W if form == "oval" else 1.72 * W
        words = name.split(" ")
        if len(name) > 12 and len(words) > 1:
            cut = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
            write(b, F, " ".join(words[:cut]), kind, 0, .06, .145, -.026, fg, fit=fit * .9)
            write(b, F, " ".join(words[cut:]), kind, 0, -.12, .145, -.026, fg, fit=fit)
        else:
            write(b, F, name, kind, 0, -.06, .18, -.026, fg, fit=fit)
        if sub:
            write(b, F, sub, "sans", 0, -.23, .05, -.026, fg, fit=fit * .75)
    if form == "oval":
        n = 36
        rim = lambda t, s: C.p(W * math.cos(t), s, H * math.sin(t))
        for j in range(n):
            a, e = 2 * math.pi * j / n, 2 * math.pi * (j + 1) / n
            b.face([rim(a, -.02), rim(e, -.02), rim(e, .02), rim(a, .02)], "glossc", fg)
    else:
        b.box(C, -W, W, -.0195, .0195, -H, H, "glossc", bg)
    return b


def shop_board(k):
    """Bandeau peint au-dessus d'une vitrine, 2,4 m de large."""
    name, _, _, bg, fg, kind = SHOPS[k]
    b = MeshBuf()
    b.box(ID, -1.2, 1.2, -.06, 0, -.2, .2, "glossc", bg)
    outline_rect(b, ID, 1.17, .17, 0, -.063, .012, fg)
    write(b, ID, name, kind, 0, -.085, .17, -.066, fg, fit=2.1)
    return b


def short(street):
    for e in (" Street", " Avenue", " St", " Ave", " Blvd"):
        if street.endswith(e):
            return street[:-len(e)]
    return street


def street_plate(street, colour="#111110"):
    """Plaque noire à lettres blanches, des deux côtés, fixée au fût d'un lampadaire (x vers l'extérieur)."""
    b, t = MeshBuf(), short(street)
    fr = t if t.startswith("St.") else "Rue " + t
    _, w = outline(t, "serif")
    W = max(.3, w * .15 / 2 + .06)
    G = ID.at(W + .05, 0, 0)
    for z, h, txt, size in ((0, .13, t, .15), (.185, .05, fr, .05)):
        wz = W if h > .1 else W * .8
        b.box(G, -wz, wz, -.008, .008, z - h, z + h, "glossc", colour)
        for F in (G, G.at(0, 0, 0, math.pi)):
            outline_rect(b, F, wz - .008, h - .008, z, -.01, .01, "#f3f1ea")
            write(b, F, txt, "serif", 0, z - size / 2, size, -.012, "#f3f1ea", fit=2 * wz - .07)
    b.box(ID, -.07, .07, -.07, .07, -.1, -.06, "iron")
    b.box(ID, -.07, .07, -.07, .07, .08, .12, "iron")
    return b


def street_tiles(street):
    """Nom de rue en carreaux de faïence bleus et blancs scellés dans le trottoir."""
    b, t = MeshBuf(), short(street).upper().replace(".", "").replace("SAINT", "ST")
    s, n = .19, len(t)
    x0 = -s * n / 2
    b.box(ID, x0 - .04, -x0 + .04, -s / 2 - .04, s / 2 + .04, -.02, .003, "glossc", "#1f3f8a")
    for i, c in enumerate(t):
        x = x0 + s * (i + .5)
        b.box(ID, x - s / 2 + .004, x + s / 2 - .004, -s / 2 + .004, s / 2 - .004, -.02, .006, "glossc", "#e9ecee")
        if c != " ":
            write(b, ID, c, "serif", x, -.06, .12, .0075, "#1d3d8f", flat=True)
    return b


def stop_sign():
    b = MeshBuf()
    b.box(ID, -.025, .025, -.02, .02, 0, 2.95, "alloy")
    pt = lambda r, k: (r * math.cos(math.pi / 8 + math.pi / 4 * k), r * math.sin(math.pi / 8 + math.pi / 4 * k))
    for r, d, c in ((.4, -.03, "#f2f0ec"), (.375, -.032, "#b3141c")):
        b.face([(pt(r, k)[0], d, 2.55 + pt(r, k)[1]) for k in range(8)], "glossc", c)
    b.face([(-pt(.4, k)[0], -.024, 2.55 + pt(.4, k)[1]) for k in range(8)], "alloy")
    write(b, ID, "STOP", "sans", 0, 2.43, .24, -.034, "#f2f0ec", fit=.62)
    return b


def oneway_sign():
    b = MeshBuf()
    b.box(ID, -.46, .46, -.012, 0, -.15, .15, "glossc", "#151514")
    b.box(ID, -.46, .46, 0, .003, -.15, .15, "alloy")
    outline_rect(b, ID, .445, .135, 0, -.014, .012, "#f2f0ec")
    b.face([(-.41, -.015, -.06), (.2, -.015, -.06), (.2, -.015, .06), (-.41, -.015, .06)], "glossc", "#f2f0ec")
    b.face([(.2, -.015, -.12), (.41, -.015, 0), (.2, -.015, .12)], "glossc", "#f2f0ec")
    write(b, ID, "ONE WAY", "sans", -.1, -.035, .07, -.017, "#151514", fit=.52)
    return b


def stop_post():
    """Poteau nu pour petit panneau."""
    b = MeshBuf()
    b.box(ID, -.022, .022, -.018, .018, 0, 2.42, "alloy")
    return b


def parking_sign():
    b = MeshBuf()
    b.box(ID, -.15, .15, -.01, 0, -.23, .23, "glossc", "#f4f2ec")
    b.box(ID, -.15, .15, 0, .003, -.23, .23, "alloy")
    outline_rect(b, ID, .14, .22, 0, -.012, .008, "#b3141c")
    write(b, ID, "P", "sans", 0, .05, .12, -.013, "#1a1a1a")
    n = 24
    for k in range(n):
        a, e = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        b.face([(r * math.cos(t), -.014, .11 + r * math.sin(t)) for r, t in ((.075, a), (.092, a), (.092, e), (.075, e))], "glossc", "#b3141c")
    b.face([(-.06, -.0145, .16), (-.05, -.0145, .17), (.06, -.0145, .06), (.05, -.0145, .05)], "glossc", "#b3141c")
    for z, t in ((-.04, "NO PARKING"), (-.095, "8 AM - 6 PM"), (-.15, "TOW AWAY ZONE")):
        write(b, ID, t, "sans", 0, z, .032, -.013, "#b3141c", fit=.25)
    return b


def modules_for(names, streets):
    """Construit seulement les panneaux utilisés."""
    out = {}
    for n in names:
        k, _, v = n.partition(":")
        if k in ("enseigne", "bandeau"):
            out[n] = (shop_sign if k == "enseigne" else shop_board)(int(v))
        elif k in ("plaque", "carreaux"):
            out[n] = (street_plate if k == "plaque" else street_tiles)(v)
        elif n in ("stop_sign", "stop_post", "oneway_sign", "parking_sign"):
            out[n] = globals()[n]()
    return out
