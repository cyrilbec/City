"""Ressources photographiées : Poly Haven (CC0), Smithsonian (CC0), Microsoft Rocketbox (MIT). Voir assets/CREDITS.md.

python tools/assets.py            liste les fichiers et leur taille, sans rien télécharger
python tools/assets.py --fetch    télécharge dans assets/ ; chaque fichier est vérifié par son MD5
python tools/assets.py --interieurs [--fetch]   seulement les meubles et matières des intérieurs (M19)
"""
import hashlib
import http.client
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets"
HOSTS = ("https://dl.polyhaven.org/", "https://3d-api.si.edu/content/document/", "https://raw.githubusercontent.com/microsoft/Microsoft-Rocketbox/master/")
TEXTURES = """painted_plaster_wall peeling_painted_wall rough_plaster_brick_04 red_brick_03 factory_brick asphalt_02
aerial_asphalt_01 concrete_pavement stone_pavers herringbone_brick concrete_floor_worn_001 roof_slates_03
white_planks_clean weathered_planks jolcham_oak_bark_01 palm_tree_bark leafy_grass
dark_wood lacquered_cherry_wood checkered_pavement_tiles floor_tiles_02 beige_wall_001 damaged_plaster worn_plaster_wall
concrete_wall_003 white_stucco brick_wall_09 brick_wall_02 large_red_bricks cobblestone_floor_08 large_grey_tiles
patterned_slate_tiles distressed_painted_planks wood_peeling_paint_weathered green_metal_rust metal_plate_02 grey_roof_tiles_02""".split()
MODELS = """jacaranda_tree tree_small_02 fern_02 potted_plant_01 potted_plant_02 metal_trash_can trashbag fire_hydrant
water_manhole_cover outdoor_table_chair_set_01 standing_chalkboard_01 utility_box_01 covered_car grass_medium_01 island_tree_01 shrub_01 shrub_04 periwinkle_plant weed_plant_02 flower_heliophila anthurium_botany_01
calathea_orbifolia_01 utility_box_02 security_camera_01 modular_metal_gutter exterior_aircon_unit planter_box_01 planter_pot_clay
wine_barrel_01 plastic_crate_01 cardboard_box_01 hand_truck garden_hose_wall_mounted_01 bark_debris_01""".split()
# meubles et matières des intérieurs (M19, accord du 23/12) : glTF 1k et matières 2k (couleur, normale DirectX, occlusion-rugosité-métal), à part dans assets/interieurs,
# que la construction de la ville ne lit pas (HORS_VILLE_ASSETS de generate.py). Lus par tools/commerces_blender.py et unreal/scripts/commerces.py.
INT_TEXTURES = """quatrefoil_jacquard_fabric velour_velvet patterned_plaster_wall herringbone_parquet wood_floor_worn marble_tiles brown_leather""".split()
INT_MODELS = """ArmChair_01 Sofa_01 sofa_02 sofa_03 GothicBed_01 GothicCabinet_01 GothicCommode_01 ClassicConsole_01 ClassicNightstand_01 CoffeeTable_01 Ottoman_01 Rockingchair_01 WoodenChair_01
WoodenTable_01 dining_table dining_chair_02 bar_chair_round_01 chinese_cabinet chinese_commode drawer_cabinet gallinera_table gallinera_chair mid_century_lounge_chair old_bed_frame
ornate_mirror_01 painted_wooden_cabinet painted_wooden_shelves round_wooden_table_01 side_table_01 vintage_cabinet_01 vintage_day_bed wooden_bookshelf_worn wooden_display_shelves_01
wooden_stool_01 CashRegister_01 ceiling_fan electric_stove Chandelier_01 Chandelier_02 Chandelier_03 brass_candleholders lantern_chandelier_01 desk_lamp_arm_01 vintage_oil_lamp
wooden_candlestick wine_bottles_01 brass_vase_01 brass_vase_02 brass_vase_03 antique_ceramic_vase_01 ceramic_vase_01 ceramic_vase_02 ceramic_vase_03 book_encyclopedia_set_01
fancy_picture_frame_01 fancy_picture_frame_02 hanging_picture_frame_01 hanging_picture_frame_02 mantel_clock_01 marble_bust_01 vintage_grandfather_clock_01 vintage_suitcase treasure_chest
throw_pillows_01 potted_plant_04 wall_clock wicker_basket_01 croissant carrot_cake strawberry_chocolate_cake boombox chess_set brass_goblets""".split()
SKIES = ["kloofendal_48d_partly_cloudy_puresky"]

# statuette de Clark Mills (1855), même composition que la statue de Jackson Square ; numérisée par la National Portrait Gallery
STATUE = "https://3d-api.si.edu/content/document/3d_package:80a9e13c-8e58-4b74-8482-63fd5ee197d8/resources/andrew-jackson-zinc-sculpture-150k-4096.glb"
PEOPLE = """Female_Adult_01 Female_Adult_02 Female_Adult_03 Female_Adult_05 Female_Adult_08 Female_Adult_13 Female_Adult_17
Male_Adult_01 Male_Adult_02 Male_Adult_04 Male_Adult_08 Male_Adult_11 Male_Adult_12 Male_Adult_14 Male_Adult_16
Female_Adult_04 Female_Adult_06 Female_Adult_07 Female_Adult_09 Female_Adult_10 Female_Adult_11 Female_Adult_12 Female_Adult_14 Female_Adult_15 Female_Adult_16
Male_Adult_03 Male_Adult_05 Male_Adult_06 Male_Adult_07 Male_Adult_09 Male_Adult_10 Male_Adult_13 Male_Adult_15 Male_Adult_17 Male_Adult_18 Male_Adult_19 Male_Adult_20 Male_Adult_21
Police_Male_01 Police_Female_01 Delivery_Male_01 Chef_Female_01 Construction_Male_01 Construction_Male_02 Female_Party_01 Female_Party_02
Sports_Female_01 Sports_Male_01 Business_Female_01 Business_Male_01 Business_Male_02 Gardener_Male_01 Security_Male_01""".split()
MOVES = """f_walk_neutral_01 f_walk_stroll_01 f_walk_slow_01 f_gestic_talk_neutral_01 f_gestic_talk_relaxed_01 f_idle_look_around_01 f_cell_phone_textmessage
f_sit_chair_idle_relaxed_01 m_walk_neutral_01 m_walk_stroll_01 m_walk_slow_01 m_gestic_talk_neutral_01 m_gestic_talk_relaxed_01 m_idle_look_around_01
m_cell_phone_textmessage m_sit_chair_idle_relaxed_01
f_walk_neutral_02 m_walk_neutral_02 f_walk_fast_01 m_walk_fast_01 f_walk_cool_01 m_walk_cool_01 f_walk_stroll_02 m_walk_stroll_02 f_walk_slow_02 m_walk_slow_02
f_walk_start m_walk_start f_walk_stop m_walk_stop f_idle_neutral_01 m_idle_neutral_01 f_idle_neutral_02 m_idle_neutral_02 f_idle_waiting_01 m_idle_waiting_01
f_idle_breathe_01 m_idle_breathe_01 f_idle_look_around_02 m_idle_look_around_02 f_gestic_talk_neutral_02 m_gestic_talk_neutral_02 f_gestic_talk_relaxed_02
m_gestic_talk_relaxed_02 f_cell_phone_talk_01 m_cell_phone_talk_01 f_drink_drinking m_drink_drinking f_drink_idle m_drink_idle f_hold_bag_idle_01
f_umbrella_idle_01 m_umbrella_idle_01 f_sit_table_idle_neutral_01 m_sit_table_idle_neutral_01 f_sit_table_idle_relaxed_01 m_sit_table_idle_relaxed_01
f_sit_chair_idle_neutral_01 m_sit_chair_idle_neutral_01 f_claphands_01 m_claphands_01 f_turn_left_60_to_walk m_turn_left_60_to_walk
f_turn_right_60_to_walk m_turn_right_60_to_walk""".split()


# gestes de conversation (écoute, approbation, refus, rires, haussements, saluts...), demandés le 20/12 : version sur place (« static »)
GESTES = """f_gestic_laugh_extreme f_gestic_laugh_loud f_gestic_laugh_low f_gestic_listen_accept_01 f_gestic_listen_accept_02 f_gestic_listen_accept_03
f_gestic_listen_accept_04 f_gestic_listen_accept_05 f_gestic_listen_angry_01 f_gestic_listen_deny_01 f_gestic_listen_deny_02 f_gestic_listen_deny_03
f_gestic_listen_deny_04 f_gestic_listen_deny_05 f_gestic_listen_excited_01 f_gestic_listen_left_01 f_gestic_listen_nervous_01
f_gestic_listen_neutral_01 f_gestic_listen_neutral_02 f_gestic_listen_neutral_03 f_gestic_listen_relaxed_01 f_gestic_listen_right_01
f_gestic_listen_sad_01 f_gestic_listen_self-assured_01 f_gestic_presentation_left_01 f_gestic_presentation_right_01 f_gestic_shrug_01
f_gestic_shrug_02 f_gestic_talk_angry_01 f_gestic_talk_cool f_gestic_talk_excited_01 f_gestic_talk_excited_02 f_gestic_talk_femalestressed_01
f_gestic_talk_left_01 f_gestic_talk_nervous_01 f_gestic_talk_nervous_02 f_gestic_talk_neutral_03 f_gestic_talk_right_01 f_gestic_talk_sad_01
f_gestic_talk_self-assured_01 f_gestic_talk_self-assured_02 f_gestic_thoughtful_01 f_idle_cough_01 f_idle_cough_02 f_idle_scratch_head_01
f_sit_chair_gestic_shrug_01 f_sit_chair_gestic_shrug_02 f_sit_chair_gestic_thoughtful f_sit_chair_idle_cough f_sit_chair_idle_scratch_head
f_sit_table_gestic_shrug_01 f_sit_table_gestic_shrug_02 f_sit_table_gestic_thoughtful f_sit_table_idle_cough f_sit_table_idle_scratch_head f_wave_01
f_wave_02 m_gestic_laugh_extreme m_gestic_laugh_loud m_gestic_laugh_low m_gestic_listen_accept_01 m_gestic_listen_accept_02 m_gestic_listen_accept_03
m_gestic_listen_accept_04 m_gestic_listen_accept_05 m_gestic_listen_angry_01 m_gestic_listen_deny_01 m_gestic_listen_deny_02 m_gestic_listen_deny_03
m_gestic_listen_deny_04 m_gestic_listen_deny_05 m_gestic_listen_deny_06 m_gestic_listen_excited_01 m_gestic_listen_left_01 m_gestic_listen_nervous_01
m_gestic_listen_neutral_01 m_gestic_listen_neutral_02 m_gestic_listen_neutral_03 m_gestic_listen_relaxed_01 m_gestic_listen_right_01
m_gestic_listen_sad_01 m_gestic_presentation_left_01 m_gestic_presentation_right_01 m_gestic_shrug_01 m_gestic_shrug_02 m_gestic_talk_cool
m_gestic_talk_excited_01 m_gestic_talk_left_01 m_gestic_talk_nervous_01 m_gestic_talk_neutral_03 m_gestic_talk_right_01 m_gestic_talk_sad_01
m_gestic_thoughtful_01 m_idle_cough_01 m_idle_cough_02 m_idle_scratch_head_01 m_idle_scratch_head_02 m_sit_chair_gestic_shrug_01
m_sit_chair_gestic_shrug_02 m_sit_chair_gestic_thoughtful m_sit_chair_idle_cough m_sit_chair_idle_scratch_head m_sit_table_gestic_shrug_01
m_sit_table_gestic_shrug_02 m_sit_table_gestic_thoughtful m_sit_table_idle_cough m_sit_table_idle_scratch_head m_wave_01 m_wave_02""".split()


def github():
    """Fichiers de la bibliothèque de personnages Rocketbox, avec leur empreinte Git."""
    r = urllib.request.Request("https://api.github.com/repos/microsoft/Microsoft-Rocketbox/git/trees/master?recursive=1", headers={"User-Agent": "cityforge-tool"})
    for x in json.load(urllib.request.urlopen(r, timeout=60))["tree"]:
        p = x["path"].split("/")
        f = {"url": HOSTS[2] + urllib.parse.quote(x["path"]), "size": x.get("size", 0), "git": x["sha"]}
        if len(p) > 4 and p[1] == "Avatars" and p[3] in PEOPLE and p[0] == "Assets" and p[-1].lower().endswith(
                ("_color.tga", "_normal.tga", p[3].lower() + ".fbx")):
            yield "people", p[3], f"people/{p[3]}/{p[-1]}", f
        elif p[:3] == ["Assets", "Animations", "all_animations_max_motextr_static"] and p[-1].split(".")[0] in GESTES and p[-1].endswith(".fbx"):
            yield "people", "gestes", f"people/gestes/{p[-1].split('.')[0]}.fbx", f
        elif p[:2] == ["Assets", "Animations"] and p[-1].split(".")[0] in MOVES and p[-1].endswith(".fbx"):
            yield "people", "mouvements", f"people/moves/{p[-1].split('.')[0]}.fbx", f


def intact(data, f):
    if "md5" in f:
        return hashlib.md5(data).hexdigest() == f["md5"]
    if "git" in f:
        return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == f["git"]
    return len(data) == f["size"]


def api(name):
    r = urllib.request.Request("https://api.polyhaven.com/files/" + name, headers={"User-Agent": "cityforge-tool"})
    return json.load(urllib.request.urlopen(r, timeout=60))


def wanted():
    """(catégorie, nom, chemin local, description du fichier) pour chaque fichier voulu."""
    names = [("textures", n) for n in TEXTURES] + [("models", n) for n in MODELS] + [("skies", n) for n in SKIES]
    with ThreadPoolExecutor(8) as ex:
        infos = list(ex.map(lambda k: api(k[1]), names))
    for (cat, n), d in zip(names, infos):
        if cat == "textures":
            for key, short in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("Displacement", "disp")):
                yield cat, n, f"{cat}/{n}/{short}.jpg", d[key]["2k"]["jpg"]
        elif cat == "models":
            g = d["gltf"]["1k"]["gltf"]
            yield cat, n, f"{cat}/{n}/{n}.gltf", g
            for rel, f in g["include"].items():
                yield cat, n, f"{cat}/{n}/{rel}", f
        else:
            yield cat, n, f"{cat}/{n}.hdr", d["hdri"]["4k"]["hdr"]
    yield "statue", "andrew-jackson", "statue/jackson.glb", {"url": STATUE, "size": 9260700}
    yield from {i[2]: i for i in github()}.values()


def wanted_interieurs():
    with ThreadPoolExecutor(8) as ex:
        tex, mod = list(ex.map(api, INT_TEXTURES)), list(ex.map(api, INT_MODELS))
    for n, d in zip(INT_TEXTURES, tex):
        for key, short in (("Diffuse", "diff"), ("nor_dx", "nor_dx"), ("arm", "arm")):
            yield "matières", n, f"interieurs/textures/{n}/{short}.jpg", d[key]["2k"]["jpg"]
    for n, d in zip(INT_MODELS, mod):
        g = d["gltf"]["1k"]["gltf"]
        yield "meubles", n, f"interieurs/models/{n}/{n}.gltf", g
        for rel, f in g["include"].items():
            yield "meubles", n, f"interieurs/models/{n}/{rel}", f


def fetch(item):
    _, _, rel, f = item
    dst = Path(os.path.abspath(OUT / rel))
    if OUT not in dst.parents or not f["url"].startswith(HOSTS):
        raise ValueError(f"chemin ou adresse inattendus : {rel} {f['url']}")
    if dst.exists() and intact(dst.read_bytes(), f):
        return
    r = urllib.request.Request(f["url"], headers={"User-Agent": "cityforge-tool"})
    for essai in range(5):                       # une coupure réseau ne doit pas tout arrêter
        try:
            data = urllib.request.urlopen(r, timeout=300).read()
            break
        except (OSError, http.client.IncompleteRead):
            if essai == 4:
                raise
            time.sleep(3 * (essai + 1))
    if not intact(data, f):
        raise ValueError(f"{rel} : fichier altéré")
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    items = list(wanted_interieurs() if "--interieurs" in sys.argv else wanted())
    tot = {}
    for cat, n, _, f in items:
        tot.setdefault((cat, n), [0, 0])
        tot[cat, n][0] += 1
        tot[cat, n][1] += f["size"]
    for (cat, n), (k, s) in tot.items():
        print(f"{cat:9} {n:38} {k:3} fichiers {s / 1e6:7.1f} Mo")
    print(f"TOTAL {len(items)} fichiers, {sum(f['size'] for *_, f in items) / 1e6:.0f} Mo")
    new = [i for i in items if not (OUT / i[2]).exists()]
    print(f"À TÉLÉCHARGER {len(new)} fichiers, {sum(i[3]['size'] for i in new) / 1e6:.0f} Mo")
    if "--fetch" in sys.argv:
        with ThreadPoolExecutor(6) as ex:
            list(ex.map(fetch, items))
        print("Téléchargés et vérifiés dans", OUT)


if __name__ == "__main__":
    main()
