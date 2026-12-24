// VCSons, lieux et parcours du son : murs et coins de rue, portes, réverbération, réflexions des façades, limiteur (docs/SONS.md).
#include "VCSonsSousSysteme.h"

#include "AudioDevice.h"
#include "AudioMixerBlueprintLibrary.h"
#include "CollisionQueryParams.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Sound/SoundSubmix.h"
#include "SubmixEffects/AudioMixerSubmixEffectDynamicsProcessor.h"
#include "SubmixEffects/AudioMixerSubmixEffectReverb.h"
#include "VCSonsEcho.h"
#include "VCSonsOutils.h"

using namespace VCSons;

// ------------------------------------------------------------------ mixage

void UVCSonsSousSysteme::OuvrirMixage()
{
	FAudioDevice* A = GetWorld()->GetAudioDeviceRaw();
	if (MixEcho || !A) return;
	auto Nouveau = [&](USoundEffectSubmixPreset* Effet)
	{
		USoundSubmix* S = NewObject<USoundSubmix>(this);
		S->SubmixEffectChain.Add(Effet);
		S->SetParentSubmix(&A->GetMainSubmixObject(), false);
		A->RegisterSoundSubmix(S, true);
		S->SetSubmixOutputVolume(GetWorld(), 0.f);
		return S;
	};
	for (int32 I = 0; I < 2; ++I)
	{
		Reverb[I] = NewObject<USubmixEffectReverbPreset>(this);
		MixReverb[I] = Nouveau(Reverb[I]);
		Niveau[I] = 0.f;
	}
	Echo = NewObject<UVCSonsEchoPreset>(this);
	MixEcho = Nouveau(Echo);
	MixEcho->SetSubmixOutputVolume(GetWorld(), 1.f);                       // les gains sont dans l'effet, nuls au départ

	// limiteur doux en sortie : il ne travaille que si beaucoup de voix s'ajoutent
	Limiteur = NewObject<USubmixEffectDynamicsProcessorPreset>(this);
	FSubmixEffectDynamicsProcessorSettings L;
	L.DynamicsProcessorType = ESubmixEffectDynamicsProcessorType::Limiter;
	L.PeakMode = ESubmixEffectDynamicsPeakMode::Peak;
	L.LinkMode = ESubmixEffectDynamicsChannelLinkMode::Peak;
	L.ThresholdDb = -4.f;
	L.KneeBandwidthDb = 6.f;
	L.LookAheadMsec = 4.f;
	L.AttackTimeMsec = 4.f;
	L.ReleaseTimeMsec = 180.f;
	L.InputGainDb = 0.f;
	L.OutputGainDb = 0.f;
	Limiteur->SetSettings(L);
	UAudioMixerBlueprintLibrary::AddMasterSubmixEffect(GetWorld(), Limiteur);
	Rt60Courant = -1.f;
}

void UVCSonsSousSysteme::FermerMixage()
{
	FAudioDevice* A = GetWorld() ? GetWorld()->GetAudioDeviceRaw() : nullptr;
	if (A && Limiteur) UAudioMixerBlueprintLibrary::RemoveMasterSubmixEffect(GetWorld(), Limiteur);
	for (USoundSubmix* S : { MixReverb[0].Get(), MixReverb[1].Get(), MixEcho.Get() }) if (A && S) A->UnregisterSoundSubmix(S, false);
	MixReverb[0] = MixReverb[1] = MixEcho = nullptr;
	Reverb[0] = Reverb[1] = nullptr;
	Echo = nullptr;
	Limiteur = nullptr;
	Attenuations.Empty();                                                  // elles visent les sous-mix disparus
}

// ------------------------------------------------------------------ espaces

int32 UVCSonsSousSysteme::EspaceEn(const FVector& P, bool bFermesSeuls) const
{
	const FVector2D Q = Plan(P);
	const double Z = P.Z / 100.0;
	int32 Choix = -1;
	for (int32 I = 0; I < Espaces.Num(); ++I)
	{
		const FEspace& E = Espaces[I];
		if ((bFermesSeuls && !E.bFerme) || !E.Boite.IsInside(Q) || Z < E.Z0 - 0.5 || Z > E.Z1) continue;
		if ((Choix < 0 || E.Aire < Espaces[Choix].Aire) && DansPolygone(Q, E.Pts)) Choix = I;
	}
	return Choix;
}

void UVCSonsSousSysteme::MajEspace(const FVector& Oreille, float Dt)
{
	const bool bEspaces = CVarSonsEspaces.GetValueOnGameThread() != 0;
	Lieu = EspaceEn(Oreille);
	LieuFerme = Lieu >= 0 && Espaces[Lieu].bFerme ? Lieu : -1;
	Dedans = FMath::FInterpConstantTo(Dedans, LieuFerme >= 0 ? 1.f : 0.f, Dt, 1.6f);
	// part du dehors qui entre : porte ouverte, et d'autant plus qu'on en est près
	float K = 0.f;
	if (LieuFerme >= 0)
	{
		double D = 1e9;
		for (const FVector& P : Espaces[LieuFerme].Portes) D = FMath::Min(D, FVector::Dist(P, Oreille));
		K = Espaces[LieuFerme].Ouverture * FMath::Clamp(1.0 - D / 3000.0, 0.0, 1.0);
	}
	Porte = FMath::FInterpTo(Porte, K, Dt, 3.f);

	if (!MixReverb[0] || !MixReverb[1]) return;
	float Rt = 0.5f, Humide = 0.05f;
	FName Type;
	if (Lieu >= 0) { Rt = Espaces[Lieu].Rt60; Humide = Espaces[Lieu].Humide; Type = Espaces[Lieu].Type; }
	if (!bEspaces) Humide = 0.f;
	// nouveau lieu nettement différent : l'autre réverbération est réglée, puis on passe de l'une à l'autre en fondu
	if (Rt60Courant < 0.f || FMath::Abs(Rt - Rt60Courant) > 0.12f + 0.1f * Rt60Courant)
	{
		if (Niveau[1 - CoteReverb] < 0.02f)                                   // l'autre côté doit s'être tu : on ne change pas ses réglages en marche
		{
			CoteReverb = 1 - CoteReverb;
			Rt60Courant = Rt;
			const bool bGrand = Type == TEXT("nef"), bPetit = Type == TEXT("galerie") || Type == TEXT("porche") || Type == TEXT("interieur"), bOuvert = Type == TEXT("place") || Type == TEXT("berge") || Type.IsNone();
			FSubmixEffectReverbSettings R;
			R.bBypassEarlyReflections = false;
			R.bBypassLateReflections = false;
			R.DecayTime = FMath::Clamp(Rt, 0.1f, 12.f);
			R.ReflectionsDelay = bGrand ? 0.045f : bPetit ? 0.004f : bOuvert ? 0.05f : 0.014f;
			R.LateDelay = bGrand ? 0.05f : bPetit ? 0.006f : bOuvert ? 0.08f : 0.022f;
			R.ReflectionsGain = bOuvert ? 0.15f : 0.4f;
			R.LateGain = 1.f;
			R.Gain = 0.6f;
			R.GainHF = bGrand ? 0.55f : 0.65f;
			R.DecayHFRatio = bGrand ? 0.55f : 0.7f;
			R.Diffusion = bGrand ? 1.f : bOuvert ? 0.5f : 0.75f;
			R.Density = bGrand ? 1.f : 0.8f;
			R.WetLevel = 1.f;
			R.DryLevel = 0.f;
			Reverb[CoteReverb]->SetSettings(R);
		}
	}
	HumideCourant = Humide;
	for (int32 I = 0; I < 2; ++I)
	{
		const float C = I == CoteReverb ? HumideCourant : 0.f;
		if (FMath::Abs(Niveau[I] - C) < 0.002f) continue;
		Niveau[I] = FMath::FInterpTo(Niveau[I], C, Dt, 2.2f);
		if (FMath::Abs(Niveau[I] - C) < 0.004f) Niveau[I] = C;
		MixReverb[I]->SetSubmixOutputVolume(GetWorld(), Niveau[I]);
	}
}

/** Un rayon à la fois vers les quatre côtés du lieu : distance des façades, d'où le retard et le côté de leur écho. */
void UVCSonsSousSysteme::MajEcho(const FVector& Oreille, float Lacet)
{
	if (!Echo || Temps < ProchainEcho) return;
	ProchainEcho = Temps + 0.12;
	const bool bIci = CVarSonsEspaces.GetValueOnGameThread() != 0 && Lieu >= 0 && LieuFerme < 0 && Espaces[Lieu].Type != TEXT("berge") && Espaces[Lieu].Type != TEXT("place");
	double Base = 0.0;
	if (Lieu >= 0 && Espaces[Lieu].Pts.Num() > 1)
	{
		const FVector2D U = Espaces[Lieu].Pts[1] - Espaces[Lieu].Pts[0];
		Base = FMath::RadiansToDegrees(FMath::Atan2(-U.Y, U.X));
	}
	auto Cap = [&](int32 I) { return FRotator(0.0, Base + 90.0 * I, 0.0).Vector(); };
	RayonFacade = (RayonFacade + 1) % 4;
	if (bIci)
	{
		FHitResult T;
		FCollisionQueryParams Q(SCENE_QUERY_STAT(VCSonsFacade), true);
		++NbRayons;
		const FVector A = Oreille + FVector(0, 0, 60);                       // au-dessus des têtes et des voitures
		const bool bMur = GetWorld()->LineTraceSingleByObjectType(T, A, A + Cap(RayonFacade) * 2500.0, FCollisionObjectQueryParams(ECC_WorldStatic), Q);
		FacadeM[RayonFacade] = bMur ? T.Distance / 100.0 : -1.0;
	}
	FVCSonsEchoSettings S;
	const FVector Droite = FRotator(0.0, Lacet + 90.0, 0.0).Vector();
	for (int32 I = 0; I < 4; ++I)
	{
		const double D = FacadeM[I];
		if (D > 0) S.RetardMs[I] = FMath::Clamp(2000.0 * D / 343.0, 6.0, 150.0);
		if (!bIci || D < 0.8) continue;                                       // collé au mur, l'écho se confond avec le son
		const float Force = 0.26f * FMath::Clamp(5.0 / (3.0 + D), 0.15, 1.0);
		const float Pan = FVector::DotProduct(Cap(I), Droite) * 0.8f;
		S.Gauche[I] = Force * FMath::Sqrt(0.5f * (1.f - Pan));
		S.Droite[I] = Force * FMath::Sqrt(0.5f * (1.f + Pan));
	}
	Echo->UpdateSettings(S);
}

// ------------------------------------------------------------------ murs, coins, portes

bool UVCSonsSousSysteme::Libre(const FVector& A, const FVector& B, const AActor* Sauf)
{
	FCollisionQueryParams Q(SCENE_QUERY_STAT(VCSonsMur), true);
	if (Sauf) Q.AddIgnoredActor(Sauf);
	++NbRayons;
	return !GetWorld()->LineTraceTestByObjectType(A, B, FCollisionObjectQueryParams(ECC_WorldStatic), Q);
}

FVector UVCSonsSousSysteme::Passage(const FVCVoix& V, const FVector& Oreille, double& Detour, float& Db, float& Hz) const
{
	Detour = 0.0;
	Db = 0.f;
	Hz = 20000.f;
	if (V.Ferme == LieuFerme || !CVarSonsEspaces.GetValueOnGameThread()) return V.Vrai;
	const bool bSort = V.Ferme >= 0;                                       // la source est dedans, l'oreille dehors
	const FEspace& E = Espaces[bSort ? V.Ferme : LieuFerme];
	const FVector* P = nullptr;
	double Mieux = 1e18;
	for (const FVector& Q : E.Portes)
	{
		const double D = FVector::Dist(Q, Oreille) + FVector::Dist(Q, V.Vrai);
		if (D < Mieux) { Mieux = D; P = &Q; }
	}
	float K = E.Ouverture;
	if (!bSort && P) K *= FMath::Clamp(1.0 - FVector::Dist(*P, Oreille) / 3000.0, 0.0, 1.0);
	if (V.Ferme >= 0 && LieuFerme >= 0) K = 0.f;                            // d'un intérieur à un autre
	Db = 3.f + 15.f * (1.f - K);
	Hz = MelangeHz(FMath::Min(E.PasseBas, 4000.f), 11000.f, K);
	if (!P) return V.Vrai;
	Detour = FVector::Dist(*P, V.Vrai);
	return *P;
}

void UVCSonsSousSysteme::Sonder(FVCVoix& V, const FVector& Oreille)
{
	double Detour;
	float Db, Hz;
	const FVector S = Passage(V, Oreille, Detour, Db, Hz);
	const double Dist = FVector::Dist(S, Oreille);
	V.ProchainRayon = Temps + (V.bMobile ? 0.16 : 0.24) + 0.3 * FMath::Clamp(Dist / 12000.0, 0.0, 1.0);
	const bool bPorte = Detour > 0.0;
	if (!CVarSonsOccultation.GetValueOnGameThread() || Dist < 180.0 || (bPorte && LieuFerme >= 0))
	{
		V.Obstacle = 0.f;
		V.Noeud = -1;
		V.PerteCible = 0.f;
		V.CoupureCible = 20000.f;
		return;
	}
	// rayon un peu déplacé à chaque fois : un poteau ou un angle vif donne une valeur moyenne, pas un interrupteur
	const FVector Vers = (Oreille - S) / Dist;
	const FVector Cote(-Vers.Y, Vers.X, 0.0);
	// et 40 cm plus haut que l'œil : une voiture garée ou un passant n'est pas un bâtiment
	const FVector A = Oreille + Cote * FMath::FRandRange(-35.0, 35.0) + FVector(0, 0, 40);
	FVector B = S + Vers * FMath::Min(130.0, Dist * 0.4) + Cote * FMath::FRandRange(-60.0, 60.0);
	B.Z = FMath::Max(B.Z, Oreille.Z + 40.0);
	const AActor* Sauf = V.Ancre.IsValid() ? V.Ancre->GetOwner() : nullptr;
	const bool bVoit = Libre(A, B, Sauf);
	V.Obstacle = V.VolumeMis < 0.f ? (bVoit ? 0.f : 1.f) : FMath::Lerp(V.Obstacle, bVoit ? 0.f : 1.f, 0.45f);
	if (V.Obstacle < 0.05f)
	{
		V.Noeud = -1;
		V.PerteCible = 0.f;
		V.CoupureCible = 20000.f;
		return;
	}
	// un carrefour vu des deux côtés : le son tourne le coin
	if (!bVoit)
	{
		int32 Bon[2] = { -1, -1 };
		double L[2] = { 1e18, 1e18 };
		const FVector2D Pe(Oreille), Ps(S);
		const double Limite = 1.9 * Dist + 3500.0;
		for (int32 I = 0; I < Noeuds.Num(); ++I)
		{
			const double D = FVector2D::Distance(Noeuds[I], Pe) + FVector2D::Distance(Noeuds[I], Ps);
			if (D > Limite || D > 2.0 * V.Portee) continue;
			if (D < L[0]) { L[1] = L[0]; Bon[1] = Bon[0]; L[0] = D; Bon[0] = I; }
			else if (D < L[1]) { L[1] = D; Bon[1] = I; }
		}
		int32 Trouve = -1;
		for (int32 K = 0; K < 2 && Trouve < 0; ++K)
		{
			if (Bon[K] < 0) break;
			const FVector N(Noeuds[Bon[K]], Oreille.Z + 40.0);
			TPair<double, bool>* Vu = NoeudsVus.Find(Bon[K]);
			if (!Vu || Temps - Vu->Key > 0.5) Vu = &NoeudsVus.Add(Bon[K], TPair<double, bool>(Temps, Libre(A, N, nullptr)));
			if (Vu->Value && Libre(N, B, Sauf)) Trouve = Bon[K];
		}
		V.Noeud = Trouve;
	}
	float Pleine = 13.f, Grave = 650.f;                                    // derrière un pâté de maisons
	if (V.Noeud >= 0)
	{
		const FVector2D N = Noeuds[V.Noeud];
		const FVector2D U = (N - FVector2D(Oreille)).GetSafeNormal(), W = (FVector2D(S) - N).GetSafeNormal();
		const float Angle = FMath::Clamp(FMath::Acos(FMath::Clamp(FVector2D::DotProduct(U, W), -1.0, 1.0)) / UE_HALF_PI, 0.0, 1.4);
		Pleine = 1.f + 4.5f * Angle;
		Grave = MelangeHz(14000.f, 2300.f, Angle);
	}
	else if (S.Z > Oreille.Z + 900.0) { Pleine = 5.f; Grave = 2500.f; }     // cloches, cornes : le son passe par-dessus les toits
	V.PerteCible = Pleine * V.Obstacle;
	V.CoupureCible = MelangeHz(20000.f, Grave, V.Obstacle);
}

/** Quelques rayons par image, à tour de rôle : la voix la plus en retard d'abord. */
void UVCSonsSousSysteme::SonderTour(const FVector& Oreille)
{
	const int32 Budget = FMath::Clamp(FMath::RoundToInt(CVarSonsRayons.GetValueOnGameThread()), 0, 32);
	const int32 Debut = NbRayons;
	for (int32 Passe = 0; Passe < 4 && NbRayons - Debut < Budget; ++Passe)
	{
		FVCVoix* Choix = nullptr;
		auto Voir = [&](FVCVoix& V)
		{
			if (!V.b2D && V.ProchainRayon <= Temps && (!Choix || V.ProchainRayon < Choix->ProchainRayon)) Choix = &V;
		};
		for (auto& Kv : Voix) Voir(Kv.Value);
		for (FVCVoix& V : Coups) Voir(V);
		if (!Choix) break;
		Sonder(*Choix, Oreille);
	}
}
