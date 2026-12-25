import io
def patch(f, old, new, n=1):
    b = io.open(f, 'rb').read().decode('utf-8')
    crlf = '\r\n' in b
    if crlf: old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    assert b.count(old) == n, (f, old, b.count(old))
    io.open(f, 'wb').write(b.replace(old, new).encode('utf-8'))
B = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires/Source/VCHistoires/'
patch(B+'Public/VCJeu.h', '	virtual void CameraRendre(float Fondu = 0.8f) = 0;\n', '	virtual void CameraRendre(float Fondu = 0.8f) = 0;\n	/** Éclairage d\'appoint chaud, sans ombre, pour les visages la nuit ; 0 cd : éteint (éteint aussi au changement d\'étape). */\n	virtual void Lumiere(const FVector& Position, float Candelas) = 0;\n')
H = B+'Public/VCHistoiresSousSysteme.h'
patch(H, '	virtual void CameraRendre(float Fondu) override;\n', '	virtual void CameraRendre(float Fondu) override;\n	virtual void Lumiere(const FVector& Position, float Candelas) override;\n')
patch(H, '	TWeakObjectPtr<ACameraActor> Vue;\n', '	TWeakObjectPtr<ACameraActor> Vue;\n	TWeakObjectPtr<class UPointLightComponent> Appoint;\n')
C = B+'Private/VCHistoiresSousSysteme.cpp'
patch(C, '#include "Camera/CameraComponent.h"', '#include "Camera/CameraComponent.h"\n#include "Components/PointLightComponent.h"')
patch(C, 'void UVCHistoiresSousSysteme::Carton(', '''void UVCHistoiresSousSysteme::Lumiere(const FVector& Position, float Candelas)
{
	UWorld* W = Monde();
	if (!Appoint.IsValid())
	{
		if (Candelas <= 0.f || !W) { return; }
		AActor* A = W->SpawnActor<AActor>();
		if (!A) { return; }
		UPointLightComponent* L = NewObject<UPointLightComponent>(A);
		L->SetMobility(EComponentMobility::Movable);
		A->SetRootComponent(L);
		L->RegisterComponent();
		L->SetCastShadows(false);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetAttenuationRadius(650.f);
		L->SetSourceRadius(25.f);
		L->SetLightColor(FLinearColor(1.f, 0.72f, 0.45f));
		Appoint = L;
	}
	Appoint->SetWorldLocation(Position);
	Appoint->SetIntensity(Candelas);
	Appoint->SetVisibility(Candelas > 0.f);
}

void UVCHistoiresSousSysteme::Carton(''')
# cinéma : clé « lumiere » par plan
K = B+'Private/Objectifs/VCObjCinema.cpp'
patch(K, 'J.Camera(FMath::Lerp(De, Vers, S), FMath::Lerp(R, Rf, S), FMath::Lerp(Ch, VCCle::N(P, TEXT("champ_fin"), Ch), S), VCCle::N(P, TEXT("flou"), 0.f));',
 '''J.Camera(FMath::Lerp(De, Vers, S), FMath::Lerp(R, Rf, S), FMath::Lerp(Ch, VCCle::N(P, TEXT("champ_fin"), Ch), S), VCCle::N(P, TEXT("flou"), 0.f));
			// appoint : à côté de la caméra, à un mètre de ce qu'on regarde
			{
				const FVector Cbl = FMath::Lerp(R, Rf, S), Vc = (FMath::Lerp(De, Vers, S) - Cbl).GetSafeNormal2D();
				J.Lumiere(Cbl + Vc * 130.f + FVector(-Vc.Y, Vc.X, 0) * 70.f + FVector(0, 0, 60), VCCle::N(P, TEXT("lumiere"), 0.f));
			}''')
O = B+'Private/Objectifs/VCObjBase.cpp'
patch(O, '''		virtual void Tick(FVCJeu& J, float) override { if (J.DialogueFini(VCCle::S(Cfg, TEXT("dialogue")))) { J.Reussir(); } }
		virtual bool Touche(FVCJeu& J) override''', '''		virtual void Tick(FVCJeu& J, float) override
		{
			const float Lum = VCCle::N(Cfg, TEXT("lumiere"), 0.f);
			const FVCActeur* A = J.Acteur(VCCle::S(Cfg, TEXT("qui")));
			if (Lum > 0.f && A && J.EnDialogue())
			{
				const FVector Vc = (J.PosJoueur() - A->P).GetSafeNormal2D();
				J.Lumiere(A->P + Vc * 90.f + FVector(-Vc.Y, Vc.X, 0) * 90.f + FVector(0, 0, 190), Lum);
			}
			else if (Lum > 0.f) { J.Lumiere(FVector::ZeroVector, 0.f); }
			if (J.DialogueFini(VCCle::S(Cfg, TEXT("dialogue")))) { J.Lumiere(FVector::ZeroVector, 0.f); J.Reussir(); }
		}
		virtual bool Touche(FVCJeu& J) override''')
patch(O, 'VC_OBJECTIF("parler", FObjParler, "qui dialogue", "invite distance")', 'VC_OBJECTIF("parler", FObjParler, "qui dialogue", "invite distance lumiere")')
P = 'C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/pilote.py'
patch(P, '"Female_Adult_12"', '"Female_Adult_08"')
patch(P, '"regarde": [-350, 38300, 540], "regarde_fin": [-100, 40500, 620]', '"regarde": [-380, 38220, 530], "regarde_fin": [-330, 38600, 540]')
patch(P, '"nom": "Gaston Guidry"', '"nom": "Dédé Guidry"')
patch(P, '"gaston": "Gaston"', '"gaston": "Dédé"')
patch(P, '"Faites parler Gaston"', '"Faites parler le garçon"')
patch(P, '"trosclair": "M. Trosclair"', '"trosclair": "M. Gaston Trosclair"')
# nuit : visages éclairés au bord de l'eau
import re
s = io.open(P, encoding='utf-8').read()
s = s.replace('qui="anatole", dialogue="anatole",', 'qui="anatole", dialogue="anatole", lumiere=7,')
s = s.replace('"champ": 28, "flou": 2.0, "actions": [{"t": 0.3, "qui": "anatole"', '"champ": 28, "flou": 2.0, "lumiere": 3, "actions": [{"t": 0.3, "qui": "anatole"')
s = s.replace('"regarde": ["anatole", 0, -40, 105], "champ": 36, "flou": 2.4, "fondu": True,', '"regarde": ["anatole", 0, -40, 105], "champ": 36, "flou": 2.4, "fondu": True, "lumiere": 8,')
io.open(P, 'w', encoding='utf-8', newline='\n').write(s)
V = 'C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/voix_pilote.py'
s = io.open(V, encoding='utf-8').read()
i = s.index('"trosclair":'); j = s.index('"gaston":')
s = s[:i] + '''# prêteur : la prise 45 que l'utilisateur a retenue (essai « Gaston, prêteur »), même description, même graine
 "trosclair": ("An old Cajun man of sixty, male voice, LOW pitched, deep chest register, masculine. Pawnbroker speaking French with a thick Louisiana bayou accent. "
               "Rough gravelly smoker's voice, sly, slow drawl. Strong character acting.", 45),
 ''' + s[j:]
io.open(V, 'w', encoding='utf-8', newline='\n').write(s)
print("ok")
