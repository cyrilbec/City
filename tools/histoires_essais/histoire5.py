# « Signez ici » : suspense au Vieux Carré. Filature, infiltration, fuite à pied.
import sys
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
AZE = ("A seventy-five year old Creole widow from New Orleans, speaking French with a soft Creole accent. Elderly, dignified, slightly trembling female voice, precise diction.", 64)
THE = ("A forty-five year old swindler from New Orleans, speaking French with a smooth polished Southern accent. Mellow, velvety, slow male voice, low pitched, "
       "falsely kind, turning cold and hard when cornered. Film villain acting.", 71)
GUE = ("A thirty year old dock hand from Louisiana, speaking French with a heavy Cajun accent. Flat, nasal, bored male voice, low pitched, talks out of the side of his mouth.", 88)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, tense, intimate male voice, close to the microphone, unhurried.", 7)

acteurs = {
 "azema": personne("Female_Adult_02", "F", "Mme Azéma Trahan", "Veuve créole âgée : digne, précise, un tremblement.", *AZE),
 "theriot": personne("Business_Male_02", "M", "Maître Thériot", "Escroc : voix de velours, lente, grave, qui devient sèche.", *THE),
 "guetteur": personne("Male_Adult_10", "M", "Bouki", "Homme de main : traînante, nasale, ennuyée, très cadienne.", *GUE),
 "table": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [80, 80, 3], "p": [0, 0, 74], "couleur": [0.07, 0.04, 0.02]},
    {"forme": "Cylinder", "taille": [8, 8, 72], "p": [0, 0, 36], "couleur": [0.02, 0.02, 0.02]},
    {"forme": "Cylinder", "taille": [46, 46, 3], "p": [0, 0, 2], "couleur": [0.02, 0.02, 0.02]},
    {"forme": "Cylinder", "taille": [7, 7, 14], "p": [20, -22, 83], "couleur": [0.45, 0.28, 0.1]},
    {"genre_piece": "lampe", "p": [0, 0, 130], "candelas": 4, "rayon": 300}]},
 "sacoche": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [12, 38, 26], "p": [0, 0, 13], "couleur": [0.09, 0.028, 0.01]},
    {"forme": "Cube", "taille": [13, 39, 6], "p": [0, 0, 26], "couleur": [0.05, 0.015, 0.006]},
    {"forme": "Cube", "taille": [2, 6, 5], "p": [7, 0, 22], "couleur": [0.5, 0.36, 0.08]}]},
 "caisses": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [60, 70, 55], "p": [0, 0, 28], "couleur": [0.13, 0.07, 0.025]},
    {"forme": "Cube", "taille": [55, 62, 50], "p": [2, 6, 82], "rot": [0, 14, 0], "couleur": [0.1, 0.055, 0.02]},
    {"forme": "Cube", "taille": [50, 60, 45], "p": [0, -72, 23], "rot": [0, -8, 0], "couleur": [0.12, 0.065, 0.025]}]},
}
ASSIS = "sit_chair_idle_neutral_01"
AZEMA = U(24, -224.2); RUE = -90
THE0 = U(24, -222.4)
route = [U(x, y) for x, y in [(24, -222.4), (24, -219), (32, -218.9), (40, -218.8), (52, -218.8), (57, -214), (57.3, -200), (57.3, -160), (57.3, -121), (52, -112), (42, -112), (32, -112.5)]]
TAB = U(26, -115.6); CHAISE = U(26.95, -115.6); SAC = U(25.82, -115.6, 98)
CAISSE1 = U(13, -116.2); CAISSE2 = U(20.5, -115.4)
bureau = {"table": {"a": TAB, "cap": 0}, "theriot": {"a": CHAISE, "cap": 0, "anim": ASSIS}, "sacoche": {"a": SAC, "cap": 0},
          "caisses": {"a": CAISSE1, "cap": 0}, "guetteur": {"a": U(33, -112.6), "cap": 180, "anim": "idle_waiting_01"}}

H.E("ouverture", type="cinema", nom="ouverture", titre="Signez ici", sous_titre="Une histoire à suspense du Vieux Carré", duree_titre=5.5,
    moment="soir", joueur=U(20, -217), cap=110,
    presents={"azema": {"a": AZEMA, "cap": RUE, "anim": "idle_neutral_02"}, "theriot": {"a": U(24.3, -223.1), "cap": 100, "anim": "gestic_talk_relaxed_02"}},
    plans=[
     {"duree": 9, "de": U(38, -205, 700), "vers": U(31, -215, 320), "regarde": U(20, -226, 500), "regarde_fin": ["azema", 0, 0, 120], "champ": 55, "champ_fin": 40,
      "actions": [Dit(1.5, "Mme Azéma Trahan a reçu un monsieur très poli, avec des papiers. Il avait déjà rendu visite à son frère.", 6.0, jeu="voix basse, tendue", tts="Low tense storytelling, a thriller opening.")]},
     {"duree": 8, "de": ["azema", 190, 150, 165], "vers": ["azema", 140, 110, 160], "regarde": ["azema", 30, -20, 145], "champ": 34, "fondu": True, "lumiere": 5,
      "actions": [A(0.0, "theriot", tourne="azema"), A(0.0, "azema", tourne="theriot"),
                  Dit(0.6, "Huit heures, chère madame. Une petite signature, et les dettes de votre frère s'endorment avec lui.", 6.2, qui="theriot", jeu="velours", tts="Velvety, falsely kind, slow.")]},
     {"duree": 7, "de": ["azema", 220, -70, 170], "vers": ["azema", 170, -55, 166], "regarde": ["azema", 0, 0, 148], "champ": 30, "flou": 2.2, "lumiere": 6,
      "actions": [A(0.0, "theriot", va=route[1:3], vitesse=75), A(1.2, "azema", regarde="joueur"), A(1.2, "azema", tourne="joueur"),
                  Dit(2.0, "Vous... vous retrouvez les choses, n'est-ce pas ? Retrouvez-moi la vérité, avant huit heures.", 4.8, qui="azema", jeu="digne, qui tremble", tts="Dignified, holding herself together, trembling.")]},
    ], suite="azema")

H.E("azema", type="parler", base="ouverture", objectif="Parlez à Mme Trahan", qui="azema", dialogue="azema", lumiere=6,
    presents={"theriot": {"a": U(34, -218.9), "cap": 0, "anim": "regarde_telephone"}}, suite="filature")

H.E("filature", type="filer", base="azema", objectif="Suivez Maître Thériot sans vous faire voir", qui="theriot", chemin=route[2:], vitesse=105, trop_pres=420, trop_loin=2900, portee=1400,
    essai_ecart=1100, vu_texte="Il s'est retourné sur vous. « On se connaît ? » Recommencez.", echec_texte="Maître Thériot s'est évanoui dans la foule.", echec="filature", reprise=U(24, -219) + [0],
    presents={"theriot": {"a": route[2], "cap": 0}},
    pauses=[{"i": 2, "duree": 3.4, "regard": True, "actions": [Dit(0.0, "Il s'arrête. Il n'est pas tranquille, ce monsieur.", 2.8, jeu="chuchoté", tts="Tense whisper.")]},
            {"i": 5, "duree": 3.4, "regard": True},
            {"i": 7, "duree": 3.2, "regard": True}],
    suite="complot")

H.E("complot", type="cinema", nom="complot", cacher_joueur=True, joueur=U(9, -112), cap=0,
    presents={"theriot": {"a": U(31.2, -112.6), "cap": 0, "anim": "idle_neutral_02"}, "guetteur": {"a": U(32.6, -112.6), "cap": 180, "anim": "idle_waiting_01"},
              "table": {"a": TAB, "cap": 0}, "sacoche": {"a": SAC, "cap": 0}, "caisses": {"a": CAISSE1, "cap": 0}},
    plans=[
     {"duree": 8, "de": ["theriot", -40, 330, 165], "vers": ["theriot", 0, 260, 160], "regarde": ["theriot", 70, 0, 125], "champ": 34, "lumiere": 5,
      "actions": [Dit(0.6, "La vieille signe à huit heures. Son frère devait signer en avril. Il a préféré discuter, au bord du quai.", 6.0, qui="theriot", jeu="à voix basse, froid", tts="Cold low voice, the mask is off.")]},
     {"duree": 8, "de": ["guetteur", 180, 90, 162], "vers": ["guetteur", 140, 70, 160], "regarde": ["guetteur", 0, 0, 150], "champ": 30, "flou": 2.0, "fondu": True, "lumiere": 5,
      "actions": [Dit(0.4, "Discuter... Il est resté dans l'eau, patron. Et le sceau, je l'ai fait avec un fond de bouteille.", 6.0, qui="guetteur", jeu="ennuyé, nasillard", tts="Bored nasal drawl.")]},
     {"duree": 6, "de": ["sacoche", -230, 170, 90], "vers": ["sacoche", -150, 110, 70], "regarde": ["sacoche", 0, 0, 10], "champ": 34, "fondu": True, "lumiere": 4,
      "actions": [A(0.0, "theriot", place=CHAISE, cap=0), A(0.0, "theriot", anim=ASSIS), A(0.0, "guetteur", place=U(33, -112.6), cap=180),
                  Dit(0.8, "La sacoche. Tout est dans la sacoche.", 3.2, jeu="suspendu", tts="Quiet and suspended.")]},
    ], suite="bureau")

H.E("bureau", type="infiltrer", base="complot", objectif="Approchez la sacoche sans être vu", but=U(24.6, -115.6), rayon=130,
    presents=bureau,
    consigne="C ou Ctrl (manette : B) : s'accroupir. Marchez : courir s'entend. Restez dans son dos.",
    gardes=[
     {"qui": "guetteur", "ronde": [U(33, -112.6), U(19, -112.4)], "vitesse": 60, "champ": 85, "portee": 700, "ouie": 0.7,
      "pauses": [{"i": 0, "duree": 7, "cap": 0, "anim": "idle_look_around_02"},
                 {"i": 1, "duree": 4, "cap": 180, "anim": "idle_waiting_01", "dit": "Huit heures, huit heures... j'ai faim, moi.", "jeu_tts": "Bored grumbling."}],
      "doute": "Hé ?", "doute_jeu_tts": "Sharp grunt.", "pris": "Patron ! Y a une fouine !", "pris_jeu_tts": "Loud nasal shout."},
     {"qui": "theriot", "ronde": [CHAISE], "vitesse": 0, "champ": 100, "portee": 450, "ouie": 0.45,
      "doute": "Qui est là ?", "doute_jeu_tts": "Sharp, suspicious.", "pris": "Tiens, tiens. La curiosité, ça se paie.", "pris_jeu_tts": "Silky menace."},
    ],
    cachettes=[{"a": U(14.2, -116.2), "rayon": 90}, {"a": U(20, -111.9), "rayon": 100}],
    diversions=[{"a": U(12.4, -115.2), "invite": "F  Faire tomber une caisse", "garde": "guetteur", "va": [U(14, -113.5)], "duree": 7,
                 "dit": "Encore ces chats...", "jeu_tts": "Annoyed mutter.", "son": "/Game/Sons/porte_bois_0"}],
    essai=[{"a": U(10, -115), "debout": True}, {"a": U(14.2, -116.2)}, {"a": U(20.2, -117), "guette": True}, {"a": U(23, -116.6), "guette": True}, {"a": U(24.8, -115.8), "guette": True}],
    echec="bureau", reprise=U(9, -112) + [0], echec_texte="« Circulez ! » Vous faites le tour du pâté de maisons. Recommencez.",
    suite="papiers")

H.E("papiers", type="examiner", base="bureau", objectif="Ouvrez la sacoche",
    objets=[{"a": "sacoche", "invite": "F  Ouvrir la sacoche", "distance": 200, "image": "acte.png", "titre": "Des actes très officiels",
             "texte": "Trois « reconnaissances de dette », trois noms de veuves, le même sceau baveux. Un billet pour Mobile. Et une montre d'homme arrêtée à onze heures dix.", "retenir": "signez_ici.preuves"}],
    suite="surpris")

H.E("surpris", base="papiers", type="cinema", nom="surpris", cacher_joueur=True, presents={},
    plans=[
     {"duree": 5.5, "de": ["theriot", 190, -80, 130], "vers": ["theriot", 150, -60, 135], "regarde": ["theriot", 0, 0, 115], "champ": 34, "flou": 2.0, "lumiere": 6,
      "actions": [A(0.3, "theriot", tourne="joueur"), A(0.3, "theriot", regarde="joueur"), A(0.6, "theriot", anim="idle_neutral_01"),
                  Dit(1.0, "Hé ! Posez ça. POSEZ ÇA ! Bouki !", 4.0, qui="theriot", jeu="le velours se déchire", tts="Sudden furious shout, the velvet voice tears.")]},
    ], suite="fuite")

H.E("fuite", type="fuir", base="surpris", objectif="Courez prévenir Mme Trahan !", qui="theriot", vers=U(24, -222), rayon=420, vitesse=330, avance=2.2,
    echec_texte="Il vous arrache la sacoche. Recommencez.", echec="fuite", reprise=U(23.5, -115) + [180],
    presents={"azema": {"a": AZEMA, "cap": RUE, "anim": "idle_waiting_01"}, "guetteur": {"a": U(33, -112.6), "cap": 180}}, suite="face")

H.E("face", type="parler", objectif="Montrez les actes. Faites-lui face.", qui="theriot", dialogue="face", lumiere=7,
    presents={"azema": {"a": AZEMA, "cap": RUE, "anim": "idle_waiting_01"}, "theriot": {"a": U(24.2, -220.4), "cap": 90, "anim": "essuie_front"}},
    suite=[{"si": ["signez_ici.public"], "vers": "fin_public"}, {"vers": "fin_discret"}])

FACE = {"azema": {"a": AZEMA, "cap": RUE, "anim": "idle_neutral_02"}, "theriot": {"a": U(24.2, -222.0), "cap": 90, "anim": "idle_neutral_01"}}
H.E("fin_public", type="cinema", nom="fin_public", cacher_joueur=True, presents=FACE,
    plans=[
     {"duree": 8, "de": ["azema", 330, 190, 170], "vers": ["azema", 260, 140, 165], "regarde": ["azema", 60, 0, 130], "champ": 36, "lumiere": 6,
      "actions": [A(0.3, "azema", anim="montre_du_doigt", duree=3.5), Dit(0.8, "Regardez-le bien ! Il a noyé mon frère, et il venait me prendre sa maison !", 6.0, qui="azema", jeu="la voix enfin forte", tts="Her voice finally strong and ringing, indignant.")]},
     {"duree": 8, "de": ["theriot", 200, -90, 168], "vers": ["theriot", 160, -70, 164], "regarde": ["theriot", 0, 0, 150], "champ": 30, "flou": 2.0, "fondu": True, "lumiere": 6,
      "actions": [A(0.5, "theriot", anim="essuie_front", duree=4), Dit(1.0, "Messieurs... un malentendu... Ne me touchez pas. Ne me touchez pas !", 4.5, qui="theriot", jeu="s'effondre", tts="Crumbling, stammering, the polish gone.")]},
     {"duree": 8, "de": U(31, -213, 320), "vers": U(37, -207, 520), "regarde": ["azema", 0, 0, 90], "champ": 44, "fondu": True,
      "actions": [Dit(1.0, "La place se referma sur lui. Il fallut l'en arracher. Il ne parla plus jamais aussi bien.", 5.5, jeu="posé, satisfait", tts="Satisfied, calm.")]},
    ], suite="fini_public")
H.E("fin_discret", type="cinema", nom="fin_discret", cacher_joueur=True, presents=FACE,
    plans=[
     {"duree": 8, "de": ["theriot", 210, 90, 168], "vers": ["theriot", 170, 70, 164], "regarde": ["theriot", 0, 0, 148], "champ": 32, "flou": 2.0, "lumiere": 6,
      "actions": [Dit(1.0, "C'est écrit. L'eau, le quai, l'heure. Tout. Vous aviez dit une heure.", 6.0, qui="theriot", jeu="bas, honteux", tts="Low, ashamed, tired, honest for once.")]},
     {"duree": 7, "de": ["azema", 190, -90, 162], "vers": ["azema", 160, -75, 158], "regarde": ["azema", 0, 0, 148], "champ": 30, "flou": 2.2, "fondu": True, "lumiere": 6,
      "actions": [A(0.0, "theriot", va=[U(32, -219.2), U(46, -218.8)], vitesse=75), Dit(1.5, "Une heure, monsieur. Après, je donne ce papier. Si je ne l'oublie pas dans mon sac.", 4.5, qui="azema", jeu="sévère et douce", tts="Stern and gentle at once.")]},
     {"duree": 8, "de": U(20, -214, 260), "vers": U(16, -210, 420), "regarde": ["theriot", 0, 0, 110], "champ": 40, "fondu": True,
      "actions": [Dit(1.0, "À neuf heures, elle n'avait toujours pas porté la lettre.", 4.5, jeu="apaisé", tts="Peaceful, slow.")]},
    ], suite="fini_discret")

H.E("fini_public", type="fin", titre="Devant tout le monde", texte="La maison est sauvée. Un homme est à l'hôpital. Mme Trahan n'a pas dormi cette nuit-là.", fin="public")
H.E("fini_discret", type="fin", titre="Une heure d'avance", texte="Les aveux sont dans le sac de Mme Trahan. Elle vous a demandé de ne pas lui demander s'ils en sortiront.", fin="discret")

H.D("azema",
 a=N([L("azema", "On a repêché mon frère en avril. La police dit qu'il avait bu. Mon frère ne buvait pas. Il ne devait rien.", "trouble", "précise, blessée", "croise_les_bras", "Precise and hurt, dignified.")],
     choix=[("Vous avez vu les papiers ?", "papiers"), ("Ne signez pas, tout simplement.", "non")]),
 non=N([L("azema", "Et s'ils disent vrai ? Ma mère m'a appris à payer ce que les miens doivent.", "emu", "le doute", "detourne_le_regard", "Torn and anxious.")], vers="suivre"),
 papiers=N([L("azema", "Un sceau, des rubans... Mes yeux ne sont plus bons. Il les garde dans sa sacoche et ne la lâche jamais.", "neutre", "méthodique", "", "Methodical, slightly trembling.")], vers="suivre"),
 suivre=N([L("azema", "Il est parti par la rue de Chartres. Faites vite : à huit heures, je signe.", "presse", "pressante, sans se plaindre", "montre_du_doigt", "Urgent but composed.")]))

H.D("face",
 a=N([L("theriot", "Rendez-moi cette sacoche. Vous n'avez aucune idée de ce que vous tenez.", "agace", "menace polie, essoufflé", "", "Out of breath, polite menace.")],
     choix=[("Je tiens aussi la montre de son frère.", "cerne"), ("Onze heures dix. Vous y étiez ?", "cerne")]),
 cerne=N([L("theriot", "... Il voulait appeler la police. Je lui ai tenu la tête trop longtemps. L'eau a fait le reste.", "trouble", "le masque tombe", "detourne_le_regard", "The mask drops, quiet and weary.")],
         choix=[("La place entière va le savoir.", "public"), ("Écrivez tout, signez, et elle vous laisse une heure.", "discret")]),
 public=N([L("theriot", "Pas devant eux... Madame ! Madame, attendez !", "presse", "panique", "", "Panic rising.")], retenir=["signez_ici.public"]),
 discret=N([L("theriot", "... Une heure. D'accord. Donnez-moi la plume.", "triste", "défait", "hoche_la_tete", "Defeated, barely audible.")], retenir=["signez_ici.discret"]))

H.ecrit("signez_ici", titre="Signez ici", ordre=5,
    resume="Un monsieur très poli réclame à une vieille dame les dettes de son frère noyé. Elle signe à huit heures. Voyez d'abord ce que contient sa sacoche.",
    niveau="ville", duree="10 à 12 minutes", genres=["roman noir", "filature", "infiltration", "fuite"], debut="ouverture",
    depart={"a": U(16, -216), "cap": 110},
    decouverte={"a": AZEMA, "rayon": 650, "invite": "F  Une vieille dame relit un papier sans le comprendre",
                "presents": {"azema": {"a": AZEMA, "cap": RUE, "anim": "idle_neutral_02"}}},
    masquer_rencontres=["chien", "danse"],
    noms={"azema": "Mme Trahan", "theriot": "Maître Thériot", "guetteur": "Bouki", "narrateur": ""},
    voix_off={"voix": "Narrateur : voix basse, tendue.", "voix_en": OFF[0], "graine": OFF[1]},
    acteurs=acteurs)

# le faux acte
from PIL import Image, ImageDraw, ImageFont
import random, math
def fonte(n, t): return ImageFont.truetype("C:/Windows/Fonts/" + n, t)
r = random.Random(12)
w, h = 700, 820
im = Image.new("RGB", (w, h), (224, 210, 176)); px = im.load()
for y in range(h):
    for x in range(w):
        v = r.randint(-8, 8); a, b, c = px[x, y]; px[x, y] = (a + v, b + v, c + v)
d = ImageDraw.Draw(im)
d.rectangle((26, 26, w - 26, h - 26), outline=(90, 62, 36), width=3)
def centre(y, t, f, c): d.text(((w - d.textlength(t, font=f)) / 2, y), t, font=f, fill=c)
centre(60, "RECONNAISSANCE DE DETTE", fonte("georgiab.ttf", 38), (46, 30, 18))
centre(115, "Étude de Maître L. Thériot, notaire", fonte("georgiai.ttf", 26), (70, 48, 30))
d.line((80, 165, w - 80, 165), fill=(90, 62, 36), width=2)
for i, t in enumerate(["Je soussigné, feu M. Trahan,", "reconnais devoir la somme de", "quatre mille dollars,", "payable sur ma maison,", "par ma sœur, Mme Azéma Trahan."]):
    d.text((80, 205 + i * 62), t, font=fonte("Inkfree.ttf", 36), fill=(28, 40, 88))
d.text((80, 560), "Signature du défunt :", font=fonte("georgia.ttf", 24), fill=(70, 48, 30))
d.text((360, 550), "Trahan", font=fonte("Inkfree.ttf", 44), fill=(28, 40, 88))
d.text((80, 690), "Signez ici :", font=fonte("georgiab.ttf", 30), fill=(120, 34, 28))
d.line((250, 724, w - 80, 724), fill=(120, 34, 28), width=3)
# le sceau baveux : un fond de bouteille
for k in range(3):
    d.ellipse((470 + k * 5 - 4, 590 - k * 3, 610 + k * 5 - 4, 730 - k * 3), outline=(150 - k * 18, 36, 30), width=6 - k)
for k in range(12):
    a = k * math.pi / 6
    d.ellipse((540 + 40 * math.cos(a) - 7, 660 + 40 * math.sin(a) - 7, 540 + 40 * math.cos(a) + 7, 660 + 40 * math.sin(a) + 7), fill=(150, 36, 30))
im.rotate(1.8, resample=Image.BICUBIC, fillcolor=(30, 24, 20), expand=True).save("E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/signez_ici/images/acte.png")
