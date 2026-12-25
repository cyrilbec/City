// Conduite et course (docs/UNREAL.md, « Conduite et course »). Le véhicule et les obstacles (Public/) ne connaissent pas les histoires ;
// VCObjCourse.cpp les branche sur elles par VC_OBJECTIF.
using UnrealBuildTool;

public class VCCourse : ModuleRules
{
	public VCCourse(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "VCHistoires", "VCFoule" });
	}
}
