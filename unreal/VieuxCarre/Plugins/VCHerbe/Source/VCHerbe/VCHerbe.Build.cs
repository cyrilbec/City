// Herbe de la grande carte (docs/OUTILS_MONDE.md).
using UnrealBuildTool;

public class VCHerbe : ModuleRules
{
	public VCHerbe(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
