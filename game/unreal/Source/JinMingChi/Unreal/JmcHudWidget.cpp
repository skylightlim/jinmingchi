#include "JmcHudWidget.h"
#include "Brushes/SlateImageBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "ImageCore.h"
#include "ImageUtils.h"
#include "JmcConvert.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"

using namespace jmc;

namespace {
// 一张小灰度图（只用透明度）：f(u, v)，u、v 从 −1 到 1
UTexture2D* MakeAlpha(int32 Size, TextureFilter Filter, TFunctionRef<float(int32, int32)> F) {
	UTexture2D* T = UTexture2D::CreateTransient(Size, Size, PF_B8G8R8A8);
	T->SRGB = true; T->Filter = Filter; T->NeverStream = true; T->CompressionSettings = TC_EditorIcon;
	FTexture2DMipMap& Mip = T->GetPlatformData()->Mips[0];
	FColor* Px = static_cast<FColor*>(Mip.BulkData.Lock(LOCK_READ_WRITE));
	for (int32 Y = 0; Y < Size; Y++) for (int32 X = 0; X < Size; X++) Px[Y * Size + X] = FColor(255, 255, 255, uint8(FMath::Clamp(F(X, Y), 0.f, 1.f) * 255 + 0.5f));
	Mip.BulkData.Unlock();
	T->UpdateResource();
	return T;
}
} // namespace

void SJmcHud::Construct(const FArguments&) {
	static const TCHAR* Files[] = {TEXT("Title.ttf"), TEXT("Song.otf"), TEXT("Mono.ttf")};
	for (int32 i = 0; i < 3; i++) {
		TSharedRef<FStandaloneCompositeFont> F = MakeShared<FStandaloneCompositeFont>();
		F->DefaultTypeface.AppendFont(TEXT("Default"), FPaths::ProjectContentDir() / TEXT("Data/fonts") / Files[i], EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		F->FallbackTypeface.Typeface.AppendFont(TEXT("Default"), FPaths::ProjectContentDir() / TEXT("Data/fonts/Song.otf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		Faces[i] = F;
	}
	// 投影：中间实、四边按高斯淡出，九宫格拉伸；光斑：从中心线性淡到边
	SoftTex.Reset(MakeAlpha(64, TF_Bilinear, [](int32 X, int32 Y) { const auto G = [](int32 V) { const float D = FMath::Min(V, 63 - V) / 31.f; return D * D * (3 - 2 * D); }; return G(X) * G(Y); }));
	GlowTex.Reset(MakeAlpha(256, TF_Bilinear, [](int32 X, int32 Y) { return 1 - FMath::Sqrt(FMath::Square((X - 127.5f) / 127.5f) + FMath::Square((Y - 127.5f) / 127.5f)); }));
	Glow = MakeShared<FSlateImageBrush>(GlowTex.Get(), FVector2D(256, 256));
	SetVisibility(EVisibility::HitTestInvisible);
}

FSlateFontInfo SJmcHud::FontOf(jmc::Font Font, double Px, double Spacing) const {
	FSlateFontInfo I(Faces[int32(Font)], float(Px * 72 / 96), TEXT("Default"));   // Slate 的字号是磅
	I.LetterSpacing = int32(Spacing * 1000);
	return I;
}
double SJmcHud::MeasureEm(const std::string& Text, jmc::Font Font) const {
	return FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(JmcUe::Str(Text), FontOf(Font, 100, 0)).X / 100;
}
const FSlateBrush* SJmcHud::QrBrush(const QrCode* Qr) const {
	TPair<TStrongObjectPtr<UTexture2D>, TSharedPtr<FSlateBrush>>& E = Qrs.FindOrAdd(Qr);
	if (!E.Value) {
		E.Key.Reset(MakeAlpha(Qr->size + 6, TF_Nearest, [Qr](int32 X, int32 Y) { return Qr->dark(Y - 3, X - 3) ? 1.f : 0.f; }));
		E.Value = MakeShared<FSlateImageBrush>(E.Key.Get(), FVector2D(Qr->size + 6));
	}
	return E.Value.Get();
}

void SJmcHud::LoadArt(double Rem) const {
	ArtRem = Rem; Arts.Reset();
	const FString Dir = FPaths::ProjectContentDir() / TEXT("Data/art"); TArray<FString> Files; IFileManager::Get().FindFiles(Files, *(Dir / TEXT("*.png")), true, false);
	for (const FString& F : Files) {
		FImage Full, Small; if (!FImageUtils::LoadImage(*(Dir / F), Full)) { UE_LOG(LogTemp, Warning, TEXT("[jmc] cannot read %s"), *F); continue; }
		const double K = FMath::Min(1.0, Rem / 44 * 1.25);           // a little finer than the screen: the slices are never shown exactly pixel on pixel
		FImageCore::ResizeImageAllocDest(Full, Small, FMath::Max(1, FMath::RoundToInt(Full.SizeX * K)), FMath::Max(1, FMath::RoundToInt(Full.SizeY * K)), ERawImageFormat::BGRA8, EGammaSpace::sRGB);
		UTexture2D* T = FImageUtils::CreateTexture2DFromImage(Small); if (!T) continue;
		T->Filter = TF_Bilinear; T->AddressX = T->AddressY = TA_Clamp; T->NeverStream = true; T->UpdateResource(); Arts.Add(FPaths::GetBaseFilename(F)).Reset(T);
	}
	UE_LOG(LogTemp, Display, TEXT("[jmc] %d pictures for the screen at %.1f pixels to a rem"), Arts.Num(), Rem);
}

int32 SJmcHud::OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle&, bool) const {
	if (!Source) return Layer;
	const FVector2D Size = Geo.GetLocalSize();
	const double R = Hud::rem(Size.X, Size.Y);
	Brushes.Reset();
	if (R > 1 && FMath::Abs(R - ArtRem) > 0.5) LoadArt(R);         // at the first picture, while the loading card is up, and when the window gets another size
	const auto At = [&](double X, double Y, double W, double H) { return Geo.ToPaintGeometry(FVector2f(W * R, H * R), FSlateLayoutTransform(FVector2f(X * R, Y * R))); };
	const auto Round = [&](double X, double Y, double W, double H, double Rad, const Rgba& Fill, const Rgba& Line, double LineW) {
		const TSharedPtr<FSlateBrush> B = MakeShared<FSlateRoundedBoxBrush>(FSlateColor(JmcUe::Ui(Fill)), float(Rad * R), FSlateColor(JmcUe::Ui(Line)), float(LineW * R));
		Brushes.Add(B);
		FSlateDrawElement::MakeBox(Out, Layer++, At(X, Y, W, H), B.Get(), ESlateDrawEffect::None, JmcUe::Ui(Fill));
	};
	for (const HudCmd& C : Source(Size)) switch (C.kind) {
		case HudCmd::Kind::Box:
			if (C.shadow.a > 0.003) {
				const double E = C.shadowBlur, S = 2 * E * R / 32;          // 模糊往外、往里各铺开 E。引擎的九宫格按贴图真实的大小留边（64 的一半，32），不看 ImageSize，所以整个框缩小 S 倍画、再放大 S 倍：不然边上 32 个像素就从没有变到全黑，看着是个黑方框
				const TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
				B->DrawAs = ESlateBrushDrawType::Box; B->Margin = FMargin(0.5f); B->ImageSize = FVector2D(64); B->SetResourceObject(SoftTex.Get()); Brushes.Add(B);
				FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(FVector2f((C.w + 2 * E) * R / S, (C.h + 2 * E) * R / S), FSlateLayoutTransform(float(S), FVector2f((C.x - E) * R, (C.y - E + C.shadowY) * R))), B.Get(), ESlateDrawEffect::None, JmcUe::Ui(C.shadow));
			}
			if (C.gradient) {
				TArray<FSlateGradientStop> Stops; Stops.Emplace(FVector2D(0, 0), JmcUe::Ui(C.fill)); Stops.Emplace(FVector2D(0, C.h * R), JmcUe::Ui(C.fill2));
				FSlateDrawElement::MakeGradient(Out, Layer++, At(C.x, C.y, C.w, C.h), Stops, Orient_Horizontal);   // 这里的 Horizontal 指色带是横的：从上到下变
			} else Round(C.x, C.y, C.w, C.h, C.radius, C.fill, C.border, C.borderW);
			break;
		case HudCmd::Kind::Glow: FSlateDrawElement::MakeBox(Out, Layer++, At(C.x, C.y, C.w, C.h), Glow.Get(), ESlateDrawEffect::None, JmcUe::Ui(C.fill)); break;
		case HudCmd::Kind::Ring: {
			Rgba None = C.fill; None.a = 0;
			for (int32 i = 4; i > 0; i--) { Rgba S = C.shadow; S.a *= 0.16; const double G = C.shadowBlur * 0.5 * i / 4; Round(C.x - C.w - G, C.y - C.w - G, 2 * (C.w + G), 2 * (C.w + G), C.w + G, None, S, C.borderW + 2 * G); }
			Round(C.x - C.w, C.y - C.w, 2 * C.w, 2 * C.w, C.w, None, C.fill, C.borderW);
			break;
		}
		case HudCmd::Kind::Text: {
			const FSlateFontInfo F = FontOf(C.font, C.size * R, C.spacing);
			const FString T = JmcUe::Str(C.text);
			const FVector2D M = FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(T, F);
			const double Tail = C.align > 0 ? C.spacing * C.size * R * 0.5 : 0;     // 字距加在每个字后面，居中时挪回半个
			const FVector2f P(C.x * R - M.X * C.align + Tail, C.y * R - M.Y / 2);
			const auto Draw = [&](FVector2f Off, const Rgba& Col) {
				FSlateDrawElement::MakeText(Out, Layer, Geo.ToPaintGeometry(FVector2f(M), FSlateLayoutTransform(P + Off), FSlateRenderTransform(FScale2f(float(C.scale))), FVector2f(0.5f, 0.5f)), T, F, ESlateDrawEffect::None, JmcUe::Ui(Col));
			};
			if (C.shadow.a > 0.003) {                                       // 字的软影：错开着叠十六层
				Rgba S = C.shadow; S.a *= 0.11;
				for (int32 i = 0; i < 16; i++) { const double A = i * 2.399963, Q = FMath::Sqrt((i + 0.5) / 16) * C.shadowBlur * 0.55 * R; Draw(FVector2f(FMath::Cos(A) * Q, FMath::Sin(A) * Q + C.shadowY * R), S); }
				Layer++;
			}
			Draw(FVector2f::ZeroVector, C.fill); Layer++;
			break;
		}
		case HudCmd::Kind::Image: {
			const TStrongObjectPtr<UTexture2D>* T = Arts.Find(JmcUe::Str(C.text)); if (!T) break;
			const TSharedPtr<FSlateBrush> B = MakeShared<FSlateBrush>();
			B->DrawAs = ESlateBrushDrawType::Image; B->ImageSize = FVector2D(C.w * R, C.h * R); B->SetResourceObject(T->Get()); B->SetUVRegion(FBox2f(FVector2f(float(C.u0), float(C.v0)), FVector2f(float(C.u1), float(C.v1)))); Brushes.Add(B);
			FSlateDrawElement::MakeBox(Out, Layer, At(C.x, C.y, C.w, C.h), B.Get(), ESlateDrawEffect::NoPixelSnapping, JmcUe::Ui(C.fill)); Layer++;
			break;
		}
		case HudCmd::Kind::Qr:
			Round(C.x, C.y, C.w, C.h, C.radius, C.fill2, C.fill2, 0);
			FSlateDrawElement::MakeBox(Out, Layer++, At(C.x, C.y, C.w, C.h), QrBrush(C.qr), ESlateDrawEffect::None, JmcUe::Ui(C.fill));
			break;
	}
	return Layer;
}

int SJmcHud::ButtonAt(const FGeometry& Geo, const FPointerEvent& Event) const {
	if (!Panel || !Panel->controls() || Panel->edit >= 0) return -1;
	const FVector2D P = Geo.AbsoluteToLocal(Event.GetScreenSpacePosition());
	const FVector2D Size = Geo.GetLocalSize();
	const double R = Hud::rem(Size.X, Size.Y);
	return R > 0 ? Panel->at(P.X / R, P.Y / R) : -1;
}
void SJmcHud::Pick(int Index) {
	if (Panel && Index >= 0 && size_t(Index) < Panel->buttons.size()) Pending = Panel->buttons[size_t(Index)];
}
FReply SJmcHud::OnMouseMove(const FGeometry& Geo, const FPointerEvent& Event) {
	if (Panel && !Event.GetCursorDelta().IsNearlyZero()) Panel->focus = ButtonAt(Geo, Event);
	return FReply::Handled();
}
FReply SJmcHud::OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& Event) {
	if (Event.GetEffectingButton() == EKeys::LeftMouseButton) Pick(ButtonAt(Geo, Event));
	return FReply::Handled().SetUserFocus(SharedThis(this));
}
FReply SJmcHud::OnKeyDown(const FGeometry&, const FKeyEvent& Event) {
	if (!Panel || !Panel->controls() || Panel->edit >= 0) return FReply::Unhandled();
	const FKey K = Event.GetKey();
	if (K == EKeys::Up || K == EKeys::Left) Panel->step(-1);
	else if (K == EKeys::Down || K == EKeys::Right) Panel->step(1);
	else if (!Event.IsRepeat()) {
		if (K == EKeys::Escape || K == EKeys::Tab || K == EKeys::L)
			Pending = Desk::Button{Desk::Go, K == EKeys::L ? Desk::Board : Desk::Closed, 0, 0, 0, 0};
		else if (K == EKeys::R) Pending = Desk::Button{Desk::Reset, 0, 0, 0, 0, 0};
		else if (K == EKeys::Enter || K == EKeys::SpaceBar) Pick(Panel->focus);
	}
	return FReply::Handled();
}
