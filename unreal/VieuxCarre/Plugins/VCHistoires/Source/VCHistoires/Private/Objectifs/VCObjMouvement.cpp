// suivre, filer, poursuivre, fuir : quelqu'un (ou une bête) marche ou court sur « chemin ».
#include "VCObjCommun.h"
#include "GameFramework/Character.h"

namespace
{
	using namespace VCObj;

	/** Base : la cible parcourt son chemin, s'arrête aux points marqués, puis repart. */
	struct FObjMeneur : FVCObjectif
	{
		TArray<FVector> Route;
		TArray<int32> Arrets;           // indices de points où il se passe quelque chose
		int32 IArret = 0, Debut = 0;
		float Pause = 0.f, Vitesse = 110.f;
		bool bEnPause = false, bAttend = false, bArrive = false;
		FTrace Trace;
		int32 ITrace = 0;

		FString Qui() const { return VCCle::S(Cfg, TEXT("qui")); }
		virtual void Entrer(FVCJeu& J) override
		{
			Route = J.Chemin(Cfg);
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("pauses"))) { Arrets.Add(int32(VCCle::N(V->AsObject(), TEXT("i"), 0.f))); }
			Vitesse = VCCle::N(Cfg, TEXT("vitesse"), 110.f);
			// l'écart de départ est jalonné : sinon l'essai, qui suit la trace, attend que « qui » soit trop loin
			if (const FVCActeur* A = J.Acteur(Qui()))
			{
				const FVector M = J.PosJoueur();
				const int32 N = FMath::Max(1, FMath::CeilToInt(FVector::Dist2D(M, A->P) / 100.f));
				for (int32 k = 0; k <= N; ++k) { Trace.Noter(FMath::Lerp(M, A->P, float(k) / N)); }
			}
			Partir(J, Vitesse);
		}
		/** Vers le prochain arrêt (ou la fin). */
		void Partir(FVCJeu& J, float V)
		{
			const int32 Fin = Arrets.IsValidIndex(IArret) ? FMath::Min(Arrets[IArret] + 1, Route.Num()) : Route.Num();
			TArray<FVector> P;
			for (int32 i = Debut; i < Fin; ++i) { P.Add(Route[i]); }
			J.Marcher(Qui(), P, V);
		}
		void Interrompre(FVCJeu& J)
		{
			if (FVCActeur* A = J.Acteur(Qui()))
			{
				Debut = FMath::Min(Debut + A->IChemin, Route.Num());
				J.Halte(Qui());
			}
		}
		/** Avance le long du chemin ; vrai quand il est arrivé au bout. */
		bool Mener(FVCJeu& J, float Dt, float V)
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A || bArrive) { return bArrive; }
			Trace.Noter(A->P);
			if (bEnPause)
			{
				Pause -= Dt;
				if (Pause <= 0.f) { bEnPause = false; ++IArret; A->Regarde.Reset(); Partir(J, V); }
				return false;
			}
			if (A->bArrive)
			{
				if (Arrets.IsValidIndex(IArret))
				{
					const TSharedPtr<FJsonObject> P = VCCle::A(Cfg, TEXT("pauses"))[IArret]->AsObject();
					Debut = FMath::Min(Arrets[IArret] + 1, Route.Num());
					bEnPause = true;
					Pause = VCCle::N(P, TEXT("duree"), 2.5f);
					ArretAtteint(J, P);
				}
				else if (Debut < Route.Num() && A->Chemin.Num() == 0) { Partir(J, V); }
				else { bArrive = true; }
			}
			else { A->VitesseVoulue = V; }
			return bArrive;
		}
		virtual void ArretAtteint(FVCJeu& J, const TSharedPtr<FJsonObject>& P)
		{
			const FString An = VCCle::S(P, TEXT("anim"));
			if (!An.IsEmpty()) { J.Geste(Qui(), An, Pause); }
			const FString T = VCCle::S(P, TEXT("tourne"));
			if (!T.IsEmpty()) { J.Tourner(Qui(), T); J.Regarder(Qui(), T); }
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(P, TEXT("actions"))) { J.Action(V->AsObject()); }
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			const FVCActeur* A = J.Acteur(Qui());
			if (A) { P = A->P; }
			return A != nullptr;
		}
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) ? Metres(Dist(J, P)) : FString(); }
		virtual void Sortir(FVCJeu& J) override { J.Halte(Qui()); J.Jauge(-1.f); J.Regarder(Qui(), FString()); }
	};

	/** suivre : il guide ; trop loin, il s'arrête, se retourne et attend. « perdu » cm : échec. */
	struct FObjSuivre : FObjMeneur
	{
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			const float D = Dist(J, A->P);
			const float Attendre = VCCle::N(Cfg, TEXT("attendre"), 900.f);
			if (D > VCCle::N(Cfg, TEXT("perdu"), 3500.f)) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Vous l'avez perdu de vue.")))); return; }
			if (!bArrive && !bEnPause)
			{
				if (!bAttend && D > Attendre)
				{
					bAttend = true;
					Interrompre(J);
					J.Tourner(Qui(), TEXT("joueur"));
					J.Regarder(Qui(), TEXT("joueur"));
					const TSharedPtr<FJsonObject> Ap = VCCle::Obj(Cfg, TEXT("appel"));
					if (Ap) { J.Action(Ap); }
					return;          // sans quoi l'arrêt forcé passerait pour une arrivée à l'étape suivante
				}
				else if (bAttend)
				{
					J.Tourner(Qui(), TEXT("joueur"));
					if (D < Attendre * 0.55f) { bAttend = false; A->Regarde.Reset(); Partir(J, Vitesse); }
					return;
				}
			}
			if (Mener(J, Dt, Vitesse) && D < VCCle::N(Cfg, TEXT("arrivee"), 450.f)) { J.Reussir(); }
		}
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			FVector V;
			if (Trace.Derriere(J.PosJoueur(), bArrive ? 0.f : 280.f, ITrace, V)) { J.EssaiAller(V, Dt, 100.f, Dist(J, A->P) > 700.f); }
			else if (Dist(J, A->P) > (bArrive ? 300.f : bAttend ? VCCle::N(Cfg, TEXT("attendre"), 900.f) * 0.4f : 600.f)) { J.EssaiAller(A->P, Dt, 250.f); }
		}
	};
	VC_OBJECTIF("suivre", FObjSuivre, "qui chemin", "vitesse attendre perdu pauses appel arrivee echec echec_texte")

	/** filer : le suivre sans se faire voir. Aux arrêts marqués « regard », il se retourne. Trop près ou vu : l'attention monte. */
	struct FObjFiler : FObjMeneur
	{
		float Attention = 0.f, Loin = 0.f;
		bool bRegard = false, bDejaRate = false;
		virtual void ArretAtteint(FVCJeu& J, const TSharedPtr<FJsonObject>& P) override
		{
			FObjMeneur::ArretAtteint(J, P);
			if (VCCle::B(P, TEXT("regard")))
			{
				if (FVCActeur* A = J.Acteur(Qui())) { A->CapVoulu = A->Cap + 180.f; }
			}
			bRegard = VCCle::B(P, TEXT("regard"));
		}
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			const float D = Dist(J, A->P);
			Mener(J, Dt, Vitesse);
			if (!bEnPause) { bRegard = false; }
			const FVector Oeil = A->P + FVector(0, 0, 160), Moi = J.PosJoueur() + FVector(0, 0, 130);
			const bool bDevant = FVector::DotProduct((J.PosJoueur() - A->P).GetSafeNormal2D(), FRotator(0, A->Cap, 0).Vector()) > 0.3f;
			const float Portee = VCCle::N(Cfg, TEXT("portee"), 1500.f), Pres = VCCle::N(Cfg, TEXT("trop_pres"), 450.f);
			float Monte = 0.f;
			if (bRegard && bDevant && D < Portee && J.Voit(Oeil, Moi)) { Monte = 0.75f * FMath::Clamp((Portee - D) / (Portee * 0.6f), 0.15f, 1.f); }
			else if (D < Pres && J.Voit(Oeil, Moi)) { Monte = 0.45f * FMath::Clamp((Pres - D) / Pres + 0.4f, 0.f, 1.f); }
			Attention = FMath::Clamp(Attention + (Monte > 0.f ? Monte : -0.3f) * Dt, 0.f, 1.f);
			J.Jauge(Attention, bRegard ? TEXT("Il se retourne") : (Monte > 0.f ? TEXT("Trop près") : TEXT("Discrétion")));
			if (Attention >= 1.f) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("vu_texte"), TEXT("Il vous a repéré{e|}.")))); return; }
			Loin = D > VCCle::N(Cfg, TEXT("trop_loin"), 2600.f) ? Loin + Dt : 0.f;
			if (Loin > 4.f) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Vous l'avez perdu.")))); return; }
			if (bArrive) { J.Reussir(); }
		}
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) ? Metres(Dist(J, P)) + TEXT(" · restez à distance") : FString(); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			const float Ecart = J.EssaiRate() ? 150.f : VCCle::N(Cfg, TEXT("essai_ecart"), 1100.f);
			FVector V;
			if ((J.EssaiRate() || !bRegard) && Trace.Derriere(J.PosJoueur(), Ecart, ITrace, V)) { J.EssaiAller(V, Dt, 110.f, J.EssaiRate() || Dist(J, A->P) > 1600.f); }
		}
	};
	VC_OBJECTIF("filer", FObjFiler, "qui chemin", "vitesse trop_pres trop_loin portee pauses vu_texte echec echec_texte essai_ecart")

	/** poursuivre : il court ; le rattraper à « rattraper » cm. Sa vitesse se relâche si on est loin. */
	struct FObjPoursuivre : FObjMeneur
	{
		float T = 0.f, Couru = 0.f;
		FVector Avant = FVector::ZeroVector;
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			T += Dt;
			const float D = Dist(J, A->P);
			if (!Avant.IsZero()) { Couru += FVector::Dist2D(Avant, A->P); }
			Avant = A->P;
			// avant « au_moins » cm de course, il garde de l'avance et ne se laisse pas prendre
			const bool bTot = Couru < VCCle::N(Cfg, TEXT("au_moins"), 0.f);
			const float V = Vitesse * (bTot ? (D < 750.f ? 1.75f : 1.1f) : D > 1500.f ? 0.82f : (D < 500.f ? 1.05f : 0.96f));
			if (!bTot && T > 2.5f && D < VCCle::N(Cfg, TEXT("rattraper"), 220.f)) { J.Halte(Qui()); J.Tourner(Qui(), TEXT("joueur")); J.Reussir(TEXT("rattrape")); return; }
			if (D > VCCle::N(Cfg, TEXT("perdu"), 3800.f)) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Il vous a semé{e|}.")))); return; }
			if (Mener(J, Dt, V) && D < 1600.f) { J.Halte(Qui()); J.Tourner(Qui(), TEXT("joueur")); J.Reussir(TEXT("essouffle")); }
		}
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			if (J.EssaiRate()) { return; }
			FVector V;
			if (Trace.Derriere(J.PosJoueur(), 60.f, ITrace, V)) { J.EssaiAller(V, Dt, 80.f, true); }
			else { J.EssaiAller(A->P, Dt, 120.f, true); }
		}
	};
	VC_OBJECTIF("poursuivre", FObjPoursuivre, "qui chemin", "vitesse rattraper perdu au_moins pauses echec echec_texte")

	/** fuir : « qui » poursuit le joueur ; atteindre « vers » sans être rattrapé. */
	struct FObjFuir : FVCObjectif
	{
		FTrace Trace;
		int32 I = 0;
		float T = 0.f;
		FString Qui() const { return VCCle::S(Cfg, TEXT("qui")); }
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			FVector But;
			if (!A || !J.PointDe(TEXT("vers"), Cfg, But)) { return; }
			T += Dt;
			Trace.Noter(J.PosJoueur());
			if (T > VCCle::N(Cfg, TEXT("avance"), 1.5f) && A->bArrive)
			{
				TArray<FVector> P;
				// un poursuivant « décor » (barque) suit le sillage en restant à sa hauteur
				const bool bDecor = A->Genre == FVCActeur::EGenre::Decor;
				for (int32 k = I; k < Trace.P.Num(); ++k) { P.Add(bDecor ? FVector(Trace.P[k].X, Trace.P[k].Y, A->P.Z) : Trace.P[k]); }
				I = Trace.P.Num();
				if (P.Num()) { J.Marcher(Qui(), P, VCCle::N(Cfg, TEXT("vitesse"), 320.f)); }
			}
			if (Dist(J, A->P) < 130.f && T > 2.f) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Vous êtes rattrapé{e|}.")))); return; }
			if (Dist(J, But) < VCCle::N(Cfg, TEXT("rayon"), 300.f)) { J.Halte(Qui()); J.Reussir(); }
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override { return J.PointDe(TEXT("vers"), Cfg, P); }
		virtual FString Detail(FVCJeu& J) override { FVector P; return Cible(J, P) ? Metres(Dist(J, P)) : FString(); }
		virtual void Sortir(FVCJeu& J) override { J.Halte(Qui()); }
		int32 IEssai = 0;
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			// « chemin » : par où l'essai passe (méandres en barque)
			const TArray<FVector> C = J.Chemin(Cfg);
			FVector P;
			if (J.EssaiRate()) { return; }
			if (C.IsValidIndex(IEssai)) { if (J.EssaiAller(C[IEssai], Dt, 150.f, true)) { ++IEssai; } return; }
			if (Cible(J, P)) { J.EssaiAller(P, Dt, 150.f, true); }
		}
	};
	VC_OBJECTIF("fuir", FObjFuir, "qui vers", "vitesse rayon avance echec echec_texte chemin")
	/** barque : monter dans la barque du bayou (F au ponton) et aller jusqu'à « ou ». « placer » : [x, y, z, lacet], où elle attend ;
	    « fanal » : 0..1 ; « discret » : cm, près de « ou » il faut avancer lentement (sinon retour au départ). */
	struct FObjBarque : FVCObjectif
	{
		float Ancien = -1.f, VitesseB = 0.f;
		FVector Avant = FVector::ZeroVector;
		int32 I = 0;
		virtual void Entrer(FVCJeu& J) override
		{
			const TArray<TSharedPtr<FJsonValue>> Pl = VCCle::A(Cfg, TEXT("placer"));
			if (Pl.Num() >= 4) { J.PlacerBarque(FVector(Pl[0]->AsNumber(), Pl[1]->AsNumber(), Pl[2]->AsNumber()), Pl[3]->AsNumber()); }
			J.Fanal(VCCle::N(Cfg, TEXT("fanal"), 1.f));
		}
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVector P;
			float Lacet = 0.f;
			if (!J.Barque(P, Lacet)) { return; }
			const float V = Avant.IsZero() || Dt <= 0.f ? 0.f : FVector::Dist2D(Avant, P) / Dt;
			Avant = P;
			VitesseB = FMath::FInterpTo(VitesseB, V, Dt, 3.f);
			FVector But;
			if (!J.PointDe(TEXT("ou"), Cfg, But)) { if (J.ABord()) { J.Reussir(); } return; }
			const float D = FVector::Dist2D(P, But);
			const float Discret = VCCle::N(Cfg, TEXT("discret"), 0.f);
			if (Discret > 0.f && J.ABord())
			{
				const float Trop = FMath::Clamp((VitesseB - 170.f) / 150.f, 0.f, 1.f);
				Ancien = FMath::Clamp(FMath::Max(Ancien, 0.f) + (D < Discret && Trop > 0.f ? Trop * 0.6f : -0.35f) * Dt, 0.f, 1.f);
				J.Jauge(D < Discret * 1.3f ? Ancien : -1.f, TEXT("Le bruit de la rame — doucement"));
				if (Ancien >= 1.f) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Trop de bruit : la lumière s'est éteinte.")))); return; }
			}
			if (J.ABord() && D < VCCle::N(Cfg, TEXT("rayon"), 500.f)) { J.Reussir(); }
		}
		virtual FString Invite(FVCJeu& J) override { return J.ABord() ? FString() : FString(); }
		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			float Lacet = 0.f;
			if (!J.ABord()) { return J.Barque(P, Lacet); }
			return J.PointDe(TEXT("ou"), Cfg, P);
		}
		virtual FString Detail(FVCJeu& J) override
		{
			FVector P;
			if (!J.ABord()) { return TEXT("Montez dans la barque (F) · Z Q S D pour ramer"); }
			return Cible(J, P) ? Metres(Dist(J, P)) : FString();
		}
		virtual void Sortir(FVCJeu& J) override { J.Jauge(-1.f); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			FVector P;
			float Lacet = 0.f;
			if (!J.Barque(P, Lacet)) { return; }
			if (!J.ABord())
			{
				if (FVector::Dist2D(J.PosJoueur(), P) < 370.f) { J.Monter(); }
				else { J.EssaiAller(P, Dt, 300.f); }
				return;
			}
			const TArray<FVector> Ch = J.Chemin(Cfg);
			const bool bVite = J.EssaiRate() || VCCle::N(Cfg, TEXT("discret"), 0.f) <= 0.f;
			FVector But;
			if (Ch.IsValidIndex(I)) { if (J.EssaiAller(Ch[I], Dt, 350.f, bVite)) { ++I; } }
			else if (J.PointDe(TEXT("ou"), Cfg, But))
			{
				const bool bPres = FVector::Dist2D(P, But) < VCCle::N(Cfg, TEXT("discret"), 0.f) * 1.3f;
				J.EssaiAller(But, Dt, 200.f, bVite && !(bPres && !J.EssaiRate()));
			}
		}
	};
	VC_OBJECTIF("barque", FObjBarque, "", "ou rayon chemin placer fanal discret echec echec_texte")
}
