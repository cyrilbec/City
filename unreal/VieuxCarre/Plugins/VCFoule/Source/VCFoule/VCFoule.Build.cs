// Greffon VCFoule : évitement local des passants (chantier M4), sous-système du monde de jeu, sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCFoule : ModuleRules
{
	public VCFoule(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
	}
}
