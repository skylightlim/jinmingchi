// 场面：几条船怎么走、船上每个人这一刻在做什么动作、什么时候起水花、马达什么时候响，同 src/scene3d.js 里的逻辑部分。
// 只算“该是什么样”，不管怎么画：Unreal 那边每帧读这里的数去摆模型，再把 events 里的事（水花、鼓面亮光、烟、烟花）演出来。
#pragma once
#include "JmcDrone.h"
#include "JmcDrumPlan.h"
#include "JmcMixer.h"
#include "JmcPhysics.h"
#include "JmcRules.h"
#include <memory>
#include <vector>

namespace jmc {

namespace course {
inline constexpr double X0 = 0, X1 = 138;             // 船身原点从 X0 划到 X1（比分 100 对应这一段）；龙头在 X1 时正好叼到锦标
inline constexpr double POLE_X = X1 + 10.4, HALL_X = 190;  // the chime's post behind the line: the dragon's snout stops 2.6 m before the bells; HALL_X: boats turn round before this, further on the south bank comes in
inline constexpr V3 BRIDGE{243.6, 4.6, 28.9};         // the rainbow bridge over the lake's west end (lake/course.py)
double shoreFar(double x);                            // the real water's edge (Tasik Varsiti): south bank, where the road, stalls and people are
double shoreNear(double x);                           // north bank, behind the camera
inline constexpr double BOAT_Y = -0.1;                // 船身吃水
inline constexpr double BANNER_Y = 6.6;               // 锦标挂的高度
inline constexpr double BANK_FAR = -25, BANK_NEAR = 30;    // 两岸水边的 z
inline constexpr double LOTUS_X0 = -40, LOTUS_X1 = 215;    // 莲花灯漂到 X1 再从 X0 漂回来
double laneZ(int boats, int team);                    // 泳道中线：两条船 ∓5；三条船赤、青在两边，金龙在中间
std::vector<V3> buoys(int boats);                     // 泳道浮灯
} // namespace course

enum class Phase { Lobby, Count, Race, Result };

struct SeatView { bool filled = false, ready = false; };
struct RaceView {                                     // 比赛那边每帧给的状态
  Phase phase = Phase::Lobby;
  double rel = 0;                                     // 相对开划的秒数
  int boats = 2;
  double dist[cfg::MAX_BOATS] = {};
  SeatView seats[cfg::MAX_BOATS][cfg::SEATS];
  int winner = -1;
  int humans[cfg::MAX_BOATS] = {};                    // 每条船上的真人（镜头多拍有真人的船）
};

// 动作片段：桨手 Idle/Ready/RowA/RowB/Win，鼓手 Drum/Idle/Win，舵手 Steer/Motor/Drive（RowA、RowB 是同一段划桨，两层轮流：新的一桨淡入，上一桨淡出）
enum class Act { Idle, Ready, RowA, RowB, Win, Drum, Steer, Motor, Drive, Count };
inline constexpr int ACTS = static_cast<int>(Act::Count);
// 身架：在动作片段上面，脊柱、脖子、头再各转一点（弧度）。片段只有一份，没有这个，一船人就是一个模子
struct Bearing { double lean = 0, twist = 0, nod = 0, look = 0; };   // 往前俯、往左扭、低头、往左看
struct Turn { const char* bone; double lean, twist, nod, look; };    // 每根骨头分几成；身子多俯了，头往回抬一半，眼睛还是平着看。分法和角度都拿衣服试过（look/bearing.py）：再大一倍，胸口就穿帮；头多半在 head 上转，脖子一转就蹭领子
inline constexpr Turn BEARING[] = {{"spine", 0.4, 0.3, 0, 0}, {"chest", 0.45, 0.5, 0, 0}, {"upper_chest", 0.15, 0.2, 0, 0}, {"neck", -0.1, -0.1, 0.15, 0.15}, {"head", -0.45, -0.3, 0.85, 0.85}};
struct Figure {
  double w[ACTS] = {}, time[ACTS] = {};               // 权重（没归一）、放到第几秒
  double weight(Act a) const;                         // 归一后的权重
  void mix(const double (&target)[ACTS], double k, double dt);
  Bearing own, now;                                   // 天生的；此刻的，画面照 now 摆
  Rng die;                                            // 每人自己的骰子，不碰别处的随机数
  double to = 0, dip = 0, until = 0, slow[2] = {};    // 眼睛要往哪儿看、看到什么时候；转头分两步追上去，起步、停下都不突然
  void gaze(double t, double dt, double wide, double often, double side);   // wide：最多转多少；often：多半时间在看别处还是看前面；side：更爱往哪边看（左 +1，右 −1，0 不挑）
};

struct Voice { double size, depth, bright, level, catchJ, exitJ; };   // 每个桨手自己的水声、水花和入水早晚
struct Rower : Figure {
  bool show = false, mirror = false;                  // 单号座位在另一舷，左右镜像
  double vis = 0, scale = 0.001;                      // 上船、下船时放大缩小
  double next = -1;                                   // 下一桨从什么时候开始；< 0 没有
  double nextPow = 1, nextMess = 0.2, power = 1, mess = 0.2;
  double t0 = -9, rowT0[2] = {-9, -9}, splashAt = -1, exitAt = -1;
  int row = 0;
  bool big = false;
  Voice voice{};
  double reach = 0;                                   // 入水时比别人多伸多少、出水时多靠多少
  Bearing off;                                        // 这一桨和自己平时差多少：没踩上拍的，身子也更乱
  V3 blade;                                           // 桨叶在水里吃力的地方（船身坐标）
  V3 in, out; double inT = -9, outT = -9;             // 这一桨的桨叶从哪儿入水、到哪儿出水（船身坐标），各在哪一刻：水花、水里的窝都照这个来
};
struct Drummer : Figure {
  struct Spot { double x = 0, z = 0, at = -1e9, power = 0; };   // 鼓面上亮着的一处：落点（以鼓心为原点、船身坐标，米）、哪一刻落的（相对开划）、力度
  double latL = 0, latR = 0;                          // 左右槌头此刻的横向偏移（米，鼓手的左为正）
  double aimL = 0, aimR = 0;                          // 手腕连同鼓槌绕竖直轴转这么多弧度，槌头正好横移那么远
  Spot spots[4];                                      // 同一面鼓最多同时亮四处，轮着用
  int spotN = 0;
  int hitK = 0;
  bool playing = false;
};
struct Steersman : Figure { double tiller = 0, propA = 0, rpm = 0; };

struct ReturnPath {                                   // 比完开马达掉头回起点的路线：直线、半圆、直线、半圆、直线
  struct Seg { bool arc; double p[4], len, cap, s0; };
  struct At { double x, z, yaw, k; };
  Seg segs[5];
  double R = 4.5, len = 0;
  At at(double s) const;
};
struct Return {
  enum class St { Prep, Drive, Stow } st = St::Prep;
  double t0 = 0, t1 = 0, v = 0, s = 0, kap = 0, thr = 0;
  int pulls = 2;
  size_t ev = 0;
  struct Ev { double t; int kind; };                  // kind：0 马达下水 1 拉绳 2 没打着 3 着了
  std::vector<Ev> evs;
  ReturnPath path;
};

struct Boat {
  int team = 0;
  double x = 0, z = 0, yaw = 0, v = 0, spd = 0, surge = 0, lift = 0, pitch = 0, roll = 0;
  BoatPose pose;                                      // 物理算出来的
  V3 pos; Quat rot;                                   // 最后摆在哪、什么朝向（加上开马达翘头、拐弯侧压）
  Rower rowers[cfg::SEATS];
  Drummer drummer;
  Steersman steer;
  std::unique_ptr<Return> ret;
  int engine = 0;                                     // 混音器里那台马达的编号；0 没着
  bool engineOn = false;
  V3 local(const V3& p) const { return pos + rot.rotate(p); }
};

struct Event {
  enum class Kind {
    Splash,        // 桨叶入水 / 出水：team, seat, amount, big
    DrumHit,       // 槌落鼓：team, k, strike, amount（亮度），at（相对开划的时刻）
    Dunk,          // 马达放进水里：team
    Puff,          // 马达冒一团烟：team, amount（几团）
    Capture,       // 夺标：team
    Firework,      // 一朵烟花：team, pos（炸开的位置）, k（颜色 0 队色 1 金 2 米白）
    Grade,         // 桨手头上飘字：team, seat, k（1 准 0 乱）
    Sync,          // 全队齐桨：team
    Join,
  } kind;
  int team = 0, seat = 0, k = 0;
  bool big = false;
  double amount = 1, at = 0;
  V3 pos;
  Strike strike;
};

struct Lantern { double x, z, yaw, phase; };

struct BannerPose { V3 pos; Quat rot; double scale = 1; };

class Stage {
 public:
  Stage(int boats, Mixer* mixer, uint32_t seed);

  void update(const RaceView& st, double t, double dt);
  void stroke(int team, int seat, Grade grade, double delay = 0);   // 某位桨手划了一桨（官船陪跑：Grade::None，delay 秒之后）
  void sync(int team);
  bool lake = false;                                  // the game on Tasik Varsiti: the dragon rings the chime at the finish (fireworks after it), and the boats are back at the start with a cut, not by outboard motor
  bool busy() const;                                  // 有船还没停回起跑线
  void skipReturn();                                  // 直接回到起点（下一局要开始了）
  void home();                                        // 表演赛被打断：船直接回起点，镜头直接切过去
  Space drumSpace(int team) const;                    // 鼓声的声像：在画面里偏左偏右、远近
  void setDisplayLead(double s) { lead_ = s; }        // 画面从算好到真正亮到屏幕上要多久：鼓手照“那时”的时刻画，才和鼓声对齐

  int boats() const { return static_cast<int>(boats_.size()); }
  const Boat& boat(int i) const { return boats_[static_cast<size_t>(i)]; }
  const std::vector<Lantern>& lanterns() const { return lotus_; }
  Drone& drone() { return drone_; }
  const Drone& drone() const { return drone_; }
  double cheer() const { return cheer_; }             // 岸上有多热闹 0..1
  double leadX() const;                               // 领先那条船的 x
  double time() const { return time_; }
  double phaseTime() const { return time_ - phaseAt_; }
  Phase phase() const { return phase_; }
  double beatX() const { return beatX_; }             // 连续的拍位置；< -90 时没在打
  double drumRel() const { return relV_; }            // 鼓手、鼓面用的时刻（已提前 lead）；鼓面上的光过去了几秒 = drumRel() - spot.at
  BannerPose banner(int team) const;                  // 锦标此刻在哪：平时挂在标竿上，夺标后 0.8 秒飞进龙嘴，跟着船走
  std::vector<Event> takeEvents() { std::vector<Event> e; e.swap(events_); return e; }

 private:
  void onPhase(const RaceView& st);
  void beats(double rel);
  void physics(const RaceView& st, double t, double dt);
  void updBoat(Boat& b, const RaceView& st, double t, double dt);
  void updDrummer(Boat& b, bool win, double t, double dt);
  void updSteersman(Boat& b, double t, double dt);
  void startReturn(Boat& b, int winner);
  void advanceReturn(Boat& b, double t, double dt);
  ReturnPath returnPath(const Boat& b) const;
  Space space(const V3& p) const;
  void emit(Event e) { if (events_.size() < 512) events_.push_back(e); }

  Mixer* mixer_;
  Rng rnd_;
  BoatPhysics phys_;
  std::vector<Boat> boats_;
  std::vector<Lantern> lotus_;
  Drone drone_;
  std::vector<Event> events_;
  Phase phase_ = Phase::Lobby;
  bool any_ = false;
  double time_ = 0, phaseAt_ = 0, cheer_ = 0.2, fireT_ = 0, lead_ = 0.03, relV_ = 0, beatX_ = -99, beatPrev_ = 0, beatNext_ = 0;
  bool hasPrev_ = false, hasNext_ = false;
  int beatK_ = 0;
  int capTeam_ = -1;                                  // 夺标的那条船；锦标起飞的时刻、起飞时相对龙嘴的位置和朝向
  double capT0_ = 0;
  V3 capFrom_;
  Quat capRot_;
};

} // namespace jmc
