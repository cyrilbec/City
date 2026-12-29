// Pilote des essais : joue un scénario écrit (tools/histoire_essais/scenarios.py) en pressant les mêmes touches qu'un joueur.
#include "VCHMoteur.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	FString Champ(const TSharedPtr<FJsonObject>& O, const TCHAR* K) { FString S; O->TryGetStringField(K, S); return S; }
	double Nombre(const TSharedPtr<FJsonObject>& O, const TCHAR* K, double D) { O->TryGetNumberField(K, D); return D; }
	FString Texte(const TSharedPtr<FJsonValue>& V)
	{
		if (V->Type == EJson::Boolean) { return V->AsBool() ? TEXT("true") : TEXT("false"); }
		if (V->Type == EJson::Number) { return FString::SanitizeFloat(V->AsNumber(), 0); }
		return V->AsString();
	}
}

bool FVCHPilote::Lire(const FString& Json, FString& Erreur)
{
	TSharedPtr<FJsonObject> O;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), O) || !O.IsValid()) { Erreur = TEXT("scénario illisible"); return false; }
	Nom = Champ(O, TEXT("nom"));
	const FString D = Champ(O, TEXT("depart"));
	Depart = D.IsEmpty() ? NAME_None : FName(*D);
	for (const auto& V : O->GetArrayField(TEXT("actions"))) { Actions.Add(V->AsObject()); }
	Attendu = O->GetObjectField(TEXT("attendu"));
	return Actions.Num() > 0;
}

FString FVCHPilote::Action() const
{
	if (!Actions.IsValidIndex(I)) { return TEXT("fini"); }
	FString S = FString::Printf(TEXT("%d "), I);
	for (const auto& X : Actions[I]->Values) { S += FString(X.Key) + TEXT(" ") + (X.Value->Type == EJson::Array || X.Value->Type == EJson::Object ? FString(TEXT("…")) : Texte(X.Value)) + TEXT(" "); }
	return S;
}

void FVCHPilote::Suivant()
{
	++I;
	T0 = -1.0; TTenu = TLache = -1.0; Compte0 = -1; Fait = 0; bAppuye = bRoute = bMarchait = false; Route.Empty(); Ecoule = 0.f;
}

bool FVCHPilote::Aller(FVCHMoteur& M, const FVector2D& H, const FVector2D& But, float Arret, FVCHEntree& E)
{
	if (FVector2D::Distance(H, But) <= Arret && M.Batiment(H) == M.Batiment(But)) { bRoute = false; return true; }
	if (!bRoute || !Route.Num()) { Route = M.Route(H, But); bRoute = true; }
	if (Route.Num() == 1 || FVector2D::Distance(Route.Last(), But) < 3.0) { Route.Last() = But; } else { Route.Add(But); }
	while (Route.Num() > 1 && FVector2D::Distance(H, Route[0]) < 0.35) { Route.RemoveAt(0); }
	bVers = true;
	Vers = Route[0];
	E.bAvant = true;
	return false;
}

bool FVCHPilote::Avancer(FVCHMoteur& M, const FVector2D& H, float Dt, FVCHEntree& E)
{
	E = FVCHEntree();
	bVers = false;
	Images.Reset();
	if (!Actions.IsValidIndex(I)) { return false; }
	const TSharedPtr<FJsonObject>& A = Actions[I];
	if (T0 < 0.0) { T0 = M.T; Cible = NAME_None; bACote = bRegard = false; }
	if (!M.EnFilm() || A->HasField(TEXT("choisir"))) { Ecoule += Dt; }
	if (Ecoule > Nombre(A, TEXT("max_s"), 300.0))
	{
		Raison = FString::Printf(TEXT("trop long : %s à (%.1f, %.1f)"), *Action(), H.X, H.Y);
		return false;
	}
	const double t = M.T - T0;
	bool bOui = false;
	A->TryGetBoolField(TEXT("course"), E.bCourt);

	auto Point = [&](const TSharedPtr<FJsonObject>& O, FVector2D& XY)
	{
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (O->TryGetArrayField(TEXT("xy"), L)) { XY = FVector2D((*L)[0]->AsNumber(), (*L)[1]->AsNumber()); return true; }
		if (O->HasField(TEXT("piege"))) { XY = M.Donnees().Pieges[int32(O->GetNumberField(TEXT("piege"))) - 1].XY; return true; }
		if (const FString P = Champ(O, TEXT("point")); !P.IsEmpty())
		{
			if (P == TEXT("traineau")) { XY = M.S.Traineau; return true; }
			if (const FVector2D* X = M.Donnees().Points.Find(FName(*P))) { XY = *X; return true; }
		}
		if (const FString P = Champ(O, TEXT("acteur")); !P.IsEmpty() && M.Position(FName(*P), XY)) { return true; }
		return false;
	};

	if (A->HasField(TEXT("aller")))
	{
		const TSharedPtr<FJsonObject> O = A->GetObjectField(TEXT("aller"));
		FVector2D But;
		if (!Point(O, But)) { Raison = TEXT("destination inconnue : ") + Action(); return false; }
		const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
		if (!bRoute && O->TryGetArrayField(TEXT("par"), L))
		{
			const TArray<FVector2D>& C = M.Donnees().Chemins.FindChecked(FName(*(*L)[0]->AsString()));
			const int32 a = int32((*L)[1]->AsNumber()), b = int32((*L)[2]->AsNumber());
			Route = M.Route(H, C[a]);
			for (int32 k = a; k != b; k += b > a ? 1 : -1) { Route.Add(C[k + (b > a ? 1 : -1)]); }
			Route.Add(But);
			bRoute = true;
		}
		if (M.EnFilm()) { bOui = bMarchait; } else { bMarchait = true; bOui = Aller(M, H, But, Nombre(O, TEXT("m"), 0.8), E); }
		// s'arrêter dès qu'un signal est vrai (« jusqu_a »)
		const TSharedPtr<FJsonObject>* J = nullptr;
		FVCHSignal Sg;
		if (A->TryGetObjectField(TEXT("jusqu_a"), J) && VCHLireSignal(*J, Sg) && M.Vrai(Sg, T0)) { bOui = true; }
	}
	else if (A->HasField(TEXT("geste")))
	{
		const FName G(*Champ(A, TEXT("geste")));
		const FVCHGeste* X = M.Geste(G);
		const int32 C = M.S.Comptes.FindRef(G);
		bool bRate = false;
		A->TryGetBoolField(TEXT("rate"), bRate);
		if (Compte0 < 0) { Compte0 = C; }
		const int32 Fois = int32(Nombre(A, TEXT("fois"), 1.0));
		if (C - Compte0 >= Fois || (bRate && Fait >= Fois)) { bOui = !M.GesteEnCours(); }
		else if (X && !M.EnFilm())
		{
			FVector2D XY;
			float Portee = 1.f;
			const bool bLieu = M.LieuDuGeste(G, XY, Portee);
			if (bLieu && !bAppuye && !Aller(M, H, XY, FMath::Max(0.3f, Portee - 0.4f), E)) {}
			else if (bLieu)
			{
				const int32 a = int32(X->Action);
				if (!bAppuye)
				{
					if (M.T > TLache + 0.1) { bAppuye = true; TTenu = M.T; E.Appui[a] = true; }
				}
				else
				{
					const bool bPris = M.GesteEnCours() != nullptr;
					if ((!bPris && M.T > TTenu + 0.25) || (bRate && M.T > TTenu + 0.5) || (M.AuClaquement() && X->Mode == EVCHMode::MaintienRelache) || C > Compte0 + Fait) { bAppuye = false; TLache = M.T; if (bRate) { Fait += bPris; } else { Fait = C - Compte0; } }
				}
				E.Tenu[a] = bAppuye;
				if (X->Action == EVCHAction::Marcher) { E.bAvant = bAppuye; }
				bRegard = !X->SansLieu();
				RegardXY = XY;
			}
		}
	}
	else if (A->HasField(TEXT("choisir")))
	{
		const FName C(*Champ(A, TEXT("choisir")));
		const int32 k = M.ChoixIds.IndexOfByKey(C);
		if (k != INDEX_NONE && t > 0.0)
		{
			if (TTenu < 0.0) { TTenu = M.T; }
			else if (M.T - TTenu > Nombre(A, TEXT("reflexion_s"), 1.0)) { E.Choix = k; bOui = true; }
		}
	}
	else if (A->HasField(TEXT("attendre")))
	{
		const TSharedPtr<FJsonObject>* J = nullptr;
		FVCHSignal Sg;
		if (A->TryGetObjectField(TEXT("attendre"), J)) { if (!VCHLireSignal(*J, Sg)) { Raison = TEXT("signal inconnu : ") + Action(); return false; } bOui = M.Vrai(Sg, T0); }
		else { bOui = t >= A->GetNumberField(TEXT("attendre")); }
	}
	else if (A->HasField(TEXT("viser")) || A->HasField(TEXT("tirer")) || A->HasField(TEXT("frapper")))
	{
		const bool bTir = A->HasField(TEXT("tirer")), bCoup = A->HasField(TEXT("frapper"));
		Cible = FName(*Champ(A, bTir ? TEXT("tirer") : bCoup ? TEXT("frapper") : TEXT("viser")));
		A->TryGetBoolField(TEXT("a_cote"), bACote);
		FVector2D XY;
		const bool bLa = M.Position(Cible, XY);
		if (!bLa && !bACote) { if (bTir || bCoup) { Raison = TEXT("cible absente : ") + Action(); return false; } }
		bRegard = bLa;
		RegardXY = XY;
		if (bCoup)
		{
			if (t > 0.0 && Aller(M, H, XY, 1.4f, E)) { if (TTenu < 0.0) { TTenu = M.T; } else if (M.T - TTenu > 0.3) { E.Appui[int32(EVCHAction::Frapper)] = true; bOui = true; } }
		}
		else
		{
			E.bViseur = true;
			const TSharedPtr<FJsonObject>* J = nullptr;
			FVCHSignal Sg;
			if (bTir) { if (t > Nombre(A, TEXT("visee_s"), 1.3)) { E.bTire = true; bOui = true; } }
			else if (A->TryGetObjectField(TEXT("jusqu_a"), J)) { bOui = VCHLireSignal(*J, Sg) && M.Vrai(Sg, T0); }
			else { bOui = t >= Nombre(A, TEXT("s"), 1.0); }
		}
	}
	else if (A->HasField(TEXT("regarder")))
	{
		bRegard = Point(A->GetObjectField(TEXT("regarder")), RegardXY);
		bOui = t >= Nombre(A, TEXT("s"), 2.0);
	}
	else if (A->HasField(TEXT("presser")))
	{
		const FString K = Champ(A, TEXT("presser"));
		if (K == TEXT("recharge")) { E.bRecharge = true; } else if (K == TEXT("demande")) { E.bDemande = true; }
		else if (K == TEXT("frapper")) { E.Appui[int32(EVCHAction::Frapper)] = true; } else if (K == TEXT("prendre")) { E.Appui[int32(EVCHAction::Prendre)] = true; }
		bOui = true;
	}
	else if (A->HasField(TEXT("controle")))
	{
		const TSharedPtr<FJsonObject> Garde = Attendu;
		Attendu = A->GetObjectField(TEXT("controle"));
		for (const FString& X : Verifier(M)) { Echecs.Add(FString::Printf(TEXT("action %d : %s"), I, *X)); }
		Attendu = Garde;
		bOui = true;
	}
	else if (A->HasField(TEXT("reprendre"))) { M.Lire(M.Ecrire()); bOui = true; }
	else if (A->HasField(TEXT("image"))) { if (t >= Nombre(A, TEXT("s"), 0.0)) { Images.Add(Champ(A, TEXT("image"))); bOui = true; } }
	else { Raison = TEXT("action inconnue : ") + Action(); return false; }
	if (bOui) { Suivant(); }
	return true;
}

TArray<FString> FVCHPilote::Verifier(const FVCHMoteur& M) const
{
	TArray<FString> R = Echecs;
	if (!Raison.IsEmpty()) { R.Add(Raison); }
	for (const auto& X : Attendu->Values)
	{
		const FString K(X.Key);
		auto Liste = [&](auto F, const TCHAR* Dit) { for (const auto& V : X.Value->AsArray()) { if (!F(FName(*V->AsString()))) { R.Add(FString::Printf(TEXT("%s : %s"), Dit, *V->AsString())); } } };
		if (K == TEXT("variables"))
		{
			for (const auto& V : X.Value->AsObject()->Values)
			{
				const FName N(*FString(V.Key));
				const FString* Y = M.S.Vars.Find(N);
				const FString Z = Y ? *Y : M.Donnees().Defauts.FindRef(N);
				if (Z != Texte(V.Value)) { R.Add(FString::Printf(TEXT("%s vaut %s, attendu %s"), *N.ToString(), *Z, *Texte(V.Value))); }
			}
		}
		else if (K == TEXT("objets"))
		{
			for (const auto& V : X.Value->AsObject()->Values)
			{
				const FVCHObjet* O = M.S.Objets.Find(FName(*FString(V.Key)));
				const FString Z = O && !O->Chez.IsNone() ? O->Chez.ToString() : FString();
				if (Z != Texte(V.Value)) { R.Add(FString::Printf(TEXT("%s est chez « %s », attendu « %s »"), *FString(V.Key), *Z, *Texte(V.Value))); }
			}
		}
		else if (K == TEXT("etats"))
		{
			for (const auto& V : X.Value->AsObject()->Values) { const FName Z = M.EtatDe(FName(*FString(V.Key))); if (Z != FName(*Texte(V.Value))) { R.Add(FString::Printf(TEXT("%s est dans l'état %s, attendu %s"), *FString(V.Key), *Z.ToString(), *Texte(V.Value))); } }
		}
		else if (K == TEXT("gestes"))
		{
			for (const auto& V : X.Value->AsObject()->Values) { const int32 Z = M.S.Comptes.FindRef(FName(*FString(V.Key))); if (Z != int32(V.Value->AsNumber())) { R.Add(FString::Printf(TEXT("geste %s fait %d fois, attendu %s"), *FString(V.Key), Z, *Texte(V.Value))); } }
		}
		else if (K == TEXT("pieges"))
		{
			for (const auto& V : X.Value->AsObject()->Values) { const FName Z = M.S.Pieges[FCString::Atoi(*FString(V.Key)) - 1]; if (Z != FName(*Texte(V.Value))) { R.Add(FString::Printf(TEXT("piège %s : %s, attendu %s"), *FString(V.Key), *Z.ToString(), *Texte(V.Value))); } }
		}
		else if (K == TEXT("morts")) { Liste([&](FName N) { return M.S.Morts.Contains(N); }, TEXT("devrait être mort")); }
		else if (K == TEXT("vivants")) { Liste([&](FName N) { return !M.S.Morts.Contains(N); }, TEXT("devrait être vivant")); }
		else if (K == TEXT("faits")) { Liste([&](FName N) { return M.S.Faits.Contains(N); }, TEXT("devrait être fait")); }
		else if (K == TEXT("pas_faits")) { Liste([&](FName N) { return !M.S.Faits.Contains(N); }, TEXT("ne devrait pas être fait")); }
		else if (K == TEXT("dites")) { Liste([&](FName N) { return M.S.Dites.Contains(N); }, TEXT("devrait être dite")); }
		else if (K == TEXT("tues")) { Liste([&](FName N) { return !M.S.Dites.Contains(N); }, TEXT("ne devrait pas être dite")); }
		else if (K == TEXT("savoirs")) { Liste([&](FName N) { return M.S.Savoirs.Contains(N.ToString()); }, TEXT("devrait être su")); }
		else if (K == TEXT("sans_savoirs")) { Liste([&](FName N) { return !M.S.Savoirs.Contains(N.ToString()); }, TEXT("ne devrait pas être su")); }
		else if (K == TEXT("issue")) { const FName Z = M.IssueAtteinte(); if (Z != FName(*Texte(X.Value))) { R.Add(FString::Printf(TEXT("issue %s, attendu %s"), *Z.ToString(), *Texte(X.Value))); } }
		else if (K == TEXT("etape")) { const FName Z = M.Courante() ? M.Courante()->Id : NAME_None; if (Z != FName(*Texte(X.Value))) { R.Add(FString::Printf(TEXT("étape %s, attendu %s"), *Z.ToString(), *Texte(X.Value))); } }
		else if (K == TEXT("phrase")) { if (M.Phrase() != Texte(X.Value)) { R.Add(FString::Printf(TEXT("phrase « %s »"), *M.Phrase())); } }
		else if (K == TEXT("chutes")) { if (M.Chutes != int32(X.Value->AsNumber())) { R.Add(FString::Printf(TEXT("%d chutes"), M.Chutes)); } }
		else if (K == TEXT("ceinture")) { if (M.S.Ceinture.Num() != int32(X.Value->AsNumber())) { R.Add(FString::Printf(TEXT("%d bêtes à la ceinture"), M.S.Ceinture.Num())); } }
		else if (K == TEXT("traineau_parti")) { if (M.S.bTraineauParti != X.Value->AsBool()) { R.Add(TEXT("traîneau : départ inattendu")); } }
		else if (K == TEXT("fini")) { if (M.Fini() != X.Value->AsBool()) { R.Add(FString::Printf(TEXT("partie finie : %d"), int32(M.Fini()))); } }
		else { R.Add(TEXT("attendu inconnu : ") + K); }
	}
	return R;
}
