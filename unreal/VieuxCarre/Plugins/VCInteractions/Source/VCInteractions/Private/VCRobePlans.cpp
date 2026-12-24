#include "VCRobePlans.h"
#include "VCInteractionSousSysteme.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/ChildActorComponent.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Misc/CommandLine.h"

namespace
{
	// Parcours : durée, sens de marche (1 devant, -1 demi-tour, 0 immobile), course, instant du saut (-1 : aucun), chute de haut, puis instants des prises
	struct FSegment
	{
		const TCHAR* Nom;
		float Duree;
		int32 Sens;
		bool bSprint;
		float Saut;
		float Chute;
		float T0, Pas;
		int32 N;
	};
	const FSegment SEGMENTS[] = {
		{ TEXT("repos"), 3.0f, 0, false, -1.f, 0.f, 2.5f, 0.2f, 1 },
		{ TEXT("marche"), 3.6f, 1, false, -1.f, 0.f, 1.8f, 0.19f, 8 },
		{ TEXT("course"), 3.4f, 1, true, -1.f, 0.f, 1.8f, 0.14f, 8 },
		{ TEXT("arret"), 1.8f, 0, false, -1.f, 0.f, 0.1f, 0.35f, 4 },
		{ TEXT("demitour"), 2.6f, -1, false, -1.f, 0.f, 0.15f, 0.25f, 6 },
		{ TEXT("pause"), 1.5f, 0, false, -1.f, 0.f, 9.f, 1.f, 0 },
		{ TEXT("saut"), 2.6f, 0, false, 0.3f, 0.f, 0.45f, 0.2f, 7 },
		{ TEXT("sautcourse"), 3.6f, 1, true, 1.6f, 0.f, 1.75f, 0.2f, 7 },
		{ TEXT("pause2"), 1.5f, 0, false, -1.f, 0.f, 9.f, 1.f, 0 },
		{ TEXT("roulade"), 3.6f, 1, true, -1.f, 380.f, 0.75f, 0.17f, 12 },
		{ TEXT("apres"), 2.0f, 0, false, -1.f, 0.f, 1.5f, 1.f, 1 },
	};

	void Booleen(UObject* O, const TCHAR* Nom, bool V)
	{
		if (FBoolProperty* P = FindFProperty<FBoolProperty>(O->GetClass(), Nom)) P->SetPropertyValue_InContainer(O, V);
	}
}

void UVCRobePlans::Tick(float Dt)
{
	UWorld* W = GetWorld();
	if (!W || !W->IsGameWorld()) return;
	Horloge += Dt;
	if (Fin > 0.f && Horloge > Fin) { FPlatformMisc::RequestExit(false); return; }
	if (!bParcours && Horloge < Prochain) return;
	ACharacter* C = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(W, 0));
	if (!C) return;
	USkeletalMeshComponent* Corps = nullptr;
	TInlineComponentArray<UChildActorComponent*> Enfants(C);
	for (UChildActorComponent* E : Enfants)
	{
		if (AActor* F = E ? E->GetChildActor() : nullptr)
		{
			TInlineComponentArray<USkeletalMeshComponent*> Ms(F);
			for (USkeletalMeshComponent* M : Ms) if (M->GetFName() == FName(TEXT("Body"))) Corps = M;
		}
	}
	if (!Corps) return;
	if (bParcours) { if (Horloge >= Debut) Parcours(C, Corps, Dt); return; }
	Prochain = Horloge + Periode;
	Prendre(Corps, FString::Printf(TEXT("p%03d"), Indice++));
}

void UVCRobePlans::Parcours(ACharacter* C, USkeletalMeshComponent* Corps, float Dt)
{
	if (Seg >= int32(UE_ARRAY_COUNT(SEGMENTS))) { FPlatformMisc::RequestExit(false); return; }
	const FSegment& S = SEGMENTS[Seg];
	FString Voulus;          // -VCRobeSegments=marche,course : seulement ceux-là
	if (FParse::Value(FCommandLine::Get(), TEXT("VCRobeSegments="), Voulus, false) && TSeg < 0.f)
	{
		TArray<FString> V;
		Voulus.ParseIntoArray(V, TEXT(","));
		if (!V.Contains(S.Nom)) { ++Seg; return; }
	}
	const FVector Avant = FRotator(0, Cap, 0).Vector();
	if (TSeg < 0.f)          // début du segment
	{
		TSeg = 0.f; Prise = 0; bSaute = false;
		// retour au point dégagé avant chaque déplacement
		if (Seg == 0 || S.Sens == 1)
		{
			C->TeleportTo(Depart, FRotator(0, Cap, 0), false, true);
			if (APlayerController* PC = Cast<APlayerController>(C->GetController())) PC->SetControlRotation(FRotator(-10.f, Cap, 0));
		}
		Booleen(C, TEXT("bSprint"), S.bSprint);
		Booleen(C, TEXT("bCourse"), false);
		Booleen(C, TEXT("bLent"), false);
		if (S.Chute > 0.f)
		{
			C->TeleportTo(C->GetActorLocation() + FVector(0, 0, S.Chute), C->GetActorRotation(), false, true);
			if (UCharacterMovementComponent* M = C->GetCharacterMovement())
			{
				M->SetMovementMode(MOVE_Falling);
				M->Velocity = Avant * 450.f;
			}
		}
	}
	TSeg += Dt;
	// « comme une touche de marche tenue » : sinon une réception garde sa pose et elle glisse, jambes immobiles
	if (UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) In->bMarcheEssai = S.Sens != 0;
	if (S.Sens) C->AddMovementInput(Avant * float(S.Sens), 1.f);
	if (S.Saut >= 0.f && !bSaute && TSeg >= S.Saut)
	{
		bSaute = true;
		if (UVCInteractionSousSysteme* In = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) In->Sauter();
	}
	if (Prise < S.N && TSeg >= S.T0 + S.Pas * Prise)
	{
		const FVector Pieds = Corps->GetSocketLocation(TEXT("foot_l")) - Corps->GetSocketLocation(TEXT("foot_r"));
		const FVector Manne = C->GetMesh()->GetSocketLocation(TEXT("foot_l")) - C->GetMesh()->GetSocketLocation(TEXT("foot_r"));
		UE_LOG(LogTemp, Display, TEXT("VCRobe %s %d : vitesse %.0f, pieds %.0f cm (mannequin %.0f cm), lieu %s"), S.Nom, Prise, C->GetVelocity().Size2D(), Pieds.Size(), Manne.Size(), *C->GetActorLocation().ToCompactString());
		Prendre(Corps, FString::Printf(TEXT("%02d_%s_%02d"), Seg, S.Nom, Prise++));
	}
	if (TSeg >= S.Duree) { ++Seg; TSeg = -1.f; }
}

void UVCRobePlans::Prendre(USkeletalMeshComponent* Corps, const FString& Nom)
{
	UWorld* W = GetWorld();
	if (!Cam)
	{
		Cible = UKismetRenderingLibrary::CreateRenderTarget2D(W, 600, 800, RTF_RGBA8_SRGB);
		ASceneCapture2D* A = W->SpawnActor<ASceneCapture2D>();
		Cam = A->GetCaptureComponent2D();
		Cam->bCaptureEveryFrame = false;
		Cam->bCaptureOnMovement = false;
		Cam->bAlwaysPersistRenderingState = true;
		Cam->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Cam->TextureTarget = Cible;
		Cam->FOVAngle = 34.f;
		// l'exposition suit aussitôt : la caméra ne rend que de temps en temps
		FPostProcessSettings& P = Cam->PostProcessSettings;
		P.bOverride_AutoExposureSpeedUp = true;
		P.AutoExposureSpeedUp = 100.f;
		P.bOverride_AutoExposureSpeedDown = true;
		P.AutoExposureSpeedDown = 100.f;
		P.bOverride_AutoExposureBias = true;
		P.AutoExposureBias = 1.6f;
	}
	const FVector B = Corps->GetSocketLocation(TEXT("pelvis"));
	const FVector H = Corps->GetSocketLocation(TEXT("head"));
	const FVector Centre = FMath::Lerp(B, H, 0.3f) + FVector(0, 0, -8);
	const float Yaw = Corps->GetSocketRotation(TEXT("root")).Yaw + 90.f;		// devant du corps
	const TCHAR* Vues[4] = { TEXT("face"), TEXT("droite"), TEXT("dos"), TEXT("gauche") };
	const float Angles[4] = { 25.f, 100.f, 180.f, 280.f };
	for (int32 i = 0; i < 4; ++i)
	{
		const FVector P = Centre + FRotator(0, Yaw + Angles[i], 0).Vector() * 215.f + FVector(0, 0, 40);
		Cam->GetOwner()->SetActorLocationAndRotation(P, (Centre - P).Rotation());
		Cam->CaptureScene();
		Cam->CaptureScene();
		UKismetRenderingLibrary::ExportRenderTarget(W, Cible, Dossier, FString::Printf(TEXT("%s_%s.png"), *Nom, Vues[i]));
	}
}
