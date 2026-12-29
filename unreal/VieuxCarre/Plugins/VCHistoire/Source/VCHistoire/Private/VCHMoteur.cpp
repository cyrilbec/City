// Cœur du moteur d'histoire. Une image = FVCHMoteur::Avancer, dans l'ordre 2.5 de docs/histoire/dernieres_peaux/P2_IMPLEMENTATION.md.
#include "VCHMoteur.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"

namespace
{
	const FName N_Traineau(TEXT("traineau")), N_Debout(TEXT("debout")), N_ATerre(TEXT("a_terre")), N_Carabine(TEXT("carabine")), N_Raquettes(TEXT("raquettes")), N_Toby(TEXT("toby"));
	const FName A_Reste(TEXT("reste")), A_Va(TEXT("va")), A_Suit(TEXT("suit")), A_Mene(TEXT("mene")), A_Attelage(TEXT("attelage")), A_Riposte(TEXT("riposte")), A_Gaffe(TEXT("gaffe")),
		A_Abri(TEXT("abri")), A_Repart(TEXT("repart")), A_TireHaut(TEXT("tire_haut")), A_Disparait(TEXT("disparait"));

	float CapVers(const FVector2D& D) { return FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)); }
	FVector2D Dir(float Cap) { const float R = FMath::DegreesToRadians(Cap); return FVector2D(FMath::Cos(R), FMath::Sin(R)); }

	double Longueur(const TArray<FVector2D>& L) { double S = 0; for (int32 i = 1; i < L.Num(); ++i) { S += FVector2D::Distance(L[i - 1], L[i]); } return S; }
	/** Abscisse du point de la ligne le plus proche ; Ecart : distance à la ligne. */
	double Projeter(const TArray<FVector2D>& L, const FVector2D& X, double& Ecart)
	{
		double S = 0, Mieux = 0;
		Ecart = 1e12;
		for (int32 i = 1; i < L.Num(); ++i)
		{
			const FVector2D U = L[i] - L[i - 1];
			const double N = U.Size(), t = N > 0 ? FMath::Clamp(FVector2D::DotProduct(X - L[i - 1], U) / (N * N), 0.0, 1.0) : 0.0;
			const double D = FVector2D::Distance(X, L[i - 1] + U * t);
			if (D < Ecart) { Ecart = D; Mieux = S + t * N; }
			S += N;
		}
		return Mieux;
	}
	FVector2D PointA(const TArray<FVector2D>& L, double S)
	{
		for (int32 i = 1; i < L.Num(); ++i)
		{
			const double N = FVector2D::Distance(L[i - 1], L[i]);
			if (S <= N) { return FMath::Lerp(L[i - 1], L[i], N > 0 ? FMath::Max(S, 0.0) / N : 0.0); }
			S -= N;
		}
		return L.Num() ? L.Last() : FVector2D::ZeroVector;
	}
	bool DansPolygone(const TArray<FVector2D>& L, const FVector2D& X)
	{
		bool b = false;
		for (int32 i = 0, j = L.Num() - 1; i < L.Num(); j = i++)
		{
			if ((L[i].Y > X.Y) != (L[j].Y > X.Y) && X.X < (L[j].X - L[i].X) * (X.Y - L[i].Y) / (L[j].Y - L[i].Y) + L[i].X) { b = !b; }
		}
		return b;
	}
	double HorsPolygone(const TArray<FVector2D>& L, const FVector2D& X)
	{
		if (DansPolygone(L, X)) { return 0.0; }
		TArray<FVector2D> F = L;
		F.Add(L[0]);
		double D;
		Projeter(F, X, D);
		return D;
	}
	bool Evenementiel(const FVCHSignal& S)
	{
		if (S.Sorte == EVCHSignal::Tir || S.Sorte == EVCHSignal::Coup || S.Sorte == EVCHSignal::Choix) { return true; }
		if (S.Sorte == EVCHSignal::Geste) { return S.Fois == 0; }
		return S.De.ContainsByPredicate([](const FVCHSignal& X) { return Evenementiel(X); });
	}
	FName Cle(FName E, FName Pas) { return FName(*(E.ToString() + TEXT(".") + Pas.ToString())); }
}

FVCHMoteur::FVCHMoteur(const FVCHPartie& InP, IVCHMonde& InM) : P(InP), Monde(InM)
{
	for (const FVCHFiche& F : P.Acteurs) { Acteurs.AddDefaulted_GetRef().Fiche = &F; }
}

// ------------------------------------------------------------------ parties, reprises, sauvegarde

void FVCHMoteur::Vider()
{
	Drapeaux.Empty(); Evts.Empty(); Prochains.Empty(); Photo.Empty(); TEtapes.Empty(); Regards.Empty(); Ordre.Empty(); ReglesAvant.Empty();
	Dialogs.Empty(); File.Empty(); Airs.Empty(); ChoixAffiches.Empty(); ChoixIds.Empty();
	Rang = INDEX_NONE; ScriptM = nullptr; TScript = -1.0; Film = FVCHFilm(); EnVoix = nullptr; Borne.Empty(); FinBorne = -1.0; VoixQui = NAME_None; VoixTexte.Empty(); Lettre.Empty();
	EnCours = nullptr; Invite = nullptr; bReussi = false; bMarcheRelachee = false; Verrou = SansCourse = 0.0;
	ProchainTir = ProchainCoup = 0.0; TRecharge = -1.0; ArmeSlighPrete = 0.0; CoupsDeFeu = 0; bFusilVide = false; bArmeLevee = false;
	bPorteOuverte = bTraineauVisible = bTraineauRoule = false;
	Posture = N_Debout;
	for (FVCHActeur& A : Acteurs)
	{
		const FVCHFiche* F = A.Fiche;
		A = FVCHActeur();
		A.Fiche = F;
		A.Posture = F->Posture;
		if (const FVector2D* X = P.Points.Find(F->XY)) { A.XY = *X; }
		if (const FVector2D* R = P.Points.Find(F->Regarde)) { A.Cap = CapVers(*R - A.XY); }
		if (F->bCap) { A.Cap = F->Cap; }
	}
}

void FVCHMoteur::Neuve()
{
	S = FVCHEtat();
	S.Objets = P.Objets;
	for (const FVCHPiege& X : P.Pieges) { S.Pieges.Add(X.Etat); }
	S.Chargees = int32(P.Regle(TEXT("carabine.cartouches_chargees"), 6)); S.Reserve = int32(P.Regle(TEXT("carabine.cartouches_reserve"), 14));
	S.Traineau = LePoint(P.TraineauDepart);
	T = 0.0; TChute = -1.0; bFini = false;
	Vider();
	OuvrirQuete(0);
	Fins();
	if (const FVCHEtape* E = Courante()) { Placer(*E, true); }
}

bool FVCHMoteur::Depart(FName Vise)
{
	Neuve();
	Vider();
	for (int32 q = 0; q < P.Quetes.Num(); ++q)
	{
		const FVCHQuete& Q = P.Quetes[q];
		OuvrirQuete(q);
		for (const FVCHEtape& E : Q.Etapes)
		{
			if (E.Id == Vise)
			{
				Fins();                              // issues déjà méritées (Toby marche devant, par exemple)
				Commencer(E, true);
				Placer(E, true);
				return true;
			}
			S.Commencees.Add(E.Id);
			S.Faits.Add(E.Id);
			for (const FName N : E.Faits) { S.Faits.Add(N); }
			for (const FVCHPas& X : E.Pas) { S.PasFaits.Add(Cle(E.Id, X.Id)); for (const FName N : X.Lances) { S.Faits.Add(N); } }
			for (const FVCHParole& X : E.Paroles) { S.Dites.Add(X.Id); }
			if (!E.bViolente) { for (const FVCHGeste& G : E.Gestes) { if (!G.bAuto) { Appliquer(G.Effets); } } }
		}
		S.Faits.Add(Q.Id);
	}
	return false;
}

void FVCHMoteur::OuvrirQuete(int32 q)
{
	S.Quete = P.Quetes[q].Id;
	S.Commencees.Empty(); S.Comptes.Empty(); S.PasFaits.Empty(); S.Dites.Empty(); S.IssuesPrises.Empty();
	Drapeaux.Empty();
	Noter(FString::Printf(TEXT("quête %s"), *S.Quete.ToString()));
}

const FVCHQuete* FVCHMoteur::Quete() const { return P.Quetes.FindByPredicate([this](const FVCHQuete& Q) { return Q.Id == S.Quete; }); }

const FVCHEtape* FVCHMoteur::Etape(FName Id) const
{
	const FVCHQuete* Q = Quete();
	return Q ? Q->Etapes.FindByPredicate([Id](const FVCHEtape& E) { return E.Id == Id; }) : nullptr;
}

const FVCHEtape* FVCHMoteur::Courante() const { return S.Commencees.Num() ? Etape(S.Commencees.Last()) : nullptr; }

FString FVCHMoteur::Phrase() const { const FVCHEtape* E = Courante(); return E ? E->Objectif : P.Textes.FindRef(TEXT("defaut")); }

void FVCHMoteur::Commencer(const FVCHEtape& E, bool bEnregistre)
{
	const FVCHEtape* Avant = Courante();
	S.Commencees.AddUnique(E.Id);
	TEtapes.Add(E.Id, T);
	Noter(FString::Printf(TEXT("étape %s « %s »"), *E.Id.ToString(), *E.Titre));
	for (const FName L : E.Lances) { Lancer(L); }
	if (bEnregistre && !(Avant && Avant->bViolente && !S.Faits.Contains(Avant->Id))) { Sauver(); }
}

void FVCHMoteur::Placer(const FVCHEtape& E, bool bAuPoint)
{
	const FVCHReprise& R = E.Reprise;
	for (const FName D : R.Drapeaux) { Drapeaux.Add(D); }
	for (const FName D : R.Dites) { S.Dites.Add(D); }
	for (const auto& G : R.Gestes) { int32& C = S.Comptes.FindOrAdd(G.Key); C = FMath::Max(C, G.Value); }
	if (!R.Moment.IsNone()) { Lancer(R.Moment); }
	for (const auto& X : R.Etats)
	{
		MettreEtat(X.Key, X.Value);
		// l'acteur est déjà où son état le mène
		FVCHActeur* A = Acteur(X.Key);
		if (A && A->Role)
		{
			const FVCHAgit& G = A->Role->Etats[A->Etat].Agit;
			if (!G.Point.IsNone()) { A->XY = LePoint(G.Point); } else if (G.Sorte == A_Suit) { A->XY = LePoint(R.Point) + FVector2D(1.5, 1.0); }
			if (X.Value == TEXT("appentis_fin")) { bPorteOuverte = true; }
		}
	}
	for (const auto& X : R.Places) { if (FVCHActeur* A = Acteur(X.Key)) { A->XY = LePoint(X.Value) + FVector2D(-1.2, 0.3); } }
	if (bAuPoint)
	{
		Posture = R.Posture;
		Monde.PlacerHeros(R.bXY ? R.XY : LePoint(R.Point), R.Cap);
	}
	HerosAvant = Monde.Heros();
	Presences();
}

void FVCHMoteur::Reprendre()
{
	const FString J = Dernier;
	Lire(J);
}

void FVCHMoteur::Sauver()
{
	Dernier = Ecrire();
	Monde.Enregistrer(Dernier);
}

FString FVCHMoteur::Ecrire() const
{
	const TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	auto Liste = [](const auto& L) { TArray<TSharedPtr<FJsonValue>> R; for (const auto& X : L) { R.Add(MakeShared<FJsonValueString>(LexToString(X))); } return R; };
	auto XY = [](const FVector2D& V) { return TArray<TSharedPtr<FJsonValue>>{ MakeShared<FJsonValueNumber>(V.X), MakeShared<FJsonValueNumber>(V.Y) }; };
	O->SetNumberField(TEXT("format"), 1);
	const TSharedRef<FJsonObject> V = MakeShared<FJsonObject>();
	for (const auto& X : S.Vars) { if (P.Sauvegardees.Contains(X.Key)) { V->SetStringField(X.Key.ToString(), X.Value); } }
	O->SetObjectField(TEXT("variables"), V);
	O->SetArrayField(TEXT("morts"), Liste(S.Morts));
	O->SetArrayField(TEXT("faits"), Liste(S.Faits));
	O->SetArrayField(TEXT("savoirs"), Liste(S.Savoirs));
	const TSharedRef<FJsonObject> Ob = MakeShared<FJsonObject>();
	for (const auto& X : S.Objets)
	{
		const TSharedRef<FJsonObject> Y = MakeShared<FJsonObject>();
		Y->SetStringField(TEXT("etat"), X.Value.Etat);
		Y->SetStringField(TEXT("chez"), X.Value.Chez.IsNone() ? FString() : X.Value.Chez.ToString());
		if (X.Value.bXY) { Y->SetArrayField(TEXT("xy"), XY(X.Value.XY)); }
		Ob->SetObjectField(X.Key.ToString(), Y);
	}
	O->SetObjectField(TEXT("objets"), Ob);
	O->SetArrayField(TEXT("pieges"), Liste(S.Pieges));
	O->SetArrayField(TEXT("ceinture"), Liste(S.Ceinture));
	O->SetNumberField(TEXT("chargees"), S.Chargees);
	O->SetNumberField(TEXT("reserve"), S.Reserve);
	O->SetArrayField(TEXT("traineau"), XY(S.Traineau));
	O->SetBoolField(TEXT("traineau_parti"), S.bTraineauParti);
	O->SetStringField(TEXT("quete"), S.Quete.ToString());
	O->SetArrayField(TEXT("commencees"), Liste(S.Commencees));
	const TSharedRef<FJsonObject> C = MakeShared<FJsonObject>();
	for (const auto& X : S.Comptes) { C->SetNumberField(X.Key.ToString(), X.Value); }
	O->SetObjectField(TEXT("gestes"), C);
	O->SetArrayField(TEXT("pas"), Liste(S.PasFaits));
	O->SetArrayField(TEXT("dites"), Liste(S.Dites));
	O->SetArrayField(TEXT("issues"), Liste(S.IssuesPrises));
	FString R;
	const TSharedRef<TJsonWriter<>> W = TJsonWriterFactory<>::Create(&R);
	FJsonSerializer::Serialize(O, W);
	return R;
}

bool FVCHMoteur::Lire(const FString& Json)
{
	TSharedPtr<FJsonObject> O;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), O) || !O.IsValid() || !O->HasField(TEXT("quete"))) { return false; }
	FVCHEtat N;
	auto Noms = [&O](const TCHAR* K) { TArray<FString> R; O->TryGetStringArrayField(K, R); return R; };
	auto XY = [](const TSharedPtr<FJsonObject>& Q, const TCHAR* K) { const auto& L = Q->GetArrayField(K); return FVector2D(L[0]->AsNumber(), L[1]->AsNumber()); };
	for (const auto& X : O->GetObjectField(TEXT("variables"))->Values) { N.Vars.Add(FName(*FString(X.Key)), X.Value->AsString()); }
	for (const FString& X : Noms(TEXT("morts"))) { N.Morts.Add(FName(*X)); }
	for (const FString& X : Noms(TEXT("faits"))) { N.Faits.Add(FName(*X)); }
	for (const FString& X : Noms(TEXT("savoirs"))) { N.Savoirs.Add(X); }
	N.Objets = P.Objets;
	for (const auto& X : O->GetObjectField(TEXT("objets"))->Values)
	{
		const TSharedPtr<FJsonObject> Q = X.Value->AsObject();
		FVCHObjet& B = N.Objets.FindOrAdd(FName(*FString(X.Key)));
		const FString C = Q->GetStringField(TEXT("chez"));
		B.Etat = Q->GetStringField(TEXT("etat")); B.Chez = C.IsEmpty() ? NAME_None : FName(*C); B.bXY = Q->HasField(TEXT("xy"));
		if (B.bXY) { B.XY = XY(Q, TEXT("xy")); }
	}
	for (const FString& X : Noms(TEXT("pieges"))) { N.Pieges.Add(FName(*X)); }
	N.Ceinture = Noms(TEXT("ceinture"));
	N.Chargees = int32(O->GetNumberField(TEXT("chargees"))); N.Reserve = int32(O->GetNumberField(TEXT("reserve")));
	N.Traineau = XY(O, TEXT("traineau")); N.bTraineauParti = O->GetBoolField(TEXT("traineau_parti"));
	N.Quete = FName(*O->GetStringField(TEXT("quete")));
	for (const FString& X : Noms(TEXT("commencees"))) { N.Commencees.Add(FName(*X)); }
	for (const auto& X : O->GetObjectField(TEXT("gestes"))->Values) { N.Comptes.Add(FName(*FString(X.Key)), int32(X.Value->AsNumber())); }
	for (const FString& X : Noms(TEXT("pas"))) { N.PasFaits.Add(FName(*X)); }
	for (const FString& X : Noms(TEXT("dites"))) { N.Dites.Add(FName(*X)); }
	for (const FString& X : Noms(TEXT("issues"))) { N.IssuesPrises.Add(FName(*X)); }
	if (N.Pieges.Num() != P.Pieges.Num() || !P.Quetes.ContainsByPredicate([&N](const FVCHQuete& Q) { return Q.Id == N.Quete; })) { return false; }
	S = MoveTemp(N);
	Dernier = Json;
	bFini = false;
	Vider();
	for (const FName E : S.Commencees)
	{
		TEtapes.Add(E, T);
		if (const FVCHEtape* X = Etape(E); X && !(X->bViolente && S.Faits.Contains(E))) { for (const FName L : X->Lances) { Lancer(L); } }
	}
	if (const FVCHEtape* E = Courante()) { Placer(*E, true); }
	Noter(TEXT("reprise"));
	return true;
}

// ------------------------------------------------------------------ positions, signaux, conditions, effets

FVector2D FVCHMoteur::LePoint(FName N) const
{
	if (N == N_Traineau) { return S.Traineau; }
	if (N == P.Heros) { return Monde.Heros(); }
	if (const FVCHActeur* A = Acteur(N)) { return A->XY; }
	return P.Points.FindRef(N);
}

bool FVCHMoteur::Position(FName Qui, FVector2D& XY) const
{
	if (Qui == P.Heros) { XY = Monde.Heros(); return true; }
	const FVCHActeur* A = Acteur(Qui);
	if (!A || !A->bPresent || S.Morts.Contains(Qui) || (A->Role && A->Role->Etats[A->Etat].Agit.Sorte == A_Disparait)) { return false; }
	XY = A->XY;
	return true;
}

bool FVCHMoteur::Dedans(const FVector2D& XY, FName Contour) const { const TArray<FVector2D>* L = P.Contours.Find(Contour); return L && DansPolygone(*L, XY); }
const FVCHBatiment* FVCHMoteur::Batiment(const FVector2D& XY) const { return P.Batiments.FindByPredicate([&XY](const FVCHBatiment& B) { return B.Boite.IsInside(XY); }); }

FName FVCHMoteur::EtatDe(FName Qui) const
{
	const FVCHActeur* A = Acteur(Qui);
	return A && A->Role && !S.Morts.Contains(Qui) ? A->Role->Etats[A->Etat].Id : NAME_None;
}

bool FVCHMoteur::Vrai(const FVCHSignal& Sg, double T0, float Ref)
{
	auto Vu = [&](auto F) { return Evts.ContainsByPredicate(F); };
	switch (Sg.Sorte)
	{
	case EVCHSignal::Distance:
	case EVCHSignal::Arrivee:
	{
		FVector2D A, B;
		if (!Position(Sg.Qui.IsNone() ? P.Heros : Sg.Qui, A)) { return false; }
		if (Sg.Cible.IsNone()) { B = LePoint(Sg.Point); } else if (!Position(Sg.Cible, B)) { return false; }
		const double D = FVector2D::Distance(A, B);
		return Sg.Sorte == EVCHSignal::Arrivee ? D <= Sg.M : Sg.bPlus ? D > Sg.M : D < Sg.M;
	}
	case EVCHSignal::Rapproche:
	{
		FVector2D A, B;
		return Position(Sg.Qui, A) && Position(Sg.Cible, B) && FVector2D::Distance(A, B) < Ref - Sg.M;
	}
	case EVCHSignal::Zone:
	{
		FVector2D A;
		return Position(Sg.Qui, A) && Dedans(A, Sg.Nom) != Sg.bInverse;
	}
	case EVCHSignal::ArmeLevee:
	{
		FVector2D A;
		bool b = bArmeLevee && Position(Sg.Cible, A);
		if (b && !EnFilm()) { b = FVector2D::Distance(A, Monde.Heros()) < Sg.M && Monde.Vise(Sg.Cible, 5.f); }
		return b != Sg.bInverse;
	}
	case EVCHSignal::Tir: return Vu([&](const FEvt& E) { return E.Sorte == Sg.Sorte && E.Qui == Sg.Qui && (Sg.Cible.IsNone() || E.Cible == Sg.Cible); });
	case EVCHSignal::Coup: return Vu([&](const FEvt& E) { return E.Sorte == Sg.Sorte && E.Qui == Sg.Qui && E.Cible == Sg.Cible; });
	case EVCHSignal::Geste: return Sg.Fois > 0 ? S.Comptes.FindRef(Sg.Nom) >= Sg.Fois : Vu([&](const FEvt& E) { return E.Sorte == Sg.Sorte && E.Nom == Sg.Nom; });
	case EVCHSignal::Choix: return Vu([&](const FEvt& E) { return E.Sorte == Sg.Sorte && E.Nom == Sg.Nom; });
	case EVCHSignal::Replique: return S.Dites.Contains(Sg.Nom);
	case EVCHSignal::Etat: return Photo.FindRef(Sg.Qui) == Sg.Nom && !S.Morts.Contains(Sg.Qui);
	case EVCHSignal::Mort: return S.Morts.Contains(Sg.Qui) != Sg.bInverse;
	case EVCHSignal::Attente: return T - T0 >= Sg.M;
	case EVCHSignal::Issue: return !IssueAtteinte().IsNone() && Sg.Issues.Contains(IssueAtteinte());
	case EVCHSignal::Partis:
		for (const FVCHPresence& X : P.Presences)
		{
			if (S.Faits.Contains(X.Etape)) { continue; }
			for (const FName N : X.Acteurs)
			{
				const FVCHActeur* A = Acteur(N);
				if (!S.Morts.Contains(N) && !(A && A->Role && A->Role->Etats[A->Etat].Agit.Sorte == A_Disparait)) { return false; }
			}
		}
		return true;
	case EVCHSignal::Drapeau: return Drapeaux.Contains(Sg.Nom) != Sg.bInverse;
	case EVCHSignal::Regard:
	{
		const FVector2D X = LePoint(Sg.Point);
		if (FVector2D::Distance(X, Monde.Heros()) > P.Regle(TEXT("regard_portee_m"), 400.f) || !Monde.Regarde(X, 10.f, true)) { Regards.Remove(Sg.Point); return false; }
		return T - Regards.FindOrAdd(Sg.Point, T) >= 0.5;
	}
	case EVCHSignal::FinDe: return S.Faits.Contains(Sg.Nom);
	case EVCHSignal::Un: { bool b = false; for (const FVCHSignal& X : Sg.De) { b |= Vrai(X, T0, Ref); } return b; }
	case EVCHSignal::Tous: { bool b = true; for (const FVCHSignal& X : Sg.De) { b &= Vrai(X, T0, Ref); } return b; }
	case EVCHSignal::DebutDePartie: return true;
	case EVCHSignal::Chez: return Chez(Sg.Nom, Sg.Chez);
	}
	return false;
}

bool FVCHMoteur::Vrai(const FVCHCondition& C) const
{
	using ES = FVCHCondition::ESorte;
	switch (C.Sorte)
	{
	case ES::Toujours: return true;
	case ES::Var: { const FString* V = S.Vars.Find(C.Nom); return C.Valeurs.Contains(V ? *V : P.Defauts.FindRef(C.Nom)); }
	case ES::Vivant: return !S.Morts.Contains(C.Nom);
	case ES::Mort: return S.Morts.Contains(C.Nom);
	case ES::Fait: return S.Faits.Contains(C.Nom);
	case ES::PasFait: return !S.Faits.Contains(C.Nom);
	case ES::Sait: return S.Savoirs.Contains(C.Nom.ToString() + TEXT(":") + C.Quoi.ToString());
	case ES::Tous: return Vrai(C.De);
	case ES::Un: return C.De.ContainsByPredicate([this](const FVCHCondition& X) { return Vrai(X); });
	case ES::Non: return !Vrai(C.De[0]);
	}
	return false;
}

void FVCHMoteur::Appliquer(const TArray<FVCHEffet>& L)
{
	using ES = FVCHEffet::ESorte;
	for (const FVCHEffet& E : L)
	{
		if (!Vrai(E.Si)) { continue; }
		switch (E.Sorte)
		{
		case ES::Ecrit: S.Vars.Add(E.Nom, E.Valeur); Noter(FString::Printf(TEXT("%s = %s"), *E.Nom.ToString(), *E.Valeur)); break;
		case ES::Ajoute:
		{
			const FString* V = S.Vars.Find(E.Nom);
			const FString N = FString::SanitizeFloat(FCString::Atod(V ? **V : *P.Defauts.FindRef(E.Nom)) + E.De, 0);
			S.Vars.Add(E.Nom, N);
			Noter(FString::Printf(TEXT("%s = %s"), *E.Nom.ToString(), *N));
			break;
		}
		case ES::Tue: S.Morts.Add(E.Nom); break;
		case ES::Apprend: S.Savoirs.Add(E.Nom.ToString() + TEXT(":") + E.Quoi.ToString()); break;
		case ES::Objet:
		{
			FVCHObjet& X = S.Objets.FindOrAdd(E.Nom);
			if (const FVCHActeur* A = Acteur(E.Chez); A && A->Fiche->Arme == E.Nom && X.Chez == P.Heros) { bFusilVide = true; }          // rendue vide
			X.Etat = E.Valeur;
			X.Chez = E.Chez;
			X.bXY = E.Chez.IsNone();
			X.XY = Monde.Heros();
			Noter(FString::Printf(TEXT("%s : %s"), *E.Nom.ToString(), *E.Valeur));
			break;
		}
		}
	}
}

// ------------------------------------------------------------------ lancer, tuer, monter

void FVCHMoteur::Lancer(FName Id)
{
	const FVCHMoment* M = P.Moments.Find(Id);
	if (!M || !Vrai(M->Conditions)) { return; }
	using ES = FVCHMoment::ESorte;
	if (M->Sorte == ES::Dialogue)
	{
		if (S.Faits.Contains(Id) || Dialogs.ContainsByPredicate([M](const FVCHDialogue& D) { return D.M == M; })) { return; }
		FVCHDialogue& D = Dialogs.AddDefaulted_GetRef();
		D.M = M;
		for (const FVCHReplique& R : M->Repliques) { if (R.bSignal) { D.Armees.Add(R.Id); } }
		for (const FName N : M->Debut) { if (!D.Armees.Contains(N)) { D.Suite.Add(N); } }
	}
	else if (M->Sorte == ES::Comportement)
	{
		for (const FVCHRole& R : M->Roles)
		{
			FVCHActeur* A = Acteur(R.Qui);
			if (A && A->Role != &R && !S.Morts.Contains(R.Qui)) { A->Role = &R; Entrer(*A, 0); }
		}
	}
	else if (M->Sorte == ES::Script)
	{
		if (ScriptM == M) { return; }
		ScriptM = M; Ordre = M->OrdreIssues; Rang = INDEX_NONE; TScript = -1.0; ReglesAvant.Empty();
	}
	else if (!Film.M && !S.Faits.Contains(Id))
	{
		for (const FVCHMarque& X : M->Marques) { if (S.Morts.Contains(X.Qui)) { return; } }
		Film = FVCHFilm();
		Film.M = M; Film.T0 = Film.Debut = T;
		for (const FVCHPlan& X : M->Plans) { if (Vrai(X.Si)) { Film.Plans.Add(&X); } }
		for (const FVCHMarque& X : M->Marques) { if (Vrai(X.Si)) { Film.Marques.Add(&X); } }
		File.Empty();
		EnCours = nullptr;
		Lancer(M->Dialogue);
		Plan();
	}
	else { return; }
	Noter(FString::Printf(TEXT("lance %s"), *Id.ToString()));
}

void FVCHMoteur::MettreEtat(FName Qui, FName Etat)
{
	FVCHActeur* A = Acteur(Qui);
	const int32 i = A && A->Role ? A->Role->Index(Etat) : INDEX_NONE;
	if (i != INDEX_NONE) { Entrer(*A, i); }
}

void FVCHMoteur::Entrer(FVCHActeur& A, int32 Etat)
{
	A.Etat = Etat;
	A.T0 = T;
	A.bActe = A.bSuit = false;
	A.Coups = CoupsDeFeu;
	A.HerosAlors = Monde.Heros();
	A.Route.Empty();
	Noter(FString::Printf(TEXT("%s -> %s"), *A.Fiche->Id.ToString(), *A.Role->Etats[Etat].Id.ToString()));
}

void FVCHMoteur::Monter(FName Issue)
{
	const int32 i = Ordre.IndexOfByKey(Issue);
	if (i > Rang) { Rang = i; Noter(FString::Printf(TEXT("issue %s"), *Issue.ToString())); }
}

bool FVCHMoteur::Tuer(FName Qui)
{
	if (S.Morts.Contains(Qui)) { return false; }
	S.Morts.Add(Qui);
	Noter(FString::Printf(TEXT("mort de %s"), *Qui.ToString()));
	if (const TArray<FVCHEffet>* L = P.MortsHorsScript.Find(Qui)) { Appliquer(*L); }
	return true;
}

// ------------------------------------------------------------------ une image

void FVCHMoteur::Avancer(float Dt, const FVCHEntree& E)
{
	T += Dt;
	const FVector2D H = Monde.Heros();
	VitesseReelle = Dt > 0.f ? FVector2D::Distance(H, HerosAvant) / Dt : 0.f;
	HerosAvant = H;
	Evts = MoveTemp(Prochains);
	Prochains.Reset();

	if (TChute >= 0.0)                               // 4. la chute suspend tout le reste
	{
		const double t = T - TChute;
		Fondu = t < 1.2 ? FMath::Min(1.0, t / 0.5) : FMath::Clamp((2.0 - t) / 0.8, 0.0, 1.0);
		Evts.Reset();
		if (t >= 1.2 && !bRepris) { bRepris = true; Reprendre(); }
		if (t < 2.0) { return; }
		TChute = -1.0;
		Fondu = 0.f;
	}
	Presences();
	bArmeLevee = E.bViseur && Chez(N_Carabine, P.Heros) && Posture == N_Debout && (EnFilm() || T >= Verrou);
	Entrees(E);                                      // 1
	Photo.Reset();                                   // 2
	for (const FVCHActeur& A : Acteurs) { if (const FName N = EtatDe(A.Fiche->Id); !N.IsNone()) { Photo.Add(A.Fiche->Id, N); } }
	if (!EnFilm()) { Tirs(E); }                      // 3
	if (Evts.ContainsByPredicate([this](const FEvt& X) { return (X.Sorte == EVCHSignal::Tir || X.Sorte == EVCHSignal::Coup) && X.Cible == P.Heros; }))
	{
		TChute = T; bRepris = false; ++Chutes;
		Noter(TEXT("Abel tombe"));
		return;
	}
	Script();                                        // 5
	Automates();                                     // 6
	Dialogues(E);                                    // 7
	Paroles();
	Filmer();
	LesPas();                                        // 8
	Fins();                                          // 9
	Bouger(Dt);                                      // 10
}

void FVCHMoteur::Presences()
{
	for (FVCHActeur& A : Acteurs)
	{
		if (A.Fiche->Etape.IsNone()) { A.bPresent = A.bPresent || !P.Presences.ContainsByPredicate([&A](const FVCHPresence& X) { return X.Acteurs.Contains(A.Fiche->Id); }); }
		else { A.bPresent = S.Commencees.Contains(A.Fiche->Etape) || S.Faits.Contains(A.Fiche->Etape); }
	}
	for (const FVCHPresence& X : P.Presences)
	{
		const bool bVient = X.Faits.ContainsByPredicate([this](FName N) { return S.Faits.Contains(N); }) || X.Morts.ContainsByPredicate([this](FName N) { return S.Morts.Contains(N); });
		if (!bVient) { continue; }
		bTraineauVisible = !S.bTraineauParti;
		if (S.Faits.Contains(X.Etape)) { continue; }
		for (const FName N : X.Acteurs)
		{
			FVCHActeur* A = Acteur(N);
			if (!A || A->bPresent) { continue; }
			A->bPresent = true;
			CapTraineau = CapVers(LePoint(P.TraineauVers) - S.Traineau);
			A->Cap = CapTraineau;
			for (const auto& M : P.Moments)          // sa place à l'attelage, avant même que la scène commence
			{
				for (const FVCHRole& R : M.Value.Roles)
				{
					if (R.Qui != N) { continue; }
					const FVector2D U = Dir(CapTraineau), Pl = R.Etats[0].Agit.Place;
					A->XY = S.Traineau + U * Pl.X + FVector2D(-U.Y, U.X) * Pl.Y;
				}
			}
		}
	}
}

// ------------------------------------------------------------------ gestes

bool FVCHMoteur::AuClaquement() const { return EnCours && EnCours->Mode == EVCHMode::MaintienRelache && T - TGeste >= P.Regle(TEXT("duree_maintien_s"), 1.2f); }

bool FVCHMoteur::Disponible(const FVCHGeste& G, FVector2D& XY, int32& Piege, float& D)
{
	Piege = INDEX_NONE;
	const FVector2D H = Monde.Heros();
	XY = H;
	D = 1e6f;                                        // un geste sans lieu passe après les autres
	const int32 C = S.Comptes.FindRef(G.Id);
	if (G.FoisMax > 0 && C >= G.FoisMax) { return false; }
	if (!G.Apres.IsNone() && S.Comptes.FindRef(G.Apres) <= C) { return false; }
	// l'inverse : le geste attendu par un autre attend que l'autre soit fait
	for (const FName E : S.Commencees)
	{
		const FVCHEtape* X = Etape(E);
		if (X && X->Gestes.ContainsByPredicate([&](const FVCHGeste& Y) { return Y.Apres == G.Id && C > S.Comptes.FindRef(Y.Id); })) { return false; }
	}
	if (!Vrai(G.Si) || (G.bImmobile && VitesseReelle > 0.2f)) { return false; }
	if (!G.SansLieu())
	{
		if (G.Pieges.Num())
		{
			for (int32 i = 0; i < P.Pieges.Num(); ++i)
			{
				const float d = FVector2D::Distance(H, P.Pieges[i].XY);
				if (G.Pieges.Contains(S.Pieges[i]) && d < D) { D = d; Piege = i; XY = P.Pieges[i].XY; }
			}
			if (Piege == INDEX_NONE) { return false; }
		}
		else if (!G.Acteur.IsNone()) { if (!Position(G.Acteur, XY)) { return false; } }
		else if (!G.Objet.IsNone())
		{
			const FVCHObjet* O = S.Objets.Find(G.Objet);
			if (!O || !O->bXY || !O->Chez.IsNone()) { return false; }
			XY = O->XY;
		}
		else { XY = LePoint(G.Point); }
		D = FVector2D::Distance(H, XY);
		if (D > G.Portee + 0.3f) { return false; }
	}
	return !G.bSignal || Vrai(G.Signal);
}

void FVCHMoteur::Reussir(const FVCHGeste& G, int32 Piege)
{
	S.Comptes.FindOrAdd(G.Id)++;
	Evts.Add({ EVCHSignal::Geste, P.Heros, G.Id, NAME_None });
	Noter(FString::Printf(TEXT("geste %s"), *G.Id.ToString()));
	Verrou = T + G.Duree;
	if (G.SansCourse > 0.f) { SansCourse = T + P.Regle(TEXT("duree_sans_courir_montee_s"), 6.f); }
	Appliquer(G.Effets);
	if (Piege != INDEX_NONE && !G.Devient.IsNone())
	{
		if (S.Pieges[Piege] == TEXT("pris")) { S.Ceinture.Add(P.Pieges[Piege].Prise); }
		S.Pieges[Piege] = G.Devient;
		const FVCHEtape* E = Courante();
		if (E && !E->bViolente) { Sauver(); }
	}
	if (!G.Place.IsNone()) { Monde.PlacerHeros(LePoint(G.Place), 90.f); }
	if (G.Posture == TEXT("assis") || G.Posture == N_Debout) { Posture = G.Posture; }
	Monde.Son(G.Id, Monde.Heros());
}

void FVCHMoteur::Rater(const FVCHGeste& G, int32 Piege)
{
	Noter(FString::Printf(TEXT("raté : %s"), *G.Id.ToString()));
	if (Piege != INDEX_NONE) { S.Pieges[Piege] = TEXT("claque"); }
	Verrou = T + 0.6;
	Monde.Son(TEXT("rate"), Monde.Heros());
}

void FVCHMoteur::Entrees(const FVCHEntree& E)
{
	Invite = nullptr;
	if (!E.bAvant) { bMarcheRelachee = true; }
	if (EnFilm()) { EnCours = nullptr; Lettre.Empty(); return; }
	const float Tenir = P.Regle(TEXT("duree_maintien_s"), 1.2f);
	if (EnCours)
	{
		const bool bTenu = EnCours->Action == EVCHAction::Marcher ? E.bAvant : E.Tenu[int32(EnCours->Action)];
		if (EnCours->Mode == EVCHMode::MaintienRelache)
		{
			if (AuClaquement() && !bClaque) { bClaque = true; Monde.Son(TEXT("claquement"), Monde.Heros()); }
			if (!bTenu) { const FVCHGeste* G = EnCours; EnCours = nullptr; if (T - TGeste >= Tenir) { Reussir(*G, PiegeEnCours); } else { Rater(*G, PiegeEnCours); } }
		}
		else
		{
			if (bTenu && !bReussi && T - TGeste >= Tenir)
			{
				bReussi = true;
				Reussir(*EnCours, PiegeEnCours);
				if (const FVCHObjet* O = EnCours->Montre.IsNone() ? nullptr : S.Objets.Find(EnCours->Montre)) { Lettre = O->Texte; }
			}
			if (!bTenu) { EnCours = nullptr; Lettre.Empty(); }
		}
		return;
	}
	if (T < Verrou) { return; }
	const FVCHGeste* Mieux[int32(EVCHAction::Nombre)] = {};
	int32 Pieges[int32(EVCHAction::Nombre)] = {};
	float Dist[int32(EVCHAction::Nombre)];
	for (float& X : Dist) { X = 1e9f; }
	float DInvite = 1e9f;
	const TArray<FName> Ouvertes = S.Commencees;
	for (const FName N : Ouvertes)
	{
		const FVCHEtape* X = Etape(N);
		if (!X) { continue; }
		for (const FVCHGeste& G : X->Gestes)
		{
			FVector2D XY; int32 Pg; float D;
			if (!Disponible(G, XY, Pg, D)) { continue; }
			if (G.bAuto)
			{
				if (!G.bEnMarchant || E.bAvant) { Reussir(G, Pg); return; }
				continue;
			}
			const int32 a = int32(G.Action);
			if (D < Dist[a]) { Dist[a] = D; Mieux[a] = &G; Pieges[a] = Pg; }
			if (!G.bSansInvite && S.Comptes.FindRef(G.Id) == 0 && !(G.SansLieu() && Posture == N_Debout) && D < DInvite) { DInvite = D; Invite = &G; InviteXY = XY; }
		}
	}
	for (int32 a = 0; a < int32(EVCHAction::Nombre); ++a)
	{
		const FVCHGeste* G = Mieux[a];
		const bool bAppui = EVCHAction(a) == EVCHAction::Marcher ? E.bAvant && bMarcheRelachee : E.Appui[a];
		if (!G || !bAppui || (EVCHAction(a) == EVCHAction::Frapper && E.bViseur)) { continue; }
		Invite = nullptr;
		if (EVCHAction(a) == EVCHAction::Marcher) { bMarcheRelachee = false; }
		if (G->Mode == EVCHMode::Appui || G->Mode == EVCHMode::Continu) { Reussir(*G, Pieges[a]); return; }
		EnCours = G; PiegeEnCours = Pieges[a]; TGeste = T; bReussi = bClaque = false;
		return;
	}
}

const FVCHGeste* FVCHMoteur::Geste(FName Id) const
{
	for (const FName N : S.Commencees)
	{
		const FVCHEtape* E = Etape(N);
		if (const FVCHGeste* G = E ? E->Gestes.FindByPredicate([Id](const FVCHGeste& X) { return X.Id == Id; }) : nullptr) { return G; }
	}
	return nullptr;
}

bool FVCHMoteur::LieuDuGeste(FName Id, FVector2D& XY, float& Portee) const
{
	const FVCHGeste* G = Geste(Id);
	if (!G) { return false; }
	Portee = G->Portee;
	XY = Monde.Heros();
	if (G->Pieges.Num())
	{
		double D = 1e12;
		const FVector2D H = XY;
		for (int32 i = 0; i < P.Pieges.Num(); ++i)
		{
			const double d = FVector2D::Distance(H, P.Pieges[i].XY);
			if (G->Pieges.Contains(S.Pieges[i]) && d < D) { D = d; XY = P.Pieges[i].XY; }
		}
		return D < 1e12;
	}
	if (!G->Acteur.IsNone()) { return Position(G->Acteur, XY); }
	if (!G->Objet.IsNone()) { const FVCHObjet* O = S.Objets.Find(G->Objet); if (!O || !O->bXY) { return false; } XY = O->XY; return true; }
	if (!G->Point.IsNone()) { XY = LePoint(G->Point); }
	return true;
}

// ------------------------------------------------------------------ armes

void FVCHMoteur::Tirs(const FVCHEntree& E)
{
	const bool bArme = Chez(N_Carabine, P.Heros);
	const FVector2D H = Monde.Heros();
	// recharger, cartouche par cartouche
	if (E.bRecharge && bArme && TRecharge < 0.0) { TRecharge = T; }
	if (TRecharge >= 0.0)
	{
		if (S.Reserve <= 0 || S.Chargees >= int32(P.Regle(TEXT("carabine.cartouches_chargees"), 6)) || E.bTire) { TRecharge = -1.0; }
		else if (T - TRecharge >= P.Regle(TEXT("carabine.rechargement_s_par_cartouche"), 1.f)) { ++S.Chargees; --S.Reserve; TRecharge = T; Monde.Son(TEXT("cartouche"), H); }
	}
	auto Violence = [this](FName Qui)
	{
		// sur la glace, l'issue l'écrit à la sortie ; partout ailleurs, à l'instant
		if (!P.Presences.ContainsByPredicate([Qui](const FVCHPresence& X) { return X.Acteurs.Contains(Qui); })) { Appliquer(P.Violence); }
	};
	if (bArmeLevee && E.bTire && T >= ProchainTir)
	{
		ProchainTir = T + P.Regle(TEXT("carabine.delai_entre_tirs_s"), 1.2f);
		if (S.Chargees <= 0) { Monde.Son(TEXT("vide"), H); Noter(TEXT("claquement à vide")); return; }
		--S.Chargees;
		++CoupsDeFeu;
		Evts.Add({ EVCHSignal::Tir, P.Heros, NAME_None, NAME_None });
		Monde.Son(TEXT("coup_de_feu"), H);
		const float Disp = P.Regle(T < SansCourse ? TEXT("carabine.dispersion.essouffle") : VitesseReelle > 0.2f ? TEXT("carabine.dispersion.en_marchant") : TEXT("carabine.dispersion.immobile"));
		const FName C = Monde.Tirer(Disp, P.Regle(TEXT("carabine.portee_max_m"), 400.f));
		const FVCHActeur* A = Acteur(C);
		FVector2D XY;
		Noter(FString::Printf(TEXT("tir : %s"), C.IsNone() ? TEXT("personne") : *C.ToString()));
		if (A && A->Fiche->bFrappable && Position(C, XY))
		{
			Evts.Add({ EVCHSignal::Tir, P.Heros, NAME_None, C });
			if (Tuer(C)) { Violence(C); }
		}
	}
	else if (E.Appui[int32(EVCHAction::Frapper)] && !E.bViseur && T >= ProchainCoup && T >= Verrou && Posture == N_Debout && !EnCours && (bArme || Chez(TEXT("fusil_sligh"), P.Heros)))
	{
		ProchainCoup = T + 1.0;
		Verrou = T + 0.5;
		FVCHActeur* Mieux = nullptr;
		for (const float Cone : { 15.f, 60.f })          // celui qu'il regarde d'abord, puis le plus proche devant lui
		{
			double D = 1.8 + 0.4;
			for (FVCHActeur& A : Acteurs)
			{
				FVector2D XY;
				if (!A.Fiche->bFrappable || !Position(A.Fiche->Id, XY)) { continue; }
				const double d = FVector2D::Distance(H, XY);
				if (d < D && Monde.Regarde(XY, Cone, false)) { D = d; Mieux = &A; }
			}
			if (Mieux) { break; }
		}
		if (Mieux)
		{
			const FName C = Mieux->Fiche->Id;
			const bool bATerre = Mieux->TerreJusqua > T || (Mieux->Role && Mieux->Role->Etats[Mieux->Etat].Agit.Posture == N_ATerre);
			Evts.Add({ EVCHSignal::Coup, P.Heros, NAME_None, C });
			Monde.Son(TEXT("coup_crosse"), H);
			Noter(FString::Printf(TEXT("coup : %s"), *C.ToString()));
			if (bATerre) { Tuer(C); }
			Violence(C);
		}
	}
}

// ------------------------------------------------------------------ script et automates

void FVCHMoteur::Script()
{
	if (!ScriptM) { return; }
	TMap<FName, bool> D;
	bool bPremier = true;
	for (const auto& X : ScriptM->Declencheurs)
	{
		const bool b = Vrai(X.Value, TScript < 0.0 ? T : TScript);
		D.Add(X.Key, b);
		if (bPremier && b && TScript < 0.0) { TScript = T; }          // le premier déclencheur est l'entrée en scène
		bPremier = false;
	}
	const FVCHMoment* M = ScriptM;
	for (const FVCHRegle& R : M->Regles)
	{
		const bool b = D.FindRef(R.Quand) && (!R.bSignal || Vrai(R.Signal)) && Vrai(R.Si);
		bool& Avant = ReglesAvant.FindOrAdd(R.Id);
		if (b && !Avant)
		{
			Noter(FString::Printf(TEXT("règle %s"), *R.Id.ToString()));
			Appliquer(R.Alors);
			if (!R.Issue.IsNone()) { Monter(R.Issue); }
			if (!R.Lance.IsNone()) { Lancer(R.Lance); }
		}
		ReglesAvant.FindOrAdd(R.Id) = b;
	}
}

void FVCHMoteur::Automates()
{
	for (FVCHActeur& A : Acteurs)
	{
		if (!A.Role || !A.bPresent || S.Morts.Contains(A.Fiche->Id)) { continue; }
		for (const FVCHPassage& X : A.Role->Etats[A.Etat].Passages)
		{
			if (Vrai(X.Signal, A.T0)) { Entrer(A, A.Role->Index(X.Etat)); break; }
		}
		// frappé dans un état qui n'en dit rien : à terre cinq secondes
		const FName Moi = A.Fiche->Id;
		if (Evts.ContainsByPredicate([&](const FEvt& E) { return E.Sorte == EVCHSignal::Coup && E.Cible == Moi; }) && A.Role->Etats[A.Etat].Agit.Posture != N_ATerre) { A.TerreJusqua = T + 5.0; }
	}
	for (FVCHActeur& A : Acteurs)
	{
		if (!A.Role && Evts.ContainsByPredicate([&](const FEvt& E) { return E.Sorte == EVCHSignal::Coup && E.Cible == A.Fiche->Id; })) { A.TerreJusqua = T + 5.0; }
	}
}

// ------------------------------------------------------------------ dialogues, paroles

bool FVCHMoteur::Jouable(const FVCHDialogue& D, const FVCHReplique& R)
{
	if (!Vrai(R.Si) || (R.bGarde && !Vrai(R.Garde))) { return false; }
	FVector2D XY;
	return R.Qui == P.Heros || (Position(R.Qui, XY) && !P.Muets.Contains(EtatDe(R.Qui)));
}

bool FVCHMoteur::DansLePlan(FName R) const
{
	for (int32 i = 0; i <= Film.I && i < Film.Plans.Num(); ++i)
	{
		if (Film.Plans[i]->Repliques.Contains(R)) { return i < Film.I || T - Film.T0 >= Film.Plans[i]->Delai; }
	}
	return false;
}

void FVCHMoteur::Dire(FVCHDialogue& D, const FVCHReplique& R)
{
	D.R = &R; D.T0 = T; D.bDite = D.bChoix = false;
	D.Suite.Empty();
	VoixQui = R.Qui;
	VoixTexte = R.Texte;
	Noter(FString::Printf(TEXT("%s : « %s »"), *P.Noms.FindRef(R.Qui), *R.Texte));
}

void FVCHMoteur::Suivre(FVCHDialogue& D, const TArray<FName>& Vers)
{
	D.R = nullptr;
	D.bChoix = false;
	D.Suite.Empty();
	for (const FName N : Vers)
	{
		const FVCHReplique* R = D.M->Replique(N);
		if (R && !R->bSignal) { D.Suite.Add(N); }                    // celles qui attendent un signal sont déjà armées
	}
}

void FVCHMoteur::Prendre(FVCHDialogue& D, const FVCHChoix& C)
{
	Noter(FString::Printf(TEXT("choix %s"), *C.Id.ToString()));
	Prochains.Add({ EVCHSignal::Choix, P.Heros, C.Id, NAME_None });
	if (!C.Issue.IsNone()) { Monter(C.Issue); }
	if (!C.Texte.IsEmpty()) { VoixQui = P.Heros; VoixTexte = C.Texte; }
	const bool bDit = !C.Texte.IsEmpty();
	Suivre(D, { C.Vers });
	if (bDit) { D.T0 = T + FMath::Max(1.0, 0.055 * C.Texte.Len()); }          // le temps de le dire
}

void FVCHMoteur::Dialogue(FVCHDialogue& D, const FVCHEntree& E)
{
	const bool bFilme = Film.M && Film.M->Dialogue == D.M->Id;
	bool bCoupe = false;
	for (const FVCHReplique& R : D.M->Repliques)
	{
		if (D.Armees.Contains(R.Id) && Vrai(R.Signal, D.T0)) { D.Armees.Remove(R.Id); D.Dues.Add(R.Id); bCoupe |= Evenementiel(R.Signal); }
	}
	// ce qu'Abel vient de choisir se dit d'abord
	if (!D.R && VoixQui == P.Heros && D.T0 > T) { if (!bCoupe) { return; } }
	else if (!D.R && !EnVoix && T >= FinBorne) { VoixTexte.Empty(); VoixQui = NAME_None; }

	if (D.R && !D.bDite && T - D.T0 >= D.R->Duree)
	{
		D.bDite = true;
		S.Dites.Add(D.R->Id);
		VoixTexte.Empty(); VoixQui = NAME_None;
		if (!D.R->Choix.Num()) { const TArray<FName> V = D.R->Vers; Suivre(D, V); }
	}
	if (D.R && D.bDite && !D.bChoix && D.Dues.Num() == 0)
	{
		// en séquence filmée, le choix s'ouvre au plan suivant
		if (!bFilme || Film.I + 1 >= Film.Plans.Num() || !Film.Plans[Film.I]->Repliques.Contains(D.R->Id))
		{
			D.bChoix = true;
			D.TChoix = T;
			FVector2D X;
			D.DistChoix = Position(D.R->Qui, X) ? FVector2D::Distance(X, Monde.Heros()) : 0.f;
		}
	}
	if (D.bChoix)
	{
		if (D.R->bOffre && !Vrai(D.R->Offre)) { Suivre(D, {}); }
		else
		{
			for (const FVCHChoix& C : D.R->Choix)
			{
				if (C.bSignal && !Vrai(C.Signal)) { continue; }
				if (C.bFait) { if (Vrai(C.Fait, D.TChoix, D.DistChoix)) { Prendre(D, C); return; } continue; }
				if (E.Choix != INDEX_NONE && ChoixIds.IsValidIndex(E.Choix) && ChoixIds[E.Choix] == C.Id) { Prendre(D, C); return; }
			}
			if (D.R->Delai > 0.f && T - D.TChoix >= D.R->Delai)
			{
				const FName Df = D.R->Defaut;
				if (const FVCHChoix* C = D.R->Choix.FindByPredicate([Df](const FVCHChoix& X) { return X.Id == Df; })) { Prendre(D, *C); return; }
				const TArray<FName> V = Df.IsNone() ? D.R->Vers : TArray<FName>{ Df };
				Noter(TEXT("silence"));
				Suivre(D, V);
			}
		}
	}
	if (D.Dues.Num() && (bCoupe || !D.R || D.bDite))
	{
		const FName N = D.Dues[0];
		D.Dues.RemoveAt(0);
		const FVCHReplique* R = D.M->Replique(N);
		if (Jouable(D, *R)) { D.Suite.Empty(); EnVoix = nullptr; Dire(D, *R); return; }
	}
	if (!D.R && !EnVoix && D.Suite.Num())
	{
		bool bAttend = false;
		for (const FName N : D.Suite)
		{
			const FVCHReplique* R = D.M->Replique(N);
			if (!Jouable(D, *R)) { continue; }
			if (bFilme && !DansLePlan(N)) { bAttend = true; break; }
			Dire(D, *R);
			return;
		}
		if (!bAttend) { D.Suite.Empty(); }
	}
	D.bFini = !D.R && !D.Suite.Num() && !D.Dues.Num() && !D.Armees.Num();
}

void FVCHMoteur::Dialogues(const FVCHEntree& E)
{
	for (int32 i = 0; i < Dialogs.Num(); ++i) { Dialogue(Dialogs[i], E); }
	ChoixAffiches.Reset();
	ChoixIds.Reset();
	for (const FVCHDialogue& D : Dialogs)
	{
		if (!D.bChoix || !D.R) { continue; }
		for (const FVCHChoix& C : D.R->Choix)
		{
			if (C.bFait || (C.bSignal && !Vrai(C.Signal)) || ChoixIds.Num() >= 3) { continue; }
			ChoixIds.Add(C.Id);
			ChoixAffiches.Add(C.Texte.IsEmpty() ? P.Textes.FindRef(TEXT("silence")) : C.Texte);
		}
	}
	for (int32 i = Dialogs.Num() - 1; i >= 0; --i)
	{
		if (Dialogs[i].bFini && !(Film.M && Film.M->Dialogue == Dialogs[i].M->Id))
		{
			S.Faits.Add(Dialogs[i].M->Id);
			Noter(FString::Printf(TEXT("fin de %s"), *Dialogs[i].M->Id.ToString()));
			Dialogs.RemoveAt(i);
		}
	}
}

void FVCHMoteur::Paroles()
{
	for (const FName N : S.Commencees)
	{
		const FVCHEtape* E = Etape(N);
		if (!E) { continue; }
		for (const FVCHParole& X : E->Paroles)
		{
			if (X.bSignal && !S.Dites.Contains(X.Id) && EnVoix != &X && !File.Contains(&X) && Vrai(X.Signal, TEtapes.FindRef(N))) { File.Add(&X); }
		}
	}
	if (EnVoix && T >= FinVoix) { S.Dites.Add(EnVoix->Id); EnVoix = nullptr; VoixTexte.Empty(); VoixQui = NAME_None; }
	const bool bParle = Dialogs.ContainsByPredicate([this](const FVCHDialogue& D) { return (D.R && !D.bDite) || D.T0 > T; });
	if (bParle) { return; }
	while (!EnVoix && File.Num() && !EnFilm())
	{
		const FVCHParole* X = File[0];
		File.RemoveAt(0);
		FVector2D XY;
		if (!Vrai(X->Si) || (X->bUneFois && S.Dites.Contains(X->Id)) || !Position(X->Qui, XY)) { continue; }
		EnVoix = X;
		FinVoix = T + FMath::Max(1.2, 0.6 + 0.055 * X->Texte.Len());
		VoixQui = X->Qui;
		VoixTexte = X->Texte;
		Noter(FString::Printf(TEXT("%s : « %s »"), *P.Noms.FindRef(X->Qui), *X->Texte));
	}
	if (!EnVoix && T < FinBorne) { VoixQui = P.Heros; VoixTexte = Borne; }
	else if (!EnVoix && !Borne.IsEmpty() && VoixTexte == Borne) { VoixQui = NAME_None; VoixTexte.Empty(); Borne.Empty(); }
}

// ------------------------------------------------------------------ séquences filmées

void FVCHMoteur::Plan()
{
	if (!Film.Plans.IsValidIndex(Film.I)) { return; }
	const FVCHPlan& X = *Film.Plans[Film.I];
	const FVector2D O = Film.M->OriginePoint.IsNone() ? Film.M->Origine : LePoint(Film.M->OriginePoint);
	Film.T0 = T;
	Film.bOuvertIci = false;
	for (const FVCHMarque* M : Film.Marques)
	{
		if (M->Plans.Num() && !M->Plans.Contains(X.N)) { continue; }
		float Cap = 0.f;
		for (const FVCHCap& C : Film.M->Caps) { if (C.Qui == M->Qui && (!C.Plans.Num() || C.Plans.Contains(X.N))) { Cap = C.Cap; } }
		const FVector2D XY = O + FVector2D(M->Pos.X, M->Pos.Y);
		if (M->Qui == P.Heros) { Posture = M->Posture; Monde.PlacerHeros(XY, Cap); HerosAvant = XY; }
		else if (FVCHActeur* A = Acteur(M->Qui)) { A->bFilm = true; A->XY = XY; A->Cap = Cap; A->Posture = M->Posture; A->Vitesse = 0.f; A->Route.Empty(); }
	}
	Noter(FString::Printf(TEXT("plan %d de %s"), X.N, *Film.M->Id.ToString()));
}

void FVCHMoteur::Filmer()
{
	if (!Film.M) { return; }
	const FName Dlg = Film.M->Dialogue;
	const FVCHDialogue* D = Dialogs.FindByPredicate([Dlg](const FVCHDialogue& X) { return X.M->Id == Dlg; });
	const FVCHPlan& X = *Film.Plans[Film.I];
	const double t = T - Film.T0;
	const bool bParle = D && ((D->R && !D->bDite) || D->T0 > T);
	bool bSuite = false;
	if (D) { for (const FName N : D->Suite) { const FVCHReplique* R = D->M->Replique(N); if (X.Repliques.Contains(N) && Jouable(*D, *R)) { bSuite = true; } } }
	Film.bOuvertIci |= D && D->bChoix;
	const bool bChoix = D && D->bChoix;
	const bool bFin = Film.bOuvertIci ? !bChoix && !bParle && t >= 2.0 : t >= X.Duree && !bParle && !bSuite;
	if (!bFin) { return; }
	if (++Film.I < Film.Plans.Num()) { Plan(); return; }
	Noter(FString::Printf(TEXT("fin de %s, %.1f s"), *Film.M->Id.ToString(), T - Film.Debut));
	S.Faits.Add(Film.M->Id);
	S.Faits.Add(Dlg);
	Dialogs.RemoveAll([Dlg](const FVCHDialogue& Q) { return Q.M->Id == Dlg; });
	for (FVCHActeur& A : Acteurs) { A.bFilm = false; }
	Film = FVCHFilm();
	bMarcheRelachee = false;
}

bool FVCHMoteur::FilmVue(FVector2D& Origine, FVector& Pos, FVector& Vise, float& Focale, float& Alpha, int32& N) const
{
	if (!Film.M || !Film.Plans.IsValidIndex(Film.I)) { return false; }
	const FVCHPlan& X = *Film.Plans[Film.I];
	Origine = Film.M->OriginePoint.IsNone() ? Film.M->Origine : LePoint(Film.M->OriginePoint);
	const float a = FMath::SmoothStep(0.0, 1.0, FMath::Clamp((T - Film.T0) / FMath::Max(X.Duree, 0.1f), 0.0, 1.0));
	Pos = FMath::Lerp(X.Pos, X.PosFin, a);
	Vise = FMath::Lerp(X.Vise, X.ViseFin, a);
	Focale = X.Focale;
	Alpha = FMath::Clamp((T - Film.Debut) / 1.2, 0.0, 1.0);          // entrée sans coupe, depuis l'épaule
	N = X.N;
	return true;
}

// ------------------------------------------------------------------ pas, issues, étapes, quêtes

void FVCHMoteur::LesPas()
{
	const TArray<FName> Ouvertes = S.Commencees;
	for (const FName N : Ouvertes)
	{
		const FVCHEtape* E = Etape(N);
		if (!E) { continue; }
		for (const FVCHPas& X : E->Pas)
		{
			const FName K = Cle(N, X.Id);
			if (S.PasFaits.Contains(K) || !Vrai(X.Quand, TEtapes.FindRef(N))) { continue; }
			S.PasFaits.Add(K);
			Noter(FString::Printf(TEXT("pas %s"), *K.ToString()));
			if (!X.Pose.IsNone()) { Drapeaux.Add(X.Pose); }
			if (!X.Posture.IsNone()) { Posture = X.Posture; }
			if (!X.Joue.IsNone()) { Airs.Add(X.Joue); }
			if (!X.Tait.IsNone()) { Airs.Remove(X.Tait); }
			for (const FName Pa : X.Paroles)
			{
				for (const FName N2 : S.Commencees)
				{
					const FVCHEtape* E2 = Etape(N2);
					const FVCHParole* R = E2 ? E2->Paroles.FindByPredicate([Pa](const FVCHParole& Y) { return Y.Id == Pa; }) : nullptr;
					if (R) { if (!File.Contains(R) && EnVoix != R) { File.Add(R); } break; }
				}
			}
			for (const FName L : X.Lances) { Lancer(L); }
			if (X.Id == E->Fin && !S.Faits.Contains(N))
			{
				if (!E->IssueDefaut.IsNone())
				{
					const FName I = IssueAtteinte().IsNone() ? E->IssueDefaut : IssueAtteinte();
					S.IssuesPrises.Add(I);
					if (const FVCHIssue* Y = E->Issues.FindByPredicate([I](const FVCHIssue& Z) { return Z.Id == I; })) { Appliquer(Y->Effets); }
					ScriptM = nullptr;
				}
				Appliquer(E->EffetsFin);
				S.Faits.Add(N);
				for (const FName F : E->Faits) { S.Faits.Add(F); }
				Noter(FString::Printf(TEXT("étape %s finie"), *N.ToString()));
				Sauver();
			}
		}
	}
}

void FVCHMoteur::Fins()
{
	const FVCHQuete* Q = Quete();
	if (!Q || bFini) { return; }
	for (const FVCHEtape& E : Q->Etapes)
	{
		for (const FVCHIssue& I : E.Issues)
		{
			if (I.bSignal && !S.IssuesPrises.Contains(I.Id) && Vrai(I.Signal)) { S.IssuesPrises.Add(I.Id); Noter(FString::Printf(TEXT("issue %s"), *I.Id.ToString())); Appliquer(I.Effets); }
		}
	}
	if (EnFilm()) { return; }
	int32 Derniere = INDEX_NONE;
	for (int32 i = 0; i < Q->Etapes.Num(); ++i) { if (S.Commencees.Contains(Q->Etapes[i].Id)) { Derniere = i; } }
	bool bSuite = false;
	for (int32 i = Derniere + 1; i < Q->Etapes.Num(); ++i)
	{
		const FVCHEtape& E = Q->Etapes[i];
		if (!Vrai(E.Conditions)) { continue; }
		bSuite = true;
		// une réplique commencée se finit avant l'étape suivante (« Quatre. Huit. Douze. » avant « En bas »)
		if (Derniere != INDEX_NONE && E.Declencheur.Sorte == EVCHSignal::FinDe && Dialogs.ContainsByPredicate([](const FVCHDialogue& D) { return D.R && !D.bDite; })) { return; }
		if (Vrai(E.Declencheur, T)) { Commencer(E, true); return; }
	}
	if (Derniere == INDEX_NONE || bSuite || !S.Faits.Contains(Q->Etapes[Derniere].Id)) { return; }
	S.Faits.Add(Q->Id);
	Noter(FString::Printf(TEXT("quête %s finie"), *Q->Id.ToString()));
	for (int32 i = 0; i < P.Quetes.Num(); ++i)
	{
		if (!S.Faits.Contains(P.Quetes[i].Id) && Vrai(P.Quetes[i].Conditions)) { OuvrirQuete(i); Fins(); return; }
	}
	bFini = true;
	Sauver();
}

// ------------------------------------------------------------------ déplacements

bool FVCHMoteur::Emmene() const
{
	const FName M = EtatDe(P.Meneur);
	return IssueAtteinte() == TEXT("laisse") && !M.IsNone();
}

TArray<FVector2D> FVCHMoteur::Route(const FVector2D& De, const FVector2D& Vers) const
{
	TArray<FVector2D> R;
	const FVCHBatiment* A = Batiment(De);
	const FVCHBatiment* B = Batiment(Vers);
	if (A != B)
	{
		const FVCHBatiment& X = A ? *A : *B;
		const FVector2D Loin = A ? Vers : De;
		R.Add(X.Chaine[0]);
		R.Add(X.Chaine[1]);
		if (Loin.X < X.Boite.Min.X && Loin.Y < X.Chaine[2].Y) { R.Add(X.Chaine[2]); }
		if (!A) { Algo::Reverse(R); }
	}
	else if (!A)
	{
		for (const FVCHBatiment& X : P.Batiments)
		{
			const FBox Bo(FVector(X.Boite.Min, -1), FVector(X.Boite.Max, 1));
			if (FMath::LineBoxIntersection(Bo, FVector(De, 0), FVector(Vers, 0), FVector(Vers - De, 0))) { R.Add(X.Chaine[2]); }
		}
	}
	R.Add(Vers);
	return R;
}

bool FVCHMoteur::Marcher(FVCHActeur& A, const FVector2D& Vers, float V, float Arret, float Dt)
{
	if (FVector2D::Distance(A.XY, Vers) <= Arret && Batiment(A.XY) == Batiment(Vers)) { A.Route.Empty(); A.Vitesse = 0.f; return true; }
	if (!A.Route.Num() || FVector2D::Distance(A.Route.Last(), Vers) > 1.0) { A.Route = Route(A.XY, Vers); }
	else { A.Route.Last() = Vers; }
	FVector2D C = A.Route[0];
	if (A.Route.Num() > 1 && FVector2D::Distance(A.XY, C) < 0.25) { A.Route.RemoveAt(0); C = A.Route[0]; }
	// de loin et dehors : par la ligne, pas à travers la falaise
	if (const TArray<FVector2D>* L = P.Chemins.Find(N_Toby); L && A.Route.Num() == 1 && FVector2D::Distance(A.XY, C) > 15.0)
	{
		double Ea, Eb;
		const double Sa = Projeter(*L, A.XY, Ea), Sb = Projeter(*L, C, Eb);
		if (Ea < 40.0 && Eb < 40.0 && FMath::Abs(Sb - Sa) > 12.0) { C = PointA(*L, Sa + (Sb > Sa ? 5.0 : -5.0)); }
	}
	const FVector2D U = C - A.XY;
	const double D = U.Size(), Pas = FMath::Min(double(V * Dt), D);
	if (D > 1e-4) { A.XY += U / D * Pas; A.Cap = FMath::FixedTurn(A.Cap, CapVers(U), 240.f * Dt); }
	A.Vitesse = V;
	return false;
}

void FVCHMoteur::Tourner(FVCHActeur& A, FName Vers, float Dt)
{
	if (Vers.IsNone()) { return; }
	const FVector2D U = LePoint(Vers) - A.XY;
	if (U.Size() > 0.1) { A.Cap = FMath::FixedTurn(A.Cap, CapVers(U), 200.f * Dt); }
}

void FVCHMoteur::Bouger(float Dt)
{
	const FVector2D H = Monde.Heros();
	// ---- traîneau
	const FName Men = EtatDe(P.Meneur);
	const FVCHActeur* Meneur = Acteur(P.Meneur);
	const FName AgitMeneur = Meneur && Meneur->Role && !Men.IsNone() ? Meneur->Role->Etats[Meneur->Etat].Agit.Sorte : NAME_None;
	bTraineauRoule = false;
	const FVector2D U = (LePoint(P.TraineauVers) - S.Traineau).GetSafeNormal();
	if (bTraineauVisible && (AgitMeneur == A_Attelage || (Emmene() && (AgitMeneur == A_Repart || AgitMeneur == A_Disparait))))
	{
		bool bRoule = true;
		if (AgitMeneur == A_Attelage) { PhaseTraineau = FMath::Fmod(PhaseTraineau + Dt, double(P.TraineauMarche + P.TraineauHalte)); bRoule = PhaseTraineau < P.TraineauMarche; }
		if (bRoule)
		{
			CapTraineau = CapVers(U);
			S.Traineau += U * P.Regle(TEXT("vitesse_traineau_m_s"), 1.1f) * Dt;
			bTraineauRoule = true;
		}
		const bool bReste = Acteurs.ContainsByPredicate([&](const FVCHActeur& A) { return A.Role && !S.Morts.Contains(A.Fiche->Id) && (A.Role->Etats[A.Etat].Agit.Sorte == A_Repart || A.Role->Etats[A.Etat].Agit.Sorte == A_Attelage); });
		if (AgitMeneur == A_Disparait && !bReste) { S.bTraineauParti = true; bTraineauVisible = false; }
	}
	const FVector2D Ut = Dir(CapTraineau), Vt(-Ut.Y, Ut.X);

	int32 Num = 0;
	for (FVCHActeur& A : Acteurs)
	{
		++Num;
		if (!A.bPresent || A.bFilm) { continue; }
		const FName Moi = A.Fiche->Id;
		if (S.Morts.Contains(Moi)) { A.Vitesse = 0.f; A.Posture = TEXT("mort"); continue; }
		if (A.TerreJusqua > T) { A.Vitesse = 0.f; A.Posture = N_ATerre; continue; }
		if (!A.Role) { A.Vitesse = 0.f; continue; }
		const FVCHAgit& G = A.Role->Etats[A.Etat].Agit;
		A.Posture = G.Posture.IsNone() ? N_Debout : G.Posture;
		const FName Q = G.Sorte;
		if (Q == A_Reste)
		{
			if (!G.Point.IsNone() && !Marcher(A, LePoint(G.Point), 1.2f, 0.35f, Dt)) { A.Posture = N_Debout; }
			else { A.Vitesse = 0.f; Tourner(A, G.Regarde, Dt); }
		}
		else if (Q == A_Va)
		{
			if (Marcher(A, LePoint(G.Point) + G.Decal, G.Vitesse, 0.35f, Dt)) { Tourner(A, G.Regarde, Dt); } else if (!A.Posture.IsNone()) { A.Posture = N_Debout; }
			if (!G.Ouvre.IsNone() && FVector2D::Distance(A.XY, LePoint(G.Ouvre)) < 1.6) { bPorteOuverte = true; }
		}
		else if (Q == A_Suit || Q == A_Mene)
		{
			const FVector2D C = LePoint(G.Cible);
			const double D = FVector2D::Distance(A.XY, C);
			const TArray<FVector2D>* L = Q == A_Mene ? P.Chemins.Find(G.Chemin) : nullptr;
			// jamais plus vite que le héros quand il est près ; un peu plus pour rattraper
			const float V = FMath::Min(G.Vitesse, D > G.Distance + 4.f ? G.Vitesse : FMath::Max(VitesseReelle, 0.6f));
			if (L)
			{
				double Ea, Eh;
				const double Sa = Projeter(*L, A.XY, Ea), Sh = Projeter(*L, C, Eh);
				const double But = FMath::Min(Sh + G.Distance, Longueur(*L) - 1.0);
				if (Ea > 2.0) { Marcher(A, PointA(*L, FMath::Max(Sa, 2.0)), G.Vitesse, 0.5f, Dt); }
				else if (Sa < But - 0.5 && D < 20.0) { const FVector2D X = PointA(*L, Sa + 2.0); A.Route.Empty(); Marcher(A, X, FMath::Max(V, Sa < Sh + 3.0 ? G.Vitesse : V), 0.1f, Dt); }
				else { A.Vitesse = 0.f; Tourner(A, G.Cible, Dt); }
			}
			else
			{
				if (D > G.Distance + 1.0) { A.bSuit = true; } else if (D <= G.Distance) { A.bSuit = false; }
				if (A.bSuit) { Marcher(A, C, V, FMath::Max(G.Distance, 0.5f), Dt); } else { A.Vitesse = 0.f; Tourner(A, G.Cible, Dt); }
				// perdu de vue depuis longtemps : il reparaît à vingt mètres, hors champ (dp.p.2.e4.m2, regles_communes)
				if (D > 60.0 && !Monde.Regarde(A.XY, 60.f, false))
				{
					if (A.PerduDepuis < 0.0) { A.PerduDepuis = T; }
					const FVector2D X = C + (A.XY - C).GetSafeNormal() * 20.0;
					if (T - A.PerduDepuis > 8.0 && !Monde.Regarde(X, 60.f, false)) { A.XY = X; A.Route.Empty(); A.PerduDepuis = -1.0; }
				}
				else { A.PerduDepuis = -1.0; }
			}
		}
		else if (Q == A_Attelage || (Q == A_Repart && Emmene()))
		{
			const FVector2D X = S.Traineau + Ut * G.Place.X + Vt * G.Place.Y;
			if (FVector2D::Distance(A.XY, X) > 0.4) { Marcher(A, X, 2.2f, 0.1f, Dt); }
			else { A.XY = X; A.Vitesse = bTraineauRoule ? P.Regle(TEXT("vitesse_traineau_m_s"), 1.1f) : 0.f; }
			A.Cap = FMath::FixedTurn(A.Cap, CapTraineau, 200.f * Dt);
		}
		else if (Q == A_Repart) { Marcher(A, LePoint(G.Point), P.Regle(TEXT("vitesse_depart_sans_traineau_m_s"), G.Vitesse), 1.f, Dt); }
		else if (Q == A_Riposte)
		{
			Tourner(A, G.Regarde, Dt);
			A.Vitesse = 0.f;
			const bool bArme = Chez(G.Arme, Moi) && !bFusilVide && T >= ArmeSlighPrete;
			if (!A.bActe && bArme && T - A.T0 >= P.Regle(TEXT("delai_riposte_s"), 1.5f))
			{
				A.bActe = true;
				ArmeSlighPrete = T + P.Regle(TEXT("rechargement_virgil_s"), 20.f);
				const bool bTouche = CoupsDeFeu == A.Coups && FVector2D::Distance(H, A.HerosAlors) <= 0.5;
				Prochains.Add({ EVCHSignal::Tir, Moi, NAME_None, bTouche ? P.Heros : NAME_None });
				Monde.Son(TEXT("coup_de_feu"), A.XY);
				Noter(FString::Printf(TEXT("%s tire : %s"), *Moi.ToString(), bTouche ? TEXT("touché") : TEXT("dans la glace")));
			}
			else if (A.bActe && FVector2D::Distance(A.XY, S.Traineau) > 1.6) { Marcher(A, S.Traineau, 0.5f, 1.6f, Dt); Tourner(A, G.Regarde, Dt * 2.f); }
		}
		else if (Q == A_Gaffe)
		{
			const double D = FVector2D::Distance(A.XY, H);
			if (!A.bActe && T - A.T0 >= P.Regle(TEXT("elan_gaffe_s"), 2.f))
			{
				A.bActe = true;
				const bool bTouche = D <= G.Portee;
				Prochains.Add({ EVCHSignal::Coup, Moi, NAME_None, bTouche ? P.Heros : NAME_None });
				Noter(bTouche ? TEXT("la gaffe touche") : TEXT("la gaffe frappe la glace"));
				Monde.Son(TEXT("coup_crosse"), A.XY);
			}
			// un pas d'élan, puis les pieds plantés : reculer à temps suffit pour l'éviter
			else if (!A.bActe && T - A.T0 < 1.0 && D > G.Portee * 0.8f) { Marcher(A, H, G.Vitesse, G.Portee * 0.8f, Dt); }
			else { A.Vitesse = 0.f; Tourner(A, G.Regarde, Dt); }
		}
		else if (Q == A_Abri)
		{
			FVector2D W = (S.Traineau - H).GetSafeNormal();
			const FVector2D X = S.Traineau + W * G.Distance + FVector2D(-W.Y, W.X) * (Num % 3 - 1) * 0.9;
			if (Marcher(A, X, G.Vitesse, 0.4f, Dt)) { Tourner(A, G.Regarde, Dt); } else { A.Posture = N_Debout; }
		}
		else if (Q == A_TireHaut)
		{
			A.Vitesse = 0.f;
			Tourner(A, G.Regarde, Dt);
			if (!A.bActe) { A.bActe = true; Prochains.Add({ EVCHSignal::Tir, Moi, NAME_None, NAME_None }); Monde.Son(TEXT("coup_de_feu"), A.XY); Noter(Moi.ToString() + TEXT(" tire trop haut")); }
		}
		else { A.Vitesse = 0.f; }
	}
}

float FVCHMoteur::VitesseHeros(bool bCourt) const
{
	if (EnFilm() || (TChute >= 0.0 && T - TChute < 1.4) || Posture != N_Debout || T < Verrou || EnCours) { return 0.f; }
	const FVector2D H = Monde.Heros();
	const bool bCourse = bCourt && T >= SansCourse && !bArmeLevee;
	const bool bCour = Dedans(H, P.CourZone);
	if (S.Quete == P.CourQuete)
	{
		return P.Regle(Batiment(H) ? TEXT("vitesse_abel_interieur_m_s") : bCour ? TEXT("vitesse_abel_cour_m_s") : TEXT("vitesse_abel_hors_cour_m_s"));
	}
	if (Dedans(H, TEXT("lac"))) { return P.Regle(TEXT("vitesse_glace_m_s")); }
	if (Batiment(H) || (bCour && !Chez(N_Raquettes, P.Heros))) { return P.Regle(TEXT("vitesse_abel_cour_m_s")); }
	if (Chez(N_Raquettes, P.Heros)) { return P.Regle(bCourse ? TEXT("vitesse_raquettes_course_m_s") : TEXT("vitesse_raquettes_m_s")); }
	return P.Regle(bCourse ? TEXT("vitesse_neige_sans_raquettes_course_m_s") : TEXT("vitesse_neige_sans_raquettes_m_s"));
}

bool FVCHMoteur::Permis(const FVector2D& De, const FVector2D& Vers)
{
	if (P.Monde.bIsValid && !P.Monde.IsInside(Vers) && P.Monde.ComputeSquaredDistanceToPoint(Vers) >= P.Monde.ComputeSquaredDistanceToPoint(De))
	{
		if (T >= FinBorne) { Borne = P.Textes.FindRef(P.PoleBorne); Noter(FString::Printf(TEXT("bord : « %s »"), *Borne)); }
		FinBorne = T + 3.0;
		return false;
	}
	if (FVector2D::Distance(Vers, P.Obstacle) < P.RayonObstacle && FVector2D::Distance(Vers, P.Obstacle) < FVector2D::Distance(De, P.Obstacle)) { return false; }
	for (const FVCHSortie& X : P.Sorties)
	{
		const FVCHBatiment* B = Batiment(De);
		if (X.Quete != S.Quete || !B || B->Id != X.Batiment || Batiment(Vers) == B) { continue; }
		if (!X.Drapeau.IsNone() && !Drapeaux.Contains(X.Drapeau)) { return false; }
		for (const FName O : X.Objets) { if (!Chez(O, P.Heros)) { return false; } }
	}
	if (S.Quete == P.CourQuete)
	{
		if (const TArray<FVector2D>* L = P.Contours.Find(P.CourZone))
		{
			const double D = HorsPolygone(*L, Vers);
			if (D > P.CourMarge && D > HorsPolygone(*L, De)) { return false; }
		}
	}
	return true;
}
