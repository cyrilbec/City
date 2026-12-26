"""Le mort du tombeau de Jack Royal (scène 3.3, « Le cercueil ») : le corps, le linge du visage, la cravate, l'avant-bras gauche
(ganté, puis nu) et le gant enlevé. Mesures et repère : royal_plan.py (façade vers -y, le mort a la tête vers la façade, sa gauche en -x).

Tout est construit à sa place dans le repère du tombeau, cercueil rentré ; les deux avant-bras ont leur origine au coude (plan.COUDE),
le gant enlevé au milieu de son dessous. Adulte inventé ; le visage ne se voit jamais (le linge le couvre, levé ou non).

Le passant est posé debout (repère de corps.py), figé, puis couché par COUCHE et une translation : un vecteur (a, b, c) du tombeau
vaut (-a, -c, -b) debout."""
import math
import os
import sys
from pathlib import Path

sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[:3]]

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import corps
import lib
import royal as decor
import royal_plan as plan

V = Vector
QUI = "Business_Male_01"                                 # costume, chemise, cravate (ôtée : elle est un modèle à part)
COUCHE = Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(-math.pi / 2, 4, "X")
FOND = plan.CERCUEIL["z0"] + .034                        # dessus du fond capitonné (royal.fond_capitonne)
MUR = .283                                               # ce que les flancs du cercueil laissent de demi-largeur
COUDE, MAINS, TETE = V(plan.COUDE), V(plan.MAINS), V(plan.TETE)
CHAUD, FROID = (1.0, .62, .30), (.55, .66, 1.0)

BLEU = np.array((.068, .080, .124))                      # bleu nuit (sRGB) : à la lampe, le moindre excès de bleu devient un bleu vif
BLANC = np.array((.66, .65, .60))                        # chemise : un blanc franc brûle à l'image, le détail disparaît
COTON = np.array((.70, .68, .61))                        # gants : blanc un peu jauni
GRAINE = 31
CLE = "dur_royal219"                                     # la silhouette tirée par cette clé (people.Body.shape) est la plus maigre : gras -0,58, carrure -0,27


def _debout(v):
    """Direction du tombeau -> direction du passant debout."""
    return V((-v[0], -v[2], -v[1]))


def _poids(ob, test):
    """Par sommet, la part (0 à 1) des poids des os dont le nom passe `test` : les poids du passant ne sont pas normalisés."""
    g = {vg.index for vg in ob.vertex_groups if test(vg.name[6:] if vg.name.startswith("Bip01 ") else vg.name)}
    w = np.zeros(len(ob.data.vertices))
    for v in ob.data.vertices:
        w[v.index] = sum(e.weight for e in v.groups if e.group in g) / max(1e-9, sum(e.weight for e in v.groups))
    return w


def _coords(ob):
    a = np.empty(len(ob.data.vertices) * 3, np.float32)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3).astype(np.float64)


def _pose_coords(ob, co):
    ob.data.vertices.foreach_set("co", np.asarray(co, np.float32).ravel())
    ob.data.update()


def _arbre(obs):
    bpy.context.view_layer.update()
    vs, fs = [], []
    for o in obs:
        n = len(vs)
        vs += [o.matrix_world @ v.co for v in o.data.vertices]
        fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    return BVHTree.FromPolygons(vs, fs)


# ------------------------------------------------------------------ peinture
def _coton(Q, graine=GRAINE):
    """Couleur du coton des gants aux points Q (m) : blanc jauni, trame fine, un peu de gris aux creux."""
    C = np.tile(COTON, (len(Q), 1)) * (.94 + .12 * lib.bruit(Q, 2300, graine))[:, None]
    C = lib.mel(C, (.62, .56, .42), lib.lisse(lib.fbm(Q, 26, graine + 1), .42, .78) * .38)
    C = lib.mel(C, (.50, .48, .43), lib.lisse(lib.fbm(Q, 70, graine + 2), .58, .80) * .22)
    return C


def _normales(base, idx, haut, plat, T, nom):
    """Carte de normales : celle du passant, aplanie là où `plat` vaut 1 (ongles et plis de peau sous le gant), plus le relief `haut` (mm)."""
    N = lib.lire(base, T)[..., :3].astype(np.float64) * 2 - 1 if base else np.dstack([np.zeros((T, T)), np.zeros((T, T)), np.ones((T, T))])
    P = np.zeros(T * T)
    P[idx] = plat
    P = P.reshape(T, T)[..., None]
    N = N * (1 - P) + np.array((0, 0, 1.0)) * P
    H = np.zeros(T * T)
    H[idx] = haut
    H = H.reshape(T, T)
    k = .55 * T / 2048
    dx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * k
    dy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * k
    N = N + np.dstack([-dx, dy, np.zeros_like(dx)])
    N /= np.linalg.norm(N, axis=2)[..., None] + 1e-9
    return lib.ecrire(lib.COMMUN / f"{nom}.png", N * .5 + .5)


def _repere_main(R, cote):
    """Repère d'une main au repos : poignet, axe des doigts, travers (de l'auriculaire vers l'index), dos."""
    h = R[f"{cote} Hand"]
    u = R[f"{cote} Finger2"] - h
    long = float(np.linalg.norm(u))
    u = u / long
    t = R[f"{cote} Finger1"] - R[f"{cote} Finger4"]
    t = t - u * (t @ u)
    t /= np.linalg.norm(t)
    n = np.cross(u, t) * (-1 if cote == "L" else 1)       # sort du dos de la main
    return h, u, t, n, long


def _peindre_tenue(c, nus=()):
    """Costume bleu nuit, chemise blanche, gants de coton (ou, pour les côtés de `nus`, la main que le fleuve a laissée)."""
    me = c.ob.data
    R = c.R
    i = c.idx["tenue"][0]
    src = lib.lire(c.tex[i]["couleur"], 2048)
    T = src.shape[0]
    faces = [p.index for p in me.polygons if p.material_index == i]
    idx, Q, N = lib.carte_uv(me, faces, T, c.repos)
    C = src.reshape(-1, 4)[idx, :3].astype(np.float64)
    lum = C @ (.3, .55, .15)
    chair = (C[:, 0] > C[:, 1] * 1.18) & (C[:, 1] > C[:, 2] * 1.02) & (C[:, 0] > .3) & (np.abs(Q[:, 0]) > .45)
    clair = (lum > .28) & ~chair & ((C.max(1) - C.min(1)) < .25)
    # les faces de la cravate d'origine : repérées par leur couleur, puis toute la pièce, ses bords sombres compris
    uvl = me.uv_layers.active.data
    img = src[..., :3]
    rouges = np.zeros(len(me.polygons), bool)
    blancs = np.zeros(len(me.polygons), bool)
    UV, PC = np.full((len(me.polygons), 2), 9.0), np.full((len(me.polygons), 3), 9.0)
    for p in me.polygons:
        if p.material_index != i:
            continue
        uv = np.mean([uvl[l].uv for l in p.loop_indices], 0)
        uv = uv - np.floor(uv)
        px = img[min(T - 1, int(uv[1] * T)), min(T - 1, int(uv[0] * T))]
        rouges[p.index] = px[0] > .3 and px[0] > 2.2 * px[1] and px[0] > 2.2 * px[2]
        blancs[p.index] = float(px @ (.3, .55, .15)) > .28 and float(px.max() - px.min()) < .25
        UV[p.index], PC[p.index] = uv, c.repos[list(p.vertices)].mean(0)
    dans = np.ones(len(me.polygons), bool)
    for A in (UV, PC):
        dans &= ((A >= A[rouges].min(0) - .012) & (A <= A[rouges].max(0) + .012)).all(1)
    # le devant de chemise qu'elle cachait n'a pas de couleur dans la texture : on le retrouve en tirant des rayons de la cravate vers le corps
    autres = [p.index for p in me.polygons if p.material_index == i and not dans[p.index]]
    arbre = BVHTree.FromPolygons([V(x) for x in c.repos], [list(me.polygons[k].vertices) for k in autres])
    touche, rate = set(), 0
    for k in np.flatnonzero(dans):
        pts = [V(c.repos[v]) for v in me.polygons[k].vertices]
        for o in pts + [sum(pts, V()) / len(pts)]:
            h = arbre.ray_cast(o, V((0, 1, 0)), .07)
            if h[0] is None:
                rate += 1
            else:
                touche.add(autres[h[2]])
    plastron = np.zeros(len(C), bool)
    if touche:
        M = np.zeros(T * T, bool)
        M[lib.carte_uv(me, sorted(touche), T, c.repos)[0]] = True
        plastron = M[idx] & ~chair & (lum < .28) & (np.abs(Q[:, 0]) < .09)
    # sous la cravate, le passant n'a souvent rien : ses faces restent donc en place, repeintes en devant de chemise
    M = np.zeros(T * T, bool)
    M[lib.carte_uv(me, [int(k) for k in np.flatnonzero(dans)], T, c.repos)[0]] = True
    plastron |= M[idx]
    # plus bas que l'échancrure, c'est la veste boutonnée : une face touchée là faisait un éclat blanc sur le costume
    plastron &= Q[:, 2] > PC[dans][:, 2].max() - .265
    print(f"[dur] royal : cravate d'origine {int(dans.sum())} faces ; devant de chemise {len(touche)} faces, {int(plastron.sum())} texels, {rate} rayons sans rien derrière", flush=True)
    med = float(np.median(lum[clair]))
    lum = np.where(plastron, med * (.92 + .1 * lib.fbm(Q, 40, GRAINE + 60)), lum)
    clair |= plastron
    soulier = ~clair & ~chair & (Q[:, 2] < .085)
    costume = ~clair & ~chair & ~soulier
    rug = np.full(len(C), .86)
    haut = np.zeros(len(C))
    plat = np.zeros(len(C))
    # le costume : la laine garde ses coutures, prend la poussière de dix semaines et les plis d'un vêtement vide
    f = np.clip((lum / max(1e-3, float(np.median(lum[costume])))) ** .75, .5, 2.4)
    S = BLEU * f[:, None]
    S = lib.mel(S, (.150, .152, .155), lib.lisse(lib.fbm(Q, 9, GRAINE + 3), .46, .78) * .16)
    S = lib.mel(S, (.030, .033, .050), lib.lisse(lib.fbm(Q * (1, 1, .4), 31, GRAINE + 4), .50, .72) * .35)
    C = np.where(costume[:, None], S, C)
    pli = lib.fbm(Q * (.45, .8, 1.0), 17, GRAINE + 5, 3) - .5
    pli2 = lib.fbm(Q * (1.0, .8, .35), 23, GRAINE + 6, 3) - .5
    bras = lib.lisse(np.abs(Q[:, 0]), .20, .26)
    haut += costume * (3.2 * pli * (1 - bras) + 3.0 * pli2 * bras)
    C = np.where(costume[:, None], C * (1 + .22 * (pli * (1 - bras) + pli2 * bras))[:, None], C)
    # la chemise
    f = np.clip((lum / max(1e-3, med)) ** .55, .55, 1.12)
    S = BLANC * f[:, None]
    d = np.abs(np.abs(Q[:, 0]) - .0155)                     # la patte de boutonnage et ses boutons
    S = lib.mel(S, (.60, .59, .55), plastron * lib.lisse(d, .0012, .0004) * .5)
    bouton = np.hypot(Q[:, 0], ((Q[:, 2] - 1.475 + .0425) % .085) - .0425)
    S = lib.mel(S, (.66, .65, .60), plastron * lib.lisse(np.abs(bouton - .0052), .0011, .0003) * .7)
    haut += plastron * (.5 * lib.lisse(bouton, .0058, .0046) - .4 * lib.lisse(d, .0012, .0003))
    S = lib.mel(S, (.56, .50, .37), lib.lisse(lib.fbm(Q, 15, GRAINE + 7), .46, .76) * .30)
    S = lib.mel(S, (.43, .41, .37), lib.lisse(lib.fbm(Q, 44, GRAINE + 8), .58, .80) * .20)
    C = np.where(clair[:, None], S, C)
    rug = np.where(clair, .80, rug)
    C = np.where(soulier[:, None], C * .8 + .035, C)
    rug = np.where(soulier, .55, rug)
    ourlets = {}
    for cote in "LR":
        k = chair & ((Q[:, 0] > 0) == (cote == "L"))
        if not k.any():
            continue
        h, u, t, n, long = _repere_main(R, cote)
        D = Q - h
        a, b, e = D @ u, D @ t, N @ n                      # le long de la main, en travers, face (dos = +1)
        ourlets[cote] = .004                               # le bord du gant, juste au sortir du poignet de chemise
        if cote in nus:
            G, r, hh = _main_nue(c, cote, k, Q, N, lum, a, b, e, long)
        else:
            G = _coton(Q)
            hh = .25 * (lib.bruit(Q, 1900, GRAINE + 9) - .5)
            r = np.full(len(C), .93)
            # les coutures : le tour des doigts (là où la face tourne), les trois nervures du dos, l'ourlet du poignet
            tour = lib.lisse(np.abs(e), .16, .05) * lib.lisse(a, long * .75, long * .95)
            G = lib.mel(G, (.42, .40, .35), tour * .55)
            hh = hh - .55 * tour
            for j in "123":
                bj = (R[f"{cote} Finger{j}"] - h) @ t
                bj = bj * (.62 + .38 * np.clip(a / long, 0, 1)) + (0 if j != "1" else -.003)
                d = np.abs(b - bj)
                sur = lib.lisse(a, long * .44, long * .52) * lib.lisse(a, long * .99, long * .91) * (e > .25)
                G = lib.mel(G, (.48, .46, .41), lib.lisse(d, .0022, .0010) * sur * .4)
                hh = hh + (1.1 * lib.lisse(d, .0022, .0004) - .5 * lib.lisse(np.abs(d - .0026), .0012, .0002)) * sur
            bord = a - ourlets[cote]
            G = lib.mel(G, (.45, .43, .38), lib.lisse(np.abs(bord - .0085), .0012, .0003) * .6)
            hh = hh + .8 * lib.lisse(bord, .0085, .0060) - .5 * lib.lisse(np.abs(bord - .0085), .0012, .0002)
            point = lib.lisse(np.abs(((a * 420) % 1) - .5), .30, .12)                # points de couture
            hh = hh - .35 * tour * point
            plat = np.where(k, .9, plat)
        C = np.where(k[:, None], G, C)
        rug = np.where(k, r, rug)
        haut = np.where(k, hh, haut)
    C += (lib.bruit(Q, 700, GRAINE + 77) - .5)[:, None] * .022
    nom = c.nom
    out = src.copy().reshape(-1, 4)
    out[idx, :3] = np.clip(C, 0, 1)
    fc = lib.ecrire(lib.COMMUN / f"{nom}_tenue.jpg", out.reshape(T, T, 4), 94)
    r = np.full((T * T, 4), 1.0)
    r[:, :3] = .85
    r[idx, :3] = np.clip(rug, .04, 1)[:, None]
    fr = lib.ecrire(lib.COMMUN / f"{nom}_tenue_r.jpg", r.reshape(T, T, 4))
    fn = _normales(c.tex[i].get("normale"), idx, haut, plat, T, f"{nom}_tenue_n")
    me.materials[i] = lib.matiere(f"{nom}_tenue", fc, rug=.85, normale=fn, rugosite=fr, spec=.25)
    return dans, ourlets, blancs | dans


def _main_nue(c, cote, k, Q, N, lum, a, b, e, long):
    """Ce que seize jours dans le fleuve ont laissé d'une main : grise, la peau partie par endroits, le reste collé à l'os. Terne, rien de mouillé."""
    R = c.R
    h, u, t, n, _l = _repere_main(R, cote)
    g = GRAINE + 20
    f = np.clip(lum / max(1e-3, float(np.median(lum[k]))), .5, 1.2)
    G = f[:, None] * np.array((.35, .36, .33))
    G = lib.mel(G, (.22, .24, .25), lib.lisse(lib.fbm(Q, 45, g), .44, .70) * .50)
    G = lib.mel(G, (.34, .31, .22), lib.lisse(lib.fbm(Q, 28, g + 1), .52, .74) * .40)
    haut = np.zeros(len(Q))
    # collée à l'os : sur le dos, les quatre os de la main en crête, les creux entre eux plus sombres ; les jointures pâles
    dos = lib.lisse(e, .1, .45) * lib.lisse(a, long * .12, long * .35) * lib.lisse(a, long * 1.04, long * .92)
    crete = np.zeros(len(Q))
    for j in "1234":
        bj = (R[f"{cote} Finger{j}"] - h) @ t * (.50 + .50 * np.clip(a / long, 0, 1))
        crete = np.maximum(crete, lib.lisse(np.abs(b - bj), .0065, .0012))
    G = lib.mel(G, (.43, .42, .38), crete * dos * .35)
    G = G * (1 - .30 * (1 - crete) * dos)[:, None]
    haut += dos * (1.1 * crete - .7 * (1 - crete))
    for j in "01234":
        for ph in ("", "1", "2"):
            d = np.linalg.norm(Q - R[f"{cote} Finger{j}{ph}"], axis=1)
            G = lib.mel(G, (.47, .45, .40), lib.lisse(d, .013, .006) * (e > -.2) * .40)
    # la peau partie par endroits : peu de plaques, d'un ton proche, le bord fondu et à peine relevé (un trait net fait un puzzle)
    gauchi = Q + .006 * np.stack([lib.fbm(Q, 120, g + 5), lib.fbm(Q, 120, g + 6), lib.fbm(Q, 120, g + 7)], 1)
    champ = lib.fbm(gauchi, 42, g + 8, 5)
    plaque = lib.lisse(champ, .600, .640)
    bord = lib.lisse(champ, .560, .600) * (1 - plaque)
    dessous = np.array((.385, .345, .275)) * (.84 + .32 * lib.fbm(Q, 260, g + 9))[:, None]
    dessous = lib.mel(dessous, (.27, .22, .18), lib.lisse(lib.fbm(Q, 120, g + 10), .48, .70) * .55)
    G = lib.mel(G, dessous, plaque * .85)
    G = lib.mel(G, (.42, .41, .37), bord * .35)
    G = lib.mel(G, (.19, .175, .155), lib.lisse(np.abs(champ - .606), .016, .001) * .45)
    haut += -.45 * plaque + .22 * bord
    # le grain : la peau fripée par l'eau, des rides en travers aux jointures, de fines craquelures sèches
    fente, _c = lib.craquelures(Q * (1, 1, 1), 620, g + 12)
    grain = lib.lisse(fente, .16, .02)
    ride = 1 - np.abs(2 * lib.fbm(np.column_stack([a, b * .28, 0 * a]), 260, g + 13, 3) - 1)
    joint = np.zeros(len(Q))
    for j in "01234":
        for ph in ("", "1", "2"):
            joint = np.maximum(joint, lib.lisse(np.linalg.norm(Q - R[f"{cote} Finger{j}{ph}"], axis=1), .017, .008))
    ride = lib.lisse(ride, .80, .97) * (.35 + .65 * joint)
    G = G * (1 - .16 * grain - .26 * ride)[:, None]
    haut += -.10 * grain - .34 * ride
    G = lib.mel(G, (.17, .16, .16), lib.lisse(a, long * 1.5, long * 1.95) * .45)          # le bout des doigts
    haut += .35 * (lib.fbm(Q, 420, g + 11) - .5)
    return G, np.where(plaque > .5, .88, .74), haut


def _peindre_tete(c):
    """La tête sous le linge : la peau grise et terne d'un noyé enterré depuis dix semaines, les cheveux gris."""
    tenue = c._tenue
    c._tenue = lambda *a, **k: None                       # la tenue a sa propre peinture
    try:
        c.peindre("mort", graine=GRAINE)
    finally:
        c._tenue = tenue
    me = c.ob.data
    for i in c.idx["peau"]:
        d = lib.MATIERES[me.materials[i].name]
        a = lib.lire(d["couleur"])
        gris = a[..., :3] @ (.3, .55, .15)
        a[..., :3] = (a[..., :3] * .42 + gris[..., None] * (.58 * np.array((.97, 1.0, .95)))) * .86 + .015
        lib.ecrire(d["couleur"], a, 94)
        r = lib.lire(d["rugosite"])
        r[..., :3] = np.clip(r[..., :3] + .26, 0, .9)
        lib.ecrire(d["rugosite"], r)
        for img in bpy.data.images:
            if img.filepath and bpy.path.abspath(img.filepath) in (d["couleur"], d["rugosite"]):
                img.reload()
        d["spec"] = .22
        me.materials[i].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .22


# ------------------------------------------------------------------ maillage
def _oter_faces(ob, masque):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f, k in zip(bm.faces, masque) if k], context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()


def _boucher(ob, centre, rayon, pousse):
    """Ferme en dôme les bords ouverts à moins de `rayon` de `centre` (la manche coupée au coude) ; `pousse` : flèche du dôme."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv = bm.loops.layers.uv.active
    c0 = V(centre)
    bords = [e for e in bm.edges if e.is_boundary and ((e.verts[0].co + e.verts[1].co) / 2 - c0).length < rayon]
    if bords:
        milieu = sum((e.verts[0].co + e.verts[1].co for e in bords), V()) / (2 * len(bords))
        sommet = bm.verts.new(milieu + V(pousse))
        pont = {}
        for e in bords:
            for v in e.verts:
                if v not in pont:
                    pont[v] = bm.verts.new(v.co.lerp(milieu, .5) + V(pousse) * .72)
        for e in bords:
            f = e.link_faces[0]
            l = next(l for l in f.loops if l.edge == e)
            a, b = l.vert, l.link_loop_next.vert              # la face voisine parcourt a -> b : le dôme, b -> a
            uva, uvb = l[uv].uv.copy(), l.link_loop_next[uv].uv.copy()
            for quad in ((b, a, pont[a], pont[b]), (pont[b], pont[a], sommet)):
                n = bm.faces.new(quad)
                n.material_index, n.smooth = f.material_index, True
                for ll in n.loops:
                    ll[uv].uv = uvb if ll.vert in (b, pont[b]) else uva if ll.vert in (a, pont[a]) else (uva + uvb) / 2
    bm.normal_update()
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return len(bords)


# ------------------------------------------------------------------ le mort
class Mort:
    """Le passant peint, posé, figé et couché dans le repère du tombeau. `variante` : « corps », « gant » ou « nu »."""

    def __init__(self, variante="corps"):
        self.variante = variante
        self.habits = []                                      # les pièces rapportées sur lui (_vetir, _cravate) : le linge se pose dessus
        nu = variante == "nu"
        c = self.c = corps.Corps(QUI, tete="Walter", cheveux="Hair_S_SideSweptFringe", teinte=(.50, .49, .47), nom="royal_nu" if nu else "royal", cle=CLE)
        ob, me, R = c.ob, c.ob.data, c.R
        self.w_bras = _poids(ob, lambda n: n in ("L Forearm", "L Hand") or n.startswith("L Finger"))        # ce qui part avec l'avant-bras
        self.w_jambes = _poids(ob, lambda n: n[2:] in ("Thigh", "Calf"))
        # le tronc : ce qui n'est ni membre, ni cou, ni tête (des sommets de la veste n'ont pas les poids attendus)
        self.w_tronc = 1 - _poids(ob, lambda n: n not in ("Pelvis", "Spine", "Spine1", "Spine2", "root"))
        self.w_tronc[np.array([not v.groups for v in me.vertices])] = 1.0
        self.w_main = {k: _poids(ob, lambda n, k=k: n == f"{k} Hand" or n.startswith(f"{k} Finger")) for k in "LR"}
        self.role = np.zeros(len(me.polygons), int)           # 0 tenue, 1 peau, 2 le reste de la tête
        for p in me.polygons:
            self.role[p.index] = 0 if p.material_index in c.idx["tenue"] else 1 if p.material_index in c.idx["peau"] else 2
        if variante == "corps":
            _peindre_tete(c)
        self.rouges, self.ourlets, self.chemise = _peindre_tenue(c, nus=("L",) if nu else ())
        self._poser()
        self._coucher()
        self.buste = _Buste(self) if variante == "corps" else None
        self._lisser()
        if self.buste:
            self._rentrer()

    # la pose se règle debout, par des cibles données dans le repère du tombeau
    def _poser(self):
        c = self.c
        c.poser(None, visage=dict(clin=(.97, .97), machoire=0.0))
        dos = float(np.percentile(c.repos[self.w_tronc > .6][:, 1], 99.3))
        tz = FOND + .008 + dos                               # le dos repose sur le fond
        for cote, s in (("L", 1), ("R", -1)):                # les épaules remontent dans la caisse étroite
            c.tourner(f"{cote} Clavicle", "y", -s * 18)
        # la tête creuse l'oreiller : la nuque se renverse jusqu'à ce que le centre du crâne soit à la hauteur du plan
        tete = c.rig.pose.bones["Bip01 Head"]
        S = c.repos[[i for i in c._sommets("peau") if c.repos[i][2] > c.R["Head"][2] + .035]]
        crane = tete.bone.matrix_local.inverted() @ V((S.min(0) + S.max(0)) / 2)
        c.tourner("Head", "x", 4)                             # le menton ne pointe pas trop
        for _ in range(5):
            ecart = (tete.matrix @ crane).y - (tz - (TETE.z + .006))
            c.tourner("Neck", "x", math.degrees(ecart / .17) * .9)
        c.tourner("Head", "z", -10)                           # un peu tournée vers sa droite : l'arrière de l'oreille gauche se dégage
        coudes = {}
        for cote, s in (("L", 1), ("R", -1)):                # le haut des bras le long des flancs, les coudes aux points du plan
            e = c.os(f"{cote} UpperArm")
            L = (c.os(f"{cote} Forearm") - e).length
            dx = -s * abs(COUDE.x) - (-e.x)
            dz = COUDE.z - (tz - e.y)
            d = V((dx, math.sqrt(max(L * L - dx * dx - dz * dz, 1e-6)), dz))
            c.viser(f"{cote} UpperArm", f"{cote} Forearm", e + _debout(d))
            coudes[cote] = c.os(f"{cote} Forearm")
        self.M = Matrix.Translation((0, COUDE.y + coudes["L"].z, tz)) @ COUCHE
        Mi = self.M.inverted()
        # les mains croisées sur le ventre : la gauche dessous, à plat ; la droite dessus, un peu de biais, les doigts retombés
        cibles = {"L": (V((-.018, 1.075, 1.290)), V((.985, .075, -.10)), V((0, 0, -1)), 5),
                  "R": (V((.050, 1.115, 1.322)), V((-.93, .30, -.17)), V((0, -.26, -.97)), 13)}
        for cote, (poignet, doigts, paume, plie) in cibles.items():
            c.viser(f"{cote} Forearm", f"{cote} Hand", Mi @ poignet)
            self._vriller(cote, _debout(paume))
            c.main(cote, _debout(doigts), _debout(paume))
            c.doigts(cote, plie, pouce=.5)
        if self.variante != "corps":                          # annulaire et auriculaire : ramassés à leur racine
            for f in "34":
                c.rig.pose.bones[f"Bip01 L Finger{f}"].scale = (.03, .03, .03)
        for cote, s in (("L", 1), ("R", -1)):                # les pieds retombent en dehors
            c.tourner(f"{cote} Thigh", "z", s * 24)
            a = math.radians(s * 24)
            c.tourner(f"{cote} Foot", (math.cos(a), math.sin(a), 0), 24)
        bpy.context.view_layer.update()

    def _vriller(self, cote, paume, part=.8):
        """Tourne l'avant-bras sur lui-même pour que la paume regarde déjà à peu près où il faut : le poignet se tord moins."""
        c = self.c
        f, h = c.os(f"{cote} Forearm"), c.os(f"{cote} Hand")
        axe = (h - f).normalized()
        u = (c.os(f"{cote} Finger2") - h).normalized()
        t = (c.os(f"{cote} Finger1") - c.os(f"{cote} Finger4")).normalized()
        n = u.cross(t).normalized() * (1 if cote == "L" else -1)
        n = (n - axe * n.dot(axe)).normalized()
        p = (paume - axe * paume.dot(axe)).normalized()
        ang = math.degrees(math.atan2(n.cross(p).dot(axe), n.dot(p)))
        c.tourner(f"{cote} Forearm", tuple(axe), ang * part)

    def _coucher(self):
        c = self.c
        ob = self.ob = c.figer(au_sol=False, centre=None)
        lib.transformer([ob], self.M)
        self.pts = {k: self.M @ v for k, v in c.points.items()}
        co = _coords(ob)
        z0 = FOND + .006
        # un homme maigre dans un costume trop grand : le tissu s'affaisse sur le ventre et la poitrine
        p = self.pts
        k = (self.w_tronc > .5) & (np.abs(co[:, 0]) < .10) & (np.abs(co[:, 1] - 1.10) < .08)
        ventre = float(co[k, 2].max())
        print(f"[dur] royal : ventre, {int(k.sum())} sommets, z {co[k, 2].min():.3f} .. {ventre:.3f} ; poids du plus haut sommet du corps : {self.w_tronc[int(np.argmax(co[:, 2]))]:.2f}", flush=True)
        kb = float(np.clip((1.266 - z0) / (ventre - z0), .35, 1.0))
        ys = [p["Neck"].y, p["Spine2"].y, p["Spine1"].y, p["Spine"].y, p["Pelvis"].y, p["Pelvis"].y + .30]
        ks = [.92, min(.80, kb + .22), kb + .08, kb, min(.86, kb + .10), .86]
        kk = np.interp(co[:, 1], ys, ks)
        w = np.clip(self.w_tronc + self.w_jambes, 0, 1)       # le même écrasement pour la veste et pour le pantalon qu'elle couvre : sinon l'un traverse l'autre
        co[:, 2] = z0 + (co[:, 2] - z0) * (1 - w * (1 - kk))
        co[:, 2] = np.maximum(co[:, 2], z0 + .004 * lib.lisse(co[:, 2], z0 - .03, z0 + .01))                 # rien sous le fond
        d = np.abs(co[:, 0]) - (MUR - .02)                      # ni dans les flancs : ce qui dépasse s'écrase contre eux
        co[:, 0] = np.where(d > 0, np.sign(co[:, 0]) * (MUR - .02 + .02 * (1 - np.exp(-d / .02))), co[:, 0])
        _pose_coords(ob, co)
        no = np.empty(len(co) * 3, np.float32)
        ob.data.vertices.foreach_get("normal", no)
        no = no.reshape(-1, 3).astype(np.float64)
        me = ob.data
        self.arbre_main = {}
        for cote in "LR":
            w = self.w_main[cote]
            if cote == "L" and self.variante == "nu":
                co = co - no * (.0011 * lib.lisse(w, .4, .9))[:, None]          # la main nue : la peau collée à l'os
            else:
                co = co + no * (.0010 * lib.lisse(w, .6, .95))[:, None]          # l'épaisseur du coton
            f = [list(p.vertices) for p in me.polygons if all(w[v] > .4 for v in p.vertices)]
            self.arbre_main[cote] = BVHTree.FromPolygons([V(x) for x in co], f)
        _pose_coords(ob, co)
        self.co = co
        self.ventre = (ventre, kb)
        # derrière l'oreille gauche : le pavillon est ce qui dépasse le plus au repos ; le trou est sur l'os, juste en arrière
        S = np.array(c._sommets("peau"))
        R = c.repos[S]
        pav = R[R[:, 0] > R[:, 0].max() - .012]
        y, z = pav[:, 1].max() + .014, pav[:, 2].mean() - .010
        k = (np.abs(R[:, 1] - y) < .008) & (np.abs(R[:, 2] - z) < .008) & (R[:, 0] > .03)
        i = int(S[k][np.argmax(R[k, 0])])
        self.trou0 = (V(co[i]), V(no[i]), i)
        f = [list(p.vertices) for p in me.polygons if self.role[p.index] == 1]
        self.arbre_peau = BVHTree.FromPolygons([V(x) for x in co], f)

    def _lisser(self, niveaux=2):
        """La tenue du passant a de grosses facettes : soudée puis subdivisée, elle tient le gros plan. Ce qui sert ensuite (poids du bras,
        arbres des mains) est relu sur le nouveau maillage ; `co` reste celui d'avant (il sert à viser la peau du visage)."""
        ob = self.ob
        me = ob.data
        for nom, w in (("w_bras", self.w_bras), ("w_mL", self.w_main["L"]), ("w_mR", self.w_main["R"])):
            me.attributes.new(nom, "FLOAT", "POINT").data.foreach_set("value", w.astype(np.float32))
        me.attributes.new("rouge", "FLOAT", "POINT")
        q = np.zeros(len(me.vertices), np.float32)
        q[np.abs(self.c.repos[:, 0]) < .19] = 1                # le tronc, à la pose de repos : les bras y sont écartés
        me.attributes.new("tronc", "FLOAT", "POINT").data.foreach_set("value", q)
        tenue = ob.copy()
        tenue.data = me.copy()
        bpy.context.scene.collection.objects.link(tenue)
        _oter_faces(tenue, self.role != 0)
        _oter_faces(ob, self.role == 0)
        bm = bmesh.new()
        bm.from_mesh(tenue.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        bm.to_mesh(tenue.data)
        bm.free()
        tenue.vertex_groups.clear()
        tenue.modifiers.clear()
        sub = tenue.modifiers.new("lisse", "SUBSURF")
        sub.levels = sub.render_levels = niveaux
        sub.boundary_smooth = "PRESERVE_CORNERS"
        dg = bpy.context.evaluated_depsgraph_get()
        lisse = bpy.data.meshes.new_from_object(tenue.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
        tenue.modifiers.clear()
        tenue.data = lisse
        lisse.shade_smooth()
        P = _coords(tenue)
        no = np.empty(len(P) * 3, np.float32)
        lisse.vertices.foreach_get("normal", no)
        no = no.reshape(-1, 3).astype(np.float64)
        lire = lambda n: self._attribut(lisse, n)
        main = np.maximum(lire("w_mL"), lire("w_mR"))
        manche = (1 - lire("tronc")) * lib.lisse(main, .30, .05) * lib.lisse(P[:, 1], 1.35, 1.25)
        pli = 0
        for cote in "LR":                                     # l'étoffe se casse au coude, en travers du bras
            a, b, c = (np.array(self.pts[f"{cote} {k}"]) for k in ("UpperArm", "Forearm", "Hand"))
            t1, t2 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b)
            D = P - b
            s = np.where(D @ t1 < 0, D @ t1, np.clip(D @ t2, 0, None))
            pres = np.exp(-(s / .085) ** 2) * (np.linalg.norm(D - s[:, None] * np.where((s < 0)[:, None], t1, t2), axis=1) < .12)
            Q = np.column_stack([s, P[:, 2] * .35 + P[:, 0] * .2, np.zeros(len(P)) + (cote == "R")])
            onde = 1 - np.abs(2 * lib.fbm(Q, 21, GRAINE + 91, 3) - 1)
            pli = pli + pres * (onde - .75) * .020
        pli = pli + .010 * (lib.fbm(P * (1, .7, 1), 15, GRAINE + 92, 3) - .5)
        _pose_coords(tenue, P + no * (pli * manche)[:, None])
        bpy.ops.object.select_all(action="DESELECT")
        tenue.select_set(True)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
        me = ob.data
        self.w_bras = self._attribut(me, "w_bras")
        self.tronc = self._attribut(me, "tronc")
        self.role = np.array([0 if p.material_index in self.c.idx["tenue"] else 1 if p.material_index in self.c.idx["peau"] else 2 for p in me.polygons])
        sommets = [V(x) for x in _coords(ob)]
        for cote in "LR":
            w = self._attribut(me, f"w_m{cote}")
            self.arbre_main[cote] = BVHTree.FromPolygons(sommets, [list(p.vertices) for p in me.polygons if all(w[v] > .4 for v in p.vertices)])
        for nom in ("w_mL", "w_mR", "rouge"):
            me.attributes.remove(me.attributes[nom])
        print(f"[dur] royal : tenue lissée, {len(me.polygons)} faces en tout", flush=True)

    @staticmethod
    def _attribut(me, nom):
        a = np.zeros(len(me.vertices), np.float32)
        me.attributes[nom].data.foreach_get("value", a)
        return a.astype(np.float64)

    def _rentrer(self):
        """Ce que les nappes neuves recouvrent s'abaisse dessous : plus rien de l'ancien devant ne peut les percer ; le cou non plus."""
        ob, b = self.ob, self.buste
        P = _coords(ob)
        tenue = np.zeros(len(P), bool)
        for p, r in zip(ob.data.polygons, self.role):
            if r == 0:
                tenue[list(p.vertices)] = True
        x, y, z = P.T
        lim = b.z(x, y) - .0125
        k = lib.lisse(np.abs(x), b.flanc(y) - .026, b.flanc(y) - .008)
        k = np.maximum(k, lib.lisse(y, 1.335, 1.350))
        P[:, 2] = np.where(tenue & (self.tronc > .5) & (y > .56) & (z > lim), z * k + lim * (1 - k), z)
        col = tenue & (self.tronc > .5) & (y < .602) & (np.abs(x) < .14)      # ce qui reste de l'ancien col, derrière la nuque
        P[:, 2] = np.where(col, np.minimum(P[:, 2], FOND + .020), P[:, 2])
        cou = ~tenue & (y > .612)
        P[:, 2] = np.where(cou, np.minimum(P[:, 2], b.z(x, y) - .012), P[:, 2])
        _pose_coords(ob, P)

    def main(self, cote):
        """Repère de la main posée : poignet, axe des doigts, travers (de l'auriculaire vers l'index), dos, longueur jusqu'aux jointures."""
        p = self.pts
        h = p[f"{cote} Hand"]
        u = p[f"{cote} Finger2"] - h
        long = u.length
        u = u.normalized()
        t = p[f"{cote} Finger1"] - p[f"{cote} Finger4"]
        t = (t - u * t.dot(u)).normalized()
        n = u.cross(t) * (-1 if cote == "L" else 1)
        return h, u, t, n, long

    def tete(self):
        """Centre du crâne : milieu de la boîte de la peau au-dessus de la nuque."""
        c = self.c
        S = [i for i in c._sommets("peau") if c.repos[i][2] > c.R["Head"][2] + .035]
        a = self.co[S]
        return V((a.min(0) + a.max(0)) / 2)

    def separer(self, bras):
        """Ne garde que l'avant-bras gauche (bras = vrai) ou que le reste. La manche est coupée net au pli du coude, un centimètre de recouvrement
        de chaque côté (l'avant-bras passe dessous) : ni fente ni dents de scie quand le bras est posé ; elle est fermée par un dôme."""
        ob = self.ob
        a, e, h = (self.pts[f"L {k}"] for k in ("UpperArm", "Forearm", "Hand"))
        n = ((e - a).normalized() + (h - e).normalized()).normalized()
        o = e + n * (-.010 if bras else .010)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        w, tr = bm.verts.layers.float["w_bras"], bm.verts.layers.float["tronc"]
        tenue = set(self.c.idx["tenue"])
        pres = [f for f in bm.faces if f.material_index in tenue and any((v.co - e).length < .125 for v in f.verts) and max(v[tr] for v in f.verts) < .5 and f.verts[0].co.x < -.10]
        geom = list({v for f in pres for v in f.verts}) + list({x for f in pres for x in f.edges}) + pres
        r = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=o, plane_no=n, dist=1e-5)
        pres = {f for f in r["geom"] if isinstance(f, bmesh.types.BMFace)}
        oter = []
        for f in bm.faces:
            du_bras = (f.calc_center_median() - o).dot(n) > 0 if f in pres and all((v.co - e).length < .14 for v in f.verts) else min(v[w] for v in f.verts) >= .5
            if du_bras != bras:
                oter.append(f)
        bmesh.ops.delete(bm, geom=oter, context="FACES")
        if bras:                                              # sous l'autre manche, un rien plus étroit
            for v in bm.verts:
                d = (v.co - o).dot(n)
                if d < .030 and (v.co - e).length < .125:
                    q = v.co - e
                    axe = q - (h - e).normalized() * q.dot((h - e).normalized())
                    v.co -= axe.normalized() * .0012 * (1 - max(0.0, d) / .030)
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.update()
        for nom in ("w_bras", "tronc"):
            ob.data.attributes.remove(ob.data.attributes[nom])
        axe = (h - e).normalized()
        return _boucher(ob, e, .13, axe * (-.030 if bras else .034))


def _lumieres(vise, force=1.0):
    v = V(vise)
    return [(v + V((-.75, -.55, 1.05)), 26 * force, CHAUD, .22), (v + V((.9, .7, 1.2)), 9 * force, FROID, .7)]


def corps_seul():
    m = Mort("corps")
    n = m.separer(False)
    t = m.tete()
    p = m.pts
    print(f"[dur] royal : coude gauche {tuple(round(x, 3) for x in p['L Forearm'])} (plan {plan.COUDE}), coude droit {tuple(round(x, 3) for x in p['R Forearm'])}", flush=True)
    print(f"[dur] royal : poignets G {tuple(round(x, 3) for x in p['L Hand'])} D {tuple(round(x, 3) for x in p['R Hand'])} ; tête {tuple(round(x, 3) for x in t)} (plan {plan.TETE})", flush=True)
    co = _coords(m.ob)
    print(f"[dur] royal : x {co[:, 0].min():.3f} .. {co[:, 0].max():.3f}, y {co[:, 1].min():.3f} .. {co[:, 1].max():.3f}, z {co[:, 2].min():.3f} .. {co[:, 2].max():.3f} (le plus haut en {tuple(round(float(x), 2) for x in co[np.argmax(co[:, 2])])}) ;"
          f" sous le couvercle fermé (y > {plan.COUVERCLE['y1']}) z max {co[co[:, 1] > plan.COUVERCLE['y1'], 2].max():.3f} ; ventre {m.ventre} ; bords fermés {n}", flush=True)
    try:                                                    # pour qui pose le gant noir : la hauteur du corps (sans l'avant-bras gauche) autour du point du plan
        arbre = _arbre([m.ob])
        g = V(plan.GANT_NOIR)
        h = {}
        for dx in (0, .03, .06, .09, .12, .15):
            for dy in (0, .04):
                touche = arbre.ray_cast(V((g.x + dx, g.y + dy, 3.0)), V((0, 0, -1)))[0]
                h[(round(g.x + dx, 2), round(g.y + dy, 2))] = round(touche.z, 3) if touche is not None else None
        print(f"[dur] royal : dessus du corps autour du gant noir du plan {plan.GANT_NOIR} (fond {FOND:.3f}) : {h}", flush=True)
    except Exception as e:
        print(f"[dur] royal : hauteur au gant noir non mesurée ({e})", flush=True)
    coton = _bande_coton()
    obs = [m.ob] + _vetir(m) + _trou(m) + _ourlet(m, "R", coton) + _nervures(m, "R", coton)
    _effacer_visage(m)
    trou = m.trou[0]
    meches = _degager(m.ob, m.c.idx.get("poils", []), trou, .016)
    print(f"[dur] royal : trou derrière l'oreille gauche {tuple(round(x, 3) for x in trou)}, normale {tuple(round(x, 2) for x in m.trou[1])} ; {meches} mèches", flush=True)
    vues = [((-.95, .50, 2.30), (0, .88, 1.25), 36, _lumieres((0, .9, 1.25), 1.6), ""),
            ((0, 1.26, 4.6), (0, 1.26, 1.2), 50, _lumieres((0, 1.2, 1.25), 5), "_dessus"),
            ((-.42, 1.02, 1.80), (0, 1.10, 1.29), 55, _lumieres((0, 1.1, 1.29), .7), "_mains"),
            (tuple(trou + V((-.40, .10, .16))), tuple(trou + V((.03, -.02, .01))), 70, _lumieres(trou, .5), "_tete"),
            (tuple(trou + m.trou[1] * .22 + V((0, .03, .04))), tuple(trou), 80, [(trou + m.trou[1] * .5 + V((0, -.2, .3)), 4, CHAUD, .1)], "_trou")]
    return obs, dict(vues=vues, coude=lib.ue(p["L Forearm"]), mains=lib.ue((p["L Hand"] + p["R Hand"]) / 2), tete=lib.ue(t), trou=lib.ue(trou))



# ------------------------------------------------------------------ le linge du visage
LINGE = (.42, .36)                                       # largeur (il faut cela pour retomber des deux côtés jusqu'à l'oreiller), longueur (du crâne au cou)


def _champ(arbre, xs, ys, sol, epais):
    """Hauteur de ce qu'il y a sous chaque point de la grille (rayons tirés d'en haut), au moins `sol`."""
    H = np.full((len(ys), len(xs)), sol)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            p = arbre.ray_cast(V((x, y, 3.0)), V((0, 0, -1)))[0]
            if p is not None:
                H[j, i] = max(sol, p.z + epais)
    return H


def _tendre(H, tours, chute):
    """Le tissu se tend entre les reliefs et retombe en pente."""
    dur = H.copy()
    for _ in range(tours):
        M = (np.roll(H, 1, 0) + np.roll(H, -1, 0) + np.roll(H, 1, 1) + np.roll(H, -1, 1)) / 4
        H = np.maximum(dur, M - chute)
    return H


class _Grille:
    """Champ de hauteur interpolé."""

    def __init__(self, xs, ys, H):
        self.x0, self.y0, self.pas, self.H = xs[0], ys[0], xs[1] - xs[0], H

    def z(self, x, y):
        H = self.H
        u = np.clip((np.asarray(x) - self.x0) / self.pas, 0, H.shape[1] - 1.001)
        v = np.clip((np.asarray(y) - self.y0) / self.pas, 0, H.shape[0] - 1.001)
        i, j = u.astype(int), v.astype(int)
        fu, fv = u - i, v - j
        return (H[j, i] * (1 - fu) + H[j, i + 1] * fu) * (1 - fv) + (H[j + 1, i] * (1 - fu) + H[j + 1, i + 1] * fu) * fv


def _deroule(g, depart, sens, longueurs):
    """Points du plan atteints en suivant la surface depuis `depart` dans la direction `sens`, aux longueurs d'étoffe données (croissantes)."""
    t = np.arange(0, float(longueurs[-1]) + .004, .001)
    x, y = depart[0] + sens[0] * t, depart[1] + sens[1] * t
    z = g.z(x, y)
    arc = np.concatenate([[0], np.cumsum(np.hypot(.001, np.diff(z)))])
    tt = np.interp(longueurs, arc, t)
    return depart[0] + sens[0] * tt, depart[1] + sens[1] * tt


def _nappe(g, ancre, b_ancre, biais, large, long, pas=.005):
    """Positions (nb, na, 3) d'une étoffe de large × long posée sur le champ g : son milieu en largeur passe par `ancre`, à la longueur
    `b_ancre` de son bord de tête ; `biais` : angle dont elle est tournée (radians). L'étoffe ne s'étire pas : on la déroule sur le relief."""
    ea, eb = np.array((math.cos(biais), math.sin(biais))), np.array((-math.sin(biais), math.cos(biais)))
    na, nb = int(round(large / pas)) + 1, int(round(long / pas)) + 1
    a, b = np.linspace(-large / 2, large / 2, na), np.linspace(0, long, nb)
    avant, apres = b[b < b_ancre][::-1], b[b >= b_ancre]
    cx, cy = np.zeros(nb), np.zeros(nb)
    x, y = _deroule(g, ancre, -eb, b_ancre - avant)
    cx[:len(avant)], cy[:len(avant)] = x[::-1], y[::-1]
    x, y = _deroule(g, ancre, eb, apres - b_ancre)
    cx[len(avant):], cy[len(avant):] = x, y
    S = np.zeros((nb, na, 3))
    m = na // 2
    for j in range(nb):
        x, y = _deroule(g, (cx[j], cy[j]), -ea, -a[:m][::-1])
        S[j, :m, 0], S[j, :m, 1] = x[::-1], y[::-1]
        x, y = _deroule(g, (cx[j], cy[j]), ea, a[m:])
        S[j, m:, 0], S[j, m:, 1] = x, y
    S[..., 2] = g.z(S[..., 0], S[..., 1])
    return S, a, b


def _normales_nappe(S):
    da = np.gradient(S, axis=1)
    db = np.gradient(S, axis=0)
    n = np.cross(da, db)
    n /= np.linalg.norm(n, axis=2)[..., None] + 1e-12
    return n * np.sign(n[..., 2:3].mean() or 1)


def _etoffe(nom, S, mat, epais=.0009, echelle=None):
    """Maillage d'une étoffe (grille de positions) à deux faces : le dessous se voit quand on la soulève. echelle : UV en mètres / echelle."""
    nb, na = S.shape[:2]
    n = _normales_nappe(S)
    haut, bas = S.reshape(-1, 3), (S - n * epais).reshape(-1, 3)
    u, v = np.meshgrid(np.linspace(0, 1, na), np.linspace(0, 1, nb))
    if echelle:
        u, v = (S[..., 0] - S[..., 0].mean()) / echelle, (S[..., 1] - S[..., 1].min()) / echelle
    uv = np.stack([u.ravel(), v.ravel()], 1)
    N = na * nb
    faces = []
    for j in range(nb - 1):
        for i in range(na - 1):
            q = j * na + i
            faces.append((q, q + 1, q + na + 1, q + na))
            faces.append((N + q, N + q + na, N + q + na + 1, N + q + 1))
    bord = [j * na for j in range(nb)] + [(nb - 1) * na + i for i in range(1, na)] + [j * na + na - 1 for j in range(nb - 2, -1, -1)] + list(range(na - 2, 0, -1))
    for k, q in enumerate(bord):
        r = bord[(k + 1) % len(bord)]
        faces.append((q, N + q, N + r, r))
    ob = lib.objet(nom, np.vstack([haut, bas]), faces, mat, np.vstack([uv, uv]))
    if ob.data.polygons[0].normal.z < 0:
        ob.data.flip_normals()
    return ob


# ------------------------------------------------------------------ le devant de la tenue : veste, chemise, col
class _Buste:
    """Le moule du buste : hauteur de la veste en chaque point (x, y), relevée sur le tronc du passant, rendue symétrique et lisse, puis plissée.
    Toutes les nappes du devant (chemise, pans, revers, col, cravate) se posent sur lui, à quelques millimètres les unes des autres."""

    def __init__(self, m):
        co, Q = m.co, m.c.repos
        f = [list(p.vertices) for p in m.ob.data.polygons if m.role[p.index] == 0 and not m.rouges[p.index] and np.abs(Q[list(p.vertices), 0]).max() < .20]
        xs, ys = np.linspace(-.24, .24, 121), np.arange(.56, 1.44, .004)
        H = _champ(BVHTree.FromPolygons([V(x) for x in co], f), xs, ys, FOND, 0)
        X, Y = np.meshgrid(xs, ys)
        H[H < FOND + .006] = np.nan
        H[(np.abs(X) < .10) & (Y < 1.0) & ((H < 1.25) | (Y < .665))] = np.nan       # l'échancrure et le col : à refaire
        G = H[:, ::-1]
        H = np.where(np.isnan(H), G, np.where(np.isnan(G), H, (H + G) / 2))
        vide = np.isnan(H)
        H[vide & (np.abs(X) > .11)] = FOND + .05
        vide &= np.abs(X) <= .11
        H[vide] = 1.285
        for _ in range(600):
            B = np.pad(H, 1, mode="edge")
            H[vide] = ((B[:-2, 1:-1] + B[2:, 1:-1] + B[1:-1, :-2] + B[1:-1, 2:]) / 4)[vide]
        B = np.pad(H, 3, mode="edge")
        ny, nx = H.shape
        H = np.median([B[a:a + ny, b:b + nx] for a in range(7) for b in range(7)], 0)          # les revers d'origine s'effacent
        H = decor.flou(np.pad(H, 14, mode="edge"), 3.4)[14:-14, 14:-14]
        self.nu = _Grille(xs, ys, H)                           # sans plis
        self.g = _Grille(xs, ys, H + self._plis(X, Y))
        print("[dur] royal : moule du buste, z au milieu " + ", ".join(f"y {y:.2f} : {float(self.nu.z(0, y)):.3f}" for y in (.62, .70, .80, .90, 1.0, 1.1, 1.2)), flush=True)

    @staticmethod
    def _plis(X, Y):
        """Un costume trop grand, trempé puis séché sur place : il tire vers son seul bouton, s'affaisse, et garde des cassures."""
        P = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
        dx, dy = P[:, 0], P[:, 1] - BOUTON[1]
        r, th = np.hypot(dx, dy), np.arctan2(dy, np.abs(dx) + 1e-9)
        n = lambda Q, f, g, o=3: lib.fbm(Q, f, GRAINE + g, o) - .5
        tire = n(np.column_stack([th * 1.0, r * .8, np.sign(dx) * 3.0]), 4.2, 101, 2) * lib.lisse(r, .34, .10) * lib.lisse(r, .015, .07) * .034
        mou = n(P * (1.0, .55, 1), 10, 102, 2) * .024
        casse = (1 - np.abs(2 * lib.fbm(P * (1, .8, 1), 13, GRAINE + 103, 2) - 1)) ** 5 * .0066
        fin = n(P, 34, 104, 2) * .0042
        bas = lib.lisse(P[:, 1], .60, .72)                  # près du cou, rien ne tire
        return ((tire + mou + casse - .0015) * bas + fin * (.4 + .6 * bas)).reshape(X.shape)

    def z(self, x, y):
        return self.g.z(x, y)

    @staticmethod
    def flanc(y):
        """|x| où s'arrêtent les nappes : la couture de l'emmanchure, puis le flanc, sous le bras."""
        return np.interp(y, (.56, .62, .70, .78, .84, 1.40), (.186, .182, .170, .165, .174, .178))


BOUTON = (.0, 1.000)                                     # le seul bouton fermé


def _ligne(y):
    """La pliure du revers (|x| pour y donné), du cou jusqu'au bouton : une droite un peu bombée ; négative sous la croisure."""
    f = lambda q: np.interp(q, (.56, .605, .672, .80, .90, .96, .99, 1.5), (.070, .066, .058, .035, .009, -.010, -.018, -.018))
    return (f(y - .024) + f(y - .012) + f(y) + f(y + .012) + f(y + .024)) / 5


def _bord(y):
    """Le bord du pan : la pliure, la croisure, puis l'arrondi qui s'ouvre vers le bas de la veste."""
    return _ligne(y) + .115 * (np.clip(np.asarray(y) - 1.10, 0, None) / .26) ** 1.9


def _piece(nom, S, mat, uv, epais=.0022):
    """Une pièce de drap : la nappe et son bord retourné (le dessous ne se voit pas). S (nb, na, 3), uv (nb, na, 2)."""
    nb, na = S.shape[:2]
    n = _normales_nappe(S)
    if n[..., 2].mean() < 0:
        n = -n
    N = na * nb
    faces = [(j * na + i, j * na + i + 1, (j + 1) * na + i + 1, (j + 1) * na + i) for j in range(nb - 1) for i in range(na - 1)]
    tour = [i for i in range(na)] + [j * na + na - 1 for j in range(1, nb)] + [(nb - 1) * na + i for i in range(na - 2, -1, -1)] + [j * na for j in range(nb - 2, 0, -1)]
    P, U, M = S.reshape(-1, 3), uv.reshape(-1, 2), n.reshape(-1, 3)
    m = len(tour)
    faces += [(tour[(k + 1) % m], tour[k], N + k, N + (k + 1) % m) for k in range(m)]
    ob = lib.objet(nom, np.vstack([P, P[tour] - M[tour] * epais]), faces, mat, np.vstack([U, U[tour]]))
    if ob.data.polygons[(nb // 2) * (na - 1) + na // 2].normal.z < 0:
        ob.data.flip_normals()
    return ob


def _laine():
    """Le drap bleu nuit du devant, d'un seul tenant (0,76 m) : sergé fin, auréoles laissées par l'eau, un peu de poussière."""
    bleu = tuple(BLEU)

    def f(P):
        n = len(P)
        C = np.tile(bleu, (n, 1)) * (.86 + .28 * lib.fbm(P, 70, 311))[:, None] * (.90 + .20 * lib.bruit(P, 1500, 312))[:, None]
        serge = np.sin((P[:, 0] + P[:, 1]) / .0016 * math.tau)
        C = C * (1 + .07 * serge)[:, None]
        eau = lib.fbm(P, 5.5, 313, 5)
        C = lib.mel(C, (.115, .120, .135), lib.lisse(eau, .50, .56) * .16)
        C = lib.mel(C, (.165, .168, .172), lib.lisse(np.abs(eau - .50), .016, .002) * .16 * lib.lisse(lib.fbm(P, 8, 314), .35, .6))        # le bord de l'auréole
        C = lib.mel(C, (.150, .152, .155), lib.lisse(lib.fbm(P, 210, 315, 3), .55, .85) * .16 * lib.lisse(lib.fbm(P, 7, 316), .40, .65))
        fin = 1 - np.abs(2 * lib.fbm(P, 46, 317, 3) - 1)
        C = C * (.90 + .14 * fin)[:, None]
        return C, .86 + .10 * lib.fbm(P, 60, 318), .85 * fin ** 3 + .30 * lib.fbm(P, 160, 319, 3) + .035 * serge
    return decor.peindre("laine", .76, .76, 2048, f, cle=repr(bleu), rug=.9, spec=.18)


def _uv_laine(S):
    return np.stack([(S[..., 0] + .38) / .76, (S[..., 1] - .605) / .76], -1)


def _coton_chemise():
    """Le coton de la chemise, 0,32 x 0,64 m à partir de (-0,16 ; 0,56) : jauni, taché d'eau, froissé ; la patte de boutonnage est piquée."""
    blanc = tuple(BLANC)

    def f(P):
        n = len(P)
        x = P[:, 0] - .16
        C = np.tile(blanc, (n, 1)) * (.94 + .10 * lib.fbm(P, 60, 331))[:, None] * (.97 + .06 * lib.bruit(P, 1700, 332))[:, None]
        C = lib.mel(C, (.55, .49, .36), lib.lisse(lib.fbm(P, 11, 333), .45, .75) * .38)
        eau = lib.fbm(P, 9, 334, 4)
        C = lib.mel(C, (.44, .38, .27), lib.lisse(np.abs(eau - .52), .022, .002) * .24)
        C = lib.mel(C, (.40, .38, .33), lib.lisse(lib.fbm(P, 38, 335), .60, .82) * .20)
        d = np.abs(np.abs(x) - .0135)
        point = lib.lisse(np.abs(((P[:, 1] / .0026) % 1) - .5), .38, .22)
        C = lib.mel(C, (.42, .40, .35), lib.lisse(d, .0007, .0002) * point * .8)
        fin = 1 - np.abs(2 * lib.fbm(P * (1, .7, 1), 42, 336, 3) - 1)
        C = C * (.93 + .09 * fin)[:, None]
        return C, .74 + .16 * lib.fbm(P, 40, 337), .9 * fin ** 3 + .25 * lib.fbm(P, 150, 338, 3) - .25 * lib.lisse(d, .0012, .0002)
    return decor.peindre("chemise", .32, .64, 1024, f, cle=repr(blanc), rug=.8, spec=.25)


def _uv_chemise(S):
    return np.stack([(S[..., 0] + .16) / .32, (S[..., 1] - .56) / .64], -1)


def _bouton(p, r, mat, fil):
    """Bouton à quatre trous, bordé, cousu en croix."""
    x, y, z = p
    k = r / .0100
    obs = [decor.tour("bouton", [(r, 0), (r * 1.02, .0010 * k), (r * .97, .0024 * k), (r * .86, .0028 * k), (r * .72, .0021 * k), (r * .45, .0018 * k), (0, .0018 * k)], mat, 28, (x, y, z))]
    e, h = r * .24, z + .0021 * k
    for a in (1, -1):
        obs.append(lib.tube("fil", [(x - e, y - a * e, h - .0010 * k), (x - e * .7, y - a * e * .7, h + .0003 * k), (0 + x, y, h + .0006 * k), (x + e * .7, y + a * e * .7, h + .0003 * k), (x + e, y + a * e, h - .0010 * k)], r * .062, fil, n=6))
    return obs


def _vetir(m):
    """Le devant du mort, en vraies pièces : chemise, patte, boutons, col, deux pans de veste, revers à cran, col de veste, poche. Rend les objets."""
    b = m.buste
    laine, coton = _laine(), _coton_chemise()
    obs = []
    CROISE = .0046                                          # le pan gauche passe sur le droit

    def dessus(s, t):                                       # ce que la croisure ajoute au pan de gauche (s = -1)
        return CROISE * lib.lisse(t, .050, .022) if s < 0 else 0 * t
    # la chemise
    xs, ys = np.linspace(-.115, .115, 58), np.arange(.604, 1.032, .0042)
    X, Y = np.meshgrid(xs, ys)
    P = np.stack([X.ravel() * 1.0, Y.ravel() * .22, np.zeros(X.size)], 1)
    long = (lib.fbm(P, 34, GRAINE + 111, 2).reshape(X.shape) - .5) * .0075 * lib.lisse(np.abs(X), .012, .030)

    def lin(x, y):
        return b.z(x, y) - .0062
    Z = lin(X, Y) + np.clip(long, -.0022, .0022)
    S = np.dstack([X, Y, Z])
    obs.append(_piece("chemise", S, coton, _uv_chemise(S)))
    X, Y = np.meshgrid(np.linspace(-.0165, .0165, 12), np.arange(.628, 1.03, .004))
    S = np.dstack([X, Y, lin(X, Y) + .0012])
    obs.append(_piece("patte", S, coton, _uv_chemise(S), .0014))
    nacre = lib.matiere("royal_nacre", teinte=(.42, .40, .34), rug=.35, spec=.5)
    fil = lib.matiere("royal_fil", teinte=(.30, .28, .23), rug=.9, spec=.2)
    for y in (.712, .790, .868, .946):
        obs += _bouton((.0006, y, float(lin(.0006, y)) + .0012), .0054, nacre, fil)
    X, Y = np.meshgrid(np.linspace(-.062, .062, 26), np.linspace(.594, .634, 10))      # le pied de col, fermé
    S = np.dstack([X, Y, lin(X, np.maximum(Y, .612)) + .0030 + .0050 * lib.lisse(Y, .634, .612)])
    obs.append(_piece("pied_de_col", S, coton, _uv_chemise(S) + (.31, .20), .0040))
    # le pantalon, entre les pans qui s'ouvrent : la braguette et ses deux coutures
    X, Y = np.meshgrid(np.linspace(-.125, .125, 40), np.arange(1.06, 1.362, .007))
    S = np.dstack([X, Y, b.z(X, Y) - .0062 + .0016 * lib.lisse(X, .004, .001) * lib.lisse(X, -.040, -.036)])
    obs.append(_piece("pantalon", S, laine, _uv_laine(S)[:, ::-1] + (.4, 0), .0030))
    # le col de chemise : deux pointes, cassées au cou
    for s in (1, -1):
        A, B = np.meshgrid(np.linspace(0, 1, 26), np.linspace(0, 1, 18))          # A le long du cou, B du cou vers la pointe
        nx, ny_ = .0125 + .068 * A, .628 - .024 * A ** 1.4                      # la cassure, au cou
        ex, ey = .046 + .052 * A - .004 * np.sin(A * math.pi), .716 - .062 * A + .006 * np.sin(A * math.pi)          # le bord
        x, y = nx + (ex - nx) * B, ny_ + (ey - ny_) * B
        z = lin(s * x, y) + .0030 + .0075 * (1 - B) ** 2 * (1 - .55 * A) + .0012 * B * (1 - A)
        S = np.dstack([s * x, y, z])
        obs.append(_piece("col", S, coton, _uv_chemise(S), .0020))
    # la veste
    for s in (1, -1):
        ys = np.concatenate([np.arange(.606, 1.10, .0045), np.linspace(1.10, 1.362, 46)])
        nx = 52
        S = np.zeros((len(ys), nx, 3))
        for j, y in enumerate(ys):
            xa, xb = float(_bord(y)), float(b.flanc(y))
            t = np.linspace(xa, xb, 220)
            z = b.z(s * t, np.full(220, y)) + dessus(s, t) - .010 * lib.lisse(t, xb - .015, xb)
            arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(t), np.diff(z)))])
            tt = np.interp(np.linspace(0, arc[-1], nx), arc, t)
            S[j] = np.column_stack([s * tt, np.full(nx, y), np.interp(tt, t, z)])
        obs.append(_piece("pan", S, laine, _uv_laine(S), .0030))
        # le revers : rabattu le long de la pliure, jusqu'à la couture du col ; le cran est entre les deux
        ya = .905 if s > 0 else .985
        G, Pt = np.array((float(_ligne(.672)), .672)), np.array((.129, .716))
        A0, Ct = np.array((float(_ligne(ya)) + .001, ya)), np.array((.100 if s > 0 else .098, .838))
        v = np.linspace(0, 1, 84)[:, None]
        w = v ** .92
        ext = (1 - w) ** 2 * A0 + 2 * w * (1 - w) * Ct + w ** 2 * Pt
        yy = ya + (.672 - ya) * v[:, 0]
        roul = np.column_stack([_ligne(yy), yy])
        u = np.linspace(0, 1, 24)
        u = .55 * u + .45 * u ** 2                          # plus serré près de la pliure
        XY = roul[:, None] + (ext - roul)[:, None] * u[None, :, None]
        d = np.linalg.norm(XY - roul[:, None], axis=2)
        k = lib.lisse(v, .0, .22)
        t = XY[..., 0]
        z = b.z(s * t, XY[..., 1]) + dessus(s, t) + .0008 + k * (.0026 + .0068 * np.exp(-d / .0095))
        S = np.dstack([s * t, XY[..., 1], z])
        obs.append(_piece("revers", S, laine, _uv_laine(S)[:, ::-1] * (1, -1) + (.13, .97), .0026))
        # le col de la veste
        A, B = np.meshgrid(np.linspace(0, 1, 22), np.linspace(0, 1, 26), indexing="ij")
        Qc = G + (Pt - G) * .50
        C = Qc + np.array((.0215, -.0265))
        ya_ = .672 - .068 * A[:, 0]
        nn = np.column_stack([_ligne(ya_), ya_])
        out = C + (np.array((.116, .604)) - C) * A[:, :1]
        lisere = np.where(B[0][:, None] < .62, G + (Qc - G) * (B[0][:, None] / .62), Qc + (C - Qc) * ((B[0][:, None] - .62) / .38))
        droit = G + (C - G) * B[0][:, None]
        XY = nn[:, None] + (out - nn)[:, None] * B[..., None] + (1 - A[..., None]) ** 2 * (lisere - droit)[None]
        d = np.linalg.norm(XY - nn[:, None], axis=2)
        z = b.z(s * XY[..., 0], XY[..., 1]) + .0034 + (.0068 + .004 * A) * np.exp(-d / .0105)
        S = np.dstack([s * XY[..., 0], XY[..., 1], z])
        obs.append(_piece("col_veste", S, laine, _uv_laine(S)[:, ::-1] * (1, -1) + (.31, 1.13), .0028))
    # la poche de poitrine, à sa gauche
    U, W = np.meshgrid(np.linspace(0, 1, 22), np.linspace(0, 1, 8))
    X, Y = -.157 + .080 * U, .836 + .012 * U + .024 * W
    S = np.dstack([X, Y, b.z(X, Y) + .0020])
    obs.append(_piece("poche", S, laine, _uv_laine(S) + (.05, .2), .0022))
    # le bouton et sa boutonnière
    corne = lib.matiere("royal_corne", teinte=(.012, .011, .011), rug=.32, spec=.5)
    noir = lib.matiere("royal_fil_noir", teinte=(.010, .011, .016), rug=.9, spec=.2)
    x, y = BOUTON
    z = float(b.z(x, y)) + CROISE
    obs += _bouton((x, y, z + .0008), .0105, corne, noir)
    obs.append(lib.tube("boutonniere", [(x - .012 + .003 * i, y + .0004, float(b.z(x - .012 + .003 * i, y)) + CROISE + .0002) for i in range(8)], .0009, noir, n=6))
    return obs


def _effacer_visage(m):
    """Le visage ne se voit jamais : sous l'étoffe il se retire de quelques millimètres, pour qu'aucun trait ne puisse la percer. L'arrière de
    l'oreille gauche, que le linge levé découvre, ne bouge pas."""
    P = _coords(m.ob)
    tete = np.zeros(len(P), bool)
    for p, r in zip(m.ob.data.polygons, _roles(m)):
        if r:
            tete[list(p.vertices)] = True
    c = np.array(m.tete())
    k = tete * lib.lisse(P[:, 0], c[0] - .055, c[0] - .025) * lib.lisse(P[:, 1], .62, .59) * .10
    _pose_coords(m.ob, c + (P - c) * (1 - k)[:, None])


def _roles(m):
    tenue = set(m.c.idx["tenue"])
    return [0 if p.material_index in tenue else 1 for p in m.ob.data.polygons]


def _toile_linge():
    """Mouchoir de coton fin : blanc, les deux plis du repassage, l'ourlet piqué."""
    W, Hh = 640, 704
    u, v = np.meshgrid((np.arange(W) + .5) / W, (np.arange(Hh) + .5) / Hh)
    X, Y = u * LINGE[0], v * LINGE[1]
    P = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    C = np.tile((.70, .69, .65), (len(P), 1)) * (.95 + .10 * lib.bruit(P, 1500, GRAINE + 30))[:, None]
    trame = lib.lisse(np.abs(((P[:, 0] * 1100) % 1) - .5), .5, .1) * lib.lisse(np.abs(((P[:, 1] * 1100) % 1) - .5), .5, .1)
    C *= (.96 + .05 * trame)[:, None]
    C = lib.mel(C, (.61, .57, .46), lib.lisse(lib.fbm(P, 9, GRAINE + 31), .45, .78) * .30)
    C = lib.mel(C, (.50, .49, .46), lib.lisse(lib.fbm(P, 24, GRAINE + 32), .56, .80) * .18)
    for d in (np.abs(P[:, 0] - LINGE[0] / 2), np.abs(P[:, 1] - LINGE[1] / 2)):             # les plis du mouchoir plié en quatre
        C = lib.mel(C, (.52, .51, .47), lib.lisse(d, .0022, .0004) * .45)
    bord = np.minimum(np.minimum(P[:, 0], LINGE[0] - P[:, 0]), np.minimum(P[:, 1], LINGE[1] - P[:, 1]))
    C = lib.mel(C, (.50, .49, .45), lib.lisse(np.abs(bord - .008), .0011, .0003) * .55)       # la piqûre de l'ourlet
    C = lib.mel(C, C * 1.05, lib.lisse(bord, .008, .006))
    t = lib.ecrire(lib.COMMUN / "royal_linge.jpg", C.reshape(Hh, W, 3), 93)
    return lib.matiere("royal_linge", t, rug=.9, spec=.2)


def _linge(m, leve):
    """Le linge sur la tête du mort `m` ; leve : le bord gauche relevé et replié vers le haut du crâne."""
    p = m.pts
    nez = p["MNose"]
    t = m.tete()
    pas = .003
    xs, ys = np.arange(t.x - .24, t.x + .24, pas), np.arange(t.y - .26, t.y + .34, pas)
    sol = FOND + .045                                     # l'oreiller, de part et d'autre de la tête
    H = _champ(_arbre([m.ob] + m.habits), xs, ys, sol - .03, .0036)
    H = np.maximum.reduce([H, np.roll(H, 1, 0), np.roll(H, -1, 0), np.roll(H, 1, 1), np.roll(H, -1, 1)])     # les cheveux ne sont pas une passoire
    H = _tendre(H, 90, .00018)
    P = np.stack(np.meshgrid(xs, ys), -1).reshape(-1, 2)
    H = H + .0016 * (lib.fbm(np.column_stack([P, np.zeros(len(P))]), 26, GRAINE + 33, 3).reshape(H.shape) - .1) * 1.4      # jamais sous la peau : le nez ne perce pas
    g = _Grille(xs, ys, H)
    S, a, b = _nappe(g, (nez.x - .006, nez.y), .185, math.radians(-4), *LINGE)
    S[..., 2] = np.maximum(S[..., 2], sol)
    if leve:
        S = _replier(S, a, b)
    return S


def _replier(S, a, b):
    """Le bord gauche (a < 0) pris à deux doigts et rabattu par-dessus le reste, vers le haut du crâne ; près du cou il retombe à sa place.
    Le pli passe au large de l'oeil : le visage reste couvert."""
    nb, na = S.shape[:2]
    n = _normales_nappe(S)
    for _ in range(40):                                  # la pliure ne suit pas chaque pli du tissu : sinon elle fait des festons
        q = np.pad(n, ((1, 1), (1, 1), (0, 0)), mode="edge")
        n = (q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4
    n /= np.linalg.norm(n, axis=2)[..., None] + 1e-9
    A, B = np.meshgrid(a, b)
    q = np.array((-.078, .210))                          # un point du pli (à la hauteur de la bouche), et sa direction : il s'écarte vers le crâne
    d = np.array((math.sin(math.radians(10)), math.cos(math.radians(10))))

    def lire(F, aa, bb):
        u = np.clip((aa - a[0]) / (a[1] - a[0]), 0, na - 1.001)
        v = np.clip((bb - b[0]) / (b[1] - b[0]), 0, nb - 1.001)
        i, j = u.astype(int), v.astype(int)
        fu, fv = (u - i)[..., None], (v - j)[..., None]
        return (F[j, i] * (1 - fu) + F[j, i + 1] * fu) * (1 - fv) + (F[j + 1, i] * (1 - fu) + F[j + 1, i + 1] * fu) * fv
    # une colonne de la grille suit exactement la pliure : coupée en biais par les mailles, elle fait des dents
    i0 = int(np.argmin(np.abs(a - q[0])))
    ecart_a = q[0] + (b - q[1]) * d[0] / d[1] - a[i0]
    A = A + ecart_a[:, None] * np.where(a < a[i0], (a - a[0]) / (a[i0] - a[0]), (a[-1] - a) / (a[-1] - a[i0]))[None]
    S0, S = S, lire(S, A, B)
    ra, rb = A - q[0], B - q[1]
    le_long = ra * d[0] + rb * d[1]
    ecart = -(ra * d[1] - rb * d[0])                     # > 0 : du côté rabattu
    A2, B2 = q[0] + 2 * le_long * d[0] - ra, q[1] + 2 * le_long * d[1] - rb             # le point où il retombe, de l'autre côté du pli
    pa, pb = q[0] + le_long * d[0], q[1] + le_long * d[1]                             # le point du pli

    e = np.clip(ecart, 0, None)
    pose = lire(S0, A2, B2) + lire(n, A2, B2) * (.0035 + .0065 * np.exp(-e / .014) + .004 * lib.lisse(e, .03, .09))[..., None]
    L_ = S0.copy()
    for _ in range(14):
        q = np.pad(L_, ((1, 1), (1, 1), (0, 0)), mode="edge")
        L_[1:-1, 1:-1] = ((q[:-2, 1:-1] + q[2:, 1:-1] + q[1:-1, :-2] + q[1:-1, 2:]) / 4)[1:-1, 1:-1]
    F, nF = lire(L_, pa, pb), lire(n, pa, pb)
    F = F + nF * np.clip(((lire(S0, pa, pb) - F) * nF).sum(2), 0, None)[..., None]
    part = lib.lisse(B, .315, .230)                      # 1 : rabattu ; 0 : laissé (vers le cou)
    rh, rf = S - F, pose - F
    lh, lf = np.linalg.norm(rh, axis=2) + 1e-9, np.linalg.norm(rf, axis=2) + 1e-9
    uh, uf = rh / lh[..., None], rf / lf[..., None]
    milieu = nF + .35 * (uh + uf)
    milieu /= np.linalg.norm(milieu, axis=2)[..., None] + 1e-9

    def tourne(u0, u1, k):
        w = np.arccos(np.clip((u0 * u1).sum(2), -1, 1))[..., None]
        s = np.sin(w) + 1e-9
        return (np.sin((1 - k) * w) * u0 + np.sin(k * w) * u1) / s
    k = part[..., None]
    sens = np.where(k < .5, tourne(uh, milieu, np.clip(k * 2, 0, 1)), tourne(milieu, uf, np.clip(k * 2 - 1, 0, 1)))
    sens /= np.linalg.norm(sens, axis=2)[..., None] + 1e-9
    plie = F + sens * (lh * (1 - part) + lf * part)[..., None]
    return np.where((ecart > -1e-6)[..., None], plie, S)


def _couvert(obs, m, depuis):
    """Dit si, vus des points `depuis`, les yeux, le nez et la bouche sont derrière l'étoffe : on vise des sommets de la peau du visage."""
    arbre = _arbre(obs)
    c = m.c
    S = np.array([i for i in c._sommets("peau") if c.repos[i][2] > c.R["Head"][2] + .035])
    R = c.repos[S]
    nez = R[np.argmin(R[:, 1])]                             # debout, il regarde vers -y : le bout du nez est le plus en avant
    k = (R[:, 1] < nez[1] + .050) & (np.abs(R[:, 0] - nez[0]) < .055) & (R[:, 2] > nez[2] - .075) & (R[:, 2] < nez[2] + .060)
    S = S[k][::max(1, int(k.sum()) // 160)]
    vus = []
    for n, o in enumerate(depuis):
        o = V(o)
        nb = 0
        for i in S:
            d = V(m.co[i]) - o
            u = d.normalized()
            if arbre.ray_cast(o, u, d.length - .002)[0] is None and m.arbre_peau.ray_cast(o, u, d.length - .004)[0] is None:
                nb += 1
        if nb:
            vus.append(f"{nb} du point {n}")
    return f"oui ({len(S)} points du visage, {len(depuis)} points de vue)" if not vus else f"NON, sur {len(S)} points du visage on en voit " + ", ".join(vus)


def linge(leve=False):
    m = Mort("corps")
    m.separer(False)
    m.habits = _vetir(m) + _cravate(m)[0]
    S = _linge(m, leve)
    ob = _etoffe("linge", S, _toile_linge())
    t = m.tete()
    yeux = [(-.9, .1, 2.2), (-.9, .9, 2.0), (-.6, .47, 1.5), (-.45, .3, 1.6), (0, .47, 2.6), (.7, .6, 2.0), (-.3, .0, 1.7), (-.7, 1.3, 1.9), (-.55, .30, 1.62), (-.50, .62, 1.38), (-1.0, .45, 1.75), (-.4, .75, 1.55)]
    print(f"[dur] royal : linge{' levé' if leve else ''}, visage couvert : {_couvert([ob], m, yeux)}", flush=True)
    _effacer_visage(m)
    temoin = [m.ob] + m.habits + _trou(m)
    _degager(m.ob, m.c.idx.get("poils", []), m.trou[0], .016)
    for o in temoin:                                      # le corps n'est là que pour l'aperçu : pas dans le modèle
        o.name = "_temoin"
    vues = [((-.55, .30, 1.62), (-.03, .50, t.z), 60, _lumieres((-.03, .5, 1.28), .6), ""),
            ((-.50, .62, 1.38), (-.07, .50, t.z - .02), 75, _lumieres((-.06, .5, 1.27), .5), "_oreille"),
            ((.0, .47, 2.2), (0, .49, t.z), 60, _lumieres((0, .5, 1.28), .8), "_dessus")]
    return [ob], dict(vues=vues, tete=lib.ue(t))


# ------------------------------------------------------------------ le trou derrière l'oreille
def _trou(m):
    """Petit, rond, propre : un disque sombre au ras de l'os et sa lèvre nette. Rend les objets ; m.trou : centre et normale."""
    p0, n0, _i = m.trou0
    p, n, _f, _d = m.arbre_peau.find_nearest(p0)
    n = n if n.dot(n0) > 0 else -n
    n = (n + n0).normalized()
    m.trou = (p, n)
    a = n.orthogonal().normalized()
    b = n.cross(a)
    r = .0043
    noir = lib.matiere("royal_trou", teinte=(.006, .005, .005), rug=.95, spec=.05)
    levre = lib.matiere("royal_trou_levre", teinte=(.115, .105, .092), rug=.8, spec=.15)
    k = 24
    cercle = [a * math.cos(math.tau * i / k) + b * math.sin(math.tau * i / k) for i in range(k)]
    verts = [p + n * .0002] + [p + n * .0005 + d * r * .55 for d in cercle] + [p + n * .0007 + d * r for d in cercle]
    faces = [(0, 1 + i, 1 + (i + 1) % k) for i in range(k)] + [(1 + i, 1 + k + i, 1 + k + (i + 1) % k, 1 + (i + 1) % k) for i in range(k)]
    fond = lib.objet("trou", verts, faces, noir)
    if fond.data.polygons[0].normal.dot(n) < 0:
        fond.data.flip_normals()
    bord = lib.tube("trou_levre", [p + n * .0004 + d * (r + .0003) for d in cercle], .00042, levre, n=6, ferme=True)
    return [fond, bord]


def _degager(ob, indices, p, rayon, part=.45, graine=GRAINE):
    """Cheveux clairsemés : ôte une part des mèches (îlots de faces des matières `indices`), et toutes celles à moins de `rayon` de p."""
    import random
    rng = random.Random(graine)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    S = set(indices)
    vu, oter, n = set(), [], 0
    for f in bm.faces:
        if f.material_index not in S or f in vu:
            continue
        ile, pile = [f], [f]
        vu.add(f)
        while pile:
            for e in pile.pop().edges:
                for h in e.link_faces:
                    if h not in vu and h.material_index in S:
                        vu.add(h)
                        ile.append(h)
                        pile.append(h)
        n += 1
        if rng.random() < part or min((v.co - p).length for g in ile for v in g.verts) < rayon:
            oter += ile
    bmesh.ops.delete(bm, geom=oter, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()
    return n


# ------------------------------------------------------------------ les gants
def _bande_coton():
    """Coton des pièces rapportées (doigts vides, gant enlevé) : une couture de chaque côté de la bande (u = 0 et u = 0,5)."""
    def f(P):
        C = _coton(P)
        u = P[:, 0] / .05
        d = np.minimum(np.abs(u - .5), np.minimum(u, 1 - u)) * .05 * 2
        C = lib.mel(C, (.44, .42, .37), lib.lisse(d, .0020, .0006) * .55)
        C = lib.mel(C, (.41, .39, .34), lib.lisse(d, .0034, .0024) * lib.lisse(np.abs(((P[:, 1] * 400) % 1) - .5), .32, .14) * .35)
        return C
    return lib.matiere("royal_coton", lib.texture("royal_coton", 256, f, .05, GRAINE), rug=.93, spec=.2)


def _boudin(nom, pts, demi_l, demi_e, travers, mat, n=12, bouts=(True, True)):
    """Bande d'étoffe creuse : section en lentille (demi-largeur, demi-épaisseur par point) le long d'une ligne ; `travers` : sens de la largeur."""
    P = [V(p) for p in pts]
    m = len(P)
    verts, faces, uvs = [], [], []
    long = 0.0
    for i, p in enumerate(P):
        tg = (P[min(i + 1, m - 1)] - P[max(i - 1, 0)]).normalized()
        w = V(travers[i] if isinstance(travers, list) else travers)
        w = (w - tg * w.dot(tg)).normalized()
        e = tg.cross(w)
        if i:
            long += (p - P[i - 1]).length
        for k in range(n + 1):
            an = math.tau * k / n
            c, s = math.cos(an), math.sin(an)
            verts.append(p + w * demi_l[i] * c + e * demi_e[i] * s * (.55 + .45 * abs(s)))
            uvs.append((k / n, long / .05))
    for i in range(m - 1):
        for k in range(n):
            q = i * (n + 1) + k
            faces.append((q, q + 1, q + n + 2, q + n + 1))
    if bouts[0]:
        faces.append(tuple(range(n - 1, -1, -1)))
    if bouts[1]:
        faces.append(tuple((m - 1) * (n + 1) + k for k in range(n)))
    return lib.objet(nom, verts, faces, mat, uvs)


def _ourlet(m, cote, mat):
    """Le bord roulé du gant au poignet : un jonc qui suit la main."""
    h, u, t, n, long = m.main(cote)
    arbre = m.arbre_main[cote]
    o = h + u * (m.ourlets.get(cote, 0.0) + .022)
    pts = []
    for i in range(28):
        an = math.tau * i / 28
        d = t * math.cos(an) + n * math.sin(an)
        hit = arbre.ray_cast(o + d * .09, -d, .09)[0]
        if hit is not None:
            pts.append(hit + d * .0009)
    return [lib.tube("ourlet", pts, .0015, mat, n=6, ferme=True)] if len(pts) > 12 else []


def _nervures(m, cote, mat):
    """Les trois nervures cousues sur le dos du gant."""
    h, u, t, n, long = m.main(cote)
    arbre = m.arbre_main[cote]
    p = m.pts
    obs = []
    for j in "123":
        bj = (p[f"{cote} Finger{j}"] - h).dot(t)
        pts = []
        for s in np.linspace(.50, .93, 10):
            b = bj * (.62 + .38 * s) + (0 if j != "1" else -.003)
            o = h + u * (long * s) + t * b
            hit = arbre.ray_cast(o + n * .06, -n, .08)[0]
            if hit is not None:
                pts.append(hit + n * .0003)
        if len(pts) > 4:
            obs.append(lib.tube("nervure", pts, [.0003] + [.0008] * (len(pts) - 2) + [.0003], mat, n=6))
    return obs


def _doigts_vides(m, mat):
    """Annulaire et auriculaire du gant gauche : plats, vides, pliés sous la paume."""
    h, u, t, n, long = m.main("L")
    obs = []
    for f, k, de in (("3", 1.0, -.0015), ("4", .80, -.0045)):
        K = m.pts[f"L Finger{f}"]
        lg, ep = [.0092, .0102, .0112, .0116, .0116, .0112, .0110, .0108, .0100, .0060], [.0080, .0056, .0024, .0015, .0014, .0016, .0014, .0013, .0013, .0010]
        av = [-.010, .004, .014, .026, .0310, .0318, .0270, .0120, -.0040, -.0085]
        ht = [-.0010, -.0045, -.0085, -.0098, -.0108, -.0128, -.0143, -.0146, -.0146, -.0146]
        pts = [K + u * (a * k) + n * z + t * (de * min(1.0, max(0.0, a / .03))) for a, z in zip(av, ht)]
        obs.append(_boudin(f"doigt_vide{f}", pts, [x * (.9 + .1 * k) for x in lg], ep, t, mat, n=12))
    return obs


def _moignons(m):
    """À la place des deux doigts : la peau ronde, lisse, bien recousue. Un travail de médecin, vieux de vingt ans."""
    W = 256
    x, y = np.meshgrid((np.arange(W) + .5) / W - .5, (np.arange(W) + .5) / W - .5)
    P = np.stack([x.ravel() * .024, y.ravel() * .024, np.zeros(W * W)], 1)
    C = np.tile((.200, .190, .155), (len(P), 1)) * (.55 + .90 * lib.fbm(P, 420, GRAINE + 40, 5))[:, None]
    C = lib.mel(C, (.205, .205, .185), lib.lisse(np.hypot(P[:, 0], P[:, 1]), .006, .012) * .5)
    ligne = P[:, 1] - .0030 - .0007 * np.sin(P[:, 0] * 900) + 35 * P[:, 0] ** 2
    cic = lib.lisse(np.abs(ligne), .00055, .00015) * lib.lisse(np.abs(P[:, 0]), .0080, .0066)
    C = lib.mel(C, (.39, .37, .33), cic * .85)                                          # la cicatrice : un trait pâle et fin
    pts = lib.lisse(np.hypot(((P[:, 0] + .0011) % .0022) - .0011, np.abs(ligne) - .0016), .00042, .00016) * lib.lisse(np.abs(P[:, 0]), .0078, .0066)
    C = lib.mel(C, (.42, .40, .37), pts * .6)                                           # les points du fil, de part et d'autre
    tex = lib.ecrire(lib.COMMUN / "royal_moignon.png", C.reshape(W, W, 3))
    mat = lib.matiere("royal_moignon", tex, rug=.85, spec=.12)
    h, u, t, n, long = m.main("L")
    obs = []
    for f, rt, rn, fl in (("3", .0104, .0084, .0098), ("4", .0092, .0074, .0086)):
        K = m.pts[f"L Finger{f}"] - u * .0060 - n * .0028
        verts, faces, uvs = [], [], []
        na, nr = 28, 16
        for j in range(nr):
            ph = math.radians(-75 + (90 + 75) * j / nr)
            for i in range(na):
                an = math.tau * i / na
                c, s = math.cos(an) * math.cos(ph), math.sin(an) * math.cos(ph)
                verts.append(K + t * rt * c + n * rn * s + u * fl * math.sin(ph))
                r_ = .46 * (math.pi / 2 - ph) / math.radians(165)
                uvs.append((.5 + r_ * math.cos(an), .5 + r_ * math.sin(an)))
        verts.append(K + u * fl)
        uvs.append((.5, .5))
        for j in range(nr - 1):
            for i in range(na):
                faces.append((j * na + i, j * na + (i + 1) % na, (j + 1) * na + (i + 1) % na, (j + 1) * na + i))
        faces += [((nr - 1) * na + i, (nr - 1) * na + (i + 1) % na, nr * na) for i in range(na)]
        o = lib.objet(f"moignon{f}", verts, faces, mat, uvs)
        if o.data.polygons[-1].normal.dot(u) < 0:
            o.data.flip_normals()
        obs.append(o)
    return obs


def _au_coude(obs):
    """Origine au coude du plan."""
    lib.transformer(obs, Matrix.Translation(-COUDE))


def _vues_bras():
    """L'avant-bras posé (repère : coude à l'origine), puis levé de LEVE degrés : c'est la caméra qu'on tourne à l'envers."""
    R = Matrix.Rotation(math.radians(plan.LEVE), 4, "Y")           # inverse de la levée (la main monte : rotation de -LEVE autour de y)
    main = MAINS - COUDE + V((.07, .02, 0))
    haut = Matrix.Rotation(math.radians(-plan.LEVE), 4, "Y") @ main

    def levee(cam, vise, focale, force, suffixe):
        cam, vise = V(cam), V(vise)
        return (R @ cam, R @ vise, focale, [(R @ p, w, col, r) for p, w, col, r in _lumieres(vise, force)], suffixe)
    return [((-.30, .0, .62), tuple(main * .55), 50, _lumieres(main * .5, .8), ""),
            ((main.x - .05, main.y + .02, main.z + .40), tuple(main), 70, _lumieres(main, .6), "_main"),
            levee(haut + V((-.42, -.10, .22)), haut, 70, .6, "_leve"),
            levee(haut + V((-.10, .06, .45)), haut, 70, .6, "_leve_dessus"),
            levee(haut + V((.34, .16, .16)), haut, 70, .6, "_leve_paume")]


def bras_gant():
    m = Mort("gant")
    coton = _bande_coton()
    obs = _ourlet(m, "L", coton) + _nervures(m, "L", coton) + _doigts_vides(m, coton)
    m.separer(True)
    obs = [m.ob] + obs
    _au_coude(obs)
    return obs, dict(vues=_vues_bras(), main=lib.ue(m.pts["L Hand"] - COUDE))


def bras_nu():
    m = Mort("nu")
    obs = _moignons(m)
    m.separer(True)
    obs = [m.ob] + obs
    _au_coude(obs)
    return obs, dict(vues=_vues_bras(), main=lib.ue(m.pts["L Hand"] - COUDE))


def gant_blanc():
    """Le gant gauche enlevé, posé à plat, le dos en l'air : deux doigts plats, les autres mous. Origine au milieu du dessous, grand axe sur y."""
    coton = _bande_coton()
    X = V((1, 0, 0))
    obs = []
    ys = [-.104, -.098, -.080, -.050, -.020, .002, .011, .016]
    ep = [.0034, .0046, .0050, .0058, .0056, .0050, .0040, .0028]
    obs.append(_boudin("paume", [(.001 * math.sin(y * 60), y, e) for y, e in zip(ys, ep)], [.0375, .0385, .0405, .0445, .0470, .0468, .0445, .0400], ep, X, coton, n=16))
    obs.append(_boudin("poignet", [(0, -.1065, .0042), (0, -.1035, .0050), (0, -.0985, .0052), (0, -.0955, .0048)], [.0368, .0386, .0392, .0388], [.0040, .0050, .0052, .0046], X, coton, n=16))
    # index, majeur : mous, encore un peu gonflés ; annulaire, auriculaire : plats, l'annulaire garde son pli
    for x, long, lg, ep, penche, pli in ((.0320, .070, .0105, .0040, .10, 0), (.0105, .079, .0110, .0043, .02, 0), (-.0110, .073, .0112, .0013, -.05, 1), (-.0320, .057, .0100, .0012, -.16, 0)):
        pts, L, E = [], [], []
        for k in range(9):
            s = k / 8
            y = .006 + long * s
            dx = math.sin(penche) * long * s + (.004 * math.sin(s * 5 + x * 90) if ep > .002 else 0)
            if pli and s > .42:
                dx -= .016 * (s - .42) / .58
            e = ep * (1 - .25 * s + (.25 * math.sin(s * 9 + x * 50) if ep > .002 else 0)) * (1 if k < 8 else .6)
            if pli and abs(s - .42) < .07:
                e *= 1.7
            pts.append((x + dx, y, e))
            L.append(lg * (1 - .12 * s) * (1 if k < 7 else (.86 if k == 7 else .55)))
            E.append(e)
        obs.append(_boudin("doigt", pts, L, E, X, coton, n=12))
    d = V((math.sin(math.radians(46)), math.cos(math.radians(46)), 0))
    w = V((d.y, -d.x, 0))
    pts, L, E = [], [], []
    for k in range(8):
        s = k / 7
        e = .0042 * (1 - .2 * s) * (1 if k < 7 else .6)
        q = V((.036, -.050, 0)) + d * (.070 * s) + w * (.004 * math.sin(s * 4))
        pts.append((q.x, q.y, e))
        L.append(.0135 * (1 - .15 * s) * (1 if k < 6 else (.85 if k == 6 else .55)))
        E.append(e)
    obs.append(_boudin("pouce", pts, L, E, w, coton, n=12))
    for x0, x1 in ((.021, .016), (.001, .001), (-.019, -.014)):
        pts = [(x0 + (x1 - x0) * s, .002 - .052 * s, .0058 + .0050 - .0012 * s + .0006) for s in np.linspace(0, 1, 8)]
        obs.append(lib.tube("nervure", pts, [.0004] + [.0009] * 6 + [.0004], coton, n=6))
    vues = [((-.16, -.30, .34), (0, 0, .0), 70, _lumieres((0, 0, 0), .35), ""),
            ((0, -.01, .5), (0, 0, 0), 70, _lumieres((0, 0, 0), .35), "_dessus")]
    return obs, dict(vues=vues)


# ------------------------------------------------------------------ la cravate
def _soie():
    """Reps de soie rouge sombre : des côtes en biais, mates ; l'eau l'a ternie par endroits. 0,105 x 0,42 m."""
    def f(P):
        n = len(P)
        cote = np.sin((P[:, 0] + P[:, 1]) / .0021 * math.tau)
        C = np.tile((.175, .016, .022), (n, 1)) * (.80 + .20 * cote)[:, None] * (.88 + .24 * lib.fbm(P, 80, 341))[:, None]
        C = lib.mel(C, (.095, .016, .018), lib.lisse(lib.fbm(P, 26, 342), .48, .72) * .55)
        C = lib.mel(C, (.215, .085, .070), lib.lisse(np.abs(lib.fbm(P, 13, 343, 4) - .52), .016, .002) * .28)
        fin = 1 - np.abs(2 * lib.fbm(P * (1, .7, 1), 50, 344, 3) - 1)
        return C, .60 + .14 * lib.fbm(P, 50, 345) - .06 * cote, .10 * cote + .45 * fin ** 3
    return decor.peindre("soie", .105, .42, 512, f, rug=.62, spec=.22)


def _cravate(m):
    """La cravate rouge sombre : le noeud entre les pointes du col, le pan posé sur la chemise, un peu de travers ; il passe sous la veste au
    bouton. Rend (objets, noeud)."""
    b = m.buste
    soie = _soie()
    x0, y0, y1 = .0015, .650, 1.012
    lin = lambda x, y: b.z(x, y) - .0062

    def uv(S, biais=0.0):
        c, s_ = math.cos(biais), math.sin(biais)
        x, y = S[..., 0], S[..., 1] - y0
        return np.stack([(x * c - y * s_ + .052) / .105, (x * s_ + y * c + .040) / .42], -1)
    # le pan
    nb, na = 96, 23
    s = np.linspace(0, 1, nb)[:, None]
    a = np.linspace(-1, 1, na)[None]
    y = y0 + .012 + (y1 - y0 - .012) * s + 0 * a
    axe = x0 + .010 * s ** 1.4 + .0035 * np.sin(s * 5.0)
    demi = .0140 + .0215 * np.minimum(1, s / .92) ** .85
    x = axe + demi * a
    P = np.stack([(x - axe).ravel(), y.ravel() * .30, np.zeros(x.size)], 1)
    onde = np.clip((lib.fbm(P, 30, GRAINE + 121, 2).reshape(x.shape) - .5) * .009, -.0014, .0014)
    fossette = np.exp(-((a + .10) / .26) ** 2) * np.exp(-s / .13) * .0034
    libre = lib.lisse(y, .925, .885)                       # plus bas elle est sous la veste, à plat
    z = lin(x, y) + .0036 + (.0018 * np.sqrt(np.clip(1 - np.abs(a) ** 3, 0, 1)) + onde + .0014 * lib.lisse(s, .30, .0)) * libre - fossette
    S = np.dstack([x, y, z])
    obs = [_piece("cravate", S, soie, uv(S), .0022)]
    # le noeud : un tour de soie serré, plus large en haut, un pli en biais
    nb, na = 30, 27
    t = np.linspace(0, 1, nb)[:, None]
    demi = np.interp(t, (0, .12, .5, .88, 1), (.0205, .0222, .0200, .0166, .0152))
    ep = np.interp(t, (0, .06, .20, .55, .85, .95, 1), (.0040, .0094, .0128, .0132, .0112, .0082, .0044))
    x = x0 + demi * np.sin(np.linspace(-1, 1, na)[None] * math.pi / 2)
    aa = (x - x0) / demi
    y = y0 - .021 + .042 * t + .0022 * aa * (1 - t) - .0016 * (1 - aa ** 2) * (1 - t)
    pli = aa * .42 + t - .52
    z = lin(x, y) + .0022 + ep * np.clip(1 - np.abs(aa) ** 2.6, 0, 1) ** .5
    z += -.0011 * np.exp(-(pli / .045) ** 2) + .0008 * lib.lisse(pli, .0, .10) + .0005 * np.sin(aa * 7 + t * 5)
    S = np.dstack([x, y, z])
    obs.append(_piece("noeud", S, soie, uv(S, .55), .0030))
    return obs, V((x0, y0, float(lin(x0, y0)) + .012))


def cravate():
    m = Mort("corps")
    m.separer(False)
    obs, noeud = _cravate(m)
    for o in [m.ob] + _vetir(m):
        o.name = "_temoin"
    return obs, dict(vues=[PLANS["cravate"][:3] + (_lumieres((0, .84, 1.3), .8), "")], noeud=lib.ue(noeud))


# ------------------------------------------------------------------ tout ensemble, sous les cadres de la scène
# Les plans de tools/histoires/royal_cercueil.py qui regardent le mort : (caméra, point visé, champ horizontal en degrés, ce qu'on montre en plus).
# À refaire à chaque changement de modèle : ce qui passe à deux mètres ne passe pas à soixante centimètres.
PLANS = {
    "couvercle_a": ((-.50, .92, 1.96), (-.02, 1.05, 1.27), 46, ()), "couvercle_b": ((-.50, .58, 1.92), (0, .55, 1.27), 46, ()),
    "epaules": ((-.60, .74, 1.90), (-.08, .74, 1.28), 34, ()), "cravate": ((-.52, .74, 1.92), (0, .74, 1.30), 24, ()),
    "sans_cravate": ((-.52, .74, 1.92), (0, .74, 1.30), 26, ("sans_cravate",)),
    "gant_noir": ((-.26, .87, 1.89), (-.20, 1.03, 1.15), 46, ()), "gant_noir_pres": ((-.26, .87, 1.89), (-.20, 1.03, 1.15), 34, ()),
    "bras": ((-.48, .88, 1.90), (-.02, 1.08, 1.30), 40, ()), "doigts_vides": ((-.46, .82, 1.86), (-.05, 1.09, 1.44), 30, ("leve",)),
    "main": ((-.34, .90, 1.70), (-.05, 1.09, 1.44), 27, ("leve", "nu")), "linge": ((-.53, .66, 1.85), (-.03, .50, 1.29), 34, ()),
    "deja_un": ((-.56, .62, 1.94), (0, .70, 1.27), 44, ()), "le_choix": ((-.20, .7999, 3.05), (-.20, .80, 1.30), 46, ()),
    "ticket": ((-.46, .97, 1.80), (-.36, 1.07, 1.50), 34, ("ticket",)),
    "linge_leve": ((-.53, .66, 1.85), (-.03, .50, 1.29), 34, ("linge_leve",)), "gant_vide": ((-.26, .87, 1.89), (-.20, 1.03, 1.15), 46, ("gant_vide",)),
    "trou": ((-.262, plan.TROU[1] + .062, plan.TROU[2] + .030), (plan.TROU[0], plan.TROU[1], plan.TROU[2] + .010), 50, ("linge_leve",)),
}
AU_LIEU = {"nu": "gant", "linge_leve": "linge", "gant_vide": "gant_noir"}      # ce modèle remplace celui-là quand un plan le demande
FICHIER_PLANS = lib.SORTIE / "_apercus" / "royal_plans.blend"


def ensemble(groupes=("caisse", "corps", "cravate", "linge")):
    """Le cercueil et ce qu'il contient, posés comme dans la scène ; un groupe par modèle. Pour juger, pas pour le jeu."""
    g = {}
    if "caisse" in groupes:
        g["caisse"] = list(decor.REGISTRE["SM_royal_cercueil"]()[0])
    if {"corps", "cravate", "linge"} & set(groupes):
        m = Mort("corps")
        m.separer(False)
        coton = _bande_coton()
        g["cravate"] = _cravate(m)[0]
        g["corps"] = [m.ob] + _vetir(m) + _trou(m) + _ourlet(m, "R", coton) + _nervures(m, "R", coton)
        m.habits = g["corps"][1:] + g["cravate"]
        if "linge" in groupes:
            g["linge"], g["linge_leve"] = ([_etoffe("linge", _linge(m, leve), _toile_linge())] for leve in (False, True))
        _effacer_visage(m)
        _degager(m.ob, m.c.idx.get("poils", []), m.trou[0], .016)
    for nom, f in (("gant", bras_gant), ("nu", bras_nu)):
        if nom in groupes:
            g[nom] = f()[0]
            lib.placer(g[nom], Matrix.Translation(COUDE))
    for nom, p in (("gant_noir", plan.GANT_NOIR), ("gant_vide", plan.GANT_NOIR), ("ticket", (-.36, 1.07, 1.50))):
        if nom in groupes:
            g[nom] = decor.REGISTRE[f"SM_royal_{nom}"]()[0]
            lib.placer(g[nom], Matrix.Translation(V(p)))
    for nom, obs in g.items():
        for o in obs:
            o["groupe"] = nom
            if nom not in groupes and nom != "linge_leve":
                o["groupe"] = "_refait"
    for o in [o for o in bpy.data.objects if o.get("groupe") == "_refait"]:
        bpy.data.objects.remove(o)
    return [o for n, obs in g.items() if n in groupes or n == "linge_leve" for o in obs], dict(vues=[])


def monter(groupes=()):
    """Monte l'ensemble et le garde ; avec des groupes (corps, cravate, linge, gant_noir, ticket, caisse), ne refait que ceux-là."""
    if groupes:
        bpy.ops.wm.open_mainfile(filepath=str(FICHIER_PLANS))
        for o in [o for o in bpy.data.objects if o.get("groupe") in groupes or o.get("groupe") == "linge_leve" and "linge" in groupes]:
            bpy.data.objects.remove(o)
        bpy.data.orphans_purge(do_recursive=True)
        for x in bpy.data.materials:                        # lib.matiere ne doit pas les reprendre : leur fiche n'est plus en mémoire
            x.name = "_ancien_" + x.name
    else:
        lib.vider()
    ensemble(groupes or ("caisse", "corps", "cravate", "linge", "gant", "nu", "gant_noir", "gant_vide", "ticket"))
    FICHIER_PLANS.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(FICHIER_PLANS), relative_remap=False)


def voir(noms, taille=(1200, 510), samples=40):
    """Rend les plans demandés depuis l'ensemble déjà monté → out/dur/_apercus/plan_<nom>.png."""
    bpy.ops.wm.open_mainfile(filepath=str(FICHIER_PLANS))
    tout = [o for o in bpy.data.objects if "groupe" in o]
    repos = {o.name: o.matrix_world.copy() for o in tout}
    leve = Matrix.Translation(COUDE) @ Matrix.Rotation(math.radians(-plan.LEVE), 4, "Y") @ Matrix.Translation(-COUDE)
    for nom in noms or PLANS:
        cam, vise, champ, plus = PLANS[nom]
        for o in tout:
            q = o["groupe"]
            cache = q in ("nu", "linge_leve", "gant_vide", "ticket") and q not in plus
            o.hide_render = cache or q in [AU_LIEU.get(k) for k in plus] or q == "cravate" and "sans_cravate" in plus
            o.matrix_world = leve @ repos[o.name] if q in ("nu", "gant") and "leve" in plus else repos[o.name]
        c, v = V(cam), V(vise)
        d = (c - v).length
        lum = [(v + V((-.70, -.75, 1.05)), 17, CHAUD, .20), (c + V((.05, -.25, .25)), 5.5 * d * d, (1, .97, .92), .25), (v + V((.9, .7, 1.4)), 9, FROID, .7)]
        lib.studio(cam, vise, FICHIER_PLANS.parent / f"plan_{nom}.png", focale=18 / math.tan(math.radians(champ / 2)), taille=taille, lumieres=lum, samples=samples, exposition=float(os.environ.get("EXPO", 1.0)))


REGISTRE = {"SM_royal_corps": corps_seul, "SM_royal_linge": lambda: linge(False), "SM_royal_linge_leve": lambda: linge(True), "SM_royal_cravate": cravate,
            "SM_royal_bras_gant": bras_gant, "SM_royal_bras_nu": bras_nu, "SM_royal_gant_blanc": gant_blanc, "SM_royal_ensemble": ensemble}

if __name__ == "__main__":                                 # blender -b --factory-startup -P blender/dur/royal_corps.py -- monter | voir <plans…>
    _a = sys.argv[sys.argv.index("--") + 1:]
    monter(tuple(_a[1:])) if _a[0] == "monter" else voir(_a[1:])
