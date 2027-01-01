// 照着核心 Hud 给的绘制指令画（排版都在 Core/JmcHud.cpp）。
#pragma once
#include "Fonts/SlateFontInfo.h"
#include "JmcHud.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SLeafWidget.h"

class UTexture2D;

class SJmcHud : public SLeafWidget {
public:
	SLATE_BEGIN_ARGS(SJmcHud) {}
	SLATE_END_ARGS()
	void Construct(const FArguments& Args);
	// 给出这一帧的指令；参数是画面多大（像素）
	TFunction<const std::vector<jmc::HudCmd>&(FVector2D)> Source;
	double MeasureEm(const std::string& Text, jmc::Font Font) const;

	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1920, 1080); }
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Cull, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

	// Queue one gesture for the next game tick, after the water worker has
	// stopped reading the stage. A closed HUD never takes keyboard focus.
	jmc::Desk* Panel = nullptr;
	TOptional<jmc::Desk::Button> Pending;
	virtual bool SupportsKeyboardFocus() const override { return Panel && Panel->controls(); }
	virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& Event) override;
	virtual FReply OnMouseMove(const FGeometry& Geo, const FPointerEvent& Event) override;
	virtual FReply OnMouseButtonDown(const FGeometry& Geo, const FPointerEvent& Event) override;
private:
	void Pick(int Index);
	int ButtonAt(const FGeometry& Geo, const FPointerEvent& Event) const;
	FSlateFontInfo FontOf(jmc::Font Font, double Px, double Spacing) const;
	const FSlateBrush* QrBrush(const jmc::QrCode* Qr) const;
	void LoadArt(double Rem) const;                          // Content/Data/art/*.png，缩到这块屏幕上要的大小：图是照 44 像素一个 rem 画的

	TSharedPtr<const FCompositeFont> Faces[3];
	TStrongObjectPtr<UTexture2D> SoftTex, GlowTex;
	mutable TMap<FString, TStrongObjectPtr<UTexture2D>> Arts; mutable double ArtRem = 0;
	mutable TMap<const jmc::QrCode*, TPair<TStrongObjectPtr<UTexture2D>, TSharedPtr<FSlateBrush>>> Qrs;
	mutable TArray<TSharedPtr<FSlateBrush>> Brushes;       // 这一帧用到的画刷：要活到画完
	TSharedPtr<FSlateBrush> Glow;
};
