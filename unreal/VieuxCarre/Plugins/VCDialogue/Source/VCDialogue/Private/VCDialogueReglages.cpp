#include "VCDialogueReglages.h"

#include "HAL/PlatformMisc.h"
#include "Misc/Paths.h"

UVCDialogueReglages::UVCDialogueReglages()
{
	CategoryName = TEXT("Game");
	SectionName = TEXT("VC Dialogue");
}

namespace
{
	FString Choisir(const FString& Reglage, const TCHAR* Variable, const FString& Defaut)
	{
		if (!Reglage.IsEmpty())
		{
			return Reglage;
		}
		const FString V = FPlatformMisc::GetEnvironmentVariable(Variable);
		return V.IsEmpty() ? Defaut : V;
	}
}

FString UVCDialogueReglages::Depot()
{
	const FString V = FPlatformMisc::GetEnvironmentVariable(TEXT("VC_DEPOT"));
	return V.IsEmpty() ? FString(VC_DEPOT_DEFAUT) : V;
}

FString UVCDialogueReglages::Dll() const
{
	return Choisir(CheminDll, TEXT("VC_DIALOGUE_DLL"), Depot() / TEXT("dialogue/target/release/dialogue.dll"));
}

FString UVCDialogueReglages::Modele() const
{
	return Choisir(CheminModele, TEXT("VC_DIALOGUE_MODELE"), Depot() / TEXT("dialogue/modeles/Mistral-Nemo-Instruct-2407-Q4_K_M.gguf"));
}

FString UVCDialogueReglages::Llama() const
{
	return Choisir(DossierLlama, TEXT("VC_LLAMA"), Depot() / TEXT("dialogue/llama/b13512"));
}

FString UVCDialogueReglages::Personnages() const
{
	return Choisir(DossierPersonnages, TEXT("VC_DIALOGUE_PERSONNAGES"), Depot() / TEXT("dialogue/personnages"));
}

FString UVCDialogueReglages::Ville() const
{
	return Choisir(DossierVille, TEXT("VC_DIALOGUE_VILLE"), Depot() / TEXT("out/vieux_carre"));
}

FString UVCDialogueReglages::DossierPartie() const
{
	const FString P = Choisir(Partie, TEXT("VC_DIALOGUE_PARTIE"), FString());
	const FString Base = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Dialogue"));
	return P.IsEmpty() ? Base : Base / P;
}

int32 UVCDialogueReglages::Couches() const
{
	const FString V = FPlatformMisc::GetEnvironmentVariable(TEXT("VC_COUCHES_GPU"));
	return V.IsEmpty() ? CouchesGpu : FCString::Atoi(*V);
}

float UVCDialogueReglages::IpsCalcul() const
{
	const FString V = FPlatformMisc::GetEnvironmentVariable(TEXT("VC_DIALOGUE_IPS"));
	return V.IsEmpty() ? ImagesParSecondeCalcul : FCString::Atof(*V);
}
