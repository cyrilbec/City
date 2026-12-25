exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_voix.py",encoding="utf-8").read().split('P = r"E:/Cities')[0])
H = r"E:/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires/Source/VCHistoires/"
c = H + "Private/VCHistoiresSousSysteme.cpp"
rep(c, """	if (C && B->IsA<USoundWaveProcedural>()) { C->StopDelayed(B->Duration + 0.2f); }
}""", """	if (C && B->IsA<USoundWaveProcedural>()) { C->StopDelayed(B->Duration + 0.2f); }
	DernierSon = C;
}

void UVCHistoiresSousSysteme::Taire()
{
	if (UAudioComponent* V = VoixDite.Get()) { V->FadeOut(0.15f, 0.f); }
	VoixDite.Reset();
}""")
rep(c, """			SonA(F, FString(), 1.f, 0.f);
			const float Secondes""", """			Taire();
			SonA(F, FString(), 1.f, 0.f);
			VoixDite = DernierSon;
			const float Secondes""")
h = H + "Public/VCHistoiresSousSysteme.h"
rep(h, "	virtual void Cinema(bool bOui) override { E.bCinema = bOui; E.bPasser = bOui; }",
       "	virtual void Cinema(bool bOui) override { E.bCinema = bOui; E.bPasser = bOui; if (!bOui) { Taire(); E.Replique.Reset(); } }\n	void Taire();\n	TWeakObjectPtr<class UAudioComponent> DernierSon, VoixDite;")
print("ok")
