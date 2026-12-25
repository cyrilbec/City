#include "VCDialogueSousSysteme.h"
#include "VCLevres.h"

#include "Async/Async.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Animation/AnimationAsset.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "SVCDialogueFenetre.h"
#include "SVCRecitFenetre.h"
#include "UObject/UnrealType.h"
#include "VCDialogueDll.h"
#include "VCDialogueFil.h"
#include "VCDialogueReglages.h"
#include "VCDialogueTouches.h"
#include "VCRecit.h"
#include "VCScene.h"
#include "Widgets/SViewport.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCDialogue, Log, All);

static TAutoConsoleVariable<int32> CVarLibre(TEXT("vc.dialogue.libre"), 0, TEXT("0 : dialogues écrits à choix (défaut) ; 1 : ancien dialogue libre au clavier, avec le modèle de langage."));

namespace
{
	TSharedPtr<FJsonObject> LireJson(const FString& S)
	{
		TSharedPtr<FJsonObject> O;
		TSharedRef<TJsonReader<>> R = TJsonReaderFactory<>::Create(S);
		if (!FJsonSerializer::Deserialize(R, O))
		{
			return nullptr;
		}
		return O;
	}

	FString EcrireJson(const TSharedRef<FJsonObject>& O)
	{
		FString S;
		TSharedRef<TJsonWriter<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>> W = TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&S);
		FJsonSerializer::Serialize(O, W);
		return S;
	}

	/** Erreur d'une réponse {"ok": false, "erreur": "..."} (ou la chaîne entière si illisible). */
	FString ErreurJson(const FString& S)
	{
		TSharedPtr<FJsonObject> O = LireJson(S);
		FString E;
		if (O.IsValid() && O->TryGetStringField(TEXT("erreur"), E))
		{
			return E;
		}
		return S;
	}

	/** Valeur de l'étiquette « clé=valeur » (vide si absente) ; toutes les valeurs si Toutes n'est pas nul. */
	FString Etiquette(const AActor* A, const TCHAR* Cle, TArray<FString>* Toutes = nullptr)
	{
		const FString P = FString(Cle) + TEXT("=");
		FString V;
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(P, ESearchCase::CaseSensitive))
			{
				V = S.Mid(P.Len());
				if (Toutes)
				{
					Toutes->Add(V);
				}
				else
				{
					return V;
				}
			}
		}
		return V;
	}

	/** Position des pieds d'une personne de la foule : le composant « Corps » bouge, pas la racine de l'acteur. */
	FVector PositionDe(const AActor* A)
	{
		if (const USkeletalMeshComponent* M = A->FindComponentByClass<USkeletalMeshComponent>())
		{
			return M->GetComponentLocation();
		}
		return A->GetActorLocation();
	}

	USceneComponent* Composant(AActor* A, const TCHAR* Nom)
	{
		TInlineComponentArray<USceneComponent*> Cs(A);
		for (USceneComponent* C : Cs)
		{
			if (C && C->GetFName() == FName(Nom))
			{
				return C;
			}
		}
		return nullptr;
	}

	const TCHAR* LibelleEmotion(const FString& E)
	{
		static const TMap<FString, const TCHAR*> M = {
			{TEXT("neutre"), TEXT("")}, {TEXT("bougon"), TEXT("bougon")}, {TEXT("amuse"), TEXT("amusé")}, {TEXT("mefiant"), TEXT("méfiant")},
			{TEXT("trouble"), TEXT("troublé")}, {TEXT("emu"), TEXT("ému")}, {TEXT("agace"), TEXT("agacé")}, {TEXT("chaleureux"), TEXT("chaleureux")},
			{TEXT("triste"), TEXT("triste")}, {TEXT("presse"), TEXT("pressé")}};
		const TCHAR* const* L = M.Find(E);
		return L ? *L : TEXT("");
	}

	const TCHAR* LibelleGeste(const FString& G)
	{
		static const TMap<FString, const TCHAR*> M = {
			{TEXT("aucun"), TEXT("")}, {TEXT("hoche_la_tete"), TEXT("hoche la tête")}, {TEXT("secoue_la_tete"), TEXT("secoue la tête")},
			{TEXT("detourne_le_regard"), TEXT("détourne le regard")}, {TEXT("croise_les_bras"), TEXT("croise les bras")},
			{TEXT("montre_du_doigt"), TEXT("montre du doigt")}, {TEXT("soupire"), TEXT("soupire")}, {TEXT("sourit"), TEXT("sourit")},
			{TEXT("rit"), TEXT("rit")}, {TEXT("signe_de_croix"), TEXT("fait le signe de croix")}, {TEXT("agite_les_clefs"), TEXT("fait tinter ses clés")},
			{TEXT("hausse_les_epaules"), TEXT("hausse les épaules")}, {TEXT("se_retourne"), TEXT("se retourne")}};
		const TCHAR* const* L = M.Find(G);
		return L ? *L : TEXT("");
	}

	/** Nom de rue de city.json -> nom en français (mots permis par le moteur, LIEUX_PERMIS). */
	FString RueEnFrancais(const FString& N)
	{
		static const TMap<FString, const TCHAR*> M = {
			{TEXT("Canal St"), TEXT("rue du Canal")}, {TEXT("Iberville St"), TEXT("rue d'Iberville")}, {TEXT("Bienville St"), TEXT("rue Bienville")},
			{TEXT("Conti St"), TEXT("rue Conti")}, {TEXT("St. Louis St"), TEXT("rue Saint Louis")}, {TEXT("Toulouse St"), TEXT("rue Toulouse")},
			{TEXT("St. Peter St"), TEXT("rue Saint-Pierre")}, {TEXT("St. Ann St"), TEXT("rue Sainte-Anne")}, {TEXT("Dumaine St"), TEXT("rue Dumaine")},
			{TEXT("St. Philip St"), TEXT("rue Saint-Philippe")}, {TEXT("Ursulines Ave"), TEXT("rue des Ursulines")},
			{TEXT("Governor Nicholls St"), TEXT("rue Governor Nicholls")}, {TEXT("Barracks St"), TEXT("rue Barracks")},
			{TEXT("Esplanade Ave"), TEXT("avenue Esplanade")}, {TEXT("Decatur St"), TEXT("rue Decatur")}, {TEXT("Chartres St"), TEXT("rue de Chartres")},
			{TEXT("Royal St"), TEXT("rue Royale")}, {TEXT("Bourbon St"), TEXT("rue Bourbon")}, {TEXT("Dauphine St"), TEXT("rue Dauphine")},
			{TEXT("Burgundy St"), TEXT("rue Burgundy")}, {TEXT("N Rampart St"), TEXT("rue Rampart")}, {TEXT("Orleans St"), TEXT("rue d'Orléans")}};
		const TCHAR* const* L = M.Find(N);
		return L ? FString(*L) : N;
	}

	double Maintenant()
	{
		return FPlatformTime::Seconds();
	}

	// Commandes de console (jeu et éditeur) : vc.Parler, vc.Dire <texte>, vc.FinDialogue.
	UVCDialogueSousSysteme* SousSystemeDe(UWorld* W)
	{
		UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
		return GI ? GI->GetSubsystem<UVCDialogueSousSysteme>() : nullptr;
	}

	FAutoConsoleCommandWithWorldAndArgs CmdParler(TEXT("vc.Parler"), TEXT("Aborde la personne la plus proche (comme la touche E)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W) { if (auto* S = SousSystemeDe(W)) { S->Parler(); } }));
	FAutoConsoleCommandWithWorldAndArgs CmdDire(TEXT("vc.Dire"), TEXT("vc.Dire <réplique de Camille>"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W) { if (auto* S = SousSystemeDe(W)) { S->Dire(FString::Join(A, TEXT(" "))); } }));
	FAutoConsoleCommandWithWorldAndArgs CmdFin(TEXT("vc.FinDialogue"), TEXT("Termine la conversation (souvenir enregistré)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>&, UWorld* W) { if (auto* S = SousSystemeDe(W)) { S->Fermer(); } }));
	FAutoConsoleCommandWithWorldAndArgs CmdRecit(TEXT("vc.Recit"), TEXT("vc.Recit [conversation] : dialogue écrit avec la personne la plus proche (chapitre1.json)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W) { if (auto* S = SousSystemeDe(W)) { S->OuvrirRecit(S->PersonneProche(), A.Num() ? A[0] : FString()); } }));
	FAutoConsoleCommandWithWorldAndArgs CmdPerso(TEXT("vc.ParlerA"), TEXT("vc.ParlerA <id> : personnage écrit (hippolyte, lucien, wendell, odile, delery)."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& A, UWorld* W) { if (auto* S = SousSystemeDe(W)) { if (A.Num()) { S->ParlerPersonnage(A[0]); } } }));
}

// ------------------------------------------------------------------ cycle de vie

UVCDialogueSousSysteme* UVCDialogueSousSysteme::Obtenir(const UObject* Contexte)
{
	UWorld* W = GEngine && Contexte ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
	return SousSystemeDe(W);
}

void UVCDialogueSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Dll = MakeShared<FVCDialogueDll>();
	Scene = MakeShared<FVCScene>(this);
	Recit = MakeShared<FVCRecit>(this);
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCDialogueSousSysteme::Tick), 0.f);
}

void UVCDialogueSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	bArretEnCours = true;
	Scene.Reset();
	if (Etat != EVCDialogueEtat::Libre)
	{
		Fermer();
	}
	if (Fil.IsValid())
	{
		Envoyer([this]()
		{
			if (Cerveau)
			{
				Dll->CerveauLiberer(Cerveau);
				Cerveau = nullptr;
			}
		});
		Fil->Arreter();   // attend la fin des travaux (mémoire enregistrée, modèle libéré)
		Fil.Reset();
	}
	if (Fenetre.IsValid())
	{
		if (UGameViewportClient* V = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr)
		{
			V->RemoveViewportWidgetContent(Fenetre.ToSharedRef());
		}
		Fenetre.Reset();
	}
	if (RecitFenetre.IsValid())
	{
		if (UGameViewportClient* V = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr)
		{
			V->RemoveViewportWidgetContent(RecitFenetre.ToSharedRef());
		}
		RecitFenetre.Reset();
	}
	Recit.Reset();
	Super::Deinitialize();
}

void UVCDialogueSousSysteme::Envoyer(TUniqueFunction<void()> Travail)
{
	if (!Fil.IsValid())
	{
		Fil = MakeShared<FVCDialogueFil>();
	}
	++TravauxEnCours;
	Fil->Envoyer([this, T = MoveTemp(Travail)]() mutable
	{
		T();
		--TravauxEnCours;
	});
}

bool UVCDialogueSousSysteme::EstOccupe() const
{
	return TravauxEnCours.load() > 0;
}

void UVCDialogueSousSysteme::Installer()
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	if (!W || !W->IsGameWorld())
	{
		return;
	}
	UGameViewportClient* V = GI->GetGameViewportClient();
	if (V && !Fenetre.IsValid())
	{
		Fenetre = SNew(SVCDialogueFenetre).SousSysteme(this);
		Fenetre->SetVisibility(EVisibility::SelfHitTestInvisible);
		V->AddViewportWidgetContent(Fenetre.ToSharedRef(), 40);
		SAssignNew(RecitFenetre, SVCRecitFenetre, this);
		RecitFenetre->SetVisibility(EVisibility::HitTestInvisible);
		V->AddViewportWidgetContent(RecitFenetre.ToSharedRef(), 41);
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
		Touches = W->SpawnActor<AVCDialogueTouches>(P);
	}
	if (Touches.IsValid())
	{
		Touches->Brancher(PC);
	}
}

void UVCDialogueSousSysteme::LirePartiel()
{
	if (!bModeleCharge || !Dll.IsValid() || !Dll->EstOuverte())
	{
		return;
	}
	// Cerveau n'est écrit que par le fil de travail, avant bModeleCharge ; il ne change plus jusqu'à Deinitialize.
	const FString Res = Dll->Partiel(Cerveau);
	TSharedPtr<FJsonObject> O = LireJson(Res);
	bool bOk = false, bActif = false;
	if (!O.IsValid() || !O->TryGetBoolField(TEXT("ok"), bOk) || !bOk || !O->TryGetBoolField(TEXT("actif"), bActif) || !bActif)
	{
		return;   // pas de calcul en cours : le texte affiché (ou « … ») reste
	}
	FString Sorte;
	O->TryGetStringField(TEXT("sorte"), Sorte);
	if (Sorte != TEXT("replique"))
	{
		return;
	}
	double Version = 0.0;
	O->TryGetNumberField(TEXT("version"), Version);
	if (uint64(Version) == VersionPartiel)
	{
		return;   // rien de nouveau
	}
	VersionPartiel = uint64(Version);
	bool bRecommence = false;
	O->TryGetBoolField(TEXT("recommence"), bRecommence);
	double Gen = 0.0;
	O->TryGetNumberField(TEXT("generation"), Gen);
	FString Texte;
	O->TryGetStringField(TEXT("texte"), Texte);
	if (bRecommence || int32(Gen) != GenerationPartielle)
	{
		GenerationPartielle = int32(Gen);
		if (bRecommence)
		{
			TextePartiel.Reset();   // la réplique est refaite : le début affiché est effacé
		}
	}
	if (Texte.IsEmpty() && !TextePartiel.IsEmpty() && !bRecommence)
	{
		return;
	}
	if (!Texte.IsEmpty() && TempsPremierMot < 0.0)
	{
		TempsPremierMot = Maintenant();
		DelaiPremierMotMesure = TempsPremierMot - TempsDire;
		UE_LOG(LogVCDialogue, Log, TEXT("premier mot affiché %.1f s après la réplique"), DelaiPremierMotMesure);
	}
	if (Texte != TextePartiel)
	{
		ReplicPartielle(Texte);
	}
}

bool UVCDialogueSousSysteme::Tick(float Dt)
{
	Installer();
	const double T = Maintenant();
	if (Etat == EVCDialogueEtat::Calcul && T - TempsPartiel > 1.0 / 12.0)
	{
		TempsPartiel = T;
		LirePartiel();
	}
	if (bRecit && Recit.IsValid())
	{
		Recit->Tick(Dt);
	}
	if (Scene.IsValid())
	{
		Scene->Tick(Dt);
		// la scène a fini de ramener les passants : seulement alors leur chemin reprend
		if (Etat == EVCDialogueEtat::Libre && !Scene->EstActive() && EtatsArret.Num() > 0)
		{
			RelacherInterlocuteur();
		}
	}
	if (Etat == EVCDialogueEtat::Libre && T - TempsProche > 0.2)
	{
		TempsProche = T;
		Proche = PersonneProche();
	}
	if (Etat == EVCDialogueEtat::Adieu && T > TempsAdieu)
	{
		Fermer();
	}
	if (!Message.IsEmpty() && T > TempsMessage)
	{
		Message.Reset();
	}
	return true;
}

// ------------------------------------------------------------------ recherche de la personne abordée

APawn* UVCDialogueSousSysteme::Promeneur() const
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = W ? GI->GetFirstLocalPlayerController(W) : nullptr;
	return PC ? PC->GetPawn() : nullptr;
}

AActor* UVCDialogueSousSysteme::PersonneProche()
{
	APawn* P = Promeneur();
	UWorld* W = P ? P->GetWorld() : nullptr;
	if (!W)
	{
		return nullptr;
	}
	const double T = Maintenant();
	if (MondeEtiquetes.Get() != W || T - TempsEtiquetes > 2.0)
	{
		// les cases du monde partitionné se chargent et se déchargent : la liste est refaite toutes les 2 s
		MondeEtiquetes = W;
		TempsEtiquetes = T;
		Etiquetes.Reset();
		for (TActorIterator<AActor> It(W); It; ++It)
		{
			if (It->ActorHasTag(TEXT("VC_Dialogue")))
			{
				Etiquetes.Add(*It);
			}
		}
	}
	const float Portee = GetDefault<UVCDialogueReglages>()->DistanceParler;
	const FVector O = P->GetActorLocation();
	const FVector2D Av(P->GetActorForwardVector());
	FVector2D Cam = Av;
	if (const AController* C = P->GetController())
	{
		Cam = FVector2D(C->GetControlRotation().Vector());
	}
	const FVector2D AvN = Av.GetSafeNormal(), CamN = Cam.GetSafeNormal();
	AActor* Meilleur = nullptr;
	float Score = TNumericLimits<float>::Max();
	for (const TWeakObjectPtr<AActor>& WA : Etiquetes)
	{
		AActor* A = WA.Get();
		if (!A || A->IsHidden() || (A->ActorHasTag(TEXT("vc_histoire")) && Etiquette(A, TEXT("vc_recit")).IsEmpty()))
		{
			continue;
		}
		const FVector Q = PositionDe(A);
		// pieds de la personne contre centre de la capsule du promeneur : écart vertical toléré de 2 m (marches, bancs)
		if (FMath::Abs(Q.Z - O.Z) > 200.f)
		{
			continue;
		}
		const FVector2D D(Q.X - O.X, Q.Y - O.Y);
		const float L = D.Size();
		if (L > Portee || L < 1.f)
		{
			continue;
		}
		const FVector2D U = D / L;
		const float Devant = FMath::Max(FVector2D::DotProduct(U, AvN), FVector2D::DotProduct(U, CamN));
		if (Devant < 0.25f)   // à peu près devant (75 degrés de part et d'autre du regard ou du corps)
		{
			continue;
		}
		const float S = L * (2.f - Devant);
		if (S < Score)
		{
			Score = S;
			Meilleur = A;
		}
	}
	return Meilleur;
}

// ------------------------------------------------------------------ ouverture

bool UVCDialogueSousSysteme::Parler()
{
	if (Etat != EVCDialogueEtat::Libre || bClavierBloque)
	{
		return false;
	}
	AActor* A = PersonneProche();
	if (!A)
	{
		Message = TEXT("Personne à qui parler ici.");
		TempsMessage = Maintenant() + 2.0;
		return false;
	}
	return ParlerA(A);
}

bool UVCDialogueSousSysteme::ParlerA(AActor* Acteur)
{
	if (!Acteur || !Acteur->ActorHasTag(TEXT("VC_Dialogue")))
	{
		return false;
	}
	return CVarLibre.GetValueOnGameThread() ? OuvrirConversation(Acteur, FString()) : OuvrirRecit(Acteur, FString());
}

// ------------------------------------------------------------------ dialogues écrits

bool UVCDialogueSousSysteme::OuvrirRecit(AActor* Acteur, const FString& Id)
{
	if (Etat != EVCDialogueEtat::Libre || !Acteur || !Recit.IsValid() || (Scene.IsValid() && Scene->EstActive()))
	{
		return false;
	}
	const FString C = Id.IsEmpty() ? Recit->Pour(Acteur) : Id;
	if (!Recit->Existe(C))
	{
		UE_LOG(LogVCDialogue, Warning, TEXT("aucun dialogue écrit « %s »"), *C);
		return false;
	}
	bEssai = false;
	bRecit = true;
	++Generation;
	Etat = EVCDialogueEtat::Attente;
	NomAffiche.Reset();
	FicheJson.Reset();
	DerniereReplique.Reset();
	DernierTour = FVCDialogueTour();
	NombreDeTours = 0;
	DerniereErreur.Reset();
	IdConversation = C;
	Sauvegarde.Reset();
	Recit->Commencer(C, Acteur);
	ArreterInterlocuteur(Acteur, Etiquette(Acteur, TEXT("vc_activite")));
	ModeSaisie(true);
	return true;
}

void UVCDialogueSousSysteme::JouerReplique(bool bCamille, const FString& Texte, const FString& Emotion, const FString& Geste)
{
	if (bCamille)
	{
		DerniereReplique = Texte;
		if (Scene.IsValid())
		{
			Scene->SurRepliqueCamille(Texte);
		}
		return;
	}
	FVCDialogueTour T;
	T.Texte = Texte;
	T.Emotion = Emotion;
	T.Geste = Geste.IsEmpty() ? FString(TEXT("aucun")) : Geste;
	AppliquerTour(T);
}

void UVCDialogueSousSysteme::SurChoix(bool bOuvert)
{
	UGameInstance* GI = GetGameInstance();
	if (APlayerController* PC = GI && GI->GetWorld() ? GI->GetFirstLocalPlayerController(GI->GetWorld()) : nullptr)
	{
		PC->SetShowMouseCursor(bOuvert);
	}
}

void UVCDialogueSousSysteme::RecitFichierSouvenirs(const FString& F) { if (Recit.IsValid()) { Recit->FichierSouvenirs(F); } }
void UVCDialogueSousSysteme::RecitCharger(const FString& F, const FString& Prefixe) { if (Recit.IsValid()) { Recit->Charger(F, Prefixe); } }
FString UVCDialogueSousSysteme::RecitAccorder(const FString& T) { return FVCRecit::Accorder(T); }
void UVCDialogueSousSysteme::RecitOublier() { if (Recit.IsValid()) { Recit->Oublier(); } }
bool UVCDialogueSousSysteme::RecitSouvenir(const FString& X) const { return Recit.IsValid() && Recit->Souvenir(X); }
void UVCDialogueSousSysteme::RecitRetenir(const FString& X) { if (Recit.IsValid()) { Recit->Retenir(X); } }
int32 UVCDialogueSousSysteme::RecitTermines() const { return Recit.IsValid() ? Recit->Termines() : 0; }
FString UVCDialogueSousSysteme::RecitDernier() const { return Recit.IsValid() ? Recit->DernierTermine() : FString(); }
bool UVCDialogueSousSysteme::RecitEnChoix(int32& Nombre, int32& Sel) const
{
	Nombre = Recit.IsValid() ? Recit->Choix().Num() : 0;
	Sel = Recit.IsValid() ? Recit->Selection() : 0;
	return Recit.IsValid() && Recit->EnChoix();
}

void UVCDialogueSousSysteme::DonnerParole(const FString& Qui)
{
	if (!Scene.IsValid() || !Scene->EstActive() || Qui.IsEmpty())
	{
		return;
	}
	const FName T(*(TEXT("vc_qui=") + Qui));
	for (const FArret& St : EtatsArret)
	{
		if (AActor* A = St.Acteur.Get(); A && A->ActorHasTag(T))
		{
			Scene->DonnerParole(A);
			return;
		}
	}
}

void UVCDialogueSousSysteme::DonnerLevres(const FString& Qui, const TArray<float>& Env)
{
	const FName T(*(TEXT("vc_qui=") + Qui));
	for (const FArret& St : EtatsArret)
	{
		if (AActor* A = St.Acteur.Get(); A && A->ActorHasTag(T)) { FVCLevres::Parler(A, Env); return; }
	}
	if (Scene.IsValid() && Scene->EstActive()) { FVCLevres::Parler(Scene->Principal(), Env); }
}

void UVCDialogueSousSysteme::RecitPasser() { if (Recit.IsValid()) { Recit->Passer(); } }
void UVCDialogueSousSysteme::RecitChoisir(int32 i) { if (Recit.IsValid()) { Recit->Valider(i); } }
FString UVCDialogueSousSysteme::RecitEtat() const { return Recit.IsValid() && Recit->EstActif() ? Recit->Etat() : FString(); }

bool UVCDialogueSousSysteme::ParlerPersonnage(const FString& Id, AActor* Acteur)
{
	return OuvrirConversation(Acteur, Id);
}

FString UVCDialogueSousSysteme::DossierPartie() const
{
	return GetDefault<UVCDialogueReglages>()->DossierPartie();
}

bool UVCDialogueSousSysteme::OuvrirConversation(AActor* Acteur, const FString& IdPersonnage)
{
	if (Etat != EVCDialogueEtat::Libre || (Scene.IsValid() && Scene->EstActive()))
	{
		return false;
	}
	bEssai = false;
	const UVCDialogueReglages* R = GetDefault<UVCDialogueReglages>();
	const FString Dossier = DossierPartie();
	IFileManager::Get().MakeDirectory(*Dossier, true);

	// ce que le fil de travail recevra (copié : il ne lit rien du jeu)
	struct FDemande
	{
		bool bPassant = true;
		uint64 Graine = 0;
		FString Activite, Profil, Apparence, Fiche, Sauvegarde, CheminDll, CheminModele, Llama;
		uint32 Couches = 0;
		uint32 Fils = 4;
		FString Situation;
	};
	FDemande D;
	D.CheminDll = R->Dll();
	D.CheminModele = R->Modele();
	D.Llama = R->Llama();
	D.Couches = uint32(FMath::Max(0, R->Couches()));
	D.Fils = uint32(R->NombreDeFils());
	FString Activite;
	if (IdPersonnage.IsEmpty())
	{
		const FString G = Etiquette(Acteur, TEXT("vc_graine"));
		if (G.IsEmpty())
		{
			Erreur(TEXT("ce passant n'a pas d'étiquette vc_graine"));
			return false;
		}
		D.Graine = FCString::Strtoui64(*G, nullptr, 10);
		D.Activite = Activite = Etiquette(Acteur, TEXT("vc_activite"));
		D.Profil = Etiquette(Acteur, TEXT("vc_profil"));
		TSharedRef<FJsonObject> Ap = MakeShared<FJsonObject>();
		const FString Sexe = Etiquette(Acteur, TEXT("vc_sexe"));
		const FString Perso = Etiquette(Acteur, TEXT("vc_personnage"));
		if (!Sexe.IsEmpty())
		{
			Ap->SetStringField(TEXT("sexe"), Sexe);
		}
		if (!Perso.IsEmpty())
		{
			Ap->SetStringField(TEXT("personnage"), Perso);
		}
		TArray<FString> Objets;
		Etiquette(Acteur, TEXT("vc_objet"), &Objets);
		TArray<TSharedPtr<FJsonValue>> Vo;
		for (const FString& O : Objets)
		{
			Vo.Add(MakeShared<FJsonValueString>(O));
		}
		Ap->SetArrayField(TEXT("objets"), Vo);
		D.Apparence = EcrireJson(Ap);
		IdConversation = FString::Printf(TEXT("passant_%llu"), D.Graine);
	}
	else
	{
		D.bPassant = false;
		const FString F = R->Personnages() / (IdPersonnage + TEXT(".json"));
		if (!FFileHelper::LoadFileToString(D.Fiche, *F))
		{
			Erreur(FString::Printf(TEXT("fiche introuvable : %s"), *F));
			return false;
		}
		IdConversation = IdPersonnage;
		Activite = Acteur ? Etiquette(Acteur, TEXT("vc_activite")) : FString();
	}
	D.Sauvegarde = Sauvegarde = Dossier / (IdConversation + TEXT(".json"));
	D.Situation = SituationJson();   // pour la préparation (calculée dans le fil du jeu, lue par le fil de travail)

	++Generation;
	const int32 Gen = Generation;
	Etat = (bModeleCharge || EstModeleCharge()) ? EVCDialogueEtat::Ouverture : EVCDialogueEtat::Chargement;
	NomAffiche = TEXT("…");
	FicheJson.Reset();
	DerniereReplique.Reset();
	DernierTour = FVCDialogueTour();
	NombreDeTours = 0;
	DerniereErreur.Reset();
	if (Acteur)
	{
		ArreterInterlocuteur(Acteur, Activite);
	}
	ModeSaisie(true);
	UE_LOG(LogVCDialogue, Log, TEXT("conversation avec %s (%s), sauvegarde %s"), *IdConversation, Acteur ? *Acteur->GetName() : TEXT("-"), *Sauvegarde);

	TWeakObjectPtr<UVCDialogueSousSysteme> Moi(this);
	Envoyer([this, Moi, Gen, D = MoveTemp(D)]()
	{
		// fil de travail
		FString Err;
		const double T0 = Maintenant();
		const bool bDejaCharge = Cerveau != nullptr;
		if (!bDejaCharge)
		{
			if (!D.Llama.IsEmpty() && FPaths::DirectoryExists(D.Llama))
			{
				FPlatformMisc::SetEnvironmentVar(TEXT("VC_LLAMA"), *D.Llama);
			}
			if (Dll->Ouvrir(D.CheminDll, Err))
			{
				Cerveau = Dll->CerveauCharger(D.CheminModele, D.Couches, D.Fils, Err);
				if (!Cerveau)
				{
					Err = ErreurJson(Err);
				}
			}
		}
		const float DureeCh = bDejaCharge ? -1.f : float(Maintenant() - T0);
		void* C = nullptr;
		FString Fiche;
		if (Cerveau)
		{
			if (Conv)   // ne devrait pas arriver : une fermeture précède toujours une ouverture
			{
				Dll->Fermer(Cerveau, Conv);
				Conv = nullptr;
			}
			C = D.bPassant ? Dll->OuvrirPassant(D.Graine, D.Activite, D.Profil, D.Apparence, D.Sauvegarde)
			               : Dll->OuvrirPersonnage(D.Fiche, D.Sauvegarde, Err);
			if (C)
			{
				Conv = C;
				Fiche = Dll->Fiche(C);
			}
			else if (Err.IsEmpty())
			{
				Err = TEXT("conversation non ouverte");
			}
			else
			{
				Err = ErreurJson(Err);
			}
		}
		const bool bCerveau = Cerveau != nullptr;
		AsyncTask(ENamedThreads::GameThread, [Moi, Gen, Err, Fiche, DureeCh, bCerveau, bOk = (C != nullptr)]()
		{
			UVCDialogueSousSysteme* S = Moi.Get();
			if (!S)
			{
				return;
			}
			if (bCerveau && !S->bModeleCharge)
			{
				S->bModeleCharge = true;
				S->DureeChargement = DureeCh;
				UE_LOG(LogVCDialogue, Log, TEXT("modèle chargé en %.1f s"), DureeCh);
			}
			if (Gen != S->Generation)
			{
				return;   // conversation abandonnée pendant le chargement : la fermeture suit dans la file
			}
			if (!bOk)
			{
				S->Erreur(Err);
				S->Fermer();
				return;
			}
			S->FicheJson = Fiche;
			TSharedPtr<FJsonObject> O = LireJson(Fiche);
			const TSharedPtr<FJsonObject>* F = nullptr;
			if (O.IsValid() && O->TryGetObjectField(TEXT("fiche"), F))
			{
				const FString Nom = (*F)->GetStringField(TEXT("nom"));
				const int32 Age = int32((*F)->GetNumberField(TEXT("age")));
				const FString Role = (*F)->GetStringField(TEXT("role"));
				S->NomAffiche = Age > 0 ? FString::Printf(TEXT("%s, %d ans — %s"), *Nom, Age, *Role) : FString::Printf(TEXT("%s — %s"), *Nom, *Role);
			}
			S->Etat = EVCDialogueEtat::Attente;
			if (S->Fenetre.IsValid())
			{
				S->Fenetre->FocaliserSaisie();
			}
			S->ModeSaisie(true);
			UE_LOG(LogVCDialogue, Log, TEXT("fiche : %s"), *Fiche);
			S->SurOuverture.Broadcast(Fiche);
		});
		// Préparation (fiche, consignes et échanges calculés d'avance) pendant que Camille s'approche et tape : le fil de travail
		// est unique, donc une réplique envoyée avant la fin attend son tour et n'est pas perdue.
		if (C && Gen == Generation.load())
		{
			const double TP = Maintenant();
			const FString Prep = Dll->Preparer(Cerveau, C, D.Situation);
			UE_LOG(LogVCDialogue, Log, TEXT("préparation en %.1f s : %s"), float(Maintenant() - TP), *Prep);
		}
	});
	return true;
}

// ------------------------------------------------------------------ répliques

bool UVCDialogueSousSysteme::Saisie(const FString& Texte)
{
	const FString R = Texte.TrimStartAndEnd();
	const bool bFin = R.Equals(TEXT("fin"), ESearchCase::IgnoreCase) || R.Equals(TEXT("/fin"), ESearchCase::IgnoreCase);
	if (bClavierBloque)
	{
		return false;
	}
	if (!bFin && Etat != EVCDialogueEtat::Attente)
	{
		return false;
	}
	if (!bFin && Scene.IsValid() && Scene->EstActive() && !Scene->EstPrete())
	{
		return false;   // Camille n'est pas encore arrivée devant lui : la ligne reste dans le champ
	}
	Dire(R);
	return true;
}

void UVCDialogueSousSysteme::Dire(const FString& Replique)
{
	const FString R = Replique.TrimStartAndEnd();
	if (R.IsEmpty())
	{
		return;
	}
	if (R.Equals(TEXT("fin"), ESearchCase::IgnoreCase) || R.Equals(TEXT("/fin"), ESearchCase::IgnoreCase))
	{
		Fermer();
		return;
	}
	if (Etat != EVCDialogueEtat::Attente)
	{
		return;
	}
	DerniereReplique = R;
	TextePartiel.Reset();
	TempsDire = Maintenant();
	TempsPremierMot = -1.0;
	DelaiPremierMotMesure = -1.0;
	TempsPartiel = TempsDire;
	GenerationPartielle = 0;
	Etat = EVCDialogueEtat::Calcul;
	if (Scene.IsValid())
	{
		Scene->SurRepliqueCamille(R);
	}
	if (bEssai)
	{
		FVCDialogueTour Tour;
		if (ToursEssai.Num() > 0)
		{
			Tour = ToursEssai[0];
			ToursEssai.RemoveAt(0);
		}
		else
		{
			Tour.Texte = TEXT("Hm. Si vous le dites.");
			Tour.Emotion = TEXT("neutre");
		}
		Tour.Duree = DelaiEssai;
		const int32 GenE = Generation;
		TWeakObjectPtr<UVCDialogueSousSysteme> MoiE(this);
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([MoiE, GenE, Tour](float)
		{
			if (UVCDialogueSousSysteme* S = MoiE.Get(); S && S->Generation == GenE && S->Etat == EVCDialogueEtat::Calcul)
			{
				S->AppliquerTour(Tour);
			}
			return false;
		}), FMath::Max(DelaiEssai, 0.01f));
		return;
	}
	const FString Sit = SituationJson();
	const int32 Gen = Generation;
	UE_LOG(LogVCDialogue, Log, TEXT("Camille : %s | situation %s"), *R, *Sit);
	TWeakObjectPtr<UVCDialogueSousSysteme> Moi(this);
	Envoyer([this, Moi, Gen, Sit, R]()
	{
		const double T0 = Maintenant();
		const FString Res = (Cerveau && Conv) ? Dll->Dire(Cerveau, Conv, Sit, R) : FString(TEXT("{\"ok\": false, \"erreur\": \"aucune conversation\"}"));
		const float Dt = float(Maintenant() - T0);
		AsyncTask(ENamedThreads::GameThread, [Moi, Gen, Res, Dt]()
		{
			UVCDialogueSousSysteme* S = Moi.Get();
			if (!S || Gen != S->Generation)
			{
				return;
			}
			TSharedPtr<FJsonObject> O = LireJson(Res);
			const TSharedPtr<FJsonObject>* T = nullptr;
			bool bOk = false;
			if (!O.IsValid() || !O->TryGetBoolField(TEXT("ok"), bOk) || !bOk || !O->TryGetObjectField(TEXT("tour"), T))
			{
				S->Erreur(ErreurJson(Res));
				S->Etat = EVCDialogueEtat::Attente;
				return;
			}
			FVCDialogueTour Tour;
			(*T)->TryGetStringField(TEXT("texte"), Tour.Texte);
			(*T)->TryGetStringField(TEXT("emotion"), Tour.Emotion);
			(*T)->TryGetStringField(TEXT("geste"), Tour.Geste);
			(*T)->TryGetStringField(TEXT("camille"), Tour.Jugement);
			(*T)->TryGetStringArrayField(TEXT("nouveaux_faits"), Tour.NouveauxFaits);
			(*T)->TryGetNumberField(TEXT("confiance_avant"), Tour.ConfianceAvant);
			(*T)->TryGetNumberField(TEXT("confiance_apres"), Tour.ConfianceApres);
			(*T)->TryGetBoolField(TEXT("fin"), Tour.bFin);
			Tour.Duree = Dt;
			UE_LOG(LogVCDialogue, Log, TEXT("réponse en %.1f s (%s, %s, %s, confiance %d -> %d%s) : %s"), Dt, *Tour.Jugement, *Tour.Emotion, *Tour.Geste,
				Tour.ConfianceAvant, Tour.ConfianceApres, Tour.bFin ? TEXT(", fin") : TEXT(""), *Tour.Texte);
			S->AppliquerTour(Tour);
		});
	});
}

void UVCDialogueSousSysteme::AppliquerTour(const FVCDialogueTour& Tour)
{
	TextePartiel.Reset();
	DernierTour = Tour;
	++NombreDeTours;
	if (Tour.bFin)
	{
		Etat = EVCDialogueEtat::Adieu;
		TempsAdieu = Maintenant() + 6.0;
	}
	else
	{
		Etat = EVCDialogueEtat::Attente;
	}
	if (Scene.IsValid())
	{
		Scene->SurTour(Tour);
	}
	SurTour.Broadcast(Tour);
}

void UVCDialogueSousSysteme::ReplicPartielle(const FString& Texte)
{
	if (Etat != EVCDialogueEtat::Calcul)
	{
		return;
	}
	TextePartiel = Texte;
	if (Scene.IsValid())
	{
		Scene->SurTextePartiel(Texte);
	}
}

// ------------------------------------------------------------------ essais sans moteur

bool UVCDialogueSousSysteme::OuvrirEssai(AActor* Acteur)
{
	if (Etat != EVCDialogueEtat::Libre || !Acteur || (Scene.IsValid() && Scene->EstActive()))
	{
		return false;
	}
	bEssai = true;
	++Generation;
	Etat = EVCDialogueEtat::Attente;
	NomAffiche = TEXT("Essai de mise en scène");
	FicheJson.Reset();
	DerniereReplique.Reset();
	DernierTour = FVCDialogueTour();
	NombreDeTours = 0;
	DerniereErreur.Reset();
	IdConversation = TEXT("essai");
	Sauvegarde.Reset();
	ArreterInterlocuteur(Acteur, Etiquette(Acteur, TEXT("vc_activite")));
	ModeSaisie(true);
	return true;
}

void UVCDialogueSousSysteme::ProgrammerTour(const FString& Texte, const FString& Emotion, const FString& Geste, bool bFin)
{
	FVCDialogueTour T;
	T.Texte = Texte;
	T.Emotion = Emotion;
	T.Geste = Geste;
	T.bFin = bFin;
	ToursEssai.Add(T);
}

void UVCDialogueSousSysteme::ScenePlan(int32 Plan) { if (Scene.IsValid()) { Scene->ForcerPlan(Plan); } }
void UVCDialogueSousSysteme::SceneGeste(const FString& Id) { if (Scene.IsValid()) { Scene->RejouerGeste(Id); } }
void UVCDialogueSousSysteme::SceneExpression(const FString& Emotion, const FString& Geste) { if (Scene.IsValid()) { Scene->ForcerExpression(Emotion, Geste); } }
void UVCDialogueSousSysteme::SceneEssaiOs(int32 Role, float Lacet, float Tangage, float Roulis) { if (Scene.IsValid()) { Scene->EssaiOs(Role, Lacet, Tangage, Roulis); } }
FString UVCDialogueSousSysteme::SceneResume() const { return Scene.IsValid() ? Scene->Resume() : FString(); }
bool UVCDialogueSousSysteme::SceneEstPrete() const { return Scene.IsValid() && Scene->EstPrete(); }

// ------------------------------------------------------------------ fermeture

void UVCDialogueSousSysteme::Fermer()
{
	if (Etat == EVCDialogueEtat::Libre)
	{
		return;
	}
	Etat = EVCDialogueEtat::Libre;
	++Generation;
	if (Scene.IsValid() && Scene->EstActive() && !bArretEnCours)
	{
		Scene->Fermer(true);   // les passants sont relâchés quand la scène a fini (Tick)
	}
	else
	{
		RelacherInterlocuteur();
	}
	ModeSaisie(false);
	Message.Reset();
	if (bRecit)
	{
		bRecit = false;
		if (Recit.IsValid())
		{
			Recit->Arreter();
		}
		SurFermeture.Broadcast(FString());
		return;
	}
	TWeakObjectPtr<UVCDialogueSousSysteme> Moi(this);
	const FString Fichier = Sauvegarde;
	Envoyer([this, Moi, Fichier]()
	{
		if (!Conv)
		{
			return;
		}
		const double T0 = Maintenant();
		const FString Res = Cerveau ? Dll->Fermer(Cerveau, Conv) : FString();
		Conv = nullptr;
		const float Dt = float(Maintenant() - T0);
		AsyncTask(ENamedThreads::GameThread, [Moi, Res, Dt, Fichier]()
		{
			if (UVCDialogueSousSysteme* S = Moi.Get())
			{
				S->MemoireFermeture = Res;
				++S->NombreDeFermetures;
				const bool bEcrit = FPaths::FileExists(Fichier);
				S->Message = bEcrit ? TEXT("Souvenir enregistré.") : TEXT("Mémoire non enregistrée.");
				S->TempsMessage = Maintenant() + 3.0;
				UE_LOG(LogVCDialogue, Log, TEXT("conversation fermée en %.1f s (%s : %s) : %s"), Dt, *Fichier, bEcrit ? TEXT("écrite") : TEXT("ABSENTE"), *Res);
				S->SurFermeture.Broadcast(Res);
			}
		});
	});
}

void UVCDialogueSousSysteme::Erreur(const FString& M)
{
	DerniereErreur = M;
	Message = FString::Printf(TEXT("Dialogue : %s"), *M);
	TempsMessage = Maintenant() + 8.0;
	UE_LOG(LogVCDialogue, Warning, TEXT("%s"), *M);
	SurErreur.Broadcast(M);
}

// ------------------------------------------------------------------ le passant s'arrête et se tourne vers Camille

void UVCDialogueSousSysteme::ArreterInterlocuteur(AActor* A, const FString& Activite)
{
	RelacherInterlocuteur();
	Interlocuteur = A;
	TArray<AActor*> Groupe = {A};
	const FString Gid = Etiquette(A, TEXT("vc_groupe"));
	if (!Gid.IsEmpty())
	{
		// un groupe fait les mêmes calculs sur le même chemin : tous s'arrêtent, sinon il se disloque
		for (const TWeakObjectPtr<AActor>& W : Etiquetes)
		{
			if (AActor* B = W.Get(); B && B != A && Etiquette(B, TEXT("vc_groupe")) == Gid)
			{
				Groupe.Add(B);
			}
		}
	}
	for (AActor* B : Groupe)
	{
		FArret St;
		St.Acteur = B;
		St.bTick = B->IsActorTickEnabled();
		B->SetActorTickEnabled(false);
		const bool bMarcheur = B->FindComponentByClass<USplineComponent>() != nullptr;
		if (bMarcheur)
		{
			// il joue son attente (AnimArret) ; EnMarche faux : son Tick relancera la marche au départ
			UClass* C = B->GetClass();
			if (FBoolProperty* En = FindFProperty<FBoolProperty>(C, TEXT("EnMarche")))
			{
				const bool bMarchait = En->GetPropertyValue_InContainer(B);
				if (bMarchait)
				{
					if (FObjectProperty* Ar = FindFProperty<FObjectProperty>(C, TEXT("AnimArret")))
					{
						if (UAnimationAsset* Anim = Cast<UAnimationAsset>(Ar->GetObjectPropertyValue_InContainer(B)))
						{
							if (USkeletalMeshComponent* M = B->FindComponentByClass<USkeletalMeshComponent>())
							{
								M->PlayAnimation(Anim, true);
							}
						}
					}
				}
				En->SetPropertyValue_InContainer(B, false);
			}
		}
		// le pivot n'est plus instantané : la scène (VCScene) tourne la tête, puis le corps par petits pas ;
		// un acteur sans chemin retrouve son cap d'origine au relâchement
		if (!bMarcheur)
		{
			St.Rotation = B->GetActorRotation();
			St.bActeurTourne = true;
		}
		EtatsArret.Add(St);
	}
	// Camille s'approche et se tourne vers lui, les passants se tournent vers elle : mise en scène (VCScene)
	if (Scene.IsValid())
	{
		Scene->Ouvrir(A, Groupe, Activite);
	}
}

void UVCDialogueSousSysteme::RelacherInterlocuteur()
{
	if (bArretEnCours)
	{
		EtatsArret.Reset();
		return;
	}
	for (FArret& St : EtatsArret)
	{
		if (AActor* B = St.Acteur.Get())
		{
			if (St.bActeurTourne)
			{
				B->SetActorRotation(St.Rotation);
			}
			B->SetActorTickEnabled(St.bTick);
		}
	}
	EtatsArret.Reset();
	Interlocuteur.Reset();
}

void UVCDialogueSousSysteme::ModeSaisie(bool bActif)
{
	if (bArretEnCours)
	{
		return;
	}
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = W ? GI->GetFirstLocalPlayerController(W) : nullptr;
	if (!PC)
	{
		return;
	}
	if (RecitFenetre.IsValid())
	{
		RecitFenetre->SetVisibility(bActif && bRecit ? EVisibility::Visible : EVisibility::HitTestInvisible);
	}
	if (bActif && bRecit && RecitFenetre.IsValid())
	{
		FInputModeUIOnly M;
		M.SetWidgetToFocus(RecitFenetre);
		M.SetLockMouseToViewportBehavior(EMouseLockMode::LockOnCapture);
		PC->SetInputMode(M);
		PC->SetShowMouseCursor(false);
	}
	else if (bActif && Fenetre.IsValid())
	{
		// tout le clavier va à l'interface : ZQSD s'écrivent dans la réplique au lieu de faire marcher Camille
		FInputModeUIOnly M;
		TSharedPtr<SWidget> Cible = Etat == EVCDialogueEtat::Attente ? Fenetre->GetSaisie() : TSharedPtr<SWidget>(Fenetre);
		M.SetWidgetToFocus(Cible);
		M.SetLockMouseToViewportBehavior(EMouseLockMode::LockOnCapture);
		PC->SetInputMode(M);
		PC->SetShowMouseCursor(false);
	}
	else if (!bActif)
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->FlushPressedKeys();
	}
}

// ------------------------------------------------------------------ situation

void UVCDialogueSousSysteme::ReglerMoment(const FString& Jour, int32 JourDeJeu, const FString& Heure)
{
	JourForce = Jour;
	JourDeJeuForce = JourDeJeu;
	HeureForcee = Heure;
}

float UVCDialogueSousSysteme::Nuit() const
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	if (!W)
	{
		return 0.f;
	}
	static TWeakObjectPtr<UMaterialParameterCollection> Mpc;
	if (!Mpc.IsValid())
	{
		Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"));
	}
	float V = 0.f;
	if (Mpc.IsValid())
	{
		if (UMaterialParameterCollectionInstance* I = W->GetParameterCollectionInstance(Mpc.Get()))
		{
			I->GetScalarParameterValue(TEXT("Nuit"), V);
		}
	}
	return V;
}

void UVCDialogueSousSysteme::ChargerVille()
{
	if (bVilleChargee)
	{
		return;
	}
	bVilleChargee = true;
	const FString D = GetDefault<UVCDialogueReglages>()->Ville();
	FString Txt;
	if (FFileHelper::LoadFileToString(Txt, *(D / TEXT("city.json"))))
	{
		TSharedPtr<FJsonObject> O = LireJson(Txt);
		const TArray<TSharedPtr<FJsonValue>>* Cl = nullptr;
		if (O.IsValid() && O->TryGetArrayField(TEXT("centerlines"), Cl))
		{
			for (const TSharedPtr<FJsonValue>& V : *Cl)
			{
				const TSharedPtr<FJsonObject> L = V->AsObject();
				const TArray<TSharedPtr<FJsonValue>>* Pts = nullptr;
				if (!L.IsValid() || !L->TryGetArrayField(TEXT("pts"), Pts))
				{
					continue;
				}
				FRue Ru;
				Ru.Nom = RueEnFrancais(L->GetStringField(TEXT("street")));
				for (const TSharedPtr<FJsonValue>& P : *Pts)
				{
					const TArray<TSharedPtr<FJsonValue>>& XY = P->AsArray();
					if (XY.Num() >= 2)
					{
						Ru.Points.Add(FVector2D(XY[0]->AsNumber(), XY[1]->AsNumber()));   // repère Blender, mètres
					}
				}
				if (Ru.Points.Num() >= 2)
				{
					Rues.Add(MoveTemp(Ru));
				}
			}
		}
	}
	if (FFileHelper::LoadFileToString(Txt, *(D / TEXT("lieux.json"))))
	{
		// lieux des personnages (tools/lieux.py) : ceux qu'on reconnaît du dehors, avec un rayon
		static const TMap<FString, float> Pris = {{TEXT("place_jackson"), 0.f}, {TEXT("portail_cathedrale"), 9.f}, {TEXT("grille_place"), 7.f},
			{TEXT("nef"), 16.f}, {TEXT("sacristie"), 6.f}};
		TSharedPtr<FJsonObject> O = LireJson(Txt);
		const TSharedPtr<FJsonObject>* Ls = nullptr;
		if (O.IsValid() && O->TryGetObjectField(TEXT("lieux"), Ls))
		{
			for (const auto& KV : (*Ls)->Values)
			{
				const float* Ray = Pris.Find(FString(KV.Key));
				const TSharedPtr<FJsonObject> L = KV.Value->AsObject();
				double X, Y;
				if (!Ray || !L.IsValid() || !L->TryGetNumberField(TEXT("x"), X) || !L->TryGetNumberField(TEXT("y"), Y))
				{
					continue;
				}
				double Rj = *Ray;
				L->TryGetNumberField(TEXT("rayon"), Rj);
				Lieux.Add({L->GetStringField(TEXT("nom")), FVector2D(X, Y), float(Rj > 0 ? Rj : *Ray)});
			}
		}
	}
	Lieux.Sort([](const FLieu& A, const FLieu& B) { return A.Rayon < B.Rayon; });   // le plus précis d'abord
	UE_LOG(LogVCDialogue, Log, TEXT("ville : %d tronçons de rue, %d lieux (%s)"), Rues.Num(), Lieux.Num(), *D);
}

FString UVCDialogueSousSysteme::LieuActuel()
{
	ChargerVille();
	const APawn* P = Promeneur();
	if (!P)
	{
		return TEXT("le Vieux Carré");
	}
	const FVector L = P->GetActorLocation();
	const FVector2D B(L.X / 100.0, -L.Y / 100.0);   // Unreal (cm, y inversé) -> repère de city.json (m)
	for (const FLieu& Li : Lieux)
	{
		if (FVector2D::Distance(B, Li.Pos) < Li.Rayon)
		{
			return Li.Nom;
		}
	}
	float Best = 40.f;   // au-delà de 40 m d'un axe de rue : dans un îlot, une cour
	FString Nom;
	for (const FRue& R : Rues)
	{
		for (int32 i = 0; i + 1 < R.Points.Num(); ++i)
		{
			const FVector2D A = R.Points[i], C = R.Points[i + 1];
			const FVector2D AC = C - A;
			const double T = FMath::Clamp(FVector2D::DotProduct(B - A, AC) / FMath::Max(AC.SizeSquared(), 1e-6), 0.0, 1.0);
			const float D = float(FVector2D::Distance(B, A + AC * T));
			if (D < Best)
			{
				Best = D;
				Nom = R.Nom;
			}
		}
	}
	return Nom.IsEmpty() ? FString(TEXT("le Vieux Carré")) : Nom;
}

FString UVCDialogueSousSysteme::SituationJson()
{
	const UVCDialogueReglages* R = GetDefault<UVCDialogueReglages>();
	const bool bNuit = Nuit() > 0.5f;
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	O->SetStringField(TEXT("jour"), JourForce.IsEmpty() ? R->Jour : JourForce);
	O->SetNumberField(TEXT("jour_de_jeu"), JourDeJeuForce > 0 ? JourDeJeuForce : R->JourDeJeu);
	O->SetStringField(TEXT("heure"), !HeureForcee.IsEmpty() ? HeureForcee : (bNuit ? R->HeureNuit : R->HeureJour));
	O->SetStringField(TEXT("lieu"), LieuActuel());
	O->SetStringField(TEXT("meteo"), bNuit ? TEXT("nuit tiède et humide, les lanternes sont allumées") : TEXT("grand soleil, chaleur moite de fin août"));
	TArray<TSharedPtr<FJsonValue>> Ind;
	for (const FString& I : Indices_)
	{
		Ind.Add(MakeShared<FJsonValueString>(I));
	}
	O->SetArrayField(TEXT("indices"), Ind);
	return EcrireJson(O);
}

// ------------------------------------------------------------------ affichage

FString UVCDialogueSousSysteme::GetEtatTexte() const
{
	switch (Etat)
	{
	case EVCDialogueEtat::Libre: return TEXT("libre");
	case EVCDialogueEtat::Chargement: return TEXT("chargement");
	case EVCDialogueEtat::Ouverture: return TEXT("ouverture");
	case EVCDialogueEtat::Attente: return TEXT("attente");
	case EVCDialogueEtat::Calcul: return TEXT("calcul");
	case EVCDialogueEtat::Adieu: return TEXT("adieu");
	}
	return TEXT("?");
}

bool UVCDialogueSousSysteme::AfficherInvite() const
{
	return !bInviteMasquee && Etat == EVCDialogueEtat::Libre && Proche.IsValid();
}

FString UVCDialogueSousSysteme::TexteAffiche() const
{
	const int32 N = 1 + int32(FPlatformTime::Seconds() * 2.5) % 3;
	const FString Points = FString::ChrN(N, TEXT('.'));
	switch (Etat)
	{
	case EVCDialogueEtat::Chargement: return Points;
	case EVCDialogueEtat::Ouverture: return Points;
	case EVCDialogueEtat::Calcul: return TextePartiel.IsEmpty() ? Points : TextePartiel + TEXT(" ▌");
	default: break;
	}
	if (NombreDeTours == 0)
	{
		return TEXT("(Il vous regarde, attend que vous parliez.)");
	}
	return DernierTour.Texte;
}

FString UVCDialogueSousSysteme::GesteAffiche() const
{
	if (Etat == EVCDialogueEtat::Calcul || NombreDeTours == 0)
	{
		return FString();
	}
	const FString E = LibelleEmotion(DernierTour.Emotion);
	const FString G = LibelleGeste(DernierTour.Geste);
	if (E.IsEmpty() && G.IsEmpty())
	{
		return FString();
	}
	return FString::Printf(TEXT("(%s%s%s)"), *E, (!E.IsEmpty() && !G.IsEmpty()) ? TEXT(" · ") : TEXT(""), *G);
}

FString UVCDialogueSousSysteme::StatutAffiche() const
{
	if (Etat == EVCDialogueEtat::Chargement)
	{
		return TEXT("Chargement du modèle de dialogue (première conversation)…");
	}
	if (Etat == EVCDialogueEtat::Adieu)
	{
		return TEXT("Il prend congé.");
	}
	return Message;
}

// ------------------------------------------------------------------ essais

bool UVCDialogueSousSysteme::CaptureEcran(const FString& Fichier)
{
	UGameViewportClient* V = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr;
	TSharedPtr<SViewport> Vw = V ? V->GetGameViewportWidget() : nullptr;
	if (!Vw.IsValid() || !FSlateApplication::IsInitialized())
	{
		return false;
	}
	TArray<FColor> Px;
	FIntVector Taille;
	if (!FSlateApplication::Get().TakeScreenshot(Vw.ToSharedRef(), Px, Taille) || Px.Num() == 0)
	{
		return false;
	}
	for (FColor& C : Px)
	{
		C.A = 255;
	}
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(Fichier), true);
	return FImageUtils::SaveImageByExtension(*Fichier, FImageView(Px.GetData(), Taille.X, Taille.Y));
}

void UVCDialogueSousSysteme::SimulerTouche(const FString& Touche)
{
	if (!FSlateApplication::IsInitialized())
	{
		return;
	}
	if (Etat == EVCDialogueEtat::Libre)
	{
		// hors conversation, la touche va au jeu : comme un clic du joueur dans la fenêtre, le focus clavier passe à la vue du jeu
		FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::Mouse);
	}
	const FKey K(*Touche);
	const uint32 Car = Touche.Len() == 1 ? uint32(Touche[0]) : 0;
	const FKeyEvent E(K, FModifierKeysState(), 0, false, Car, Car);
	FSlateApplication::Get().ProcessKeyDownEvent(E);
	FSlateApplication::Get().ProcessKeyUpEvent(E);
}

void UVCDialogueSousSysteme::SimulerFrappe(const FString& Texte)
{
	if (!FSlateApplication::IsInitialized())
	{
		return;
	}
	for (TCHAR C : Texte)
	{
		FSlateApplication::Get().ProcessKeyCharEvent(FCharacterEvent(C, FModifierKeysState(), 0, false));
	}
}
