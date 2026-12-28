// Garden District praticable : voir docs/GARDEN.md.
using UnrealBuildTool;

public class VCGarden : ModuleRules
{
	public VCGarden(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "VCMonde" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "InputCore", "VCMeteo", "VCChargement" });
	}
}
