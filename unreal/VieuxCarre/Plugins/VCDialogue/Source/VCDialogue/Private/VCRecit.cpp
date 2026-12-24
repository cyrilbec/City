#include "VCRecit.h"

#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Sound/SoundBase.h"
#include "VCDialogueSousSysteme.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCRecit, Log, All);

namespace
{
	const float PAUSE = 0.35f;             // silence entre deux répliques

	FString Etiq(const AActor* A, const TCHAR* Cle)
	{
		const FString P = FString(Cle) + TEXT("=");
		if (A)
		{
			for (const FName& T : A->Tags)
			{
				const FString X = T.ToString();
				if (X.StartsWith(P)) { return X.Mid(P.Len()); }
			}
		}
		return FString();
	}
	TArray<FString> Liste(const TSharedPtr<FJsonObject>& O, const TCHAR* Cle)
	{
		TArray<FString> L;
		O->TryGetStringArrayField(Cle, L);
		return L;
	}
	FString Fichier() { return FPaths::ProjectSavedDir() / TEXT("Recit/souvenirs.json"); }
	/** Héros masculin choisi dans les réglages (greffon VCReglages). */
	bool HerosHomme()
	{
		const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"));
		return V && V->GetInt() == 1;
	}
}

FVCRecit::~FVCRecit() {}

bool FVCRecit::Lire()
{
	if (bLu) { return Conversations.Num() > 0; }
	bLu = true;
	FString Txt;
	TSharedPtr<FJsonObject> O;
	const FString F = FPaths::ProjectDir() / TEXT("Data/recit/chapitre1.json");
	if (!FFileHelper::LoadFileToString(Txt, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Txt), O) || !O.IsValid())
	{
		UE_LOG(LogVCRecit, Error, TEXT("dialogues illisibles : %s"), *F);
		return false;
	}
	const TSharedPtr<FJsonObject>* P;
	if (O->TryGetObjectField(TEXT("noms"), P))
	{
		for (const auto& K : (*P)->Values) { Noms.Add(FString(K.Key), K.Value->AsString()); }
	}
	FString NomH;
	if (O->TryGetStringField(TEXT("nom_h"), NomH)) { Noms.Add(TEXT("heros_h"), NomH); }
	const TArray<TSharedPtr<FJsonValue>>* A;
	if (O->TryGetArrayField(TEXT("rue"), A))
	{
		for (const auto& V : *A)
		{
			const TSharedPtr<FJsonObject> R = V->AsObject();
			FRegle& G = Rue.AddDefaulted_GetRef();
			R->TryGetStringField(TEXT("personnage"), G.Personnage);
			G.Objets = Liste(R, TEXT("objet"));
			G.Conv = Liste(R, TEXT("conv"));
			G.Revu = Liste(R, TEXT("revu"));
		}
	}
	if (O->TryGetObjectField(TEXT("conversations"), P))
	{
		for (const auto& K : (*P)->Values)
		{
			const TSharedPtr<FJsonObject> C = K.Value->AsObject();
			FVCConversation& X = Conversations.Add(FString(K.Key));
			C->TryGetStringField(TEXT("debut"), X.Debut);
			for (const auto& Kn : C->GetObjectField(TEXT("noeuds"))->Values)
			{
				const TSharedPtr<FJsonObject> D = Kn.Value->AsObject();
				FVCNoeud& Y = X.Noeuds.Add(FString(Kn.Key));
				D->TryGetStringField(TEXT("vers"), Y.Vers);
				Y.Retenir = Liste(D, TEXT("retenir"));
				if (D->TryGetArrayField(TEXT("lignes"), A))
				{
					for (const auto& V : *A)
					{
						const TSharedPtr<FJsonObject> R = V->AsObject();
						FVCReplique& L = Y.Lignes.AddDefaulted_GetRef();
						R->TryGetStringField(TEXT("id"), L.Id);
						R->TryGetStringField(TEXT("qui"), L.Qui);
						R->TryGetStringField(TEXT("texte"), L.Texte);
						L.TexteF = L.Texte;
						R->TryGetStringField(TEXT("texte_h"), L.TexteH);
						R->TryGetStringField(TEXT("emotion"), L.Emotion);
						R->TryGetStringField(TEXT("geste"), L.Geste);
					}
				}
				if (D->TryGetArrayField(TEXT("choix"), A))
				{
					for (const auto& V : *A)
					{
						const TSharedPtr<FJsonObject> R = V->AsObject();
						FVCChoix& Q = Y.Choix.AddDefaulted_GetRef();
						R->TryGetStringField(TEXT("texte"), Q.Texte);
						Q.TexteF = Q.Texte;
						R->TryGetStringField(TEXT("texte_h"), Q.TexteH);
						R->TryGetStringField(TEXT("vers"), Q.Vers);
						R->TryGetBoolField(TEXT("une_fois"), Q.bUneFois);
						R->TryGetNumberField(TEXT("mini"), Q.Mini);
						Q.Si = Liste(R, TEXT("si"));
						Q.Sauf = Liste(R, TEXT("sauf"));
					}
				}
			}
		}
	}
	TArray<TSharedPtr<FJsonValue>> M;
	if (FFileHelper::LoadFileToString(Txt, *Fichier()) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Txt), M))
	{
		for (const auto& V : M) { Souvenirs.Add(V->AsString()); }
	}
	UE_LOG(LogVCRecit, Log, TEXT("%d conversations écrites, %d souvenirs"), Conversations.Num(), Souvenirs.Num());
	return Conversations.Num() > 0;
}

void FVCRecit::Retenir(const FString& X)
{
	bool bDeja = false;
	Souvenirs.Add(X, &bDeja);
	if (bDeja) { return; }
	TArray<TSharedPtr<FJsonValue>> M;
	for (const FString& Y : Souvenirs) { M.Add(MakeShared<FJsonValueString>(Y)); }
	FString Txt;
	FJsonSerializer::Serialize(M, TJsonWriterFactory<>::Create(&Txt));
	FFileHelper::SaveStringToFile(Txt, *Fichier(), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

FString FVCRecit::Pour(const AActor* A)
{
	if (!A || !Lire()) { return FString(); }
	const FString Ecrite = Etiq(A, TEXT("vc_recit"));
	if (Conversations.Contains(Ecrite)) { return Ecrite; }
	const FString Perso = Etiq(A, TEXT("vc_personnage")), Graine = Etiq(A, TEXT("vc_graine"));
	const bool bRevu = Souvenirs.Contains(TEXT("vu:") + Graine);
	for (const FRegle& R : Rue)
	{
		if (!R.Personnage.IsEmpty() && !Perso.Contains(R.Personnage)) { continue; }
		if (R.Objets.Num() && !R.Objets.ContainsByPredicate([A](const FString& O) { return A->ActorHasTag(FName(*(TEXT("vc_objet=") + O))); })) { continue; }
		const TArray<FString>& L = bRevu && R.Revu.Num() ? R.Revu : R.Conv;
		if (L.Num()) { return L[GetTypeHash(Graine) % uint32(L.Num())]; }
	}
	return FString();
}

void FVCRecit::Commencer(const FString& Id, const AActor* A)
{
	Arreter();
	Conv = Conversations.Find(Id);
	if (!Conv) { return; }
	const bool bHomme = HerosHomme();
	FString NomHomme;
	if (const FString* X = Noms.Find(TEXT("heros_h"))) { NomHomme = *X; }
	Noms.Add(TEXT("camille"), bHomme && !NomHomme.IsEmpty() ? NomHomme : FString(TEXT("Camille")));
	for (auto& K : Conversations.FindChecked(Id).Noeuds)
	{
		for (FVCReplique& L : K.Value.Lignes) { L.Texte = bHomme && !L.TexteH.IsEmpty() ? L.TexteH : L.TexteF; }
		for (FVCChoix& Q : K.Value.Choix) { Q.Texte = bHomme && !Q.TexteH.IsEmpty() ? Q.TexteH : Q.TexteF; }
	}
	IdConv = Id;
	NomPassant = Etiq(A, TEXT("vc_sexe")) == TEXT("F") ? TEXT("Une passante") : TEXT("Un passant");
	const FString G = Etiq(A, TEXT("vc_graine"));
	if (!G.IsEmpty() && Id.StartsWith(TEXT("rue_"))) { Retenir(TEXT("vu:") + G); }
	Uses.Reset();
	Pris = 0;
	bActif = true;
	bPret = false;
	Attente = 0.f;
}

void FVCRecit::Taire()
{
	if (UAudioComponent* V = Voix.Get()) { V->FadeOut(0.08f, 0.f); }
	Voix.Reset();
}

void FVCRecit::Arreter()
{
	Taire();
	bActif = bChoix = bPret = false;
	N = nullptr;
	Offerts.Reset();
	NomQui.Reset();
	TexteLigne.Reset();
	Ligne.Reset();
}

void FVCRecit::Aller(const FString& Noeud)
{
	N = Conv ? Conv->Noeuds.Find(Noeud) : nullptr;
	if (!N)
	{
		UE_LOG(LogVCRecit, Error, TEXT("%s : nœud inconnu %s"), *IdConv, *Noeud);
		S->Fermer();
		return;
	}
	if (IdNoeud != Noeud) { Pris = 0; }
	IdNoeud = Noeud;
	bChoix = false;
	Offerts.Reset();
	for (const FString& X : N->Retenir) { Retenir(X); }
	if (N->Lignes.Num()) { Jouer(0); } else { FinDuNoeud(); }
}

void FVCRecit::Jouer(int32 k)
{
	Taire();
	iLigne = k;
	const FVCReplique& R = N->Lignes[k];
	const FString* Nm = Noms.Find(R.Qui);
	NomQui = Nm && !Nm->IsEmpty() ? *Nm : NomPassant;
	TexteLigne = R.Texte;
	Ligne = R.Id;
	Temps = 0.f;
	Fin = FMath::Clamp(0.9f + R.Texte.Len() / 14.f, 1.4f, 14.f);       // sans voix : le temps de lire
	if (R.Texte == TEXT("…")) { Fin = 3.2f; }                           // un silence joué
	const FString Asset = TEXT("/Game/Recit/Voix/") + R.Id;
	if (FPackageName::DoesPackageExist(Asset))
	{
		if (USoundBase* Son = LoadObject<USoundBase>(nullptr, *(Asset + TEXT(".") + R.Id)))
		{
			UGameInstance* GI = S->GetGameInstance();
			Voix = UGameplayStatics::SpawnSound2D(GI ? GI->GetWorld() : nullptr, Son);
			Fin = FMath::Max(Son->GetDuration(), 0.8f);
		}
	}
	S->JouerReplique(R.Qui == TEXT("camille"), R.Texte, R.Emotion, R.Geste);
}

void FVCRecit::FinDuNoeud()
{
	if (N->Choix.Num())
	{
		Offerts.Reset();
		for (const FVCChoix& Q : N->Choix)
		{
			const bool bOk = !(Q.bUneFois && Uses.Contains(Q.Texte + TEXT(">") + Q.Vers)) && Pris >= Q.Mini
				&& !Q.Si.ContainsByPredicate([this](const FString& X) { return !Souvenirs.Contains(X); })
				&& !Q.Sauf.ContainsByPredicate([this](const FString& X) { return Souvenirs.Contains(X); });
			if (bOk) { Offerts.Add(&Q); }
		}
		if (Offerts.Num() == 0)             // tout a été dit : le dernier choix écrit reste une issue
		{
			Offerts.Add(&N->Choix.Last());
		}
		Sel = 0;
		bChoix = true;
		S->SurChoix(true);
	}
	else if (!N->Vers.IsEmpty())
	{
		Aller(FString(N->Vers));
	}
	else
	{
		S->Fermer();
	}
}

void FVCRecit::Tick(float Dt)
{
	if (!bActif) { return; }
	if (!bPret)
	{
		// la première réplique attend que Camille soit en place, jamais plus de 8 s
		Attente += Dt;
		if (Attente > 0.6f && (S->SceneEstPrete() || Attente > 8.f))
		{
			bPret = true;
			Aller(FString(Conv->Debut));
		}
		return;
	}
	if (bChoix || !N) { return; }
	Temps += Dt;
	if (Temps > Fin + PAUSE)
	{
		if (iLigne + 1 < N->Lignes.Num()) { Jouer(iLigne + 1); } else { FinDuNoeud(); }
	}
}

void FVCRecit::Passer()
{
	if (bActif && bPret && !bChoix && Temps > 0.25f) { Temps = Fin + PAUSE + 1.f; Taire(); }
}

void FVCRecit::Selectionner(int32 i)
{
	if (EnChoix() && Offerts.Num()) { Sel = (i % Offerts.Num() + Offerts.Num()) % Offerts.Num(); }
}

void FVCRecit::Valider(int32 i)
{
	if (!EnChoix()) { return; }
	const int32 k = i == INDEX_NONE ? Sel : i;
	if (!Offerts.IsValidIndex(k)) { return; }
	const FVCChoix* Q = Offerts[k];
	Uses.Add(Q->Texte + TEXT(">") + Q->Vers);          // même texte vers une autre suite : un autre choix
	++Pris;
	UE_LOG(LogVCRecit, Log, TEXT("%s/%s : choix « %s »"), *IdConv, *IdNoeud, *Q->Texte);
	S->SurChoix(false);
	Aller(FString(Q->Vers));
}

FString FVCRecit::Etat() const
{
	FString C;
	for (const FVCChoix* Q : Offerts) { C += TEXT(" | ") + Q->Texte; }
	return FString::Printf(TEXT("%s/%s ligne %s « %s : %s » choix %d%s"), *IdConv, *IdNoeud, *Ligne, *NomQui, *TexteLigne, bChoix ? 1 : 0, *C);
}
