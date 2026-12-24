#include "VCSonsEcho.h"

#include UE_INLINE_GENERATED_CPP_BY_NAME(VCSonsEcho)

void FVCSonsEcho::Init(const FSoundEffectSubmixInitData& Donnees)
{
	Cadence = FMath::Max(Donnees.SampleRate, 8000.f);
	Ligne.Init(0.f, FMath::RoundUpToPowerOfTwo(FMath::CeilToInt(Cadence * 0.2f)));
	Tete = 0;
	OnPresetChanged();
	for (int32 I = 0; I < 4; ++I) Retard[I] = RetardCible[I];
}

void FVCSonsEcho::OnPresetChanged()
{
	GET_EFFECT_SETTINGS(VCSonsEcho);
	const float Max = FMath::Max(2.f, Ligne.Num() - 4.f);
	for (int32 I = 0; I < 4; ++I)
	{
		RetardCible[I] = FMath::Clamp(Settings.RetardMs[I] * 0.001f * Cadence, 1.f, Max);
		GCible[I] = Settings.Gauche[I];
		DCible[I] = Settings.Droite[I];
	}
	Filtre = 1.f - FMath::Exp(-2.f * UE_PI * FMath::Clamp(Settings.CoupureHz, 200.f, Cadence * 0.45f) / Cadence);
}

void FVCSonsEcho::OnProcessAudio(const FSoundEffectSubmixInputData& Entree, FSoundEffectSubmixOutputData& Sortie)
{
	const int32 Ne = Entree.NumChannels, Ns = Sortie.NumChannels, Trames = Entree.NumFrames;
	if (Ne < 1 || Ns < 1 || Ligne.IsEmpty() || Entree.AudioBuffer->Num() < Ne * Trames || Sortie.AudioBuffer->Num() < Ns * Trames) return;
	const float* E = Entree.AudioBuffer->GetData();
	float* S = Sortie.AudioBuffer->GetData();
	const int32 Masque = Ligne.Num() - 1;
	const float Lisse = 1.f - FMath::Exp(-1.f / (0.15f * Cadence));       // 0,15 s : ni clic ni glissement brusque
	for (int32 T = 0; T < Trames; ++T, E += Ne, S += Ns)
	{
		float Mono = 0.f;
		for (int32 C = 0; C < Ne; ++C) Mono += E[C];
		Ligne[Tete] = Ne > 1 ? Mono * 0.5f : Mono;
		float L = 0.f, R = 0.f;
		for (int32 I = 0; I < 4; ++I)
		{
			Retard[I] += (RetardCible[I] - Retard[I]) * Lisse;
			G[I] += (GCible[I] - G[I]) * Lisse;
			D[I] += (DCible[I] - D[I]) * Lisse;
			const int32 Entier = static_cast<int32>(Retard[I]);
			const float Reste = Retard[I] - Entier;
			const float V = FMath::Lerp(Ligne[(Tete - Entier) & Masque], Ligne[(Tete - Entier - 1) & Masque], Reste);
			L += V * G[I];
			R += V * D[I];
		}
		Etat[0] += (L - Etat[0]) * Filtre;
		Etat[1] += (R - Etat[1]) * Filtre;
		for (int32 C = 0; C < Ns; ++C) S[C] = 0.f;
		if (Ns == 1) S[0] = 0.5f * (Etat[0] + Etat[1]);
		else { S[0] = Etat[0]; S[1] = Etat[1]; }
		Tete = (Tete + 1) & Masque;
	}
	// pas de nombres dénormalisés quand le silence dure
	for (float& V : Etat) if (FMath::Abs(V) < 1e-12f) V = 0.f;
}
