#include "VCScene.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "CineCameraActor.h"
#include "CineCameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Camera/PlayerCameraManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UnrealType.h"
#include "VCDialogueSousSysteme.h"
#include "VCMelangeAnim.h"
#include "VCRecit.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCScene, Log, All);

namespace
{
	/** Gestes qui plient les bras : ils se superposent mal à une animation qui bouge déjà les bras (mains aux hanches, geste de parole) : on repasse alors sur une attente bras le long du corps. */
	bool GesteBras(EVCGeste G)
	{
		return G == EVCGeste::CroiseLesBras || G == EVCGeste::MontreDuDoigt || G == EVCGeste::SigneDeCroix || G == EVCGeste::AgiteLesClefs
			|| G == EVCGeste::HausseLesEpaules || G == EVCGeste::Salut;
	}

	FString Etiq(const AActor* A, const TCHAR* Cle)
	{
		const FString P = FString(Cle) + TEXT("=");
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(P, ESearchCase::CaseSensitive))
			{
				return S.Mid(P.Len());
			}
		}
		return FString();
	}

	USceneComponent* CompNom(AActor* A, const TCHAR* Nom)
	{
		TInlineComponentArray<USceneComponent*> Cs(A);
		for (USceneComponent* C : Cs)
		{
			if (C && C->GetFName() == FName(Nom))
			{
				return C;
			}
		}
		return nullptr;
	}

	float Aller(float A, float B, float Dt, float Vitesse)
	{
		return FMath::FInterpTo(A, B, Dt, Vitesse);
	}

	bool EmotionFroide(const FString& E)
	{
		return E == TEXT("bougon") || E == TEXT("agace") || E == TEXT("mefiant") || E == TEXT("presse") || E == TEXT("triste") || E == TEXT("trouble");
	}
}

FVCScene::FVCScene(UVCDialogueSousSysteme* S) : Sous(S)
{
	Hasard.Initialize(7);
}

FVCScene::~FVCScene()
{
	for (FPersonne& P : Personnes)
	{
		if (P.Sup.IsValid())
		{
			P.Sup->Detacher();
		}
	}
	if (SupCamille.IsValid())
	{
		SupCamille->Detacher();
	}
	DetruireCamera();
}

FVector FVCScene::PositionDe(const AActor* A) const
{
	if (const USkeletalMeshComponent* M = A->FindComponentByClass<USkeletalMeshComponent>())
	{
		return M->GetComponentLocation();
	}
	return A->GetActorLocation();
}

float FVCScene::CapVers(const FVector& De, const FVector& Vers) const
{
	return FMath::RadiansToDegrees(FMath::Atan2(Vers.Y - De.Y, Vers.X - De.X));
}

// ------------------------------------------------------------------ Camille

void FVCScene::TrouverCamille()
{
	Pion.Reset();
	MeshCamille.Reset();
	CorpsMetaHuman.Reset();
	VisageMetaHuman.Reset();
	UGameInstance* GI = Sous ? Sous->GetGameInstance() : nullptr;
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = W ? GI->GetFirstLocalPlayerController(W) : nullptr;
	APawn* P = PC ? PC->GetPawn() : nullptr;
	if (!P)
	{
		return;
	}
	Pion = P;
	if (ACharacter* Ch = Cast<ACharacter>(P))
	{
		MeshCamille = Ch->GetMesh();
	}
	TInlineComponentArray<UChildActorComponent*> Enfants(P);
	for (UChildActorComponent* C : Enfants)
	{
		AActor* Fils = C ? C->GetChildActor() : nullptr;
		if (!Fils)
		{
			continue;
		}
		TInlineComponentArray<USkeletalMeshComponent*> Ms(Fils);
		for (USkeletalMeshComponent* M : Ms)
		{
			if (M->GetFName() == FName(TEXT("Body")))
			{
				CorpsMetaHuman = M;
			}
			else if (M->GetFName() == FName(TEXT("Face")))
			{
				VisageMetaHuman = M;
			}
		}
	}
}

FVector FVCScene::TeteCamille() const
{
	FVector T;
	if (SupCamille.IsValid() && SupCamille->PositionTete(T))
	{
		return T;
	}
	if (const APawn* P = Pion.Get())
	{
		return P->GetActorLocation() + FVector(0, 0, 70.f);
	}
	return FVector::ZeroVector;
}

FVector FVCScene::TetePersonne(const FPersonne& P) const
{
	FVector T;
	if (P.Sup.IsValid() && P.Sup->PositionTete(T))
	{
		return T;
	}
	if (const AActor* A = P.Acteur.Get())
	{
		return PositionDe(A) + FVector(0, 0, P.bAssis ? 120.f : 160.f);
	}
	return FVector::ZeroVector;
}

UAnimSequence* FVCScene::ChargerClip(bool bFemme, const TCHAR* Nom)
{
	const TCHAR* Sx = bFemme ? TEXT("F") : TEXT("M");
	const FString Cle = FString::Printf(TEXT("%s/%s"), Sx, Nom);
	if (TStrongObjectPtr<UAnimSequence>* Pt = CacheClips.Find(Cle))
	{
		return Pt->Get();
	}
	const FString Chemin = FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s.A_%s_%s"), Sx, Sx, Nom, Sx, Nom);
	UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *Chemin);
	if (!S)
	{
		UE_LOG(LogVCScene, Warning, TEXT("clip introuvable : %s"), *Chemin);
	}
	CacheClips.Add(Cle, TStrongObjectPtr<UAnimSequence>(S));
	return S;
}

bool FVCScene::PreparerPersonne(FPersonne& P, AActor* A, bool bPrincipal, const FString& Act)
{
	P.Acteur = A;
	P.bPrincipal = bPrincipal;
	P.Facteur = bPrincipal ? 1.f : 0.55f;
	USkeletalMeshComponent* M = A->FindComponentByClass<USkeletalMeshComponent>();
	if (!M)
	{
		return false;
	}
	P.Mesh = M;
	P.Corps = CompNom(A, TEXT("Corps"));
	P.bFemme = Etiq(A, TEXT("vc_sexe")) == TEXT("F");
	const FString ActP = bPrincipal ? Act : Etiq(A, TEXT("vc_activite"));
	P.bAssis = ActP == TEXT("chaise") || ActP == TEXT("table");
	P.bFige = ActP == TEXT("musicien") || Etiq(A, TEXT("vc_profil")) == TEXT("peintre") || Etiq(A, TEXT("vc_profil")) == TEXT("musicien");
	const bool bDebout = ActP.IsEmpty() || ActP == TEXT("marche") || ActP == TEXT("attente") || ActP == TEXT("discussion") || ActP == TEXT("regarder");
	P.bPeutTourner = bDebout && !P.bFige && !P.bAssis;
	P.LacetOrigine = P.Corps.IsValid() ? P.Corps->GetComponentRotation().Yaw : A->GetActorRotation().Yaw;
	P.Sup = MakeShared<FVCSuperposition>();
	if (!P.Sup->Attacher(M))
	{
		P.Sup.Reset();
		return false;
	}
	if (P.bAssis)
	{
		P.Sup->FixerLimites(70.f, 25.f);
	}
	else if (P.bFige)
	{
		P.Sup->FixerLimites(55.f, 20.f);
	}
	M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	// animation d'origine, puis instance de fondu pour ceux qui se tournent ou changent de clip
	if (P.bPeutTourner && ChargerClip(P.bFemme, TEXT("idle_neutral_01")))
	{
		P.ModeOrigine = M->GetAnimationMode();
		if (UAnimSingleNodeInstance* SN = M->GetSingleNodeInstance())
		{
			P.ClipOrigine = Cast<UAnimSequence>(SN->GetAnimationAsset());
			P.PositionOrigine = SN->GetCurrentTime();
			P.bBoucleOrigine = SN->IsLooping();
			P.CadenceOrigine = SN->GetPlayRate() > 0.01f ? SN->GetPlayRate() : 1.f;
		}
		M->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		M->SetAnimInstanceClass(UVCMelangeAnim::StaticClass());
		UVCMelangeAnim* Me = Cast<UVCMelangeAnim>(M->GetAnimInstance());
		if (Me)
		{
			P.Melange = Me;
			if (P.ClipOrigine.IsValid())
			{
				Me->Jouer(P.ClipOrigine.Get(), 0.f, P.CadenceOrigine, true, P.PositionOrigine);
			}
			else
			{
				Me->Jouer(ChargerClip(P.bFemme, TEXT("idle_neutral_01")), 0.f);
			}
			P.Clip = EClip::Origine;
		}
		else
		{
			P.bPeutTourner = false;
		}
	}
	return true;
}

void FVCScene::RendrePersonne(FPersonne& P)
{
	if (P.Sup.IsValid())
	{
		P.Sup->Detacher();
		P.Sup.Reset();
	}
	USkeletalMeshComponent* M = P.Mesh.Get();
	if (M && P.Melange.IsValid())
	{
		M->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		if (UAnimSequence* S = P.ClipOrigine.Get())
		{
			M->PlayAnimation(S, P.bBoucleOrigine);
			M->SetPosition(P.PositionOrigine);
			M->SetPlayRate(P.CadenceOrigine);
		}
	}
	P.Melange.Reset();
}

bool FVCScene::PointLibre(const FVector& Centre, const TArray<const AActor*>& Ignores) const
{
	const APawn* Pw = Pion.Get();
	const ACharacter* Ch = Cast<ACharacter>(Pw);
	UWorld* W = Pw ? Pw->GetWorld() : nullptr;
	if (!W || !Ch)
	{
		return true;
	}
	const float R = Ch->GetCapsuleComponent()->GetScaledCapsuleRadius() + 8.f;
	const float H = Ch->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCPlacement), false);
	Q.AddIgnoredActor(Pw);
	for (const AActor* A : Ignores)
	{
		Q.AddIgnoredActor(A);
	}
	if (W->OverlapBlockingTestByChannel(Centre, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(R, H - 4.f), Q))
	{
		return false;
	}
	// sol : un point d'appui à moins de 35 cm du niveau actuel des pieds
	FHitResult Hit;
	const FVector Pieds = Pw->GetActorLocation() - FVector(0, 0, H);
	const FVector Haut(Centre.X, Centre.Y, Pieds.Z + 60.f), Bas(Centre.X, Centre.Y, Pieds.Z - 60.f);
	if (!W->LineTraceSingleByChannel(Hit, Haut, Bas, ECC_Visibility, Q))
	{
		return false;
	}
	return FMath::Abs(Hit.ImpactPoint.Z - Pieds.Z) < 35.f;
}

void FVCScene::CalculerPlacement()
{
	bArriveeCalculee = true;
	const APawn* Pw = Pion.Get();
	if (!Pw || Personnes.Num() == 0)
	{
		return;
	}
	const AActor* A = Personnes[0].Acteur.Get();
	if (!A)
	{
		return;
	}
	const FVector Q = PositionDe(A);
	const FVector C = Pw->GetActorLocation();
	const float Base = CapVers(Q, C);
	TArray<const AActor*> Ign;
	for (const FPersonne& P : Personnes)
	{
		if (P.Acteur.IsValid())
		{
			Ign.Add(P.Acteur.Get());
		}
	}
	// cap de l'interlocuteur (pour préférer le devant d'une personne debout, le côté d'une personne assise)
	float CapPers = 0.f;
	if (const USceneComponent* Co = Personnes[0].Corps.Get())
	{
		CapPers = Co->GetComponentRotation().Yaw;
	}
	else
	{
		CapPers = A->GetActorRotation().Yaw;
	}
	const bool bAs = Personnes[0].bAssis;
	float Meilleur = 1e9f;
	FVector Choix = FVector::ZeroVector;
	bool bTrouve = false;
	const float Rayons[] = {125.f, 135.f, 115.f, 150.f, 175.f};
	for (float R : Rayons)
	{
		for (int32 k = 0; k <= 18; ++k)
		{
			for (int32 sg = (k == 0 ? 1 : -1); sg <= 1; sg += 2)
			{
				const float Off = k * 20.f * sg;
				const float Ang = FMath::DegreesToRadians(Base + Off);
				FVector Pos(Q.X + R * FMath::Cos(Ang), Q.Y + R * FMath::Sin(Ang), C.Z);
				if (!PointLibre(Pos, Ign))
				{
					continue;
				}
				float Cout = FMath::Abs(Off) * 1.0f + (R - 125.f) * 0.3f;
				if (bAs)
				{
					// assis : plutôt sur le côté (90 degrés de son cap), jamais derrière la table
					const float D = FMath::Abs(FMath::FindDeltaAngleDegrees(CapPers, Base + Off));
					Cout += FMath::Abs(D - 90.f) * 0.4f;
				}
				if (Cout < Meilleur)
				{
					Meilleur = Cout;
					Choix = Pos;
					bTrouve = true;
				}
			}
		}
		if (bTrouve && Meilleur < 60.f)
		{
			break;
		}
	}
	if (!bTrouve)
	{
		// aucun emplacement libre : là où elle est, si elle est assez près, sinon à 1,4 m dans sa direction
		const float D = FVector::Dist2D(C, Q);
		Choix = D < 220.f ? C : FVector(Q.X + 140.f * FMath::Cos(FMath::DegreesToRadians(Base)), Q.Y + 140.f * FMath::Sin(FMath::DegreesToRadians(Base)), C.Z);
	}
	Arrivee = Choix;
	CapArrivee = CapVers(Choix, Q);
	UE_LOG(LogVCScene, Log, TEXT("placement : Camille (%.0f, %.0f) vers (%.0f, %.0f), %.0f cm de l'interlocuteur, cap %.0f"), C.X, C.Y, Arrivee.X, Arrivee.Y, FVector::Dist2D(Arrivee, Q), CapArrivee);
}

// ------------------------------------------------------------------ ouverture

void FVCScene::DonnerParole(AActor* A)
{
	for (int32 i = 1; i < Personnes.Num(); ++i)
	{
		if (Personnes[i].Acteur.Get() == A)
		{
			Swap(Personnes[0], Personnes[i]);
			Personnes[0].bPrincipal = true;
			Personnes[0].Facteur = 1.f;
			Personnes[i].bPrincipal = false;
			Personnes[i].Facteur = 0.55f;
			// coupe franche sur celui qui parle
			bCouperCamera = true;
			SensOrbite = AltChoix = 0;
			PlanMelange = PlanMelangeCible = 0.f;
			return;
		}
	}
}

void FVCScene::Ouvrir(AActor* Principal, const TArray<AActor*>& Groupe, const FString& Act)
{
	if (!Sous || Phase != EPhase::Aucune)
	{
		return;
	}
	TrouverCamille();
	APawn* Pw = Pion.Get();
	if (!Pw)
	{
		return;
	}
	Activite = Act;
	Phase = EPhase::Entree;
	Temps = TempsPhase = 0.f;
	bPrete = false;
	bArriveeCalculee = false;
	bMarche = true;
	TempsMarche = 0.f;
	bCamilleParle = bAttenteReponse = bReponseAffichee = bAdieu = bSalutFait = false;
	PlanMelange = PlanMelangeCible = 0.f;
	bCameraInit = false;
	bPlanForce = false;
	Personnes.Reset();
	// Camille : surcouche sur le mannequin masqué (les os), puis sur le corps MetaHuman (courbes du visage)
	SupCamille = MakeShared<FVCSuperposition>();
	if (!MeshCamille.IsValid() || !SupCamille->Attacher(MeshCamille.Get()))
	{
		SupCamille.Reset();
	}
	else if (CorpsMetaHuman.IsValid())
	{
		SupCamille->AttacherVisage(CorpsMetaHuman.Get());
	}
	if (SupCamille.IsValid())
	{
		SupCamille->FixerEcoute(true);
	}
	if (!bExpressionsChargees)
	{
		bExpressionsChargees = true;
		FString Txt;
		if (FFileHelper::LoadFileToString(Txt, *(FPaths::ProjectDir() / TEXT("Data/expressions_camille.json"))))
		{
			TSharedPtr<FJsonObject> O;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Txt), O) && O.IsValid())
			{
				for (const TPair<FString, TSharedPtr<FJsonValue>>& K : O->Values)
				{
					TMap<FName, float>& M = Expressions.FindOrAdd(K.Key);
					const TSharedPtr<FJsonObject>* Ob = nullptr;
					if (K.Value->TryGetObject(Ob))
					{
						for (const TPair<FString, TSharedPtr<FJsonValue>>& C : (*Ob)->Values)
						{
							M.Add(FName(*C.Key), float(C.Value->AsNumber()));
						}
					}
				}
			}
		}
		UE_LOG(LogVCScene, Log, TEXT("expressions de Camille : %d poses"), Expressions.Num());
	}
	// les interlocuteurs
	TArray<AActor*> Tous;
	Tous.Add(Principal);
	for (AActor* G : Groupe)
	{
		if (G && G != Principal)
		{
			Tous.Add(G);
		}
	}
	for (int32 i = 0; i < Tous.Num(); ++i)
	{
		if (!Tous[i])
		{
			continue;
		}
		FPersonne P;
		if (PreparerPersonne(P, Tous[i], i == 0, Act))
		{
			Personnes.Add(MoveTemp(P));
		}
	}
	bAssis = Personnes.Num() && Personnes[0].bAssis;
	if (Personnes.Num() == 0)
	{
		Phase = EPhase::Aucune;
		return;
	}
	if (Sous)
	{
		Sous->DiffuserAmbiance(0.55f);
	}
	UE_LOG(LogVCScene, Log, TEXT("scène ouverte : %d personnes, assis %d"), Personnes.Num(), bAssis ? 1 : 0);
}

// ------------------------------------------------------------------ gestes et paroles

float FVCScene::DureeParole(const FString& Texte) const
{
	return FMath::Clamp(0.9f + Texte.Len() / 13.f, 1.6f, 14.f);
}

void FVCScene::DefinirClip(FPersonne& P, EClip C, const FString& Emotion)
{
	UVCMelangeAnim* M = P.Melange.Get();
	if (!M || P.Clip == C)
	{
		return;
	}
	P.Clip = C;
	switch (C)
	{
	case EClip::Origine:
		if (P.ClipOrigine.IsValid())
		{
			M->Jouer(P.ClipOrigine.Get(), 0.5f, P.CadenceOrigine, true, P.PositionOrigine);
		}
		break;
	case EClip::Ecoute:
		M->Jouer(ChargerClip(P.bFemme, TEXT("idle_neutral_01")), 0.6f);
		break;
	case EClip::Parle:
		M->Jouer(ChargerClip(P.bFemme, EmotionFroide(Emotion) ? TEXT("gestic_talk_neutral_02") : TEXT("gestic_talk_relaxed_02")), 0.5f);
		break;
	case EClip::Pas:
		M->Jouer(ChargerClip(P.bFemme, TEXT("marche_lente")), 0.25f, 0.8f);
		break;
	case EClip::Reflechit:
		M->Jouer(ChargerClip(P.bFemme, TEXT("idle_neutral_02")), 0.7f);
		break;
	}
}

void FVCScene::ExpressionCamille(const FString& Emotion, const FString& Geste)
{
	if (!SupCamille.IsValid())
	{
		return;
	}
	struct FMel { const TCHAR* Pose; float V; };
	TArray<FMel> L;
	if (Emotion == TEXT("amuse")) { L = {{TEXT("happy"), 0.42f}}; }
	else if (Emotion == TEXT("chaleureux")) { L = {{TEXT("happy"), 0.5f}}; }
	else if (Emotion == TEXT("bougon")) { L = {{TEXT("anger"), 0.16f}, {TEXT("sad"), 0.05f}}; }
	else if (Emotion == TEXT("mefiant")) { L = {{TEXT("fear"), 0.14f}, {TEXT("sad"), 0.08f}}; }
	else if (Emotion == TEXT("trouble")) { L = {{TEXT("sad"), 0.25f}, {TEXT("fear"), 0.12f}}; }
	else if (Emotion == TEXT("emu")) { L = {{TEXT("sad"), 0.32f}, {TEXT("happy"), 0.16f}}; }
	else if (Emotion == TEXT("agace")) { L = {{TEXT("fear"), 0.1f}, {TEXT("sad"), 0.14f}}; }
	else if (Emotion == TEXT("triste")) { L = {{TEXT("sad"), 0.5f}}; }
	else if (Emotion == TEXT("presse")) { L = {{TEXT("surprise"), 0.14f}, {TEXT("fear"), 0.06f}}; }
	else { L = {{TEXT("happy"), 0.07f}}; }
	if (Geste == TEXT("sourit")) { L.Add({TEXT("happy"), 0.3f}); }
	else if (Geste == TEXT("rit")) { L.Add({TEXT("happy"), 0.45f}); L.Add({TEXT("surprise"), 0.06f}); }
	else if (Geste == TEXT("soupire")) { L.Add({TEXT("sad"), 0.12f}); }
	else if (Geste == TEXT("montre_du_doigt") || Geste == TEXT("hausse_les_epaules")) { L.Add({TEXT("surprise"), 0.12f}); }
	TMap<FName, float> Mel;
	for (const FMel& M : L)
	{
		if (const TMap<FName, float>* Pose = Expressions.Find(M.Pose))
		{
			for (const TPair<FName, float>& C : *Pose)
			{
				float& R = Mel.FindOrAdd(C.Key);
				R += C.Value * M.V;
			}
		}
	}
	for (TPair<FName, float>& C : Mel)
	{
		C.Value = FMath::Clamp(C.Value, -1.f, 1.f);
	}
	SupCamille->FixerExpression(Mel, 0.45f);
	TempsExpression = Temps;
}

void FVCScene::SurRepliqueCamille(const FString& Texte)
{
	if (Phase == EPhase::Aucune)
	{
		return;
	}
	const float D = DureeParole(Texte) * 0.8f;
	bCamilleParle = true;
	FinParoleCamille = Temps + D;
	bAttenteReponse = true;
	bReponseAffichee = false;
	if (SupCamille.IsValid())
	{
		SupCamille->FixerParle(true);
		SupCamille->FixerEcoute(false);
		SupCamille->FixerExpression(TMap<FName, float>(), 0.5f);
	}
	for (FPersonne& P : Personnes)
	{
		if (P.Sup.IsValid())
		{
			P.Sup->FixerEcoute(true);
			P.Sup->FixerParle(false);
		}
		if (P.bPrincipal)
		{
			DefinirClip(P, EClip::Ecoute);
		}
	}
	if (!bPlanForce)
	{
		PlanMelangeCible = 1.f;
	}
}

void FVCScene::SurTextePartiel(const FString& Texte)
{
	if (Phase == EPhase::Aucune || !bAttenteReponse || Texte.IsEmpty())
	{
		return;
	}
	for (FPersonne& P : Personnes)
	{
		if (P.Sup.IsValid() && P.bPrincipal)
		{
			P.Sup->FixerReflexion(0.f);
			P.Sup->FixerParle(true);
			DefinirClip(P, EClip::Parle, EmotionActuelle);
		}
	}
}

void FVCScene::SurTour(const FVCDialogueTour& T)
{
	if (Phase == EPhase::Aucune)
	{
		return;
	}
	bAttenteReponse = false;
	bReponseAffichee = true;
	EmotionActuelle = T.Emotion;
	const float D = DureeParole(T.Texte);
	FinParoleInterlocuteur = Temps + D;
	DebutParoleInterlocuteur = Temps;
	bReactionFaite = false;
	for (FPersonne& P : Personnes)
	{
		if (!P.Sup.IsValid())
		{
			continue;
		}
		P.Sup->FixerReflexion(0.f);
		if (P.bPrincipal)
		{
			P.Sup->FixerParle(true);
			P.Sup->FixerEcoute(false);
			EVCGeste G = VCGesteDepuisId(T.Geste);
			if ((P.bAssis || P.bFige) && GesteBras(G))
			{
				G = EVCGeste::Aucun;   // assis ou occupé (musicien, peintre) : ses bras sont à son affaire
			}
			DefinirClip(P, GesteBras(G) ? EClip::Ecoute : EClip::Parle, T.Emotion);
			if (G != EVCGeste::Aucun)
			{
				P.Sup->Geste(G, 1.f);
			}
			if (G == EVCGeste::SeRetourne)
			{
				P.TempsDecalage = 0.f;
			}
			if (T.bFin)
			{
				P.Sup->Geste(EVCGeste::Salut, 0.9f, 2.4f);
			}
		}
	}
	if (SupCamille.IsValid())
	{
		SupCamille->FixerParle(false);
		SupCamille->FixerEcoute(true);
		ExpressionCamille(T.Emotion, T.Geste);
		if (T.Geste == TEXT("hoche_la_tete") || T.Geste == TEXT("sourit") || T.Geste == TEXT("rit"))
		{
			SupCamille->Geste(EVCGeste::HocheLaTete, 0.6f, 1.4f);
		}
	}
	bCamilleParle = false;
	if (!bPlanForce)
	{
		PlanMelangeCible = 0.f;
	}
	bAdieu = T.bFin;
}

void FVCScene::Fermer(bool bAvecSalut)
{
	if (Phase == EPhase::Aucune || Phase == EPhase::Sortie)
	{
		return;
	}
	Phase = EPhase::Sortie;
	TempsSortie = 0.f;
	bMarche = false;
	if (SupCamille.IsValid())
	{
		SupCamille->FixerParle(false);
		SupCamille->FixerEcoute(false);
		SupCamille->FixerExpression(TMap<FName, float>(), 0.6f);
		if (bAvecSalut && !bSalutFait)
		{
			SupCamille->Geste(EVCGeste::Salut, 0.85f, 2.2f);
			SupCamille->Geste(EVCGeste::HocheLaTete, 0.7f, 1.2f);
		}
	}
	for (FPersonne& P : Personnes)
	{
		if (P.Sup.IsValid())
		{
			P.Sup->FixerParle(false);
			P.Sup->FixerEcoute(false);
			P.Sup->FixerReflexion(0.f);
			if (P.bPrincipal && bAvecSalut && !bAdieu)
			{
				P.Sup->Geste(EVCGeste::HocheLaTete, 0.8f, 1.3f);
			}
		}
	}
	bSalutFait = true;
	// la caméra revient derrière Camille : la rotation de contrôle regarde dans la direction de l'interlocuteur
	UGameInstance* GI = Sous ? Sous->GetGameInstance() : nullptr;
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = (W && GI) ? GI->GetFirstLocalPlayerController(W) : nullptr;
	if (PC && Pion.IsValid())
	{
		const FRotator Av = Pion->GetActorRotation();
		PC->SetControlRotation(FRotator(-9.f, Av.Yaw, 0.f));
		PC->SetViewTargetWithBlend(Pion.Get(), 1.5f, VTBlend_EaseInOut, 2.f, false);
	}
}

// ------------------------------------------------------------------ images

void FVCScene::Tick(float Dt)
{
	if (Phase == EPhase::Aucune)
	{
		return;
	}
	Dt = FMath::Clamp(Dt, 0.f, 0.1f);
	Temps += Dt;
	TempsPhase += Dt;
	if (!Pion.IsValid())
	{
		Phase = EPhase::Aucune;
		return;
	}
	if (Phase == EPhase::Sortie)
	{
		TempsSortie += Dt;
		if (SupCamille.IsValid())
		{
			SupCamille->Tick(Dt);
		}
		for (FPersonne& P : Personnes)
		{
			TickPersonne(P, Dt);
		}
		if (TempsSortie > 2.6f)
		{
			for (FPersonne& P : Personnes)
			{
				RendrePersonne(P);
			}
			Personnes.Reset();
			if (SupCamille.IsValid())
			{
				SupCamille->Detacher();
				SupCamille.Reset();
			}
			Phase = EPhase::Aucune;
			if (Sous)
			{
				Sous->DiffuserAmbiance(1.f);
			}
		}
		if (TempsSortie > 1.8f)
		{
			DetruireCamera();
		}
		return;
	}
	TickCamille(Dt);
	for (FPersonne& P : Personnes)
	{
		TickPersonne(P, Dt);
	}
	if (SupCamille.IsValid())
	{
		SupCamille->Tick(Dt);
	}
	// états de la conversation
	if (bCamilleParle && Temps > FinParoleCamille)
	{
		bCamilleParle = false;
		if (SupCamille.IsValid())
		{
			SupCamille->FixerParle(false);
			SupCamille->FixerEcoute(bReponseAffichee);
		}
		if (bAttenteReponse)
		{
			// l'interlocuteur réfléchit
			for (FPersonne& P : Personnes)
			{
				if (P.Sup.IsValid())
				{
					P.Sup->FixerReflexion(P.bPrincipal ? 1.f : 0.f);
					P.Sup->FixerEcoute(false);
					if (P.bPrincipal)
					{
						P.Sup->Geste(EVCGeste::Reflechit, 1.f, 8.f);
						DefinirClip(P, EClip::Reflechit);
					}
				}
			}
			if (!bPlanForce)
			{
				PlanMelangeCible = 0.f;
			}
			TempsAttente = 0.f;
		}
	}
	if (bAttenteReponse && !bCamilleParle)
	{
		TempsAttente += Dt;
		for (FPersonne& P : Personnes)
		{
			if (P.bPrincipal && P.Sup.IsValid() && !P.Sup->GesteEnCours(EVCGeste::Reflechit))
			{
				P.Sup->Geste(EVCGeste::Reflechit, 1.f, 8.f);
			}
		}
	}
	if (bReponseAffichee && !bPlanForce && !bReactionFaite && FinParoleInterlocuteur - DebutParoleInterlocuteur > 5.f
		&& Temps > DebutParoleInterlocuteur + 0.6f * (FinParoleInterlocuteur - DebutParoleInterlocuteur))
	{
		bReactionFaite = true;
		PlanMelangeCible = 1.f;   // plan de réaction : le visage de Camille pendant la fin de la réponse
	}
	if (bReponseAffichee && Temps > FinParoleInterlocuteur)
	{
		bReponseAffichee = false;
		for (FPersonne& P : Personnes)
		{
			if (P.Sup.IsValid())
			{
				P.Sup->FixerParle(false);
				P.Sup->FixerEcoute(false);
				if (P.bPrincipal)
				{
					DefinirClip(P, EClip::Ecoute);
				}
			}
		}
	}
	TickCamera(Dt);
}

void FVCScene::TickCamille(float Dt)
{
	APawn* Pw = Pion.Get();
	ACharacter* Ch = Cast<ACharacter>(Pw);
	if (!Pw)
	{
		return;
	}
	if (!bArriveeCalculee)
	{
		CalculerPlacement();
	}
	UCharacterMovementComponent* Cm = Ch ? Ch->GetCharacterMovement() : nullptr;
	const FVector Loc = Pw->GetActorLocation();
	FVector2D Vers(Arrivee.X - Loc.X, Arrivee.Y - Loc.Y);
	const float Dist = Vers.Size();
	FBoolProperty* Lent = FindFProperty<FBoolProperty>(Pw->GetClass(), TEXT("bLent"));
	if (bMarche)
	{
		TempsMarche += Dt;
		const FVector2D Dir = Dist > 1.f ? Vers / Dist : FVector2D::ZeroVector;
		const float Vit = Cm ? Cm->Velocity.Size2D() : 0.f;
		if (Dist > 26.f && TempsMarche < 12.f)
		{
			Pw->AddMovementInput(FVector(Dir.X, Dir.Y, 0.f), 1.f);
			if (Lent)
			{
				Lent->SetPropertyValue_InContainer(Pw, Dist < 240.f);
			}
			// à l'orientation près : si le mouvement ne tourne pas le corps tout seul, on le fait
			if (Cm && !Cm->bOrientRotationToMovement && !Cm->bUseControllerDesiredRotation)
			{
				const float Cap = FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X));
				FRotator R = Pw->GetActorRotation();
				R.Yaw = FMath::FixedTurn(R.Yaw, Cap, 260.f * Dt);
				Pw->SetActorRotation(R);
			}
			if (TempsMarche > 2.5f && Vit < 8.f)
			{
				bMarche = false;   // bloquée
			}
		}
		else
		{
			bMarche = false;
		}
		if (!bMarche && Lent)
		{
			Lent->SetPropertyValue_InContainer(Pw, false);
		}
		if (bMarche)
		{
			return;
		}
	}
	// arrivée : elle se tourne vers l'interlocuteur
	if (Personnes.Num() && Personnes[0].Acteur.IsValid())
	{
		CapArrivee = CapVers(Pw->GetActorLocation(), PositionDe(Personnes[0].Acteur.Get()));
	}
	FRotator R = Pw->GetActorRotation();
	const float Err = FMath::FindDeltaAngleDegrees(R.Yaw, CapArrivee);
	const float Vit = Cm ? Cm->Velocity.Size2D() : 0.f;
	if (FMath::Abs(Err) > 2.f && Vit < 30.f)
	{
		R.Yaw = FMath::FixedTurn(R.Yaw, CapArrivee, FMath::Clamp(FMath::Abs(Err) * 2.f, 25.f, 110.f) * Dt);
		Pw->SetActorRotation(R);
	}
	if (!bPrete && FMath::Abs(Err) < 8.f && Vit < 25.f && TempsPhase > 1.4f)
	{
		bPrete = true;
		Phase = EPhase::Conversation;
		TempsPhase = 0.f;
		UE_LOG(LogVCScene, Log, TEXT("Camille en place : %.0f cm de l'interlocuteur"), Personnes.Num() ? FVector::Dist2D(Pw->GetActorLocation(), PositionDe(Personnes[0].Acteur.Get())) : 0.f);
	}
}

void FVCScene::TickPersonne(FPersonne& P, float Dt)
{
	AActor* A = P.Acteur.Get();
	USkeletalMeshComponent* M = P.Mesh.Get();
	if (!A || !M || !P.Sup.IsValid())
	{
		return;
	}
	FVector Vers = TeteCamille();
	if (Phase != EPhase::Sortie || TempsSortie < 1.6f)
	{
		float Poids = 1.f;
		if (!P.bPrincipal && Personnes.Num() > 0)
		{
			// les autres membres du groupe regardent Camille, parfois leur compagnon qui parle
			P.RegardAutre -= Dt;
			if (P.RegardAutre <= 0.f)
			{
				P.RegardAutre = 2.5f + Hasard.FRand() * 4.f;
				P.bRegardInterlocuteur = Hasard.FRand() < 0.3f;
			}
			if (P.bRegardInterlocuteur)
			{
				Vers = TetePersonne(Personnes[0]);
			}
			Poids = 0.9f;
		}
		P.Sup->Regarder(Vers, Poids);
	}
	else
	{
		P.Sup->FixerPoidsRegard(0.f);
	}
	P.Sup->Tick(Dt);
	if (!P.bPeutTourner)
	{
		return;
	}
	// corps : il pivote vers Camille par petits pas, la tête a déjà tourné
	const FVector Q = PositionDe(A);
	float Cible = CapVers(Q, Pion.IsValid() ? Pion->GetActorLocation() : Q);
	if (Phase == EPhase::Sortie && TempsSortie > 1.0f)
	{
		Cible = P.LacetOrigine;   // il reprend son cap avant de repartir
	}
	if (P.TempsDecalage >= 0.f)
	{
		P.TempsDecalage += Dt;
		const float U = P.TempsDecalage;
		P.DecalageLacet = 150.f * FMath::SmoothStep(0.f, 0.9f, U) * (1.f - FMath::SmoothStep(1.9f, 2.9f, U));
		if (U > 3.f)
		{
			P.TempsDecalage = -1.f;
			P.DecalageLacet = 0.f;
		}
		Cible += P.DecalageLacet;
	}
	float Actuel = 0.f;
	if (USceneComponent* Co = P.Corps.Get())
	{
		Actuel = Co->GetComponentRotation().Yaw;
	}
	else
	{
		Actuel = A->GetActorRotation().Yaw;
	}
	const float Delta = FMath::FindDeltaAngleDegrees(Actuel, Cible);
	const float ErrPartielle = Delta * P.Facteur;
	const float Seuil = P.bPrincipal ? 18.f : 30.f;
	if (!P.bTourne && FMath::Abs(Delta) > Seuil)
	{
		P.bTourne = true;
		DefinirClip(P, EClip::Pas);
	}
	if (P.bTourne)
	{
		const float Vitesse = FMath::Clamp(FMath::Abs(ErrPartielle) * 2.4f, 28.f, 100.f);
		const float Pas = FMath::Clamp(ErrPartielle, -Vitesse * Dt, Vitesse * Dt);
		const float Nouveau = Actuel + Pas;
		if (USceneComponent* Co = P.Corps.Get())
		{
			Co->SetWorldRotation(FRotator(0.f, Nouveau, 0.f));
		}
		else
		{
			A->SetActorRotation(FRotator(0.f, Nouveau, 0.f));
		}
		if (FMath::Abs(Delta) * P.Facteur < 4.f)
		{
			P.bTourne = false;
			DefinirClip(P, bReponseAffichee && P.bPrincipal ? EClip::Parle : EClip::Ecoute, EmotionActuelle);
		}
	}
}

// ------------------------------------------------------------------ caméra

void FVCScene::DetruireCamera()
{
	if (ACineCameraActor* C = Camera.Get())
	{
		C->Destroy();
	}
	Camera.Reset();
}

FVCScene::FPlan FVCScene::CalculerPlan(int32 Plan) const
{
	// Plan 0 : par-dessus l'épaule de Camille, sur l'interlocuteur ; 1 : par-dessus son épaule, sur Camille ; 2 : large.
	FPlan R;
	const FVector CH = TeteCamille();
	const FVector IH = Personnes.Num() ? TetePersonne(Personnes[0]) : CH + FVector(150, 0, 0);
	FVector U = IH - CH;
	U.Z = 0.f;
	U = U.GetSafeNormal();
	if (U.IsNearlyZero())
	{
		U = FVector(1, 0, 0);
	}
	const FVector Dr = FVector::CrossProduct(FVector::UpVector, U);
	const float Foc = Plan >= 2 ? 24.f : 34.f;
	R.Focale = Foc;
	R.Ouverture = Plan >= 2 ? 5.6f : 2.8f;
	const float LargeurCapteur = 24.89f, HauteurCapteur = 13.99f;
	const float Hfov = 2.f * FMath::Atan(LargeurCapteur / (2.f * Foc));
	const float Vfov = 2.f * FMath::Atan(HauteurCapteur / (2.f * Foc));
	FVector Pos, Vise;
	float NdcX = 0.28f;
	const float Recul = Plan >= 2 ? 230.f : 135.f;
	const float Cote = Plan >= 2 ? 120.f : 44.f;
	if (Plan == 1)
	{
		Pos = IH + U * Recul + Dr * Cote + FVector(0, 0, 8.f);
		Vise = CH;
		NdcX = -0.28f;
	}
	else if (Plan == 3)
	{
		// large, du côté de l'interlocuteur : on voit Camille de face
		Pos = IH + U * Recul - Dr * Cote + FVector(0, 0, 40.f);
		Vise = (CH + IH) * 0.5f - FVector(0, 0, 25.f);
		NdcX = 0.f;
	}
	else
	{
		Pos = CH - U * Recul + Dr * Cote + FVector(0, 0, Plan == 2 ? 40.f : 10.f);
		Vise = Plan == 2 ? (CH + IH) * 0.5f - FVector(0, 0, 25.f) : IH;
		if (Plan == 2)
		{
			NdcX = 0.f;
		}
	}
	R.Position = Pos;
	R.Distance = FVector::Dist(Pos, Vise);
	const FVector Av = (Vise - Pos);
	FRotator Rot = Av.Rotation();
	Rot.Yaw -= FMath::RadiansToDegrees(FMath::Atan(NdcX * FMath::Tan(Hfov * 0.5f)));
	Rot.Pitch -= FMath::RadiansToDegrees(FMath::Atan(0.14f * FMath::Tan(Vfov * 0.5f)));
	Rot.Roll = 0.f;
	R.Rotation = Rot;
	return R;
}

FVector FVCScene::EviterObstacles(const FVector& Pivot, const FVector& Voulue) const
{
	UWorld* W = Pion.IsValid() ? Pion->GetWorld() : nullptr;
	if (!W)
	{
		return Voulue;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCCamera), false);
	Q.AddIgnoredActor(Pion.Get());
	for (const FPersonne& P : Personnes)
	{
		if (P.Acteur.IsValid())
		{
			Q.AddIgnoredActor(P.Acteur.Get());
		}
	}
	if (Pion.IsValid())
	{
		TArray<AActor*> Att;
		Pion->GetAttachedActors(Att);
		for (AActor* A : Att)
		{
			Q.AddIgnoredActor(A);
		}
	}
	FHitResult Hit;
	const float Rayon = 14.f;
	if (W->SweepSingleByChannel(Hit, Pivot, Voulue, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(Rayon), Q) && Hit.bBlockingHit)
	{
		// pas d'enfoncement dans le mur : on s'arrête avant, en gardant au moins 40 cm du pivot
		const FVector D = (Voulue - Pivot);
		const float L = D.Size();
		const float Garde = FMath::Max(Hit.Distance, 0.f);
		const float Nouveau = FMath::Max(Garde, FMath::Min(40.f, L));
		return Pivot + D.GetSafeNormal() * Nouveau;
	}
	return Voulue;
}

void FVCScene::TickCamera(float Dt)
{
	UGameInstance* GI = Sous ? Sous->GetGameInstance() : nullptr;
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = (W && GI) ? GI->GetFirstLocalPlayerController(W) : nullptr;
	if (!PC || !Pion.IsValid())
	{
		return;
	}
	if (!Camera.IsValid())
	{
		FActorSpawnParameters Sp;
		Sp.ObjectFlags |= RF_Transient;
		Sp.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector L0 = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : Pion->GetActorLocation();
		const FRotator R0 = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraRotation() : Pion->GetActorRotation();
		ACineCameraActor* C = W->SpawnActor<ACineCameraActor>(L0, R0, Sp);
		if (!C)
		{
			return;
		}
		Camera = C;
		UCineCameraComponent* Cc = C->GetCineCameraComponent();
		Cc->Filmback.SensorWidth = 24.89f;
		Cc->Filmback.SensorHeight = 13.99f;
		Cc->FocusSettings.FocusMethod = ECameraFocusMethod::Manual;
		Cc->FocusSettings.bSmoothFocusChanges = false;
		Cc->SetCurrentFocalLength(FocaleCamera);
		Cc->SetCurrentAperture(OuvertureCamera);
		PosCamera = L0;
		RotCamera = R0;
		const float Fov = PC->PlayerCameraManager ? PC->PlayerCameraManager->GetFOVAngle() : 90.f;
		FocaleCamera = FMath::Clamp(24.89f / (2.f * FMath::Tan(FMath::DegreesToRadians(Fov) * 0.5f)), 8.f, 60.f);
		OuvertureCamera = 16.f;
		TempsEntree = 0.f;
		bCameraInit = true;
		PC->SetViewTargetWithBlend(C, 0.f);
	}
	ACineCameraActor* C = Camera.Get();
	if (!C)
	{
		return;
	}
	TempsEntree += Dt;
	// dialogue écrit : coupe franche entre champ et contrechamp (ses répliques sont courtes : un glissement les passerait sur du vide)
	const bool bCoupe = PlanMelange != PlanMelangeCible && TempsEntree > 1.9f && Sous->GetRecit() && Sous->GetRecit()->EstActif();
	if (bCoupe)
	{
		PlanMelange = PlanMelangeCible;
		SensOrbite = AltChoix = 0;
	}
	// fondu entre champ et contrechamp
	if (PlanMelange != PlanMelangeCible)
	{
		if (SensOrbite == 0)
		{
			// quel côté tourner : le plus dégagé
			const FPlan A = CalculerPlan(0), B = CalculerPlan(1);
			const FVector Mid = (TeteCamille() + (Personnes.Num() ? TetePersonne(Personnes[0]) : TeteCamille())) * 0.5f;
			const float Ph0 = FMath::Atan2(A.Position.Y - Mid.Y, A.Position.X - Mid.X);
			const float Ph1 = FMath::Atan2(B.Position.Y - Mid.Y, B.Position.X - Mid.X);
			float Meilleur = -1.f;
			for (int32 Sg : {1, -1})
			{
				const float Arc = Sg > 0 ? FMath::Fmod(Ph1 - Ph0 + 4.f * PI, 2.f * PI) : -FMath::Fmod(Ph0 - Ph1 + 4.f * PI, 2.f * PI);
				const float PhM = Ph0 + Arc * 0.5f;
				const float Rho = FVector2D(A.Position - Mid).Size();
				const FVector Pm(Mid.X + Rho * FMath::Cos(PhM), Mid.Y + Rho * FMath::Sin(PhM), Mid.Z);
				FHitResult Hit;
				FCollisionQueryParams Q(SCENE_QUERY_STAT(VCOrbite), false);
				Q.AddIgnoredActor(Pion.Get());
				float Libre = FVector::Dist(Mid, Pm);
				if (W->LineTraceSingleByChannel(Hit, Mid, Pm, ECC_Camera, Q))
				{
					Libre = Hit.Distance;
				}
				// à égalité, la rotation la plus courte
				Libre += (FMath::Abs(Arc) < PI ? 30.f : 0.f);
				if (Libre > Meilleur)
				{
					Meilleur = Libre;
					SensOrbite = Sg;
				}
			}
		}
		PlanMelange = FMath::FInterpConstantTo(PlanMelange, PlanMelangeCible, Dt, 1.f / 1.5f);
		if (PlanMelange == PlanMelangeCible)
		{
			SensOrbite = 0;
		}
	}
	const float E = FMath::SmoothStep(0.f, 1.f, PlanMelange);
	const FPlan P0 = CalculerPlan(0), P1 = CalculerPlan(1);
	const FVector CH = TeteCamille();
	const FVector IH = Personnes.Num() ? TetePersonne(Personnes[0]) : CH + FVector(150, 0, 0);
	const FVector Mid = (CH + IH) * 0.5f;
	FVector PosVoulue;
	if (PlanMelange <= 0.f)
	{
		PosVoulue = P0.Position;
	}
	else if (PlanMelange >= 1.f)
	{
		PosVoulue = P1.Position;
	}
	else
	{
		// interpolation polaire autour du milieu des deux têtes
		const float Ph0 = FMath::Atan2(P0.Position.Y - Mid.Y, P0.Position.X - Mid.X);
		const float Ph1 = FMath::Atan2(P1.Position.Y - Mid.Y, P1.Position.X - Mid.X);
		const int32 Sg = SensOrbite == 0 ? 1 : SensOrbite;
		const float Arc = Sg > 0 ? FMath::Fmod(Ph1 - Ph0 + 4.f * PI, 2.f * PI) : -FMath::Fmod(Ph0 - Ph1 + 4.f * PI, 2.f * PI);
		const float Ph = Ph0 + Arc * E;
		const float Rho = FMath::Lerp(FVector2D(P0.Position - Mid).Size(), FVector2D(P1.Position - Mid).Size(), E);
		PosVoulue = FVector(Mid.X + Rho * FMath::Cos(Ph), Mid.Y + Rho * FMath::Sin(Ph), FMath::Lerp(P0.Position.Z, P1.Position.Z, E));
	}
	// visée : milieu pondéré, composition au tiers qui s'inverse avec le plan
	const FPlan P2 = CalculerPlan(PlanLarge ? PlanLarge : 2);
	const FVector Vise = PlanLarge ? (CH + IH) * 0.5f - FVector(0, 0, 25.f) : FMath::Lerp(IH, CH, E);
	const float Foc = PlanLarge ? P2.Focale : FMath::Lerp(P0.Focale, P1.Focale, E);
	const float Hfov = 2.f * FMath::Atan(24.89f / (2.f * Foc));
	const float Vfov = 2.f * FMath::Atan(13.99f / (2.f * Foc));
	const float NdcX = PlanLarge ? 0.f : 0.28f * (1.f - 2.f * E);
	// dérive très lente, comme une caméra tenue à l'épaule, et approche lente pendant l'attente
	DerivePhase += Dt;
	const FVector Derive(FMath::Sin(DerivePhase * 0.37f) * 1.6f, FMath::Sin(DerivePhase * 0.29f + 1.f) * 1.6f, FMath::Sin(DerivePhase * 0.43f + 2.f) * 1.1f);
	float Approche = 0.f;
	if (bAttenteReponse && !bCamilleParle)
	{
		Approche = FMath::Clamp(TempsAttente * 0.9f, 0.f, 22.f);
	}
	Approche = Aller(DureePlan, Approche, Dt, 1.5f);
	DureePlan = Approche;
	if (PlanLarge)
	{
		PosVoulue = P2.Position;
	}
	FVector Voulue = PosVoulue + Derive;
	const FVector VersVise = (Vise - Voulue).GetSafeNormal();
	Voulue += VersVise * Approche;
	// obstacles : on part de la tête au premier plan
	const FVector Pivot = FMath::Lerp(CH, IH, E);
	FVector Libre = EviterObstacles(Pivot, Voulue);
	// si le plan est étouffé (mur, poteau derrière Camille), on essaie l'autre côté puis plus haut ; le choix est collant (pas de papillonnement)
	if (FVector::Dist(Libre, Voulue) > 25.f)
	{
		const FVector Alt[3] = {
			Pivot + (Voulue - Pivot).RotateAngleAxis(60.f, FVector::UpVector),
			Pivot + (Voulue - Pivot).RotateAngleAxis(-60.f, FVector::UpVector),
			Pivot + (Voulue - Pivot) * 0.75f + FVector(0, 0, 55.f)};
		FVector L[3];
		float D[3];
		int32 Mieux = 0;
		for (int32 k = 0; k < 3; ++k)
		{
			L[k] = EviterObstacles(Pivot, Alt[k]);
			D[k] = FVector::Dist(Pivot, L[k]);
			if (D[k] > D[Mieux])
			{
				Mieux = k;
			}
		}
		const float D0 = FVector::Dist(Pivot, Libre);
		int32 Choix = AltChoix > 0 ? AltChoix - 1 : -1;
		if (Choix < 0 || D[Choix] < D[Mieux] - 40.f)
		{
			Choix = Mieux;
		}
		if (D[Choix] > D0 + 20.f)
		{
			AltChoix = Choix + 1;
			Libre = L[Choix];
		}
	}
	else
	{
		AltChoix = 0;
	}
	FRotator RotVoulue = (Vise - Libre).Rotation();
	RotVoulue.Yaw -= FMath::RadiansToDegrees(FMath::Atan(NdcX * FMath::Tan(Hfov * 0.5f)));
	RotVoulue.Pitch -= FMath::RadiansToDegrees(FMath::Atan(0.14f * FMath::Tan(Vfov * 0.5f)));
	RotVoulue.Roll = 0.f;
	const float Dist = FVector::Dist(Libre, Vise);
	// la mise en place : on part de la vue du joueur et on glisse en 1,8 s
	const float Rampe = FMath::SmoothStep(0.f, 1.f, TempsEntree / 1.9f);
	const float Vit = FMath::Lerp(2.2f, 7.f, Rampe);
	PosCamera = FMath::VInterpTo(PosCamera, Libre, Dt, Vit);
	RotCamera = FMath::RInterpTo(RotCamera, RotVoulue, Dt, Vit);
	FocaleCamera = Aller(FocaleCamera, Foc, Dt, 1.6f);
	const float Ouv = PlanLarge ? P2.Ouverture : FMath::Lerp(P0.Ouverture, P1.Ouverture, E);
	OuvertureCamera = Aller(OuvertureCamera, Ouv, Dt, 1.4f);
	DistanceNettete = Aller(DistanceNettete, Dist, Dt, 5.f);
	if (bCoupe || bCouperCamera)
	{
		bCouperCamera = false;
		PosCamera = Libre;
		RotCamera = RotVoulue;
		FocaleCamera = Foc;
		OuvertureCamera = Ouv;
		DistanceNettete = Dist;
		if (PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->SetGameCameraCutThisFrame();      // pas de traînée de l'image précédente
		}
	}
	C->SetActorLocationAndRotation(PosCamera, RotCamera);
	UCineCameraComponent* Cc = C->GetCineCameraComponent();
	Cc->SetCurrentFocalLength(FocaleCamera);
	Cc->SetCurrentAperture(OuvertureCamera);
	Cc->FocusSettings.ManualFocusDistance = DistanceNettete;
	// exposition manuelle (bayou) : le diaphragme du flou ne doit pas éclaircir l'image ; la vitesse compense (f/4 à 1/60 : la vue du jeu)
	Cc->PostProcessSettings.bOverride_CameraShutterSpeed = true;
	Cc->PostProcessSettings.CameraShutterSpeed = 960.f / FMath::Square(FMath::Max(OuvertureCamera, 0.7f));
}

void FVCScene::ForcerPlan(int32 Plan)
{
	bPlanForce = Plan >= 0;
	PlanLarge = (Plan == 2 || Plan == 3) ? Plan : 0;
	if (Plan >= 0)
	{
		PlanMelangeCible = Plan == 1 ? 1.f : 0.f;
	}
}

void FVCScene::RejouerGeste(const FString& Id0)
{
	// « c:salut » : le geste de Camille ; « salut » : celui de l'interlocuteur
	FString Id = Id0;
	const bool bCamille = Id.StartsWith(TEXT("c:"));
	if (bCamille)
	{
		Id = Id.Mid(2);
	}
	const EVCGeste G = VCGesteDepuisId(Id);
	if (bCamille)
	{
		if (SupCamille.IsValid())
		{
			SupCamille->Geste(G, 1.f);
		}
		return;
	}
	for (FPersonne& P : Personnes)
	{
		if (P.bPrincipal && P.Sup.IsValid())
		{
			if (GesteBras(G))
			{
				DefinirClip(P, EClip::Ecoute);
			}
			P.Sup->Geste(G, 1.f);
		}
	}
}

void FVCScene::EssaiOs(int32 Role, float Lacet, float Tangage, float Roulis)
{
	for (FPersonne& P : Personnes)
	{
		if (P.bPrincipal && P.Sup.IsValid() && Role >= 0 && Role < int32(EVCRole::Nombre))
		{
			if (GesteBras(EVCGeste::Salut))
			{
				DefinirClip(P, EClip::Ecoute);
			}
			P.Sup->FixerEssai(EVCRole(Role), FVector(Lacet, Tangage, Roulis));
		}
	}
}

void FVCScene::ForcerExpression(const FString& Emotion, const FString& Geste)
{
	ExpressionCamille(Emotion, Geste);
}

FString FVCScene::Resume() const
{
	FString S = FString::Printf(TEXT("phase %d prete %d t %.1f marche %d camille %s"), int32(Phase), bPrete ? 1 : 0, Temps, bMarche ? 1 : 0, SupCamille.IsValid() ? *SupCamille->Resume() : TEXT("-"));
	for (const FPersonne& P : Personnes)
	{
		S += FString::Printf(TEXT(" | %s clip %d tourne %d %s"), P.Acteur.IsValid() ? *P.Acteur->GetName() : TEXT("?"), int32(P.Clip), P.bTourne ? 1 : 0, P.Sup.IsValid() ? *P.Sup->Resume() : TEXT("-"));
	}
	return S;
}
