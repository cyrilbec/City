"""Petit langage pour écrire des graphes de matériaux Unreal en Python (utilisé par materiaux_ue.py).

    g = Graphe(materiau)
    a = g.sp("Echelle", 0.5)                      # paramètre scalaire
    c = g.tex("TexC", "/Game/Ville/Textures/T_Blanc", "color")
    x = lerp(c.rgb, (1, 1, 1), a) * 2.0           # opérateurs + - * / sur les expressions, nombres et tuples (rgb) acceptés
    g.sortie("base", x)

Chaque expression est un `X` (nœud + nom de sortie). Les nombres deviennent des `Constant`, les triplets des `Constant3Vector`.
"""
import unreal

MEL = unreal.MaterialEditingLibrary
ME = unreal.MaterialExpressionMultiply  # (pour les alias ci-dessous)

C = {n: getattr(unreal, "MaterialExpression" + n, None) for n in (
    "Add", "Subtract", "Multiply", "Divide", "Power", "Min", "Max", "LinearInterpolate", "Saturate", "Frac", "Floor", "Abs", "OneMinus",
    "Sine", "Cosine", "Step", "SmoothStep", "Normalize", "DotProduct", "AppendVector", "ComponentMask", "Constant", "Constant2Vector",
    "Constant3Vector", "Constant4Vector", "ScalarParameter", "VectorParameter", "TextureCoordinate", "VertexColor", "WorldPosition",
    "ObjectPositionWS", "CameraVectorWS", "VertexNormalWS", "PixelNormalWS", "Transform", "Noise", "Custom", "TextureSampleParameter2D",
    "PerInstanceCustomData", "PerInstanceCustomData3Vector", "CollectionParameter", "Fresnel", "Time", "SquareRoot", "Ceil", "Round",
    "TextureObjectParameter", "TextureSample", "Clamp", "Sign", "ReflectionVectorWS", "TwoSidedSign")}

SAMPLEURS = {"color": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "masks": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
             "normal": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, "lin": unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
             "gris": unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE}
ECHECS = []
CONTRASTE = 0.5                                        # étalement du bruit (1 = plage entière) ; réglé d'après les rendus : les seuils de Blender sont faits pour un bruit resserré


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class X:
    """Une valeur du graphe : un nœud et le nom de sa sortie."""
    __slots__ = ("g", "e", "o")

    def __init__(s, g, e, o=""):
        s.g, s.e, s.o = g, e, o

    def _op(s, cls, a, b, ia="A", ib="B"):
        return s.g.op(cls, a, b, ia, ib)

    def __add__(a, b): return a.g.op("Add", a, b)
    def __radd__(a, b): return a.g.op("Add", b, a)
    def __sub__(a, b): return a.g.op("Subtract", a, b)
    def __rsub__(a, b): return a.g.op("Subtract", b, a)
    def __mul__(a, b): return a.g.op("Multiply", a, b)
    def __rmul__(a, b): return a.g.op("Multiply", b, a)
    def __truediv__(a, b): return a.g.op("Divide", a, b)
    def __rtruediv__(a, b): return a.g.op("Divide", b, a)
    def __neg__(a): return a.g.op("Multiply", a, -1.0)

    def _mask(s, r, g, b, a):
        e = s.g.n("ComponentMask", r=r, g=g, b=b, a=a)
        s.g.lie(s, e, "")
        return X(s.g, e)

    @property
    def r(s): return s._mask(True, False, False, False)
    @property
    def g_(s): return s._mask(False, True, False, False)
    @property
    def b(s): return s._mask(False, False, True, False)
    @property
    def a(s): return s._mask(False, False, False, True)
    @property
    def rg(s): return s._mask(True, True, False, False)
    @property
    def rgb(s): return s._mask(True, True, True, False)
    @property
    def x(s): return s.r
    @property
    def y(s): return s.g_
    @property
    def z(s): return s.b


def _set(e, **props):
    for k, v in props.items():
        try:
            e.set_editor_property(k, v)
        except Exception as ex:                       # propriété absente de cette version : on le dit, sans arrêter
            ECHECS.append(f"{type(e).__name__}.{k} : {str(ex)[:80]}")


class Graphe:
    def __init__(self, m):
        self.m = m
        self.k = 0
        self.consts = {}

    # ------------------------------------------------------------- création de nœuds
    def n(self, cls, **props):
        e = MEL.create_material_expression(self.m, C[cls] if isinstance(cls, str) else cls, -1600 + (self.k // 40) * 260, (self.k % 40) * 90)
        self.k += 1
        _set(e, **props)
        return e

    def lie(self, x, e, entree):
        ok = MEL.connect_material_expressions(x.e, x.o, e, entree)
        if not ok:
            ECHECS.append(f"connexion impossible : {type(x.e).__name__}.{x.o or '-'} -> {type(e).__name__}.{entree}")

    def k_(self, v):
        """Nombre, triplet ou X -> X."""
        if isinstance(v, X):
            return v
        if _num(v):
            key = ("c", float(v))
            if key not in self.consts:
                self.consts[key] = X(self, self.n("Constant", r=float(v)))
            return self.consts[key]
        if isinstance(v, (tuple, list)):
            v = tuple(float(t) for t in v)
            key = ("v", v)
            if key not in self.consts:
                if len(v) == 2:
                    self.consts[key] = X(self, self.n("Constant2Vector", r=v[0], g=v[1]))
                elif len(v) == 3:
                    self.consts[key] = X(self, self.n("Constant3Vector", constant=unreal.LinearColor(v[0], v[1], v[2], 1.0)))
                else:
                    self.consts[key] = X(self, self.n("Constant4Vector", constant=unreal.LinearColor(*v)))
            return self.consts[key]
        raise TypeError(repr(v))

    def op(self, cls, a, b, ia="A", ib="B"):
        a, b = self.k_(a), self.k_(b)
        e = self.n(cls)
        self.lie(a, e, ia)
        self.lie(b, e, ib)
        return X(self, e)

    def un(self, cls, a, entree=""):
        a = self.k_(a)
        e = self.n(cls)
        self.lie(a, e, entree)
        return X(self, e)

    # ------------------------------------------------------------- paramètres
    def sp(self, nom, val, groupe=""):
        return X(self, self.n("ScalarParameter", parameter_name=nom, default_value=float(val), group=groupe))

    def vp(self, nom, val, groupe=""):
        return X(self, self.n("VectorParameter", parameter_name=nom, default_value=unreal.LinearColor(val[0], val[1], val[2], 1.0), group=groupe))

    def tex(self, nom, defaut, sampleur, uv=None, mip=None, groupe="Textures"):
        """Texture paramétrable ; `mip` : niveau de mip imposé (11 = couleur moyenne), avec uv constants."""
        t = unreal.load_asset(defaut)
        e = self.n("TextureSampleParameter2D", parameter_name=nom, texture=t, sampler_type=SAMPLEURS[sampleur], group=groupe)
        if mip is not None:
            _set(e, mip_value_mode=unreal.TextureMipValueMode.TMVM_MIP_LEVEL, const_mip_value=mip)
        if uv is not None:
            self.lie(self.k_(uv), e, "UVs")
        return X(self, e, "RGB")

    def uv(self, canal=0):
        return X(self, self.n("TextureCoordinate", coordinate_index=canal))

    def colsommet(self):
        return X(self, self.n("VertexColor"), "RGB")

    def poswm(self):
        return X(self, self.n("WorldPosition"))

    def inst3(self, idx, defaut=(0, 0, 0)):
        return X(self, self.n("PerInstanceCustomData3Vector", data_index=idx, const_default_value=unreal.LinearColor(*defaut, 1.0)))

    def inst1(self, idx, defaut=0.0):
        return X(self, self.n("PerInstanceCustomData", data_index=idx, const_default_value=float(defaut)))

    def mpc(self, coll, nom):
        if isinstance(coll, str):
            coll = unreal.load_asset(coll)
        return X(self, self.n("CollectionParameter", collection=coll, parameter_name=nom))

    # ------------------------------------------------------------- fonctions
    def lerp(self, a, b, t):
        a, b, t = self.k_(a), self.k_(b), self.k_(t)
        e = self.n("LinearInterpolate")
        self.lie(a, e, "A")
        self.lie(b, e, "B")
        self.lie(t, e, "Alpha")
        return X(self, e)

    def sat(self, a): return self.un("Saturate", a)
    def frac(self, a): return self.un("Frac", a)
    def floor(self, a): return self.un("Floor", a)
    def abs(self, a): return self.un("Abs", a)
    def sin(self, a): return self.un("Sine", a)
    def norm(self, a): return self.un("Normalize", a)
    def un1(self, a): return self.un("OneMinus", a)
    def sqrt(self, a): return self.un("SquareRoot", a)
    def mn(self, a, b): return self.op("Min", a, b)
    def mx(self, a, b): return self.op("Max", a, b)
    def pw(self, a, b): return self.op("Power", a, b, "Base", "Exp")
    def dot(self, a, b): return self.op("DotProduct", a, b)
    def app(self, a, b): return self.op("AppendVector", a, b)
    def step(self, a, b):
        """1 si b >= a (comme `step` de HLSL : step(seuil, valeur))."""
        return self.op("Step", a, b, "Y", "X")

    def ss(self, lo, hi, v):
        lo, hi, v = self.k_(lo), self.k_(hi), self.k_(v)
        e = self.n("SmoothStep")
        self.lie(lo, e, "Min")
        self.lie(hi, e, "Max")
        self.lie(v, e, "Value")
        return X(self, e)

    def ramp(self, v, a, b, lo=0.0, hi=1.0):
        """Comme `Map Range` lissé de Blender : v de a à b donne lo à hi (a > b permis)."""
        if a > b:
            a, b, lo, hi = b, a, hi, lo
        s = self.ss(a, b, v)
        if lo == 0.0 and hi == 1.0:
            return s
        return self.lerp(lo, hi, s)

    def bruit(self, pos, echelle, niveaux=4, mini=0.0, maxi=1.0):
        """Bruit de gradient lissé (position en cm ; `echelle` en cycles par cm)."""
        c, d = (mini + maxi) / 2.0, (maxi - mini) / 2.0 * CONTRASTE      # le bruit d'Unreal occupe toute la plage ; celui de Blender reste près du milieu
        e = self.n("Noise", scale=float(echelle), levels=int(niveaux), turbulence=False, output_min=float(c - d), output_max=float(c + d),
                   level_scale=2.0, quality=1, noise_function=unreal.NoiseFunction.NOISEFUNCTION_GRADIENT_ALU)
        self.lie(self.k_(pos), e, "")                      # première (et seule utile) entrée du nœud de bruit : son nom est vide
        return X(self, e)

    def custom(self, code, entrees, sortie=3, nom="Custom", defines=()):
        """Nœud HLSL. `entrees` : {nom: X} ; sortie : 1 à 4 composantes."""
        e = self.n("Custom", code=code, description=nom,
                   output_type=[None, unreal.CustomMaterialOutputType.CMOT_FLOAT1, unreal.CustomMaterialOutputType.CMOT_FLOAT2,
                                unreal.CustomMaterialOutputType.CMOT_FLOAT3, unreal.CustomMaterialOutputType.CMOT_FLOAT4][sortie])
        ins = []
        for k in entrees:
            ci = unreal.CustomInput()
            ci.set_editor_property("input_name", k)
            ins.append(ci)
        e.set_editor_property("inputs", ins)
        if defines:
            ds = []
            for k, v in defines:
                d = unreal.CustomDefine()
                d.set_editor_property("define_name", k)
                d.set_editor_property("define_value", v)
                ds.append(d)
            e.set_editor_property("additional_defines", ds)
        for k, x in entrees.items():
            self.lie(self.k_(x), e, k)
        return X(self, e)

    # ------------------------------------------------------------- sorties du matériau
    def sortie(self, prop, x):
        p = {"base": unreal.MaterialProperty.MP_BASE_COLOR, "rug": unreal.MaterialProperty.MP_ROUGHNESS, "metal": unreal.MaterialProperty.MP_METALLIC,
             "emis": unreal.MaterialProperty.MP_EMISSIVE_COLOR, "normal": unreal.MaterialProperty.MP_NORMAL,
             "opacite": unreal.MaterialProperty.MP_OPACITY, "masque": unreal.MaterialProperty.MP_OPACITY_MASK,
             "specular": unreal.MaterialProperty.MP_SPECULAR, "sss": unreal.MaterialProperty.MP_SUBSURFACE_COLOR,
             "ao": unreal.MaterialProperty.MP_AMBIENT_OCCLUSION, "wpo": unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET,
             "vernis": unreal.MaterialProperty.MP_CUSTOM_DATA0, "vernis_rug": unreal.MaterialProperty.MP_CUSTOM_DATA1,
             "disp": getattr(unreal.MaterialProperty, "MP_DISPLACEMENT", None)}[prop]
        if p is None:
            ECHECS.append("sortie de déplacement absente de cette version d'Unreal")
            return
        x = self.k_(x)
        if not MEL.connect_material_property(x.e, x.o, p):
            ECHECS.append("sortie impossible : " + prop)


# ------------------------------------------------------------------ créer et finir un matériau (commun aux quartiers)
USAGES = ("used_with_nanite", "used_with_instanced_static_meshes", "used_with_voxels")          # sans le dernier, les feuillages en voxels passent en damier gris


def nouveau(dossier, nom, **props):
    """(matériau vidé ou créé, son graphe)."""
    EAL = unreal.EditorAssetLibrary
    ch = f"{dossier}/{nom}"
    m = unreal.load_asset(ch) if EAL.does_asset_exist(ch) else unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, dossier, unreal.Material, unreal.MaterialFactoryNew())
    # d'abord le modèle par défaut : une eau « Single Layer Water » qu'on refait serait recompilée sans sa sortie et déclarée en échec
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    MEL.delete_all_material_expressions(m)
    for k, v in props.items():
        m.set_editor_property(k, v)
    return m, Graphe(m)


def fini(m, usages=USAGES):
    for k in usages:
        try:
            m.set_editor_property(k, True)
        except Exception as e:
            unreal.log_warning(f"usage non posé : {k} {str(e)[:80]}")
    MEL.recompile_material(m)
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m
