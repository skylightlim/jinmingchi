// The microphone for a real drum (-drum=real). Its sound goes straight to App::hear, which looks for drum hits; nothing is kept, written or sent.
//   -mic=headset      part of the microphone's name; without it: the one Windows uses by default. All names are in the log
#pragma once
#include "AudioCaptureCore.h"
#include "JmcApp.h"

class FJmcMic {
public:
	~FJmcMic() { Close(); }
	bool Open(jmc::App& App, const FString& Name);
	void Close();
	FString Device;
private:
	Audio::FAudioCapture Capture;
	bool bOpen = false;
	std::vector<float> Mono;                                          // only used on the sound card's thread
};
