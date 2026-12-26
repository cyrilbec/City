"""Planches de contrôle : vues du modèle (EEVEE, peu d'échantillons) et suites d'images des animations (Workbench), sous deux angles."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import commun as C
import outils_blender as O

POLICE = {  # 3x5
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001",
    "5": "111100111001111", "6": "111100111101111", "7": "111001001001001", "8": "111101111101111", "9": "111101111001111",
    "a": "010101111101101", "b": "110101110101110", "c": "011100100100011", "d": "110101101101110", "e": "111100110100111",
    "f": "111100110100100", "g": "011100101101011", "h": "101101111101101", "i": "111010010010111", "j": "001001001101010",
    "k": "101101110101101", "l": "100100100100111", "m": "101111111101101", "n": "110101101101101", "o": "010101101101010",
    "p": "110101110100100", "q": "010101101111011", "r": "110101110101101", "s": "011100010001110", "t": "111010010010010",
    "u": "101101101101111", "v": "101101101101010", "w": "101101111111101", "x": "101101010101101", "y": "101101010010010",
    "z": "111001010100111", "_": "000000000000111", " ": "000000000000000", "-": "000000111000000", ".": "000000000000010",
}


def ecrit(img, x, y, texte, ech=3, coul=(1, 1, 1)):
    """x, y : coin haut gauche (image en lignes de haut en bas)."""
    for ch in texte.lower():
        g = POLICE.get(ch, POLICE[" "])
        for r in range(5):
            for c in range(3):
                if g[3 * r + c] == "1":
                    img[y + r * ech:y + (r + 1) * ech, x + c * ech:x + (c + 1) * ech] = coul
        x += 4 * ech


def enregistre(img, chemin):
    """img : (h, w, 3) lignes de haut en bas."""
    h, w = img.shape[:2]
    im = bpy.data.images.new("planche", w, h, alpha=False)
    plat = np.ones((h, w, 4), np.float32)
    plat[..., :3] = img[::-1]
    im.pixels.foreach_set(plat.ravel())
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    im.filepath_raw = str(chemin)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def lit(chemin):
    im = bpy.data.images.load(str(chemin), check_existing=False)
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3].copy()


class Studio:
    def __init__(self, taille_sujet, sol_z=0.):
        sc = bpy.context.scene
        self.sc, self.t = sc, taille_sujet
        w = bpy.data.worlds.new("w")
        sc.world, w.use_nodes = w, True
        fond = w.node_tree.nodes["Background"]
        fond.inputs[0].default_value = (.62, .72, .86, 1)
        fond.inputs[1].default_value = .65
        sol = bpy.data.meshes.new("sol")
        s = 40 * taille_sujet
        sol.from_pydata([(-s, -s, sol_z), (s, -s, sol_z), (s, s, sol_z), (-s, s, sol_z)], [], [(0, 1, 2, 3)])
        m = bpy.data.materials.new("sol")
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.17, .17, .12, 1)
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .95
        m.diffuse_color = (.3, .3, .24, 1)
        sol.materials.append(m)
        self.sol = O.lie(bpy.data.objects.new("sol", sol))
        self.eau = self._nappe()
        for nom, e, ang, col in (("soleil", 3.2, (math.radians(42), 0, math.radians(30)), (1., .93, .82)),
                                 ("remplissage", .8, (math.radians(65), 0, math.radians(-120)), (.8, .86, 1.))):
            L = bpy.data.lights.new(nom, "SUN")
            L.energy, L.color, L.angle = e, col, .1
            o = O.lie(bpy.data.objects.new(nom, L))
            o.rotation_euler = ang
        self.cam = O.lie(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
        sc.camera = self.cam
        self.cam.data.clip_start = .002
        self.cam.data.clip_end = 500
        sc.view_settings.view_transform = "Standard"
        self.tmp = C.SORTIE / "_tmp"
        self.tmp.mkdir(parents=True, exist_ok=True)

    def _nappe(self):
        """La surface de l'eau (z = 0) en grillage : on voit la bête à travers."""
        n, pas = 48, self.t * .16
        V = [((i - n / 2) * pas, (j - n / 2) * pas, 0) for j in range(n + 1) for i in range(n + 1)]
        F = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
        me = bpy.data.meshes.new("eau")
        me.from_pydata(V, [], F)
        uv = me.uv_layers.new(name="UVMap")
        m = bpy.data.materials.new("eau")
        m.use_nodes = True
        im = bpy.data.images.new("eau_c", 4, 4, alpha=False)
        im.pixels.foreach_set(np.tile(np.array((.10, .30, .42, 1), np.float32), 16))
        t = m.node_tree.nodes.new("ShaderNodeTexImage")
        t.image = im
        b = m.node_tree.nodes["Principled BSDF"]
        m.node_tree.links.new(t.outputs["Color"], b.inputs["Base Color"])
        me.materials.append(m)
        o = O.lie(bpy.data.objects.new("eau", me))
        w = o.modifiers.new("fil", "WIREFRAME")
        w.thickness = self.t * .006
        o.hide_render = True
        return o

    def decor(self, eau):
        """eau : None (sol), True (nappe), "sol_puis_eau" ou "eau_puis_sol" (les deux : la nappe seule)."""
        self.sol.hide_render = bool(eau)
        self.eau.hide_render = not eau

    def vise(self, direction, cible, dist, focale=85):
        d = C.unite(direction)
        self.cam.data.type = "PERSP"
        self.cam.data.lens = focale
        self.cam.location = np.asarray(cible) + d * dist
        self.cam.rotation_euler = (-Vector(d)).to_track_quat("-Z", "Y").to_euler()

    def rend(self, w, h, rapide=False):
        r = self.sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
        if rapide:
            r.engine = "BLENDER_WORKBENCH"
            sh = self.sc.display.shading
            sh.light, sh.color_type = "STUDIO", "TEXTURE"
            sh.show_shadows = False
            sh.show_cavity = True
            sh.show_specular_highlight = False                  # sans quoi tout paraît verni
            self.sc.view_settings.exposure = getattr(self, "expo", .9)
            self.sc.display.render_aa = "8"
        else:
            r.engine = "BLENDER_EEVEE"
            self.sc.view_settings.exposure = 0.
            self.sc.eevee.taa_render_samples = 24
        r.filepath = str(self.tmp / "vue.png")
        bpy.ops.render.render(write_still=True)
        return lit(r.filepath)


def modele(chemin, studio, vues, colonnes=3, titre=""):
    """vues : [(légende, direction, cible, distance)]."""
    w, h = 640, 480
    lignes = math.ceil(len(vues) / colonnes)
    img = np.zeros((h * lignes, w * colonnes, 3), np.float32)
    for k, (leg, d, cible, dist) in enumerate(vues):
        studio.vise(d, cible, dist)
        im = studio.rend(w, h)
        y, x = k // colonnes * h, k % colonnes * w
        img[y:y + h, x:x + w] = im
        ecrit(img, x + 8, y + 8, leg, 3, (0, 0, 0))
    if titre:
        ecrit(img, 8, img.shape[0] - 22, titre, 3, (0, 0, 0))
    enregistre(img, chemin)


def animations(chemin, studio, ao, anims, direction, cible, dist, n=8, suivre=None):
    """Une ligne par animation, n images réparties. suivre(pose) -> cible (la caméra suit la bête)."""
    w, h = 240, 190
    img = np.zeros((h * len(anims), w * n, 3), np.float32)
    for li, a in enumerate(anims):
        studio.decor(getattr(a, "eau", None))
        for k in range(n):
            f = round(a.images * k / (n if a.boucle else max(n - 1, 1)))
            O.joue(ao, a.nom, f)
            c = np.asarray(cible, float)
            if suivre:
                c = suivre(a.f(f / a.images), c)
            d_ = (direction[0], direction[1], 0.) if getattr(a, "eau", None) and abs(direction[0]) < .3 else direction
            studio.vise(d_, c, dist)
            im = studio.rend(w, h, rapide=True)
            img[li * h:(li + 1) * h, k * w:(k + 1) * w] = im
            ecrit(img, k * w + 4, li * h + h - 14, str(f), 2, (0, 0, 0))
        ecrit(img, 4, li * h + 4, a.nom, 2, (0, 0, 0))
        img[li * h:li * h + 1] = 0
    studio.decor(None)
    O.repos(ao)
    enregistre(img, chemin)
