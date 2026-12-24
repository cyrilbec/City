// Scènes de rue et heures de présence : voir VCScenes.h et docs/UNREAL.md.
#include "VCScenes.h"
#include "VCRegard.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Algo/BinarySearch.h"
#include "Animation/Skeleton.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCScenes, Log, All);

static TAutoConsoleVariable<int32> CVarVivant2(TEXT("vc.vivant2"), 1, TEXT("Scènes de rue, galeries, public, allures et heures de présence (VCScenes) ; 0 : la foule d'avant."));
static TAutoConsoleVariable<float> CVarHeure(TEXT("vc.vivant2.heure"), -1.f, TEXT("Heure (0 à 24) qui règle le monde dans les rues ; -1 : 15 h de jour, 21 h 30 de nuit, ou l'heure donnée par ReglerHeureFoule."));
static TAutoConsoleVariable<float> CVarRayonScenes(TEXT("vc.vivant2.rayon"), 60.f, TEXT("Rayon (m) autour de la caméra où les scènes sont animées."));

float FVCScenes::HeureVoulue = -1.f;

namespace
{
	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* K, double D = 0.0) { double V = D; O->TryGetNumberField(K, V); return V; }
	FName Mot(const TSharedPtr<FJsonObject>& O, const TCHAR* K) { FString S; return O->TryGetStringField(K, S) && !S.IsEmpty() ? FName(*S) : NAME_None; }
	FVector Point(const TArray<TSharedPtr<FJsonValue>>& A, int32 i = 0) { return A.Num() >= i + 3 ? FVector(A[i]->AsNumber(), A[i + 1]->AsNumber(), A[i + 2]->AsNumber()) : FVector::ZeroVector; }
	TSharedPtr<FJsonObject> LitFichier(const TCHAR* Nom)
	{
		FString Texte;
		TSharedPtr<FJsonObject> R;
		if (FFileHelper::LoadFileToString(Texte, *FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), Nom))) FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), R);
		return R;
	}
	bool EstTelephone(FName O) { return O == FName(TEXT("telephone")) || O == FName(TEXT("appareil_photo")); }
	float Lisse01(float X) { return FMath::SmoothStep(0.f, 1.f, X); }
}

bool FVCScenes::Actif() { return CVarVivant2.GetValueOnGameThread() != 0; }

FVCScenes::~FVCScenes()
{
	for (FScene& S : Scenes) for (FMembre& O : S.M) Lacher(O);
}

void FVCScenes::Charger()
{
	if (bLu) return;
	bLu = true;
	if (const TSharedPtr<FJsonObject> C = LitFichier(TEXT("clips_vie.json")))
	{
		for (const auto& Kv : C->Values)
		{
			const TSharedPtr<FJsonObject>* O = nullptr;
			if (!Kv.Value->TryGetObject(O)) continue;
			FObjetClip Ob;
			Ob.Objet = Mot(*O, TEXT("objet"));
			if (Ob.Objet.IsNone()) continue;
			Ob.bGauche = Mot(*O, TEXT("main")) == FName(TEXT("L"));
			const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
			if ((*O)->TryGetArrayField(TEXT("decalage"), A)) Ob.Decalage[0] = Ob.Decalage[1] = Point(*A);
			if ((*O)->TryGetArrayField(TEXT("decalage_M"), A)) Ob.Decalage[0] = Point(*A);          // la main n'a pas la même taille : une prise par sexe
			if ((*O)->TryGetArrayField(TEXT("decalage_F"), A)) Ob.Decalage[1] = Point(*A);
			if ((*O)->TryGetArrayField(TEXT("rotation"), A)) { const FVector R = Point(*A); Ob.Rotation = FRotator(R.Y, R.Z, R.X); }      // [roulis, tangage, lacet]
			ObjetsClips.Add(FName(*FString(*Kv.Key)), Ob);
		}
	}
	const TSharedPtr<FJsonObject> R = LitFichier(TEXT("scenes_vie.json"));
	if (!R.IsValid()) { UE_LOG(LogVCScenes, Log, TEXT("pas de Data/scenes_vie.json : aucune scène")); return; }
	PeriodeMusique = FMath::Max(20.0, Nombre(R, TEXT("periode_musique"), 92.0));
	Applaudit = Nombre(R, TEXT("applaudit"), 8.0);
	const TSharedPtr<FJsonObject>* Ob = nullptr;
	if (R->TryGetObjectField(TEXT("profils"), Ob))
	{
		for (const auto& Kv : (*Ob)->Values) { TArray<float>& L = Profils.Add(FName(*FString(*Kv.Key))); for (const auto& V : Kv.Value->AsArray()) L.Add((float)V->AsNumber()); }
	}
	if (R->TryGetObjectField(TEXT("replis"), Ob))
	{
		for (const auto& Kv : (*Ob)->Values) { TArray<FName>& L = Replis.Add(FName(*FString(*Kv.Key))); for (const auto& V : Kv.Value->AsArray()) L.Add(FName(*V->AsString())); }
	}
	if (R->TryGetObjectField(TEXT("programmes"), Ob))
	{
		for (const auto& Kv : (*Ob)->Values)
		{
			const TSharedPtr<FJsonObject> P = Kv.Value->AsObject();
			FProgramme Pr;
			Pr.Tete = Mot(P, TEXT("tete"));
			Pr.Salut = Mot(P, TEXT("salut"));
			Pr.Applaudit = Mot(P, TEXT("applaudit"));
			for (const auto& V : P->GetArrayField(TEXT("clips")))
			{
				const TSharedPtr<FJsonObject> C = V->AsObject();
				FClip Cl;
				Cl.C = Mot(C, TEXT("c"));
				Cl.Haut = Mot(C, TEXT("haut"));
				Cl.P = (float)Nombre(C, TEXT("p"), 1.0);
				Cl.bCale = Nombre(C, TEXT("cale")) > 0.5;
				const auto& D = C->GetArrayField(TEXT("d"));
				Cl.D0 = (float)D[0]->AsNumber();
				Cl.D1 = (float)D[1]->AsNumber();
				Pr.Somme += Cl.P;
				Pr.Clips.Add(Cl);
			}
			Programmes.Add(FName(*FString(*Kv.Key)), MoveTemp(Pr));
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (R->TryGetArrayField(TEXT("musiques"), L))
	{
		for (const auto& V : *L)
		{
			const TSharedPtr<FJsonObject> M = V->AsObject();
			FMusique Mu;
			Mu.Id = (int32)Nombre(M, TEXT("id"));
			Mu.P = Point(M->GetArrayField(TEXT("p")));
			Mu.Decalage = Nombre(M, TEXT("decalage"));
			Musiques.Add(Mu);
		}
	}
	if (R->TryGetArrayField(TEXT("scenes"), L))
	{
		for (const auto& V : *L)
		{
			const TSharedPtr<FJsonObject> J = V->AsObject();
			FScene S;
			S.Id = (int32)Nombre(J, TEXT("id"));
			S.Genre = Mot(J, TEXT("genre"));
			S.Periode = Nombre(J, TEXT("periode"));
			S.Musique = (int32)Nombre(J, TEXT("musique"), -1.0);
			S.Suit = (int32)Nombre(J, TEXT("suit"), -1.0);
			S.bSol = S.Genre != FName(TEXT("galerie"));
			S.T = S.Periode > 0.0 ? FRandomStream(S.Id * 31 + 7).FRand() * S.Periode : 0.0;
			const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
			if (J->TryGetArrayField(TEXT("vise"), A)) { S.Vise = Point(*A); S.bVise = true; }
			for (const auto& Mv : J->GetArrayField(TEXT("membres")))
			{
				const TSharedPtr<FJsonObject> Mj = Mv->AsObject();
				FMembre O;
				O.bFemme = Mot(Mj, TEXT("sexe")) != FName(TEXT("M"));
				Mj->TryGetBoolField(TEXT("assis"), O.bAssis);
				O.Echelle = (float)Nombre(Mj, TEXT("echelle"), 1.0);
				O.Decale = Nombre(Mj, TEXT("decale"));
				O.R.Initialize(S.Id * 97 + S.M.Num() * 13 + 5);
				for (const auto& Ev : Mj->GetArrayField(TEXT("etapes")))
				{
					const TSharedPtr<FJsonObject> Ej = Ev->AsObject();
					FEtape E;
					const FName Ty = Mot(Ej, TEXT("type"));
					E.Type = Ty == FName(TEXT("marche")) ? EEtape::Marche : Ty == FName(TEXT("cache")) ? EEtape::Cache : Ty == FName(TEXT("penche")) ? EEtape::Penche : EEtape::Pose;
					E.T0 = Nombre(Ej, TEXT("t0"));
					E.T1 = Nombre(Ej, TEXT("t1"));
					E.Prog = Mot(Ej, TEXT("prog"));
					E.Clip = Mot(Ej, TEXT("clip"));
					E.Objet = Mot(Ej, TEXT("objet"));
					E.V = (float)Nombre(Ej, TEXT("v"), 100.0);
					E.Cap = (float)Nombre(Ej, TEXT("cap"));
					if (Ej->TryGetArrayField(TEXT("vise"), A)) E.Vise = Point(*A);
					if (Ej->TryGetArrayField(TEXT("p"), A)) E.P.Add(Point(*A));
					if (Ej->TryGetArrayField(TEXT("pts"), A)) for (int32 i = 0; i + 2 < A->Num(); i += 3) E.P.Add(Point(*A, i));
					double Long = 0.0;
					for (int32 i = 0; i < E.P.Num(); ++i) { if (i) Long += FVector::Dist2D(E.P[i], E.P[i - 1]); E.S.Add(Long); }
					if (E.P.Num()) O.Etapes.Add(MoveTemp(E));
				}
				if (O.Etapes.Num()) { O.Pos = O.Etapes[0].P[0]; O.Lacet = O.Etapes[0].Cap; }
				S.M.Add(MoveTemp(O));
			}
			ParId.Add(S.Id, Scenes.Num());
			Scenes.Add(MoveTemp(S));
		}
	}
	UE_LOG(LogVCScenes, Log, TEXT("%d scènes, %d programmes, %d musiques, %d clips avec objet"), Scenes.Num(), Programmes.Num(), Musiques.Num(), ObjetsClips.Num());
}

int32 FVCScenes::Etiquette(const AActor* A, const TCHAR* Cle, int32 Defaut)
{
	const int32 N = FCString::Strlen(Cle);
	for (const FName& T : A->Tags)
	{
		const FString S = T.ToString();
		if (S.StartsWith(Cle)) return FCString::Atoi(*S.Mid(N));
	}
	return Defaut;
}

void FVCScenes::Lit(const AActor* A, float& Seuil, FName& Profil, bool& bNouveau)
{
	Seuil = -1.f;
	Profil = NAME_None;
	bNouveau = false;
	for (const FName& T : A->Tags)
	{
		const FString S = T.ToString();
		if (S.StartsWith(TEXT("vc_seuil="))) Seuil = FCString::Atof(*S.Mid(9));
		else if (S.StartsWith(TEXT("vc_profil_h="))) Profil = FName(*S.Mid(12));
		else if (S == TEXT("vc_nouveau")) bNouveau = true;
	}
}

float FVCScenes::Heure(bool bNuit) const
{
	const float V = CVarHeure.GetValueOnGameThread();
	if (V >= 0.f) return FMath::Fmod(V, 24.f);
	if (HeureVoulue >= 0.f) return FMath::Fmod(HeureVoulue, 24.f);
	return bNuit ? 21.5f : 15.f;
}

bool FVCScenes::Present(float Seuil, FName Profil, bool bNuit) const
{
	if (Seuil < 0.f) return true;
	const TArray<float>* P = Profils.Find(Profil);
	if (!P || P->Num() < 24) return true;
	const float H = Heure(bNuit);
	const int32 i = FMath::Clamp((int32)H, 0, 23);
	return FMath::Lerp((*P)[i], (*P)[(i + 1) % 24], H - (float)i) > Seuil;
}

void FVCScenes::Montre(AActor* A, bool bMontre)
{
	if (!A || A->IsHidden() == !bMontre) return;
	A->SetActorHiddenInGame(!bMontre);
	A->SetActorEnableCollision(bMontre);
	A->SetActorTickEnabled(bMontre);
	TInlineComponentArray<USkeletalMeshComponent*> Ms(A);
	for (USkeletalMeshComponent* M : Ms) M->SetComponentTickEnabled(bMontre);
	TArray<AActor*> Portes;
	A->GetAttachedActors(Portes);
	for (AActor* B : Portes) B->SetActorHiddenInGame(!bMontre);
}

UAnimSequenceBase* FVCScenes::Clip(FName C, bool bFemme, FName* Reel)
{
	if (C.IsNone()) return nullptr;
	const TCHAR* Sx = bFemme ? TEXT("F") : TEXT("M");
	const FName Cle(*FString::Printf(TEXT("%s_%s"), Sx, *C.ToString()));
	if (const TStrongObjectPtr<UAnimSequenceBase>* A = Clips.Find(Cle))
	{
		if (Reel) *Reel = Reels.FindRef(Cle);
		return A->Get();
	}
	auto Lit1 = [Sx](FName N)
	{
		const FString S = N.ToString();
		const FString Paquet = FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s"), Sx, Sx, *S);
		return FPackageName::DoesPackageExist(Paquet) ? LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("%s.A_%s_%s"), *Paquet, Sx, *S)) : nullptr;
	};
	FName N = C;
	UAnimSequenceBase* A = Lit1(C);
	if (!A) if (const TArray<FName>* L = Replis.Find(C)) for (const FName& X : *L) if ((A = Lit1(X)) != nullptr) { N = X; break; }
	if (!A) { N = FName(TEXT("idle_neutral_01")); A = Lit1(N); }
	if (N != C) UE_LOG(LogVCScenes, Log, TEXT("clip absent : %s, remplacé par %s"), *Cle.ToString(), *N.ToString());
	Clips.Add(Cle, TStrongObjectPtr<UAnimSequenceBase>(A));
	Reels.Add(Cle, N);
	if (Reel) *Reel = N;
	return A;
}

// ------------------------------------------------------------------ recensement

void FVCScenes::Lacher(FMembre& O)
{
	if (USkeletalMeshComponent* M = O.Mesh.Get()) if (O.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(O.H);
	O.H.Reset();
	for (auto& Kv : O.Objets) if (UStaticMeshComponent* C = Kv.Value.Get()) C->DestroyComponent();
	O.Objets.Reset();
	O.bPret = false;
	O.Clip = O.Haut = O.Objet = NAME_None;
	O.SeqHaut = nullptr;
	O.Etape = -1;
	O.Fin = 0.0;
}

void FVCScenes::Recense(UWorld* W, const TArray<AActor*>& Acteurs)
{
	Monde = W;
	Charger();
	for (FMusique& Mu : Musiques) if (!Mu.Meneur.IsValid()) Mu.Meneur = nullptr;
	for (AActor* A : Acteurs)
	{
		const int32 Mu = Etiquette(A, TEXT("vc_musique="));
		if (Mu >= 0) { if (FMusique* X = Musiques.FindByPredicate([Mu](const FMusique& Q) { return Q.Id == Mu; })) X->Meneur = A->FindComponentByClass<USkeletalMeshComponent>(); continue; }
		const int32* I = ParId.Find(Etiquette(A, TEXT("vc_scene_id=")));
		if (!I) continue;
		FScene& S = Scenes[*I];
		const int32 k = Etiquette(A, TEXT("vc_scene_m="));
		if (!S.M.IsValidIndex(k)) continue;
		FMembre& O = S.M[k];
		if (O.Acteur.Get() == A && O.bPret) continue;
		Lacher(O);
		O.Acteur = A;
		for (UActorComponent* C : A->GetComponents()) if (C && C->GetFName() == TEXT("Mesh")) O.Mesh = Cast<USkeletalMeshComponent>(C);
		USkeletalMeshComponent* M = O.Mesh.Get();
		if (!M) continue;
		O.Propre = M->GetSingleNodeInstance() ? Cast<UAnimSequenceBase>(M->GetSingleNodeInstance()->GetAnimationAsset()) : nullptr;
		O.Lacet = (float)A->GetActorRotation().Yaw;
		O.bPret = true;
		Lit(A, S.Seuil, S.Profil, S.bNouveau);
		S.bPresent = !A->IsHidden();
	}
	for (FScene& S : Scenes)
	{
		S.Pres = 0;
		for (const FMembre& O : S.M) S.Pres += O.bPret && O.Acteur.IsValid();
		S.bComplet = S.Pres == S.M.Num();
	}
}

UStaticMeshComponent* FVCScenes::Attache(AActor* A, USkeletalMeshComponent* M, const FObjetClip& Ob, bool bFemme, float Echelle)
{
	if (!IsValid(A) || !A->GetWorld() || A->IsActorBeingDestroyed() || !IsValid(M) || !M->IsRegistered()) return nullptr;      // case de la ville déchargée entre deux images (téléportation)
	TStrongObjectPtr<UStaticMesh>* Pm = Maillages.Find(Ob.Objet);
	if (!Pm)
	{
		const FString P = FString::Printf(TEXT("/Game/Passants/Vie/SM_%s"), *Ob.Objet.ToString());
		UStaticMesh* S = FPackageName::DoesPackageExist(P) ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.SM_%s"), *P, *Ob.Objet.ToString())) : nullptr;
		if (!S) UE_LOG(LogVCScenes, Log, TEXT("objet absent : %s"), *P);
		Pm = &Maillages.Add(Ob.Objet, TStrongObjectPtr<UStaticMesh>(S));
	}
	UStaticMesh* S = Pm->Get();
	const int32 Os = VCOs::Os(M, Ob.bGauche ? TEXT("Bip01 L Hand") : TEXT("Bip01 R Hand"));
	if (!S || Os == INDEX_NONE) return nullptr;
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(S);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetCanEverAffectNavigation(false);
	C->SetUsingAbsoluteScale(true);
	C->SetupAttachment(M, M->GetBoneName(Os));
	// l'os porte l'échelle de la racine (100 sur ces squelettes) : le décalage (cm vrais) y est divisé par 100, l'échelle de l'objet est absolue ; un maillage importé cent fois trop petit
	// (comme les accessoires attachés par foule.py) est remis à sa taille
	const float K = S->GetBounds().SphereRadius < 0.6f ? 100.f : 1.f;
	C->SetRelativeLocationAndRotation(Ob.Decalage[bFemme] / 100.f, Ob.Rotation);
	C->SetRelativeScale3D(FVector(K * Echelle));
	C->SetCullDistance(4500.f);
	C->RegisterComponent();
	return C;
}

void FVCScenes::Tient(AActor* A, USkeletalMeshComponent* M)
{
	Charger();
	if (!Actif() || !A || !M || Tiennent.Contains(A) || !A->Tags.Contains(FName(TEXT("vc_tient=gobelet")))) return;
	FName Reel;
	const bool bFemme = !A->Tags.Contains(FName(TEXT("vc_sexe=M")));
	Clip(FName(TEXT("marche_gobelet")), bFemme, &Reel);
	const FObjetClip* Ob = Reel == FName(TEXT("marche_gobelet")) ? ObjetsClips.Find(Reel) : nullptr;      // sans le clip, la main pend : pas de gobelet
	Tiennent.Add(A);
	if (Ob) Attache(A, M, *Ob, bFemme, (float)M->GetRelativeScale3D().X);
}

void FVCScenes::MontreObjet(FMembre& O, FName ClipReel, FName Force)
{
	const FObjetClip* Ob = ObjetsClips.Find(ClipReel);
	FObjetClip Autre;
	if (!Force.IsNone() && !Ob)
	{
		for (const auto& Kv : ObjetsClips) if (Kv.Value.Objet == Force) { Autre = Kv.Value; Ob = &Autre; break; }
	}
	const FName Voulu = Ob ? Ob->Objet : NAME_None;
	if (Ob) if (const TWeakObjectPtr<UStaticMeshComponent>* C = O.Objets.Find(Voulu); C && C->IsValid()) (*C)->SetRelativeLocationAndRotation(Ob->Decalage[O.bFemme] / 100.f, Ob->Rotation);      // la prise change d'un clip à l'autre
	if (Voulu == O.Objet) return;
	O.Objet = Voulu;
	AActor* A = O.Acteur.Get();
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (Ob && A && M && !O.Objets.Contains(Voulu)) O.Objets.Add(Voulu, Attache(A, M, *Ob, O.bFemme, O.Echelle));
	for (auto& Kv : O.Objets) if (UStaticMeshComponent* C = Kv.Value.Get()) C->SetVisibility(Kv.Key == Voulu);
}

void FVCScenes::MetHaut(FMembre& O, FName C)
{
	// bras droit d'un clip debout posé sur un corps assis ou adossé (même principe que le signe de la main de VCRegard)
	O.Haut = NAME_None;
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (C.IsNone() || !M || !M->GetSkeletalMeshAsset()) return;
	FName Reel;
	UAnimSequenceBase* A = Clip(C, O.bFemme, &Reel);
	if (Reel != C || !Cast<UAnimSequence>(A)) return;          // sans le vrai clip, rien : un bras d'attente sur un assis ne dit rien
	USkeleton* Sq = M->GetSkeletalMeshAsset()->GetSkeleton();
	if (O.Bras.Num() == 0 && Sq)
	{
		const FReferenceSkeleton& Ref = M->GetSkeletalMeshAsset()->GetRefSkeleton();
		const int32 Cl = VCOs::Os(M, TEXT("Bip01 R Clavicle"));
		if (Cl == INDEX_NONE) return;
		TSet<int32> Dans = { Cl };
		O.Bras.Add(Cl);
		for (int32 i = Cl + 1; i < Ref.GetNum(); ++i) if (Dans.Contains(Ref.GetParentIndex(i))) { Dans.Add(i); O.Bras.Add(i); }
		for (int32 i : O.Bras) O.BrasSq.Add(Sq->GetSkeletonBoneIndexFromMeshBoneIndex(M->GetSkeletalMeshAsset(), i));
	}
	O.SeqHaut = A;
	O.THaut = 0.0;
	O.Haut = C;
}

void FVCScenes::Joue(FMembre& O, FName C, const FVCScenesVue& Vue, const FMusique* Cale)
{
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (!M) return;
	FName Reel = NAME_None;
	UAnimSequenceBase* A = C.IsNone() ? O.Propre.Get() : Clip(C, O.bFemme, &Reel);
	if (!A) return;
	O.Clip = C;
	if (O.Haut.IsNone()) MontreObjet(O, Reel);
	UAnimSingleNodeInstance* I = M->GetSingleNodeInstance();
	const USkeletalMeshComponent* Me = Cale ? Cale->Meneur.Get() : nullptr;
	if (!I || I->GetAnimationAsset() != A)
	{
		Vue.Fondu(M, 0.45f);
		M->PlayAnimation(A, true);
		++NbClips;
		if (!Me && O.Fin <= 0.0) M->SetPosition(O.R.FRand() * A->GetPlayLength(), false);           // premier passage : pas tous au début du clip
	}
	M->SetPlayRate(1.f);
	if (Me && Me->GetSingleNodeInstance())
	{
		// au pas de la musique : même tempo, durées égales ; on se cale sur la position du clip du meneur
		const float L = A->GetPlayLength();
		if (L > 0.1f) M->SetPosition(FMath::Fmod(Me->GetPosition(), L), false);
	}
}

// ------------------------------------------------------------------ programmes et regards

void FVCScenes::Programme(FScene& S, FMembre& O, const FProgramme& P, double T, const FVCScenesVue& Vue)
{
	const FMusique* Mu = Musiques.FindByPredicate([&S](const FMusique& Q) { return Q.Id == S.Musique; });
	// applaudissements à la fin du morceau : chacun son retard, un sur sept n'applaudit pas ce coup-ci
	if (Mu && !P.Applaudit.IsNone())
	{
		const double Ph = FMath::Fmod(T + Mu->Decalage, PeriodeMusique) - (PeriodeMusique - Applaudit);
		const double Tour = FMath::FloorToDouble((T + Mu->Decalage) / PeriodeMusique);
		FRandomStream Rt((int32)Tour * 131 + O.R.GetInitialSeed());
		const double De = Rt.FRand() * 1.2, A = Applaudit - Rt.FRand() * 2.5;
		const bool bVoulu = Ph > De && Ph < A && Rt.FRand() > 0.14f;
		if (bVoulu && !O.bApplaudit) { O.bApplaudit = true; O.Fin = 1e9; MetHaut(O, NAME_None); Joue(O, P.Applaudit, Vue); }
		if (!bVoulu && O.bApplaudit) { O.bApplaudit = false; O.Fin = 0.001; }
		if (O.bApplaudit) return;
	}
	// un signe à Camille qui passe en bas ou devant
	if (!P.Salut.IsNone() && Vue.bPion && T >= O.SalutPret)
	{
		const FVector D = Vue.Pion - O.Pos;
		const double D2 = D.Size2D();
		if (D2 < 1300.0 && D2 > 150.0 && FVector::DotProduct(D.GetSafeNormal2D(), FRotator(0, O.Lacet, 0).Vector()) > 0.45)
		{
			O.SalutPret = T + 25.0 + O.R.FRand() * 20.0;
			if (O.R.FRand() < 0.3f)
			{
				O.SalutPret += 60.0;
				MetHaut(O, NAME_None);
				Joue(O, P.Salut, Vue);
				const UAnimSequenceBase* A = Clip(P.Salut, O.bFemme);
				O.Fin = T + (A ? FMath::Min(8.0, (double)A->GetPlayLength()) : 4.0);
				O.Regard = Vue.Pion + FVector(0, 0, 60);
				O.bRegard = true;
				O.FinTete = O.Fin;
				++NbSaluts;
				return;
			}
		}
	}
	if (T < O.Fin || P.Clips.Num() == 0) return;
	int32 Choix = 0;
	for (int32 Essai = 0; Essai < 3; ++Essai)
	{
		float X = O.R.FRand() * P.Somme;
		for (Choix = 0; Choix < P.Clips.Num() - 1; ++Choix) { X -= P.Clips[Choix].P; if (X <= 0.f) break; }
		if (P.Clips[Choix].C != O.Clip || O.Clip.IsNone()) break;      // pas deux fois de suite le même, si possible
	}
	const FClip& C = P.Clips[Choix];
	MetHaut(O, C.Haut);
	Joue(O, C.C, Vue, C.bCale ? Mu : nullptr);
	if (!O.Haut.IsNone()) MontreObjet(O, O.Haut);
	else if (C.C.IsNone()) MontreObjet(O, NAME_None);
	O.Fin = T + O.R.FRandRange(C.D0, C.D1);
}

void FVCScenes::Tetes(FScene& S, int32 k, const FProgramme& P, double T, const FVCScenesVue& Vue)
{
	FMembre& O = S.M[k];
	if (P.Tete.IsNone() || EstTelephone(O.Objet)) return;            // les yeux sur l'écran : le clip s'en charge
	if (T >= O.FinTete)
	{
		static const FName Rue(TEXT("rue")), Voisins(TEXT("voisins")), VoisinsRue(TEXT("voisins_rue")), Sc(TEXT("scene"));
		O.bRegard = true;
		O.FinTete = T + O.R.FRandRange(2.5f, 7.f);
		const FVector Av = FRotator(0, O.Lacet, 0).Vector(), Dr(-Av.Y, Av.X, 0);
		const bool bVoisin = (P.Tete == Voisins || (P.Tete == VoisinsRue && O.R.FRand() < 0.45f)) && S.M.Num() > 1;
		if (bVoisin)
		{
			int32 j = O.R.RandHelper(S.M.Num() - 1);
			if (j >= k) ++j;
			
			const USkeletalMeshComponent* Mj = S.M[j].Mesh.Get();
			const int32 Os = Mj ? VCOs::Os(Mj, TEXT("Bip01 Head")) : INDEX_NONE;
			O.Regard = Os != INDEX_NONE ? Mj->GetSocketLocation(Mj->GetBoneName(Os)) + FVector(0, 0, 8) : S.M[j].Pos + FVector(0, 0, 158);

		}
		else if (P.Tete == Sc && S.Suit >= 0 && S.Suit != k && S.M.IsValidIndex(S.Suit) && O.R.FRand() < 0.75f) O.Regard = S.M[S.Suit].Pos + FVector(0, 0, 160);
		else if (P.Tete == Sc && S.bVise && O.R.FRand() < 0.8f) O.Regard = S.Vise;
		else if (P.Tete == Rue || P.Tete == VoisinsRue)
		{
			// la rue en contrebas ; Camille si elle est là
			const double D = Vue.bPion ? FVector::Dist2D(Vue.Pion, O.Pos) : 1e9;
			if (D < 1800.0 && O.R.FRand() < 0.35f) O.Regard = Vue.Pion + FVector(0, 0, 60);
			else O.Regard = O.Pos + Av * O.R.FRandRange(500.f, 900.f) + Dr * O.R.FRandRange(-1100.f, 1100.f) + FVector(0, 0, S.bSol ? 150 : -250);
		}
		else if (O.R.FRand() < 0.45f) O.Regard = O.Pos + Av * 500.f + Dr * O.R.FRandRange(-550.f, 550.f) + FVector(0, 0, O.R.FRandRange(120.f, 210.f));
		else O.bRegard = false;
	}
	if (O.bRegard) Vue.Tete(O.Mesh.Get(), O.Regard, 58.f);
}

// ------------------------------------------------------------------ déroulement

const FVCScenes::FEtape& FVCScenes::EtapeA(const FMembre& O, double T, int32& i) const
{
	for (i = 0; i < O.Etapes.Num() - 1; ++i) if (T < O.Etapes[i].T1) break;
	return O.Etapes[i];
}

FVector FVCScenes::Au(const FEtape& E, double T, FVector2D* Dir)
{
	if (E.P.Num() < 2) { if (Dir) *Dir = FVector2D::ZeroVector; return E.P[0]; }
	const double L = E.S.Last(), D = FMath::Clamp((T - E.T0) / FMath::Max(E.T1 - E.T0, 1e-3), 0.0, 1.0) * L;
	const int32 i = FMath::Clamp(Algo::UpperBound(E.S, D) - 1, 0, E.P.Num() - 2);
	const double U = (D - E.S[i]) / FMath::Max(E.S[i + 1] - E.S[i], 1e-3);
	if (Dir)
	{
		// direction lissée : du point d'ici à celui de 40 cm plus loin
		const int32 j = FMath::Min(Algo::UpperBound(E.S, FMath::Min(D + 40.0, L)), E.P.Num() - 1);
		const FVector V = E.P[j] - FMath::Lerp(E.P[i], E.P[i + 1], U * 0.98);
		*Dir = FVector2D(V.X, V.Y).GetSafeNormal();
	}
	return FMath::Lerp(E.P[i], E.P[i + 1], U);
}

bool FVCScenes::Vu(const FVCScenesVue& Vue, const FVector& P) const
{
	double D;
	return Vue.DansLeChamp(FVector2D(P.X, P.Y), D) && D < 9000.0;
}

void FVCScenes::TickScene(FScene& S, double Dt, double T, const FVCScenesVue& Vue, const TArray<FVCMetierEntite>& Gens, bool bPres)
{
	const bool bMobile = S.Periode > 0.0;
	if (bMobile)
	{
		// quelqu'un devant un marcheur de la scène : toute la scène attend (au plus 6 s pour un passant, qui sait s'écarter ; Camille, tant qu'elle est là)
		bool bBloque = false, bCamille = false, bSortie = false;
		for (FMembre& O : S.M)
		{
			if (Vue.Parle && O.Acteur.Get() == Vue.Parle) { bBloque = bCamille = true; break; }      // en conversation : les autres l'attendent
			int32 i;
			const double t = FMath::Fmod(S.T + O.Decale, S.Periode);
			const FEtape& E = EtapeA(O, t, i);
			// il doit ressortir : la porte est dans l'image, il attend dedans
			if (E.Type == EEtape::Cache && O.bDedans && t + Dt >= E.T1 - 0.05 && Vu(Vue, E.P[0])) bSortie = true;
			if (E.Type != EEtape::Marche || !bPres) continue;
			FVector2D Di;
			const FVector P = Au(E, t, &Di);
			auto Devant = [&](const FVector2D& Q, double Lo, double La)
			{
				const FVector2D R = Q - FVector2D(P.X, P.Y);
				const double Le = FVector2D::DotProduct(R, Di);
				return Le > 5.0 && Le < Lo && FMath::Abs(FVector2D::CrossProduct(Di, R)) < La;
			};
			if (Vue.bPion && FMath::Abs(Vue.Pion.Z - P.Z) < 250.0 && Devant(FVector2D(Vue.Pion.X, Vue.Pion.Y), 135.0, 62.0)) { bBloque = bCamille = true; break; }
			if (S.Ignore <= 0.0) for (const FVCMetierEntite& G : Gens) if (Devant(G.Pos, 105.0, 50.0)) { bBloque = true; break; }
		}
		S.Ignore -= Dt;
		if (bBloque && !bCamille) { S.Bloque += Dt; if (S.Bloque > 6.0) { S.Bloque = 0.0; S.Ignore = 3.0; } }
		else S.Bloque = 0.0;
		if (bBloque || bSortie) ++NbAttentes;
		S.Allure = FMath::FInterpConstantTo(S.Allure, (bBloque || bSortie) ? 0.f : 1.f, (float)Dt, bBloque ? 3.5f : 1.6f);
		if (!bSortie) S.T = FMath::Fmod(S.T + Dt * S.Allure, S.Periode);
	}
	for (int32 k = 0; k < S.M.Num(); ++k)
	{
		FMembre& O = S.M[k];
		AActor* A = O.Acteur.Get();
		USkeletalMeshComponent* M = O.Mesh.Get();
		if (!A || !M || !O.bPret) continue;
		if (A == Vue.Parle)
		{
			if (!O.bParle)
			{
				O.bParle = true;
				MetHaut(O, NAME_None);
				MontreObjet(O, NAME_None);
				O.PoidsHaut = O.Penche = 0.f;
				if (!O.bAssis) Joue(O, FName(TEXT("idle_neutral_01")), Vue);
				O.bMarche = false;
			}
			continue;
		}
		if (O.bParle) { O.bParle = false; O.Clip = NAME_None; O.Fin = 0.001; O.Etape = -1; O.bApplaudit = false; }
		int32 i = 0;
		const double t = bMobile ? FMath::Fmod(S.T + O.Decale, S.Periode) : 0.0;
		const FEtape& E = EtapeA(O, t, i);
		const bool bDebut = i != O.Etape;
		if (bDebut) { O.Etape = i; O.Fin = O.Fin > 0.0 ? 0.001 : 0.0; O.FinTete = 0.0; O.bRegard = false; }
		if (bMobile)
		{
			FVector2D Di;
			FVector P = Au(E, t, &Di);
			const float Vise = E.Type == EEtape::Marche && !Di.IsNearlyZero() ? (float)FMath::RadiansToDegrees(FMath::Atan2(Di.Y, Di.X)) : E.Cap;
			const float Ec = FMath::FindDeltaAngleDegrees(O.Lacet, Vise);
			const float Pas = (float)(230.0 * Dt) * FMath::Clamp(FMath::Abs(Ec) / 25.f, 0.12f, 1.f);
			O.Lacet += bPres ? FMath::Clamp(Ec, -Pas, Pas) : Ec;
			// hauteur : celle du trajet, recalée de quelques centimètres sur le sol quand on est près
			if (UWorld* W = Monde.Get(); W && bPres && E.Type == EEtape::Marche)
			{
				FHitResult H;
				FCollisionQueryParams Q(TEXT("VCScenesSol"), false, A);
				if (W->LineTraceSingleByObjectType(H, P + FVector(0, 0, 60), P - FVector(0, 0, 90), FCollisionObjectQueryParams(ECC_WorldStatic), Q) && H.ImpactNormal.Z > 0.7 && FMath::Abs(H.ImpactPoint.Z - P.Z) < 18.0) P.Z = H.ImpactPoint.Z;
				P.Z = FMath::Lerp(O.Pos.Z, P.Z, FMath::Min(1.0, 14.0 * Dt));
			}
			O.Vit = (Dt > 0.0 && O.bMarche) ? FVector2D(P.X - O.Pos.X, P.Y - O.Pos.Y) / Dt : FVector2D::ZeroVector;
			if (O.Vit.SizeSquared() > 400.0 * 400.0) O.Vit = FVector2D::ZeroVector;
			O.Pos = P;
			A->SetActorLocationAndRotation(P, FRotator(0, O.Lacet, 0), false, nullptr, ETeleportType::TeleportPhysics);
			// dans le commerce : il disparaît dès qu'on ne regarde pas la porte ; il en ressort hors de l'image (l'horloge attend, plus haut)
			const bool bDedans = E.Type == EEtape::Cache && (O.bDedans || !Vu(Vue, P));
			if (bDedans != O.bDedans) { O.bDedans = bDedans; Montre(A, !bDedans && S.bPresent); }
			if (O.bDedans) continue;
		}
		O.bMarche = E.Type == EEtape::Marche;
		// la pose d'avant n'est relevée (pour le fondu) que de près et quand un changement approche : fin de clip ou d'étape, salut possible, fin de morceau
		const bool bVoisin = bPres && FVector::DistSquared(O.Pos, Vue.Oeil) < 2500.0 * 2500.0;
		if (bVoisin)
		{
			const FProgramme* P = E.Type == EEtape::Pose ? Programmes.Find(E.Prog) : nullptr;
			bool bG = O.Fin - T < 0.6 || O.bApplaudit || (bMobile && (E.T1 - t < 0.6 || t - E.T0 < 0.2)) || (P && !P->Salut.IsNone() && Vue.bPion && FVector::DistSquared2D(Vue.Pion, O.Pos) < 1400.0 * 1400.0);
			if (!bG && P && !P->Applaudit.IsNone())
				if (const FMusique* Mu = Musiques.FindByPredicate([&S](const FMusique& Q) { return Q.Id == S.Musique; })) bG = FMath::Fmod(T + Mu->Decalage, PeriodeMusique) > PeriodeMusique - Applaudit - 0.6;
			if (bG) Vue.Garde(M);
		}
		if (O.bMarche)
		{
			const bool bArrete = S.Allure < 0.25f;
			const FName C = bArrete ? FName(TEXT("idle_neutral_01")) : E.Clip;
			if (bDebut || O.Clip != C) { MetHaut(O, NAME_None); Joue(O, C, Vue); if (!E.Objet.IsNone()) MontreObjet(O, NAME_None, E.Objet); O.Fin = FMath::Max(O.Fin, 0.001); }
			if (!bArrete)
			{
				// pas de glissement : cadence = vitesse demandée / vitesse naturelle (marche : 1,21 et 1,01 m/s, passants.json)
				const float Nat = (O.bFemme ? 121.f : 101.f) * O.Echelle;
				M->SetPlayRate(FMath::Clamp(E.V / Nat * S.Allure, 0.3f, 1.4f));
			}
		}
		else if (E.Type == EEtape::Penche)
		{
			if (bDebut) { MetHaut(O, NAME_None); Joue(O, FName(TEXT("idle_neutral_01")), Vue); }
			const float U = (float)((t - E.T0) / FMath::Max(E.T1 - E.T0, 0.1));
			O.Penche = Lisse01(U / 0.38f) * (1.f - Lisse01((U - 0.6f) / 0.38f));
		}
		else if (bPres && E.Type == EEtape::Pose)
		{
			if (const FProgramme* P = Programmes.Find(E.Prog)) { Programme(S, O, *P, T, Vue); if (bVoisin) Tetes(S, k, *P, T, Vue); }
		}
		else if (bDebut) Joue(O, FName(TEXT("idle_neutral_01")), Vue);
		if (E.Type != EEtape::Penche) O.Penche = 0.f;
		// bras posés par-dessus : poids, et abonnement à la pose finale seulement quand il sert
		VCOs::Ressort(O.PoidsHaut, O.PoidsHautV, O.Haut.IsNone() ? 0.f : 1.f, 4.5f, (float)Dt);
		O.THaut += Dt;
		const bool bSert = bPres && (O.PoidsHaut > 0.01f || O.Penche > 0.01f);
		if (bSert && !O.H.IsValid())
		{
			const int32 Si = (int32)(&S - Scenes.GetData());
			O.H = M->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateLambda([this, Si, k]() { SurFinalise(Si, k); }));
		}
		else if (!bSert && O.H.IsValid()) { M->UnregisterOnBoneTransformsFinalizedDelegate(O.H); O.H.Reset(); }
	}
}

void FVCScenes::SurFinalise(int32 S, int32 k)
{
	if (!Scenes.IsValidIndex(S) || !Scenes[S].M.IsValidIndex(k)) return;
	FMembre& O = Scenes[S].M[k];
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (!M) return;
	if (O.PoidsHaut > 0.01f)
	{
		if (const UAnimSequence* Sq = Cast<UAnimSequence>(O.SeqHaut.Get()))
			VCOs::CopieClip(M, Sq, O.Bras, O.BrasSq, FMath::Fmod(O.THaut, FMath::Max(0.1, (double)Sq->GetPlayLength())), FMath::Clamp(O.PoidsHaut, 0.f, 1.f));
	}
	if (O.Penche > 0.01f)
	{
		const FTransform CT = M->GetComponentTransform();
		const FVector Fw = CT.InverseTransformVectorNoScale(FRotator(0, O.Lacet, 0).Vector()).GetSafeNormal(), Up = CT.InverseTransformVectorNoScale(FVector(0, 0, 1)).GetSafeNormal();
		const FVector Axe = FVector::CrossProduct(Up, Fw).GetSafeNormal();
		const float R = FMath::DegreesToRadians(58.f * O.Penche);
		TArray<TPair<int32, FQuat>, TInlineAllocator<8>> E;
		E.Add({ VCOs::Os(M, TEXT("Bip01 Spine")), FQuat(Axe, R * 0.45f) });
		E.Add({ VCOs::Os(M, TEXT("Bip01 Spine1")), FQuat(Axe, R * 0.3f) });
		E.Add({ VCOs::Os(M, TEXT("Bip01 Spine2")), FQuat(Axe, R * 0.25f) });
		// le bras droit se tend vers l'avant et le bas : il reste à peu près vertical, un peu devant
		E.Add({ VCOs::Os(M, TEXT("Bip01 R UpperArm")), FQuat(Axe, -R * 1.25f) });
		VCOs::Tourne(M, E);
	}
}

void FVCScenes::Tick(UWorld* W, float Dt, const FVCScenesVue& Vue, const TArray<FVCMetierEntite>& Gens)
{
	const double T0 = FPlatformTime::Seconds();
	Monde = W;
	++Image;
	Horloge += Dt;
	const bool bOn = Actif();
	const double Rayon = CVarRayonScenes.GetValueOnGameThread() * 100.0;
	if (bOn != bActifPrec)
	{
		bActifPrec = bOn;
		if (!bOn)
		{
			// la foule d'avant : les nouveaux s'en vont, les autres reprennent le clip du niveau
			for (FScene& S : Scenes)
			{
				S.bPresent = !S.bNouveau;
				for (FMembre& O : S.M)
				{
					Montre(O.Acteur.Get(), S.bPresent);
					MetHaut(O, NAME_None);
					MontreObjet(O, NAME_None);
					O.PoidsHaut = O.Penche = 0.f;
					O.bDedans = false;
					O.Etape = -1;
					O.Fin = 0.0;
					O.Clip = NAME_None;
					if (USkeletalMeshComponent* M = O.Mesh.Get()) if (O.Propre.IsValid() && !S.bNouveau) { M->PlayAnimation(O.Propre.Get(), true); M->SetPlayRate(1.f); }
					if (!S.bNouveau && S.Periode > 0.0 && O.Etapes.Num() && O.Acteur.IsValid()) O.Acteur->SetActorLocationAndRotation(O.Etapes[0].P[0], FRotator(0, O.Etapes[0].Cap, 0), false, nullptr, ETeleportType::TeleportPhysics);
				}
			}
		}
	}
	if (!bOn) return;
	NbPres = NbMembresPres = NbAbsentes = 0;
	for (int32 s = 0; s < Scenes.Num(); ++s)
	{
		FScene& S = Scenes[s];
		if (S.Pres == 0) continue;
		const FVector P = S.M[0].Pos;
		const double D = FVector::Dist2D(P, Vue.Oeil);
		// heure : une scène sur trente à chaque image
		if ((Image + (uint64)s) % 30 == 0)
		{
			const bool bVoulu = Present(S.Seuil, S.Profil, Vue.bNuit);
			if (bVoulu != S.bPresent)
			{
				bool bVu = false;
				for (const FMembre& O : S.M) bVu |= O.Acteur.IsValid() && !O.bDedans && Vu(Vue, O.Pos);
				if (!bVu || Horloge < 6.0)
				{
					S.bPresent = bVoulu;
					++NbBascules;
					for (FMembre& O : S.M) Montre(O.Acteur.Get(), bVoulu && !O.bDedans);
				}
			}
		}
		if (!S.bPresent) { ++NbAbsentes; continue; }
		const bool bPres = D < Rayon;
		if (S.Periode <= 0.0)
		{
			if (!bPres) continue;
			++NbPres;
			NbMembresPres += S.Pres;
			TickScene(S, Dt, Horloge, Vue, Gens, true);
			continue;
		}
		S.DtAcc += Dt;
		if (!bPres && (Image + (uint64)s) % 8 != 0) continue;
		const double Dd = FMath::Min(S.DtAcc, 0.5);
		S.DtAcc = 0.0;
		NbPres += bPres;
		NbMembresPres += bPres ? S.Pres : 0;
		TickScene(S, Dd, Horloge, Vue, Gens, bPres);
	}
	const double Du = FPlatformTime::Seconds() - T0;
	Temps += Du;
	TempsMax = FMath::Max(TempsMax, Du);
	++NbTicks;
}

void FVCScenes::Entites(TArray<FVCMetierEntite>& Out) const
{
	for (const FScene& S : Scenes)
	{
		if (!S.bPresent || !S.bSol || S.Pres == 0) continue;
		for (const FMembre& O : S.M)
		{
			if (O.bAssis || O.bDedans || !O.bPret || !O.Acteur.IsValid()) continue;
			FVCMetierEntite E;
			E.Pos = FVector2D(O.Pos.X, O.Pos.Y);
			E.Vit = O.bMarche ? O.Vit : FVector2D::ZeroVector;
			E.Rayon = 28.f;
			Out.Add(E);
		}
	}
}

float FVCScenes::Applaudissements(const FVector& Lieu) const
{
	const FMusique* Mu = nullptr;
	double Dm = 3000.0;
	for (const FMusique& Q : Musiques) if (const double D = FVector::Dist2D(Q.P, Lieu); D < Dm) { Dm = D; Mu = &Q; }
	if (!Mu) return -1.f;
	if (!Actif()) return 0.f;
	const double Ph = FMath::Fmod(Horloge + Mu->Decalage, PeriodeMusique) - (PeriodeMusique - Applaudit);
	return Ph <= 0.0 ? 0.f : (float)(FMath::Min(1.0, Ph / 0.9) * FMath::Clamp((Applaudit - Ph) / 2.5, 0.0, 1.0));
}

FString FVCScenes::Etat(bool bNuit) const
{
	TMap<FName, int32> G;
	for (const FScene& S : Scenes) if (S.Pres && S.bPresent) G.FindOrAdd(S.Genre) += S.Pres;
	FString Gs, Mo;
	for (const auto& Kv : G) Gs += FString::Printf(TEXT("%s\"%s\": %d"), Gs.IsEmpty() ? TEXT("") : TEXT(", "), *Kv.Key.ToString(), Kv.Value);
	int32 Repl = 0;
	for (const auto& Kv : Reels) Repl += !Kv.Key.ToString().EndsWith(Kv.Value.ToString());
	for (const FScene& S : Scenes)
	{
		if (S.Periode <= 0.0 || !S.Pres) continue;
		Mo += FString::Printf(TEXT("%s{\"id\": %d, \"genre\": \"%s\", \"t\": %.1f, \"periode\": %.1f, \"allure\": %.2f, \"p\": [%.0f, %.0f, %.0f]}"), Mo.IsEmpty() ? TEXT("") : TEXT(", "), S.Id, *S.Genre.ToString(), S.T, S.Periode, S.Allure,
			S.M[0].Pos.X, S.M[0].Pos.Y, S.M[0].Pos.Z);
	}
	return FString::Printf(TEXT("{\"actif\": %d, \"heure\": %.2f, \"scenes\": %d, \"proches\": %d, \"membres_proches\": %d, \"absentes\": %d, \"presents\": {%s}, \"clips_joues\": %lld, \"clips_remplaces\": %d, \"saluts\": %lld, "
		"\"bascules\": %lld, \"attentes\": %lld, \"ticks\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"mobiles\": [%s]}"), (int32)Actif(), Heure(bNuit), Scenes.Num(), NbPres, NbMembresPres, NbAbsentes, *Gs, NbClips, Repl, NbSaluts,
		NbBascules, NbAttentes, NbTicks, NbTicks ? 1000.0 * Temps / NbTicks : 0.0, 1000.0 * TempsMax, *Mo);
}
