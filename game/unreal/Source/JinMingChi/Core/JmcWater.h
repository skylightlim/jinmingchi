// 会动的湖面：深水波按真实的色散关系（ω² = g·k）逐帧精确推进，船身、桨叶把水压下去，波浪自己长出来——
// 船后的人字浪（开尔文尾迹）、船头的浪、桨窝的圈都是算出来的，不是贴图。另有一层白沫：桨下、船侧、马达后面生出来，慢慢散掉。
// 网格跟着船队走（沿赛道 112 m × 横贯两岸 56 m，22 cm 一格）。Unreal 把 field() 传成一张贴图给水面材质：高度、两个方向的坡度、白沫。
#pragma once
#include "JmcMath.h"
#include <complex>
#include <vector>

namespace jmc {

class Stage;
struct Boat;

class WaterField {
 public:
  static constexpr int NX = 512, NZ = 256;
  static constexpr double CELL = 0.22, Z0 = 2.5 - NZ * CELL / 2;   // 中线在两岸（−25、30）正中
  struct Texel { float h, dx, dz, foam; };                          // 高度（米）、∂h/∂x、∂h/∂z、白沫 0..1

  WaterField();
  void update(const Stage& s, double dt);                           // 每帧：船、桨、马达 → 压力和白沫 → 推进
  double x0() const { return x0_; }                                 // 第 0 列的世界 x（总是 CELL 的整数倍）
  const std::vector<Texel>& field() const { return out_; }          // 一行 NX 个，共 NZ 行
  double height(double x, double z) const;                          // 双线性；网格外是 0

  // 底层（测试、别的水花用）
  void push(double x, double z, double rx, double rz, double yaw, double depth, double dt);   // 一块椭圆形的压力，等于把水压下 depth 米
  void splash(double x, double z, double r, double depth);          // 一下子把水推开（桨叶入水、水滴落下）
  void foam(double x, double z, double r, double amount);
  void step(double dt);
  void scrollTo(double centerX);
  double energy() const;                                            // 每平方米的波浪能（÷ρ）：没有外力时只减不增

 private:
  using C = std::complex<float>;
  void fft(bool inverse);
  static void columns(std::vector<float>& re, std::vector<float>& im, int n, int stride, bool inverse, std::vector<float>& sr, std::vector<float>& si);

  double x0_ = -NX * CELL / 2, t_ = 0;
  std::vector<float> h_, p_, pr_, foam_, foam2_;                    // 高度、速度势、压力（已乘 dt）、白沫
  std::vector<float> re_, im_, tr_, ti_, sr_, si_, w_, k_, edge_;
  std::vector<Texel> out_;
  struct Blade { double x = 0, z = 0; bool in = false; };
  Blade blades_[16];
};

// 湖面材质要知道船在哪、怎么斜着，才好把船舱里的水挖掉：中心、朝向，船身平面在这一点多高、往船头和往右舷（+z）各抬多少（每米）
struct HullCut { double x, z, yaw, y, rise, bank; };
HullCut hullCut(const Boat& b);

} // namespace jmc
