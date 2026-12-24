// Greffon VCSons : sons du quartier (chantier S1), sous-système du monde de jeu, sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCSons : ModuleRules
{
	public VCSons(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "AudioMixer", "SignalProcessing" });
	}
}
