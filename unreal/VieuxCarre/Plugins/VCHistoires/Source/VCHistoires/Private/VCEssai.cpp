// Essai scripté d'une histoire : -VCHistoireEssai=<dossier> -VCHistoire=<id> [-VCHistoireChoix=0,1] [-VCHistoireRate] (échoue d'abord les épreuves).
// Le personnage marche, court, parle et appuie sur F comme un joueur ; captures et journal dans le dossier, puis le jeu se ferme.
#include "VCHistoiresSousSysteme.h"
#include "VCBayou.h"
#include "VCMonde.h"
#include "VCObjectif.h"

#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "RHIStats.h"
#include "DynamicRHI.h"
#include "UnrealClient.h"
#include "VCDialogueSousSysteme.h"

void UVCHistoiresSousSysteme::EssaiPhoto(const FString& Nom)
{
	if (Dossier.IsEmpty()) { return; }
	FScreenshotRequest::RequestScreenshot(Dossier / FString::Printf(TEXT("%02d_%s.png"), ++EssaiNb, *Nom), true, false);
}

UVCBayouSousSysteme* UVCHistoiresSousSysteme::GetWorldBayou() const { return Monde() ? Monde()->GetSubsystem<UVCBayouSousSysteme>() : nullptr; }

bool UVCHistoiresSousSysteme::EssaiAller(const FVector& P, float Dt, float Rayon, bool bCourir)
{
	ACharacter* C = Joueur();
	APlayerController* PC = Controleur();
	if (!C || !PC || Dossier.IsEmpty()) { return false; }
	const FVector J = PosJoueur();
	const FVector D = (P - J) * FVector(1, 1, 0);
	{
		FVector Bp;
		float Lacet = 0.f;
		UVCBayouSousSysteme* X = GetWorldBayou();
		if (X && X->ABord() && X->BarqueOu(Bp, Lacet))
		{
			const FVector Db = (P - Bp) * FVector(1, 1, 0);
			if (Db.Size() <= FMath::Max(Rayon, 250.f)) { X->Piloter(0.f, 0.f); return true; }
			const float Ecart = FMath::FindDeltaAngleDegrees(Lacet, Db.Rotation().Yaw);
			X->Piloter(FMath::Abs(Ecart) > 100.f ? 0.25f : bCourir ? 1.6f : 1.f, FMath::Clamp(-Ecart / 30.f, -1.f, 1.f));
			PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), FRotator(-9.f, Lacet, 0.f), Dt, 2.f));
			return false;
		}
	}
	if (FBoolProperty* B = FindFProperty<FBoolProperty>(C->GetClass(), TEXT("bSprint"))) { B->SetPropertyValue_InContainer(C, bCourir && D.Size() > Rayon); }
	if (D.Size() <= Rayon) { EssaiBloque = 0.f; return true; }
	const FVector Dir = D.GetSafeNormal();
	C->AddMovementInput(Dir, D.Size() > 250.f || bCourir ? 1.f : 0.75f);
	// la caméra suit la marche
	PC->SetControlRotation(FMath::RInterpTo(PC->GetControlRotation(), FRotator(-9.f, Dir.Rotation().Yaw, 0.f), Dt, 2.f));
	EssaiBloque += Dt;
	if (EssaiBloque > 2.5f)
	{
		if (FVector::Dist2D(J, EssaiAvant) < 60.f)
		{
			FVector Q = J + Dir * 220.f;
			Sol(Q);
			C->TeleportTo(Q + FVector(0, 0, 100), C->GetActorRotation(), false, true);
			Journal(FString::Printf(TEXT("essai : bloqué à %s, saut de 2,2 m"), *J.ToCompactString()));
		}
		EssaiAvant = J;
		EssaiBloque = 0.f;
	}
	return false;
}

void UVCHistoiresSousSysteme::TickEssai(float Dt)
{
	const int32 i = Liste.IndexOfByPredicate([this](const FVCHistoire& H) { return H.Id == EssaiId; });
	auto Sortir = [this](const TCHAR* Pourquoi)
	{
		Journal(Pourquoi);
		FFileHelper::SaveStringToFile(JournalTexte, *(Dossier / TEXT("journal.txt")), FFileHelper::EEncodingOptions::ForceUTF8);
		EssaiPhase = 9;
		FPlatformMisc::RequestExit(false);
	};
	if (EssaiPhase == 9) { return; }
	if (i == INDEX_NONE) { Sortir(TEXT("histoire inconnue")); return; }
	EssaiT += Dt;
	if (Horloge > 1500.0) { EssaiPhoto(TEXT("delai")); Sortir(TEXT("ÉCHEC DE L'ESSAI : délai dépassé")); return; }
	const FVCHistoire& H = Liste[i];
	switch (EssaiPhase)
	{
	case 0:
		if (Horloge - DepuisMonde > 25.0)
		{
			const TSharedPtr<FJsonObject> Dep = VCCle::Obj(H.O, TEXT("depart"));
			const TArray<TSharedPtr<FJsonValue>> A = VCCle::A(Dep, TEXT("a"));
			if (A.Num() >= 3) { Teleporter(FVector(A[0]->AsNumber(), A[1]->AsNumber(), A[2]->AsNumber()), VCCle::N(Dep, TEXT("cap"), 0.f)); }
			EssaiPhase = 1;
			EssaiT = 0.f;
		}
		break;
	case 1:
		// on va ensuite au point de découverte, pour voir l'invite comme un joueur qui passe
		if (EssaiT > 4.f && EssaiT - Dt <= 4.f)
		{
			const TArray<TSharedPtr<FJsonValue>> Ad = VCCle::A(VCCle::Obj(H.O, TEXT("decouverte")), TEXT("a"));
			if (Ad.Num() >= 3)
			{
				const FVector Pd(Ad[0]->AsNumber(), Ad[1]->AsNumber(), Ad[2]->AsNumber());
				const FVector Vers = (PosJoueur() - Pd).GetSafeNormal2D();
				Teleporter(Pd + Vers * 320.f, (-Vers).Rotation().Yaw);
			}
		}
		if (EssaiT > 10.f) { EssaiPhoto(TEXT("decouverte")); EssaiPhase = 2; EssaiT = 0.f; }
		break;
	case 2:
		if (EssaiT > 1.f && !CarnetOuvert()) { BasculerCarnet(); EssaiPhase = 3; EssaiT = 0.f; }
		break;
	case 3:
		if (EssaiT > 0.8f) { EssaiPhoto(TEXT("carnet")); EssaiPhase = 4; EssaiT = 0.f; }
		break;
	case 4:
		if (EssaiT > 0.8f)
		{
			FermerCarnet();
			if (ProposeeDecouverte == i) { ToucheAction(Monde()); Journal(TEXT("essai : commencée par découverte")); }
			else { Demarrer(i, true, false); Journal(TEXT("essai : commencée directement (pas de découverte à portée)")); }
			EssaiPhase = 5;
			EssaiT = 0.f;
		}
		break;
	case 5:
	{
		if (Active == INDEX_NONE) { EssaiPhase = 6; EssaiT = 0.f; break; }
		if (IdEtape != EssaiEtapeVue)
		{
			if (NbImages) { Journal(FString::Printf(TEXT("mesure %s : image %.2f ms, gpu %.2f ms, jeu %.2f ms (%d images)"), *EssaiEtapeVue, 1000.0 * SommeDt / NbImages, SommeGpu / NbImages, SommeJeu / NbImages, NbImages)); }
			SommeDt = SommeGpu = SommeJeu = 0.0;
			NbImages = 0;
			EssaiEtapeVue = IdEtape;
			bEssaiPhotoEtape = false;
		}
		if (TEtape > 2.f && !E.bCinema)
		{
			SommeDt += FApp::GetDeltaTime();
			SommeGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
			SommeJeu += FPlatformTime::ToMilliseconds(GGameThreadTime);
			++NbImages;
		}
		UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde());
		if (D && D->EstOuverte())
		{
			const FString Etat_ = D->RecitEtat();
			if (Etat_ != EssaiLigne) { EssaiLigne = Etat_; EssaiTLigne = 0.f; Journal(TEXT("  ") + Etat_); }
			EssaiTLigne += Dt;
			int32 N = 0, Sel = 0;
			if (D->RecitEnChoix(N, Sel))
			{
				if (EssaiTLigne > 1.2f && EssaiTLigne - Dt <= 1.2f) { EssaiPhoto(IdEtape + TEXT("_choix")); }
				if (EssaiTLigne > 2.2f)
				{
					const int32 C = EssaiChoix.IsValidIndex(IChoix) ? EssaiChoix[IChoix] : 0;
					++IChoix;
					D->RecitChoisir(FMath::Clamp(C, 0, N - 1));
				}
			}
			else
			{
				if (!bEssaiPhotoDialogue && EssaiTLigne > 1.6f) { EssaiPhoto(IdEtape + TEXT("_dialogue")); bEssaiPhotoDialogue = true; }
				if (EssaiTLigne > 2.4f) { D->RecitPasser(); }
			}
			break;
		}
		bEssaiPhotoDialogue = false;
		if (TEchec >= 0.f) { break; }
		if (E.bFiche)
		{
			EssaiTLigne += Dt;
			if (EssaiTLigne > 1.5f && EssaiTLigne - Dt <= 1.5f) { EssaiPhoto(IdEtape + TEXT("_fiche")); }
			if (EssaiTLigne > 2.5f) { FermerFiche(); EssaiTLigne = 0.f; }
			break;
		}
		if (!bEssaiPhotoEtape && TEtape > 2.5f && !E.bCinema) { EssaiPhoto(IdEtape); bEssaiPhotoEtape = true; }
		if (Obj) { Obj->Essai(*this, Dt); }
		break;
	}
	case 6:
		if (EssaiT > 3.f && EssaiT - Dt <= 3.f) { EssaiPhoto(TEXT("fin")); }
		if (EssaiT > 5.f) { Sortir(FString::Printf(TEXT("état final : %s, fins %s"), *EtatDe(H), *FString::Join(Parties.FindOrAdd(H.Id).Fins, TEXT(","))).GetCharArray().GetData()); }
		break;
	}
}
