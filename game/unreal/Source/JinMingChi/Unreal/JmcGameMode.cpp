#include "JmcGameMode.h"
#include "Engine/World.h"
#include "EngineGlobals.h"
#include "HAL/IConsoleManager.h"
#include "JmcConvert.h"
#include "JmcScreen.h"
#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <windows.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

static TAutoConsoleVariable<float> CVarBlur(TEXT("jmc.Blur"), 1.6f, TEXT("How wide the lens opens when it looks at something near, times: a soft background in close-ups. Views that focus beyond 16 m stay sharp."));

AJmcGameMode::AJmcGameMode() { DefaultPawnClass = nullptr; HUDClass = nullptr; PlayerControllerClass = AJmcPlayer::StaticClass(); }
// Windows puts a program whose window is not in front on the slow cores (measured 28 Dec: the same picture took 6 or 32 ms). This asks it not to, for this program only
static void FullPace() {
#if PLATFORM_WINDOWS
	PROCESS_POWER_THROTTLING_STATE P = {}; P.Version = PROCESS_POWER_THROTTLING_CURRENT_VERSION; P.ControlMask = PROCESS_POWER_THROTTLING_EXECUTION_SPEED; P.StateMask = 0;
	const bool b = ::SetProcessInformation(::GetCurrentProcess(), ProcessPowerThrottling, &P, sizeof(P)) != 0;
	UE_LOG(LogTemp, Display, TEXT("[jmc] full pace %s"), b ? TEXT("on") : TEXT("refused"));
#endif
}
void AJmcGameMode::StartPlay() { FullPace(); GAreScreenMessagesEnabled = false;          // the engine's red warnings never stand in the picture; the shot report names what matters
	 Super::StartPlay(); GetWorld()->SpawnActor<AJmcScreen>(); }
AJmcPlayer::AJmcPlayer() { PlayerCameraManagerClass = AJmcCamera::StaticClass(); bShowMouseCursor = false; }

void AJmcCamera::UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) {
	Super::UpdateViewTarget(OutVT, DeltaTime);
	if (!View) return;
	const jmc::CameraView& V = *View;
	FMinimalViewInfo& P = OutVT.POV;
	P.Location = JmcUe::Pos(V.pos);
	P.Rotation = FRotationMatrix::MakeFromXZ(JmcUe::Dir(V.forward()), JmcUe::Dir(V.up())).Rotator();
	int32 W = 16, H = 9; if (GetOwningPlayerController()) GetOwningPlayerController()->GetViewportSize(W, H);
	const double Aspect = H > 0 ? double(W) / H : 16.0 / 9;
	P.FOV = float(FMath::RadiansToDegrees(2 * FMath::Atan(FMath::Tan(FMath::DegreesToRadians(V.fov) / 2) * Aspect)));   // 核心给的是竖直视角，引擎要水平的
	P.bConstrainAspectRatio = false; P.AspectRatio = float(Aspect);   // 引擎默认守住竖直视角，拿这个比例从水平换回竖直；不给就当 4:3，画面会广三分之一
	P.OffCenterProjectionOffset = FVector2D(1 - 2 * V.vx, 2 * V.vy - 1);
	P.PostProcessBlendWeight = 1;
	FPostProcessSettings& S = P.PostProcessSettings;
	S.bOverride_DepthOfFieldFocalDistance = true; S.DepthOfFieldFocalDistance = float(V.focus * 100);
	S.bOverride_DepthOfFieldFstop = true; S.DepthOfFieldFstop = float(V.fstop) / FMath::Lerp(FMath::Max(CVarBlur.GetValueOnGameThread(), 0.1f), 1.f, FMath::SmoothStep(7.f, 16.f, float(V.focus)));
	S.bOverride_DepthOfFieldSensorWidth = true; S.DepthOfFieldSensorWidth = 36;
	if (V.cut) SetGameCameraCutThisFrame();
}
