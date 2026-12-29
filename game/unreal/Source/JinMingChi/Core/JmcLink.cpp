#include "JmcLink.h"
#include "JmcMath.h"

namespace jmc {

static constexpr double KEEPALIVE = 30, PING_EVERY = 6, WAIT_MIN = 0.5, WAIT_MAX = 8;
static constexpr double STEP_TIMEOUT = 12;       // 连接、握手、订阅，每一步最多等这么久（三步分开算：来回要三秒的网也连得上）
static constexpr double SILENCE = 20;            // 连上以后这么久没有任何回音：线其实已经断了，只是系统还没告诉我们
static constexpr double PACKET_TIMEOUT = 10;     // 一个包收了这么久还不全：多半是长度写坏了，再等下去就什么都听不见了
static constexpr size_t LONGEST = 4096;          // 手机发的都不到两百字节；更长的一边收一边扔，不攒在内存里

static void putStr(std::vector<uint8_t>& o, const std::string& s) {
  o.push_back(static_cast<uint8_t>(s.size() >> 8)); o.push_back(static_cast<uint8_t>(s.size() & 255));
  o.insert(o.end(), s.begin(), s.end());
}
static std::vector<uint8_t> packet(uint8_t head, const std::vector<uint8_t>& body) {
  std::vector<uint8_t> o{head};
  size_t n = body.size();
  do { uint8_t d = n % 128; n /= 128; if (n > 0) d |= 128; o.push_back(d); } while (n > 0);
  o.insert(o.end(), body.begin(), body.end());
  return o;
}

const char* Link::brokerUrl(int index) {
  switch (index) {
    case 0: return "wss://broker.emqx.io:8084/mqtt";
    case 1: return "wss://broker.hivemq.com:8884/mqtt";
    case 2: return "ws://localhost:9001";       // 数据线调试，本机中转 tools/usb.mjs
    default: return "";
  }
}
std::string Link::randomRoom(uint32_t seed) {
  static const char A[] = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";   // 没有 I、O、0、1：念出来不会混
  Rng r(seed);
  std::string s;
  for (int i = 0; i < 5; i++) s += A[r.below(32)];
  return s;
}

Link::Link(WireFactory factory, std::string url, std::string inbox, std::string outbox, uint32_t seed)
    : factory_(std::move(factory)), url_(std::move(url)), inbox_(std::move(inbox)), outbox_(std::move(outbox)), clientId_("jmc") {
  Rng r(seed);
  for (int i = 0; i < 10; i++) clientId_ += "0123456789abcdefghijklmnopqrstuvwxyz"[r.below(36)];
}
Link::~Link() { close(); }

void Link::setState(LinkState s) {
  if (state_ == s && started_) return;
  state_ = s; started_ = true;
  if (onState) onState(s);
}
bool Link::raw(const std::vector<uint8_t>& bytes) { return wire_ && wire_->send(bytes.data(), bytes.size()); }

void Link::open() {
  buf_.clear(); skip_ = 0; partAt_ = -1; heardAt_ = now_; retryAt_ = 0;
  setState(LinkState::Connecting);
  wire_ = factory_(url_);
  if (!wire_) { drop(); return; }
  Wire* const self = wire_.get();
  wire_->onOpen = [this, self] {
    if (wire_.get() != self) return;
    heardAt_ = now_;
    std::vector<uint8_t> b;
    putStr(b, "MQTT"); b.push_back(4); b.push_back(0x02); b.push_back(0); b.push_back(static_cast<uint8_t>(KEEPALIVE));
    putStr(b, clientId_);
    raw(packet(0x10, b));
  };
  wire_->onData = [this, self](const uint8_t* d, size_t n) {
    if (wire_.get() != self) return;
    heardAt_ = now_;
    buf_.insert(buf_.end(), d, d + n);
    drain();
  };
  wire_->onClosed = [this, self] { if (wire_.get() == self) drop(); };
}

// 断了：过一会儿再连，间隔越来越长。可能正在那条连接自己的回调里，所以先留着它，下一次 tick 再删
void Link::drop() {
  if (wire_) dead_ = std::move(wire_);
  if (closed_) return;
  setState(LinkState::Offline);
  retryAt_ = now_ + wait_;
  wait_ = std::min(wait_ * 1.7, WAIT_MAX);
}
// 这条连接不能用了：自己关掉，重新连
void Link::fail() {
  if (!wire_) return;
  Wire* const w = wire_.get();
  drop();                                                  // 先换手：关的时候它再喊“断了”，就不会算两回
  w->close();
}

void Link::tick(double now) {
  now_ = now; dead_.reset();
  if (closed_) return;
  if (!wire_) { if (now >= retryAt_) open(); return; }
  const bool online = state_ == LinkState::Online;
  if (now - heardAt_ > (online ? SILENCE : STEP_TIMEOUT) || (partAt_ >= 0 && now - partAt_ > PACKET_TIMEOUT)) { fail(); return; }
  if (online && now >= pingAt_) { pingAt_ = now + PING_EVERY; raw({0xc0, 0}); }
}

// 攒够一个包就处理一个。公共中转上什么人都有，网也会把东西弄坏：不认识的包、太长的包都不能让这条连接从此聋了。
// 每回答一句，连接都可能当场就断（wire_ 换了人），所以做完一件事都要再看一眼
void Link::drain() {
  const Wire* const w = wire_.get();
  size_t at = 0;
  bool moved = false;
  for (;;) {
    if (skip_) { const size_t n = std::min(skip_, buf_.size() - at); at += n; skip_ -= n; if (skip_) break; moved = true; }
    const size_t left = buf_.size() - at;
    const uint8_t* const b = buf_.data() + at;
    if (left < 1) break;
    const int type = b[0] >> 4;
    if (type != 2 && type != 3 && type != 9 && type != 13) { fail(); return; }   // 中转只会发这四种
    size_t i = 1, len = 0, mul = 1;
    bool more = true;
    while (more && i < left) {
      if (i > 4) { fail(); return; }                       // 长度最多四个字节，再多就是坏数据
      len += (b[i] & 127u) * mul; mul *= 128;
      more = (b[i++] & 128) != 0;
    }
    if (more) break;
    if (len > LONGEST) { if (type != 3) { fail(); return; } at += i; skip_ = len; continue; }
    if (left < i + len) break;
    const uint8_t* const body = b + i;
    at += i + len; moved = true;
    if (type == 2) {                                       // CONNACK
      if (len != 2 || body[1] != 0) { fail(); return; }
      std::vector<uint8_t> s{0, 1};
      putStr(s, inbox_); s.push_back(0);
      raw(packet(0x82, s));
    } else if (type == 9) {                                // SUBACK。128：中转不让订阅，那就什么都收不到，不能说「已连线」
      if (len != 3 || body[2] > 2) { fail(); return; }
      wait_ = WAIT_MIN; pingAt_ = now_ + PING_EVERY;
      setState(LinkState::Online);
    } else if (type == 13) { if (len) { fail(); return; }  // PINGRESP
    } else if (len >= 2) {                                 // PUBLISH。只认自己房间的；b[0] & 1：不知谁以前留在中转上的旧消息
      const size_t tl = (static_cast<size_t>(body[0]) << 8) | body[1], off = 2 + tl + (((b[0] >> 1) & 3) ? 2 : 0);
      Json m;
      if (off <= len && !(b[0] & 1) && inbox_.compare(0, std::string::npos, reinterpret_cast<const char*>(body) + 2, tl) == 0 &&
          Json::parse(reinterpret_cast<const char*>(body) + off, len - off, m) && onMessage) onMessage(m);
    }
    if (wire_.get() != w) return;
  }
  buf_.erase(buf_.begin(), buf_.begin() + static_cast<std::ptrdiff_t>(at));
  if (buf_.empty() && !skip_) partAt_ = -1;
  else if (moved || partAt_ < 0) partAt_ = now_;           // 半个包：从什么时候开始等的
}

bool Link::send(const Json& msg) {
  if (state_ != LinkState::Online) return false;
  std::vector<uint8_t> b;
  putStr(b, outbox_);
  const std::string s = msg.dump();
  b.insert(b.end(), s.begin(), s.end());
  return raw(packet(0x30, b));
}

void Link::close() {
  if (closed_) return;
  closed_ = true;
  raw({0xe0, 0});                                          // 说再见的时候连接也可能正好断掉
  if (wire_) { wire_->onOpen = nullptr; wire_->onData = nullptr; wire_->onClosed = nullptr; wire_->close(); }
}

} // namespace jmc
