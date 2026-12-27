"""Écrit data/faune/sons.json : la description de chaque son des bêtes pour le générateur local (MOSS-SoundEffect), relié aux événements
des animations (lus dans out/faune/<id>/fiche.json). Ne génère aucun son : voir sons_ia.py.

    python tools/faune/sons.py            # code 1 si un événement d'animation n'a pas de son
"""
import json
import sys

from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
FIN = ", close microphone, natural field recording, high fidelity, no human voice, no music"
REJET = "human voice, speech, talking, singing, music, melody, hiss, static, white noise, distortion, clipping, low quality, synthetic, electronic, video game, sci-fi, cartoon"

# événement : (durée s, variantes, portée m, description anglaise, description française)
ANIMAUX = {
    "chien_catahoula": dict(
        heures="0-24",
        sons={
            "pas": (1.0, 6, 8, "A single soft footstep of a medium sized dog's paw with claws lightly tapping on wooden planks", "Patte sur les planches (variantes par sol : bois, herbe, boue, eau)."),
            "halete": (3.0, 3, 6, "A dog panting with its tongue out, clear rhythmic breathing, recorded very close", "Halètement calme."),
            "flaire": (1.5, 4, 5, "A dog sniffing the ground with several short quick sniffs", "Flaire le sol."),
            "aboiement": (1.2, 6, 120, "A single deep bark of a medium large farm dog outdoors, slight echo over water", "Un aboiement."),
            "grognement": (2.5, 3, 15, "A medium large dog giving a low threatening growl", "Grognement de menace."),
            "claquement": (0.6, 3, 10, "A dog snapping its jaws shut once, quick teeth clack", "Coup de dents dans le vide."),
            "lape": (0.6, 5, 6, "A dog lapping water once with its tongue from a bowl", "Un coup de langue dans l'eau."),
            "mache": (1.0, 4, 6, "A dog chewing food once, wet crunchy bite", "Mâche."),
            "deglutit": (0.6, 3, 3, "A dog swallowing once", "Déglutit."),
            "grattage": (1.2, 3, 6, "A dog scratching its ear with its hind leg, rapid fur scratching and light thumps on wood", "Se gratte, la patte tape le plancher."),
            "lechage": (1.2, 3, 3, "A dog licking and slurping, clear wet tongue smacks, recorded very close", "Se lèche la patte."),
            "ebrouement": (1.8, 3, 15, "A wet dog shaking itself vigorously, flapping ears and water spraying", "S'ébroue (après la nage)."),
            "gouttes": (2.0, 3, 6, "Water dripping from wet fur onto wooden planks", "Gouttes après la sortie de l'eau."),
            "baillement": (1.8, 3, 8, "A dog yawning loudly, ending with a high whining squeak, recorded very close", "Bâillement."),
            "impulsion": (0.5, 3, 8, "Claws scraping wood as a dog pushes off to jump", "Appel du saut."),
            "reception": (0.7, 4, 12, "A medium dog landing from a jump on a wooden dock, soft heavy thud of four paws", "Réception sur le ponton."),
            "clapot": (1.2, 4, 10, "A dog swimming, one gentle paddling splash in calm water", "Un coup de patte en nageant."),
            "plouf": (2.0, 3, 40, "A medium dog jumping into still water, one big splash", "Saut dans l'eau."),
            "griffes": (1.0, 3, 8, "A wet dog scrambling with claws on a wooden dock to climb out of the water", "Griffes sur le bois en sortant de l'eau."),
            "eclaboussure": (1.5, 3, 15, "Water splashing and streaming off as an animal climbs out of a pond", "L'eau ruisselle à la sortie."),
            "couinement": (0.8, 4, 40, "A dog giving one short sharp pained yelp", "Jappement de douleur (touché)."),
            "chute": (1.0, 3, 15, "A heavy soft body collapsing on wooden planks, one dull thud", "S'effondre."),
            "impact_sol": (0.8, 3, 10, "A dog lying down heavily on a wooden porch, soft thump and sigh of fur", "Se laisse tomber couché."),
            "ronflement": (4.0, 3, 5, "Loud snoring of a big sleeping dog, snorts and deep wheezing breaths in and out", "Respiration du sommeil."),
        },
        ambiance={"aboiement_lointain": (6.0, 4, 300, "A farm dog barking twice very far away across a swamp at night", "Au loin, la nuit.", "19-6")}),
    "poule": dict(
        heures="6-19",
        sons={
            "pas": (0.5, 6, 4, "Small claws tapping once on a wooden plank, one crisp click, recorded very close", "Pas."),
            "battement": (0.6, 4, 15, "One heavy flap of a chicken's wings", "Un battement d'ailes."),
            "envol": (1.8, 3, 30, "A startled chicken jumping into a short flight with loud clumsy wing flapping", "S'envole lourdement."),
            "cri_alarme": (1.0, 4, 60, "A hen giving one loud alarmed squawk", "Cri d'alarme."),
            "alarme_basse": (1.2, 3, 20, "A hen making a low drawn out worried growling cluck", "Grommellement inquiet."),
            "caquet": (0.8, 6, 25, "A single hen cluck, close", "Caquet."),
            "chant_ponte": (3.0, 3, 80, "A hen loudly cackling a repeated egg laying song", "Chant de ponte."),
            "roucoule": (2.0, 4, 6, "A contented hen softly purring and cooing", "Ronron de contentement."),
            "picore": (0.4, 6, 4, "A chicken beak pecking once at dry ground with a tiny tap", "Coup de bec."),
            "gratte": (0.8, 4, 6, "Dry leaves and twigs raked hard once by a claw, loud crisp rustling, recorded very close", "Gratte le sol."),
            "gorgee": (0.6, 3, 2, "A small bird dipping its beak and sipping water", "Boit."),
            "deglutit": (0.5, 2, 2, "A tiny bird swallowing water", "Avale."),
            "plumes": (1.2, 4, 6, "A bird ruffling and preening its feathers, soft rustle", "Froissement de plumes."),
            "poussiere": (1.5, 3, 8, "A chicken dust bathing, shaking wings in loose dry soil", "Bain de poussière."),
            "pose": (0.6, 3, 4, "A hen clucking once and ruffling its feathers loudly as it sits down, recorded very close", "S'installe."),
            "chute": (0.8, 3, 10, "A heavy thud of a bundle of feathers dropped on a wooden floor, recorded very close", "Tombe."),
        }),
    "grand_heron": dict(
        heures="6-19",
        sons={
            "pas": (0.6, 4, 5, "One careful light step of a large wading bird on mud", "Pas sur la vase."),
            "pas_eau": (0.9, 6, 6, "One very slow quiet step of a wading bird in shallow water, a small drip", "Pas dans l'eau, presque muet."),
            "frappe": (0.6, 4, 15, "A very fast sharp stab of a beak into water", "Le bec frappe l'eau."),
            "eclaboussure": (1.2, 4, 20, "A small splash and water drops as a large bird pulls a fish from shallow water", "Éclaboussure."),
            "gobe": (1.0, 3, 6, "A large bird gulping down a small wet fish", "Avale le poisson."),
            "eau_bec": (0.7, 3, 4, "A large bird scooping water with its bill", "Puise de l'eau."),
            "deglutit": (0.5, 2, 3, "A bird swallowing water once", "Avale."),
            "plumes": (1.5, 4, 8, "A large bird preening and shaking its big feathers", "Plumes."),
            "cri": (1.5, 5, 150, "A single great blue heron harsh hoarse frahnk croak across a swamp", "Frahnk rauque."),
            "parade": (3.0, 2, 40, "A heron giving a low soft guttural courtship groan", "Parade."),
            "claque_bec": (0.5, 4, 25, "A heron snapping its long bill shut, hollow clack", "Claquement de bec."),
            "envol": (2.5, 3, 40, "A great blue heron taking off from shallow water with slow powerful wingbeats and splashes", "Envol."),
            "battement": (0.8, 4, 30, "One slow deep whoosh of a very large bird's wing", "Un battement lent."),
            "chute": (1.0, 3, 15, "A large bird collapsing into wet mud with a soft thud of feathers", "Tombe."),
        },
        remplace={"cri": ["assets/sons/bayou/bayou_heron_0.wav"]}),
    "alligator": dict(
        heures="0-24 (au soleil 9-16)",
        sons={
            "souffle_calme": (3.0, 3, 8, "A large reptile slowly exhaling through its nose, calm deep breath", "Respiration lente."),
            "pas_lourd": (0.9, 6, 12, "One heavy slow footstep of a huge reptile on wet mud and grass", "Pas lourd."),
            "frottement": (1.5, 4, 12, "A heavy scaly belly dragging over mud and dry grass once", "Le ventre traîne."),
            "impact_sol": (1.0, 3, 20, "A very heavy body dropping onto muddy ground, deep dull thud", "Se laisse tomber."),
            "bulles_nez": (1.5, 3, 6, "A few small air bubbles popping at the surface of still water", "Bulles aux narines."),
            "sillage": (2.0, 3, 8, "Very quiet smooth water wake as something large glides just under the surface", "Sillage."),
            "eclaboussure": (1.8, 4, 40, "A large powerful splash of a big reptile's tail hitting water", "Grande éclaboussure."),
            "eau_referme": (1.5, 3, 15, "Water closing quietly over a large submerging body with a soft gurgle", "La surface se referme."),
            "bulles": (2.0, 3, 8, "A stream of air bubbles rising from deep water", "Bulles."),
            "eau_surface": (1.5, 3, 12, "A large animal quietly breaking the water surface, water trickling off", "Refait surface."),
            "plouf": (2.5, 3, 60, "A very large heavy animal sliding fast from a muddy bank into water, big splash", "Plonge depuis la berge."),
            "eau_ruisselle": (2.5, 3, 15, "Water streaming off a huge body crawling out of a swamp", "Sort de l'eau, ruisselle."),
            "sifflement": (2.5, 4, 25, "A large alligator giving a loud long threatening hiss", "Sifflement de menace."),
            "sifflement_bref": (0.8, 3, 25, "An alligator giving one short sharp hiss", "Sifflement bref (touché)."),
            "mugissement": (4.0, 4, 500, "A male alligator bellowing, very deep rumbling roar in a swamp", "Mugissement du printemps."),
            "eau_qui_danse": (3.0, 2, 30, "Water droplets sizzling and dancing on the surface from a very deep low vibration", "L'eau vibre au-dessus du dos (avec l'effet de gouttelettes)."),
            "claquement_eau": (1.0, 3, 150, "An alligator slapping its jaws hard on the water surface, sharp loud smack", "Claque la tête sur l'eau."),
            "claquement_machoires": (0.8, 5, 60, "Huge jaws snapping shut violently, loud hollow crack of teeth", "Les mâchoires claquent."),
            "claquement_doux": (0.6, 2, 10, "Large jaws closing with a soft hollow knock", "Referme la gueule."),
            "remous": (2.0, 3, 40, "Violent thrashing and churning of water by a large rolling animal", "Roulade."),
            "eau_bec": (0.9, 3, 5, "A large reptile scooping water with its jaws", "Boit."),
            "deglutit": (1.0, 3, 8, "A very large animal swallowing with a deep throaty gulp", "Avale."),
        },
        remplace={"plouf": [f"assets/sons/bayou/bayou_plouf_{k}.wav" for k in range(3)]}),
}
# événements jugés muets : repères de mouvement seulement
MUETS = set()


def evenements(ident):
    """Événements des animations de la fiche construite -> {nom: [(animation, image, temps)]}."""
    f = RACINE / "out" / "faune" / ident / "fiche.json"
    if not f.exists():
        return None
    res = {}
    for a in json.loads(f.read_text(encoding="utf-8"))["animations"]:
        for e in a["evenements"]:
            res.setdefault(e["nom"], []).append(dict(animation=a["nom"], image=e["image"], temps_s=e["temps_s"]))
    return res


def main():
    sons, manques, sans_fiche, orphelins = {}, [], [], []
    for ident, a in ANIMAUX.items():
        ev = evenements(ident)
        if ev is None:
            sans_fiche.append(ident)
            ev = {}
        for nom in sorted(ev):
            if nom not in a["sons"] and nom not in MUETS:
                manques.append(f"{ident}:{nom}")
        for nom, (duree, variantes, portee, en, fr) in a["sons"].items():
            if ev and nom not in ev:
                orphelins.append(f"{ident}:{nom}")
            s = dict(animal=ident, evenement=nom, description_fr=fr, prompt=en + FIN, negatif=REJET, duree_s=duree, variantes=variantes, portee_m=portee,
                     heures=a["heures"], boucle=False, animations=ev.get(nom, []))
            if nom in a.get("remplace", {}):
                s["deja_disponible"] = a["remplace"][nom]
            sons[f"faune_{ident}_{nom}"] = s
        for nom, (duree, variantes, portee, en, fr, heures) in a.get("ambiance", {}).items():
            sons[f"faune_{ident}_{nom}"] = dict(animal=ident, evenement=None, ambiance=True, description_fr=fr, prompt=en + FIN, negatif=REJET, duree_s=duree,
                                                variantes=variantes, portee_m=portee, heures=heures, boucle=False, animations=[])
    sortie = RACINE / "data" / "faune" / "sons.json"
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(json.dumps(dict(modele="MOSS-SoundEffect v2.0 (tools/faune/sons_ia.py), prises dans assets/sons/faune : personne ne les a écoutées", nombre=len(sons), sons=sons),
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(len(sons), "sons ->", sortie)
    for titre, liste in (("événements sans son", manques), ("sons sans événement", orphelins), ("fiches absentes", sans_fiche)):
        if liste:
            print(titre, ":", ", ".join(liste))
    return 1 if manques or sans_fiche else 0


if __name__ == "__main__":
    sys.exit(main())
