// Moteur de l'histoire : voir docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md.
using UnrealBuildTool;

public class VCHistoire : ModuleRules
{
	public VCHistoire(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Slate", "SlateCore", "InputCore", "ApplicationCore", "CinematicCamera", "ImageWrapper", "RenderCore", "VCMonde", "VCChargement" });
	}
}
