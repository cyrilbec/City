#include "SVCReglagesMenu.h"

#include "Brushes/SlateColorBrush.h"
#include "InputCoreTypes.h"
#include "Styling/CoreStyle.h"
#include "VCReglagesSousSysteme.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
	const FSlateBrush* Blanc()
	{
		static FSlateColorBrush B(FLinearColor::White);
		return &B;
	}
	FSlateFontInfo Police(const char* Style, int32 Taille)
	{
		return FCoreStyle::GetDefaultFontStyle(Style, Taille);
	}
	const FLinearColor Texte(0.92f, 0.90f, 0.86f);
	const FLinearColor Discret(0.65f, 0.63f, 0.60f);
	const FLinearColor Or(0.95f, 0.78f, 0.42f);
}

void SVCReglagesMenu::Construct(const FArguments& InArgs)
{
	S = InArgs._SousSysteme;
	UVCReglagesSousSysteme* Sys = S.Get();
	const int32 N = Sys ? Sys->GetReglages().Num() : 0;
	TWeakObjectPtr<UVCReglagesSousSysteme> W = S;

	TSharedRef<SVerticalBox> Liste = SNew(SVerticalBox);
	Lignes.SetNum(N);
	for (int32 i = 0; i < N; ++i)
	{
		const FVCReglage& R = Sys->GetReglages()[i];
		if (R.Type == EVCTypeReglage::Titre)
		{
			TSharedRef<SWidget> T = SNew(SBox).Padding(FMargin(4.f, 14.f, 4.f, 4.f))
			[
				SNew(STextBlock).Font(Police("Bold", 15)).ColorAndOpacity(Or).Text(FText::FromString(R.Nom))
			];
			Lignes[i] = T;
			Liste->AddSlot().AutoHeight()[T];
			continue;
		}
		TSharedRef<SWidget> L = SNew(SBorder)
			.BorderImage(Blanc())
			.Padding(FMargin(8.f, 3.f))
			.BorderBackgroundColor(TAttribute<FSlateColor>::CreateLambda([this, i]() { return FSlateColor(i == Sel ? FLinearColor(1.f, 0.85f, 0.5f, 0.18f) : FLinearColor(0.f, 0.f, 0.f, 0.f)); }))
			.OnMouseButtonDown_Lambda([this, i](const FGeometry&, const FPointerEvent&) { Sel = i; return FReply::Handled(); })
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
				[
					SNew(STextBlock).Font(Police("Regular", 13)).ColorAndOpacity(Texte).Text(FText::FromString(R.Nom))
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(SButton).IsFocusable(false).ContentPadding(FMargin(8.f, 0.f))
					.OnClicked_Lambda([this, i]() { Sel = i; return Changer(i, -1); })
					[ SNew(STextBlock).Font(Police("Bold", 13)).Text(FText::FromString(TEXT("<"))) ]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(SBox).WidthOverride(240.f).HAlign(HAlign_Center)
					[
						SNew(STextBlock).Font(Police("Bold", 13)).ColorAndOpacity(Texte)
						.Text(TAttribute<FText>::CreateLambda([W, i]() { UVCReglagesSousSysteme* X = W.Get(); return X ? FText::FromString(X->LibelleCourant(i)) : FText::GetEmpty(); }))
					]
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[
					SNew(SButton).IsFocusable(false).ContentPadding(FMargin(8.f, 0.f))
					.OnClicked_Lambda([this, i]() { Sel = i; return Changer(i, +1); })
					[ SNew(STextBlock).Font(Police("Bold", 13)).Text(FText::FromString(TEXT(">"))) ]
				]
			];
		Lignes[i] = L;
		Liste->AddSlot().AutoHeight()[L];
	}

	ChildSlot
	.HAlign(HAlign_Left)
	.VAlign(VAlign_Fill)
	.Padding(FMargin(40.f, 40.f, 0.f, 40.f))
	[
		SNew(SBox).WidthOverride(760.f)
		[
			SNew(SBorder).BorderImage(Blanc()).BorderBackgroundColor(FLinearColor(0.02f, 0.02f, 0.025f, 0.86f)).Padding(FMargin(18.f, 14.f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(STextBlock).Font(Police("Bold", 20)).ColorAndOpacity(Texte).Text(FText::FromString(TEXT("Réglages")))
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 6.f)
				[
					SNew(STextBlock).Font(Police("Regular", 12)).ColorAndOpacity(Or)
					.Text(TAttribute<FText>::CreateLambda([W]() { UVCReglagesSousSysteme* X = W.Get(); return X ? FText::FromString(X->TextePerf()) : FText::GetEmpty(); }))
				]
				+ SVerticalBox::Slot().FillHeight(1.f)
				[
					SAssignNew(Defilement, SScrollBox)
					+ SScrollBox::Slot()[Liste]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 10.f, 0.f, 0.f)
				[
					SNew(SBox).MinDesiredHeight(44.f)
					[
						SNew(STextBlock).Font(Police("Italic", 12)).ColorAndOpacity(Discret).AutoWrapText(true)
						.Text(TAttribute<FText>::CreateLambda([this, W]()
						{
							UVCReglagesSousSysteme* X = W.Get();
							return X && X->GetReglages().IsValidIndex(Sel) ? FText::FromString(X->GetReglages()[Sel].Aide) : FText::GetEmpty();
						}))
					]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 6.f, 0.f, 0.f)
				[
					SNew(STextBlock).Font(Police("Regular", 11)).ColorAndOpacity(Discret)
					.Text(FText::FromString(TEXT("Haut/bas : choisir   Gauche/droite : changer   F1 Balade  F2 Qualité  F3 Photo   O ou Échap : fermer (enregistré)")))
				]
			]
		]
	];
}

void SVCReglagesMenu::Deplacer(int32 Delta)
{
	UVCReglagesSousSysteme* X = S.Get();
	if (!X)
	{
		return;
	}
	const TArray<FVCReglage>& R = X->GetReglages();
	int32 k = Sel;
	for (int32 n = 0; n < R.Num(); ++n)
	{
		k += Delta;
		if (!R.IsValidIndex(k))
		{
			return;   // bout de la liste
		}
		if (R[k].Type != EVCTypeReglage::Titre)
		{
			break;
		}
	}
	if (!R.IsValidIndex(k) || R[k].Type == EVCTypeReglage::Titre)
	{
		return;
	}
	Sel = k;
	if (Defilement.IsValid() && Lignes.IsValidIndex(k) && Lignes[k].IsValid())
	{
		// le titre de la section reste visible en remontant
		const int32 Vue = (k > 0 && R[k - 1].Type == EVCTypeReglage::Titre) ? k - 1 : k;
		Defilement->ScrollDescendantIntoView(Lignes[Vue], true, EDescendantScrollDestination::IntoView);
	}
}

FReply SVCReglagesMenu::Changer(int32 i, int32 Delta)
{
	if (UVCReglagesSousSysteme* X = S.Get())
	{
		X->Changer(i, Delta);
	}
	return FReply::Handled();
}

FReply SVCReglagesMenu::OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent)
{
	UVCReglagesSousSysteme* X = S.Get();
	if (!X)
	{
		return FReply::Unhandled();
	}
	const FKey K = InKeyEvent.GetKey();
	if (K == EKeys::Up || K == EKeys::Gamepad_DPad_Up)
	{
		Deplacer(-1);
	}
	else if (K == EKeys::Down || K == EKeys::Gamepad_DPad_Down)
	{
		Deplacer(+1);
	}
	else if (K == EKeys::Left || K == EKeys::Gamepad_DPad_Left)
	{
		X->Changer(Sel, -1);
	}
	else if (K == EKeys::Right || K == EKeys::Enter || K == EKeys::Gamepad_DPad_Right)
	{
		X->Changer(Sel, +1);
	}
	else if (K == EKeys::F1 || K == EKeys::F2 || K == EKeys::F3)
	{
		X->AppliquerPreset(K == EKeys::F1 ? 0 : (K == EKeys::F2 ? 1 : 2));
	}
	else if (K == EKeys::O || K == EKeys::Escape || K == EKeys::Tab || K == EKeys::Gamepad_Special_Right || K == EKeys::Gamepad_FaceButton_Right)
	{
		X->Basculer();
	}
	else
	{
		return FReply::Unhandled();
	}
	return FReply::Handled();
}
