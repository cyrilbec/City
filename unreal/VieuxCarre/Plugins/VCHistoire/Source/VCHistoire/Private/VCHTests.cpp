// Tests d'automatisation : tools/histoire_essais/tests.sh. Cas unitaires de l'interpréteur (P2_IMPLEMENTATION.md, 5.2), puis scénarios écrits, dans un monde factice.
#include "VCHMoteur.h"

#include "Dom/JsonObject.h"
#include "HAL/FileManager.h"
#include "Misc/AutomationTest.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCHistoireTest, Log, All);

#if WITH_DEV_AUTOMATION_TESTS
namespace
{
	/** Un plan nu : pas de relief, pas de murs ; le regard et l'arme vont où le pilote les met. */
	struct FFactice : IVCHMonde
	{
		FVector2D XY = FVector2D::ZeroVector, Regard = FVector2D(1, 0);
		FName Cible;
		bool bACote = false;
		const FVCHMoteur* M = nullptr;
		FString Sauvegarde;
		TArray<FString> Notes;
		virtual FVector2D Heros() const override { return XY; }
		virtual void PlacerHeros(const FVector2D& X, float Cap) override { XY = X; Regard = FVector2D(FMath::Cos(FMath::DegreesToRadians(Cap)), FMath::Sin(FMath::DegreesToRadians(Cap))); }
		virtual bool Regarde(const FVector2D& X, float Deg, bool) const override { return FVector2D::DotProduct((X - XY).GetSafeNormal(), Regard) >= FMath::Cos(FMath::DegreesToRadians(Deg)); }
		virtual bool Vise(FName A, float) const override { return A == Cible && !bACote; }
		virtual FName Tirer(float Disp, float Portee) override
		{
			FVector2D X;
			if (bACote || !M || !M->Position(Cible, X)) { return NAME_None; }
			const double D = FVector2D::Distance(X, XY);
			return D < Portee && D * FMath::Tan(FMath::DegreesToRadians(Disp * 0.6)) < 0.35 ? Cible : NAME_None;
		}
		virtual void Enregistrer(const FString& J) override { Sauvegarde = J; }
		virtual void Journal(const FString& L) override { Notes.Add(FString::Printf(TEXT("%7.1f  "), M ? M->T : 0.0) + L); }
	};

	FString Racine() { return FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../..")); }

	const FVCHPartie& Donnees()
	{
		static FVCHPartie P;
		static bool bLu = false;
		if (!bLu)
		{
			FString J, E;
			bLu = FFileHelper::LoadFileToString(J, *(FPaths::ProjectDir() / TEXT("Data/histoire/partie.json"))) && P.Lire(J, E);
			if (!bLu) { UE_LOG(LogVCHistoireTest, Error, TEXT("partie.json : %s"), *E); }
		}
		return P;
	}

	struct FJeu
	{
		FFactice F;
		FVCHMoteur M;
		explicit FJeu(const FVCHPartie& P) : M(P, F) { F.M = &M; }
		void Tourner(float Duree, const FVCHEntree& E = FVCHEntree()) { for (float t = 0; t < Duree; t += 1.f / 30.f) { M.Avancer(1.f / 30.f, E); } }
		void Marcher(FVCHEntree& E, const FVector2D& Vers, float Dt)
		{
			const FVector2D U = Vers - F.XY;
			if (U.Size() < 1e-3) { return; }
			F.Regard = U.GetSafeNormal();
			const FVector2D X = F.XY + F.Regard * FMath::Min(double(M.VitesseHeros(E.bCourt) * Dt), U.Size());
			if (M.Permis(F.XY, X)) { F.XY = X; }
		}
		void Jouer(FVCHPilote& Pi, int32 Max = 130000)
		{
			const float Dt = 1.f / 30.f;
			FVCHEntree E;
			for (int32 n = 0; n < Max && Pi.Avancer(M, F.XY, Dt, E); ++n)
			{
				F.Cible = Pi.Cible;
				F.bACote = Pi.bACote;
				if (Pi.bVers) { Marcher(E, Pi.Vers, Dt); }
				if (Pi.bRegard) { F.Regard = (Pi.RegardXY - F.XY).GetSafeNormal(); }
				M.Avancer(Dt, E);
			}
		}
	};

	FVCHSignal Sg(const TCHAR* J)
	{
		FVCHSignal S;
		TSharedPtr<FJsonObject> O;
		FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(FString(J)), O);
		check(VCHLireSignal(O, S));
		return S;
	}

	/** Partie minuscule : un acteur A, un acteur B, un dialogue, une règle ; Corps remplace les moments et les étapes. */
	FString Petite(const TCHAR* Moments, const TCHAR* Etapes)
	{
		return FString::Printf(TEXT(R"({"heros":"h","repere":{"c_carte":[0,0],"c_ville":[0,0],"theta":0},"reglages":{"duree_maintien_s":1.2,"delai_riposte_s":1.5,"carabine.portee_max_m":400,"carabine.cartouches_chargees":6},
"variables":{"v":{"defaut":0,"sauvegardee":true}},"noms":{},"objets":{"carabine":{"etat":"","chez":"h"}},"points":{"ici":[0,0],"loin":[100,0]},"contours":{"lac":[[50,-50],[50,50],[150,50],[150,-50]]},
"pieges":[],"batiments":[],"obstacles":[],"chemins":{},"bornes":{"rect":[-500,-500,500,500],"parole":"x","cour":{"zone":"cour","quete":"zz","reglage":"r"},"sorties":[]},
"traineau":{"depart":"ici","vers":"loin","meneur":"zz"},"acteurs":{"a":{"corps":"homme","xy":"ici","frappable":true},"b":{"corps":"homme","xy":"loin","frappable":true}},
"presents":{},"muets":[],"morts_hors_script":{},"violence":[],"textes":{},"fin_provisoire":"","quetes":[{"id":"q","titre":"","conditions":[],"etapes":[%s]}],"moments":[%s]})"), Etapes, Moments);
	}
	const TCHAR* EtapeNue = TEXT(R"({"id":"e","titre":"","objectif":"","declencheur":{"sorte":"debut_de_partie"},"conditions":[],"heure":9,"vent":0,"reprise":{"point":"ici","cap":0,"posture":"debout"},"fin":"f","lances":["m"],"gestes":[],"paroles":[],"faits":[],"effets_fin":[],"pas":[{"id":"f","quand":{"sorte":"drapeau","drapeau":"fini"},"paroles":[],"lances":[]}],"issues":[]})");
}

#define CAS(Classe, Nom) IMPLEMENT_SIMPLE_AUTOMATION_TEST(Classe, "VCHistoire.Moteur." Nom, EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter) bool Classe::RunTest(const FString&)
#define PETITE(Moments, Etapes) FVCHPartie P; { FString Err; if (!TestTrue(TEXT("lecture"), P.Lire(Petite(Moments, Etapes), Err))) { AddError(Err); return false; } } FJeu J(P); J.M.Neuve(); FFactice& F = J.F; FVCHMoteur& M = J.M; (void)F;

CAS(FVCHC01, "01_TousEvenementEtNiveau")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"tous","de":[{"sorte":"choix","choix":"c"},{"sorte":"drapeau","drapeau":"d"}]}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	M.Evenement(EVCHSignal::Choix, TEXT("h"), TEXT("c")); J.Tourner(0.1f);
	TestEqual(TEXT("niveau faux"), M.EtatDe(TEXT("a")), FName(TEXT("x")));
	M.PoserDrapeau(TEXT("d")); J.Tourner(0.1f);
	TestEqual(TEXT("événement passé"), M.EtatDe(TEXT("a")), FName(TEXT("x")));
	M.Evenement(EVCHSignal::Choix, TEXT("h"), TEXT("c")); J.Tourner(0.1f);
	TestEqual(TEXT("les deux"), M.EtatDe(TEXT("a")), FName(TEXT("y")));
	return true;
}

CAS(FVCHC02, "02_Inverse")
{
	PETITE(TEXT(""), EtapeNue);
	for (const TCHAR* S : { TEXT(R"("sorte":"zone","qui":"h","zone":"lac")"), TEXT(R"("sorte":"mort","qui":"a")"), TEXT(R"("sorte":"drapeau","drapeau":"d")"), TEXT(R"("sorte":"arme_levee","qui":"h","cible":"b","m":200)") })
	{
		const FVCHSignal Oui = Sg(*FString::Printf(TEXT("{%s}"), S)), Non = Sg(*FString::Printf(TEXT("{%s,\"inverse\":true}"), S));
		TestFalse(S, M.Vrai(Oui)); TestTrue(S, M.Vrai(Non));
	}
	F.XY = FVector2D(60, 0); M.Tuer(TEXT("a")); M.PoserDrapeau(TEXT("d")); F.Cible = TEXT("b");
	FVCHEntree E; E.bViseur = true; J.Tourner(0.1f, E);
	for (const TCHAR* S : { TEXT(R"("sorte":"zone","qui":"h","zone":"lac")"), TEXT(R"("sorte":"mort","qui":"a")"), TEXT(R"("sorte":"drapeau","drapeau":"d")"), TEXT(R"("sorte":"arme_levee","qui":"h","cible":"b","m":200)") })
	{
		TestTrue(S, M.Vrai(Sg(*FString::Printf(TEXT("{%s}"), S)))); TestFalse(S, M.Vrai(Sg(*FString::Printf(TEXT("{%s,\"inverse\":true}"), S))));
	}
	return true;
}

CAS(FVCHC03, "03_DistanceAuMort")
{
	PETITE(TEXT(""), EtapeNue);
	const FVCHSignal Pres = Sg(TEXT(R"({"sorte":"distance","qui":"h","op":"<","m":5,"cible":"a"})")), Loin = Sg(TEXT(R"({"sorte":"distance","qui":"h","op":">","m":5,"cible":"b"})"));
	TestTrue(TEXT("près"), M.Vrai(Pres)); TestTrue(TEXT("loin"), M.Vrai(Loin));
	M.Tuer(TEXT("a")); M.Tuer(TEXT("b"));
	TestFalse(TEXT("près, mort"), M.Vrai(Pres)); TestFalse(TEXT("loin, mort"), M.Vrai(Loin));
	return true;
}

CAS(FVCHC04, "04_AttenteRemiseAZero")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"attente","s":2}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[{"etat":"z","signal":{"sorte":"attente","s":2}}]},{"id":"z","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	J.Tourner(1.8f); TestEqual(TEXT("1,8 s"), M.EtatDe(TEXT("a")), FName(TEXT("x")));
	J.Tourner(0.4f); TestEqual(TEXT("2,2 s"), M.EtatDe(TEXT("a")), FName(TEXT("y")));
	J.Tourner(1.4f); TestEqual(TEXT("3,6 s"), M.EtatDe(TEXT("a")), FName(TEXT("y")));
	J.Tourner(0.6f); TestEqual(TEXT("4,2 s"), M.EtatDe(TEXT("a")), FName(TEXT("z")));
	return true;
}

CAS(FVCHC05, "05_PremierPassageUnSeulParImage")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"drapeau","drapeau":"d"}},{"etat":"z","signal":{"sorte":"drapeau","drapeau":"d"}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[{"etat":"z","signal":{"sorte":"drapeau","drapeau":"d"}}]},{"id":"z","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	J.Tourner(0.1f); M.PoserDrapeau(TEXT("d")); M.Avancer(0.03f, FVCHEntree());
	TestEqual(TEXT("première image"), M.EtatDe(TEXT("a")), FName(TEXT("y")));
	M.Avancer(0.03f, FVCHEntree());
	TestEqual(TEXT("seconde image"), M.EtatDe(TEXT("a")), FName(TEXT("z")));
	return true;
}

CAS(FVCHC06, "06_LaMortAvantLeTir")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"fuit","signal":{"sorte":"mort","qui":"b"}},{"etat":"riposte","signal":{"sorte":"tir","qui":"h"}}]},{"id":"fuit","agit":{"sorte":"reste"},"passe_a":[]},{"id":"riposte","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	J.Tourner(0.3f); F.Cible = TEXT("b");
	FVCHEntree E; E.bViseur = true; E.bTire = true; M.Avancer(0.03f, E);
	TestTrue(TEXT("b est mort"), M.S.Morts.Contains(TEXT("b")));
	TestEqual(TEXT("le passage sur la mort gagne"), M.EtatDe(TEXT("a")), FName(TEXT("fuit")));
	return true;
}

CAS(FVCHC07, "07_EvenementSansPassage")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"choix","choix":"c"}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	J.Tourner(0.1f); M.Evenement(EVCHSignal::Choix, TEXT("h"), TEXT("autre")); J.Tourner(1.f);
	TestEqual(TEXT("rien ne change"), M.EtatDe(TEXT("a")), FName(TEXT("x")));
	return true;
}

CAS(FVCHC08, "08_EtatDeLImagePrecedente")
{
	PETITE(TEXT(R"({"id":"m","sorte":"comportement","conditions":[],"acteurs":[{"qui":"a","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"drapeau","drapeau":"d"}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[]}]},{"qui":"b","etats":[{"id":"x","agit":{"sorte":"reste"},"passe_a":[{"etat":"y","signal":{"sorte":"etat","qui":"a","etat":"y"}}]},{"id":"y","agit":{"sorte":"reste"},"passe_a":[]}]}]})"), EtapeNue);
	J.Tourner(0.1f); M.PoserDrapeau(TEXT("d")); M.Avancer(0.03f, FVCHEntree());
	TestEqual(TEXT("a"), M.EtatDe(TEXT("a")), FName(TEXT("y"))); TestEqual(TEXT("b voit l'ancien"), M.EtatDe(TEXT("b")), FName(TEXT("x")));
	M.Avancer(0.03f, FVCHEntree()); TestEqual(TEXT("b, image suivante"), M.EtatDe(TEXT("b")), FName(TEXT("y")));
	return true;
}

namespace { const TCHAR* ScriptM = TEXT(R"({"id":"m","sorte":"script","conditions":[],"ordre_issues":["laisse","moitie","tues"],"declencheurs":[{"id":"d0","signal":{"sorte":"debut_de_partie"}},{"id":"d1","signal":{"sorte":"drapeau","drapeau":"un"}}],"regles":[{"id":"r","quand":"d1","si":{"var":"v","op":"=","valeur":5},"alors":[{"ajoute":"v","de":1}],"issue":"laisse"},{"id":"r2","quand":"d1","alors":[{"ajoute":"v","de":1}]}]})"); }

CAS(FVCHC09, "09_IssuesOrdonneesEffetsUneFois")
{
	PETITE(ScriptM, TEXT(R"({"id":"e","titre":"","objectif":"","declencheur":{"sorte":"debut_de_partie"},"conditions":[],"heure":9,"vent":0,"reprise":{"point":"ici","cap":0,"posture":"debout"},"fin":"f","issue_defaut":"laisse","lances":["m"],"gestes":[],"paroles":[],"faits":[],"effets_fin":[],"pas":[{"id":"f","quand":{"sorte":"drapeau","drapeau":"fini"},"paroles":[],"lances":[]}],"issues":[{"id":"laisse","effets":[]},{"id":"tues","effets":[{"ajoute":"v","de":10}]}]})"));
	J.Tourner(0.1f); M.Monter(TEXT("laisse")); M.Monter(TEXT("tues")); M.Monter(TEXT("moitie"));
	TestEqual(TEXT("tues reste"), M.IssueAtteinte(), FName(TEXT("tues"))); TestFalse(TEXT("rien avant la sortie"), M.S.Vars.Contains(TEXT("v")));
	M.PoserDrapeau(TEXT("fini")); J.Tourner(1.f);
	TestEqual(TEXT("une seule fois"), M.S.Vars.FindRef(TEXT("v")), FString(TEXT("10")));
	return true;
}

CAS(FVCHC10, "10_RegleSiFaux")
{
	PETITE(ScriptM, EtapeNue);
	J.Tourner(0.1f); M.PoserDrapeau(TEXT("un")); J.Tourner(1.f);
	TestTrue(TEXT("aucune issue"), M.IssueAtteinte().IsNone()); TestEqual(TEXT("la règle sans « si » joue une fois"), M.S.Vars.FindRef(TEXT("v")), FString(TEXT("1")));
	return true;
}

namespace { const TCHAR* Dialogue = TEXT(R"({"id":"m","sorte":"dialogue","conditions":[],"filme":false,"debut":["r1"],"repliques":[{"id":"r1","qui":"a","texte":"un","duree_s":1,"signal":{"sorte":"drapeau","drapeau":"d"},"delai_s":2,"defaut":"%s","vers":["r3"],"choix":[{"id":"c1","texte":"oui","vers":"r2"},{"id":"c2","texte":"cache","vers":"r3","signal":{"sorte":"drapeau","drapeau":"jamais"}}]},{"id":"r2","qui":"a","texte":"deux","duree_s":1,"choix":[]},{"id":"r3","qui":"a","texte":"trois","duree_s":1,"choix":[]},{"id":"r4","qui":"a","texte":"quatre","duree_s":1,"choix":[]}]})"); }

CAS(FVCHC11, "11_RepliqueSignalDelaiDefaut")
{
	PETITE(*FString::Printf(TEXT("%s"), *FString(Dialogue).Replace(TEXT("%s"), TEXT("r4"))), EtapeNue);
	J.Tourner(1.f); TestTrue(TEXT("attend son signal"), M.VoixTexte.IsEmpty());
	M.PoserDrapeau(TEXT("d")); J.Tourner(0.5f); TestEqual(TEXT("dite"), M.VoixTexte, FString(TEXT("un")));
	J.Tourner(1.f); TestEqual(TEXT("un seul choix offert"), M.ChoixIds.Num(), 1);
	J.Tourner(4.f); TestTrue(TEXT("défaut"), M.S.Dites.Contains(TEXT("r4"))); TestFalse(TEXT("pas vers"), M.S.Dites.Contains(TEXT("r3"))); TestTrue(TEXT("dialogue fait"), M.S.Faits.Contains(TEXT("m")));
	return true;
}

CAS(FVCHC12, "12_DefautNommeUnChoix")
{
	PETITE(*FString(Dialogue).Replace(TEXT("%s"), TEXT("c1")), EtapeNue);
	M.PoserDrapeau(TEXT("d")); J.Tourner(6.f);
	TestTrue(TEXT("suit le « vers » du choix"), M.S.Dites.Contains(TEXT("r2"))); TestFalse(TEXT("le choix caché n'est pas suivi"), M.S.Dites.Contains(TEXT("r3")));
	return true;
}

CAS(FVCHC13, "13_RepliqueEtFinDe")
{
	PETITE(*FString(Dialogue).Replace(TEXT("%s"), TEXT("c1")), EtapeNue);
	const FVCHSignal R = Sg(TEXT(R"({"sorte":"replique","replique":"r1"})")), D = Sg(TEXT(R"({"sorte":"fin_de","noeud":"m"})"));
	M.PoserDrapeau(TEXT("d")); J.Tourner(0.5f); TestFalse(TEXT("pas encore dite"), M.Vrai(R));
	J.Tourner(1.f); TestTrue(TEXT("dite"), M.Vrai(R)); TestFalse(TEXT("dialogue en cours"), M.Vrai(D));
	J.Tourner(30.f); TestTrue(TEXT("dite, plus tard"), M.Vrai(R)); TestTrue(TEXT("fini"), M.Vrai(D));
	return true;
}

CAS(FVCHC14, "14_DrapeauNonSauvegarde")
{
	PETITE(TEXT(""), TEXT(R"({"id":"e","titre":"","objectif":"","declencheur":{"sorte":"debut_de_partie"},"conditions":[],"heure":9,"vent":0,"reprise":{"point":"ici","cap":0,"posture":"debout"},"fin":"f","lances":[],"gestes":[],"paroles":[],"faits":[],"effets_fin":[],"pas":[{"id":"p","quand":{"sorte":"attente","s":1},"pose":"vu","paroles":[],"lances":[]},{"id":"f","quand":{"sorte":"drapeau","drapeau":"fini"},"paroles":[],"lances":[]}],"issues":[]})"));
	J.Tourner(1.5f); TestTrue(TEXT("posé"), M.Drapeau(TEXT("vu")));
	const FString S = M.Ecrire(); TestFalse(TEXT("absent du fichier"), S.Contains(TEXT("\"vu\"")));
	TestTrue(TEXT("relu"), M.Lire(S)); TestFalse(TEXT("effacé"), M.Drapeau(TEXT("vu")));
	return true;
}

CAS(FVCHC15, "15_ChuteDefaitLaTentative")
{
	FJeu J(Donnees()); FVCHMoteur& M = J.M;
	if (!TestTrue(TEXT("départ"), M.Depart(TEXT("dp.p.2.e5")))) { return false; }
	const FString Avant = M.Ecrire();
	const FVector2D Traineau = M.S.Traineau;
	J.F.Cible = TEXT("virgil_sligh"); J.Tourner(0.5f);
	FVCHEntree E; E.bViseur = true; E.bTire = true; J.M.Avancer(0.03f, E); J.Tourner(0.5f);
	TestTrue(TEXT("Virgil est mort"), M.S.Morts.Contains(TEXT("virgil_sligh"))); TestTrue(TEXT("Toby l'a su"), M.S.Savoirs.Contains(TEXT("toby_harlan:mains_d_en_bas")));
	M.Evenement(EVCHSignal::Coup, TEXT("orrin_sligh"), NAME_None, TEXT("abel")); J.Tourner(3.f);
	TestEqual(TEXT("une chute"), M.Chutes, 1); TestFalse(TEXT("Virgil vit"), M.S.Morts.Contains(TEXT("virgil_sligh"))); TestFalse(TEXT("Toby ne sait plus"), M.S.Savoirs.Contains(TEXT("toby_harlan:mains_d_en_bas")));
	M.S.Traineau = Traineau;                         // il est déjà reparti
	TestEqual(TEXT("état d'avant"), M.Ecrire(), Avant); TestTrue(TEXT("aucune issue"), M.IssueAtteinte().IsNone());
	return true;
}

CAS(FVCHC16, "16_SauvegardeAllerRetour")
{
	FJeu J(Donnees()); FVCHMoteur& M = J.M;
	M.Depart(TEXT("dp.p.2.e4")); M.S.Vars.Add(TEXT("pays.morts_connues"), TEXT("2")); M.S.Morts.Add(TEXT("dewey_sligh")); M.S.Pieges[4] = TEXT("claque"); M.S.Ceinture.Add(TEXT("martre")); M.S.Chargees = 3;
	const FString A = M.Ecrire();
	FJeu K(Donnees()); TestTrue(TEXT("relu"), K.M.Lire(A)); TestEqual(TEXT("identique"), K.M.Ecrire(), A); TestFalse(TEXT("refuse un fichier étranger"), K.M.Lire(TEXT("{}")));
	return true;
}

CAS(FVCHC17, "17_Repere")
{
	const FVector2D U = Donnees().Ue(FVector2D(-940, 3620));
	TestTrue(TEXT("refuge"), U.Equals(FVector2D(-32385.085, -833364.4076), 0.01)); TestTrue(TEXT("retour"), Donnees().Carte(U).Equals(FVector2D(-940, 3620), 1e-4));
	return true;
}

IMPLEMENT_COMPLEX_AUTOMATION_TEST(FVCHScenarios, "VCHistoire.Scenario", EAutomationTestFlags_ApplicationContextMask | EAutomationTestFlags::EngineFilter)
void FVCHScenarios::GetTests(TArray<FString>& Noms, TArray<FString>& Commandes) const
{
	for (const TCHAR* D : { TEXT("p1"), TEXT("p2"), TEXT("tout") })
	{
		TArray<FString> L;
		IFileManager::Get().FindFiles(L, *(Racine() / TEXT("out/scenarios") / D / TEXT("*.json")), true, false);
		for (const FString& X : L) { Noms.Add(FString(D) + TEXT(".") + FPaths::GetBaseFilename(X)); Commandes.Add(Racine() / TEXT("out/scenarios") / D / X); }
	}
}
bool FVCHScenarios::RunTest(const FString& Fichier)
{
	FString Texte, Err;
	FVCHPilote Pi;
	if (!FFileHelper::LoadFileToString(Texte, *Fichier) || !Pi.Lire(Texte, Err)) { AddError(Fichier + TEXT(" : ") + Err); return false; }
	FJeu J(Donnees());
	if (Pi.Depart.IsNone()) { J.M.Neuve(); } else if (!J.M.Depart(Pi.Depart)) { AddError(TEXT("départ inconnu")); return false; }
	J.Jouer(Pi);
	const TArray<FString> R = Pi.Verifier(J.M);
	for (const FString& X : R) { AddError(X); }
	const FString Nom = FPaths::GetBaseFilename(FPaths::GetPath(Fichier)) + TEXT("_") + FPaths::GetBaseFilename(Fichier);
	FFileHelper::SaveStringArrayToFile(J.F.Notes, *(Racine() / TEXT("out/essais_histoire") / Nom + TEXT(".txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogVCHistoireTest, Display, TEXT("LogVCHistoire %s : %.0f s de jeu, %d écarts"), *Nom, J.M.T, R.Num());
	return R.Num() == 0;
}
#endif
