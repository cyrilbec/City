// Les scènes de rencontre (docs/UNREAL.md, « Rencontres »). Personnages et noms inventés.
#include "VCRencontresBase.h"
#include "VCRencontres.h"
#include "VCInteractionSousSysteme.h"
#include "VCAnimauxAnim.h"

#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"

namespace
{
	const FVector HAUT(0, 0, 1);
	FVector Dir(float Cap) { return FRotator(0, Cap, 0).Vector(); }
	float CapVers(const FVector& De, const FVector& Vers) { return float(FMath::RadiansToDegrees(FMath::Atan2(Vers.Y - De.Y, Vers.X - De.X))); }
	float Lisse(float A, float B, float X) { return FMath::SmoothStep(A, B, X); }
	FString Texte(const TSharedPtr<FJsonObject>& O, const TCHAR* C, const TCHAR* Sinon)
	{
		FString V; return O.IsValid() && O->TryGetStringField(C, V) ? V : FString(Sinon);
	}
	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* C, double Sinon)
	{
		double V; return O.IsValid() && O->TryGetNumberField(C, V) ? V : Sinon;
	}
}

// ================================================================== un animal qui vient à toi
struct FVCSceneBete : public FVCRencontre
{
	FVCAnimal B;
	FString Espece, Nom;
	bool bChien = true;
	FVector Maison, But, Devant;
	float ButCap = 0.f, Phrase = 0.f;
	int32 NbPhrases = 0;
	TWeakObjectPtr<UAudioComponent> Souffle;

	virtual void Monter() override
	{
		Espece = Texte(Cfg, TEXT("espece"), TEXT("labrador"));
		Nom = Texte(Cfg, TEXT("nom"), TEXT("Gumbo"));
		bChien = Espece != TEXT("chat");
		Maison = Lieu;
		B = NouvelAnimal(Espece, Texte(Cfg, TEXT("robe"), TEXT("chocolat")), Lieu, Cap + 180.f);
	}
	/** Fait un pas vers Vers ; vrai quand il y est. */
	bool Aller(const FVector& Vers, float Dt, float Arret = 6.f)
	{
		const FVector2D D(Vers.X - B.P.X, Vers.Y - B.P.Y);
		const float L = D.Size();
		if (L <= Arret) return true;
		const bool bTrot = L > 170.f;
		const float V = bChien ? (bTrot ? 210.f : 105.f) : (bTrot ? 180.f : 52.f);
		B.Cap = FMath::FixedTurn(B.Cap, CapVers(B.P, Vers), 280.f * Dt);
		const FVector N = B.P + Dir(B.Cap) * FMath::Min(V * Dt, L);
		float Z = B.P.Z;
		if (Sol(N, Z, 60.f, 120.f) && FMath::Abs(Z - B.P.Z) < 35.f) B.P = FVector(N.X, N.Y, Z); else B.P = FVector(N.X, N.Y, B.P.Z);
		JouerBete(B, bTrot ? TEXT("trot") : TEXT("marche"), 0.25f, true, V / (bChien ? (bTrot ? 230.f : 125.f) : (bTrot ? 240.f : 55.f)));
		return false;
	}
	void Regarder(const FVector& Cible, float Penche = 0.f)
	{
		if (!B.Valide()) return;
		const FVector Tete = OsBete(B, TEXT("tete"));
		const FVector V = Cible - Tete;
		B.A->Lacet = FMath::Clamp(FMath::FindDeltaAngleDegrees(B.Cap, float(FMath::RadiansToDegrees(FMath::Atan2(V.Y, V.X)))), -55.f, 55.f);
		B.A->Tangage = FMath::Clamp(float(FMath::RadiansToDegrees(FMath::Atan2(V.Z, V.Size2D()))), -20.f, 45.f);
		B.A->Penche = Penche;
	}
	void Asseoir()
	{
		if (B.Clip == TEXT("assis")) return;
		if (B.Clip != TEXT("debout_assis")) { JouerBete(B, TEXT("debout_assis"), 0.2f, false); return; }
		if (S->Horloge - B.DebutClip > 0.75) JouerBete(B, TEXT("assis"), 0.15f);
	}
	virtual void Veiller(float Dt) override
	{
		if (!B.Valide() || !Perso) return;
		const FVector J = SolCamille();
		const float D = FVector::Dist2D(J, B.P);
		const bool bVient = D < 650.f && FVector::Dist2D(J, Maison) < 900.f;
		B.A->Fretille = 0.f;
		if (bVient)
		{
			const FVector V = J + (B.P - J).GetSafeNormal2D() * 95.f;
			if (D > 140.f && !Aller(V, Dt, 12.f)) B.A->Fretille = bChien ? 16.f : 3.f;
			else
			{
				B.Cap = FMath::FixedTurn(B.Cap, CapVers(B.P, J), 120.f * Dt);
				Asseoir();
				B.A->Fretille = bChien ? 18.f : 4.f;
				B.A->Battements = bChien ? 3.2f : 0.5f;
			}
			Regarder(OsCamille(TEXT("head")));
			if (B.Clip == TEXT("marche") || B.Clip == TEXT("trot")) B.A->Tangage = 8.f;
		}
		else if (Aller(Maison, Dt, 15.f))
		{
			JouerBete(B, bChien ? TEXT("debout") : TEXT("toilette"), 0.5f);
			B.A->Lacet = B.A->Tangage = B.A->Penche = 0.f;
		}
		PoserBete(B);
	}
	virtual FString Proposer(const FVector& P) override
	{
		if (!B.Valide() || FVector::Dist2D(P, B.P) > 230.f) return FString();
		return FString::Printf(TEXT("F  Caresser %s"), *Nom);
	}
	virtual void Place(FVector& P, float& C) override { P = But; C = ButCap; }
	virtual void Debut() override
	{
		Phrase = 2.5f; NbPhrases = 0;
		Souffle = Son(bChien ? TEXT("halete") : TEXT("ronron"), B.P + FVector(0, 0, 35), 0.01f, true, 700.f);
	}
	virtual void Jouer(float Dt) override
	{
		const FVector Av = AvantCamille(), Droite = Perso->GetActorRightVector(), J = SolCamille();
		const bool bLa = Aller(Devant, Dt, 5.f);
		if (bLa)
		{
			B.Cap = FMath::FixedTurn(B.Cap, CapVers(B.P, J), 200.f * Dt);
			Asseoir();
		}
		PoserBete(B);
		const bool bAssis = B.Clip == TEXT("assis");
		const FVector Tete = OsBete(B, TEXT("tete"));
		Cam.Descente = bChien ? 46.f : 52.f;
		Cam.Genou = 1.f;
		Cam.Penche = bChien ? 20.f : 36.f;
		Cam.Regard = Tete + HAUT * 4.f;
		Cam.PoidsRegard = 1.f;
		Cam.RoulisTete = 6.f * FMath::Sin(T * 0.5f);
		// la main droite descend sur le sommet du crâne et caresse vers la nuque
		const float W = Lisse(1.0f, 2.0f, TPhase) * (bLa ? 1.f : 0.f);
		const float C = 0.5f - 0.5f * FMath::Cos(T * 2.4f);
		const FVector Vers = Av;                                          // du museau vers la queue : loin de Camille
		const float Dessus = bChien ? 11.f : 8.f;
		Cam.Main[1] = Tete + HAUT * (Dessus + 2.f * (1.f - FMath::Sin(C * PI))) + Vers * (-9.f + 11.f * C) + Droite * 3.f;
		Cam.PoidsMain[1] = W;
		Cam.Doigts[1] = (Vers * 1.f - HAUT * (0.15f + 0.45f * C) - Droite * 0.25f).GetSafeNormal();
		Cam.Paume[1] = (-HAUT + Vers * 0.2f).GetSafeNormal();
		Cam.Poing[1] = 0.12f + 0.18f * C;
		// la main gauche posée sur le genou relevé
		Cam.Main[0] = OsCamille(TEXT("calf_l")) + HAUT * 8.f - Av * 4.f - Droite * 2.f;
		Cam.PoidsMain[0] = Lisse(0.6f, 1.6f, TPhase) * 0.9f;
		Cam.Doigts[0] = (Av - HAUT * 0.6f).GetSafeNormal();
		Cam.Paume[0] = -HAUT;
		Cam.Poing[0] = 0.2f;
		if (B.Valide())
		{
			const bool bCaresse = W > 0.7f;
			Regarder(OsCamille(TEXT("head")), bCaresse ? 9.f * FMath::Sin(T * 0.8f) : 0.f);
			if (bCaresse) B.A->Tangage += bChien ? 7.f * C : 16.f * FMath::Sin(C * PI) - 6.f;
			B.A->Fretille = bAssis ? (bChien ? 26.f : 6.f) : 8.f;
			B.A->Battements = bChien ? 3.6f : 0.6f;
			B.A->Gueule = bChien ? 9.f + 4.f * FMath::Sin(T * 14.f) * Lisse(0.f, 0.5f, FMath::Sin(T * 0.7f)) : 0.f;
		}
		if (Souffle.IsValid()) Souffle->SetVolumeMultiplier(FMath::Clamp(Lisse(1.5f, 3.f, TPhase), 0.01f, 1.f) * (bChien ? 0.55f : 0.9f));
		if (TPhase > Phrase && NbPhrases < 3)
		{
			static const TCHAR* CHIEN[] = { TEXT("%s ferme les yeux et pousse sa tête dans ta main."), TEXT("Sa queue bat le trottoir en cadence."), TEXT("Un soupir d'aise. %s t'a adopté.") };
			static const TCHAR* CHAT[] = { TEXT("%s ronronne et vient chercher le creux de ta main."), TEXT("Ses yeux se plissent, lentement : un baiser de chat."), TEXT("%s ne te laissera plus partir.") };
			Dire(FString(), FString(bChien ? CHIEN[NbPhrases] : CHAT[NbPhrases]).Replace(TEXT("%s"), *Nom), 3.6f);
			++NbPhrases; Phrase += 5.5f;
		}
		const FVector Cible = (Tete + OsCamille(TEXT("head"))) * 0.5f - HAUT * 14.f;
		Camera(Cible, TPhase < 9.f ? 105.f : 62.f, TPhase < 9.f ? 215.f : 165.f, TPhase < 9.f ? 30.f : 14.f, 46.f);
	}
	void Preparer()
	{
		const FVector J = SolCamille();
		const FVector U = (B.P - J).GetSafeNormal2D();
		But = J;
		ButCap = CapVers(J, B.P);
		Devant = J + U * (bChien ? 68.f : 52.f);
		float Z; if (Sol(Devant, Z, 60.f, 120.f)) Devant.Z = Z;
	}
	virtual bool Sortir(float Dt) override
	{
		if (B.Valide()) { B.A->Gueule = 0.f; B.A->Penche = 0.f; B.A->Fretille = bChien ? 14.f : 3.f; }
		Cam.PoidsMain[0] = Cam.PoidsMain[1] = 0.f;
		if (Souffle.IsValid()) Souffle->SetVolumeMultiplier(FMath::Max(0.01f, 0.6f - TPhase));
		return TPhase > 1.6f;
	}
	virtual void Fin() override
	{
		if (Souffle.IsValid()) Souffle->DestroyComponent();
		S->Replique.Reset();
	}
	virtual TArray<float> Instants() const override { return { 3.f, 6.f, 11.f }; }
};

// Commencer est commun ; l'animal fixe la place de Camille au premier appel de Place : on la prépare dans Proposer.
struct FVCSceneBetePrete : public FVCSceneBete
{
	virtual FString Proposer(const FVector& P) override
	{
		const FString R = FVCSceneBete::Proposer(P);
		if (!R.IsEmpty()) Preparer();
		return R;
	}
};

// ================================================================== danser avec un danseur de rue
struct FVCSceneDanse : public FVCRencontre
{
	FVCPerso D;
	FString Nom;
	TArray<TWeakObjectPtr<UAudioComponent>> Fanfare;
	int32 Figure = -1, Dit = 0;

	virtual void Monter() override
	{
		Nom = Texte(Cfg, TEXT("nom"), TEXT("Zéphyrin"));
		D = NouveauPerso(Texte(Cfg, TEXT("perso"), TEXT("Male_Adult_08")), Lieu, Cap + 180.f, TEXT("tape_du_pied"));
	}
	void Musique(float Volume)
	{
		static const TCHAR* PISTES[] = { TEXT("fanfare_trompette_0"), TEXT("fanfare_trombone_0"), TEXT("fanfare_souba_0"), TEXT("fanfare_caisse_0") };
		if (!Fanfare.Num() && Volume > 0.f)
		{
			for (const TCHAR* N : PISTES) Fanfare.Add(SonActif(FString::Printf(TEXT("/Game/Sons/%s.%s"), N, N), Lieu + Dir(Cap) * 260.f + FVector(0, 0, 120), Volume, 1600.f));
		}
		bool bTout = true;
		for (const auto& A : Fanfare) if (A.IsValid() && A->IsPlaying()) bTout = false;
		for (const auto& A : Fanfare)
		{
			if (!A.IsValid()) continue;
			A->SetVolumeMultiplier(FMath::Max(Volume, 0.001f));
			if (bTout && Volume > 0.f) A->Play();                // toutes repartent ensemble : même mesure
		}
	}
	virtual void Demonter() override { Fanfare.Reset(); FVCRencontre::Demonter(); }
	virtual void Veiller(float Dt) override
	{
		if (!D.Valide()) return;
		const float Dist = Perso ? FVector::Dist2D(SolCamille(), D.P) : 1e6f;
		Musique(Dist < 1800.f ? 0.45f : 0.f);
		D.CapVoulu = Dist < 500.f ? CapVers(D.P, SolCamille()) : Cap + 180.f;
		D.Vise = FVCGeste();
		D.Vise.PoidsRegard = Dist < 500.f ? 0.9f : 0.f;
		if (Perso) D.Vise.Regard = OsCamille(TEXT("head"));
		JouerClip(D, Dist < 350.f ? TEXT("tape_du_pied") : TEXT("danse_2"), 0.8f);
		Animer(D, Dt);
	}
	virtual FString Proposer(const FVector& P) override
	{
		return D.Valide() && FVector::Dist2D(P, D.P) < 280.f ? FString::Printf(TEXT("F  Danser avec %s"), *Nom) : FString();
	}
	virtual void Place(FVector& P, float& C) override { P = Lieu - Dir(Cap) * 165.f; C = Cap; }
	virtual void Debut() override
	{
		Figure = -1; Dit = 0;
		Dire(Nom, TEXT("Allez, cette musique-là se danse à deux !"), 3.5f);
	}
	virtual void Jouer(float Dt) override
	{
		static const TCHAR* FIGURES[] = { TEXT("danse_1"), TEXT("danse_2"), TEXT("danse_3") };
		Musique(0.85f);
		D.CapVoulu = CapVers(D.P, SolCamille());
		D.Vise = FVCGeste();
		D.Vise.PoidsRegard = 0.7f;
		D.Vise.Regard = OsCamille(TEXT("head"));
		const float TD = TPhase - 1.2f;
		if (TD > 0.f)
		{
			const int32 F = int32(TD / 7.5f) % 3;
			if (F != Figure) { Figure = F; JouerClip(D, FIGURES[F], 1.0f); }
		}
		else JouerClip(D, TEXT("claphands_01"), 0.4f);
		Animer(D, Dt);
		if (AnimCamille.IsValid()) AnimCamille->Reporter(D.C.Get(), Lisse(0.2f, 1.6f, TPhase));
		Cam.Regard = OsPerso(D, TEXT("Head"));
		Cam.PoidsRegard = 0.45f;
		if (Dit == 0 && TPhase > 8.f) { Dire(Nom, TEXT("Laisse les épaules parler... voilà."), 3.5f); ++Dit; }
		if (Dit == 1 && TPhase > 17.f) { Dire(Nom, TEXT("Ah ! Toi, tu as ça dans le sang."), 3.5f); ++Dit; }
		const float Tour = 92.f + 42.f * FMath::Sin(TPhase * 0.23f - 0.6f);
		Camera((SolCamille() + D.P) * 0.5f + HAUT * 108.f, Tour, 335.f - 40.f * Lisse(4.f, 14.f, TPhase), 24.f, 50.f);
	}
	virtual bool Sortir(float Dt) override
	{
		if (TPhase < 0.1f) Dire(Nom, TEXT("Reviens quand la fanfare rejoue !"), 3.f);
		D.Vise.PoidsRegard = 0.8f;
		D.Vise.Regard = OsCamille(TEXT("head"));
		JouerClip(D, TEXT("claphands_01"), 0.6f);
		Animer(D, Dt);
		if (AnimCamille.IsValid()) AnimCamille->Reporter(D.C.Get(), Estompe);
		Musique(0.6f);
		return TPhase > 2.4f;
	}
	virtual void Fin() override { if (AnimCamille.IsValid()) AnimCamille->Reporter(nullptr, 0.f); }
	virtual TArray<float> Instants() const override { return { 4.f, 9.5f, 14.f, 19.f }; }
};

// ================================================================== lucioles et papillon qui se posent sur la main
struct FVCSceneMain : public FVCRencontre
{
	bool bPapillon = false;
	struct FVol { TWeakObjectPtr<UStaticMeshComponent> C; FVector P; float Phase, R, W, H; };
	TArray<FVol> V;
	TArray<TWeakObjectPtr<UPointLightComponent>> Lumieres;
	float Nuit = 0.f, ProchainCarillon = 0.f;
	int32 Dit = 0;
	FVector Envergure = FVector(1, 0, 0);
	bool bPosee = false;

	virtual void Monter() override
	{
		bPapillon = Texte(Cfg, TEXT("genre"), TEXT("lucioles")) == TEXT("papillon");
		const int32 N = bPapillon ? 1 : 42;
		V.Reset(); Lumieres.Reset();
		for (int32 i = 0; i < N; ++i)
		{
			FRandomStream Al(1701 + i);
			FVol F;
			F.Phase = Al.FRandRange(0.f, 2 * PI);
			F.R = Al.FRandRange(60.f, 260.f);
			F.W = Al.FRandRange(0.25f, 0.8f) * (Al.FRand() > 0.5f ? 1.f : -1.f);
			F.H = Al.FRandRange(50.f, 210.f);
			F.P = Lieu + FVector(FMath::Cos(F.Phase) * F.R, FMath::Sin(F.Phase) * F.R, F.H);
			if (bPapillon)
			{
				UStaticMeshComponent* C = Piece(TEXT("/Game/Bayou/Maillages/SM_monarque.SM_monarque"), FTransform(F.P), true);
				if (C)
				{
					const FVector E = C->GetStaticMesh()->GetBounds().BoxExtent;
					Envergure = E.Y >= E.X ? FVector(0, 1, 0) : FVector(1, 0, 0);
					const float Taille = 13.f / FMath::Max(1.f, 2.f * float(FMath::Max(E.X, E.Y)));
					C->SetWorldScale3D(FVector(Taille));
					F.H = Taille;
				}
				F.C = C;
			}
			else
			{
				// un grain de lumière : sphère émissive de 1,4 cm
				UStaticMeshComponent* C = Piece(TEXT("/Engine/BasicShapes/Sphere.Sphere"), FTransform(FRotator::ZeroRotator, F.P, FVector(0.012)), false);
				if (C) if (UMaterialInterface* M = Actif<UMaterialInterface>(TEXT("/Engine/EngineMaterials/EmissiveMeshMaterial.EmissiveMeshMaterial")))
				{
					UMaterialInstanceDynamic* Mi = UMaterialInstanceDynamic::Create(M, C);
					Mi->SetVectorParameterValue(TEXT("Color"), FLinearColor(14.f, 22.f, 3.f));
					C->SetMaterial(0, Mi);
				}
				F.C = C;
			}
			V.Add(F);
		}
		if (!bPapillon) for (int32 i = 0; i < 4; ++i) Lumieres.Add(Lampe(Lieu + HAUT * 110.f, FLinearColor(0.75f, 1.f, 0.25f), 0.f, i == 0 ? 160.f : 260.f));
	}
	float EstNuit() const
	{
		static TWeakObjectPtr<UMaterialParameterCollection> Mpc;
		if (!Mpc.IsValid()) Mpc = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Ville/Materiaux/MPC_Ville.MPC_Ville"), nullptr, LOAD_NoWarn);
		return Mpc.IsValid() ? UKismetMaterialLibrary::GetScalarParameterValue(S->GetWorld(), Mpc.Get(), TEXT("Nuit")) : 0.f;
	}
	FVector Errance(const FVol& F) const
	{
		const float H = S->Horloge;
		return Lieu + FVector(FMath::Cos(F.Phase + H * F.W * 0.6f) * F.R + 18.f * FMath::Sin(H * 1.3f + F.Phase * 3.f),
			FMath::Sin(F.Phase + H * F.W * 0.6f) * F.R + 18.f * FMath::Cos(H * 1.1f + F.Phase * 5.f), F.H + 22.f * FMath::Sin(H * 0.9f + F.Phase * 2.f));
	}
	FVector Paume() const { return OsCamille(TEXT("hand_r")) + AvantCamille() * 6.f + HAUT * 3.f; }
	void Voler(float Dt, float Attire)
	{
		const bool bVisible = bPapillon ? Nuit < 0.5f : Nuit > 0.5f;
		const FVector Main = Attire > 0.f ? Paume() : Lieu;
		for (int32 i = 0; i < V.Num(); ++i)
		{
			FVol& F = V[i];
			UStaticMeshComponent* C = F.C.Get();
			if (!C) continue;
			C->SetVisibility(bVisible);
			FVector But = Errance(F);
			const float H = S->Horloge;
			if (Attire > 0.f)
			{
				if (bPapillon || i == 0)
				{
					// celle qui se pose : elle tourne de plus en plus près puis s'arrête sur la paume
					const float P = Lisse(0.f, 1.f, Attire);
					const float R = 110.f * (1.f - P);
					But = Main + FVector(FMath::Cos(H * 2.2f) * R, FMath::Sin(H * 2.2f) * R, 40.f * (1.f - P) * (1.f + 0.4f * FMath::Sin(H * 5.f)) + (bPapillon ? 1.5f : 2.f));
					if (P >= 1.f) bPosee = true;
				}
				else if (i < 16)
				{
					const float R = 16.f + 3.4f * i;
					const FVector Ronde = Main + FVector(FMath::Cos(F.Phase + H * F.W * 2.4f) * R, FMath::Sin(F.Phase + H * F.W * 2.4f) * R, -18.f + 62.f * FMath::Frac(i * 0.37f) + 6.f * FMath::Sin(H * 2.f + i));
					But = FMath::Lerp(But, Ronde, double(FMath::Clamp(Attire * 1.4f - i * 0.03f, 0.f, 1.f)));
				}
			}
			const bool bSurMain = Attire >= 1.f && (bPapillon || i == 0);
			const FVector Ancien = F.P;
			F.P = bSurMain ? But : FMath::VInterpTo(F.P, But, Dt, i == 0 || bPapillon ? 3.f : 1.6f);
			if (bPapillon)
			{
				const float Batt = bSurMain ? 0.55f + 0.45f * FMath::Cos(H * 3.f) * Lisse(-0.3f, 0.6f, FMath::Sin(H * 0.9f)) : 0.6f + 0.4f * FMath::Cos(H * 24.f);
				const FVector Ech = FVector(F.H) * (FVector(1) - Envergure * (1.f - Batt));
				const FVector D = F.P - Ancien;
				const float Yaw = bSurMain ? CapVers(F.P, F.P + AvantCamille()) + 180.f : (D.Size2D() > 0.05f ? float(D.Rotation().Yaw) : C->GetComponentRotation().Yaw);
				const float Axe = Envergure.Y > 0.5f ? 0.f : 90.f;
				C->SetWorldTransform(FTransform(FRotator(0, Yaw + Axe, 0), F.P, Ech));
			}
			else
			{
				const float Lueur = FMath::Max(0.f, FMath::Sin(H * (1.4f + 0.11f * (i % 7)) + F.Phase * 4.f));
				C->SetWorldLocation(F.P);
				C->SetWorldScale3D(FVector(bSurMain ? 0.009f + 0.006f * Lueur : 0.004f + 0.010f * Lueur));
				if (i < Lumieres.Num() && Lumieres[i].IsValid())
				{
					Lumieres[i]->SetWorldLocation(F.P + HAUT * 4.f);
					Lumieres[i]->SetIntensity(bVisible ? (bSurMain ? 0.10f + 0.22f * Lueur : 0.20f * Lueur) : 0.f);
				}
			}
		}
	}
	virtual void Veiller(float Dt) override
	{
		Nuit = EstNuit();
		bPosee = false;
		Voler(Dt, 0.f);
	}
	virtual FString Proposer(const FVector& P) override
	{
		if (FVector::Dist2D(P, Lieu) > 280.f || (bPapillon ? Nuit > 0.5f : Nuit < 0.5f)) return FString();
		return bPapillon ? TEXT("F  Tendre la main au papillon") : TEXT("F  Tendre la main aux lucioles");
	}
	virtual void Place(FVector& P, float& C) override { P = Perso->GetActorLocation(); C = Cap; }
	virtual void Debut() override { Dit = 0; bPosee = false; ProchainCarillon = 2.5f; }
	virtual void Jouer(float Dt) override
	{
		Nuit = EstNuit();
		const FVector Av = AvantCamille(), Droite = Perso->GetActorRightVector();
		Voler(Dt, Lisse(0.f, 1.f, (TPhase - 1.2f) / 4.5f) * 1.0f + (TPhase > 5.7f ? 0.001f : 0.f));
		Cam.Main[1] = SolCamille() + HAUT * (116.f + 2.f * FMath::Sin(T * 1.2f) + (bPosee ? 6.f * Lisse(7.f, 10.f, TPhase) : 0.f)) + Av * 34.f + Droite * 11.f;
		Cam.PoidsMain[1] = Lisse(0.f, 1.4f, TPhase);
		Cam.Doigts[1] = (Av + HAUT * 0.15f - Droite * 0.25f).GetSafeNormal();
		Cam.Paume[1] = (HAUT + Droite * 0.1f).GetSafeNormal();
		Cam.Poing[1] = -0.22f;
		Cam.Regard = V.Num() && V[0].C.IsValid() ? V[0].P : Paume();
		Cam.PoidsRegard = 1.f;
		Cam.Penche = 5.f;
		Cam.RoulisTete = bPosee ? 9.f : 0.f;
		if (!bPapillon && TPhase > ProchainCarillon) { Son(TEXT("lucioles"), Paume(), 0.5f); ProchainCarillon += 5.5f; }
		if (Dit == 0 && TPhase > 5.6f) { Dire(FString(), bPapillon ? TEXT("Il se pose, ouvre les ailes et prend le soleil dans ta paume.") : TEXT("Une luciole se pose. Sa lumière bat comme un petit coeur."), 4.f); ++Dit; }
		if (Dit == 1 && TPhase > 11.f) { Dire(FString(), bPapillon ? TEXT("On dit que les disparus reviennent parfois ainsi dire bonjour.") : TEXT("Les grands-mères disent qu'il faut faire un voeu, sans le dire."), 4.5f); ++Dit; }
		const FVector Visage = OsCamille(TEXT("head"));
		Camera((Visage + Paume()) * 0.5f, 34.f + 18.f * Lisse(5.f, 16.f, TPhase), 150.f - 25.f * Lisse(4.f, 10.f, TPhase), 6.f, 40.f);
	}
	virtual bool Sortir(float Dt) override
	{
		Voler(Dt, 0.f);
		Cam.PoidsMain[1] = 0.f;
		return TPhase > 1.5f;
	}
	virtual TArray<float> Instants() const override { return { 3.f, 7.f, 12.f }; }
};

// ================================================================== un vieux pêcheur apprend à lancer la ligne
struct FVCScenePeche : public FVCRencontre
{
	FVCPerso A;
	FString Nom;
	struct FCanne
	{
		TWeakObjectPtr<UStaticMeshComponent> Manche, Scion, Flotteur, Bouchon;
		TArray<TWeakObjectPtr<UStaticMeshComponent>> Fil;
		FVector F = FVector::ZeroVector, Depart = FVector::ZeroVector, Cible = FVector::ZeroVector, Bout = FVector::ZeroVector;
		bool bALEau = false;
	};
	FCanne Ca[2];                      // 0 le pêcheur, 1 Camille
	TWeakObjectPtr<UStaticMeshComponent> Poisson;
	float EauZ = 0.f;
	int32 Dit = 0;
	bool bPlouf[2] = { false, false }, bSiffle[2] = { false, false }, bMordu = false, bRendu = false;

	FVector PlaceA() const { return Lieu + Dir(Cap + 90.f) * 75.f; }
	virtual void Monter() override
	{
		Nom = Texte(Cfg, TEXT("nom"), TEXT("Alcide Broussard"));
		EauZ = float(Nombre(Cfg, TEXT("eau"), 0.0));
		FVector P = PlaceA(); float Z; if (Sol(P, Z)) P.Z = Z;
		A = NouveauPerso(Texte(Cfg, TEXT("perso"), TEXT("Gardener_Male_01")), P, Cap, TEXT("idle_neutral_01"));
		for (int32 i = 0; i < 2; ++i)
		{
			FCanne& C = Ca[i];
			C.Manche = Forme(TEXT("Cylinder"), P, FVector(3, 3, 100), FLinearColor(0.09f, 0.045f, 0.018f));
			C.Scion = Forme(TEXT("Cylinder"), P, FVector(1.4f, 1.4f, 100), FLinearColor(0.20f, 0.12f, 0.035f));
			C.Flotteur = Forme(TEXT("Sphere"), P, FVector(6, 6, 7), FLinearColor(0.55f, 0.02f, 0.01f));
			C.Bouchon = Forme(TEXT("Sphere"), P, FVector(4.6f, 4.6f, 4.6f), FLinearColor(0.75f, 0.74f, 0.68f));
			C.Fil.Reset();
			for (int32 k = 0; k < 10; ++k) C.Fil.Add(Forme(TEXT("Cylinder"), P, FVector(0.35f, 0.35f, 10), FLinearColor(0.55f, 0.57f, 0.55f)));
			C.bALEau = i == 0;
			C.Cible = P + Dir(Cap) * 520.f + Dir(Cap + 90.f) * (i == 0 ? 40.f : -60.f);
			C.Cible.Z = EauZ;
			C.F = C.Cible;
		}
		Poisson = Piece(TEXT("/Game/Bayou/Maillages/SM_poisson.SM_poisson"), FTransform(P), true);
		if (Poisson.IsValid()) Poisson->SetVisibility(false);
	}
	/** Élévation de la canne (degrés, 90 à la verticale, plus : derrière l'épaule) et place de la main droite (avant, droite, haut) pour un lancer commencé à t = 0. */
	static void Geste(float t, float& Angle, FVector& Main)
	{
		const FVector Repos(30, 13, 108), Arriere(3, 24, 150), Devant(44, 13, 122);
		if (t < 0.f) { Angle = 38.f; Main = Repos; }
		else if (t < 1.3f) { const float k = Lisse(0.f, 1.3f, t); Angle = FMath::Lerp(38.f, 128.f, k); Main = FMath::Lerp(Repos, Arriere, double(k)); }
		else if (t < 1.9f) { Angle = 128.f + 6.f * FMath::Sin((t - 1.3f) * PI / 0.6f); Main = Arriere; }
		else if (t < 2.3f) { const float k = Lisse(1.9f, 2.3f, t); Angle = FMath::Lerp(128.f, 22.f, k); Main = FMath::Lerp(Arriere, Devant, double(k)); }
		else { const float k = Lisse(2.8f, 4.2f, t); Angle = FMath::Lerp(22.f, 36.f, k); Main = FMath::Lerp(Devant, Repos, double(k)); }
	}
	static FVector Local(const FVector& Pied, float Cp, const FVector& M) { return Pied + Dir(Cp) * M.X + Dir(Cp + 90.f) * M.Y + HAUT * M.Z; }
	/** Canne tenue en Main, ligne et flotteur ; t : temps depuis le début du lancer de ce pêcheur. */
	void Canne(int32 i, const FVector& Grip, float Cp, float Angle, float t, float Dt)
	{
		FCanne& C = Ca[i];
		const float Ra = FMath::DegreesToRadians(Angle);
		const FVector U = (Dir(Cp) * FMath::Cos(Ra) + HAUT * FMath::Sin(Ra)).GetSafeNormal();
		const FVector Milieu = Grip + U * 95.f;
		const float Flex = t > 1.9f && t < 2.5f ? 16.f : (i == 1 && bMordu && !bRendu ? 22.f : 3.f);
		C.Bout = Milieu + U * 110.f - HAUT * Flex;
		Tendre(C.Manche.Get(), Grip - U * 24.f, Milieu, 2.8f);
		Tendre(C.Scion.Get(), Milieu, C.Bout, 1.2f);
		if (t >= 0.f && t < 1.9f) C.bALEau = false;
		if (t >= 1.9f && t < 2.15f) { if (!bSiffle[i]) { bSiffle[i] = true; Son(TEXT("canne"), Grip, 0.7f); } C.Depart = C.Bout; }
		if (t >= 2.15f && t < 3.25f)
		{
			const float k = (t - 2.15f) / 1.1f;
			C.F = FMath::Lerp(C.Depart, C.Cible, double(k)) + HAUT * (170.f * 4.f * k * (1.f - k));
		}
		else if (t >= 3.25f) { if (!C.bALEau) C.bALEau = true; if (!bPlouf[i]) { bPlouf[i] = true; SonActif(TEXT("/Game/Sons/bayou_plouf_0.bayou_plouf_0"), C.Cible, 0.55f, 2000.f); } }
		if (C.bALEau && !(i == 1 && bMordu))
		{
			C.F = C.Cible + HAUT * (1.2f * FMath::Sin(S->Horloge * 2.1f + i * 2.f));
		}
		else if (!C.bALEau && !(t >= 2.15f && t < 3.25f))
		{
			// au bout de la ligne, sous le scion
			C.F = FMath::VInterpTo(C.F, C.Bout - HAUT * 55.f, Dt, 8.f);
		}
		Placer(C.Flotteur.Get(), C.F);
		Placer(C.Bouchon.Get(), C.F + HAUT * 3.5f);
		const float Mou = C.bALEau && !(i == 1 && bMordu) ? 60.f : 5.f;
		FVector P0 = C.Bout;
		for (int32 k = 0; k < C.Fil.Num(); ++k)
		{
			const float u = float(k + 1) / C.Fil.Num();
			FVector P1 = FMath::Lerp(C.Bout, C.F + HAUT * 4.f, double(u)) - HAUT * (Mou * 4.f * u * (1.f - u));
			if (C.bALEau) P1.Z = FMath::Max(P1.Z, double(EauZ + 0.5f));
			Tendre(C.Fil[k].Get(), P0, P1, 0.35f);
			P0 = P1;
		}
	}
	/** Mains du pêcheur sur sa canne ; rend la prise de la main droite. */
	FVector MainsPecheur(float t)
	{
		float Angle; FVector M; Geste(t, Angle, M);
		const FVector Droite = Local(A.P, A.Cap, M);
		const float Ra = FMath::DegreesToRadians(Angle);
		const FVector U = Dir(A.Cap) * FMath::Cos(Ra) + HAUT * FMath::Sin(Ra);
		A.Vise.Main[1] = Droite - Dir(A.Cap) * 5.f;
		A.Vise.PoidsMain[1] = 1.f;
		A.Vise.Doigts[1] = (Dir(A.Cap) * 0.8f - Dir(A.Cap + 90.f) * 0.6f).GetSafeNormal();
		A.Vise.Paume[1] = (-Dir(A.Cap + 90.f) - HAUT * 0.2f).GetSafeNormal();
		A.Vise.Poing[1] = 0.95f;
		A.Vise.Main[0] = Droite - U * 20.f - Dir(A.Cap + 90.f) * 7.f - Dir(A.Cap) * 3.f;
		A.Vise.PoidsMain[0] = 1.f;
		A.Vise.Doigts[0] = (Dir(A.Cap) * 0.6f + Dir(A.Cap + 90.f) * 0.8f).GetSafeNormal();
		A.Vise.Paume[0] = (Dir(A.Cap + 90.f) + HAUT * 0.3f).GetSafeNormal();
		A.Vise.Poing[0] = 0.9f;
		return Droite;
	}
	FVector PriseA() const { const FVector M = OsPerso(A, TEXT("R Hand")); return M + Dir(A.Cap) * 6.f - Dir(A.Cap + 90.f) * 2.f; }
	virtual void Veiller(float Dt) override
	{
		if (!A.Valide()) return;
		const float D = Perso ? FVector::Dist2D(SolCamille(), A.P) : 1e6f;
		A.Vise = FVCGeste();
		A.CapVoulu = Cap;
		MainsPecheur(-1.f);
		A.Vise.PoidsRegard = D < 450.f ? 0.9f : 0.5f;
		A.Vise.Regard = D < 450.f ? OsCamille(TEXT("head")) : Ca[0].F;
		bPlouf[0] = true;
		Animer(A, Dt);
		float Angle; FVector M; Geste(-1.f, Angle, M);
		Canne(0, PriseA(), A.Cap, Angle, -1.f, Dt);
		for (const auto& X : Ca[1].Fil) if (X.IsValid()) X->SetVisibility(false);
		for (auto* X : { Ca[1].Manche.Get(), Ca[1].Scion.Get(), Ca[1].Flotteur.Get(), Ca[1].Bouchon.Get() }) if (X) X->SetVisibility(false);
	}
	virtual FString Proposer(const FVector& P) override
	{
		return A.Valide() && FVector::Dist2D(P, Lieu) < 260.f ? TEXT("F  Apprendre à lancer la ligne") : FString();
	}
	virtual void Place(FVector& P, float& C) override { P = Lieu - Dir(Cap + 90.f) * 75.f; C = Cap; }
	virtual void Debut() override
	{
		Dit = 0; bMordu = bRendu = false;
		bPlouf[0] = bPlouf[1] = bSiffle[0] = bSiffle[1] = false;
		Ca[1].bALEau = false;
		Ca[1].Cible = SolCamille() + Dir(Cap) * 540.f - Dir(Cap + 90.f) * 30.f;
		Ca[1].Cible.Z = EauZ;
		Dire(Nom, TEXT("Tiens, prends celle-ci. La canne, c'est le prolongement du poignet."), 4.f);
	}
	virtual void Jouer(float Dt) override
	{
		const float TA = TPhase - 4.f, TC = TPhase - 11.5f;
		const float TCam = bMordu ? -1.f : TC;
		// le pêcheur montre, puis la regarde faire
		A.Vise = FVCGeste();
		A.CapVoulu = Cap;
		MainsPecheur(TA);
		A.Vise.PoidsRegard = 0.9f;
		A.Vise.Regard = TPhase < 4.f || (TC > -0.5f && TC < 3.f) || TPhase > 22.f ? OsCamille(TEXT("head")) : Ca[TPhase < 11.f ? 0 : 1].F;
		Animer(A, Dt);
		float Angle; FVector M;
		Geste(TA, Angle, M);
		Canne(0, PriseA(), A.Cap, Angle, TA, Dt);
		if (Dit == 0 && TPhase > 4.f) { Dire(Nom, TEXT("Regarde : derrière l'épaule, sans te presser... et tu laisses filer."), 4.f); ++Dit; }
		if (Dit == 1 && TPhase > 10.5f) { Dire(Nom, TEXT("À toi. Tout doux."), 3.f); ++Dit; }
		if (Dit == 2 && TPhase > 16.f) { Dire(Nom, TEXT("Voilà ! Maintenant on attend. Le bayou n'aime pas les gens pressés."), 4.f); ++Dit; }
		if (!bMordu && TPhase > 20.f) { bMordu = true; Dire(Nom, TEXT("Ça mord ! Relève, relève !"), 3.f); Son(TEXT("moulinet"), Cam.Main[1], 0.7f); }
		// Camille
		FVector Mc; float AngleC;
		Geste(TCam, AngleC, Mc);
		if (bMordu)
		{
			const float TM = TPhase - 20.f;
			const float k = Lisse(0.6f, 2.2f, TM) * (1.f - Lisse(6.f, 7.f, TM));
			AngleC = FMath::Lerp(36.f, 84.f, k) + 4.f * FMath::Sin(TM * 11.f) * (1.f - Lisse(2.f, 3.f, TM));
			Mc = FMath::Lerp(FVector(30, 13, 108), FVector(26, 16, 132), double(k));
			const FVector Sortie = SolCamille() + Dir(Cap) * 135.f - Dir(Cap + 90.f) * 20.f + HAUT * (96.f + 3.f * FMath::Sin(TM * 6.f));
			FCanne& C = Ca[1];
			if (TM < 1.f) C.F = C.Cible - HAUT * (7.f * FMath::Abs(FMath::Sin(TM * 13.f)));
			else if (TM < 3.f) { C.bALEau = false; C.F = FMath::Lerp(C.Cible, Sortie, double(Lisse(1.f, 3.f, TM))) + HAUT * (60.f * FMath::Sin(PI * Lisse(1.f, 3.f, TM))); }
			else if (TM < 6.f) { C.bALEau = false; C.F = Sortie; }
			else
			{
				C.F = FMath::Lerp(Sortie, C.Cible, double(Lisse(6.f, 7.f, TM)));
				if (TM >= 7.f) { C.bALEau = true; if (!bRendu) { bRendu = true; SonActif(TEXT("/Game/Sons/bayou_plouf_0.bayou_plouf_0"), C.Cible, 0.6f, 2000.f); } }
			}
			if (TM >= 1.f && TM < 7.f) C.bALEau = false;
			if (Poisson.IsValid())
			{
				Poisson->SetVisibility(TM > 1.f && TM < 7.f);
				Poisson->SetWorldScale3D(FVector(0.75f));
				Poisson->SetWorldLocationAndRotation(C.F - HAUT * 14.f, FRotator(-80.f + 22.f * FMath::Sin(TM * 13.f) * (1.f - Lisse(4.f, 6.f, TM)), Cap + 90.f, 0));
			}
			if (Dit == 3 && TM > 3.5f) { Dire(Nom, TEXT("Un beau sac-à-lait ! Allez, on le rend à l'eau : il a des cousins à prévenir."), 4.5f); ++Dit; }
			if (Dit == 4 && TM > 9.f) { Dire(Nom, TEXT("Tu as la main. Reviens quand tu veux, je garde la canne."), 4.f); ++Dit; }
		}
		const float Ra = FMath::DegreesToRadians(AngleC);
		const FVector U = Dir(Cap) * FMath::Cos(Ra) + HAUT * FMath::Sin(Ra);
		const FVector Prise = Local(SolCamille(), Cap, Mc);
		const float W = Lisse(0.f, 1.2f, TPhase);
		Cam.Main[1] = Prise - Dir(Cap) * 5.f;
		Cam.PoidsMain[1] = W;
		Cam.Doigts[1] = (Dir(Cap) * 0.8f - Dir(Cap + 90.f) * 0.6f).GetSafeNormal();
		Cam.Paume[1] = (-Dir(Cap + 90.f) - HAUT * 0.2f).GetSafeNormal();
		Cam.Poing[1] = 0.95f;
		Cam.Main[0] = Prise - U * 20.f - Dir(Cap + 90.f) * 7.f - Dir(Cap) * 3.f;
		Cam.PoidsMain[0] = W;
		Cam.Doigts[0] = (Dir(Cap) * 0.6f + Dir(Cap + 90.f) * 0.8f).GetSafeNormal();
		Cam.Paume[0] = (Dir(Cap + 90.f) + HAUT * 0.3f).GetSafeNormal();
		Cam.Poing[0] = 0.9f;
		Cam.Regard = TPhase < 10.5f ? OsPerso(A, TEXT("R Hand")) : Ca[1].F;
		Cam.PoidsRegard = 0.9f;
		Cam.Penche = 3.f;
		// la canne de Camille part de sa vraie main
		for (auto* X : { Ca[1].Manche.Get(), Ca[1].Scion.Get(), Ca[1].Flotteur.Get(), Ca[1].Bouchon.Get() }) if (X) X->SetVisibility(W > 0.5f);
		for (const auto& X : Ca[1].Fil) if (X.IsValid()) X->SetVisibility(W > 0.5f);
		const FVector Vraie = OsCamille(TEXT("hand_r")) + Dir(Cap) * 6.f - Dir(Cap + 90.f) * 2.f;
		Canne(1, Vraie, Cap, AngleC, TCam, Dt);
		const FVector Deux = (SolCamille() + A.P) * 0.5f;
		if (TPhase < 13.f) Camera(Deux + HAUT * 125.f + Dir(Cap) * 45.f, 128.f, 390.f, 50.f, 52.f);
		else if (!bMordu) Camera(Deux + HAUT * 90.f + Dir(Cap) * 210.f, 165.f, 520.f, 150.f, 55.f);
		else if (TPhase < 27.f) Camera(Ca[1].F * 0.45f + (SolCamille() + HAUT * 135.f) * 0.55f, 62.f, 330.f, 45.f, 48.f);
		else Camera(Deux + HAUT * 130.f, 45.f, 300.f, 30.f, 48.f);
	}
	virtual bool Sortir(float Dt) override
	{
		Cam.PoidsMain[0] = Cam.PoidsMain[1] = 0.f;
		A.Vise = FVCGeste();
		MainsPecheur(-1.f);
		A.Vise.PoidsRegard = 1.f;
		A.Vise.Regard = OsCamille(TEXT("head"));
		Animer(A, Dt);
		Canne(0, PriseA(), A.Cap, 38.f, -1.f, Dt);
		return TPhase > 1.4f;
	}
	virtual void Fin() override
	{
		if (Poisson.IsValid()) Poisson->SetVisibility(false);
		S->Replique.Reset();
	}
	virtual TArray<float> Instants() const override { return { 5.3f, 13.f, 16.5f, 24.f }; }
};

// ================================================================== café et beignets avec une voisine
struct FVCSceneCafe : public FVCRencontre
{
	FVCPerso O;
	FString Nom;
	struct FObjet { TWeakObjectPtr<UStaticMeshComponent> C; FVector Base; };
	FObjet Tasse[2], Beignet;
	TArray<FObjet> Autres;
	float Plateau = 74.f, Assise = 46.f;
	int32 Dit = 0;
	bool bCroque = false, bTinte = false, bSiege = false;
	FVector Visee = FVector::ZeroVector;      // correction de la main pour que la tasse arrive aux lèvres

	FVector Chaise(float Sens) const { return Lieu + Dir(Cap) * Sens * float(Nombre(Cfg, TEXT("ecart"), 58.0)); }
	virtual void Monter() override
	{
		Nom = Texte(Cfg, TEXT("nom"), TEXT("Odette Vasseur"));
		bAssise = true;                  // assise par SiegeMobile, pas par le mannequin des rencontres
		auto Meuble = [this](const TCHAR* N, const FVector& P, float Haut, float Yaw)
		{
			UStaticMeshComponent* C = Piece(FString::Printf(TEXT("/Game/Bayou/Maillages/SM_%s.SM_%s"), N, N), FTransform(P), true);
			if (C)
			{
				const FBoxSphereBounds B = C->GetStaticMesh()->GetBounds();
				const float Ech = Haut > 0.f ? Haut / FMath::Max(1.f, float(B.Origin.Z + B.BoxExtent.Z)) : 1.f;
				C->SetWorldTransform(FTransform(FRotator(0, Yaw, 0), P, FVector(Ech)));
			}
			return C;
		};
		const float Lc = float(Nombre(Cfg, TEXT("chaise_lacet"), 0.0));
		Meuble(TEXT("gd_m_round_wooden_table_01"), Lieu, Plateau, Cap);
		Meuble(TEXT("gd_m_WoodenChair_01"), Chaise(1.f), float(Nombre(Cfg, TEXT("chaise_haut"), 92.0)), Cap + 180.f + Lc);
		Meuble(TEXT("gd_m_WoodenChair_01"), Chaise(-1.f), float(Nombre(Cfg, TEXT("chaise_haut"), 92.0)), Cap + Lc);
		const FVector Top = Lieu + HAUT * Plateau;
		const FVector Dr = Dir(Cap + 90.f);
		auto Objet = [this](const TCHAR* F, const FVector& P, const FVector& Taille, const FLinearColor& Couleur) { FObjet R; R.Base = P; R.C = Forme(F, P, Taille, Couleur); return R; };
		Autres.Reset();
		for (int32 i = 0; i < 2; ++i)
		{
			const float Sg = i ? -1.f : 1.f;
			const FVector P = Top + Dir(Cap) * (Sg * 20.f) - Dr * (Sg * 13.f);
			Autres.Add(Objet(TEXT("Cylinder"), P + HAUT * 0.5f, FVector(14, 14, 1), FLinearColor(0.82f, 0.80f, 0.74f)));
			Tasse[i] = Objet(TEXT("Cylinder"), P + HAUT * 5.f, FVector(7.5f, 7.5f, 8), FLinearColor(0.85f, 0.83f, 0.78f));
			Autres.Add(Objet(TEXT("Cylinder"), P + HAUT * 9.05f, FVector(6.4f, 6.4f, 0.2f), FLinearColor(0.11f, 0.045f, 0.015f)));
			Autres.Last().Base = P + HAUT * 9.05f;
		}
		const FVector Plat = Top + Dr * 7.f;
		Autres.Add(Objet(TEXT("Cylinder"), Plat + HAUT * 0.7f, FVector(22, 22, 1.4f), FLinearColor(0.75f, 0.73f, 0.68f)));
		static const FVector G[] = { FVector(-4, -3, 3.4), FVector(4, -2, 3.4), FVector(0, 5, 3.4), FVector(0, 0, 7.2) };
		for (int32 i = 0; i < 4; ++i)
		{
			FObjet B = Objet(TEXT("Cube"), Plat + G[i], FVector(6.5f, 6.5f, 3.6f), FLinearColor(0.50f, 0.23f, 0.045f));
			FObjet Sucre = Objet(TEXT("Cube"), Plat + G[i] + HAUT * 1.9f, FVector(5.6f, 5.6f, 0.4f), FLinearColor(0.86f, 0.82f, 0.70f));
			if (B.C.IsValid()) B.C->SetWorldRotation(FRotator(0, 23.f * i, 0));
			if (Sucre.C.IsValid()) Sucre.C->SetWorldRotation(FRotator(0, 23.f * i, 0));
			if (i == 3) { Beignet = B; Autres.Add(Sucre); } else { Autres.Add(B); Autres.Add(Sucre); }
		}
		FVector P = Chaise(1.f); float Z; if (Sol(P, Z, 40.f, 80.f)) P.Z = Z;
		O = NouveauPerso(Texte(Cfg, TEXT("perso"), TEXT("Female_Adult_13")), P + Dir(Cap) * float(Nombre(Cfg, TEXT("recul"), 0.0)), Cap + 180.f, TEXT("sit_chair_idle_neutral_01"), false);
	}
	FVector Bouche(const FVector& Tete, const FVector& Av) const { return Tete + Av * 11.f - HAUT * 3.f; }
	virtual void Veiller(float Dt) override
	{
		if (!O.Valide()) return;
		const float D = Perso ? FVector::Dist2D(SolCamille(), Lieu) : 1e6f;
		O.Vise = FVCGeste();
		O.Vise.PoidsRegard = D < 450.f ? 0.9f : 0.f;
		O.Vise.Regard = OsCamille(TEXT("head"));
		Animer(O, Dt);
	}
	virtual FString Proposer(const FVector& P) override
	{
		return O.Valide() && FVector::Dist2D(P, Lieu) < 240.f ? FString::Printf(TEXT("F  Prendre un café avec %s"), *Nom.Left(Nom.Find(TEXT(" ")) > 0 ? Nom.Find(TEXT(" ")) : Nom.Len())) : FString();
	}
	virtual void Place(FVector& P, float& C) override { P = Chaise(-1.f) + Dir(Cap + 90.f) * -38.f; C = Cap; }
	virtual void Debut() override
	{
		Dit = 0; bCroque = bTinte = false;
		Visee = FVector::ZeroVector;
		bSiege = true;
		In->SiegeMobile(FVector(Chaise(-1.f).X, Chaise(-1.f).Y, Lieu.Z + Assise), Cap, Lieu.Z);
		Dire(Nom, TEXT("Assieds-toi donc, ils sortent de la friture."), 3.5f);
	}
	/** Trajet d'une main entre la table et la bouche : 0 à la table, 1 à la bouche. */
	static float Aller(float t, float T0, float Tenue) { return Lisse(T0, T0 + 1.2f, t) * (1.f - Lisse(T0 + 1.2f + Tenue, T0 + 2.4f + Tenue, t)); }
	virtual void Jouer(float Dt) override
	{
		In->SiegeMobile(FVector(Chaise(-1.f).X, Chaise(-1.f).Y, Lieu.Z + Assise), Cap, Lieu.Z);
		const FVector Av = Dir(Cap), Dr = Dir(Cap + 90.f);
		const float C = FMath::Fmod(FMath::Max(0.f, TPhase - 2.5f), 12.f);        // 0..5 : le beignet, 6..11 : le café
		const FVector Tete = OsCamille(TEXT("head"));
		const FVector PosT = Tasse[1].Base, PosB = Beignet.Base;
		const FVector Reposee = Lieu + HAUT * (Plateau + 4.f) - Av * 24.f;
		// main droite : beignet puis tasse ; main gauche : au bord de la table
		const float Prend = Lisse(0.f, 1.0f, C) * (1.f - Lisse(5.f, 5.8f, C));
		const float Monte = Aller(C, 1.1f, 0.9f);
		const float Prend2 = Lisse(5.8f, 6.8f, C) * (1.f - Lisse(10.8f, 11.8f, C));
		const float Monte2 = Aller(C, 7.f, 1.2f);
		const bool bCafe = C >= 5.8f;
		const FVector Objet = bCafe ? PosT + Dr * 5.f : PosB + HAUT * 3.f;
		const FVector Levre = Bouche(Tete, Av) - HAUT * (bCafe ? 3.f : 1.f) + Dr * 4.f;
		const float Mo = bCafe ? Monte2 : Monte;
		const float Pr = bCafe ? Prend2 : Prend;
		FVector Md = FMath::Lerp(Reposee + Dr * 17.f, Objet, double(Pr));
		Md = FMath::Lerp(Md, Levre - Av * 4.f, double(Mo)) + HAUT * (9.f * FMath::Sin(PI * Mo));
		Md += Visee * Mo;
		Cam.Main[1] = Md;
		Cam.PoidsMain[1] = Lisse(0.8f, 2.2f, TPhase);
		Cam.Doigts[1] = FMath::Lerp((Av - Dr * 0.3f - HAUT * 0.15f), (-Dr * 0.7f + HAUT * 0.55f - Av * 0.2f), double(Mo)).GetSafeNormal();
		Cam.Paume[1] = FMath::Lerp((-HAUT - Dr * 0.3f), (-Av - Dr * 0.3f), double(Mo)).GetSafeNormal();
		Cam.Poing[1] = 0.25f + 0.45f * Pr;
		Cam.Main[0] = Reposee - Dr * 17.f;
		Cam.PoidsMain[0] = Lisse(0.8f, 2.2f, TPhase);
		Cam.Doigts[0] = (Av + Dr * 0.4f).GetSafeNormal();
		Cam.Paume[0] = -HAUT;
		Cam.Poing[0] = 0.25f;
		// l'objet suit la main quand elle le tient
		const FVector Vraie = OsCamille(TEXT("hand_r"));
		const FVector Doigt = OsCamille(TEXT("middle_02_r"));
		const FVector Prise = FMath::Lerp(Vraie, Doigt, 0.7);
		const bool bTientB = !bCafe && C > 0.95f && C < 4.9f, bTientT = bCafe && C > 6.7f && C < 10.9f;
		if (Beignet.C.IsValid()) Beignet.C->SetWorldLocation(bTientB ? Prise : PosB);
		// la tasse quitte peu à peu les doigts pour les lèvres ; la main, corrigée d'après l'écart, la rejoint (la tasse passait à côté de la bouche)
		const FVector AuxLevres = Tete + Av * 13.f + HAUT * 0.5f;
		const FVector DansMain = Prise - Dr * 4.f;
		if (bTientT && Monte2 > 0.2f) Visee = (Visee + (AuxLevres - DansMain) * FMath::Min(1.f, Dt * 3.f) * Monte2).GetClampedToMaxSize(16.f);
		const float Colle = bTientT ? Lisse(0.55f, 0.95f, Monte2) : 0.f;
		if (Tasse[1].C.IsValid()) Tasse[1].C->SetWorldLocationAndRotation(bTientT ? FMath::Lerp(DansMain, AuxLevres, double(Colle)) : PosT, FRotator(bTientT ? 28.f * Monte2 : 0.f, Cap, 0));
		if (!bCafe && Monte > 0.95f && !bCroque) { bCroque = true; Son(TEXT("croque"), Levre, 0.6f); if (Beignet.C.IsValid()) Beignet.C->SetWorldScale3D(FVector(0.043f, 0.05f, 0.032f)); }
		if (bCafe && C > 10.9f && !bTinte) { bTinte = true; Son(TEXT("tasse"), PosT, 0.5f); }
		if (C < 0.3f) { bCroque = bTinte = false; if (Beignet.C.IsValid()) Beignet.C->SetWorldScale3D(FVector(0.065f, 0.065f, 0.036f)); }
		// Odette : parle avec les mains, boit à son tour
		const float Co = FMath::Fmod(TPhase + 6.f, 12.f);
		const float Boit = Aller(Co, 6.f, 1.3f);
		const float TientO = Lisse(5.f, 6.f, Co) * (1.f - Lisse(9.8f, 10.8f, Co));
		O.Vise = FVCGeste();
		O.Vise.PoidsRegard = 0.9f - 0.5f * Boit;
		O.Vise.Regard = Tete;
		if (TientO > 0.01f)
		{
			const FVector To = OsPerso(O, TEXT("Head"));
			const FVector Lo = To - Av * 12.f - HAUT * 5.f - Dr * 4.f;
			FVector Mo2 = FMath::Lerp(Tasse[0].Base - Dr * 5.f, Lo + Av * 4.f, double(Boit)) + HAUT * (9.f * FMath::Sin(PI * Boit));
			O.Vise.Main[1] = Mo2;
			O.Vise.PoidsMain[1] = TientO;
			O.Vise.Doigts[1] = FMath::Lerp((-Av + Dr * 0.3f), (Dr * 0.7f + HAUT * 0.5f), double(Boit)).GetSafeNormal();
			O.Vise.Paume[1] = FMath::Lerp((Dr - HAUT * 0.3f), (Av + Dr * 0.3f), double(Boit)).GetSafeNormal();
			O.Vise.Poing[1] = 0.6f;
		}
		JouerClip(O, Dit == 1 || Dit == 3 ? TEXT("sit_chair_gestic_thoughtful") : (Dit == 2 ? TEXT("sit_chair_gestic_shrug_01") : TEXT("sit_chair_idle_neutral_01")), 1.f);
		Animer(O, Dt);
		if (Tasse[0].C.IsValid())
		{
			const bool bTient = Co > 6.f && Co < 9.6f;
			Tasse[0].C->SetWorldLocation(bTient ? FMath::Lerp(OsPerso(O, TEXT("R Hand")), OsPerso(O, TEXT("R Finger21")), 0.7) + Dr * 4.f : Tasse[0].Base);
		}
		static const TCHAR* DIRE[] = { TEXT("Souffle le sucre pas trop fort, sinon on repart tout blanc."), TEXT("Ma grand-mère mettait de la chicorée dans le café. Moi aussi, et personne ne s'est plaint."),
			TEXT("Ce quartier, il faut le prendre assis. Debout, on ne voit que les façades."), TEXT("Reviens demain. Il y aura du pain perdu.") };
		static const float QUAND[] = { 5.f, 11.f, 17.f, 23.f };
		if (Dit < 4 && TPhase > QUAND[Dit]) { Dire(Nom, DIRE[Dit], 4.8f); ++Dit; }
		const FVector Cible = Lieu + HAUT * 106.f;
		if (TPhase < 8.f) Camera(Cible, 92.f, 225.f, 38.f, 48.f);
		else if (TPhase < 17.f) Camera(Cible + HAUT * 8.f - Av * 30.f, 38.f, 175.f, 20.f, 44.f);
		else Camera(Cible + HAUT * 8.f + Av * 30.f, 145.f, 185.f, 26.f, 44.f);
	}
	void Ranger()
	{
		if (Beignet.C.IsValid()) Beignet.C->SetWorldLocation(Beignet.Base);
		if (Tasse[0].C.IsValid()) Tasse[0].C->SetWorldLocation(Tasse[0].Base);
		if (Tasse[1].C.IsValid()) Tasse[1].C->SetWorldLocationAndRotation(Tasse[1].Base, FRotator::ZeroRotator);
	}
	virtual bool Sortir(float Dt) override
	{
		if (TPhase < 0.05f) { Ranger(); Cam.PoidsMain[0] = Cam.PoidsMain[1] = 0.f; Dire(Nom, TEXT("À bientôt, et merci pour la compagnie."), 3.f); }
		if (bSiege && TPhase < 0.6f) In->SiegeMobile(FVector(Chaise(-1.f).X, Chaise(-1.f).Y, Lieu.Z + Assise), Cap, Lieu.Z);
		Animer(O, Dt);
		return TPhase > 0.6f;
	}
	virtual void Fin() override
	{
		if (bSiege)
		{
			bSiege = false;
			In->QuitterSiege();
			FVector P = Chaise(-1.f) + Dir(Cap + 90.f) * -60.f;
			Perso->SetActorLocation(FVector(P.X, P.Y, Lieu.Z + DemiCapsule + 3.f));
		}
		Ranger();
	}
	virtual TArray<float> Instants() const override { return { 4.6f, 11.f, 19.f }; }
};

TSharedPtr<FVCRencontre> VCCreerRencontre(const FString& Type)
{
	if (Type == TEXT("bete")) return MakeShared<FVCSceneBetePrete>();
	if (Type == TEXT("danse")) return MakeShared<FVCSceneDanse>();
	if (Type == TEXT("main")) return MakeShared<FVCSceneMain>();
	if (Type == TEXT("peche")) return MakeShared<FVCScenePeche>();
	if (Type == TEXT("cafe")) return MakeShared<FVCSceneCafe>();
	return nullptr;
}
