#include "SVCDialogueFenetre.h"

#include "Brushes/SlateColorBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "Styling/CoreStyle.h"
#include "VCDialogueSousSysteme.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	const FSlateBrush* Fond()
	{
		static FSlateColorBrush B(FLinearColor(0.f, 0.f, 0.f, 0.62f));
		return &B;
	}
	const FSlateBrush* FondInvite()
	{
		static FSlateColorBrush B(FLinearColor(0.f, 0.f, 0.f, 0.45f));
		return &B;
	}
	FSlateFontInfo Police(const char* Style, int32 Taille)
	{
		return FCoreStyle::GetDefaultFontStyle(Style, Taille);
	}
}

void SVCDialogueFenetre::Construct(const FArguments& InArgs)
{
	S = InArgs._SousSysteme;
	TWeakObjectPtr<UVCDialogueSousSysteme> W = S;
	auto Txt = [W](auto Fn) { return TAttribute<FText>::CreateLambda([W, Fn]() { UVCDialogueSousSysteme* X = W.Get(); return X ? FText::FromString(Fn(X)) : FText::GetEmpty(); }); };

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Bottom)
		.Padding(FMargin(0.f, 0.f, 0.f, 48.f))
		[
			SNew(SVerticalBox)
			// statut : chargement du modèle, souvenir enregistré, erreur
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0.f, 0.f, 0.f, 8.f)
			[
				SNew(SBorder).BorderImage(FondInvite()).Padding(FMargin(14.f, 6.f)).Visibility(this, &SVCDialogueFenetre::VisStatut)
				[
					SNew(STextBlock).Font(Police("Italic", 14)).ColorAndOpacity(FLinearColor(0.85f, 0.85f, 0.85f))
					.Text(Txt([](UVCDialogueSousSysteme* X) { return X->StatutAffiche(); }))
				]
			]
			// invite
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBorder).BorderImage(FondInvite()).Padding(FMargin(16.f, 8.f)).Visibility(this, &SVCDialogueFenetre::VisInvite)
				[
					SNew(STextBlock).Font(Police("Bold", 17)).ColorAndOpacity(FLinearColor(1.f, 0.93f, 0.75f))
					.Text(FText::FromString(TEXT("E   Parler")))
				]
			]
			// sous-titres et saisie
			+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
			[
				SNew(SBox).WidthOverride(1100.f).Visibility(this, &SVCDialogueFenetre::VisPanneau)
				[
					SNew(SBorder).BorderImage(Fond()).Padding(FMargin(22.f, 16.f))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 6.f)
						[
							SNew(STextBlock).Font(Police("Bold", 17)).ColorAndOpacity(FLinearColor(1.f, 0.80f, 0.42f))
							.Text(Txt([](UVCDialogueSousSysteme* X) { return X->GetNomAffiche(); }))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 6.f)
						[
							SNew(STextBlock).Font(Police("Italic", 15)).ColorAndOpacity(FLinearColor(0.72f, 0.76f, 0.82f)).AutoWrapText(true)
							.Visibility(this, &SVCDialogueFenetre::VisReplique)
							.Text(Txt([](UVCDialogueSousSysteme* X) { const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(TEXT("vc.personnage")); return FString::Printf(TEXT("%s : « %s »"), V && V->GetInt() == 1 ? TEXT("Rémy") : TEXT("Camille"), *X->GetDerniereReplique()); }))
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(STextBlock).Font(Police("Regular", 21)).ColorAndOpacity(FLinearColor::White).AutoWrapText(true)
							.Text(Txt([](UVCDialogueSousSysteme* X) { return X->TexteAffiche(); }))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
						[
							SNew(STextBlock).Font(Police("Italic", 14)).ColorAndOpacity(FLinearColor(0.62f, 0.85f, 0.95f))
							.Visibility(this, &SVCDialogueFenetre::VisGeste)
							.Text(Txt([](UVCDialogueSousSysteme* X) { return X->GesteAffiche(); }))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 12.f, 0.f, 0.f)
						[
							SNew(SVerticalBox).Visibility(this, &SVCDialogueFenetre::VisSaisie)
							+ SVerticalBox::Slot().AutoHeight()
							[
								SAssignNew(Saisie, SEditableTextBox)
								.Font(Police("Regular", 17))
								.HintText(FText::FromString(TEXT("Votre réplique…")))
								.ClearKeyboardFocusOnCommit(false)
								.SelectAllTextOnCommit(false)
								.RevertTextOnEscape(false)
								.OnKeyDownHandler(this, &SVCDialogueFenetre::SurToucheSaisie)
								.OnTextCommitted_Lambda([W, this](const FText& T, ETextCommit::Type Type)
								{
									if (Type == ETextCommit::OnEnter)
									{
										if (UVCDialogueSousSysteme* X = W.Get())
										{
											if (X->Saisie(T.ToString()) && Saisie.IsValid())
											{
												Saisie->SetText(FText::GetEmpty());
											}
										}
									}
								})
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
							[
								SNew(STextBlock).Font(Police("Regular", 12)).ColorAndOpacity(FLinearColor(0.6f, 0.6f, 0.6f))
								.Text(FText::FromString(TEXT("Entrée : dire   ·   Échap ou « fin » : prendre congé")))
							]
						]
					]
				]
			]
		]
	];
}

TSharedPtr<SWidget> SVCDialogueFenetre::GetSaisie() const
{
	return Saisie;
}

void SVCDialogueFenetre::Vider()
{
	if (Saisie.IsValid())
	{
		Saisie->SetText(FText::GetEmpty());
	}
}

void SVCDialogueFenetre::FocaliserSaisie()
{
	Vider();
	if (Saisie.IsValid() && FSlateApplication::IsInitialized())
	{
		FSlateApplication::Get().SetAllUserFocus(Saisie, EFocusCause::SetDirectly);
	}
}

FReply SVCDialogueFenetre::SurToucheSaisie(const FGeometry& Geo, const FKeyEvent& Evt)
{
	if (Evt.GetKey() == EKeys::Escape)
	{
		if (UVCDialogueSousSysteme* X = S.Get())
		{
			X->Fermer();
		}
		return FReply::Handled();
	}
	return FReply::Unhandled();
}

FReply SVCDialogueFenetre::OnKeyDown(const FGeometry& Geo, const FKeyEvent& Evt)
{
	UVCDialogueSousSysteme* X = S.Get();
	if (X && X->EstOuverte() && Evt.GetKey() == EKeys::Escape)
	{
		X->Fermer();
		return FReply::Handled();
	}
	return SCompoundWidget::OnKeyDown(Geo, Evt);
}

EVisibility SVCDialogueFenetre::VisPanneau() const
{
	const UVCDialogueSousSysteme* X = S.Get();
	return X && X->EstOuverte() && X->RecitEtat().IsEmpty() ? EVisibility::Visible : EVisibility::Collapsed;      // dialogue écrit : SVCRecitFenetre
}

EVisibility SVCDialogueFenetre::VisInvite() const
{
	return EVisibility::Collapsed;                 // dessinée par SVCRecitFenetre
}

EVisibility SVCDialogueFenetre::VisSaisie() const
{
	const UVCDialogueSousSysteme* X = S.Get();
	if (!X)
	{
		return EVisibility::Collapsed;
	}
	const EVCDialogueEtat E = X->GetEtat();
	return E == EVCDialogueEtat::Attente || E == EVCDialogueEtat::Calcul ? EVisibility::Visible : EVisibility::Collapsed;
}

EVisibility SVCDialogueFenetre::VisGeste() const
{
	const UVCDialogueSousSysteme* X = S.Get();
	return X && !X->GesteAffiche().IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
}

EVisibility SVCDialogueFenetre::VisReplique() const
{
	const UVCDialogueSousSysteme* X = S.Get();
	return X && !X->GetDerniereReplique().IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
}

EVisibility SVCDialogueFenetre::VisStatut() const
{
	const UVCDialogueSousSysteme* X = S.Get();
	return X && !X->StatutAffiche().IsEmpty() ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
}
