#include "JmcBank.h"
#include "JmcStage.h"
#include <algorithm>
#include <cmath>
#include <iterator>

namespace jmc {

// The south road from the pavilion to the finish, from lake/out/places.json.
static constexpr V3 POSTS[] = {
    {15.0, 2.227, -64.318},
    {28.5, 2.206, -59.979},
    {42.0, 2.237, -51.077},
    {55.5, 2.227, -45.41},
    {69.0, 2.232, -40.847},
    {82.5, 2.247, -42.412},
    {96.0, 2.246, -40.51},
    {109.5, 2.234, -38.365},
    {123.0, 2.234, -36.219},
    {136.5, 2.242, -34.074},
};
// Feet follow the half-metre ground grid. People in each group are ordered
// along the bank. A signed pair number faces a companion to the right or left.
// For men, kind is a crew seat with the same body and hat fit as the steersman.
struct Spot { int post; double dx, dz, height, yaw; int kind, coat; double size; bool man; int pair = 0; };
static constexpr Spot SPOTS[] = {
    // 15 m
    {0, -2.20, -1.24, 2.204, 0.46, 2, 0, 1, false, 1},
    {0, -1.06, -1.57, 2.197, -0.44, 5, 2, 1.02, true, -1},
    {0, 1.55, -1.25, 2.199, -0.28, 1, 1, 0.98, false},
    // 28.5 m
    {1, -1.98, -2.34, 2.204, 0.17, 3, 1, 0.99, true},
    {1, -0.88, -1.36, 2.198, -0.10, 0, 2, 1.01, false},
    {1, 1.68, -1.04, 2.176, -0.33, 4, 0, 1, true},
    // 42 m
    {2, -2.57, -2.36, 2.193, 0.19, 0, 4, 1.025, true},
    {2, -1.45, -1.55, 2.196, 0.40, 0, 0, 1, false, 2},
    {2, -0.38, -2.20, 2.183, -0.42, 3, 0, 0.98, true, -2},
    {2, 1.30, -1.35, 2.175, -0.12, 2, 1, 0.985, false},
    {2, 2.38, -1.04, 2.178, -0.26, 5, 1, 1.02, true},
    // 55.5 m
    {3, -1.82, -2.41, 2.195, 0.14, 1, 3, 0.985, false},
    {3, -0.89, -1.48, 2.201, -0.09, 4, 2, 1.04, true},
    {3, 1.12, -1.12, 2.194, 0.49, 0, 5, 0.975, true, 3},
    {3, 2.30, -0.98, 2.179, -0.50, 2, 2, 1, false, -3},
    // 69 m
    {4, -3.01, -1.78, 2.199, 0.20, 3, 1, 0.985, true},
    {4, -2.00, -1.37, 2.197, 0.18, 1, 0, 1.01, false},
    {4, -1.02, -1.04, 2.200, 0.05, 2, 2, 0.98, false},
    {4, 0.54, -2.04, 2.178, 0.43, 4, 2, 1, true, 4},
    {4, 1.55, -1.45, 2.194, -0.45, 0, 1, 1, false, -4},
    {4, 2.96, -1.08, 2.201, -0.20, 0, 3, 1.045, true},
    // 82.5 m
    {5, -1.40, -1.24, 2.201, 0.18, 0, 4, 1.02, false},
    {5, 0.76, -1.64, 2.197, 0.46, 1, 0, 0.985, false, 5},
    {5, 1.94, -1.31, 2.198, -0.46, 5, 5, 1.01, true, -5},
    // 96 m
    {6, -2.98, -1.25, 2.199, 0.16, 4, 2, 1.04, true},
    {6, -1.95, -1.60, 2.199, 0.14, 2, 1, 0.99, false},
    {6, -1.04, -1.00, 2.201, -0.10, 0, 0, 1, false},
    {6, 0.39, -1.52, 2.196, 0.13, 0, 1, 1.01, true},
    {6, 1.35, -1.25, 2.200, -0.10, 1, 2, 1.015, false},
    {6, 2.34, -1.92, 2.188, 0.48, 3, 3, 0.97, true, 6},
    {6, 3.48, -1.72, 2.187, -0.49, 5, 4, 1.02, true, -6},
    // 109.5 m
    {7, -2.69, -1.68, 2.197, 0.43, 0, 5, 1.01, true, 7},
    {7, -1.35, -1.30, 2.203, -0.49, 1, 1, 1, false, -7},
    {7, -0.54, -2.16, 2.182, 0.20, 0, 3, 1.025, false},
    {7, 0.51, -2.10, 2.172, -0.02, 5, 2, 0.99, true},
    {7, 1.40, -1.50, 2.196, -0.08, 2, 0, 0.99, false},
    {7, 2.76, -1.03, 2.195, -0.26, 3, 0, 1.02, true},
    // 123 m
    {8, -2.81, -1.92, 2.197, 0.22, 0, 3, 0.975, true},
    {8, -1.60, -1.35, 2.202, 0.42, 0, 2, 1.01, false, 8},
    {8, -0.57, -2.08, 2.176, -0.45, 4, 4, 1.02, true, -8},
    {8, 1.20, -1.70, 2.193, 0.02, 2, 0, 0.985, false},
    {8, 1.95, -1.05, 2.201, -0.22, 1, 1, 1, false},
    // 136.5 m
    {9, -3.16, -1.20, 2.200, 0.08, 5, 1, 1, true},
    {9, -1.90, -1.15, 2.205, 0.05, 1, 0, 1, false},
    {9, -1.05, -1.80, 2.200, 0.12, 0, 1, 0.99, false},
    {9, 0.10, -1.46, 2.197, -0.04, 3, 0, 1, true},
    {9, 1.30, -1.40, 2.199, 0.50, 2, 2, 1.01, false, 9},
    {9, 2.55, -1.13, 2.191, -0.51, 4, 2, 0.975, true, -9},
};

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
    o.at = {p.x + s.dx, s.height, p.z + s.dz}; o.man = s.man; o.pair = s.pair; o.yaw = s.yaw; o.kind = s.kind; o.coat = s.coat; o.size = s.size; o.seed = std::fmod(n * 0.618034 + 0.13, 1.0);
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
    // Follow the nearest boat, with different reaction times along the bank.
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
      else if (!o.joy && !o.seller && !o.pair && s.phase() == Phase::Lobby && die < 0.05) { o.joy = true; o.until = t + 2.6; }           // a greeting from the bank
      else { o.joy = false; o.until = t + (s.phase() == Phase::Lobby ? 0.72 + 0.56 * o.seed : 0.14 + 0.58 * die); }
    }
    using Do = Onlooker::Do; const double pace = 0.84 + 0.30 * o.seed; o.breath = frac(o.breath + dt * pace / T_WATCH);
    const double wide = 0.80, idle = 0.22 * std::sin(t * 0.31 + o.seed * 40) + 0.10 * std::sin(t * 0.83 + o.seed * 90);
    double want = s.phase() == Phase::Lobby || (o.seller && !home && frac(t / 11 + o.seed * 3) < 0.6) ? idle * (o.seller ? 1.6 : 1) : std::clamp(std::atan2(to.x - o.at.x, std::max(4.0, to.z - o.at.z)) - o.yaw + idle * 0.3, -wide, wide);
    // Two friends turn towards each other while waiting. The second nod
    // answers the first, and both turn back as soon as the countdown starts.
    double nod = 0;
    if (o.pair && s.phase() == Phase::Lobby) {
      const double id = std::abs(o.pair), period = 8.5 + 4 * frac(id * 0.47);
      const double age = frac(t / period + id * 0.381966) * period;
      const double delay = o.pair > 0 ? 0.0 : 0.36;
      if (age > delay && age < 3.7 + delay) {
        want = (o.pair > 0 ? 1 : -1) * 0.84 + idle * 0.12;
        const double u = std::clamp((age - (o.pair > 0 ? 1.12 : 2.28)) / 0.68, 0.0, 1.0);
        nod = 0.080 * (1 - std::cos(2 * kPi * u));
      }
    }
    o.nod += (nod - o.nod) * (1 - std::exp(-dt * 16));
    o.look += std::clamp((want - o.look) * (1 - std::exp(-dt * 3.0)), -1.6 * dt, 1.6 * dt);
    // The standing clip has its own transitions. Its time must run through
    // the end of each fist pump, independently of the women's shorter waves.
    if (o.man) continue;
    if (o.now == Do::Watch && o.joy) { o.now = Do::Up; o.x = 0; o.share = 0; o.clap = last_ >= LONG && !o.seller && frac(o.seed * 17 + ++o.times * 0.618034) < 0.72; }          // now a wave, now clapping
    if (o.now == Do::Up) { o.x += dt * pace / (o.clap ? T_HANDS : T_UP); o.share = std::min(1.0, o.share + dt / T_IN); if (o.x >= 1) { o.now = Do::Wave; o.x = 0; o.share = 1; } }
    else if (o.now == Do::Wave) { o.x += dt * pace / (o.clap ? T_CLAP : T_WAVE); if (o.x >= 1) { o.x -= 1; if (!o.joy) { o.now = Do::Down; o.x = 1; } } }
    else if (o.now == Do::Down) { o.x -= dt * pace / (o.clap ? T_HANDS : T_UP); if (o.x <= 0) { o.now = Do::Watch; o.x = 0; o.share = 0; o.breath = 0; } }
    const double e = o.x * o.x * (3 - 2 * o.x) * 0.35 + o.x * 0.65;             // the arm starts and stops a little softer than it was recorded
    o.watch = o.breath * WATCH / last_; o.other = (o.now == Do::Wave ? (o.clap ? CLAP0 + o.x * CLAP : WAVE0 + o.x * WAVE) : o.clap ? HANDS0 + e * HANDS : UP0 + e * UP) / last_;
  }
}

} // namespace jmc
