# « Les cartes de Philomène » : comédie noire, place Jackson.
import sys
sys.path.insert(0, r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h")
from commun import *
H = Histoire()
PHI = ("A very old woman, fortune teller from New Orleans, speaking French with a Creole lilt. Cracked, thin, theatrical female voice, sing-song, "
       "whispering then suddenly loud. Strong character acting, mysterious and comic.", 32)
TEE = ("A huge middle-aged night guard speaking French with a heavy slow Cajun drawl. Extremely deep gravelly bass male voice, low pitched, gruff but simple and friendly, "
       "mumbling to himself. Strong character acting, comic.", 33)
MAR = ("A forty year old praline seller from New Orleans, speaking French with a soft Creole accent. Warm, round, lively female voice with a smile in it.", 52)
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Calm, amused, intimate male voice, low pitched, close to the microphone.", 7)

acteurs = {
 "philomene": personne("Female_Party_02", "F", "Mme Philomène", "Très vieille cartomancienne : voix fêlée, chantante, qui chuchote puis clame.", *PHI),
 "teeboy": personne("Male_Adult_13", "M", "Tee-Boy", "Gardien énorme et timide : basse très grave, lente, cadienne ; marmonne.", *TEE, taille=1.08),
 "marguerite": personne("Female_Adult_01", "F", "Mlle Marguerite", "Marchande de pralines : chaude, ronde, rieuse.", *MAR),
 "minuit": {"genre": "bete", "espece": "chat", "robe": "noir", "nom": "Minuit"},
 "table": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [92, 92, 3], "p": [0, 0, 76], "couleur": [0.05, 0.008, 0.09]},
    {"forme": "Cylinder", "taille": [84, 84, 74], "p": [0, 0, 38], "couleur": [0.035, 0.004, 0.07]},
    {"forme": "Cube", "taille": [17, 11, 1], "p": [18, -16, 78], "rot": [0, 12, 0], "couleur": [0.75, 0.68, 0.5]},
    {"forme": "Cube", "taille": [17, 11, 1], "p": [22, 2, 78], "rot": [0, -4, 0], "couleur": [0.75, 0.68, 0.5]},
    {"forme": "Cube", "taille": [17, 11, 1], "p": [17, 20, 78], "rot": [0, -17, 0], "couleur": [0.55, 0.08, 0.06]},
    {"forme": "Sphere", "taille": [17, 17, 17], "p": [-14, 0, 87], "couleur": [0.25, 0.45, 0.75]},
    {"mesh": "/Game/Magie/SM_ombrelle1", "p": [-62, 38, 0]},
    {"texte": "L'AVENIR 20 $", "corps_lettres": 11, "p": [47, 0, 58], "couleur": [1.0, 0.75, 0.3]},
    {"genre_piece": "lampe", "p": [-10, 0, 108], "candelas": 2.5, "rayon": 220, "couleur": [0.75, 0.55, 1.0]}]},
 "etal": {"genre": "decor", "pieces": [
    {"forme": "Cube", "taille": [66, 150, 82], "p": [0, 0, 41], "couleur": [0.12, 0.05, 0.02]},
    {"forme": "Cube", "taille": [74, 160, 4], "p": [0, 0, 84], "couleur": [0.6, 0.25, 0.3]},
    {"forme": "Cylinder", "taille": [24, 24, 4], "p": [10, -45, 88], "couleur": [0.25, 0.11, 0.035]},
    {"forme": "Cylinder", "taille": [24, 24, 4], "p": [10, -12, 88], "couleur": [0.3, 0.13, 0.04]},
    {"forme": "Cylinder", "taille": [24, 24, 4], "p": [10, 21, 88], "couleur": [0.22, 0.09, 0.03]},
    {"forme": "Cylinder", "taille": [24, 24, 4], "p": [10, 52, 88], "couleur": [0.28, 0.12, 0.04]},
    {"texte": "PRALINES", "corps_lettres": 20, "p": [35, 0, 55], "couleur": [1.0, 0.85, 0.55]}]},
 "bouquet": {"genre": "decor", "pieces": [
    {"forme": "Cylinder", "taille": [3, 3, 26], "p": [0, 0, 6], "couleur": [0.02, 0.1, 0.02]},
    {"forme": "Sphere", "taille": [9, 9, 9], "p": [0, 0, 22], "couleur": [0.7, 0.03, 0.08]},
    {"forme": "Sphere", "taille": [8, 8, 8], "p": [6, 4, 19], "couleur": [0.85, 0.6, 0.05]},
    {"forme": "Sphere", "taille": [8, 8, 8], "p": [-5, 5, 19], "couleur": [0.8, 0.75, 0.7]},
    {"forme": "Sphere", "taille": [8, 8, 8], "p": [-3, -6, 20], "couleur": [0.6, 0.1, 0.5]},
    {"forme": "Sphere", "taille": [7, 7, 7], "p": [5, -5, 18], "couleur": [0.9, 0.3, 0.1]}]},
}
ASSIS = "sit_chair_idle_neutral_01"
TABLE = U(6, -224.3); PHIL = U(6, -225.15); TEE0 = U(7.4, -223.0); ETAL = U(-21, -224.9); MARG = U(-21, -224.15)
BOUQ = U(6.25, -224.0, 100)
RUE = -90          # face à la rue (+y du plan)
stand = {"table": {"a": TABLE, "cap": RUE}, "philomene": {"a": PHIL, "cap": RUE, "anim": "discussion"},
         "etal": {"a": ETAL, "cap": RUE}, "marguerite": {"a": MARG, "cap": RUE, "anim": "idle_neutral_02"}}
ronde = [U(x, y) for x, y in [(7.4, -223), (5, -219.6), (0, -219), (-8, -219), (-15, -219.3), (-15, -223.6), (-19.8, -223.8)]]
fuite = [U(x, y) for x, y in [(4.6, -223.4), (0, -220), (-12, -218.8), (-24, -218.6), (-34, -218.5), (-43, -215), (-46.8, -208), (-47, -190), (-47, -176)]]

H.E("ouverture", type="cinema", nom="ouverture", titre="Les cartes de Philomène", sous_titre="Une comédie de la place Jackson", duree_titre=5.5,
    moment="jour", joueur=U(10, -217.5), cap=130,
    presents=dict(stand, teeboy={"a": U(12, -221.5), "cap": 170, "anim": "idle_neutral_01"}, minuit={"a": U(4.9, -224.6), "cap": RUE, "anim": "assis"}),
    plans=[
     {"duree": 9, "de": U(24, -216.5, 700), "vers": U(15, -219, 330), "regarde": U(2, -228, 600), "regarde_fin": ["table", 0, 0, 100], "champ": 55, "champ_fin": 40,
      "actions": [Dit(1.5, "À La Nouvelle-Orléans, on achète l'avenir pour vingt dollars. Il arrive qu'on tienne à se le faire livrer.", 6.0, jeu="amusé, sec", tts="Dry, darkly amused storyteller."),
                  A(3.0, "teeboy", va=[TEE0], vitesse=70)]},
     {"duree": 7, "de": ["philomene", 300, -150, 172], "vers": ["philomene", 255, -125, 166], "regarde": ["philomene", 0, 0, 138], "champ": 34, "fondu": True,
      "actions": [A(0.0, "teeboy", tourne="philomene"), A(0.0, "teeboy", regarde="philomene"), A(0.0, "philomene", regarde="teeboy"),
                  Dit(0.8, "Je vois... je vois... Avant la nuit, un HOMME tombera, et celle que vous aimez sera libre !", 5.4, qui="philomene", jeu="théâtrale, chuchote puis clame", tts="Theatrical prophecy: whispering, then suddenly shouting the word man.", geste="montre_du_doigt")]},
     {"duree": 6, "de": ["teeboy", 210, 70, 175], "vers": ["teeboy", 165, 55, 173], "regarde": ["teeboy", 0, 0, 165], "champ": 28, "flou": 2.2,
      "actions": [Dit(0.6, "Tombera... comment ? ... C'est à moi de le pousser, c'est ça ?", 4.8, qui="teeboy", jeu="lent, terriblement sérieux", tts="Very slow, deadly serious mumbling, asking for instructions.")]},
    ], suite="philomene")

H.E("philomene", type="parler", base="ouverture", objectif="Parlez à Mme Philomène", qui="philomene", dialogue="philomene",
    presents={"teeboy": {"a": ronde[0], "cap": 180, "anim": "idle_waiting_01"}}, suite="ronde")

H.E("ronde", base="philomene", type="filer", objectif="Suivez Tee-Boy sans qu'il s'en doute", qui="teeboy", chemin=ronde, vitesse=78, trop_pres=330, trop_loin=2600, portee=1100,
    essai_ecart=800, vu_texte="« Hé là, on me suit ? » Recommencez.", echec="ronde", reprise=U(10, -221) + [180],
    presents={"teeboy": {"a": ronde[0], "cap": 180}},
    pauses=[{"i": 2, "duree": 3.4, "anim": "idle_look_around_02", "regard": True,
             "actions": [Dit(0.0, "Personne ? ... Personne.", 2.6, qui="teeboy", jeu="à lui-même", tts="Muttering to himself, very low.")]},
            {"i": 4, "duree": 4.0, "anim": "essuie_front", "actions": [Dit(0.2, "Il rentre à sept heures. Le quai est glissant. C'est pas pousser, ça. C'est aider.", 3.6, qui="teeboy", jeu="répète, terrorisé", tts="Rehearsing an excuse under his breath, terrified, mumbling.")]}],
    suite="pralines")

H.E("pralines", base="ronde", type="cinema", nom="pralines", cacher_joueur=True, presents={"teeboy": {"a": U(-19.8, -223.6), "vers": "marguerite"}},
    plans=[
     {"duree": 8, "de": ["marguerite", 330, 190, 165], "vers": ["marguerite", 260, 140, 160], "regarde": ["marguerite", 40, 0, 120], "champ": 36,
      "actions": [A(0.0, "teeboy", tourne="marguerite"), A(0.0, "teeboy", regarde="marguerite"), A(0.2, "marguerite", regarde="teeboy"),
                  Dit(0.8, "Trois, comme d'habitude, Tee-Boy ?", 3.0, qui="marguerite", jeu="souriante", tts="Bright, warm, teasing."),
                  Dit(4.2, "Votre mari... il rentre à quelle heure, ce soir ?", 3.0, qui="teeboy", jeu="bafouille", tts="Stammering, too casual to be innocent, very low.")]},
     {"duree": 7, "de": ["marguerite", 200, -90, 162], "vers": ["marguerite", 170, -75, 160], "regarde": ["marguerite", 0, 0, 152], "champ": 28, "flou": 2.0, "fondu": True,
      "actions": [A(0.0, "teeboy", va=[U(-14, -220.5), U(-9, -219.5)], vitesse=130), A(2.0, "marguerite", regarde="teeboy"),
                  Dit(2.2, "Elle avait beaucoup de fond de teint sur la joue gauche. Il a vu. Vous aussi.", 3.8, jeu="sombre, posé", tts="Low and grave.")]},
    ], suite="marguerite")

H.E("marguerite", base="pralines", presents={"teeboy": {"a": U(-9, -219.5), "vers": "marguerite"}}, type="parler", objectif="Faites parler Mlle Marguerite", qui="marguerite", dialogue="marguerite", suite="bouquet")

H.E("bouquet", base="marguerite", type="prendre", objectif="Prenez les fleurs sur la table de Philomène", objet="bouquet", invite="F  Prendre les fleurs", distance=230,
    presents={"bouquet": {"a": BOUQ}, "teeboy": {"a": U(-37, -218), "cap": 0, "anim": "idle_waiting_01"}, "minuit": {"a": U(4.6, -223.4), "cap": 180, "anim": "debout"}},
    suite="chat")

H.E("chat", base="bouquet", type="cinema", nom="chat", cacher_joueur=True,
    presents={"minuit": {"a": U(4.6, -223.4), "cap": 180, "anim": "debout"}},
    plans=[
     {"duree": 6, "de": ["minuit", 190, -110, 70], "vers": ["minuit", 160, -90, 62], "regarde": ["minuit", 0, 0, 30], "champ": 36,
      "actions": [Dit(0.5, "Ma carte ! La Mort ! Ce chat de malheur emporte la Mort ! S'il la lui montre, c'est fini !", 4.6, qui="philomene", jeu="hurle, outrée", tts="Outraged screaming, comic."),
                  {"t": 0.3, "son": "/Game/Sons/chat_miaule_0", "a": "minuit", "volume": 1.0}]},
     {"duree": 4.5, "de": ["minuit", 260, 140, 120], "vers": ["minuit", 260, 140, 110], "regarde": ["minuit", 0, 0, 25], "champ": 42,
      "actions": [A(0.6, "minuit", va=fuite[1:3], vitesse=330)]},
    ], suite="course")

H.E("course", base="chat", type="poursuivre", objectif="Rattrapez Minuit !", qui="minuit", chemin=fuite, vitesse=400, rattraper=190, perdu=4200, au_moins=4200,
    echec_texte="Minuit s'est volatilisé. Comme tout bon chat noir.", echec="course", reprise=U(6, -221) + [180],
    presents={"minuit": {"a": fuite[0], "cap": 180}},
    suite="teeboy")

H.E("teeboy", base="course", type="parler", objectif="La carte est là, devant Tee-Boy. Parlez-lui.", qui="teeboy", dialogue="teeboy",
    presents={"teeboy": {"a": U(-40, -217.4), "cap": 180, "anim": "idle_neutral_02"}, "minuit": {"garder": True, "a": fuite[5], "anim": "assis"}},
    suite=[{"si": ["les_cartes.verite"], "vers": "fin_verite"}, {"vers": "fin_ruse"}])

AU_STAND = dict(stand, teeboy={"a": U(-19.5, -223.3), "vers": "marguerite", "anim": "idle_neutral_01"}, minuit={"a": U(-21.9, -223.0), "cap": RUE, "anim": "assis"},
                bouquet={"main": "teeboy"})
H.E("fin_verite", type="cinema", nom="fin_verite", cacher_joueur=True, moment="soir", presents=AU_STAND,
    plans=[
     {"duree": 9, "de": ["marguerite", 340, 200, 165], "vers": ["marguerite", 250, 140, 158], "regarde": ["marguerite", 40, 10, 125], "champ": 36, "lumiere": 5,
      "actions": [A(0.0, "teeboy", tourne="marguerite"), A(0.0, "teeboy", regarde="marguerite"), A(0.0, "marguerite", regarde="teeboy"),
                  Dit(1.0, "Mademoiselle. J'ai failli faire une chose grave. À la place j'apporte des fleurs. Venez au commissariat. Après, où vous voulez.", 6.0, qui="teeboy", jeu="d'une traite, les yeux fermés", tts="All in one breath, terribly shy, very deep and slow at first then rushing.")]},
     {"duree": 8, "de": ["marguerite", 190, -95, 162], "vers": ["marguerite", 160, -80, 158], "regarde": ["marguerite", 0, 0, 150], "champ": 28, "flou": 2.0, "fondu": True, "lumiere": 6,
      "actions": [A(0.5, "marguerite", anim="gestic_laugh_low", duree=2.5), Dit(1.0, "Il m'emmène chez les flics avec des fleurs. ... Oui. Donnez-moi votre bras.", 5.5, qui="marguerite", jeu="éclate de rire, attendrie", tts="Bursting into warm laughter, touched.")]},
     {"duree": 8, "de": U(-14, -214, 300), "vers": U(-9, -208, 480), "regarde": ["marguerite", 0, 0, 90], "champ": 42, "fondu": True,
      "actions": [Dit(1.0, "Un homme tomba, en effet : trois ans ferme. Philomène augmenta ses tarifs.", 5.5, jeu="amusé, tendre", tts="Amused and tender.")]},
    ], suite="fini_verite")
H.E("fin_ruse", type="cinema", nom="fin_ruse", cacher_joueur=True, moment="soir", presents=AU_STAND,
    plans=[
     {"duree": 8, "de": ["marguerite", 340, 200, 165], "vers": ["marguerite", 260, 150, 158], "regarde": ["marguerite", 40, 10, 120], "champ": 36, "lumiere": 5,
      "actions": [A(0.0, "teeboy", tourne="marguerite"), A(0.0, "teeboy", regarde="marguerite"), A(0.0, "marguerite", regarde="teeboy"),
                  Dit(0.8, "Les cartes disent... départ. Car de neuf heures. Mobile.", 4.2, qui="teeboy", jeu="récite, se trompe", tts="Reciting a lesson badly, hesitant, deep."),
                  A(4.6, "teeboy", va=[U(-20.6, -223.9)], vitesse=160), {"t": 5.0, "son": "/Game/Sons/chat_miaule_1", "a": "minuit", "volume": 1.0},
                  A(5.6, "teeboy", penche=46, descente=34)]},
     {"duree": 8, "de": ["marguerite", 170, -90, 160], "vers": ["marguerite", 150, -75, 156], "regarde": ["marguerite", 0, 0, 140], "champ": 32, "flou": 2.0, "fondu": True, "lumiere": 6,
      "actions": [A(0.0, "teeboy", place=U(-20.7, -223.75), cap=170), A(0.0, "teeboy", penche=30, descente=40), A(0.0, "marguerite", tourne="teeboy"),
                  Dit(0.6, "Vous tombez à genoux, au milieu de la place ? ... C'est une demande, ça ?", 5.2, qui="marguerite", jeu="rit aux larmes", tts="Laughing and crying at the same time."),
                  Dit(6.0, "...Si on veut.", 1.8, qui="teeboy", jeu="petit, ravi", tts="Tiny voice, delighted, very deep.")]},
     {"duree": 8, "de": U(-14, -214, 300), "vers": U(-9, -208, 480), "regarde": ["marguerite", 0, 0, 90], "champ": 42, "fondu": True,
      "actions": [Dit(1.0, "Octave les chercha sur le quai, ivre. Le quai était glissant. Personne ne l'a poussé. Presque personne.", 5.5, jeu="pince-sans-rire", tts="Deadpan and delighted.")]},
    ], suite="fini_ruse")

H.E("fini_verite", type="fin", titre="Trois ans ferme", texte="Tee-Boy n'a tué personne. Marguerite a porté plainte, et un homme est bien tombé.", fin="verite")
H.E("fini_ruse", type="fin", titre="Le car de neuf heures", texte="Marguerite et Tee-Boy sont à Mobile. Octave a été repêché à l'aube. Les cartes ne disent pas comment.", fin="ruse")

H.D("philomene",
 a=N([L("philomene", "Toi qui retrouves les choses perdues ! Ce gros a perdu la tête.", "trouble", "théâtrale, puis terre à terre", "", "Theatrical then suddenly practical."),
      L("philomene", "Je lui ai dit qu'un homme tomberait. Je le dis à tout le monde ! Lui, il est allé mesurer la profondeur du fleuve.", "agace", "vexée, rapide", "montre_du_doigt", "Fast, annoyed, sing-song.")],
     choix=[("Dites-lui que c'est faux.", "rendre"), ("Quel homme ?", "qui")]),
 rendre=N([L("philomene", "Que Philomène s'est trompée ? Jamais. Et il ne me croirait pas : il a payé.", "agace", "indignée", "secoue_la_tete", "Scandalized, high and cracked.")], vers="qui"),
 qui=N([L("philomene", "La marchande de pralines a un mari. Un mari à gifles. S'il arrive un malheur, la police viendra à ma table. Suis-le.", "mefiant", "conspiratrice", "", "Conspiratorial whisper, comic.")],
       choix=[("Je vais l'empêcher.", "ok"), ("Et j'y gagne quoi ?", "gagne")]),
 gagne=N([L("philomene", "Ton avenir ! Et l'heure de ta mort, à moitié prix.", "amuse", "maligne", "hausse_les_epaules", "Sly and sing-song.")], vers="ok"),
 ok=N([L("philomene", "File ! Le soleil ne fait pas crédit, et la police non plus.", "presse", "pressante", "", "Urgent and sing-song.")]))

H.D("marguerite",
 a=N([L("marguerite", "Tee-Boy ? Trois pralines par jour depuis le printemps. Aujourd'hui, il m'a demandé l'heure de mon mari.", "chaleureux", "amusée, un peu rêveuse", "sourit", "Warm, amused, a little dreamy.")],
     choix=[("Votre joue...", "reste"), ("Il vous fait peur ?", "collegue")]),
 collegue=N([L("marguerite", "Tee-Boy ? Il demande pardon aux pigeons. Celui qui me fait peur rentre à sept heures.", "amuse", "rit jaune", "rit", "A dry, uneasy laugh.")], vers="reste"),
 reste=N([L("marguerite", "Une porte. Mon mari dit que je me cogne beaucoup aux portes.", "emu", "se confie, plus bas", "detourne_le_regard", "Confiding, softer."),
          L("marguerite", "Si un homme m'apportait les fleurs de Philomène, je crois que je partirais avec lui ce soir. C'est idiot, hein ?", "chaleureux", "malicieuse", "", "Playful hint.")]))

H.D("teeboy",
 a=N([L("teeboy", "Ce chat m'a mis la Mort sur le soulier. ... C'est un signe, ça, non ? C'est pour ce soir.", "trouble", "bouleversé, très lent", "", "Shaken, very slow deep mumbling."),
      L("teeboy", "Et vous, vous faites quoi avec ces fleurs ?", "mefiant", "soupçonneux", "croise_les_bras", "Gruff and suspicious.")],
     choix=[("Elle partirait avec un homme qui apporte des fleurs. Pas avec un meurtrier.", "verite"), ("La Mort, dans les cartes, c'est un départ. Emmenez-la à Mobile.", "ruse")]),
 verite=N([L("teeboy", "Pas avec un... Je regardais l'eau depuis midi, vous savez. ... Donnez les fleurs.", "emu", "la voix tremble", "", "Deep voice trembling with hope.")], retenir=["les_cartes.verite"]),
 ruse=N([L("teeboy", "Un départ... C'est moins fatigant qu'un meurtre. D'accord. Mobile.", "presse", "résigné, comique", "hoche_la_tete", "Resigned, comic, slow.")], retenir=["les_cartes.ruse"]))

H.ecrit("les_cartes", titre="Les cartes de Philomène", ordre=4,
    resume="Mme Philomène a vendu à un gardien de nuit une prophétie : un homme tombera avant la nuit. Il a l'intention de l'aider.",
    niveau="ville", duree="9 à 11 minutes", genres=["comédie noire", "filature", "course au chat"], debut="ouverture",
    depart={"a": U(12, -216), "cap": 120},
    decouverte={"a": TABLE, "rayon": 650, "invite": "F  Une cartomancienne agite les bras",
                "presents": {"table": {"a": TABLE, "cap": RUE}, "philomene": {"a": PHIL, "cap": RUE, "anim": "discussion"}}},
    masquer_rencontres=["chien", "danse"],
    noms={"philomene": "Mme Philomène", "teeboy": "Tee-Boy", "marguerite": "Mlle Marguerite", "narrateur": ""},
    voix_off={"voix": "Narrateur : posé, amusé.", "voix_en": OFF[0], "graine": OFF[1]},
    acteurs=acteurs)
