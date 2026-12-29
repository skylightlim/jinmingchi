// 桨入水、出水的声音，按物理模型逐个采样合成，同 src/water-synth.js（同样的种子出同样的波形，Tests 里逐个采样对过）。
// 水声几乎全是气泡：半径 r 的气泡以 3/r Hz「咕」地振一下（明纳尔特共振），小的脆、大的闷，往上浮时音高略升。
// 一桨分入水（拍水、溅花、气穴收口的「咕咚」、一团小气泡、拉桨的水流）和出水（水哗地流下、水珠一滴一滴落回）。
#pragma once
#include "JmcMath.h"
#include <cstdint>
#include <vector>

namespace jmc {

struct PaddleSound {
  bool exit = false;          // 入水 / 出水
  double gain = 1, pan = 0;
  double lp = 18000;          // 远处的高频衰减（Hz）
  double size = 1, depth = 1, bright = 1;   // 这位桨手的“嗓子”：桨叶大小、入水深浅、水花多少
  double power = 1, mess = 0.2;             // 这一桨的力度、乱不乱
  uint32_t seed = 1;
};

class WaterSynth {
 public:
  explicit WaterSynth(double sampleRate, uint32_t seed = 1, int maxBubbles = 768, int maxGrains = 192);
  void add(const PaddleSound& ev, int64_t frame);                      // 从这一帧开始响
  void render(float* left, float* right, int64_t frame0, int n);       // 把 [frame0, frame0+n) 加进去
  int busy() const { return static_cast<int>(bub_.size() + nz_.size()); }

 private:
  struct Bubble { int64_t t0; double n, ph, w0, ch, k, e, stop, gl, gr; };
  enum class Kind { Band, High };
  struct GrainDef {
    Kind kind = Kind::Band;
    double f = 1000, q = 0.7;
    bool hann = false;          // false：起音 att 秒、按 tau 秒衰减；true：len 秒内先强后弱
    double att = 0.001, tau = 0.02, len = 0.2, amp = 0.1, pan = 0, lp = 20000, amHz = 0, amDepth = 0;
  };
  struct Grain { int64_t t0; int n, len, att; bool hann; double kd, e, amp, b0, b1, b2, a1, a2, x1, x2, y1, y2, c, z, gl, gr, amw, amd, amp0; };

  double noise();
  void bubble(int64_t t0, double r, double a, double pan, double lp);
  void grain(int64_t t0, const GrainDef& g);

  double sr_;
  size_t maxB_, maxN_;
  uint32_t x_ = 0x2545f491u;
  Rng misc_;
  std::vector<Bubble> bub_;
  std::vector<Grain> nz_;
};

} // namespace jmc
