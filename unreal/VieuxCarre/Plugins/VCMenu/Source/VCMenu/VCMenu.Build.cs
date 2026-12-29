// Menu principal et menu de pause (Échap) : voir docs/UNREAL.md, « Menu principal et chargement ».
using UnrealBuildTool;

public class VCMenu : ModuleRules
{
	public VCMenu(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Slate", "SlateCore" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Json", "RHI", "VCChargement", "VCDialogue", "VCHistoire", "VCMeteo", "VCReglages" });
	}
}
