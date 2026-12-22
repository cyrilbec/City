// Visage vivant des passants : voir VCVisageSousSysteme.h. Les formules de pose sont celles de blender/visage_mh.py (`pose`), à l'axe y près :
// repère du composant, personnage tourné vers +Y, sa gauche en +X, le haut en +Z.
#include "VCVisageSousSysteme.h"

#include "Animation/AnimationAsset.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/Base64.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "UObject/StructOnScope.h"
#include "UObject/UObjectHash.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCVisage, Log, All);

static TAutoConsoleVariable<int32> CVarVisage(TEXT("vc.visage"), 1, TEXT("Visage vivant des passants : clignements, yeux, paroles, sourires ; 0 : visages figés."));
static TAutoConsoleVariable<float> CVarDistance(TEXT("vc.visage.distance"), 12.f, TEXT("Visages : distance (m) à la caméra au-delà de laquelle ils ne sont plus animés."));
static TAutoConsoleVariable<int32> CVarMax(TEXT("vc.visage.max"), 24, TEXT("Visages : nombre au plus, les plus proches d'abord."));
static TAutoConsoleVariable<int32> CVarEssai(TEXT("vc.visage.essai"), 0, TEXT("Visages, pose imposée : 1 yeux fermés, 2 regard de côté, 3 « a », 4 « o », 5 sourire, 6 rire."));

namespace
{
	// mêmes constantes que blender/visage_mh.py
	constexpr float PAUPIERE_H = 42.f, PAUPIERE_B = 14.f;    // degrés autour du centre du globe, œil fermé
	constexpr float RECUL = 0.77f;                           // cm : centre du globe MetaHuman derrière l'os de l'œil
	constexpr float AVANCE = 0.07f;                          // cm

	FQuat Rx(float D) { return FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(D)); }       // + : l'avant monte
	FQuat Rz(float D) { return FQuat(FVector(0, 0, 1), FMath::DegreesToRadians(D)); }       // + : l'avant va vers la droite du personnage (-X)

	FTransform Autour(const FQuat& Q, const FVector& C, const FVector& Dep = FVector::ZeroVector)
	{
		return FTransform(Q, C - Q.RotateVector(C) + Dep);
	}

	float Lisse(float A, float B, float Dt, float Tau) { return B + (A - B) * FMath::Exp(-Dt / Tau); }

	int32 Trouver(const FReferenceSkeleton& R, const FString& Nom)
	{
		int32 I = R.FindBoneIndex(FName(*Nom));
		if (I == INDEX_NONE) I = R.FindBoneIndex(FName(*Nom.Replace(TEXT(" "), TEXT("-"))));
		if (I == INDEX_NONE) I = R.FindBoneIndex(FName(*Nom.Replace(TEXT(" "), TEXT("_"))));
		return I;
	}

	// valeur rendue par une fonction Blueprint sans paramètre
	template <typename T> bool Appelle(UObject* O, const TCHAR* Nom, T& R)
	{
		UFunction* F = O ? O->FindFunction(FName(Nom)) : nullptr;
		if (!F || F->ParmsSize != sizeof(T)) return false;
		struct { T R{}; } P;
		O->ProcessEvent(F, &P);
		R = P.R;
		return true;
	}
}

bool UVCVisageSousSysteme::DoesSupportWorldType(const EWorldType::Type T) const { return T == EWorldType::Game || T == EWorldType::PIE; }
TStatId UVCVisageSousSysteme::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UVCVisageSousSysteme, STATGROUP_Tickables); }

void UVCVisageSousSysteme::OnWorldBeginPlay(UWorld& W)
{
	Super::OnWorldBeginPlay(W);
	if (CVarVisage.GetValueOnGameThread() != 0) Charger();
}

void UVCVisageSousSysteme::Deinitialize()
{
	ToutLacher();
	Super::Deinitialize();
}

void UVCVisageSousSysteme::Charger()
{
	if (bCharge) return;
	bCharge = true;
	for (float& E : Echelles) E = 1.f;
	FString S;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("visage_clips.json"));
	TSharedPtr<FJsonObject> J;
	if (!FFileHelper::LoadFileToString(S, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(S), J) || !J.IsValid())
	{
		UE_LOG(LogVCVisage, Warning, TEXT("%s absent ou illisible (tools/export_visage.py) : visages animés sans paroles"), *F);
		return;
	}
	Fps = (float)J->GetNumberField(TEXT("fps"));
	const TArray<TSharedPtr<FJsonValue>>* E = nullptr;
	if (!J->TryGetArrayField(TEXT("echelles"), E) || E->Num() != NC)
	{
		UE_LOG(LogVCVisage, Warning, TEXT("%s : %d canaux attendus"), *F, NC);
		return;
	}
	for (int32 i = 0; i < NC; ++i) Echelles[i] = (float)(*E)[i]->AsNumber() / 127.f;
	const TSharedPtr<FJsonObject>* C = nullptr;
	if (!J->TryGetObjectField(TEXT("clips"), C)) return;
	for (const auto& Kv : (*C)->Values)
	{
		const TSharedPtr<FJsonObject>& O = Kv.Value->AsObject();
		FPiste P;
		P.N = (int32)O->GetNumberField(TEXT("n"));
		P.bParole = O->GetBoolField(TEXT("parole"));
		if (P.N > 1 && FBase64::Decode(O->GetStringField(TEXT("d")), P.D) && P.D.Num() == P.N * NC) Pistes.Add(FName(FString(Kv.Key)), MoveTemp(P));
	}
	for (const auto& Kv : Pistes) if (Kv.Value.bParole && Kv.Value.N > 200 && Kv.Key.ToString().Contains(TEXT("gestic_talk"))) Paroles.Add(&Kv.Value);
	UE_LOG(LogVCVisage, Log, TEXT("visages : %d clips connus, %d pistes de parole"), Pistes.Num(), Paroles.Num());
}

TSharedPtr<UVCVisageSousSysteme::FGabarit> UVCVisageSousSysteme::GabaritDe(USkeletalMeshComponent* M)
{
	USkeletalMesh* A = M->GetSkeletalMeshAsset();
	if (!A) return nullptr;
	if (const TSharedPtr<FGabarit>* T = Gabarits.Find(A)) return *T;
	static const TCHAR* Noms[NOs] = { TEXT("Head"), TEXT("LEye"), TEXT("REye"), TEXT("MJaw"), TEXT("MBottomLip"), TEXT("LMouthBottom"), TEXT("RMouthBottom"),
		TEXT("MTongue"), TEXT("MUpperLip"), TEXT("LUpperlip"), TEXT("RUpperlip"), TEXT("LMouthCorner"), TEXT("RMouthCorner"), TEXT("LCaninus"), TEXT("RCaninus"),
		TEXT("LCheek"), TEXT("RCheek"), TEXT("LInnerEyebrow"), TEXT("RInnerEyebrow"), TEXT("MMiddleEyebrow"), TEXT("LOuterEyebrow"), TEXT("ROuterEyebrow"),
		TEXT("LEyeBlinkTop"), TEXT("REyeBlinkTop"), TEXT("LEyeBlinkBottom"), TEXT("REyeBlinkBottom"), TEXT("Spine2"), TEXT("Neck") };
	const FReferenceSkeleton& R = A->GetRefSkeleton();
	TSharedPtr<FGabarit> G;
	if (Trouver(R, TEXT("Bip01 Head")) != INDEX_NONE && Trouver(R, TEXT("Bip01 LEyeBlinkTop")) != INDEX_NONE)
	{
		G = MakeShared<FGabarit>();
		for (int32 i = 0; i < NOs; ++i)
		{
			int32 O = Trouver(R, FString(TEXT("Bip01 ")) + Noms[i]);
			G->Os[i] = O;
			FTransform X = FTransform::Identity;
			for (; O != INDEX_NONE; O = R.GetParentIndex(O)) X = X * R.GetRefBonePose()[O];
			G->Repos[i] = X;
		}
		G->InvTete = G->Repos[OTete].Inverse();
		for (const FSkeletalMaterial& Mt : A->GetMaterials()) G->bMH |= Mt.MaterialSlotName.ToString().StartsWith(TEXT("M_MH_"));
		for (int32 k = 0; k < 2; ++k) G->Centre[k] = G->Repos[OOeilG + k].GetLocation() - FVector(0, G->bMH ? RECUL : 0.f, 0);
	}
	Gabarits.Add(A, G);
	return G;
}

// ------------------------------------------------------------------ qui

void UVCVisageSousSysteme::Recenser()
{
	Connus.Reset();
	UWorld* W = GetWorld();
	TArray<UObject*> L;
	GetObjectsOfClass(USkeletalMeshComponent::StaticClass(), L, true, RF_ClassDefaultObject, EInternalObjectFlags::Garbage);
	for (UObject* O : L)
	{
		USkeletalMeshComponent* M = static_cast<USkeletalMeshComponent*>(O);
		if (M->GetWorld() == W && M->IsRegistered() && M->GetOwner() && GabaritDe(M).IsValid()) Connus.Add(M);
	}
}

void UVCVisageSousSysteme::Choisir(const FVector& Camera, float Portee)
{
	struct FC { USkeletalMeshComponent* M; float D2; };
	TArray<FC, TInlineAllocator<64>> L;
	const float R2 = FMath::Square(Portee * 100.f);
	for (const TWeakObjectPtr<USkeletalMeshComponent>& K : Connus)
	{
		USkeletalMeshComponent* M = K.Get();
		if (!M) continue;
		const float D2 = (float)FVector::DistSquared(M->Bounds.Origin, Camera);
		if (D2 < R2 && M->IsVisible() && M->WasRecentlyRendered(0.3f)) L.Add({ M, D2 });
	}
	L.Sort([](const FC& A, const FC& B) { return A.D2 < B.D2; });
	const int32 N = FMath::Min(L.Num(), FMath::Clamp(CVarMax.GetValueOnGameThread(), 0, 64));
	for (auto& Kv : Visages) Kv.Value.bVoulu = false;
	for (int32 i = 0; i < N; ++i)
	{
		TWeakObjectPtr<USkeletalMeshComponent> Cle(L[i].M);
		FVisage* V = Visages.Find(Cle);
		TSharedPtr<FGabarit> G = GabaritDe(L[i].M);
		if (V && V->G != G) { Lacher(*V); Visages.Remove(Cle); V = nullptr; }        // maillage changé
		if (!V)
		{
			if (!G.IsValid()) continue;
			FVisage X;
			X.Mesh = Cle;
			X.G = G;
			X.Hasard.Initialize((int32)GetTypeHash(L[i].M->GetOwner()->GetName()));
			X.ProchainClin = X.Hasard.FRandRange(.2f, 4.f);
			X.ProchainEcart = X.Hasard.FRandRange(.5f, 4.f);
			X.Humeur = X.Hasard.FRandRange(-.05f, .16f);
			X.Plis = X.Hasard.FRandRange(.05f, .3f);
			X.Phase = X.Hasard.FRandRange(0.f, 6.28f);
			X.TPiste = X.Hasard.FRandRange(0.f, 20.f);
			X.PosPrec = FVector2D(L[i].M->GetComponentLocation());
			const AActor* A = L[i].M->GetOwner();
			X.bSouffle = true;
			for (const FName& T : A->Tags) X.bSouffle &= !T.ToString().StartsWith(TEXT("vc_metier")) && !T.ToString().StartsWith(TEXT("vc_objet"));
			X.H = L[i].M->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateUObject(this, &UVCVisageSousSysteme::Poser, Cle));
			V = &Visages.Add(Cle, X);
		}
		V->bVoulu = true;
		V->Dist2 = L[i].D2;
	}
}

void UVCVisageSousSysteme::Lacher(FVisage& V)
{
	if (USkeletalMeshComponent* M = V.Mesh.Get()) if (V.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(V.H);
	V.H.Reset();
}

void UVCVisageSousSysteme::ToutLacher()
{
	for (auto& Kv : Visages) Lacher(Kv.Value);
	Visages.Reset();
}

// ------------------------------------------------------------------ dialogue avec Camille

void UVCVisageSousSysteme::LireDialogue(float Dt)
{
	if (Horloge < ProchainDialogue) return;
	ProchainDialogue = Horloge + 0.12;
	static TWeakObjectPtr<UClass> Classe;
	if (!Classe.IsValid()) Classe = FindObject<UClass>(nullptr, TEXT("/Script/VCDialogue.VCDialogueSousSysteme"));
	UGameInstance* GI = GetWorld()->GetGameInstance();
	UObject* S = Classe.IsValid() && GI ? GI->GetSubsystemBase(Classe.Get()) : nullptr;
	bool bOuverte = false;
	if (!S || !Appelle(S, TEXT("EstOuverte"), bOuverte) || !bOuverte)
	{
		Interlocuteur.Reset();
		Tours = -1;
		FinParole = 0.0;
		SourireDialogue = 0.f;
		return;
	}
	AActor* A = nullptr;
	Appelle(S, TEXT("GetInterlocuteur"), A);
	Interlocuteur = A;
	int32 N = 0;
	Appelle(S, TEXT("GetNombreDeTours"), N);
	FString Partiel;
	Appelle(S, TEXT("GetTextePartiel"), Partiel);
	if (Partiel.Len() > 2) FinParole = FMath::Max(FinParole, Horloge + 0.5);
	if (N != Tours)
	{
		const bool bNouveau = Tours >= 0 || N > 0;
		Tours = N;
		if (UFunction* F = S->FindFunction(TEXT("GetDernierTour")); F && bNouveau && N > 0)
		{
			FStructOnScope P(F);
			S->ProcessEvent(F, P.GetStructMemory());
			if (const FStructProperty* R = CastField<FStructProperty>(F->GetReturnProperty()))
			{
				const void* T = R->ContainerPtrToValuePtr<void>(P.GetStructMemory());
				auto Lit = [&](const TCHAR* Nom) { const FStrProperty* Q = FindFProperty<FStrProperty>(R->Struct, Nom); return Q ? Q->GetPropertyValue_InContainer(T) : FString(); };
				const FString Texte = Lit(TEXT("Texte")), Emotion = Lit(TEXT("Emotion")), Geste = Lit(TEXT("Geste"));
				FinParole = Horloge + FMath::Clamp(Texte.Len() / 15.0, 0.8, 14.0);           // 15 signes par seconde : débit ordinaire
				SourireDialogue = Geste == TEXT("rit") ? .9f : (Geste == TEXT("sourit") || Emotion == TEXT("amuse")) ? .6f : Emotion == TEXT("chaleureux") ? .5f
					: (Emotion == TEXT("bougon") || Emotion == TEXT("triste") || Emotion == TEXT("agace")) ? -.25f : 0.f;
			}
		}
	}
}

// ------------------------------------------------------------------ image par image

void UVCVisageSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W) return;
	if (CVarVisage.GetValueOnGameThread() == 0)
	{
		if (Visages.Num()) ToutLacher();
		return;
	}
	const APlayerController* PC = W->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager) return;
	const double T0 = FPlatformTime::Seconds();
	Charger();
	Horloge += Dt;
	const FVector Camera = PC->PlayerCameraManager->GetCameraLocation();
	const float Portee = FMath::Clamp(CVarDistance.GetValueOnGameThread(), 1.f, 40.f);
	if (Horloge >= ProchainRecensement)
	{
		ProchainRecensement = Horloge + 4.0;
		Recenser();
		CorpsCamille.Reset();
		if (const APawn* P = PC->GetPawn())
		{
			TArray<USkeletalMeshComponent*> L;
			P->GetComponents(L);
			for (USkeletalMeshComponent* M : L) if (M->GetBoneIndex(TEXT("head")) != INDEX_NONE) { CorpsCamille = M; break; }
		}
	}
	if (Horloge >= ProchainChoix)
	{
		ProchainChoix = Horloge + 0.2;
		Choisir(Camera, Portee);
	}
	LireDialogue(Dt);
	FVector TeteCamille = Camera;
	const bool bCamille = CorpsCamille.IsValid();
	if (bCamille) TeteCamille = CorpsCamille->GetBoneLocation(TEXT("head"));
	for (auto It = Visages.CreateIterator(); It; ++It)
	{
		FVisage& V = It.Value();
		if (!V.Mesh.IsValid() || (!V.bVoulu && V.Poids < 0.01f))
		{
			Lacher(V);
			It.RemoveCurrent();
			continue;
		}
		Avancer(V, FMath::Min(Dt, 0.1f), TeteCamille, bCamille);
	}
	// temps de l'image : ce passage, plus les poses écrites depuis le précédent
	const double Ms = (FPlatformTime::Seconds() - T0 + TempsPose) * 1000.0;
	TempsPose = 0.0;
	Cumul += Ms;
	++Images;
	MsMax = FMath::Max(MsMax, (float)Ms);
}

void UVCVisageSousSysteme::Avancer(FVisage& V, float Dt, const FVector& TeteCamille, bool bCamille)
{
	USkeletalMeshComponent* M = V.Mesh.Get();
	V.Poids = FMath::FInterpConstantTo(V.Poids, V.bVoulu ? 1.f : 0.f, Dt, 4.f);
	V.Phase += Dt;
	const FVector2D Ici(M->GetComponentLocation());
	V.Vitesse = Lisse(V.Vitesse, (float)FVector2D::Distance(Ici, V.PosPrec) / FMath::Max(Dt, 1e-3f), Dt, .3f);
	V.PosPrec = Ici;

	// Camille et lui se regardent-ils ? (la tête tournée vers elle, de près) ; main levée au-dessus de l'épaule : il salue
	bool bVersElle = false, bMain = false;
	const TArray<FTransform>& CS = M->GetComponentSpaceTransforms();
	const int32 OT = V.G->Os[OTete];
	if (bCamille && OT < CS.Num())
	{
		const FTransform CT = M->GetComponentTransform();
		const FTransform K = V.G->InvTete * CS[OT] * CT;
		const FVector Avant = K.TransformVectorNoScale(FVector(0, 1, 0)), Vers = TeteCamille - CT.TransformPosition(CS[OT].GetLocation());
		const double D = Vers.Size();
		bVersElle = D > 40.0 && D < 480.0 && FVector::DotProduct(Avant.GetSafeNormal2D(), Vers.GetSafeNormal2D()) > .955;
	}
	V.Mutuel = bVersElle ? V.Mutuel + Dt : FMath::Max(0.f, V.Mutuel - 2.f * Dt);
	const bool bPart = (GetTypeHash(M->GetOwner()->GetName()) * 2654435761u >> 8) % 100 < 65;       // tout le monde ne sourit pas

	// clip en cours
	const UAnimSingleNodeInstance* Un = M->GetSingleNodeInstance();
	const UObject* Clip = Un ? (const UObject*)Un->GetAnimationAsset() : nullptr;
	const AActor* Moi = M->GetOwner();
	const bool bInter = Interlocuteur.IsValid() && Interlocuteur.Get() == Moi;
	if (V.Clip.Get() != Clip || bInter != V.bInterlocuteur)
	{
		V.Clip = Clip;
		V.bInterlocuteur = bInter;
		V.Piste = nullptr;
		if (Clip)
		{
			FString N = Clip->GetName();
			bMain = N.Contains(TEXT("wave"));
			N.RemoveFromStart(TEXT("A_"));
			V.Piste = Pistes.Find(FName(*N));
		}
		if (bInter && !V.Piste && Paroles.Num()) V.Piste = Paroles[GetTypeHash(Moi->GetName()) % Paroles.Num()];
		FMemory::Memcpy(V.Depart, V.C, sizeof(V.C));
		V.Fondu = .3f;
	}
	// pendant une conversation avec Camille, ses lèvres ne bougent que lorsqu'il parle, quel que soit son clip
	const bool bTemps = Clip && !bInter;
	V.TPiste += Dt;
	V.PoidsParole = Lisse(V.PoidsParole, !bInter || Horloge < FinParole ? 1.f : 0.f, Dt, .09f);
	float Cible[NC] = {};
	if (V.Piste)
	{
		const float T = (bTemps ? M->GetPosition() : V.TPiste) * Fps;
		const float X = FMath::Fmod(FMath::Max(T, 0.f), (float)V.Piste->N);
		const int32 a = FMath::Min((int32)X, V.Piste->N - 1), b = (a + 1) % V.Piste->N;
		const float F = X - a;
		const int8* D = reinterpret_cast<const int8*>(V.Piste->D.GetData());
		for (int32 i = 0; i < NC; ++i) Cible[i] = FMath::Lerp((float)D[a * NC + i], (float)D[b * NC + i], F) * Echelles[i] * (bInter ? V.PoidsParole : 1.f);
	}
	V.Fondu = FMath::Max(0.f, V.Fondu - Dt);
	const float Af = FMath::SmoothStep(0.f, 1.f, 1.f - V.Fondu / .3f);
	for (int32 i = 0; i < NC; ++i) V.C[i] = FMath::Lerp(V.Depart[i], Cible[i], Af);

	// main droite ou gauche au-dessus de l'épaule pendant qu'il la regarde
	if (bVersElle && !bMain && V.G->Os[OCou] != INDEX_NONE)
	{
		static const FName Mains[] = { TEXT("Bip01 R Hand"), TEXT("Bip01-R-Hand"), TEXT("Bip01 L Hand"), TEXT("Bip01-L-Hand") };
		const double Hc = CS[V.G->Os[OCou]].GetLocation().Z;
		for (const FName& N : Mains) { const int32 O = M->GetBoneIndex(N); if (O != INDEX_NONE && O < CS.Num() && CS[O].GetLocation().Z > Hc - 4.0) bMain = true; }
	}
	V.SourireCible = bInter ? SourireDialogue : (bVersElle && V.Mutuel > .35f && (bPart || bMain)) ? (bMain ? .8f : .5f) : FMath::Max(V.Humeur, 0.f);
	V.Sourire = Lisse(V.Sourire, V.SourireCible, Dt, V.SourireCible > V.Sourire ? .22f : .6f);

	// yeux : petites saccades de fixation, écart plus grand de temps en temps ; vers Camille, le regard tient mieux
	V.ProchaineSaccade -= Dt;
	V.ProchainEcart -= Dt;
	float Saut = 0.f;
	if (V.ProchainEcart <= 0.f)
	{
		V.ProchainEcart = V.Hasard.FRandRange(1.8f, 5.5f);
		const float A = bVersElle || bInter ? .25f : 1.f;
		const FVector2f N(V.Hasard.FRandRange(-13.f, 13.f) * A, V.Hasard.FRandRange(-6.f, 3.f) * A);
		Saut = (N - V.SaccadeCible).Size();
		V.SaccadeCible = N;
		V.ProchaineSaccade = V.Hasard.FRandRange(.3f, .8f);
	}
	else if (V.ProchaineSaccade <= 0.f)
	{
		V.ProchaineSaccade = V.Hasard.FRandRange(.25f, 1.1f);
		V.SaccadeCible += FVector2f(V.Hasard.FRandRange(-1.6f, 1.6f), V.Hasard.FRandRange(-.9f, .9f));
		V.SaccadeCible *= .9f;
	}
	V.Saccade += (V.SaccadeCible - V.Saccade) * (1.f - FMath::Exp(-Dt / .018f));                 // une saccade dure 30 à 50 ms

	// clignements : ceux du clip pendant une parole ou un rire, sinon les siens
	V.ProchainClin -= Dt;
	if (Saut > 9.f && V.Hasard.FRand() < .45f) V.ProchainClin = FMath::Min(V.ProchainClin, 0.f);
	if (V.TClin < 0.f && V.ProchainClin <= 0.f && V.C[CClin] < .1f)
	{
		V.TClin = 0.f;
		if (V.bDouble) V.bDouble = false; else V.bDouble = V.Hasard.FRand() < .14f;
		V.ProchainClin = V.bDouble ? V.Hasard.FRandRange(.3f, .42f) : 2.f + 5.f * FMath::Pow(V.Hasard.FRand(), 1.4f);
	}
	V.Clin = 0.f;
	if (V.TClin >= 0.f)
	{
		V.TClin += Dt;
		const float T = V.TClin;                                          // fermeture 80 ms, 30 ms fermé, réouverture 170 ms
		V.Clin = T < .08f ? FMath::SmoothStep(0.f, .08f, T) : T < .11f ? 1.f : 1.f - FMath::SmoothStep(.11f, .28f, T);
		if (T > .28f) { V.TClin = -1.f; V.Clin = 0.f; }
	}
}

void UVCVisageSousSysteme::Poser(TWeakObjectPtr<USkeletalMeshComponent> Cle)
{
	FVisage* Pv = Visages.Find(Cle);
	USkeletalMeshComponent* M = Cle.Get();
	if (!Pv || !M || !Pv->G.IsValid() || Pv->Poids < .005f) return;
	const double T0 = FPlatformTime::Seconds();
	FVisage& V = *Pv;
	const FGabarit& G = *V.G;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const int32 N = CS.Num();
	if (G.Os[OTete] >= N || !M->GetSkeletalMeshAsset()) return;

	// souffle : le haut du buste s'ouvre et s'incline d'un demi-degré, la tête garde son orientation
	if (V.bSouffle && V.Dist2 < 500.f * 500.f && V.Vitesse < 15.f && G.Os[OBuste] != INDEX_NONE && G.Os[OCou] != INDEX_NONE && !V.bInterlocuteur)
	{
		const float S = FMath::Sin(V.Phase * 1.55f);                      // 15 respirations par minute
		const float A = .55f * (S > 0.f ? S : S * .7f) * V.Poids;
		const int32 B = G.Os[OBuste], C = G.Os[OCou];
		const FTransform D = Autour(Rx(A), CS[B].GetLocation());
		const FVector Dep = D.TransformPosition(CS[C].GetLocation()) - CS[C].GetLocation();
		const FReferenceSkeleton& R = M->GetSkeletalMeshAsset()->GetRefSkeleton();
		TArray<uint8, TInlineAllocator<160>> E;
		E.SetNumZeroed(N);
		E[B] = 1;
		CS[B] = CS[B] * D;
		for (int32 i = B + 1; i < N && i < R.GetNum(); ++i)
		{
			const int32 P = R.GetParentIndex(i);
			if (P < 0 || !E[P]) continue;
			E[i] = i == C ? 2 : E[P];
			// sous le cou, cette branche ne fait que suivre (les bras de Rocketbox partent aussi du cou : ils suivent de même)
			if (E[i] == 1) CS[i] = CS[i] * D; else CS[i].AddToTranslation(Dep);
		}
	}

	// valeurs de l'image
	float C[NC];
	FMemory::Memcpy(C, V.C, sizeof(C));
	float Clin = FMath::Max(V.Clin, C[CClin]), Pl = C[Plisse] + V.Plis;
	float S = V.Sourire;
	FVector2f Sac = V.Saccade;
	const int32 Essai = CVarEssai.GetValueOnGameThread();
	if (Essai > 0)
	{
		static const float P[7][NC] = { {},
			{},
			{},
			{ 9.5f, 0, .05f, .05f, .2f, -.05f, 0, 0, -.05f, 0, 0, 0, .1f, .1f, 0, 0 },
			{ 6.5f, .45f, -.05f, .4f, .1f, -.65f, .05f, .55f, -.65f, .05f, .55f, 0, 0, 0, 0, 0 },
			{ 0, -.05f, .06f, -.05f, .12f, .7f, 1.f, -.35f, .7f, 1.f, -.35f, .6f, .04f, 0, 0, .6f },
			{ 5.f, 0, .05f, -.05f, .4f, .85f, 1.15f, -.35f, .85f, 1.15f, -.35f, .8f, .15f, .1f, .15f, 1.f } };
		const int32 K = FMath::Min(Essai, 6);
		FMemory::Memcpy(C, P[K], sizeof(C));
		Clin = K == 1 ? 1.f : C[CClin];
		Pl = C[Plisse];
		Sac = K == 2 ? FVector2f(26.f, -6.f) : FVector2f::ZeroVector;
		S = 0.f;
	}
	// le sourire s'ajoute à la parole ; les coins d'un clip de rire ne montent pas deux fois
	const float Sp = S > 0.f ? S * (1.f - .75f * FMath::Clamp(FMath::Max(C[GHaut], C[DHaut]), 0.f, 1.f)) : S * .5f;
	for (const int32 k : { (int32)GDehors, (int32)DDehors })
	{
		C[k] += .7f * FMath::Max(Sp, 0.f);
		C[k + 1] += 1.f * Sp;
		C[k + 2] -= .35f * FMath::Max(Sp, 0.f);
		if (C[k + 1] > .6f) C[k + 1] = .6f + .5f * (1.f - FMath::Exp((.6f - C[k + 1]) / .5f));      // un coin trop haut fait une grimace
	}
	C[HautHaut] += .12f * Sp;
	C[Joue] += .6f * FMath::Max(Sp, 0.f);
	Pl += .6f * FMath::Max(Sp, 0.f);
	const float Pds = V.Poids;
	for (float& X : C) X *= Pds;
	Clin *= Pds;
	Pl = FMath::Clamp(Pl * Pds, 0.f, 1.2f);
	Sac *= Pds;
	C[Machoire] = FMath::Clamp(C[Machoire], 0.f, 14.f);

	// K : du repos (repère du composant) à la tête de cette image
	const FTransform K = G.InvTete * CS[G.Os[OTete]];
	const FTransform InvK = K.Inverse();
	auto Met = [&](int32 O, const FTransform& D)
	{
		const int32 I = G.Os[O];
		if (I != INDEX_NONE && I < N) CS[I] = G.Repos[O] * D * K;
	};
	// interlocuteur de Camille : les déplacements que VCDialogue ajoute (sourire, sourcils) sont gardés
	auto Recu = [&](int32 O)
	{
		const int32 I = G.Os[O];
		if (!V.bInterlocuteur || I == INDEX_NONE || I >= N) return FVector::ZeroVector;
		return ((CS[I] * InvK).GetLocation() - G.Repos[O].GetLocation()).GetClampedToMaxSize(.8);
	};
	auto Dep = [](float X, float Avant, float Z) { return FVector(X, Avant, Z); };

	// yeux : rotation du clip et du regard gardée, saccade ajoutée, autour du vrai centre du globe ; les paupières accompagnent
	for (int32 k = 0; k < 2; ++k)
	{
		const int32 I = G.Os[OOeilG + k];
		if (I == INDEX_NONE || I >= N) continue;
		const FQuat Q = InvK.GetRotation() * CS[I].GetRotation() * G.Repos[OOeilG + k].GetRotation().Inverse();
		const FVector F = Q.RotateVector(FVector(0, 1, 0));
		float La = FMath::RadiansToDegrees(FMath::Atan2((float)F.X, (float)F.Y)), Ta = FMath::RadiansToDegrees(FMath::Asin(FMath::Clamp((float)F.Z, -1.f, 1.f)));
		if (Essai > 0) La = Ta = 0.f;
		La = FMath::Clamp(La + Sac.X, -32.f, 32.f);
		Ta = FMath::Clamp(Ta + Sac.Y, -26.f, 18.f);
		Met(OOeilG + k, Autour(Rz(-La) * Rx(Ta), G.Centre[k]));
		const float Suit = Ta * (Ta < 0.f ? .62f : .5f) * (1.f - Clin) * Pds;
		const float H = FMath::Min(1.f, Clin + .1f * Pl), B = FMath::Min(1.f, Clin + .55f * Pl);
		Met(OPaupHG + k, Autour(Rx(-PAUPIERE_H * H + Suit), G.Centre[k], Dep(0, AVANCE * FMath::Sin(PI * FMath::Min(Clin, .5f)), 0)));
		Met(OPaupBG + k, Autour(Rx(PAUPIERE_B * B + Suit * .55f), G.Centre[k]));
	}

	// mâchoire et lèvres
	const FVector Pm = G.Repos[OMachoire].GetLocation();
	const FTransform J = Autour(Rx(-C[Machoire]), Pm), Demi = Autour(Rx(-C[Machoire] * .5f), Pm);
	auto Plus = [](FTransform A, const FVector& D) { A.AddToTranslation(D); return A; };
	const FTransform Id = FTransform::Identity;
	Met(OMachoire, J);
	Met(OLangue, J);
	Met(OLevreBas, Plus(J, Dep(0, C[BasAvant], C[BasHaut])));
	Met(OLevreHaut, FTransform(Dep(0, C[HautAvant], C[HautHaut])));
	for (int32 k = 0; k < 2; ++k)
	{
		const float Sg = k == 0 ? 1.f : -1.f;
		const float* Q = C + (k == 0 ? GDehors : DDehors);                // dehors, haut, avant
		const FVector Rc = Recu(OCoinG + k);
		Met(OCoinG + k, Plus(Demi, Dep(Sg * Q[0], Q[2], Q[1]) + Rc));
		Met(OBasG + k, Plus(J, Dep(Sg * Q[0] * .45f, C[BasAvant] * .7f + Q[2] * .35f, C[BasHaut] * .78f + Q[1] * .3f)));
		Met(OHautG + k, FTransform(Dep(Sg * Q[0] * .45f, C[HautAvant] * .7f + Q[2] * .35f, C[HautHaut] * .8f + Q[1] * .3f)));
		Met(OCanG + k, FTransform(Dep(Sg * Q[0] * .35f, 0, Q[1] * .55f)));
		Met(OJoueG + k, FTransform(Dep(Sg * C[Joue] * .35f, C[Joue] * .15f, C[Joue])));
		Met(OSourcG + k, FTransform(Dep(0, 0, C[Sourcil]) + Recu(OSourcG + k)));
		Met(OSourcEG + k, FTransform(Dep(0, 0, C[SourcilExt])));
	}
	Met(OSourcM, FTransform(Dep(0, 0, C[Sourcil])));
	TempsPose += FPlatformTime::Seconds() - T0;
}

// ------------------------------------------------------------------ essais

FString UVCVisageSousSysteme::Etat(const UObject* Contexte)
{
	const UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	const UVCVisageSousSysteme* S = W ? W->GetSubsystem<UVCVisageSousSysteme>() : nullptr;
	if (!S) return TEXT("{}");
	int32 MH = 0, Parlent = 0, Sourient = 0, Fermes = 0;
	FString L;
	for (const auto& Kv : S->Visages)
	{
		const FVisage& V = Kv.Value;
		const USkeletalMeshComponent* M = V.Mesh.Get();
		if (!M || !M->GetOwner()) continue;
		MH += V.G->bMH;
		const bool bP = V.Piste && V.Piste->bParole && V.PoidsParole > .5f;
		Parlent += bP;
		Sourient += V.Sourire > .3f;
		Fermes += V.Clin > .5f;
		if (L.Len() < 3000) L += FString::Printf(TEXT("%s{\"nom\":\"%s\",\"m\":%.1f,\"parle\":%s,\"machoire\":%.1f,\"sourire\":%.2f,\"clin\":%.2f}"), L.IsEmpty() ? TEXT("") : TEXT(","),
			*M->GetOwner()->GetName(), FMath::Sqrt(V.Dist2) / 100.f, bP ? TEXT("true") : TEXT("false"), V.C[Machoire], V.Sourire, V.Clin);
	}
	return FString::Printf(TEXT("{\"connus\":%d,\"animes\":%d,\"mh\":%d,\"parlent\":%d,\"sourient\":%d,\"fermes\":%d,\"clips\":%d,\"ms_moyen\":%.4f,\"ms_max\":%.4f,\"visages\":[%s]}"),
		S->Connus.Num(), S->Visages.Num(), MH, Parlent, Sourient, Fermes, S->Pistes.Num(), S->Images ? S->Cumul / S->Images : 0.0, S->MsMax, *L);
}
