// 手机 ↔ 大屏的消息通道，同 src/net.js：WebSocket 上跑极简 MQTT 3.1.1（QoS 0，只订阅一个主题），断线自动重连。
// 手机那边一个字都不用改：主题 jmc/v1/{房间}/up（手机发、大屏收）和 /down（大屏发、手机收）。
// 这里只管协议；真正的 WebSocket 由外面给（Unreal 里是 IWebSocket，测试里是普通套接字）。都在同一个线程上调用。
#pragma once
#include "JmcJson.h"
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>

namespace jmc {

// 一条 WebSocket 连接（二进制帧，子协议 mqtt）。回调由连接的主人在自己的线程上调；close() 之后不再回调。
class Wire {
 public:
  virtual ~Wire() = default;
  virtual bool send(const uint8_t* data, size_t n) = 0;
  virtual void close() = 0;
  std::function<void()> onOpen;
  std::function<void(const uint8_t*, size_t)> onData;
  std::function<void()> onClosed;       // 连不上、断线、出错都算
};
using WireFactory = std::function<std::unique_ptr<Wire>(const std::string& url)>;

enum class LinkState { Connecting, Online, Offline };

class Link {
 public:
  // url：wss://broker.emqx.io:8084/mqtt 之类；inbox / outbox：收、发的主题
  Link(WireFactory factory, std::string url, std::string inbox, std::string outbox, uint32_t seed);
  ~Link();
  Link(const Link&) = delete;
  Link& operator=(const Link&) = delete;

  void tick(double now);                // 每帧调：重连、心跳
  bool send(const Json& msg);           // 没连上就丢掉（状态每秒都会重发）
  void close();

  LinkState state() const { return state_; }
  const std::string& url() const { return url_; }
  double heardAt() const { return heardAt_; }   // 上一次听到中转说话（谁的消息、心跳的回音都算）
  std::function<void(const Json&)> onMessage;
  std::function<void(LinkState)> onState;

  static const char* brokerUrl(int index);     // 同 src/net.js 的 BROKERS；3 号（展位自己的服务器）的网址由外面给，这里返回空串
  static std::string randomRoom(uint32_t seed);

 private:
  void open();
  void drop();
  void fail();
  void setState(LinkState s);
  void drain();
  bool raw(const std::vector<uint8_t>& bytes);

  WireFactory factory_;
  std::string url_, inbox_, outbox_, clientId_;
  std::unique_ptr<Wire> wire_, dead_;   // dead_：在它自己的回调里不能立刻删，留到下一次 tick
  std::vector<uint8_t> buf_;
  size_t skip_ = 0;                     // 太长的包还剩多少字节要扔
  LinkState state_ = LinkState::Connecting;
  double now_ = 0, retryAt_ = 0, wait_ = 0.5, pingAt_ = 0, heardAt_ = 0, partAt_ = -1;
  bool closed_ = false, started_ = false;
};

} // namespace jmc
