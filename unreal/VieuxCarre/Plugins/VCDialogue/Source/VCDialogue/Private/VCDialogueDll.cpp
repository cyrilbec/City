#include "VCDialogueDll.h"

#include "HAL/PlatformProcess.h"
#include "Misc/Paths.h"

namespace
{
	/** Chaîne UTF-8 terminée par zéro, vivante le temps de l'appel (nulle si la chaîne est vide et que Nul est vrai). */
	struct FUtf8
	{
		FTCHARToUTF8 Conv;
		bool bNul;
		FUtf8(const FString& S, bool Nul = false) : Conv(*S), bNul(Nul && S.IsEmpty()) {}
		const char* operator*() const { return bNul ? nullptr : Conv.Get(); }
	};
}

FVCDialogueDll::~FVCDialogueDll()
{
	// La bibliothèque reste ouverte jusqu'à la fin du processus : llama.cpp et ses fils de calcul peuvent encore y vivre.
}

bool FVCDialogueDll::Ouvrir(const FString& CheminDll, FString& Erreur)
{
	if (Handle)
	{
		return true;
	}
	if (!FPaths::FileExists(CheminDll))
	{
		Erreur = FString::Printf(TEXT("dialogue.dll introuvable : %s"), *CheminDll);
		return false;
	}
	FPlatformProcess::PushDllDirectory(*FPaths::GetPath(CheminDll));
	void* H = FPlatformProcess::GetDllHandle(*CheminDll);
	FPlatformProcess::PopDllDirectory(*FPaths::GetPath(CheminDll));
	if (!H)
	{
		Erreur = FString::Printf(TEXT("impossible d'ouvrir %s"), *CheminDll);
		return false;
	}
	bool bOk = true;
	auto Lire = [&](auto& Ptr, const TCHAR* Nom)
	{
		Ptr = reinterpret_cast<std::remove_reference_t<decltype(Ptr)>>(FPlatformProcess::GetDllExport(H, Nom));
		if (!Ptr)
		{
			bOk = false;
			Erreur += FString::Printf(TEXT("export absent : %s ; "), Nom);
		}
	};
	Lire(pCerveauCharger, TEXT("vc_cerveau_charger_avec"));
	Lire(pCerveauLiberer, TEXT("vc_cerveau_liberer"));
	Lire(pOuvrir, TEXT("vc_dialogue_ouvrir"));
	Lire(pOuvrirPassant, TEXT("vc_dialogue_ouvrir_passant"));
	Lire(pFiche, TEXT("vc_dialogue_fiche"));
	Lire(pDire, TEXT("vc_dialogue_dire"));
	Lire(pPreparer, TEXT("vc_dialogue_preparer"));
	Lire(pPartiel, TEXT("vc_dialogue_partiel"));
	Lire(pMemoire, TEXT("vc_dialogue_memoire"));
	Lire(pFermer, TEXT("vc_dialogue_fermer"));
	Lire(pApercevoir, TEXT("vc_dialogue_apercevoir"));
	Lire(pPresents, TEXT("vc_personnages_presents"));
	Lire(pLiberer, TEXT("vc_chaine_liberer"));
	if (!bOk)
	{
		FPlatformProcess::FreeDllHandle(H);
		return false;
	}
	Handle = H;
	return true;
}

FString FVCDialogueDll::Prendre(char* Chaine)
{
	if (!Chaine)
	{
		return TEXT("{\"ok\": false, \"erreur\": \"réponse nulle de dialogue.dll\"}");
	}
	FString S = FString(UTF8_TO_TCHAR(Chaine));
	pLiberer(Chaine);
	return S;
}

void* FVCDialogueDll::CerveauCharger(const FString& CheminModele, uint32 CouchesGpu, uint32 Fils, FString& Erreur)
{
	char* Err = nullptr;
	void* C = pCerveauCharger(*FUtf8(CheminModele), CouchesGpu, Fils, &Err);
	if (Err)
	{
		Erreur = Prendre(Err);
	}
	return C;
}

void FVCDialogueDll::CerveauLiberer(void* Cerveau)
{
	if (Cerveau)
	{
		pCerveauLiberer(Cerveau);
	}
}

void* FVCDialogueDll::OuvrirPersonnage(const FString& FicheJson, const FString& Sauvegarde, FString& Erreur)
{
	char* Err = nullptr;
	void* C = pOuvrir(*FUtf8(FicheJson), *FUtf8(Sauvegarde, true), &Err);
	if (Err)
	{
		Erreur = Prendre(Err);
	}
	return C;
}

void* FVCDialogueDll::OuvrirPassant(uint64 Graine, const FString& Activite, const FString& Profil, const FString& ApparenceJson, const FString& Sauvegarde)
{
	return pOuvrirPassant(Graine, *FUtf8(Activite), *FUtf8(Profil, true), *FUtf8(ApparenceJson, true), *FUtf8(Sauvegarde, true));
}

FString FVCDialogueDll::Fiche(void* Conv)
{
	return Prendre(pFiche(Conv));
}

FString FVCDialogueDll::Dire(void* Cerveau, void* Conv, const FString& SituationJson, const FString& Replique)
{
	return Prendre(pDire(Cerveau, Conv, *FUtf8(SituationJson), *FUtf8(Replique)));
}

FString FVCDialogueDll::Preparer(void* Cerveau, void* Conv, const FString& SituationJson)
{
	return Prendre(pPreparer(Cerveau, Conv, *FUtf8(SituationJson)));
}

FString FVCDialogueDll::Partiel(void* Cerveau)
{
	return Prendre(pPartiel(Cerveau));
}

FString FVCDialogueDll::Memoire(void* Conv)
{
	return Prendre(pMemoire(Conv));
}

FString FVCDialogueDll::Fermer(void* Cerveau, void* Conv)
{
	return Prendre(pFermer(Cerveau, Conv));
}

FString FVCDialogueDll::Apercevoir(const FString& Sauvegarde, const FString& Personnage, const FString& SituationJson, const FString& Quoi)
{
	return Prendre(pApercevoir(*FUtf8(Sauvegarde), *FUtf8(Personnage), *FUtf8(SituationJson), *FUtf8(Quoi, true)));
}

FString FVCDialogueDll::PersonnagesPresents(const FString& DossierPersonnages, const FString& Jour, const FString& Heure)
{
	return Prendre(pPresents(*FUtf8(DossierPersonnages), *FUtf8(Jour), *FUtf8(Heure)));
}
