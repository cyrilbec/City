#include "VCOutils.h"

#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCOutils, Log, All);

namespace VCOutils
{
	float Courbe(std::initializer_list<FVector2f> K, float H)
	{
		const FVector2f* A = K.end() - 1; float HA = A->X - 24.f;
		for (const FVector2f& B : K)
		{
			if (H <= B.X) return FMath::Lerp(A->Y, B.Y, FMath::SmoothStep(0.f, 1.f, (H - HA) / FMath::Max(0.01f, B.X - HA)));
			A = &B; HA = B.X;
		}
		return FMath::Lerp(A->Y, K.begin()->Y, FMath::SmoothStep(0.f, 1.f, (H - HA) / FMath::Max(0.01f, K.begin()->X + 24.f - HA)));
	}

	TSharedPtr<FJsonObject> Json(const FString& Fichier)
	{
		FString S; TSharedPtr<FJsonObject> O;
		if (FFileHelper::LoadFileToString(S, *Fichier)) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O);
		return O;
	}

	const FVals& Liste(const FJsonObject& O, const TCHAR* Nom)
	{
		static const FVals Vide;
		const FVals* A;
		return O.TryGetArrayField(Nom, A) ? *A : Vide;
	}

	const FJsonObject& Section(const FJsonObject& O, const TCHAR* Nom)
	{
		static const FJsonObject Vide;
		const TSharedPtr<FJsonObject>* S;
		return O.TryGetObjectField(Nom, S) ? **S : Vide;
	}

	FString Texte(const FJsonObject& O, const TCHAR* Nom) { FString S; O.TryGetStringField(Nom, S); return S; }
	double Nombre(const FJsonObject& O, const TCHAR* Nom, double Defaut) { O.TryGetNumberField(Nom, Defaut); return Defaut; }
	TArray<double> Nombres(const TSharedPtr<FJsonValue>& V) { TArray<double> R; for (const auto& Q : V->AsArray()) R.Add(Q->AsNumber()); return R; }
	FVector V3(const FVals& A) { return FVector(A[0]->AsNumber(), A[1]->AsNumber(), A.Num() > 2 ? A[2]->AsNumber() : 0.0); }

	FString Ressource(const FString& Nom)
	{
		if (Nom.StartsWith(TEXT("/Game/"))) return Nom + TEXT(".") + FPaths::GetBaseFilename(Nom);
		static const TMap<FString, FString> Index = []
		{
			TMap<FString, FString> R;
			if (const TSharedPtr<FJsonObject> O = Json(FPaths::ProjectDir() / TEXT("Data/catalogue.json")))
				for (const auto& E : Section(*O, TEXT("maillages")).Values) R.Add(FString(*E.Key), E.Value->AsString());
			else UE_LOG(LogVCOutils, Error, TEXT("Data/catalogue.json illisible (python tools/structure.py secteurs-unreal)"));
			return R;
		}();
		const FString* C = Index.Find(Nom);
		if (!C) { UE_LOG(LogVCOutils, Warning, TEXT("absent du catalogue : %s"), *Nom); return FString(); }
		return *C + TEXT(".") + FPaths::GetBaseFilename(*C);
	}

	FString CheminSon(const FString& Nom) { return FString::Printf(TEXT("%s/%s.%s"), Nom.StartsWith(TEXT("mt_")) ? TEXT("/Game/Montagne/Sons") : TEXT("/Game/Sons"), *Nom, *Nom); }
	FString CheminPersonne(const FString& Nom) { return FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0.SKM_%s_v0"), *Nom, *Nom, *Nom); }
	FString CheminAnimal(const FString& Espece) { return FString::Printf(TEXT("/Game/Animaux/%s/SK_%s.SK_%s"), *Espece, *Espece, *Espece); }
}
