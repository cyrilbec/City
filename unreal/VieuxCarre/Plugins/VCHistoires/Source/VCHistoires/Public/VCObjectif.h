// Un type d'objectif est une classe dérivée de FVCObjectif, inscrite par VC_OBJECTIF. Ajouter un genre (course en voiture, bagarre, pirogue...)
// = ajouter un fichier .cpp (ici ou dans un autre greffon) : ni le moteur d'histoires ni les histoires existantes ne changent.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "Templates/SharedPointer.h"

class FVCJeu;

class VCHISTOIRES_API FVCObjectif : public TSharedFromThis<FVCObjectif>
{
public:
	virtual ~FVCObjectif() = default;

	/** L'étape commence : ses présences sont déjà dans le monde. */
	virtual void Entrer(FVCJeu& J) {}
	/** À chaque image ; appeler J.Reussir() ou J.Echouer(raison). */
	virtual void Tick(FVCJeu& J, float Dt) {}
	/** L'étape se termine (réussie, ratée ou abandonnée) : tout rendre. */
	virtual void Sortir(FVCJeu& J) {}
	/** À la place de Tick tant qu'une conversation de l'histoire est ouverte (réglages de la caméra). */
	virtual void EnConversation(FVCJeu& J) {}
	/** Touche F : vrai si l'objectif l'a prise. */
	virtual bool Touche(FVCJeu& J) { return false; }
	/** Touche de passage (Entrée, Espace, B à la manette) : scènes jouées. */
	virtual bool Passer(FVCJeu& J) { return false; }
	/** Invite affichée en bas (« F  Examiner »), vide : aucune. */
	virtual FString Invite(FVCJeu& J) { return FString(); }
	/** Ligne sous l'objectif (distance, compte...). */
	virtual FString Detail(FVCJeu& J) { return FString(); }
	/** Point à montrer sur la boussole et la carte. */
	virtual bool Cible(FVCJeu& J, FVector& P) { return false; }
	/** Essai scripté : faire avancer l'objectif en jouant (marcher, parler, appuyer sur F). */
	virtual void Essai(FVCJeu& J, float Dt) {}

	/** Les clés de l'étape (posé par le moteur avant Entrer). */
	TSharedPtr<FJsonObject> Cfg;
};

using FVCFabriqueObjectif = TFunction<TSharedRef<FVCObjectif>()>;

VCHISTOIRES_API void VCEnregistrerObjectif(const FName& Type, FVCFabriqueObjectif Fabrique);
VCHISTOIRES_API TSharedPtr<FVCObjectif> VCCreerObjectif(const FName& Type);

struct FVCInscriptionObjectif
{
	FVCInscriptionObjectif(const TCHAR* Type, FVCFabriqueObjectif F) { VCEnregistrerObjectif(FName(Type), MoveTemp(F)); }
};

/** VC_OBJECTIF("suivre", FObjSuivre, "qui chemin", "vitesse attendre perdu") : les deux dernières chaînes (clés obligatoires puis facultatives)
 *  sont lues dans les sources par tools/verif_histoires.py. */
#define VC_OBJECTIF(Type, Classe, ClesRequises, ClesFacultatives) \
	static const FVCInscriptionObjectif VCInscrit_##Classe(TEXT(Type), []() -> TSharedRef<FVCObjectif> { return MakeShared<Classe>(); });
