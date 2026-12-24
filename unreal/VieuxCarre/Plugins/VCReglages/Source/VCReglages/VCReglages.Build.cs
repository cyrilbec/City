// Greffon VCReglages : menu de réglages en jeu (touche O), voir docs/UNREAL.md, « Menu de réglages ».
using UnrealBuildTool;

public class VCReglages : ModuleRules
{
	public VCReglages(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "Json", "RHI", "RenderCore", "ImageCore", "VCChargement" });
	}
}
