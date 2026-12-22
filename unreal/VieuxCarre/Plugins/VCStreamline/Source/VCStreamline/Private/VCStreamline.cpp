// Génération d'images DLSS (Streamline) : correctif d'adresse et variable vc.fg. Voir docs/UNREAL.md, « Génération d'images ».
//
// Le plantage : le moteur 5.9 livré par Epic range la base vide IModularFeature à 8 octets du début de l'objet ; le compilateur MSVC 14.52 utilisé ici, et les
// binaires livrés par NVIDIA, à 7. Streamline inscrit donc « objet + 7 », le moteur retire 8 et appelle une table de fonctions décalée d'un octet
// (FD3D12Viewport::Init, puis UEngine::SetPresentLatencyMarkerStart). Ici, dès l'inscription d'une de ces trois interfaces, une adresse finissant par 7 est remplacée
// par la suivante. Une adresse déjà alignée n'est pas touchée : si une version à venir règle le problème, ce code ne fait plus rien.
#include "Features/IModularFeature.h"
#include "Features/IModularFeatures.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigUtilities.h"
#include "Misc/CoreDelegates.h"
#include "Misc/Parse.h"
#include "Modules/ModuleManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCStreamline, Log, All);

namespace
{
	bool GActif = false;      // Streamline demandé pour cette partie
	bool GPret = false;       // moteur démarré : ses variables existent

	void Regle(const TCHAR* Nom, int32 Valeur)
	{
		if (IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Nom))
		{
			V->Set(Valeur, ECVF_SetByConsole);
		}
	}

	void Applique(IConsoleVariable* Fg)
	{
		if (!GActif || !GPret)
		{
			return;
		}
		const int32 X = FMath::Clamp(Fg->GetInt(), 0, 6);
		if (X >= 2)
		{
			Regle(TEXT("r.Streamline.DLSSG.FramesToGenerate"), X - 1);
		}
		Regle(TEXT("t.Streamline.Reflex.Enable"), X >= 2 ? 1 : 0);
		Regle(TEXT("r.Streamline.DLSSG.Enable"), X >= 2 ? 1 : 0);
		UE_LOG(LogVCStreamline, Display, TEXT("génération d'images : %s"), X >= 2 ? *FString::Printf(TEXT("x%d"), X) : TEXT("non"));
	}

	TAutoConsoleVariable<int32> CVarFg(TEXT("vc.fg"), 4,
		TEXT("Génération d'images DLSS : 0 non, 2 à 6 images affichées par image calculée (défaut 4)."), FConsoleVariableDelegate::CreateStatic(&Applique), ECVF_Default);

	bool Concerne(const FName& Type)
	{
		return Type == FName("DXGISwapchainProvider") || Type == FName("LatencyMarker") || Type == FName("MaxTickRateHandler");
	}

	bool Decalee(const IModularFeature* F)
	{
		return (UPTRINT(F) & 7) == 7;
	}

	IModularFeature* Suivante(IModularFeature* F)
	{
		return reinterpret_cast<IModularFeature*>(UPTRINT(F) + 1);
	}
}

class FVCStreamlineModule : public IModuleInterface
{
	virtual void StartupModule() override
	{
		// jamais dans l'éditeur, les commandlets, le rendu hors écran (aucune fenêtre à alimenter) ; -VCSansFG pour jouer sans
		GActif = !GIsEditor && !IsRunningCommandlet() && FApp::CanEverRender() && !FParse::Param(FCommandLine::Get(), TEXT("RenderOffScreen")) && !FParse::Param(FCommandLine::Get(), TEXT("VCSansFG"));
		if (!GActif)
		{
			return;
		}
		IModularFeatures& M = IModularFeatures::Get();
		Inscrit = M.OnModularFeatureRegistered().AddLambda([](const FName& Type, IModularFeature* F)
		{
			if (Concerne(Type) && Decalee(F))
			{
				IModularFeatures::Get().UnregisterModularFeature(Type, F);
				IModularFeatures::Get().RegisterModularFeature(Type, Suivante(F));
				UE_LOG(LogVCStreamline, Display, TEXT("%s : adresse corrigée d'un octet"), *Type.ToString());
			}
		});
		Retire = M.OnModularFeatureUnregistered().AddLambda([](const FName& Type, IModularFeature* F)
		{
			static bool bEnCours = false;
			if (!bEnCours && Concerne(Type) && Decalee(F) && bFermeture)
			{
				TGuardValue<bool> Garde(bEnCours, true);
				IModularFeatures::Get().UnregisterModularFeature(Type, Suivante(F));
			}
		});
		FCoreDelegates::OnEnginePreExit.AddLambda([]() { bFermeture = true; });
		// l'ini garde 0 : sans ce greffon, Streamline reste éteint et rien ne plante
		// (priorité de la ligne de commande : dans le .exe, l'ini est relu après ce module et remettrait 0)
		UE::ConfigUtilities::OnSetCVarFromIniEntry(*GEngineIni, TEXT("r.Streamline.InitializePlugin"), TEXT("1"), ECVF_SetByCommandline);
		FCoreDelegates::OnFEngineLoopInitComplete.AddLambda([]()
		{
			GPret = true;
			if (FParse::Param(FCommandLine::Get(), TEXT("VCFocus")))      // essais écran verrouillé : DLSS-G s'arrête dès que la fenêtre n'a plus le focus
			{
				FApp::SetHasFocusFunction([]() { return true; });
			}
			Applique(CVarFg.AsVariable());
		});
	}

	virtual void ShutdownModule() override
	{
		if (GActif)
		{
			IModularFeatures::Get().OnModularFeatureRegistered().Remove(Inscrit);
			IModularFeatures::Get().OnModularFeatureUnregistered().Remove(Retire);
		}
	}

	static inline bool bFermeture = false;
	FDelegateHandle Inscrit, Retire;
};

IMPLEMENT_MODULE(FVCStreamlineModule, VCStreamline)
