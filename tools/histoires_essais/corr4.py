import io
def patch(f, old, new, n=1):
    b = io.open(f, 'rb').read().decode('utf-8')
    crlf = '\r\n' in b
    if crlf: old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    assert b.count(old) == n, (f, old, b.count(old))
    io.open(f, 'wb').write(b.replace(old, new).encode('utf-8'))
R = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/'
patch(R+'VCBayou/Source/VCBayou/Private/VCBayou.cpp', '	if (bABord) { return; }\n	const FVector Q = Plan(P);', '	const FVector Q = Plan(P);')
patch(R+'VCBayou/Source/VCBayou/Public/VCBayou.h', '/** Amène la barque (vide) en P, cm Unreal. */', '/** Amène la barque en P, cm Unreal (avec ceux qui sont dedans). */')
B = R+'VCHistoires/Source/VCHistoires/'
S = B+'Private/VCHistoiresSousSysteme.cpp'
patch(S, '		Teleporter(J, Cap);\n		M->Vider();', '		if (!ABord()) { Teleporter(J, Cap); }          // en barque, c\'est l\'étape qui replace la barque\n		M->Vider();')
# au bayou, l'heure passe toute seule (une heure en 90 s) : on la fige pendant une scène qui en fixe une
patch(S, '''			const float H = Mo.IsNumeric()''', '''			if (Niveau == TEXT("bayou"))
			{
				if (IConsoleVariable* Vit = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse")))
				{
					if (VitesseHeure < 0.f) { VitesseHeure = Vit->GetFloat(); }
					Vit->Set(0.f, ECVF_SetByCode);
				}
			}
			const float H = Mo.IsNumeric()''')
patch(S, '	CameraRendre(0.f);\n	Figer(false);\n	E.bBandes = E.bCinema = E.bPasser = false;', '''	CameraRendre(0.f);
	Figer(false);
	Lumiere(FVector::ZeroVector, 0.f);
	Fanal(1.f);
	if (VitesseHeure >= 0.f)
	{
		if (IConsoleVariable* Vit = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.bayou.heure.vitesse"))) { Vit->Set(VitesseHeure, ECVF_SetByCode); }
		VitesseHeure = -1.f;
	}
	E.bBandes = E.bCinema = E.bPasser = false;''')
patch(S, '	Jauge(-1.f, FString());\n	FermerFiche();\n', '	Jauge(-1.f, FString());\n	FermerFiche();\n	Lumiere(FVector::ZeroVector, 0.f);\n')
patch(B+'Public/VCHistoiresSousSysteme.h', '	TWeakObjectPtr<class UPointLightComponent> Appoint;\n', '	TWeakObjectPtr<class UPointLightComponent> Appoint;\n	float VitesseHeure = -1.f;                  // vitesse de l\'heure du bayou mise de côté\n')
print("ok")
