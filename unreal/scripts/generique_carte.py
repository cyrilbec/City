"""Carte d'essai minimale des animations génériques : un sol plat, un soleil, un ciel, un départ. Rien d'autre.

Crée (ou recrée) `/Game/Essais/L_EssaiAnim` ; `L_Bayou` n'est que lue (pour son mode de jeu). Les objets et les personnages de l'essai sont posés
par le jeu (`data/anim_generique/essai.json`, mêmes coordonnées qu'au village), voir docs/ANIMATIONS_GENERIQUES.md, « Essayer vite ».

    UnrealEditor-Cmd.exe <projet> -run=pythonscript -script=E:/Cities/CityGame/unreal/scripts/generique_carte.py -nullrhi -unattended
"""
import unreal

CARTE = "/Game/Essais/L_EssaiAnim"
# le secteur de l'essai, au village (475 m, 140 m du plan), posé ici DECALAGE mètres plus loin en x : sur une carte autre que L_Bayou, le jeu pose
# aussi les commerces et la foule du Vieux Carré aux mêmes coordonnées (lancer le jeu avec -VCGeneriqueDecalage=2000)
DECALAGE = 2000.0
CENTRE = unreal.Vector(47600.0 + DECALAGE * 100.0, -14100.0, 0.0)


def log(*a):
    unreal.log_warning("[carte] " + " ".join(str(x) for x in a))


niveaux = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
acteurs = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
editeur = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)

niveaux.load_level("/Game/Bayou/L_Bayou")
mode = editeur.get_editor_world().get_world_settings().get_editor_property("default_game_mode")
log("mode de jeu du village :", mode.get_path_name() if mode else None)

if unreal.EditorAssetLibrary.does_asset_exist(CARTE):
    niveaux.load_level(CARTE)
    for a in acteurs.get_all_level_actors():
        acteurs.destroy_actor(a)
else:
    niveaux.new_level(CARTE)
monde = editeur.get_editor_world()
monde.get_world_settings().set_editor_property("default_game_mode", mode)

sol = acteurs.spawn_actor_from_class(unreal.StaticMeshActor, CENTRE + unreal.Vector(0, 0, -50.0))
if sol is None:
    raise RuntimeError(f"pas d'acteur posé, carte ouverte : {monde.get_path_name()}")
sol.static_mesh_component.set_static_mesh(unreal.load_asset("/Engine/BasicShapes/Cube"))
sol.set_actor_scale3d(unreal.Vector(60.0, 60.0, 1.0))
soleil = acteurs.spawn_actor_from_class(unreal.DirectionalLight, CENTRE + unreal.Vector(0, 0, 800.0), unreal.Rotator(0.0, -48.0, 35.0))
soleil.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
soleil.light_component.set_editor_property("atmosphere_sun_light", True)
acteurs.spawn_actor_from_class(unreal.SkyAtmosphere, CENTRE)
ciel = acteurs.spawn_actor_from_class(unreal.SkyLight, CENTRE + unreal.Vector(0, 0, 500.0))
ciel.light_component.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
ciel.light_component.set_editor_property("real_time_capture", True)
acteurs.spawn_actor_from_class(unreal.PlayerStart, CENTRE + unreal.Vector(-600.0, 0.0, 120.0))
log("enregistrée :", niveaux.save_current_level(), CARTE)
