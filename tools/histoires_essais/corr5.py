import io
def patch(f, old, new, n=1):
    b = io.open(f, 'rb').read().decode('utf-8')
    crlf = '\r\n' in b
    if crlf: old, new = old.replace('\n', '\r\n'), new.replace('\n', '\r\n')
    assert b.count(old) == n, (f, old, b.count(old))
    io.open(f, 'wb').write(b.replace(old, new).encode('utf-8'))
B = 'E:/Cities/CityGame/unreal/VieuxCarre/Plugins/VCHistoires/Source/VCHistoires/'
O = B+'Private/Objectifs/VCObjBase.cpp'
# parler « auto » : la conversation s'ouvre d'elle-même (en barque, F sert à débarquer)
patch(O, '''		virtual void Entrer(FVCJeu& J) override { J.Regarder(VCCle::S(Cfg, TEXT("qui")), TEXT("joueur")); }
		virtual void Tick(FVCJeu& J, float) override
		{''', '''		float T = 0.f;
		bool bOuvert = false;
		virtual void Entrer(FVCJeu& J) override { J.Regarder(VCCle::S(Cfg, TEXT("qui")), TEXT("joueur")); }
		virtual void Tick(FVCJeu& J, float Dt) override
		{
			T += Dt;
			if (!bOuvert && T > 1.f && VCCle::B(Cfg, TEXT("auto")) && !J.EnDialogue() && !J.Parle())
			{
				bOuvert = J.Parler(VCCle::S(Cfg, TEXT("qui")), VCCle::S(Cfg, TEXT("dialogue")));
			}''')
patch(O, '"invite distance lumiere")', '"invite distance lumiere auto")')
M = B+'Private/Objectifs/VCObjMouvement.cpp'
patch(M, '''			if (Pl.Num() >= 4 && !J.ABord()) { J.PlacerBarque(''', '''			if (Pl.Num() >= 4) { J.PlacerBarque(''')
print("ok")
