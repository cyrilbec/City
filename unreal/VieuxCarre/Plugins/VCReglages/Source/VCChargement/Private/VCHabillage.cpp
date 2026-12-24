#include "VCHabillage.h"

#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformMisc.h"
#include "IImageWrapperModule.h"
#include "ImageCore.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "Styling/CoreStyle.h"

DEFINE_LOG_CATEGORY_STATIC(LogVCHabillage, Log, All);

FVCHabillage& FVCHabillage::Obtenir()
{
	static FVCHabillage H;
	return H;
}

void FVCHabillage::Charger()
{
	if (bCharge || !FSlateApplication::IsInitialized() || !FSlateApplication::Get().GetRenderer())
	{
		return;
	}
	bCharge = true;
	IImageWrapperModule& Lecteur = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	const FString Dossier = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Data/menu"));
	for (const TCHAR* Nom : { TEXT("fond"), TEXT("frise"), TEXT("fleur"), TEXT("filet"), TEXT("titre"), TEXT("halo"), TEXT("voile") })
	{
		TArray64<uint8> Brut;
		FImage Im;
		const FString Fichier = Dossier / (FString(Nom) + TEXT(".png"));
		if (!FFileHelper::LoadFileToArray(Brut, *Fichier) || !Lecteur.DecompressImage(Brut.GetData(), Brut.Num(), Im))
		{
			UE_LOG(LogVCHabillage, Warning, TEXT("image absente ou illisible : %s"), *Fichier);
			continue;
		}
		Im.ChangeFormat(ERawImageFormat::BGRA8, EGammaSpace::sRGB);
		const TArray<uint8> Octets(Im.RawData.GetData(), int32(Im.RawData.Num()));
		if (TSharedPtr<FSlateDynamicImageBrush> B = FSlateDynamicImageBrush::CreateWithImageData(FName(*(TEXT("VCMenu_") + FString(Nom))), FVector2D(Im.SizeX, Im.SizeY), Octets))
		{
			Images.Add(Nom, B);
		}
	}
	const FString Polices = FPlatformMisc::GetEnvironmentVariable(TEXT("WINDIR")) / TEXT("Fonts");
	auto Lire = [&Polices](std::initializer_list<const TCHAR*> Noms) -> TSharedPtr<const FCompositeFont>
	{
		for (const TCHAR* N : Noms)
		{
			const FString F = Polices / N;
			if (FPaths::FileExists(F))
			{
				return MakeShared<FStandaloneCompositeFont>(NAME_None, F, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
			}
		}
		return nullptr;
	};
	Romain = Lire({ TEXT("pala.ttf"), TEXT("georgia.ttf") });
	Italique = Lire({ TEXT("palai.ttf"), TEXT("georgiai.ttf") });
}

void FVCHabillage::Liberer()
{
	Images.Empty();
	bCharge = false;
}

const FSlateBrush* FVCHabillage::Image(const TCHAR* Nom) const
{
	const TSharedPtr<FSlateDynamicImageBrush>* B = Images.Find(Nom);
	return B ? B->Get() : nullptr;
}

FSlateFontInfo FVCHabillage::Police(float Taille, bool bItalique) const
{
	const TSharedPtr<const FCompositeFont>& P = bItalique ? Italique : Romain;
	return P.IsValid() ? FSlateFontInfo(P, Taille) : FCoreStyle::GetDefaultFontStyle(bItalique ? "Italic" : "Regular", FMath::Max(1, FMath::RoundToInt(Taille)));
}

FVCToile::FVCToile(const FGeometry& InG, FSlateWindowElementList& InListe, int32 InCouche, float InAlpha)
	: G(InG), Liste(InListe), Couche(InCouche), Alpha(InAlpha)
{
	const FVector2f T = FVector2f(G.GetLocalSize());
	S = FMath::Max(T.Y / 1080.f, 0.05f);
	L = T.X / S;
}

FPaintGeometry FVCToile::Boite(float X, float Y, float W, float H) const
{
	return G.ToPaintGeometry(FVector2f(W * S, H * S), FSlateLayoutTransform(FVector2f(X * S, Y * S)));
}

void FVCToile::Image(const TCHAR* Nom, float X, float Y, float W, float H, FLinearColor C)
{
	if (const FSlateBrush* B = FVCHabillage::Obtenir().Image(Nom))
	{
		C.A *= Alpha;
		FSlateDrawElement::MakeBox(Liste, Couche, Boite(X, Y, W, H), B, ESlateDrawEffect::None, C);
	}
}

void FVCToile::Aplat(float X, float Y, float W, float H, FLinearColor C)
{
	C.A *= Alpha;
	FSlateDrawElement::MakeBox(Liste, Couche, Boite(X, Y, W, H), FCoreStyle::Get().GetBrush("GenericWhiteBox"), ESlateDrawEffect::None, C);
}

void FVCToile::Degrade(float X, float Y, float W, float H, FLinearColor Haut, FLinearColor Bas)
{
	Haut.A *= Alpha;
	Bas.A *= Alpha;
	TArray<FSlateGradientStop> P;
	P.Emplace(FVector2f(0.f, 0.f), Haut);
	P.Emplace(FVector2f(W * S, H * S), Bas);
	FSlateDrawElement::MakeGradient(Liste, Couche, Boite(X, Y, W, H), MoveTemp(P), Orient_Horizontal, ESlateDrawEffect::None);
}

float FVCToile::Mesurer(const FString& T, float Taille, bool bItalique) const
{
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, FVCHabillage::Obtenir().Police(Taille * S, bItalique)).X / S;
}

float FVCToile::Texte(const FString& T, float X, float Y, float Taille, FLinearColor C, float Alignement, bool bItalique)
{
	const float W = Mesurer(T, Taille, bItalique);
	const FSlateFontInfo P = FVCHabillage::Obtenir().Police(Taille * S, bItalique);
	X -= W * Alignement;
	C.A *= Alpha;
	FSlateDrawElement::MakeText(Liste, Couche, Boite(X + 1.5f, Y + 2.f, W + 8.f, Taille * 2.f), T, P, ESlateDrawEffect::None, FLinearColor(0.f, 0.f, 0.f, 0.75f * C.A));
	FSlateDrawElement::MakeText(Liste, Couche + 1, Boite(X, Y, W + 8.f, Taille * 2.f), T, P, ESlateDrawEffect::None, C);
	return W;
}

void FVCToile::Paragraphe(const FString& T, float X, float Y, float Large, float Taille, FLinearColor C)
{
	TArray<FString> Mots;
	T.ParseIntoArray(Mots, TEXT(" "));
	FString Ligne;
	for (const FString& M : Mots)
	{
		const FString Essai = Ligne.IsEmpty() ? M : Ligne + TEXT(" ") + M;
		if (!Ligne.IsEmpty() && Mesurer(Essai, Taille, true) > Large)
		{
			Texte(Ligne, X, Y, Taille, C, 0.f, true);
			Y += Taille * 1.65f;
			Ligne = M;
		}
		else
		{
			Ligne = Essai;
		}
	}
	Texte(Ligne, X, Y, Taille, C, 0.f, true);
}

void FVCToile::Decouper(float X, float Y, float W, float H)
{
	Liste.PushClip(FSlateClippingZone(Boite(X, Y, W, H)));
}

void FVCToile::FinDecoupe()
{
	Liste.PopClip();
}

void FVCToile::Fond(const TCHAR* Nom, float Zoom, FLinearColor C)
{
	if (const FSlateBrush* B = FVCHabillage::Obtenir().Image(Nom))
	{
		const float A = B->GetImageSize().X / FMath::Max(1.f, float(B->GetImageSize().Y));
		const float H = FMath::Max(1080.f, L / A) * Zoom;
		Image(Nom, (L - H * A) * 0.5f, (1080.f - H) * 0.5f, H * A, H, C);
	}
}

void FVCToile::Frise(float Y, float H)
{
	const float Pas = H * 320.f / 190.f;
	const int32 N = FMath::Max(1, FMath::CeilToInt(L / Pas));
	const float Debut = (L - N * Pas) * 0.5f;          // motif centré
	for (int32 i = 0; i < N; ++i)
	{
		Image(TEXT("frise"), Debut + i * Pas, Y, Pas, H);
	}
}
