"""Lecture directe d'un FBX binaire (ceux qu'exportent les ateliers depuis Blender) : triangles, normales, couleurs de sommet, matières.
Sans Blender, donc sans le verrou. Les sommets du fichier sont ceux de l'objet Blender (la mise aux axes est portée par le noeud « Model »)."""
import struct
import zlib

import numpy as np

_TYPES = {b"f": ("<f4", 4), b"d": ("<f8", 8), b"l": ("<i8", 8), b"i": ("<i4", 4), b"b": ("?", 1)}
_SCALAIRES = {b"Y": "<h", b"C": "<?", b"I": "<i", b"F": "<f", b"D": "<d", b"L": "<q"}


def _lis(b, o, large):
    """Un noeud à la position o : (nom, propriétés, enfants, fin) ; None pour le noeud vide."""
    f, n = ("<QQQ", 24) if large else ("<III", 12)
    fin, np_, _ = struct.unpack_from(f, b, o)
    if fin == 0:
        return None
    o += n
    k = b[o]
    nom = b[o + 1:o + 1 + k].decode("ascii", "replace")
    o += 1 + k
    props = []
    for _ in range(np_):
        t = b[o:o + 1]
        o += 1
        if t in _SCALAIRES:
            fm = _SCALAIRES[t]
            props.append(struct.unpack_from(fm, b, o)[0])
            o += struct.calcsize(fm)
        elif t in _TYPES:
            dt, taille = _TYPES[t]
            nb, code, long_ = struct.unpack_from("<III", b, o)
            o += 12
            d = b[o:o + long_]
            o += long_
            if code == 1:
                d = zlib.decompress(d)
            props.append(np.frombuffer(d, dt, nb))
        elif t in (b"S", b"R"):
            long_ = struct.unpack_from("<I", b, o)[0]
            o += 4
            props.append(b[o:o + long_])
            o += long_
        else:
            raise ValueError(f"FBX : type de propriété inconnu {t!r}")
    enfants = []
    while o < fin:
        e = _lis(b, o, large)
        if e is None:
            break
        enfants.append(e)
        o = e[3]
    return nom, props, enfants, fin


def _fils(noeud, nom):
    return next((e for e in noeud[2] if e[0] == nom), None)


def _val(noeud, nom):
    e = _fils(noeud, nom)
    return None if e is None else e[1][0]


def _couche(geo, couche, valeurs, index, largeur, coins, poly):
    """Une couche (normales, couleurs...) ramenée à une valeur par coin de triangle."""
    c = _fils(geo, couche)
    if c is None:
        return None
    mapping = _val(c, "MappingInformationType")
    ref = _val(c, "ReferenceInformationType")
    V = np.asarray(_val(c, valeurs)).reshape(-1, largeur)
    if mapping == b"ByPolygonVertex":
        k = coins
    elif mapping in (b"ByVertice", b"ByVertex"):
        k = poly["sommets"][coins]
    elif mapping == b"ByPolygon":
        k = poly["face"][coins]
    else:          # AllSame
        k = np.zeros_like(coins)
    if ref == b"IndexToDirect":
        k = np.asarray(_val(c, index))[k]
    return V[k]


def lit(chemin):
    """Renvoie dict(P (n,3,3), N (n,3,3), C (n,3,3), U (n,3,2), mat (n,), noms [matières]) : un triangle par ligne, mètres, z vers le haut."""
    b = open(chemin, "rb").read()
    if not b.startswith(b"Kaydara FBX Binary"):
        raise ValueError("FBX non binaire : " + str(chemin))
    large = struct.unpack_from("<I", b, 23)[0] >= 7500
    o, racine = 27, {}
    while o < len(b) - 30:
        e = _lis(b, o, large)
        if e is None:
            break
        racine[e[0]] = e
        o = e[3]
    objets = racine["Objects"][2]
    mats = {e[1][0]: e[1][1].split(b"\x00")[0].decode("utf-8", "replace") for e in objets if e[0] == "Material"}
    geos = [e for e in objets if e[0] == "Geometry"]
    modeles = [e[1][0] for e in objets if e[0] == "Model"]
    liens = [(e[1][1], e[1][2]) for e in racine["Connections"][2] if e[1][0] == b"OO"]
    modele_de = {enfant: parent for enfant, parent in liens if parent in modeles}
    tout = dict(P=[], N=[], C=[], U=[], mat=[])
    noms = []
    for geo in geos:
        V = np.asarray(_val(geo, "Vertices"), np.float64).reshape(-1, 3)
        I = np.asarray(_val(geo, "PolygonVertexIndex"), np.int64)
        if not len(I):
            continue
        fin_poly = I < 0
        sommets = np.where(fin_poly, ~I, I)
        face = np.concatenate([[0], np.cumsum(fin_poly)[:-1]])
        debut = np.concatenate([[0], np.flatnonzero(fin_poly)[:-1] + 1])
        taille = np.diff(np.concatenate([debut, [len(I)]]))
        # éventail : (debut, debut+k, debut+k+1)
        nt = taille - 2
        base = np.repeat(debut, nt)
        k = np.arange(nt.sum()) - np.repeat(np.cumsum(nt) - nt, nt) + 1
        coins = np.stack([base, base + k, base + k + 1], 1)
        poly = dict(sommets=sommets, face=face)
        plat = coins.ravel()
        P = V[sommets[plat]].reshape(-1, 3, 3).astype(np.float32)
        N = _couche(geo, "LayerElementNormal", "Normals", "NormalsIndex", 3, plat, poly)
        if N is None:
            n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            N = np.repeat(n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None], 3, 0)
        C = _couche(geo, "LayerElementColor", "Colors", "ColorIndex", 4, plat, poly)
        C = np.ones((len(plat), 3), np.float32) if C is None else C[:, :3]
        U = _couche(geo, "LayerElementUV", "UV", "UVIndex", 2, plat, poly)
        U = np.zeros((len(plat), 2), np.float32) if U is None else U
        m = _fils(geo, "LayerElementMaterial")
        mo = modele_de.get(geo[1][0])
        slots = [mats[enf] for enf, parent in liens if parent == mo and enf in mats] or [""]
        ids = np.zeros(len(coins), np.int64)
        if m is not None:
            M = np.asarray(_val(m, "Materials"))
            ids = M[face[coins[:, 0]]] if _val(m, "MappingInformationType") == b"ByPolygon" else np.full(len(coins), M[0])
        ids = np.clip(ids, 0, len(slots) - 1)
        for nom in slots:
            if nom not in noms:
                noms.append(nom)
        tout["mat"].append(np.array([noms.index(s) for s in slots])[ids])
        tout["P"].append(P)
        tout["N"].append(np.asarray(N, np.float32).reshape(-1, 3, 3))
        tout["C"].append(np.asarray(C, np.float32).reshape(-1, 3, 3))
        tout["U"].append(np.asarray(U, np.float32).reshape(-1, 3, 2))
    if not tout["P"]:
        return dict(P=np.zeros((0, 3, 3), np.float32), N=np.zeros((0, 3, 3), np.float32), C=np.zeros((0, 3, 3), np.float32), U=np.zeros((0, 3, 2), np.float32),
                    mat=np.zeros(0, int), noms=noms)
    return {**{k: np.concatenate(v) for k, v in tout.items()}, "noms": noms}
