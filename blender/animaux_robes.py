"""Robes des animaux (chantier M10) : textures de couleur calculées d'après celles des modèles (voir animaux.py).

Chaque texel de poil connaît sa place sur l'animal au repos (`carte`) : rayures, bavette, chaussettes et calottes sont dessinées dans l'espace,
puis multipliées par le grain de poil de la texture d'origine. Yeux, truffe, gueule et coussinets gardent l'original. Tirages à graine fixe.
"""
import numpy as np

ROBES = {"labrador": ("sable", "chocolat", "noir"), "shiba": ("roux", "noir_feu", "creme"),
         "chat": ("noir", "tigre", "roux", "bicolore", "gris", "calico"), "pigeon": ("biset", "sombre", "roux"), "mouette": ("argentee", "rieuse")}


def _srgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], "f") / 255.


def _pas(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _mix(a, b, t):
    return a + (b - a) * t[..., None]


def _flou(a, n):
    """Flou en boîte, trois passes (n : demi-largeur en pixels)."""
    for ax in (0, 1):
        for _ in range(3):
            c = np.cumsum(np.pad(a, [(n + 1, n) if i == ax else (0, 0) for i in range(a.ndim)], mode="edge"), axis=ax, dtype="d")
            hi = np.take(c, range(2 * n + 1, c.shape[ax]), axis=ax)
            lo = np.take(c, range(0, c.shape[ax] - 2 * n - 1), axis=ax)
            a = ((hi - lo) / (2 * n + 1)).astype("f")
    return a


def bruit3(P, taille, graine):
    """Bruit de valeur lissé, entre 0 et 1, en chaque point de P (m)."""
    r = np.random.default_rng(graine)
    T = r.random((32, 32, 32)).astype("f")
    q = P / taille + 100.
    i = np.floor(q).astype(int)
    f = q - i
    f = f * f * (3 - 2 * f)
    res = 0.
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                res = res + w * T[(i[..., 0] + a) % 32, (i[..., 1] + b) % 32, (i[..., 2] + c) % 32]
    return res


def carte(M, taille, matiere="corps"):
    """(taille, taille, 3) position au repos de chaque texel, et masque ; première ligne en haut de l'image (v = 1)."""
    pos = np.zeros((taille, taille, 3), "f")
    fait = np.zeros((taille, taille), bool)
    # les paupières réemploient le poil de la joue : écrites d'abord, la joue passe par-dessus
    ip = [i for i, o in enumerate(M.os) if o.startswith("paupiere")]
    for idx, uv, m in sorted((f for f in M.F if f[2] == matiere), key=lambda f: -float(M.W[f[0]][:, ip].sum()) if ip else 0.):
        for t in range(1, len(idx) - 1):
            tri = (0, t, t + 1)
            q = np.array([(uv[k][0] % 1.0001 * taille - .5, (1 - uv[k][1] % 1.0001) * taille - .5) for k in tri])
            x0, y0 = np.floor(q.min(0)).astype(int) - 1
            x1, y1 = np.ceil(q.max(0)).astype(int) + 1
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(taille - 1, x1), min(taille - 1, y1)
            if x1 < x0 or y1 < y0:
                continue
            (ax, ay), (bx, by), (cx, cy) = q
            det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(det) < 1e-9:
                continue
            X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            l1 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / det
            l2 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / det
            l3 = 1 - l1 - l2
            e = .8 / max(1., abs(det) ** .5)
            k = (l1 >= -e) & (l2 >= -e) & (l3 >= -e)
            p = l1[..., None] * M.V[idx[0]] + l2[..., None] * M.V[idx[t]] + l3[..., None] * M.V[idx[t + 1]]
            S = pos[y0:y1 + 1, x0:x1 + 1]
            S[k] = p[k]
            fait[y0:y1 + 1, x0:x1 + 1] |= k
    return pos, fait


def etend(img, fait, n=12):
    """Étale les couleurs autour des îlots (pas de liseré aux niveaux réduits)."""
    img, fait = img.copy(), fait.copy()
    for _ in range(n):
        s, w = np.zeros_like(img), np.zeros(fait.shape, "f")
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            f = np.roll(fait, (dy, dx), (0, 1))
            s += np.roll(img, (dy, dx), (0, 1)) * f[..., None]
            w += f
        k = ~fait & (w > 0)
        img[k] = s[k] / w[k][:, None]
        fait |= k
    img[~fait] = img[fait].mean(0) if fait.any() else .5
    return img


def _hsv(a):
    mx, mn = a.max(-1), a.min(-1)
    d = mx - mn + 1e-6
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-6), mx


# ------------------------------------------------------------------ chats
def _chat(M, base, P, fait, robe):
    n = base.shape[0]
    Y, X = np.mgrid[0:n, 0:n] / n
    # tout ce qui n'est pas du poil : gueule, langue, dents, coussinets, yeux (îlots de la texture d'origine)
    peau = ((X < .095) & (Y < .38)) | ((X < .215) & (Y > .25) & (Y < .42)) | ((X < .26) & (Y < .09)) | ((X > .63) & (X < .92) & (Y < .062)) | ((Y > .69) & (Y < .90) & (((X > .385) & (X < .462)) | ((X > .585) & (X < .660)))) | ((X > .70) & (Y > .74))
    poil = _flou((~peau).astype("f"), max(1, n // 512))
    L = base @ np.array((.3, .59, .11), "f")
    w = _flou(fait.astype("f"), n // 60) + 1e-3
    grain = np.clip(L / (_flou(L * fait, n // 60) / w + .012), .35, 2.2)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    ax = np.abs(x)
    J = M.J
    zt, yt = J["tete"][2], J["tete"][1]
    tete = _pas(-y, -(J["cou2"][1]) - .005, -(J["cou2"][1]) + .03)
    ycr = J["queue1"][1]
    queue = _pas(y, ycr + .02, ycr + .05)
    patte = _pas(-z, -.125, -.085) * (1 - tete) * (1 - queue)
    dos = _pas(z, .13, .235)
    b1, b2 = bruit3(P, .035, 3), bruit3(P, .012, 5)
    # nez (truffe) et tour des yeux (l'orbite sombre de l'original faisait un masque sur les robes claires)
    oeil = np.minimum(np.linalg.norm(P - M.J["paupiere_g"], axis=-1), np.linalg.norm(P - M.J["paupiere_d"], axis=-1))
    if robe != "noir":
        grain = grain * (1 - tete) + np.clip(grain, .86, 1.4) * tete
    truffe = _pas(-y, -M.V[:, 1].min() - .012, -M.V[:, 1].min() - .004) * _pas(-ax, -.009, -.005)
    museau = _pas(-y, -M.V[:, 1].min() - .040, -M.V[:, 1].min() - .018) * tete
    oreille = _pas(z, zt + .055, zt + .075) * tete

    def tabby(clair, fonce, ventre, force=1.):
        """Rayures verticales sur le corps, anneaux aux pattes et à la queue, « M » du front, ligne du dos."""
        ph = y / .024 + (b1 - .5) * 1.1 + .22 * np.sin(z / .03)
        r = np.sin(2 * np.pi * ph) * .5 + .5
        corps_ = _pas(r + .5 * (b2 - .5), .50, .95) * _pas(z, .10, .15) * (1 - tete)
        ann = _pas(np.sin(2 * np.pi * (z / .026 + (b1 - .5) * .9)) * .5 + .5, .60, .80) * patte * .75
        aq = _pas(np.sin(2 * np.pi * (y / .042 + (b1 - .5) * .3)) * .5 + .5, .48, .70) * queue
        ligne = _pas(-ax, -.016, -.007) * dos * (1 - tete) * (1 - queue)
        front = _pas(np.cos(2 * np.pi * (ax / .0125 + (b2 - .5) * .25)) * .5 + .5, .55, .80) * tete * _pas(z, zt + .012, zt + .03) * _pas(y, yt - .055, yt - .035)
        joue = _pas(np.sin(2 * np.pi * (z / .017 - ax / .05)) * .5 + .5, .62, .82) * tete * _pas(ax, .022, .032) * (1 - oreille)
        t = np.clip(np.maximum.reduce([corps_ * (1 - ligne), ann, aq, ligne, front * .8, joue * .6]), 0, 1) * force * .86
        c = _mix(np.broadcast_to(clair, P.shape), ventre, np.clip((1 - _pas(z, .085, .125)) * (1 - patte) * (1 - queue) * (1 - tete) + museau * .7 * _pas(-z, -zt - .005, -zt + .012), 0, 1))
        c = c * (.82 + .30 * b2)[..., None]
        return _mix(c, np.broadcast_to(fonce, P.shape), t * (.75 + .25 * b2))
    if robe == "noir":
        c = _mix(np.broadcast_to(_srgb("#2b2827"), P.shape), _srgb("#3a322d"), b1)
    elif robe == "tigre":
        c = tabby(_srgb("#7d6d5a"), _srgb("#433a31"), _srgb("#a99a84"), .82)
    elif robe == "roux":
        c = tabby(_srgb("#c48a54"), _srgb("#9c5c33"), _srgb("#e8cfae"), .85)
        c = _mix(c, np.broadcast_to(_srgb("#eee6da"), P.shape), np.clip(museau * _pas(-z, -zt - .002, -zt + .012) + _pas(-z, -.032, -.018) * (1 - queue), 0, 1))
    elif robe == "gris":
        c = _mix(np.broadcast_to(_srgb("#6d7278"), P.shape), _srgb("#858a8f"), b1)
    elif robe in ("bicolore", "calico"):
        noir = np.broadcast_to(_srgb("#262322"), P.shape)
        if robe == "calico":
            r = tabby(_srgb("#c98345"), _srgb("#a35c2c"), _srgb("#e4c7a2"), .6)
            noir = _mix(r, noir, _pas(bruit3(P, .062, 11) + .10 * (b1 - .5), .50, .53))
        blanc = np.broadcast_to(_srgb("#ebe6de"), P.shape)
        # bavette, ventre, chaussettes, flamme du museau ; bord irrégulier
        d = (b1 - .5) * .028 + (b2 - .5) * .010
        ch = _pas(-z + d, -.075 if robe == "bicolore" else -.105, -.068 if robe == "bicolore" else -.097) * (1 - queue)
        ba = _pas(-z + d + .55 * np.maximum(0, -y - .14), -.128, -.118) * (1 - tete) * (1 - queue)
        fl = tete * _pas(-ax + d * .5 - .55 * np.maximum(0, z - zt + .004), -.017, -.012)
        me = tete * _pas(-z + d, -zt + .008, -zt + .014)
        t = np.maximum.reduce([ch, ba, fl, me])
        if robe == "calico":
            t = np.maximum(t, _pas(bruit3(P, .075, 29) + d, .60, .625) * (1 - tete))
        c = _mix(noir, blanc, np.clip(t, 0, 1))
    k = 1.0 if robe == "noir" else .62
    c = c * (grain ** k)[..., None]
    c = _mix(c, np.broadcast_to(_srgb("#9c6a60" if robe in ("roux", "bicolore", "calico", "tigre") else "#2a2424"), P.shape), truffe * .9)
    inter = (base[..., 0] > base[..., 2] * 1.35) & (L > .10) & ~peau           # intérieur rosé des oreilles
    c = _mix(c, np.clip(base * 1.5, 0, 1), _flou(inter.astype("f"), 2) * .8)
    c = _mix(c, np.broadcast_to(_srgb("#2a211c"), P.shape), _pas(-oeil, -.0125, -.0100) * tete * .85)
    orig = np.clip(base * np.where((X > .70) & (Y > .74), 1.25, 1.)[..., None], 0, 1)
    return _mix(orig, np.clip(c, 0, 1), poil)


# ------------------------------------------------------------------ chiens
def _labrador(M, base, P, fait, robe):
    if robe == "sable":
        return base
    h, s, v = _hsv(base)
    poil = _pas(h, 17, 24) * (1 - _pas(h, 60, 75)) * _pas(v, .20, .34)
    L = base @ np.array((.3, .59, .11), "f")
    g = np.clip(L / .60, .2, 1.45)
    lo, hi = (_srgb("#1f140e"), _srgb("#52382a")) if robe == "chocolat" else (_srgb("#0e0d0d"), _srgb("#2b2a2b"))
    c = _mix(np.broadcast_to(lo, base.shape), hi, _pas(g, .2, 1.25))
    c = c * (.94 + .12 * bruit3(P, .02, 4))[..., None]
    return _mix(base, c, _flou(poil.astype("f"), 1))


def _shiba(M, base, P, fait, robe):
    if robe == "roux":
        return base
    h, s, v = _hsv(base)
    L = base @ np.array((.3, .59, .11), "f")
    roux = _pas(s, .22, .52) * _pas(h, 8, 16) * (1 - _pas(h, 55, 70)) * _pas(v, .12, .22)
    # les yeux bruns ont la teinte du poil roux : ils gardent l'original
    oeil = np.minimum(np.linalg.norm(P - M.J["paupiere_g"], axis=-1), np.linalg.norm(P - M.J["paupiere_d"], axis=-1))
    roux = roux * _pas(oeil, .0125, .0165)
    if robe == "creme":
        c = _mix(np.broadcast_to(_srgb("#cdb590"), base.shape), _srgb("#eadfca"), _pas(L, .25, .85))
        return _mix(base, c * (.93 + .14 * bruit3(P, .015, 4))[..., None], roux)
    # noir et feu : le roux profond devient noir, la lisière reste feu, le blanc reste blanc
    feu = np.broadcast_to(_srgb("#8a5327"), base.shape)
    noir = np.broadcast_to(_srgb("#1d1a19"), base.shape) * (.75 + .9 * L)[..., None]
    c = _mix(feu * (.55 + .8 * L)[..., None], noir, _pas(_flou(roux, 14) + .12 * (bruit3(P, .02, 6) - .5), .52, .84))
    return _mix(base, c, roux)


# ------------------------------------------------------------------ oiseaux
def _pigeon_teinte(c, robe, aile=None):
    """Change une couleur de plumage (corps ou aile) ; aile : 0 à 1, part du manteau."""
    L = c @ np.array((.3, .59, .11), "f")
    if robe == "sombre":                                  # « damier » : manteau presque noir
        d = c * np.array((.52, .55, .62), "f")
        return _mix(c * .82, d, np.full(L.shape, .95, "f") if aile is None else aile)
    if robe == "roux":                                    # rouge cendré
        t = np.stack((.24 + .68 * L, .18 + .60 * L, .155 + .55 * L), -1)
        return c * .15 + t * .85
    return c


def _pigeon(M, base, P, fait, robe):
    if robe == "biset":
        return base
    h, s, v = _hsv(base)
    rouge = _pas(s, .42, .55) * (1 - _pas(h, 14, 24)) * (P[..., 2] < .055)      # pattes
    oeil = _pas(s, .75, .85) * (P[..., 1] < M.J["tete"][1] + .02)
    y, z = P[..., 1], P[..., 2]
    manteau = _pas(y, -.045, -.02) * _pas(np.abs(P[..., 0]), .008, .02) * _pas(z, .05, .075)
    irise = _pas(z, .125, .145) * _pas(-y, .015, .03)
    if robe == "pie":                                     # blanc taché : têtes et rémiges parfois sombres
        b = bruit3(P, .045, 21) + .25 * (bruit3(P, .014, 9) - .5)
        L = base @ np.array((.3, .59, .11), "f")
        bl = np.broadcast_to(_srgb("#e4e0da"), base.shape) * np.clip(.70 + .55 * L, .6, 1.05)[..., None]
        c = _mix(bl, base * .8, _pas(b, .53, .58))
    else:
        c = _pigeon_teinte(base, robe, manteau * .95)
        if robe == "roux":
            c = _mix(c, base * np.array((1.15, .72, .75), "f"), irise * .7)
    return _mix(np.clip(c, 0, 1), base, np.clip(rouge + oeil, 0, 1))


def _mouette(M, base, P, fait, robe):
    c = np.clip(base * np.array((.97, .97, .97), "f"), 0, 1)
    if robe == "argentee":
        return c
    h, s, v = _hsv(base)
    y, z = P[..., 1], P[..., 2]
    yc = M.J["cou2"][1]
    bec = _pas(s, .4, .6) * _pas(v, .22, .35) * _pas(-y, -M.J["tete"][1] + .012, -M.J["tete"][1] + .022)      # (le noir des ailes a lui aussi une saturation)
    cap = _pas(-y + .012 * (bruit3(P, .01, 2) - .5), -yc - .006, -yc + .004) * _pas(-np.abs(P[..., 0]), -.09, -.07)       # capuchon ardoise (mouette atricille)
    gris = _pas(-np.abs(v - .42), -.16, -.08) * (s < .1)
    c = _mix(c, np.broadcast_to(_srgb("#565b63"), base.shape), gris)
    c = _mix(c, np.broadcast_to(_srgb("#26272b"), base.shape), cap * (1 - bec))
    return _mix(c, np.broadcast_to(_srgb("#5a1e1c"), base.shape), bec)


def plumes(espece, robe, taille=1024):
    """Texture des plumes ajoutées. Pigeon : dessus de l'aile (moitié haute) et dessous. Mouette : aile repliée (moitié haute), pattes (bas à gauche)."""
    n = taille
    Y, X = np.mgrid[0:n, 0:n] / n
    r = np.random.default_rng(5)
    haut = Y < .5                                         # v > 0,5
    v = np.where(haut, 1 - 2 * Y, 2 - 2 * Y)              # 0 bord d'attaque, 1 bord de fuite
    u = X
    ligne = r.random((1, n)).astype("f")
    fil = (r.random((n // 2, n // 8)).repeat(2, 0).repeat(8, 1) - .5).astype("f")
    if espece == "pigeon":
        nb = 20.
        k = np.floor(u * nb)
        g = r.random(64)[k.astype(int) % 64]
        bord = np.abs((u * nb) % 1 - .5) * 2              # 0 rachis, 1 bord de la plume
        couv = np.broadcast_to(_srgb("#aaa29c"), (n, n, 3))
        rem = np.broadcast_to(_srgb("#4a4a50"), (n, n, 3))
        sec = np.broadcast_to(_srgb("#8e8a88"), (n, n, 3))
        c = _mix(sec, rem, _pas(u, .54, .66))
        c = _mix(c, couv, _pas(-v, -.46, -.30) * _pas(-u, -.96, -.70))
        ecaille = np.abs(((v * 16 + np.floor(u * 34) % 2 * .5) % 1) - .5) * 2
        c = c * (1 - .05 * _pas(ecaille, .5, 1.) * (v < .44))[..., None]
        noir = np.broadcast_to(_srgb("#26272b"), (n, n, 3))
        c = _mix(c, noir, (_pas(-np.abs(v - .50), -.050, -.035) + _pas(-np.abs(v - .70), -.050, -.035)) * _pas(-u, -.60, -.50))
        c = _mix(c, noir, _pas(v, .88, .95) * _pas(-u, -.7, -.6))
        c = c * (.90 + .16 * g - .13 * bord ** 3 * (v > .42) + .05 * (bord < .08) * (v > .42))[..., None]
        dess = _mix(np.broadcast_to(_srgb("#c9c6c3"), (n, n, 3)), _srgb("#77767a"), _pas(v, .55, .98) * .8 + _pas(u, .62, .9) * .3)
        dess = dess * (.94 + .10 * g - .10 * bord ** 3)[..., None]
        c = np.where(haut[..., None], c, dess)
        c = c * (1 + .10 * fil)[..., None]
        if robe != "biset" and robe != "pie":
            c = _pigeon_teinte(c.astype("f"), robe)
        elif robe == "pie":
            c = _mix(c, np.broadcast_to(_srgb("#e2ded8"), (n, n, 3)), _pas(-u, -.45, -.38) * .95)
        return np.clip(c, 0, 1).astype("f")
    gris = np.broadcast_to(_srgb("#8b9096" if robe == "argentee" else "#565b63"), (n, n, 3))
    noir, blanc = np.broadcast_to(_srgb("#1f2023"), (n, n, 3)), np.broadcast_to(_srgb("#eceae6"), (n, n, 3))
    c = _mix(gris, noir, _pas(u + .05 * (v - .5), .70, .74))
    c = _mix(c, blanc, _pas(-np.abs(u + .10 * v - .73), -.022, -.012) * .9)
    for a in (.82, .89, .955):
        c = _mix(c, blanc, _pas(-np.hypot((u - a) * 1.2, (v - .45) * .30), -.030, -.018) * .8)
    ec = np.abs(((u * 22 + np.floor(v * 7) % 2 * .5) % 1) - .5) * 2
    c = c * (1 - .06 * _pas(ec, .4, 1.) + .05 * fil)[..., None]
    pat = _srgb("#c9a23c" if robe == "argentee" else "#4a1b19")
    return np.where((~haut)[..., None], pat, np.clip(c, 0, 1)).astype("f")


FAIT = {"chat": _chat, "labrador": _labrador, "shiba": _shiba, "pigeon": _pigeon, "mouette": _mouette}


def lit_image(chemin, taille):
    """Image du disque -> (taille, taille, 3) sRGB, première ligne en haut (Blender suffit, pas de Pillow)."""
    import bpy
    im = bpy.data.images.load(str(chemin), check_existing=False)
    im.colorspace_settings.name = "Non-Color"
    if im.size[0] != taille:
        im.scale(taille, taille)
    a = np.empty(taille * taille * 4, "f")
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a.reshape(taille, taille, 4)[::-1, :, :3].copy()


def ecrit_image(a, chemin, qualite=92):
    import bpy
    h, w = a.shape[:2]
    im = bpy.data.images.new("_robe", w, h, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(np.concatenate((np.clip(a, 0, 1)[::-1], np.ones((h, w, 1), "f")), -1).astype("f").ravel())
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "PNG" if str(chemin).endswith(".png") else "JPEG"
    sc.render.image_settings.quality = qualite
    im.filepath_raw = str(chemin)
    im.file_format = "PNG" if str(chemin).endswith(".png") else "JPEG"
    im.save(filepath=str(chemin), quality=qualite)
    bpy.data.images.remove(im)
