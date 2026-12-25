import io
def rep(path, old, new, count=1):
    t = io.open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    if crlf: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    assert t.count(old) >= 1, (path, old[:60])
    t = t.replace(old, new, count)
    io.open(path, "w", encoding="utf-8", newline="").write(t)

h = "Private/VCRecit.h"
rep(h, "	bool Existe(const FString& Id) { return Lire() && Conversations.Contains(Id); }\n",
"""	bool Existe(const FString& Id) { Lire(); return Conversations.Contains(Id); }
	/** Conversations d'une histoire (clé « dialogues » de son histoire.json), sous les noms « <Prefixe><conversation> » ; voix : <dossier>/voix/<réplique>.wav. */
	void Charger(const FString& Fichier_, const FString& Prefixe);
	/** {féminin|masculin} selon le héros choisi, {nom} : son prénom. */
	static FString Accorder(const FString& T);
""")
rep(h, "	void LireFichier(const FString& F);\n", "	void LireFichier(const FString& F, const FString& Prefixe = FString());\n	float JouerWav(const FString& Fichier_);\n")
rep(h, "	TMap<FString, FString> Noms;\n", "	TMap<FString, FString> Noms;\n	TMap<FString, FString> DossiersVoix;\n")

c = "Private/VCRecit.cpp"
rep(c, "void FVCRecit::LireFichier(const FString& F)\n{", """void FVCRecit::Charger(const FString& Fichier_, const FString& Prefixe)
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
	if (UAudioComponent* A = UGameplayStatics::SpawnSound2D(GI->GetWorld(), O)) { Voix = A; A->StopDelayed(Duree + 0.2f); }
	return Duree;
}

void FVCRecit::LireFichier(const FString& F, const FString& Prefixe)
{""")
rep(c, """		for (const auto& K : (*P)->Values) { Noms.Add(FString(K.Key), K.Value->AsString()); }""",
"""		for (const auto& K : (*P)->Values) { Noms.Add(Prefixe + FString(K.Key), K.Value->AsString()); }""")
rep(c, """	if (O->TryGetObjectField(TEXT("conversations"), P))""", """	if (O->TryGetObjectField(Prefixe.IsEmpty() ? TEXT("conversations") : TEXT("dialogues"), P))""")
rep(c, """			FVCConversation& X = Conversations.Add(FString(K.Key));""", """			FVCConversation& X = Conversations.Add(Prefixe + FString(K.Key));""")
rep(c, """						R->TryGetStringField(TEXT("geste"), L.Geste);
					}""", """						R->TryGetStringField(TEXT("geste"), L.Geste);
						if (L.Id.IsEmpty()) { L.Id = FString::Printf(TEXT("%s_%s_%d"), *FString(K.Key), *FString(Kn.Key), Y.Lignes.Num()); }
					}""")
rep(c, """		for (FVCReplique& L : K.Value.Lignes) { L.Texte = bHomme && !L.TexteH.IsEmpty() ? L.TexteH : L.TexteF; }
		for (FVCChoix& Q : K.Value.Choix) { Q.Texte = bHomme && !Q.TexteH.IsEmpty() ? Q.TexteH : Q.TexteF; }""",
"""		for (FVCReplique& L : K.Value.Lignes) { L.Texte = Accorder(bHomme && !L.TexteH.IsEmpty() ? L.TexteH : L.TexteF); }
		for (FVCChoix& Q : K.Value.Choix) { Q.Texte = Accorder(bHomme && !Q.TexteH.IsEmpty() ? Q.TexteH : Q.TexteF); }""")
rep(c, """	const FString* Nm = Noms.Find(R.Qui);""", """	const bool bJoueur = R.Qui == TEXT("camille") || R.Qui == TEXT("joueur");
	int32 Deux = INDEX_NONE;
	const FString Prefixe = IdConv.FindChar(TEXT(':'), Deux) ? IdConv.Left(Deux + 1) : FString();
	const FString* Nm = bJoueur ? Noms.Find(TEXT("camille")) : Noms.Find(Prefixe + R.Qui);
	if (!Nm) { Nm = Noms.Find(R.Qui); }""")
rep(c, """	const FString Asset = TEXT("/Game/Recit/Voix/") + R.Id;
	if (FPackageName::DoesPackageExist(Asset))""", """	const FString Asset = TEXT("/Game/Recit/Voix/") + R.Id;
	const FString* DossierVoix = DossiersVoix.Find(Prefixe);
	const float DureeVoix = DossierVoix ? JouerWav(*DossierVoix / (R.Id + TEXT(".wav"))) : 0.f;
	if (DureeVoix > 0.f) { Fin = FMath::Max(DureeVoix, 0.8f); }
	else if (Prefixe.IsEmpty() && FPackageName::DoesPackageExist(Asset))""")
rep(c, """	S->JouerReplique(R.Qui == TEXT("camille"), R.Texte, R.Emotion, R.Geste);""", """	S->JouerReplique(bJoueur, R.Texte, R.Emotion, R.Geste);""")
rep(c, '#include "Sound/SoundBase.h"\n', '#include "Sound/SoundBase.h"\n#include "Sound/SoundWaveProcedural.h"\n')

sh = "Public/VCDialogueSousSysteme.h"
rep(sh, """	void RecitFichierSouvenirs(const FString& Fichier);""", """	void RecitFichierSouvenirs(const FString& Fichier);
	/** Conversations d'une histoire, nommées « <Prefixe><conversation> ». */
	void RecitCharger(const FString& Fichier, const FString& Prefixe);
	/** {féminin|masculin} et {nom}. */
	static FString RecitAccorder(const FString& T);""")
cp = "Private/VCDialogueSousSysteme.cpp"
rep(cp, """void UVCDialogueSousSysteme::RecitOublier()""", """void UVCDialogueSousSysteme::RecitCharger(const FString& F, const FString& Prefixe) { if (Recit.IsValid()) { Recit->Charger(F, Prefixe); } }
FString UVCDialogueSousSysteme::RecitAccorder(const FString& T) { return FVCRecit::Accorder(T); }
void UVCDialogueSousSysteme::RecitOublier()""")
print("ok")
