// Conduite native des passants, voitures, pigeons et lampes de nuit (chantier P2, docs/UNREAL.md, « Performances »).
//
// Les Blueprints BP_Passant, BP_Voiture, BP_Pigeon (foule.py, oiseaux.py) et BP_LampeNuit (graphisme.py) gardent leurs variables et leur graphe de Tick, mais ce
// Tick coûtait 60 à 75 ms par image (plus de 2 200 acteurs, même hors champ). Ici leur fonction de Tick est retirée du gestionnaire (l'état « activé » de l'acteur,
// que lisent et changent le dialogue et le regard, reste valable) et les mêmes calculs sont faits en C++ :
//  - cadence selon la distance et le champ de la caméra ; le temps écoulé est cumulé, donc positions, arrêts et vitesses sont les mêmes à la fin ;
//  - capsules, caisses et boîtes n'ont de collision que près de Camille ; « voiture devant » : test de rectangles au lieu des recouvrements physiques ;
//  - maillages animés : pas de Tick plus espacé au loin.
// Pigeons : TickPigeons est l'ancienne conduite (vc.oiseaux 0) ; la nouvelle, avec les groupes en vol, est dans VCOiseaux.cpp.
// vc.natif 0 rend la main aux Blueprints (comparaison). Si un graphe de Tick change dans foule.py ou oiseaux.py, changer aussi ce fichier.
#include "VCFouleSousSysteme.h"
#include "VCOiseaux.h"

#include "Animation/AnimationAsset.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/SpotLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "UObject/UnrealType.h"

static TAutoConsoleVariable<int32> CVarNatif(TEXT("vc.natif"), 1, TEXT("P2 : 1 passants, voitures, pigeons et lampes conduits en C++ ; 0 par le Tick de leurs Blueprints (comparaison)."));
static TAutoConsoleVariable<int32> CVarCadence(TEXT("vc.natif.cadence"), 1, TEXT("P2 : 1 cadence réduite au loin et hors champ ; 0 tout à chaque image."));

static TAutoConsoleVariable<int32> CVarOiseauxJournal(TEXT("vc.oiseaux.journal"), 0, TEXT("Oiseaux : 1 = bilan dans le journal toutes les 5 s."));
static FAutoConsoleCommandWithWorld CmdOiseauxBilan(TEXT("vc.oiseaux.bilan"), TEXT("Oiseaux : écrit le bilan dans Saved/oiseaux_bilan.json et dans le journal."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W)
	{
		const FString B = UVCFouleSousSysteme::EtatOiseaux(W);
		FFileHelper::SaveStringToFile(B, *FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("oiseaux_bilan.json")));
		UE_LOG(LogTemp, Display, TEXT("oiseaux : %s"), *B);
	}));

namespace
{
	constexpr double RAYON_FUITE = 380.0, DUREE_VOL = 5.0, HAUT_VOL = 450.0, PAS_SAUT = 22.0, HAUT_SAUT = 6.0;      // oiseaux.py
	constexpr double PATIENCE = 15.0, PASSE = 3.0;                                                                    // foule.py (voitures)
	constexpr double FOULEE_MULE = 150.0;
	constexpr double COLLISION_PRES = 3000.0, COLLISION_LOIN = 3600.0;                                               // cm de Camille

	FVector2D P2(const FVector& V) { return FVector2D(V.X, V.Y); }

	/** Deux rectangles (centre, axe avant, demi-longueur, demi-largeur) se touchent. */
	bool Touche(const FVector2D& Ca, const FVector2D& Fa, const FVector2D& Ea, const FVector2D& Cb, const FVector2D& Fb, const FVector2D& Eb)
	{
		const FVector2D Ra(-Fa.Y, Fa.X), Rb(-Fb.Y, Fb.X), D = Cb - Ca;
		for (const FVector2D& N : { Fa, Ra, Fb, Rb })
		{
			const double A = Ea.X * FMath::Abs(FVector2D::DotProduct(Fa, N)) + Ea.Y * FMath::Abs(FVector2D::DotProduct(Ra, N));
			const double B = Eb.X * FMath::Abs(FVector2D::DotProduct(Fb, N)) + Eb.Y * FMath::Abs(FVector2D::DotProduct(Rb, N));
			if (FMath::Abs(FVector2D::DotProduct(D, N)) > A + B) return false;
		}
		return true;
	}

	void Retire(AActor* A)
	{
		if (A->PrimaryActorTick.IsTickFunctionRegistered()) A->PrimaryActorTick.UnRegisterTickFunction();
	}

	void Rend(AActor* A)
	{
		if (!A->PrimaryActorTick.IsTickFunctionRegistered() && A->PrimaryActorTick.bCanEverTick && A->GetLevel())
		{
			A->PrimaryActorTick.Target = A;
			A->PrimaryActorTick.RegisterTickFunction(A->GetLevel());
		}
	}

	void Intervalle(USkeletalMeshComponent* M, float S)
	{
		if (M && !FMath::IsNearlyEqual(M->GetComponentTickInterval(), S)) M->SetComponentTickIntervalAndCooldown(S);
	}

	double Lit(const FDoubleProperty* P, const AActor* A, double Defaut) { return P ? P->GetPropertyValue_InContainer(A) : Defaut; }
}

bool UVCFouleSousSysteme::Natif() { return CVarNatif.GetValueOnGameThread() != 0; }

void UVCFouleSousSysteme::MajVue()
{
	UWorld* W = GetWorld();
	APlayerController* PC = W->GetFirstPlayerController();
	if (PC && PC->PlayerCameraManager)
	{
		Oeil = PC->PlayerCameraManager->GetCameraLocation();
		Regarde = PC->PlayerCameraManager->GetCameraRotation().Vector();
		CosChamp = FMath::Cos(FMath::DegreesToRadians(FMath::Min(85.0, 0.5 * PC->PlayerCameraManager->GetFOVAngle() + 14.0)));
	}
	APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0);
	bPion = Pw != nullptr;
	if (Pw) Pion = Pw->GetActorLocation();
}

bool UVCFouleSousSysteme::DansLeChamp(const FVector2D& P, double& Dist) const
{
	const FVector2D D = P - P2(Oeil);
	Dist = D.Size();
	return Dist < 1200.0 || FVector2D::DotProduct(D, P2(Regarde)) > CosChamp * Dist;
}

int32 UVCFouleSousSysteme::PasMarcheur(const FVector2D& P) const
{
	if (CVarCadence.GetValueOnGameThread() == 0) return 1;
	double D;
	if (DansLeChamp(P, D)) return D < 5000.0 ? 1 : (D < 11000.0 ? 2 : 3);
	return D < 2500.0 ? 1 : (D < 6000.0 ? 2 : 6);
}

int32 UVCFouleSousSysteme::PasVoiture(const FVector2D& P) const
{
	if (CVarCadence.GetValueOnGameThread() == 0) return 1;
	double D;
	if (DansLeChamp(P, D)) return D < 16000.0 ? 1 : 2;
	return D < 4000.0 ? 1 : 4;
}

float UVCFouleSousSysteme::PasAnimation(const FVector2D& P) const
{
	if (CVarCadence.GetValueOnGameThread() == 0) return 0.f;
	double D;
	if (DansLeChamp(P, D)) return D < 3000.0 ? 0.f : (D < 6000.0 ? 1.f / 32.f : (D < 12000.0 ? 1.f / 21.f : 1.f / 12.f));
	return D < 1500.0 ? 0.f : (D < 4000.0 ? 1.f / 21.f : 0.25f);
}

/** Collision seulement près de Camille : un corps physique déplacé à chaque image coûte plus que le calcul du passant. */
void UVCFouleSousSysteme::RegleCollision(UPrimitiveComponent* C, bool& bPres, const FVector2D& P, uint8 Origine) const
{
	if (!C || !bPion) return;
	const double D2 = FVector2D::DistSquared(P, P2(Pion));
	const bool b = bPres ? D2 < FMath::Square(COLLISION_LOIN) : D2 < FMath::Square(COLLISION_PRES);
	if (b == bPres) return;
	bPres = b;
	C->SetCollisionEnabled(b ? (ECollisionEnabled::Type)Origine : ECollisionEnabled::NoCollision);
}

/** Après un recensement : prend (ou rend) la main sur le Tick des acteurs. */
void UVCFouleSousSysteme::PrendLaMain(bool bNatif)
{
	for (FGroupe& G : Groupes)
	{
		for (FMembre& M : G.Membres)
		{
			AActor* A = M.Acteur.Get();
			if (!A) continue;
			if (!M.bPris)
			{
				M.bPris = true;
				for (UActorComponent* C : A->GetComponents())
				{
					if (C && C->GetFName() == TEXT("Capsule")) M.Capsule = Cast<UPrimitiveComponent>(C);
				}
				if (UPrimitiveComponent* C = M.Capsule.Get())
				{
					C->SetGenerateOverlapEvents(false);
					M.Collision = (uint8)C->GetCollisionEnabled();
				}
			}
			if (bNatif) Retire(A);
			else
			{
				Rend(A);
				Intervalle(M.Mesh, 0.f);
				if (UPrimitiveComponent* C = M.Capsule.Get(); C && !M.bCollision) { M.bCollision = true; C->SetCollisionEnabled((ECollisionEnabled::Type)M.Collision); }
			}
		}
	}
	for (FVoiture& V : Voitures)
	{
		AActor* A = V.Acteur.Get();
		if (!A) continue;
		if (!V.bPris)
		{
			V.bPris = true;
			for (UActorComponent* C : A->GetComponents())
			{
				if (C && C->GetFName() == TEXT("Volume")) V.Volume = Cast<UPrimitiveComponent>(C);
			}
			if (V.Volume.IsValid()) V.Collision = (uint8)V.Volume->GetCollisionEnabled();
			if (V.Sonde) V.CollisionSonde = (uint8)V.Sonde->GetCollisionEnabled();
		}
		if (V.Volume.IsValid()) V.Volume->SetGenerateOverlapEvents(!bNatif);
		if (V.Sonde)
		{
			V.Sonde->SetGenerateOverlapEvents(!bNatif);
			V.Sonde->SetCollisionEnabled(bNatif ? ECollisionEnabled::NoCollision : (ECollisionEnabled::Type)V.CollisionSonde);
		}
		if (bNatif) Retire(A);
		else
		{
			Rend(A);
			if (V.Volume.IsValid() && !V.bCollision) { V.bCollision = true; V.Volume->SetCollisionEnabled((ECollisionEnabled::Type)V.Collision); }
		}
	}
	for (const TWeakObjectPtr<USkeletalMeshComponent>& M : MeshFigurants) if (!bNatif) Intervalle(M.Get(), 0.f);
	RecensePigeons(bNatif);
}

// ------------------------------------------------------------------ marcheurs (graphe_marcheur de foule.py)

void UVCFouleSousSysteme::AvanceGroupe(FGroupe& G, double Dt)
{
	AActor* A0 = G.Membres[0].Acteur.Get();
	USplineComponent* Ch = G.Chemin;
	const double L = Ch->GetSplineLength();
	if (L <= 1.0) return;
	double D = PDist->GetPropertyValue_InContainer(A0);
	// (1) Camille devant le groupe (rayon nul quand l'évitement s'en charge)
	const double Rayon = Lit(PRayonSonde, A0, 0.0);
	bool bBloque = false;
	if (Rayon > 0.0 && bPion)
	{
		const FVector S = Ch->GetLocationAtDistanceAlongSpline((float)FMath::Fmod(D + Lit(PTete, A0, 90.0), L), ESplineCoordinateSpace::World);
		bBloque = FVector::Dist2D(S, Pion) < Rayon;
	}
	// (2) zones d'arrêt (échelle X de la spline)
	const bool bZone = Ch->GetScaleAtDistanceAlongSpline((float)D).X > 0.5;
	const double Att = bZone ? Lit(PAttente, A0, 0.0) + Dt : 0.0;
	const bool bLibre = !bBloque && (!bZone || Att > Lit(PTempsArret, A0, 4.0));
	G.AllureK = bLibre ? Allure(G) : 1.0;
	if (bLibre) D = FMath::Fmod(D + Lit(PVitesse, A0, 0.0) * G.AllureK * Dt, L);
	const float Anime = PasAnimation(G.Axe);
	for (FMembre& M : G.Membres)
	{
		AActor* A = M.Acteur.Get();
		if (!A) continue;
		PDist->SetPropertyValue_InContainer(A, D);
		if (PAttente) PAttente->SetPropertyValue_InContainer(A, Att);
		if (M.Mesh && PEnMarche && PEnMarche->GetPropertyValue_InContainer(A) != bLibre)
		{
			const FObjectProperty* P = bLibre ? PAnim : PAnimArret;
			if (UAnimationAsset* An = P ? Cast<UAnimationAsset>(P->GetObjectPropertyValue_InContainer(A)) : nullptr)
			{
				M.Mesh->PlayAnimation(An, true);
				if (bLibre) M.Mesh->SetPosition((float)Lit(PAnimPos, A, 0.0));
			}
			PEnMarche->SetPropertyValue_InContainer(A, bLibre);
		}
		if (M.Mesh) M.Mesh->SetPlayRate(bLibre ? (float)(Lit(PCadence, A, 1.0) * G.AllureK) : 1.f);
		Intervalle(M.Mesh, Anime);
		RegleCollision(M.Capsule.Get(), M.bCollision, M.Pos, M.Collision);
	}
}

/** Pose un membre à sa place, en une seule fois ; le corps se tourne en douceur vers l'axe du chemin (sauf arrêt tourné, M7). Rend la position. */
FVector2D UVCFouleSousSysteme::PoseMembre(const FGroupe& G, FMembre& M, double D, double L, double Ecart, double Dt) const
{
	const float S = (float)FMath::Fmod(D + M.Avance, L);
	const FVector P = G.Chemin->GetLocationAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
	const FVector Dir = G.Chemin->GetDirectionAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
	const FVector2D F2 = P2(Dir).GetSafeNormal();
	FVector Pw = P + FVector(-F2.Y, F2.X, 0.0) * (M.Cote + Ecart);
	// les trajets donnent la hauteur du trottoir partout : près de Camille, le corps descend sur la chaussée là où il la traverse
	if (bPion && FVector::DistSquared2D(Pw, Pion) < FMath::Square(3000.0))
	{
		double Z = Pw.Z;
		FHitResult H;
		FCollisionQueryParams Q(TEXT("VCSol"), false, M.Acteur.Get());
		if (GetWorld()->LineTraceSingleByObjectType(H, Pw + FVector(0, 0, 40), Pw - FVector(0, 0, 40), FCollisionObjectQueryParams(ECC_WorldStatic), Q) && H.ImpactNormal.Z > 0.7
			&& FMath::Abs(H.ImpactPoint.Z - Pw.Z) < 19.0) Z = H.ImpactPoint.Z;
		Pw.Z = FMath::FInterpConstantTo(M.Corps->GetComponentLocation().Z, Z, Dt, 120.0);
	}
	const FRotator Ici = M.Corps->GetComponentRotation();
	const FRotator R = M.bTourne ? Ici : FMath::RInterpTo(Ici, FRotator(0.0, FMath::RadiansToDegrees(FMath::Atan2(F2.Y, F2.X)), 0.0), (float)Dt, 8.f);
	if (!M.Corps->GetComponentLocation().Equals(Pw, 0.02) || !Ici.Equals(R, 0.02)) M.Corps->SetWorldLocationAndRotation(Pw, R, false, nullptr, ETeleportType::TeleportPhysics);
	return P2(Pw);
}

// ------------------------------------------------------------------ voitures et calèches (graphe_suiveur et marche_mule de foule.py)

void UVCFouleSousSysteme::AvanceVoiture(int32 Vi, double Dt)
{
	FVoiture& V = Voitures[Vi];
	AActor* A = V.Acteur.Get();
	const double L = V.Chemin->GetSplineLength();
	if (L <= 1.0) return;
	const FVector2D P = P2(V.Corps->GetComponentLocation()), F = P2(V.Corps->GetForwardVector()).GetSafeNormal();
	double D = PDistV->GetPropertyValue_InContainer(A);
	const bool bBloque = bPion && FVector2D::Distance(P + F * 480.0, P2(Pion)) < 420.0;
	const bool bZone = V.Chemin->GetScaleAtDistanceAlongSpline((float)D).X > 0.5;
	const double Att = bZone ? Lit(PAttenteV, A, 0.0) + Dt : 0.0;
	if (PAttenteV) PAttenteV->SetPropertyValue_InContainer(A, Att);
	// une autre voiture dans la boîte devant le capot (caisse ou boîte de l'autre) : on attend, puis on passe quand même au bout de PATIENCE s
	V.bFile = false;
	const FVector2D Cs = P + F * 460.0, Es(220.0, 60.0), Ec(230.0, 105.0);
	for (int32 k = 0; k < Voitures.Num() && !V.bFile; ++k)
	{
		const FVoiture& B = Voitures[k];
		if (k == Vi || !B.Corps || !B.Acteur.IsValid()) continue;
		const FVector2D Pb = B.PosPrec;
		if (!B.bPos || FVector2D::DistSquared(Pb, Cs) > 1000.0 * 1000.0) continue;
		const FVector2D Fb = P2(B.Corps->GetForwardVector()).GetSafeNormal();
		V.bFile = Touche(Cs, F, Es, Pb, Fb, Ec) || Touche(Cs, F, Es, Pb + Fb * 460.0, Fb, Es);
	}
	const double Bouchon = V.bFile ? FMath::Fmod(Lit(PBouchonV, A, 0.0) + Dt, PATIENCE + PASSE) : 0.0;
	if (PBouchonV) PBouchonV->SetPropertyValue_InContainer(A, Bouchon);
	const bool bLibre = !bBloque && (!bZone || Att > Lit(PTempsArretV, A, 0.0)) && !(V.bFile && Bouchon < PATIENCE);
	if (bLibre) D = FMath::Fmod(D + Lit(PVitesseV, A, 0.0) * Dt, L);
	PDistV->SetPropertyValue_InContainer(A, D);
	if (PMarcheV) PMarcheV->SetPropertyValue_InContainer(A, FMath::FInterpTo(PMarcheV->GetPropertyValue_InContainer(A), bLibre ? 1.0 : 0.0, Dt, 3.0));
	RegleCollision(V.Volume.Get(), V.bCollision, P, V.Collision);
}

void UVCFouleSousSysteme::PoseVoiture(FVoiture& V, double D, double Dt)
{
	const double L = V.Chemin->GetSplineLength();
	const FVector P = V.Chemin->GetLocationAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World);
	const FVector Dir = V.Chemin->GetDirectionAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World);
	const FRotator Ici = V.Corps->GetComponentRotation();
	const FRotator R = FMath::RInterpTo(Ici, FRotator(0.0, FMath::RadiansToDegrees(FMath::Atan2(Dir.Y, Dir.X)), 0.0), (float)Dt, 8.f);
	const FVector2D Avant = P2(V.Corps->GetComponentLocation());
	if (!V.Corps->GetComponentLocation().Equals(P, 0.02) || !Ici.Equals(R, 0.02)) V.Corps->SetWorldLocationAndRotation(P, R, false, nullptr, ETeleportType::TeleportPhysics);
	const FVector2D Vv = (V.bPos && Dt > 0.0) ? (P2(P) - Avant) / Dt : FVector2D::ZeroVector;
	V.Vit = Vv.SizeSquared() > 3000.0 * 3000.0 ? FVector2D::ZeroVector : Vv;           // (bouclage de la spline : saut)
	V.PosPrec = P2(P);
	V.bPos = true;
	if (V.Mule)
	{
		const double N = FMath::Max(1.0, (double)FMath::RoundToInt(L / FOULEE_MULE));
		V.Mule->SetCustomPrimitiveDataFloat(0, (float)(D * N / L));
		const double Mar = V.bReprend ? 1.0 : Lit(PMarcheV, V.Acteur.Get(), 1.0);
		V.Mule->SetCustomPrimitiveDataFloat(1, (float)(Mar * (1.0 - V.Retenue)));
	}
}

// ------------------------------------------------------------------ pigeons (graphe_pigeon de oiseaux.py) et lampes de nuit (bp_lampe de graphisme.py)

void UVCFouleSousSysteme::RecensePigeons(bool bNatif)
{
	UWorld* W = GetWorld();
	if (!ClassePigeon)
	{
		ClassePigeon = LoadClass<AActor>(nullptr, TEXT("/Game/Oiseaux/BP_Pigeon.BP_Pigeon_C"));
		ClasseLampe = LoadClass<AActor>(nullptr, TEXT("/Game/Ville/BP_LampeNuit.BP_LampeNuit_C"));
		Parametres = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	}
	Pigeons.RemoveAllSwap([](const FPigeon& P) { return !P.Acteur.IsValid(); });
	Lampes.RemoveAllSwap([](const FLampe& P) { return !P.Lumiere.IsValid(); });
	if (!Oiseaux.IsValid()) Oiseaux = MakeShared<FVCOiseaux>();
	const bool bGuide = bNatif && ClassePigeon && Oiseaux->Actif();
	if (bOiseauxPrec && !bGuide) Oiseaux->Rend(W);
	bOiseauxPrec = bGuide;
	if (bGuide) { Pigeons.Reset(); Oiseaux->Recense(W); }
	if (ClassePigeon)
	{
		TSet<const AActor*> Connus;
		for (const FPigeon& P : Pigeons) Connus.Add(P.Acteur.Get());
		const auto Reel = [this](const TCHAR* Nom, const AActor* A) { return Lit(FindFProperty<FDoubleProperty>(ClassePigeon, Nom), A, 0.0); };
		const auto Vect = [this](const TCHAR* Nom, const AActor* A)
		{
			const FStructProperty* S = FindFProperty<FStructProperty>(ClassePigeon, Nom);
			return S ? *S->ContainerPtrToValuePtr<FVector>(A) : A->GetActorLocation();
		};
		PEtatPigeon = FindFProperty<FDoubleProperty>(ClassePigeon, TEXT("Etat"));
		for (TActorIterator<AActor> It(W, ClassePigeon); It; ++It)
		{
			AActor* A = *It;
			if (!IsValid(A)) continue;
			if (!bNatif) { Rend(A); continue; }
			Retire(A);
			if (Connus.Contains(A) || (bGuide && Oiseaux->Connait(A))) continue;
			FPigeon P;
			P.Acteur = A;
			P.Etat = Reel(TEXT("Etat"), A); P.T0 = Reel(TEXT("T0"), A); P.Cap = Reel(TEXT("Cap"), A); P.Phase = Reel(TEXT("Phase"), A); P.Periode = FMath::Max(0.1, Reel(TEXT("Periode"), A));
			P.Home = Vect(TEXT("Home"), A); P.Autre = Vect(TEXT("Autre"), A); P.Dep = Vect(TEXT("Dep"), A);
			for (UActorComponent* C : A->GetComponents())
			{
				if (C && C->GetFName() == TEXT("Sol")) P.Sol = Cast<USceneComponent>(C);
				if (C && C->GetFName() == TEXT("Vol")) P.Vol = Cast<USceneComponent>(C);
			}
			if (bGuide) Oiseaux->Adopte(A, P.Sol, P.Vol, P.Home);
			else Pigeons.Add(P);
		}
		if (!bNatif) Pigeons.Reset();
	}
	if (ClasseLampe && Parametres)
	{
		TSet<const ULightComponent*> Connues;
		for (const FLampe& P : Lampes) Connues.Add(P.Lumiere.Get());
		for (TActorIterator<AActor> It(W, ClasseLampe); It; ++It)
		{
			if (!IsValid(*It)) continue;
			if (!bNatif) { Rend(*It); continue; }
			Retire(*It);
			UPointLightComponent* Lu = It->FindComponentByClass<UPointLightComponent>();
			if (Lu && !Connues.Contains(Lu)) Lampes.Add({ Lu, -1 });
		}
		// projecteurs des monuments (ciel.py, cree_projecteurs) : des SpotLight ordinaires portant la même étiquette
		if (bNatif)
		{
			for (TActorIterator<ASpotLight> It(W); It; ++It)
			{
				if (!IsValid(*It) || !It->ActorHasTag(TEXT("LampeNuit"))) continue;
				ULightComponent* Lu = It->GetLightComponent();
				if (Lu && !Connues.Contains(Lu)) Lampes.Add({ Lu, -1 });
			}
		}
		if (!bNatif) Lampes.Reset();
	}
}

FString UVCFouleSousSysteme::EtatOiseaux(const UObject* Contexte)
{
	const UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	const UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return S && S->Oiseaux.IsValid() ? S->Oiseaux->Bilan() : FString(TEXT("{}"));
}

void UVCFouleSousSysteme::TickOiseaux(double Dt, const TArray<FEntite>* Ent)
{
	if (!Oiseaux.IsValid() || !ClassePigeon) return;
	if (Oiseaux->Actif() != bOiseauxPrec) RecensePigeons(true);       // vc.oiseaux vient de changer
	if (!bOiseauxPrec) return;
	TArray<FVCOiseauxAgent> Gens;
	if (Ent)
	{
		const FVector2D O = P2(Oeil);
		for (const FEntite& E : *Ent)
		{
			if (FMath::Abs(E.Pos.X - O.X) > 5600.0 || FMath::Abs(E.Pos.Y - O.Y) > 5600.0) continue;
			Gens.Add({ E.Pos, E.Vit, E.Rayon, E.Genre == 1 ? 250.0 : 185.0, E.Genre == 2, E.Genre == 1 });
		}
	}
	if (bPion && !Gens.ContainsByPredicate([](const FVCOiseauxAgent& G) { return G.bCamille; })) Gens.Add({ P2(Pion), FVector2D::ZeroVector, 35.0, 185.0, true, false });
	Oiseaux->Tick(GetWorld(), Dt, Oeil, Regarde, CosChamp, Gens, PEtatPigeon);
	if (CVarOiseauxJournal.GetValueOnGameThread() && GetWorld()->GetTimeSeconds() >= ProchainJournalOiseaux)
	{
		ProchainJournalOiseaux = GetWorld()->GetTimeSeconds() + 5.0;
		UE_LOG(LogTemp, Display, TEXT("oiseaux : %s"), *Oiseaux->Bilan());
	}
}

void UVCFouleSousSysteme::TickPigeons()
{
	if (bOiseauxPrec) return;
	const double T = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < Pigeons.Num(); ++i)
	{
		FPigeon& P = Pigeons[i];
		double D;
		const bool bVu = DansLeChamp(P2(P.Home), D) && D < 10000.0;
		const bool bProche = bPion && FVector2D::DistSquared(P2(P.Home), P2(Pion)) < 800.0 * 800.0;
		if (P.Etat < 0.5 && !bVu && !bProche && (Image + (uint64)i) % 16 != 0) continue;
		AActor* A = P.Acteur.Get();
		if (!A) continue;
		const bool bFuite = bPion && P.Etat < 0.5 && FVector2D::Distance(P2(Pion), P2(P.Home)) < RAYON_FUITE;
		const bool bAtterri = P.Etat > 0.5 && T - P.T0 >= DUREE_VOL;
		if (bFuite) { P.T0 = T; P.Dep = P.Home; P.Etat = 1.0; }
		else if (bAtterri) { P.Etat = 0.0; P.Home = P.Autre; P.Autre = P.Dep; }
		if ((bFuite || bAtterri) && PEtatPigeon) PEtatPigeon->SetPropertyValue_InContainer(A, P.Etat);     // (lu par le regard de Camille)
		const bool bVole = P.Etat > 0.5;
		FVector Loc;
		double Yaw;
		if (bVole)
		{
			const double U = FMath::Clamp((T - P.T0) / DUREE_VOL, 0.0, 1.0);
			Loc = FMath::Lerp(P.Dep, P.Autre, U) + FVector(0.0, 0.0, FMath::Sin(U * PI) * HAUT_VOL);
			Yaw = (P.Autre - P.Dep).Rotation().Yaw;
		}
		else
		{
			const double X = (T + P.Phase) / P.Periode;
			const bool bImpair = FMath::Fmod(X, 2.0) >= 1.0;
			const double U = FMath::Clamp(FMath::Fmod(X, 1.0) / 0.18, 0.0, 1.0), S = bImpair ? 1.0 - U : U;
			const double Ca = FMath::DegreesToRadians(P.Cap);
			Loc = P.Home + FVector(FMath::Cos(Ca), FMath::Sin(Ca), 0.0) * (S * PAS_SAUT) + FVector(0.0, 0.0, FMath::Sin(U * PI) * HAUT_SAUT);
			Yaw = P.Cap + (bImpair ? 180.0 : 0.0);
		}
		if (P.Montre != (bVole ? 1 : 0))
		{
			P.Montre = bVole ? 1 : 0;
			if (P.Sol) P.Sol->SetVisibility(!bVole);
			if (P.Vol) P.Vol->SetVisibility(bVole);
		}
		if (Loc.Equals(P.Loc, 0.02) && FMath::IsNearlyEqual(Yaw, P.Yaw, 0.01)) continue;
		P.Loc = Loc;
		P.Yaw = Yaw;
		A->SetActorLocationAndRotation(Loc, FRotator(0.0, Yaw, 0.0), false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void UVCFouleSousSysteme::TickLampes()
{
	if (!Lampes.Num() || !Parametres) return;
	if (Image % 8 == 0 || !bNuitLue)
	{
		float V = 0.f;
		if (UMaterialParameterCollectionInstance* I = GetWorld()->GetParameterCollectionInstance(Parametres)) I->GetScalarParameterValue(FName(TEXT("Nuit")), V);
		
		bNuit = V > 0.5f;
		bNuitLue = true;
	}
	// 80 changements par image au plus : la tombée de la nuit ne fige pas l'image
	int32 Reste = 80;
	for (FLampe& P : Lampes)
	{
		if (P.Allumee == (bNuit ? 1 : 0)) continue;
		if (ULightComponent* Lu = P.Lumiere.Get()) Lu->SetVisibility(bNuit);
		P.Allumee = bNuit ? 1 : 0;
		if (--Reste <= 0) break;
	}
}

void UVCFouleSousSysteme::TickFigurants()
{
	const int32 N = 6;
	for (int32 i = (int32)(Image % N); i < MeshFigurants.Num(); i += N)
	{
		USkeletalMeshComponent* M = MeshFigurants[i].Get();
		if (!M) continue;
		Intervalle(M, PasAnimation(P2(M->GetComponentLocation())));
		// figurant debout posé à hauteur de trottoir sur la chaussée (rue fermée) : on le descend, une fois le sol chargé près de Camille
		AActor* A = M->GetOwner();
		const UCapsuleComponent* C = A ? A->FindComponentByClass<UCapsuleComponent>() : nullptr;
		if (!bPion || !A || (C && C->GetCollisionEnabled() == ECollisionEnabled::NoCollision)) continue;          // assis : sur leur siège
		const FVector P = A->GetActorLocation();
		if (FVector::DistSquared2D(P, Pion) > FMath::Square(3000.0)) continue;
		FHitResult H;
		FCollisionQueryParams Q(TEXT("VCSol"), false, A);
		if (GetWorld()->LineTraceSingleByObjectType(H, P + FVector(0, 0, 40), P - FVector(0, 0, 40), FCollisionObjectQueryParams(ECC_WorldStatic), Q) && H.ImpactNormal.Z > 0.7
			&& P.Z - H.ImpactPoint.Z > 9.0 && P.Z - H.ImpactPoint.Z < 19.0) A->SetActorLocation(FVector(P.X, P.Y, H.ImpactPoint.Z), false, nullptr, ETeleportType::TeleportPhysics);
	}
}
