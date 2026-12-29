#include "JmcEngineSynth.h"

namespace jmc {

EngineSynth::EngineSynth(double sampleRate, uint32_t seed) : sr_(sampleRate) {
  Rng r(seed);
  ph_ = r.next();
  seed_ = static_cast<uint32_t>(r.next() * 1e9);
}

void EngineSynth::Res::set(double f, double q, double sr) {
  const double w = kTau * std::min(f, sr * 0.45) / sr, a = std::sin(w) / (2 * q), a0 = 1 + a;
  b0 = a / a0; b2 = -a / a0; a1 = -2 * std::cos(w) / a0; a2 = (1 - a) / a0;
}

void EngineSynth::render(float* out, int n) {
  const double f = std::max(1.0, rpm / 60), hi = clampd((rpm - 1500) / 4500, 0, 1);
  r_[0].set(95 + rpm * 0.012, 3.5, sr_);       // 排气管：低频的「噗」
  r_[1].set(230 + rpm * 0.04, 2.2, sr_);       // 机壳
  r_[2].set(1250 + rpm * 0.15, 3.0, sr_);      // 金属的「咔」
  r_[3].set(3200 + rpm * 0.3, 1.6, sr_);       // 进气和机械的嘶声
  const double tau = std::min(0.006, 0.45 / f);
  for (int i = 0; i < n; i++) {
    g_ += (gain - g_) * 0.0015;
    ph_ += (f * (1 + (rnd() - 0.5) * 0.04)) / sr_;
    if (ph_ >= 1) { ph_ -= 1; pt_ = 0; amp_ = rnd() < miss ? 0 : (0.72 + 0.28 * rnd()) * (0.55 + 0.45 * load); }
    const double e = amp_ * std::exp(-pt_ / tau) * (0.65 + 0.7 * rnd());
    pt_ += 1 / sr_;
    const double nz = rnd() * 2 - 1;
    double y = r_[0].run(e) * 1.9;
    y += r_[1].run(e) * 0.9;
    y += r_[2].run(e) * (0.25 + 0.35 * load);
    y += r_[3].run(nz * (0.03 + 0.06 * hi) * (0.4 + load));
    lp_ += (e - lp_) * 0.08; y += lp_ * 0.8;   // 一点直接的低频冲击
    y = std::tanh(y * (1.6 + 1.4 * load)) * 0.55;
    out[i] = static_cast<float>(y * g_);
  }
}

} // namespace jmc
