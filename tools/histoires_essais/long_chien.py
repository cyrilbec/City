# Version longue du pilote : « Le chien qui attend », cinq actes. Part de pilote.py (acte I et début du II).
import sys, json, runpy, collections, os
H_ = r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h"
sys.path.insert(0, H_)
import voix_pilote
g = runpy.run_path(H_ + "/pilote.py")
h, etapes, dialogues, acteurs = g["h"], g["etapes"], g["dialogues"], g["acteurs"]
U, N, Dit, A = g["U"], g["N"], g["Dit"], g["A"]
CHIEN, ZEPH, BANC = g["CHIEN"], g["ZEPH"], g["BANC"]

def J(jeu, tts):
    voix_pilote.JEU.setdefault(jeu, tts)
    return jeu
def L(qui, texte, emotion, jeu, tts, geste="", **k):
    d = collections.OrderedDict(qui=qui, texte=texte, emotion=emotion, jeu=J(jeu, tts))
    if geste: d["geste"] = geste
    d.update(k); return d
def D(t, texte, duree, jeu, tts, qui="narrateur", **k):
    return Dit(t, texte, duree, qui=qui, jeu=J(jeu, tts), **k)
def E(n, **k): etapes[n] = k
def C(dx, dy, z=440):                       # la cabane du quai : mètres, est et nord de son centre
    return U(15 + dx, -384 + dy, z)
def Q(qui, n, temps, sinon):                # choix à temps limité sur un nœud
    n["temps"], n["sinon"] = temps, sinon; return n

# maillages durs livrés par l'agent des images ; sans eux, des substituts
def dur(nom):
    return "/Game/Histoires/Dur/" + nom if os.path.exists("E:/Cities/CityGame/unreal/VieuxCarre/Content/Histoires/Dur/%s.uasset" % nom) else None
ATTACHE, MAIN, ECRASEE = dur("SM_chien_attache"), dur("SM_chien_main"), dur("SM_chien_trompette")

voix_pilote.VOIX["mouton"] = ("A fifty year old debt collector from Louisiana, speaking French with a heavy slow Southern accent. Very low, calm, heavy male voice, "
                              "soft-spoken and terrifying, never raises it. Film villain acting.", 131)
voix_pilote.VOIX["clovis"] = ("A thirty-five year old heavy from Louisiana, speaking French with a thick Cajun accent. Rough, flat, low male voice.", 137)
perso = lambda corps, nom, voix: {"genre": "personne", "corps": corps, "sexe": "M", "nom": nom, "voix": voix}
acteurs["mouton"] = perso("Male_Adult_12", "Octave Mouton", "Encaisseur de Broussard : grave, très calme, ne hausse jamais le ton.")
acteurs["clovis"] = perso("Construction_Male_01", "Clovis", "Homme de main : rude, plat.")

# ------------------------------------------------------------------ décors
BOIS, SOMBRE = [0.07, 0.042, 0.022], [0.025, 0.018, 0.012]
def cube(taille, p, couleur, **k): return dict(forme="Cube", taille=taille, p=p, couleur=couleur, **k)
def cyl(taille, p, couleur, **k): return dict(forme="Cylinder", taille=taille, p=p, couleur=couleur, **k)
mur = lambda taille, p: cube(taille, p, BOIS, collision=True)
acteurs["cabane"] = {"genre": "decor", "pieces": [
    mur([1200, 14, 270], [0, -400, 135]), mur([1200, 14, 270], [0, 400, 135]), mur([14, 800, 270], [600, 0, 135]),
    mur([14, 310, 270], [-600, -245, 135]), mur([14, 310, 270], [-600, 245, 135]),
    cube([14, 190, 40], [-600, 0, 252], BOIS),
    *[cube([10, 18, 280], [x, y, 140], SOMBRE) for x in (-600, -300, 0, 300, 600) for y in (-409, 409)],
    cube([8, 120, 40], [-612, 250, 215], [0.015, 0.02, 0.016]),
    {"texte": "PÊCHE BROUSSARD", "corps_lettres": 24, "p": [-618, 250, 215], "rot": [0, 180, 0], "couleur": [0.5, 0.45, 0.3]},
    {"genre_piece": "lampe", "p": [-640, 0, 260], "candelas": 2, "rayon": 420, "vacille": 0.35}]}
acteurs["caisses_q"] = {"genre": "decor", "pieces": [
    cube([140, 90, 122], [-250, -120, 61], [0.12, 0.065, 0.025], collision=True),
    cube([160, 90, 132], [100, 130, 66], [0.1, 0.055, 0.02], collision=True),
    cube([100, 100, 105], [-60, 300, 52], [0.13, 0.07, 0.025], collision=True),
    cyl([60, 60, 92], [480, 120, 46], [0.03, 0.04, 0.035], collision=True),
    cyl([60, 60, 92], [-520, -320, 46], [0.09, 0.03, 0.02], collision=True)]}
acteurs["table_reg"] = {"genre": "decor", "pieces": [
    cube([70, 100, 5], [0, 0, 74], BOIS), *[cube([6, 6, 72], [x, y, 36], SOMBRE) for x in (-30, 30) for y in (-44, 44)],
    cube([28, 36, 4], [-4, -10, 79], [0.01, 0.06, 0.035]), cube([22, 1, 1], [-4, -10, 82], [0.45, 0.36, 0.12]),
    cyl([7, 7, 16], [16, 30, 85], [0.35, 0.2, 0.05]),
    {"genre_piece": "lampe", "p": [10, 30, 108], "candelas": 2.5, "rayon": 330, "vacille": 0.25}]}
acteurs["chaise"] = {"genre": "decor", "pieces": [
    cube([46, 46, 6], [-6, 0, 43], SOMBRE), cube([6, 46, 62], [-30, 0, 76], SOMBRE),
    *[cube([5, 5, 42], [x, y, 21], SOMBRE) for x in (-26, 14) for y in (-20, 20)]]}
acteurs["lampe_nue"] = {"genre": "decor", "pieces": [
    cube([1, 1, 90], [0, 0, 290], [0.01, 0.01, 0.01]), cyl([22, 22, 14], [0, 0, 240], [0.05, 0.05, 0.05]),
    {"genre_piece": "lampe", "p": [0, 0, 228], "candelas": 7, "rayon": 420, "cone": 48, "rot": [-90, 0, 0], "ombres": True, "vacille": 0.55, "couleur": [1.0, 0.72, 0.42]}]}
if ATTACHE:
    acteurs["attache"] = {"genre": "decor", "pieces": [{"mesh": ATTACHE, "p": [0, 0, 0]}]}
acteurs["sang"] = {"genre": "decor", "pieces": [
    cyl([120, 85, 0.7], [8, 6, 0.8], [0.045, 0.0008, 0.0008]), cyl([60, 48, 0.8], [52, 34, 0.9], [0.06, 0.001, 0.001]),
    *[cyl([d, d, 0.8], [x, y, 1.0], [0.05, 0.001, 0.001]) for x, y, d in [(78, -20, 14), (95, 8, 9), (-20, 55, 12), (40, -48, 8), (112, 30, 6), (135, 46, 5), (158, 58, 4)]]]}
acteurs["drap"] = {"genre": "decor", "pieces": [
    cyl([48, 46, 178], [0, 0, 17], [0.55, 0.53, 0.47], rot=[90, 0, 0]), dict(forme="Sphere", taille=[34, 34, 30], p=[86, 0, 20], couleur=[0.55, 0.53, 0.47]),
    cube([30, 36, 16], [-92, 0, 12], [0.55, 0.53, 0.47])]}
TROMPETTE = {"mesh": "/Game/Passants/Accessoires/SM_trompette", "pose": "a_plat", "rot": [0, 30, 0], "p": [0, 0, 4], "echelle": 1.1}
acteurs["trompette_sol"] = {"genre": "decor", "pieces": [TROMPETTE, cube([7, 3, 2], [18, -14, 2], [0.3, 0.2, 0.05])]}
if ECRASEE:
    acteurs["trompette_ecrasee"] = {"genre": "decor", "pieces": [{"mesh": ECRASEE, "p": [0, 0, 6]}]}
if MAIN:
    acteurs["main_brisee"] = {"genre": "decor", "pieces": [{"mesh": MAIN, "p": [0, 0, 0]}]}
acteurs["foulard"] = {"genre": "decor", "pieces": [
    cube([70, 24, 1.5], [0, 0, 1], [0.22, 0.004, 0.004], rot=[0, 18, 0]), cube([36, 20, 1.5], [42, 18, 1], [0.18, 0.003, 0.003], rot=[0, -32, 0])]}

# ------------------------------------------------------------------ actes
h["resume"] = ("Une chienne attend place Jackson un trompettiste disparu depuis trois soirs. La veille, on a repêché un usurier dans le fleuve. "
               "Vous allez le retrouver. Quelqu'un comptait dessus.")
h["duree"] = "25 à 30 minutes"
h["genres"] = ["roman noir", "poursuite", "filature", "infiltration", "dilemmes"]
h["actes"] = [{"n": 1, "debut": "zeph", "titre": "Trois soirs"},
              {"n": 2, "debut": "rendezvous", "titre": "L'enveloppe"},
              {"n": 3, "debut": "quai", "titre": "La cabane du quai"},
              {"n": 4, "debut": "aube", "titre": "Le vieil ami"},
              {"n": 5, "debut": "berge", "titre": "Ce qu'on donne"}]
h["noms"].update({"mouton": "Mouton", "clovis": "Clovis"})

# ------------------------------------------------------------------ acte I : que faire de Dédé
n = dialogues["gaston"]["noeuds"]
n["raconte"]["vers"] = "sort"
n["sort"] = Q("gaston", N([L("gaston", "Voilà, vous savez tout. Et maintenant... maintenant qu'est-ce que vous allez faire de moi ?", "trouble", "la peur revient",
                             "Frightened again, small voice, deep chest.")],
    choix=[("Cinq dollars. Et tu n'as parlé à personne.", "paie"), ("Un mot à quiconque, et je te donne aux amis de Broussard.", "menace"),
           ("Disparais. Et ne compte plus sur personne.", "chasse")]), 9, "court")
n["paie"] = N([L("gaston", "Cinq dollars... Mais là, pour cinq dollars je me tais. Jusqu'à ce qu'on m'en donne dix.", "mefiant", "soulagé, déjà calculateur", "Relieved, then slyly calculating.")],
              retenir=["chien_qui_attend.dede_paye"])
n["menace"] = N([L("gaston", "Vous... vous feriez ça ? Vous savez ce qu'ils me feraient ! ... D'accord. D'accord, j'ai rien dit.", "trouble", "terrorisé", "Terrified, pleading, breaking.")],
                retenir=["chien_qui_attend.dede_menace"])
n["chasse"] = N([L("gaston", "Et je vais dormir où ? Il m'a vu avec vous, tout le quartier m'a vu courir !", "emu", "abandonné", "Abandoned, voice cracking.")],
                retenir=["chien_qui_attend.dede_chasse"])
n["court"] = N([L("gaston", "Vous dites rien ? Alors moi je me sauve. Y en a qui paient, pour savoir où il sera ce soir.", "presse", "il file, vexé et avide", "Hurried, resentful, greedy.")],
               retenir=["chien_qui_attend.dede_fui"])

# ------------------------------------------------------------------ acte II : Anatole, et la réponse qui ne vient pas
n = dialogues["anatole"]["noeuds"]
for k in ("env", "sans", "savoir"):
    n[k]["temps"], n[k]["sinon"] = 12, "muet"
n["muet"] = N([L("anatole", "Vous ne dites rien. C'est une réponse aussi. Celle des gens qui attendent de voir qui paiera le mieux.", "triste", "désabusé", "Bitter, resigned, very quiet.", "detourne_le_regard")],
              retenir=["chien_qui_attend.muet"])
etapes["anatole"]["suite"] = "quai"

# ------------------------------------------------------------------ acte III : Mouton, puis la cabane
BERGE = {"anatole": {"a": BANC, "cap": 90, "anim": "assis"}, "pistache": {"a": [-330, 38230, 440], "cap": 90, "anim": "assis"}}
E("quai", type="cinema", nom="quai", moment="soir", joueur=[-200, 38000, 440], cap=110,
  presents=dict(BERGE, mouton={"a": [500, 37750, 440], "cap": 165, "anim": "idle_neutral_02"}, clovis={"a": [620, 37870, 440], "cap": 165, "anim": "idle_waiting_01"}),
  plans=[
   {"duree": 8, "de": ["mouton", 420, -260, 190], "vers": ["mouton", 300, -170, 175], "regarde": ["mouton", 0, 0, 135], "champ": 34, "lumiere": 3,
    "actions": [A(0.4, "mouton", va=[[80, 37960, 440]], vitesse=80), A(0.8, "clovis", va=[[190, 37880, 440]], vitesse=80),
                D(1.0, "Deux hommes descendaient de la digue. Le premier avait tout son temps.", 6.0, "menace sourde", "Ominous, low and slow.")]},
   {"duree": 7, "de": ["mouton", 130, 70, 168], "vers": ["mouton", 100, 52, 166], "regarde": ["mouton", 0, 0, 160], "champ": 28, "flou": 2.2, "fondu": True, "lumiere": 4,
    "actions": [A(0.0, "mouton", tourne="joueur"), A(0.0, "mouton", regarde="joueur"),
                D(0.8, "Bonsoir. Le vieux Zéphyrin m'avait dit que vous étiez {douée|doué} pour trouver les gens. Il n'a pas menti.", 5.8, "politesse glaciale", "Icy politeness, soft and slow.", qui="mouton")]},
  ], suite="mouton")

E("mouton", type="parler", objectif="Répondez à Mouton", qui="mouton", dialogue="mouton", auto=True, lumiere=3,
  presents=dict(BERGE, mouton={"a": [80, 37960, 440], "cap": 150, "anim": "idle_neutral_02", "regarde": "joueur"}, clovis={"a": [190, 37880, 440], "cap": 150, "anim": "idle_waiting_01"}),
  suite="nuit")
dialogues["mouton"] = {"debut": "a", "noeuds": {
  "a": N([L("mouton", "Ce monsieur sur le banc, je le laisse finir sa soirée. Ce que je cherche, c'est six cents dollars qui étaient dans la poche de Broussard.", "neutre", "comptable de la mort", "Calm accounting of something horrible, very low.")], vers="b"),
  "b": Q("mouton", N([L("mouton", "Dites-moi chez qui frapper, et cette nuit je ne frappe pas chez vous.", "mefiant", "doux, implacable", "Gentle and merciless.", "croise_les_bras")],
          choix=[("Rue de Chartres, chez la jeune femme.", "fille"), ("Demandez à Zéphyrin, puisqu'il sait tout.", "vieux"), ("Le petit coursier. C'est lui qui portait ses affaires.", "dede")]), 10, "rien"),
  "fille": N([L("mouton", "La fille. Voyez comme c'est facile, quand on y met du sien. Je passerai demain, avec des fleurs.", "amuse", "douceur répugnante", "Repulsive sweetness.", "sourit")], retenir=["chien_qui_attend.m_fille"]),
  "vieux": N([L("mouton", "Le vieux m'a déjà vendu ce qu'il avait. Mais on peut toujours presser un peu plus.", "neutre", "sans surprise", "Unsurprised, flat.")], retenir=["chien_qui_attend.m_vieux"]),
  "dede": N([L("mouton", "Dédé. Ça tombe bien, il est déjà chez moi. Il est venu me vendre votre ami, et il a trouvé la porte fermée derrière lui.", "amuse", "satisfaction lente", "Slow satisfaction.")], retenir=["chien_qui_attend.m_dede"]),
  "rien": N([L("mouton", "Rien ? C'est noble. Alors je choisirai seul, et je choisis mal quand je suis fatigué.", "agace", "la voix se refroidit", "The voice turns cold, quiet.")], retenir=["chien_qui_attend.m_rien"])}}

CHAISE_C, TABLE_C = C(4.2, -2.4), C(4.4, 2.6)
cabane = {"cabane": {"a": C(0, 0), "cap": 0}, "caisses_q": {"a": C(0, 0), "cap": 0}, "table_reg": {"a": TABLE_C, "cap": 0},
          "chaise": {"a": CHAISE_C, "cap": 180}, "lampe_nue": {"a": C(3.6, -2.2), "cap": 0},
          "gaston": {"a": CHAISE_C, "cap": 180, "anim": "sit_chair_idle_neutral_01", "penche": 17}}
# images dures : le maillage remplace Dédé et sa chaise
CACHE = []
if ATTACHE:
    cabane["attache"] = {"a": CHAISE_C, "cap": 180, "images": "dures"}
    CACHE = [A(0.0, "gaston", montre=False, images="dures"), A(0.0, "chaise", montre=False, images="dures")]
else:
    cabane["sang"] = {"a": CHAISE_C, "cap": 180, "images": "dures"}

E("nuit", type="cinema", nom="nuit", moment="nuit", joueur=C(-11, 0), cap=0, entree=CACHE,
  presents=dict(cabane, mouton={"a": C(2.9, -2.6), "cap": 0, "anim": "idle_neutral_02"}, clovis={"a": C(2.0, 2.8), "cap": 180, "anim": "idle_waiting_01"}),
  plans=[
   {"duree": 8, "de": C(-19, 6, 820), "vers": C(-13, 3, 600), "regarde": C(0, 0, 560), "regarde_fin": C(-2, 0, 500), "champ": 52, "champ_fin": 42,
    "actions": [D(1.2, "Dédé n'est pas rentré. On a vu de la lumière dans la cabane de pêche de Broussard, qui ne pêchait pas.", 6.2, "voix basse, inquiète", "Low worried narration.")]},
   {"duree": 7, "de": ["chaise", 250, 120, 190], "vers": ["chaise", 170, 70, 140], "regarde": ["chaise", 0, 0, 90], "champ": 38, "flou": 1.6, "fondu": True,
    "actions": [D(0.8, "Je vous jure... je vous jure que j'ai tout dit... arrêtez...", 5.0, "sanglots, à bout", "Sobbing, broken, exhausted, barely able to speak.", qui="gaston")],
    "sobre": {"de": ["chaise", -250, 110, 200], "vers": ["chaise", -200, 80, 180]}},
   {"duree": 6, "de": ["mouton", -150, 130, 175], "vers": ["mouton", -120, 100, 172], "regarde": ["mouton", 0, 0, 150], "champ": 34, "fondu": True, "lumiere": 3,
    "actions": [D(0.5, "Chut. On a toute la nuit. Et après, il y a le vieux, la demoiselle, et le musicien.", 5.2, "berceuse atroce", "Like a lullaby, horribly gentle.", qui="mouton")]},
  ], suite="cabane")

E("cabane", type="infiltrer", base="nuit", objectif="Entrez sans être vu et atteignez le registre", but=C(3.9, 2.3), rayon=125, entree=CACHE,
  presents=dict(cabane, mouton={"a": C(2.9, -2.6), "cap": 0, "anim": "idle_neutral_02"}, clovis={"a": C(2.0, 2.8), "cap": 180}),
  consigne="C ou Ctrl (manette : B) : s'accroupir. Les planches craquent quand on court.",
  gardes=[
   {"qui": "clovis", "ronde": [C(2.0, 2.8), C(-3.5, 2.8)], "vitesse": 62, "champ": 85, "portee": 650, "ouie": 0.6,
    "pauses": [{"i": 0, "duree": 5, "cap": -90, "anim": "idle_look_around_02"},
               {"i": 1, "duree": 4, "cap": 180, "anim": "idle_waiting_01", "dit": "Ça sent le fleuve, ici. Ça sent autre chose aussi.", "jeu_tts": "Disgusted mutter."}],
    "doute": "Qui va là ?", "doute_jeu_tts": "Sharp grunt.", "pris": "Patron ! On a de la visite !", "pris_jeu_tts": "Loud rough shout."},
   {"qui": "mouton", "ronde": [C(2.9, -2.6)], "vitesse": 0, "champ": 75, "portee": 400, "ouie": 0.4,
    "doute": "Clovis ?", "doute_jeu_tts": "Calm, questioning.", "pris": "Asseyez-vous donc. Il reste de la place.", "pris_jeu_tts": "Calm menace."}],
  cachettes=[{"a": C(-2.5, 0.25), "rayon": 90}, {"a": C(1.0, -0.35), "rayon": 90}],
  essai=[{"a": C(-7.5, 0), "debout": True}, {"a": C(-4.6, 0)}, {"a": C(-2.5, 0.25), "guette": True}, {"a": C(0.0, 0.3), "guette": True}, {"a": C(2.2, 1.2), "guette": True}, {"a": C(3.8, 2.2), "guette": True}],
  echec="cabane", reprise=C(-8.5, 0) + [0], echec_texte="Une main sur votre nuque. Recommencez.",
  suite="registre")

E("registre", type="examiner", base="cabane", objectif="Ouvrez le registre de Broussard", entree=CACHE,
  presents={"mouton": {"a": C(9, -9), "cap": 0}, "clovis": {"a": C(10, -9), "cap": 0}},
  objets=[{"a": "table_reg", "invite": "F  Lire le registre", "distance": 210, "image": "registre.png", "titre": "Les comptes de Nestor Broussard",
           "texte": "Des noms, des sommes, des croix. « Marie-Louise R., 640 $, ou autrement ». Et à la dernière page : « Z. Batiste, reçu 30 $. Lundi. Dit l'heure et le chemin du trompettiste. »",
           "retenir": "chien_qui_attend.registre"}],
  suite="trahison")

E("trahison", type="cinema", nom="trahison", base="registre", cacher_joueur=True, presents={}, entree=CACHE,
  plans=[
   {"duree": 8, "de": ["table_reg", -160, 90, 160], "vers": ["table_reg", -100, 55, 135], "regarde": ["table_reg", 0, 0, 80], "champ": 36, "flou": 2.0, "lumiere": 2,
    "actions": [D(1.0, "Trente dollars. Zéphyrin, qui offre du boudin aux chiens, a vendu son ami lundi soir pour trente dollars.", 6.2, "écœurement", "Sickened, slow, disbelieving.")]},
  ], suite="dede")

E("dede", type="parler", objectif="Dédé vous a {vue|vu}", qui="gaston", dialogue="dede", auto=True, lumiere=2, base="registre", presents={}, entree=CACHE, suite="sortie")
dialogues["dede"] = {"debut": "a", "noeuds": {
  "a": Q("gaston", N([L("gaston", "C'est vous... Détachez-moi. Pitié. Il va revenir, il a dit les doigts, un par un.", "trouble", "voix détruite, chuchotée", "Whispering, ruined voice, in pain and terror.")],
          choix=[("Je te détache. Tu sors devant, et tu fais du bruit.", "appat"), ("Je reviendrai avec la police.", "ment"), ("Tais-toi, ou ils nous entendent.", "baillon")]), 9, "crie"),
  "appat": N([L("gaston", "Devant ? Mais ils vont... Oui. Oui, tout, mais pas la chaise.", "trouble", "il comprend et accepte", "Understanding he is the bait, accepting, broken.")], retenir=["chien_qui_attend.appat"]),
  "ment": N([L("gaston", "La police ? Vous mentez mal. Ne me laissez pas. Ne me laissez pas !", "emu", "désespoir", "Desperate, rising panic, low register.")], retenir=["chien_qui_attend.laisse"]),
  "baillon": N([L("gaston", "Mm ! Mmm !", "trouble", "étouffé", "Muffled, gagged sounds of panic.")], retenir=["chien_qui_attend.baillon", "chien_qui_attend.laisse"]),
  "crie": N([L("gaston", "Vous restez là à me regarder ? Alors tant pis. Patron ! Patron, y a du monde !", "agace", "hurlement de vengeance", "Screaming out of spite and terror.")], retenir=["chien_qui_attend.crie", "chien_qui_attend.laisse"])}}

E("sortie", type="fuir", base="registre", objectif="Sortez d'ici !", qui="mouton", vers=U(-2, -381, 440), rayon=380, vitesse=285, avance=2.6,
  chemin=[C(2.0, 1.2), C(0, 0.3), C(-4.6, 0), C(-7.5, 0), U(3, -385.5, 440), U(-2, -381, 440)],
  presents={"mouton": {"a": C(2.9, -2.6), "cap": 90}, "clovis": {"a": C(-3.5, 2.8), "cap": 0}},
  entree=CACHE + [D(0.3, "La porte ! La porte, Clovis !", 2.5, "cri rauque", "Hoarse shout, urgent.", qui="mouton")],
  echec="sortie", reprise=C(3.8, 2.2) + [180], echec_texte="Il vous a {rattrapée|rattrapé} avant la porte. Recommencez.",
  suite="aube")

# ------------------------------------------------------------------ acte IV : le vieil ami, puis la fille
PLACE = {"zephyrin": {"a": ZEPH, "cap": -55, "anim": "idle_neutral_02"}, "pistache": {"a": CHIEN, "cap": -75, "anim": "assis"}}
E("aube", type="cinema", nom="aube", moment="aube", joueur=U(9, -219.4), cap=180, presents=PLACE,
  plans=[
   {"duree": 8, "de": U(20, -205, 900), "vers": U(6, -215, 340), "regarde": ["zephyrin", 0, 0, 200], "champ": 48,
    "actions": [D(1.0, "Au petit matin, Zéphyrin était à sa place, devant la grille. Il avait mal dormi, lui aussi.", 6.4, "amer", "Bitter, weary narration.")]},
   {"duree": 7, "de": ["zephyrin", 190, -60, 168], "vers": ["zephyrin", 140, -42, 162], "regarde": ["zephyrin", 0, 0, 148], "champ": 30, "flou": 2.2, "fondu": True,
    "actions": [A(0.5, "zephyrin", regarde="joueur"), D(1.2, "Hé, {nom}. Tu as une mine à faire peur. Tu as trouvé quelque chose ?", 4.8, "bonhomie qui sonne faux", "Friendly tone that rings false, nervous.", qui="zephyrin")]},
  ], suite="zeph2")

E("zeph2", type="parler", base="aube", objectif="Parlez à Zéphyrin", qui="zephyrin", dialogue="zeph2", suite="porte")
dialogues["zeph2"] = {"debut": "a", "noeuds": {
  "a": N([L("zephyrin", "Ne me regarde pas comme ça. ... Tu l'as lu. Il écrivait tout, ce cochon.", "trouble", "le masque tombe", "The mask falls, ashamed, low.", "detourne_le_regard"),
          L("zephyrin", "Je lui devais depuis le carême. Trente dollars effacés pour dire par où Anatole rentre. Je croyais qu'il lui ferait peur.", "emu", "aveu qui se cherche des excuses", "Confessing while making excuses, voice trembling."),
          L("zephyrin", "Et après, Mouton voulait le trompettiste. Moi, je ne sais plus courir. Alors je t'ai {envoyée|envoyé}.", "triste", "la pire phrase, dite doucement", "The worst sentence, said softly, ashamed.")], vers="b"),
  "b": N([L("zephyrin", "Écoute-moi ça, encore. Quand je suis descendu sur la digue, Broussard respirait. Quelqu'un était à genoux près de lui. Un foulard rouge.", "mefiant", "il lâche sa dernière carte", "Playing his last card, lowered voice, sly despite the shame.")], vers="c"),
  "c": Q("zephyrin", N([L("zephyrin", "Alors ? Qu'est-ce que tu fais d'un vieux comme moi ?", "triste", "attend son sort", "Waiting for his sentence, very tired.")],
          choix=[("Tu vas jurer à Mouton qu'Anatole l'a tué seul.", "jure"), ("Tu vas lui dire que c'est toi. Tu lui dois bien ça.", "toi"), ("Ta montre et ta recette. Et je me tais.", "montre")]), 10, "seul"),
  "jure": N([L("zephyrin", "Jurer contre Anatole... J'ai déjà fait pire pour moins cher. D'accord.", "triste", "résignation lâche", "Cowardly resignation.", "hoche_la_tete")], retenir=["chien_qui_attend.z_jure"]),
  "toi": N([L("zephyrin", "Il me tuera. Tu le sais. ... Oui. Bien sûr que tu le sais.", "emu", "il comprend qu'on l'envoie mourir", "Realising he is being sent to die, quiet horror.")], retenir=["chien_qui_attend.z_toi"]),
  "montre": N([L("zephyrin", "Toi aussi, tu as un tarif. Tiens. Elle retarde de sept minutes, comme moi.", "amuse", "rire sans joie", "Joyless little laugh.", "rit")], retenir=["chien_qui_attend.z_montre"]),
  "seul": N([L("zephyrin", "Tu ne veux pas te salir. Alors je vais aller voir Mouton, et je lui dirai ce qui me sauve, moi.", "mefiant", "la ruse revient", "Cunning comes back, cold.")], retenir=["chien_qui_attend.z_seul"])}}

etapes["porte"].update(objectif="Allez voir Marie-Louise, rue de Chartres", base="aube", moment="aube",
    essai_chemin=[U(24, -219), U(52, -218.8), U(66, -219.2), U(77, -218)],
    presents={"marie_louise": {"a": U(81.6, -214), "cap": 90, "anim": "idle_neutral_02"}})
etapes["fille"].update(base="porte", suite="berge")
a = dialogues["fille"]["noeuds"]["a"]
a["lignes"] = [L("marie_louise", "Six cents dollars sous ma porte, sans un mot. Qu'est-ce que vous me voulez ?", "mefiant", "méfiante, directe", "Wary and direct, firm, fast.", "croise_les_bras"),
               L("marie_louise", "Un homme poli est passé cette nuit avec des fleurs. C'est vous qui lui avez donné mon adresse ?", "trouble", "elle vous soupçonne", "Suspecting you, sharp and shaken.", si=["chien_qui_attend.m_fille"])]
a["choix"] = [{"texte": "Zéphyrin a vu un foulard rouge, lundi soir.", "vers": "pere"}, {"texte": "Votre père croit qu'il a tué Broussard.", "vers": "pere"}]
nf = dialogues["fille"]["noeuds"]
del nf["tout"]
nf["pere"] = N([
    L("marie_louise", "... Fermez la porte.", "trouble", "tout s'arrête", "Everything stops. Flat, very low."),
    L("marie_louise", "Il respirait. Papa est parti en courant et il respirait encore. Il a ouvert les yeux et il a dit mon prénom.", "emu", "récit à voix blanche", "White, toneless recollection, horror underneath."),
    L("marie_louise", "Je lui ai tenu la tête sous l'eau avec les deux mains. C'est long. On ne vous dit pas que c'est si long.", "triste", "aveu insoutenable, sans pleurer", "Unbearable confession, no tears, hollow and precise.")], vers="que")
nf["que"] = Q("marie_louise", N([L("marie_louise", "Papa croit que c'est lui. Il vend sa vie pour payer ça. Qu'est-ce que vous allez lui dire ?", "emu", "elle vous met le poids dans les mains", "Handing you the weight, pleading and hard.")],
          choix=[("La vérité. Qu'il sache pour qui il paie.", "dire"), ("Rien. Qu'il continue à croire que c'est lui.", "taire"), ("Rien, contre la moitié des six cents dollars.", "vendre")]), 10, "partir")
nf["dire"] = N([L("marie_louise", "Il ne s'en relèvera pas. Vous le savez, et vous le ferez quand même.", "triste", "amère", "Bitter, quiet.")], retenir=["chien_qui_attend.verite"])
nf["taire"] = N([L("marie_louise", "Alors on le laisse porter ça pour moi. ... Merci. Et ne revenez jamais me le rappeler.", "emu", "soulagement honteux", "Shameful relief, voice breaking.")], retenir=["chien_qui_attend.mensonge"])
nf["vendre"] = N([L("marie_louise", "Trois cents. Tenez. Vous comptez bien, pour quelqu'un qui cherche des chiens.", "agace", "mépris", "Contempt, cold and clipped.")], retenir=["chien_qui_attend.vendu"])
nf["partir"] = N([L("marie_louise", "Vous ne savez pas. Personne ne sait. Partez.", "triste", "elle ferme", "Closing the door, dead voice.")], retenir=["chien_qui_attend.fille_seule"])

# ------------------------------------------------------------------ acte V : la berge
for k in ("fin_a", "fini_a", "secret", "fini_b"):
    del etapes[k]
BANC_X = [-330, 38230, 440]
ML = [-640, 38120, 440]
fin_presents = {"anatole": {"a": BANC, "cap": 90, "anim": "assis"}, "pistache": {"a": BANC_X, "cap": 90, "anim": "assis"},
                "marie_louise": {"a": ML, "cap": 40, "anim": "idle_neutral_01"}, "zephyrin": {"a": [-80, 38150, 440], "cap": 140, "anim": "idle_neutral_02"},
                "trompette_main": {"main": "anatole", "os": "Bip01-Spine2", "cache": True}}
E("berge", type="cinema", nom="berge", moment="soir", joueur=[-420, 37900, 440], cap=90,
  presents=dict(fin_presents, mouton={"a": [260, 37700, 440], "cap": 150, "anim": "idle_neutral_02"}, clovis={"a": [380, 37780, 440], "cap": 150, "anim": "idle_waiting_01"}),
  plans=[
   {"duree": 9, "de": [-1150, 37500, 640], "vers": [-900, 37650, 560], "regarde": [-300, 38200, 520], "champ": 44,
    "actions": [D(1.5, "Au dernier soir, ils sont tous venus au bord de l'eau. Chacun croyait qu'un autre paierait.", 6.5, "solennel, sombre", "Solemn and dark, slow.")]},
   {"duree": 8, "de": ["mouton", 330, -190, 180], "vers": ["mouton", 250, -130, 172], "regarde": ["mouton", 0, 0, 140], "champ": 34, "fondu": True, "lumiere": 3,
    "actions": [A(0.3, "mouton", va=[[-160, 37990, 440]], vitesse=80), A(0.8, "clovis", va=[[-40, 37920, 440]], vitesse=80),
                A(1.0, "anatole", regarde="mouton"), A(1.0, "marie_louise", regarde="mouton"), A(1.0, "zephyrin", regarde="mouton")]},
  ], suite="choix")

E("choix", type="parler", base="berge", objectif="Nommez quelqu'un. Ou ne dites rien.", qui="mouton", dialogue="final", auto=True, lumiere=3,
  presents={"mouton": {"a": [-160, 37990, 440], "cap": 130, "anim": "idle_neutral_02", "regarde": "joueur"}, "clovis": {"a": [-40, 37920, 440], "cap": 130}},
  suite=[{"si": ["chien_qui_attend.f_pere"], "vers": "fin_pere"}, {"si": ["chien_qui_attend.f_fille"], "vers": "fin_fille"},
         {"si": ["chien_qui_attend.f_vieux"], "vers": "fin_vieux"}, {"vers": "fin_silence"}])
dialogues["final"] = {"debut": "a", "noeuds": {
  "a": N([L("mouton", "Broussard est mort, et quelqu'un doit payer. Sans ça, demain, tout le Vieux Carré croit qu'on peut ne pas rendre.", "neutre", "leçon d'arithmétique", "Patient lecture, very low and calm."),
          L("mouton", "Votre petit Dédé a fait beaucoup de bruit, cette nuit. Il n'en fera plus autant.", "amuse", "cruauté tranquille", "Quiet cruelty.", si=["chien_qui_attend.appat"]),
          L("mouton", "Le vieux jure que c'est le musicien. Il jure très bien. On dirait qu'on le lui a appris.", "mefiant", "soupçonneux", "Suspicious, probing.", si=["chien_qui_attend.z_jure"]),
          L("mouton", "Le vieux est venu s'accuser ce matin. C'était joli. Je l'ai gardé sous la main.", "amuse", "mépris amusé", "Amused contempt.", si=["chien_qui_attend.z_toi"])], vers="b"),
  "b": Q("mouton", N([L("mouton", "Un nom. Un seul. Je ne le demanderai pas deux fois.", "neutre", "sans appel", "Final, quiet, no appeal.", "croise_les_bras")],
          choix=[("Anatole. C'est lui, sur la digue.", "pere"), ("Sa fille. Elle lui a tenu la tête sous l'eau.", "fille"), ("Zéphyrin. C'est lui qui a tout arrangé.", "vieux")]), 14, "tait"),
  "pere": N([L("anatole", "... Oui. C'est moi. Laissez-la tranquille, c'est moi.", "emu", "il prend tout sur lui", "Taking it all on himself, gentle, broken.", "hoche_la_tete")], retenir=["chien_qui_attend.f_pere"]),
  "fille": N([L("anatole", "Qu'est-ce que vous dites ? ... Regarde-moi. Regarde-moi, ma fille.", "trouble", "son monde s'effondre", "His world collapses, hoarse, disbelieving.")], retenir=["chien_qui_attend.f_fille"]),
  "vieux": N([L("zephyrin", "Moi ? {Ma petite|Mon petit}, non. Pas moi. Dis-lui que tu te trompes !", "trouble", "panique d'un vieil homme", "An old man's panic, begging.")], retenir=["chien_qui_attend.f_vieux"]),
  "tait": N([L("mouton", "Personne ? Alors c'est tout le monde.", "neutre", "conclut", "Concluding, cold.")], retenir=["chien_qui_attend.f_tait"])}}

# fins : chacune a sa version retenue
def fin(nom, plans, titre, texte, issue, presents):
    E(nom, type="cinema", nom=nom, cacher_joueur=True, moment="soir", presents=presents, plans=plans, suite="fini_" + issue)
    E("fini_" + issue, type="fin", titre=titre, texte=texte, fin=issue)

loin = {"mouton": {"a": [900, 36800, 440], "cap": 0}, "clovis": {"a": [960, 36800, 440], "cap": 0}}
def apres(**k):
    d = dict(fin_presents, **loin); d.update(k); return d
def epilogue(t):
    return [D(t, "Dédé, lui, ne tient plus une cuillère.", 3.2, "constat", "Flat statement.", si=["chien_qui_attend.appat"]),
            D(t, "On a retrouvé Dédé le lendemain, encore attaché.", 3.4, "constat", "Flat statement.", si=["chien_qui_attend.laisse"])]
# trompette et main au sol
SOL = [-470, 38150, 440]
cible = "trompette_ecrasee" if ECRASEE else "trompette_sol"
restes = {"trompette_sol": {"a": SOL, "cap": 0}}
if ECRASEE:
    restes = {"trompette_sol": {"a": SOL, "cap": 0, "images": "sobres"}, "trompette_ecrasee": {"a": SOL, "cap": 30, "images": "dures"}}
if MAIN:
    restes["main_brisee"] = {"a": [-425, 38120, 440], "cap": 200, "images": "dures"}
else:
    restes["sang"] = {"a": [-430, 38110, 440], "cap": 60, "images": "dures"}

fin("fin_pere", [
   {"duree": 9, "de": [-760, 37780, 560], "vers": [-640, 37900, 520], "regarde": [-444, 38196, 490], "champ": 40,
    "actions": [A(0.2, "anatole", anim="idle_neutral_01"), A(1.0, "anatole", va=[[-200, 38000, 440], [300, 37700, 440]], vitesse=70),
                D(1.5, "Il s'est levé tout seul. Il a laissé la chienne.", 4.0, "douleur contenue", "Restrained grief.")]},
   {"duree": 7, "de": [-500, 37900, 560], "regarde": [-444, 38196, 480], "champ": 40, "noir": True,
    "actions": [A(0.2, "narrateur", son="/Game/Sons/porte_bois_0"), D(1.2, "Pas les mains. Pas les mains, je vous en prie...", 4.5, "cri étouffé", "A muffled, pleading scream, heard through a wall.", qui="anatole")]},
   {"duree": 10, "de": ["trompette_sol", -120, 80, 85], "vers": ["trompette_sol", -60, 40, 55], "regarde": ["trompette_sol", 10, -5, 2], "champ": 36, "flou": 2.0, "fondu": True, "lumiere": 3,
    "actions": [D(1.0, "Il vit toujours. Il ne jouera plus. Sa fille ne lui a jamais dit que ce n'était pas lui.", 5.4, "glacé, lent", "Cold and slow."), *epilogue(6.8)]},
 ], "Les mains", "Anatole a payé pour un mort qu'il n'avait pas tué. La trompette est restée sur la berge. Vous l'avez nommé.", "pere",
 apres(anatole={"a": BANC, "cap": 90, "anim": "assis"}, **restes))

fin("fin_fille", [
   {"duree": 9, "de": ["marie_louise", 200, -120, 170], "vers": ["marie_louise", 150, -90, 165], "regarde": ["marie_louise", 0, 0, 148], "champ": 30, "flou": 2.0, "lumiere": 4,
    "actions": [A(0.5, "marie_louise", regarde="anatole"), D(1.0, "Ne pleure pas, papa. C'est la première chose que je paie moi-même.", 4.6, "calme terrible", "Terribly calm, gentle goodbye.", qui="marie_louise"),
                A(5.8, "marie_louise", va=[[-200, 37950, 440], [500, 37650, 440]], vitesse=80)]},
   {"duree": 11, "de": [-700, 38650, 560], "vers": [-520, 38700, 520], "regarde": ["foulard", 0, 0, 0], "champ": 34, "fondu": True, "lumiere": 3,
    "actions": [D(1.2, "On a retrouvé le foulard le premier. Le fleuve rend presque tout. Il prend son temps.", 6.4, "glacé, lent", "Cold and slow."), *epilogue(7.8)]},
   {"duree": 8, "de": ["anatole", 260, 200, 150], "vers": ["anatole", 330, 260, 170], "regarde": ["anatole", 0, 0, 100], "champ": 38, "fondu": True, "lumiere": 3,
    "actions": [D(1.0, "Anatole attend sur le banc. La chienne attend avec lui. Ni l'un ni l'autre ne sait s'arrêter.", 6.0, "douleur contenue", "Restrained grief.")]},
 ], "Le foulard rouge", "Vous avez dit la vérité, au pire homme qui pouvait l'entendre.", "fille",
 apres(marie_louise={"a": ML, "cap": 40, "anim": "idle_neutral_01"}, foulard={"a": [-430, 38420, 440], "cap": 30}))

fin("fin_vieux", [
   {"duree": 9, "de": ["zephyrin", 220, -100, 170], "vers": ["zephyrin", 170, -75, 164], "regarde": ["zephyrin", 0, 0, 145], "champ": 32, "flou": 2.0, "lumiere": 4,
    "actions": [A(0.3, "zephyrin", regarde="joueur"), D(0.8, "Trente dollars... je te les rends. Je te les rends ! {Ma petite|Mon petit} !", 4.6, "supplication", "An old man begging for his life.", qui="zephyrin"),
                A(5.6, "zephyrin", va=[[200, 37900, 440], [600, 37650, 440]], vitesse=55)]},
   {"duree": 7, "de": ["drap", -260, 180, 170], "vers": ["drap", -180, 120, 130], "regarde": ["drap", 0, 0, 10], "champ": 36, "fondu": True, "lumiere": 3,
    "actions": [D(1.0, "Au matin, il y avait un drap devant sa place. Personne n'a demandé ce qu'il jouait.", 5.6, "glacé, lent", "Cold and slow.")]},
   {"duree": 9, "de": ["anatole", 300, -200, 160], "vers": ["anatole", 230, -150, 150], "regarde": ["anatole", 0, 0, 105], "champ": 36, "fondu": True, "lumiere": 4,
    "actions": [A(0.0, "trompette_main", montre=True), A(0.0, "anatole", anim="joue_trompette"), A(0.6, "anatole", son="/Game/Sons/fanfare_trompette_0", a="anatole", volume=0.7, portee=4000),
                D(1.6, "Anatole a joué pour lui. Il ne sait pas encore qui l'avait vendu.", 4.4, "amer", "Bitter."), *epilogue(6.2)]},
 ], "Trente dollars", "Vous avez choisi celui qui le méritait le plus. Il avait soixante-dix ans et il a mis longtemps.", "vieux",
 apres(drap={"a": [-900, 37900, 440], "cap": 25}, sang={"a": [-830, 37890, 440], "cap": 0, "images": "dures"}))

fin("fin_silence", [
   {"duree": 9, "de": [-900, 37560, 600], "vers": [-700, 37760, 540], "regarde": [-360, 38150, 500], "champ": 42,
    "actions": [A(0.3, "clovis", va=[[-420, 38130, 440]], vitesse=120), A(0.6, "mouton", va=[[-620, 38080, 440]], vitesse=90),
                D(1.5, "Vous n'avez rien dit. Il a pris cela pour une permission.", 4.2, "glacé, lent", "Cold and slow.")]},
   {"duree": 8, "de": [-500, 38000, 600], "regarde": [-444, 38196, 480], "champ": 40, "noir": True,
    "actions": [A(0.3, "narrateur", son="/Game/Sons/porte_bois_0"), D(1.0, "Papa ! Papa, non !", 3.0, "hurlement", "A daughter screaming.", qui="marie_louise"),
                D(4.6, "Tenez-le bien, Clovis. La droite d'abord.", 3.2, "tranquille", "Perfectly calm, conversational.", qui="mouton")]},
   {"duree": 11, "de": ["trompette_sol", -150, 100, 105], "vers": ["trompette_sol", -70, 45, 65], "regarde": ["trompette_sol", 10, -5, 2], "champ": 38, "flou": 2.0, "fondu": True, "lumiere": 3,
    "actions": [D(1.0, "Le père a perdu ses mains. La fille a disparu avant l'aube. Le vieux joue toujours devant la grille.", 7.0, "constat funèbre", "Funereal, flat."), *epilogue(8.4)]},
 ], "La permission", "Vous n'avez nommé personne. Ils ont tous payé.", "silence",
 apres(mouton={"a": [-60, 37950, 440], "cap": 130}, clovis={"a": [40, 37900, 440], "cap": 130}, marie_louise={"a": ML, "cap": 40, "anim": "idle_neutral_01"}, **restes))

voix_pilote.applique(h)
json.dump(h, open(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/chien_qui_attend/histoire.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(len(etapes), "étapes", sum(len(n["lignes"]) for d in dialogues.values() for n in d["noeuds"].values()), "répliques de dialogue ; maillages durs :", bool(ATTACHE), bool(MAIN), bool(ECRASEE))

# la page du registre
from PIL import Image, ImageDraw, ImageFont
import random
W, Hh = 700, 860
r = random.Random(5)
im = Image.new("RGB", (W, Hh), (214, 200, 165))
px = im.load()
for y in range(Hh):
    for x in range(W):
        gr = r.randint(-9, 9); px[x, y] = tuple(max(0, min(255, v + gr)) for v in px[x, y])
d = ImageDraw.Draw(im)
f = lambda n, t: ImageFont.truetype("C:/Windows/Fonts/" + n, t)
for y in range(130, Hh - 40, 62): d.line((40, y + 44, W - 40, y + 44), fill=(120, 140, 160), width=1)
d.line((520, 110, 520, Hh - 40), fill=(150, 60, 50), width=2)
d.text((120, 40), "N. BROUSSARD · COMPTES", font=f("georgiab.ttf", 34), fill=(50, 34, 20))
for i, (nom, s) in enumerate([("Vve Landry", "85 $  +"), ("T. Arceneaux", "210 $"), ("Petit Jo", "12 $  +"), ("Marie-Louise R.", "640 $"), ("      ou autrement", ""), ("C. Fontenot", "55 $"), ("Trosclair (part)", "90 $")]):
    d.text((54, 134 + i * 62), nom, font=f("Inkfree.ttf", 36), fill=(30, 26, 60)); d.text((540, 134 + i * 62), s, font=f("Inkfree.ttf", 36), fill=(30, 26, 60))
for i, t in enumerate(["Lundi.  Z. Batiste, reçu 30 $", "Dit l'heure et le chemin", "du trompettiste."]):
    d.text((54, 134 + (7 + i) * 62), t, font=f("Inkfree.ttf", 40), fill=(96, 16, 12))
d.ellipse((470, 640, 650, 770), fill=(110, 30, 20))
d.ellipse((600, 760, 640, 792), fill=(105, 28, 18))
im.save(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/chien_qui_attend/images/registre.png")
