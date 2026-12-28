// VCSons, vie du quartier : acteurs trouvés par tranches, événements de la partition, accroches aux autres greffons, pas (docs/SONS.md).
// Les autres greffons sont appelés par le nom de leur fonction : absents, l'accroche ne fait rien.
#include "VCSonsSousSysteme.h"

#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimationAsset.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/HitResult.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundWave.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VCSonsOutils.h"

using namespace VCSons;

namespace
{
	/** Appelle une fonction statique d'un autre greffon, trouvée par son nom. Faux si elle manque ou si sa signature a changé. */
	template <typename T>
	bool Appeler(const TCHAR* Classe, const TCHAR* Fonction, T& Params)
	{
		const UClass* C = FindObject<UClass>(nullptr, Classe);
		UFunction* F = C ? C->FindFunctionByName(Fonction) : nullptr;
		if (!F || !F->HasAnyFunctionFlags(FUNC_Static) || F->ParmsSize > static_cast<int32>(sizeof(T)) || F->ParmsSize + 8 < static_cast<int32>(sizeof(T))) return false;
		C->GetDefaultObject()->ProcessEvent(F, &Params);
		return true;
	}

	struct FEtat { const UObject* Contexte = nullptr; FString R; };

	bool EtatJson(const TCHAR* Classe, const TCHAR* Fonction, const UObject* Ctx, FString& R)
	{
		FEtat P;
		P.Contexte = Ctx;
		if (!Appeler(Classe, Fonction, P)) return false;
		R = MoveTemp(P.R);
		return R.Len() > 2;
	}

	uint32 Graine(const FString& Nom) { return FCrc::StrCrc32(*Nom); }
}

// ------------------------------------------------------------------ acteurs

/** Une tranche d'acteurs par image : pas de saccade, même avec toute la ville chargée. */
void UVCSonsSousSysteme::Balayer()
{
	if (Temps < ProchainBalai) return;
	const TArray<ULevel*>& Niveaux = GetWorld()->GetLevels();
	int32 Budget = 700;
	while (Budget > 0)
	{
		if (BalaiNiveau >= Niveaux.Num())
		{
			BalaiNiveau = BalaiRang = 0;
			ProchainBalai = Temps + 1.5;
			FinirBalayage();
			return;
		}
		const ULevel* L = Niveaux[BalaiNiveau];
		if (!L || !L->bIsVisible || BalaiRang >= L->Actors.Num()) { ++BalaiNiveau; BalaiRang = 0; --Budget; continue; }
		AActor* A = L->Actors[BalaiRang++];
		--Budget;
		if (!IsValid(A)) continue;
		uint8* Genre = Genres.Find(A->GetClass());                             // le nom de la classe n'est lu qu'une fois par classe
		if (!Genre)
		{
			const FString Classe = A->GetClass()->GetName();
			Genre = &Genres.Add(A->GetClass(), Classe.StartsWith(TEXT("BP_Voiture")) || Classe.StartsWith(TEXT("BP_Caleche")) ? 1 : Classe.StartsWith(TEXT("BP_Figurant")) ? 2 : Classe.StartsWith(TEXT("BP_Passant")) ? 3 : 0);
		}
		if (*Genre == 0 || Connus.Contains(A)) continue;
		Connus.Add(A);
		if (*Genre == 1)
		{
			FVehicule V;
			V.Acteur = A;
			V.bCaleche = A->GetClass()->GetName().StartsWith(TEXT("BP_Caleche"));
			TInlineComponentArray<USceneComponent*> Cs(A);
			for (USceneComponent* C : Cs)
			{
				if (C->GetName().StartsWith(TEXT("Corps"))) V.Corps = C;
				if (const UInstancedStaticMeshComponent* M = Cast<UInstancedStaticMeshComponent>(C))
				{
					if (M->GetStaticMesh() && M->GetStaticMesh()->GetName().Contains(TEXT("caleche"))) V.bCaleche = true;
				}
			}
			if (!V.Corps.IsValid()) V.Corps = A->GetRootComponent();
			if (V.Corps.IsValid()) { V.Avant = V.Corps->GetComponentLocation(); Vehicules.Add(V); }
			continue;
		}
		USkeletalMeshComponent* M = A->FindComponentByClass<USkeletalMeshComponent>();
		if (!M) continue;
		if (*Genre == 2)
		{
			const UAnimSingleNodeInstance* N = M->GetSingleNodeInstance();
			const UAnimationAsset* Clip = N ? N->GetAnimationAsset() : Cast<UAnimationAsset>(M->AnimationData.AnimToPlay);
			const FString Nom = Clip ? Clip->GetName() : FString();
			const int32 I = FMath::Max(Nom.Find(TEXT("_joue_")), Nom.Find(TEXT("_chante")));
			if (I != INDEX_NONE)
			{
				FMusicien Mu;
				Mu.Acteur = A;
				Mu.Mesh = M;
				Mu.Instrument = Nom.Mid(I + 1);                                    // joue_trompette, chante_f...
				Musiciens.Add(Mu);
				bNouveauxMusiciens = true;
				continue;
			}
			if (A->ActorHasTag(TEXT("vc_activite=table"))) Assis.Add(A);
			else if (A->ActorHasTag(TEXT("vc_activite=discussion"))) Causeurs.Add(A);
		}
		FMarcheur Ma;
		Ma.Acteur = A;
		Ma.Mesh = M;
		Ma.bFemme = A->ActorHasTag(TEXT("vc_sexe=F"));
		Ma.Allure = static_cast<float>(Graine(A->GetName()) % 1000u) / 1000.f;
		const TCHAR* Noms[2][4] = { { TEXT("Bip01 L Foot"), TEXT("Bip01-L-Foot"), TEXT("Bip01_L_Foot"), TEXT("foot_l") }, { TEXT("Bip01 R Foot"), TEXT("Bip01-R-Foot"), TEXT("Bip01_R_Foot"), TEXT("foot_r") } };
		for (int32 P = 0; P < 2; ++P) for (const TCHAR* O : Noms[P]) if (Ma.Os[P].IsNone() && M->GetBoneIndex(O) != INDEX_NONE) Ma.Os[P] = O;
		Marcheurs.Add(MoveTemp(Ma));
	}
}

void UVCSonsSousSysteme::FinirBalayage()
{
	// World Partition : les acteurs vont et viennent
	for (auto It = Connus.CreateIterator(); It; ++It) if (!It->IsValid()) It.RemoveCurrent();
	Vehicules.RemoveAllSwap([](const FVehicule& V) { return !V.Acteur.IsValid() || !V.Corps.IsValid(); });
	bNouveauxMusiciens |= Musiciens.RemoveAllSwap([](const FMusicien& M) { return !M.Acteur.IsValid() || !M.Mesh.IsValid(); }) > 0;
	Assis.RemoveAllSwap([](const TWeakObjectPtr<AActor>& A) { return !A.IsValid(); });
	Causeurs.RemoveAllSwap([](const TWeakObjectPtr<AActor>& A) { return !A.IsValid(); });
	MarcheursProches.Reset();
	Marcheurs.RemoveAllSwap([](const FMarcheur& M) { return !M.Acteur.IsValid() || !M.Mesh.IsValid(); });
	if (bNouveauxMusiciens)
	{
		bNouveauxMusiciens = false;
		for (FMusicien& M : Musiciens)
		{
			int32 Voisins = 0;
			for (const FMusicien& Q : Musiciens)
			{
				if (Q.Acteur == M.Acteur) continue;
				if (FVector::Dist2D(Q.Acteur->GetActorLocation(), M.Acteur->GetActorLocation()) < 900.0) ++Voisins;
			}
			M.bFanfare = Voisins >= 2;
			const FName* S = (M.bFanfare ? InstrumentFanfare : InstrumentSolo).Find(M.Instrument);
			if (!S) S = InstrumentFanfare.Find(M.Instrument);
			M.Son = S ? *S : NAME_None;                                          // chanteurs : pas de voix de synthèse, silence
			const FVector L = M.Acteur->GetActorLocation();
			M.Variante = M.bFanfare ? 0 : FMath::Abs(FMath::RoundToInt(L.X / 700.0) + FMath::RoundToInt(L.Y / 1100.0));
		}
	}
	// terrasses et groupes : un son par paquet de gens (mailles de 8 m)
	auto Paquets = [](const TArray<TWeakObjectPtr<AActor>>& L, TArray<TPair<FVector, int32>>& R)
	{
		TMap<FIntPoint, TPair<FVector, int32>> G;
		for (const TWeakObjectPtr<AActor>& A : L)
		{
			const FVector P = A->GetActorLocation();
			TPair<FVector, int32>& E = G.FindOrAdd(FIntPoint(FMath::FloorToInt(P.X / 800.0), FMath::FloorToInt(P.Y / 800.0)), TPair<FVector, int32>(FVector::ZeroVector, 0));
			E.Key += P;
			++E.Value;
		}
		R.Reset();
		for (const auto& Kv : G) if (Kv.Value.Value >= 2) R.Emplace(Kv.Value.Key / Kv.Value.Value + FVector(0, 0, 40), Kv.Value.Value);
	};
	Paquets(Assis, Terrasses);
	Paquets(Causeurs, Groupes);
}

// ------------------------------------------------------------------ événements

void UVCSonsSousSysteme::MajEvenements(const FVector& Oreille)
{
	if (!CVarSonsEvenements.GetValueOnGameThread()) return;
	const FVector2D P = Plan(Oreille);
	const bool bPluie = CVarSonsPluie.GetValueOnGameThread() > 0.2f;
	for (FEvenement& E : Evenements)
	{
		if (Temps < E.Prochain) continue;
		float Poids = 0.f;
		for (const FVector& H : E.Plages) if (DansHeures(Heure, FVector2D(H.X, H.Y))) Poids = FMath::Max(Poids, static_cast<float>(H.Z));
		const bool bIci = E.Rayon >= 0 ? FVector2D::DistSquared(P, E.Point) < E.Rayon * E.Rayon : (E.Espace.IsNone() || (Lieu >= 0 && (Espaces[Lieu].Id == E.Espace || Espaces[Lieu].Type == E.Espace)));
		if (Poids <= 0.f || !bIci || (E.Meteo == 1 && bPluie) || (E.Meteo == 2 && !bPluie))
		{
			E.Prochain = Temps + (Poids <= 0.f ? 10.0 : 1.5) + FMath::FRand();
			continue;
		}
		if (E.Prochain < 0)                                                     // première fois : quelque part dans l'intervalle, pas tous ensemble
		{
			E.Prochain = Temps + FMath::FRandRange(0.0, E.Intervalle.Y) / FMath::Max(Poids, 0.05f);
			continue;
		}
		E.Prochain = Temps + FMath::FRandRange(E.Intervalle.X, E.Intervalle.Y) / FMath::Max(Poids, 0.05f);
		// tirage au poids parmi les sons présents
		float Total = 0.f;
		for (const auto& S : E.Sons) if (NbVariantes(S.Key)) Total += S.Value;
		if (Total <= 0.f) continue;
		float Tirage = FMath::FRand() * Total;
		FName Son;
		for (const auto& S : E.Sons) if (NbVariantes(S.Key)) { Son = S.Key; Tirage -= S.Value; if (Tirage <= 0.f) break; }
		const int32 Variante = Tirer(Son);
		const USoundWave* W = Onde(Son, Variante);
		if (!W) continue;

		const double Z = 100.0 * E.Hauteur;
		FVector Pos, Vitesse = FVector::ZeroVector;
		if (E.Trajet.Num() >= 2)
		{
			// le mobile est au plus près de l'oreille au milieu du son
			double S = 0, Long = 0, Mieux = 1e18;
			for (int32 I = 0; I + 1 < E.Trajet.Num(); ++I)
			{
				const FVector2D A = E.Trajet[I], D = E.Trajet[I + 1] - A;
				const double L = D.Size(), T = FMath::Clamp(FVector2D::DotProduct(P - A, D) / FMath::Max(L * L, 1e-6), 0.0, 1.0), Q = FVector2D::DistSquared(P, A + D * T);
				if (Q < Mieux) { Mieux = Q; S = Long + T * L; }
				Long += L;
			}
			S = FMath::Clamp(S - 0.5 * E.Vitesse * W->Duration, 0.0, Long);
			for (int32 I = 0; I + 1 < E.Trajet.Num(); ++I)
			{
				const FVector2D A = E.Trajet[I], D = E.Trajet[I + 1] - A;
				const double L = D.Size();
				if (S > L && I + 2 < E.Trajet.Num()) { S -= L; continue; }
				const FVector2D U = D.GetSafeNormal(), Q = A + U * FMath::Min(S, L);
				Pos = Ue(Q.X, Q.Y, E.Hauteur);
				Vitesse = FVector(U.X, -U.Y, 0) * 100.0 * E.Vitesse;
				break;
			}
			if (FVector::Dist2D(Pos, Oreille) < 100.0 * E.Distance.X) continue;
		}
		else
		{
			// au hasard autour de l'oreille ; près d'elle, plutôt dans un lieu ouvert que dans un mur
			for (int32 K = 0; K < 6; ++K)
			{
				const double A = FMath::FRandRange(0.0, 2.0 * UE_DOUBLE_PI), D = 100.0 * FMath::FRandRange(E.Distance.X, E.Distance.Y);
				Pos = FVector(Oreille.X + D * FMath::Cos(A), Oreille.Y + D * FMath::Sin(A), Z);
				if (D > 7000.0) break;
				const int32 L = EspaceEn(FVector(Pos.X, Pos.Y, 150.0));
				if (L >= 0 && !Espaces[L].bFerme && (E.Espace.IsNone() || L == Lieu || K >= 3)) break;
			}
			if (Son.ToString().EndsWith(TEXT("_passage")) && Lieu >= 0 && Espaces[Lieu].Pts.Num() > 1)
			{
				// un passage sans trajet donné suit la rue où l'on se trouve
				const FVector2D U = (Espaces[Lieu].Pts[1] - Espaces[Lieu].Pts[0]).GetSafeNormal() * (FMath::RandBool() ? 1.0 : -1.0);
				const double V = E.Vitesse > 0 ? E.Vitesse : 4.5;
				Vitesse = FVector(U.X, -U.Y, 0) * 100.0 * V;
				const FVector Cote = FVector(-Vitesse.Y, Vitesse.X, 0).GetSafeNormal() * FMath::FRandRange(-250.0, 250.0);
				Pos = FVector(Oreille.X, Oreille.Y, Z) + Cote - Vitesse * (0.5 * W->Duration);
			}
		}
		// portée : un son lointain par nature doit rester audible à la distance demandée
		const float Portee = 100.f * FMath::Clamp(static_cast<float>(E.Distance.Y) * 1.9f, 25.f, 1500.f);
		if (FVCVoix* V = Coup(Son, Variante, Pos, Portee, GainHeure(Son), 1.f, true))
		{
			if (!Vitesse.IsNearlyZero()) { V->bMobile = true; V->Vitesse = Vitesse; }
			if (CVarSonsJournal.GetValueOnGameThread()) UE_LOG(LogVCSons, Display, TEXT("evenement %s : %s a %.0f m"), *E.Id.ToString(), *Son.ToString(), FVector::Dist(Pos, Oreille) / 100.0);
		}
	}
}

// ------------------------------------------------------------------ accroches aux autres greffons

void UVCSonsSousSysteme::MajPortes(const FVector& Oreille)
{
	if (Temps < ProchainePorte) return;
	double Pres = 1e18;
	for (const auto& B : Baies) Pres = FMath::Min(Pres, FVector::DistSquared(B.Value.Centre, Oreille));
	const bool bPres = Pres < FMath::Square(2500.0);
	ProchainePorte = Temps + (bPres ? 0.25 : 5.0);
	FString R;
	TArray<TSharedPtr<FJsonValue>> L;
	if (!EtatJson(TEXT("/Script/VCInteractions.VCInteractionSousSysteme"), TEXT("Portes"), this, R) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R), L)) { ProchainePorte = Temps + 10.0; return; }
	for (const TSharedPtr<FJsonValue>& V : L)
	{
		const TSharedPtr<FJsonObject>* O;
		if (!V.IsValid() || !V->TryGetObject(O)) continue;
		const TArray<double> C = Nombres(*O, TEXT("centre"));
		const TArray<TSharedPtr<FJsonValue>>* Va = nullptr;
		if (C.Num() < 3 || !(*O)->TryGetArrayField(TEXT("vantaux"), Va)) continue;
		float P = 0.f;
		for (const TSharedPtr<FJsonValue>& X : *Va) { const TSharedPtr<FJsonObject>* Xo; if (X->TryGetObject(Xo)) P = FMath::Max(P, static_cast<float>(Nombre(*Xo, TEXT("p"), 0))); }
		FBaie& B = Baies.FindOrAdd(static_cast<int32>(Nombre(*O, TEXT("i"), 0)));
		B.Centre = FVector(C[0], C[1], C[2] + 120.0);
		if (B.P >= 0.f)
		{
			const bool bBouge = FMath::Abs(P - B.P) > 0.01f;
			// au départ du battant, et quand il revient dans son cadre
			if ((bBouge && !B.bBouge) || (P < 0.02f && B.P >= 0.02f)) Coup(TEXT("porte_bois"), Tirer(TEXT("porte_bois")), B.Centre, 2500.f, P < 0.02f ? 1.f : 0.6f);
			B.bBouge = bBouge;
		}
		B.P = P;
	}
	// un intérieur s'ouvre par la plus ouverte des portes proches de son passage
	for (FEspace& E : Espaces)
	{
		if (!E.bFerme || E.Portes.IsEmpty()) continue;
		float O = -1.f;
		for (const auto& B : Baies) for (const FVector& Q : E.Portes) if (FVector::DistSquared2D(B.Value.Centre, Q) < FMath::Square(450.0)) O = FMath::Max(O, B.Value.P);
		if (O >= 0.f) E.Ouverture = O;
	}
}

void UVCSonsSousSysteme::MajVivant(const FVector& Oreille, float Dt)
{
	// ---- dialogue avec le joueur : l'ambiance s'efface un peu
	bDialogue = false;
	if (UGameInstance* G = GetWorld()->GetGameInstance())
	{
		if (UClass* C = FindObject<UClass>(nullptr, TEXT("/Script/VCDialogue.VCDialogueSousSysteme")); C && C->IsChildOf(UGameInstanceSubsystem::StaticClass()))
		{
			UGameInstanceSubsystem* S = G->GetSubsystemBase(C);
			UFunction* F = S ? S->FindFunction(TEXT("EstOuverte")) : nullptr;
			struct { bool R = false; uint8 Reserve[15] = {}; } P;
			if (F && F->ParmsSize <= sizeof(P)) { S->ProcessEvent(F, &P); bDialogue = P.R; }
		}
	}
	// ---- passants proches, pour leurs pas
	MarcheursProches.Reset();
	const int32 Max = FMath::Clamp(CVarSonsPassants.GetValueOnGameThread(), 0, 8);
	if (Max > 0)
	{
		TArray<TPair<double, int32>, TInlineAllocator<64>> L;
		for (int32 I = 0; I < Marcheurs.Num(); ++I)
		{
			const USkeletalMeshComponent* M = Marcheurs[I].Mesh.Get();
			if (!M) continue;
			const double D = FVector::DistSquared(M->GetComponentLocation(), Oreille);
			if (D < FMath::Square(1300.0)) L.Emplace(D, I);
		}
		L.Sort([](const TPair<double, int32>& A, const TPair<double, int32>& B) { return A.Key < B.Key; });
		for (int32 I = 0; I < FMath::Min(Max, L.Num()); ++I) MarcheursProches.Add(L[I].Value);
	}
	if (!CVarSonsVivant.GetValueOnGameThread()) return;
	MajPortes(Oreille);

	// ---- voix : quand un visage se met à parler
	if (Temps >= ProchainVisage)
	{
		ProchainVisage = Temps + 0.4;
		FString R;
		TSharedPtr<FJsonObject> O;
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (NbVariantes(TEXT("voix_passants")) && EtatJson(TEXT("/Script/VCVisage.VCVisageSousSysteme"), TEXT("Etat"), this, R) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R), O) && O.IsValid() && O->TryGetArrayField(TEXT("visages"), L))
		{
			TMap<FString, bool> Neuf;
			for (const TSharedPtr<FJsonValue>& V : *L)
			{
				const TSharedPtr<FJsonObject>* E;
				bool bParle = false;
				if (!V.IsValid() || !V->TryGetObject(E)) continue;
				(*E)->TryGetBoolField(TEXT("parle"), bParle);
				const FString Nom = Texte(*E, TEXT("nom"));
				Neuf.Add(Nom, bParle);
				const bool* Avant = Parlent.Find(Nom);
				if (!bParle || (Avant && *Avant) || Nombre(*E, TEXT("m"), 100) > 14.0 || Temps - DerniereParole < 0.8) continue;
				for (FMarcheur& M : Marcheurs)
				{
					if (!M.Acteur.IsValid() || !M.Mesh.IsValid() || Temps - M.Parole < 5.0 || M.Acteur->GetName() != Nom) continue;
					// un timbre par personne : la variante et la hauteur viennent de son nom
					const uint32 Gr = Graine(Nom);
					M.Parole = DerniereParole = Temps;
					if (FVCVoix* Vx = Coup(TEXT("voix_passants"), Gr % FMath::Max(1, NbVariantes(TEXT("voix_passants"))), M.Mesh->GetComponentLocation() + FVector(0, 0, 155), 1600.f, bDialogue ? 0.5f : 1.f, (M.bFemme ? 1.12f : 0.92f) + 0.08f * M.Allure, true))
					{
						Vx->Ancre = M.Mesh.Get();
						Vx->Decalage = FVector(0, 0, 155);
						Vx->bMobile = true;
					}
					break;
				}
			}
			Parlent = MoveTemp(Neuf);
		}
	}

	// ---- applaudissements : la foule de VCFoule bat des mains ; sans elle, de temps en temps à la fin d'un chorus
	const FMusicien* Proche = nullptr;
	double Mieux = FMath::Square(3000.0);
	for (const FMusicien& M : Musiciens)
	{
		if (!M.Acteur.IsValid() || !M.Mesh.IsValid()) continue;
		const double D = FVector::DistSquared(M.Acteur->GetActorLocation(), Oreille);
		if (D < Mieux) { Mieux = D; Proche = &M; }
	}
	if (Proche)
	{
		struct { const UObject* Contexte; FVector Lieu; float R; } P = { this, Proche->Acteur->GetActorLocation(), -1.f };
		const bool bFoule = Appeler(TEXT("/Script/VCFoule.VCFouleSousSysteme"), TEXT("Applaudissements"), P) && P.R >= 0.f;
		const double Chorus = 48.0 * 11.6666667 / 24.0;                          // 48 noires des musiciens : 23,33 s
		const bool bFin = FMath::FloorToDouble(Temps / Chorus) > FMath::FloorToDouble(DernierChorus / Chorus);
		if (bFin) DernierChorus = Temps;
		if (bFoule ? (P.R > 0.15f && Temps - DernierApplaudissement > 2.6) : (bFin && FMath::FRand() < 0.55f))
		{
			DernierApplaudissement = Temps;
			Coup(TEXT("applaudissements"), Tirer(TEXT("applaudissements")), Proche->Acteur->GetActorLocation() + Proche->Mesh->GetRightVector() * 300.0 + FVector(0, 0, 120), 3500.f, bFoule ? FMath::Clamp(0.3f + 0.7f * P.R, 0.f, 1.f) : 0.8f);
		}
	}

	// ---- bêtes : un chien qui s'assoit ou se relève, un chat dérangé, une mouette et des pigeons qui s'envolent
	if (Temps >= ProchainAnimaux)
	{
		ProchainAnimaux = Temps + 0.5;
		FString R;
		TSharedPtr<FJsonObject> O;
		if (EtatJson(TEXT("/Script/VCAnimaux.VCAnimauxSousSysteme"), TEXT("Etat"), this, R) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(R), O) && O.IsValid())
		{
			const int32 Vol = static_cast<int32>(Nombre(O, TEXT("pigeons_en_vol"), 0));
			if (Vol >= PigeonsEnVol + 2 && Temps - DernierEnvol > 4.0)
			{
				// la grappe la plus proche : c'est elle que le joueur vient de lever
				const FSource* S = nullptr;
				double D = FMath::Square(2500.0);
				for (const FSource& X : Sources)
				{
					if (X.Son != TEXT("pigeons_roucoulement")) continue;
					const double Q = FVector::DistSquared2D(X.Pos, Oreille);
					if (Q < D) { D = Q; S = &X; }
				}
				if (S) { DernierEnvol = Temps; Coup(TEXT("pigeons_envol"), Tirer(TEXT("pigeons_envol")), S->Pos, 2500.f, 1.f); }
			}
			PigeonsEnVol = Vol;
			const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
			if (O->TryGetArrayField(TEXT("detail"), L))
			{
				TMap<int32, int32> Neuf;
				TMap<FString, int32> Rangs;
				for (const TSharedPtr<FJsonValue>& V : *L)
				{
					const TSharedPtr<FJsonObject>* E;
					if (!V.IsValid() || !V->TryGetObject(E)) continue;
					const FString Espece = Texte(*E, TEXT("espece"));
					const int32 Etat = static_cast<int32>(Nombre(*E, TEXT("etat"), 0));
					const int32 Cle = static_cast<int32>(GetTypeHash(Espece)) * 31 + Rangs.FindOrAdd(Espece)++;
					Neuf.Add(Cle, Etat);
					const int32* Avant = EtatsBetes.Find(Cle);
					if (!Avant || *Avant == Etat) continue;
					TArray<FString> Q;
					Texte(*E, TEXT("pos")).ParseIntoArray(Q, TEXT(" "));
					if (Q.Num() < 3) continue;
					const FVector Pos(FCString::Atod(*Q[0]), FCString::Atod(*Q[1]), FCString::Atod(*Q[2]) + 40.0);
					if (Espece.Contains(TEXT("mouette"))) { if (Etat == 1) Coup(TEXT("mouette"), Tirer(TEXT("mouette")), Pos, 6000.f, 1.f, 1.f, true); }
					else if (Espece.Contains(TEXT("chat"))) { if (Etat == 1) Coup(TEXT("chat_miaule"), Tirer(TEXT("chat_miaule")), Pos, 2000.f, 1.f, 1.f, true); }
					else if (Etat == 5 && FMath::FRand() < 0.35f)                    // chien proche : seulement si la banque a un son de près
					{
						const FName Son = NbVariantes(TEXT("chien_aboie")) ? TEXT("chien_aboie") : TEXT("chien_lointain");
						Coup(Son, Tirer(Son), Pos, 3000.f, 1.f, 1.f, true);
					}
				}
				EtatsBetes = MoveTemp(Neuf);
			}
		}
		else
		{
			// sans VCAnimaux : envol quand le joueur passe à moins de 3 m d'une grappe
			const APlayerController* PC = GetWorld()->GetFirstPlayerController();
			if (const APawn* Perso = PC ? PC->GetPawn() : nullptr)
			{
				for (FSource& S : Sources)
				{
					if (S.Son != TEXT("pigeons_roucoulement") || S.SonGoutte.IsNone() || Temps - S.Envol < 40.0) continue;
					if (FVector::DistSquared2D(S.Pos, Perso->GetActorLocation()) < FMath::Square(300.0) && Perso->GetVelocity().Size2D() > 60.0)
					{
						S.Envol = Temps;
						Coup(S.SonGoutte, Tirer(S.SonGoutte), S.Pos, 2500.f, 1.f);
					}
				}
			}
		}
	}
}

// ------------------------------------------------------------------ pas

/** Vrai quand un pied vient de se poser : sa cheville redescend au plus bas de son cycle. Repli : un pas tous les 70 cm. */
bool UVCSonsSousSysteme::Pose(FPieds& P, const USkeletalMeshComponent* M, const FName Os[2], double Sol, double Vitesse, float Dt) const
{
	if (Vitesse < 25.0) { P.Parcouru = 0.0; P.EnLAir[0] = P.EnLAir[1] = false; return false; }
	P.Parcouru += Vitesse * Dt;
	bool bPose = false;
	for (int32 I = 0; I < 2 && M; ++I)
	{
		if (Os[I].IsNone() || M->GetBoneIndex(Os[I]) == INDEX_NONE) continue;
		const float H = static_cast<float>(M->GetSocketLocation(Os[I]).Z - Sol);
		P.Bas[I] = FMath::Min(P.Bas[I] + 3.f * Dt, H);
		if (H > P.Bas[I] + 5.f) P.EnLAir[I] = true;
		else if (P.EnLAir[I] && H < P.Bas[I] + 2.5f) { P.EnLAir[I] = false; bPose = true; }
	}
	if (!bPose && P.Parcouru > 70.0 && Temps - P.Dernier > 1.1) bPose = true;
	if (!bPose || Temps - P.Dernier < 0.22) return false;
	P.Dernier = Temps;
	P.Parcouru = 0.0;
	return true;
}

FName UVCSonsSousSysteme::SolSous(const FVector& P, const AActor* Sauf) const
{
	FName Jeu = TEXT("pas_brique");
	FHitResult Touche;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCSonsSol), true, Sauf);
	Q.bReturnFaceIndex = true;
	if (GetWorld()->LineTraceSingleByChannel(Touche, P + FVector(0, 0, 90), P - FVector(0, 0, 80), ECC_Visibility, Q) && Touche.GetComponent())
	{
		int32 Section = 0;
		const UMaterialInterface* Mat = Touche.FaceIndex != INDEX_NONE ? Touche.GetComponent()->GetMaterialFromCollisionFaceIndex(Touche.FaceIndex, Section) : nullptr;
		if (!Mat) Mat = Touche.GetComponent()->GetMaterial(0);
		if (Mat)
		{
			FString Nom = Mat->GetName();
			if (!Nom.RemoveFromStart(TEXT("MI_Int_"))) Nom.RemoveFromStart(TEXT("MI_"));
			for (const auto& S : Sols) if (Nom.StartsWith(S.Key)) { Jeu = S.Value; break; }
			if (CVarSonsJournal.GetValueOnGameThread() > 1) UE_LOG(LogVCSons, Display, TEXT("pas sur %s -> %s"), *Mat->GetName(), *Jeu.ToString());
		}
	}
	return CVarSonsPluie.GetValueOnGameThread() > 0.3f && EspaceEn(P, true) < 0 ? FName(TEXT("pas_mouille")) : Jeu;
}

void UVCSonsSousSysteme::MajPas(float Dt)
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!C || !CVarSonsPas.GetValueOnGameThread() || !C->GetCharacterMovement() || !C->GetCharacterMovement()->IsMovingOnGround()) return;
	static const FName Os[2] = { TEXT("foot_l"), TEXT("foot_r") };
	const double Vit = C->GetVelocity().Size2D();
	const FVector L = C->GetActorLocation();
	const double Sol = L.Z - (C->GetCapsuleComponent() ? C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f);
	if (!Pose(PiedsJoueur, C->GetMesh(), Os, Sol, Vit, Dt)) return;
	DernierSol = SolSous(FVector(L.X, L.Y, Sol), C);
	if (!NbVariantes(DernierSol)) return;
	const bool bTalons = CVarSonsTalons.GetValueOnGameThread() != 0;
	Coup(DernierSol, Tirer(DernierSol), FVector(L.X, L.Y, Sol), 2500.f, FMath::Clamp(0.55f + static_cast<float>(Vit) / 800.f, 0.55f, 1.f) * (bTalons ? 1.15f : 1.f), FMath::FRandRange(0.95f, 1.06f) * (bTalons ? 1.16f : 1.f));
}

void UVCSonsSousSysteme::MajPasPassants(const FVector& Oreille, float Dt)
{
	for (const int32 I : MarcheursProches)
	{
		if (!Marcheurs.IsValidIndex(I)) continue;
		FMarcheur& M = Marcheurs[I];
		const USkeletalMeshComponent* Me = M.Mesh.Get();
		if (!Me || Dt < 1e-4f) continue;
		const FVector L = Me->GetComponentLocation();
		const double Vit = Temps - M.Vu < 0.3 ? FVector::Dist2D(L, M.Avant) / Dt : 0.0;
		M.Avant = L;
		M.Vu = Temps;
		if (Vit > 600.0 || !Pose(M.Pieds, Me, M.Os, L.Z, Vit, Dt)) continue;
		if (Temps - M.SolQuand > 2.0) { M.SolQuand = Temps; M.Sol = SolSous(L, M.Acteur.Get()); }
		if (!NbVariantes(M.Sol)) continue;
		// chaussures : une femme sur trois en talons, les hommes plus lourds ; chacun garde son timbre
		const bool bTalons = M.bFemme && M.Allure > 0.66f;
		const float Haut = (bTalons ? 1.18f : M.bFemme ? 1.05f : 0.93f) + 0.06f * (M.Allure - 0.5f);
		Coup(M.Sol, Tirer(M.Sol), L, 1400.f, (bTalons ? 0.6f : 0.42f) * FMath::Clamp(0.7f + static_cast<float>(Vit) / 450.f, 0.7f, 1.2f), Haut * FMath::FRandRange(0.97f, 1.04f), true);
	}
}
