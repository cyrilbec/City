"""Saut, franchissement et chutes de Camille : animations copiées du Game Animation Sample (mêmes chemins). Racine verrouillée et rejouée par le C++
(`VCInteractions/VCChute.cpp`), comme celles de banc. Journal : durée, trajectoire de la racine, hauteur du bassin.

    UnrealEditor-Cmd.exe VieuxCarre.uproject -run=pythonscript -script=unreal/scripts/chutes.py -nullrhi
"""
import unreal

D = "/Game/Characters/UEFN_Mannequin/Animations/"
N = ["Jump/M_Relaxed_Jump_F_Start_Stand_Lfoot", "Jump/M_Neutral_Jump_F_Start_Run_Lfoot", "Jump/M_Relaxed_Jump_Loop_Fall", "Jump/M_Relaxed_Jump_F_Land_Stand_Light_Lfoot",
     "Jump/M_Relaxed_Jump_F_Land_Stand_Heavy_Lfoot", "Jump/M_Neutral_Jump_F_Land_Run_Light_Lfoot", "Jump/M_Neutral_Jump_F_Land_Run_Heavy_Lfoot", "Jump/M_Neutral_Jump_F_Land_Roll_Lfoot",
     "Ragdoll/M_ragdoll_flail_legsFirst", "Ragdoll/M_ragdoll_getup_stand_F", "Traversal/Vault/M_Relaxed_Traversal_Vault_1_0_stand_F_Lfoot", "Traversal/Vault/M_Relaxed_Traversal_Vault_1_0_run_F_Lfoot"]
for n in N:
    a = unreal.load_asset(D + n)
    if not a:
        unreal.log_error(f"[chutes] ABSENT {n}")
        continue
    a.set_editor_property("enable_root_motion", True)
    a.set_editor_property("force_root_lock", True)
    unreal.EditorAssetLibrary.save_loaded_asset(a)
    L, t, S = a.get_play_length(), 0.0, []
    while t <= L:
        r, p, f = (unreal.AnimationLibrary.get_bone_pose_for_time(a, o, t, False) for o in ("root", "pelvis", "head"))
        S.append(f"{t:.2f}:{r.translation.x:.0f},{r.translation.y:.0f},{r.translation.z:.0f},{r.rotation.rotator().yaw:.0f}|{p.translation.z:.0f}")
        t += max(.1, L / 24)
    unreal.log_warning(f"[chutes] {n.split('/')[-1]} {L:.2f} s, t:racine x,y,z,lacet|bassin z : " + " ".join(S))
