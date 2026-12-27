// Métiers de la rue (chantier M7) : voir VCMetiers.h et docs/UNREAL.md.
#include "VCMetiers.h"
#include "VCRegard.h"

#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "UObject/UObjectGlobals.h"
#include "GameFramework/Actor.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCMetiers, Log, All);

static TAutoConsoleVariable<int32> CVarMetiers(TEXT("vc.metiers"), 1, TEXT("M7 : serveurs, livreurs, balayeurs (VCMetiers) ; 0 : figés."));
static TAutoConsoleVariable<float> CVarMetiersCamille(TEXT("vc.metiers.camille"), 110.f, TEXT("M7 : distance (cm) gardée entre l'axe d'un métier qui marche et Camille (corps compris)."));
extern TAutoConsoleVariable<int32> CVarLot2;           // VCFouleSousSysteme.cpp : évitement, lot 2
extern TAutoConsoleVariable<int32> CVarLot3;           // VCVivant.cpp : quartier vivant, lot 3
static TAutoConsoleVariable<int32> CVarMetiersIK(TEXT("vc.metiers.ik"), 1, TEXT("M7 : bras des métiers amenés sur les objets tenus (IK) ; 0 : clip seul."));

namespace
{
	const FName E_Porte("porte"), E_Aller("aller"), E_TourneTable("tourne_table"), E_Sert("sert"), E_TourneRetour("tourne_retour"), E_Retour("retour");
	const FName E_Charge("charge"), E_Bascule("bascule"), E_Pousse("pousse"), E_Redresse("redresse"), E_Livre("livre"), E_BasculeTire("bascule_tire"),
		E_DemiTour("demi_tour"), E_Tire("tire"), E_DemiTour2("demi_tour2"), E_Redresse2("redresse2");
	const FName E_PousseC("pousse_chariot"), E_Lache("lache"), E_Prend("prend"), E_Revient("revient"), E_Coups("coups"), E_AvanceB("avance_balai"),
		E_Range("range"), E_Saisit("saisit"), E_DemiTourB("demi_tour_b"), E_DemiTourB2("demi_tour_b2");

	FVector2D V2(const FVector& V) { return FVector2D(V.X, V.Y); }
	float Lisse(float X) { X = FMath::Clamp(X, 0.f, 1.f); return X * X * (3.f - 2.f * X); }
	float Rampe(float T, float A, float B) { return Lisse((T - A) / FMath::Max(B - A, 1e-3f)); }
	float LacetDe(const FVector2D& D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }
	FVector Devant(float L) { const float R = FMath::DegreesToRadians(L); return FVector(FMath::Cos(R), FMath::Sin(R), 0.f); }
	FVector Droite(float L) { const float R = FMath::DegreesToRadians(L); return FVector(-FMath::Sin(R), FMath::Cos(R), 0.f); }
	/** Rotation d'un accessoire dont l'avant (+Y du maillage) regarde le lacet L, puis incliné de T degrés autour de son X (haut vers -Y). */
	FQuat RotObjet(float L, float T = 0.f) { return FQuat(FRotator(0.f, L - 90.f, 0.f)) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(T)); }
	FVector Vec(const TArray<TSharedPtr<FJsonValue>>& A) { return A.Num() >= 3 ? FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()) : FVector::ZeroVector; }

	// accessoires (repères de tools/export_accessoires.py, en cm d'Unreal : y de Blender inversé)
	const FVector POIGNEE_DIABLE(17.f, 0.f, 112.f);         // ± x
	const float DIABLE_POUSSE = 126.f, INCL_POUSSE = 45.f;   // essieu devant le corps ; inclinaison
	const float MAIN_DOS = 30.f, DIABLE_TIRE = 93.f, MAIN_TIRE_Z = 80.f;
	// (lot 3) l'essieu s'arrête 32 cm plus tôt devant la porte (à 45 cm d'elle au lieu de 13) : la bavette (24 cm devant l'essieu) et la pile
	// (36 cm) restent dehors, à 9 cm de la porte au plus près ; la pile reste sur le diable tout le cycle (elle ne sort plus du véhicule et
	// n'entre plus par la porte fermée)
	const float RETRAIT_PORTE = 32.f;
	const FVector POIGNEE_CHARIOT(22.f, -45.f, 98.f);
	const float CHARIOT_AVANT = 85.f;
	const FVector BALAI_BAS(0.f, 0.f, 11.f), BALAI_HAUT(0.f, -102.5f, 113.5f);
	FVector SurManche(float T) { return BALAI_BAS + (BALAI_HAUT - BALAI_BAS) * T; }
}

// ------------------------------------------------------------------ trajets

void FVCMetiers::FTrajet::Fin()
{
	S.SetNum(P.Num());
	if (P.Num()) S[0] = 0.0;
	for (int32 i = 1; i < P.Num(); ++i) S[i] = S[i - 1] + FVector2D::Distance(V2(P[i]), V2(P[i - 1]));
	if (bBoucle && P.Num() > 1)
	{
		const FVector P0 = P[0];                     // (copie : on n'ajoute pas un élément du tableau à lui-même)
		P.Add(P0);
		const double S0 = S.Last() + FVector2D::Distance(V2(P0), V2(P[P.Num() - 2]));
		S.Add(S0);
		if (Marges.Num()) { const FVector2D M0 = Marges[0]; Marges.Add(M0); }
	}
}

FVector FVCMetiers::FTrajet::Au(double D, FVector2D* Dir, FVector2D* Marge) const
{
	if (P.Num() < 2) { if (Dir) *Dir = FVector2D(1, 0); return P.Num() ? P[0] : FVector::ZeroVector; }
	const double L = Long();
	D = bBoucle ? FMath::Fmod(FMath::Fmod(D, L) + L, L) : FMath::Clamp(D, 0.0, L);
	int32 Lo = 0, Hi = S.Num() - 1;
	while (Hi - Lo > 1) { const int32 M = (Lo + Hi) / 2; if (S[M] <= D) Lo = M; else Hi = M; }
	const double T = (D - S[Lo]) / FMath::Max(S[Hi] - S[Lo], 1e-6);
	if (Dir) *Dir = (V2(P[Hi]) - V2(P[Lo])).GetSafeNormal();
	if (Marge) *Marge = Marges.IsValidIndex(Hi) ? FMath::Lerp(Marges[Lo], Marges[Hi], (float)T) : FVector2D::ZeroVector;
	return FMath::Lerp(P[Lo], P[Hi], T);
}

// ------------------------------------------------------------------ chargement

FVCMetiers::~FVCMetiers()
{
	for (FOuvrier& O : Ouvriers) Lacher(O);
}

void FVCMetiers::Charger()
{
	if (bLu) return;
	bLu = true;
	FString Texte;
	const FString F = FPaths::Combine(FPaths::ProjectDir(), TEXT("Data"), TEXT("metiers.json"));
	if (!FFileHelper::LoadFileToString(Texte, *F)) { UE_LOG(LogVCMetiers, Log, TEXT("pas de %s : aucun métier"), *F); return; }
	TSharedPtr<FJsonObject> Racine;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Texte), Racine) || !Racine.IsValid()) return;
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!Racine->TryGetArrayField(TEXT("metiers"), L)) return;
	auto Trajet = [](const TArray<TSharedPtr<FJsonValue>>& Pts, const TArray<TSharedPtr<FJsonValue>>* Mg, bool bBoucle)
	{
		FTrajet T;
		for (const TSharedPtr<FJsonValue>& V : Pts) T.P.Add(Vec(V->AsArray()));
		if (Mg) for (const TSharedPtr<FJsonValue>& V : *Mg) { const auto& A = V->AsArray(); T.Marges.Add(FVector2D(A[0]->AsNumber(), A[1]->AsNumber())); }
		T.bBoucle = bBoucle;
		T.Fin();
		return T;
	};
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const TSharedPtr<FJsonObject> M = V->AsObject();
		FOuvrier O;
		O.Id = (int32)M->GetNumberField(TEXT("id"));
		const FString G = M->GetStringField(TEXT("genre"));
		O.Genre = G == TEXT("serveur") ? EGenre::Serveur : G == TEXT("livreur") ? EGenre::Livreur : EGenre::Balayeur;
		O.Nom = M->GetStringField(TEXT("acteur"));
		O.bFemme = M->GetStringField(TEXT("sexe")) == TEXT("F");
		O.Echelle = (float)M->GetNumberField(TEXT("echelle"));
		double Vm = 0, Vl = 0;
		if (M->TryGetNumberField(TEXT("v_marche"), Vm)) O.VMarche = Vm;
		if (M->TryGetNumberField(TEXT("v_lente"), Vl)) O.VLente = Vl;
		if (O.Genre == EGenre::Serveur)
		{
			O.Porte = Vec(M->GetArrayField(TEXT("porte")));
			O.LacetPorte = (float)M->GetNumberField(TEXT("lacet_porte"));
			for (const TSharedPtr<FJsonValue>& Tv : M->GetArrayField(TEXT("tables")))
			{
				const TSharedPtr<FJsonObject> To = Tv->AsObject();
				FTable T;
				const TArray<TSharedPtr<FJsonValue>>* Mg = nullptr;
				To->TryGetArrayField(TEXT("marges"), Mg);
				T.Chemin = Trajet(To->GetArrayField(TEXT("chemin")), Mg, false);
				T.Table = Vec(To->GetArrayField(TEXT("table")));
				T.Verre = Vec(To->GetArrayField(TEXT("verre")));
				T.Lacet = (float)To->GetNumberField(TEXT("lacet"));
				O.Tables.Add(MoveTemp(T));
			}
		}
		else if (O.Genre == EGenre::Livreur)
		{
			O.Chemin = Trajet(M->GetArrayField(TEXT("chemin")), nullptr, false);
			O.Porte = Vec(M->GetArrayField(TEXT("porte")));
			O.Seuil = Vec(M->GetArrayField(TEXT("seuil")));
			O.Chargement = Vec(M->GetArrayField(TEXT("chargement")));
			O.LacetPorte = (float)M->GetNumberField(TEXT("lacet_porte"));
		}
		else
		{
			O.Chemin = Trajet(M->GetArrayField(TEXT("boucle")), nullptr, true);
		}
		ParId.Add(O.Id, Ouvriers.Num());
		Ouvriers.Add(MoveTemp(O));
	}
	auto Sm = [](const TCHAR* N) { return LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("/Game/Passants/Metiers/SM_%s.SM_%s"), N, N)); };
	SPlateau = Sm(TEXT("plateau")); SVerre = Sm(TEXT("verre")); SDiable = Sm(TEXT("diable")); SCartons = Sm(TEXT("cartons")); SBalai = Sm(TEXT("balai")); SChariot = Sm(TEXT("chariot"));
	for (UStaticMesh* S : { SPlateau, SVerre, SDiable, SCartons, SBalai, SChariot }) Garde(S);
	UE_LOG(LogVCMetiers, Log, TEXT("%d métiers lus ; accessoires plateau %d verre %d diable %d cartons %d balai %d chariot %d"), Ouvriers.Num(),
		SPlateau != nullptr, SVerre != nullptr, SDiable != nullptr, SCartons != nullptr, SBalai != nullptr, SChariot != nullptr);
}

bool FVCMetiers::EstMetier(const AActor* A) const
{
	for (const FName& T : A->Tags) if (T.ToString().StartsWith(TEXT("vc_metier_id="))) return true;
	return false;
}

void FVCMetiers::Recense(UWorld* W, const TArray<AActor*>& Acteurs)
{
	Monde = W;
	Charger();
	for (AActor* A : Acteurs)
	{
		int32 Id = -1;
		for (const FName& T : A->Tags)
		{
			const FString S = T.ToString();
			if (S.StartsWith(TEXT("vc_metier_id="))) Id = FCString::Atoi(*S.Mid(13));
		}
		const int32* I = ParId.Find(Id);
		if (!I) continue;
		FOuvrier& O = Ouvriers[*I];
		if (O.Acteur.Get() == A && O.bPret) continue;
		Lacher(O);
		Prepare(O, A);
	}
}

void FVCMetiers::Lacher(FOuvrier& O)
{
	if (USkeletalMeshComponent* M = O.Mesh.Get()) { if (O.H.IsValid()) M->UnregisterOnBoneTransformsFinalizedDelegate(O.H); }
	O.H.Reset();
	if (UBoxComponent* B = O.Boite.Get()) B->DestroyComponent();
	for (FObjet& Ob : O.Objets) if (UStaticMeshComponent* C = Ob.C.Get()) C->DestroyComponent();
	O.Objets.Reset();
	O.bPret = false;
	O.Brut.Reset();
	O.AActuel = nullptr;
}

void FVCMetiers::Prepare(FOuvrier& O, AActor* A)
{
	O.Acteur = A;
	USkeletalMeshComponent* M = nullptr;
	for (UActorComponent* C : A->GetComponents()) if (C && C->GetFName() == TEXT("Mesh")) M = Cast<USkeletalMeshComponent>(C);
	if (!M) return;
	O.Mesh = M;
	const TCHAR* Sx = O.bFemme ? TEXT("F") : TEXT("M");
	auto Clip = [Sx](const TCHAR* N) { return LoadObject<UAnimSequenceBase>(nullptr, *FString::Printf(TEXT("/Game/Passants/Animations/%s/A_%s_%s.A_%s_%s"), Sx, Sx, N, Sx, N)); };
	O.AMarche = Clip(TEXT("marche"));
	O.ALente = Clip(TEXT("marche_lente"));
	O.ARepos = Clip(TEXT("idle_neutral_01"));
	O.AParle = Clip(TEXT("gestic_talk_neutral_02"));
	if (!O.AParle) O.AParle = O.ARepos;
	for (UAnimSequenceBase* C : { O.AMarche, O.ALente, O.ARepos, O.AParle }) Garde(C);
	auto Ajoute = [&](UStaticMesh* S)
	{
		FObjet Ob;
		if (S)
		{
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(A);
			C->SetMobility(EComponentMobility::Movable);
			C->SetStaticMesh(S);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCanEverAffectNavigation(false);
			C->SetUsingAbsoluteLocation(true);
			C->SetUsingAbsoluteRotation(true);
			C->SetUsingAbsoluteScale(true);
			C->SetupAttachment(A->GetRootComponent());
			C->RegisterComponent();
			Ob.C = C;
		}
		O.Objets.Add(Ob);
	};
	if (O.Genre == EGenre::Serveur) { Ajoute(SPlateau); Ajoute(SVerre); Ajoute(SVerre); }
	else if (O.Genre == EGenre::Livreur) { Ajoute(SDiable); Ajoute(SCartons); }
	else { Ajoute(SChariot); Ajoute(SBalai); }
	// diable et chariot arrêtent Camille (boîte de collision pour les personnages seulement ; les objets eux-mêmes n'ont pas de collision)
	if (O.Genre != EGenre::Serveur && O.Objets.Num() && O.Objets[0].C.IsValid())
	{
		UBoxComponent* B = NewObject<UBoxComponent>(A);
		B->SetupAttachment(O.Objets[0].C.Get());
		const bool bChariot = O.Genre == EGenre::Balayeur;
		B->SetBoxExtent(bChariot ? FVector(36, 36, 48) : FVector(30, 22, 55));
		B->SetRelativeLocation(bChariot ? FVector(0, 0, 50) : FVector(0, -8, 58));
		B->SetCollisionObjectType(ECC_WorldDynamic);
		B->SetCollisionResponseToAllChannels(ECR_Ignore);
		B->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		B->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		B->SetCanEverAffectNavigation(false);
		B->RegisterComponent();
		O.Boite = B;
	}
	const int32 Id = O.Id;
	O.H = M->RegisterOnBoneTransformsFinalizedDelegate(FOnBoneTransformsFinalizedMultiCast::FDelegate::CreateLambda([this, Id]() { SurFinalise(Id); }));
	O.bPret = true;
	if (O.Etape.IsNone())
	{
		// état de départ (tirage fixe par métier)
		FRandomStream R(1000 + O.Id);
		if (O.Genre == EGenre::Serveur)
		{
			O.Pos = O.Porte;
			O.Lacet = O.LacetPorte + 180.f;
			O.Verres = 2;
			Debut(O, E_Porte, R.FRandRange(1.f, 8.f));
		}
		else if (O.Genre == EGenre::Livreur)
		{
			FVector2D D;
			O.S = 0.0;
			O.Pos = O.Chemin.Au(0.0, &D);
			O.Lacet = LacetDe(D);
			O.Essieu = O.Pos + Devant(O.Lacet) * DIABLE_POUSSE + FVector(0, 0, 12);
			O.LacetDiable = O.Lacet;
			O.Inclinaison = 0.f;
			O.Mode = 0;
			Debut(O, E_Charge, 4.0);
			O.T = R.FRandRange(0.f, 3.f);
		}
		else
		{
			FVector2D D;
			O.S = O.Chemin.Long() * R.FRand();
			O.Pos = O.Chemin.Au(O.S, &D);
			O.Lacet = LacetDe(D);
			O.SChariot = O.S + CHARIOT_AVANT;
			O.Mode = 0;
			O.SCible = O.S + 450.0;
			Debut(O, E_PousseC);
		}
	}
	O.AActuel = nullptr;
	Joue(O, O.ARepos);
}

void FVCMetiers::Joue(FOuvrier& O, UAnimSequenceBase* A, float Vitesse)
{
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (!M || !A) return;
	if (O.AActuel != A)
	{
		if (O.Brut.Num()) { O.Depart = O.Brut; O.Fondu = 0.3f; }
		M->PlayAnimation(A, true);
		O.AActuel = A;
	}
	M->SetPlayRate(FMath::Clamp(Vitesse, -1.f, 2.f));        // négative : marche à l'envers (recul du serveur)
}

void FVCMetiers::Debut(FOuvrier& O, FName E, double Duree)
{
	O.Etape = E;
	O.T = 0.0;
	O.Duree = Duree;
	O.LacetDepart = O.Lacet;
	O.Cede = 0;
	O.bRecule = false;
}

// ------------------------------------------------------------------ marche sur un trajet (évitement de Camille et des passants)

bool FVCMetiers::Avance(FOuvrier& O, const FTrajet& Tr, double V, float Dt, bool bEcart, bool)
{
	const bool bLot2 = CVarLot2.GetValueOnGameThread() != 0;
	const double Sens = O.SCible >= O.S ? 1.0 : -1.0;
	FVector2D Dir, Mg;
	const FVector P0 = Tr.Au(O.S, &Dir, &Mg);
	const FVector2D Va = Dir * Sens;
	const FVector2D Dr(-Va.Y, Va.X);             // droite du sens de marche (Unreal : Y à droite de X)
	const double Gm = Sens > 0 ? Mg.X : Mg.Y, Dm = Sens > 0 ? Mg.Y : Mg.X;     // place libre ici, à gauche et à droite du sens de marche
	// menace : Camille près de la ligne devant (2,5 m), ou contre le corps ; un passant juste devant
	const double R = CVarMetiersCamille.GetValueOnGameThread();
	constexpr double RMIN = 80.0;                // (lot 2) entre les axes : corps 30 + Camille 35 + jeu
	double Cible = 0.0;
	bool bArret = false;
	uint8 Cause = 0;
	double Recul = 0.0;                          // (lot 2) cm/s en arrière
	double Lent = 0.0;                           // (lot 2) retenue partielle : il passe au large mais doucement
	const bool bCede = bLot2 && bEcart && O.Cede > 0;
	if (bCamille)
	{
		const FVector2D C = V2(Camille);
		double Pire = 1e9, Lat = 0.0;
		for (double a = 0.0; a <= 250.0; a += 25.0)
		{
			FVector2D Dq;
			const FVector Q = Tr.Au(O.S + Sens * a, &Dq);
			const FVector2D Rq(-Dq.Y * Sens, Dq.X * Sens);
			const double d = FVector2D::Distance(V2(Q), C);
			if (d < Pire) { Pire = d; Lat = FVector2D::DotProduct(C - V2(Q), Rq); }
		}
		const double Corps = FVector2D::Distance(V2(O.Pos), C);
		const bool bDevant = FVector2D::DotProduct(C - V2(O.Pos), Va) > -20.0;
		const bool bApproche = Corps < O.DistCamPrec - 0.2;
		O.DistCamPrec = Corps;
		if (Corps > 160.0) O.ReculPas = 0.0;
		if (bCede)
		{
			// il s'efface : recule jusqu'à la place choisie, puis attend sur le côté qu'elle soit passée
			O.CedeT += Dt;
			const bool bPasse = FVector2D::DotProduct(C - V2(O.Pos), Va) < -40.0 || Corps > 420.0;
			if (bPasse || O.CedeT > 12.0)
			{
				O.Cede = 0;
			}
			else
			{
				Cible = O.CedeCote > 0 ? Dm : -Gm;
				if (O.Cede == 1 && (O.S - O.SCede) * Sens > 1.0) Recul = 45.0;
				else O.Cede = 2;
				bArret = Recul == 0.0;
				Cause = 1;
			}
		}
		if (!(bLot2 && bEcart && O.Cede > 0))
		{
			if (Corps < 75.0)
			{
				bArret = true;
				Cause = 1;
				// (lot 2) elle avance encore sur lui : un pas en arrière (60 cm au plus), s'il reste du trajet derrière lui
				if (bLot2 && bEcart && bApproche && O.ReculPas < 60.0 && (Sens > 0 ? O.S > 5.0 : O.S < Tr.Long() - 5.0)) Recul = 40.0;
			}
			else if (Pire < R && bDevant)
			{
				// place libre : marges de metiers.py (gauche, droite du sens du trajet)
				const double E1 = Lat - R, E2 = Lat + R;          // passer à gauche de Camille, ou à droite
				const bool b1 = bEcart && E1 >= -Gm, b2 = bEcart && E2 <= Dm;
				if (b1 || b2) Cible = (b1 && (!b2 || FMath::Abs(E1) <= FMath::Abs(E2))) ? E1 : E2;
				else if (bLot2 && bEcart)
				{
					// (lot 2) pas la place de 110 cm : tout ce qu'il y a d'un côté, si cela laisse RMIN entre les axes ; sinon reculer jusqu'à une place
					// assez large, à 2,2 m au plus derrière lui ; sinon s'arrêter
					const double Cl1 = Lat + Gm, Cl2 = Dm - Lat;
					if (FMath::Max(Cl1, Cl2) >= RMIN)
					{
						Cible = Cl2 > Cl1 ? Dm : -Gm;
						Lent = 0.5;
					}
					else
					{
						double Trouve = -1.0;
						int32 CoteT = 0;
						for (double a = 30.0; a <= 220.0; a += 15.0)
						{
							const double Sq = O.S - Sens * a;
							if (Sq < 0.0 || Sq > Tr.Long()) break;
							FVector2D Dq, Mq;
							const FVector Q = Tr.Au(Sq, &Dq, &Mq);
							const FVector2D Rq(-Dq.Y * Sens, Dq.X * Sens);
							const double Lq = FVector2D::DotProduct(C - V2(Q), Rq);
							const double Gq = Sens > 0 ? Mq.X : Mq.Y, Dq2 = Sens > 0 ? Mq.Y : Mq.X;
							const double A1 = Lq + Gq, A2 = Dq2 - Lq;
							if (FMath::Max(A1, A2) >= RMIN) { Trouve = Sq; CoteT = A2 > A1 ? 1 : -1; break; }
						}
						if (Trouve >= 0.0)
						{
							O.Cede = 1;
							O.SCede = Trouve;
							O.CedeCote = CoteT;
							O.CedeT = 0.0;
							++O.Reculs;
							Recul = 45.0;
							Cause = 1;
						}
						else
						{
							bArret = true;
							Cause = 1;
						}
					}
				}
				else
				{
					bArret = true;
					Cause = 1;
				}
			}
		}
	}
	// (lot 2) le plateau (34 cm devant, 23 cm à gauche) dépasse du corps du côté gauche : la place libre du trajet est comptée pour le corps
	// seul ; contre un mur à gauche, il s'en écarte de ce qui manque (20 cm de place à gauche), s'il y a de la place à droite (pas dans le dernier mètre : il arrive sur sa ligne)
	if (bLot2 && bEcart && O.Genre == EGenre::Serveur && Cible == 0.0 && !bArret && Gm < 20.0 && FMath::Abs(O.SCible - O.S) > 120.0) Cible = FMath::Min(20.0 - Gm, FMath::Max(0.0, Dm));
	if (Recul > 0.0)
	{
		// personne juste derrière lui (sinon il reste où il est)
		for (const FVCMetierEntite& G : Gens)
		{
			const FVector2D Rel = G.Pos - V2(O.Pos);
			const double Av = FVector2D::DotProduct(Rel, Va), La = FMath::Abs(FVector2D::DotProduct(Rel, Dr));
			if (Av < 0.0 && Av > -90.0 && La < 60.0) { Recul = 0.0; bArret = true; break; }
		}
	}
	if (!bArret && Recul == 0.0)
	{
		for (const FVCMetierEntite& G : Gens)
		{
			const FVector2D Rel = G.Pos - V2(O.Pos);
			const double Av = FVector2D::DotProduct(Rel, Va), La = FMath::Abs(FVector2D::DotProduct(Rel, Dr));
			if (Av > 0.0 && Av < 85.0 && La < 55.0 && O.Bloque < 3.0) { bArret = true; Cause = 2; break; }
		}
	}
	O.Bloque = (bArret && Cause == 2) ? O.Bloque + Dt : (O.Bloque > 3.0 ? FMath::Max(0.0, O.Bloque - 2.0 * Dt) + (O.Bloque < 5.0 ? 0.0 : -O.Bloque) : 0.0);
	O.Cause = (bArret || Recul > 0.0) ? Cause : 0;
	if (bLot2)
	{
		const double RetC = (bArret || Recul > 0.0) ? 1.0 : Lent;
		O.Retenue = FMath::Clamp(O.Retenue + FMath::Clamp(RetC - O.Retenue, -1.5 * Dt, 3.0 * Dt), 0.0, 1.0);
	}
	else
	{
		O.Retenue = FMath::Clamp(O.Retenue + (bArret ? 3.0 : -1.5) * Dt, 0.0, 1.0);
	}
	O.Ecart += FMath::Clamp(Cible - O.Ecart, -70.0 * Dt, 70.0 * Dt);
	if (Cible == 0.0 && FMath::Abs(O.Ecart) < 1.0) O.Ecart = 0.0;
	const bool bEc = FMath::Abs(Cible) > 5.0, bAr = bArret && Cause == 1;
	if (bEc && !O.bEcartPrec) ++O.Ecartes;
	if (bAr && !O.bArretPrec) ++O.Arrets;
	O.bEcartPrec = bEc;
	O.bArretPrec = bAr;
	if (Recul > 0.0)
	{
		const double Pas = Recul * Dt;
		const double Bout = O.Cede == 1 ? O.SCede : (Sens > 0 ? 0.0 : Tr.Long());
		O.S = Sens > 0 ? FMath::Max(O.S - Pas, Bout) : FMath::Min(O.S + Pas, Bout);
		O.ReculPas += Pas;
	}
	else
	{
		const double Pas = V * (1.0 - O.Retenue) * Dt;
		O.S = Sens > 0 ? FMath::Min(O.S + Pas, O.SCible) : FMath::Max(O.S - Pas, O.SCible);
	}
	O.bRecule = Recul > 0.0;
	FVector2D D2, M2;
	const FVector P = Tr.Au(O.S, &D2, &M2);
	if (bLot2 && bEcart && Tr.Marges.Num())
	{
		// jamais hors de la place libre d'ici (l'écart visé a pu être choisi ailleurs sur le trajet)
		const double G2 = Sens > 0 ? M2.X : M2.Y, Dd2 = Sens > 0 ? M2.Y : M2.X;
		O.Ecart = FMath::Clamp(O.Ecart, -FMath::Max(0.0, G2), FMath::Max(0.0, Dd2));
	}
	const FVector2D Dr2(-D2.Y * Sens, D2.X * Sens);
	O.Pos = P + FVector(Dr2.X, Dr2.Y, 0.0) * O.Ecart;
	O.LacetCible = LacetDe(D2 * Sens);
	O.Lacet += FMath::Clamp(FMath::FindDeltaAngleDegrees(O.Lacet, O.LacetCible), -260.f * Dt, 260.f * Dt);
	O.bEnMarche = O.Retenue < 0.7 || O.bRecule;
	return FMath::Abs(O.S - O.SCible) < 0.5 && FMath::Abs(O.Ecart) < 3.0;
}

FTransform FVCMetiers::Corps(const FOuvrier& O) const
{
	return FTransform(FRotator(0.f, O.Lacet, 0.f), O.Pos);
}

FVector FVCMetiers::SolSous(UWorld* W, const FVector& P, const AActor* Ignore) const
{
	FHitResult H;
	FCollisionQueryParams Q(TEXT("VCMetiersSol"), false, Ignore);
	// le trajet donne la hauteur (trottoir 16 cm, chaussée 0) ; le sol touché ne la corrige que de quelques centimètres (pentes, dalles) :
	// loin de Camille, certains trottoirs n'ont pas encore leur collision et le rayon tombe sur la chaussée en dessous
	if (W && W->LineTraceSingleByObjectType(H, P + FVector(0, 0, 60), P - FVector(0, 0, 90), FCollisionObjectQueryParams(ECC_WorldStatic), Q) && H.ImpactNormal.Z > 0.7
		&& FMath::Abs(H.ImpactPoint.Z - P.Z) < 8.0)
	{
		return FVector(P.X, P.Y, H.ImpactPoint.Z);
	}
	return P;
}

// ------------------------------------------------------------------ serveur

void FVCMetiers::TickServeur(FOuvrier& O, float Dt)
{
	O.T += Dt;
	O.PoidsD = 0.f;
	O.PoidsG = 1.f;
	O.Penche = 0.f;
	const float T = (float)O.T;
	if (O.Etape == E_Porte)
	{
		O.bEnMarche = false;
		// demi-tour devant la porte (face à la façade) : (lot 2) par la gauche, côté du plateau, qui recule alors au lieu d'avancer vers le mur
		// (par la droite, le bord du plateau passait à 17 cm de la façade : 34 cm devant, 23 à gauche, il monte à 41 cm devant au premier tiers)
		float Dl = FMath::FindDeltaAngleDegrees(O.Lacet, O.LacetPorte + 180.f);
		if (CVarLot2.GetValueOnGameThread() != 0 && Dl > 120.f) Dl -= 360.f;
		O.Lacet += FMath::Clamp(Dl, -200.f * Dt, 200.f * Dt);
		Joue(O, O.ARepos);
		if (O.T >= O.Duree && O.Tables.Num())
		{
			// poser un verre à une table qui n'en a pas, sinon reprendre le sien
			int32 Choix = -1;
			for (int32 k = 0; k < O.Tables.Num() && Choix < 0; ++k)
			{
				const int32 j = (O.Table + 1 + k) % O.Tables.Num();
				if (O.Verres > 0 && O.Tables[j].VerrePose < 0) Choix = j;
			}
			for (int32 k = 0; k < O.Tables.Num() && Choix < 0; ++k)
			{
				const int32 j = (O.Table + 1 + k) % O.Tables.Num();
				if (O.Tables[j].VerrePose >= 0) Choix = j;
			}
			O.Table = FMath::Max(0, Choix);
			O.S = 0.0;
			O.SCible = O.Tables[O.Table].Chemin.Long();
			Debut(O, E_Aller);
		}
		return;
	}
	FTable& Tb = O.Tables[O.Table];
	if (O.Etape == E_Aller || O.Etape == E_Retour)
	{
		const bool bFini = Avance(O, Tb.Chemin, O.VMarche * 0.95, Dt, true);
		if (O.bRecule) Joue(O, O.AMarche, -0.5f);
		else Joue(O, O.bEnMarche ? O.AMarche : O.ARepos, O.bEnMarche ? (float)((1.0 - O.Retenue) * 0.95) : 1.f);
		if (bFini)
		{
			if (O.Etape == E_Aller) Debut(O, E_TourneTable, 0.7);
			else { Debut(O, E_Porte, Hasard.FRandRange(5.f, 12.f)); }
		}
		return;
	}
	O.bEnMarche = false;
	Joue(O, O.ARepos);
	if (O.Etape == E_TourneTable || O.Etape == E_TourneRetour)
	{
		float Vise = Tb.Lacet;
		if (O.Etape == E_TourneRetour)
		{
			FVector2D D;
			Tb.Chemin.Au(Tb.Chemin.Long() - 1.0, &D);
			Vise = LacetDe(-D);
		}
		O.Lacet = O.LacetDepart + FMath::FindDeltaAngleDegrees(O.LacetDepart, Vise) * Lisse(T / (float)O.Duree);
		if (O.T >= O.Duree)
		{
			if (O.Etape == E_TourneTable) Debut(O, E_Sert, 3.4);
			else { O.SCible = 0.0; Debut(O, E_Retour); }
		}
		return;
	}
	if (O.Etape == E_Sert)
	{
		O.Penche = 24.f * Rampe(T, 0.f, 0.8f) * (1.f - Rampe(T, 2.6f, 3.4f));
		O.PoidsD = Rampe(T, 0.4f, 0.9f) * (1.f - Rampe(T, 2.0f, 2.6f));
		if (O.T >= O.Duree)
		{
			if (Tb.VerrePose >= 0) { O.Verres = FMath::Min(2, O.Verres + 1); Tb.VerrePose = -1; }
			else if (O.Verres > 0) { Tb.VerrePose = 2 - O.Verres; O.Verres -= 1; }
			++O.Faits;
			Debut(O, E_TourneRetour, 0.7);
		}
	}
}

// ------------------------------------------------------------------ livreur

void FVCMetiers::TickLivreur(FOuvrier& O, float Dt)
{
	// Le trajet est celui de l'essieu : à l'aller le corps marche sur la même trace, 1,26 m derrière (diable incliné à 45 degrés, poussé) ;
	// au retour il marche devant, le diable suit la main comme une remorque. Debout, le corps est à 47 cm de l'essieu (mains aux poignées).
	O.T += Dt;
	const float T = (float)O.T;
	O.Penche = 0.f;
	const FTrajet& Tr = O.Chemin;
	const bool bLot3 = CVarLot3.GetValueOnGameThread() != 0;
	const double L = FMath::Max(DIABLE_POUSSE + 50.0, Tr.Long() - (bLot3 ? RETRAIT_PORTE : 0.0));    // bout du trajet de l'essieu
	if (bLot3) O.Pile = 0.f;
	auto Recul = [](float Incl) { return 47.f + POIGNEE_DIABLE.Z * FMath::Sin(FMath::DegreesToRadians(Incl)); };
	auto PoseDiable = [&](const FVector& Essieu, const FVector& H, float Incl)
	{
		// corps derrière l'essieu, du côté opposé à la bavette, à la distance qui garde les mains aux poignées
		O.Essieu = FVector(Essieu.X, Essieu.Y, Essieu.Z);
		O.Pos = Essieu - FVector(0, 0, 12) - H * Recul(Incl);
		O.LacetDiable = LacetDe(V2(H));
		O.Inclinaison = Incl;
	};
	const float InclTire = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp((MAIN_TIRE_Z - 12.f) / POIGNEE_DIABLE.Z, -1.f, 1.f)));
	O.bEnMarche = false;
	if (O.Etape == E_Pousse)
	{
		O.Mode = 1;
		Avance(O, Tr, O.VMarche * 0.8, Dt, false);               // O.S : l'essieu
		Joue(O, O.bEnMarche ? O.AMarche : O.ARepos, O.bEnMarche ? (float)((1.0 - O.Retenue) * 0.8) : 1.f);
		const FVector E = Tr.Au(O.S), B = Tr.Au(O.S - DIABLE_POUSSE);
		const FVector H = (E - B).GetSafeNormal2D();
		O.Essieu = E + FVector(0, 0, 12);
		O.Pos = B;
		O.Lacet += FMath::Clamp(FMath::FindDeltaAngleDegrees(O.Lacet, LacetDe(V2(H))), -200.f * Dt, 200.f * Dt);
		O.LacetDiable = LacetDe(V2(H));
		O.Inclinaison = INCL_POUSSE;
		O.PoidsG = O.PoidsD = 1.f;
		if (O.S >= L - 0.5) { O.Cap = H; Debut(O, E_Redresse, 1.0); }
		return;
	}
	if (O.Etape == E_Tire)
	{
		O.Mode = 2;
		Avance(O, Tr, O.VMarche * 0.75, Dt, false);              // O.S : le corps, vers le départ
		Joue(O, O.bEnMarche ? O.AMarche : O.ARepos, O.bEnMarche ? (float)((1.0 - O.Retenue) * 0.75) : 1.f);
		const FVector F2 = Devant(O.Lacet), Dr = Droite(O.Lacet);
		const FVector G = O.Pos - F2 * MAIN_DOS + Dr * 6.f;
		FVector2D V = V2(O.Essieu) - V2(G);
		V = V.GetSafeNormal() * DIABLE_TIRE;
		O.Essieu = FVector(G.X + V.X, G.Y + V.Y, Tr.Au(O.S).Z + 12.f);
		O.LacetDiable = LacetDe(V);                            // la bavette s'éloigne de la main
		O.Inclinaison = InclTire;
		O.PoidsG = 0.f;
		O.PoidsD = 1.f;
		if (O.S <= 0.5) Debut(O, E_DemiTour2, 1.3);
		return;
	}
	if (O.Etape == E_Charge)
	{
		// debout contre le flanc du véhicule : la pile arrive du flanc (Pile < 0)
		Joue(O, O.ARepos);
		O.Mode = 0;
		const FVector E = Tr.Au(DIABLE_POUSSE), H = (E - Tr.Au(0.0)).GetSafeNormal2D();
		PoseDiable(E + FVector(0, 0, 12), H, 0.f);
		O.Lacet = LacetDe(V2(H));
		O.PoidsG = O.PoidsD = Rampe(T, 2.4f, 3.0f);
		O.Pile = bLot3 ? 0.f : -(1.f - Rampe(T, 0.4f, 2.2f));
		if (O.T >= O.Duree) { O.Pile = 0.f; Debut(O, E_Bascule, 1.4); }
		return;
	}
	if (O.Etape == E_Bascule)
	{
		// l'essieu reste, le corps recule à mesure que le diable penche
		Joue(O, O.ALente, 0.25f);
		const FVector E = Tr.Au(DIABLE_POUSSE), H = (E - Tr.Au(0.0)).GetSafeNormal2D();
		PoseDiable(E + FVector(0, 0, 12), H, INCL_POUSSE * Rampe(T, 0.f, (float)O.Duree));
		O.PoidsG = O.PoidsD = 1.f;
		if (O.T >= O.Duree) { O.S = DIABLE_POUSSE; O.SCible = L; Debut(O, E_Pousse); }
		return;
	}
	if (O.Etape == E_Redresse)
	{
		Joue(O, O.ALente, 0.25f);
		PoseDiable(Tr.Au(L) + FVector(0, 0, 12), O.Cap, INCL_POUSSE * (1.f - Rampe(T, 0.f, (float)O.Duree)));
		O.PoidsG = O.PoidsD = 1.f;
		if (O.T >= O.Duree) Debut(O, E_Livre, 6.0);
		return;
	}
	if (O.Etape == E_Livre)
	{
		// la pile entre par la porte (Pile > 0), il parle à quelqu'un à l'intérieur
		Joue(O, O.AParle);
		PoseDiable(Tr.Au(L) + FVector(0, 0, 12), O.Cap, 0.f);
		O.PoidsG = O.PoidsD = 1.f - Rampe(T, 0.3f, 0.8f) * (1.f - Rampe(T, 5.0f, 5.8f));
		O.Pile = bLot3 ? 0.f : Rampe(T, 1.0f, 3.2f);
		if (O.T >= O.Duree) Debut(O, E_DemiTour, 1.3);
		return;
	}
	if (O.Etape == E_DemiTour || O.Etape == E_DemiTour2)
	{
		// demi-tour sur place, la main droite reste à la poignée
		Joue(O, O.ALente, 0.35f);
		O.Lacet = O.LacetDepart + 180.f * Lisse(T / (float)O.Duree);
		O.PoidsG = 0.f;
		O.PoidsD = Rampe(FMath::Abs(T / (float)O.Duree - 0.5f), 0.2f, 0.45f);
		if (O.T >= O.Duree)
		{
			if (O.Etape == E_DemiTour) Debut(O, E_BasculeTire, 1.2);
			else Debut(O, E_Redresse2, 1.4);
		}
		return;
	}
	if (O.Etape == E_BasculeTire)
	{
		// il tire les poignées vers lui en avançant d'un pas : le diable penche, l'essieu reste
		Joue(O, O.ALente, 0.25f);
		const float A = Rampe(T, 0.f, (float)O.Duree);
		const float Incl = InclTire * A;
		const FVector E = Tr.Au(L) + FVector(0, 0, 12);
		O.Essieu = E;
		O.Inclinaison = Incl;
		O.LacetDiable = LacetDe(V2(O.Cap));
		O.Pos = E - FVector(0, 0, 12) - O.Cap * (47.f + (MAIN_DOS - 47.f) * A + POIGNEE_DIABLE.Z * FMath::Sin(FMath::DegreesToRadians(Incl)));
		O.PoidsG = 0.f;
		O.PoidsD = 1.f;
		if (O.T >= O.Duree)
		{
			// le corps rejoint la trace : il est à 1,19 m de l'essieu, vers le départ
			O.S = FMath::Max(0.0, L - (MAIN_DOS + POIGNEE_DIABLE.Z * FMath::Sin(FMath::DegreesToRadians(InclTire))));
			O.SCible = 0.0;
			Debut(O, E_Tire);
		}
		return;
	}
	if (O.Etape == E_Redresse2)
	{
		// face au diable, il le redresse et le ramène contre le flanc du véhicule ; il avance de 0,79 m sur la trace (corps contrôlé par metiers.py)
		Joue(O, O.ALente, 0.3f);
		const float A = Rampe(T, 0.f, (float)O.Duree);
		const FVector But = Tr.Au(DIABLE_POUSSE) + FVector(0, 0, 12), H = (But - Tr.Au(0.0) - FVector(0, 0, 12)).GetSafeNormal2D();
		const FVector E = FMath::Lerp(O.Essieu, But, FMath::Min(1.f, 5.f * Dt + A * A));
		O.Essieu = E;
		O.Inclinaison = O.Inclinaison * (1.f - FMath::Min(1.f, 3.f * Dt)) * (A < 1.f ? 1.f : 0.f);
		O.LacetDiable = LacetDe(V2(FMath::Lerp(Devant(O.LacetDiable), H, FMath::Min(1.f, 4.f * Dt)).GetSafeNormal2D()));
		O.Pos = Tr.Au((DIABLE_POUSSE - 47.0) * A);
		O.Lacet = LacetDe(V2(H));
		O.PoidsG = A;
		O.PoidsD = 1.f;
		O.Mode = 0;
		if (O.T >= O.Duree) Debut(O, E_Charge, 4.0);
	}
}

// ------------------------------------------------------------------ balayeur

void FVCMetiers::TickBalayeur(FOuvrier& O, float Dt)
{
	O.T += Dt;
	const float T = (float)O.T;
	O.Penche = 0.f;
	O.Coup = 0.f;
	const FTrajet& Tr = O.Chemin;
	if (O.Etape == E_PousseC || O.Etape == E_Revient || O.Etape == E_AvanceB || O.Etape == E_Range)
	{
		const double V = O.Etape == E_AvanceB ? 32.0 : O.VLente * 0.85;
		const bool bFini = Avance(O, Tr, V, Dt, false);
		const float Rate = O.Etape == E_AvanceB ? 0.5f : 0.85f;
		Joue(O, O.bEnMarche ? O.ALente : O.ARepos, O.bEnMarche ? (float)((1.0 - O.Retenue) * Rate) : 1.f);
		if (O.Etape == E_PousseC)
		{
			O.SChariot = O.S + CHARIOT_AVANT;
			O.Mode = 0;
			O.PoidsG = O.PoidsD = 1.f;
			if (bFini) Debut(O, E_Lache, 0.5);
		}
		else if (O.Etape == E_Revient)
		{
			O.Mode = 1;
			O.PoidsG = 0.f;
			O.PoidsD = 1.f;
			if (bFini) Debut(O, E_DemiTourB2, 1.3);
		}
		else if (O.Etape == E_AvanceB)
		{
			O.Mode = 2;
			O.Coup = 0.35f;
			O.Penche = 12.f;
			O.PoidsG = O.PoidsD = 1.f;
			if (bFini)
			{
				if (++O.Passes >= 3) { O.SCible = O.SChariot - CHARIOT_AVANT; Debut(O, E_Range, 1.2); O.BalaiT = 0.f; }
				else Debut(O, E_Coups, Hasard.FRandRange(3.f, 4.5f));
			}
		}
		else
		{
			O.BalaiT = FMath::Min(1.f, T / 1.2f);
			O.Mode = 3;                                           // du balayage à l'étui
			O.PoidsG = Rampe(T, 0.6f, 1.2f);
			O.PoidsD = 1.f;
			if (bFini && T >= 1.2f) { O.Mode = 0; Debut(O, E_Saisit, 0.5); }
		}
		return;
	}
	O.bEnMarche = false;
	Joue(O, O.ARepos);
	if (O.Etape == E_Lache || O.Etape == E_Saisit)
	{
		O.Mode = 0;
		const float A = Rampe(T, 0.f, (float)O.Duree);
		O.PoidsG = O.PoidsD = O.Etape == E_Lache ? 1.f - A : A;
		if (O.T >= O.Duree)
		{
			if (O.Etape == E_Lache) { O.BalaiT = 0.f; Debut(O, E_Prend, 1.0); }
			else { O.SCible = O.S + 450.0; Debut(O, E_PousseC); }
		}
	}
	else if (O.Etape == E_Prend)
	{
		O.Mode = 4;                                               // de l'étui à la main
		O.BalaiT = Rampe(T, 0.f, 1.f);
		O.PoidsG = 0.f;
		O.PoidsD = Rampe(T, 0.f, 0.3f);
		if (O.T >= O.Duree) Debut(O, E_DemiTourB, 1.3);
	}
	else if (O.Etape == E_DemiTourB || O.Etape == E_DemiTourB2)
	{
		Joue(O, O.ALente, 0.35f);
		O.Mode = 1;
		O.PoidsG = 0.f;
		O.PoidsD = 1.f;
		O.Lacet = O.LacetDepart + 180.f * Lisse(T / (float)O.Duree);
		if (O.T >= O.Duree)
		{
			if (O.Etape == E_DemiTourB) { O.SCible = O.S - 325.0; Debut(O, E_Revient); }
			else { O.Passes = 0; Debut(O, E_Coups, Hasard.FRandRange(3.f, 4.5f)); O.Mode = 5; }
		}
	}
	else if (O.Etape == E_Coups)
	{
		// du balai porté au balayage (0,6 s), puis poussées : la brosse avance au sol (0,6 s) et revient relevée (0,5 s)
		O.Mode = T < 0.6f && O.Passes == 0 ? 5 : 2;
		O.BalaiT = Rampe(T, 0.f, 0.6f);
		const float Ph = FMath::Fmod(FMath::Max(0.f, T - 0.6f), 1.1f);
		O.Coup = Ph < 0.6f ? Lisse(Ph / 0.6f) : 1.f - Lisse((Ph - 0.6f) / 0.5f);
		O.Penche = 9.f + 7.f * O.Coup;
		O.PoidsG = O.PoidsD = 1.f;
		if (O.T >= O.Duree && Ph > 0.95f) { O.SCible = O.S + 85.0; Debut(O, E_AvanceB); }
	}
}

// ------------------------------------------------------------------ objets et cibles des mains

void FVCMetiers::Objets(FOuvrier& O)
{
	const FVector Up(0, 0, 1);
	const FVector Fw = Devant(O.Lacet), Dr = Droite(O.Lacet);
	auto Place = [&](int32 i, const FTransform& X, bool bVis = true)
	{
		if (!O.Objets.IsValidIndex(i)) return;
		O.Objets[i].Monde = X;
		O.Objets[i].bVisible = bVis;
		if (UStaticMeshComponent* C = O.Objets[i].C.Get())
		{
			C->SetWorldTransform(X, false, nullptr, ETeleportType::TeleportPhysics);
			if (C->IsVisible() != bVis) C->SetVisibility(bVis);
		}
	};
	const FVector Epaule = O.Pos + Up * O.HauteurEpaule;
	O.PoleG = -Dr * 35.f - Fw * 25.f - Up * 50.f;
	O.PoleD = Dr * 35.f - Fw * 25.f - Up * 50.f;
	if (O.Genre == EGenre::Serveur)
	{
		// plateau : main gauche, devant à gauche, à plat ; suit le buste penché (pivot au bassin)
		const FVector Pivot = O.Pos + Up * O.HauteurBassin;
		// il se penche vers la table mais garde le plateau haut (au-dessus des tables : 1,05 m au moins) : seul un tiers de l'inclinaison le suit
		const FQuat Pen(FVector::CrossProduct(Up, Fw).GetSafeNormal(), FMath::DegreesToRadians(O.Penche) * 0.3f);
		FVector Pl = Pivot + Pen.RotateVector(Fw * 34.f - Dr * 23.f + Up * (O.HauteurEpaule - 26.f - O.HauteurBassin));
		Pl.Z = FMath::Max(Pl.Z, O.Pos.Z + 105.f);
		Place(0, FTransform(RotObjet(O.Lacet), Pl));
		O.CibleG = Pl - Up * 1.5f + Dr * 2.f;
		O.DoigtsG = (Fw + Dr * 0.35f).GetSafeNormal();
		O.PaumeG = Up;
		O.PoleG = -Dr * 30.f - Fw * 10.f - Up * 60.f;
		const FVector Fente[2] = { Pl + Fw * 6.f - Dr * 5.f + Up * 2.2f, Pl - Fw * 5.f + Dr * 5.f + Up * 2.2f };
		const FTable& Tb = O.Tables[O.Table];
		for (int32 k = 0; k < 2; ++k)
		{
			// verre k : sur le plateau, sur une table, ou dans la main droite pendant le service
			int32 Sur = -1;
			for (int32 j = 0; j < O.Tables.Num(); ++j) if (O.Tables[j].VerrePose == k) Sur = j;
			FVector P = Sur >= 0 ? O.Tables[Sur].Verre : Fente[k];
			if (O.Etape == E_Sert)
			{
				const float A = Rampe((float)O.T, 0.9f, 1.9f);
				const bool bPose = Tb.VerrePose < 0 && k == 2 - O.Verres && O.Verres > 0;
				const bool bReprise = Tb.VerrePose == k;
				if (bPose || bReprise)
				{
					const FVector De = bPose ? Fente[k] : Tb.Verre, Vers = bPose ? Tb.Verre : Fente[k];
					P = FMath::Lerp(De, Vers, A) + Up * 12.f * FMath::Sin(PI * A);
					O.CibleD = P + Dr * 4.5f + Up * 6.f;
					O.DoigtsD = Fw;
					O.PaumeD = -Dr;
					O.PoleD = Dr * 40.f - Up * 45.f - Fw * 5.f;
				}
			}
			Place(1 + k, FTransform(RotObjet(O.Lacet + 37.f * k), P));
		}
	}
	else if (O.Genre == EGenre::Livreur)
	{
		const FQuat Q = RotObjet(O.LacetDiable, O.Inclinaison);
		Place(0, FTransform(Q, O.Essieu));
		// pile : sur le diable ; arrive du flanc du véhicule (Pile < 0) ; entre par la porte (Pile > 0)
		FVector Pp = O.Essieu;
		bool bVis = true;
		if (O.Pile < 0.f) Pp = FMath::Lerp(O.Essieu, FVector(O.Chargement.X, O.Chargement.Y, O.Essieu.Z), -O.Pile);
		else if (O.Pile > 0.f)
		{
			const FVector Dedans = O.Seuil + (O.Seuil - O.Porte).GetSafeNormal2D() * 60.f;
			Pp = FMath::Lerp(O.Essieu, FVector(Dedans.X, Dedans.Y, O.Essieu.Z), O.Pile);
			bVis = O.Pile < 0.8f;
		}
		const bool bToujours = CVarLot3.GetValueOnGameThread() != 0;     // (lot 3) la pile reste sur le diable, aller et retour
		Place(1, FTransform(Q, Pp), bToujours || (bVis && O.Etape != E_Tire && O.Etape != E_DemiTour && O.Etape != E_DemiTour2 && O.Etape != E_Redresse2));
		const FVector Pg = O.Essieu + Q.RotateVector(FVector(POIGNEE_DIABLE.X, 0, POIGNEE_DIABLE.Z)), Pd = O.Essieu + Q.RotateVector(FVector(-POIGNEE_DIABLE.X, 0, POIGNEE_DIABLE.Z));
		// la poignée côté gauche du personnage : celle de +X local quand le diable regarde comme lui
		const bool bGaucheX = FVector::DotProduct(Q.RotateVector(FVector(1, 0, 0)), -Dr) > 0.f;
		O.CibleG = bGaucheX ? Pg : Pd;
		O.CibleD = bGaucheX ? Pd : Pg;
		if (O.Mode == 2) O.CibleD = (Pg + Pd) * 0.5f;
		O.DoigtsG = O.DoigtsD = Fw;
		O.PaumeG = O.PaumeD = -Up;
		if (O.Mode == 2) { O.DoigtsD = -Up; O.PaumeD = -Fw; O.PoleD = Dr * 30.f + Fw * 10.f - Up * 50.f; }
	}
	else
	{
		FVector2D Dc;
		const FVector Pc = O.Chemin.Au(O.SChariot, &Dc);
		const float Lc = LacetDe(Dc);
		const FQuat Qc = RotObjet(Lc);
		const FVector Sol = SolSous(Monde, Pc, O.Acteur.Get());
		Place(0, FTransform(Qc, Sol));
		const FTransform Etui(Qc * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(135.f)), Sol + Qc.RotateVector(FVector(33.5f, -2.f, 153.f)));
		// balai porté : manche vertical dans la main droite, brosse au ras du sol
		const FQuat Qp = RotObjet(O.Lacet) * FQuat(FVector(1, 0, 0), FMath::DegreesToRadians(-45.f));
		const FVector MainP = O.Pos + Fw * 14.f + Dr * 27.f + Up * 100.f;
		const FTransform Porte(Qp, MainP - Qp.RotateVector(SurManche(0.62f)));
		// balayage : brosse au sol devant, manche vers les mains
		FVector2D Db;
		const float Av = 95.f + 45.f * O.Coup;
		const FVector Pb = O.Chemin.Au(O.S + Av * (O.Etape == E_Revient ? -1.0 : 1.0), &Db);
		const bool bRelevee = O.Etape == E_Coups && FMath::Fmod(FMath::Max(0.f, (float)O.T - 0.6f), 1.1f) >= 0.6f;
		const FTransform Balaie(RotObjet(LacetDe(Db)), SolSous(Monde, Pb, O.Acteur.Get()) + Up * (bRelevee ? 6.f * O.Coup : 0.f));
		FTransform B;
		switch (O.Mode)
		{
		case 0: B = Etui; break;
		case 1: B = Porte; break;
		case 2: B = Balaie; break;
		case 3: B.Blend(Balaie, Etui, O.BalaiT); break;
		case 4: B.Blend(Etui, Porte, O.BalaiT); break;
		default: B.Blend(Porte, Balaie, O.BalaiT); break;
		}
		Place(1, B);
		const FVector Ga = Sol + Qc.RotateVector(FVector(POIGNEE_CHARIOT.X, POIGNEE_CHARIOT.Y, POIGNEE_CHARIOT.Z));
		const FVector Gb = Sol + Qc.RotateVector(FVector(-POIGNEE_CHARIOT.X, POIGNEE_CHARIOT.Y, POIGNEE_CHARIOT.Z));
		const bool bGa = FVector::DotProduct(Ga - Gb, -Dr) > 0.f;
		if (O.Mode == 0)
		{
			O.CibleG = bGa ? Ga : Gb;
			O.CibleD = bGa ? Gb : Ga;
			O.DoigtsG = O.DoigtsD = Fw;
			O.PaumeG = O.PaumeD = -Up;
		}
		else
		{
			const FVector Haut = B.TransformPosition(SurManche(O.Mode == 1 ? 0.62f : 0.86f));
			const FVector Bas = B.TransformPosition(SurManche(0.55f));
			const FVector Manche = (B.TransformPosition(BALAI_BAS) - B.TransformPosition(BALAI_HAUT)).GetSafeNormal();
			O.CibleD = Haut;
			O.CibleG = Bas;
			if (O.Mode == 1) { O.DoigtsD = Fw; O.PaumeD = -Dr; }
			else { O.DoigtsD = O.DoigtsG = Manche; O.PaumeD = O.PaumeG = -Up; }
			O.PoleG = -Dr * 40.f - Fw * 20.f - Up * 45.f;
		}
	}
}

// ------------------------------------------------------------------ image

void FVCMetiers::Tick(UWorld* W, float Dt, const TArray<FVCMetierEntite>& Personnes)
{
	const double T0 = FPlatformTime::Seconds();
	Monde = W;
	Gens = Personnes;
	APawn* Pw = UGameplayStatics::GetPlayerPawn(W, 0);
	bCamille = Pw != nullptr;
	if (Pw) Camille = Pw->GetActorLocation();
	const bool bOn = CVarMetiers.GetValueOnGameThread() != 0;
	// en conversation avec Camille (VCDialogue, sans dépendance de module : par réflexion) : il s'arrête, la scène du dialogue le tourne
	AActor* Inter = nullptr;
	if (UGameInstance* GI = W ? W->GetGameInstance() : nullptr)
	{
		static UClass* CDial = FindFirstObject<UClass>(TEXT("VCDialogueSousSysteme"), EFindFirstObjectOptions::NativeFirst);
		if (CDial && CDial->IsChildOf(UGameInstanceSubsystem::StaticClass()))
		{
			if (UGameInstanceSubsystem* S = GI->GetSubsystemBase(CDial))
			{
				if (UFunction* F = S->FindFunction(TEXT("GetInterlocuteur")))
				{
					struct { AActor* R = nullptr; } Par;
					S->ProcessEvent(F, &Par);
					Inter = Par.R;
				}
			}
		}
	}
	for (FOuvrier& O : Ouvriers)
	{
		AActor* A = O.Acteur.Get();
		if (!O.bPret || !A) continue;
		if (A == Inter)
		{
			O.Lacet = A->GetActorRotation().Yaw;
			O.bEnMarche = false;
			Joue(O, O.ARepos);
			Objets(O);
			continue;
		}
		if (bOn)
		{
			if (O.Genre == EGenre::Serveur) TickServeur(O, Dt);
			else if (O.Genre == EGenre::Livreur) TickLivreur(O, Dt);
			else TickBalayeur(O, Dt);
		}
		A->SetActorLocationAndRotation(SolSous(W, O.Pos, A), FRotator(0.f, O.Lacet, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		Objets(O);
		if (bCamille)
		{
			const double D = FVector2D::Distance(V2(O.Pos), V2(Camille));
			O.DistMinCamille = FMath::Min(O.DistMinCamille, D);
			if (D < DistMin) { DistMin = D; DistMinQui = O.Nom; }
		}
	}
	const double Du = FPlatformTime::Seconds() - T0;
	TempsTotal += Du;
	TempsMax = FMath::Max(TempsMax, Du);
	++NbTicks;
}

void FVCMetiers::Entites(TArray<FVCMetierEntite>& Out) const
{
	for (const FOuvrier& O : Ouvriers)
	{
		if (!O.bPret || !O.Acteur.IsValid()) continue;
		Out.Add({ V2(O.Pos), FVector2D::ZeroVector, 30.f });
		if (O.Genre == EGenre::Livreur) Out.Add({ V2(O.Essieu), FVector2D::ZeroVector, 35.f });
		if (O.Genre == EGenre::Balayeur && O.Objets.Num()) Out.Add({ V2(O.Objets[0].Monde.GetLocation()), FVector2D::ZeroVector, 40.f });
	}
}

// ------------------------------------------------------------------ pose finale : buste penché, bras sur les objets

void FVCMetiers::SurFinalise(int32 Id)
{
	const int32* I = ParId.Find(Id);
	if (!I) return;
	FOuvrier& O = Ouvriers[*I];
	USkeletalMeshComponent* M = O.Mesh.Get();
	if (!M || !M->GetSkeletalMeshAsset()) return;
	TArray<FTransform>& CS = const_cast<TArray<FTransform>&>(M->GetComponentSpaceTransforms());
	const int32 N = CS.Num();
	// fondu entre deux clips (le composant d'un seul clip ne mélange pas)
	O.Brut = CS;
	if (O.Fondu > 0.f && O.Depart.Num() == N)
	{
		const float A = Lisse(1.f - O.Fondu / 0.3f);
		for (int32 i = 0; i < N; ++i) { FTransform X = O.Depart[i]; X.BlendWith(CS[i], A); CS[i] = X; }
		O.Fondu = FMath::Max(0.f, O.Fondu - (Monde ? Monde->GetDeltaSeconds() : 0.03f));
	}
	auto Os = [M](const TCHAR* Nm) { return VCOs::Os(M, Nm); };
	const FTransform CT = M->GetComponentTransform();
	const float Ech = CT.GetScale3D().Z;
	const int32 iPelvis = Os(TEXT("Bip01 Pelvis"));
	const int32 iUa[2] = { Os(TEXT("Bip01 L UpperArm")), Os(TEXT("Bip01 R UpperArm")) };
	if (iPelvis != INDEX_NONE && iUa[0] != INDEX_NONE && iUa[0] < N)
	{
		O.HauteurBassin = CS[iPelvis].GetLocation().Z * Ech;
		O.HauteurEpaule = CS[iUa[0]].GetLocation().Z * Ech;
	}
	if (CVarMetiersIK.GetValueOnGameThread() == 0) return;
	const FVector Fw = CT.InverseTransformVectorNoScale(Devant(O.Lacet)).GetSafeNormal();
	const FVector Up = CT.InverseTransformVectorNoScale(FVector(0, 0, 1)).GetSafeNormal();
	// buste penché en avant (rotation de la colonne autour de l'axe gauche-droite)
	if (O.Penche > 0.1f)
	{
		const FVector Axe = FVector::CrossProduct(Up, Fw).GetSafeNormal();
		const float R = FMath::DegreesToRadians(O.Penche);
		TArray<TPair<int32, FQuat>, TInlineAllocator<8>> E;
		E.Add({ Os(TEXT("Bip01 Spine")), FQuat(Axe, R * 0.45f) });
		E.Add({ Os(TEXT("Bip01 Spine1")), FQuat(Axe, R * 0.3f) });
		E.Add({ Os(TEXT("Bip01 Spine2")), FQuat(Axe, R * 0.25f) });
		VCOs::Tourne(M, E);
	}
	// bras : IK à deux os (épaule, coude) vers la cible, coude vers le pôle, main orientée (doigts, paume)
	const TCHAR* Cote[2] = { TEXT("L"), TEXT("R") };
	for (int32 s = 0; s < 2; ++s)
	{
		const float W = s == 0 ? O.PoidsG : O.PoidsD;
		if (W < 0.01f) continue;
		const int32 iU = iUa[s], iF = Os(*FString::Printf(TEXT("Bip01 %s Forearm"), Cote[s])), iH = Os(*FString::Printf(TEXT("Bip01 %s Hand"), Cote[s]));
		const int32 iMid = Os(*FString::Printf(TEXT("Bip01 %s Finger2"), Cote[s])), iIdx = Os(*FString::Printf(TEXT("Bip01 %s Finger1"), Cote[s])), iPk = Os(*FString::Printf(TEXT("Bip01 %s Finger4"), Cote[s]));
		if (iU == INDEX_NONE || iF == INDEX_NONE || iH == INDEX_NONE || iH >= N) continue;
		const FVector Sh = CS[iU].GetLocation(), El = CS[iF].GetLocation(), Wr = CS[iH].GetLocation();
		const float L1 = (El - Sh).Size(), L2 = (Wr - El).Size();
		if (L1 < 1e-3f || L2 < 1e-3f) continue;
		FVector T = CT.InverseTransformPosition(s == 0 ? O.CibleG : O.CibleD);
		T = FMath::Lerp(Wr, T, W);
		FVector D = T - Sh;
		const float Dl = FMath::Clamp(D.Size(), FMath::Abs(L1 - L2) + 0.5f, (L1 + L2) * 0.995f);
		const FVector Dn = D.GetSafeNormal();
		T = Sh + Dn * Dl;
		const float a = (L1 * L1 - L2 * L2 + Dl * Dl) / (2.f * Dl);
		const float h = FMath::Sqrt(FMath::Max(L1 * L1 - a * a, 0.f));
		const FVector PoleW = CT.TransformPosition(Sh) + (s == 0 ? O.PoleG : O.PoleD);
		FVector Pp = CT.InverseTransformPosition(PoleW) - Sh;
		Pp -= Dn * FVector::DotProduct(Pp, Dn);
		if (Pp.SizeSquared() < 1e-4f) { Pp = (El - Sh) - Dn * FVector::DotProduct(El - Sh, Dn); }
		Pp = Pp.GetSafeNormal();
		const FVector El2 = Sh + Dn * a + Pp * h;
		const FQuat Q1 = FQuat::FindBetweenVectors(El - Sh, El2 - Sh);
		const FVector Wr1 = El2 + Q1.RotateVector(Wr - El);
		const FQuat Q2 = FQuat::FindBetweenVectors(Wr1 - El2, T - El2);
		FQuat Q3 = FQuat::Identity;
		if (iMid != INDEX_NONE && iIdx != INDEX_NONE && iPk != INDEX_NONE && iPk < N)
		{
			// repère de la main : doigts (vers le majeur), paume (normale, vers l'intérieur de la main), d'après la pose du clip
			const FQuat Qh = CS[iH].GetRotation();
			const FVector F0 = (CS[iMid].GetLocation() - Wr).GetSafeNormal();
			const FVector Sd = (CS[iIdx].GetLocation() - CS[iPk].GetLocation()).GetSafeNormal();
			FVector N0 = FVector::CrossProduct(F0, Sd).GetSafeNormal();
			// bras le long du corps dans les clips de marche et de repos : la paume regarde la cuisse (vers le milieu du corps)
			const FVector Milieu = CS[iPelvis].GetLocation() - Wr;
			const FVector Lat = (FVector::CrossProduct(Up, Fw)).GetSafeNormal();
			if (FVector::DotProduct(N0, Lat) * FVector::DotProduct(Milieu, Lat) < 0.f) N0 = -N0;
			const FVector Fl = Qh.UnrotateVector(F0), Nl0 = Qh.UnrotateVector(N0);
			const FVector Nl = (Nl0 - Fl * FVector::DotProduct(Nl0, Fl)).GetSafeNormal();
			const FVector Fd = CT.InverseTransformVectorNoScale(s == 0 ? O.DoigtsG : O.DoigtsD).GetSafeNormal();
			FVector Nd = CT.InverseTransformVectorNoScale(s == 0 ? O.PaumeG : O.PaumeD).GetSafeNormal();
			Nd = (Nd - Fd * FVector::DotProduct(Nd, Fd)).GetSafeNormal();
			if (!Nd.IsNearlyZero() && !Nl.IsNearlyZero())
			{
				const FQuat Ql(FMatrix(Fl, Nl, FVector::CrossProduct(Fl, Nl), FVector::ZeroVector));
				const FQuat Qt(FMatrix(Fd, Nd, FVector::CrossProduct(Fd, Nd), FVector::ZeroVector));
				const FQuat Voulue = Qt * Ql.Inverse();
				const FQuat Heritee = Q2 * Q1 * Qh;
				Q3 = FQuat::Slerp(FQuat::Identity, (Voulue * Heritee.Inverse()).GetNormalized(), W);
			}
		}
		TArray<TPair<int32, FQuat>, TInlineAllocator<8>> E;
		E.Add({ iU, Q1 });
		E.Add({ iF, Q2 });
		E.Add({ iH, Q3 });
		VCOs::Tourne(M, E);
	}
}

// ------------------------------------------------------------------ état, commandes

FString FVCMetiers::Etat() const
{
	int32 Nb[3] = { 0, 0, 0 }, Actifs[3] = { 0, 0, 0 };
	FString L;
	for (const FOuvrier& O : Ouvriers)
	{
		++Nb[(int32)O.Genre];
		if (!O.bPret || !O.Acteur.IsValid()) continue;
		++Actifs[(int32)O.Genre];
		FString Obj;
		for (const FObjet& Ob : O.Objets)
		{
			const FVector P = Ob.Monde.GetLocation();
			Obj += FString::Printf(TEXT("%s[%.0f, %.0f, %.0f, %d]"), Obj.IsEmpty() ? TEXT("") : TEXT(", "), P.X, P.Y, P.Z, Ob.bVisible ? 1 : 0);
		}
		L += FString::Printf(TEXT("%s{\"id\": %d, \"acteur\": \"%s\", \"genre\": %d, \"etape\": \"%s\", \"t\": %.2f, \"pos\": [%.0f, %.0f, %.0f], \"lacet\": %.1f, \"ecart\": %.1f, \"retenue\": %.2f, "
			"\"cause\": %d, \"penche\": %.1f, \"mains\": [%.2f, %.2f], \"cible_g\": [%.0f, %.0f, %.0f], \"cible_d\": [%.0f, %.0f, %.0f], \"table\": %d, \"verres\": %d, \"faits\": %d, "
			"\"essieu\": [%.0f, %.0f, %.0f], \"inclinaison\": %.1f, \"mode\": %d, \"coup\": %.2f, \"passes\": %d, \"dist_min_camille\": %.0f, \"ecartes\": %d, \"arrets\": %d, \"reculs\": %d, \"cede\": %d, \"recule\": %d, \"objets\": [%s]}"),
			L.IsEmpty() ? TEXT("") : TEXT(", "), O.Id, *O.Nom, (int32)O.Genre, *O.Etape.ToString(), O.T, O.Pos.X, O.Pos.Y, O.Pos.Z, O.Lacet, O.Ecart, O.Retenue, O.Cause, O.Penche,
			O.PoidsG, O.PoidsD, O.CibleG.X, O.CibleG.Y, O.CibleG.Z, O.CibleD.X, O.CibleD.Y, O.CibleD.Z, O.Table, O.Verres, O.Faits, O.Essieu.X, O.Essieu.Y, O.Essieu.Z, O.Inclinaison, O.Mode, O.Coup,
			O.Passes, O.DistMinCamille < 1e8 ? O.DistMinCamille : -1.0, O.Ecartes, O.Arrets, O.Reculs, O.Cede, (int32)O.bRecule, *Obj);
	}
	return FString::Printf(TEXT("{\"actif\": %d, \"serveurs\": %d, \"livreurs\": %d, \"balayeurs\": %d, \"charges\": [%d, %d, %d], \"dist_min_camille\": %.0f, \"dist_min_qui\": \"%s\", "
		"\"ticks\": %lld, \"ms_moyen\": %.4f, \"ms_max\": %.4f, \"metiers\": [%s]}"), CVarMetiers.GetValueOnGameThread(), Nb[0], Nb[1], Nb[2], Actifs[0], Actifs[1], Actifs[2],
		DistMin < 1e8 ? DistMin : -1.0, *DistMinQui, NbTicks, NbTicks ? 1000.0 * TempsTotal / NbTicks : 0.0, 1000.0 * TempsMax, *L);
}

void FVCMetiers::RemiseAZero()
{
	TempsTotal = TempsMax = 0.0;
	NbTicks = 0;
	DistMin = 1e9;
	DistMinQui.Reset();
	for (FOuvrier& O : Ouvriers) { O.DistMinCamille = 1e9; O.Ecartes = O.Arrets = O.Reculs = 0; }
}

bool FVCMetiers::Commande(int32 Id, const FString& C)
{
	const int32* I = ParId.Find(Id);
	if (!I) return false;
	FOuvrier& O = Ouvriers[*I];
	FString K, V;
	if (!C.Split(TEXT("="), &K, &V)) return false;
	if (K == TEXT("table") && O.Genre == EGenre::Serveur) { O.Table = FMath::Clamp(FCString::Atoi(*V), 0, O.Tables.Num() - 1) - 1; if (O.Table < -1) O.Table = -1; O.Table = (O.Table + O.Tables.Num()) % FMath::Max(1, O.Tables.Num()); return true; }
	if (K == TEXT("pause")) { O.Duree = O.T + FCString::Atof(*V); return true; }
	if (K != TEXT("etape")) return false;
	const FName E(*V);
	if (O.Genre == EGenre::Serveur && E == E_Aller)
	{
		O.Pos = O.Porte;
		Debut(O, E_Porte, 0.0);
		return true;
	}
	if (O.Genre == EGenre::Livreur && E == E_Pousse)
	{
		O.Pile = 0.f;
		Debut(O, E_Bascule, 1.4);
		O.T = 1.4;
		return true;
	}
	if (O.Genre == EGenre::Livreur && E == E_Charge) { O.Pile = -1.f; Debut(O, E_Charge, 4.0); return true; }
	if (O.Genre == EGenre::Balayeur && E == E_Coups)
	{
		O.SChariot = O.S + 325.0 + CHARIOT_AVANT;
		O.Mode = 5;
		O.Passes = 0;
		Debut(O, E_Coups, 4.0);
		return true;
	}
	Debut(O, E, O.Duree);
	return true;
}
