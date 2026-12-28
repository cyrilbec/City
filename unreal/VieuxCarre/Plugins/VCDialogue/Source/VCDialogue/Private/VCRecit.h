// Dialogues écrits à choix (répliques d'ambiance de la rue) : Data/recit/*.json, écrits et contrôlés par tools/ecrit_recit.py. Aucun modèle de langage.
// Une conversation = des nœuds ; un nœud = des répliques (toujours sous-titrées ; voix /Game/Recit/Voix/<identifiant> si elle existe), puis des choix, une suite, ou la fin.
// La mise en scène (caméras, gestes, regards) est celle de VCScene ; les souvenirs des choix sont gardés dans Saved/Recit/souvenirs.json.
#pragma once

#include "CoreMinimal.h"

class UVCDialogueSousSysteme;
class UAudioComponent;
class AActor;

// TexteF / TexteH : le texte selon le héros choisi (vc.personnage, voir tools/ecrit_recit.py) ; Texte : celui de la conversation en cours.
struct FVCReplique { FString Id, Qui, Texte, Emotion, Geste, TexteF, TexteH; TArray<FString> Si, Sauf; FString Images; };
struct FVCChoix { FString Texte, Vers; TArray<FString> Si, Sauf; bool bUneFois = true; int32 Mini = 0; FString TexteF, TexteH; };
struct FVCNoeud { TArray<FVCReplique> Lignes; TArray<FVCChoix> Choix; TArray<FString> Retenir; FString Vers; float Temps = 0.f; FString Sinon; };          // Temps : secondes pour choisir, sinon « Sinon »
struct FVCConversation { FString Debut; TMap<FString, FVCNoeud> Noeuds; };

class FVCRecit
{
public:
	explicit FVCRecit(UVCDialogueSousSysteme* InS) : S(InS) {}
	~FVCRecit();

	/** Conversation à jouer avec cette personne : étiquette vc_recit=<id>, sinon les règles de la rue (vide : rien à dire). */
	FString Pour(const AActor* A);
	bool Existe(const FString& Id) { Lire(); return Conversations.Contains(Id); }
	/** Conversations d'une histoire (clé « dialogues » de son histoire.json), sous les noms « <Prefixe><conversation> » ; voix : <dossier>/voix/<réplique>.wav. */
	void Charger(const FString& Fichier_, const FString& Prefixe);
	/** {féminin|masculin} selon le héros choisi, {nom} : son prénom. */
	static FString Accorder(const FString& T);
	void Commencer(const FString& Id, const AActor* A);
	void Arreter();
	void Tick(float Dt);

	bool EstActif() const { return bActif; }
	bool EnChoix() const { return bActif && bChoix; }
	const FString& Nom() const { return NomQui; }
	const FString& Texte() const { return TexteLigne; }
	const FString& IdLigne() const { return Ligne; }
	const TArray<const FVCChoix*>& Choix() const { return Offerts; }
	int32 Selection() const { return Sel; }
	/** Part du temps qui reste pour choisir (1 à 0) ; négatif : le choix attend sans limite. */
	float ChoixReste() const { return EnChoix() && N && N->Temps > 0.f ? FMath::Max(0.f, 1.f - TempsChoix / N->Temps) : -1.f; }
	void Selectionner(int32 i);
	void Valider(int32 i = INDEX_NONE);
	/** Réplique suivante (les choix, eux, attendent). */
	void Passer();
	/** Une rencontre de rue se quitte à tout moment ; une scène de l'histoire va à son terme. */
	bool PeutQuitter() const { return bActif && IdConv.StartsWith(TEXT("rue_")); }
	FString Etat() const;
	bool Souvenir(const FString& X) { Lire(); return Souvenirs.Contains(X); }
	/** Fichier des souvenirs (vide : celui de la balade) : relu aussitôt. Une histoire a le sien. */
	void FichierSouvenirs(const FString& F);
	void Oublier();
	void Retenir(const FString& X);
	/** Conversations menées jusqu'au bout depuis le début, et la dernière. */
	int32 Termines() const { return NbTermines; }
	const FString& DernierTermine() const { return Termine; }

private:
	bool Lire();
	void Aller(const FString& Noeud);
	void Jouer(int32 k);
	void FinDuNoeud();
	/** Première réplique à partir de k dont les conditions sont remplies ; INDEX_NONE : plus aucune. */
	int32 Prochaine(int32 k) const;
	void LireSouvenirs();
	void LireFichier(const FString& F, const FString& Prefixe = FString());
	float JouerWav(const FString& Fichier_);
	FString Fichier() const;
	void Taire();

	UVCDialogueSousSysteme* S = nullptr;
	bool bLu = false, bActif = false, bChoix = false, bPret = false;
	int32 NbTermines = 0;
	FString Termine, FichierChoisi;
	TMap<FString, FVCConversation> Conversations;
	TMap<FString, FString> Noms;
	TMap<FString, FString> DossiersVoix;
	struct FRegle { FString Personnage; TArray<FString> Objets, Conv, Revu; };
	TArray<FRegle> Rue;
	TSet<FString> Souvenirs;

	FString IdConv, IdNoeud, NomQui, TexteLigne, Ligne, NomPassant;
	const FVCConversation* Conv = nullptr;
	const FVCNoeud* N = nullptr;
	int32 iLigne = 0, Sel = 0, Pris = 0;
	float Temps = 0.f, Fin = 0.f, Attente = 0.f, TempsChoix = 0.f;
	TSet<FString> Uses;
	TArray<const FVCChoix*> Offerts;
	TWeakObjectPtr<UAudioComponent> Voix;
	TArray<float> Levres;   // volume de la prise en cours, pour les lèvres
};
