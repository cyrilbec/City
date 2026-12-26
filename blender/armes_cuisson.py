"""Cuisson d'un atlas par arme : couleur, ORM (occlusion, rugosité, métal) et normale, avec arêtes usées, crasse des creux et rouille.

`cuire(ob, nom, taille, traits)` remplace les matières répétées de l'objet par une seule matière à atlas."""
import math

import bpy

ACIERS = {"acier_bronze", "acier_parker", "acier_noirci", "acier_jaspe"}
BOIS = {"noyer", "noyer_sombre", "hickory", "noyer_quadrille"}
ORGANIQUES = {"cuir", "cuir_rondelles", "os", "corne", "caoutchouc"}


def gpu():
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for genre in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = genre
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == genre for d in prefs.devices):
            for d in prefs.devices:
                d.use = True
            bpy.context.scene.cycles.device = "GPU"
            return


class N:
    """Petites aides pour écrire des nœuds."""

    def __init__(self, nt):
        self.nt = nt

    def noeud(self, genre, **props):
        n = self.nt.nodes.new(genre)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def brancher(self, prise, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, prise)
        else:
            prise.default_value = v

    def math(self, op, a, b=0.0, borne=False):
        n = self.noeud("ShaderNodeMath", operation=op, use_clamp=borne)
        self.brancher(n.inputs[0], a)
        self.brancher(n.inputs[1], b)
        return n.outputs[0]

    def borne(self, a):
        return self.math("ADD", a, 0.0, True)

    def mel(self, a, b, t):
        """Mélange de couleurs (RGB linéaire)."""
        n = self.noeud("ShaderNodeMix", data_type="RGBA")
        self.brancher(n.inputs[0], t)
        self.brancher(n.inputs[6], (*a, 1) if isinstance(a, tuple) else a)
        self.brancher(n.inputs[7], (*b, 1) if isinstance(b, tuple) else b)
        return n.outputs[2]

    def mul(self, a, teinte):
        n = self.noeud("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        n.inputs[0].default_value = 1.0
        self.brancher(n.inputs[6], a)
        self.brancher(n.inputs[7], (*teinte, 1) if isinstance(teinte, tuple) else teinte)
        return n.outputs[2]

    def val(self, a, b, t):
        return self.math("ADD", a, self.math("MULTIPLY", self.math("SUBTRACT", b, a), t))

    def bruit(self, coord, echelle, decal, detail=6.0):
        dec = self.noeud("ShaderNodeVectorMath", operation="ADD")
        self.brancher(dec.inputs[0], coord)
        dec.inputs[1].default_value = (decal * .137, decal * .291, decal * .073)
        n = self.noeud("ShaderNodeTexNoise")
        self.brancher(n.inputs["Vector"], dec.outputs[0])
        n.inputs["Scale"].default_value = echelle
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = .65
        return n.outputs["Fac"]


def _sources(mat):
    """Couleur, rugosité et métal de la matière d'origine ; les textures répétées lisent la couche UVMap."""
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            nt.links.new(uv.outputs["UV"], n.inputs["Vector"])
        elif n.type == "NORMAL_MAP":
            n.uv_map = "UVMap"
    c = bsdf.inputs["Base Color"]
    couleur = c.links[0].from_socket if c.links else tuple(c.default_value)[:3]
    r = bsdf.inputs["Roughness"]
    rug = r.links[0].from_socket if r.links else r.default_value
    return couleur, rug, bsdf.inputs["Metallic"].default_value


def _peinture(k, coord, nom_peinture, couleur, graine):
    if nom_peinture == "olive":
        return couleur
    unies = {"gris": (.105, .115, .125), "sable": (.27, .21, .11), "noire": (.022, .022, .022), "brune": (.085, .045, .022), "verte": (.028, .065, .030)}
    if nom_peinture in unies:
        return k.mul(k.mel((.8, .8, .8), (1.15, 1.15, 1.15), k.bruit(coord, 9, graine + 5, 3)), unies[nom_peinture])
    # camouflage à grandes taches cernées, comme en 1918
    a, b = k.bruit(coord, 2.3, graine + 11, 1.0), k.bruit(coord, 2.6, graine + 23, 1.0)
    masque = lambda s, seuil: k.borne(k.math("MULTIPLY", k.math("SUBTRACT", s, seuil), 90.0))
    c = k.mel(couleur, (.22, .17, .075), masque(a, .53))
    c = k.mel(c, (.095, .042, .020), masque(b, .55))
    for s, seuil in ((a, .53), (b, .55)):
        trait = k.borne(k.math("SUBTRACT", 1.0, k.math("MULTIPLY", k.math("ABSOLUTE", k.math("SUBTRACT", s, seuil)), 160.0)))
        c = k.mel(c, (.012, .012, .010), trait)
    return c


def _composer(mat, nom, traits, taille_arme):
    """Retourne (couleur, occlusion, rugosité, métal) sous forme de prises de nœuds."""
    k = N(mat.node_tree)
    couleur, rug, metal = _sources(mat)
    usure, graine = traits.get("usure", .45), traits.get("graine", 0)
    fini = traits.get("finition", "bronzee")
    coord = k.noeud("ShaderNodeTexCoord").outputs["Object"]

    if nom in BOIS:
        couleur = k.mul(couleur, traits.get("teinte_bois", (1.0, 1.0, 1.0)))
    elif nom == "cuir":
        couleur = k.mul(couleur, (.62, .56, .50))
    elif nom in ACIERS:
        if fini == "nickelee":
            couleur, rug = k.mel((.50, .47, .41), (.63, .60, .54), k.bruit(coord, 30, graine)), k.val(.18, .34, k.bruit(coord, 14, graine + 1))
        else:
            teinte, plus = {"bronzee": ((1, 1, 1), 0), "parkerisee": ((1.7, 2.0, 1.55), .12), "brunie": ((2.8, 1.25, .65), .05), "noire_mate": ((.55, .55, .55), .26),
                            "polie": ((5.5, 5.4, 5.2), -.10)}[fini]
            couleur, rug = k.mul(couleur, teinte), k.math("ADD", rug, float(plus), True)
    elif nom == "peinture_olive":
        couleur = _peinture(k, coord, traits.get("peinture", "olive"), couleur, graine)

    geo = k.noeud("ShaderNodeNewGeometry")
    biseau = k.noeud("ShaderNodeBevel", samples=8)
    biseau.inputs["Radius"].default_value = .0014 if taille_arme < 1.6 else .006
    pointe = k.noeud("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    k.brancher(pointe.inputs[0], biseau.outputs["Normal"])
    k.brancher(pointe.inputs[1], geo.outputs["Normal"])
    bord = k.borne(k.math("MULTIPLY", k.math("SUBTRACT", k.math("SUBTRACT", 1.0, pointe.outputs["Value"]), .004), 14.0))
    echelle = 70 if taille_arme < 1.6 else 14
    n1 = k.bruit(coord, echelle, graine + 2)
    arete = k.borne(k.math("MULTIPLY", bord, k.math("MULTIPLY", k.math("SUBTRACT", n1, .62 - .30 * usure), 6.0, True)))
    # frottements larges, là où la finition est partie
    plaque = k.borne(k.math("MULTIPLY", k.math("SUBTRACT", k.bruit(coord, echelle * .16, graine + 3), .76 - .24 * usure), 7.0))
    plaque = k.math("MULTIPLY", plaque, usure)

    if nom in ACIERS and fini != "nickelee":
        nu, nu_rug, nu_metal = (.36, .34, .31), .34, 1.0
    elif nom in ("acier_lame", "nickel") or (nom in ACIERS and fini == "nickelee"):
        nu, nu_rug, nu_metal = (.70, .68, .64), .18, 1.0
    elif nom == "laiton":
        nu, nu_rug, nu_metal = (.82, .60, .28), .22, 1.0
    elif nom in BOIS:
        nu, nu_rug, nu_metal = k.mul(couleur, (1.9, 1.75, 1.55)), .56, 0.0
    elif nom in ORGANIQUES:
        nu, nu_rug, nu_metal = k.mul(couleur, (1.22, 1.2, 1.18)), .60, 0.0
    elif nom == "peinture_olive":
        nu, nu_rug, nu_metal = (.13, .115, .10), .40, .85
    else:
        nu, nu_rug, nu_metal = couleur, rug, metal
    use = arete if nom in BOIS or nom in ORGANIQUES or nom == "noir" else k.borne(k.math("ADD", arete, k.math("MULTIPLY", plaque, .55)))
    couleur = k.mel(couleur, nu, use)
    rug = k.val(rug, nu_rug, use)
    metal = k.val(metal, nu_metal, use)

    # rouille et ternissure : seulement sur une arme maltraitée
    if nom in ACIERS or nom in ("acier_lame", "peinture_olive"):
        seuil = .80 - .30 * max(0.0, usure - .45)
        rouille = k.borne(k.math("MULTIPLY", k.math("SUBTRACT", k.bruit(coord, echelle * .45, graine + 4, 9.0), seuil), 9.0 if usure > .45 else 0.0))
        couleur = k.mel(couleur, k.mel((.055, .022, .010), (.19, .075, .022), k.bruit(coord, echelle * 4, graine + 7)), rouille)
        rug = k.val(rug, .82, rouille)
        metal = k.val(metal, .15, rouille)

    occ = k.noeud("ShaderNodeAmbientOcclusion", samples=16, only_local=True)
    occ.inputs["Distance"].default_value = .010 if taille_arme < 1.6 else .045
    ao = occ.outputs["AO"]
    crasse = k.borne(k.math("MULTIPLY", k.math("SUBTRACT", 1.0, ao), .55 + .9 * usure))
    crasse = k.borne(k.math("ADD", crasse, k.math("MULTIPLY", k.math("SUBTRACT", k.bruit(coord, echelle * .3, graine + 6), .58), usure * 1.2, True)))
    couleur = k.mel(couleur, k.mul(couleur, (.45, .38, .30)), crasse)
    rug = k.borne(k.math("ADD", rug, k.math("MULTIPLY", crasse, .18)))
    return couleur, k.borne(ao), rug, metal


def _groupe_gltf():
    g = bpy.data.node_groups.get("glTF Material Output")
    if not g:
        g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
        g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return g


def cuire(ob, nom, taille, traits):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    gpu()
    me = ob.data
    taille_arme = max(ob.dimensions)

    # atlas
    atlas = me.uv_layers.new(name="atlas")
    me.uv_layers.active = atlas
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.0015)
    bpy.ops.object.mode_set(mode="OBJECT")

    # chaque pièce mobile est écartée le temps de la cuisson : sinon le chargeur ou l'obus, cachés au repos, sortiraient noirs
    racine = ob.vertex_groups.find("racine")
    ecarts = {}
    for v in me.vertices:
        g = v.groups[0].group
        if g != racine:
            ecarts[v.index] = (g + 1) * 6.0
            v.co.z += ecarts[v.index]
    me.update()

    copies = []
    for i, m in enumerate(me.materials):
        c = m.copy()
        copies.append((m.name, c))
        me.materials[i] = c

    def image(suffixe, donnees):
        img = bpy.data.images.new(f"T_arme_{nom}_{suffixe}", taille, taille, alpha=False)
        if donnees:
            img.colorspace_settings.name = "Non-Color"
        return img

    def cibler(img):
        for _, c in copies:
            t = c.node_tree.nodes.get("cible") or c.node_tree.nodes.new("ShaderNodeTexImage")
            t.name = "cible"
            t.image = img
            c.node_tree.nodes.active = t

    sorties = []
    for nom_mat, c in copies:
        prises = _composer(c, nom_mat, traits, taille_arme)
        k = N(c.node_tree)
        em = k.noeud("ShaderNodeEmission")
        sorties.append((c, prises, em, k))

    couleur, orm, normale = image("couleur", False), image("orm", True), image("normale", True)
    sc.cycles.samples = 12
    sc.render.bake.margin = 8
    sc.render.bake.use_clear = True
    cibler(normale)
    bpy.ops.object.bake(type="NORMAL", margin=8, use_clear=True)
    for passe, img in (("couleur", couleur), ("orm", orm)):
        for c, (col, ao, rug, metal), em, k in sorties:
            if passe == "couleur":
                k.brancher(em.inputs["Color"], col)
            else:
                comb = k.noeud("ShaderNodeCombineColor")
                for j, v in enumerate((ao, rug, metal)):
                    k.brancher(comb.inputs[j], v)
                k.brancher(em.inputs["Color"], comb.outputs[0])
            c.node_tree.links.new(em.outputs["Emission"], c.node_tree.nodes["Material Output"].inputs["Surface"])
        cibler(img)
        bpy.ops.object.bake(type="EMIT", margin=8, use_clear=True)
    for img in (couleur, orm, normale):
        img.pack()

    for i, z in ecarts.items():
        me.vertices[i].co.z -= z

    fin = bpy.data.materials.new(f"M_arme_{nom}")
    fin.use_nodes = True
    nt = fin.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    k = N(nt)

    def tex(img):
        return k.noeud("ShaderNodeTexImage", image=img)

    nt.links.new(tex(couleur).outputs["Color"], bsdf.inputs["Base Color"])
    sep = k.noeud("ShaderNodeSeparateColor")
    nt.links.new(tex(orm).outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    gr = k.noeud("ShaderNodeGroup", node_tree=_groupe_gltf())
    nt.links.new(sep.outputs["Red"], gr.inputs["Occlusion"])
    nm = k.noeud("ShaderNodeNormalMap")
    nt.links.new(tex(normale).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    me.materials.clear()
    me.materials.append(fin)
    for f in me.polygons:
        f.material_index = 0
    for _, c in copies:
        bpy.data.materials.remove(c)
    me.uv_layers.remove(me.uv_layers["UVMap"])
    me.uv_layers["atlas"].name = "UVMap"
    me.update()
