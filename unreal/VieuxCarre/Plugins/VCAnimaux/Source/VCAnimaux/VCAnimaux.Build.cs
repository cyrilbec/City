// Greffon VCAnimaux : chiens en laisse, chats, pigeons et mouettes (voir unreal/scripts/animaux.py) ; la laisse est un câble du moteur.
using UnrealBuildTool;

public class VCAnimaux : ModuleRules
{
	public VCAnimaux(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "CableComponent", "Json" });
		PrivateIncludePathModuleNames.Add("VCFoule");             // VCVolOiseau.h seulement (tout en ligne) : pas de lien entre les deux greffons
	}
}
