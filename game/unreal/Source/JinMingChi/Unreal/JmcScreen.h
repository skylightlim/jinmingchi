// The big screen: carries the numbers of the core App (Core/) into the picture, every frame. How the race goes, where the camera flies, what everyone does and how it sounds is decided in Core/; here things are only put in place.
// Everything that stands still (lake, banks, plants, stalls, lantern posts, light) is in the map /Game/Game/Lake. Everything that moves is named in Content/Data/cast.json; both are written by metahuman/jobs/stage.py from the approved models.
//
// Start options:
//   -room=ABCDE -boats=3 -demo=40        room, number of boats, seconds without people until a show race starts (0: never)
//   -b=0|1|2|3 -broker=ws://...          relay: 0 emqx, 1 hivemq, 2 cable, 3 the booth's own server (address in -broker, see Tools/booth)
//   -phone=https://.../row.html -wifi=name:password
//   -latency=0.05                        time from computed to heard (projector and Bluetooth speakers need more); turn it when drum and picture disagree
//   -drum=real -mic=headset -ear=0.015  a real drum beats, the microphone listens (see JmcMic.h, App::hear); -ear: seconds the sound card needs, raise it when everybody is told "late"
//   -shot=drum -shotteam=0 -jmcdebug     hold one camera, show debug text
//   -jmcshoot=start,go,drum:0            take a round of pictures, note the frame rate, quit (see JmcShoot.h)
#pragma once
#include "GameFramework/Actor.h"
#include "JmcApp.h"
#include "JmcMic.h"
#include "JmcMood.h"
#include "JmcShoot.h"
#include "JmcSpray.h"
#include "JmcWater.h"
#include "Tasks/Task.h"
#include "JmcScreen.generated.h"

class APostProcessVolume;
class SJmcHud;
class UAnimSequence;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UInstancedStaticMeshComponent;
class UJmcAnim;
class UJmcFace;
class UJmcSound;
class ULocalLightComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UPostProcessComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UTexture2D;

// A place in an approved movement loop: two moments of it (0..1) and how much of the second one. The robe can show no more than this
struct FJmcBeat { float A = 0, B = 0, Mix = 0; };

// One man of the crew: Epic's assembled person, our robe and hat, and what he holds
USTRUCT()
struct FJmcMan {
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<AActor> Person = nullptr;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Body = nullptr;
	UPROPERTY() TObjectPtr<UJmcAnim> Anim = nullptr;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Head = nullptr;
	UPROPERTY() TObjectPtr<UJmcFace> Face = nullptr;               // only while his face lives (UpdateFaces: the nearest ones)
	jmc::Face Life; double Effort = 0, Smile = 0; bool bSeen = true;
	TArray<TWeakObjectPtr<UPrimitiveComponent>> Casts; bool bShade = true, bListed = false;      // what of him throws a shadow; only near what the camera looks at (Shade)
	void Shade(bool b);
	UPROPERTY() TObjectPtr<UAnimSequence> Clip = nullptr;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Robe = nullptr;   // moved by its material: six numbers (custom primitive data)
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Hat = nullptr;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Tools;    // paddle; two sticks; steering oar
	TArray<TArray<FTransform>> Ways;                               // each tool in every frame of the loop, beside the man's own origin
	FTransform Place;                                              // his seat on the boat
	FJmcBeat Was;
	// The joy after the win, each man his own (clothes/cheers.py): a second robe, clip and way of the tools. It begins and ends in one picture of the stroke, there the two change places
	UPROPERTY() TObjectPtr<UStaticMeshComponent> JoyRobe = nullptr;
	UPROPERTY() TObjectPtr<UAnimSequence> JoyClip = nullptr;
	TArray<TArray<FTransform>> JoyWays;
	double JoyUp = 0, JoyLoop = 0, JoyDown = 0, JoyFps = 12, Catch = 0;   // lengths in pictures; where in the stroke (0..1) the catch is
	double Tempo = 1, Late = 0, Hold = 0; bool bSoft = false;    // his own pace; how long he holds still before he starts; drummer and steersman: led over into that picture instead of ending a stroke
	double Joy = -1, Finish = -1, Rest = 0, Fade = 0, Back = 0; bool bEnding = false;         // seconds into the joy (< 0: none); place while he ends his stroke first; share of the catch while he goes back to what the core asks for
	bool Cheer(bool bWon, const FJmcBeat& Asked, double Dt, FJmcBeat& Out);
	void Swap();
	void Show(bool bShow);
	void Live(bool bLive);
	void Pose(const FJmcBeat& Now);
};
USTRUCT()
struct FJmcBoat {
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<USceneComponent> Root = nullptr;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Flag = nullptr;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Head;     // the dragon's head and eyes: neck and jaw bend in their material
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Breath;   // mist and lines, moved by the graphics card
	UPROPERTY() TArray<FJmcMan> Men;                               // four rowers, drummer, steersman
	double Wind = 0, WindWas = 0;                                  // how far the flag's loop has gone
	double Glee = 0;                                               // 0..1: the crew cheers and rocks the boat
};
// The bronze chime behind the finish line of one lane: the recorded swing of the approved film, played from the moment the boat arrives
USTRUCT()
struct FJmcChime {
	GENERATED_BODY()
	UPROPERTY() TObjectPtr<USceneComponent> Hook = nullptr;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	double Rang = -1;                                              // when its dragon began to breathe in, in seconds of the clock
};
struct FJmcFlame { TWeakObjectPtr<ULocalLightComponent> Light; float Power = 0, Phase = 0; };

UCLASS()
class AJmcScreen : public AActor {
	GENERATED_BODY()
public:
	AJmcScreen();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void BuildWorld(const jmc::Json& List);
	USkeletalMeshComponent* Wake(FJmcMan& Q, const std::string& Kind, const std::string& Dressed, USceneComponent* Parent);
	void BuildBank(const jmc::Json& List);
	void UpdateBank(double Dt);
	void BuildBoats(const jmc::Json& List);
	void BuildTrack(const jmc::Json& List);
	void UpdateTrack(double Now);
	void Keys();
	void SetupControls(const TCHAR* Cmd);
	bool Controls(APlayerController& P);
	void BeginRename(UGameViewportClient& View);
	void SaveRecords();
	void Brightness(int32 Step);
	void Video(jmc::Desk::Action Action, int Value);
	void Pulse(double Now, float Delta);
	void UpdateBoats(double Now, double Dt);
	void UpdateWater();
	void UpdateSpray();
	void UpdateLights(double Now);
	void UpdateFaces(double Dt);
	void UpdateNight();
	void Dye();
	UStaticMeshComponent* Put(const FString& Path, USceneComponent* Parent, const FTransform& At = FTransform::Identity);

	TUniquePtr<jmc::App> App;
	TUniquePtr<FJmcMic> Mic;                                          // after App: it stops first
	TUniquePtr<jmc::WaterField> Water;
	TUniquePtr<jmc::Spray> Fx;
	UE::Tasks::FTask WaterJob;                                     // the water is computed on another thread and fetched at the start of the next frame
	TSharedPtr<SJmcHud> Hud;
	TSharedPtr<SWidget> NameBox;
	TOptional<FString> SubmittedName;
	bool bPanelOpen = false, bCancelName = false;
	uint32 SavedRevision = 0;
	TMap<FString, FString> OriginalDetail;
	double Load = 0, Opened = 0; uint32 Queue = 0, Settled = 0;    // opening board: how far, since when, how many pipelines in all; frames since it went away
	double BeatAt = 0; float BeatWorst = 0; int32 BeatFrames = 0;  // one line a minute in the log (Pulse)
	bool bDebug = false;
	std::vector<std::string> Note;                                 // a line in the corner for two seconds
	double NoteUntil = 0;
	FString Dyed; float Waiting = 1; double LitAt = 0;               // the robes' colours as they are now; how much of the waiting light is on
	float Bright = 0, Bias = 0;                                    // brightness turned with - and = at the booth; the map's own exposure
	FJmcShoot Shoot;
	// the night of 28 Dec, each part with a switch of its own (JmcScreen.cpp, UpdateNight)
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> MoonLight = nullptr;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> SkyBall = nullptr;
	UPROPERTY() TObjectPtr<UMaterialInterface> OldSky = nullptr;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> NewSky = nullptr;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Mist = nullptr;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> City = nullptr;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> CityLights = nullptr;
	UPROPERTY() TArray<TObjectPtr<UPrimitiveComponent>> Poles;      // every lantern post, on the track and on the bank: lit by their materials
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> WaterMids;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> PoleWood = nullptr;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> PoleGilt = nullptr;
	TArray<float> Mirror;      // the grid of lanterns the water mirrors: first x, gap, how many, first y, gap, how many, arm, height (cm), candela
	UPROPERTY() TArray<TObjectPtr<UPrimitiveComponent>> Silks;      // every lantern's body and fringe: they glow by themselves
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Bounce;    // the lanterns' light once more, thrown back up by the water
	FRotator OldMoon = FRotator::ZeroRotator; float OldMoonPower = 0, IsMoon = 0, IsCity = -1, IsMist = 0, IsSilk = 1, IsBounce = 0, IsHeart = -1, IsStreaks = -1, IsPoles = 0, IsNight = 0; FLinearColor OldMoonColour;
	TArray<FJmcFlame> Flames;                                      // lights of the map with the tag Flame

	UPROPERTY() TObjectPtr<UJmcSound> Sound;
	UPROPERTY() TArray<FJmcBoat> Boats;
	UPROPERTY() TArray<FJmcMan> Spectators;                             // on the south bank, one for every App::bank().people()
	UPROPERTY() TArray<FJmcChime> Chimes;
	TArray<TArray<FTransform>> Swing;                              // [picture][part], round the hook
	TArray<FVector4f> Tassel;                                      // [picture]: bend x, bend y, time, wind
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Lanterns;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Tassels;
	TArray<FVector> Hooks;                                         // where the lanterns of the track hang
	double HookKnot = 0;                                           // from hook to tassel
	UPROPERTY() TObjectPtr<UTexture2D> WaterTex;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Near;             // fine net round the boats, moved by the waves
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Wide;             // the flat rest of the lake
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Drops;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Sparks;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Glares;   // light of the fireworks
	UPROPERTY() TObjectPtr<UPostProcessComponent> Post;
};
