// Greffon VCAmbiance : petites choses qui bougent dans le Vieux Carré (voir unreal/scripts/ambiance.py), sans dépendance hors du moteur.
using UnrealBuildTool;

public class VCAmbiance : ModuleRules
{
	public VCAmbiance(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] { "Json" });
	}
}
