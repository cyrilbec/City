// cinema : plans de caméra enchaînés, bandes noires, fondus, actions jouées, passable. scene : des actions pendant que le joueur reste libre.
#include "VCObjCommun.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"

namespace
{
	using namespace VCObj;

	void Cacher(AActor* A, bool bCache)
	{
		if (!A) { return; }
		A->SetActorHiddenInGame(bCache);
		TArray<AActor*> E;
		A->GetAttachedActors(E, true, true);
		for (AActor* X : E) { X->SetActorHiddenInGame(bCache); }
	}

	struct FListe
	{
		struct FA { float T; TSharedPtr<FJsonObject> A; };
		TArray<FA> L;
		void Ajouter(const TSharedPtr<FJsonObject>& O, float Decalage = 0.f)
		{
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(O, TEXT("actions")))
			{
				const TSharedPtr<FJsonObject> A = V->AsObject();
				L.Add({ Decalage + VCCle::N(A, TEXT("t"), 0.f), A });
			}
		}
		void Jouer(FVCJeu& J, float T)
		{
			for (int32 i = 0; i < L.Num(); )
			{
				// deux répliques ne se chevauchent jamais : la suivante attend la fin de la voix
				if (L[i].T <= T && !(J.Parle() && L[i].A->HasField(TEXT("dit")))) { const TSharedPtr<FJsonObject> A = L[i].A; L.RemoveAt(i); J.Action(A); }
				else { ++i; }
			}
		}
		bool ResteDit(float T) const { for (const FA& X : L) { if (X.T <= T && X.A->HasField(TEXT("dit"))) { return true; } } return false; }
		void Achever(FVCJeu& J) { for (const FA& X : L) { J.Action(X.A, true); } L.Reset(); }
	};

	/** plans : [{duree, de, vers, regarde, regarde_fin, champ, champ_fin, flou, fondu, noir, actions}] ; « cacher_joueur » ; « joueur » [x,y,z] et « cap ». */
	struct FObjCinema : FVCObjectif
	{
		enum class EPhase { Entree, Plans, Sortie };
		EPhase Phase = EPhase::Entree;
		TArray<TSharedPtr<FJsonValue>> Plans;
		FListe Actions;
		int32 I = 0;
		float T = 0.f, TPlan = 0.f, TTotal = 0.f;
		bool bCache = false, bPhoto = false, bPasse = false;

		virtual void Entrer(FVCJeu& J) override
		{
			// plans dont les conditions sont remplies ; images dures coupées : les clés de « sobre » remplacent celles du plan
			TSharedPtr<FJsonObject> Sobres = MakeShared<FJsonObject>();
			Sobres->SetStringField(TEXT("images"), TEXT("sobres"));
			const bool bSobre = J.Condition(Sobres);
			Plans.Reset();
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("plans")))
			{
				const TSharedPtr<FJsonObject> O = V->AsObject();
				if (!O.IsValid() || !J.Condition(O)) { continue; }
				const TSharedPtr<FJsonObject> Retenu = VCCle::Obj(O, TEXT("sobre"));
				if (!bSobre || !Retenu) { Plans.Add(V); continue; }
				TSharedPtr<FJsonObject> F = MakeShared<FJsonObject>();
				for (const auto& K : O->Values) { F->SetField(FString(K.Key), K.Value); }
				for (const auto& K : Retenu->Values) { F->SetField(FString(K.Key), K.Value); }
				Plans.Add(MakeShared<FJsonValueObject>(F));
			}
			Actions.Ajouter(Cfg);
			J.Figer(true);
			J.Bandes(true);
			J.Cinema(true);
			T = J.Noir() * 0.6f;
		}
		void Cadrer(FVCJeu& J)
		{
			if (!Plans.IsValidIndex(I)) { return; }
			const TSharedPtr<FJsonObject> P = Plans[I]->AsObject();
			const float Duree = FMath::Max(VCCle::N(P, TEXT("duree"), 6.f), 0.5f);
			const float U = FMath::Clamp(TPlan / Duree, 0.f, 1.f);
			// départ et arrivée adoucis, sans arrêt complet : le mouvement reste vivant
			const float S = FMath::Lerp(U, FMath::SmoothStep(0.f, 1.f, U), 0.65f);
			FVector De, Vers, R, Rf;
			if (!J.PointDe(TEXT("de"), P, De)) { return; }
			if (!J.PointDe(TEXT("vers"), P, Vers)) { Vers = De; }
			if (!J.PointDe(TEXT("regarde"), P, R)) { R = De + FVector(100, 0, 0); }
			else if (const TSharedPtr<FJsonValue> V = P->TryGetField(TEXT("regarde")); V && V->Type == EJson::String) { R.Z += VCCle::N(P, TEXT("hauteur"), 140.f); }
			if (!J.PointDe(TEXT("regarde_fin"), P, Rf)) { Rf = R; }
			else if (const TSharedPtr<FJsonValue> V = P->TryGetField(TEXT("regarde_fin")); V && V->Type == EJson::String) { Rf.Z += VCCle::N(P, TEXT("hauteur"), 140.f); }
			const float Ch = VCCle::N(P, TEXT("champ"), 40.f);
			J.Camera(FMath::Lerp(De, Vers, S), FMath::Lerp(R, Rf, S), FMath::Lerp(Ch, VCCle::N(P, TEXT("champ_fin"), Ch), S), VCCle::N(P, TEXT("flou"), 0.f));
			J.Expo(VCCle::N(P, TEXT("expo"), 0.f));
			// appoint : à côté de la caméra, à un mètre de ce qu'on regarde
			{
				const FVector Cbl = FMath::Lerp(R, Rf, S), Vc = (FMath::Lerp(De, Vers, S) - Cbl).GetSafeNormal2D();
				J.Lumiere(Cbl + Vc * 130.f + FVector(-Vc.Y, Vc.X, 0) * 70.f + FVector(0, 0, 60), VCCle::N(P, TEXT("lumiere"), 0.f));
			}
		}
		void Commencer(FVCJeu& J)
		{
			J.Installation();
			FVector P;
			if (J.PointDe(TEXT("joueur"), Cfg, P))
			{
				TSharedPtr<FJsonObject> A = MakeShared<FJsonObject>();
				A->SetField(TEXT("joueur"), Cfg->TryGetField(TEXT("joueur")));
				A->SetNumberField(TEXT("cap"), VCCle::N(Cfg, TEXT("cap"), 0.f));
				J.Action(A);
			}
			if (VCCle::B(Cfg, TEXT("cacher_joueur"))) { Cacher(J.Joueur(), true); bCache = true; }
			const FString Titre = VCCle::S(Cfg, TEXT("titre"));
			if (!Titre.IsEmpty()) { J.Carton(Titre, VCCle::S(Cfg, TEXT("sous_titre")), VCCle::N(Cfg, TEXT("duree_titre"), 4.5f)); }
		}
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			T += Dt;
			if (Phase == EPhase::Entree)
			{
				J.Voile(FMath::Clamp(T / 0.6f, 0.f, 1.f));
				if (T > 0.7f) { Commencer(J); Phase = EPhase::Plans; T = 0.f; Cadrer(J); Actions.Ajouter(Plans.Num() ? Plans[0]->AsObject() : nullptr); }
				return;
			}
			if (Phase == EPhase::Sortie)
			{
				J.Voile(FMath::Clamp(T / 0.6f, 0.f, 1.f));
				if (T < 0.65f) { Cadrer(J); return; }
				J.Reussir();          // Sortir rend la caméra sous le noir, l'étape suivante s'installe, puis le voile se lève
				return;
			}
			TPlan += Dt;
			TTotal += Dt;
			Actions.Jouer(J, TTotal);
			const TSharedPtr<FJsonObject> P = Plans.IsValidIndex(I) ? Plans[I]->AsObject() : nullptr;
			const float Duree = FMath::Max(VCCle::N(P, TEXT("duree"), 6.f), 0.5f);
			// ouverture depuis le noir, et fondus entre les plans qui le demandent
			float Noir = I == 0 ? 1.f - FMath::Clamp(TPlan / 1.2f, 0.f, 1.f) : (VCCle::B(P, TEXT("fondu")) ? 1.f - FMath::Clamp(TPlan / 0.5f, 0.f, 1.f) : 0.f);
			if (Plans.IsValidIndex(I + 1) && VCCle::B(Plans[I + 1]->AsObject(), TEXT("fondu"))) { Noir = FMath::Max(Noir, FMath::Clamp((TPlan - (Duree - 0.5f)) / 0.5f, 0.f, 1.f)); }
			if (VCCle::B(P, TEXT("noir"))) { Noir = 1.f; }          // coupe au noir : la bande son et les répliques continuent
			J.Voile(Noir);
			Cadrer(J);
			if (!bPhoto && TPlan > Duree * 0.55f) { J.EssaiPhoto(FString::Printf(TEXT("cine_%s_plan%d"), *VCCle::S(Cfg, TEXT("nom"), TEXT("x")), I + 1)); bPhoto = true; }
			// le plan attend la fin de ce qui se dit avant de couper
			if (TPlan >= Duree && !J.Parle() && !Actions.ResteDit(TTotal))
			{
				if (Plans.IsValidIndex(I + 1))
				{
					++I;
					TPlan = 0.f;
					bPhoto = false;
					float Debut = 0.f;
					for (int32 k = 0; k < I; ++k) { Debut += FMath::Max(VCCle::N(Plans[k]->AsObject(), TEXT("duree"), 6.f), 0.5f); }
					TTotal = Debut;
					Actions.Ajouter(Plans[I]->AsObject(), Debut);
					Cadrer(J);
				}
				else { Phase = EPhase::Sortie; T = 0.f; Actions.Achever(J); }
			}
		}
		virtual bool Passer(FVCJeu& J) override
		{
			if (Phase != EPhase::Plans || TTotal < 0.8f) { return true; }
			// l'état final de tout ce qui n'a pas encore été joué
			Actions.Achever(J);
			for (int32 k = I + 1; k < Plans.Num(); ++k) { Actions.Ajouter(Plans[k]->AsObject()); }
			Actions.Achever(J);
			Phase = EPhase::Sortie;
			T = 0.f;
			return true;
		}
		virtual void Sortir(FVCJeu& J) override
		{
			J.CameraRendre(0.f);
			J.Bandes(false);
			J.Cinema(false);
			J.Figer(false);
			J.Devoiler(0.9f);
			if (bCache) { Cacher(J.Joueur(), false); bCache = false; }
		}
	};
	VC_OBJECTIF("cinema", FObjCinema, "plans", "actions joueur cap cacher_joueur titre sous_titre duree_titre nom")

	/** scene : « actions » datées pendant « duree » secondes, le joueur reste libre. */
	struct FObjScene : FVCObjectif
	{
		FListe Actions;
		float T = 0.f;
		virtual void Entrer(FVCJeu&) override { Actions.Ajouter(Cfg); }
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			T += Dt;
			Actions.Jouer(J, T);
			if (T >= VCCle::N(Cfg, TEXT("duree"), 5.f)) { J.Reussir(); }
		}
	};
	VC_OBJECTIF("scene", FObjScene, "actions", "duree")
}
