// The spectators on the south bank. Unreal supplies the models in JmcScreen.
// Standing men use the steersman's loop and matching fist cheer without an oar.
// The women use one recording of 59 pictures (clothes/bank.py): 0..24 watching (a loop, its first moment again at the end), 25..37 the arm goes up, 38..58 waving (a loop). The arm comes down the same way backwards.
// A longer recording of 87 goes on with 59..69 both hands up, 70..86 clapping (a loop of two claps). Without it (recorded()) women wave instead of clapping.
#pragma once
#include "JmcMath.h"
#include <vector>

namespace jmc {

class Stage;

struct Onlooker {
  V3 at; double yaw = 0;                              // feet, facing the lake (+z), positive toward the finish (+x)
  int kind = 0, coat = 0;                             // which face and outfit in this group
  double size = 1, seed = 0;
  double watch = 0, other = 0, share = 0, look = 0;   // two places in the recording 0..1 and how much of the second; head turn in radians
  enum class Do { Watch, Up, Wave, Down } now = Do::Watch;
  double until = 0, breath = 0, x = 0; bool joy = false; int times = 0;
  int pair = 0;                                      // paired spectators share a clock and take turns nodding
  double nod = 0;                                    // downward pitch, radians
  bool clap = false;                                  // this time she claps instead
  bool waving() const { return now == Do::Wave && !clap; }
  bool clapping() const { return now == Do::Wave && clap; }
  bool man = false;                                   // a standing visitor, in the steersman's fitted body and motion
  bool seller = false;                                // stands behind a stall, looks at the people on the road, calls them over now and then
};

class Bank {
 public:
  static constexpr double LAST = 59, WATCH = 24, UP0 = 25, UP = 12, WAVE0 = 38, WAVE = 20, LONG = 87, HANDS0 = 59, HANDS = 10, CLAP0 = 70, CLAP = 16;          // pictures
  static constexpr double T_WATCH = 4, T_WAVE = 2.5, T_UP = 1.15, T_IN = 0.25, T_HANDS = 0.8, T_CLAP = 0.72;                      // s: one loop each, the way up, from breathing into it
  Bank();
  void update(const Stage& s, double t, double dt);
  void recorded(double pictures) { last_ = pictures >= LONG ? LONG : LAST; }          // how long the recording in the game's files is
  double last() const { return last_; }
  const std::vector<Onlooker>& people() const { return people_; }
  static V3 post(int i);                              // foot of a lantern post with people round it
  static int posts();
  static int nearest(double x);
  static int watchers();                              // so many of people() stand by the lanterns; the sellers come after them
 private:
  double last_ = LAST;
  std::vector<Onlooker> people_;
};

} // namespace jmc
