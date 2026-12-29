// 声音全由核心的 Mixer 混好，引擎只当喇叭。
#pragma once
#include "Components/SynthComponent.h"
#include "JmcMixer.h"
#include "JmcSound.generated.h"

UCLASS()
class UJmcSound : public USynthComponent {
	GENERATED_BODY()
public:
	UJmcSound(const FObjectInitializer& Init);
	// Play() 之前设好；Mixer 要比这个组件活得久（JmcScreen 停下时先 Stop 再放掉）
	void SetMixer(jmc::Mixer* InMixer) { Mixer = InMixer; }

protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;

private:
	jmc::Mixer* Mixer = nullptr;
};
