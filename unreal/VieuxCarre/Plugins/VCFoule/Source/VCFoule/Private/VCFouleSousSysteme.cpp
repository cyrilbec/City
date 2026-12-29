// Évitement local des passants : voir VCFouleSousSysteme.h et docs/UNREAL.md, « Évitement des passants ».
#include "VCFouleSousSysteme.h"
#include "VCRegard.h"
#include "VCMetiers.h"
#include "VCScenes.h"
#include "VCTrafic.h"
#include "Engine/GameInstance.h"
#include "Subsystems/GameInstanceSubsystem.h"

#include "Animation/AnimationAsset.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCFoule, Log, All);

static TAutoConsoleVariable<int32> CVarEvitement(TEXT("vc.foule.evitement"), 1, TEXT("Évitement local des passants (VCFoule) : 1 actif, 0 coupé (écarts et retenues remis à zéro ; l'arrêt du Blueprint devant Joueur est rendu aux marcheurs)."));
static TAutoConsoleVariable<int32> CVarPas(TEXT("vc.foule.pas"), 4, TEXT("VCFoule : chaque groupe de marcheurs sonde devant lui une image sur N (en décalé)."));
static TAutoConsoleVariable<int32> CVarJournal(TEXT("vc.foule.journal"), 0, TEXT("VCFoule : 1 = bilan dans le journal toutes les 5 s."));
TAutoConsoleVariable<int32> CVarVivant(TEXT("vc.vivant"), 1, TEXT("Quartier vivant (M7) : distance personnelle devant Joueur, arrêts tournés vers les vitrines, conversations ; 0 coupé (comportement de M4)."));
static TAutoConsoleVariable<float> CVarJoueurRayon(TEXT("vc.vivant.joueur.rayon"), 60.f, TEXT("M7 : distance personnelle gardée par les marcheurs autour du joueur (cm, rayon ajouté au corps ; M4 : 35)."));
static TAutoConsoleVariable<float> CVarJoueurPortee(TEXT("vc.vivant.joueur.portee"), 600.f, TEXT("M7 : portée de la sonde des marcheurs pour Joueur (cm devant eux, au moins la portée ordinaire)."));
TAutoConsoleVariable<int32> CVarLot2(TEXT("vc.foule.lot2"), 1, TEXT("Évitement, lot 2 : anticipation, croisement face à face (droite, profil, l'un s'efface et recule), garde de contact, Joueur de côté ; 0 : comportement d'avant (mesures)."));
static TAutoConsoleVariable<int32> CVarVoitPietons(TEXT("vc.foule.voitures"), 1, TEXT("Lot 2 : voitures et calèches ralentissent et s'arrêtent devant un piéton ou Joueur ; 0 : elles ne voient que Joueur (Blueprint)."));

namespace
{
	// cm, cm/s
	constexpr double RAYON_CORPS = 30.0;      // demi-largeur d'un passant
	constexpr double JEU = 12.0;              // marge entre deux corps
	constexpr double VLAT = 70.0;             // vitesse latérale d'écart (au plus)
	constexpr double PORTEE_MIN = 150.0;      // portée de la sonde : PORTEE_MIN + vitesse x HORIZON (+ longueur du groupe)
	constexpr double HORIZON = 1.8;
	constexpr double RAYON_JOUEUR = 35.0;
	constexpr double RAYON_VOITURE = 115.0;
	constexpr double GARDE = 0.8;             // s : on reste écarté ce temps après la dernière menace
	// lot 2
	constexpr double HORIZON2 = 3.2;          // s : une rencontre plus proche que cela est vue (vitesse relative)
	constexpr double PORTEE_MAX = 900.0;      // cm
	constexpr double RAYON_PROFIL = 24.0;     // demi-largeur d'un passant qui efface les épaules (croisement serré)
	constexpr double CONTACT = 46.0;          // cm entre deux axes : aucun pas ne rapproche deux corps plus près
	constexpr double CONTACT_JOUEUR = 62.0;
	constexpr double VLAT_MIN = 15.0;
	constexpr double ACC_LAT = 140.0;         // cm/s² : écart sans à-coup
	constexpr double RECUL_V = 45.0;          // cm/s : pas en arrière de celui qui s'efface
	constexpr double RECUL_MAX = 600.0;
	constexpr double JOUEUR_MIN = 40.0;      // distance personnelle minimale (cm ajoutés au corps) : 70 cm entre les axes, jamais au contact
	constexpr double DEMI_VOITURE = 95.0;     // demi-largeur de la caisse
	constexpr double FREIN = 300.0;           // cm/s² : freinage confortable d'une voiture
	constexpr double MARGE_VOITURE = 190.0;   // cm laissés entre l'avant et le piéton à l'arrêt
	constexpr double FOULEE_MULE = 150.0;     // foule.py

	FVector2D V2(const FVector& V) { return FVector2D(V.X, V.Y); }
	uint64 Paire(uint32 A, uint32 B) { return A < B ? ((uint64)A << 32) | B : ((uint64)B << 32) | A; }
}

bool UVCFouleSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !GetNameSafe(Outer).Contains(TEXT("L_Bayou")) && !GetNameSafe(Outer).Contains(TEXT("L_GardenDistrict")) && !GetNameSafe(Outer).Contains(TEXT("L_RouteFleuve")) && !GetNameSafe(Outer).Contains(TEXT("L_P2"));
}

bool UVCFouleSousSysteme::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCFouleSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFouleSousSysteme, STATGROUP_Tickables);
}

void UVCFouleSousSysteme::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	const auto Change = [this](ULevel*, UWorld* M) { if (M == GetWorld()) bCasesChangees = true; };
	CaseAjoutee = FWorldDelegates::LevelAddedToWorld.AddWeakLambda(this, Change);
	CaseRetiree = FWorldDelegates::LevelRemovedFromWorld.AddWeakLambda(this, Change);
}

void UVCFouleSousSysteme::Recense()
{
	UWorld* W = GetWorld();
	if (!ClassePassant)
	{
		ClassePassant = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Passant.BP_Passant_C"));
		ClasseFigurant = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Figurant.BP_Figurant_C"));
		ClasseVoiture = LoadClass<AActor>(nullptr, TEXT("/Game/Foule/BP_Voiture.BP_Voiture_C"));
		if (ClassePassant)
		{
			PDist = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Dist"));
			PVitesse = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Vitesse"));
			PCote = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Cote"));
			PAvance = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Avance"));
			PCadence = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Cadence"));
			PRayonSonde = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("RayonSonde"));
			PEnMarche = FindFProperty<FBoolProperty>(ClassePassant, TEXT("EnMarche"));
			PAnim = FindFProperty<FObjectProperty>(ClassePassant, TEXT("Anim"));
			PAnimArret = FindFProperty<FObjectProperty>(ClassePassant, TEXT("AnimArret"));
			PAttente = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Attente"));
			PTempsArret = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("TempsArret"));
			PTete = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("Tete"));
			PAnimPos = FindFProperty<FDoubleProperty>(ClassePassant, TEXT("AnimPos"));
		}
		if (ClasseVoiture)
		{
			PDistV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("Dist"));
			PVitesseV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("Vitesse"));
			PMarcheV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("Marche"));
			PAttenteV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("Attente"));
			PTempsArretV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("TempsArret"));
			PBouchonV = FindFProperty<FDoubleProperty>(ClasseVoiture, TEXT("Bouchon"));
		}
		UE_LOG(LogVCFoule, Log, TEXT("classes : passant %s, figurant %s, voiture %s ; variables Dist %s, Cote %s, EnMarche %s, AnimArret %s, RayonSonde %s ; voiture Dist %s, Marche %s"),
			ClassePassant ? TEXT("oui") : TEXT("non"), ClasseFigurant ? TEXT("oui") : TEXT("non"), ClasseVoiture ? TEXT("oui") : TEXT("non"),
			PDist ? TEXT("oui") : TEXT("non"), PCote ? TEXT("oui") : TEXT("non"), PEnMarche ? TEXT("oui") : TEXT("non"), PAnimArret ? TEXT("oui") : TEXT("non"),
			PRayonSonde ? TEXT("oui") : TEXT("non"), PDistV ? TEXT("oui") : TEXT("non"), PMarcheV ? TEXT("oui") : TEXT("non"));
	}
	if (!ClassePassant || !PDist || !PCote || !PAvance)
	{
		return;
	}
	// états gardés d'un recensement à l'autre (les acteurs restent, d'autres arrivent ou partent avec les cases du monde partitionné) :
	// tout l'état du groupe (écart, retenue, croisement, arrêt M7...) et celui de chaque membre (position, vitesse, corps tourné)
	TMap<FString, FGroupe> Anciens;
	TMap<const AActor*, FMembre> AnciensM;
	for (FGroupe& G : Groupes)
	{
		for (const FMembre& M : G.Membres) if (M.Acteur.IsValid()) AnciensM.Add(M.Acteur.Get(), M);
		if (G.Membres.Num() && G.Membres[0].Acteur.IsValid())
		{
			const AActor* A = G.Membres[0].Acteur.Get();
			FString Cle = A->GetName();
			for (const FName& T : A->Tags)
			{
				const FString S = T.ToString();
				if (S.StartsWith(TEXT("vc_groupe="))) { Cle = S; break; }
			}
			Anciens.Add(Cle, MoveTemp(G));
		}
	}
	Groupes.Reset();
	ParActeur.Reset();
	TMap<FString, int32> ParCle;
	for (TActorIterator<AActor> It(W, ClassePassant); It; ++It)
	{
		AActor* A = *It;
		if (!IsValid(A)) continue;
		FString Cle = A->GetName();
		bool bM4 = false;
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(TEXT("vc_groupe="))) Cle = S;
			else if (S == TEXT("vc_m4")) bM4 = true;
		}
		FMembre M;
		if (const FMembre* Am = AnciensM.Find(A)) M = *Am;
		M.Acteur = A;
		M.Corps = nullptr;
		M.Mesh = nullptr;
		for (UActorComponent* C : A->GetComponents())
		{
			if (C && C->GetFName() == TEXT("Corps")) M.Corps = Cast<USceneComponent>(C);
			if (C && C->GetFName() == TEXT("Mesh")) M.Mesh = Cast<USkeletalMeshComponent>(C);
		}
		M.Cote = PCote ? PCote->GetPropertyValue_InContainer(A) : 0.0;
		M.Avance = PAvance ? PAvance->GetPropertyValue_InContainer(A) : 0.0;
		int32* Gi = ParCle.Find(Cle);
		if (!Gi)
		{
			FGroupe NG;
			if (FGroupe* Ancien = Anciens.Find(Cle))
			{
				NG = MoveTemp(*Ancien);
				NG.Membres.Reset();
			}
			NG.Chemin = A->FindComponentByClass<USplineComponent>();
			NG.bM4 = bM4;
			NG.Phase = Groupes.Num();
			NG.Prio = GetTypeHash(Cle);
			{ bool bN; FVCScenes::Lit(A, NG.Seuil, NG.Profil, bN); }
			Gi = &ParCle.Add(Cle, Groupes.Add(MoveTemp(NG)));
		}
		Groupes[*Gi].Membres.Add(M);
		ParActeur.Add(A, *Gi);
	}
	for (FGroupe& G : Groupes)
	{
		G.CoteMin = G.CoteMax = G.AvanceMax = 0.0;
		for (const FMembre& M : G.Membres)
		{
			G.CoteMin = FMath::Min(G.CoteMin, M.Cote);
			G.CoteMax = FMath::Max(G.CoteMax, M.Cote);
			G.AvanceMax = FMath::Max(G.AvanceMax, M.Avance);
		}
	}
	RegleRayonSonde(CVarEvitement.GetValueOnGameThread() != 0);
	Fixes.Reset();
	Musiciens.Reset();
	Discutants.Reset();
	MeshFigurants.Reset();
	Heures.Reset();
	TArray<AActor*> DeMetier, DeScene;
	if (!Scenes.IsValid()) Scenes = MakeShared<FVCScenes>();
	if (!Metiers.IsValid()) Metiers = MakeShared<FVCMetiers>();
	if (ClasseFigurant)
	{
		for (TActorIterator<AActor> It(W, ClasseFigurant); It; ++It)
		{
			if (!IsValid(*It)) continue;
			if (USkeletalMeshComponent* Mf = It->FindComponentByClass<USkeletalMeshComponent>()) MeshFigurants.Add(Mf);
			if (Metiers->EstMetier(*It)) { DeMetier.Add(*It); continue; }      // (M7) ils bougent : VCMetiers les ajoute aux entités sondées
			if ((*It)->Tags.Contains(FName(TEXT("vc_activite=musicien"))) || (*It)->Tags.Contains(FName(TEXT("vc_profil=musicien")))) Musiciens.Add(*It);
			if (FVCScenes::Etiquette(*It, TEXT("vc_musique=")) >= 0) DeScene.Add(*It);
			if (Scenes->EstScene(*It)) { DeScene.Add(*It); continue; }       // VCScenes les ajoute aux entités sondées
			{
				FHeure He;
				bool bN;
				FVCScenes::Lit(*It, He.Seuil, He.Profil, bN);
				He.Acteur = *It;
				He.Pos = V2((*It)->GetActorLocation());
				if (He.Seuil >= 0.f) Heures.Add(He);
				if ((*It)->IsHidden()) continue;                                   // absent à cette heure
			}
			if ((*It)->Tags.Contains(FName(TEXT("vc_activite=discussion")))) Discutants.Add(*It);
			// assis (capsule sans collision, foule.py) : sur un siège que les trajets contournent déjà (obstacles.py) ; on ne le compte pas
			bool bAssis = false;
			for (UActorComponent* C : (*It)->GetComponents())
			{
				if (C && C->GetFName() == TEXT("Capsule"))
				{
					const UPrimitiveComponent* Pc = Cast<UPrimitiveComponent>(C);
					bAssis = Pc && Pc->GetCollisionEnabled() == ECollisionEnabled::NoCollision;
					break;
				}
			}
			if (!bAssis) Fixes.Add({ V2((*It)->GetActorLocation()), FVector2D::ZeroVector, (float)RAYON_CORPS, -1, 0 });
		}
	}
	Metiers->Recense(W, DeMetier);
	Scenes->Recense(W, DeScene);
	for (FGroupe& G : Groupes) for (FMembre& M : G.Membres) Scenes->Tient(M.Acteur.Get(), M.Mesh);
	TMap<const AActor*, FVoiture> AnciennesV;
	for (const FVoiture& V : Voitures) if (V.Acteur.IsValid()) AnciennesV.Add(V.Acteur.Get(), V);
	Voitures.Reset();
	if (ClasseVoiture)
	{
		for (TActorIterator<AActor> It(W, ClasseVoiture); It; ++It)
		{
			AActor* A = *It;
			if (!IsValid(A)) continue;
			if (const FVoiture* Av = AnciennesV.Find(A)) { Voitures.Add(*Av); continue; }
			FVoiture V;
			V.Acteur = A;
			V.Chemin = A->FindComponentByClass<USplineComponent>();
			V.Phase = Voitures.Num();
			for (UActorComponent* C : A->GetComponents())
			{
				if (!C) continue;
				if (C->GetFName() == TEXT("Corps")) V.Corps = Cast<USceneComponent>(C);
				if (C->GetFName() == TEXT("Sonde")) V.Sonde = Cast<UPrimitiveComponent>(C);
				if (C->GetFName() == TEXT("Caisse"))
				{
					if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C); I && I->GetStaticMesh())
					{
						const FBox B = I->GetStaticMesh()->GetBoundingBox();      // maillage tourné de -90 degrés : sa longueur est son Y
						V.DemiLong = FMath::Max(150.f, (float)(B.Max.Y - B.Min.Y) * 0.5f);
					}
				}
				if (C->GetFName() == TEXT("Mule"))
				{
					if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C); I && I->GetInstanceCount() > 0 && I->GetStaticMesh() && !I->GetStaticMesh()->GetName().EndsWith(TEXT("__verre"))) { V.Avant = 450.f; V.Mule = I; }
				}
			}
			Voitures.Add(V);
		}
	}
	PrendLaMain(Natif());
	RecenseTrafic();
}

UVCFouleSousSysteme::FGroupe* UVCFouleSousSysteme::GroupeDe(const AActor* Membre)
{
	const int32* I = Membre ? ParActeur.Find(Membre) : nullptr;
	return (I && Groupes.IsValidIndex(*I)) ? &Groupes[*I] : nullptr;
}

void UVCFouleSousSysteme::RegleRayonSonde(bool bActif)
{
	// Le Blueprint arrête un marcheur quand le joueur est à moins de RayonSonde de sa ligne (foule.py) ; pour les marcheurs M4, c'est ce greffon qui
	// s'en charge (écart, distance personnelle, arrêt) : rayon 0 tant que l'évitement tourne, rendu (90 cm + demi-largeur du groupe) s'il est coupé.
	if (!PRayonSonde) return;
	for (const FGroupe& G : Groupes)
	{
		if (!G.bM4) continue;
		const double Voulu = bActif ? 0.0 : 90.0 + 0.5 * (G.CoteMax - G.CoteMin);
		for (const FMembre& M : G.Membres)
		{
			if (AActor* A = M.Acteur.Get())
			{
				if (FMath::Abs(PRayonSonde->GetPropertyValue_InContainer(A) - Voulu) > 0.5) PRayonSonde->SetPropertyValue_InContainer(A, Voulu);
			}
		}
	}
}

void UVCFouleSousSysteme::Intervalles(const FGroupe& G, const TArray<FVu>& Vus, bool bProfil, TArray<FVector2D, TInlineAllocator<16>>& Out) const
{
	Out.Reset();
	const bool bTous = bProfil && G.Bloque > 3.0;      // bloqué depuis 3 s : de profil aussi pour dépasser quelqu'un d'arrêté (sinon impasse)
	for (const FVu& U : Vus)
	{
		const double Rr = (bProfil && (U.bFace || bTous) && U.Genre == 0) ? 2.0 * RAYON_PROFIL : U.Rayon;
		Out.Add(FVector2D(U.La - Rr - G.CoteMax, U.La + Rr - G.CoteMin));
	}
}

void UVCFouleSousSysteme::Sonde(int32 Gi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	FGroupe& G = Groupes[Gi];
	AActor* A0 = G.Membres[0].Acteur.Get();
	USplineComponent* Ch = G.Chemin;
	const double L = Ch->GetSplineLength();
	if (L <= 1.0) return;
	const bool bLot2 = CVarLot2.GetValueOnGameThread() != 0;
	const double D = PDist->GetPropertyValue_InContainer(A0);
	const double V = PVitesse ? PVitesse->GetPropertyValue_InContainer(A0) : 120.0;
	const FVector2D P0 = V2(Ch->GetLocationAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World));
	FVector2D F = V2(Ch->GetDirectionAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World)).GetSafeNormal();
	if (F.IsNearlyZero()) return;
	const FVector2D R(-F.Y, F.X);                  // droite (repère d'Unreal), comme GetRightVector du Blueprint
	const double Portee = PORTEE_MIN + V * HORIZON + G.AvanceMax;
	// (lot 2) vue plus loin pour ce qui vient vers nous : la rencontre compte si elle est à moins de HORIZON2 s
	const double PorteeL = bLot2 ? FMath::Max(Portee, FMath::Min(PORTEE_MIN + (V + 150.0) * HORIZON2, PORTEE_MAX) + G.AvanceMax) : Portee;
	// place libre (cm) : la plus petite entre ici et le bout de la sonde (lot 2 : jusqu'à 1,5 fois la portée ordinaire)
	double PlG = 0.0, PlD = 0.0;
	if (G.bM4)
	{
		PlG = PlD = 1e9;
		const double Pe = bLot2 ? Portee * 1.5 : Portee;
		for (double S : { 0.0, G.AvanceMax, Pe * 0.25, Pe * 0.5, Pe * 0.75, Pe })
		{
			if (!bLot2 && (S == Pe * 0.25 || S == Pe * 0.75)) continue;
			const FVector Sc = Ch->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(D + S, L));
			PlG = FMath::Min(PlG, Sc.Y * 100.0);
			PlD = FMath::Min(PlD, Sc.Z * 100.0);
		}
		PlG = FMath::Max(0.0, PlG);
		PlD = FMath::Max(0.0, PlD);
	}
	G.PlaceG = PlG;
	G.PlaceD = PlD;
	// ce qui est vu devant : personnes à venir (position prédite) ; freinage devant les voitures
	TArray<FVu> Vus;
	Vus.Reserve(16);
	double Voiture = 1e9;
	const double Avance = V * (1.0 - G.Retenue);
	const FVector2D Centre = P0 + F * (PorteeL * 0.5);
	const bool bM7 = CVarVivant.GetValueOnGameThread() != 0;
	G.bEcarteJoueur = false;
	G.FaceQui = nullptr;
	double FaceMin = 1e9;
	int32 iFace = -1;
	const FIntPoint C0 = Case(Centre - FVector2D(PorteeL * 0.5 + 200.0, PorteeL * 0.5 + 200.0));
	const FIntPoint C1 = Case(Centre + FVector2D(PorteeL * 0.5 + 200.0, PorteeL * 0.5 + 200.0));
	for (int32 cx = C0.X; cx <= C1.X; ++cx)
	{
		for (int32 cy = C0.Y; cy <= C1.Y; ++cy)
		{
			const TArray<int32>* Liste = Grille.Find(FIntPoint(cx, cy));
			if (!Liste) continue;
			for (int32 k : *Liste)
			{
				const FEntite& E = Ent[k];
				if (E.Groupe == Gi) continue;
				if (bM7 && E.Genre == 2) continue;                       // (M7) le joueur : plus bas, de plus loin et avec sa distance personnelle
				const FVector2D Rel = E.Pos - P0;
				const double Le = FVector2D::DotProduct(Rel, F);
				const double Rayon = RAYON_CORPS + E.Rayon + JEU;
				if (Le < -Rayon * 0.5 || Le > PorteeL + G.AvanceMax) continue;
				double La = FVector2D::DotProduct(Rel, R);
				if (E.Genre == 1)
				{
					// voiture ou calèche qui roule : on ne la contourne pas, on l'attend si elle passe devant (ou va passer)
					if (Le > Portee + G.AvanceMax) continue;
					const double T = FMath::Clamp(Le / FMath::Max(Avance, 50.0), 0.0, 2.0);
					const double LaP = La + FVector2D::DotProduct(E.Vit, R) * T;
					bool bTravers = (LaP - Rayon < G.Ecart + G.CoteMax) && (LaP + Rayon > G.Ecart + G.CoteMin);
					const bool bMaintenant = (La - Rayon < G.Ecart + G.CoteMax) && (La + Rayon > G.Ecart + G.CoteMin);
					// (lot 2) arrêtée, ou qui s'arrête pour nous (nous sommes sur sa trajectoire) : on ne l'attend que si sa caisse est devant nous
					if (bLot2 && (E.Vit.SizeSquared() < 60.0 * 60.0 || G.bPrioVoiture)) bTravers = false;
					if (bTravers || bMaintenant) Voiture = FMath::Min(Voiture, FMath::Max(0.0, Le - Rayon));
					continue;
				}
				if (!bLot2 && G.Faufile > 0.0 && E.Genre == 0) continue;     // sortie de blocage (avant le lot 2) : on ignore les autres passants
				const double Rapproche = Avance - FVector2D::DotProduct(E.Vit, F);
				if (bLot2 && Le > Portee && Le / FMath::Max(Rapproche, 30.0) > HORIZON2) continue;     // loin et sans se rapprocher vite
				FVu U;
				U.Le = Le;
				U.Rayon = Rayon;
				U.Groupe = E.Groupe;
				U.Genre = E.Genre;
				U.Rapproche = Rapproche;
				const FGroupe* B = (E.Groupe >= 0 && Groupes.IsValidIndex(E.Groupe)) ? &Groupes[E.Groupe] : nullptr;
				if (B && FVector2D::DotProduct(F, B->Dir) < -0.5)
				{
					U.bFace = true;
					U.bCede = B->bCede;
				}
				if (!(bLot2 && U.bFace))
				{
					const double T = Le > 0.0 ? FMath::Clamp(Le / FMath::Max(Rapproche, 30.0), 0.0, bLot2 ? HORIZON2 : 2.5) : 0.0;
					La += FVector2D::DotProduct(E.Vit, R) * T;
				}
				U.La = La;
				Vus.Add(U);
				if (U.bFace && Le > 0.0 && Le < FaceMin && FMath::Abs(U.La - G.Ecart) < Rayon + 100.0)      // en face et sur notre passage
				{
					FaceMin = Le;
					iFace = Vus.Num() - 1;
					G.FaceLa = U.La - G.Ecart;
					G.FaceQui = B->Membres.Num() ? B->Membres[0].Acteur : nullptr;
				}
			}
		}
	}
	G.FaceDist = FaceMin;
	// (lot 2) croisement face à face : les deux choisissent le même côté d'après leur décalage actuel (la même valeur vue de part et d'autre),
	// à droite sauf s'ils sont déjà décalés vers la gauche ; chacun compte que l'autre fera la moitié de l'écart (s'il en a la place)
	if (iFace >= 0)
	{
		if (G.CoteGarde <= 0.0) G.Cote = (Vus[iFace].La - G.Ecart > 20.0) ? -1 : 1;
		G.CoteGarde = 1.5;
	}
	const int32 Pref = iFace >= 0 ? G.Cote : 1;
	if (bLot2)
	{
		for (FVu& U : Vus)
		{
			if (!U.bFace || U.bCede) continue;
			const FGroupe& B = Groupes[U.Groupe];
			if (!B.bM4) continue;
			// il fera la moitié de ce qui manque pour passer (pas une moitié fixe : deux lignes déjà un peu décalées attendaient chacune
			// que l'autre fasse tout, et personne ne bougeait avant d'être au contact)
			const double LaNeutre = U.La + B.Ecart;           // son écart est à sa droite, notre gauche
			const double Manque = Pref > 0 ? LaNeutre + U.Rayon - G.CoteMin : U.Rayon + G.CoteMax - LaNeutre;
			const double Donne = FMath::Clamp(0.5 * Manque, 0.0, Pref > 0 ? B.PlaceD : B.PlaceG);
			const double LaFin = LaNeutre - Pref * Donne;
			U.La = Pref > 0 ? FMath::Min(U.La, LaFin) : FMath::Max(U.La, LaFin);
		}
	}
	// (M7) le joueur : vu de plus loin (vc.vivant.joueur.portee), distance personnelle (vc.vivant.joueur.rayon) qui se réduit s'il bloque
	// le passage plus d'une seconde (il se faufile au lieu d'attendre sans fin ; lot 2 : jamais sous 40 cm, soit 70 cm entre les axes)
	int32 iCam = -1;
	double RayonCamP = RAYON_CORPS + RAYON_JOUEUR + JEU;
	if (bM7 && Ent.Num() && Ent.Last().Genre == 2)
	{
		const FEntite& E = Ent.Last();
		const FVector2D Rel = E.Pos - P0;
		const double Le = FVector2D::DotProduct(Rel, F);
		const double PersoMin = bLot2 ? JOUEUR_MIN : 20.0;
		const double Perso = FMath::Lerp(FMath::Max((double)CVarJoueurRayon.GetValueOnGameThread(), PersoMin), PersoMin, FMath::Clamp((G.BloqueJoueur - 1.0) / 2.0, 0.0, 1.0));
		const double Rayon = RAYON_CORPS + Perso;
		const double PorteeC = FMath::Max(Portee, (double)CVarJoueurPortee.GetValueOnGameThread());
		if (Le >= -Rayon * 0.5 && Le <= PorteeC + G.AvanceMax)
		{
			double La = FVector2D::DotProduct(Rel, R);
			const double Rapproche = Avance - FVector2D::DotProduct(E.Vit, F);
			const double T = Le > 0.0 ? FMath::Clamp(Le / FMath::Max(Rapproche, 30.0), 0.0, 2.5) : 0.0;
			La += FVector2D::DotProduct(E.Vit, R) * T;
			FVu U;
			U.Le = Le; U.La = La; U.Rayon = Rayon; U.Genre = 2; U.Rapproche = Rapproche;
			Vus.Add(U);
			iCam = Vus.Num() - 1;
			RayonCamP = FMath::Min(RayonCamP, Rayon);
		}
		else if (bLot2 && Le < -Rayon * 0.5 && Le > -250.0 && Rel.SizeSquared() < 220.0 * 220.0)
		{
			// (lot 2) le joueur arrive de côté ou de dos (il nous rattrape) : on s'écarte de sa route, sans s'arrêter pour lui
			const FVector2D Vrel = E.Vit - F * Avance;
			if (FVector2D::DotProduct(Vrel, -Rel) > 20.0)
			{
				FVu U;
				U.Le = Le; U.La = FVector2D::DotProduct(Rel, R); U.Rayon = RAYON_CORPS + RAYON_JOUEUR + JEU; U.Genre = 2; U.bArriere = true;
				Vus.Add(U);
			}
		}
	}
	TArray<FVector2D, TInlineAllocator<16>> Interdits;
	Intervalles(G, Vus, false, Interdits);
	G.bMenace = Vus.Num() > 0;
	bool bSansArriere = false;
	auto Libre = [&](double E)
	{
		for (int32 k = 0; k < Interdits.Num(); ++k)
		{
			if (bSansArriere && Vus[k].bArriere) continue;
			const FVector2D& I = Interdits[k];
			if (E > I.X && E < I.Y) return false;
		}
		return true;
	};
	const double Mini = -PlG, Maxi = PlD;
	double Cible = G.EcartCible;
	bool bTrouve = false;
	bool bProfil = false;
	if (G.bMenace)
	{
		G.Garde = GARDE;
		// candidats : 0, l'écart actuel, les bords des intervalles (bornés à la place libre) ; préférence au côté du croisement (la droite d'habitude)
		auto Cherche = [&]()
		{
			TArray<double, TInlineAllocator<40>> Cand = { 0.0, G.Ecart, Mini, Maxi };
			for (const FVector2D& I : Interdits) { Cand.Add(I.X - 1.0); Cand.Add(I.Y + 1.0); }
			double Meilleur = 1e18;
			for (double E : Cand)
			{
				if (E < Mini - 0.01 || E > Maxi + 0.01 || !Libre(E)) continue;
				const double Cout = FMath::Abs(E) + 0.6 * FMath::Abs(E - G.Ecart) + (E * Pref < 0.0 ? 10.0 : 0.0);
				if (Cout < Meilleur) { Meilleur = Cout; Cible = E; bTrouve = true; }
			}
		};
		Cherche();
		if (!bTrouve && iCam >= 0)
		{
			// (M7) pas de place pour la distance personnelle : on la réduit à celle de M4 plutôt que de s'arrêter
			Vus[iCam].Rayon = RayonCamP;
			Intervalles(G, Vus, false, Interdits);
			Cherche();
		}
		if (!bTrouve && bLot2 && (iFace >= 0 || G.Bloque > 3.0))
		{
			// (lot 2) croisement serré : épaules effacées, de profil
			Intervalles(G, Vus, true, Interdits);
			Cherche();
			bProfil = bTrouve;
		}
		if (!bTrouve && bLot2)
		{
			bSansArriere = true;                       // Le joueur qui arrive par derrière ne nous arrête pas
			Cherche();
		}
	}
	else if (G.Garde <= 0.0)
	{
		Cible = 0.0;
		bTrouve = true;
	}
	else
	{
		bTrouve = true;
	}
	if (bProfil && !G.bProfil) ++NbProfils;
	G.bProfil = bProfil;
	Cible = FMath::Clamp(Cible, Mini, Maxi);
	G.EcartCible = Cible;
	if (iCam >= 0)
	{
		// (M7) s'écarte à cause d'elle : l'écart choisi sort de l'intervalle qu'elle occupe et n'est pas nul
		const FVector2D& I = Interdits[iCam];
		G.bEcarteJoueur = FMath::Abs(Cible) > 10.0 && !(Cible > I.X && Cible < I.Y) && (0.0 > I.X && 0.0 < I.Y);
	}
	// ce qui barre l'écart actuel : le plus proche devant
	double ProcheBloque = 1e9, Rap = V, LeBloque = 0.0;
	bool bJoueur = false, bFaceBloque = false;
	int32 QuiBloque = -1;
	for (int32 k = 0; k < Vus.Num(); ++k)
	{
		const FVu& U = Vus[k];
		if (U.bArriere) continue;
		const FVector2D& I = Interdits[k];
		if (!(G.Ecart > I.X && G.Ecart < I.Y)) continue;
		const double Rr = (bProfil && (U.bFace || G.Bloque > 3.0) && U.Genre == 0) ? 2.0 * RAYON_PROFIL : U.Rayon;
		const double Pb = FMath::Max(0.0, U.Le - Rr);
		if (Pb < ProcheBloque)
		{
			ProcheBloque = Pb;
			bJoueur = U.Genre == 2;
			QuiBloque = U.Groupe;
			bFaceBloque = U.bFace;
			Rap = U.Rapproche;
			LeBloque = U.Le;
		}
	}
	// retenue : rien qui barre ; le temps de s'écarter ; aucun écart possible (on attend) ; voiture devant
	double Ret = 0.0;
	if (ProcheBloque < 1e8)
	{
		if (!bTrouve)
		{
			Ret = 1.0 - FMath::Clamp((ProcheBloque - 25.0) / 150.0, 0.0, 1.0);
		}
		else
		{
			const double TempsEcart = FMath::Abs(Cible - G.Ecart) / VLAT;
			const double TempsArrivee = ProcheBloque / FMath::Max(bLot2 ? Rap : V, 30.0);
			if (TempsArrivee < TempsEcart) Ret = FMath::Clamp(1.0 - TempsArrivee / FMath::Max(TempsEcart, 0.01), 0.0, 0.85);
			if (ProcheBloque < 25.0) Ret = 1.0;
		}
	}
	G.bBloqueParGens = Ret > 0.9 && !bJoueur;
	G.Cause = Ret > 0.9 ? (bJoueur ? 2 : 1) : 0;
	G.CauseDist = ProcheBloque;
	G.CauseQui = (G.bBloqueParGens && Groupes.IsValidIndex(QuiBloque) && Groupes[QuiBloque].Membres.Num()) ? Groupes[QuiBloque].Membres[0].Acteur : nullptr;
	if (Voiture < 1e8) Ret = FMath::Max(Ret, 1.0 - FMath::Clamp((Voiture - 60.0) / 200.0, 0.0, 1.0));
	if (Voiture < 1e8 && Ret > 0.9) { G.bBloqueParGens = false; G.Cause = 3; G.CauseDist = Voiture; G.CauseQui = nullptr; }
	G.RetenueCible = Ret;
	// (lot 2) vitesse latérale : l'écart se termine environ 1 s avant la rencontre (sans à-coup), plus doucement pour revenir sur la ligne
	if (bLot2)
	{
		const double Reste = FMath::Abs(Cible - G.Ecart);
		if (ProcheBloque < 1e8)
		{
			const double Tenc = ProcheBloque / FMath::Max(Rap, 30.0);
			G.VLat = FMath::Clamp(Reste / FMath::Max(Tenc - 1.0, 0.4), VLAT_MIN, VLAT);
		}
		else
		{
			G.VLat = G.bMenace ? VLAT * 0.6 : 35.0;
		}
	}
	// mesure : distance à laquelle commence un écart pour un marcheur qui vient en face
	if (FMath::Abs(Cible) > 10.0 && FMath::Abs(G.Ecart) < 3.0 && !G.bEcartFace && bFaceBloque && ProcheBloque < 1e8)
	{
		DebutsEcartFace.Add(LeBloque);
		G.bEcartFace = true;
	}
	if (FMath::Abs(Cible) < 3.0 && FMath::Abs(G.Ecart) < 3.0) G.bEcartFace = false;
	++NbSondes;
}

void UVCFouleSousSysteme::SondeVoiture(int32 Vi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	// Couloir de la caisse le long de son chemin, de l'avant jusqu'à la distance d'arrêt (plus une marge) : un piéton ou le joueur qui y est, ou
	// qui y sera quand l'avant arrive (position prédite à 1,2 s au plus), fait freiner la voiture pour s'arrêter MARGE_VOITURE avant lui.
	FVoiture& V = Voitures[Vi];
	AActor* A = V.Acteur.Get();
	if (!A || !V.Chemin || !PDistV) return;
	const double L = V.Chemin->GetSplineLength();
	if (L <= 1.0) return;
	const double D = PDistV->GetPropertyValue_InContainer(A);
	const double Vnom = PVitesseV ? FMath::Max(PVitesseV->GetPropertyValue_InContainer(A), 50.0) : 450.0;
	const double Vit = V.Vit.Size();
	const double Front = V.DemiLong + V.Avant;
	const double Vref = FMath::Max(Vit, Vnom * 0.6);
	const double Portee = Front + MARGE_VOITURE + Vref * Vref / (2.0 * FREIN) + 300.0;
	double Gap = 1e9;
	int32 Qui = -1;
	for (double s = Front - 60.0; s <= Portee; s += 90.0)
	{
		const float Sd = (float)FMath::Fmod(D + s, L);
		const FVector2D Q = V2(V.Chemin->GetLocationAtDistanceAlongSpline(Sd, ESplineCoordinateSpace::World));
		const FVector2D Fq = V2(V.Chemin->GetDirectionAtDistanceAlongSpline(Sd, ESplineCoordinateSpace::World)).GetSafeNormal();
		const FVector2D Rq(-Fq.Y, Fq.X);
		const double t = FMath::Clamp((s - Front) / FMath::Max(Vit, 150.0), 0.0, 1.2);
		const FIntPoint C = Case(Q);
		for (int32 dx = -1; dx <= 1; ++dx)
		{
			for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* Liste = Grille.Find(FIntPoint(C.X + dx, C.Y + dy));
				if (!Liste) continue;
				for (int32 k : *Liste)
				{
					const FEntite& E = Ent[k];
					if (E.Genre == 1 && E.Voiture != -2) continue;   // (-2 : véhicule conduit, on s'arrête devant lui)
					if (E.Genre == 0 && E.Groupe < 0) continue;      // figurants et métiers : sur les trottoirs, les terrasses
					for (int32 p = 0; p < 2; ++p)
					{
						const FVector2D Pp = p == 0 ? E.Pos : E.Pos + E.Vit * t;
						const FVector2D Rel = Pp - Q;
						const double Lon = FVector2D::DotProduct(Rel, Fq);
						if (FMath::Abs(Lon) > 50.0) continue;
						if (FMath::Abs(FVector2D::DotProduct(Rel, Rq)) > DEMI_VOITURE + E.Rayon + 15.0) continue;
						const double g = s + Lon - Front - E.Rayon;
						if (g < Gap) { Gap = g; Qui = E.Genre == 2 ? -2 : E.Groupe; }
					}
				}
			}
		}
	}
	V.Gap = Gap;
	V.Qui = Qui;
	double Ret = 0.0;
	if (Gap < 1e8)
	{
		const double Va = FMath::Sqrt(2.0 * FREIN * FMath::Max(0.0, Gap - MARGE_VOITURE));
		Ret = FMath::Clamp(1.0 - Va / Vnom, 0.0, 1.0);
		if (Gap < MARGE_VOITURE + 15.0) Ret = 1.0;
		// le piéton passe devant si la voiture peut s'arrêter sans brutalité ; sinon c'est lui qui attend (voiture proche en mouvement)
		const bool bPeut = Vit < 60.0 || Vit * Vit / (2.0 * FMath::Max(Gap - MARGE_VOITURE, 1.0)) < FREIN * 1.3;
		if (Ret > 0.02 && bPeut && Groupes.IsValidIndex(Qui)) Groupes[Qui].PrioVoitureT = 1.0;
		GapMinVoiture = FMath::Min(GapMinVoiture, Gap);
	}
	V.RetenueCible = Ret;
	V.bPietons = Ret > 0.02;
}

void UVCFouleSousSysteme::Heurts(int32 Vi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	const FVoiture& V = Voitures[Vi];
	const FVector2D P = V2(V.Corps->GetComponentLocation());
	const FVector2D Fw = V2(V.Corps->GetForwardVector()).GetSafeNormal();
	const FVector2D Rw(-Fw.Y, Fw.X);
	const FIntPoint C = Case(P);
	for (int32 dx = -2; dx <= 2; ++dx)
	{
		for (int32 dy = -2; dy <= 2; ++dy)
		{
			const TArray<int32>* Liste = Grille.Find(FIntPoint(C.X + dx, C.Y + dy));
			if (!Liste) continue;
			for (int32 k : *Liste)
			{
				const FEntite& E = Ent[k];
				if (E.Genre == 1 || (E.Genre == 0 && E.Groupe < 0)) continue;
				const FVector2D Rel = E.Pos - P;
				const double Lon = FVector2D::DotProduct(Rel, Fw), Lat = FMath::Abs(FVector2D::DotProduct(Rel, Rw));
				if (Lon > -V.DemiLong && Lon < V.DemiLong + V.Avant + E.Rayon - 10.0 && Lat < DEMI_VOITURE + E.Rayon - 10.0)
				{
					const uint64 Cle = ((uint64)Vi << 32) | (uint32)(E.Genre == 2 ? 0x7fffffff : E.Groupe);
					bool bDeja = false;
					PairesHeurts.Add(Cle, &bDeja);
					if (!bDeja) { ++NbHeurts; if (E.Genre == 2) ++NbHeurtsJoueur; }
				}
			}
		}
	}
}

void UVCFouleSousSysteme::AppliqueVoiture(FVoiture& V, double Dt)
{
	// La part retenue de l'avance que le Blueprint vient de faire est retirée de `Dist` ; la caisse est reposée sur le chemin ; la mule des calèches
	// marque l'arrêt (phase de sa foulée d'après la distance, amplitude réduite).
	const double Vnom = 450.0;
	const double Monte = V.RetenueCible >= 0.999 && V.Gap < MARGE_VOITURE + 15.0 ? 3.0 : FREIN * 1.5 / Vnom;
	V.Retenue += FMath::Clamp(V.RetenueCible - V.Retenue, -0.7 * Dt, Monte * Dt);
	AActor* A = V.Acteur.Get();
	if (!A || !V.Corps || !V.Chemin || !PDistV) return;
	const double L = V.Chemin->GetSplineLength();
	if (L <= 1.0) return;
	const double D = PDistV->GetPropertyValue_InContainer(A);
	double Dn = D;
	// Le Blueprint arrête net la voiture dès que le joueur est dans un disque de 4,2 m centré 4,8 m devant elle (même sur le trottoir). Quand c'est la
	// seule raison de son arrêt (ni zone d'arrêt d'un carrefour, ni voiture dans la boîte « Sonde »), ce greffon la conduit : elle avance à sa
	// vitesse moins la retenue (qui compte le joueur s'il est sur la trajectoire) ; elle ralentit et s'arrête devant lui, ou passe s'il est à côté.
	V.bReprend = false;
	if (V.bDPrec && CVarVoitPietons.GetValueOnGameThread() != 0 && CVarLot2.GetValueOnGameThread() != 0)
	{
		double dD = D - V.DPrec;
		if (dD < -0.5 * L) dD += L;
		APawn* Pw = UGameplayStatics::GetPlayerPawn(GetWorld(), 0);
		if (FMath::Abs(dD) < 0.01 && Pw)
		{
			const FVector P = V.Corps->GetComponentLocation();
			if (FVector::Dist2D(P + V.Corps->GetForwardVector() * 480.0, Pw->GetActorLocation()) < 420.0)
			{
				const bool bZone = V.Chemin->GetScaleAtDistanceAlongSpline((float)D).X > 0.5f
					&& (!PAttenteV || !PTempsArretV || PAttenteV->GetPropertyValue_InContainer(A) <= PTempsArretV->GetPropertyValue_InContainer(A));
				bool bFile = false;
				if (Natif()) bFile = V.bFile;
				else if (V.Sonde && ClasseVoiture)
				{
					TArray<AActor*> Devant;
					V.Sonde->GetOverlappingActors(Devant, ClasseVoiture);
					Devant.Remove(A);
					bFile = Devant.Num() > 0;
				}
				if (!bZone && !bFile)
				{
					const double Vnom2 = PVitesseV ? PVitesseV->GetPropertyValue_InContainer(A) : 450.0;
					Dn = FMath::Fmod(V.DPrec + Vnom2 * (1.0 - V.Retenue) * Dt + L, L);
					V.bReprend = true;
				}
			}
		}
	}
	if (!V.bReprend && V.bDPrec && V.Retenue > 0.001)
	{
		double dD = D - V.DPrec;
		if (dD < -0.5 * L) dD += L;
		if (dD > 0.0 && dD < 1500.0)
		{
			const double R = V.Retenue > 0.97 ? 1.0 : V.Retenue;
			Dn = FMath::Fmod(D - R * dD + L, L);
		}
	}
	V.DPrec = Dn;
	V.bDPrec = true;
	if (Natif())
	{
		PDistV->SetPropertyValue_InContainer(A, Dn);
		PoseVoiture(V, Dn, Dt);
		return;
	}
	if (FMath::Abs(Dn - D) < 0.01) return;
	PDistV->SetPropertyValue_InContainer(A, Dn);
	V.Corps->SetWorldLocation(V.Chemin->GetLocationAtDistanceAlongSpline((float)Dn, ESplineCoordinateSpace::World), false, nullptr, ETeleportType::TeleportPhysics);
	if (V.Mule)
	{
		const double N = FMath::Max(1.0, (double)FMath::RoundToInt(L / FOULEE_MULE));
		V.Mule->SetCustomPrimitiveDataFloat(0, (float)(Dn * N / L));
		const double Mar = V.bReprend ? 1.0 : (PMarcheV ? PMarcheV->GetPropertyValue_InContainer(A) : 1.0);
		V.Mule->SetCustomPrimitiveDataFloat(1, (float)(Mar * (1.0 - V.Retenue)));
	}
}

bool UVCFouleSousSysteme::GardeContact(const FGroupe& G, int32 Gi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille, double Dn, double EcartN) const
{
	// Vrai si aucun membre, posé à (Dn, EcartN), ne se rapproche d'un autre corps à moins du contact (CONTACT, CONTACT_JOUEUR). On ne refuse que les pas
	// qui rapprochent : celui qui est déjà trop près (le joueur qui se colle à lui) peut toujours s'éloigner.
	const double L = G.Chemin ? G.Chemin->GetSplineLength() : 0.0;
	if (L <= 1.0) return true;
	for (const FMembre& M : G.Membres)
	{
		if (!M.Corps || !M.bPosConnue) continue;
		// personne près de lui : sinon rien à calculer
		bool bPres = false;
		const FIntPoint C = Case(M.Pos);
		for (int32 dx = -1; dx <= 1 && !bPres; ++dx)
		{
			for (int32 dy = -1; dy <= 1 && !bPres; ++dy)
			{
				if (const TArray<int32>* Liste = Grille.Find(FIntPoint(C.X + dx, C.Y + dy)))
				{
					for (int32 k : *Liste)
					{
						const FEntite& E = Ent[k];
						if (E.Groupe == Gi || (E.Genre == 1 && E.Voiture != -2)) continue;
						if (FVector2D::DistSquared(E.Pos, M.Pos) < FMath::Square(CONTACT_JOUEUR + 110.0)) { bPres = true; break; }
					}
				}
			}
		}
		if (!bPres) continue;
		const float S = (float)FMath::Fmod(Dn + M.Avance, L);
		const FVector P = G.Chemin->GetLocationAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
		const FVector Dir = G.Chemin->GetDirectionAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
		const FVector2D F2 = FVector2D(Dir.X, Dir.Y).GetSafeNormal();
		const FVector2D Pn = V2(P) + FVector2D(-F2.Y, F2.X) * (M.Cote + EcartN);
		const FIntPoint Cn = Case(Pn);
		for (int32 dx = -1; dx <= 1; ++dx)
		{
			for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* Liste = Grille.Find(FIntPoint(Cn.X + dx, Cn.Y + dy));
				if (!Liste) continue;
				for (int32 k : *Liste)
				{
					const FEntite& E = Ent[k];
					if (E.Groupe == Gi || (E.Genre == 1 && E.Voiture != -2)) continue;
					const double Dmin = E.Genre == 2 ? CONTACT_JOUEUR : FMath::Max(CONTACT, RAYON_CORPS + E.Rayon - 14.0);
					const double Dnv = FVector2D::Distance(Pn, E.Pos);
					if (Dnv >= Dmin) continue;
					if (Dnv < FVector2D::Distance(M.Pos, E.Pos) - 0.05) return false;
				}
			}
		}
	}
	return true;
}

void UVCFouleSousSysteme::RepriseMarche(FGroupe& G)
{
	G.bArretM4 = false;
	for (FMembre& M : G.Membres)
	{
		AActor* A = M.Acteur.Get();
		if (!A || !M.Mesh || !PAnim) continue;
		if (UAnimationAsset* An = Cast<UAnimationAsset>(PAnim->GetObjectPropertyValue_InContainer(A)))
		{
			M.Mesh->PlayAnimation(An, true);
		}
	}
}

void UVCFouleSousSysteme::Applique(FGroupe& G, int32 Gi, double Dt, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	// Le Tick du Blueprint vient d'avancer `Dist` et de poser les corps ; on retire la part retenue de cette avance (lot 2 : ou on recule), on vérifie
	// qu'aucun pas ne rapproche deux corps au contact, puis on repose chaque corps à sa place (même calcul que le Blueprint : point du chemin à
	// Dist + Avance, plus Cote + écart à droite). Lot 2 : la position finale de chaque corps est gardée (c'est elle que voient les sondes).
	AActor* A0 = G.Membres[0].Acteur.Get();
	USplineComponent* Ch = G.Chemin;
	const double L = Ch->GetSplineLength();
	if (L <= 1.0) return;
	const bool bLot2 = CVarLot2.GetValueOnGameThread() != 0;
	const double D = PDist->GetPropertyValue_InContainer(A0);
	const double Dold = G.DPrec;
	const bool bOld = G.bDPrec;
	double Dn = D;
	if (G.bDPrec)
	{
		double dD = D - G.DPrec;
		if (dD < -0.5 * L) dD += L;
		if (dD > 0.0 && dD < 500.0)
		{
			const double R = G.Retenue > 0.9 ? 1.0 : G.Retenue;
			Dn = FMath::Fmod(D - R * dD + L, L);
		}
	}
	if (bLot2 && G.bRecule)
	{
		Dn = FMath::Fmod((bOld ? Dold : Dn) - RECUL_V * Dt + L, L);
	}
	double EcN = G.Ecart;
	if (bLot2 && bOld)
	{
		if (!GardeContact(G, Gi, Ent, Grille, Dn, EcN))
		{
			++NbGardes;
			Dn = Dold;                                 // pas d'avance à cette image
			if (G.bEcartPrec && !GardeContact(G, Gi, Ent, Grille, Dn, EcN))
			{
				EcN = G.EcartPrec;                     // ni de pas de côté vers l'autre
				G.Ecart = EcN;
				G.EcartV = 0.0;
			}
		}
		else if (G.bRecule)
		{
			G.Recul += RECUL_V * Dt;
		}
	}
	G.DPrec = Dn;
	G.bDPrec = true;
	const bool bMarche = PEnMarche ? PEnMarche->GetPropertyValue_InContainer(A0) : true;
	const bool bRecule = bLot2 && G.bRecule && bMarche;
	// animation : arrêt par la retenue -> AnimArret ; reprise -> Anim ; sinon cadence du pas selon l'allure ; recul : la marche à l'envers
	if (!bMarche)
	{
		G.bArretM4 = false;                            // le Blueprint s'est arrêté de lui-même (vitrine, le joueur) : il gère son animation
	}
	else if (bRecule)
	{
		if (G.bArretM4) RepriseMarche(G);
	}
	else if (G.Retenue > 0.9 && !G.bArretM4)
	{
		G.bArretM4 = true;
		for (FMembre& M : G.Membres)
		{
			AActor* A = M.Acteur.Get();
			if (!A || !M.Mesh || !PAnimArret) continue;
			if (UAnimationAsset* An = Cast<UAnimationAsset>(PAnimArret->GetObjectPropertyValue_InContainer(A))) M.Mesh->PlayAnimation(An, true);
		}
	}
	else if (G.bArretM4 && G.Retenue < 0.5)
	{
		RepriseMarche(G);
	}
	const bool bBouge = FMath::Abs(Dn - D) > 0.01 || FMath::Abs(EcN) > 0.5;
	for (FMembre& M : G.Membres)
	{
		AActor* A = M.Acteur.Get();
		if (!A) continue;
		if (Dn != D) PDist->SetPropertyValue_InContainer(A, Dn);
		if (bMarche && M.Mesh)
		{
			const double Cad = PCadence ? PCadence->GetPropertyValue_InContainer(A) : 1.0;
			M.Mesh->SetPlayRate(bRecule ? (float)(-0.55 * Cad) : (G.bArretM4 ? 1.f : (float)(Cad * G.AllureK * FMath::Max(1.0 - G.Retenue, 0.35))));
		}
		if (!M.Corps) continue;
		FVector2D Pf;
		if (Natif())
		{
			Pf = PoseMembre(G, M, Dn, L, EcN, Dt);
		}
		else if (bBouge)
		{
			const float S = (float)FMath::Fmod(Dn + M.Avance, L);
			const FVector P = Ch->GetLocationAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
			const FVector Dir = Ch->GetDirectionAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
			const FVector2D F2 = FVector2D(Dir.X, Dir.Y).GetSafeNormal();
			const FVector Droite(-F2.Y, F2.X, 0.0);
			const FVector Pw = P + Droite * (M.Cote + EcN);
			M.Corps->SetWorldLocation(Pw, false, nullptr, ETeleportType::TeleportPhysics);
			Pf = V2(Pw);
		}
		else
		{
			Pf = V2(M.Corps->GetComponentLocation());
		}
		if (bLot2)
		{
			M.Vit = (M.bPosConnue && Dt > 0.0) ? (Pf - M.Pos) / Dt : FVector2D::ZeroVector;
			if (M.Vit.SizeSquared() > 400.0 * 400.0) M.Vit = FVector2D::ZeroVector;      // (bouclage de la spline : saut)
			M.PosPrec = M.Pos;
			M.Pos = Pf;
			M.bPosConnue = true;
		}
	}
}

void UVCFouleSousSysteme::Mesure(const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	// Paires de marcheurs (groupes différents) dont les corps (positions affichées) sont à moins de 40 cm (traversée) ou 50 cm (frôlement) ;
	// chaque paire n'est comptée qu'à son entrée. Plus petite distance entre deux corps.
	struct FP { FVector2D P; uint32 Id; int32 G; };
	TArray<FP> Ps;
	TMap<FIntPoint, TArray<int32>> Gr;
	for (int32 Gi = 0; Gi < Groupes.Num(); ++Gi)
	{
		const FGroupe& G = Groupes[Gi];
		if (!G.Membres.Num() || !G.Membres[0].Acteur.IsValid() || !G.Membres[0].Acteur->IsActorTickEnabled()) continue;
		for (const FMembre& M : G.Membres)
		{
			if (!M.Corps || !M.Acteur.IsValid()) continue;
			const FVector2D P = V2(M.Corps->GetComponentLocation());
			Gr.FindOrAdd(FIntPoint(FMath::FloorToInt(P.X / 100.0), FMath::FloorToInt(P.Y / 100.0))).Add(Ps.Num());
			Ps.Add({ P, M.Acteur->GetUniqueID(), Gi });
		}
	}
	TSet<uint64> Proches, Froles;
	for (int32 i = 0; i < Ps.Num(); ++i)
	{
		const FIntPoint C(FMath::FloorToInt(Ps[i].P.X / 100.0), FMath::FloorToInt(Ps[i].P.Y / 100.0));
		for (int32 dx = -1; dx <= 1; ++dx)
		{
			for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* Liste = Gr.Find(FIntPoint(C.X + dx, C.Y + dy));
				if (!Liste) continue;
				for (int32 j : *Liste)
				{
					if (j <= i || Ps[j].G == Ps[i].G) continue;
					const double d = FVector2D::Distance(Ps[i].P, Ps[j].P);
					DistMinPaire = FMath::Min(DistMinPaire, d);
					const uint64 K = Paire(Ps[i].Id, Ps[j].Id);
					if (d < 40.0 || (d < 48.0 && PairesProches.Contains(K))) Proches.Add(K);
					if (d < 50.0 || (d < 58.0 && PairesFrolees.Contains(K))) Froles.Add(K);
				}
			}
		}
	}
	for (uint64 K : Proches) if (!PairesProches.Contains(K)) ++NbTraversees;
	for (uint64 K : Froles) if (!PairesFrolees.Contains(K)) ++NbFrolements;
	PairesProches = MoveTemp(Proches);
	PairesFrolees = MoveTemp(Froles);
}

void UVCFouleSousSysteme::SignalerVehicule(const UObject* Contexte, const FVector& Centre, const FVector& Avant, float Demi, const FVector& Vitesse, int32 Id)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr)
	{
		S->Externes.Add(Id, { FVector2D(Centre.X, Centre.Y), FVector2D(Avant.X, Avant.Y).GetSafeNormal(), FVector2D(Vitesse.X, Vitesse.Y), Demi, W->GetTimeSeconds() });
	}
}

void UVCFouleSousSysteme::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	UWorld* W = GetWorld();
	if (!W || !W->IsGameWorld()) return;
	const double T0 = FPlatformTime::Seconds();
	const double Maintenant = W->GetTimeSeconds();
	const bool bActif = CVarEvitement.GetValueOnGameThread() != 0;
	const bool bLot2 = CVarLot2.GetValueOnGameThread() != 0;
	const bool bNatif = Natif();
	if (bNatif != bNatifPrec || Maintenant >= ProchainRecensement || (bCasesChangees && Maintenant >= ProchainRecensement - 29.0))
	{
		bNatifPrec = bNatif;
		bCasesChangees = false;
		Recense();
		ProchainRecensement = Maintenant + (Maintenant < 10.0 ? 1.0 : 30.0);
	}
	if (!PDist || !PCote || !PAvance) return;
	const double Dt = FMath::Clamp((double)DeltaTime, 0.0, 0.25);
	++Image;
	MajVue();
	TickTrafic(Dt);
	const bool bTrafic = TraficActif();
	if (bNatif)
	{
		TickPigeons();
		TickLampes();
		TickFigurants();
	}
	if (!bActif)
	{
		if (bActifPrec)
		{
			for (FGroupe& G : Groupes)
			{
				G.Ecart = G.EcartCible = G.Retenue = G.RetenueCible = G.EcartV = 0.0;
				G.bDPrec = false;
				G.bCede = G.bRecule = false;
				for (FMembre& M : G.Membres) M.bPosConnue = false;
				if (G.bArretM4) RepriseMarche(G);       // (le Tick du Blueprint repose seul les corps à leur place à l'image suivante)
			}
			for (FVoiture& V : Voitures) { V.Retenue = V.RetenueCible = 0.0; V.bDPrec = false; V.bPietons = false; }
			RegleRayonSonde(false);
		}
		bActifPrec = false;
		if (bNatif)
		{
			for (FGroupe& G : Groupes)
			{
				if (!G.Membres.Num() || !G.Chemin || !G.Membres[0].Acteur.IsValid() || !G.Membres[0].Acteur->IsActorTickEnabled()) continue;
				G.Axe = V2(G.Membres[0].Corps ? G.Membres[0].Corps->GetComponentLocation() : FVector::ZeroVector);
				AvanceGroupe(G, Dt);
				const double L = G.Chemin->GetSplineLength();
				for (FMembre& M : G.Membres) if (M.Corps && M.Acteur.IsValid() && L > 1.0) M.Pos = PoseMembre(G, M, PDist->GetPropertyValue_InContainer(M.Acteur.Get()), L, 0.0, Dt);
			}
			for (int32 Vi = 0; Vi < Voitures.Num(); ++Vi)
			{
				FVoiture& V = Voitures[Vi];
				if (!V.Acteur.IsValid() || !V.Corps || !V.Chemin || !V.Acteur->IsActorTickEnabled()) continue;
				if (bTrafic) { V.Gap = 1e9; AvanceTrafic(Vi, Dt); continue; }
				AvanceVoiture(Vi, Dt);
				PoseVoiture(V, PDistV->GetPropertyValue_InContainer(V.Acteur.Get()), Dt);
			}
		}
		if (bNatif) TickOiseaux(Dt, nullptr);
		TickMetiers(DeltaTime, nullptr);
		TickScenes(DeltaTime, nullptr);
		TickRegard(DeltaTime);
		TickVivant(DeltaTime);
		return;
	}
	if (!bActifPrec) RegleRayonSonde(true);
	bActifPrec = true;
	// entités sondées : marcheurs (avec leur vitesse mesurée), figurants, voitures (disques le long de la caisse), le joueur
	TArray<FEntite> Ent;
	Ent.Reserve(Fixes.Num() + Groupes.Num() * 2 + Voitures.Num() * 5 + 1);
	Ent.Append(Fixes);
	for (int32 Gi = 0; Gi < Groupes.Num(); ++Gi)
	{
		FGroupe& G = Groupes[Gi];
		AActor* A0 = G.Membres.Num() ? G.Membres[0].Acteur.Get() : nullptr;
		const bool bVif = A0 && A0->IsActorTickEnabled();
		G.bTraite = !bNatif || (Image + (uint64)G.Phase) % (uint64)PasMarcheur(G.Axe) == 0;
		if (A0 && G.Chemin && (G.bTraite || G.Dir.IsZero()))
		{
			const double L = G.Chemin->GetSplineLength();
			const float S = (float)FMath::Fmod(PDist->GetPropertyValue_InContainer(A0), FMath::Max(L, 1.0));
			G.Axe = V2(G.Chemin->GetLocationAtDistanceAlongSpline(S, ESplineCoordinateSpace::World));
			G.Dir = V2(G.Chemin->GetDirectionAtDistanceAlongSpline(S, ESplineCoordinateSpace::World)).GetSafeNormal();
		}
		for (FMembre& M : G.Membres)
		{
			if (!M.Corps || !M.Acteur.IsValid() || M.Acteur->IsHidden()) continue;
			if (!bLot2)
			{
				// (avant le lot 2) position du corps lue après le Tick du Blueprint : celle de la ligne, sans l'écart
				M.Pos = V2(M.Corps->GetComponentLocation());
				M.Vit = (M.bPosConnue && Dt > 0.0) ? (M.Pos - M.PosPrec) / Dt : FVector2D::ZeroVector;
				if (M.Vit.SizeSquared() > 400.0 * 400.0) M.Vit = FVector2D::ZeroVector;      // (bouclage de la spline : saut)
				M.PosPrec = M.Pos;
				M.bPosConnue = true;
			}
			else if (!M.bPosConnue || !bVif)
			{
				M.Pos = M.PosPrec = V2(M.Corps->GetComponentLocation());
				M.Vit = FVector2D::ZeroVector;
				M.bPosConnue = true;
			}
			Ent.Add({ M.Pos, M.Vit, (float)RAYON_CORPS, Gi, 0 });
		}
	}
	for (int32 Vi = 0; Vi < Voitures.Num(); ++Vi)
	{
		FVoiture& Vo = Voitures[Vi];
		if (!Vo.Corps || !Vo.Acteur.IsValid() || Vo.Acteur->IsHidden()) continue;
		if (bNatif && Vo.bPos)
		{
			// position et vitesse de sa dernière pose (PoseVoiture) : elle n'est pas forcément conduite à chaque image
			const FVector2D Fv = V2(Vo.Corps->GetForwardVector()).GetSafeNormal();
			for (double S = -Vo.DemiLong + RAYON_VOITURE * 0.7; S <= Vo.DemiLong + Vo.Avant; S += 120.0) Ent.Add({ Vo.PosPrec + Fv * S, Vo.Vit, (float)RAYON_VOITURE, -1, 1, Vi });
			continue;
		}
		const FVector2D P = V2(Vo.Corps->GetComponentLocation());
		const FVector2D Fw = V2(Vo.Corps->GetForwardVector()).GetSafeNormal();
		const FVector2D Vv = (Vo.bPos && Dt > 0.0) ? (P - Vo.PosPrec) / Dt : FVector2D::ZeroVector;
		Vo.PosPrec = P;
		Vo.bPos = true;
		if (Vv.SizeSquared() > 3000.0 * 3000.0) continue;
		Vo.Vit = Vv;
		for (double S = -Vo.DemiLong + RAYON_VOITURE * 0.7; S <= Vo.DemiLong + Vo.Avant; S += 120.0)
		{
			Ent.Add({ P + Fw * S, Vv, (float)RAYON_VOITURE, -1, 1, Vi });
		}
	}
	// véhicules conduits (VCCourse) : comme des voitures, et les voitures de la ville s'arrêtent devant eux
	for (auto It = Externes.CreateIterator(); It; ++It)
	{
		const FExterne& X = It.Value();
		if (Maintenant - X.Quand > 0.4) { It.RemoveCurrent(); continue; }
		for (double S = -X.Demi + RAYON_VOITURE * 0.7; ; S += 120.0)
		{
			Ent.Add({ X.P + X.F * FMath::Min(S, X.Demi - RAYON_VOITURE * 0.7), X.V, (float)RAYON_VOITURE, -1, 1, -2 });
			if (S >= X.Demi - RAYON_VOITURE * 0.7) break;
		}
	}
	// (M7) métiers : ils voient les figurants et les marcheurs (pas eux-mêmes ni leurs objets) ; les marcheurs les voient, eux et leurs objets
	TickMetiers(DeltaTime, &Ent);
	if (Metiers.IsValid())
	{
		TArray<FVCMetierEntite> Me;
		Metiers->Entites(Me);
		for (const FVCMetierEntite& E : Me) Ent.Add({ E.Pos, E.Vit, E.Rayon, -1, 0 });
	}
	TickScenes(DeltaTime, &Ent);
	if (Scenes.IsValid())
	{
		TArray<FVCMetierEntite> Se;
		Scenes->Entites(Se);
		for (const FVCMetierEntite& E : Se) Ent.Add({ E.Pos, E.Vit, E.Rayon, -1, 0 });
	}
	if (APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0))
	{
		Ent.Add({ V2(Pw->GetActorLocation()), V2(Pw->GetVelocity()), (float)RAYON_JOUEUR, -1, 2 });
	}
	if (bNatif) TickOiseaux(Dt, &Ent);
	TMap<FIntPoint, TArray<int32>> Grille;
	Grille.Reserve(Ent.Num() / 2 + 16);
	for (int32 k = 0; k < Ent.Num(); ++k) Grille.FindOrAdd(Case(Ent[k].Pos)).Add(k);
	// (lot 2) voitures : piétons et le joueur sur la trajectoire (une image sur deux, en décalé)
	const bool bVP = bLot2 && CVarVoitPietons.GetValueOnGameThread() != 0;
	NbVoituresArretees = NbVoituresFreinent = 0;
	for (int32 Vi = 0; Vi < Voitures.Num(); ++Vi)
	{
		FVoiture& Vo = Voitures[Vi];
		if (!Vo.Acteur.IsValid() || !Vo.Acteur->IsActorTickEnabled()) continue;
		double DtV = Dt;
		int32 PasV = 1;
		if (bNatif)
		{
			if (!Vo.Corps || !Vo.Chemin || !PDistV) continue;
			Vo.DtAcc += Dt;
			PasV = PasVoiture(Vo.PosPrec);
			if ((Image + (uint64)Vo.Phase) % (uint64)PasV != 0) continue;
			DtV = FMath::Min(Vo.DtAcc, 0.5);
			Vo.DtAcc = 0.0;
			if (!bTrafic) AvanceVoiture(Vi, DtV);
		}
		if (bVP)
		{
			if (PasV > 1 || (Image + (uint64)Vo.Phase) % 2 == 0) SondeVoiture(Vi, Ent, Grille);
		}
		else
		{
			Vo.RetenueCible = 0.0;
			Vo.bPietons = false;
			Vo.Gap = 1e9;
		}
		if (bTrafic) AvanceTrafic(Vi, DtV);
		else AppliqueVoiture(Vo, DtV);
		// mesure, quel que soit le réglage : un marcheur ou le joueur dans l'empreinte d'une voiture qui roule (une image sur quatre)
		if (bMesures && (Image + (uint64)Vo.Phase) % 4 == 0 && Vo.Corps && Vo.Vit.SizeSquared() > 40.0 * 40.0) Heurts(Vi, Ent, Grille);
		NbVoituresFreinent += Vo.Retenue > 0.05 && Vo.bPietons;
		NbVoituresArretees += Vo.Retenue > 0.95 && Vo.bPietons;
	}
	// sondes (une image sur N par groupe, en décalé), puis lissage et écriture dans les acteurs
	const int32 N = FMath::Max(1, CVarPas.GetValueOnGameThread());
	NbEcartes = NbRetenus = NbArretes = 0;
	for (int32 Gi = 0; Gi < Groupes.Num(); ++Gi)
	{
		FGroupe& G = Groupes[Gi];
		if (!G.Membres.Num() || !G.Chemin) continue;
		AActor* A0 = G.Membres[0].Acteur.Get();
		if (!A0 || !A0->IsActorTickEnabled()) continue;         // arrêté par le dialogue, ou déchargé
		G.DtAcc += Dt;
		if (!G.bTraite) continue;
		const double DtG = bNatif ? FMath::Min(G.DtAcc, 0.5) : Dt;
		const bool bEspace = bNatif && G.DtAcc > 1.5 * Dt;
		G.DtAcc = 0.0;
		if (bNatif) AvanceGroupe(G, DtG);
		G.Garde -= DtG;
		G.Faufile = FMath::Max(0.0, G.Faufile - DtG);
		G.CoteGarde = FMath::Max(0.0, G.CoteGarde - DtG);
		G.PrioVoitureT -= DtG;
		G.bPrioVoiture = G.PrioVoitureT > 0.0;
		if (bEspace || (int64)((Image + (uint64)G.Phase) % (uint64)N) == 0) Sonde(Gi, Ent, Grille);
		G.Bloque = (G.bBloqueParGens && G.Retenue > 0.9) ? G.Bloque + DtG : 0.0;
		const double BloqueJoueurPrec = G.BloqueJoueur;
		G.BloqueJoueur = (G.Cause == 2 && G.Retenue > 0.5) ? G.BloqueJoueur + DtG : FMath::Max(0.0, G.BloqueJoueur - 2.0 * DtG);
		if (BloqueJoueurPrec <= 1.0 && G.BloqueJoueur > 1.0) ++NbFaufileJoueur;
		if (G.bEcarteJoueur || G.Cause == 2)
		{
			const FString Cle = A0->GetName();
			(G.bEcarteJoueur ? EcartesJoueur : ArretesJoueur).Add(Cle);
		}
		const double L = G.Chemin->GetSplineLength();
		const double Dg = PDist->GetPropertyValue_InContainer(A0);
		if (!bLot2)
		{
			if (G.Bloque > 2.5)
			{
				G.Faufile = 3.0;
				G.Bloque = 0.0;
				G.RetenueCible = 0.0;
				G.bBloqueParGens = false;
				++NbFaufiles;
			}
		}
		else
		{
			// (lot 2) croisement sans place : celui qui a la plus petite empreinte (ou qui attend depuis plus de 2 s un marcheur qui ne cède pas)
			// s'efface sur son côté et recule tant que l'autre reste bloqué par lui ; l'autre passe ; jamais l'un au travers de l'autre
			FGroupe* B = G.CauseQui.IsValid() ? GroupeDe(G.CauseQui.Get()) : nullptr;
			if (!G.bCede && G.Bloque > 0.6 && B && B != &G && B->Membres.Num())
			{
				const bool bFace = FVector2D::DotProduct(G.Dir, B->Dir) < -0.5;
				const bool bMutuel = B->CauseQui.Get() == A0 && B->Retenue > 0.5;
				if ((bFace || bMutuel) && !B->bCede && ((bMutuel && G.Prio < B->Prio) || (!bMutuel && G.Bloque > 2.0)))
				{
					G.bCede = true;
					G.CedeQui = B->Membres[0].Acteur;
					G.CedeT = 0.0;
					G.Recul = 0.0;
					if (bFace) G.CoteGarde = 4.0;
					++NbCedes;
				}
			}
			G.bRecule = false;
			if (G.bCede)
			{
				G.CedeT += DtG;
				FGroupe* C = GroupeDe(G.CedeQui.Get());
				bool bFini = !C || G.CedeT > 15.0;
				if (C)
				{
					bool bDevant = false;
					for (const FMembre& M : C->Membres)
					{
						const FVector2D Rel = M.Pos - G.Axe;
						if (FVector2D::DotProduct(Rel, G.Dir) > -40.0 && Rel.SizeSquared() < 600.0 * 600.0) bDevant = true;
					}
					if (!bDevant) bFini = true;
				}
				if (bFini)
				{
					if (G.Recul > 1.0) ++NbReculs;
					G.bCede = false;
					G.CedeQui = nullptr;
					G.Bloque = 0.0;
					G.Garde = GARDE;
				}
				else
				{
					// sur le côté, dans la place libre d'ici (le Tick la borne de toute façon)
					const FVector Sc = G.Chemin->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(Dg, FMath::Max(L, 1.0)));
					// du côté où il y a le plus de place (le côté du croisement s'il y en a autant)
					const double Pg = FMath::Max(0.0, Sc.Y * 100.0), Pd = FMath::Max(0.0, Sc.Z * 100.0);
					const bool bDroite = (G.Cote > 0) ? Pd + 15.0 >= Pg : Pd > Pg + 15.0;
					G.EcartCible = bDroite ? Pd : -Pg;
					G.RetenueCible = 1.0;
					const bool bCBloque = C->CauseQui.Get() == A0 && C->Retenue > 0.5;
					const bool bACote = FMath::Abs(G.Ecart - G.EcartCible) < 4.0;
					if (bCBloque && bACote && G.CedeT > 0.8 && G.Recul < RECUL_MAX)
					{
						// personne derrière nous (sinon on reste où on est)
						bool bLibre = true;
						const FVector2D Arr = G.Axe - G.Dir * 90.0;
						const FIntPoint Ca = Case(Arr);
						for (int32 dx = -1; dx <= 1 && bLibre; ++dx)
						{
							for (int32 dy = -1; dy <= 1 && bLibre; ++dy)
							{
								if (const TArray<int32>* Liste = Grille.Find(FIntPoint(Ca.X + dx, Ca.Y + dy)))
								{
									for (int32 k : *Liste)
									{
										const FEntite& E = Ent[k];
										if (E.Groupe == Gi) continue;
										const FVector2D Rel = E.Pos - G.Axe;
										const double Le = FVector2D::DotProduct(Rel, G.Dir);
										const double La = FVector2D::DotProduct(Rel, FVector2D(-G.Dir.Y, G.Dir.X)) - G.Ecart;
										if (Le < 0.0 && Le > -150.0 - E.Rayon && FMath::Abs(La) < RAYON_CORPS + E.Rayon + 15.0) { bLibre = false; break; }
									}
								}
							}
						}
						G.bRecule = bLibre;
					}
				}
			}
			const double ImpPrec = G.Impasse;
			G.Impasse = (G.Bloque > 0.0 && G.Retenue > 0.9) ? G.Impasse + DtG : 0.0;
			if (ImpPrec <= 10.0 && G.Impasse > 10.0) ++NbImpasses;
		}
		// place libre ici (la sonde a pris le minimum jusqu'au bout de sa portée) : on n'en sort jamais, même entre deux sondes ; lot 2 : la
		// borne dure est la place d'ici et du mètre qui vient (l'écart visé, lui, reste dans le minimum de la sonde : il y va en douceur)
		double Mini = -G.PlaceG, Maxi = G.PlaceD;
		if (G.bM4)
		{
			const double Lm = FMath::Max(L, 1.0);
			const FVector Sc = G.Chemin->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(Dg, Lm));
			if (bLot2)
			{
				const FVector Sc2 = G.Chemin->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(Dg + G.AvanceMax + 100.0, Lm));
				Mini = -FMath::Max(0.0, FMath::Min(Sc.Y, Sc2.Y) * 100.0);
				Maxi = FMath::Max(0.0, FMath::Min(Sc.Z, Sc2.Z) * 100.0);
				if (!G.bCede) G.EcartCible = FMath::Clamp(G.EcartCible, -G.PlaceG, G.PlaceD);
			}
			else
			{
				Mini = FMath::Max(Mini, -FMath::Max(0.0, Sc.Y * 100.0));
				Maxi = FMath::Min(Maxi, FMath::Max(0.0, Sc.Z * 100.0));
			}
		}
		else
		{
			Mini = Maxi = 0.0;
		}
		G.EcartPrec = G.Ecart;
		G.bEcartPrec = true;
		if (!bLot2)
		{
			const double Pas = VLAT * DtG;
			G.Ecart += FMath::Clamp(G.EcartCible - G.Ecart, -Pas, Pas);
		}
		else
		{
			// vitesse latérale bornée (G.VLat) et accélération bornée : l'écart part et s'arrête en douceur, sans dépasser sa cible
			const double Diff = G.EcartCible - G.Ecart;
			const double Vmax = G.bCede ? VLAT : G.VLat;
			const double Vdes = FMath::Sign(Diff) * FMath::Min(Vmax, FMath::Sqrt(2.0 * ACC_LAT * FMath::Abs(Diff)));
			G.EcartV += FMath::Clamp(Vdes - G.EcartV, -ACC_LAT * DtG, ACC_LAT * DtG);
			double Pas = G.EcartV * DtG;
			if (Diff * Pas > 0.0 && FMath::Abs(Pas) > FMath::Abs(Diff)) { Pas = Diff; G.EcartV = 0.0; }
			G.Ecart += Pas;
		}
		const double EcBorne = FMath::Clamp(G.Ecart, FMath::Min(Mini, 0.0), FMath::Max(Maxi, 0.0));
		if (EcBorne != G.Ecart) { G.Ecart = EcBorne; G.EcartV = 0.0; }
		const double Vr = G.RetenueCible > G.Retenue ? 3.0 : 1.2;    // on freine vite, on repart doucement
		G.Retenue += FMath::Clamp(G.RetenueCible - G.Retenue, -Vr * DtG, Vr * DtG);
		NbEcartes += FMath::Abs(G.Ecart) > 5.0;
		NbRetenus += G.Retenue > 0.05;
		NbArretes += G.Retenue > 0.9;
		Applique(G, Gi, DtG, Ent, Grille);
	}
	if (bMesures) Mesure(Ent, Grille);
	const double Duree = FPlatformTime::Seconds() - T0;
	TempsTotal += Duree;
	TempsMax = FMath::Max(TempsMax, Duree);
	++NbTicks;
	TickRegard(DeltaTime);                          // (mesuré à part : EtatRegard)
	TickVivant(DeltaTime);                          // (mesuré à part : EtatVivant)
	if (CVarJournal.GetValueOnGameThread() && Maintenant >= ProchainJournal)
	{
		ProchainJournal = Maintenant + 5.0;
		UE_LOG(LogVCFoule, Log, TEXT("%s"), *Bilan(this));
	}
}

void UVCFouleSousSysteme::TickRegard(float Dt)
{
	const double T0 = FPlatformTime::Seconds();
	UWorld* W = GetWorld();
	if (!Regard.IsValid()) Regard = MakeShared<FVCRegard>();
	if (!Regard->AFaire()) return;                                     // vc.regard 0 et tout est revenu au repos : rien
	TArray<FVCRegardPersonne> Ma;
	TArray<FVCRegardObjet> Mu, Ca;
	if (APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0))
	{
		const FVector P = Pw->GetActorLocation();
		for (FGroupe& G : Groupes)
		{
			if (!G.Membres.Num()) continue;
			const AActor* A0 = G.Membres[0].Acteur.Get();
			if (!A0 || !A0->IsActorTickEnabled()) continue;          // arrêté par le dialogue, ou déchargé
			for (FMembre& M : G.Membres)
			{
				if (!M.Corps || !M.Acteur.IsValid() || FVector::DistSquared2D(M.Corps->GetComponentLocation(), P) > 1000.0 * 1000.0) continue;
				Ma.Add({ M.Acteur.Get(), M.Corps, M.Mesh, M.Vit });
			}
		}
		for (const TWeakObjectPtr<AActor>& A : Musiciens)
		{
			if (A.IsValid() && FVector::DistSquared2D(A->GetActorLocation(), P) < 1600.0 * 1600.0) Mu.Add({ A.Get(), nullptr, FVector2D::ZeroVector });
		}
		for (const FVoiture& V : Voitures)
		{
			if (V.Avant > 0.f && V.Corps && V.Acteur.IsValid() && FVector::DistSquared2D(V.Corps->GetComponentLocation(), P) < 2000.0 * 2000.0)
			{
				Ca.Add({ V.Acteur.Get(), V.Corps, FVector2D::ZeroVector });
			}
		}
	}
	Regard->Tick(W, Dt, Ma, Mu, Ca, T0);
}

void UVCFouleSousSysteme::TickMetiers(float Dt, const TArray<FEntite>* Ent)
{
	if (!Metiers.IsValid()) return;
	TArray<FVCMetierEntite> Gens;
	if (Ent)
	{
		Gens.Reserve(Ent->Num());
		for (const FEntite& E : *Ent) if (E.Genre == 0) Gens.Add({ E.Pos, E.Vit, E.Rayon });
	}
	Metiers->Tick(GetWorld(), FMath::Clamp(Dt, 0.f, 0.1f), Gens);
}

void UVCFouleSousSysteme::TickScenes(float Dt, const TArray<FEntite>* Ent)
{
	if (!Scenes.IsValid()) return;
	TickHeures();
	FVCScenesVue Vue;
	Vue.Oeil = Oeil;
	Vue.Pion = Pion;
	Vue.bPion = bPion;
	Vue.bNuit = bNuit;
	if (UGameInstance* GI = GetWorld()->GetGameInstance())
	{
		// (VCDialogue par réflexion, comme VCMetiers)
		static UClass* CDial = FindFirstObject<UClass>(TEXT("VCDialogueSousSysteme"), EFindFirstObjectOptions::NativeFirst);
		UGameInstanceSubsystem* D = CDial && CDial->IsChildOf(UGameInstanceSubsystem::StaticClass()) ? GI->GetSubsystemBase(CDial) : nullptr;
		if (UFunction* F = D ? D->FindFunction(TEXT("GetInterlocuteur")) : nullptr)
		{
			struct { AActor* R = nullptr; } Par;
			D->ProcessEvent(F, &Par);
			Vue.Parle = Par.R;
		}
	}
	Vue.DansLeChamp = [this](const FVector2D& P, double& D) { return DansLeChamp(P, D); };
	Vue.Fondu = [this](USkeletalMeshComponent* M, float D) { DemarreFondu(M, D); };
	Vue.Garde = [this](USkeletalMeshComponent* M) { if (FTete* T = TeteDe(M)) T->bGarde = true; };
	Vue.Tete = [this](USkeletalMeshComponent* M, const FVector& V, float L) { VeutTete(M, V, L); };
	TArray<FVCMetierEntite> Gens;
	if (Ent)
	{
		// (rien que les gens proches : au-delà, les scènes mobiles ne regardent pas devant elles)
		const FVector2D O2 = V2(Oeil);
		for (const FEntite& E : *Ent) if (E.Genre != 2 && FVector2D::DistSquared(E.Pos, O2) < 7000.0 * 7000.0) Gens.Add({ E.Pos, E.Vit, E.Rayon });
	}
	Scenes->Tick(GetWorld(), FMath::Clamp(Dt, 0.f, 0.1f), Vue, Gens);
}

void UVCFouleSousSysteme::TickHeures()
{
	// présent si profil(heure) > seuil ; on n'entre et ne sort que hors de l'image ou à plus de 90 m ; un groupe d'un coup. Un quarantième des gens à chaque image.
	const bool bOn = FVCScenes::Actif();
	const bool bTot = GetWorld()->GetTimeSeconds() < 6.0;
	auto Cache = [&](const FVector2D& P) { double D; return bTot || !DansLeChamp(P, D) || D > 9000.0; };
	for (int32 i = (int32)(Image % 40); i < Groupes.Num(); i += 40)
	{
		FGroupe& G = Groupes[i];
		AActor* A0 = G.Membres.Num() ? G.Membres[0].Acteur.Get() : nullptr;
		if (!A0 || G.Seuil < 0.f) continue;
		const bool bVoulu = !bOn || Scenes->Present(G.Seuil, G.Profil, bNuit);
		if (A0->IsHidden() == !bVoulu || !Cache(G.Membres[0].Corps ? V2(G.Membres[0].Corps->GetComponentLocation()) : G.Axe)) continue;
		for (FMembre& M : G.Membres) FVCScenes::Montre(M.Acteur.Get(), bVoulu);
		G.bDPrec = false;
		++Scenes->NbBascules;
	}
	for (int32 i = (int32)(Image % 40); i < Heures.Num(); i += 40)
	{
		AActor* A = Heures[i].Acteur.Get();
		if (!A) continue;
		const bool bVoulu = !bOn || Scenes->Present(Heures[i].Seuil, Heures[i].Profil, bNuit);
		if (A->IsHidden() == !bVoulu || !Cache(Heures[i].Pos)) continue;
		FVCScenes::Montre(A, bVoulu);
		bCasesChangees = true;                             // (les corps immobiles sondés sont relevés au recensement)
		++Scenes->NbBascules;
	}
}

double UVCFouleSousSysteme::Allure(FGroupe& G)
{
	// chacun a son rythme : l'allure varie lentement de 7 %, et de temps en temps (40 à 110 s) il ralentit une seconde ou deux en regardant à côté. La cadence du pas suit
	// (même facteur) : pas de pied qui glisse.
	if (!FVCScenes::Actif()) return 1.0;
	const double T = GetWorld()->GetTimeSeconds();
	const double A = double(G.Prio % 1009u) / 1009.0, B = double((G.Prio / 1009u) % 997u) / 997.0;
	double K = 1.0 + 0.045 * FMath::Sin(2.0 * PI * (T / (9.0 + 8.0 * A) + B)) + 0.025 * FMath::Sin(2.0 * PI * (T / (3.7 + 2.0 * B) + A));
	const double Per = 40.0 + 70.0 * B, Ph = FMath::Fmod(T + A * Per, Per), Du = 1.6 + 1.4 * A;
	if (Ph < Du)
	{
		K *= 1.0 - 0.42 * FMath::Sin(PI * Ph / Du);
		if (FVector2D::DistSquared(G.Axe, V2(Oeil)) < 2500.0 * 2500.0 && G.Membres.Num() && G.Membres[0].Corps && G.Retenue < 0.3)
		{
			const FVector P = G.Membres[0].Corps->GetComponentLocation(), F = G.Membres[0].Corps->GetForwardVector(), R(-F.Y, F.X, 0.0);
			const double Tour = FMath::FloorToDouble((T + A * Per) / Per);
			VeutTete(G.Membres[0].Mesh, P + F * 350.0 + R * (((int64)Tour + (int64)G.Prio) % 2 ? 420.0 : -420.0) + FVector(0, 0, 165), 52.f);
		}
	}
	return K;
}

FString UVCFouleSousSysteme::EtatScenes(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return (S && S->Scenes.IsValid()) ? S->Scenes->Etat(S->bNuit) : TEXT("{}");
}

void UVCFouleSousSysteme::RemiseAZeroScenes(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr) { if (S->Scenes.IsValid()) S->Scenes->RemiseAZero(); }
}

void UVCFouleSousSysteme::ReglerHeureFoule(float Heure) { FVCScenes::HeureVoulue = Heure; }

float UVCFouleSousSysteme::Applaudissements(const UObject* Contexte, FVector Lieu)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return (S && S->Scenes.IsValid()) ? S->Scenes->Applaudissements(Lieu) : -1.f;
}

FString UVCFouleSousSysteme::EtatMetiers(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return (S && S->Metiers.IsValid()) ? S->Metiers->Etat() : TEXT("{}");
}

void UVCFouleSousSysteme::RemiseAZeroMetiers(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr) { if (S->Metiers.IsValid()) S->Metiers->RemiseAZero(); }
}

bool UVCFouleSousSysteme::CommandeMetier(const UObject* Contexte, int32 Id, const FString& Commande)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return S && S->Metiers.IsValid() && S->Metiers->Commande(Id, Commande);
}

FString UVCFouleSousSysteme::EtatRegard(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	return (S && S->Regard.IsValid()) ? S->Regard->Etat() : TEXT("{}");
}

bool UVCFouleSousSysteme::EstRegardeur(const AActor* Acteur)
{
	return FVCRegard::EstRegardeur(Acteur);
}

FString UVCFouleSousSysteme::Bilan(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S) return TEXT("{}");
	S->bMesures = true;
	int32 Membres = 0, M4 = 0, Cedent = 0, Reculent = 0, Profil = 0;
	int32 Causes[4] = { 0, 0, 0, 0 };
	FString Ex;
	int32 NEx = 0;
	for (const FGroupe& G : S->Groupes)
	{
		Membres += G.Membres.Num();
		M4 += G.bM4;
		Cedent += G.bCede;
		Reculent += G.bRecule;
		Profil += G.bProfil;
		if (G.Retenue > 0.9 && G.Membres.Num() && G.Membres[0].Acteur.IsValid() && G.Membres[0].Acteur->IsActorTickEnabled())
		{
			++Causes[G.Cause & 3];
			if (NEx < 8)
			{
#if WITH_EDITOR
				const FString Nom = G.Membres[0].Acteur->GetActorLabel();
#else
				const FString Nom = G.Membres[0].Acteur->GetName();
#endif
				Ex += FString::Printf(TEXT("%s[\"%s\", %d, %.0f, %.0f, %.0f, %.0f, %.0f]"), NEx ? TEXT(", ") : TEXT(""), *Nom,
					(int32)G.Cause, G.CauseDist, G.Membres[0].Pos.X, G.Membres[0].Pos.Y, G.PlaceG, G.PlaceD);
				++NEx;
			}
		}
	}
	// distance de début d'écart pour un marcheur qui vient en face (cm devant)
	TArray<double> Db = S->DebutsEcartFace;
	Db.Sort();
	const double Med = Db.Num() ? Db[Db.Num() / 2] : -1.0;
	double Moy = 0.0;
	for (double d : Db) Moy += d;
	Moy = Db.Num() ? Moy / Db.Num() : -1.0;
	const double Q1 = Db.Num() ? Db[Db.Num() / 4] : -1.0, Q3 = Db.Num() ? Db[(3 * Db.Num()) / 4] : -1.0;
	FString Imp;
	int32 NImp = 0;
	for (const FGroupe& G : S->Groupes)
	{
		if (NImp >= 10 || G.Impasse < 5.0 || !G.Membres.Num() || !G.Membres[0].Acteur.IsValid()) continue;
		const FGroupe* B = G.CauseQui.IsValid() ? S->GroupeDe(G.CauseQui.Get()) : nullptr;
		Imp += FString::Printf(TEXT("%s[\"%s\", \"%s\", %.0f, %d, %d, %.2f, %.0f, %.0f, %d, %.0f, %.0f]"), NImp ? TEXT(", ") : TEXT(""), *G.Membres[0].Acteur->GetName(),
			G.CauseQui.IsValid() ? *G.CauseQui->GetName() : TEXT(""), G.Impasse, (int32)G.Cause, B ? (int32)(FVector2D::DotProduct(G.Dir, B->Dir) < -0.5) : -1,
			B ? B->Retenue : -1.0, G.PlaceG, G.PlaceD, (int32)G.bCede, G.Axe.X, G.Axe.Y);
		++NImp;
	}
	int32 VoitPietons = 0;
	for (const FVoiture& V : S->Voitures) VoitPietons += V.bPietons;
	return FString::Printf(TEXT("{\"actif\": %d, \"lot2\": %d, \"voitures_pietons\": %d, \"groupes\": %d, \"marcheurs\": %d, \"groupes_m4\": %d, \"figurants\": %d, \"voitures\": %d, \"ticks\": %lld, \"sondes\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"ecartes\": %d, \"retenus\": %d, \"arretes\": %d, \"sorties_de_blocage\": %lld, \"arretes_par\": {\"aucune\": %d, \"gens\": %d, \"joueur\": %d, \"voiture\": %d}, \"exemples_arretes\": [%s], "
		"\"traversees\": %lld, \"frolements\": %lld, \"dist_min_paire\": %.1f, \"gardes\": %lld, \"cedes\": %lld, \"reculs\": %lld, \"profils\": %lld, \"impasses\": %lld, \"cedent\": %d, \"reculent\": %d, \"de_profil\": %d, "
		"\"debut_ecart_face\": {\"n\": %d, \"mediane\": %.0f, \"moyenne\": %.0f, \"q1\": %.0f, \"q3\": %.0f}, \"voitures_freinent\": %lld, \"voitures_arretees_pietons\": %lld, \"voitures_suivent_pietons\": %d, \"gap_min_voiture\": %.0f, \"heurts\": %lld, \"heurts_joueur\": %lld, \"exemples_impasses\": [%s]}"),
		CVarEvitement.GetValueOnGameThread(), CVarLot2.GetValueOnGameThread(), CVarVoitPietons.GetValueOnGameThread(), S->Groupes.Num(), Membres, M4, S->Fixes.Num(), S->Voitures.Num(), S->NbTicks, S->NbSondes,
		S->NbTicks ? 1000.0 * S->TempsTotal / S->NbTicks : 0.0, 1000.0 * S->TempsMax, S->NbEcartes, S->NbRetenus, S->NbArretes, S->NbFaufiles, Causes[0], Causes[1], Causes[2], Causes[3], *Ex,
		S->NbTraversees, S->NbFrolements, S->DistMinPaire < 1e8 ? S->DistMinPaire : -1.0, S->NbGardes, S->NbCedes, S->NbReculs, S->NbProfils, S->NbImpasses, Cedent, Reculent, Profil,
		Db.Num(), Med, Moy, Q1, Q3, S->NbVoituresFreinent, S->NbVoituresArretees, VoitPietons, S->GapMinVoiture < 1e8 ? S->GapMinVoiture : -1.0, S->NbHeurts, S->NbHeurtsJoueur, *Imp);
}

FString UVCFouleSousSysteme::EtatGroupe(const UObject* Contexte, const AActor* Acteur)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S || !Acteur) return TEXT("{}");
	for (const FGroupe& G : S->Groupes)
	{
		for (const FMembre& M : G.Membres)
		{
			if (M.Acteur.Get() != Acteur) continue;
			return FString::Printf(TEXT("{\"m4\": %d, \"membres\": %d, \"ecart\": %.1f, \"ecart_cible\": %.1f, \"retenue\": %.2f, \"retenue_cible\": %.2f, \"place_g\": %.0f, \"place_d\": %.0f, \"menace\": %d, \"cause\": %d, \"cause_dist\": %.0f, \"faufile\": %.1f, \"ecarte_joueur\": %d, \"bloque_joueur\": %.2f, \"arret_m7\": %d, \"mode_arret\": %d, \"t_arret\": %.1f, \"orateur\": %d, "
				"\"cote\": %d, \"vlat\": %.0f, \"cede\": %d, \"recule\": %d, \"recul\": %.0f, \"profil\": %d, \"prio_voiture\": %d, \"bloque\": %.1f, \"face_dist\": %.0f, \"face_qui\": \"%s\", \"cause_qui\": \"%s\"}"),
				(int32)G.bM4, G.Membres.Num(), G.Ecart, G.EcartCible, G.Retenue, G.RetenueCible, G.PlaceG, G.PlaceD, (int32)G.bMenace, (int32)G.Cause, G.CauseDist, G.Faufile,
				(int32)G.bEcarteJoueur, G.BloqueJoueur, (int32)G.bArretM7, (int32)G.ModeArret, G.TArret, G.Orateur,
				G.Cote, G.VLat, (int32)G.bCede, (int32)G.bRecule, G.Recul, (int32)G.bProfil, (int32)G.bPrioVoiture, G.Bloque, G.FaceDist < 1e8 ? G.FaceDist : -1.0,
				G.FaceQui.IsValid() ? *G.FaceQui->GetName() : TEXT(""), G.CauseQui.IsValid() ? *G.CauseQui->GetName() : TEXT(""));
		}
	}
	return TEXT("{}");
}

FString UVCFouleSousSysteme::EtatVoiture(const UObject* Contexte, const AActor* Acteur)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S || !Acteur) return TEXT("{}");
	for (const FVoiture& V : S->Voitures)
	{
		if (V.Acteur.Get() != Acteur) continue;
		FString Qui = V.Qui == -2 ? TEXT("joueur") : TEXT("");
		if (S->Groupes.IsValidIndex(V.Qui) && S->Groupes[V.Qui].Membres.Num() && S->Groupes[V.Qui].Membres[0].Acteur.IsValid()) Qui = S->Groupes[V.Qui].Membres[0].Acteur->GetName();
		return FString::Printf(TEXT("{\"retenue\": %.2f, \"retenue_cible\": %.2f, \"pietons\": %d, \"gap\": %.0f, \"qui\": \"%s\", \"vitesse\": %.0f, \"demi_long\": %.0f, \"avant\": %.0f, \"reprend\": %d}"),
			V.Retenue, V.RetenueCible, (int32)V.bPietons, V.Gap < 1e8 ? V.Gap : -1.0, *Qui, V.Vit.Size(), V.DemiLong, V.Avant, (int32)V.bReprend);
	}
	return TEXT("{}");
}

FString UVCFouleSousSysteme::Croisements(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S) return TEXT("{}");
	FString Cr;
	int32 n = 0;
	for (const FGroupe& G : S->Groupes)
	{
		if (n >= 200 || !G.Membres.Num() || !G.Membres[0].Acteur.IsValid() || !G.FaceQui.IsValid() || G.FaceDist > 1e8) continue;
		Cr += FString::Printf(TEXT("%s[\"%s\", \"%s\", %.0f, %.0f, %.0f, %d, %d, %d, %.0f, %.0f, %.0f]"), n ? TEXT(", ") : TEXT(""), *G.Membres[0].Acteur->GetName(), *G.FaceQui->GetName(),
			G.FaceDist, G.PlaceG, G.PlaceD, (int32)G.bCede, (int32)G.bRecule, (int32)G.bProfil, G.Ecart, G.Retenue, G.FaceLa);
		++n;
	}
	FString Vo;
	int32 m = 0;
	for (const FVoiture& V : S->Voitures)
	{
		if (m >= 20 || !V.bPietons || !V.Acteur.IsValid()) continue;
		Vo += FString::Printf(TEXT("%s[\"%s\", %.0f, %.2f, %d]"), m ? TEXT(", ") : TEXT(""), *V.Acteur->GetName(), V.Gap, V.Retenue, V.Qui);
		++m;
	}
	return FString::Printf(TEXT("{\"croisements\": [%s], \"voitures\": [%s]}"), *Cr, *Vo);
}

void UVCFouleSousSysteme::RemiseAZero(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr)
	{
		S->bMesures = true;
		S->TempsTotal = S->TempsMax = 0.0;
		S->NbTicks = S->NbSondes = 0;
		S->NbFaufiles = 0;
		S->NbTraversees = S->NbFrolements = S->NbGardes = S->NbCedes = S->NbReculs = S->NbProfils = S->NbImpasses = 0;
		S->PairesProches.Reset();
		S->PairesFrolees.Reset();
		S->DistMinPaire = 1e9;
		S->DebutsEcartFace.Reset();
		S->GapMinVoiture = 1e9;
		S->NbHeurts = S->NbHeurtsJoueur = 0;
		S->PairesHeurts.Reset();
		if (S->Regard.IsValid()) S->Regard->RemiseAZero();
	}
}
