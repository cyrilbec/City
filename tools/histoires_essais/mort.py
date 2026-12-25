"""Scènes de mort des « Bêtes de Monsieur Arceneaux » : la chute du personnage vue de côté, les gerbes d'eau."""
import io
import json

P = "E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/betes_arceneaux/histoire.json"
brut = io.open(P, encoding="utf-8", newline="").read()
h = json.loads(brut)


def ecrit(h):
    s = json.dumps(h, ensure_ascii=False, indent=1)
    if "\r\n" in brut:
        s = s.replace("\n", "\r\n")
    return s + ("\r\n" if brut.endswith("\r\n") else "\n" if brut.endswith("\n") else "")


print("aller-retour identique :", ecrit(h) == brut)

DEBOUT = [49945, -39680, 14]
EAU = lambda t, a, force, duree, rayon: {"t": t, "eau": {"a": a, "force": force, "duree": duree, "rayon": rayon}}

for nom in ("mort_prevenu", "mort_livre"):
    pl = h["etapes"][nom]["plans"]
    assert len(pl) == 8, nom
    # la poussée : on se voit, debout au bord, puis basculer dans l'eau
    pl[2] = {"duree": 3.4, "de": [50225, -39585, 128], "vers": [50205, -39600, 108], "regarde": [49945, -39660, 95],
             "regarde_fin": [49975, -39600, 25], "champ": 46, "lumiere": 4, "actions": [
                 {"t": 0.0, "chute": {"de": DEBOUT, "vers": DEBOUT, "cap": 90, "bascule": 0, "duree": 9}},
                 {"t": 0.0, "qui": "arceneaux", "place": [49925, -39745, 14], "cap": 70, "flot": True},
                 {"t": 0.45, "qui": "arceneaux", "penche": 32},
                 {"t": 0.95, "chute": {"de": DEBOUT, "vers": [49955, -39605, -95], "cap": 90, "bascule": 100, "duree": 1.5}},
                 {"t": 1.95, "son": "/Game/Sons/bayou_plouf_1", "a": "barque2", "volume": 2.0, "portee": 5000}]}
    pl[3]["actions"] = [a for a in pl[3]["actions"] if not (a.get("qui") == "arceneaux" and "place" in a)]
    pl[3]["actions"].insert(1, {"t": 0.0, "qui": "arceneaux", "place": [49790, -39700, 14], "cap": 0, "flot": True})
    for i in (4, 6, 7):
        pl[i]["actions"] = [a for a in pl[i]["actions"] if "eau" not in a]
    pl[4]["actions"].append(EAU(1.25, [50190, -39515, 0], 0.5, 1.2, 45))
    pl[6]["actions"] += [EAU(0.1, [50080, -39520, 0], 1.8, 4.0, 110), EAU(1.5, [50135, -39470, 0], 1.3, 2.8, 80),
                         EAU(3.2, [50050, -39545, 0], 0.9, 2.4, 70)]
    pl[7]["actions"].append(EAU(0.6, [50080, -39520, 0], 0.15, 3.0, 35))

io.open(P, "w", encoding="utf-8", newline="").write(ecrit(h))
