exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_recit.py",encoding="utf-8").read().split('h = "Private/VCRecit.h"')[0])
h="VCMenu/Source/VCMenu/Public/VCMenuSousSysteme.h"
rep(h,"	enum EEntree : int32 { Commencer, Lieu, Moment,","	enum EEntree : int32 { Commencer, Histoires, Lieu, Moment,")
rep(h,"	// ---- lus par le dessin\n","""	/** Posé par le greffon VCHistoires : ouvre le carnet des histoires (une fois en jeu). */
	static TFunction<void(UGameInstance*)>& SurHistoires();

	// ---- lus par le dessin
""")
rep(h,"	bool bCommandes = false;\n","	bool bCommandes = false;\n	bool bPuisHistoires = false;\n")
c="VCMenu/Source/VCMenu/Private/VCMenuSousSysteme.cpp"
rep(c,"""	case Commencer: return EnPause() ? TEXT("Reprendre la promenade") : TEXT("Commencer la promenade");""",
"""	case Commencer: return EnPause() ? TEXT("Reprendre la promenade") : TEXT("Commencer la promenade");
	case Histoires: return TEXT("Histoires");""")
rep(c,"""	case Lieu: return IndexLieu >= 0 ? LIEUX[IndexLieu].Aide""","""	case Histoires: return TEXT("Le carnet : commencer, reprendre ou rejouer une histoire (en jeu : touche J).");
	case Lieu: return IndexLieu >= 0 ? LIEUX[IndexLieu].Aide""")
rep(c,"""	switch (Choix)
	{
	case Commencer:""","""	switch (Choix)
	{
	case Histoires:
		if (!SurHistoires()) { break; }
		bPuisHistoires = true;
		if (EnPause() || IndexLieu < 0) { FermerMenu(); }
		else { Etat = EEtat::Depart; Depuis = FPlatformTime::Seconds(); }
		break;
	case Commencer:""")
rep(c,"bool UVCMenuSousSysteme::Tick(float Dt)\n{\n","""TFunction<void(UGameInstance*)>& UVCMenuSousSysteme::SurHistoires() { static TFunction<void(UGameInstance*)> F; return F; }

bool UVCMenuSousSysteme::Tick(float Dt)
{
	if (bPuisHistoires && Etat == EEtat::Jeu)
	{
		bPuisHistoires = false;
		SurHistoires()(GetGameInstance());
	}
""")
rep(c,'TEXT("Down Left Left Left Left"), 2.0 }, { TEXT("g02_lieu"), TEXT("Up Enter")','TEXT("Down Down Left Left Left Left"), 2.0 }, { TEXT("g02_lieu"), TEXT("Up Up Enter")')
rep(c,'{ TEXT("01_menu"), TEXT("Down Down Right"), 6.0 }','{ TEXT("01_menu"), TEXT("Down Down Down Right"), 6.0 }')
s="VCMenu/Source/VCMenu/Private/SVCMenu.cpp"
rep(s,"""		{ TEXT("M"), TEXT("la carte, et le repère de la boussole") },""","""		{ TEXT("M"), TEXT("la carte, et le repère de la boussole") },
		{ TEXT("J"), TEXT("le carnet des histoires (manette : croix vers le haut)") },""")

h="VCCarte/Source/VCCarte/Public/VCCarteSousSysteme.h"
rep(h,"""	void SansObjectif() { CarteObjectif = -1; }""","""	void SansObjectif() { CarteObjectif = -1; }
	/** Histoires qui attendent d'être découvertes : petits losanges sur la carte de leur niveau. */
	void Marqueurs(const TArray<FVector2D>& P, int32 Carte_) { PMarqueurs = P; CarteMarqueurs = Carte_; }
	const TArray<FVector2D>& MarqueursDe(int32 n) const { static const TArray<FVector2D> Vide; return n == CarteMarqueurs ? PMarqueurs : Vide; }""")
rep(h,"""	FString NomObjectif;
	bool bOuverte""","""	FString NomObjectif;
	TArray<FVector2D> PMarqueurs;
	int32 CarteMarqueurs = -1;
	bool bOuverte""")
e="VCCarte/Source/VCCarte/Private/VCCarteEcran.cpp"
rep(e,"""	// objectif de l'histoire : losange doré et son nom""","""	// histoires à découvrir
	for (const FVector2D& Mq : X->MarqueursDe(N))
	{
		const FVector2D F = Ecran(*C, Mq);
		P.Trait(K + 6, { F + FVector2D(0, -9), F + FVector2D(9, 0), F + FVector2D(0, 9), F + FVector2D(-9, 0), F + FVector2D(0, -9) }, ROUGE, 4.f);
	}
	// objectif de l'histoire : losange doré et son nom""")
print("ok")
