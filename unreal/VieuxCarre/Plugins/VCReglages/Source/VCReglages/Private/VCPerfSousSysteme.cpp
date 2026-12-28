#include "VCPerfSousSysteme.h"

#include "Dom/JsonObject.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "ProfilingDebugging/CsvProfiler.h"
#include "RenderTimer.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"
#include "VCReglagesSousSysteme.h"
#include "WorldPartition/WorldPartitionSubsystem.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCPerf, Log, All);

namespace
{
	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, double Defaut)
	{
		double V = Defaut;
		return O->TryGetNumberField(Cle, V) ? V : Defaut;
	}

	float Centile(TArray<float> T, double Q)
	{
		if (T.IsEmpty())
		{
			return 0.f;
		}
		T.Sort();
		return T[FMath::Clamp(FMath::RoundToInt(Q * (T.Num() - 1)), 0, T.Num() - 1)];
	}

	double Moyenne(const TArray<float>& T)
	{
		double S = 0.0;
		for (float V : T)
		{
			S += V;
		}
		return T.IsEmpty() ? 0.0 : S / T.Num();
	}
}

bool UVCPerfSousSysteme::EnMesure()
{
	FString Plan;
	return FParse::Value(FCommandLine::Get(), TEXT("VCPerf="), Plan);
}

void UVCPerfSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Plan, Texte;
	FParse::Value(FCommandLine::Get(), TEXT("VCPerf="), Plan);
	TSharedPtr<FJsonObject> O;
	if (!FFileHelper::LoadFileToString(Texte, *Plan) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O) || !O.IsValid())
	{
		UE_LOG(LogVCPerf, Error, TEXT("plan illisible : %s"), *Plan);
		FPlatformMisc::RequestExit(false);
		return;
	}
	Sortie = O->GetStringField(TEXT("sortie"));
	IFileManager::Get().MakeDirectory(*Sortie, true);
	for (const TSharedPtr<FJsonValue>& V : O->GetArrayField(TEXT("etapes")))
	{
		Etapes.Add(V->AsObject());
	}
	Depuis = FPlatformTime::Seconds();
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCPerfSousSysteme::Tick), 0.f);
}

void UVCPerfSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	Super::Deinitialize();
}

void UVCPerfSousSysteme::Suite(EPhase P)
{
	Phase = P;
	Depuis = FPlatformTime::Seconds();
}

void UVCPerfSousSysteme::Aller()
{
	UWorld* W = GetGameInstance()->GetWorld();
	const TSharedPtr<FJsonObject>& E = Etapes[Etape];
	APlayerController* PC = GetGameInstance()->GetFirstLocalPlayerController(W);
	ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	UVCReglagesSousSysteme* R = GetGameInstance()->GetSubsystem<UVCReglagesSousSysteme>();
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (C && E->TryGetArrayField(TEXT("lieu"), L) && L->Num() >= 4)
	{
		Position = FVector((*L)[0]->AsNumber(), (*L)[1]->AsNumber(), (*L)[2]->AsNumber());
		Lacet = float((*L)[3]->AsNumber());
	}
	if (C)
	{
		C->GetCharacterMovement()->SetMovementMode(MOVE_Flying);     // le temps que le sol soit chargé
		C->GetCharacterMovement()->StopMovementImmediately();
		C->TeleportTo(Position, FRotator(0.f, Lacet, 0.f), false, true);
		PC->SetControlRotation(FRotator(float(Nombre(E, TEXT("tangage"), -6.0)), Lacet, 0.f));
		// portrait : caméra libre exactement à la place demandée (x, y, z, cap, tangage, champ), promeneuse cachée
		const TArray<TSharedPtr<FJsonValue>>* K = nullptr;
		if (E->TryGetArrayField(TEXT("camera"), K) && K->Num() >= 6)
		{
			const FVector O((*K)[0]->AsNumber(), (*K)[1]->AsNumber(), (*K)[2]->AsNumber());
			const FRotator T(float((*K)[4]->AsNumber()), float((*K)[3]->AsNumber()), 0.f);
			ACameraActor* Libre = W->SpawnActor<ACameraActor>(O, T);
			if (Libre)
			{
				Libre->GetCameraComponent()->SetFieldOfView(float((*K)[5]->AsNumber()));
				Libre->GetCameraComponent()->SetConstraintAspectRatio(false);
				PC->SetViewTarget(Libre);
			}
			C->SetActorHiddenInGame(true);
			TArray<AActor*> Portes;
			C->GetAttachedActors(Portes, true, true);
			for (AActor* X : Portes) { X->SetActorHiddenInGame(true); }
		}
		else if (PC->GetViewTarget() != C)
		{
			PC->SetViewTarget(C);
			C->SetActorHiddenInGame(false);
			TArray<AActor*> Portes;
			C->GetAttachedActors(Portes, true, true);
			for (AActor* X : Portes) { X->SetActorHiddenInGame(false); }
		}
	}
	const bool bVoulue = Nombre(E, TEXT("nuit"), 0.0) > 0.5;
	if (R)
	{
		if (bVoulue != bNuit)
		{
			R->SimulerTouche(TEXT("N"));
			bNuit = bVoulue;
		}
		R->Preset(int32(Nombre(E, TEXT("preset"), 1.0)));
		const TSharedPtr<FJsonObject>* G = nullptr;
		if (E->TryGetObjectField(TEXT("reglages"), G))
		{
			for (const auto& P : (*G)->Values)
			{
				R->Regler(FString(P.Key), float(P.Value->AsNumber()));
			}
		}
	}
	Commandes(E, TEXT("commandes"));
	UE_LOG(LogVCPerf, Display, TEXT("étape %d/%d : %s"), Etape + 1, Etapes.Num(), *E->GetStringField(TEXT("nom")));
}

bool UVCPerfSousSysteme::Tick(float Dt)
{
	UWorld* W = GetGameInstance() ? GetGameInstance()->GetWorld() : nullptr;
	if (!W || !W->HasBegunPlay())
	{
		Depuis = FPlatformTime::Seconds();
		return true;
	}
	const double T = FPlatformTime::Seconds();
	const float Image = float((T - DernierTick) * 1000.0);
	DernierTick = T;
	const double Passe = T - Depuis;
	APlayerController* PC = GetGameInstance()->GetFirstLocalPlayerController(W);
	ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	const TSharedPtr<FJsonObject> E = Etapes.IsValidIndex(Etape) ? Etapes[Etape] : nullptr;

	switch (Phase)
	{
	case EPhase::Demarrage:
		if (Passe > 12.0 && C)
		{
			Suite(EPhase::Aller);
		}
		break;
	case EPhase::Aller:
		if (!E)
		{
			Suite(EPhase::Fin);
			break;
		}
		Aller();
		Suite(EPhase::Charge);
		break;
	case EPhase::Charge:
	{
		UWorldPartitionSubsystem* WP = W->GetSubsystem<UWorldPartitionSubsystem>();
		if ((Passe > 3.0 && (!WP || WP->IsAllStreamingCompleted())) || Passe > 120.0)
		{
			Charge = Passe;
			if (C && Nombre(E, TEXT("vitesse"), 0.0) <= 0.0)
			{
				C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
			}
			Suite(EPhase::Repos);
		}
		break;
	}
	case EPhase::Repos:
		if (Passe > Nombre(E, TEXT("pose"), 6.0))
		{
			Pas.Reset();
			Images.Reset(); Jeu.Reset(); Rendu.Reset(); Rhi.Reset(); Gpu.Reset();
#if CSV_PROFILER
			bCsv = Nombre(E, TEXT("csv"), 0.0) > 0.5;
			if (bCsv)
			{
				FCsvProfiler::Get()->BeginCapture(-1, Sortie, E->GetStringField(TEXT("nom")) + TEXT(".csv"));
			}
#endif
			Commandes(E, TEXT("debut"));
			Suite(EPhase::Mesure);
		}
		break;
	case EPhase::Mesure:
	{
		if (Passe > 0.25)      // la première image paie la mise en route de la mesure
		{
			Images.Add(Image);
			Jeu.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
			Rendu.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
			Rhi.Add(FPlatformTime::ToMilliseconds(GRHIThreadTime));
			Gpu.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
		}
		Lacet += float(Nombre(E, TEXT("tour"), 0.0)) * Image / 1000.f;
		if (PC)
		{
			PC->SetControlRotation(FRotator(float(Nombre(E, TEXT("tangage"), -6.0)), Lacet, 0.f));
		}
		if (C && Nombre(E, TEXT("marche"), 0.0) > 0.5)          // la vraie marche : collisions, pentes, chutes
		{
			C->AddMovementInput(FRotator(0.f, Lacet, 0.f).Vector(), 1.f);
			if (Pas.Num() == 0 || Passe - Pas.Last()[0] >= 0.25)
			{
				const UCharacterMovementComponent* Mv = C->GetCharacterMovement();
				const FVector P = C->GetActorLocation() - FVector(0, 0, C->GetSimpleCollisionHalfHeight());
				Pas.Add({ Passe, P.X, P.Y, P.Z, double(Mv->MovementMode.GetValue()), C->GetVelocity().Size2D() });
			}
		}
		const double Vitesse = Nombre(E, TEXT("vitesse"), 0.0);
		if (Vitesse > 0.0 && C)
		{
			Position += FRotator(0.f, float(Nombre(E, TEXT("cap"), Lacet)), 0.f).Vector() * Vitesse * Image / 1000.0;
			C->SetActorLocation(Position, false, nullptr, ETeleportType::TeleportPhysics);
		}
		if (Passe > Nombre(E, TEXT("duree"), 12.0))
		{
			FinMesure();
			if (Nombre(E, TEXT("capture"), 0.0) > 0.5)
			{
				const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
				if (PC && E->TryGetArrayField(TEXT("lieu"), L) && L->Num() >= 4)
				{
					PC->SetControlRotation(FRotator(float(Nombre(E, TEXT("tangage"), -6.0)), float((*L)[3]->AsNumber()), 0.f));     // toujours le même cadre
				}
				Suite(EPhase::Capture);
			}
			else
			{
				++Etape;
				Suite(EPhase::Aller);
			}
		}
		break;
	}
	case EPhase::Capture:
	{
		static bool bDemandee = false;
		if (!bDemandee && Passe > 3.0)
		{
			FScreenshotRequest::RequestScreenshot(FPaths::Combine(Sortie, E->GetStringField(TEXT("nom")) + TEXT(".png")), false, false);
			bDemandee = true;
		}
		else if (bDemandee && Passe > 6.0)
		{
			bDemandee = false;
			++Etape;
			Suite(EPhase::Aller);
		}
		break;
	}
	case EPhase::Fin:
		if (Passe > 3.0)
		{
			UE_LOG(LogVCPerf, Display, TEXT("terminé"));
			FPlatformMisc::RequestExit(false);
			return false;
		}
		break;
	}
	return true;
}

void UVCPerfSousSysteme::Commandes(const TSharedPtr<FJsonObject>& E, const TCHAR* Cle) const
{
	const TArray<TSharedPtr<FJsonValue>>* Cmds = nullptr;
	if (E->TryGetArrayField(Cle, Cmds))
	{
		for (const TSharedPtr<FJsonValue>& V : *Cmds) GEngine->Exec(GetGameInstance()->GetWorld(), *V->AsString());
	}
}

void UVCPerfSousSysteme::FinMesure()
{
	Commandes(Etapes[Etape], TEXT("fin"));
#if CSV_PROFILER
	if (bCsv)
	{
		FCsvProfiler::Get()->EndCapture();
		bCsv = false;
	}
#endif
	const TSharedPtr<FJsonObject>& E = Etapes[Etape];
	TSharedPtr<FJsonObject> R = MakeShared<FJsonObject>();
	R->SetStringField(TEXT("nom"), E->GetStringField(TEXT("nom")));
	const double M = Moyenne(Images);
	int32 Longues = 0, Tres = 0;
	for (float V : Images)
	{
		Longues += V > 33.4f ? 1 : 0;
		Tres += V > 100.f ? 1 : 0;
	}
	R->SetNumberField(TEXT("images"), Images.Num());
	R->SetNumberField(TEXT("ips"), M > 0.0 ? 1000.0 / M : 0.0);
	R->SetNumberField(TEXT("affichees"), UVCReglagesSousSysteme::ImagesAffichees());      // génération d'images : images/s à l'écran en fin d'étape (0 : coupée)
	R->SetNumberField(TEXT("mediane_ms"), Centile(Images, .5));
	R->SetNumberField(TEXT("p95_ms"), Centile(Images, .95));
	R->SetNumberField(TEXT("p99_ms"), Centile(Images, .99));
	R->SetNumberField(TEXT("max_ms"), Centile(Images, 1.));
	R->SetNumberField(TEXT("sup_33ms"), Longues);
	R->SetNumberField(TEXT("sup_100ms"), Tres);
	R->SetNumberField(TEXT("jeu_ms"), Centile(Jeu, .5));
	R->SetNumberField(TEXT("rendu_ms"), Centile(Rendu, .5));
	R->SetNumberField(TEXT("rhi_ms"), Centile(Rhi, .5));
	R->SetNumberField(TEXT("gpu_ms"), Centile(Gpu, .5));
	R->SetNumberField(TEXT("gpu_p95_ms"), Centile(Gpu, .95));
	R->SetNumberField(TEXT("chargement_s"), Charge);
	R->SetNumberField(TEXT("memoire_mo"), double(FPlatformMemory::GetStats().UsedPhysical) / 1048576.0);
	const FIntPoint Taille = GEngine->GameViewport && GEngine->GameViewport->Viewport ? GEngine->GameViewport->Viewport->GetSizeXY() : FIntPoint::ZeroValue;
	R->SetStringField(TEXT("taille"), FString::Printf(TEXT("%dx%d"), Taille.X, Taille.Y));
	if (Pas.Num())
	{
		TArray<TSharedPtr<FJsonValue>> L;
		for (const TArray<double>& Q : Pas)
		{
			TArray<TSharedPtr<FJsonValue>> V;
			for (double X : Q) V.Add(MakeShared<FJsonValueNumber>(X));
			L.Add(MakeShared<FJsonValueArray>(V));
		}
		R->SetArrayField(TEXT("pas"), L);
	}
	Resultats.Add(R);
	Ecrire();
	UE_LOG(LogVCPerf, Display, TEXT("%s : %.1f images/s, médiane %.1f, p95 %.1f, max %.0f ; jeu %.1f, rendu %.1f, RHI %.1f, GPU %.1f ms"), *E->GetStringField(TEXT("nom")),
		M > 0.0 ? 1000.0 / M : 0.0, Centile(Images, .5), Centile(Images, .95), Centile(Images, 1.), Centile(Jeu, .5), Centile(Rendu, .5), Centile(Rhi, .5), Centile(Gpu, .5));
}

void UVCPerfSousSysteme::Ecrire() const
{
	TArray<TSharedPtr<FJsonValue>> L;
	for (const TSharedPtr<FJsonObject>& R : Resultats)
	{
		L.Add(MakeShared<FJsonValueObject>(R));
	}
	FString Texte;
	FJsonSerializer::Serialize(L, TJsonWriterFactory<>::Create(&Texte));
	FFileHelper::SaveStringToFile(Texte, *FPaths::Combine(Sortie, TEXT("mesures.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}
