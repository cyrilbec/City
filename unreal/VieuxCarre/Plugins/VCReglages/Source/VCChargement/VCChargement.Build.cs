// Écran de chargement : chargé très tôt (PreLoadingScreen), sans objet Unreal, dessiné par le fil de Slate pendant que le jeu charge.
using UnrealBuildTool;

public class VCChargement : ModuleRules
{
	public VCChargement(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Slate", "SlateCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "MoviePlayer", "ImageCore", "ImageWrapper" });
	}
}
