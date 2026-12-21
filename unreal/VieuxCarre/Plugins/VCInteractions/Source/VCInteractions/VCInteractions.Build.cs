// Greffon VCInteractions : interactions de Camille (chantier M6), sous-système du monde de jeu, sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCInteractions : ModuleRules
{
	public VCInteractions(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "InputCore", "Slate", "SlateCore" });
	}
}
