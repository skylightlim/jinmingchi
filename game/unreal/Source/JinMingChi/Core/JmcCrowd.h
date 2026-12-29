// 岸上的人：谁站在哪、穿什么、这一刻在做什么动作、往哪儿看，同 src/audience.js（看客、记者区、闪光灯）和 src/market.js（小吃摊、散步的、追跑的小孩）。
// 只算“该是什么样”，Unreal 那边照着摆人、放动作。随机数的抽法和网页版完全一样，所以站位、衣色、动作逐人对得上。
#pragma once
#include "JmcStage.h"
#include "JmcVenue.h"
#include <vector>

namespace jmc {

enum class Kind { Scholar, Worker, Lady, Boy, Girl, Press, Anchor, Count };
enum class Move { Idle, Clasp, Back, Hips, Chat, Photo, Selfie, FanSelf, Eat, Point, Clap, Wave, Flag, Pump, Cheer, Shoot, Report, TVCam, Serve, Pose, Walk, Run, HoldL, HoldR, Count };
enum class Prop { None, Phone, Fan, Haw, Flag, Dslr, TvCam, Mic };
const char* kindName(Kind k);
const char* moveName(Move m);
double moveSeconds(Kind k, Move m);        // 这种人的这个动作一圈几秒；0 = 没有这个动作
Prop propOf(Move m);                       // 做这个动作手里拿什么

struct Dye { V3 tunic, pants, accent; };   // 衣色（线性 RGB）

struct Person {
  enum class Place { Bank, High, Row, Press, Stall, Fixed, Stroll } place = Place::Bank;   // 岸边 / 桥上台上楼上 / 摊子前几排 / 记者区 / 摊主和买东西的 / 站着摆拍、静候的 / 走着的
  Kind kind = Kind::Worker;
  V3 pos;                                  // 脚下地面那一点
  double face = 0, scale = 1, seed = 0;    // 朝向（绕 y，模型面朝 +x）、个头、这个人的脸
  Dye dye;
  bool raceOnly = false, front = false;
  // 动作：从 a 换到 b，t0 开始，淡入 FADE 秒
  Move a = Move::Idle, b = Move::Idle;
  double phA = 0, phB = 0, t0 = -100, rate = 1;
  double eager = 0.5, next = 0;
  double look[3] = {0, 0, 0};              // 跟着船转多少、看船前面多远、最多转多少（弧度）
  bool fixedShoot = false;
  int mode = -1;
  double yaw = 0, lean = 0;                // 腰以上转多少（正 = 往左）、身子内倾
  double clock = 0;                        // 走着的、摊前的人：动作放到第几秒（按实际走过的路算）
  int path = -1, unit = -1;                // 走哪条环路、哪一组
  double s = 0, ds = 0, off = 0, trail = 0, sp = 0, nat = 0;
  bool moved = false;
};
struct Pose { Move a, b; double timeA, timeB, blend; Prop prop; double joy, aim; };   // 两段动作各放到第几秒（已经绕回来了）；joy：笑得多开；aim：举着相机，头和手一起转

// 这种人的脸（faces.js 的 KIND、TONE、CAPPED）：女、小孩、留胡子的几率、年纪偏移、肤色深浅、戴着帽子
struct FaceKind { float fem, child, beard, age, tone; bool hat, silk; };                // silk：穿提花绸，不是麻布
const FaceKind& faceKind(Kind k);
enum class Crew { Rower, Drummer, Steersman };
const FaceKind& crewFace(Crew c);
double crewSeed(int boat, int seat);       // 船上每个人的脸：座位 0-3 桨手、4 鼓手、5 舵手，和网页版同一张

// 转身：腰以上一节一节多转一点。看客整个身子绕着脚下那根竖线转（返回这根骨头转几成）；记者区、追跑的小孩在每节骨头自己的坐标里转
double turnShare(const char* bone);
struct Joint { const char* bone; double yaw, lean; };
inline constexpr Joint PRESS_TURN[] = {{"spine", 0.17, 0}, {"chest", 0.43, 0}, {"upper_chest", 0.40, 0}}, RUN_TURN[] = {{"spine", 0, 0.55}, {"chest", 0.16, 0.45}, {"neck", 0.50, -0.50}, {"head", 0.34, 0}};

struct Loop {                              // 跑道形的环路：先沿靠水一侧往 +x 走，绕回来往 −x
  double cx, cz, a, r;
  double len() const { return 4 * a + kTau * r; }
  void at(double s, V3& p, V3& dir) const;
};
struct Emitter { V3 pos; bool smoke; };    // 蒸笼、汤锅冒热气，炭炉冒烟
struct Stall { const char* name; V3 pos; };

class Crowd {
 public:
  static constexpr double FADE = 0.86;
  // everyone：摊子前的写实人群一直都在（Unreal 用；网页版为了省显卡，比赛时换成另一批人）
  // keep：最多来多少人，先走的是镜头里最看不见的（JmcCrowd.cpp 的 THIN、LEAVES）；0：全部都来，Tools/crowd 重算名单时用
  static constexpr int PEOPLE = 400;
  Crowd(const Venue& venue, bool everyone, int keep = PEOPLE);
  void update(Phase phase, double lead, double t, double dt);

  const std::vector<Person>& people() const { return people_; }
  Pose pose(const Person& p) const;
  bool shown(const Person& p) const;       // 这个阶段画不画
  const std::vector<Emitter>& emitters() const { return emitters_; }
  const std::vector<Stall>& stalls() const { return stalls_; }
  std::vector<int> faces(const int (&many)[static_cast<int>(Kind::Count)]) const;   // 每种人有几张脸（模型）→ 每个人用第几张：同一张脸隔得越远越好
  std::vector<V3> takeFlashes() { std::vector<V3> f; f.swap(flashes_); return f; }   // 刚闪的闪光灯
  double lookX() const { return lookX_; }

 private:
  void buildMarket();
  void buildAudience(const Venue& venue);
  Person* actor(Person::Place place, Kind kind, Move move, double x, double z, double face);
  Dye dye(Kind kind, Lcg& r) const;
  void dress();                            // 只有 everyone 用：身边的人不撞衫
  void choose(Person& p, int mode, bool now);
  void stroll(double dt);
  void flash(double dt);

  struct Unit { double s, v, v0; };
  std::vector<Person> people_;
  std::vector<Loop> loops_;
  std::vector<Unit> units_;
  std::vector<Emitter> emitters_;
  std::vector<Stall> stalls_;
  std::vector<V3> flashes_;
  Lcg rnd_{97}, mrnd_{77};
  Rng frnd_{4099};
  Phase phase_ = Phase::Lobby;
  bool everyone_, started_ = false;
  double time_ = 0, lookX_ = 0, lookW_ = 0, flashIn_ = 0;
};

} // namespace jmc
