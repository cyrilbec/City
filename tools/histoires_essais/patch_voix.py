import io
def rep(f, a, b, n=1):
    t = io.open(f, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    if crlf: a, b = a.replace("\n", "\r\n"), b.replace("\n", "\r\n")
    assert t.count(a) == n, (f, a[:60], t.count(a))
    io.open(f, "w", encoding="utf-8", newline="").write(t.replace(a, b))
P = r"E:/Cities/CityGame/unreal/VieuxCarre/Plugins/"
r = P + "VCDialogue/Source/VCDialogue/Private/VCRecit.cpp"
rep(r, """	const float DureeVoix = DossierVoix ? JouerWav(*DossierVoix / (R.Id + TEXT(".wav"))) : 0.f;""",
"""	float DureeVoix = 0.f;
	if (DossierVoix)
	{
		if (HerosHomme()) { DureeVoix = JouerWav(*DossierVoix / (R.Id + TEXT("_h.wav"))); }   // prise au masculin, si elle existe
		if (DureeVoix <= 0.f) { DureeVoix = JouerWav(*DossierVoix / (R.Id + TEXT(".wav"))); }
	}""")
H = P + "VCHistoires/Source/VCHistoires/"
c = H + "Private/VCHistoiresSousSysteme.cpp"
rep(c, """	if (!Voix.IsEmpty() && Liste.IsValidIndex(Active))
	{
		const FString F = Liste[Active].Dossier / TEXT("voix") / (Voix + TEXT(".wav"));
		if (FPaths::FileExists(F)) { SonA(F, FString(), 1.f, 0.f); }
	}
""", """	if (Liste.IsValidIndex(Active))
	{
		// prise de la réplique : « voix » si elle est nommée, sinon l'empreinte de « qui|texte » (tools/generer_voix.py fait de même)
		FString Nom_ = Voix;
		if (Nom_.IsEmpty())
		{
			const FString Cle = (Qui.IsEmpty() ? FString(TEXT("narrateur")) : Qui) + TEXT("|") + Texte;
			const FTCHARToUTF8 U(*Cle);
			FMD5 Md5;
			Md5.Update(reinterpret_cast<const uint8*>(U.Get()), U.Length());
			uint8 D[16];
			Md5.Final(D);
			Nom_ = TEXT("d_") + BytesToHex(D, 5).ToLower();
		}
		const FString Dossier = Liste[Active].Dossier / TEXT("voix");
		FString F = Dossier / (Nom_ + TEXT("_h.wav"));
		if (!Homme() || !FPaths::FileExists(F)) { F = Dossier / (Nom_ + TEXT(".wav")); }
		if (FPaths::FileExists(F))
		{
			SonA(F, FString(), 1.f, 0.f);
			const float Secondes = FMath::Max(0.f, float(IFileManager::Get().FileSize(*F) - 44) / 48000.f);   // 24 kHz, 16 bits, mono
			E.RepliqueDuree = FMath::Max(Secondes + 0.35f, 1.5f);
		}
	}
""")
rep(c, '#include "Misc/Parse.h"\n', '#include "Misc/Parse.h"\n#include "Misc/SecureHash.h"\n')
j = H + "Public/VCJeu.h"
rep(j, "	virtual void Cinema(bool bOui) = 0;", "	virtual void Cinema(bool bOui) = 0;\n	/** Une réplique est encore en cours (voix ou temps de lecture). */\n	virtual bool Parle() const = 0;")
h = H + "Public/VCHistoiresSousSysteme.h"
rep(h, "	virtual void Cinema(bool bOui) override { E.bCinema = bOui; E.bPasser = bOui; }",
       "	virtual void Cinema(bool bOui) override { E.bCinema = bOui; E.bPasser = bOui; }\n	virtual bool Parle() const override { return !E.Replique.IsEmpty() && E.RepliqueT < E.RepliqueDuree; }")
o = H + "Private/Objectifs/VCObjCinema.cpp"
rep(o, """				if (L[i].T <= T) { const TSharedPtr<FJsonObject> A = L[i].A; L.RemoveAt(i); J.Action(A); }
				else { ++i; }""", """				// deux répliques ne se chevauchent jamais : la suivante attend la fin de la voix
				if (L[i].T <= T && !(J.Parle() && L[i].A->HasField(TEXT("dit")))) { const TSharedPtr<FJsonObject> A = L[i].A; L.RemoveAt(i); J.Action(A); }
				else { ++i; }""")
rep(o, """			if (TPlan >= Duree)
			{""", """			// le plan attend la fin de ce qui se dit avant de couper
			if (TPlan >= Duree && !J.Parle() && !Actions.ResteDit(TTotal))
			{""")
rep(o, """		void Achever(FVCJeu& J) {""", """		bool ResteDit(float T) const { for (const FA& X : L) { if (X.T <= T && X.A->HasField(TEXT("dit"))) { return true; } } return false; }
		void Achever(FVCJeu& J) {""")
print("ok")
