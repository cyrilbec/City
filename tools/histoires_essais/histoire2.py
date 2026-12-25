import json, collections, sys
exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/pilote.py", encoding="utf-8").read().split("acteurs = {")[0].split("def U(")[0])
def U(x, y, z=20): return [int(round(x*100)), int(round(-y*100)), z]
RDC, ET = 115, 525
NORD, SUD, EST, OUEST = -90, 90, 0, 180          # caps (le plan : nord = -y dans Unreal)
def L(qui, texte, emotion="neutre", jeu="", jeu_tts="", geste=""):
    d = collections.OrderedDict(qui=qui, texte=texte, emotion=emotion, jeu=jeu, jeu_tts=jeu_tts)
    if geste: d["geste"] = geste
    return d
def N(lignes, choix=None, vers=None, retenir=None):
    d = {"lignes": lignes}
    if choix: d["choix"] = [dict(texte=t, vers=v) for t, v in choix]
    if vers: d["vers"] = vers
    if retenir: d["retenir"] = retenir
    return d
def D(t, texte, duree, jeu, jeu_tts, qui="narrateur"):
    return dict(t=t, dit=texte, duree=duree, qui=qui, jeu=jeu, jeu_tts=jeu_tts)
def A(t, qui, **k): return dict(t=t, qui=qui, **k)

acteurs = {
 "odette": {"genre": "personne", "corps": "Female_Adult_15", "sexe": "F", "nom": "Odette Vasseur",
   "voix": "Dame créole de soixante-deux ans : voix chaude, basse, un peu usée ; dit « cher » et « écoutez-moi ».",
   "voix_en": "A sixty-two year old woman from New Orleans, speaking French with a soft Louisiana Creole lilt. Warm, low, slightly worn voice.", "graine": 21},
 "clovis": {"genre": "personne", "corps": "Male_Adult_03", "sexe": "M", "nom": "Clovis Vasseur",
   "voix": "Homme de soixante-huit ans, sec et fier : voix grave, rocailleuse, lente ; phrases nettes qui finissent par céder.",
   "voix_en": "A sixty-eight year old man from New Orleans, speaking French with a restrained Louisiana Creole accent. Very deep, gravelly, proud, precise voice that rarely gives way.", "graine": 201},
 "ulysse": {"genre": "personne", "corps": "Security_Male_01", "sexe": "M", "nom": "Ulysse Boudreaux", "taille": 1.04,
   "voix": "Gardien cadien : basse très profonde, traînante, se parle à lui-même ; « mais non », « cher bon Dieu ».",
   "voix_en": "A huge middle-aged night guard speaking French with a heavy slow Cajun drawl. Extremely deep gravelly bass, gruff but simple and friendly, mumbling to himself. Strong character acting, comic.", "graine": 33},
 "prosper": {"genre": "personne", "corps": "Business_Male_01", "sexe": "M", "nom": "Prosper",
   "voix": "Maître d'hôtel : ténor pincé, très articulé, soupire entre deux phrases.",
   "voix_en": "A fifty year old butler speaking very precise, clipped French with a faint New Orleans accent. Thin, high, prim tenor, sighing.", "graine": 203},
 "guidry": {"genre": "personne", "corps": "Female_Party_01", "sexe": "F", "nom": "Mme Guidry",
   "voix": "Invitée bavarde : aiguë, pétillante, rit d'avance.",
   "voix_en": "A chatty forty-five year old party guest speaking French with a Louisiana lilt. Bright, high, bubbly voice, laughing easily.", "graine": 204},
 "etienne": {"genre": "decor", "pieces": [], "sexe": "M", "nom": "Étienne, sur la bande", "filtre": "bande",
   "voix": "Voix d'un homme de cinquante ans enregistrée sur cassette : chaude, fatiguée, sourit en parlant ; souffle de la bande.",
   "voix_en": "A fifty year old man from New Orleans, speaking French with a soft Louisiana accent. Warm, tired, intimate baritone, smiling through illness, recording a private message.", "graine": 205},
 "magneto": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [22, 34, 8], "p": [0, 0, 4], "couleur": [0.03, 0.028, 0.025]},
    {"forme": "Cube", "taille": [14, 14, 1], "p": [2, -7, 8.4], "couleur": [0.25, 0.22, 0.18]},
    {"forme": "Cylinder", "taille": [4, 4, 1], "p": [2, -11, 9], "couleur": [0.02, 0.02, 0.02]},
    {"forme": "Cylinder", "taille": [4, 4, 1], "p": [2, -3, 9], "couleur": [0.02, 0.02, 0.02]},
    {"forme": "Cube", "taille": [3, 12, 1.5], "p": [-7, 8, 8.6], "couleur": [0.35, 0.03, 0.02]},
    {"genre_piece": "lampe", "p": [6, 6, 40], "candelas": 2.5, "rayon": 220}]},
 "paravent": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [3, 62, 170], "p": [0, -60, 86], "rot": [0, 22, 0], "couleur": [0.09, 0.02, 0.015]},
    {"forme": "Cube", "taille": [3, 62, 170], "p": [6, 0, 86], "rot": [0, -18, 0], "couleur": [0.09, 0.02, 0.015]},
    {"forme": "Cube", "taille": [3, 62, 170], "p": [0, 60, 86], "rot": [0, 22, 0], "couleur": [0.09, 0.02, 0.015]}]},
}

ODETTE_BAL = U(10.4, -1.5); PARAVENT = [700, -1720, ET]
TABLE = [860, -1530, ET + 56]; CHAISE = [862, -1602, ET]
ambiance = {"odette": {"a": ODETTE_BAL, "cap": 70, "anim": "idle_neutral_02"}}
maison = {
 "ulysse": {"a": U(16.6, 10.2, RDC), "cap": OUEST, "anim": "idle_neutral_01"},
 "prosper": {"a": U(13.7, 13.2, RDC), "cap": NORD, "anim": "idle_neutral_02"},
 "guidry": {"a": U(17.9, 13.5, RDC), "cap": EST, "anim": "idle_neutral_02"},
}
GARDES = [
 {"qui": "ulysse", "ronde": [U(16.6, 10.2, RDC), U(9.4, 10.2, RDC)], "vitesse": 65, "champ": 95, "portee": 750, "ouie": 0.8,
  "pauses": [{"i": 0, "duree": 5, "cap": EST, "anim": "idle_look_around_02"}, {"i": 1, "duree": 6, "cap": OUEST, "anim": "idle_waiting_01", "dit": "Cher bon Dieu, que ces lampions éclairent mal...", "jeu_tts": "Mumbling to himself, slow and grumbling."}],
  "doute": "Hé là... c'est qui, ça ?", "doute_jeu_tts": "Slow suspicious call, very deep.", "pris": "Mais non, cher. L'invitation, c'est par la rue. Je vous raccompagne.", "pris_jeu_tts": "Firm but kindly, deep drawl, a little amused."},
 {"qui": "prosper", "ronde": [U(13.7, 13.2, RDC), U(13.7, 20.6, RDC)], "vitesse": 70, "champ": 90, "portee": 800, "ouie": 1.0,
  "pauses": [{"i": 0, "duree": 4, "cap": EST, "anim": "gestic_listen_neutral_01"}, {"i": 1, "duree": 6, "cap": EST, "anim": "range_comptoir", "dit": "Vingt couverts, et monsieur ne descend même pas...", "jeu_tts": "Muttering with an exasperated sigh."}],
  "doute": "Il y a quelqu'un ?", "doute_jeu_tts": "Sharp and prim.", "pris": "Les invités restent au rez-de-chaussée. Et les curieux, sur le trottoir.", "pris_jeu_tts": "Icy, very precise."},
 {"qui": "guidry", "ronde": [U(18.0, 13.5, RDC), U(16.2, 13.5, RDC)], "vitesse": 45, "champ": 75, "portee": 620, "ouie": 0.5,
  "pauses": [{"i": 0, "duree": 7, "cap": EST, "anim": "gestic_talk_relaxed_02"}, {"i": 1, "duree": 3, "cap": OUEST, "anim": "idle_look_around_02"}],
  "doute": "Tiens ? On a de la visite ?", "doute_jeu_tts": "Curious and bright.", "pris": "Prosper ! Un resquilleur ! Oh, c'est d'un romanesque !", "pris_jeu_tts": "Delighted, loud, laughing."},
]
CACHETTES = [{"a": U(11.85, 12.55, RDC), "rayon": 75}, {"a": U(14.05, 18.3, RDC), "rayon": 80}]
DIVERSIONS = [{"a": U(8.4, 5.2), "invite": "F  Faire tinter la cloche du jardin", "garde": "ulysse", "va": [U(9.4, 10.2, RDC)], "duree": 9,
               "dit": "La cloche ? Qui c'est qui joue avec la cloche...", "jeu_tts": "Surprised, grumbling.", "son": "/Game/Sons/porte_clochette_0"}]
MONTEE = [{"a": U(13.0, -0.8), "debout": True}, {"a": U(13.0, 5.0), "debout": True, "attendre": 6}, {"a": U(13.0, 7.8), "guette": True}, {"a": U(13.0, 8.9, 115), "guette": True},
          {"a": U(13.0, 10.6, RDC), "guette": True}, {"a": U(13.0, 12.4, RDC), "guette": True}, {"a": U(11.9, 13.9, RDC), "guette": True},
          {"a": U(11.95, 21.3, ET), "guette": True}, {"a": U(13.4, 21.4, ET)}, {"a": U(13.4, 13.4, ET)}, {"a": U(10.8, 13.3, ET)}]
DESCENTE = [{"a": U(10.8, 13.3, ET), "attendre": 16}, {"a": U(13.4, 13.4, ET)}, {"a": U(13.4, 21.4, ET)}, {"a": U(11.95, 21.3, ET)},
            {"a": U(11.9, 13.9, RDC), "guette": True}, {"a": U(13.0, 12.4, RDC), "guette": True},
            {"a": U(13.0, 10.6, RDC), "guette": True}, {"a": U(13.0, 8.6, 115), "guette": True}, {"a": U(13.0, -0.8), "court": False}]

etapes = collections.OrderedDict()
def E(n, **k): etapes[n] = k

E("ouverture", type="cinema", nom="ouverture", titre="La voix sur la bande", sous_titre="Une histoire du Garden District", duree_titre=5.5,
  moment="soir", joueur=U(13.5, -1.6), cap=180, presents=ambiance,
  plans=[
   {"duree": 9, "de": [-1500, 1500, 900], "vers": [-500, 800, 420], "regarde": [200, 350, 250], "regarde_fin": [900, -500, 200], "champ": 58, "champ_fin": 48,
    "actions": [D(2.0, "Une fois l'an, l'avenue des Chênes pend ses lampions, et les gens bien font semblant de tout ignorer les uns des autres.", 6.5, "voix de conteur, ironique", "Low storyteller, dry irony, unhurried.")]},
   {"duree": 8, "de": ["odette", 330, -190, 175], "vers": ["odette", 220, -110, 168], "regarde": ["odette", 0, 0, 150], "champ": 34, "flou": 2.0, "fondu": True,
    "actions": [A(0.3, "odette", regarde=""), D(1.0, "Odette Vasseur, veuve depuis onze ans, ne danse pas. Elle regarde la fenêtre d'un homme qu'elle a trop bien connu.", 6.0, "plus bas, attentif", "Lower, attentive, a touch of mystery.")]},
   {"duree": 7, "de": [1150, 900, 380], "vers": [1100, 450, 460], "regarde": [980, -1150, 560], "champ": 44, "champ_fin": 32, "fondu": True,
    "actions": [D(1.0, "Là-haut, quelqu'un n'a pas allumé.", 3.5, "suspendu", "Quiet, suspended.")]},
   {"duree": 6, "de": ["odette", 260, 120, 172], "regarde": ["odette", 0, 0, 152], "champ": 30, "flou": 2.4,
    "actions": [A(0.2, "odette", regarde="joueur"), D(1.0, "{nom} ! Venez. Écoutez-moi, cher... j'ai besoin de quelqu'un qui sait marcher sans bruit.", 5.5, "urgence discrète", "Urgent whisper to a friend, warm, a little breathless.", qui="odette")]},
  ], suite="odette")

E("odette", type="parler", base="ouverture", objectif="Parlez à Odette", qui="odette", dialogue="odette", suite="monter",
  presents={"odette": {"a": ODETTE_BAL, "cap": 0, "anim": "idle_neutral_02", "regarde": "joueur"}})

E("monter", type="infiltrer", base="odette", objectif="Montez à l'étage sans vous faire voir", but=U(10.2, 13.6, ET), rayon=130,
  presents=dict(maison, odette={"a": ODETTE_BAL, "cap": 0, "anim": "idle_neutral_02"}, magneto={"a": TABLE, "cap": 90}, paravent={"a": PARAVENT, "cap": 0}),
  gardes=GARDES, cachettes=CACHETTES, diversions=DIVERSIONS, essai=MONTEE, echec="monter", reprise=U(13.0, -1.4) + [NORD],
  echec_texte="Raccompagné{e|} jusqu'à la grille. La fête continue, recommencez.", suite="bande")

E("bande", type="examiner", base="monter", objectif="Examinez le magnétophone, sur la table", entree=[D(0.4, "Une pièce sans lumière, une chaise, une table. Et un magnétophone, encore tiède.", 5.0, "chuchoté", "Whispered, tense.")],
  objets=[{"a": "magneto", "invite": "F  Regarder la cassette", "distance": 230, "image": "cassette.png", "titre": "La cassette",
           "texte": "Sur l'étiquette, à l'encre passée : « Pour Odette ». La face B porte trois mots, d'une écriture qui tremble : « Clovis. Tu sais. »", "retenir": "voix_sur_la_bande.cassette"}],
  suite="clovis_entre")

E("clovis_entre", type="cinema", nom="clovis", cacher_joueur=True,
  presents={"clovis": {"a": U(11.0, 13.3, ET), "cap": OUEST, "anim": "idle_neutral_01"}, "magneto": {"a": TABLE, "cap": 90}, "paravent": {"a": PARAVENT, "cap": 0}, "odette": {"a": ODETTE_BAL, "cap": 0}},
  plans=[
   {"duree": 8, "de": [640, -1900, ET + 150], "vers": [660, -1830, ET + 145], "regarde": ["clovis", 0, 0, 130], "champ": 50,
    "actions": [D(0.2, "Des pas. Vous n'avez que le temps de vous glisser derrière le paravent.", 4.0, "souffle retenu", "Breathless whisper."),
                A(0.6, "clovis", va=[U(10.0, 13.6, ET), U(9.7, 15.6, ET), U(9.2, 16.05, ET), U(8.62, 16.02, ET)], vitesse=75)]},
   {"duree": 9, "de": [1020, -1440, ET + 120], "vers": [980, -1465, ET + 115], "regarde": ["clovis", 0, 0, 85], "champ": 36, "flou": 2.0, "fondu": True,
    "actions": [A(0.0, "clovis", place=CHAISE, cap=SUD), A(0.0, "clovis", anim="sit_chair_idle_neutral_01"),
                A(1.0, "magneto", son="/Game/Sons/porte_bois_0", a="magneto", volume=0.25, portee=600),
                D(1.8, "Clovis... c'est moi. Je sais, pour Odette et toi. Depuis le premier été.", 6.0, "calme glacé", "Calm and cold, very low voice recording himself, a long pause before the last words.", qui="etienne")]},
   {"duree": 13, "de": ["clovis", 150, 60, 118], "vers": ["clovis", 120, 40, 116], "regarde": ["clovis", 0, 0, 104], "champ": 30, "flou": 2.6,
    "actions": [D(0.4, "Le docteur me donne jusqu'à l'automne, et il dit que ce sera long. Je ne veux pas qu'elle me voie long.", 6.5, "grave, sans apitoiement", "Grave, calm, no self-pity, slow.", qui="etienne"),
                D(7.0, "Viens vendredi. Apporte la morphine de maman. Tu me dois bien ça, mon frère.", 5.5, "la voix qui cède", "Quiet, implacable then breaking, pleading.", qui="etienne")]},
   {"duree": 12, "de": ["clovis", 190, -70, 122], "vers": ["clovis", 130, -40, 118], "regarde": ["clovis", 0, 0, 105], "champ": 28, "flou": 2.8, "fondu": True,
    "actions": [A(0.5, "clovis", penche=20), D(1.0, "Je l'ai reçue un mardi. Le vendredi, j'y suis allé. Avec les flacons.", 5.5, "aveu, à voix basse", "Confessing alone, very low, slow, each word painful.", qui="clovis"),
                D(7.0, "Il m'a tendu la cuillère. Et je l'ai tenue.", 4.0, "brisé", "Broken, barely audible, on the verge of sobbing.", qui="clovis")]},
  ], suite="clovis")

E("clovis", type="parler", base="clovis_entre", objectif="Sortez de votre cachette et parlez à Clovis", qui="clovis", dialogue="clovis", distance=420,
  presents={"clovis": {"a": CHAISE, "cap": SUD, "anim": "sit_chair_idle_neutral_01", "garder": True}},
  entree=[A(0.0, "clovis", regarde="joueur")],
  suite=[{"si": ["voix_sur_la_bande.ensemble"], "vers": "ensemble"}, {"vers": "sortir"}])

E("sortir", type="infiltrer", objectif="Ressortez sans vous faire voir", but=U(13.0, -0.8), rayon=130,
  presents=dict(maison, odette={"a": ODETTE_BAL, "cap": 0, "anim": "idle_neutral_02"}, clovis={"a": CHAISE, "cap": SUD, "anim": "sit_chair_idle_neutral_01"}, magneto={"a": TABLE, "cap": 90}, paravent={"a": PARAVENT, "cap": 0}),
  gardes=GARDES, cachettes=CACHETTES, essai=DESCENTE, echec="sortir", reprise=U(10.4, 13.4, ET) + [EST],
  echec_texte="On vous reconduit à l'étage « reprendre vos esprits ». Recommencez.",
  suite=[{"si": ["voix_sur_la_bande.prendre"], "vers": "rendre"}, {"vers": "vide"}])

E("rendre", type="parler", objectif="Portez la cassette à Odette", qui="odette", dialogue="rendre", suite="fin_prendre",
  presents={"odette": {"a": ODETTE_BAL, "cap": 0, "anim": "idle_neutral_02", "regarde": "joueur"}})
E("vide", type="parler", objectif="Allez retrouver Odette", qui="odette", dialogue="vide", suite="fin_laisser",
  presents={"odette": {"a": ODETTE_BAL, "cap": 0, "anim": "idle_neutral_02", "regarde": "joueur"}})

E("fin_prendre", type="cinema", nom="fin_prendre", cacher_joueur=True,
  presents={"odette": {"a": U(3.0, 6.2), "cap": SUD, "anim": "idle_neutral_01"}},
  plans=[
   {"duree": 9, "de": [700, -300, 230], "vers": [480, -420, 190], "regarde": ["odette", 0, 0, 120], "champ": 42,
    "actions": [A(0.0, "odette", penche=10), D(1.5, "Elle a attendu d'être loin des lampions. Face A : il chantait faux, et elle a ri.", 6.0, "tendre", "Tender, smiling narration.")]},
   {"duree": 9, "de": ["odette", 150, -50, 165], "vers": ["odette", 105, -30, 160], "regarde": ["odette", 0, 0, 148], "champ": 28, "flou": 2.8, "fondu": True,
    "actions": [A(1.0, "odette", anim="gestic_listen_sad_01"), D(1.5, "Puis elle a retourné la cassette.", 3.0, "lent", "Very slow, heavy."), D(5.0, "Il savait. Il savait, et il m'a regardée lui mentir jusqu'au bout.", 4.5, "effondrement contenu", "Devastated but holding on, trembling, slow.", qui="odette")]},
   {"duree": 8, "de": [1100, -200, 500], "vers": [1400, 300, 800], "regarde": [600, -900, 300], "champ": 50, "fondu": True,
    "actions": [D(1.0, "Là-haut, la fenêtre est restée éteinte. Elle avait un commissariat sur son chemin.", 4.0, "douceur amère", "Bittersweet, quiet.")]},
  ], suite="fini_prendre")
E("fini_prendre", type="fin", titre="Les deux faces", texte="Odette sait maintenant que son mari savait, et qui l'a aidé à mourir. Elle a le nom, la preuve, et toute la nuit pour décider.", fin="prise")

E("fin_laisser", type="cinema", nom="fin_laisser", cacher_joueur=True,
  presents={"odette": {"a": U(4.0, -3.6), "cap": OUEST, "anim": "idle_neutral_01"}, "clovis": {"a": CHAISE, "cap": SUD, "anim": "sit_chair_idle_neutral_01"}, "magneto": {"a": TABLE, "cap": 90}},
  plans=[
   {"duree": 9, "de": ["clovis", 170, 90, 125], "vers": ["clovis", 140, 70, 120], "regarde": ["clovis", 0, 0, 100], "champ": 34, "flou": 2.2,
    "actions": [D(1.5, "Tu me dois bien ça, mon frère.", 5.0, "la bande, encore", "Quiet, implacable, on tape.", qui="etienne")]},
   {"duree": 10, "de": [100, 700, 260], "vers": [250, 850, 340], "regarde": ["odette", 0, 0, 120], "champ": 40, "fondu": True,
    "actions": [A(0.0, "odette", anim="danse_2"), D(1.5, "En bas, Odette a fini par danser, toute seule, sur une chanson qu'elle est la seule à entendre.", 7.0, "apaisé, mélancolique", "Peaceful and melancholic, slow ending.")]},
  ], suite="fini_laisser")
E("fini_laisser", type="fin", titre="Le gardien de la bande", texte="La cassette est restée là-haut avec l'homme et son crime. Odette a gardé son mari tel qu'elle le croyait, et son amant tel qu'elle ne l'a jamais connu.", fin="laissee")

E("ensemble", type="cinema", nom="ensemble", cacher_joueur=True,
  presents={"odette": {"a": ODETTE_BAL, "cap": 90, "anim": "idle_neutral_02"}, "clovis": {"a": U(13.0, -0.6), "cap": SUD, "anim": "idle_neutral_01"}},
  plans=[
   {"duree": 9, "de": [1500, 350, 190], "vers": [1400, 320, 175], "regarde": ["clovis", 0, 0, 130], "champ": 38,
    "actions": [A(0.8, "clovis", va=[U(11.6, -1.5)], vitesse=55), D(1.0, "Il est descendu comme on va au tribunal. La cassette à la main.", 5.0, "grave", "Grave, slow narration.")]},
   {"duree": 8, "de": ["odette", -110, 75, 168], "regarde": ["clovis", 0, 0, 155], "champ": 30, "flou": 2.4, "fondu": True,
    "actions": [A(0.0, "odette", tourne="clovis"), A(0.0, "odette", regarde="clovis"), A(0.0, "clovis", regarde="odette"),
                D(1.0, "Onze ans, Clovis.", 2.5, "froide, puis tremblante", "Cold at first then trembling.", qui="odette"), D(4.5, "Il me l'a demandé, Odette. Et je l'ai fait.", 3.5, "tête basse", "Head down, voice broken, very slow.", qui="clovis")]},
   {"duree": 9, "de": ["clovis", -110, -75, 168], "regarde": ["odette", 0, 0, 150], "champ": 30, "flou": 2.4,
    "actions": [A(0.5, "odette", anim="gestic_listen_sad_01"), D(2.5, "... Entre. On l'écoutera tous les deux. Après, je déciderai si je te dénonce.", 5.5, "larmes et dignité", "Through tears, dignified, long pause at the start.", qui="odette")]},
   {"duree": 8, "de": [1100, 150, 420], "vers": [1500, 600, 750], "regarde": [1100, -400, 200], "champ": 48, "fondu": True,
    "actions": [D(1.0, "La fenêtre est restée allumée jusqu'au matin. Personne ne sait lequel des deux a téléphoné.", 5.5, "doux, ouvert", "Gentle, open ending.")]},
  ], suite="fini_ensemble")
E("fini_ensemble", type="fin", titre="Deux chaises", texte="Ils ont écouté jusqu'au bout. Le bal s'est terminé sans eux.", fin="ensemble")

dialogues = {
 "odette": {"debut": "a", "noeuds": {
  "a": N([L("odette", "Sur une cassette, il y a la voix d'Étienne, mon mari. La seule. Il chante pour moi, et il chante mal.", "emu", "tendresse et peine", "Tender and aching, a soft broken laugh on the last words.", "sourit")],
         [("Où est-elle ?", "ou"), ("Pourquoi ne pas la demander ?", "demander")]),
  "demander": N([L("odette", "La demander ! J'ai sonné trois fois. Trois fois on m'a dit que Monsieur ne recevait pas.", "agace", "colère blessée", "Wounded anger, rising, sharp.")], vers="ou"),
  "ou": N([L("odette", "Chez son frère. Clovis. Il a emporté les affaires d'Étienne le matin de l'enterrement, comme un voleur.", "triste", "rancune ancienne", "Old resentment, low and bitter.", "detourne_le_regard"),
           L("odette", "Ce soir il y a du monde chez lui. Personne ne remarquera une ombre de plus... si l'ombre est prudente.", "mefiant", "complice", "Conspiratorial, lowered voice.")],
          [("Et s'il y avait une raison ?", "raison"), ("Je vais la chercher.", "oui")]),
  "raison": N([L("odette", "Une raison ? Nous ne nous sommes pas parlé depuis l'enterrement. J'ai les miennes, il a les siennes.", "bougon", "sec", "Dry, final.", "croise_les_bras")], vers="oui"),
  "oui": N([L("odette", "Merci, cher. Le gardien est lent mais il entend bien. Et ne courez pas sur les planchers.", "chaleureux", "soulagement inquiet", "Relieved and worried, warm.", "hoche_la_tete")])}},
 "clovis": {"debut": "a", "noeuds": {
  "a": N([L("clovis", "Je vous entends respirer depuis le début. Sortez. Je n'ai plus la force d'appeler qui que ce soit.", "triste", "las, sans colère", "Exhausted, no anger left, quiet.")],
         [("C'est Odette qui m'envoie.", "odette"), ("Pourquoi l'écouter chaque soir ?", "soir")]),
  "soir": N([L("clovis", "Parce que c'est la dernière chose qu'il m'a demandée, et que je l'ai faite. Chaque soir il me le redemande. Chaque soir je dis oui.", "emu", "pénitence", "Penance, very slow, voice thick.")],
            [("C'est Odette qui m'envoie.", "odette")]),
  "odette": N([L("clovis", "Elle croit qu'il est mort en dormant. Qu'elle retourne la bande, et elle saura qu'il savait, pour nous... et que c'est ma main.", "trouble", "protecteur, angoissé", "Protective and anguished, hurried then breaking.")],
              [("C'est à elle de savoir. Donnez-la-moi.", "prendre"), ("Alors gardez-la. Je ne dirai rien de la face B.", "laisser"), ("Ce n'est pas à moi de le lui dire. C'est à vous.", "vous")]),
  "vous": N([L("clovis", "Moi ? La prison, à mon âge, ce n'est rien. C'est son visage que je ne veux pas voir.", "mefiant", "peur cachée", "Hidden fear, gruff.")],
            [("Peut-être. Mais elle l'aura entendu de vous.", "ensemble"), ("Alors donnez-la-moi.", "prendre"), ("Alors gardez-la.", "laisser")]),
  "prendre": N([L("clovis", "... Tenez. Rembobinez-la au début. Qu'elle commence au moins par la chanson.", "emu", "il se sépare de tout ce qui reste", "Giving up the last thing he has, trembling, tender.", "detourne_le_regard")], retenir=["voix_sur_la_bande.prendre"]),
  "laisser": N([L("clovis", "Merci. Dieu me pardonne, merci.", "emu", "soulagement honteux", "Ashamed relief, whispered.", "hoche_la_tete")], retenir=["voix_sur_la_bande.laisser"]),
  "ensemble": N([L("clovis", "Onze ans que je n'ai pas descendu cet escalier pour quelqu'un... Passez devant.", "trouble", "il rassemble son courage", "Gathering courage, deep breath, firm at the end.", "soupire")], retenir=["voix_sur_la_bande.ensemble"])}},
 "rendre": {"debut": "a", "noeuds": {
  "a": N([L("odette", "Vous l'avez. Mon Dieu, vous l'avez.", "emu", "souffle coupé", "Breathless, overwhelmed, almost crying.")],
         [("Il y a une face B. Elle n'est pas pour vous.", "prevenir"), ("Elle est à vous.", "rien")]),
  "prevenir": N([L("odette", "Pas pour moi ? Tout ce qu'il a laissé est pour moi.", "mefiant", "se raidit", "Stiffening, hurt.", "croise_les_bras")], vers="rien"),
  "rien": N([L("odette", "Laissez-moi l'écouter seule, voulez-vous ? Et... merci.", "chaleureux", "tremblante", "Trembling, grateful, soft.", "hoche_la_tete")])}},
 "vide": {"debut": "a", "noeuds": {
  "a": N([L("odette", "Vous revenez les mains vides.", "triste", "déception contenue", "Held-back disappointment, very low.")],
         [("Elle est chez Clovis. Il en a plus besoin que vous.", "verite"), ("Je ne l'ai pas trouvée.", "mensonge")]),
  "verite": N([L("odette", "Besoin... Clovis ? ... Alors il s'est passé quelque chose que je ne sais pas.", "trouble", "le doute s'installe", "Doubt creeping in, slow, long pauses."),
               L("odette", "Ne me dites rien. Pas ce soir.", "triste", "elle se protège", "Fragile, protecting herself.", "secoue_la_tete")], retenir=["voix_sur_la_bande.verite"]),
  "mensonge": N([L("odette", "Tant pis. Il la chantait mal, de toute façon.", "triste", "courage de façade", "Brave face, voice catching, a sad little laugh.", "sourit")], retenir=["voix_sur_la_bande.mensonge"])}},
}

h = collections.OrderedDict(
 titre="La voix sur la bande", ordre=2,
 resume="Odette veut récupérer la voix de son mari mort. La cassette est chez son beau-frère, qu'elle n'a pas revu depuis l'enterrement. Ce soir il y a bal.",
 niveau="garden", duree="10 à 15 minutes", genres=["roman noir", "infiltration"], debut="ouverture",
 depart={"a": U(14.5, -1.8), "cap": 180},
 decouverte={"a": ODETTE_BAL, "rayon": 520, "invite": "F  Une femme, à l'écart du bal", "presents": {"odette": {"a": ODETTE_BAL, "cap": 90, "anim": "idle_neutral_02"}}},
 masquer_rencontres=["cafe"],
 voix_off={"voix": "Narrateur : voix basse, posée, intime, un léger accent de La Nouvelle-Orléans.",
           "voix_en": "A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate voice, close to the microphone, unhurried, a hint of melancholy. Film voice-over, never like an announcer.", "graine": 110},
 noms={"odette": "Odette", "clovis": "Clovis", "ulysse": "Ulysse", "prosper": "Prosper", "guidry": "Mme Guidry", "etienne": "Étienne, sur la bande", "narrateur": ""},
 acteurs=acteurs, etapes=etapes, dialogues=dialogues)
json.dump(h, open(r"E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/voix_sur_la_bande/histoire.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
