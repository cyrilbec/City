// Greffon VCDialogue : enveloppe de dialogue.dll (moteur de dialogue en Rust, dossier dialogue/ du dépôt).
// La bibliothèque n'est pas liée : elle est ouverte à la première conversation (FPlatformProcess::GetDllHandle),
// donc ni l'éditeur ni les commandlets de la chaîne d'import ne la chargent.
using System.IO;
using UnrealBuildTool;

public class VCDialogue : ModuleRules
{
	public VCDialogue(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "DeveloperSettings" });
		PrivateDependencyModuleNames.AddRange(new string[] { "InputCore", "Slate", "SlateCore", "Json", "ApplicationCore", "ImageCore", "CinematicCamera", "VCChargement" });

		// Racine du dépôt (Plugins/VCDialogue -> Plugins -> VieuxCarre -> unreal -> dépôt) : chemins par défaut
		// de dialogue.dll, du modèle, de llama.cpp et de city.json. Réglables dans les réglages du projet ou par variables d'environnement.
		string Depot = Path.GetFullPath(Path.Combine(PluginDirectory, "..", "..", "..", "..")).Replace('\\', '/');
		PrivateDefinitions.Add("VC_DEPOT_DEFAUT=TEXT(\"" + Depot + "\")");
	}
}
