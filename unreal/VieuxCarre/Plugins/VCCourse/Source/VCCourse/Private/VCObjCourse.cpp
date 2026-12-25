// course : prendre le volant, suivre des points de passage dans les rues, au besoin contre un adversaire ; arrivée, échec (temps, caisse détruite),
// passants et circulation jamais traversés. Étape d'histoire inscrite dans VCHistoires (docs/UNREAL.md, « Conduite et course »).
//
// Essai scripté (-VCHistoireEssai) : un pilote suit « pilote ». -VCCourseVise=pieton|auto : au lieu de suivre la route, il fonce pendant vingt
// secondes sur le passant ou le véhicule le plus proche (contrôle : on ne les traverse pas). Le journal du jeu donne le plus petit écart mesuré.
#include "VCObjectif.h"
#include "VCJeu.h"
#include "VCObstacles.h"
#include "VCVehicule.h"
#include "VCFouleSousSysteme.h"

#include "CollisionQueryParams.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCCourse, Log, All);

namespace
{
	FVector2D Plat(const FVector& V) { return FVector2D(V.X, V.Y); }

	/** Ligne brisée parcourue en abscisse (cm). */
	struct FLigne
	{
		TArray<FVector> Pts;
		TArray<float> S;
		void Poser(const TArray<FVector>& P)
		{
			Pts = P;
			S.Reset();
			float L = 0.f;
			for (int32 i = 0; i < Pts.Num(); ++i) { if (i) { L += float(FVector::Dist2D(Pts[i - 1], Pts[i])); } S.Add(L); }
		}
		float Long() const { return S.Num() ? S.Last() : 0.f; }
		FVector2D Point(float X) const
		{
			if (Pts.Num() < 2) { return Pts.Num() ? Plat(Pts[0]) : FVector2D::ZeroVector; }
			int32 i = 0;
			while (i < Pts.Num() - 2 && S[i + 1] < X) { ++i; }
			const float T = (X - S[i]) / FMath::Max(1.f, S[i + 1] - S[i]);
			return FMath::Lerp(Plat(Pts[i]), Plat(Pts[i + 1]), double(FMath::Clamp(T, 0.f, 1.f)));
		}
		FVector2D Sens(float X) const
		{
			const FVector2D D = (Point(FMath::Min(X + 150.f, Long())) - Point(FMath::Max(0.f, FMath::Min(X, Long() - 150.f) - 50.f))).GetSafeNormal();
			return D.IsNearlyZero() ? FVector2D(1.0, 0.0) : D;
		}
		float Cap(float X) const { const FVector2D D = Sens(X); return float(FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X))); }
		/** Abscisse du point le plus proche, cherché de X - arriere à X + avant. */
		float Projeter(const FVector2D& P, float X, float Arriere, float Devant) const
		{
			float Meilleur = X;
			double D2 = 1e18;
			for (int32 i = 0; i + 1 < Pts.Num(); ++i)
			{
				if (S[i + 1] < X - Arriere || S[i] > X + Devant) { continue; }
				const FVector2D A = Plat(Pts[i]), B = Plat(Pts[i + 1]), C = FMath::ClosestPointOnSegment2D(P, A, B);
				const double D = FVector2D::DistSquared(P, C);
				if (D < D2) { D2 = D; Meilleur = S[i] + float(FVector2D::Distance(A, C)); }
			}
			return FMath::Clamp(Meilleur, X - Arriere, X + Devant);
		}
		/** Changement de cap à venir (degrés) entre X et X + Avance. */
		float Courbe(float X, float Avance) const
		{
			float Pire = 0.f;
			const float C0 = Cap(X);
			for (float D = 250.f; D <= Avance; D += 250.f) { Pire = FMath::Max(Pire, FMath::Abs(FMath::FindDeltaAngleDegrees(C0, Cap(X + D)))); }
			return Pire;
		}
	};

	TArray<FVector> Points(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle)
	{
		TArray<FVector> R;
		for (const TSharedPtr<FJsonValue>& V : VCCle::A(O, Cle))
		{
			const TArray<TSharedPtr<FJsonValue>>& P = V->AsArray();
			if (P.Num() >= 2) { R.Emplace(P[0]->AsNumber(), P[1]->AsNumber(), P.Num() > 2 ? P[2]->AsNumber() : 16.0); }
		}
		return R;
	}

	struct FObjCourse : FVCObjectif
	{
		FVCVehicule Moi, Rival;
		FVCObstacles Obs;
		FLigne Pilote, Chemin;
		TArray<FVector> Route;
		TArray<float> SRoute;
		TArray<FVCDisque> Autour;
		FVCCommandes Cmd;
		TWeakObjectPtr<AActor> Balise;

		int32 I = 0, NPieton = 0, NAuto = 0, NDecor = 0, NChocLignes = 0, NPietonLignes = 0, NBanc = 0, NBanc2 = 0, NPhoto = 0;
		float T = 0.f, SMoi = 0.f, SRival = 0.f, RLat = 0.f, RV = 0.f, Degats = 0.f, Avance = 0.f;
		float TChoc = 0.f, TPieton = 0.f, TBanc = 6.f, TArrivee = -1.f, TRivalArrive = -1.f, TPerdu = 0.f, TBloque = 0.f, TDegage = 0.f, TPhoto = 6.f;
		float Trauma = 0.f, OeilCap = 0.f, OeilZ = 0.f, Ecart = 1e9f, EcartMin = 1e9f;
		bool bRivalDevant = false, bFini = false, bArriere = false, bEssai = false, bR = false, bH = false, bPhotoRival = false;
		// essai
		float ERecul = 0.f, EBloque = 0.f, ELat = 0.f;
		FVector2D EOu = FVector2D::ZeroVector;
		int32 ECoince = 0;
		FString Vise;

		float N(const TCHAR* K, float D) const { return VCCle::N(Cfg, K, D); }

		virtual void Entrer(FVCJeu& J) override
		{
			UWorld* W = J.Monde();
			Route = Points(Cfg, TEXT("route"));
			const TArray<TSharedPtr<FJsonValue>> D = VCCle::A(Cfg, TEXT("depart"));
			if (!W || D.Num() < 4 || !Route.Num()) { J.Reussir(); return; }
			const FVector Depart(D[0]->AsNumber(), D[1]->AsNumber(), D[2]->AsNumber());
			TArray<FVector> P = Points(Cfg, TEXT("pilote"));
			if (!P.Num()) { P = Route; }
			if (!P.Num() || FVector::Dist2D(P[0], Depart) > 100.0) { P.Insert(Depart, 0); }
			Pilote.Poser(P);
			float S = 0.f;
			for (const FVector& R : Route) { S = Pilote.Projeter(Plat(R), S, 0.f, 1e7f); SRoute.Add(S); }
			if (!Moi.Creer(W, VCCle::Obj(Cfg, TEXT("vehicule")), TEXT("/Game/Ville/Modules/SM_car_van"), Depart, D[3]->AsNumber(), true)) { J.Reussir(); return; }
			if (const TSharedPtr<FJsonObject> Rv = VCCle::Obj(Cfg, TEXT("rival")))
			{
				TArray<FVector> C = Points(Rv, TEXT("chemin"));
				const TArray<TSharedPtr<FJsonValue>> Dr = VCCle::A(Rv, TEXT("depart"));
				if (Dr.Num() >= 4 && C.Num())
				{
					const FVector Q(Dr[0]->AsNumber(), Dr[1]->AsNumber(), Dr[2]->AsNumber());
					if (Rival.Creer(W, VCCle::Obj(Rv, TEXT("vehicule")), TEXT("/Game/Ville/Modules/SM_car_van"), Q, Dr[3]->AsNumber(), false))
					{
						if (FVector::Dist2D(C[0], Q) > 100.0) { C.Insert(Q, 0); }
						Chemin.Poser(C);
						SRival = Chemin.Projeter(Plat(Q), 0.f, 0.f, 3000.f);
						const FVector2D Sens = Chemin.Sens(SRival);
						RLat = float((Plat(Q) - Chemin.Point(SRival)) | FVector2D(-Sens.Y, Sens.X));
					}
				}
			}
			FParse::Value(FCommandLine::Get(), TEXT("VCCourseVise="), Vise);

			J.Figer(true);
			if (ACharacter* C = J.Joueur()) { C->SetActorHiddenInGame(true); C->SetActorEnableCollision(false); C->GetCharacterMovement()->DisableMovement(); }
			OeilCap = Moi.Cap();
			OeilZ = float(Moi.Position().Z);
			// la rue du parcours est vidée de sa circulation ; les rues qui la croisent roulent encore
			Obs.Recenser(W, 10.f);
			Degager(J, true);

			AActor* B = W->SpawnActor<AActor>();
			if (B)
			{
				UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(B, NAME_None, RF_Transient);
				C->SetMobility(EComponentMobility::Movable);
				B->SetRootComponent(C);
				C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder")));
				if (UMaterialInterface* M = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Ville/Materiaux/MI_AmbNeon.MI_AmbNeon"), nullptr, LOAD_NoWarn | LOAD_Quiet)) { C->SetMaterial(0, M); }
				C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				C->SetCastShadow(false);
				C->RegisterComponent();
				B->SetActorScale3D(FVector(0.09, 0.09, 4.5));
				B->SetActorHiddenInGame(true);
				Balise = B;
			}
			Camera(J, 0.f);
			UE_LOG(LogVCCourse, Log, TEXT("départ : parcours de %.0f m, %d points de passage%s, %d véhicules de la circulation retirés"), Pilote.Long() / 100.f, Route.Num(), Rival.Existe() ? TEXT(", un adversaire") : TEXT(""), Obs.NbCaches());
		}

		virtual void Sortir(FVCJeu& J) override
		{
			UE_LOG(LogVCCourse, Display, TEXT("fin : %.0f s, %.0f m sur %.0f, caisse abîmée à %.0f %%, heurts : %d décor, %d véhicule, %d passant ; plus petit écart mesuré avec un passant ou un véhicule : %.0f cm"),
				T, SMoi / 100.f, Pilote.Long() / 100.f, Degats, NDecor, NAuto, NPieton, EcartMin < 1e8f ? EcartMin : -1.f);
			J.Figer(false);
			const FVector P = Moi.Position();
			const float Cap = Moi.Cap();
			if (ACharacter* C = J.Joueur())
			{
				C->SetActorHiddenInGame(false);
				C->SetActorEnableCollision(true);
				C->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
				if (Moi.Existe())
				{
					// on descend côté conducteur
					FVector Q = P - FRotator(0.f, Cap, 0.f).RotateVector(FVector(0, 1, 0)) * (Moi.DemiLargeur() + 85.0);
					J.Sol(Q);
					C->TeleportTo(Q + FVector(0, 0, 100), FRotator(0.f, Cap, 0.f), false, false);
					if (APlayerController* PC = J.Controleur()) { PC->SetControlRotation(FRotator(-8.f, Cap, 0.f)); }
				}
			}
			J.CameraRendre(0.f);
			J.Lumiere(FVector::ZeroVector, 0.f);
			Moi.Detruire();
			Rival.Detruire();
			Obs.Rendre();
			if (Balise.IsValid()) { Balise->Destroy(); }
		}

		void Degager(FVCJeu& J, bool bTout)
		{
			const float Couloir = N(TEXT("corridor"), 520.f);
			FVector Oeil = Moi.Position();
			FRotator Vue(0.f, Moi.Cap(), 0.f);
			if (APlayerController* PC = J.Controleur()) { if (!bTout) { PC->GetPlayerViewPoint(Oeil, Vue); } }
			Obs.Degager(Pilote.Pts, Couloir, Moi.Position(), Oeil, Vue.Vector(), bTout);
			if (Chemin.Pts.Num()) { Obs.Degager(Chemin.Pts, Couloir, Moi.Position(), Oeil, Vue.Vector(), bTout); }
		}

		FCollisionQueryParams Ignore(FVCJeu& J) const
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(VCCourse), false);
			if (ACharacter* C = J.Joueur()) { Q.AddIgnoredActor(C); }
			Obs.Ignorer(Q);
			return Q;
		}

		void Actions(FVCJeu& J, const TCHAR* Cle, int32& Rang)
		{
			const TArray<TSharedPtr<FJsonValue>> L = VCCle::A(Cfg, Cle);
			if (L.Num() && Rang < L.Num()) { J.Action(L[Rang++]->AsObject()); }
		}

		void LireCommandes(FVCJeu& J)
		{
			APlayerController* PC = J.Controleur();
			if (!PC) { return; }
			auto K = [PC](std::initializer_list<FKey> L) { for (const FKey& X : L) { if (PC->IsInputKeyDown(X)) { return 1.f; } } return 0.f; };
			Cmd.Gaz = FMath::Max(K({ EKeys::Z, EKeys::W, EKeys::Up }), PC->GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis))
				- FMath::Max(K({ EKeys::S, EKeys::Down }), PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis));
			Cmd.Volant = K({ EKeys::D, EKeys::Right }) - K({ EKeys::Q, EKeys::A, EKeys::Left });
			const float Gx = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
			if (FMath::Abs(Gx) > 0.15f) { Cmd.Volant = Gx; }
			Cmd.bFrein = PC->IsInputKeyDown(EKeys::SpaceBar) || PC->IsInputKeyDown(EKeys::Gamepad_RightShoulder);
			bArriere = K({ EKeys::C, EKeys::Gamepad_RightThumbstick }) > 0.f;
			const bool bKlaxon = K({ EKeys::H, EKeys::Gamepad_LeftThumbstick }) > 0.f;
			if (bKlaxon && !bH) { J.SonA(TEXT("/Game/Sons/klaxon_lointain_0"), FString(), 1.2f, 0.f); }
			bH = bKlaxon;
			const bool bRemet = K({ EKeys::R, EKeys::Gamepad_FaceButton_Top }) > 0.f;
			if (bRemet && !bR && T > 3.f) { Remettre(J); }
			bR = bRemet;
		}

		/** Remet la voiture sur le parcours, un peu en arrière, à l'arrêt, à un endroit libre. */
		void Remettre(FVCJeu& J)
		{
			const FCollisionQueryParams Q = Ignore(J);
			float S = FMath::Max(0.f, SMoi - 200.f);
			for (int32 k = 0; k < 30; ++k, S = FMath::Max(0.f, S - 150.f))
			{
				const FVector2D P = Pilote.Point(S);
				bool bLibre = !Moi.Encombre(P, Pilote.Cap(S), Q);
				for (const FVCDisque& O : Autour) { bLibre &= FVector2D::Distance(O.P, P) > Moi.DemiLongueur() + O.R; }
				if (bLibre || S <= 0.f) { break; }
			}
			const FVector2D P = Pilote.Point(S);
			Moi.Placer(FVector(P.X, P.Y, Moi.Position().Z + 20.0), Pilote.Cap(S));
			OeilCap = Moi.Cap();
			SMoi = S;
			ECoince = 0;
			UE_LOG(LogVCCourse, Log, TEXT("voiture remise sur le parcours à %.0f m"), S / 100.f);
		}

		/** Distance jusqu'au premier obstacle le long de la ligne, à Lat cm sur le côté (1e9 : rien avant Portee). */
		float Libre(FVCJeu& J, const FLigne& L, float S, float Lat, float Portee, const FVCVehicule& V, const TArray<FVCDisque>& D, const FCollisionQueryParams& Q, bool bDecor) const
		{
			for (float X = 60.f; X <= Portee; X += 90.f)
			{
				const FVector2D Sens = L.Sens(S + X);
				const FVector2D P = L.Point(S + X) + FVector2D(-Sens.Y, Sens.X) * Lat;
				for (const FVCDisque& O : D)
				{
					if (O.A.IsValid() && FVector2D::Distance(O.P, P) < V.DemiLargeur() + O.R + 25.f && ((O.P - Plat(V.Position())) | Sens) > 0.0) { return X; }
				}
				if (bDecor && int32(X / 90.f) % 3 == 0 && V.Encombre(P, L.Cap(S + X), Q)) { return X; }
			}
			return 1e9f;
		}

		/** Le côté par où passer : celui où l'on est d'abord, puis le milieu, puis de plus en plus loin. */
		float Contourner(FVCJeu& J, const FLigne& L, float S, float Actuel, float Portee, const FVCVehicule& V, const TArray<FVCDisque>& D, const FCollisionQueryParams& Q, float& Dist) const
		{
			float Meilleur = Actuel, DMax = -1.f;
			for (const float Lat : { 0.f, Actuel, -140.f, 140.f, -260.f, 260.f, -380.f, 380.f })
			{
				const float Dl = Libre(J, L, S, Lat, Portee, V, D, Q, Lat != 0.f);
				if (Dl > 1e8f) { Dist = Dl; return Lat; }
				if (Dl > DMax) { DMax = Dl; Meilleur = Lat; }
			}
			Dist = DMax;
			return Meilleur;
		}

		void TickRival(FVCJeu& J, float Dt, const FCollisionQueryParams& Q)
		{
			const TSharedPtr<FJsonObject> Rv = VCCle::Obj(Cfg, TEXT("rival"));
			if (!Rival.Existe() || !Rv) { return; }
			const bool bParti = T > 3.f + VCCle::N(Rv, TEXT("retard"), 0.6f) && TRivalArrive < 0.f;
			float Voulu = 0.f, Lat = RLat;
			if (bParti)
			{
				TArray<FVCDisque> D;
				Obs.Relever(Rival.Position(), 2600.f, 0.f, D);
				Moi.Disques(D, FVCDisque::Conducteur);
				const float Portee = 350.f + RV * RV / 1800.f;
				float Dist = 1e9f;
				Lat = Contourner(J, Chemin, SRival, RLat, Portee, Rival, D, Q, Dist);
				// il lève le pied avant les virages et traîne quand il est loin devant : la course se joue jusqu'au bout
				const float Virage = FMath::Min(1.f, Chemin.Courbe(SRival, 1500.f) / 80.f);
				const float Elastique = FMath::GetMappedRangeValueClamped(FVector2f(-4500.f, 4500.f), FVector2f(1.28f, 0.7f), Ecart < 1e8f ? Ecart : 0.f);
				Voulu = VCCle::N(Rv, TEXT("vitesse"), 1200.f) * Elastique * (1.f - 0.55f * Virage);
				if (Dist < 1e8f) { Voulu = FMath::Min(Voulu, FMath::Sqrt(2.f * 800.f * FMath::Max(0.f, Dist - Rival.DemiLongueur() - 80.f))); }
			}
			RV = FMath::FInterpConstantTo(RV, Voulu, Dt, Voulu > RV ? 650.f : 1500.f);
			RLat = FMath::FInterpConstantTo(RLat, Lat, Dt, FMath::Min(300.f, 60.f + RV * 0.3f));
			const float S = FMath::Min(SRival + RV * Dt, Chemin.Long());
			const FVector2D Sens = Chemin.Sens(S), P = Chemin.Point(S) + FVector2D(-Sens.Y, Sens.X) * RLat;
			const FVector2D Devant = Chemin.Sens(S + 200.f);
			const float CapVise = float(FMath::RadiansToDegrees(FMath::Atan2(Devant.Y, Devant.X)));
			const float Cap = Rival.Cap() + FMath::Clamp(FMath::FindDeltaAngleDegrees(Rival.Cap(), CapVise), -150.f * Dt, 150.f * Dt);
			// il ne traverse personne : s'il entrait dans quelqu'un, il s'arrête net
			bool bDedans = false;
			if (RV > 1.f)
			{
				TArray<FVCDisque> D;
				Obs.Relever(Rival.Position(), 900.f, 0.f, D);
				Moi.Disques(D, FVCDisque::Conducteur);
				TArray<FVCDisque> Lui;
				Rival.Disques(Lui, FVCDisque::Conducteur);
				const FVector2D Delta = P - Plat(Rival.Position());
				for (const FVCDisque& A : Lui)
				{
					for (const FVCDisque& O : D)
					{
						const double Min = A.R + O.R, Apres = FVector2D::Distance(A.P + Delta, O.P);
						bDedans |= Apres < Min && Apres < FVector2D::Distance(A.P, O.P) - 0.5;
					}
				}
			}
			if (bDedans) { RV = 0.f; TBloque += Dt; }
			else
			{
				SRival = S;
				Rival.Imposer(Dt, P, Cap);
				TBloque = RV < 40.f && bParti ? TBloque + Dt : 0.f;
			}
			// coincé pour de bon : il déboîte plus largement
			if (TBloque > 6.f) { TBloque = 0.f; SRival = FMath::Min(SRival + 500.f, Chemin.Long()); const FVector2D Q2 = Chemin.Point(SRival); Rival.Placer(FVector(Q2.X, Q2.Y, Rival.Position().Z + 20.0), Chemin.Cap(SRival)); UE_LOG(LogVCCourse, Log, TEXT("adversaire bloqué : reposé 5 m plus loin")); }
			Rival.Poser(Dt, bParti ? 0.7f : 0.f, Q);
			if (bParti && SRival >= Chemin.Long() - 150.f) { TRivalArrive = 0.f; RV = 0.f; }
		}

		void Camera(FVCJeu& J, float Dt)
		{
			if (!Moi.Existe() || !J.Monde()) { return; }
			const FVector P = Moi.Position();
			const float Va = FMath::Clamp(FMath::Abs(Moi.Allure()) / FVCVehicule::VMax, 0.f, 1.f);
			const float CapCible = Moi.Cap() + (bArriere ? 180.f : 0.f) + Moi.Braquage() * 6.f * Va;
			OeilCap += FMath::FindDeltaAngleDegrees(OeilCap, CapCible) * (Dt > 0.f ? FMath::Min(1.f, Dt * (bArriere ? 14.f : 3.8f)) : 1.f);
			OeilZ = Dt > 0.f ? FMath::FInterpTo(OeilZ, float(P.Z), Dt, 6.f) : float(P.Z);
			const FVector Av = FRotator(0.f, OeilCap, 0.f).Vector();
			const FVector Base(P.X, P.Y, OeilZ);
			const FVector Voulu = Base - Av * (Moi.DemiLongueur() + 390.f + 110.f * Va) + FVector(0, 0, 285.f + 30.f * Va);
			const FVector Pied = Base + FVector(0, 0, 235);
			FHitResult H;
			const FCollisionQueryParams Q = Ignore(J);
			FVector Oeil = Voulu;
			if (J.Monde()->SweepSingleByObjectType(H, Pied, Voulu, FQuat::Identity, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionShape::MakeSphere(22.f), Q) && !H.bStartPenetrating)
			{
				Oeil = H.Location;
				if (FVector::Dist2D(Oeil, P) < Moi.DemiLongueur() + 120.f) { Oeil = Base - Av * (Moi.DemiLongueur() + 120.f) + FVector(0, 0, 320.f); }
			}
			// secousses : les coups (amortis), les bordures, et le grondement de la vitesse
			Trauma = FMath::Max(0.f, Trauma - Dt * 1.7f);
			const float Coup = FMath::Square(FMath::Min(1.f, Trauma + Moi.Secousse() * 0.45f));
			const float Gronde = FMath::Square(Va) * 1.3f;
			const FVector D = FRotator(0.f, OeilCap + 90.f, 0.f).Vector();
			const FVector Secousse = D * (FMath::PerlinNoise1D(T * 23.f) * (Coup * 34.f + Gronde)) + FVector(0, 0, FMath::PerlinNoise1D(T * 31.f + 7.f) * (Coup * 26.f + Gronde));
			const FVector But = Base + Av * (320.f + 220.f * Va) + FVector(0, 0, 105);
			J.Camera(Oeil + Secousse, But + Secousse * 1.6f, 74.f + 16.f * Va);
		}

		void Chocs(FVCJeu& J, const TArray<FVCChoc>& L)
		{
			for (const FVCChoc& C : L)
			{
				const float Force = FMath::Clamp((C.Vitesse - 100.f) / 1200.f, 0.f, 1.f);
				if (C.Genre == FVCChoc::Pieton)
				{
					if (TPieton > 0.f) { continue; }
					TPieton = 4.f;
					++NPieton;
					Degats += 6.f;
					Trauma = FMath::Max(Trauma, 0.5f);
					J.SonA(TEXT("/Game/Sons/caisses_posees_2"), FString(), 0.8f, 0.f);
					J.Notifier(TEXT("Un passant !"));
					Actions(J, TEXT("pieton"), NPietonLignes);
					J.EssaiPhoto(TEXT("course_passant"));
					continue;
				}
				if (TChoc > 0.f || C.Vitesse < 180.f) { continue; }
				TChoc = 0.8f;
				C.Genre == FVCChoc::Vehicule ? ++NAuto : ++NDecor;
				Degats += FMath::Max(0.f, C.Vitesse - 320.f) / (C.Genre == FVCChoc::Vehicule ? 55.f : 70.f);
				Trauma = FMath::Max(Trauma, 0.35f + Force);
				J.SonA(FString::Printf(TEXT("/Game/Sons/caisses_posees_%d"), (NDecor + NAuto) % 4), FString(), 0.5f + Force, 0.f);
				if (C.Vitesse > 500.f) { Actions(J, TEXT("choc"), NChocLignes); }
			}
		}

		virtual void Tick(FVCJeu& J, float Dt) override
		{
			UWorld* W = J.Monde();
			if (!Moi.Existe() || !W || Dt <= 0.f) { return; }
			const float TPrec = T;
			T += Dt;
			TChoc -= Dt;
			TPieton -= Dt;
			TBanc -= Dt;
			Obs.Recenser(W, Dt);
			if ((TDegage += Dt) > 0.4f) { TDegage = 0.f; Degager(J, T < 3.f); }

			if (TPrec < 0.1f || (T < 3.f && FMath::FloorToInt(T) != FMath::FloorToInt(TPrec))) { J.Notifier(FString::FromInt(3 - FMath::FloorToInt(T))); J.SonA(TEXT("/Game/Sons/caisses_posees_0"), FString(), 0.4f, 0.f); }
			if (TPrec < 3.f && T >= 3.f) { J.Notifier(TEXT("Partez !")); J.SonA(TEXT("/Game/Sons/klaxon_lointain_1"), FString(), 0.9f, 0.f); }
			if (!bEssai) { LireCommandes(J); }

			FVCCommandes C = Cmd;
			const bool bParti = T >= 3.f && TArrivee < 0.f;
			if (!bParti) { C.Gaz = 0.f; C.Volant = TArrivee < 0.f ? C.Volant : 0.f; C.bFrein = true; }

			Autour.Reset();
			Obs.Relever(Moi.Position(), 2800.f, Dt, Autour);
			if (Rival.Existe()) { Rival.Disques(Autour, FVCDisque::Conducteur); }
			const FCollisionQueryParams Q = Ignore(J);
			TArray<FVCChoc> L;
			Moi.Conduire(Dt, C, Autour, Q, L);
			Chocs(J, L);
			Moi.Poser(Dt, C.Gaz, Q);
			// contrôle : la caisse n'entre dans aucun disque
			{
				TArray<FVCDisque> Lui;
				Moi.Disques(Lui, FVCDisque::Conducteur);
				for (const FVCDisque& A : Lui)
				{
					for (const FVCDisque& O : Autour)
					{
						const float E = float(FVector2D::Distance(A.P, O.P)) - A.R - O.R;
						if (E < EcartMin) { EcartMin = E; }
					}
				}
			}
			// la ville voit la voiture : les passants l'attendent, la circulation s'arrête devant elle
			UVCFouleSousSysteme::SignalerVehicule(W, Moi.Position(), Moi.Avant(), Moi.DemiLongueur(), FVector(Moi.Vitesse2D(), 0.0), 0);
			if (Rival.Existe()) { UVCFouleSousSysteme::SignalerVehicule(W, Rival.Position(), Rival.Avant(), Rival.DemiLongueur(), FVector(Rival.Vitesse2D(), 0.0), 1); }
			// le personnage suit, caché : la ville, les passants et le chargement restent centrés sur la voiture
			if (ACharacter* Pn = J.Joueur()) { Pn->SetActorLocation(Moi.Position() + FVector(0, 0, 100), false, nullptr, ETeleportType::TeleportPhysics); }

			SMoi = Pilote.Projeter(Plat(Moi.Position()), SMoi, 700.f, 1800.f);
			if (Rival.Existe()) { Ecart = TRivalArrive >= 0.f ? 1e5f : Pilote.Projeter(Plat(Rival.Position()), SMoi + (Ecart < 1e8f ? Ecart : 0.f), 2500.f, 2500.f) - SMoi; }
			TickRival(J, Dt, Q);
			Camera(J, Dt);

			// qui mène : l'autre le fait savoir
			if (Rival.Existe() && T > 8.f && Ecart < 9e4f && TArrivee < 0.f && TRivalArrive < 0.f)
			{
				const bool bDevant = Ecart > (bRivalDevant ? -350.f : 350.f);
				if (bDevant != bRivalDevant && TBanc <= 0.f)
				{
					bRivalDevant = bDevant;
					TBanc = 9.f;
					Actions(J, bDevant ? TEXT("derriere") : TEXT("devant"), bDevant ? NBanc : NBanc2);
				}
				if (!bPhotoRival && FVector::Dist2D(Rival.Position(), Moi.Position()) < 900.f && T > 9.f) { bPhotoRival = true; J.EssaiPhoto(TEXT("course_cote_a_cote")); }
			}

			if (T > TPhoto && TArrivee < 0.f) { J.EssaiPhoto(FString::Printf(TEXT("course_%02ds"), FMath::RoundToInt(T))); TPhoto += 9.f; }
			if (NPhoto == 0 && T > 1.6f) { ++NPhoto; J.EssaiPhoto(TEXT("course_depart")); }

			if (TArrivee >= 0.f)
			{
				TArrivee += Dt;
				if (TArrivee > 1.8f && !bFini)
				{
					bFini = true;
					// « actions » : jouées à l'arrivée si la caisse est abîmée d'au moins « abime » %
					if (Degats >= N(TEXT("abime"), 1e9f)) { for (const TSharedPtr<FJsonValue>& X : VCCle::A(Cfg, TEXT("actions"))) { J.Action(X->AsObject()); } }
					J.Reussir(Rival.Existe() ? (TRivalArrive >= 0.f ? TEXT("perdu") : TEXT("gagne")) : FString());
				}
				return;
			}

			// points de passage
			const float Rayon = N(TEXT("rayon"), 900.f);
			const float DP = float(FVector::Dist2D(Moi.Position(), Route[I]));
			if (DP < Rayon || (SMoi > SRoute[I] + 250.f && DP < Rayon * 2.2f))
			{
				SMoi = FMath::Max(SMoi, SRoute[I] - Rayon);
				for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("passages")))
				{
					const TSharedPtr<FJsonObject> Pa = V->AsObject();
					if (int32(VCCle::N(Pa, TEXT("i"), -1.f)) != I) { continue; }
					for (const TSharedPtr<FJsonValue>& X : VCCle::A(Pa, TEXT("actions"))) { J.Action(X->AsObject()); }
				}
				UE_LOG(LogVCCourse, Log, TEXT("point %d/%d à %.0f s"), I + 1, Route.Num(), T);
				J.EssaiPhoto(FString::Printf(TEXT("course_point_%d"), I + 1));
				J.SonA(TEXT("/Game/Sons/velo_sonnette_0"), FString(), 0.9f, 0.f);
				if (I + 1 >= Route.Num())
				{
					TArrivee = 0.f;
					J.Lumiere(FVector::ZeroVector, 0.f);
					if (Balise.IsValid()) { Balise->SetActorHiddenInGame(true); }
					J.Notifier(Rival.Existe() && TRivalArrive >= 0.f ? TEXT("Arrivé, après lui") : TEXT("Arrivé"));
					return;
				}
				++I;
			}
			if (Balise.IsValid())
			{
				Balise->SetActorHiddenInGame(false);
				Balise->SetActorLocation(Route[I] + FVector(0, 0, 225));
			}
			J.Lumiere(Route[I] + FVector(0, 0, 330), 160.f);

			// échecs
			const float Max = N(TEXT("degats_max"), 100.f);
			if (Max > 0.f && Degats >= Max) { bFini = true; J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("casse_texte"), TEXT("La voiture ne roule plus.")))); return; }
			const float Limite = N(TEXT("temps"), 0.f);
			if (Limite > 0.f && T - 3.f > Limite) { bFini = true; J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Trop tard.")))); return; }
			if (TRivalArrive >= 0.f)
			{
				TRivalArrive += Dt;
				if (TRivalArrive - Dt <= 0.001f) { J.Notifier(TEXT("Il est arrivé")); }
				if (TRivalArrive > N(TEXT("attente"), 20.f)) { bFini = true; J.Reussir(TEXT("perdu")); return; }
			}
			// loin du parcours
			const bool bPerdu = FVector2D::Distance(Plat(Moi.Position()), Pilote.Point(SMoi)) > 4500.0 && FVector::Dist2D(Moi.Position(), Route[I]) > 4500.0;
			const float PerduAvant = TPerdu;
			TPerdu = bPerdu ? TPerdu + Dt : 0.f;
			if (PerduAvant <= 5.f && TPerdu > 5.f) { J.Notifier(TEXT("Demi-tour, ou R pour revenir sur le parcours")); }
			if (TPerdu > 25.f) { TPerdu = 0.f; Remettre(J); }
		}

		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			if (!Route.IsValidIndex(I) || TArrivee >= 0.f) { return false; }
			P = Route[I];
			return true;
		}

		virtual FString Detail(FVCJeu& J) override
		{
			if (!Moi.Existe() || !Route.IsValidIndex(I)) { return FString(); }
			FString S = FString::Printf(TEXT("%d km/h  ·  point %d/%d à %d m"), FMath::RoundToInt(FMath::Abs(Moi.Allure()) * 0.036f), I + 1, Route.Num(), FMath::RoundToInt(float(FVector::Dist2D(Moi.Position(), Route[I])) / 100.f));
			if (Rival.Existe())
			{
				const int32 M = FMath::RoundToInt(FMath::Abs(Ecart) / 100.f);
				S += TRivalArrive >= 0.f ? FString(TEXT("  ·  il est arrivé")) : T < 4.f ? FString() : FString::Printf(TEXT("  ·  lui %s, %d m"), Ecart > 0.f ? TEXT("devant") : TEXT("derrière"), M);
			}
			if (N(TEXT("degats_max"), 100.f) > 0.f) { S += FString::Printf(TEXT("  ·  caisse %d %%"), FMath::Max(0, 100 - FMath::RoundToInt(Degats * 100.f / N(TEXT("degats_max"), 100.f)))); }
			const float Limite = N(TEXT("temps"), 0.f);
			if (Limite > 0.f) { S += FString::Printf(TEXT("  ·  %d s"), FMath::Max(0, FMath::CeilToInt(Limite - FMath::Max(0.f, T - 3.f)))); }
			return S;
		}

		virtual FString Invite(FVCJeu& J) override
		{
			return T < 10.f ? FString(TEXT("Z Q S D  Conduire    Espace  Frein à main    H  Klaxon    C  Derrière    R  Remettre sur la route")) : FString();
		}

		/** Pilote d'essai : vise le parcours un peu plus loin, lève le pied avant les virages, contourne ou attend, recule s'il est coincé. */
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			bEssai = true;
			Cmd = FVCCommandes();
			if (!Moi.Existe() || J.EssaiRate() || T < 3.f) { EOu = Plat(Moi.Position()); return; }
			const FVector2D Moi2 = Plat(Moi.Position());
			const float Va = Moi.Allure();
			const FCollisionQueryParams Q = Ignore(J);
			// essai « on ne traverse personne » : droit sur le plus proche
			if (!Vise.IsEmpty() && T > 5.f && T < 25.f)
			{
				const FVCDisque::EGenre G = Vise == TEXT("auto") ? FVCDisque::Circulation : FVCDisque::Pieton;
				TArray<FVCDisque> D;
				Obs.Relever(Moi.Position(), 6000.f, 0.f, D);
				const FVCDisque* Cible_ = nullptr;
				double Dm = 1e18;
				for (const FVCDisque& O : D)
				{
					const double D2 = FVector2D::DistSquared(O.P, Moi2);
					if (O.Genre == G && D2 < Dm && ((O.P - Moi2) | Plat(Moi.Avant())) > 0.0) { Dm = D2; Cible_ = &O; }
				}
				if (Cible_)
				{
					const FVector2D Vers = Cible_->P - Moi2;
					Cmd.Volant = FMath::Clamp(FMath::FindDeltaAngleDegrees(Moi.Cap(), float(FMath::RadiansToDegrees(FMath::Atan2(Vers.Y, Vers.X)))) / 20.f, -1.f, 1.f);
					Cmd.Gaz = Va < 700.f ? 1.f : 0.f;
					if (Dm < 450.0 * 450.0 && !bPhotoRival) { bPhotoRival = true; J.EssaiPhoto(TEXT("course_vise")); }
					return;
				}
			}
			const float Portee = 420.f + FMath::Max(0.f, Va) * FMath::Max(0.f, Va) / 2400.f;
			float Dist = 1e9f;
			const float Lat = Contourner(J, Pilote, SMoi, ELat, Portee, Moi, Autour, Q, Dist);
			ELat = FMath::FInterpConstantTo(ELat, Lat, Dt, 280.f);
			const float Vue = 420.f + 0.28f * FMath::Max(0.f, Va);
			const FVector2D Sens = Pilote.Sens(SMoi + Vue), But = Pilote.Point(SMoi + Vue) + FVector2D(-Sens.Y, Sens.X) * ELat;
			const FVector2D Vers = But - Moi2;
			const float Angle = FMath::FindDeltaAngleDegrees(Moi.Cap(), float(FMath::RadiansToDegrees(FMath::Atan2(Vers.Y, Vers.X))));
			const float Courbe = Pilote.Courbe(SMoi, 1700.f);
			float Voulu = Courbe > 50.f ? 620.f : Courbe > 20.f ? 950.f : 1550.f;
			if (FMath::Abs(Angle) > 30.f) { Voulu = FMath::Min(Voulu, 550.f); }
			if (Dist < 1e8f) { Voulu = FMath::Min(Voulu, FMath::Sqrt(2.f * 900.f * FMath::Max(0.f, Dist - Moi.DemiLongueur() - 90.f))); }
			Cmd.Gaz = Va < Voulu - 30.f ? 1.f : Va > Voulu + 150.f ? -1.f : 0.f;
			Cmd.Volant = FMath::Clamp(Angle / 18.f, -1.f, 1.f);
			if (ERecul > 0.f) { ERecul -= Dt; Cmd.Gaz = -1.f; Cmd.Volant = -FMath::Sign(Angle); return; }
			EBloque += Dt;
			if (EBloque > 2.5f)
			{
				if (FVector2D::Distance(Moi2, EOu) < 120.0)
				{
					ERecul = 1.1f;
					if (++ECoince > 3) { SMoi = FMath::Min(SMoi + 700.f, Pilote.Long()); Remettre(J); }
				}
				else { ECoince = 0; }
				EOu = Moi2;
				EBloque = 0.f;
			}
		}
	};
	VC_OBJECTIF("course", FObjCourse, "depart route", "pilote vehicule rayon rival passages choc pieton devant derriere temps echec echec_texte degats_max casse_texte abime actions corridor attente")
}
