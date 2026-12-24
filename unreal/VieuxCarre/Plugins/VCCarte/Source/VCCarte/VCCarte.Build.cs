// Carte, boussole et noms des lieux : voir docs/UNREAL.md, « Carte et boussole ».
using UnrealBuildTool;

public class VCCarte : ModuleRules
{
	public VCCarte(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "Json", "ImageWrapper", "ImageCore", "VCChargement", "VCReglages" });
	}
}
