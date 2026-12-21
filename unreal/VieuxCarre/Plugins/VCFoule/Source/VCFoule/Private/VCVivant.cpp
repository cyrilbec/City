// Quartier vivant (chantier M7) : voir VCFouleSousSysteme.h et docs/UNREAL.md, « Quartier vivant (chantier M7) ».
//
// Tout se passe ici après l'évitement M4 et le regard M3, sans toucher aux Blueprints :
//  - arrêts des marcheurs (zones d'arrêt de la spline, BP_Passant à l'arrêt : EnMarche faux) près de Camille : devant une vitrine ou un étal
//    (Data/regard_cibles.json), chacun tourne le corps vers elle et la parcourt des yeux ; un groupe arrêté ailleurs se met face à face, un
//    seul parle (clip de parole), les autres écoutent (clip d'écoute) et le regardent ; à la reprise, le corps revient dans l'axe du chemin ;
//  - figurants debout en discussion (vc_activite=discussion), en groupes de 2 à 4 à moins de 1,8 m les uns des autres : tour de parole,
//    clips de parole et d'écoute du jeu Rocketbox changés à la fin de chaque boucle (début et fin de ces clips en pose neutre : pas de saut),
//    têtes tournées vers celui qui parle, et celui qui parle vers l'un ou l'autre ;
//  - mesures : marcheurs qui s'écartent devant Camille ou s'arrêtent pour elle, distance minimale, temps.
#include "VCFouleSousSysteme.h"
#include "VCRegard.h"
#include "VCMetiers.h"

#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCVivant, Log, All);

extern TAutoConsoleVariable<int32> CVarVivant;
static TAutoConsoleVariable<float> CVarVivantRayon(TEXT("vc.vivant.rayon"), 30.f, TEXT("M7 : rayon (m) autour de Camille où les arrêts et les conversations sont animés."));
static TAutoConsoleVariable<int32> CVarVivantConv(TEXT("vc.vivant.conversations"), 1, TEXT("M7 : conversations des figurants (tour de parole, gestes, têtes) ; 0 coupé."));
static TAutoConsoleVariable<int32> CVarVivantArrets(TEXT("vc.vivant.arrets"), 1, TEXT("M7 : arrêts des marcheurs tournés vers la vitrine ou face à face ; 0 coupé."));

namespace
{
	FVector2D V2(const FVector& V) { return FVector2D(V.X, V.Y); }
	double LacetDe(const FVector2D& D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }

	FVector PosTete(const USkeletalMeshComponent* M)
	{
		if (!M) return FVector::ZeroVector;
		const int32 O = VCOs::Os(M, TEXT("Bip01 Head"));
		return O != INDEX_NONE ? M->GetBoneLocation(M->GetBoneName(O)) : M->GetComponentLocation() + FVector(0, 0, 160);
	}

	bool EstFemme(const AActor* A)
	{
		return !A->Tags.Contains(FName(TEXT("vc_sexe=M")));
	}

	const TCHAR* PAROLE[] = { TEXT("gestic_talk_neutral_02"), TEXT("gestic_talk_neutral_03"), TEXT("gestic_talk_relaxed_02"), TEXT("gestic_talk_cool"),
		TEXT("gestic_talk_excited_01"), TEXT("gestic_talk_left_01"), TEXT("gestic_talk_right_01"), TEXT("gestic_presentation_left_01"),
		TEXT("gestic_presentation_right_01"), TEXT("gestic_shrug_01"), TEXT("gestic_thoughtful_01"), TEXT("discussion"), TEXT("discussion_detendue") };
	const TCHAR* ECOUTE[] = { TEXT("gestic_listen_accept_01"), TEXT("gestic_listen_accept_02"), TEXT("gestic_listen_accept_03"), TEXT("gestic_listen_accept_04"),
		TEXT("gestic_listen_accept_05"), TEXT("gestic_listen_neutral_01"), TEXT("gestic_listen_neutral_02"), TEXT("gestic_listen_neutral_03"),
		TEXT("gestic_listen_relaxed_01"), TEXT("gestic_listen_left_01"), TEXT("gestic_listen_right_01"), TEXT("gestic_laugh_low") };
}

void UVCFouleSousSysteme::ChargeClips()
{
	if (bClipsLus) return;
	bClipsLus = true;
	auto Charge = [](const TCHAR* S, const TCHAR* const* Noms, int32 N, TArray<TObjectPtr<UAnimSequenceBase>>& Out)
	{
		for (int32 i = 0; i < N; ++i)
		{
			const FString C = FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s.A_%s_%s"), S, S, Noms[i], S, Noms[i]);
			if (UAnimSequenceBase* A = LoadObject<UAnimSequenceBase>(nullptr, *C)) Out.Add(A);
		}
	};
	Charge(TEXT("F"), PAROLE, UE_ARRAY_COUNT(PAROLE), ParleF);
	Charge(TEXT("M"), PAROLE, UE_ARRAY_COUNT(PAROLE), ParleM);
	Charge(TEXT("F"), ECOUTE, UE_ARRAY_COUNT(ECOUTE), EcouteF);
	Charge(TEXT("M"), ECOUTE, UE_ARRAY_COUNT(ECOUTE), EcouteM);
	UE_LOG(LogVCVivant, Log, TEXT("clips de conversation : parole F %d, M %d ; écoute F %d, M %d (unreal/scripts/vivant.py anims importe ceux qui manquent)"),
		ParleF.Num(), ParleM.Num(), EcouteF.Num(), EcouteM.Num());
}

void UVCFouleSousSysteme::JoueClip(USkeletalMeshComponent* M, bool bFemme, bool bParle, uint32 Graine, bool bDebutHasard)
{
	ChargeClips();
	if (!M) return;
	TArray<TObjectPtr<UAnimSequenceBase>>& L = bParle ? (bFemme ? ParleF : ParleM) : (bFemme ? EcouteF : EcouteM);
	if (L.Num() == 0) return;
	const UAnimationAsset* Actuel = M->GetSingleNodeInstance() ? M->GetSingleNodeInstance()->GetAnimationAsset() : nullptr;
	int32 i = (int32)((Graine ^ (uint32)HasardM7.RandHelper(1 << 30)) % (uint32)L.Num());
	if (L[i] == Actuel && L.Num() > 1) i = (i + 1) % L.Num();
	DemarreFondu(M);
	M->PlayAnimation(L[i], true);
	M->SetPlayRate(1.f);
	const float Long = L[i]->GetPlayLength();
	if (bDebutHasard && Long > 10.f) M->SetPosition(HasardM7.FRandRange(0.f, Long - 8.f), false);   // les clips de parole durent ~30 s
	++NbClipsConv;
}

// ------------------------------------------------------------------ têtes

UVCFouleSousSysteme::FTete* UVCFouleSousSysteme::TeteDe(USkeletalMeshComponent* M)
{
	if (!M || !M->GetSkeletalMeshAsset()) return nullptr;
	TWeakObjectPtr<USkeletalMeshComponent> Cle(M);
	FTete* T = Tetes.Find(Cle);
	if (!T)
	{
		FTete N;
		N.Mesh = Cle;
		N.Os[0] = VCOs::Os(M, TEXT("Bip01 Neck"));
		N.Os[1] = VCOs::Os(M, TEXT("Bip01 Head"));
		N.Os[2] = VCOs::Os(M, TEXT("Bip01 LEye"));
		N.Os[3] = VCOs::Os(M, TEXT("Bip01 REye"));
		if (N.Os[1] == INDEX_NONE) return nullptr;
		N.H = M->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UVCFouleSousSysteme::SurTeteFinalise, Cle));
		T = &Tetes.Add(Cle, N);
	}
	return T;
}

void UVCFouleSousSysteme::DemarreFondu(USkeletalMeshComponent* M, float Duree)
{
	FTete* T = TeteDe(M);
	if (!T || T->Brut.Num() == 0) return;                          // pas encore de pose relevée : pas de fondu
	T->Depart = T->Brut;
	T->FonduDuree = Duree;
	T->Fondu = Duree;
}

void UVCFouleSousSysteme::VeutTete(USkeletalMeshComponent* M, const FVector& Vise, float MaxLacet)
{
	FTete* T = TeteDe(M);
	if (!T) return;
	T->Vise = Vise;
	T->bVoulu = true;
	T->MaxLacet = MaxLacet;
}

void UVCFouleSousSysteme::TickTetes(float Dt)
{
	NbTetes = 0;
	for (auto It = Tetes.CreateIterator(); It; ++It)
	{
		FTete& T = It.Value();
		USkeletalMeshComponent* M = T.Mesh.Get();
		if (!M || !M->GetOwner())
		{
			if (M && T.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(T.H);
			It.RemoveCurrent();
			continue;
		}
		const TArray<FTransform>& CS = M->GetComponentSpaceTransforms();
		const FVector TeteCS = (T.Os[1] < CS.Num()) ? CS[T.Os[1]].GetLocation() : FVector(0, 0, 160);
		const FVector2D An = VCOs::Angles(M->GetComponentTransform(), TeteCS, T.Vise);
		const bool bVoulu = T.bVoulu && FMath::Abs(An.X) < 110.f;
		VCOs::Ressort(T.Poids, T.PoidsV, bVoulu ? 1.f : 0.f, 5.f, Dt);
		VCOs::Ressort(T.Lacet, T.LacetV, FMath::Clamp(An.X, -T.MaxLacet, T.MaxLacet), 5.5f, Dt);
		VCOs::Ressort(T.Tangage, T.TangageV, FMath::Clamp(An.Y, -22.f, 15.f), 5.5f, Dt);
		T.bVoulu = false;                                            // à redemander à chaque image
		T.Fondu = FMath::Max(0.f, T.Fondu - Dt);
		if (!bVoulu && T.Poids < 0.01f && T.Fondu <= 0.f)
		{
			if (T.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(T.H);
			It.RemoveCurrent();
			continue;
		}
		++NbTetes;
	}
}

void UVCFouleSousSysteme::SurTeteFinalise(TWeakObjectPtr<USkeletalMeshComponent> Cle)
{
	FTete* T = Tetes.Find(Cle);
	USkeletalMeshComponent* M = Cle.Get();
	if (!T || !M) return;
	{
		// pose brute (avant toute retouche) pour un prochain fondu ; fondu en cours depuis la pose figée
		TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
		T->Brut = CS;
		if (T->Fondu > 0.f && T->Depart.Num() == CS.Num())
		{
			const float A = FMath::SmoothStep(0.f, 1.f, 1.f - T->Fondu / FMath::Max(T->FonduDuree, 0.01f));
			for (int32 i = 0; i < CS.Num(); ++i)
			{
				FTransform X = T->Depart[i];
				X.BlendWith(CS[i], A);
				CS[i] = X;
			}
		}
	}
	if (T->Poids < 0.005f) return;
	const float W = T->Poids, L = T->Lacet * W, P = T->Tangage * W;
	TArray<TPair<int32, FQuat>, TInlineAllocator<8>> E;
	if (T->Os[0] != INDEX_NONE) E.Add({ T->Os[0], VCOs::Delta(L * 0.3f, P * 0.4f, 0.f, 0.f) });
	const float Lt = T->Os[0] != INDEX_NONE ? L * 0.3f : 0.f, Pt = T->Os[0] != INDEX_NONE ? P * 0.4f : 0.f;
	E.Add({ T->Os[1], VCOs::Delta(L * 0.85f, P, Lt, Pt) });
	for (int32 j = 2; j <= 3; ++j)
	{
		if (T->Os[j] != INDEX_NONE) E.Add({ T->Os[j], FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(L * 0.15f)) });
	}
	VCOs::Tourne(M, E);
}

void UVCFouleSousSysteme::LacherTetes()
{
	for (auto& Kv : Tetes)
	{
		if (USkeletalMeshComponent* M = Kv.Value.Mesh.Get())
		{
			if (Kv.Value.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(Kv.Value.H);
		}
	}
	Tetes.Reset();
}

void UVCFouleSousSysteme::Deinitialize()
{
	LacherTetes();
	Metiers.Reset();
	Super::Deinitialize();
}

// ------------------------------------------------------------------ arrêts des marcheurs

void UVCFouleSousSysteme::TickArrets(float Dt, const FVector& Camille)
{
	const bool bOn = CVarVivant.GetValueOnGameThread() != 0 && CVarVivantArrets.GetValueOnGameThread() != 0;
	const double R = CVarVivantRayon.GetValueOnGameThread() * 100.0;
	for (FGroupe& G : Groupes)
	{
		if (!G.Membres.Num() || !G.Chemin || !PDist) continue;
		AActor* A0 = G.Membres[0].Acteur.Get();
		if (!A0 || !A0->IsActorTickEnabled()) continue;
		const double L = G.Chemin->GetSplineLength();
		if (L <= 1.0) continue;
		const double D = PDist->GetPropertyValue_InContainer(A0);
		const bool bMarche = PEnMarche ? PEnMarche->GetPropertyValue_InContainer(A0) : true;
		const bool bPres = FVector2D::DistSquared(G.Membres[0].Pos, V2(Camille)) < R * R;
		const bool bZone = G.Chemin->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(D, L)).X > 0.5f;
		const bool bArret = bOn && bPres && !bMarche && bZone;
		if (bArret && !G.bArretM7)
		{
			G.bArretM7 = true;
			G.TArret = 0.0;
			FVector2D Centre = FVector2D::ZeroVector;
			for (const FMembre& M : G.Membres) Centre += M.Pos;
			Centre /= G.Membres.Num();
			FVector Pv;
			FVector2D Nv;
			if (Regard.IsValid() && Regard->VitrineProche(Centre, 380.0, Pv, Nv))
			{
				G.ModeArret = 1;
				G.Vitrine = Pv;
				G.VitrineN = Nv;
				ArretsVitrine.Add(A0->GetName());
			}
			else if (G.Membres.Num() >= 2)
			{
				G.ModeArret = 2;
				G.Orateur = HasardM7.RandHelper(G.Membres.Num());
				ArretsConversation.Add(A0->GetName());
				for (int32 k = 0; k < G.Membres.Num(); ++k)
				{
					FMembre& M = G.Membres[k];
					if (AActor* A = M.Acteur.Get()) JoueClip(M.Mesh, EstFemme(A), k == G.Orateur, GetTypeHash(A->GetName()), k == G.Orateur);
				}
			}
			else
			{
				G.ModeArret = 3;
			}
			for (FMembre& M : G.Membres)
			{
				if (!M.Corps) continue;
				M.bTourne = G.ModeArret == 1 || G.ModeArret == 2;
				M.Lacet = (float)M.Corps->GetComponentRotation().Yaw;
				M.LacetV = 0.f;
			}
		}
		else if (!bArret && G.bArretM7)
		{
			G.bArretM7 = false;                     // les corps reviennent dans l'axe du chemin (plus bas), le Blueprint rejoue la marche
			for (FMembre& M : G.Membres) DemarreFondu(M.Mesh, 0.4f);
		}
		if (G.bArretM7) G.TArret += Dt;
		FVector2D Centre = FVector2D::ZeroVector;
		for (const FMembre& M : G.Membres) Centre += M.Pos;
		Centre /= FMath::Max(1, G.Membres.Num());
		for (int32 k = 0; k < G.Membres.Num(); ++k)
		{
			FMembre& M = G.Membres[k];
			if (!M.bTourne || !M.Corps) continue;
			double Cible;
			if (G.bArretM7 && G.ModeArret == 1)
			{
				Cible = LacetDe(V2(G.Vitrine) - M.Pos);
			}
			else if (G.bArretM7 && G.ModeArret == 2)
			{
				// à deux : face à l'autre ; à trois : vers le milieu du groupe
				const FVector2D Vers = G.Membres.Num() == 2 ? G.Membres[1 - k].Pos : Centre;
				Cible = (Vers - M.Pos).SizeSquared() > 100.0 ? LacetDe(Vers - M.Pos) : M.Lacet;
			}
			else
			{
				const FVector Dir = G.Chemin->GetDirectionAtDistanceAlongSpline((float)FMath::Fmod(D + M.Avance, L), ESplineCoordinateSpace::World);
				Cible = LacetDe(V2(Dir));
			}
			const float Ecart = FMath::FindDeltaAngleDegrees(M.Lacet, (float)Cible);
			VCOs::Ressort(M.Lacet, M.LacetV, M.Lacet + Ecart, 4.f, Dt);
			M.Corps->SetWorldRotation(FRotator(0.0, M.Lacet, 0.0), false, nullptr, ETeleportType::TeleportPhysics);
			if (!G.bArretM7 && FMath::Abs(Ecart) < 3.f)
			{
				M.bTourne = false;                  // le Blueprint reprend la main (RInterpTo vers l'axe du chemin)
			}
			if (!G.bArretM7) continue;
			if (G.ModeArret == 1)
			{
				// la tête parcourt la vitrine : un point qui glisse le long de la façade, période 5 s, un peu plus bas que les yeux
				const FVector2D Le(-G.VitrineN.Y, G.VitrineN.X);
				const double Ph = (GetTypeHash(M.Acteur.IsValid() ? M.Acteur->GetName() : FString()) % 628) / 100.0;
				const double S = 90.0 * FMath::Sin(2.0 * PI * G.TArret / 5.0 + Ph);
				VeutTete(M.Mesh, FVector(G.Vitrine.X + Le.X * S, G.Vitrine.Y + Le.Y * S, M.Corps->GetComponentLocation().Z + 135.0), 55.f);
			}
			else if (G.ModeArret == 2)
			{
				int32 Qui = G.Orateur;
				if (k == G.Orateur)
				{
					// celui qui parle regarde l'un puis l'autre (toutes les 3 s)
					const int32 n = G.Membres.Num() - 1;
					Qui = ((int32)(G.TArret / 3.0) % FMath::Max(1, n));
					if (Qui >= k) ++Qui;
				}
				if (G.Membres.IsValidIndex(Qui) && Qui != k) VeutTete(M.Mesh, PosTete(G.Membres[Qui].Mesh), 65.f);
			}
		}
	}
}

// ------------------------------------------------------------------ conversations des figurants

void UVCFouleSousSysteme::RecenseConversations(const FVector& Camille)
{
	const double R = CVarVivantRayon.GetValueOnGameThread() * 100.0 + 1000.0;
	TArray<AActor*> Pres;
	for (const TWeakObjectPtr<AActor>& A : Discutants)
	{
		if (A.IsValid() && FVector::DistSquared2D(A->GetActorLocation(), Camille) < R * R) Pres.Add(A.Get());
	}
	Pres.Sort([](const AActor& X, const AActor& Y) { return X.GetName() < Y.GetName(); });
	// groupes : chaînes de voisins à moins de 1,8 m (au plus 4)
	TArray<int32> Groupe;
	Groupe.Init(-1, Pres.Num());
	TArray<TArray<int32>> Liste;
	for (int32 i = 0; i < Pres.Num(); ++i)
	{
		if (Groupe[i] >= 0) continue;
		TArray<int32> G = { i };
		Groupe[i] = Liste.Num();
		for (int32 q = 0; q < G.Num() && G.Num() < 4; ++q)
		{
			for (int32 j = 0; j < Pres.Num() && G.Num() < 4; ++j)
			{
				if (Groupe[j] >= 0) continue;
				if (FVector::DistSquared2D(Pres[G[q]]->GetActorLocation(), Pres[j]->GetActorLocation()) < 180.0 * 180.0)
				{
					Groupe[j] = Liste.Num();
					G.Add(j);
				}
			}
		}
		Liste.Add(G);
	}
	for (auto& Kv : Convs) Kv.Value.bVu = false;
	for (const TArray<int32>& G : Liste)
	{
		if (G.Num() < 2) continue;
		const FString Cle = Pres[G[0]]->GetName();
		FConv* C = Convs.Find(Cle);
		if (!C || C->Membres.Num() != G.Num())
		{
			FConv N;
			for (int32 i : G)
			{
				FConvMembre M;
				M.Acteur = Pres[i];
				M.Mesh = Pres[i]->FindComponentByClass<USkeletalMeshComponent>();
				M.bFemme = EstFemme(Pres[i]);
				M.PosPrec = M.Mesh ? M.Mesh->GetPosition() : 0.f;
				M.ViseQui = 0;
				N.Membres.Add(M);
				N.Centre += Pres[i]->GetActorLocation();
			}
			N.Centre /= G.Num();
			N.Orateur = HasardM7.RandHelper(G.Num());
			C = &Convs.Add(Cle, N);
		}
		C->bVu = true;
	}
	for (auto It = Convs.CreateIterator(); It; ++It) if (!It.Value().bVu) It.RemoveCurrent();
}

void UVCFouleSousSysteme::TickConversations(float Dt, const FVector& Camille)
{
	NbConvActives = NbMembresConv = 0;
	if (CVarVivant.GetValueOnGameThread() == 0 || CVarVivantConv.GetValueOnGameThread() == 0) return;
	const double R = CVarVivantRayon.GetValueOnGameThread() * 100.0;
	const double Maintenant = GetWorld()->GetTimeSeconds();
	for (auto& Kv : Convs)
	{
		FConv& C = Kv.Value;
		if (FVector::DistSquared2D(C.Centre, Camille) > R * R) continue;
		bool bOk = true;
		for (const FConvMembre& M : C.Membres) bOk &= M.Acteur.IsValid() && M.Mesh != nullptr && !M.Acteur->IsHidden();      // (BP_Figurant n'a pas de Tick)
		if (!bOk) continue;
		++NbConvActives;
		NbMembresConv += C.Membres.Num();
		// tour de parole : 5 à 12 s, puis la parole passe à un autre (fondu de 0,35 s entre les clips)
		if (C.FinTour <= 0.0) C.FinTour = Maintenant + HasardM7.FRandRange(2.f, 8.f);
		if (Maintenant >= C.FinTour)
		{
			const int32 Ancien = C.Orateur;
			C.Orateur = (C.Orateur + 1 + HasardM7.RandHelper(C.Membres.Num() - 1)) % C.Membres.Num();
			C.FinTour = Maintenant + HasardM7.FRandRange(5.f, 12.f);
			++C.Tours;
			++NbToursParole;
			for (int32 k : { Ancien, C.Orateur })
			{
				FConvMembre& M = C.Membres[k];
				M.bParle = k == C.Orateur;
				JoueClip(M.Mesh, M.bFemme, M.bParle, GetTypeHash(M.Acteur->GetName()) + M.Clips * 7919u, true);
				++M.Clips;
				M.PosPrec = M.Mesh->GetPosition();
			}
		}
		for (int32 k = 0; k < C.Membres.Num(); ++k)
		{
			FConvMembre& M = C.Membres[k];
			const float Pos = M.Mesh->GetPosition();
			FTete* Tt = TeteDe(M.Mesh);
			if (Pos + 0.05f < M.PosPrec || (M.Clips == 0 && k != C.Orateur && Tt && Tt->Brut.Num() > 0))
			{
				// fin d'une boucle (ou premier passage) : un autre clip de son rôle
				M.bParle = k == C.Orateur;
				JoueClip(M.Mesh, M.bFemme, M.bParle, GetTypeHash(M.Acteur->GetName()) + M.Clips * 7919u, M.bParle);
				++M.Clips;
				M.PosPrec = M.Mesh->GetPosition();
			}
			else
			{
				M.PosPrec = Pos;
			}
			// têtes : vers celui qui parle ; lui regarde l'un puis l'autre
			int32 Qui = C.Orateur;
			if (k == C.Orateur)
			{
				if (Maintenant >= M.ProchainVise)
				{
					M.ProchainVise = Maintenant + 2.0 + 2.0 * HasardM7.FRand();
					M.ViseQui = HasardM7.RandHelper(FMath::Max(1, C.Membres.Num() - 1));
				}
				Qui = M.ViseQui >= k ? M.ViseQui + 1 : M.ViseQui;
			}
			if (C.Membres.IsValidIndex(Qui) && Qui != k) VeutTete(M.Mesh, PosTete(C.Membres[Qui].Mesh), 60.f);
		}
	}
}

// ------------------------------------------------------------------ image

void UVCFouleSousSysteme::TickVivant(float DtIn)
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* W = GetWorld();
	const float Dt = FMath::Clamp(DtIn, 0.f, 0.25f);
	APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0);
	if (!Pw) return;
	const FVector Camille = Pw->GetActorLocation();
	// distance minimale entre Camille et un marcheur, à toute image : corps affiché (avant le lot 2, M.Pos était la place sur la ligne, sans
	// l'écart : la mesure de 33 cm de la promenade M7 portait sur elle) ; on garde la géométrie du moment (Camille devant, de côté ou derrière)
	const FVector2D Vc = V2(Pw->GetVelocity());
	for (const FGroupe& G : Groupes)
	{
		if (!G.Membres.Num() || !G.Membres[0].Acteur.IsValid() || !G.Membres[0].Acteur->IsActorTickEnabled()) continue;
		for (const FMembre& M : G.Membres)
		{
			if (!M.bPosConnue || !M.Corps) continue;
			const FVector2D P = V2(M.Corps->GetComponentLocation());
			const double D = FVector2D::Distance(P, V2(Camille));
			if (D < DistMinCamille)
			{
				DistMinCamille = D;
				DistMinQui = M.Acteur.IsValid() ? M.Acteur->GetName() : FString();
				const FVector2D Rel = V2(Camille) - P;
				const double Le = FVector2D::DotProduct(Rel, G.Dir), La = FVector2D::DotProduct(Rel, FVector2D(-G.Dir.Y, G.Dir.X));
				DistMinCamilleDetail = FString::Printf(TEXT("{\"devant_cm\": %.0f, \"a_droite_cm\": %.0f, \"angle_deg\": %.0f, \"v_camille\": %.0f, \"v_marcheur\": %.0f, \"rapprochement\": %.0f, \"ecart\": %.0f, \"retenue\": %.2f, \"cause\": %d, \"arret_m7\": %d, \"en_marche\": %d}"),
					Le, La, FMath::RadiansToDegrees(FMath::Atan2(La, Le)), Vc.Size(), M.Vit.Size(), -FVector2D::DotProduct(Vc - M.Vit, Rel.GetSafeNormal()), G.Ecart, G.Retenue, (int32)G.Cause,
					(int32)G.bArretM7, PEnMarche && M.Acteur.IsValid() ? (int32)PEnMarche->GetPropertyValue_InContainer(M.Acteur.Get()) : -1);
			}
		}
	}
	const double Maintenant = W->GetTimeSeconds();
	if (Maintenant >= ProchainConv)
	{
		ProchainConv = Maintenant + 1.0;
		RecenseConversations(Camille);
	}
	TickArrets(Dt, Camille);
	TickConversations(Dt, Camille);
	TickTetes(Dt);
	const double Duree = FPlatformTime::Seconds() - T0;
	TempsVivant += Duree;
	TempsVivantMax = FMath::Max(TempsVivantMax, Duree);
	++NbTicksVivant;
}

FString UVCFouleSousSysteme::EtatVivant(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S) return TEXT("{}");
	auto Noms = [](const TSet<FString>& E)
	{
		FString R;
		int32 n = 0;
		for (const FString& X : E)
		{
			if (n++ >= 12) break;
			R += FString::Printf(TEXT("%s\"%s\""), R.IsEmpty() ? TEXT("") : TEXT(", "), *X);
		}
		return R;
	};
	FString Arrets;
	int32 NbArrets = 0;
	for (const FGroupe& G : S->Groupes)
	{
		if (!G.bArretM7 || !G.Membres.Num() || !G.Membres[0].Acteur.IsValid()) continue;
		if (NbArrets++ < 16)
		{
			Arrets += FString::Printf(TEXT("%s[\"%s\", %d, %d, %.1f, %.0f, %.0f]"), Arrets.IsEmpty() ? TEXT("") : TEXT(", "), *G.Membres[0].Acteur->GetName(), (int32)G.ModeArret,
				G.Membres.Num(), G.TArret, G.Membres[0].Pos.X, G.Membres[0].Pos.Y);
		}
	}
	FString Conv;
	int32 NbC = 0;
	for (const auto& Kv : S->Convs)
	{
		if (NbC++ >= 16) break;
		const FConv& C = Kv.Value;
		FString Roles;
		for (int32 k = 0; k < C.Membres.Num(); ++k)
		{
			const FConvMembre& M = C.Membres[k];
			const UAnimationAsset* An = (M.Mesh && M.Mesh->GetSingleNodeInstance()) ? M.Mesh->GetSingleNodeInstance()->GetAnimationAsset() : nullptr;
			Roles += FString::Printf(TEXT("%s[\"%s\", %d, \"%s\"]"), Roles.IsEmpty() ? TEXT("") : TEXT(", "), M.Acteur.IsValid() ? *M.Acteur->GetName() : TEXT("?"), k == C.Orateur ? 1 : 0,
				An ? *An->GetName() : TEXT(""));
		}
		Conv += FString::Printf(TEXT("%s{\"centre\": [%.0f, %.0f, %.0f], \"tours\": %d, \"membres\": [%s]}"), Conv.IsEmpty() ? TEXT("") : TEXT(", "), C.Centre.X, C.Centre.Y, C.Centre.Z, C.Tours, *Roles);
	}
	return FString::Printf(TEXT("{\"actif\": %d, \"ecartes_camille\": %d, \"exemples_ecartes\": [%s], \"arretes_camille\": %d, \"faufiles_camille\": %lld, \"dist_min_camille\": %.1f, \"dist_min_qui\": \"%s\", \"dist_min_detail\": %s, "
		"\"arrets_vitrine\": %d, \"arrets_conversation\": %d, \"arrets_en_cours\": [%s], \"conversations_suivies\": %d, \"conversations_actives\": %d, \"membres_conv\": %d, "
		"\"tours_de_parole\": %lld, \"clips_conv\": %lld, \"tetes\": %d, \"clips\": [%d, %d, %d, %d], \"ticks\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"conversations\": [%s]}"),
		CVarVivant.GetValueOnGameThread(), S->EcartesCamille.Num(), *Noms(S->EcartesCamille), S->ArretesCamille.Num(), S->NbFaufileCamille, S->DistMinCamille < 1e8 ? S->DistMinCamille : -1.0, *S->DistMinQui, S->DistMinCamilleDetail.IsEmpty() ? TEXT("{}") : *S->DistMinCamilleDetail,
		S->ArretsVitrine.Num(), S->ArretsConversation.Num(), *Arrets, S->Convs.Num(), S->NbConvActives, S->NbMembresConv,
		S->NbToursParole, S->NbClipsConv, S->NbTetes, S->ParleF.Num(), S->ParleM.Num(), S->EcouteF.Num(), S->EcouteM.Num(), S->NbTicksVivant,
		S->NbTicksVivant ? 1000.0 * S->TempsVivant / S->NbTicksVivant : 0.0, 1000.0 * S->TempsVivantMax, *Conv);
}

void UVCFouleSousSysteme::RemiseAZeroVivant(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr)
	{
		S->EcartesCamille.Reset();
		S->ArretesCamille.Reset();
		S->ArretsVitrine.Reset();
		S->ArretsConversation.Reset();
		S->DistMinCamille = 1e9;
		S->DistMinQui.Reset();
		S->DistMinCamilleDetail.Reset();
		S->NbFaufileCamille = S->NbToursParole = S->NbClipsConv = 0;
		S->TempsVivant = S->TempsVivantMax = 0.0;
		S->NbTicksVivant = 0;
		if (S->Regard.IsValid()) S->Regard->RemiseAZero();
	}
}
