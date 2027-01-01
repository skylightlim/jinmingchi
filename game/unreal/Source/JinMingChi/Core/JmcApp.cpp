#include "JmcApp.h"
#include <algorithm>
#include <cmath>
#include <cstdio>

namespace jmc {

App::App(const AppOptions& opt, const Venue& venue, WireFactory wires, std::function<double()> clock) : opt_(opt), clock_(std::move(clock)) {
  std::string room;
  for (const char c : opt.room) if ((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) room += c; else if (c >= 'a' && c <= 'z') room += static_cast<char>(c - 32);
  opt_.room = room.empty() ? Link::randomRoom(opt.seed ^ 0x51ed270bu) : room;
  const std::string preset = Link::brokerUrl(opt.broker), url = opt.brokerUrl.empty() ? preset : opt.brokerUrl;
  phoneUrl_ = opt.phoneBase + "?r=" + opt_.room + (opt.broker ? "&b=" + std::to_string(opt.broker) : "");
  mixer_ = std::make_unique<Mixer>(opt.sampleRate, opt.seed);
  stage_ = std::make_unique<Stage>(opt.boats, mixer_.get(), opt.seed);
  stage_->lake = opt.lake;
  crowd_ = std::make_unique<Crowd>(venue, opt.everyone, opt.people);
  hud_.desk = &desk;
  hud_.setPhone(phoneUrl_, opt_.room, wifiQr(), wifiLabel());
  game_ = std::make_unique<Game>(GameOptions{opt_.room, opt.boats, opt.demoIdle, opt.seed, opt.realDrum}, *stage_, mixer_.get(), [this](const Json& m) { return link_ && link_->send(m); });
  if (!url.empty() && wires) {
    const std::string base = "jmc/v1/" + opt_.room + "/";
    link_ = std::make_unique<Link>(std::move(wires), url, base + "up", base + "down", opt.seed);
    link_->onMessage = [this](const Json& m) { game_->onMessage(m, clock_()); };
    link_->onState = [this](LinkState s) { if (s == LinkState::Online) game_->onOnline(clock_()); };
  }
}

void App::frame(double now) {
  const double dt = last_ < 0 ? 0 : std::min(0.05, now - last_);
  last_ = now;
  if (link_) { link_->tick(now); game_->line(link_->state() == LinkState::Online, link_->heardAt(), now); }
  std::vector<Hit> hits; { const std::lock_guard<std::mutex> g(earLock_); hits.swap(hits_); }
  if (game_->phase() != Phase::Lobby && sample_ >= 0 && sample_ < 3) cancelCalibration();
  for (const Hit& h : hits) {
    ++heard_; lastHit_ = now;
    if (sample_ >= 0 && sample_ < 3) {
      weakest_ = std::min(weakest_, h.loud);
      if (++sample_ == 3) {
        threshold_ = weakest_ * 0.35;
        const std::lock_guard<std::mutex> lock(earLock_);
        ear_.minimum(threshold_);
      }
    } else game_->onDrum(h.at, now);
  }
  game_->frame(now);
  crowd_->update(stage_->phase(), stage_->leadX(), now, dt);
  if (opt_.lake) bank_.update(*stage_, now, dt);
  events_ = stage_->takeEvents();
  hud_.onEvents(events_, *game_);
  desk.refresh(*this, dt);
}

bool App::drumMode(bool real) {
  if (game_->phase() != Phase::Lobby) return false;
  game_->setRealDrum(real);
  const std::lock_guard<std::mutex> guard(earLock_);
  opt_.realDrum = real; ear_.reset(); ear_.minimum(threshold_); hits_.clear();
  sample_ = -1; earRate_ = heard_ = 0; lastHit_ = -99; earLevel_ = 0;
  return true;
}

bool App::calibrate() {
  if (!opt_.realDrum || game_->phase() != Phase::Lobby) return false;
  const std::lock_guard<std::mutex> guard(earLock_);
  hits_.clear(); ear_.reset(); ear_.minimum(0); sample_ = 0; weakest_ = 1;
  return true;
}
void App::cancelCalibration() {
  const std::lock_guard<std::mutex> guard(earLock_);
  sample_ = -1; ear_.minimum(threshold_); hits_.clear();
}
void App::setLag(double seconds) {
  if (game_->phase() != Phase::Lobby || !std::isfinite(seconds)) return;
  const std::lock_guard<std::mutex> guard(earLock_);
  opt_.earLag = std::clamp(seconds, -0.1, 0.25); earRate_ = 0; hits_.clear();
}

// Pieces of sound arrive unevenly, but the samples in them are even: the earliest arrival so far tells when sample 0 was. It may creep later, slowly, because two clocks never agree
void App::hear(const float* mono, int n, int rate) {
  if (n <= 0 || rate < 8000) return;
  const std::lock_guard<std::mutex> g(earLock_);
  if (!opt_.realDrum) return;
  const double t = clock_() - opt_.earLag;
  const double len = static_cast<double>(n) / rate; earN_ += n;
  const double base = t - static_cast<double>(earN_) / rate;
  if (rate != earRate_ || std::fabs(base - earBase_) > 0.4) { earRate_ = rate; earN_ = n; earBase_ = t - len; ear_.reset(); }      // the microphone was away
  else earBase_ = std::min(base, earBase_ + len * 0.0003);
  for (const Hit& h : ear_.feed(mono, n, rate, earBase_ + static_cast<double>(earN_ - n) / rate)) if (hits_.size() < 64) hits_.push_back(h);
  earLevel_ = std::min(1.0, ear_.level() * 2);
}

std::string App::wifiQr() const {
  const size_t k = opt_.wifi.find(':');
  if (k == std::string::npos) return "";
  const auto esc = [](const std::string& s) { std::string o; for (const char c : s) { if (c == '\\' || c == ';' || c == ',' || c == ':' || c == '"') o += '\\'; o += c; } return o; };
  return "WIFI:T:WPA;S:" + esc(opt_.wifi.substr(0, k)) + ";P:" + esc(opt_.wifi.substr(k + 1)) + ";;";
}
std::string App::wifiLabel() const {
  const size_t k = opt_.wifi.find(':');
  return k == std::string::npos ? "" : "① Wi-Fi：" + opt_.wifi.substr(0, k) + "\n密码：" + opt_.wifi.substr(k + 1);
}

std::vector<std::string> App::debugLines() const {
  std::vector<std::string> v; char b[256];
  static constexpr const char* NET[] = {"连线中", "已连线", "断线"};
  v.push_back("房间 " + opt_.room + " · " + (link_ ? link_->url() : std::string("不联网")) + " · " + NET[static_cast<int>(net())] + " · 阶段 " + phaseName(game_->phase()) + " · 机位 " + stage_->drone().shotName());
  if (opt_.realDrum) { std::snprintf(b, sizeof b, "真鼓：听到 %d 下 · 音量 %.3f · 每拍 %.2f 秒", heard_, earLevel_.load(), livePeriod()); v.push_back(b); }
  for (const Player& p : game_->players()) {
    std::snprintf(b, sizeof b, "%s%d %s rtt %dms 划 %d 准 %d", teamInfo(p.team).shortName, p.seat + 1, p.bot ? "机器人" : p.id.substr(0, 6).c_str(), static_cast<int>(p.rtt * 1000 + 0.5), p.strokes, p.perfect);
    std::string s = b;
    if (p.struck) { std::snprintf(b, sizeof b, " 上一桨 %+dms %s%s", static_cast<int>(p.err * 1000), p.grade == Grade::Perfect ? "准" : p.grade == Grade::Good ? "好" : "乱", p.tap ? "（点）" : ""); s += b; }
    v.push_back(s);
  }
  return v;
}

} // namespace jmc
