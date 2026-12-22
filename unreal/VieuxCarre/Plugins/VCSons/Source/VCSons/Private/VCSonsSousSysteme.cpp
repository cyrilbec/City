// Sons du Vieux Carré (chantier S1). Voir docs/SONS.md.
//  - fonds 2D en fondu selon la zone et l'heure ;
//  - sources placées de sons.json (cloches, fontaine, climatiseurs, pigeons, mules, fleuve...) : seules les plus proches jouent ;
//  - sons portés par les acteurs de la foule (calèches, voitures, musiciens, terrasses, groupes qui causent), trouvés au balayage : aucun autre greffon n'est modifié ;
//  - musiciens : la piste et l'animation partent de la même horloge (la position du clip est recalée sur la musique) ;
//  - pas de Camille d'après le matériau sous ses pieds ; réverbération de la nef, des rues, de la place.
// Console : vc.sons 0 coupe tout ; vc.sons.volume, vc.sons.heure, vc.sons.horloge, vc.sons.voix, vc.sons.pluie, vc.sons.pas, vc.sons.synchro, vc.sons.journal, vc.sons.cloches.
#include "VCSonsSousSysteme.h"

#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimationAsset.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Sound/ReverbEffect.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWave.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCSons, Log, All);

static TAutoConsoleVariable<int32> CVarSons(TEXT("vc.sons"), 1, TEXT("Sons du quartier (S1) : 1 actifs, 0 tout coupé."));
static TAutoConsoleVariable<float> CVarVolume(TEXT("vc.sons.volume"), 0.8f, TEXT("Volume général des sons du quartier (0 à 1)."));
static TAutoConsoleVariable<float> CVarHeure(TEXT("vc.sons.heure"), -1.f, TEXT("Heure du jeu pour les sons (0 à 24) ; -1 : horloge propre (12 h le jour, 21 h la nuit au départ)."));
static TAutoConsoleVariable<float> CVarHorloge(TEXT("vc.sons.horloge"), 1.f, TEXT("Vitesse de l'horloge des sons (1 : temps réel ; 60 : une heure par minute)."));
static TAutoConsoleVariable<int32> CVarVoix(TEXT("vc.sons.voix"), 36, TEXT("Nombre de boucles jouées au plus."));
static TAutoConsoleVariable<float> CVarPluie(TEXT("vc.sons.pluie"), 0.f, TEXT("Pluie et vent d'orage (0 à 1)."));
static TAutoConsoleVariable<int32> CVarPas(TEXT("vc.sons.pas"), 1, TEXT("Pas de Camille : 1 actifs, 0 coupés."));
static TAutoConsoleVariable<int32> CVarSynchro(TEXT("vc.sons.synchro"), 1, TEXT("Musiciens : 1 l'animation est calée sur la musique, 0 laissée libre."));
static TAutoConsoleVariable<int32> CVarJournal(TEXT("vc.sons.journal"), 0, TEXT("1 : bilan des voix et sol sous les pieds dans le journal."));

static FAutoConsoleCommandWithWorld CmdCloches(TEXT("vc.sons.cloches"), TEXT("Sonne le carillon et l'heure maintenant."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (UVCSonsSousSysteme* S = W ? W->GetSubsystem<UVCSonsSousSysteme>() : nullptr) S->SonnerCloches(); }));
static FAutoConsoleCommandWithWorld CmdBilan(TEXT("vc.sons.bilan"), TEXT("Écrit l'état des voix dans le journal."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* W) { if (UVCSonsSousSysteme* S = W ? W->GetSubsystem<UVCSonsSousSysteme>() : nullptr) UE_LOG(LogVCSons, Display, TEXT("%s"), *S->Bilan()); }));

namespace
{
	bool DansHeures(float H, const FVector2D& I)
	{
		return I.X <= I.Y ? (H >= I.X && H <= I.Y) : (H >= I.X || H <= I.Y);
	}

	FVector Ue(double X, double Y, double Z) { return FVector(100 * X, -100 * Y, 100 * Z); }

	bool Paire(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom, FVector2D& R)
	{
		const TArray<TSharedPtr<FJsonValue>>* A;
		if (!O->TryGetArrayField(Nom, A) || A->Num() < 2) return false;
		R = FVector2D((*A)[0]->AsNumber(), (*A)[1]->AsNumber());
		return true;
	}

	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom, double Defaut)
	{
		double V;
		return O->TryGetNumberField(Nom, V) ? V : Defaut;
	}

	FString Texte(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		FString V;
		O->TryGetStringField(Nom, V);
		return V;
	}

	TArray<FVector2D> Points(const TSharedPtr<FJsonObject>& O, const TCHAR* Nom)
	{
		TArray<FVector2D> R;
		const TArray<TSharedPtr<FJsonValue>>* A;
		if (O->TryGetArrayField(Nom, A))
		{
			for (const TSharedPtr<FJsonValue>& V : *A)
			{
				const TArray<TSharedPtr<FJsonValue>>& P = V->AsArray();
				if (P.Num() >= 2) R.Add(FVector2D(P[0]->AsNumber(), P[1]->AsNumber()));
			}
		}
		return R;
	}

	double DistSegment(const FVector2D& P, const FVector2D& A, const FVector2D& B)
	{
		const FVector2D D = B - A;
		const double T = FMath::Clamp(FVector2D::DotProduct(P - A, D) / FMath::Max(D.SizeSquared(), 1e-6), 0.0, 1.0);
		return FVector2D::Distance(P, A + D * T);
	}

	bool DansPolygone(const FVector2D& P, const TArray<FVector2D>& Q)
	{
		bool In = false;
		for (int32 I = 0, J = Q.Num() - 1; I < Q.Num(); J = I++)
		{
			if ((Q[I].Y > P.Y) != (Q[J].Y > P.Y) && P.X < (Q[J].X - Q[I].X) * (P.Y - Q[I].Y) / (Q[J].Y - Q[I].Y) + Q[I].X) In = !In;
		}
		return In;
	}

	int32 FormeDe(const FString& F)
	{
		return F == TEXT("cercle") ? 1 : F == TEXT("bande") ? 2 : F == TEXT("rectangle") ? 3 : F == TEXT("polygone") ? 4 : 0;
	}
}

bool UVCSonsSousSysteme::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* W = Cast<UWorld>(Outer);
	return W && (W->WorldType == EWorldType::Game || W->WorldType == EWorldType::PIE) && !IsRunningDedicatedServer() && !IsRunningCommandlet();
}

void UVCSonsSousSysteme::Deinitialize()
{
	Coupe();
	Super::Deinitialize();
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
	const TArray<TSharedPtr<FJsonValue>>* A;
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
	if (R->TryGetObjectField(TEXT("acoustique"), O) && (*O)->TryGetArrayField(TEXT("zones"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> E = V->AsObject();
			FFond F;
			F.Forme = FormeDe(Texte(E, TEXT("forme")));
			F.Fondu = 0.5;
			FVector2D C, X, Y;
			if (F.Forme == 1 && Paire(E, TEXT("centre"), C)) { F.Pts = { C }; F.Rayon = Nombre(E, TEXT("rayon"), 10); }
			else if (F.Forme == 3 && Paire(E, TEXT("x"), X) && Paire(E, TEXT("y"), Y)) { F.Pts = { FVector2D(X.X, Y.X), FVector2D(X.Y, Y.X), FVector2D(X.Y, Y.Y), FVector2D(X.X, Y.Y) }; F.Forme = 4; }
			else { F.Pts = Points(E, TEXT("points")); F.Rayon = Nombre(E, TEXT("demi_largeur"), 0); }
			ZonesAcoustiques.Emplace(FName(*Texte(E, TEXT("type"))), MoveTemp(F));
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
	UE_LOG(LogVCSons, Display, TEXT("sons.json : %d sons, %d fonds, %d sources, %d sols"), Catalogue.Num(), Fonds.Num(), Sources.Num(), Sols.Num());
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

USoundWave* UVCSonsSousSysteme::Onde(FName Son, int32 Variante, bool bBoucle)
{
	const FSonDef* D = Catalogue.Find(Son);
	if (!D || D->Fichiers.IsEmpty()) return nullptr;                       // son laissé absent : silence
	const FString& Nom = D->Fichiers[FMath::Abs(Variante) % D->Fichiers.Num()];
	if (const TObjectPtr<USoundWave>* W = Ondes.Find(Nom)) return *W;
	USoundWave* W = LoadObject<USoundWave>(nullptr, *FString::Printf(TEXT("/Game/Sons/%s.%s"), *Nom, *Nom), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (W && bBoucle)
	{
		W->bLooping = true;
		W->VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
	}
	if (!W) UE_LOG(LogVCSons, Warning, TEXT("/Game/Sons/%s manque (étape « sons »)"), *Nom);
	Ondes.Add(Nom, W);
	return W;
}

USoundAttenuation* UVCSonsSousSysteme::Attenuation(float Portee)
{
	const int32 Cle = FMath::Max(1, FMath::RoundToInt(Portee / 100.f));
	if (const TObjectPtr<USoundAttenuation>* A = Attenuations.Find(Cle)) return *A;
	USoundAttenuation* A = NewObject<USoundAttenuation>(this);
	FSoundAttenuationSettings& S = A->Attenuation;
	const float Dedans = FMath::Clamp(Portee * 0.06f, 100.f, 2500.f);
	S.bAttenuate = true;
	S.bSpatialize = true;
	S.AttenuationShape = EAttenuationShape::Sphere;
	S.AttenuationShapeExtents = FVector(Dedans, 0, 0);
	S.FalloffDistance = FMath::Max(Portee - Dedans, 100.f);
	S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	S.dBAttenuationAtMax = -42.f;
	S.bAttenuateWithLPF = true;                                            // l'air mange les aigus au loin
	S.LPFRadiusMin = Portee * 0.25f;
	S.LPFRadiusMax = Portee;
	S.LPFFrequencyAtMin = 18000.f;
	S.LPFFrequencyAtMax = 2500.f;
	Attenuations.Add(Cle, A);
	return A;
}

FVCVoix* UVCSonsSousSysteme::Veut(const FString& Cle, FName Son, int32 Variante, float Volume, const FVector& Pos, float Portee, USceneComponent* Ancre, bool b2D, double Depart)
{
	FVCVoix* V = Voix.Find(Cle);
	if (!V || !IsValid(V->Son))
	{
		if (Volume <= 0.005f) return nullptr;
		USoundWave* W = Onde(Son, Variante, true);
		if (!W) return nullptr;
		UAudioComponent* C = nullptr;
		if (b2D) C = UGameplayStatics::CreateSound2D(GetWorld(), W, 1.f, 1.f, 0.f, nullptr, false, false);
		else if (Ancre) C = UGameplayStatics::SpawnSoundAttached(W, Ancre, NAME_None, FVector(0, 0, 120), FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false, 1.f, 1.f, 0.f, Attenuation(Portee), nullptr, false);
		else C = UGameplayStatics::SpawnSoundAtLocation(GetWorld(), W, Pos, FRotator::ZeroRotator, 1.f, 1.f, 0.f, Attenuation(Portee), nullptr, false);
		if (!C) return nullptr;
		C->bAutoDestroy = false;
		// musique : calée sur l'horloge commune ; les autres boucles partent d'un instant quelconque pour ne pas sonner à l'unisson
		const float D = W->Duration;
		C->Play(Depart >= 0 ? FMath::Fmod(Depart, static_cast<double>(D)) : FMath::FRand() * D * 0.9f);
		V = &Voix.Add(Cle);
		V->Son = C;
		V->Volume = Depart >= 0 ? Volume : 0.001f;                        // la musique ne monte pas en fondu : elle garde ses attaques
		C->SetVolumeMultiplier(FMath::Max(V->Volume * CVarVolume.GetValueOnGameThread(), 0.001f));
	}
	V->Cible = Volume;
	V->Voulue = true;
	return V;
}

void UVCSonsSousSysteme::Coup(FName Son, int32 Variante, const FVector& Pos, float Portee, float Volume, float Hauteur)
{
	Coups.RemoveAllSwap([](const TObjectPtr<UAudioComponent>& C) { return !IsValid(C) || !C->IsPlaying(); });
	if (Coups.Num() >= 14) return;
	USoundWave* W = Onde(Son, Variante, false);
	const float V = Volume * VolumeDe(Son) * CVarVolume.GetValueOnGameThread();
	if (!W || V <= 0.005f) return;
	if (UAudioComponent* C = UGameplayStatics::SpawnSoundAtLocation(GetWorld(), W, Pos, FRotator::ZeroRotator, V, Hauteur, 0.f, Attenuation(Portee), nullptr, true))
	{
		if (PoidsNef > 0.5f && Portee > 6000.f) { C->SetLowPassFilterEnabled(true); C->SetLowPassFilterFrequency(700.f); }
		Coups.Add(C);
	}
}

void UVCSonsSousSysteme::Coupe()
{
	for (auto& Kv : Voix)
	{
		if (IsValid(Kv.Value.Son)) { Kv.Value.Son->Stop(); Kv.Value.Son->DestroyComponent(); }
	}
	Voix.Empty();
	for (const TObjectPtr<UAudioComponent>& C : Coups) if (IsValid(C)) C->Stop();
	Coups.Empty();
	Files.Empty();
	if (!ReverbEnCours.IsNone() && GetWorld()) UGameplayStatics::DeactivateReverbEffect(GetWorld(), TEXT("vc_sons"));
	ReverbEnCours = NAME_None;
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

void UVCSonsSousSysteme::MajReverb(const FVector2D& P)
{
	FName Type = NAME_None;
	for (const auto& Z : ZonesAcoustiques)
	{
		if (PoidsFond(Z.Value, P) < 0.99) continue;
		if (Z.Key == TEXT("nef")) { Type = Z.Key; break; }
		if (Type.IsNone() || Z.Key == TEXT("rue_etroite")) Type = Z.Key;
	}
	if (Type == ReverbEnCours) return;
	ReverbEnCours = Type;
	if (Type.IsNone() || Type == TEXT("berge")) { UGameplayStatics::DeactivateReverbEffect(GetWorld(), TEXT("vc_sons")); return; }
	TObjectPtr<UReverbEffect>& R = Reverbs.FindOrAdd(Type);
	float Niveau = 0.5f;
	if (!R)
	{
		R = NewObject<UReverbEffect>(this);
		const bool bNef = Type == TEXT("nef"), bRue = Type == TEXT("rue_etroite");
		R->DecayTime = bNef ? 5.5f : bRue ? 0.9f : 0.6f;
		R->ReflectionsDelay = bNef ? 0.06f : bRue ? 0.012f : 0.025f;
		R->LateDelay = bNef ? 0.04f : 0.011f;
		R->Gain = bNef ? 0.4f : 0.25f;
		R->GainHF = bNef ? 0.6f : 0.7f;
		R->DecayHFRatio = bNef ? 0.6f : 0.8f;
		R->Diffusion = bNef ? 1.f : 0.6f;
	}
	Niveau = Type == TEXT("nef") ? 0.8f : Type == TEXT("rue_etroite") ? 0.3f : 0.18f;
	UGameplayStatics::ActivateReverbEffect(GetWorld(), R, TEXT("vc_sons"), 1.f, Niveau, 1.5f);
}

void UVCSonsSousSysteme::Balayer()
{
	// acteurs de la foule apparus depuis le dernier passage (World Partition : ils vont et viennent)
	for (auto It = Connus.CreateIterator(); It; ++It) if (!It->IsValid()) It.RemoveCurrent();
	Vehicules.RemoveAllSwap([](const FVehicule& V) { return !V.Acteur.IsValid() || !V.Corps.IsValid(); });
	Musiciens.RemoveAllSwap([](const FMusicien& M) { return !M.Acteur.IsValid() || !M.Mesh.IsValid(); });
	Assis.RemoveAllSwap([](const TWeakObjectPtr<AActor>& A) { return !A.IsValid(); });
	Causeurs.RemoveAllSwap([](const TWeakObjectPtr<AActor>& A) { return !A.IsValid(); });
	bool bNouveauxMusiciens = false;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		AActor* A = *It;
		if (Connus.Contains(A)) continue;
		uint8* Genre = Genres.Find(A->GetClass());                     // le nom de la classe n'est lu qu'une fois par classe
		if (!Genre)
		{
			const FString Classe = A->GetClass()->GetName();
			Genre = &Genres.Add(A->GetClass(), Classe.StartsWith(TEXT("BP_Voiture")) ? 1 : Classe.StartsWith(TEXT("BP_Figurant")) ? 2 : 0);
		}
		if (*Genre == 1)
		{
			FVehicule V;
			V.Acteur = A;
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
		}
		else if (*Genre == 2)
		{
			USkeletalMeshComponent* M = A->FindComponentByClass<USkeletalMeshComponent>();
			const UAnimSingleNodeInstance* N = M ? M->GetSingleNodeInstance() : nullptr;
			const UAnimationAsset* Clip = N ? N->GetAnimationAsset() : (M ? Cast<UAnimationAsset>(M->AnimationData.AnimToPlay) : nullptr);
			const FString Nom = Clip ? Clip->GetName() : FString();
			const int32 I = FMath::Max(Nom.Find(TEXT("_joue_")), Nom.Find(TEXT("_chante")));
			if (I != INDEX_NONE)
			{
				FMusicien Mu;
				Mu.Acteur = A;
				Mu.Mesh = M;
				Mu.Instrument = Nom.Mid(I + 1);                                // joue_trompette, chante_f...
				Musiciens.Add(Mu);
				bNouveauxMusiciens = true;
			}
			else if (A->ActorHasTag(TEXT("vc_activite=table"))) Assis.Add(A);
			else if (A->ActorHasTag(TEXT("vc_activite=discussion"))) Causeurs.Add(A);
		}
		else continue;
		Connus.Add(A);
	}
	if (bNouveauxMusiciens)
	{
		for (FMusicien& M : Musiciens)
		{
			int32 Voisins = 0, Rang = 0;
			for (const FMusicien& Q : Musiciens)
			{
				if (Q.Acteur == M.Acteur) continue;
				if (FVector::Dist2D(Q.Acteur->GetActorLocation(), M.Acteur->GetActorLocation()) < 900.0) ++Voisins;
			}
			M.bFanfare = Voisins >= 2;
			const FName* S = (M.bFanfare ? InstrumentFanfare : InstrumentSolo).Find(M.Instrument);
			if (!S) S = InstrumentFanfare.Find(M.Instrument);
			M.Son = S ? *S : NAME_None;                                        // chanteurs : pas de voix de synthèse, silence
			const FVector L = M.Acteur->GetActorLocation();
			Rang = FMath::Abs(FMath::RoundToInt(L.X / 700.0) + FMath::RoundToInt(L.Y / 1100.0));
			M.Variante = M.bFanfare ? 0 : Rang;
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

void UVCSonsSousSysteme::MajScene(const FVector& Oreille, float Dt)
{
	const FVector2D P(Oreille.X / 100.0, -Oreille.Y / 100.0);
	const float Pluie = FMath::Clamp(CVarPluie.GetValueOnGameThread(), 0.f, 1.f);
	for (auto& Kv : Voix) Kv.Value.Voulue = false;

	// ---- fonds
	PoidsNef = 0.f;
	for (const FFond& F : Fonds) if (F.bInterieur && Oreille.Z < 2500.0) PoidsNef = FMath::Max(PoidsNef, static_cast<float>(PoidsFond(F, P)));
	TMap<FName, TPair<float, int32>> Poids;
	for (const FFond& F : Fonds)
	{
		if (!DansHeures(Heure, F.H)) continue;
		float W = static_cast<float>(PoidsFond(F, P)) * F.Volume;
		if (!F.bInterieur) W *= 1.f - 0.8f * PoidsNef;
		if (W <= 0.01f) continue;
		TPair<float, int32>& E = Poids.FindOrAdd(F.Son, TPair<float, int32>(0.f, F.Variante));
		if (W > E.Key) E = TPair<float, int32>(W, F.Variante);
	}
	// la place a son propre fond : celui des rues s'efface ; la pluie couvre la rue et fait taire les insectes
	if (TPair<float, int32>* R = Poids.Find(TEXT("fond_rues")))
	{
		float Place = 0.f;
		for (const TCHAR* N : { TEXT("fond_place_jour"), TEXT("fond_place_nuit"), TEXT("fond_bourbon_nuit") }) if (const TPair<float, int32>* Q = Poids.Find(N)) Place = FMath::Max(Place, Q->Key);
		R->Key *= 1.f - 0.6f * FMath::Min(Place, 1.f);
	}
	for (const auto& Kv : Poids)
	{
		float W = Kv.Value.Key * (1.f - 0.5f * Pluie);
		if (Kv.Key.ToString().StartsWith(TEXT("fond_insectes"))) W *= FMath::Max(0.f, 1.f - 2.f * Pluie);
		Veut(FString::Printf(TEXT("fond:%s"), *Kv.Key.ToString()), Kv.Key, Kv.Value.Value, W * VolumeDe(Kv.Key), FVector::ZeroVector, 0.f, nullptr, true);
	}
	if (Pluie > 0.01f)
	{
		Veut(TEXT("fond:pluie_legere"), TEXT("pluie_legere"), 0, FMath::Min(1.f, Pluie * 2.f) * (1.f - 0.7f * PoidsNef), FVector::ZeroVector, 0.f, nullptr, true);
		Veut(TEXT("fond:pluie_forte"), TEXT("pluie_forte"), 0, FMath::Max(0.f, Pluie * 2.f - 1.f) * (1.f - 0.7f * PoidsNef), FVector::ZeroVector, 0.f, nullptr, true);
		Veut(TEXT("fond:vent"), TEXT("vent"), 0, Pluie * (1.f - 0.7f * PoidsNef), FVector::ZeroVector, 0.f, nullptr, true);
		if (FMath::FRand() < Dt * 0.04f * Pluie) Coup(TEXT("tonnerre"), FMath::RandHelper(3), Oreille + FVector(FMath::FRandRange(-4000.f, 4000.f), FMath::FRandRange(-4000.f, 4000.f), 3000.f), 200000.f, 1.f);
	}

	// ---- sources placées : les plus proches de chaque famille
	TMap<FName, TArray<TPair<double, int32>>> Proches;
	for (int32 I = 0; I < Sources.Num(); ++I)
	{
		FSource& S = Sources[I];
		const double D2 = FVector::DistSquared(S.Pos, Oreille);
		if (D2 > FMath::Square(static_cast<double>(S.Portee)) || !DansHeures(Heure, S.H) || S.Famille == TEXT("cloches") || S.Famille == TEXT("horaire")) continue;
		if (S.bBoucle)
		{
			Proches.FindOrAdd(S.Famille).Emplace(D2, I);
			continue;
		}
		if (S.Prochain < 0) S.Prochain = Temps + FMath::FRandRange(0.f, static_cast<float>(S.Intervalle.Y));
		if (Temps >= S.Prochain)
		{
			const bool bRare = !S.SonRare.IsNone() && FMath::FRand() < S.Part;
			Coup(bRare ? S.SonRare : S.Son, FMath::RandHelper(16), S.Pos, S.Portee, 1.f, FMath::FRandRange(0.94f, 1.06f));
			S.Prochain = Temps + FMath::FRandRange(static_cast<float>(S.Intervalle.X), static_cast<float>(S.Intervalle.Y));
		}
	}
	int32 Nb = 0;
	for (auto& Kv : Proches)
	{
		Kv.Value.Sort([](const TPair<double, int32>& X, const TPair<double, int32>& Y) { return X.Key < Y.Key; });
		const int32 Max = Sources[Kv.Value[0].Value].VoixMax;
		for (int32 K = 0; K < FMath::Min(Max, Kv.Value.Num()) && Nb < CVarVoix.GetValueOnGameThread() / 2; ++K, ++Nb)
		{
			const FSource& S = Sources[Kv.Value[K].Value];
			Veut(FString::Printf(TEXT("src:%d"), Kv.Value[K].Value), S.Son, S.Variante, VolumeDe(S.Son), S.Pos, S.Portee, nullptr, false);
			// gouttes de condensation d'une partie des climatiseurs
			if (!S.SonGoutte.IsNone() && S.Part > 0 && K == 0 && FMath::FRand() < 0.12f) Coup(S.SonGoutte, S.Variante, S.Pos - FVector(0, 0, S.Pos.Z - 20.0), 800.f, 1.f);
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
			Veut(FString::Printf(TEXT("%s:%d:%d"), Prefixe, C.X, C.Y), Son, C.X * 3 + C.Y, VolumeDe(Son) * FMath::Clamp(0.55f + 0.12f * L[K].Value, 0.f, 1.f), L[K].Key, Portee, nullptr, false);
		}
	};
	Paquet(Terrasses, TEXT("terrasse"), TEXT("terrasse"), 2200.f, 3);
	Paquet(Groupes, TEXT("groupe"), TEXT("discussion_groupe"), 1400.f, 3);

	// ---- calèches (les 2 plus proches) et voitures (les 4 plus proches)
	TArray<TPair<double, int32>> V;
	for (int32 I = 0; I < Vehicules.Num(); ++I)
	{
		FVehicule& Ve = Vehicules[I];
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
		if (Ve.bCaleche)
		{
			if (++Caleches > 2) continue;
			const float M = FMath::Clamp(Vit / 120.f, 0.f, 1.f);                // à l'arrêt, plus de sabots
			if (FVCVoix* S = Veut(Id + TEXT(":pas"), TEXT("caleche_pas"), 0, FMath::Max(M * VolumeDe(TEXT("caleche_pas")), 0.006f), FVector::ZeroVector, 4500.f, Ve.Corps.Get(), false)) S->Hauteur = FMath::Clamp(Vit / 220.f, 0.6f, 1.2f);
			Veut(Id + TEXT(":roues"), TEXT("caleche_roues"), 0, FMath::Max(M * VolumeDe(TEXT("caleche_roues")), 0.006f), FVector::ZeroVector, 3000.f, Ve.Corps.Get(), false);
		}
		else
		{
			if (++Autos > 4) continue;
			if (FVCVoix* S = Veut(Id + TEXT(":moteur"), TEXT("voiture_moteur"), 0, VolumeDe(TEXT("voiture_moteur")) * (0.45f + 0.4f * FMath::Clamp(Vit / 450.f, 0.f, 1.f)), FVector::ZeroVector, 3500.f, Ve.Corps.Get(), false))
				S->Hauteur = 0.85f + FMath::Clamp(Vit / 900.f, 0.f, 0.6f);
			if (Vit > 30.f) Veut(Id + TEXT(":roulement"), TEXT("voiture_roulement"), 0, VolumeDe(TEXT("voiture_roulement")) * FMath::Clamp(Vit / 500.f, 0.f, 1.f), FVector::ZeroVector, 4000.f, Ve.Corps.Get(), false);
		}
	}

	// ---- musiciens : toutes les pistes partent de l'horloge `Temps`
	for (const FMusicien& M : Musiciens)
	{
		if (M.Son.IsNone()) continue;
		const float Portee = M.bFanfare ? 13000.f : 4500.f;
		const FVector L = M.Acteur->GetActorLocation();
		if (FVector::DistSquared(L, Oreille) > FMath::Square(static_cast<double>(Portee))) continue;
		// la fanfare alterne ses deux morceaux à chaque tour (96 noires)
		const int32 Morceau = M.bFanfare ? static_cast<int32>(Temps / (96.0 * 11.6666667 / 24.0)) % 2 : M.Variante;
		Veut(FString::Printf(TEXT("mus:%s:%d"), *M.Acteur->GetName(), Morceau), M.Son, Morceau, VolumeDe(M.Son), L, Portee, M.Mesh.Get(), false, Temps);
		// le public applaudit de temps en temps à la fin d'un chorus (toutes les 48 noires des musiciens : 23,33 s)
		const double Chorus = 48.0 * 11.6666667 / 24.0;
		if (FMath::FloorToDouble(Temps / Chorus) > FMath::FloorToDouble(DernierApplaudissement / Chorus) && FVector::Dist(L, Oreille) < 2500.0)
		{
			DernierApplaudissement = Temps;
			if (FMath::FRand() < 0.55f) Coup(TEXT("applaudissements"), FMath::RandHelper(2), L + M.Mesh->GetRightVector() * 300.0, 3500.f, 0.8f);
		}
	}
}

void UVCSonsSousSysteme::MajPas(float Dt)
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const ACharacter* C = PC ? Cast<ACharacter>(PC->GetPawn()) : nullptr;
	if (!C || !CVarPas.GetValueOnGameThread() || !C->GetCharacterMovement() || !C->GetCharacterMovement()->IsMovingOnGround()) return;
	const double Vit = C->GetVelocity().Size2D();
	if (Vit < 25.0) { Parcouru = 0.0; PiedEnLAir[0] = PiedEnLAir[1] = false; return; }
	Parcouru += Vit * Dt;
	const double Sol = C->GetActorLocation().Z - (C->GetCapsuleComponent() ? C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f);
	const USkeletalMeshComponent* M = C->GetMesh();
	bool bPose = false;
	static const FName Pieds[2] = { TEXT("foot_l"), TEXT("foot_r") };
	for (int32 I = 0; I < 2 && M; ++I)
	{
		if (M->GetBoneIndex(Pieds[I]) == INDEX_NONE) continue;
		const float H = static_cast<float>(M->GetSocketLocation(Pieds[I]).Z - Sol);
		PiedBas[I] = FMath::Min(PiedBas[I] + 3.f * Dt, H);
		if (H > PiedBas[I] + 5.f) PiedEnLAir[I] = true;
		else if (PiedEnLAir[I] && H < PiedBas[I] + 2.5f) { PiedEnLAir[I] = false; bPose = true; }
	}
	// repli (os absents, animation non rafraîchie) : un pas tous les 70 cm
	if (!bPose && Parcouru > 70.0 && Temps - DernierPas > 1.1) bPose = true;
	if (!bPose || Temps - DernierPas < 0.22) return;
	DernierPas = Temps;
	Parcouru = 0.0;
	FName Jeu = TEXT("pas_brique");
	FHitResult Touche;
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCSonsSol), true, C);
	Q.bReturnFaceIndex = true;
	const FVector O = C->GetActorLocation();
	if (GetWorld()->LineTraceSingleByChannel(Touche, O, FVector(O.X, O.Y, Sol - 80.0), ECC_Visibility, Q) && Touche.GetComponent())
	{
		int32 Section = 0;
		const UMaterialInterface* Mat = Touche.FaceIndex != INDEX_NONE ? Touche.GetComponent()->GetMaterialFromCollisionFaceIndex(Touche.FaceIndex, Section) : nullptr;
		if (!Mat) Mat = Touche.GetComponent()->GetMaterial(0);
		if (Mat)
		{
			FString Nom = Mat->GetName();
			if (!Nom.RemoveFromStart(TEXT("MI_Int_"))) Nom.RemoveFromStart(TEXT("MI_"));
			for (const auto& S : Sols) if (Nom.StartsWith(S.Key)) { Jeu = S.Value; break; }
			if (CVarJournal.GetValueOnGameThread()) UE_LOG(LogVCSons, Display, TEXT("pas sur %s -> %s"), *Mat->GetName(), *Jeu.ToString());
		}
	}
	if (CVarPluie.GetValueOnGameThread() > 0.3f && PoidsNef < 0.5f) Jeu = TEXT("pas_mouille");
	DernierSol = Jeu;
	const int32 N = NbVariantes(Jeu);
	if (N > 0) Coup(Jeu, FMath::RandHelper(N), FVector(O.X, O.Y, Sol), 2500.f, FMath::Clamp(0.55f + static_cast<float>(Vit) / 800.f, 0.55f, 1.f), FMath::FRandRange(0.94f, 1.07f));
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
	if (!bEssaye) { bEssaye = true; bCharge = Charger(); }
	APlayerController* PC = W->GetFirstPlayerController();
	if (!bCharge || !PC || !PC->PlayerCameraManager) return;
	bActif = true;
	const FVector Oreille = PC->PlayerCameraManager->GetCameraLocation();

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
			if (S.Famille == TEXT("horaire") && ((Avant < S.Intervalle.X && Heure >= S.Intervalle.X) || (Avant < S.Intervalle.Y && Heure >= S.Intervalle.Y))) Coup(S.Son, 0, S.Pos, S.Portee, 1.f);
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

	// ---- scène : 4 fois par seconde ; balayage des acteurs toutes les 2 s
	DepuisBalayage += Dt;
	if (DepuisBalayage >= 2.f) { DepuisBalayage = 0.f; Balayer(); }
	DepuisScene += Dt;
	if (DepuisScene >= 0.25f)
	{
		MajScene(Oreille, DepuisScene);
		DepuisScene = 0.f;
		MajReverb(FVector2D(Oreille.X / 100.0, -Oreille.Y / 100.0));
		// envol de pigeons quand Camille passe à moins de 3 m d'une grappe
		if (const APawn* Perso = PC->GetPawn())
		{
			for (FSource& S : Sources)
			{
				if (S.Son != TEXT("pigeons_roucoulement") || S.SonGoutte.IsNone() || Temps - S.Envol < 40.0) continue;
				if (FVector::DistSquared2D(S.Pos, Perso->GetActorLocation()) < FMath::Square(300.0) && Perso->GetVelocity().Size2D() > 60.0)
				{
					S.Envol = Temps;
					Coup(S.SonGoutte, FMath::RandHelper(4), S.Pos, 2500.f, 1.f);
				}
			}
		}
	}

	// ---- fondus, volume général, étouffement dans la nef
	const float General = CVarVolume.GetValueOnGameThread();
	for (auto It = Voix.CreateIterator(); It; ++It)
	{
		FVCVoix& V = It.Value();
		if (!IsValid(V.Son)) { It.RemoveCurrent(); continue; }
		const float Cible = V.Voulue ? V.Cible : 0.f;
		V.Volume = FMath::FInterpTo(V.Volume, Cible, Dt, It.Key().StartsWith(TEXT("fond:")) ? 1.2f : It.Key().StartsWith(TEXT("mus:")) ? 12.f : 3.f);
		if (!V.Voulue && V.Volume < 0.006f)
		{
			V.Son->Stop();
			V.Son->DestroyComponent();
			It.RemoveCurrent();
			continue;
		}
		V.Son->SetVolumeMultiplier(FMath::Max(V.Volume * General, 0.001f));
		V.Son->SetPitchMultiplier(V.Hauteur);
		const bool bEtouffe = PoidsNef > 0.5f && !It.Key().Contains(TEXT("fond_nef"));
		if (bEtouffe != (V.Son->bEnableLowPassFilter != 0))
		{
			V.Son->SetLowPassFilterFrequency(700.f);
			V.Son->SetLowPassFilterEnabled(bEtouffe);
		}
	}

	// ---- musiciens proches : la position du clip suit la musique (elle reste juste même après une image non rafraîchie)
	if (CVarSynchro.GetValueOnGameThread())
	{
		for (const FMusicien& M : Musiciens)
		{
			if (!M.Mesh.IsValid() || M.Son.IsNone() || FVector::DistSquared(M.Mesh->GetComponentLocation(), Oreille) > FMath::Square(6000.0)) continue;
			UAnimSingleNodeInstance* Noeud = M.Mesh->GetSingleNodeInstance();
			const float L = Noeud ? Noeud->GetLength() : 0.f;
			if (L > 1.f) M.Mesh->SetPosition(static_cast<float>(FMath::Fmod(Temps, static_cast<double>(L))), false);
		}
	}

	MajPas(Dt);
	if (CVarJournal.GetValueOnGameThread() && FMath::FloorToInt(Temps / 5.0) != FMath::FloorToInt((Temps - Dt) / 5.0)) UE_LOG(LogVCSons, Display, TEXT("%s"), *Bilan());
}

FString UVCSonsSousSysteme::Bilan() const
{
	TArray<FString> L;
	for (const auto& Kv : Voix) L.Add(FString::Printf(TEXT("\"%s\": %.2f"), *Kv.Key, Kv.Value.Volume));
	L.Sort();
	return FString::Printf(TEXT("{\"charge\": %s, \"heure\": %.2f, \"nef\": %.2f, \"reverb\": \"%s\", \"sol\": \"%s\", \"vehicules\": %d, \"musiciens\": %d, \"terrasses\": %d, \"groupes\": %d, \"coups\": %d, \"voix\": {%s}}"),
		bCharge ? TEXT("true") : TEXT("false"), Heure, PoidsNef, *ReverbEnCours.ToString(), *DernierSol.ToString(), Vehicules.Num(), Musiciens.Num(), Terrasses.Num(), Groupes.Num(), Coups.Num(), *FString::Join(L, TEXT(", ")));
}
