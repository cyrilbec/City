// Greffon VCVisage : visage vivant des passants, sous-système du monde de jeu, sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCVisage : ModuleRules
{
	public VCVisage(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
