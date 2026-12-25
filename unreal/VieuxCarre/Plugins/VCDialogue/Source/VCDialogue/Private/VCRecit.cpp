#include "VCRecit.h"
#include "VCLevres.h"

#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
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
#include "Sound/SoundWaveProcedural.h"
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
	const FString Dossier = FPaths::ProjectDir() / TEXT("Data/recit");
	TArray<FString> Fichiers;
	IFileManager::Get().FindFiles(Fichiers, *(Dossier / TEXT("*.json")), true, false);
	Fichiers.Sort();
	for (const FString& Nom_ : Fichiers) { LireFichier(Dossier / Nom_); }
	LireSouvenirs();
	UE_LOG(LogVCRecit, Log, TEXT("%d conversations écrites, %d souvenirs"), Conversations.Num(), Souvenirs.Num());
	return Conversations.Num() > 0;
}

void FVCRecit::Charger(const FString& Fichier_, const FString& Prefixe)
{
	Lire();
	DossiersVoix.Add(Prefixe, FPaths::GetPath(Fichier_) / TEXT("voix"));
	LireFichier(Fichier_, Prefixe);
}

FString FVCRecit::Accorder(const FString& T)
{
	const bool bHomme = HerosHomme();
	FString R = T.Replace(TEXT("{nom}"), bHomme ? TEXT("Rémy") : TEXT("Camille"));
	int32 Debut = 0;
	while ((Debut = R.Find(TEXT("{"), ESearchCase::CaseSensitive, ESearchDir::FromStart, Debut)) != INDEX_NONE)
	{
		const int32 Fin = R.Find(TEXT("}"), ESearchCase::CaseSensitive, ESearchDir::FromStart, Debut);
		if (Fin == INDEX_NONE) { break; }
		FString Dedans = R.Mid(Debut + 1, Fin - Debut - 1), F, H;
		if (!Dedans.Split(TEXT("|"), &F, &H)) { ++Debut; continue; }
		R = R.Left(Debut) + (bHomme ? H : F) + R.Mid(Fin + 1);
	}
	return R;
}

float FVCRecit::JouerWav(const FString& Fichier_)
{
	TArray<uint8> B;
	if (!FPaths::FileExists(Fichier_) || !FFileHelper::LoadFileToArray(B, *Fichier_) || B.Num() < 44) { return 0.f; }
	int32 I = 12, Frequence = 0, Canaux = 1, DebutPcm = 0, Long = 0;
	while (I + 8 <= B.Num())
	{
		const uint32 Id = *reinterpret_cast<const uint32*>(&B[I]), N_ = *reinterpret_cast<const uint32*>(&B[I + 4]);
		if (Id == 0x20746d66u) { Canaux = *reinterpret_cast<const uint16*>(&B[I + 10]); Frequence = *reinterpret_cast<const int32*>(&B[I + 12]); }
		if (Id == 0x61746164u) { DebutPcm = I + 8; Long = FMath::Min<int32>(N_, B.Num() - I - 8); break; }
		I += 8 + N_ + (N_ & 1);
	}
	UGameInstance* GI = S->GetGameInstance();
	if (!Frequence || !Long || !GI) { return 0.f; }
	USoundWaveProcedural* O = NewObject<USoundWaveProcedural>(GI, NAME_None, RF_Transient);
	O->SetSampleRate(Frequence);
	O->NumChannels = Canaux;
	const float Duree = float(Long) / (2 * Canaux * Frequence);
	O->Duration = Duree;
	O->QueueAudio(B.GetData() + DebutPcm, Long);
	Levres = FVCLevres::Enveloppe(B.GetData() + DebutPcm, Long, Frequence, Canaux);
	if (UAudioComponent* A = UGameplayStatics::SpawnSound2D(GI->GetWorld(), O)) { Voix = A; A->StopDelayed(Duree + 0.2f); }
	return Duree;
}

void FVCRecit::LireFichier(const FString& F, const FString& Prefixe)
{
	FString Txt;
	TSharedPtr<FJsonObject> O;
	if (!FFileHelper::LoadFileToString(Txt, *F) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Txt), O) || !O.IsValid())
	{
		UE_LOG(LogVCRecit, Error, TEXT("dialogues illisibles : %s"), *F);
		return;
	}
	const TSharedPtr<FJsonObject>* P;
	if (O->TryGetObjectField(TEXT("noms"), P))
	{
		for (const auto& K : (*P)->Values) { Noms.Add(Prefixe + FString(K.Key), K.Value->AsString()); }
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
	if (O->TryGetObjectField(Prefixe.IsEmpty() ? TEXT("conversations") : TEXT("dialogues"), P))
	{
		for (const auto& K : (*P)->Values)
		{
			const TSharedPtr<FJsonObject> C = K.Value->AsObject();
			FVCConversation& X = Conversations.Add(Prefixe + FString(K.Key));
			C->TryGetStringField(TEXT("debut"), X.Debut);
			for (const auto& Kn : C->GetObjectField(TEXT("noeuds"))->Values)
			{
				const TSharedPtr<FJsonObject> D = Kn.Value->AsObject();
				FVCNoeud& Y = X.Noeuds.Add(FString(Kn.Key));
				D->TryGetStringField(TEXT("vers"), Y.Vers);
				Y.Retenir = Liste(D, TEXT("retenir"));
				D->TryGetNumberField(TEXT("temps"), Y.Temps);
				D->TryGetStringField(TEXT("sinon"), Y.Sinon);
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
						R->TryGetStringField(TEXT("images"), L.Images);
						L.Si = Liste(R, TEXT("si"));
						L.Sauf = Liste(R, TEXT("sauf"));
						if (L.Id.IsEmpty()) { L.Id = FString::Printf(TEXT("%s_%s_%d"), *FString(K.Key), *FString(Kn.Key), Y.Lignes.Num()); }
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
}

FString FVCRecit::Fichier() const
{
	return FichierChoisi.IsEmpty() ? FPaths::ProjectSavedDir() / TEXT("Recit/souvenirs.json") : FichierChoisi;
}

void FVCRecit::LireSouvenirs()
{
	Souvenirs.Reset();
	FString Txt;
	TArray<TSharedPtr<FJsonValue>> M;
	if (FFileHelper::LoadFileToString(Txt, *Fichier()) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Txt), M))
	{
		for (const auto& V : M) { Souvenirs.Add(V->AsString()); }
	}
	// « joueur.homme » / « joueur.femme » : d'après le personnage choisi, pour « si » et « sauf »
	Souvenirs.Remove(TEXT("joueur.homme"));
	Souvenirs.Remove(TEXT("joueur.femme"));
	Souvenirs.Add(HerosHomme() ? TEXT("joueur.homme") : TEXT("joueur.femme"));
}

void FVCRecit::FichierSouvenirs(const FString& F)
{
	Lire();
	FichierChoisi = F;
	LireSouvenirs();
}

void FVCRecit::Oublier()
{
	Lire();
	Souvenirs.Reset();
	IFileManager::Get().Delete(*Fichier(), false, false, true);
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
	if (A->ActorHasTag(TEXT("vc_histoire"))) { return FString(); }      // personnage d'histoire : il n'a que sa conversation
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
	Souvenirs.Remove(TEXT("joueur.homme"));
	Souvenirs.Remove(TEXT("joueur.femme"));
	Souvenirs.Add(bHomme ? TEXT("joueur.homme") : TEXT("joueur.femme"));
	FString NomHomme;
	if (const FString* X = Noms.Find(TEXT("heros_h"))) { NomHomme = *X; }
	Noms.Add(TEXT("camille"), bHomme && !NomHomme.IsEmpty() ? NomHomme : FString(TEXT("Camille")));
	for (auto& K : Conversations.FindChecked(Id).Noeuds)
	{
		for (FVCReplique& L : K.Value.Lignes) { L.Texte = Accorder(bHomme && !L.TexteH.IsEmpty() ? L.TexteH : L.TexteF); }
		for (FVCChoix& Q : K.Value.Choix) { Q.Texte = Accorder(bHomme && !Q.TexteH.IsEmpty() ? Q.TexteH : Q.TexteF); }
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
	if (const int32 k = Prochaine(0); k != INDEX_NONE) { Jouer(k); } else { FinDuNoeud(); }
}

int32 FVCRecit::Prochaine(int32 k) const
{
	const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.images.dures"));
	const bool bDures = !V || V->GetInt() != 0;
	for (; N && N->Lignes.IsValidIndex(k); ++k)
	{
		const FVCReplique& R = N->Lignes[k];
		if (!R.Images.IsEmpty() && (R.Images == TEXT("dures")) != bDures) { continue; }
		if (R.Si.ContainsByPredicate([this](const FString& X) { return !Souvenirs.Contains(X); })) { continue; }
		if (R.Sauf.ContainsByPredicate([this](const FString& X) { return Souvenirs.Contains(X); })) { continue; }
		return k;
	}
	return INDEX_NONE;
}

void FVCRecit::Jouer(int32 k)
{
	Taire();
	iLigne = k;
	const FVCReplique& R = N->Lignes[k];
	const bool bJoueur = R.Qui == TEXT("camille") || R.Qui == TEXT("joueur");
	int32 Deux = INDEX_NONE;
	const FString Prefixe = IdConv.FindChar(TEXT(':'), Deux) ? IdConv.Left(Deux + 1) : FString();
	const FString* Nm = bJoueur ? Noms.Find(TEXT("camille")) : Noms.Find(Prefixe + R.Qui);
	if (!Nm) { Nm = Noms.Find(R.Qui); }
	NomQui = Nm && !Nm->IsEmpty() ? *Nm : NomPassant;
	TexteLigne = R.Texte;
	Ligne = R.Id;
	Temps = 0.f;
	Fin = FMath::Clamp(0.9f + R.Texte.Len() / 14.f, 1.4f, 14.f);       // sans voix : le temps de lire
	if (R.Texte == TEXT("…")) { Fin = 3.2f; }                           // un silence joué
	const FString Asset = TEXT("/Game/Recit/Voix/") + R.Id;
	const FString* DossierVoix = DossiersVoix.Find(Prefixe);
	float DureeVoix = 0.f;
	Levres.Reset();
	if (DossierVoix)
	{
		if (HerosHomme()) { DureeVoix = JouerWav(*DossierVoix / (R.Id + TEXT("_h.wav"))); }   // prise au masculin, si elle existe
		if (DureeVoix <= 0.f) { DureeVoix = JouerWav(*DossierVoix / (R.Id + TEXT(".wav"))); }
	}
	if (DureeVoix > 0.f) { Fin = FMath::Max(DureeVoix, 0.8f); }
	else if (Prefixe.IsEmpty() && FPackageName::DoesPackageExist(Asset))
	{
		if (USoundBase* Son = LoadObject<USoundBase>(nullptr, *(Asset + TEXT(".") + R.Id)))
		{
			UGameInstance* GI = S->GetGameInstance();
			Voix = UGameplayStatics::SpawnSound2D(GI ? GI->GetWorld() : nullptr, Son);
			Fin = FMath::Max(Son->GetDuration(), 0.8f);
		}
	}
	S->DonnerParole(R.Qui);
	if (!bJoueur && Levres.Num()) { S->DonnerLevres(R.Qui, Levres); }
	S->JouerReplique(bJoueur, R.Texte, R.Emotion, R.Geste);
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
		TempsChoix = 0.f;
		bChoix = true;
		S->SurChoix(true);
	}
	else if (!N->Vers.IsEmpty())
	{
		Aller(FString(N->Vers));
	}
	else
	{
		++NbTermines;
		Termine = IdConv;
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
	if (bChoix && N && N->Temps > 0.f && !N->Sinon.IsEmpty())
	{
		// ne rien dire est aussi une réponse
		TempsChoix += Dt;
		if (TempsChoix >= N->Temps)
		{
			UE_LOG(LogVCRecit, Log, TEXT("%s/%s : silence"), *IdConv, *IdNoeud);
			bChoix = false;
			++Pris;
			S->SurChoix(false);
			Aller(FString(N->Sinon));
		}
		return;
	}
	if (bChoix || !N) { return; }
	Temps += Dt;
	if (Temps > Fin + PAUSE)
	{
		if (const int32 k = Prochaine(iLigne + 1); k != INDEX_NONE) { Jouer(k); } else { FinDuNoeud(); }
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
