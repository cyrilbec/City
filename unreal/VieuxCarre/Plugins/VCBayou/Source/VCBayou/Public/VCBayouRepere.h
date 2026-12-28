// Place du bayou dans le monde : sur sa carte, à l'origine ; dans la grande carte (L_Monde), décalé d'après Data/zones.json.
// Il n'y est jamais tourné (cap 0) : seuls les points changent, pas les caps ni les directions. Les altitudes restent les mêmes (eau à 0).
// Les plans, la grille du sol et les semis restent en mètres dans le repère du bayou.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "VCOutils.h"
#include "VCZones.h"

namespace VCBayouRepere
{
	inline FVCZone Zone;

	/** Le monde qui s'ouvre porte-t-il le bayou ? Fixe la place au passage. */
	inline bool Ici(const UWorld* W) { return VCZones::Ici(W, TEXT("bayou"), TEXT("L_Bayou"), Zone); }
	inline FVector O() { return Zone.T.GetLocation(); }
	inline FVector Ue(const FVector& P) { const FVector D = O(); return FVector(P.X * 100.0 + D.X, -P.Y * 100.0 + D.Y, P.Z * 100.0 + D.Z); }
	inline FVector Plan(const FVector& U) { const FVector V = U - O(); return FVector(V.X / 100.0, -V.Y / 100.0, V.Z / 100.0); }

	/** Une partie de la fiche du bayou (Data/secteurs/bayou.json) : « rituel » de « propre », « faune » de « vie »… Vide si elle manque. */
	inline TSharedPtr<FJsonValue> Fiche(const TCHAR* Section, const TCHAR* Nom)
	{
		const TSharedPtr<FJsonObject> O = VCOutils::Json(FPaths::ProjectDir() / TEXT("Data/secteurs/bayou.json"));
		return O.IsValid() ? VCOutils::Section(*O, Section).TryGetField(Nom) : nullptr;
	}

	/** Grande carte : la caméra est à portée (m hors de l'emprise) ? Toujours vrai sur sa propre carte et pendant un essai du bayou. */
	inline bool Proche(const UWorld* W, double Marge = 0.0)
	{
		if (!Zone.bMonde) return true;
		static const bool bEssai = [] { const FString C = FCommandLine::Get(); return C.Contains(TEXT("VCBayouEssai=")) || C.Contains(TEXT("VCFauneEssai=")) || C.Contains(TEXT("VCObjetsEssai=")); }();
		if (bEssai) return true;
		const APlayerController* PC = W ? W->GetFirstPlayerController() : nullptr;
		return PC && PC->PlayerCameraManager && Zone.Distance(PC->PlayerCameraManager->GetCameraLocation()) < Zone.Rayon + Marge;
	}
}
