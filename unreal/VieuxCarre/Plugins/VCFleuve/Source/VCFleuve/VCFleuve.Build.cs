// Route du fleuve (docs/FLEUVE.md).
using UnrealBuildTool;

public class VCFleuve : ModuleRules
{
	public VCFleuve(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "VCCourse", "VCMonde" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "VCMeteo", "VCChargement", "VCMenu" });
	}
}
