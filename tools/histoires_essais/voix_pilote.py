# Voix du pilote (VoiceDesign) : description par personnage, jeu détaillé par réplique.
# Anatole : la description de l'essai retenu par l'utilisateur ; Trosclair : celle du prêteur des voix typées.
VOIX = {
 "zephyrin": ("A seventy year old Creole street musician from New Orleans, speaking French with a warm Louisiana Creole lilt. Deep, warm, slightly raspy voice, "
              "drawls the ends of sentences, male voice, low pitched. Strong character acting, never a caricature.", 101),
 # prêteur : la prise 45 que l'utilisateur a retenue (essai « Gaston, prêteur »), même description, même graine
 "trosclair": ("An old Cajun man of sixty, male voice, LOW pitched, deep chest register, masculine. Pawnbroker speaking French with a thick Louisiana bayou accent. "
               "Rough gravelly smoker's voice, sly, slow drawl. Strong character acting.", 45),
 "gaston": ("A nineteen year old errand boy from the Louisiana bayou country, speaking French with a quick Cajun accent. Young male voice, low pitched chest voice, "
            "hurried and nervous, never shrill. Lively film acting.", 103),
 "anatole": ("A sixty-six year old man from New Orleans, speaking French with a light Louisiana accent. Deep, gentle, tired voice.", 23),
 "marie_louise": ("A twenty-eight year old woman from New Orleans, speaking French with a slight Louisiana accent. Clear, direct, lively voice that hardens and then "
                  "breaks. Film acting.", 105),
}
OFF = ("A fifty year old storyteller, speaking French with a soft New Orleans accent. Low, calm, intimate voice, close to the microphone, unhurried, "
       "a hint of melancholy. Film voice-over, never like an announcer.", 110)
JEU = {
 "voix basse de conteur, posée": "Quiet storyteller opening a tale: slow, low, inviting, small pauses.",
 "tendresse retenue": "Held-back tenderness, soft and slow.",
 "peine retenue": "Quiet sorrow held back, the voice barely wavering, long pause before the end.",
 "appel chaleureux, traînant": "Calling out to a friend across the square: firm, warm, drawling, deep chest voice.",
 "indignation comique": "Comic outrage, offended and amused at once, punching the last words, keeping the voice low.",
 "tendresse bourrue": "Gruff affection, teasing, low and warm.",
 "la plaisanterie retombe, inquiet": "The joke dies: suddenly worried, slower, lower.",
 "grave, lent": "Grave and slow, certain, each word weighed.",
 "souvenir affectueux": "Fond memory, smiling voice, softer.",
 "autodérision": "Self-mocking, amused groan of an old man.",
 "souvenir qui revient": "A name coming back to memory: hesitant at first, then sure.",
 "élan, curiosité": "Rising energy and curiosity.",
 "douceur, intrigué": "Soft, intrigued, lowered voice.",
 "complice, amusé": "Playful and complicit, smiling.",
 "inquiétude sourde": "Muted worry, slow.",
 "débit de comptable satisfait": "Smug bookkeeper: relishing every figure, slow and low.",
 "sec": "Dry and curt, sharp, closing the discussion.",
 "méfiance, presque déçu": "Suspicious and almost disappointed, grumbling, drawn out.",
 "petit coup de théâtre, lent": "Sly little theatrical reveal: slow, lowered voice, savouring it.",
 "essoufflé, pressé": "Out of breath, in a hurry, a bit timid.",
 "panique, voix qui grimpe": "Sudden panic, hurried and tense, backing away, the voice stays in chest register.",
 "cri en courant": "Calling back while running, frightened, breathless, deep chest voice.",
 "à bout de souffle": "Completely winded, gasping between words, pleading.",
 "hors d'haleine, sincère": "Panting heavily, sincere, desperate to be believed.",
 "vexé, défensif": "Offended and defensive, stubborn.",
 "la voix redescend": "Calming down, lower, giving in.",
 "confidence, vite": "Confiding quickly in a low voice.",
 "il comprend en le disant": "Understanding it while saying it: slows down, voice catches.",
 "suppliant": "Begging softly, sincere.",
 "gêné, à voix basse": "Embarrassed, almost whispering.",
 "lassitude, honte": "Heavy weariness and shame, very slow, sighing.",
 "à voix basse": "Whispering to oneself, tense.",
 "tension, chuchoté": "Tense whisper.",
 "lent, ému": "Slow and moved, soft.",
 "murmure, voix qui casse": "Murmuring through a closed door to his daughter, the voice cracking, close to tears.",
 "ample, grave": "Broad, grave evening narration, slow.",
 "tendresse amusée, très bas": "Very low, amused tenderness toward his dog.",
 "petit sourire fatigué": "A tired little smile in the voice, gentle.",
 "il élude": "Evasive, too casual, looking away.",
 "long silence": "A long heavy sigh, a single hesitant sound.",
 "aveu, voix basse": "A painful confession, low, broken, long pauses.",
 "plaisanterie qui ne prend pas": "Trying to joke and failing: hollow, sad.",
 "blessé, puis fléchit": "Hurt and defensive at first, then giving way, quieter.",
 "abandon": "Surrender, barely audible.",
 "gratitude craintive": "Grateful and afraid, trembling slightly, a faint smile.",
 "soulagement mêlé de tristesse": "Relief mixed with deep sadness, soft.",
 "méfiante, directe": "Wary and direct, firm, fast.",
 "la colère monte": "Anger rising, voice tightening.",
 "angoisse": "Anguished, urgent, pleading not to hear the answer.",
 "colère qui fond en larmes": "Anger melting into tears, laughing and crying at once.",
 "décidée, pressée": "Determined and in a hurry, holding back tears.",
 "un seul mot, la gorge serrée": "A single word, throat tight, almost a child's voice.",
 "rire mêlé de larmes": "Laughing through tears, affectionate scolding.",
 "désarmé": "Disarmed, stunned, low shaky voice.",
 "apaisé, un sourire dans la voix": "Peaceful, a smile in the voice, slow ending.",
 "complice": "Conspiratorial and warm, as if sharing a secret.",
 "rêveuse, sans savoir": "Dreamy, unaware, soft.",
 "douceur amère": "Bittersweet, gentle, very slow ending.",
 "léger": "Light and playful.",
}

def applique(h):
    manque = set()
    for a, d in h["acteurs"].items():
        if a in VOIX:
            d["voix_en"], d["graine"] = VOIX[a]
    h["voix_off"] = {"voix": "Narrateur : voix basse, posée, intime, un léger accent de La Nouvelle-Orléans.", "voix_en": OFF[0], "graine": OFF[1]}
    def parcours(x):
        if isinstance(x, list):
            for y in x: parcours(y)
        elif isinstance(x, dict):
            if ("dit" in x or "texte" in x and "qui" in x) and x.get("jeu"):
                if x["jeu"] in JEU: x["jeu_tts"] = JEU[x["jeu"]]
                else: manque.add(x["jeu"])
            for y in x.values(): parcours(y)
    parcours(h["etapes"]); parcours(h["dialogues"])
    if manque: print("jeu sans traduction :", sorted(manque))
