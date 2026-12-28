// Petits outils partagés par les greffons des quartiers : lecture du JSON, chemins des assets, courbes de l'heure, angles du plan.
// Plan d'un quartier : mètres, x vers l'est, y vers le nord, angles en radians. Unreal : cm, y retourné, lacet opposé.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"
#include "UObject/UObjectGlobals.h"

namespace VCOutils
{
	using FVals = TArray<TSharedPtr<FJsonValue>>;

	/** Valeur à l'heure H d'une courbe de points (heure, valeur) qui boucle sur 24 h. */
	VCMONDE_API float Courbe(std::initializer_list<FVector2f> K, float H);
	VCMONDE_API TSharedPtr<FJsonObject> Json(const FString& Fichier);
	VCMONDE_API const FVals& Liste(const FJsonObject& O, const TCHAR* Nom);
	/** Sous-objet « Nom » ; un objet vide s'il manque. */
	VCMONDE_API const FJsonObject& Section(const FJsonObject& O, const TCHAR* Nom);
	VCMONDE_API FString Texte(const FJsonObject& O, const TCHAR* Nom);
	VCMONDE_API double Nombre(const FJsonObject& O, const TCHAR* Nom, double Defaut = 0.0);
	VCMONDE_API TArray<double> Nombres(const TSharedPtr<FJsonValue>& V);
	VCMONDE_API FVector V3(const FVals& A);

	/** Chemin d'un maillage : nom du catalogue (monde/catalogue, par Data/catalogue.json) ou chemin complet /Game/... Vide s'il est inconnu. */
	VCMONDE_API FString Ressource(const FString& Nom);
	VCMONDE_API FString CheminSon(const FString& Nom);
	VCMONDE_API FString CheminPersonne(const FString& Nom);
	VCMONDE_API FString CheminAnimal(const FString& Espece);

	template <class T> T* Actif(const FString& Chemin) { return Chemin.IsEmpty() ? nullptr : LoadObject<T>(nullptr, *Chemin, nullptr, LOAD_NoWarn | LOAD_Quiet); }
	/** Lacet Unreal d'un modèle qui regarde +Y pour un cap du plan. */
	inline float Regarde(double Cap) { return float(-FMath::RadiansToDegrees(Cap) - 90.0); }
	inline float Deg(double Cap) { return float(-FMath::RadiansToDegrees(Cap)); }
	/** Position dans le plan (m) -> repère du porteur (cm). */
	inline FVector Ue(double X, double Y, double Z) { return FVector(X * 100.0, -Y * 100.0, Z * 100.0); }
}
