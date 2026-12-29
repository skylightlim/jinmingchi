#include "JmcSound.h"
#include "HAL/PlatformTime.h"

UJmcSound::UJmcSound(const FObjectInitializer& Init) : Super(Init) {
	NumChannels = 2;
	bAllowSpatialization = false;      // 左右、远近 Mixer 自己算
	PreferredBufferLength = 512;
}
bool UJmcSound::Init(int32& SampleRate) {
	SampleRate = Mixer ? int32(Mixer->sampleRate()) : 48000;   // 和设备不一样时引擎会转
	return true;
}
int32 UJmcSound::OnGenerateAudio(float* OutAudio, int32 NumSamples) {
	if (Mixer) Mixer->render(OutAudio, NumSamples / 2, FPlatformTime::Seconds());
	else FMemory::Memzero(OutAudio, NumSamples * sizeof(float));
	return NumSamples;
}
