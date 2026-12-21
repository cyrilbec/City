// Évitement local des passants : voir VCFouleSousSysteme.h et docs/UNREAL.md, « Évitement des passants ».
#include "VCFouleSousSysteme.h"
#include "VCRegard.h"
#include "VCMetiers.h"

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

static TAutoConsoleVariable<int32> CVarEvitement(TEXT("vc.foule.evitement"), 1, TEXT("Évitement local des passants (VCFoule) : 1 actif, 0 coupé (écarts et retenues remis à zéro)."));
static TAutoConsoleVariable<int32> CVarPas(TEXT("vc.foule.pas"), 4, TEXT("VCFoule : chaque groupe de marcheurs sonde devant lui une image sur N (en décalé)."));
static TAutoConsoleVariable<int32> CVarJournal(TEXT("vc.foule.journal"), 0, TEXT("VCFoule : 1 = bilan dans le journal toutes les 5 s."));
TAutoConsoleVariable<int32> CVarVivant(TEXT("vc.vivant"), 1, TEXT("Quartier vivant (M7) : distance personnelle devant Camille, arrêts tournés vers les vitrines, conversations ; 0 coupé (comportement de M4)."));
static TAutoConsoleVariable<float> CVarCamilleRayon(TEXT("vc.vivant.camille.rayon"), 60.f, TEXT("M7 : distance personnelle gardée par les marcheurs autour de Camille (cm, rayon ajouté au corps ; M4 : 35)."));
static TAutoConsoleVariable<float> CVarCamillePortee(TEXT("vc.vivant.camille.portee"), 600.f, TEXT("M7 : portée de la sonde des marcheurs pour Camille (cm devant eux, au moins la portée ordinaire)."));

namespace
{
	// cm, cm/s
	constexpr double RAYON_CORPS = 30.0;      // demi-largeur d'un passant
	constexpr double JEU = 12.0;              // marge entre deux corps
	constexpr double VLAT = 70.0;             // vitesse latérale d'écart
	constexpr double PORTEE_MIN = 150.0;      // portée de la sonde : PORTEE_MIN + vitesse x HORIZON (+ longueur du groupe)
	constexpr double HORIZON = 1.8;
	constexpr double RAYON_CAMILLE = 35.0;
	constexpr double RAYON_VOITURE = 115.0;
	constexpr double GARDE = 0.8;             // s : on reste écarté ce temps après la dernière menace

	FVector2D V2(const FVector& V) { return FVector2D(V.X, V.Y); }
}

bool UVCFouleSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer);
}

bool UVCFouleSousSysteme::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

TStatId UVCFouleSousSysteme::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UVCFouleSousSysteme, STATGROUP_Tickables);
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
			PEnMarche = FindFProperty<FBoolProperty>(ClassePassant, TEXT("EnMarche"));
			PAnim = FindFProperty<FObjectProperty>(ClassePassant, TEXT("Anim"));
			PAnimArret = FindFProperty<FObjectProperty>(ClassePassant, TEXT("AnimArret"));
		}
		UE_LOG(LogVCFoule, Log, TEXT("classes : passant %s, figurant %s, voiture %s ; variables Dist %s, Cote %s, EnMarche %s, AnimArret %s"),
			ClassePassant ? TEXT("oui") : TEXT("non"), ClasseFigurant ? TEXT("oui") : TEXT("non"), ClasseVoiture ? TEXT("oui") : TEXT("non"),
			PDist ? TEXT("oui") : TEXT("non"), PCote ? TEXT("oui") : TEXT("non"), PEnMarche ? TEXT("oui") : TEXT("non"), PAnimArret ? TEXT("oui") : TEXT("non"));
	}
	if (!ClassePassant || !PDist || !PCote || !PAvance)
	{
		return;
	}
	// états gardés d'un recensement à l'autre (les acteurs restent, d'autres arrivent ou partent avec les cases du monde partitionné)
	TMap<FString, FGroupe> Anciens;
	for (FGroupe& G : Groupes)
	{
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
		M.Acteur = A;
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
				NG.Ecart = Ancien->Ecart; NG.EcartCible = Ancien->EcartCible; NG.Retenue = Ancien->Retenue; NG.RetenueCible = Ancien->RetenueCible;
				NG.Garde = Ancien->Garde; NG.DPrec = Ancien->DPrec; NG.bDPrec = Ancien->bDPrec; NG.bArretM4 = Ancien->bArretM4;
				NG.Bloque = Ancien->Bloque; NG.Faufile = Ancien->Faufile; NG.bBloqueParGens = Ancien->bBloqueParGens; NG.Cause = Ancien->Cause; NG.CauseDist = Ancien->CauseDist;
				NG.PlaceG = Ancien->PlaceG; NG.PlaceD = Ancien->PlaceD; NG.bMenace = Ancien->bMenace;
			}
			NG.Chemin = A->FindComponentByClass<USplineComponent>();
			NG.bM4 = bM4;
			NG.Phase = Groupes.Num();
			Gi = &ParCle.Add(Cle, Groupes.Add(MoveTemp(NG)));
		}
		Groupes[*Gi].Membres.Add(M);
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
	Fixes.Reset();
	Musiciens.Reset();
	Discutants.Reset();
	TArray<AActor*> DeMetier;
	if (!Metiers.IsValid()) Metiers = MakeShared<FVCMetiers>();
	if (ClasseFigurant)
	{
		for (TActorIterator<AActor> It(W, ClasseFigurant); It; ++It)
		{
			if (!IsValid(*It)) continue;
			if (Metiers->EstMetier(*It)) { DeMetier.Add(*It); continue; }      // (M7) ils bougent : VCMetiers les ajoute aux entités sondées
			if ((*It)->Tags.Contains(FName(TEXT("vc_activite=musicien"))) || (*It)->Tags.Contains(FName(TEXT("vc_profil=musicien")))) Musiciens.Add(*It);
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
			for (UActorComponent* C : A->GetComponents())
			{
				if (!C) continue;
				if (C->GetFName() == TEXT("Corps")) V.Corps = Cast<USceneComponent>(C);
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
					if (UInstancedStaticMeshComponent* I = Cast<UInstancedStaticMeshComponent>(C); I && I->GetInstanceCount() > 0) V.Avant = 450.f;
				}
			}
			Voitures.Add(V);
		}
	}
}

void UVCFouleSousSysteme::Sonde(int32 Gi, const TArray<FEntite>& Ent, const TMap<FIntPoint, TArray<int32>>& Grille)
{
	FGroupe& G = Groupes[Gi];
	AActor* A0 = G.Membres[0].Acteur.Get();
	USplineComponent* Ch = G.Chemin;
	const double L = Ch->GetSplineLength();
	if (L <= 1.0) return;
	const double D = PDist->GetPropertyValue_InContainer(A0);
	const double V = PVitesse ? PVitesse->GetPropertyValue_InContainer(A0) : 120.0;
	const FVector2D P0 = V2(Ch->GetLocationAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World));
	FVector2D F = V2(Ch->GetDirectionAtDistanceAlongSpline((float)D, ESplineCoordinateSpace::World)).GetSafeNormal();
	if (F.IsNearlyZero()) return;
	const FVector2D R(-F.Y, F.X);                  // droite (repère d'Unreal), comme GetRightVector du Blueprint
	const double Portee = PORTEE_MIN + V * HORIZON + G.AvanceMax;
	// place libre (cm) : la plus petite entre ici et le bout de la sonde
	double PlG = 0.0, PlD = 0.0;
	if (G.bM4)
	{
		PlG = PlD = 1e9;
		for (double S : { 0.0, G.AvanceMax, Portee * 0.5, Portee })
		{
			const FVector Sc = Ch->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(D + S, L));
			PlG = FMath::Min(PlG, Sc.Y * 100.0);
			PlD = FMath::Min(PlD, Sc.Z * 100.0);
		}
		PlG = FMath::Max(0.0, PlG);
		PlD = FMath::Max(0.0, PlD);
	}
	G.PlaceG = PlG;
	G.PlaceD = PlD;
	// intervalles d'écart interdits par les personnes à venir ; freinage devant les voitures
	TArray<FVector2D, TInlineAllocator<16>> Interdits;
	double ProcheBloque = 1e9;                     // distance devant (cm) de la plus proche personne qui barre l'écart actuel
	bool bCamille = false;                         // c'est Camille qui barre
	double Voiture = 1e9;
	const double Avance = V * (1.0 - G.Retenue);
	const FVector2D Centre = P0 + F * (Portee * 0.5);
	const bool bM7 = CVarVivant.GetValueOnGameThread() != 0;
	G.bEcarteCamille = false;
	const FIntPoint C0 = Case(Centre - FVector2D(Portee * 0.5 + 200.0, Portee * 0.5 + 200.0));
	const FIntPoint C1 = Case(Centre + FVector2D(Portee * 0.5 + 200.0, Portee * 0.5 + 200.0));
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
				if (bM7 && E.Genre == 2) continue;                       // (M7) Camille : plus bas, de plus loin et avec sa distance personnelle
				const FVector2D Rel = E.Pos - P0;
				const double Le = FVector2D::DotProduct(Rel, F);
				const double Rayon = RAYON_CORPS + E.Rayon + JEU;
				if (Le < -Rayon * 0.5 || Le > Portee + G.AvanceMax) continue;
				double La = FVector2D::DotProduct(Rel, R);
				if (E.Genre == 1)
				{
					// voiture ou calèche qui roule : on ne la contourne pas, on l'attend si elle passe devant (ou va passer)
					const double T = FMath::Clamp(Le / FMath::Max(Avance, 50.0), 0.0, 2.0);
					const double LaP = La + FVector2D::DotProduct(E.Vit, R) * T;
					const bool bTravers = (LaP - Rayon < G.Ecart + G.CoteMax) && (LaP + Rayon > G.Ecart + G.CoteMin);
					const bool bMaintenant = (La - Rayon < G.Ecart + G.CoteMax) && (La + Rayon > G.Ecart + G.CoteMin);
					if (bTravers || bMaintenant) Voiture = FMath::Min(Voiture, FMath::Max(0.0, Le - Rayon));
					continue;
				}
				if (G.Faufile > 0.0 && E.Genre == 0) continue;              // sortie de blocage : on ignore les autres passants
				const double Rapproche = Avance - FVector2D::DotProduct(E.Vit, F);
				const double T = Le > 0.0 ? FMath::Clamp(Le / FMath::Max(Rapproche, 30.0), 0.0, 2.5) : 0.0;
				La += FVector2D::DotProduct(E.Vit, R) * T;
				// écarts du groupe (axe + [CoteMin, CoteMax]) qui toucheraient cette personne
				const FVector2D I(La - Rayon - G.CoteMax, La + Rayon - G.CoteMin);
				Interdits.Add(I);
				if (G.Ecart > I.X && G.Ecart < I.Y && FMath::Max(0.0, Le - Rayon) < ProcheBloque)
				{
					ProcheBloque = FMath::Max(0.0, Le - Rayon);
					bCamille = E.Genre == 2;
				}
			}
		}
	}
	// (M7) Camille : vue de plus loin (vc.vivant.camille.portee), distance personnelle (vc.vivant.camille.rayon) qui se réduit si elle bloque
	// le passage plus d'une seconde (il se faufile à 20 cm au lieu d'attendre sans fin)
	const int32 NbAvantCamille = Interdits.Num();
	FVector2D ICamP = FVector2D::ZeroVector;       // intervalle de Camille avec le rayon de M4 (repli si la distance personnelle ne laisse aucun écart)
	double LeCam = 0.0, RayonCam = 0.0, RayonCamP = RAYON_CORPS + RAYON_CAMILLE + JEU;
	bool bCam = false;
	if (bM7 && Ent.Num() && Ent.Last().Genre == 2)
	{
		const FEntite& E = Ent.Last();
		const FVector2D Rel = E.Pos - P0;
		const double Le = FVector2D::DotProduct(Rel, F);
		const double Perso = FMath::Lerp((double)CVarCamilleRayon.GetValueOnGameThread(), 20.0, FMath::Clamp((G.BloqueCamille - 1.0) / 2.0, 0.0, 1.0));
		const double Rayon = RAYON_CORPS + Perso;
		const double PorteeC = FMath::Max(Portee, (double)CVarCamillePortee.GetValueOnGameThread());
		if (Le >= -Rayon * 0.5 && Le <= PorteeC + G.AvanceMax)
		{
			double La = FVector2D::DotProduct(Rel, R);
			const double Rapproche = Avance - FVector2D::DotProduct(E.Vit, F);
			const double T = Le > 0.0 ? FMath::Clamp(Le / FMath::Max(Rapproche, 30.0), 0.0, 2.5) : 0.0;
			La += FVector2D::DotProduct(E.Vit, R) * T;
			const FVector2D I(La - Rayon - G.CoteMax, La + Rayon - G.CoteMin);
			Interdits.Add(I);
			RayonCamP = FMath::Min(RayonCamP, Rayon);
			ICamP = FVector2D(La - RayonCamP - G.CoteMax, La + RayonCamP - G.CoteMin);
			LeCam = Le;
			RayonCam = Rayon;
			bCam = true;
		}
	}
	G.bMenace = Interdits.Num() > 0;
	auto Libre = [&](double E)
	{
		for (const FVector2D& I : Interdits) if (E > I.X && E < I.Y) return false;
		return true;
	};
	const double Mini = -PlG, Maxi = PlD;
	double Cible = G.EcartCible;
	bool bTrouve = false;
	if (G.bMenace)
	{
		G.Garde = GARDE;
		// candidats : 0, l'écart actuel, les bords des intervalles (bornés à la place libre) ; préférence à la droite (on se croise par la droite)
		auto Cherche = [&]()
		{
			TArray<double, TInlineAllocator<40>> Cand = { 0.0, G.Ecart, Mini, Maxi };
			for (const FVector2D& I : Interdits) { Cand.Add(I.X - 1.0); Cand.Add(I.Y + 1.0); }
			double Meilleur = 1e18;
			for (double E : Cand)
			{
				if (E < Mini - 0.01 || E > Maxi + 0.01 || !Libre(E)) continue;
				const double Cout = FMath::Abs(E) + 0.6 * FMath::Abs(E - G.Ecart) + (E < 0.0 ? 10.0 : 0.0);
				if (Cout < Meilleur) { Meilleur = Cout; Cible = E; bTrouve = true; }
			}
		};
		Cherche();
		if (!bTrouve && bCam)
		{
			// (M7) pas de place pour la distance personnelle : on la réduit à celle de M4 plutôt que de s'arrêter
			Interdits.Last() = ICamP;
			RayonCam = RayonCamP;
			Cherche();
		}
	}
	if (bCam)
	{
		const FVector2D& I = Interdits.Last();
		if (G.Ecart > I.X && G.Ecart < I.Y && FMath::Max(0.0, LeCam - RayonCam) < ProcheBloque)
		{
			ProcheBloque = FMath::Max(0.0, LeCam - RayonCam);
			bCamille = true;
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
	Cible = FMath::Clamp(Cible, Mini, Maxi);
	G.EcartCible = Cible;
	if (Interdits.Num() > NbAvantCamille)
	{
		// (M7) s'écarte à cause d'elle : l'écart choisi sort de l'intervalle qu'elle occupe et n'est pas nul
		const FVector2D& I = Interdits.Last();
		G.bEcarteCamille = FMath::Abs(Cible) > 10.0 && !(Cible > I.X && Cible < I.Y) && (0.0 > I.X && 0.0 < I.Y);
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
			const double TempsArrivee = ProcheBloque / FMath::Max(V, 30.0);
			if (TempsArrivee < TempsEcart) Ret = FMath::Clamp(1.0 - TempsArrivee / FMath::Max(TempsEcart, 0.01), 0.0, 0.85);
			if (ProcheBloque < 25.0) Ret = 1.0;
		}
	}
	G.bBloqueParGens = Ret > 0.9 && !bCamille;
	G.Cause = Ret > 0.9 ? (bCamille ? 2 : 1) : 0;
	G.CauseDist = ProcheBloque;
	if (Voiture < 1e8) Ret = FMath::Max(Ret, 1.0 - FMath::Clamp((Voiture - 60.0) / 200.0, 0.0, 1.0));
	if (Voiture < 1e8 && Ret > 0.9) { G.bBloqueParGens = false; G.Cause = 3; G.CauseDist = Voiture; }
	G.RetenueCible = Ret;
	++NbSondes;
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

void UVCFouleSousSysteme::Applique(FGroupe& G, double Dt)
{
	// Le Tick du Blueprint vient d'avancer `Dist` et de poser les corps ; on retire la part retenue de cette avance, puis on repose
	// chaque corps à sa place (même calcul que le Blueprint : point du chemin à Dist + Avance, plus Cote + écart à droite).
	AActor* A0 = G.Membres[0].Acteur.Get();
	USplineComponent* Ch = G.Chemin;
	const double L = Ch->GetSplineLength();
	if (L <= 1.0) return;
	const double D = PDist->GetPropertyValue_InContainer(A0);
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
	G.DPrec = Dn;
	G.bDPrec = true;
	const bool bMarche = PEnMarche ? PEnMarche->GetPropertyValue_InContainer(A0) : true;
	// animation : arrêt par la retenue -> AnimArret ; reprise -> Anim ; sinon cadence du pas selon l'allure
	if (!bMarche)
	{
		G.bArretM4 = false;                            // le Blueprint s'est arrêté de lui-même (vitrine, Camille) : il gère son animation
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
	const bool bBouge = FMath::Abs(Dn - D) > 0.01 || FMath::Abs(G.Ecart) > 0.5;
	for (FMembre& M : G.Membres)
	{
		AActor* A = M.Acteur.Get();
		if (!A) continue;
		if (Dn != D) PDist->SetPropertyValue_InContainer(A, Dn);
		if (bMarche && M.Mesh)
		{
			const double Cad = PCadence ? PCadence->GetPropertyValue_InContainer(A) : 1.0;
			M.Mesh->SetPlayRate(G.bArretM4 ? 1.f : (float)(Cad * FMath::Max(1.0 - G.Retenue, 0.35)));
		}
		if (!bBouge || !M.Corps) continue;
		const float S = (float)FMath::Fmod(Dn + M.Avance, L);
		const FVector P = Ch->GetLocationAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
		const FVector Dir = Ch->GetDirectionAtDistanceAlongSpline(S, ESplineCoordinateSpace::World);
		const FVector2D F2 = FVector2D(Dir.X, Dir.Y).GetSafeNormal();
		const FVector Droite(-F2.Y, F2.X, 0.0);
		M.Corps->SetWorldLocation(P + Droite * (M.Cote + G.Ecart), false, nullptr, ETeleportType::TeleportPhysics);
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
	if (Maintenant >= ProchainRecensement)
	{
		Recense();
		ProchainRecensement = Maintenant + 1.0;
	}
	if (!PDist || !PCote || !PAvance) return;
	const double Dt = FMath::Clamp((double)DeltaTime, 0.0, 0.25);
	++Image;
	if (!bActif)
	{
		if (bActifPrec)
		{
			for (FGroupe& G : Groupes)
			{
				G.Ecart = G.EcartCible = G.Retenue = G.RetenueCible = 0.0;
				G.bDPrec = false;
				if (G.bArretM4) RepriseMarche(G);       // (le Tick du Blueprint repose seul les corps à leur place à l'image suivante)
			}
		}
		bActifPrec = false;
		TickMetiers(DeltaTime, nullptr);
		TickRegard(DeltaTime);
		TickVivant(DeltaTime);
		return;
	}
	bActifPrec = true;
	// entités sondées : marcheurs (avec leur vitesse mesurée), figurants, voitures (disques le long de la caisse), Camille
	TArray<FEntite> Ent;
	Ent.Reserve(Fixes.Num() + Groupes.Num() * 2 + Voitures.Num() * 5 + 1);
	Ent.Append(Fixes);
	for (int32 Gi = 0; Gi < Groupes.Num(); ++Gi)
	{
		for (FMembre& M : Groupes[Gi].Membres)
		{
			if (!M.Corps || !M.Acteur.IsValid()) continue;
			M.Pos = V2(M.Corps->GetComponentLocation());
			M.Vit = (M.bPosConnue && Dt > 0.0) ? (M.Pos - M.PosPrec) / Dt : FVector2D::ZeroVector;
			if (M.Vit.SizeSquared() > 400.0 * 400.0) M.Vit = FVector2D::ZeroVector;      // (bouclage de la spline : saut)
			M.PosPrec = M.Pos;
			M.bPosConnue = true;
			Ent.Add({ M.Pos, M.Vit, (float)RAYON_CORPS, Gi, 0 });
		}
	}
	for (FVoiture& Vo : Voitures)
	{
		if (!Vo.Corps || !Vo.Acteur.IsValid()) continue;
		const FVector2D P = V2(Vo.Corps->GetComponentLocation());
		const FVector2D Fw = V2(Vo.Corps->GetForwardVector()).GetSafeNormal();
		const FVector2D Vv = (Vo.bPos && Dt > 0.0) ? (P - Vo.PosPrec) / Dt : FVector2D::ZeroVector;
		Vo.PosPrec = P;
		Vo.bPos = true;
		if (Vv.SizeSquared() > 3000.0 * 3000.0) continue;
		for (double S = -Vo.DemiLong + RAYON_VOITURE * 0.7; S <= Vo.DemiLong + Vo.Avant; S += 120.0)
		{
			Ent.Add({ P + Fw * S, Vv, (float)RAYON_VOITURE, -1, 1 });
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
	if (APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0))
	{
		Ent.Add({ V2(Pw->GetActorLocation()), V2(Pw->GetVelocity()), (float)RAYON_CAMILLE, -1, 2 });
	}
	TMap<FIntPoint, TArray<int32>> Grille;
	Grille.Reserve(Ent.Num() / 2 + 16);
	for (int32 k = 0; k < Ent.Num(); ++k) Grille.FindOrAdd(Case(Ent[k].Pos)).Add(k);
	// sondes (une image sur N par groupe, en décalé), puis lissage et écriture dans les acteurs
	const int32 N = FMath::Max(1, CVarPas.GetValueOnGameThread());
	NbEcartes = NbRetenus = NbArretes = 0;
	for (int32 Gi = 0; Gi < Groupes.Num(); ++Gi)
	{
		FGroupe& G = Groupes[Gi];
		if (!G.Membres.Num() || !G.Chemin) continue;
		AActor* A0 = G.Membres[0].Acteur.Get();
		if (!A0 || !A0->IsActorTickEnabled()) continue;         // arrêté par le dialogue, ou déchargé
		G.Garde -= Dt;
		G.Faufile = FMath::Max(0.0, G.Faufile - Dt);
		if ((int64)((Image + (uint64)G.Phase) % (uint64)N) == 0) Sonde(Gi, Ent, Grille);
		G.Bloque = (G.bBloqueParGens && G.Retenue > 0.9) ? G.Bloque + Dt : 0.0;
		const double BloqueCamillePrec = G.BloqueCamille;
		G.BloqueCamille = (G.Cause == 2 && G.Retenue > 0.5) ? G.BloqueCamille + Dt : FMath::Max(0.0, G.BloqueCamille - 2.0 * Dt);
		if (BloqueCamillePrec <= 1.0 && G.BloqueCamille > 1.0) ++NbFaufileCamille;
		if (G.bEcarteCamille || G.Cause == 2)
		{
			const FString Cle = A0->GetName();
			(G.bEcarteCamille ? EcartesCamille : ArretesCamille).Add(Cle);
		}
		if (G.Bloque > 2.5)
		{
			G.Faufile = 3.0;
			G.Bloque = 0.0;
			G.RetenueCible = 0.0;
			G.bBloqueParGens = false;
			++NbFaufiles;
		}
		// place libre ici (la sonde a pris le minimum jusqu'au bout de sa portée) : on n'en sort jamais, même entre deux sondes
		double Mini = -G.PlaceG, Maxi = G.PlaceD;
		if (G.bM4)
		{
			const double L = G.Chemin->GetSplineLength();
			const FVector Sc = G.Chemin->GetScaleAtDistanceAlongSpline((float)FMath::Fmod(PDist->GetPropertyValue_InContainer(A0), FMath::Max(L, 1.0)));
			Mini = FMath::Max(Mini, -FMath::Max(0.0, Sc.Y * 100.0));
			Maxi = FMath::Min(Maxi, FMath::Max(0.0, Sc.Z * 100.0));
		}
		else
		{
			Mini = Maxi = 0.0;
		}
		const double Pas = VLAT * Dt;
		G.Ecart += FMath::Clamp(G.EcartCible - G.Ecart, -Pas, Pas);
		G.Ecart = FMath::Clamp(G.Ecart, FMath::Min(Mini, 0.0), FMath::Max(Maxi, 0.0));
		const double Vr = G.RetenueCible > G.Retenue ? 3.0 : 1.2;    // on freine vite, on repart doucement
		G.Retenue += FMath::Clamp(G.RetenueCible - G.Retenue, -Vr * Dt, Vr * Dt);
		NbEcartes += FMath::Abs(G.Ecart) > 5.0;
		NbRetenus += G.Retenue > 0.05;
		NbArretes += G.Retenue > 0.9;
		Applique(G, Dt);
	}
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
	int32 Membres = 0, M4 = 0;
	int32 Causes[4] = { 0, 0, 0, 0 };
	FString Ex;
	int32 NEx = 0;
	for (const FGroupe& G : S->Groupes)
	{
		Membres += G.Membres.Num();
		M4 += G.bM4;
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
	return FString::Printf(TEXT("{\"actif\": %d, \"groupes\": %d, \"marcheurs\": %d, \"groupes_m4\": %d, \"figurants\": %d, \"voitures\": %d, \"ticks\": %lld, \"sondes\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"ecartes\": %d, \"retenus\": %d, \"arretes\": %d, \"sorties_de_blocage\": %lld, \"arretes_par\": {\"aucune\": %d, \"gens\": %d, \"camille\": %d, \"voiture\": %d}, \"exemples_arretes\": [%s]}"),
		CVarEvitement.GetValueOnGameThread(), S->Groupes.Num(), Membres, M4, S->Fixes.Num(), S->Voitures.Num(), S->NbTicks, S->NbSondes,
		S->NbTicks ? 1000.0 * S->TempsTotal / S->NbTicks : 0.0, 1000.0 * S->TempsMax, S->NbEcartes, S->NbRetenus, S->NbArretes, S->NbFaufiles, Causes[0], Causes[1], Causes[2], Causes[3], *Ex);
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
			return FString::Printf(TEXT("{\"m4\": %d, \"membres\": %d, \"ecart\": %.1f, \"ecart_cible\": %.1f, \"retenue\": %.2f, \"retenue_cible\": %.2f, \"place_g\": %.0f, \"place_d\": %.0f, \"menace\": %d, \"cause\": %d, \"cause_dist\": %.0f, \"faufile\": %.1f, \"ecarte_camille\": %d, \"bloque_camille\": %.2f, \"arret_m7\": %d, \"mode_arret\": %d, \"t_arret\": %.1f, \"orateur\": %d}"),
				(int32)G.bM4, G.Membres.Num(), G.Ecart, G.EcartCible, G.Retenue, G.RetenueCible, G.PlaceG, G.PlaceD, (int32)G.bMenace, (int32)G.Cause, G.CauseDist, G.Faufile,
				(int32)G.bEcarteCamille, G.BloqueCamille, (int32)G.bArretM7, (int32)G.ModeArret, G.TArret, G.Orateur);
		}
	}
	return TEXT("{}");
}

void UVCFouleSousSysteme::RemiseAZero(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	if (UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr)
	{
		S->TempsTotal = S->TempsMax = 0.0;
		S->NbTicks = S->NbSondes = 0;
		if (S->Regard.IsValid()) S->Regard->RemiseAZero();
	}
}
