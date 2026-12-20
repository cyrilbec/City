"""Materiaux de l'interieur du Napoleon : tous calcules (noeuds procedurals), aucune photo n'est utilisee comme texture.

Les seules images sont celles de textures_salles.py (cadres, griffonnages), generees en memoire.
Coordonnees : 'Objet' (les objets de la scene sont a l'origine : equivaut au repere du monde), donc aucune UV n'est
necessaire sauf pour les images des cadres et des griffonnages.
"""
import math

import bpy

import textures_salles as T

CACHE = {}
PREFIXE = ""                  # v3 : dans la ville, les noms de materiaux (M_acajou...) sont deja pris par la cathedrale ; blender/napoleon_int.py pose "NAP_"


# ---------------------------------------------------------------- aides aux noeuds
class NT:
    def __init__(self, nom):
        self.mat = bpy.data.materials.new(PREFIXE + nom)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.n = self.nt.nodes
        self.l = self.nt.links
        self._tc = None

    def noeud(self, typ, **props):
        nd = self.n.new(typ)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def lien(self, a, b):
        self.l.new(a, b)

    def coord(self):
        if self._tc is None:
            self._tc = self.noeud("ShaderNodeTexCoord")
        return self._tc.outputs["Object"]

    def mapping(self, vec=None, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0)):
        mp = self.noeud("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        mp.inputs["Location"].default_value = loc
        mp.inputs["Rotation"].default_value = rot
        self.lien(vec or self.coord(), mp.inputs["Vector"])
        return mp.outputs["Vector"]

    def bruit(self, vec=None, echelle=5.0, detail=4.0, rugosite=0.5, dist=0.0):
        nz = self.noeud("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = echelle
        nz.inputs["Detail"].default_value = detail
        nz.inputs["Roughness"].default_value = rugosite
        nz.inputs["Distortion"].default_value = dist
        self.lien(vec or self.coord(), nz.inputs["Vector"])
        return nz.outputs["Fac"]

    def rampe(self, fac, arrets, interp="LINEAR"):
        r = self.noeud("ShaderNodeValToRGB")
        r.color_ramp.interpolation = interp
        el = r.color_ramp.elements
        while len(el) < len(arrets):
            el.new(0.5)
        for e, (pos, col) in zip(el, arrets):
            e.position = pos
            e.color = (*col, 1.0) if len(col) == 3 else col
        self.lien(fac, r.inputs["Fac"])
        return r.outputs["Color"]

    def carte(self, val, a, b, c, d, clamp=True):
        mr = self.noeud("ShaderNodeMapRange")
        mr.clamp = clamp
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b
        mr.inputs["To Min"].default_value = c
        mr.inputs["To Max"].default_value = d
        self.lien(val, mr.inputs["Value"])
        return mr.outputs["Result"]

    def math(self, op, a, b=None, clamp=False):
        m = self.noeud("ShaderNodeMath", operation=op, use_clamp=clamp)
        for i, x in enumerate((a, b)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                m.inputs[i].default_value = x
            else:
                self.lien(x, m.inputs[i])
        return m.outputs[0]

    def mix(self, fac, a, b, mode="MIX"):
        m = self.noeud("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        if isinstance(fac, (int, float)):
            m.inputs[0].default_value = fac
        else:
            self.lien(fac, m.inputs[0])
        for idx, x in ((6, a), (7, b)):
            if isinstance(x, (tuple, list)):
                m.inputs[idx].default_value = (*x, 1.0) if len(x) == 3 else x
            else:
                self.lien(x, m.inputs[idx])
        return m.outputs[2]

    def sep(self, vec):
        s = self.noeud("ShaderNodeSeparateXYZ")
        self.lien(vec, s.inputs["Vector"])
        return s.outputs["X"], s.outputs["Y"], s.outputs["Z"]

    def comb(self, x, y, z):
        c = self.noeud("ShaderNodeCombineXYZ")
        for k, v in zip("XYZ", (x, y, z)):
            if isinstance(v, (int, float)):
                c.inputs[k].default_value = v
            else:
                self.lien(v, c.inputs[k])
        return c.outputs["Vector"]

    def principled(self, couleur, rug=0.6, metal=0.0, **kw):
        b = self.noeud("ShaderNodeBsdfPrincipled")
        self._regler(b, "Roughness", rug)
        self._regler(b, "Metallic", metal)
        self._regler(b, "Base Color", couleur)
        for nom, v in kw.items():
            self._regler(b, nom.replace("_", " "), v)
        return b

    def _regler(self, b, nom, v):
        if nom not in b.inputs:
            alias = {"Coat Weight": "Clearcoat", "Transmission Weight": "Transmission"}
            nom = alias.get(nom, nom)
            if nom not in b.inputs:
                return
        s = b.inputs[nom]
        if isinstance(v, (tuple, list)):
            s.default_value = (*v, 1.0) if len(v) == 3 and s.type == "RGBA" else v
        elif isinstance(v, (int, float)):
            s.default_value = v
        else:
            self.lien(v, s)

    def sortie(self, shader, deplacement=None):
        out = self.noeud("ShaderNodeOutputMaterial")
        self.lien(shader, out.inputs["Surface"])
        if deplacement is not None:
            self.lien(deplacement, out.inputs["Displacement"])
        return self.mat

    def bosse(self, hauteur, force=0.5, dist=0.02):
        b = self.noeud("ShaderNodeBump")
        b.inputs["Strength"].default_value = force
        b.inputs["Distance"].default_value = dist
        self.lien(hauteur, b.inputs["Height"])
        return b.outputs["Normal"]


def mat(nom):
    if nom not in CACHE:
        CACHE[nom] = FABRIQUES[nom]()
    return CACHE[nom]


# ------------------------------------------------------------------- materiaux
def enduit():
    """Enduit creme clair qui s'ecaille en petites plaques irregulieres (fond brun-orange dessous), brique par endroits,
    sommet des murs en marches irregulieres (le haut des murs est plus sombre et brun)."""
    m = NT("M_enduit")
    lg = m.bruit(echelle=1.3, detail=7, rugosite=0.6)
    mid = m.bruit(echelle=4.5, detail=6, rugosite=0.6)
    fin = m.bruit(echelle=14.0, detail=8, rugosite=0.65)
    mic = m.bruit(echelle=55.0, detail=3, rugosite=0.5)
    lg2 = m.bruit(m.mapping(scale=(1, 1, 1), loc=(17.0, 3.0, 5.0)), echelle=0.9, detail=5, rugosite=0.5)
    # eclats : bruit moyen + fin, seuil haut (peu de surface decouverte), plus quelques points tres fins
    forme = m.math("ADD", m.math("ADD", m.math("MULTIPLY", lg, 0.5), m.math("MULTIPLY", mid, 0.35)), m.math("MULTIPLY", fin, 0.25))
    plaques = m.carte(forme, 0.545, 0.565, 0.0, 1.0)
    points = m.carte(mic, 0.62, 0.66, 0.0, 0.85)
    ecaille = m.math("MAXIMUM", plaques, points)
    brique = m.math("MULTIPLY", plaques, m.carte(lg2, 0.55, 0.60, 0.0, 1.0), True)
    var = m.bruit(echelle=18.0, detail=3)
    creme = m.mix(var, (0.36, 0.32, 0.25), (0.58, 0.53, 0.43))
    fond = m.mix(m.bruit(echelle=11.0, detail=5), (0.10, 0.07, 0.05), (0.30, 0.23, 0.16))
    nx = m.sep(m.noeud("ShaderNodeNewGeometry").outputs["Normal"])[0]
    bx = m.math("GREATER_THAN", m.math("ABSOLUTE", nx), 0.5)
    x, y, z = m.sep(m.coord())
    mv = m.noeud("ShaderNodeMix", data_type="VECTOR")
    m.lien(bx, mv.inputs[0])
    m.lien(m.comb(x, z, 0), mv.inputs[4])
    m.lien(m.comb(y, z, 0), mv.inputs[5])
    br = m.noeud("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = 6.5
    br.inputs["Mortar Size"].default_value = 0.025
    br.inputs["Brick Width"].default_value = 0.5
    br.inputs["Row Height"].default_value = 0.2
    br.inputs["Color1"].default_value = (0.30, 0.10, 0.065, 1)
    br.inputs["Color2"].default_value = (0.42, 0.17, 0.10, 1)
    br.inputs["Mortar"].default_value = (0.45, 0.42, 0.36, 1)
    m.lien(mv.outputs[1], br.inputs["Vector"])
    col = m.mix(ecaille, creme, fond)
    col = m.mix(brique, col, br.outputs["Color"])
    # salissures : taches larges et assombrissement vers le haut
    tache = m.carte(m.bruit(echelle=0.9, detail=3), 0.35, 0.65, 0.0, 0.5)
    haut = m.carte(z, 3.0, 4.4, 0.0, 0.5)
    col = m.mix(m.math("MAXIMUM", tache, haut), col, m.mix(0.7, col, (0.34, 0.27, 0.19), "MULTIPLY"))
    # marches irregulieres du sommet : seuil en z qui change tous les 0,45 m le long du mur
    marche = m.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    m.lien(m.math("FLOOR", m.math("DIVIDE", m.math("ADD", x, y), 0.45)), marche.inputs["W"])
    seuil = m.math("ADD", 3.65, m.math("MULTIPLY", marche.outputs["Value"], 0.55))
    seuil = m.math("ADD", seuil, m.math("MULTIPLY", m.math("SUBTRACT", fin, 0.5), 0.35))
    haut_sombre = m.carte(m.math("SUBTRACT", z, seuil), -0.01, 0.01, 0.0, 1.0)
    col = m.mix(haut_sombre, col, (0.07, 0.045, 0.03))
    relief = m.math("ADD", m.math("MULTIPLY", ecaille, -1.0), m.math("MULTIPLY", fin, 0.25))
    nor = m.bosse(relief, 1.0, 0.01)
    b = m.principled(col, 0.93, Normal=nor, Specular_IOR_Level=0.2)
    return m.sortie(b.outputs["BSDF"])


def _bois(nom, couleur, couleur2, echelle_veine, rug, vernis=0.0, bump=0.15):
    m = NT(nom)
    vec = m.mapping(scale=echelle_veine)
    v1 = m.bruit(vec, echelle=1.0, detail=5, rugosite=0.55)
    v2 = m.bruit(m.mapping(scale=(1, 1, 1)), echelle=7.0, detail=3)
    col = m.mix(m.math("ADD", m.math("MULTIPLY", v1, 0.8), m.math("MULTIPLY", v2, 0.2)), couleur, couleur2)
    nor = m.bosse(v1, bump, 0.004)
    b = m.principled(col, rug, Normal=nor, Coat_Weight=vernis, Coat_Roughness=0.06)
    return m.sortie(b.outputs["BSDF"])


def acajou():
    return _bois("M_acajou", (0.060, 0.012, 0.008), (0.20, 0.042, 0.026), (14, 14, 2.2), 0.30, 1.0)


def acajou_sombre():
    return _bois("M_comptoir_sombre", (0.045, 0.012, 0.006), (0.14, 0.04, 0.016), (10, 10, 2.5), 0.28, 0.8)


def bois_sombre():
    return _bois("M_bois_sombre", (0.035, 0.019, 0.012), (0.10, 0.052, 0.027), (3, 24, 24), 0.62, 0.0, 0.3)


def bois_cintre():
    return _bois("M_bois_cintre", (0.07, 0.030, 0.012), (0.20, 0.085, 0.032), (10, 10, 3), 0.42, 0.45)


def bois_table():
    return _bois("M_bois_table", (0.06, 0.026, 0.011), (0.16, 0.07, 0.03), (6, 6, 1.5), 0.45, 0.5)


def cadre_bois():
    """Couleur de l'objet (rgb) et metal = alpha de la couleur d'objet : bois sombre ou dore."""
    m = NT("M_cadre")
    oi = m.noeud("ShaderNodeObjectInfo")
    veine = m.bruit(m.mapping(scale=(30, 30, 3)), echelle=1.0, detail=3)
    col = m.mix(0.35, oi.outputs["Color"], m.mix(veine, (0.5, 0.5, 0.5), (1.0, 1.0, 1.0)), "MULTIPLY")
    b = m.principled(col, 0.38, Metallic=oi.outputs["Alpha"], Coat_Weight=0.3)
    return m.sortie(b.outputs["BSDF"])


def planches():
    """Plafond : planches de 0,20 m dans le sens Y, brun roux, taches de peinture ancienne."""
    m = NT("M_planches")
    x, y, z = m.sep(m.coord())
    wr = m.noeud("ShaderNodeMath", operation="WRAP")
    m.lien(m.math("MULTIPLY", x, 5.0), wr.inputs[0])
    wr.inputs[1].default_value = 0.0
    wr.inputs[2].default_value = 1.0
    f = wr.outputs[0]
    d = m.math("MINIMUM", f, m.math("SUBTRACT", 1.0, f))
    joint = m.carte(d, 0.0, 0.05, 1.0, 0.0)
    num = m.math("FLOOR", m.math("MULTIPLY", x, 5.0))
    alea = m.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    m.lien(num, alea.inputs["W"])
    ton = alea.outputs["Value"]
    veine = m.bruit(m.mapping(scale=(18, 0.7, 4)), echelle=1.0, detail=6, rugosite=0.6)
    col = m.mix(veine, (0.07, 0.03, 0.013), (0.20, 0.095, 0.04))
    col = m.mix(m.carte(ton, 0.0, 1.0, 0.0, 0.45), col, (0.06, 0.03, 0.012), "MULTIPLY")
    peinture = m.carte(m.bruit(m.mapping(scale=(1, 0.7, 1)), echelle=1.8, detail=6), 0.57, 0.64, 0.0, 0.3)
    col = m.mix(peinture, col, (0.22, 0.17, 0.11))
    col = m.mix(joint, col, (0.02, 0.01, 0.006))
    nor = m.bosse(m.math("SUBTRACT", veine, m.math("MULTIPLY", joint, 0.8)), 0.4, 0.004)
    b = m.principled(col, 0.62, Normal=nor)
    return m.sortie(b.outputs["BSDF"])


def solive():
    """Solives de teinte irreguliere : certaines noircies, d'autres plus claires ou blanchies par endroits (une valeur par solive)."""
    m = NT("M_solive")
    vec = m.mapping(scale=(1.5, 22, 22))
    v1 = m.bruit(vec, echelle=1.0, detail=5, rugosite=0.55)
    _x, y, z = m.sep(m.coord())
    alea = m.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="1D")
    m.lien(m.math("FLOOR", m.math("DIVIDE", y, 0.3)), alea.inputs["W"])
    ton = alea.outputs["Value"]
    col = m.mix(m.math("ADD", m.math("MULTIPLY", v1, 0.7), m.math("MULTIPLY", ton, 0.4)), (0.010, 0.006, 0.004), (0.085, 0.042, 0.024))
    usure = m.carte(m.bruit(m.mapping(scale=(0.6, 3, 3)), echelle=1.5, detail=5), 0.62, 0.68, 0.0, 0.3)
    col = m.mix(usure, col, (0.22, 0.17, 0.11))
    nor = m.bosse(v1, 0.35, 0.004)
    b = m.principled(col, 0.7, Normal=nor)
    return m.sortie(b.outputs["BSDF"])


def carreaux():
    """Carreaux de marbre/gres (13 cm) pose diagonale irreguliere : tons melanges beige rose / brun fonce, veines, fissures,
    joints ondules sombres, saleté plus forte aux pieds des murs et sous les tables, usure polie en passage."""
    m = NT("M_carreaux")
    vec0 = m.mapping(scale=(1, 1, 1))
    # coordonnees gauchies par un bruit de grande echelle : les rangees ne sont jamais parfaitement droites
    gauche = m.bruit(m.mapping(scale=(1, 1, 1), loc=(3, 7, 0)), echelle=0.9, detail=2)
    gauche2 = m.bruit(m.mapping(scale=(1, 1, 1), loc=(11, 2, 0)), echelle=0.9, detail=2)
    xg0, yg0, _zg = m.sep(vec0)
    xw = m.math("ADD", xg0, m.math("MULTIPLY", m.math("SUBTRACT", gauche, 0.5), 0.10))
    yw = m.math("ADD", yg0, m.math("MULTIPLY", m.math("SUBTRACT", gauche2, 0.5), 0.10))
    cang, sang = math.cos(math.pi / 4 + 0.05), math.sin(math.pi / 4 + 0.05)
    x = m.math("ADD", m.math("MULTIPLY", xw, cang), m.math("MULTIPLY", yw, sang))
    y = m.math("SUBTRACT", m.math("MULTIPLY", yw, cang), m.math("MULTIPLY", xw, sang))
    taille = 0.13
    cx = m.math("FLOOR", m.math("DIVIDE", x, taille))
    cy = m.math("FLOOR", m.math("DIVIDE", y, taille))
    alea = m.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    m.lien(m.comb(cx, cy, 0), alea.inputs["Vector"])
    ton = alea.outputs["Value"]
    alea2 = m.noeud("ShaderNodeTexWhiteNoise", noise_dimensions="2D")
    m.lien(m.comb(cx, cy, 5.0), alea2.inputs["Vector"])
    fin = alea2.outputs["Value"]
    col = m.rampe(ton, [(0.0, (0.060, 0.038, 0.026)), (0.15, (0.115, 0.075, 0.052)), (0.38, (0.20, 0.145, 0.10)),
                        (0.60, (0.26, 0.20, 0.15)), (0.80, (0.32, 0.25, 0.19))], "CONSTANT")
    # variation douce a l'interieur de chaque carreau (veines de marbre), decalee d'un carreau a l'autre
    ven = m.carte(m.bruit(m.comb(m.math("MULTIPLY", x, 7.0), m.math("MULTIPLY", y, 7.0), m.math("MULTIPLY", cx, 3.1)), echelle=2.0, detail=5), 0.40, 0.60, 0.0, 1.0)
    col = m.mix(m.math("MULTIPLY", ven, m.math("MULTIPLY", fin, 0.9)), col, (0.26, 0.19, 0.14), "MULTIPLY")
    fx = m.noeud("ShaderNodeMath", operation="WRAP")
    m.lien(m.math("DIVIDE", x, taille), fx.inputs[0])
    fx.inputs[1].default_value, fx.inputs[2].default_value = 0.0, 1.0
    fy = m.noeud("ShaderNodeMath", operation="WRAP")
    m.lien(m.math("DIVIDE", y, taille), fy.inputs[0])
    fy.inputs[1].default_value, fy.inputs[2].default_value = 0.0, 1.0
    dx = m.math("MINIMUM", fx.outputs[0], m.math("SUBTRACT", 1.0, fx.outputs[0]))
    dy = m.math("MINIMUM", fy.outputs[0], m.math("SUBTRACT", 1.0, fy.outputs[0]))
    joint = m.carte(m.math("MINIMUM", dx, dy), 0.025, 0.10, 1.0, 0.0)
    sale = m.carte(m.bruit(m.mapping(scale=(1, 1, 1)), echelle=2.5, detail=6), 0.30, 0.7, 0.0, 0.7)
    col = m.mix(sale, col, (0.07, 0.05, 0.035), "MULTIPLY")
    # fissures fines : lignes ou un bruit passe par 0,5
    fis = m.noeud("ShaderNodeMath", operation="ABSOLUTE")
    m.lien(m.math("SUBTRACT", m.bruit(m.mapping(scale=(1, 1, 1), loc=(5, 1, 0)), echelle=14.0, detail=2), 0.5), fis.inputs[0])
    fiss = m.carte(fis.outputs[0], 0.004, 0.02, 1.0, 0.0)
    col = m.mix(m.math("MULTIPLY", fiss, 0.55), col, (0.03, 0.022, 0.016))
    passage = m.carte(m.bruit(m.mapping(scale=(1, 1, 1), loc=(9, 4, 0)), echelle=1.2, detail=4), 0.55, 0.7, 0.0, 0.30)
    col = m.mix(passage, col, (0.34, 0.27, 0.19))
    col = m.mix(joint, col, (0.035, 0.026, 0.02))
    rug = m.carte(m.bruit(echelle=8.0), 0.3, 0.7, 0.4, 0.8)
    nor = m.bosse(m.math("SUBTRACT", 0.0, joint), 0.5, 0.004)
    b = m.principled(col, rug, Normal=nor)
    return m.sortie(b.outputs["BSDF"])


def laiton():
    m = NT("M_laiton")
    pat = m.carte(m.bruit(echelle=30.0, detail=4), 0.3, 0.7, 0.0, 1.0)
    col = m.mix(pat, (0.55, 0.32, 0.09), (0.85, 0.60, 0.22))
    b = m.principled(col, 0.3, 1.0)
    b.inputs["Roughness"].default_value = 0.3
    return m.sortie(b.outputs["BSDF"])


def acier():
    m = NT("M_acier")
    pat = m.carte(m.bruit(echelle=20.0, detail=5), 0.3, 0.7, 0.0, 1.0)
    col = m.mix(pat, (0.22, 0.22, 0.21), (0.38, 0.37, 0.35))
    b = m.principled(col, 0.38, 0.85)
    return m.sortie(b.outputs["BSDF"])


def metal_sombre():
    m = NT("M_metal_sombre")
    pat = m.carte(m.bruit(echelle=10.0, detail=4), 0.3, 0.7, 0.0, 1.0)
    col = m.mix(pat, (0.035, 0.035, 0.035), (0.09, 0.09, 0.09))
    b = m.principled(col, 0.5, 0.7)
    return m.sortie(b.outputs["BSDF"])


def fonte():
    m = NT("M_fonte")
    pat = m.carte(m.bruit(echelle=25.0, detail=5), 0.3, 0.7, 0.0, 1.0)
    col = m.mix(pat, (0.03, 0.028, 0.025), (0.08, 0.075, 0.07))
    b = m.principled(col, 0.55, 0.6)
    return m.sortie(b.outputs["BSDF"])


def platre_blanc():
    m = NT("M_platre_blanc")
    v = m.carte(m.bruit(echelle=60.0, detail=3), 0.3, 0.7, 0.0, 1.0)
    col = m.mix(v, (0.74, 0.72, 0.66), (0.86, 0.85, 0.80))
    b = m.principled(col, 0.55, Subsurface_Weight=0.15)
    return m.sortie(b.outputs["BSDF"])


def verre_vitrage():
    m = NT("M_verre_vitrage")
    tr = m.noeud("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.86, 0.9, 0.88, 1)
    gl = m.noeud("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.03
    mx = m.noeud("ShaderNodeMixShader")
    mx.inputs[0].default_value = 0.07
    m.lien(tr.outputs[0], mx.inputs[1])
    m.lien(gl.outputs[0], mx.inputs[2])
    return m.sortie(mx.outputs[0])


def verre_lanterne():
    """Glace gravee : fond clair a peine ambre, etoile a huit branches et filet mats (depolis, translucides)."""
    m = NT("M_verre_lanterne")
    uv = m.noeud("ShaderNodeTexCoord").outputs["UV"]
    u, v, _w = m.sep(uv)
    du, dv = m.math("SUBTRACT", u, 0.5), m.math("SUBTRACT", v, 0.5)
    r = m.math("SQRT", m.math("ADD", m.math("MULTIPLY", du, du), m.math("MULTIPLY", dv, dv)))
    ang = m.math("ARCTAN2", dv, du)
    etoile = m.math("SUBTRACT", m.math("ADD", 0.2, m.math("MULTIPLY", m.math("ABSOLUTE", m.math("COSINE", m.math("MULTIPLY", ang, 4.0))), 0.2)), r)
    masque = m.carte(etoile, 0.0, 0.015, 0.0, 1.0)
    filet = m.carte(m.math("ABSOLUTE", m.math("SUBTRACT", r, 0.42)), 0.0, 0.02, 1.0, 0.0)
    gravure = m.math("MAXIMUM", masque, filet)
    tr = m.noeud("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = (0.96, 0.88, 0.66, 1)
    dep = m.noeud("ShaderNodeBsdfTranslucent")
    dep.inputs["Color"].default_value = (0.95, 0.80, 0.50, 1)
    gl = m.noeud("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.3
    m1 = m.noeud("ShaderNodeMixShader")
    m.lien(gravure, m1.inputs[0])
    m.lien(tr.outputs[0], m1.inputs[1])
    m.lien(dep.outputs[0], m1.inputs[2])
    m2 = m.noeud("ShaderNodeMixShader")
    m2.inputs[0].default_value = 0.1
    m.lien(m1.outputs[0], m2.inputs[1])
    m.lien(gl.outputs[0], m2.inputs[2])
    return m.sortie(m2.outputs[0])


def grille():
    """Grillage a mailles losange devant le vitrage (plan x = cste : coordonnees y, z)."""
    m = NT("M_grille")
    vec = m.mapping(rot=(math.pi / 4, 0, 0))
    _x, y, z = m.sep(vec)
    maille = 0.05
    ws = []
    for c in (y, z):
        w = m.noeud("ShaderNodeMath", operation="WRAP")
        m.lien(m.math("DIVIDE", c, maille), w.inputs[0])
        w.inputs[1].default_value, w.inputs[2].default_value = 0.0, 1.0
        d = m.math("MINIMUM", w.outputs[0], m.math("SUBTRACT", 1.0, w.outputs[0]))
        ws.append(m.carte(d, 0.03, 0.08, 1.0, 0.0))
    fil = m.math("MAXIMUM", ws[0], ws[1])
    tr = m.noeud("ShaderNodeBsdfTransparent")
    met = m.principled((0.025, 0.025, 0.025), 0.45, 0.8)
    mx = m.noeud("ShaderNodeMixShader")
    m.lien(fil, mx.inputs[0])
    m.lien(tr.outputs[0], mx.inputs[1])
    m.lien(met.outputs["BSDF"], mx.inputs[2])
    return m.sortie(mx.outputs[0])


def verre_bouteille():
    """Verre teinte par la couleur de l'objet."""
    m = NT("M_verre_bouteille")
    oi = m.noeud("ShaderNodeObjectInfo")
    col = oi.outputs["Color"]
    b = m.principled(col, 0.04, 0.0, Transmission_Weight=0.8, IOR=1.45)
    return m.sortie(b.outputs["BSDF"])


def etiquette():
    """Etiquette : couleur au hasard parmi huit, bande sombre ou filet clair selon un second tirage."""
    m = NT("M_etiquette")
    oi = m.noeud("ShaderNodeObjectInfo")
    base = m.rampe(oi.outputs["Random"], [(0.0, (0.88, 0.82, 0.66)), (0.12, (0.58, 0.07, 0.05)), (0.25, (0.07, 0.07, 0.09)), (0.38, (0.80, 0.64, 0.22)),
                                         (0.50, (0.10, 0.25, 0.14)), (0.63, (0.20, 0.30, 0.55)), (0.76, (0.72, 0.38, 0.12)), (0.88, (0.78, 0.76, 0.72))],
                   "CONSTANT")
    x, y, z = m.sep(m.coord())
    bande = m.carte(m.math("SINE", m.math("MULTIPLY", z, 220.0)), 0.55, 0.65, 0.0, 0.7)
    col = m.mix(m.math("MULTIPLY", bande, m.carte(oi.outputs["Random"], 0.4, 0.6, 0.0, 1.0)), base, (0.05, 0.04, 0.03))
    b = m.principled(col, 0.5)
    return m.sortie(b.outputs["BSDF"])


def bouchon():
    m = NT("M_bouchon")
    oi = m.noeud("ShaderNodeObjectInfo")
    col = m.rampe(oi.outputs["Random"], [(0.0, (0.03, 0.025, 0.02)), (0.35, (0.65, 0.48, 0.15)), (0.6, (0.45, 0.05, 0.04)), (0.85, (0.55, 0.55, 0.52))], "CONSTANT")
    b = m.principled(col, 0.35, 0.4)
    return m.sortie(b.outputs["BSDF"])


def flamme():
    m = NT("M_flamme")
    e = m.noeud("ShaderNodeEmission")
    e.inputs["Color"].default_value = (1.0, 0.50, 0.15, 1)
    e.inputs["Strength"].default_value = 11.0
    return m.sortie(e.outputs[0])


def bougie():
    m = NT("M_bougie")
    b = m.principled((0.9, 0.82, 0.62), 0.5, Subsurface_Weight=0.2)
    return m.sortie(b.outputs["BSDF"])


def ampoule():
    m = NT("M_ampoule")
    e = m.noeud("ShaderNodeEmission")
    e.inputs["Color"].default_value = (1.0, 0.60, 0.22, 1)
    e.inputs["Strength"].default_value = 6.0
    return m.sortie(e.outputs[0])


def toile_peinte(img, nom):
    m = NT("M_img_" + nom)
    ti = m.noeud("ShaderNodeTexImage")
    ti.image = img
    ti.interpolation = "Linear"
    b = m.principled(ti.outputs["Color"], 0.45, Coat_Weight=0.25, Coat_Roughness=0.1)
    m.lien(m.noeud("ShaderNodeTexCoord").outputs["UV"], ti.inputs["Vector"])
    return m.sortie(b.outputs["BSDF"])


def griffonnage(nom, img):
    """Image des griffonnages en projection 'boite' sur le repere de l'objet (pas d'UV a respecter)."""
    m = NT(nom)
    ti = m.noeud("ShaderNodeTexImage")
    ti.image = img
    ti.projection = "BOX"
    ti.projection_blend = 0.2
    ti.interpolation = "Linear"
    m.lien(m.mapping(scale=(1 / 1.6, 1 / 1.6, 1 / 1.6)), ti.inputs["Vector"])
    b = m.principled(ti.outputs["Color"], 0.7, Specular_IOR_Level=0.2)
    return m.sortie(b.outputs["BSDF"])


def griffonnage_uv(nom, img):
    m = NT(nom)
    ti = m.noeud("ShaderNodeTexImage")
    ti.image = img
    ti.interpolation = "Linear"
    ti.extension = "REPEAT"
    m.lien(m.noeud("ShaderNodeTexCoord").outputs["UV"], ti.inputs["Vector"])
    b = m.principled(ti.outputs["Color"], 0.72, Specular_IOR_Level=0.2)
    return m.sortie(b.outputs["BSDF"])


def facade_exterieure():
    m = NT("M_facade_ext")
    v = m.bruit(echelle=2.0, detail=5)
    col = m.mix(v, (0.50, 0.46, 0.40), (0.66, 0.62, 0.55))
    b = m.principled(col, 0.9)
    return m.sortie(b.outputs["BSDF"])


def plante():
    m = NT("M_plante")
    v = m.bruit(echelle=6.0, detail=4)
    col = m.mix(v, (0.04, 0.12, 0.03), (0.12, 0.30, 0.07))
    b = m.principled(col, 0.6, Subsurface_Weight=0.2)
    return m.sortie(b.outputs["BSDF"])


def cour_lumineuse():
    m = NT("M_cour")
    e = m.noeud("ShaderNodeEmission")
    e.inputs["Color"].default_value = (0.85, 0.95, 0.70, 1)
    e.inputs["Strength"].default_value = 3.0
    return m.sortie(e.outputs[0])


def plafond_fond():
    m = NT("M_cadre_dore")
    b = m.principled((0.65, 0.45, 0.16), 0.35, 0.9)
    return m.sortie(b.outputs["BSDF"])


def plan_travail_noir():
    m = NT("M_plan_noir")
    b = m.principled((0.012, 0.012, 0.012), 0.35, 0.0, Coat_Weight=0.4)
    return m.sortie(b.outputs["BSDF"])


def appareils():
    m = NT("M_appareil")
    b = m.principled((0.55, 0.55, 0.52), 0.35, 0.8)
    return m.sortie(b.outputs["BSDF"])


def thermostat():
    m = NT("M_thermostat")
    b = m.principled((0.72, 0.70, 0.62), 0.45)
    return m.sortie(b.outputs["BSDF"])


def volet():
    m = NT("M_volet")
    v = m.bruit(m.mapping(scale=(8, 8, 1.5)), echelle=1.0, detail=4)
    col = m.mix(v, (0.03, 0.07, 0.045), (0.07, 0.14, 0.09))
    b = m.principled(col, 0.55)
    return m.sortie(b.outputs["BSDF"])


def plaque_percee():
    """Plaque noire a trous (grille de disques, coordonnees x ou y selon la face) : aucun texte."""
    m = NT("M_plaque_percee")
    x, y, z = m.sep(m.coord())
    ws = []
    for c in (x, z):
        w = m.noeud("ShaderNodeMath", operation="WRAP")
        m.lien(m.math("DIVIDE", c, 0.1), w.inputs[0])
        w.inputs[1].default_value, w.inputs[2].default_value = 0.0, 1.0
        ws.append(m.math("ABSOLUTE", m.math("SUBTRACT", w.outputs[0], 0.5)))
    d = m.math("MAXIMUM", ws[0], ws[1])
    trou = m.carte(d, 0.26, 0.32, 1.0, 0.0)
    col = m.mix(trou, (0.035, 0.035, 0.038), (0.16, 0.08, 0.04))
    b = m.principled(col, 0.4, 0.5)
    return m.sortie(b.outputs["BSDF"])


def mannequin():
    """Figurant neutre : couleur de vetement par la couleur de l'objet, matiere mate, pas de visage."""
    m = NT("M_mannequin")
    oi = m.noeud("ShaderNodeObjectInfo")
    b = m.principled(oi.outputs["Color"], 0.8)
    return m.sortie(b.outputs["BSDF"])


def terre():
    m = NT("M_terre")
    b = m.principled((0.12, 0.05, 0.03), 0.9)
    return m.sortie(b.outputs["BSDF"])


FABRIQUES = {
    "volet": volet, "plaque_percee": plaque_percee, "mannequin": mannequin, "terre": terre,
    "enduit": enduit, "acajou": acajou, "acajou_sombre": acajou_sombre, "bois_sombre": bois_sombre, "bois_cintre": bois_cintre,
    "bois_table": bois_table, "cadre": cadre_bois, "planches": planches, "solive": solive, "carreaux": carreaux,
    "laiton": laiton, "acier": acier, "metal_sombre": metal_sombre, "fonte": fonte, "platre": platre_blanc,
    "vitrage": verre_vitrage, "verre_lanterne": verre_lanterne, "grille": grille, "verre_bouteille": verre_bouteille,
    "etiquette": etiquette, "bouchon": bouchon, "flamme": flamme, "bougie": bougie, "ampoule": ampoule,
    "facade_ext": facade_exterieure, "plante": plante, "cour": cour_lumineuse, "dore": plafond_fond,
    "plan_noir": plan_travail_noir, "appareil": appareils, "thermostat": thermostat,
}
