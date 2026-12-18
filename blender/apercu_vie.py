"""Aperçu animé des passants (appelé par `blender/vie.py apercu`).

La ville est construite par build_city.py, sans y rien changer : on remplace seulement les passants figés par des passants animés
(vrais mouvements Rocketbox recalés par passants.py, pas des silhouettes qui glissent) qui suivent le graphe piéton de vie.json,
puis on rend la même vue à plusieurs instants. Les rendus ordinaires ne sont pas touchés : ce module n'est chargé que par `apercu`.

Principe :
- `people.catalogue` est remplacé par `{}` : plus de passants figés ;
- `optique.apply` (appelé juste avant le rendu d'une vue) est entouré : on y fait naître les passants autour de la caméra ;
- `bpy.ops.render.render` est remplacé par une série de rendus aux instants demandés.

Un passant = un objet armature (os partagés avec la variante du personnage, pose propre à l'objet), un objet maillage lié à cette
armature, et une bande NLA qui répète le clip de marche (phase aléatoire, vitesse du clip ajustée à celle du passant, donc les pieds ne glissent pas).
La position et le cap sont animés par images clés le long du chemin."""
import math
import random
import runpy
import sys
import types
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

FPS = 30
MARCHES = ("marche", "flanerie", "marche_lente")             # clips cycliques tirés au sort pour les marcheurs
IMMOBILES = ("attente", "discussion", "telephone", "discussion_detendue")
FENETRE = 450                                                # images cuites pour un clip d'attente (15 s)
log = lambda *a: print("[vie]", *a, flush=True)


# ------------------------------------------------------------------ graphe
class Graphe:
    def __init__(self, vie):
        self.pos = {n["id"]: (n["x"], n["y"], n["z"]) for n in vie["pietons"]["noeuds"]}
        self.adj = {i: [] for i in self.pos}
        self.aretes = []
        for e in vie["pietons"]["aretes"]:
            if e["type"] in ("escalier", "rampe"):
                continue
            self.adj[e["a"]].append((e["b"], e["type"]))
            self.adj[e["b"]].append((e["a"], e["type"]))
            self.aretes.append(e)

    def marche(self, rng, a, b, t, longueur):
        """Chemin d'une marche aléatoire qui part à la fraction t de l'arête a->b, sans demi-tour : liste de points (x, y, z)."""
        pa, pb = self.pos[a], self.pos[b]
        pts = [tuple(pa[k] + t * (pb[k] - pa[k]) for k in range(3))]
        prev, cur, total = a, b, 0.
        while True:
            q = self.pos[cur]
            total += math.dist(pts[-1][:2], q[:2])
            pts.append(q)
            if total >= longueur:
                return pts
            nxt = [(n, k) for n, k in self.adj[cur] if n != prev] or [(prev, "trottoir")]
            poids = [.12 if k in ("passage", "traversee") else 1. for _, k in nxt]
            prev, cur = cur, rng.choices(nxt, poids)[0][0]


def lissage(pts, decal):
    """Décale le chemin latéralement (largeur du trottoir : les passants ne marchent pas tous sur la même ligne)."""
    out = []
    for i, p in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy) or 1.
        out.append((p[0] + decal * dy / n, p[1] - decal * dx / n, p[2]))
    return out


def position(pts, s):
    """Point à l'abscisse curviligne s."""
    for p, q in zip(pts, pts[1:]):
        d = math.dist(p[:2], q[:2])
        if s <= d or q is pts[-1]:
            t = min(1., s / d) if d else 0.
            return tuple(p[k] + t * (q[k] - p[k]) for k in range(3))
        s -= d
    return pts[-1]


# ------------------------------------------------------------------ outils Blender
def cuire_clips(sexes):
    """Un squelette de référence par sexe, avec les clips cuits dessus : sexe -> (action, info) par clip."""
    import passants as P
    import people
    out = {}
    for g in sexes:
        who = next(w for w in people.names() if people.sex(w) == g)
        folder, obs, arm, fine = P.import_char(who)
        rig = P.clean_rig(arm, f"ref_{g}")
        P.drop(obs)
        out[g] = {}
        for c in MARCHES + IMMOBILES:
            win = (1, FENETRE) if c in IMMOBILES else None
            out[g][c] = P.bake(rig, g, c, window=win)
        rig.animation_data.action = None
        rig.hide_render = rig.hide_viewport = True
    return out


def couleur(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return tuple(((int(c[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4))
    return tuple(c)


def passant(coll, proto, clip, kind, pts, frames, rng, tops, pants, nom):
    """Crée un passant. proto : variante (armature, maillage, échelle). pts : chemin (marche) ou [point] (immobile) ;
    frames : instants (images) auxquels on pose des images clés. kind : "marche" ou "fixe"."""
    act, info = clip
    rig, mesh, size = proto["rig"], proto["mesh"], proto["echelle"]
    o = bpy.data.objects.new(nom, rig.data)
    coll.objects.link(o)
    o.scale = (size,) * 3
    o.rotation_mode = "XYZ"
    m = bpy.data.objects.new(nom + "_m", mesh.data)
    coll.objects.link(m)
    m.parent = o
    md = m.modifiers.new("Armature", "ARMATURE")
    md.object = o
    m["tint"], m["tint2"] = couleur(rng.choice(tops)), couleur(rng.choice(pants))
    ad = o.animation_data_create()
    st = ad.nla_tracks.new().strips.new(nom, 1, act)
    st.action_slot = act.slots[0]
    n = info["images"]
    if kind == "marche":
        v = info["vitesse_ms"] * size * rng.uniform(.94, 1.06)           # vitesse du passant ; le clip est étiré pour la suivre
        st.scale = info["vitesse_ms"] * size / v
        st.repeat = max(1., math.ceil(((frames[-1] - frames[0]) / FPS * 1.2 + 2) * FPS / (n * st.scale)))
        st.frame_start = 1 - rng.uniform(0, n * st.scale)
        cap = None
        for f in frames:
            s = v * (f - 1) / FPS
            p, q = position(pts, s), position(pts, s + .35 * v)
            a = math.atan2(q[0] - p[0], -(q[1] - p[1])) if math.dist(p[:2], q[:2]) > 1e-3 else (cap or 0.)
            if cap is not None:                                          # angle continu
                a += 2 * math.pi * round((cap - a) / (2 * math.pi))
            cap = a
            o.location, o.rotation_euler = p, (0, 0, a)
            o.keyframe_insert("location", frame=f)
            o.keyframe_insert("rotation_euler", frame=f)
    else:
        st.frame_start = 1 - rng.uniform(0, max(1., n * .5))
        st.extrapolation = "HOLD"
        o.location, o.rotation_euler = pts[0], (0, 0, pts[1])                # pts = [point, cap]
    return o, m


def peupler(cam, city, vie, n, instants, graine, night, etat_cat):
    """Fait naître n passants dans le champ de la caméra. Renvoie le nombre de passants animés créés."""
    import passants as P
    import people
    rng = random.Random(graine)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"      # vitesse constante entre deux images clés
    G = Graphe(vie)
    al = people.everything()
    cat = etat_cat(night)
    orig, vers = cam.location, cam.rotation_euler.to_quaternion() @ Vector((0, 0, -1))      # matrix_world pas encore à jour
    cap = math.atan2(vers.y, vers.x)
    demi = math.atan(18. / cam.data.lens) * 1.25                         # demi-champ horizontal (capteur de 36 mm), avec marge
    portee = 48.

    def visible(x, y, marge=1.):
        a = math.atan2(y - orig.y, x - orig.x) - cap
        a = (a + math.pi) % (2 * math.pi) - math.pi
        d = math.hypot(x - orig.x, y - orig.y)
        return 3. < d < portee and abs(a) < demi * marge

    cand = []
    for e in G.aretes:
        pa, pb = G.pos[e["a"]], G.pos[e["b"]]
        L = math.dist(pa[:2], pb[:2])
        for k in range(max(1, int(L / 1.2))):
            t = (k + .5) / max(1, int(L / 1.2))
            x, y = pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1])
            if visible(x, y):
                cand.append((e, t, L, 1. / math.hypot(x - orig.x, y - orig.y) ** 1.3))      # plus de monde près de la caméra
    log(f"{len(cand)} emplacements possibles dans le champ de la caméra")
    if not cand:
        return 0
    names = people.names()
    f0, f1 = 1, int(instants[-1] * FPS) + 1
    frames = list(range(f0, f1 + 1, 3))
    if frames[-1] != f1:
        frames.append(f1)
    clips = cuire_clips(("F", "M"))
    import street
    coll = bpy.data.collections.new("Passants animés")
    bpy.context.scene.collection.children.link(coll)
    protos = {}

    def proto(who, key):
        if (who, key) not in protos:
            protos[who, key] = P.build_variant(who, key, "apercu")
            v = protos[who, key]
            for o in (v["rig"], v["mesh"]):
                o.hide_render = o.hide_viewport = True
        return protos[who, key]
    def cle(who, genre):
        """Une variante (accessoires) du personnage : de nuit, sans lunettes de soleil."""
        return rng.choice([k for k in cat if cat[k][0] == who and k.startswith(genre)] or [k for k in cat if cat[k][0] == who])
    nb, dep = 0, []
    for i in range(n):
        who = rng.choice(names)
        g = people.sex(who)
        for _ in range(40):                                              # pas de passant à moins de 1,8 m d'un autre point de départ
            e, t, L, _w = rng.choices(cand, [c[3] for c in cand])[0]
            pa, pb = G.pos[e["a"]], G.pos[e["b"]]
            x, y = pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1])
            if all(math.hypot(x - u, y - w) > 1.8 for u, w in dep):
                break
        dep.append((x, y))
        a, b = (e["a"], e["b"]) if rng.random() < .5 else (e["b"], e["a"])
        if a == e["b"]:
            t = 1 - t
        fixe = rng.random() < .26
        nom = f"passant_{i:03d}"
        if fixe:
            c = rng.choice(IMMOBILES)
            pa, pb = G.pos[e["a"]], G.pos[e["b"]]
            p = tuple(pa[k] + (t if a == e["a"] else 1 - t) * (pb[k] - pa[k]) for k in range(3))
            dx, dy = pb[0] - pa[0], pb[1] - pa[1]
            lat = rng.uniform(-.5, .5) * 1.2
            n_ = math.hypot(dx, dy) or 1
            p = (p[0] + lat * dy / n_, p[1] - lat * dx / n_, p[2])
            cap_ = math.atan2(dx, -dy) + rng.choice((math.pi / 2, -math.pi / 2, 0.4, -.4))
            pr = proto(who, cle(who, "debout_"))
            passant(coll, pr, clips[g][c], "fixe", [p, cap_], frames, rng, street.TOPS, street.PANTS, nom)
        else:
            c = rng.choices(MARCHES, (5, 3, 1))[0]
            pr = proto(who, cle(who, "marche_"))
            info = clips[g][c][1]
            v = info["vitesse_ms"] * 1.1
            pts = G.marche(rng, a, b, t, v * (frames[-1] - 1) / FPS * 1.3 + 4)
            pts = lissage(pts, rng.uniform(-.5, .5))
            passant(coll, pr, clips[g][c], "marche", pts, frames, rng, street.TOPS, street.PANTS, nom)
        nb += 1
    log(f"{nb} passants animés ({len(protos)} variantes de personnages)")
    return nb


# ------------------------------------------------------------------ branchement sur build_city.py
def main(d, opt):
    import json
    from cityforge import vie as plan
    d = Path(d).resolve()
    vue = opt.get("vue", "rue")
    n = int(opt.get("agents", 40))
    instants = [float(x) for x in opt.get("instants", "0,3,6").split(",")]
    sys.path.insert(0, str(HERE))
    import optique
    import people

    city = json.loads((d / "city.json").read_text(encoding="utf-8"))
    f = d / "vie.json"
    vie = json.loads(f.read_text(encoding="utf-8")) if f.exists() else plan.build(city)
    nuit = people.is_night()
    vrai_catalogue = people.catalogue
    people.catalogue = lambda night=None: {}                              # plus de passants figés : ceux-ci les remplacent
    etat = {"fait": False}
    ancien = optique.apply

    def apply(name, night, cam):
        ancien(name, night, cam)
        if name == vue and not etat["fait"]:
            etat["fait"] = True
            etat["n"] = peupler(cam, city, vie, n, instants, int(opt.get("graine", 7)), night, vrai_catalogue)
    optique.apply = apply

    reel = bpy.ops

    class Rendu:
        def __getattr__(self, k):
            return getattr(reel.render, k)

        def render(self, *a, **k):
            sc = bpy.context.scene
            base = sc.render.filepath
            sc.render.fps = FPS
            for t in instants:
                sc.frame_set(1 + int(round(t * FPS)))
                sc.render.filepath = base[:-4] + f"_t{t:g}.png"
                reel.render.render(*a, **k)
                log("rendu", sc.render.filepath)
            sc.render.filepath = base

    class Ops:
        render = Rendu()

        def __getattr__(self, k):
            return getattr(reel, k)
    bpy.ops = Ops()
    argv = ["--", str(d), "--no-save", "--shots", vue]
    for k, v in opt.items():
        if k not in ("vue", "agents", "instants", "graine", "blend"):
            argv += [f"--{k}"] + ([v] if v != "" else [])
    sys.argv = sys.argv[:sys.argv.index("--")] + argv
    runpy.run_path(str(HERE / "build_city.py"), run_name="__main__")
