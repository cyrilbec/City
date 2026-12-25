import io, re
from ed import edit
BASE = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/'
H='VCHistoires/Source/VCHistoires/'
def lire(p): return io.open(BASE+p, encoding='utf-8').read()
edit(H+'Public/VCJeu.h',[
 ('	bool bArrive = true;\n','	bool bArrive = true;\n	bool bBloque = false;                              // décor solide : arrête le pas et le regard\n'),
])
f=BASE+H+'Public/VCJeu.h'
s=io.open(f,encoding='utf-8',newline='').read()
nl='\r\n' if '\r\n' in s else '\n'
i=s.index('public:', s.index('FVCJeu\n' if 'FVCJeu\n' in s else 'FVCJeu\r\n'))
j=s.index(nl+'};', i)+len(nl)
s=s[:j]+'	/** « si » / « sauf » (souvenirs), « images » : « dures » ou « sobres ». Ajouter les méthodes à la fin : d\'autres greffons héritent de la table. */'+nl+'	virtual bool Condition(const TSharedPtr<FJsonObject>& C) const { return true; }'+nl+s[j:]
io.open(f,'w',encoding='utf-8',newline='').write(s)
edit(H+'Public/VCHistoiresSousSysteme.h',[
 ('	FVector Joueur = FVector::ZeroVector;\n	float Cap = 0.f;\n};','''	FVector Joueur = FVector::ZeroVector;
	float Cap = 0.f;
	// dernier acte commencé : de quoi le reprendre
	int32 Acte = 0;
	FString ActeEtape;
	FVector ActeJoueur = FVector::ZeroVector;
	float ActeCap = 0.f;
	TArray<FString> ActeSouvenirs;
};'''),
 ('	bool Condition(const TSharedPtr<FJsonObject>& C) const;','''	virtual bool Condition(const TSharedPtr<FJsonObject>& C) const override;
	/** Carnet : reprendre au début du dernier acte, avec les choix qu'on avait à ce moment-là. */
	void ReprendreActe(int32 i);
	/** « Acte 2 sur 5 — titre », ou vide. */
	FString ActeDe(const FVCHistoire& H) const;'''),
 ('	float MenuDans = -1.f;\n','''	float MenuDans = -1.f;
	float ActeT = -1.f;                         // carton d'acte à l'écran : l'étape attend
	float TLimite = 0.f;                        // étape à temps limité
	bool bFigeActe = false, bActePhoto = false, bSilence = false;
'''),
])
C=H+'Private/VCHistoiresSousSysteme.cpp'
edit(C,[
 ('bool UVCHistoiresSousSysteme::ShouldCreateSubsystem(','''namespace
{
	TAutoConsoleVariable<int32> CVarImages(TEXT("vc.images.dures"), 1, TEXT("Histoires : 1 les plans les plus éprouvants, 0 leur version retenue."));

	TArray<FString> LireMemoire(const FString& F)
	{
		TArray<FString> L;
		FString T;
		TArray<TSharedPtr<FJsonValue>> V;
		if (FFileHelper::LoadFileToString(T, *F) && FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(T), V))
		{
			for (const auto& X : V) { L.Add(X->AsString()); }
		}
		return L;
	}
	void EcrireMemoire(const FString& F, const TArray<FString>& L)
	{
		TArray<TSharedPtr<FJsonValue>> V;
		for (const FString& X : L) { V.Add(MakeShared<FJsonValueString>(X)); }
		FString S;
		FJsonSerializer::Serialize(V, TJsonWriterFactory<>::Create(&S));
		FFileHelper::SaveStringToFile(S, *F, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
	const TCHAR* Romain(int32 N)
	{
		static const TCHAR* R[] = { TEXT("I"), TEXT("II"), TEXT("III"), TEXT("IV"), TEXT("V"), TEXT("VI"), TEXT("VII"), TEXT("VIII"), TEXT("IX") };
		return R[FMath::Clamp(N - 1, 0, 8)];
	}
}

bool UVCHistoiresSousSysteme::ShouldCreateSubsystem('''),
 ('''	const FString Mo = VCCle::S(C, TEXT("moment"));
	if (!Mo.IsEmpty() && (Mo == TEXT("soir")) != Nuit()) { return false; }''','''	const FString Mo = VCCle::S(C, TEXT("moment"));
	if (!Mo.IsEmpty() && (Mo == TEXT("soir")) != Nuit()) { return false; }
	const FString Im = VCCle::S(C, TEXT("images"));
	if (!Im.IsEmpty() && (Im == TEXT("dures")) != (CVarImages.GetValueOnGameThread() != 0)) { return false; }'''),
 ('''	if (!A.IsValid()) { return; }
	const FString Qui = VCCle::S(A, TEXT("qui"));''','''	if (!A.IsValid() || !Condition(A)) { return; }
	const FString Qui = VCCle::S(A, TEXT("qui"));'''),
 ('''	TActions = 0.f;
	TEtape = 0.f;
	bReussi = bEchec = false;''','''	TActions = 0.f;
	TEtape = 0.f;
	TLimite = 0.f;
	if (ActeT >= 0.f) { ActeT = -1.f; E.Voile = 0.f; if (bFigeActe) { Figer(false); } }
	bReussi = bEchec = false;'''),
 ('''	Ecrire();
	E.Objectif = Accorder(VCCle::S(Et, TEXT("objectif")));''','''	// début d'un acte : on garde de quoi le reprendre
	const TArray<TSharedPtr<FJsonValue>> Actes = VCCle::A(H.O, TEXT("actes"));
	TSharedPtr<FJsonObject> Acte;
	int32 NumeroActe = 0;
	for (int32 k = 0; k < Actes.Num(); ++k)
	{
		const TSharedPtr<FJsonObject> X = Actes[k]->AsObject();
		if (VCCle::S(X, TEXT("debut")) == Nom) { Acte = X; NumeroActe = FMath::RoundToInt(VCCle::N(X, TEXT("n"), k + 1.f)); break; }
	}
	if (Acte && !bRejouee && VCCle::S(Et, TEXT("niveau"), H.Niveau) == NiveauCourant())
	{
		P.Acte = NumeroActe;
		P.ActeEtape = Nom;
		P.ActeJoueur = P.Joueur;
		P.ActeCap = P.Cap;
		P.ActeSouvenirs = LireMemoire(DossierPartie() / TEXT("souvenirs.json")).FilterByPredicate([&H](const FString& X) { return X.StartsWith(H.Id + TEXT(".")); });
	}
	Ecrire();
	E.Objectif = Accorder(VCCle::S(Et, TEXT("objectif")));'''),
 ('''	Obj->Cfg = Et;
	Obj->Entrer(*this);''','''	Obj->Cfg = Et;
	Obj->Entrer(*this);
	if (Acte && !bRejouee)
	{
		// carton sur noir : l'étape attend qu'on l'ait lu
		const FString Sous = VCCle::S(Acte, TEXT("sous_titre"));
		Carton(FString::Printf(TEXT("Acte %s"), Romain(NumeroActe)), VCCle::S(Acte, TEXT("titre")) + (Sous.IsEmpty() ? FString() : TEXT(" — ") + Sous), 3.8f);
		ActeT = 3.8f;
		bActePhoto = false;
		E.Voile = 1.f;
		VitesseVoile = 0.f;
		bFigeActe = !bFige;
		Figer(true);
	}'''),
 ('''	Echec(Dt);
	if (TEchec < 0.f && Obj)
	{''','''	Echec(Dt);
	if (ActeT >= 0.f)
	{
		E.Voile = 1.f;
		ActeT -= Dt;
		if (ActeT < 0.f)
		{
			ActeT = -1.f;
			Devoiler(1.2f);
			if (bFigeActe) { Figer(false); }
		}
	}
	else if (TEchec < 0.f && Obj)
	{'''),
 ('''			Obj->Tick(*this, Dt);
			if (bReussi && Obj) { bReussi = false; SuiteEtape(); }''','''			Obj->Tick(*this, Dt);
			// « limite » : ne rien faire mène ailleurs (issue « temps »)
			if (const float Lim = Obj ? VCCle::N(Obj->Cfg, TEXT("limite"), 0.f) : 0.f; Lim > 0.f && !bReussi)
			{
				TLimite += Dt;
				const FString Nom = VCCle::S(Obj->Cfg, TEXT("limite_nom"));
				if (!Nom.IsEmpty()) { Jauge(FMath::Clamp(1.f - TLimite / Lim, 0.f, 1.f), Accorder(Nom)); }
				if (TLimite >= Lim) { Jauge(-1.f, FString()); bReussi = true; IssueReussite = TEXT("temps"); }
			}
			if (bReussi && Obj) { bReussi = false; SuiteEtape(); }'''),
 ('''		P.Etat = TEXT("en_cours");
		P.Etape = VCCle::S(H.O, TEXT("debut"));''','''		P.Etat = TEXT("en_cours");
		P.Etape = VCCle::S(H.O, TEXT("debut"));
		P.Acte = 0;
		P.ActeEtape.Reset();
		P.ActeSouvenirs.Reset();'''),
 ('''	Suivie.Reset();
	Ecrire();
	Quitter(true);
	if (bVersMenu)''','''	{
		// « fini.<id>.… » : copie des choix, gardée quand on rejoue, remplacée à la fin suivante
		const FString Id = Liste[Active].Id, F = DossierPartie() / TEXT("souvenirs.json"), Pf = TEXT("fini.") + Id;
		TArray<FString> Mem = LireMemoire(F);
		Mem.RemoveAll([&Pf](const FString& X) { return X == Pf || X.StartsWith(Pf + TEXT(".")); });
		const TArray<FString> Ici = Mem.FilterByPredicate([&Id](const FString& X) { return X.StartsWith(Id + TEXT(".")); });
		Mem.Add(Pf);
		if (!Fin.IsEmpty()) { Mem.AddUnique(Pf + TEXT(".fin.") + Fin); }
		for (const FString& X : Ici) { Mem.AddUnique(TEXT("fini.") + X); }
		EcrireMemoire(F, Mem);
		if (UVCDialogueSousSysteme* D = UVCDialogueSousSysteme::Obtenir(Monde())) { D->RecitFichierSouvenirs(F); }
	}
	Suivie.Reset();
	Ecrire();
	Quitter(true);
	if (bVersMenu)'''),
 ('''			X.Cap = VCCle::N(P, TEXT("cap"), 0.f);
		}''','''			X.Cap = VCCle::N(P, TEXT("cap"), 0.f);
			X.Acte = FMath::RoundToInt(VCCle::N(P, TEXT("acte"), 0.f));
			X.ActeEtape = VCCle::S(P, TEXT("acte_etape"));
			Vec3(VCCle::A(P, TEXT("acte_joueur")), X.ActeJoueur);
			X.ActeCap = VCCle::N(P, TEXT("acte_cap"), 0.f);
			P->TryGetStringArrayField(TEXT("acte_souvenirs"), X.ActeSouvenirs);
		}'''),
 ('''		H->SetObjectField(K.Key, P);''','''		if (K.Value.Acte > 0)
		{
			TArray<TSharedPtr<FJsonValue>> Aj, Am;
			for (const double V : { K.Value.ActeJoueur.X, K.Value.ActeJoueur.Y, K.Value.ActeJoueur.Z }) { Aj.Add(MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V))); }
			for (const FString& X : K.Value.ActeSouvenirs) { Am.Add(MakeShared<FJsonValueString>(X)); }
			P->SetNumberField(TEXT("acte"), K.Value.Acte);
			P->SetStringField(TEXT("acte_etape"), K.Value.ActeEtape);
			P->SetArrayField(TEXT("acte_joueur"), Aj);
			P->SetNumberField(TEXT("acte_cap"), FMath::RoundToFloat(K.Value.ActeCap));
			P->SetArrayField(TEXT("acte_souvenirs"), Am);
		}
		H->SetObjectField(K.Key, P);'''),
 ('''void UVCHistoiresSousSysteme::Abandonner(int32 i)''','''FString UVCHistoiresSousSysteme::ActeDe(const FVCHistoire& H) const
{
	const FVCPartie* P = Parties.Find(H.Id);
	if (!P || P->Acte <= 0) { return FString(); }
	int32 Total = 0;
	FString Titre;
	const TArray<TSharedPtr<FJsonValue>> Actes = VCCle::A(H.O, TEXT("actes"));
	for (int32 k = 0; k < Actes.Num(); ++k)
	{
		const TSharedPtr<FJsonObject> X = Actes[k]->AsObject();
		Total = FMath::Max(Total, FMath::RoundToInt(VCCle::N(X, TEXT("n"), k + 1.f)));
		if (VCCle::S(X, TEXT("debut")) == P->ActeEtape) { Titre = VCCle::S(X, TEXT("titre")); }
	}
	return Total ? FString::Printf(TEXT("Acte %d sur %d — %s"), P->Acte, Total, *Titre) : FString();
}

void UVCHistoiresSousSysteme::ReprendreActe(int32 i)
{
	if (!Liste.IsValidIndex(i)) { return; }
	const FString Id = Liste[i].Id;
	const FVCPartie* P0 = Parties.Find(Id);
	if (!P0 || P0->ActeEtape.IsEmpty() || !Liste[i].Etape(P0->ActeEtape).IsValid()) { return; }
	FermerCarnet();
	Decouvertes.Reset();
	Quitter(true);
	M->Vider();
	FVCPartie& P = Parties.FindOrAdd(Id);
	// les choix faits après le début de l'acte sont oubliés
	const FString F = DossierPartie() / TEXT("souvenirs.json");
	TArray<FString> Mem = LireMemoire(F);
	Mem.RemoveAll([&Id](const FString& X) { return X.StartsWith(Id + TEXT(".")); });
	Mem.Append(P.ActeSouvenirs);
	EcrireMemoire(F, Mem);
	P.Etat = TEXT("en_cours");
	P.Etape = P.ActeEtape;
	P.Joueur = P.ActeJoueur;
	P.Cap = P.ActeCap;
	Demarrer(i, false, true);
}

void UVCHistoiresSousSysteme::Abandonner(int32 i)'''),
 ('''	for (const FString& Id : M->Ids()) { if (const FVCActeur* A = M->Trouver(Id); A && A->A.IsValid()) { Q.AddIgnoredActor(A->A.Get()); } }''','''	for (const FString& Id : M->Ids()) { if (const FVCActeur* A = M->Trouver(Id); A && A->A.IsValid() && !A->bBloque) { Q.AddIgnoredActor(A->A.Get()); } }'''),
])
s=lire(C)
m=re.search(r'void UVCHistoiresSousSysteme::Initialize\(FSubsystemCollectionBase& Collection\)\s*\{\n',s)
edit(C,[(m.group(0), m.group(0)+'''	int32 Dures = 1;
	if (FParse::Value(FCommandLine::Get(), TEXT("-VCImagesDures="), Dures)) { CVarImages->Set(Dures, ECVF_SetByCommandline); }
''')])
# présents conditionnels : « si », « sauf », « images » sur une place
s=lire(C)
m=re.search(r'TSharedPtr<FJsonObject> UVCHistoiresSousSysteme::Presents\(const FString& Etape, int32 Profondeur\) const\n\{.*?\n\}\n',s,re.S)
corps=m.group(0)
assert corps.count('return ')>=1
print(corps)
edit(H+'Private/Objectifs/VCObjCinema.cpp',[
 ('''			Plans = VCCle::A(Cfg, TEXT("plans"));
			Actions.Ajouter(Cfg);''','''			// plans dont les conditions sont remplies ; images dures coupées : les clés de « sobre » remplacent celles du plan
			TSharedPtr<FJsonObject> Sobres = MakeShared<FJsonObject>();
			Sobres->SetStringField(TEXT("images"), TEXT("sobres"));
			const bool bSobre = J.Condition(Sobres);
			Plans.Reset();
			for (const TSharedPtr<FJsonValue>& V : VCCle::A(Cfg, TEXT("plans")))
			{
				const TSharedPtr<FJsonObject> O = V->AsObject();
				if (!O.IsValid() || !J.Condition(O)) { continue; }
				const TSharedPtr<FJsonObject> Retenu = VCCle::Obj(O, TEXT("sobre"));
				if (!bSobre || !Retenu) { Plans.Add(V); continue; }
				TSharedPtr<FJsonObject> F = MakeShared<FJsonObject>();
				for (const auto& K : O->Values) { F->SetField(FString(K.Key), K.Value); }
				for (const auto& K : Retenu->Values) { F->SetField(FString(K.Key), K.Value); }
				Plans.Add(MakeShared<FJsonValueObject>(F));
			}
			Actions.Ajouter(Cfg);'''),
])
edit(H+'Private/Objectifs/VCObjMouvement.cpp',[
 ('''				for (int32 k = I; k < Trace.P.Num(); ++k) { P.Add(Trace.P[k]); }''','''				// un poursuivant « décor » (barque) suit le sillage en restant à sa hauteur
				const bool bDecor = A->Genre == FVCActeur::EGenre::Decor;
				for (int32 k = I; k < Trace.P.Num(); ++k) { P.Add(bDecor ? FVector(Trace.P[k].X, Trace.P[k].Y, A->P.Z) : Trace.P[k]); }'''),
])
E=H+'Private/VCEssai.cpp'
edit(E,[
 ('''	if (i == INDEX_NONE) { Sortir(TEXT("histoire inconnue")); return; }''','''	if (i == INDEX_NONE) { Sortir(TEXT("histoire inconnue")); return; }
	if (ActeT >= 0.f)
	{
		if (ActeT < 1.6f && !bActePhoto) { EssaiPhoto(IdEtape + TEXT("_acte")); bActePhoto = true; }
		return;
	}'''),
 ('if (Horloge > 1500.0)','if (Horloge > 3600.0)'),
 ('''				if (EssaiTLigne > 2.2f)
				{
					const int32 C = EssaiChoix.IsValidIndex(IChoix) ? EssaiChoix[IChoix] : 0;
					++IChoix;
					D->RecitChoisir(FMath::Clamp(C, 0, N - 1));
				}
			}
			else
			{''','''				if (EssaiTLigne > 2.2f)
				{
					const int32 C = EssaiChoix.IsValidIndex(IChoix) ? EssaiChoix[IChoix] : 0;
					// 9 : ne rien répondre (au bout de 30 s sans limite de temps, on répond quand même)
					if (C == 9 && EssaiTLigne < 30.f) { if (!bSilence) { bSilence = true; Journal(TEXT("  essai : silence")); } }
					else { ++IChoix; bSilence = false; D->RecitChoisir(FMath::Clamp(C == 9 ? 0 : C, 0, N - 1)); }
				}
			}
			else
			{
				if (bSilence) { bSilence = false; ++IChoix; }'''),
])
edit(H+'Private/VCEcran.cpp',[
 ('''				if (Etat == TEXT("en cours")) { Ombre(T, TEXT("Suppr  ·  Abandonner"), Xd, 904, 21, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f); }''','''				if (Etat == TEXT("en cours")) { Ombre(T, TEXT("Suppr  ·  Abandonner"), Xd, 904, 21, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f); }
				if (const FString Acte = S->ActeDe(X); !Acte.IsEmpty())
				{
					Ombre(T, Acte, Xd, 812, 21, OR, 0.f, true);
					Ombre(T, TEXT("R  ·  Reprendre cet acte depuis son début"), Xd, 946, 21, VCCouleur::Creme.CopyWithNewOpacity(0.75f), 0.f);
				}'''),
 ('''			else if (K == EKeys::Delete || K == EKeys::BackSpace || K == EKeys::Gamepad_FaceButton_Top) { S->Abandonner(Sel); }''','''			else if (K == EKeys::Delete || K == EKeys::BackSpace || K == EKeys::Gamepad_FaceButton_Top) { S->Abandonner(Sel); }
			else if (K == EKeys::R || K == EKeys::Gamepad_FaceButton_Left) { S->ReprendreActe(Sel); }'''),
])
M=H+'Private/VCMonde.cpp'
edit(M,[
 ('''		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetupAttachment(Hote->GetRootComponent());
		C->RegisterComponent();
		FVector Ech(''','''		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		C->SetupAttachment(Hote->GetRootComponent());
		C->RegisterComponent();
		if (VCCle::B(Q, TEXT("collision")) || VCCle::B(A.Def, TEXT("collision"))) { C->SetCollisionProfileName(TEXT("BlockAll")); A.bBloque = true; }
		FVector Ech('''),
 ('''			UPointLightComponent* L = NewObject<UPointLightComponent>(Hote, NAME_None, RF_Transient);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(Hote->GetRootComponent());
			L->RegisterComponent();''','''			// « cone » : projecteur (demi-angle en degrés, orienté par « rot ») ; « ombres » ; « vacille » 0..1
			const float Cone = VCCle::N(Q, TEXT("cone"), 0.f);
			UPointLightComponent* L = Cone > 0.f ? NewObject<USpotLightComponent>(Hote, NAME_None, RF_Transient) : NewObject<UPointLightComponent>(Hote, NAME_None, RF_Transient);
			L->SetMobility(EComponentMobility::Movable);
			L->SetupAttachment(Hote->GetRootComponent());
			L->RegisterComponent();
			if (USpotLightComponent* Sp = Cast<USpotLightComponent>(L)) { Sp->SetOuterConeAngle(Cone); Sp->SetInnerConeAngle(Cone * 0.6f); Sp->SetRelativeRotation(Rot); }'''),
 ('''			L->SetCastShadows(false);
			L->SetRelativeLocation(P);''','''			L->SetCastShadows(VCCle::B(Q, TEXT("ombres")));
			L->SetRelativeLocation(P);
			if (const float V = VCCle::N(Q, TEXT("vacille"), 0.f); V > 0.f) { Vacillantes.Add({ L, L->Intensity, FMath::Clamp(V, 0.f, 1.f) }); }'''),
])
s=lire(M)
m=re.search(r'void FVCMonde::Tick\(float Dt, const FVector& Joueur\)\s*\{\n',s)
inc='#include "Components/PointLightComponent.h"\n'
edit(M,[(m.group(0), m.group(0)+'''	// lampes qui vacillent : bougie, néon qui lâche
	Horloge += Dt;
	for (int32 i = Vacillantes.Num() - 1; i >= 0; --i)
	{
		const FVacille& V = Vacillantes[i];
		if (!V.L.IsValid()) { Vacillantes.RemoveAtSwap(i); continue; }
		const float B = 0.5f + 0.5f * FMath::PerlinNoise1D(Horloge * 7.f + i * 13.7f) - 1.4f * FMath::Max(0.f, FMath::PerlinNoise1D(Horloge * 2.3f + i * 5.1f) - 0.35f);
		V.L->SetIntensity(V.Base * FMath::Max(0.02f, 1.f - V.Force + V.Force * 2.f * B));
	}
'''),(inc, inc+'#include "Components/SpotLightComponent.h"\n')])
edit(H+'Private/VCMonde.h',[
 ('	TMap<FString, TStrongObjectPtr<UObject>> Charges;\n','''	TMap<FString, TStrongObjectPtr<UObject>> Charges;
	struct FVacille { TWeakObjectPtr<class UPointLightComponent> L; float Base = 0.f, Force = 0.f; };
	TArray<FVacille> Vacillantes;
	float Horloge = 0.f;
'''),
])
edit('VCReglages/Source/VCReglages/Private/VCReglagesSousSysteme.cpp',[
 ('''	Cv(TEXT("boussole"), TEXT("Boussole"),''','''	Cv(TEXT("images_dures"), TEXT("Images dures (histoires)"), TEXT("vc.images.dures"), OuiNon, X, X, X,
	   TEXT("Oui : les histoires montrent leurs plans les plus éprouvants. Non : les mêmes scènes, en version retenue."));
	Cv(TEXT("boussole"), TEXT("Boussole"),'''),
])
