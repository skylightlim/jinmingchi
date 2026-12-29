// 弹簧骨：抹额后面两条飘带、腰带前面两个垂头。算法同网页版用的 three-vrm-springbone（VRM 弹簧骨），在世界坐标里一节一节算：
// 尾巴带着惯性往前走，被拉回骨头本来的方向，再往下坠；碰到球就推开；骨头转过去指着它。
// 每秒 60 步时和网页版分毫不差；别的帧率按时间折算，飘起来一样快。坐标系左手右手都行（只用到向量加减和转动），长度是米。
#pragma once
#include "JmcMath.h"

namespace jmc {

struct Ball { V3 at; double r = 0; };                                  // 头、颈、大腿：世界坐标
struct Place { V3 at; Quat rot; double scale = 1; V3 out(const V3& p) const { return at + rot.rotate(p * scale); } };

struct SpringSet { double hit, stiff, grav, drag; };
inline constexpr SpringSet BAND{0.012, 0.30, 0.8, 0.32}, SASH{0.012, 0.45, 1.1, 0.32};
struct Knob { const char* bone; double r, y; };                       // 挡着它们的球：挂在哪根骨头上、沿骨头往上多远
inline constexpr Knob HEAD_KNOBS[] = {{"head", 0.10, 0.09}, {"neck", 0.06, 0.04}}, LAP_KNOBS[] = {{"thigh.L", 0.08, 0.10}, {"thigh.L", 0.075, 0.26}, {"thigh.R", 0.08, 0.10}, {"thigh.R", 0.075, 0.26}};

struct Spring {                                                        // 一节骨头
  V3 at, child; Quat rest;                                             // 在父骨坐标里的位置、转角；尾巴在自己坐标里的位置
  SpringSet set{0, 1, 0, 0.4};
  void still(const Place& up);                                         // 停在本来的样子
  Quat step(const Place& up, const Ball* balls, int n, double dt);     // up：父骨此刻在哪；返回这一节现在的转角（父骨坐标里）
  V3 tail, prev;
  double was = 0;
};

} // namespace jmc
