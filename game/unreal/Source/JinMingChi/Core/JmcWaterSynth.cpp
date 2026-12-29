#include "JmcWaterSynth.h"

namespace jmc {

WaterSynth::WaterSynth(double sampleRate, uint32_t seed, int maxBubbles, int maxGrains)
    : sr_(sampleRate), maxB_(static_cast<size_t>(maxBubbles)), maxN_(static_cast<size_t>(maxGrains)), misc_(seed) {
  bub_.reserve(maxB_); nz_.reserve(maxN_);
}

double WaterSynth::noise() {
  uint32_t x = x_;
  x ^= x << 13; x ^= x >> 17; x ^= x << 5;
  x_ = x;
  return static_cast<int32_t>(x) / 2147483648.0;
}

// 一个气泡。r 半径（毫米），a 振幅
void WaterSynth::bubble(int64_t t0, double r, double a, double pan, double lp) {
  const double f = 3000 / r, d = 0.13 * f + 0.0072 * std::pow(f, 1.5);
  if (bub_.size() >= maxB_ || f > sr_ * 0.45) return;
  const double fl = f / lp, amp = a / std::sqrt(1 + fl * fl), p = (clampd(pan, -1, 1) + 1) * kPi / 4;
  bub_.push_back({t0, 0, 0, kTau * f / sr_, 0.1 * d / sr_, std::exp(-d / sr_), amp, amp * 1e-4, std::cos(p), std::sin(p)});
}

// 一段噪声
void WaterSynth::grain(int64_t t0, const GrainDef& g) {
  if (nz_.size() >= maxN_) return;
  const double w = kTau * clampd(g.f, 20, sr_ * 0.45) / sr_, cs = std::cos(w), al = std::sin(w) / (2 * g.q), a0 = 1 + al;
  Grain z{};
  if (g.kind == Kind::Band) { z.b0 = al / a0; z.b1 = 0; z.b2 = -al / a0; }
  else { z.b0 = (1 + cs) / 2 / a0; z.b1 = -(1 + cs) / a0; z.b2 = z.b0; }
  const double p = (clampd(g.pan, -1, 1) + 1) * kPi / 4;
  const auto rnd = [](double v) { return static_cast<int>(std::floor(v + 0.5)); };
  z.t0 = t0; z.hann = g.hann; z.len = g.hann ? rnd(g.len * sr_) : rnd(g.att * sr_) + rnd(g.tau * sr_ * 9.2);
  z.att = std::max(1, rnd(g.att * sr_)); z.kd = std::exp(-1 / (g.tau * sr_)); z.e = 1; z.amp = g.amp;
  z.a1 = -2 * cs / a0; z.a2 = (1 - al) / a0; z.c = 1 - std::exp(-kTau * std::min(g.lp, sr_ * 0.45) / sr_);
  z.gl = std::cos(p); z.gr = std::sin(p);
  z.amw = kTau * g.amHz / sr_; z.amd = g.amDepth; z.amp0 = misc_.next() * kTau;
  nz_.push_back(z);
}

// 取随机数的先后和 water-synth.js 完全一样（所以下面有些临时变量看着多余：C++ 不保证函数参数从左到右算）
void WaterSynth::add(const PaddleSound& ev, int64_t frame) {
  Rng R(ev.seed);
  const double g = ev.gain, pan = ev.pan, lp0 = ev.lp, lp = std::min(lp0, 9000.0), size = ev.size, depth = ev.depth, bright = ev.bright;
  const double pw = clampd(ev.power, 0.3, 1.3), mess = clampd(ev.mess, 0, 1);
  const auto at = [&](double s) { return frame + static_cast<int64_t>(std::floor(s * sr_ + 0.5)); };
  const auto sp = [&] { return pan + (R.next() - 0.5) * 0.25; };
  const auto u = [&](double a, double b) { return a + (b - a) * R.next(); };
  const auto bub = [&](double t0, double t1, double r0, double r1, double rs, double amp, double lpf) {
    const double t = u(t0, t1), r = u(r0, r1) * rs, p = sp();
    bubble(at(t), r, amp, p, lpf);
  };
  // 一团气泡：半径按 r^-β 分布（小的多），时刻集中在前头
  const auto cloud = [&](int n, double r0, double r1, double beta, double t0, double tm, double tmax, double amp) {
    const double e = 1 - beta, A = std::pow(r0, e), Bv = std::pow(r1, e);
    for (int i = 0; i < n; i++) {
      const double r = std::pow(A + R.next() * (Bv - A), 1 / e) * size, t = std::min(tmax, t0 - std::log(1 - R.next() * 0.999) * tm);
      const double a = amp * g * std::pow(r, 0.75) * u(0.4, 1.1), p = sp();
      bubble(at(t), r, a, p, lp0);
    }
  };
  const auto round = [](double v) { return static_cast<int>(std::floor(v + 0.5)); };
  if (!ev.exit) {
    // 叶面拍水：闷的一下 + 水体的低频「嗵」
    grain(at(0), {.f = 780 / std::sqrt(size) * u(0.85, 1.15), .q = 0.8, .att = 0.0006, .tau = 0.007 + 0.006 * mess, .amp = 0.5 * g * pw * std::sqrt(depth), .pan = sp(), .lp = lp});
    grain(at(0.001), {.f = 195 / size * u(0.9, 1.1), .q = 1.1, .att = 0.0015, .tau = 0.018, .amp = 0.55 * g * pw * depth, .pan = pan, .lp = lp});
    // 溅起的水花：高频沙沙
    grain(at(0.002), {.f = 3400 * bright * u(0.85, 1.2), .q = 0.55, .att = 0.0015, .tau = 0.028 + 0.04 * mess, .amp = 0.16 * g * bright * (0.55 + 0.9 * mess) * pw, .pan = sp(), .lp = lp});
    // 水珠落回：细碎脆响，头一百多毫秒
    const int nd = round((4 + 14 * mess + 4 * R.next()) * pw * bright);
    for (int i = 0; i < nd; i++) {
      const double t = 0.02 + 0.16 * std::pow(R.next(), 1.6) * (1 + mess);
      grain(at(t), {.kind = Kind::High, .f = u(3200, 7000), .q = 0.7, .att = 0.0001, .tau = u(0.0006, 0.002), .amp = u(0.05, 0.14) * g * bright, .pan = sp(), .lp = lp});
    }
    // 气穴收口：一两个大气泡「咕咚」
    if (R.next() < clampd(0.5 + 0.45 * depth * pw, 0, 1)) {
      bub(0.012, 0.045, 7, 13, size * std::sqrt(depth), 0.32 * g * pw, lp);
      if (R.next() < 0.6) bub(0.035, 0.09, 3.5, 7, size, 0.2 * g * pw, lp);
    }
    // 卷进去的一团气泡
    cloud(round((10 + 16 * pw + 10 * mess) * (0.75 + 0.35 * depth)), 0.45, 5.5, 1.9, 0.004, 0.045, 0.24, 0.055 * pw);
    // 拉桨：水流过桨叶呼呼响（带通噪声 + 湍流），水体低频涌动，漩涡气泡
    const double pull = u(0.26, 0.32);
    grain(at(0.02), {.f = 360 / std::pow(size, 0.3) * u(0.85, 1.2), .q = 0.65, .hann = true, .len = pull, .amp = 0.12 * g * pw, .pan = sp(), .lp = lp, .amHz = u(10, 17), .amDepth = 0.5});
    grain(at(0.03), {.f = 150 * u(0.9, 1.15), .q = 0.9, .hann = true, .len = pull * 0.9, .amp = 0.13 * g * pw * depth, .pan = pan, .lp = lp, .amHz = u(5, 8), .amDepth = 0.35});
    const int nv = round(u(3, 8) * pw);
    cloud(nv, 1.4, 4.5, 1.5, 0.07, 0.09, 0.33, 0.045 * pw);
  } else {
    // 桨叶上的水哗地流下 + 水膜撕开的嘶声
    grain(at(0), {.f = 1900 * bright * u(0.85, 1.15), .q = 0.8, .att = 0.006, .tau = 0.05, .amp = 0.2 * g * pw * (0.7 + 0.6 * mess), .pan = sp(), .lp = lp});
    grain(at(0.004), {.f = 4800, .q = 0.6, .hann = true, .len = u(0.07, 0.11), .amp = 0.06 * g * bright * pw, .pan = sp(), .lp = lp});
    // 桨叶离水时吸进去的一个气泡
    if (R.next() < 0.45) bub(0, 0.02, 3, 6, size, 0.14 * g * pw, lp);
    // 水珠一滴一滴落回：越往后越稀、越轻
    const int nd = round((9 + 12 * pw) * (0.75 + 0.45 * bright) * u(0.8, 1.2));
    for (int i = 0; i < nd; i++) {
      const double t = 0.03 + 0.6 * std::pow(R.next(), 1.9), fade = 1 - t / 0.8;
      grain(at(t), {.kind = Kind::High, .f = u(2800, 6200), .q = 0.7, .att = 0.0001, .tau = u(0.0005, 0.0016), .amp = u(0.03, 0.09) * g * fade, .pan = sp(), .lp = lp});
      if (R.next() < 0.5) { const double r = u(0.35, 1.5), a = u(0.045, 0.11) * g * fade, p = sp(); bubble(at(t + 0.002), r, a, p, lp); }
      else if (R.next() < 0.12) { const double r = u(1.6, 3) * size, p = sp(); bubble(at(t + 0.002), r, 0.07 * g * fade, p, lp); }
    }
  }
}

void WaterSynth::render(float* L, float* Rt, int64_t f0, int n) {
  const int64_t f1 = f0 + n;
  for (size_t j = bub_.size(); j-- > 0;) {
    Bubble& b = bub_[j];
    if (b.t0 >= f1) continue;
    double k = b.n, ph = b.ph, e = b.e;
    for (int i = static_cast<int>(std::max<int64_t>(0, b.t0 - f0)); i < n; i++) {
      ph += b.w0 * (1 + b.ch * k);
      const double y = e * std::sin(ph);
      L[i] = static_cast<float>(L[i] + y * b.gl); Rt[i] = static_cast<float>(Rt[i] + y * b.gr);
      e *= b.k; k++;
    }
    b.n = k; b.ph = ph; b.e = e;
    if (e < b.stop) { bub_[j] = bub_.back(); bub_.pop_back(); }
  }
  for (size_t j = nz_.size(); j-- > 0;) {
    Grain& z = nz_[j];
    if (z.t0 >= f1) continue;
    int k = z.n;
    for (int i = static_cast<int>(std::max<int64_t>(0, z.t0 - f0)); i < n && k < z.len; i++, k++) {
      const double x = noise(), y = z.b0 * x + z.b1 * z.x1 + z.b2 * z.x2 - z.a1 * z.y1 - z.a2 * z.y2;
      z.x2 = z.x1; z.x1 = x; z.y2 = z.y1; z.y1 = y;
      double env;
      if (z.hann) { const double s = std::sin(kPi * k / z.len); env = s * s; }
      else if (k < z.att) env = static_cast<double>(k) / z.att;
      else { env = z.e; z.e *= z.kd; }
      if (z.amw != 0) env *= 1 - z.amd * (0.5 + 0.5 * std::sin(z.amp0 + z.amw * k));
      z.z += z.c * (y - z.z);
      const double o = z.z * env * z.amp;
      L[i] = static_cast<float>(L[i] + o * z.gl); Rt[i] = static_cast<float>(Rt[i] + o * z.gr);
    }
    z.n = k;
    if (k >= z.len) { nz_[j] = nz_.back(); nz_.pop_back(); }
  }
}

} // namespace jmc
