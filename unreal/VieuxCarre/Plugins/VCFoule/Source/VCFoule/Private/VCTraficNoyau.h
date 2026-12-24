// Circulation sans recouvrement : la règle, sans rien d'Unreal (compilable seule : tools/banc_trafic.cpp la compare au simulateur Python).
//
// Même règle, mêmes noms et mêmes constantes que unreal/scripts/trafic.py (qui l'explique) : changer les deux.
// Un véhicule réserve, par stations de 50 cm sur son circuit, la place qu'il occupe et celle qu'il lui faut pour s'arrêter ; une station n'est accordée
// que si ses boîtes ne touchent aucune station réservée par un autre ; il ne dépasse jamais la dernière accordée. Aucun recouvrement n'est donc
// possible, quels que soient la cadence et le temps écoulé. Un carrefour est accordé en entier, sortie comprise, ou pas du tout.
// Unités : cm, secondes.
#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <deque>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace VCTrafic
{
	constexpr double PAS = 50.0, ECART_AV = 150.0, JEU = 10.0, MARGE_CROISEMENT = 700.0, PROLONGE = 900.0, ARRET_AVANT = 60.0, MARGE_PASSAGE = 180.0;
	constexpr double FREIN = 180.0, ACCEL = 130.0, FREIN_FORT = 450.0, ACC_LAT = 170.0, CASE = 950.0, REESSAI = 0.2, AGE_PRIORITE = 5.0, TENUE = 20.0, PAUSE = 4.0, FILE_LONGUE = 6.0, ARRET_FILE = 0.7, COINCE = 40.0;

	struct FP { double X = 0.0, Y = 0.0; };
	inline double Dist(const FP& A, const FP& B) { return std::hypot(B.X - A.X, B.Y - A.Y); }

	/** Boîte orientée : centre, axe avant, demi-longueur, demi-largeur. */
	struct FBoite { double X = 0.0, Y = 0.0, Ux = 1.0, Uy = 0.0, L = 0.0, W = 0.0; };

	inline bool Touche(const FBoite& A, const FBoite& B)
	{
		const double Dx = B.X - A.X, Dy = B.Y - A.Y, C = std::fabs(A.Ux * B.Ux + A.Uy * B.Uy), S = std::fabs(A.Ux * B.Uy - A.Uy * B.Ux);
		if (std::fabs(Dx * A.Ux + Dy * A.Uy) > A.L + B.L * C + B.W * S || std::fabs(Dy * A.Ux - Dx * A.Uy) > A.W + B.L * S + B.W * C) return false;
		return !(std::fabs(Dx * B.Ux + Dy * B.Uy) > B.L + A.L * C + A.W * S || std::fabs(Dy * B.Ux - Dx * B.Uy) > B.W + A.L * S + A.W * C);
	}

	/** Partie d'un véhicule le long de son axe (arrière, avant, demi-largeur). */
	struct FPartie { double Ar = 0.0, Av = 0.0, W = 0.0; };
	struct FGabarit { FPartie P[2]; int N = 1; double Ea = 0.0, Eb = 0.0; };      // Ea, Eb : essieu arrière et point avant, guidés par le chemin

	struct FVoie { FP A, B; };

	/** Tronçon sans arrêt : dernière station avant, première station après ; bArret : carrefour (marquer l'arrêt), sinon simple passage de piétons. */
	struct FZone
	{
		long A = 0, B = 0;
		bool bArret = false;
		bool operator<(const FZone& O) const { return A != O.A ? A < O.A : B < O.B; }
	};
	struct FCle
	{
		int64_t V[4];
		bool operator==(const FCle& O) const { return V[0] == O.V[0] && V[1] == O.V[1] && V[2] == O.V[2] && V[3] == O.V[3]; }
	};
	struct FHacheCle { size_t operator()(const FCle& C) const { size_t H = 1469598103u; for (int64_t v : C.V) H = (H ^ (size_t)v) * 1099511628211ull; return H; } };
	using FVoies = std::unordered_map<FCle, FVoie, FHacheCle>;

	/** Circuit fermé de Circulation.circuit (foule.py) : 11 points par voie, les 4 premiers pour la zone d'arrêt, les 7 autres pour l'arrondi. */
	struct FChemin
	{
		std::vector<FP> Pts;
		std::vector<double> Cum;
		std::vector<std::pair<double, double>> Arcs;
		std::vector<FVoie> Voies;
		std::vector<double> Croise, Passages;
		std::unordered_set<FCle, FHacheCle> Vues;
		FP Min, Max;                              // cadre du circuit
		double L = 0.0, Pas = PAS;
		int N = 1;

		void Prepare(const std::vector<FP>& P, const std::vector<int>& Zone)
		{
			Pts = P;
			const int n = (int)Pts.size();
			Cum.assign(1, 0.0);
			for (int i = 0; i < n; ++i) Cum.push_back(Cum.back() + Dist(Pts[i], Pts[(i + 1) % n]));
			Min = Max = Pts[0];
			for (const FP& Q : Pts) { Min.X = std::min(Min.X, Q.X); Min.Y = std::min(Min.Y, Q.Y); Max.X = std::max(Max.X, Q.X); Max.Y = std::max(Max.Y, Q.Y); }
			L = Cum.back();
			N = std::max(1, (int)std::ceil(L / PAS));
			Pas = L / N;
			std::vector<int> Fins;
			for (size_t q = 0; q < Zone.size(); ++q) if (q + 1 == Zone.size() || Zone[q + 1] != Zone[q] + 1) Fins.push_back(Zone[q]);
			for (int i : Fins) if (i + 8 < n) Arcs.push_back({ Cum[i + 2], Cum[i + 8] });
			for (size_t q = 0; q < Fins.size(); ++q) Voies.push_back({ Pts[(Fins[q] + 8) % n], Pts[(Fins[(q + 1) % Fins.size()] + 2) % n] });
		}

		FP Pos(double S) const
		{
			S = std::fmod(S, L);
			if (S < 0.0) S += L;
			const int n = (int)Pts.size();
			int i = (int)(std::upper_bound(Cum.begin(), Cum.end(), S) - Cum.begin()) - 1;
			i = std::min(std::max(i, 0), n - 1);
			const FP &A = Pts[i], &B = Pts[(i + 1) % n];
			const double D = Cum[i + 1] - Cum[i], T = D > 1e-6 ? (S - Cum[i]) / D : 0.0;
			return { A.X + (B.X - A.X) * T, A.Y + (B.Y - A.Y) * T };
		}

		/** Le segment, allongé de M à chaque bout, ne peut pas couper le circuit. */
		bool Hors(const FVoie& S, double M) const
		{
			return std::max(S.A.X, S.B.X) + M < Min.X || std::min(S.A.X, S.B.X) - M > Max.X || std::max(S.A.Y, S.B.Y) + M < Min.Y || std::min(S.A.Y, S.B.Y) - M > Max.Y;
		}

		/** Chemins de piétons qui traversent le circuit, passages en milieu de rue compris. */
		void AjoutePassages(const std::vector<FVoie>& Segments)
		{
			const int n = (int)Pts.size();
			for (const FVoie& Sg : Segments)
			{
				const double Ls = Dist(Sg.A, Sg.B);
				if (Ls < 1.0 || Hors(Sg, 1.0)) continue;
				const double Ux = (Sg.B.X - Sg.A.X) / Ls, Uy = (Sg.B.Y - Sg.A.Y) / Ls;
				double Cp = (Pts[0].Y - Sg.A.Y) * Ux - (Pts[0].X - Sg.A.X) * Uy;
				for (int i = 0; i < n; ++i)
				{
					const FP &P = Pts[i], &Q = Pts[(i + 1) % n];
					const double C0 = Cp, C1 = (Q.Y - Sg.A.Y) * Ux - (Q.X - Sg.A.X) * Uy, D = Cum[i + 1] - Cum[i];
					Cp = C1;
					if (C0 * C1 > 0.0 || D < 1e-6 || std::fabs(C1 - C0) / D < 0.42) continue;
					const double T = C0 / (C0 - C1), Al = (P.X + (Q.X - P.X) * T - Sg.A.X) * Ux + (P.Y + (Q.Y - P.Y) * T - Sg.A.Y) * Uy;
					if (Al >= 0.0 && Al <= Ls) Passages.push_back(Cum[i] + T * D);
				}
			}
		}

		bool AjouteVoies(const FVoies& Toutes)
		{
			bool bChange = false;
			const int n = (int)Pts.size();
			for (const auto& Kv : Toutes)
			{
				if (!Vues.insert(Kv.first).second) continue;
				const FP &A = Kv.second.A, &B = Kv.second.B;
				const double Lv = Dist(A, B);
				if (Lv < 1.0 || Hors(Kv.second, PROLONGE)) continue;
				const double Ux = (B.X - A.X) / Lv, Uy = (B.Y - A.Y) / Lv;
				double Cp = (Pts[0].Y - A.Y) * Ux - (Pts[0].X - A.X) * Uy;
				for (int i = 0; i < n; ++i)
				{
					const FP &P = Pts[i], &Q = Pts[(i + 1) % n];
					const double C0 = Cp, C1 = (Q.Y - A.Y) * Ux - (Q.X - A.X) * Uy, D = Cum[i + 1] - Cum[i];
					Cp = C1;
					if (C0 * C1 > 0.0 || C0 == C1) continue;
					if (D < 1e-6 || std::fabs(C1 - C0) / D < 0.42) continue;      // moins de 25 degrés : même voie, ou insertion
					const double T = C0 / (C0 - C1), Al = (P.X + (Q.X - P.X) * T - A.X) * Ux + (P.Y + (Q.Y - P.Y) * T - A.Y) * Uy;
					if (Al > -PROLONGE && Al < Lv + PROLONGE) { Croise.push_back(Cum[i] + T * D); bChange = true; }
				}
			}
			return bChange;
		}
	};

	inline FCle Cle(const FVoie& V)
	{
		return { { (int64_t)std::llround(V.A.X / 20.0), (int64_t)std::llround(V.A.Y / 20.0), (int64_t)std::llround(V.B.X / 20.0), (int64_t)std::llround(V.B.Y / 20.0) } };
	}

	struct FStation { double X = 0.0, Y = 0.0, R = 0.0; FBoite B[2]; int N = 1; };

	inline bool Touche(const FStation& A, const FStation& B)
	{
		const double Dx = B.X - A.X, Dy = B.Y - A.Y, R = A.R + B.R;
		if (Dx * Dx + Dy * Dy >= R * R) return false;
		for (int i = 0; i < A.N; ++i) for (int j = 0; j < B.N; ++j) if (Touche(A.B[i], B.B[j])) return true;
		return false;
	}

	struct FVehicule
	{
		int Id = -1;
		FChemin Ch;
		FGabarit G;
		double Vnom = 450.0, Arret = 2.0, D = 0.0, V = 0.0;
		double Ar = 0.0, Av = 0.0;
		long KA = 0, KB = -1;                     // stations réservées (KB < KA : hors circulation)
		double Att = 0.0, Essai = 0.0, Arrete = 0.0, File = 0.0, Repit = 0.0;
		int Bloqueur = -1;
		std::vector<FZone> Zones;
		std::vector<short> ZoneK;                 // par station : indice du tronçon sans arrêt, -1 ailleurs
		std::vector<float> VMax;                  // par station : vitesse permise par le virage (cm/s)
		std::deque<int64_t> Cles;                 // case de la grille de chaque station réservée
		bool bVieux = false;                      // attend depuis longtemps à la ligne : les plus jeunes laissent passer
		double TVieux = 0.0;
		FZone ZVieux;

		bool Dedans() const { return KB >= KA; }

		void Regle(const FGabarit& Ga)
		{
			G = Ga;
			Ar = -G.P[0].Ar;
			Av = G.P[G.N - 1].Av;
		}

		void CalcZones()
		{
			Zones.clear();
			std::vector<FZone> Z;
			const auto Met = [&](double A, double B, bool bArret) { Z.push_back({ (long)std::floor((A - ARRET_AVANT - Av) / Ch.Pas), (long)std::ceil((B + 30.0 + Ar) / Ch.Pas), bArret }); };
			for (const auto& A : Ch.Arcs) Met(A.first, A.second, true);
			for (double S : Ch.Croise) Met(S - MARGE_CROISEMENT, S + MARGE_CROISEMENT, true);
			for (double S : Ch.Passages) Met(S - MARGE_PASSAGE, S + MARGE_PASSAGE, false);
			std::sort(Z.begin(), Z.end());
			for (const FZone& P : Z)
			{
				if (!Zones.empty() && P.A <= Zones.back().B)
				{
					Zones.back().B = std::max(Zones.back().B, P.B);
					Zones.back().bArret |= P.bArret;
				}
				else Zones.push_back(P);
			}
			while (Zones.size() > 1 && Zones.back().B - Ch.N >= Zones.front().A)
			{
				Zones.front().A = std::min(Zones.front().A, Zones.back().A - Ch.N);
				Zones.front().B = std::max(Zones.front().B, Zones.back().B - Ch.N);
				Zones.front().bArret |= Zones.back().bArret;
				Zones.pop_back();
			}
			ZoneK.assign((size_t)Ch.N, -1);
			for (size_t q = 0; q < Zones.size(); ++q)
			{
				for (long K = Zones[q].A + 1; K <= Zones[q].B; ++K) { short& I = ZoneK[(size_t)(((K % Ch.N) + Ch.N) % Ch.N)]; if (I < 0) I = (short)q; }
			}
			if (VMax.empty())
			{
				for (int K = 0; K < Ch.N; ++K)
				{
					FP P0, U0, P1, U1;
					Pose(K * Ch.Pas, P0, U0);
					Pose(K * Ch.Pas + 300.0, P1, U1);
					const double A = std::fabs(U0.X * U1.Y - U0.Y * U1.X);
					VMax.push_back(A > 0.05 ? (float)std::max(150.0, std::sqrt(ACC_LAT * 300.0 / A)) : 1e9f);
				}
			}
		}

		/** Tronçon sans arrêt où se trouve la station K (A < K <= B), dans la numérotation de K. */
		bool ZoneDe(long K, FZone& Z) const
		{
			const long n = Ch.N, M = ((K % n) + n) % n;
			const int I = ZoneK[(size_t)M];
			if (I < 0) return false;
			const FZone& P = Zones[(size_t)I];
			for (long d : { 0L, n, -n }) if (P.A + d < M && M <= P.B + d) { Z = { P.A + d + K - M, P.B + d + K - M, P.bArret }; return true; }
			return false;
		}

		void Pose(double S, FP& C, FP& U) const
		{
			const FP A = Ch.Pos(S + G.Ea), B = Ch.Pos(S + G.Eb);
			const double D0 = Dist(A, B), Dd = D0 > 0.0 ? D0 : 1.0, M = 0.5 * (G.Ea + G.Eb);
			U = { (B.X - A.X) / Dd, (B.Y - A.Y) / Dd };
			C = { 0.5 * (A.X + B.X) - U.X * M, 0.5 * (A.Y + B.Y) - U.Y * M };
		}

		FStation Emprise(double S, bool bMarge) const
		{
			FP C, U;
			Pose(S, C, U);
			FStation E;
			E.N = G.N;
			double Wm = 0.0;
			for (int i = 0; i < G.N; ++i)
			{
				double R = G.P[i].Ar, A = G.P[i].Av, W = G.P[i].W;
				if (bMarge) { if (i == 0) R -= JEU; W += JEU; if (i == G.N - 1) A += ECART_AV; }
				const double M = 0.5 * (R + A);
				E.B[i] = { C.X + U.X * M, C.Y + U.Y * M, U.X, U.Y, 0.5 * (A - R), W };
				Wm = std::max(Wm, W);
			}
			const double M = 0.5 * (Av + ECART_AV - Ar);
			E.X = C.X + U.X * M;
			E.Y = C.Y + U.Y * M;
			E.R = std::hypot(0.5 * (Av + ECART_AV + Ar) + JEU, Wm);
			return E;
		}

		FStation Station(long K) const { return Emprise((double)(((K % Ch.N) + Ch.N) % Ch.N) * Ch.Pas, true); }
	};

	class FTrafic
	{
	public:
		double T = 0.0;
		int64_t NbEssais = 0, NbTests = 0, NbRefus = 0, NbDegages = 0;
		double ProchainDegage = 0.0;
		std::unordered_map<int, FVehicule*> V;
		std::vector<FVoie> Passages;              // chemins de piétons (Data/trafic.json)

		int Occupant(int Id, const FStation& E)
		{
			++NbTests;
			const float Ex = (float)E.X, Ey = (float)E.Y, Er = (float)E.R + 1.f;
			const int Cx = (int)std::floor(E.X / CASE), Cy = (int)std::floor(E.Y / CASE);
			for (int i = Cx - 1; i <= Cx + 1; ++i)
			{
				for (int j = Cy - 1; j <= Cy + 1; ++j)
				{
					const auto It = Grille.find(Clef(i, j));
					if (It == Grille.end()) continue;
					const FCase& Ca = It->second;
					for (size_t q = 0; q < Ca.Cercles.size(); ++q)
					{
						const FCercle& R = Ca.Cercles[q];
						const float Dx = R.X - Ex, Dy = R.Y - Ey, Rr = R.R + Er;
						if (Dx * Dx + Dy * Dy < Rr * Rr && R.Id != Id && Touche(E, Ca.Stations[q])) return R.Id;
					}
				}
			}
			return -1;
		}

		/** Voies d'un circuit qui va entrer : les déclarer toutes avant d'ajouter plusieurs véhicules évite de refaire les croisements à chacun. */
		void Declare(const FChemin& C)
		{
			for (const FVoie& W : C.Voies) if (Voies.insert({ Cle(W), W }).second) bNouvelles = true;
		}

		/** Entre à sa distance D, ou à la première place libre après, hors carrefour (déplacé : là où `Loin` accepte). Faux : aucune place sur son circuit. */
		bool Ajoute(FVehicule& Ve, const std::function<bool(const FP&)>& Loin = nullptr)
		{
			Declare(Ve.Ch);
			if (bNouvelles) for (auto& Kv : V) if (Kv.second->Ch.AjouteVoies(Voies)) Kv.second->CalcZones();
			bNouvelles = false;
			Ve.Ch.AjouteVoies(Voies);
			if (Ve.Ch.Passages.empty()) Ve.Ch.AjoutePassages(Passages);
			Ve.CalcZones();
			const long n = Ve.Ch.N, K0 = (long)(Ve.D / Ve.Ch.Pas);
			FZone Z;
			for (long i = 0; i < n; ++i)
			{
				const long K = (K0 + i) % n;
				if (Ve.ZoneDe(K, Z) || Ve.ZoneDe(K + 1, Z)) continue;
				if (Loin && i) { FP C, U; Ve.Pose((double)K * Ve.Ch.Pas, C, U); if (!Loin(C)) continue; }
				const FStation E0 = Ve.Station(K), E1 = Ve.Station(K + 1);
				if (Occupant(Ve.Id, E0) >= 0 || Occupant(Ve.Id, E1) >= 0) continue;
				if (i) Ve.D = (double)K * Ve.Ch.Pas;
				Ve.KA = K;
				Ve.KB = K + 1;
				Ve.V = 0.0;
				Prend(Ve, K, E0);
				Prend(Ve, K + 1, E1);
				V[Ve.Id] = &Ve;
				return true;
			}
			return false;
		}

		/** Un véhicule coincé (Arrete > COINCE) quitte sa file pour une place libre plus loin sur son circuit, hors carrefour, là où `Loin` accepte. À n'appeler
		 *  que s'il est hors de vue. C'est le seul remède sûr aux blocages en boucle (chacun attend la place du suivant). Au plus un par seconde. */
		bool Degage(FVehicule& Ve, const std::function<bool(const FP&)>& Loin = nullptr)
		{
			if (!Ve.Dedans() || Ve.Arrete < COINCE || T < ProchainDegage) return false;
			ProchainDegage = T + 1.0;
			const long n = Ve.Ch.N, K0 = (long)(Ve.D / Ve.Ch.Pas) + n / 3;
			FZone Z;
			for (long i = 0; i < n / 2; i += 4)
			{
				const long K = (K0 + i) % n;
				if (K + 1 >= n || Ve.ZoneDe(K, Z) || Ve.ZoneDe(K + 1, Z)) continue;
				if (Loin) { FP C, U; Ve.Pose((double)K * Ve.Ch.Pas, C, U); if (!Loin(C)) continue; }
				const FStation E0 = Ve.Station(K), E1 = Ve.Station(K + 1);
				if (Occupant(Ve.Id, E0) >= 0 || Occupant(Ve.Id, E1) >= 0) continue;
				Retire(Ve);
				Ve.D = (double)K * Ve.Ch.Pas;
				Ve.KA = K;
				Ve.KB = K + 1;
				Ve.V = Ve.Arrete = Ve.File = Ve.Att = Ve.Essai = 0.0;
				Ve.bVieux = false;
				Ve.Bloqueur = -1;
				Prend(Ve, K, E0);
				Prend(Ve, K + 1, E1);
				V[Ve.Id] = &Ve;
				++NbDegages;
				return true;
			}
			return false;
		}

		void Retire(FVehicule& Ve)
		{
			if (!Ve.Dedans()) return;
			for (long K = Ve.KA; K <= Ve.KB; ++K) Rend(Ve, K);
			Ve.KA = 0;
			Ve.KB = -1;
			V.erase(Ve.Id);
		}

		/** Un pas : réserve devant, règle la vitesse, avance, rend les stations passées. LibrePieton : cm libres avant l'arrêt devant un piéton. */
		void Avance(FVehicule& Ve, double Dt, double LibrePieton)
		{
			if (Dt <= 0.0 || !Ve.Dedans()) return;
			const FChemin& C = Ve.Ch;
			if (Ve.V <= 0.0 && T < Ve.Essai && (double)Ve.KB * C.Pas - Ve.D < 1.0)      // arrêté au bout de sa réservation, demande refusée il y a un instant
			{
				Ve.Arrete += Dt;
				Ve.File += Dt;
				if (Ve.Att > 0.0) Ve.Att += Dt;
				return;
			}
			const double Vv = std::min(Ve.Vnom, Ve.V + ACCEL * 0.6);
			Etend(Ve, (long)std::ceil((Ve.D + Vv * (0.6 + Dt) + Vv * Vv / (2.0 * FREIN)) / C.Pas) + 1, Dt);
			const double Reste = std::max(0.0, (double)Ve.KB * C.Pas - Ve.D);
			double Vise = std::min(Ve.Vnom, std::min(std::sqrt(2.0 * FREIN * Reste), std::sqrt(600.0 * std::max(0.0, LibrePieton))));
			Vise = std::min(Vise, (double)Ve.VMax[(size_t)std::min((long)(Ve.D / C.Pas), (long)C.N - 1)]);
			const double Fr = LibrePieton < 1e8 ? FREIN_FORT : 1.5 * FREIN;
			Ve.V += std::min(ACCEL * Dt, std::max(-Fr * Dt, Vise - Ve.V));
			double Pas = std::min(std::max(Ve.V, 0.0) * Dt, Reste);
			if (Reste > 0.0 && Reste < 6.0 && LibrePieton > 1e8) Pas = std::min(Reste, std::max(Pas, 15.0 * Dt));
			if (Pas >= Reste) Ve.V = std::min(Ve.V, Pas / Dt);
			Ve.D += Pas;
			if (Ve.V < 100.0) Ve.File += Dt;
			Ve.Arrete = Ve.V < 5.0 ? Ve.Arrete + Dt : 0.0;
			while (Ve.KA < (long)(Ve.D / C.Pas + 1e-6) && Ve.KA < Ve.KB) Rend(Ve, Ve.KA++);
			if (Ve.D >= C.L)
			{
				Ve.D -= C.L;
				Ve.KA -= C.N;
				Ve.KB -= C.N;
				Ve.ZVieux.A -= C.N;
				Ve.ZVieux.B -= C.N;
			}
		}

	private:
		struct FCercle { float X, Y, R; int Id; long K; };      // le tri par cercle ne lit que ceci
		struct FCase { std::vector<FCercle> Cercles; std::vector<FStation> Stations; };
		std::unordered_map<int64_t, FCase> Grille;
		FVoies Voies;
		std::vector<FStation> Tampon;
		bool bNouvelles = false;

		static int64_t Clef(int I, int J) { return ((int64_t)I << 32) ^ (int64_t)(uint32_t)J; }
		static int64_t Clef(const FStation& E) { return Clef((int)std::floor(E.X / CASE), (int)std::floor(E.Y / CASE)); }
		static long Mod(long K, long N) { return ((K % N) + N) % N; }

		// toujours par ordre : la suivante à l'avant, la plus ancienne à l'arrière
		void Prend(FVehicule& Ve, long K, const FStation& E)
		{
			const int64_t C = Clef(E);
			Ve.Cles.push_back(C);
			FCase& Ca = Grille[C];
			Ca.Cercles.push_back({ (float)E.X, (float)E.Y, (float)E.R, Ve.Id, Mod(K, Ve.Ch.N) });
			Ca.Stations.push_back(E);
		}

		void Rend(FVehicule& Ve, long K)
		{
			FCase& Ca = Grille[Ve.Cles.front()];
			std::vector<FCercle>& L = Ca.Cercles;
			Ve.Cles.pop_front();
			const long M = Mod(K, Ve.Ch.N);
			for (size_t i = 0; i < L.size(); ++i) if (L[i].Id == Ve.Id && L[i].K == M) 
			{
				L[i] = L.back();
				L.pop_back();
				Ca.Stations[i] = Ca.Stations.back();
				Ca.Stations.pop_back();
				return;
			}
		}

		void Etend(FVehicule& Ve, long Voulu, double Dt)
		{
			const long n = Ve.Ch.N;
			while (Ve.KB < Voulu && Ve.KB - Ve.KA < n - 2)
			{
				FZone Z;
				const bool bZ = Ve.ZoneDe(Ve.KB + 1, Z);
				long Fin = Ve.KB + 1;
				if (bZ)
				{
					Fin = Z.B;
					if (Z.A == Ve.KB && Z.bArret)                     // à la ligne : marquer l'arrêt, puis demander tout le carrefour
					{
						if ((double)Ve.KB * Ve.Ch.Pas - Ve.D < 40.0 && Ve.V < 25.0) Ve.Att += Dt;
						if (Ve.Att < (Ve.File > FILE_LONGUE ? std::min(Ve.Arret, ARRET_FILE) : Ve.Arret)) return;
					}
					if (Fin - Ve.KA > n - 2) return;
				}
				if (T < Ve.Essai) return;
				++NbEssais;
				Tampon.clear();
				for (long K = Ve.KB + 1; K <= Fin; ++K)
				{
					Tampon.push_back(Ve.Station(K));
					int Q = Occupant(Ve.Id, Tampon.back());
					if (Q < 0 && bZ && !Ve.bVieux) Q = Ancien(Ve, Tampon.back());
					if (Q < 0) continue;
					++NbRefus;
					Ve.Bloqueur = Q;
					Ve.Essai = T + REESSAI;
					// refusé longtemps : ceux qui attendent depuis moins longtemps le laissent passer
					if (bZ && !Ve.bVieux && Ve.Att > Ve.Arret + AGE_PRIORITE && T >= Ve.Repit)
					{
						Ve.bVieux = true;
						Ve.TVieux = T;
						Ve.ZVieux = Z;
					}
					return;
				}
				for (long K = Ve.KB + 1; K <= Fin; ++K) Prend(Ve, K, Tampon[(size_t)(K - Ve.KB - 1)]);
				Ve.KB = Fin;
				Ve.Bloqueur = -1;
				if (bZ) { Ve.Att = 0.0; Ve.bVieux = false; if (Z.bArret) Ve.File = 0.0; }
			}
		}

		/** Véhicule prioritaire (il attend depuis longtemps) dont le carrefour demandé touche la station E de Ve ; -1 sinon. */
		int Ancien(const FVehicule& Ve, const FStation& E)
		{
			for (auto& Kv : V)
			{
				FVehicule& W = *Kv.second;
				if (!W.bVieux || &W == &Ve) continue;
				if (T - W.TVieux > TENUE) { W.bVieux = false; W.Repit = T + PAUSE; continue; }      // il n'en a pas profité (sortie pleine) : à d'autres
				if (W.Att < Ve.Att) continue;                                                       // Ve attend depuis plus longtemps que lui
				for (long M = W.ZVieux.A + 1; M <= W.ZVieux.B; M += 2) if (Touche(E, W.Station(M))) return W.Id;
			}
			return -1;
		}
	};
}
