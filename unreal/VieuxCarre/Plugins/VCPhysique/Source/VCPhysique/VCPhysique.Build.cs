// Greffon VCPhysique : ragdoll actif (chantier M29), sous-systeme du monde de jeu, sans dependance hors du moteur ni des autres greffons.
using UnrealBuildTool;

public class VCPhysique : ModuleRules
{
	public VCPhysique(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "PhysicsCore" });
	}
}
