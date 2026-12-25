// aller, parler, examiner (chercher), prendre, porter, donner, attendre, rencontre, fin.
#include "VCObjCommun.h"
#include "Engine/World.h"
#include "VCInteractionSousSysteme.h"
#include "VCRencontres.h"

namespace
{
	using namespace VCObj;

	/** aller : rejoindre « ou » (à « rayon » cm). « essai_chemin » : par où passe l'essai. */
	struct FObjAller : FVCObjectif
	{
		int32 I = 0;
		virtual void Tick(FVCJeu& J, float) override
		{
			FVector P;
			if (J.PointDe(TEXT("ou"), Cfg, P) && Dist(J, P) < VCCle::N(Cfg, TEXT("rayon"), 250.f)) { J.Reussir(); }
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override { return J.PointDe(TEXT("ou"), Cfg, P); }
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) ? Metres(Dist(J, P)) : FString(); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const TArray<FVector> C = J.Chemin(Cfg, TEXT("essai_chemin"));
			const bool bCourir = VCCle::B(Cfg, TEXT("essai_court"), true);
			if (I < C.Num()) { if (J.EssaiAller(C[I], Dt, 150.f, bCourir)) { ++I; } return; }
			FVector P;
			if (J.PointDe(TEXT("ou"), Cfg, P)) { J.EssaiAller(P, Dt, VCCle::N(Cfg, TEXT("rayon"), 250.f) * 0.8f, bCourir); }
		}
	};
	VC_OBJECTIF("aller", FObjAller, "ou", "rayon essai_chemin essai_court")

	/** parler : F près de « qui » ouvre la conversation « dialogue » ; réussi quand elle est menée au bout. */
	struct FObjParler : FVCObjectif
	{
		bool Pres(FVCJeu& J) const
		{
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			return A && Dist(J, A->P) < VCCle::N(Cfg, TEXT("distance"), 260.f) && FMath::Abs(J.PosJoueur().Z - A->P.Z) < 200.f;
		}
		float T = 0.f;
		bool bOuvert = false;
		virtual void Entrer(FVCJeu& J) override { J.Regarder(VCCle::S(Cfg, TEXT("qui")), TEXT("joueur")); }
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			T += Dt;
			if (!bOuvert && T > 1.f && VCCle::B(Cfg, TEXT("auto")) && !J.EnDialogue() && !J.Parle())
			{
				bOuvert = J.Parler(VCCle::S(Cfg, TEXT("qui")), VCCle::S(Cfg, TEXT("dialogue")));
			}
			const float Lum = VCCle::N(Cfg, TEXT("lumiere"), 0.f);
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			if (Lum > 0.f && A && J.EnDialogue())
			{
				const FVector Vc = (J.PosJoueur() - A->P).GetSafeNormal2D();
				J.Lumiere(A->P + Vc * 90.f + FVector(-Vc.Y, Vc.X, 0) * 90.f + FVector(0, 0, 190), Lum);
			}
			else if (Lum > 0.f) { J.Lumiere(FVector::ZeroVector, 0.f); }
			if (J.DialogueFini(VCCle::S(Cfg, TEXT("dialogue")))) { J.Lumiere(FVector::ZeroVector, 0.f); J.Reussir(); }
		}
		// « Tick » s'arrête tant que la conversation de l'histoire est ouverte
		virtual void EnConversation(FVCJeu& J) override { J.Expo(VCCle::N(Cfg, TEXT("expo"), 0.f)); }
		virtual bool Touche(FVCJeu& J) override
		{
			return Pres(J) && !J.EnDialogue() && J.Parler(VCCle::S(Cfg, TEXT("qui")), VCCle::S(Cfg, TEXT("dialogue")));
		}
		virtual FString Invite(FVCJeu& J) override
		{
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			return A && Pres(J) && !J.EnDialogue() ? J.Accorder(VCCle::S(Cfg, TEXT("invite"), TEXT("F  Parler à ") + A->Nom)) : FString();
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			if (A) { P = A->P; }
			return A != nullptr;
		}
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) && Dist(J, P) > 800.f ? Metres(Dist(J, P)) : FString(); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			if (!A) { return; }
			const FVector But = A->P + (J.PosJoueur() - A->P).GetSafeNormal2D() * 150.f;
			if (Pres(J) && Dist(J, A->P) < 220.f) { if (!J.EnDialogue()) { Touche(J); } }
			else { J.EssaiAller(But, Dt, 60.f); }
		}
	};
	VC_OBJECTIF("parler", FObjParler, "qui dialogue", "invite distance lumiere expo auto")

	/** examiner / chercher : « objets » [{a, invite, image, titre, texte, retenir, distance}] ; « nombre » à trouver (tous par défaut). */
	struct FObjExaminer : FVCObjectif
	{
		TSet<int32> Vus;
		virtual void Entrer(FVCJeu& J) override
		{
			// objets soumis à « si », « sauf » ou « images » : on travaille sur une copie filtrée de l'étape
			TArray<TSharedPtr<FJsonValue>> L;
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("objets"))) { if (J.Condition(V->AsObject())) { L.Add(V); } }
			TSharedPtr<FJsonObject> F = MakeShared<FJsonObject>();
			for (const auto& K : Cfg->Values) { F->SetField(FString(K.Key), K.Value); }
			F->SetArrayField(TEXT("objets"), L);
			Cfg = F;
		}
		bool Lieu(FVCJeu& J, int32 i, FVector& P, TSharedPtr<FJsonObject>& O) const
		{
			const TArray<TSharedPtr<FJsonValue>> L = VCCle::A(Cfg, TEXT("objets"));
			if (!L.IsValidIndex(i)) { return false; }
			O = L[i]->AsObject();
			return J.PointDe(TEXT("a"), O, P);
		}
		int32 Proche(FVCJeu& J) const
		{
			int32 M = INDEX_NONE;
			float D = 1e9f;
			for (int32 i = 0; i < VCCle::A(Cfg, TEXT("objets")).Num(); ++i)
			{
				FVector P;
				TSharedPtr<FJsonObject> O;
				if (!Vus.Contains(i) && Lieu(J, i, P, O) && Dist(J, P) < VCCle::N(O, TEXT("distance"), 230.f) && Dist(J, P) < D) { M = i; D = Dist(J, P); }
			}
			return M;
		}
		int32 Voulu() const { return int32(VCCle::N(Cfg, TEXT("nombre"), float(VCCle::A(Cfg, TEXT("objets")).Num()))); }
		virtual void Tick(FVCJeu& J, float) override { if (Vus.Num() >= Voulu() && !J.FicheOuverte()) { J.Reussir(); } }
		virtual bool Touche(FVCJeu& J) override
		{
			const int32 i = Proche(J);
			FVector P;
			TSharedPtr<FJsonObject> O;
			if (i == INDEX_NONE || !Lieu(J, i, P, O)) { return false; }
			Vus.Add(i);
			J.Fiche(VCCle::S(O, TEXT("image")), VCCle::S(O, TEXT("titre")), VCCle::S(O, TEXT("texte")));
			const FString R = VCCle::S(O, TEXT("retenir"));
			if (!R.IsEmpty()) { J.Retenir(R); }
			return true;
		}
		virtual FString Invite(FVCJeu& J) override
		{
			const int32 i = Proche(J);
			FVector P;
			TSharedPtr<FJsonObject> O;
			return i != INDEX_NONE && Lieu(J, i, P, O) ? J.Accorder(VCCle::S(O, TEXT("invite"), TEXT("F  Examiner"))) : FString();
		}
		virtual FString Detail(FVCJeu& J) override
		{
			const int32 N = Voulu();
			return N > 1 ? FString::Printf(TEXT("%d sur %d"), Vus.Num(), N) : FString();
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			TSharedPtr<FJsonObject> O;
			for (int32 i = 0; i < VCCle::A(Cfg, TEXT("objets")).Num(); ++i) { if (!Vus.Contains(i) && Lieu(J, i, P, O)) { return true; } }
			return false;
		}
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			FVector P;
			if (!Cible(J, P)) { return; }
			if (Dist(J, P) < 180.f) { Touche(J); }
			else { J.EssaiAller(P, Dt, 150.f); }
		}
	};
	VC_OBJECTIF("examiner", FObjExaminer, "objets", "nombre")
	static const FVCInscriptionObjectif VCInscrit_Chercher(TEXT("chercher"), []() -> TSharedRef<FVCObjectif> { return MakeShared<FObjExaminer>(); });

	/** Ce qui se prend, se porte, se donne : une touche près de la cible. */
	struct FObjTouche : FVCObjectif
	{
		virtual const TCHAR* CleCible() const = 0;
		virtual FString InviteDefaut() const = 0;
		virtual void Faire(FVCJeu& J) = 0;
		bool Ou(FVCJeu& J, FVector& P) const
		{
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, CleCible()));
			if (A) { P = A->P; }
			return A != nullptr;
		}
		bool Pres(FVCJeu& J) const { FVector P; return Ou(J, P) && Dist(J, P) < VCCle::N(Cfg, TEXT("distance"), 230.f); }
		virtual bool Touche(FVCJeu& J) override { if (!Pres(J)) { return false; } Faire(J); return true; }
		virtual FString Invite(FVCJeu& J) override { return Pres(J) ? J.Accorder(VCCle::S(Cfg, TEXT("invite"), InviteDefaut())) : FString(); }
		virtual bool Cible(FVCJeu& J, FVector& P) override { return Ou(J, P); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			FVector P;
			if (!Ou(J, P)) { return; }
			if (Pres(J)) { Touche(J); }
			else { J.EssaiAller(P, Dt, 150.f); }
		}
	};
	struct FObjPrendre : FObjTouche
	{
		virtual const TCHAR* CleCible() const override { return TEXT("objet"); }
		virtual FString InviteDefaut() const override { return TEXT("F  Prendre"); }
		virtual void Faire(FVCJeu& J) override { J.Porter(VCCle::S(Cfg, TEXT("objet"))); J.Reussir(); }
	};
	VC_OBJECTIF("prendre", FObjPrendre, "objet", "invite distance")

	struct FObjDonner : FObjTouche
	{
		virtual const TCHAR* CleCible() const override { return TEXT("qui"); }
		virtual FString InviteDefaut() const override { return TEXT("F  Donner"); }
		virtual void Faire(FVCJeu& J) override
		{
			const FString Chose = VCCle::S(Cfg, TEXT("objet"), J.Porte());
			const FString Qui = VCCle::S(Cfg, TEXT("qui"));
			TSharedPtr<FJsonObject> Act = MakeShared<FJsonObject>();
			Act->SetStringField(TEXT("qui"), Chose);
			Act->SetStringField(TEXT("main"), Qui);
			Act->SetStringField(TEXT("os"), VCCle::S(Cfg, TEXT("os"), TEXT("Bip01-R-Hand")));
			J.Action(Act);
			J.Tourner(Qui, TEXT("joueur"));
			J.Reussir();
		}
	};
	VC_OBJECTIF("donner", FObjDonner, "qui", "objet invite distance os")

	/** porter : amener ce qu'on tient jusqu'à « vers ». */
	struct FObjPorter : FVCObjectif
	{
		virtual void Tick(FVCJeu& J, float) override
		{
			FVector P;
			if (J.PointDe(TEXT("vers"), Cfg, P) && Dist(J, P) < VCCle::N(Cfg, TEXT("rayon"), 220.f)) { J.Reussir(); }
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override { return J.PointDe(TEXT("vers"), Cfg, P); }
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) ? Metres(Dist(J, P)) : FString(); }
		virtual void Essai(FVCJeu& J, float Dt) override { FVector P; if (Cible(J, P)) { J.EssaiAller(P, Dt, 150.f); } }
	};
	VC_OBJECTIF("porter", FObjPorter, "vers", "rayon")

	/** attendre : F fait passer le temps jusqu'à « moment » (jour, soir), avec un fondu. */
	struct FObjAttendre : FVCObjectif
	{
		float T = -1.f;
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			const FString M = VCCle::S(Cfg, TEXT("moment"), TEXT("soir"));
			if (T < 0.f) { if (J.Nuit() == (M == TEXT("soir"))) { J.Reussir(); } return; }
			const float Avant = T;
			T += Dt;
			J.Voile(FMath::Clamp(T / 0.8f, 0.f, 1.f) - FMath::Clamp((T - 2.2f) / 1.f, 0.f, 1.f));
			if (Avant < 1.1f && T >= 1.1f) { J.Moment(M, FString()); }
			if (T > 3.3f) { J.Voile(0.f); J.Reussir(); }
		}
		virtual bool Touche(FVCJeu& J) override { if (T < 0.f) { T = 0.f; } return true; }
		virtual FString Invite(FVCJeu& J) override { return T < 0.f ? J.Accorder(VCCle::S(Cfg, TEXT("invite"), TEXT("F  Attendre"))) : FString(); }
		virtual void Sortir(FVCJeu& J) override { J.Voile(0.f); }
		virtual void Essai(FVCJeu& J, float) override { Touche(J); }
	};
	VC_OBJECTIF("attendre", FObjAttendre, "", "moment invite")

	/** rencontre : jouer une rencontre existante (Data/rencontres.json). */
	struct FObjRencontre : FVCObjectif
	{
		bool bJouee = false;
		virtual void Tick(FVCJeu& J, float) override
		{
			const UVCRencontres* R = J.Monde()->GetSubsystem<UVCRencontres>();
			const FString Id = VCCle::S(Cfg, TEXT("rencontre"));
			if (R && R->IdEnCours() == Id) { bJouee = true; }
			else if (bJouee) { J.Reussir(); }
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override { return J.PointDe(TEXT("ou"), Cfg, P); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			UVCRencontres* R = J.Monde()->GetSubsystem<UVCRencontres>();
			FVector P;
			if (R && R->IdProposee() == VCCle::S(Cfg, TEXT("rencontre"))) { R->Touche(); }
			else if (!bJouee && J.PointDe(TEXT("ou"), Cfg, P)) { J.EssaiAller(P, Dt, 150.f); }
		}
	};
	VC_OBJECTIF("rencontre", FObjRencontre, "rencontre", "ou")

	/** fin : carton de fin, histoire terminée. « fin » : nom de l'issue gardé dans la sauvegarde. */
	struct FObjFin : FVCObjectif
	{
		virtual void Tick(FVCJeu& J, float) override { J.Finir(VCCle::S(Cfg, TEXT("titre"), TEXT("Fin")), VCCle::S(Cfg, TEXT("texte")), VCCle::S(Cfg, TEXT("fin"))); }
	};
	VC_OBJECTIF("fin", FObjFin, "", "titre texte fin menu")
}
