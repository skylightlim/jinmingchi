#include "JmcScreen.h"
#include "Animation/AnimSequence.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "JmcAnim.h"
#include "JmcConvert.h"
#include "JmcGameMode.h"
#include "JmcHudWidget.h"
#include "JmcSocket.h"
#include "JmcSound.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "PipelineStateCache.h"
#include "TextureResource.h"
#include <algorithm>
#include <vector>

using namespace jmc;
using namespace JmcUe;

static TAutoConsoleVariable<float> CVarFlame(TEXT("jmc.Flame"), 1.f, TEXT("Every lantern flame, times."));
static TAutoConsoleVariable<float> CVarFoam(TEXT("jmc.Foam"), 4.f, TEXT("How soon foam turns white."));
static TAutoConsoleVariable<float> CVarFlag(TEXT("jmc.Flag"), 1.f, TEXT("How fast the team flags wave, times."));
static TAutoConsoleVariable<int32> CVarShadows(TEXT("jmc.Shadows"), 2, TEXT("So many lanterns, the ones nearest to what the camera looks at, cast shadows. 0: none."));
static TAutoConsoleVariable<int32> CVarFaces(TEXT("jmc.Faces"), 8, TEXT("So many faces, the nearest ones in the picture, blink, look about, strain and smile. 0: none."));
static TAutoConsoleVariable<float> CVarGleam(TEXT("jmc.Gleam"), 0.3f, TEXT("How strongly the moon gleams on smooth things. Makes the path on the water, but at 0.8 the red benches looked as if snow lay on them."));
static TAutoConsoleVariable<float> CVarSoft(TEXT("jmc.Soft"), 0.5f, TEXT("Size of the lanterns' shadow pictures. Smaller is softer and cheaper; 1 drew a hard bar along the nose."));
static TAutoConsoleVariable<float> CVarTouch(TEXT("jmc.Touch"), 0.f, TEXT("Length of the fine shadows where things touch, as a part of the picture. Off: even 0.004 draws dots like stubble on a woman's cheek."));
static TAutoConsoleVariable<float> CVarCity(TEXT("jmc.City"), 1.7f, TEXT("The towers of Kuala Lumpur round the lake, where the map has them (city/build.py, metahuman/jobs/city.py): their lights, times. 0: none."));
static TAutoConsoleVariable<float> CVarMoon(TEXT("jmc.Moon"), 1.f, TEXT("The moon that shines: its light, times; with it the sky M_MoonSky (metahuman/jobs/moon.py). 0: the sky and the faint light of 28 Dec. Its shadows: r.Shadow.CSM.MaxCascades 1 or 2."));
static TAutoConsoleVariable<float> CVarMist(TEXT("jmc.Mist"), 1.f, TEXT("Thin mist over the lake that glows round the lanterns, times. 0: none."));
static TAutoConsoleVariable<float> CVarSilk(TEXT("jmc.Silk"), 2.2f, TEXT("The lanterns glow only from inside, this many times as strong. 1: lit by the flame outside too."));
static TAutoConsoleVariable<float> CVarHeart(TEXT("jmc.Heart"), 1.6f, TEXT("The flame that shows through the lanterns' silk, times the silk's own glow. 0: even red silk, as until 29 Dec."));
static TAutoConsoleVariable<float> CVarStreaks(TEXT("jmc.Streaks"), 9.f, TEXT("How bright the lanterns are that the water mirrors: long red streaks, worked out in M_LakeLive. 0: the lamps themselves shine on the water, white blots."));
static TAutoConsoleVariable<float> CVarPoles(TEXT("jmc.Poles"), 1.f, TEXT("The posts are lit by their own two lanterns, times. 0: by the lamp inside the post, which paints it white."));
static TAutoConsoleVariable<float> CVarNight(TEXT("jmc.Night"), 1.f, TEXT("The colours of the night: shadows deeper and a little blue, so that the lanterns stand out warm; glow round what is bright; corners a little darker. Times; 0: as filmed until 29 Dec."));
static TAutoConsoleVariable<float> CVarBounce(TEXT("jmc.Bounce"), 1.f, TEXT("Light thrown back: by the water under the nearest lanterns, and from surface to surface in the picture. 0: none."));
static TAutoConsoleVariable<FString> CVarRobes(TEXT("jmc.Robes"), TEXT("8E1218/1E5054/D9B44A"), TEXT("Colours of the crews' robes: red, green and gold team, as on a screen in white light."));
static TAutoConsoleVariable<float> CVarWait(TEXT("jmc.Wait"), 1.6f, TEXT("The lantern flames while people join, times: the boats lie there to be looked at."));
static TAutoConsoleVariable<float> CVarWaitEv(TEXT("jmc.WaitEv"), 0.4f, TEXT("The whole picture brighter while people join, in stops."));
static TAutoConsoleVariable<int32> CVarDlss(TEXT("jmc.Dlss"), 0, TEXT("1: NVIDIA's DLSS, where its plugin and card are there. Switched on after the start, see Tick."));
static TAutoConsoleVariable<int32> CVarBank(TEXT("jmc.Bank"), 1, TEXT("0: no spectators on the bank (set before the start; to measure what they cost)."));

static TAutoConsoleVariable<int32> CVarBankMen(TEXT("jmc.BankMen"), 1, TEXT("Standing men by the lanterns. Set to 0 before launch to hide them."));

static constexpr double WINDOW_X = 256 * WaterField::CELL, WINDOW_Z = 128 * WaterField::CELL;      // the fine net (water/grid.py): 56 x 28 m
static FString DataDir() { return FPaths::ProjectContentDir() / TEXT("Data"); }
template <class T> static T* Load_(const std::string& Path) {
	if (Path.empty()) return nullptr;
	T* O = LoadObject<T>(nullptr, *Str(Path), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!O) { FJmcShoot::Missing().Add(Str(Path)); UE_LOG(LogTemp, Error, TEXT("[jmc] missing: %s"), *Str(Path)); }
	return O;
}
// [x, y, z, qx, qy, qz, qw], already in Unreal's own axes and centimetres
static FTransform At(const Json& J) { const std::vector<Json>& N = J.items(); return N.size() < 7 ? FTransform::Identity : FTransform(FQuat(N[3].num(), N[4].num(), N[5].num(), N[6].num()).GetNormalized(), FVector(N[0].num(), N[1].num(), N[2].num())); }

AJmcScreen::AJmcScreen() {
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Sound = CreateDefaultSubobject<UJmcSound>(TEXT("Sound"));
}

// ---------- the start ----------
void AJmcScreen::BeginPlay() {
	Super::BeginPlay();
	const TCHAR* Cmd = FCommandLine::Get();
	AppOptions O; FString S; float F = 0; int32 I = 0;
	if (FParse::Value(Cmd, TEXT("-room="), S)) O.room = Std(S);
	if (FParse::Value(Cmd, TEXT("-boats="), I)) O.boats = I == 3 ? 3 : 2;
	if (FParse::Value(Cmd, TEXT("-demo="), F)) O.demoIdle = F;
	if (FParse::Value(Cmd, TEXT("-b="), I)) O.broker = FMath::Clamp(I, 0, 3);
	if (FParse::Value(Cmd, TEXT("-broker="), S)) O.brokerUrl = Std(S);
	if (FParse::Value(Cmd, TEXT("-phone="), S)) O.phoneBase = Std(S);
	if (FParse::Value(Cmd, TEXT("-wifi="), S)) O.wifi = Std(S);
	O.realDrum = FParse::Value(Cmd, TEXT("-drum="), S) && S == TEXT("real"); if (FParse::Value(Cmd, TEXT("-ear="), F)) O.earLag = F;
	O.seed = uint32_t(FPlatformTime::Cycles()); O.people = 0; O.lake = true;          // the old game's crowd is not used
	bDebug = FParse::Param(Cmd, TEXT("jmcdebug"));

	App = MakeUnique<jmc::App>(O, Venue{}, [](const std::string& Url) { return std::make_unique<FJmcWire>(Str(Url)); }, [] { return FPlatformTime::Seconds(); });
	SetupControls(Cmd);
	Water = MakeUnique<WaterField>(); Fx = MakeUnique<Spray>(O.seed);
	if (FParse::Value(Cmd, TEXT("-shot="), S)) {
		I = 0; FParse::Value(Cmd, TEXT("-shotteam="), I);
		App->desk.lane = FMath::Clamp(I, 0, O.boats - 1);
		App->stage().drone().force(Std(S), App->desk.lane);
	}

	// recordings: 48 kHz, stereo, 16 bit, loose files
	static const TCHAR* Files[] = {TEXT("dagu-center-loud"), TEXT("dagu-center-soft"), TEXT("dagu-edge-loud"), TEXT("dagu-edge-soft"), TEXT("gong"), TEXT("crowd-roar"), TEXT("crowd-cheer"), TEXT("firecracker"), TEXT("fireworks"), TEXT("lake"), TEXT("chime")};
	for (int32 k = 0; k < UE_ARRAY_COUNT(Files); k++) {
		TArray<uint8> Raw;
		if (!FFileHelper::LoadFileToArray(Raw, *(DataDir() / TEXT("audio") / Files[k] + TEXT(".pcm")))) continue;
		std::vector<float> X(size_t(Raw.Num() / 2)); const int16* P = reinterpret_cast<const int16*>(Raw.GetData());
		for (size_t n = 0; n < X.size(); n++) X[n] = P[n] / 32768.f;
		App->mixer().setClip(jmc::Clip(k), std::move(X), 2, 48000);
	}
	F = 0.045f; FParse::Value(Cmd, TEXT("-latency="), F); App->mixer().setLatency(F);
	Sound->SetMixer(&App->mixer()); Sound->Start();

	FString Text; Json List;
	if (FFileHelper::LoadFileToString(Text, *(DataDir() / TEXT("cast.json")))) { const std::string U = Std(Text); if (!Json::parse(U.data(), U.size(), List)) UE_LOG(LogTemp, Error, TEXT("[jmc] cast.json is damaged")); } else UE_LOG(LogTemp, Error, TEXT("[jmc] no Content/Data/cast.json: run metahuman/jobs/stage.py"));
	BuildWorld(List); BuildTrack(List); BuildBoats(List); BuildBank(List);

	if (UGameViewportClient* View = GetWorld()->GetGameViewport()) {
		SAssignNew(Hud, SJmcHud); Hud->Panel = &App->desk;
		App->hud().measure = [H = Hud.Get()](const std::string& T, jmc::Font Fo) { return H->MeasureEm(T, Fo); };
		Hud->Source = [this](FVector2D Px) -> const std::vector<HudCmd>& { static const std::vector<std::string> None; return App->hud().draw(App->game(), App->stage(), int(App->net()), bDebug ? App->debugLines() : FPlatformTime::Seconds() < NoteUntil ? Note : None, Load, Px.X, Px.Y); };
		View->AddViewportWidgetContent(Hud.ToSharedRef(), 10);
	}
	if (AJmcCamera* C = Cast<AJmcCamera>(UGameplayStatics::GetPlayerCameraManager(this, 0))) C->View = &App->stage().drone().view();
	Shoot.Start(Cmd); PipelineStateCache::PrecachePSOsBoostToHighestPriority(true);
	if (!Shoot.Active()) GConfig->GetFloat(TEXT("JinMingChi"), TEXT("Bright"), Bright, GGameUserSettingsIni);
}

void AJmcScreen::EndPlay(const EEndPlayReason::Type Reason) {
	WaterJob.Wait(); Mic.Reset();
	if (Sound) { Sound->Stop(); Sound->SetMixer(nullptr); }
	if (AJmcCamera* C = Cast<AJmcCamera>(UGameplayStatics::GetPlayerCameraManager(this, 0))) C->View = nullptr;
	if (NameBox) if (UGameViewportClient* View = GetWorld()->GetGameViewport()) View->RemoveViewportWidgetContent(NameBox.ToSharedRef());
	if (Hud) { Hud->Panel = nullptr; Hud->Source = nullptr; if (UGameViewportClient* View = GetWorld()->GetGameViewport()) View->RemoveViewportWidgetContent(Hud.ToSharedRef()); }
	Super::EndPlay(Reason);
}

// ---------- every frame ----------
void AJmcScreen::Tick(float DeltaSeconds) {
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds(), Dt = FMath::Min(double(DeltaSeconds), 0.05);
	WaterJob.Wait(); UpdateWater();                                   // the water of the frame before
	const jmc::Phase Before = App->game().phase();
	Keys(); Pulse(Now, GetWorld()->DeltaRealTimeSeconds);
	App->frame(Now); SaveRecords();
	if (Before != App->game().phase() && App->desk.page == Desk::Board && App->game().phase() == Phase::Count) App->desk.show(Desk::Closed, *App);
	if (bDebug && Before != App->game().phase()) UE_LOG(LogTemp, Display, TEXT("[jmc] %s -> %s, winner=%d, lead=%.1f m"), *Str(phaseName(Before)), *Str(phaseName(App->game().phase())), App->game().winner(), App->stage().leadX());
	if (Load < 1) {                                                   // the first start on a machine builds thousands of pipelines: the board covers it, at most forty seconds
		const uint32 Left = PipelineStateCache::NumActivePrecacheRequests(); Queue = FMath::Max(Queue, Left); if (Opened == 0) Opened = Now;
		Load = FMath::Max(Load, FMath::Min(Load + Dt / 0.6, Left > 0 && Now - Opened < 40 ? 1 - double(Left) / (Queue + 1) : 1.0));
		if (Load >= 1) { PipelineStateCache::PrecachePSOsBoostToHighestPriority(false); UE_LOG(LogTemp, Display, TEXT("[jmc] ready after %.1f s, %u of %u pipelines still to do"), Now - Opened, Left, Queue); }
	}
	// DLSS only when the start is over: in its first frames the engine names 100 % as the upper limit of the sharpness, the plugin picks the mode without enlarging, and its complaint about the wrong size froze the finished program (30 Dec)
	if (Load >= 1 && ++Settled == 60 && CVarDlss.GetValueOnGameThread() != 0) Video(Desk::Dlss, 1);
	Fx->update(App->stage(), App->events(), nullptr, Water.Get(), Dt);
	UpdateBoats(Now, Dt); UpdateBank(Dt); UpdateTrack(Now); UpdateSpray(); UpdateLights(Now); UpdateFaces(Dt);
	if (Load >= 1) Shoot.Tick(*App, Now, DeltaSeconds);
	if (Shoot.Active() && Hud) Hud->SetVisibility(Shoot.Ui() ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
	WaterJob = UE::Tasks::Launch(UE_SOURCE_LOCATION, [this, Dt] { Water->update(App->stage(), Dt); });   // nobody changes Stage until the next frame waits for it
}

void AJmcScreen::Pulse(double Now, float Delta) {
	BeatFrames++; BeatWorst = FMath::Max(BeatWorst, Delta); if (BeatAt == 0) BeatAt = Now;
	if (Now - BeatAt < 60) return;
	int32 People = 0; for (const Player& P : App->game().players()) People += !P.bot;
	UE_LOG(LogTemp, Display, TEXT("[jmc] pulse: %.1f fps, slowest frame %.0f ms, %.2f GB of RAM, race %d, %s, %d phones"), BeatFrames / (Now - BeatAt), BeatWorst * 1000, double(FPlatformMemory::GetStats().UsedPhysical) / 1073741824, App->game().raceId(), *Str(phaseName(App->game().phase())), People);
	BeatAt = Now; BeatWorst = 0; BeatFrames = 0;
}

void AJmcScreen::Keys() {
	APlayerController* P = GetWorld()->GetFirstPlayerController(); if (!P) return;
	const double Now = FPlatformTime::Seconds(); Game& G = App->game();
	if (Controls(*P)) return;
	if (P->WasInputKeyJustPressed(EKeys::SpaceBar)) G.keyStart(Now);
	if (P->WasInputKeyJustPressed(EKeys::R)) G.keyReset(Now);
	if (P->WasInputKeyJustPressed(EKeys::Escape)) { Note = {"按住 Esc 两秒退出"}; NoteUntil = Now + 2; }      // held, so that nobody ends the race by accident
	if (P->GetInputKeyTimeDown(EKeys::Escape) > 2) FPlatformMisc::RequestExit(false, TEXT("Esc held"));
	if (P->WasInputKeyJustPressed(EKeys::M)) App->mixer().mute(!App->mixer().muted());
	if (P->WasInputKeyJustPressed(EKeys::D)) bDebug = !bDebug;
	const int32 Step = int32(P->WasInputKeyJustPressed(EKeys::Equals) || P->WasInputKeyJustPressed(EKeys::Add)) - int32(P->WasInputKeyJustPressed(EKeys::Hyphen) || P->WasInputKeyJustPressed(EKeys::Subtract));
	if (Step) {                                                       // brightness for a grey projector or a bright hall, kept on this machine
		Brightness(Step); Note = {"亮度 " + Std(FString::Printf(TEXT("%+.2f"), Bright)) + (Bright == 0 ? "（原样）" : "")}; NoteUntil = Now + 2;
	}
	if (P->WasInputKeyJustPressed(EKeys::F)) if (UGameUserSettings* U = GEngine->GetGameUserSettings()) { U->SetFullscreenMode(U->GetFullscreenMode() == EWindowMode::Windowed ? EWindowMode::WindowedFullscreen : EWindowMode::Windowed); U->ApplyResolutionSettings(false); }
	const FKey N[] = {EKeys::One, EKeys::Two, EKeys::Three};
	for (int32 i = 0; i < G.boats(); i++) if (P->WasInputKeyJustPressed(N[i])) G.keyRow(i, Now);
}

// ---------- putting things in place ----------
UStaticMeshComponent* AJmcScreen::Put(const FString& Path, USceneComponent* Parent, const FTransform& Where) {
	UStaticMesh* M = Load_<UStaticMesh>(Std(Path)); if (!M) return nullptr;
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetStaticMesh(M); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetupAttachment(Parent); C->SetRelativeTransform(Where); C->RegisterComponent();
	return C;
}

void AJmcScreen::BuildWorld(const Json& List) {
	// the map's lantern flames flicker; its exposure is the one the booth's brightness keys turn
	for (TActorIterator<AActor> It(GetWorld()); It; ++It) {
		if (It->ActorHasTag(TEXT("Flame"))) if (ULocalLightComponent* L = It->FindComponentByClass<ULocalLightComponent>()) Flames.Add({L, L->Intensity, FMath::Frac(float(It->GetActorLocation().X * 0.0137 + It->GetActorLocation().Y * 0.0291)) * 6.283f});
		if (UDirectionalLightComponent* L = It->FindComponentByClass<UDirectionalLightComponent>()) { MoonLight = L; OldMoon = L->GetComponentRotation(); OldMoonPower = L->Intensity; OldMoonColour = L->GetLightColor(); }
		if (UStaticMeshComponent* C = It->FindComponentByClass<UStaticMeshComponent>()) { UMaterialInterface* M = C->GetMaterial(0); if (M && M->GetName() == TEXT("M_NightSky")) { SkyBall = C; OldSky = M; } if (C->GetStaticMesh() && (C->GetStaticMesh()->GetName() == TEXT("lantern_body") || C->GetStaticMesh()->GetName() == TEXT("lantern_tassel"))) Silks.Add(C); if (C->GetStaticMesh() && C->GetStaticMesh()->GetName().StartsWith(TEXT("trackpost_"))) Poles.Add(C); }
		if (It->ActorHasTag(TEXT("Extra"))) if (UStaticMeshComponent* C = It->FindComponentByClass<UStaticMeshComponent>()) C->SetCastShadow(false);       // the flame stands in the middle of the post: the post would put everything in the dark
		if (const APostProcessVolume* V = Cast<APostProcessVolume>(*It)) if (V->Settings.bOverride_AutoExposureBias) Bias = V->Settings.AutoExposureBias;
	}
	Post = NewObject<UPostProcessComponent>(this);
	Post->SetupAttachment(RootComponent); Post->bUnbound = true; Post->Priority = 10; Post->Settings.bOverride_AutoExposureBias = true; Post->Settings.AutoExposureBias = Bias + Bright; Post->RegisterComponent();
	for (int32 i = 0; i < 4; i++) {
		UPointLightComponent* G = NewObject<UPointLightComponent>(this);
		G->IntensityUnits = ELightUnits::Candelas; G->SetIntensity(0); G->SetAttenuationRadius(9000); G->SetSourceRadius(12); G->SetCastShadows(false); G->SetVisibility(false); G->SetupAttachment(RootComponent); G->RegisterComponent(); Glares.Add(G);
	}
	// the water: a fine net round the boats that the waves lift, a flat plane for the rest; both read this picture of height and foam
	WaterTex = UTexture2D::CreateTransient(WaterField::NX, WaterField::NZ, PF_G32R32F);
	WaterTex->SRGB = false; WaterTex->Filter = TF_Nearest; WaterTex->NeverStream = true; WaterTex->AddressX = WaterTex->AddressY = TA_Clamp; WaterTex->UpdateResource();
	const Json& W = List["water"]; UMaterialInterface* M = Load_<UMaterialInterface>(W["material"].str());
	Near = Put(Str(W["near"].str()), RootComponent); Wide = Put(TEXT("/Engine/BasicShapes/Plane.Plane"), RootComponent, FTransform(FQuat::Identity, FVector(10000, 0, 0), FVector(420, 200, 1)));
	for (UStaticMeshComponent* C : {Near.Get(), Wide.Get()}) if (C) {
		C->SetCastShadow(false); if (!M) continue;
		UMaterialInstanceDynamic* D = UMaterialInstanceDynamic::Create(M, this); D->SetTextureParameterValue(TEXT("Field"), WaterTex); D->SetScalarParameterValue(TEXT("Foam"), CVarFoam.GetValueOnGameThread()); C->SetMaterial(0, D); WaterMids.Add(D);
		for (int32 b = 0; b < 3; b++) C->SetCustomPrimitiveDataFloat(6 + 6 * b, 1e6f);        // no boat there
	}
	const auto Many = [&](const char* Mat, int32 Floats) {
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
		C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"))); C->NumCustomDataFloats = Floats; C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(false); C->SetupAttachment(RootComponent); C->RegisterComponent();
		if (UMaterialInterface* X = Load_<UMaterialInterface>(List[Mat].str())) C->SetMaterial(0, X);
		return C;
	};
	Drops = Many("drop", 0); Sparks = Many("spark", 4);
}

void FJmcMan::Shade(bool b) {
	if (b == bShade || !Person) return;
	if (!bListed) {
		bListed = true; TInlineComponentArray<UPrimitiveComponent*> All(Person);
		for (UPrimitiveComponent* C : All) if (C->CastShadow) {          // the small hairs of the face throw none: a lantern's shadow picture is too coarse for them, it joined the two brows into one bar
			const FString N = C->GetName(); bool bFine = false; for (const TCHAR* K : {TEXT("Eyebrows"), TEXT("Eyelashes"), TEXT("Fuzz"), TEXT("Mustache"), TEXT("Beard")}) bFine |= N.Contains(K);
			if (bFine) C->SetCastShadow(false); else Casts.Add(C);
		}
		for (UStaticMeshComponent* C : {Robe.Get(), Hat.Get(), JoyRobe.Get()}) if (C && C->CastShadow) Casts.AddUnique(C);
		for (UStaticMeshComponent* C : Tools) if (C && C->CastShadow) Casts.AddUnique(C);
	}
	bShade = b; for (const TWeakObjectPtr<UPrimitiveComponent>& C : Casts) if (C.IsValid()) C->SetCastShadow(b);
}

void FJmcMan::Live(bool bLive) {
	if (!Head || !Body || bLive == (Face != nullptr)) return;
	if (!bLive) { Face = nullptr; Head->SetLeaderPoseComponent(Body, true); return; }
	Head->SetLeaderPoseComponent(nullptr); Head->SetAnimInstanceClass(UJmcFace::StaticClass()); Face = Cast<UJmcFace>(Head->GetAnimInstance());
	if (Face) Face->Body = Body; Head->AddTickPrerequisiteComponent(Body); Head->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
}
void FJmcMan::Show(bool bShow) {
	bSeen = bShow;
	if (Person) Person->SetActorHiddenInGame(!bShow);
	for (UStaticMeshComponent* C : {Robe.Get(), Hat.Get()}) if (C) C->SetVisibility(bShow);
	for (UStaticMeshComponent* C : Tools) if (C) C->SetVisibility(bShow);
}
// The joy and the stroke change places: robe, clip and way of the paddle at once
void FJmcMan::Swap() {
	::Swap(Robe, JoyRobe); ::Swap(Clip, JoyClip); ::Swap(Ways, JoyWays);
	if (Robe) Robe->SetVisibility(!JoyRobe || JoyRobe->IsVisible()); if (JoyRobe) JoyRobe->SetVisibility(false);
	Was = {0, 0, 0};
}
// True while the joy has the say: he ends his stroke at the catch, lifts the paddle, pumps it for as long as they have won, takes it down, goes back to what the core asks for
bool FJmcMan::Cheer(bool bWon, const FJmcBeat& Asked, double Dt, FJmcBeat& Out) {
	if (!JoyClip && Joy < 0) return false;
	const double All = JoyUp + JoyLoop + JoyDown;
	if (Joy < 0) {
		if (bWon && Back <= 0) {
			if (bSoft) {
				if (Finish < 0) { Finish = Was.A; Fade = 0; }
				Fade += Dt / 0.40; if (Fade < 1) { Out = {float(Finish), float(Catch), float(Fade * Fade * (3 - 2 * Fade))}; return true; }
				Finish = -1; Joy = 0; Hold = Late; bEnding = false; Swap(); Out = {0, 0, 0}; return true;
			}
			if (Finish < 0) { const bool bB = Asked.Mix > 0.5f; Finish = FMath::Frac(double(bB ? Asked.B : Asked.A)); Rest = bB ? Asked.A : Asked.B; Fade = bB ? 1 - Asked.Mix : Asked.Mix; }
			Fade = FMath::Max(0.0, Fade - Dt / 0.5);          // what he was still doing besides runs out
			const double Left = FMath::Frac(Catch - Finish); const double Step = FMath::Min(Dt, 0.1) * 1.35;
			if (Left > Step && Left < 0.999) { Finish = FMath::Frac(Finish + Step); Out = {float(Finish), float(Rest), float(Fade)}; return true; }
			Finish = -1; Joy = 0; Hold = Late; bEnding = false; Swap(); Out = {0, 0, 0}; return true;
		}
		Finish = -1;
		if (Back > 0) { Back = FMath::Max(0.0, Back - Dt / 0.7); const double S = Back * Back * (3 - 2 * Back); Out = {Asked.Mix > 0.5f ? Asked.B : Asked.A, float(Catch), float(S)}; return true; }
		return false;
	}
	if (Hold > 0) { Hold -= Dt; Out = {0, 0, 0}; return true; }
	const double Before = Joy * JoyFps; Joy += FMath::Min(Dt, 0.1) * Tempo; double P = Joy * JoyFps;
	if (P >= JoyUp && !bEnding) {
		const double Turn = FMath::FloorToDouble((P - JoyUp) / JoyLoop), Turned = FMath::FloorToDouble(FMath::Max(0.0, Before - JoyUp) / JoyLoop);
		if (!bWon && Turn > Turned) { bEnding = true; Joy = (JoyUp + JoyLoop + FMath::Fmod(P - JoyUp, JoyLoop)) / JoyFps; P = Joy * JoyFps; }
		else P = JoyUp + FMath::Fmod(P - JoyUp, JoyLoop);
	}
	if (P >= All) { Joy = -1; Back = 1; Swap(); Was = {float(Catch), 0, 0}; Out = {float(Catch), 0, 0}; return true; }
	Out = {float(P / All), 0, 0}; return true;
}
// Body, robe and tools all from the same two moments of the loop, so nothing comes apart
void FJmcMan::Pose(const FJmcBeat& B) {
	if (Robe) { const float V[] = {B.A, Was.A, B.B, B.Mix, Was.B, Was.Mix}; for (int32 i = 0; i < 6; i++) Robe->SetCustomPrimitiveDataFloat(i, V[i]); }
	if (Anim && Clip) {
		const float Long = Clip->GetPlayLength(); Anim->Layers.Reset();
		const auto Add = [&](float T, float W) { if (W > 0.001f) { FJmcLayer L; L.Clip = Clip; L.Time = FMath::Clamp(T * Long, 0.f, Long - 1e-4f); L.Weight = W; Anim->Layers.Add(L); } };
		Add(B.A, 1 - B.Mix); Add(B.B, B.Mix);
	}
	for (int32 i = 0; i < Tools.Num(); i++) if (Tools[i] && Ways[i].Num()) {
		const TArray<FTransform>& W = Ways[i]; const int32 N = W.Num();
		const auto In = [&](float T) { const float F = FMath::Frac(T) * N; const int32 K = int32(F) % N; FTransform X; X.Blend(W[K], W[(K + 1) % N], F - int32(F)); return X; };
		FTransform X; X.Blend(In(B.A), In(B.B), B.Mix); Tools[i]->SetRelativeTransform(X * Place);
	}
	Was = B;
}

// Epic's assembled person at Q.Place under Parent, with our cut-down body, moved by our clips. Null when the person is not there
USkeletalMeshComponent* AJmcScreen::Wake(FJmcMan& Q, const std::string& Kind, const std::string& Dressed, USceneComponent* Parent) {
	UClass* Class = Load_<UClass>(Kind); USkeletalMesh* Own = Load_<USkeletalMesh>(Dressed);
	if (Class) Q.Person = GetWorld()->SpawnActor<AActor>(Class, FTransform::Identity);
	if (!Q.Person) return nullptr;
	Q.Person->AttachToComponent(Parent, FAttachmentTransformRules::KeepRelativeTransform); Q.Person->SetActorRelativeTransform(Q.Place);
	TInlineComponentArray<UPrimitiveComponent*> Pieces(Q.Person); for (UPrimitiveComponent* C : Pieces) C->bForceMipStreaming = true;      // full skin pictures from the start: late ones look like wax
	USkeletalMeshComponent* Head = nullptr; TInlineComponentArray<USkeletalMeshComponent*> All(Q.Person);
	for (USkeletalMeshComponent* C : All) { const FString N = C->GetName(); if (N.StartsWith(TEXT("Body"))) Q.Body = C; else if (N.StartsWith(TEXT("Face"))) Head = C; }
	if (!Q.Body) return nullptr;
	TArray<UMaterialInterface*> Skin; for (int32 m = 0; m < Q.Body->GetNumMaterials(); m++) Skin.Add(Q.Body->GetMaterial(m));
	if (Own) { Q.Body->SetSkeletalMeshAsset(Own); for (int32 m = 0; m < Skin.Num() && m < Q.Body->GetNumMaterials(); m++) Q.Body->SetMaterial(m, Skin[m]); }
	Q.Body->SetAnimInstanceClass(UJmcAnim::StaticClass()); Q.Anim = Cast<UJmcAnim>(Q.Body->GetAnimInstance());
	Q.Body->AddTickPrerequisiteActor(this); if (Head) Head->SetLeaderPoseComponent(Q.Body, true);
	Q.Head = Head; static int32 Count = 0; Q.Life = jmc::Face(1 + Count++);
	return Q.Body;
}

// A material instance per garment leaves the crew and the shared mesh untouched.
static int32 DyeRobe(UStaticMeshComponent* R, const FString& Colour, bool bPlain) {
	int32 Slots = 0;
	for (int32 m = 0; R && m < R->GetNumMaterials(); m++) {
		UMaterialInterface* X = R->GetMaterial(m); UMaterialInstanceDynamic* D = Cast<UMaterialInstanceDynamic>(X); const FString Name = (D && D->Parent ? D->Parent.Get() : X) ? (D && D->Parent ? D->Parent->GetName() : X->GetName()) : FString();
		const bool bThread = Name.Contains(TEXT("thread_red")); if (!bThread && !Name.Contains(TEXT("robe_red"))) continue;
		UMaterialInterface* Old = D ? D->Parent.Get() : X; FLinearColor Tint, Gain; if (!Old->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("Tint")), Tint) || !Old->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("Gain")), Gain) || Tint.R < 1e-4f) continue;
		if (!D) D = R->CreateDynamicMaterialInstance(m, X); if (!D) continue;
		const FLinearColor New = FLinearColor(FColor::FromHex(Colour)) * (bThread ? 0.75f : 1.f), Lit = New * (Gain.R / Tint.R);
		D->SetVectorParameterValue(TEXT("Tint"), FLinearColor(New.R, New.G, New.B)); D->SetVectorParameterValue(TEXT("Gain"), FLinearColor(Lit.R, Lit.G, Lit.B)); if (bPlain) D->SetScalarParameterValue(TEXT("Gold"), 0);
		Slots++;
	}
	return Slots;
}

// A standing spectator uses the complete standing motion and matching cloth,
// without the oar. Both loops meet at the same pose, including the boots.
static void StandingClothes(FJmcMan& Q, const Onlooker& O) {
	static constexpr const TCHAR* Dyes[] = {TEXT("495F86"), TEXT("985334"), TEXT("637950"), TEXT("6C4A69"), TEXT("397373"), TEXT("B28348")};
	for (UStaticMeshComponent* R : {Q.Robe.Get(), Q.JoyRobe.Get()}) if (R) {
		R->bAffectDistanceFieldLighting = false;
		DyeRobe(R, Dyes[O.coat % UE_ARRAY_COUNT(Dyes)], true);
	}
}

// The crowd on the bank: Core/JmcBank says who stands where, cast.json which models, clip and coats there are
void AJmcScreen::BuildBank(const Json& List) {
	const Json& W = List["women"]; const std::vector<Json>& Kinds = W["kinds"].items(); const std::vector<Json>& Bodies = W["bodies"].items(); if (Kinds.empty() || Bodies.size() != Kinds.size() || !CVarBank.GetValueOnGameThread()) return;
	App->bank().recorded(W["frames"].num(jmc::Bank::LAST));
	const auto& Seats = List["men"].items();
	const bool bMen = CVarBankMen.GetValueOnGameThread() && Seats.size() >= size_t(cfg::SEATS + 2);
	int32 Men = 0, Ladies = 0;
	for (const Onlooker& O : App->bank().people()) {
		FJmcMan& Q = Spectators.AddDefaulted_GetRef(); Q.Place = FTransform(Yaw(O.yaw), Pos(O.at), FVector(O.size));
		if (O.man) {
			if (!bMen) continue;
			const Json& S = Seats[cfg::SEATS + 1];
			const auto& Face = Seats[size_t(O.kind)]["person"].str();
			// Both baked clips have their lowest sole 2.91 cm below the root.
			Q.Place.AddToTranslation(FVector(0, 0, 2.91 * O.size));
			if (USkeletalMeshComponent* Body = Wake(Q, List["people"][Face.c_str()].str(), S["body"].str(), RootComponent)) {
				Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
				Q.Hat = Put(Str(S["hat"].str()), RootComponent, Q.Place);
				if (Q.Hat) { Q.Hat->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform, TEXT("head")); Q.Hat->SetRelativeTransform(At(S["hatoff"])); }
			}
			Q.Robe = Put(Str(S["robe"].str()), RootComponent, Q.Place);
			Q.Clip = Load_<UAnimSequence>(S["clip"].str());
			const Json& J = S["joy"];
			if (J["loop"].num() > 0 && J["fps"].num() > 0) {
				Q.JoyRobe = Put(Str(J["robe"].str()), RootComponent, Q.Place);
				if (Q.JoyRobe) { Q.JoyRobe->SetVisibility(false); Q.JoyClip = Load_<UAnimSequence>(J["clip"].str()); }
				Q.JoyUp = J["up"].num(); Q.JoyLoop = J["loop"].num(); Q.JoyDown = J["down"].num(); Q.JoyFps = J["fps"].num();
				Q.Catch = J["catch"].num(); Q.bSoft = true; Q.Tempo = 0.85 + 0.3 * O.seed; Q.Late = 0.35 * O.seed;
			}
			StandingClothes(Q, O); Men++; continue;
		}
		Ladies++; Q.Robe = Put(Str(W["robe"].str()), RootComponent, Q.Place); Q.Clip = Load_<UAnimSequence>(W["clip"].str());
		if (Q.Robe) {
			Q.Robe->bAffectDistanceFieldLighting = false;
			if (const std::vector<Json>& Coats = W["coats"].items(); !Coats.empty()) for (const Json& C : Coats[size_t(O.coat) % Coats.size()].items()) if (UMaterialInterface* M = Load_<UMaterialInterface>(C["material"].str())) Q.Robe->SetMaterialByName(FName(*Str(C["slot"].str())), M);
		}
		if (USkeletalMeshComponent* Body = Wake(Q, Kinds[size_t(O.kind) % Kinds.size()].str(), Bodies[size_t(O.kind) % Bodies.size()].str(), RootComponent)) Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;          // moved only when seen, some groups never woke: arms and eyes in the rest pose
	}
	UE_LOG(LogTemp, Display, TEXT("[jmc] %d men and %d women on the bank"), Men, Ladies);
}
void AJmcScreen::UpdateBank(double Dt) {
	const std::vector<Onlooker>& P = App->bank().people();
	for (int32 i = 0; i < Spectators.Num() && size_t(i) < P.size(); i++) {
		const Onlooker& O = P[size_t(i)]; FJmcMan& Q = Spectators[i];
		if (Q.Anim) {                                                  // the head turns, a little of it in the neck: the coat's collar does not follow
			Q.Anim->Twists.Reset();
			for (const auto& [Bone, Part] : {std::pair{TEXT("neck_01"), 0.12}, std::pair{TEXT("neck_02"), 0.23}, std::pair{TEXT("head"), 0.65}}) {
				FJmcTwist T; T.Bone = T.Pivot = FName(Bone); T.Turn = Yaw(O.look * Part);
				if (O.nod > 0.0001) T.Turn = FQuat(Yaw(O.look).RotateVector(FVector::ForwardVector), -O.nod * Part) * T.Turn;
				Q.Anim->Twists.Add(T);
			}
		}
		if (O.man) {
			if (!Q.Body) continue;
			const FJmcBeat Idle{float(O.breath), 0, 0};
			FJmcBeat Now = Idle;
			Q.Cheer(O.joy, Idle, Dt, Now);
			Q.Pose(Now);
		} else Q.Pose({float(O.watch), float(O.other), float(O.share)});
	}
}

void AJmcScreen::BuildBoats(const Json& List) {
	const std::vector<Json>& Fleet = List["faces"].items(); const std::vector<Json>& Seats = List["men"].items();
	for (int32 i = 0; i < App->stage().boats(); i++) {
		FJmcBoat& B = Boats.AddDefaulted_GetRef();
		B.Root = NewObject<USceneComponent>(this); B.Root->SetupAttachment(RootComponent); B.Root->RegisterComponent();
		for (const Json& P : List["boat"].items()) {
			UStaticMeshComponent* C = Put(Str(P["mesh"].str()), B.Root, At(P["at"])); if (!C || P["bends"].str().empty()) continue;
			if (UMaterialInterface* M = Load_<UMaterialInterface>(P["bends"].str())) for (int32 m = 0; m < C->GetNumMaterials(); m++) C->SetMaterial(m, M);
			B.Head.Add(C);
		}
		for (const Json& P : List["breath"].items()) if (UStaticMeshComponent* C = Put(Str(P.str()), B.Root)) { C->SetCastShadow(false); C->SetVisibility(false); B.Breath.Add(C); }
		B.Flag = Put(Str(List["flag"]["mesh"].str()), B.Root);
		if (const std::vector<Json>& Skins = List["flag"]["skins"].items(); B.Flag && size_t(i) < Skins.size()) if (UMaterialInterface* M = Load_<UMaterialInterface>(Skins[size_t(i)].str())) B.Flag->SetMaterial(0, M);
		for (size_t k = 0; k < Seats.size(); k++) {
			const Json& S = Seats[k]; FJmcMan& Q = B.Men.AddDefaulted_GetRef(); Q.Place = At(S["place"]);
			Q.Robe = Put(Str(S["robe"].str()), B.Root, Q.Place); if (Q.Robe) Q.Robe->bAffectDistanceFieldLighting = false;
			Q.Clip = Load_<UAnimSequence>(S["clip"].str());
			if (const Json& J = S["joy"]; !J["robe"].str().empty()) {
				Q.JoyRobe = Put(Str(J["robe"].str()), B.Root, Q.Place); if (Q.JoyRobe) { Q.JoyRobe->bAffectDistanceFieldLighting = false; Q.JoyRobe->SetVisibility(false); }
				Q.JoyClip = Load_<UAnimSequence>(J["clip"].str()); Q.JoyUp = J["up"].num(); Q.JoyLoop = J["loop"].num(); Q.JoyDown = J["down"].num(); Q.JoyFps = J["fps"].num(); Q.Catch = J["catch"].num();
				Q.bSoft = k >= size_t(cfg::SEATS); const double Own = FMath::Frac(0.37 + 0.618 * double(k) + 0.29 * double(i)); Q.Tempo = 0.95 + 0.13 * Own; Q.Late = 0.30 * FMath::Frac(Own * 3.7);
				for (const Json& T : J["ways"].items()) { TArray<FTransform>& W = Q.JoyWays.AddDefaulted_GetRef(); for (const Json& F : T.items()) W.Add(At(F)); }
				if (!Q.JoyRobe || !Q.JoyClip || Q.JoyLoop < 1 || Q.JoyWays.Num() != int32(S["tools"].items().size())) Q.JoyClip = nullptr;
			}
			for (const Json& T : S["tools"].items()) {
				UStaticMeshComponent* C = Put(Str(T["mesh"].str()), B.Root); if (C && !T["material"].str().empty()) if (UMaterialInterface* M = Load_<UMaterialInterface>(T["material"].str())) C->SetMaterial(0, M);
				TArray<FTransform>& W = Q.Ways.AddDefaulted_GetRef(); for (const Json& F : T["way"].items()) W.Add(At(F)); Q.Tools.Add(C);
			}
			// Epic's man: his own face, skin and hair; under the robe only hands and neck, so no skin comes through
			const std::string Face = size_t(i) < Fleet.size() && k < Fleet[size_t(i)].items().size() ? Fleet[size_t(i)].items()[k].str() : S["person"].str();
			if (USkeletalMeshComponent* Body = Wake(Q, List["people"][Face.c_str()].str(), S["body"].str(), B.Root)) Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			Q.Hat = Put(Str(S["hat"].str()), B.Root, Q.Place); if (Q.Hat && Q.Body) { Q.Hat->AttachToComponent(Q.Body, FAttachmentTransformRules::KeepRelativeTransform, TEXT("head")); Q.Hat->SetRelativeTransform(At(S["hatoff"])); }
		}
	}
	App->hud().head = [this](int Team, int Seat) {
		const FJmcMan* R = Boats.IsValidIndex(Team) && Boats[Team].Men.IsValidIndex(Seat) ? &Boats[Team].Men[Seat] : nullptr;
		if (R && R->Body) return FromUe(R->Body->GetSocketLocation(TEXT("head")) + FVector(0, 0, 22));
		return App->stage().boat(Team).pos + V3{0, 1.2, 0};
	};
}

// What the core asks for (rest, ready, two strokes that cross over, joy) in the two moments the robe can show: the two that count most
static FJmcBeat Beat(const Rower& R, double Now, double Seed) {
	struct Part { double At, W; } P[] = {{FMath::Frac(R.time[int(Act::RowA)]), R.weight(Act::RowA)}, {FMath::Frac(R.time[int(Act::RowB)]), R.weight(Act::RowB)},
		{0.965 + 0.012 * FMath::Sin(Now * 1.3 + Seed), R.weight(Act::Ready)}, {0.70 + 0.018 * FMath::Sin(Now * 1.1 + Seed), R.weight(Act::Idle) + R.weight(Act::Win)}};
	int32 First = 0; for (int32 i = 1; i < 4; i++) if (P[i].W > P[First].W) First = i;
	int32 Next = First == 0 ? 1 : 0; for (int32 i = 0; i < 4; i++) if (i != First && P[i].W > P[Next].W) Next = i;
	if (First > Next) Swap(First, Next);                              // always the same order, or the robe's picture before would belong to the other one
	const double Sum = P[First].W + P[Next].W; return {float(P[First].At), float(P[Next].At), Sum > 1e-6 ? float(P[Next].W / Sum) : 0.f};
}

// ---------- the track: lantern posts between the lanes, the chimes behind the line ----------
void AJmcScreen::BuildTrack(const Json& List) {
	const Json& T = List["track"]; const double Hook = T["hook"].num(), Arm = T["arm"].num(), Low = -T["water"].num(); HookKnot = T["knot"].num();
	const auto Many = [&](const Json& Mesh, bool bShadow) {
		UInstancedStaticMeshComponent* C = NewObject<UInstancedStaticMeshComponent>(this);
		C->SetStaticMesh(Load_<UStaticMesh>(Mesh.str())); C->SetCollisionEnabled(ECollisionEnabled::NoCollision); C->SetCastShadow(bShadow); C->bUseGpuLodSelection = true; C->SetupAttachment(RootComponent); C->RegisterComponent(); return C;          // far lanterns simpler, each by itself (metahuman/jobs/lods.py)
	};
	TArray<FTransform> Feet, Lamps, Silk;
	for (const V3& B : course::buoys(App->stage().boats())) {
		const FVector P(B.x * 100, B.z * 100, Low); Feet.Emplace(P);
		for (const int32 Side : {1, -1}) { const FVector H = P + FVector(0, Side * Arm, Hook); Hooks.Add(H); Lamps.Emplace(H); Silk.Emplace(H + FVector(0, 0, HookKnot)); }
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);       // one flame for the two lanterns of a post
		L->IntensityUnits = ELightUnits::Candelas; L->SetIntensity(float(T["flame"].num())); L->SetLightColor(FLinearColor(1, 0.56f, 0.25f)); L->SetAttenuationRadius(1700); L->SetSourceRadius(24); L->SetSpecularScale(0.35f); L->SetCastShadows(false);
		L->SetupAttachment(RootComponent); L->SetRelativeLocation(P + FVector(0, 0, Hook + T["middle"].num())); L->RegisterComponent(); Flames.Add({L, L->Intensity, float(FMath::Frac(P.X * 0.0137 + P.Y * 0.0291) * 6.283)});
	}
	for (const Json& M : T["feet"].items()) { UInstancedStaticMeshComponent* C = Many(M, false); C->AddInstances(Feet, false, true); if (Str(M.str()).Contains(TEXT("trackpost_"))) Poles.Add(C); }          // no shadow: the flame stands inside the post
	Mirror = {float(Feet[0].GetLocation().X), 800.f, 1.f, float(Feet[0].GetLocation().Y), 1000.f, 1.f, float(Arm), float(Low + Hook + T["middle"].num()), float(T["flame"].num())};
	for (const FTransform& F : Feet) { const FVector P = F.GetLocation(); Mirror[2] = FMath::Max(Mirror[2], FMath::RoundToFloat((P.X - Mirror[0]) / 800) + 1); Mirror[5] = FMath::Max(Mirror[5], FMath::RoundToFloat((P.Y - Mirror[3]) / 1000) + 1); }          // the water works the lanterns' reflections out from this grid
	Lanterns = Many(T["lantern"], false); Lanterns->AddInstances(Lamps, false, true); Silks.Add(Lanterns); Tassels = Many(T["tassel"], false); Tassels->AddInstances(Silk, false, true); Silks.Add(Tassels);

	FString Text; Json S;
	if (FFileHelper::LoadFileToString(Text, *(DataDir() / TEXT("chime.json")))) { const std::string U = Std(Text); Json::parse(U.data(), U.size(), S); }
	for (const Json& F : S["frames"].items()) { TArray<FTransform>& A = Swing.AddDefaulted_GetRef(); for (const Json& P : F["parts"].items()) A.Add(At(P)); const std::vector<Json>& W = F["tassel"].items(); Tassel.Add(W.size() < 4 ? FVector4f(0, 0, 0, 0) : FVector4f(float(W[0].num()), float(W[1].num()), float(W[2].num()), float(W[3].num()))); }
	for (int32 i = 0; i < App->stage().boats(); i++) {
		FJmcChime& C = Chimes.AddDefaulted_GetRef(); const FVector H(course::POLE_X * 100, course::laneZ(App->stage().boats(), i) * 100, S["hook"].num() + course::BOAT_Y * 100);
		C.Hook = NewObject<USceneComponent>(this); C.Hook->SetupAttachment(RootComponent); C.Hook->SetRelativeLocation(H); C.Hook->RegisterComponent();
		for (const Json& M : S["meshes"].items()) C.Parts.Add(Put(Str(M.str()), C.Hook));
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);       // the bells' own light, from the side the camera looks from
		L->IntensityUnits = ELightUnits::Candelas; L->SetIntensity(float(T["flame"].num()) * 2.2f); L->SetLightColor(FLinearColor(1, 0.66f, 0.36f)); L->SetAttenuationRadius(1100); L->SetSourceRadius(30); L->SetSpecularScale(0.5f); L->SetCastShadows(false);
		L->SetupAttachment(RootComponent); L->SetRelativeLocation(H + FVector(230, 190, -190)); L->RegisterComponent(); Flames.Add({L, L->Intensity, float(i * 2.4)});
		for (const Json& M : S["post"].items()) Put(Str(M.str()), RootComponent, FTransform(FRotator(0, S["turn"].num(), 0), H - FVector(0, 0, S["hook"].num())));
	}
}

// the dragon's nod, degrees: a breath in, the blow, a slow way back (metahuman/jobs/finish.py). T: seconds since it arrived, below zero before
static void Nod(double T, double Now, double& Lift, double& Jaw) {
	const auto S = [](double A, double B, double X) { const double Q = FMath::Clamp((X - A) / (B - A), 0.0, 1.0); return Q * Q * (3 - 2 * Q); };
	Lift = FMath::Sin(Now * 1.7) * 0.7; Jaw = 1.2 * FMath::Sin(Now * 1.3); if (T < 0) return;
	const double Back = S(0.30, 0.95, T), Up = S(0.98, 1.32, T), Down = S(3.45, 5.95, T), Blow = Up * (1 - S(3.55, 4.25, T));
	Lift += -7.5 * Back * (1 - Up) + 18 * Up * (1 - Down) + Blow * (FMath::Sin(T * 31) * 0.22 + FMath::Sin(T * 19 + 1) * 0.3); Jaw = -9 * Back * (1 - Up) + 8 * Blow + Jaw * FMath::Max(1 - Back, Down);
}

void AJmcScreen::UpdateTrack(double Now) {
	const Stage& S = App->stage(); constexpr double Start = 1.05;
	for (const Event& E : App->events()) if (E.kind == Event::Kind::Capture && Chimes.IsValidIndex(E.team)) Chimes[E.team].Rang = Now;
	for (int32 i = 0; i < Chimes.Num(); i++) {
		FJmcChime& C = Chimes[i]; const double T = C.Rang < 0 ? -1 : Now - C.Rang, Long = Swing.Num() / 24.0, Air = Now * 0.9 + i * 2.1;
		C.Hook->SetRelativeRotation(FRotator(0.5 * FMath::Sin(Air), 0, 0.4 * FMath::Sin(Air * 1.31 + 1)));      // a little air all the time
		if (Swing.Num()) {
			const double F = T < 0 || T >= Long - 0.1 ? 0 : T * 24, U = F - int32(F); const int32 K = int32(F), N = FMath::Min(K + 1, Swing.Num() - 1);
			for (int32 k = 0; k < C.Parts.Num() && k < Swing[K].Num(); k++) if (C.Parts[k]) { FTransform X; X.Blend(Swing[K][k], Swing[N][k], U); C.Parts[k]->SetRelativeTransform(X); }
			if (C.Parts.Num() && C.Parts.Last()) { const FVector4f V = FMath::Lerp(Tassel[K], Tassel[N], float(U)); C.Parts.Last()->SetCustomPrimitiveDataVector4(0, FVector4(V.X, V.Y, FMath::Fmod(Now, 1000.0), V.W)); }
		}
		if (!Boats.IsValidIndex(i)) continue;
		double Lift, Jaw; Nod(T, Now + i * 3.7, Lift, Jaw); FJmcBoat& B = Boats[i];
		for (UStaticMeshComponent* H : B.Head) { H->SetCustomPrimitiveDataFloat(0, float(FMath::DegreesToRadians(Lift))); H->SetCustomPrimitiveDataFloat(1, float(FMath::DegreesToRadians(Jaw))); }
		const double A = FMath::DegreesToRadians(Lift), Mx = 608 + FMath::Cos(A) * 134 - FMath::Sin(A) * 25, Mz = 168 + FMath::Sin(A) * 134 + FMath::Cos(A) * 25; const bool bBlow = T > Start - 0.05 && T < Long;
		for (UStaticMeshComponent* H : B.Breath) {
			H->SetVisibility(bBlow); if (!bBlow) continue;
			const float V[] = {float(T - Start), float(Mx), float(Mz), float((course::POLE_X - S.boat(i).x) * 100), 520.f}; for (int32 k = 0; k < 5; k++) H->SetCustomPrimitiveDataFloat(k, V[k]);
		}
	}
	// every lantern of the track swings on its own hook, the tassel a little behind it (metahuman/jobs/track.py)
	if (!Lanterns || !Tassels || Hooks.Num() != Lanterns->GetInstanceCount()) return;
	TArray<FTransform> Body, Silk; Body.Reserve(Hooks.Num()); Silk.Reserve(Hooks.Num()); const double U = Now * 1.571;
	const auto Tilt = [](double A, double B) { const double Ca = FMath::Cos(A), Sa = FMath::Sin(A), Cb = FMath::Cos(B), Sb = FMath::Sin(B); return FMatrix(FVector(Ca, 0, -Sa), FVector(-Sa * Sb, Cb, -Ca * Sb), FVector(Sa * Cb, Sb, Ca * Cb), FVector::ZeroVector).ToQuat(); };
	for (int32 i = 0; i < Hooks.Num(); i++) {
		const double H = i * 2.399;
		const FQuat Q = Tilt(0.045 * FMath::Sin(2 * U + H) + 0.02 * FMath::Sin(3 * U + 2 * H) + 0.03, 0.035 * FMath::Sin(2 * U + 1.7 * H) + 0.015 * FMath::Sin(5 * U + H)), R = Tilt(0.075 * FMath::Sin(2 * U + H - 0.7) + 0.04 * FMath::Sin(3 * U + 2 * H - 0.9) + 0.05, 0.06 * FMath::Sin(2 * U + 1.7 * H - 0.7));
		Body.Emplace(Q, Hooks[i]); Silk.Emplace(R, Hooks[i] + Q.RotateVector(FVector(0, 0, HookKnot)));
	}
	// the flame inside the silk, and the tassels' threads: one value for all, the film gave each its own
	Lanterns->SetCustomPrimitiveDataFloat(0, CVarFlame.GetValueOnGameThread() * float(1 + 0.05 * FMath::Sin(Now * 7.1) + 0.035 * FMath::Sin(Now * 11.3) * FMath::Sin(Now * 3.1)));
	Tassels->SetCustomPrimitiveDataFloat(0, float(-0.10 - 0.08 * FMath::Sin(2 * U - 1.2))); Tassels->SetCustomPrimitiveDataFloat(1, float(0.06 * FMath::Sin(2 * U - 0.9)));
	Lanterns->BatchUpdateInstancesTransforms(0, Body, true, true, true); Tassels->BatchUpdateInstancesTransforms(0, Silk, true, true, true);
}

void AJmcScreen::UpdateBoats(double Now, double Dt) {
	const Stage& S = App->stage();
	for (int32 i = 0; i < S.boats(); i++) {
		const Boat& Q = S.boat(i); FJmcBoat& B = Boats[i];
		// six men who jump for joy rock their boat
		const bool bWon = S.phase() == Phase::Result && App->game().winner() == i; B.Glee += ((bWon ? 1 : 0) - B.Glee) * (1 - FMath::Exp(-Dt * (bWon ? 1.6 : 0.9))); const double G = B.Glee, U = 2 * PI * Now;
		B.Root->SetWorldLocationAndRotation(Pos(Q.pos) + FVector(0, 0, G * (0.9 * FMath::Sin(U * 1.9) + 0.6 * FMath::Sin(U * 0.83 + 1))), Rot(Q.rot) * FQuat(FVector(1, 0, 0), G * FMath::DegreesToRadians(1.25 * FMath::Sin(U * 0.71) + 0.6 * FMath::Sin(U * 1.27 + 2))));
		B.WindWas = B.Wind; B.Wind = FMath::Frac(B.Wind + Dt * CVarFlag.GetValueOnGameThread() * (0.22 + 0.035 * FMath::Abs(Q.v)));
		if (B.Flag) { B.Flag->SetCustomPrimitiveDataFloat(0, float(B.Wind)); B.Flag->SetCustomPrimitiveDataFloat(1, float(B.WindWas > B.Wind ? B.WindWas - 1 : B.WindWas)); B.Flag->SetCustomPrimitiveDataFloat(2, float(FMath::Clamp(FMath::Abs(Q.v) / 4, 0.0, 1.0))); }
		for (int32 k = 0; k < B.Men.Num(); k++) {
			FJmcMan& M = B.Men[k];
			if (k < cfg::SEATS) { const Rower& R = Q.rowers[k]; M.Show(R.vis > 0.02); if (R.vis > 0.02) { const FJmcBeat Asked = Beat(R, Now, i * 7 + k * 2.3); FJmcBeat Now_ = Asked; M.Cheer(R.weight(Act::Win) > 0.5, Asked, Dt, Now_); M.Pose(Now_); } }
			else { const bool bDrum = k == cfg::SEATS; const double T = bDrum ? Q.drummer.time[int(Act::Drum)] / 2 : Q.steer.time[int(Act::Steer)] / 4; const FJmcBeat Asked = {float(FMath::Frac(T)), 0, 0}; FJmcBeat Now_ = Asked; M.Cheer(bWon, Asked, Dt, Now_); M.Pose(Now_); }
		}
	}
}

// ---------- water, spray, light ----------
void AJmcScreen::UpdateWater() {
	if (!WaterTex || !Near || !Wide) return;
	constexpr int32 N = WaterField::NX * WaterField::NZ; FVector2f* Copy = static_cast<FVector2f*>(FMemory::Malloc(N * sizeof(FVector2f)));
	const std::vector<WaterField::Texel>& F = Water->field(); for (int32 i = 0; i < N; i++) Copy[i] = FVector2f(F[size_t(i)].h, F[size_t(i)].foam);
	FUpdateTextureRegion2D* Region = new FUpdateTextureRegion2D(0, 0, 0, 0, WaterField::NX, WaterField::NZ);
	WaterTex->UpdateTextureRegions(0, 1, Region, WaterField::NX * sizeof(FVector2f), sizeof(FVector2f), reinterpret_cast<uint8*>(Copy), [](uint8* Data, const FUpdateTextureRegion2D* R) { FMemory::Free(Data); delete R; });
	const Stage& S = App->stage(); double Mid = 0; for (int32 i = 0; i < S.boats(); i++) Mid += S.boat(i).x / S.boats();
	const double Cell = WaterField::CELL, X0 = Water->x0(), Z0 = WaterField::Z0, Wx = X0 + FMath::Clamp(FMath::RoundToDouble((Mid + 1 - WINDOW_X / 2 - X0) / Cell), 0.0, double(WaterField::NX - 256)) * Cell, Wz = Z0 + FMath::RoundToDouble((-WINDOW_Z / 2 - Z0) / Cell) * Cell;
	Near->SetWorldLocation(FVector(Wx * 100, Wz * 100, 0));
	std::vector<float> Own = {float(FMath::Fmod(FPlatformTime::Seconds(), 4096.0)), float(X0 * 100), float(Z0 * 100), float(Wx * 100), float(Wz * 100), 1.f};
	for (int32 i = 0; i < S.boats(); i++) {
		const Boat& B = S.boat(i); const V3 A = B.rot.rotate({1, 0, 0}), R = B.rot.rotate({0, 0, 1}); const double La = FMath::Max(1e-6, FMath::Sqrt(A.x * A.x + A.z * A.z)), Lr = FMath::Max(1e-6, FMath::Sqrt(R.x * R.x + R.z * R.z));
		for (const double V : {B.pos.x * 100, B.pos.z * 100, B.pos.y * 100, FMath::Atan2(A.z, A.x), A.y / La, R.y / Lr}) Own.push_back(float(V));
	}
	for (size_t i = 0; i < Own.size(); i++) { Near->SetCustomPrimitiveDataFloat(int32(i), Own[i]); Wide->SetCustomPrimitiveDataFloat(int32(i), i == 5 ? 0.f : Own[i]); }
}

static void Fill(UInstancedStaticMeshComponent* C, const TArray<FTransform>& T, const TArray<float>* Data) {
	if (!C) return;
	const int32 N = T.Num(), Had = C->GetInstanceCount();
	if (N < Had) { TArray<int32> Gone; for (int32 i = Had - 1; i >= N; i--) Gone.Add(i); C->RemoveInstances(Gone, true); }
	if (N > Had) C->AddInstances(TArray<FTransform>(T.GetData() + Had, N - Had), false, true);
	if (!N) return;
	if (Data) for (int32 i = 0; i < N; i++) C->SetCustomData(i, TArrayView<const float>(Data->GetData() + i * 4, 4), false);
	C->BatchUpdateInstancesTransforms(0, T, true, true, true);
}
void AJmcScreen::UpdateSpray() {
	TArray<FTransform> Wet, Hot; TArray<float> Tone; const CameraView& V = App->stage().drone().view(); const double Pixel = 2 * FMath::Tan(FMath::DegreesToRadians(V.fov) / 2) / 1080;       // how wide a pixel is, one metre away
	for (const Mote& M : Fx->motes()) {
		if (M.kind != Mote::Kind::Drop && M.kind != Mote::Kind::Spark) continue;
		const double Speed = M.vel.len(), OnePixel = Pixel * (V.pos - M.pos).len(), Full = double(M.size) * 1.1;
		const double Thin = FMath::Max(M.kind == Mote::Kind::Spark && M.trail > 0 ? FMath::Min(Full, 3 * OnePixel) : Full, 0.8 * OnePixel);       // a spark is a fine line of light also when it falls past the camera: at most 3 pixels wide, as it is 30 m away
		const FQuat Q = Speed > 0.01 ? FRotationMatrix::MakeFromX(Dir(M.vel)).ToQuat() : FQuat::Identity;
		if (M.kind == Mote::Kind::Drop) Wet.Emplace(Q, Pos(M.pos), FVector(Thin + Speed / 170, Thin, Thin));       // drawn out along its way, as a short exposure shows it
		else { Hot.Emplace(Q, Pos(M.pos), FVector(Thin + Speed * M.trail, Thin, Thin)); Tone.Append({M.r, M.g, M.b, M.alpha}); }
	}
	Fill(Drops, Wet, nullptr); Fill(Sparks, Hot, &Tone);
}

// Whose face lives: the nearest ones in front of the camera. What they feel: rowers strain in the pull, the winners smile, spectators smile and call to passing crews
void AJmcScreen::UpdateFaces(double Dt) {
	const Stage& S = App->stage(); const CameraView& V = S.drone().view(); const FVector Eye = Pos(V.pos), Ahead = Dir(V.forward()); TArray<TPair<double, FJmcMan*>> Order;
	const auto One = [&](FJmcMan& M, double Effort, double Smile, double Shout = 0) {
		M.Life.update(Dt, Effort, Smile, Shout); if (!M.Head) return;
		const FVector D = M.Head->Bounds.Origin - Eye; const double Far = D.Size(); const bool bNear = M.bSeen && FVector::DotProduct(D, Ahead) > 0.55 * Far && Far < 2200;
		if (bNear) Order.Emplace(Far * (M.Face ? 0.85 : 1), &M); else M.Live(false);
	};
	for (int32 i = 0; i < Boats.Num() && i < S.boats(); i++) for (int32 k = 0; k < Boats[i].Men.Num(); k++) {
		const Boat& Q = S.boat(i); FJmcMan& M = Boats[i].Men[k]; const bool bWon = S.phase() == Phase::Result && App->game().winner() == i; double E = 0;
		if (k < cfg::SEATS) { const Rower& R = Q.rowers[k]; const double Row = FMath::Max(R.weight(Act::RowA), R.weight(Act::RowB)), At_ = FMath::Frac((R.weight(Act::RowA) > R.weight(Act::RowB) ? R.time[int(Act::RowA)] : R.time[int(Act::RowB)]) - M.Catch); E = Row * (0.30 + 0.70 * (At_ < 0.42 ? FMath::Sin(At_ / 0.42 * PI) : 0)); }
		else if (S.phase() == Phase::Race) E = k == cfg::SEATS ? 0.40 : 0.18;
		One(M, E, bWon ? 1 : 0, bWon && M.Joy >= 0 ? 1 : 0);
	}
	const std::vector<Onlooker>& P = App->bank().people();
	for (int32 i = 0; i < Spectators.Num() && size_t(i) < P.size(); i++) {
		const Onlooker& O = P[size_t(i)];
		const bool bCalling = O.joy && (O.seller || (S.phase() != Phase::Lobby && O.seed > 0.52));
		One(Spectators[i], 0, O.joy ? 0.9 : 0.25 + 1.5 * O.nod, bCalling ? 0.65 : 0);
	}
	Order.Sort([](const TPair<double, FJmcMan*>& A, const TPair<double, FJmcMan*>& B) { return A.Key < B.Key; });
	const int32 Most = CVarFaces.GetValueOnGameThread(); for (int32 i = 0; i < Order.Num(); i++) { FJmcMan& M = *Order[i].Value; M.Live(i < Most); if (M.Face) M.Face->Mood = M.Life.now(); }
}

// Moon, mist, lantern silk, light thrown back: each reacts when its switch is turned, so that before and after can be photographed in one go
void AJmcScreen::UpdateNight() {
	if (const float K = CVarMoon.GetValueOnGameThread(); K != IsMoon && MoonLight) {
		IsMoon = K; const FVector M = FVector(-0.57, -0.77, 0.29).GetSafeNormal(), Disc = FVector(-0.57, -0.77, 0.178).GetSafeNormal();          // the moon stands behind the shops, 10 degrees up: over roofs and palms, still inside the picture of the race cameras; its light falls a little steeper, 17 degrees
		if (K > 0 && !NewSky) if (UMaterialInterface* X = Load_<UMaterialInterface>("/Game/Game/M_MoonSky.M_MoonSky")) NewSky = UMaterialInstanceDynamic::Create(X, this);
		if (NewSky) { NewSky->SetVectorParameterValue(TEXT("Moon"), FLinearColor(Disc)); NewSky->SetScalarParameterValue(TEXT("Bright"), FMath::Clamp(K, 0.5f, 1.5f)); }
		if (SkyBall) SkyBall->SetMaterial(0, K > 0 && NewSky ? static_cast<UMaterialInterface*>(NewSky) : OldSky.Get());
		MoonLight->SetWorldRotation(K > 0 ? (-M).Rotation() : OldMoon); MoonLight->SetIntensity(K > 0 ? 0.85f * K : OldMoonPower); MoonLight->SetLightColor(K > 0 ? FLinearColor(0.58f, 0.74f, 1.f) : OldMoonColour);
		MoonLight->ContactShadowLength = K > 0 ? 0.04f : 0.f; MoonLight->MarkRenderStateDirty(); MoonLight->SetDynamicShadowCascades(2); MoonLight->SetDynamicShadowDistanceMovableLight(4200);
	}
	if (MoonLight && !MoonLight->LightingChannels.bChannel2) { MoonLight->SetLightingChannels(true, false, true); for (UPointLightComponent* G : Glares) G->SetLightingChannels(true, false, true); }
	if (MoonLight) MoonLight->SetSpecularScale(IsMoon > 0 ? CVarGleam.GetValueOnGameThread() : 1.f);
	if (const float K = CVarCity.GetValueOnGameThread(); K != IsCity) {
		IsCity = K;
		if (!City) if (UStaticMesh* M = Load_<UStaticMesh>("/Game/City/City.City")) {
			City = NewObject<UStaticMeshComponent>(this); City->SetStaticMesh(M); City->SetupAttachment(RootComponent); City->SetCollisionEnabled(ECollisionEnabled::NoCollision); City->SetCastShadow(false); City->bAffectDynamicIndirectLighting = false; City->RegisterComponent(); City->SetWorldTransform(FTransform::Identity);
			CityLights = City->CreateDynamicMaterialInstance(0);
		}
		if (City) City->SetVisibility(K > 0);
		if (NewSky) NewSky->SetScalarParameterValue(TEXT("City"), K);
		if (CityLights) CityLights->SetScalarParameterValue(TEXT("Lights"), K);
	}
	if (const float K = CVarMist.GetValueOnGameThread(); K != IsMist) {
		IsMist = K;
		if (!Mist) {
			Mist = NewObject<UExponentialHeightFogComponent>(this); Mist->SetMobility(EComponentMobility::Movable); Mist->SetupAttachment(RootComponent);
			Mist->FogHeightFalloff = 1.6f; Mist->FogMaxOpacity = 0.55f; Mist->StartDistance = 300; Mist->FogCutoffDistance = 60000; Mist->FogInscatteringLuminance = FLinearColor(0.0035f, 0.0055f, 0.0095f);
			Mist->bEnableVolumetricFog = true; Mist->VolumetricFogScatteringDistribution = 0.35f; Mist->VolumetricFogAlbedo = FColor(235, 240, 255); Mist->VolumetricFogExtinctionScale = 1.6f; Mist->VolumetricFogDistance = 7000; Mist->RegisterComponent();
		}
		Mist->SetFogDensity(0.022f * K); Mist->SetVisibility(K > 0);
	}
	if (const float K = CVarSilk.GetValueOnGameThread(); K != IsSilk) {
		IsSilk = K;
		// the flame hangs on the post between two lanterns: from outside it painted one of them white and left the other in the dark. So silk, bands and fringe no longer take light from outside, they glow by themselves (M_TrackLantern, M_LanternGold, M_TrackSilk in metahuman/jobs/track.py)
		for (UPrimitiveComponent* C : Silks) if (C) C->SetLightingChannels(K == 1, K != 1, false);
		for (UPrimitiveComponent* C : Silks) if (C) for (int32 m = 0; m < C->GetNumMaterials(); m++) {
			UMaterialInterface* X = C->GetMaterial(m); float Power = 0; if (!X || !X->GetMaterial() || X->GetMaterial()->GetName() != TEXT("M_TrackLantern") || !X->GetMaterial()->GetScalarParameterValue(FHashedMaterialParameterInfo(TEXT("Power")), Power)) continue;
			UMaterialInstanceDynamic* D = Cast<UMaterialInstanceDynamic>(X); if (!D) D = C->CreateDynamicMaterialInstance(m, X); if (D) D->SetScalarParameterValue(TEXT("Power"), Power * K);
		}
	}
	if (const float K = CVarHeart.GetValueOnGameThread(); K != IsHeart) { IsHeart = K; for (UPrimitiveComponent* C : Silks) if (C) for (int32 m = 0; m < C->GetNumMaterials(); m++) if (UMaterialInstanceDynamic* D = Cast<UMaterialInstanceDynamic>(C->GetMaterial(m))) D->SetScalarParameterValue(TEXT("Heart"), K); }
	if (const float K = CVarNight.GetValueOnGameThread(); K != IsNight && Post) {
		IsNight = K; FPostProcessSettings& S = Post->Settings; const auto Mix = [K](double R, double G, double B, double W) { return FVector4(1 + (R - 1) * K, 1 + (G - 1) * K, 1 + (B - 1) * K, 1 + (W - 1) * K); };
		S.bOverride_ColorGainShadows = S.bOverride_ColorContrastShadows = S.bOverride_ColorSaturationShadows = S.bOverride_ColorCorrectionShadowsMax = S.bOverride_ColorContrast = S.bOverride_BloomIntensity = S.bOverride_VignetteIntensity = K > 0;
		S.ColorGainShadows = Mix(0.80, 0.97, 1.30, 0.92); S.ColorContrastShadows = Mix(1, 1, 1, 1.10); S.ColorSaturationShadows = Mix(1, 1, 1, 1.08); S.ColorCorrectionShadowsMax = 0.11f; S.ColorContrast = Mix(1, 1, 1, 1.05);
		S.BloomIntensity = 0.55f + 0.30f * K; S.VignetteIntensity = 0.28f * K; Post->MarkRenderStateDirty();
	}
	// water and posts take the moon and the fireworks, but not the lamps: the lamps stand for two lanterns each and are no lanterns to look at. What the lanterns do to them is in their materials
	const auto Own = [&](UPrimitiveComponent* C, bool b) { C->SetLightingChannels(!b, false, b); };
	if (const float K = CVarStreaks.GetValueOnGameThread(); K != IsStreaks && Near && Wide && WaterMids.Num() && Mirror.Num()) {
		IsStreaks = K; FLinearColor Q; const bool b = K > 0 && WaterMids[0]->GetVectorParameterValue(FHashedMaterialParameterInfo(TEXT("Lamp")), Q);
		Own(Near, b); Own(Wide, b);
		for (UMaterialInstanceDynamic* D : WaterMids) { D->SetVectorParameterValue(TEXT("Posts"), FLinearColor(Mirror[0], Mirror[1], Mirror[2])); D->SetVectorParameterValue(TEXT("Rows"), FLinearColor(Mirror[3], Mirror[4], b ? Mirror[5] : 0.f)); D->SetVectorParameterValue(TEXT("Lamp"), FLinearColor(Mirror[6], Mirror[7], 30.f, K)); D->SetScalarParameterValue(TEXT("Candela"), Mirror[8]); }
	}
	if (const float K = CVarPoles.GetValueOnGameThread(); K != IsPoles) {
		IsPoles = K;
		for (UPrimitiveComponent* C : Poles) if (C) {
			const bool bGilt = Cast<UStaticMeshComponent>(C)->GetStaticMesh()->GetName().EndsWith(TEXT("gilt")); TObjectPtr<UMaterialInstanceDynamic>& D = bGilt ? PoleGilt : PoleWood;
			if (!D) if (UMaterialInterface* X = Load_<UMaterialInterface>(bGilt ? "/Game/Track/M_PoleGilt.M_PoleGilt" : "/Game/Track/M_PoleWood.M_PoleWood")) D = UMaterialInstanceDynamic::Create(X, this);
			if (K > 0 && D) C->SetMaterial(0, D); else Cast<UStaticMeshComponent>(C)->EmptyOverrideMaterials(); Own(C, K > 0 && D);
		}
	}
	if (const float K = CVarBounce.GetValueOnGameThread(); K != IsBounce && Post) {
		IsBounce = K; FPostProcessSettings& S = Post->Settings; S.bOverride_DynamicGlobalIlluminationMethod = K > 0; S.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::ScreenSpace;
	}
}

// The crews' robes, one colour a team: the approved red robe with other dye. Its materials hold the dye twice, plain and times the brightness of the cloth's photo; that ratio stays
void AJmcScreen::Dye() {
	const FString Now = CVarRobes.GetValueOnGameThread(); if (Now == Dyed) return;
	Dyed = Now; TArray<FString> C; Now.ParseIntoArray(C, TEXT("/")); int32 Slots = 0;
	for (int32 i = 0; i < Boats.Num() && i < C.Num(); i++) for (FJmcMan& M : Boats[i].Men)
		for (UStaticMeshComponent* R : {M.Robe.Get(), M.JoyRobe.Get()}) Slots += DyeRobe(R, C[i], false);
	UE_LOG(LogTemp, Display, TEXT("[jmc] robes dyed %s: %d pieces"), *Now, Slots);
}

void AJmcScreen::UpdateLights(double Now) {
	const float To = App->game().phase() == Phase::Lobby ? 1.f : 0.f; Waiting += (To - Waiting) * float(1 - FMath::Exp(-1.4 * FMath::Clamp(Now - LitAt, 0.0, 0.1))); LitAt = Now;          // the change over takes about two seconds, while the camera flies to the start
	if (Post) Post->Settings.AutoExposureBias = Bias + Bright + Waiting * CVarWaitEv.GetValueOnGameThread();
	const float K = CVarFlame.GetValueOnGameThread() * FMath::Lerp(1.f, CVarWait.GetValueOnGameThread(), Waiting), T = float(FMath::Fmod(Now, 2048.0));
	for (const FJmcFlame& F : Flames) if (ULocalLightComponent* L = F.Light.Get()) L->SetIntensity(F.Power * K * (1 + 0.05f * FMath::Sin(T * 7.1f + F.Phase) + 0.045f * FMath::Sin(T * 11.3f + 2 * F.Phase) * FMath::Sin(T * 3.1f) + 0.035f * FMath::Sin(T * 23.7f + F.Phase)));
	// Shadows only from the lanterns nearest to what the camera looks at: each one is drawn six times over. One that has them already keeps them a little longer, so that they do not jump to and fro
	const CameraView& V = App->stage().drone().view(); const FVector At_ = Pos(V.pos + V.forward() * FMath::Clamp(V.focus, 2.0, 14.0)); TArray<TPair<double, ULocalLightComponent*>> Order;
	for (const FJmcFlame& F : Flames) if (ULocalLightComponent* L = F.Light.Get()) { const double D = FVector::Dist(L->GetComponentLocation(), At_) * (L->CastShadows ? 0.8 : 1); if (D < L->AttenuationRadius) Order.Emplace(D, L); else L->SetCastShadows(false); }
	Order.Sort([](const TPair<double, ULocalLightComponent*>& A, const TPair<double, ULocalLightComponent*>& B) { return A.Key < B.Key; });
	const int32 Most = FMath::Clamp(CVarShadows.GetValueOnGameThread(), 0, 12);
	for (int32 i = 0; i < Order.Num(); i++) { ULocalLightComponent* L = Order[i].Value; const bool b = i < Most; const float Fine = b ? CVarTouch.GetValueOnGameThread() : 0.f, Soft = CVarSoft.GetValueOnGameThread(); if (bool(L->CastShadows) != b || (b && (L->ContactShadowLength != Fine || L->ShadowResolutionScale != Soft))) { L->ContactShadowLength = Fine; L->ShadowResolutionScale = Soft; L->SetCastShadows(b); L->MarkRenderStateDirty(); } }
	// and only from people near that place: everyone else would be drawn six times per lantern for a shadow nobody sees
	if (Most > 0) {
		const auto Close = [&](FJmcMan& M) { if (M.Body) M.Shade(FVector::DistSquared(M.Body->Bounds.Origin, At_) < FMath::Square(M.bShade ? 1050.0 : 900.0)); };
		for (FJmcBoat& B : Boats) for (FJmcMan& M : B.Men) Close(M);
		for (FJmcMan& M : Spectators) Close(M);
	}
	// the same lanterns once more, mirrored in the water or in the road: they light hulls, faces and robes a little from below, and tremble with the waves
	const float Back = CVarBounce.GetValueOnGameThread(); int32 Used = 0;
	if (Back > 0) for (int32 i = 0; i < Order.Num() && Used < 4; i++) {
		const ULocalLightComponent* L = Order[i].Value; const float Floor = L->GetOwner() == this ? 0.f : 225.f;          // the water, or the road on the bank
		if (Used >= Bounce.Num()) { UPointLightComponent* N = NewObject<UPointLightComponent>(this); N->SetMobility(EComponentMobility::Movable); N->IntensityUnits = ELightUnits::Candelas; N->SetAttenuationRadius(1300); N->SetSourceRadius(60); N->SetSpecularScale(0); N->SetCastShadows(false); N->SetupAttachment(RootComponent); N->RegisterComponent(); Bounce.Add(N); }
		const FVector P = L->GetComponentLocation(); const float F = float(P.X * 0.01 + P.Y * 0.017); UPointLightComponent* N = Bounce[Used++]; N->SetVisibility(true); N->SetWorldLocation(FVector(P.X, P.Y, Floor - 0.6 * (P.Z - Floor))); N->SetLightColor(L->GetLightColor());
		N->SetIntensity(L->Intensity * 0.11f * Back * (1 + (Floor > 0 ? 0.f : 0.16f * FMath::Sin(T * 2.7f + F) + 0.12f * FMath::Sin(T * 4.3f + 1.7f * F))));
	}
	for (int32 i = Used; i < Bounce.Num(); i++) Bounce[i]->SetVisibility(false);
	UpdateNight(); Dye();
	for (UMaterialInstanceDynamic* D : WaterMids) D->SetScalarParameterValue(TEXT("Flame"), K);
	if (PoleWood) PoleWood->SetScalarParameterValue(TEXT("Flame"), K * IsPoles); if (PoleGilt) PoleGilt->SetScalarParameterValue(TEXT("Flame"), K * IsPoles);
	const std::vector<Glare>& G = Fx->glares();
	for (int32 i = 0; i < Glares.Num(); i++) { const bool b = i < int32(G.size()); Glares[i]->SetVisibility(b); if (!b) continue; const Glare& Q = G[G.size() - 1 - size_t(i)]; Glares[i]->SetWorldLocation(Pos(Q.pos)); Glares[i]->SetIntensity(Q.power); Glares[i]->SetLightColor(FLinearColor(Q.r, Q.g, Q.b)); }
}
