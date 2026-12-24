// Joue la règle du jeu (VCTraficNoyau.h, le fichier même que compile le greffon VCFoule) sur les circuits du niveau, sans Unreal.
//   python tools/simule_trafic.py C.json --texte C.txt        (circuits en texte)
//   cl /nologo /O2 /EHsc /std:c++20 /I unreal\VieuxCarre\Plugins\VCFoule\Source\VCFoule\Private tools\banc_trafic.cpp /Fe:banc.exe
//   banc.exe C.txt duree images_par_seconde pas_max [part_pietons [part_hors_de_vue]]
// pas_max : chaque véhicule n'est conduit qu'une image sur 1 à pas_max (cadence réduite au loin). Compte recouvrements réels, blocages, temps par image.
#define _CRT_SECURE_NO_WARNINGS
#include "VCTraficNoyau.h"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <memory>
#include <random>
#include <set>
#include <string>

int main(int N, char** A)
{
	if (N < 5) return 1;
	FILE* F = std::fopen(A[1], "r");
	if (!F) return 1;
	const double Duree = std::atof(A[2]), Ips = std::atof(A[3]), Pietons = N > 5 ? std::atof(A[5]) : 0.0;
	const int PasMax = std::atoi(A[4]);
	const bool bDegage = N > 6;                                               // 7e argument : part des instants où un véhicule est hors de vue
	const double PartCachee = bDegage ? std::atof(A[6]) : 0.0;
	VCTrafic::FTrafic T;
	int Nb = 0;
	if (std::fscanf(F, "%d", &Nb) != 1) return 1;
	for (int i = 0; i < Nb; ++i)
	{
		VCTrafic::FVoie P;
		if (std::fscanf(F, "%lf %lf %lf %lf", &P.A.X, &P.A.Y, &P.B.X, &P.B.Y) != 4) return 1;
		T.Passages.push_back(P);
	}
	if (std::fscanf(F, "%d", &Nb) != 1) return 1;
	std::vector<std::unique_ptr<VCTrafic::FVehicule>> V;
	for (int i = 0; i < Nb; ++i)
	{
		auto Ve = std::make_unique<VCTrafic::FVehicule>();
		int Np = 0, Nz = 0;
		VCTrafic::FGabarit G;
		if (std::fscanf(F, "%lf %lf %lf %d %lf %lf", &Ve->Vnom, &Ve->Arret, &Ve->D, &G.N, &G.Ea, &G.Eb) != 6) return 1;
		for (int k = 0; k < G.N; ++k) if (std::fscanf(F, "%lf %lf %lf", &G.P[k].Ar, &G.P[k].Av, &G.P[k].W) != 3) return 1;
		if (std::fscanf(F, "%d", &Np) != 1) return 1;
		std::vector<VCTrafic::FP> P(Np);
		for (auto& Q : P) if (std::fscanf(F, "%lf %lf", &Q.X, &Q.Y) != 2) return 1;
		if (std::fscanf(F, "%d", &Nz) != 1) return 1;
		std::vector<int> Z(Nz);
		for (int& q : Z) if (std::fscanf(F, "%d", &q) != 1) return 1;
		Ve->Id = i;
		Ve->Ch.Prepare(P, Z);
		Ve->Regle(G);
		V.push_back(std::move(Ve));
	}
	std::fclose(F);
	using Horloge = std::chrono::steady_clock;
	int Dep = 0, Sans = 0;
	auto T0 = Horloge::now();
	for (auto& Ve : V) T.Declare(Ve->Ch);
	for (auto& Ve : V) { const double D = Ve->D; if (!T.Ajoute(*Ve)) ++Sans; Dep += Ve->D != D; }
	std::printf("entree %.1f ms, deplaces %d, sans place %d\n", std::chrono::duration<double, std::milli>(Horloge::now() - T0).count(), Dep, Sans);
	std::mt19937 Alea(3);
	std::uniform_real_distribution<double> U(0.0, 1.0);
	std::map<int, std::pair<double, double>> Pietonne;
	std::vector<double> Acc(V.size(), 0.0);
	std::set<std::pair<int, int>> Dedans;
	std::set<int> Longs;
	long long Entrees = 0, Mesures = 0;
	std::vector<double> Temps;
	double Somme = 0.0, Total = 0.0, Max = 0.0, ArretMax = 0.0;
	const long Images = (long)(Duree * Ips);
	for (long Im = 0; Im < Images; ++Im)
	{
		const double Dt = (1.0 / Ips) * (0.6 + 0.8 * U(Alea));                 // images irrégulières
		T.T += Dt;
		std::vector<double> Libre(V.size(), 1e9);
		if (Pietons > 0.0)
		{
			for (size_t i = 0; i < V.size(); ++i)
			{
				auto It = Pietonne.find((int)i);
				if (It == Pietonne.end()) { if (V[i]->V > 50.0 && U(Alea) < Pietons * Dt) It = Pietonne.insert({ (int)i, { T.T + 2.0 + 10.0 * U(Alea), V[i]->D + V[i]->V * V[i]->V / 600.0 + 50.0 } }).first; else continue; }
				if (T.T > It->second.first || V[i]->D > It->second.second + 300.0) Pietonne.erase(It);
				else Libre[i] = std::max(0.0, It->second.second - V[i]->D);
			}
		}
		const auto T1 = Horloge::now();
		for (size_t i = 0; i < V.size(); ++i)
		{
			Acc[i] += Dt;
			const int Pas = 1 + (int)(i % (size_t)PasMax);
			if ((Im + (long)i) % Pas) continue;
			T.Avance(*V[i], std::min(Acc[i], 0.5), Libre[i]);
			if (bDegage && U(Alea) < PartCachee) T.Degage(*V[i]);
			Acc[i] = 0.0;
		}
		const double Ms = std::chrono::duration<double, std::milli>(Horloge::now() - T1).count();
		Total += Ms;
		Temps.push_back(Ms);
		Max = std::max(Max, Ms);
		if (Im % std::max(1L, (long)(Ips / 4)) == 0)
		{
			std::vector<VCTrafic::FStation> E;
			for (auto& Ve : V)
			{
				E.push_back(Ve->Emprise(Ve->D, false));
				for (auto& B : E.back().B) { B.L -= 2.0; B.W -= 2.0; }
				Somme += Ve->V;
				++Mesures;
				ArretMax = std::max(ArretMax, Ve->Arrete);
				if (Ve->Arrete > 60.0) Longs.insert(Ve->Id);
			}
			std::set<std::pair<int, int>> Ici;
			for (size_t i = 0; i < E.size(); ++i) for (size_t j = i + 1; j < E.size(); ++j) if (V[i]->Dedans() && V[j]->Dedans() && VCTrafic::Touche(E[i], E[j])) Ici.insert({ (int)i, (int)j });
			for (const auto& P : Ici) if (!Dedans.count(P)) ++Entrees;
			Dedans.swap(Ici);
		}
	}
	std::nth_element(Temps.begin(), Temps.begin() + Temps.size() / 2, Temps.end());
	// ancienne règle (AvanceVoiture) : chaque voiture compare sa boîte à toutes les autres
	std::vector<VCTrafic::FBoite> Bo;
	for (auto& Ve : V) Bo.push_back(Ve->Emprise(Ve->D, false).B[0]);
	std::vector<double> Anc;
	int Vues = 0;
	for (int r = 0; r < 2001; ++r)
	{
		const auto T2 = Horloge::now();
		for (size_t i = 0; i < Bo.size(); ++i)
		{
			const VCTrafic::FBoite S{ Bo[i].X + Bo[i].Ux * 460.0, Bo[i].Y + Bo[i].Uy * 460.0, Bo[i].Ux, Bo[i].Uy, 220.0, 60.0 };
			for (size_t j = 0; j < Bo.size(); ++j)
			{
				const double Dx = Bo[j].X - S.X, Dy = Bo[j].Y - S.Y;
				if (j == i || Dx * Dx + Dy * Dy > 1e6) continue;
				Vues += VCTrafic::Touche(S, Bo[j]) || VCTrafic::Touche(S, { Bo[j].X + Bo[j].Ux * 460.0, Bo[j].Y + Bo[j].Uy * 460.0, Bo[j].Ux, Bo[j].Uy, 220.0, 60.0 });
			}
		}
		Anc.push_back(std::chrono::duration<double, std::milli>(Horloge::now() - T2).count());
	}
	std::nth_element(Anc.begin(), Anc.begin() + 1000, Anc.end());
	std::printf("mediane %.4f ms par image ; boucle de l'ancienne regle seule %.4f ms (%d)\n", Temps[Temps.size() / 2], Anc[1000], Vues);
	int Encore = 0;
	for (auto& Ve : V) Encore += Ve->Arrete > 60.0;
	std::printf("duree %.0f s, %ld images, recouvrements %lld, arretes plus de 60 s %zu (a la fin %d), arret max %.1f s, vitesse %.2f m/s, %.4f ms par image, max %.3f ms, %.1f stations testees par image, degages %lld\n",
		T.T, Images, Entrees, Longs.size(), Encore, ArretMax, Somme / Mesures / 100.0, Total / Images, Max, (double)T.NbTests / Images, (long long)T.NbDegages);
	return Entrees ? 2 : 0;
}
