#include "Framework/Application/SlateApplication.h"
#include "Misc/CommandLine.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"
#include "MoviePlayer.h"
#include "UObject/UObjectGlobals.h"
#include "VCHabillage.h"
#include "VCProgression.h"

class FVCChargementModule : public IModuleInterface
{
public:
	virtual void StartupModule() override
	{
		if (IsRunningCommandlet() || IsRunningDedicatedServer() || GIsEditor || FParse::Param(FCommandLine::Get(), TEXT("VCSansMenu"))
			|| FCString::Stristr(FCommandLine::Get(), TEXT("-VCPerf=")) || FCString::Stristr(FCommandLine::Get(), TEXT("-ExecutePythonScript")))
		{
			return;
		}
		FVCProgression::Entrer(FVCProgression::Moteur);
		if (GetMoviePlayer())
		{
			// au moment où le moteur demande quoi afficher : le rendu et Slate sont alors prêts
			GetMoviePlayer()->OnPrepareLoadingScreen().AddRaw(this, &FVCChargementModule::Preparer);
		}
		FCoreUObjectDelegates::PreLoadMap.AddLambda([](const FString&) { FVCProgression::Entrer(FVCProgression::Quartier); });
		FCoreUObjectDelegates::PostLoadMapWithWorld.AddLambda([](UWorld*) { FVCProgression::Entrer(FVCProgression::Rues); });
		FCoreDelegates::OnEnginePreExit.AddLambda([] { FVCHabillage::Obtenir().Liberer(); });
	}

private:
	void Preparer()
	{
		if (bFait)
		{
			return;
		}
		bFait = true;                                   // seulement au démarrage : les trajets en jeu ont leur propre voile
		FVCHabillage::Obtenir().Charger();
		FLoadingScreenAttributes A;
		A.bAutoCompleteWhenLoadingCompletes = true;
		A.bMoviesAreSkippable = false;
		A.WidgetLoadingScreen = SNew(SVCChargement);
		GetMoviePlayer()->SetupLoadingScreen(A);
	}
	bool bFait = false;
};

IMPLEMENT_MODULE(FVCChargementModule, VCChargement)
