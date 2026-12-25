// Voir VCMonde.h. Conventions : un acteur (AActor) porte le cap ; les maillages à squelette regardent +Y, d'où leur lacet de -90.
#include "VCMonde.h"
#include "VCAnimauxAnim.h"

#include "Animation/AnimSequence.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/Paths.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCMonde, Log, All);

namespace
{
	FVector Vec(const TArray<TSharedPtr<FJsonValue>>& A, const FVector& D = FVector::ZeroVector)
	{
		return A.Num() >= 3 ? FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()) : D;
	}
	FLinearColor Couleur(const TArray<TSharedPtr<FJsonValue>>& A, const FLinearColor& D)
	{
		return A.Num() >= 3 ? FLinearColor(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()) : D;
	}
	// vitesses des clips de marche (passants.json), cm/s
	float VitesseClip(const FString& Nom)
	{
		if (Nom == TEXT("marche_lente")) return 85.f;
		if (Nom == TEXT("walk_neutral_02")) return 134.f;
		return 151.f;
	}
	const float SEUIL_COURSE = 235.f;

	USkeletalMeshComponent* Squelette(AActor* Hote, USkeletalMesh* M, UClass* Anim)
	{
		USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Hote, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetSkeletalMeshAsset(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		C->SetupAttachment(Hote->GetRootComponent());
		C->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
		C->RegisterComponent();
		if (Anim) { C->SetAnimInstanceClass(Anim); }
		return C;
	}
}

void FVCMonde::Vider(bool bDetruire)
{
	if (bDetruire)
	{
		for (auto& P : Acteurs)
		{
			if (AActor* X = P.Value->A.Get()) { X->Destroy(); }
		}
	}
	Acteurs.Reset();
}

void FVCMonde::Detruire(const FString& Id)
{
	if (FVCActeur* A = Trouver(Id))
	{
		if (AActor* X = A->A.Get()) { X->Destroy(); }
		Acteurs.Remove(Id);
	}
}

UObject* FVCMonde::Charger(const FString& Chemin)
{
	if (TStrongObjectPtr<UObject>* C = Charges.Find(Chemin)) { return C->Get(); }
	FString Complet = Chemin;
	if (!Complet.Contains(TEXT("."))) { Complet += TEXT(".") + FPaths::GetBaseFilename(Chemin); }
	UObject* O = StaticLoadObject(UObject::StaticClass(), nullptr, *Complet, nullptr, LOAD_NoWarn);
	if (!O) { UE_LOG(LogVCMonde, Warning, TEXT("absent : %s"), *Chemin); }
	Charges.Add(Chemin, TStrongObjectPtr<UObject>(O));
	return O;
}

void FVCMonde::Sol(FVector& P, const AActor* Sauf) const
{
	UWorld* W = Monde.Get();
	if (!W) { return; }
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCHistoireSol), true);
	for (const auto& K : Acteurs) { if (const AActor* X = K.Value->A.Get()) { Q.AddIgnoredActor(X); } }
	if (const APawn* Pion = UGameplayStatics::GetPlayerPawn(W, 0)) { Q.AddIgnoredActor(Pion); }
	if (Sauf) { Q.AddIgnoredActor(Sauf); }
	FHitResult H;
	if (W->LineTraceSingleByChannel(H, P + FVector(0, 0, 90), P - FVector(0, 0, 260), ECC_Visibility, Q)) { P.Z = H.ImpactPoint.Z; }
}

FVCActeur* FVCMonde::Creer(const FString& Id, const TSharedPtr<FJsonObject>& Def, const FVector& P, float Cap)
{
	UWorld* W = Monde.Get();
	if (!W || !Def.IsValid()) { return nullptr; }
	Detruire(Id);
	FActorSpawnParameters S;
	S.ObjectFlags |= RF_Transient;
	AActor* Hote = W->SpawnActor<AActor>(S);
	if (!Hote) { return nullptr; }
	USceneComponent* R = NewObject<USceneComponent>(Hote, TEXT("Racine"), RF_Transient);
	R->SetMobility(EComponentMobility::Movable);
	Hote->SetRootComponent(R);
	R->RegisterComponent();
	TSharedPtr<FVCActeur> A = MakeShared<FVCActeur>();
	A->Id = Id;
	A->Def = Def;
	A->A = Hote;
	A->Nom = VCCle::S(Def, TEXT("nom"));
	A->Sexe = VCCle::S(Def, TEXT("sexe"), TEXT("M"));
	A->P = P;
	A->Cap = A->CapVoulu = Cap;
	Hote->SetActorLocationAndRotation(P, FRotator(0, Cap, 0));
	Acteurs.Add(Id, A);
	const FString Genre = VCCle::S(Def, TEXT("genre"), TEXT("personne"));
	if (Genre == TEXT("personne")) { Personne(*A, Hote); }
	else if (Genre == TEXT("bete")) { Bete(*A, Hote); }
	else { Decor(*A, Hote); }
	Hote->Tags.Add(TEXT("vc_histoire"));
	Hote->Tags.Add(FName(*(TEXT("vc_qui=") + Id)));
	Hote->Tags.Add(FName(*(TEXT("vc_sexe=") + A->Sexe)));
	return A.Get();
}

void FVCMonde::Personne(FVCActeur& A, AActor* Hote)
{
	A.Genre = FVCActeur::EGenre::Personne;
	const FString Corps = VCCle::S(A.Def, TEXT("corps"), TEXT("Male_Adult_08"));
	USkeletalMesh* M = Cast<USkeletalMesh>(Charger(FString::Printf(TEXT("/Game/Passants/Personnages/%s/SKM_%s_v0"), *Corps, *Corps)));
	if (!M) { return; }
	USkeletalMeshComponent* C = Squelette(Hote, M, UVCGesteAnim::StaticClass());
	// M_Passant multiplie tenue et peau par neuf valeurs (haut, bas, teint)
	const TArray<TSharedPtr<FJsonValue>> T = VCCle::A(A.Def, TEXT("teinte"));
	for (int32 i = 0; i < 9; ++i) { C->SetCustomPrimitiveDataFloat(i, T.IsValidIndex(i) ? float(T[i]->AsNumber()) : 1.f); }
	const float Taille = VCCle::N(A.Def, TEXT("taille"), 1.f);
	if (Taille != 1.f) { C->SetRelativeScale3D(FVector(Taille)); }
	A.C = C;
	A.G = Cast<UVCGesteAnim>(C->GetAnimInstance());
	Animer(A, A.Repos, 0.f);
}

void FVCMonde::Bete(FVCActeur& A, AActor* Hote)
{
	A.Genre = FVCActeur::EGenre::Bete;
	A.Espece = VCCle::S(A.Def, TEXT("espece"), TEXT("labrador"));
	const FString E = A.Espece, Robe = VCCle::S(A.Def, TEXT("robe"), TEXT("noir"));
	USkeletalMesh* M = Cast<USkeletalMesh>(Charger(FString::Printf(TEXT("/Game/Animaux/%s/SK_%s"), *E, *E)));
	if (!M) { return; }
	USkeletalMeshComponent* C = Squelette(Hote, M, UVCAnimauxAnim::StaticClass());
	const TArray<FName> Slots = C->GetMaterialSlotNames();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FString Slot = Slots[i].ToString();
		FString Nom = E + TEXT("_") + Robe;
		if (Slot.EndsWith(TEXT("collier"))) { Nom = TEXT("collier_cuir"); }
		else if (Slot.EndsWith(TEXT("moustaches"))) { Nom = E + (Robe == TEXT("noir") || Robe == TEXT("gris") ? TEXT("_moustaches_noires") : TEXT("_moustaches_claires")); }
		if (UMaterialInterface* Mi = Cast<UMaterialInterface>(Charger(TEXT("/Game/Animaux/Materiaux/MI_") + Nom))) { C->SetMaterial(i, Mi); }
	}
	A.C = C;
	A.B = Cast<UVCAnimauxAnim>(C->GetAnimInstance());
	A.Repos = TEXT("debout");
	Animer(A, A.Repos, 0.f);
}

void FVCMonde::Decor(FVCActeur& A, AActor* Hote)
{
	// un décor est une liste de pièces, placées dans son repère (x devant, y à droite, z en haut)
	TArray<TSharedPtr<FJsonValue>> Pieces = VCCle::A(A.Def, TEXT("pieces"));
	if (!Pieces.Num()) { Pieces.Add(MakeShared<FJsonValueObject>(A.Def)); }
	for (const TSharedPtr<FJsonValue>& V : Pieces)
	{
		const TSharedPtr<FJsonObject> Q = V->AsObject();
		if (!Q.IsValid()) { continue; }
		const FVector P = Vec(VCCle::A(Q, TEXT("p")));
		const TArray<TSharedPtr<FJsonValue>> Ra = VCCle::A(Q, TEXT("rot"));     // tangage, lacet, roulis
		const FRotator Rot = Ra.Num() >= 3 ? FRotator(Ra[0]->AsNumber(), Ra[1]->AsNumber(), Ra[2]->AsNumber()) : FRotator::ZeroRotator;
		const FString Forme = VCCle::S(Q, TEXT("forme")), Mesh = VCCle::S(Q, TEXT("mesh")), Texte = VCCle::S(Q, TEXT("texte"));
		if (!Texte.IsEmpty())
		{
			UTextRenderComponent* T = NewObject<UTextRenderComponent>(Hote, NAME_None, RF_Transient);
			T->SetupAttachment(Hote->GetRootComponent());
			T->RegisterComponent();
			T->SetText(FText::FromString(Texte));
			T->SetWorldSize(VCCle::N(Q, TEXT("corps_lettres"), 14.f));
			T->SetHorizontalAlignment(EHTA_Center);
			T->SetVerticalAlignment(EVRTA_TextCenter);
			T->SetTextRenderColor(Couleur(VCCle::A(Q, TEXT("couleur")), FLinearColor(0.9f, 0.75f, 0.4f)).ToFColor(true));
			T->SetRelativeLocationAndRotation(P, Rot);
			continue;
		}
		if (VCCle::S(Q, TEXT("genre_piece")) == TEXT("lampe"))
		{
			// « cone » : projecteur (demi-angle en degrés, orienté par « rot ») ; « ombres » ; « vacille » 0..1
			const float Cone = VCCle::N(Q, TEXT("cone"), 0.f);
			UPointLightComponent* L = Cone > 0.f ? NewObject<USpotLightComponent>(Hote, NAME_None, RF_Transient) : NewObject<UPointLightComponent>(Hote, NAME_None, RF_Transient);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(Hote->GetRootComponent());
			L->RegisterComponent();
			if (USpotLightComponent* Sp = Cast<USpotLightComponent>(L)) { Sp->SetOuterConeAngle(Cone); Sp->SetInnerConeAngle(Cone * 0.6f); Sp->SetRelativeRotation(Rot); }
			L->SetIntensityUnits(ELightUnits::Candelas);
			L->SetIntensity(VCCle::N(Q, TEXT("candelas"), 12.f));
			L->SetLightColor(Couleur(VCCle::A(Q, TEXT("couleur")), FLinearColor(1.f, 0.68f, 0.35f)));
			L->SetAttenuationRadius(VCCle::N(Q, TEXT("rayon"), 450.f));
			L->SetCastShadows(VCCle::B(Q, TEXT("ombres")));
			L->SetRelativeLocation(P);
			if (const float Va = VCCle::N(Q, TEXT("vacille"), 0.f); Va > 0.f) { Vacillantes.Add({ L, L->Intensity, FMath::Clamp(Va, 0.f, 1.f) }); }
			continue;
		}
		const FString Chemin = !Mesh.IsEmpty() ? Mesh : FString::Printf(TEXT("/Engine/BasicShapes/%s"), Forme.IsEmpty() ? TEXT("Cube") : *Forme);
		UStaticMesh* M = Cast<UStaticMesh>(Charger(Chemin));
		if (!M) { continue; }
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Hote, NAME_None, RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetupAttachment(Hote->GetRootComponent());
		C->RegisterComponent();
		if (VCCle::B(Q, TEXT("collision")) || VCCle::B(A.Def, TEXT("collision"))) { C->SetCollisionProfileName(TEXT("BlockAll")); A.bBloque = true; }
		FVector Ech(VCCle::N(Q, TEXT("echelle"), 1.f));
		if (Mesh.IsEmpty()) { Ech = Vec(VCCle::A(Q, TEXT("taille")), FVector(10)) / 100.0; }
		FRotator Ro = Rot;
		FVector Pos = P;
		if (VCCle::S(Q, TEXT("pose")) == TEXT("a_plat"))
		{
			// objet modelé autour d'un os : on le couche (petite dimension en haut, grande dimension selon x) et on le recentre
			const FBoxSphereBounds B = M->GetBounds();
			const FVector E = B.BoxExtent;
			const int32 Haut = E.X <= E.Y && E.X <= E.Z ? 0 : (E.Y <= E.Z ? 1 : 2);
			const int32 Long = E.X >= E.Y && E.X >= E.Z ? 0 : (E.Y >= E.Z ? 1 : 2);
			const FVector Ax[3] = { FVector(1, 0, 0), FVector(0, 1, 0), FVector(0, 0, 1) };
			const FQuat Base = FRotationMatrix::MakeFromXZ(Ax[Long], Ax[Haut]).ToQuat().Inverse();
			const FQuat Tot = Rot.Quaternion() * Base;
			Ro = Tot.Rotator();
			Pos = P - Tot.RotateVector(B.Origin * Ech);
		}
		C->SetRelativeScale3D(Ech);
		C->SetRelativeLocationAndRotation(Pos, Ro);
		C->SetCastShadow(C->Bounds.SphereRadius > 6.f);
		const TArray<TSharedPtr<FJsonValue>> Col = VCCle::A(Q, TEXT("couleur"));
		if (Col.Num() >= 3)
		{
			if (UMaterialInterface* Base = Cast<UMaterialInterface>(Charger(TEXT("/Engine/BasicShapes/BasicShapeMaterial"))))
			{
				UMaterialInstanceDynamic* Mi = UMaterialInstanceDynamic::Create(Base, C);
				Mi->SetVectorParameterValue(TEXT("Color"), Couleur(Col, FLinearColor::White));
				C->SetMaterial(0, Mi);
			}
		}
	}
}

UAnimSequence* FVCMonde::Clip(const FVCActeur& A, const FString& Nom)
{
	if (A.Genre == FVCActeur::EGenre::Bete)
	{
		return Cast<UAnimSequence>(Charger(FString::Printf(TEXT("/Game/Animaux/%s/A_%s_%s"), *A.Espece, *A.Espece, *Nom)));
	}
	return Cast<UAnimSequence>(Charger(FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s"), *A.Sexe, *A.Sexe, *Nom)));
}

void FVCMonde::Animer(FVCActeur& A, const FString& Nom, float Fondu, float Cadence)
{
	if (A.bDialogue) { return; }
	if (A.Genre == FVCActeur::EGenre::Bete)
	{
		if (!A.B.IsValid()) { return; }
		A.B->Cadence = Cadence;
		if (A.Clip == Nom) { return; }
		const bool bBoucle = !Nom.EndsWith(TEXT("_debout")) && !Nom.EndsWith(TEXT("_assis"));
		if (UAnimSequence* S = Clip(A, Nom))
		{
			A.B->Joue(S, Fondu, Cadence, bBoucle, bBoucle ? -1.f : 0.f);
			A.Clip = Nom;
		}
		return;
	}
	if (!A.G.IsValid()) { return; }
	A.G->V1 = Cadence;
	if (A.Clip == Nom) { return; }
	if (UAnimSequence* S = Clip(A, Nom))
	{
		// les attentes partent d'un instant différent pour chacun
		const float Debut = !Nom.StartsWith(TEXT("joue")) && S->GetPlayLength() > 2.f ? FMath::Fmod((GetTypeHash(A.Id) % 1000) * 0.037f, S->GetPlayLength()) : 0.f;
		A.G->Jouer(S, Fondu, Cadence, Debut);
		A.Clip = Nom;
	}
}

void FVCMonde::Geste(FVCActeur& A, const FString& Nom, float Duree)
{
	A.Geste = Nom;
	A.GesteReste = Duree;
}

void FVCMonde::Placer(FVCActeur& A, const FVector& P, float Cap)
{
	A.P = P;
	A.Cap = A.CapVoulu = Cap;
	Halte(A);
	if (AActor* X = A.A.Get()) { X->SetActorLocationAndRotation(P, FRotator(0, Cap, 0)); }
}

void FVCMonde::Marcher(FVCActeur& A, const TArray<FVector>& Points, float Vitesse)
{
	A.Chemin = Points;
	A.IChemin = 0;
	A.VitesseVoulue = Vitesse;
	A.bArrive = Points.Num() == 0;
	A.GesteReste = 0.f;
}

void FVCMonde::Halte(FVCActeur& A)
{
	A.Chemin.Reset();
	A.IChemin = 0;
	A.Vitesse = A.VitesseVoulue = 0.f;
	A.bArrive = true;
}

void FVCMonde::Tenir(FVCActeur& O, USkeletalMeshComponent* Qui, const FName& Os, const FVector& Decale, const FRotator& Rot)
{
	AActor* X = O.A.Get();
	if (!X) { return; }
	if (!Qui) { X->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform); O.Porteur.Reset(); return; }
	X->AttachToComponent(Qui, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Os);
	X->SetActorRelativeLocation(Decale);
	X->SetActorRelativeRotation(Rot);
}

bool FVCMonde::Course(FVCActeur& A, float Dt)
{
	const bool bCourt = A.Genre == FVCActeur::EGenre::Personne && !A.bArrive && A.VitesseVoulue > SEUIL_COURSE && A.Vitesse > SEUIL_COURSE - 60.f;
	A.PoidsCourse = FMath::FInterpConstantTo(A.PoidsCourse, bCourt ? 1.f : 0.f, Dt, 3.f);
	if (A.PoidsCourse <= 0.001f && !A.Source.IsValid()) { return false; }
	if (!A.Source.IsValid())
	{
		USkeletalMesh* M = Cast<USkeletalMesh>(Charger(TEXT("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin")));
		AActor* X = A.A.Get();
		if (!M || !X) { return false; }
		USkeletalMeshComponent* C = Squelette(X, M, UVCGesteAnim::StaticClass());
		C->SetVisibility(false);
		C->SetHiddenInGame(true);
		A.Source = C;
		A.SourceAnim = Cast<UVCGesteAnim>(C->GetAnimInstance());
		if (A.SourceAnim.IsValid())
		{
			A.SourceAnim->Jouer(Cast<UAnimSequence>(Charger(TEXT("/Game/Characters/UEFN_Mannequin/Animations/Run/M_Relaxed_Run_Loop_F"))), 0.f);
		}
	}
	if (!A.SourceAnim.IsValid() || !A.G.IsValid()) { return false; }
	A.SourceAnim->V1 = FMath::Clamp(A.Vitesse / 375.f, 0.75f, 1.35f);
	A.SourceAnim->Avancer(Dt);
	A.G->Reporter(A.Source.Get(), A.PoidsCourse);
	return A.PoidsCourse > 0.5f;
}

void FVCMonde::Avancer(FVCActeur& A, float Dt)
{
	const bool bBete = A.Genre == FVCActeur::EGenre::Bete;
	if (!A.bArrive && A.Chemin.IsValidIndex(A.IChemin))
	{
		A.Vitesse = FMath::FInterpConstantTo(A.Vitesse, A.VitesseVoulue, Dt, A.VitesseVoulue > 250.f ? 420.f : 190.f);
		float Reste = A.Vitesse * Dt;
		FVector Dir = FVector::ZeroVector;
		while (Reste > 0.f && A.Chemin.IsValidIndex(A.IChemin))
		{
			const FVector D = (A.Chemin[A.IChemin] - A.P) * FVector(1, 1, 0);
			const float L = D.Size();
			if (L <= Reste) { A.P.X = A.Chemin[A.IChemin].X; A.P.Y = A.Chemin[A.IChemin].Y; Reste -= L; ++A.IChemin; if (L > 1.f) { Dir = D / L; } }
			else { Dir = D / L; A.P += Dir * Reste; Reste = 0.f; }
		}
		if (!A.Chemin.IsValidIndex(A.IChemin)) { A.bArrive = true; }
		if (!Dir.IsNearlyZero()) { A.CapVoulu = Dir.Rotation().Yaw; }
		FVector S = A.P;
		Sol(S);
		// jamais de saut sur un meuble ou une voiture : on ne suit que les petites différences
		if (FMath::Abs(S.Z - A.P.Z) < 45.f) { A.P.Z = FMath::FInterpTo(A.P.Z, S.Z, Dt, 12.f); }
	}
	else
	{
		A.Vitesse = FMath::FInterpConstantTo(A.Vitesse, 0.f, Dt, 320.f);
	}
	A.Cap = FMath::FixedTurn(A.Cap, A.CapVoulu, (A.bArrive ? 140.f : 320.f) * Dt);
	if (AActor* X = A.A.Get()) { X->SetActorLocationAndRotation(A.P, FRotator(0, A.Cap, 0)); }
	const bool bMarche = !A.bArrive && A.VitesseVoulue > 5.f;
	if (bBete)
	{
		if (bMarche)
		{
			if (A.VitesseVoulue > 180.f) { Animer(A, TEXT("trot"), 0.25f, A.Vitesse / 220.f); }
			else { Animer(A, TEXT("marche"), 0.25f, FMath::Max(A.Vitesse, 40.f) / 112.f); }
		}
		else { Animer(A, A.GesteReste > 0.f ? A.Geste : A.Repos, 0.35f); }
		return;
	}
	if (Course(A, Dt)) { Animer(A, TEXT("walk_fast_01"), 0.2f); }
	else if (bMarche)
	{
		const FString N = A.VitesseVoulue <= 100.f ? TEXT("marche_lente") : (A.VitesseVoulue <= 165.f ? TEXT("walk_neutral_02") : TEXT("walk_fast_01"));
		Animer(A, N, 0.3f, FMath::Clamp(A.Vitesse / VitesseClip(N), 0.55f, 1.65f));
	}
	else
	{
		Animer(A, A.GesteReste > 0.f ? A.Geste : A.Repos, 0.45f);
	}
}

void FVCMonde::Regard(FVCActeur& A, float Dt, const FVector& Joueur)
{
	USkeletalMeshComponent* C = A.C.Get();
	if (!C) { return; }
	FVector Cible = FVector::ZeroVector;
	bool bRegarde = false;
	if (A.Regarde == TEXT("joueur")) { Cible = Joueur; bRegarde = FVector::Dist2D(Joueur, A.P) < 1400.f; }
	else if (!A.Regarde.IsEmpty())
	{
		if (FVCActeur* B = Trouver(A.Regarde))
		{
			Cible = B->C.IsValid() && B->C->GetBoneIndex(TEXT("Bip01-Head")) != INDEX_NONE ? B->C->GetBoneLocation(TEXT("Bip01-Head")) : B->P + FVector(0, 0, 50);
			bRegarde = true;
		}
	}
	if (bRegarde)
	{
		// seulement devant soi (le corps se tourne à part)
		const FVector D = (Cible - A.P).GetSafeNormal2D();
		bRegarde = FVector::DotProduct(D, FRotator(0, A.Cap, 0).Vector()) > -0.2f;
	}
	if (A.Genre == FVCActeur::EGenre::Bete)
	{
		if (!A.B.IsValid()) { return; }
		float L = 0.f, T = 0.f;
		if (bRegarde)
		{
			const FVector Rel = FRotator(0, A.Cap, 0).UnrotateVector(Cible - (A.P + FVector(0, 0, 45)));
			L = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Rel.Y, Rel.X)), -60.f, 60.f);
			T = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Rel.Z, FVector2D(Rel.X, Rel.Y).Size())), -30.f, 45.f);
		}
		A.B->Lacet = FMath::FInterpTo(A.B->Lacet, L, Dt, 4.f);
		A.B->Tangage = FMath::FInterpTo(A.B->Tangage, T, Dt, 4.f);
		return;
	}
	if (!A.G.IsValid()) { return; }
	FVCGeste& G = A.G->G;
	if (bRegarde)
	{
		const FVector Loc = C->GetComponentTransform().InverseTransformPosition(Cible);
		G.Regard = G.PoidsRegard < 0.02f ? Loc : FMath::VInterpTo(G.Regard, Loc, Dt, 6.f);
	}
	G.PoidsRegard = FMath::FInterpTo(G.PoidsRegard, bRegarde ? 0.85f : 0.f, Dt, 3.f);
	G.Descente = FMath::FInterpTo(G.Descente, A.Descente, Dt, 4.f);
	G.Penche = FMath::FInterpTo(G.Penche, A.Penche, Dt, 4.f);
}

void FVCMonde::Dialogue(FVCActeur& A, bool bOui)
{
	USkeletalMeshComponent* C = A.C.Get();
	if (!C || A.Genre != FVCActeur::EGenre::Personne || A.bDialogue == bOui) { return; }
	A.bDialogue = bOui;
	const FString Courant = A.Clip.IsEmpty() ? A.Repos : A.Clip;
	if (bOui)
	{
		Halte(A);
		A.Source.IsValid() ? A.Source->DestroyComponent() : void();
		A.Source.Reset();
		A.SourceAnim.Reset();
		A.PoidsCourse = 0.f;
		if (UAnimSequence* S = Clip(A, Courant)) { C->PlayAnimation(S, true); }
		A.G.Reset();
	}
	else
	{
		C->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		C->SetAnimInstanceClass(UVCGesteAnim::StaticClass());
		A.G = Cast<UVCGesteAnim>(C->GetAnimInstance());
		A.Clip.Reset();
		if (AActor* X = A.A.Get()) { A.Cap = A.CapVoulu = X->GetActorRotation().Yaw; }
		Animer(A, A.Repos, 0.f);
	}
}

void FVCMonde::Tick(float Dt, const FVector& Joueur)
{
	// lampes qui vacillent : bougie, néon qui lâche
	Horloge += Dt;
	for (int32 i = Vacillantes.Num() - 1; i >= 0; --i)
	{
		const FVacille& V = Vacillantes[i];
		if (!V.L.IsValid()) { Vacillantes.RemoveAtSwap(i); continue; }
		const float B = 0.5f + 0.5f * FMath::PerlinNoise1D(Horloge * 7.f + i * 13.7f) - 1.4f * FMath::Max(0.f, FMath::PerlinNoise1D(Horloge * 2.3f + i * 5.1f) - 0.35f);
		V.L->SetIntensity(V.Base * FMath::Max(0.02f, 1.f - V.Force + V.Force * 2.f * B));
	}
	for (auto& P : Acteurs)
	{
		FVCActeur& A = *P.Value;
		if (A.Genre == FVCActeur::EGenre::Decor)
		{
			// une lueur ou un objet qui flotte : il suit son chemin tout droit, à sa hauteur, en se balançant
			if (!A.bArrive && A.Chemin.IsValidIndex(A.IChemin))
			{
				const FVector D = A.Chemin[A.IChemin] - A.P;
				const float L = D.Size(), Pas = A.VitesseVoulue * Dt;
				if (L <= Pas) { A.P = A.Chemin[A.IChemin]; ++A.IChemin; }
				else { A.P += D / L * Pas; }
				A.Vitesse = A.VitesseVoulue;
				if (!A.Chemin.IsValidIndex(A.IChemin)) { A.bArrive = true; }
			}
			// « secoue » : la bête se débat, roule et donne des coups de tête tant qu'elle avance
			if (AActor* X = A.A.Get(); X && A.Secousse > 0.f)
			{
				A.Temps += Dt;
				const float S = A.bArrive ? 0.f : A.Secousse, T = A.Temps;
				X->SetActorRotation(FRotator(0.3f * S * FMath::Sin(T * 9.3f), A.Cap + S * FMath::Sin(T * 6.1f), 1.6f * S * FMath::Sin(T * 3.4f)));
				if (A.bArrive) { A.Secousse = 0.f; }
			}
			const float Balance = VCCle::N(A.Def, TEXT("balance"), 0.f);
			if (AActor* X = A.A.Get(); X && A.Porteur.IsEmpty() && !A.bBord)
			{
				if (Balance > 0.f || !A.bArrive)
				{
					A.Temps += Dt;
					X->SetActorLocation(A.P + FVector(0, 0, Balance * FMath::Sin(A.Temps * 2.1f)));
				}
			}
			continue;
		}
		A.GesteReste = FMath::Max(0.f, A.GesteReste - Dt);
		if (A.bDialogue) { continue; }
		Avancer(A, Dt);
		Regard(A, Dt, Joueur);
		if (A.G.IsValid()) { A.G->Avancer(Dt); }
	}
}
