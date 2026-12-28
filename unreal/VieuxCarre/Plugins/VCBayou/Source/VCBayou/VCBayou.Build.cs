// Bayou jouable : voir docs/BAYOU.md.
using UnrealBuildTool;

public class VCBayou : ModuleRules
{
	public VCBayou(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "VCMonde" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json", "InputCore", "Slate", "SlateCore", "RHI", "RenderCore", "VCInteractions", "VCMeteo", "VCChargement", "VCAnimaux" });
	}
}
