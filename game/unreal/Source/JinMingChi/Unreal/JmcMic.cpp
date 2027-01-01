#include "JmcMic.h"

bool FJmcMic::Open(jmc::App& App, const FString& Name) {
	Close();
	TArray<Audio::FCaptureDeviceInfo> All; Capture.GetCaptureDevicesAvailable(All); int32 Pick = INDEX_NONE;
	for (int32 i = 0; i < All.Num(); i++) {
		UE_LOG(LogTemp, Display, TEXT("[jmc] microphone %d: %s, %d channels, %d Hz"), i, *All[i].DeviceName, All[i].InputChannels, All[i].PreferredSampleRate);
		if (Pick == INDEX_NONE && !Name.IsEmpty() && All[i].DeviceName.Contains(Name)) Pick = i;
	}
	if (!Name.IsEmpty() && Pick == INDEX_NONE) UE_LOG(LogTemp, Warning, TEXT("[jmc] no microphone is called %s: the default one is used"), *Name);
	Audio::FCaptureDeviceInfo Info; if (!Capture.GetCaptureDeviceInfo(Info, Pick)) { UE_LOG(LogTemp, Error, TEXT("[jmc] there is no microphone")); return false; }
	Audio::FAudioCaptureDeviceParams P; P.DeviceIndex = Pick; P.NumInputChannels = Info.InputChannels; P.SampleRate = Info.PreferredSampleRate; P.PCMAudioEncoding = Audio::EPCMAudioEncoding::FLOATING_POINT_32;
	Audio::FOnAudioCaptureFunction Take = [this, &App](const void* In, int32 Frames, int32 Channels, int32 Rate, double, bool) {
		if (!In || Frames <= 0 || Channels <= 0) return;
		const float* X = static_cast<const float*>(In); Mono.resize(size_t(Frames));
		for (int32 i = 0; i < Frames; i++) { float Sum = 0; for (int32 c = 0; c < Channels; c++) Sum += X[i * Channels + c]; Mono[size_t(i)] = Sum / Channels; }
		App.hear(Mono.data(), Frames, Rate);
	};
	bOpen = Capture.OpenAudioCaptureStream(P, MoveTemp(Take), 256) && Capture.StartStream();
	if (!bOpen && Capture.IsStreamOpen()) Capture.CloseStream();
	Device = Info.DeviceName;
	if (bOpen) UE_LOG(LogTemp, Display, TEXT("[jmc] listening to: %s"), *Device) else UE_LOG(LogTemp, Error, TEXT("[jmc] the microphone does not open: %s"), *Device);
	return bOpen;
}
void FJmcMic::Close() { if (bOpen) { Capture.AbortStream(); bOpen = false; } }
