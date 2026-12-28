// Les bêtes du secteur d'essai : voir VCFaune.h et docs/ANIMAUX.md.
#include "VCFaune.h"

#include "VCAnimauxAnim.h"
#include "VCBayou.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimationAsset.h"
#include "Animation/Skeleton.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCFaune, Log, All);

static TAutoConsoleVariable<int32> CVarFaune(TEXT("vc.faune"), 1, TEXT("Bêtes du secteur d'essai (0 : cachées et arrêtées)."));
static TAutoConsoleVariable<float> CVarVolumeFaune(TEXT("vc.faune.volume"), -1.f, TEXT("Volume des bêtes (0 à 1 ; -1 : celui de faune.json)."));
static TAutoConsoleVariable<int32> CVarJournalFaune(TEXT("vc.faune.journal"), 0, TEXT("1 : écrit au journal les changements d'activité et les réactions."));
static FAutoConsoleCommandWithWorldAndArgs CmdOrdre(TEXT("vc.faune.ordre"), TEXT("vc.faune.ordre <bête> <activité | clip:nom | fuite | remise>"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W)
	{
		if (UVCFauneSousSysteme* S = W ? W->GetSubsystem<UVCFauneSousSysteme>() : nullptr; S && A.Num() > 1)
		{
			if (A[1] == TEXT("remise")) S->Remettre(A[0]); else S->Ordonner(A[0], A[1]);
		}
	}));

namespace
{
	TSharedPtr<FJsonObject> LireJson(const FString& F)
	{
		FString S; TSharedPtr<FJsonObject> O;
		if (FFileHelper::LoadFileToString(S, *F)) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), O);
		return O;
	}
	float Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* C, float D)
	{
		double V = D;
		if (O.IsValid()) O->TryGetNumberField(C, V);
		return float(V);
	}
	/** [x, y] (ou [x, y, z]) du plan. */
	bool Couple(const TSharedPtr<FJsonObject>& O, const TCHAR* C, FVector& V)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (!O.IsValid() || !O->TryGetArrayField(C, A) || A->Num() < 2) return false;
		V = FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), A->Num() > 2 ? (*A)[2]->AsNumber() : 0.0);
		return true;
	}
	/** Position d'un os dans le repère du composant (cm), à l'instant T d'un clip. */
	FVector OsAu(const UAnimSequence* Seq, FName Os, float T)
	{
		if (!Seq || !Seq->GetSkeleton()) return FVector::ZeroVector;
		const FReferenceSkeleton& R = Seq->GetSkeleton()->GetReferenceSkeleton();
		FTransform X = FTransform::Identity;
		for (int32 I = R.FindBoneIndex(Os); I != INDEX_NONE; I = R.GetParentIndex(I))
		{
			FTransform L;
			Seq->GetBoneTransform(L, FSkeletonPoseBoneIndex(I), FAnimExtractContext(static_cast<double>(T)), false);
			X *= L;
		}
		return X.GetLocation();
	}
	const FName CHIEN(TEXT("chien_catahoula")), POULE(TEXT("poule")), HERON(TEXT("grand_heron")), GATOR(TEXT("alligator"));
	bool Parmi(FName C, std::initializer_list<const TCHAR*> L)
	{
		for (const TCHAR* N : L) if (C == FName(N)) return true;
		return false;
	}
	bool Couche(FName Esp, FName C)
	{
		if (Esp == CHIEN) return Parmi(C, { TEXT("couche"), TEXT("dort"), TEXT("leche_patte"), TEXT("debout_couche") });
		if (Esp == POULE) return Parmi(C, { TEXT("couche"), TEXT("dormir"), TEXT("se_coucher"), TEXT("bain_de_poussiere") });
		if (Esp == GATOR) return Parmi(C, { TEXT("repos"), TEXT("dort"), TEXT("chauffe_gueule_ouverte"), TEXT("se_couche"), TEXT("regarde"), TEXT("alerte"), TEXT("souffle_menace"), TEXT("baille"), TEXT("se_gratte"), TEXT("attaque"), TEXT("sort_de_l_eau") });
		return false;
	}
	bool Assis(FName C) { return Parmi(C, { TEXT("assis"), TEXT("debout_assis"), TEXT("caresse_assis"), TEXT("gratte"), TEXT("donne_patte") }); }
}

bool UVCFauneSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return VCBayouRepere::Ici(W)
		&& !FParse::Param(FCommandLine::Get(), TEXT("VCFauneNon"));
}

TStatId UVCFauneSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFauneSousSysteme, STATGROUP_Tickables); }

void UVCFauneSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	Bayou = W.GetSubsystem<UVCBayouSousSysteme>();
	if (!VCBayouRepere::Zone.bMonde) Installer(W);          // ailleurs : au Tick
}

void UVCFauneSousSysteme::Installer(UWorld& W)
{
	bInstalle = true;
	Hasard.Initialize(1920);
	if (FParse::Value(FCommandLine::Get(), TEXT("VCFauneEssai="), Dossier))
	{
		FString Fichier = TEXT("faune_vues.json");
		FParse::Value(FCommandLine::Get(), TEXT("VCFauneVues="), Fichier);
		if (const TSharedPtr<FJsonObject> O = LireJson(FPaths::ProjectDir() / TEXT("Data/bayou") / Fichier); O.IsValid())
			for (const auto& V : O->GetArrayField(TEXT("vues"))) Vues.Add(V->AsObject());
		FString Seules;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCFauneSeules="), Seules, false))
		{
			TArray<FString> N; Seules.ParseIntoArray(N, TEXT(","));
			Vues.RemoveAll([&](const TSharedPtr<FJsonObject>& X) { const FString Nom = X->GetStringField(TEXT("nom")); return !N.ContainsByPredicate([&](const FString& M) { return Nom.MatchesWildcard(M); }); });
		}
	}
}

void UVCFauneSousSysteme::Deinitialize()
{
	Super::Deinitialize();
}

UAnimSequence* UVCFauneSousSysteme::Sequence(int32 Esp, FName Clip)
{
	const FString Id = Especes[Esp].Id.ToString(), Cle = Id + TEXT("/") + Clip.ToString();
	if (TObjectPtr<UAnimSequence>* S = Sequences.Find(Cle)) return S->Get();
	const FString N = FString::Printf(TEXT("SK_%s%s"), *Id, *Clip.ToString());
	UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Faune/%s/SK_%s/SkeletalMeshes/%s.%s"), *Id, *Id, *N, *N), nullptr, LOAD_NoWarn);
	if (!S) UE_LOG(LogVCFaune, Warning, TEXT("clip absent : %s"), *Cle);
	Sequences.Add(Cle, S);
	return S;
}

bool UVCFauneSousSysteme::Charger()
{
	const TSharedPtr<FJsonValue> Fiche = VCBayouRepere::Fiche(TEXT("vie"), TEXT("faune"));
	if (!Fiche.IsValid()) { UE_LOG(LogVCFaune, Display, TEXT("fiche du bayou sans « faune » : aucune bête")); return false; }
	const TSharedPtr<FJsonObject> Place = Fiche->AsObject();
	// le référentiel du dépôt d'abord ; une copie dans Data/bayou pour un jeu empaqueté
	FString Racine = FPaths::ProjectDir() / TEXT("../../data/faune");
	if (!FPaths::FileExists(Racine / TEXT("referentiel.json"))) Racine = FPaths::ProjectDir() / TEXT("Data/bayou/faune");
	const TSharedPtr<FJsonObject> Ref = LireJson(Racine / TEXT("referentiel.json")), Catalogue = LireJson(Racine / TEXT("sons.json"));
	if (!Ref.IsValid()) { UE_LOG(LogVCFaune, Warning, TEXT("référentiel illisible (%s)"), *Racine); return false; }
	if (Catalogue.IsValid())
		for (const auto& S : Catalogue->GetObjectField(TEXT("sons"))->Values) PorteeSon.Add(FString(S.Key), int32(Nombre(S.Value->AsObject(), TEXT("portee_m"), 8.f)));
	if (CVarVolumeFaune.GetValueOnGameThread() < 0.f) CVarVolumeFaune->Set(Nombre(Place, TEXT("volume"), 0.35f));

	const TSharedPtr<FJsonObject> Animaux = Ref->GetObjectField(TEXT("animaux"));
	FActorSpawnParameters SP; SP.ObjectFlags |= RF_Transient;
	Porteur = GetWorld()->SpawnActor<AVCBayouPorteur>(SP);
	for (const auto& V : Place->GetArrayField(TEXT("betes")))
	{
		const TSharedPtr<FJsonObject> O = V->AsObject();
		const FString Id = O->GetStringField(TEXT("espece")), Nom = O->GetStringField(TEXT("nom"));
		USkeletalMesh* Maillage = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("/Game/Faune/%s/SK_%s/SkeletalMeshes/SK_%s.SK_%s"), *Id, *Id, *Id, *Id), nullptr, LOAD_NoWarn);
		const TSharedPtr<FJsonObject>* A = nullptr;
		if (!Maillage || !Animaux->TryGetObjectField(Id, A)) { UE_LOG(LogVCFaune, Warning, TEXT("bête non importée ou hors référentiel : %s"), *Id); continue; }
		int32 E = Especes.IndexOfByPredicate([&](const FVCEspeceFaune& X) { return X.Id == FName(*Id); });
		if (E == INDEX_NONE)
		{
			E = Especes.AddDefaulted();
			FVCEspeceFaune& Es = Especes[E];
			Es.Id = FName(*Id);
			Es.Rayon = Nombre((*A)->GetObjectField(TEXT("capsule")), TEXT("rayon_m"), 0.2f);
			Es.Fuite = Nombre((*A)->GetObjectField(TEXT("fuite")), TEXT("distance_m"), 0.f);
			Es.Approche = Nombre((*A)->GetObjectField(TEXT("personnages")), TEXT("approche_m"), 1.f);
			for (const auto& C : (*A)->GetObjectField(TEXT("animations"))->Values)
			{
				const TSharedPtr<FJsonObject> Q = C.Value->AsObject();
				FVCInfoClip& I = Es.Clips.Add(FName(*FString(C.Key)));
				I.Duree = Nombre(Q, TEXT("duree_s"), 1.f);
				I.Vitesse = Nombre(Q, TEXT("vitesse_m_s"), 0.f);
				I.bBoucle = Q->GetBoolField(TEXT("boucle"));
				for (const auto& Ev : Q->GetArrayField(TEXT("evenements")))
				{
					const FVCEvenement N{ Nombre(Ev->AsObject(), TEXT("temps_s"), 0.f), FName(*Ev->AsObject()->GetStringField(TEXT("nom"))) };
					if (!I.Ev.ContainsByPredicate([&](const FVCEvenement& X) { return X.Nom == N.Nom && FMath::IsNearlyEqual(X.T, N.T, 0.01f); })) I.Ev.Add(N);
				}
			}
			for (const auto& P : (*A)->GetObjectField(TEXT("activites"))->Values)
			{
				FString De, Au; if (!FString(P.Key).Split(TEXT("-"), &De, &Au)) continue;
				FVCPlage& Pl = Es.Activites.AddDefaulted_GetRef();
				Pl.De = FCString::Atof(*De); Pl.A = FCString::Atof(*Au);
				for (const auto& C : P.Value->AsObject()->Values) Pl.Choix.Add({ FName(*FString(C.Key)), float(C.Value->AsNumber()) });
			}
			// déplacements que portent les clips d'envol et d'atterrissage (le jeu décale l'origine aux raccords)
			const FName Vol = Es.Id == HERON ? FName(TEXT("vol_battu")) : FName(TEXT("vol_court"));
			if (Es.Id == HERON || Es.Id == POULE)
			{
				const UAnimSequence *Dec = Sequence(E, TEXT("envol")), *V0 = Sequence(E, Vol), *Att = Sequence(E, TEXT("atterrissage"));
				if (Dec && V0 && Att)
				{
					const FVector B0 = OsAu(V0, TEXT("bassin"), 0.f);
					const FVector D = OsAu(Dec, TEXT("bassin"), Dec->GetPlayLength()) - B0, F = OsAu(Att, TEXT("bassin"), 0.f) - B0;
					Es.Envol = FVector2D(D.X, D.Z) / 100.0; Es.Pose = FVector2D(F.X, F.Z) / 100.0;
					UE_LOG(LogVCFaune, Display, TEXT("%s : envol %.2f m en avant, %.2f de haut ; pose %.2f, %.2f"), *Id, Es.Envol.X, Es.Envol.Y, Es.Pose.X, Es.Pose.Y);
				}
			}
		}
		FVCIndividu B;
		B.Nom = Nom; B.Esp = E; B.Fiche = O;
		Couple(O, TEXT("p"), B.Chez);
		if (!Couple(O, TEXT("nuit"), B.Nuit)) B.Nuit = B.Chez;
		B.CapChez = FMath::DegreesToRadians(Nombre(O, TEXT("cap"), 0.f));
		B.Rayon = Nombre(O, TEXT("rayon"), 6.f);

		USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur, FName(*Nom), RF_Transient);
		C->SetMobility(EComponentMobility::Movable);
		C->SetSkeletalMeshAsset(Maillage);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetCanEverAffectNavigation(false);
		C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPose;          // la phase doit avancer hors champ (événements, raccords)
		C->SetBoundsScale(1.5f);
		C->SetupAttachment(Porteur->GetRootComponent());
		C->RegisterComponent();
		C->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		C->SetAnimInstanceClass(UVCAnimauxAnim::StaticClass());
		FString Robe; O->TryGetStringField(TEXT("robe"), Robe);
		if (!Robe.IsEmpty())
		{
			const FString N = FString::Printf(TEXT("MI_%s_%s"), *Id, *Robe);
			if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Faune/%s/%s.%s"), *Id, *N, *N), nullptr, LOAD_NoWarn))
			{
				const TArray<FSkeletalMaterial>& Ms = Maillage->GetMaterials();
				for (int32 k = 0; k < Ms.Num(); ++k)
					if (Ms[k].MaterialInterface && Ms[k].MaterialInterface->GetName() == TEXT("MI_") + Id) C->SetMaterial(k, M);
			}
			else UE_LOG(LogVCFaune, Warning, TEXT("robe absente : %s"), *N);
		}
		B.C = C;
		B.An = Cast<UVCAnimauxAnim>(C->GetAnimInstance());
		Comps.Add(C);
		if (Especes[E].Id == CHIEN || Especes[E].Id == GATOR)          // les deux seules assez grosses pour arrêter le promeneur
		{
			const bool bG = Especes[E].Id == GATOR;
			UCapsuleComponent* K = NewObject<UCapsuleComponent>(Porteur, NAME_None, RF_Transient);
			K->SetMobility(EComponentMobility::Movable);
			K->InitCapsuleSize(bG ? 28.f : 22.f, bG ? 160.f : 38.f);
			K->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			K->SetCollisionResponseToAllChannels(ECR_Ignore);
			K->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
			K->SetCanEverAffectNavigation(false);
			K->SetupAttachment(Porteur->GetRootComponent());
			K->RegisterComponent();
			B.Capsule = K;
			Capsules.Add(K);
		}
		Betes.Add(B);
	}
	for (const FVCIndividu& B : Betes) Remettre(B.Nom);
	UE_LOG(LogVCFaune, Display, TEXT("%d bêtes du secteur d'essai, référentiel %s"), Betes.Num(), *Racine);
	return Betes.Num() > 0;
}

int32 UVCFauneSousSysteme::Trouver(const FString& Nom) const
{
	return Betes.IndexOfByPredicate([&](const FVCIndividu& B) { return B.Nom == Nom; });
}

void UVCFauneSousSysteme::Activer(bool b)
{
	bActif = b;
	for (const FVCIndividu& B : Betes)
	{
		if (B.C.IsValid()) B.C->SetVisibility(b);
		if (B.Capsule.IsValid()) B.Capsule->SetCollisionEnabled(b ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
}

// ------------------------------------------------------------------ monde
float UVCFauneSousSysteme::Sol(const FVCIndividu& B, double X, double Y, double ZRef) const
{
	UWorld* W = GetWorld();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCFaune), true);
	Q.AddIgnoredActor(Porteur);
	if (Bayou.IsValid()) Q.AddIgnoredActor(Bayou->Acteur());
	if (const APlayerController* PC = W->GetFirstPlayerController()) Q.AddIgnoredActor(PC->GetPawn());
	FHitResult H;
	const float Fond = Bayou.IsValid() ? Bayou->Sol(X, Y) : 0.f;
	if (!W->LineTraceSingleByChannel(H, Ue(FVector(X, Y, ZRef + 0.9)), Ue(FVector(X, Y, ZRef - 3.5)), ECC_Pawn, Q)) return Fond;
	const float Z = Plan(H.ImpactPoint).Z;
	// la nappe d'eau arrête le rayon : sous elle, c'est le fond qui porte (les pattes du héron sont dans l'eau)
	return Fond < -0.02f && Z <= 0.04f && Z > Fond ? Fond : Z;
}

bool UVCFauneSousSysteme::Permis(const FVCIndividu& B, const FVector& Ou, float& Z) const
{
	const FName E = Especes[B.Esp].Id;
	Z = Sol(B, Ou.X, Ou.Y, B.P.Z);
	if (E == POULE)          // pas d'eau, et 40 cm de marge au bord
	{
		if (Z < 0.02f) return false;
		if (Bayou.IsValid()) for (int32 k = 0; k < 4; ++k) if (Bayou->Sol(Ou.X + (k == 0) * 0.4 - (k == 1) * 0.4, Ou.Y + (k == 2) * 0.4 - (k == 3) * 0.4) < -0.03f) return false;
		return FMath::Abs(Z - B.P.Z) <= 0.2f;
	}
	if (E == HERON) return Z > -0.4f && FMath::Abs(Z - B.P.Z) <= 0.25f;
	if (E == GATOR) return FMath::Abs(Z - B.P.Z) <= 0.2f;
	return Z > -0.3f && FMath::Abs(Z - B.P.Z) <= 0.35f;          // chien : à gué
}

bool UVCFauneSousSysteme::Barre(const FVCIndividu& B, const FVector& De, const FVector& A) const
{
	if (Bayou.IsValid() && Bayou->Tronc(A.X, A.Y)) return true;
	const float R = Especes[B.Esp].Rayon;
	const double Avant = FVector::Dist2D(De, Joueur), Apres = FVector::Dist2D(A, Joueur);
	if (Apres < R + 0.45 && Apres < Avant && FMath::Abs(Joueur.Z - De.Z) < 2.0) return true;
	const float r = FMath::Clamp(R * 0.75f, 0.07f, 0.22f);
	const FVector H(0, 0, r + 0.1);
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCFaune), true);
	Q.AddIgnoredActor(Porteur);
	if (Bayou.IsValid()) Q.AddIgnoredActor(Bayou->Acteur());
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController()) Q.AddIgnoredActor(PC->GetPawn());
	FHitResult T;
	return GetWorld()->SweepSingleByChannel(T, Ue(De + H), Ue(FVector(A.X, A.Y, De.Z) + H), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(r * 100.f), Q) && !T.bStartPenetrating;
}

bool UVCFauneSousSysteme::Point(const FVCIndividu& B, const FVector& Centre, float RMin, float RMax, FVector& Sortie)
{
	for (int32 Essai = 0; Essai < 12; ++Essai)
	{
		const float A = Hasard.FRandRange(0.f, TWO_PI), R = Hasard.FRandRange(RMin, RMax);
		const FVector Q(Centre.X + R * FMath::Cos(A), Centre.Y + R * FMath::Sin(A), B.P.Z);
		const float Z = Sol(B, Q.X, Q.Y, B.P.Z);
		if (FMath::Abs(Z - B.P.Z) > 0.6f) continue;
		const FName E = Especes[B.Esp].Id;
		if (E == HERON ? (Z < -0.33f || Z > 0.1f) : E == POULE ? Z < 0.1f : Z < 0.05f) continue;
		if (Barre(B, B.P, Q)) continue;
		Sortie = FVector(Q.X, Q.Y, Z);
		return true;
	}
	return false;
}

// ------------------------------------------------------------------ programme
const FVCInfoClip* UVCFauneSousSysteme::Info(const FVCIndividu& B, FName Clip) const { return Especes[B.Esp].Clips.Find(Clip); }

void UVCFauneSousSysteme::J(FVCIndividu& B, const TCHAR* Clip, float Duree, float Fondu)
{
	const FVCInfoClip* I = Info(B, Clip);
	if (!I) return;
	FVCPas P; P.G = FVCPas::Joue; P.Clip = Clip; P.Fondu = Fondu;
	P.Duree = I->bBoucle ? (Duree > 0.f ? Duree : I->Duree) : I->Duree;
	B.File.Add(P);
}

void UVCFauneSousSysteme::V(FVCIndividu& B, const FVector& Cible, const TCHAR* Clip, float Vitesse, FName Marque)
{
	const FVCInfoClip* I = Info(B, Clip);
	if (!I) return;
	FVCPas P; P.G = FVCPas::Va; P.Clip = Clip; P.Cible = Cible; P.Vitesse = Vitesse > 0.f ? Vitesse : I->Vitesse; P.Marque = Marque;
	B.File.Add(P);
}

void UVCFauneSousSysteme::Vers(FVCIndividu& B, FVCPas::EGenre G, const FVector& Cible, const TCHAR* Clip, float Duree, float Vitesse)
{
	const FVCInfoClip* I = Info(B, Clip);
	if (!I) return;
	FVCPas P; P.G = G; P.Clip = Clip; P.Cible = Cible; P.Duree = Duree > 0.f ? Duree : I->Duree; P.Vitesse = Vitesse > 0.f ? Vitesse : I->Vitesse;
	if (Parmi(P.Clip, { TEXT("vol_battu"), TEXT("vol_plane"), TEXT("vol_court") })) P.Fondu = P.Clip == TEXT("vol_plane") ? 0.5f : 0.f;
	if (P.Clip == TEXT("atterrissage")) P.Fondu = 0.f;
	B.File.Add(P);
}

/** Envol vers Arrivee (origine au sol) : décollage, vol, atterrissage. Les clips portent la montée et la descente : l'origine est décalée aux raccords. */
void UVCFauneSousSysteme::Envoler(FVCIndividu& B, const FVector& Arrivee)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	FVector D = Arrivee - B.P; D.Z = 0;
	const double L = D.Size();
	if (L < 1.0) return;
	D /= L;
	const float Cap = FMath::Atan2(D.Y, D.X);
	FVCPas P;
	P.G = FVCPas::Glisse; P.Clip = TEXT("envol"); P.Duree = E.Clips.FindRef(TEXT("envol")).Duree; P.Fondu = 0.2f; P.Cible = B.P + D; P.Marque = TEXT("envol");
	B.File.Add(P);
	const FVector Fin = Arrivee + D * E.Pose.X + FVector(0, 0, E.Pose.Y);          // origine du vol au début de l'atterrissage
	if (E.Id == HERON)
	{
		const FVector Depart = B.P + D * E.Envol.X + FVector(0, 0, E.Envol.Y);
		const double Reste = FVector::Dist2D(Depart, Fin);
		if (Reste > 14.0)
		{
			const FVector M = FMath::Lerp(Depart, Fin, 1.0 - 9.0 / Reste);
			Vers(B, FVCPas::Vol, FVector(M.X, M.Y, Fin.Z + 0.8), TEXT("vol_battu"));
		}
		Vers(B, FVCPas::Vol, Fin, TEXT("vol_plane"), 0.f, Reste > 14.0 ? 6.5f : 7.5f);
	}
	else Vers(B, FVCPas::Vol, Fin, TEXT("vol_court"), 0.f, 2.6f);
	Vers(B, FVCPas::Glisse, Arrivee, TEXT("atterrissage"));
	B.File.Last().Marque = TEXT("pose");
	B.File.Last().Cible.Z = Arrivee.Z;
	UE_LOG(LogVCFaune, Log, TEXT("%s : envol vers %.1f, %.1f (%.0f m, cap %.0f)"), *B.Nom, Arrivee.X, Arrivee.Y, L, FMath::RadiansToDegrees(Cap));
}

void UVCFauneSousSysteme::Choisir(FVCIndividu& B)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	B.Reaction = NAME_None;
	for (const FVCPlage& P : E.Activites)
	{
		const bool bDedans = P.De <= P.A ? (Heure >= P.De && Heure < P.A) : (Heure >= P.De || Heure < P.A);
		if (!bDedans) continue;
		float Somme = 0.f; for (const auto& C : P.Choix) Somme += C.Value;
		float T = Hasard.FRandRange(0.f, Somme);
		for (const auto& C : P.Choix) if ((T -= C.Value) <= 0.f) { Programme(B, C.Key); return; }
		if (P.Choix.Num()) { Programme(B, P.Choix.Last().Key); return; }
	}
	// hors des plages (poules après 19 h…) : au repos
	Programme(B, E.Id == POULE ? FName(TEXT("perchoir_dort")) : FName(TEXT("repos")));
}

void UVCFauneSousSysteme::Programme(FVCIndividu& B, FName A)
{
	const FName E = Especes[B.Esp].Id;
	auto Entre = [&](float Min, float Max) { return Hasard.FRandRange(Min, Max); };
	auto Une = [&](float P) { return Hasard.FRand() < P; };
	const bool bCouche = Couche(E, B.Clip), bAssis = E == CHIEN && Assis(B.Clip);
	const bool bContinue = A == B.Activite;
	B.Activite = A;
	if (CVarJournalFaune.GetValueOnGameThread()) UE_LOG(LogVCFaune, Display, TEXT("%s : %s (%.1f, %.1f, %.2f)"), *B.Nom, *A.ToString(), B.P.X, B.P.Y, B.P.Z);
	FVector Q;
	const bool bPres = FVector::Dist2D(B.P, B.Chez) < B.Rayon * 1.3f;

	if (E == CHIEN)
	{
		const bool bGardeCouche = bCouche && (A == TEXT("dort") || A == TEXT("couche"));
		if (bCouche && !bGardeCouche) J(B, TEXT("couche_debout"));
		if (bAssis && A != TEXT("assis") && A != TEXT("gratte")) J(B, TEXT("assis_debout"));
		if (!bPres && !bGardeCouche) V(B, B.Chez, TEXT("trot"));
		if (A == TEXT("trotte"))
		{
			for (int32 k = 0, n = 1 + Hasard.RandRange(0, 2); k < n; ++k) if (Point(B, B.Chez, 2.f, B.Rayon, Q)) V(B, Q, Une(0.5f) ? TEXT("trot") : TEXT("marche"));
			J(B, TEXT("debout"), Entre(2.f, 6.f));
		}
		else if (A == TEXT("flaire"))
		{
			if (Point(B, B.Chez, 1.5f, B.Rayon, Q)) V(B, Q, TEXT("marche_flaire"));
			J(B, TEXT("flaire"), Entre(4.f, 9.f));
			if (Point(B, B.Chez, 1.f, B.Rayon, Q)) V(B, Q, TEXT("marche"));
		}
		else if (A == TEXT("assis"))
		{
			if (!bAssis) J(B, TEXT("debout_assis"));
			J(B, TEXT("assis"), Entre(10.f, 24.f));
		}
		else if (A == TEXT("gratte"))
		{
			if (!bAssis) J(B, TEXT("debout_assis"));
			J(B, TEXT("gratte"));
			J(B, TEXT("assis"), Entre(3.f, 8.f));
		}
		else if (A == TEXT("couche") || A == TEXT("dort"))
		{
			if (!bGardeCouche) J(B, TEXT("debout_couche"));
			if (A == TEXT("dort"))
			{
				if (B.Clip != TEXT("dort")) J(B, TEXT("couche"), 4.f);
				J(B, TEXT("dort"), Entre(30.f, 70.f), 1.0f);
			}
			else
			{
				J(B, TEXT("couche"), Entre(10.f, 25.f), 0.8f);
				if (Une(0.3f)) { J(B, TEXT("leche_patte"), 6.f); J(B, TEXT("couche"), 8.f); }
			}
		}
		else if (A == TEXT("joue"))
		{
			J(B, TEXT("joie"), 3.6f);
			for (int32 k = 0; k < 2; ++k) if (Point(B, B.Chez, 3.f, B.Rayon, Q)) V(B, Q, TEXT("galop"));
			J(B, TEXT("debout"), 3.f);
		}
		else
		{
			J(B, TEXT("debout"), Entre(4.f, 8.f));
			if (Une(0.5f)) J(B, TEXT("regarde"), 6.f);
			if (Une(0.2f)) J(B, Une(0.5f) ? TEXT("ebroue") : TEXT("etire"));
		}
	}
	else if (E == POULE)
	{
		const bool bGarde = bCouche && (A == TEXT("perchoir_dort") || A == TEXT("couche"));
		if (bCouche && !bGarde) J(B, TEXT("se_lever"));
		if (A == TEXT("perchoir_dort"))          // pas de perchoir sûr au village : elles dorment à terre, à l'abri
		{
			if (FVector::Dist2D(B.P, B.Nuit) > 1.2 && !bGarde) V(B, B.Nuit, TEXT("marche"));
			if (!bGarde) J(B, TEXT("se_coucher"));
			J(B, TEXT("dormir"), Entre(60.f, 120.f), 0.8f);
			return;
		}
		if (!bPres) V(B, B.Chez, TEXT("course"));
		if (A == TEXT("picorer") || A == TEXT("marche"))
		{
			if (Point(B, B.Chez, A == TEXT("marche") ? 1.f : 0.3f, A == TEXT("marche") ? B.Rayon : 2.f, Q)) V(B, Q, TEXT("marche"));
			if (A == TEXT("picorer")) J(B, TEXT("picorer"), Entre(3.f, 9.f));
			else { J(B, TEXT("repos"), Entre(1.f, 3.f)); if (Une(0.5f)) J(B, TEXT("regarde"), 3.2f); }
		}
		else if (A == TEXT("gratter")) { J(B, TEXT("gratter"), Entre(3.f, 7.f)); J(B, TEXT("picorer"), Entre(2.f, 4.f)); }
		else if (A == TEXT("boire")) J(B, TEXT("boire"), 4.8f);
		else if (A == TEXT("toilette")) J(B, TEXT("toilette"), Entre(4.6f, 9.2f));
		else if (A == TEXT("chant_de_ponte")) J(B, TEXT("chant_de_ponte"), 3.f);
		else if (A == TEXT("couve") || A == TEXT("couche"))
		{
			if (!bGarde) J(B, TEXT("se_coucher"));
			J(B, TEXT("couche"), Entre(12.f, 30.f), 0.5f);
		}
		else if (A == TEXT("bain_de_poussiere"))
		{
			J(B, TEXT("se_coucher"));
			J(B, TEXT("bain_de_poussiere"), Entre(8.f, 16.f), 0.5f);
			J(B, TEXT("se_lever"));
			J(B, TEXT("ebroue"));
		}
		else
		{
			J(B, TEXT("repos"), Entre(3.f, 7.f));
			if (Une(0.3f)) J(B, Une(0.5f) ? TEXT("caquet") : TEXT("ebroue"));
		}
	}
	else if (E == HERON)
	{
		if (A == TEXT("guet")) J(B, TEXT("guet"), Entre(12.f, 35.f), 0.8f);
		else if (A == TEXT("marche_guet"))
		{
			if (Point(B, B.P, 0.8f, 2.5f, Q)) V(B, Q, TEXT("marche_guet"));
			J(B, TEXT("guet"), Entre(5.f, 12.f), 0.8f);
		}
		else if (A == TEXT("marche")) { if (Point(B, B.P, 1.f, 3.f, Q)) V(B, Q, TEXT("marche")); J(B, TEXT("repos"), 4.f, 0.8f); }
		else if (A == TEXT("peche")) { J(B, TEXT("guet"), 4.f, 0.8f); J(B, TEXT("peche")); J(B, TEXT("repos"), 3.f); }
		else if (A == TEXT("repos_une_patte")) J(B, TEXT("repos_une_patte"), Entre(18.f, 45.f), 1.2f);
		else if (A == TEXT("toilette")) J(B, TEXT("toilette"), 12.f, 0.8f);
		else if (A == TEXT("dormir")) J(B, TEXT("dormir"), Entre(30.f, 80.f), 1.5f);
		else if (A == TEXT("cri")) { J(B, TEXT("cri"), 2.2f); J(B, TEXT("repos"), 6.f); }
		else J(B, TEXT("repos"), Entre(8.f, 20.f), 0.8f);
	}
	else          // alligator
	{
		FVector Bord = B.Chez, Eau = B.Chez;
		Couple(B.Fiche, TEXT("bord"), Bord); Couple(B.Fiche, TEXT("eau"), Eau);
		const bool bDEau = A == TEXT("flotte") || A == TEXT("nage") || A == TEXT("au_fond") || A == TEXT("mugit_dans_l_eau") || A == TEXT("plonge");
		if (bDEau && !B.bEau)
		{
			if (bCouche) J(B, TEXT("se_dresse"));
			V(B, Bord, TEXT("marche_haute"), 0.f, TEXT("bord"));
			J(B, TEXT("se_couche"));
			Vers(B, FVCPas::Glisse, FVector(Eau.X, Eau.Y, 0), TEXT("glisse_a_l_eau"));
		}
		if (!bDEau && B.bEau)
		{
			Vers(B, FVCPas::Nage, FVector(Eau.X, Eau.Y, 0), TEXT("nage"), 0.f, 0.55f);
			Vers(B, FVCPas::Glisse, Bord, TEXT("sort_de_l_eau"));
			J(B, TEXT("se_dresse"));
			V(B, B.Chez + FVector(FMath::Cos(B.CapChez), FMath::Sin(B.CapChez), 0) * -1.6, TEXT("marche_haute"));
			V(B, B.Chez, TEXT("marche_haute"));
			J(B, TEXT("se_couche"));
		}
		if (A == TEXT("nage"))
		{
			const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
			if (B.Fiche->TryGetArrayField(TEXT("nage"), L) && L->Num())
				for (int32 k = 0, n = 1 + Hasard.RandRange(0, 1); k < n; ++k)
				{
					const auto& Pt = (*L)[Hasard.RandRange(0, L->Num() - 1)]->AsArray();
					Vers(B, FVCPas::Nage, FVector(Pt[0]->AsNumber(), Pt[1]->AsNumber(), 0), TEXT("nage"), 0.f, 0.5f);
				}
			J(B, TEXT("flotte"), Entre(8.f, 20.f), 0.8f);
		}
		else if (A == TEXT("flotte")) J(B, TEXT("flotte"), Entre(18.f, 45.f), 0.8f);
		else if (A == TEXT("au_fond")) { J(B, TEXT("plonge")); J(B, TEXT("au_fond"), Entre(25.f, 60.f), 0.f); J(B, TEXT("remonte"), 0.f, 0.f); J(B, TEXT("flotte"), 8.f); }
		else if (A == TEXT("mugit_dans_l_eau")) { J(B, TEXT("mugit_dans_l_eau"), 10.f); J(B, TEXT("flotte"), 8.f); }
		else if (A == TEXT("chauffe_gueule_ouverte")) J(B, TEXT("chauffe_gueule_ouverte"), Entre(30.f, 70.f), 1.5f);
		else if (A == TEXT("dort")) J(B, TEXT("dort"), Entre(30.f, 70.f), 1.5f);
		else if (A != TEXT("plonge"))
		{
			J(B, TEXT("repos"), Entre(20.f, 50.f), 1.f);
			if (Une(0.3f)) J(B, Une(0.5f) ? TEXT("baille") : TEXT("se_gratte"));
		}
	}
}

void UVCFauneSousSysteme::Couper(FVCIndividu& B)
{
	B.File.Reset();
	B.bPas = false;
}

void UVCFauneSousSysteme::Reagir(FVCIndividu& B, float Dt)
{
	const FName E = Especes[B.Esp].Id;
	B.Calme -= Dt;
	B.DepuisReaction += Dt;
	const double DJ = FVector::Dist2D(B.P, Joueur);
	const bool bMemeEtage = FMath::Abs(Joueur.Z - B.P.Z) < 2.2;
	const FVector Loin = (B.P - Joueur).GetSafeNormal2D();
	const FVCIndividu* Chien = nullptr; const FVCIndividu* Gator = nullptr;
	double DC = 1e9, DG = 1e9;
	for (const FVCIndividu& O : Betes)
	{
		if (&O == &B) continue;
		const double D = FVector::Dist2D(B.P, O.P);
		if (Especes[O.Esp].Id == CHIEN && D < DC) { DC = D; Chien = &O; }
		if (Especes[O.Esp].Id == GATOR && D < DG && O.Clip != TEXT("au_fond") && O.Clip != TEXT("nage_sous_eau")) { DG = D; Gator = &O; }
	}
	// les yeux sur celui qui approche
	B.Regard = 0.f;
	if ((E == CHIEN || E == POULE) && DJ < (E == CHIEN ? 6.0 : 3.5) && bMemeEtage && Parmi(B.Clip, { TEXT("debout"), TEXT("assis"), TEXT("couche"), TEXT("repos"), TEXT("joie") }))
	{
		const float A = FMath::FindDeltaAngleRadians(B.Cap, FMath::Atan2(Joueur.Y - B.P.Y, Joueur.X - B.P.X));
		if (FMath::Abs(A) < 2.2f) B.Regard = FMath::Clamp(-FMath::RadiansToDegrees(A), -75.f, 75.f);
	}
	if (B.bVol) return;

	if (E == CHIEN)
	{
		if (Gator && DG < 8.0 && B.Reaction != TEXT("alligator") && B.Calme <= 0.f)
		{
			const bool bCouche = Couche(E, B.Clip), bAssis = Assis(B.Clip);
			Couper(B);
			B.Reaction = TEXT("alligator"); B.Calme = 14.f; B.DepuisReaction = 0.f;
			B.Cap = FMath::Atan2(Gator->P.Y - B.P.Y, Gator->P.X - B.P.X);
			if (bCouche) J(B, TEXT("couche_debout")); else if (bAssis) J(B, TEXT("assis_debout"));
			J(B, TEXT("alerte"), 2.f); J(B, TEXT("aboie"), 4.2f); J(B, TEXT("grogne"));
		}
		else if (DJ < Especes[B.Esp].Approche && bMemeEtage && B.Calme <= 0.f && B.Reaction == NAME_None)
		{
			const bool bCouche = Couche(E, B.Clip), bAssis = Assis(B.Clip);
			Couper(B);
			B.Reaction = TEXT("joueur"); B.DepuisReaction = 0.f;
			if (bCouche) J(B, TEXT("couche_debout")); else if (bAssis) J(B, TEXT("assis_debout"));
			if (VitesseJoueur > 3.6f)
			{
				J(B, TEXT("alerte"), 1.2f); J(B, TEXT("aboie"), 2.8f); J(B, TEXT("regarde"), 3.f);
				B.Calme = 12.f;
			}
			else
			{
				const FVector But = Joueur + Loin * 1.15;
				V(B, FVector(But.X, But.Y, B.P.Z), DJ > 2.5 ? TEXT("trot") : TEXT("marche"), 0.f, TEXT("joueur"));
				J(B, TEXT("renifle"), 3.f); J(B, TEXT("aboie"), 1.4f); J(B, TEXT("joie"), 3.6f);
				J(B, TEXT("debout_assis")); J(B, TEXT("assis"), 10.f);
				B.Calme = 35.f;
			}
		}
	}
	else if (E == POULE)
	{
		const bool bPanique = bMemeEtage && ((DJ < Especes[B.Esp].Fuite && (VitesseJoueur > 0.4f || DJ < 1.0) && !(bAccroupi && VitesseJoueur < 1.f))) ;
		const bool bChien = Chien && DC < 1.3 && Chien->V > 0.5f;
		if ((bPanique || bChien) && B.Calme <= 0.f)
		{
			const bool bCouche = Couche(E, B.Clip);
			const FVector Source = bPanique ? Joueur : Chien->P;
			const FVector Dir = (B.P - Source).GetSafeNormal2D();
			const float Base = FMath::Atan2(Dir.Y, Dir.X);
			Couper(B);
			B.Reaction = TEXT("fuite"); B.Calme = 1.6f; B.DepuisReaction = 0.f;
			if (bCouche) J(B, TEXT("se_lever"));
			FVector But = B.P; bool bTrouve = false;
			for (const float Ec : { 0.f, 0.6f, -0.6f, 1.3f, -1.3f, 2.1f, -2.1f })
			{
				const float A = Base + Ec + Hasard.FRandRange(-0.25f, 0.25f), R = Hasard.FRandRange(2.5f, 4.f);
				const FVector Q(B.P.X + R * FMath::Cos(A), B.P.Y + R * FMath::Sin(A), B.P.Z);
				const float Z = Sol(B, Q.X, Q.Y, B.P.Z);
				if (Z > 0.08f && FMath::Abs(Z - B.P.Z) < 0.5f && !Barre(B, B.P, Q)) { But = FVector(Q.X, Q.Y, Z); bTrouve = true; break; }
			}
			if (!bTrouve) { J(B, TEXT("cri_alarme"), 1.5f, 0.15f); return; }
			if (bPanique && DJ < 1.0 && VitesseJoueur > 1.5f) Envoler(B, But);
			else V(B, But, VitesseJoueur > 2.5f || bChien ? TEXT("fuite") : TEXT("course"));
			J(B, TEXT("alerte"), 2.f, 0.25f); if (Hasard.FRand() < 0.4f) J(B, TEXT("caquet"), 2.f);
		}
		else if (bAccroupi && VitesseJoueur < 0.3f && DJ < 3.0 && bMemeEtage && B.Reaction == NAME_None && B.Calme <= 0.f)
		{
			Couper(B);
			B.Reaction = TEXT("grain"); B.Calme = 20.f;
			const FVector But = Joueur + Loin * 0.45;
			if (Couche(E, B.Clip)) J(B, TEXT("se_lever"));
			V(B, FVector(But.X, But.Y, B.P.Z), TEXT("marche"), 0.f, TEXT("joueur"));
			J(B, TEXT("manger_dans_la_main"), 9.f);
		}
	}
	else if (E == HERON)
	{
		const float Seuil = bAccroupi && VitesseJoueur < 0.5f ? Especes[B.Esp].Fuite * 0.5f : Especes[B.Esp].Fuite;
		const bool bChien = Chien && DC < 6.0 && Chien->V > 0.5f;          // un héron de village ne craint que le chien qui lui court après
		if ((DJ < Seuil || bChien) && B.Reaction != TEXT("fuite") && B.Calme <= 0.f)
		{
			const FVector Peur = DJ < Seuil ? Joueur : Chien->P;
			// le poste le plus sûr parmi ceux à bonne distance
			FVector But = B.Chez; double Mieux = -1e9;
			const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
			if (B.Fiche->TryGetArrayField(TEXT("postes"), L))
				for (const auto& Val : *L)
				{
					const auto& Pt = Val->AsArray();
					const FVector Q(Pt[0]->AsNumber(), Pt[1]->AsNumber(), 0);
					const double D = FVector::Dist2D(Q, B.P), S = FVector::Dist2D(Q, Peur);
					const double Note = FMath::Min(S, 80.0) - (D < 35.0 ? 100.0 : 0.0) - (D > 120.0 ? 100.0 : 0.0) + Hasard.FRandRange(0.f, 10.f);
					if (Note > Mieux) { Mieux = Note; But = Q; }
				}
			But.Z = Bayou.IsValid() ? Bayou->Sol(But.X, But.Y) : 0.f;
			Couper(B);
			B.Reaction = TEXT("fuite"); B.Calme = 8.f; B.DepuisReaction = 0.f;
			J(B, TEXT("alerte"), DJ < Seuil * 0.6 ? 0.5f : 1.3f, 0.3f);
			Envoler(B, But);
			J(B, TEXT("repos"), 4.f, 0.6f); J(B, TEXT("alerte"), 3.f, 0.6f);
		}
	}
	else          // alligator
	{
		const bool bSousEau = Parmi(B.Clip, { TEXT("plonge"), TEXT("au_fond"), TEXT("remonte"), TEXT("nage_sous_eau"), TEXT("glisse_a_l_eau") });
		if (DJ < Especes[B.Esp].Fuite && FMath::Abs(Joueur.Z - B.P.Z) < 3.0 && B.Reaction != TEXT("fuite") && !bSousEau && B.Calme <= 0.f)
		{
			const bool bDebout = !Couche(E, B.Clip);
			Couper(B);
			B.Reaction = TEXT("fuite"); B.Calme = 10.f; B.DepuisReaction = 0.f;
			if (!B.bEau)
			{
				if (DJ < 3.0) { if (bDebout) J(B, TEXT("se_couche")); J(B, TEXT("souffle_menace")); if (DJ < 2.2) J(B, TEXT("attaque")); if (!bDebout) J(B, TEXT("se_dresse")); }
				else { if (bDebout) J(B, TEXT("se_couche")); J(B, TEXT("alerte"), 1.8f); J(B, TEXT("se_dresse")); }
				FVector Bord = B.Chez, Eau = B.Chez;
				Couple(B.Fiche, TEXT("bord"), Bord); Couple(B.Fiche, TEXT("eau"), Eau);
				V(B, Bord, TEXT("course"), 0.f, TEXT("bord"));
				J(B, TEXT("se_couche"), 0.f, 0.15f);
				Vers(B, FVCPas::Glisse, FVector(Eau.X, Eau.Y, 0), TEXT("glisse_a_l_eau"));
			}
			J(B, TEXT("plonge"));
			J(B, TEXT("au_fond"), Hasard.FRandRange(30.f, 90.f), 0.f);
			J(B, TEXT("remonte"), 0.f, 0.f);
			J(B, TEXT("flotte"), 10.f);
		}
	}
}

void UVCFauneSousSysteme::Commencer(FVCIndividu& B, const FVCPas& P)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	const FVCInfoClip* I = E.Clips.Find(P.Clip);
	B.Pas = P; B.bPas = true; B.TPas = 0.f; B.Bloque = 0.f; B.Depart = B.P;
	B.Cadence = P.Cadence;
	if (P.Marque == TEXT("pose"))          // l'atterrissage joue depuis le point de pose
	{
		const FVector Av(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0);
		B.P = P.Cible; B.Depart = B.P;
		B.Pas.Cible = B.P;
	}
	if (P.G == FVCPas::Va || P.G == FVCPas::Nage)
	{
		B.Pas.Duree = FVector::Dist2D(B.P, P.Cible) / FMath::Max(0.05f, P.Vitesse) * 1.8f + 4.f;
		B.Cadence = 0.3f;
	}
	if (P.G == FVCPas::Vol) B.bVol = true;
	if (P.G == FVCPas::Glisse && P.Marque == TEXT("envol"))
	{
		B.bVol = true;
		B.Cap = FMath::Atan2(P.Cible.Y - B.P.Y, P.Cible.X - B.P.X);
		B.Pas.Cible = B.P;
	}
	if (P.G == FVCPas::Nage) B.bEau = true;
	if (B.Clip != P.Clip || (I && !I->bBoucle))
	{
		UAnimSequence* S = Sequence(B.Esp, P.Clip);
		const bool bBoucle = !I || I->bBoucle;
		// les repos en boucle partent d'une phase au hasard pour que les bêtes ne bougent pas ensemble
		B.TClip = (bBoucle && P.G == FVCPas::Joue && S && (!I || I->Ev.Num() == 0)) ? Hasard.FRandRange(0.f, S->GetPlayLength()) : 0.f;
		if (B.An.IsValid() && S) B.An->Joue(S, B.Clip.IsNone() ? 0.f : P.Fondu, B.Cadence, bBoucle, B.TClip);
		B.Clip = P.Clip;
	}
}

void UVCFauneSousSysteme::Finir(FVCIndividu& B)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	if (B.Pas.Marque == TEXT("envol"))
	{
		const FVector Av(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0);
		B.P += Av * E.Envol.X + FVector(0, 0, E.Envol.Y);
	}
	if (B.Pas.Marque == TEXT("pose")) B.bVol = false;
	if (B.Pas.G == FVCPas::Glisse && B.Pas.Clip == TEXT("glisse_a_l_eau")) { B.bEau = true; B.P.Z = 0.0; }
	if (B.Pas.G == FVCPas::Glisse && B.Pas.Clip == TEXT("sort_de_l_eau")) B.bEau = false;
	B.bPas = false;
}

void UVCFauneSousSysteme::Avancer(FVCIndividu& B, float Dt)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	if (!B.bPas)
	{
		if (B.File.Num() == 0) Choisir(B);
		if (B.File.Num() == 0) return;
		const FVCPas P = B.File[0];
		B.File.RemoveAt(0);
		Commencer(B, P);
	}
	B.TPas += Dt;
	const FVCPas& P = B.Pas;
	const FVCInfoClip* I = E.Clips.Find(P.Clip);
	bool bFini = false;
	const bool bGator = E.Id == GATOR;

	if (P.G == FVCPas::Va || P.G == FVCPas::Nage)
	{
		const bool bNage = P.G == FVCPas::Nage;
		FVector D = P.Cible - B.P; D.Z = 0;
		const double L = D.Size();
		const float Tol = bNage ? 0.9f : FMath::Max(0.18f, E.Rayon * 0.8f);
		if (L < Tol || B.TPas > P.Duree) bFini = true;
		else
		{
			const float Vise = FMath::Atan2(D.Y, D.X), Ecart = FMath::FindDeltaAngleRadians(B.Cap, Vise);
			const float Rot = E.Id == CHIEN ? 4.2f : E.Id == POULE ? 4.5f : E.Id == HERON ? 1.4f : bNage ? 0.7f : 0.6f;
			B.Cap += FMath::Clamp(Ecart, -Rot * Dt, Rot * Dt);
			const float A = FMath::Abs(Ecart);
			const float But = P.Vitesse * (A > 1.3f ? 0.25f : A > 0.6f ? 0.65f : 1.f);
			B.V = FMath::FInterpConstantTo(B.V, But, Dt, P.Vitesse * 3.f);
			const FVector Av(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0);
			FVector N = B.P + Av * (B.V * Dt);
			bool bPasse = true;
			if (bNage)
			{
				const FVector S = B.P + Av * 1.7;
				bPasse = !Bayou.IsValid() || (Bayou->Sol(S.X, S.Y) < -0.35f && !Bayou->Tronc(S.X, S.Y));
				N.Z = 0.0;
			}
			else
			{
				float Z = B.P.Z;
				const bool bVersEau = bGator && (P.Marque == TEXT("bord"));
				bPasse = (bVersEau || Permis(B, N, Z)) && !Barre(B, B.P, N + Av * (E.Rayon * 1.2f));
				if (bVersEau) Z = Sol(B, N.X, N.Y, B.P.Z);
				N.Z = FMath::FInterpTo(float(B.P.Z), Z, Dt, 14.f);
			}
			if (bPasse) { B.P = N; B.Bloque = 0.f; }
			else
			{
				B.Bloque += Dt;
				B.Cap += (Ecart >= 0.f ? 1.f : -1.f) * Rot * Dt * 1.5f;
				if (B.Bloque > 1.2f) bFini = true;
			}
			// cadence des pattes calée sur la vitesse réelle : pas de pieds qui glissent
			const float Clip = I && I->Vitesse > 0.f ? I->Vitesse : 1.f;
			B.Cadence = bPasse ? B.V / Clip : 0.35f;
			if (A > 0.8f) B.Cadence = FMath::Max(B.Cadence, 0.4f);
		}
	}
	else if (P.G == FVCPas::Glisse)
	{
		const float X = B.TPas / FMath::Max(0.05f, P.Duree);
		if (P.Clip == TEXT("glisse_a_l_eau") || P.Clip == TEXT("sort_de_l_eau"))
		{
			const bool bSort = P.Clip == TEXT("sort_de_l_eau");
			const float H = FMath::SmoothStep(0.05f, 0.95f, X), Zk = FMath::SmoothStep(bSort ? 0.15f : 0.3f, bSort ? 0.7f : 0.85f, X);
			const float Z1 = bSort ? Sol(B, P.Cible.X, P.Cible.Y, 0.3) : 0.f;
			B.P.X = FMath::Lerp(B.Depart.X, P.Cible.X, H); B.P.Y = FMath::Lerp(B.Depart.Y, P.Cible.Y, H);
			B.P.Z = FMath::Lerp(float(B.Depart.Z), Z1, Zk);
			const float Vise = FMath::Atan2(P.Cible.Y - B.Depart.Y, P.Cible.X - B.Depart.X);
			B.Cap += FMath::Clamp(FMath::FindDeltaAngleRadians(B.Cap, Vise), -1.5f * Dt, 1.5f * Dt);
		}
		if (X >= 1.f) bFini = true;
	}
	else if (P.G == FVCPas::Vol)
	{
		const double L = FVector::Dist2D(B.Depart, P.Cible);
		const float S = L > 0.01 ? FMath::Clamp(B.TPas * P.Vitesse / float(L), 0.f, 1.f) : 1.f;
		const float Bosse = E.Id == HERON ? FMath::Min(1.4f, float(L) * 0.04f) : FMath::Min(0.35f, float(L) * 0.1f);
		B.P.X = FMath::Lerp(B.Depart.X, P.Cible.X, S); B.P.Y = FMath::Lerp(B.Depart.Y, P.Cible.Y, S);
		B.P.Z = FMath::Lerp(B.Depart.Z, P.Cible.Z, double(S)) + Bosse * FMath::Sin(PI * S);
		const float Vise = FMath::Atan2(P.Cible.Y - B.Depart.Y, P.Cible.X - B.Depart.X);
		B.Cap += FMath::Clamp(FMath::FindDeltaAngleRadians(B.Cap, Vise), -4.f * Dt, 4.f * Dt);
		B.V = P.Vitesse;
		if (S >= 1.f) bFini = true;
	}
	else
	{
		B.V = 0.f;
		if (B.TPas >= P.Duree) bFini = true;
	}
	if (P.G == FVCPas::Glisse) B.V = 0.f;

	// phase du clip (la même que celle de l'instance d'animation) et événements sonores
	if (I)
	{
		const float Avant = B.TClip;
		B.TClip += Dt * B.Cadence;
		for (const FVCEvenement& Ev : I->Ev)
		{
			bool bPasse = Ev.T >= Avant && Ev.T < B.TClip;
			if (I->bBoucle && B.TClip > I->Duree) bPasse |= Ev.T < B.TClip - I->Duree;
			if (bPasse) Sonner(B, Ev.Nom);
		}
		if (I->bBoucle) B.TClip = FMath::Fmod(B.TClip, FMath::Max(0.05f, I->Duree));
	}
	if (bFini)
	{
		const bool bEnvol = P.Marque == TEXT("envol");
		Finir(B);
		// l'origine vient de sauter : le clip suivant doit partir dans la même image
		if (bEnvol && B.File.Num()) { const FVCPas S = B.File[0]; B.File.RemoveAt(0); Commencer(B, S); }
	}
}

void UVCFauneSousSysteme::Sonner(FVCIndividu& B, FName Ev)
{
	const FString Cle = FString::Printf(TEXT("faune_%s_%s"), *Especes[B.Esp].Id.ToString(), *Ev.ToString());
	const int32 Portee = PorteeSon.FindRef(Cle);
	if (Portee <= 0 || FVector::DistSquared(B.P, Camera) > FMath::Square(double(Portee) + 2.0)) return;
	TArray<USoundBase*, TInlineAllocator<8>> L;
	for (int32 k = 0; k < 8; ++k)
	{
		const FString N = FString::Printf(TEXT("%s_%d"), *Cle, k);
		TObjectPtr<USoundBase>* S = Sons.Find(N);
		if (!S) S = &Sons.Add(N, LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Faune/Sons/%s.%s"), *N, *N), nullptr, LOAD_NoWarn | LOAD_Quiet));
		if (!S->Get()) break;
		L.Add(S->Get());
	}
	if (!L.Num()) { ++SonsAbsents; return; }
	TObjectPtr<USoundAttenuation>& At = Portees.FindOrAdd(Portee);
	if (!At)
	{
		At = NewObject<USoundAttenuation>(Porteur);
		FSoundAttenuationSettings& R = At->Attenuation;
		R.bAttenuate = R.bSpatialize = true;
		R.AttenuationShapeExtents = FVector(60.f + Portee * 3.f, 0, 0);
		R.FalloffDistance = Portee * 100.f;
		R.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		R.dBAttenuationAtMax = -40.f;
		R.bAttenuateWithLPF = true; R.LPFRadiusMin = Portee * 30.f; R.LPFRadiusMax = Portee * 100.f; R.LPFFrequencyAtMin = 14000.f; R.LPFFrequencyAtMax = 2000.f;
	}
	// petits bruits (pas, bec, plumes, souffle) plus bas que les voix et les éclaboussures
	const bool bPetit = Parmi(Ev, { TEXT("pas"), TEXT("pas_lourd"), TEXT("pas_eau"), TEXT("picore"), TEXT("gratte"), TEXT("halete"), TEXT("flaire"), TEXT("plumes"), TEXT("roucoule"), TEXT("souffle_calme"), TEXT("frottement"), TEXT("lape"), TEXT("mache"), TEXT("deglutit") });
	UGameplayStatics::PlaySoundAtLocation(this, L[Hasard.RandRange(0, L.Num() - 1)], Ue(B.P + FVector(0, 0, 0.2)),
		CVarVolumeFaune.GetValueOnGameThread() * (bPetit ? 0.55f : 1.f) * Hasard.FRandRange(0.8f, 1.f), Hasard.FRandRange(0.94f, 1.06f), 0.f, At);
	++SonsJoues;
}

void UVCFauneSousSysteme::Poser(FVCIndividu& B)
{
	const FVCEspeceFaune& E = Especes[B.Esp];
	USkeletalMeshComponent* C = B.C.Get();
	if (!C) return;
	float Tangage = 0.f;
	if (!B.bEau && !B.bVol && (E.Id == CHIEN || E.Id == GATOR))          // la bête épouse la pente
	{
		const float L = E.Id == GATOR ? 1.1f : 0.35f;
		const FVector Av(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0);
		const float Za = Sol(B, B.P.X + Av.X * L, B.P.Y + Av.Y * L, B.P.Z), Zr = Sol(B, B.P.X - Av.X * L, B.P.Y - Av.Y * L, B.P.Z);
		if (FMath::Abs(Za - B.P.Z) < 0.5f && FMath::Abs(Zr - B.P.Z) < 0.5f) Tangage = FMath::Clamp(FMath::RadiansToDegrees(FMath::Atan2(Za - Zr, 2.f * L)), -22.f, 22.f);
	}
	B.Tangage = FMath::FInterpTo(B.Tangage, Tangage, 0.033f, 6.f);
	const float Lacet = -FMath::RadiansToDegrees(B.Cap);
	C->SetWorldLocationAndRotation(Ue(B.P), FRotator(B.Tangage, Lacet, 0));
	if (B.An.IsValid()) { B.An->Cadence = B.Cadence; B.An->Lacet = B.Regard; B.An->Tangage = 0.f; }
	if (UCapsuleComponent* K = B.Capsule.Get())
	{
		const bool bG = E.Id == GATOR;
		// jamais de capsule qui apparaisse sur le joueur : elle le repousserait
		const bool bSolide = bActif && !B.bEau && FVector::Dist2D(B.P, Joueur) > (bG ? 2.0 : 0.6);
		K->SetCollisionEnabled(bSolide ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
		K->SetWorldLocationAndRotation(Ue(B.P + FVector(0, 0, bG ? 0.3 : 0.38)), bG ? FRotator(90.f, Lacet, 0) : FRotator::ZeroRotator);
	}
}

void UVCFauneSousSysteme::Remettre(const FString& Nom)
{
	const int32 i = Trouver(Nom);
	if (i == INDEX_NONE) return;
	FVCIndividu& B = Betes[i];
	const FName E = Especes[B.Esp].Id;
	Couper(B);
	B.bVol = false; B.Reaction = NAME_None; B.Activite = NAME_None; B.Calme = 0.f; B.V = 0.f; B.Clip = NAME_None; B.Regard = 0.f; B.Tangage = 0.f;
	B.Cap = B.CapChez;
	B.P = FVector(B.Chez.X, B.Chez.Y, Bayou.IsValid() ? Bayou->Sol(B.Chez.X, B.Chez.Y) : 0.f);
	B.P.Z = Sol(B, B.P.X, B.P.Y, B.P.Z + 0.4);
	B.bEau = false;
	if (E == GATOR)
	{
		// dans l'eau aux heures où il nage, au soleil sinon
		if (Heure < 9.f || Heure >= 16.f) { FVector Eau = B.Chez; Couple(B.Fiche, TEXT("eau"), Eau); B.P = FVector(Eau.X, Eau.Y, 0); B.bEau = true; }
	}
	Choisir(B);
}

void UVCFauneSousSysteme::Ordonner(const FString& Nom, const FString& Ordre)
{
	const int32 i = Trouver(Nom);
	if (i == INDEX_NONE) { UE_LOG(LogVCFaune, Warning, TEXT("bête inconnue : %s"), *Nom); return; }
	FVCIndividu& B = Betes[i];
	Couper(B);
	B.bVol = false;
	B.Calme = 3.f;
	if (Ordre.StartsWith(TEXT("clip:")))          // le clip demandé, en boucle ou en entier, puis la vie reprend
	{
		const FString Liste = Ordre.Mid(5);
		TArray<FString> L; Liste.ParseIntoArray(L, TEXT("+"));
		for (const FString& C : L) { B.Clip = NAME_None; J(B, *C, L.Num() > 1 ? 0.f : 30.f, 0.25f); }
		B.Reaction = TEXT("ordre");
	}
	else if (Ordre == TEXT("envol"))
	{
		FVector But = B.P + FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * (Especes[B.Esp].Id == HERON ? 45.0 : 3.0);
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (Especes[B.Esp].Id == HERON && B.Fiche->TryGetArrayField(TEXT("postes"), L))          // le premier poste à bonne distance
			for (const auto& Val : *L)
			{
				const auto& Pt = Val->AsArray();
				const FVector Q(Pt[0]->AsNumber(), Pt[1]->AsNumber(), 0);
				if (FVector::Dist2D(Q, B.P) > 35.0) { But = Q; break; }
			}
		But.Z = Sol(B, But.X, But.Y, B.P.Z);
		Envoler(B, But);
		J(B, TEXT("repos"), 30.f);
		B.Reaction = TEXT("ordre");
	}
	else Programme(B, FName(*Ordre));
}

void UVCFauneSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W->HasBegunPlay() || !Bayou.IsValid() || !Bayou->Pret()) return;
	if (!bInstalle) Installer(*W);
	if (!VCBayouRepere::Proche(W, 200.0)) return;
	Dt = FMath::Min(Dt, 0.1f);
	Horloge += Dt;
	Heure = Bayou->LireHeure();
	APlayerController* PC = W->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager) return;
	const ACharacter* Perso = Cast<ACharacter>(PC->GetPawn());
	if (!bPret)
	{
		if (Horloge < 0.5 || !Perso) return;          // le niveau et les collisions sont là
		bPret = true;
		if (!Charger()) { bActif = false; return; }
	}
	if (!Betes.Num()) return;
	const bool bVoulu = CVarFaune.GetValueOnGameThread() != 0;
	if (bVoulu != bActif) Activer(bVoulu);
	Camera = Plan(PC->PlayerCameraManager->GetCameraLocation());
	if (Perso)
	{
		FVector U = Perso->GetActorLocation();
		U.Z -= Perso->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
		Joueur = Plan(U);
		VitesseJoueur = Perso->GetVelocity().Size2D() / 100.f;
		bAccroupi = Perso->bIsCrouched;
		if (Bayou->ABord()) { Joueur = Plan(Perso->GetActorLocation()); VitesseJoueur = 1.f; }          // en barque
	}
	TickEssai(Dt);
	if (!bActif) return;
	for (FVCIndividu& B : Betes)
	{
		const bool bLoin = FVector::DistSquared2D(B.P, Camera) > FMath::Square(160.0) && !B.bVol;
		if (bLoin) continue;          // hors de vue : la bête attend où elle est
		if (B.Reaction != TEXT("ordre")) Reagir(B, Dt);
		Avancer(B, Dt);
		Poser(B);
	}
}

// ------------------------------------------------------------------ essai automatique : vues rapprochées, ordres donnés aux bêtes, images
void UVCFauneSousSysteme::TickEssai(float Dt)
{
	if (Dossier.IsEmpty() || !Vues.Num()) return;
	UWorld* W = GetWorld();
	APlayerController* PC = W->GetFirstPlayerController();
	ACharacter* Perso = Cast<ACharacter>(PC->GetPawn());
	double Attente = 30.0;          // compilation des shaders au premier lancement
	FParse::Value(FCommandLine::Get(), TEXT("VCFauneAttente="), Attente);
	if (Horloge < Attente || !Perso) return;
	IConsoleVariable* Vitesse = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse"));
	if (IVue < 0 && Vitesse) Vitesse->Set(0.f);
	TVue += Dt;
	auto Pose = [&](int32 k)
	{
		IVue = k; TVue = 0.f; NbPris = 0;
		const TSharedPtr<FJsonObject> V = Vues[k];
		Bayou->ReglerHeure(Nombre(V, TEXT("heure"), 9.f));
		Heure = Bayou->LireHeure();
		FVector J(560, 120, 0);
		Couple(V, TEXT("joueur"), J);
		const float ZJ = Bayou->Sol(J.X, J.Y) + 1.3f;
		Perso->TeleportTo(Ue(FVector(J.X, J.Y, ZJ)), FRotator(0, -Nombre(V, TEXT("joueur_cap"), 90.f), 0), false, true);
		bool bRemise = true;
		V->TryGetBoolField(TEXT("remise"), bRemise);
		if (bRemise) for (const FVCIndividu& B : TArray<FVCIndividu>(Betes)) Remettre(B.Nom);
		FString Nom, Ordre;
		if (V->TryGetStringField(TEXT("bete"), Nom) && V->TryGetStringField(TEXT("ordre"), Ordre) && !Ordre.IsEmpty()) Ordonner(Nom, Ordre);
		const int32 i = Trouver(Nom);
		CapVue = i != INDEX_NONE ? Betes[i].Cap : 0.f;
		if (!Cam.IsValid()) Cam = W->SpawnActor<ACameraActor>();
		Cam->GetCameraComponent()->SetFieldOfView(Nombre(V, TEXT("champ"), 45.f));
		Cam->GetCameraComponent()->bConstrainAspectRatio = false;
		PC->SetViewTarget(Cam.Get());
		ProchaineImage = Nombre(V, TEXT("attente"), 2.f);
	};
	if (IVue < 0) { Pose(0); return; }
	const TSharedPtr<FJsonObject> V = Vues[IVue];
	FString Nom; V->TryGetStringField(TEXT("bete"), Nom);
	const int32 i = Trouver(Nom);
	// caméra : fixe (« fixe » : x, y, z, cap, tangage) ou tournée vers la bête
	const TArray<TSharedPtr<FJsonValue>>* F = nullptr;
	if (V->TryGetArrayField(TEXT("fixe"), F) && F->Num() > 4)
		Cam->SetActorLocationAndRotation(Ue(FVector((*F)[0]->AsNumber(), (*F)[1]->AsNumber(), (*F)[2]->AsNumber())), FRotator((*F)[4]->AsNumber(), -(*F)[3]->AsNumber(), 0));
	else if (i != INDEX_NONE)
	{
		const FVCIndividu& B = Betes[i];
		bool bSuivre = true;
		V->TryGetBoolField(TEXT("suivre"), bSuivre);
		// sans « suivre », la caméra reste où elle était à la première image et se contente de viser
		const float A = CapVue + FMath::DegreesToRadians(Nombre(V, TEXT("azimut"), 90.f)), D = Nombre(V, TEXT("dist"), 2.f);
		const FVector Centre = B.P + FVector(FMath::Cos(B.Cap), FMath::Sin(B.Cap), 0) * Nombre(V, TEXT("avant"), 0.f);
		const FVector Vise = Centre + FVector(0, 0, Nombre(V, TEXT("cible"), 0.25f));
		FVector Ici = Centre + FVector(D * FMath::Cos(A), D * FMath::Sin(A), Nombre(V, TEXT("haut"), 0.5f));
		if (!bSuivre && (NbPris > 0 || TVue > 0.1f)) Ici = Plan(Cam->GetActorLocation());
		Cam->SetActorLocationAndRotation(Ue(Ici), (Ue(Vise) - Ue(Ici)).Rotation());
	}
	const int32 N = int32(Nombre(V, TEXT("images"), 1.f));
	if (NbPris < N && TVue >= ProchaineImage)
	{
		const FString Image = V->GetStringField(TEXT("nom")) + (N > 1 ? FString::Printf(TEXT("_%02d"), NbPris) : FString()) + TEXT(".png");
		FScreenshotRequest::RequestScreenshot(Dossier / Image, false, false);
		if (i != INDEX_NONE)
		{
			const FVCIndividu& B = Betes[i];
			Journal += FString::Printf(TEXT("%s\t%s\t%s\t%s\tclip %s %.2f s x%.2f\tplan %.2f %.2f %.3f\tcap %.0f\tv %.2f\tsol %.3f\t%.1f ms\tsons %d (absents %d)\n"), *Image, *B.Nom, *B.Activite.ToString(), *B.Reaction.ToString(),
				*B.Clip.ToString(), B.TClip, B.Cadence, B.P.X, B.P.Y, B.P.Z, FMath::RadiansToDegrees(B.Cap), B.V, Sol(B, B.P.X, B.P.Y, B.bVol ? 0.5 : B.P.Z), FApp::GetDeltaTime() * 1000.0, SonsJoues, SonsAbsents);
		}
		ProchaineImage += FMath::Max(0.05f, Nombre(V, TEXT("pas"), 0.2f));
		if (++NbPris >= N) FinEssai = Horloge + 0.4;
		return;
	}
	if (NbPris >= N && Horloge > FinEssai)
	{
		if (IVue + 1 < Vues.Num()) { Pose(IVue + 1); return; }
		FFileHelper::SaveStringToFile(Journal, *(Dossier / TEXT("faune.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		UE_LOG(LogVCFaune, Display, TEXT("essai fini"));
		FPlatformMisc::RequestExit(false, TEXT("VCFaune"));
	}
}
