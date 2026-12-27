// Voir VCGenerique.h et docs/ANIMATIONS_GENERIQUES.md.
#include "VCGenerique.h"
#include "VCGesteAnim.h"
#include "VCNatif.h"
#include "VCCorps.h"
#include "ChaosClothAsset/ClothComponent.h"
#include "Components/BoxComponent.h"
#include "AnimNodes/AnimNode_RetargetPoseFromMesh.h"
#include "Retargeter/IKRetargeter.h"
#include "Rig/IKRigDefinition.h"
#include "VCInteractionSousSysteme.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/PointLightComponent.h"
#include "EngineUtils.h"
#include "InputKeyEventArgs.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCGenerique, Log, All);

namespace
{
	TAutoConsoleVariable<int32> CVarGenerique(TEXT("vc.generique"), 0,
		TEXT("Système d'animations générique à l'essai (docs/ANIMATIONS_GENERIQUES.md) : 1 pose ses objets et ses passants."));

	const TCHAR* COTES[2] = { TEXT("gauche"), TEXT("droite") };

	FString Dossier_() { return FPaths::ProjectDir() / TEXT("../../data/anim_generique"); }

	TSharedPtr<FJsonObject> LireJson(const FString& Chemin)
	{
		FString T;
		TSharedPtr<FJsonObject> O;
		if (!FFileHelper::LoadFileToString(T, *Chemin) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), O))
			UE_LOG(LogVCGenerique, Warning, TEXT("illisible : %s"), *Chemin);
		return O;
	}
	float Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, double Defaut = 0.0) { double V; return O.IsValid() && O->TryGetNumberField(Cle, V) ? float(V) : float(Defaut); }
	FString Texte(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, const TCHAR* Defaut = TEXT("")) { FString V; return O.IsValid() && O->TryGetStringField(Cle, V) ? V : FString(Defaut); }
	FVector Point(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle, const FVector& Defaut = FVector::ZeroVector)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (!O.IsValid() || !O->TryGetArrayField(Cle, A) || A->Num() < 2) return Defaut;
		return FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), A->Num() > 2 ? (*A)[2]->AsNumber() : 0.0);
	}
	TArray<FString> Liste(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle)
	{
		TArray<FString> R;
		if (O.IsValid()) O->TryGetStringArrayField(Cle, R);
		return R;
	}
	FVCGAction LireAction(const TSharedPtr<FJsonObject>& X)
	{
		FVCGAction A;
		const FString T = Texte(X, TEXT("type"));
		A.Type = T == TEXT("usage") ? EVCGType::Usage : T == TEXT("usage_porte") ? EVCGType::UsagePorte : T == TEXT("haut") ? EVCGType::Haut
			: T == TEXT("bas") ? EVCGType::Bas : T == TEXT("sans_geste") ? EVCGType::SansGeste : EVCGType::Tenue;
		A.Clip = Texte(X, TEXT("clip"));
		A.Reference = Texte(X, TEXT("reference"));
		A.Neutre = Texte(X, TEXT("neutre"));
		A.BoucleHaut = Texte(X, TEXT("boucle_haut"));
		A.Contact = Nombre(X, TEXT("contact"));
		A.Leve = Nombre(X, TEXT("leve"));
		A.Pose = Nombre(X, TEXT("pose"));
		A.Lache = Nombre(X, TEXT("lache"));
		A.Assis = Nombre(X, TEXT("assis"), 1.2);
		A.Debout = Nombre(X, TEXT("debout"), 0.9);
		A.Duree = Nombre(X, TEXT("duree"));
		X->TryGetBoolField(TEXT("boucle"), A.bBoucle);
		X->TryGetBoolField(TEXT("sur_place"), A.bSurPlace);
		X->TryGetBoolField(TEXT("garde"), A.bGarde);
		X->TryGetBoolField(TEXT("sens_fixe"), A.bSensFixe);
		A.bSuit = Texte(X, TEXT("objet")) == TEXT("suit");
		const TSharedPtr<FJsonObject>* M = nullptr;
		if (X->TryGetObjectField(TEXT("mains"), M))
			for (int32 c = 0; c < 2; ++c)
			{
				const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
				if (!(*M)->TryGetArrayField(COTES[c], L)) continue;
				for (const TSharedPtr<FJsonValue>& V : *L)
				{
					const TArray<TSharedPtr<FJsonValue>>& E = V->AsArray();
					FVCGFenetre Fe;
					Fe.Prise = E[0]->AsString();
					Fe.T0 = E[1]->AsNumber();
					Fe.T1 = E[2]->AsNumber();
					if (E.Num() > 3) Fe.Forme = VCBras::FormeDe(E[3]->AsString());
					A.Mains[c].Add(Fe);
				}
			}
		const TArray<TSharedPtr<FJsonValue>>* Ev = nullptr;
		if (X->TryGetArrayField(TEXT("evenements"), Ev))
			for (const TSharedPtr<FJsonValue>& V : *Ev) A.Ev.Emplace(V->AsArray()[0]->AsNumber(), V->AsArray()[1]->AsString());
		return A;
	}
	/** Point du plan (m, x est, y nord) vers le monde. */
	// -VCGeneriqueDecalage=<mètres> : toute la scène est posée d'autant plus loin en x (carte d'essai minimale, à l'écart de ce que le jeu pose seul)
	FVector Plan(const FVector& P)
	{
		static const double Dx = [] { float D = 0.f; FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueDecalage="), D); return double(D); }();
		return FVector((P.X + Dx) * 100.0, -P.Y * 100.0, P.Z * 100.0);
	}

	/** Position et rotation d'un os dans son composant ; nom du mannequin ou du MetaHuman, sinon du Rocketbox. */
	FName Os(const USkeletalMeshComponent* M, const TCHAR* Ue, const TCHAR* Bip)
	{
		if (M->GetBoneIndex(Ue) != INDEX_NONE) return Ue;
		for (const TCHAR* Sep : { TEXT(" "), TEXT("-"), TEXT("_") })
		{
			const FName N(*(FString(TEXT("Bip01 ")) + Bip).Replace(TEXT(" "), Sep));
			if (M->GetBoneIndex(N) != INDEX_NONE) return N;
		}
		return NAME_None;
	}
	struct FBrasOs { FName Haut, Bas, Main, Majeur, Index, Petit; };
	FBrasOs BrasOs(const USkeletalMeshComponent* M, int32 c)
	{
		const FString S = c ? TEXT("_r") : TEXT("_l"), B = c ? TEXT("R ") : TEXT("L ");
		auto N = [&](const TCHAR* Ue, const TCHAR* Bip) { return Os(M, *(FString(Ue) + S), *(B + Bip)); };
		return { N(TEXT("upperarm"), TEXT("UpperArm")), N(TEXT("lowerarm"), TEXT("Forearm")), N(TEXT("hand"), TEXT("Hand")),
			N(TEXT("middle_01"), TEXT("Finger2")), N(TEXT("index_01"), TEXT("Finger1")), N(TEXT("pinky_01"), TEXT("Finger4")) };
	}
	FVector Comp(const USkeletalMeshComponent* M, FName N) { return M->GetSocketTransform(N, RTS_Component).GetLocation(); }
	FTransform Repos(const USkeletalMesh* S, FName N)
	{
		const FReferenceSkeleton& R = S->GetRefSkeleton();
		FTransform T = FTransform::Identity;
		for (int32 I = R.FindBoneIndex(N); I != INDEX_NONE; I = R.GetParentIndex(I)) T = T * R.GetRefBonePose()[I];
		return T;
	}
	void Lent(ACharacter* C, bool b)
	{
		if (FBoolProperty* P = C ? FindFProperty<FBoolProperty>(C->GetClass(), TEXT("bLent")) : nullptr) P->SetPropertyValue_InContainer(C, b);
	}
	float Lisse(float A, float B, float X) { return FMath::SmoothStep(A, B, X); }
	float Lacet(const FVector& D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }
}

// ------------------------------------------------------------------ chargement

namespace
{
	/** -VCGeneriqueEpaisseur=0 : le corps n'a pas d'épaisseur (comme avant), pour comparer ; les mesures restent. */
	bool Epaisseur()
	{
		static const bool b = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueEpaisseur="), V); return V != 0; }();
		return b;
	}
	/** -VCGeneriqueCorrections=0 : sans les corrections des défauts (robe, avant-bras, caisse près du corps, jambes, assise), pour comparer. */
	bool Corrige()
	{
		static const bool b = [] { int32 V = 1; FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueCorrections="), V); return V != 0; }();
		return b;
	}
}

bool UVCGeneriqueSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return Super::ShouldCreateSubsystem(Outer) && W && W->IsGameWorld() && !FParse::Param(FCommandLine::Get(), TEXT("VCGeneriqueNon"));
}

bool UVCGeneriqueSousSysteme::Charger()
{
	const TSharedPtr<FJsonObject> F = LireJson(Dossier_() / TEXT("familles.json")), O = LireJson(Dossier_() / TEXT("objets.json"));
	Essai = LireJson(Dossier_() / TEXT("essai.json"));
	Modeles = LireJson(Dossier_() / TEXT("../modeles/secteur_bayou.json"));
	if (!F || !O || !Essai) return false;
	for (const auto& P : F->GetObjectField(TEXT("familles"))->Values)
	{
		const TSharedPtr<FJsonObject> V = P.Value->AsObject();
		FVCGFamille Fa;
		Fa.Mains = Liste(V, TEXT("mains"));
		Fa.Reference = Texte(V, TEXT("objet_reference"));
		Fa.bCourse = Texte(V, TEXT("allure")) == TEXT("course");
		for (const auto& A : V->GetObjectField(TEXT("actions"))->Values) Fa.Actions.Add(FString(*A.Key), LireAction(A.Value->AsObject()));
		Familles.Add(FString(*P.Key), Fa);
	}
	for (const auto& P : O->GetObjectField(TEXT("objets"))->Values)
	{
		const TSharedPtr<FJsonObject> V = P.Value->AsObject();
		FVCGFiche Fi;
		Fi.Famille = Texte(V, TEXT("famille"));
		Fi.Maillage = Texte(V, TEXT("maillage"));
		const TArray<TSharedPtr<FJsonValue>>* Pp = nullptr;
		if (V->TryGetArrayField(TEXT("parties"), Pp))
			for (const TSharedPtr<FJsonValue>& Q : *Pp)
			{
				const TSharedPtr<FJsonObject>* G = nullptr;
				if (Q->TryGetObject(G)) Fi.Parties.Emplace(Texte(*G, TEXT("maillage")), Point(*G, TEXT("p")));
				else Fi.Parties.Emplace(Q->AsString(), FVector::ZeroVector);
			}
		Fi.Origine = Point(V, TEXT("origine"));
		Fi.Assise = Point(V, TEXT("assise"));
		Fi.Echelle = Nombre(V, TEXT("echelle"), 1.0);
		Fi.Poids = Nombre(V, TEXT("poids_kg"));
		V->TryGetBoolField(TEXT("rond"), Fi.bRond);
		Fi.Qui = Liste(V, TEXT("qui"));
		Fi.Actions = Liste(V, TEXT("actions"));
		const TSharedPtr<FJsonObject>* X = nullptr;
		if (V->TryGetObjectField(TEXT("prises"), X))
			for (const auto& Q : (*X)->Values)
			{
				const TSharedPtr<FJsonObject> G = Q.Value->AsObject();
				FVCGPrise Pr;
				Pr.P = Point(G, TEXT("p"));
				Pr.Forme = VCBras::FormeDe(Texte(G, TEXT("forme"), TEXT("poing")));
				Pr.Piece = Texte(G, TEXT("piece"));
				Fi.Prises.Add(FString(*Q.Key), Pr);
			}
		if (V->TryGetObjectField(TEXT("pieces"), X))
			for (const auto& Q : (*X)->Values)
			{
				const TSharedPtr<FJsonObject> G = Q.Value->AsObject();
				FVCGPiece Pi;
				Pi.Maillage = Texte(G, TEXT("maillage"));
				Pi.Parent = Texte(G, TEXT("parent"));
				Pi.Pivot = Point(G, TEXT("pivot"));
				Fi.Pieces.Add(FString(*Q.Key), Pi);
			}
		if (V->TryGetObjectField(TEXT("gestes"), X))
			for (const auto& Q : (*X)->Values) Fi.Gestes.Add(FString(*Q.Key), LireAction(Q.Value->AsObject()));
		V->TryGetBoolField(TEXT("tournant"), Fi.bTournant);
		V->TryGetBoolField(TEXT("couche"), Fi.bCouche);
		V->TryGetBoolField(TEXT("fixe"), Fi.bFixe);
		V->TryGetBoolField(TEXT("a_l_eau"), Fi.bALEau);
		Fi.Reference = Texte(V, TEXT("reference"));
		Fi.F = Texte(V, TEXT("f"));
		Fi.R = Texte(V, TEXT("r"));
		Fi.RPorte = Texte(V, TEXT("r_porte"));
		if (V->TryGetObjectField(TEXT("libelles"), X))
			for (const auto& Q : (*X)->Values) Fi.Libelles.Add(FString(*Q.Key), Q.Value->AsString());
		if (V->TryGetObjectField(TEXT("lumiere"), X)) Fi.Lumiere = *X;
		Fi.Routines = V->TryGetField(TEXT("routines"));
		const TArray<TSharedPtr<FJsonValue>>* Vo = nullptr;
		if (V->TryGetArrayField(TEXT("volumes"), Vo))
			for (const TSharedPtr<FJsonValue>& Q : *Vo)
			{
				const TSharedPtr<FJsonObject> G = Q->AsObject();
				Fi.Volumes.Emplace(FVCVolume{ Point(G, TEXT("min")), Point(G, TEXT("max")), false }, Texte(G, TEXT("piece")));
			}
		// les mouvements des pièces sont ceux des animations d'objet, lus tels quels
		if (V->TryGetObjectField(TEXT("anims"), X) && Modeles)
			for (const auto& Q : (*X)->Values)
			{
				const TSharedPtr<FJsonObject> G = Q.Value->AsObject(), *Obj = nullptr, *Anims_ = nullptr, *An = nullptr;
				if (!Modeles->GetObjectField(TEXT("objets"))->TryGetObjectField(Texte(V, TEXT("modele")), Obj)
					|| !(*Obj)->TryGetObjectField(TEXT("animations"), Anims_) || !(*Anims_)->TryGetObjectField(Texte(G, TEXT("nom")), An))
				{
					UE_LOG(LogVCGenerique, Warning, TEXT("animation d'objet absente : %s %s"), *FString(*P.Key), *Texte(G, TEXT("nom")));
					continue;
				}
				FVCGAnim Anim;
				Anim.Depart = Nombre(G, TEXT("depart"));
				const double Parimage = Nombre(*An, TEXT("duree_s"), 1.0) / FMath::Max(1.0, double(Nombre(*An, TEXT("images"), 30)));
				for (const TSharedPtr<FJsonValue>& W : (*An)->GetArrayField(TEXT("pistes")))
				{
					const TSharedPtr<FJsonObject> Pj = W->AsObject();
					FVCGPiste Pt;
					Pt.Piece = Texte(Pj, TEXT("os"));
					Pt.bRotation = Texte(Pj, TEXT("type")) == TEXT("rotation");
					const FString Axe = Texte(Pj, TEXT("axe"));
					Pt.Axe = Axe == TEXT("x") ? 0 : (Axe == TEXT("y") ? 1 : 2);
					for (const TSharedPtr<FJsonValue>& C : Pj->GetArrayField(TEXT("cles"))) Pt.Cles.Emplace(C->AsArray()[0]->AsNumber() * Parimage, C->AsArray()[1]->AsNumber());
					Anim.Pistes.Add(MoveTemp(Pt));
				}
				Fi.Anims.Add(FString(*Q.Key), MoveTemp(Anim));
			}
		Fiches.Add(FString(*P.Key), Fi);
	}
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	Porteur = GetWorld()->SpawnActor<AActor>(SP);
	USceneComponent* R = NewObject<USceneComponent>(Porteur, TEXT("Racine"));
	Porteur->SetRootComponent(R);
	R->RegisterComponent();
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (bVillage) Village();
	else if (Essai->TryGetArrayField(TEXT("objets"), L))
		for (const TSharedPtr<FJsonValue>& V : *L) CreerObjet(V->AsObject());
	Brancher(true);
	UE_LOG(LogVCGenerique, Display, TEXT("%d familles, %d fiches, %d objets posés"), Familles.Num(), Fiches.Num(), Objets.Num());
	return true;
}

// la robe (tissu Chaos) d'un personnage proche d'un objet ou qui le tient touche les formes simples autour de lui, comme à l'assise du jeu
void UVCGeneriqueSousSysteme::Robe(int32 k, bool bVoulu)
{
	FVCGPerso& P = Persos[k];
	const USkeletalMeshComponent* Corps = P.Corps.Get();
	if (!Corps) return;
	bVoulu &= Corrige();
	if (bVoulu == P.bRobe) return;
	TArray<USceneComponent*> Enfants;
	Corps->GetChildrenComponents(true, Enfants);
	for (USceneComponent* E : Enfants)
		if (UChaosClothComponent* C = Cast<UChaosClothComponent>(E))
		{
			C->SetCollideWithEnvironment(bVoulu);
			P.bRobe = bVoulu;
		}
}

double UVCGeneriqueSousSysteme::Sol(const FVector& Ou) const
{
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCGenerique), true);
	for (const FVCGObjet& O : Objets) if (O.Acteur.IsValid()) Q.AddIgnoredActor(O.Acteur.Get());
	for (const FVCGPerso& P : Persos) if (P.Acteur.IsValid()) Q.AddIgnoredActor(P.Acteur.Get());
	if (const APawn* J = UGameplayStatics::GetPlayerPawn(GetWorld(), 0)) Q.AddIgnoredActor(J);
	FHitResult H;
	const FVector Haut(Ou.X, Ou.Y, Ou.Z + 250.0);
	if (!GetWorld()->LineTraceSingleByChannel(H, Haut, Haut - FVector(0, 0, 2000.0), ECC_Visibility, Q)) return Ou.Z;
	UE_CLOG(H.ImpactPoint.Z > Ou.Z + 100.0, LogVCGenerique, Warning, TEXT("sol à %.0f cm au-dessus, sur %s %s en %s"), H.ImpactPoint.Z - Ou.Z, *GetNameSafe(H.GetActor() ? H.GetActor()->GetClass() : nullptr), *GetNameSafe(H.GetComponent()), *H.ImpactPoint.ToString());
	return H.ImpactPoint.Z;
}

bool UVCGeneriqueSousSysteme::CreerObjet(const TSharedPtr<FJsonObject>& R)
{
	FVCGObjet O;
	O.Nom = Texte(R, TEXT("nom"));
	O.Fiche = Texte(R, TEXT("fiche"));
	const FVCGFiche* F = Fiches.Find(O.Fiche);
	UStaticMesh* S = F ? LoadObject<UStaticMesh>(nullptr, *F->Maillage) : nullptr;
	if (!S) { UE_LOG(LogVCGenerique, Warning, TEXT("objet %s : fiche ou maillage absent"), *O.Nom); return false; }
	const FVector P = Point(R, TEXT("pos"));
	// « depuis » : hauteur d'où chercher le sol (sous le toit de la remise du village)
	FVector Ou = Plan(FVector(P.X, P.Y, Nombre(R, TEXT("depuis"), 1.0)));
	const TArray<TSharedPtr<FJsonValue>>* Ailleurs = nullptr;
	Ou.Z = R->TryGetArrayField(TEXT("sol"), Ailleurs)
		? Sol(Plan(FVector((*Ailleurs)[0]->AsNumber(), (*Ailleurs)[1]->AsNumber(), Nombre(R, TEXT("depuis"), 1.0)))) : Sol(Ou);
	if (F->bALEau) Ou.Z = FMath::Max(Ou.Z, -8.0);
	const FQuat Cap(FRotator(0.f, -Nombre(R, TEXT("cap")), 0.f));
	O.Monde = FTransform(Cap, Ou, FVector(F->Echelle));
	if (F->bCouche)
	{
		// couché, son axe en travers : le centre à 31 cm du sol (le rayon du geste « pousser »)
		const FQuat Q = Cap * FQuat(FVector(1, 0, 0), HALF_PI);
		const FVCGPrise* Ce = F->Prises.Find(TEXT("centre"));
		O.Monde = FTransform(Q, Ou + FVector(0, 0, 31.0) - Q.RotateVector(Ce ? Ce->P : FVector(0, 0, 45)), FVector(F->Echelle));
	}
	O.Pose0 = O.Repos = O.Monde;
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	AActor* A = GetWorld()->SpawnActor<AActor>(SP);
	USceneComponent* Racine = NewObject<USceneComponent>(A, TEXT("Racine"));
	A->SetRootComponent(Racine);
	Racine->SetMobility(EComponentMobility::Movable);
	Racine->RegisterComponent();
	auto Maillage = [&](UStaticMesh* M)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(Racine);
		C->RegisterComponent();
		A->AddInstanceComponent(C);
		// au village, le joueur bute contre les objets comme contre ceux d'avant
		if (bVillage) C->SetCollisionProfileName(TEXT("BlockAll"));
		O.Maillages.Add(C);
		return C;
	};
	Maillage(S);
	O.bCollision = bVillage;
	// les parties et les pièces mobiles ont leur origine à leur pivot (comme VCObjets les pose)
	for (const TPair<FString, FVector>& X : F->Parties) if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *X.Key)) Maillage(M)->SetRelativeLocation(X.Value);
	for (const auto& X : F->Pieces) if (UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *X.Value.Maillage))
	{
		UStaticMeshComponent* C = Maillage(M);
		C->SetRelativeLocation(X.Value.Pivot);
		O.Pieces.Emplace(X.Key, C);
	}
	if (F->Lumiere)
	{
		UPointLightComponent* La = NewObject<UPointLightComponent>(A);
		La->SetMobility(EComponentMobility::Movable);
		La->SetupAttachment(Racine);
		La->SetRelativeLocation(Point(F->Lumiere, TEXT("p")));
		La->SetIntensityUnits(ELightUnits::Candelas);
		La->SetIntensity(Nombre(F->Lumiere, TEXT("candelas"), 9.0));
		const FVector Co = Point(F->Lumiere, TEXT("couleur"), FVector(1.0, 0.56, 0.22));
		La->SetLightColor(FLinearColor(Co.X, Co.Y, Co.Z));
		La->SetAttenuationRadius(Nombre(F->Lumiere, TEXT("rayon"), 700.0));
		La->SetSourceRadius(2.f);
		La->SetVisibility(false);
		La->RegisterComponent();
		A->AddInstanceComponent(La);
		O.Lumiere = La;
	}
	// le plein de l'objet : le maillage principal (boîte, ou cylindre s'il est rond) ; un siège est son assise, son dossier et ses pieds
	const FBox Bo = S->GetBoundingBox();
	O.Boite = Bo;
	if (F->Volumes.Num())
		for (const auto& V : F->Volumes) O.Volumes.Add(V.Key);
	else if (F->Famille == TEXT("siege"))
	{
		const double Z = F->Assise.Z;
		O.Volumes.Add({ FVector(Bo.Min.X, Bo.Min.Y, Z - 8.0), FVector(Bo.Max.X, Bo.Max.Y, Z), false });
		if (Bo.Max.Z > Z + 20.0) O.Volumes.Add({ FVector(Bo.Min.X, Bo.Min.Y, Z), FVector(Bo.Min.X + 7.0, Bo.Max.Y, Bo.Max.Z), false });
		for (const double X : { Bo.Min.X, Bo.Max.X - 6.0 })
			for (const double Y : { Bo.Min.Y, Bo.Max.Y - 6.0 })
				O.Volumes.Add({ FVector(X, Y, Bo.Min.Z), FVector(X + 6.0, Y + 6.0, Z - 8.0), false });
	}
	else O.Volumes.Add({ Bo.Min, Bo.Max, F->bRond });
	// les poignées d'un objet tenu à deux mains dépassent de son corps : le plein s'arrête 3 cm avant les prises, sur la ligne qui les joint
	if (const FVCGPrise* Gd = F->Prises.Find(COTES[1]), * Gg = F->Prises.Find(COTES[0]); Gd && Gg && F->Famille != TEXT("siege"))
	{
		const FVector L = (Gd->P - Gg->P).GetAbs();
		const int32 a = L.X > L.Y ? (L.X > L.Z ? 0 : 2) : (L.Y > L.Z ? 1 : 2);
		const double Marge = 3.0 / F->Echelle;
		O.Volumes[0].Min[a] = FMath::Max(O.Volumes[0].Min[a], FMath::Min(Gd->P[a], Gg->P[a]) + Marge);
		O.Volumes[0].Max[a] = FMath::Min(O.Volumes[0].Max[a], FMath::Max(Gd->P[a], Gg->P[a]) - Marge);
	}
	for (int32 i = 0; i < O.Volumes.Num(); ++i) O.VolumePieces.Add(F->Volumes.IsValidIndex(i) ? F->Volumes[i].Value : FString());
	UE_LOG(LogVCGenerique, Display, TEXT("objet %s : %s, plein %s à %s"), *O.Nom, *O.Fiche, *Bo.Min.ToCompactString(), *Bo.Max.ToCompactString());
	// pour la robe : des boîtes invisibles que seul le tissu simulé voit (il ne lit que les formes simples des objets « statiques ») ;
	// tout le reste les ignore. Le moteur leur ajoute 2 cm ; un siège est épaissi vers le bas pour repousser le tissu par-dessus.
	if (Corrige())
		for (int32 i = 0; i < O.Volumes.Num(); ++i)
		{
			const FVCVolume& V = O.Volumes[i];
			FVector Min = V.Min, Max = V.Max;
			if (F->Famille == TEXT("siege") && i == 0) Min.Z -= 8.0;
			const FVector R2 = (Max - Min) * 0.5 * FVector(V.bCylindre ? 0.9 : 1.0, V.bCylindre ? 0.9 : 1.0, 1.0);
			UBoxComponent* B = NewObject<UBoxComponent>(A);
			B->SetMobility(EComponentMobility::Movable);
			B->SetBoxExtent(FVector(FMath::Max(1.0, R2.X - 1.0), FMath::Max(1.0, R2.Y - 1.0), FMath::Max(1.0, R2.Z - 1.0)), false);
			B->SetCollisionObjectType(ECC_WorldStatic);
			B->SetCollisionResponseToAllChannels(ECR_Ignore);
			B->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			B->SetupAttachment(Racine);
			B->SetRelativeLocation((Min + Max) * 0.5);
			B->RegisterComponent();
			A->AddInstanceComponent(B);
		}
	Racine->SetWorldTransform(O.Monde);
	PoserPieces(O, *F);
	O.Acteur = A;
	Objets.Add(O);
	return true;
}

USkeletalMeshComponent* UVCGeneriqueSousSysteme::CreerSource()
{
	const TSharedPtr<FJsonObject> F = LireJson(Dossier_() / TEXT("familles.json"));
	USkeletalMesh* S = F ? LoadObject<USkeletalMesh>(nullptr, *Texte(F->GetObjectField(TEXT("reference")), TEXT("corps"))) : nullptr;
	if (!S) return nullptr;
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(Porteur);
	C->SetSkeletalMeshAsset(S);
	C->SetupAttachment(Porteur->GetRootComponent());
	C->SetHiddenInGame(true);
	C->SetCastShadow(false);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	C->bEnableUpdateRateOptimizations = false;
	C->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	C->RegisterComponent();
	Porteur->AddInstanceComponent(C);
	return C;
}

namespace
{
	/** Comparaison avec la voie native : 0 (le jeu), 1 report et IK des bras de l'IK Retargeter, 2 avec en plus un IK Rig aux prises. */
	int32 ModeNatif()
	{
		static const int32 M = [] { int32 V = 0; FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueNatif="), V); return V; }();
		return M;
	}

	template <class T> T* ActifNatif(const FString& Nom)
	{
		T* A = LoadObject<T>(nullptr, *FString::Printf(TEXT("/Game/Essais/AnimGenerique/%s.%s"), *Nom, *Nom));
		if (!A) UE_LOG(LogVCGenerique, Warning, TEXT("natif : actif absent %s (unreal/scripts/generique_natif.py)"), *Nom);
		if (A) A->AddToRoot();      // FVCNatif n'est pas un UObject : sans cela le ramasse-miettes reprend l'actif en cours d'essai
		return A;
	}
}

int32 UVCGeneriqueSousSysteme::CreerPassant(const FString& Nom, const FVector& Ou, bool bSeul)
{
	const TSharedPtr<FJsonObject> X = Essai->GetObjectField(TEXT("passants"))->GetObjectField(Nom);
	USkeletalMesh* S = X ? LoadObject<USkeletalMesh>(nullptr, *Texte(X, TEXT("maillage"))) : nullptr;
	if (!S) { UE_LOG(LogVCGenerique, Warning, TEXT("passant absent : %s"), *Nom); return INDEX_NONE; }
	FVCGPerso P;
	P.Nom = Nom;
	P.Age = Texte(X, TEXT("age"), TEXT("adulte"));
	P.bSeul = bSeul;
	auto Anim = [&](const TCHAR* Cle) { UAnimSequence* A = LoadObject<UAnimSequence>(nullptr, *Texte(X, Cle)); if (A) Gardes.Add(A); return A; };
	P.Marche = Anim(TEXT("marche"));
	P.Course = Anim(TEXT("course"));
	P.Repos = Anim(TEXT("repos"));
	auto Allure = [](const UAnimSequence* A, float Defaut)
	{
		const float D = A ? A->GetPlayLength() : 0.f;
		const float V = D > 0.1f ? A->ExtractRootMotionFromRange(0.f, D, FAnimExtractContext()).GetTranslation().Size2D() / D : 0.f;
		return V > 40.f && V < 400.f ? V : Defaut;
	};
	P.VMarche = Allure(P.Marche.Get(), 130.f);
	P.VCourse = Allure(P.Course.Get(), 170.f);
	FActorSpawnParameters SP;
	SP.ObjectFlags |= RF_Transient;
	AActor* A = GetWorld()->SpawnActor<AActor>(SP);
	USkeletalMeshComponent* C = NewObject<USkeletalMeshComponent>(A, TEXT("Corps"));
	C->SetSkeletalMeshAsset(S);
	C->SetMobility(EComponentMobility::Movable);
	A->SetRootComponent(C);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	C->bEnableUpdateRateOptimizations = false;
	C->SetAnimInstanceClass(UVCGesteAnim::StaticClass());
	C->RegisterComponent();
	// M_Passant lit sa tenue et son teint dans les données primitives : vides, tout est noir (les mains aussi) ; 1 = tenue et peau d'origine
	for (int32 i = 0; i < 9; ++i) C->SetCustomPrimitiveDataFloat(i, 1.f);
	FVector L = Ou;
	L.Z = Sol(Ou);
	A->SetActorLocationAndRotation(L, FRotator(0.f, -90.f, 0.f));
	P.Acteur = A;
	P.Corps = C;
	P.Source = CreerSource();
	if (!P.Source.IsValid()) return INDEX_NONE;
	C->AddTickPrerequisiteComponent(P.Source.Get());
	const USkeletalMesh* Ref = P.Source->GetSkeletalMeshAsset();
	P.K = Repos(S, Os(C, TEXT("pelvis"), TEXT("Pelvis"))).GetLocation().Z / FMath::Max(1.0, Repos(Ref, Os(P.Source.Get(), TEXT("pelvis"), TEXT("Pelvis"))).GetLocation().Z);
	if (UVCGesteAnim* G = Cast<UVCGesteAnim>(C->GetAnimInstance())) G->Jouer(P.Repos.Get(), 0.f);
	if (ModeNatif())
	{
		P.Natif = MakeShared<FVCNatif>();
		// -VCGeneriqueNatifActif=<passant> : le même reciblage pour tous les Rocketbox (vérifie qu'un seul actif suffit)
		FString Commun = Nom;
		FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueNatifActif="), Commun);
		const bool bR = P.Natif->PreparerReport(ActifNatif<UIKRetargeter>(TEXT("RTG_VC_") + Commun), Ref, S);
		const bool bP = ModeNatif() >= 2 && P.Natif->PreparerPrises(ActifNatif<UIKRigDefinition>(TEXT("IK_VC_") + Commun), S);
		if (UVCGesteAnim* G = Cast<UVCGesteAnim>(C->GetAnimInstance())) G->Natif = P.Natif;
		UE_LOG(LogVCGenerique, Display, TEXT("natif %s : report %d, prises %d"), *Nom, bR, bP);
	}
	UE_LOG(LogVCGenerique, Display, TEXT("passant %s, taille %.2f fois la référence, clips à %.0f et %.0f cm/s"), *Nom, P.K, P.VMarche, P.VCourse);
	return Persos.Add(P);
}

int32 UVCGeneriqueSousSysteme::CreerJoueur(const FVector& Ou, bool bDeplacer)
{
	UWorld* W = GetWorld();
	ACharacter* J = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(W, 0));
	UVCInteractionSousSysteme* Inter = W->GetSubsystem<UVCInteractionSousSysteme>();
	if (!J || !Inter || !Inter->CorpsCamille()) return INDEX_NONE;
	FVCGPerso P;
	P.Nom = Perso;
	P.bJoueur = true;
	if (bDeplacer)
	{
		FVector L = Ou;
		L.Z = Sol(Ou) + J->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2.0;
		J->SetActorHiddenInGame(false);                       // écarté et caché quand un passant le précédait dans l'essai
		J->TeleportTo(L, J->GetActorRotation(), false, true);
		J->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	}
	P.Acteur = J;
	P.Corps = const_cast<USkeletalMeshComponent*>(Inter->CorpsCamille());
	// essai sans rendu : le corps du joueur continue d'être posé même s'il n'est pas dessiné
	if (!Dossier.IsEmpty()) P.Corps->VisibilityBasedAnimTickOption = J->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	P.Source = CreerSource();
	if (!P.Source.IsValid()) return INDEX_NONE;
	const USkeletalMesh* Ref = P.Source->GetSkeletalMeshAsset();
	const USkeletalMeshComponent* C = P.Corps.Get();
	P.K = Repos(C->GetSkeletalMeshAsset(), TEXT("pelvis")).GetLocation().Z / FMath::Max(1.0, Repos(Ref, Os(P.Source.Get(), TEXT("pelvis"), TEXT("Pelvis"))).GetLocation().Z);
	if (ModeNatif())
	{
		// Camille et Rémy : le retargeter du jeu remplacé par sa copie, IK des bras allumée (nœuds « Retarget Pose From Mesh » de leur ABP)
		// -VCGeneriqueNatifRtgJeu : garder le retargeter du jeu (sans IK des bras), pour séparer les deux effets
		UIKRetargeter* Copie = FParse::Param(FCommandLine::Get(), TEXT("VCGeneriqueNatifRtgJeu")) ? nullptr : ActifNatif<UIKRetargeter>(FString::Printf(TEXT("RTG_Manny_%s_IK"), *Perso));
		UAnimInstance* AI = P.Corps->GetAnimInstance();
		int32 N = 0;
		for (TFieldIterator<FStructProperty> It(AI ? AI->GetClass() : nullptr); Copie && It; ++It)
			if (It->Struct == FAnimNode_RetargetPoseFromMesh::StaticStruct())
			{
				It->ContainerPtrToValuePtr<FAnimNode_RetargetPoseFromMesh>(AI)->IKRetargeterAsset = Copie;
				++N;
			}
		P.Natif = MakeShared<FVCNatif>();
		P.NatifMannequin = MakeShared<FVCNatif>();
		const bool bR = P.NatifMannequin->PreparerReport(ActifNatif<UIKRetargeter>(TEXT("RTG_VC_mannequin")), Ref, J->GetMesh()->GetSkeletalMeshAsset());
		const bool bP = ModeNatif() >= 2 && P.Natif->PreparerPrises(ActifNatif<UIKRigDefinition>(FString::Printf(TEXT("IK_%s_Bras"), *Perso)), C->GetSkeletalMeshAsset());
		UE_LOG(LogVCGenerique, Display, TEXT("natif %s : %d nœuds de report changés, report mannequin %d, prises %d"), *Perso, N, bR, bP);
	}
	UE_LOG(LogVCGenerique, Display, TEXT("joueur %s, taille %.2f fois la référence"), *Perso, P.K);
	return Persos.Add(P);
}

void UVCGeneriqueSousSysteme::Vider()
{
	for (FVCGPerso& P : Persos)
	{
		if (P.Corps.IsValid()) VCBras::Retirer(P.Corps.Get());
		if (P.bRobe) Robe(int32(&P - Persos.GetData()), false);
		if (P.Source.IsValid()) P.Source->DestroyComponent();
		if (P.bJoueur)
		{
			if (UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) Inter->GesteFin();
			if (ACharacter* J = Cast<ACharacter>(P.Acteur.Get())) J->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
		}
		else if (P.Acteur.IsValid()) P.Acteur->Destroy();
	}
	Persos.Reset();
	for (FVCGObjet& O : Objets)
	{
		O.Monde = O.Repos = O.Pose0;
		O.Porteur = INDEX_NONE;
		O.bPose = true;
		O.bOuvert = false;
		O.AnimSeule.Reset();
		O.Angles.Reset();
		O.Depl.Reset();
		if (O.Acteur.IsValid()) O.Acteur->GetRootComponent()->SetWorldTransform(O.Monde);
		PoserPieces(O, Fiches[O.Fiche]);
		Evenement(O, TEXT("noir"));
	}
}

// ------------------------------------------------------------------ gestes de la famille

const FVCGAction* UVCGeneriqueSousSysteme::Act(const FVCGPerso& P, const FString& Action) const
{
	if (!Objets.IsValidIndex(P.Objet)) return nullptr;
	const FVCGFiche& F = Fiches[Objets[P.Objet].Fiche];
	if (const FVCGAction* Propre = F.Gestes.Find(Action)) return Propre;        // geste propre à l'objet, sinon celui de la famille
	const FVCGFamille* Fa = Familles.Find(F.Famille);
	return Fa ? Fa->Actions.Find(Action) : nullptr;
}

const FVCGFiche* UVCGeneriqueSousSysteme::FicheRef(const FVCGPerso& P, const FString& Action) const
{
	if (!Objets.IsValidIndex(P.Objet)) return nullptr;
	const FVCGFiche& F = Fiches[Objets[P.Objet].Fiche];
	const FVCGAction* A = Act(P, Action);
	const FVCGFamille* Fa = Familles.Find(F.Famille);
	const FString Nom = A && !A->Reference.IsEmpty() ? A->Reference : (!F.Reference.IsEmpty() ? F.Reference : (Fa ? Fa->Reference : FString()));
	return Fiches.Find(Nom);
}

UAnimSequence* UVCGeneriqueSousSysteme::Clip(const FVCGPerso& P, const FString& Action)
{
	const FVCGAction* A = Act(P, Action);
	if (!A || A->Clip.IsEmpty()) return nullptr;
	UAnimSequence* S = LoadObject<UAnimSequence>(nullptr, *A->Clip);
	if (S) Gardes.AddUnique(S);
	return S;
}

float UVCGeneriqueSousSysteme::Lire(USkeletalMeshComponent* Source, UAnimSequence* S, float T) const
{
	if (!Source || !S) return 0.f;
	const UAnimSingleNodeInstance* N = Source->GetSingleNodeInstance();
	if (!N || N->GetAnimationAsset() != S)
	{
		Source->SetAnimation(S);
		Source->Stop();
	}
	T = FMath::Clamp(T, 0.f, S->GetPlayLength());
	Source->SetPosition(T, false);
	Source->TickAnimation(0.f, false);
	Source->RefreshBoneTransforms();
	Source->FinalizeBoneTransform();
	return S->GetPlayLength();
}

FTransform UVCGeneriqueSousSysteme::ObjetSource(const USkeletalMeshComponent* Source, const FVector& Origine) const
{
	// os « objet » du geste : objet tourné comme à son repos, ses axes (x devant) alignés sur le devant du personnage (+Y du composant)
	const FTransform B = Source->GetSocketTransform(TEXT("objet"), RTS_Component);
	const FTransform R0 = Repos(Source->GetSkeletalMeshAsset(), TEXT("objet"));
	const FQuat Q = B.GetRotation() * R0.GetRotation().Inverse() * FQuat(FVector::UpVector, HALF_PI);
	return FTransform(Q, B.GetLocation() - Q.RotateVector(Origine));
}

bool UVCGeneriqueSousSysteme::LireRef(int32 k, const FString& Action)
{
	FVCGPerso& P = Persos[k];
	const FVCGAction* A = Act(P, Action);
	UAnimSequence* S = Clip(P, Action);
	if (!A || !S) return false;
	const FVCGFiche& F = Fiches[Objets[P.Objet].Fiche];
	const FVCGFamille& Fa = Familles[F.Famille];
	const FVCGFiche* R = FicheRef(P, Action);
	if (!R) return false;
	USkeletalMeshComponent* Src = P.Source.Get();
	// l'instant où les mains tiennent : le contact de la prise, la fin de la pose ; pour s'asseoir, le début du geste
	const float T = Action == TEXT("prendre") ? A->Contact : (Action == TEXT("poser") ? A->Pose : 0.f);
	Lire(Src, S, T);
	FVCGRef& Ref = P.Ref;
	Ref = FVCGRef();
	Ref.Objet = ObjetSource(Src, R->Origine);
	const TArray<FString>& Cotes = Fa.Mains;
	int32 N = 0;
	for (int32 c = 0; c < 2; ++c)
	{
		if (!Cotes.Contains(COTES[c])) continue;
		const FVCGPrise* G = R->Prises.Find(COTES[c]);
		if (!G) continue;
		const FBrasOs O = BrasOs(Src, c);
		const FVector Prise = Ref.Objet.TransformPosition(G->P);
		const FVector Po = Comp(Src, O.Main), Ma = Comp(Src, O.Majeur);
		const FQuat Inv = Ref.Objet.GetRotation().Inverse();
		Ref.Decalage[c] = Inv.RotateVector(Ma - Prise);
		Ref.Doigts[c] = Inv.RotateVector((Ma - Po).GetSafeNormal());
		Ref.Pouce[c] = Inv.RotateVector((Comp(Src, O.Index) - Comp(Src, O.Petit)).GetSafeNormal());
		Ref.Milieu += Prise;
		++N;
		UE_LOG(LogVCGenerique, Verbose, TEXT("%s : main %s à %.1f cm de la prise (%s)"), *Action, COTES[c], (Ma - Prise).Size(), *Ref.Decalage[c].ToString());
	}
	// prendre et poser : la main autour de sa prise est celle de la tenue (« porter »). Au contact, le geste de référence peut tenir une anse
	// encore couchée, qu'il relève ensuite ; en jeu l'anse reste levée
	if (UAnimSequence* Sp = N && (Action == TEXT("prendre") || Action == TEXT("poser")) ? Clip(P, TEXT("porter")) : nullptr)
	{
		Lire(Src, Sp, 0.f);
		const FTransform Tenu = ObjetSource(Src, R->Origine);
		const FQuat Inv = Tenu.GetRotation().Inverse();
		for (int32 c = 0; c < 2; ++c)
		{
			const FVCGPrise* G = R->Prises.Find(COTES[c]);
			if (!G || !Cotes.Contains(COTES[c])) continue;
			const FBrasOs O = BrasOs(Src, c);
			const FVector Po = Comp(Src, O.Main), Ma = Comp(Src, O.Majeur);
			Ref.Decalage[c] = Inv.RotateVector(Ma - Tenu.TransformPosition(G->P));
			Ref.Doigts[c] = Inv.RotateVector((Ma - Po).GetSafeNormal());
			Ref.Pouce[c] = Inv.RotateVector((Comp(Src, O.Index) - Comp(Src, O.Petit)).GetSafeNormal());
		}
		Lire(Src, S, T);
	}
	if (N) Ref.Milieu /= N;
	else Ref.Milieu = Ref.Objet.TransformPosition(R->Assise);
	Ref.bOk = true;
	return true;
}

namespace
{
	/** L'objet basculé de `Deg` degrés autour de `Pivot` : son haut s'éloigne dans le sens `Devant`. */
	FTransform Basculer(const FTransform& Obj, const FVector& Pivot, const FVector& Devant, double Deg)
	{
		const FQuat R(FVector::CrossProduct(FVector::UpVector, Devant).GetSafeNormal(), FMath::DegreesToRadians(Deg));
		return FTransform(R * Obj.GetRotation(), Pivot + R.RotateVector(Obj.GetLocation() - Pivot), Obj.GetScale3D());
	}
}

// la consigne des deux mains : libres comme dans le geste, ou collées aux prises de l'objet `Obj` (Tient 0..1)
void UVCGeneriqueSousSysteme::Bras(int32 k, const FTransform& Obj, float Tient, float Poids, float Forme)
{
	FVCGPerso& P = Persos[k];
	USkeletalMeshComponent* Src = P.Source.Get();
	USkeletalMeshComponent* Corps = P.Corps.Get();
	if (!Src || !Corps || !Objets.IsValidIndex(P.Objet)) return;
	const FVCGObjet& O = Objets[P.Objet];
	const FVCGFiche& F = Fiches[O.Fiche];
	const FVCGFamille& Fa = Familles[F.Famille];
	const FVCGAction* A = Act(P, P.Action);
	const bool bPorte = P.Etat == FVCGPerso::EEtat::Porte || (P.Etat == FVCGPerso::EEtat::Aller && O.Porteur == k && P.Action == TEXT("porter"));
	const FTransform Sc = P.Scene;
	FVCBrasConsigne C;
	for (int32 c = 0; c < 2; ++c)
	{
		FVCMain& H = C.Main[c];
		const FVCGPrise* G = !P.bUsage && Fa.Mains.Contains(COTES[c]) ? F.Prises.Find(COTES[c]) : nullptr;
		const FBrasOs Os_ = BrasOs(Src, c);
		const FVector Ep = Comp(Src, Os_.Haut), Co = Comp(Src, Os_.Bas), Po = Comp(Src, Os_.Main), Do = Comp(Src, Os_.Majeur);
		const FVector Ix = Comp(Src, Os_.Index), Pk = Comp(Src, Os_.Petit);
		auto Monde = [&Sc](const FVector& V) { return Sc.TransformVectorNoScale(V); };
		const FQuat Charn = VCBras::Repere((Po - Co).GetSafeNormal(), VCBras::Charniere(Ep, Co, Po));
		H.DirBras = Monde((Co - Ep).GetSafeNormal());
		H.DirAvant = Monde((Po - Co).GetSafeNormal());
		H.DoigtsRel = Charn.UnrotateVector((Do - Po).GetSafeNormal());
		H.PouceRel = Charn.UnrotateVector((Ix - Pk).GetSafeNormal());
		VCBras::AnglesRel(H.DoigtsRel, H.PouceRel, H.PliVoulu, H.PronVoulu);
		const FVector PoleGeste = Monde((Co - (Ep + Po) * 0.5).GetSafeNormal());
		const FBrasOs Affiche = BrasOs(Corps, c);
		const FVector EpauleIci = Corps->GetBoneLocation(Affiche.Haut);
		H.Forme = G ? G->Forme : VCBras::Repos;                 // les doigts vont du repos à la forme de la prise avec Tient
		H.PoidsForme = Forme;
		H.Poids = Poids;
		H.Tient = G ? Tient : 0.f;
		H.Coude = PoleGeste;
		if (P.bUsage)
		{
			BrasUsage(k, c, H, Sc);
			if (H.Tient > 0.f && P.Portee[c] <= 0.f)
			{
				const USkeletalMesh* M = Corps->GetSkeletalMeshAsset();
				const FVector A_ = Repos(M, Affiche.Haut).GetLocation(), B_ = Repos(M, Affiche.Bas).GetLocation(), C_ = Repos(M, Affiche.Main).GetLocation();
				P.Portee[c] = FVector::Dist(A_, B_) + FVector::Dist(B_, C_) + FVector::Dist(C_, Repos(M, Affiche.Majeur).GetLocation());
			}
			P.Tendu[c] = H.Tient > 0.f ? FVector::Dist(EpauleIci, H.Paume) / FMath::Max(1.f, P.Portee[c]) : 0.f;
			// une pièce qui part hors de portée est lâchée : elle finit sa course seule
			if (P.MainU[c].bPiece) H.Tient *= 1.f - Lisse(0.96f, 1.08f, P.Tendu[c]);
		}
		else if (G)
		{
			// la main autour de la prise comme sur le corps de référence autour de la sienne ; suit la pièce mobile
			// un objet rond à anse se prend d'où l'on vient : la main garde sa pose par rapport au personnage
			// (la bascule de la caisse, faite autour des prises, ne tourne pas les mains)
			const FQuat Q = F.bRond ? Sc.GetRotation() * P.Ref.Objet.GetRotation() : Basculer(Obj, FVector::ZeroVector, Sc.TransformVectorNoScale(FVector(0, 1, 0)), Fa.Mains.Num() >= 2 ? -P.Incline : 0.f).GetRotation();
			H.Paume = Obj.TransformPosition(G->P) + Q.RotateVector(P.Ref.Decalage[c]);
			if (Epaisseur() && Corrige() && Fa.Mains.Num() >= 2 && O.Volumes.Num())
			{
				H.bGene = true;
				H.Gene = Obj;
				H.GeneMin = O.Volumes[0].Min;
				H.GeneMax = O.Volumes[0].Max;
			}
			H.Doigts = Q.RotateVector(P.Ref.Doigts[c]);
			H.Pouce = Q.RotateVector(P.Ref.Pouce[c]);
			H.bPoignee = G->Forme == VCBras::Poing || G->Forme == VCBras::Anse;
			if (P.Portee[c] <= 0.f)
			{
				const USkeletalMesh* M = Corps->GetSkeletalMeshAsset();
				const FVector A_ = Repos(M, Affiche.Haut).GetLocation(), B_ = Repos(M, Affiche.Bas).GetLocation(), C_ = Repos(M, Affiche.Main).GetLocation();
				P.Portee[c] = FVector::Dist(A_, B_) + FVector::Dist(B_, C_) + FVector::Dist(C_, Repos(M, Affiche.Majeur).GetLocation());
			}
			P.Tendu[c] = FVector::Dist(EpauleIci, H.Paume) / FMath::Max(1.f, P.Portee[c]);
		}
		else if (F.Famille == TEXT("siege"))
		{
			// assis, les mains se posent sur les cuisses de ce corps-ci, quelle que soit leur longueur
			float Pose = 1.f;
			if (P.Action == TEXT("asseoir")) Pose = A ? Lisse(A->Assis - 0.25f, A->Assis + 0.45f, P.T) : 0.f;
			else if (P.Action == TEXT("lever")) Pose = 1.f - Lisse(0.f, 0.5f, P.T);
			const FVector Hanche = Corps->GetBoneLocation(Os(Corps, c ? TEXT("thigh_r") : TEXT("thigh_l"), c ? TEXT("R Thigh") : TEXT("L Thigh")));
			const FVector Genou = Corps->GetBoneLocation(Os(Corps, c ? TEXT("calf_r") : TEXT("calf_l"), c ? TEXT("R Calf") : TEXT("L Calf")));
			const FVector Long = (Genou - Hanche).GetSafeNormal();
			const FVector Dedans = Sc.TransformVectorNoScale(FVector(c ? 1 : -1, 0, 0));
			const FVector Dessus = (FVector::UpVector - Long * Long.Z).GetSafeNormal();
			H.Tient = Pose;
			H.Paume = Hanche + (Genou - Hanche) * 0.68f + Dessus * 9.5f * P.K;
			H.Doigts = (Long + Dedans * 0.2f - Dessus * 0.12f).GetSafeNormal();
			H.Pouce = Dedans;
			H.Coude = (-Dedans * 0.7f - Sc.TransformVectorNoScale(FVector(0, 1, 0)) * 0.7f).GetSafeNormal();
			H.Forme = VCBras::Plat;
			P.Tendu[c] = 0.f;
		}
		if (bPorte)
		{
			// en marchant, la tenue se superpose à la locomotion : la main libre reste à l'allure, la main qui tient a sa place par rapport au corps
			if (!G) { H.Poids = 0.f; H.PoidsForme = 0.f; continue; }
			const FVector Cote = Sc.TransformVectorNoScale(FVector(c ? -1 : 1, 0, 0)), Devant = Sc.TransformVectorNoScale(FVector(0, 1, 0));
			if (P.TLever <= 0.f) H.Coude = (Cote * 0.8 - Devant * 0.5 - FVector(0, 0, 0.2)).GetSafeNormal();     // levé : le coude du geste
		}
		if (H.Tient > 0.95f && H.Poids > 0.95f)
		{
			P.Vise[c] = Corps->GetComponentTransform().InverseTransformPosition(H.Paume);
			P.bVise[c] = true;
		}
		else P.bVise[c] = false;
	}
	// comparaison : voie native sans les prises (rien à poser) ou avec l'IK Rig d'Unreal à la place de notre solveur
	if (!ModeNatif()) VCBras::Poser(Corps, C);
	else if (ModeNatif() >= 2 && P.Natif && P.Natif->SaitTenir()) { C.Natif = P.Natif; VCBras::Poser(Corps, C); }
	// un corps qui n'atteint pas la prise avec le geste de la famille fléchit et se penche un peu plus
	if (P.Etat == FVCGPerso::EEtat::Geste)
	{
		float Manque = -100.f;
		for (int32 c = 0; c < 2; ++c)
			if (C.Main[c].Tient > 0.3f && P.Portee[c] > 0.f) Manque = FMath::Max(Manque, (P.Tendu[c] - 0.96f) * P.Portee[c]);
		if (Manque > -99.f) P.Extra = FMath::Clamp(P.Extra + Manque * FMath::Min(1.f, GetWorld()->GetDeltaSeconds() * 7.f), 0.f, 30.f);
	}
}

// ------------------------------------------------------------------ actions

void UVCGeneriqueSousSysteme::Jouer(int32 k, const FString& Action)
{
	FVCGPerso& P = Persos[k];
	P.Action = Action;
	P.T = 0.f;
	P.bUsage = false;
}

bool UVCGeneriqueSousSysteme::Commencer(int32 k, const FString& Verbe, int32 Objet)
{
	FVCGPerso& P = Persos[k];
	if (!Objets.IsValidIndex(Objet)) return false;
	FVCGObjet& O = Objets[Objet];
	const FVCGFiche& F = Fiches[O.Fiche];
	if (!F.Qui.Contains(P.Age) || !F.Actions.Contains(Verbe))
	{
		UE_LOG(LogVCGenerique, Display, TEXT("%s ne peut pas %s %s"), *P.Nom, *Verbe, *O.Nom);
		return false;
	}
	if (O.Porteur != INDEX_NONE && O.Porteur != k) return false;          // réservé à un autre
	P.Objet = Objet;
	Jouer(k, Verbe);
	if (!LireRef(k, Verbe)) return false;
	O.Porteur = k;
	const FVCGAction* A = Act(P, Verbe);
	// ---- se placer par rapport à l'objet comme le corps de référence par rapport au sien, à la taille du personnage
	const FVector Ici = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get())->GetMesh()->GetComponentLocation() : P.Acteur->GetActorLocation();
	const bool bSiege = F.Famille == TEXT("siege");
	const FVector CibleObj = bSiege ? O.Monde.TransformPosition(F.Assise) : [&]()
	{
		FVector S = FVector::ZeroVector;
		int32 N = 0;
		for (const FString& M : Familles[F.Famille].Mains)
			if (const FVCGPrise* G = F.Prises.Find(M)) { S += O.Monde.TransformPosition(G->P); ++N; }
		return N ? S / N : O.Monde.GetLocation();
	}();
	float Yaw;
	Yaw = O.Monde.Rotator().Yaw - P.Ref.Objet.Rotator().Yaw;
	// une anse se prend de deux côtés : celui d'où l'on vient
	if (F.bRond && FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw + 90.f, Lacet(CibleObj - Ici))) > 90.f) Yaw += 180.f;
	const FQuat Qs = FRotator(0.f, Yaw, 0.f).Quaternion();
	FVector Pieds = CibleObj - Qs.RotateVector(FVector(P.Ref.Milieu.X, P.Ref.Milieu.Y, 0) * P.K);
	// un corps plus avancé (ventre, hanches, cuisses) que celui du geste se tient d'autant plus en arrière pour prendre
	P.Ecart = P.Haut = P.Levee = P.Releve = P.Extra = P.Incline = P.HautVise = P.DegVise = 0.f;   // rien du geste d'avant
	P.Retrait = Epaisseur() && !bSiege ? FMath::Clamp(VCCorps::Avance(P.Corps.Get()) - VCCorps::Avance(P.Source.Get()) * P.K, 0.f, 15.f) : 0.f;
	Pieds -= Qs.RotateVector(FVector(0, 1, 0)) * P.Retrait;
	Pieds.Z = Sol(FVector(Pieds.X, Pieds.Y, CibleObj.Z));
	// et si ses jambes, debout à cette place, sont dans l'objet (mollets, pieds ou cuisses plus forts), il s'en éloigne d'autant : en arrière
	// d'un objet à prendre (2 cm de plus pour les genoux qui avancent en s'accroupissant), en avant d'un siège, devant lequel il se tourne
	if (Epaisseur() && Corrige() && P.Corps.IsValid())
	{
		const FVector Devant = Qs.RotateVector(FVector(0, 1, 0));
		const FVector Loin = Devant * (((Pieds - CibleObj) | Devant) > 0.f ? 1.f : -1.f);
		const FVector U = O.Monde.InverseTransformVector(Loin);
		const FTransform Ici_ = P.Corps->GetComponentTransform(), La(Qs, Pieds);
		TArray<VCCorps::FPoint> Pts;
		VCCorps::Points(P.Corps.Get(), 0, Pts, true);      // au repos : en marche, la jambe avancée le faisait reculer de 9 cm et se coucher sur l'objet
		double Faut = 0.0;
		for (const VCCorps::FPoint& X : Pts)
		{
			if (X.Zone != VCCorps::Jambes && X.Zone != VCCorps::Tronc) continue;
			const FVector Q = O.Monde.InverseTransformPosition(La.TransformPositionNoScale(Ici_.InverseTransformPositionNoScale(X.P)));
			for (const FVCVolume& V : O.Volumes) Faut = FMath::Max(Faut, V.Sortie(Q, U) + 1.0);
		}
		// un objet posé bas se prend accroupi : les genoux avancent davantage
		const float Marge = bSiege ? 1.5f : (CibleObj.Z - Pieds.Z < 50.f ? 4.5f : 2.f);
		const float Recul = FMath::Min(bSiege ? 7.f : 12.f, float(Faut) + Marge);      // devant un siège, pas plus : il finit assis là
		Pieds += Loin * Recul;
		Pieds.Z = Sol(FVector(Pieds.X, Pieds.Y, CibleObj.Z));
		UE_LOG(LogVCGenerique, Display, TEXT("%s %s %s : recul %.1f cm (ventre %.1f, jambes %.1f)"), *P.Nom, *Verbe, *O.Nom, P.Retrait + Recul, P.Retrait, Faut);
	}
	P.Scene = FTransform(Qs, Pieds);
	P.LacetObjet = O.Monde.Rotator().Yaw - Yaw;
	P.Dz = CibleObj.Z - (Pieds.Z + P.Ref.Milieu.Z * P.K);
	P.But = Pieds;
	// un siège s'aborde de face : on passe par un point devant lui, sans frôler ses pieds en arrivant, et on se tourne un peu à l'écart
	P.Degage = FVector::ZeroVector;
	if (bSiege && Epaisseur() && Corrige())
	{
		const FVector Devant = Qs.RotateVector(FVector(0, 1, 0));
		P.Degage = Devant * (((Pieds - CibleObj) | Devant) > 0.f ? 1.f : -1.f);
		const FVector Face = Pieds + P.Degage * 35.f;
		if (FVector::Dist2D(Ici, Face) > 20.f && ((Ici - Pieds) | P.Degage) < 30.f)
		{
			Tracer(k, Ici, Face);
			P.Chemin.Add(Face);
		}
		else Tracer(k, Ici, Pieds);
	}
	else Tracer(k, Ici, Pieds);
	P.Lacet = Yaw;
	P.Etat = FVCGPerso::EEtat::Aller;
	P.TEtat = 0.f;
	P.Avant = O.Monde;
	UE_LOG(LogVCGenerique, Display, TEXT("%s : %s %s (écart de hauteur %.0f cm, recul %.1f cm)"), *P.Nom, *Verbe, *O.Nom, P.Dz, P.Retrait);
	return true;
}

void UVCGeneriqueSousSysteme::Finir(int32 k)
{
	FVCGPerso& P = Persos[k];
	if (P.Ordres.Num()) P.Ordres.RemoveAt(0);
}

// le plus court chemin au sol qui contourne les objets posés (rectangles de leurs maillages) ; l'objet porté n'en est pas un
void UVCGeneriqueSousSysteme::Tracer(int32 k, const FVector& Depart, const FVector& But)
{
	FVCGPerso& P = Persos[k];
	P.Chemin.Reset();
	struct FBoite { FVector2D C, X, Y, D; double Marge; };
	TArray<FBoite> Boites;
	auto Ecart = [](const FBoite& B, const FVector2D& Q)
	{
		const FVector2D R = Q - B.C;
		return FMath::Max(FMath::Abs(FVector2D::DotProduct(R, B.X)) - B.D.X, FMath::Abs(FVector2D::DotProduct(R, B.Y)) - B.D.Y);
	};
	const FVector2D A0(Depart), A1(But);
	for (const FVCGObjet& O : Objets)
	{
		if (O.Porteur == k && P.Etat == FVCGPerso::EEtat::Porte) continue;
		if (!O.Acteur.IsValid() || !O.Boite.IsValid) continue;
		FBoite B;
		B.X = FVector2D(O.Monde.TransformVectorNoScale(FVector::XAxisVector)).GetSafeNormal();
		if (B.X.IsNearlyZero()) B.X = FVector2D(1, 0);
		B.Y = FVector2D(-B.X.Y, B.X.X);
		B.C = FVector2D(O.Monde.TransformPosition(O.Boite.GetCenter()));
		B.D = FVector2D::ZeroVector;
		for (int32 c = 0; c < 8; ++c)
		{
			const FVector Coin(c & 1 ? O.Boite.Max.X : O.Boite.Min.X, c & 2 ? O.Boite.Max.Y : O.Boite.Min.Y, c & 4 ? O.Boite.Max.Z : O.Boite.Min.Z);
			const FVector2D R = FVector2D(O.Monde.TransformPosition(Coin)) - B.C;
			B.D.X = FMath::Max(B.D.X, FMath::Abs(FVector2D::DotProduct(R, B.X)));
			B.D.Y = FMath::Max(B.D.Y, FMath::Abs(FVector2D::DotProduct(R, B.Y)));
		}
		// au départ ou à l'arrivée tout contre l'objet : la marge de celui-ci se réduit d'autant
		B.Marge = FMath::Clamp(FMath::Min(Ecart(B, A0), Ecart(B, A1)) - 1.0, -8.0, 18.0);
		Boites.Add(B);
	}
	auto Libre = [&Boites](const FVector2D& U, const FVector2D& V)
	{
		for (const FBoite& B : Boites)
		{
			double T0 = 0.0, T1 = 1.0;
			const FVector2D Ru = U - B.C, Rv = V - B.C;
			const FVector2D Axes[2] = { B.X, B.Y };
			for (int32 a = 0; a < 2 && T0 < T1; ++a)
			{
				const double P0 = FVector2D::DotProduct(Ru, Axes[a]), Dp = FVector2D::DotProduct(Rv, Axes[a]) - P0;
				const double H = (a ? B.D.Y : B.D.X) + B.Marge;
				if (FMath::Abs(Dp) < 1e-6) { if (FMath::Abs(P0) >= H) T0 = 2.0; continue; }
				const double E = (-H - P0) / Dp, F = (H - P0) / Dp;
				T0 = FMath::Max(T0, FMath::Min(E, F));
				T1 = FMath::Min(T1, FMath::Max(E, F));
			}
			if (T0 < T1) return false;
		}
		return true;
	};
	if (Libre(A0, A1)) return;
	TArray<FVector2D> N = { A0, A1 };
	for (const FBoite& B : Boites)
		for (int32 i = 0; i < 4; ++i) N.Add(B.C + B.X * (B.D.X + 32.0) * (i & 1 ? 1 : -1) + B.Y * (B.D.Y + 32.0) * (i & 2 ? 1 : -1));
	TArray<double> Dist;
	TArray<int32> Avant;
	TArray<bool> Vu;
	Dist.Init(1e18, N.Num()); Avant.Init(INDEX_NONE, N.Num()); Vu.Init(false, N.Num());
	Dist[0] = 0.0;
	for (;;)
	{
		int32 i = INDEX_NONE;
		for (int32 j = 0; j < N.Num(); ++j) if (!Vu[j] && Dist[j] < 1e17 && (i == INDEX_NONE || Dist[j] < Dist[i])) i = j;
		if (i == INDEX_NONE || i == 1) break;
		Vu[i] = true;
		for (int32 j = 1; j < N.Num(); ++j)
		{
			const double D = Dist[i] + FVector2D::Distance(N[i], N[j]);
			if (!Vu[j] && D < Dist[j] && Libre(N[i], N[j])) { Dist[j] = D; Avant[j] = i; }
		}
	}
	for (int32 i = Avant[1]; i > 0; i = Avant[i]) P.Chemin.Insert(FVector(N[i].X, N[i].Y, But.Z), 0);
}

// ------------------------------------------------------------------ déroulé

void UVCGeneriqueSousSysteme::Suivre(int32 k, float Dt)
{
	TickPerso(k, Dt);
	const USkeletalMeshComponent* Corps = Persos[k].Corps.Get();
	const bool bProche = Corps && Objets.ContainsByPredicate([&](const FVCGObjet& O) { return O.Porteur == k || FVector::Dist2D(O.Monde.GetLocation(), Corps->Bounds.Origin) < 130.0; });
	Robe(k, bProche);
	Penetration(k);     // mesuré une fois l'objet placé pour cette image
}

void UVCGeneriqueSousSysteme::TickPerso(int32 k, float Dt)
{
	FVCGPerso& P = Persos[k];
	ACharacter* J = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get()) : nullptr;
	USkeletalMeshComponent* Corps = P.Corps.Get();
	USkeletalMeshComponent* Src = P.Source.Get();
	if (!Corps || !Src || !P.Acteur.IsValid()) return;
	UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	UVCGesteAnim* Anim = P.bJoueur ? (P.Mannequin.IsValid() ? Cast<UVCGesteAnim>(P.Mannequin->GetAnimInstance()) : nullptr) : Cast<UVCGesteAnim>(Corps->GetAnimInstance());
	if (!P.bJoueur && Anim) Anim->Avancer(Dt);
	P.TEtat += Dt;
	Mesurer(k);
	if (P.bSeul && !P.Ordres.Num() && P.Etat == FVCGPerso::EEtat::Libre) Autonomie(k);
	const FString Verbe = P.Ordres.Num() ? P.Ordres[0][0] : FString();

	// ---- prendre le prochain ordre
	if ((P.Etat == FVCGPerso::EEtat::Libre || P.Etat == FVCGPerso::EEtat::Porte || P.Etat == FVCGPerso::EEtat::Assis) && P.Ordres.Num())
	{
		const TArray<FString>& O = P.Ordres[0];
		if (Verbe == TEXT("attendre"))
		{
			P.Attente += Dt;
			if (P.Attente >= FCString::Atof(*O[1])) { P.Attente = 0.f; Finir(k); }
		}
		else if (P.Etat == FVCGPerso::EEtat::Libre && (Verbe == TEXT("prendre") || Verbe == TEXT("asseoir")))
		{
			const int32 i = Objets.IndexOfByPredicate([&O](const FVCGObjet& X) { return X.Nom == O[1]; });
			if (!Commencer(k, Verbe, i)) Finir(k);
		}
		else if (P.Etat == FVCGPerso::EEtat::Libre && O.Num() > 1)
		{
			// usage d'un objet à sa place, ou action sans geste
			const int32 i = Objets.IndexOfByPredicate([&O](const FVCGObjet& X) { return X.Nom == O[1]; });
			const int32 Avant = P.Objet;
			P.Objet = i;
			const FVCGAction* Ac = Act(P, Verbe);
			if (Ac && Ac->Type == EVCGType::SansGeste) { SansGeste(Objets[i], Verbe); P.Objet = Avant; Finir(k); }
			else if (!Ac || Ac->Type != EVCGType::Usage || !CommencerUsage(k, Verbe, i)) { P.Objet = Avant; Finir(k); }
		}
		else if (P.Etat == FVCGPerso::EEtat::Porte && (Verbe == TEXT("hausser") || Verbe == TEXT("baisser")))
		{
			P.bHaut = Verbe == TEXT("hausser");
			if (P.bHaut ? P.TLever >= P.Duree && P.Duree > 0.f : P.TLever <= 0.f) Finir(k);
		}
		else if (P.Etat == FVCGPerso::EEtat::Porte && Act(P, Verbe) && Act(P, Verbe)->Type == EVCGType::UsagePorte)
		{
			if (P.TLever > 0.f) P.Ordres.Insert({ TEXT("baisser") }, 0);
			else if (!CommencerUsage(k, Verbe, P.Objet)) Finir(k);
		}
		else if (P.Etat == FVCGPerso::EEtat::Porte && Verbe == TEXT("porter"))
		{
			const FVector But(FCString::Atof(*O[1]), FCString::Atof(*O[2]), 0.f);
			P.But = Plan(But);
			Tracer(k, P.bJoueur ? J->GetMesh()->GetComponentLocation() : P.Acteur->GetActorLocation(), P.But);
			P.Allure = O.Num() > 3 && O[3] == TEXT("course") && Familles[Fiches[Objets[P.Objet].Fiche].Famille].bCourse ? 1.f : 0.f;
			P.Etat = FVCGPerso::EEtat::Aller;
			P.Action = TEXT("porter");
			P.Avant = Objets[P.Objet].Monde;                    // la tenue se raccorde à partir de là
			P.AvantRel = P.Brut.GetRelativeTransform(P.bJoueur ? J->GetMesh()->GetComponentTransform() : Corps->GetComponentTransform());
			P.TEtat = 0.f;
		}
		else if (P.Etat == FVCGPerso::EEtat::Porte && Verbe == TEXT("poser") && (P.bHaut || P.TLever > 0.f))
		{
			P.Ordres.Insert({ TEXT("baisser") }, 0);       // ce qu'on tient levé est d'abord redescendu
		}
		else if (P.Etat == FVCGPerso::EEtat::Porte && Verbe == TEXT("poser"))
		{
			Jouer(k, TEXT("poser"));
			FVCGObjet& Ob = Objets[P.Objet];
			const FVCGFiche& F = Fiches[Ob.Fiche];
			LireRef(k, TEXT("poser"));
			const FTransform Base = P.bJoueur ? J->GetMesh()->GetComponentTransform() : Corps->GetComponentTransform();
			P.Scene = FTransform(Base.GetRotation(), Base.GetLocation());
			// l'objet ira à sa hauteur de repos sur le sol, devant le personnage
			const FVector Devant = P.Scene.TransformPosition(P.Ref.Milieu * P.K);
			double Zsol = Sol(FVector(Devant.X, Devant.Y, P.Scene.GetLocation().Z + 100.0));
			if (F.bALEau) Zsol = FMath::Max(Zsol, -8.0);     // la nasse se pose sur l'eau, pas au fond
			double Hp = 0.0;
			int32 N = 0;
			for (const FString& M : Familles[F.Famille].Mains) if (const FVCGPrise* G = F.Prises.Find(M)) { Hp += G->P.Z * F.Echelle; ++N; }
			P.Dz = float(Zsol + (N ? Hp / N : 0.0) - Devant.Z);
			P.Avant = P.Brut;      // la place non écartée : Degager ajoute l'écart à chaque image
			P.Etat = FVCGPerso::EEtat::Geste;
			P.TEtat = 0.f;
			if (P.bJoueur)
			{
				P.Mannequin = Inter ? Inter->GesteDebut(UVCGesteAnim::StaticClass()) : nullptr;
				J->GetCharacterMovement()->StopMovementImmediately();
				J->GetCharacterMovement()->DisableMovement();
			}
		}
		else if (P.Etat == FVCGPerso::EEtat::Assis && Verbe == TEXT("lever"))
		{
			Jouer(k, TEXT("lever"));
			P.Etat = FVCGPerso::EEtat::Geste;
			P.TEtat = 0.f;
		}
		else Finir(k);      // ordre sans objet dans cet état
	}

	const bool bPorteQqch = Objets.IsValidIndex(P.Objet) && Objets[P.Objet].Porteur == k;

	// ---- marcher jusqu'à la place
	if (P.Etat == FVCGPerso::EEtat::Aller || P.Etat == FVCGPerso::EEtat::Tourner)
	{
		const FVector Ici = P.bJoueur ? J->GetMesh()->GetComponentLocation() : P.Acteur->GetActorLocation();
		if (P.Chemin.Num() && (P.Chemin[0] - Ici).Size2D() < (P.bJoueur ? 25.f : 8.f)) P.Chemin.RemoveAt(0);
		const bool bPassage = P.Chemin.Num() > 0;
		FVector D = (bPassage ? P.Chemin[0] : P.But) - Ici;
		D.Z = 0;
		const bool bPorte = P.Action == TEXT("porter");
		const float Vitesse = P.Allure > 0.5f ? 220.f : (bPorte && Fiches[Objets[P.Objet].Fiche].Poids > 10.f ? 95.f : 125.f);
		if (P.Etat == FVCGPerso::EEtat::Aller && (bPassage || D.Size() > (P.bJoueur ? (bPorte ? 40.f : 45.f) : (P.Degage.IsZero() || P.Action != TEXT("asseoir") ? 6.f : 22.f))))
		{
			if (P.bJoueur)
			{
				// le joueur marche à sa propre allure : la lente du promeneur (bLent), ou la sienne pour courir
				Lent(J, P.Allure < 0.5f);
				J->AddMovementInput(D.GetSafeNormal(), 1.f);
			}
			else
			{
				const float Cap = P.Acteur->GetActorRotation().Yaw + 90.f;
				const float Neuf = Cap + FMath::Clamp(FMath::FindDeltaAngleDegrees(Cap, Lacet(D)), -360.f * Dt, 360.f * Dt);
				FVector L = P.Acteur->GetActorLocation() + D.GetSafeNormal() * FMath::Min(Vitesse * Dt, D.Size());
				L.Z = Sol(L);
				P.Acteur->SetActorLocationAndRotation(L, FRotator(0.f, Neuf - 90.f, 0.f));
				if (Anim) Anim->Jouer((P.Allure > 0.5f ? P.Course : P.Marche).Get(), 0.25f, Vitesse / (P.Allure > 0.5f ? P.VCourse : P.VMarche));
			}
		}
		else if (bPorte)
		{
			P.Etat = FVCGPerso::EEtat::Porte;
			if (P.bJoueur) Lent(J, false);
			if (!P.bJoueur && Anim) Anim->Jouer(P.Repos.Get(), 0.3f);
			Finir(k);
		}
		else
		{
			// les derniers centimètres et le demi-tour : glissés en une demi-seconde
			if (P.Etat == FVCGPerso::EEtat::Aller)
			{
				P.Etat = FVCGPerso::EEtat::Tourner;
				P.TEtat = 0.f;
				if (P.bJoueur) { Lent(J, false); J->GetCharacterMovement()->StopMovementImmediately(); J->GetCharacterMovement()->DisableMovement(); }
				else if (Anim) Anim->Jouer(P.Repos.Get(), 0.3f);
			}
			const float W = FMath::Clamp(Dt / FMath::Max(0.02f, 0.55f - P.TEtat), 0.f, 1.f);
			// devant un siège, le demi-tour se fait 9 cm plus loin (les hanches et les pieds pivotent au large de l'assise)
			const FVector Large = P.Degage * 9.f * FMath::Sin(PI * FMath::Clamp(P.TEtat / 0.55f, 0.f, 1.f));
			if (P.bJoueur)
			{
				const FTransform Rel = J->GetMesh()->GetRelativeTransform();
				const FTransform Voulu = Rel.Inverse() * P.Scene;
				FVector L = FMath::Lerp(J->GetActorLocation(), Voulu.GetLocation(), W);
				L.Z = J->GetActorLocation().Z;
				L += Large - P.LargeAvant;
				J->SetActorLocationAndRotation(L, FQuat::Slerp(J->GetActorQuat(), Voulu.GetRotation(), W));
			}
			else
			{
				const FTransform T(FQuat::Slerp(P.Acteur->GetActorQuat(), P.Scene.GetRotation(), W), FMath::Lerp(P.Acteur->GetActorLocation() - P.LargeAvant, P.Scene.GetLocation(), double(W)) + Large);
				P.Acteur->SetActorTransform(T);
			}
			P.LargeAvant = P.TEtat >= 0.55f ? FVector::ZeroVector : Large;
			if (P.TEtat >= 0.55f)
			{
				P.Etat = FVCGPerso::EEtat::Geste;
				P.TEtat = 0.f;
				P.T = 0.f;
				if (P.bJoueur)
				{
					P.Mannequin = Inter ? Inter->GesteDebut(UVCGesteAnim::StaticClass()) : nullptr;
					P.Scene = FTransform(J->GetMesh()->GetComponentQuat(), J->GetMesh()->GetComponentLocation());
				}
			}
		}
	}

	// ---- porter en marchant
	if ((P.Etat == FVCGPerso::EEtat::Porte || (P.Etat == FVCGPerso::EEtat::Aller && P.Action == TEXT("porter"))) && bPorteQqch)
		Porter(k, Dt);

	// ---- le geste
	if (P.Etat == FVCGPerso::EEtat::Geste && P.bUsage) TickUsage(k, Dt);
	else if (P.Etat == FVCGPerso::EEtat::Geste || P.Etat == FVCGPerso::EEtat::Assis)
	{
		const FVCGAction* A = Act(P, P.Action);
		UAnimSequence* S = Clip(P, P.Action);
		if (!A || !S) { P.Etat = FVCGPerso::EEtat::Libre; return; }
		P.T += Dt;
		const float Duree = S->GetPlayLength();
		if (A->bBoucle) P.T = FMath::Fmod(P.T, Duree);
		Lire(Src, S, P.T);
		Src->SetWorldTransform(P.Scene);
		UVCGesteAnim* G = P.bJoueur ? (P.Mannequin.IsValid() ? Cast<UVCGesteAnim>(P.Mannequin->GetAnimInstance()) : nullptr) : Anim;
		const float Entree = P.Action == TEXT("assis") || P.Action == TEXT("lever") ? 1.f : Lisse(0.f, 0.25f, P.T);
		if (G) G->Reporter(Src, Entree);
		if (G && P.bJoueur) G->Natif = P.NatifMannequin;
		FVCGObjet& O = Objets[P.Objet];
		const FVCGFiche& F = Fiches[O.Fiche];
		float Descente = 0.f, Tient = 0.f;
		const float Fin = A->bBoucle ? 1e9f : Duree;
		if (P.Action == TEXT("prendre"))
		{
			Tient = Lisse(A->Contact - 0.35f, A->Contact, P.T);
			const float Monte = Lisse(A->Leve, Duree, P.T);
			Descente = FMath::Clamp(-P.Dz, -10.f, 35.f) * Lisse(0.05f, A->Contact, P.T) * (1.f - Monte);
			if (P.T >= A->Leve)
			{
				const FTransform R = ObjetSource(Src, FicheRef(P, P.Action)->Origine);
				const FQuat Qr = F.bRond ? P.Avant.GetRotation() : P.Scene.GetRotation() * R.GetRotation();
				// le milieu des prises suit celui du geste, à la taille du personnage
				const FVCGFiche& Rf = *FicheRef(P, P.Action);
				FVector Mr = FVector::ZeroVector, Mn = FVector::ZeroVector;
				int32 N = 0;
				for (const FString& M : Familles[F.Famille].Mains)
				{
					const FVCGPrise* Gr = Rf.Prises.Find(M); const FVCGPrise* Gn = F.Prises.Find(M);
					if (Gr && Gn) { Mr += R.TransformPosition(Gr->P); Mn += Gn->P * F.Echelle; ++N; }
				}
				if (N) { Mr /= N; Mn /= N; }
				const FVector Milieu = P.Scene.TransformPosition(Mr * P.K) + FVector(0, 0, P.Dz * (1.f - Monte));
				O.Monde = FTransform(Qr, Milieu - Qr.RotateVector(Mn), FVector(F.Echelle));
				Ramener(k, O.Monde, Lisse(A->Leve, A->Leve + 0.25f, P.T));
				Degager(k, O.Monde, Lisse(A->Leve, A->Leve + (Corrige() && Familles[F.Famille].Mains.Num() < 2 ? 0.1f : 0.25f), P.T), Dt);     // à une main, il quitte vite les jambes
			}
		}
		else if (P.Action == TEXT("poser"))
		{
			Tient = 1.f - Lisse(A->Lache, A->Lache + 0.3f, P.T);
			const float Baisse = Lisse(0.1f, A->Pose, P.T);
			Descente = FMath::Clamp(-P.Dz, -10.f, 35.f) * Baisse * (1.f - Lisse(A->Lache, Duree, P.T));
			if (P.T <= A->Pose)
			{
				const FVCGFiche& Rf = *FicheRef(P, P.Action);
				const FTransform R = ObjetSource(Src, Rf.Origine);
				const FQuat Q = F.bRond ? P.Avant.GetRotation() : P.Scene.GetRotation() * R.GetRotation();
				FVector Mr = FVector::ZeroVector, Mn = FVector::ZeroVector;
				int32 N = 0;
				for (const FString& M : Familles[F.Famille].Mains)
				{
					const FVCGPrise* Gr = Rf.Prises.Find(M); const FVCGPrise* Gn = F.Prises.Find(M);
					if (Gr && Gn) { Mr += R.TransformPosition(Gr->P); Mn += Gn->P * F.Echelle; ++N; }
				}
				if (N) { Mr /= N; Mn /= N; }
				const FVector Milieu = P.Scene.TransformPosition(Mr * P.K) + FVector(0, 0, P.Dz * Baisse);
				const FTransform But(Q, Milieu - Q.RotateVector(Mn), FVector(F.Echelle));
				// raccord avec la tenue en marchant : un quart de seconde
				O.Monde.Blend(P.Avant, But, Lisse(0.f, 0.3f, P.T));
				Ramener(k, O.Monde, 1.f - Baisse);
				Degager(k, O.Monde, 1.f, Dt, 1.f - Baisse);      // posé, il revient à sa hauteur
			}
		}
		else if (P.Action == TEXT("asseoir"))
		{
			Descente = -FMath::Clamp(P.Dz, -20.f, 12.f) * Lisse(0.35f, A->Assis, P.T);
		}
		else
		{
			const float Assis_ = P.Action == TEXT("lever") ? 1.f - Lisse(0.2f, A->Debout, P.T) : 1.f;
			Descente = -FMath::Clamp(P.Dz, -20.f, 12.f) * Assis_;
		}
		if (Tient <= 0.3f) P.Extra = FMath::FInterpTo(P.Extra, 0.f, Dt, 3.f);
		if (F.Famille == TEXT("siege") && Epaisseur())
		{
			TArray<VCCorps::FPoint> Pts;
			VCCorps::Points(P.Corps.Get(), 0, Pts);
			const FVector U = O.Monde.InverseTransformVector(FVector::UpVector);
			double Faut = -100.0;
			// l'assise seule, et 3 cm de chair qui s'écrase
			for (const VCCorps::FPoint& X : Pts)
				if ((X.Zone == VCCorps::Tronc || X.Zone == VCCorps::Jambes) && O.Volumes.Num())
				{
					const double T = O.Volumes[0].Sortie(O.Monde.InverseTransformPosition(X.P), U);
					if (T >= 0.0) Faut = FMath::Max(Faut, T - (Corrige() ? 1.0 : 3.0));
				}
			const bool bDebout = (P.Action == TEXT("lever") && P.T > A->Debout) || (P.Action == TEXT("asseoir") && P.T < 0.35f);
			if (bDebout) P.Levee = FMath::FInterpTo(P.Levee, 0.f, Dt, 4.f);
			else if (Faut > 0.0) P.Levee = FMath::Min(15.f, P.Levee + float(Faut) * FMath::Min(1.f, Dt * 6.f));
			Descente -= P.Levee;
		}
		if (G)
		{
						G->G.Descente = Descente + P.Extra * 0.7f;
			G->G.Penche = P.Extra * 0.9f;
		}
		O.Acteur->GetRootComponent()->SetWorldTransform(O.Monde);
		Bras(k, O.Monde, Tient, Entree * (1.f - Lisse(Fin - 0.25f, Fin, P.T) * (P.Action == TEXT("prendre") || P.Action == TEXT("asseoir") ? 0.f : 1.f)), 1.f);
		// ---- fin du geste
		if (!A->bBoucle && P.T >= Duree)
		{
			const FString Faite = P.Action;
			if (Faite == TEXT("asseoir"))
			{
				Jouer(k, TEXT("assis"));
				P.Etat = FVCGPerso::EEtat::Assis;
				Finir(k);
			}
			else if (Faite == TEXT("prendre"))
			{
				P.Etat = FVCGPerso::EEtat::Porte;
				P.Action = TEXT("porter");
				P.Avant = O.Monde;
				P.AvantRel = P.Brut.GetRelativeTransform(P.bJoueur ? J->GetMesh()->GetComponentTransform() : Corps->GetComponentTransform());
				P.TEtat = 0.f;
				if (P.bJoueur)
				{
					if (Inter) Inter->GesteFin();
					P.Mannequin.Reset();
					J->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
				}
				else if (G) { G->Reporter(nullptr, 0.f); G->G.Descente = 0.f; G->G.Penche = 0.f; G->Jouer(P.Repos.Get(), 0.3f); }
				Finir(k);
			}
			else
			{
				P.Etat = FVCGPerso::EEtat::Libre;
				O.Porteur = INDEX_NONE;
				if (Faite == TEXT("poser")) O.Repos = O.Monde;
				if (P.bJoueur)
				{
					if (Inter) Inter->GesteFin();
					P.Mannequin.Reset();
					J->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
				}
				else if (G) { G->Reporter(nullptr, 0.f); G->G.Descente = 0.f; G->G.Penche = 0.f; G->Jouer(P.Repos.Get(), 0.3f); }
				Finir(k);
			}
		}
	}
}

// En marchant, en courant ou arrêté avec l'objet : les bras à leur place par rapport au corps (le reste à la locomotion), l'objet dans les mains.
void UVCGeneriqueSousSysteme::Porter(int32 k, float Dt)
{
	FVCGPerso& P = Persos[k];
	FVCGObjet& O = Objets[P.Objet];
	const FVCGFiche& F = Fiches[O.Fiche];
	const FVCGFamille& Fa = Familles[F.Famille];
	USkeletalMeshComponent* Corps = P.Corps.Get();
	USkeletalMeshComponent* Src = P.Source.Get();
	ACharacter* J = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get()) : nullptr;
	const FTransform Base = P.bJoueur ? J->GetMesh()->GetComponentTransform() : Corps->GetComponentTransform();
	P.Scene = FTransform(Base.GetRotation(), Base.GetLocation());
	// un objet qu'on peut lever (lanterne) : montée, tenue haute ou descente du geste propre
	const FVCGAction* Ah = F.Actions.Contains(TEXT("hausser")) ? Act(P, TEXT("hausser")) : nullptr;
	UAnimSequence* Sl = Ah ? Clip(P, TEXT("hausser")) : nullptr;
	if (Sl)
	{
		P.Duree = Sl->GetPlayLength();
		P.TLever = FMath::Clamp(P.TLever + (P.bHaut ? Dt : -Dt), 0.f, P.Duree);
		P.THaut = P.TLever >= P.Duree ? P.THaut + Dt : 0.f;
	}
	UAnimSequence* S = Clip(P, TEXT("porter"));
	P.Action = TEXT("porter");
	if (!S) return;
	float Temps = 0.f;
	if (P.TLever > 0.f && Sl)
	{
		S = Sl;
		Temps = P.TLever;
		if (UAnimSequence* Sh = P.TLever >= P.Duree ? LoadObject<UAnimSequence>(nullptr, *Ah->BoucleHaut) : nullptr)
		{
			Gardes.AddUnique(Sh);
			S = Sh;
			Temps = FMath::Fmod(P.THaut, Sh->GetPlayLength());
		}
	}
	Lire(Src, S, Temps);
	Src->SetWorldTransform(P.Scene);
	const FVCGFiche& Rf = *FicheRef(P, P.TLever > 0.f ? TEXT("hausser") : TEXT("porter"));
	const FTransform R = ObjetSource(Src, Rf.Origine);
	P.Ref.Objet = R;
	// mains du geste « porter » autour de leurs prises, comme au contact
	FVector Mr = FVector::ZeroVector, Mn = FVector::ZeroVector;
	int32 N = 0;
	for (int32 c = 0; c < 2; ++c)
	{
		const FVCGPrise* Gr = Rf.Prises.Find(COTES[c]); const FVCGPrise* Gn = F.Prises.Find(COTES[c]);
		if (!Fa.Mains.Contains(COTES[c]) || !Gr || !Gn) continue;
		const FBrasOs Os_ = BrasOs(Src, c);
		const FVector Prise = R.TransformPosition(Gr->P);
		const FVector Po = Comp(Src, Os_.Main), Ma = Comp(Src, Os_.Majeur);
		const FQuat Inv = R.GetRotation().Inverse();
		P.Ref.Decalage[c] = Inv.RotateVector(Ma - Prise);
		P.Ref.Doigts[c] = Inv.RotateVector((Ma - Po).GetSafeNormal());
		P.Ref.Pouce[c] = Inv.RotateVector((Comp(Src, Os_.Index) - Comp(Src, Os_.Petit)).GetSafeNormal());
		Mr += Prise; Mn += Gn->P * F.Echelle; ++N;
	}
	if (!N) return;
	Mr /= N; Mn /= N;
	// le bassin donne le mouvement de la marche à l'objet
	const FName Bassin = Os(Corps, TEXT("pelvis"), TEXT("Pelvis"));
	const FVector Ref = Repos(Corps->GetSkeletalMeshAsset(), Bassin).GetLocation();
	const FVector Ici = Comp(Corps, Bassin);
	const FVector Balance(Ici.X - Ref.X, Ici.Y - Ref.Y, (Ici.Z - Ref.Z) * 0.7);
	FQuat Q;
	FVector Milieu;
	if (N >= 2)
	{
		Q = P.Scene.GetRotation() * R.GetRotation();
		Milieu = P.Scene.TransformPosition(Mr * P.K + Balance);
	}
	else
	{
		// une main : le bras pend, un peu écarté de la jambe ; l'objet pend de la main
		const int32 c = Fa.Mains[0] == TEXT("droite") ? 1 : 0;
		const FBrasOs Os_ = BrasOs(Corps, c);
		const USkeletalMesh* M = Corps->GetSkeletalMeshAsset();
		const FVector Ep = Repos(M, Os_.Haut).GetLocation(), Co = Repos(M, Os_.Bas).GetLocation(), Po = Repos(M, Os_.Main).GetLocation();
		const double Long = FVector::Dist(Ep, Co) + FVector::Dist(Co, Po) + FVector::Dist(Po, Repos(M, Os_.Majeur).GetLocation());
		const double Cote = FMath::Sign(Ep.X);
		const FVector Main(Ep.X + Cote * (6.0 + F.Echelle * 6.0), Ep.Y + 4.0, Ep.Z - Long * 0.95);
		const FQuat Qm = P.Scene.GetRotation() * R.GetRotation();
		Q = FRotator(0.f, F.bRond ? P.Scene.Rotator().Yaw + P.LacetObjet : Qm.Rotator().Yaw, 0.f).Quaternion();
		const FVector W = P.Scene.TransformPosition(Main + Balance);
		Milieu = W - (F.bRond ? Qm : Q).RotateVector(P.Ref.Decalage[c]);
	}
	FTransform But(Q, Milieu - Q.RotateVector(Mn), FVector(F.Echelle));
	if (P.TLever > 0.f)
	{
		// levé : l'objet suit la piste du geste, à la taille du personnage
		const FQuat Qt = P.Scene.GetRotation() * R.GetRotation();
		const FVector Mt = P.Scene.TransformPosition(Mr * P.K + Balance);
		FTransform Suivi(Qt, Mt - Qt.RotateVector(Mn), FVector(F.Echelle));
		const FTransform Bas_ = But;
		But.Blend(Bas_, Suivi, Lisse(0.f, 0.35f, P.TLever));
	}
	// en quittant le geste de prise, l'objet rejoint sa tenue en un tiers de seconde
	FTransform T;
	T.Blend(P.AvantRel * Base, But, Lisse(0.f, 0.35f, P.TEtat));
	if (P.TEtat >= 0.35f) T = But;
	O.Monde = T;
	Degager(k, O.Monde, 1.f - Lisse(0.f, 0.5f, P.TLever), Dt);      // le raccord part de la place non écartée : l'écart s'ajoute en entier
	O.Acteur->GetRootComponent()->SetWorldTransform(O.Monde);
	Bras(k, O.Monde, 1.f, 1.f, 1.f);
}

// l'objet porté ne sort pas de la portée des bras : il suit la main d'un corps plus court que celui du geste
void UVCGeneriqueSousSysteme::Ramener(int32 k, FTransform& Obj, float Poids) const
{
	const FVCGPerso& P = Persos[k];
	const FVCGFiche& F = Fiches[Objets[P.Objet].Fiche];
	const USkeletalMeshComponent* Corps = P.Corps.Get();
	if (Poids <= 0.f) return;
	FVector Retour = FVector::ZeroVector;
	for (int32 c = 0; c < 2; ++c)
	{
		const FVCGPrise* G = F.Prises.Find(COTES[c]);
		if (!G || P.Portee[c] <= 0.f || !Familles[F.Famille].Mains.Contains(COTES[c])) continue;
		const FQuat Q = F.bRond ? P.Scene.GetRotation() * P.Ref.Objet.GetRotation() : Obj.GetRotation();
		const FVector Paume = Obj.TransformPosition(G->P) + Q.RotateVector(P.Ref.Decalage[c]);
		const FVector Vers = Corps->GetBoneLocation(BrasOs(Corps, c).Haut) - Paume;
		const float Trop = Vers.Size() - 0.95f * P.Portee[c];
		if (Trop > 0.f)
		{
			const FVector D = Vers.GetSafeNormal() * Trop;
			if (D.SizeSquared() > Retour.SizeSquared()) Retour = D;
		}
	}
	Obj.AddToTranslation(Retour * Poids);
}

// l'objet tenu s'écarte du ventre et des jambes de ce corps-ci : devant lui (et un peu plus haut s'il le faut) pour deux mains, sur le côté de la
// main qui le tient pour une seule. Les bras suivent, les mains restant à leurs prises.
void UVCGeneriqueSousSysteme::Degager(int32 k, FTransform& Obj, float Poids, float Dt, float Vertical)
{
	FVCGPerso& P = Persos[k];
	const FVCGObjet& O = Objets[P.Objet];
	const FVCGFamille& Fa = Familles[Fiches[O.Fiche].Famille];
	const USkeletalMeshComponent* Corps = P.Corps.Get();
	P.Brut = Obj;
	if (!Epaisseur() || !Corps || Fa.Mains.Num() < 1 || !O.Volumes.Num()) return;
	VCChrono::FMesure Mesure(VCChrono::Epaisseur);
	const bool bDeux = Fa.Mains.Num() >= 2 || P.bUsage;
	const double Cote = Fa.Mains[0] == TEXT("droite") ? -1.0 : 1.0;
	const FVector D = P.Scene.TransformVectorNoScale(bDeux ? FVector(0, 1, 0) : FVector(Cote, 0, 0));
	TArray<VCCorps::FPoint> Pts;
	VCCorps::Points(Corps, 0, Pts);
	double Faut = 0.0, Haut = 0.0;
	if (bDeux)
	{
		// Avant d'être poussée devant (bras tendus), la caisse cherche à passer : un peu plus bas (sous la poitrine), un peu plus haut, ou
		// basculée autour de la ligne de ses prises (le haut s'éloigne, les mains ne bougent pas).
		const FVCGFiche& F = Fiches[O.Fiche];
		const FVCGPrise* Gd = F.Prises.Find(COTES[1]);
		const FVCGPrise* Gg = F.Prises.Find(COTES[0]);
		const FVector Pivot = Gd && Gg ? Obj.TransformPosition((Gd->P + Gg->P) * 0.5) : Obj.GetLocation();
		auto Poussee = [&](double H, double Deg)
		{
			const FTransform T = Basculer(Obj, Pivot, D, Deg * Vertical);
			const FVector U = T.InverseTransformVector(-D);      // un cm de monde, à rebours, dans le repère du maillage
			const FVector Monte = FVector::UpVector * (H + P.Releve) * Vertical;
			double F_ = 0.0;
			for (const VCCorps::FPoint& X : Pts)
			{
				if (X.Zone == VCCorps::Bras || X.Zone == VCCorps::Mains) continue;
				const FVector Q = T.InverseTransformPosition(X.P - Monte);
				for (const FVCVolume& V : O.Volumes)
				{
					const double S = V.Sortie(Q, U);
					if (S >= 0.0) F_ = FMath::Max(F_, S + 1.0);
				}
			}
			return F_;
		};
		double Cout = 1e9, Deg = 0.0;
		for (const double H : { -8.0, -4.0, 0.0, 4.0, 8.0, 12.0 })
			for (const double A : { 0.0, 8.0, 16.0 })
			{
				if (!Corrige() && (A != 0.0 || H < 0.0)) continue;
				// la position du moment est gardée tant qu'une autre ne fait pas nettement mieux
				const double C = Poussee(H, A) + (Corrige() ? 0.5 * FMath::Abs(H) + 0.12 * A - (H == P.HautVise && A == P.DegVise ? 1.5 : 0.0) : 0.8 * H);
				if (C < Cout) { Cout = C; Haut = H; Deg = A; }
			}
		P.HautVise = float(Haut);
		P.DegVise = float(Deg);
		P.Haut = FMath::FInterpTo(P.Haut, P.HautVise, Dt, 4.f);
		P.Incline = FMath::FInterpTo(P.Incline, P.DegVise, Dt, 4.f);
		Faut = Poussee(P.Haut, P.Incline);
		Obj = Basculer(Obj, Pivot, D, P.Incline * Vertical * Poids);
	}
	else
	{
		// à une main, l'objet pend à côté des jambes, qui balancent d'avant en arrière : on compare les largeurs, sans attendre que la jambe
		// arrive (boîte de l'objet dans le repère du personnage, allongée de 35 cm devant et derrière)
		FBox Bo(ForceInit);
		for (const FVCVolume& V : O.Volumes)
			for (int32 c = 0; c < 8; ++c)
				Bo += P.Scene.InverseTransformPositionNoScale(Obj.TransformPosition(FVector(c & 1 ? V.Max.X : V.Min.X, c & 2 ? V.Max.Y : V.Min.Y, c & 4 ? V.Max.Z : V.Min.Z)));
		const double Dedans = Cote > 0 ? Bo.Min.X : -Bo.Max.X;          // le bord de l'objet tourné vers le corps, compté vers le dehors
		for (const VCCorps::FPoint& X : Pts)
		{
			if (X.Zone == VCCorps::Bras || X.Zone == VCCorps::Mains) continue;
			const FVector Q = P.Scene.InverseTransformPositionNoScale(X.P);
			if (Q.Z < Bo.Min.Z || Q.Z > Bo.Max.Z || Q.Y < Bo.Min.Y - 35.0 || Q.Y > Bo.Max.Y + 35.0) continue;
			Faut = FMath::Max(Faut, Cote * Q.X - Dedans + 1.0);
		}
	}
	Faut = FMath::Min(Faut, 30.0);
	// l'écart monte d'un coup et redescend lentement : ni retard sur le buste qui se penche, ni battement à chaque pas
	P.Ecart = Faut > P.Ecart ? float(Faut) : FMath::FInterpTo(P.Ecart, float(Faut), Dt, Corrige() && bDeux ? 3.f : 0.8f);
	if (!bDeux) P.Haut = 0.f;
	FTransform Ecarte = Obj;
	Ecarte.AddToTranslation(D * P.Ecart + FVector::UpVector * (P.Haut * Vertical));
	// écarté, l'objet peut sortir de la portée d'un bras : on le relève (la main se rapproche de l'épaule) au lieu de le ramener dans le corps
	double Releve = 0.0;
	for (int32 c = 0; c < 2; ++c)
	{
		const FVCGPrise* G = Fiches[O.Fiche].Prises.Find(COTES[c]);
		if (!G || P.Portee[c] <= 0.f || !Fa.Mains.Contains(COTES[c])) continue;
		const FQuat Q = Fiches[O.Fiche].bRond ? P.Scene.GetRotation() * P.Ref.Objet.GetRotation() : Ecarte.GetRotation();
		const FVector V = Ecarte.TransformPosition(G->P) + Q.RotateVector(P.Ref.Decalage[c]) - Corps->GetBoneLocation(BrasOs(Corps, c).Haut);
		const double R = 0.96 * P.Portee[c];
		if (V.Size() > R && V.Z < 0.0) Releve = FMath::Max(Releve, -V.Z - FMath::Sqrt(FMath::Max(0.0, R * R - V.SizeSquared2D())));
	}
	P.Releve = FMath::FInterpTo(P.Releve, float(FMath::Min(Releve, 25.0)), Dt, Releve > P.Releve ? 30.f : 2.f);
	Ecarte.AddToTranslation(FVector::UpVector * (P.Releve * Vertical));
	Obj.Blend(Obj, Ecarte, Poids);
}

// profondeur (cm) à laquelle le corps et ses vêtements entrent dans le plein des objets, à cette image ; les mains, qui tiennent, sont à part
void UVCGeneriqueSousSysteme::Penetration(int32 k)
{
	const FVCGPerso& P = Persos[k];
	const USkeletalMeshComponent* Corps = P.Corps.Get();
	if (Dossier.IsEmpty() || !Plans.IsValidIndex(IPlan) || TPlan < 0.f || !Corps) return;
	TArray<VCCorps::FPoint> Pts;
	VCCorps::Points(Corps, 1, Pts);
	VCCorps::Tissus(Corps, Pts);
	static const TCHAR* ETATS[] = { TEXT("libre"), TEXT("aller"), TEXT("tourner"), TEXT("geste"), TEXT("porte"), TEXT("assis") };
	for (int32 i = 0; i < Objets.Num(); ++i)
	{
		const FVCGObjet& O = Objets[i];
		if (i != P.Objet && FVector::Dist2D(O.Monde.GetLocation(), Corps->Bounds.Origin) > 150.0) continue;
		double Max[VCCorps::NbZones] = {};
		double Tete = 100.0;       // écart de la tête au plein de l'objet (cm)
		int32 N = 0, NTissu = 0;
		const double Echelle = O.Monde.GetScale3D().X;
		// la tête (un maillage à part chez Camille et Rémy) : une boule de 11 cm autour de son os
		const FName OsTete = Os(Corps, TEXT("head"), TEXT("Head"));
		if (!OsTete.IsNone())
			for (int32 v = 0; v < O.Volumes.Num(); ++v)
				Tete = FMath::Min(Tete, O.Volumes[v].Distance(DansVolume(O, v, O.Monde.InverseTransformPosition(Corps->GetBoneLocation(OsTete) + FVector(0, 0, 6)))) * Echelle - 11.0);
		for (const VCCorps::FPoint& X : Pts)
		{
			const FVector Q = O.Monde.InverseTransformPosition(X.P);
			for (int32 v = 0; v < O.Volumes.Num(); ++v)
			{
				const double Prof = O.Volumes[v].Profondeur(DansVolume(O, v, Q)) * Echelle;
				if (Prof <= 0.0) continue;
				Max[X.Zone] = FMath::Max(Max[X.Zone], Prof);
				if (X.Zone == VCCorps::Tissu) { if (Prof > 1.0) ++NTissu; }
				else if (X.Zone != VCCorps::Mains && Prof > 1.0) ++N;
			}
		}
		Penetrations += FString::Printf(TEXT("%s\t%s\t%s\t%s\t%s\t%.3f\t%s\t%d\t%.1f\t%.1f\t%.1f\t%.1f\t%d\t%d\t%.1f\t%.1f\t%.1f\t%.3f\t%.1f\t%d\t%.1f\t%.1f\t%.1f\n"), *P.Nom, *NomPlan, ETATS[int32(P.Etat)], *P.Action,
			*NomVue, TPlan, *O.Nom, i == P.Objet ? 1 : 0, Max[VCCorps::Tronc], Max[VCCorps::Jambes], Max[VCCorps::Bras], Max[VCCorps::Tete], N, Pts.Num(), P.Ecart, P.Levee, P.Releve, GetWorld()->GetDeltaSeconds(),
			Max[VCCorps::Tissu], NTissu, Tete, P.Haut, P.Incline);
	}
}

// ------------------------------------------------------------------ mesures et images d'essai

void UVCGeneriqueSousSysteme::Mesurer(int32 k)
{
	FVCGPerso& P = Persos[k];
	if (Dossier.IsEmpty() || !Plans.IsValidIndex(IPlan) || TPlan < 0.f) return;
	const USkeletalMeshComponent* Corps = P.Corps.Get();
	static const TCHAR* ETATS[] = { TEXT("libre"), TEXT("aller"), TEXT("tourner"), TEXT("geste"), TEXT("porte"), TEXT("assis") };
	for (int32 c = 0; c < 2; ++c)
		if (P.bVise[c])
			Mains += FString::Printf(TEXT("%s\t%s\t%s\t%s\t%d\t%.2f\t%s\t%.3f\t%.2f\t%.1f\n"), *P.Nom, *NomPlan, ETATS[int32(P.Etat)], *P.Action, c,
				FVector::Dist(Comp(Corps, BrasOs(Corps, c).Majeur), P.Vise[c]), *NomVue, P.T, P.Tendu[c], P.Extra);
	// os des bras, au format de tools/poignets_jeu.py : 0 le corps affiché s'il est Rocketbox, 2 le corps affiché MetaHuman, 1 la source du geste
	static const TCHAR* UE_[9] = { TEXT("clavicle"), TEXT("upperarm"), TEXT("lowerarm"), TEXT("hand"), TEXT("index_01"), TEXT("middle_01"), TEXT("pinky_01"),
		TEXT("lowerarm_twist_01"), TEXT("lowerarm_twist_02") };
	static const TCHAR* BIP_[9] = { TEXT("Clavicle"), TEXT("UpperArm"), TEXT("Forearm"), TEXT("Hand"), TEXT("Finger1"), TEXT("Finger2"), TEXT("Finger4"),
		TEXT("x"), TEXT("x") };
	JournalOs += FString::Printf(TEXT("I\t%s_%s\t%d\t%s\t%.3f\t%.3f\n"), *NomPlan, *NomVue, int32(P.Etat), *P.Action, P.T, Horloge);
	const USkeletalMeshComponent* Deux[2] = { Corps, P.Source.Get() };
	for (int32 i = 0; i < 2; ++i)
	{
		const USkeletalMeshComponent* M = Deux[i];
		if (!M || !M->GetSkeletalMeshAsset() || (i == 1 && P.Etat != FVCGPerso::EEtat::Geste)) continue;
		const int32 s = i == 1 ? 1 : (P.bJoueur ? 2 : 0);
		const bool bRef = !(RefsEcrites & (1 << s));
		for (int32 c = 0; c < 2; ++c) for (int32 j = 0; j < 9; ++j)
		{
			const FName N = Os(M, *FString::Printf(TEXT("%s_%s"), UE_[j], c ? TEXT("r") : TEXT("l")), *FString::Printf(TEXT("%s %s"), c ? TEXT("R") : TEXT("L"), BIP_[j]));
			if (N.IsNone()) continue;
			if (bRef)
			{
				const FTransform R = Repos(M->GetSkeletalMeshAsset(), N);
				const FVector P0 = R.GetLocation();
				const FQuat Q0 = R.GetRotation();
				JournalOs += FString::Printf(TEXT("R\t%d\t%d\t%d\t%.2f %.2f %.2f %.5f %.5f %.5f %.5f\n"), s, c, j, P0.X, P0.Y, P0.Z, Q0.X, Q0.Y, Q0.Z, Q0.W);
			}
			const FTransform T = M->GetSocketTransform(N, RTS_Component);
			const FVector V = T.GetLocation();
			const FQuat Q = T.GetRotation();
			JournalOs += FString::Printf(TEXT("O\t%d\t%d\t%d\t%.2f %.2f %.2f %.5f %.5f %.5f %.5f\n"), s, c, j, V.X, V.Y, V.Z, Q.X, Q.Y, Q.Z, Q.W);
		}
		RefsEcrites |= 1 << s;
	}
}

// ------------------------------------------------------------------ images d'essai

// la vue n° v parmi celles demandées
TSharedPtr<FJsonObject> UVCGeneriqueSousSysteme::Vue_(int32 v) const
{
	const TArray<TSharedPtr<FJsonValue>>& L = Essai->GetArrayField(TEXT("vues"));
	int32 n = 0;
	for (const TSharedPtr<FJsonValue>& X : L)
		if (!Vues.Num() || Vues.Contains(Texte(X->AsObject(), TEXT("nom"))))
			if (n++ == v) return X->AsObject();
	return L[0]->AsObject();
}

void UVCGeneriqueSousSysteme::ChoisirPlan(int32 i, int32 v)
{
	IPlan = i; IVue = v; TPlan = -1.2f; Prochaine = 0.f; NbPris = 0;
	Vider();
	const bool bSeul = Perso == TEXT("seul");
	const TSharedPtr<FJsonObject> Pl = bSeul ? Essai->GetObjectField(TEXT("seul")) : Essai->GetArrayField(TEXT("plans"))[Plans[i]]->AsObject();
	const TSharedPtr<FJsonObject> Vue = bSeul ? Pl->GetObjectField(TEXT("vue")) : Vue_(v);
	NomPlan = bSeul ? FString(TEXT("seul")) : Texte(Pl, TEXT("nom"));
	NomVue = Texte(Vue, TEXT("nom"));
	FVector D = Point(Pl, TEXT("depart"));
	bool bRel = false;
	if (Pl->TryGetBoolField(TEXT("rel"), bRel) && bRel) D += PlaceDuPlan(Pl);
	const FVector Depart = Plan(FVector(D.X, D.Y, 1.0));
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ACharacter* J = Cast<ACharacter>(PC->GetPawn());
	if (Perso == TEXT("Camille") || Perso == TEXT("Remy")) CreerJoueur(Depart);
	else
	{
		// le joueur est écarté du champ
		J->GetCharacterMovement()->DisableMovement();
		J->SetActorLocation(Plan(FVector(D.X, D.Y - 45.0, 30.0)), false, nullptr, ETeleportType::TeleportPhysics);
		J->SetActorHiddenInGame(true);
		CreerPassant(bSeul ? Texte(Pl, TEXT("perso"), TEXT("passante")) : Perso, Depart, bSeul);
	}
	if (!Cam) Cam = GetWorld()->SpawnActor<ACameraActor>();
	Cam->GetCameraComponent()->SetFieldOfView(Nombre(Vue, TEXT("champ"), 45.0));
	Cam->GetCameraComponent()->bConstrainAspectRatio = false;
	PC->SetViewTarget(Cam);
	CentreCam = Depart;
	CentreCam.Z = Sol(Depart);
}

void UVCGeneriqueSousSysteme::TickEssai(float Dt)
{
	double Attente = 30.0;
	FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueAttente="), Attente);
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (Horloge < Attente || !PC || !Cast<ACharacter>(PC->GetPawn())) return;
	const bool bSeul = Perso == TEXT("seul");
	if (IPlan < 0 && !APasser.Num())
	{
		Perso.ParseIntoArray(APasser, TEXT(","));
		if (!APasser.Num()) APasser.Add(TEXT("passant"));
		FString V;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueVues="), V, false)) V.ParseIntoArray(Vues, TEXT(","));
		Perso = APasser[0];
	}
	// Camille ou Rémy : par la console (les réglages enregistrés du joueur l'emportent sur la ligne de commande), et le temps que le corps change
	if (IPlan < 0 && (Perso == TEXT("Camille") || Perso == TEXT("Remy")))
	{
		IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"));
		const int32 Voulu = Perso == TEXT("Remy") ? 1 : 0;
		if (V && V->GetInt() != Voulu) { V->Set(Voulu, ECVF_SetByConsole); Reprise = Horloge + 8.f; }
		if (Horloge < Reprise) return;
	}
	const int32 NbVues = bSeul ? 1 : (Vues.Num() ? Vues.Num() : Essai->GetArrayField(TEXT("vues")).Num());
	if (IPlan < 0)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse"))) V->Set(0.f);
		GEngine->Exec(GetWorld(), TEXT("vc.bayou.heure 10"));
		FString Seuls;
		TArray<FString> Noms;
		if (FParse::Value(FCommandLine::Get(), TEXT("VCGeneriquePlans="), Seuls, false)) Seuls.ParseIntoArray(Noms, TEXT(","));
		const TArray<TSharedPtr<FJsonValue>> L = Essai->GetArrayField(TEXT("plans"));
		Plans.Reset();
		for (int32 i = 0; i < (bSeul ? 1 : L.Num()); ++i)
		{
			// sans liste demandée, les plans dont l'objet n'est pas posé (essai au village) sont passés
			const FString Ob = bSeul ? FString() : Texte(L[i]->AsObject(), TEXT("objet"));
			// les plans à « touches » sont ceux du personnage joué
			if (!bSeul && L[i]->AsObject()->HasField(TEXT("touches")) && Perso != TEXT("Camille") && Perso != TEXT("Remy")) continue;
			if (bSeul || ((!Noms.Num() || Noms.Contains(Texte(L[i]->AsObject(), TEXT("nom")))) && Objets.ContainsByPredicate([&Ob](const FVCGObjet& X) { return X.Nom == Ob; }))) Plans.Add(i);
		}
		if (!Plans.Num()) { FPlatformMisc::RequestExit(false, TEXT("VCGenerique")); return; }
		ChoisirPlan(0, 0);
		return;
	}
	const TSharedPtr<FJsonObject> Pl = bSeul ? Essai->GetObjectField(TEXT("seul")) : Essai->GetArrayField(TEXT("plans"))[Plans[IPlan]]->AsObject();
	const TSharedPtr<FJsonObject> Vue = bSeul ? Pl->GetObjectField(TEXT("vue")) : Vue_(IVue);
	const float Avant = TPlan;
	TPlan += Dt;
	if (Avant < 0.f && TPlan >= 0.f && Persos.Num() && !bSeul)
		for (const TSharedPtr<FJsonValue>& V : Pl->GetArrayField(TEXT("ordres")))
		{
			TArray<FString> O;
			for (const TSharedPtr<FJsonValue>& X : V->AsArray())
			{
				const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
				if (X->TryGetArray(A)) { for (const TSharedPtr<FJsonValue>& Y : *A) O.Add(FString::SanitizeFloat(Y->AsNumber())); }
				else if (X->Type == EJson::Number) O.Add(FString::SanitizeFloat(X->AsNumber()));
				else O.Add(X->AsString());
			}
			bool bRel = false;
			if (O.Num() > 2 && O[0] == TEXT("porter") && Pl->TryGetBoolField(TEXT("rel"), bRel) && bRel)
			{
				const FVector Ob = PlaceDuPlan(Pl);
				O[1] = FString::SanitizeFloat(FCString::Atof(*O[1]) + Ob.X);
				O[2] = FString::SanitizeFloat(FCString::Atof(*O[2]) + Ob.Y);
			}
			Persos[0].Ordres.Add(O);
		}
	EssaiTouches(Pl, Avant);
	for (int32 k = 0; k < Persos.Num(); ++k) Suivre(k, Dt);
	SuivreObjets(Dt);
	// la caméra autour du personnage, azimut compté depuis le devant de l'objet du plan
	const FString NomObjet = Texte(Pl, TEXT("objet"));
	const FVCGObjet* O = Objets.FindByPredicate([&NomObjet](const FVCGObjet& X) { return X.Nom == NomObjet; });
	if (Persos.Num() && Persos[0].Acteur.IsValid())
	{
		const FVCGPerso& P = Persos[0];
		FVector L = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get())->GetMesh()->GetComponentLocation() : P.Acteur->GetActorLocation();
		CentreCam = FMath::VInterpTo(CentreCam, L, Dt, 4.f);
	}
	float Yaw = (O ? Lacet(O->Pose0.TransformVectorNoScale(FVector::XAxisVector)) : -90.f) + Nombre(Vue, TEXT("az"), 45.0);
	FVector Centre = CentreCam;
	FVector Vise = Centre + FVector(0, 0, Nombre(Vue, TEXT("cible"), 0.8) * 100.0);
	// « vise » : « mains » (entre les deux mains) ou « droite » : la caméra les suit, « haut » se compte depuis elles
	const FString Suivi = Texte(Vue, TEXT("vise"));
	if (!Suivi.IsEmpty() && Persos.Num() && Persos[0].Corps.IsValid())
	{
		const USkeletalMeshComponent* Corps = Persos[0].Corps.Get();
		const FVector Droite = Corps->GetBoneLocation(BrasOs(Corps, 1).Majeur);
		Vise = Suivi == TEXT("droite") ? Droite : (Droite + Corps->GetBoneLocation(BrasOs(Corps, 0).Majeur)) * 0.5;
		// « dos » : le milieu du corps, pour juger de profil la tenue du buste
		if (Suivi == TEXT("dos")) Vise = Corps->GetBoneLocation(Os(Corps, TEXT("pelvis"), TEXT("Pelvis"))) + FVector(0, 0, 12.0);
		// « cou » : la tête, pour juger le cou de près
		if (Suivi == TEXT("cou")) Vise = Corps->GetBoneLocation(Os(Corps, TEXT("head"), TEXT("Head")));
		// « corps » : entre le bassin et l'objet, pour voir de profil s'ils se traversent
		if (Suivi == TEXT("corps"))
		{
			const FVector Bassin = Corps->GetBoneLocation(Os(Corps, TEXT("pelvis"), TEXT("Pelvis")));
			Vise = O ? (Bassin + O->Monde.TransformPosition(O->Boite.GetCenter())) * 0.5 : Bassin;
		}
		Centre = Vise;
		// l'azimut d'une vue rapprochée se compte depuis le devant du personnage (positif : vers sa droite)
		Yaw = Corps->GetComponentRotation().Yaw + 90.f + Nombre(Vue, TEXT("az"), 45.0);
	}
	const FVector Ici = Centre + FRotator(0.f, Yaw, 0.f).Vector() * Nombre(Vue, TEXT("dist"), 3.0) * 100.0 + FVector(0, 0, Nombre(Vue, TEXT("haut"), 1.3) * 100.0);
	Cam->SetActorLocationAndRotation(Ici, (Vise - Ici).Rotation());
	if (TPlan >= Prochaine)
	{
		if (FApp::CanEverRender()) FScreenshotRequest::RequestScreenshot(Dossier / FString::Printf(TEXT("%s_%s_%s_%02d.png"), *Perso, *NomPlan, *NomVue, NbPris), false, false);
		++NbPris;
		Prochaine += Nombre(Pl, TEXT("pas"), Nombre(Essai, TEXT("pas"), 0.4));
	}
	if (TPlan > Nombre(Pl, TEXT("duree"), 8.0))
	{
		FFileHelper::SaveStringToFile(Mains, *(Dossier / TEXT("mains.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		FFileHelper::SaveStringToFile(Penetrations, *(Dossier / TEXT("penetration.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		FFileHelper::SaveStringToFile(JournalOs, *(Dossier / TEXT("os.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		if (IVue + 1 < NbVues) ChoisirPlan(IPlan, IVue + 1);
		else if (IPlan + 1 < Plans.Num()) ChoisirPlan(IPlan + 1, 0);
		else if (IPerso + 1 < APasser.Num())
		{
			// personnage suivant dans le même lancement
			Vider();
			Perso = APasser[++IPerso];
			IPlan = -1;
		}
		else
		{
			static const TCHAR* NOMS_COUT[] = { TEXT("report maison"), TEXT("report natif"), TEXT("mains maison"), TEXT("mains natif"), TEXT("épaisseur") };
			for (int32 i = 0; i < VCChrono::NbParties; ++i)
				if (VCChrono::Fois[i])
					UE_LOG(LogVCGenerique, Display, TEXT("coût %s : %.0f µs par appel (%lld appels)"), NOMS_COUT[i], 1e6 * VCChrono::Somme[i] / VCChrono::Fois[i], VCChrono::Fois[i]);
			UE_LOG(LogVCGenerique, Display, TEXT("essai fini"));
			FPlatformMisc::RequestExit(false, TEXT("VCGenerique"));
		}
	}
}

void UVCGeneriqueSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	// -VCCou=<fichier> : le cou de tous les personnages proches, à chaque image (aussi système éteint, pour les gestes du village)
	static FString FichierCou, JournalCou;
	static const bool bCou = FParse::Value(FCommandLine::Get(), TEXT("VCCou="), FichierCou);
	if (bCou)
	{
		static float Temps = 0.f;
		static int32 Images = 0;
		Temps += Dt;
		static const TCHAR* ETATS_[] = { TEXT("libre"), TEXT("aller"), TEXT("tourner"), TEXT("geste"), TEXT("porte"), TEXT("assis") };
		FString Etat = TEXT("-");
		for (const FVCGPerso& P : Persos)
			if (P.Acteur.IsValid() && !P.bSeul) Etat = P.Nom + TEXT(":") + ETATS_[FMath::Clamp(int32(P.Etat), 0, 5)] + TEXT(":") + P.Action;
		VCCorps::Cou(GetWorld(), Temps, JournalCou, Etat);
		if (++Images % 60 == 0)
		{
			FFileHelper::SaveStringToFile(JournalCou, *FichierCou, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM, &IFileManager::Get(), FILEWRITE_Append);
			JournalCou.Reset();
		}
	}
	const bool bLigne = FParse::Param(FCommandLine::Get(), TEXT("VCGenerique")) || !Dossier.IsEmpty()
		|| (!bActif && FParse::Value(FCommandLine::Get(), TEXT("VCGeneriqueEssai="), Dossier));
	const bool bVoulu = bLigne || CVarGenerique.GetValueOnGameThread() != 0;
	if (!bVoulu)
	{
		if (bActif)                                             // désactivé : tout ce qu'il a posé disparaît
		{
			Brancher(false);
			Remplaces.Reset();
			Vider();
			for (FVCGObjet& O : Objets) if (O.Acteur.IsValid()) O.Acteur->Destroy();
			Objets.Reset();
			Fiches.Reset();
			Familles.Reset();
			if (Porteur) Porteur->Destroy();
			Porteur = nullptr;
			bActif = bPret = false;
		}
		return;
	}
	if (!bActif)
	{
		bActif = true;
		Horloge = 0.f;
		FParse::Value(FCommandLine::Get(), TEXT("VCGeneriquePerso="), Perso, false);   // plusieurs, séparés par des virgules
	}
	Horloge += Dt;
	const APawn* J = UGameplayStatics::GetPlayerPawn(GetWorld(), 0);
	if (!J || Horloge < 3.f) return;
	if (!bPret)
	{
		bPret = true;
		// au village, le système reprend les objets du village à leur place ; ailleurs, ceux de essai.json
		bVillage = FParse::Param(FCommandLine::Get(), TEXT("VCGeneriqueVillage")) || (Dossier.IsEmpty() && GetWorld()->GetMapName().Contains(TEXT("L_Bayou")));
		if (!Charger()) { UE_LOG(LogVCGenerique, Warning, TEXT("référentiel illisible")); return; }
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (Dossier.IsEmpty() && Essai->TryGetArrayField(bVillage ? TEXT("passants_village") : TEXT("passants_essai"), L))
			for (const TSharedPtr<FJsonValue>& V : *L)
			{
				const FVector D = Point(V->AsObject(), TEXT("depart"));
				CreerPassant(Texte(V->AsObject(), TEXT("perso"), TEXT("passante")), Plan(FVector(D.X, D.Y, 1.0)), true);
			}
	}
	if (!Essai) return;
	// la touche R est lue comme par les objets du village ; F vient par la prise d'interaction (Brancher)
	if (const APlayerController* PC = GetWorld()->GetFirstPlayerController(); PC && Joueur() != INDEX_NONE
		&& (PC->WasInputKeyJustPressed(EKeys::R) || PC->WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Top))) Touche(true);
	if (!Dossier.IsEmpty()) TickEssai(Dt);
	else
	{
		Jeu(Dt);
		for (int32 k = 0; k < Persos.Num(); ++k) Suivre(k, Dt);
		SuivreObjets(Dt);
	}
}

#include "VCGeneriqueUsage.inl"
