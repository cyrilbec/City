"""Liste les acteurs dont la boîte englobe un point (VC_POINT = "x,y,z" en cm Unreal, rayon VC_RAYON cm) : maillage, matériaux. Essais seulement."""
import os
import unreal

p = [float(v) for v in os.environ["VC_POINT"].split(",")]
r = float(os.environ.get("VC_RAYON") or 60)
unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).load_level("/Game/Ville/L_VieuxCarre")
lb = unreal.WorldPartitionBlueprintLibrary
lb.load_actors([d.guid for d in lb.get_actor_descs()])
out = []
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    o, e = a.get_actor_bounds(False)
    if abs(o.x - p[0]) <= e.x + r and abs(o.y - p[1]) <= e.y + r and abs(o.z - p[2]) <= e.z + r and e.x < 40000:
        l = [a.get_actor_label(), a.get_class().get_name()]
        for c in a.get_components_by_class(unreal.StaticMeshComponent):
            l.append(str(c.static_mesh.get_name() if c.static_mesh else None))
            l.append([m.get_name() if m else None for m in c.get_materials()])
        out.append(l)
open(os.environ["VC_SORTIE_SONDE"], "w", encoding="utf-8").write("\n".join(str(x) for x in out))
