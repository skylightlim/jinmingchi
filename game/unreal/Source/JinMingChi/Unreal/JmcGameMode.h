#pragma once
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "JmcDrone.h"
#include "JmcGameMode.generated.h"

UCLASS()
class AJmcGameMode : public AGameModeBase {
	GENERATED_BODY()
public:
	AJmcGameMode();
	virtual void StartPlay() override;
};

// 镜头全听核心的无人机：位置、朝向、视角、看向点在画面哪儿、对焦、光圈
UCLASS()
class AJmcCamera : public APlayerCameraManager {
	GENERATED_BODY()
public:
	const jmc::CameraView* View = nullptr;

protected:
	virtual void UpdateViewTarget(FTViewTarget& OutVT, float DeltaTime) override;
};

UCLASS()
class AJmcPlayer : public APlayerController {
	GENERATED_BODY()
public:
	AJmcPlayer();
};
