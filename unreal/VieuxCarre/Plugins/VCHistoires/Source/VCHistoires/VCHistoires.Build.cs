// Histoires à étapes (docs/HISTOIRES.md). Le moteur (VCHistoiresSousSysteme, VCMonde) ne connaît aucun type d'objectif : ils s'inscrivent eux-mêmes
// (VC_OBJECTIF, Public/VCObjectif.h), d'ici ou d'un autre greffon qui dépend de celui-ci.
using UnrealBuildTool;

public class VCHistoires : ModuleRules
{
	public VCHistoires(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "VCInteractions", "VCAnimaux" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "ImageCore", "RenderCore", "RHI", "ApplicationCore",
			"VCChargement", "VCReglages", "VCDialogue", "VCCarte", "VCMenu", "VCMeteo", "VCBayou", "VCGarden" });
	}
}
