// Dialogues écrits à choix (« Ceux qui restent ») : Data/recit/*.json, écrits et contrôlés par tools/ecrit_recit.py. Aucun modèle de langage.
// Une conversation = des nœuds ; un nœud = des répliques (toujours sous-titrées ; voix /Game/Recit/Voix/<identifiant> si elle existe), puis des choix, une suite, ou la fin.
// La mise en scène (caméras, gestes, regards) est celle de VCScene ; les souvenirs des choix sont gardés dans Saved/Recit/souvenirs.json.
#pragma once

#include "CoreMinimal.h"

class UVCDialogueSousSysteme;
class UAudioComponent;
class AActor;

// TexteF / TexteH : le texte selon le héros choisi (vc.personnage, voir tools/ecrit_recit.py) ; Texte : celui de la conversation en cours.
struct FVCReplique { FString Id, Qui, Texte, Emotion, Geste, TexteF, TexteH; };
struct FVCChoix { FString Texte, Vers; TArray<FString> Si, Sauf; bool bUneFois = true; int32 Mini = 0; FString TexteF, TexteH; };
struct FVCNoeud { TArray<FVCReplique> Lignes; TArray<FVCChoix> Choix; TArray<FString> Retenir; FString Vers; };
struct FVCConversation { FString Debut; TMap<FString, FVCNoeud> Noeuds; };

class FVCRecit
{
public:
	explicit FVCRecit(UVCDialogueSousSysteme* InS) : S(InS) {}
	~FVCRecit();

	/** Conversation à jouer avec cette personne : étiquette vc_recit=<id>, sinon les règles de la rue (vide : rien à dire). */
	FString Pour(const AActor* A);
	bool Existe(const FString& Id) { return Lire() && Conversations.Contains(Id); }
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
	void Selectionner(int32 i);
	void Valider(int32 i = INDEX_NONE);
	/** Réplique suivante (les choix, eux, attendent). */
	void Passer();
	/** Une rencontre de rue se quitte à tout moment ; une scène de l'histoire va à son terme. */
	bool PeutQuitter() const { return bActif && IdConv.StartsWith(TEXT("rue_")); }
	FString Etat() const;
	bool Souvenir(const FString& X) const { return Souvenirs.Contains(X); }

private:
	bool Lire();
	void Aller(const FString& Noeud);
	void Jouer(int32 k);
	void FinDuNoeud();
	void Retenir(const FString& X);
	void Taire();

	UVCDialogueSousSysteme* S = nullptr;
	bool bLu = false, bActif = false, bChoix = false, bPret = false;
	TMap<FString, FVCConversation> Conversations;
	TMap<FString, FString> Noms;
	struct FRegle { FString Personnage; TArray<FString> Objets, Conv, Revu; };
	TArray<FRegle> Rue;
	TSet<FString> Souvenirs;

	FString IdConv, IdNoeud, NomQui, TexteLigne, Ligne, NomPassant;
	const FVCConversation* Conv = nullptr;
	const FVCNoeud* N = nullptr;
	int32 iLigne = 0, Sel = 0, Pris = 0;
	float Temps = 0.f, Fin = 0.f, Attente = 0.f;
	TSet<FString> Uses;
	TArray<const FVCChoix*> Offerts;
	TWeakObjectPtr<UAudioComponent> Voix;
};
