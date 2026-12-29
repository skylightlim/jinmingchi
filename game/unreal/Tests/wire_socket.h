// 测试用的 WebSocket（只认 ws://，非阻塞套接字，单线程轮询）。Unreal 里用的是引擎自带的 IWebSocket。
#pragma once
#include "JmcLink.h"
#include <arpa/inet.h>
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <netdb.h>
#include <netinet/tcp.h>
#include <sys/socket.h>
#include <unistd.h>

class SocketWire : public jmc::Wire {
 public:
  static std::vector<SocketWire*>& all() { static std::vector<SocketWire*> v; return v; }
  static void pollAll() { const auto v = all(); for (SocketWire* w : v) if (std::find(all().begin(), all().end(), w) != all().end()) w->poll(); }
  explicit SocketWire(const std::string& url) {
    all().push_back(this);
    std::string s = url.substr(5); const size_t sl = s.find('/'); path_ = sl == std::string::npos ? "/" : s.substr(sl); s = s.substr(0, sl);
    const size_t c = s.find(':'); host_ = s; const std::string h = s.substr(0, c), p = c == std::string::npos ? "80" : s.substr(c + 1);
    addrinfo hint{}, *res = nullptr; hint.ai_family = AF_INET; hint.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(h.c_str(), p.c_str(), &hint, &res) || !res) { bad_ = true; return; }
    fd_ = socket(AF_INET, SOCK_STREAM, 0); fcntl(fd_, F_SETFL, O_NONBLOCK); int one = 1; setsockopt(fd_, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);
    if (connect(fd_, res->ai_addr, res->ai_addrlen) && errno != EINPROGRESS) bad_ = true;
    freeaddrinfo(res);
  }
  ~SocketWire() override { all().erase(std::remove(all().begin(), all().end(), this), all().end()); if (fd_ >= 0) ::close(fd_); }
  bool send(const uint8_t* d, size_t n) override {
    if (!open_) return false;
    std::vector<uint8_t> f{0x82}; const uint8_t mask[4] = {1, 2, 3, 4};
    if (n < 126) f.push_back(static_cast<uint8_t>(0x80 | n)); else { f.push_back(0x80 | 126); f.push_back(static_cast<uint8_t>(n >> 8)); f.push_back(static_cast<uint8_t>(n)); }
    f.insert(f.end(), mask, mask + 4); for (size_t i = 0; i < n; i++) f.push_back(d[i] ^ mask[i & 3]);
    return write(f.data(), f.size());
  }
  void close() override { if (fd_ >= 0) { ::close(fd_); fd_ = -1; } open_ = false; }
  void poll() {
    if (bad_ || fd_ < 0) { if (!told_) { told_ = true; if (onClosed) onClosed(); } return; }
    if (!asked_) {
      int e = 0; socklen_t l = sizeof e; sockaddr_in a; socklen_t al = sizeof a; if (getsockopt(fd_, SOL_SOCKET, SO_ERROR, &e, &l) || e) { bad_ = true; return; }
      if (getpeername(fd_, reinterpret_cast<sockaddr*>(&a), &al)) return;
      asked_ = true; const std::string r = "GET " + path_ + " HTTP/1.1\r\nHost: " + host_ + "\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\nSec-WebSocket-Version: 13\r\nSec-WebSocket-Protocol: mqtt\r\n\r\n";
      write(reinterpret_cast<const uint8_t*>(r.data()), r.size());
    }
    uint8_t b[65536]; ssize_t n;
    while (fd_ >= 0 && (n = recv(fd_, b, sizeof b, 0)) > 0) in_.insert(in_.end(), b, b + n);
    if (fd_ >= 0 && (n == 0 || (n < 0 && errno != EAGAIN && errno != EWOULDBLOCK))) bad_ = true;
    if (!open_) { const std::string s(in_.begin(), in_.end()); const size_t k = s.find("\r\n\r\n"); if (k == std::string::npos) return; if (s.find(" 101 ") == std::string::npos) { bad_ = true; return; } in_.erase(in_.begin(), in_.begin() + static_cast<long>(k) + 4); open_ = true; if (onOpen) onOpen(); }
    while (in_.size() >= 2) {
      size_t len = in_[1] & 127, i = 2; if (len == 126) { if (in_.size() < 4) return; len = static_cast<size_t>(in_[2]) << 8 | in_[3]; i = 4; }
      if (in_.size() < i + len) return;
      const int op = in_[0] & 15; const std::vector<uint8_t> body(in_.begin() + static_cast<long>(i), in_.begin() + static_cast<long>(i + len)); in_.erase(in_.begin(), in_.begin() + static_cast<long>(i + len));
      if (op == 8) { bad_ = true; return; }
      if (op == 2 && onData) onData(body.data(), body.size());
    }
  }
 private:
  bool write(const uint8_t* d, size_t n) { return fd_ >= 0 && ::send(fd_, d, n, MSG_NOSIGNAL) == static_cast<ssize_t>(n); }
  int fd_ = -1; bool open_ = false, asked_ = false, bad_ = false, told_ = false; std::string host_, path_; std::vector<uint8_t> in_;
};
