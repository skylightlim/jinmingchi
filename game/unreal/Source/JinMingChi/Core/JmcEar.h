// The ear for a real drum (-drum=real): finds the drum's hits in the sound of a microphone and says when each one landed.
// Only the low, sudden part of the sound counts, so voices, clapping and the loudspeakers do not. No engine types: tested with recordings in Tests/ear_test.cpp.
#pragma once
#include <vector>

namespace jmc {

struct Hit { double at = 0, loud = 0; };   // at: on the clock of feed()'s "from"; loud: height of the low sound, 0..1

class Ear {
 public:
  static constexpr double GAP = 0.42;      // two hits closer than this are one (at most about 140 a minute)
  static constexpr double WAIT = 0.03;     // a hit is reported this long after it landed

  // mono samples; from: time of the first one. Returns the hits that became certain in this piece
  const std::vector<Hit>& feed(const float* x, int n, int rate, double from);
  double level() const { return now_; }    // low sound right now, for a meter
  double noise() const { return floor_; }  // what is always there
  void reset();
  void minimum(double level) { minimum_ = level; }  // same units as Hit::loud

 private:
  struct Biquad { double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, z1 = 0, z2 = 0; double run(double v); void set(bool high, double hz, double rate); };
  static constexpr int KEEP = 256;         // milliseconds remembered
  double past(int ms) const { return hist_[(head_ - ms + KEEP * 2) % KEEP]; }
  void step(double t);

  Biquad hp_, hp2_, lp_, lp2_;
  std::vector<Hit> out_;
  double hist_[KEEP] = {}, env_ = 0, now_ = 0, floor_ = 1e-4, loud_ = 0, acc_ = 0, last_ = -1e9, before_ = 0, peak_ = 0;
  double minimum_ = 0;
  int rate_ = 0, head_ = 0, filled_ = 0, hold_ = -1;
};

} // namespace jmc
