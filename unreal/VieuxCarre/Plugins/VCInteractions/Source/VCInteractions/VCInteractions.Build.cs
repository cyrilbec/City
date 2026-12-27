// Greffon VCInteractions : interactions de Camille (chantier M6), sous-système du monde de jeu, dépend de VCAnimaux (rencontres) et de VCChargement (habillage des textes).
using UnrealBuildTool;

public class VCInteractions : ModuleRules
{
	public VCInteractions(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "AnimGraphRuntime", "AnimationCore", "IKRig", "MeshDescription", "SkeletalMeshDescription", "StaticMeshDescription", "ClothingSystemRuntimeInterface", "ChaosClothAssetEngine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "InputCore", "Slate", "SlateCore", "RHI", "RenderCore", "VCAnimaux", "VCChargement" });
	}
}
