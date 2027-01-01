// 比赛流程：房间里有谁、什么时候倒数、每一桨算多少、什么时候结束，同 src/screen.js。
// 不碰画面：场面在 Stage，声音在 Mixer，发给手机的状态从 send 出去。
#pragma once
#include "JmcJson.h"
#include "JmcMixer.h"
#include "JmcRules.h"
#include "JmcRecords.h"
#include "JmcStage.h"
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace jmc {

struct Player {
  std::string id;
  int team = 0, seat = 0;
  bool ready = false, again = false;      // again：结果页上点了「再来一轮」，回候场后保持准备好
  bool late = false;                      // 比赛中才上船：这一场不划
  bool absent = false;                    // 开赛时没点准备：划了第一桨才算上场，不划也不拖累同船的人
  bool bot = false, key = false, demo = false;
  double seen = 0, rtt = 0, active = 0;    // active：上一次自己动手（上船、点准备）
  int lastK = -1, strokes = 0, perfect = 0;
  double sd = 0.1, miss = 0.08, noise = 0; int next = 0;    // 机器人：误差、漏拍、下一拍
  bool struck = false, tap = false; double err = 0; Grade grade = Grade::None;   // 上一桨（调试用）
};
struct TeamStats { int strokes = 0, perfect = 0, good = 0, sync = 0, beats = 0; };

struct GameOptions {
  std::string room;
  int boats = 2;
  double demoIdle = 40;                   // 候场没人超过这么多秒，自动来一场机器人表演赛；0 不要
  uint32_t seed = 1;
  bool realDrum = false;                  // -drum=real: a real drum beats, the game's own stays silent (only the show races keep it)
};

class Game {
 public:
  Game(const GameOptions& opt, Stage& stage, Mixer* mixer, std::function<bool(const Json&)> send);

  void frame(double now);                 // 每帧一次：推进流程，再推进场面
  void onMessage(const Json& m, double now);   // 手机来的一条消息
  void onOnline(double now);              // 中转连上了（或断了又连上）
  void line(bool online, double heardAt, double now);   // 每帧先说一声：中转连着没有、上次听到它说话是几时。中转断着、不出声时，听不到谁都不能算人走了

  bool onDrum(double at, double now);     // the ear heard the real drum at that moment (game clock)

  // 键盘
  void nearFinish(int team);              // 只给拍照用：这条船马上到终点（−1 = 几条一样远、时间到），后面的一切照常
  void keyStart(double now, int each = 3);              // 空格：开赛（没人就两边各三个机器人）
  void startDemo();
  void keyReset(double now);
  bool rename(int lane, const std::string& name);
  const std::string& customName(int lane) const { return names_[lane]; }
  std::string teamName(int lane) const { return names_[lane].empty() ? teamInfo(lane).name : names_[lane]; }
  Records& records() { return records_; }
  const Records& records() const { return records_; }
  bool realDrum() const { return opt_.realDrum; }
  void setRealDrum(bool real) { if (phase_ == Phase::Lobby) opt_.realDrum = real; }
  void holdLobby(bool hold);
  void keyRow(int team, double now);      // 1 赤龙、2 青龙、3 金龙：键盘当桨（调试）
  void addBots(const std::vector<int>& counts, bool demo);

  Phase phase() const { return phase_; }
  double now() const { return now_; }
  double rel() const { return now_ - t0_; }
  double t0() const { return t0_; }
  double phaseTime() const { return now_ - phaseAt_; }
  int boats() const { return opt_.boats; }
  const std::string& room() const { return opt_.room; }
  bool demo() const { return demo_; }
  int raceId() const { return race_; }
  int winner() const { return winner_; }
  double finishRel() const { return finishRel_; }
  double dist(int team) const { return dist_[team]; }
  bool pacer(int team) const { return pacer_[team]; }
  const TeamStats& stats(int team) const { return stats_[team]; }
  int crew(int team) const;               // 这条船上几个人（含机器人）
  int rowing(int team) const;             // 其中这一场真在划的
  double startsIn() const;                // 有人准备好了、有人没点：还等几秒就先开；没在等返回 −1
  const std::vector<Player>& players() const { return players_; }
  double cutAt() const { return cutAt_; } // 表演赛被打断的那一刻（画面闪黑一下）；< 0 没有

 private:
  void clock(double now) { if (now > now_) now_ = now; }
  Player* find(const std::string& id);
  void erase(const std::string& id);
  int freeSeat(int team) const;           // 没有空位返回 −1
  void join(const std::string& id, int team);
  void push(bool force);
  void setPhase(Phase p);
  void resetRace();
  void maybeAutoStart();
  void startCount(bool show = false);     // show：没人时自己来的表演赛
  void startRace();
  void finish(int winner);
  void backToLobby();
  void maybeDemo();
  void cutHome();
  bool gone(const Player& p) const;       // 这台手机没声音了
  bool mayAnswer(const std::string& id);
  void clearIdle();
  void stroke(Player& p, double ts, double power, bool tap);
  void score(Player& p, const NearBeat& nb, double power, bool tap);
  void settleLive();
  void settleBeats(double rel);
  void runBots(double rel);
  void scheduleDrums();
  double beatTime(int k) const { return t0_ + (k < 0 ? k : beatAt(k)); }

  Records records_;
  std::string names_[cfg::MAX_BOATS];
  bool assisted_[cfg::MAX_BOATS] = {}, hold_ = false, staged_ = false;
  GameOptions opt_;
  Stage& stage_;
  Mixer* mixer_;
  std::function<bool(const Json&)> send_;
  Rng rnd_;
  std::vector<Player> players_;           // 按上船先后
  Phase phase_ = Phase::Lobby;
  double now_ = 0, t0_ = 0, phaseAt_ = 0, idleAt_ = 0, finishRel_ = 0, lastFrame_ = -1, lastPush_ = -9, pushAt_ = -1, cutAt_ = -1, heard_ = -1, readyAt_ = -1, joinAt_ = -9, askAt_ = -9;
  int race_ = 0, winner_ = -1, syncK_ = -1, drumK_ = -cfg::COUNT, paceK_ = 0;
  bool demo_ = false, staff_ = false;     // staff_：看摊的人按空格开的，没人划也照样跑完
  int asks_ = 0; std::map<std::string, int> asked_;   // 这一秒里回了几句话、每台手机几句
  double dist_[cfg::MAX_BOATS] = {};
  bool pacer_[cfg::MAX_BOATS] = {}, hired_[cfg::MAX_BOATS] = {};   // 官船桨手在划；其中一开始就没人、四个座位都由他们坐的
  TeamStats stats_[cfg::MAX_BOATS];
  struct Waiting { std::string id; double ts, power, due; bool tap; };
  std::vector<Waiting> wait_;             // real drum: strokes that wait for the hit they may belong to
  std::map<int, std::map<std::string, Grade>> hits_[cfg::MAX_BOATS];   // 每拍谁划了、准不准（结算齐桨）
};

const char* phaseName(Phase p);           // 发给手机的字：lobby / count / race / result

} // namespace jmc
