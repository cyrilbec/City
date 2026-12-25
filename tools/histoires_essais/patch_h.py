exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_recit.py",encoding="utf-8").read().split('h = "Private/VCRecit.h"')[0])
import os
os.chdir(r"E:/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires/Source/VCHistoires")
rep("Public/VCJeu.h","	virtual void Voile(float Noir) = 0;","""	virtual void Voile(float Noir) = 0;
	virtual float Noir() const = 0;
	/** Le noir se dissipe de lui-même en « Duree » secondes (après un changement d'étape). */
	virtual void Devoiler(float Duree) = 0;
	/** Présences, heure et temps de l'étape : fait à l'entrée, sauf pour un cinéma qui l'appelle sous le noir. */
	virtual void Installation() = 0;""")
h="Public/VCHistoiresSousSysteme.h"
rep(h,"	virtual void Voile(float Noir) override { E.Voile = Noir; }","""	virtual void Voile(float Noir_) override { E.Voile = Noir_; VitesseVoile = 0.f; }
	virtual float Noir() const override { return E.Voile; }
	virtual void Devoiler(float Duree) override { VitesseVoile = 1.f / FMath::Max(Duree, 0.05f); }
	virtual void Installation() override;""")
rep(h,"	bool bReussi = false, bEchec = false;","	bool bReussi = false, bEchec = false, bRejouee_ = false;\n	float VitesseVoile = 0.f;")
c="Private/VCHistoiresSousSysteme.cpp"
a="""	Moment(VCCle::S(Et, TEXT("moment")), VCCle::S(Et, TEXT("meteo")));
	Synchroniser(Presents(Nom), bRejouee);
	if (UVCRencontres* R = Monde()->GetSubsystem<UVCRencontres>())"""
b="""	const bool bCine = VCCle::S(Et, TEXT("type")) == TEXT("cinema");
	bRejouee_ = bRejouee;
	if (!bCine) { Installation(); }
	if (UVCRencontres* R = Monde()->GetSubsystem<UVCRencontres>())"""
rep(c,a,b)
rep(c,"void UVCHistoiresSousSysteme::SuiteEtape()","""void UVCHistoiresSousSysteme::Installation()
{
	if (!Liste.IsValidIndex(Active)) { return; }
	const TSharedPtr<FJsonObject> Et = Liste[Active].Etape(IdEtape);
	Moment(VCCle::S(Et, TEXT("moment")), VCCle::S(Et, TEXT("meteo")));
	Synchroniser(Presents(IdEtape), bRejouee_);
}

void UVCHistoiresSousSysteme::SuiteEtape()""")
rep(c,"""	E.Bandes = FMath::FInterpConstantTo(""","""	if (VitesseVoile > 0.f)
	{
		E.Voile = FMath::Max(0.f, E.Voile - Dt * VitesseVoile);
		if (E.Voile <= 0.f) { VitesseVoile = 0.f; }
	}
	E.Bandes = FMath::FInterpConstantTo(""")
o="Private/Objectifs/VCObjCinema.cpp"
rep(o,"""			J.Figer(true);
			J.Bandes(true);
			J.Cinema(true);""","""			J.Figer(true);
			J.Bandes(true);
			J.Cinema(true);
			T = J.Noir() * 0.6f;""")
rep(o,"""		void Commencer(FVCJeu& J)
		{
			FVector P;""","""		void Commencer(FVCJeu& J)
		{
			J.Installation();
			FVector P;""")
rep(o,"""			if (Phase == EPhase::Sortie)
			{
				if (T < 0.6f) { J.Voile(T / 0.6f); Cadrer(J); return; }
				J.CameraRendre(0.f);
				J.Bandes(false);
				J.Voile(1.f - FMath::Clamp((T - 0.7f) / 0.8f, 0.f, 1.f));
				if (bCache) { Cacher(J.Joueur(), false); bCache = false; }
				if (T > 1.5f) { J.Reussir(); }
				return;
			}""","""			if (Phase == EPhase::Sortie)
			{
				J.Voile(FMath::Clamp(T / 0.6f, 0.f, 1.f));
				if (T < 0.65f) { Cadrer(J); return; }
				J.Reussir();          // Sortir rend la caméra sous le noir, l'étape suivante s'installe, puis le voile se lève
				return;
			}""")
rep(o,"""			J.Figer(false);
			J.Voile(0.f);
			if (bCache)""","""			J.Figer(false);
			J.Devoiler(0.9f);
			if (bCache)""")
print("ok")
