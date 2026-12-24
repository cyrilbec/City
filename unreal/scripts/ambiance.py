"""Ambiance du quartier : ce qui bouge dans l'air et sur le décor (greffon VCAmbiance, voir docs/UNREAL.md, « Ambiance »).

Feuilles mortes, confettis et papiers qui glissent par bouffées sur les trottoirs, poussière et pollen dans le soleil, insectes autour des lampes le soir,
libellules à la fontaine, vapeur des bouches d'égout, fumée des cuisines en toiture, gouttes des climatiseurs et leur tache, bulles de savon, ventilateurs de
plafond des galeries, girouettes ; grésillement rare de quelques néons et flamme vacillante des lanternes à gaz.

Étape « ambiance » de importer.py (VC_ETAPES=ambiance) ; seule, sans interface (avec carte graphique pour que les matériaux se compilent) :
    UnrealEditor-Cmd.exe E:/Cities/CityGame/unreal/VieuxCarre/VieuxCarre.uproject -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/ambiance.py
        -unattended -nosplash -stdout
Puis `python tools/etat_unreal.py marquer ambiance`. Le greffon VCAmbiance doit être compilé avant.
Sous-étapes (VC_AMBIANCE, défaut : toutes) : donnees, blender, assets, placer.
Sans Unreal (données et carte de contrôle) :
    python unreal/scripts/ambiance.py --donnees [--carte carte.png] [--sortie fichier.json] [--export out/<ville>/unreal]

`donnees` écrit unreal/VieuxCarre/Data/ambiance.json (positions tirées de city.json et instances.bin, graine de la ville). Le greffon ne garde à l'écran que les
points proches de la caméra ; tout le mouvement est dans les matériaux (décalage des sommets), avec le vent de MPC_Vent (tissus.py).
"""
import json
import math
import os
import random
import struct
import subprocess
import sys
import time
from array import array
from pathlib import Path

ENV = os.environ
T0 = time.time()
try:
    import unreal
    PROJET = Path(unreal.Paths.project_dir())
    RACINE = PROJET.parent.parent
except ImportError:
    unreal = None
    RACINE = Path(__file__).resolve().parents[2]
    PROJET = RACINE / "unreal" / "VieuxCarre"
sys.path.insert(0, str(Path(__file__).resolve().parent))
EXPORT = Path(ENV.get("VC_EXPORT") or RACINE / "out" / "vieux_carre" / "unreal")
DONNEES = PROJET / "Data" / "ambiance.json"
SOUS = [e for e in (ENV.get("VC_AMBIANCE") or "donnees,blender,assets,placer").split(",") if e]
MAT = "/Game/Ville/Materiaux"
AMB = "/Game/Ambiance"
MODULES = "/Game/Ville/Modules"
DOSSIER = "Ambiance"
EM_UNITE = 2.25                       # émission de Blender -> Unreal (materiaux_ue.EM_UNITE)


def log(*a):
    print(f"[ambiance {time.time() - T0:7.1f}s]", *a, flush=True)
    if unreal:
        unreal.log_warning("[ambiance] " + " ".join(str(x) for x in a))


# ==================================================================== données (Python pur)
# nom -> maillage, rayon (cm) autour de la caméra, nombre au plus, quand (toujours | jour | nuit), ombre
TYPES = {
    "litiere": dict(mesh="litiere", rayon=3000, max=36, quand="toujours"),
    "poussiere": dict(mesh="poussiere", rayon=900, max=12, quand="jour", grille=500),
    "insectes": dict(mesh="insectes", rayon=3500, max=24, quand="nuit"),
    "libellules": dict(mesh="libellule", rayon=4000, max=6, quand="jour"),
    "vapeur": dict(mesh="vapeur", rayon=5000, max=8, quand="toujours"),
    "fumee": dict(mesh="vapeur", rayon=15000, max=8, quand="toujours", materiau="fumee"),
    "gouttes": dict(mesh="goutte", rayon=2500, max=20, quand="toujours"),
    "taches": dict(mesh="tache", rayon=2500, max=20, quand="toujours"),
    "bulles": dict(mesh="bulles", rayon=4000, max=2, quand="jour"),
    "ventilateurs": dict(mesh="ventilateur", rayon=6000, max=60, quand="toujours"),
    "girouettes": dict(mesh="girouette", rayon=6000, max=20, quand="toujours"),
}


def lit_instances(chemin):
    with open(chemin, "rb") as f:
        if f.read(8) != b"CFINST01":
            raise RuntimeError("instances.bin : mauvais en-tête")
        (n,) = struct.unpack("<I", f.read(4))
        head = json.loads(f.read(n).decode("utf-8"))
        data0 = f.tell()
        res = {}
        for m in head["modules"]:
            f.seek(data0 + m["decalage_octets"])
            a = array("f")
            a.frombytes(f.read(m["nombre"] * 64))
            if sys.byteorder != "little":
                a.byteswap()
            res[m["nom"]] = a
    return res


def copies(inst, *noms):
    """(x, y, z, lacet, sx, sy, sz) en mètres et radians de Blender, pour les modules nommés."""
    for nom in noms:
        a = inst.get(nom)
        if a is None:
            continue
        for k in range(len(a) // 16):
            o = 16 * k
            yield a[o], a[o + 1], a[o + 2], a[o + 5], a[o + 6], a[o + 7], a[o + 8]


def tourne(x, y, rz):
    c, s = math.cos(rz), math.sin(rz)
    return x * c - y * s, x * s + y * c


def dans(poly, x, y):
    r = False
    for i in range(len(poly)):
        (ax, ay), (bx, by) = poly[i], poly[i - 1]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            r = not r
    return r


class Grille:
    def __init__(s, pas=4.0):
        s.pas, s.c = pas, {}

    def ajoute(s, x, y, v):
        s.c.setdefault((int(x // s.pas), int(y // s.pas)), []).append((x, y, v))

    def pres(s, x, y, r):
        n = int(r // s.pas) + 1
        i, j = int(x // s.pas), int(y // s.pas)
        for a in range(i - n, i + n + 1):
            for b in range(j - n, j + n + 1):
                for px, py, v in s.c.get((a, b), ()):
                    if (px - x) ** 2 + (py - y) ** 2 <= r * r:
                        yield px, py, v

    def libre(s, x, y, r):
        return next(s.pres(x, y, r), None) is None


def fontaine_centre(city):
    lm = next((l for l in city.get("landmarks", []) if l["type"] == "jackson_square"), None)
    if not lm:
        return None
    ox, oy = lm["origin"][:2]
    ux, uy = math.cos(lm["angle"]), math.sin(lm["angle"])
    d = lm["depth"] / 2 + 31.5
    return ox - uy * d, oy + ux * d


def donnees(export=EXPORT):
    """-> (dict écrit dans ambiance.json, {type: [(x, y) en mètres Blender]} pour la carte)."""
    export = Path(export)
    city = json.loads((export.parent / "city.json").read_text(encoding="utf-8"))
    inst = lit_instances(export / "instances.bin")
    graine = int(city.get("seed", 0))
    res = {k: [] for k in TYPES}
    plan = {k: [] for k in TYPES}

    def alea(nom):
        return random.Random(f"{graine}/{nom}")

    def pose(t, r, x, y, z, lacet=0.0, echelle=1.0, a=0.0, b=0.0):
        """x, y, z en mètres de Blender, lacet en radians de Blender."""
        res[t].extend((round(x * 100, 1), round(-y * 100, 1), round(z * 100, 1), round(-math.degrees(lacet), 2), round(echelle, 3),
                       round(r.random(), 4), round(a, 2), round(b, 3)))
        plan[t].append((x, y))

    # ---------------- trottoirs : bandes entre le bord de la dalle d'un îlot et les terrains
    r = alea("litiere")
    dalles = []
    for bloc in city.get("blocks", []):
        sl = bloc.get("slab") or {}
        pts = sl.get("pts") or []
        if len(pts) < 3:
            continue
        dalles.append(pts)
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        for i, rue in enumerate(sl.get("edges", [])):
            if not rue:
                continue
            sw = (city.get("streets", {}).get(rue) or {}).get("sidewalk", 2.4)
            (ax, ay), (bx, by) = pts[i], pts[(i + 1) % len(pts)]
            long_ = math.hypot(bx - ax, by - ay)
            if long_ < 12:
                continue
            ux, uy = (bx - ax) / long_, (by - ay) / long_
            nx, ny = -uy, ux
            if nx * (cx - ax) + ny * (cy - ay) < 0:
                nx, ny = -nx, -ny
            s = 3.0 + r.uniform(0, 5)
            while s < long_ - 3.0:
                d = sw * r.uniform(0.3, 0.62)
                pose("litiere", r, ax + ux * s + nx * d, ay + uy * s + ny * d, 0.163, math.atan2(uy, ux))
                s += r.uniform(5.5, 11.0)

    # ---------------- solives : planchers des galeries (l'origine est au mur ou à la rive, la solive part vers -y local sur sy mètres)
    solives = Grille(4.0)
    for x, y, z, rz, sx, sy, sz in copies(inst, "joist"):
        dx, dy = tourne(0.0, -1.0, rz)
        solives.ajoute(x + dx * sy / 2, y + dy * sy / 2, (z, sy))

    def sol_sous(x, y, z):
        """Hauteur de ce qui reçoit une goutte tombant de (x, y, z) : plancher d'une galerie, sinon trottoir ou sol."""
        bas = [v[0] for _, _, v in solives.pres(x, y, 0.45) if v[0] < z - 0.5]
        if bas:
            return max(bas) + 0.035
        return 0.163 if any(dans(p, x, y) for p in dalles) else 0.005

    # ---------------- gouttes des climatiseurs de façade et leur tache
    r = alea("gouttes")
    occupe = Grille(2.0)
    for x, y, z, rz, sx, sy, sz in copies(inst, *sorted(k for k in inst if k.startswith("clim") and "_" in k)):
        if r.random() > 0.45:
            continue
        dx, dy = tourne(r.choice((-0.38, 0.38)), -0.35, rz)
        px, py, haut = x + dx, y + dy, z - 0.30
        sol = sol_sous(px, py, haut)
        if not 0.8 < haut - sol < 11.0 or not occupe.libre(px, py, 0.8):
            continue
        occupe.ajoute(px, py, 1)
        h, graine_g = (haut - sol) * 100, r.random()
        for t, e in (("gouttes", 1.0), ("taches", r.uniform(0.8, 1.5))):
            pose(t, r, px, py, sol, 0.0, e, h)
            res[t][-3] = round(graine_g, 4)              # même graine : la ride suit la goutte

    # ---------------- terrasses et commerces
    tables = Grille(8.0)
    for x, y, z, *_ in copies(inst, "gueridon", "chalkboard"):
        tables.ajoute(x, y, 1)

    # ventilateurs de plafond : sous les galeries, près des terrasses et des ardoises
    r = alea("ventilateurs")
    poses = Grille(4.0)
    pendus = Grille(4.0)
    for x, y, z, *_ in copies(inst, *[k for k in inst if k.startswith("pendu:")]):
        pendus.ajoute(x, y, z)
    for x, y, z, rz, *_ in copies(inst, "gueridon", "chalkboard"):
        cands = [(math.hypot(px - x, py - y), px, py, v) for px, py, v in solives.pres(x, y, 3.0) if 3.4 <= v[0] <= 5.4 and v[1] >= 1.6]
        for _, px, py, v in sorted(cands):
            if poses.libre(px, py, 3.4) and pendus.libre(px, py, 1.1):
                poses.ajoute(px, py, 1)
                pose("ventilateurs", r, px, py, v[0] - 0.16, r.uniform(0, 6.28))
                break

    # ---------------- lampes
    r = alea("insectes")
    flammes = []
    for x, y, z, rz, *_ in copies(inst, "gas_lamp"):
        dx, dy = tourne(0.0, -0.30, rz)
        flammes.extend((round((x + dx) * 100, 1), round(-(y + dy) * 100, 1), round((z + 0.2) * 100, 1)))
        if r.random() < 0.55:
            pose("insectes", r, x + dx, y + dy, z + 0.3, 0.0)
    for x, y, z, rz, *_ in copies(inst, "street_lantern"):
        if r.random() < 0.4:
            pose("insectes", r, x, y, z + 3.75, 0.0)

    # ---------------- vapeur des bouches d'égout (rare) et fumée des cuisines en toiture, près des terrasses
    r = alea("vapeur")
    for x, y, z, *_ in copies(inst, "manhole"):
        if r.random() < 1 / 7:
            pose("vapeur", r, x, y, 0.0, 0.0, 1.0, 170.0, 1.0)
    r = alea("fumee")
    pris = Grille(16.0)
    for noms, z_haut, proba, haut, force in (((("toit_hatch", "toit_ac1"), 1.0, 0.5, 300.0, 1.0)), (("chimney",), 2.8, 0.12, 420.0, 0.8)):
        for x, y, z, *_ in copies(inst, *noms):
            if r.random() < proba and not tables.libre(x, y, 18.0) and pris.libre(x, y, 35.0):
                pris.ajoute(x, y, 1)
                pose("fumee", r, x, y, z + z_haut, 0.0, 1.0, haut, force)

    # ---------------- fontaine, bulles de l'artiste
    c = fontaine_centre(city)
    if c:
        r = alea("libellules")
        for _ in range(5):
            pose("libellules", r, c[0], c[1], 0.16 + 0.75, 0.0)
        r = alea("bulles")
        chevalets = sorted(((math.hypot(x - c[0], y - c[1]), x, y) for x, y, *_ in copies(inst, "chevalet0", "chevalet1", "chevalet2")))
        if chevalets and chevalets[0][0] < 90:
            _, x, y = chevalets[0]
            pose("bulles", r, x + 1.6, y + 0.4, 1.45, 0.0)

    # ---------------- girouettes, sur quelques cheminées
    r = alea("girouettes")
    pris = Grille(32.0)
    for x, y, z, rz, *_ in copies(inst, "chimney"):
        if r.random() < 0.08 and pris.libre(x, y, 45.0):
            pris.ajoute(x, y, 1)
            pose("girouettes", r, x, y, z + 2.78, 0.0)

    types = {k: dict(TYPES[k], d=res[k]) for k in TYPES}
    return {"graine": graine, "champs": ["x", "y", "z", "lacet", "echelle", "c0", "c1", "c2"], "types": types, "flammes": flammes}, plan


def ecrit_donnees(export=EXPORT, sortie=DONNEES):
    d, plan = donnees(export)
    Path(sortie).parent.mkdir(parents=True, exist_ok=True)
    Path(sortie).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log("données :", sortie, {k: len(v["d"]) // 8 for k, v in d["types"].items()}, "flammes", len(d["flammes"]) // 3)
    return d, plan


def carte(export, plan, image):
    """Carte PNG de contrôle : dalles des îlots et points de chaque type ; à droite, la place Jackson et ses abords."""
    from PIL import Image, ImageDraw
    city = json.loads((Path(export).parent / "city.json").read_text(encoding="utf-8"))
    couleurs = {"litiere": (170, 140, 90), "insectes": (240, 200, 0), "vapeur": (0, 150, 255), "fumee": (90, 90, 90), "gouttes": (0, 200, 200),
                "ventilateurs": (220, 30, 30), "girouettes": (150, 0, 200), "libellules": (0, 160, 0), "bulles": (255, 0, 160)}

    def dessine(w, h, x0, y0, x1, y1, gros):
        im = Image.new("RGB", (w, h), "white")
        g = ImageDraw.Draw(im)
        e = min(w / (x1 - x0), h / (y1 - y0))

        def p(x, y):
            return (x - x0) * e, (y1 - y) * e
        for b in city["blocks"]:
            pts = (b.get("slab") or {}).get("pts")
            if pts:
                g.polygon([p(*q) for q in pts], outline=(185, 185, 185))
        for t, c in couleurs.items():
            ray = gros * (2.4 if t in ("libellules", "bulles", "girouettes", "fumee") else 1.0)
            for x, y in plan[t]:
                if x0 <= x <= x1 and y0 <= y <= y1:
                    a, b_ = p(x, y)
                    g.ellipse((a - ray, b_ - ray, a + ray, b_ + ray), fill=c)
        return im, g

    bx0, by0, bx1, by1 = city["bounds"]
    grand, g = dessine(1700, 790, bx0, by0, bx1, by1, 1.3)
    loupe, _ = dessine(800, 790, -90, -390, 110, -190, 3.0)
    im = Image.new("RGB", (2520, 860), "white")
    im.paste(grand, (0, 70))
    im.paste(loupe, (1720, 70))
    g = ImageDraw.Draw(im)
    x = 20
    for t, c in couleurs.items():
        g.rectangle((x, 24, x + 16, 40), fill=c)
        txt = f"{t} {len(plan[t])}"
        g.text((x + 22, 26), txt, fill="black")
        x += 40 + 7 * len(txt)
    im.save(image)
    log("carte :", image)


# ==================================================================== HLSL
# Repère local d'Unreal (cm). PL : position au repos ; U0 : coin du grain ; U1 : (hasard, genre) ; R, A, B : données de la copie ; W : vent (x, y monde, rafale, phase) ;
# AX, AY : axes locaux dans le monde ; Fo, Dr : force et direction de MPC_Vent. Voir ambiance_blender.py pour les maillages.
def _billboard(cote):
    return f"""
float3 to_ = Cam - pos;
float lt_ = max(length(to_), 1.0);
float3 rt_ = normalize(cross(float3(0.0, 0.0, 1.0), to_ / lt_) + float3(0.0001, 0.0, 0.0));
float3 up_ = normalize(cross(to_ / lt_, rt_));
"""


PRE_PLAT = "float cx = U0.x - 0.5; float cy = 0.5 - U0.y; float r = U1.x; float h = U1.y;\n"

HLSL = {}

HLSL["litiere"] = PRE_PLAT + """
float3 c = PL - float3(cx * 8.0, -cy * 8.0, 0.0);
float2 d0 = float2(cos(radians(Dr)), sin(radians(Dr)));
float proj = dot(d0, normalize(AX).xy);
float sens = proj >= 0.0 ? 1.0 : -1.0;
float papier = step(0.9, h);
float Tb = 4.0 + 6.0 * frac(h * 13.7 + r * 3.1);
float t = Tm / Tb + frac(R * 7.0 + r * 11.3);
float f = frac(t);
float mv = smoothstep(0.0, 0.3, f);
float va = f < 0.3 ? sin(f / 0.3 * 3.14159265) : 0.0;
float gl = (floor(t) + mv) * (25.0 + 110.0 * frac(r * 31.0)) * (1.0 - 0.5 * papier) * (0.35 + 0.65 * abs(proj)) * saturate(Fo * 1.2);
va *= saturate(Fo * (0.3 + 1.4 * W.z));
float x = frac((c.x + sens * gl + R * 400.0 + 200.0) / 400.0) * 400.0 - 200.0;
float bord = smoothstep(198.0, 165.0, abs(x));
float y = c.y + 5.0 * sin(r * 41.0 + floor(t) * 2.1 + mv * 2.0);
float taille = h < 0.4 ? 5.0 + 4.5 * frac(r * 5.3) : (h < 0.62 ? 7.0 : (h < 0.9 ? 1.4 + frac(r * 9.0) * 0.6 : 8.0 + 6.0 * frac(r * 9.0)));
taille *= bord;
float ang = r * 62.8 + (floor(t) + mv) * (1.0 + 4.0 * frac(r * 9.0));
float2 q = float2(cx, cy) * taille;
q = float2(q.x * cos(ang) - q.y * sin(ang), q.x * sin(ang) + q.y * cos(ang));
float bascule = va * 1.3 * sin(Tm * (7.0 + 5.0 * r) + r * 20.0);
float saut = va * (1.0 + 7.0 * frac(r * 5.3)) * (1.0 - 0.6 * papier);
return float3(x + q.x, y + q.y * cos(bascule), c.z + saut + abs(q.y * sin(bascule)));
"""

HLSL["poussiere"] = """
float cx = U0.x - 0.5; float cy = 0.5 - U0.y; float r = U1.x; float h = U1.y;
float3 c = PL - float3(cx * 0.8, 0.0, cy * 0.8);
float2 d0 = float2(cos(radians(Dr)), sin(radians(Dr)));
float2 dl = float2(dot(d0, normalize(AX).xy), dot(d0, normalize(AY).xy));
float3 pos = c;
pos.xy += dl * Tm * (3.0 + 9.0 * h) * Fo;
pos.xy = frac((pos.xy + 250.0 + R * 500.0) / 500.0) * 500.0 - 250.0;
pos.x += 14.0 * sin(Tm * (0.23 + 0.3 * r) + r * 40.0);
pos.y += 14.0 * cos(Tm * (0.19 + 0.3 * h) + h * 33.0);
pos.z = frac((c.z + Tm * 7.0 * (h - 0.4) + 6.0 * sin(Tm * 0.4 + r * 20.0)) / 320.0) * 320.0;
""" + _billboard(0.8) + """
float taille = (0.25 + 0.55 * frac(r * 7.0)) * (frac(h * 11.0) > 0.94 ? 2.0 : 1.0);
taille *= smoothstep(70.0, 160.0, lt_) * smoothstep(850.0, 600.0, lt_);
return pos + rt_ * (cx * taille) + up_ * (cy * taille);
"""

HLSL["insectes"] = """
float cx = U0.x - 0.5; float cy = 0.5 - U0.y; float r = U1.x; float h = U1.y;
float sens = h > 0.5 ? 1.0 : -1.0;
float a = r * 6.2832 + R * 6.2832 + Tm * (1.8 + 3.5 * frac(r * 3.7)) * sens + 1.3 * sin(Tm * (2.1 + h) + r * 17.0);
float ray = 7.0 + 34.0 * frac(r * 9.0) * (0.7 + 0.3 * sin(Tm * 0.9 + h * 23.0));
float3 pos = float3(cos(a) * ray, sin(a * 1.13) * ray, (frac(r * 5.0) - 0.45) * 45.0 + 9.0 * sin(Tm * (1.7 + 2.0 * h) + r * 50.0));
pos += 3.0 * float3(sin(Tm * 13.0 + r * 50.0), sin(Tm * 11.0 + r * 90.0), sin(Tm * 17.0 + h * 70.0));
""" + _billboard(1.2) + """
float taille = frac(h * 7.0) > 0.85 ? 2.4 : 1.0;
return pos + rt_ * (cx * taille * (0.7 + 0.5 * abs(sin(Tm * 37.0 + r * 9.0)))) + up_ * (cy * taille * 0.7);
"""

# vapeur et fumée : A = hauteur de la colonne (cm)
HLSL["vapeur"] = """
float cx = U0.x - 0.5; float cy = 0.5 - U0.y; float k = U1.x; float h = U1.y;
float age = frac(Tm / (3.5 + A * 0.008) + k + R);
float2 d0 = normalize(W.xy + float2(0.0001, 0.0));
float2 dl = float2(dot(d0, normalize(AX).xy), dot(d0, normalize(AY).xy));
float3 pos = float3(0.0, 0.0, A * pow(age, 0.85));
pos.xy += dl * pow(age, 1.5) * A * (0.12 + 0.75 * W.z);
pos.xy += A * 0.07 * age * float2(sin(Tm * 0.9 + k * 40.0 + age * 5.0), cos(Tm * 0.7 + h * 30.0 + age * 4.0));
""" + _billboard(30.0) + """
float taille = A * (0.09 + 0.34 * age) * (0.75 + 0.5 * h);
float an = h * 6.2832 + age * (h > 0.5 ? 1.2 : -1.2);
float2 q = float2(cx * cos(an) - cy * sin(an), cx * sin(an) + cy * cos(an)) * taille;
return pos + rt_ * q.x + up_ * q.y;
"""

# goutte : A = hauteur de chute (cm) ; la copie est posée au sol
HLSL["goutte"] = """
float cx = U0.x - 0.5; float cy = 0.5 - U0.y;
float P = 1.3 + 2.2 * frac(R * 7.7);
float tf = sqrt(2.0 * A / 981.0);
float t = frac(Tm / P + R) * P;
float vu = t < tf ? 1.0 : 0.0;
float3 pos = float3(0.0, 0.0, max(A - 490.5 * t * t, 0.5));
""" + _billboard(3.0) + """
return pos + (rt_ * (cx * 0.7) + up_ * (cy * (1.0 + 3.5 * min(t, tf)))) * vu;
"""

HLSL["bulles"] = """
float cx = U0.x - 0.5; float cy = 0.5 - U0.y; float r = U1.x; float h = U1.y;
float P = 6.0 + 6.0 * h;
float tc = Tm / P + r;
float age = frac(tc);
float hc = frac(sin((floor(tc) + r * 57.0) * 12.9898) * 43758.5453);
float2 d0 = normalize(W.xy + float2(0.0001, 0.0));
float2 dl = float2(dot(d0, normalize(AX).xy), dot(d0, normalize(AY).xy));
float3 pos = float3(cos(hc * 6.2832), sin(hc * 6.2832), 0.0) * (age * 55.0);
pos.xy += dl * age * age * 260.0 * (0.25 + W.z);
pos.x += 16.0 * age * sin(Tm * 1.3 + r * 40.0);
pos.y += 16.0 * age * cos(Tm * 1.1 + h * 30.0);
pos.z = age * (70.0 + 170.0 * hc) - 45.0 * age * age + 6.0 * sin(Tm * 2.0 + r * 9.0);
""" + _billboard(6.0) + """
float vie = 0.55 + 0.4 * frac(hc * 7.0);
float taille = (2.0 + 4.5 * frac(hc * 13.0) * frac(hc * 13.0)) * smoothstep(0.0, 0.08, age) * (age < vie ? 1.0 : 0.0);
return pos + rt_ * (cx * taille) + up_ * (cy * taille);
"""

HLSL["ventilateur"] = """
if (U1.x < 0.5) { return PL; }
float an = R * 6.2832 + Tm * (2.8 + 4.5 * frac(R * 5.7)) * (frac(R * 13.0) > 0.08 ? 1.0 : 0.0);
float c = cos(an), s = sin(an);
return float3(PL.x * c - PL.y * s, PL.x * s + PL.y * c, PL.z);
"""
HLSL["ventilateur_normale"] = """
if (U1.x < 0.5) { return normalize(N); }
float an = R * 6.2832 + Tm * (2.8 + 4.5 * frac(R * 5.7)) * (frac(R * 13.0) > 0.08 ? 1.0 : 0.0);
float c = cos(an), s = sin(an);
float3 n = normalize(N);
return float3(n.x * c - n.y * s, n.x * s + n.y * c, n.z);
"""

HLSL["girouette"] = """
if (U1.x < 0.5) { return PL; }
float a = radians(Dr) + 0.22 * sin(Tm * 0.37 + R * 6.0) + 0.5 * (W.z - 0.3) * sin(Tm * 0.93 + R * 17.0);
float2 d = float2(cos(a), sin(a));
float2 ax = normalize(AX).xy, ay = normalize(AY).xy;
float2 v = -float2(dot(d, ax), dot(d, ay));
return float3(PL.x * v.x - PL.y * v.y, PL.x * v.y + PL.y * v.x, PL.z);
"""

HLSL["libellule"] = """
float tt = Tm * 0.45 + R * 100.0;
float a = floor(tt) * 1.9 + smoothstep(0.0, 0.3, frac(tt)) * 1.9 + R * 6.2832;
float r1 = 130.0 + 190.0 * frac(R * 3.3);
float3 pos = float3(cos(a) * r1, sin(a * 1.7 + R * 9.0) * r1 * 0.75, 40.0 * sin(Tm * 0.6 + R * 20.0) + 30.0 * frac(R * 7.0));
pos += 1.5 * float3(sin(Tm * 9.0 + R * 40.0), sin(Tm * 7.0 + R * 70.0), sin(Tm * 11.0 + R * 20.0));
float2 tg = normalize(float2(-sin(a) * r1, cos(a * 1.7 + R * 9.0) * 1.7 * r1 * 0.75) + float2(0.001, 0.0));
float3 p = PL;
if (U1.x > 1.5) { p.z += abs(p.y) * 0.55 * sin(Tm * 140.0 + U1.x * 2.0); }
return pos + float3(p.x * tg.x - p.y * tg.y, p.x * tg.y + p.y * tg.x, p.z);
"""

# ---------------- pixels : float4(couleur, couverture)
_TRAME = "float tr = frac(52.9829189 * frac(dot(Parameters.SvPosition.xy + float(View.StateFrameIndexMod8) * 5.588238, float2(0.06711056, 0.00583715))));\n"

HLSL["litiere_px"] = """
float2 q = U0 * 2.0 - 1.0; float r = U1.x; float h = U1.y;
float m; float3 c;
if (h < 0.62) {
    float larg = (1.0 - q.x * q.x) * (0.42 + 0.25 * frac(r * 17.0)) * (1.0 + 0.12 * sin(q.x * 19.0 + r * 40.0));
    m = step(abs(q.y - 0.08 * sin(q.x * 3.0 + r * 9.0)), larg);
    float k = frac(r * 23.0);
    c = k < 0.45 ? float3(0.16, 0.09, 0.03) : (k < 0.75 ? float3(0.27, 0.19, 0.05) : (k < 0.9 ? float3(0.11, 0.12, 0.035) : float3(0.07, 0.04, 0.022)));
    c *= (abs(q.y - 0.08 * sin(q.x * 3.0 + r * 9.0)) < 0.035 ? 1.45 : 0.85 + 0.3 * frac(sin(dot(floor(q * 7.0), float2(12.9, 78.2))) * 43758.5));
} else if (h < 0.9) {
    m = step(dot(q, q), 0.85);
    float k = frac(r * 23.0);
    c = k < 0.3 ? float3(0.12, 0.02, 0.2) : (k < 0.6 ? float3(0.02, 0.18, 0.05) : (k < 0.9 ? float3(0.45, 0.28, 0.02) : float3(0.4, 0.04, 0.12)));
} else {
    float bavure = 0.07 * sin(q.x * 13.0 + r * 30.0) + 0.05 * sin(q.y * 17.0 + r * 50.0);
    m = step(max(abs(q.x), abs(q.y) * 1.45) + bavure, 0.93);
    c = float3(0.5, 0.48, 0.42) * (0.8 + 0.25 * r);
    c *= (frac(q.y * 6.0) < 0.4 && abs(q.x) < 0.75 && frac(r * 5.0) < 0.6) ? 0.55 : 1.0;
    c *= 0.9 + 0.12 * sin(q.x * 5.0 + q.y * 3.0 + r * 9.0);
}
return float4(c, m);
"""

HLSL["grain_px"] = """
float2 q = U0 * 2.0 - 1.0;
""" + _TRAME + """
float a = saturate(1.15 - dot(q, q)) * Op;
return float4(Coul, a > tr ? 1.0 : 0.0);
"""

HLSL["vapeur_px"] = """
float2 q = U0 * 2.0 - 1.0; float k = U1.x; float h = U1.y;
float age = frac(Tm / (3.5 + A * 0.008) + k + R);
float2 u = U0 * 3.0 + h * 17.0 + age * float2(0.7, -1.3);
float n = 0.0; float amp = 0.55;
for (int i = 0; i < 3; i++) {
    float2 g = floor(u); float2 f = frac(u); f = f * f * (3.0 - 2.0 * f);
    float a0 = frac(sin(dot(g, float2(127.1, 311.7))) * 43758.5453), a1 = frac(sin(dot(g + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
    float a2 = frac(sin(dot(g + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453), a3 = frac(sin(dot(g + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    n += amp * lerp(lerp(a0, a1, f.x), lerp(a2, a3, f.x), f.y);
    u *= 2.1; amp *= 0.5;
}
float a = saturate(1.0 - dot(q, q));
a *= a * saturate(n * 1.9 - 0.35) * smoothstep(0.0, 0.12, age) * (1.0 - age) * Op * B * Force;
return saturate(a);
"""

HLSL["goutte_px"] = """
float2 q = U0 * 2.0 - 1.0;
return step(dot(q, q), 1.0);
"""

# tache sombre et mouillée sous la goutte ; renvoie la couverture ; D : vecteur du centre de la copie au point (cm, monde)
HLSL["tache_px"] = """
float d = length(D.xy);
float an = atan2(D.y, D.x);
float bord = 15.0 * Ec * (0.62 + 0.2 * sin(an * 3.0 + R * 40.0) + 0.1 * sin(an * 7.0 + R * 90.0));
""" + _TRAME + """
float a = smoothstep(bord + 1.5, bord - 2.5, d);
float ecl = step(0.93, frac(sin(dot(floor(D.xy / 1.3), float2(12.9898, 78.233))) * 43758.5453)) * step(d, bord + 6.0);
return max(a * 0.92, ecl * 0.7) > tr ? 1.0 : 0.0;
"""
HLSL["tache_normale"] = """
float P = 1.3 + 2.2 * frac(R * 7.7);
float tf = sqrt(2.0 * A / 981.0);
float age = frac(Tm / P + R) * P - tf;
if (age < 0.0) { age += P; }
float d = max(length(D.xy), 0.01);
float x = d - age * 22.0;
float pente = 0.35 * sin(x * 2.6) * exp(-x * x / 7.0) * exp(-age * 3.5);
return normalize(float3(D.xy / d * pente, 1.0));
"""

HLSL["bulle_normale"] = """
float2 q = (U0 * 2.0 - 1.0);
float nz = sqrt(saturate(1.0 - dot(q, q)));
float3 v = normalize(V);
float3 rt = normalize(cross(float3(0.0, 0.0, 1.0), v) + float3(0.0001, 0.0, 0.0));
float3 up = normalize(cross(v, rt));
return normalize(rt * q.x - up * q.y + v * (nz + 0.05));
"""
HLSL["bulle_px"] = """
float2 q = U0 * 2.0 - 1.0;
float d2 = dot(q, q);
float nz = sqrt(saturate(1.0 - d2));
""" + _TRAME + """
float a = d2 > 1.0 ? 0.0 : 0.07 + 0.8 * pow(1.0 - nz, 2.0) + 0.9 * smoothstep(0.035, 0.0, dot(q - float2(-0.4, -0.45), q - float2(-0.4, -0.45)));
float3 c = 0.62 + 0.38 * cos(6.2832 * (nz * 1.7 + U1.x + q.y * 0.3 + float3(0.0, 0.33, 0.67)));
return float4(c, a > tr ? 1.0 : 0.0);
"""

# néon : un tiers des enseignes a un faux contact, qui grésille moins d'une seconde toutes les 25 s environ ; Ow : origine de la copie
HLSL["neon_vie"] = """
float h = frac(sin(dot(floor(Ow.xy / 50.0), float2(12.9898, 78.233))) * 43758.5453);
float sec = floor(Tm * 1.25 + h * 100.0);
float coup = frac(sin((sec + h * 731.0) * 91.345) * 43758.5453) < 0.05 ? 1.0 : 0.0;
float saut = frac(sin(floor(Tm * 17.0 + h * 50.0) * 47.77) * 43758.5453) < 0.45 ? 0.85 : 0.0;
float faux = h < 0.35 ? 1.0 : 0.0;
return 1.0 - Actif * (faux * coup * saut + 0.025 * sin(Tm * 47.0 + h * 40.0));
"""

HLSL["flamme_vie"] = """
float h = frac(sin(dot(floor(Ow.xy / 50.0), float2(39.3468, 11.135))) * 43758.5453) * 100.0;
float u = Tm * 8.0 + h;
float i = floor(u); float f = frac(u); f = f * f * (3.0 - 2.0 * f);
float n = lerp(frac(sin(i * 12.9898) * 43758.5453), frac(sin((i + 1.0) * 12.9898) * 43758.5453), f);
return lerp(1.0, 0.68 + 0.5 * n + 0.1 * sin(Tm * 23.0 + h), Actif);
"""


# ==================================================================== assets
def _outils():
    import graphe_mat
    return graphe_mat


def regle(e, **props):
    for k, v in props.items():
        try:
            e.set_editor_property(k, v)
        except Exception as ex:
            log("propriété ignorée", type(e).__name__, k, str(ex)[:80])


def nouveau(nom, **props):
    EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
    chemin = f"{AMB}/{nom}"
    if EAL.does_asset_exist(chemin):
        m = unreal.load_asset(chemin)
        MEL.delete_all_material_expressions(m)
    else:
        EAL.make_directory(AMB)
        m = unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, AMB, unreal.Material, unreal.MaterialFactoryNew())
    base = dict(two_sided=True, used_with_instanced_static_meshes=True, blend_mode=unreal.BlendMode.BLEND_OPAQUE,
                shading_model=unreal.MaterialShadingModel.MSM_DEFAULT_LIT, tangent_space_normal=True, max_world_position_offset_displacement=0.0)
    base.update(props)
    regle(m, **base)
    return m


def fin(m):
    gm = _outils()
    for e in gm.ECHECS:
        log("graphe :", m.get_name(), e)
    ECHECS.extend(f"{m.get_name()} : {e}" for e in gm.ECHECS)
    del gm.ECHECS[:]
    try:
        unreal.MaterialEditingLibrary.recompile_material(m)
    except Exception as ex:
        log("matériau non compilé :", m.get_name(), str(ex)[:80])
    unreal.EditorAssetLibrary.save_loaded_asset(m)
    return m


ECHECS = []


def mpc_ambiance():
    """MPC_Ambiance : Actif (vc.ambiance), Vapeur (force de la vapeur et de la fumée selon la hauteur du soleil) ; écrits par le greffon."""
    EAL = unreal.EditorAssetLibrary
    chemin = f"{MAT}/MPC_Ambiance"
    if EAL.does_asset_exist(chemin):
        return unreal.load_asset(chemin)
    c = unreal.AssetToolsHelpers.get_asset_tools().create_asset("MPC_Ambiance", MAT, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
    ps = []
    for nom, v in (("Actif", 1.0), ("Vapeur", 0.5)):
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", nom)
        p.set_editor_property("default_value", v)
        ps.append(p)
    c.set_editor_property("scalar_parameters", ps)
    EAL.save_loaded_asset(c)
    return c


class Commun:
    """Entrées communes d'un graphe de particule."""

    def __init__(s, g):
        import tissus
        import vent_vegetal
        X = _outils().X
        P = unreal.MaterialPositionTransformSource
        s.g, s.P, s.X = g, P, X
        s.tm = X(g, g.n("Time"))
        s.u0, s.u1 = g.uv(0), g.uv(1)
        s.r, s.a, s.b = g.inst1(0, 0.3), g.inst1(1, 100.0), g.inst1(2, 1.0)
        tissus.collection_vent()
        s.fo = g.mpc(f"{MAT}/MPC_Vent", "Force")
        s.dr = g.mpc(f"{MAT}/MPC_Vent", "Direction")
        s.vent_ = None
        s._tissus, s._vv = tissus, vent_vegetal

    def vent(s):
        if s.vent_ is None:
            s.vent_ = s._tissus.noeud_vent_monde(s.g, s._vv.pivot(s.g), s.tm)
        return s.vent_

    def axe(s, v):
        g = s.g
        t = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
                transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
        g.lie(g.k_(v), t, "")
        return s.X(g, t)

    def local(s, x):
        g = s.g
        t = s.X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=s.P.TRANSFORMPOSSOURCE_WORLD, transform_type=s.P.TRANSFORMPOSSOURCE_INSTANCE))
        g.lie(x, t.e, "")
        return t

    def monde(s, x):
        g = s.g
        t = s.X(g, g.n(unreal.MaterialExpressionTransformPosition, transform_source_type=s.P.TRANSFORMPOSSOURCE_INSTANCE, transform_type=s.P.TRANSFORMPOSSOURCE_WORLD))
        g.lie(x, t.e, "")
        return t

    def deplace(s, nom):
        """Branche le décalage des sommets calculé par HLSL[nom] (qui rend la nouvelle position locale)."""
        g = s.g
        code = HLSL[nom]
        wp = g.poswm()
        dispo = {"PL": lambda: s.local(wp), "U0": lambda: s.u0, "U1": lambda: s.u1, "R": lambda: s.r, "A": lambda: s.a, "Tm": lambda: s.tm, "W": s.vent,
                 "Fo": lambda: s.fo, "Dr": lambda: s.dr, "AX": lambda: s.axe((1, 0, 0)), "AY": lambda: s.axe((0, 1, 0)),
                 "Cam": lambda: s.local(s.X(g, g.n(unreal.MaterialExpressionCameraPositionWS)))}
        ent = {k: f() for k, f in dispo.items() if utilise(code, k)}
        g.sortie("wpo", s.monde(g.custom(code, ent, 3, nom)) - wp)


def utilise(code, nom):
    import re
    return re.search(r"(?<![A-Za-z0-9_.])" + nom + r"(?![A-Za-z0-9_])", code) is not None


def maitres():
    """Les matériaux de /Game/Ambiance. -> {nom de maillage ou de type: matériau}."""
    gm = _outils()
    Graphe, X = gm.Graphe, gm.X
    BM, SM = unreal.BlendMode, unreal.MaterialShadingModel
    mpc_ambiance()
    res = {}
    masque = dict(blend_mode=BM.BLEND_MASKED)
    foliage = dict(blend_mode=BM.BLEND_MASKED, shading_model=SM.MSM_TWO_SIDED_FOLIAGE)

    def depl(m, v):
        regle(m, max_world_position_offset_displacement=float(v))

    # ---- litière
    m = nouveau("M_AmbLitiere", tangent_space_normal=False, **foliage)
    depl(m, 500)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("litiere")
    px = g.custom(HLSL["litiere_px"], {"U0": c.u0, "U1": c.u1}, 4, "litiere_px")
    g.sortie("base", px.rgb)
    g.sortie("sss", px.rgb * 0.8)
    g.sortie("masque", px.a)
    g.sortie("normal", g.k_((0.0, 0.0, 1.0)))
    g.sortie("rug", 0.75)
    g.sortie("specular", 0.25)
    res["litiere"] = fin(m)

    # ---- poussière et pollen : le feuillage à deux faces les allume à contre-jour
    for nom, mesh, coul, op, trans, dm in (("M_AmbPoussiere", "poussiere", (0.55, 0.5, 0.38), 0.55, 3.0, 800), ("M_AmbInsectes", "insectes", (0.14, 0.11, 0.08), 0.85, 2.5, 120)):
        m = nouveau(nom, **foliage)
        depl(m, dm)
        g = Graphe(m)
        c = Commun(g)
        c.deplace(mesh)
        px = g.custom(HLSL["grain_px"], {"U0": c.u0, "Coul": g.k_(coul), "Op": g.k_(op)}, 4, "grain_px")
        g.sortie("base", px.rgb)
        g.sortie("sss", px.rgb * trans)
        g.sortie("masque", px.a)
        g.sortie("rug", 0.9)
        g.sortie("specular", 0.2)
        res[mesh] = fin(m)

    # ---- vapeur et fumée (translucides, rares, hors Nanite)
    for nom, cle, coul, op in (("M_AmbVapeur", "vapeur", (0.75, 0.76, 0.78), 0.34), ("M_AmbFumee", "fumee", (0.28, 0.28, 0.3), 0.42)):
        m = nouveau(nom, blend_mode=BM.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
        depl(m, 900)
        g = Graphe(m)
        c = Commun(g)
        c.deplace("vapeur")
        force = g.mpc(f"{MAT}/MPC_Ambiance", "Vapeur")
        a = g.custom(HLSL["vapeur_px"], {"U0": c.u0, "U1": c.u1, "Tm": c.tm, "R": c.r, "A": c.a, "B": c.b, "Op": g.sp("Opacite", op, "Aspect"), "Force": force}, 1, "vapeur_px")
        g.sortie("opacite", a)
        g.sortie("base", g.k_(coul))
        g.sortie("rug", 1.0)
        res[cle] = fin(m)

    # ---- goutte : renvoie le ciel
    m = nouveau("M_AmbGoutte", **masque)
    depl(m, 1300)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("goutte")
    g.sortie("masque", g.custom(HLSL["goutte_px"], {"U0": c.u0}, 1, "goutte_px"))
    g.sortie("base", g.k_((0.75, 0.8, 0.85)))
    g.sortie("metal", 1.0)
    g.sortie("rug", 0.08)
    res["goutte"] = fin(m)

    # ---- tache mouillée et ride
    m = nouveau("M_AmbTache", tangent_space_normal=False, **masque)
    g = Graphe(m)
    c = Commun(g)
    d = g.poswm() - c._vv.pivot(g)
    ec = g.app(g.app(g.k_(1.0), 0.0), 0.0)
    ax = g.n("Transform", transform_source_type=unreal.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
             transform_type=unreal.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    g.lie(ec, ax, "")
    taille = g.custom("return length(V);", {"V": X(g, ax)}, 1, "echelle")
    g.sortie("masque", g.custom(HLSL["tache_px"], {"D": d, "Ec": taille, "R": c.r}, 1, "tache_px"))
    g.sortie("normal", g.custom(HLSL["tache_normale"], {"D": d, "Tm": c.tm, "R": c.r, "A": c.a}, 3, "tache_normale"))
    g.sortie("base", g.k_((0.035, 0.032, 0.028)))
    g.sortie("rug", 0.07)
    g.sortie("specular", 0.4)
    res["tache"] = fin(m)

    # ---- bulles de savon
    m = nouveau("M_AmbBulle", tangent_space_normal=False, **masque)
    depl(m, 500)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("bulles")
    px = g.custom(HLSL["bulle_px"], {"U0": c.u0, "U1": c.u1}, 4, "bulle_px")
    g.sortie("base", px.rgb)
    g.sortie("masque", px.a)
    g.sortie("normal", g.custom(HLSL["bulle_normale"], {"U0": c.u0, "V": X(g, g.n("CameraVectorWS"))}, 3, "bulle_normale"))
    g.sortie("metal", 0.9)
    g.sortie("rug", 0.04)
    res["bulles"] = fin(m)

    # ---- ventilateur
    m = nouveau("M_AmbVentilateur", tangent_space_normal=False, two_sided=False)
    depl(m, 160)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("ventilateur")
    g.sortie("normal", g.custom(HLSL["ventilateur_normale"], {"N": X(g, g.n("VertexNormalWS")), "U1": c.u1, "R": c.r, "Tm": c.tm}, 3, "ventilateur_normale"))
    teinte = c.u1.y
    g.sortie("base", g.lerp(g.lerp((0.045, 0.028, 0.016), (0.55, 0.45, 0.28), g.ss(0.2, 0.45, teinte)), (0.075, 0.035, 0.016), g.ss(0.7, 0.9, teinte)))
    g.sortie("metal", g.lerp(0.7, 0.0, g.ss(0.2, 0.45, teinte)))
    g.sortie("rug", 0.4)
    res["ventilateur"] = fin(m)

    # ---- girouette
    m = nouveau("M_AmbGirouette")
    depl(m, 100)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("girouette")
    g.sortie("base", g.k_((0.02, 0.028, 0.025)))
    g.sortie("metal", 0.8)
    g.sortie("rug", 0.55)
    res["girouette"] = fin(m)

    # ---- libellule
    m = nouveau("M_AmbLibellule", **foliage)
    depl(m, 500)
    g = Graphe(m)
    c = Commun(g)
    c.deplace("libellule")
    aile = g.ss(1.4, 1.8, c.u1.x)
    corps = g.lerp((0.012, 0.09, 0.12), (0.03, 0.05, 0.02), g.ss(0.2, 0.8, c.u1.y))
    base = g.lerp(corps, (0.35, 0.42, 0.45), aile)
    g.sortie("base", base)
    g.sortie("sss", base * aile)
    trame = g.custom(_TRAME + "return (Aile > 0.5 ? 0.35 : 1.0) > tr ? 1.0 : 0.0;", {"Aile": aile}, 1, "trame")
    g.sortie("masque", trame)
    g.sortie("rug", 0.25)
    g.sortie("metal", g.lerp(0.6, 0.0, aile))
    res["libellule"] = fin(m)
    return res


def maitre_neon():
    """Copie de M_Emissif (couleur des sommets) dont quelques enseignes grésillent ; remplace MI_neon sur les seuls modules neon_* (tissus.applique)."""
    gm = _outils()
    Graphe, X = gm.Graphe, gm.X
    import vent_vegetal
    m = nouveau("M_AmbNeon")
    g = Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    actif = g.mpc(f"{MAT}/MPC_Ambiance", "Actif")
    col = g.colsommet()
    vie = g.custom(HLSL["neon_vie"], {"Ow": vent_vegetal.pivot(g), "Tm": X(g, g.n("Time")), "Actif": actif}, 1, "neon_vie")
    g.sortie("emis", col * (g.lerp(1.2, 13.0, nuit) * EM_UNITE) * vie)
    g.sortie("base", col)
    g.sortie("rug", 0.3)
    g.sortie("metal", 0.0)
    return fin(m)


def maitre_flamme():
    """Flamme des lanternes à gaz de façade : M_EmissifVent (balancement) plus le vacillement."""
    gm = _outils()
    Graphe, X = gm.Graphe, gm.X
    import vent_vegetal
    m = nouveau("M_AmbFlamme", max_world_position_offset_displacement=vent_vegetal.SOUS_PLAFOND_CM + 10.0)
    g = Graphe(m)
    nuit = g.mpc(f"{MAT}/MPC_Ville", "Nuit")
    actif = g.k_(1.0)        # pas MPC_Ambiance : avec MPC_Ville (nuit) et MPC_Vent, ce serait une troisième collection, et Unreal n'en admet que deux (flamme grise sinon)
    vie = g.custom(HLSL["flamme_vie"], {"Ow": vent_vegetal.pivot(g), "Tm": X(g, g.n("Time")), "Actif": actif}, 1, "flamme_vie")
    g.sortie("emis", g.k_((1.0, 0.42, 0.1)) * (g.lerp(25.0, 160.0, nuit) * EM_UNITE) * vie)
    g.sortie("base", g.k_((1.0, 0.6, 0.2)))
    g.sortie("rug", 0.3)
    g.sortie("wpo", vent_vegetal.noeud_pendule(g))
    return fin(m)


def instance_mat(nom, parent, scalaires=()):
    EAL, MEL = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
    chemin = f"{MAT}/{nom}"
    mi = unreal.load_asset(chemin) if EAL.does_asset_exist(chemin) else \
        unreal.AssetToolsHelpers.get_asset_tools().create_asset(nom, MAT, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    for p, v in scalaires:
        MEL.set_material_instance_scalar_parameter_value(mi, p, float(v))
    mi.modify()
    EAL.save_loaded_asset(mi)
    return mi


# ==================================================================== étapes
# agrandissement de la boîte englobante (cm) : (vers -x -y -z, vers +x +y +z)
DEBORD = {"litiere": ((20, 20, 5), (20, 20, 30)), "goutte": ((10, 10, 10), (10, 10, 1150)), "vapeur": ((350, 350, 20), (350, 350, 260)),
          "bulles": ((320, 320, 60), (320, 320, 80)), "libellule": ((340, 340, 80), (340, 340, 90)), "insectes": ((15, 15, 20), (15, 15, 20))}
def etape_blender():
    src = Path(__file__).with_name("ambiance_blender.py")
    fbx = EXPORT / "ambiance"
    pieces = sorted({t["mesh"] for t in TYPES.values()})
    if all((fbx / f"SM_Amb_{p}.fbx").exists() and (fbx / f"SM_Amb_{p}.fbx").stat().st_mtime >= src.stat().st_mtime for p in pieces):
        log("FBX à jour")
        return
    exe = Path(ENV.get("VC_BLENDER") or "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe")
    r = subprocess.run([str(exe), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(src), "--", str(fbx)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("Blender : " + r.stdout[-600:] + r.stderr[-600:])
    log("FBX écrits")


def etape_assets():
    EAL = unreal.EditorAssetLibrary
    AT = unreal.AssetToolsHelpers.get_asset_tools()
    EAL.make_directory(AMB)
    ui = unreal.FbxImportUI()
    for k, v in (("import_mesh", True), ("import_textures", False), ("import_materials", False), ("import_as_skeletal", False), ("import_animations", False),
                 ("automated_import_should_detect_type", False), ("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)):
        ui.set_editor_property(k, v)
    regle(ui.static_mesh_import_data, build_nanite=False, generate_lightmap_u_vs=False, auto_generate_collision=False, combine_meshes=True, convert_scene=True,
          convert_scene_unit=True, force_front_x_axis=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
          remove_degenerates=False, import_uniform_scale=1.0)
    pieces = sorted({t["mesh"] for t in TYPES.values()})
    taches = []
    for p in pieces:
        t = unreal.AssetImportTask()
        t.filename, t.destination_path, t.destination_name = str(EXPORT / "ambiance" / f"SM_Amb_{p}.fbx"), AMB, f"SM_Amb_{p}"
        t.automated, t.save, t.replace_existing, t.replace_existing_settings = True, False, True, True
        t.factory, t.options = unreal.FbxFactory(), ui
        taches.append(t)
    AT.import_asset_tasks(taches)
    mats = maitres()
    for p in pieces:
        mesh = unreal.load_asset(f"{AMB}/SM_Amb_{p}")
        if mesh is None:
            raise RuntimeError("maillage non importé : " + p)
        mesh.set_material(0, mats[p])
        if p in DEBORD:                             # le décalage des sommets sort de la boîte du maillage : l'agrandir, sinon le grain disparaît au bord de l'image
            bas, haut = DEBORD[p]
            mesh.set_editor_property("negative_bounds_extension", unreal.Vector(*bas))
            mesh.set_editor_property("positive_bounds_extension", unreal.Vector(*haut))
        EAL.save_loaded_asset(mesh)
    log("maillages et matériaux :", pieces)
    instance_mat("MI_AmbNeon", maitre_neon())
    instance_mat("MI_AmbFlamme", maitre_flamme(), (("VentType", 3.0), ("VentAmplitude", 1.0)))
    # rattachement aux modules concernés (refait ensuite par tissus.applique à chaque réimport)
    import tissus
    noms = [str(a).rsplit("/", 1)[-1].split(".")[0][3:] for a in EAL.list_assets(MODULES, recursive=False, include_folder=False)]
    total = 0
    for nom in noms:
        if nom.startswith("neon_") or nom == "gas_lamp":
            mesh = unreal.load_asset(f"{MODULES}/SM_{nom}")
            n = tissus.applique(mesh, nom)
            if n:
                EAL.save_loaded_asset(mesh)
            total += n
    log("emplacements de néons et de flammes rattachés :", total)


def etape_placer():
    """Un acteur VCAmbianceActeur, toujours chargé, qui porte les références (maillages, matériaux, collection) : elles suivent ainsi la cuisson du jeu."""
    les = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if "L_VieuxCarre" not in str(unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world().get_name()):
        if not les.load_level("/Game/Ville/L_VieuxCarre"):
            raise RuntimeError("niveau introuvable")
    lb = unreal.WorldPartitionBlueprintLibrary
    guids = [d.guid for d in lb.get_actor_descs() if str(d.folder_path).startswith(DOSSIER)]
    if guids:
        lb.load_actors(guids)
    for a in list(eas.get_all_level_actors()):
        if str(a.get_folder_path()).startswith(DOSSIER):
            eas.destroy_actor(a)
    cls = unreal.load_class(None, "/Script/VCAmbiance.VCAmbianceActeur")
    if cls is None:
        raise RuntimeError("greffon VCAmbiance absent ou non compilé")
    a = eas.spawn_actor_from_class(cls, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    a.set_actor_label("Ambiance")
    a.set_folder_path(DOSSIER)
    regle(a, is_spatially_loaded=False)
    maillages = {p: unreal.load_asset(f"{AMB}/SM_Amb_{p}") for p in sorted({t["mesh"] for t in TYPES.values()})}
    a.set_editor_property("maillages", maillages)
    a.set_editor_property("materiaux", {"fumee": unreal.load_asset(f"{AMB}/M_AmbFumee")})
    a.set_editor_property("collection", mpc_ambiance())
    a.set_editor_property("collection_ville", unreal.load_asset(f"{MAT}/MPC_Ville"))
    les.save_current_level()
    log("acteur d'ambiance placé")


def main():
    log("étapes :", SOUS)
    if "donnees" in SOUS:
        ecrit_donnees()
    if "blender" in SOUS:
        etape_blender()
    if "assets" in SOUS:
        etape_assets()
    if "placer" in SOUS:
        etape_placer()
    if ECHECS:
        raise RuntimeError("graphes incomplets : " + " ; ".join(ECHECS[:8]))
    log("terminé")


if __name__ == "__main__":
    if unreal:
        main()
    else:
        import argparse
        p = argparse.ArgumentParser()
        p.add_argument("--donnees", action="store_true")
        p.add_argument("--carte")
        p.add_argument("--export", default=str(EXPORT))
        p.add_argument("--sortie", default=str(DONNEES))
        a = p.parse_args()
        if a.donnees or a.carte:
            _, plan = ecrit_donnees(a.export, a.sortie)
            if a.carte:
                carte(a.export, plan, a.carte)
