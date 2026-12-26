"""Gabarits paramétriques par famille : créer un modèle = remplir une fiche JSON, sans code.

Python pur (les primitives viennent d'atelier.Modele, passé à `construire`). Repère : mètres, z en haut, la face avant regarde -y,
origine au sol au milieu de l'emprise. Ajouter une famille : un schéma, un budget, `dimensions`, `construire`, puis l'inscrire dans GABARITS.
"""
import math

from matieres import MATIERES

BOIS_NU = ["cypres", "cypres_sombre", "chene", "pin"]
PEINTS = ["bois_blanchi", "peint_blanc", "peint_creme", "peint_ocre", "peint_vert", "peint_bleu", "peint_rouge", "peint_gris"]
BOIS = BOIS_NU + PEINTS
TOITS = ["bardeau", "tole"]
MACON = ["brique", "brique_chaulee", "pierre"]
EMAILS = ["email_noir", "email_vert", "email_rouge", "email_bleu"]
PI = math.pi


def nombre(defaut, mini, maxi, aide):
    return dict(type="nombre", defaut=defaut, min=mini, max=maxi, aide=aide)


def entier(defaut, mini, maxi, aide):
    return dict(type="entier", defaut=defaut, min=mini, max=maxi, aide=aide)


def choix(defaut, liste, aide):
    return dict(type="choix", defaut=defaut, liste=liste, aide=aide)


def oui(defaut, aide):
    return dict(type="booleen", defaut=defaut, aide=aide)


def texte(defaut, maxi, aide):
    return dict(type="texte", defaut=defaut, max=maxi, aide=aide)


class Gabarit:
    def __init__(self, nom, aide, params, budget, cassable, dimensions, construire, avant_x=False, salissure=None, hauteur_libre=False):
        self.nom, self.aide, self.params, self.budget, self.cassable = nom, aide, params, budget, cassable
        self.dimensions, self.construire = dimensions, construire
        self.salissure = salissure        # « route » ou « eau » : boue, poussière, ligne de flottaison
        self.avant_x = avant_x            # engins : bâtis l'avant vers -y, exportés l'avant vers +x (convention du catalogue)
        self.hauteur_libre = hauteur_libre          # le catalogue ne contrôle pas la hauteur (garde-corps d'un tablier...)

    def valeurs(self, fiche):
        v = {k: q["defaut"] for k, q in self.params.items()}
        v.update(fiche.get("parametres") or {})
        return v


def valide(fiche):
    """Messages d'erreur de la fiche (liste vide si elle est bonne)."""
    E = []
    if not isinstance(fiche, dict):
        return ["La fiche doit être un objet JSON { ... }."]
    inconnues = set(fiche) - {"id", "famille", "description", "graine", "zone", "parametres", "catalogue", "interaction"}
    if inconnues:
        E.append(f"Clés inconnues à la racine : {sorted(inconnues)}. Les paramètres vont dans \"parametres\".")
    i = fiche.get("id")
    if not isinstance(i, str) or not i or any(c not in "abcdefghijklmnopqrstuvwxyz0123456789_" for c in i):
        E.append("\"id\" : obligatoire, lettres minuscules sans accent, chiffres et _ seulement.")
    fam = fiche.get("famille")
    if fam not in GABARITS:
        return E + [f"\"famille\" = {fam!r} inconnue. Familles : {', '.join(GABARITS)}."]
    g = GABARITS[fam]
    if "graine" in fiche and (not isinstance(fiche["graine"], int) or isinstance(fiche["graine"], bool)):
        E.append("\"graine\" : un nombre entier.")
    if "interaction" in fiche:
        import prises
        E += prises.verifie_bloc(fiche["interaction"])
    P = fiche.get("parametres", {})
    if not isinstance(P, dict):
        return E + ["\"parametres\" : un objet JSON { nom: valeur }."]
    for k, v in P.items():
        q = g.params.get(k)
        if q is None:
            E.append(f"Paramètre inconnu \"{k}\" pour la famille {fam}. Paramètres : {', '.join(g.params)}.")
            continue
        t = q["type"]
        if t in ("nombre", "entier"):
            if isinstance(v, bool) or not isinstance(v, (int, float)) or (t == "entier" and not isinstance(v, int)):
                E.append(f"\"{k}\" = {v!r} : il faut un nombre{' entier' if t == 'entier' else ''} (sans guillemets ni unité).")
            elif not q["min"] <= v <= q["max"]:
                E.append(f"\"{k}\" = {v} hors bornes ({q['min']} à {q['max']}) : {q['aide']}.")
        elif t == "choix" and v not in q["liste"]:
            E.append(f"\"{k}\" = {v!r} non permis. Valeurs possibles : {', '.join(q['liste'])}.")
        elif t == "booleen" and not isinstance(v, bool):
            E.append(f"\"{k}\" = {v!r} : il faut true ou false (sans guillemets).")
        elif t == "texte" and (not isinstance(v, str) or len(v) > q["max"]):
            E.append(f"\"{k}\" : un texte de {q['max']} caractères au plus.")
    return E


# ------------------------------------------------------------------ morceaux communs
def T(x=0.0, y=0.0, z=0.0, rz=0.0, rx=0.0):
    """Matrice de placement (mathutils importé à l'usage : seul Blender le demande)."""
    from mathutils import Matrix
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(rx, 4, "X")


def place(m, debut, debut_col, M):
    """Déplace les pièces et les collisions créées depuis `debut` et `debut_col`."""
    from mathutils import Vector
    m.transforme(debut, M)
    for i in range(debut_col, len(m.colliders)):
        m.colliders[i] = [tuple(M @ Vector(p)) for p in m.colliders[i]]


def morceaux_de(a, b, trous):
    """L'intervalle [a, b] privé des trous [(x0, x1)]."""
    r = [(a, b)]
    for x0, x1 in trous:
        n = []
        for u, v in r:
            if x0 > u:
                n.append((u, min(v, x0)))
            if x1 < v:
                n.append((max(u, x1), v))
        r = n
    return [(u, v) for u, v in r if v - u > 0.02]


def clins(m, x0, x1, z0, z1, mat, trous=(), largeur=None, pas=0.17, biseau=0.0025):
    """Bardage à clins dans le plan y = 0, face vers -y ; trous (x0, x1, z0, z1) ; largeur(z) : (gauche, droite) pour un pignon."""
    z = z0
    while z < z1 - 0.02:
        haut = min(pas + 0.03, z1 - z)
        milieu = z + haut / 2
        g, d = largeur(z + haut * 0.7) if largeur else (x0, x1)
        for u, v in morceaux_de(g, d, [(a, b) for a, b, c, e in trous if c - 0.05 < milieu < e + 0.05]):
            coupes = [u]
            while v - coupes[-1] > 3.2:                        # joints de bout, jamais alignés
                coupes.append(coupes[-1] + m.r.uniform(1.4, 3.0))
            coupes.append(v)
            for a, b in zip(coupes, coupes[1:]):
                j = m.r.uniform(-0.004, 0.004)
                profil = [(-0.028, z + j), (-0.015, z + j), (0.0, z + haut), (-0.013, z + haut)]
                m.prisme(profil, a + 0.0015, b - 0.0015, "yz", mat, fil=(1, 0, 0), var=0.09, biseau=biseau)
        z += pas


def planches_v(m, x0, x1, z0, z1, mat, trous=(), y=0.0, large=0.2, couvre_joint=True, haut=None):
    """Planches verticales (et couvre-joints) dans le plan y, face vers -y ; haut(x) : bord supérieur (pignon)."""
    x = x0
    while x < x1 - 0.03:
        w = min(large * m.r.uniform(0.85, 1.15), x1 - x)
        c = x + w / 2
        h = haut(c) if haut else z1
        blocs = [(a, b) for u, v, a, b in trous if u - w / 2 < c < v + w / 2]
        for a, b in morceaux_de(z0, h, blocs):
            m.planche((c, y - 0.012, a + m.r.uniform(-0.008, 0.008)), (c, y - 0.012, b), w - 0.008, 0.022, mat, var=0.16, coupe=0.008 if haut else 0.004)
            if couvre_joint and x > x0 + 0.05:
                m.planche((x, y - 0.033, a + 0.01), (x, y - 0.033, min(b, haut(x) if haut else b) - 0.01), 0.045, 0.018, mat, segments=2)
        x += w


def bardeaux(m, long_x, long_p, mat="bardeau", pas=0.165, k=0.0, large=(0.09, 0.2)):
    """Couverture d'un pan à plat : x le long de l'égout (centré), y vers le faîte, z dehors. Bardeaux, et voliges dessous.
    k : retrait des bords en x par mètre de rampant (croupe : les arêtiers couvrent les redans)."""
    n = max(2, int(long_p / 0.2))
    for i in range(n):
        y = (i + 0.5) * long_p / n
        demi = long_x / 2 - k * y
        if demi > 0.06:
            m.planche((-demi, y, -0.014), (demi, y, -0.014), long_p / n - 0.01, 0.022, "cypres", dehors=(0, 0, 1), segments=2)
    y = 0.0
    while y < long_p - 0.06:
        lg = min(0.21 if pas < 0.2 else pas + 0.05, long_p - y + 0.02)
        demi = long_x / 2 - k * y
        x = -demi
        while x < demi - 0.02:
            w = min(m.r.uniform(*large), demi - x)
            if demi - x - w < 0.05:
                w = demi - x
            j = m.r.uniform(-0.012, 0.012)
            e = m.r.uniform(0.010, 0.019)
            profil = [(y - 0.008 + j, 0.007), (y + lg, 0.0), (y + lg, 0.004), (y - 0.008 + j, 0.007 + e)]
            m.prisme(profil, x + 0.0025, x + w - 0.0025, "yz", mat, fil=(0, 1, 0), var=0.28, biseau=0.0)
            x += w
        y += pas


def tole(m, long_x, long_p, mat="tole", k=0.0, rouille=0.34, pts_onde=6):
    """Couverture de tôles ondulées, même repère que bardeaux() : des feuilles de 76 cm qui se recouvrent, ondes dans le sens
    de la pente, les unes encore grises, les autres rouillées."""
    from mathutils import Vector
    pas = MATIERES["tole_ondulee"]["pas"]
    nl = max(2, int(long_p / 0.7) + 1)
    for i in range(nl):                                                        # pannes
        y = 0.04 + i * (long_p - 0.1) / (nl - 1)
        demi = long_x / 2 - k * y
        if demi > 0.06:
            m.planche((-demi, y, -0.04), (demi, y, -0.04), 0.09, 0.045, "cypres", dehors=(0, 0, 1), segments=1)
    haut = lambda x: long_p if k <= 0 else min(long_p, (long_x / 2 - abs(x)) / k + 0.03)
    larg, pose = 0.76, 0.70
    nf = max(1, int(math.ceil((long_x - (larg - pose)) / pose - 1e-6)))
    nr = max(1, int(math.ceil(long_p / 2.4)))
    for i in range(nf):
        x0 = -long_x / 2 + i * pose
        xb = min(x0 + larg, long_x / 2)
        if i == nf - 1:
            x0 = min(x0, long_x / 2 - 0.3)
        for r in range(nr):
            y0 = r * long_p / nr + m.r.uniform(-0.02, 0.012)
            y1 = min(long_p, (r + 1) * long_p / nr + 0.09) + m.r.uniform(-0.012, 0.008)
            z = 0.002 + (i % 2) * 0.006 + r * 0.011 + m.r.uniform(-0.002, 0.004)
            leve = m.r.uniform(0.012, 0.035) if m.r.random() < 0.07 else 0.0           # coin soulevé par le vent
            n = max(2, int(round((xb - x0) / (pas / pts_onde))))
            sections = []
            for j in range(n + 1):
                x = x0 + j * pas / pts_onde
                if x > xb + 1e-6:
                    break
                yt = min(y1, haut(x))
                if yt < y0 + 0.02:
                    if sections:
                        break
                    continue
                zz = z + 0.011 * (1 + math.cos(2 * PI * j / pts_onde))
                zb = zz + leve * max(0.0, 1 - j * pas / pts_onde / 0.3)
                sections.append([(x, y0, zb - 0.0025), (x, yt, zz - 0.0025), (x, yt, zz), (x, y0, zb)])
            if len(sections) < 2:
                continue
            feuille = "tole_rouillee" if m.r.random() < rouille else "tole_ondulee"
            m.loft(sections, feuille, fil=(0, 1, 0), var=0.16, biseau=0.0, lisse=True,
                   uv=(Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((x0, m.r.uniform(-2.0, 0.0), 0))))


def pan_de_toit(m, x_centre, long_x, y_egout, z_egout, y_faite, z_faite, mat, k=0.0, **kw):
    """Un pan entre l'égout (y_egout, z_egout) et le faîte ; vers +y ou -y selon l'ordre. k : voir bardeaux()."""
    dy, dz = y_faite - y_egout, z_faite - z_egout
    long_p, pente = math.hypot(dy, dz), math.atan2(dz, abs(dy))
    d = m.depuis()
    (tole if mat == "tole" else bardeaux)(m, long_x, long_p, k=k, **kw)
    m.transforme(d, T(x_centre, y_egout, z_egout, rz=0.0 if dy > 0 else PI, rx=pente))


def rives(m, x, y_egout, z_egout, y_faite, z_faite, mat):
    m.planche((x, y_egout, z_egout - 0.05), (x, y_faite, z_faite - 0.05), 0.17, 0.028, mat, dehors=(1 if x > 0 else -1, 0, 0))


def pilier(m, x, y, h, mat, cote=0.34):
    if h < 0.03:
        return
    if mat in BOIS:
        m.tube([(x, y, 0), (x + m.r.uniform(-.01, .01), y, h * .5), (x, y, h)], cote * 0.42, "cypres_sombre", 10, r1=cote * 0.38)
    elif mat == "pierre":
        n = max(1, int(round(h / 0.22)))
        for i in range(n):
            m.pierre((x, y, (i + 0.5) * h / n), (cote / 2 * m.r.uniform(.95, 1.1), cote / 2 * m.r.uniform(.9, 1.05), h / n / 2 * 0.98), "pierre", cap=m.r.uniform(-.12, .12))
    else:
        assises_brique(m, x - cote / 2, x + cote / 2, y - cote / 2, y + cote / 2, 0, h, mat)
    m.collision(x - cote / 2, x + cote / 2, y - cote / 2, y + cote / 2, 0, h)


def assises_brique(m, x0, x1, y0, y1, z0, z1, mat):
    """Massif de brique : briques sur le pourtour, assise par assise, et mortier en retrait."""
    ep, lg, j = 0.1, 0.215, 0.011
    n = max(1, int(round((z1 - z0) / 0.07)))
    h = (z1 - z0) / n
    m.boite(x0 + 0.012, x1 - 0.012, y0 + 0.012, y1 - 0.012, z0, z1 - 0.004, "mortier", var=0.02, fil=[0, 0, 1])
    for i in range(n):
        d = i % 2

        def rang(a, b, fixe, long_x):
            u = a - (lg / 2 if d else 0)
            while u < b - 0.01:
                s, t = max(u, a), min(u + lg, b)
                if t - s > 0.035:
                    j1 = m.r.uniform(-.004, .004)
                    args = (s, t, fixe - ep / 2 + j1, fixe + ep / 2 + j1) if long_x else (fixe - ep / 2 + j1, fixe + ep / 2 + j1, s, t)
                    m.boite(*args, z0 + i * h, z0 + (i + 1) * h - j, mat, var=0.3, biseau=0.0)     # 12 triangles par brique
                u += lg + j
        if d:
            rang(x0, x1, y0 + ep / 2, True), rang(x0, x1, y1 - ep / 2, True)
            rang(y0 + ep + j, y1 - ep - j, x0 + ep / 2, False), rang(y0 + ep + j, y1 - ep - j, x1 - ep / 2, False)
        else:
            rang(y0, y1, x0 + ep / 2, False), rang(y0, y1, x1 - ep / 2, False)
            rang(x0 + ep + j, x1 - ep - j, y0 + ep / 2, True), rang(x0 + ep + j, x1 - ep - j, y1 - ep / 2, True)


def fenetre(m, cx, z0, w, h, volets, cadre="peint_blanc", ouverts=True):
    """Fenêtre à deux vantaux dans un mur au plan y = 0 (face -y) ; volets : matière ou None."""
    e = 0.075
    for s in (-1, 1):
        m.boite(cx + s * (w / 2 + e / 2) - e / 2, cx + s * (w / 2 + e / 2) + e / 2, -0.052, 0.09, z0 - 0.01, z0 + h, cadre)
    m.boite(cx - w / 2 - e - 0.015, cx + w / 2 + e + 0.015, -0.062, 0.09, z0 + h, z0 + h + 0.1, cadre)
    m.prisme([(-0.095, z0 + h + 0.101), (-0.02, z0 + h + 0.101), (-0.02, z0 + h + 0.14), (-0.095, z0 + h + 0.118)], cx - w / 2 - e - 0.045, cx + w / 2 + e + 0.045, "yz", cadre, fil=(1, 0, 0))
    m.prisme([(-0.095, z0 - 0.065), (0.09, z0 - 0.05), (0.09, z0 - 0.01), (-0.095, z0 - 0.028)], cx - w / 2 - e - 0.03, cx + w / 2 + e + 0.03, "yz", cadre, fil=(1, 0, 0))
    for s in (-1, 1):                                                       # vantaux
        a, b = sorted((cx + s * 0.002, cx + s * w / 2))
        for u, v in ((a, a + 0.048), (b - 0.048, b)):
            m.boite(u, v, 0.012, 0.05, z0, z0 + h - 0.004, cadre, biseau=0.002)
        for u, v in ((z0, z0 + 0.07), (z0 + h - 0.052, z0 + h - 0.004)):
            m.boite(a + 0.049, b - 0.049, 0.012, 0.05, u, v, cadre, biseau=0.002)
        for k in (1, 2):
            zz = z0 + 0.07 + k * (h - 0.122) / 3
            m.boite(a + 0.049, b - 0.049, 0.02, 0.042, zz - 0.01, zz + 0.01, cadre, biseau=0.0)
        m.boite((a + b) / 2 - 0.01, (a + b) / 2 + 0.01, 0.018, 0.044, z0 + 0.071, z0 + h - 0.053, cadre, biseau=0.0)
        m.boite(a + 0.04, b - 0.04, 0.028, 0.032, z0 + 0.06, z0 + h - 0.04, "verre", var=0.0)
    if volets:
        for s in (-1, 1):
            d = m.depuis()
            volet(m, w / 2 - 0.005, h, volets, s)
            if ouverts:                                                     # rabattu contre le mur, barres au dehors
                m.transforme(d, T(cx + s * (w / 2 + e + 0.004), -0.096, z0, rz=m.r.uniform(-0.05, 0.05)))
            else:                                                           # fermé : même volet, gond à l'autre bord
                m.transforme(d, T(cx + s * (w / 2 - 0.002) - s * (w / 2 - 0.005), -0.04, z0))


def volet(m, w, h, mat, sens):
    """Volet à planches, gond à l'origine ; sens = côté libre (+1 à droite). Posé ouvert : barres et pentures vers -y."""
    n = 4
    for i in range(n):
        x = sens * (i + 0.5) * w / n
        m.planche((x, 0.012, 0.004), (x, 0.012, h - 0.004 - m.r.uniform(0, 0.012)), w / n - 0.006, 0.024, mat, segments=2)
    for z in (0.16, h - 0.16):
        m.boite(*sorted((sens * 0.015, sens * (w - 0.015))), -0.02, -0.001, z - 0.05, z + 0.05, mat)
        m.prisme([(0.0, z - 0.02), (sens * w * 0.72, z - 0.008), (sens * w * 0.78, z), (sens * w * 0.72, z + 0.008), (0.0, z + 0.02)], -0.026, -0.0205, "xz", "fer", fil=(1, 0, 0))
    m.prisme([(sens * 0.03, 0.22), (sens * 0.11, 0.22), (sens * (w - 0.03), h - 0.22), (sens * (w - 0.11), h - 0.22)], -0.019, -0.001, "xz", mat, fil=(sens * (w - 0.14), 0, h - 0.44))


def porte(m, cx, z0, w, h, mat, cadre="peint_blanc", ouverte=0.0):
    e = 0.085
    for s in (-1, 1):
        m.boite(cx + s * (w / 2 + e / 2) - e / 2, cx + s * (w / 2 + e / 2) + e / 2, -0.055, 0.1, z0, z0 + h, cadre)
    m.boite(cx - w / 2 - e - 0.015, cx + w / 2 + e + 0.015, -0.065, 0.1, z0 + h, z0 + h + 0.11, cadre)
    d = m.depuis()
    n = 6
    lv = w - 0.012
    for i in range(n):
        x = (i + 0.5) * lv / n
        m.planche((x, 0.015, 0.012), (x, 0.015, h - 0.006), lv / n - 0.005, 0.028, mat, segments=2)
    for z in (0.22, h * 0.5, h - 0.22):
        m.boite(0.04, lv - 0.04, -0.022, 0.0005, z - 0.06, z + 0.06, mat)
    for z in (0.22, h - 0.22):
        m.prisme([(0.0, z - 0.028), (lv * 0.6, z - 0.01), (lv * 0.65, z), (lv * 0.6, z + 0.01), (0.0, z + 0.028)], -0.03, -0.0225, "xz", "fer", fil=(1, 0, 0))
    m.tube([(lv - 0.09, -0.03, h * 0.47), (lv - 0.09, -0.07, h * 0.47)], 0.022, "laiton", 10)
    m.transforme(d, T(cx - w / 2 + 0.006, 0.0, z0, rz=ouverte))


def cheminee(m, x, y, h, mat, sens=1):
    """Cheminée de bout sur un pignon ; x : face du mur, sens : vers le dehors."""
    mat = mat if mat in ("brique", "brique_chaulee") else "brique"
    bas, haut = min(1.9, h * .3), min(2.2, h * .35)
    for w, p, z0, z1 in ((1.3, 0.55, 0, bas), (1.0, 0.5, bas, haut), (0.62, 0.45, haut, h - 0.2), (0.74, 0.55, h - 0.2, h - 0.06), (0.62, 0.45, h - 0.06, h)):
        assises_brique(m, min(x, x + sens * p), max(x, x + sens * p), y - w / 2, y + w / 2, z0, z1, mat)
    m.collision(min(x, x + sens * 0.55), max(x, x + sens * 0.55), y - 0.65, y + 0.65, 0, h)


# ------------------------------------------------------------------ maison
def maison_dims(v):
    W, D = v["travees_facade"] * 1.8, v["travees_profondeur"] * 1.8
    g = v["profondeur_galerie"] if v["galerie"] else 0.0
    h = v["surelevation"] + v["hauteur_mur"] + D / 2 * math.tan(math.radians(v["pente"]))
    return (W + 0.6 + (0.5 if v["cheminee"] != "aucune" else 0), D + g + 0.8 + (1.4 if v["escalier"] and v["surelevation"] > 0.25 else 0), h + (0.8 if v["cheminee"] != "aucune" else 0.1))


def maison(m, v):
    W, D, H, s = v["travees_facade"] * 1.8, v["travees_profondeur"] * 1.8, v["hauteur_mur"], v["surelevation"]
    g = v["profondeur_galerie"] if v["galerie"] else 0.0
    F = max(s, 0.08)
    mur, volets, toit = v["murs"], v["volets"], v["toit"]
    ymil = D / 2
    debut, nc = m.depuis(), len(m.colliders)
    # piliers, solives, planchers
    xs = [-W / 2 + 0.1 + i * (W - 0.2) / v["travees_facade"] for i in range(v["travees_facade"] + 1)]
    ys = [0.1, ymil, D - 0.1] + ([-g + 0.1] if g else [])
    for x in xs:
        for y in ys:
            pilier(m, x, y, F - 0.15, v["piliers"])
    for y in ys:
        m.boite(-W / 2, W / 2, y - 0.07, y + 0.07, max(0.0, F - 0.15), F - 0.034, "cypres_sombre")
    n = int(round(W / 0.16))
    for i in range(n):
        x = -W / 2 + (i + 0.5) * W / n
        m.planche((x, -g - 0.02, F - 0.017), (x, D, F - 0.017), W / n - 0.006, 0.032, "cypres", dehors=(0, 0, 1), segments=2, coupe=0.002)
    m.collision(-W / 2, W / 2, -g, D, max(0.0, F - 0.15), F)
    zr = max(0.11, F - 0.1)
    for y, sgn in ((-g - 0.035, -1), (D + 0.02, 1)):
        m.planche((-W / 2, y, zr), (W / 2, y, zr), 0.2, 0.024, v["boiseries"], dehors=(0, sgn, 0))
    for x, sgn in ((-W / 2 - 0.015, -1), (W / 2 + 0.015, 1)):
        m.planche((x, -g, zr), (x, D, zr), 0.2, 0.024, v["boiseries"], dehors=(sgn, 0, 0))

    # murs : chaque façade est bâtie dans son repère (face vers -y) puis placée
    def facade(larg, baies, M):
        d, c0 = m.depuis(), len(m.colliders)
        trous = []
        for genre, x in baies:
            if genre == "porte":
                trous.append((x - 0.52, x + 0.52, 0.0, 2.3))
                porte(m, x, 0.0, 1.0, 2.28, v["portes"], v["boiseries"])
            else:
                trous.append((x - 0.47, x + 0.47, 0.78, 2.26))
                fenetre(m, x, 0.8, 0.92, 1.45, volets if v["position_volets"] != "sans" else None, v["boiseries"], v["position_volets"] == "ouverts")
        clins(m, -larg / 2, larg / 2, -0.02, H, mur, trous)
        # fond sombre : ferme le mur derrière les clins et derrière les vitres
        for u, w_ in morceaux_de(-larg / 2, larg / 2, [(a, b) for a, b, c, e in trous]):
            m.boite(u - 0.001, w_ + 0.001, 0.001, 0.07, 0, H, "sombre", var=0.0)
        for a, b, c, e in trous:
            if c > 0:
                m.boite(a, b, 0.001, 0.07, 0, c, "sombre", var=0.0)
            m.boite(a, b, 0.001, 0.07, e, H, "sombre", var=0.0)
            m.boite(a, b, 0.095, 0.11, c, e, "sombre", var=0.0)
        m.collision(-larg / 2, larg / 2, -0.03, 0.1, 0, H)
        place(m, d, c0, M)

    nf, np_ = v["travees_facade"], v["travees_profondeur"]
    pos = [-W / 2 + 0.9 + 1.8 * i for i in range(nf)]
    portes_i = {nf // 2} if v["nombre_portes"] == 1 else ({1, nf - 2} if nf >= 4 else {0, nf - 1})
    facade(W, [("porte" if i in portes_i else "fenetre", x) for i, x in enumerate(pos)], T(0, 0, F))
    facade(W, [("porte" if i == nf // 2 else "fenetre", x) for i, x in enumerate(pos) if i % 2 == nf % 2 or i == nf // 2], T(0, D, F, rz=PI))
    cote = [-D / 2 + 0.9 + 1.8 * i for i in range(np_)]
    for sg, nom in ((1, "droite"), (-1, "gauche")):
        b = [("fenetre", y) for i, y in enumerate(cote) if i in (0, np_ - 1) and not (v["cheminee"] == nom and abs(y) < 0.8)]
        facade(D, b, T(sg * W / 2, ymil, F, rz=sg * PI / 2))
    for x in (-W / 2, W / 2):                                                  # planches cornières
        for y in (0.0, D):
            sx, sy = (1 if x > 0 else -1), (1 if y > 0 else -1)
            m.boite(*sorted((x - sx * 0.09, x + sx * 0.045)), *sorted((y + sy * 0.028, y + sy * 0.05)), F - 0.02, F + H, v["boiseries"])
            m.boite(*sorted((x + sx * 0.028, x + sx * 0.05)), *sorted((y - sy * 0.09, y + sy * 0.027)), F - 0.02, F + H, v["boiseries"])

    # pignons
    t = math.tan(math.radians(v["pente"]))
    faite = F + H + ymil * t
    for sg in (-1, 1):
        d = m.depuis()
        demi = lambda z: (D / 2) * max(0.0, 1 - z / (ymil * t))
        clins(m, -D / 2, D / 2, 0.0, ymil * t, mur, largeur=lambda z: (-demi(z), demi(z)))
        m.prisme([(-D / 2 + 0.02, 0), (D / 2 - 0.02, 0), (0, ymil * t - 0.02)], 0.001, 0.06, "xz", "sombre", var=0.0, biseau=0.0)
        m.transforme(d, T(sg * W / 2, ymil, F + H, rz=sg * PI / 2))

    # toit : deux pans, et la galerie à pente douce devant
    deb, arr = 0.25, 0.35
    long_x = W + 2 * deb
    z_haut = faite + 0.07
    pan_de_toit(m, 0, long_x, 0.0, F + H + 0.07, ymil, z_haut, toit)
    pan_de_toit(m, 0, long_x, D + arr, F + H + 0.07 - arr * t, ymil, z_haut, toit)
    for sg in (-1, 1):
        x = sg * (long_x / 2 + 0.012)
        rives(m, x, 0.0, F + H + 0.09, ymil, z_haut + 0.02, v["boiseries"])
        rives(m, x, D + arr, F + H + 0.09 - arr * t, ymil, z_haut + 0.02, v["boiseries"])
    zf = z_haut + 0.07 - 0.07 * t
    mf = "tole_ondulee" if toit == "tole" else "cypres_sombre"
    m.planche((-long_x / 2, ymil - 0.07, zf), (long_x / 2, ymil - 0.07, zf), 0.17, 0.02, mf, dehors=(0, -t, 1))
    m.planche((-long_x / 2, ymil + 0.07, zf), (long_x / 2, ymil + 0.07, zf), 0.17, 0.02, mf, dehors=(0, t, 1))
    for y0, z0, y1, z1 in ((0.0, F + H, ymil, faite), (D + arr, F + H - arr * t, ymil, faite)):
        m.collision_points([(x, y, z + dz) for x in (-long_x / 2, long_x / 2) for y, z in ((y0, z0), (y1, z1)) for dz in (-0.05, 0.12)])
    if g:
        tg = math.tan(math.radians(13))
        bord = g + 0.22
        pan_de_toit(m, 0, long_x, -bord, F + H + 0.07 - bord * tg, 0.0, F + H + 0.07, toit)
        for sg in (-1, 1):
            rives(m, sg * (long_x / 2 + 0.012), -bord, F + H + 0.09 - bord * tg, 0.0, F + H + 0.09, v["boiseries"])
        m.collision_points([(x, y, z + dz) for x in (-long_x / 2, long_x / 2) for y, z in ((-bord, F + H - bord * tg), (0.0, F + H)) for dz in (-0.05, 0.12)])
        yp = -g + 0.12
        toit_z = lambda y: F + H + 0.07 + y * tg                  # dessus des voliges de galerie, au droit de y
        nc_ = int(round(long_x / 0.6))
        for i in range(nc_ + 1):                                   # chevrons vus depuis la galerie
            x = -long_x / 2 + 0.06 + i * (long_x - 0.12) / nc_
            m.planche((x, -bord + 0.03, toit_z(-bord + 0.03) - 0.075), (x, -0.03, toit_z(-0.03) - 0.075), 0.06, 0.09, v["boiseries"], dehors=(0, 0, 1), segments=2)
        sab = toit_z(yp) - 0.115                                   # sous les chevrons, au droit des poteaux
        hp = sab - 0.14 - F
        m.boite(-W / 2, W / 2, yp - 0.065, yp + 0.065, F + hp, sab, v["boiseries"])
        px = [-W / 2 + 0.09 + i * (W - 0.18) / nf for i in range(nf + 1)]
        milieu = nf // 2
        for x in px:
            m.boite(x - 0.075, x + 0.075, yp - 0.075, yp + 0.075, F, F + 0.1, v["boiseries"])
            m.boite(x - 0.058, x + 0.058, yp - 0.058, yp + 0.058, F + 0.101, F + 0.72, v["boiseries"])
            m.tour([(0, 0.72), (0.058, 0.72), (0.062, 0.75), (0.046, 0.775), (0.056, 0.8), (0.054, 0.86), (0.038, hp - 0.22), (0.052, hp - 0.19), (0.04, hp - 0.165), (0.052, hp - 0.14), (0, hp - 0.14)], 16, v["boiseries"], centre=(x, yp, F), lisse=True)
            m.boite(x - 0.052, x + 0.052, yp - 0.052, yp + 0.052, F + hp - 0.14, F + hp, v["boiseries"])
            m.collision(x - 0.075, x + 0.075, yp - 0.075, yp + 0.075, F, F + hp)
        if v["garde_corps"]:
            travees = [(px[i] + 0.07, yp, px[i + 1] - 0.07, yp) for i in range(nf) if not (v["escalier"] and i == milieu and F > 0.25)]
            travees += [(x, yp + 0.07, x, -0.08) for x in (px[0], px[-1])]
            for x0, y0, x1, y1 in travees:
                garde_corps(m, x0, y0, x1, y1, F, v["boiseries"])
        if v["escalier"] and F > 0.25:
            xm = (px[milieu] + px[milieu + 1]) / 2
            escalier(m, xm, -g - 0.04, F, min(1.4, (W - 0.2) / nf - 0.3), v["boiseries"])
    elif v["escalier"] and F > 0.25:
        escalier(m, pos[min(portes_i)], -0.06, F, 1.2, v["boiseries"])
    if v["cheminee"] != "aucune":
        sg = 1 if v["cheminee"] == "droite" else -1
        cheminee(m, sg * (W / 2 + 0.035), ymil, faite + 0.75, v["piliers"], sg)
    place(m, debut, nc, T(0, -(D - g) / 2, 0))                               # centre l'emprise sur l'origine


def garde_corps(m, x0, y0, x1, y1, z, mat, biseau=0.004, pas=0.14):
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 0.25:
        return
    for dz, w in ((0.93, 0.085), (0.15, 0.05)):
        m.planche((x0, y0, z + dz), (x1, y1, z + dz), w, 0.05, mat, dehors=(0, 0, 1), segments=2)
    n = max(2, int(L / pas))
    for i in range(n):
        t = (i + 0.5) / n
        x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        m.boite(x - 0.018, x + 0.018, y - 0.018, y + 0.018, z + 0.176, z + 0.904, mat, biseau=biseau)
    m.collision(min(x0, x1) - 0.04, max(x0, x1) + 0.04, min(y0, y1) - 0.04, max(y0, y1) + 0.04, z, z + 0.96)


def escalier(m, x, y, F, larg, mat):
    """Volée droite qui monte vers +y jusqu'à (y, F)."""
    n = max(2, int(math.ceil(F / 0.18)))
    R, G = F / n, 0.28
    y0 = y - (n - 1) * G
    for i in range(1, n):
        ya = y0 + (i - 1) * G - 0.03
        for k in (0, 1):
            m.planche((x - larg / 2 - 0.03, ya + 0.075 + k * 0.145, i * R - 0.018), (x + larg / 2 + 0.03, ya + 0.075 + k * 0.145, i * R - 0.018), 0.14, 0.035, "cypres", dehors=(0, 0, 1))
    for sg in (-1, 1):
        xs = x + sg * (larg / 2 - 0.04)
        m.prisme([(y0 - 0.04, 0), (y0 + 0.24, 0), (y + 0.02, F - R - 0.02), (y + 0.02, F - 0.05), (y - 0.25, F - 0.05), (y0 - 0.04, max(0.03, R - 0.04))], xs - 0.025, xs + 0.025, "yz", mat, fil=(0, y - y0, F))
    m.collision_points([(a, b, c) for a in (x - larg / 2, x + larg / 2) for b, c in ((y0 - 0.05, 0), (y, 0), (y, F), (y0 - 0.05, 0.05))])


GAB_MAISON = Gabarit("maison", "Maison créole ou cadienne à clins, avec ou sans galerie",
    dict(travees_facade=entier(5, 2, 8, "nombre de travées de 1,8 m en façade"), travees_profondeur=entier(3, 2, 5, "travées de 1,8 m en profondeur"),
         hauteur_mur=nombre(2.9, 2.5, 3.4, "du plancher à la sablière, en m"), surelevation=nombre(0.75, 0.0, 1.8, "hauteur du plancher au-dessus du sol, en m"),
         pente=nombre(40, 28, 50, "pente du toit en degrés"), galerie=oui(True, "galerie couverte devant"), profondeur_galerie=nombre(2.1, 1.2, 2.6, "en m"),
         garde_corps=oui(True, "garde-corps de galerie"), escalier=oui(True, "escalier devant si la maison est surélevée"), nombre_portes=entier(2, 1, 2, "portes en façade"),
         murs=choix("bois_blanchi", BOIS, "bardage des murs"), boiseries=choix("peint_blanc", BOIS, "cadres, poteaux, garde-corps"),
         volets=choix("peint_vert", BOIS, "couleur des volets"), position_volets=choix("ouverts", ["ouverts", "fermes", "sans"], "volets"),
         portes=choix("peint_vert", BOIS, "couleur des portes"), toit=choix("bardeau", TOITS, "couverture"),
         piliers=choix("brique", MACON + ["cypres"], "piliers sous la maison et cheminée"), cheminee=choix("droite", ["aucune", "gauche", "droite"], "cheminée de bout")),
    250000, False, maison_dims, maison)


# ------------------------------------------------------------------ grange
def grange_dims(v):
    return (v["largeur"] + 0.6, v["profondeur"] + 0.7, v["hauteur_mur"] + v["largeur"] / 2 * math.tan(math.radians(v["pente"])) + 0.1)


def grange(m, v):
    W, D, H = v["largeur"], v["profondeur"], v["hauteur_mur"]
    t = math.tan(math.radians(v["pente"]))
    hp = W / 2 * t
    mat, portes = v["bardage"], v["portes"]
    lp = min(v["largeur_porte"], W - 1.0)
    hpo = min(2.7, H - 0.2)
    z0 = 0.06

    def mur(larg, trous, M, pignon=False):
        d = m.depuis()
        haut = (lambda x: H + hp * max(0.0, 1 - abs(x) / (larg / 2)) - 0.02) if pignon else None
        planches_v(m, -larg / 2, larg / 2, z0, H, mat, trous, haut=haut, couvre_joint=v["couvre_joints"])
        for zz in (0.45, H * 0.55, H - 0.12):                                   # lisses de la charpente, vues par les jours
            for a, b in morceaux_de(-larg / 2, larg / 2, [(u, w_) for u, w_, c, e in trous if c <= zz <= e]):
                m.planche((a, 0.06, zz), (b, 0.06, zz), 0.14, 0.1, "cypres_sombre", dehors=(0, 1, 0), segments=2)
        m.transforme(d, M)

    foin = [(-0.55, 0.55, H + 0.15, H + min(1.15, hp - 0.25))] if v["lucarne"] else []
    mur(W, [(-lp / 2, lp / 2, 0, hpo)] + foin, T(0, -D / 2, 0), True)
    mur(W, [], T(0, D / 2, 0, rz=PI), True)
    for sg in (-1, 1):
        mur(D, [(-0.45, 0.45, 1.2, 2.0)] if v["fenetres"] else [], T(sg * W / 2, 0, 0, rz=sg * PI / 2))
        if v["fenetres"]:
            d = m.depuis()
            for x0, x1 in ((-0.52, -0.45), (0.45, 0.52)):
                m.boite(x0, x1, -0.05, 0.03, 1.14, 2.06, "cypres_sombre")
            for a, b in ((1.13, 1.2), (2.0, 2.07)):
                m.boite(-0.45, 0.45, -0.05, 0.03, a, b, "cypres_sombre")
            m.boite(-0.45, 0.45, 0.09, 0.1, 1.2, 2.0, "sombre", var=0.0)
            m.transforme(d, T(sg * W / 2, 0, 0, rz=sg * PI / 2))
    for x in (-W / 2, W / 2):
        for y in (-D / 2, D / 2):
            m.boite(x - 0.08, x + 0.08, y - 0.08, y + 0.08, 0, H, "cypres_sombre")
    # grandes portes à deux vantaux
    for sg in (-1, 1):
        d = m.depuis()
        lv = lp / 2 - 0.02
        n = max(3, int(lv / 0.2))
        for i in range(n):
            x = -sg * (i + 0.5) * lv / n
            m.planche((x, 0, 0.08), (x, 0, hpo - 0.02), lv / n - 0.008, 0.03, portes)
        for z in (0.3, hpo - 0.3):
            m.boite(*sorted((-sg * 0.03, -sg * (lv - 0.03))), -0.045, -0.016, z - 0.07, z + 0.07, portes)
        m.prisme([(-sg * 0.08, 0.4), (-sg * 0.2, 0.4), (-sg * (lv - 0.08), hpo - 0.4), (-sg * (lv - 0.2), hpo - 0.4)], -0.042, -0.016, "xz", portes, fil=(-sg * lv, 0, hpo - 0.8))
        for z in (0.3, hpo - 0.3):
            m.prisme([(0.0, z - 0.025), (-sg * lv * 0.7, z - 0.008), (-sg * lv * 0.7, z + 0.008), (0.0, z + 0.025)], -0.052, -0.046, "xz", "fer", fil=(1, 0, 0))
        m.transforme(d, T(sg * lp / 2, -D / 2 - 0.05, 0, rz=sg * math.radians(v["ouverture_portes"])))
    m.boite(-lp / 2 - 0.1, lp / 2 + 0.1, -D / 2 - 0.06, -D / 2 + 0.02, hpo, hpo + 0.16, "cypres_sombre")
    # lucarne à foin
    if v["lucarne"]:
        d = m.depuis()
        zh = H + min(1.14, hp - 0.26)
        planches_v(m, -0.54, 0.54, H + 0.16, zh, portes, y=-0.02, couvre_joint=False)
        for z in (H + 0.3, zh - 0.14):
            m.boite(-0.5, 0.5, -0.075, -0.045, z - 0.05, z + 0.05, portes)
        m.boite(-0.05, 0.05, -0.55, 0.1, zh + 0.12, zh + 0.24, "cypres_sombre")
        m.transforme(d, T(0, -D / 2, 0))
    n = int(W / 0.22)                                                           # plancher
    for i in range(n):
        x = -W / 2 + (i + 0.5) * W / n
        m.planche((x, -D / 2, 0.035), (x, D / 2, 0.035), W / n - 0.01, 0.05, "cypres_sombre", dehors=(0, 0, 1))
    m.collision(-W / 2, W / 2, -D / 2, D / 2, 0, 0.06)
    for sg in (-1, 1):
        m.collision(sg * W / 2 - 0.08, sg * W / 2 + 0.08, -D / 2, D / 2, 0, H)
        m.collision(*sorted((sg * lp / 2, sg * W / 2)), -D / 2 - 0.08, -D / 2 + 0.08, 0, H)
    m.collision(-W / 2, W / 2, D / 2 - 0.08, D / 2 + 0.08, 0, H)
    # toit : faîte le long de y, deux pans
    deb, dy = 0.28, 0.32
    for sg in (-1, 1):
        d = m.depuis()
        pan_de_toit(m, 0, D + 2 * dy, -W / 2 - deb, H + 0.05 - deb * t, 0.0, H + hp + 0.05, v["toit"])
        for k in (-1, 1):
            rives(m, k * (D / 2 + dy + 0.012), -W / 2 - deb, H + 0.07 - deb * t, 0.0, H + hp + 0.07, "cypres_sombre")
        m.transforme(d, T(0, 0, 0, rz=sg * PI / 2))
        m.collision_points([(x, y, z + dz) for y in (-D / 2 - dy, D / 2 + dy) for x, z in ((sg * (W / 2 + deb), H - deb * t), (0, H + hp)) for dz in (-0.04, 0.12)])
    m.boite(-0.11, 0.11, -D / 2 - dy, D / 2 + dy, H + hp + 0.04, H + hp + 0.11, "cypres_sombre", fil=[0, 1, 0])


GAB_GRANGE = Gabarit("grange", "Grange ou remise à planches verticales, grandes portes",
    dict(largeur=nombre(6.0, 3.0, 14.0, "façade, en m"), profondeur=nombre(8.0, 3.0, 20.0, "en m"), hauteur_mur=nombre(3.2, 2.4, 5.0, "en m"),
         pente=nombre(38, 22, 50, "pente du toit en degrés"), bardage=choix("cypres", BOIS, "planches des murs"), portes=choix("cypres_sombre", BOIS, "portes"),
         largeur_porte=nombre(2.6, 1.2, 4.0, "ouverture des deux vantaux, en m"), ouverture_portes=entier(12, 0, 110, "angle d'ouverture des portes, degrés"),
         toit=choix("tole", TOITS, "couverture"), couvre_joints=oui(True, "lattes sur les joints"), fenetres=oui(True, "une ouverture par côté"),
                      lucarne=oui(True, "lucarne à foin au pignon de façade")),
    200000, False, grange_dims, grange)


# ------------------------------------------------------------------ clôture
def cloture_dims(v):
    return (v["longueur"] + 0.12, None, v["hauteur"] + (0.08 if v["style"] != "lisses" else 0.05))


def cloture(m, v):
    L, H, st, mat = v["longueur"], v["hauteur"], v["style"], v["bois"]
    n = max(1, int(math.ceil(L / 2.2)))
    px = [-L / 2 + i * L / n for i in range(n + 1)]
    for k, x in enumerate(px):
        c = 0.055 if st != "lisses" else 0.07
        hz = H + m.r.uniform(-0.02, 0.02)
        g = f"poteau{k}"
        m.boite(x - c, x + c, -c, c, 0, hz, mat, rot=(m.r.uniform(-.02, .02), m.r.uniform(-.02, .02), m.r.uniform(-.1, .1)), centre=(x, 0, 0), groupe=g)
        m.prisme([(x - c, hz + 0.001), (x + c, hz + 0.001), (x, hz + 0.075)], -c, c, "xz", mat, groupe=g)
        m.collision(x - c, x + c, -c, c, 0, H)
    for a, b in zip(px, px[1:]):
        if st == "lisses":
            for z in (H * 0.32, H * 0.6, H * 0.88):
                m.tube([(a - 0.05, m.r.uniform(-.02, .02), z + m.r.uniform(-.03, .03)), ((a + b) / 2, m.r.uniform(-.03, .03), z + m.r.uniform(-.03, .03)), (b + 0.05, m.r.uniform(-.02, .02), z + m.r.uniform(-.03, .03))],
                       0.042, mat, 7, lisse=False, var=0.2)
        elif st == "planches":
            for z in (H * 0.25, H * 0.55, H * 0.85):
                m.planche((a + 0.003, -0.068, z + m.r.uniform(-.015, .015)), (b - 0.003, -0.068, z + m.r.uniform(-.015, .015)), 0.14, 0.025, mat, coupe=0.012)
        else:
            for z in (H * 0.22, H * 0.74):
                m.boite(a + 0.056, b - 0.056, -0.018, 0.018, z, z + 0.08, mat)
            x = a + 0.075
            while x < b - 0.09:
                w = min(m.r.uniform(0.075, 0.105), b - 0.06 - x)
                h = H * m.r.uniform(0.93, 1.02)
                bas, pen = m.r.uniform(0.02, 0.07), m.r.uniform(-0.012, 0.012)
                m.prisme([(x, bas), (x + w, bas + m.r.uniform(-.008, .008)), (x + w + pen, h - 0.07), (x + w / 2 + pen + m.r.uniform(-.012, .012), h), (x + pen, h - 0.07 + m.r.uniform(-.015, .015))],
                         -0.042, -0.019, "xz", mat, fil=(0, 0, 1), var=0.22)
                x += w + m.r.uniform(0.02, 0.045)
        m.collision(a, b, -0.05, 0.03, 0.05, H * 0.95)


GAB_CLOTURE = Gabarit("cloture", "Tronçon de clôture de bois (casse planche par planche)",
    dict(longueur=nombre(1.8, 1.0, 6.0, "en m"), hauteur=nombre(1.1, 0.6, 1.8, "en m"), style=choix("pieux", ["pieux", "planches", "lisses"], "pieux pointus, planches horizontales ou lisses rondes"),
         bois=choix("cypres", BOIS, "matière")),
    12000, True, cloture_dims, cloture)


# ------------------------------------------------------------------ caisse
def caisse_dims(v):
    return (v["largeur"] + 0.03, v["profondeur"] + 0.04, v["hauteur"] + (0.03 if v["couvercle"] else 0))


def caisse(m, v):
    lx, ly, h, mat = v["largeur"], v["profondeur"], v["hauteur"], v["bois"]
    e = min(0.017, lx * 0.06)
    n = max(2, int(round(h / 0.14)))
    ta = min(0.055, lx * 0.14, ly * 0.2)
    for k in range(n):
        z = (k + 0.5) * h / n
        hw = h / n - (0.016 if v["a_jour"] else 0.005)
        for y, sg in ((-ly / 2 + e / 2, -1), (ly / 2 - e / 2, 1)):
            m.planche((-lx / 2, y, z), (lx / 2, y, z), hw, e, mat, dehors=(0, sg, 0))
        for x, sg in ((-lx / 2 + e / 2, -1), (lx / 2 - e / 2, 1)):
            m.planche((x, -ly / 2 + e + 0.001, z), (x, ly / 2 - e - 0.001, z), hw, e, mat, dehors=(sg, 0, 0))
    nf = max(2, int(round(ly / 0.12)))
    for i in range(nf):
        y = -ly / 2 + (i + 0.5) * ly / nf
        m.planche((-lx / 2 + e, y, 0.012), (lx / 2 - e, y, 0.012), ly / nf - 0.006, 0.018, mat, dehors=(0, 0, 1))
        if v["couvercle"]:
            d_ = m.depuis()
            m.planche((-lx / 2 - 0.006, y, h + 0.01), (lx / 2 + 0.006, y, h + 0.01), ly / nf - 0.006, 0.018, mat, dehors=(0, 0, 1))
            if v["charniere"]:
                partie(m, d_, "couvercle")
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.planche((sx * (lx / 2 - ta / 2), sy * (ly / 2 + 0.008), 0.004), (sx * (lx / 2 - ta / 2), sy * (ly / 2 + 0.008), h - 0.004), ta, 0.015, mat, dehors=(0, sy, 0))
        if v["couvercle"]:
            d_ = m.depuis()
            m.planche((sx * (lx / 2 - ta), -ly / 2 - 0.004, h + 0.026), (sx * (lx / 2 - ta), ly / 2 + 0.004, h + 0.026), ta, 0.012, mat, dehors=(0, 0, 1))
            for y_ in (-ly / 2 + 0.035, 0.0, ly / 2 - 0.035):
                m.rivet((sx * (lx / 2 - ta), y_, h + 0.031), (0, 0, 1), "fer_rouille", 0.0055)
            if v["charniere"]:
                partie(m, d_, "couvercle")
        for k in range(n):                                                    # têtes de clous
            for dz in (-0.25, 0.25):
                z = (k + 0.5 + dz) * h / n
                for sy in (-1, 1):
                    m.tube([(sx * (lx / 2 - ta / 2), sy * (ly / 2 + 0.0155), z), (sx * (lx / 2 - ta / 2), sy * (ly / 2 + 0.018), z)], 0.0045, "fer_rouille", 6, casse=False, lisse=False)
    if v["charniere"] and v["couvercle"]:                                       # pentures derrière, moraillon devant
        for x in (-lx * 0.27, lx * 0.27):
            m.boite(x - 0.018, x + 0.018, ly / 2 + 0.0165, ly / 2 + 0.0205, h - 0.13, h - 0.004, "fer_rouille")
            m.tube([(x - 0.024, ly / 2 + 0.02, h + 0.002), (x + 0.024, ly / 2 + 0.02, h + 0.002)], 0.006, "fer_rouille", 8)
            d_ = m.depuis()
            m.boite(x - 0.018, x + 0.018, ly / 2 - 0.13, ly / 2 + 0.014, h + 0.0325, h + 0.036, "fer_rouille")
            m.boite(x - 0.018, x + 0.018, ly / 2 + 0.012, ly / 2 + 0.018, h + 0.002, h + 0.0335, "fer_rouille")
            for y_ in (ly / 2 - 0.108, ly / 2 - 0.058, ly / 2 - 0.012):        # clous forgés de la penture
                m.rivet((x + m.r.uniform(-.004, .004), y_, h + 0.036), (0, 0, 1), "fer", 0.0075)
            partie(m, d_, "couvercle")
            for z_ in (h - 0.11, h - 0.065, h - 0.022):
                m.rivet((x + m.r.uniform(-.004, .004), ly / 2 + 0.0205, z_), (0, 1, 0), "fer", 0.0075)
        d_ = m.depuis()
        m.boite(-0.022, 0.022, -ly / 2 - 0.014, -ly / 2 - 0.0095, h - 0.055, h + 0.032, "fer_rouille")
        m.boite(-0.022, 0.022, -ly / 2 - 0.012, -ly / 2 + 0.05, h + 0.0325, h + 0.036, "fer_rouille")
        for y_ in (-ly / 2 + 0.008, -ly / 2 + 0.036):
            m.rivet((0, y_, h + 0.036), (0, 0, 1), "fer", 0.0075)
        partie(m, d_, "couvercle")
        m.boite(-0.028, 0.028, -ly / 2 - 0.0125, -ly / 2 - 0.0085, h - 0.078, h - 0.028, "fer", biseau=0.0012)
        for sx in (-1, 1):
            for z_ in (h - 0.071, h - 0.035):
                m.rivet((sx * 0.02, -ly / 2 - 0.0125, z_), (0, -1, 0), "fer_rouille", 0.0048)
        m.tube([(0, -ly / 2 - 0.007, h - 0.045), (0, -ly / 2 - 0.026, h - 0.045)], 0.007, "fer_rouille", 8)
        m.tube([(-0.009, -ly / 2 - 0.009, h - 0.048), (-0.007, -ly / 2 - 0.022, h - 0.036), (0.007, -ly / 2 - 0.022, h - 0.036), (0.009, -ly / 2 - 0.009, h - 0.048)], 0.0042, "fer", 6)
        for sx in (-1, 1):
            for y_ in (-0.078, 0.078):                                           # nœuds d'arrêt des poignées
                m.tour([(0, 0.0), (0.017, 0.004), (0.019, 0.016), (0.012, 0.028), (0, 0.03)], 10, "corde", centre=(sx * (lx / 2 - 0.004) if sx > 0 else sx * (lx / 2 + 0.026), y_, h * 0.66), axe="x", biseau=0.0)
        for sx in (-1, 1):                                                       # poignées de corde sur les côtés
            pts = [(sx * (lx / 2 + 0.004 + 0.042 * math.sin(PI * u)), -0.078 + 0.156 * u, h * (0.66 - 0.13 * math.sin(PI * u) ** 0.8)) for u in (i / 14 for i in range(15))]
            m.tube(pts, 0.012, "corde", 10, var=0.25)
    if v["charniere"]:                                                           # cornières clouées aux angles, étiquette d'expédition
        for sx in (-1, 1):
            for sy in (-1, 1):
                xa, ya = sx * (lx / 2 + 0.0035), sy * (ly / 2 + 0.0165)
                m.boite(*sorted((xa - sx * 0.05, xa)), *sorted((ya - sy * 0.0012, ya + sy * 0.002)), 0.004, 0.05, "fer_rouille", biseau=0.001)
                m.rivet((xa - sx * 0.035, ya + sy * 0.002, 0.026), (0, sy, 0), "fer", 0.006)
        d_ = m.depuis()
        m.boite(-0.055, 0.055, -0.0006, 0.0006, -0.032, 0.032, "toile_blanche", biseau=0.0)
        m.texte("N° 27 — N.O.", (0, -0.0008, -0.008), 0.017, "charbon", 0.1, epais=0.001, serif=False)
        m.transforme(d_, T(lx * 0.2, ly / 2 + 0.001, h * 0.42, rz=PI + 0.0))
    if v["marque"]:
        m.texte(v["marque"], (0, -ly / 2 - 0.0016, h * 0.45), min(0.062, lx * 1.0 / max(4, len(v["marque"]))), "charbon", lx - 2 * ta - 0.11, epais=0.0016, serif=False)
    if v["cerclage"]:
        for z in (h * 0.18, h * 0.82):
            for y in (-ly / 2 - 0.0175, ly / 2 + 0.0175):
                m.boite(-lx / 2 - 0.003, lx / 2 + 0.003, y - 0.0015, y + 0.0015, z - 0.014, z + 0.014, "fer_rouille")
    m.collision(-lx / 2, lx / 2, -ly / 2 - 0.016, ly / 2 + 0.016, 0, h + (0.03 if v["couvercle"] else 0))


GAB_CAISSE = Gabarit("caisse", "Caisse de planches clouées (cassable)",
    dict(largeur=nombre(0.7, 0.25, 1.6, "en m"), profondeur=nombre(0.46, 0.2, 1.2, "en m"), hauteur=nombre(0.44, 0.15, 1.2, "en m"),
         bois=choix("pin", BOIS, "matière"), couvercle=oui(True, "couvercle cloué"), a_jour=oui(False, "planches espacées (cageot)"), cerclage=oui(False, "feuillards de fer"),
         charniere=oui(False, "couvercle sur pentures, moraillon et poignées de corde"),
         marque=texte("", 12, "marque au pochoir sur la face (nom inventé) ; vide : aucune")),
    10000, True, caisse_dims, caisse)


# ------------------------------------------------------------------ tonneau
def tonneau_dims(v):
    return (v["diametre"] + 0.01, v["diametre"] + 0.01, v["hauteur"])


def texte_plat(m, t, centre, h, large):
    """Lettres noires au pochoir, couchées sur un fond horizontal (lisibles depuis -y)."""
    d = m.depuis()
    m.texte(t, (0, 0, 0), h, "charbon", large, epais=0.0016, serif=False)
    from mathutils import Matrix
    m.transforme(d, Matrix.Translation(centre) @ Matrix.Rotation(-PI / 2, 4, "X"))


def tonneau(m, v):
    H, D, mat = v["hauteur"], v["diametre"], v["bois"]
    R = D / 2 - 0.006
    r0 = R / (1 + v["bouge"])
    e = min(0.026, D * 0.05)

    def ray(z):
        t = z / H * 2 - 1
        return r0 + (R - r0) * (1 - t * t)
    zs = [0, H * 0.1, H * 0.27, H * 0.5, H * 0.73, H * 0.9, H]
    prof = [(ray(z), z) for z in zs] + [(ray(z) - e, z) for z in reversed(zs)]
    n = max(12, int(round(2 * PI * R / 0.095)))
    for i in range(n):
        a = 2 * PI * i / n
        j = m.r.uniform(-0.004, 0.004)
        m.tour([(r + j * 0.5, z + (min(0.0, j) if z == H else 0)) for r, z in prof], 2, mat, a0=a + 0.008, a1=a + 2 * PI / n - 0.004,
               fil=(0, 0, 1), uv="cyl_z", var=0.22, biseau=0.0025)
    for z in [0.035] + ([H - 0.04] if v["fond_haut"] else []):
        r = ray(z) - e * 0.85
        nl = max(3, int(round(2 * r / 0.13)))
        for i in range(nl):
            a, b = -r + i * 2 * r / nl + 0.002, -r + (i + 1) * 2 * r / nl - 0.002
            xs = [a + (b - a) * k / 4 for k in range(5)]
            prof_ = [(x, -math.sqrt(max(1e-6, r * r - x * x))) for x in xs] + [(x, math.sqrt(max(1e-6, r * r - x * x))) for x in reversed(xs)]
            m.prisme(prof_, z - 0.02, z, "xy", mat, fil=(0, 1, 0), var=0.2)
    hauteurs = {2: (0.1, 0.85), 3: (0.08, 0.5, 0.87), 4: (0.03, 0.2, 0.745, 0.915), 5: (0.03, 0.17, 0.48, 0.775, 0.915), 6: (0.025, 0.14, 0.29, 0.66, 0.8, 0.925)}[v["cercles"]]
    for f in hauteurs:
        z, w = f * H, min(0.048, H * 0.06)
        a, b = ray(z) + 0.0008, ray(z + w) + 0.0008
        m.tour([(a, z), (b, z + w), (b + 0.005, z + w), (a + 0.005, z)], 40, v["fer"], fil=(0, 0, 1), uv="cyl_z", lisse=True, var=0.12, biseau=0.0012)
        for k in range(2):                                             # deux rivets au recouvrement du cercle
            ang = -1.9 + 0.11 * k + f * 2.2
            rm = (a + b) / 2 + 0.0052
            m.rivet((rm * math.cos(ang), rm * math.sin(ang), z + w / 2), (math.cos(ang), math.sin(ang), 0), v["fer"], 0.0065)
    rb = ray(H * 0.5)                                                  # bonde de bois sur la panse
    m.tube([(0, -rb + 0.004, H * 0.5), (0, -rb - 0.012, H * 0.5)], 0.03, "cypres_sombre", 16, r1=0.024)
    m.tube([(0, -rb + 0.002, H * 0.5), (0, -rb - 0.003, H * 0.5)], 0.043, v["fer"], 16)
    if v["fond_haut"]:                                                 # évent et chevilles du fond
        for xx, yy, rr_ in ((R * 0.28, R * 0.42, 0.016), (-R * 0.36, -R * 0.33, 0.007), (R * 0.36, -R * 0.3, 0.007)):
            m.tube([(xx, yy, H - 0.042), (xx, yy, H - 0.034)], rr_, "cypres_sombre", 12, r1=rr_ * 0.85)
    if v["marque"]:
        texte_plat(m, v["marque"], (0, -0.015, H - 0.0405 if v["fond_haut"] else 0.04), min(0.044, R * 1.15 / max(3, len(v["marque"])) * 1.6), R * 1.15)
    m.collision_points([(r * math.cos(a), r * math.sin(a), z) for z, r in ((0, r0), (H / 2, R), (H, r0)) for a in (2 * PI * k / 10 for k in range(10))])


GAB_TONNEAU = Gabarit("tonneau", "Tonneau ou baril à douves cerclées (cassable)",
    dict(hauteur=nombre(0.9, 0.3, 1.4, "en m"), diametre=nombre(0.64, 0.25, 1.1, "au plus large, en m"), bouge=nombre(0.2, 0.0, 0.3, "renflement : 0 droit, 0.2 normal"),
         cercles=entier(4, 2, 6, "nombre de cercles"), bois=choix("chene", BOIS, "douves"), fer=choix("fer_rouille", ["fer", "fer_rouille", "laiton"], "cercles"),
         fond_haut=oui(True, "false : tonneau ouvert"), marque=texte("", 12, "marque au pochoir sur le fond (nom inventé) ; vide : aucune")),
    10000, True, tonneau_dims, tonneau)


# ------------------------------------------------------------------ meuble
def meuble_dims(v):
    return (v["largeur"], v["profondeur"], v["hauteur"])


def meuble(m, v):
    w, p, h, mat, g = v["largeur"], v["profondeur"], v["hauteur"], v["bois"], v["genre"]

    def pieds(x, y, z1, c, tourne=False):
        for sx in (-1, 1):
            for sy in (-1, 1):
                if tourne:
                    pr = [(0, 0), (c * .55, 0), (c * .75, z1 * .08), (c * .45, z1 * .16), (c, z1 * .45), (c * .6, z1 * .68), (c * .9, z1 * .74), (c * .9, z1), (0, z1)]
                    m.tour(pr, 12, mat, centre=(sx * x, sy * y, 0), lisse=True)
                else:
                    m.boite(sx * x - c, sx * x + c, sy * y - c, sy * y + c, 0, z1, mat)

    def plateau(x0, x1, y0, y1, z, e, nl=None):
        nl = nl or max(2, int(round((y1 - y0) / 0.16)))
        for i in range(nl):
            y = y0 + (i + 0.5) * (y1 - y0) / nl
            m.planche((x0, y, z - e / 2), (x1, y, z - e / 2), (y1 - y0) / nl - 0.003, e, mat, dehors=(0, 0, 1), jeu=0.5, coupe=0.002)
    if g in ("table", "banc"):
        e = 0.035
        c = 0.03 if g == "table" else 0.028
        bout = 0.075 if g == "table" else 0.0
        plateau(-w / 2 + bout, w / 2 - bout, -p / 2, p / 2, h, e)
        x, y = w / 2 - 0.08, p / 2 - 0.06
        if v["tourne"]:
            pieds(x, y, h - e - 0.001, c, True)
        else:                                                           # pieds évasés (banc) ou fuselés (table), chanfreinés
            ex, ey = (0.042, 0.028) if g == "banc" else (0.006, 0.004)
            bas = c * (0.95 if g == "banc" else 0.72)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    carre = lambda cx, cy, r, z: [(cx - r, cy - r, z), (cx + r, cy - r, z), (cx + r, cy + r, z), (cx - r, cy + r, z)]
                    milieu = 0.62 if g == "table" else 0.5
                    m.loft([carre(sx * (x + ex), sy * (y + ey), bas, 0), carre(sx * (x + ex * (1 - milieu)), sy * (y + ey * (1 - milieu)), c, (h - e) * milieu),
                            carre(sx * x, sy * y, c, h - e - 0.001)], mat, fil=(0, 0, 1), biseau=0.006)
        for sx in (-1, 1):                                              # chevilles traversantes du plateau
            for sy in (-1, 1):
                for dx in ((-0.011, 0.014) if g == "banc" else (0.0,)):
                    m.tour([(0, -0.004), (0.0095, -0.004), (0.0095, 0.0012), (0.007, 0.0028), (0, 0.0028)], 8, "chene", centre=(sx * x + dx, sy * y, h), var=0.3, biseau=0.0)
        if bout:
            for sx in (-1, 1):                                          # emboîtures en bout de plateau, chevillées
                m.boite(*sorted((sx * w / 2, sx * (w / 2 - bout + 0.002))), -p / 2, p / 2, h - e, h + 0.0008, mat, fil=[0, 1, 0], biseau=0.004)
                for yy in (-p * 0.32, 0.0, p * 0.32):
                    m.tour([(0, -0.004), (0.008, -0.004), (0.008, 0.0012), (0.006, 0.0026), (0, 0.0026)], 8, "chene", centre=(sx * (w / 2 - bout / 2), yy, h + 0.0008), var=0.3, biseau=0.0)
            yt = -y - 0.0125                                            # tiroir de ceinture et son bouton
            m.boite(-w * 0.19 - 0.005, w * 0.19 + 0.005, yt - 0.0025, yt - 0.0002, h - e - 0.104, h - e - 0.007, "sombre", biseau=0.0)
            m.boite(-w * 0.19, w * 0.19, yt - 0.009, yt - 0.0005, h - e - 0.099, h - e - 0.012, mat, fil=[1, 0, 0], biseau=0.004)
            m.tube([(0, yt - 0.008, h - e - 0.056), (0, yt - 0.026, h - e - 0.056)], 0.009, "chene", 10)
            m.tube([(0, yt - 0.024, h - e - 0.056), (0, yt - 0.04, h - e - 0.056)], 0.017, "chene", 14, r1=0.012)
        entre_ = x - c + (0.016 if g == "banc" and not v["tourne"] else 0.0)
        for sy in (-1, 1):
            m.boite(-entre_, entre_, sy * y - 0.012, sy * y + 0.012, h - e - 0.11, h - e - 0.001, mat)
        for sx in (-1, 1):
            m.boite(sx * x - 0.012, sx * x + 0.012, -y + c, y - c, h - e - 0.11, h - e - 0.001, mat)
        if not v["tourne"]:                                             # chevilles des ceintures, sur la face des pieds
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for dz in (0.035, 0.08):
                        ecart = (0.004 if g == "table" else 0.012)
                        m.tube([(sx * (x + ecart), sy * (y + c - 0.001), h - e - dz), (sx * (x + ecart), sy * (y + c + 0.0075), h - e - dz)], 0.0068, "cypres_sombre", 8)
        if g == "banc":
            m.boite(-x - 0.012, x + 0.012, -0.02, 0.02, h * 0.3, h * 0.3 + 0.05, mat, fil=[1, 0, 0])
            for sx in (-1, 1):                                          # entretoise de bout, tenon traversant et sa clavette
                m.boite(sx * (x + 0.026) - 0.014, sx * (x + 0.026) + 0.014, -y - 0.012, y + 0.012, h * 0.3 - 0.004, h * 0.3 + 0.054, mat, fil=[0, 1, 0])
                m.boite(*sorted((sx * (x + 0.01), sx * (x + 0.092))), -0.011, 0.011, h * 0.3 + 0.012, h * 0.3 + 0.038, mat, fil=[1, 0, 0], biseau=0.003)
                m.boite(*sorted((sx * (x + 0.064), sx * (x + 0.078))), -0.007, 0.007, h * 0.3 - 0.002, h * 0.3 + 0.062, "chene", fil=[0, 0, 1], biseau=0.002)
    elif g == "chaise":
        ha = min(0.47, h * 0.52)
        x, y = w / 2 - 0.03, p / 2 - 0.03
        for sx in (-1, 1):
            m.tube([(sx * x, -y, 0), (sx * x, -y, ha)], 0.022, mat, 10, r1=0.026)
            m.tube([(sx * x, y + 0.01, 0), (sx * x, y - 0.015, ha), (sx * x * .97, y + 0.015, h)], 0.024, mat, 10, r1=0.019)
            for z in (ha * 0.25, ha * 0.55):
                m.tube([(sx * x, -y, z), (sx * x, y - 0.005, z)], 0.011, mat, 8)
        m.tube([(-x, -y, ha * 0.4), (x, -y, ha * 0.4)], 0.011, mat, 8)
        for i in range(4):
            yy = -p / 2 + (i + 0.5) * p / 4
            m.planche((-w / 2, yy, ha + 0.012), (w / 2, yy, ha + 0.012), p / 4 - 0.004, 0.024, mat, dehors=(0, 0, 1), jeu=0.4)
        for z in (h - 0.05, h - 0.17, h - 0.29):
            if z > ha + 0.1:
                yy = y - 0.01 + (z - ha) / (h - ha) * 0.03
                m.planche((-x * .97, yy, z), (x * .97, yy, z), 0.065, 0.016, mat, dehors=(0, -1, 0), jeu=0.3)
    elif g == "etagere":
        for sx in (-1, 1):
            m.boite(*sorted((sx * w / 2, sx * (w / 2 - 0.022))), -p / 2, p / 2, 0, h, mat)
        n = max(2, int(h / 0.36))
        for i in range(n + 1):
            z = 0.06 + i * (h - 0.085) / n
            plateau(-w / 2 + 0.023, w / 2 - 0.023, -p / 2 + 0.004, p / 2 - 0.022, z + 0.02, 0.02, 2)
        k = max(2, int(w / 0.14))
        for i in range(k):
            x_ = -w / 2 + 0.025 + (i + 0.5) * (w - 0.05) / k
            m.planche((x_, p / 2 - 0.011, 0.04), (x_, p / 2 - 0.011, h - 0.01), (w - 0.05) / k - 0.003, 0.018, mat, dehors=(0, 1, 0), jeu=0.4)
    elif g == "lit":
        x, y = w / 2 - 0.035, p / 2 - 0.035
        for sx in (-1, 1):
            for sy, hh in ((-1, h * 0.72), (1, h)):
                m.boite(sx * x - 0.035, sx * x + 0.035, sy * y - 0.035, sy * y + 0.035, 0, hh, mat)
                m.tour([(0, hh), (0.02, hh), (0.048, hh + 0.035), (0.03, hh + 0.075), (0, hh + 0.085)], 12, mat, centre=(sx * x, sy * y, 0), lisse=True)
            m.planche((sx * x, -y + 0.035, 0.33), (sx * x, y - 0.035, 0.33), 0.14, 0.035, mat, dehors=(sx, 0, 0))
        for sy, hh in ((-1, h * 0.62), (1, h * 0.88)):
            nb = max(3, int((w - 0.14) / 0.12))
            for i in range(nb):
                xx = -x + 0.04 + (i + 0.5) * (2 * x - 0.08) / nb
                m.planche((xx, sy * y, 0.34), (xx, sy * y, hh - 0.09), (2 * x - 0.08) / nb - 0.02, 0.022, mat)
            m.boite(-x + 0.035, x - 0.035, sy * y - 0.022, sy * y + 0.022, hh - 0.089, hh - 0.02, mat)
            m.boite(-x + 0.035, x - 0.035, sy * y - 0.018, sy * y + 0.018, 0.26, 0.339, mat)

        def coussin(x0, x1, y0, y1, z0, z1, tissu):
            m.boite(x0, x1, y0, y1, z0, z1, tissu, biseau=min(0.06, (z1 - z0) * .45), lisse=True, var=0.04)
        coussin(-x + 0.02, x - 0.02, -y + 0.04, y - 0.04, 0.36, 0.52, "toile")
        coussin(-x + 0.012, x - 0.012, -y + 0.03, y * 0.35, 0.521, 0.56, "toile_rayee")
        coussin(-x * .7, x * .7, y - 0.4, y - 0.07, 0.522, 0.63, "toile")
    else:                                                                       # coffre
        nb = max(2, int(h * 0.75 / 0.13))
        hc = h * 0.76
        for k in range(nb):
            z = (k + 0.5) * hc / nb
            for y_, sg in ((-p / 2 + 0.011, -1), (p / 2 - 0.011, 1)):
                m.planche((-w / 2, y_, z), (w / 2, y_, z), hc / nb - 0.003, 0.022, mat, dehors=(0, sg, 0), jeu=0.4)
            for x_, sg in ((-w / 2 + 0.011, -1), (w / 2 - 0.011, 1)):
                m.planche((x_, -p / 2 + 0.023, z), (x_, p / 2 - 0.023, z), hc / nb - 0.003, 0.022, mat, dehors=(sg, 0, 0), jeu=0.4)
        pts = [(-p / 2 + p * i / 8, hc + 0.002 + (h - hc - 0.004) * math.sin(PI * (i / 8)) ** 0.7) for i in range(9)]
        m.prisme(pts, -w / 2 - 0.004, w / 2 + 0.004, "yz", mat, fil=(1, 0, 0), lisse=True)
        for x_ in (-w * 0.34, w * 0.34):
            m.boite(x_ - 0.022, x_ + 0.022, -p / 2 - 0.004, -p / 2 - 0.0005, 0.004, hc - 0.002, "fer")
            m.prisme([(y_, z + 0.0015) for y_, z in pts] + [(y_, z + 0.0055) for y_, z in reversed(pts)], x_ - 0.022, x_ + 0.022, "yz", "fer", fil=(0, 1, 0), lisse=True)
        m.boite(-0.035, 0.035, -p / 2 - 0.012, -p / 2 - 0.0005, hc - 0.09, hc - 0.01, "laiton")
    m.collision(-w / 2, w / 2, -p / 2, p / 2, 0, h)


GAB_MEUBLE = Gabarit("meuble", "Meuble rustique : table, chaise, banc, étagère, lit ou coffre (cassable)",
    dict(genre=choix("table", ["table", "chaise", "banc", "etagere", "lit", "coffre"], "sorte de meuble"),
         largeur=nombre(1.4, 0.35, 2.4, "en m"), profondeur=nombre(0.8, 0.22, 2.2, "en m (lit : la longueur, environ 2)"), hauteur=nombre(0.76, 0.35, 2.2, "en m (chaise : haut du dossier)"),
         bois=choix("chene", BOIS, "matière"), tourne=oui(False, "pieds tournés (table, banc)")),
    12000, True, meuble_dims, meuble)


# ------------------------------------------------------------------ enseigne
def enseigne_dims(v):
    w, h = v["largeur"], v["hauteur"]
    if v["support"] == "poteaux":
        return (w + 0.2, None, 2.0 + h + 0.15)
    if v["support"] == "potence":
        return (None, None, None)
    return (w + 0.06, None, h + 0.05)


def enseigne(m, v):
    w, h, fond, lettres, st = v["largeur"], v["hauteur"], v["fond"], v["lettres"], v["support"]
    zc = {"poteaux": 2.0 + h / 2, "potence": 2.4, "murale": h / 2 + 0.02}[st]
    xc = w / 2 + 0.12 if st == "potence" else 0.0
    d = m.depuis()
    n = max(2, int(round(h / 0.16)))
    for i in range(n):
        z = -h / 2 + (i + 0.5) * h / n
        m.planche((-w / 2, 0, z), (w / 2, 0, z), h / n - 0.004, 0.03, fond, jeu=0.6)
    for sz in (-1, 1):
        m.boite(-w / 2 - 0.025, w / 2 + 0.025, -0.032, 0.02, sz * h / 2 - 0.016, sz * h / 2 + 0.016, lettres)
    for sx in (-1, 1):
        m.boite(sx * w / 2 - 0.016, sx * w / 2 + 0.016, -0.031, 0.019, -h / 2 + 0.017, h / 2 - 0.017, lettres)
    for f in ((1, -1) if st == "potence" else (1,)):
        d2 = m.depuis()
        if v["ligne2"]:
            m.texte(v["texte"], (0, -0.016, h * 0.14), h * 0.34, lettres, w * 0.86)
            m.texte(v["ligne2"], (0, -0.016, -h * 0.24), h * 0.19, lettres, w * 0.8)
        else:
            m.texte(v["texte"], (0, -0.016, 0), h * 0.45, lettres, w * 0.86)
        if f < 0:
            m.transforme(d2, T(rz=PI))
    m.transforme(d, T(xc, 0, zc))
    if st == "poteaux":
        for sx in (-1, 1):
            x = sx * (w / 2 + 0.07)
            m.boite(x - 0.045, x + 0.045, -0.045, 0.045, 0, zc + h / 2 + 0.1, "cypres")
            m.boite(x - 0.06, x + 0.06, -0.06, 0.06, zc + h / 2 + 0.098, zc + h / 2 + 0.13, "cypres")
            m.collision(x - 0.05, x + 0.05, -0.05, 0.05, 0, zc + h / 2)
        m.collision(-w / 2, w / 2, -0.03, 0.03, zc - h / 2, zc + h / 2)
    elif st == "potence":
        za = zc + h / 2 + 0.16
        m.tube([(0, 0, za), (w + 0.28, 0, za)], 0.016, "fer", 8)
        m.tube([(0, 0, za - 0.42), (0.16, 0, za - 0.2), (0.42, 0, za - 0.02)], 0.011, "fer", 8)
        m.boite(-0.012, 0.0, -0.05, 0.05, za - 0.48, za + 0.06, "fer")
        for x in (xc - w * 0.38, xc + w * 0.38):
            m.tube([(x, 0, za), (x, 0, zc + h / 2)], 0.005, "fer", 6)
        m.collision(xc - w / 2, xc + w / 2, -0.03, 0.03, zc - h / 2, zc + h / 2)
        m.pivot = "mur"
    else:
        m.collision(-w / 2, w / 2, -0.03, 0.03, 0, h)
        m.pivot = "mur"


GAB_ENSEIGNE = Gabarit("enseigne", "Enseigne peinte à lettres en relief (noms et textes inventés)",
    dict(texte=texte("GENERAL STORE", 24, "première ligne (anglais de Louisiane, majuscules)"), ligne2=texte("", 30, "seconde ligne, ou vide"),
         largeur=nombre(1.8, 0.5, 4.0, "en m"), hauteur=nombre(0.6, 0.25, 1.2, "en m"), fond=choix("peint_vert", BOIS, "planches du fond"),
         lettres=choix("peint_creme", BOIS + ["laiton"], "lettres et filet (choisir un fort contraste avec le fond)"),
         support=choix("poteaux", ["poteaux", "potence", "murale"], "sur deux poteaux, en drapeau à une potence (pivot au mur), ou à plat sur un mur")),
    40000, False, enseigne_dims, enseigne)


# ------------------------------------------------------------------ puits
def puits_dims(v):
    D = v["diametre"]
    if v["toit"] != "aucun":
        return (D + 0.6, D * 0.9 + 0.2, 2.6)
    return (D + 0.15, D + 0.15, 2.25 if v["potence"] else v["hauteur_margelle"])


def puits(m, v):
    R, H, mat = v["diametre"] / 2, v["hauteur_margelle"], v["margelle"]
    n_as = max(3, int(round((H - 0.08) / (0.075 if mat != "pierre" else 0.19))))
    hb = (H - 0.08) / n_as
    lg = 0.21 if mat != "pierre" else 0.33
    for i in range(n_as):
        n = max(8, int(round(2 * PI * R / lg)))
        for k in range(n):
            a = 2 * PI * (k + 0.5 * (i % 2)) / n
            if mat == "pierre":
                m.pierre(((R - 0.085) * math.cos(a), (R - 0.085) * math.sin(a), (i + 0.5) * hb), (PI * R / n * 0.96, 0.085, hb / 2), "pierre", cap=a + PI / 2, var=0.25)
            else:
                da, di = PI / n - 0.006 / R, PI / n - 0.006 / (R - 0.11)
                j = m.r.uniform(-.005, .005)
                pts = [((R + j) * math.cos(a - da), (R + j) * math.sin(a - da)), ((R + j) * math.cos(a + da), (R + j) * math.sin(a + da)),
                       ((R - 0.11) * math.cos(a + di), (R - 0.11) * math.sin(a + di)), ((R - 0.11) * math.cos(a - di), (R - 0.11) * math.sin(a - di))]
                m.prisme(pts, i * hb, (i + 1) * hb - 0.011, "xy", mat, fil=(-math.sin(a), math.cos(a), 0), var=0.3)
    if mat != "pierre":
        m.tour([(R - 0.1, 0), (R - 0.012, 0), (R - 0.012, H - 0.085), (R - 0.1, H - 0.085)], 36, "mortier", lisse=True)
    for k in range(10):
        a = 2 * PI * k / 10
        m.tour([(R - 0.15, H - 0.08), (R + 0.045, H - 0.08), (R + 0.055, H - 0.02), (R + 0.03, H), (R - 0.14, H), (R - 0.155, H - 0.015)], 3, "pierre", a0=a + 0.008, a1=a + 2 * PI / 10 - 0.008, var=0.2)
    m.tour([(0, 0.02), (R - 0.13, 0.02), (R - 0.13, 0.03), (0, 0.03)], 32, "sombre", var=0.0)
    for k in range(10):
        a0, a1 = 2 * PI * k / 10, 2 * PI * (k + 1) / 10
        m.collision_points([(r * math.cos(a), r * math.sin(a), z) for a in (a0, a1) for r in (R - 0.15, R + 0.05) for z in (0, H)])
    if v["potence"] or v["toit"] != "aucun":
        for sx in (-1, 1):
            x = sx * (R + 0.1)
            m.boite(x - 0.05, x + 0.05, -0.05, 0.05, 0, 2.15, v["bois"])
            m.collision(x - 0.055, x + 0.055, -0.055, 0.055, 0, 2.15)
        m.boite(-R - 0.22, R + 0.22, -0.06, 0.06, 2.151, 2.25, v["bois"])
        zt = 1.62
        m.tube([(-R - 0.05, 0, zt), (R + 0.05, 0, zt)], 0.065, v["bois"], 12)
        m.tube([(R + 0.15, 0, zt), (R + 0.25, 0, zt), (R + 0.25, 0, zt - 0.25), (R + 0.38, 0, zt - 0.25)], 0.014, "fer", 8)
        for k in range(8):
            m.tour([(0.068, -0.012), (0.082, -0.012), (0.082, 0.012), (0.068, 0.012)], 20, "corde", centre=(-0.1 + k * 0.027, 0, zt), axe="x", lisse=True)
        m.tube([(0.0, -0.075, zt), (0.0, -0.08, H + 0.36)], 0.012, "corde", 6)
        if v["seau"]:
            seau(m, (0.0, -0.08, H), "chene")
    if v["toit"] != "aucun":
        for sy in (-1, 1):
            pan_de_toit(m, 0, 2 * R + 0.55, sy * 0.58, 2.24, 0.0, 2.62, v["toit"])
        m.boite(-R - 0.3, R + 0.3, -0.05, 0.05, 2.62, 2.66, "cypres_sombre")
        for x in (-R - 0.1, R + 0.1):
            m.prisme([(-0.5, 2.25), (0.5, 2.25), (0, 2.57)], x - 0.02, x + 0.02, "yz", v["bois"], fil=(0, 1, 0))


def seau(m, c, mat):
    x, y, z = c
    for k in range(11):
        a = 2 * PI * k / 11
        m.tour([(0.105, 0), (0.14, 0.27), (0.122, 0.27), (0.089, 0)], 2, "pin" if k == 7 else mat, centre=c, a0=a + 0.01, a1=a + 2 * PI / 11 - 0.008, var=0.25, biseau=0.002)   # une douve remplacée
    m.tour([(0, 0.012), (0.092, 0.012), (0.092, 0.028), (0, 0.028)], 22, mat, centre=c)
    for zz in (0.035, 0.215):
        a, b = 0.105 + 0.035 * zz / 0.27, 0.105 + 0.035 * (zz + 0.022) / 0.27
        m.tour([(a + 0.0008, zz), (b + 0.0008, zz + 0.022), (b + 0.004, zz + 0.022), (a + 0.004, zz)], 28, "fer_rouille", centre=c, lisse=True)
    for s in (-1, 1):                                                   # deux douves plus hautes, percées : les oreilles
        m.boite(x + s * 0.139 - 0.009, x + s * 0.139 + 0.009, y - 0.027, y + 0.027, z + 0.262, z + 0.325, mat, biseau=0.006, fil=[0, 0, 1])
        m.tube([(x + s * 0.149, y, z + 0.303), (x + s * 0.158, y, z + 0.303)], 0.009, "fer_rouille", 8)
    for zz in (0.046, 0.226):                                           # rivets et recouvrement des cercles
        rr = 0.105 + 0.035 * zz / 0.27 + 0.0045
        for da in (0.0, 0.14):
            a_ = -1.75 + da + zz
            m.rivet((x + rr * math.cos(a_), y + rr * math.sin(a_), z + zz), (math.cos(a_), math.sin(a_), 0), "fer_rouille", 0.005)
    d = m.depuis()
    arc = [(x - 0.156 * math.cos(PI * u / 24), y, z + 0.303 + 0.139 * math.sin(PI * u / 24) ** 0.82) for u in range(25)]
    m.tube(arc, 0.0055, "fer", 8)
    m.tour([(0.007, -0.048), (0.014, -0.044), (0.0155, 0.0), (0.014, 0.044), (0.007, 0.048)], 14, "chene", centre=(x, y, z + 0.442), axe="x", lisse=True, biseau=0.0)
    partie(m, d, "anse")


GAB_PUITS = Gabarit("puits", "Puits à margelle, potence et treuil, toit facultatif",
    dict(diametre=nombre(1.3, 0.9, 2.0, "en m"), hauteur_margelle=nombre(0.85, 0.6, 1.1, "en m"), margelle=choix("brique", MACON, "maçonnerie"),
         potence=oui(True, "poteaux, traverse, treuil"), seau=oui(True, "seau pendu"), toit=choix("bardeau", ["aucun"] + TOITS, "petit toit"), bois=choix("cypres", BOIS, "charpente")),
    60000, False, puits_dims, puits)


# ------------------------------------------------------------------ barque
def partie(m, debut, nom):
    """Les pièces créées depuis `debut` forment une partie mobile (ou détachable) de l'objet, exportée à part."""
    for p in m.pieces[debut:]:
        p.partie = nom


def pagaie(m, bois="cypres"):
    """Pagaie de pirogue debout : manche suivant z, origine à la main basse, pommeau en T en haut, pelle en bas (face selon x)."""
    m.tube([(0, 0, -0.3), (0, 0, 0.56)], 0.019, bois, 12, r1=0.017)
    m.tube([(0, -0.062, 0.575), (0, 0.062, 0.575)], 0.017, bois, 10)
    sections = []
    for z, w, e in ((-0.27, 0.019, 0.019), (-0.36, 0.045, 0.015), (-0.46, 0.082, 0.011), (-0.62, 0.095, 0.009), (-0.76, 0.088, 0.007), (-0.83, 0.062, 0.006)):
        sections.append([(-e, -w * 0.55, z), (0, -w, z), (e * 0.35, -w * 0.55, z), (e, 0, z), (e * 0.35, w * 0.55, z), (0, w, z), (-e, w * 0.55, z), (-e * 1.1, 0, z)])
    m.loft(sections, bois, fil=(0, 0, 1), biseau=0.0015, var=0.1)
    for k in range(14):                                                 # prise gainée de ficelle
        m.tour([(0.0185, -0.0042), (0.0222, 0.0), (0.0185, 0.0042)], 14, "corde", centre=(0, 0, -0.052 + k * 0.008), lisse=True, biseau=0.0)
    for z in (0.5, 0.516, 0.532):
        m.tour([(0.0165, -0.006), (0.0205, 0.0), (0.0165, 0.006)], 14, "cuir", centre=(0, 0, z), lisse=True, biseau=0.0)
    for s_ in (-1, 1):                                                  # arête au milieu de la pelle
        m.tube([(s_ * 0.016, 0, -0.29), (s_ * 0.0105, 0, -0.5), (s_ * 0.006, 0, -0.74)], 0.008, bois, 6, r1=0.003)
    m.tube([(0, -0.094, -0.62), (0, -0.03, -0.6)], 0.0035, "fer_rouille", 6)
    bout = [[(-0.0085, -0.074, -0.79), (0.0085, -0.074, -0.79), (0.0085, 0.074, -0.79), (-0.0085, 0.074, -0.79)],
            [(-0.0078, -0.0635, -0.832), (0.0078, -0.0635, -0.832), (0.0078, 0.0635, -0.832), (-0.0078, 0.0635, -0.832)]]
    m.loft(bout, "laiton", fil=(0, 1, 0), biseau=0.0015)                  # bout de pelle ferré de laiton
    for yy in (-0.045, 0.0, 0.045):
        for s_ in (-1, 1):
            m.rivet((s_ * 0.0083, yy, -0.803), (s_, 0, 0), "laiton", 0.0045)
    for z_ in (-0.205, -0.212, -0.219, -0.226):                           # manche fendu, repris au fil de laiton
        m.tube([(0.0205 * math.cos(2 * PI * i / 14), 0.0205 * math.sin(2 * PI * i / 14), z_ - 0.006 * i / 14) for i in range(15)], 0.0022, "laiton", 5)
    for s_ in (-1, 1):                                                    # initiales gravées au couteau sur la pelle
        d_ = m.depuis()
        m.texte("J.B.", (0, 0, 0), 0.034, "charbon", 0.09, epais=0.0008, serif=False)
        m.transforme(d_, T(s_ * 0.0108, 0, -0.71, rz=s_ * PI / 2))


def barque_dims(v):
    if v["style"] == "pagaie":
        return (0.04, 0.19, 1.43)
    L, l, c = v["longueur"], v["largeur"], v["creux"]
    return (l + 0.08, L + 0.06, c * (1.34 if v["style"] == "pirogue" else 1.2) + 0.04)


def barque(m, v):
    from mathutils import Matrix, Vector as Vector_
    L, W, C, mat, st = v["longueur"], v["largeur"], v["creux"], v["bois"], v["style"]
    if st == "pagaie":                                                          # la pagaie seule, debout sur sa pelle
        d = m.depuis()
        pagaie(m, mat)
        m.transforme(d, T(0, 0, 0.83))
        m.collision(-0.02, 0.02, -0.095, 0.095, 0, 1.43)
        return
    ns = 18
    pirogue = st == "pirogue"

    def section(i):
        """Demi-largeur au fond, demi-largeur au plat-bord, hauteur du fond, hauteur du plat-bord."""
        t = i / ns                              # 0 : proue (-y)
        s = math.sin(PI * min(max(t, 0.02), 0.98))
        if pirogue:
            demi = W / 2 * max(0.04, s ** 0.75)
            return demi * 0.68, demi, C * 0.3 * (abs(t - 0.5) * 2) ** 3, C + C * 0.32 * (abs(t - 0.5) * 2) ** 2.5
        demi = W / 2 * (math.sin(PI / 2 * min(1, t / 0.45)) ** 0.8 if t < 0.45 else 1 - 0.28 * ((t - 0.45) / 0.55) ** 2)
        demi = max(0.035, demi)
        return demi * 0.74, demi, C * 0.34 * max(0, (0.4 - t) / 0.4) ** 2 + C * 0.1 * max(0, (t - 0.7) / 0.3) ** 2, C + C * 0.18 * max(0, (0.4 - t) / 0.4) ** 2

    def y_de(i):
        return -L / 2 + L * i / ns

    def bande(pts_a, pts_b, e, dx, dz):
        """Bordé : solide entre deux lignes de points, épaisseur e dans la direction (dx, 0, dz)."""
        V, F = [], []
        for a, b in zip(pts_a, pts_b):
            V += [a, b, (b[0] + dx * e, b[1], b[2] + dz * e), (a[0] + dx * e, a[1], a[2] + dz * e)]
        for i in range(len(pts_a) - 1):
            for k in range(4):
                p, q = i * 4 + k, i * 4 + (k + 1) % 4
                F.append([p, q, q + 4, p + 4])
        F += [[0, 3, 2, 1], [len(V) - 4, len(V) - 3, len(V) - 2, len(V) - 1]]
        m.piece(V, F, mat, fil=(0, 1, 0), biseau=0.003, var=0.26)
    nb = 3 if C > 0.34 else 2
    for sx in (-1, 1):
        for k in range(nb):
            a, b = [], []
            for i in range(ns + 1):
                f, g, z0, z1 = section(i)
                p = lambda u: (sx * (f + (g - f) * u ** 0.7 + 0.006 * (nb - k)), y_de(i), z0 + (z1 - z0) * u)
                a.append(p(k / nb))
                b.append(p(min(1.0, (k + 1.06) / nb)))
            bande(a, b, 0.018, -sx, 0)
        plat = [(sx * (section(i)[1] + 0.012), y_de(i), section(i)[3]) for i in range(ns + 1)]
        bande([(x - sx * 0.028, y, z) for x, y, z in plat], [(x + sx * 0.02, y, z) for x, y, z in plat], 0.03, 0, 1)
    for k in range(3):                                                        # fond
        a, b = [], []
        for i in range(ns + 1):
            f, g, z0, z1 = section(i)
            a.append((-f + 2 * f * k / 3 + 0.002, y_de(i), z0))
            b.append((-f + 2 * f * (k + 1) / 3 - 0.002, y_de(i), z0))
        bande(a, b, 0.022, 0, 1)
    for i in (0, ns):                                                         # étrave et tableau
        f, g, z0, z1 = section(i)
        m.prisme([(-f - 0.02, z0), (f + 0.02, z0), (g + 0.02, z1 + 0.012), (-g - 0.02, z1 + 0.012)], y_de(i) - 0.02, y_de(i) + 0.02, "xz", mat, fil=(1, 0, 0))
    for k in range(v["bancs"]):
        i = int(round(ns * (k + 1) / (v["bancs"] + 1)))
        f, g, z0, z1 = section(i)
        w_ = f + (g - f) * 0.62 ** 0.7
        m.planche((-w_, y_de(i), z0 + (z1 - z0) * 0.62), (w_, y_de(i), z0 + (z1 - z0) * 0.62), 0.18, 0.025, mat, dehors=(0, 0, 1))
    for i in range(3, ns - 2, 3):                                             # membrures
        f, g, z0, z1 = section(i)
        for sx in (-1, 1):
            m.tube([(sx * (f - 0.03), y_de(i), z0 + 0.035), (sx * (f + (g - f) * 0.5 ** 0.7 - 0.025), y_de(i), z0 + (z1 - z0) * 0.5), (sx * (g - 0.022), y_de(i), z1 - 0.02)], 0.016, mat, 6, lisse=False)
    for sx in (-1, 1):                                                          # clous le long des bordés
        for i in range(1, ns):
            f, g, z0, z1 = section(i)
            for k in range(nb):
                u = (k + 0.4) / nb
                m.rivet((sx * (f + (g - f) * u ** 0.7 + 0.006 * (nb - k) - 0.0008), y_de(i), z0 + (z1 - z0) * u), (sx, 0, 0), "fer_rouille", 0.0055)
    if pirogue:                                                                 # ponts de bout, liston et amarre
        for i0, i1 in ((0, 3), (ns, ns - 3)):
            idx = [i0, i0 + (1 if i1 > i0 else -1), i1]
            bord = [(section(i)[1] - 0.004, y_de(i), section(i)[3] - 0.012) for i in idx]
            V_ = []
            for dz in (0.0, 0.022):
                V_ += [(-x, y, z + dz) for x, y, z in bord] + [(x, y, z + dz) for x, y, z in bord[::-1]]
            n_ = 6
            F_ = [list(range(n_))[::-1], [n_ + i for i in range(n_)]] + [[i, (i + 1) % n_, n_ + (i + 1) % n_, n_ + i] for i in range(n_)]
            m.piece(V_, F_, mat, fil=(0, 1, 0), biseau=0.004, var=0.2)
            x, y, z = bord[-1]
            m.boite(-x, x, y - 0.014, y + 0.014, z - 0.03, z - 0.0005, mat, fil=[1, 0, 0])
        for sx in (-1, 1):
            m.tube([(sx * (section(i)[1] + 0.016), y_de(i), section(i)[3] - 0.055) for i in range(ns + 1)], 0.014, "cypres_sombre", 6)
        z1 = section(0)[3]
        m.tube([(-0.0001, -L / 2 - 0.02, z1 - 0.05), (0, -L / 2 - 0.055, z1 - 0.07), (0.02, -L / 2 - 0.03, z1 - 0.1), (0, -L / 2 - 0.018, z1 - 0.06)], 0.006, "fer_rouille", 8)
        zf = section(2)[2] + 0.03
        amarre = [(0.02, -L / 2 - 0.035, z1 - 0.09), (0.05, -L / 2 - 0.02, z1 + 0.02), (0.02, -L / 2 + 0.2, z1 + 0.018), (0.05, y_de(3) + 0.02, z1 - 0.02), (0.08, y_de(4), zf)]
        m.tube(amarre, 0.0085, "corde", 8, var=0.25)
        if v["nom"]:                                                                # nom peint lettre par lettre, contre le bordé
            txt, haut, u = v["nom"], 0.07, 0.5
            k_ = int(u * nb)
            ua, ub = k_ / nb, min(1.0, (k_ + 1.06) / nb)

            def borde(y):
                f, g, z0, z1 = section((y + L / 2) / L * ns)
                pt = lambda w: (f + (g - f) * w ** 0.7 + 0.006 * (nb - k_), z0 + (z1 - z0) * w)
                (xa, za), (xb, zb) = pt(ua), pt(ub)
                t = (u - ua) / (ub - ua)
                return xa + (xb - xa) * t, za + (zb - za) * t, math.atan2(xb - xa, zb - za)
            pas = haut * 0.74
            for sx in (-1, 1):
                for j, ch in enumerate(txt):
                    if ch == " ":
                        continue
                    y = y_de(5) + sx * (j - (len(txt) - 1) / 2) * pas
                    x, z, devers = borde(y)
                    pente = math.atan2(borde(y + 0.02)[0] - borde(y - 0.02)[0], 0.04)
                    d_ = m.depuis()
                    m.texte(ch, (0, 0, 0), haut, "peint_blanc", epais=0.0016)
                    m.transforme(d_, T(sx * (x + 0.0055), y, z, rz=sx * PI / 2 - pente) @ Matrix.Rotation(devers, 4, "X"))
    cote = m.r.choice((-1, 1))                                                  # pièce de tôle clouée sur une voie d'eau
    f, g, z0, z1 = section(ns // 3)
    xp = lambda u: cote * (f + (g - f) * u ** 0.7 + 0.008 * nb)
    m.loft([[(xp(u), y, z0 + (z1 - z0) * u), (xp(u) + cote * 0.004, y, z0 + (z1 - z0) * u), (xp(u + .3) + cote * 0.004, y, z0 + (z1 - z0) * (u + .3)), (xp(u + .3), y, z0 + (z1 - z0) * (u + .3))]
            for y, u in ((y_de(ns // 3) - 0.14, 0.12), (y_de(ns // 3) + 0.15, 0.15))], "fer_rouille", biseau=0.001)
    for sx in (-1, 1):                                                          # tolets
        f, g, z0, z1 = section(ns // 2)
        for dy in (-0.05, 0.05):
            m.tube([(sx * (g - 0.008), y_de(ns // 2) + dy, z1 + 0.02), (sx * (g - 0.008), y_de(ns // 2) + dy, z1 + 0.085)], 0.011, "fer_rouille", 8)
    f, g, z0, z1 = section(3)                                                   # glène de cordage à l'avant
    yc, rc = y_de(3), min(0.13, f * 0.75)
    pts_c = [(rc * (1 - k / 220) * math.cos(k * 0.42), yc + rc * (1 - k / 220) * math.sin(k * 0.42), z0 + 0.036 + k * 0.00022) for k in range(96)]
    pts_c += [(0.03, y_de(1), z0 + (z1 - z0) * 0.7), (0.0, y_de(0) + 0.02, z1 + 0.02)]
    m.tube(pts_c, 0.0095, "corde", 6, var=0.2)
    f, g, z0, z1 = section(ns - 4)                                              # écope de fer-blanc
    m.tour([(0, 0), (0.062, 0), (0.072, 0.13), (0.065, 0.13), (0.056, 0.008), (0, 0.008)], 14, "tole", centre=(f * 0.45, y_de(ns - 4), z0 + 0.022), lisse=True)
    if v["rames"] and pirogue:                                                  # pagaie posée en travers des bancs
        d = m.depuis()
        pagaie(m, "cypres")
        f, g, z0, z1 = section(ns // 2)
        h_banc = max(section(int(round(ns * (k + 1) / (v["bancs"] + 1))))[2] for k in range(v["bancs"])) if v["bancs"] else z0
        zp = (h_banc + C * 0.62 + 0.035) if v["bancs"] else z0 + 0.04
        m.transforme(d, T(0.06, 0.1, zp, rz=math.radians(2)) @ T(rx=-PI / 2) @ T(rz=PI / 2))
        partie(m, d, "pagaie")
    elif v["rames"]:                                                            # avirons posés dans la barque, pelle façonnée
        for sx in (-1, 1):
            f, g, z0, z1 = section(ns // 2)
            a = Vector_((sx * min(f * 0.55, 0.3), L * 0.27, z0 + 0.075))
            b = Vector_((sx * min(f * 0.72, 0.42), -L * 0.09, z0 + (z1 - z0) * 0.62 + 0.04))
            d = (b - a).normalized()
            m.tube([a, a + d * 0.2], 0.017, "pin", 8, var=0.2)
            m.tube([a + d * 0.2, b], 0.026, "pin", 8, r1=0.022)
            cuir = a + d * ((b - a).length * 0.45)
            m.tube([cuir, cuir + d * 0.14], 0.0285, "cuir", 8)
            lat = d.cross(Vector_((0, 0, 1))).normalized()
            haut = lat.cross(d).normalized()
            pelle = [[b + d * t + lat * (w * cu) + haut * (e * cv) for cu, cv in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                     for t, w, e in ((-0.02, 0.022, 0.020), (0.12, 0.042, 0.011), (0.34, 0.072, 0.007), (0.52, 0.065, 0.005))]
            m.loft(pelle, "pin", fil=tuple(d), biseau=0.003)
    pts = []
    for i in (0, ns // 4, ns // 2, 3 * ns // 4, ns):
        f, g, z0, z1 = section(i)
        pts += [(sx * f, y_de(i), z0) for sx in (-1, 1)] + [(sx * g, y_de(i), z1) for sx in (-1, 1)]
    m.collision_points(pts)


GAB_BARQUE = Gabarit("barque", "Barque de planches : pirogue de bayou ou esquif à tableau",
    dict(style=choix("pirogue", ["pirogue", "esquif", "pagaie"], "pirogue (deux pointes), esquif (arrière plat) ou pagaie seule"), longueur=nombre(4.2, 2.4, 6.5, "en m"), largeur=nombre(1.0, 0.6, 1.9, "en m"),
         creux=nombre(0.34, 0.24, 0.65, "hauteur des bords, en m"), bois=choix("cypres", BOIS, "matière"), bancs=entier(2, 0, 4, "nombre de bancs"), rames=oui(False, "rames posées (pirogue : une pagaie)"), nom=texte("", 16, "nom peint à l'avant d'une pirogue (inventé) ; vide : aucun")),
    45000, True, barque_dims, barque, avant_x=True, salissure="eau")


# ------------------------------------------------------------------ roues, charrette
def roue_bois(m, x, y, r, rayons=12, jante="cypres", largeur=0.07):
    c = (x, y, r)
    g = f"roue{round(x, 2)}_{round(y, 2)}"
    m.tour([(r - 0.075, -largeur / 2), (r - 0.012, -largeur / 2), (r - 0.012, largeur / 2), (r - 0.075, largeur / 2)], 32, jante, centre=c, axe="x", groupe=g, lisse=True)
    m.tour([(r - 0.012, -largeur / 2 - 0.004), (r, -largeur / 2 - 0.004), (r, largeur / 2 + 0.004), (r - 0.012, largeur / 2 + 0.004)], 32, "fer_rouille", centre=c, axe="x", groupe=g, lisse=True)
    m.tour([(0, -0.1), (0.06, -0.1), (0.1, -0.05), (0.1, 0.05), (0.06, 0.11), (0, 0.11)], 14, jante, centre=c, axe="x", groupe=g, lisse=True)
    m.tour([(0, -0.14), (0.028, -0.14), (0.028, 0.15), (0, 0.15)], 10, "fer", centre=c, axe="x", groupe=g, lisse=True)
    for k in range(rayons):
        a = 2 * PI * (k + 0.5) / rayons
        m.tube([(x, y + 0.08 * math.cos(a), r + 0.08 * math.sin(a)), (x, y + (r - 0.07) * math.cos(a), r + (r - 0.07) * math.sin(a))], 0.027, jante, 8, r1=0.019, groupe=g, var=0.22)
    sg = 1 if x > 0 else -1
    with m.ensemble(g):
        for dx, rr_ in ((-0.082, 0.082), (0.052, 0.102), (0.093, 0.078)):                  # frettes du moyeu
            m.tour([(rr_ - 0.008, dx * sg - 0.009), (rr_ + 0.006, dx * sg - 0.009), (rr_ + 0.006, dx * sg + 0.009), (rr_ - 0.008, dx * sg + 0.009)], 16, "fer_rouille", centre=c, axe="x", lisse=True)
        m.boite(*sorted((x + sg * 0.135, x + sg * 0.148)), y - 0.008, y + 0.008, r - 0.052, r + 0.052, "fer", rot=(m.r.uniform(0, 3), 0, 0))     # clavette
        for k in range(rayons // 2):                                                        # joints des jantes et boulons
            a = 4 * PI * k / rayons
            for da in (-0.035, 0.035):
                m.rivet((x + sg * largeur / 2, y + (r - 0.043) * math.cos(a + da), r + (r - 0.043) * math.sin(a + da)), (sg, 0, 0), "fer_rouille", 0.008)
    m.collision_points([(x + sx * largeur / 2, y + r * math.cos(2 * PI * k / 10), r + r * math.sin(2 * PI * k / 10)) for sx in (-1, 1) for k in range(10)])


def paille(m, x0, x1, y0, y1, z, n):
    """Brins de paille épars (décor, hors des morceaux de casse)."""
    for _ in range(n):
        x, y = m.r.uniform(x0, x1), m.r.uniform(y0, y1)
        a, l = m.r.uniform(0, 6.3), m.r.uniform(0.04, 0.14)
        m.tube([(x, y, z), (x + l * math.cos(a), y + l * math.sin(a), z + m.r.uniform(0.0, 0.016))], 0.0024, "toile", 4, casse=False, var=0.4)


def sac(m, x, y, z, angle, nom):
    """Sac de toile plein, couché : ventru, col noué."""
    d = m.depuis()
    with m.ensemble(nom):
        secs = []
        for t, w, h in ((-0.30, 0.05, 0.05), (-0.28, 0.13, 0.13), (-0.18, 0.17, 0.19), (0.02, 0.18, 0.20), (0.17, 0.165, 0.17), (0.25, 0.11, 0.09), (0.29, 0.04, 0.045), (0.34, 0.065, 0.02)):
            secs.append([(w * math.copysign(abs(math.cos(a)) ** 0.7, math.cos(a)), t + m.r.uniform(-.008, .008), h / 2 + h / 2 * math.copysign(abs(math.sin(a)) ** 0.8, math.sin(a))) for a in (2 * PI * k / 14 for k in range(14))])
        m.loft(secs, "toile", lisse=True, biseau=0.004, var=0.12)
        m.cabosse(d, 0.012, 9.0)
        m.tube([(0.05 * math.cos(2 * PI * k / 12), 0.285, 0.025 + 0.03 * math.sin(2 * PI * k / 12)) for k in range(13)], 0.007, "corde", 6)
    m.transforme(d, T(x, y, z, rz=angle))


def charrette_dims(v):
    L, W, r = v["longueur_caisse"], v["largeur_caisse"], v["rayon_roue"]
    return (W + 0.5, L + (1.7 if v["brancards"] else 0.2), max(2 * r, r + 0.18 + v["hauteur_ridelles"]))


def charrette(m, v):
    L, W, hr, r, mat = v["longueur_caisse"], v["largeur_caisse"], v["hauteur_ridelles"], v["rayon_roue"], v["bois"]
    deux = v["genre"] == "tombereau"
    z = r + 0.1
    brancards = 1.7 if v["brancards"] else 0.0
    d, nc = m.depuis(), len(m.colliders)
    roues = [(0.1, r)] if deux else [(L / 2 - r * 0.75, r), (-L / 2 + r * 0.6, r * 0.78)]
    for y, rr in roues:
        for sx in (-1, 1):
            roue_bois(m, sx * (W / 2 + 0.13), y, rr, 12 if rr > 0.45 else 10)
        m.boite(-W / 2 - 0.02, W / 2 + 0.02, y - 0.045, y + 0.045, rr - 0.045, rr + 0.045, "cypres_sombre")
        if rr + 0.046 < z - 0.11:
            for sx in (-1, 1):
                m.boite(sx * W * 0.32 - 0.04, sx * W * 0.32 + 0.04, y - 0.05, y + 0.05, rr + 0.046, z - 0.101, "cypres_sombre")
    for sx in (-1, 1):
        m.boite(sx * W * 0.36 - 0.04, sx * W * 0.36 + 0.04, -L / 2, L / 2, z - 0.1, z - 0.02, "cypres_sombre")
    n = max(3, int(W / 0.17))
    for i in range(n):
        x = -W / 2 + (i + 0.5) * W / n
        m.planche((x, -L / 2, z), (x, L / 2, z), W / n - 0.008, 0.035, mat, dehors=(0, 0, 1))
    nr = max(1, int(round(hr / 0.16)))
    remplacee = (m.r.randrange(nr), m.r.choice((-1, 1)))                          # une planche neuve, clouée de travers
    for k in range(nr):
        zz = z + 0.02 + (k + 0.5) * hr / nr
        for sx in (-1, 1):
            neuve = (k, sx) == remplacee
            j0, j1 = (m.r.uniform(-.012, .012), m.r.uniform(-.012, .012)) if neuve else (0, 0)
            m.planche((sx * (W / 2 - 0.012), -L / 2, zz + j0), (sx * (W / 2 - 0.012), L / 2 - (0.05 if neuve else 0), zz + j1), hr / nr - 0.014, 0.024, "pin" if neuve else mat, dehors=(sx, 0, 0), var=0.26)
            for y in (-L / 2 + 0.06, 0, L / 2 - 0.09):
                for dz in (-0.03, 0.03):
                    m.rivet((sx * W / 2, y + m.r.uniform(-.008, .008), zz + dz * min(1.0, hr / nr / 0.14)), (sx, 0, 0), "fer_rouille", 0.0065)
        for sy in (-1, 1):
            m.planche((-W / 2 + 0.025, sy * (L / 2 - 0.012), zz), (W / 2 - 0.025, sy * (L / 2 - 0.012), zz), hr / nr - 0.014, 0.024, mat, dehors=(0, sy, 0), var=0.26)
    for sx in (-1, 1):                                                          # équerres d'angle et lisse ferrée
        for sy in (-1, 1):
            for x0, x1, y0, y1 in ((W / 2 - 0.085, W / 2 + 0.006, L / 2, L / 2 + 0.006), (W / 2, W / 2 + 0.006, L / 2 - 0.085, L / 2 + 0.006)):
                for zz in (z + 0.06, z + hr - 0.03):
                    m.boite(*sorted((sx * x0, sx * x1)), *sorted((sy * y0, sy * y1)), zz - 0.022, zz + 0.022, "fer_rouille")
            for zz in (z + 0.06, z + hr - 0.03):
                m.rivet((sx * (W / 2 - 0.05), sy * (L / 2 + 0.006), zz), (0, sy, 0), "fer", 0.009)
        m.boite(*sorted((sx * (W / 2 - 0.03), sx * (W / 2 + 0.006))), -L / 2, L / 2, z + hr + 0.018, z + hr + 0.027, "fer_rouille", fil=[0, 1, 0])
    if v["chargement"] == "sacs":
        for k, (sx, sy, dz) in enumerate(((-0.24, 0.18, 0.0), (0.22, 0.26, 0.0), (-0.02, -0.18, 0.0), (0.05, 0.20, 0.2))):
            sac(m, sx * W, sy * L, z + 0.02 + dz, m.r.uniform(-0.5, 0.5) + (PI / 2 if k % 2 else 0), f"sac{k}")
    if v["chargement"] != "vide":
        paille(m, -W / 2 + 0.07, W / 2 - 0.07, -L / 2 + 0.07, L / 2 - 0.07, z + 0.022, 220)
    for sx in (-1, 1):
        for y in (-L / 2 + 0.06, 0, L / 2 - 0.06):
            m.boite(*sorted((sx * (W / 2 + 0.001), sx * (W / 2 + 0.04))), y - 0.03, y + 0.03, z - 0.09, z + hr + 0.05, "cypres_sombre")
            m.boite(*sorted((sx * (W / 2 + 0.041), sx * (W / 2 + 0.045))), y - 0.02, y + 0.02, z - 0.085, z + 0.02, "fer")
    if brancards:
        za = z - 0.06
        fin = -L / 2 - brancards
        if deux:
            for sx in (-1, 1):
                m.tube([(sx * W * 0.36, -L / 2 + 0.05, za), (sx * 0.42, -L / 2 - brancards * 0.5, za + 0.02), (sx * 0.36, fin, za)], 0.04, mat, 8, r1=0.028)
            zb = za
        else:
            zb = roues[1][1] + 0.08
            m.tube([(0, -L / 2 + 0.1, zb), (0, fin, 0.62)], 0.05, mat, 8, r1=0.035)
        m.boite(-0.5, 0.5, -L / 2 - 0.12, -L / 2 - 0.05, zb - 0.03, zb + 0.03, "cypres_sombre")
    if deux:                                                                    # béquille
        m.boite(-W * 0.36, W * 0.36, -L / 2 + 0.07, -L / 2 + 0.17, z - 0.11, z - 0.04, "cypres_sombre", fil=[1, 0, 0])
        m.tube([(0, -L / 2 + 0.12, z - 0.09), (0, -L / 2 + 0.05, 0.02)], 0.035, "cypres_sombre", 8)
    m.collision(-W / 2, W / 2, -L / 2, L / 2, z - 0.1, z + hr)
    place(m, d, nc, T(0, brancards / 2, 0))


GAB_CHARRETTE = Gabarit("charrette", "Charrette ou chariot de ferme à mule, sans attelage (cassable)",
    dict(genre=choix("tombereau", ["tombereau", "chariot"], "deux roues ou quatre roues"), longueur_caisse=nombre(1.8, 1.2, 3.4, "en m"), largeur_caisse=nombre(1.15, 0.8, 1.6, "en m"),
         hauteur_ridelles=nombre(0.35, 0.12, 0.8, "en m"), rayon_roue=nombre(0.62, 0.35, 0.75, "en m"), bois=choix("cypres", BOIS, "caisse"), brancards=oui(True, "brancards ou timon"),
         chargement=choix("paille", ["vide", "paille", "sacs"], "ce qui traîne dans la caisse")),
    60000, True, charrette_dims, charrette, avant_x=True, salissure="route")


# ------------------------------------------------------------------ véhicule
def vehicule_dims(v):
    al = v["allonge"] if v["genre"] == "camionnette" else 0.0
    h = 2.06 if v["genre"] != "torpedo" or v["capote"] == "dressee" else 1.95
    return (1.66, 3.5 + al, h)


def arc_sommet(w, zc, h, n=10):
    """Demi-ellipse de (w, zc) à (-w, zc), flèche h."""
    return [(w * math.cos(PI * i / n), zc + h * math.sin(PI * i / n)) for i in range(n + 1)]


def arche(w, z0, z1, h=0.09, n=10):
    return [(-w, z0), (w, z0)] + arc_sommet(w, z1 - h, h, n)


def coque(w, z0, z1, ep, h=0.09, n=10, m_cote=4):
    """Contour fermé d'une tôle en U renversé, épaisse de ep, ouverte en bas."""
    def u(w_, z_):
        cote = [z0 + (z_ - h - z0) * k / m_cote for k in range(m_cote)]
        return [(w_, z) for z in cote] + arc_sommet(w_, z_ - h, h, n) + [(-w_, z) for z in reversed(cote)]
    return u(w, z1) + u(w - ep, z1 - ep)[::-1]


def rr(x0, x1, z0, z1, r, n=4):
    """Rectangle à coins arrondis, (n+1)*4 points."""
    pts = []
    for cx, cz, a in ((x1 - r, z1 - r, 0), (x0 + r, z1 - r, 90), (x0 + r, z0 + r, 180), (x1 - r, z0 + r, 270)):
        pts += [(cx + r * math.cos(math.radians(a + 90 * i / n)), cz + r * math.sin(math.radians(a + 90 * i / n))) for i in range(n + 1)]
    return pts


def de_cote(m, debut, x):
    """Ce qui a été bâti dans le plan (u, z), face avant/arrière, passe sur un flanc : u devient y, à l'abscisse x."""
    m.transforme(debut, T(x, 0, 0, rz=PI / 2))


def panneau(m, sg, y0, y1, z0, z1, mat, W, ep=0.014, bas=None, n=7, **kw):
    """Flanc de carrosserie : tôle subdivisée (donc cabossable), un peu rentrée vers le haut ; bas(y) : bord inférieur."""
    sections = []
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        zb = bas(y) if bas else z0
        zs = [zb + (z1 - zb) * k / 5 for k in range(6)]
        ext = [(sg * (W - max(0.0, z - 1.05) * 0.045 - 0.012 * max(0.0, 0.8 - z)), y, z) for z in zs]
        ints = [(x - sg * ep, y, z) for x, y, z in ext]
        sections.append(ext + ints[::-1])
    return m.loft(sections, mat, var=0.0, lisse=True, **kw)


def vitre_cote(m, sg, x, y0, y1, z0, z1, cadre, nom, r=0.04, large=0.028):
    d = m.depuis()
    with m.ensemble(nom):
        m.anneau(rr(y0, y1, z0, z1, r), rr(y0 + large, y1 - large, z0 + large, z1 - large, max(0.008, r - large)), -0.011, 0.011, cadre, var=0.0, lisse=True)
    m.boite(y0 + large * 0.6, y1 - large * 0.6, -0.003, 0.003, z0 + large * 0.6, z1 - large * 0.6, "verre", var=0.0, groupe="verre_" + nom)
    de_cote(m, d, sg * x)


def roue_auto(m, x, y, r, frein=False):
    """Roue à 12 rayons de bois, jante d'acier, pneu à crampons."""
    sg = 1 if x > 0 else -1
    g = f"roue{round(x, 2)}_{round(y, 2)}"
    debut = m.depuis()
    c = (x, y, r - 0.005)
    with m.ensemble(g):
        pneu = [(r - 0.038 + 0.038 * math.cos(a), 0.033 * math.sin(a)) for a in (2 * PI * k / 14 for k in range(14))]
        m.tour(pneu, 56, "caoutchouc", centre=c, axe="x", lisse=True, var=0.0)
        for k in range(52):                                                   # sculpture : deux rangs de crampons décalés
            for rang, dx in enumerate((-0.014, 0.003)):
                a = 2 * PI * (k + 0.5 * rang) / 52
                V = []
                for rr_, da in ((r - 0.006, 0.030), (r + 0.0035, 0.022)):
                    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        ang = a + v * da + u * 0.006
                        V.append((c[0] + dx + (u > 0) * 0.012, c[1] + rr_ * math.cos(ang), c[2] + rr_ * math.sin(ang)))
                m.piece(V, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], "caoutchouc", biseau=0.0, var=0.0, fil=(1, 0, 0))
        m.tour([(r - 0.098, -0.022), (r - 0.090, -0.030), (r - 0.068, -0.032), (r - 0.068, 0.032), (r - 0.090, 0.030), (r - 0.098, 0.022)], 56, "email_noir", centre=c, axe="x", lisse=True, var=0.0)
        m.tour([(r - 0.128, -0.019), (r - 0.099, -0.019), (r - 0.099, 0.019), (r - 0.128, 0.019)], 56, "chene", centre=c, axe="x", lisse=True, var=0.1)
        for k in range(12):
            a = 2 * PI * (k + 0.5) / 12
            m.tube([(x, y + 0.062 * math.cos(a), c[2] + 0.062 * math.sin(a)), (x, y + 0.13 * math.cos(a), c[2] + 0.13 * math.sin(a)), (x, y + (r - 0.12) * math.cos(a), c[2] + (r - 0.12) * math.sin(a))],
                   0.019, "chene", 8, r1=0.012, var=0.22)
        m.tour([(0, -0.045), (0.070, -0.045), (0.082, -0.028), (0.082, 0.028), (0.070, 0.040), (0, 0.040)], 24, "email_noir", centre=c, axe="x", var=0.0)
        chapeau = [(0, 0.038), (0.036, 0.038), (0.036, 0.075), (0.028, 0.080), (0.022, 0.098), (0, 0.102)]
        m.tour(chapeau if sg > 0 else [(a, -b) for a, b in reversed(chapeau)], 8, "fer", centre=c, axe="x", var=0.0)
        for k in range(6):
            a = 2 * PI * k / 6
            m.rivet((x + sg * 0.040, y + 0.056 * math.cos(a), c[2] + 0.056 * math.sin(a)), (sg, 0, 0), "fer", 0.009)
        m.tube([(x + sg * 0.02, y, c[2] - (r - 0.095)), (x + sg * 0.052, y, c[2] - (r - 0.11))], 0.005, "laiton", 6)      # valve
        if frein:
            m.tour([(0, -0.02), (0.135, -0.02), (0.135, 0.02), (0.11, 0.028), (0, 0.028)], 28, "fer_rouille", centre=(x - sg * 0.055, y, c[2]), axe="x", lisse=True)
    for p in m.pieces[debut:]:                                                 # le pneu s'écrase au sol
        for q in p.V:
            q.z = max(q.z, 0.0)
    m.collision_points([(x + s * 0.045, y + r * math.cos(2 * PI * k / 10), max(0.0, r + r * math.sin(2 * PI * k / 10))) for s in (-1, 1) for k in range(10)])


def ressort(m, y, z_milieu, z_bout, demi, lames=6):
    """Ressort à lames transversal : lames de plus en plus courtes, jumelles aux bouts."""
    for k in range(lames):
        d = demi * (1 - k * 0.13)
        sections = []
        for i in range(13):
            x = -d + 2 * d * i / 12
            z = z_milieu - (z_milieu - z_bout) * (x / demi) ** 2 - k * 0.0085
            sections.append([(x, y - 0.026, z), (x, y + 0.026, z), (x, y + 0.026, z + 0.0075), (x, y - 0.026, z + 0.0075)])
        m.loft(sections, "fer", fil=(1, 0, 0), biseau=0.001)
    for sx in (-1, 1):
        for dy in (-0.033, 0.033):
            m.tube([(sx * demi, y + dy, z_bout + 0.012), (sx * (demi + 0.035), y + dy, z_bout - 0.035)], 0.008, "fer", 6)
    m.boite(-0.045, 0.045, y - 0.034, y + 0.034, z_milieu - lames * 0.0085 - 0.002, z_milieu + 0.012, "fer")


def mecanique(m, ya, yb, r, al, yfin):
    with m.ensemble("chassis"):
        for sg in (-1, 1):                                                     # longerons en C et leurs rivets
            x0 = sg * 0.355
            C = [(x0, 0.49), (x0 - sg * 0.045, 0.49), (x0 - sg * 0.045, 0.499), (x0 - sg * 0.009, 0.499), (x0 - sg * 0.009, 0.561), (x0 - sg * 0.045, 0.561), (x0 - sg * 0.045, 0.57), (x0, 0.57)]
            m.prisme(C, -1.50, yfin, "xz", "email_noir", fil=(0, 1, 0), biseau=0.0025)
            for y in (-1.44, -1.38, -0.72, -0.66, 0.32, 0.38, yfin - 0.1, yfin - 0.04):
                m.rivet((x0 + sg * 0.001, y, 0.53), (sg, 0, 0), r=0.009)
        for y in (-1.46, -0.70, 0.35, yfin - 0.07):
            m.boite(-0.346, 0.346, y - 0.03, y + 0.03, 0.502, 0.545, "email_noir", fil=[1, 0, 0])
        # essieu avant coudé, barre d'accouplement, fusées
        m.tube([(-0.63, ya, r - 0.01), (-0.50, ya, r - 0.075), (0.50, ya, r - 0.075), (0.63, ya, r - 0.01)], 0.026, "email_noir", 6, lisse=False)
        m.tube([(-0.60, ya + 0.14, r - 0.055), (0.60, ya + 0.14, r - 0.055)], 0.012, "fer", 8)
        for sg in (-1, 1):
            m.tube([(sg * 0.63, ya, r - 0.08), (sg * 0.63, ya, r + 0.05)], 0.022, "fer", 8)
            m.tube([(sg * 0.63, ya, r - 0.02), (sg * 0.68, ya, r - 0.005)], 0.025, "fer", 8)
            m.tube([(sg * 0.63, ya, r - 0.04), (sg * 0.60, ya + 0.14, r - 0.055)], 0.013, "fer", 8)
            m.tube([(sg * 0.54, ya, r - 0.06), (sg * 0.10, ya + 0.55, 0.47)], 0.012, "fer", 8)
        ressort(m, ya, 0.50, r - 0.02, 0.56)
        # pont arrière : trompettes, différentiel, tube de poussée, tirants
        m.tube([(-0.66, yb, r), (0.66, yb, r)], 0.038, "email_noir", 12)
        m.tour([(0, -0.09), (0.075, -0.075), (0.125, -0.025), (0.125, 0.025), (0.075, 0.075), (0, 0.09)], 24, "email_noir", centre=(0, yb, r), axe="y", lisse=True, var=0.0)
        for k in range(10):
            a = 2 * PI * k / 10
            m.rivet((0.105 * math.cos(a), yb + 0.05, r + 0.105 * math.sin(a)), (0, 1, 0), r=0.009)
        m.tube([(0, yb, r), (0, -0.25, 0.50)], 0.03, "email_noir", 10)
        for sg in (-1, 1):
            m.tube([(sg * 0.55, yb, r), (0, 0.05, 0.48)], 0.012, "fer", 8)
        ressort(m, yb + 0.13, 0.55, r + 0.035, 0.55)
        # bloc moteur, carter, ventilateur, échappement, réservoir, manivelle
        m.boite(-0.12, 0.12, -1.24, -0.84, 0.55, 0.84, "fer", biseau=0.02)
        for k in range(4):
            m.tube([(0.0, -1.19 + k * 0.1, 0.84), (0.0, -1.19 + k * 0.1, 0.885)], 0.018, "fer_rouille", 8, r1=0.008)
            m.tube([(-0.11, -1.19 + k * 0.1, 0.78), (-0.19, -1.19 + k * 0.1, 0.70), (-0.19, -0.92, 0.66)], 0.022, "fer_rouille", 8)
        carter = [[(-w, y, 0.55), (w, y, 0.55), (w * 0.7, y, z), (-w * 0.7, y, z)] for y, w, z in ((-1.25, 0.09, 0.45), (-1.1, 0.14, 0.37), (-0.8, 0.14, 0.37), (-0.45, 0.10, 0.41), (-0.25, 0.07, 0.47))]
        m.loft(carter, "fer", biseau=0.006)
        m.tour([(0.0, -0.006), (0.16, -0.006), (0.16, 0.006), (0.0, 0.006)], 8, "fer_rouille", centre=(0, -1.35, 0.82), axe="y")
        m.tube([(0, -1.36, 0.82), (0, -1.22, 0.80)], 0.022, "fer", 8)
        m.tube([(-0.19, -0.92, 0.66), (-0.23, -0.72, 0.44), (-0.23, 0.15, 0.42)], 0.023, "fer_rouille", 10)
        m.tube([(-0.23, 0.15, 0.42), (-0.23, 0.66, 0.42)], 0.078, "fer_rouille", 14)
        for y in (0.17, 0.64):
            m.tube([(-0.23, y, 0.42), (-0.23, y + 0.012, 0.42)], 0.086, "fer", 14)
        m.tube([(-0.23, 0.66, 0.42), (-0.23, yfin - 0.1, 0.40), (-0.23, yfin + 0.09, 0.39)], 0.022, "fer_rouille", 10)
        m.tube([(-0.40, 0.05, 0.66), (0.40, 0.05, 0.66)], 0.10, "email_noir", 16)
        m.tube([(0, -1.50, 0.46), (0, -1.62, 0.46), (0, -1.625, 0.35), (0, -1.70, 0.35)], 0.011, "fer", 8)
        m.tube([(0, -1.70, 0.35), (0, -1.745, 0.35)], 0.019, "chene", 8)


def avant(m, peint, calandre):
    """Radiateur à nid d'abeilles, capot à charnière et ouïes, phares."""
    with m.ensemble("radiateur"):
        m.anneau(arche(0.262, 0.56, 1.215, 0.10), arche(0.207, 0.615, 1.145, 0.09), -1.525, -1.43, calandre, var=0.0, lisse=True, biseau=0.01)
        m.prisme(arche(0.207, 0.615, 1.145, 0.09), -1.478, -1.47, "xz", "sombre", var=0.0, biseau=0.0)
        haut = lambda x: 1.055 + 0.09 * math.sqrt(max(0.0, 1 - (x / 0.207) ** 2))
        for k in range(-19, 20):
            x = k * 0.0103
            m.boite(x - 0.0011, x + 0.0011, -1.500, -1.479, 0.617, haut(x) - 0.004, "fer", biseau=0.0, var=0.25)
        z = 0.64
        while z < 1.10:
            w = 0.204 if z < 1.055 else 0.207 * math.sqrt(max(0.02, 1 - ((z - 1.055) / 0.09) ** 2))
            m.boite(-w, w, -1.497, -1.489, z - 0.0016, z + 0.0016, "fer", biseau=0.0)
            z += 0.024
        m.tour([(0, 0), (0.032, 0), (0.034, 0.022), (0.02, 0.03), (0, 0.032)], 12, "laiton", centre=(0, -1.475, 1.213), var=0.0)
        m.tube([(0, -1.475, 1.24), (0, -1.475, 1.275)], 0.007, "laiton", 8)
        m.tour([(0, -0.009), (0.032, -0.009), (0.036, 0), (0.032, 0.009), (0, 0.009)], 20, "laiton", centre=(0, -1.475, 1.305), axe="y", lisse=True, var=0.0)
        m.tour([(0, -0.011), (0.024, -0.011), (0.024, -0.0095), (0, -0.0095)], 20, "peint_blanc", centre=(0, -1.475, 1.305), axe="y", var=0.0)
        m.texte("Delta", (0, -1.526, 1.178), 0.044, "laiton", 0.2)
    d = m.depuis()
    with m.ensemble("capot"):
        sections = []
        for i in range(8):
            t = i / 7
            y = -1.427 + (0.625) * t
            sections.append([(x, y, z) for x, z in coque(0.255 + 0.085 * t, 0.665, 1.20 + 0.085 * t, 0.007, 0.09 + 0.02 * t)])
        m.loft(sections, peint, var=0.0, lisse=True, biseau=0.0015)
        m.cabosse(d, 0.0022, 8.0)
        m.tube([(0, -1.43, 1.203), (0, -0.80, 1.288)], 0.0065, "fer", 8)
        for sg in (-1, 1):
            w = lambda y: sg * (0.255 + 0.085 * (y + 1.427) / 0.625)
            for k in range(10):                                                # ouïes
                y = -1.34 + k * 0.042
                m.prisme([(w(y), y), (w(y) + sg * 0.012, y + 0.014), (w(y) + sg * 0.012, y + 0.018), (w(y), y + 0.022)], 0.76, 1.00, "xy", peint, var=0.0, biseau=0.002, fil=(0, 0, 1))
                m.boite(*sorted((w(y), w(y) + sg * 0.0025)), y + 0.023, y + 0.031, 0.765, 0.995, "sombre", biseau=0.0, var=0.0)
            for y in (-1.33, -0.90):                                           # grenouillères
                m.boite(*sorted((w(y), w(y) + sg * 0.012)), y - 0.014, y + 0.014, 0.69, 0.735, "fer")
                m.tube([(w(y) + sg * 0.016, y, 0.715), (w(y) + sg * 0.016, y, 0.665), (w(y) + sg * 0.004, y, 0.645)], 0.0045, "fer", 6)
            m.tube([(w(-1.42) + sg * 0.002, -1.42, 0.665), (w(-0.81) + sg * 0.002, -0.81, 0.665)], 0.006, "email_noir", 6)
    for sg in (-1, 1):
        m.prisme([(sg * 0.30, 0.49), (sg * 0.315, 0.49), (sg * 0.345, 0.66), (sg * 0.33, 0.66)], -1.42, -0.80, "xz", "email_noir", fil=(0, 1, 0), groupe="chassis")
    for sg in (-1, 1):                                                         # phares
        with m.ensemble(f"phare{sg}"):
            c = (sg * 0.405, -1.50, 0.94)
            m.tour([(0, 0.125), (0.05, 0.115), (0.092, 0.07), (0.108, -0.01), (0.108, -0.045), (0.096, -0.045), (0.085, -0.01), (0, 0.04)], 28, "email_noir", centre=c, axe="y", lisse=True, var=0.0)
            m.tour([(0.093, -0.062), (0.106, -0.064), (0.115, -0.050), (0.110, -0.042), (0.096, -0.044)], 32, "laiton", centre=c, axe="y", lisse=True, var=0.0)
            m.tour([(0, 0.030), (0.040, 0.012), (0.084, -0.030), (0.085, -0.026), (0.042, 0.018), (0, 0.036)], 28, "laiton", centre=c, axe="y", lisse=True, var=0.0)
            m.tour([(0, -0.006), (0.011, 0.0), (0.012, 0.014), (0, 0.018)], 10, "peint_creme", centre=c, axe="y", lisse=True)
            m.tube([(c[0], c[1] + 0.012, c[2]), (c[0], c[1] + 0.045, c[2])], 0.007, "laiton", 6)
            m.tour([(0, -0.064), (0.05, -0.061), (0.094, -0.050), (0.094, -0.047), (0.05, -0.058), (0, -0.061)], 32, "verre", centre=c, axe="y", lisse=True, var=0.0)
            for k in range(-3, 4):
                h = math.sqrt(0.09 ** 2 - (k * 0.023) ** 2) * 0.9
                m.boite(c[0] + k * 0.023 - 0.0018, c[0] + k * 0.023 + 0.0018, c[1] - 0.063, c[1] - 0.0615, c[2] - h, c[2] + h, "verre", biseau=0.0, var=0.0)
            m.tube([(sg * 0.355, -1.47, 0.56), (sg * 0.39, -1.48, 0.70), (c[0], -1.47, c[2] - 0.10)], 0.017, "email_noir", 10)


def aile_av(m, sg, ya, r, peint, al):
    Ra = r + 0.085
    arc = [(ya - Ra * math.cos(math.radians(a)), r + Ra * math.sin(math.radians(a))) for a in range(20, 130, 9)]
    chemin = [(ya - 0.50, 0.475), (ya - 0.485, 0.53)] + arc + [(ya + 0.45, 0.66), (ya + 0.58, 0.52), (ya + 0.68, 0.415), (ya + 0.77, 0.385), (ya + 0.82, 0.385)]
    aile(m, sg, chemin, peint, f"aile_av{sg}")
    with m.ensemble(f"aile_av{sg}"):
        m.tube([(sg * 0.36, ya + 0.05, 0.55), (sg * 0.50, ya + 0.08, 0.68), (sg * 0.66, ya + 0.05, r + Ra - 0.035)], 0.009, "email_noir", 8)


def aile_ar(m, sg, yb, r, peint):
    Ra = r + 0.09
    arc = [(yb - Ra * math.cos(math.radians(a)), r + Ra * math.sin(math.radians(a))) for a in range(32, 156, 9)]
    chemin = [(yb - 0.57, 0.385), (yb - 0.52, 0.40), (yb - 0.47, 0.50)] + arc + [(yb + 0.49, 0.56)]
    aile(m, sg, chemin, peint, f"aile_ar{sg}")
    with m.ensemble(f"aile_ar{sg}"):
        m.tube([(sg * 0.36, yb - 0.12, 0.54), (sg * 0.55, yb - 0.10, 0.70), (sg * 0.64, yb - 0.08, r + Ra - 0.02)], 0.009, "email_noir", 8)


def aile(m, sg, chemin, peint, nom):
    """Garde-boue : tôle bombée de 22 cm balayée le long du chemin (y, z), bord roulé."""
    us = [-0.11 + 0.22 * i / 8 for i in range(9)]
    haut = [(u, 0.036 * (1 - (u / 0.11) ** 2) - 0.018) for u in us]

    def section(t):
        k = 1.0 - 0.45 * max(0.0, (0.08 - t) / 0.08) - 0.3 * max(0.0, (t - 0.94) / 0.06)     # bouts arrondis
        return [(u * k, v + 0.0065) for u, v in haut] + [(u * k, v) for u, v in reversed(haut)]
    d = m.depuis()
    with m.ensemble(nom):
        m.balayage(chemin, section, sg * 0.70, peint, var=0.0, lisse=True, biseau=0.0015)
        for u in (-0.11, 0.11):
            pts = []
            for i, (y, z) in enumerate(chemin[1:-1], 1):
                a, b = chemin[i - 1], chemin[i + 1]
                ty, tz = b[0] - a[0], b[1] - a[1]
                k = math.hypot(ty, tz)
                pts.append((sg * 0.70 + u, y - tz / k * -0.0145, z + ty / k * -0.0145))
            m.tube(pts, 0.008, peint, 8, var=0.0)
        m.cabosse(d, 0.0035, 6.0)


def marchepieds(m, ya, yb, peint, bout=None):
    """bout : fin des marchepieds (camionnette : sous la cabine seulement, le châssis reste à jour sous le plateau)."""
    y0, y1 = ya + 0.80, yb - 0.55 if bout is None else bout
    for sg in (-1, 1):
        with m.ensemble(f"marche{sg}"):
            x0, x1 = sorted((sg * 0.585, sg * 0.815))
            m.boite(x0, x1, y0, y1, 0.362, 0.384, "email_noir", fil=[0, 1, 0], biseau=0.004)
            for k in range(6):
                xx = x0 + 0.035 + k * 0.030
                m.boite(xx, xx + 0.016, y0 + 0.07, y1 - 0.07, 0.3845, 0.3895, "caoutchouc", biseau=0.0015)
            xe = sg * 0.815
            m.boite(*sorted((xe, xe + sg * 0.008)), y0, y1, 0.356, 0.392, "fer", fil=[0, 1, 0])
            for y in [y0 + 0.05 + i * (y1 - y0 - 0.1) / 6 for i in range(7)]:
                m.rivet((xe + sg * 0.008, y, 0.374), (sg, 0, 0), r=0.006)
            for y in (y0 + 0.15, y1 - 0.15):
                m.tube([(sg * 0.35, y, 0.51), (sg * 0.55, y, 0.355), (sg * 0.78, y, 0.355)], 0.012, "fer", 8)
        d = m.depuis()
        with m.ensemble(f"tablier{sg}"):                                        # bavolet entre marchepied et caisse
            sections = [[(sg * 0.580, y, 0.435), (sg * 0.555, y, 0.645), (sg * 0.543, y, 0.645), (sg * 0.568, y, 0.435)] for y in [y0 - 0.12 + i * (y1 - y0 + 0.2) / 9 for i in range(10)]]
            m.loft(sections, peint, var=0.0, lisse=True)
            m.cabosse(d, 0.003, 7.0)


def porte_auto(m, sg, nom, y0, y1, z0, z1, peint, W, ferme):
    """Porte : jeu tout autour, moulure, poignée, deux charnières, rivets ; fenêtre si la caisse est fermée."""
    j = 0.006
    d = m.depuis()
    with m.ensemble(nom):
        panneau(m, sg, y0 + j, y1 - j, z0 + j, z1 - j, peint, W + 0.002, n=6)
        m.cabosse(d, 0.0022, 9.0)
        x = lambda z: sg * (W + 0.002 - max(0.0, z - 1.05) * 0.045 - 0.012 * max(0.0, 0.8 - z) + 0.002)
        a, b, c, e = y0 + 0.075, y1 - 0.075, z0 + 0.10, z1 - 0.07
        m.tube([(x(c), a, c), (x(c), b, c), (x(e), b, e), (x(e), a, e), (x(c), a, c)], 0.0065, peint, 6, var=0.0)
        zh = z1 - 0.12
        m.tube([(x(zh), y1 - 0.13, zh), (x(zh) + sg * 0.028, y1 - 0.13, zh), (x(zh) + sg * 0.030, y1 - 0.045, zh)], 0.0085, "laiton", 8)
        m.tube([(x(zh), y1 - 0.13, zh), (x(zh) + sg * 0.008, y1 - 0.13, zh)], 0.022, "laiton", 12)
        for zz in (z0 + 0.13, z1 - 0.15):
            m.tube([(x(zz) + sg * 0.004, y0 + 0.004, zz - 0.045), (x(zz) + sg * 0.004, y0 + 0.004, zz + 0.045)], 0.009, "fer", 8)
            m.boite(*sorted((x(zz), x(zz) + sg * 0.005)), y0 + 0.012, y0 + 0.058, zz - 0.022, zz + 0.022, "fer")
            for dz in (-0.012, 0.012):
                m.rivet((x(zz) + sg * 0.005, y0 + 0.044, zz + dz), (sg, 0, 0), r=0.0048)
    if ferme:
        vitre_cote(m, sg, W - 0.030, y0 + 0.012, y1 - 0.012, z1 + 0.004, 1.875, peint, f"fenetre{nom}", r=0.05, large=0.045)


def interieur(m, y0, y1, W, bancs, bois):
    n = max(6, int(2 * W / 0.14))
    with m.ensemble("plancher"):
        for i in range(n):
            x = -W + 0.02 + (i + 0.5) * (2 * W - 0.04) / n
            m.planche((x, y0 + 0.04, 0.625), (x, y1 - 0.02, 0.625), (2 * W - 0.04) / n - 0.004, 0.022, bois, dehors=(0, 0, 1), jeu=0.5)
    for k, ys in enumerate(bancs):                                              # banquettes de cuir à boudins
        with m.ensemble(f"siege{k}"):
            m.boite(-W + 0.05, W - 0.05, ys - 0.40, ys, 0.637, 0.80, "cypres_sombre")
            boudin = lambda x: abs(math.sin((x + W) / (2 * W - 0.11) * 9 * PI)) ** 0.45     # neuf plis capitonnés
            xs = [-W + 0.055 + (2 * W - 0.11) * i / 90 for i in range(91)]
            assise, dossier = [], []
            for x in xs:
                h = 0.032 * boudin(x) + m.r.uniform(-.0015, .0015)
                assise.append([(x, ys - 0.42, 0.80), (x, ys - 0.43, 0.84), (x, ys - 0.40, 0.865 + h), (x, ys - 0.26, 0.868 + h * 1.15), (x, ys - 0.10, 0.860 + h * 0.6), (x, ys - 0.07, 0.80)])
                pr = [(0.0, 0.89), (-0.035 - h, 0.93), (-0.050 - h * 1.15, 1.08), (-0.040 - h, 1.24), (-0.025 - h * 0.6, 1.33), (0.02, 1.362), (0.045, 1.33)]
                pr = [(ys - 0.055 + d + (z - 0.89) * 0.14, z) for d, z in pr] + [(ys - 0.005, 0.89)]
                dossier.append([(x, y, z) for y, z in pr])
            m.loft(assise, "cuir", lisse=True, biseau=0.004, var=0.0, fil=(1, 0, 0))
            m.loft(dossier, "cuir", lisse=True, biseau=0.004, var=0.0, fil=(1, 0, 0))
            for i in range(1, 9):
                x = -W + 0.055 + (2 * W - 0.11) * i / 9
                for z in (1.03, 1.21):
                    m.rivet((x, ys - 0.094 + (z - 0.89) * 0.14, z), (0, -1, 0.14), "cuir", 0.014)
            m.tube([(-W + 0.05, ys - 0.005, 1.37), (W - 0.05, ys - 0.005, 1.37)], 0.024, "cuir", 10, var=0.05)
            m.tube([(-W + 0.05, ys - 0.42, 0.80), (W - 0.05, ys - 0.42, 0.80)], 0.011, "cuir", 8)
    yd = y0 + 0.045
    with m.ensemble("tableau"):
        m.boite(-W + 0.06, W - 0.06, yd - 0.022, yd, 1.10, 1.30, "chene", biseau=0.006)
        for x, rg in ((0.02, 0.055), (-0.14, 0.032)):
            m.tour([(rg - 0.010, 0), (rg, 0), (rg, 0.014), (rg - 0.008, 0.017)], 24, "laiton", centre=(x, yd, 1.20), axe="y", lisse=True, var=0.0)
            m.tour([(0, 0.003), (rg - 0.009, 0.003), (rg - 0.009, 0.006), (0, 0.006)], 24, "peint_creme", centre=(x, yd, 1.20), axe="y", var=0.0)
            m.tube([(x, yd + 0.008, 1.20), (x - rg * 0.45, yd + 0.008, 1.20 + rg * 0.35)], 0.0022, "sombre", 5)
            m.tour([(0, 0.012), (rg - 0.008, 0.012), (rg - 0.008, 0.013), (0, 0.013)], 24, "verre", centre=(x, yd, 1.20), axe="y", var=0.0)
        m.boite(0.11, 0.17, yd, yd + 0.012, 1.17, 1.23, "laiton")
        for x in (-0.28, 0.21):
            m.tube([(x, yd, 1.16), (x, yd + 0.035, 1.16)], 0.006, "fer", 8)
            m.tube([(x, yd + 0.035, 1.16), (x, yd + 0.05, 1.16)], 0.015, "cuir", 10)
    with m.ensemble("volant"):                                                  # conduite à gauche (+x)
        pied, tete = (0.27, y0 - 0.02, 0.80), (0.27, y0 + 0.40, 1.33)
        m.tube([pied, tete], 0.019, "fer", 10)
        d = m.depuis()
        m.tour([(0.182, -0.014), (0.196, -0.019), (0.212, -0.012), (0.214, 0.006), (0.200, 0.016), (0.184, 0.012)], 40, "cypres_sombre", lisse=True, var=0.0)
        for a in (0.5, 2.07, 3.64, 5.21):
            m.tube([(0, 0, -0.03), (0.188 * math.cos(a), 0.188 * math.sin(a), 0)], 0.009, "laiton", 8)
        m.tour([(0, -0.05), (0.035, -0.045), (0.04, -0.02), (0, -0.015)], 16, "laiton", var=0.0)
        for sg in (-1, 1):
            m.tube([(0, 0, -0.075), (sg * 0.15, -0.03, -0.07)], 0.0055, "fer", 6)
        m.transforme(d, T(*tete, rx=-math.atan2(tete[1] - pied[1], tete[2] - pied[2])))
    with m.ensemble("commandes"):
        for x in (0.17, 0.27, 0.37):                                            # trois pédales
            m.tube([(x, y0 + 0.02, 0.63), (x, y0 + 0.10, 0.72), (x, y0 + 0.13, 0.775)], 0.011, "fer", 8)
            m.boite(x - 0.033, x + 0.033, y0 + 0.118, y0 + 0.142, 0.755, 0.815, "fer_rouille", biseau=0.008)
        m.tube([(0.47, y0 + 0.52, 0.63), (0.48, y0 + 0.40, 1.08)], 0.012, "fer", 8)
        m.tube([(0.48, y0 + 0.40, 1.08), (0.482, y0 + 0.37, 1.18)], 0.019, "cuir", 10)


def parebrise(m, y, zt, W, cadre):
    with m.ensemble("parebrise"):
        for sg in (-1, 1):
            m.tube([(sg * (W - 0.012), y, 1.31), (sg * (W - 0.035), y + 0.015, zt)], 0.019, cadre, 8, var=0.0)
            for z in (1.62, 1.66):
                m.rivet((sg * (W + 0.002), y + 0.004, z), (sg, 0, 0), "laiton", 0.011)
        for k, (z0, z1, incl) in enumerate(((1.345, 1.625, 0.0), (1.640, zt - 0.025, 0.14))):
            d = m.depuis()
            w = W - 0.035 - k * 0.012
            m.anneau(rr(-w, w, z0, z1, 0.035), rr(-w + 0.022, w - 0.022, z0 + 0.022, z1 - 0.022, 0.015), -0.010, 0.010, cadre, var=0.0, lisse=True)
            m.boite(-w + 0.012, w - 0.012, -0.0028, 0.0028, z0 + 0.012, z1 - 0.012, "verre", var=0.0, groupe=f"vitre_av{k}")
            m.transforme(d, T(0, y + 0.008, z1) @ T(rx=-incl) @ T(0, 0, -z1))


def toit_ferme(m, y0, y1, zt, W):
    """Pavillon bombé couvert de toile cirée, baguette et clous sur le pourtour."""
    with m.ensemble("toit"):
        ys = [y0 - 0.13, y0 - 0.05, y0 + 0.08] + [y0 + 0.08 + (y1 - y0 - 0.1) * i / 5 for i in range(1, 5)] + [y1 - 0.03, y1 + 0.05]
        sections = []
        for i, y in enumerate(ys):
            bout = min(1.0, min(y - ys[0], ys[-1] - y) / 0.16)
            w = (W + 0.03) * (0.955 + 0.045 * bout)
            zz = zt - 0.028 * (1 - bout)
            xs = [-w + 2 * w * k / 12 for k in range(13)]
            dessus = [(x, y, zz + 0.012 + 0.075 * (1 - abs(x / w) ** 3.2)) for x in xs]
            dessous = [(x, y, zz - 0.012 + 0.045 * (1 - abs(x / w) ** 3.2)) for x in xs]
            sections.append(dessus + dessous[::-1])
        m.loft(sections, "toile_noire", var=0.0, lisse=True, biseau=0.006)
        w = W + 0.033
        for sg in (-1, 1):
            m.tube([(sg * (w * 0.955 if y in (ys[0], ys[-1]) else w), y, zt - (0.028 if y in (ys[0], ys[-1]) else 0.001)) for y in ys], 0.011, "email_noir", 8, var=0.0)
            y = y0
            while y < y1:
                m.rivet((sg * (w + 0.010), y, zt), (sg, 0, 0), "laiton", 0.0065)
                y += 0.085


def capote(m, y0, y1, W, pliee):
    """Capote de toile d'une torpédo : dressée sur ses arceaux, ou repliée derrière la banquette."""
    with m.ensemble("capote"):
        if pliee:
            for k, (dy, dz, rr_) in enumerate(((0.02, 1.27, 0.062), (0.10, 1.33, 0.055), (0.03, 1.40, 0.048), (0.13, 1.42, 0.040), (0.07, 1.47, 0.034))):
                pts = [(-W - 0.02 + (2 * W + 0.04) * i / 8, y1 + dy + m.r.uniform(-.015, .015), dz + m.r.uniform(-.014, .014) - 0.03 * (abs(i - 4) / 4) ** 2) for i in range(9)]
                m.tube(pts, rr_, "toile_noire", 10, var=0.12)
            for x in (-0.35, 0.35):
                m.tube([(x, y1 - 0.03, 1.22), (x, y1 + 0.12, 1.52), (x, y1 + 0.17, 1.30)], 0.008, "cuir", 6)
        else:
            sts = [(y0 - 0.10, 1.965), (y0 + 0.15, 1.955), (y0 + 0.42, 1.99), (y0 + 0.75, 1.962), (y0 + 1.10, 1.995), (y0 + 1.45, 1.960), (y1 - 0.25, 1.975), (y1 - 0.02, 1.90), (y1 + 0.13, 1.70), (y1 + 0.17, 1.27)]
            sections = []
            for y, z in sts:
                xs = [-W - 0.02 + (2 * W + 0.04) * k / 12 for k in range(13)]
                haut = [(x, y, z - 0.085 * abs(x / (W + 0.02)) ** 4 + 0.004 * math.sin(k * 2.1 + y * 9)) for k, x in enumerate(xs)]
                bas = [(x, y - (0.012 if z < 1.8 else 0.0), h - (0.012 if z >= 1.8 else 0.0)) for x, _, h in haut]
                sections.append(haut + bas[::-1])
            m.loft(sections, "toile_noire", var=0.0, lisse=True, biseau=0.003)
            d = m.depuis()
            m.anneau(rr(-0.24, 0.24, 1.55, 1.73, 0.04), rr(-0.21, 0.21, 1.575, 1.705, 0.02), -0.008, 0.008, "cuir", var=0.0)
            m.boite(-0.225, 0.225, -0.002, 0.002, 1.56, 1.72, "verre", var=0.0, groupe="lunette")
            m.transforme(d, T(0, y1 + 0.165, 0))
        for y, z in ((y0 + 0.42, 1.962), (y0 + 1.10, 1.967), (y1 - 0.25, 1.947)):
            if not pliee:
                xs = [-W - 0.012 + (2 * W + 0.024) * k / 10 for k in range(11)]
                m.tube([(x, y, z - 0.085 * abs(x / (W + 0.02)) ** 4 - 0.004) for x in xs], 0.012, "chene", 8)
        for sg in (-1, 1):
            if not pliee:
                for y, z in ((y0 + 0.42, 1.88), (y0 + 1.10, 1.885), (y1 - 0.25, 1.86)):
                    m.tube([(sg * (W + 0.008), y1 - 0.28, 1.20), (sg * (W + 0.01), y, z)], 0.0095, "email_noir", 8)
                m.tube([(sg * (W - 0.012), y0 - 0.09, 1.862), (sg * (W - 0.022), y0 - 0.015, 1.80)], 0.008, "cuir", 6)


def plaque(m, x, y, z, texte_, arriere=False):
    with m.ensemble("plaque_ar" if arriere else "plaque_av"):
        d = m.depuis()
        m.boite(-0.17, 0.17, -0.004, 0.004, -0.06, 0.06, "peint_bleu", biseau=0.002)
        m.anneau(rr(-0.166, 0.166, -0.056, 0.056, 0.012), rr(-0.158, 0.158, -0.048, 0.048, 0.008), -0.007, -0.0042, "peint_creme", var=0.0)
        m.texte("LOUISIANA 1924", (0, -0.0045, 0.028), 0.017, "peint_creme", 0.29, serif=False, epais=0.003)
        m.texte(texte_, (0, -0.0045, -0.014), 0.050, "peint_creme", 0.29, serif=False, epais=0.003)
        for sx in (-0.14, 0.14):
            m.rivet((sx, -0.004, 0.035), (0, -1, 0), "fer", 0.007)
        m.transforme(d, T(x, y, z, rz=PI if arriere else 0.0))


def vehicule(m, v):
    g, peint, bois = v["genre"], v["peinture"], v["bois_plateau"]
    al = v["allonge"] if g == "camionnette" else 0.0
    debut, nc = m.depuis(), len(m.colliders)
    r = 0.39
    ya, yb = -1.28, 1.24 + al
    W = 0.56
    zc_toit = 1.945
    ferme = g != "torpedo"
    y0 = -0.56
    y1 = {"camionnette": 0.42, "berline": 1.38, "torpedo": 1.38}[g]
    yfin = (1.74 + al) if g == "camionnette" else 1.56
    for y, frein in ((ya, False), (yb, True)):
        for sx in (-1, 1):
            roue_auto(m, sx * 0.71, y, r, frein)
    mecanique(m, ya, yb, r, al, yfin)
    avant(m, peint, "laiton" if g == "torpedo" else "email_noir")
    for sg in (-1, 1):
        aile_av(m, sg, ya, r, "email_noir", al)
        aile_ar(m, sg, yb, r, "email_noir")
    marchepieds(m, ya, yb, "email_noir", y1 + 0.06 if g == "camionnette" else None)
    # auvent entre capot et pare-brise
    d = m.depuis()
    with m.ensemble("auvent"):
        secs = []
        for y, w, z0, z1, h in ((-0.805, 0.342, 0.66, 1.288, 0.11), (-0.72, 0.45, 0.64, 1.325, 0.11), (-0.64, 0.535, 0.63, 1.34, 0.10), (-0.555, W, 0.63, 1.345, 0.09)):
            secs.append([(x, y, z) for x, z in coque(w, z0, z1, 0.012, h)])
        m.loft(secs, peint, var=0.0, lisse=True, biseau=0.0025)
        m.cabosse(d, 0.002, 7.0)
        for x, z in coque(0.342, 0.70, 1.288, 0.012, 0.11)[1:18]:
            m.rivet((x * 1.012, -0.79, z + 0.004), (x, 0, max(0.0, z - 1.17) * 3), "fer", 0.0065)
        m.tour([(0, 0), (0.042, 0), (0.044, 0.02), (0.03, 0.028), (0, 0.03)], 8, "laiton", centre=(0, -0.66, 1.335), var=0.0)
    m.prisme(arche(0.33, 0.62, 1.27, 0.11), -0.81, -0.795, "xz", "cypres_sombre", var=0.0, groupe="auvent")
    for sg in (-1, 1):                                                          # lanternes de tablier
        with m.ensemble(f"lanterne{sg}"):
            x = sg * 0.625
            m.tube([(sg * 0.54, -0.66, 1.12), (x, -0.66, 1.17)], 0.009, "email_noir", 8)
            m.boite(x - 0.032, x + 0.032, -0.695, -0.63, 1.17, 1.27, "email_noir", biseau=0.008)
            m.boite(x - 0.024, x + 0.024, -0.699, -0.6955, 1.185, 1.255, "verre", var=0.0)
            m.tour([(0, 0), (0.042, 0), (0.02, 0.03), (0, 0.045)], 12, "email_noir", centre=(x, -0.662, 1.27), var=0.0)
    with m.ensemble("klaxon"):
        m.tube([(0.545, -0.545, 1.23), (0.625, -0.60, 1.10)], 0.008, "fer", 8)
        m.tour([(0.012, 0.10), (0.02, 0.0), (0.035, -0.07), (0.062, -0.115), (0.058, -0.118), (0.03, -0.072), (0.014, 0.0), (0.006, 0.10)], 20, "laiton", centre=(0.66, -0.66, 1.10), axe="y", lisse=True, var=0.0)
        m.tour([(0, 0.095), (0.034, 0.11), (0.038, 0.14), (0.028, 0.17), (0, 0.175)], 16, "cuir", centre=(0.66, -0.66, 1.10), axe="y", lisse=True)
    parebrise(m, -0.565, zc_toit if ferme else 1.862, W, "email_noir" if g != "torpedo" else "laiton")
    interieur(m, y0, y1, W - 0.015, [y1 - 0.03] if g == "camionnette" else [0.42, y1 - 0.03], bois)
    # flancs et portes
    if g == "camionnette":
        portes = [(y0 + 0.14, y0 + 0.86)]
    else:
        portes = [(y0 + 0.13, y0 + 0.86), (y0 + 0.97, y0 + 1.70)]
    z_porte = 1.30 if ferme else 1.23
    for sg in (-1, 1):
        dd = m.depuis()
        with m.ensemble(f"flanc{sg}"):
            precedent = y0
            for k, (a, b) in enumerate(portes):
                panneau(m, sg, precedent, a, 0.625, z_porte, peint, W, n=2)
                panneau(m, sg, a, b, 0.625, 0.70, peint, W, n=3)                  # bas de caisse sous la porte
                precedent = b
            panneau(m, sg, precedent, y1, 0.625, z_porte, peint, W, n=2)
            m.tube([(sg * (W - 0.008), y0, z_porte + 0.004), (sg * (W - 0.008), y1, z_porte + 0.004)], 0.011, peint, 8, var=0.0)
            m.cabosse(dd, 0.002, 9.0)
            y = y0 + 0.04
            while y < y1:
                m.rivet((sg * (W - 0.001), y, 0.655), (sg, 0, 0), "fer", 0.0055)
                y += 0.09
        for k, (a, b) in enumerate(portes):
            porte_auto(m, sg, f"porte{sg}_{k}", a, b, 0.70, z_porte, peint, W, ferme)
        if ferme:
            with m.ensemble(f"montants{sg}"):
                pos = [y0 + 0.01] + [v_ for a, b in portes for v_ in (a, b)] + [y1 - 0.01]
                for a, b in zip(pos[::2], pos[1::2]):
                    xa, xb = sg * (W - 0.011), sg * (W - 0.040)
                    if b - a > 0.16:                                             # custode vitrée
                        for u, w_ in ((a, a + 0.045), (b - 0.045, b)):
                            m.boite(*sorted((xa, xa - sg * 0.022)), u, w_, z_porte, 1.90, peint, var=0.0)
                        vitre_cote(m, sg, W - 0.030, a + 0.047, b - 0.047, z_porte + 0.03, 1.875, peint, f"custode{sg}_{round(a, 2)}", large=0.035)
                    else:
                        m.boite(*sorted((xa - sg * 0.006, xb)), a, b, z_porte, 1.90, peint, var=0.0)
                m.boite(*sorted((sg * (W - 0.012), sg * (W - 0.048))), y0, y1, 1.882, zc_toit + 0.012, peint, var=0.0, fil=[0, 1, 0])
    # dos
    d = m.depuis()
    with m.ensemble("dos"):
        if g == "camionnette":
            m.anneau(rr(-W + 0.004, W - 0.004, 0.64, 1.91, 0.05), rr(-0.30, 0.30, 1.36, 1.72, 0.07), y1 - 0.016, y1, peint, var=0.0, lisse=True)
            m.boite(-0.30, 0.30, y1 - 0.009, y1 - 0.005, 1.36, 1.72, "verre", var=0.0, groupe="lunette")
        else:
            secs = []
            for i in range(13):
                x = -W + 0.004 + (2 * W - 0.008) * i / 12
                bombe = 0.16 * (1 - abs(x / W) ** 4)
                pr = [(y1 + bombe * a, z) for a, z in ((0.35, 0.64), (0.8, 0.76), (1.0, 0.95), (0.85, 1.12), (0.5, z_porte - 0.04), (0.0, z_porte))]
                secs.append([(x, y, z) for y, z in pr] + [(x, y - 0.014, z) for y, z in reversed(pr)])
            m.loft(secs, peint, var=0.0, lisse=True, biseau=0.0025)
            m.cabosse(d, 0.0025, 8.0)
            if ferme:
                m.anneau(rr(-W + 0.03, W - 0.03, z_porte, 1.91, 0.04), rr(-0.34, 0.34, 1.44, 1.76, 0.09), y1 - 0.016, y1, peint, var=0.0, lisse=True)
                m.boite(-0.34, 0.34, y1 - 0.009, y1 - 0.005, 1.44, 1.76, "verre", var=0.0, groupe="lunette")
    if ferme:
        toit_ferme(m, y0, y1, zc_toit, W)
    else:
        capote(m, y0, y1, W, v["capote"] == "pliee")
    if g == "camionnette":
        plateau(m, 0.50, 1.80 + al, bois)
        y_ar = 1.82 + al
        plaque(m, 0.33, y_ar, 0.56, "28-116", True)
    else:
        with m.ensemble("secours"):                                             # roue de secours sur son support
            c = (0, y1 + 0.265, 0.93)
            pneu = [(0.352 - 0.0 + 0.038 * math.cos(a), 0.038 * math.sin(a)) for a in (2 * PI * k / 14 for k in range(14))]
            m.tour([(a - 0.0, b) for a, b in pneu], 56, "caoutchouc", centre=c, axe="y", lisse=True, var=0.0)
            m.tour([(0.295, -0.028), (0.318, -0.028), (0.318, 0.028), (0.295, 0.028)], 56, "email_noir", centre=c, axe="y", lisse=True, var=0.0)
            for sx in (-1, 1):
                m.tube([(sx * 0.33, yfin - 0.05, 0.54), (sx * 0.22, y1 + 0.27, 0.72)], 0.016, "email_noir", 8)
                m.tube([(sx * 0.22, y1 + 0.27, 0.72), (sx * 0.22, y1 + 0.20, 0.96)], 0.014, "email_noir", 8)
                m.tube([(sx * 0.17, y1 + 0.265, 0.71), (sx * 0.17, y1 + 0.265, 1.15)], 0.009, "cuir", 6)
        y_ar = y1 + 0.34
        plaque(m, 0.36, yfin + 0.03, 0.56, "37-914", True)
    plaque(m, 0.0, -1.565, 0.505, "37-914" if g != "camionnette" else "28-116")
    with m.ensemble("feu_arriere"):
        x, y = -0.40, (yfin + 0.04)
        m.tube([(x, y - 0.05, 0.54), (x, y, 0.62)], 0.009, "email_noir", 8)
        m.tube([(x, y - 0.01, 0.62), (x, y + 0.05, 0.62)], 0.045, "email_noir", 16)
        m.tube([(x, y + 0.05, 0.62), (x, y + 0.062, 0.62)], 0.032, "email_rouge", 16, r1=0.024)
    m.collision(-W, W, y0, y1 + 0.1, 0.55, zc_toit + 0.08 if ferme else 1.3)
    m.collision(-0.35, 0.35, -1.70, y0, 0.36, 1.3)
    for sg in (-1, 1):
        m.collision(*sorted((sg * 0.56, sg * 0.82)), ya + 0.5, yb - 0.45, 0.34, 0.40)
    if g == "camionnette":
        m.collision(-0.62, 0.62, 0.50, 1.80 + al, 0.72, 1.36)
    place(m, debut, nc, T(0, -al / 2 - (0.04 if g == "camionnette" else 0.0), 0))


def plateau(m, y0, y1, bois):
    """Plateau à ridelles : plancher, traverses, montants ferrés, lisses ajourées, hayon à chaînes."""
    W = 0.565
    n = 8
    for i in range(n):
        x = -W + (i + 0.5) * 2 * W / n
        m.planche((x, y0, 0.785), (x, y1, 0.785), 2 * W / n - 0.009, 0.03, bois, dehors=(0, 0, 1))
    for y in (y0 + 0.12, (y0 + y1) / 2, y1 - 0.12):
        m.boite(-W, W, y - 0.035, y + 0.035, 0.70, 0.768, "cypres_sombre", fil=[1, 0, 0])
    for sg in (-1, 1):
        m.boite(*sorted((sg * 0.30, sg * 0.37)), y0, y1, 0.569, 0.699, "cypres_sombre", fil=[0, 1, 0])
    montants = [y0 + 0.05 + i * (y1 - y0 - 0.1) / 2 for i in range(3)]
    for sg in (-1, 1):
        for y in montants:
            m.boite(*sorted((sg * W, sg * (W + 0.045))), y - 0.028, y + 0.028, 0.70, 1.33, bois, rot=(0, sg * m.r.uniform(.0, .025), 0))
            m.boite(*sorted((sg * (W + 0.046), sg * (W + 0.051))), y - 0.034, y + 0.034, 0.70, 0.90, "fer_rouille")
            for z in (0.74, 0.86):
                m.rivet((sg * (W + 0.051), y, z), (sg, 0, 0), "fer_rouille", 0.01)
        for z in (0.87, 1.04, 1.21):
            m.planche((sg * (W - 0.011), y0, z + m.r.uniform(-.008, .008)), (sg * (W - 0.011), y1, z + m.r.uniform(-.008, .008)), 0.11, 0.021, bois, dehors=(sg, 0, 0))
            for y in montants:
                m.rivet((sg * W, y + 0.012, z), (sg, 0, 0), "fer_rouille", 0.0065)
    for z in (0.87, 1.04, 1.21, 1.38):
        m.planche((-W, y0 + 0.012, z), (W, y0 + 0.012, z), 0.11, 0.021, bois, dehors=(0, -1, 0))
    for x in (-W + 0.03, W - 0.03):
        m.boite(x - 0.028, x + 0.028, y0 - 0.034, y0, 0.70, 1.45, bois)
    for z in (0.87, 1.04):
        m.planche((-W, y1 - 0.012, z), (W, y1 - 0.012, z), 0.11, 0.022, bois, dehors=(0, 1, 0))
    for sg in (-1, 1):
        m.boite(*sorted((sg * (W - 0.10), sg * (W - 0.05))), y1 + 0.001, y1 + 0.006, 0.80, 1.11, "fer_rouille")
        for k in range(7):                                                      # chaînes du hayon
            c = (sg * (W - 0.02), y1 + 0.022 + 0.004 * (k % 2), 1.20 - k * 0.036 - 0.0)
            m.tour([(0.015, -0.003), (0.022, -0.003), (0.022, 0.003), (0.015, 0.003)], 10, "fer_rouille", centre=c, axe="x" if k % 2 else "y", lisse=True)
    brins = m.depuis()
    for k in range(90):                                                         # brins de paille
        x, y = m.r.uniform(-W + 0.08, W - 0.08), m.r.uniform(y0 + 0.08, y1 - 0.08)
        a, l = m.r.uniform(0, 6.3), m.r.uniform(0.04, 0.13)
        m.tube([(x, y, 0.803), (x + l * math.cos(a), y + l * math.sin(a), 0.803 + m.r.uniform(0, .012))], 0.0022, "toile", 4, casse=False, var=0.35)


GAB_VEHICULE = Gabarit("vehicule", "Automobile des années 1920, inventée : camionnette, berline ou torpédo (cassable)",
    dict(genre=choix("camionnette", ["camionnette", "berline", "torpedo"], "carrosserie"), peinture=choix("email_noir", EMAILS, "couleur de la caisse (les ailes restent noires)"),
         bois_plateau=choix("cypres", BOIS, "plateau et ridelles (camionnette), plancher"),
         allonge=nombre(0.0, 0.0, 1.3, "plateau et empattement allongés, camionnette seulement (camion : 1.3)"),
         capote=choix("dressee", ["dressee", "pliee"], "torpédo seulement")),
    160000, True, vehicule_dims, vehicule, avant_x=True, salissure="route")


# ------------------------------------------------------------------ vitre
def vitre_dims(v):
    e = 0.14 if v["cadre"] != "sans" else 0.0
    return (v["largeur"] + e, None, v["hauteur"] + e)


def vitre(m, v):
    w, h = v["largeur"], v["hauteur"]
    cadre = v["cadre"]
    bord = 0.06 if cadre != "sans" else 0.0
    z0 = bord
    m.boite(-w / 2, w / 2, -0.002, 0.002, z0, z0 + h, "verre", var=0.0, casse=False)        # carreau intact
    # éclats : des rayons partent d'un point d'impact ; chaque secteur est recoupé une fois
    cx, cz = m.r.uniform(-w * 0.15, w * 0.15), z0 + h * m.r.uniform(0.4, 0.6)

    def sur_bord(a):
        c, s = math.cos(a), math.sin(a)
        t = []
        if abs(c) > 1e-9:
            t.append(((w / 2 if c > 0 else -w / 2) - cx) / c)
        if abs(s) > 1e-9:
            t.append(((z0 + h if s > 0 else z0) - cz) / s)
        k = min(t)
        return (cx + c * k, cz + s * k)
    n = v["eclats"] // 2
    angles = [2 * PI * (i + m.r.uniform(-.3, .3)) / n for i in range(n)]
    coins = [math.atan2(z - cz, x - cx) % (2 * PI) for x in (-w / 2, w / 2) for z in (z0, z0 + h)]
    tous = sorted(a % (2 * PI) for a in angles)
    milieux = []
    for a in tous:
        k = m.r.uniform(0.25, 0.7)
        b = sur_bord(a)
        milieux.append((cx + (b[0] - cx) * k, cz + (b[1] - cz) * k))
    for i in range(n):
        a, b = tous[i], tous[(i + 1) % n]
        if b <= a:
            b += 2 * PI
        dans = sorted(c if c > a else c + 2 * PI for c in coins)
        contour = [sur_bord(a)] + [sur_bord(c) for c in dans if a < c < b] + [sur_bord(b)]
        ma, mb = milieux[i], milieux[(i + 1) % n]
        for pts in ([(cx, cz), ma, mb], [ma] + contour + [mb]):
            m.prisme(pts, -0.002, 0.002, "xz", "verre", var=0.0, intact=False, fil=(1, 0, 0))
    if cadre != "sans":
        for x0, x1, a, b in ((-w / 2 - 0.06, -w / 2, z0 - 0.06, z0 + h + 0.06), (w / 2, w / 2 + 0.06, z0 - 0.06, z0 + h + 0.06), (-w / 2, w / 2, z0 - 0.06, z0), (-w / 2, w / 2, z0 + h, z0 + h + 0.06)):
            m.boite(x0, x1, -0.025, 0.025, a, b, cadre, casse=False)
    m.collision(-w / 2, w / 2, -0.01, 0.01, z0, z0 + h)


GAB_VITRE = Gabarit("vitre", "Carreau de fenêtre ou de vitrine qui vole en éclats (cassable)",
    dict(largeur=nombre(0.4, 0.15, 2.0, "en m"), hauteur=nombre(0.6, 0.15, 2.2, "en m"), eclats=entier(18, 8, 40, "nombre d'éclats environ"),
         cadre=choix("peint_blanc", ["sans"] + BOIS, "petit cadre de bois autour")),
    2000, True, vitre_dims, vitre)


GABARITS = {g.nom: g for g in (GAB_MAISON, GAB_GRANGE, GAB_CLOTURE, GAB_CAISSE, GAB_TONNEAU, GAB_MEUBLE, GAB_ENSEIGNE, GAB_PUITS, GAB_BARQUE, GAB_CHARRETTE, GAB_VEHICULE, GAB_VITRE)}

import gab_batiments  # noqa: E402  (ces modules reprennent les morceaux ci-dessus)
import gab_ouvrages   # noqa: E402
import gab_engins     # noqa: E402
import gab_objets     # noqa: E402
import gab_menage     # noqa: E402
import gab_rue        # noqa: E402

for _module in (gab_batiments, gab_ouvrages, gab_engins, gab_objets, gab_menage, gab_rue):
    GABARITS.update({g.nom: g for g in _module.FAMILLES})


def decrit(nom=None):
    """Texte d'aide : les familles, ou les paramètres d'une famille."""
    if not nom:
        return "\n".join(f"{g.nom:10s} {g.aide}" for g in GABARITS.values())
    g = GABARITS[nom]
    L = [f"Famille {g.nom} : {g.aide}", f"Budget : {g.budget} triangles ; cassable : {'oui' if g.cassable else 'non'}", "Paramètres (tous facultatifs, valeur par défaut entre crochets) :"]
    for k, q in g.params.items():
        if q["type"] in ("nombre", "entier"):
            v = f"{q['type']} de {q['min']} à {q['max']}"
        elif q["type"] == "choix":
            v = "un de : " + ", ".join(q["liste"])
        elif q["type"] == "booleen":
            v = "true ou false"
        else:
            v = f"texte, {q['max']} caractères au plus"
        L.append(f"  {k} [{q['defaut']}] : {v}. {q['aide']}")
    return "\n".join(L)


assert all(x in MATIERES for x in BOIS + TOITS + MACON + EMAILS)
