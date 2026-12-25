exec(open(r"C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/patch_recit.py",encoding="utf-8").read().split('h = "Private/VCRecit.h"')[0])
h="Public/VCInteractionSousSysteme.h"
rep(h, "	/** Touche F. */\n	void Action();\n", """	/** Touche F. */
	void Action();

	/** Qui passe avant les rencontres, les bancs et les portes (histoires) : vrai s'il a pris la touche ; Retient : l'invite ordinaire se tait. */
	static TFunction<bool(UWorld*)>& PriseExterne();
	static TFunction<bool(UWorld*)>& RetientExterne();
""")
c="Private/VCInteractionSousSysteme.cpp"
rep(c, "void UVCInteractionSousSysteme::Action()\n{", """TFunction<bool(UWorld*)>& UVCInteractionSousSysteme::PriseExterne() { static TFunction<bool(UWorld*)> F; return F; }
TFunction<bool(UWorld*)>& UVCInteractionSousSysteme::RetientExterne() { static TFunction<bool(UWorld*)> F; return F; }

void UVCInteractionSousSysteme::Action()
{
	if (PriseExterne() && PriseExterne()(GetWorld())) return;""".replace("{\n	if (PriseExterne", "{\n	if (PriseExterne",1), 1)
rep(c, "FString UVCInteractionSousSysteme::TexteInvite() const\n{\n", "FString UVCInteractionSousSysteme::TexteInvite() const\n{\n	if (RetientExterne() && RetientExterne()(GetWorld())) return FString();\n")
rh="Public/VCRencontres.h"
rep(rh, """	/** Vrai si une rencontre est proposée ou en cours (l'invite des bancs se tait). */""", """	/** Histoires : rencontres retirées du monde (leurs personnages jouent ailleurs), et identifiant de celle qui se joue ou se propose. */
	void Masquer(const TSet<FString>& Ids) { Masquees = Ids; }
	FString IdEnCours() const;
	FString IdProposee() const;

	/** Vrai si une rencontre est proposée ou en cours (l'invite des bancs se tait). */""")
rep(rh, "	int32 Proposee = INDEX_NONE, Jouee = INDEX_NONE;\n", "	int32 Proposee = INDEX_NONE, Jouee = INDEX_NONE;\n	TSet<FString> Masquees;\n")
rc="Private/VCRencontres.cpp"
rep(rc, "bool UVCRencontres::Touche()\n{", """FString UVCRencontres::IdEnCours() const { return Scenes.IsValidIndex(Jouee) ? Scenes[Jouee]->Id : FString(); }
FString UVCRencontres::IdProposee() const { return Scenes.IsValidIndex(Proposee) ? Scenes[Proposee]->Id : FString(); }

bool UVCRencontres::Touche()
{""")
rep(rc, """		const float D = FVector::Dist2D(P, R.Lieu);
		if (!R.bMontee)""", """		if (Masquees.Contains(R.Id))
		{
			if (R.bMontee) R.Demonter();
			continue;
		}
		const float D = FVector::Dist2D(P, R.Lieu);
		if (!R.bMontee)""")
print("ok")
