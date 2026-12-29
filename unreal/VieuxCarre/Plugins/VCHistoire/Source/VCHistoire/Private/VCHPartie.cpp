// Lecture de partie.json. L'export a déjà tout vérifié : ici, une clé inconnue est une erreur de version entre l'export et le greffon.
#include "VCHMoteur.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	using FObj = TSharedPtr<FJsonObject>;
	FString GErreur;

	FString Txt(const FObj& O, const TCHAR* K) { FString S; if (O.IsValid()) { O->TryGetStringField(K, S); } return S; }
	FName Nom(const FObj& O, const TCHAR* K) { const FString S = Txt(O, K); return S.IsEmpty() ? NAME_None : FName(*S); }
	double Nb(const FObj& O, const TCHAR* K, double D = 0.0) { double V = D; if (O.IsValid()) { O->TryGetNumberField(K, V); } return V; }
	bool Oui(const FObj& O, const TCHAR* K) { bool V = false; if (O.IsValid()) { O->TryGetBoolField(K, V); } return V; }
	FObj Sous(const FObj& O, const TCHAR* K) { const FObj* V = nullptr; return O.IsValid() && O->TryGetObjectField(K, V) ? *V : nullptr; }
	const TArray<TSharedPtr<FJsonValue>>& Tab(const FObj& O, const TCHAR* K)
	{
		static const TArray<TSharedPtr<FJsonValue>> Vide;
		const TArray<TSharedPtr<FJsonValue>>* V = nullptr;
		return O.IsValid() && O->TryGetArrayField(K, V) ? *V : Vide;
	}
	TArray<FName> Noms(const FObj& O, const TCHAR* K) { TArray<FName> R; for (const auto& V : Tab(O, K)) { R.Add(FName(*V->AsString())); } return R; }
	FVector2D XY(const TArray<TSharedPtr<FJsonValue>>& T) { return T.Num() >= 2 ? FVector2D(T[0]->AsNumber(), T[1]->AsNumber()) : FVector2D::ZeroVector; }
	FVector XYZ(const TArray<TSharedPtr<FJsonValue>>& T) { return T.Num() >= 3 ? FVector(T[0]->AsNumber(), T[1]->AsNumber(), T[2]->AsNumber()) : FVector::ZeroVector; }
	TArray<int32> Entiers(const FObj& O, const TCHAR* K) { TArray<int32> R; for (const auto& V : Tab(O, K)) { R.Add(int32(V->AsNumber())); } return R; }

	/** Toute valeur devient un texte : « true », « 12 », « laisse ». */
	FString Canon(const TSharedPtr<FJsonValue>& V)
	{
		if (!V.IsValid() || V->IsNull()) { return FString(); }
		if (V->Type == EJson::Boolean) { return V->AsBool() ? TEXT("true") : TEXT("false"); }
		if (V->Type == EJson::Number) { return FString::SanitizeFloat(V->AsNumber(), 0); }
		return V->AsString();
	}

	const TMap<FString, EVCHSignal>& Sortes()
	{
		static const TMap<FString, EVCHSignal> M = {
			{ TEXT("distance"), EVCHSignal::Distance }, { TEXT("arrivee"), EVCHSignal::Arrivee }, { TEXT("zone"), EVCHSignal::Zone }, { TEXT("arme_levee"), EVCHSignal::ArmeLevee },
			{ TEXT("tir"), EVCHSignal::Tir }, { TEXT("coup"), EVCHSignal::Coup }, { TEXT("geste"), EVCHSignal::Geste }, { TEXT("choix"), EVCHSignal::Choix },
			{ TEXT("replique"), EVCHSignal::Replique }, { TEXT("etat"), EVCHSignal::Etat }, { TEXT("mort"), EVCHSignal::Mort }, { TEXT("attente"), EVCHSignal::Attente },
			{ TEXT("issue"), EVCHSignal::Issue }, { TEXT("partis"), EVCHSignal::Partis }, { TEXT("drapeau"), EVCHSignal::Drapeau }, { TEXT("regard"), EVCHSignal::Regard },
			{ TEXT("fin_de"), EVCHSignal::FinDe }, { TEXT("un"), EVCHSignal::Un }, { TEXT("tous"), EVCHSignal::Tous }, { TEXT("debut_de_partie"), EVCHSignal::DebutDePartie },
			{ TEXT("chez"), EVCHSignal::Chez }, { TEXT("rapproche"), EVCHSignal::Rapproche } };
		return M;
	}

	bool Signal(const FObj& O, const TCHAR* K, FVCHSignal& S)
	{
		const FObj V = Sous(O, K);
		return V.IsValid() && VCHLireSignal(V, S);
	}

	FVCHCondition Condition(const FObj& O)
	{
		using ES = FVCHCondition::ESorte;
		FVCHCondition C;
		if (!O.IsValid()) { return C; }
		auto Fils = [&](const TCHAR* K) { for (const auto& V : Tab(O, K)) { C.De.Add(Condition(V->AsObject())); } };
		if (O->HasField(TEXT("var")))
		{
			C.Sorte = ES::Var;
			C.Nom = Nom(O, TEXT("var"));
			if (Txt(O, TEXT("op")) == TEXT("dans")) { for (const auto& V : Tab(O, TEXT("valeur"))) { C.Valeurs.Add(Canon(V)); } }
			else { C.Valeurs.Add(Canon(O->TryGetField(TEXT("valeur")))); }
		}
		else if (O->HasField(TEXT("vivant"))) { C.Sorte = ES::Vivant; C.Nom = Nom(O, TEXT("vivant")); }
		else if (O->HasField(TEXT("mort"))) { C.Sorte = ES::Mort; C.Nom = Nom(O, TEXT("mort")); }
		else if (O->HasField(TEXT("fait"))) { C.Sorte = ES::Fait; C.Nom = Nom(O, TEXT("fait")); }
		else if (O->HasField(TEXT("pas_fait"))) { C.Sorte = ES::PasFait; C.Nom = Nom(O, TEXT("pas_fait")); }
		else if (O->HasField(TEXT("sait"))) { C.Sorte = ES::Sait; C.Nom = Nom(Sous(O, TEXT("sait")), TEXT("qui")); C.Quoi = Nom(Sous(O, TEXT("sait")), TEXT("quoi")); }
		else if (O->HasField(TEXT("tous"))) { C.Sorte = ES::Tous; Fils(TEXT("tous")); }
		else if (O->HasField(TEXT("un"))) { C.Sorte = ES::Un; Fils(TEXT("un")); }
		else if (O->HasField(TEXT("non"))) { C.Sorte = ES::Non; C.De.Add(Condition(Sous(O, TEXT("non")))); }
		else { GErreur = TEXT("condition inconnue"); }
		return C;
	}
	TArray<FVCHCondition> Conditions(const FObj& O, const TCHAR* K) { TArray<FVCHCondition> R; for (const auto& V : Tab(O, K)) { R.Add(Condition(V->AsObject())); } return R; }

	TArray<FVCHEffet> EffetsDe(const TArray<TSharedPtr<FJsonValue>>& L)
	{
		using ES = FVCHEffet::ESorte;
		TArray<FVCHEffet> R;
		for (const auto& V : L)
		{
			const FObj O = V->AsObject();
			FVCHEffet& E = R.AddDefaulted_GetRef();
			E.Si = Condition(Sous(O, TEXT("si")));
			if (O->HasField(TEXT("ecrit"))) { E.Sorte = ES::Ecrit; E.Nom = Nom(O, TEXT("ecrit")); E.Valeur = Canon(O->TryGetField(TEXT("valeur"))); }
			else if (O->HasField(TEXT("ajoute"))) { E.Sorte = ES::Ajoute; E.Nom = Nom(O, TEXT("ajoute")); E.De = Nb(O, TEXT("de")); }
			else if (O->HasField(TEXT("tue"))) { E.Sorte = ES::Tue; E.Nom = Nom(O, TEXT("tue")); }
			else if (O->HasField(TEXT("apprend"))) { E.Sorte = ES::Apprend; E.Nom = Nom(Sous(O, TEXT("apprend")), TEXT("qui")); E.Quoi = Nom(Sous(O, TEXT("apprend")), TEXT("quoi")); }
			else if (O->HasField(TEXT("objet"))) { E.Sorte = ES::Objet; E.Nom = Nom(O, TEXT("objet")); E.Valeur = Txt(O, TEXT("etat")); E.Chez = Nom(O, TEXT("chez")); }
			else { GErreur = TEXT("effet inconnu"); }
		}
		return R;
	}
	TArray<FVCHEffet> Effets(const FObj& O, const TCHAR* K) { return EffetsDe(Tab(O, K)); }

	EVCHAction Action(const FString& S)
	{
		static const TCHAR* N[] = { TEXT("marcher"), TEXT("prendre"), TEXT("poser"), TEXT("regarder"), TEXT("frapper"), TEXT("tirer") };
		for (int32 i = 0; i < UE_ARRAY_COUNT(N); ++i) { if (S == N[i]) { return EVCHAction(i); } }
		GErreur = TEXT("action inconnue : ") + S;
		return EVCHAction::Prendre;
	}

	FVCHGeste Geste(const FObj& O)
	{
		FVCHGeste G;
		G.Id = Nom(O, TEXT("id")); G.Point = Nom(O, TEXT("point")); G.Acteur = Nom(O, TEXT("acteur")); G.Objet = Nom(O, TEXT("objet"));
		G.Apres = Nom(O, TEXT("apres")); G.Montre = Nom(O, TEXT("montre")); G.Place = Nom(O, TEXT("place")); G.Posture = Nom(O, TEXT("posture")); G.Devient = Nom(O, TEXT("devient"));
		G.Pieges = Noms(O, TEXT("piege"));
		G.Action = Action(Txt(O, TEXT("action")));
		const FString M = Txt(O, TEXT("mode"));
		G.Mode = M == TEXT("maintien") ? EVCHMode::Maintien : M == TEXT("maintien_relache") ? EVCHMode::MaintienRelache : M == TEXT("continu") ? EVCHMode::Continu : EVCHMode::Appui;
		G.Portee = Nb(O, TEXT("portee_m"), 1.8); G.Duree = Nb(O, TEXT("duree_s")); G.FoisMax = int32(Nb(O, TEXT("fois_max")));
		G.bAuto = Oui(O, TEXT("auto")); G.bEnMarchant = Oui(O, TEXT("en_marchant")); G.bSansInvite = Oui(O, TEXT("sans_invite")); G.bImmobile = Oui(O, TEXT("immobile"));
		G.SansCourse = O->HasField(TEXT("sans_course_s")) ? 6.f : 0.f;
		G.bSignal = Signal(O, TEXT("signal"), G.Signal);
		G.Si = Condition(Sous(O, TEXT("si")));
		G.Effets = Effets(O, TEXT("effets"));
		return G;
	}

	FVCHReprise Reprise(const FObj& O)
	{
		FVCHReprise R;
		R.Point = Nom(O, TEXT("point"));
		R.bXY = O.IsValid() && O->HasField(TEXT("xy"));
		R.XY = XY(Tab(O, TEXT("xy")));
		R.Cap = Nb(O, TEXT("cap"));
		if (const FName Ps = Nom(O, TEXT("posture")); !Ps.IsNone()) { R.Posture = Ps; }
		R.Moment = Nom(O, TEXT("moment"));
		R.Drapeaux = Noms(O, TEXT("drapeaux"));
		R.Dites = Noms(O, TEXT("dites"));
		if (const FObj G = Sous(O, TEXT("gestes"))) { for (const auto& K : G->Values) { R.Gestes.Add(FName(*FString(K.Key)), int32(K.Value->AsNumber())); } }
		if (const FObj G = Sous(O, TEXT("etats"))) { for (const auto& K : G->Values) { R.Etats.Add(FName(*FString(K.Key)), FName(*K.Value->AsString())); } }
		if (const FObj G = Sous(O, TEXT("places"))) { for (const auto& K : G->Values) { R.Places.Add(FName(*FString(K.Key)), FName(*K.Value->AsString())); } }
		return R;
	}

	FVCHEtape Etape(const FObj& O)
	{
		FVCHEtape E;
		E.Id = Nom(O, TEXT("id")); E.Fin = Nom(O, TEXT("fin")); E.IssueDefaut = Nom(O, TEXT("issue_defaut"));
		E.Titre = Txt(O, TEXT("titre")); E.Objectif = Txt(O, TEXT("objectif"));
		E.Heure = Nb(O, TEXT("heure"), 9.0); E.Vent = Nb(O, TEXT("vent")); E.bViolente = Oui(O, TEXT("violent"));
		Signal(O, TEXT("declencheur"), E.Declencheur);
		E.Conditions = Conditions(O, TEXT("conditions"));
		E.Lances = Noms(O, TEXT("lances")); E.Faits = Noms(O, TEXT("faits"));
		E.EffetsFin = Effets(O, TEXT("effets_fin"));
		E.Reprise = Reprise(Sous(O, TEXT("reprise")));
		for (const auto& V : Tab(O, TEXT("gestes"))) { E.Gestes.Add(Geste(V->AsObject())); }
		for (const auto& V : Tab(O, TEXT("paroles")))
		{
			const FObj Q = V->AsObject();
			FVCHParole& R = E.Paroles.AddDefaulted_GetRef();
			R.Id = Nom(Q, TEXT("id")); R.Qui = Nom(Q, TEXT("qui")); R.Texte = Txt(Q, TEXT("texte")); R.bUneFois = Oui(Q, TEXT("une_fois"));
			R.bSignal = Signal(Q, TEXT("signal"), R.Signal);
			R.Si = Condition(Sous(Q, TEXT("si")));
		}
		for (const auto& V : Tab(O, TEXT("pas")))
		{
			const FObj Q = V->AsObject();
			FVCHPas& R = E.Pas.AddDefaulted_GetRef();
			R.Id = Nom(Q, TEXT("id")); R.Pose = Nom(Q, TEXT("pose")); R.Joue = Nom(Q, TEXT("joue")); R.Tait = Nom(Q, TEXT("tait")); R.Posture = Nom(Q, TEXT("posture"));
			Signal(Q, TEXT("quand"), R.Quand);
			R.Paroles = Noms(Q, TEXT("paroles")); R.Lances = Noms(Q, TEXT("lances"));
		}
		for (const auto& V : Tab(O, TEXT("issues")))
		{
			const FObj Q = V->AsObject();
			FVCHIssue& R = E.Issues.AddDefaulted_GetRef();
			R.Id = Nom(Q, TEXT("id")); R.bSignal = Signal(Q, TEXT("signal"), R.Signal); R.Effets = Effets(Q, TEXT("effets"));
		}
		return E;
	}

	FVCHAgit Agit(const FObj& O)
	{
		FVCHAgit A;
		A.Sorte = Nom(O, TEXT("sorte")); A.Point = Nom(O, TEXT("point")); A.Cible = Nom(O, TEXT("cible")); A.Regarde = Nom(O, TEXT("regarde")); A.Posture = Nom(O, TEXT("posture"));
		A.Chemin = Nom(O, TEXT("chemin")); A.Arme = Nom(O, TEXT("arme")); A.Ouvre = Nom(O, TEXT("ouvre"));
		A.Vitesse = Nb(O, TEXT("vitesse_m_s"), 1.2); A.Distance = Nb(O, TEXT("distance_m")); A.Portee = Nb(O, TEXT("portee_m"), 3.0);
		A.Place = XY(Tab(O, TEXT("place"))); A.Decal = XY(Tab(O, TEXT("decal")));
		return A;
	}

	FVCHMoment Moment(const FObj& O)
	{
		using ES = FVCHMoment::ESorte;
		FVCHMoment M;
		M.Id = Nom(O, TEXT("id"));
		M.Conditions = Conditions(O, TEXT("conditions"));
		const FString S = Txt(O, TEXT("sorte"));
		if (S == TEXT("dialogue"))
		{
			M.Sorte = ES::Dialogue;
			M.bFilme = Oui(O, TEXT("filme"));
			M.Debut = Noms(O, TEXT("debut"));
			for (const auto& V : Tab(O, TEXT("repliques")))
			{
				const FObj Q = V->AsObject();
				FVCHReplique& R = M.Repliques.AddDefaulted_GetRef();
				R.Id = Nom(Q, TEXT("id")); R.Qui = Nom(Q, TEXT("qui")); R.Defaut = Nom(Q, TEXT("defaut")); R.Texte = Txt(Q, TEXT("texte"));
				R.Duree = Nb(Q, TEXT("duree_s"), 2.0); R.Delai = Nb(Q, TEXT("delai_s"));
				R.bSignal = Signal(Q, TEXT("signal"), R.Signal); R.bGarde = Signal(Q, TEXT("garde"), R.Garde); R.bOffre = Signal(Q, TEXT("offre"), R.Offre);
				R.Si = Condition(Sous(Q, TEXT("si")));
				R.Vers = Noms(Q, TEXT("vers"));
				for (const auto& W : Tab(Q, TEXT("choix")))
				{
					const FObj X = W->AsObject();
					FVCHChoix& C = R.Choix.AddDefaulted_GetRef();
					C.Id = Nom(X, TEXT("id")); C.Vers = Nom(X, TEXT("vers")); C.Issue = Nom(X, TEXT("issue")); C.Texte = Txt(X, TEXT("texte"));
					C.bSignal = Signal(X, TEXT("signal"), C.Signal); C.bFait = Signal(X, TEXT("fait"), C.Fait);
				}
			}
		}
		else if (S == TEXT("comportement"))
		{
			M.Sorte = ES::Comportement;
			for (const auto& V : Tab(O, TEXT("acteurs")))
			{
				FVCHRole& R = M.Roles.AddDefaulted_GetRef();
				R.Qui = Nom(V->AsObject(), TEXT("qui"));
				for (const auto& W : Tab(V->AsObject(), TEXT("etats")))
				{
					const FObj Q = W->AsObject();
					FVCHEtatActeur& E = R.Etats.AddDefaulted_GetRef();
					E.Id = Nom(Q, TEXT("id")); E.Agit = Agit(Sous(Q, TEXT("agit")));
					for (const auto& X : Tab(Q, TEXT("passe_a")))
					{
						FVCHPassage& Ps = E.Passages.AddDefaulted_GetRef();
						Ps.Etat = Nom(X->AsObject(), TEXT("etat"));
						Signal(X->AsObject(), TEXT("signal"), Ps.Signal);
					}
				}
			}
		}
		else if (S == TEXT("script"))
		{
			M.Sorte = ES::Script;
			M.OrdreIssues = Noms(O, TEXT("ordre_issues"));
			for (const auto& V : Tab(O, TEXT("declencheurs"))) { FVCHSignal Sg; Signal(V->AsObject(), TEXT("signal"), Sg); M.Declencheurs.Add(Nom(V->AsObject(), TEXT("id")), Sg); }
			for (const auto& V : Tab(O, TEXT("regles")))
			{
				const FObj Q = V->AsObject();
				FVCHRegle& R = M.Regles.AddDefaulted_GetRef();
				R.Id = Nom(Q, TEXT("id")); R.Quand = Nom(Q, TEXT("quand")); R.Issue = Nom(Q, TEXT("issue")); R.Lance = Nom(Q, TEXT("lance"));
				R.bSignal = Signal(Q, TEXT("signal"), R.Signal); R.Si = Condition(Sous(Q, TEXT("si"))); R.Alors = Effets(Q, TEXT("alors"));
			}
		}
		else
		{
			M.Sorte = ES::Sequence;
			M.Dialogue = Nom(O, TEXT("dialogue"));
			const FObj Vide;
			if (O->HasTypedField<EJson::Array>(TEXT("origine"))) { M.Origine = XY(Tab(O, TEXT("origine"))); } else { M.OriginePoint = Nom(O, TEXT("origine")); }
			for (const auto& V : Tab(O, TEXT("plans")))
			{
				const FObj Q = V->AsObject(), A = Sous(Q, TEXT("appareil"));
				FVCHPlan& R = M.Plans.AddDefaulted_GetRef();
				R.N = int32(Nb(Q, TEXT("n"))); R.Duree = Nb(Q, TEXT("duree_s"), 3.0); R.Delai = Nb(Q, TEXT("delai_s"), 0.6); R.Focale = Nb(A, TEXT("focale_mm"), 35.0);
				R.Si = Condition(Sous(Q, TEXT("si"))); R.Repliques = Noms(Q, TEXT("repliques"));
				R.Pos = XYZ(Tab(A, TEXT("pos"))); R.Vise = XYZ(Tab(A, TEXT("vise")));
				R.PosFin = Tab(A, TEXT("pos_fin")).Num() ? XYZ(Tab(A, TEXT("pos_fin"))) : R.Pos;
				R.ViseFin = Tab(A, TEXT("vise_fin")).Num() ? XYZ(Tab(A, TEXT("vise_fin"))) : R.Vise;
			}
			for (const auto& V : Tab(O, TEXT("marques")))
			{
				const FObj Q = V->AsObject();
				FVCHMarque& R = M.Marques.AddDefaulted_GetRef();
				R.Qui = Nom(Q, TEXT("qui")); R.Posture = Nom(Q, TEXT("posture")); R.Pos = XYZ(Tab(Q, TEXT("pos"))); R.Plans = Entiers(Q, TEXT("plans")); R.Si = Condition(Sous(Q, TEXT("si")));
			}
			for (const auto& V : Tab(O, TEXT("caps"))) { M.Caps.Add({ Nom(V->AsObject(), TEXT("qui")), float(Nb(V->AsObject(), TEXT("cap"))), Entiers(V->AsObject(), TEXT("plans")) }); }
		}
		return M;
	}

	TArray<FVector2D> Ligne(const TArray<TSharedPtr<FJsonValue>>& T) { TArray<FVector2D> R; for (const auto& V : T) { R.Add(XY(V->AsArray())); } return R; }
}

bool VCHLireSignal(const TSharedPtr<FJsonObject>& O, FVCHSignal& S)
{
	const FString Sorte = Txt(O, TEXT("sorte"));
	const EVCHSignal* E = Sortes().Find(Sorte);
	if (!E) { GErreur = TEXT("signal inconnu : ") + Sorte; return false; }
	S = FVCHSignal();
	S.Sorte = *E;
	S.Qui = Nom(O, TEXT("qui")); S.Cible = Nom(O, TEXT("cible")); S.Point = Nom(O, TEXT("point")); S.Chez = Nom(O, TEXT("chez"));
	for (const TCHAR* K : { TEXT("zone"), TEXT("geste"), TEXT("choix"), TEXT("replique"), TEXT("etat"), TEXT("drapeau"), TEXT("noeud"), TEXT("objet") })
	{
		if (const FName N = Nom(O, K); !N.IsNone()) { S.Nom = N; }
	}
	S.bInverse = Oui(O, TEXT("inverse"));
	S.bPlus = Txt(O, TEXT("op")) == TEXT(">");
	S.M = Nb(O, TEXT("m"), Nb(O, TEXT("s")));
	S.Fois = int32(Nb(O, TEXT("fois")));
	S.Issues = Noms(O, TEXT("issues"));
	for (const auto& V : Tab(O, TEXT("de")))
	{
		FVCHSignal F;
		if (!VCHLireSignal(V->AsObject(), F)) { return false; }
		S.De.Add(MoveTemp(F));
	}
	return true;
}

bool FVCHPartie::Lire(const FString& Json, FString& Erreur)
{
	GErreur.Reset();
	FObj O;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), O) || !O.IsValid())
	{
		Erreur = TEXT("partie.json illisible");
		return false;
	}
	*this = FVCHPartie();
	Heros = Nom(O, TEXT("heros"));
	for (const auto& K : Sous(O, TEXT("reglages"))->Values) { Reglages.Add(FName(*FString(K.Key)), K.Value->AsNumber()); }
	for (const auto& K : Sous(O, TEXT("variables"))->Values)
	{
		const FName N(*FString(K.Key));
		Defauts.Add(N, Canon(K.Value->AsObject()->TryGetField(TEXT("defaut"))));
		if (Oui(K.Value->AsObject(), TEXT("sauvegardee"))) { Sauvegardees.Add(N); }
	}
	for (const auto& K : Sous(O, TEXT("noms"))->Values) { Noms.Add(FName(*FString(K.Key)), K.Value->AsString()); }
	for (const auto& K : Sous(O, TEXT("textes"))->Values) { Textes.Add(FName(*FString(K.Key)), K.Value->AsString()); }
	for (const auto& K : Sous(O, TEXT("objets"))->Values)
	{
		const FObj Q = K.Value->AsObject();
		FVCHObjet& X = Objets.Add(FName(*FString(K.Key)));
		X.Etat = Txt(Q, TEXT("etat")); X.Texte = Txt(Q, TEXT("texte")); X.Chez = Nom(Q, TEXT("chez")); X.bXY = Q->HasField(TEXT("xy")); X.XY = XY(Tab(Q, TEXT("xy")));
	}
	for (const auto& K : Sous(O, TEXT("points"))->Values) { Points.Add(FName(*FString(K.Key)), XY(K.Value->AsArray())); }
	for (const auto& K : Sous(O, TEXT("contours"))->Values) { Contours.Add(FName(*FString(K.Key)), Ligne(K.Value->AsArray())); }
	for (const auto& K : Sous(O, TEXT("chemins"))->Values) { Chemins.Add(FName(*FString(K.Key)), Ligne(K.Value->AsArray())); }
	for (const auto& V : Tab(O, TEXT("pieges")))
	{
		const FObj Q = V->AsObject();
		Pieges.Add({ XY(Tab(Q, TEXT("xy"))), int32(Nb(Q, TEXT("n"))), Nom(Q, TEXT("etat")), Txt(Q, TEXT("prise")), Txt(Q, TEXT("niche")) });
	}
	for (const auto& V : Tab(O, TEXT("batiments")))
	{
		const auto& R = Tab(V->AsObject(), TEXT("rect"));
		Batiments.Add({ Nom(V->AsObject(), TEXT("id")), FBox2D(FVector2D(R[0]->AsNumber(), R[1]->AsNumber()), FVector2D(R[2]->AsNumber(), R[3]->AsNumber())), Ligne(Tab(V->AsObject(), TEXT("chaine"))) });
	}
	const FObj B = Sous(O, TEXT("bornes"));
	{
		const auto& R = Tab(B, TEXT("rect"));
		Monde = FBox2D(FVector2D(R[0]->AsNumber(), R[1]->AsNumber()), FVector2D(R[2]->AsNumber(), R[3]->AsNumber()));
		PoleBorne = Nom(B, TEXT("parole"));
		const FObj C = Sous(B, TEXT("cour"));
		CourZone = Nom(C, TEXT("zone")); CourQuete = Nom(C, TEXT("quete")); CourMarge = Regle(Nom(C, TEXT("reglage")), 8.f);
		for (const auto& V : Tab(B, TEXT("sorties")))
		{
			Sorties.Add({ Nom(V->AsObject(), TEXT("quete")), Nom(V->AsObject(), TEXT("batiment")), Nom(V->AsObject(), TEXT("drapeau")), ::Noms(V->AsObject(), TEXT("objets")) });
		}
	}
	for (const auto& V : Tab(O, TEXT("obstacles")))
	{
		Obstacle = Points.FindRef(Nom(V->AsObject(), TEXT("point")));
		RayonObstacle = Regle(Nom(V->AsObject(), TEXT("rayon_reglage")), 15.f);
	}
	const FObj Tr = Sous(O, TEXT("traineau"));
	TraineauDepart = Nom(Tr, TEXT("depart")); TraineauVers = Nom(Tr, TEXT("vers")); Meneur = Nom(Tr, TEXT("meneur"));
	TraineauMarche = Nb(Tr, TEXT("marche_s"), 6.0); TraineauHalte = Nb(Tr, TEXT("halte_s"), 16.0);
	for (const auto& K : Sous(O, TEXT("acteurs"))->Values)
	{
		const FObj Q = K.Value->AsObject();
		FVCHFiche& F = Acteurs.AddDefaulted_GetRef();
		F.Id = FName(*FString(K.Key)); F.Corps = Nom(Q, TEXT("corps")); F.XY = Nom(Q, TEXT("xy")); F.Regarde = Nom(Q, TEXT("regarde")); F.Arme = Nom(Q, TEXT("arme")); F.Etape = Nom(Q, TEXT("etape"));
		if (const FName Ps = Nom(Q, TEXT("posture")); !Ps.IsNone()) { F.Posture = Ps; }
		F.Taille = Nb(Q, TEXT("taille"), 1.0); F.bCap = Q->HasField(TEXT("cap")); F.Cap = Nb(Q, TEXT("cap")); F.bFrappable = Oui(Q, TEXT("frappable")); F.bTuque = Oui(Q, TEXT("tuque"));
		const FVector C = XYZ(Tab(Q, TEXT("couleur")));
		F.Couleur = C.IsZero() ? FLinearColor(0.2f, 0.15f, 0.1f) : FLinearColor(C.X, C.Y, C.Z);
	}
	for (const auto& K : Sous(O, TEXT("presents"))->Values)
	{
		FVCHPresence& R = Presences.AddDefaulted_GetRef();
		R.Etape = FName(*FString(K.Key));
		for (const FName N : ::Noms(K.Value->AsObject(), TEXT("apres")))
		{
			FString S = N.ToString();
			if (S.RemoveFromStart(TEXT("mort:"))) { R.Morts.Add(FName(*S)); } else { R.Faits.Add(N); }
		}
		R.Acteurs = ::Noms(K.Value->AsObject(), TEXT("acteurs"));
	}
	for (const FName N : ::Noms(O, TEXT("muets"))) { Muets.Add(N); }
	for (const auto& K : Sous(O, TEXT("morts_hors_script"))->Values) { MortsHorsScript.Add(FName(*FString(K.Key)), EffetsDe(K.Value->AsArray())); }
	Violence = Effets(O, TEXT("violence"));
	FinProvisoire = Txt(O, TEXT("fin_provisoire"));
	const FObj Rp = Sous(O, TEXT("repere"));
	CCarte = XY(Tab(Rp, TEXT("c_carte"))); CVille = XY(Tab(Rp, TEXT("c_ville"))); Theta = Nb(Rp, TEXT("theta"));
	for (const auto& V : Tab(O, TEXT("quetes")))
	{
		FVCHQuete& Q = Quetes.AddDefaulted_GetRef();
		Q.Id = Nom(V->AsObject(), TEXT("id")); Q.Titre = Txt(V->AsObject(), TEXT("titre")); Q.Conditions = Conditions(V->AsObject(), TEXT("conditions"));
		for (const auto& W : Tab(V->AsObject(), TEXT("etapes"))) { Q.Etapes.Add(Etape(W->AsObject())); }
	}
	for (const auto& V : Tab(O, TEXT("moments"))) { FVCHMoment M = Moment(V->AsObject()); const FName N = M.Id; Moments.Add(N, MoveTemp(M)); }
	Erreur = GErreur;
	return Erreur.IsEmpty() && Quetes.Num() > 0;
}

FVector2D FVCHPartie::Ue(const FVector2D& C) const
{
	const FVector2D D = C - CCarte;
	const double c = FMath::Cos(Theta), s = FMath::Sin(Theta);
	return FVector2D((D.X * c + D.Y * s + CVille.X) * 100.0, -(-D.X * s + D.Y * c + CVille.Y) * 100.0);
}

FVector2D FVCHPartie::Carte(const FVector2D& Cm) const
{
	const FVector2D D(Cm.X / 100.0 - CVille.X, -Cm.Y / 100.0 - CVille.Y);
	const double c = FMath::Cos(Theta), s = FMath::Sin(Theta);
	return FVector2D(D.X * c - D.Y * s, D.X * s + D.Y * c) + CCarte;
}

float FVCHPartie::LacetUe(float Cap) const { return FRotator::NormalizeAxis(-(Cap - FMath::RadiansToDegrees(Theta))); }
