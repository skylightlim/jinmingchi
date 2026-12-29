// 龙舟的物理，同 src/physics.js（那边用 Rapier 积分，这里自己积分：只有两三条船、几十盏灯，不值得搬一个物理引擎进来）。
// 船是一个刚体：浮力四个点像弹簧托着，水面有几道小浪；阻力、龙骨、舵手、每一桨的推力每一小步算一次。
//   船的位置跟着比分走（差一米以内），每一下桨往前窜一下，停桨就滑行。
// 莲花灯是水面上平移、绕竖轴转的两公斤圆盘：被船身拨开、彼此挤开、两岸挡着，水流带着往 +x 漂。灯回推船的力不计。
// Unreal 里不用 Chaos 来做这件事：这套数已经调好、测过，而且和网页版的船走得一样。
#pragma once
#include "JmcMath.h"
#include <vector>

namespace jmc {

enum class BoatMode { Race, Free, Moor, Path };   // 比赛（桨推、舵手守道）/ 滑行 / 拴在起点 / 开马达跟着路线走

struct PathPoint { double x = 0, z = 0, yaw = 0, vx = 0, vz = 0, wy = 0; };
struct BoatCtl {
  BoatMode mode = BoatMode::Moor;
  double lane = 0, x0 = 0;
  double xs = 0;                 // 比分对应的船身位置（只有 Race 用）
  bool hold = false;             // 压桨停船
  PathPoint path;                // 只有 Path 用
};
struct BoatPose { V3 pos; Quat q; double yaw = 0, vf = 0; };   // 船身原点、朝向、船头水平朝向角、往前的速度

struct FloaterInit { double x, z, rot, spin, sp, zlo, zhi; };  // sp 水流速度；(zlo, zhi) 是它那片水，被推出去了往回漂
struct FloaterPose { double x, z, yaw; };

double waveHeight(double x, double z, double t);               // 物理用的那几道小浪

class BoatPhysics {
 public:
  explicit BoatPhysics(const std::vector<V3>& starts);         // 每条船起始时船身原点（y = 静水里停稳时的高度）

  // 一桨：a..b 是桨叶在水里的时刻，p 是受力点（船身坐标），share 是这一桨占全队的几分之一
  void drive(int boat, double a, double b, const V3& p, double share, double pow = 1);
  void place(int boat, double x, double z, double yaw = 0);    // 直接放到某处，停稳、摆正
  void step(double t, double dt, const std::vector<BoatCtl>& ctl);   // 走到时刻 t（这一帧 dt 秒）
  BoatPose read(int boat) const;

  void addFloaters(const std::vector<FloaterInit>& items, double radius, double bankNear, double bankFar);  // 两岸水边的 z（小的在前）
  void wrapFloaters(double x0, double x1);                     // 漂出 x1 就从 x0 再漂进来
  int floaters() const { return static_cast<int>(floats_.size()); }
  FloaterPose readFloater(int i) const { const Floater& f = floats_[static_cast<size_t>(i)]; return {f.x, f.z, f.yaw}; }

 private:
  struct Drive { double a, b; V3 p; double share, pow, J; bool set; };
  struct Boat {
    V3 com, v, w;                // 重心位置、速度、角速度
    Quat q;
    double y0 = 0, xs = 0, vs = 0, rock = 0;
    BoatMode mode = BoatMode::Moor;
    bool started = false;
    std::vector<Drive> drives;
    BoatCtl c;
  };
  struct Floater { double x, z, yaw, vx, vz, w; FloaterInit it; };

  void forces(Boat& b, double tau, double h, double tEnd, V3& F, V3& T);
  void stepFloaters(double h);

  std::vector<Boat> boats_;
  std::vector<Floater> floats_;
  std::vector<double> hull_;     // 船身吃水线的轮廓（x, z 交替，逆时针）
  double radius_ = 0.5, bankA_ = -25, bankB_ = 30;
};

} // namespace jmc
