#include "JmcBank.h"
#include "JmcStage.h"
#include <algorithm>
#include <cmath>
#include <iterator>

namespace jmc {

// lake/out/places.json: the lantern posts from x 42 on, ground height included; west of it the bank runs away from the course
static constexpr V3 POSTS[] = {{42.0, 2.24, -51.08}, {69.0, 2.23, -40.85}, {96.0, 2.25, -40.51}, {109.5, 2.23, -38.37}, {123.0, 2.23, -36.22}, {136.5, 2.24, -34.07}};
// They stand behind the lantern as seen from the lake: its light falls on their faces. No two of one kind side by side
struct Spot { int post; double dx, dz, yaw; int kind, coat; double size; };
static constexpr Spot SPOTS[] = {
    {0, -1.45, -1.55, 0.10, 0, 0, 1.00}, {0, 1.30, -1.35, -0.12, 2, 1, 0.985},
    {1, -1.95, -1.20, 0.18, 1, 0, 1.01}, {1, -1.15, -1.95, 0.05, 2, 2, 0.98}, {1, 1.55, -1.45, -0.15, 0, 1, 1.00},
    {2, -1.70, -1.60, 0.14, 2, 1, 0.99}, {2, -0.95, -2.10, -0.10, 0, 0, 1.00}, {2, 1.35, -1.25, -0.10, 1, 2, 1.015},
    {3, 1.40, -1.50, -0.08, 2, 0, 0.99}, {3, -1.35, -1.30, 0.16, 1, 1, 1.00},
    {4, -1.60, -1.35, 0.12, 0, 2, 1.01}, {4, 1.20, -1.70, 0.02, 2, 0, 0.985}, {4, 1.95, -1.05, -0.22, 1, 1, 1.00},
    {5, -1.90, -1.15, 0.05, 1, 0, 1.00}, {5, -1.05, -1.80, 0.12, 0, 1, 0.99}, {5, 1.30, -1.40, 0.10, 2, 2, 1.01}};

// Behind the stalls beside the race (lake/out/places.json, StallSugar x 53 to StallBing x 143): place and turn of the stall, degrees; back: so many metres behind its middle they stand, between the counter and the shelf (measured in the stalls' models)
struct Shop { double x, y, z, turn; int kind, coat; double size, back; };
static constexpr Shop SHOPS[] = {
    {53.473, 2.234, -54.670, 22.47, 1, 3, 0.99, 0.20}, {61.917, 2.234, -50.709, 25.60, 2, 4, 0.98, 0.00}, {75.348, 2.233, -49.769, -10.01, 0, 3, 1.00, 0.00}, {84.893, 2.234, -50.140, 5.77, 2, 3, 0.99, 0.25},
    {93.369, 2.230, -48.889, 9.03, 1, 4, 1.01, 0.20}, {101.569, 2.235, -47.586, 9.03, 0, 4, 0.985, 0.00}, {117.969, 2.237, -44.980, 9.03, 2, 4, 1.00, 0.20}, {126.169, 2.230, -43.677, 9.03, 1, 3, 0.99, 0.00}};

int Bank::watchers() { return static_cast<int>(std::size(SPOTS)); }
int Bank::posts() { return static_cast<int>(std::size(POSTS)); }
V3 Bank::post(int i) { return POSTS[std::clamp(i, 0, posts() - 1)]; }
int Bank::nearest(double x) { int b = 0; for (int i = 1; i < posts(); i++) if (std::fabs(POSTS[i].x - x) < std::fabs(POSTS[b].x - x)) b = i; return b; }

Bank::Bank() {
  for (const Spot& s : SPOTS) {
    Onlooker o; const V3 p = POSTS[s.post]; const double n = static_cast<double>(people_.size());
    o.at = {p.x + s.dx, p.y, p.z + s.dz}; o.yaw = s.yaw; o.kind = s.kind; o.coat = s.coat; o.size = s.size; o.seed = std::fmod(n * 0.618034 + 0.13, 1.0);
    o.breath = o.seed; people_.push_back(o);
  }
  for (const Shop& s : SHOPS) {
    Onlooker o; const double n = static_cast<double>(people_.size()), a = s.turn * kPi / 180;                 // the stall looks along (-sin a, cos a)
    o.at = {s.x + std::sin(a) * s.back, s.y, s.z - std::cos(a) * s.back}; o.yaw = -a; o.kind = s.kind; o.coat = s.coat; o.size = s.size; o.seed = std::fmod(n * 0.618034 + 0.13, 1.0); o.seller = true;
    o.breath = o.seed; people_.push_back(o);
  }
}

static double frac(double v) { return v - std::floor(v); }

void Bank::update(const Stage& s, double t, double dt) {
  for (Onlooker& o : people_) {
    // the boat she follows: the nearest one that is not far past her
    double best = 1e9; V3 to = o.at + V3{0, 0, 40}; bool passing = false, home = false;
    for (int i = 0; i < s.boats(); i++) {
      const Boat& b = s.boat(i); const double d = b.x - o.at.x, far = std::fabs(d);
      if (far < best) { best = far; to = b.pos; }
      if (s.phase() == Phase::Race) passing |= d > -26 + 13 * frac(o.seed * 5.3) && d < 9 + 6 * frac(o.seed * 7);          // each one notices them at a different moment
      home |= s.phase() == Phase::Result && o.at.x > 90;
    }
    const bool rest = frac(t / (8 + 5 * o.seed) + o.seed * 11) > 0.72;          // now and then the arm comes down: never all of them waving at once
    const bool call = o.seller && frac(t / (17 + 9 * o.seed) + o.seed * 7) < 0.10;                                 // "come and see!"
    const bool cheer = o.seller ? call || (home && !rest && frac(o.seed * 5) < 0.5) : ((passing || home) && !rest) || (s.phase() == Phase::Count && frac(o.seed * 3) < 0.3);
    if (t >= o.until) {
      const double die = frac(std::sin(t * 12.9898 + o.seed * 78.233) * 43758.5453);
      if (cheer) { o.joy = true; o.until = t + 1.4 + 2.2 * o.seed; }                                              // goes on a little after the boats
      else if (!o.joy && !o.seller && s.phase() == Phase::Lobby && die < 0.05) { o.joy = true; o.until = t + 2.6; }           // now and then one waves to somebody she knows
      else { o.joy = false; o.until = t + (s.phase() == Phase::Lobby ? 1.0 : 0.15 + 0.5 * o.seed); }
    }
    using Do = Onlooker::Do; const double pace = 0.84 + 0.30 * o.seed; o.breath = frac(o.breath + dt * pace / T_WATCH);
    if (o.now == Do::Watch && o.joy) { o.now = Do::Up; o.x = 0; o.share = 0; o.clap = last_ >= LONG && !o.seller && frac(o.seed * 17 + ++o.times * 0.618034) < 0.5; }          // now a wave, now clapping
    if (o.now == Do::Up) { o.x += dt * pace / (o.clap ? T_HANDS : T_UP); o.share = std::min(1.0, o.share + dt / T_IN); if (o.x >= 1) { o.now = Do::Wave; o.x = 0; o.share = 1; } }
    else if (o.now == Do::Wave) { o.x += dt * pace / (o.clap ? T_CLAP : T_WAVE); if (o.x >= 1) { o.x -= 1; if (!o.joy) { o.now = Do::Down; o.x = 1; } } }
    else if (o.now == Do::Down) { o.x -= dt * pace / (o.clap ? T_HANDS : T_UP); if (o.x <= 0) { o.now = Do::Watch; o.x = 0; o.share = 0; o.breath = 0; } }
    const double e = o.x * o.x * (3 - 2 * o.x) * 0.35 + o.x * 0.65;             // the arm starts and stops a little softer than it was recorded
    o.watch = o.breath * WATCH / last_; o.other = (o.now == Do::Wave ? (o.clap ? CLAP0 + o.x * CLAP : WAVE0 + o.x * WAVE) : o.clap ? HANDS0 + e * HANDS : UP0 + e * UP) / last_;
    const double wide = 0.80, idle = 0.22 * std::sin(t * 0.31 + o.seed * 40) + 0.10 * std::sin(t * 0.83 + o.seed * 90);
    const double want = s.phase() == Phase::Lobby || (o.seller && !home && frac(t / 11 + o.seed * 3) < 0.6) ? idle * (o.seller ? 1.6 : 1) : std::clamp(std::atan2(to.x - o.at.x, std::max(4.0, to.z - o.at.z)) - o.yaw + idle * 0.3, -wide, wide);
    o.look += std::clamp((want - o.look) * (1 - std::exp(-dt * 3.0)), -1.6 * dt, 1.6 * dt);
  }
}

} // namespace jmc
