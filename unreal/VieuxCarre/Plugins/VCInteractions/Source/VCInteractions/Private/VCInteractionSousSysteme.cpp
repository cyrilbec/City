// Interactions de Camille (chantier M6) : voir VCInteractionSousSysteme.h et docs/UNREAL.md, « Interactions de Camille ».
#include "VCInteractionSousSysteme.h"
#include "VCRencontres.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/ChildActorComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "InputCoreTypes.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "ReferenceSkeleton.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Styling/CoreStyle.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "UObject/UnrealType.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Text/STextBlock.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCInteraction, Log, All);

static TAutoConsoleVariable<int32> CVarInter(TEXT("vc.interaction"), 1, TEXT("Interactions de Camille (M6) : 1 actives (touche F), 0 coupées."));
static TAutoConsoleVariable<float> CVarBassin(TEXT("vc.interaction.bassin"), 10.f, TEXT("Assise : hauteur du bassin de Camille (os pelvis) au-dessus de l'assise, cm."));
static TAutoConsoleVariable<float> CVarRecul(TEXT("vc.interaction.recul"), 4.f, TEXT("Assise : bassin en retrait du point du siège (vers le dossier), cm."));
static TAutoConsoleVariable<float> CVarBanc(TEXT("vc.interaction.banc"), 16.f, TEXT("Banc : bassin en avant de la place de vie.json (ligne du dossier, origine du module bench), cm."));
static TAutoConsoleVariable<float> CVarDepart(TEXT("vc.interaction.depart"), 2.0f, TEXT("Assise : temps de l'animation d'arrivée où elle commence (s ; avant : marche de 4 m)."));
static TAutoConsoleVariable<float> CVarRambarde(TEXT("vc.interaction.rambarde"), 46.f, TEXT("Accoudoir : distance du centre de la capsule à la lisse, cm."));
static TAutoConsoleVariable<int32> CVarRobe(TEXT("vc.interaction.robe"), 1, TEXT("Assise : la robe (Chaos Cloth) touche l'environnement et l'assise (1) ou non (0)."));
static TAutoConsoleVariable<float> CVarRayon(TEXT("vc.interaction.rayon"), 250.f, TEXT("Distance (cm) à laquelle un banc, une chaise ou une rambarde est proposé."));
static TAutoConsoleVariable<float> CVarPorteRayon(TEXT("vc.porte.rayon"), 200.f, TEXT("Portes : distance (cm) du milieu de la baie à laquelle « F  Ouvrir la porte » est proposé."));
static TAutoConsoleVariable<float> CVarPorteDuree(TEXT("vc.porte.duree"), 1.6f, TEXT("Portes : durée (s) de l'ouverture ou de la fermeture d'un vantail."));
static TAutoConsoleVariable<int32> CVarPorteMain(TEXT("vc.porte.main"), 1, TEXT("Portes : Camille porte la main à la poignée (1) ou non (0)."));
static TAutoConsoleVariable<float> CVarPorteRefermer(TEXT("vc.porte.refermer"), 20.f, TEXT("Portes : une porte fermée par défaut (Napoléon) qu'on a ouverte se referme seule au bout de ce délai (s, temps de jeu ; 0 : jamais), plus un tirage de 0 à vc.porte.refermer.alea ; la cathédrale et les portes ouvertes par défaut restent comme elles sont."));
static TAutoConsoleVariable<float> CVarPorteRefermerAlea(TEXT("vc.porte.refermer.alea"), 10.f, TEXT("Portes : part tirée (graine fixe) ajoutée au délai de vc.porte.refermer, s."));

namespace
{
	const TCHAR* MANNEQUIN = TEXT("/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin.SKM_UEFN_Mannequin");
	const TCHAR* A_ENTREE = TEXT("/Game/Characters/UEFN_Mannequin/Animations/Interactions/Bench/M_interaction_bench_into_F_Lfoot.M_interaction_bench_into_F_Lfoot");
	const TCHAR* A_BOUCLE = TEXT("/Game/Characters/UEFN_Mannequin/Animations/Interactions/Bench/M_interaction_bench_idle_loop.M_interaction_bench_idle_loop");
	const TCHAR* A_SORTIE = TEXT("/Game/Characters/UEFN_Mannequin/Animations/Interactions/Bench/M_interaction_bench_out_to_stand.M_interaction_bench_out_to_stand");
	// bassin du mannequin assis, en espace composant (racine verrouillée), mesuré sur les animations de banc (interactions.py anims)
	const FVector BASSIN_ASSIS(3.0, -12.5, 51.8);
	const float T_ASSIS = 3.7f;        // arrivée : fin du demi-tour, le bassin descend (recalage terminé)
	const float T_POSE = 4.3f;         // arrivée : assise
	const float T_DEBOUT = 2.6f;       // relevé : debout, pas terminé
	const float FONDU = 0.35f;         // s, mélange avec le motion matching

	float Lisse01(float X) { return FMath::SmoothStep(0.f, 1.f, FMath::Clamp(X, 0.f, 1.f)); }

	FTransform Racine(UAnimSequence* S, float T)
	{
		return S ? S->ExtractRootTrackTransform(FAnimExtractContext((double)FMath::Clamp(T, 0.f, S->GetPlayLength())), nullptr) : FTransform::Identity;
	}

	FString Json(const TSharedRef<FJsonObject>& O)
	{
		FString S;
		TSharedRef<TJsonWriter<>> Wr = TJsonWriterFactory<>::Create(&S);
		FJsonSerializer::Serialize(O, Wr);
		return S;
	}

	TArray<TSharedPtr<FJsonValue>> Vec(const FVector& V)
	{
		return { MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.X * 10) / 10), MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.Y * 10) / 10),
			MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V.Z * 10) / 10) };
	}

	UVCInteractionSousSysteme* SousSysteme(const UObject* Contexte)
	{
		UWorld* W = GEngine ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
		return W ? W->GetSubsystem<UVCInteractionSousSysteme>() : nullptr;
	}
}

// ------------------------------------------------------------------ acteur des touches

AVCInteractionTouches::AVCInteractionTouches()
{
	PrimaryActorTick.bCanEverTick = false;
	SetCanBeDamaged(false);
	bBlockInput = false;
	Siege = CreateDefaultSubobject<UBoxComponent>(TEXT("Siege"));
	RootComponent = Siege;
	Siege->SetMobility(EComponentMobility::Movable);
	Siege->SetBoxExtent(FVector(20.f, 24.f, 3.f));
	Siege->SetCollisionObjectType(ECC_WorldStatic);
	Siege->SetCollisionResponseToAllChannels(ECR_Ignore);
	Siege->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Siege->SetHiddenInGame(true);
	Siege->SetGenerateOverlapEvents(false);
}

void AVCInteractionTouches::Brancher(APlayerController* PC)
{
	if (!PC || Controleur.Get() == PC)
	{
		return;
	}
	if (APlayerController* Ancien = Controleur.Get())
	{
		DisableInput(Ancien);
	}
	Controleur = PC;
	EnableInput(PC);
	if (InputComponent)
	{
		// liaisons classiques, non consommées (E reste au dialogue, rien d'autre n'utilise F)
		for (const FKey& K : { EKeys::F, EKeys::Gamepad_FaceButton_Left })
		{
			FInputKeyBinding& B = InputComponent->BindKey(K, IE_Pressed, this, &AVCInteractionTouches::SurAction);
			B.bConsumeInput = false;
			B.bExecuteWhenPaused = false;
		}
		for (const FKey& K : { EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom })
		{
			FInputKeyBinding& B = InputComponent->BindKey(K, IE_Pressed, this, &AVCInteractionTouches::SurSaut);
			B.bConsumeInput = false;
			B.bExecuteWhenPaused = false;
		}
	}
}

void AVCInteractionTouches::SurSaut()
{
	if (UVCInteractionSousSysteme* S = GetWorld() ? GetWorld()->GetSubsystem<UVCInteractionSousSysteme>() : nullptr) S->Sauter();
}

void AVCInteractionTouches::SurAction()
{
	if (UWorld* W = GetWorld())
	{
		if (UVCInteractionSousSysteme* S = W->GetSubsystem<UVCInteractionSousSysteme>())
		{
			S->Action();
		}
	}
}

// ------------------------------------------------------------------ sous-système

bool UVCInteractionSousSysteme::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCInteractionSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCInteractionSousSysteme, STATGROUP_Tickables);
}

void UVCInteractionSousSysteme::Deinitialize()
{
	if (Invite.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Invite.ToSharedRef());
	}
	Invite.Reset();
	Super::Deinitialize();
}

void UVCInteractionSousSysteme::Brancher()
{
	UWorld* W = GetWorld();
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	if (!GI)
	{
		return;
	}
	if (UGameViewportClient* V = GI->GetGameViewportClient(); V && !Invite.IsValid())
	{
		TWeakObjectPtr<UVCInteractionSousSysteme> Moi(this);
		Invite = SNew(SBox)
			.HAlign(HAlign_Center)
			.VAlign(VAlign_Bottom)
			.Padding(FMargin(0.f, 0.f, 0.f, 170.f))
			.Visibility_Lambda([Moi]() { return (Moi.IsValid() && !Moi->TexteInvite().IsEmpty()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
			[
				SNew(STextBlock)
				.Text_Lambda([Moi]() { return Moi.IsValid() ? FText::FromString(Moi->TexteInvite()) : FText::GetEmpty(); })
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
				.ColorAndOpacity(FLinearColor(1.f, 0.97f, 0.85f))
				.ShadowOffset(FVector2D(1.5f, 1.5f))
				.ShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.85f))
			];
		V->AddViewportWidgetContent(Invite.ToSharedRef(), 30);
	}
	APlayerController* PC = GI->GetFirstLocalPlayerController(W);
	if (!PC)
	{
		return;
	}
	if (!Touches.IsValid() || Touches->GetWorld() != W)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Touches = W->SpawnActor<AVCInteractionTouches>(P);
	}
	if (Touches.IsValid())
	{
		Touches->Brancher(PC);
	}
}

bool UVCInteractionSousSysteme::TrouverCamille()
{
	ACharacter* C = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(GetWorld(), 0));
	if (C && C == Perso.Get() && Corps.IsValid() && MeshMM.IsValid())
	{
		return true;
	}
	Perso = C;
	Corps.Reset();
	Enfant.Reset();
	Robe.Reset();
	MeshInter.Reset();
	bPrerequis = false;
	if (!C)
	{
		return false;
	}
	MeshMM = C->GetMesh();
	TInlineComponentArray<UChildActorComponent*> Enfants(C);
	for (UChildActorComponent* E : Enfants)
	{
		AActor* F = E ? E->GetChildActor() : nullptr;
		if (!F) continue;
		TInlineComponentArray<UActorComponent*> Cs(F);
		for (UActorComponent* X : Cs)
		{
			if (!X) continue;
			if (X->GetFName() == FName(TEXT("Body")) && X->IsA<USkeletalMeshComponent>())
			{
				Corps = Cast<USkeletalMeshComponent>(X);
				Enfant = E;
			}
			else if (X->GetFName() == FName(TEXT("Robe")))
			{
				Robe = X;
			}
		}
	}
	if (!Corps.IsValid())
	{
		return false;
	}
	EnfantRel0 = Enfant->GetRelativeLocation();
	UE_LOG(LogVCInteraction, Log, TEXT("Camille trouvée ; robe : %s"), Robe.IsValid() ? *Robe->GetClass()->GetName() : TEXT("absente"));
	return true;
}

bool UVCInteractionSousSysteme::PrepareMeshInter()
{
	if (MeshInter.IsValid())
	{
		return true;
	}
	ACharacter* C = Perso.Get();
	if (!C || !MeshMM.IsValid())
	{
		return false;
	}
	if (!AnimEntree) AnimEntree = LoadObject<UAnimSequence>(nullptr, A_ENTREE);
	if (!AnimBoucle) AnimBoucle = LoadObject<UAnimSequence>(nullptr, A_BOUCLE);
	if (!AnimSortie) AnimSortie = LoadObject<UAnimSequence>(nullptr, A_SORTIE);
	USkeletalMesh* SKM = LoadObject<USkeletalMesh>(nullptr, MANNEQUIN);
	if (!AnimEntree || !AnimBoucle || !AnimSortie || !SKM)
	{
		DernierMot = TEXT("animations de banc absentes (interactions.py anims, docs/UNREAL.md)");
		UE_LOG(LogVCInteraction, Warning, TEXT("%s"), *DernierMot);
		return false;
	}
	USkeletalMeshComponent* M = NewObject<USkeletalMeshComponent>(C, TEXT("VC_MeshInteraction"));
	M->SetSkeletalMeshAsset(SKM);
	M->SetupAttachment(MeshMM.Get());
	M->SetRelativeTransform(FTransform::Identity);
	M->SetHiddenInGame(true);
	M->SetCastShadow(false);
	M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	M->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	M->bEnableUpdateRateOptimizations = false;
	M->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	M->RegisterComponent();
	C->AddInstanceComponent(M);
	MeshInter = M;
	if (Corps.IsValid())
	{
		Corps->AddTickPrerequisiteComponent(M);     // le corps de Camille copie la pose de l'image courante
	}
	UE_LOG(LogVCInteraction, Log, TEXT("mannequin des interactions créé"));
	return true;
}

void UVCInteractionSousSysteme::ChargerPoints()
{
	if (bPtsLus) return;
	bPtsLus = true;
	if (GetWorld()->GetMapName().Contains(TEXT("L_Bayou")) || GetWorld()->GetMapName().Contains(TEXT("L_GardenDistrict")) || GetWorld()->GetMapName().Contains(TEXT("L_RouteFleuve"))) return;          // les points du fichier sont ceux de la ville
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("interactions.json"));
	FString Texte;
	if (!FFileHelper::LoadFileToString(Texte, *F))
	{
		UE_LOG(LogVCInteraction, Warning, TEXT("pas de %s : aucune interaction (interactions.py points)"), *F);
		return;
	}
	TSharedPtr<FJsonObject> O;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O) || !O.IsValid()) return;
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!O->TryGetArrayField(TEXT("points"), L)) return;
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TSharedPtr<FJsonObject>& P = V->AsObject();
		const TArray<TSharedPtr<FJsonValue>>* Pos = nullptr;
		if (!P.IsValid() || !P->TryGetArrayField(TEXT("pos"), Pos) || Pos->Num() < 3) continue;
		FPoint X;
		const FString G = P->GetStringField(TEXT("genre"));
		X.Genre = G == TEXT("banc") ? EGenre::Banc : (G == TEXT("chaise") ? EGenre::Chaise : EGenre::Rambarde);
		X.Pos = FVector((*Pos)[0]->AsNumber(), (*Pos)[1]->AsNumber(), (*Pos)[2]->AsNumber());
		X.Lacet = (float)P->GetNumberField(TEXT("lacet"));
		double S = 45.0;
		P->TryGetNumberField(TEXT("siege"), S);
		X.Siege = (float)S;
		P->TryGetBoolField(TEXT("table"), X.bTable);
		Pts.Add(X);
	}
	PtsFixes = Pts.Num();
	UE_LOG(LogVCInteraction, Log, TEXT("%d points d'interaction lus"), Pts.Num());
}

void UVCInteractionSousSysteme::RecenserSalles(const TArray<FString>& Marques)
{
	if (Etat_ != EEtat::Libre) return;                 // les indices servent pendant une interaction
	TArray<FPoint> Neufs;
	for (const FString& M : Marques)
	{
		FString Nom, Reste;
		TArray<FString> V;
		if (!M.Split(TEXT("="), &Nom, &Reste) || Reste.ParseIntoArray(V, TEXT(",")) < 4) continue;
		FPoint& P = Neufs.AddDefaulted_GetRef();
		P.Pos = FVector(FCString::Atod(*V[0]), FCString::Atod(*V[1]), FCString::Atod(*V[2]));
		P.bSalle = true;
		if (Nom == TEXT("vc_siege") && V.Num() > 4)
		{
			P.Genre = EGenre::Chaise;
			P.Lacet = FCString::Atof(*V[3]);
			P.Siege = FCString::Atof(*V[4]);
		}
		else
		{
			P.Genre = EGenre::Lampe;
			P.Cle = FCString::Atoi(*V[3]);
			for (int32 I = PtsFixes; I < Pts.Num(); ++I) if (Pts[I].Genre == EGenre::Lampe && Pts[I].Cle == P.Cle) P.bEteinte = Pts[I].bEteinte;
		}
	}
	Pts.SetNum(PtsFixes);
	Pts.Append(Neufs);
	if (Proposee >= PtsFixes) { Proposee = INDEX_NONE; ProchainChoix = 0.0; }
}

/** VCCommerces éteint l'abat-jour et la lumière ; appel par réflexion, les deux greffons restent indépendants. */
void UVCInteractionSousSysteme::BasculerLampe(int32 I)
{
	static UClass* Classe = FindObject<UClass>(nullptr, TEXT("/Script/VCCommerces.VCCommercesSousSysteme"));
	UWorldSubsystem* S = Classe && GetWorld() ? GetWorld()->GetSubsystemBase(Classe) : nullptr;
	UFunction* Fn = S ? S->FindFunction(TEXT("BasculerLampe")) : nullptr;
	if (!Fn) return;
	struct { int32 Cle; bool R; } Parms = { Pts[I].Cle, false };
	S->ProcessEvent(Fn, &Parms);
	if (!Parms.R) return;
	Pts[I].bEteinte = !Pts[I].bEteinte;
	DernierMot = Pts[I].bEteinte ? TEXT("lampe éteinte") : TEXT("lampe allumée");
	Historique.Add(DernierMot);
}

void UVCInteractionSousSysteme::RecenserAssis()
{
	ProchainRecensement = Horloge + 4.0;
	Assis.Reset();
	TArray<FString> Marques;
	const FVector C = Perso.IsValid() ? Perso->GetActorLocation() : FVector::ZeroVector;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (!A || A == Perso.Get()) continue;
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(TEXT("vc_siege=")) || S.StartsWith(TEXT("vc_lampe="))) { Marques.Add(S); continue; }
			if (S.StartsWith(TEXT("vc_activite=")) && (S.EndsWith(TEXT("chaise")) || S.EndsWith(TEXT("table")) || S.EndsWith(TEXT("banc")) || S.EndsWith(TEXT("assis"))))
			{
				const FVector L = A->GetActorLocation();
				if (FVector::Dist2D(L, C) < 6000.0) Assis.Add(L);
				break;
			}
		}
	}
	RecenserSalles(Marques);
}

UVCInteractionSousSysteme::FPlan UVCInteractionSousSysteme::Planifier(int32 I)
{
	FPlan R;
	if (!Pts.IsValidIndex(I) || !Perso.IsValid() || !MeshMM.IsValid())
	{
		R.Raison = TEXT("point inconnu");
		return R;
	}
	const FPoint& P = Pts[I];
	UWorld* W = GetWorld();
	const FVector F = FRotator(0.f, P.Lacet, 0.f).Vector();
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCInteraction), true);
	Q.AddIgnoredActor(Perso.Get());
	if (Enfant.IsValid() && Enfant->GetChildActor()) Q.AddIgnoredActor(Enfant->GetChildActor());
	if (Touches.IsValid()) Q.AddIgnoredActor(Touches.Get());
	FCollisionObjectQueryParams O;
	O.AddObjectTypesToQuery(ECC_WorldStatic);
	O.AddObjectTypesToQuery(ECC_WorldDynamic);
	FHitResult H;
	if (P.bSalle)
	{
		const FVector C = Perso->GetActorLocation();
		if (W->LineTraceSingleByObjectType(H, C + FVector(0, 0, 55), P.Pos + FVector(0, 0, 145), O, Q))      // au-dessus des meubles : seuls les murs arrêtent
		{
			R.Raison = TEXT("derrière un mur");
			return R;
		}
	}
	if (P.Genre == EGenre::Lampe)
	{
		R.bOk = FVector::Dist2D(P.Pos, Perso->GetActorLocation()) < 130.0;
		if (!R.bOk) R.Raison = TEXT("trop loin");
		return R;
	}
	if (P.Genre == EGenre::Rambarde)
	{
		bool bTrouve = false;
		for (float Hh : { 106.f, 103.f, 100.f, 109.f, 96.f, 112.f, 90.f })
		{
			const FVector A = P.Pos + FVector(0, 0, Hh) - F * 20.0;
			if (W->LineTraceSingleByObjectType(H, A, P.Pos + FVector(0, 0, Hh) + F * 160.0, O, Q))
			{
				bTrouve = true;
				break;
			}
		}
		if (!bTrouve)
		{
			R.Raison = TEXT("rambarde introuvable");
			return R;
		}
		const FVector Face = H.ImpactPoint;
		float Haut = Face.Z;
		FHitResult H2;
		if (W->LineTraceSingleByObjectType(H2, Face + F * 3.0 + FVector(0, 0, 40), Face + F * 3.0 - FVector(0, 0, 30), O, Q))
		{
			Haut = H2.ImpactPoint.Z;
		}
		R.Lisse = FVector(Face.X + F.X * 3.0, Face.Y + F.Y * 3.0, Haut);
		R.Depart = R.Lisse - F * CVarRambarde.GetValueOnGameThread();
		R.Depart.Z = P.Pos.Z;
		R.LacetDepart = P.Lacet;
		if (Haut - P.Pos.Z < 80.f || Haut - P.Pos.Z > 125.f)
		{
			R.Raison = FString::Printf(TEXT("lisse à %.0f cm du sol"), Haut - P.Pos.Z);
			return R;
		}
		R.bOk = true;
		return R;
	}
	// siège (banc ou chaise)
	// banc : la place est sur la ligne du dossier (origine du module `bench`, assise de 0 à 50 cm devant) ; chaise : au milieu de l'assise
	const FVector B = P.Genre == EGenre::Banc ? P.Pos + F * CVarBanc.GetValueOnGameThread() : P.Pos - F * CVarRecul.GetValueOnGameThread();
	for (const FVector& A : Assis)
	{
		if (FVector::Dist2D(A, B) < 45.0 && FMath::Abs(A.Z - P.Pos.Z) < 200.0)
		{
			R.Raison = TEXT("occupe");
			return R;
		}
	}
	float Dessus = P.Pos.Z + P.Siege;
	if (W->LineTraceSingleByObjectType(H, B + FVector(0, 0, P.Siege + 60.f), B + FVector(0, 0, P.Siege - 25.f), O, Q))
	{
		if (H.ImpactPoint.Z > P.Pos.Z + 25.0 && H.ImpactPoint.Z < P.Pos.Z + 65.0) Dessus = H.ImpactPoint.Z;
	}
	const float Avant = P.bSalle ? 62.f : 32.f;               // dans les salles, le meuble a une collision en boîte et un canapé est profond : on part de son bord avant
	for (float Hh : { 35.f, 95.f })
	{
		if (W->LineTraceSingleByObjectType(H, B + F * Avant + FVector(0, 0, Hh), B + F * 130.0 + FVector(0, 0, Hh), O, Q))
		{
			R.Raison = FString::Printf(TEXT("encombre (%s à %.0f cm)"), H.GetActor() ? *H.GetActor()->GetName() : TEXT("?"), H.Distance + Avant);
			return R;
		}
	}
	R.Bassin = FVector(B.X, B.Y, Dessus);
	const FRotator Rel = MeshMM->GetRelativeRotation();
	const FQuat Qf(FRotator(0.f, P.Lacet + Rel.Yaw, 0.f));
	FVector LocFin = B - Qf.RotateVector(FVector(BASSIN_ASSIS.X, BASSIN_ASSIS.Y, 0.0));
	LocFin.Z = MeshMM->GetComponentLocation().Z;
	if (!PrepareMeshInter())
	{
		R.Raison = DernierMot;
		return R;
	}
	const FTransform CompFin(Qf, LocFin);
	R.W = Racine(AnimEntree, AnimEntree->GetPlayLength()).Inverse() * CompFin;
	const FTransform C0 = Racine(AnimEntree, CVarDepart.GetValueOnGameThread()) * R.W;
	R.Depart = C0.GetLocation();
	R.Depart.Z = P.Pos.Z;
	R.LacetDepart = FRotator::NormalizeAxis(C0.Rotator().Yaw - Rel.Yaw);
	// la place de départ doit être libre aussi (pas de mur ni d'objet entre elle et le siège)
	if (W->LineTraceSingleByObjectType(H, R.Depart + FVector(0, 0, 60), B + F * Avant + FVector(0, 0, 60), O, Q))
	{
		R.Raison = TEXT("encombre (approche)");
		return R;
	}
	R.bOk = true;
	return R;
}

int32 UVCInteractionSousSysteme::Proche(FPlan* Sortie)
{
	if (!Perso.IsValid()) return INDEX_NONE;
	const FVector C = Perso->GetActorLocation();
	const FVector Av = Perso->GetActorForwardVector();
	const float Rayon = CVarRayon.GetValueOnGameThread();
	int32 Meilleur = INDEX_NONE;
	float MeilleurD = TNumericLimits<float>::Max();
	for (int32 I = 0; I < Pts.Num(); ++I)
	{
		const FPoint& P = Pts[I];
		const float D = FVector::Dist2D(P.Pos, C);
		if (D > Rayon || FMath::Abs(P.Pos.Z - (C.Z - 90.f)) > 150.f || D >= MeilleurD) continue;
		const FVector V = (P.Pos - C).GetSafeNormal2D();
		if (D > 120.f && FVector::DotProduct(V, Av) < -0.3f) continue;     // derrière elle
		FPlan Pl = Planifier(I);
		if (!Pl.bOk) continue;
		Meilleur = I;
		MeilleurD = D;
		if (Sortie) *Sortie = Pl;
	}
	return Meilleur;
}

bool UVCInteractionSousSysteme::Lancer(int32 I, const FPlan& P)
{
	if (!P.bOk || !Pts.IsValidIndex(I)) return false;
	Cible = I;
	Plan = P;
	TEtat = 0.0;
	Etape = 0;
	bArreterSortie = false;
	const FVector C = Perso->GetActorLocation();
	const FVector F = FRotator(0.f, Pts[I].Lacet, 0.f).Vector();
	if (Pts[I].Genre == EGenre::Rambarde)
	{
		Etat_ = EEtat::AccApproche;
		Etape = 1;
	}
	else
	{
		// elle doit arriver de face, dans l'axe du siège : d'abord un point 1 m plus loin sur cet axe si elle vient de côté ou de derrière
		const FVector V = (C - Plan.Depart);
		const float Long = FVector::DotProduct(V, F);
		const float Lat = FVector::DistXY(V, F * Long);
		Etape = (Long < 40.f || Lat > Long * 0.6f) ? 0 : 1;
		Etat_ = EEtat::Approche;
	}
	DernierMot = FString::Printf(TEXT("vers le point %d"), I);
	Historique.Add(DernierMot);
	UE_LOG(LogVCInteraction, Log, TEXT("interaction %d (%s) : départ %s"), I, Pts[I].Genre == EGenre::Rambarde ? TEXT("rambarde") : TEXT("siège"), *Plan.Depart.ToString());
	return true;
}

bool UVCInteractionSousSysteme::ToucheMarche() const
{
	APlayerController* PC = Touches.IsValid() ? Touches->GetControleur() : nullptr;
	if (!PC) return false;
	for (const FKey& K : { EKeys::W, EKeys::Z, EKeys::A, EKeys::Q, EKeys::S, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right })
	{
		if (PC->IsInputKeyDown(K)) return true;
	}
	return FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX)) > 0.35f || FMath::Abs(PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY)) > 0.35f;
}

bool UVCInteractionSousSysteme::EnConversation() const
{
	static UClass* Classe = nullptr;
	static bool bCherche = false;
	if (!bCherche)
	{
		bCherche = true;
		Classe = FindObject<UClass>(nullptr, TEXT("/Script/VCDialogue.VCDialogueSousSysteme"));
	}
	UWorld* W = GetWorld();
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	if (Classe && GI)
	{
		if (UGameInstanceSubsystem* S = GI->GetSubsystemBase(Classe))
		{
			if (UFunction* Fn = S->FindFunction(TEXT("EstOuverte")))
			{
				struct { bool R = false; } Parms;
				S->ProcessEvent(Fn, &Parms);
				if (Parms.R) return true;
			}
		}
	}
	return false;
}

FTransform UVCInteractionSousSysteme::Ideal(UAnimSequence* S, float T) const
{
	return Racine(S, T) * Plan.W;
}

void UVCInteractionSousSysteme::Poser(const FTransform& CompMonde)
{
	ACharacter* C = Perso.Get();
	if (!C || !MeshMM.IsValid()) return;
	const FTransform A = MeshMM->GetRelativeTransform().Inverse() * CompMonde;
	FVector L = A.GetLocation();
	L.Z = bMobile ? MobileZ : C->GetActorLocation().Z;
	C->SetActorLocationAndRotation(L, FRotator(0.f, A.Rotator().Yaw, 0.f), false, nullptr, ETeleportType::None);
}

bool UVCInteractionSousSysteme::SiegeMobile(const FVector& Assise, float Lacet, float Plancher)
{
	if (!TrouverCamille() || !PrepareMeshInter()) return false;
	ACharacter* C = Perso.Get();
	const FRotator Rel = MeshMM->GetRelativeRotation();
	const FQuat Qf(FRotator(0.f, Lacet + Rel.Yaw, 0.f));
	FVector Fin = Assise - Qf.RotateVector(FVector(BASSIN_ASSIS.X, BASSIN_ASSIS.Y, 0.0));
	Fin.Z = Plancher;
	Plan.W = Racine(AnimEntree, AnimEntree->GetPlayLength()).Inverse() * FTransform(Qf, Fin);
	Plan.Bassin = Assise;
	MobileZ = Plancher - MeshMM->GetRelativeLocation().Z;
	if (!bMobile)
	{
		bMobile = true;
		Cible = Proposee = BaieProposee = INDEX_NONE;
		bArreterSortie = false;
		if (UCharacterMovementComponent* Cm = C->GetCharacterMovement()) { Cm->StopMovementImmediately(); Cm->DisableMovement(); }
		MeshInter->PlayAnimation(AnimBoucle, true);
		if (UAnimInstance* AI = MeshInter->GetAnimInstance()) AI->SetRootMotionMode(ERootMotionMode::IgnoreRootMotion);
		OffZAssis = Assise.Z + CVarBassin.GetValueOnGameThread() - (Plancher + BASSIN_ASSIS.Z * RapportJambes);
		bOffZMesure = false;
		Alpha = AlphaVise = 1.f;
		Etat_ = EEtat::Assise;
		TEtat = 0.0;
		DernierMot = TEXT("assise dans la barque");
		Historique.Add(DernierMot);
	}
	Poser(Ideal(AnimBoucle, MeshInter->GetPosition()));
	return true;
}

void UVCInteractionSousSysteme::QuitterSiege()
{
	if (!bMobile) return;
	bMobile = false;
	Finir(TEXT("quitte la barque"));
}

void UVCInteractionSousSysteme::RobeEnvironnement(bool bOui)
{
	if (bOui && CVarRobe.GetValueOnGameThread() == 0) bOui = false;
	if (UActorComponent* R = Robe.Get())
	{
		if (UFunction* Fn = R->FindFunction(TEXT("SetCollideWithEnvironment")))
		{
			struct { bool b; } Parms{ bOui };
			R->ProcessEvent(Fn, &Parms);
		}
	}
	if (AVCInteractionTouches* T = Touches.Get())
	{
		if (bOui && Pts.IsValidIndex(Cible))
		{
			const FVector F = FRotator(0.f, Pts[Cible].Lacet, 0.f).Vector();
			T->SetActorLocationAndRotation(Plan.Bassin + F * 6.0 - FVector(0, 0, 3), FRotator(0.f, Pts[Cible].Lacet, 0.f));
			T->Siege->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		}
		else
		{
			T->Siege->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
	}
}

void UVCInteractionSousSysteme::Finir(const TCHAR* Pourquoi)
{
	if (ACharacter* C = Perso.Get())
	{
		if (UCharacterMovementComponent* M = C->GetCharacterMovement(); M && M->MovementMode == MOVE_None)
		{
			M->SetMovementMode(MOVE_Walking);
		}
		if (FBoolProperty* Lent = FindFProperty<FBoolProperty>(C->GetClass(), TEXT("bLent")))
		{
			Lent->SetPropertyValue_InContainer(C, false);
		}
	}
	RobeEnvironnement(false);
	AlphaVise = 0.f;
	AccVise = 0.f;
	Etat_ = (Alpha > 0.f || AccAlpha > 0.f) ? EEtat::Retour : EEtat::Libre;
	DernierMot = Pourquoi;
	Historique.Add(DernierMot);
	UE_LOG(LogVCInteraction, Log, TEXT("fin : %s"), Pourquoi);
}

TFunction<bool(UWorld*)>& UVCInteractionSousSysteme::PriseExterne() { static TFunction<bool(UWorld*)> F; return F; }
TFunction<bool(UWorld*)>& UVCInteractionSousSysteme::RetientExterne() { static TFunction<bool(UWorld*)> F; return F; }
TFunction<FString(UWorld*)>& UVCInteractionSousSysteme::InviteExterne() { static TFunction<FString(UWorld*)> F; return F; }

void UVCInteractionSousSysteme::Action()
{
	if (PriseExterne() && PriseExterne()(GetWorld())) return;
	if (CVarInter.GetValueOnGameThread() == 0 || !TrouverCamille()) return;
	// une rencontre proposée ou en cours a la priorité sur les bancs et les portes
	if (UVCRencontres* R = GetWorld()->GetSubsystem<UVCRencontres>(); R && R->Touche()) return;
	ChargerPoints();
	switch (Etat_)
	{
	case EEtat::Libre:
	{
		if (EnConversation()) return;
		ChargerPortes();
		if (Baies.IsValidIndex(BaieProposee) && !Pts.IsValidIndex(Proposee))
		{
			Basculer(BaieProposee, true);
			break;
		}
		FPlan P;
		const int32 I = Proche(&P);
		if (I != INDEX_NONE && Pts[I].Genre == EGenre::Lampe) BasculerLampe(I);
		else if (I != INDEX_NONE) Lancer(I, P);
		break;
	}
	case EEtat::Approche:
	case EEtat::AccApproche:
	case EEtat::AccTourne:
		Finir(TEXT("approche annulée (F)"));
		break;
	case EEtat::Entree:
		bArreterSortie = true;       // se relève dès qu'elle est assise
		break;
	case EEtat::Assise:
		if (bMobile) break;          // la barque décide elle-même (VCBayou)
		Etat_ = EEtat::Sortie;
		TEtat = 0.0;
		break;
	case EEtat::AccEntree:
	case EEtat::Accoudee:
		Etat_ = EEtat::AccSortie;
		AccVise = 0.f;
		TEtat = 0.0;
		break;
	default:
		break;
	}
}

FString UVCInteractionSousSysteme::TexteInvite() const
{
	if (InviteExterne()) { const FString I = InviteExterne()(GetWorld()); if (!I.IsEmpty()) return I; }
	if (RetientExterne() && RetientExterne()(GetWorld())) return FString();
	if (const UVCRencontres* R = GetWorld() ? GetWorld()->GetSubsystem<UVCRencontres>() : nullptr; R && R->Retient()) return FString();
	switch (Etat_)
	{
	case EEtat::Libre:
		if (Baies.IsValidIndex(BaieProposee) && !Pts.IsValidIndex(Proposee))
		{
			return Baies[BaieProposee].Vise > 0.5f ? TEXT("F  Fermer la porte") : TEXT("F  Ouvrir la porte");
		}
		if (Pts.IsValidIndex(Proposee))
		{
			switch (Pts[Proposee].Genre)
			{
			case EGenre::Banc: return TEXT("F  S'asseoir sur le banc");
			case EGenre::Chaise: return TEXT("F  S'asseoir");
			case EGenre::Lampe: return Pts[Proposee].bEteinte ? TEXT("F  Allumer la lampe") : TEXT("F  Éteindre la lampe");
			default: return TEXT("F  S'accouder à la rambarde");
			}
		}
		return FString();
	case EEtat::Assise: return bMobile ? FString() : FString(TEXT("F  Se lever"));
	case EEtat::Accoudee: return TEXT("F  Se redresser");
	default: return FString();
	}
}

void UVCInteractionSousSysteme::Tick(float DeltaTime)
{
	UWorld* W = GetWorld();
	if (!W || !W->IsGameWorld()) return;
	const float Dt = FMath::Clamp(DeltaTime, 0.f, 0.25f);
	Horloge += Dt;
	TEtat += Dt;
	Brancher();
	if (!TrouverCamille()) return;
	ChargerPoints();
	if (CVarInter.GetValueOnGameThread() == 0 && Etat_ != EEtat::Libre && Etat_ != EEtat::Retour)
	{
		Finir(TEXT("vc.interaction 0"));
	}
	if (Horloge >= ProchainRecensement) RecenserAssis();
	ACharacter* C = Perso.Get();
	UCharacterMovementComponent* Cm = C->GetCharacterMovement();
	const bool bConv = EnConversation();

	ChargerPortes();
	if (Horloge >= ProchaineRecherche) TrouverVantaux();
	TickPortes(Dt);
	TickMain(Dt);
	GuetterChute(Dt);
	TickBroussaille(Dt);

	switch (Etat_)
	{
	case EEtat::Libre:
		if (Horloge >= ProchainChoix)
		{
			ProchainChoix = Horloge + 0.25;
			const bool bActif = CVarInter.GetValueOnGameThread() != 0 && !bConv;
			Proposee = bActif ? Proche(&PlanPropose) : INDEX_NONE;
			DistPoint = Pts.IsValidIndex(Proposee) ? FVector::Dist2D(Pts[Proposee].Pos, C->GetActorLocation()) : 0.f;
			BaieProposee = bActif ? BaieProche(&DistBaie) : INDEX_NONE;
			if (Baies.IsValidIndex(BaieProposee) && Pts.IsValidIndex(Proposee))
			{
				if (DistBaie <= DistPoint) Proposee = INDEX_NONE;          // la plus proche des deux
				else BaieProposee = INDEX_NONE;
			}
		}
		break;
	case EEtat::Approche:
	case EEtat::AccApproche:
	{
		if (bConv) { Finir(TEXT("conversation")); break; }
		if (TEtat > 0.4 && ToucheMarche()) { Finir(TEXT("approche annulée (marche)")); break; }
		const FVector F = FRotator(0.f, Pts[Cible].Lacet, 0.f).Vector();
		const bool bSiege = Etat_ == EEtat::Approche;
		const FVector Vise = Etape == 0 ? Plan.Depart + F * 110.0 : Plan.Depart;
		const FVector L = C->GetActorLocation();
		const FVector2D V(Vise.X - L.X, Vise.Y - L.Y);
		const float D = V.Size();
		const float Vit = Cm ? Cm->Velocity.Size2D() : 0.f;
		FBoolProperty* Lent = FindFProperty<FBoolProperty>(C->GetClass(), TEXT("bLent"));
		// arrivée : à 18 cm (siège : sans s'arrêter, l'animation reprend la marche) ou une fois dépassé le point sur l'axe
		const float Seuil = bSiege ? (Etape == 0 ? 35.f : 18.f) : 10.f;
		const bool bDepasse = bSiege && Etape == 1 && FVector::DotProduct(FVector(L.X - Plan.Depart.X, L.Y - Plan.Depart.Y, 0), F) < 0.f && D < 40.f;
		if (D > Seuil && !bDepasse)
		{
			const FVector2D Dir = V / FMath::Max(D, 1.f);
			C->AddMovementInput(FVector(Dir.X, Dir.Y, 0.f), bSiege ? 1.f : FMath::Clamp(D / 60.f, 0.35f, 1.f));
			if (Lent) Lent->SetPropertyValue_InContainer(C, D < 220.f);
			if (TEtat > 3.0 && Vit < 5.f && D > 60.f) { Finir(TEXT("approche bloquée")); break; }
			if (TEtat > 20.0) { Finir(TEXT("approche trop longue")); break; }
			break;
		}
		if (Etape == 0) { Etape = 1; break; }
		if (Lent) Lent->SetPropertyValue_InContainer(C, false);
		if (bSiege)
		{
			// début de l'animation d'arrivée (fin de la marche, demi-tour, s'asseoir) ; recalage sur le siège pendant le demi-tour
			if (!PrepareMeshInter()) { Finir(TEXT("pas de mannequin")); break; }
			if (Cm) { Cm->StopMovementImmediately(); Cm->DisableMovement(); }
			const float T0 = CVarDepart.GetValueOnGameThread();
			MeshInter->PlayAnimation(AnimEntree, false);
			MeshInter->SetPosition(T0, false);
			if (UAnimInstance* AI = MeshInter->GetAnimInstance()) AI->SetRootMotionMode(ERootMotionMode::IgnoreRootMotion);
			const FTransform I0 = MeshMM->GetRelativeTransform().Inverse() * Ideal(AnimEntree, T0);
			const FVector A = C->GetActorLocation();
			Ecart = FVector2D(A.X - I0.GetLocation().X, A.Y - I0.GetLocation().Y);
			EcartLacet = FRotator::NormalizeAxis(C->GetActorRotation().Yaw - I0.Rotator().Yaw);
			// hauteur du bassin assis prévue d'après le rapport des jambes de Camille et du mannequin (affinée une fois assise)
			const float Zc = MeshMM->GetComponentLocation().Z;
			const float Hc = Corps->GetBoneLocation(TEXT("pelvis")).Z - Zc;
			const float Hm = MeshMM->GetBoneLocation(TEXT("pelvis")).Z - Zc;
			if (Hc > 50.f && Hm > 50.f) RapportJambes = FMath::Clamp(Hc / Hm, 0.8f, 1.1f);
			OffZAssis = (Plan.Bassin.Z + CVarBassin.GetValueOnGameThread()) - (Zc + BASSIN_ASSIS.Z * RapportJambes);
			bOffZMesure = false;
			AlphaVise = 1.f;
			RobeEnvironnement(true);
			Etat_ = EEtat::Entree;
			TEtat = 0.0;
			DernierMot = FString::Printf(TEXT("arrivée : écart %.0f cm, %.0f degrés"), Ecart.Size(), EcartLacet);
			Historique.Add(DernierMot);
		}
		else
		{
			Etat_ = EEtat::AccTourne;
			TEtat = 0.0;
		}
		break;
	}
	case EEtat::AccTourne:
	{
		if (bConv) { Finir(TEXT("conversation")); break; }
		FRotator R = C->GetActorRotation();
		const float Err = FMath::FindDeltaAngleDegrees(R.Yaw, Plan.LacetDepart);
		if (FMath::Abs(Err) > 3.f && TEtat < 3.0)
		{
			R.Yaw = FMath::FixedTurn(R.Yaw, Plan.LacetDepart, FMath::Clamp(FMath::Abs(Err) * 2.5f, 40.f, 150.f) * Dt);
			C->SetActorRotation(FRotator(0.f, R.Yaw, 0.f));
			break;
		}
		if (Cm) { Cm->StopMovementImmediately(); Cm->DisableMovement(); }
		Penche = 8.f;
		SignePenche = 0;
		AccVise = 1.f;
		Etat_ = EEtat::AccEntree;
		TEtat = 0.0;
		break;
	}
	case EEtat::Entree:
	case EEtat::Assise:
	case EEtat::Sortie:
		TickAssise(Dt);
		if (bConv && Etat_ == EEtat::Assise) { Etat_ = EEtat::Sortie; TEtat = 0.0; }
		break;
	case EEtat::AccEntree:
	case EEtat::Accoudee:
	case EEtat::AccSortie:
		if (bConv && Etat_ != EEtat::AccSortie) { Etat_ = EEtat::AccSortie; AccVise = 0.f; TEtat = 0.0; }
		TickAccoude(Dt);
		break;
	case EEtat::Vol:
		TickVol(Dt);
		break;
	case EEtat::Geste:
		break;                              // conduit par VCRencontres
	case EEtat::Retour:
		if (Alpha <= 0.f && AccAlpha <= 0.f)
		{
			if (MeshInter.IsValid()) MeshInter->Stop();
			Etat_ = EEtat::Libre;
			Cible = INDEX_NONE;
		}
		break;
	}
	// mélanges
	Alpha = FMath::FInterpConstantTo(Alpha, AlphaVise, Dt, 1.f / Fondu);
	if (Alpha <= 0.f && AlphaVise <= 0.f) Fondu = FONDU;
	AccAlpha = FMath::FInterpConstantTo(AccAlpha, AccVise, Dt, 1.f / 0.8f);
	if (Etat_ == EEtat::Libre || Etat_ == EEtat::Retour)
	{
		OffZ = FMath::FInterpConstantTo(OffZ, 0.f, Dt, 60.f);
	}
	if (Enfant.IsValid())
	{
		const FVector Rel = EnfantRel0 + FVector(0, 0, OffZ);
		if (!Enfant->GetRelativeLocation().Equals(Rel, 0.01)) Enfant->SetRelativeLocation(Rel);
	}
	EcrireAbp();
}

void UVCInteractionSousSysteme::TickAssise(float Dt)
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* M = MeshInter.Get();
	if (!C || !M) { Finir(TEXT("mannequin perdu")); return; }
	const float T = M->GetPosition();
	if (Etat_ == EEtat::Entree)
	{
		const float T0 = CVarDepart.GetValueOnGameThread();
		const float S = Lisse01((T - T0) / FMath::Max(T_ASSIS - T0, 0.1f));
		FTransform Ci = Ideal(AnimEntree, T);
		// recalage (capsule réelle -> place prévue) : l'écart du début disparaît pendant la fin de la marche et le demi-tour
		const FVector Ex = FVector(Ecart.X, Ecart.Y, 0.0) * (1.f - S);
		Ci.SetLocation(Ci.GetLocation() + Ex);
		Ci.SetRotation(FQuat(FRotator(0.f, EcartLacet * (1.f - S), 0.f)) * Ci.GetRotation());
		Poser(Ci);
		OffZ = OffZAssis * Lisse01((T - 3.2f) / 1.0f);
		const bool bFini = !M->IsPlaying() || T >= AnimEntree->GetPlayLength() - 0.04f;
		if (T > T_POSE && (bArreterSortie || ToucheMarche()))
		{
			Etat_ = EEtat::Sortie;
			TEtat = 0.0;
			return;
		}
		if (bFini)
		{
			M->PlayAnimation(AnimBoucle, true);
			if (UAnimInstance* AI = M->GetAnimInstance()) AI->SetRootMotionMode(ERootMotionMode::IgnoreRootMotion);
			Etat_ = EEtat::Assise;
			TEtat = 0.0;
			DernierMot = TEXT("assise");
			Historique.Add(DernierMot);
		}
		return;
	}
	if (Etat_ == EEtat::Assise)
	{
		Poser(Ideal(AnimBoucle, T));
		// bassin posé sur l'assise : mesuré sur le corps de Camille, rattrapé lentement (respiration de la boucle incluse)
		const float Brut = Corps->GetBoneLocation(TEXT("pelvis")).Z - OffZ;
		const float Voulu = Plan.Bassin.Z + CVarBassin.GetValueOnGameThread() - Brut;
		OffZAssis = bOffZMesure ? FMath::FInterpTo(OffZAssis, Voulu, Dt, 1.5f) : Voulu;
		bOffZMesure = true;
		OffZ = OffZAssis;
		if (!bMobile && ((TEtat > 0.6 && ToucheMarche()) || bArreterSortie))
		{
			Etat_ = EEtat::Sortie;
			TEtat = 0.0;
		}
		return;
	}
	// Sortie : se relever
	if (TEtat <= Dt + 1e-3)
	{
		M->PlayAnimation(AnimSortie, false);
		if (UAnimInstance* AI = M->GetAnimInstance()) AI->SetRootMotionMode(ERootMotionMode::IgnoreRootMotion);
		bArreterSortie = false;
		DernierMot = TEXT("se lève");
		Historique.Add(DernierMot);
		return;
	}
	Poser(Ideal(AnimSortie, T));
	OffZ = OffZAssis * (1.f - Lisse01((T - 0.5f) / 1.0f));
	if (T > 1.7f) RobeEnvironnement(false);
	if (T >= T_DEBOUT || (T > 1.9f && ToucheMarche()) || !M->IsPlaying())
	{
		if (UCharacterMovementComponent* Cm = C->GetCharacterMovement()) Cm->SetMovementMode(MOVE_Walking);
		AlphaVise = 0.f;
		Etat_ = EEtat::Retour;
		TEtat = 0.0;
		DernierMot = TEXT("debout");
		Historique.Add(DernierMot);
	}
}

void UVCInteractionSousSysteme::TickAccoude(float Dt)
{
	ACharacter* C = Perso.Get();
	USkeletalMeshComponent* B = Corps.Get();
	if (!C || !B || !Pts.IsValidIndex(Cible)) { Finir(TEXT("Camille perdue")); return; }
	const FVector F = FRotator(0.f, Pts[Cible].Lacet, 0.f).Vector();
	const FVector T = FRotator(0.f, Pts[Cible].Lacet + 90.f, 0.f).Vector();      // droite de Camille
	const FVector Z(0, 0, 1);
	float Err = 0.f;
	auto Bras = [&](const TCHAR* Cote, float Signe, FVector& Main, FVector& Coude, FRotator& Poignet)
	{
		const FName Ep(*FString::Printf(TEXT("upperarm_%s"), Cote));
		const FName Co(*FString::Printf(TEXT("lowerarm_%s"), Cote));
		const FName Ma(*FString::Printf(TEXT("hand_%s"), Cote));
		const FVector S = B->GetBoneLocation(Ep);
		const float Lu = FVector::Dist(S, B->GetBoneLocation(Co));
		const float Lf = FVector::Dist(B->GetBoneLocation(Co), B->GetBoneLocation(Ma));
		const float Lat = FVector::DotProduct(S - Plan.Lisse, T) + Signe * 3.f;
		const FVector E = Plan.Lisse + T * Lat + Z * 4.f;                                       // coude posé sur la lisse
		const FVector Dir = (F * FMath::Cos(FMath::DegreesToRadians(35.f)) - T * Signe * FMath::Sin(FMath::DegreesToRadians(35.f))).GetSafeNormal();
		Main = E + Dir * Lf + Z * 1.5f;                                                         // avant-bras vers l'avant et vers le milieu
		Coude = E - Z * 6.f + T * Signe * 6.f - F * 4.f;
		Err += (FVector::Dist(S, E) - Lu) * 0.5f;
		const int32 Ib = B->GetBoneIndex(Ma);
		if (Ib != INDEX_NONE && B->GetSkinnedAsset())
		{
			Poignet = B->GetSkinnedAsset()->GetRefSkeleton().GetRefBonePose()[Ib].Rotator();     // poignet droit : rotation locale de référence
		}
	};
	Bras(TEXT("l"), -1.f, AccMainG, AccCoudeG, PoignetG);
	Bras(TEXT("r"), 1.f, AccMainD, AccCoudeD, PoignetD);
	MesureBras = Err;
	// la tête doit avancer quand elle se penche : sinon le sens de la rotation du buste est inversé (repère de l'os)
	const float TeteAv = FVector::DotProduct(B->GetBoneLocation(TEXT("head")) - C->GetActorLocation(), F);
	static float TeteAv0 = 0.f;
	if (SignePenche == 0)
	{
		SignePenche = 1;
		TeteAv0 = TeteAv;
	}
	else if (FMath::Abs(SignePenche) == 1 && AccAlpha > 0.6f && Penche > 10.f)
	{
		if (TeteAv < TeteAv0 - 1.f)
		{
			SignePenche = -SignePenche * 2;          // inversé une fois pour toutes (x 2 : décidé)
			UE_LOG(LogVCInteraction, Log, TEXT("accoudoir : sens du buste inversé"));
		}
		else if (TeteAv > TeteAv0 + 3.f)
		{
			SignePenche *= 2;                        // décidé
		}
	}
	if (AccAlpha > 0.5f && Etat_ != EEtat::AccSortie)
	{
		Penche = FMath::Clamp(Penche + FMath::Clamp(Err * 1.6f, -30.f, 30.f) * Dt, 0.f, 40.f);
	}
	const float Sg = SignePenche >= 0 ? 1.f : -1.f;
	const float A = FMath::DegreesToRadians(Penche * Lisse01(AccAlpha)) * Sg;
	// espace composant de Camille : avant = +Y, rotation autour de X ; une rotation négative fait descendre l'avant
	AccBuste1 = FQuat(FVector(1, 0, 0), -A * 0.55f);
	AccBuste2 = FQuat(FVector(1, 0, 0), -A * 0.45f);
	if (Etat_ == EEtat::AccEntree && AccAlpha >= 1.f)
	{
		Etat_ = EEtat::Accoudee;
		TEtat = 0.0;
		DernierMot = TEXT("accoudée");
		Historique.Add(DernierMot);
	}
	else if (Etat_ == EEtat::Accoudee && TEtat > 0.6 && ToucheMarche())
	{
		Etat_ = EEtat::AccSortie;
		AccVise = 0.f;
		TEtat = 0.0;
	}
	else if (Etat_ == EEtat::AccSortie && AccAlpha <= 0.f)
	{
		if (UCharacterMovementComponent* Cm = C->GetCharacterMovement()) Cm->SetMovementMode(MOVE_Walking);
		Etat_ = EEtat::Libre;
		Cible = INDEX_NONE;
		DernierMot = TEXT("redressée");
		Historique.Add(DernierMot);
	}
}

void UVCInteractionSousSysteme::EcrireAbp()
{
	USkeletalMeshComponent* B = Corps.Get();
	UAnimInstance* A = B ? B->GetAnimInstance() : nullptr;
	if (!A) return;
	UClass* K = A->GetClass();
	static bool bAverti = false;
	FDoubleProperty* PAlpha = FindFProperty<FDoubleProperty>(K, TEXT("InterAlpha"));
	FObjectProperty* PSource = FindFProperty<FObjectProperty>(K, TEXT("SourceInter"));
	if (!PAlpha || !PSource)
	{
		if (!bAverti)
		{
			bAverti = true;
			UE_LOG(LogVCInteraction, Warning, TEXT("%s n'a pas les variables des interactions (unreal/scripts/interactions.py abp) : rien n'est joué"), *K->GetName());
		}
		return;
	}
	if (MeshInter.IsValid() && PSource->GetObjectPropertyValue_InContainer(A) != MeshInter.Get())
	{
		PSource->SetObjectPropertyValue_InContainer(A, MeshInter.Get());
	}
	PAlpha->SetPropertyValue_InContainer(A, Lisse01(Alpha));
	if (BrasPoids > 0.001f)
	{
		AccMainG = BrasG; AccMainD = BrasD; AccCoudeG = BrasCoudeG; AccCoudeD = BrasCoudeD; PoignetG = BrasPg; PoignetD = BrasPd;
		AccBuste1 = AccBuste2 = FQuat::Identity;
	}
	if (FDoubleProperty* P = FindFProperty<FDoubleProperty>(K, TEXT("AccAlpha"))) P->SetPropertyValue_InContainer(A, FMath::Max(FMath::Max3(Lisse01(AccAlpha), Lisse01(MainAlpha), BrAlpha), BrasPoids));
	auto V = [&](const TCHAR* N, const FVector& X)
	{
		if (FStructProperty* P = FindFProperty<FStructProperty>(K, N); P && P->Struct == TBaseStructure<FVector>::Get()) *P->ContainerPtrToValuePtr<FVector>(A) = X;
	};
	auto R = [&](const TCHAR* N, const FRotator& X)
	{
		if (FStructProperty* P = FindFProperty<FStructProperty>(K, N); P && P->Struct == TBaseStructure<FRotator>::Get()) *P->ContainerPtrToValuePtr<FRotator>(A) = X;
	};
	V(TEXT("AccMainG"), AccMainG);
	V(TEXT("AccMainD"), AccMainD);
	V(TEXT("AccCoudeG"), AccCoudeG);
	V(TEXT("AccCoudeD"), AccCoudeD);
	R(TEXT("AccBuste1"), AccBuste1.Rotator());
	R(TEXT("AccBuste2"), AccBuste2.Rotator());
	R(TEXT("AccPoignetG"), PoignetG);
	R(TEXT("AccPoignetD"), PoignetD);
}

// ------------------------------------------------------------------ Python

FString UVCInteractionSousSysteme::EtatJson() const
{
	static const TCHAR* NOMS[] = { TEXT("libre"), TEXT("approche"), TEXT("entree"), TEXT("assise"), TEXT("sortie"), TEXT("retour"), TEXT("acc_approche"),
		TEXT("acc_tourne"), TEXT("acc_entree"), TEXT("accoudee"), TEXT("acc_sortie"), TEXT("vol"), TEXT("rencontre") };
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	O->SetStringField(TEXT("etat"), NOMS[(int32)Etat_]);
	O->SetNumberField(TEXT("cible"), Cible);
	O->SetNumberField(TEXT("proposee"), Proposee);
	O->SetStringField(TEXT("invite"), TexteInvite());
	O->SetStringField(TEXT("mot"), DernierMot);
	O->SetNumberField(TEXT("t_anim"), MeshInter.IsValid() ? MeshInter->GetPosition() : -1.0);
	O->SetNumberField(TEXT("alpha"), Lisse01(Alpha));
	O->SetNumberField(TEXT("acc_alpha"), Lisse01(AccAlpha));
	O->SetNumberField(TEXT("penche"), Penche);
	O->SetNumberField(TEXT("signe_penche"), SignePenche);
	O->SetNumberField(TEXT("mesure_bras"), MesureBras);
	O->SetNumberField(TEXT("off_z"), OffZ);
	O->SetNumberField(TEXT("rapport_jambes"), RapportJambes);
	O->SetArrayField(TEXT("bassin_vise"), Vec(Plan.Bassin));
	O->SetArrayField(TEXT("depart"), Vec(Plan.Depart));
	O->SetArrayField(TEXT("lisse"), Vec(Plan.Lisse));
	O->SetNumberField(TEXT("ecart_depart"), Ecart.Size());
	O->SetNumberField(TEXT("ecart_lacet"), EcartLacet);
	if (Corps.IsValid())
	{
		O->SetArrayField(TEXT("bassin"), Vec(Corps->GetBoneLocation(TEXT("pelvis"))));
		O->SetArrayField(TEXT("main_g"), Vec(Corps->GetBoneLocation(TEXT("hand_l"))));
		O->SetArrayField(TEXT("main_d"), Vec(Corps->GetBoneLocation(TEXT("hand_r"))));
		O->SetArrayField(TEXT("coude_g"), Vec(Corps->GetBoneLocation(TEXT("lowerarm_l"))));
		O->SetArrayField(TEXT("coude_d"), Vec(Corps->GetBoneLocation(TEXT("lowerarm_r"))));
		O->SetArrayField(TEXT("tete"), Vec(Corps->GetBoneLocation(TEXT("head"))));
	}
	if (Perso.IsValid())
	{
		O->SetArrayField(TEXT("capsule"), Vec(Perso->GetActorLocation()));
		O->SetNumberField(TEXT("lacet"), Perso->GetActorRotation().Yaw);
		if (UCharacterMovementComponent* M = Perso->GetCharacterMovement()) O->SetNumberField(TEXT("mode"), (int32)M->MovementMode);
	}
	if (Pts.IsValidIndex(Cible))
	{
		O->SetNumberField(TEXT("lacet_cible"), Pts[Cible].Lacet);
		O->SetArrayField(TEXT("pos_cible"), Vec(Pts[Cible].Pos));
	}
	O->SetNumberField(TEXT("assis_recenses"), Assis.Num());
	O->SetNumberField(TEXT("baie_proposee"), BaieProposee);
	O->SetStringField(TEXT("baie_nom"), Baies.IsValidIndex(BaieProposee) ? Baies[BaieProposee].Nom : FString());
	O->SetNumberField(TEXT("main_alpha"), Lisse01(MainAlpha));
	O->SetNumberField(TEXT("main_t"), MainT);
	O->SetNumberField(TEXT("main_ecart"), MainEcart);
	O->SetBoolField(TEXT("main_droite"), bMainDroite);
	O->SetArrayField(TEXT("main_cible"), Vec(MainCible));
	TArray<TSharedPtr<FJsonValue>> H;
	for (int32 I = FMath::Max(0, Historique.Num() - 12); I < Historique.Num(); ++I) H.Add(MakeShared<FJsonValueString>(Historique[I]));
	O->SetArrayField(TEXT("historique"), H);
	return Json(O);
}

FString UVCInteractionSousSysteme::Etat(const UObject* Contexte)
{
	UVCInteractionSousSysteme* S = SousSysteme(Contexte);
	return S ? S->EtatJson() : TEXT("{}");
}

void UVCInteractionSousSysteme::Agir(const UObject* Contexte)
{
	if (UVCInteractionSousSysteme* S = SousSysteme(Contexte)) S->Action();
}

FString UVCInteractionSousSysteme::Points(const UObject* Contexte, const FString& Genre, FVector Pres, float Rayon)
{
	UVCInteractionSousSysteme* S = SousSysteme(Contexte);
	if (!S || !S->TrouverCamille()) return TEXT("[]");
	S->ChargerPoints();
	S->RecenserAssis();
	TArray<TSharedPtr<FJsonValue>> L;
	for (int32 I = 0; I < S->Pts.Num(); ++I)
	{
		const FPoint& P = S->Pts[I];
		const TCHAR* G = P.Genre == EGenre::Banc ? TEXT("banc") : (P.Genre == EGenre::Chaise ? TEXT("chaise") : P.Genre == EGenre::Lampe ? TEXT("lampe") : TEXT("rambarde"));
		if (!Genre.IsEmpty() && Genre != G) continue;
		const float D = FVector::Dist2D(P.Pos, Pres);
		if (D > Rayon) continue;
		const FPlan Pl = S->Planifier(I);
		TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
		O->SetNumberField(TEXT("i"), I);
		O->SetStringField(TEXT("genre"), G);
		O->SetArrayField(TEXT("pos"), Vec(P.Pos));
		O->SetNumberField(TEXT("lacet"), P.Lacet);
		O->SetNumberField(TEXT("dist"), D);
		O->SetBoolField(TEXT("ok"), Pl.bOk);
		O->SetStringField(TEXT("raison"), Pl.Raison);
		O->SetArrayField(TEXT("depart"), Vec(Pl.Depart));
		O->SetNumberField(TEXT("lacet_depart"), Pl.LacetDepart);
		O->SetArrayField(TEXT("bassin"), Vec(Pl.Bassin));
		O->SetArrayField(TEXT("lisse"), Vec(Pl.Lisse));
		L.Add(MakeShared<FJsonValueObject>(O));
	}
	FString Sortie;
	TSharedRef<TJsonWriter<>> Wr = TJsonWriterFactory<>::Create(&Sortie);
	FJsonSerializer::Serialize(L, Wr);
	return Sortie;
}

bool UVCInteractionSousSysteme::Viser(const UObject* Contexte, int32 Indice)
{
	UVCInteractionSousSysteme* S = SousSysteme(Contexte);
	if (!S || !S->TrouverCamille() || S->Etat_ != EEtat::Libre) return false;
	S->ChargerPoints();
	const FPlan P = S->Planifier(Indice);
	if (P.bOk && S->Pts[Indice].Genre == EGenre::Lampe) { S->BasculerLampe(Indice); return true; }
	return S->Lancer(Indice, P);
}

// ------------------------------------------------------------------ portes

void UVCInteractionSousSysteme::ChargerPortes()
{
	if (bPortesLues) return;
	bPortesLues = true;
	if (GetWorld()->GetMapName().Contains(TEXT("L_Bayou")) || GetWorld()->GetMapName().Contains(TEXT("L_GardenDistrict")) || GetWorld()->GetMapName().Contains(TEXT("L_RouteFleuve"))) return;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("portes.json"));
	FString Texte;
	if (!FFileHelper::LoadFileToString(Texte, *F))
	{
		UE_LOG(LogVCInteraction, Log, TEXT("pas de %s : aucune porte ouvrable (unreal/scripts/portes.py)"), *F);
		return;
	}
	TSharedPtr<FJsonObject> O;
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), O) || !O.IsValid() || !O->TryGetArrayField(TEXT("vantaux"), L)) return;
	TArray<TSharedPtr<FJsonValue>> Tous = *L;
	// portes des commerces et des appartements : leurs vantaux n'existent que quand VCCommerces a posé la salle
	TSharedPtr<FJsonObject> Oc;
	FString TexteC;
	const TArray<TSharedPtr<FJsonValue>>* Lc = nullptr;
	if (FFileHelper::LoadFileToString(TexteC, *FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("commerces_portes.json")))
		&& FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(TexteC), Oc) && Oc.IsValid() && Oc->TryGetArrayField(TEXT("vantaux"), Lc)) Tous.Append(*Lc);
	auto V3 = [](const TSharedPtr<FJsonObject>& P, const TCHAR* N)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return (P->TryGetArrayField(N, A) && A->Num() >= 3) ? FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber()) : FVector::ZeroVector;
	};
	for (const TSharedPtr<FJsonValue>& J : Tous)
	{
		const TSharedPtr<FJsonObject>& P = J->AsObject();
		if (!P.IsValid()) continue;
		FVantail V;
		V.Nom = P->GetStringField(TEXT("nom"));
		V.Acteur = P->GetStringField(TEXT("acteur"));
		V.Charniere = V3(P, TEXT("charniere"));
		V.LacetFerme = (float)P->GetNumberField(TEXT("lacet_ferme"));
		V.LacetOuvert = (float)P->GetNumberField(TEXT("lacet_ouvert"));
		V.Largeur = (float)P->GetNumberField(TEXT("largeur"));
		V.Epaisseur = (float)P->GetNumberField(TEXT("epaisseur"));
		V.Poignee = V3(P, TEXT("poignee"));
		V.PoigneeInt = V3(P, TEXT("poignee_int"));
		// côté extérieur en Y local de l'acteur : celui de la poignée extérieure
		V.Sens = (V.Poignee.Y - V.PoigneeInt.Y) >= 0.f ? 1 : -1;
		V.P = P->GetBoolField(TEXT("ouverte")) ? 1.f : 0.f;
		int32 Sep = INDEX_NONE;
		const FString Baie = V.Nom.FindLastChar(TEXT('_'), Sep) ? V.Nom.Left(Sep) : V.Nom;
		int32 B = Baies.FindLastByPredicate([&](const FBaie& X) { return X.Nom == Baie; });
		if (B == INDEX_NONE)
		{
			B = Baies.AddDefaulted();
			Baies[B].Nom = Baie;
			Baies[B].Vise = V.P;
			Baies[B].Defaut = V.P;
			Baies[B].Batiment = P->GetStringField(TEXT("batiment"));
		}
		Baies[B].V.Add(Vantaux.Add(V));
	}
	for (FBaie& B : Baies)
	{
		FVector S = FVector::ZeroVector;
		for (int32 I : B.V)
		{
			const FVantail& V = Vantaux[I];
			S += V.Charniere + FRotator(0.f, V.LacetFerme, 0.f).Vector() * (V.Largeur * 0.5f);
			B.Largeur += V.Largeur;
		}
		B.Centre = S / FMath::Max(1, B.V.Num());
		if (B.V.Num()) B.Axe = FRotator(0.f, Vantaux[B.V[0]].LacetFerme, 0.f).Vector();
	}
	UE_LOG(LogVCInteraction, Log, TEXT("%d vantaux ouvrables lus, %d baies"), Vantaux.Num(), Baies.Num());
}

void UVCInteractionSousSysteme::TrouverVantaux()
{
	ProchaineRecherche = Horloge + 0.5;
	bool bManque = false;                 // seulement près d'une porte sans vantail : ceux des commerces manquent presque toujours
	const FVector Ici = Perso.IsValid() ? Perso->GetActorLocation() : FVector::ZeroVector;
	for (const FVantail& V : Vantaux) bManque |= !V.A.IsValid() && (!Perso.IsValid() || FVector::DistSquared2D(V.Charniere, Ici) < FMath::Square(1500.0));
	if (!bManque) return;
	static const FName TAG(TEXT("VC_porte"));
	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (!A->ActorHasTag(TAG)) continue;
		for (const FName& T : A->Tags)
		{
			FString S = T.ToString();
			if (!S.RemoveFromStart(TEXT("vc_porte="))) continue;
			for (FVantail& V : Vantaux)
			{
				if (V.Nom != S || V.A.Get() == A) continue;
				V.A = A;
				if (USceneComponent* R = A->GetRootComponent(); R && R->Mobility != EComponentMobility::Movable) R->SetMobility(EComponentMobility::Movable);
				const FTransform X = TransformVantail(V, V.P);
				A->SetActorLocationAndRotation(X.GetLocation(), X.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
			}
		}
	}
}

FTransform UVCInteractionSousSysteme::TransformVantail(const FVantail& V, float P) const
{
	const float L = FMath::Lerp(V.LacetFerme, V.LacetOuvert, Lisse01(P));
	return FTransform(FRotator(0.f, L, 0.f), V.Charniere);
}

bool UVCInteractionSousSysteme::HeurteCamille(const FVantail& V, float P) const
{
	if (!Perso.IsValid()) return false;
	const FVector C = Perso->GetActorLocation();
	if (C.Z < V.Charniere.Z - 50.f || C.Z > V.Charniere.Z + 300.f) return false;
	const FTransform X = TransformVantail(V, P);
	// le vantail : segment de la charnière au battant, décalé du côté de son épaisseur (vers l'extérieur fermé, +Sens en Y local)
	const FVector Dx = X.GetUnitAxis(EAxis::X), Dy = X.GetUnitAxis(EAxis::Y) * (float)V.Sens;
	const FVector A = V.Charniere + Dy * (V.Epaisseur * 0.5f);
	const FVector B = A + Dx * V.Largeur;
	const FVector Q = FMath::ClosestPointOnSegment(FVector(C.X, C.Y, A.Z), A, B);
	const float R = Perso->GetCapsuleComponent() ? Perso->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	return FVector::Dist2D(Q, C) < R + V.Epaisseur * 0.5f + 7.f;
}

bool UVCInteractionSousSysteme::GeneRefermer(const FBaie& B) const
{
	if (!Perso.IsValid()) return false;
	const FVector C = Perso->GetActorLocation();
	const float R = Perso->GetCapsuleComponent() ? Perso->GetCapsuleComponent()->GetScaledCapsuleRadius() : 34.f;
	// embrasure : la largeur de la baie (plus la capsule) sur l'épaisseur du mur, 60 cm de part et d'autre du plan des vantaux fermés
	const FVector D = C - B.Centre;
	const FVector N(-B.Axe.Y, B.Axe.X, 0.f);
	if (FMath::Abs(FVector::DotProduct(D, B.Axe)) < B.Largeur * 0.5f + R && FMath::Abs(FVector::DotProduct(D, N)) < 60.f + R
		&& D.Z > -50.f && D.Z < 300.f)
		return true;
	// trajectoire : chaque vantail, de sa position du moment à fermé, par pas de 5 %
	for (int32 J : B.V)
	{
		const FVantail& V = Vantaux[J];
		for (float P = V.P; P > 0.f; P -= 0.05f)
			if (HeurteCamille(V, P)) return true;
		if (HeurteCamille(V, 0.f)) return true;
	}
	return false;
}

void UVCInteractionSousSysteme::ArmerRefermer(FBaie& B)
{
	B.Refermer = -1.0;
	const float Base = CVarPorteRefermer.GetValueOnGameThread();
	// seules les portes fermées par défaut qu'on a ouvertes ; jamais la cathédrale (ouverte de jour)
	if (Base <= 0.f || B.Vise < 0.5f || B.Defaut > 0.5f || B.Batiment == TEXT("cathedrale")) return;
	FRandomStream Tirage(int32(GetTypeHash(B.Nom)) ^ (B.Ouvertures * 7919));
	++B.Ouvertures;
	B.Refermer = Base + Tirage.FRandRange(0.f, FMath::Max(0.f, CVarPorteRefermerAlea.GetValueOnGameThread()));
	UE_LOG(LogVCInteraction, Log, TEXT("porte %s : se refermera seule dans %.1f s"), *B.Nom, B.Refermer);
}

int32 UVCInteractionSousSysteme::BaieProche(float* Dist) const
{
	if (!Perso.IsValid()) return INDEX_NONE;
	const FVector C = Perso->GetActorLocation();
	const FVector Av = Perso->GetActorForwardVector();
	const float Rayon = CVarPorteRayon.GetValueOnGameThread();
	int32 Meilleur = INDEX_NONE;
	float MeilleurD = TNumericLimits<float>::Max();
	for (int32 I = 0; I < Baies.Num(); ++I)
	{
		const FBaie& B = Baies[I];
		bool bVu = false;
		for (int32 J : B.V) bVu |= Vantaux[J].A.IsValid();
		if (!bVu) continue;
		const float D = FVector::Dist2D(B.Centre, C);
		if (D > Rayon || FMath::Abs(B.Centre.Z - (C.Z - 90.f)) > 150.f) continue;
		const float Cos = FVector::DotProduct((B.Centre - C).GetSafeNormal2D(), Av);
		if (D > 90.f && Cos < -0.3f) continue;                                // derrière elle
		const float Note = D * (2.f - Cos);                                    // de deux baies voisines, celle qu'elle regarde
		if (Note >= MeilleurD) continue;
		Meilleur = I;
		MeilleurD = Note;
	}
	if (Dist) *Dist = Meilleur == INDEX_NONE ? 0.f : FVector::Dist2D(Baies[Meilleur].Centre, C);
	return Meilleur;
}

void UVCInteractionSousSysteme::Basculer(int32 Ib, bool bAvecCamille)
{
	if (!Baies.IsValidIndex(Ib)) return;
	FBaie& B = Baies[Ib];
	B.Vise = B.Vise > 0.5f ? 0.f : 1.f;
	B.Delai = 0.0;
	ArmerRefermer(B);
	DernierMot = FString::Printf(TEXT("porte %s : %s"), *B.Nom, B.Vise > 0.5f ? TEXT("ouverture") : TEXT("fermeture"));
	Historique.Add(DernierMot);
	UE_LOG(LogVCInteraction, Log, TEXT("%s"), *DernierMot);
	if (!bAvecCamille || !Perso.IsValid() || !Corps.IsValid() || CVarPorteMain.GetValueOnGameThread() == 0) return;
	// main vers la poignée la plus proche, de son côté de la porte
	const FVector C = Perso->GetActorLocation();
	float Meilleur = 125.f;
	MainVantail = INDEX_NONE;
	for (int32 J : B.V)
	{
		const FVantail& V = Vantaux[J];
		const FTransform X = TransformVantail(V, V.P);
		const bool bExt = X.InverseTransformPosition(C).Y * (float)V.Sens > 0.f;
		const FVector H = X.TransformPosition(bExt ? V.Poignee : V.PoigneeInt);
		const float D = FVector::Dist2D(H, C);
		if (D < Meilleur)
		{
			Meilleur = D;
			MainVantail = J;
			bMainExt = bExt;
			bMainDroite = FVector::DotProduct(H - C, Perso->GetActorRightVector()) >= 0.f;
		}
	}
	if (MainVantail != INDEX_NONE)
	{
		MainT = 0.f;
		MainEcart = 1e4f;
		B.Delai = 0.35;          // la porte bouge une fois la main sur la poignée
	}
}

void UVCInteractionSousSysteme::TickPortes(float Dt)
{
	const float Vit = 1.f / FMath::Max(0.2f, CVarPorteDuree.GetValueOnGameThread());
	for (FBaie& B : Baies)
	{
		if (B.Refermer >= 0.0 && B.Vise > 0.5f)
		{
			// le délai court une fois les vantaux ouverts ; à l'échéance, on attend que Camille ne soit plus dans le passage
			bool bOuverte = true;
			for (int32 J : B.V) bOuverte &= Vantaux[J].P >= 0.999f;
			if (bOuverte) B.Refermer = FMath::Max(0.0, B.Refermer - Dt);
			if (B.Refermer <= 0.0 && !GeneRefermer(B))
			{
				B.Vise = 0.f;
				B.Refermer = -1.0;
				DernierMot = FString::Printf(TEXT("porte %s : se referme seule"), *B.Nom);
				Historique.Add(DernierMot);
				UE_LOG(LogVCInteraction, Log, TEXT("%s"), *DernierMot);
			}
		}
		else if (B.Vise < 0.5f) B.Refermer = -1.0;
		if (B.Delai > 0.0) { B.Delai -= Dt; continue; }
		for (int32 J : B.V)
		{
			FVantail& V = Vantaux[J];
			if (FMath::IsNearlyEqual(V.P, B.Vise)) { V.bBloque = false; continue; }
			const float N = FMath::FInterpConstantTo(V.P, B.Vise, Dt, Vit);
			V.bBloque = HeurteCamille(V, N) && !HeurteCamille(V, V.P);
			if (V.bBloque) continue;                  // attend qu'elle se pousse
			V.P = N;
			if (AActor* A = V.A.Get())
			{
				const FTransform X = TransformVantail(V, V.P);
				A->SetActorLocationAndRotation(X.GetLocation(), X.GetRotation(), false, nullptr, ETeleportType::None);
			}
		}
	}
}

void UVCInteractionSousSysteme::TickMain(float Dt)
{
	USkeletalMeshComponent* B = Corps.Get();
	const bool bLibre = Etat_ == EEtat::Libre || (Etat_ == EEtat::Retour && AccAlpha <= 0.f);
	if (MainT >= 0.f && (!bLibre || !Vantaux.IsValidIndex(MainVantail) || !B)) MainT = -1.f;
	float Vise = 0.f;
	if (MainT >= 0.f)
	{
		MainT += Dt;
		Vise = MainT < 0.85f ? 0.9f : 0.f;     // monte en ~0,3 s, tenue, puis redescend
		if (MainT > 1.6f) MainT = -1.f;
	}
	MainAlpha = FMath::FInterpConstantTo(MainAlpha, Vise, Dt, 1.f / 0.32f);
	if (MainAlpha <= 0.f || !B || !bLibre || !Vantaux.IsValidIndex(MainVantail)) return;
	const FVantail& V = Vantaux[MainVantail];
	MainCible = TransformVantail(V, V.P).TransformPosition(bMainExt ? V.Poignee : V.PoigneeInt);
	auto Local = [&](const TCHAR* Os)
	{
		const int32 I = B->GetBoneIndex(Os);
		if (I == INDEX_NONE || !B->GetSkinnedAsset()) return FRotator::ZeroRotator;
		const int32 Ip = B->GetSkinnedAsset()->GetRefSkeleton().GetParentIndex(I);
		if (Ip == INDEX_NONE) return FRotator::ZeroRotator;
		return (B->GetBoneTransform(I).GetRelativeTransform(B->GetBoneTransform(Ip))).Rotator();
	};
	const FVector Z(0, 0, 1);
	const FVector Dr = Perso.IsValid() ? Perso->GetActorRightVector() : FVector(0, 1, 0);
	// bras qui va vers la poignée : main sur la cible, coude vers le bas et vers l'extérieur ; l'autre : laissé où l'animation le met
	const FVector MainG = B->GetBoneLocation(TEXT("hand_l")), MainD = B->GetBoneLocation(TEXT("hand_r"));
	const FVector CoudeG = B->GetBoneLocation(TEXT("lowerarm_l")), CoudeD = B->GetBoneLocation(TEXT("lowerarm_r"));
	if (bMainDroite)
	{
		AccMainD = MainCible;
		AccCoudeD = B->GetBoneLocation(TEXT("upperarm_r")) - Z * 30.f + Dr * 25.f;
		AccMainG = MainG;
		AccCoudeG = CoudeG;
		MainEcart = FMath::Min(MainEcart, FVector::Dist(MainD, MainCible));
	}
	else
	{
		AccMainG = MainCible;
		AccCoudeG = B->GetBoneLocation(TEXT("upperarm_l")) - Z * 30.f - Dr * 25.f;
		AccMainD = MainD;
		AccCoudeD = CoudeD;
		MainEcart = FMath::Min(MainEcart, FVector::Dist(MainG, MainCible));
	}
	PoignetG = Local(TEXT("hand_l"));
	PoignetD = Local(TEXT("hand_r"));
	AccBuste1 = FQuat::Identity;
	AccBuste2 = FQuat::Identity;
}

FString UVCInteractionSousSysteme::Portes(const UObject* Contexte)
{
	UVCInteractionSousSysteme* S = SousSysteme(Contexte);
	if (!S) return TEXT("[]");
	S->ChargerPortes();
	S->TrouverVantaux();
	TArray<TSharedPtr<FJsonValue>> L;
	for (int32 Ib = 0; Ib < S->Baies.Num(); ++Ib)
	{
		const FBaie& B = S->Baies[Ib];
		TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
		O->SetNumberField(TEXT("i"), Ib);
		O->SetStringField(TEXT("baie"), B.Nom);
		O->SetNumberField(TEXT("vise"), B.Vise);
		O->SetNumberField(TEXT("defaut"), B.Defaut);
		O->SetNumberField(TEXT("refermer"), B.Refermer);
		O->SetBoolField(TEXT("gene"), S->GeneRefermer(B));
		O->SetArrayField(TEXT("centre"), Vec(B.Centre));
		TArray<TSharedPtr<FJsonValue>> Vs;
		for (int32 J : B.V)
		{
			const FVantail& V = S->Vantaux[J];
			TSharedRef<FJsonObject> X = MakeShared<FJsonObject>();
			X->SetStringField(TEXT("nom"), V.Nom);
			X->SetBoolField(TEXT("trouve"), V.A.IsValid());
			X->SetNumberField(TEXT("p"), V.P);
			X->SetBoolField(TEXT("bloque"), V.bBloque);
			X->SetNumberField(TEXT("lacet_ferme"), V.LacetFerme);
			X->SetNumberField(TEXT("lacet_ouvert"), V.LacetOuvert);
			X->SetArrayField(TEXT("charniere"), Vec(V.Charniere));
			X->SetNumberField(TEXT("largeur"), V.Largeur);
			if (const AActor* A = V.A.Get())
			{
				X->SetNumberField(TEXT("lacet"), A->GetActorRotation().Yaw);
				X->SetArrayField(TEXT("lieu"), Vec(A->GetActorLocation()));
				const FTransform T = A->GetActorTransform();
				X->SetArrayField(TEXT("battant"), Vec(T.TransformPosition(FVector(V.Largeur, 0, 100))));
				X->SetArrayField(TEXT("poignee_ext"), Vec(T.TransformPosition(V.Poignee)));
				X->SetArrayField(TEXT("poignee_int"), Vec(T.TransformPosition(V.PoigneeInt)));
			}
			Vs.Add(MakeShared<FJsonValueObject>(X));
		}
		O->SetArrayField(TEXT("vantaux"), Vs);
		L.Add(MakeShared<FJsonValueObject>(O));
	}
	FString Sortie;
	TSharedRef<TJsonWriter<>> Wr = TJsonWriterFactory<>::Create(&Sortie);
	FJsonSerializer::Serialize(L, Wr);
	return Sortie;
}

bool UVCInteractionSousSysteme::Porte(const UObject* Contexte, const FString& Nom, bool bOuvrir, bool bImmediat)
{
	UVCInteractionSousSysteme* S = SousSysteme(Contexte);
	if (!S) return false;
	S->ChargerPortes();
	S->TrouverVantaux();
	for (int32 Ib = 0; Ib < S->Baies.Num(); ++Ib)
	{
		FBaie& B = S->Baies[Ib];
		bool bMoi = B.Nom == Nom;
		for (int32 J : B.V) bMoi |= S->Vantaux[J].Nom == Nom;
		if (!bMoi) continue;
		B.Vise = bOuvrir ? 1.f : 0.f;
		B.Delai = 0.0;
		S->ArmerRefermer(B);
		if (bImmediat)
		{
			for (int32 J : B.V)
			{
				FVantail& V = S->Vantaux[J];
				V.P = B.Vise;
				if (AActor* A = V.A.Get())
				{
					const FTransform X = S->TransformVantail(V, V.P);
					A->SetActorLocationAndRotation(X.GetLocation(), X.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
				}
			}
		}
		return true;
	}
	return false;
}

// ------------------------------------------------------------------ rencontres

USkeletalMeshComponent* UVCInteractionSousSysteme::GesteDebut(UClass* ClasseAnim)
{
	if (CVarInter.GetValueOnGameThread() == 0 || Occupee() || !TrouverCamille() || !PrepareMeshInter()) return nullptr;
	USkeletalMeshComponent* M = MeshInter.Get();
	M->SetAnimInstanceClass(ClasseAnim);
	Cible = Proposee = BaieProposee = INDEX_NONE;
	Etat_ = EEtat::Geste;
	TEtat = 0.0;
	AlphaVise = 1.f;
	Fondu = 0.6f;
	DernierMot = TEXT("rencontre");
	Historique.Add(DernierMot);
	return M;
}

void UVCInteractionSousSysteme::GesteFin()
{
	BrasPoids = 0.f;
	if (Etat_ != EEtat::Geste) return;
	Fondu = 0.6f;
	AlphaVise = 0.f;
	Etat_ = EEtat::Retour;
	DernierMot = TEXT("fin de rencontre");
	Historique.Add(DernierMot);
}
