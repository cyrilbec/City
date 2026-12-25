// infiltrer : gardes (vue et ouïe), jauge d'attention, s'accroupir, cachettes, bruit selon l'allure, diversions.
// Repéré : on est raccompagné (aucune violence), reprise au point de contrôle. Tout se règle dans histoire.json.
#include "VCObjCommun.h"
#include "Engine/World.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "VCInteractionSousSysteme.h"
#include "VCGesteAnim.h"

namespace
{
	using namespace VCObj;

	const TCHAR* TOUCHES_BAS[] = { TEXT("LeftControl"), TEXT("C"), TEXT("Gamepad_FaceButton_Right") };

	struct FGarde
	{
		FString Id;
		TSharedPtr<FJsonObject> Def;
		TArray<FVector> Ronde;
		int32 I = 0;
		float Attente = 0.f, Attention = 0.f, Cherche = 0.f;
		bool bEnquete = false, bRetour = false, bParle = false;
		FVector Depart = FVector::ZeroVector;
	};

	struct FObjInfiltrer : FVCObjectif
	{
		TArray<FGarde> Gardes;
		TSet<int32> Faites;           // diversions déjà employées
		bool bBas = false, bAvant = false, bCache = false, bMesh = false, bDit = false, bDitAccroupi = false;
		float Bas = 0.f, Pire = 0.f, Rythme = 0.f;
		int32 EtapeEssai = 0;
		float TEssai = 0.f, Vitesse = 0.f;

		// ------------------------------------------------ le joueur
		FVector Pieds(FVCJeu& J) const
		{
			const ACharacter* C = J.Joueur();
			return C ? C->GetActorLocation() - FVector(0, 0, C->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()) : J.PosJoueur();
		}

		void Accroupir(FVCJeu& J, float Dt)
		{
			ACharacter* C = J.Joueur();
			UVCInteractionSousSysteme* In = J.Interactions();
			if (!C || !In) { return; }
			Bas = FMath::FInterpConstantTo(Bas, bBas ? 1.f : 0.f, Dt, 3.5f);
			if (bBas && !bMesh && !In->Occupee()) { bMesh = In->GesteDebut(UVCGesteAnim::StaticClass()) != nullptr; }
			if (bBas && !bDitAccroupi) { bDitAccroupi = true; UE_LOG(LogTemp, Log, TEXT("VCHistoire : accroupi, mannequin %s"), bMesh ? TEXT("pris") : (In->Occupee() ? TEXT("occupé") : TEXT("refusé"))); }
			if (bMesh)
			{
				// GesteDebut rend le même mannequin caché à chaque fois : on le retrouve par son nom
				TInlineComponentArray<USkeletalMeshComponent*> Cs(C);
				for (USkeletalMeshComponent* M : Cs)
				{
					if (M->GetFName() != FName(TEXT("VC_MeshInteraction"))) { continue; }
					if (UVCGesteAnim* G = Cast<UVCGesteAnim>(M->GetAnimInstance()))
					{
						G->Reporter(C->GetMesh(), 1.f);
						G->G.Descente = 36.f * Bas;
						G->G.Penche = 24.f * Bas;
						G->Avancer(Dt);
					}
				}
				if (!bBas && Bas <= 0.02f) { In->GesteFin(); bMesh = false; }
			}
			// accroupi : on ne court plus
			if (bBas)
			{
				UCharacterMovementComponent* Mv = C->GetCharacterMovement();
				const FVector V = Mv->Velocity;
				const FVector H(V.X, V.Y, 0);
				if (H.Size() > 120.f) { const FVector N = H.GetSafeNormal() * 120.f; Mv->Velocity = FVector(N.X, N.Y, V.Z); }
			}
		}

		// ------------------------------------------------ les gardes
		void Ronder(FVCJeu& J, FGarde& G, FVCActeur& A, float Dt)
		{
			const float V = VCCle::N(G.Def, TEXT("vitesse"), 80.f);
			if (G.Attention > 0.3f && !G.bEnquete)
			{
				// il a un doute : il s'arrête et regarde
				if (!A.bArrive) { J.Halte(G.Id); G.Attente = FMath::Max(G.Attente, 1.5f); }
				J.Tourner(G.Id, TEXT("joueur"));
				J.Regarder(G.Id, TEXT("joueur"));
				return;
			}
			if (G.bEnquete)
			{
				if (!A.bArrive) { return; }
				G.Cherche -= Dt;
				if (G.Cherche <= 0.f) { G.bEnquete = false; G.bRetour = true; J.Marcher(G.Id, { G.Depart }, V); }
				else if (G.Cherche < 2.5f) { A.CapVoulu += 70.f * Dt * (FMath::Fmod(G.Cherche, 2.f) > 1.f ? 1.f : -1.f); }
				return;
			}
			J.Regarder(G.Id, FString());
			if (G.bRetour) { if (!A.bArrive) { return; } G.bRetour = false; }
			if (G.Ronde.Num() < 2) { return; }
			if (!A.bArrive) { return; }
			if (G.Attente > 0.f) { G.Attente -= Dt; return; }
			// arrivé au point I : pause éventuelle, puis le suivant
			if (Dist2D(A.P, G.Ronde[G.I]) < 60.f)
			{
				const int32 Arrive = G.I;
				G.I = (G.I + 1) % G.Ronde.Num();
				for (const TSharedPtr<FJsonValue>& X : VCCle::A(G.Def, TEXT("pauses")))
				{
					const TSharedPtr<FJsonObject> P = X->AsObject();
					if (int32(VCCle::N(P, TEXT("i"), -1.f)) != Arrive) { continue; }
					G.Attente = VCCle::N(P, TEXT("duree"), 3.f);
					if (P->HasField(TEXT("cap"))) { A.CapVoulu = VCCle::N(P, TEXT("cap"), 0.f); }
					const FString An = VCCle::S(P, TEXT("anim"));
					if (!An.IsEmpty()) { J.Geste(G.Id, An, G.Attente); }
					const FString Dit = VCCle::S(P, TEXT("dit"));
					if (!Dit.IsEmpty() && Dist(J, A.P) < 900.f) { J.Dire(G.Id, Dit, 3.f, VCCle::S(P, TEXT("voix"))); }
					return;
				}
			}
			J.Marcher(G.Id, { G.Ronde[G.I] }, V);
		}

		static float Dist2D(const FVector& A, const FVector& B) { return FVector::Dist2D(A, B); }

		/** Ce garde voit-il quelqu'un debout ou accroupi en P (pieds) ? Rend la vitesse de montée de la jauge. */
		float Vue(FVCJeu& J, const FGarde& G, const FVCActeur& A, const FVector& P, bool bAccroupi) const
		{
			const FVector Oeil = A.P + FVector(0, 0, 158);
			const FVector Tete = P + FVector(0, 0, bAccroupi ? 105.f : 165.f), Buste = P + FVector(0, 0, bAccroupi ? 70.f : 115.f);
			const float D = Dist2D(Oeil, P);
			const float Portee = VCCle::N(G.Def, TEXT("portee"), 900.f), Champ = VCCle::N(G.Def, TEXT("champ"), 100.f);
			if (D > Portee || FMath::Abs(P.Z - A.P.Z) > 220.f) { return 0.f; }
			const float Angle = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct((P - A.P).GetSafeNormal2D(), FRotator(0, A.Cap, 0).Vector()), -1.f, 1.f)));
			if (Angle > Champ / 2.f && !(D < 110.f && Angle < 110.f)) { return 0.f; }
			if (!J.Voit(Oeil, Tete) && !J.Voit(Oeil, Buste)) { return 0.f; }
			float R = 0.3f + 1.5f * FMath::Square(1.f - D / Portee);
			if (bAccroupi) { R *= 0.55f; }
			return R;
		}

		float Bruit() const
		{
			if (Vitesse < 25.f) { return 0.f; }
			if (bBas) { return Vitesse < 130.f ? 0.f : 180.f; }
			return Vitesse < 200.f ? 380.f : 950.f;
		}

		virtual void Entrer(FVCJeu& J) override
		{
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("gardes")))
			{
				FGarde G;
				G.Def = V->AsObject();
				G.Id = VCCle::S(G.Def, TEXT("qui"));
				G.Ronde = J.Chemin(G.Def, TEXT("ronde"));
				Gardes.Add(G);
			}
			bBas = VCCle::B(Cfg, TEXT("accroupi"), false);
			J.Notifier(J.Accorder(VCCle::S(Cfg, TEXT("consigne"), TEXT("C ou Ctrl (manette : B) : s'accroupir. Marchez : courir s'entend."))));
		}

		virtual void Tick(FVCJeu& J, float Dt) override
		{
			ACharacter* C = J.Joueur();
			if (!C) { return; }
			Vitesse = C->GetVelocity().Size2D();
			bool bTouche = false;
			for (const TCHAR* T : TOUCHES_BAS) { bTouche |= J.ToucheAppuyee(FName(T)); }
			if (bTouche && !bAvant) { bBas = !bBas; }
			bAvant = bTouche;
			Accroupir(J, Dt);
			const FVector P = Pieds(J);
			bCache = false;
			bool bPresDeCachette = false;
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("cachettes")))
			{
				const TSharedPtr<FJsonObject> K = V->AsObject();
				FVector Q;
				if (J.PointDe(TEXT("a"), K, Q) && Dist2D(P, Q) < VCCle::N(K, TEXT("rayon"), 90.f) && FMath::Abs(P.Z - Q.Z) < 150.f) { bPresDeCachette = true; }
			}
			bCache = bPresDeCachette && bBas && Vitesse < 25.f;

			Pire = 0.f;
			bool bEntendu = false;
			FVector Cote = FVector::ZeroVector;
			for (FGarde& G : Gardes)
			{
				FVCActeur* A = J.Acteur(G.Id);
				if (!A) { continue; }
				Ronder(J, G, *A, Dt);
				float Monte = bCache ? 0.f : Vue(J, G, *A, P, bBas);
				const float R = Bruit() * VCCle::N(G.Def, TEXT("ouie"), 1.f);
				const FVector Oreille = A->P + FVector(0, 0, 150);
				float D = Dist2D(A->P, P);
				if (R > 0.f && FMath::Abs(P.Z - A->P.Z) < 300.f)
				{
					const bool bDegage = J.Voit(Oreille, P + FVector(0, 0, 90));
					if (D < R * (bDegage ? 1.f : 0.55f))
					{
						bEntendu = true;
						Monte += 0.35f;
						// il va voir, si rien ne le sépare du bruit (jamais à travers un mur)
						if (!G.bEnquete && G.Attention > 0.2f && G.Attention < 0.75f && bDegage && G.Ronde.Num() > 1 && Monte < 0.4f)
						{
							Enqueter(J, G, *A, { A->P + (P - A->P) * 0.6f }, 4.f);
						}
						J.Regarder(G.Id, TEXT("joueur"));
					}
				}
				G.Attention = FMath::Clamp(G.Attention + (Monte > 0.f ? Monte : -0.22f) * Dt, 0.f, 1.f);
				if (G.Attention > 0.3f && !G.bParle)
				{
					G.bParle = true;
					const FString Doute = VCCle::S(G.Def, TEXT("doute"));
					if (!Doute.IsEmpty()) { J.Dire(G.Id, Doute, 2.2f, VCCle::S(G.Def, TEXT("doute_voix"))); }
				}
				if (G.Attention < 0.05f) { G.bParle = false; }
				if (G.Attention > Pire) { Pire = G.Attention; Cote = A->P - P; }
				if (G.Attention >= 1.f)
				{
					UE_LOG(LogTemp, Display, TEXT("VCHistoire : repéré par %s ; joueur %s, %.0f cm/s ; garde %s cap %.0f ; point d'essai %d"),
						*G.Id, *P.ToCompactString(), Vitesse, *A->P.ToCompactString(), A->Cap, EtapeEssai);
					const FString T = VCCle::S(G.Def, TEXT("pris"));
					if (!T.IsEmpty()) { J.Dire(G.Id, T, 3.5f, VCCle::S(G.Def, TEXT("pris_voix"))); }
					J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("On vous raccompagne poliment à la porte."))));
					return;
				}
			}

			// la jauge dit d'où vient le danger
			FString Nom = bCache ? TEXT("Caché") : (bBas ? TEXT("Accroupi") : TEXT("Discrétion"));
			if (Pire > 0.05f && !Cote.IsNearlyZero())
			{
				const APlayerController* PC = J.Controleur();
				const float Rel = FRotator::NormalizeAxis(Cote.Rotation().Yaw - (PC ? PC->GetControlRotation().Yaw : 0.f));
				const FString Sens = FMath::Abs(Rel) < 45.f ? TEXT("devant") : (FMath::Abs(Rel) > 135.f ? TEXT("derrière") : (Rel > 0.f ? TEXT("à droite") : TEXT("à gauche")));
				Nom = (Pire > 0.6f ? TEXT("Attention, ") : TEXT("Un doute, ")) + Sens;
			}
			else if (bEntendu) { Nom = TEXT("On vous entend"); }
			J.Jauge(Pire, J.Accorder(Nom));

			FVector But;
			if (J.PointDe(TEXT("but"), Cfg, But) && Dist2D(P, But) < VCCle::N(Cfg, TEXT("rayon"), 120.f) && FMath::Abs(P.Z - But.Z) < 120.f && Pire < 0.6f) { J.Reussir(); }
		}

		void Enqueter(FVCJeu& J, FGarde& G, FVCActeur& A, const TArray<FVector>& Chemin, float Duree)
		{
			if (!G.bEnquete && !G.bRetour) { G.Depart = A.P; }
			G.bEnquete = true;
			G.Cherche = Duree;
			J.Marcher(G.Id, Chemin, VCCle::N(G.Def, TEXT("vitesse"), 80.f) * 1.15f);
		}

		// ------------------------------------------------ diversions
		int32 Diversion(FVCJeu& J) const
		{
			const TArray<TSharedPtr<FJsonValue>> L = VCCle::A(Cfg, TEXT("diversions"));
			for (int32 i = 0; i < L.Num(); ++i)
			{
				FVector Q;
				if (!Faites.Contains(i) && J.PointDe(TEXT("a"), L[i]->AsObject(), Q) && Dist2D(Pieds(J), Q) < 190.f && FMath::Abs(Pieds(J).Z - Q.Z) < 160.f) { return i; }
			}
			return INDEX_NONE;
		}
		virtual bool Touche(FVCJeu& J) override
		{
			const int32 i = Diversion(J);
			if (i == INDEX_NONE) { return false; }
			const TSharedPtr<FJsonObject> D = VCCle::A(Cfg, TEXT("diversions"))[i]->AsObject();
			Faites.Add(i);
			const FString Son = VCCle::S(D, TEXT("son"));
			if (!Son.IsEmpty()) { TSharedPtr<FJsonObject> A = MakeShared<FJsonObject>(); A->SetStringField(TEXT("son"), Son); A->SetStringField(TEXT("a"), TEXT("joueur")); J.Action(A); }
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(D, TEXT("actions"))) { J.Action(V->AsObject()); }
			for (FGarde& G : Gardes)
			{
				if (G.Id != VCCle::S(D, TEXT("garde"))) { continue; }
				if (FVCActeur* A = J.Acteur(G.Id))
				{
					Enqueter(J, G, *A, J.Chemin(D, TEXT("va")), VCCle::N(D, TEXT("duree"), 8.f));
					const FString Dit = VCCle::S(D, TEXT("dit"));
					if (!Dit.IsEmpty()) { J.Dire(G.Id, Dit, 3.f, VCCle::S(D, TEXT("voix"))); }
				}
			}
			return true;
		}
		virtual FString Invite(FVCJeu& J) override
		{
			const int32 i = Diversion(J);
			return i != INDEX_NONE ? J.Accorder(VCCle::S(VCCle::A(Cfg, TEXT("diversions"))[i]->AsObject(), TEXT("invite"), TEXT("F  Faire diversion"))) : FString();
		}
		virtual bool Cible(FVCJeu& J, FVector& P) override { return J.PointDe(TEXT("but"), Cfg, P); }
		virtual FString Detail(FVCJeu& J) override
		{
			if (bCache) { return TEXT("caché : on ne peut pas vous voir"); }
			const float R = Bruit();
			return R <= 0.f ? (bBas ? TEXT("accroupi, silencieux") : TEXT("immobile")) : (R < 250.f ? TEXT("pas feutrés") : (R < 500.f ? TEXT("vos pas s'entendent") : TEXT("vous faites du bruit !")));
		}
		virtual void Sortir(FVCJeu& J) override
		{
			J.Jauge(-1.f);
			if (bMesh) { if (UVCInteractionSousSysteme* In = J.Interactions()) { In->GesteFin(); } bMesh = false; }
			for (FGarde& G : Gardes) { J.Halte(G.Id); J.Regarder(G.Id, FString()); }
		}

		// ------------------------------------------------ essai scripté
		/** Aller de Ici à La est-il sûr ? Les rondes sont rejouées en avance pendant le trajet (et l'arrêt qui le suit). */
		bool Sur(FVCJeu& J, const FVector& Ici, const FVector& La, float Marge)
		{
			const float Trajet = Dist2D(Ici, La) / 105.f;
			for (const FGarde& G : Gardes)
			{
				const FVCActeur* A = J.Acteur(G.Id);
				if (!A) { continue; }
				FVCActeur Essai_ = *A;
				const float V = FMath::Max(1.f, VCCle::N(G.Def, TEXT("vitesse"), 80.f));
				int32 I = G.I;
				float Attente = G.Attente;
				for (float T = 0.f; T <= Trajet + 1.f; T += 0.25f)
				{
					const FVector P = FMath::Lerp(Ici, La, Trajet > 0.f ? FMath::Min(1.f, T / Trajet) : 1.f);
					if (Vue(J, G, Essai_, P, true) > 0.f
						|| (FMath::Abs(P.Z - Essai_.P.Z) < 220.f && Dist2D(Essai_.P, P) < Marge && J.Voit(Essai_.P + FVector(0, 0, 150), P + FVector(0, 0, 90)))) { return false; }
					if (G.Ronde.Num() < 2) { continue; }
					if (Attente > 0.f) { Attente -= 0.25f; continue; }
					// en marche vers le point visé : celui d'avant I quand la marche est déjà lancée
					const int32 Vers = I % G.Ronde.Num();
					const FVector D = G.Ronde[Vers] - Essai_.P;
					const float L = D.Size2D();
					if (L <= V * 0.25f + 1.f)
					{
						Essai_.P = G.Ronde[Vers];
						I = (Vers + 1) % G.Ronde.Num();
						for (const TSharedPtr<FJsonValue>& X : VCCle::A(G.Def, TEXT("pauses")))
						{
							const TSharedPtr<FJsonObject> Pa = X->AsObject();
							if (int32(VCCle::N(Pa, TEXT("i"), -1.f)) != Vers) { continue; }
							Attente = VCCle::N(Pa, TEXT("duree"), 3.f);
							if (Pa->HasField(TEXT("cap"))) { Essai_.Cap = VCCle::N(Pa, TEXT("cap"), 0.f); }
							break;
						}
					}
					else
					{
						Essai_.P += D * (V * 0.25f / L);
						Essai_.Cap = D.Rotation().Yaw;
					}
				}
			}
			return true;
		}
		/** « essai » : [{a, debout, court, attendre, guette, diversion}]. « guette » : attendre que la voie soit libre. */
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			const TArray<TSharedPtr<FJsonValue>> L = VCCle::A(Cfg, TEXT("essai"));
			if (J.EssaiRate())
			{
				// se montrer : debout, droit sur le premier garde
				bBas = false;
				if (Gardes.Num()) { if (const FVCActeur* A = J.Acteur(Gardes[0].Id)) { if (Dist(J, A->P) > 160.f) { J.EssaiAller(L.Num() && EtapeEssai == 0 ? Premier(J, L) : A->P, Dt, 100.f); if (Dist(J, Premier(J, L)) < 130.f) { EtapeEssai = 1; } } } }
				return;
			}
			if (!L.IsValidIndex(EtapeEssai))
			{
				FVector But;
				if (J.PointDe(TEXT("but"), Cfg, But)) { J.EssaiAller(But, Dt, 40.f); }
				return;
			}
			const TSharedPtr<FJsonObject> E = L[EtapeEssai]->AsObject();
			FVector Q;
			if (!J.PointDe(TEXT("a"), E, Q)) { ++EtapeEssai; return; }
			bBas = !VCCle::B(E, TEXT("debout"));
			TEssai += Dt;
			if (VCCle::B(E, TEXT("guette")) && !bParti)
			{
				if (!Sur(J, Pieds(J), Q, 170.f) && TEssai < 60.f) { return; }
				bParti = true;
				J.EssaiPhoto(FString::Printf(TEXT("infiltrer_%02d"), EtapeEssai));
			}
			if (!J.EssaiAller(Q, Dt, 55.f, VCCle::B(E, TEXT("court")))) { return; }
			if (E->HasField(TEXT("diversion")) && !bDit) { Touche(J); bDit = true; }
			Pause += Dt;
			if (Pause < VCCle::N(E, TEXT("attendre"), 0.f)) { return; }
			Pause = TEssai = 0.f;
			bParti = bDit = false;
			++EtapeEssai;
		}
		bool bParti = false;
		float Pause = 0.f;
		FVector Premier(FVCJeu& J, const TArray<TSharedPtr<FJsonValue>>& L) const
		{
			FVector Q = FVector::ZeroVector;
			if (L.Num()) { J.PointDe(TEXT("a"), L[0]->AsObject(), Q); }
			return Q;
		}
	};
	VC_OBJECTIF("infiltrer", FObjInfiltrer, "gardes but", "rayon cachettes diversions echec echec_texte consigne accroupi essai")
}
