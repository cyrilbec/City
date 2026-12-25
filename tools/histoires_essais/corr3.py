import io
def patch(f, old, new, n=1):
    b = io.open(f, 'rb').read().decode('utf-8')
    crlf = '\r\n' in b
    if crlf: old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    assert b.count(old) == n, (f, old, b.count(old))
    io.open(f, 'wb').write(b.replace(old, new).encode('utf-8'))
R = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/'
# ---- VCBayou : interface pour les histoires
H = R+'VCBayou/Source/VCBayou/Public/VCBayou.h'
patch(H, '	float LireHeure() const { return Heure; }\n', '''	float LireHeure() const { return Heure; }
	// ---- pour les histoires (VCHistoires)
	bool ABord() const { return bABord; }
	void MonterBarque() { if (Barque && PC && !bABord) { Embarquer(); } }
	/** Position (cm Unreal) et lacet (degrés Unreal) de la barque. */
	bool BarqueOu(FVector& P, float& Lacet) const;
	/** Amène la barque (vide) en P, cm Unreal. */
	void PlacerBarque(const FVector& P, float Lacet);
	/** Commandes imposées pour l'image en cours (essai scripté). */
	void Piloter(float Gaz, float Barre) { PiloteGaz = Gaz; PiloteBarre = Barre; PiloteReste = 0.25f; }
	/** 1 : fanal normal ; 0 : éteint. */
	void Fanal_Regler(float K) { FanalK = K; }
''')
patch(H, '	bool bABord = false, bPresBarque = false;\n', '	bool bABord = false, bPresBarque = false;\n	float PiloteGaz = 0.f, PiloteBarre = 0.f, PiloteReste = 0.f, FanalK = 1.f;\n')
C = R+'VCBayou/Source/VCBayou/Private/VCBayou.cpp'
patch(C, 'if (Fanal) Fanal->SetIntensity(Eclat * 60.f);', 'if (Fanal) Fanal->SetIntensity(Eclat * 60.f * FanalK);')
patch(C, '	if (Vues.IsValidIndex(IVue) && Vues[IVue].Action == TEXT("barque"))', '	if (PiloteReste > 0.f) { PiloteReste -= Dt; Gaz = PiloteGaz; Barre = PiloteBarre; }\n	if (Vues.IsValidIndex(IVue) && Vues[IVue].Action == TEXT("barque"))')
patch(C, 'void UVCBayouSousSysteme::Embarquer()', '''bool UVCBayouSousSysteme::BarqueOu(FVector& P, float& Lacet) const
{
	if (!Barque) { return false; }
	P = Barque->GetActorLocation();
	Lacet = Barque->GetActorRotation().Yaw;
	return true;
}

void UVCBayouSousSysteme::PlacerBarque(const FVector& P, float Lacet)
{
	if (bABord) { return; }
	const FVector Q = Plan(P);
	BP = FVector2D(Q.X, Q.Y);
	BLacet = -FMath::DegreesToRadians(Lacet);
	BV = BW = 0.f;
}

void UVCBayouSousSysteme::Embarquer()''')
# ---- VCHistoires
B = R+'VCHistoires/Source/VCHistoires/'
patch(B+'VCHistoires.Build.cs', '"VCCarte", "VCMenu", "VCMeteo" });', '"VCCarte", "VCMenu", "VCMeteo", "VCBayou" });')
U = R+'VCHistoires/VCHistoires.uplugin'
u = io.open(U, encoding='utf-8').read()
if 'VCBayou' not in u:
    assert '"VCCarte"' in u
    u = u.replace('{ "Name": "VCCarte", "Enabled": true }', '{ "Name": "VCCarte", "Enabled": true },\n    { "Name": "VCBayou", "Enabled": true }')
    assert 'VCBayou' in u, "uplugin"
    io.open(U, 'w', encoding='utf-8', newline='\n').write(u)
J = B+'Public/VCJeu.h'
patch(J, '	FString Porteur;                                  // décor tenu par cet acteur\n', '''	FString Porteur;                                  // décor tenu par cet acteur
	bool bBord = false;                               // à bord de la barque du bayou : place dans son repère
	FVector Bord = FVector::ZeroVector;
	float BordCap = 0.f;
''')
patch(J, '	// ---- acteurs\n', '''	// ---- barque (bayou)
	virtual bool ABord() const = 0;
	/** Position (cm) et lacet de la barque ; faux hors du bayou. */
	virtual bool Barque(FVector& P, float& Lacet) const = 0;
	virtual void Monter() = 0;
	virtual void PlacerBarque(const FVector& P, float Lacet) = 0;
	virtual void Fanal(float K) = 0;

	// ---- acteurs
''')
H = B+'Public/VCHistoiresSousSysteme.h'
patch(H, '	virtual void Lumiere(const FVector& Position, float Candelas) override;\n', '''	virtual void Lumiere(const FVector& Position, float Candelas) override;
	virtual bool ABord() const override;
	virtual bool Barque(FVector& P, float& Lacet) const override;
	virtual void Monter() override;
	virtual void PlacerBarque(const FVector& P, float Lacet) override;
	virtual void Fanal(float K) override;
	void TickBord();
''')
S = B+'Private/VCHistoiresSousSysteme.cpp'
patch(S, '#include "VCCarteSousSysteme.h"', '#include "VCBayou.h"\n#include "VCCarteSousSysteme.h"')
patch(S, 'bool UVCHistoiresSousSysteme::Homme() const', '''static UVCBayouSousSysteme* Bayou(const UWorld* W) { return W ? W->GetSubsystem<UVCBayouSousSysteme>() : nullptr; }
bool UVCHistoiresSousSysteme::ABord() const { const UVCBayouSousSysteme* X = Bayou(Monde()); return X && X->ABord(); }
bool UVCHistoiresSousSysteme::Barque(FVector& P, float& Lacet) const { const UVCBayouSousSysteme* X = Bayou(Monde()); return X && X->BarqueOu(P, Lacet); }
void UVCHistoiresSousSysteme::Monter() { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->MonterBarque(); } }
void UVCHistoiresSousSysteme::PlacerBarque(const FVector& P, float Lacet) { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->PlacerBarque(P, Lacet); } }
void UVCHistoiresSousSysteme::Fanal(float K) { if (UVCBayouSousSysteme* X = Bayou(Monde())) { X->Fanal_Regler(K); } }

/** Les passagers suivent la barque. */
void UVCHistoiresSousSysteme::TickBord()
{
	FVector P;
	float Lacet = 0.f;
	if (!Barque(P, Lacet)) { return; }
	const FRotator R(0, Lacet, 0);
	for (const FString& Id : M->Ids())
	{
		FVCActeur* A = M->Trouver(Id);
		if (!A || !A->bBord) { continue; }
		A->P = P + R.RotateVector(A->Bord);
		A->Cap = A->CapVoulu = Lacet + A->BordCap;
		if (AActor* X = A->A.Get()) { X->SetActorLocationAndRotation(A->P, FRotator(0, A->Cap, 0)); }
	}
}

bool UVCHistoiresSousSysteme::Homme() const''')
patch(S, '	M->Tick(Dt, C ? C->GetActorLocation() + FVector(0, 0, 65) : FVector::ZeroVector);\n', '	M->Tick(Dt, C ? C->GetActorLocation() + FVector(0, 0, 65) : FVector::ZeroVector);\n	TickBord();\n')
# présence « bord »
patch(S, '	if (A->A.IsValid()) { A->A->SetActorHiddenInGame(VCCle::B(Place, TEXT("cache"))); }\n', '''	if (A->A.IsValid()) { A->A->SetActorHiddenInGame(VCCle::B(Place, TEXT("cache"))); }
	{
		FVector Bd;
		if (Vec3(VCCle::A(Place, TEXT("bord")), Bd)) { A->bBord = true; A->Bord = Bd; A->BordCap = VCCle::N(Place, TEXT("cap"), 0.f); A->Halte(); }
		else if (bPoint && !bGarder) { A->bBord = false; }
	}
''') if False else None
patch(S, '	if (A->A.IsValid()) { A->A->SetActorHiddenInGame(VCCle::B(Place, TEXT("cache"))); }\n', '''	if (A->A.IsValid()) { A->A->SetActorHiddenInGame(VCCle::B(Place, TEXT("cache"))); }
	{
		FVector Bd;
		if (Vec3(VCCle::A(Place, TEXT("bord")), Bd)) { M->Halte(*A); A->bBord = true; A->Bord = Bd; A->BordCap = VCCle::N(Place, TEXT("cap"), 0.f); }
		else if (Place->HasField(TEXT("a")) && !bGarder) { A->bBord = false; }
	}
''')
patch(S, '''	if (X)
	{
		FVector P;
		if (PointDe(TEXT("place"), A, P))
		{
			Sol(P);''', '''	if (X)
	{
		FVector P;
		if (Vec3(VCCle::A(A, TEXT("bord")), P)) { M->Halte(*X); X->bBord = true; X->Bord = P; X->BordCap = VCCle::N(A, TEXT("cap"), 0.f); }
		else if (A->HasField(TEXT("place")) || A->HasField(TEXT("va"))) { X->bBord = false; }
		if (PointDe(TEXT("place"), A, P))
		{
			if (X->Genre != FVCActeur::EGenre::Decor)''')
patch(S, '''			if (X->Genre != FVCActeur::EGenre::Decor)
			M->Placer(*X, P, VCCle::N(A, TEXT("cap"), X->Cap));''', '''			if (X->Genre != FVCActeur::EGenre::Decor) { Sol(P); }
			M->Placer(*X, P, VCCle::N(A, TEXT("cap"), X->Cap));''')
patch(S, '''				FVector Q = Ch.Last();
				Sol(Q);''', '''				FVector Q = Ch.Last();
				if (X->Genre != FVCActeur::EGenre::Decor) { Sol(Q); }''')
# heures du bayou et du Garden
patch(S, '''		const bool bVeut = Mo == TEXT("soir");''', '''		const bool bVeut = Mo == TEXT("soir") || Mo == TEXT("nuit");''')
patch(S, '''			V->Set(bVeut ? 20.8f : 10.f, ECVF_SetByCode);''', '''			const float H = Mo.IsNumeric() ? FCString::Atof(*Mo) : Mo == TEXT("nuit") ? 22.5f : bVeut ? 20.8f : Mo == TEXT("aube") ? 6.3f : 10.f;
			V->Set(H, ECVF_SetByCode);''')
# ---- essai : en barque, on pilote
E = B+'Private/VCEssai.cpp'
patch(E, '	const FVector J = PosJoueur();\n	const FVector D = (P - J) * FVector(1, 1, 0);\n', '''	const FVector J = PosJoueur();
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
''')
patch(E, '#include "VCHistoiresSousSysteme.h"', '#include "VCHistoiresSousSysteme.h"\n#include "VCBayou.h"')
patch(E, 'bool UVCHistoiresSousSysteme::EssaiAller(', 'UVCBayouSousSysteme* UVCHistoiresSousSysteme::GetWorldBayou() const { return Monde() ? Monde()->GetSubsystem<UVCBayouSousSysteme>() : nullptr; }\n\nbool UVCHistoiresSousSysteme::EssaiAller(')
patch(H, '	void TickBord();\n', '	void TickBord();\n	class UVCBayouSousSysteme* GetWorldBayou() const;\n')
# ---- objectif « barque »
O = B+'Private/Objectifs/VCObjMouvement.cpp'
s = io.open(O, encoding='utf-8').read()
i = s.rindex('}')   # fin de l'espace de noms
s = s[:i] + '''	/** barque : monter dans la barque du bayou (F au ponton) et aller jusqu'à « ou ». « placer » : [x, y, z, lacet], où elle attend ;
	    « fanal » : 0..1 ; « discret » : cm, près de « ou » il faut avancer lentement (sinon retour au départ). */
	struct FObjBarque : FVCObjectif
	{
		float Ancien = -1.f, VitesseB = 0.f;
		FVector Avant = FVector::ZeroVector;
		int32 I = 0;
		virtual void Entrer(FVCJeu& J) override
		{
			const TArray<TSharedPtr<FJsonValue>> Pl = VCCle::A(Cfg, TEXT("placer"));
			if (Pl.Num() >= 4 && !J.ABord()) { J.PlacerBarque(FVector(Pl[0]->AsNumber(), Pl[1]->AsNumber(), Pl[2]->AsNumber()), Pl[3]->AsNumber()); }
			J.Fanal(VCCle::N(Cfg, TEXT("fanal"), 1.f));
		}
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVector P;
			float Lacet = 0.f;
			if (!J.Barque(P, Lacet)) { return; }
			const float V = Avant.IsZero() || Dt <= 0.f ? 0.f : FVector::Dist2D(Avant, P) / Dt;
			Avant = P;
			VitesseB = FMath::FInterpTo(VitesseB, V, Dt, 3.f);
			FVector But;
			if (!J.PointDe(TEXT("ou"), Cfg, But)) { if (J.ABord()) { J.Reussir(); } return; }
			const float D = FVector::Dist2D(P, But);
			const float Discret = VCCle::N(Cfg, TEXT("discret"), 0.f);
			if (Discret > 0.f && J.ABord())
			{
				const float Trop = FMath::Clamp((VitesseB - 170.f) / 150.f, 0.f, 1.f);
				Ancien = FMath::Clamp(FMath::Max(Ancien, 0.f) + (D < Discret && Trop > 0.f ? Trop * 0.6f : -0.35f) * Dt, 0.f, 1.f);
				J.Jauge(D < Discret * 1.3f ? Ancien : -1.f, TEXT("Le bruit de la rame — doucement"));
				if (Ancien >= 1.f) { J.Echouer(J.Accorder(VCCle::S(Cfg, TEXT("echec_texte"), TEXT("Trop de bruit : la lumière s'est éteinte.")))); return; }
			}
			if (J.ABord() && D < VCCle::N(Cfg, TEXT("rayon"), 500.f)) { J.Reussir(); }
		}
		virtual FString Invite(FVCJeu& J) override { return J.ABord() ? FString() : FString(); }
		virtual bool Cible(FVCJeu& J, FVector& P) override
		{
			float Lacet = 0.f;
			if (!J.ABord()) { return J.Barque(P, Lacet); }
			return J.PointDe(TEXT("ou"), Cfg, P);
		}
		virtual FString Detail(FVCJeu& J) override
		{
			FVector P;
			if (!J.ABord()) { return TEXT("Montez dans la barque (F) · Z Q S D pour ramer"); }
			return Cible(J, P) ? Metres(Dist(J, P)) : FString();
		}
		virtual void Sortir(FVCJeu& J) override { J.Jauge(-1.f); }
		virtual void Essai(FVCJeu& J, float Dt) override
		{
			FVector P;
			float Lacet = 0.f;
			if (!J.Barque(P, Lacet)) { return; }
			if (!J.ABord())
			{
				if (FVector::Dist2D(J.PosJoueur(), P) < 370.f) { J.Monter(); }
				else { J.EssaiAller(P, Dt, 300.f); }
				return;
			}
			const TArray<FVector> Ch = J.Chemin(Cfg);
			const bool bVite = J.EssaiRate() || VCCle::N(Cfg, TEXT("discret"), 0.f) <= 0.f;
			FVector But;
			if (Ch.IsValidIndex(I)) { if (J.EssaiAller(Ch[I], Dt, 350.f, bVite)) { ++I; } }
			else if (J.PointDe(TEXT("ou"), Cfg, But))
			{
				const bool bPres = FVector::Dist2D(P, But) < VCCle::N(Cfg, TEXT("discret"), 0.f) * 1.3f;
				J.EssaiAller(But, Dt, 200.f, bVite && !(bPres && !J.EssaiRate()));
			}
		}
	};
	VC_OBJECTIF("barque", FObjBarque, "", "ou rayon chemin placer fanal discret echec echec_texte")
''' + s[i:]
io.open(O, 'w', encoding='utf-8', newline='\n').write(s)
# ---- lueurs mobiles : un décor suit son chemin sans toucher le sol
M = B+'Private/VCMonde.cpp'
patch(M, '		if (A.Genre == FVCActeur::EGenre::Decor) { continue; }\n', '''		if (A.Genre == FVCActeur::EGenre::Decor)
		{
			// une lueur ou un objet qui flotte : il suit son chemin tout droit, à sa hauteur, en se balançant
			if (!A.bArrive && A.Chemin.IsValidIndex(A.IChemin))
			{
				const FVector D = A.Chemin[A.IChemin] - A.P;
				const float L = D.Size(), Pas = A.VitesseVoulue * Dt;
				if (L <= Pas) { A.P = A.Chemin[A.IChemin]; ++A.IChemin; }
				else { A.P += D / L * Pas; }
				A.Vitesse = A.VitesseVoulue;
				if (!A.Chemin.IsValidIndex(A.IChemin)) { A.bArrive = true; }
			}
			const float Balance = VCCle::N(A.Def, TEXT("balance"), 0.f);
			if (AActor* X = A.A.Get(); X && A.Porteur.IsEmpty() && !A.bBord)
			{
				if (Balance > 0.f || !A.bArrive)
				{
					A.Temps += Dt;
					X->SetActorLocation(A.P + FVector(0, 0, Balance * FMath::Sin(A.Temps * 2.1f)));
				}
			}
			continue;
		}
''')
patch(J, '	FString Porteur;                                  // décor tenu par cet acteur\n', '	FString Porteur;                                  // décor tenu par cet acteur\n	float Temps = 0.f;\n')
print("ok")
