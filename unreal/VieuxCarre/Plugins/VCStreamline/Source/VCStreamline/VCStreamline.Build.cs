// Greffon VCStreamline : génération d'images DLSS, voir docs/UNREAL.md, « Génération d'images ».
using UnrealBuildTool;

public class VCStreamline : ModuleRules
{
	public VCStreamline(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core" });
	}
}
