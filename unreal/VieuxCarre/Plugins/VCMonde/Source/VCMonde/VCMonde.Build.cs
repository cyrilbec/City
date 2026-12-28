// Pose commune des quartiers de la grande carte : voir docs/STRUCTURE.md.
using UnrealBuildTool;

public class VCMonde : ModuleRules
{
	public VCMonde(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "VCChargement" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore", "RHI", "RenderCore", "VCMeteo" });
	}
}
