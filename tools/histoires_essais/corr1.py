import io
def patch(f, old, new, n=1):
    b = io.open(f, 'rb').read().decode('utf-8')
    crlf = '\r\n' in b
    if crlf: old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    assert b.count(old) == n, (f, old, b.count(old))
    io.open(f, 'wb').write(b.replace(old, new).encode('utf-8'))
S = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires/Source/VCHistoires/Private/'
patch(S + 'VCEssai.cpp', 'case 1:\n		if (EssaiT > 7.f) {',
 '''case 1:
		// on va ensuite au point de découverte, pour voir l'invite comme un joueur qui passe
		if (EssaiT > 4.f && EssaiT - Dt <= 4.f)
		{
			FVector Pd;
			if (Vec3(VCCle::A(VCCle::Obj(H.O, TEXT("decouverte")), TEXT("a")), Pd))
			{
				const FVector Vers = (PosJoueur() - Pd).GetSafeNormal2D();
				Teleporter(Pd + Vers * 320.f, (-Vers).Rotation().Yaw);
			}
		}
		if (EssaiT > 10.f) {''')
E = S + 'VCEcran.cpp'
patch(E, 'if (!E.Toast.IsEmpty() && E.ToastT < 4.5f)', 'if (!E.Toast.IsEmpty() && E.ToastT < 4.5f && !E.bFiche)')
patch(E, 'if (!E.Replique.IsEmpty())', 'if (!E.Replique.IsEmpty() && !E.bFiche)')
patch(E, '''const TArray<FString> Lg = Couper(T, E.Replique, 1150, 28, E.Qui.IsEmpty());
				float Y = (E.Bandes > 0.5f ? 966.f : 900.f) - (Lg.Num() - 1) * 36.f;
				if (!E.Qui.IsEmpty()) { Ombre(T, E.Qui, X, Y - 34, 21,''',
'''// sous les bandes de cinéma : lignes longues, serrées, pour rester dans le noir
				const bool bSous = E.Bandes > 0.5f;
				const float Pas = bSous ? 31.f : 36.f;
				const int32 Corps = bSous ? 26 : 28;
				const TArray<FString> Lg = Couper(T, E.Replique, bSous ? 1560 : 1150, Corps, E.Qui.IsEmpty());
				float Y = (bSous ? 984.f : 900.f) - (Lg.Num() - 1) * (bSous ? 18.f : 36.f);
				if (!E.Qui.IsEmpty()) { Ombre(T, E.Qui, X, Y - (bSous ? 29.f : 34.f), bSous ? 19 : 21,''')
patch(E, 'Ombre(T, S_, X, Y, 28, VCCouleur::Creme.CopyWithNewOpacity(A), 0.5f, E.Qui.IsEmpty()); Y += 36; }', 'Ombre(T, S_, X, Y, Corps, VCCouleur::Creme.CopyWithNewOpacity(A), 0.5f, E.Qui.IsEmpty()); Y += Pas; }')
M = S + 'Objectifs/VCObjMouvement.cpp'
patch(M, '''		float T = 0.f;
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			T += Dt;
			const float D = Dist(J, A->P);
			const float V = Vitesse * (D > 1500.f ? 0.82f : (D < 500.f ? 1.05f : 0.96f));
			if (T > 2.5f && D < VCCle::N(Cfg, TEXT("rattraper"), 220.f))''',
'''		float T = 0.f, Couru = 0.f;
		FVector Avant = FVector::ZeroVector;
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			FVCActeur* A = J.Acteur(Qui());
			if (!A) { return; }
			T += Dt;
			const float D = Dist(J, A->P);
			if (!Avant.IsZero()) { Couru += FVector::Dist2D(Avant, A->P); }
			Avant = A->P;
			// avant « au_moins » cm de course, il garde de l'avance et ne se laisse pas prendre
			const bool bTot = Couru < VCCle::N(Cfg, TEXT("au_moins"), 0.f);
			const float V = Vitesse * (bTot ? (D < 750.f ? 1.75f : 1.1f) : D > 1500.f ? 0.82f : (D < 500.f ? 1.05f : 0.96f));
			if (!bTot && T > 2.5f && D < VCCle::N(Cfg, TEXT("rattraper"), 220.f))''')
patch(M, '"vitesse rattraper perdu pauses echec echec_texte"', '"vitesse rattraper perdu au_moins pauses echec echec_texte"')
P = 'C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/pilote.py'
patch(P, 'vitesse=445, rattraper=230, perdu=4200,', 'vitesse=445, rattraper=230, perdu=4200, au_moins=11000,')
patch(P, 'E("rendezvous", type="cinema", nom="rendezvous", cacher_joueur=True,', 'E("rendezvous", type="cinema", nom="rendezvous", cacher_joueur=True, joueur=[4800, 22200, 20], cap=0,')
patch(P, '"de": ["zephyrin", -170, -110, 185], "vers": ["zephyrin", -130, -75, 170], "regarde": ["joueur", 0, 0, 55], "champ": 38,',
         '"de": ["zephyrin", 360, -90, 165], "vers": ["zephyrin", 270, -55, 160], "regarde": ["zephyrin", 0, 0, 135], "champ": 34,')
I = 'C:/Users/Cyril/AppData/Local/Temp/claude/s/337207651694/scratchpad/h/images.py'
patch(I, 'd.ellipse((448, 500, 578, 630), outline=(150, 40, 34), width=5)\nd.text((470, 544), "PAYÉ"', 'd.ellipse((520, 424, 650, 554), outline=(150, 40, 34), width=5)\nd.text((542, 468), "PAYÉ"')
print("corrigé")
