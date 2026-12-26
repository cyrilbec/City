"""Fabrique des sons avec le générateur local MOSS-SoundEffect v2.0 (Apache 2.0), hors du jeu.

    assets/generateur_sons/venv/Scripts/python.exe tools/generer_sons.py [--liste essai|tout|nom,nom...] [--graines 2] [--pas 100] [--sortie dossier]

Modèle : assets/generateur_sons/modele ; code : assets/generateur_sons/moss_soundeffect_v2 (voir assets/CREDITS.md). Se sert de la carte graphique :
ne pas lancer pendant une session Unreal. Écrit <sortie>/<nom>_<graine>.wav (mono, 48 kHz) et <sortie>/index.json (description, graine, mesures).
Les fichiers sont des candidats : le tri se fait à l'oreille. Pas de musique ici : rien ne garantirait que l'air est original."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "assets" / "generateur_sons"
ESSAI = ("salle_bar", "foule_rue_soir", "foule_place_jour", "rire", "conversation_balcon", "caleche_pas", "chien_lointain", "vaisselle_cuisine",
         "pas_brique", "pigeons_envol", "tramway_passage", "moineau")
# nom : (durée en s, description en anglais)
SONS = {
    "salle_bar": (30, "Crowded bar interior at night, dense indistinct chatter of many people, occasional laughter, glasses clinking, ice in glasses, no music, realistic field recording"),
    "salle_restaurant": (30, "Busy restaurant dining room, calm indistinct conversations, cutlery on plates, no music, realistic field recording"),
    "foule_rue_soir": (30, "Lively pedestrian street at night, large crowd walking and talking outdoors, indistinct voices, laughter, footsteps, no music, realistic stereo field recording"),
    "foule_place_jour": (30, "Outdoor city square in the morning, tourists walking and chatting at a distance, birds, light wind in trees, no music, realistic field recording"),
    "terrasse": (30, "Outdoor cafe terrace, quiet indistinct conversations, coffee cups, spoons and chairs scraping, no music, realistic field recording"),
    "rire": (4, "Two or three people bursting into natural laughter outdoors, close, short"),
    "conversation_balcon": (10, "Two people chatting quietly on a balcony above the street, indistinct words, calm voices, distant"),
    "caleche_pas": (20, "Single mule walking slowly on asphalt pulling a carriage, steady hoof steps clip clop, wooden wheels rolling, harness jingling, outdoor street"),
    "mule_ebrouement": (4, "A mule snorting and shaking its harness, close, outdoor"),
    "chien_lointain": (6, "A dog barking a few times in the distance behind a wall, quiet neighborhood"),
    "chat_miaule": (3, "A single soft cat meow, close, outdoor, quiet"),
    "moineau": (6, "House sparrows chirping in a tree, close, quiet street"),
    "moqueur": (10, "Northern mockingbird singing varied repeated phrases from a rooftop, clear, outdoor"),
    "tourterelle": (6, "Mourning dove cooing softly, outdoor, quiet morning"),
    "pigeons_envol": (4, "A small flock of pigeons suddenly taking off, loud wing flapping, moving away, outdoor"),
    "pas_brique": (12, "One person walking at a steady pace on a brick sidewalk, leather shoes, close footsteps, dry, outdoor"),
    "pas_marbre": (12, "One person walking slowly on a marble floor in a large church, footsteps with long reverberation"),
    "vaisselle_cuisine": (8, "Restaurant kitchen heard through an open door, plates stacked, pans, cutlery, no voices"),
    "verres_trinquent": (3, "Two or three glasses clinking together in a toast, close, short"),
    "porte_bois": (4, "Old heavy wooden door, latch lifting, short creak, closing with a solid thud"),
    "porte_clochette": (4, "Shop door opening with a small bell ringing, then closing"),
    "volet_bois": (4, "Wooden window shutter pushed open against a wall, metal hook rattling, outdoor"),
    "rideau_metal": (6, "Metal roller shutter of a shop being raised, rattling, stopping, outdoor street"),
    "diable_livraison": (8, "Hand truck loaded with crates of bottles rolling over a brick sidewalk, bottles rattling"),
    "caisses_posees": (4, "A wooden crate of bottles put down on the pavement, glass rattle, short"),
    "balai_trottoir": (8, "Someone sweeping a brick sidewalk with a straw broom, regular strokes, close, quiet street"),
    "jet_eau": (10, "Water hose spraying a stone sidewalk, water splashing and trickling, outdoor"),
    "velo_sonnette": (3, "Bicycle bell ringing twice, close, outdoor street"),
    "velo_passage": (6, "Bicycle passing by, freewheel clicking, tires on asphalt, outdoor"),
    "camion_livraison": (12, "Delivery truck idling in a narrow street, air brake hiss, door closing"),
    "tramway_passage": (15, "Old streetcar passing by on rails, rolling rumble, light squeal of wheels, outdoor"),
    "corne_bateau": (8, "Large ship horn on a wide river, very distant, long low blast, echo"),
    "cigale_seule": (10, "A single cicada in a nearby tree, buzzing rises, holds and fades, hot summer afternoon"),
    "insectes_nuit": (30, "Southern United States summer night, crickets, katydids and tree frogs, humid, no wind, realistic field recording"),
    "pluie_galerie": (30, "Heavy rain on a tin roof gallery above a sidewalk, water dripping from the edge, realistic field recording"),
    "fontaine_cour": (30, "Small courtyard fountain, thin stream of water falling into a stone basin, calm, realistic field recording"),
    "fond_ville": (30, "Very quiet city ambience far away, low distant traffic rumble, no distinct events, realistic field recording"),
    "applaudissements": (8, "Small outdoor audience of about twenty people clapping and cheering after a street performance"),
}
REJET = "music, singing, clear speech, distortion, clipping, low quality, robotic, synthetic"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--liste", default="essai")
    ap.add_argument("--graines", type=int, default=2)
    ap.add_argument("--pas", type=int, default=100)
    ap.add_argument("--sortie", type=Path, default=ROOT / "assets" / "sons" / "ia")
    ap.add_argument("--fiche", type=Path, help="JSON {nom: [durée, description]} ajouté à la liste (tools/histoires/sons_scene.py)")
    o = ap.parse_args()
    if o.fiche:
        SONS.clear()
        SONS.update({n: tuple(v) for n, v in json.loads(o.fiche.read_text(encoding="utf-8")).items()})
    noms = list(ESSAI) if o.liste == "essai" else list(SONS) if o.liste == "tout" else o.liste.split(",")
    inconnus = [n for n in noms if n not in SONS]
    if inconnus:
        sys.exit(f"sons inconnus : {inconnus}")
    import os
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ.setdefault("TORCHDYNAMO_DISABLE", "1")
    os.environ["HF_HUB_OFFLINE"] = "1"                      # tout est local : aucun accès au réseau
    sys.path.insert(0, str(GEN))
    import numpy as np
    import soundfile as sf
    import torch
    from moss_soundeffect_v2 import MossSoundEffectPipeline
    t0 = time.time()
    pipe = MossSoundEffectPipeline.from_pretrained(str(GEN / "modele"), torch_dtype=torch.bfloat16, device="cuda")
    # une seule partie du modèle à la fois sur la carte : ensemble, elles débordent de 16 Go au décodage (de 48 s à 14 min par son, constaté le 22/12)
    parties = [n for n in ("text_encoder", "dit", "vae") if getattr(pipe.engine, n, None) is not None]

    def place(noms):
        for n in parties:
            if n not in noms:
                getattr(pipe.engine, n).to("cpu")
        torch.cuda.empty_cache()
        for n in parties:
            if n in noms:
                getattr(pipe.engine, n).to("cuda")
    pipe.engine.load_models_to_device = place
    print(f"modèle chargé en {time.time() - t0:.0f} s", flush=True)
    o.sortie.mkdir(parents=True, exist_ok=True)
    f_index = o.sortie / "index.json"
    index = json.loads(f_index.read_text(encoding="utf-8")) if f_index.exists() else {}
    for nom in noms:
        duree, texte = SONS[nom]
        for g in range(1, o.graines + 1):
            cle = f"{nom}_{g}"
            if (o.sortie / f"{cle}.wav").exists() and index.get(cle, {}).get("texte") == texte:
                continue
            t = time.time()
            x = pipe(prompt=texte, seconds=duree, seed=1718 + g, num_inference_steps=o.pas, negative_prompt=REJET, progress_bar_cmd=lambda i: i)
            x = np.nan_to_num(x.float().cpu().numpy().reshape(-1))
            crete = float(abs(x).max())
            y = x * (0.89 / crete) if crete > 0.89 else x
            sf.write(o.sortie / f"{cle}.wav", y, pipe.sample_rate, subtype="PCM_16")
            index[cle] = {"texte": texte, "duree": duree, "graine": 1718 + g, "pas": o.pas, "crete": round(crete, 3),
                          "efficace_db": round(float(20 * np.log10(y.std() + 1e-9)), 1), "secondes_calcul": round(time.time() - t, 1)}
            f_index.write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
            print(cle, index[cle]["crete"], index[cle]["efficace_db"], "dB", index[cle]["secondes_calcul"], "s", flush=True)
    print(f"mémoire graphique au plus : {torch.cuda.max_memory_allocated() / 1e9:.1f} Go")


if __name__ == "__main__":
    main()
