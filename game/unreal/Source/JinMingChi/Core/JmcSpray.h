// 飞起来的小东西：桨带起的水珠和水雾、船头溅的水、马达的烟、摊子的热气、烟花。只算每一粒此刻在哪、多大、多亮，Unreal 用实例化网格一次画完。
// 水珠按真的空气阻力飞（大的飞得远、小的很快停住化成雾），落回湖面会再推一下水（WaterField）。
#pragma once
#include "JmcCrowd.h"
#include "JmcStage.h"
#include "JmcWater.h"
#include <vector>

namespace jmc {

struct Mote {
  enum class Kind : uint8_t { Drop, Mist, Smoke, Spark } kind = Kind::Drop;   // 水珠（实心小球）、水雾、烟和热气（软团）、火花（拖尾的亮线）
  V3 pos, vel;
  float size = 0.01f, alpha = 1, r = 1, g = 1, b = 1;     // 直径（米）；颜色是线性的，火花可以大于 1
  float trail = 0;                                        // 火花的尾巴 = 过去这么多秒走过的路
  float age = 0, life = 1, size0 = 0, grow = 0, alpha0 = 1, drag = 0, grav = 1, twinkle = 0;
};
struct Glare { V3 pos; float r, g, b, power; };           // 烟花照亮湖面、两岸的那一下（坎德拉）

class Spray {
 public:
  explicit Spray(uint32_t seed) : rnd_(seed) { motes_.reserve(MAX); }
  static constexpr size_t MAX = 14000;
  static constexpr double RISE = 0.9;                     // 火流星升到顶要多久
  void flash(const V3& p);                                // 相机闪光灯闪一下
  void update(const Stage& s, const std::vector<Event>& ev, const std::vector<Emitter>* steam, WaterField* water, double dt);
  const std::vector<Mote>& motes() const { return motes_; }
  const std::vector<Glare>& glares() const { return glares_; }

 private:
  Mote* add(Mote::Kind k, const V3& p, const V3& v, double life, double size);
  void blade(const Event& e, const Stage& s);
  void burst(const V3& p, int color, int team);
  double u() { return rnd_.next(); }
  double s1() { return 2 * rnd_.next() - 1; }
  V3 ball();
  struct Shell { V3 from, to; double t = 0; int color = 0, team = 0; bool gone = false; };
  struct Late { V3 pos; double t; };
  struct Flash { V3 pos; float r, g, b; double t; float power = 5200, up = 0.06f, fade = 0.42f, end = 2; };
  Rng rnd_;
  std::vector<Mote> motes_;
  std::vector<Shell> shells_;
  std::vector<Late> late_;
  std::vector<Flash> flash_;
  std::vector<Glare> glares_;
};

} // namespace jmc
