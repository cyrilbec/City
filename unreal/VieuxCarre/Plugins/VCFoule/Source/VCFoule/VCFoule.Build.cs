// Greffon VCFoule : évitement local des passants (chantier M4) et regard de Camille et des passants (M3), sous-système du monde de jeu, sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCFoule : ModuleRules
{
	public VCFoule(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
