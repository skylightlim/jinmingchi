// 核心的 Link 说 MQTT，这里只管把字节从引擎自带的 WebSocket 送出去、收进来。
#pragma once
#include "CoreMinimal.h"
#include "JmcLink.h"

class IWebSocket;

class FJmcWire final : public jmc::Wire {
public:
	explicit FJmcWire(const FString& Url);
	virtual ~FJmcWire() override;
	virtual bool send(const uint8_t* Data, size_t Num) override;
	virtual void close() override;

private:
	void Opened();
	void Failed(const FString& Error);
	void Ended(int32 Code, const FString& Reason, bool bClean);
	void Got(const void* Data, SIZE_T Num, SIZE_T Left);
	TSharedPtr<IWebSocket> Ws;
};
