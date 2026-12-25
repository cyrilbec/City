# « Le ragoût de la veillée » : Garden District. Enquête puis huis clos. Noir, horreur suggérée, rien de montré.
import sys, collections
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
RDC = 115
NORD, SUD, EST, OUEST = -90, 90, 0, 180
P = lambda x, y, z=RDC: U(x, y, z)

OZE = ("A fifty-five year old Creole woman from New Orleans speaking French with a warm Louisiana Creole accent. Round, motherly, low-medium female voice, "
       "sweet and unhurried, never raising it, a smile that does not move.", 501)
DEL = ("A thirty year old woman from New Orleans speaking French with a light Louisiana accent. Higher female voice, lively then brittle, breath catching.", 502)
CLE = ("A forty-eight year old man from New Orleans speaking French with a Louisiana accent. Heavy, thick, low male voice, slightly drunk, sour.", 503)
CLEO = ("A sixty year old man from New Orleans speaking French with a soft Creole accent. Gentle reedy male voice, cheerful, chatty neighbour.", 507)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate male voice, close to the microphone, unhurried.", 7)

acteurs = {
 "ozella": personne("Female_Adult_14", "F", "Ozella Fontenot", "Hôtesse maternelle : voix ronde, douce, qui ne monte jamais.", *OZE),
 "delphine": personne("Female_Party_02", "F", "Delphine Arsenault", "Jeune voisine : vive, puis la voix qui casse.", *DEL),
 "clement": personne("Male_Adult_06", "M", "Clément Fontenot", "Beau-frère : lourd, un peu ivre, amer.", *CLE),
 "cleophas": personne("Male_Adult_02", "M", "M. Cléophas", "Voisin gourmand : voix fluette, joviale.", *CLEO),
 "marmite": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [34, 34, 26], "p": [0, 0, 13], "couleur": [0.02, 0.02, 0.022]},
    {"forme": "Cylinder", "taille": [36, 36, 3], "p": [0, 0, 27], "couleur": [0.05, 0.05, 0.055]},
    {"forme": "Cylinder", "taille": [30, 30, 1], "p": [0, 0, 29], "couleur": [0.11, 0.025, 0.008]}]},
 "assiette": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [26, 26, 2], "p": [0, 0, 1], "couleur": [0.75, 0.72, 0.66]},
    {"forme": "Cylinder", "taille": [18, 18, 1.5], "p": [0, 0, 2.6], "couleur": [0.12, 0.028, 0.01]},
    {"forme": "Cylinder", "taille": [3, 3, 1], "p": [4, -3, 3.8], "couleur": [0.9, 0.62, 0.15]}]},
 "bougies": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [3, 3, 18], "p": [0, -25, 9], "couleur": [0.8, 0.76, 0.6]},
    {"forme": "Cylinder", "taille": [3, 3, 14], "p": [0, 25, 7], "couleur": [0.8, 0.76, 0.6]},
    {"genre_piece": "lampe", "p": [0, 0, 45], "candelas": 7, "rayon": 420, "couleur": [1.0, 0.55, 0.22]}]},
 "faitout": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [52, 52, 46], "p": [0, 0, 23], "couleur": [0.45, 0.46, 0.48]},
    {"forme": "Cylinder", "taille": [54, 54, 3], "p": [0, 0, 47], "couleur": [0.5, 0.5, 0.52]},
    {"forme": "Cube", "taille": [12, 9, 0.6], "p": [30, 0, 1], "couleur": [0.8, 0.78, 0.7]}]},
 "valise": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [20, 62, 42], "p": [0, 0, 21], "couleur": [0.10, 0.045, 0.018]},
    {"forme": "Cube", "taille": [21, 64, 3], "p": [0, 0, 30], "couleur": [0.03, 0.015, 0.008]},
    {"forme": "Cube", "taille": [4, 16, 3], "p": [0, 0, 44], "couleur": [0.02, 0.012, 0.008]}]},
 "lettre": {"genre": "decor", "pieces": [{"forme": "Cube", "taille": [16, 22, 0.6], "p": [0, 0, 0.5], "couleur": [0.78, 0.72, 0.55]}]},
}

# la salle à manger : chaises au sud (y 19) et au nord (y 20,9) de la table
CH_S = lambda x: {"a": P(x, 19.02), "cap": NORD, "anim": "sit_chair_idle_neutral_01"}
CH_N = lambda x: {"a": P(x, 20.88), "cap": SUD, "anim": "sit_chair_idle_neutral_01"}
TABLE_Z = RDC + 76
OBJ_TABLE = {"bougies": {"a": P(17.5, 20.0, TABLE_Z)}, "marmite": {"a": P(16.9, 20.1, TABLE_Z)}, "assiette": {"a": P(17.6, 19.48, TABLE_Z)}}
INDICES = {"faitout": {"a": P(9.7, 21.4), "cap": 0}, "valise": {"a": P(9.6, 13.2), "cap": 30}, "lettre": {"a": P(8.6, 19.2, RDC + 74), "cap": 15}}
REPAS = dict(OBJ_TABLE, delphine=CH_N(17.0), clement=CH_N(18.2), cleophas=CH_S(18.2))

H.E("ouverture", type="cinema", nom="ouverture", titre="Le ragoût de la veillée", sous_titre="Une histoire du Garden District", duree_titre=5.5,
    moment="soir", cacher_joueur=True, joueur=P(13.0, -1.6, 20), cap=NORD,
    presents=dict(REPAS, ozella={"a": P(13.3, 10.3), "cap": SUD, "anim": "idle_neutral_02"}),
    plans=[
     {"duree": 9, "de": [-1500, 1500, 900], "vers": [-500, 800, 420], "regarde": [200, 350, 250], "regarde_fin": [1300, -1200, 300], "champ": 58, "champ_fin": 46,
      "actions": [Dit(2.0, "Absalom Fontenot n'est pas rentré depuis mardi. Sa femme a mis la grande marmite sur le feu, comme pour les veillées.", 7.0, jeu="voix de conteur, sobre", tts="Low storyteller, sober and unhurried.")]},
     {"duree": 8, "de": P(15.2, 18.3, 285), "vers": P(15.7, 18.7, 265), "regarde": P(17.6, 20.1, 190), "champ": 52, "fondu": True,
      "actions": [Dit(1.0, "Tout le quartier est venu. On ne refuse pas le ragoût d'Ozella.", 4.5, jeu="ironie douce", tts="Gentle irony.")]},
     {"duree": 7, "de": ["ozella", 230, -110, 165], "vers": ["ozella", 160, -70, 160], "regarde": ["ozella", 0, 0, 150], "champ": 32, "flou": 2.0, "fondu": True, "lumiere": 6,
      "actions": [A(0.2, "ozella", regarde="joueur"), Dit(1.0, "{nom}, mon chou. Entre. Tu es tout{e|} maigre. Il faut manger.", 5.0, qui="ozella", jeu="maternelle, enveloppante", tts="Motherly and warm, enveloping.")]},
    ], suite="accueil")

H.E("accueil", type="parler", base="ouverture", objectif="Allez saluer Ozella sur la galerie", qui="ozella", dialogue="accueil", lumiere=6, suite="repas",
    presents={"ozella": {"a": P(13.3, 10.3), "cap": SUD, "anim": "idle_neutral_02", "regarde": "joueur"}})

H.E("repas", type="cinema", nom="repas", cacher_joueur=True, joueur=P(15.2, 18.4), cap=30,
    presents=dict(REPAS, ozella={"a": P(16.2, 21.3), "cap": OUEST, "anim": "idle_neutral_02"}),
    plans=[
     {"duree": 9, "de": P(15.2, 18.2, 270), "vers": P(15.6, 18.4, 245), "regarde": P(17.6, 20.3, 195), "champ": 54,
      "actions": [Dit(1.0, "Du chevreuil, qu'elle m'a dit ! Moi je dis que j'ai jamais mangé un chevreuil aussi tendre.", 5.0, qui="cleophas", jeu="bouche pleine, ravi", tts="Delighted, mouth full."),
                  Dit(6.2, "Mon frère détestait le ragoût. Il est pas là pour le voir, tant pis pour lui.", 4.0, qui="clement", jeu="pâteux, amer", tts="Slurred, sour.")]},
     {"duree": 7, "de": ["delphine", 120, -70, 120], "vers": ["delphine", 100, -55, 118], "regarde": ["delphine", 0, 0, 105], "champ": 30, "flou": 2.4, "fondu": True,
      "actions": [Dit(1.0, "Il reviendra. Il avait... il avait des choses prévues cette semaine.", 4.5, qui="delphine", jeu="trop vite, puis se reprend", tts="Too fast, then catching herself.")]},
     {"duree": 8, "de": ["ozella", 150, 80, 165], "vers": ["ozella", 120, 60, 160], "regarde": ["ozella", 0, 0, 148], "champ": 30, "flou": 2.0, "fondu": True, "lumiere": 4,
      "actions": [A(0.3, "ozella", regarde="joueur"), Dit(1.0, "Ressers-toi. Tu ne vas pas me vexer, hein ? Au fond, c'est le meilleur.", 5.0, qui="ozella", jeu="tendre, insistante", tts="Tender and insisting.")]},
    ], suite="assiette")

H.E("assiette", type="examiner", base="repas", objectif="Votre assiette. Resservez-vous, puis regardez au fond",
    presents={"ozella": {"a": P(16.2, 21.3), "cap": OUEST, "anim": "idle_neutral_02"}},
    objets=[{"a": "assiette", "invite": "F  Racler le fond de l'assiette", "distance": 210, "image": "alliance.png", "titre": "L'alliance",
             "texte": "Au fond, sous la sauce, un anneau d'or. À l'intérieur, gravé : « O. à A., pour toujours ».", "retenir": "ragout.alliance"}],
    suite="indices")

H.E("indices", type="chercher", base="assiette", objectif="Fouillez la maison pendant que les autres mangent", nombre=3,
    presents=dict(INDICES, ozella={"a": P(15.8, 14.2), "cap": OUEST, "anim": "gestic_talk_relaxed_02"}),
    entree=[Dit(0.8, "Personne ne vous regarde. Ou tout le monde fait semblant.", 4.0, jeu="chuchoté, tendu", tts="Whispered, tense.")],
    objets=[
      {"a": "faitout", "invite": "F  Lire le ticket sous la cuve", "distance": 220, "image": "ticket.png", "titre": "Le ticket",
       "texte": "Quincaillerie Landry, mardi matin : une cuve de soixante litres, payée comptant. Ce soir, elle est lavée. Très bien lavée."},
      {"a": "valise", "invite": "F  Ouvrir la valise", "distance": 220, "image": "billets.png", "titre": "La valise",
       "texte": "Des chemises pliées à la hâte, et deux billets d'autocar pour Houston, mercredi, 21 h. Deux. L'un au nom d'Absalom, l'autre de Delphine."},
      {"a": "lettre", "invite": "F  Lire la lettre", "distance": 200, "image": "lettre.png", "titre": "La lettre",
       "texte": "« Ma Delphine, mercredi on part. L'assurance d'Ozella est à mon nom, je la vide avant. Elle ne saura rien avant qu'on soit loin. » La lettre a été ouverte à la vapeur, puis recollée.", "retenir": "ragout.lettre"}],
    suite="delphine")

H.E("delphine", type="parler", base="indices", objectif="Delphine est sortie sur la galerie. Parlez-lui", qui="delphine", dialogue="delphine", lumiere=6,
    presents={"delphine": {"a": P(10.8, 10.2), "cap": SUD, "anim": "idle_neutral_02", "regarde": "joueur"}}, suite="porte")

H.E("porte", type="cinema", nom="porte", cacher_joueur=True, moment="nuit", joueur=P(15.2, 18.4), cap=30,
    presents=dict(OBJ_TABLE, ozella={"a": P(13.0, 12.6), "cap": SUD, "anim": "idle_neutral_02"}, cleophas={"a": P(17.6, 14.0), "cache": True},
                  clement={"a": P(17.6, 15.0), "cap": OUEST, "anim": "sit_chair_idle_neutral_01"}, delphine={"a": P(17.6, 13.0), "cache": True}),
    plans=[
     {"duree": 9, "de": P(13.0, 15.6, 250), "vers": P(13.0, 14.6, 235), "regarde": ["ozella", 0, 0, 120], "champ": 40,
      "actions": [{"t": 1.0, "son": "/Game/Sons/trousseau_0", "a": "ozella", "volume": 1.2, "portee": 2000},
                  Dit(2.2, "Voilà. Ils sont tous partis. Clément dort. Il reste nous deux, et il reste du ragoût.", 6.0, qui="ozella", jeu="satisfaite, douce", tts="Satisfied and soft.")]},
     {"duree": 6, "de": P(16.6, 21.9, 250), "regarde": P(16.9, 20.1, 195), "champ": 40, "fondu": True,
      "actions": [A(0.0, "ozella", place=P(15.8, 20.0), cap=EST), Dit(1.0, "La clef a fait deux tours. Vous les avez comptés.", 4.0, jeu="froid", tts="Cold, flat.")]},
    ], suite="huisclos")

H.E("huisclos", type="parler", base="porte", objectif="Asseyez-vous face à Ozella", qui="ozella", dialogue="huisclos", auto=True, distance=900, lumiere=6,
    entree=[A(0.0, "ozella", regarde="joueur")],
    suite=[{"si": ["ragout.complice"], "vers": "fin_complice"}, {"vers": "sortir"}])

H.E("sortir", type="infiltrer", base="porte", objectif="Sortez de la maison sans qu'elle vous voie", but=P(13.0, 9.6), rayon=130,
    presents={"ozella": {"a": P(15.8, 20.0), "cap": EST, "anim": "idle_neutral_02"}, "clement": {"a": P(17.6, 15.0), "cap": OUEST, "anim": "sit_chair_idle_neutral_01"}},
    entree=[Dit(0.3, "Elle retourne à la cuisine chercher le pain. C'est maintenant.", 3.6, jeu="pressant, à voix basse", tts="Urgent whisper.")],
    gardes=[{"qui": "ozella", "ronde": [P(13.2, 20.6), P(8.8, 20.8), P(13.2, 20.6), P(13.2, 13.0)], "vitesse": 75, "champ": 95, "portee": 800, "ouie": 1.0,
             "pauses": [{"i": 1, "duree": 8, "cap": OUEST, "anim": "range_comptoir", "dit": "Le pain, le pain... où est-ce qu'il a mis le couteau à pain, ce pauvre homme...", "jeu_tts": "Humming to herself, sweetly, rummaging."},
                        {"i": 3, "duree": 3, "cap": SUD, "anim": "idle_look_around_02"}],
             "doute": "Mon chou ? Tu as froid ?", "doute_jeu_tts": "Sweet and suspicious.", "pris": "Tss. On ne part pas avant le dessert.", "pris_jeu_tts": "Sweet, implacable."}],
    cachettes=[{"a": P(11.9, 15.0), "rayon": 80}, {"a": P(14.0, 12.6), "rayon": 80}],
    essai=[{"a": P(15.0, 20.1), "attendre": 1}, {"a": P(13.6, 20.1), "guette": True}, {"a": P(13.3, 16.0), "guette": True}, {"a": P(13.3, 12.4), "guette": True}, {"a": P(13.0, 9.6)}],
    echec="sortir", reprise=P(16.0, 19.0) + [OUEST], echec_texte="Elle vous ramène par le bras à votre chaise. Recommencez.",
    suite="fin_denonce")

H.E("fin_denonce", type="cinema", nom="fin_denonce", cacher_joueur=True, moment="nuit",
    presents=dict(OBJ_TABLE, ozella={"a": P(13.0, 11.3), "cap": SUD, "anim": "idle_neutral_02"}),
    plans=[
     {"duree": 9, "de": P(14.0, 4.5, 190), "vers": P(14.6, 2.0, 240), "regarde": ["ozella", 0, 0, 140], "champ": 36, "lumiere": 3,
      "actions": [Dit(1.0, "Reviens quand tu veux, mon chou. J'en ai gardé pour toi.", 4.5, qui="ozella", jeu="sur la galerie, tendre", tts="Calling softly from the porch, tender.")]},
     {"duree": 10, "de": P(20.0, 1.0, 500), "vers": P(22.0, -4.0, 800), "regarde": P(13.0, 12.0, 200), "champ": 48, "fondu": True,
      "actions": [Dit(1.0, "La police a trouvé la cuve, la lettre, l'alliance. Elle n'a jamais trouvé Absalom. Vous, vous ne mangez plus de viande.", 8.0, jeu="grave, lent", tts="Grave, slow, a long silence before the last sentence.")]},
    ], suite="fini_denonce")

H.E("fin_complice", type="cinema", nom="fin_complice", cacher_joueur=True,
    presents=dict(OBJ_TABLE, ozella={"a": P(16.2, 21.3), "cap": OUEST, "anim": "idle_neutral_02"}),
    plans=[
     {"duree": 9, "de": ["ozella", 190, -80, 160], "vers": ["ozella", 140, -60, 155], "regarde": ["ozella", 0, 0, 148], "champ": 32, "flou": 2.0, "lumiere": 5,
      "actions": [Dit(1.0, "Deux mille dollars pour ta peine, et la recette pour ta mémoire. Jeudi, tu reviens. On a toujours du monde à nourrir.", 7.5, qui="ozella", jeu="sereine", tts="Serene, warm, chilling.")]},
     {"duree": 9, "de": P(15.2, 18.2, 280), "vers": P(15.0, 18.0, 320), "regarde": P(17.3, 20.0, 190), "champ": 50, "fondu": True,
      "actions": [Dit(1.0, "Vous êtes revenu{e|} le jeudi. Il y avait du monde. Delphine n'est pas venue.", 6.0, jeu="très bas", tts="Very low, the last sentence barely audible.")]},
    ], suite="fini_complice")

H.E("fini_denonce", type="fin", titre="Sans viande", texte="Ozella Fontenot a été relâchée faute de corps. Elle tient toujours table ouverte le jeudi.", fin="denonce")
H.E("fini_complice", type="fin", titre="La table du jeudi", texte="Vous connaissez la recette, maintenant. Et vous savez qu'il ne faut pas demander ce que Delphine est devenue.", fin="complice")

H.D("accueil",
 a=N([L("ozella", "Trois jours qu'il n'est pas rentré. La police dit qu'un homme a le droit de partir. Tu ne retrouves que des choses, toi, ou des hommes aussi ?", "triste", "plaintive, mais l'oeil est sec", "", "Plaintive, but dry-eyed."),
      L("ozella", "Va. Assieds-toi avec les autres. On parlera le ventre plein.", "chaleureux", "maternelle", "hoche_la_tete", "Motherly, brooking no refusal.")],
      [("Quand l'avez-vous vu pour la dernière fois ?", "quand"), ("Ça sent très bon.", "bon")]),
 quand=N([L("ozella", "Mardi, au petit matin. Il avait son costume des dimanches. Un mardi ! Je lui ai dit : tu ne sortiras pas comme ça.", "bougon", "un rien trop net", "", "A touch too crisp on the last sentence.")]),
 bon=N([L("ozella", "Huit heures sur le feu. Il faut ça, pour les morceaux durs.", "amuse", "gaie, innocente", "sourit", "Cheerful and innocent.")]))
H.D("delphine",
 a=N([L("delphine", "Vous êtes pâle. C'est le piment. Elle en met toujours trop.", "neutre", "distraite, inquiète", "", "Distracted, uneasy."),
      L("delphine", "Il devait m'attendre mercredi à la gare routière. J'ai attendu jusqu'au dernier car.", "triste", "avoue d'un souffle", "", "Confessing in one breath, shaky.")],
      [("Partez ce soir. Ne finissez pas votre assiette.", "partez"), ("Il a dû partir sans vous.", "seul")]),
 partez=N([L("delphine", "Pourquoi ? ... Qu'est-ce que vous avez trouvé ? Non. Ne me le dites pas. Ne me le dites pas !", "trouble", "la panique monte, contenue", "", "Rising panic, held in a whisper.")], retenir=["ragout.delphine_prevenue"]),
 seul=N([L("delphine", "Peut-être. Il m'a déjà fait ça. ... Elle m'a resservie trois fois. Elle y tenait.", "triste", "sans comprendre encore", "", "Sad, not yet understanding.")]))
H.D("huisclos",
 a=N([L("ozella", "Assieds-toi, mon chou. Tu as fouillé. Ce n'est pas poli, mais je comprends : c'est ton métier.", "chaleureux", "aimable, sans colère", "", "Kindly, no anger at all."),
      L("ozella", "Vingt-six ans. Vingt-six ans de repas chauds. Et lui, il voulait partir avec mon assurance et cette petite.", "trouble", "la voix durcit, une seule fois", "", "The voice hardens, only once."),
      L("ozella", "Alors ? Qu'est-ce que tu vas faire de ça ?", "neutre", "calme, patiente", "", "Calm, waiting.")],
      [("Je n'ai rien vu. J'ai très bien mangé.", "complice"), ("La police saura tout.", "police"), ("Il était là, dans la marmite ?", "question")]),
 question=N([L("ozella", "Ne parle pas la bouche pleine de questions. Il y a des choses qu'une femme garde pour sa cuisine.", "amuse", "gronde gentiment", "secoue_la_tete", "Scolding sweetly.")], vers="a2"),
 a2=N([L("ozella", "Alors ?", "neutre", "patiente", "", "One patient word.")], [("Je n'ai rien vu. J'ai très bien mangé.", "complice"), ("La police saura tout.", "police")]),
 complice=N([L("ozella", "Je savais que tu étais raisonnable. Tu t'es resservi{e|} : on est de la même table, à présent.", "chaleureux", "ravie", "sourit", "Delighted, warm.")], retenir=["ragout.complice"]),
 police=N([L("ozella", "Raconte-leur bien. Surtout la deuxième assiette.", "amuse", "doucement cruelle", "sourit", "Gently cruel."),
           L("ozella", "Je vais chercher le pain. Ne bouge pas.", "neutre", "tranquille", "", "Perfectly calm.")], retenir=["ragout.police"]))

H.ecrit("ragout",
    titre="Le ragoût de la veillée",
    resume="Absalom Fontenot a disparu. Sa femme tient une veillée et sert son fameux ragoût. Au fond de votre assiette, une alliance.",
    niveau="garden", duree="10 à 12 minutes", genres=["enquête", "huis clos", "horreur"], ordre=7, debut="ouverture",
    depart={"a": P(13.0, -2.5, 20), "cap": NORD},
    decouverte={"a": P(13.0, -1.5, 20), "rayon": 450, "invite": "F  Une odeur de ragoût, une porte ouverte", "presents": {}},
    noms={"ozella": "Ozella Fontenot", "delphine": "Delphine", "clement": "Clément", "cleophas": "M. Cléophas"},
    acteurs=acteurs, voix_off={"voix_en": OFF[0], "graine": OFF[1], "voix": "Conteur : grave, lent, près du micro."})

# images des indices
from PIL import Image, ImageDraw, ImageFont
import os
D = "E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/ragout/images/"
os.makedirs(D, exist_ok=True)
serif = lambda s, b=False: ImageFont.truetype("C:/Windows/Fonts/georgia%s.ttf" % ("b" if b else ""), s)
main = lambda s: ImageFont.truetype("C:/Windows/Fonts/segoepr.ttf", s)
def fond(w, h, c=(30, 24, 18)):
    im = Image.new("RGB", (w, h), c); return im, ImageDraw.Draw(im)
def papier(d, box, c=(226, 210, 170)):
    d.rectangle(box, fill=c, outline=(80, 60, 40), width=3)
def texte(d, x, y, lignes, font, c=(50, 35, 20), pas=46):
    for i, l in enumerate(lignes): d.text((x, y + i * pas), l, font=font, fill=c)
# alliance
im, d = fond(760, 520, (35, 12, 6))
d.ellipse([60, 40, 700, 480], fill=(215, 205, 185)); d.ellipse([140, 100, 620, 420], fill=(92, 30, 12))
for r, c in ((0, (120, 85, 20)), (6, (212, 165, 60)), (16, (240, 205, 110))):
    d.ellipse([270 + r, 170 + r, 490 - r, 350 - r], outline=c, width=14 if r == 6 else 6)
d.text((225, 430), "« O. à A., pour toujours »", font=serif(26), fill=(60, 40, 25))
im.save(D + "alliance.png")
# ticket
im, d = fond(560, 620); papier(d, [40, 30, 520, 590], (232, 224, 200))
d.text((110, 60), "QUINCAILLERIE LANDRY", font=serif(28, True), fill=(40, 30, 20))
texte(d, 80, 130, ["Mardi, 7 h 40", "", "Cuve inox 60 L ........ 89,00", "Eau de Javel 5 L ....... 7,50", "Sacs épais (x20) ...... 12,00", "", "TOTAL .................. 108,50", "Payé comptant"], serif(26))
im.save(D + "ticket.png")
# billets
im, d = fond(760, 480)
for k, nom in enumerate(("M. FONTENOT, Absalom", "Mlle ARSENAULT, D.")):
    y = 40 + k * 215
    papier(d, [50, y, 710, y + 185], (228, 214, 172)); d.rectangle([50, y, 710, y + 48], fill=(120, 40, 30))
    d.text((74, y + 8), "AUTOCAR  —  NOUVELLE-ORLÉANS  >  HOUSTON", font=serif(22, True), fill=(238, 226, 196))
    texte(d, 74, y + 70, [nom, "Mercredi, départ 21 h 00    Aller simple"], serif(26), pas=50)
im.save(D + "billets.png")
# lettre
im, d = fond(720, 620); papier(d, [50, 30, 670, 590])
texte(d, 90, 70, ["Ma Delphine,", "mercredi on part.", "L'assurance d'Ozella est à mon nom,", "je la vide avant. Elle ne saura rien", "avant qu'on soit loin.", "", "Mets ta robe jaune.", "", "                              Absalom"], main(29), (35, 45, 90), 56)
im.save(D + "lettre.png")
