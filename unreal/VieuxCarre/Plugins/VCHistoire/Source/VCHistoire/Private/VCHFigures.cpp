// Silhouettes et objets gris de l'histoire. Rien ici ne décide : tout se lit dans le moteur, image par image.
#include "VCHJeu.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/PointLightComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	const TCHAR* ANIMS = TEXT("/Game/Characters/Mannequins/Anims/");
	const FLinearColor BOIS(0.16f, 0.095f, 0.055f), CLAIR(0.36f, 0.23f, 0.12f), FER(0.08f, 0.08f, 0.09f), POIL(0.10f, 0.055f, 0.03f), TOILE(0.33f, 0.28f, 0.2f), PAPIER(0.6f, 0.55f, 0.42f);
	FName N(const TCHAR* X) { return FName(X); }
	int32 Compte(const FVCHMoteur& M, const TCHAR* G) { return M.S.Comptes.FindRef(FName(G)); }

	/** Tourne un os pour que son enfant soit dans la direction D (repère du maillage : +Y devant, +Z en haut ; X compté vers l'extérieur du côté de l'os). */
	void Diriger(UPoseableMeshComponent* C, const TCHAR* Os, const TCHAR* Enfant, FVector D)
	{
		const FName O(Os), E(Enfant);
		const FVector A = C->GetBoneLocationByName(O, EBoneSpaces::ComponentSpace), B = C->GetBoneLocationByName(E, EBoneSpaces::ComponentSpace);
		if (FString(Os).EndsWith(TEXT("_r"))) { D.X = -D.X; }
		// côté gauche du mannequin : +X
		const FQuat Q = FQuat::FindBetweenVectors((B - A).GetSafeNormal(), D.GetSafeNormal());
		C->SetBoneRotationByName(O, (Q * C->GetBoneTransformByName(O, EBoneSpaces::ComponentSpace).GetRotation()).Rotator(), EBoneSpaces::ComponentSpace);
	}
}

UStaticMeshComponent* UVCHistoireJeu::Forme(USceneComponent* Parent, const TCHAR* Quoi, const FVector& Dim, const FLinearColor& C, const FVector& L, const FRotator& R, float Eclat)
{
	UStaticMesh* S = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Engine/BasicShapes/%s.%s"), Quoi, Quoi));
	UStaticMeshComponent* X = NewObject<UStaticMeshComponent>(Parent->GetOwner());
	X->SetMobility(EComponentMobility::Movable);
	X->SetStaticMesh(S);
	X->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	X->SetupAttachment(Parent);
	X->RegisterComponent();
	X->SetRelativeLocationAndRotation(L * 100.0, R);
	X->SetWorldScale3D(Dim);
	if (Gris)
	{
		UMaterialInstanceDynamic* I = UMaterialInstanceDynamic::Create(Gris, X);
		I->SetVectorParameterValue(TEXT("Couleur"), C);
		I->SetScalarParameterValue(TEXT("Eclat"), Eclat);
		X->SetMaterial(0, I);
	}
	return X;
}

USceneComponent* UVCHistoireJeu::Groupe(const FVector& L, float Lacet)
{
	USceneComponent* X = NewObject<USceneComponent>(Decor);
	X->SetMobility(EComponentMobility::Movable);
	if (Decor->GetRootComponent()) { X->SetupAttachment(Decor->GetRootComponent()); } else { Decor->SetRootComponent(X); }
	X->RegisterComponent();
	X->SetWorldLocationAndRotation(L, FRotator(0, Lacet, 0));
	return X;
}

// ------------------------------------------------------------------ silhouettes

void UVCHistoireJeu::CreerFigure(FVCHFigure& F, FName Id, const FLinearColor& C, bool bChien, float Taille, bool bTuque)
{
	F.Id = Id; F.bChien = bChien; F.Taille = Taille;
	F.Acteur = GetWorld()->SpawnActor<AActor>();
	USceneComponent* R = NewObject<USceneComponent>(F.Acteur);
	F.Acteur->SetRootComponent(R);
	R->SetMobility(EComponentMobility::Movable);
	R->RegisterComponent();
	USkeletalMesh* S = LoadObject<USkeletalMesh>(nullptr, bChien ? TEXT("/Game/Animaux/labrador/SK_labrador.SK_labrador") : TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
	if (!S) { return; }
	UMaterialInstanceDynamic* I = Gris && !bChien ? UMaterialInstanceDynamic::Create(Gris, F.Acteur) : nullptr;
	if (I) { I->SetVectorParameterValue(TEXT("Couleur"), C); }
	F.Corps = NewObject<USkeletalMeshComponent>(F.Acteur);
	F.Corps->SetupAttachment(R);
	F.Corps->SetSkeletalMesh(S);
	F.Corps->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	F.Corps->SetRelativeRotation(FRotator(0, -90, 0));          // maillages tournés vers +Y
	F.Corps->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	F.Corps->RegisterComponent();
	F.Corps->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	if (!bChien)
	{
		F.Pose = NewObject<UPoseableMeshComponent>(F.Acteur);
		F.Pose->SetupAttachment(R);
		F.Pose->SetSkinnedAssetAndUpdate(S);
		F.Pose->SetRelativeRotation(FRotator(0, -90, 0));
		F.Pose->RegisterComponent();
		F.Pose->SetVisibility(false);
		F.Arme = Forme(R, TEXT("Cube"), FVector(1.1, 0.045, 0.06), FLinearColor(0.07f, 0.04f, 0.025f));
		F.Gaffe = Forme(R, TEXT("Cylinder"), FVector(0.035, 0.035, 2.0), CLAIR);
		for (UStaticMeshComponent* X : { F.Arme.Get(), F.Gaffe.Get() }) { X->SetVisibility(false); }
		for (const TCHAR* Os : { TEXT("head") })
		{
			// une coiffe : rouge franc pour la tuque, sombre sinon ; c'est ce qui dit de loin où est la tête
			for (USkinnedMeshComponent* K : { static_cast<USkinnedMeshComponent*>(F.Corps), static_cast<USkinnedMeshComponent*>(F.Pose) })
			{
				UStaticMeshComponent* T_ = Forme(R, TEXT("Sphere"), FVector(0.25, 0.25, 0.17), bTuque ? FLinearColor(0.55f, 0.015f, 0.01f) : C * 0.45f);
				T_->AttachToComponent(K, FAttachmentTransformRules::KeepRelativeTransform, FName(Os));
				T_->SetRelativeLocation(FVector(14, 0, 0));
				T_->ComponentTags.Add(K == F.Pose ? N(TEXT("pose")) : N(TEXT("corps")));
			}
		}
	}
	for (int32 k = 0; I && k < F.Corps->GetNumMaterials(); ++k) { F.Corps->SetMaterial(k, I); F.Pose->SetMaterial(k, I); }
	R->SetWorldScale3D(FVector(Taille));
	F.Acteur->SetActorHiddenInGame(true);
}

void UVCHistoireJeu::Poser(FVCHFigure& F, FName Posture, float Vitesse, bool bJoue, float Dt)
{
	if (!F.Corps || !F.Corps->GetSkeletalMeshAsset()) { return; }
	auto Lit = [this](const FString& Chemin)
	{
		TObjectPtr<UAnimSequence>& A = Anims.FindOrAdd(FName(*Chemin));
		if (!A) { A = LoadObject<UAnimSequence>(nullptr, *(Chemin + TEXT(".") + FPaths::GetCleanFilename(Chemin))); }
		return A.Get();
	};
	const bool bMort = Posture == N(TEXT("mort")), bTerre = bMort || Posture == N(TEXT("a_terre"));
	const bool bVise = bJoue || Posture == N(TEXT("joue")) || Posture == N(TEXT("joue_genou"));
	FString A;
	float Rythme = 1.f;
	bool bBoucle = true;
	if (F.bChien)
	{
		A = FString(TEXT("/Game/Animaux/labrador/A_labrador_")) + (Vitesse > 1.6f ? TEXT("trot") : Vitesse > 0.1f ? TEXT("marche") : Posture == N(TEXT("assis")) || Posture == N(TEXT("couche")) ? TEXT("assis") : TEXT("debout"));
		if (Vitesse > 0.1f) { Rythme = FMath::Clamp(Vitesse / (Vitesse > 1.6f ? 2.4f : 0.9f), 0.5f, 1.8f); }
	}
	else if (bTerre) { A = FString(ANIMS) + (GetTypeHash(F.Id.ToString()) % 2 ? TEXT("Death/MM_Death_Back_01") : TEXT("Death/MM_Death_Left_01")); bBoucle = false; }
	else if (Vitesse > 0.15f)
	{
		const bool bCourt = Vitesse > 2.6f;
		A = FString(ANIMS) + (bVise ? TEXT("Rifle/Walk/MF_Rifle_Walk_Fwd") : bCourt ? TEXT("Unarmed/Jog/MF_Unarmed_Jog_Fwd") : TEXT("Unarmed/Walk/MF_Unarmed_Walk_Fwd"));
		Rythme = FMath::Clamp(Vitesse / (bCourt ? 5.0f : 2.0f), 0.35f, 1.6f);
	}
	else { A = FString(ANIMS) + (bVise ? TEXT("Rifle/MF_Rifle_Idle_ADS") : TEXT("Unarmed/MM_Idle")); }
	if (UAnimSequence* S = Lit(A); S && S != F.Anim)
	{
		F.Anim = S;
		F.Corps->PlayAnimation(S, bBoucle);
		if (bMort && !F.bPosee) { F.Corps->SetPosition(S->GetPlayLength() - 0.02f, false); }          // déjà mort quand on arrive
	}
	F.Corps->SetPlayRate(Rythme);
	F.Posture = Posture;
	if (F.bChien || !F.Pose) { return; }
	const bool bGenou = Posture == N(TEXT("genou")) || Posture == N(TEXT("joue_genou")), bAcc = Posture == N(TEXT("accroupi")), bAssis = Posture == N(TEXT("assis")), bMains = Posture == N(TEXT("mains")), bCouche = Posture == N(TEXT("couche"));
	const bool bPose = Vitesse <= 0.15f && (bGenou || bAcc || bAssis || bMains || bCouche);
	F.Corps->SetVisibility(!bPose);
	F.Pose->SetVisibility(bPose);
	TArray<USceneComponent*> L;
	F.Acteur->GetComponents(L);
	for (USceneComponent* X : L) { if (X->ComponentTags.Num()) { X->SetVisibility(X->ComponentTags[0] == N(TEXT("pose")) ? bPose : !bPose); } }
	if (!bPose) { return; }
	F.Pose->CopyPoseFromSkeletalComponent(F.Corps);
	float Bas = 0.f;
	FRotator R(0, -90, 0);
	UPoseableMeshComponent* C = F.Pose;
	auto Jambe = [C](const TCHAR* c, FVector Cuisse, FVector Mollet)
	{
		const FString K(c);
		Diriger(C, *(TEXT("thigh") + K), *(TEXT("calf") + K), Cuisse);
		Diriger(C, *(TEXT("calf") + K), *(TEXT("foot") + K), Mollet);
	};
	auto Bras = [C](const TCHAR* c, FVector Haut, FVector Avant_)
	{
		const FString K(c);
		Diriger(C, *(TEXT("upperarm") + K), *(TEXT("lowerarm") + K), Haut);
		Diriger(C, *(TEXT("lowerarm") + K), *(TEXT("hand") + K), Avant_);
	};
	if (bAssis) { for (const TCHAR* c : { TEXT("_l"), TEXT("_r") }) { Jambe(c, FVector(0.15, 1, -0.08), FVector(0, -0.05, -1)); Bras(c, FVector(0.2, 0.45, -1), FVector(-0.25, 1, 0.05)); } Bas = -41.f; }
	if (bGenou)
	{
		Jambe(TEXT("_l"), FVector(0.1, 1, -0.05), FVector(0, 0, -1)); Jambe(TEXT("_r"), FVector(0.05, 0.05, -1), FVector(0, -1, -0.12));
		if (!bVise) { for (const TCHAR* c : { TEXT("_l"), TEXT("_r") }) { Bras(c, FVector(0.2, 0.5, -1), FVector(-0.3, 1, -0.3)); } }
		Bas = -43.f;
	}
	if (bAcc) { Diriger(C, TEXT("spine_01"), TEXT("spine_02"), FVector(0, 0.6, 1)); for (const TCHAR* c : { TEXT("_l"), TEXT("_r") }) { Jambe(c, FVector(0.25, 1, 0.15), FVector(0, -0.45, -1)); Bras(c, FVector(0.1, 0.9, -0.8), FVector(-0.2, 1, -0.5)); } Bas = -53.f; }
	if (bMains) { for (const TCHAR* c : { TEXT("_l"), TEXT("_r") }) { Bras(c, FVector(1, 0.2, 0.15), FVector(0.1, 0.15, 1)); } }
	if (bCouche) { R = FRotator(0, -90, 90); Bas = 62.f; }
	F.Pose->SetRelativeLocationAndRotation(FVector(0, 0, Bas), R);
}

void UVCHistoireJeu::Figures(float Dt)
{
	auto Armer = [this](FVCHFigure& F, bool bA, bool bJoue, bool bGaffe)
	{
		if (!F.Arme) { return; }
		F.Arme->SetVisibility(bA);
		F.Gaffe->SetVisibility(bGaffe);
		const USkinnedMeshComponent* C = F.Pose->IsVisible() ? static_cast<const USkinnedMeshComponent*>(F.Pose) : F.Corps;
		const FVector D = C->GetSocketLocation(N(TEXT("hand_r"))), G = C->GetSocketLocation(N(TEXT("hand_l")));
		const FVector Av = F.Acteur->GetActorForwardVector();
		if (bA)
		{
			if (bJoue) { const FVector U = (G - D).GetSafeNormal(); F.Arme->SetWorldLocationAndRotation(D + U * 32.0, U.Rotation()); }
			else { const FVector S = C->GetSocketLocation(N(TEXT("spine_04"))); F.Arme->SetWorldLocationAndRotation(S - Av * 17.0, FRotationMatrix::MakeFromXZ(FVector::UpVector * 1.0 + F.Acteur->GetActorRightVector() * 0.55, -Av).Rotator()); }
		}
		if (bGaffe) { F.Gaffe->SetWorldLocationAndRotation(D + Av * 45.0 + FVector(0, 0, 10), FRotationMatrix::MakeFromZ(Av + FVector(0, 0, 0.35)).Rotator()); }
	};
	for (int32 i = 0; i < Fig.Num(); ++i)
	{
		FVCHFigure& F = Fig[i];
		const FVCHActeur* A = M->Acteur(F.Id);
		if (!A || !F.Acteur) { continue; }
		const FName Agit = A->Role && A->Role->Etats.IsValidIndex(A->Etat) && !M->S.Morts.Contains(F.Id) ? A->Role->Etats[A->Etat].Agit.Sorte : NAME_None;
		const bool bLa = A->bPresent && Agit != N(TEXT("disparait"));
		F.Acteur->SetActorHiddenInGame(!bLa);
		if (!bLa) { F.bPosee = false; continue; }
		const FVector2D U = P.Ue(A->XY);
		const float S = Sol(A->XY);
		F.Z = F.bPosee && FMath::Abs(F.Z - S) < 60.f ? FMath::FInterpTo(F.Z, S, Dt, 14.f) : S;
		F.Acteur->SetActorLocationAndRotation(FVector(U, F.Z), FRotator(0, P.LacetUe(A->Cap), 0));
		const bool bJoue = Agit == N(TEXT("riposte")) || Agit == N(TEXT("tire_haut")) || A->Posture == N(TEXT("joue")) || A->Posture == N(TEXT("joue_genou"));
		Poser(F, M->S.Morts.Contains(F.Id) ? N(TEXT("mort")) : A->Posture, A->Vitesse, bJoue, Dt);
		F.bPosee = true;
		const bool bArme = !A->Fiche->Arme.IsNone() && (M->Chez(A->Fiche->Arme, F.Id) || A->Fiche->Arme == N(TEXT("carabine_toby"))) && !M->S.Morts.Contains(F.Id);
		Armer(F, bArme, bJoue, Agit == N(TEXT("gaffe")));
	}
	// la doublure d'Abel : dans les séquences où il n'est pas debout, son corps de jeu ne sait pas s'asseoir
	if (Doublure.Acteur)
	{
		const bool b = M->EnFilm() && M->Posture != N(TEXT("debout"));
		Doublure.Acteur->SetActorHiddenInGame(!b);
		if (b)
		{
			const FVector2D H = Heros();
			Doublure.Acteur->SetActorLocationAndRotation(FVector(P.Ue(H), Sol(H)), FRotator(0, P.LacetUe(HerosCap), 0));
			const bool bJoue = M->Posture.ToString().StartsWith(TEXT("joue"));
			Poser(Doublure, M->Posture, 0.f, bJoue, Dt);
			Armer(Doublure, M->Chez(N(TEXT("carabine")), P.Heros), bJoue, false);
		}
	}
}

// ------------------------------------------------------------------ objets

void UVCHistoireJeu::CreerObjets()
{
	Decor = GetWorld()->SpawnActor<AActor>();
	Groupe(FVector(P.Ue(P.Points.FindRef(N(TEXT("lit")))), 0));
	auto Pt = [this](const TCHAR* K) { return P.Points.FindRef(FName(K)); };
	const float Est = P.LacetUe(0.f);
	// porte, charnière à l'est
	const FVector2D Pp = Pt(TEXT("porte"));
	USceneComponent* G = Groupe(Lieu(Pp + FVector2D(0.55, 0.4)), Est);
	Forme(G, TEXT("Cube"), FVector(1.1, 0.07, 2.0), BOIS, FVector(-0.55, 0, 1.0));
	Choses.Add(N(TEXT("porte")), G);
	// carabine : au clou, sur le dos, devant l'oeil
	auto Carabine = [&](USceneComponent* X) { Forme(X, TEXT("Cube"), FVector(0.75, 0.035, 0.045), FER, FVector(0.25, 0, 0)); Forme(X, TEXT("Cube"), FVector(0.45, 0.05, 0.11), FLinearColor(0.07f, 0.04f, 0.025f), FVector(-0.3, 0, -0.03)); };
	G = Groupe(FVector::ZeroVector); Carabine(G); Choses.Add(N(TEXT("carabine")), G);
	G = Groupe(FVector::ZeroVector); Carabine(G); Choses.Add(N(TEXT("fusil_sligh")), G);
	// raquettes : une paire
	G = Groupe(FVector::ZeroVector);
	for (const float s : { -0.16f, 0.16f }) { Forme(G, TEXT("Cylinder"), FVector(0.95, 0.27, 0.03), CLAIR, FVector(0, s, 0.02)); }
	Choses.Add(N(TEXT("raquettes")), G);
	for (const TCHAR* K : { TEXT("pied_g"), TEXT("pied_d") }) { G = Groupe(FVector::ZeroVector); Forme(G, TEXT("Cylinder"), FVector(0.95, 0.27, 0.03), CLAIR, FVector(0.1, 0, 0.0)); Choses.Add(FName(K), G); }
	// ceinture de gibier, brassée
	G = Groupe(FVector::ZeroVector); for (int32 k = 0; k < 3; ++k) { Forme(G, TEXT("Sphere"), FVector(0.12, 0.10, 0.36), POIL, FVector(0, 0.22, -0.1)); } Choses.Add(N(TEXT("ceinture")), G);
	G = Groupe(FVector::ZeroVector); for (int32 k = 0; k < 5; ++k) { Forme(G, TEXT("Cylinder"), FVector(0.1, 0.1, 0.5), CLAIR, FVector(0.1 * (k % 3) - 0.1, 0, 0.09 * (k / 3)), FRotator(0, 0, 90)); } Choses.Add(N(TEXT("brassee")), G);
	// table : la lettre ; billot : le rondin, le tas fendu, la hache
	G = Groupe(Lieu(Pt(TEXT("table"))) + FVector(0, 0, 78), Est + 12.f); Forme(G, TEXT("Cube"), FVector(0.2, 0.14, 0.006), PAPIER); Choses.Add(N(TEXT("lettre")), G);
	G = Groupe(Lieu(Pt(TEXT("billot"))) + FVector(0, 0, 50)); Forme(G, TEXT("Cylinder"), FVector(0.2, 0.2, 0.42), CLAIR, FVector(0, 0, 0.21)); Choses.Add(N(TEXT("rondin")), G);
	for (int32 k = 0; k < 12; ++k)
	{
		G = Groupe(Lieu(Pt(TEXT("billot")) + FVector2D(0.55 + 0.13 * (k % 4), -0.3 + 0.07 * (k / 4))) + FVector(0, 0, 6 + 11 * (k / 4)), Est + 90.f + 7.f * (k % 3));
		Forme(G, TEXT("Cube"), FVector(0.42, 0.1, 0.09), CLAIR);
		Choses.Add(FName(*FString::Printf(TEXT("fendu_%d"), k)), G);
	}
	G = Groupe(Lieu(Pt(TEXT("hache_pose"))), Est + 200.f);
	Forme(G, TEXT("Cylinder"), FVector(0.035, 0.035, 0.8), CLAIR, FVector(0, 0, 0.42), FRotator(12, 0, 0)); Forme(G, TEXT("Cube"), FVector(0.17, 0.03, 0.1), FER, FVector(-0.03, 0, 0.78));
	Choses.Add(N(TEXT("hache")), G);
	// traîneau des Sligh : deux patins, un plateau, le ballot
	G = Groupe(FVector::ZeroVector);
	for (const float s : { -0.4f, 0.4f }) { Forme(G, TEXT("Cube"), FVector(2.6, 0.06, 0.1), BOIS, FVector(0, s, 0.05)); }
	Forme(G, TEXT("Cube"), FVector(2.2, 0.9, 0.06), CLAIR, FVector(0, 0, 0.36));
	for (int32 k = 0; k < 4; ++k) { Forme(G, TEXT("Cube"), FVector(0.06, 0.8, 0.3), BOIS, FVector(-0.9 + 0.6 * k, 0, 0.2)); }
	Forme(G, TEXT("Cube"), FVector(1.1, 0.75, 0.45), TOILE, FVector(-0.3, 0, 0.6));
	Choses.Add(N(TEXT("traineau")), G);
	G = Groupe(FVector::ZeroVector); for (const float s : { -0.22f, 0.22f }) { Forme(G, TEXT("Cube"), FVector(0.5, 0.36, 0.26), POIL, FVector(0.68, s, 0.52)); } Choses.Add(N(TEXT("peaux")), G);
	for (const FVCHPiege& X : P.Pieges) { Pieges.Add(Groupe(Lieu(X.XY), Est)); PiegesVus.Add(NAME_None); }
	// lampes : le poêle, le feu de Toby
	auto Feu = [&](const FVector& L, float Cd, float Rayon)
	{
		UPointLightComponent* X = NewObject<UPointLightComponent>(Decor);
		X->SetMobility(EComponentMobility::Movable);
		X->SetupAttachment(Decor->GetRootComponent());
		X->SetIntensityUnits(ELightUnits::Candelas);
		X->SetIntensity(Cd);
		X->SetAttenuationRadius(Rayon);
		X->SetLightColor(FLinearColor(1.f, 0.55f, 0.24f));
		X->SetSourceRadius(12.f);
		X->RegisterComponent();
		X->SetWorldLocation(L);
	};
	Feu(Lieu(Pt(TEXT("poele")) + FVector2D(0.0, 0.55)) + FVector(0, 0, 45), 0.28f, 900.f);
	Feu(Lieu(FVector2D(-1296.4, 3825.2)) + FVector(0, 0, 60), 0.9f, 900.f);
}

void UVCHistoireJeu::Objets(float Dt)
{
	auto Ch = [this](const TCHAR* K) { return Choses.FindRef(FName(K)).Get(); };
	auto Voir = [](USceneComponent* X, bool b) { X->SetVisibility(b, true); };
	const float Est = P.LacetUe(0.f);
	const FVector2D H = Heros();
	const bool bCorps = bPionVu && !M->EnFilm() || (bPionVu && M->Posture == N(TEXT("debout")));
	USkeletalMeshComponent* Sq = Pion->GetMesh();
	const FVector Av = Pion->GetActorForwardVector(), Dr = Pion->GetActorRightVector();
	const FVector Pieds = Pion->GetActorLocation() - FVector(0, 0, 90);
	// porte : ouverte par Enoch, ou devant qui a le droit de passer
	const FVector2D Pp = P.Points.FindRef(N(TEXT("porte"))), Dedans_ = Pp + FVector2D(0, -0.6), Dehors(Pp.X, Pp.Y + 1.6);
	bool bOuverte = M->bPorteOuverte;
	if (!bOuverte && FVector2D::Distance(H, Pp) < 1.7) { bOuverte = !M->Batiment(H) || M->Permis(Dedans_, Dehors); }
	for (const FVCHActeur& A : M->Acteurs) { bOuverte |= A.bPresent && A.Vitesse > 0.1f && FVector2D::Distance(A.XY, Pp) < 1.5; }
	Porte = FMath::FInterpTo(Porte, bOuverte ? 1.f : 0.f, Dt, 5.f);
	Ch(TEXT("porte"))->SetWorldRotation(FRotator(0, Est - 105.f * Porte, 0));
	// armes
	auto Arme = [&](const TCHAR* K, float Ecart)
	{
		USceneComponent* X = Ch(K);
		const FVCHObjet* O = M->S.Objets.Find(FName(K));
		const bool bMoi = M->Chez(FName(K), P.Heros), bPremiere = FName(K) == N(TEXT("carabine")) || !M->Chez(N(TEXT("carabine")), P.Heros);
		if (bMoi && bVisee && bPremiere)
		{
			const FRotationMatrix R(VueR);
			X->SetWorldLocationAndRotation(VueP + R.GetUnitAxis(EAxis::X) * 48 + R.GetUnitAxis(EAxis::Y) * 9 - R.GetUnitAxis(EAxis::Z) * 13, FRotator(VueR.Pitch + 1.5f, VueR.Yaw - 1.5f, 0));
			Voir(X, true);
		}
		else if (bMoi)
		{
			const FVector S = Sq->DoesSocketExist(N(TEXT("spine_04"))) ? Sq->GetSocketLocation(N(TEXT("spine_04"))) : Pieds + FVector(0, 0, 130);
			X->SetWorldLocationAndRotation(S - Av * (19.0 + Ecart), FRotationMatrix::MakeFromXZ(FVector::UpVector + Dr * (Ecart > 0.f ? -0.55 : 0.55), -Av).Rotator());
			Voir(X, bCorps);
		}
		else if (O && O->bXY && (O->Chez.IsNone() || !M->Acteur(O->Chez)))
		{
			const bool bClou = O->Chez == N(TEXT("refuge"));
			X->SetWorldLocationAndRotation(Lieu(O->XY + (bClou ? FVector2D(0.55, 0.0) : FVector2D::ZeroVector)) + FVector(0, 0, bClou ? 150 : 5), FRotator(bClou ? 78.f : 0.f, Est + 90.f, 0));
			Voir(X, true);
		}
		else { Voir(X, false); }
	};
	Arme(TEXT("carabine"), 0.f);
	Arme(TEXT("fusil_sligh"), 5.f);
	// raquettes : aux pieds, sur le banc, ou plantées dans la neige
	const bool bAuxPieds = M->Chez(N(TEXT("raquettes")), P.Heros);
	const FVCHObjet* Rq = M->S.Objets.Find(N(TEXT("raquettes")));
	Voir(Ch(TEXT("raquettes")), !bAuxPieds && Rq && Rq->bXY);
	if (!bAuxPieds && Rq && Rq->bXY)
	{
		const bool bBanc = M->Batiment(Rq->XY) != nullptr;
		Ch(TEXT("raquettes"))->SetWorldLocationAndRotation(Lieu(Rq->XY) + FVector(0, 0, bBanc ? 44 : 42), FRotator(bBanc ? 0.f : 82.f, Est, 0));
	}
	int32 k = 0;
	for (const TCHAR* K : { TEXT("pied_g"), TEXT("pied_d") })
	{
		const FName Os(k++ ? TEXT("foot_r") : TEXT("foot_l"));
		const bool b = bAuxPieds && bCorps && Sq->DoesSocketExist(Os);
		Voir(Ch(K), b);
		if (b) { Ch(K)->SetWorldLocationAndRotation(Sq->GetSocketLocation(Os) - FVector(0, 0, 8), FRotator(0, Pion->GetActorRotation().Yaw, 0)); }
	}
	const FVector Bassin = Sq->DoesSocketExist(N(TEXT("pelvis"))) ? Sq->GetSocketLocation(N(TEXT("pelvis"))) : Pieds + FVector(0, 0, 95);
	Voir(Ch(TEXT("ceinture")), bCorps && M->S.Ceinture.Num() > 0);
	Ch(TEXT("ceinture"))->SetWorldLocationAndRotation(Bassin, Pion->GetActorRotation());
	// bois
	const int32 Poses = Compte(*M, TEXT("poser_rondin")), Fendus = Compte(*M, TEXT("fendre")), Prises = Compte(*M, TEXT("prendre_brassee")), Rendues = Compte(*M, TEXT("poser_brassee"));
	const bool bP1 = M->S.Quete == P.CourQuete;
	Voir(Ch(TEXT("rondin")), bP1 && Poses > Fendus);
	for (int32 i = 0; i < 12; ++i) { Voir(Ch(*FString::Printf(TEXT("fendu_%d"), i)), bP1 && i < Fendus * 2 - Prises * 6); }
	Voir(Ch(TEXT("brassee")), bCorps && Prises > Rendues);
	Ch(TEXT("brassee"))->SetWorldLocationAndRotation(Pieds + Av * 38.0 + FVector(0, 0, 112), Pion->GetActorRotation());
	const FVCHObjet* Lt = M->S.Objets.Find(N(TEXT("lettre_philomene_1926")));
	Voir(Ch(TEXT("lettre")), Lt && Lt->Chez == N(TEXT("refuge")) && !M->GesteEnCours());
	// traîneau et les douze peaux
	Voir(Ch(TEXT("traineau")), M->bTraineauVisible);
	const bool bPeaux = M->bTraineauVisible && !M->Chez(N(TEXT("douze_peaux_ligne")), P.Heros);
	Voir(Ch(TEXT("peaux")), bPeaux);
	for (const TCHAR* K : { TEXT("traineau"), TEXT("peaux") }) { if (M->bTraineauVisible) { Ch(K)->SetWorldLocationAndRotation(Lieu(M->S.Traineau), FRotator(0, P.LacetUe(M->CapTraineau), 0)); } }
	// pièges
	for (int32 i = 0; i < Pieges.Num() && i < M->S.Pieges.Num(); ++i)
	{
		const FName E = M->S.Pieges[i];
		if (E == PiegesVus[i]) { continue; }
		PiegesVus[i] = E;
		TArray<USceneComponent*> L;
		Pieges[i]->GetChildrenComponents(true, L);
		for (USceneComponent* X : L) { X->DestroyComponent(); }
		const bool bOuvert = E == N(TEXT("tendu"));
		Forme(Pieges[i], TEXT("Cylinder"), FVector(0.17, 0.17, 0.02), FER, FVector(0, 0, 0.02));
		for (const float s : { -1.f, 1.f }) { Forme(Pieges[i], TEXT("Cube"), FVector(0.18, 0.012, 0.09), FER, FVector(0, bOuvert ? s * 0.12 : s * 0.012, bOuvert ? 0.03 : 0.07), FRotator(0, 0, bOuvert ? s * 80.f : 0.f)); }
		Forme(Pieges[i], TEXT("Cylinder"), FVector(0.012, 0.012, 0.6), FER, FVector(0.28, 0, 0.015), FRotator(90, 0, 0));
		if (E == N(TEXT("pris")))
		{
			const bool bBlanc = P.Pieges[i].Prise != TEXT("martre");
			Forme(Pieges[i], TEXT("Sphere"), FVector(0.5, 0.16, 0.13), bBlanc ? FLinearColor(0.55f, 0.54f, 0.5f) : POIL, FVector(-0.2, 0, 0.09), FRotator(0, 20, 0));
			Forme(Pieges[i], TEXT("Sphere"), FVector(0.26, 0.06, 0.06), POIL, FVector(-0.55, -0.1, 0.06), FRotator(0, 20, 0));
		}
	}
}
