// Enveloppe de dialogue.dll (interface C décrite dans dialogue/src/ffi.rs et dialogue/LISEZMOI.md).
// Chaque fonction renvoie des FString : la chaîne de la bibliothèque est copiée puis toujours rendue par vc_chaine_liberer.
// Rien ici n'est sûr entre fils : le sous-système n'appelle ce qui génère du texte que depuis son fil de travail, un appel à la fois.
#pragma once

#include "CoreMinimal.h"

class FVCDialogueDll
{
public:
	~FVCDialogueDll();

	/** Ouvre dialogue.dll (une seule fois) et lit ses fonctions. Faux et message dans Erreur si un export manque. */
	bool Ouvrir(const FString& CheminDll, FString& Erreur);
	bool EstOuverte() const { return Handle != nullptr; }

	/** Cerveau (modèle chargé) : nul en cas d'échec, message JSON de la bibliothèque dans Erreur. */
	void* CerveauCharger(const FString& CheminModele, uint32 CouchesGpu, uint32 Fils, FString& Erreur);
	void CerveauLiberer(void* Cerveau);

	void* OuvrirPersonnage(const FString& FicheJson, const FString& Sauvegarde, FString& Erreur);
	void* OuvrirPassant(uint64 Graine, const FString& Activite, const FString& Profil, const FString& ApparenceJson, const FString& Sauvegarde);
	FString Fiche(void* Conv);
	FString Dire(void* Cerveau, void* Conv, const FString& SituationJson, const FString& Replique);
	/** Calcule d'avance fiche, consignes et échanges (dans le fil de travail, comme Dire). */
	FString Preparer(void* Cerveau, void* Conv, const FString& SituationJson);
	/** Réplique en train de s'écrire : sûr depuis n'importe quel fil, même pendant Dire ou Preparer. */
	FString Partiel(void* Cerveau);
	FString Memoire(void* Conv);
	/** Ferme et libère la conversation (Conv n'est plus utilisable ensuite). */
	FString Fermer(void* Cerveau, void* Conv);
	FString Apercevoir(const FString& Sauvegarde, const FString& Personnage, const FString& SituationJson, const FString& Quoi);
	FString PersonnagesPresents(const FString& DossierPersonnages, const FString& Jour, const FString& Heure);

private:
	using FChaine = char*;
	using FCerveauCharger = void* (*)(const char*, uint32, uint32, char**);
	using FCerveauLiberer = void (*)(void*);
	using FOuvrir = void* (*)(const char*, const char*, char**);
	using FOuvrirPassant = void* (*)(uint64, const char*, const char*, const char*, const char*);
	using FFiche = char* (*)(const void*);
	using FPreparer = char* (*)(void*, void*, const char*);
	using FDire = char* (*)(void*, void*, const char*, const char*);
	using FFermer = char* (*)(void*, void*);
	using FApercevoir = char* (*)(const char*, const char*, const char*, const char*);
	using FPresents = char* (*)(const char*, const char*, const char*);
	using FLiberer = void (*)(char*);

	/** Copie en FString (UTF-8) puis libère. */
	FString Prendre(char* Chaine);

	void* Handle = nullptr;
	FCerveauCharger pCerveauCharger = nullptr;
	FCerveauLiberer pCerveauLiberer = nullptr;
	FOuvrir pOuvrir = nullptr;
	FOuvrirPassant pOuvrirPassant = nullptr;
	FFiche pFiche = nullptr;
	FDire pDire = nullptr;
	FPreparer pPreparer = nullptr;
	FFiche pPartiel = nullptr;
	FFiche pMemoire = nullptr;
	FFermer pFermer = nullptr;
	FApercevoir pApercevoir = nullptr;
	FPresents pPresents = nullptr;
	FLiberer pLiberer = nullptr;
};
