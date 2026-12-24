// Voitures et calèches qui se voient toutes : voir VCTrafic.h et docs/UNREAL.md, « Circulation sans recouvrement ».
#include "VCTrafic.h"

#include "VCFouleSousSysteme.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UObject/UnrealType.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCTrafic, Log, All);

static TAutoConsoleVariable<int32> CVarTrafic(TEXT("vc.trafic"), 1, TEXT("Circulation : 1 voitures et calèches se voient toutes (place réservée devant, carrefours pris en entier, aucun recouvrement) ; 0 ancienne règle (boîte devant le capot, passage en force après 15 s)."));
static TAutoConsoleVariable<int32> CVarTraficMesure(TEXT("vc.trafic.mesure"), 0, TEXT("Circulation : 1 relève deux fois par seconde recouvrements, arrêts et vitesses (vc.trafic.bilan) ; 0 rien."));

namespace
{
	constexpr double ARRET_PIETON = 190.0;                                      // VCFouleSousSysteme.cpp, MARGE_VOITURE
	constexpr double CAISSE_CALECHE = 245.0, MULE_LARGE = 42.0;                  // trafic.py, CALECHE
	constexpr double FOULEE_MULE_T = 150.0;                                     // foule.py

	/** Chemins de piétons qui traversent une voie, écrits par foule.py (trafic.ecrit_passages) ; sans le fichier, seuls les carrefours restent dégagés. */
	void LitPassages(std::vector<VCTrafic::FVoie>& Out)
	{
		FString J;
		TSharedPtr<FJsonObject> O;
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (FFileHelper::LoadFileToString(J, *(FPaths::ProjectDir() / TEXT("Data/trafic.json")))
			&& FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(J), O) && O.IsValid() && O->TryGetArrayField(TEXT("passages"), L))
		{
			for (const TSharedPtr<FJsonValue>& Vj : *L)
			{
				const TArray<TSharedPtr<FJsonValue>>& P = Vj->AsArray();
				if (P.Num() == 4) Out.push_back({ { P[0]->AsNumber(), P[1]->AsNumber() }, { P[2]->AsNumber(), P[3]->AsNumber() } });
			}
		}
		UE_LOG(LogVCTrafic, Log, TEXT("passages de piétons : %d"), (int32)Out.size());
		if (Out.empty()) Out.push_back({ { 0.0, 0.0 }, { 0.0, 0.0 } });      // ne pas relire à chaque recensement
	}

	FString Champ(const TCHAR* Nom, double V, int32 Dec) { return FString::Printf(TEXT("\"%s\": %.*f"), Nom, Dec, V); }
}

void FVCTrafic::Remise()
{
	Temps = TempsMax = 0.0;
	NbImages = 0;
	Dedans.Reset();
	DedansPietons.Reset();
	NbVoitVoit = NbVoitCal = NbCalCal = NbPietonsArret = NbReleves = NbVitesses = 0;
	SommeVitesses = ArretMax = 0.0;
	Longs.Reset();
	Exemples.Reset();
	Reseau.NbEssais = Reseau.NbTests = Reseau.NbRefus = Reseau.NbDegages = 0;
}

bool UVCFouleSousSysteme::TraficActif() const { return CVarTrafic.GetValueOnGameThread() != 0 && Natif() && PDistV && PVitesseV; }

/** Après chaque recensement (cases chargées ou parties) et chaque changement de vc.trafic : véhicules à suivre, à oublier. */
void UVCFouleSousSysteme::RecenseTrafic()
{
	if (!Trafic.IsValid()) Trafic = MakeShared<FVCTrafic>();
	FVCTrafic& T = *Trafic;
	T.bActif = TraficActif();
	for (FVoiture& V : Voitures) V.Suivi = nullptr;
	if (!T.bActif)
	{
		for (auto& Kv : T.Par) if (AActor* A = Kv.Value->Acteur.Get(); A && Kv.Value->bCache) A->SetActorHiddenInGame(false);
		T.Par.Reset();
		T.Reseau = VCTrafic::FTrafic();
		return;
	}
	if (T.Reseau.Passages.empty()) LitPassages(T.Reseau.Passages);
	for (auto& Kv : T.Par) Kv.Value->bVu = false;
	for (FVoiture& V : Voitures)
	{
		const AActor* A = V.Acteur.Get();
		const TUniquePtr<FVCTraficVehicule>* S = A ? T.Par.Find(A) : nullptr;
		if (S && (*S)->Acteur.Get() == A) { (*S)->bVu = true; V.Suivi = S->Get(); }
	}
	for (auto It = T.Par.CreateIterator(); It; ++It)
	{
		if (It.Value()->bVu) continue;
		T.Reseau.Retire(It.Value()->Ve);
		It.RemoveCurrent();
	}
	TArray<FVoiture*> Nouveaux;
	for (FVoiture& V : Voitures)
	{
		AActor* A = V.Acteur.Get();
		if (!A || V.Suivi || !V.Chemin || !V.Corps) continue;
		const int32 n = V.Chemin->GetNumberOfSplinePoints();
		if (n < 11 || V.Chemin->GetSplineLength() < 1000.f) continue;      // pas un circuit de foule.py
		FBox B(ForceInit);
		for (UActorComponent* C : A->GetComponents())
		{
			const UInstancedStaticMeshComponent* I = C && C->GetFName() == TEXT("Caisse") ? Cast<UInstancedStaticMeshComponent>(C) : nullptr;
			if (I && I->GetStaticMesh()) B = I->GetStaticMesh()->GetBoundingBox();      // maillage tourné de -90 degrés : son avant est +Y
		}
		if (!B.IsValid || B.Max.Y - B.Min.Y < 100.0) continue;
		TUniquePtr<FVCTraficVehicule> S = MakeUnique<FVCTraficVehicule>();
		S->Acteur = A;
		S->bVu = true;
		S->Ve.Id = T.ProchainId++;
		std::vector<VCTrafic::FP> Pts;
		std::vector<int> Zone;
		for (int32 i = 0; i < n; ++i)
		{
			const FVector P = V.Chemin->GetLocationAtSplinePoint(i, ESplineCoordinateSpace::World);
			Pts.push_back({ P.X, P.Y });
			if (V.Chemin->GetScaleAtSplinePoint(i).X > 0.5) Zone.push_back(i);
			S->Z = P.Z;
		}
		S->Ve.Ch.Prepare(Pts, Zone);
		VCTrafic::FGabarit G;
		const double W = FMath::Max(FMath::Abs(B.Min.X), FMath::Abs(B.Max.X));
		if (V.Mule)
		{
			G.N = 2;
			G.P[0] = { B.Min.Y, CAISSE_CALECHE, W };
			G.P[1] = { CAISSE_CALECHE, FMath::Max(B.Max.Y, 515.0), MULE_LARGE };
			G.Ea = -120.0;
			G.Eb = 355.0;
			V.DemiLong = (float)-B.Min.Y;                                 // pour SondeVoiture et les marcheurs : l'avant est le nez de la mule
			V.Avant = (float)(G.P[1].Av + B.Min.Y);
		}
		else
		{
			G.P[0] = { B.Min.Y, B.Max.Y, W };
			G.Eb = 0.29 * (B.Max.Y - B.Min.Y);
			G.Ea = -G.Eb;
		}
		S->Ve.Regle(G);
		S->Ve.Vnom = FMath::Max(0.0, PVitesseV->GetPropertyValue_InContainer(A));
		S->Ve.Arret = PTempsArretV ? PTempsArretV->GetPropertyValue_InContainer(A) : 2.0;
		S->Ve.D = FMath::Clamp(FMath::Fmod(PDistV->GetPropertyValue_InContainer(A), S->Ve.Ch.L), 0.0, S->Ve.Ch.L - 1.0);
		V.Suivi = S.Get();
		T.Reseau.Declare(S->Ve.Ch);
		T.Par.Add(A, MoveTemp(S));
		Nouveaux.Add(&V);
	}
	for (FVoiture* V : Nouveaux) EntreTrafic(*V);
}

/** Met un véhicule en circulation à sa distance, ou à la première place libre plus loin (à plus de 7 m de Camille) ; caché s'il n'y en a pas. */
void UVCFouleSousSysteme::EntreTrafic(FVoiture& V)
{
	FVCTraficVehicule& S = *V.Suivi;
	AActor* A = V.Acteur.Get();
	const double D0 = S.Ve.D;
	const FVector2D Pc(Pion.X, Pion.Y);
	const bool bC = bPion;
	const bool bOk = Trafic->Reseau.Ajoute(S.Ve, [Pc, bC](const VCTrafic::FP& P) { return !bC || FVector2D::DistSquared(FVector2D(P.X, P.Y), Pc) > 700.0 * 700.0; });
	S.ProchainEssai = GetWorld()->GetTimeSeconds() + 1.0;
	if (bOk && S.Ve.D != D0) ++Trafic->NbDeplaces;
	if (bOk == S.bCache)                                                  // l'état change : caché, ou de nouveau visible
	{
		S.bCache = !bOk;
		A->SetActorHiddenInGame(!bOk);
		if (!bOk)
		{
			if (UPrimitiveComponent* C = V.Volume.Get()) { V.bCollision = false; C->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
			UE_LOG(LogVCTrafic, Log, TEXT("%s : aucune place sur son circuit, caché"), *A->GetName());
		}
	}
	S.DEcrit = S.Ve.D;
	PDistV->SetPropertyValue_InContainer(A, S.Ve.D);
	if (bOk) PoseTrafic(V, 0.0);
}

void UVCFouleSousSysteme::TickTrafic(double Dt)
{
	if (!Trafic.IsValid() || Trafic->bActif != TraficActif()) RecenseTrafic();
	FVCTrafic& T = *Trafic;
	T.Temps += T.TempsImage;
	T.TempsMax = FMath::Max(T.TempsMax, T.TempsImage);
	T.TempsImage = 0.0;
	++T.NbImages;
	const double Maintenant = GetWorld()->GetTimeSeconds();
	T.Reseau.T = Maintenant;
	if (CVarTraficMesure.GetValueOnGameThread() != 0 && Maintenant >= T.ProchainReleve)
	{
		MesureTrafic(FMath::Clamp(Maintenant - T.ProchainReleve + 0.5, 0.0, 2.0));
		T.ProchainReleve = Maintenant + 0.5;
	}
}

/** Conduite d'un véhicule : remplace AvanceVoiture et AppliqueVoiture. */
void UVCFouleSousSysteme::AvanceTrafic(int32 Vi, double Dt)
{
	FVoiture& V = Voitures[Vi];
	AActor* A = V.Acteur.Get();
	if (!A || !V.Suivi || Dt <= 0.0) return;
	const double T0 = FPlatformTime::Seconds();
	FVCTraficVehicule& S = *V.Suivi;
	const double D = PDistV->GetPropertyValue_InContainer(A);
	if (FMath::Abs(D - S.DEcrit) > 1.0)                                   // un script d'essai l'a déplacé
	{
		Trafic->Reseau.Retire(S.Ve);
		S.Ve.D = FMath::Clamp(FMath::Fmod(D, S.Ve.Ch.L), 0.0, S.Ve.Ch.L - 1.0);
		EntreTrafic(V);
	}
	if (!S.Ve.Dedans())
	{
		if (Trafic->Reseau.T >= S.ProchainEssai) EntreTrafic(V);
		if (!S.Ve.Dedans()) { V.Vit = FVector2D::ZeroVector; return; }
	}
	S.Ve.Vnom = FMath::Max(0.0, PVitesseV->GetPropertyValue_InContainer(A));
	double Libre = 1e9;
	if (V.Gap < 1e8) Libre = FMath::Max(0.0, V.Gap - ARRET_PIETON);
	Trafic->Reseau.Avance(S.Ve, Dt, Libre);
	if (S.Ve.Arrete > VCTrafic::COINCE)                                    // blocage en boucle : replacé plus loin, si ni le départ ni l'arrivée ne se voient
	{
		const auto Cache = [this](const VCTrafic::FP& P) { double L = 0.0; return !DansLeChamp(FVector2D(P.X, P.Y), L) ? L > 3000.0 : L > 25000.0; };
		VCTrafic::FP C, U;
		S.Ve.Pose(S.Ve.D, C, U);
		if (Cache(C)) Trafic->Reseau.Degage(S.Ve, Cache);
	}
	S.DEcrit = S.Ve.D;
	PDistV->SetPropertyValue_InContainer(A, S.Ve.D);
	V.DPrec = S.Ve.D;
	V.bDPrec = true;
	V.bFile = S.Ve.Bloqueur >= 0;
	V.bReprend = false;
	V.Retenue = S.Ve.Vnom > 1.0 ? FMath::Clamp(1.0 - S.Ve.V / S.Ve.Vnom, 0.0, 1.0) : 1.0;
	PoseTrafic(V, Dt);
	RegleCollision(V.Volume.Get(), V.bCollision, V.PosPrec, V.Collision);
	Trafic->TempsImage += FPlatformTime::Seconds() - T0;
}

/** Pose d'après la seule distance (essieu arrière et point avant sur le chemin) : c'est l'emprise qui a été réservée. */
void UVCFouleSousSysteme::PoseTrafic(FVoiture& V, double Dt)
{
	FVCTraficVehicule& S = *V.Suivi;
	VCTrafic::FP C, U;
	S.Ve.Pose(S.Ve.D, C, U);
	const FVector P(C.X, C.Y, S.Z);
	const FRotator R(0.0, FMath::RadiansToDegrees(FMath::Atan2(U.Y, U.X)), 0.0);
	if (!V.Corps->GetComponentLocation().Equals(P, 0.02) || !V.Corps->GetComponentRotation().Equals(R, 0.02))
	{
		V.Corps->SetWorldLocationAndRotation(P, R, false, nullptr, ETeleportType::TeleportPhysics);
	}
	V.PosPrec = FVector2D(C.X, C.Y);
	V.bPos = true;
	V.Vit = FVector2D(U.X, U.Y) * S.Ve.V;
	const double Vise = FMath::Clamp(S.Ve.V / 80.0, 0.0, 1.0);
	double Marche = Vise;
	if (PMarcheV)
	{
		AActor* A = V.Acteur.Get();
		Marche = FMath::FInterpTo(PMarcheV->GetPropertyValue_InContainer(A), Vise, Dt, 3.0);
		PMarcheV->SetPropertyValue_InContainer(A, Marche);
	}
	if (V.Mule)
	{
		const double N = FMath::Max(1.0, (double)FMath::RoundToInt(S.Ve.Ch.L / FOULEE_MULE_T));
		V.Mule->SetCustomPrimitiveDataFloat(0, (float)(S.Ve.D * N / S.Ve.Ch.L));
		V.Mule->SetCustomPrimitiveDataFloat(1, (float)Marche);
	}
}

/** Relevé, quelle que soit la règle : emprises réelles telles qu'affichées (position et cap du corps), deux à deux dans une grille ; piétons dans un
 *  véhicule arrêté ; arrêts ; vitesses. */
void UVCFouleSousSysteme::MesureTrafic(double Ecoule)
{
	FVCTrafic& T = *Trafic;
	++T.NbReleves;
	constexpr double M = 1100.0;
	const auto CaseM = [](const FVector2D& P) { return FIntPoint(FMath::FloorToInt(P.X / 1100.0), FMath::FloorToInt(P.Y / 1100.0)); };
	TArray<VCTrafic::FStation> E;
	E.SetNum(Voitures.Num());
	TMap<FIntPoint, TArray<int32>> Gr;
	for (int32 i = 0; i < Voitures.Num(); ++i)
	{
		FVoiture& V = Voitures[i];
		const AActor* A = V.Acteur.Get();
		E[i].N = 0;
		if (!A || !V.Corps || A->IsHidden()) continue;
		const double Vt = V.Vit.Size();
		V.TArret = Vt < 5.0 ? V.TArret + Ecoule : 0.0;
		T.ArretMax = FMath::Max(T.ArretMax, V.TArret);
		if (V.TArret > 60.0) T.Longs.Add(A);
		T.SommeVitesses += Vt;
		++T.NbVitesses;
		const FVector P = V.Corps->GetComponentLocation(), F = V.Corps->GetForwardVector();
		VCTrafic::FGabarit G;
		if (V.Suivi) G = V.Suivi->Ve.G;
		else if (V.Mule) { G.N = 2; G.P[0] = { -229.0, 245.0, 95.0 }; G.P[1] = { 245.0, 515.0, 42.0 }; }
		else G.P[0] = { -V.DemiLong, V.DemiLong, 105.0 };
		E[i].N = G.N;
		for (int32 k = 0; k < G.N; ++k)
		{
			const double Mi = 0.5 * (G.P[k].Ar + G.P[k].Av);
			E[i].B[k] = { P.X + F.X * Mi, P.Y + F.Y * Mi, F.X, F.Y, 0.5 * (G.P[k].Av - G.P[k].Ar) - 2.0, G.P[k].W - 2.0 };
		}
		E[i].X = P.X + F.X * 0.5 * (G.P[G.N - 1].Av + G.P[0].Ar);
		E[i].Y = P.Y + F.Y * 0.5 * (G.P[G.N - 1].Av + G.P[0].Ar);
		E[i].R = 0.5 * (G.P[G.N - 1].Av - G.P[0].Ar) + 100.0;
		Gr.FindOrAdd(CaseM(FVector2D(E[i].X, E[i].Y))).Add(i);
	}
	TSet<uint64> Ici;
	for (int32 i = 0; i < E.Num(); ++i)
	{
		if (!E[i].N) continue;
		const FIntPoint C = CaseM(FVector2D(E[i].X, E[i].Y));
		for (int32 dx = -1; dx <= 1; ++dx) for (int32 dy = -1; dy <= 1; ++dy)
		{
			const TArray<int32>* L = Gr.Find(FIntPoint(C.X + dx, C.Y + dy));
			if (!L) continue;
			for (int32 j : *L)
			{
				if (j <= i || !VCTrafic::Touche(E[i], E[j])) continue;
				const uint32 Ia = Voitures[i].Acteur->GetUniqueID(), Ib = Voitures[j].Acteur->GetUniqueID();
				const uint64 Cle = Ia < Ib ? ((uint64)Ia << 32) | Ib : ((uint64)Ib << 32) | Ia;
				Ici.Add(Cle);
				if (T.Dedans.Contains(Cle)) continue;
				const int32 Nc = (Voitures[i].Mule != nullptr) + (Voitures[j].Mule != nullptr);
				++(Nc == 0 ? T.NbVoitVoit : Nc == 1 ? T.NbVoitCal : T.NbCalCal);
				if (T.Exemples.Num() < 20) T.Exemples.Add(FString::Printf(TEXT("[\"%s\", \"%s\", %.0f, %.0f]"), *Voitures[i].Acteur->GetName(), *Voitures[j].Acteur->GetName(), E[i].X, E[i].Y));
			}
		}
	}
	T.Dedans = MoveTemp(Ici);
	TSet<uint64> Pie;
	for (const FGroupe& G : Groupes)
	{
		for (const FMembre& Me : G.Membres)
		{
			const AActor* A = Me.Acteur.Get();
			if (!A || !Me.bPosConnue || A->IsHidden()) continue;
			const FIntPoint C = CaseM(Me.Pos);
			VCTrafic::FStation Q;
			Q.X = Me.Pos.X; Q.Y = Me.Pos.Y; Q.R = 20.0;
			Q.B[0] = { Me.Pos.X, Me.Pos.Y, 1.0, 0.0, 12.0, 12.0 };
			for (int32 dx = -1; dx <= 1; ++dx) for (int32 dy = -1; dy <= 1; ++dy)
			{
				const TArray<int32>* L = Gr.Find(FIntPoint(C.X + dx, C.Y + dy));
				if (!L) continue;
				for (int32 j : *L)
				{
					if (Voitures[j].Vit.SizeSquared() > 100.0 || !VCTrafic::Touche(Q, E[j])) continue;
					const uint64 Cle = ((uint64)Voitures[j].Acteur->GetUniqueID() << 32) | A->GetUniqueID();
					Pie.Add(Cle);
					if (!T.DedansPietons.Contains(Cle)) ++T.NbPietonsArret;
				}
			}
		}
	}
	T.DedansPietons = MoveTemp(Pie);
}

FString UVCFouleSousSysteme::EtatTrafic(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (!S || !S->Trafic.IsValid()) return TEXT("{}");
	const FVCTrafic& T = *S->Trafic;
	int32 Caches = 0, Arretes = 0, Caleches = 0;
	for (const FVoiture& V : S->Voitures)
	{
		Caleches += V.Mule != nullptr;
		Caches += V.Suivi && V.Suivi->bCache;
		Arretes += V.TArret > 60.0;
	}
	TArray<FString> L;
	L.Add(FString::Printf(TEXT("\"trafic\": %d, \"mesure\": %d, \"releves\": %lld"), (int32)T.bActif, CVarTraficMesure.GetValueOnGameThread(), T.NbReleves));
	L.Add(FString::Printf(TEXT("\"voitures\": %d, \"caleches\": %d, \"caches_sans_place\": %d, \"departs_deplaces\": %lld"), S->Voitures.Num() - Caleches, Caleches, Caches, T.NbDeplaces));
	L.Add(FString::Printf(TEXT("\"recouvrements\": {\"voiture_voiture\": %lld, \"voiture_caleche\": %lld, \"caleche_caleche\": %lld}"), T.NbVoitVoit, T.NbVoitCal, T.NbCalCal));
	L.Add(FString::Printf(TEXT("\"recouvrements_en_cours\": %d, \"pietons_dans_un_vehicule_arrete\": %lld"), T.Dedans.Num(), T.NbPietonsArret));
	L.Add(FString::Printf(TEXT("\"arretes_plus_de_60_s\": %d, \"arretes_plus_de_60_s_en_ce_moment\": %d"), T.Longs.Num(), Arretes));
	L.Add(Champ(TEXT("arret_le_plus_long_s"), T.ArretMax, 1));
	L.Add(Champ(TEXT("vitesse_moyenne_ms"), T.NbVitesses ? T.SommeVitesses / T.NbVitesses / 100.0 : 0.0, 2));
	L.Add(Champ(TEXT("ms_moyen"), T.NbImages ? 1000.0 * T.Temps / T.NbImages : 0.0, 4));
	L.Add(Champ(TEXT("ms_max"), 1000.0 * T.TempsMax, 4));
	L.Add(FString::Printf(TEXT("\"demandes\": %lld, \"refus\": %lld, \"degages\": %lld"), (int64)T.Reseau.NbEssais, (int64)T.Reseau.NbRefus, (int64)T.Reseau.NbDegages));
	L.Add(FString::Printf(TEXT("\"exemples\": [%s]"), *FString::Join(T.Exemples, TEXT(", "))));
	return TEXT("{") + FString::Join(L, TEXT(", ")) + TEXT("}");
}

void UVCFouleSousSysteme::RemiseAZeroTrafic(const UObject* Contexte)
{
	UWorld* W = Contexte ? Contexte->GetWorld() : nullptr;
	UVCFouleSousSysteme* S = W ? W->GetSubsystem<UVCFouleSousSysteme>() : nullptr;
	if (S && S->Trafic.IsValid()) S->Trafic->Remise();
}

static FAutoConsoleCommandWithWorldAndArgs CmdBilanTrafic(TEXT("vc.trafic.bilan"),
	TEXT("Circulation : écrit le bilan dans le journal et dans Saved/Trafic/bilan_<vc.trafic>.json. Avec l'argument 0 : remet les compteurs à zéro. (vc.trafic.mesure 1 d'abord)"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* W)
	{
		if (Args.Num() && Args[0] == TEXT("0")) { UVCFouleSousSysteme::RemiseAZeroTrafic(W); return; }
		const FString J = UVCFouleSousSysteme::EtatTrafic(W);
		UE_LOG(LogVCTrafic, Display, TEXT("%s"), *J);
		FFileHelper::SaveStringToFile(J, *(FPaths::ProjectSavedDir() / TEXT("Trafic") / FString::Printf(TEXT("bilan_%d.json"), CVarTrafic.GetValueOnGameThread())), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}));
