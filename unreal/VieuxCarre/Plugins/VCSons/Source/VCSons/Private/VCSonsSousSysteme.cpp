// Sons du Vieux Carré (chantier S1) : partition, voix et mixage. Voir docs/SONS.md.
//  - fonds 2D en fondu selon la zone et l'heure ; sources placées, sorties de commerces : les plus utiles jouent ;
//  - chaque voix suit son parcours jusqu'à l'oreille (murs, coins de rue, portes : VCSonsAcoustique.cpp) ;
//  - sons portés par la foule, événements, pas (VCSonsVivant.cpp) : aucun autre greffon n'est modifié ni exigé ;
//  - musiciens : la piste et l'animation partent de la même horloge (la position du clip est recalée sur la musique).
// Console : vc.sons 0 coupe tout ; les autres réglages commencent par vc.sons. ; vc.sons.bilan écrit l'état.
#include "VCSonsSousSysteme.h"

#include "Animation/AnimSingleNodeInstance.h"
#include "AudioDevice.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundSubmix.h"
#include "Sound/SoundWave.h"
#include "UObject/UnrealType.h"
#include "VCSonsOutils.h"

using namespace VCSons;

DEFINE_LOG_CATEGORY(LogVCSons);

static TAutoConsoleVariable<int32> CVarSons(TEXT("vc.sons"), 1, TEXT("Sons du quartier (S1) : 1 actifs, 0 tout coupé."));
static TAutoConsoleVariable<float> CVarVolume(TEXT("vc.sons.volume"), 0.8f, TEXT("Volume général des sons du quartier (0 à 1)."));
static TAutoConsoleVariable<float> CVarFamille[4] = {
	TAutoConsoleVariable<float>(TEXT("vc.sons.volume.ambiance"), 1.f, TEXT("Volume de l'ambiance (0 à 1).")),
	TAutoConsoleVariable<float>(TEXT("vc.sons.volume.musique"), 1.f, TEXT("Volume de la musique (0 à 1).")),
	TAutoConsoleVariable<float>(TEXT("vc.sons.volume.voix"), 1.f, TEXT("Volume des voix de la rue (0 à 1).")),
	TAutoConsoleVariable<float>(TEXT("vc.sons.volume.pas"), 1.f, TEXT("Volume des pas (0 à 1).")) };
static TAutoConsoleVariable<float> CVarHeure(TEXT("vc.sons.heure"), -1.f, TEXT("Heure du jeu pour les sons (0 à 24) ; -1 : horloge propre (12 h le jour, 21 h la nuit au départ)."));
static TAutoConsoleVariable<float> CVarHorloge(TEXT("vc.sons.horloge"), 1.f, TEXT("Vitesse de l'horloge des sons (1 : temps réel ; 60 : une heure par minute)."));
static TAutoConsoleVariable<int32> CVarVoix(TEXT("vc.sons.voix"), 34, TEXT("Nombre de boucles jouées au plus (12 sons brefs s'y ajoutent)."));
static TAutoConsoleVariable<int32> CVarSynchro(TEXT("vc.sons.synchro"), 1, TEXT("Musiciens : 1 l'animation est calée sur la musique, 0 laissée libre."));
static TAutoConsoleVariable<int32> CVarDoppler(TEXT("vc.sons.doppler"), 1, TEXT("Effet Doppler des voitures, calèches et sons qui passent."));
static TAutoConsoleVariable<float> CVarDialogue(TEXT("vc.sons.dialogue"), 0.6f, TEXT("Gain de l'ambiance, de la musique et des voix de la rue pendant un dialogue."));
TAutoConsoleVariable<float> CVarSonsPluie(TEXT("vc.sons.pluie"), 0.f, TEXT("Pluie et vent d'orage (0 à 1)."));
TAutoConsoleVariable<float> CVarSonsRayons(TEXT("vc.sons.rayons"), 3.f, TEXT("Rayons d'occultation par image, environ (0 : l'état des voix ne change plus)."));
TAutoConsoleVariable<int32> CVarSonsOccultation(TEXT("vc.sons.occultation"), 1, TEXT("Sons étouffés derrière les bâtiments et portés par le coin de rue."));
TAutoConsoleVariable<int32> CVarSonsEspaces(TEXT("vc.sons.espaces"), 1, TEXT("Acoustique du lieu : réverbération, écho des façades, dedans et dehors."));
TAutoConsoleVariable<int32> CVarSonsCasque(TEXT("vc.sons.casque"), 0, TEXT("1 : son binaural pour le casque (Resonance Audio), 0 : haut-parleurs."));
TAutoConsoleVariable<int32> CVarSonsEvenements(TEXT("vc.sons.evenements"), 1, TEXT("Événements brefs de la partition (oiseaux, livraisons, rires...)."));
TAutoConsoleVariable<int32> CVarSonsVivant(TEXT("vc.sons.vivant"), 1, TEXT("Sons accrochés aux personnages, aux animaux et aux portes."));
TAutoConsoleVariable<int32> CVarSonsPas(TEXT("vc.sons.pas"), 1, TEXT("Pas du joueur : 1 actifs, 0 coupés."));
TAutoConsoleVariable<int32> CVarSonsPassants(TEXT("vc.sons.pas.passants"), 5, TEXT("Nombre de passants proches dont on entend les pas (0 à 8)."));
TAutoConsoleVariable<int32> CVarSonsTalons(TEXT("vc.sons.pas.talons"), 0, TEXT("Chaussures du joueur : 0 semelles plates, 1 talons."));
TAutoConsoleVariable<int32> CVarSonsJournal(TEXT("vc.sons.journal"), 0, TEXT("1 : bilan des voix et sol sous les pieds dans le journal."));

static FAutoConsoleCommandWithWorld CmdCloches(TEXT("vc.sons.cloches"), TEXT("Sonne le carillon et l'heure maintenant."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (UVCSonsSousSysteme* S = W ? W->GetSubsystem<UVCSonsSousSysteme>() : nullptr) S->SonnerCloches(); }));
static FAutoConsoleCommandWithWorld CmdBilan(TEXT("vc.sons.bilan"), TEXT("Écrit l'état des voix dans le journal."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (UVCSonsSousSysteme* S = W ? W->GetSubsystem<UVCSonsSousSysteme>() : nullptr) UE_LOG(LogVCSons, Display, TEXT("%s"), *S->Bilan()); }));

namespace
{
	constexpr int32 COUPS_MAX = 12, COUPS_RESERVE = 4;                     // les événements laissent toujours de la place aux pas

	int32 FormeDe(const FString& F)
	{
		return F == TEXT("cercle") ? 1 : F == TEXT("bande") ? 2 : F == TEXT("rectangle") ? 3 : F == TEXT("polygone") ? 4 : 0;
	}

	int32 IndiceFamille(FName F)
	{
		return F == TEXT("ambiance") ? 0 : F == TEXT("musique") ? 1 : F == TEXT("voix") ? 2 : F == TEXT("pas") ? 3 : -1;
	}
}

bool UVCSonsSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && !W->GetName().Contains(TEXT("L_Bayou")) && !W->GetName().Contains(TEXT("L_GardenDistrict")) && !W->GetName().Contains(TEXT("L_RouteFleuve")) && !W->GetName().Contains(TEXT("L_P2")) && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && !IsRunningDedicatedServer() && !IsRunningCommandlet();
}

void UVCSonsSousSysteme::Deinitialize()
{
	Coupe();
	Super::Deinitialize();
}

void UVCSonsSousSysteme::ReglerVolume(FName Famille, float Volume)
{
	const int32 I = IndiceFamille(Famille);
	(I >= 0 ? CVarFamille[I] : CVarVolume)->SetWithCurrentPriority(FMath::Clamp(Volume, 0.f, 1.f));
}

float UVCSonsSousSysteme::VolumeFamille(FName Famille) const
{
	const int32 I = IndiceFamille(Famille);
	return (I >= 0 ? CVarFamille[I] : CVarVolume).GetValueOnGameThread();
}

bool UVCSonsSousSysteme::Charger()
{
	FString Brut;
	const FString Chemin = FPaths::ProjectDir() / TEXT("Data/sons.json");
	TSharedPtr<FJsonObject> R;
	if (!FFileHelper::LoadFileToString(Brut, *Chemin) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Brut), R) || !R)
	{
		UE_LOG(LogVCSons, Warning, TEXT("pas de %s : aucun son (étape « sons », unreal/scripts/sons.py)"), *Chemin);
		return false;
	}
	const TSharedPtr<FJsonObject>* O;
	if (R->TryGetObjectField(TEXT("catalogue"), O))
	{
		for (const auto& Kv : (*O)->Values)
		{
			const TSharedPtr<FJsonObject> D = Kv.Value->AsObject();
			FSonDef Def;
			Def.Volume = Nombre(D, TEXT("volume"), 1.0);
			D->TryGetBoolField(TEXT("boucle"), Def.bBoucle);
			D->TryGetBoolField(TEXT("air"), Def.bAir);
			const FString Rang = Texte(D, TEXT("priorite"));                       // 0 à 10 ; « P1 » à « P3 » dans l'ancien format
			Def.Priorite = Rang == TEXT("P1") ? 8.f : Rang == TEXT("P2") ? 5.f : Rang == TEXT("P3") ? 3.f : FMath::Clamp(static_cast<float>(Nombre(D, TEXT("priorite"), 5.0)), 0.f, 10.f);
			Paire(D, TEXT("hauteur"), Def.Hauteur);
			Paire(D, TEXT("volume_db"), Def.VolumeDb);
			const TArray<TSharedPtr<FJsonValue>>* Cs = nullptr;
			if (D->TryGetArrayField(TEXT("couches"), Cs))
			{
				for (const TSharedPtr<FJsonValue>& Cv : *Cs)
				{
					const TSharedPtr<FJsonObject>* Co;
					if (!Cv.IsValid() || !Cv->TryGetObject(Co)) continue;
					FCouche C;
					C.Son = FName(*Texte(*Co, TEXT("son")));
					C.Min = 100.f * Nombre(*Co, TEXT("distance_min"), 0);
					C.Max = 100.f * Nombre(*Co, TEXT("distance_max"), 1e4);
					C.Gain = Lin(Nombre(*Co, TEXT("gain_db"), 0));
					if (!C.Son.IsNone() && C.Max > C.Min) Def.Couches.Add(C);
				}
			}
			const FString Nm(Kv.Key);
			for (const TCHAR* M : { TEXT("musique"), TEXT("musicien_"), TEXT("fanfare"), TEXT("solo_") }) if (Nm.StartsWith(M)) Def.Famille = 1;
			for (const TCHAR* M : { TEXT("voix"), TEXT("rire"), TEXT("appel_"), TEXT("conversation"), TEXT("discussion"), TEXT("terrasse"), TEXT("salle_"), TEXT("applaudissements") }) if (Nm.StartsWith(M)) Def.Famille = 2;
			if (Nm.StartsWith(TEXT("pas_"))) Def.Famille = 3;
			const TArray<TSharedPtr<FJsonValue>>* F;
			if (D->TryGetArrayField(TEXT("fichiers"), F))
			{
				for (const TSharedPtr<FJsonValue>& V : *F)
				{
					const FString S = V->AsString();
					if (S.StartsWith(TEXT("synthese/"))) Def.Fichiers.Add(FPaths::GetBaseFilename(S));
				}
			}
			Catalogue.Add(FName(*FString(Kv.Key)), MoveTemp(Def));
		}
	}
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (R->TryGetArrayField(TEXT("fonds"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> E = V->AsObject();
			FFond F;
			F.Son = FName(*Texte(E, TEXT("son")));
			F.Forme = FormeDe(Texte(E, TEXT("forme")));
			F.Fondu = FMath::Max(Nombre(E, TEXT("fondu"), 4.0), 0.1);
			F.Volume = Nombre(E, TEXT("volume"), 1.0);
			F.Variante = Nombre(E, TEXT("variante"), 0);
			Paire(E, TEXT("heures"), F.H);
			E->TryGetBoolField(TEXT("interieur"), F.bInterieur);
			FVector2D C, X, Y;
			if (F.Forme == 1 && Paire(E, TEXT("centre"), C)) { F.Pts = { C }; F.Rayon = Nombre(E, TEXT("rayon"), 10); }
			else if (F.Forme == 3 && Paire(E, TEXT("x"), X) && Paire(E, TEXT("y"), Y)) { F.Pts = { FVector2D(X.X, Y.X), FVector2D(X.Y, Y.X), FVector2D(X.Y, Y.Y), FVector2D(X.X, Y.Y) }; F.Forme = 4; }
			else { F.Pts = Points(E, TEXT("points")); F.Rayon = Nombre(E, TEXT("demi_largeur"), 0); }
			Fonds.Add(MoveTemp(F));
		}
	}
	// espaces du format 7 ; sinon les zones de l'ancien format, avec des valeurs types
	auto AjouterEspace = [this](FEspace&& E)
	{
		if (E.Pts.Num() < 3) return;
		E.Boite = FBox2D(E.Pts);
		for (int32 I = 0, J = E.Pts.Num() - 1; I < E.Pts.Num(); J = I++) E.Aire += 0.5 * (E.Pts[J].X * E.Pts[I].Y - E.Pts[I].X * E.Pts[J].Y);
		E.Aire = FMath::Abs(E.Aire);
		E.bFerme = E.Type == TEXT("nef") || E.Type == TEXT("interieur");
		E.Ouverture = E.Type == TEXT("nef") ? 0.25f : 0.6f;                       // sans VCInteractions ; sinon les vraies portes (MajPortes)
		Espaces.Add(MoveTemp(E));
	};
	if (R->TryGetArrayField(TEXT("espaces"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject>* Eo;
			if (!V.IsValid() || !V->TryGetObject(Eo)) continue;
			FEspace E;
			E.Id = FName(*Texte(*Eo, TEXT("id")));
			E.Type = FName(*Texte(*Eo, TEXT("type")));
			E.Pts = Points(*Eo, TEXT("polygone"));
			FVector2D Z;
			if (Paire(*Eo, TEXT("z"), Z)) { E.Z0 = Z.X; E.Z1 = Z.Y; }
			E.Rt60 = Nombre(*Eo, TEXT("rt60"), 0.5);
			E.Humide = FMath::Clamp(static_cast<float>(Nombre(*Eo, TEXT("humide"), 0.2)), 0.f, 1.f);
			E.PasseBas = FMath::Clamp(static_cast<float>(Nombre(*Eo, TEXT("passe_bas_dehors"), 20000.0)), 100.f, 20000.f);
			for (const TArray<double>& P : Lignes(*Eo, TEXT("porte"))) if (P.Num() >= 3) E.Portes.Add(Ue(P[0], P[1], P[2]));
			AjouterEspace(MoveTemp(E));
		}
	}
	if (R->TryGetObjectField(TEXT("acoustique"), O) && (*O)->TryGetArrayField(TEXT("zones"), A))
	{
		const bool bAnciennes = Espaces.IsEmpty();
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> Z = V->AsObject();
			if (!Z.IsValid()) continue;
			const int32 Forme = FormeDe(Texte(Z, TEXT("forme")));
			FEspace E;
			E.Id = FName(*Texte(Z, TEXT("id")));
			E.Type = FName(*Texte(Z, TEXT("type")));
			FVector2D C, X, Y;
			if (Forme == 1 && Paire(Z, TEXT("centre"), C))
			{
				const double Rayon = Nombre(Z, TEXT("rayon"), 10);
				for (int32 I = 0; I < 16; ++I) E.Pts.Add(C + Rayon * FVector2D(FMath::Cos(I * UE_PI / 8), FMath::Sin(I * UE_PI / 8)));
			}
			else if (Forme == 3 && Paire(Z, TEXT("x"), X) && Paire(Z, TEXT("y"), Y)) E.Pts = { FVector2D(X.X, Y.X), FVector2D(X.Y, Y.X), FVector2D(X.Y, Y.Y), FVector2D(X.X, Y.Y) };
			else if (Forme == 2)
			{
				const TArray<FVector2D> P = Points(Z, TEXT("points"));
				if (P.Num() < 2) continue;
				for (const FVector2D& N : P)                                            // bouts de tronçon : les carrefours
				{
					const FVector2D U(100 * N.X, -100 * N.Y);
					if (!Noeuds.ContainsByPredicate([&U](const FVector2D& M) { return FVector2D::DistSquared(M, U) < 400.0 * 400.0; })) Noeuds.Add(U);
				}
				const FVector2D U = (P.Last() - P[0]).GetSafeNormal(), W = FVector2D(-U.Y, U.X) * Nombre(Z, TEXT("demi_largeur"), 6);
				E.Pts = { P[0] + W, P.Last() + W, P.Last() - W, P[0] - W };
			}
			else E.Pts = Points(Z, TEXT("points"));
			if (!bAnciennes) continue;
			const bool bNef = E.Type == TEXT("nef"), bRue = E.Type == TEXT("rue_etroite"), bBerge = E.Type == TEXT("berge");
			E.Rt60 = bNef ? 5.5f : bRue ? 0.9f : bBerge ? 0.2f : 0.6f;
			E.Humide = bNef ? 0.75f : bRue ? 0.3f : bBerge ? 0.05f : 0.12f;
			E.PasseBas = bNef ? 700.f : 20000.f;
			if (bNef) E.Z1 = 25;
			AjouterEspace(MoveTemp(E));
		}
	}
	if (R->TryGetObjectField(TEXT("densite"), O))
	{
		for (const auto& Kv : (*O)->Values)
		{
			TArray<FVector2D> C = Points(*O, *FString(Kv.Key));
			C.Sort([](const FVector2D& X, const FVector2D& Y) { return X.X < Y.X; });
			if (C.Num()) Densites.Add(FName(*FString(Kv.Key)), MoveTemp(C));
		}
	}
	if (R->TryGetArrayField(TEXT("evenements"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject>* Eo;
			if (!V.IsValid() || !V->TryGetObject(Eo)) continue;
			const TSharedPtr<FJsonObject>& E = *Eo;
			FEvenement Ev;
			Ev.Id = FName(*Texte(E, TEXT("id")));
			const TArray<TSharedPtr<FJsonValue>>* Ls = nullptr;
			if (E->TryGetArrayField(TEXT("sons"), Ls) || E->TryGetArrayField(TEXT("son"), Ls))       // [nom, poids] ou nom seul
			{
				for (const TSharedPtr<FJsonValue>& Sv : *Ls)
				{
					const TArray<TSharedPtr<FJsonValue>>* Pr = nullptr;
					FString Nm;
					double Pd = 1.0;
					if (Sv->TryGetArray(Pr) && Pr->Num()) { (*Pr)[0]->TryGetString(Nm); if (Pr->Num() > 1) (*Pr)[1]->TryGetNumber(Pd); }
					else Sv->TryGetString(Nm);
					if (!Nm.IsEmpty() && Pd > 0) Ev.Sons.Emplace(FName(*Nm), Pd);
				}
			}
			else if (const FString Nm = Texte(E, TEXT("son")); !Nm.IsEmpty()) Ev.Sons.Emplace(FName(*Nm), 1.f);
			const TSharedPtr<FJsonObject>* Z;
			const TSharedPtr<FJsonObject>& Oz = E->TryGetObjectField(TEXT("zone"), Z) ? *Z : E;
			if (Paire(Oz, TEXT("point"), Ev.Point)) Ev.Rayon = Nombre(Oz, TEXT("rayon"), 50);
			else Ev.Espace = FName(*Texte(E, TEXT("zone")));
			for (const TArray<double>& P : Lignes(E, TEXT("heures"))) if (P.Num() >= 2) Ev.Plages.Add(FVector(P[0], P[1], P.Num() > 2 ? P[2] : 1.0));
			if (Ev.Plages.IsEmpty()) Ev.Plages.Add(FVector(0, 24, 1));
			Paire(E, TEXT("intervalle_s"), Ev.Intervalle);
			Paire(E, TEXT("distance_m"), Ev.Distance);
			FVector2D Hz;
			Ev.Hauteur = Paire(E, TEXT("hauteur_m"), Hz) ? 0.5 * (Hz.X + Hz.Y) : Nombre(E, TEXT("hauteur_m"), 1.5);
			const FString Me = Texte(E, TEXT("meteo"));
			Ev.Meteo = Me == TEXT("sec") ? 1 : Me == TEXT("pluie") ? 2 : 0;
			Ev.Trajet = Points(E, TEXT("trajet"));
			Ev.Vitesse = Nombre(E, TEXT("vitesse_ms"), 0);
			if (Ev.Sons.Num()) Evenements.Add(MoveTemp(Ev));
		}
	}
	if (R->TryGetArrayField(TEXT("sources"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> E = V->AsObject();
			FSource S;
			const FString Son = Texte(E, TEXT("son"));
			if (Son.StartsWith(TEXT("musicien_")) || Son == TEXT("fanfare")) continue;        // joués par les musiciens eux-mêmes (balayage)
			S.Son = S.Famille = FName(*Son);
			S.Pos = Ue(Nombre(E, TEXT("x"), 0), Nombre(E, TEXT("y"), 0), Nombre(E, TEXT("z"), 1));
			S.Portee = 100.f * Nombre(E, TEXT("portee"), 30);
			S.Variante = Nombre(E, TEXT("variante"), Sources.Num() % 16);
			S.VoixMax = Son == TEXT("circulation_lointaine") ? 2 : 1;
			Paire(E, TEXT("heures"), S.H);
			const TSharedPtr<FJsonObject>* D;
			if (E->TryGetObjectField(TEXT("declenchement"), D))
			{
				S.bBoucle = false;
				const FString Type = Texte(*D, TEXT("type"));
				if (Type == TEXT("cloches")) S.Famille = TEXT("cloches");
				else if (Type == TEXT("horaire")) { S.Famille = TEXT("horaire"); Paire(*D, TEXT("a"), S.Intervalle); }
				else Paire(*D, TEXT("intervalle_s"), S.Intervalle);
			}
			if (E->TryGetObjectField(TEXT("rare"), D)) { S.SonRare = FName(*Texte(*D, TEXT("son"))); S.Part = Nombre(*D, TEXT("part"), 0); }
			if (E->TryGetObjectField(TEXT("envol"), D)) { S.SonGoutte = FName(*Texte(*D, TEXT("son"))); }
			Sources.Add(S);
		}
	}
	if (R->TryGetArrayField(TEXT("groupes"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> E = V->AsObject();
			FSource S;
			S.Son = S.Famille = FName(*Texte(E, TEXT("son")));
			S.Portee = 100.f * Nombre(E, TEXT("portee"), 10);
			S.VoixMax = Nombre(E, TEXT("voix_max"), 3);
			Paire(E, TEXT("heures"), S.H);
			const TSharedPtr<FJsonObject>* D;
			if (E->TryGetObjectField(TEXT("goutte"), D)) { S.SonGoutte = FName(*Texte(*D, TEXT("son"))); S.Part = Nombre(*D, TEXT("part"), 0); }
			const TArray<TSharedPtr<FJsonValue>>* P;
			if (!E->TryGetArrayField(TEXT("points"), P)) continue;
			int32 N = 0;
			for (const TSharedPtr<FJsonValue>& Pv : *P)
			{
				const TArray<TSharedPtr<FJsonValue>>& Q = Pv->AsArray();
				if (Q.Num() < 3) continue;
				S.Pos = Ue(Q[0]->AsNumber(), Q[1]->AsNumber(), Q[2]->AsNumber());
				S.Variante = (N * 7 + N / 3) % 16;
				++N;
				Sources.Add(S);
			}
		}
	}
	if (R->TryGetArrayField(TEXT("sorties"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject>* Eo;
			if (!V.IsValid() || !V->TryGetObject(Eo)) continue;
			const TArray<double> P = Nombres(*Eo, TEXT("point"));
			if (P.Num() < 2) continue;
			FSource S;
			S.Son = FName(*Texte(*Eo, TEXT("son")));
			S.Famille = S.Son.ToString().StartsWith(TEXT("musique")) ? TEXT("sortie_musique") : TEXT("sortie_salle");
			S.Pos = Ue(P[0], P[1], P.Num() > 2 ? P[2] : 1.7);
			S.bSortie = true;
			S.VoixMax = 3;
			S.Portee = 100.f * Nombre(*Eo, TEXT("portee"), 25);
			S.Variante = Nombre(*Eo, TEXT("variante"), Sources.Num() % 16);
			S.Ouverture = FMath::Clamp(static_cast<float>(Nombre(*Eo, TEXT("ouverture"), 0.6)), 0.f, 1.f);
			FVector2D N;
			if (Paire(*Eo, TEXT("normale"), N)) S.Normale = FVector2D(N.X, -N.Y).GetSafeNormal();
			Paire(*Eo, TEXT("heures"), S.H);
			Sources.Add(S);
		}
	}
	if (R->TryGetObjectField(TEXT("sols"), O))
	{
		const TSharedPtr<FJsonObject>* M;
		if ((*O)->TryGetObjectField(TEXT("materiaux"), M))
		{
			for (const auto& Kv : (*M)->Values) Sols.Emplace(FString(Kv.Key), FName(*Kv.Value->AsString()));
		}
		Sols.Sort([](const TPair<FString, FName>& X, const TPair<FString, FName>& Y) { return X.Key.Len() > Y.Key.Len(); });
	}
	const TSharedPtr<FJsonObject>* Ac;
	if (R->TryGetObjectField(TEXT("acteurs"), Ac) && (*Ac)->TryGetObjectField(TEXT("musiciens"), O))
	{
		for (const auto& Kv : (*O)->Values)
		{
			const TSharedPtr<FJsonObject> D = Kv.Value->AsObject();
			const FString Cle(Kv.Key);
			const FString Solo = Texte(D, TEXT("solo")), Fan = Texte(D, TEXT("fanfare"));
			if (!Solo.IsEmpty()) InstrumentSolo.Add(Cle, FName(*Solo));
			if (!Fan.IsEmpty()) InstrumentFanfare.Add(Cle, FName(*Fan));
		}
	}
	Parametres = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	UE_LOG(LogVCSons, Display, TEXT("sons.json : %d sons, %d fonds, %d sources, %d sols, %d espaces, %d carrefours, %d evenements"), Catalogue.Num(), Fonds.Num(), Sources.Num(), Sols.Num(), Espaces.Num(), Noeuds.Num(), Evenements.Num());
	return true;
}

int32 UVCSonsSousSysteme::NbVariantes(FName Son) const
{
	const FSonDef* D = Catalogue.Find(Son);
	return D ? D->Fichiers.Num() : 0;
}

float UVCSonsSousSysteme::VolumeDe(FName Son) const
{
	const FSonDef* D = Catalogue.Find(Son);
	return D ? D->Volume : 1.f;
}

float UVCSonsSousSysteme::GainHeure(FName Son) const
{
	const TArray<FVector2D>* C = Densites.Find(Son);
	if (!C) return 1.f;
	// la journée boucle : avant la première heure, on vient de la dernière
	FVector2D A = C->Last() - FVector2D(24, 0), B = (*C)[0] + FVector2D(24, 0);
	for (const FVector2D& P : *C)
	{
		if (P.X <= Heure) A = P;
		else { B = P; break; }
	}
	return Lin(FMath::Lerp(A.Y, B.Y, FMath::Clamp((Heure - A.X) / FMath::Max(B.X - A.X, 1e-3), 0.0, 1.0)));
}

int32 UVCSonsSousSysteme::Tirer(FName Son)
{
	const int32 N = NbVariantes(Son);
	if (N < 2) return 0;
	int32& D = Derniere.FindOrAdd(Son, -1);
	int32 V = FMath::RandHelper(D < 0 ? N : N - 1);
	if (D >= 0 && V >= D) ++V;
	return D = V;
}

/** Demande tous les sons d'avance, sans arrêter le jeu ; un son absent reste muet. */
void UVCSonsSousSysteme::Precharger()
{
	TArray<FSoftObjectPath> L;
	int32 Absents = 0;
	for (const auto& Kv : Catalogue)
	{
		for (const FString& F : Kv.Value.Fichiers)
		{
			const FString Paquet = TEXT("/Game/Sons/") + F;
			if (FPackageName::DoesPackageExist(Paquet)) L.AddUnique(FSoftObjectPath(Paquet + TEXT(".") + F));
			else ++Absents;
		}
	}
	if (Absents) UE_LOG(LogVCSons, Warning, TEXT("%d sons de sons.json absents de /Game/Sons (étape « sons ») : ils restent muets"), Absents);
	DebutChargement = FPlatformTime::Seconds();
	if (L.Num()) Chargement = UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(L), FStreamableDelegate());
}

USoundWave* UVCSonsSousSysteme::Onde(FName Son, int32 Variante)
{
	const FSonDef* D = Catalogue.Find(Son);
	if (!D || D->Fichiers.IsEmpty()) return nullptr;                       // son laissé absent : silence
	const TObjectPtr<USoundWave>* W = Ondes.Find(D->Fichiers[FMath::Abs(Variante) % D->Fichiers.Num()]);
	return W ? W->Get() : nullptr;
}

USoundAttenuation* UVCSonsSousSysteme::Attenuation(float Portee, bool bAir, bool bLarge)
{
	const int32 Metres = FMath::Max(1, FMath::RoundToInt(Portee / 100.f)), Cle = Metres * 4 + (bAir ? 2 : 0) + (bLarge ? 1 : 0);
	if (const TObjectPtr<USoundAttenuation>* A = Attenuations.Find(Cle)) return *A;
	USoundAttenuation* A = NewObject<USoundAttenuation>(this);
	FSoundAttenuationSettings& S = A->Attenuation;
	const float Dedans3d = FMath::Clamp(Portee * 0.06f, 100.f, 2500.f);
	S.bAttenuate = true;
	S.bSpatialize = true;
	S.AttenuationShape = EAttenuationShape::Sphere;
	S.AttenuationShapeExtents = FVector(Dedans3d, 0, 0);
	S.FalloffDistance = FMath::Max(Portee - Dedans3d, 100.f);
	S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	S.dBAttenuationAtMax = -42.f;
	S.SpatializationAlgorithm = CVarSonsCasque.GetValueOnGameThread() ? ESoundSpatializationAlgorithm::SPATIALIZATION_HRTF : ESoundSpatializationAlgorithm::SPATIALIZATION_Default;
	// de près, un gros objet (voiture, fontaine, terrasse) s'élargit autour de l'oreille au lieu de rester un point
	S.NonSpatializedRadiusStart = bLarge ? 450.f : 130.f;
	S.NonSpatializedRadiusEnd = bLarge ? 90.f : 25.f;
	S.NonSpatializedRadiusMode = ENonSpatializedRadiusSpeakerMapMode::OmniDirectional;
	S.StereoSpread = bLarge ? 300.f : 150.f;
	// l'air mange les aigus selon les mètres parcourus, et non selon la portée du son : environ 11 kHz à 40 m, 6 kHz à 130 m, 2 kHz à 1 km
	S.bAttenuateWithLPF = bAir;
	S.bEnableLogFrequencyScaling = true;
	S.LPFRadiusMin = FMath::Min(1500.f, Portee * 0.5f);
	S.LPFRadiusMax = FMath::Max(Portee, S.LPFRadiusMin + 100.f);
	S.LPFFrequencyAtMin = 19000.f;
	S.LPFFrequencyAtMax = FMath::Clamp(19000.f * FMath::Pow(FMath::Min(1.f, 15.f / Metres), 0.53f), 900.f, 19000.f);
	S.bEnableReverbSend = false;
	// envois vers la réverbération et l'écho : au loin, la part réfléchie l'emporte sur le son direct
	S.bEnableSubmixSends = true;
	// le constructeur de FAttenuationSubmixSendSettings n'est pas exporté par le moteur : l'élément naît par la réflexion, qui l'appelle
	const FStructProperty* Ps = FindFProperty<FStructProperty>(USoundAttenuation::StaticClass(), TEXT("Attenuation"));
	const FArrayProperty* Pa = Ps ? FindFProperty<FArrayProperty>(Ps->Struct, TEXT("SubmixSendSettings")) : nullptr;
	auto Envoi = [&S, Pa](USoundSubmix* M, float Min, float Max, float D)
	{
		if (!M || !Pa) return;
		FScriptArrayHelper Liste(Pa, &S.SubmixSendSettings);
		const int32 Rang = Liste.AddValue();
		FAttenuationSubmixSendSettings& E = S.SubmixSendSettings[Rang];
		E.SoundSubmix = M;
		E.SendLevelControlMethod = ESendLevelControlMethod::Linear;
		E.MinSendLevel = Min;
		E.MaxSendLevel = Max;
		E.MinSendDistance = 100.f;
		E.MaxSendDistance = D;
	};
	Envoi(MixReverb[0], 0.35f, 1.f, FMath::Clamp(Portee, 500.f, 5000.f));
	Envoi(MixReverb[1], 0.35f, 1.f, FMath::Clamp(Portee, 500.f, 5000.f));
	Envoi(MixEcho, 0.7f, 1.f, 3000.f);
	Attenuations.Add(Cle, A);
	return A;
}

void UVCSonsSousSysteme::Veut(FDemande&& D)
{
	if (D.Volume <= 0.005f) return;
	const FSonDef* Def = Catalogue.Find(D.Son);
	if (!Def) return;
	if (Def->Couches.IsEmpty() || D.b2D) { Demandes.Add(MoveTemp(D)); return; }
	// couches proche et lointaine : Score porte la distance jusqu'à Resoudre
	int32 K = 0;
	for (const FCouche& C : Def->Couches)
	{
		const float X = D.Score, Bord = FMath::Max(200.f, 0.15f * X);
		const float G = C.Gain * FMath::Min(C.Min <= 0.f ? 1.f : FMath::Clamp((X - C.Min) / Bord + 0.5f, 0.f, 1.f), FMath::Clamp((C.Max - X) / Bord + 0.5f, 0.f, 1.f));
		FDemande E = D;
		E.Cle += FString::Printf(TEXT(":c%d"), K++);
		E.Son = C.Son;
		E.Volume *= G;
		if (E.Volume > 0.005f) Demandes.Add(MoveTemp(E));
	}
}

/** Garde les demandes les plus utiles (priorité, volume, distance), fait naître celles qui manquent. */
void UVCSonsSousSysteme::Resoudre(const FVector& Oreille)
{
	for (FDemande& D : Demandes)
	{
		const FSonDef* Def = Catalogue.Find(D.Son);
		if (!Onde(D.Son, D.Variante)) { D.Score = -1.f; continue; }
		if (D.b2D) { D.Score = 100.f; continue; }
		const double X = FVector::Dist(D.Ancre ? D.Ancre->GetComponentLocation() : D.Pos, Oreille) / FMath::Max(D.Portee, 1.f);
		D.Score = X >= 1.0 ? -1.f : (Def ? Def->Priorite : 5.f) / 10.f + 2.f * D.Volume * FMath::Square(1.f - static_cast<float>(X)) + (Voix.Contains(D.Cle) ? 0.12f : 0.f);
	}
	Demandes.Sort([](const FDemande& A, const FDemande& B) { return A.Score > B.Score; });
	int32 Reste = FMath::Clamp(CVarVoix.GetValueOnGameThread(), 0, 36), Naissances = 6;
	for (const FDemande& D : Demandes)
	{
		if (D.Score < 0.f || Reste <= 0) break;
		--Reste;
		FVCVoix* V = Voix.Find(D.Cle);
		if (V && !IsValid(V->Son)) { Voix.Remove(D.Cle); V = nullptr; }
		if (!V)
		{
			if (Naissances <= 0 && D.Depart < 0) continue;
			--Naissances;
			USoundWave* W = Onde(D.Son, D.Variante);
			const FSonDef* Def = Catalogue.Find(D.Son);
			FAudioDevice* A = GetWorld()->GetAudioDeviceRaw();
			if (!W || !A) continue;
			W->bLooping = true;
			W->VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
			FVCVoix N;
			N.Nom = D.Son;
			N.Famille = Def->Famille;
			N.b2D = D.b2D;
			N.Portee = D.Portee;
			N.Ancre = D.Ancre;
			N.Decalage = D.Ancre ? FVector(0, 0, 120) : FVector::ZeroVector;
			N.Vrai = N.Avant = D.Ancre ? D.Ancre->GetComponentLocation() + N.Decalage : D.Pos;
			N.bMobile = D.Ancre != nullptr;
			N.bExterieur = D.bExterieur;
			N.bSortie = D.bSortie;
			N.Normale = D.Normale;
			N.Hauteur = D.Hauteur;
			N.Ferme = D.b2D ? -1 : EspaceEn(N.Vrai, true);
			N.Volume = D.Depart >= 0 ? D.Volume : 0.001f;                      // la musique ne monte pas en fondu : elle garde ses attaques
			N.Ouverture = D.Ouverture;
			N.HauteurCible = D.Hauteur;
			if (!N.b2D) Sonder(N, Oreille);
			N.PerteDb = N.PerteCible;
			N.Coupure = N.CoupureCible;
			UAudioComponent* C;
			if (D.b2D) C = UGameplayStatics::CreateSound2D(GetWorld(), W, 0.001f, 1.f, 0.f, nullptr, false, false);
			else
			{
				const FString S = D.Son.ToString();
				const bool bLarge = S.StartsWith(TEXT("voiture")) || S.StartsWith(TEXT("caleche")) || S.StartsWith(TEXT("terrasse")) || S.StartsWith(TEXT("fontaine")) || S.StartsWith(TEXT("salle_"));
				FAudioDevice::FCreateComponentParams P(GetWorld());
				P.AttenuationSettings = Attenuation(D.Portee, Def->bAir, bLarge);
				P.SetLocation(N.Vrai);
				C = FAudioDevice::CreateComponent(W, P);
			}
			if (!C) continue;
			C->bAutoDestroy = false;
			C->bOverridePriority = true;
			C->Priority = 0.3f + 0.25f * Def->Priorite;
			N.Son = C;
			V = &Voix.Add(D.Cle, N);
			MajVoix(*V, Oreille, 0.f, true);
			// musique : calée sur l'horloge commune ; les autres boucles partent d'un instant quelconque pour ne pas sonner à l'unisson
			const float L = FMath::Max(W->Duration, 0.01f);
			C->Play(D.Depart >= 0 ? FMath::Fmod(D.Depart, static_cast<double>(L)) : FMath::FRand() * L * 0.9f);
		}
		V->Cible = D.Volume;
		V->HauteurCible = D.Hauteur;
		V->Ouverture = D.Ouverture;
		V->bVoulue = true;
	}
	Demandes.Reset();
}

FVCVoix* UVCSonsSousSysteme::Coup(FName Son, int32 Variante, const FVector& Pos, float Portee, float Volume, float Hauteur, bool bReserve)
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC || !PC->PlayerCameraManager || !bPret) return nullptr;
	const FVector Oreille = PC->PlayerCameraManager->GetCameraLocation();
	const double X = FVector::Dist(Pos, Oreille);
	if (X >= Portee || Coups.Num() >= COUPS_MAX - (bReserve ? COUPS_RESERVE : 0)) return nullptr;
	const FSonDef* Def = Catalogue.Find(Son);
	if (Def && Def->Couches.Num())
	{
		for (const FCouche& C : Def->Couches) if (X >= C.Min && X < C.Max) { Son = C.Son; Volume *= C.Gain; Def = Catalogue.Find(Son); break; }
	}
	USoundWave* W = Onde(Son, Variante);
	if (!Def || !W) return nullptr;
	FVCVoix N;
	N.Nom = Son;
	N.Famille = Def->Famille;
	N.Volume = N.Cible = Volume * Def->Volume * Lin(FMath::FRandRange(Def->VolumeDb.X, Def->VolumeDb.Y));
	if (N.Volume <= 0.005f) return nullptr;
	N.Hauteur = N.HauteurCible = FMath::Clamp(Hauteur * FMath::FRandRange(Def->Hauteur.X, Def->Hauteur.Y), 0.4, 2.5);
	N.Portee = Portee;
	N.Vrai = N.Avant = Pos;
	N.Ferme = EspaceEn(Pos, true);
	N.bVoulue = true;
	N.Fin = Temps + W->Duration / N.Hauteur + 0.3;
	Sonder(N, Oreille);
	N.PerteDb = N.PerteCible;
	N.Coupure = N.CoupureCible;
	FAudioDevice::FCreateComponentParams P(GetWorld());
	P.AttenuationSettings = Attenuation(Portee, Def->bAir, false);
	P.SetLocation(Pos);
	UAudioComponent* C = FAudioDevice::CreateComponent(W, P);
	if (!C) return nullptr;
	C->bAutoDestroy = false;
	C->bOverridePriority = true;
	C->Priority = 0.3f + 0.25f * Def->Priorite;
	N.Son = C;
	MajVoix(N, Oreille, 0.f, true);
	C->Play();
	return &Coups.Add_GetRef(N);
}

void UVCSonsSousSysteme::MajVoix(FVCVoix& V, const FVector& Oreille, float Dt, bool bDebut)
{
	float Db = 0.f, Hz = 20000.f, Doppler = 1.f;
	FVector Pos = V.Vrai;
	if (V.b2D)
	{
		if (V.bExterieur && Dedans > 0.f) Hz = MelangeHz(20000.f, MelangeHz(PasseBasDedans, 9000.f, Porte), Dedans);
	}
	else
	{
		// ---- où est la source
		if (V.Ancre.IsValid()) V.Vrai = V.Ancre->GetComponentLocation() + V.Decalage;
		else if (V.bMobile) V.Vrai += V.Vitesse * Dt;
		if (V.bMobile && V.Ancre.IsValid() && Dt > 1e-4f)
		{
			const FVector U = (V.Vrai - V.Avant) / Dt;
			V.Vitesse = U.SizeSquared() < FMath::Square(4000.0) ? FMath::VInterpTo(V.Vitesse, U, Dt, 4.f) : FVector::ZeroVector;      // saut (téléportation) : pas de glissando
		}
		V.Avant = V.Vrai;
		// ---- par où passe le son
		double Detour;
		float PDb, PHz;
		const FVector S = Passage(V, Oreille, Detour, PDb, PHz);
		FVector E = S;
		if (V.Noeud >= 0)
		{
			const FVector N(Noeuds[V.Noeud], FMath::Lerp(Oreille.Z, S.Z, 0.5));
			E = Oreille + (N - Oreille).GetSafeNormal() * (FVector::Dist(N, Oreille) + FVector::Dist(N, S));
		}
		if (Detour > 0.0) E = Oreille + (E - Oreille).GetSafeNormal() * (FVector::Dist(E, Oreille) + Detour);
		V.Ecart = bDebut ? E - V.Vrai : FMath::VInterpTo(V.Ecart, E - V.Vrai, Dt, 4.f);
		Pos = V.Vrai + V.Ecart;
		Db -= PDb;
		Hz = FMath::Min(Hz, PHz);
		// ---- sortie de commerce : claire en face de la porte, sourde de côté ou porte tirée
		if (V.bSortie && V.Ferme < 0 && LieuFerme < 0)
		{
			const FVector2D U = (FVector2D(Oreille) - FVector2D(V.Vrai)).GetSafeNormal();
			const float Face = V.Normale.IsNearlyZero() ? 0.7f : FMath::SmoothStep(-0.25f, 0.85f, static_cast<float>(FVector2D::DotProduct(U, V.Normale)));
			Db -= 9.f * (1.f - Face) + 9.f * (1.f - V.Ouverture);
			Hz = FMath::Min(Hz, MelangeHz(700.f, 15000.f, V.Ouverture * (0.35f + 0.65f * Face)));
		}
		if (V.bMobile && CVarDoppler.GetValueOnGameThread())
		{
			const double Vr = FVector::DotProduct(V.Vitesse, (Oreille - Pos).GetSafeNormal()) / 100.0;
			Doppler = FMath::Clamp(343.0 / (343.0 - FMath::Clamp(Vr, -25.0, 25.0)), 0.94, 1.07);
		}
	}
	const float Vite = bDebut ? 1.f : FMath::Clamp(Dt * 5.f, 0.f, 1.f);
	V.PerteDb += (V.PerteCible - V.PerteDb) * Vite;
	V.Coupure = MelangeHz(V.Coupure, V.CoupureCible, Vite);
	V.Doppler = bDebut ? Doppler : FMath::FInterpTo(V.Doppler, Doppler, Dt, 8.f);
	V.Hauteur = bDebut ? V.HauteurCible : FMath::FInterpTo(V.Hauteur, V.HauteurCible, Dt, 5.f);
	Hz = FMath::Min(Hz, V.Coupure);
	Db -= V.PerteDb;

	UAudioComponent* C = V.Son;
	if (!IsValid(C)) return;
	const float Vol = FMath::Max(V.Volume * Lin(Db) * Montee * CVarVolume.GetValueOnGameThread() * CVarFamille[V.Famille & 3].GetValueOnGameThread() * (V.Famille < 3 ? Attenue : 1.f), 0.0005f);
	// rien n'est renvoyé au moteur si l'oreille ne l'entendrait pas
	if (bDebut || FMath::Abs(Vol - V.VolumeMis) > 0.008f * V.VolumeMis) { C->SetVolumeMultiplier(Vol); V.VolumeMis = Vol; }
	const float Haut = V.Hauteur * V.Doppler;
	if (bDebut || FMath::Abs(Haut - V.HauteurMise) > 0.001f) { C->SetPitchMultiplier(Haut); V.HauteurMise = Haut; }
	if (bDebut || FMath::Abs(Hz - V.CoupureMise) > 0.02f * V.CoupureMise)
	{
		if ((Hz < 19000.f) != (C->bEnableLowPassFilter != 0)) C->SetLowPassFilterEnabled(Hz < 19000.f);
		C->SetLowPassFilterFrequency(Hz);
		V.CoupureMise = Hz;
	}
	if (!V.b2D && (bDebut || FVector::DistSquared(Pos, V.PosMise) > 9.0)) { C->SetWorldLocation(Pos); V.PosMise = Pos; }
}

void UVCSonsSousSysteme::Coupe()
{
	auto Fini = [](FVCVoix& V) { if (IsValid(V.Son)) { V.Son->Stop(); V.Son->DestroyComponent(); } };
	for (auto& Kv : Voix) Fini(Kv.Value);
	for (FVCVoix& V : Coups) Fini(V);
	Voix.Empty();
	Coups.Empty();
	Files.Empty();
	Demandes.Empty();
	FermerMixage();
	Montee = 0.f;
}

void UVCSonsSousSysteme::ReglerHeure(float H)
{
	Heure = FMath::Fmod(FMath::Max(H, 0.f), 24.f);
}

void UVCSonsSousSysteme::SonnerCloches()
{
	MajCloches(Heure, Heure, true);
}

void UVCSonsSousSysteme::MajCloches(float Avant, float Apres, bool bForce)
{
	const int32 Q0 = FMath::FloorToInt(Avant * 4.f), Q1 = FMath::FloorToInt(Apres * 4.f);
	if (!bForce && (Q0 == Q1 || FMath::Abs(Apres - Avant) > 0.2f)) return;
	const int32 Quart = Q1 % 4, H = (Q1 / 4) % 24;
	if (!bForce && (H >= 22 || H < 6)) return;                             // silence la nuit ; l'angélus de 6 h sonne
	for (const FSource& S : Sources)
	{
		if (S.Famille != TEXT("cloches")) continue;
		double T = Temps + 0.2;
		const float P = S.Portee;
		Files.Add({ T, TEXT("cloches_quart"), S.Pos, P, 1.f, 0 });
		T += 4.5;
		if (Quart == 0 || bForce)
		{
			const int32 N = (H % 12) == 0 ? 12 : H % 12;
			for (int32 I = 0; I < N; ++I, T += 2.8) Files.Add({ T, TEXT("cloches_heure"), S.Pos, P, 1.f, 0 });
			if (H == 6 || H == 12 || H == 18) Files.Add({ T + 6.0, TEXT("cloches_angelus"), S.Pos, P, 0.9f, 0 });
		}
	}
}

double UVCSonsSousSysteme::PoidsFond(const FFond& F, const FVector2D& P) const
{
	double D = 0;
	switch (F.Forme)
	{
	case 0: return 1.0;
	case 1: D = F.Pts.Num() ? FVector2D::Distance(P, F.Pts[0]) - F.Rayon : 1e9; break;
	case 2:
		D = 1e9;
		for (int32 I = 0; I + 1 < F.Pts.Num(); ++I) D = FMath::Min(D, DistSegment(P, F.Pts[I], F.Pts[I + 1]) - F.Rayon);
		break;
	default:
		if (F.Pts.Num() < 3) return 0.0;
		if (DansPolygone(P, F.Pts)) return 1.0;
		D = 1e9;
		for (int32 I = 0, J = F.Pts.Num() - 1; I < F.Pts.Num(); J = I++) D = FMath::Min(D, DistSegment(P, F.Pts[J], F.Pts[I]));
		break;
	}
	return FMath::Clamp(1.0 - D / F.Fondu, 0.0, 1.0);
}

void UVCSonsSousSysteme::MajScene(const FVector& Oreille, float Dt)
{
	const FVector2D P = Plan(Oreille);
	const float Pluie = FMath::Clamp(CVarSonsPluie.GetValueOnGameThread(), 0.f, 1.f);
	for (auto& Kv : Voix) Kv.Value.bVoulue = false;
	const float Dehors = 1.f - 0.8f * Dedans * (1.f - 0.6f * Porte);          // ce que les murs laissent passer des fonds
	auto Fond = [this](const FString& Cle, FName Son, int32 Variante, float Volume, bool bExterieur = true)
	{
		FDemande D;
		D.Cle = TEXT("fond:") + Cle;
		D.Son = Son;
		D.Variante = Variante;
		D.Volume = Volume * VolumeDe(Son) * GainHeure(Son);
		D.b2D = true;
		D.bExterieur = bExterieur;
		Veut(MoveTemp(D));
	};
	auto Boucle = [&](const FString& Cle, FName Son, int32 Variante, float Volume, const FVector& Pos, float Portee, USceneComponent* Ancre = nullptr, float Hauteur = 1.f, double Depart = -1.0)
	{
		FDemande D;
		D.Cle = Cle;
		D.Son = Son;
		D.Variante = Variante;
		D.Volume = Volume * VolumeDe(Son) * GainHeure(Son);
		D.Pos = Pos;
		D.Portee = Portee;
		D.Ancre = Ancre;
		D.Hauteur = Hauteur;
		D.Depart = Depart;
		D.Score = FVector::Dist(Ancre ? Ancre->GetComponentLocation() : Pos, Oreille);
		Veut(MoveTemp(D));
	};

	// ---- fonds
	TMap<FName, TPair<float, const FFond*>> Poids;
	for (const FFond& F : Fonds)
	{
		if (!DansHeures(Heure, F.H)) continue;
		float W = static_cast<float>(PoidsFond(F, P)) * F.Volume;
		if (F.bInterieur ? Oreille.Z > 2500.0 : false) continue;
		if (!F.bInterieur) W *= Dehors;
		if (W <= 0.01f) continue;
		TPair<float, const FFond*>& E = Poids.FindOrAdd(F.Son, TPair<float, const FFond*>(0.f, &F));
		if (W > E.Key) E = TPair<float, const FFond*>(W, &F);
	}
	// la place a son propre fond : celui des rues s'efface ; la pluie couvre la rue et fait taire les insectes
	if (TPair<float, const FFond*>* R = Poids.Find(TEXT("fond_rues")))
	{
		float Place = 0.f;
		for (const TCHAR* N : { TEXT("fond_place_jour"), TEXT("fond_place_nuit"), TEXT("fond_bourbon_nuit") }) if (const TPair<float, const FFond*>* Q = Poids.Find(N)) Place = FMath::Max(Place, Q->Key);
		R->Key *= 1.f - 0.6f * FMath::Min(Place, 1.f);
	}
	for (const auto& Kv : Poids)
	{
		float W = Kv.Value.Key * (1.f - 0.5f * Pluie);
		if (Kv.Key.ToString().StartsWith(TEXT("fond_insectes"))) W *= FMath::Max(0.f, 1.f - 2.f * Pluie);
		Fond(Kv.Key.ToString(), Kv.Key, Kv.Value.Value->Variante, W, !Kv.Value.Value->bInterieur);
	}
	if (Pluie > 0.01f)
	{
		const FName Type = Lieu >= 0 ? Espaces[Lieu].Type : NAME_None;
		const bool bAbri = (Type == TEXT("galerie") || Type == TEXT("porche")) && NbVariantes(TEXT("pluie_galerie")) > 0;
		const float Libre2 = bAbri ? 0.6f : 1.f;
		Fond(TEXT("pluie_legere"), TEXT("pluie_legere"), 0, FMath::Min(1.f, Pluie * 2.f) * Dehors * Libre2);
		Fond(TEXT("pluie_forte"), TEXT("pluie_forte"), 0, FMath::Max(0.f, Pluie * 2.f - 1.f) * Dehors * Libre2);
		if (bAbri) Fond(TEXT("pluie_galerie"), TEXT("pluie_galerie"), 0, Pluie);
		Fond(TEXT("vent"), TEXT("vent"), 0, Pluie * Dehors);
		if (FMath::FRand() < Dt * 0.04f * Pluie) Coup(TEXT("tonnerre"), Tirer(TEXT("tonnerre")), Oreille + FVector(FMath::FRandRange(-40000.f, 40000.f), FMath::FRandRange(-40000.f, 40000.f), 30000.f), 400000.f, 1.f);
	}

	// ---- sources placées et sorties de commerces : les plus proches de chaque famille
	TMap<FName, TArray<TPair<double, int32>>> Proches;
	static const FName Cloches(TEXT("cloches")), Horaire(TEXT("horaire"));
	for (int32 I = 0; I < Sources.Num(); ++I)
	{
		FSource& S = Sources[I];
		const double D2 = FVector::DistSquared(S.Pos, Oreille);
		if (D2 > FMath::Square(static_cast<double>(S.Portee)) || !DansHeures(Heure, S.H) || S.Famille == Cloches || S.Famille == Horaire) continue;
		if (S.bBoucle)
		{
			Proches.FindOrAdd(S.Famille).Emplace(D2, I);
			continue;
		}
		if (S.Prochain < 0) S.Prochain = Temps + FMath::FRandRange(0.f, static_cast<float>(S.Intervalle.Y));
		if (Temps >= S.Prochain)
		{
			const FName Son = !S.SonRare.IsNone() && NbVariantes(S.SonRare) && FMath::FRand() < S.Part ? S.SonRare : S.Son;
			Coup(Son, Tirer(Son), S.Pos, S.Portee, GainHeure(Son), FMath::FRandRange(0.95f, 1.05f), true);
			S.Prochain = Temps + FMath::FRandRange(static_cast<float>(S.Intervalle.X), static_cast<float>(S.Intervalle.Y));
		}
	}
	for (auto& Kv : Proches)
	{
		Kv.Value.Sort([](const TPair<double, int32>& X, const TPair<double, int32>& Y) { return X.Key < Y.Key; });
		const int32 Max = Sources[Kv.Value[0].Value].VoixMax;
		for (int32 K = 0; K < FMath::Min(Max, Kv.Value.Num()); ++K)
		{
			const FSource& S = Sources[Kv.Value[K].Value];
			FDemande D;
			D.Cle = FString::Printf(TEXT("src:%d"), Kv.Value[K].Value);
			D.Son = S.Son;
			D.Variante = S.Variante;
			D.Volume = VolumeDe(S.Son) * GainHeure(S.Son);
			D.Pos = S.Pos;
			D.Portee = S.Portee;
			D.bSortie = S.bSortie;
			D.Normale = S.Normale;
			D.Ouverture = S.Ouverture;
			D.Score = FMath::Sqrt(Kv.Value[K].Key);
			if (S.bSortie)                                                       // une vraie porte à cet endroit : son ouverture fait foi
			{
				for (const auto& B : Baies) if (B.Value.P >= 0.f && FVector::DistSquared2D(B.Value.Centre, S.Pos) < FMath::Square(200.0)) D.Ouverture = B.Value.P;
			}
			Veut(MoveTemp(D));
			// gouttes de condensation d'une partie des climatiseurs
			if (!S.SonGoutte.IsNone() && S.Part > 0 && K == 0 && FMath::FRand() < 0.12f) Coup(S.SonGoutte, Tirer(S.SonGoutte), S.Pos - FVector(0, 0, S.Pos.Z - 20.0), 800.f, 1.f, 1.f, true);
		}
	}

	// ---- terrasses et groupes qui causent
	auto Paquet = [&](TArray<TPair<FVector, int32>>& L, const TCHAR* Prefixe, FName Son, float Portee, int32 Max)
	{
		L.Sort([&Oreille](const TPair<FVector, int32>& X, const TPair<FVector, int32>& Y) { return FVector::DistSquared(X.Key, Oreille) < FVector::DistSquared(Y.Key, Oreille); });
		for (int32 K = 0; K < FMath::Min(Max, L.Num()); ++K)
		{
			if (FVector::Dist(L[K].Key, Oreille) > Portee) break;
			const FIntPoint C(FMath::FloorToInt(L[K].Key.X / 800.0), FMath::FloorToInt(L[K].Key.Y / 800.0));
			Boucle(FString::Printf(TEXT("%s:%d:%d"), Prefixe, C.X, C.Y), Son, C.X * 3 + C.Y, FMath::Clamp(0.55f + 0.12f * L[K].Value, 0.f, 1.f), L[K].Key, Portee);
		}
	};
	Paquet(Terrasses, TEXT("terrasse"), TEXT("terrasse"), 2200.f, 3);
	Paquet(Groupes, TEXT("groupe"), TEXT("discussion_groupe"), 1400.f, 3);

	// ---- calèches (les 2 plus proches) et voitures (les 4 plus proches)
	TArray<TPair<double, int32>> V;
	for (int32 I = 0; I < Vehicules.Num(); ++I)
	{
		FVehicule& Ve = Vehicules[I];
		if (!Ve.Acteur.IsValid() || !Ve.Corps.IsValid()) continue;
		const FVector L = Ve.Corps->GetComponentLocation();
		const double Brute = FMath::Min(FVector::Dist2D(L, Ve.Avant) / FMath::Max(Dt, 0.05f), 1500.0);
		Ve.Vitesse = Ve.bVu ? FMath::Lerp(Ve.Vitesse, Brute, 0.5) : 0.0;
		Ve.bVu = true;
		Ve.Avant = L;
		const double D = FVector::Dist(L, Oreille);
		if (D < 6000.0) V.Emplace(D, I);
	}
	V.Sort([](const TPair<double, int32>& X, const TPair<double, int32>& Y) { return X.Key < Y.Key; });
	int32 Autos = 0, Caleches = 0;
	for (const auto& E : V)
	{
		const FVehicule& Ve = Vehicules[E.Value];
		const FString Id = Ve.Acteur->GetName();
		const float Vit = static_cast<float>(Ve.Vitesse);
		USceneComponent* Corps = Ve.Corps.Get();
		if (Ve.bCaleche)
		{
			if (++Caleches > 2) continue;
			const float M = FMath::Clamp(Vit / 120.f, 0.f, 1.f);                // à l'arrêt, plus de sabots
			Boucle(Id + TEXT(":pas"), TEXT("caleche_pas"), 0, FMath::Max(M, 0.012f), FVector::ZeroVector, 4500.f, Corps, FMath::Clamp(Vit / 220.f, 0.6f, 1.2f));
			Boucle(Id + TEXT(":roues"), TEXT("caleche_roues"), 0, FMath::Max(M, 0.012f), FVector::ZeroVector, 3000.f, Corps);
		}
		else
		{
			if (++Autos > 4) continue;
			Boucle(Id + TEXT(":moteur"), TEXT("voiture_moteur"), 0, 0.45f + 0.4f * FMath::Clamp(Vit / 450.f, 0.f, 1.f), FVector::ZeroVector, 3500.f, Corps, 0.85f + FMath::Clamp(Vit / 900.f, 0.f, 0.6f));
			if (Vit > 30.f) Boucle(Id + TEXT(":roulement"), TEXT("voiture_roulement"), 0, FMath::Clamp(Vit / 500.f, 0.f, 1.f), FVector::ZeroVector, 4000.f, Corps);
		}
	}

	// ---- musiciens : toutes les pistes partent de l'horloge `Temps`
	for (const FMusicien& M : Musiciens)
	{
		if (M.Son.IsNone() || !M.Acteur.IsValid() || !M.Mesh.IsValid()) continue;
		const float Portee = M.bFanfare ? 13000.f : 4500.f;
		const FVector L = M.Acteur->GetActorLocation();
		if (FVector::DistSquared(L, Oreille) > FMath::Square(static_cast<double>(Portee))) continue;
		// la fanfare alterne ses deux morceaux à chaque tour (96 noires)
		const int32 Morceau = M.bFanfare ? static_cast<int32>(Temps / (96.0 * 11.6666667 / 24.0)) % 2 : M.Variante;
		Boucle(FString::Printf(TEXT("mus:%s:%d"), *M.Acteur->GetName(), Morceau), M.Son, Morceau, 1.f, L, Portee, M.Mesh.Get(), 1.f, Temps);
	}
	Resoudre(Oreille);
}

void UVCSonsSousSysteme::Tick(float Dt)
{
	Super::Tick(Dt);
	UWorld* W = GetWorld();
	if (!W || !W->HasBegunPlay() || !W->GetAudioDeviceRaw()) return;
	Temps += Dt;
	const bool bVeut = CVarSons.GetValueOnGameThread() != 0;
	if (!bVeut)
	{
		if (bActif) Coupe();
		bActif = false;
		return;
	}
	const double Debut = FPlatformTime::Seconds();
	if (!bEssaye)
	{
		bEssaye = true;
		bCharge = Charger();
		if (bCharge) Precharger();
	}
	APlayerController* PC = W->GetFirstPlayerController();
	if (!bCharge || !PC || !PC->PlayerCameraManager) return;
	if (!bPret)
	{
		// les sons arrivent en tâche de fond : silence, puis montée douce
		if (Chargement.IsValid() && Chargement->IsLoadingInProgress()) return;     // sans délai : le démarrage peut bloquer plus d'une minute, et abandonner rendait le jeu muet
		for (const auto& Kv : Catalogue)
		{
			for (const FString& F : Kv.Value.Fichiers)
			{
				if (USoundWave* S = Cast<USoundWave>(FSoftObjectPath(FString::Printf(TEXT("/Game/Sons/%s.%s"), *F, *F)).ResolveObject())) Ondes.Add(F, S);
			}
		}
		Chargement.Reset();
		bPret = true;
		UE_LOG(LogVCSons, Display, TEXT("%d sons prêts en %.1f s"), Ondes.Num(), FPlatformTime::Seconds() - DebutChargement);
	}
	if (CasqueCourant != CVarSonsCasque.GetValueOnGameThread())
	{
		// le mode d'écoute est fixé à la naissance d'une voix : on repart de zéro
		CasqueCourant = CVarSonsCasque.GetValueOnGameThread();
		Coupe();
	}
	bActif = true;
	OuvrirMixage();
	Montee = FMath::Min(1.f, Montee + Dt / 3.f);
	const FVector Oreille = PC->PlayerCameraManager->GetCameraLocation();
	const float Lacet = PC->PlayerCameraManager->GetCameraRotation().Yaw;

	// ---- heure : imposée, ou horloge propre remise à midi ou 21 h quand le jour et la nuit basculent
	float N = 0.f;
	if (Parametres) if (UMaterialParameterCollectionInstance* I = W->GetParameterCollectionInstance(Parametres)) I->GetScalarParameterValue(FName(TEXT("Nuit")), N);
	N = N > 0.5f ? 1.f : 0.f;
	const float Imposee = CVarHeure.GetValueOnGameThread();
	const float Avant = Heure;
	if (Imposee >= 0.f) Heure = FMath::Fmod(Imposee, 24.f);
	else if (N != Nuit || Heure < 0.f) Heure = N > 0.5f ? 20.98f : 11.97f;          // carillon et heure une à deux minutes après le départ
	else Heure = FMath::Fmod(Heure + Dt * CVarHorloge.GetValueOnGameThread() / 3600.f, 24.f);
	Nuit = N;
	if (Avant >= 0.f && Heure > Avant)
	{
		MajCloches(Avant, Heure, false);
		for (const FSource& S : Sources)
		{
			if (S.Famille == TEXT("horaire") && ((Avant < S.Intervalle.X && Heure >= S.Intervalle.X) || (Avant < S.Intervalle.Y && Heure >= S.Intervalle.Y))) Coup(S.Son, Tirer(S.Son), S.Pos, S.Portee, 1.f);
		}
	}
	for (int32 I = Files.Num() - 1; I >= 0; --I)
	{
		if (Temps >= Files[I].Quand)
		{
			const FUnCoup C = Files[I];
			Files.RemoveAtSwap(I);
			Coup(C.Son, C.Variante, C.Pos, C.Portee, C.Volume);
		}
	}

	// ---- scène : 4 fois par seconde ; balayage des acteurs par petites tranches ; quelques rayons par image
	Balayer();
	DepuisScene += Dt;
	if (DepuisScene >= 0.25f)
	{
		MajEspace(Oreille, DepuisScene);
		if (LieuFerme >= 0) PasseBasDedans = Espaces[LieuFerme].PasseBas;
		MajVivant(Oreille, DepuisScene);
		MajScene(Oreille, DepuisScene);
		MajEvenements(Oreille);
		DepuisScene = 0.f;
	}
	MajEcho(Oreille, Lacet);
	SonderTour(Oreille);

	// ---- fondus et parcours de chaque voix
	Attenue = FMath::FInterpTo(Attenue, bDialogue ? FMath::Clamp(CVarDialogue.GetValueOnGameThread(), 0.f, 1.f) : 1.f, Dt, bDialogue ? 3.f : 1.2f);
	for (auto It = Voix.CreateIterator(); It; ++It)
	{
		FVCVoix& V = It.Value();
		if (!IsValid(V.Son)) { It.RemoveCurrent(); continue; }
		V.Volume = FMath::FInterpTo(V.Volume, V.bVoulue ? V.Cible : 0.f, Dt, V.b2D ? 1.2f : V.Famille == 1 && !V.bSortie ? 12.f : 3.f);
		if (!V.bVoulue && V.Volume < 0.006f)
		{
			V.Son->Stop();
			V.Son->DestroyComponent();
			It.RemoveCurrent();
			continue;
		}
		MajVoix(V, Oreille, Dt);
	}
	for (int32 I = Coups.Num() - 1; I >= 0; --I)
	{
		FVCVoix& V = Coups[I];
		if (!IsValid(V.Son) || !V.Son->IsPlaying() || Temps > V.Fin)
		{
			if (IsValid(V.Son)) { V.Son->Stop(); V.Son->DestroyComponent(); }
			Coups.RemoveAtSwap(I);
			continue;
		}
		MajVoix(V, Oreille, Dt);
	}

	// ---- musiciens proches : la position du clip suit la musique (elle reste juste même après une image non rafraîchie)
	if (CVarSynchro.GetValueOnGameThread())
	{
		for (const FMusicien& M : Musiciens)
		{
			if (!M.Mesh.IsValid() || M.Son.IsNone() || NbVariantes(M.Son) == 0 || FVector::DistSquared(M.Mesh->GetComponentLocation(), Oreille) > FMath::Square(6000.0)) continue;
			UAnimSingleNodeInstance* Noeud = M.Mesh->GetSingleNodeInstance();
			const float L = Noeud ? Noeud->GetLength() : 0.f;
			if (L > 1.f) M.Mesh->SetPosition(static_cast<float>(FMath::Fmod(Temps, static_cast<double>(L))), false);
		}
	}
	MajPas(Dt);
	MajPasPassants(Oreille, Dt);

	const double Ms = 1000.0 * (FPlatformTime::Seconds() - Debut);
	CoutMs = CoutMs <= 0.0 ? Ms : FMath::Lerp(CoutMs, Ms, 0.02);
	CoutMax = FMath::Max(CoutMax * (1.0 - 0.1 * FMath::Min(Dt, 1.f)), Ms);              // le plus fort des dix dernières secondes, environ
	if (CVarSonsJournal.GetValueOnGameThread() && FMath::FloorToInt(Temps / 5.0) != FMath::FloorToInt((Temps - Dt) / 5.0)) UE_LOG(LogVCSons, Display, TEXT("%s"), *Bilan());
}

FString UVCSonsSousSysteme::Bilan() const
{
	const TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	auto Arrondi = [](double V, double P = 100.0) { return FMath::RoundToDouble(V * P) / P; };
	O->SetBoolField(TEXT("charge"), bCharge);
	O->SetBoolField(TEXT("pret"), bPret);
	O->SetNumberField(TEXT("sons_charges"), Ondes.Num());
	O->SetNumberField(TEXT("heure"), Arrondi(Heure));
	O->SetNumberField(TEXT("ms"), Arrondi(CoutMs, 1000.0));
	O->SetNumberField(TEXT("ms_max"), Arrondi(CoutMax, 1000.0));
	O->SetNumberField(TEXT("rayons_par_s"), Temps > 1.0 ? FMath::RoundToInt(NbRayons / Temps) : 0);
	const bool bLieu = Espaces.IsValidIndex(Lieu);
	O->SetStringField(TEXT("espace"), bLieu ? Espaces[Lieu].Id.ToString() : FString());
	O->SetStringField(TEXT("espace_type"), bLieu ? Espaces[Lieu].Type.ToString() : FString());
	O->SetNumberField(TEXT("reverb_rt60"), Arrondi(Rt60Courant));
	O->SetNumberField(TEXT("reverb_niveau"), Arrondi(Niveau[CoteReverb]));
	O->SetNumberField(TEXT("dedans"), Arrondi(Dedans));
	O->SetNumberField(TEXT("porte"), Arrondi(Porte));
	TArray<TSharedPtr<FJsonValue>> Fa;
	for (const double D : FacadeM) Fa.Add(MakeShared<FJsonValueNumber>(Arrondi(D, 10.0)));
	O->SetArrayField(TEXT("facades_m"), Fa);
	O->SetBoolField(TEXT("dialogue"), bDialogue);
	O->SetBoolField(TEXT("casque"), CasqueCourant != 0);
	const FAudioDevice* A = GetWorld() ? GetWorld()->GetAudioDeviceRaw() : nullptr;
	O->SetBoolField(TEXT("binaural_present"), A && A->IsSpatializationPluginEnabled());
	O->SetNumberField(TEXT("canaux"), A ? A->GetMaxChannels() : 0);
	O->SetStringField(TEXT("sol"), DernierSol.ToString());
	O->SetNumberField(TEXT("vehicules"), Vehicules.Num());
	O->SetNumberField(TEXT("musiciens"), Musiciens.Num());
	O->SetNumberField(TEXT("terrasses"), Terrasses.Num());
	O->SetNumberField(TEXT("groupes"), Groupes.Num());
	O->SetNumberField(TEXT("passants"), Marcheurs.Num());
	O->SetNumberField(TEXT("portes_connues"), Baies.Num());
	O->SetNumberField(TEXT("boucles"), Voix.Num());
	O->SetNumberField(TEXT("coups"), Coups.Num());
	int32 Etouffees = 0, Coins = 0;
	auto Une = [&](const FVCVoix& V)
	{
		Etouffees += V.Obstacle > 0.5f;
		Coins += V.Noeud >= 0;
		const TSharedRef<FJsonObject> J = MakeShared<FJsonObject>();
		J->SetStringField(TEXT("son"), V.Nom.ToString());
		J->SetNumberField(TEXT("volume"), Arrondi(V.VolumeMis, 1000.0));
		if (!V.b2D)
		{
			const APlayerController* PC = GetWorld()->GetFirstPlayerController();
			if (PC && PC->PlayerCameraManager) J->SetNumberField(TEXT("m"), Arrondi(FVector::Dist(V.Vrai, PC->PlayerCameraManager->GetCameraLocation()) / 100.0, 10.0));
			J->SetNumberField(TEXT("occultation"), Arrondi(V.Obstacle));
			if (V.Noeud >= 0) J->SetNumberField(TEXT("coin"), V.Noeud);
		}
		if (V.CoupureMise < 19000.f) J->SetNumberField(TEXT("hz"), FMath::RoundToInt(V.CoupureMise));
		return J;
	};
	const TSharedRef<FJsonObject> Vx = MakeShared<FJsonObject>();
	for (const auto& Kv : Voix) Vx->SetObjectField(Kv.Key, Une(Kv.Value));
	TArray<TSharedPtr<FJsonValue>> Cs;
	for (const FVCVoix& V : Coups) Cs.Add(MakeShared<FJsonValueObject>(Une(V)));
	O->SetNumberField(TEXT("voix_etouffees"), Etouffees);
	O->SetNumberField(TEXT("voix_par_un_coin"), Coins);
	O->SetObjectField(TEXT("voix"), Vx);
	O->SetArrayField(TEXT("sons_brefs"), Cs);
	FString R;
	FJsonSerializer::Serialize(O, TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&R));
	return R;
}
