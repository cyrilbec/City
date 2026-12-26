// Zone montagneuse (docs/MONTAGNE.md).
using UnrealBuildTool;

public class VCMontagne : ModuleRules
{
	public VCMontagne(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "VCCourse" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "RHI", "RenderCore", "VCMeteo", "VCChargement", "VCMenu" });
	}
}
