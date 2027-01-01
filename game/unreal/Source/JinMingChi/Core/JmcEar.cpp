#include "JmcEar.h"
#include <algorithm>
#include <cmath>

namespace jmc {
namespace ear {
static constexpr double LOW = 150, HIGH = 700;  // Hz: lower, a drum rings on into the next hit; higher, the crowd drowns it (30 settings compared, 28 Dec)
static constexpr double SMOOTH = 0.004;         // s
static constexpr double RISE = 2.0;             // a hit is at least this much louder than the moment before it
static constexpr double OVER = 3.5;             // ... than what is always there
static constexpr double SHARE = 0.22;           // ... and at least this part of the last hits
static constexpr double QUIET = 0.0015;         // below this nothing counts
static constexpr double FORGET = 0.00012;       // per ms: how fast the last hits are forgotten (half in 6 s)
static constexpr int PEAK = 24;                 // ms from the trigger to the top
static constexpr double EARLIER = 0.004;        // s: what filter and smoothing add, measured in ear_test
} // namespace ear

double Ear::Biquad::run(double v) { const double y = b0 * v + z1; z1 = b1 * v - a1 * y + z2; z2 = b2 * v - a2 * y; return y; }
void Ear::Biquad::set(bool high, double hz, double rate) {
  const double w = 2 * 3.141592653589793 * hz / rate, c = std::cos(w), al = std::sin(w) / std::sqrt(2.0), a0 = 1 + al;
  b1 = (high ? -(1 + c) : 1 - c) / a0; b0 = b2 = std::fabs(b1) / 2; a1 = -2 * c / a0; a2 = (1 - al) / a0; z1 = z2 = 0;
}

void Ear::reset() { const double v = minimum_; *this = Ear(); minimum_ = v; }

const std::vector<Hit>& Ear::feed(const float* x, int n, int rate, double from) {
  out_.clear();
  if (rate < 8000 || rate > 400000) return out_;
  if (rate != rate_) { reset(); rate_ = rate; hp_.set(true, ear::LOW, rate); hp2_.set(true, ear::LOW, rate); lp_.set(false, ear::HIGH, rate); lp2_.set(false, ear::HIGH, rate); }
  const double k = 1 - std::exp(-1 / (ear::SMOOTH * rate));
  for (int i = 0; i < n; i++) {
    const double in = std::isfinite(x[i]) ? std::max(-1.0, std::min(1.0, static_cast<double>(x[i]))) : 0, v = lp2_.run(lp_.run(hp2_.run(hp_.run(in))));
    env_ += k * (v * v - env_);
    acc_ += 1000.0 / rate;
    if (acc_ >= 1) { acc_ -= 1; step(from + static_cast<double>(i) / rate); }
  }
  return out_;
}

// once every millisecond
void Ear::step(double t) {
  now_ = std::sqrt(std::max(0.0, env_)); head_ = (head_ + 1) % KEEP; hist_[head_] = now_; filled_ = std::min(filled_ + 1, KEEP);
  floor_ = std::max(1e-5, floor_ * (now_ > floor_ ? 1.0006 : 0.9988));             // settles where a third of the time is louder
  loud_ *= 1 - ear::FORGET;
  if (filled_ < 80) return;
  if (hold_ < 0) {
    double b = 0; for (int q = 14; q <= 60; q++) b = std::max(b, past(q));
    if (t - last_ < GAP || now_ < ear::QUIET || now_ < b * ear::RISE || now_ < floor_ * ear::OVER || now_ < loud_ * ear::SHARE) return;
    hold_ = 0; before_ = b; peak_ = now_;
  } else {
    peak_ = std::max(peak_, now_);
    if (++hold_ < ear::PEAK) return;
    // back to where it left the ground: a fifth of the way up
    const double line = before_ + 0.2 * (peak_ - before_); int q = hold_; while (q < 70 && past(q) > line) q++;
    hold_ = -1; if (peak_ * 2 < minimum_) return;
    last_ = t - q * 0.001 - ear::EARLIER; loud_ = std::max(peak_, loud_ * 0.7 + peak_ * 0.3);
    out_.push_back({last_, std::min(1.0, peak_ * 2)});
  }
}

} // namespace jmc
