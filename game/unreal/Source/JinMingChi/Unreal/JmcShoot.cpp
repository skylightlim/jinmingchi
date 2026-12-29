#include "JmcShoot.h"
#include "AssetCompilingManager.h"
#include "DynamicResolutionState.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMemory.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "InputKeyEventArgs.h"
#include "JmcApp.h"
#include "JmcConvert.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RHI.h"
#include "RHICommandList.h"
#include "RHIResources.h"
#include "RHIStats.h"
#include "RenderTimer.h"
#include "RenderingThread.h"
#include "UnrealClient.h"

#if WITH_EDITOR
#include <cstdio>
#include "Async/Async.h"
#include "Engine/GameEngine.h"
#include "FrameGrabber.h"
#include "HAL/FileManager.h"
#include "ImageCore.h"
#include "ImageUtils.h"
struct FJmcStamp : IFramePayload { double T; explicit FJmcStamp(double X) : T(X) {} };
struct FJmcFilm {                                                 // 引擎画好的每一帧（连同画面上的字）取回来，照钟点补成每秒 30 帧：画得快就丢，画得慢就重复一张
	// Linux: raw pictures into a pipe. A name that ends in .mjpeg (the 5060): one JPEG after the other, made beside the game; ffmpeg reads that as it is
	FFrameGrabber Grab; std::FILE* Raw = nullptr; TUniquePtr<FArchive> Small; double T0; int64 N = 0; struct FNext { TFuture<TArray64<uint8>> Made; int32 Times; }; TArray<FNext> Next;
	FJmcFilm(const TSharedRef<FSceneViewport>& V, const FString& To, double Now) : Grab(V, V->GetSize()), T0(Now) {
		static int32 K = 0; if (To.EndsWith(TEXT(".mjpeg"))) Small.Reset(IFileManager::Get().CreateFileWriter(*To.Replace(TEXT(".mjpeg"), *FString::Printf(TEXT("%d.mjpeg"), K++))));
#if PLATFORM_LINUX
		else Raw = std::fopen(TCHAR_TO_UTF8(*To), "wb");
#endif
		Grab.StartCapturingFrames();
	}
	~FJmcFilm() { Grab.StopCapturingFrames(); Grab.Shutdown(); Write(); Flush(true); if (Raw) std::fclose(Raw); }
	bool Ok() const { return Raw || Small; }
	void Write() {
		for (FCapturedFrameData& F : Grab.GetCapturedFrames()) {
			int32 Times = 0; for (; N < (F.GetPayload<FJmcStamp>()->T - T0) * 30; N++) Times++;
			if (Raw) for (int32 i = 0; i < Times; i++) std::fwrite(F.ColorBuffer.GetData(), sizeof(FColor), F.ColorBuffer.Num(), Raw);
			if (Small && Times) Next.Add({Async(EAsyncExecution::ThreadPool, [Dots = MoveTemp(F.ColorBuffer), S = F.BufferSize]() mutable { for (FColor& C : Dots) C.A = 255; TArray64<uint8> O; FImageUtils::CompressImage(O, TEXT("jpg"), FImageView(Dots.GetData(), S.X, S.Y), 90); return O; }), Times});
		}
		Flush(false);
	}
	void Flush(bool bAll) {
		int32 K = 0; for (; K < Next.Num() && (bAll || Next[K].Made.IsReady()); K++) { TArray64<uint8> O = Next[K].Made.Get(); for (int32 i = 0; i < Next[K].Times; i++) Small->Serialize(O.GetData(), O.Num()); }
		Next.RemoveAt(0, K);
	}
	void Tick(double Now) { Write(); Grab.CaptureThisFrame(MakeShared<FJmcStamp, ESPMode::ThreadSafe>(Now)); }
};
#endif

void FJmcShoot::Start(const TCHAR* Cmd) {
	FString List; if (!FParse::Value(Cmd, TEXT("-jmcshoot="), List, false)) return;      // false：逗号不算到头
	Out = FPaths::ProjectSavedDir() / TEXT("Shots"); FParse::Value(Cmd, TEXT("-jmcout="), Out); Out = FPaths::ConvertRelativePathToFull(Out);
	float S = 2.5f; FParse::Value(Cmd, TEXT("-jmcsettle="), S); Settle = S; bUi = FParse::Param(Cmd, TEXT("jmcui"));
	TArray<FString> Items; List.ParseIntoArray(Items, TEXT(","));
	for (const FString& Item : Items) {
		FStop& P = Stops.AddDefaulted_GetRef(); P.Name = Item.TrimStartAndEnd();
		if (P.Name.StartsWith(TEXT("!"))) { P.Set = P.Name.Mid(1).Replace(TEXT("="), TEXT(" ")); continue; }
		if (P.Name.IsNumeric()) { P.Wait = FCString::Atod(*P.Name); continue; }
		TArray<FString> N; P.Name.ParseIntoArray(N, TEXT("/"));
		if (N.Num() >= 6) { for (const FString& X : N) P.Cam.Add(FCString::Atod(*X)); P.Name = TEXT("cam"); continue; }
		FString Team; if (P.Name.Split(TEXT(":"), &P.Name, &Team)) { if (P.Name == TEXT("key")) P.Key = Team; else P.Team = Team == TEXT("won") ? -1 : FCString::Atoi(*Team); }
	}
}

void FJmcShoot::Begin(jmc::App& App, double Now) {
	Since = Now; Frames = 0; Sum = Worst = Gpu = Game = Draw = 0;
	const FStop& P = Stops[At]; jmc::Drone& D = App.stage().drone();
	if (P.Wait > 0) return;
	// also what is no variable: !ProfileGPU writes the picture's costs into the log
	if (!P.Set.IsEmpty()) { if (!IConsoleManager::Get().ProcessUserConsoleInput(*P.Set, *GLog, GWorld) && GEngine) GEngine->Exec(GWorld, *P.Set); Report += TEXT("-- ") + P.Set + TEXT("\n"); return; }
	if (P.Name == TEXT("ui")) { bUi = !bUi; return; }
	if (P.Name == TEXT("go")) { App.game().keyStart(Now, jmc::cfg::SEATS); return; }          // every seat taken: the heaviest race
	if (P.Name == TEXT("end") || P.Name == TEXT("near")) return;
	if (P.Name == TEXT("film")) {
#if WITH_EDITOR
		FString To; FParse::Value(FCommandLine::Get(), TEXT("-jmcfilm="), To); UGameEngine* E = Cast<UGameEngine>(GEngine);
		if (Film.IsValid()) { Report += FString::Printf(TEXT("-- film: %lld frames\n"), Film->N); Film.Reset(); }
		else if (E && E->SceneViewport.IsValid() && !To.IsEmpty()) { Film = MakeShared<FJmcFilm>(E->SceneViewport.ToSharedRef(), To, FPlatformTime::Seconds()); if (!Film->Ok()) Film.Reset(); }
#endif
		return;
	}
	if (!P.Key.IsEmpty()) {
		APlayerController* C = GEngine->GetFirstLocalPlayerController(GWorld); const FKey K(*P.Key); const bool bOk = C && K.IsValid();
		if (bOk) for (const EInputEvent E : {IE_Pressed, IE_Released}) C->InputKey(FInputKeyEventArgs::CreateSimulated(K, E, E == IE_Pressed ? 1.f : 0.f));
		Report += TEXT("-- key ") + P.Key + (bOk ? TEXT("\n") : TEXT(" : no such key or no player\n")); return;
	}
	if (P.Cam.Num() >= 6) D.fixed({P.Cam[0], P.Cam[1], P.Cam[2]}, {P.Cam[3], P.Cam[4], P.Cam[5]}, P.Cam.Num() > 7 && P.Cam[7] > 0, P.Cam.Num() > 6 ? P.Cam[6] : 38);
	else { D.release(); D.force(P.Name == TEXT("free") ? std::string() : JmcUe::Std(P.Name), P.Team < 0 ? FMath::Max(0, App.game().winner()) : P.Team); }
	D.cutNext();
}

// 没有窗口就没有"等屏幕"这一步：处理器会一路跑到显卡前头，攒下一百多帧没画，数出来的帧率是假的，隔一阵还要停两秒等显卡还债。这里自己等，最多领先两帧，和开着窗口玩一样
static void Pace() {
	ENQUEUE_RENDER_COMMAND(JmcPace)([](FRHICommandListImmediate& List) {
		static FGPUFenceRHIRef* Ring = new FGPUFenceRHIRef[2]; static int32 K = 0; FGPUFenceRHIRef& F = Ring[K++ % 2];      // 故意不删：程序退出时显卡那头先没了
		if (F.IsValid()) F->Wait(List, FRHIGPUMask::All());
		F = RHICreateGPUFence(TEXT("JmcPace")); List.WriteGPUFence(F);
	});
}

void FJmcShoot::Tick(jmc::App& App, double Now, double Dt) {
	if (bDone || Stops.IsEmpty()) return;
	static const bool bNoWindow = FParse::Param(FCommandLine::Get(), TEXT("RenderOffscreen")); if (bNoWindow) Pace();
	const double T = FPlatformTime::Seconds(); if (Started == 0) Started = T;
	if (Last > 0 && Shots > 0 && Last > Calm && T - Last > 0.1) { Stuck++; Stalls += FString::Printf(TEXT(" %.0fs:%.2f"), T - Started, T - Last); }      // Dt 被引擎截在 0.4 秒，这里自己量
	Last = T; Over = FMath::Max(Over, double(GDemotedLocalMemorySize) / 1048576);
#if WITH_EDITOR
	if (Film.IsValid()) Film->Tick(T);
#endif
	if (Rest > 0) { if (--Rest > 0) return; }                         // 刚按下快门：图要到这一帧画完才存
	else if (At >= 0) {
		const FStop& P = Stops[At]; const bool bPicture = P.Wait <= 0 && P.Set.IsEmpty() && P.Key.IsEmpty() && P.Name != TEXT("go") && P.Name != TEXT("ui") && P.Name != TEXT("film") && P.Name != TEXT("end") && P.Name != TEXT("near");
		if (P.Name == TEXT("near")) { if (App.game().phase() != jmc::Phase::Race && Now - Since < 60) return; App.game().nearFinish(P.Team); }
		if (P.Name == TEXT("end") && App.game().phase() != jmc::Phase::Result && Now - Since < 300) return;
		if (bPicture && FAssetCompilingManager::Get().GetNumRemainingAssets() > 0) { Since = Now; Frames = 0; Sum = Worst = Gpu = Game = Draw = 0; return; }      // 还在编着色器、贴图：等编完再从头数
		const double Need = P.Wait > 0 ? P.Wait : bPicture ? Settle : 0;
		if (bPicture && Now - Since > Settle * 0.4) {                 // 前面一小截刚切过来，不算进帧率
			Frames++; Sum += Dt; Worst = FMath::Max(Worst, Dt); Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()); Game += FPlatformTime::ToMilliseconds(GGameThreadTime); Draw += FPlatformTime::ToMilliseconds(GRenderThreadTime);
		}
		if (Now - Since < Need) return;
		if (bPicture && !Film.IsValid()) {
			const FString File = FString::Printf(TEXT("%02d_%s%d.png"), ++Shots, *P.Name, P.Team); const double N = FMath::Max(1, Frames);
			float Sharp = 1; if (GEngine) { FDynamicResolutionStateInfos I; GEngine->GetDynamicResolutionCurrentStateInfos(I); if (I.Status == EDynamicResolutionStatus::Enabled) Sharp = I.ResolutionFractionApproximations[GDynamicPrimaryResolutionFraction]; }      // short of time the game draws fewer points
			const FString Line = FString::Printf(TEXT("%-22s %6.1f fps  slowest %6.1f ms  gpu %6.1f  game %6.1f  draw %6.1f ms  sharpness %3.0f %%  %4.0f MB too much for the card"), *File, Sum > 0 ? Frames / Sum : 0, Worst * 1000, Gpu / N, Game / N, Draw / N, Sharp * 100, double(GDemotedLocalMemorySize) / 1048576);
			UE_LOG(LogTemp, Display, TEXT("[shoot] %s"), *Line); Report += Line + TEXT("\n");
			FScreenshotRequest::RequestScreenshot(Out / File, bUi, false); Rest = 3; Calm = T + 1.5; return;
		}
	}
	if (++At < Stops.Num()) Begin(App, Now); else Finish();
}

TSet<FString>& FJmcShoot::Missing() { static TSet<FString> Names; return Names; }

void FJmcShoot::Finish() {
	bDone = true; Film.Reset(); FTextureMemoryStats T; RHIGetTextureMemoryStats(T);
	Report += FString::Printf(TEXT("%s · streaming textures %.0f MB, other textures %.0f MB, pool %.0f MB · this program uses %.1f GB of RAM\n"), *GRHIAdapterName, double(T.StreamingMemorySize) / 1048576, double(T.NonStreamingMemorySize) / 1048576, double(T.TexturePoolSize) / 1048576, double(FPlatformMemory::GetStats().UsedPhysical) / 1073741824);
	Report += FString::Printf(TEXT("graphics card: %s\n"), Over > 0 ? *FString::Printf(TEXT("MEMORY FULL, up to %.0f MB had to move out"), Over) : TEXT("everything fits into its memory"));
	Report += FString::Printf(TEXT("stalls over 0.1 s in %.0f s: %d%s%s\n"), FPlatformTime::Seconds() - Started, Stuck, Stuck ? TEXT(" · when:how long") : TEXT(""), *Stalls);
	if (Missing().IsEmpty()) Report += TEXT("every model is there\n");
	else { TArray<FString> Gone = Missing().Array(); Gone.Sort(); Report += FString::Printf(TEXT("NOT IMPORTED, so empty in these pictures (%d): %s\n"), Gone.Num(), *FString::Join(Gone, TEXT(", "))); }
	FFileHelper::SaveStringToFile(Report, *(Out / TEXT("report.txt")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogTemp, Display, TEXT("[shoot] done, %d pictures in %s"), Shots, *Out);
	FPlatformMisc::RequestExit(false);
}
