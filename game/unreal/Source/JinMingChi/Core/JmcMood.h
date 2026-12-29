// What a face does by itself, moment to moment: it blinks, the eyes jump from one thing to the next, it strains with the stroke, it breaks into a smile after a win.
// Only numbers 0..1; Unreal hands them to Epic's facial controls (JmcAnim.cpp, UJmcFace).
#pragma once
#include "JmcMath.h"

namespace jmc {

struct Mood {
  double lids = 0;                    // 0 open, 1 closed
  double lookX = 0, lookY = 0;        // eyes to his left / up, -1..1
  double effort = 0;                  // brows down, teeth together, cheeks up
  double smile = 0, laugh = 0;        // corners of the mouth and cheeks; mouth open
  double air = 0;                     // lips parted, breathing
  double shout = 0;                   // mouth wide open: the crew after a win
};

class Face {
 public:
  explicit Face(double seed = 0);
  // effort, smile, shout: what is asked for now, 0..1. Everybody follows in their own time
  void update(double dt, double effort, double smile, double shout = 0);
  const Mood& now() const { return m_; }
  int blinks() const { return blinks_; }

 private:
  double u() { return rnd_.next(); }
  Rng rnd_;
  Mood m_;
  double slow_, wide_;                // how long before he smiles, how broadly
  double t_ = 0, blinkIn_, blinkAt_ = -1, gazeIn_ = 0, toX_ = 0, toY_ = 0, glad_ = 0, cryIn_ = 0, cry_ = 0;
  bool twice_ = false;
  int blinks_ = 0;
};

} // namespace jmc
