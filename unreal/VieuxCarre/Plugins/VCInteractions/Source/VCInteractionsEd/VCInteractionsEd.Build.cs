// Partie éditeur de VCInteractions : le nœud du graphe d'animation « VCBras » (voir VCBras.h), pour que les ABP puissent le porter.
using UnrealBuildTool;

public class VCInteractionsEd : ModuleRules
{
	public VCInteractionsEd(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "AnimGraph", "BlueprintGraph", "AnimGraphRuntime", "VCInteractions" });
	}
}
