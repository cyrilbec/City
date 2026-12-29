#include "VCMenuSousSysteme.h"
#include "VCHJeu.h"

#include "AssetCompilingManager.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/PlatformMisc.h"
#include "InputKeyEventArgs.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"
#include "PipelineStateCache.h"
#include "SVCMenu.h"
#include "VCDialogueSousSysteme.h"
#include "VCHabillage.h"
#include "VCMeteo.h"
#include "VCPerfSousSysteme.h"
#include "VCProgression.h"
#include "VCReglagesSousSysteme.h"
#include "VCZones.h"
#include "WorldPartition/WorldPartitionSubsystem.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, VCMenu)
DEFINE_LOG_CATEGORY_STATIC(LogVCMenu, Log, All);

namespace
{
	struct FLieu { const TCHAR* Nom; const TCHAR* Aide; FVector P; float Cap; int32 Carte = 0; };          // 0 la ville, 1 le bayou, 2 le Garden District, 3 la route du fleuve, 4 les monts, 5 la grande carte (coordonnées du monde), 6 l'histoire
	// x, y, z en cm et cap : les lieux de perf.py, contrôlés en jeu
	const FLieu LIEUX[] = {
		{ TEXT("Place Jackson"), TEXT("Sous les palmiers, face à la cathédrale."), FVector(518, 30000, 190), -90.f },
		{ TEXT("Rue Bourbon"), TEXT("Les enseignes, la foule et la musique."), FVector(-6400, 515.95, 190), 180.f },
		{ TEXT("Rue Royale"), TEXT("Les galeries de fonte et les vitrines."), FVector(-35700, 11352, 190), -1.5f },
		{ TEXT("Parvis de la cathédrale"), TEXT("Devant le portail de Saint-Louis."), FVector(535, 21600, 190), -90.f },
		{ TEXT("Nef de Saint-Louis"), TEXT("Les vitraux, les bancs et le silence."), FVector(485, 19300, 260), -90.f },
		{ TEXT("Bord du Mississippi"), TEXT("La promenade de la berge."), FVector(465, 38146, 540), -90.f },
		// autre carte : L_Bayou (docs/BAYOU.md)
		{ TEXT("Bayou : le village sur pilotis"), TEXT("Trois maisons créoles au bord de l'eau noire, et une barque."), FVector(46050, -13700, 400), -90.f, 1 },
		{ TEXT("Bayou : l'allée des chênes"), TEXT("Des chênes centenaires chargés de mousse espagnole."), FVector(31800, -23200, 320), -110.f, 1 },
		{ TEXT("Bayou : la chapelle oubliée"), TEXT("Une chapelle de bois blanc que l'eau gagne."), FVector(28500, -37600, 300), 90.f, 1 },
		{ TEXT("Bayou : la sucrerie en ruine"), TEXT("Des murs de brique ouverts sur le ciel."), FVector(62600, -33000, 300), 180.f, 1 },
		// autre carte : L_GardenDistrict (docs/GARDEN.md)
		{ TEXT("Garden District : l'avenue"), TEXT("Les chênes, le tramway et les maisons à galeries."), FVector(-1360, 200, 120), -90.f, 2 },
		{ TEXT("Garden District : le cimetière"), TEXT("Des caveaux blanchis derrière leur grille."), FVector(-2300, -4020, 120), -90.f, 2 },
		{ TEXT("Garden District : le café d'angle"), TEXT("Chicorée et beignets chez Odalie."), FVector(5680, 220, 120), -20.f, 2 },
		{ TEXT("Garden District : l'hôtel"), TEXT("La galerie, le jardin et la piscine."), FVector(-8200, 220, 120), -90.f, 2 },
		{ TEXT("Garden District : les manoirs"), TEXT("Dentelle rose, salon bleu nuit et grandes colonnes."), FVector(14950, 250, 120), 180.f, 2 },
		{ TEXT("Garden District : le jardin des Camélias"), TEXT("Un long miroir d'eau et un pavillon blanc."), FVector(-16200, -3950, 120), -90.f, 2 },
		// autre carte : L_RouteFleuve (docs/FLEUVE.md)
		{ TEXT("Route du fleuve : la digue"), TEXT("La canne d'un côté, le Mississippi de l'autre ; une camionnette attend au bord."), FVector(-112400, -8444, 345), 0.f, 3 },
		{ TEXT("Route du fleuve : Habitation Bellerose"), TEXT("Au bout de l'allée des chênes, une maison qu'on ne repeint plus."), FVector(0, 2960, 423), 90.f, 3 },
		{ TEXT("Route du fleuve : la sucrerie"), TEXT("La cheminée de brique au-dessus des champs."), FVector(52000, 7040, 822), 90.f, 3 },
		{ TEXT("Route du fleuve : le ponton"), TEXT("Une cabane de pêche et le fleuve à perte de vue."), FVector(77900, -11150, 234), -90.f, 3 },
		// autre carte : L_Montagne (docs/MONTAGNE.md)
		{ TEXT("Monts de la Brume : le départ"), TEXT("Les sentiers partent d'ici, dans les couleurs d'automne."), FVector(46091, -30842, 11559), -25.f, 4 },
		{ TEXT("Monts de la Brume : le lac aux Corbeaux"), TEXT("Un ponton, et les crêtes à l'envers."), FVector(121905, -45895, 165), -144.f, 4 },
		{ TEXT("Monts de la Brume : le Rocher du Guetteur"), TEXT("Le lac tout en bas, la forêt rousse autour."), FVector(106150, -72860, 14025), 94.f, 4 },
		// zones qui n'existent que dans la grande carte, L_Monde (docs/NATURE_UNREAL.md) : vues de out/zones/<nn>/ue/pose/pose.json, sol + 130
		{ TEXT("Prairies fleuries : la piste"), TEXT("Coréopsis et lupins jusqu'aux collines."), FVector(-324996, -458343, 4186), 16.7f, 5 },
		{ TEXT("Prairies fleuries : les monarques"), TEXT("Des milliers de papillons orange sur un vieux chêne."), FVector(-313462, -454489, 3876), -18.5f, 5 },
		{ TEXT("Forêt des géants : le sentier"), TEXT("Des séquoias de quatre-vingts mètres, et un tronc couché que l'on traverse."), FVector(-333117, -799683, 24202), -14.9f, 5 },
		{ TEXT("Forêt des géants : la clairière des anciens"), TEXT("Un peu de soleil au pied des plus vieux arbres."), FVector(-329003, -797852, 24524), -116.f, 5 },
		{ TEXT("Terres rouges : la grande arche"), TEXT("Quarante-cinq mètres de grès jetés au-dessus de la piste."), FVector(-572139, -681779, 6260), 121.5f, 5 },
		// l'histoire (VCHistoire) : sa carte place elle-même le joueur
		{ TEXT("Histoire : reprendre"), TEXT("Les Dernières Peaux, là où on l'avait laissée. Version grise du début."), FVector::ZeroVector, 0.f, 6 },
		{ TEXT("Histoire : depuis le réveil"), TEXT("Les Dernières Peaux, du début ; la partie enregistrée sera remplacée. Version grise."), FVector::ZeroVector, 0.f, 6 },
	};
	const TCHAR* CARTES[7] = { TEXT("/Game/Ville/L_VieuxCarre"), TEXT("/Game/Bayou/L_Bayou"), TEXT("/Game/Garden/L_GardenDistrict"), TEXT("/Game/Fleuve/L_RouteFleuve"), TEXT("/Game/Montagne/L_Montagne"), TEXT("/Game/Monde/L_Monde"), TEXT("/Game/Essais/L_P2") };
	bool AuBayou(const UWorld* W) { return W && W->GetName().Contains(TEXT("L_Bayou")); }
	int32 CarteDe(const UWorld* W) { return AuBayou(W) ? 1 : W && W->GetName().Contains(TEXT("L_GardenDistrict")) ? 2 : W && W->GetName().Contains(TEXT("L_RouteFleuve")) ? 3 : W && W->GetName().Contains(TEXT("L_Montagne")) ? 4 : UVCHistoireJeu::Active(W) ? 6 : 0; }
	bool SurLaCarte(const UWorld* W, int32 Carte) { return Carte == 5 ? VCZones::GrandeCarte(W) : Carte == CarteDe(W); }
	const int32 NLIEUX = UE_ARRAY_COUNT(LIEUX);

	/** Plans lents autour de la place Jackson : tout reste dans les cases déjà chargées. */
	struct FPlan { FVector A, B; FRotator RA, RB; float Champ; float Duree; };
	const FPlan PLANS[] = {
		{ FVector(518, 31150, 200), FVector(518, 29900, 300), FRotator(3, -90, 0), FRotator(4, -90, 0), 62.f, 34.f },
		{ FVector(-1500, 30600, 200), FVector(-300, 30600, 240), FRotator(5, -72, 0), FRotator(5, -84, 0), 55.f, 30.f },
		{ FVector(1500, 27400, 170), FVector(900, 26400, 190), FRotator(9, -110, 0), FRotator(11, -101, 0), 58.f, 30.f },
	};
	const float FONDU = 1.1f;
}

bool UVCMenuSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return !GIsEditor && !IsRunningCommandlet() && !IsRunningDedicatedServer() && !UVCPerfSousSysteme::EnMesure() && !FParse::Param(FCommandLine::Get(), TEXT("VCSansMenu"))
		&& !FCString::Stristr(FCommandLine::Get(), TEXT("-ExecutePythonScript"));
}

void UVCMenuSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	GAreScreenMessagesEnabled = false;          // avertissements techniques du moteur écrits sur l'image (mémoire, ombres)
	FParse::Value(FCommandLine::Get(), TEXT("VCMenuEssai="), DossierEssai);
	Carte = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(this, &UVCMenuSousSysteme::SurCarte);
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCMenuSousSysteme::Tick), 0.f);
	UVCReglagesSousSysteme::SurEchap().BindUObject(this, &UVCMenuSousSysteme::Echap);
}

void UVCMenuSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(Carte);
	UVCReglagesSousSysteme::SurEchap().Unbind();
	OterVoile();
	if (UGameViewportClient* V = GetGameInstance()->GetGameViewportClient(); V && Menu.IsValid())
	{
		V->RemoveViewportWidgetContent(Menu.ToSharedRef());
	}
	Menu.Reset();
	Super::Deinitialize();
}

APlayerController* UVCMenuSousSysteme::Controleur() const
{
	UWorld* W = GetGameInstance()->GetWorld();
	return W ? GetGameInstance()->GetFirstLocalPlayerController(W) : nullptr;
}

void UVCMenuSousSysteme::SurCarte(UWorld* W)
{
	if (bAutreCarte && W && W->IsGameWorld())
	{
		Depuis = FPlatformTime::Seconds();          // Tick repart dès que le joueur est là
		return;
	}
	if (Etat != EEtat::Attente || !W || !W->IsGameWorld())
	{
		return;
	}
	if (CarteDe(W) != 0)             // jeu lancé directement au bayou : pas de menu (ses vues sont en ville), on commence sur le ponton
	{
		MontrerVoile();
		Etat = EEtat::Trajet;
		Depuis = PretDepuis = SaccadeA = FPlatformTime::Seconds();
		return;
	}
	MontrerVoile();                  // prend la suite de l'écran de chargement, sans une image du jeu entre les deux
	Etat = EEtat::Voile;
	Depuis = FPlatformTime::Seconds();
}

void UVCMenuSousSysteme::MontrerVoile()
{
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (V && !Voile.IsValid())
	{
		FVCHabillage::Obtenir().Charger();
		Voile = SNew(SVCChargement);
		V->AddViewportWidgetContent(Voile.ToSharedRef(), 200);
	}
}

void UVCMenuSousSysteme::OterVoile()
{
	if (UGameViewportClient* V = GetGameInstance()->GetGameViewportClient(); V && Voile.IsValid())
	{
		V->RemoveViewportWidgetContent(Voile.ToSharedRef());
	}
	Voile.Reset();
}

bool UVCMenuSousSysteme::Pret(UWorld* W, float Dt)
{
	const double T = FPlatformTime::Seconds();
	UWorldPartitionSubsystem* WP = W->GetSubsystem<UWorldPartitionSubsystem>();
	const bool bCases = !WP || WP->IsAllStreamingCompleted();
	const int32 Reste = FAssetCompilingManager::Get().GetNumRemainingAssets();
	const int32 Rendus = int32(PipelineStateCache::NumActivePrecacheRequests());
	if (!bCases || Reste > 0 || Rendus >= 4)
	{
		PretDepuis = SaccadeA = T;
	}
	else if (Dt > 0.2f)
	{
		SaccadeA = T;               // encore une saccade : on attend un peu, mais 10 s au plus une fois tout chargé (machine occupée)
	}
	const bool bLimite = T - Depuis > 150.0;
	if (bLimite)
	{
		UE_LOG(LogVCMenu, Warning, TEXT("attente trop longue : cases %d, éléments %d, rendus %d"), bCases ? 1 : 0, Reste, Rendus);
	}
	return bLimite || T - SaccadeA > (Etat == EEtat::Trajet ? 0.6 : 1.5) || T - PretDepuis > 10.0;
}

void UVCMenuSousSysteme::Montrer(ACharacter* C, bool bOui) const
{
	if (C)
	{
		C->SetActorHiddenInGame(!bOui);
		TArray<AActor*> Portes;
		C->GetAttachedActors(Portes, true, true);
		for (AActor* X : Portes) { X->SetActorHiddenInGame(!bOui); }
	}
}

void UVCMenuSousSysteme::Camera(float Dt)
{
	APlayerController* PC = Controleur();
	if (!PC)
	{
		return;
	}
	const double T = FPlatformTime::Seconds();
	if (!Vue.IsValid())
	{
		ACameraActor* A = PC->GetWorld()->SpawnActor<ACameraActor>(PLANS[0].A, PLANS[0].RA);
		if (!A) { return; }
		A->GetCameraComponent()->SetConstraintAspectRatio(false);
		A->GetCameraComponent()->bUsePawnControlRotation = false;
		Vue = A;
		Plan = 0;
		DebutPlan = T;
	}
	if (PC->GetViewTarget() != Vue.Get())
	{
		PC->SetViewTarget(Vue.Get());
		Montrer(Cast<ACharacter>(PC->GetPawn()), false);
	}
	if (Etat == EEtat::Voile)
	{
		DebutPlan = T;                // le mouvement commence quand le voile se lève
	}
	float t = float(T - DebutPlan);
	if (t > PLANS[Plan].Duree)
	{
		Plan = (Plan + 1) % UE_ARRAY_COUNT(PLANS);
		DebutPlan = T;
		t = 0.f;
	}
	const FPlan& P = PLANS[Plan];
	const float a = t / P.Duree;
	Vue->SetActorLocationAndRotation(FMath::Lerp(P.A, P.B, a), FMath::Lerp(P.RA, P.RB, a));
	Vue->GetCameraComponent()->SetFieldOfView(P.Champ);
	if (Etat == EEtat::Menu)
	{
		Noir = FMath::Max(1.f - t / FONDU, 1.f - (P.Duree - t) / FONDU);
		Noir = FMath::Clamp(Noir, 0.f, 1.f);
	}
}

void UVCMenuSousSysteme::RetourMenu()
{
	UWorld* W = GetGameInstance()->GetWorld();
	if (W && CarteDe(W) != 0)
	{
		// les vues du menu sont en ville : le voile reste pendant l'ouverture, SurCarte enchaîne
		MontrerVoile();
		Etat = EEtat::Attente;
		UGameplayStatics::OpenLevel(W, CARTES[0]);
		return;
	}
	OuvrirMenu(false);
}

void UVCMenuSousSysteme::OuvrirMenu(bool bPause)
{
	APlayerController* PC = Controleur();
	UGameViewportClient* V = GetGameInstance()->GetGameViewportClient();
	if (!PC || !V)
	{
		return;
	}
	if (!Menu.IsValid())
	{
		Menu = SNew(SVCMenu, this);
		V->AddViewportWidgetContent(Menu.ToSharedRef(), 45);       // au-dessus des invites, sous les réglages (50)
	}
	Menu->SetVisibility(EVisibility::Visible);
	Etat = bPause ? EEtat::Pause : EEtat::Menu;
	Choix = Commencer;
	IndexLieu = bPause ? -1 : 0;
	bLibre = false;
	bCommandes = bQuitter = false;
	Opacite = 0.f;
	Noir = 0.f;
	FInputModeUIOnly M;
	M.SetWidgetToFocus(Menu);
	M.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	PC->FlushPressedKeys();
	PC->SetInputMode(M);
	PC->SetShowMouseCursor(true);
}

void UVCMenuSousSysteme::FermerMenu()
{
	if (Menu.IsValid())
	{
		Menu->SetVisibility(EVisibility::Collapsed);
	}
	if (APlayerController* PC = Controleur())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->FlushPressedKeys();
	}
	Noir = 0.f;
	Etat = EEtat::Jeu;
}

FString UVCMenuSousSysteme::Titre(int32 E) const
{
	switch (E)
	{
	case Commencer: return EnPause() ? TEXT("Reprendre la promenade") : TEXT("Commencer la promenade");
	case Lieu: return EnPause() ? TEXT("Aller ailleurs") : TEXT("Point de départ");
	case Moment: return TEXT("Moment");
	case Temps: return TEXT("Temps");
	case Reglages: return TEXT("Réglages");
	case Commandes: return TEXT("Commandes");
	default: return bQuitter ? TEXT("Quitter : valider encore") : TEXT("Quitter");
	}
}

FString UVCMenuSousSysteme::Valeur(int32 E) const
{
	if (E == Lieu) { return LIEUX[0].Nom && IndexLieu >= 0 ? LIEUX[IndexLieu].Nom : TEXT("Rester ici"); }
	if (E == Moment) { return EstNuit() ? TEXT("Le soir") : TEXT("Le jour"); }
	if (E == Temps) { const UVCMeteoSousSysteme* X = Meteo(); return X && X->Nombre() ? X->Nom(X->GetChoix()) : FString(); }
	return FString();
}

FString UVCMenuSousSysteme::Aide(int32 E) const
{
	switch (E)
	{
	case Commencer: return IndexLieu >= 0 ? FString::Printf(TEXT("%s. %s"), LIEUX[IndexLieu].Nom, LIEUX[IndexLieu].Aide) : FString(TEXT("Retrouver Rémy là où il est."));
	case Lieu: return IndexLieu >= 0 ? LIEUX[IndexLieu].Aide : TEXT("Choisir un autre lieu du quartier.");
	case Moment: return TEXT("Le jour, ou le soir à la lueur des lanternes à gaz.");
	case Temps: { const UVCMeteoSousSysteme* X = Meteo(); return X && X->Nombre() ? X->Aide(X->GetChoix()) : FString(TEXT("Indisponible.")); }
	case Reglages: return TEXT("Qualité de l'image, génération d'images, distance d'affichage.");
	case Commandes: return TEXT("Les touches du clavier et de la souris.");
	default: return TEXT("Fermer le jeu.");
	}
}

void UVCMenuSousSysteme::Choisir(int32 E)
{
	if (E != Choix)
	{
		Choix = FMath::Clamp(E, 0, NombreEntrees - 1);
		bQuitter = false;
	}
}

void UVCMenuSousSysteme::Changer(int32 Delta)
{
	if (Choix == Lieu)
	{
		const int32 Min = EnPause() ? -1 : 0, N = NLIEUX - Min;
		IndexLieu = (IndexLieu - Min + Delta + N) % N + Min;
	}
	else if (Choix == Moment)
	{
		BasculerNuit();
	}
	else if (Choix == Temps)
	{
		if (UVCMeteoSousSysteme* X = Meteo(); X && X->Nombre()) { X->Choisir((X->GetChoix() + Delta + X->Nombre()) % X->Nombre()); }
	}
}

UVCMeteoSousSysteme* UVCMenuSousSysteme::Meteo() const
{
	return UVCMeteoSousSysteme::Obtenir(GetGameInstance()->GetWorld());
}

void UVCMenuSousSysteme::Valider()
{
	if (Etat != EEtat::Menu && Etat != EEtat::Pause)
	{
		return;
	}
	switch (Choix)
	{
	case Commencer:
		if (IndexLieu < 0) { FermerMenu(); }
		else { Etat = EEtat::Depart; Depuis = FPlatformTime::Seconds(); }
		break;
	case Lieu:
		if (EnPause() && IndexLieu >= 0) { Etat = EEtat::Depart; Depuis = FPlatformTime::Seconds(); }
		else { Changer(+1); }
		break;
	case Moment:
		BasculerNuit();
		break;
	case Temps:
		Changer(+1);
		break;
	case Reglages:
		if (UVCReglagesSousSysteme* R = GetGameInstance()->GetSubsystem<UVCReglagesSousSysteme>())
		{
			R->Ouvrir(true);
			bReglagesOuverts = R->EstOuvert();
			if (bReglagesOuverts) { Menu->SetVisibility(EVisibility::Collapsed); }
		}
		break;
	case Commandes:
		bCommandes = true;
		break;
	default:
		if (bQuitter) { FPlatformMisc::RequestExit(false, TEXT("VCMenu")); }
		bQuitter = true;
	}
}

void UVCMenuSousSysteme::Retour()
{
	if (bCommandes) { bCommandes = false; }
	else if (bQuitter) { bQuitter = false; }
	else if (EnPause()) { FermerMenu(); }
	else { Choix = Quitter; }
}

void UVCMenuSousSysteme::Echap()
{
	if (Etat == EEtat::Jeu)
	{
		OuvrirMenu(true);
	}
}

bool UVCMenuSousSysteme::EstNuit() const
{
	UWorld* W = GetGameInstance()->GetWorld();
	static TWeakObjectPtr<UMaterialParameterCollection> Mpc;
	if (!Mpc.IsValid())
	{
		Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	}
	float V = 0.f;
	if (W && Mpc.IsValid())
	{
		if (UMaterialParameterCollectionInstance* I = W->GetParameterCollectionInstance(Mpc.Get())) { I->GetScalarParameterValue(TEXT("Nuit"), V); }
	}
	return V > 0.5f;
}

void UVCMenuSousSysteme::BasculerNuit()
{
	// même chemin que la touche N du joueur (graphe de BP_Promeneur), sans rendre le clavier au jeu
	APlayerController* PC = Controleur();
	if (APawn* P = PC ? PC->GetPawn() : nullptr)
	{
		// l'événement clavier du Blueprint, appelé directement : une touche injectée n'arrive pas au graphe tant que le menu tient le clavier
		for (TFieldIterator<UFunction> It(P->GetClass()); It; ++It)
		{
			if (It->GetName().StartsWith(TEXT("InpActEvt_N_")))
			{
				TArray<uint8> Param;
				Param.SetNumZeroed(FMath::Max<int32>(It->ParmsSize, sizeof(FKey)));
				FKey* K = new (Param.GetData()) FKey(EKeys::N);
				P->ProcessEvent(*It, Param.GetData());
				K->~FKey();
				return;
			}
		}
		UE_LOG(LogVCMenu, Warning, TEXT("événement de la touche N introuvable : touche injectée"));
	}
	if (PC && Relacher <= 0.0)
	{
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::N, IE_Pressed, 0));
		Relacher = FPlatformTime::Seconds() + 0.1;
	}
}

bool UVCMenuSousSysteme::Voyager(int32 IndexDuLieu)
{
	if (Etat != EEtat::Jeu || !Menu.IsValid() || IndexDuLieu < 0 || IndexDuLieu >= NLIEUX) { return false; }
	IndexLieu = IndexDuLieu;
	bLibre = false;
	Partir();
	return true;
}

bool UVCMenuSousSysteme::VoyagerLieu(const FString& Nom)
{
	for (int32 i = 0; i < NLIEUX; ++i) { if (Nom == LIEUX[i].Nom) { return Voyager(i); } }
	return false;
}

bool UVCMenuSousSysteme::VoyagerVers(const TCHAR* Nom, int32 IndexCarte, const FVector& P, float Cap)
{
	if (!Jouable()) { return false; }
	NomLibre = Nom; CarteLibre = IndexCarte; PLibre = P; CapLibre = Cap;
	IndexLieu = 0;
	bLibre = true;
	Partir();
	return true;
}

bool UVCMenuSousSysteme::Jouable() const { return Etat == EEtat::Jeu && Menu.IsValid(); }

void UVCMenuSousSysteme::Partir()
{
	APlayerController* PC = Controleur();
	ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!C)
	{
		FermerMenu();
		return;
	}
	FLieu L = bLibre ? FLieu{ *NomLibre, TEXT(""), PLibre, CapLibre, CarteLibre } : LIEUX[FMath::Clamp(IndexLieu, 0, NLIEUX - 1)];
	// grande carte : une zone qui y est posée se rejoint sans changer de carte
	const TCHAR* ZONES[] = { TEXT(""), TEXT("bayou"), TEXT("garden"), TEXT("fleuve"), TEXT("montagne"), TEXT(""), TEXT("") };
	if (FVCZone Z; L.Carte > 0 && VCZones::GrandeCarte(C->GetWorld()) && VCZones::Lire(ZONES[L.Carte], Z))
	{
		L.P = Z.Monde(L.P); L.Cap = Z.Lacet(L.Cap); L.Carte = 0;
	}
	const bool bHistoire = L.Carte == 6 && !bLibre;
	if (!SurLaCarte(C->GetWorld(), L.Carte) || (bHistoire && !bAutreCarteOuverte))
	{
		// l'autre carte : le voile reste pendant l'ouverture, SurCarte reprend le trajet
		FVCProgression::Trajet(FString::Printf(TEXT("En route : %s"), L.Nom), 25.f);
		MontrerVoile();
		Menu->SetVisibility(EVisibility::Collapsed);
		if (Vue.IsValid()) { Vue->Destroy(); }
		bAutreCarte = true;
		Etat = EEtat::Ouverture;
		Depuis = FPlatformTime::Seconds();
		UGameplayStatics::OpenLevel(C->GetWorld(), CARTES[L.Carte], true, bHistoire && IndexLieu == NLIEUX - 1 ? TEXT("histoire=neuve") : TEXT(""));
		bAutreCarteOuverte = bHistoire;
		return;
	}
	bAutreCarteOuverte = false;
	if (bHistoire)                    // l'histoire a déjà mis Abel à sa place : seulement attendre que tout soit prêt
	{
		MontrerVoile();
		Menu->SetVisibility(EVisibility::Collapsed);
		PC->SetViewTarget(C);
		Montrer(C, true);
		if (Vue.IsValid()) { Vue->Destroy(); }
		Noir = 0.f;
		Etat = EEtat::Trajet;
		Depuis = PretDepuis = SaccadeA = FPlatformTime::Seconds();
		return;
	}
	const bool bLoin = FVector::Dist2D(L.P, PC->PlayerCameraManager ? PC->PlayerCameraManager->GetCameraLocation() : C->GetActorLocation()) > 5000.f;
	FVCProgression::Trajet(FString::Printf(TEXT("En route : %s"), L.Nom), bLoin ? 8.f : 2.f);
	MontrerVoile();
	Menu->SetVisibility(EVisibility::Collapsed);
	C->GetCharacterMovement()->SetMovementMode(MOVE_Flying);         // le temps que le sol soit chargé
	C->GetCharacterMovement()->StopMovementImmediately();
	C->TeleportTo(L.P, FRotator(0.f, L.Cap, 0.f), false, true);
	PC->SetControlRotation(FRotator(-6.f, L.Cap, 0.f));
	PC->SetViewTarget(C);
	Montrer(C, true);
	if (Vue.IsValid()) { Vue->Destroy(); }
	Noir = 0.f;
	Etat = EEtat::Trajet;
	Depuis = PretDepuis = SaccadeA = FPlatformTime::Seconds();
}

bool UVCMenuSousSysteme::Tick(float Dt)
{
	UWorld* W = GetGameInstance()->GetWorld();
	APlayerController* PC = Controleur();
	if (!W || !W->HasBegunPlay() || !PC)
	{
		return true;
	}
	UVCHistoireJeu::Retenue() = CarteDe(W) == 6 && Etat != EEtat::Jeu;          // rien ne se passe derrière le voile ni pendant la pause
	const double T = FPlatformTime::Seconds();
	if (Relacher > 0.0 && T > Relacher)
	{
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), EKeys::N, IE_Released, 0));
		Relacher = 0.0;
	}
	switch (Etat)
	{
	case EEtat::Ouverture:
		if (PC->GetPawn() && SurLaCarte(W, bLibre ? CarteLibre : LIEUX[FMath::Clamp(IndexLieu, 0, NLIEUX - 1)].Carte) && T - Depuis > 0.5)
		{
			bAutreCarte = false;
			Partir();
		}
		break;
	case EEtat::Voile:
		FVCProgression::Entrer(FVCProgression::Facades);
		Camera(Dt);
		if (PretDepuis <= 0.0) { PretDepuis = SaccadeA = T; }
		if (PC->GetPawn() && Pret(W, Dt))
		{
			FVCProgression::Entrer(FVCProgression::Fini);
			UE_LOG(LogVCMenu, Display, TEXT("quartier prêt en %.1f s après l'ouverture de la carte"), T - Depuis);
			OuvrirMenu(false);
		}
		break;
	case EEtat::Menu:
		Camera(Dt);
		break;
	case EEtat::Depart:
		Noir = FMath::Clamp(float(T - Depuis) / 0.6f, 0.f, 1.f);
		Opacite = 1.f - Noir;
		if (Noir >= 1.f) { Partir(); }
		break;
	case EEtat::Trajet:
		if (T - Depuis > 1.2 && Pret(W, Dt))
		{
			if (ACharacter* C = Cast<ACharacter>(PC->GetPawn())) { C->GetCharacterMovement()->SetMovementMode(MOVE_Walking); }
			FVCProgression::Entrer(FVCProgression::Fini);
			FermerMenu();
		}
		break;
	default:
		break;
	}
	if ((Etat == EEtat::Menu || Etat == EEtat::Pause) && (!Voile.IsValid() || Voile->Opacite < 0.3f))
	{
		Opacite = FMath::Min(1.f, Opacite + Dt * (Etat == EEtat::Pause ? 5.f : 1.4f));
	}
	if (Voile.IsValid() && Etat != EEtat::Voile && Etat != EEtat::Trajet)
	{
		// la barre montre 100 % un instant avant de s'effacer
		Voile->Opacite = FMath::Min(Voile->Opacite, 1.6f) - FMath::Min(Dt, 0.05f) * 0.9f;
		if (Voile->Opacite <= 0.f) { OterVoile(); }
	}
	if (Etat == EEtat::Menu || Etat == EEtat::Pause)
	{
		const UVCReglagesSousSysteme* R = GetGameInstance()->GetSubsystem<UVCReglagesSousSysteme>();
		const bool bOuvert = R && R->EstOuvert();
		if (bReglagesOuverts && !bOuvert)                                   // retour des réglages, qui rendent le clavier au jeu
		{
			bReglagesOuverts = false;
			Menu->SetVisibility(EVisibility::Visible);
			PC->SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Menu).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
			PC->SetShowMouseCursor(true);
		}
		else if (!bOuvert && Menu.IsValid() && !Menu->HasKeyboardFocus() && FSlateApplication::Get().IsActive())
		{
			FSlateApplication::Get().SetKeyboardFocus(Menu, EFocusCause::SetDirectly);
		}
	}
	if (UVCDialogueSousSysteme* D = GetGameInstance()->GetSubsystem<UVCDialogueSousSysteme>())
	{
		D->MasquerInvite(AuMenu());          // pas de « E Parler » derrière le menu, la pause ou un trajet
	}
	if (!DossierEssai.IsEmpty())
	{
		Essai();
	}
	return true;
}

namespace
{
	/** Essai : pose le joueur face à la personne la plus proche à qui l'on peut parler, pour voir « E Parler » en promenade. */
	void ApprocherPersonne(ACharacter* C)
	{
		if (!C) { return; }
		AActor* Proche = nullptr;
		FVector Q = FVector::ZeroVector;
		double Min = TNumericLimits<double>::Max();
		for (TActorIterator<AActor> It(C->GetWorld()); It; ++It)
		{
			if (!It->ActorHasTag(TEXT("VC_Dialogue")) || It->ActorHasTag(TEXT("vc_histoire")) || It->IsHidden()) { continue; }
			const USkeletalMeshComponent* M = It->FindComponentByClass<USkeletalMeshComponent>();
			const FVector P = M ? M->GetComponentLocation() : It->GetActorLocation();
			const double L = FVector::Dist2D(P, C->GetActorLocation());
			if (L < Min && FMath::Abs(P.Z - C->GetActorLocation().Z) < 150.0) { Min = L; Proche = *It; Q = P; }
		}
		if (!Proche) { UE_LOG(LogVCMenu, Warning, TEXT("essai : personne à qui parler")); return; }
		const FVector D = (Q - C->GetActorLocation()).GetSafeNormal2D();
		const FVector But(Q.X - D.X * 150.0, Q.Y - D.Y * 150.0, C->GetActorLocation().Z + 10.0);
		const bool bOk = C->TeleportTo(But, D.Rotation(), false, true);
		if (AController* PC = C->GetController()) { PC->SetControlRotation(D.Rotation()); }
		UE_LOG(LogVCMenu, Display, TEXT("essai : le joueur devant %s, qui était à %.0f cm, posé %d"), *Proche->GetName(), Min, bOk ? 1 : 0);
	}
}

void UVCMenuSousSysteme::Essai()
{
	const double T = FPlatformTime::Seconds();
	UVCReglagesSousSysteme* R = GetGameInstance()->GetSubsystem<UVCReglagesSousSysteme>();
	if (!R || Etat == EEtat::Attente)
	{
		return;
	}
	if (EtapeEssai == 0)
	{
		if (ProchainEssai <= 0.0) { ProchainEssai = T + 3.0; }
		if (T > ProchainEssai && Etat == EEtat::Voile) { R->CaptureEcran(DossierEssai / TEXT("00_voile.png")); EtapeEssai = 1; }
	}
	if (EtapeEssai <= 1)
	{
		if (Etat == EEtat::Menu) { EtapeEssai = 2; ProchainEssai = T + 8.0; }
		return;
	}
	if (T < ProchainEssai || Etat == EEtat::Trajet || Etat == EEtat::Depart)
	{
		return;
	}
	struct FGeste { const TCHAR* Capture; const TCHAR* Touches; double Attente; };
	static const FGeste GESTES[] = {
		{ TEXT("01_menu"), TEXT("Down Down Right"), 6.0 }, { TEXT("02_soir"), TEXT("Down Right Right Right"), 9.0 }, { TEXT("02b_brouillard"), TEXT("Down Down Enter"), 2.0 }, { TEXT("03_commandes"), TEXT("Escape Up Enter"), 2.0 },
		{ TEXT("04_reglages"), TEXT("Down Down Down Down Right Left Down Down Down Down Down Down Down Down Down Down Down Down Down Down Down Down Down"), 1.5 }, { TEXT("05_reglages_bas"), TEXT("Escape"), 1.5 },
		{ TEXT("06_retour"), TEXT("Up Up Up Up Enter"), 6.0 }, { TEXT("07_jeu"), TEXT("Escape"), 2.0 }, { TEXT("08_pause"), TEXT("Escape"), 2.0 }, { TEXT("09_reprise"), TEXT("Approcher"), 3.0 }, { TEXT("09b_invite"), TEXT("O"), 1.5 }, { TEXT("10_reglages_jeu"), TEXT("Escape"), 1.0 },
	};
	static const FGeste VERS_GARDEN[] = {          // -VCMenuGarden : choisir « Garden District : l'avenue » au clavier et y aller
		{ TEXT("g01_menu"), TEXT("Down Left Left Left Left"), 2.0 }, { TEXT("g02_lieu"), TEXT("Up Enter"), 45.0 }, { TEXT("g03_quartier"), TEXT(""), 2.0 },
	};
	const bool bGarden = FParse::Param(FCommandLine::Get(), TEXT("VCMenuGarden"));
	const int32 i = EtapeEssai - 2;
	if (i >= (bGarden ? int32(UE_ARRAY_COUNT(VERS_GARDEN)) : int32(UE_ARRAY_COUNT(GESTES))))
	{
		FPlatformMisc::RequestExit(false, TEXT("VCMenuEssai"));
		return;
	}
	const FGeste& Geste = bGarden ? VERS_GARDEN[i] : GESTES[i];
	R->CaptureEcran(DossierEssai / (FString(Geste.Capture) + TEXT(".png")));
	UE_LOG(LogVCMenu, Display, TEXT("essai %s : état %d, choix %d, lieu %d, nuit %d"), Geste.Capture, int32(Etat), Choix, IndexLieu, EstNuit() ? 1 : 0);
	TArray<FString> K;
	FString(Geste.Touches).ParseIntoArray(K, TEXT(" "));
	for (const FString& X : K)
	{
		if (X == TEXT("Approcher")) { ApprocherPersonne(Cast<ACharacter>(Controleur()->GetPawn())); continue; }
		if (Etat == EEtat::Jeu) { R->SimulerTouche(X); continue; }
		const FKeyEvent E(FKey(*X), FModifierKeysState(), 0, false, 0, 0);
		if (!R->EstOuvert() && Menu.IsValid()) { FSlateApplication::Get().SetKeyboardFocus(Menu, EFocusCause::SetDirectly); }
		FSlateApplication::Get().ProcessKeyDownEvent(E);
		FSlateApplication::Get().ProcessKeyUpEvent(E);
	}
	ProchainEssai = FPlatformTime::Seconds() + Geste.Attente;
	++EtapeEssai;
}
