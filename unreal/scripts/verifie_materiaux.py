"""Recompile les maîtres dans une session avec rendu (-AllowCommandletRendering) pour lire les erreurs de shader dans le journal."""
import time
import unreal

MEL = unreal.MaterialEditingLibrary
for nom in ("M_Surface", "M_BoisPeint", "M_Plaque", "M_Vegetal", "M_Emissif", "M_Vitrine", "M_Verre"):
    m = unreal.load_asset(f"/Game/Ville/Materiaux/{nom}")
    t = time.time()
    MEL.recompile_material(m)
    try:
        unreal.AssetCompilingManager.get().finish_all_compilation()
    except Exception as e:
        print("pas de finish_all_compilation : " + str(e)[:80], flush=True)
    print(f"[verifie] {nom} recompilé en {time.time() - t:.1f} s", flush=True)
    try:
        print(f"[verifie] {nom} stats : {MEL.get_statistics(m)}", flush=True)
    except Exception as e:
        print("stats : " + str(e)[:80], flush=True)
