// Voir VCObjets.h.
#include "VCObjets.h"
#include "VCBayouRepere.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"
#include "VCBras.h"
#include "VCBayou.h"
#include "VCGenerique.h"
#include "VCGesteAnim.h"
#include "VCInteractionSousSysteme.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCObjets, Log, All);

static TAutoConsoleVariable<int32> CVarObjets(TEXT("vc.objets"), 1, TEXT("Objets à saisir du village (0 : retirés)."));
static TAutoConsoleVariable<int32> CVarBras(TEXT("vc.bras"), 1, TEXT("Bras de Camille résolus par le nœud VCBras d'ABP_Camille (0 : ancien réglage, TwoBoneIK)."));

namespace
{
	const TCHAR* JEU = TEXT("/Game/Modeles/Secteur");

	FVector Ue(const FVector& P) { return VCBayouRepere::Ue(P); }
	/** Point du repère des fiches (x devant, y à gauche, z haut, mètres) vers le repère du maillage (cm). */
	FVector Mm(const TArray<TSharedPtr<FJsonValue>>& A) { return A.Num() > 2 ? FVector(A[0]->AsNumber(), -A[1]->AsNumber(), A[2]->AsNumber()) * 100.0 : FVector::ZeroVector; }

	TSharedPtr<FJsonObject> Lire(const FString& Nom, const TCHAR* Repli)
	{
		FString T;
		if (!FFileHelper::LoadFileToString(T, *(FPaths::ProjectDir() / TEXT("Data") / TEXT("bayou") / Nom))
			&& !(Repli && FFileHelper::LoadFileToString(T, *(FPaths::ProjectDir() / Repli / FPaths::GetCleanFilename(Nom))))) return nullptr;
		TSharedPtr<FJsonObject> O;
		FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O);
		return O;
	}

	FString Texte(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, const TCHAR* Defaut = TEXT(""))
	{
		FString S;
		return O.IsValid() && O->TryGetStringField(Cle, S) ? S : FString(Defaut);
	}
	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, double Defaut)
	{
		double N;
		return O.IsValid() && O->TryGetNumberField(Cle, N) ? N : Defaut;
	}
	/** Rotation d'un os au repos, par rapport à son parent. */
	FQuat ReposLocal(const USkeletalMeshComponent* S, const FName Os)
	{
		const FReferenceSkeleton& R = S->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 I = R.FindBoneIndex(Os);
		return I == INDEX_NONE ? FQuat::Identity : R.GetRefBonePose()[I].GetRotation();
	}
	/** Place d'un os au repos, repère du composant. */
	FVector ReposComposant(const USkeletalMeshComponent* S, const FName Os)
	{
		const FReferenceSkeleton& R = S->GetSkeletalMeshAsset()->GetRefSkeleton();
		FTransform T = FTransform::Identity;
		for (int32 I = R.FindBoneIndex(Os); I != INDEX_NONE; I = R.GetParentIndex(I)) T = T * R.GetRefBonePose()[I];
		return T.GetLocation();
	}
	bool Couple(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, FVector& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (!O.IsValid() || !O->TryGetArrayField(Cle, A) || A->Num() < 2) return false;
		Out = FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), A->Num() > 2 ? (*A)[2]->AsNumber() : 0.0);
		return true;
	}
}

bool UVCObjetsSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !FParse::Param(FCommandLine::Get(), TEXT("VCObjetsNon"));
}

void UVCObjetsSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (!VCBayouRepere::Ici(&W)) { bActif = false; return; }
	bMoi = true;
	if (FParse::Value(FCommandLine::Get(), TEXT("VCObjetsEssai="), Dossier))
	{
		FString Fichier = FPaths::ProjectDir() / TEXT("Data/bayou/objets_vues.json"), T, Seules;
		FParse::Value(FCommandLine::Get(), TEXT("VCObjetsVues="), Fichier);
		TSharedPtr<FJsonObject> O;
		if (FFileHelper::LoadFileToString(T, *Fichier) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O) && O.IsValid())
		{
			FParse::Value(FCommandLine::Get(), TEXT("VCObjetsSeules="), Seules, false);
			TArray<FString> Motifs;
			Seules.ParseIntoArray(Motifs, TEXT(","));
			for (const TSharedPtr<FJsonValue>& V : O->GetArrayField(TEXT("vues")))
			{
				const FString Nom = Texte(V->AsObject(), TEXT("nom"));
				if (Motifs.Num() && !Motifs.ContainsByPredicate([&Nom](const FString& M) { return Nom.MatchesWildcard(M); })) continue;
				Vues.Add(V->AsObject());
			}
		}
	}
	UVCInteractionSousSysteme::PriseExterne() = [](UWorld* M)
	{
		UVCObjetsSousSysteme* S = M ? M->GetSubsystem<UVCObjetsSousSysteme>() : nullptr;
		return S && S->Action(false);
	};
	UVCInteractionSousSysteme::RetientExterne() = [](UWorld* M)
	{
		UVCObjetsSousSysteme* S = M ? M->GetSubsystem<UVCObjetsSousSysteme>() : nullptr;
		return S && !S->Invite().IsEmpty();
	};
}

void UVCObjetsSousSysteme::Deinitialize()
{
	if (bMoi)
	{
		UVCInteractionSousSysteme::PriseExterne() = nullptr;
		UVCInteractionSousSysteme::RetientExterne() = nullptr;
	}
	Super::Deinitialize();
}

ACharacter* UVCObjetsSousSysteme::Camille() const
{
	const APlayerController* PC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	return PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
}

double UVCObjetsSousSysteme::Sol(double X, double Y) const
{
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCObjets), true);
	if (Porteur) Q.AddIgnoredActor(Porteur);
	for (const FVCObjet& O : Objets) if (O.Acteur.IsValid()) Q.AddIgnoredActor(O.Acteur.Get());
	if (const ACharacter* C = Camille()) Q.AddIgnoredActor(C);
	FHitResult H;
	const FVector A = Ue(FVector(X, Y, 2.6));
	if (GetWorld()->LineTraceSingleByObjectType(H, A, A - FVector(0, 0, 600), FCollisionObjectQueryParams(ECC_WorldStatic), Q)) return VCBayouRepere::Plan(H.ImpactPoint).Z;
	const UVCBayouSousSysteme* B = GetWorld()->GetSubsystem<UVCBayouSousSysteme>();
	return B ? B->Sol(X, Y) : 0.0;
}

const FVCCatalogue* UVCObjetsSousSysteme::Cat(const FVCObjet& O) const { return Catalogue.Find(O.Id); }

bool UVCObjetsSousSysteme::Charger()
{
	const TSharedPtr<FJsonObject> Sect = Lire(TEXT("objets/secteur_bayou.json"), TEXT("../../data/modeles"));
	const TSharedPtr<FJsonObject> Gest = Lire(TEXT("objets/gestes_secteur.json"), TEXT("../../data/modeles"));
	const TSharedPtr<FJsonObject> Plac = Lire(TEXT("objets.json"), nullptr);
	USkeletalMesh* Perso = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%s/Personnage/SK_Female_Adult_01"), JEU), nullptr, LOAD_NoWarn);
	if (!Sect || !Gest || !Plac || !Perso)
	{
		UE_LOG(LogVCObjets, Warning, TEXT("objets du secteur absents (catalogue %d, gestes %d, placement %d, personnage %d) : unreal/scripts/modeles.py"),
			Sect.IsValid(), Gest.IsValid(), Plac.IsValid(), Perso != nullptr);
		return false;
	}
	for (const auto& Kv : Sect->GetObjectField(TEXT("objets"))->Values)
	{
		const TSharedPtr<FJsonObject> O = Kv.Value->AsObject();
		FVCCatalogue C;
		C.Id = FString(*Kv.Key);
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (O->TryGetArrayField(TEXT("origine_glb_dans_sm_m"), A)) C.Origine = Mm(*A);
		for (const auto& P : O->GetObjectField(TEXT("tenue"))->GetObjectField(TEXT("prises"))->Values)
		{
			// les prises sont dans le repère du geste (origine main droite) : ramenées dans celui du maillage
			const TSharedPtr<FJsonObject> Pr = P.Value->AsObject();
			if (Pr->TryGetArrayField(TEXT("m"), A)) C.Prises.Add(FString(*P.Key), Mm(*A) + C.Origine);
		}
		for (const auto& P : O->GetObjectField(TEXT("fbx"))->Values)
		{
			const TSharedPtr<FJsonObject> F = P.Value->AsObject();
			C.Fichiers.Add(FString(*P.Key), FPaths::GetBaseFilename(F->GetStringField(TEXT("fichier"))));
			if (F->TryGetArrayField(TEXT("position_m"), A)) C.Pivots.Add(FString(*P.Key), Mm(*A));
		}
		const TArray<TSharedPtr<FJsonValue>>* Os = nullptr;
		if (O->TryGetArrayField(TEXT("os"), Os))
			for (const TSharedPtr<FJsonValue>& V : *Os)
			{
				FString Nom, Parent;
				if (V->AsObject()->TryGetStringField(TEXT("nom"), Nom) && V->AsObject()->TryGetStringField(TEXT("parent"), Parent) && Parent != TEXT("corps")) C.Parents.Add(Nom, Parent);
			}
		const TSharedPtr<FJsonObject>* An = nullptr;
		if (O->TryGetObjectField(TEXT("animations"), An))
		{
			for (const auto& P : (*An)->Values)
			{
				const TSharedPtr<FJsonObject> J = P.Value->AsObject();
				FVCAnimObj Anim;
				Anim.Duree = Nombre(J, TEXT("duree_s"), 1.0);
				Anim.Images = FMath::Max(1, int32(Nombre(J, TEXT("images"), 30)));
				for (const TSharedPtr<FJsonValue>& V : J->GetArrayField(TEXT("pistes")))
				{
					const TSharedPtr<FJsonObject> Pi = V->AsObject();
					FVCPisteObj Q;
					Q.Os = Pi->GetStringField(TEXT("os"));
					Q.bRotation = Pi->GetStringField(TEXT("type")) == TEXT("rotation");
					const FString Axe = Pi->GetStringField(TEXT("axe"));
					Q.Axe = Axe == TEXT("x") ? 0 : (Axe == TEXT("y") ? 1 : 2);
					for (const TSharedPtr<FJsonValue>& K : Pi->GetArrayField(TEXT("cles"))) Q.Cles.Emplace(K->AsArray()[0]->AsNumber(), K->AsArray()[1]->AsNumber());
					Anim.Pistes.Add(MoveTemp(Q));
				}
				C.Anims.Add(FString(*P.Key), MoveTemp(Anim));
			}
		}
		const TArray<TSharedPtr<FJsonValue>>* Liste = nullptr;
		if (Gest->GetObjectField(TEXT("objets"))->TryGetArrayField(C.Id, Liste))
		{
			for (const TSharedPtr<FJsonValue>& V : *Liste)
			{
				const TSharedPtr<FJsonObject> J = V->AsObject();
				FVCGesteObj G;
				G.Id = J->GetStringField(TEXT("id"));
				G.Duree = Nombre(J, TEXT("duree_s"), 1.0);
				J->TryGetBoolField(TEXT("boucle"), G.bBoucle);
				const TArray<TSharedPtr<FJsonValue>>* X = nullptr;
				const TSharedPtr<FJsonObject>* AO = nullptr;
				if (J->TryGetObjectField(TEXT("animation_objet"), AO)) { G.AnimObj = (*AO)->GetStringField(TEXT("nom")); G.DebutAnim = Nombre(*AO, TEXT("depart_s"), 0.0); }
				if (J->TryGetArrayField(TEXT("evenements"), X))
					for (const TSharedPtr<FJsonValue>& E : *X) G.Ev.Emplace(E->AsArray()[0]->AsNumber(), E->AsArray()[1]->AsString());
				UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s/%s/Gestes/%s"), JEU, *C.Id, *G.Id), nullptr, LOAD_NoWarn);
				if (!S) { UE_LOG(LogVCObjets, Warning, TEXT("geste absent : %s %s"), *C.Id, *G.Id); continue; }
				Gardees.Add(S);
				G.Seq = S;
				C.Gestes.Add(G.Id, MoveTemp(G));
			}
		}
		Catalogue.Add(C.Id, MoveTemp(C));
	}
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	Porteur = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
	Source = NewObject<USkeletalMeshComponent>(Porteur, TEXT("VC_GestesSource"));
	Source->SetSkeletalMeshAsset(Perso);
	Source->SetupAttachment(Porteur->GetRootComponent());
	Source->SetHiddenInGame(true);
	Source->SetCastShadow(false);
	Source->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Source->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Source->bEnableUpdateRateOptimizations = false;
	Source->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	Source->RegisterComponent();
	Porteur->AddInstanceComponent(Source);
	// os « objet » au repos, dans le repère du composant
	const FReferenceSkeleton& R = Perso->GetRefSkeleton();
	int32 I = R.FindBoneIndex(TEXT("objet"));
	if (I == INDEX_NONE) { UE_LOG(LogVCObjets, Warning, TEXT("pas d'os « objet » sur le personnage des gestes")); return false; }
	RefObjet = FTransform::Identity;
	for (; I != INDEX_NONE; I = R.GetParentIndex(I)) RefObjet = RefObjet * R.GetRefBonePose()[I];

	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (Plac->TryGetArrayField(TEXT("objets"), L))
	{
		for (const TSharedPtr<FJsonValue>& V : *L)
		{
			FVCObjet O;
			if (Creer(O, V->AsObject())) Objets.Add(MoveTemp(O));
		}
	}
	UE_LOG(LogVCObjets, Display, TEXT("%d objets posés, %d au catalogue"), Objets.Num(), Catalogue.Num());
	return Objets.Num() > 0;
}

bool UVCObjetsSousSysteme::Creer(FVCObjet& O, const TSharedPtr<FJsonObject>& R)
{
	O.Regle = R;
	O.Nom = Texte(R, TEXT("nom"));
	O.Id = Texte(R, TEXT("objet"));
	O.Libelle = Texte(R, TEXT("libelle"), *O.Nom);
	O.Genre = Texte(R, TEXT("genre"), TEXT("decor"));
	FVector P;
	if (!Couple(R, TEXT("pos"), P)) return false;
	const float Cap = Nombre(R, TEXT("cap"), 0.0);
	FString Maillage = Texte(R, TEXT("maillage"));
	const FVCCatalogue* C = Catalogue.Find(O.Id);
	if (!C && Maillage.IsEmpty()) { UE_LOG(LogVCObjets, Warning, TEXT("objet inconnu : %s"), *O.Id); return false; }
	double Z;
	FVector Ou = P;
	Couple(R, TEXT("sol"), Ou);                             // « sol » : hauteur prise ailleurs (les pièces d'un même ensemble)
	if (!R->TryGetNumberField(TEXT("z"), Z)) Z = Sol(Ou.X, Ou.Y);
	bool bFlotte = false;
	if (R->TryGetBoolField(TEXT("flotte"), bFlotte) && bFlotte) Z = FMath::Max(Z, -0.08);
	Z += Nombre(R, TEXT("dz"), 0.0);
	const FRotator Rot(Nombre(R, TEXT("tangage"), 0.0), -Cap, Nombre(R, TEXT("roulis"), 0.0));
	O.Place = FTransform(Rot, Ue(FVector(P.X, P.Y, Z)), FVector(Nombre(R, TEXT("echelle_x"), 1.0), Nombre(R, TEXT("echelle_y"), 1.0), Nombre(R, TEXT("echelle_z"), 1.0)));
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	AVCBayouPorteur* A = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
	O.Acteur = A;
	auto Piece = [A](USceneComponent* Parent, UStaticMesh* M, const FName& Nom)
	{
		UStaticMeshComponent* S = NewObject<UStaticMeshComponent>(A, Nom);
		S->SetMobility(EComponentMobility::Movable);
		S->SetStaticMesh(M);
		S->SetupAttachment(Parent);
		S->SetCollisionProfileName(TEXT("BlockAll"));
		S->RegisterComponent();
		A->AddInstanceComponent(S);
		return S;
	};
	USceneComponent* Racine = NewObject<USceneComponent>(A, TEXT("Objet"));
	Racine->SetMobility(EComponentMobility::Movable);
	Racine->SetupAttachment(A->GetRootComponent());
	Racine->RegisterComponent();
	A->AddInstanceComponent(Racine);
	O.Racine = Racine;
	if (!Maillage.IsEmpty())
	{
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *Maillage, nullptr, LOAD_NoWarn);
		if (!M) { UE_LOG(LogVCObjets, Warning, TEXT("maillage absent : %s"), *Maillage); A->Destroy(); return false; }
		O.Parties.Add(TEXT("corps"), Piece(Racine, M, TEXT("corps")));
	}
	else
	{
		for (const auto& F : C->Fichiers)
		{
			UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s/%s/%s"), JEU, *C->Id, *F.Value), nullptr, LOAD_NoWarn);
			if (!M) { UE_LOG(LogVCObjets, Warning, TEXT("maillage absent : %s"), *F.Value); continue; }
			UStaticMeshComponent* S = Piece(Racine, M, FName(*F.Key));
			S->SetRelativeLocation(C->Pivots.FindRef(F.Key));
			O.Parties.Add(F.Key, S);
		}
		// une partie portée par une autre (le loquet sur le vantail) la suit
		for (const auto& Lien : C->Parents)
			if (UStaticMeshComponent* E = O.Parties.FindRef(Lien.Key).Get())
				if (UStaticMeshComponent* M = O.Parties.FindRef(Lien.Value).Get())
				{
					E->AttachToComponent(M, FAttachmentTransformRules::KeepRelativeTransform);
					E->SetRelativeLocation(C->Pivots.FindRef(Lien.Key) - C->Pivots.FindRef(Lien.Value));
				}
	}
	Racine->SetWorldTransform(O.Place);
	if (O.Id == TEXT("secteur_lanterne"))
	{
		UPointLightComponent* La = NewObject<UPointLightComponent>(A, TEXT("Flamme"));
		La->SetMobility(EComponentMobility::Movable);
		La->SetupAttachment(Racine);
		La->SetRelativeLocation(FVector(0, 0, 17));
		La->SetIntensityUnits(ELightUnits::Candelas);
		La->SetIntensity(9.f);
		La->SetLightColor(FLinearColor(1.f, 0.56f, 0.22f));
		La->SetAttenuationRadius(700.f);
		La->SetSourceRadius(2.f);
		La->SetCastShadows(true);
		La->SetVisibility(false);
		La->RegisterComponent();
		A->AddInstanceComponent(La);
		O.Lumiere = La;
	}
	return true;
}

void UVCObjetsSousSysteme::Activer(bool b)
{
	if (!b) { if (Etat != EEtat::Libre) Lacher(); Remettre(); }
	for (FVCObjet& O : Objets)
		if (AVCBayouPorteur* A = O.Acteur.Get()) { A->SetActorHiddenInGame(!b || O.bRemplace); A->SetActorEnableCollision(b && !O.bRemplace); }
	bActif = b;
}

int32 UVCObjetsSousSysteme::Trouver(const FString& Nom) const
{
	return Objets.IndexOfByPredicate([&Nom](const FVCObjet& O) { return O.Nom == Nom; });
}

void UVCObjetsSousSysteme::Remettre()
{
	for (FVCObjet& O : Objets)
	{
		if (USceneComponent* R = O.Racine.Get()) R->SetWorldTransform(O.Place);
		if (AVCBayouPorteur* A = O.Acteur.Get()) A->SetActorEnableCollision(!O.bRemplace);
		O.Etats.Reset();
		PoserParties(O);
		O.bOuvert = O.bAllume = false;
		if (UPointLightComponent* L = O.Lumiere.Get()) L->SetVisibility(false);
	}
}

void UVCObjetsSousSysteme::PoserParties(FVCObjet& O)
{
	const FVCCatalogue* C = Cat(O);
	if (!C) return;
	for (const auto& P : O.Parties)
	{
		UStaticMeshComponent* S = P.Value.Get();
		if (!S) continue;
		const FVCEtatPartie E = O.Etats.FindRef(P.Key);
		// repère des fiches -> Unreal (y retourné) : rotation autour de x -> -X, de y -> +Y, de z -> -Z
		const FQuat Q = FQuat(FVector(0, 0, -1), FMath::DegreesToRadians(E.Angles.Z)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(E.Angles.Y))
			* FQuat(FVector(-1, 0, 0), FMath::DegreesToRadians(E.Angles.X));
		const FString* Parent = C->Parents.Find(P.Key);
		const FVector Base = C->Pivots.FindRef(P.Key) - (Parent ? C->Pivots.FindRef(*Parent) : FVector::ZeroVector);
		S->SetRelativeLocationAndRotation(Base + FVector(E.Depl.X, -E.Depl.Y, E.Depl.Z) * 100.0, Q);
	}
}

void UVCObjetsSousSysteme::Animer(FVCObjet& O, const FString& Anim, float T)
{
	const FVCCatalogue* C = Cat(O);
	const FVCAnimObj* A = C ? C->Anims.Find(Anim) : nullptr;
	if (!A) return;
	const float Image = FMath::Clamp(T / FMath::Max(A->Duree, 0.01f), 0.f, 1.f) * A->Images;
	for (const FVCPisteObj& P : A->Pistes)
	{
		if (!P.Cles.Num()) continue;
		double V = P.Cles.Last().Y;
		if (Image <= P.Cles[0].X) V = P.Cles[0].Y;
		else
			for (int32 i = 1; i < P.Cles.Num(); ++i)
				if (Image <= P.Cles[i].X) { V = FMath::Lerp(P.Cles[i - 1].Y, P.Cles[i].Y, (Image - P.Cles[i - 1].X) / FMath::Max(P.Cles[i].X - P.Cles[i - 1].X, 1e-3)); break; }
		FVCEtatPartie& E = O.Etats.FindOrAdd(P.Os);
		(P.bRotation ? E.Angles : E.Depl)[P.Axe] = V;
	}
	PoserParties(O);
}

bool UVCObjetsSousSysteme::Evaluer(const FVCCatalogue& C, const FString& Geste, float T)
{
	const FVCGesteObj* G = C.Gestes.Find(Geste);
	if (!G || !G->Seq.IsValid()) return false;
	if (Source->AnimationData.AnimToPlay != G->Seq.Get()) Source->SetAnimation(G->Seq.Get());
	Source->SetPlayRate(0.f);
	Source->SetPosition(FMath::Clamp(T, 0.f, G->Seq->GetPlayLength() - 0.001f), false);
	Source->TickAnimation(0.f, false);
	Source->RefreshBoneTransforms();
	return true;
}

FVector UVCObjetsSousSysteme::OsSource(const TCHAR* Nom) const
{
	const int32 I = Source->GetBoneIndex(Nom);
	return I == INDEX_NONE ? FVector::ZeroVector : Source->GetBoneTransform(I, FTransform::Identity).GetLocation();
}

FTransform UVCObjetsSousSysteme::ObjetRel(const FVCCatalogue& C) const
{
	const int32 I = Source->GetBoneIndex(TEXT("objet"));
	const FTransform B = Source->GetBoneTransform(FMath::Max(I, 0), FTransform::Identity);
	// objet tourné comme à son repos + ses axes (x devant) alignés sur le devant du personnage (+Y du composant)
	const FQuat Q = B.GetRotation() * RefObjet.GetRotation().Inverse() * FQuat(FVector::UpVector, HALF_PI);
	return FTransform(Q, B.GetLocation() - Q.RotateVector(C.Origine));
}

// ------------------------------------------------------------------ proposer et agir

void UVCObjetsSousSysteme::Proposer()
{
	Propose = INDEX_NONE;
	const ACharacter* C = Camille();
	const UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (!C || !Inter || Inter->Occupee() || Etat != EEtat::Libre || C->GetCharacterMovement()->MovementMode != MOVE_Walking) return;
	const FVector P = C->GetActorLocation(), Av = C->GetActorForwardVector();
	double Mieux = 150.0;
	for (int32 i = 0; i < Objets.Num(); ++i)
	{
		const FVCObjet& O = Objets[i];
		if (O.Genre == TEXT("decor") || !O.Racine.IsValid() || O.bRemplace) continue;
		FVector Centre, Demi;
		O.Acteur->GetActorBounds(false, Centre, Demi);
		const FVector V(Centre.X - P.X, Centre.Y - P.Y, 0);
		// distance au bord de la boîte de l'objet, vue de dessus ; devant plutôt que derrière
		const double D = FVector(FMath::Max(FMath::Abs(V.X) - Demi.X, 0.0), FMath::Max(FMath::Abs(V.Y) - Demi.Y, 0.0), 0).Size()
			+ (FVector::DotProduct(V.GetSafeNormal(), Av) < -0.2 ? 60.0 : 0.0);
		if (D < Mieux && FMath::Abs(Centre.Z - P.Z) < 220.0) { Mieux = D; Propose = i; }
	}
}

FString UVCObjetsSousSysteme::Invite() const
{
	if (!bActif || !bPret) return FString();
	if (Etat == EEtat::Boucle) return TEXT("F  Se lever");
	if (Etat == EEtat::Porte && Objets.IsValidIndex(Porte_))
	{
		const FString R = Texte(Objets[Porte_].Regle, TEXT("r_porte_libelle"));
		return TEXT("F  Poser") + (R.IsEmpty() ? FString() : TEXT("      R  ") + R);
	}
	if (Etat != EEtat::Libre || !Objets.IsValidIndex(Propose)) return FString();
	const FVCObjet& O = Objets[Propose];
	const FString R = Texte(O.Regle, TEXT("r_libelle"));
	FString F = Texte(O.Regle, TEXT("f_libelle"));
	if (O.Genre == TEXT("porte") && O.bOuvert) F = TEXT("Fermer la porte");
	FString S = F.IsEmpty() ? FString() : TEXT("F  ") + F;
	if (!R.IsEmpty()) S += (S.IsEmpty() ? TEXT("") : TEXT("      ")) + (TEXT("R  ") + R);
	return S;
}

bool UVCObjetsSousSysteme::Action(bool bAutre)
{
	if (!bActif || !bPret) return false;
	switch (Etat)
	{
	case EEtat::Boucle:
		if (!bAutre && Boucles.Num() > 1)
		{
			GesteCourant = Boucles[1]; Boucles.Reset(); Suivant.Reset();
			TGeste = 0.f; EvFait = 0; Etat = EEtat::Geste;
		}
		return !bAutre;
	case EEtat::Porte:
	{
		if (!Objets.IsValidIndex(Porte_)) return false;
		FVCObjet& O = Objets[Porte_];
		if (!bAutre)
		{
			const FString G = Texte(O.Regle, TEXT("poser"), TEXT("poser"));
			Courant = Porte_;
			if (!Lancer(Porte_, G, false)) Noter(TEXT("rien où poser ici"));
			return true;
		}
		const FString R = Texte(O.Regle, TEXT("r_porte"));
		if (R == TEXT("lever")) { bLeve = !bLeve; return true; }
		if (!R.IsEmpty()) { Courant = Porte_; Lancer(Porte_, R, false); }
		return true;
	}
	case EEtat::Libre:
		break;
	default:
		return true;
	}
	if (!Objets.IsValidIndex(Propose)) return false;
	FVCObjet& O = Objets[Propose];
	Courant = Propose;
	if (!bAutre)
	{
		if (Texte(O.Regle, TEXT("f_libelle")).IsEmpty()) return false;
		if (O.Genre == TEXT("siege"))
		{
			Boucles = { Texte(O.Regle, TEXT("boucle"), TEXT("assis")), Texte(O.Regle, TEXT("sortir"), TEXT("se_lever")) };
			if (!Lancer(Propose, Texte(O.Regle, TEXT("entrer"), TEXT("s_asseoir")), true)) Boucles.Reset();
		}
		else if (O.Genre == TEXT("porte"))
		{
			if (O.bOuvert) { Suivant = TEXT("#fermer"); TGeste = 0.f; Etat = EEtat::Geste; GesteCourant = TEXT("#fermer"); }
			else Lancer(Propose, Texte(O.Regle, TEXT("ouvrir"), TEXT("ouvrir")), true);
		}
		else if (O.Genre == TEXT("porter"))
		{
			Lancer(Propose, Texte(O.Regle, TEXT("prendre"), TEXT("prendre")), true);
		}
		return true;
	}
	if (O.bAllume)
	{
		O.bAllume = false;
		if (UPointLightComponent* L = O.Lumiere.Get()) L->SetVisibility(false);
		return true;
	}
	// R : un geste, ou deux en alternance, ou une suite « a+b »
	FString R = Texte(O.Regle, TEXT("r"));
	if (R.IsEmpty()) return false;
	FString A, B;
	if (R.Split(TEXT("|"), &A, &B)) R = O.bOuvert ? B : A;
	if (R.Split(TEXT("+"), &A, &B)) { R = A; Suivant = B; }
	if (!Lancer(Propose, R, true)) Suivant.Reset();
	return true;
}

bool UVCObjetsSousSysteme::Lancer(int32 I, const FString& Geste, bool bAligner)
{
	ACharacter* P = Camille();
	UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	const FVCCatalogue* C = Objets.IsValidIndex(I) ? Cat(Objets[I]) : nullptr;
	if (!P || !Inter || !C || !Evaluer(*C, Geste, 0.f)) return false;
	FVCObjet& O = Objets[I];
	const USkeletalMeshComponent* M = P->GetMesh();
	const FTransform MeshRel = M->GetRelativeTransform();
	const float Demi = P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	DepartPos = P->GetActorLocation();
	DepartLacet = P->GetActorRotation().Yaw;
	CiblePos = DepartPos;
	CibleLacet = DepartLacet;
	if (bAligner)
	{
		// le personnage des gestes est placé d'après l'objet : C tel que (objet par rapport à lui) * C = objet posé
		FTransform Objet = O.Racine->GetComponentTransform();
		Objet.SetScale3D(FVector::OneVector);
		const FVCObjet& Ob = O;
		const FString Assise = Texte(Ob.Regle, TEXT("assise"));
		if (!Assise.IsEmpty())
		{
			// plusieurs places : celle qui est la plus près (le geste est écrit pour la première de la liste)
			TArray<FString> Noms;
			Assise.ParseIntoArray(Noms, TEXT(","));
			const FVector Ref = C->Prises.FindRef(Noms[0]);
			FVector Choix = Ref;
			double D = 1e9;
			for (const FString& N : Noms)
			{
				const FVector W = Objet.TransformPosition(C->Prises.FindRef(N));
				if (FVector::Dist2D(W, DepartPos) < D) { D = FVector::Dist2D(W, DepartPos); Choix = C->Prises.FindRef(N); }
			}
			Objet.SetLocation(Objet.GetLocation() + Objet.TransformVector(Choix - Ref));
		}
		const FTransform Rel = ObjetRel(*C);
		bool bRond = false;
		O.Regle->TryGetBoolField(TEXT("rond"), bRond);
		FTransform Perso;
		if (bRond)
		{
			// objet de révolution : on garde la direction du joueur vers l'objet et c'est l'objet qui tourne
			const float Lacet = (Objet.GetLocation() - DepartPos).Rotation().Yaw - 90.f;
			const FQuat Q(FRotator(0.f, Lacet, 0.f));
			Perso = FTransform(Q, Objet.GetLocation() - Q.RotateVector(Rel.GetLocation()));
			const float LacetObjet = (Rel.GetRotation() * Q).Rotator().Yaw;
			O.Racine->SetWorldRotation(FRotator(0.f, LacetObjet, 0.f));
		}
		else
		{
			Perso = Rel.Inverse() * Objet;
		}
		const FTransform Capsule = MeshRel.Inverse() * FTransform(FRotator(0.f, Perso.Rotator().Yaw, 0.f), Perso.GetLocation());
		CiblePos = FVector(Capsule.GetLocation().X, Capsule.GetLocation().Y, DepartPos.Z);
		CibleLacet = Capsule.Rotator().Yaw;
		if (FVector::Dist2D(CiblePos, DepartPos) > 220.0) return false;
	}
	else if (const FVCGesteObj* G = C->Gestes.Find(Geste); G && Porte_ == I && Geste == Texte(O.Regle, TEXT("poser"), TEXT("poser")))
	{
		// poser : la place d'arrivée doit être libre et au sec
		if (!Evaluer(*C, Geste, G->Duree)) return false;
		const FTransform Comp = M->GetComponentTransform();
		const FVector But = (ObjetRel(*C) * Comp).GetLocation();
		const double Z = Sol(VCBayouRepere::Plan(But).X, VCBayouRepere::Plan(But).Y);
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCObjetsPoser), false, P);
		Q.AddIgnoredActor(O.Acteur.Get());
		const bool bEncombre = GetWorld()->OverlapBlockingTestByChannel(FVector(But.X, But.Y, Z * 100.0 + 35.0), FQuat::Identity, ECC_WorldDynamic, FCollisionShape::MakeBox(FVector(18, 18, 14)), Q);
		bool bEau = false;
		O.Regle->TryGetBoolField(TEXT("a_l_eau"), bEau);
		if ((Z < -0.02 && !bEau) || bEncombre || FMath::Abs(Z * 100.0 - Comp.GetLocation().Z) > 45.0) return false;
		Evaluer(*C, Geste, 0.f);
	}
	GesteCourant = Geste;
	TGeste = 0.f;
	TApproche = 0.f;
	EvFait = 0;
	bLeve = false;
	if (Porte_ != I)                                        // objet déjà en main : les bras ne le lâchent pas entre deux gestes
	{
		PoidsMain[0] = PoidsMain[1] = 0.f;
		Inter->Bras(0.f, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FRotator::ZeroRotator, FRotator::ZeroRotator);
	}
	if (O.Genre == TEXT("siege") && O.Acteur.IsValid())
	{
		// toute la collision, pas seulement celle de la capsule : sinon la pose des pieds de Camille voit l'assise et la hisse debout dessus
		O.Acteur->SetActorEnableCollision(false);
		SiegeIgnore = O.Acteur.Get();
	}
	P->GetCharacterMovement()->StopMovementImmediately();
	P->GetCharacterMovement()->DisableMovement();
	Etat = EEtat::Approche;
	return true;
}

void UVCObjetsSousSysteme::Commencer()
{
	ACharacter* P = Camille();
	UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	USkeletalMeshComponent* M = P && Inter ? Inter->GesteDebut(UVCGesteAnim::StaticClass()) : nullptr;
	if (!M) { Noter(TEXT("mannequin occupé")); Lacher(); return; }
	Mannequin = M;
	M->AddTickPrerequisiteComponent(Source);
	Scene = P->GetMesh()->GetComponentTransform();
	Source->SetWorldTransform(Scene);
	Etat = EEtat::Geste;
	if (UVCGesteAnim* A = Cast<UVCGesteAnim>(M->GetAnimInstance())) A->Reporter(Source, 1.f);
	Noter(TEXT("geste ") + GesteCourant);
}

namespace
{
	bool VCTient(const FVCCatalogue& C, const FTransform& Obj, const FVector& Paume)
	{
		for (const auto& Pr : C.Prises)
			if (Pr.Key.StartsWith(TEXT("main_")) || Pr.Key == TEXT("moraillon") || Pr.Key == TEXT("molette") || Pr.Key == TEXT("loquet"))
				if (FVector::Dist(Obj.TransformPosition(Pr.Value), Paume) < 17.0) return true;
		return false;
	}

	// la main soutient l'objet par en dessous ou par un bord : elle n'a pas de prise nommée, mais elle est contre lui
	bool VCSurObjet(const FVCObjet& O, const FVector& Paume, double Marge)
	{
		const AActor* A = O.Acteur.Get();
		if (!A) return false;
		const FBox B = A->CalculateComponentsBoundingBoxInLocalSpace(true);
		return B.IsValid && B.ExpandBy(Marge / FMath::Max(A->GetActorScale3D().X, 0.01)).IsInside(A->GetActorTransform().InverseTransformPosition(Paume));
	}
}

void UVCObjetsSousSysteme::Mains(const FTransform& Base, float Dt, bool bPorte)
{
	// les mains du geste qui sont sur l'objet : Camille y amène les siennes (son mannequin n'a pas les mêmes bras)
	ACharacter* P = Camille();
	UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	const int32 I = Objets.IsValidIndex(Courant) ? Courant : Porte_;
	if (!P || !Inter || !Objets.IsValidIndex(I)) return;
	const FVCCatalogue* C = Cat(Objets[I]);
	const FTransform Obj = Objets[I].Racine->GetComponentTransform();
	static const TCHAR* MAIN[2] = { TEXT("Bip01-L-Hand"), TEXT("Bip01-R-Hand") };
	static const TCHAR* DOIGT[2] = { TEXT("Bip01-L-Finger2"), TEXT("Bip01-R-Finger2") };
	static const TCHAR* COUDE[2] = { TEXT("Bip01-L-Forearm"), TEXT("Bip01-R-Forearm") };
	static const TCHAR* BRAS[2] = { TEXT("Bip01-L-UpperArm"), TEXT("Bip01-R-UpperArm") };
	FVector Poignet[2], Coude[2], Pole[2];
	float Poids[2];
	for (int32 c = 0; c < 2; ++c)
	{
		const FVector Po = OsSource(MAIN[c]), Do = OsSource(DOIGT[c]), Co = OsSource(COUDE[c]), Br = OsSource(BRAS[c]);
		const bool bTient = C && VCTient(*C, Obj, Scene.TransformPosition(FMath::Lerp(Po, Do, 0.85)))
			|| Objets[I].Genre == TEXT("porter") && !bPorte && VCSurObjet(Objets[I], Scene.TransformPosition(FMath::Lerp(Po, Do, 0.85)), 9.0);
		PoidsMain[c] = FMath::FInterpConstantTo(PoidsMain[c], bTient ? 1.f : 0.f, Dt, 6.f);
		Poids[c] = PoidsMain[c];
		Poignet[c] = Base.TransformPosition(Po);
		Coude[c] = Base.TransformPosition(Co);
		Pole[c] = Co - (Br + Po) * 0.5;
	}
	// le mannequin : ses bras aussi vont aux poignets du geste (le corps de Camille copie sa pose, et le nœud des bras part d'elle)
	const USkeletalMeshComponent* Abp = Inter->CorpsCamille();
	const bool bNoeud = Abp && CVarBras.GetValueOnGameThread() != 0 && VCBras::ALeNoeud(Abp);
	if (!bPorte)
	{
		TArray<USkeletalMeshComponent*> Tous;
		P->GetComponents(Tous);
		for (USkeletalMeshComponent* S : Tous)
			if (UVCGesteAnim* A = Cast<UVCGesteAnim>(S->GetAnimInstance()))
				for (int32 c = 0; c < 2; ++c)
				{
					A->G.Main[c] = OsSource(MAIN[c]);
					A->G.Coude[c] = Pole[c];
					A->G.PoidsMain[c] = Poids[c];
				}
		if (bNoeud) { Bras(Abp, false); return; }
		// sans le nœud : les bras de Camille par le TwoBoneIK de son ABP, dont les proportions diffèrent encore de celles du mannequin
		const float W = FMath::Max(Poids[0], Poids[1]);
		// Les deux bras sont menés ensemble : celui qui ne tient rien reprend la pose du geste, lue sur le mannequin et reportée à l'épaule de
		// Camille. Viser la propre main de Camille (déjà retouchée à l'image précédente) la figeait en l'air : le bras partait en arrière, tordu.
		const USkeletalMeshComponent* Corps = Inter->CorpsCamille();
		const USkeletalMeshComponent* Ma = Mannequin.Get();
		FRotator Rp[2] = { FRotator::ZeroRotator, FRotator::ZeroRotator };
		for (int32 c = 0; c < 2 && Corps; ++c)
		{
			const FName Epaule = c ? TEXT("upperarm_r") : TEXT("upperarm_l"), Avant = c ? TEXT("lowerarm_r") : TEXT("lowerarm_l"), Main = c ? TEXT("hand_r") : TEXT("hand_l");
			// poignet : droit au repos, sinon la flexion qu'il a sur le mannequin
			Rp[c] = ReposLocal(Corps, Main).Rotator();
			if (!Ma) continue;
			Rp[c] = (Ma->GetSocketQuaternion(Avant).Inverse() * Ma->GetSocketQuaternion(Main) * ReposLocal(Ma, Main).Inverse() * ReposLocal(Corps, Main)).Rotator();
			const FVector Me = Ma->GetBoneLocation(Epaule), Mc = Ma->GetBoneLocation(Avant), Mp = Ma->GetBoneLocation(Main);
			const FVector Ce = Corps->GetBoneLocation(Epaule);
			const FVector Lc = Ce + (Mc - Me) * (FVector::Dist(Corps->GetBoneLocation(Avant), Ce) / FMath::Max(FVector::Dist(Mc, Me), 1.0));
			const FVector Lp = Lc + (Mp - Mc) * (FVector::Dist(Corps->GetBoneLocation(Main), Corps->GetBoneLocation(Avant)) / FMath::Max(FVector::Dist(Mp, Mc), 1.0));
			// La jupe et les hanches de Camille débordent celles du mannequin : la main libre passe un peu plus au large. Au premier tiers de seconde
			// le mannequin n'a pas encore pris la pose (bras écartés) : la main part de sa place pendante.
			const FVector Pend = Ce + P->GetActorRightVector() * (c ? 8.0 : -8.0) + P->GetActorForwardVector() * 3.0 - FVector(0, 0, 50.0);
			const double Debut = Etat == EEtat::Geste ? FMath::SmoothStep(0.f, 0.35f, TGeste) : 1.f;
			Poignet[c] = FMath::Lerp(FMath::Lerp(Pend, Lp + P->GetActorRightVector() * (c ? 3.0 : -3.0), Debut), Poignet[c], double(Poids[c]));
			Coude[c] = FMath::Lerp(Lc, Coude[c], double(Poids[c]));
		}
		Inter->Bras(W, Poignet[0], Poignet[1], Coude[0], Coude[1], Rp[0], Rp[1]);
		return;
	}
	if (bNoeud) { Bras(Abp, true); return; }
	// portage en marchant : seuls les bras suivent le geste, la marche reste celle du jeu ; la main libre pend sous son épaule et balance un peu
	const USkeletalMeshComponent* M = Inter->CorpsCamille() ? Inter->CorpsCamille() : P->GetMesh();
	const FVector Av = P->GetActorForwardVector();
	FRotator Rp[2];
	for (int32 c = 0; c < 2; ++c)
	{
		Rp[c] = ReposLocal(M, c ? TEXT("hand_r") : TEXT("hand_l")).Rotator();
		if (Poids[c] > 0.5f) continue;
		const FVector Epaule = M->GetBoneLocation(c ? TEXT("upperarm_r") : TEXT("upperarm_l"));
		const FVector Dehors = P->GetActorRightVector() * (c ? 8.0 : -8.0);
		// à l'opposé du pied du même côté
		const double Bal = FMath::Clamp(-0.3 * FVector::DotProduct(M->GetBoneLocation(c ? TEXT("foot_r") : TEXT("foot_l")) - M->GetBoneLocation(TEXT("pelvis")), Av), -12.0, 12.0);
		Coude[c] = Epaule + Dehors * 0.6 + Av * (Bal * 0.5 - 2.0) - FVector(0, 0, 27.0);
		Poignet[c] = Epaule + Dehors + Av * (Bal + 3.0) - FVector(0, 0, 50.0);
	}
	Inter->Bras(1.f, Poignet[0], Poignet[1], Coude[0], Coude[1], Rp[0], Rp[1]);
}

void UVCObjetsSousSysteme::Suivre(const FVCCatalogue& C, const USkeletalMeshComponent* Corps, float Dt)
{
	// Le bras qui porte garde la forme du geste, aux longueurs de Camille, et l'objet va dans sa main : tirer la main vers la place que l'objet a sur
	// le personnage du geste pliait son coude et cassait son poignet (bras plus longs, épaules plus basses). Deux mains : l'objet va au milieu.
	const FTransform Obj = ObjetRel(C) * Scene;
	FVector Somme = FVector::ZeroVector;
	int32 N = 0, Une = 0;
	for (int32 c = 0; c < 2; ++c)
	{
		const FVector Ep = OsSource(c ? TEXT("Bip01-R-UpperArm") : TEXT("Bip01-L-UpperArm")), Co = OsSource(c ? TEXT("Bip01-R-Forearm") : TEXT("Bip01-L-Forearm"));
		const FVector Po = OsSource(c ? TEXT("Bip01-R-Hand") : TEXT("Bip01-L-Hand")), Do = OsSource(c ? TEXT("Bip01-R-Finger2") : TEXT("Bip01-L-Finger2"));
		if (!VCTient(C, Obj, Scene.TransformPosition(FMath::Lerp(Po, Do, 0.85)))) continue;
		// la place qu'aura la base du majeur de Camille, bras tenu comme dans le geste
		const FName Haut = c ? TEXT("upperarm_r") : TEXT("upperarm_l"), Bas = c ? TEXT("lowerarm_r") : TEXT("lowerarm_l"), Main = c ? TEXT("hand_r") : TEXT("hand_l");
		const FVector S = Corps->GetBoneLocation(Haut), Cd = Corps->GetBoneLocation(Bas), M = Corps->GetBoneLocation(Main);
		const FVector E = S + Scene.TransformVectorNoScale((Co - Ep).GetSafeNormal()) * FVector::Dist(S, Cd);
		const FVector Wr = E + Scene.TransformVectorNoScale((Po - Co).GetSafeNormal()) * FVector::Dist(Cd, M) + Camille()->GetActorRightVector() * (c ? 3.0 : -3.0);
		const FQuat Charn = VCBras::Repere((Po - Co).GetSafeNormal(), VCBras::Charniere(Ep, Co, Po));
		const FVector F = VCBras::Repere((Wr - E).GetSafeNormal(), VCBras::Charniere(S, E, Wr)).RotateVector(Charn.UnrotateVector((Do - Po).GetSafeNormal()));
		Somme += Wr + F * FVector::Dist(M, Corps->GetBoneLocation(c ? TEXT("middle_01_r") : TEXT("middle_01_l"))) - Scene.TransformPosition(Do);
		++N;
		Une = c;
	}
	if (!N) return;
	FVector Voulu = Somme / N;
	if (N == 1)
	{
		// une seule main : la sienne telle qu'elle est affichée (l'animation de cette image est faite), sans retard sur la marche
		const FVector Do = OsSource(Une ? TEXT("Bip01-R-Finger2") : TEXT("Bip01-L-Finger2"));
		Voulu = Corps->GetBoneLocation(Une ? TEXT("middle_01_r") : TEXT("middle_01_l")) - Scene.TransformPosition(Do);
	}
	// au début du portage on part de la place du geste, en un quart de seconde
	Entree = FMath::Min(1.f, Entree + Dt * 4.f);
	Buste = FMath::Lerp(Buste, Voulu.GetClampedToMaxSize(45.0), double(Entree));
	Scene.AddToTranslation(Buste);
}

void UVCObjetsSousSysteme::Bras(const USkeletalMeshComponent* Corps, bool bPorte)
{
	// consigne du nœud VCBras : chaque main suit le geste comme il est écrit (forme du bras, main tournée par rapport au coude) ; sur une prise,
	// elle va à la place et dans l'orientation de la main du geste, quelles que soient les longueurs de Camille
	const ACharacter* P = Camille();
	static const TCHAR* BIP_[2][6] = {
		{ TEXT("Bip01-L-UpperArm"), TEXT("Bip01-L-Forearm"), TEXT("Bip01-L-Hand"), TEXT("Bip01-L-Finger2"), TEXT("Bip01-L-Finger1"), TEXT("Bip01-L-Finger4") },
		{ TEXT("Bip01-R-UpperArm"), TEXT("Bip01-R-Forearm"), TEXT("Bip01-R-Hand"), TEXT("Bip01-R-Finger2"), TEXT("Bip01-R-Finger1"), TEXT("Bip01-R-Finger4") } };
	auto Sens = [this](const FVector& V) { return Scene.TransformVectorNoScale(V.GetSafeNormal()); };
	for (int32 c = 0; c < 2; ++c)
	{
		const FVector Br = OsSource(BIP_[c][0]), Co = OsSource(BIP_[c][1]), Po = OsSource(BIP_[c][2]), Do = OsSource(BIP_[c][3]), Ix = OsSource(BIP_[c][4]), Pk = OsSource(BIP_[c][5]);
		FVCMain& H = Consigne.Main[c];
		H.Poids = PoidsBras;
		H.Tient = PoidsMain[c];
		H.Paume = Scene.TransformPosition(Do);
		H.Doigts = Sens(Do - Po);
		H.Pouce = Sens(Ix - Pk);
		H.Coude = Sens(Co - (Br + Po) * 0.5);
		H.DirBras = Sens(Co - Br);
		H.DirAvant = Sens(Po - Co);
		const FQuat Charn = VCBras::Repere((Po - Co).GetSafeNormal(), VCBras::Charniere(Br, Co, Po));
		H.DoigtsRel = Charn.UnrotateVector((Do - Po).GetSafeNormal());
		H.PouceRel = Charn.UnrotateVector((Ix - Pk).GetSafeNormal());
		VCBras::AnglesRel(H.DoigtsRel, H.PouceRel, H.PliVoulu, H.PronVoulu);
		// poing fermé sur une anse ou une poignée : la première phalange du majeur plie nettement
		const FVector D1 = OsSource(c ? TEXT("Bip01-R-Finger21") : TEXT("Bip01-L-Finger21"));
		H.bPoignee = FVector::DotProduct((Do - Po).GetSafeNormal(), (D1 - Do).GetSafeNormal()) < 0.71;
		// la jupe et les hanches de Camille débordent celles du personnage du geste : la main libre passe un peu plus au large
		H.Ecart = P->GetActorRightVector() * (c ? 3.0 : -3.0);
		if (!bPorte) continue;
		// en portant d'une main, le bras garde la forme du geste et l'objet la suit (Suivre) : rien à viser
		if (PoidsMain[c] > 0.5f && PoidsMain[1 - c] <= 0.5f) { H.Tient = 0.f; continue; }
		if (PoidsMain[c] > 0.5f) continue;
		// en marchant l'objet en main : le bras libre pend sous son épaule et balance à l'opposé du pied du même côté, paume vers la cuisse
		const FVector Epaule = Corps->GetBoneLocation(c ? TEXT("upperarm_r") : TEXT("upperarm_l"));
		const FVector Av = P->GetActorForwardVector(), Dehors = P->GetActorRightVector() * (c ? 8.0 : -8.0);
		const double Bal = FMath::Clamp(-0.3 * FVector::DotProduct(Corps->GetBoneLocation(c ? TEXT("foot_r") : TEXT("foot_l")) - Corps->GetBoneLocation(TEXT("pelvis")), Av), -12.0, 12.0);
		const FVector Coude = Epaule + Dehors * 0.6 + Av * (Bal * 0.5 - 2.0) - FVector(0, 0, 27.0);
		const FVector Poignet = Epaule + Dehors + Av * (Bal + 3.0) - FVector(0, 0, 50.0);
		H.DirBras = (Coude - Epaule).GetSafeNormal();
		H.DirAvant = (Poignet - Coude).GetSafeNormal();
		H.DoigtsRel = FVector(1, 0, 0);
		H.PouceRel = FVector(0, 0, -1);
		H.Ecart = FVector::ZeroVector;
	}
	VCBras::Poser(Corps, Consigne);
}

void UVCObjetsSousSysteme::SuivreBras(float Dt)
{
	// le poids des bras monte et descend en un tiers de seconde ; hors geste, la dernière consigne s'efface (mains libres)
	const bool bBras = Etat == EEtat::Geste || Etat == EEtat::Boucle || Etat == EEtat::Porte || (Etat == EEtat::Approche && Porte_ != INDEX_NONE);
	PoidsBras = FMath::FInterpConstantTo(PoidsBras, bBras ? 1.f : 0.f, Dt, 3.f);
	const UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	const USkeletalMeshComponent* Corps = Inter ? Inter->CorpsCamille() : nullptr;
	if (!Corps || PoidsBras <= 0.f || (Etat != EEtat::Approche && Etat != EEtat::Libre)) return;
	for (FVCMain& H : Consigne.Main)
	{
		H.Poids = PoidsBras;
		if (Etat == EEtat::Libre) H.Tient = 0.f;
	}
	VCBras::Poser(Corps, Consigne);
}

void UVCObjetsSousSysteme::Lacher()
{
	ACharacter* P = Camille();
	if (UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>())
	{
		if (Etat == EEtat::Geste || Etat == EEtat::Boucle) Inter->GesteFin();
		Inter->Bras(0.f, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FRotator::ZeroRotator, FRotator::ZeroRotator);
	}
	if (P && P->GetCharacterMovement()->MovementMode == MOVE_None) P->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Etat = Porte_ != INDEX_NONE ? EEtat::Porte : EEtat::Libre;
	Boucles.Reset();
	Suivant.Reset();
}

void UVCObjetsSousSysteme::Terminer()
{
	ACharacter* P = Camille();
	UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (!P || !Inter || !Objets.IsValidIndex(Courant)) { Lacher(); return; }
	FVCObjet& O = Objets[Courant];
	const FVCCatalogue* C = Cat(O);
	const FString G = GesteCourant;
	Noter(TEXT("fini ") + G);
	// enchaînement : boucle assise, deuxième geste d'une suite
	if (Boucles.Num() > 1 && G != Boucles[0])
	{
		GesteCourant = Boucles[0]; TGeste = 0.f; EvFait = 0; Etat = EEtat::Boucle;
		return;
	}
	if (!Suivant.IsEmpty() && C && C->Gestes.Contains(Suivant))
	{
		GesteCourant = Suivant; Suivant.Reset(); TGeste = 0.f; EvFait = 0;
		return;
	}
	const bool bPrendre = O.Genre == TEXT("porter") && G == Texte(O.Regle, TEXT("prendre"), TEXT("prendre"));
	const bool bPoser = G == Texte(O.Regle, TEXT("poser"), TEXT("poser")) && Porte_ == Courant;
	if (bPrendre)
	{
		Porte_ = Courant;
		TPorte = 0.f;
		Buste = FVector::ZeroVector;
		Entree = 0.f;
	}
	if (bPoser)
	{
		// l'objet touche le sol là où il est arrivé
		FVector L = O.Racine->GetComponentLocation();
		const double Z = Sol(VCBayouRepere::Plan(L).X, VCBayouRepere::Plan(L).Y);
		O.Racine->SetWorldLocationAndRotation(FVector(L.X, L.Y, Z * 100.0), FRotator(0.f, O.Racine->GetComponentRotation().Yaw, 0.f));
		O.Acteur->SetActorEnableCollision(true);
		Porte_ = INDEX_NONE;
	}
	if (O.Genre == TEXT("porte") && G == Texte(O.Regle, TEXT("ouvrir"), TEXT("ouvrir"))) O.bOuvert = true;
	if (FString A, B; Texte(O.Regle, TEXT("r")).Split(TEXT("|"), &A, &B) && (G == A || G == B)) O.bOuvert = G == A;
	Inter->GesteFin();
	Inter->Bras(0.f, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FRotator::ZeroRotator, FRotator::ZeroRotator);
	P->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	Etat = Porte_ != INDEX_NONE ? EEtat::Porte : EEtat::Libre;
}

void UVCObjetsSousSysteme::Noter(const FString& Quoi)
{
	UE_LOG(LogVCObjets, Log, TEXT("%s"), *Quoi);
	if (!Dossier.IsEmpty()) Journal += FString::Printf(TEXT("# %.2f %s %s\n"), Horloge, Objets.IsValidIndex(Courant) ? *Objets[Courant].Nom : TEXT("-"), *Quoi);
}

void UVCObjetsSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!bMoi || !W->HasBegunPlay()) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* P = Camille();
	const UVCBayouSousSysteme* Bayou = W->GetSubsystem<UVCBayouSousSysteme>();
	if (!bPret)
	{
		if (Horloge < 1.5f || !P || !Bayou || !Bayou->Pret()) return;
		bPret = true;
		if (!Charger()) { bActif = false; bMoi = false; return; }
	}
	const bool bVoulu = CVarObjets.GetValueOnGameThread() != 0;
	if (bVoulu != bActif) Activer(bVoulu);
	// le système générique, quand il est allumé, reprend des objets à leur place : les nôtres se retirent le temps qu'il les tient
	for (int32 i = 0; i < Objets.Num(); ++i)
	{
		const bool bPris = UVCGeneriqueSousSysteme::Remplace(W, Objets[i].Nom);
		if (bPris == Objets[i].bRemplace) continue;
		if (bPris && Etat != EEtat::Libre && (Courant == i || Porte_ == i)) { Lacher(); Remettre(); }
		Objets[i].bRemplace = bPris;
		if (AVCBayouPorteur* A = Objets[i].Acteur.Get()) { A->SetActorHiddenInGame(bPris || !bActif); A->SetActorEnableCollision(!bPris && bActif); }
	}
	if (!PC || !P) return;
	TickEssai(Dt);
	if (!bActif) return;
	SuivreBras(Dt);
	Proposer();
	if (AActor* A = SiegeIgnore.Get(); A && Etat == EEtat::Libre)
	{
		// La collision du siège revient quand la capsule s'en est écartée, mesuré sur sa boîte (un siège sans collision ne se recouvre pas).
		const UCapsuleComponent* Cap = P->GetCapsuleComponent();
		const FBox B = A->CalculateComponentsBoundingBoxInLocalSpace(true);
		const FTransform T = A->GetActorTransform();
		const FVector Pres = T.TransformPosition(B.GetClosestPointTo(T.InverseTransformPosition(P->GetActorLocation())));
		if (!B.IsValid || FVector::Dist2D(Pres, P->GetActorLocation()) > Cap->GetScaledCapsuleRadius() + 4.f)
		{
			A->SetActorEnableCollision(true);
			SiegeIgnore.Reset();
		}
	}
	if (PC->WasInputKeyJustPressed(EKeys::R) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top)) Action(true);

	if (Etat == EEtat::Approche)
	{
		TApproche += Dt;
		const float A = FMath::SmoothStep(0.f, 1.f, TApproche / 0.45f);
		const float Lacet = DepartLacet + FMath::FindDeltaAngleDegrees(DepartLacet, CibleLacet) * A;
		P->SetActorLocationAndRotation(FMath::Lerp(DepartPos, CiblePos, double(A)), FRotator(0.f, Lacet, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		if (TApproche >= 0.47f) Commencer();
		return;
	}
	if (Etat == EEtat::Geste || Etat == EEtat::Boucle)
	{
		if (!Objets.IsValidIndex(Courant)) { Lacher(); return; }
		FVCObjet& O = Objets[Courant];
		const FVCCatalogue* C = Cat(O);
		if (GesteCourant == TEXT("#fermer"))
		{
			// la porte ouverte se referme sans geste (le personnage n'atteint pas le vantail ouvert)
			TGeste += Dt;
			Animer(O, TEXT("fermer"), TGeste);
			const FVCAnimObj* A = C ? C->Anims.Find(TEXT("fermer")) : nullptr;
			if (!A || TGeste >= A->Duree) { O.bOuvert = false; Etat = EEtat::Libre; Suivant.Reset(); }
			return;
		}
		const FVCGesteObj* G = C ? C->Gestes.Find(GesteCourant) : nullptr;
		if (!G) { Lacher(); return; }
		TGeste += Dt;
		// boucle assise ; un objet sans geste de boucle (pirogue) garde la première pose du geste indiqué
		if (Etat == EEtat::Boucle) TGeste = G->bBoucle ? FMath::Fmod(TGeste, G->Duree) : 0.f;
		Evaluer(*C, GesteCourant, FMath::Min(TGeste, G->Duree));
		// geste commencé l'objet en main : on repart du décalage d'épaule du portage et on le résorbe, sinon l'objet saute de 15 cm
		const FTransform Scene0 = Scene;                  // rendu avant Terminer/Action, qui posent la scène du geste suivant
		if (Porte_ == Courant) Scene.AddToTranslation(Buste * (1.0 - FMath::SmoothStep(0.f, 0.6f, TGeste)));
		Source->SetWorldTransform(Scene);
		const bool bMobile = O.Genre == TEXT("porter") || O.Genre == TEXT("usage") && Texte(O.Regle, TEXT("r")).Contains(TEXT("basculer"));
		if (bMobile)
		{
			O.Acteur->SetActorEnableCollision(false);
			FTransform T = ObjetRel(*C) * Scene;
			T.SetScale3D(O.Place.GetScale3D());
			O.Racine->SetWorldTransform(T);
		}
		if (!G->AnimObj.IsEmpty() && TGeste >= G->DebutAnim) Animer(O, G->AnimObj, TGeste - G->DebutAnim);
		while (EvFait < G->Ev.Num() && TGeste >= G->Ev[EvFait].Key)
		{
			const FString& E = G->Ev[EvFait++].Value;
			Noter(TEXT("événement ") + E);
			if (E == TEXT("flamme")) { O.bAllume = true; if (UPointLightComponent* L = O.Lumiere.Get()) L->SetVisibility(true); }
		}
		Mains(Scene, Dt, false);
		Scene = Scene0;
		if (Etat == EEtat::Boucle)
		{
			static const FKey MARCHE[] = { EKeys::Z, EKeys::W, EKeys::S, EKeys::Q, EKeys::A, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right };
			bool b = FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX)) + FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY)) > 0.6f;
			for (const FKey& K : MARCHE) b |= PC->IsInputKeyDown(K);
			if (b) Action(false);
		}
		else if (TGeste >= G->Duree)
		{
			Terminer();
		}
		return;
	}
	if (Etat == EEtat::Porte)
	{
		if (!Objets.IsValidIndex(Porte_)) { Etat = EEtat::Libre; return; }
		FVCObjet& O = Objets[Porte_];
		const FVCCatalogue* C = Cat(O);
		const FString G = bLeve ? Texte(O.Regle, TEXT("lever_geste"), TEXT("eclairer")) : Texte(O.Regle, TEXT("porter"), TEXT("porter"));
		const FVCGesteObj* Ge = C ? C->Gestes.Find(G) : nullptr;
		if (!Ge) return;
		const float V = P->GetVelocity().Size2D();
		TPorte = V > 10.f || bLeve ? FMath::Fmod(TPorte + Dt * (bLeve ? 1.f : FMath::Clamp(V / 120.f, 0.6f, 1.6f)), Ge->Duree) : FMath::FInterpTo(TPorte, 0.f, Dt, 3.f);
		Evaluer(*C, G, TPorte);
		Scene = P->GetMesh()->GetComponentTransform();
		// L'objet suit l'épaule qui le porte, à la longueur du bras près : Camille n'a ni les épaules ni les bras du personnage du geste. Placé sur
		// le repère du geste, il obligeait le coude à partir en arrière (lanterne, nasse) ou passait devant le visage au départ en fente (caisse).
		const UVCInteractionSousSysteme* Inter_ = W->GetSubsystem<UVCInteractionSousSysteme>();
		const bool bNoeud = Inter_ && CVarBras.GetValueOnGameThread() != 0 && VCBras::ALeNoeud(Inter_->CorpsCamille());
		if (bNoeud) Suivre(*C, Inter_->CorpsCamille(), Dt);
		else if (const UVCInteractionSousSysteme* Inter = Inter_)
			if (const USkeletalMeshComponent* Corps = Inter->CorpsCamille())
			{
				const FTransform Obj = ObjetRel(*C) * Scene;
				FVector Somme = FVector::ZeroVector;
				int32 n = 0;
				for (int32 c = 0; c < 2; ++c)
				{
					const FVector Ep = OsSource(c ? TEXT("Bip01-R-UpperArm") : TEXT("Bip01-L-UpperArm")), Co = OsSource(c ? TEXT("Bip01-R-Forearm") : TEXT("Bip01-L-Forearm"));
					const FVector Po = OsSource(c ? TEXT("Bip01-R-Hand") : TEXT("Bip01-L-Hand")), Do = OsSource(c ? TEXT("Bip01-R-Finger2") : TEXT("Bip01-L-Finger2"));
					if (!VCTient(*C, Obj, Scene.TransformPosition(FMath::Lerp(Po, Do, 0.85)))) continue;
					const FVector CEp = Corps->GetBoneLocation(c ? TEXT("upperarm_r") : TEXT("upperarm_l")), CCo = Corps->GetBoneLocation(c ? TEXT("lowerarm_r") : TEXT("lowerarm_l"));
					const double Bras = FVector::Dist(CEp, CCo) + FVector::Dist(CCo, Corps->GetBoneLocation(c ? TEXT("hand_r") : TEXT("hand_l")));
					const double Source_ = FVector::Dist(Ep, Co) + FVector::Dist(Co, Po);
					const FVector PoW = Scene.TransformPosition(Po);
					Somme += CEp + (PoW - Scene.TransformPosition(Ep)) * (Bras / FMath::Max(Source_, 1.0)) - PoW;
					++n;
				}
				if (n)
				{
					Buste = FMath::VInterpTo(Buste, (Somme / n).GetClampedToMaxSize(30.0), Dt, 9.f);
					Scene.AddToTranslation(Buste);
				}
			}
		Source->SetWorldTransform(Scene);
		FTransform T = ObjetRel(*C) * Scene;
		T.SetScale3D(O.Place.GetScale3D());
		O.Acteur->SetActorEnableCollision(false);
		O.Racine->SetWorldTransform(T);
		const int32 Avant = Courant;
		Courant = Porte_;
		Mains(Scene, Dt, true);
		Courant = Avant;
	}
}

// ------------------------------------------------------------------ essai automatique : le joueur est posé devant un objet, les touches jouées à heures fixes, images

void UVCObjetsSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || !Vues.Num()) return;
	UWorld* W = GetWorld();
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* P = Camille();
	double Attente = 30.0;
	FParse::Value(FCommandLine::Get(), TEXT("VCObjetsAttente="), Attente);
	if (Horloge < Attente || !P) return;
	UVCBayouSousSysteme* Bayou = W->GetSubsystem<UVCBayouSousSysteme>();
	if (IVue < 0)
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse"))) V->Set(0.f);
	TVue += Dt;
	auto Pose = [&](int32 k)
	{
		IVue = k; TVue = 0.f; NbPris = 0; IAction = 0;
		const TSharedPtr<FJsonObject> V = Vues[k];
		bool bSuite = false;
		V->TryGetBoolField(TEXT("suite"), bSuite);
		if (Bayou) Bayou->ReglerHeure(Nombre(V, TEXT("heure"), 10.0));
		if (!bSuite)
		{
			Porte_ = INDEX_NONE; bLeve = false;
			Lacher();
			Remettre();
			const int32 i = Trouver(Texte(V, TEXT("objet")));
			if (i != INDEX_NONE)
			{
				const FTransform O = Objets[i].Place;
				const float Az = FMath::DegreesToRadians(Nombre(V, TEXT("joueur_az"), 90.0));
				const FVector D = O.TransformVectorNoScale(FVector(FMath::Cos(Az), FMath::Sin(Az), 0)) * Nombre(V, TEXT("joueur_dist"), 1.0) * 100.0;
				const FVector J = O.GetLocation() + D;
				const double Z = Sol(VCBayouRepere::Plan(J).X, VCBayouRepere::Plan(J).Y);
				P->TeleportTo(FVector(J.X, J.Y, Z * 100.0 + P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0), FRotator(0.f, (-D).Rotation().Yaw, 0.f), false, true);
				PC->SetControlRotation(FRotator(0.f, (-D).Rotation().Yaw, 0.f));
			}
		}
		if (!Cam) Cam = W->SpawnActor<ACameraActor>();
		Cam->GetCameraComponent()->SetFieldOfView(Nombre(V, TEXT("champ"), 45.0));
		Cam->GetCameraComponent()->bConstrainAspectRatio = false;
		PC->SetViewTarget(Cam);
		Prochaine = Nombre(V, TEXT("attente"), 1.5);
	};
	if (IVue < 0) { Pose(0); return; }
	const TSharedPtr<FJsonObject> V = Vues[IVue];
	const int32 i = Trouver(Texte(V, TEXT("objet")));
	// actions à heures fixes : [[t, "F" | "R" | "marche:x,y" ], ...]
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (V->TryGetArrayField(TEXT("actions"), A) && IAction < A->Num())
	{
		const TArray<TSharedPtr<FJsonValue>>& E = (*A)[IAction]->AsArray();
		if (TVue >= E[0]->AsNumber())
		{
			const FString Q = E[1]->AsString();
			if (Q == TEXT("F")) { const bool b = Action(false); Noter(FString::Printf(TEXT("touche F (%s)"), b ? TEXT("prise") : TEXT("ignorée"))); }
			else if (Q == TEXT("R")) { const bool b = Action(true); Noter(FString::Printf(TEXT("touche R (%s)"), b ? TEXT("prise") : TEXT("ignorée"))); }
			else if (FString Geste_; Q.Split(TEXT("geste:"), nullptr, &Geste_) && i != INDEX_NONE && Etat == EEtat::Libre)
			{
				// geste qu'aucune touche ne joue (pousser le tonneau couché, pirogue) : pour le voir
				Courant = i;
				const bool b = Lancer(i, Geste_, true);
				Noter(FString::Printf(TEXT("geste forcé %s (%s)"), *Geste_, b ? TEXT("lancé") : TEXT("refusé")));
			}
			++IAction;
		}
	}
	FVector But;
	if (Couple(V, TEXT("marche"), But) && TVue >= Nombre(V, TEXT("marche_t"), 3.0) && P->GetCharacterMovement()->MovementMode == MOVE_Walking)
	{
		const FVector D = Ue(But) - P->GetActorLocation();
		if (D.Size2D() > 25.0) P->AddMovementInput(FVector(D.X, D.Y, 0).GetSafeNormal(), 0.45f);
	}
	// caméra autour de Camille ou de l'objet, azimut compté depuis le devant de l'objet à sa place
	if (i != INDEX_NONE)
	{
		const FTransform O = Objets[i].Place;
		const float Az = FMath::DegreesToRadians(Nombre(V, TEXT("azimut"), 120.0));
		bool bSuivre = false;
		V->TryGetBoolField(TEXT("suivre"), bSuivre);
		const FVector Centre = bSuivre ? P->GetActorLocation() - FVector(0, 0, P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) : O.GetLocation();
		const FVector Vise = Centre + FVector(0, 0, Nombre(V, TEXT("cible"), 0.8) * 100.0);
		const FVector Ici = Centre + (O.TransformVectorNoScale(FVector(FMath::Cos(Az), FMath::Sin(Az), 0)) * Nombre(V, TEXT("dist"), 3.0) + FVector(0, 0, Nombre(V, TEXT("haut"), 1.4))) * 100.0;
		Cam->SetActorLocationAndRotation(Ici, (Vise - Ici).Rotation());
		// gros plan : « vise_main » ("l", "r" ou "2") suit les mains de Camille, la caméra à dist / haut de là
		const FString M = Texte(V, TEXT("vise_main"));
		const UVCInteractionSousSysteme* Inter = W->GetSubsystem<UVCInteractionSousSysteme>();
		if (const USkeletalMeshComponent* Corps = !M.IsEmpty() && Inter ? Inter->CorpsCamille() : nullptr)
		{
			const FVector G = Corps->GetBoneLocation(TEXT("hand_l")), D = Corps->GetBoneLocation(TEXT("hand_r"));
			const FVector Mains_ = M == TEXT("l") ? G : (M == TEXT("r") ? D : (G + D) * 0.5);
			// azimut du gros plan compté depuis le devant de Camille (0 : de face, 90 : sa droite)
			const FVector Devant = FRotator(0.f, P->GetActorRotation().Yaw + Nombre(V, TEXT("azimut"), 0.0), 0.f).Vector();
			const FVector La = Mains_ + (Devant * Nombre(V, TEXT("dist"), 0.7) + FVector(0, 0, Nombre(V, TEXT("haut"), 0.25))) * 100.0;
			Cam->SetActorLocationAndRotation(La, (Mains_ - La).Rotation());
		}
	}
	// os des bras à chaque image d'un geste ou d'un portage : angles des poignets mesurés hors du jeu (tools/poignets_jeu.py)
	if (Etat == EEtat::Geste || Etat == EEtat::Boucle || Etat == EEtat::Porte)
	{
		const UVCInteractionSousSysteme* Inter = W->GetSubsystem<UVCInteractionSousSysteme>();
		const USkeletalMeshComponent* Trois[3] = { Source.Get(), Etat != EEtat::Porte ? Mannequin.Get() : nullptr, Inter ? Inter->CorpsCamille() : nullptr };
		static const TCHAR* BIP_[9] = { TEXT("Clavicle"), TEXT("UpperArm"), TEXT("Forearm"), TEXT("Hand"), TEXT("Finger1"), TEXT("Finger2"), TEXT("Finger4"), nullptr, nullptr };
		static const TCHAR* UE_[9] = { TEXT("clavicle"), TEXT("upperarm"), TEXT("lowerarm"), TEXT("hand"), TEXT("index_01"), TEXT("middle_01"), TEXT("pinky_01"),
			TEXT("lowerarm_twist_01"), TEXT("lowerarm_twist_02") };
		JournalOs += FString::Printf(TEXT("I\t%s\t%d\t%s\t%.3f\t%.3f\n"), *Texte(V, TEXT("nom")), int32(Etat), *GesteCourant, TGeste, Horloge);
		for (int32 s = 0; s < 3; ++s)
		{
			const USkeletalMeshComponent* S = Trois[s];
			if (!S) continue;
			const bool bRepos = !(RefsEcrites & (1 << s));             // une fois : la pose de référence, d'où les angles se comptent
			for (int32 c = 0; c < 2; ++c) for (int32 k = 0; k < (s ? 9 : 7); ++k)
			{
				const FName Os(*(s ? FString::Printf(TEXT("%s_%s"), UE_[k], c ? TEXT("r") : TEXT("l")) : FString::Printf(TEXT("Bip01-%s-%s"), c ? TEXT("R") : TEXT("L"), BIP_[k])));
				if (bRepos && S->GetSkeletalMeshAsset())
				{
					const FReferenceSkeleton& Ref = S->GetSkeletalMeshAsset()->GetRefSkeleton();
					FTransform R_ = FTransform::Identity;
					for (int32 i_ = Ref.FindBoneIndex(Os); i_ != INDEX_NONE; i_ = Ref.GetParentIndex(i_)) R_ = R_ * Ref.GetRefBonePose()[i_];
					const FVector P0 = R_.GetLocation();
					const FQuat Q0 = R_.GetRotation();
					JournalOs += FString::Printf(TEXT("R\t%d\t%d\t%d\t%.2f %.2f %.2f %.5f %.5f %.5f %.5f\n"), s, c, k, P0.X, P0.Y, P0.Z, Q0.X, Q0.Y, Q0.Z, Q0.W);
				}
				const FTransform T = S->GetSocketTransform(Os, RTS_Component);
				const FVector P_ = T.GetLocation();
				const FQuat Q = T.GetRotation();
				JournalOs += FString::Printf(TEXT("O\t%d\t%d\t%d\t%.2f %.2f %.2f %.5f %.5f %.5f %.5f\n"), s, c, k, P_.X, P_.Y, P_.Z, Q.X, Q.Y, Q.Z, Q.W);
			}
			RefsEcrites |= 1 << s;
		}
	}
	const int32 N = int32(Nombre(V, TEXT("images"), 1.0));
	if (NbPris < N && TVue >= Prochaine)
	{
		const FString Image = Texte(V, TEXT("nom")) + (N > 1 ? FString::Printf(TEXT("_%02d"), NbPris) : FString()) + TEXT(".png");
		FScreenshotRequest::RequestScreenshot(Dossier / Image, false, false);
		FString Mesure;
		const int32 k = Objets.IsValidIndex(Porte_) ? Porte_ : i;
		const UVCInteractionSousSysteme* Inter = W->GetSubsystem<UVCInteractionSousSysteme>();
		if (const USkeletalMeshComponent* Corps = Inter ? Inter->CorpsCamille() : nullptr; Corps && Objets.IsValidIndex(k))
		{
			// écart entre les mains de Camille (milieu de la paume) et la prise la plus proche de l'objet
			const FVCCatalogue* C = Cat(Objets[k]);
			const FTransform Obj = Objets[k].Racine->GetComponentTransform();
			for (const TCHAR* Cote : { TEXT("l"), TEXT("r") })
			{
				const FVector Paume = FMath::Lerp(Corps->GetBoneLocation(*FString::Printf(TEXT("hand_%s"), Cote)), Corps->GetBoneLocation(*FString::Printf(TEXT("middle_01_%s"), Cote)), 0.85);
				double D = 1e9; FString Laquelle;
				if (C) for (const auto& Pr : C->Prises)
					if (const double d = FVector::Dist(Obj.TransformPosition(Pr.Value), Paume); d < D) { D = d; Laquelle = Pr.Key; }
				Mesure += FString::Printf(TEXT("\tmain_%s %.0f cm de %s"), Cote, D, *Laquelle);
			}
			Mesure += FString::Printf(TEXT("\tbassin %.0f cm"), Corps->GetBoneLocation(TEXT("pelvis")).Z - (P->GetActorLocation().Z - P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()));
			const double Pieds = P->GetActorLocation().Z - P->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
			Mesure += FString::Printf(TEXT("\tobjet %.0f cm au-dessus des pieds ; geste : objet %.0f, bassin %.0f, mains %.0f %.0f"), Obj.GetLocation().Z - Pieds,
				OsSource(TEXT("objet")).Z, OsSource(TEXT("Bip01-Pelvis")).Z, OsSource(TEXT("Bip01-R-Hand")).Z, OsSource(TEXT("Bip01-L-Hand")).Z);
		}
		Journal += FString::Printf(TEXT("%s\tétat %d\tgeste %s %.2f s\tobjet %s%s\t%.1f ms\n"), *Image, int32(Etat), *GesteCourant, TGeste,
			Objets.IsValidIndex(k) ? *Objets[k].Racine->GetComponentLocation().ToCompactString() : TEXT("-"), *Mesure, FApp::GetDeltaTime() * 1000.0);
		Prochaine += FMath::Max(0.05f, float(Nombre(V, TEXT("pas"), 0.3)));
		if (++NbPris >= N) FinEssai = Horloge + 0.4;
		return;
	}
	if (NbPris >= N && Horloge > FinEssai)
	{
		FFileHelper::SaveStringToFile(Journal, *(Dossier / TEXT("objets.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		FFileHelper::SaveStringToFile(JournalOs, *(Dossier / TEXT("os.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		UE_LOG(LogVCObjets, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCObjets"));
	}
}
