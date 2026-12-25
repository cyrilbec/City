// Route du fleuve (docs/FLEUVE.md).
using UnrealBuildTool;

public class VCFleuve : ModuleRules
{
	public VCFleuve(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "VCCourse" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "RHI", "RenderCore", "VCMeteo", "VCChargement", "VCMenu" });
	}
}
