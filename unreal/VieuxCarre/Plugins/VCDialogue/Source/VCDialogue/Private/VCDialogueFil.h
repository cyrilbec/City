// Fil de travail unique du dialogue : les travaux (chargement du modèle, ouverture, répliques, fermeture) s'exécutent dans l'ordre,
// un seul à la fois, hors du fil du jeu. À l'arrêt, ceux qui restent sont faits avant de rendre la main (mémoire enregistrée).
#pragma once

#include "CoreMinimal.h"
#include "Containers/Queue.h"
#include "HAL/Runnable.h"
#include "HAL/RunnableThread.h"
#include "HAL/Event.h"
#include "HAL/PlatformProcess.h"
#include <atomic>

class FVCDialogueFil : public FRunnable
{
public:
	FVCDialogueFil()
	{
		Reveil = FPlatformProcess::GetSynchEventFromPool(false);
		Thread = FRunnableThread::Create(this, TEXT("VCDialogue"), 0, TPri_BelowNormal);
	}

	virtual ~FVCDialogueFil() override
	{
		Arreter();
		FPlatformProcess::ReturnSynchEventToPool(Reveil);
	}

	void Envoyer(TUniqueFunction<void()> Travail)
	{
		Travaux.Enqueue(MoveTemp(Travail));
		Reveil->Trigger();
	}

	/** Finit les travaux en attente puis arrête le fil (bloquant). */
	void Arreter()
	{
		if (Thread)
		{
			bArret = true;
			Reveil->Trigger();
			Thread->WaitForCompletion();
			delete Thread;
			Thread = nullptr;
		}
	}

	virtual uint32 Run() override
	{
		for (;;)
		{
			TUniqueFunction<void()> T;
			while (Travaux.Dequeue(T))
			{
				T();
			}
			if (bArret)
			{
				while (Travaux.Dequeue(T))
				{
					T();
				}
				return 0;
			}
			Reveil->Wait(500);
		}
	}

private:
	TQueue<TUniqueFunction<void()>, EQueueMode::Mpsc> Travaux;
	FEvent* Reveil = nullptr;
	FRunnableThread* Thread = nullptr;
	std::atomic<bool> bArret{false};
};
