#include "JmcMood.h"
#include <algorithm>
#include <cmath>

namespace jmc {

static constexpr double SHUT = 0.07, HOLD = 0.03, OPEN = 0.16;      // s: a blink closes faster than it opens
static double ease(double x) { x = std::clamp(x, 0.0, 1.0); return x * x * (3 - 2 * x); }
static double follow(double a, double to, double rate, double dt) { return a + (to - a) * (1 - std::exp(-rate * dt)); }

Face::Face(double seed) : rnd_(static_cast<uint32_t>(std::fabs(seed) * 7919.0) + 17u) {
  for (int i = 0; i < 4; i++) u();
  slow_ = 0.05 + 0.75 * u(); wide_ = 0.72 + 0.28 * u(); blinkIn_ = 0.4 + 4 * u(); gazeIn_ = u();
}

void Face::update(double dt, double effort, double smile, double shout) {
  dt = std::clamp(dt, 0.0, 0.1); t_ += dt;
  // blinks: every two to six seconds, now and then two in a row
  if (blinkAt_ < 0 && (blinkIn_ -= dt) <= 0) { blinkAt_ = t_; blinks_++; }
  double lids = 0;
  if (blinkAt_ >= 0) {
    const double a = t_ - blinkAt_;
    lids = a < SHUT ? ease(a / SHUT) : a < SHUT + HOLD ? 1 : 1 - ease((a - SHUT - HOLD) / OPEN);
    if (a >= SHUT + HOLD + OPEN) { blinkAt_ = -1; lids = 0; twice_ = !twice_ && u() < 0.15; blinkIn_ = twice_ ? 0.08 : 1.9 + 4.1 * u(); }
  }
  m_.lids = lids;
  // eyes: they rest on something, then jump; a wide jump brings a blink with it
  if ((gazeIn_ -= dt) <= 0) {
    const double x = (2 * u() - 1) * 0.30, y = (2 * u() - 1) * 0.12 - 0.02;
    if (std::fabs(x - toX_) > 0.33 && blinkAt_ < 0 && blinkIn_ < 2.5) blinkIn_ = 0;
    toX_ = x; toY_ = y; gazeIn_ = 0.5 + 2.1 * u() * u();
  }
  m_.lookX = follow(m_.lookX, toX_, 45, dt); m_.lookY = follow(m_.lookY, toY_, 45, dt);
  // strain comes with the pull and lets go slower; whoever smiles does not strain
  smile = std::clamp(smile, 0.0, 1.0); glad_ = smile > 0.05 ? glad_ + dt : 0;
  const double want = glad_ > slow_ ? wide_ * smile : 0;
  m_.smile = follow(m_.smile, want, want > m_.smile ? 5.5 : 1.6, dt);
  m_.laugh = m_.smile * (0.45 + 0.35 * std::sin(t_ * 2.3 + slow_ * 9) * std::sin(t_ * 0.9 + wide_ * 7));
  // shouts come one after the other, with a breath between, each of its own length and loudness
  shout = std::clamp(shout, 0.0, 1.0);
  if (shout <= 0 || glad_ <= 0.5 * slow_) { cry_ = 0; cryIn_ = 0; }
  else if ((cryIn_ -= dt) <= 0) { if (cry_ > 0) { cry_ = 0; cryIn_ = 0.12 + 0.40 * u(); } else { cry_ = 0.55 + 0.45 * u(); cryIn_ = 0.35 + 0.80 * u(); } }
  m_.shout = follow(m_.shout, cry_ * shout, cry_ > 0 ? 15 : 9, dt);
  effort = std::clamp(effort, 0.0, 1.0) * (1 - m_.smile);
  m_.effort = follow(m_.effort, effort, effort > m_.effort ? 9 : 4, dt);
  m_.air = follow(m_.air, 0.2 + 0.5 * effort, 1.2, dt);
}

} // namespace jmc
