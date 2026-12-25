#include "VCReglagesSousSysteme.h"
#include "VCPersonnage.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LightComponent.h"
#include "Dom/JsonObject.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "ImageCore.h"
#include "Widgets/SViewport.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "SVCReglagesMenu.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "VCPerfSousSysteme.h"
#include "VCReglagesTouches.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCReglages, Log, All);

namespace
{
	// ------------------------------------------------------------ familles de modules (nom du maillage sans « SM_ »)
	// Le préfixe le plus long l'emporte ; il doit être suivi de la fin du nom, d'un chiffre ou d'un séparateur (_ : ~ -).
	// Tout ce qui n'est pas listé est de l'architecture et n'est jamais touché (portes, fenêtres, boutiques, lucarnes,
	// cheminées, clôtures, passages piétons, réverbères, maisons lointaines `loin_*`, maillages uniques).
	struct FFamillePrefixes { EVCFamille Famille; const TCHAR* Prefixes; };
	const FFamillePrefixes GFamilles[] =
	{
		{ EVCFamille::Detritus, TEXT("boulette bouteille canette gobelet papier sachet serviette megots journal gommes herbe_fente weed mousse_coussin perles trash_bag carton cageot") },
		{ EVCFamille::Petit,    TEXT("boite_lettres numero clay_pot railpot fougere_petite fougere_resu heliophila calathea anthurium shrub hydrant manhole avaloir trop_plein ")
		                        TEXT("parking_sign oneway_sign pennant pigeon vol mouette chaise gueridon tonneau trash_can planter_box pot_a pot_b menu chalkboard clim toit ")
		                        TEXT("bike_rack plaque carreaux corbeille parabole") },
		{ EVCFamille::Plante,   TEXT("grass fernbed feuilles flowerbed plant bac_fleuri jardiniere hedge rosebush seaux_fleurs lierre lierre_haut lierre_mur figuier figuier_haut bougainvillier banana bac_oranger") },
		{ EVCFamille::Figurant, TEXT("assis debout marche pro") },
		{ EVCFamille::Mobilier, TEXT("car bike caleche_bleue caleche_rouge caleche_verte mule bench etal_fleurs etal_fruits parasol portant diable chevalet toiles bac_disques bac_livres cartes ")
		                        TEXT("table_nappe utility_box borne_fonte bollard stop garland guirlande_led flag store enseigne neon pendu compteur gas_lamp ampoule poteau_bois poteau_tr1 poteau_tr2") },
		{ EVCFamille::Arbre,    TEXT("oak tree tree_small palm palmclump") },
		{ EVCFamille::Galerie,  TEXT("rail rail_plain joist frieze console bracket post column") },
	};

	EVCFamille FamilleDe(const UStaticMesh* Mesh)
	{
		if (!Mesh)
		{
			return EVCFamille::Architecture;
		}
		FString Nom = Mesh->GetName().ToLower();
		if (!Nom.StartsWith(TEXT("sm_")))
		{
			return EVCFamille::Architecture;   // HLOD, maillages du moteur...
		}
		Nom.RightChopInline(3);
		EVCFamille Meilleure = EVCFamille::Architecture;
		int32 Longueur = 0;
		for (const FFamillePrefixes& F : GFamilles)
		{
			TArray<FString> Liste;
			FString(F.Prefixes).ParseIntoArrayWS(Liste);
			for (const FString& P : Liste)
			{
				if (P.Len() <= Longueur || !Nom.StartsWith(P))
				{
					continue;
				}
				const TCHAR Suite = Nom.Len() > P.Len() ? Nom[P.Len()] : TEXT('\0');
				if (Suite == TEXT('\0') || FChar::IsDigit(Suite) || Suite == TEXT('_') || Suite == TEXT(':') || Suite == TEXT('~') || Suite == TEXT('-'))
				{
					Meilleure = F.Famille;
					Longueur = P.Len();
				}
			}
		}
		return Meilleure;
	}

	const TCHAR* IdDistance(EVCFamille F)
	{
		switch (F)
		{
		case EVCFamille::Detritus: return TEXT("obj_detritus");
		case EVCFamille::Petit:    return TEXT("obj_petits");
		case EVCFamille::Plante:   return TEXT("obj_plantes");
		case EVCFamille::Figurant: return TEXT("obj_figurants");
		case EVCFamille::Mobilier: return TEXT("obj_mobilier");
		case EVCFamille::Arbre:    return TEXT("obj_arbres");
		case EVCFamille::Galerie:  return TEXT("obj_galeries");
		default:                   return nullptr;
		}
	}

	const TCHAR* IdOmbre(EVCFamille F)
	{
		switch (F)
		{
		case EVCFamille::Detritus:
		case EVCFamille::Petit:    return TEXT("ombre_petits");
		case EVCFamille::Plante:   return TEXT("ombre_plantes");
		case EVCFamille::Arbre:    return TEXT("ombre_arbres");
		default:                   return nullptr;
		}
	}

	int32 PlusProche(const TArray<FVCChoix>& Choix, float V)
	{
		int32 Best = 0;
		float Ecart = TNumericLimits<float>::Max();
		for (int32 k = 0; k < Choix.Num(); ++k)
		{
			const float E = FMath::Abs(Choix[k].Valeur - V);
			if (E < Ecart)
			{
				Ecart = E;
				Best = k;
			}
		}
		return Best;
	}

	FString TexteValeur(float V)
	{
		return FMath::IsNearlyEqual(V, FMath::RoundToFloat(V)) ? FString::Printf(TEXT("%d"), FMath::RoundToInt(V)) : FString::SanitizeFloat(V);
	}

	FString Fichier()
	{
		return FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("VCReglages.json"));
	}

	const TCHAR* PRESETS[] = { TEXT("Balade"), TEXT("Qualité"), TEXT("Photo") };
}

// ------------------------------------------------------------------ liste des réglages

void UVCReglagesSousSysteme::Construire()
{
	Reglages.Reset();
	const float X = std::numeric_limits<float>::quiet_NaN();   // « le préréglage n'y touche pas »

	auto Titre = [this](const TCHAR* Nom)
	{
		FVCReglage R;
		R.Type = EVCTypeReglage::Titre;
		R.Nom = Nom;
		Reglages.Add(R);
	};
	auto Ajoute = [this](EVCTypeReglage Type, const TCHAR* Id, const TCHAR* Nom, const TCHAR* CVar, TArray<FVCChoix> Choix, float B, float Q, float P, const TCHAR* Aide)
	{
		FVCReglage R;
		R.Type = Type;
		R.Id = Id;
		R.Nom = Nom;
		R.CVar = CVar ? CVar : TEXT("");
		R.Choix = MoveTemp(Choix);
		R.Pre[0] = B; R.Pre[1] = Q; R.Pre[2] = P;
		R.Aide = Aide;
		R.Index = FMath::IsNaN(Q) ? 0 : PlusProche(R.Choix, Q);
		Reglages.Add(R);
	};
	auto Cv = [&Ajoute](const TCHAR* Id, const TCHAR* Nom, const TCHAR* CVar, TArray<FVCChoix> Choix, float B, float Q, float P, const TCHAR* Aide)
	{
		Ajoute(EVCTypeReglage::CVar, Id, Nom, CVar, MoveTemp(Choix), B, Q, P, Aide);
	};
	auto In = [&Ajoute](const TCHAR* Id, const TCHAR* Nom, TArray<FVCChoix> Choix, float B, float Q, float P, const TCHAR* Aide)
	{
		Ajoute(EVCTypeReglage::Interne, Id, Nom, nullptr, MoveTemp(Choix), B, Q, P, Aide);
	};
	const TArray<FVCChoix> Niveaux = { {TEXT("bas"), 0}, {TEXT("moyen"), 1}, {TEXT("élevé"), 2}, {TEXT("épique"), 3}, {TEXT("cinéma"), 4} };
	const TArray<FVCChoix> OuiNon = { {TEXT("non"), 0}, {TEXT("oui"), 1} };
	auto Distances = [](std::initializer_list<int32> Metres)
	{
		TArray<FVCChoix> C;
		for (int32 m : Metres)
		{
			C.Add({ FString::Printf(TEXT("%d m"), m), float(m) * 100.f });
		}
		C.Add({ TEXT("illimitée"), 0.f });
		return C;
	};

	{
		FVCReglage R;
		R.Type = EVCTypeReglage::Preset;
		R.Id = TEXT("preset");
		R.Nom = TEXT("Préréglage");
		R.Aide = TEXT("Balade (F1) : fluide. Qualité (F2) : par défaut. Photo (F3) : pour les captures. Change d'un coup tous les réglages ci-dessous ; « personnalisé » dès qu'un réglage s'en écarte.");
		for (const TCHAR* P : PRESETS)
		{
			R.Choix.Add({ P, 0.f });
		}
		Reglages.Add(R);
	}

	Titre(TEXT("Jeu"));
	Cv(TEXT("personnage"), TEXT("Personnage"), TEXT("vc.personnage"), { {TEXT("Camille"), 0}, {TEXT("Rémy"), 1} }, X, X, X,
	   TEXT("Qui se promène et vit l'histoire : Camille Arceneaux ou son équivalent masculin, Rémy. Changement immédiat."));
	Cv(TEXT("images_dures"), TEXT("Images dures (histoires)"), TEXT("vc.images.dures"), OuiNon, X, X, X,
	   TEXT("Oui : les histoires montrent leurs plans les plus éprouvants. Non : les mêmes scènes, en version retenue."));
	Cv(TEXT("boussole"), TEXT("Boussole"), TEXT("vc.carte.boussole"), { {TEXT("masquée"), 0}, {TEXT("affichée"), 1} }, X, X, X,
	   TEXT("En haut de l'écran : points cardinaux, lieux proches et repère posé sur la carte (touche M)."));
	Cv(TEXT("noms"), TEXT("Noms des lieux"), TEXT("vc.carte.noms"), { {TEXT("masqués"), 0}, {TEXT("affichés"), 1} }, X, X, X,
	   TEXT("Le nom du quartier ou du lieu, en bas à gauche, quand on y entre."));

	Titre(TEXT("Image"));
	Cv(TEXT("echelle"), TEXT("Échelle de rendu"), TEXT("r.ScreenPercentage"),
	   { {TEXT("33 % (ultra performance)"), 33}, {TEXT("50 % (performance)"), 50}, {TEXT("58 % (équilibré)"), 58}, {TEXT("67 % (qualité)"), 67}, {TEXT("77 %"), 77}, {TEXT("100 % (DLAA)"), 100} },
	   50, 67, 100, TEXT("Part des pixels réellement calculés ; DLSS reconstruit le reste. Le levier le plus fort sur la carte graphique."));
	Cv(TEXT("dlss"), TEXT("Reconstruction"), TEXT("r.NGX.DLSS.Enable"), { {TEXT("TSR (moteur)"), 0}, {TEXT("DLSS 4"), 1} }, 1, 1, 1,
	   TEXT("DLSS (cœurs tensoriels de la carte) est plus net et moins coûteux que TSR à échelle égale."));
	Cv(TEXT("fg"), TEXT("Génération d'images (DLSS)"), TEXT("vc.fg"), { {TEXT("non"), 0}, {TEXT("x2"), 2}, {TEXT("x3"), 3}, {TEXT("x4"), 4} }, X, X, X,
	   TEXT("La carte invente 1, 2 ou 3 images entre deux images calculées : mouvement bien plus fluide, mais commandes pas plus vives. À couper si l'image bave autour du personnage."));
	Cv(TEXT("maxfps"), TEXT("Images/s maximum"), TEXT("t.MaxFPS"), { {TEXT("sans limite"), 0}, {TEXT("30"), 30}, {TEXT("60"), 60}, {TEXT("90"), 90}, {TEXT("120"), 120} }, X, X, X,
	   TEXT("Plafond d'images par seconde : une cadence régulière paraît plus fluide qu'une cadence haute qui varie."));
	Cv(TEXT("vsync"), TEXT("Synchronisation verticale"), TEXT("r.VSync"), OuiNon, X, X, X, TEXT("Supprime les déchirures de l'image ; ajoute un peu de latence."));
	Cv(TEXT("sg_post"), TEXT("Post-traitement"), TEXT("sg.PostProcessQuality"), Niveaux, 3, 4, 4, TEXT("Halos, profondeur de champ, flou, exposition."));
	Cv(TEXT("sg_tex"), TEXT("Textures"), TEXT("sg.TextureQuality"), Niveaux, 3, 4, 4, TEXT("Finesse des textures et filtrage ; coûte surtout de la mémoire de la carte."));
	Cv(TEXT("sg_fx"), TEXT("Effets"), TEXT("sg.EffectsQuality"), Niveaux, 3, 4, 4, TEXT("Particules, translucidité, réfraction."));

	Titre(TEXT("Lumière"));
	Cv(TEXT("sg_gi"), TEXT("Éclairage global (Lumen)"), TEXT("sg.GlobalIlluminationQuality"), Niveaux, 2, 3, 4,
	   TEXT("Lumière renvoyée par les murs et le sol. Très coûteux en épique et cinéma."));
	Cv(TEXT("hwrt"), TEXT("Lancer de rayons de Lumen"), TEXT("r.Lumen.HardwareRayTracing"), { {TEXT("logiciel (champs de distance)"), 0}, {TEXT("matériel (RTX)"), 1} }, 1, 1, 1,
	   TEXT("Matériel : plus juste (reflets, petits objets). Logiciel : souvent plus rapide, moins précis."));
	Cv(TEXT("hwrt_mode"), TEXT("Éclairage des impacts"), TEXT("r.Lumen.HardwareRayTracing.LightingMode"), { {TEXT("cache de surface"), 0}, {TEXT("matériaux réels"), 2} }, 0, 0, 2,
	   TEXT("Matériaux réels : reflets plus justes, nettement plus coûteux."));
	Cv(TEXT("sg_refl"), TEXT("Reflets"), TEXT("sg.ReflectionQuality"), Niveaux, 2, 3, 4, TEXT("Qualité des reflets (vitrines, flaques, marbre)."));
	Cv(TEXT("lumen_refl"), TEXT("Reflets de Lumen"), TEXT("r.Lumen.Reflections.Allow"), OuiNon, X, X, X,
	   TEXT("Non : reflets d'écran seulement (plus rapides, disparaissent au bord de l'image)."));
	Cv(TEXT("sg_ombres"), TEXT("Ombres"), TEXT("sg.ShadowQuality"), Niveaux, 2, 3, 4, TEXT("Qualité générale des ombres (ombres virtuelles)."));
	Cv(TEXT("vsm_soleil"), TEXT("Finesse des ombres du soleil"), TEXT("r.Shadow.Virtual.ResolutionLodBiasDirectional"),
	   { {TEXT("très fine"), -1.5f}, {TEXT("fine"), -0.5f}, {TEXT("normale"), 0.5f}, {TEXT("grossière"), 1.5f} }, 0.5f, -0.5f, -1.5f,
	   TEXT("Résolution des ombres du soleil. Plus grossière : moins de pages d'ombre à calculer."));
	Cv(TEXT("megalights"), TEXT("Échantillons des lampes (MegaLights)"), TEXT("r.MegaLights.NumSamplesPerPixel"), { {TEXT("1"), 1}, {TEXT("2"), 2}, {TEXT("4"), 4} }, 2, 4, X,
	   TEXT("Rayons d'ombre par pixel pour les lampes (surtout la nuit). Moins : plus de bruit dans les ombres des lampes."));
	Cv(TEXT("brouillard"), TEXT("Brouillard volumétrique"), TEXT("r.VolumetricFog"), OuiNon, X, X, X, TEXT("Rayons de lumière dans l'air, halos des lampes la nuit."));

	Titre(TEXT("Géométrie"));
	Cv(TEXT("sg_vue"), TEXT("Distance de vue"), TEXT("sg.ViewDistanceQuality"), Niveaux, 3, 4, 4, TEXT("Multiplie toutes les distances d'affichage."));
	Cv(TEXT("sg_feuillage"), TEXT("Feuillage"), TEXT("sg.FoliageQuality"), Niveaux, 2, 3, 4, TEXT("Densité et distance du feuillage du moteur."));
	Cv(TEXT("nanite_px"), TEXT("Finesse de Nanite"), TEXT("r.Nanite.MaxPixelsPerEdge"), { {TEXT("fine (1 px)"), 1}, {TEXT("1,5 px"), 1.5f}, {TEXT("2 px"), 2}, {TEXT("grossière (4 px)"), 4} }, 2, 1, 1,
	   TEXT("Taille visée des triangles à l'écran. 2 px : environ quatre fois moins de triangles, à peine visible."));
	Cv(TEXT("relief"), TEXT("Relief des pavés et briques"), TEXT("r.Nanite.Tessellation"), OuiNon, 0, 0, 1,
	   TEXT("Déplacement Nanite (V13) : relief réel de 0,3 à 2 cm, presque invisible à hauteur d'homme ; environ 8 ms par image place Jackson."));
	In(TEXT("portee"), TEXT("Portée de chargement des cases"),
	   { {TEXT("192 m"), 19200}, {TEXT("256 m"), 25600}, {TEXT("320 m"), 32000}, {TEXT("384 m (niveau)"), -1}, {TEXT("512 m"), 51200} }, 25600, -1, -1,
	   TEXT("Au-delà, la ville est montrée par ses HLOD (versions simplifiées). Moins de cases : moins de mémoire et de processeur."));

	Titre(TEXT("Objets : distance d'affichage"));
	In(TEXT("obj_detritus"), TEXT("Détritus (papiers, canettes, mégots, herbes)"), Distances({ 15, 25, 40, 60, 100 }), 2500, 6000, 0,
	   TEXT("Au-delà de cette distance, ces copies ne sont plus dessinées (ni dans les ombres ni dans Lumen)."));
	In(TEXT("obj_petits"), TEXT("Petits objets (pots, chaises, panneaux, climatiseurs)"), Distances({ 30, 50, 80, 120, 200 }), 5000, 12000, 0,
	   TEXT("Pots, boîtes aux lettres, chaises, guéridons, panneaux, plaques de rue, climatiseurs, équipements des toits, pigeons."));
	In(TEXT("obj_plantes"), TEXT("Plantes (herbes, fougères, lierre, massifs)"), Distances({ 30, 50, 80, 120, 200 }), 6000, 0, 0,
	   TEXT("Feuillages masqués : coûteux pour Nanite et les ombres."));
	In(TEXT("obj_figurants"), TEXT("Figurants immobiles"), Distances({ 50, 80, 120, 200 }), 8000, 0, 0, TEXT("Personnes figées (assises, debout) ; la foule animée n'est pas touchée."));
	In(TEXT("obj_mobilier"), TEXT("Mobilier et véhicules"), Distances({ 60, 100, 150, 250 }), 15000, 0, 0,
	   TEXT("Voitures, calèches, étals, enseignes, néons, drapeaux, guirlandes, lanternes de façade, poteaux."));
	In(TEXT("obj_arbres"), TEXT("Arbres et palmiers"), Distances({ 100, 150, 250 }), 0, 0, 0, TEXT("Les plus visibles de loin : à réduire en dernier."));
	In(TEXT("obj_galeries"), TEXT("Détails des galeries"), Distances({ 60, 100, 150, 250 }), 0, 0, 0,
	   TEXT("Balustres, solives, frises, consoles, poteaux et colonnes des galeries (plus de 100 000 copies). De loin, les galeries disparaissent."));

	Titre(TEXT("Objets : ombres"));
	In(TEXT("ombre_petits"), TEXT("Ombres des détritus et petits objets"), OuiNon, 0, 1, 1, TEXT("Ombres projetées par les petits objets (soleil et lampes)."));
	In(TEXT("ombre_plantes"), TEXT("Ombres des plantes"), OuiNon, 0, 1, 1, TEXT("Ombres des herbes, fougères, lierre et massifs."));
	In(TEXT("ombre_arbres"), TEXT("Ombres des arbres"), OuiNon, 1, 1, 1, TEXT("Ombres des arbres et palmiers : très visibles sur la place Jackson."));

	Titre(TEXT("Lampes de nuit"));
	In(TEXT("lampe_distance"), TEXT("Distance des lampes"), Distances({ 60, 100, 150, 250 }), 15000, 0, 0,
	   TEXT("Les 2 187 lampes de rue s'éteignent en fondu au-delà de cette distance."));
	In(TEXT("lampe_ombres"), TEXT("Ombres des lampes"),
	   { {TEXT("aucune"), 0}, {TEXT("proches (30 m)"), 3000}, {TEXT("proches (60 m)"), 6000}, {TEXT("proches (120 m)"), 12000}, {TEXT("toutes"), -1} }, 3000, -1, -1,
	   TEXT("Seules les lampes à cette distance du promeneur projettent des ombres."));
}

// ------------------------------------------------------------------ cycle de vie

void UVCReglagesSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Construire();
	Charger();
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UVCReglagesSousSysteme::Tick), 0.f);
	NiveauAjoute = FWorldDelegates::LevelAddedToWorld.AddUObject(this, &UVCReglagesSousSysteme::SurNiveauAjoute);
}

void UVCReglagesSousSysteme::Deinitialize()
{
	FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
	FWorldDelegates::LevelAddedToWorld.Remove(NiveauAjoute);
	if (Menu.IsValid())
	{
		if (UGameViewportClient* V = GetGameInstance() ? GetGameInstance()->GetGameViewportClient() : nullptr)
		{
			V->RemoveViewportWidgetContent(Menu.ToSharedRef());
		}
		Menu.Reset();
	}
	Super::Deinitialize();
}

void UVCReglagesSousSysteme::Installer()
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	if (!W || !W->IsGameWorld())
	{
		return;
	}
	UGameViewportClient* V = GI->GetGameViewportClient();
	APlayerController* PC = GI->GetFirstLocalPlayerController(W);
	if (!V || !PC)
	{
		return;
	}
	if (!Menu.IsValid())
	{
		Menu = SNew(SVCReglagesMenu).SousSysteme(this);
		Menu->SetVisibility(EVisibility::Collapsed);
		V->AddViewportWidgetContent(Menu.ToSharedRef(), 50);
	}
	if (!Touches.IsValid() || Touches->GetWorld() != W)
	{
		FActorSpawnParameters P;
		P.ObjectFlags |= RF_Transient;
		P.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Touches = W->SpawnActor<AVCReglagesTouches>(P);
	}
	if (Touches.IsValid())
	{
		Touches->Brancher(PC);
	}
	if (MondeInstalle.Get() != W)
	{
		MondeInstalle = W;
		PorteeEnvoyee = -2.f;   // la surcharge du moteur est oubliée avec le monde précédent
		Composants.Reset();
		Lampes.Reset();
		for (ULevel* L : W->GetLevels())
		{
			TraiterNiveau(L);
		}
		if (bFichierLu)
		{
			ToutAppliquer();
			ReappliquerA = FPlatformTime::Seconds() + 2.0;   // après le BeginPlay du promeneur (préréglage Qualité)
		}
		else
		{
			AppliquerPortee();
		}
		UE_LOG(LogVCReglages, Log, TEXT("VCReglages : %d composants d'objets et %d lampes suivis ; menu touche O"), Composants.Num(), Lampes.Num());
	}
}

bool UVCReglagesSousSysteme::Tick(float Dt)
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	if (!W || !W->IsGameWorld())
	{
		return true;
	}
	if (MondeInstalle.Get() != W || !Menu.IsValid() || !Touches.IsValid())
	{
		Installer();
	}
	VCPersonnage::Suivre(W);
	const double Maintenant = FPlatformTime::Seconds();
	if (ReappliquerA > 0.0 && Maintenant >= ReappliquerA)
	{
		ReappliquerA = 0.0;
		ToutAppliquer();
	}
	if (Maintenant >= ProchainesLampes)
	{
		ProchainesLampes = Maintenant + 0.5;
		MettreAJourOmbresLampes();
	}
	DtLisse = FMath::Lerp(DtLisse, FMath::Max(float(FApp::GetDeltaTime()), 0.0001f), 0.05f);
	GpuLisse = FMath::Lerp(GpuLisse, float(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles())), 0.05f);
	static double ProchainReleve = 0.0;
	if (Maintenant >= ProchainReleve)          // une ligne au journal toutes les 20 s : cadence réelle chez le joueur, génération d'images comprise
	{
		ProchainReleve = Maintenant + 20.0;
		UE_LOG(LogVCReglages, Display, TEXT("cadence : %s"), *TextePerf());
	}
	return true;
}

/** Images/s réellement affichées avec la génération d'images (0 si elle est coupée), demandées au greffon de NVIDIA par son nom : aucune dépendance à la compilation. */
float UVCReglagesSousSysteme::ImagesAffichees()
{
	const IConsoleVariable* Fg = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Streamline.DLSSG.Enable"));
	UClass* C = Fg && Fg->GetInt() != 0 ? FindObject<UClass>(nullptr, TEXT("/Script/StreamlineDLSSGBlueprint.StreamlineLibraryDLSSG")) : nullptr;
	UFunction* F = C ? C->FindFunctionByName(TEXT("GetDLSSGFrameTiming")) : nullptr;
	if (!F)
	{
		return 0.f;
	}
	struct { float Hertz = 0.f; int32 Images = 0; } P;
	if (F->ParmsSize != sizeof(P))
	{
		return 0.f;
	}
	C->GetDefaultObject()->ProcessEvent(F, &P);
	return P.Images > 1 ? P.Hertz : 0.f;
}

FString UVCReglagesSousSysteme::TextePerf() const
{
	if (const float Affichees = ImagesAffichees(); Affichees > 0.f)
	{
		return FString::Printf(TEXT("%.0f images/s affichées, %.0f calculées   image %.1f ms   carte graphique %.1f ms   rendu (processeur) %.1f ms"),
			Affichees, 1.f / DtLisse, DtLisse * 1000.f, GpuLisse, FPlatformTime::ToMilliseconds(GRenderThreadTime));
	}
	return FString::Printf(TEXT("%.0f images/s   image %.1f ms   carte graphique %.1f ms   rendu (processeur) %.1f ms"),
		1.f / DtLisse, DtLisse * 1000.f, GpuLisse, FPlatformTime::ToMilliseconds(GRenderThreadTime));
}

// ------------------------------------------------------------------ menu

FSimpleDelegate& UVCReglagesSousSysteme::SurEchap()
{
	static FSimpleDelegate D;
	return D;
}

void UVCReglagesSousSysteme::Basculer()
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = W ? GI->GetFirstLocalPlayerController(W) : nullptr;
	if (!Menu.IsValid() || !PC)
	{
		return;
	}
	bOuvert = !bOuvert;
	if (bOuvert)
	{
		Menu->SetVisibility(EVisibility::Visible);
		FInputModeUIOnly M;
		M.SetWidgetToFocus(Menu);
		M.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(M);
		PC->SetShowMouseCursor(true);
		FSlateApplication::Get().SetKeyboardFocus(Menu, EFocusCause::SetDirectly);
	}
	else
	{
		Menu->SetVisibility(EVisibility::Collapsed);
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
		PC->FlushPressedKeys();
		Enregistrer();
	}
}

int32 UVCReglagesSousSysteme::IndexCourant(int32 i) const
{
	const FVCReglage& R = Reglages[i];
	if (R.Type == EVCTypeReglage::Preset)
	{
		return PresetCourant();
	}
	if (R.Type == EVCTypeReglage::CVar)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(*R.CVar))
		{
			return PlusProche(R.Choix, V->GetFloat());
		}
	}
	return R.Index;
}

FString UVCReglagesSousSysteme::LibelleCourant(int32 i) const
{
	const FVCReglage& R = Reglages[i];
	if (R.Type == EVCTypeReglage::Titre)
	{
		return FString();
	}
	if (R.Type == EVCTypeReglage::Preset)
	{
		const int32 p = PresetCourant();
		return p < 3 ? PRESETS[p] : TEXT("personnalisé");
	}
	if (R.Type == EVCTypeReglage::CVar)
	{
		IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(*R.CVar);
		if (!V)
		{
			return TEXT("(absent)");
		}
		const int32 k = PlusProche(R.Choix, V->GetFloat());
		// valeur hors liste (posée ailleurs) : on l'affiche telle quelle
		return FMath::IsNearlyEqual(R.Choix[k].Valeur, V->GetFloat(), 0.01f) ? R.Choix[k].Libelle : V->GetString();
	}
	return R.Choix.IsValidIndex(R.Index) ? R.Choix[R.Index].Libelle : FString();
}

int32 UVCReglagesSousSysteme::PresetCourant() const
{
	for (int32 p = 0; p < 3; ++p)
	{
		bool bOk = true;
		for (int32 i = 0; i < Reglages.Num() && bOk; ++i)
		{
			const FVCReglage& R = Reglages[i];
			if ((R.Type == EVCTypeReglage::CVar || R.Type == EVCTypeReglage::Interne) && !FMath::IsNaN(R.Pre[p]))
			{
				bOk = IndexCourant(i) == PlusProche(R.Choix, R.Pre[p]);
			}
		}
		if (bOk)
		{
			return p;
		}
	}
	return 3;
}

void UVCReglagesSousSysteme::Changer(int32 i, int32 Delta)
{
	if (!Reglages.IsValidIndex(i))
	{
		return;
	}
	FVCReglage& R = Reglages[i];
	if (R.Type == EVCTypeReglage::Titre)
	{
		return;
	}
	if (R.Type == EVCTypeReglage::Preset)
	{
		const int32 p = PresetCourant();
		AppliquerPreset(FMath::Clamp((p == 3 ? 1 : p) + Delta, 0, 2));
		return;
	}
	const int32 k = FMath::Clamp(IndexCourant(i) + Delta, 0, R.Choix.Num() - 1);
	R.Index = k;
	Appliquer(i);
}

void UVCReglagesSousSysteme::AppliquerValeur(FVCReglage& R, float Valeur)
{
	R.Index = PlusProche(R.Choix, Valeur);
	if (R.Type == EVCTypeReglage::CVar)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(*R.CVar))
		{
			V->Set(*TexteValeur(R.Choix[R.Index].Valeur), ECVF_SetByConsole);
		}
	}
}

void UVCReglagesSousSysteme::Appliquer(int32 i)
{
	FVCReglage& R = Reglages[i];
	if (R.Type == EVCTypeReglage::CVar)
	{
		AppliquerValeur(R, R.Choix[R.Index].Valeur);
	}
	else if (R.Id.StartsWith(TEXT("obj_")) || R.Id.StartsWith(TEXT("ombre_")))
	{
		RefaireObjets();
	}
	else if (R.Id.StartsWith(TEXT("lampe_")))
	{
		RefaireLampes();
	}
	else if (R.Id == TEXT("portee"))
	{
		AppliquerPortee();
	}
}

void UVCReglagesSousSysteme::ToutAppliquer()
{
	// groupes de scalabilité d'abord : ils réécrivent les variables qui en dépendent
	for (int32 Passe = 0; Passe < 2; ++Passe)
	{
		for (FVCReglage& R : Reglages)
		{
			if (R.Type == EVCTypeReglage::CVar && R.bDuFichier && R.CVar.StartsWith(TEXT("sg.")) == (Passe == 0))
			{
				AppliquerValeur(R, R.Choix[R.Index].Valeur);
			}
		}
	}
	RefaireObjets();
	RefaireLampes();
	AppliquerPortee();
}

void UVCReglagesSousSysteme::AppliquerPreset(int32 p)
{
	p = FMath::Clamp(p, 0, 2);
	for (int32 Passe = 0; Passe < 2; ++Passe)
	{
		for (FVCReglage& R : Reglages)
		{
			if ((R.Type == EVCTypeReglage::CVar || R.Type == EVCTypeReglage::Interne) && !FMath::IsNaN(R.Pre[p]) && R.CVar.StartsWith(TEXT("sg.")) == (Passe == 0))
			{
				AppliquerValeur(R, R.Pre[p]);
			}
		}
	}
	RefaireObjets();
	RefaireLampes();
	AppliquerPortee();
	Enregistrer();
	UE_LOG(LogVCReglages, Log, TEXT("VCReglages : préréglage %s"), PRESETS[p]);
}

float UVCReglagesSousSysteme::ValeurInterne(const FString& Id) const
{
	for (const FVCReglage& R : Reglages)
	{
		if (R.Id == Id)
		{
			return R.Choix.IsValidIndex(R.Index) ? R.Choix[R.Index].Valeur : 0.f;
		}
	}
	return 0.f;
}

// ------------------------------------------------------------------ objets (copies des modules) et lampes

void UVCReglagesSousSysteme::SurNiveauAjoute(ULevel* Niveau, UWorld* Monde)
{
	if (Monde && Monde == MondeInstalle.Get())
	{
		TraiterNiveau(Niveau);
	}
}

void UVCReglagesSousSysteme::TraiterNiveau(ULevel* Niveau)
{
	if (!Niveau)
	{
		return;
	}
	for (AActor* A : Niveau->Actors)
	{
		if (!IsValid(A))
		{
			continue;
		}
		if (A->GetClass()->GetName().Contains(TEXT("LampeNuit")))
		{
			TInlineComponentArray<ULightComponent*> Ls(A);
			for (ULightComponent* L : Ls)
			{
				ReglerLampe(L);
			}
			continue;
		}
		TInlineComponentArray<UInstancedStaticMeshComponent*> Cs(A);
		for (UInstancedStaticMeshComponent* C : Cs)
		{
			ReglerComposant(C);
		}
	}
}

void UVCReglagesSousSysteme::ReglerComposant(UInstancedStaticMeshComponent* C)
{
	if (!C)
	{
		return;
	}
	FOrigine* O = Composants.Find(C);
	if (!O)
	{
		const EVCFamille F = FamilleDe(C->GetStaticMesh());
		if (F == EVCFamille::Architecture)
		{
			return;
		}
		FOrigine N;
		C->GetCullDistances(N.Debut, N.Fin);
		N.bOmbre = C->CastShadow;
		N.Famille = F;
		O = &Composants.Add(C, N);
	}
	const TCHAR* IdD = IdDistance(O->Famille);
	const int32 D = IdD ? FMath::RoundToInt(ValeurInterne(IdD)) : 0;
	const int32 Fin = D > 0 ? (O->Fin > 0 ? FMath::Min(O->Fin, D) : D) : O->Fin;
	int32 DebutAct = 0, FinAct = 0;
	C->GetCullDistances(DebutAct, FinAct);
	if (FinAct != Fin)
	{
		C->SetCullDistances(O->Debut, Fin);
	}
	const TCHAR* IdO = IdOmbre(O->Famille);
	const bool bOmbre = O->bOmbre && (!IdO || ValeurInterne(IdO) > 0.5f);
	if (C->CastShadow != bOmbre)
	{
		C->SetCastShadow(bOmbre);
	}
}

void UVCReglagesSousSysteme::RefaireObjets()
{
	TArray<UInstancedStaticMeshComponent*> Valides;
	for (auto It = Composants.CreateIterator(); It; ++It)
	{
		if (UInstancedStaticMeshComponent* C = It.Key().Get())
		{
			Valides.Add(C);
		}
		else
		{
			It.RemoveCurrent();   // case déchargée
		}
	}
	for (UInstancedStaticMeshComponent* C : Valides)
	{
		ReglerComposant(C);
	}
}

void UVCReglagesSousSysteme::ReglerLampe(ULightComponent* L)
{
	if (!L)
	{
		return;
	}
	FOrigineLampe* O = Lampes.Find(L);
	if (!O)
	{
		FOrigineLampe N;
		N.Distance = L->MaxDrawDistance;
		N.Fondu = L->MaxDistanceFadeRange;
		N.bOmbre = L->CastShadows;
		O = &Lampes.Add(L, N);
	}
	const float D = ValeurInterne(TEXT("lampe_distance"));
	const float Dist = D > 0.f ? D : O->Distance;
	const float Fondu = D > 0.f ? D * 0.2f : O->Fondu;
	if (!FMath::IsNearlyEqual(L->MaxDrawDistance, Dist))
	{
		L->SetMaxDrawDistance(Dist);
	}
	if (!FMath::IsNearlyEqual(L->MaxDistanceFadeRange, Fondu))
	{
		L->SetMaxDistanceFadeRange(Fondu);
	}
	const float Mode = ValeurInterne(TEXT("lampe_ombres"));
	if (Mode < 0.f || Mode == 0.f)
	{
		const bool b = Mode < 0.f ? O->bOmbre : false;
		if (L->CastShadows != b)
		{
			L->SetCastShadows(b);
		}
	}
	// Mode > 0 : MettreAJourOmbresLampes, selon la distance au promeneur
}

void UVCReglagesSousSysteme::RefaireLampes()
{
	TArray<ULightComponent*> Valides;
	for (auto It = Lampes.CreateIterator(); It; ++It)
	{
		if (ULightComponent* L = It.Key().Get())
		{
			Valides.Add(L);
		}
		else
		{
			It.RemoveCurrent();
		}
	}
	for (ULightComponent* L : Valides)
	{
		ReglerLampe(L);
	}
	MettreAJourOmbresLampes();
}

void UVCReglagesSousSysteme::MettreAJourOmbresLampes()
{
	const float Rayon = ValeurInterne(TEXT("lampe_ombres"));
	if (Rayon <= 0.f || Lampes.Num() == 0)
	{
		return;
	}
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	APlayerController* PC = W ? GI->GetFirstLocalPlayerController(W) : nullptr;
	if (!PC || !PC->PlayerCameraManager)
	{
		return;
	}
	const FVector Oeil = PC->PlayerCameraManager->GetCameraLocation();
	const float Allume = FMath::Square(Rayon), Eteint = FMath::Square(Rayon * 1.15f);   // hystérésis : pas de clignotement à la limite
	for (auto It = Lampes.CreateIterator(); It; ++It)
	{
		ULightComponent* L = It.Key().Get();
		if (!L)
		{
			It.RemoveCurrent();
			continue;
		}
		const float D2 = FVector::DistSquared(L->GetComponentLocation(), Oeil);
		bool b = L->CastShadows;
		if (D2 < Allume)
		{
			b = It.Value().bOmbre;
		}
		else if (D2 > Eteint)
		{
			b = false;
		}
		if (L->CastShadows != b)
		{
			L->SetCastShadows(b);
		}
	}
}

void UVCReglagesSousSysteme::AppliquerPortee()
{
	UGameInstance* GI = GetGameInstance();
	UWorld* W = GI ? GI->GetWorld() : nullptr;
	if (!W || !GEngine)
	{
		return;
	}
	const float P = ValeurInterne(TEXT("portee"));
	if (P == PorteeEnvoyee)
	{
		return;
	}
	PorteeEnvoyee = P;
	GEngine->Exec(W, *FString::Printf(TEXT("wp.Runtime.OverrideRuntimeSpatialHashLoadingRange -grid=0 -range=%s"), *TexteValeur(P)));
}

// ------------------------------------------------------------------ fichier

void UVCReglagesSousSysteme::Charger()
{
	FString Texte;
	if (UVCPerfSousSysteme::EnMesure() || !FFileHelper::LoadFileToString(Texte, *Fichier()))
	{
		return;
	}
	TSharedPtr<FJsonObject> O;
	const TSharedRef<TJsonReader<>> Lecteur = TJsonReaderFactory<>::Create(Texte);
	if (!FJsonSerializer::Deserialize(Lecteur, O) || !O.IsValid())
	{
		UE_LOG(LogVCReglages, Warning, TEXT("VCReglages : %s illisible, ignoré"), *Fichier());
		return;
	}
	for (FVCReglage& R : Reglages)
	{
		double V = 0.0;
		if ((R.Type == EVCTypeReglage::CVar || R.Type == EVCTypeReglage::Interne) && O->TryGetNumberField(R.Id, V))
		{
			R.Index = PlusProche(R.Choix, float(V));
		}
		else if (R.Type == EVCTypeReglage::CVar)
		{
			R.bDuFichier = false;   // absent du fichier : ToutAppliquer ne touche pas à la variable
		}
	}
	bFichierLu = true;
}

void UVCReglagesSousSysteme::Enregistrer() const
{
	if (UVCPerfSousSysteme::EnMesure())
	{
		return;   // les réglages du joueur ne bougent pas
	}
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	for (int32 i = 0; i < Reglages.Num(); ++i)
	{
		const FVCReglage& R = Reglages[i];
		if (R.Type == EVCTypeReglage::CVar || R.Type == EVCTypeReglage::Interne)
		{
			const int32 k = IndexCourant(i);
			if (R.Choix.IsValidIndex(k))
			{
				O->SetNumberField(R.Id, R.Choix[k].Valeur);
			}
		}
	}
	FString Texte;
	const TSharedRef<TJsonWriter<>> Ecrivain = TJsonWriterFactory<>::Create(&Texte);
	FJsonSerializer::Serialize(O, Ecrivain);
	FFileHelper::SaveStringToFile(Texte, *Fichier(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

// ------------------------------------------------------------------ essais

UVCReglagesSousSysteme* UVCReglagesSousSysteme::Obtenir(const UObject* Contexte)
{
	UWorld* W = GEngine && Contexte ? GEngine->GetWorldFromContextObject(Contexte, EGetWorldErrorMode::ReturnNull) : nullptr;
	UGameInstance* GI = W ? W->GetGameInstance() : nullptr;
	return GI ? GI->GetSubsystem<UVCReglagesSousSysteme>() : nullptr;
}

bool UVCReglagesSousSysteme::Regler(const FString& Id, float Valeur)
{
	for (int32 i = 0; i < Reglages.Num(); ++i)
	{
		FVCReglage& R = Reglages[i];
		if (R.Id == Id && (R.Type == EVCTypeReglage::CVar || R.Type == EVCTypeReglage::Interne))
		{
			R.Index = PlusProche(R.Choix, Valeur);
			Appliquer(i);
			return true;
		}
	}
	return false;
}

FString UVCReglagesSousSysteme::EtatJson() const
{
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	for (int32 i = 0; i < Reglages.Num(); ++i)
	{
		const FVCReglage& R = Reglages[i];
		if (R.Type == EVCTypeReglage::CVar)
		{
			IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(*R.CVar);
			O->SetNumberField(R.Id, V ? V->GetFloat() : -999.f);
		}
		else if (R.Type == EVCTypeReglage::Interne)
		{
			O->SetNumberField(R.Id, R.Choix[R.Index].Valeur);
		}
	}
	const int32 p = PresetCourant();
	O->SetStringField(TEXT("preset"), p < 3 ? PRESETS[p] : TEXT("personnalisé"));
	FString Texte;
	const TSharedRef<TJsonWriter<>> Ecrivain = TJsonWriterFactory<>::Create(&Texte);
	FJsonSerializer::Serialize(O, Ecrivain);
	return Texte;
}

FString UVCReglagesSousSysteme::Bilan() const
{
	int32 Par[int32(EVCFamille::Nombre)] = {};
	int32 Copies[int32(EVCFamille::Nombre)] = {};
	int32 Ombres = 0, Coupes = 0;
	for (const auto& P : Composants)
	{
		if (const UInstancedStaticMeshComponent* C = P.Key.Get())
		{
			Par[int32(P.Value.Famille)]++;
			Copies[int32(P.Value.Famille)] += C->GetInstanceCount();
			Ombres += C->CastShadow ? 1 : 0;
			int32 D = 0, F = 0;
			C->GetCullDistances(D, F);
			Coupes += F > 0 ? 1 : 0;
		}
	}
	int32 LampesOmbre = 0;
	for (const auto& P : Lampes)
	{
		if (const ULightComponent* L = P.Key.Get())
		{
			LampesOmbre += L->CastShadows ? 1 : 0;
		}
	}
	const TCHAR* Noms[] = { TEXT("architecture"), TEXT("detritus"), TEXT("petits"), TEXT("plantes"), TEXT("figurants"), TEXT("mobilier"), TEXT("arbres"), TEXT("galeries") };
	FString T;
	for (int32 f = 1; f < int32(EVCFamille::Nombre); ++f)
	{
		T += FString::Printf(TEXT("%s %d composants / %d copies ; "), Noms[f], Par[f], Copies[f]);
	}
	T += FString::Printf(TEXT("avec ombre %d, avec distance %d ; lampes %d dont %d avec ombre"), Ombres, Coupes, Lampes.Num(), LampesOmbre);
	return T;
}

bool UVCReglagesSousSysteme::CaptureEcran(const FString& Chemin)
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
	IFileManager::Get().MakeDirectory(*FPaths::GetPath(Chemin), true);
	return FImageUtils::SaveImageByExtension(*Chemin, FImageView(Px.GetData(), Taille.X, Taille.Y));
}

void UVCReglagesSousSysteme::SimulerTouche(const FString& Touche)
{
	if (!FSlateApplication::IsInitialized())
	{
		return;
	}
	if (!bOuvert)
	{
		FSlateApplication::Get().SetAllUserFocusToGameViewport(EFocusCause::Mouse);
	}
	const FKey K(*Touche);
	const uint32 Car = Touche.Len() == 1 ? uint32(Touche[0]) : 0;
	const FKeyEvent E(K, FModifierKeysState(), 0, false, Car, Car);
	FSlateApplication::Get().ProcessKeyDownEvent(E);
	FSlateApplication::Get().ProcessKeyUpEvent(E);
}
