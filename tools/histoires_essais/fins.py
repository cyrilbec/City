# Choix condamnables, silence et fins supplémentaires des quatre histoires courtes. Idempotent ; à relancer après les générateurs.
import json, collections
BASE = "E:/Cities/CityGame/unreal/VieuxCarre/Data/histoires/%s/histoire.json"
def charger(i): return json.load(open(BASE % i, encoding="utf-8"), object_pairs_hook=collections.OrderedDict)
def ecrire(i, h): json.dump(h, open(BASE % i, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def L(qui, texte, emotion, jeu, tts, geste=""):
    d = collections.OrderedDict(qui=qui, texte=texte, emotion=emotion, jeu=jeu, jeu_tts=tts)
    if geste: d["geste"] = geste
    return d
def D(t, qui, texte, duree, jeu, tts): return dict(t=t, qui=qui, dit=texte, duree=duree, jeu=jeu, jeu_tts=tts)
def A(t, qui, **k): return dict(t=t, qui=qui, **k)
def noeud(lignes, retenir): return {"lignes": lignes, "retenir": [retenir]}
def temps(n, s, sinon): n["temps"], n["sinon"] = s, sinon
def choix(n, texte, vers):
    n["choix"] = [c for c in n["choix"] if c["vers"] != vers] + [{"texte": texte, "vers": vers}]
def fin(h, nom, issue, cinema, titre, texte, suite_de, souvenir):
    h["etapes"][nom] = dict(type="cinema", nom=nom, cacher_joueur=True, suite="fini_" + issue, **cinema)
    h["etapes"]["fini_" + issue] = dict(type="fin", titre=titre, texte=texte, fin=issue)
    s = h["etapes"][suite_de]["suite"]
    if isinstance(s, str): s = [{"vers": s}]
    s = [c for c in s if c.get("vers") != nom]
    h["etapes"][suite_de]["suite"] = [{"si": [souvenir], "vers": nom}] + s

# ---------------------------------------------------------------- La lumière de Zélie
i = "lumiere_de_zelie"; h = charger(i); n = h["dialogues"]["zelie"]["noeuds"]
choix(n["theo"], "Théo est parti à Mobile avec une fille. Il ne pense plus à vous.", "cruel")
for k in ("a", "non", "theo"): temps(n[k], 11, "muet")
n["cruel"] = noeud([L("zelie", "Avec une fille... Alors il n'a plus besoin qu'on lui laisse la lumière.", "triste", "quelque chose s'éteint", "Something in her goes out; flat, tiny, very slow."),
                    L("alcide", "Pourquoi vous lui avez dit ça ? Pourquoi ?", "trouble", "horrifié, bas", "Horrified, low and hoarse.")], i + ".cruel")
n["muet"] = noeud([L("zelie", "Tu ne réponds pas à ta mère... Tu es fâché. Alors je viens te chercher, mon garçon.", "emu", "douce, résolue, effrayante", "Gentle, resolved and frightening, as if calling a child.")], i + ".muet")
P = h["etapes"]["fin_adieu"]["presents"]
cine = lambda t1, t2: dict(presents=P, plans=[
    {"duree": 8, "de": ["zelie", 230, -100, 140], "vers": ["zelie", 180, -80, 130], "regarde": ["zelie", 0, 0, 100], "champ": 30, "flou": 2.0, "lumiere": 3,
     "actions": [A(0.6, "zelie", anim="idle_neutral_01"), A(1.0, "zelie", va=[[47440, -34620, -90]], vitesse=35), t1]},
    {"duree": 6, "de": ["zelie", 400, 200, 260], "regarde": ["lanterne", 0, 0, 0], "champ": 36, "noir": True,
     "actions": [A(0.3, "narrateur", son="/Game/Sons/bayou_plouf_1"), A(0.6, "lanterne", montre=False), D(1.4, "alcide", "Zélie ! Zélie !", 3.0, "cri perdu", "Desperate shout across water at night, old man.")]},
    {"duree": 10, "de": ["pirogue", -500, 300, 260], "vers": ["pirogue", -800, 450, 420], "regarde": ["pirogue", 0, 0, 20], "champ": 40, "fondu": True, "lumiere": 4, "actions": [t2]}])
fin(h, "fin_muet", "silence", cine(
    A(3.0, "narrateur", son="/Game/Sons/bayou_plouf_1", volume=0.5),
    D(2.0, "narrateur", "Au matin, il restait la lanterne, qui flottait. Elle brûlait encore. Vous n'aviez rien dit.", 6.0, "glacé, lent", "Cold and slow narration.")),
    "Sans réponse", "Zélie est descendue chercher son fils. Personne ne l'a retenue.", "zelie", i + ".muet")
fin(h, "fin_cruel", "cruel", cine(
    D(1.5, "zelie", "Dites-lui, s'il écrit... que j'ai éteint.", 4.5, "adieu calme", "A calm farewell, very tired."),
    D(2.0, "narrateur", "Plus personne n'a vu de lumière sur ce bras du bayou. On vous en remercie, à La Place.", 6.0, "amer", "Bitter and slow.")),
    "La lumière éteinte", "Vous lui avez dit la pire chose. Elle vous a {crue|cru}.", "zelie", i + ".cruel")
ecrire(i, h)

# ---------------------------------------------------------------- Les cartes de Philomène
i = "les_cartes"; h = charger(i); n = h["dialogues"]["teeboy"]["noeuds"]
choix(n["a"], "C'est pour ce soir, oui. Mais pour le mari, à sept heures.", "mari")
temps(n["a"], 11, "muet")
n["mari"] = noeud([L("teeboy", "Le mari... La carte disait qu'un homme tomberait. Elle disait pas lequel, hein.", "mefiant", "l'idée fait son chemin", "Slow dawning, dangerous calm, low voice.")], i + ".mari")
n["muet"] = noeud([L("teeboy", "Vous savez pas non plus. Alors je vais rester ici à regarder l'eau.", "triste", "abandonné", "Empty, abandoned, very quiet.")], i + ".muet")
P = h["etapes"]["fin_ruse"]["presents"]
P2 = collections.OrderedDict(P); P2["teeboy"] = {"a": [-2600, 22300, 20], "cap": 0, "anim": "idle_neutral_01"}
fin(h, "fin_mari", "mari", dict(moment="soir", presents=P, plans=[
    {"duree": 8, "de": ["marguerite", 340, 200, 165], "vers": ["marguerite", 260, 150, 158], "regarde": ["marguerite", 40, 10, 120], "champ": 36, "lumiere": 4,
     "actions": [A(0.0, "teeboy", tourne="marguerite"), D(0.8, "marguerite", "Tee-Boy ? Non. Va-t'en. Il est presque sept heures.", 4.2, "peur", "Frightened whisper, urgent."), A(4.8, "teeboy", va=[[-2600, 22300, 20]], vitesse=110)]},
    {"duree": 7, "de": [-1400, 21400, 300], "regarde": ["marguerite", 0, 0, 90], "champ": 42, "noir": True,
     "actions": [A(0.4, "narrateur", son="/Game/Sons/porte_bois_0"), D(1.2, "teeboy", "Pardon, monsieur. Pardon. Pardon.", 4.0, "calme effrayant", "Terrifyingly calm, apologising while doing something awful, breathing hard.")]},
    {"duree": 9, "de": ["marguerite", 170, -90, 160], "vers": ["marguerite", 150, -75, 156], "regarde": ["marguerite", 0, 0, 140], "champ": 32, "flou": 2.0, "fondu": True, "lumiere": 5,
     "actions": [D(1.0, "narrateur", "Un homme est tombé, comme l'avaient dit les cartes. Philomène a doublé ses tarifs.", 6.0, "humour noir", "Dry black humour, slow.")]}]),
    "La carte avait raison", "Le mari ne se relèvera pas. Tee-Boy demande pardon à un juge. Vous l'avez envoyé là.", "teeboy", i + ".mari")
fin(h, "fin_muet", "silence", dict(moment="soir", presents=P2, plans=[
    {"duree": 8, "de": ["marguerite", 260, 150, 158], "vers": ["marguerite", 200, 110, 154], "regarde": ["marguerite", 0, 0, 135], "champ": 32, "flou": 2.0, "lumiere": 4,
     "actions": [D(1.0, "narrateur", "Personne n'a apporté de fleurs. À sept heures, le mari est rentré.", 5.5, "glacé, lent", "Cold and slow.")]},
    {"duree": 6, "de": [-1400, 21400, 300], "regarde": ["marguerite", 0, 0, 90], "champ": 42, "noir": True,
     "actions": [A(0.4, "narrateur", son="/Game/Sons/porte_bois_0"), D(1.0, "marguerite", "Non, attends... attends, je t'en prie...", 4.0, "peur, derrière une porte", "Pleading, terrified, muffled behind a door.")]},
    {"duree": 9, "de": ["philomene", 230, -120, 165], "vers": ["philomene", 180, -90, 158], "regarde": ["philomene", 0, 0, 135], "champ": 32, "fondu": True, "lumiere": 4,
     "actions": [D(1.0, "philomene", "Elle s'est cognée à une porte. C'est ce qu'il a dit au docteur. Elle n'a pas démenti : elle ne peut pas encore parler.", 7.0, "sans rire, pour une fois", "Grave for once, low, no comedy.")]}]),
    "La porte", "Vous n'avez rien dit. La porte, si.", "teeboy", i + ".muet")
ecrire(i, h)

# ---------------------------------------------------------------- Signez ici
i = "signez_ici"; h = charger(i); n = h["dialogues"]["face"]["noeuds"]
choix(n["cerne"], "La moitié pour moi, et je n'ai jamais ouvert cette sacoche.", "marche")
temps(n["a"], 9, "muet"); temps(n["cerne"], 11, "muet")
n["marche"] = noeud([L("theriot", "Voilà enfin quelqu'un qui parle ma langue. La moitié. Allez donc lui dire qu'elle peut signer.", "amuse", "le velours revient", "Velvet voice returns, delighted and vile.")], i + ".marche")
n["muet"] = noeud([L("theriot", "Rien à dire ? Alors rendez-moi mes papiers. Il est huit heures, et une dame m'attend.", "amuse", "reprend le dessus", "Regaining the upper hand, smooth and cruel.")], i + ".muet")
P = h["etapes"]["fin_discret"]["presents"]
signe = lambda t: dict(presents=P, plans=[
    {"duree": 8, "de": ["azema", 190, -90, 162], "vers": ["azema", 160, -75, 158], "regarde": ["azema", 0, 0, 148], "champ": 30, "flou": 2.2, "lumiere": 6,
     "actions": [D(1.0, "azema", "Là ? Et là aussi ? ... Vous êtes sûr{|e} que je peux, {nom} ?", 6.0, "confiance entière", "Trusting, hopeful, trembling: she believes in you completely.")]},
    {"duree": 9, "de": U1, "vers": U2, "regarde": ["azema", 0, 0, 90], "champ": 44, "fondu": True, "actions": [t]}])
U1, U2 = [2000, 21400, 260], [1600, 21000, 420]
fin(h, "fin_marche", "marche", signe(D(1.0, "narrateur", "Elle a signé parce que vous avez hoché la tête. Elle couche depuis chez une nièce, sur un canapé.", 6.5, "glacé, lent", "Cold and slow.")),
    "Moitié-moitié", "La maison est à lui, la moitié à vous. Elle vous remercie encore quand elle vous croise.", "face", i + ".marche")
fin(h, "fin_muet", "silence", signe(D(1.0, "narrateur", "Huit heures ont sonné. Vous saviez tout. Vous l'avez regardée signer.", 6.0, "glacé, lent", "Cold and slow.")),
    "Huit heures", "Il a la maison. Vous avez gardé le silence, qui ne vaut rien.", "face", i + ".muet")
ecrire(i, h)

# ---------------------------------------------------------------- La voix sur la bande
i = "voix_sur_la_bande"; h = charger(i); n = h["dialogues"]["clovis"]["noeuds"]
choix(n["odette"], "Effacez-la. Je lui dirai qu'il n'y avait rien dessus.", "efface")
choix(n["vous"], "Effacez-la. Personne ne saura jamais.", "efface")
for k in ("a", "odette", "vous"): temps(n[k], 12, "muet")
n["efface"] = noeud([L("clovis", "Effacer mon frère... Vous me le demandez. Alors poussez le bouton avec moi.", "emu", "horreur et soulagement", "Horror mixed with relief, very low, breaking.")], i + ".efface")
n["muet"] = noeud([L("clovis", "Vous ne dites rien. Alors c'est moi qui choisis, et j'ai peur. J'efface.", "triste", "décide seul, lâchement", "Deciding alone, cowardly, exhausted.")], i + ".efface")
P = collections.OrderedDict(h["etapes"]["fin_laisser"]["presents"])
fin(h, "fin_efface", "effacee", dict(presents=P, plans=[
    {"duree": 9, "de": ["magneto", -110, 70, 40], "vers": ["magneto", -80, 50, 30], "regarde": ["magneto", 0, 0, 0], "champ": 34, "flou": 2.0, "lumiere": 4,
     "actions": [D(1.0, "etienne", "...et si tu entends ça, ma douce, c'est que...", 3.6, "voix sur bande", "Old tape recording, warm, slow, tender."), A(4.8, "narrateur", son="/Game/Sons/porte_bois_0", volume=0.4),
                 D(5.6, "narrateur", "Puis le souffle. Onze ans de sa voix, et puis le souffle.", 3.4, "glacé, lent", "Cold and slow.")]},
    {"duree": 10, "de": [100, 700, 260], "vers": [250, 850, 340], "regarde": ["odette", 0, 0, 120], "champ": 40, "fondu": True,
     "actions": [D(1.5, "odette", "Vide ? ... Il n'y avait rien ? Alors il ne m'a jamais chanté. J'ai dû rêver.", 6.5, "elle doute d'elle-même", "Lost, doubting her own memory, fragile."),]}]),
    "Bande vierge", "Il ne reste rien d'Étienne. Elle croit avoir inventé sa voix.", "clovis", i + ".efface")
ecrire(i, h)
print("ok")

# la nuit sur le bayou : appoints de lumière plafonnés (visages brûlés à l'essai « zelie3 »)
h = charger("lumiere_de_zelie")
def plafonne(x):
    if isinstance(x, list):
        for y in x: plafonne(y)
    elif isinstance(x, dict):
        if isinstance(x.get("lumiere"), (int, float)): x["lumiere"] = min(x["lumiere"], 2.5)
        for y in x.values(): plafonne(y)
plafonne(h["etapes"]); ecrire("lumiere_de_zelie", h)
