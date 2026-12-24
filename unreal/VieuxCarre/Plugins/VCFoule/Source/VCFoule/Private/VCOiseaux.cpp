#include "VCOiseaux.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInterface.h"
#include "UObject/UObjectIterator.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCOiseaux, Log, All);

static TAutoConsoleVariable<int32> CVarOiseaux(TEXT("vc.oiseaux"), 1, TEXT("Oiseaux : 1 trajets vérifiés contre la ville, vitesses et virages bornés, passants évités ; 0 ancienne conduite (lignes droites et cercles), pour comparer."));
static TAutoConsoleVariable<int32> CVarOiseauxControle(TEXT("vc.oiseaux.controle"), 1, TEXT("Oiseaux : 1 balayages asynchrones des trajets proches de Camille (objets absents de l'export) ; 0 sans."));

namespace
{
	// Pas de 26 cm/s : clip « marche » (tête immobile les deux tiers du pas, puis bond) ; course : estimée. Fuite à 3,8 m : inchangée.
	constexpr double FUITE = 380.0, FUITE_COURSE = 560.0, V_MARCHE = 26.0, V_COURSE = 62.0, ACC_MARCHE = 160.0, VOISINS = 350.0;
	constexpr double PORTEE_AGENTS = 5000.0;
	constexpr int32 MAX_VOLS = 48;
	constexpr int32 MAX_ESSAIS = 2;                                // recherches d'envol par image (une courbe à calculer ou deux chacune) : les autres attendent l'image suivante
	constexpr double PORTEE_SUIVI = 11000.0;                        // au-delà, ou hors champ à plus de 45 m : un pigeon posé ne bouge plus
	constexpr double CASE = 800.0;
	bool EnVue(const FVector2D& E, double R, const FVector2D& Reg, double CosChamp) { return R < 1200.0 || FVector2D::DotProduct(E, Reg) > CosChamp * R; }
	const FName MARQUE(TEXT("vc_oiseau_guide"));                   // étiquette lue par VCAnimaux : la copie animée suit cet acteur

	double Vers(double Yaw, double But, double Max) { return FRotator::NormalizeAxis(Yaw + FMath::Clamp(FMath::FindDeltaAngleDegrees(Yaw, But), -Max, Max)); }
	double Cap(const FVector2D& D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }
	FIntPoint Case2(const FVector2D& P) { return FIntPoint(FMath::FloorToInt(P.X / 200.0), FMath::FloorToInt(P.Y / 200.0)); }
	const TCHAR* FORMES[4] = { TEXT("vol0"), TEXT("vol1"), TEXT("mouette0"), TEXT("mouette1") };
}

bool FVCOiseaux::Actif()
{
	if (CVarOiseaux.GetValueOnGameThread() == 0) return false;
	if (!bLu) { bLu = true; bBon = Charge(); }
	return bBon;
}

bool FVCOiseaux::Charge()
{
	const TSharedPtr<FJsonObject> O = VCVol::LitDonnees();
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!O.IsValid() || !O->TryGetArrayField(TEXT("lieux"), L))
	{
		UE_LOG(LogVCOiseaux, Warning, TEXT("pas de Data/oiseaux.json lisible (python unreal/scripts/vols_oiseaux.py) : ancienne conduite des oiseaux"));
		return false;
	}
	Rp = VCVol::Regles(O, TEXT("pigeon"));
	Rm = VCVol::Regles(O, TEXT("mouette"));
	Lieux.Reserve(L->Num());
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TArray<TSharedPtr<FJsonValue>>& Q = V->AsArray();
		FLieu& X = Lieux.AddDefaulted_GetRef();
		X.P = VCVol::Vecteur(Q);
		if (Q.Num() > 4) { X.Rayon = Q[3]->AsNumber(); X.bPerche = Q[4]->AsNumber() > .5; }
	}
	if (O->TryGetArrayField(TEXT("liens"), L))
	{
		Liens.Reserve(L->Num());
		for (const TSharedPtr<FJsonValue>& V : *L)
		{
			const TArray<TSharedPtr<FJsonValue>>& Q = V->AsArray();
			if (Q.Num() < 5) continue;
			FLien X;
			X.A = (int32)Q[0]->AsNumber(); X.B = (int32)Q[1]->AsNumber(); X.Fleche = Q[2]->AsNumber(); X.Haut = Q[3]->AsNumber(); X.Rampe = FMath::Max(50.0, Q[4]->AsNumber());
			if (!Lieux.IsValidIndex(X.A) || !Lieux.IsValidIndex(X.B)) continue;
			const int32 k = Liens.Add(X);
			Lieux[X.A].Liens.Add(k);
			Lieux[X.B].Liens.Add(k);
		}
	}
	if (O->TryGetArrayField(TEXT("pigeons"), L))
	{
		for (const TSharedPtr<FJsonValue>& V : *L)
		{
			const TArray<TSharedPtr<FJsonValue>>& Q = V->AsArray();
			if (Q.Num() < 3) continue;
			const int32 k = Depuis.Add({ FVector2D(Q[0]->AsNumber(), Q[1]->AsNumber()), (int32)Q[2]->AsNumber() });
			Origines.FindOrAdd(Case2(Depuis[k].P)).Add(k);
		}
	}
	if (O->TryGetArrayField(TEXT("boucles"), L))
	{
		for (const TSharedPtr<FJsonValue>& V : *L)
		{
			FVCBoucle B;
			if (!B.Lit(V->AsObject(), Rp, Rm)) continue;
			TArray<FAile>& A = Ailes.AddDefaulted_GetRef();
			for (const FVCBoucle::FOiseau& Q : B.Oiseaux) A.Add({ Q.Phase, 0.0, Q.Phase * 9.0 });
			AbsBoucle.Add(Hasard.FRandRange(0.0, B.Tr.L));
			TArray<FRepere>& Rs = Reperes.AddDefaulted_GetRef();
			for (int32 i = 0; i < 192; ++i)
			{
				const double S = B.Tr.L * i / 192.0;
				FRepere R;
				R.P = B.Tr.Point(S);
				R.T = B.Tr.Tangente(S);
				R.Pente = R.T.Z / FMath::Max(.2, R.T.Size2D());
				R.Lacet = FMath::RadiansToDegrees(FMath::Atan2(R.T.Y, R.T.X));
				R.Roulis = VCVol::Inclinaison(B.V, B.Tr.Virage(S), 40.0);
				Rs.Add(R);
			}
			Boucles.Add(MoveTemp(B));
		}
	}
	UE_LOG(LogVCOiseaux, Log, TEXT("%d lieux, %d trajets, %d boucles"), Lieux.Num(), Liens.Num(), Boucles.Num());
	return Lieux.Num() > 0;
}

// ------------------------------------------------------------------ recensement
int32 FVCOiseaux::Prend(const FVector& Origine) const
{
	const FVector2D O(Origine);
	const FIntPoint C = Case2(O);
	int32 Mieux = INDEX_NONE;
	double D = 60.0;
	for (int32 a = -1; a <= 1; ++a) for (int32 b = -1; b <= 1; ++b)
	{
		if (const TArray<int32>* L = Origines.Find(C + FIntPoint(a, b)))
		{
			for (int32 k : *L)
			{
				const double E = FVector2D::Distance(Depuis[k].P, O);
				if (Lieux.IsValidIndex(Depuis[k].Lieu) && E < D && Lieux[Depuis[k].Lieu].Qui == INDEX_NONE) { D = E; Mieux = Depuis[k].Lieu; }
			}
		}
	}
	if (Mieux != INDEX_NONE) return Mieux;
	D = 2500.0;                                                    // sa place est prise (un autre s'y est posé) ou n'existe plus : la place libre la plus proche
	for (int32 k = 0; k < Lieux.Num(); ++k)
	{
		if (Lieux[k].Qui != INDEX_NONE || Lieux[k].bPerche || FMath::Abs(Lieux[k].P.Z - Origine.Z) > 40.0) continue;
		const double E = FVector2D::Distance(FVector2D(Lieux[k].P), O);
		if (E < D) { D = E; Mieux = k; }
	}
	return Mieux;
}

void FVCOiseaux::Adopte(AActor* A, USceneComponent* Sol, USceneComponent* Vol, const FVector& Origine)
{
	const int32 k = Prend(Origine);
	const int32 i = Vides.Num() ? Vides.Pop() : Oiseaux.AddDefaulted();
	FPigeonVivant& D = Oiseaux[i];
	D = FPigeonVivant();
	D.A = A;
	D.Sol = Sol;
	D.Vol = Vol;
	D.Lieu = k;
	D.P = k != INDEX_NONE ? Lieux[k].P : Origine;
	if (k != INDEX_NONE) Lieux[k].Qui = i;
	D.Graine = Hasard.FRand();
	D.Yaw = Hasard.FRandRange(-180.0, 180.0);
	D.Fin = T + Hasard.FRandRange(0.0, 4.0);
	D.Envie = T + Hasard.FRandRange(15.0, 260.0);
	D.Code = -1.0;
	Connus.Add(A);
	A->Tags.AddUnique(MARQUE);
	if (FVector2D::DistSquared(FVector2D(D.P), OeilPrec) < 6000.0 * 6000.0) { D.bProche = true; Proches.Add(i); }
}

void FVCOiseaux::Recense(UWorld* W)
{
	for (int32 i = 0; i < Oiseaux.Num(); ++i)
	{
		FPigeonVivant& D = Oiseaux[i];
		if (D.A.IsValid() || (D.Lieu == INDEX_NONE && D.Vers == INDEX_NONE)) continue;
		if (Lieux.IsValidIndex(D.Lieu) && Lieux[D.Lieu].Qui == i) Lieux[D.Lieu].Qui = INDEX_NONE;
		if (Lieux.IsValidIndex(D.Vers) && Lieux[D.Vers].Qui == i) Lieux[D.Vers].Qui = INDEX_NONE;
		if (D.bProche) Proches.RemoveSwap(i);
		D = FPigeonVivant();
		Vides.Add(i);
	}
	for (auto It = Connus.CreateIterator(); It; ++It) if (!It->IsValid()) It.RemoveCurrent();
	// groupes d'origine (cercles du matériau) : masqués, les boucles vérifiées les remplacent
	if (!Boucles.Num()) return;
	const UStaticMesh* M[4];
	for (int32 k = 0; k < 4; ++k) M[k] = FindObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Ville/Modules/SM_%s.SM_%s"), FORMES[k], FORMES[k]));
	for (TObjectIterator<UInstancedStaticMeshComponent> It; It; ++It)
	{
		if (It->GetWorld() != W || !It->GetStaticMesh() || It->GetOwner() == Hote.Get() || !It->GetVisibleFlag()) continue;
		const UStaticMesh* S = It->GetStaticMesh();
		if (S != M[0] && S != M[1] && S != M[2] && S != M[3]) continue;
		It->SetVisibility(false);
		Masques.Add(*It);
	}
}

void FVCOiseaux::Rend(UWorld* W)
{
	for (FPigeonVivant& D : Oiseaux)
	{
		if (AActor* A = D.A.Get()) A->Tags.Remove(MARQUE);
		if (USceneComponent* C = D.Sol.Get()) C->SetVisibility(true);
		if (USceneComponent* C = D.Vol.Get()) C->SetVisibility(false);
	}
	Oiseaux.Reset();
	Vides.Reset();
	Proches.Reset();
	Connus.Reset();
	Controles.Reset();
	for (FLieu& L : Lieux) L.Qui = INDEX_NONE;
	for (FLien& L : Liens) if (L.Etat == 1) L.Etat = 0;
	for (const TWeakObjectPtr<UInstancedStaticMeshComponent>& M : Masques) if (M.IsValid()) M->SetVisibility(true);
	Masques.Reset();
	if (AActor* H = Hote.Get()) H->Destroy();
	Hote.Reset();
	EnVol = 0;
}

// ------------------------------------------------------------------ au sol
/** S'écarte à pied, dans son petit rayon, à l'opposé de ce qui arrive. */
void FVCOiseaux::Ecarte(FPigeonVivant& D, const FVector2D& Menace)
{
	const FLieu& L = Lieux[D.Lieu];
	FVector2D N = (FVector2D(D.P) - Menace).GetSafeNormal();
	if (N.IsNearlyZero()) N = FVector2D(1, 0);
	N = N.GetRotated(Hasard.FRandRange(-40.0, 40.0));
	const FVector2D Q = FVector2D(L.P) + N * L.Rayon * .95;
	D.Cible = FVector(Q, L.P.Z);
	D.Etat = 1;
	D.Course = V_COURSE;
	++NbEcarts;
}

/** Places libres où il peut aller d'ici. */
int32 FVCOiseaux::Issues(int32 Lieu) const
{
	int32 n = 0;
	for (int32 k : Lieux[Lieu].Liens) n += Liens[k].Etat != 3 && Lieux[Liens[k].A == Lieu ? Liens[k].B : Liens[k].A].Qui == INDEX_NONE;
	return n;
}

bool FVCOiseaux::Envole(FPigeonVivant& D, int32 i, const FVector2D& Menace, bool bMenace, const TArray<FVCOiseauxAgent>& Agents)
{
	if (EnVol >= MAX_VOLS || !Lieux.IsValidIndex(D.Lieu)) return false;
	++Essais;
	const FLieu& L = Lieux[D.Lieu];
	// notes sans calculer de courbe (direction du départ : point de contrôle de la parabole) ; une place occupée ne sert que s'il est menacé et que rien n'est libre
	struct FChoix { int32 k; double N; bool bPris; };
	TArray<FChoix, TInlineAllocator<16>> Notes;
	const FVector2D Loin = (FVector2D(D.P) - Menace).GetSafeNormal();
	for (int32 k : L.Liens)
	{
		const FLien& E = Liens[k];
		const int32 B = E.A == D.Lieu ? E.B : E.A;
		const bool bPris = Lieux[B].Qui != INDEX_NONE;
		if (E.Etat == 3 || (bPris && !bMenace)) continue;
		double N = .5 * Hasard.FRand() + (E.Etat == 2 ? .2 : 0.0) - (bPris ? 20.0 : 0.0);
		if (bMenace)
		{
			const FVector2D A2(Lieux[E.A].P), B2(Lieux[E.B].P), Ab = B2 - A2;
			const FVector2D K = (A2 + B2) * .5 + FVector2D(-Ab.Y, Ab.X) / FMath::Max(1.0, Ab.Size()) * E.Fleche;
			N += 1.6 * FVector2D::DotProduct((K - FVector2D(L.P)).GetSafeNormal(), Loin);
			N += FMath::Clamp((FVector2D::Distance(FVector2D(Lieux[B].P), Menace) - 700.0) / 900.0, -2.5, .8);
		}
		Notes.Add({ k, N, bPris });
	}
	if (!Notes.Num()) { ++NbSansIssue; ++NbPrises; D.Refus = T + Hasard.FRandRange(1.5, 3.0); return false; }
	Notes.Sort([](const FChoix& A, const FChoix& B) { return A.N > B.N; });
	for (int32 c = 0; c < FMath::Min(3, Notes.Num()); ++c)
	{
		const FLien& E = Liens[Notes[c].k];
		const int32 B = E.A == D.Lieu ? E.B : E.A;
		TArray<FVector> Q = VCVol::Lien(Lieux[E.A].P, Lieux[E.B].P, E.Fleche, E.Haut, E.Rampe);
		if (B == E.A) Algo::Reverse(Q);
		// personne sur la rampe de départ, ni debout là où il se poserait
		const double Pas = FVector::Dist(Q[0], Q[12]) / 12.0;
		bool bGene = false;
		for (const FVCOiseauxAgent& G : Agents)
		{
			// quelqu'un s'est arrêté sur lui : les rampes qui s'en éloignent restent bonnes (un passant, lui, sera parti dans un instant)
			const double Marge = G.Vit.SizeSquared() < 400.0 ? FMath::Min(G.Rayon + 35.0, FVector2D::Distance(G.Pos, FVector2D(D.P)) - 2.0) : G.Rayon + 35.0;
			for (int32 s = 1; s <= 14 && !bGene; ++s)
			{
				if (Q[s].Z - L.P.Z > G.Haut + 30.0) break;
				const double Dans = .1 + (FMath::Sqrt(Rp.V0 * Rp.V0 + 2.0 * Rp.Acc * s * Pas) - Rp.V0) / Rp.Acc;      // temps pour y arriver
				bGene = Marge > 0.0 && FVector2D::DistSquared(G.Pos + G.Vit * Dans, FVector2D(Q[s])) < Marge * Marge;
			}
			bGene |= FVector2D::DistSquared(G.Pos, FVector2D(Lieux[B].P)) < FMath::Square(G.Rayon + 130.0) && G.Vit.SizeSquared() < 400.0;
			if (bGene) break;
		}
		if (bGene) continue;
		D.Lien = Notes[c].k;
		D.Vers = B;
		D.bAller = Notes[c].bPris;
		if (D.bAller) ++NbAllers;
		else Lieux[B].Qui = i;
		D.Tr = MakeShared<FVCTrajet>();
		D.Tr->Construit(Q, Rp, Rp.VFin, 96, false);
		D.Decal = FVector(D.P.X - L.P.X, D.P.Y - L.P.Y, 0.0);
		D.S = D.S0 = D.V = D.Attente = D.Depart = D.Guet = D.Recul = 0.0;
		D.bRecule = false;
		D.Echecs = 0;
		D.Butee = 1e12;
		D.Etat = 2;
		D.FinBat = T + Hasard.FRandRange(1.4, 2.6);
		D.FinPlane = 0.0;
		D.Aile = Hasard.FRand();
		++EnVol;
		++NbVols;
		return true;
	}
	++NbSansIssue;
	++NbGenes;
	D.Refus = T + Hasard.FRandRange(.35, .7) * (1 << FMath::Min(3, D.Echecs++));      // des gens sur toutes les rampes : ils bougent, il réessaie bientôt, puis de moins en moins souvent
	return false;
}

void FVCOiseaux::Sol(FPigeonVivant& D, int32 i, double Dt, const TArray<FVCOiseauxAgent>& Agents)
{
	if (!Lieux.IsValidIndex(D.Lieu)) return;
	const FLieu& L = Lieux[D.Lieu];
	const FVector2D P(D.P);
	bool bPart = D.Depart > 0.0 && T >= D.Depart;
	// ce qui approche : Camille à 3,8 m (5,6 m si elle court), un passant ou une voiture qui va lui passer dessus dans la seconde
	for (const FVCOiseauxAgent& G : Agents)
	{
		const FVector2D R = P - G.Pos;
		const double D2 = R.SizeSquared();
		if (D2 > 800.0 * 800.0) continue;
		const double Vg = G.Vit.Size(), Dg = FMath::Sqrt(D2);
		if (G.bCamille)
		{
			if (L.bPerche && L.P.Z > 250.0) continue;                                      // perché au-dessus d'elle : il reste
			if (Dg < (Vg > 260.0 ? FUITE_COURSE : FUITE)) { bPart = true; D.Menace = G.Pos; break; }
			if (Dg < 680.0 && Vg > 30.0 && D.Etat == 0 && FVector2D::DotProduct(R, G.Vit) > 0.0 && L.Rayon > 0.0) Ecarte(D, G.Pos);
			continue;
		}
		if (L.bPerche) continue;
		if (Dg < G.Rayon * .8) ++NbSousPieds;
		const double Tm = Vg > 5.0 ? FMath::Clamp(FVector2D::DotProduct(R, G.Vit) / (Vg * Vg), 0.0, G.bVoiture ? 1.8 : 1.5) : 0.0;
		const double Dm = (R - G.Vit * Tm).Size();
		SepMin = FMath::Min(SepMin, Dg - G.Rayon);
		if (Dm > G.Rayon + (G.bVoiture ? 90.0 : 28.0)) continue;
		D.Menace = G.Pos + G.Vit * Tm;
		if (G.bVoiture || Dg < G.Rayon + 60.0 || L.Rayon < 50.0 || D.Course > 0.0) { bPart = true; break; }
		if (D.Etat == 0) Ecarte(D, D.Menace);
	}
	// il n'a rien trouvé il y a un instant : à pied tout de suite, sans refaire la recherche ; recherches plafonnées par image
	if (bPart && T < D.Refus)
	{
		bPart = false;
		D.Depart = 0.0;
		if (L.Rayon > 0.0 && D.Etat == 0) Ecarte(D, D.Menace);
	}
	else if (bPart && Essais >= MAX_ESSAIS) { bPart = false; D.Depart = T; }
	else if (bPart) D.Depart = 0.0;
	if (!bPart && T >= D.Envie && Essais < MAX_ESSAIS)
	{
		D.Envie = T + Hasard.FRandRange(60.0, 300.0);
		D.Menace = P;
		if (EnVol < 14) { Envole(D, i, P, false, Agents); if (D.Etat == 2) return; }
	}
	if (bPart)
	{
		if (Envole(D, i, D.Menace, true, Agents))
		{
			// le groupe part avec lui, chacun avec son retard (le plus proche d'abord)
			for (int32 k : Proches)
			{
				FPigeonVivant& O = Oiseaux[k];
				if (k == i || T < O.Refus || O.Etat == 2 || O.Depart > 0.0 || !O.A.IsValid()) continue;
				const double E = FVector::DistSquared(O.P, D.P);
				if (E > VOISINS * VOISINS || Hasard.FRand() < .12) continue;
				O.Depart = T + Hasard.FRandRange(.06, .25) + FMath::Sqrt(E) / VOISINS * Hasard.FRandRange(.15, .65);
				O.Menace = D.Menace;
			}
			return;
		}
		if (L.Rayon > 0.0 && D.Etat == 0) Ecarte(D, D.Menace);
	}
	if (D.Etat == 0 && T >= D.Fin)
	{
		const double R = Hasard.FRand();
		if (L.bPerche || R < .30) { D.Code = 0.0; D.Fin = T + Hasard.FRandRange(1.0, 4.5) * (L.bPerche ? 3.0 : 1.0); }
		else if (R < .72 || L.Rayon <= 0.0) { D.Code = .1; D.Fin = T + 2.6 * (1 + Hasard.RandHelper(3)); }
		else
		{
			const double An = Hasard.FRandRange(0.0, 2.0 * PI), Q = L.Rayon * FMath::Sqrt(Hasard.FRand());
			D.Cible = L.P + FVector(FMath::Cos(An) * Q, FMath::Sin(An) * Q, 0.0);
			D.Course = Hasard.FRand() < .12 ? V_COURSE * .8 : 0.0;       // une petite course de temps en temps
			D.Etat = 1;
		}
	}
	if (D.Etat == 1)
	{
		const FVector2D E = FVector2D(D.Cible) - P;
		const double R = E.Size(), Face = Cap(E);
		if (R < 3.0 || T > D.Fin + 14.0) { D.Etat = 0; D.V = 0.0; D.Course = 0.0; D.Code = 0.0; D.Fin = T + Hasard.FRandRange(.3, 1.4); }
		else
		{
			D.Yaw = Vers(D.Yaw, Face, (D.Course > 0.0 ? 420.0 : 240.0) * Dt);
			const double Aligne = FMath::Max(0.0, FMath::Cos(FMath::DegreesToRadians(FMath::FindDeltaAngleDegrees(D.Yaw, Face))));
			// l'allure change un peu d'un pas à l'autre ; ralentit avant de s'arrêter
			const double But = FMath::Min((D.Course > 0.0 ? D.Course : V_MARCHE * (.85 + .3 * D.Graine)) * Aligne * Aligne, FMath::Sqrt(2.0 * ACC_MARCHE * R));
			D.V = D.V < But ? FMath::Min(But, D.V + ACC_MARCHE * Dt) : FMath::Max(But, D.V - 2.0 * ACC_MARCHE * Dt);
			const double Ca = FMath::DegreesToRadians(D.Yaw), Av = FMath::Min(R, D.V * Dt);
			D.P += FVector(FMath::Cos(Ca), FMath::Sin(Ca), 0.0) * Av;
			D.Pas = FMath::Fmod(D.Pas + Av / 5.7, 1024.0);                  // longueur d'un pas du clip : 5,7 cm
			D.Code = .2;
		}
	}
	D.P.Z = L.P.Z;
	D.Tangage = D.Roulis = 0.0;
	D.Picore = FMath::FInterpTo(D.Picore, D.Code > .05 && D.Code < .15 ? 1.0 : 0.0, Dt, 5.0);
	D.Marche = FMath::FInterpTo(D.Marche, D.Etat == 1 ? 1.0 : 0.0, Dt, 6.0);
}

// ------------------------------------------------------------------ en vol
/** Repart dans l'autre sens sur la même courbe ; si son nouveau but est pris, ce n'est qu'un aller à mi-chemin. */
void FVCOiseaux::DemiTour(FPigeonVivant& D, int32 i)
{
	FVCTrajet& Tr = *D.Tr;
	Tr.Retourne(Rp, Rp.VFin);
	D.S = Tr.L - D.S;
	D.S0 = D.S;                                                    // ce qu'il a encore d'écart s'efface depuis ici
	D.Decal = D.P - Tr.Point(D.S);
	D.V = D.Recul = D.Attente = D.Guet = 0.0;
	D.bRecule = false;
	Swap(D.Lieu, D.Vers);
	int32& Q = Lieux[D.Vers].Qui;
	D.bAller = Q != INDEX_NONE && Q != i;
	if (!D.bAller) Q = i;
	++NbDemiTours;
}

/** Les gens et les voitures sur son passage : où s'arrêter, et s'il doit céder la place où il est. Tout se fait le long de sa courbe, la seule qui soit vérifiée. */
void FVCOiseaux::Guette(FPigeonVivant& D, const TArray<FVCOiseauxAgent>& Agents)
{
	const FVCTrajet& Tr = *D.Tr;
	const double Bas = FMath::Min(Tr.P[0].Z, Tr.P.Last().Z);
	const auto Gene = [&](double X, double Dans, double Marge)
	{
		const FVector Q = Tr.Point(FMath::Clamp(X, 0.0, Tr.L));
		for (const FVCOiseauxAgent& G : Agents)
		{
			if (Q.Z - Bas > G.Haut + 30.0) continue;
			const double R = G.bCamille && X > Tr.L - 100.0 ? 330.0 : G.Rayon + Marge;      // ne se pose pas aux pieds de Camille
			if (FVector2D::DistSquared(G.Pos + G.Vit * Dans, FVector2D(Q)) < R * R) return true;
		}
		return false;
	};
	D.Butee = 1e12;
	D.bRecule = false;
	if (!Agents.Num()) return;
	const double Fin = FMath::Min(Tr.L + 50.0, D.S + D.V * D.V / (2.0 * Rp.Frein) + 260.0);
	for (double X = D.S + 40.0; X < Fin; X += 50.0)
	{
		const double Dans = (X - D.S) / FMath::Max(180.0, D.V);
		if (Gene(X, Dans, 45.0) || Gene(X, FMath::Max(0.0, Dans - .3), 45.0)) { D.Butee = X - 130.0; break; }
	}
	// presque arrêté, et quelqu'un vient sur lui : il file devant ou recule, au plus court
	if (D.V > 200.0 || !(Gene(D.S, 0.0, 40.0) || Gene(D.S, .35, 40.0) || Gene(D.S, .7, 40.0) || Gene(D.S, 1.0, 40.0))) return;
	for (double E = 50.0; E <= 450.0; E += 50.0)
	{
		const double Dans = .15 + E / 260.0;
		if (D.S + E <= Tr.L && !Gene(D.S + E, Dans, 45.0) && !Gene(D.S + E * .5, Dans * .5, 15.0)) { D.Butee = 1e12; return; }
		if (D.S - E >= 0.0 && !Gene(D.S - E, Dans, 45.0) && !Gene(D.S - E * .5, Dans * .5, 15.0)) { D.bRecule = true; return; }
	}
	D.bRecule = D.S > .5 * Tr.L;                                   // entouré : vers le plus haut de sa courbe
	if (!D.bRecule) D.Butee = 1e12;
}

void FVCOiseaux::Vole(FPigeonVivant& D, int32 i, double Dt, const TArray<FVCOiseauxAgent>& Agents)
{
	FVCTrajet& Tr = *D.Tr;
	if (T >= D.Guet) { D.Guet = T + .06; Guette(D, Agents); }
	double Butee = D.Butee;
	if (D.bAller)
	{
		// place prise : il monte à mi-chemin ; elle se libère, il y va ; chez lui personne, il rentre
		if (Lieux[D.Vers].Qui == INDEX_NONE) { Lieux[D.Vers].Qui = i; D.bAller = false; }
		else
		{
			Butee = FMath::Min(Butee, .5 * Tr.L);
			if (D.S > .4 * Tr.L && D.V < 90.0)
			{
				bool bLibre = true;
				const FVector2D A(Lieux[D.Lieu].P);
				for (const FVCOiseauxAgent& G : Agents) bLibre &= FVector2D::DistSquared(G.Pos + G.Vit, A) > FMath::Square(G.bCamille ? 420.0 : G.Rayon + 90.0);
				if (bLibre && Lieux[D.Lieu].Qui == i) DemiTour(D, i);
				else if (D.Attente > 4.0)
				{
					// trop long : l'occupant de l'autre place s'en va, s'il le peut
					FPigeonVivant& O = Oiseaux[Lieux[D.Vers].Qui];
					if (O.Etat != 2 && O.Depart <= 0.0) { O.Depart = T + .1; O.Menace = FVector2D(D.P); }
					D.Attente = 1.0;
				}
			}
		}
	}
	// mesure : passe-t-il dans quelqu'un ?
	const double Bas = FMath::Min(Tr.P[0].Z, Tr.P.Last().Z);
	if (D.P.Z - Bas < 260.0)
	{
		for (const FVCOiseauxAgent& G : Agents)
		{
			if (D.P.Z - Bas > G.Haut || FVector2D::DistSquared(G.Pos, FVector2D(D.P)) > FMath::Square(G.Rayon * .8)) continue;
			++NbContacts;
			NbContactsEnvol += D.S < 150.0;
			NbContactsArret += D.S >= 150.0 && D.V < 100.0;
			break;
		}
	}
	const double V0 = D.V;
	Tr.Avance(D.S, D.V, Dt, Rp, Butee);
	D.Recul = D.bRecule ? FMath::Min(260.0, D.Recul + 900.0 * Dt) : FMath::Max(0.0, D.Recul - 900.0 * Dt);
	if (D.Recul > 0.0) { D.V = 0.0; D.S = FMath::Max(0.0, D.S - D.Recul * Dt); }
	if (Butee < 1e11 && D.V < 60.0)
	{
		if (D.Attente <= 0.0) ++NbAttentes;
		D.Attente += Dt;
		if (D.Attente > 3.0 && !D.bAller) DemiTour(D, i);
	}
	else D.Attente = FMath::Max(0.0, D.Attente - Dt);
	if (D.S >= Tr.L - .5 && !D.bAller)
	{
		// posé
		if (Lieux.IsValidIndex(D.Lieu) && Lieux[D.Lieu].Qui == i) Lieux[D.Lieu].Qui = INDEX_NONE;
		D.Lieu = D.Vers;
		D.Vers = D.Lien = INDEX_NONE;
		D.P = Lieux[D.Lieu].P;
		D.Etat = 0;
		D.Code = 0.0;
		D.V = 0.0;
		D.Course = 0.0;
		D.Tr.Reset();
		D.Tangage = D.Roulis = 0.0;
		D.Fin = T + Hasard.FRandRange(.8, 2.4);
		D.Envie = T + Hasard.FRandRange(60.0, 300.0);
		return;
	}
	const double Fondu = FMath::Clamp(1.0 - (D.S - D.S0) / 400.0, 0.0, 1.0);
	const FVector P0 = D.P;
	D.P = Tr.Point(D.S) + D.Decal * (Fondu * Fondu * (3.0 - 2.0 * Fondu));
	const FVector Ta = Tr.Tangente(D.S);
	const double Pente = Ta.Z / FMath::Max(.2, Ta.Size2D()), Reste = Tr.L - D.S;
	D.Yaw = Vers(D.Yaw, FMath::RadiansToDegrees(FMath::Atan2(Ta.Y, Ta.X)), (D.S < 120.0 ? 620.0 : 300.0) * Dt);
	const double Virage = Tr.Virage(D.S);
	D.Roulis = FMath::FInterpTo(D.Roulis, VCVol::Inclinaison(D.V, Virage, 42.0), Dt, 6.0);
	// envol en battements forts, vol battu coupé de planés, freinage ailes ouvertes
	double But;
	if (D.S < 160.0 || (Pente > .3 && D.V < 480.0 && Reste > 400.0)) { D.Code = 1.0; But = 36.0; }
	else if (Reste < 190.0 || (Reste < 330.0 && D.V < 360.0) || D.V < 190.0) { D.Code = 4.0; But = 42.0; }
	else
	{
		if (T > D.FinBat && T > D.FinPlane)
		{
			D.FinPlane = T + (Pente < -.05 ? Hasard.FRandRange(.7, 1.3) : Hasard.FRandRange(.35, .6));
			D.FinBat = D.FinPlane + Hasard.FRandRange(1.0, 2.2);
		}
		const bool bPlane = T < D.FinPlane && D.V > 380.0 && Pente < .12;
		D.Code = bPlane ? 3.0 : 2.0;
		But = (bPlane ? 3.0 : 7.0) + 12.0 * FMath::Clamp(Pente, -.6, .6);
	}
	D.Tangage = FMath::FInterpTo(D.Tangage, But, Dt, 6.0);
	const bool bPl = D.Code == 3.0;
	D.Aile = FMath::Frac(D.Aile + (D.Code == 1.0 ? 8.5 : D.Code == 4.0 ? 7.5 : 6.2) * Dt * (bPl ? 0.0 : 1.0));
	D.Ampl = FMath::FInterpTo(D.Ampl, bPl ? .05 : D.Code == 2.0 ? .7 : 1.0, Dt, 12.0);
	if (Dt > 1e-4)
	{
		VMax = FMath::Max(VMax, FVector::Dist(P0, D.P) / Dt);
		AMax = FMath::Max(AMax, FMath::Max((D.Recul > 0.0 ? 0.0 : FMath::Abs(D.V - V0) / Dt), D.V * D.V * FMath::Abs(Virage)));
	}
}

void FVCOiseaux::Pose(FPigeonVivant& D, FDoubleProperty* PEtat)
{
	AActor* A = D.A.Get();
	if (!A) return;
	const bool bVol = D.Etat == 2;
	if (PEtat && PEtat->GetPropertyValue_InContainer(A) != D.Code) PEtat->SetPropertyValue_InContainer(A, D.Code);
	if (D.Montre != (bVol ? 1 : 0))
	{
		D.Montre = bVol ? 1 : 0;
		if (USceneComponent* C = D.Sol.Get()) C->SetVisibility(!bVol);
		if (USceneComponent* C = D.Vol.Get()) C->SetVisibility(bVol);
	}
	const FRotator R(D.Tangage, D.Yaw, D.Roulis);
	if (!A->GetActorLocation().Equals(D.P, .05) || !A->GetActorRotation().Equals(R, .05)) A->SetActorLocationAndRotation(D.P, R, false, nullptr, ETeleportType::TeleportPhysics);
	if (A->IsHidden()) return;                                     // la copie animée est à sa place
	// matériaux (oiseaux.py) : première valeur à 1 au moins, sinon ils gardent leur mouvement d'après l'heure
	if (UPrimitiveComponent* C = Cast<UPrimitiveComponent>(bVol ? D.Vol.Get() : D.Sol.Get()))
	{
		const float N[4] = { (float)(bVol ? D.Ampl : D.Picore), (float)(bVol ? D.Aile : D.Marche), (float)(bVol ? 0.0 : D.Pas), bVol ? 1.f : 0.f };
		if (FMath::Abs(N[0] - D.Donnees[0]) + FMath::Abs(N[1] - D.Donnees[1]) + FMath::Abs(N[2] - D.Donnees[2]) + FMath::Abs(N[3] - D.Donnees[3]) < .01f) return;
		for (int32 k = 0; k < 4; ++k) D.Donnees[k] = N[k];
		if (bVol) C->SetCustomPrimitiveDataVector2(0, FVector2D(1.0 + D.Ampl, D.Aile));
		else C->SetCustomPrimitiveDataVector4(0, FVector4(1.0 + D.Picore, D.Marche, D.Pas, D.Graine));
	}
}

// ------------------------------------------------------------------ contrôle en jeu des trajets proches
void FVCOiseaux::Controle(UWorld* W, const FVector& Camille)
{
	for (int32 c = Controles.Num() - 1; c >= 0; --c)
	{
		FControle& Q = Controles[c];
		bool bTouche = false, bTous = true;
		for (const FTraceHandle& H : Q.H)
		{
			FTraceDatum R;
			if (!W->QueryTraceData(H, R)) { bTous = false; continue; }
			for (const FHitResult& X : R.OutHits) bTouche |= X.bBlockingHit;
		}
		FLien& E = Liens[Q.Lien];
		if (bTouche) { E.Etat = 3; ++NbLiensEncombres; }
		else if (bTous) { E.Etat = 2; ++NbLiensLibres; }
		else E.Etat = 0;                                            // réponse perdue (image sautée) : à refaire
		Controles.RemoveAtSwap(c);
	}
	if (CVarOiseauxControle.GetValueOnGameThread() == 0) return;
	// un trajet au plus toutes les deux images : ceux des pigeons à moins de 14 m, avant qu'ils n'en aient besoin
	if (Controles.Num() > 1 || Image % 2) return;
	const int32 N = Proches.Num();
	for (int32 k = 0; k < FMath::Min(N, 40); ++k)
	{
		const FPigeonVivant& D = Oiseaux[Proches[(int32)((Image / 2 * 40 + k) % N)]];
		if (D.Etat == 2 || !Lieux.IsValidIndex(D.Lieu) || FVector::DistSquared2D(D.P, Camille) > 1400.0 * 1400.0) continue;
		for (int32 l : Lieux[D.Lieu].Liens)
		{
			FLien& E = Liens[l];
			if (E.Etat != 0) continue;
			const TArray<FVector> Q = VCVol::Lien(Lieux[E.A].P, Lieux[E.B].P, E.Fleche, E.Haut, E.Rampe);
			FCollisionQueryParams Par(SCENE_QUERY_STAT(VCOiseaux), false);
			const int32 a = Lieux[E.A].bPerche ? 10 : 6, b = 64 - (Lieux[E.B].bPerche ? 10 : 6);
			FControle F;
			F.Lien = l;
			for (int32 s = 0; s < 8; ++s)
			{
				const FVector U = Q[a + (b - a) * s / 8] + FVector(0, 0, 14), V = Q[a + (b - a) * (s + 1) / 8] + FVector(0, 0, 14);
				F.H.Add(W->AsyncSweepByObjectType(EAsyncTraceType::Test, U, V, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(18.f), Par));
			}
			E.Etat = 1;
			Controles.Add(MoveTemp(F));
			return;
		}
	}
}

// ------------------------------------------------------------------ groupes en vol
void FVCOiseaux::CreeGroupes(UWorld* W)
{
	FActorSpawnParameters Par;
	Par.ObjectFlags |= RF_Transient;
	AActor* H = W->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Par);
	if (!H) return;
	Hote = H;
	USceneComponent* R = NewObject<USceneComponent>(H, TEXT("Racine"));
	R->SetMobility(EComponentMobility::Movable);
	H->SetRootComponent(R);
	R->RegisterComponent();
	for (int32 k = 0; k < 4; ++k)
	{
		Copies[k].Reset();
		UStaticMesh* M = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Ville/Modules/SM_%s.SM_%s"), FORMES[k], FORMES[k]));
		if (!M) continue;
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(H);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(M);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->SetNumCustomDataFloats(2);
		const TArray<FStaticMaterial>& Ms = M->GetStaticMaterials();
		for (int32 i = 0; i < Ms.Num(); ++i)
		{
			const FString N = FString(TEXT("MI_Oiseau_volpl_")) + Ms[i].MaterialSlotName.ToString();
			UMaterialInterface* Mi = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/Oiseaux/%s.%s"), *N, *N), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (!Mi) Mi = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Oiseaux/MI_Oiseau_volpl_plumage.MI_Oiseau_volpl_plumage"), nullptr, LOAD_NoWarn | LOAD_Quiet);
			if (Mi) C->SetMaterial(i, Mi);
		}
		C->SetupAttachment(R);
		C->RegisterComponent();
		Copies[k] = C;
		Poses[k].Reset();
	}
	for (const FVCBoucle& B : Boucles)
	{
		for (const FVCBoucle::FOiseau& O : B.Oiseaux) Poses[FMath::Clamp(O.Forme, 0, 1) + (B.bPigeon ? 0 : 2)].Add(FTransform::Identity);
	}
	for (int32 k = 0; k < 4; ++k) if (UInstancedStaticMeshComponent* C = Copies[k].Get()) C->AddInstances(Poses[k], false, true, false);
}

void FVCOiseaux::Groupes(UWorld* W, double Dt, const FVector2D& Oeil, const FVector2D& Reg, double CosChamp)
{
	if (!Boucles.Num()) return;
	if (!Hote.IsValid()) CreeGroupes(W);
	// pigeons et mouettes à part : chaque image si l'un des groupes est en vue, sinon une sur huit (les copies d'un même maillage partent ensemble à la carte graphique)
	bool bVu[2] = { false, false };
	for (int32 b = 0; b < Boucles.Num(); ++b)
	{
		const FVCBoucle& B = Boucles[b];
		AbsBoucle[b] = FMath::Fmod(AbsBoucle[b] + B.V * Dt, B.Tr.L);
		const FVector2D E = FVector2D(B.C) - Oeil;
		const double R = E.Size(), M = FMath::Max(B.A, B.B) + 600.0;
		bVu[B.bPigeon ? 0 : 1] |= R < M + 1200.0 || (R < 70000.0 && FVector2D::DotProduct(E, Reg) + M > CosChamp * R);
	}
	for (int32 g = 0; g < 2; ++g)
	{
		DtGroupes[g] += Dt;
		if (!bVu[g] && (Image + (uint64)(4 * g)) % 8 != 0) continue;
		const double Pd = DtGroupes[g];
		DtGroupes[g] = 0.0;
		int32 N[2] = { 0, 0 };
		for (int32 b = 0; b < Boucles.Num(); ++b)
		{
			const FVCBoucle& B = Boucles[b];
			if (B.bPigeon != (g == 0)) continue;
			for (int32 o = 0; o < B.Oiseaux.Num(); ++o)
			{
				const FVCBoucle::FOiseau& O = B.Oiseaux[o];
				FAile& A = Ailes[b][o];
				const int32 f = FMath::Clamp(O.Forme, 0, 1), k = f + 2 * g, i = N[f]++;
				if (!Poses[k].IsValidIndex(i)) continue;
				double X = (AbsBoucle[b] - O.Retard) / B.Tr.L;
				X = (X - FMath::FloorToDouble(X)) * 192.0;
				const int32 i0 = FMath::Min(191, (int32)X);
				const FRepere& R0 = Reperes[b][i0];
				const FRepere& R1 = Reperes[b][(i0 + 1) % 192];
				const double F = X - i0, Pente = FMath::Lerp(R0.Pente, R1.Pente, F);
				// battements par séries : le pigeon plane peu, la mouette plane presque tout le temps
				const double Per = B.bPigeon ? 3.2 + 1.8 * O.Phase : 7.0 + 6.0 * O.Phase;
				A.Horloge += Pd;
				if (A.Horloge > Per) A.Horloge = FMath::Fmod(A.Horloge, Per);
				const double H = A.Horloge / Per;
				const bool bBat = B.bPigeon ? H < .76 || Pente > .06 : H < .2 + FMath::Clamp(Pente * 5.0, -.12, .5);
				A.Ampl = FMath::FInterpTo(A.Ampl, bBat ? (B.bPigeon ? .7 : .8) : .04, Pd, B.bPigeon ? 9.0 : 4.0);
				A.Phase = FMath::Frac(A.Phase + Pd * (B.bPigeon ? 5.9 + .6 * O.Phase : 2.4 + .5 * O.Phase) * (A.Ampl > .1 ? 1.0 : .15));
				const FVector2D Cote = FVector2D(-R0.T.Y, R0.T.X).GetSafeNormal() * (1.0 - F) + FVector2D(-R1.T.Y, R1.T.X).GetSafeNormal() * F;
				const FVector P = FMath::Lerp(R0.P, R1.P, F) + FVector(Cote * O.Cote, O.Haut);
				const double Lacet = R0.Lacet + F * FMath::FindDeltaAngleDegrees(R0.Lacet, R1.Lacet);
				const FQuat Q = FRotator(FMath::RadiansToDegrees(FMath::Atan(Pente)) + 3.0, Lacet, FMath::Lerp(R0.Roulis, R1.Roulis, F)).Quaternion() * FQuat(FVector::ZAxisVector, -HALF_PI);
				Poses[k][i] = FTransform(Q, P, FVector(O.Echelle));
				if (UInstancedStaticMeshComponent* C = Copies[k].Get())
				{
					const float Cd[2] = { (float)(1.0 + A.Ampl), (float)A.Phase };
					C->SetCustomData(i, MakeArrayView(Cd, 2), false);
				}
			}
		}
		for (int32 k = 2 * g; k < 2 * g + 2; ++k)
		{
			if (UInstancedStaticMeshComponent* C = Copies[k].Get()) if (Poses[k].Num()) C->BatchUpdateInstancesTransforms(0, Poses[k], true, true, false);
		}
	}
}

// ------------------------------------------------------------------ image
/** Les gens par cases de 8 m autour de la caméra, pour ne regarder que les neuf cases voisines d'un oiseau. */
void FVCOiseaux::Range(const TArray<FVCOiseauxAgent>& Agents, const FVector2D& Oeil)
{
	Coin = Oeil - FVector2D(CASE * COTE * .5, CASE * COTE * .5);
	Debuts.Reset();
	Debuts.SetNumZeroed(COTE * COTE + 1);
	Ranges.SetNum(Agents.Num(), EAllowShrinking::No);
	const auto Case = [&](const FVector2D& P)
	{
		const int32 x = FMath::FloorToInt32((P.X - Coin.X) / CASE), y = FMath::FloorToInt32((P.Y - Coin.Y) / CASE);
		return x < 0 || y < 0 || x >= COTE || y >= COTE ? INDEX_NONE : y * COTE + x;
	};
	for (const FVCOiseauxAgent& G : Agents) { const int32 c = Case(G.Pos); if (c >= 0) ++Debuts[c + 1]; }
	for (int32 c = 0; c < COTE * COTE; ++c) Debuts[c + 1] += Debuts[c];
	TArray<int32, TInlineAllocator<COTE * COTE>> Ou;
	Ou.Append(Debuts.GetData(), COTE * COTE);
	for (int32 k = 0; k < Agents.Num(); ++k) { const int32 c = Case(Agents[k].Pos); if (c >= 0) Ranges[Ou[c]++] = k; }
}

/** Loin des yeux : un pigeon entouré de places prises est mis dans un coin où il aura au moins deux issues quand Camille arrivera. */
void FVCOiseaux::Reloge(const FVector2D& Oeil, const FVector2D& Reg, double CosChamp)
{
	const auto Cache = [&](const FVector& P)
	{
		const FVector2D E = FVector2D(P) - Oeil;
		const double R = E.Size();
		return R > PORTEE_SUIVI || (R > 6000.0 && !EnVue(E, R, Reg, CosChamp - .1));
	};
	for (int32 n = 0; n < 24 && Oiseaux.Num(); ++n)
	{
		const int32 i = CurseurReloge = (CurseurReloge + 1) % Oiseaux.Num();
		FPigeonVivant& D = Oiseaux[i];
		if (D.Etat == 2 || D.bProche || D.Lieu == INDEX_NONE || Lieux[D.Lieu].bPerche || Issues(D.Lieu) > 0 || !Cache(D.P)) continue;
		int32 Mieux = INDEX_NONE;
		double Dm = 6000.0 * 6000.0;
		for (int32 k = 0; k < Lieux.Num(); ++k)
		{
			const FLieu& L = Lieux[k];
			if (L.Qui != INDEX_NONE || L.bPerche || L.Liens.Num() < 2) continue;
			const double E = FVector::DistSquared2D(L.P, D.P);
			if (E < Dm && Issues(k) >= 2 && Cache(L.P)) { Dm = E; Mieux = k; }
		}
		if (Mieux == INDEX_NONE) return;
		Lieux[D.Lieu].Qui = INDEX_NONE;
		Lieux[Mieux].Qui = i;
		D.Lieu = Mieux;
		D.P = D.Cible = Lieux[Mieux].P;
		D.Etat = 0;
		D.V = D.Course = 0.0;
		D.Montre = -1;                                             // à reposer
		++NbReloges;
		return;
	}
}

/** Conduit un oiseau ; faux : il n'est plus à suivre de près. */
bool FVCOiseaux::Suit(FPigeonVivant& D, int32 i, const FVector2D& Oeil, const FVector2D& Reg, double CosChamp, const TArray<FVCOiseauxAgent>& Agents, FDoubleProperty* PEtat)
{
	const FVector2D E = FVector2D(D.P) - Oeil;
	const double R = E.Size();
	const bool bVu = EnVue(E, R, Reg, CosChamp);
	if (D.Etat != 2 && R > (bVu ? PORTEE_SUIVI : 4500.0)) return false;
	// les copies animées (à moins de 26 m) lisent la place de l'acteur à chaque image : ce qui bouge là y est donc conduit à chaque image
	int32 Pas;
	if (D.Etat == 2) Pas = R < 3000.0 || (bVu && R < 6000.0) ? 1 : bVu && R < 12000.0 ? 2 : 3;
	else if (D.Etat == 1) Pas = R < 3000.0 ? 1 : R < 6000.0 ? 3 : 6;
	else Pas = R < 6000.0 ? 3 : 8;
	if (Pas > 1 && (Image + (uint64)i) % (uint64)Pas != 0) return true;
	const double Pd = D.TPrec < 0.0 ? 0.0 : FMath::Clamp(T - D.TPrec, 0.0, .4);
	D.TPrec = T;
	// les gens assez proches de lui pour compter (posé et immobile : une fois sur trois images ; en marche aussi)
	Pres.Reset();
	if (R < PORTEE_AGENTS && (D.Etat == 2 ? T >= D.Guet || D.bAller || D.P.Z < 700.0 : Pas == 3 || (Image + (uint64)i) % 3 == 0 || (D.Depart > 0.0 && T >= D.Depart) || T >= D.Envie))
	{
		const int32 x = FMath::FloorToInt32((D.P.X - Coin.X) / CASE), y = FMath::FloorToInt32((D.P.Y - Coin.Y) / CASE);
		for (int32 b = FMath::Max(0, y - 1); b <= FMath::Min(COTE - 1, y + 1); ++b)
			for (int32 a = FMath::Max(0, x - 1); a <= FMath::Min(COTE - 1, x + 1); ++a)
				for (int32 k = Debuts[b * COTE + a]; k < Debuts[b * COTE + a + 1]; ++k) Pres.Add(Agents[Ranges[k]]);
	}
	if (D.Etat == 2)
	{
		// longue image : plusieurs pas, pour que la courbe et le freinage restent justes
		const int32 n = FMath::Clamp(FMath::CeilToInt(Pd / .034), 1, 12);
		for (int32 k = 0; k < n && D.Etat == 2; ++k) Vole(D, i, Pd / n, Pres);
	}
	else Sol(D, i, Pd, Pres);
	Pose(D, PEtat);
	return true;
}

void FVCOiseaux::Tick(UWorld* W, double Dt, const FVector& Oeil, const FVector& Regarde, double CosChamp, const TArray<FVCOiseauxAgent>& Agents, FDoubleProperty* PEtat)
{
	const double T0 = FPlatformTime::Seconds();
	T = W->GetTimeSeconds();
	++Image;
	Essais = 0;
	const FVCOiseauxAgent* Cam = Agents.FindByPredicate([](const FVCOiseauxAgent& G) { return G.bCamille; });
	const FVector2D O2(Oeil), Camille = Cam ? Cam->Pos : O2, Reg = FVector2D(Regarde).GetSafeNormal();
	OeilPrec = O2;
	Range(Agents, O2);
	Controle(W, FVector(Camille, 0.0));
	EnVol = 0;
	for (int32 i : Proches) EnVol += Oiseaux[i].Etat == 2;
	for (int32 k = Proches.Num() - 1; k >= 0; --k)
	{
		const int32 i = Proches[k];
		FPigeonVivant& D = Oiseaux[i];
		if (D.Lieu != INDEX_NONE && Suit(D, i, O2, Reg, CosChamp, Agents, PEtat)) continue;
		D.bProche = false;
		D.TPrec = -1.0;
		Proches.RemoveAtSwap(k);
	}
	// les autres, par seizièmes : ceux dont on s'approche ; première pose étalée
	int32 Reste = 16;
	for (int32 n = Oiseaux.Num() / 16 + 1; n > 0 && Reste > 0 && Oiseaux.Num(); --n)
	{
		const int32 i = Curseur = (Curseur + 1) % Oiseaux.Num();
		FPigeonVivant& D = Oiseaux[i];
		if (D.bProche || D.Lieu == INDEX_NONE) continue;
		if (D.Montre < 0) { D.Code = 0.0; Pose(D, PEtat); --Reste; }
		const FVector2D E = FVector2D(D.P) - O2;
		const double R = E.Size();
		if (R < 4000.0 || (R < PORTEE_SUIVI - 500.0 && EnVue(E, R, Reg, CosChamp))) { D.bProche = true; Proches.Add(i); }
	}
	if (Image % 8 == 0) Reloge(O2, Reg, CosChamp);
	const double T1 = FPlatformTime::Seconds();
	Groupes(W, Dt, O2, Reg, CosChamp);
	const double T2 = FPlatformTime::Seconds(), Ms = 1000.0 * (T2 - T0);
	MsMoy = MsMoy <= 0.0 ? Ms : FMath::Lerp(MsMoy, Ms, .02);
	MsGroupes = MsGroupes <= 0.0 ? 1000.0 * (T2 - T1) : FMath::Lerp(MsGroupes, 1000.0 * (T2 - T1), .02);
	if (Image > 120) { MsMax = FMath::Max(MsMax, Ms); NbPics += Ms > .5; }
}

FString FVCOiseaux::Bilan() const
{
	int32 Sol = 0, Perches = 0, Marche = 0, Sans = 0;
	for (const FPigeonVivant& D : Oiseaux)
	{
		if (!D.A.IsValid()) continue;
		if (D.Lieu == INDEX_NONE) { ++Sans; continue; }
		Sol += D.Etat != 2;
		Marche += D.Etat == 1;
		Perches += D.Etat != 2 && Lieux[D.Lieu].bPerche;
	}
	int32 Volants = 0;
	for (const FVCBoucle& B : Boucles) Volants += B.Oiseaux.Num();
	return FString::Printf(TEXT("{\"actif\": %d, \"donnees\": %d, \"lieux\": %d, \"trajets\": %d, \"boucles\": %d, \"oiseaux_en_groupe\": %d, \"pigeons_poses\": %d, \"dont_perches\": %d, \"dont_en_marche\": %d, \"sans_lieu\": %d, ")
		TEXT("\"pigeons_en_vol\": %d, \"vols\": %lld, \"vitesse_max_ms\": %.2f, \"acceleration_max_ms2\": %.1f, \"attentes_pour_laisser_passer\": %lld, \"demi_tours\": %lld, \"ecarts_a_pied\": %lld, ")
		TEXT("\"envols_sans_issue\": %lld, \"dont_places_prises\": %lld, \"dont_gens_autour\": %lld, \"allers_retours\": %lld, \"reloges_au_loin\": %lld, \"poses_sous_quelqu_un\": %lld, \"images_dans_quelqu_un\": %lld, \"dont_a_l_envol\": %lld, \"dont_a_l_arret\": %lld, \"trajets_libres_en_jeu\": %lld, \"trajets_encombres_en_jeu\": %lld, \"groupes_masques\": %d, \"suivis_de_pres\": %d, \"ms_moyen\": %.4f, \"ms_groupes\": %.4f, \"ms_max\": %.3f, \"images_sur_0_5_ms\": %lld}"),
		CVarOiseaux.GetValueOnGameThread(), (int32)bBon, Lieux.Num(), Liens.Num(), Boucles.Num(), Volants, Sol, Perches, Marche, Sans, EnVol, NbVols, VMax / 100.0, AMax / 100.0, NbAttentes, NbDemiTours, NbEcarts,
		NbSansIssue, NbPrises, NbGenes, NbAllers, NbReloges, NbSousPieds, NbContacts, NbContactsEnvol, NbContactsArret, NbLiensLibres, NbLiensEncombres, Masques.Num(), Proches.Num(), MsMoy, MsGroupes, MsMax, NbPics);
}
