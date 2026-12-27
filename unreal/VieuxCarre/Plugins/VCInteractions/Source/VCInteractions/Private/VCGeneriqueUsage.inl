// Inclus à la fin de VCGenerique.cpp (il en emploie les petits outils). Gestes d'usage (un objet manié à sa place ou tenu dans la main),
// pièces mobiles, touches F et R du personnage joué, objets repris au village, vie des passants. Voir docs/ANIMATIONS_GENERIQUES.md.

namespace
{
	/** Demi-tour (ou quart) d'un objet symétrique autour de son centre `C` : appliqué avant sa place, il ne change pas ce qu'on voit. */
	FTransform Sym(const FQuat& Q, const FVector& C) { return FTransform(Q, C - Q.RotateVector(C)); }

	/** Os des deux mains d'un geste : base du majeur et orientations, dans le repère du composant qui le joue. */
	void MainSource(const USkeletalMeshComponent* Src, int32 c, FVector& Base, FVector& Doigts, FVector& Pouce)
	{
		const FBrasOs O = BrasOs(Src, c);
		Base = Comp(Src, O.Majeur);
		Doigts = (Base - Comp(Src, O.Main)).GetSafeNormal();
		Pouce = (Comp(Src, O.Index) - Comp(Src, O.Petit)).GetSafeNormal();
	}
}

FTransform UVCGeneriqueSousSysteme::PieceT(const FVCGFiche& F, const FVCGObjet& O, const FString& Nom)
{
	const FVCGPiece* P = F.Pieces.Find(Nom);
	if (!P) return FTransform::Identity;
	// pas de FindRef : un FVector absent n'y est pas mis à zéro
	const FVector* Pa = O.Angles.Find(Nom), * Pd = O.Depl.Find(Nom);
	const FVector A = Pa ? *Pa : FVector::ZeroVector, D = Pd ? *Pd : FVector::ZeroVector;
	// repère des fiches -> Unreal (y retourné) : rotation autour de x -> -X, de y -> +Y, de z -> -Z (comme VCObjets)
	const FQuat Q = FQuat(FVector(0, 0, -1), FMath::DegreesToRadians(A.Z)) * FQuat(FVector(0, 1, 0), FMath::DegreesToRadians(A.Y))
		* FQuat(FVector(-1, 0, 0), FMath::DegreesToRadians(A.X));
	const FVector T(D.X * 100.0, -D.Y * 100.0, D.Z * 100.0);
	const FTransform Ici(Q, P->Pivot + T - Q.RotateVector(P->Pivot));
	return P->Parent.IsEmpty() ? Ici : Ici * PieceT(F, O, P->Parent);
}

FVector UVCGeneriqueSousSysteme::DansVolume(const FVCGObjet& O, int32 v, const FVector& Q) const
{
	if (!O.VolumePieces.IsValidIndex(v) || O.VolumePieces[v].IsEmpty()) return Q;
	return PieceT(Fiches[O.Fiche], O, O.VolumePieces[v]).InverseTransformPosition(Q);
}

void UVCGeneriqueSousSysteme::PoserPieces(FVCGObjet& O, const FVCGFiche& F)
{
	for (const auto& Pi : O.Pieces)
		if (UStaticMeshComponent* C = Pi.Value.Get())
			if (const FVCGPiece* D = F.Pieces.Find(Pi.Key)) C->SetRelativeTransform(FTransform(D->Pivot) * PieceT(F, O, Pi.Key));
}

void UVCGeneriqueSousSysteme::AnimerPieces(FVCGObjet& O, const FVCGFiche& F, const FString& Action, float T)
{
	const FVCGAnim* A = F.Anims.Find(Action);
	if (!A || T < A->Depart) return;
	const float t = T - A->Depart;
	for (const FVCGPiste& P : A->Pistes)
	{
		if (!P.Cles.Num()) continue;
		double V = P.Cles.Last().Y;
		if (t <= P.Cles[0].X) V = P.Cles[0].Y;
		else
			for (int32 i = 1; i < P.Cles.Num(); ++i)
				if (t <= P.Cles[i].X) { V = FMath::Lerp(P.Cles[i - 1].Y, P.Cles[i].Y, (t - P.Cles[i - 1].X) / FMath::Max(P.Cles[i].X - P.Cles[i - 1].X, 1e-3)); break; }
		TMap<FString, FVector>& M = P.bRotation ? O.Angles : O.Depl;
		FVector* E = M.Find(P.Piece);
		if (!E) E = &M.Add(P.Piece, FVector::ZeroVector);
		(*E)[P.Axe] = V;
	}
	PoserPieces(O, F);
}

void UVCGeneriqueSousSysteme::Evenement(FVCGObjet& O, const FString& Nom)
{
	if (Nom != TEXT("flamme") && Nom != TEXT("noir")) return;
	O.bAllume = Nom == TEXT("flamme");
	if (UPointLightComponent* L = O.Lumiere.Get()) L->SetVisibility(O.bAllume);
}

// l'objet agit seul : la porte se referme, la flamme s'éteint
void UVCGeneriqueSousSysteme::SansGeste(FVCGObjet& O, const FString& Action)
{
	UE_LOG(LogVCGenerique, Display, TEXT("%s %s (sans geste)"), *Action, *O.Nom);
	if (Action == TEXT("eteindre")) Evenement(O, TEXT("noir"));
	if (Action == TEXT("fermer")) O.bOuvert = false;
	if (Fiches[O.Fiche].Anims.Contains(Action))
	{
		O.AnimSeule = Action;
		O.TAnim = 0.f;
	}
}

void UVCGeneriqueSousSysteme::SuivreObjets(float Dt)
{
	for (FVCGObjet& O : Objets)
	{
		if (O.AnimSeule.IsEmpty()) continue;
		O.TAnim += Dt;
		AnimerPieces(O, Fiches[O.Fiche], O.AnimSeule, O.TAnim);
		if (O.TAnim > 2.5f) O.AnimSeule.Reset();
	}
}

// ------------------------------------------------------------------ gestes d'usage

bool UVCGeneriqueSousSysteme::CommencerUsage(int32 k, const FString& Verbe, int32 Objet)
{
	FVCGPerso& P = Persos[k];
	if (!Objets.IsValidIndex(Objet)) return false;
	FVCGObjet& O = Objets[Objet];
	const FVCGFiche& F = Fiches[O.Fiche];
	if (!F.Qui.Contains(P.Age) || !F.Actions.Contains(Verbe))
	{
		UE_LOG(LogVCGenerique, Display, TEXT("%s ne peut pas %s %s"), *P.Nom, *Verbe, *O.Nom);
		return false;
	}
	if (O.Porteur != INDEX_NONE && O.Porteur != k) return false;          // réservé à un autre
	const bool bSuite = P.Etat == FVCGPerso::EEtat::Geste && P.Objet == Objet;
	P.Objet = Objet;
	const FVCGAction* A = Act(P, Verbe);
	const FVCGFiche* R = FicheRef(P, Verbe);
	UAnimSequence* S = Clip(P, Verbe);
	USkeletalMeshComponent* Src = P.Source.Get();
	if (!A || !R || !S || !Src) return false;
	const bool bTenu = A->Type == EVCGType::UsagePorte;
	// la place de l'objet « au repos » dans le geste
	UAnimSequence* Sn = A->Neutre.IsEmpty() ? S : LoadObject<UAnimSequence>(nullptr, *A->Neutre);
	if (Sn) Gardes.AddUnique(Sn);
	Lire(Src, Sn ? Sn : S, 0.f);
	const FTransform M0 = ObjetSource(Src, R->Origine);
	P.EvFait = 0;
	P.Duree = P.Ordres.Num() && P.Ordres[0].Num() > 2 ? FCString::Atof(*P.Ordres[0][2]) : A->Duree;
	P.MainU[0] = P.MainU[1] = FVCGMainUsage();

	if (bTenu)
	{
		// l'objet est dans la main : il suit le geste depuis sa tenue
		const ACharacter* J = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get()) : nullptr;
		const FTransform Base = J ? J->GetMesh()->GetComponentTransform() : P.Corps->GetComponentTransform();
		P.Scene = FTransform(Base.GetRotation(), Base.GetLocation());
		const FQuat Qc = P.Scene.GetRotation() * M0.GetRotation();
		const bool bDos = F.bRond && !A->bSensFixe && FMath::Abs(FMath::FindDeltaAngleDegrees(Lacet(Qc.RotateVector(FVector::XAxisVector)), Lacet(O.Monde.TransformVectorNoScale(FVector::XAxisVector)))) > 90.f;
		P.Flip = bDos ? FQuat(FVector::UpVector, PI) : FQuat::Identity;
		P.Neutre = M0;
		P.Avant = O.Monde;
		Jouer(k, Verbe);
		P.bUsage = true;
		P.bSuite = false;
		P.Etat = FVCGPerso::EEtat::Geste;
		P.TEtat = 0.f;
		if (P.bJoueur)
		{
			UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
			P.Mannequin = Inter ? Inter->GesteDebut(UVCGesteAnim::StaticClass()) : nullptr;
			Cast<ACharacter>(P.Acteur.Get())->GetCharacterMovement()->StopMovementImmediately();
			Cast<ACharacter>(P.Acteur.Get())->GetCharacterMovement()->DisableMovement();
		}
		UE_LOG(LogVCGenerique, Display, TEXT("%s : %s %s (tenu)"), *P.Nom, *Verbe, *O.Nom);
		return true;
	}

	O.Porteur = k;
	Jouer(k, Verbe);
	P.bUsage = true;
	// enchaîné sans bouger : le tonneau penché qu'on roule puis qu'on redresse
	if (bSuite && A->bSurPlace)
	{
		P.bSuite = true;
		P.Neutre = M0;
		P.TEtat = 0.f;
		return true;
	}
	P.bSuite = false;
	P.Neutre = M0;

	const FVector Ici = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get())->GetMesh()->GetComponentLocation() : P.Acteur->GetActorLocation();
	const FVector Centre = O.Repos.TransformPosition(O.Boite.GetCenter());
	// une porte ne s'ouvre que du côté de sa poignée
	if (F.bFixe && ((Ici - O.Repos.GetLocation()) | O.Repos.TransformVectorNoScale(FVector::XAxisVector)) > 0.0)
	{
		UE_LOG(LogVCGenerique, Display, TEXT("%s : %s %s refusé, mauvais côté"), *P.Nom, *Verbe, *O.Nom);
		O.Porteur = INDEX_NONE;
		return false;
	}
	float Yaw = Lacet(O.Repos.TransformVectorNoScale(FVector::XAxisVector)) - Lacet(M0.TransformVectorNoScale(FVector::XAxisVector));
	// un objet sans côté (tonneau debout) se prend d'où l'on vient ; un objet à deux côtés égaux, du côté d'où l'on vient
	if (F.bTournant) Yaw = Lacet(Centre - Ici) - 90.f;
	else if (F.bRond && !A->bSensFixe && FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw + 90.f, Lacet(Centre - Ici))) > 90.f) Yaw += 180.f;
	const FQuat Qs = FRotator(0.f, Yaw, 0.f).Quaternion();
	P.Flip = F.bTournant || (F.bRond && !A->bSensFixe) ? O.Repos.GetRotation().Inverse() * (Qs * M0.GetRotation()) : FQuat::Identity;
	P.Flip.Normalize();
	// les prises, sur l'objet du geste (repère du personnage) et sur le nôtre (monde) : le personnage se place pour qu'elles se répondent
	const FTransform V0 = Sym(P.Flip, O.Boite.GetCenter()) * O.Repos;
	FVector Mref = FVector::ZeroVector, Mici = FVector::ZeroVector;
	int32 N = 0;
	for (int32 c = 0; c < 2; ++c)
		for (const FVCGFenetre& W : A->Mains[c])
		{
			const FVCGPrise* Gr = R->Prises.Find(W.Prise);
			const FVCGPrise* G = F.Prises.Find(W.Prise);
			if (!Gr || !G) continue;
			Mref += M0.TransformPosition(Gr->P);
			Mici += V0.TransformPosition(G->P);
			++N;
		}
	if (!N) { Mref = M0.GetLocation(); Mici = V0.GetLocation(); N = 1; }
	Mref /= N;
	Mici /= N;
	P.Ecart = P.Haut = P.Levee = P.Releve = P.Extra = P.Incline = P.HautVise = P.DegVise = 0.f;
	const FString& Fa = F.Famille;
	P.Retrait = Epaisseur() && Fa != TEXT("caisse") ? FMath::Clamp(VCCorps::Avance(P.Corps.Get()) - VCCorps::Avance(Src) * P.K, 0.f, 15.f) : 0.f;
	FVector Pieds = Mici - Qs.RotateVector(FVector(Mref.X, Mref.Y, 0) * P.K) - Qs.RotateVector(FVector(0, 1, 0)) * P.Retrait;
	Pieds.Z = Sol(FVector(Pieds.X, Pieds.Y, Centre.Z));
	// jambes ou ventre dans l'objet, debout à cette place : on s'en éloigne d'autant
	if (Epaisseur() && Corrige() && Fa != TEXT("caisse") && P.Corps.IsValid())
	{
		const FVector Loin = -Qs.RotateVector(FVector(0, 1, 0));
		const FVector U = O.Repos.InverseTransformVector(Loin);
		const FTransform Ici_ = P.Corps->GetComponentTransform(), La(Qs, Pieds);
		TArray<VCCorps::FPoint> Pts;
		VCCorps::Points(P.Corps.Get(), 0, Pts, true);
		double Faut = 0.0;
		for (const VCCorps::FPoint& X : Pts)
		{
			if (X.Zone != VCCorps::Jambes && X.Zone != VCCorps::Tronc) continue;
			const FVector Q = O.Repos.InverseTransformPosition(La.TransformPositionNoScale(Ici_.InverseTransformPositionNoScale(X.P)));
			for (int32 v = 0; v < O.Volumes.Num(); ++v) Faut = FMath::Max(Faut, O.Volumes[v].Sortie(DansVolume(O, v, Q), U) + 1.0);
		}
		const float Recul = FMath::Min(Fa == TEXT("anse") ? 8.f : 14.f, float(Faut) + 2.f);
		Pieds += Loin * Recul;
		Pieds.Z = Sol(FVector(Pieds.X, Pieds.Y, Centre.Z));
		UE_LOG(LogVCGenerique, Display, TEXT("%s %s %s : recul %.1f cm (ventre %.1f, jambes %.1f)"), *P.Nom, *Verbe, *O.Nom, P.Retrait + Recul, P.Retrait, Faut);
	}
	P.Scene = FTransform(Qs, Pieds);
	P.LacetObjet = 0.f;
	P.Dz = Mici.Z - (Pieds.Z + Mref.Z * P.K);
	P.But = Pieds;
	P.Degage = FVector::ZeroVector;
	Tracer(k, Ici, Pieds);
	P.Lacet = Yaw;
	P.Etat = FVCGPerso::EEtat::Aller;
	P.TEtat = 0.f;
	P.Avant = O.Monde;
	UE_LOG(LogVCGenerique, Display, TEXT("%s : %s %s (écart de hauteur %.0f cm)"), *P.Nom, *Verbe, *O.Nom, P.Dz);
	return true;
}

void UVCGeneriqueSousSysteme::TickUsage(int32 k, float Dt)
{
	FVCGPerso& P = Persos[k];
	FVCGObjet& O = Objets[P.Objet];
	const FVCGFiche& F = Fiches[O.Fiche];
	const FString Verbe = P.Action;
	const FVCGAction* A = Act(P, Verbe);
	const FVCGFiche* R = FicheRef(P, Verbe);
	UAnimSequence* S = Clip(P, Verbe);
	USkeletalMeshComponent* Src = P.Source.Get();
	ACharacter* J = P.bJoueur ? Cast<ACharacter>(P.Acteur.Get()) : nullptr;
	UVCGesteAnim* G = P.bJoueur ? (P.Mannequin.IsValid() ? Cast<UVCGesteAnim>(P.Mannequin->GetAnimInstance()) : nullptr) : Cast<UVCGesteAnim>(P.Corps->GetAnimInstance());
	if (!A || !R || !S) { P.Etat = FVCGPerso::EEtat::Libre; O.Porteur = INDEX_NONE; P.bUsage = false; return; }
	const bool bTenu = A->Type == EVCGType::UsagePorte;
	const float Long = S->GetPlayLength();
	const float Fin = A->bBoucle && P.Duree > 0.f ? P.Duree : Long;
	P.T += Dt;
	const float t = A->bBoucle ? FMath::Fmod(P.T, Long) : FMath::Min(P.T, Long);
	Lire(Src, S, t);
	Src->SetWorldTransform(P.Scene);
	// le geste suivant s'enchaîne-t-il sur place ?
	const FVCGAction* Suivante = P.Ordres.Num() > 1 && P.Ordres[1].Num() > 1 && P.Ordres[1][1] == O.Nom ? Act(P, P.Ordres[1][0]) : nullptr;
	const bool bEnchaine = Suivante && Suivante->bSurPlace;
	const float Entree = P.bSuite ? 1.f : Lisse(0.f, 0.25f, P.T);
	const float Sortie = bEnchaine ? 0.f : Lisse(Fin - 0.25f, Fin, P.T);
	if (G) G->Reporter(Src, Entree * (1.f - Sortie));
	if (G && P.bJoueur) G->Natif = P.NatifMannequin;

	// ---- l'objet
	const FTransform Mt = ObjetSource(Src, R->Origine);
	const FTransform Fl = Sym(P.Flip, O.Boite.GetCenter());
	if (bTenu)
	{
		const FVCGPrise* Gr = R->Prises.Find(TEXT("main_droite"));
		const FVCGPrise* Gn = F.Prises.Find(TEXT("main_droite"));
		if (Gr && Gn)
		{
			const FQuat Q = P.Scene.GetRotation() * Mt.GetRotation();
			const FVector Prise = P.Scene.TransformPosition(Mt.TransformPosition(Gr->P) * P.K);
			const FTransform V(Q, Prise - Q.RotateVector(Gn->P * F.Echelle), FVector(F.Echelle));
			const FTransform But = Fl.Inverse() * V;
			O.Monde.Blend(P.Avant, But, Lisse(0.f, 0.35f, P.T));
			Degager(k, O.Monde, 1.f - Sortie, Dt);
			// ce qu'on tient ne descend pas sous le sol
			double Bas = 1e9;
			for (int32 c = 0; c < 8; ++c)
				Bas = FMath::Min(Bas, O.Monde.TransformPosition(FVector(c & 1 ? O.Boite.Max.X : O.Boite.Min.X, c & 2 ? O.Boite.Max.Y : O.Boite.Min.Y, c & 4 ? O.Boite.Max.Z : O.Boite.Min.Z)).Z);
			const double Terre = P.Scene.GetLocation().Z + 1.0;
			if (Bas < Terre) O.Monde.AddToTranslation(FVector(0, 0, Terre - Bas));
		}
	}
	else if (A->bSuit)
	{
		const FTransform V = Mt * P.Neutre.Inverse() * (Fl * O.Repos);
		O.Monde = Fl.Inverse() * V;
	}
	else O.Monde = O.Repos;
	AnimerPieces(O, F, Verbe, t);
	while (A->Ev.IsValidIndex(P.EvFait) && P.T >= A->Ev[P.EvFait].Key) Evenement(O, A->Ev[P.EvFait++].Value);
	O.Acteur->GetRootComponent()->SetWorldTransform(O.Monde);

	// ---- les mains : sur chaque prise le temps de sa fenêtre, à l'écart que la main du geste tient de la sienne
	const FTransform Vir = Fl * O.Monde;
	float Debut = 1e9f, Dernier = -1e9f;
	for (int32 c = 0; c < 2; ++c)
	{
		FVCGMainUsage& U = P.MainU[c];
		U = FVCGMainUsage();
		FVector Base, Doigts, Pouce;
		MainSource(Src, c, Base, Doigts, Pouce);
		float Somme = 0.f;
		FVector Paume = FVector::ZeroVector;
		for (const FVCGFenetre& W : A->Mains[c])
		{
			const FVCGPrise* Gr = R->Prises.Find(W.Prise);
			const FVCGPrise* Gn = F.Prises.Find(W.Prise);
			if (!Gr || !Gn) continue;
			Debut = FMath::Min(Debut, W.T0);
			Dernier = FMath::Max(Dernier, W.T1);
			const float Poids = Lisse(W.T0 - 0.3f, W.T0, t) * (1.f - Lisse(W.T1, W.T1 + 0.25f, t));
			if (Poids <= 0.001f) continue;
			const FVector Aref = Mt.TransformPosition(PieceT(*R, O, Gr->Piece).TransformPosition(Gr->P));
			const FVector Aici = Vir.TransformPosition(PieceT(F, O, Gn->Piece).TransformPosition(Gn->P));
			Paume += (Aici + P.Scene.TransformVectorNoScale(Base - Aref)) * Poids;
			Somme += Poids;
			if (Poids > U.Tient)
			{
				U.Tient = Poids;
				U.Forme = W.Forme >= 0 ? W.Forme : Gn->Forme;
				U.bPiece = !Gn->Piece.IsEmpty();
			}
		}
		if (Somme <= 0.001f) continue;
		U.Paume = Paume / Somme;
		U.Doigts = P.Scene.TransformVectorNoScale(Doigts);
		U.Pouce = P.Scene.TransformVectorNoScale(Pouce);
		// la main qui porte ne lâche pas, ni à l'entrée ni à la sortie du geste
		if (bTenu && c == 1) U.Poids = 1.f;
		else U.Tient *= 1.f - Sortie;
	}
	// ---- la hauteur : le personnage descend (ou se hausse) d'autant que nos prises sont plus basses (ou plus hautes)
	float Descente = 0.f;
	if (!bTenu && Debut < 1e8f)
	{
		const float Entre = P.bSuite ? 1.f : Lisse(0.05f, FMath::Max(Debut, 0.3f), P.T);
		const float Quitte = bEnchaine || Dernier >= Fin ? Lisse(Fin - 0.3f, Fin, P.T) * (bEnchaine ? 0.f : 1.f) : Lisse(Dernier, Dernier + 0.6f, P.T);
		Descente = FMath::Clamp(-P.Dz, -10.f, 35.f) * Entre * (1.f - Quitte);
	}
	if (FMath::Max(P.MainU[0].Tient, P.MainU[1].Tient) <= 0.3f) P.Extra = FMath::FInterpTo(P.Extra, 0.f, Dt, 3.f);
	if (G)
	{
		G->G.Descente = Descente + P.Extra * 0.7f;
		G->G.Penche = P.Extra * 0.9f;
	}
	Bras(k, O.Monde, 1.f, Entree * (1.f - Sortie), 1.f);

	// ---- fin du geste
	if (P.T < Fin) return;
	if (Verbe == TEXT("ouvrir")) O.bOuvert = true;
	if (Verbe == TEXT("fermer")) O.bOuvert = false;
	if (bTenu)
	{
		P.bUsage = false;
		P.Etat = FVCGPerso::EEtat::Porte;
		P.Action = TEXT("porter");
		P.Avant = O.Monde;
		P.AvantRel = P.Brut.GetRelativeTransform(J ? J->GetMesh()->GetComponentTransform() : P.Corps->GetComponentTransform());
		P.TEtat = 0.f;
		P.Ecart = P.Haut = P.Releve = 0.f;
	}
	else
	{
		if (A->bSuit && A->bGarde) O.Repos = O.Monde;
		O.bPose = !A->bSuit || (FVector::Dist(O.Monde.GetLocation(), O.Repos.GetLocation()) < 3.0 && O.Monde.GetRotation().AngularDistance(O.Repos.GetRotation()) < 0.06);
		if (O.bPose && O.Monde.GetLocation() != O.Repos.GetLocation())
		{
			O.Monde = O.Repos;
			O.Acteur->GetRootComponent()->SetWorldTransform(O.Monde);
		}
		if (bEnchaine)
		{
			// le même objet continue : ni relâché, ni le geste quitté
			Finir(k);
			const FString Apres = P.Ordres[0][0];
			if (CommencerUsage(k, Apres, P.Objet)) return;
		}
		P.bUsage = false;
		P.Etat = FVCGPerso::EEtat::Libre;
		O.Porteur = INDEX_NONE;
	}
	if (P.bJoueur)
	{
		if (UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>()) Inter->GesteFin();
		P.Mannequin.Reset();
		J->GetCharacterMovement()->SetMovementMode(MOVE_Walking);
	}
	else if (G) { G->Reporter(nullptr, 0.f); G->G.Descente = 0.f; G->G.Penche = 0.f; G->Jouer(P.Repos.Get(), 0.3f); }
	Finir(k);
}

void UVCGeneriqueSousSysteme::BrasUsage(int32 k, int32 c, FVCMain& H, const FTransform& Sc) const
{
	const FVCGMainUsage& U = Persos[k].MainU[c];
	if (U.Poids >= 0.f) H.Poids = H.PoidsForme = U.Poids;
	H.Tient = U.Tient;
	if (U.Tient <= 0.f) return;
	H.Paume = U.Paume;
	H.Doigts = U.Doigts;
	H.Pouce = U.Pouce;
	H.Forme = U.Forme;
	H.bPoignee = U.Forme == VCBras::Poing || U.Forme == VCBras::Anse;
}

// ------------------------------------------------------------------ le personnage joué

int32 UVCGeneriqueSousSysteme::Joueur() const
{
	return Persos.IndexOfByPredicate([](const FVCGPerso& P) { return P.bJoueur; });
}

bool UVCGeneriqueSousSysteme::Remplace(const UWorld* W, const FString& Nom)
{
	const UVCGeneriqueSousSysteme* S = W ? W->GetSubsystem<UVCGeneriqueSousSysteme>() : nullptr;
	return S && S->bActif && S->Remplaces.Contains(Nom);
}

void UVCGeneriqueSousSysteme::Proposer()
{
	Propose = INDEX_NONE;
	const int32 k = Joueur();
	const ACharacter* C = k != INDEX_NONE ? Cast<ACharacter>(Persos[k].Acteur.Get()) : nullptr;
	const UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (!C || !Inter || Inter->Occupee() || Persos[k].Etat != FVCGPerso::EEtat::Libre || Persos[k].Ordres.Num()
		|| C->GetCharacterMovement()->MovementMode != MOVE_Walking) return;
	const FVector P = C->GetActorLocation(), Av = C->GetActorForwardVector();
	double Mieux = 150.0;
	for (int32 i = 0; i < Objets.Num(); ++i)
	{
		const FVCGObjet& O = Objets[i];
		const FVCGFiche& F = Fiches[O.Fiche];
		if (O.Porteur != INDEX_NONE || (F.F.IsEmpty() && F.R.IsEmpty()) || !O.Boite.IsValid) continue;
		const FBox B = O.Boite.TransformBy(O.Monde);
		const FVector Centre = B.GetCenter(), Demi = B.GetExtent();
		const FVector V(Centre.X - P.X, Centre.Y - P.Y, 0);
		// distance au bord de la boîte de l'objet, vue de dessus ; devant plutôt que derrière (comme les objets du village)
		const double D = FVector(FMath::Max(FMath::Abs(V.X) - Demi.X, 0.0), FMath::Max(FMath::Abs(V.Y) - Demi.Y, 0.0), 0).Size()
			+ (FVector::DotProduct(V.GetSafeNormal(), Av) < -0.2 ? 60.0 : 0.0);
		if (D < Mieux && FMath::Abs(Centre.Z - P.Z) < 220.0) { Mieux = D; Propose = i; }
	}
}

bool UVCGeneriqueSousSysteme::Touche(bool bAutre)
{
	const int32 k = Joueur();
	UE_LOG(LogVCGenerique, Verbose, TEXT("touche %s reçue, joueur %d"), bAutre ? TEXT("R") : TEXT("F"), k);
	if (!bActif || k == INDEX_NONE) return false;
	FVCGPerso& P = Persos[k];
	switch (P.Etat)
	{
	case FVCGPerso::EEtat::Assis:
		if (!bAutre && !P.Ordres.Num()) P.Ordres.Add({ TEXT("lever") });
		return !bAutre;
	case FVCGPerso::EEtat::Porte:
	{
		if (P.Ordres.Num() || !Objets.IsValidIndex(P.Objet)) return true;
		const FVCGFiche& F = Fiches[Objets[P.Objet].Fiche];
		if (!bAutre) P.Ordres.Add({ TEXT("poser") });
		else if (!F.RPorte.IsEmpty())
		{
			FString Un, Deux;
			if (F.RPorte.Split(TEXT("|"), &Un, &Deux)) P.Ordres.Add({ P.bHaut ? Deux : Un });
			else P.Ordres.Add({ F.RPorte });
		}
		return true;
	}
	case FVCGPerso::EEtat::Libre:
		break;
	default:
		return true;
	}
	if (P.Ordres.Num()) return true;
	Proposer();
	if (!Objets.IsValidIndex(Propose)) return false;
	const FVCGObjet& O = Objets[Propose];
	const FVCGFiche& F = Fiches[O.Fiche];
	FString Verbes = bAutre ? F.R : F.F;
	if (bAutre && O.bAllume) Verbes = TEXT("eteindre");
	if (Verbes.IsEmpty()) return false;
	FString Un, Deux;
	if (Verbes.Split(TEXT("|"), &Un, &Deux)) Verbes = O.bOuvert ? Deux : Un;
	TArray<FString> Suite;
	Verbes.ParseIntoArray(Suite, TEXT("+"));
	for (const FString& V : Suite) P.Ordres.Add({ V, O.Nom });
	return true;
}

FString UVCGeneriqueSousSysteme::Invite() const
{
	const int32 k = Joueur();
	if (!bActif || k == INDEX_NONE) return FString();
	const FVCGPerso& P = Persos[k];
	if (P.Etat == FVCGPerso::EEtat::Assis) return TEXT("F  Se lever");
	if (P.Etat == FVCGPerso::EEtat::Porte && Objets.IsValidIndex(P.Objet))
	{
		const FString L = Fiches[Objets[P.Objet].Fiche].Libelles.FindRef(TEXT("r_porte"));
		return TEXT("F  Poser") + (L.IsEmpty() ? FString() : TEXT("      R  ") + L);
	}
	if (P.Etat != FVCGPerso::EEtat::Libre || !Objets.IsValidIndex(Propose)) return FString();
	const FVCGObjet& O = Objets[Propose];
	const FVCGFiche& F = Fiches[O.Fiche];
	FString Lf = F.Libelles.FindRef(O.bOuvert && F.Libelles.Contains(TEXT("f_ouvert")) ? TEXT("f_ouvert") : TEXT("f"));
	FString Lr = F.Libelles.FindRef(O.bAllume && F.Libelles.Contains(TEXT("r_allume")) ? TEXT("r_allume") : TEXT("r"));
	FString T = Lf.IsEmpty() ? FString() : TEXT("F  ") + Lf;
	if (!Lr.IsEmpty()) T += (T.IsEmpty() ? TEXT("") : TEXT("      ")) + (TEXT("R  ") + Lr);
	return T;
}

// F passe par les interactions du jeu (comme les objets du village) : on se met devant, et on rend la main quand le système s'éteint
void UVCGeneriqueSousSysteme::Brancher(bool b)
{
	if (b == bBranche) return;
	bBranche = b;
	if (b)
	{
		PriseAvant = UVCInteractionSousSysteme::PriseExterne();
		RetientAvant = UVCInteractionSousSysteme::RetientExterne();
		InviteAvant = UVCInteractionSousSysteme::InviteExterne();
		UVCInteractionSousSysteme::PriseExterne() = [Avant = PriseAvant](UWorld* M)
		{
			UVCGeneriqueSousSysteme* S = M ? M->GetSubsystem<UVCGeneriqueSousSysteme>() : nullptr;
			if (S && S->Touche(false)) return true;
			return Avant && Avant(M);
		};
		UVCInteractionSousSysteme::RetientExterne() = [Avant = RetientAvant](UWorld* M)
		{
			const UVCGeneriqueSousSysteme* S = M ? M->GetSubsystem<UVCGeneriqueSousSysteme>() : nullptr;
			return (S && !S->Invite().IsEmpty()) || (Avant && Avant(M));
		};
		UVCInteractionSousSysteme::InviteExterne() = [Avant = InviteAvant](UWorld* M)
		{
			const UVCGeneriqueSousSysteme* S = M ? M->GetSubsystem<UVCGeneriqueSousSysteme>() : nullptr;
			const FString T = S ? S->Invite() : FString();
			return !T.IsEmpty() || !Avant ? T : Avant(M);
		};
	}
	else
	{
		UVCInteractionSousSysteme::PriseExterne() = PriseAvant;
		UVCInteractionSousSysteme::RetientExterne() = RetientAvant;
		UVCInteractionSousSysteme::InviteExterne() = InviteAvant;
	}
}

void UVCGeneriqueSousSysteme::Deinitialize()
{
	if (bBranche) Brancher(false);
	Super::Deinitialize();
}

// les objets du village repris à leur place (Data/bayou/objets.json) : ceux qui ont une fiche de leur nom ; VCObjets retire alors les siens
void UVCGeneriqueSousSysteme::Village()
{
	const TSharedPtr<FJsonObject> V = LireJson(FPaths::ProjectDir() / TEXT("Data/bayou/objets.json"));
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!V || !V->TryGetArrayField(TEXT("objets"), L)) return;
	for (const TSharedPtr<FJsonValue>& X : *L)
	{
		const TSharedPtr<FJsonObject> O = X->AsObject();
		const FString Nom = Texte(O, TEXT("nom"));
		if (!Fiches.Contains(Nom)) continue;
		const TSharedPtr<FJsonObject> R = MakeShared<FJsonObject>();
		R->SetStringField(TEXT("nom"), Nom);
		R->SetStringField(TEXT("fiche"), Nom);
		R->SetArrayField(TEXT("pos"), O->GetArrayField(TEXT("pos")));
		const TArray<TSharedPtr<FJsonValue>>* Sol_ = nullptr;
		if (O->TryGetArrayField(TEXT("sol"), Sol_)) R->SetArrayField(TEXT("sol"), *Sol_);       // hauteur prise ailleurs (la remise)
		R->SetNumberField(TEXT("cap"), Nombre(O, TEXT("cap")));
		R->SetNumberField(TEXT("depuis"), 0.1);
		if (CreerObjet(R)) Remplaces.Add(Nom);
	}
	UE_LOG(LogVCGenerique, Display, TEXT("village : %d objets repris"), Remplaces.Num());
}

// au village, la collision d'un objet s'efface tant qu'on le manie, et revient quand le personnage joué n'est plus dedans
void UVCGeneriqueSousSysteme::Collisions()
{
	if (!bVillage) return;
	const ACharacter* J = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(GetWorld(), 0));
	for (FVCGObjet& O : Objets)
	{
		bool b = O.Porteur == INDEX_NONE;
		if (b && !O.bCollision && J && O.Boite.IsValid)
		{
			const FBox B = O.Boite.TransformBy(O.Monde);
			b = FVector::Dist2D(B.GetClosestPointTo(J->GetActorLocation()), J->GetActorLocation()) > J->GetCapsuleComponent()->GetScaledCapsuleRadius() + 4.f;
		}
		if (b == O.bCollision || !O.Acteur.IsValid()) continue;
		O.bCollision = b;
		O.Acteur->SetActorEnableCollision(b);
	}
}

void UVCGeneriqueSousSysteme::Jeu(float Dt)
{
	// les objets du village sont repris une fois que les anciens ont pu être posés (le sol se cherche alors sans eux)
	ACharacter* J = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(GetWorld(), 0));
	const UVCInteractionSousSysteme* Inter = GetWorld()->GetSubsystem<UVCInteractionSousSysteme>();
	if (!J || !Inter || !Inter->CorpsCamille()) return;
	int32 k = Joueur();
	if (k == INDEX_NONE)
	{
		const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage"));
		Perso = V && V->GetInt() == 1 ? TEXT("Remy") : TEXT("Camille");
		k = CreerJoueur(J->GetActorLocation(), false);
		if (k == INDEX_NONE) return;
	}
	FVCGPerso& P = Persos[k];
	// le joueur a changé de personnage (menu) : sa taille et ses bras sont à relire
	if (P.Etat == FVCGPerso::EEtat::Libre && P.Corps.Get() != Inter->CorpsCamille() && P.Source.IsValid())
	{
		VCBras::Retirer(P.Corps.Get());
		P.Corps = const_cast<USkeletalMeshComponent*>(Inter->CorpsCamille());
		P.K = Repos(P.Corps->GetSkeletalMeshAsset(), TEXT("pelvis")).GetLocation().Z
			/ FMath::Max(1.0, Repos(P.Source->GetSkeletalMeshAsset(), Os(P.Source.Get(), TEXT("pelvis"), TEXT("Pelvis"))).GetLocation().Z);
		P.Portee[0] = P.Portee[1] = 0.f;
	}
	Proposer();
	Collisions();
	// assis, les touches de marche font lever
	const APlayerController* PC = Cast<APlayerController>(J->GetController());
	if (PC && P.Etat == FVCGPerso::EEtat::Assis && !P.Ordres.Num())
		for (const FKey& Cle : { EKeys::Z, EKeys::W, EKeys::S, EKeys::Q, EKeys::A, EKeys::D, EKeys::Up, EKeys::Down, EKeys::Left, EKeys::Right })
			if (PC->WasInputKeyJustPressed(Cle)) { P.Ordres.Add({ TEXT("lever") }); break; }
}

// ------------------------------------------------------------------ la vie des passants : les routines des fiches

void UVCGeneriqueSousSysteme::Autonomie(int32 k)
{
	FVCGPerso& P = Persos[k];
	int32 Graine = 7;
	const TSharedPtr<FJsonObject>* Seul = nullptr;
	if (Essai->TryGetObjectField(TEXT("seul"), Seul)) Graine = int32(Nombre(*Seul, TEXT("graine"), 7));
	static TMap<FString, FRandomStream> Tirages;
	FRandomStream* Rnd = Tirages.Find(P.Nom);
	if (!Rnd || Horloge < 4.f) Rnd = &Tirages.Add(P.Nom, FRandomStream(Graine + 31 * k));
	TArray<int32> Libres;
	for (int32 i = 0; i < Objets.Num(); ++i)
	{
		const FVCGFiche& F = Fiches[Objets[i].Fiche];
		if (Objets[i].Porteur == INDEX_NONE && F.Routines && F.Qui.Contains(P.Age) && i != P.Objet) Libres.Add(i);
	}
	P.Ordres.Add({ TEXT("attendre"), FString::SanitizeFloat(Rnd->FRandRange(1.f, 4.f)) });
	if (!Libres.Num()) return;
	const int32 i = Libres[Rnd->RandRange(0, Libres.Num() - 1)];
	P.Objet = i;
	const FVCGObjet& O = Objets[i];
	const FVCGFiche& F = Fiches[O.Fiche];
	const TArray<TSharedPtr<FJsonValue>>& L = F.Routines->AsArray();
	if (!L.Num()) return;
	// l'objet porté fait quelques pas et revient près de sa place d'origine
	const double Dx = Plan(FVector::ZeroVector).X / 100.0;
	const FVector Origine = O.Pose0.GetLocation();
	const float Angle = Rnd->FRandRange(0.f, 360.f);
	const FVector Ou = Origine + FRotator(0.f, Angle, 0.f).Vector() * (F.bALEau ? 60.f : Rnd->FRandRange(80.f, 160.f));
	for (const TSharedPtr<FJsonValue>& V : L[Rnd->RandRange(0, L.Num() - 1)]->AsArray())
	{
		const TArray<TSharedPtr<FJsonValue>>& E = V->AsArray();
		const FString Verbe = E[0]->AsString();
		if (Verbe == TEXT("attendre")) P.Ordres.Add({ Verbe, FString::SanitizeFloat(E[1]->AsNumber()) });
		else if (Verbe == TEXT("porter")) P.Ordres.Add({ Verbe, FString::SanitizeFloat(Ou.X / 100.0 - Dx), FString::SanitizeFloat(-Ou.Y / 100.0), TEXT("marche") });
		else if (Verbe == TEXT("poser") || Verbe == TEXT("lever") || Verbe == TEXT("hausser") || Verbe == TEXT("baisser")) P.Ordres.Add({ Verbe });
		else
		{
			TArray<FString> Ordre = { Verbe, O.Nom };
			if (E.Num() > 1) Ordre.Add(FString::SanitizeFloat(E[1]->AsNumber()));
			P.Ordres.Add(Ordre);
		}
	}
}

// ------------------------------------------------------------------ essai : position d'un plan, touches appuyées pour de vrai

FVector UVCGeneriqueSousSysteme::PlaceDuPlan(const TSharedPtr<FJsonObject>& Pl) const
{
	const FString Nom = Texte(Pl, TEXT("objet"));
	const FVCGObjet* O = Objets.FindByPredicate([&Nom](const FVCGObjet& X) { return X.Nom == Nom; });
	if (!O) return FVector::ZeroVector;
	const FVector L = O->Pose0.GetLocation();
	return FVector((L.X - Plan(FVector::ZeroVector).X) / 100.0, -L.Y / 100.0, 0.0);
}

void UVCGeneriqueSousSysteme::EssaiTouches(const TSharedPtr<FJsonObject>& Pl, float Avant)
{
	APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const TArray<TSharedPtr<FJsonValue>>* L = nullptr;
	if (!PC) return;
	auto Appui = [PC](const FKey& Cle, EInputEvent E)
	{
		PC->InputKey(FInputKeyEventArgs(nullptr, FInputDeviceId::CreateFromInternalId(0), Cle, E, FPlatformTime::Cycles64()));
	};
	if (ALacher.IsValid()) { Appui(ALacher, IE_Released); ALacher = FKey(); }
	if (!Pl->TryGetArrayField(TEXT("touches"), L)) return;
	for (const TSharedPtr<FJsonValue>& V : *L)
	{
		const float T = V->AsArray()[0]->AsNumber();
		if (Avant < T && TPlan >= T)
		{
			ALacher = FKey(*V->AsArray()[1]->AsString());
			Appui(ALacher, IE_Pressed);
			UE_LOG(LogVCGenerique, Display, TEXT("touche %s à %.1f s"), *ALacher.ToString(), TPlan);
		}
	}
}
