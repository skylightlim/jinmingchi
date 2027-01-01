// 整个游戏（不含画面）：网络、流程、场面、人群、声音各一份，每帧推进一次。
// Unreal 那边只管两件事：每帧调 frame()，照着里面的数摆画面；音频线程调 mixer().render()。
#pragma once
#include "JmcBank.h"
#include "JmcCrowd.h"
#include "JmcEar.h"
#include "JmcDesk.h"
#include "JmcGame.h"
#include "JmcHud.h"
#include "JmcLink.h"
#include <atomic>
#include <functional>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

namespace jmc {

struct AppOptions {
  std::string room;                      // 空：随机
  int boats = 2;
  double demoIdle = 40;
  int broker = 0;                        // 同 src/net.js 的 BROKERS；3 = 展位自己的服务器，网址由 brokerUrl 给
  std::string brokerUrl;
  std::string phoneBase = "https://skylightlim.github.io/jinmingchi/row.html";   // 二维码指到哪个网页
  std::string wifi;                      // 名称:密码。给了就多出一张连 Wi-Fi 的码
  bool everyone = true;
  int people = Crowd::PEOPLE;            // 岸上最多来多少看客
  double sampleRate = 48000;
  uint32_t seed = 1;
  bool lake = false;                     // see Stage
  bool realDrum = false;                 // see GameOptions; the sound of the microphone goes to hear()
  double earLag = 0.015;                 // s from the air to hear() that the sound card does not tell; turn it when everybody is "late" or "early" together
};

class App {
 public:
  // clock：此刻的游戏时钟（秒）。收到手机消息的那一瞬间要用它盖时间戳，不能用这一帧开头的时刻，否则对时差一帧
  App(const AppOptions& opt, const Venue& venue, WireFactory wires, std::function<double()> clock);
  App(const App&) = delete;
  App& operator=(const App&) = delete;

  void frame(double now);
  // Sound from the microphone, on any thread: mono samples that have just arrived. The clock is read here
  void hear(const float* mono, int n, int rate);
  double earLevel() const { return earLevel_; }                  // for a meter: 0..1
  int heard() const { return heard_; }                           // hits since the start, also outside a race

  // Game thread only. Switching to real drum follows a successful device open.
  bool drumMode(bool real);
  bool calibrate();                     // collect three strikes in the lobby
  void cancelCalibration();
  void setLag(double seconds);
  double lag() const { return opt_.earLag; }
  double threshold() const { return threshold_; }
  int calibration() const { return sample_; } // -1 idle, 0..2 listening, 3 calibrated
  double lastHit() const { return lastHit_; }

  Desk desk;
  const Mixer& mixer() const { return *mixer_; }
  Mixer& mixer() { return *mixer_; }
  Stage& stage() { return *stage_; }
  Game& game() { return *game_; }
  Crowd& crowd() { return *crowd_; }
  const Bank& bank() const { return bank_; }
  Bank& bank() { return bank_; }
  Hud& hud() { return hud_; }
  const std::vector<Event>& events() const { return events_; }   // 这一帧里发生的事（水花、鼓面、烟、烟花…）
  const Stage& stage() const { return *stage_; }
  const Game& game() const { return *game_; }
  LinkState net() const { return link_ ? link_->state() : LinkState::Offline; }
  const std::string& phoneUrl() const { return phoneUrl_; }
  std::string wifiQr() const;            // 连 Wi-Fi 的二维码内容；没给就是空的
  std::string wifiLabel() const;
  std::vector<std::string> debugLines() const;

 private:
  AppOptions opt_;
  std::function<double()> clock_;
  std::string phoneUrl_;
  std::unique_ptr<Mixer> mixer_;
  std::unique_ptr<Stage> stage_;
  std::unique_ptr<Crowd> crowd_;
  Bank bank_;                            // the spectators and stallholders by the lake
  std::unique_ptr<Game> game_;
  std::unique_ptr<Link> link_;
  Hud hud_;
  std::vector<Event> events_;
  double last_ = -1;
  int sample_ = -1; double weakest_ = 1, threshold_ = 0, lastHit_ = -99;
  Ear ear_; std::mutex earLock_; std::vector<Hit> hits_; long long earN_ = 0; double earBase_ = 0; int earRate_ = 0, heard_ = 0; std::atomic<double> earLevel_{0};
};

} // namespace jmc
