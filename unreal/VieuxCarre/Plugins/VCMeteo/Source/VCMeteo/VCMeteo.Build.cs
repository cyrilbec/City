// Temps qu'il fait : voir docs/UNREAL.md, « Météo ».
using UnrealBuildTool;

public class VCMeteo : ModuleRules
{
	public VCMeteo(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
