// The operator's keyboard and mouse, on the local game screen only.
#include "JmcScreen.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "JmcConvert.h"
#include "JmcHudWidget.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBox.h"

using namespace JmcUe;
using jmc::Desk;

namespace {
FString RecordsFile() { return FPaths::ProjectSavedDir() / TEXT("FastestBoats.json"); }
IConsoleVariable* DlssSwitch() {
#if PLATFORM_WINDOWS
	if (IsRHIDeviceNVIDIA()) {
		auto* V = IConsoleManager::Get().FindConsoleVariable(TEXT("r.NGX.DLSS.Enable"), false);
		if (V && !V->TestFlags(ECVF_CreatedFromIni) && !V->TestFlags(ECVF_Unregistered) && !V->TestFlags(ECVF_ReadOnly)) return V;
	}
#endif
	return nullptr;
}
struct FDetailSetting { const TCHAR* Name; float Levels[3]; };
constexpr FDetailSetting DetailSettings[] = {
	{TEXT("jmc.Shadows"), {0, 1, 2}}, {TEXT("jmc.Faces"), {2, 4, 8}},
	{TEXT("jmc.Mist"), {0, 1, 1}}, {TEXT("jmc.Bounce"), {0, 1, 1}},
	{TEXT("r.SSR.Quality"), {1, 2, 4}}, {TEXT("r.Nanite.MaxPixelsPerEdge"), {4, 2.5f, 1.5f}}
};
}

void AJmcScreen::SetupControls(const TCHAR* Cmd) {
	Desk& D = App->desk;
	FString Device; FParse::Value(Cmd, TEXT("-mic="), Device);
	D.microphone = [this, Device](bool bReal) {
		Mic.Reset();
		if (!bReal) return true;
		Mic = MakeUnique<FJmcMic>();
		if (Mic->Open(*App, Device)) return true;
		Mic.Reset(); return false;
	};
	if (App->game().realDrum() && !D.microphone(true)) {
		D.micFailed = true; App->drumMode(false);
		Note = {"Microphone unavailable. Using game drum."}; NoteUntil = FPlatformTime::Seconds() + 15;
	}
	D.video = [this](Desk::Action A, int Value) { Video(A, Value); };
	for (const auto& S : DetailSettings) if (auto* V = IConsoleManager::Get().FindConsoleVariable(S.Name))
		OriginalDetail.Add(S.Name, V->GetString());
	D.dlssAvailable = DlssSwitch() != nullptr;
	FString Shots; if (FParse::Value(Cmd, TEXT("-jmcshoot="), Shots)) return;
	auto& R = App->game().records();
	if (IFileManager::Get().FileExists(*RecordsFile())) {
		FString File;
		D.saveFailed = !FFileHelper::LoadFileToString(File, *RecordsFile()) || !R.load(Std(File));
		SavedRevision = R.revision();
	}
}

void AJmcScreen::SaveRecords() {
	const auto& R = App->game().records();
	if (Shoot.Active() || SavedRevision == R.revision()) return;
	SavedRevision = R.revision();
	const FString Path = RecordsFile(), Temp = Path + TEXT(".tmp");
	App->desk.saveFailed = !FFileHelper::SaveStringToFile(Str(R.save()), *Temp, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM)
		|| !IFileManager::Get().Move(*Path, *Temp, true);
}
void AJmcScreen::Brightness(int32 Step) {
	Bright = FMath::Clamp(Bright + 0.25f * Step, -2.f, 3.f);
	GConfig->SetFloat(TEXT("JinMingChi"), TEXT("Bright"), Bright, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}
void AJmcScreen::Video(Desk::Action Action, int Value) {
	Desk& D = App->desk;
	if (Action == Desk::Light) Brightness(Value);
	if (Action == Desk::Dlss && Settled >= 60) {
		if (auto* V = DlssSwitch()) {
			V->Set(Value, ECVF_SetByCode);
			D.dlss = V->GetInt() != 0;
		}
	}
	if (Action == Desk::Detail && Value >= -1 && Value <= 2) {
		for (const auto& S : DetailSettings) if (auto* V = IConsoleManager::Get().FindConsoleVariable(S.Name)) {
			if (Value < 0) {
				if (const auto* Original = OriginalDetail.Find(S.Name)) V->Set(**Original, ECVF_SetByCode);
			} else V->Set(S.Levels[Value], ECVF_SetByCode);
		}
		D.detail = Value;
	}
}
void AJmcScreen::BeginRename(UGameViewportClient& View) {
	const auto& Name = App->game().customName(App->desk.edit);
	const FVector2D Size = Hud->GetCachedGeometry().GetLocalSize();
	const float Rem = float(jmc::Hud::rem(Size.X, Size.Y));
	TSharedPtr<SEditableTextBox> Field;
	NameBox = SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center).Visibility(EVisibility::SelfHitTestInvisible)
	[
		SNew(SBox).WidthOverride(36 * Rem)
		[
			SAssignNew(Field, SEditableTextBox)
			.Text(FText::FromString(Str(Name))).HintText(FText::FromString(TEXT("Blank restores the boat name")))
			.Font(FCoreStyle::GetDefaultFontStyle("Regular", FMath::Max(12, FMath::RoundToInt(1.3f * Rem))))
			.MaximumLength(jmc::Records::LETTERS).SelectAllTextWhenFocused(true)
			.OnKeyDownHandler_Lambda([Weak = TWeakObjectPtr<AJmcScreen>(this)](const FGeometry&, const FKeyEvent& Event) {
				if (Event.GetKey() != EKeys::Escape) return FReply::Unhandled();
				if (Weak.IsValid()) Weak->bCancelName = true;
				return FReply::Handled();
			})
			.OnTextCommitted_Lambda([Weak = TWeakObjectPtr<AJmcScreen>(this)](const FText& Text, ETextCommit::Type How) {
				if (!Weak.IsValid()) return;
				if (How == ETextCommit::OnEnter) Weak->SubmittedName = Text.ToString().TrimStartAndEnd();
				else if (!Weak->SubmittedName.IsSet()) Weak->bCancelName = true;
			})
		]
	];
	View.AddViewportWidgetContent(NameBox.ToSharedRef(), 11);
	FSlateApplication::Get().SetKeyboardFocus(Field, EFocusCause::SetDirectly);
}

bool AJmcScreen::Controls(APlayerController& P) {
	UGameViewportClient* View = GetWorld()->GetGameViewport();
	if (!Hud || !View || Load < 1 || Shoot.Active()) return false;
	Desk& D = App->desk;
	const bool bWasOpen = bPanelOpen;
	if (NameBox) {
		if (bCancelName || SubmittedName.IsSet()) {
			if (!bCancelName) D.commit(Std(SubmittedName.GetValue()), *App);
			D.edit = -1;
			View->RemoveViewportWidgetContent(NameBox.ToSharedRef()); NameBox.Reset();
			FSlateApplication::Get().SetKeyboardFocus(Hud, EFocusCause::SetDirectly);
			bCancelName = false; SubmittedName.Reset();
		}
		return true;
	}
	if (bWasOpen) {
		if (Hud->Pending.IsSet()) {
			const auto B = Hud->Pending.GetValue(); Hud->Pending.Reset();
			D.activate(B.action, B.value, *App);
			if (D.edit >= 0) BeginRename(*View);
		}
	} else if (P.WasInputKeyJustPressed(EKeys::Tab)) D.show(Desk::Race, *App);
	else if (P.WasInputKeyJustPressed(EKeys::L)) D.show(D.page == Desk::Board ? Desk::Closed : Desk::Board, *App);
	else if (D.page == Desk::Board && P.WasInputKeyJustPressed(EKeys::Escape)) { D.show(Desk::Closed, *App); return true; }
	if (D.controls() != bWasOpen) {
		bPanelOpen = D.controls();
		Hud->SetVisibility(bPanelOpen ? EVisibility::Visible : EVisibility::HitTestInvisible);
		P.bShowMouseCursor = bPanelOpen;
		if (bPanelOpen) P.SetInputMode(FInputModeUIOnly().SetWidgetToFocus(Hud).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
		else P.SetInputMode(FInputModeGameOnly().SetConsumeCaptureMouseDown(false));
	}
	D.light = Bright;
	D.warmingUp = Settled < 60;
	return bWasOpen || bPanelOpen;
}
