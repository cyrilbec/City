#include "VCAnimaux.h"

#include "Animation/AnimSequenceBase.h"
#include "CableComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UObject/UnrealType.h"
#include "VCAnimauxAnim.h"
#include "VCVolOiseau.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCAnimaux, Log, All);

static TAutoConsoleVariable<int32> CVarAnimaux(TEXT("vc.animaux"), 1, TEXT("Animaux à squelette (chiens en laisse, chats, pigeons proches, mouettes) ; 0 : tout est retiré, les pigeons d'origine reviennent."));
static TAutoConsoleVariable<int32> CVarAnimauxJournal(TEXT("vc.animaux.journal"), 0, TEXT("VCAnimaux : 1 = bilan dans le journal toutes les 5 s."));

namespace
{
	constexpr double PORTEE = 6000.0;               // rien au-delà
	constexpr double PORTEE_PIGEONS = 2600.0, LACHE_PIGEONS = 3400.0;
	constexpr int32 MAX_PIGEONS = 22, MAX_MOUETTES = 9;
	constexpr double FUITE_PIGEON = 380.0;          // même seuil que BP_Pigeon (oiseaux.py)

	double Dist2D(const FVector& A, const FVector& B) { return FVector2D::Distance(FVector2D(A), FVector2D(B)); }
	double Lisse(double U) { U = FMath::Clamp(U, 0.0, 1.0); return U * U * (3.0 - 2.0 * U); }
	double Tourne(double Yaw, double Vers, double Max) { return Yaw + FMath::Clamp(FMath::FindDeltaAngleDegrees(Yaw, Vers), -Max, Max); }
	FString Simple(const FName& N)
	{
		FString R;
		for (const TCHAR c : N.ToString()) if (FChar::IsAlnum(c)) R.AppendChar(FChar::ToLower(c));
		return R;
	}
	FVector Vec(const TArray<TSharedPtr<FJsonValue>>& L)
	{
		return L.Num() >= 3 ? FVector(L[0]->AsNumber(), L[1]->AsNumber(), L[2]->AsNumber()) : FVector::ZeroVector;
	}
}

AVCAnimauxActeur::AVCAnimauxActeur()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Racine"));
}

bool UVCAnimauxSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !GetNameSafe(Outer).Contains(TEXT("L_Bayou")) && !GetNameSafe(Outer).Contains(TEXT("L_GardenDistrict")) && !GetNameSafe(Outer).Contains(TEXT("L_RouteFleuve")) && !GetNameSafe(Outer).Contains(TEXT("L_P2"));          // le bayou a sa propre vie (VCBayou)
}

bool UVCAnimauxSousSysteme::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCAnimauxSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCAnimauxSousSysteme, STATGROUP_Tickables);
}

void UVCAnimauxSousSysteme::Deinitialize()
{
	Chiens.Reset(); Chats.Reset(); Pigeons.Reset(); Mouettes.Reset(); Boucles.Reset();
	Super::Deinitialize();
}

// ------------------------------------------------------------------ données
bool UVCAnimauxSousSysteme::Charge()
{
	FString Texte;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("animaux.json"));
	TSharedPtr<FJsonObject> R;
	if (!FFileHelper::LoadFileToString(Texte, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), R) || !R.IsValid())
	{
		UE_LOG(LogVCAnimaux, Warning, TEXT("pas de %s lisible : pas d'animaux"), *F);
		return false;
	}
	const TSharedPtr<FJsonObject>* O = nullptr;
	if (R->TryGetObjectField(TEXT("especes"), O))
	{
		for (const auto& Paire : (*O)->Values)
		{
			const TSharedPtr<FJsonObject> E = Paire.Value->AsObject();
			if (!E.IsValid()) continue;
			const FString Nom(*FString(Paire.Key));
			const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
			if (E->TryGetArrayField(TEXT("robes"), L)) for (const auto& V : *L) Robes.FindOrAdd(FName(*Nom)).Add(FName(*V->AsString()));
			const TSharedPtr<FJsonObject>* K = nullptr;
			if (E->TryGetObjectField(TEXT("clips"), K))
			{
				for (const auto& C : (*K)->Values)
				{
					double V = 0.0;
					C.Value->AsObject()->TryGetNumberField(TEXT("vitesse_ms"), V);
					Vitesses.Add(FName(*(Nom + TEXT("/") + FString(C.Key))), 100.0 * V);
				}
			}
			if (E->TryGetObjectField(TEXT("attache"), K)) Attaches.Add(FName(*Nom), { FName(*(*K)->GetStringField(TEXT("os"))), Vec((*K)->GetArrayField(TEXT("pos"))) });
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (R->TryGetArrayField(TEXT("chats"), L))
	{
		for (const auto& V : *L)
		{
			const TSharedPtr<FJsonObject> C = V->AsObject();
			if (!C.IsValid()) continue;
			FVCChat D;
			D.Pos = D.P = Vec(C->GetArrayField(TEXT("pos")));
			D.Lacet = D.Yaw = C->GetNumberField(TEXT("lacet"));
			C->TryGetNumberField(TEXT("echelle"), D.Echelle);
			D.Robe = FName(*C->GetStringField(TEXT("robe")));
			D.Support = FName(*C->GetStringField(TEXT("support")));
			for (const auto& Q : C->GetArrayField(TEXT("postures"))) D.Postures.Add(FName(*Q->AsString()));
			for (const auto& Q : C->GetArrayField(TEXT("fuites")))
			{
				TArray<FVector> Route;
				for (const auto& S : Q->AsArray()) Route.Add(Vec(S->AsArray()));
				if (Route.Num()) D.Fuites.Add(MoveTemp(Route));
			}
			if (D.Postures.Num()) Chats.Add(MoveTemp(D));
		}
	}
	if (R->TryGetObjectField(TEXT("mouettes"), O))
	{
		if ((*O)->TryGetArrayField(TEXT("perchoirs"), L)) for (const auto& V : *L) if (V->AsArray().Num() > 3) Perchoirs.Add({ Vec(V->AsArray()), V->AsArray()[3]->AsNumber() });
		if ((*O)->TryGetArrayField(TEXT("vols"), L))
		{
			for (const auto& V : *L)
			{
				const TSharedPtr<FJsonObject> C = V->AsObject();
				FVol Q;
				Q.Centre = Vec(C->GetArrayField(TEXT("centre")));
				C->TryGetNumberField(TEXT("rayon"), Q.Rayon);
				C->TryGetNumberField(TEXT("hauteur"), Q.Hauteur);
				C->TryGetNumberField(TEXT("vitesse"), Q.Vitesse);
				C->TryGetNumberField(TEXT("sens"), Q.Sens);
				C->TryGetNumberField(TEXT("phase"), Q.Phase);
				Vols.Add(Q);
			}
		}
	}
	FActorSpawnParameters Par;
	Par.ObjectFlags |= RF_Transient;
	Hote = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Par);
	if (!Hote) return false;
	USceneComponent* Racine = NewObject<USceneComponent>(Hote, TEXT("Racine"));
	Racine->SetMobility(EComponentMobility::Movable);
	Hote->SetRootComponent(Racine);
	Racine->RegisterComponent();
	UE_LOG(LogVCAnimaux, Log, TEXT("%d espèces, %d chats, %d perchoirs, %d vols"), Robes.Num(), Chats.Num(), Perchoirs.Num(), Vols.Num());
	return true;
}

// ------------------------------------------------------------------ un animal
bool UVCAnimauxSousSysteme::Cree(FVCBete& B, FName Espece, FName Robe, double Echelle)
{
	const TObjectPtr<USkeletalMesh>* M = Acteur ? Acteur->Maillages.Find(Espece) : nullptr;
	if (!M || !*M || !Hote) return false;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Hote);
	C->SetMobility(EComponentMobility::Movable);
	C->SetSkeletalMeshAsset(*M);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetGenerateOverlapEvents(false);
	C->SetCanEverAffectNavigation(false);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	C->bEnableUpdateRateOptimizations = true;                     // cadence des poses selon la taille à l'écran
	C->SetBoundsScale(1.5f);                                      // ailes ouvertes, queue levée
	C->SetupAttachment(Hote->GetRootComponent());
	C->RegisterComponent();
	C->SetWorldScale3D(FVector(Echelle));
	C->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	C->SetAnimInstanceClass(UVCAnimauxAnim::StaticClass());
	static const TCHAR* Colliers[] = { TEXT("collier_rouge"), TEXT("collier_bleu"), TEXT("collier_cuir"), TEXT("collier_vert") };
	const FString E = Espece.ToString(), Rb = Robe.ToString();
	const TArray<FName> Slots = C->GetMaterialSlotNames();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FString S = Slots[i].ToString();
		FString N = E + TEXT("_") + Rb;
		if (S.EndsWith(TEXT("collier"))) N = Colliers[Hasard.RandHelper(4)];
		else if (S.EndsWith(TEXT("moustaches"))) N = E + (Rb == TEXT("noir") || Rb == TEXT("gris") ? TEXT("_moustaches_noires") : TEXT("_moustaches_claires"));
		else if (S.EndsWith(TEXT("plumes"))) N = E + TEXT("_plumes_") + Rb;
		if (const TObjectPtr<UMaterialInterface>* Mat = Acteur->Materiaux.Find(FName(*N))) C->SetMaterial(i, *Mat);
	}
	B.C = C;
	B.An = Cast<UVCAnimauxAnim>(C->GetAnimInstance());
	B.Espece = Espece;
	B.Clip = NAME_None;
	B.bMontre = true;
	return B.An.IsValid();
}

void UVCAnimauxSousSysteme::Detruit(FVCBete& B)
{
	if (USkeletalMeshComponent* C = B.C.Get()) C->DestroyComponent();
	B = FVCBete();
}

void UVCAnimauxSousSysteme::Montre(FVCBete& B, bool bMontre)
{
	if (B.bMontre == bMontre || !B.C.IsValid()) return;
	B.bMontre = bMontre;
	B.C->SetVisibility(bMontre);
	B.C->SetComponentTickEnabled(bMontre);
}

bool UVCAnimauxSousSysteme::Joue(FVCBete& B, FName Clip, float Fondu, float Cadence, bool bBoucle, float Debut)
{
	UVCAnimauxAnim* An = B.An.Get();
	if (!An) return false;
	if (B.Clip == Clip)
	{
		An->Cadence = Cadence;
		return true;
	}
	const TObjectPtr<UAnimSequenceBase>* S = Acteur->Clips.Find(FName(*(B.Espece.ToString() + TEXT("/") + Clip.ToString())));
	if (!S || !*S) return false;
	An->Joue(*S, B.Clip.IsNone() ? 0.f : Fondu, Cadence, bBoucle, Debut);
	B.Clip = Clip;
	B.DebutClip = T;
	return true;
}

double UVCAnimauxSousSysteme::DureeClip(FName Espece, FName Clip) const
{
	const TObjectPtr<UAnimSequenceBase>* S = Acteur->Clips.Find(FName(*(Espece.ToString() + TEXT("/") + Clip.ToString())));
	return S && *S ? (*S)->GetPlayLength() : 0.0;
}

void UVCAnimauxSousSysteme::Place(FVCBete& B, const FVector& P, double Yaw, double Roulis, double Tangage)
{
	// maillage tourné vers +Y : l'avant de l'animal est à Yaw ; le roulis se fait autour de l'axe du corps (Y du maillage), positif : aile droite levée
	if (USkeletalMeshComponent* C = B.C.Get())
	{
		const FQuat Q = FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(Yaw - 90.0)) * FQuat(FVector::XAxisVector, FMath::DegreesToRadians(Tangage)) * FQuat(FVector::YAxisVector, FMath::DegreesToRadians(Roulis));
		C->SetWorldLocationAndRotation(P, Q, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

/** Tourne la tête vers le visage du joueur, dans la limite du cou ; Poids 0 : regard au repos. */
void UVCAnimauxSousSysteme::Regard(FVCBete& B, const FVector& P, double Yaw, double HautTete, double Poids)
{
	UVCAnimauxAnim* An = B.An.Get();
	if (!An) return;
	An->Lacet = An->Tangage = 0.f;
	if (Poids <= 0.0 || !bPion) return;
	const FVector D = Pion + FVector(0, 0, 65.0) - (P + FVector(0, 0, HautTete));
	const double A = FMath::FindDeltaAngleDegrees(Yaw, D.Rotation().Yaw);
	if (FMath::Abs(A) > 115.0) return;                           // derrière lui : il ne se dévisse pas le cou
	An->Lacet = (float)(FMath::Clamp(A, -72.0, 72.0) * Poids);
	An->Tangage = (float)(FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(D.Z, D.Size2D())), -30.0, 42.0) * Poids);
}

bool UVCAnimauxSousSysteme::Sol(const FVector& P, double Dessus, double Dessous, const AActor* Sauf, double& Z) const
{
	FHitResult H;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCAnimauxSol), true, Sauf);
	if (!GetWorld()->LineTraceSingleByObjectType(H, P + FVector(0, 0, Dessus), P - FVector(0, 0, Dessous), FCollisionObjectQueryParams(ECC_WorldStatic), Q) || H.bStartPenetrating) return false;
	Z = H.ImpactPoint.Z;
	return true;
}

// ------------------------------------------------------------------ chiens
void UVCAnimauxSousSysteme::RecenseChiens()
{
	for (int32 i = Chiens.Num() - 1; i >= 0; --i)
	{
		if (Chiens[i].Maitre.IsValid()) continue;                 // maître déchargé avec son quartier
		Detruit(Chiens[i].B);
		if (Chiens[i].Laisse.IsValid()) Chiens[i].Laisse->DestroyComponent();
		Chiens.RemoveAtSwap(i);
	}
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (!A->Tags.Num() || Dist2D(A->GetActorLocation(), Cam) > PORTEE) continue;
		FName Race;
		for (const FName& Tag : A->Tags)
		{
			const FString S = Tag.ToString();
			if (S.StartsWith(TEXT("vc_chien="))) Race = FName(*S.Mid(9));
		}
		if (Race.IsNone() || !Robes.Contains(Race) || Chiens.ContainsByPredicate([A](const FVCChien& D) { return D.Maitre.Get() == A; })) continue;
		FVCChien D;
		D.Maitre = A;
		TInlineComponentArray<USkeletalMeshComponent*> Ms(A);
		for (USkeletalMeshComponent* M : Ms)
		{
			for (int32 b = 0; b < M->GetNumBones() && D.OsMain.IsNone(); ++b)
			{
				const FString N = Simple(M->GetBoneName(b));
				if (N == TEXT("bip01rhand") || N == TEXT("handr")) { D.OsMain = M->GetBoneName(b); D.Main = M; }
			}
		}
		// robe et taille tirées du nom du maître : le même chien à chaque partie
		const uint32 G = GetTypeHash(A->GetFName().ToString());
		const TArray<FName>& Rs = Robes[Race];
		if (!Cree(D.B, Race, Rs[G % Rs.Num()], .95 + .10 * ((G / 7) % 11) / 10.0)) continue;
		if (const TPair<FName, FVector>* At = Attaches.Find(Race))
		{
			D.OsAttache = At->Key;
			const FReferenceSkeleton& Ref = D.B.C->GetSkeletalMeshAsset()->GetRefSkeleton();
			FTransform Rt = FTransform::Identity;
			for (int32 b = Ref.FindBoneIndex(At->Key); b != INDEX_NONE; b = Ref.GetParentIndex(b)) Rt = Rt * Ref.GetRefBonePose()[b];
			D.Attache = Rt.InverseTransformPosition(At->Value);
		}
		if (!D.OsMain.IsNone() && !D.OsAttache.IsNone())
		{
			UCableComponent* L = NewObject<UCableComponent>(Hote);
			L->SetMobility(EComponentMobility::Movable);
			L->NumSegments = 12;
			L->NumSides = 5;
			L->CableWidth = 1.1f;
			L->CableLength = 120.f;
			L->SolverIterations = 6;
			L->SubstepTime = .02f;
			L->TileMaterial = 4.f;
			L->bAttachStart = L->bAttachEnd = true;
			L->SetupAttachment(Hote->GetRootComponent());
			L->SetWorldLocation(A->GetActorLocation() + FVector(0, 0, 80));
			L->SetAttachEndToComponent(Hote->GetRootComponent());   // racine à l'origine du monde : EndLocation est une position du monde
			L->EndLocation = A->GetActorLocation() + FVector(0, 0, 50);
			L->RegisterComponent();
			L->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			L->SetCanEverAffectNavigation(false);
			if (const TObjectPtr<UMaterialInterface>* Mat = Acteur->Materiaux.Find(G % 2 ? TEXT("collier_cuir") : TEXT("collier_bleu"))) L->SetMaterial(0, *Mat);
			D.Laisse = L;
		}
		D.ProchainFlaire = T + Hasard.FRandRange(4.0, 14.0);
		Chiens.Add(MoveTemp(D));
	}
}

void UVCAnimauxSousSysteme::TickChien(FVCChien& D, float Dt)
{
	AActor* A = D.Maitre.Get();
	if (!A || !D.B.Valide()) return;
	const FVector PM = A->GetActorLocation();
	const bool bLoin = Dist2D(PM, Cam) > PORTEE || A->IsHidden();
	Montre(D.B, !bLoin);
	if (D.Laisse.IsValid() && D.Laisse->IsVisible() == bLoin)
	{
		D.Laisse->SetVisibility(!bLoin);
		D.Laisse->SetComponentTickEnabled(!bLoin);
	}
	if (bLoin) { D.bPose = false; return; }

	const FVector Av = A->GetActorForwardVector().GetSafeNormal2D(), Dr(-Av.Y, Av.X, 0.0);
	// à droite de la main qui tient la laisse ; sinon plus près, derrière à droite, derrière
	static const FVector2D Places[] = { { 58, 42 }, { 46, -12 }, { 24, -88 }, { -14, -104 } };
	const auto Lieu = [&](int32 k, double Avance) { return PM + Dr * Places[k].X + Av * (Places[k].Y + Avance); };
	if (!D.bPose || Dist2D(D.P, PM) > 420.0)                      // première image, ou maître replacé ailleurs
	{
		D.P = Lieu(0, 0.0);
		D.P.Z = D.ZSol = PM.Z;
		D.PMaitre = PM;
		D.V = D.VMaitre = FVector2D::ZeroVector;
		D.Yaw = Av.Rotation().Yaw;
		D.Etat = 0;
		D.bPose = true;
		D.ProchainTest = 0.0;
	}
	if (Dt > 1e-4f)
	{
		const FVector2D Vi = FVector2D(PM - D.PMaitre) / Dt;
		D.VMaitre = FMath::Vector2DInterpTo(D.VMaitre, Vi.GetClampedToMaxSize(400.0), Dt, 6.f);
		D.PMaitre = PM;
	}
	if (T >= D.ProchainTest)                                      // place libre et hauteur du sol, quatre fois par seconde
	{
		D.ProchainTest = T + .25;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCAnimauxChien), false, A);
		Q.AddIgnoredActor(Hote);
		int32 Libre = 2;
		for (int32 k = 0; k < 4; ++k)
		{
			bool bPris = false;
			for (const double Avance : { 0.0, 70.0 })
				bPris |= GetWorld()->OverlapBlockingTestByChannel(Lieu(k, D.VMaitre.Size() > 20.0 ? Avance : 0.0) + FVector(0, 0, 42), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(24.f), Q);
			if (!bPris) { Libre = k; break; }
		}
		D.Place = Libre;
		double Z;
		if (Sol(FVector(D.P.X, D.P.Y, PM.Z), 45.0, 70.0, A, Z)) D.ZSol = Z;
		else D.ZSol = PM.Z;
	}
	const FVector But = Lieu(D.Place, 0.0);
	const FVector2D Ecart = FVector2D(But - D.P);
	const double VM = D.VMaitre.Size();
	const bool bArret = VM < 18.0;
	FVector2D Voulu = FVector2D::ZeroVector;
	if (!bArret || Ecart.Size() > (D.Etat == 0 ? 22.0 : 85.0))
	{
		Voulu = D.VMaitre + Ecart * 1.5;
		// contourne le joueur
		if (bPion)
		{
			const FVector2D E = FVector2D(D.P - Pion);
			if (E.Size() < 75.0 && FMath::Abs(Pion.Z - D.P.Z) < 200.0) Voulu += E.GetSafeNormal() * (75.0 - E.Size()) * 4.0;
		}
		Voulu = Voulu.GetClampedToMaxSize(FMath::Max(330.0, VM * 1.3));
	}
	const bool bVeutAller = Voulu.Size() > 16.0;
	// états à l'arrêt
	if (D.Etat == 3 && bVeutAller)
	{
		D.Etat = 5;
		D.Fin = T + DureeClip(D.B.Espece, TEXT("assis_debout")) / 1.25 - .08;
		Joue(D.B, TEXT("assis_debout"), .12f, 1.25f, false, 0.f);
	}
	else if ((D.Etat == 1 || D.Etat == 4) && bVeutAller) D.Etat = 0;
	else if (D.Etat == 5 && T >= D.Fin) D.Etat = bVeutAller ? 0 : 1;
	const bool bFixe = D.Etat == 2 || D.Etat == 3 || D.Etat == 5;
	if (bFixe) Voulu = FVector2D::ZeroVector;
	D.V = FMath::Vector2DInterpTo(D.V, Voulu, Dt, bFixe ? 12.f : 4.5f);
	D.Vitesse = D.V.Size();
	D.P += FVector(D.V.X, D.V.Y, 0.0) * Dt;
	D.P.Z = FMath::FInterpTo(D.P.Z, D.ZSol, Dt, 10.f);
	if (!bFixe) D.Yaw = Tourne(D.Yaw, D.Vitesse > 25.0 ? FMath::RadiansToDegrees(FMath::Atan2(D.V.Y, D.V.X)) : Av.Rotation().Yaw, (D.Vitesse > 25.0 ? 230.0 : 45.0) * Dt);

	if (D.Etat == 0)
	{
		if (D.Vitesse > 14.0)
		{
			D.Immobile = T;
			if (T > D.ProchainFlaire) { D.FinFlaire = T + Hasard.FRandRange(1.8, 4.5); D.ProchainFlaire = D.FinFlaire + Hasard.FRandRange(7.0, 22.0); }
			const TCHAR* C = D.Vitesse > (D.B.Clip == TEXT("trot") ? 150.0 : 178.0) ? TEXT("trot") : (T < D.FinFlaire && D.Vitesse < 135.0 ? TEXT("marche_flaire") : TEXT("marche"));
			const double Vc = FMath::Max(20.0, Vitesses.FindRef(FName(*(D.B.Espece.ToString() + TEXT("/") + C)))) * D.B.C->GetComponentScale().X;
			Joue(D.B, C, .28f, (float)FMath::Clamp(D.Vitesse / Vc, .45, 1.55));
		}
		else
		{
			Joue(D.B, TEXT("debout"), .3f);
			if (T - D.Immobile > 1.0) { D.Etat = 1; D.Fin = T + Hasard.FRandRange(.4, 2.0); }
		}
	}
	else if (D.Etat == 1)
	{
		Joue(D.B, TEXT("debout"), .3f);
		if (T >= D.Fin)
		{
			if (Hasard.FRand() < .62)
			{
				D.Etat = 2;
				D.Fin = T + DureeClip(D.B.Espece, TEXT("debout_assis")) - .06;
				Joue(D.B, TEXT("debout_assis"), .2f, 1.f, false, 0.f);
			}
			else { D.Etat = 4; D.Fin = T + Hasard.FRandRange(2.5, 5.0); }
		}
	}
	else if (D.Etat == 2 && T >= D.Fin) { D.Etat = 3; Joue(D.B, TEXT("assis"), .15f, 1.f, true, 0.f); }
	else if (D.Etat == 4)
	{
		Joue(D.B, TEXT("flaire"), .4f);
		if (T >= D.Fin) { D.Etat = 1; D.Fin = T + Hasard.FRandRange(1.0, 4.0); }
	}
	Place(D.B, D.P, D.Yaw);
	Regard(D.B, D.P, D.Yaw, 50.0, (D.Etat == 1 || D.Etat == 3) && bPion && FVector::Dist(Pion, D.P) < 420.0 ? .85 : 0.0);

	if (UCableComponent* L = D.Laisse.Get())
	{
		const FVector M = D.Main.IsValid() ? D.Main->GetBoneLocation(D.OsMain) : PM + FVector(0, 0, 85);
		const FVector C = D.B.C->GetBoneTransform(D.OsAttache).TransformPosition(D.Attache);
		L->SetWorldLocation(M);
		L->EndLocation = C;
		L->CableLength = (float)FMath::Max(112.0, FVector::Dist(M, C) * 1.05);      // se tend quand le chien traîne, pend quand il est près
	}
}

// ------------------------------------------------------------------ chats
void UVCAnimauxSousSysteme::Fuit(FVCChat& D)
{
	// le refuge qui l'éloigne le plus du joueur, sans passer devant lui
	int32 Choix = INDEX_NONE;
	double Mieux = -1e9;
	for (int32 k = 0; k < D.Fuites.Num(); ++k)
	{
		if (k == D.Refuge) continue;
		const FVector2D Dir = FVector2D(D.Fuites[k][0] - D.P).GetSafeNormal(), Vers = FVector2D(Pion - D.P).GetSafeNormal();
		const double N = Dist2D(D.Fuites[k].Last(), Pion) - 500.0 * FMath::Max(0.0, FVector2D::DotProduct(Dir, Vers));
		if (N > Mieux) { Mieux = N; Choix = k; }
	}
	if (Choix == INDEX_NONE) return;
	D.Route.Reset();
	if (D.Etat == 2 && D.Fuites.IsValidIndex(D.Refuge))           // déjà réfugié : il repart par où il est venu, puis de l'autre côté
	{
		for (int32 i = D.Fuites[D.Refuge].Num() - 2; i >= 0; --i) D.Route.Add(D.Fuites[D.Refuge][i]);
	}
	D.Route.Append(D.Fuites[Choix]);
	D.Refuge = Choix;
	FName Leve;
	if (D.B.Clip == TEXT("assis") || D.B.Clip == TEXT("toilette")) Leve = TEXT("assis_debout");
	else if (D.B.Clip == TEXT("couche") || D.B.Clip == TEXT("dort")) Leve = TEXT("couche_debout");
	D.Fin = T;
	if (!Leve.IsNone())
	{
		Joue(D.B, Leve, .08f, 2.4f, false, 0.f);
		D.Fin = T + DureeClip(D.B.Espece, Leve) / 2.4 - .05;
	}
	D.File.Reset();
	D.Etat = 1;
	D.Chute = D.P.Z - D.Route[0].Z > 25.0 ? -1.0 : 0.0;           // perché : il saute d'abord à terre
	D.ZDepart = D.P.Z;
	D.Loin = T;
}

void UVCAnimauxSousSysteme::TickChat(FVCChat& D, float Dt)
{
	const double Dc = Dist2D(D.P, Cam);
	if (!D.B.C.IsValid())
	{
		if (Dc > PORTEE || !Cree(D.B, TEXT("chat"), D.Robe, D.Echelle)) return;
		D.B.bMontre = true;
		D.Fin = 0.0;
	}
	if (Dc > PORTEE + 400.0)
	{
		if (D.B.bMontre) Montre(D.B, false);
		if (D.Etat != 0) { D.Etat = 0; D.Refuge = INDEX_NONE; D.P = D.Pos; D.Yaw = D.Lacet; D.B.Clip = NAME_None; D.Fin = 0.0; D.File.Reset(); }   // hors de vue : il est rentré
		return;
	}
	Montre(D.B, true);
	if (!D.bCale)                                                 // posé sur ce qu'il y a vraiment sous lui (la collision peut arriver après lui)
	{
		double Z;
		if (Sol(D.Pos, 35.0, 60.0, nullptr, Z)) { D.Pos.Z = Z; if (D.Etat == 0) D.P.Z = Z; D.bCale = true; }
	}
	const double Dp = bPion ? FVector::Dist(Pion - FVector(0, 0, 90), D.P) : 1e9;
	const double Vp = VPion.Size2D();
	const double Approche = Dp > 1.0 ? FVector::DotProduct(VPion, (D.P - Pion).GetSafeNormal2D()) : 0.0;
	// elle court vers lui, ou marche vite tout près : il file ; à pas lents, il se laisse regarder
	const bool bPeur = (Approche > 260.0 && Dp < 520.0) || (Vp > 170.0 && Dp < 190.0) || (Vp > 90.0 && Dp < 75.0);
	if (D.Etat == 0 || D.Etat == 2)
	{
		if (bPeur && D.Fuites.Num() > (D.Etat == 2 ? 1 : 0)) Fuit(D);
	}
	if (D.Etat == 0 || D.Etat == 2)
	{
		if (T >= D.Fin)
		{
			if (D.File.Num())
			{
				const FName C = D.File[0];
				D.File.RemoveAt(0);
				const bool bUnique = C.ToString().Contains(TEXT("_")) || C == TEXT("etire");
				Joue(D.B, C, C == TEXT("dort") || C == TEXT("couche") ? .7f : .25f, 1.f, !bUnique, bUnique ? 0.f : (D.B.Clip.IsNone() ? -1.f : 0.f));
				D.Fin = T + (bUnique ? DureeClip(D.B.Espece, C) - .1 : C == TEXT("toilette") ? 6.0 * (1 + Hasard.RandHelper(2)) - .1 : Hasard.FRandRange(14.0, 40.0));
				if (C == TEXT("debout")) D.Fin = T + Hasard.FRandRange(1.0, 3.5);
			}
			else
			{
				// posture suivante, par des passages naturels
				const FName But = D.Etat == 2 ? FName(TEXT("assis")) : D.Postures[Hasard.RandHelper(D.Postures.Num())];
				const FName De = D.B.Clip;
				const auto Couche = [](FName N) { return N == TEXT("couche") || N == TEXT("dort"); };
				const auto Assis = [](FName N) { return N == TEXT("assis") || N == TEXT("toilette"); };
				if (De.IsNone() || De == But || (Couche(De) && Couche(But)) || (Assis(De) && Assis(But))) D.File.Add(But);
				else
				{
					if (Assis(De)) D.File.Add(TEXT("assis_debout"));
					else if (Couche(De)) D.File.Add(TEXT("couche_debout"));
					if (!De.IsNone() && Hasard.FRand() < .45 && D.Support != TEXT("tonneau") && D.Support != TEXT("banc")) D.File.Add(TEXT("etire"));
					D.File.Add(Couche(But) ? TEXT("debout_couche") : TEXT("debout_assis"));
					D.File.Add(Couche(But) ? TEXT("couche") : TEXT("assis"));
					if (But != D.File.Last()) D.File.Add(But);
				}
				D.B.DebutClip = T;
			}
		}
		const bool bRegarde = Dp < 750.0 && (D.B.Clip == TEXT("assis") || D.B.Clip == TEXT("couche") || D.B.Clip == TEXT("debout"));
		// une approche le réveille
		if (Dp < 330.0 && Vp > 40.0 && D.B.Clip == TEXT("dort")) { D.File = { TEXT("couche") }; D.Fin = T; }
		Regard(D.B, D.P, D.Yaw, D.B.Clip == TEXT("couche") ? 20.0 : 32.0, bRegarde ? .95 : 0.0);
		if (D.Etat == 2)
		{
			if (Dp < 1700.0) D.Loin = T;
			if (T - D.Loin > 15.0)                                // le calme est revenu : il rentre
			{
				if (!D.B.C->WasRecentlyRendered(1.f)) { D.Etat = 0; D.P = D.Pos; D.Yaw = D.Lacet; D.Refuge = INDEX_NONE; D.B.Clip = NAME_None; D.File.Reset(); D.Fin = 0.0; }
				else if (D.Fuites.IsValidIndex(D.Refuge) && FMath::Abs(D.Pos.Z - D.P.Z) < 25.0)
				{
					D.Route.Reset();
					for (int32 i = D.Fuites[D.Refuge].Num() - 2; i >= 0; --i) D.Route.Add(D.Fuites[D.Refuge][i]);
					D.Route.Add(D.Pos);
					D.Etat = 3;
					D.Fin = T + DureeClip(D.B.Espece, TEXT("assis_debout")) - .05;
					Joue(D.B, TEXT("assis_debout"), .2f, 1.f, false, 0.f);
				}
			}
		}
		Place(D.B, D.P, D.Yaw);
		return;
	}
	// en chemin
	Regard(D.B, D.P, D.Yaw, 25.0, 0.0);
	if (D.Etat == 3 && bPeur) { D.Etat = 2; Fuit(D); }
	if (T < D.Fin) { Place(D.B, D.P, D.Yaw); return; }
	if (!D.Route.Num())
	{
		if (D.Etat == 3) { D.Etat = 0; D.Refuge = INDEX_NONE; }
		else { D.Etat = 2; D.Loin = T; }
		D.File = { TEXT("debout") };
		D.Fin = T;
		Place(D.B, D.P, D.Yaw);
		return;
	}
	const FVector But = D.Route[0];
	const FVector2D E = FVector2D(But - D.P);
	const double Vit = D.Etat == 3 ? Vitesses.FindRef(TEXT("chat/marche")) : (Dp < 600.0 ? 330.0 : 240.0);
	if (D.Chute != 0.0)                                           // saut du perchoir vers le premier point, .42 s
	{
		if (D.Chute < 0.0) { D.Chute = T; Joue(D.B, TEXT("trot"), .1f, .5f); }
		const double U = FMath::Clamp((T - D.Chute) / .42, 0.0, 1.0);
		const FVector Dp0(D.Pos.X, D.Pos.Y, D.ZDepart);
		D.P = FMath::Lerp(Dp0, But, U);
		D.P.Z = FMath::Lerp(D.ZDepart, But.Z, U * U) + 14.0 * FMath::Sin(PI * U);
		D.Yaw = Tourne(D.Yaw, FMath::RadiansToDegrees(FMath::Atan2(But.Y - Dp0.Y, But.X - Dp0.X)), 900.0 * Dt);
		if (U >= 1.0) { D.Chute = 0.0; D.Route.RemoveAt(0); }
		Place(D.B, D.P, D.Yaw);
		return;
	}
	const double Pas = Vit * Dt;
	if (E.Size() <= FMath::Max(Pas, 4.0)) D.Route.RemoveAt(0);
	if (E.Size() > .1)
	{
		const FVector2D Dir = E.GetSafeNormal();
		D.Yaw = Tourne(D.Yaw, FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X)), (D.Etat == 3 ? 200.0 : 620.0) * Dt);
		D.P += FVector(Dir.X, Dir.Y, 0.0) * FMath::Min(Pas, E.Size());
		D.P.Z = FMath::FInterpTo(D.P.Z, But.Z, Dt, 8.f);
	}
	const TCHAR* C = D.Etat == 3 ? TEXT("marche") : TEXT("trot");
	const double Vc = FMath::Max(20.0, Vitesses.FindRef(FName(*(FString(TEXT("chat/")) + C)))) * D.Echelle;
	Joue(D.B, C, .1f, (float)FMath::Clamp(Vit / Vc, .5, 1.6));
	Place(D.B, D.P, D.Yaw);
}

// ------------------------------------------------------------------ pigeons
void UVCAnimauxSousSysteme::Rend(FVCPigeon& D)
{
	if (AActor* A = D.A.Get()) A->SetActorHiddenInGame(false);
	Detruit(D.B);
}

void UVCAnimauxSousSysteme::RecensePigeons()
{
	if (!Robes.Contains(TEXT("pigeon"))) return;
	if (!ClassePigeon)
	{
		ClassePigeon = LoadClass<AActor>(nullptr, TEXT("/Game/Oiseaux/BP_Pigeon.BP_Pigeon_C"));
		if (ClassePigeon) PEtat = FindFProperty<FDoubleProperty>(ClassePigeon, TEXT("Etat"));
	}
	if (!ClassePigeon) return;
	if (T >= ProchainTous)
	{
		ProchainTous = T + 3.0;
		TousPigeons.Reset();
		for (TActorIterator<AActor> It(GetWorld(), ClassePigeon); It; ++It) if (Dist2D(It->GetActorLocation(), Cam) < 9000.0) TousPigeons.Add(*It);
	}
	for (int32 i = Pigeons.Num() - 1; i >= 0; --i)
	{
		FVCPigeon& D = Pigeons[i];
		const double Dc = Dist2D(D.P, Cam);
		if (D.A.IsValid() && D.Etat < 2 && (Dc < LACHE_PIGEONS || (Dc < 1.4 * LACHE_PIGEONS && D.B.C.IsValid() && D.B.C->WasRecentlyRendered(.3f)))) continue;
		if (D.A.IsValid() && D.Etat >= 2 && Dc < PORTEE) continue;
		Rend(D);
		Pigeons.RemoveAtSwap(i);
	}
	struct FCand { double D; AActor* A; };
	TArray<FCand> Cs;
	for (const TWeakObjectPtr<AActor>& W : TousPigeons)
	{
		AActor* A = W.Get();
		if (!A) continue;
		const double Dc = Dist2D(A->GetActorLocation(), Cam);
		if (Dc > PORTEE_PIGEONS || A->IsHidden() || (PEtat && PEtat->GetPropertyValue_InContainer(A) > .5)) continue;
		Cs.Add({ Dc, A });
	}
	Cs.Sort([](const FCand& X, const FCand& Y) { return X.D < Y.D; });
	const TArray<FName>& Rs = Robes[TEXT("pigeon")];
	const auto Vect = [this](const TCHAR* Nom, const AActor* A)
	{
		const FStructProperty* S = FindFProperty<FStructProperty>(ClassePigeon, Nom);
		return S ? *S->ContainerPtrToValuePtr<FVector>(A) : A->GetActorLocation();
	};
	int32 Neufs = 0;
	for (const FCand& C : Cs)
	{
		if (Pigeons.Num() >= MAX_PIGEONS || Neufs >= 4) break;    // au plus quatre par passage : pas d'à-coup
		FVCPigeon D;
		D.A = C.A;
		const uint32 G = GetTypeHash(C.A->GetFName().ToString());
		// biset le plus courant, puis sombre ; roux et pie plus rares
		const int32 r = G % 10;
		const int32 k = FMath::Min(r < 5 ? 0 : r < 8 ? 1 : r < 9 ? 2 : 3, Rs.Num() - 1);
		if (!Cree(D.B, TEXT("pigeon"), Rs[k], .94 + .012 * ((G / 11) % 11))) break;
		D.Home = Vect(TEXT("Home"), C.A);
		D.Autre = Vect(TEXT("Autre"), C.A);
		if (Dist2D(C.A->GetActorLocation(), D.Autre) < Dist2D(C.A->GetActorLocation(), D.Home)) Swap(D.Home, D.Autre);    // VCNatif garde sa propre paire : on lit où il est
		D.P = C.A->GetActorLocation();
		D.P.Z = D.Home.Z;
		D.Yaw = C.A->GetActorRotation().Yaw;
		D.Fin = 0.0;
		C.A->SetActorHiddenInGame(true);
		Pigeons.Add(MoveTemp(D));
		++Neufs;
	}
}

/** vc.oiseaux 1 : VCFoule conduit le BP_Pigeon masqué (place, inclinaison, code du mouvement dans Etat) ; la copie animée est exactement au même endroit. */
void UVCAnimauxSousSysteme::SuitPigeon(FVCPigeon& D, const AActor* A, float Dt)
{
	const double E = PEtat ? PEtat->GetPropertyValue_InContainer(A) : 0.0;
	const FVector P = A->GetActorLocation();
	const FRotator R = A->GetActorRotation();
	if (Dt > 1e-4f) D.Allure = FMath::FInterpTo(D.Allure, FMath::Min(1500.0, FVector::Dist(P, D.P) / Dt), Dt, 14.0);
	D.P = P;
	D.Yaw = R.Yaw;
	D.Depart = 0.0;
	D.bParti = E > .5;
	if (E > .5)
	{
		// les clips contiennent l'assiette du corps (42 degrés à l'envol, 48 à la pose) ; cadences : 8,5, 6,2 et 7,5 battements par seconde
		D.Etat = 2;
		if (E < 1.5) Joue(D.B, TEXT("envol"), .08f, .85f);
		else if (E < 2.5) Joue(D.B, TEXT("vol"), .2f, .93f);
		else if (E < 3.5) Joue(D.B, TEXT("plane"), .2f);
		else Joue(D.B, TEXT("pose"), .2f, .86f);
		Place(D.B, D.P, D.Yaw, -R.Roll);
		return;
	}
	const bool bMarche = E > .15;
	D.Etat = bMarche ? 1 : 0;
	if (bMarche && D.Allure > 3.0)
	{
		const double Vc = FMath::Max(10.0, Vitesses.FindRef(TEXT("pigeon/marche"))) * D.B.C->GetComponentScale().X;
		Joue(D.B, TEXT("marche"), .15f, (float)FMath::Clamp(D.Allure / Vc, .3, 2.6));      // les pas suivent la vitesse réelle : les pattes ne glissent pas
	}
	else if (E > .05 && !bMarche) Joue(D.B, TEXT("picore"), .2f);
	else Joue(D.B, TEXT("debout"), .16f);
	Place(D.B, D.P, D.Yaw);
}

void UVCAnimauxSousSysteme::TickPigeon(FVCPigeon& D, float Dt)
{
	AActor* A = D.A.Get();
	if (!A || !D.B.Valide()) return;
	if (A->ActorHasTag(TEXT("vc_oiseau_guide"))) { SuitPigeon(D, A, Dt); return; }
	const bool bEtat = PEtat && PEtat->GetPropertyValue_InContainer(A) > .5;
	const double Dp = bPion ? Dist2D(D.P, Pion) : 1e9;
	const auto Decolle = [&](int32 Etat)
	{
		D.Etat = Etat;
		D.T0 = T;
		D.Dep = D.P;
		D.Arr = Etat == 2 ? D.Autre : D.Home;
		D.Rayon = Hasard.FRandRange(260.0, 480.0);
		D.Haut = Hasard.FRandRange(260.0, 460.0);
		D.Duree = Etat == 2 ? FMath::Clamp(Dist2D(D.Dep, D.Arr) / 720.0, 2.6, 4.8) : Hasard.FRandRange(3.8, 5.4);
		D.Depart = 0.0;
		const FVector2D L = bPion ? FVector2D(D.P - Pion).GetSafeNormal() : FVector2D(1, 0);
		D.Cible = FVector(L.X, L.Y, 0.0);
		Joue(D.B, TEXT("envol"), .08f, 1.f);
	};
	// c'est le BP_Pigeon masqué qui décide de fuir et où aller (VCNatif) : la copie visible suit la même règle, à sa façon
	if (bEtat && !D.bParti && D.Etat != 2)
	{
		Decolle(2);
		for (FVCPigeon& V : Pigeons)                              // les voisins partent avec lui, chacun avec son petit retard
			if (&V != &D && V.Etat < 2 && V.Depart <= 0.0 && Dist2D(V.P, D.P) < 300.0) V.Depart = T + Hasard.FRandRange(.05, .55);
	}
	D.bParti = bEtat;
	if (D.Etat < 2 && D.Depart > 0.0 && T >= D.Depart) Decolle(3);

	if (D.Etat >= 2)
	{
		const double U = (T - D.T0) / D.Duree;
		const FVector Avant = D.P;
		if (U >= 1.0)
		{
			D.P = D.Arr;
			if (D.Etat == 2) Swap(D.Home, D.Autre);
			D.Etat = 0;
			D.Roulis = 0.0;
			D.Fin = T + Hasard.FRandRange(.8, 2.2);
			Joue(D.B, TEXT("debout"), .14f);
			Place(D.B, D.P, D.Yaw);
			return;
		}
		const double S = .45 * U + .55 * Lisse(U);                // départ vif, arrivée freinée
		D.P = FMath::Lerp(D.Dep, D.Arr, S);
		if (D.Etat == 3)                                          // un tour : cercle qui revient au point de départ, tangent à la fuite
		{
			const FVector2D Fuite(D.Cible);                       // direction prise au décollage
			const double An = 2.0 * PI * S, R = D.Rayon;
			const FVector2D N(-Fuite.Y, Fuite.X);
			const FVector2D Q = Fuite * (R * FMath::Sin(An)) + N * (R * (1.0 - FMath::Cos(An)));
			D.P += FVector(Q.X, Q.Y, 0.0);
		}
		D.P.Z += D.Haut * FMath::Pow(FMath::Sin(PI * FMath::Pow(U, .72)), .85);
		const FVector Dv = D.P - Avant;
		if (Dv.Size2D() > .5)
		{
			const double Av0 = D.Yaw;
			D.Yaw = Tourne(D.Yaw, Dv.Rotation().Yaw, 420.0 * Dt);
			const double Taux = Dt > 1e-4f ? FMath::FindDeltaAngleDegrees(Av0, D.Yaw) / Dt : 0.0;
			D.Roulis = FMath::FInterpTo(D.Roulis, FMath::Clamp(Taux * .30, -40.0, 40.0), Dt, 5.f);
		}
		const double Reste = (1.0 - U) * D.Duree, Ecoule = U * D.Duree;
		if (Reste < .55) Joue(D.B, TEXT("pose"), .18f);
		else if (Ecoule > .65) Joue(D.B, U > .62 && U < .78 && D.Etat == 2 ? TEXT("plane") : TEXT("vol"), .16f);
		Place(D.B, D.P, D.Yaw, D.Roulis);
		return;
	}
	// au sol : picore par séries, marche, regarde ; s'écarte à pied avant de devoir s'envoler
	const double VMarche = FMath::Max(10.0, Vitesses.FindRef(TEXT("pigeon/marche")));
	if (Dp < 680.0 && Dp > FUITE_PIGEON * .9 && D.Etat == 0 && VPion.Size2D() > 30.0)
	{
		const FVector2D Loin = FVector2D(D.P - Pion).GetSafeNormal().GetRotated(Hasard.FRandRange(-35.0, 35.0));
		const FVector Q = D.P + FVector(Loin.X, Loin.Y, 0.0) * Hasard.FRandRange(70.0, 130.0);
		if (Dist2D(Q, D.Home) < 170.0) { D.Cible = Q; D.Etat = 1; }
	}
	if (D.Etat == 0 && T >= D.Fin)
	{
		const double R = Hasard.FRand();
		if (R < .50) { Joue(D.B, TEXT("picore"), .2f, (float)Hasard.FRandRange(.9, 1.15)); D.Fin = T + 2.6 * (1 + Hasard.RandHelper(3)); }
		else if (R < .72) { Joue(D.B, TEXT("debout"), .2f); D.Fin = T + Hasard.FRandRange(1.0, 4.0); }
		else
		{
			const double An = Hasard.FRandRange(0.0, 2.0 * PI), Q = Hasard.FRandRange(25.0, 90.0);
			D.Cible = D.Home + FVector(FMath::Cos(An) * Q, FMath::Sin(An) * Q, 0.0);
			D.Etat = 1;
		}
	}
	if (D.Etat == 1)
	{
		const FVector2D E = FVector2D(D.Cible - D.P);
		const double Presse = Dp < 700.0 ? 1.55 : 1.0;
		const double Vers = FMath::RadiansToDegrees(FMath::Atan2(E.Y, E.X));
		D.Yaw = Tourne(D.Yaw, Vers, 260.0 * Dt);
		if (E.Size() < 4.0) { D.Etat = 0; D.Fin = T; }
		else
		{
			const double Face = FMath::Max(0.0, FMath::Cos(FMath::DegreesToRadians(FMath::FindDeltaAngleDegrees(D.Yaw, Vers))));
			const double Pas = FMath::Min(E.Size(), VMarche * Presse * Face * Dt);
			const double Ca = FMath::DegreesToRadians(D.Yaw);
			D.P += FVector(FMath::Cos(Ca), FMath::Sin(Ca), 0.0) * Pas;
			Joue(D.B, TEXT("marche"), .15f, (float)Presse);
		}
	}
	D.P.Z = D.Home.Z;
	Place(D.B, D.P, D.Yaw);
}

// ------------------------------------------------------------------ mouettes
bool UVCAnimauxSousSysteme::ChargeVols()
{
	const TSharedPtr<FJsonObject> O = VCVol::LitDonnees();
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!O.IsValid() || !O->TryGetArrayField(TEXT("boucles"), L)) return false;
	const FVCReglesVol Rp = VCVol::Regles(O, TEXT("pigeon"));
	ReglesMouette = MakeShared<FVCReglesVol>(VCVol::Regles(O, TEXT("mouette")));
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TSharedPtr<FVCBoucle> B = MakeShared<FVCBoucle>();
		B->Lit(V->AsObject(), Rp, *ReglesMouette);
		Boucles.Add(B);                                           // (même indice que dans le fichier)
	}
	if (!O->TryGetArrayField(TEXT("perchoirs"), L)) return false;
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TSharedPtr<FJsonObject> Q = V->AsObject();
		const TArray<TSharedPtr<FJsonValue>>* D = nullptr;
		const TArray<TSharedPtr<FJsonValue>>* R = nullptr;
		FPerchoirVol X;
		X.Boucle = (int32)Q->GetNumberField(TEXT("boucle"));
		if (!Boucles.IsValidIndex(X.Boucle) || !Q->TryGetArrayField(TEXT("depart"), D) || !Q->TryGetArrayField(TEXT("arrivee"), R) || D->Num() < 3 || R->Num() < 3) continue;
		X.P = Vec(Q->GetArrayField(TEXT("pos")));
		X.Lacet = Q->GetNumberField(TEXT("lacet"));
		X.UDepart = (*D)[0]->AsNumber(); X.D1 = Vec((*D)[1]->AsArray()); X.D2 = Vec((*D)[2]->AsArray());
		X.URetour = (*R)[0]->AsNumber(); X.R1 = Vec((*R)[1]->AsArray()); X.R2 = Vec((*R)[2]->AsArray());
		PerchoirsVol.Add(X);
	}
	return true;
}

/** vc.oiseaux 1 : perchoir, courbe de départ, boucle large, courbe de retour ; toutes vérifiées contre la ville par vols_oiseaux.py. */
void UVCAnimauxSousSysteme::TickMouettesGuidees(float Dt)
{
	const TArray<FName>* Rs = Robes.Find(TEXT("mouette"));
	if (!Rs) return;
	const FVCReglesVol& Rg = *ReglesMouette;
	if (T >= ProchainesMouettes)
	{
		ProchainesMouettes = T + .7;
		for (int32 i = Mouettes.Num() - 1; i >= 0; --i)
		{
			if (Dist2D(Mouettes[i].P, Cam) < PORTEE + (Mouettes[i].Etat ? 5500.0 : 600.0)) continue;
			Detruit(Mouettes[i].B);
			Mouettes.RemoveAtSwap(i);
		}
		const auto Robe = [&](uint32 G) { return (*Rs)[(G / 2 + G) % Rs->Num()]; };
		int32 Volent = 0;
		for (const FVCMouette& D : Mouettes) Volent += D.Perchoir == INDEX_NONE;
		for (int32 k = 0; k < Boucles.Num() && Volent < 4 && Mouettes.Num() < MAX_MOUETTES; ++k)
		{
			const FVCBoucle& B = *Boucles[k];
			if (B.bPigeon || B.Tr.L <= 1.0 || Dist2D(B.C, Cam) > PORTEE + 3000.0 || Mouettes.ContainsByPredicate([k](const FVCMouette& D) { return D.Boucle == k && D.Perchoir == INDEX_NONE; })) continue;
			FVCMouette D;
			D.S = Hasard.FRandRange(0.0, B.Tr.L);
			D.P = B.Tr.Point(D.S);
			if (Dist2D(D.P, Cam) < 3000.0) continue;              // n'apparaît pas sous le nez du joueur
			if (!Cree(D.B, TEXT("mouette"), Robe(k * 5 + 2), .94 + .02 * (k % 6))) return;
			D.Boucle = k;
			D.Etat = 1;
			D.Vit = B.V;
			D.Yaw = B.Tr.Tangente(D.S).Rotation().Yaw;
			D.Bat = T + Hasard.FRandRange(1.0, 6.0);
			Joue(D.B, TEXT("plane"));
			Mouettes.Add(MoveTemp(D));
			++Volent;
		}
		for (int32 k = 0; k < PerchoirsVol.Num() && Mouettes.Num() < MAX_MOUETTES; ++k)
		{
			const FPerchoirVol& X = PerchoirsVol[k];
			const double Dc = Dist2D(X.P, Cam);
			if (Dc > PORTEE || Dc < 900.0 || Mouettes.ContainsByPredicate([k](const FVCMouette& D) { return D.Perchoir == k; })) continue;
			FVCMouette D;
			if (!Cree(D.B, TEXT("mouette"), Robe(k * 7 + 1), .94 + .02 * (k % 6))) return;
			D.Perchoir = k;
			D.Boucle = X.Boucle;
			D.P = X.P;
			D.Yaw = X.Lacet;
			D.Fin = T + Hasard.FRandRange(6.0, 25.0);
			Joue(D.B, TEXT("posee"));
			Mouettes.Add(MoveTemp(D));
		}
	}
	for (FVCMouette& D : Mouettes)
	{
		if (!D.B.Valide() || !Boucles.IsValidIndex(D.Boucle)) continue;
		const FVCBoucle& B = *Boucles[D.Boucle];
		const FPerchoirVol* X = PerchoirsVol.IsValidIndex(D.Perchoir) ? &PerchoirsVol[D.Perchoir] : nullptr;
		if (D.Etat == 0 && X)
		{
			const double Dp = bPion ? Dist2D(D.P, Pion) : 1e9;
			if (Dp < 330.0 || (Dp < 650.0 && VPion.Size2D() > 260.0))
			{
				D.Tr = MakeShared<FVCTrajet>();
				D.Tr->Construit(VCVol::Bezier(X->P, X->D1, X->D2, B.Point(X->UDepart)), Rg, B.V, 96, false);
				D.S = D.Vit = 0.0;
				D.Etat = 1;
				D.Fin = T + Hasard.FRandRange(18.0, 45.0);
				D.Bat = T + 4.0;
				Joue(D.B, TEXT("battement"), .15f, 3.8f);
				continue;
			}
			if (T >= D.Fin)
			{
				const bool bCrie = D.B.Clip != TEXT("posee_crie") && Hasard.FRand() < .35;
				Joue(D.B, bCrie ? TEXT("posee_crie") : TEXT("posee"), .3f, 1.f, true, 0.f);
				D.Fin = T + (bCrie ? 4.9 : Hasard.FRandRange(9.0, 30.0));
			}
			Regard(D.B, D.P, D.Yaw, 30.0, Dp < 900.0 && D.B.Clip == TEXT("posee") ? .7 : 0.0);
			Place(D.B, D.P, D.Yaw);
			continue;
		}
		const FVCTrajet* Tr = D.Tr.Get();
		if (Tr)
		{
			// quelqu'un sur le perchoir : elle freine sur sa courbe et attend un peu
			const bool bGene = D.Etat == 2 && bPion && Dist2D(X->P, Pion) < 260.0 && FMath::Abs(X->P.Z - Pion.Z) < 300.0;
			Tr->Avance(D.S, D.Vit, Dt, Rg, bGene ? Tr->L - 420.0 : 1e12);
			if (D.S >= Tr->L - .5)
			{
				if (D.Etat == 2)
				{
					D.Etat = 0;
					D.P = X->P;
					D.Roulis = D.Tangage = D.Vit = 0.0;
					D.Tr.Reset();
					D.Fin = T + Hasard.FRandRange(6.0, 20.0);
					Joue(D.B, TEXT("posee"), .3f);
					Place(D.B, D.P, D.Yaw);
					continue;
				}
				D.S = B.Abscisse(X->UDepart);
				D.Tr.Reset();
				Tr = nullptr;
			}
		}
		if (!Tr)
		{
			const double Avant = D.S;
			D.Vit = FMath::FInterpConstantTo(D.Vit, B.V, Dt, 250.0);
			D.S = FMath::Fmod(D.S + D.Vit * Dt, B.Tr.L);
			Tr = &B.Tr;
			if (X && T > D.Fin && (!bPion || Dist2D(X->P, Pion) > 1300.0))
			{
				const double Sr = B.Abscisse(X->URetour), Ecart = FMath::Fmod(Sr - Avant + B.Tr.L, B.Tr.L);
				if (Ecart <= D.Vit * Dt + 1.0)                    // au bon endroit de sa boucle : elle prend la courbe du retour
				{
					D.Tr = MakeShared<FVCTrajet>();
					D.Tr->Construit(VCVol::Bezier(B.Point(X->URetour), X->R1, X->R2, X->P), Rg, Rg.VFin, 96, false);
					D.S = FMath::Max(0.0, D.Vit * Dt - Ecart);
					D.Etat = 2;
					Tr = D.Tr.Get();
				}
			}
		}
		D.P = Tr->Point(D.S);
		const FVector Ta = Tr->Tangente(D.S);
		const double Pente = Ta.Z / FMath::Max(.2, Ta.Size2D());
		D.Yaw = Tourne(D.Yaw, FMath::RadiansToDegrees(FMath::Atan2(Ta.Y, Ta.X)), 260.0 * Dt);
		D.Roulis = FMath::FInterpTo(D.Roulis, VCVol::Inclinaison(D.Vit, Tr->Virage(D.S), 45.0), Dt, 2.5f);
		if (T > D.Bat + 5.0 + 4.0 * FMath::Frac(D.Perchoir * .37 + D.Boucle * .61)) D.Bat = T + Hasard.FRandRange(.9, 2.4);      // plane longtemps, bat des ailes par courtes séries
		const bool bLent = D.Vit < 480.0, bBat = Pente > .14 || T < D.Bat || bLent;
		D.Tangage = FMath::FInterpTo(D.Tangage, FMath::RadiansToDegrees(FMath::Atan(Pente)) * .7 + (bLent ? 22.0 : 3.0), Dt, 3.0);
		// un battement par boucle du clip (1,27 s) : 2,5 à 3 battements par seconde
		Joue(D.B, bBat ? TEXT("battement") : TEXT("plane"), .4f, bBat ? (bLent ? 3.8f : 3.2f) : 1.f);
		Regard(D.B, D.P, D.Yaw, 0.0, 0.0);
		Place(D.B, D.P, D.Yaw, -D.Roulis, D.Tangage);
	}
}

void UVCAnimauxSousSysteme::TickMouettes(float Dt)
{
	const TArray<FName>* Rs = Robes.Find(TEXT("mouette"));
	if (!Rs) return;
	static const IConsoleVariable* Neuf = nullptr;                // défini par VCFoule
	if (!Neuf) Neuf = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.oiseaux"));
	bool bGuide = Neuf && Neuf->GetInt() != 0;
	if (bGuide && !bVolsLus) { bVolsLus = true; if (!ChargeVols()) { PerchoirsVol.Reset(); Boucles.Reset(); } }
	bGuide = bGuide && PerchoirsVol.Num() > 0;
	if (bGuide != bGuidees)
	{
		bGuidees = bGuide;
		for (FVCMouette& D : Mouettes) Detruit(D.B);
		Mouettes.Reset();
	}
	if (bGuide) { TickMouettesGuidees(Dt); return; }
	if (T >= ProchainesMouettes)
	{
		ProchainesMouettes = T + .7;
		for (int32 i = Mouettes.Num() - 1; i >= 0; --i)
		{
			if (Dist2D(Mouettes[i].P, Cam) < PORTEE + (Mouettes[i].Etat ? 3500.0 : 600.0)) continue;
			Detruit(Mouettes[i].B);
			Mouettes.RemoveAtSwap(i);
		}
		const auto Ajoute = [&](int32 Per, int32 Vol)
		{
			FVCMouette D;
			const uint32 G = Per != INDEX_NONE ? Per * 7 + 1 : Vol * 5 + 2;
			if (!Cree(D.B, TEXT("mouette"), (*Rs)[(G / 2 + G) % Rs->Num()], .94 + .02 * (G % 6))) return;
			D.Perchoir = Per;
			D.Vol = Vol;
			if (Per != INDEX_NONE) { D.P = Perchoirs[Per].Key; D.Yaw = Perchoirs[Per].Value; Joue(D.B, TEXT("posee")); D.Fin = T + Hasard.FRandRange(6.0, 25.0); }
			else
			{
				const FVol& Q = Vols[Vol];
				const double An = 2.0 * PI * Q.Phase + T * Q.Sens * Q.Vitesse / Q.Rayon;
				D.P = Q.Centre + FVector(FMath::Cos(An), FMath::Sin(An), 0.0) * Q.Rayon + FVector(0, 0, Q.Hauteur);
				D.V = FVector(-FMath::Sin(An), FMath::Cos(An), 0.0) * Q.Sens * Q.Vitesse;
				D.Yaw = D.V.Rotation().Yaw;
				D.Etat = 1;
				D.Fin = 1e12;                                     // celle-ci ne se pose pas
				Joue(D.B, TEXT("plane"));
			}
			Mouettes.Add(MoveTemp(D));
		};
		int32 Volent = 0;
		for (const FVCMouette& D : Mouettes) Volent += D.Vol != INDEX_NONE && D.Perchoir == INDEX_NONE;
		for (int32 k = 0; k < Vols.Num() && Volent < 4 && Mouettes.Num() < MAX_MOUETTES; ++k)
		{
			if (Dist2D(Vols[k].Centre, Cam) > PORTEE + 1500.0 || Mouettes.ContainsByPredicate([k](const FVCMouette& D) { return D.Vol == k && D.Perchoir == INDEX_NONE; })) continue;
			Ajoute(INDEX_NONE, k);
			++Volent;
		}
		for (int32 k = 0; k < Perchoirs.Num() && Mouettes.Num() < MAX_MOUETTES; ++k)
		{
			const double Dc = Dist2D(Perchoirs[k].Key, Cam);
			if (Dc > PORTEE || Dc < 900.0 || Mouettes.ContainsByPredicate([k](const FVCMouette& D) { return D.Perchoir == k; })) continue;       // jamais créée sous le nez du joueur
			Ajoute(k, INDEX_NONE);
		}
	}
	for (FVCMouette& D : Mouettes)
	{
		if (!D.B.Valide()) continue;
		if (D.Etat == 0)
		{
			const double Dp = bPion ? Dist2D(D.P, Pion) : 1e9;
			if (Vols.Num() && (Dp < 330.0 || (Dp < 650.0 && VPion.Size2D() > 260.0)))
			{
				int32 Mieux = 0;
				for (int32 k = 1; k < Vols.Num(); ++k) if (Dist2D(Vols[k].Centre, D.P) < Dist2D(Vols[Mieux].Centre, D.P)) Mieux = k;
				D.Vol = Mieux;
				D.Etat = 1;
				D.Fin = T + Hasard.FRandRange(18.0, 45.0);
				const FVector2D L = FVector2D(D.P - Pion).GetSafeNormal();
				D.V = FVector(L.X * 260.0, L.Y * 260.0, 190.0);
				D.Bat = T + 4.0;
				Joue(D.B, TEXT("battement"), .15f, 1.7f);
				continue;
			}
			if (T >= D.Fin)
			{
				const bool bCrie = D.B.Clip != TEXT("posee_crie") && Hasard.FRand() < .35;
				Joue(D.B, bCrie ? TEXT("posee_crie") : TEXT("posee"), .3f, 1.f, true, 0.f);
				D.Fin = T + (bCrie ? 4.9 : Hasard.FRandRange(9.0, 30.0));
			}
			Regard(D.B, D.P, D.Yaw, 30.0, Dp < 900.0 && D.B.Clip == TEXT("posee") ? .7 : 0.0);
			Place(D.B, D.P, D.Yaw);
			continue;
		}
		// en vol : poursuit un point qui tourne sur son cercle, ou son perchoir ; virages inclinés, bat des ailes pour monter et par séries
		const FVol& Q = Vols[D.Vol];
		FVector But;
		double Vit = Q.Vitesse;
		if (D.Etat == 1)
		{
			const FVector R = D.P - Q.Centre;
			const double An = FMath::Atan2(R.Y, R.X) + Q.Sens * .55;
			But = Q.Centre + FVector(FMath::Cos(An), FMath::Sin(An), 0.0) * Q.Rayon + FVector(0, 0, Q.Hauteur + 130.0 * FMath::Sin(.21 * T + 6.0 * Q.Phase));
			if (D.Perchoir != INDEX_NONE && T > D.Fin && (!bPion || Dist2D(Perchoirs[D.Perchoir].Key, Pion) > 1300.0)) D.Etat = 2;
		}
		else
		{
			But = Perchoirs[D.Perchoir].Key;
			const double R = FVector::Dist(But, D.P);
			Vit = FMath::Clamp(R * .9, 140.0, Q.Vitesse);
			if (bPion && Dist2D(But, Pion) < 700.0) { D.Etat = 1; D.Fin = T + 15.0; }
			else if (R < 22.0)
			{
				D.Etat = 0;
				D.P = But;
				D.Roulis = 0.0;
				D.Fin = T + Hasard.FRandRange(6.0, 20.0);
				Joue(D.B, TEXT("posee"), .3f);
				Place(D.B, D.P, D.Yaw);
				continue;
			}
			But.Z += FMath::Clamp((R - 250.0) * .25, 0.0, 900.0);
		}
		FVector Dir = (But - D.P).GetSafeNormal();
		Dir.Z = FMath::Clamp(Dir.Z, -.35, .38);
		const FVector Voulue = Dir.GetSafeNormal() * Vit;
		D.V = FMath::VInterpTo(D.V, Voulue, Dt, D.Etat == 2 && Vit < 400.0 ? 3.2f : 1.1f);
		D.P += D.V * Dt;
		const double Y0 = D.Yaw;
		D.Yaw = Tourne(D.Yaw, D.V.Rotation().Yaw, 160.0 * Dt);
		const double Taux = Dt > 1e-4f ? FMath::FindDeltaAngleDegrees(Y0, D.Yaw) / Dt : 0.0;
		D.Roulis = FMath::FInterpTo(D.Roulis, FMath::Clamp(Taux * .9, -48.0, 48.0), Dt, 2.f);
		if (T > D.Bat + 7.0) D.Bat = T + Hasard.FRandRange(1.2, 3.5);      // séries de battements entre deux planés
		const bool bBat = D.V.Z > 70.0 || T < D.Bat || (D.Etat == 2 && Vit < 480.0);
		Joue(D.B, bBat ? TEXT("battement") : TEXT("plane"), .45f, bBat && (Vit < 480.0 || D.V.Z > 120.0) ? 1.5f : 1.f);
		Regard(D.B, D.P, D.Yaw, 0.0, 0.0);
		Place(D.B, D.P, D.Yaw, D.Roulis);
	}
}

// ------------------------------------------------------------------ boucle
void UVCAnimauxSousSysteme::Eteint()
{
	for (FVCChien& D : Chiens) { Detruit(D.B); if (D.Laisse.IsValid()) D.Laisse->DestroyComponent(); }
	Chiens.Reset();
	for (FVCChat& D : Chats) { Detruit(D.B); D.Etat = 0; D.Refuge = INDEX_NONE; D.P = D.Pos; D.Yaw = D.Lacet; D.File.Reset(); D.Fin = 0.0; }
	for (FVCPigeon& D : Pigeons) Rend(D);
	Pigeons.Reset();
	for (FVCMouette& D : Mouettes) Detruit(D.B);
	Mouettes.Reset();
	CoutMs = 0.0;
}

void UVCAnimauxSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	if (bEchec) return;
	const UWorld* W = GetWorld();
	if (!W || !W->HasBegunPlay()) return;
	T = W->GetTimeSeconds();
	if (!CVarAnimaux.GetValueOnGameThread())
	{
		if (Chiens.Num() || Pigeons.Num() || Mouettes.Num() || Chats.ContainsByPredicate([](const FVCChat& D) { return D.B.C.IsValid(); })) Eteint();
		return;
	}
	if (!Acteur)
	{
		if (T < ProchaineRecherche) return;
		ProchaineRecherche = T + 2.0;
		for (TActorIterator<AVCAnimauxActeur> It(GetWorld()); It; ++It) { Acteur = *It; break; }
		if (!Acteur) return;                                      // étape animaux non jouée, ou ville sans assets/ : rien
	}
	if (!bLu)
	{
		bLu = true;
		Hasard.Initialize(1718);
		if (!Charge()) { bEchec = true; return; }
	}
	const APlayerCameraManager* CM = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!CM) return;
	const double Debut = FPlatformTime::Seconds();
	Cam = CM->GetCameraLocation();
	const APawn* P = UGameplayStatics::GetPlayerPawn(this, 0);
	bPion = P != nullptr;
	if (P) { Pion = P->GetActorLocation(); VPion = P->GetVelocity(); }
	Dt = FMath::Min(Dt, .1f);
	if (T >= ProchainChiens) { ProchainChiens = T + 2.0; RecenseChiens(); }
	for (FVCChien& D : Chiens) TickChien(D, Dt);
	for (FVCChat& D : Chats) TickChat(D, Dt);
	if (T >= ProchainPigeons) { ProchainPigeons = T + .3; RecensePigeons(); }
	for (FVCPigeon& D : Pigeons) TickPigeon(D, Dt);
	TickMouettes(Dt);
	CoutMs = FMath::Lerp(CoutMs, 1000.0 * (FPlatformTime::Seconds() - Debut), .05);
	if (CVarAnimauxJournal.GetValueOnGameThread() && T >= ProchainJournal)
	{
		ProchainJournal = T + 5.0;
		UE_LOG(LogVCAnimaux, Log, TEXT("%s"), *Etat(this));
	}
}

FString UVCAnimauxSousSysteme::Etat(const UObject* Contexte)
{
	const UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
	const UVCAnimauxSousSysteme* S = W ? W->GetSubsystem<UVCAnimauxSousSysteme>() : nullptr;
	const TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	if (S)
	{
		O->SetBoolField(TEXT("acteur"), S->Acteur != nullptr);
		O->SetNumberField(TEXT("ms"), S->CoutMs);
		const auto Un = [](const FVCBete& B, const FVector& P, int32 E)
		{
			const TSharedRef<FJsonObject> Q = MakeShared<FJsonObject>();
			Q->SetStringField(TEXT("espece"), B.Espece.ToString());
			Q->SetStringField(TEXT("clip"), B.Clip.ToString());
			Q->SetNumberField(TEXT("etat"), E);
			Q->SetStringField(TEXT("pos"), FString::Printf(TEXT("%.0f %.0f %.0f"), P.X, P.Y, P.Z));
			return MakeShared<FJsonValueObject>(Q);
		};
		TArray<TSharedPtr<FJsonValue>> L;
		for (const FVCChien& D : S->Chiens) if (D.B.bMontre) L.Add(Un(D.B, D.P, D.Etat));
		O->SetNumberField(TEXT("chiens"), L.Num());
		int32 N = L.Num();
		for (const FVCChat& D : S->Chats) if (D.B.C.IsValid() && D.B.bMontre) L.Add(Un(D.B, D.P, D.Etat));
		O->SetNumberField(TEXT("chats"), L.Num() - N);
		N = L.Num();
		for (const FVCMouette& D : S->Mouettes) L.Add(Un(D.B, D.P, D.Etat));
		O->SetNumberField(TEXT("mouettes"), L.Num() - N);
		N = 0;
		for (const FVCPigeon& D : S->Pigeons) N += D.Etat >= 2;
		O->SetNumberField(TEXT("pigeons"), S->Pigeons.Num());
		O->SetNumberField(TEXT("pigeons_en_vol"), N);
		O->SetArrayField(TEXT("detail"), L);
	}
	FString R;
	FJsonSerializer::Serialize(O, TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&R));
	return R;
}
