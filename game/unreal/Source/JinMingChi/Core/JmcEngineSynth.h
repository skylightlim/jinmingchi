// 舷外马达（二冲程，一圈点火一次）的声音，同 src/engine-worklet.js：每次点火一下带噪声的短脉冲，激励四只共振器，再软削波。
// 怠速时一下一下分得开（突突突），转速高了连成一片（呜——）。
#pragma once
#include "JmcMath.h"

namespace jmc {

class EngineSynth {
 public:
  explicit EngineSynth(double sampleRate, uint32_t seed = 1);
  double rpm = 1100, load = 0.3, miss = 0.02, gain = 0;   // 转速、油门（越大越冲）、熄火概率、音量；每 128 帧读一次
  void render(float* out, int n);                         // 单声道，覆盖写；n 不超过 128 时和网页版逐个采样一样
  double level() const { return g_; }

 private:
  struct Res {                                            // 两极带通共振器
    double b0 = 0, b2 = 0, a1 = 0, a2 = 0, x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    void set(double f, double q, double sr);
    double run(double x) { const double y = b0 * x + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = x; y2 = y1; y1 = y; return y; }
  };
  double rnd() { seed_ = seed_ * 1664525u + 1013904223u; return seed_ / 4294967296.0; }

  double sr_, ph_, amp_ = 0, pt_ = 1, g_ = 0, lp_ = 0;
  uint32_t seed_;
  Res r_[4];
};

} // namespace jmc
