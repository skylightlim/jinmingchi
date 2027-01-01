// 镜头：一架无人机，同 src/scene3d.js 的 _director。不停在一个角度，按「机位」飞来飞去，每个机位几秒；换机位不硬切，从当前位置直接飞过去。
// 位置、看向点各是一个临界阻尼的弹簧，加上目标速度的前馈（跟拍运动的船不落后）；路远就先爬高；横向加速时略微侧倾；慢下来有一点点悬停的漂。
#pragma once
#include "JmcMath.h"
#include <string>
#include <vector>

namespace jmc {

class Stage;
struct RaceView;

struct CameraView {
  V3 pos{26, 3.6, 16}, look{4, 1.3, 0};
  double roll = 0;               // 侧倾（弧度，绕视线，向右为正转法同 three.js 的 rotateZ）
  double fov = 36;               // 竖直视角（度）
  double vx = 0.5, vy = 0.5;     // 看向点放在画面哪儿（0..1，从左、从上）
  double focus = 20;             // 对焦距离（米）
  double fstop = 4;              // 光圈：特写浅、全景深
  bool cut = false;              // 这一帧是硬切（运动模糊、时间累积要清掉）
  V3 right() const, up() const, forward() const;
  // 世界坐标 → 画面：x、y ∈ −1..1；返回 false = 在镜头背后
  bool project(const V3& p, double aspect, double& x, double& y) const;
};

class Drone {
 public:
  void update(const Stage& stage, const RaceView& st, double t, double dt);
  void cutNext() { cut_ = true; }
  const CameraView& view() const { return out_; }
  const std::string& shotName() const { return name_; }
  int shotTeam() const { return team_; }                   // 这个机位拍哪条船
  // 调试：一直停在某个机位（名字见 JmcDrone.cpp 的 SEQ）/ 固定位置
  struct Angle { const char* name; const char* label; bool follows; };
  static constexpr Angle ANGLES[] = {
      {"", "Auto", false}, {"wide", "Wide", false}, {"crew", "Crew", true},
      {"drum", "Drummer", true}, {"head", "Dragon", true}, {"chase", "Chase", false},
      {"top", "Overhead", false}, {"orbit", "Orbit", true}, {"crowd", "Crowd", false},
      {"market", "Market", false}, {"harbor", "Harbour", false}, {"finish", "Finish", false},
      {"skyline", "Skyline", false}, {"palace", "Bridge", false}, {"shore", "Shore", false}};
  bool following() const {
    for (const Angle& a : ANGLES) if (force_ == a.name) return a.follows;
    return false;
  }
  const std::string& held() const { return force_; }
  void force(const std::string& name, int team) { force_ = name; forceTeam_ = team; }
  void fixed(const V3& pos, const V3& look, bool followBoat, double fov = 38) { fixed_ = true; fixPos_ = pos; fixLook_ = look; fixFollow_ = followBoat; fixFov_ = fov; }
  void release() { fixed_ = false; force_.clear(); }

 private:
  struct Target { V3 pos, look; double fov = 38, vx = 0.5, vy = 0.5, fstop = 4; bool hasFocus = false; V3 focus; };
  struct Plan { std::string key, name; int team = 0; double dur = 1, w = 1.3; };
  Plan plan(const Stage& s, const RaceView& st, double t);
  void shot(const Stage& s, const RaceView& st, const Plan& p, double u, double t, Target& o) const;
  void fly(const Target& s, double w, double t, double dt);

  CameraView out_;
  V3 p_{26, 3.6, 16}, v_, l_{4, 1.3, 0}, lv_, tvp_, tvl_, pT_, lT_, vPrev_, acc_, f_{4, 1.3, 0};
  std::vector<double> rows_;                          // the lake: rows of lantern posts (z), 4 m high; the camera rises before it crosses one
  double roll_ = 0, fov_ = 36, vx_ = 0.5, vy_ = 0.5, fstop_ = 4, at_ = 0, next_ = 0, since_ = 0, x0_ = 0;
  std::string key_, mode_, name_, force_;
  Plan cur_;
  int i_ = -1, n_ = 0, team_ = 0, forceTeam_ = 0;
  bool hasT_ = false, cut_ = true, fixed_ = false, fixFollow_ = false;
  V3 fixPos_, fixLook_;
  double fixFov_ = 38;
};

} // namespace jmc
