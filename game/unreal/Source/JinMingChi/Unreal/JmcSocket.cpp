#include "JmcSocket.h"
#include "IWebSocket.h"
#include "WebSocketsModule.h"

FJmcWire::FJmcWire(const FString& Url) {
	Ws = FWebSocketsModule::Get().CreateWebSocket(Url, TEXT("mqtt"));
	Ws->OnConnected().AddRaw(this, &FJmcWire::Opened);
	Ws->OnConnectionError().AddRaw(this, &FJmcWire::Failed);
	Ws->OnClosed().AddRaw(this, &FJmcWire::Ended);
	Ws->OnRawMessage().AddRaw(this, &FJmcWire::Got);
	Ws->Connect();
}
FJmcWire::~FJmcWire() {
	Ws->OnConnected().RemoveAll(this); Ws->OnConnectionError().RemoveAll(this); Ws->OnClosed().RemoveAll(this); Ws->OnRawMessage().RemoveAll(this);
	Ws->Close();
}
void FJmcWire::Opened() { if (onOpen) onOpen(); }
void FJmcWire::Failed(const FString& Error) { UE_LOG(LogTemp, Warning, TEXT("[jmc] 连不上：%s"), *Error); if (onClosed) onClosed(); }
void FJmcWire::Ended(int32, const FString&, bool) { if (onClosed) onClosed(); }
void FJmcWire::Got(const void* Data, SIZE_T Num, SIZE_T) { if (onData) onData(static_cast<const uint8_t*>(Data), Num); }   // 一条消息可能分几次到，Link 自己拼
bool FJmcWire::send(const uint8_t* Data, size_t Num) {
	if (!Ws->IsConnected()) return false;
	Ws->Send(Data, Num, true);
	return true;
}
void FJmcWire::close() { Ws->Close(); }
