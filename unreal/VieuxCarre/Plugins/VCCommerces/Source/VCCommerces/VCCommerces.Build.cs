// Intérieurs chargés à l’approche : voir docs/UNREAL.md, « Commerces et appartements ».
using UnrealBuildTool;

public class VCCommerces : ModuleRules
{
	public VCCommerces(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
