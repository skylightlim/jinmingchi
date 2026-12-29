#include "JmcDrumPlan.h"
#include <algorithm>
#include <cstdint>

namespace jmc {

static double planRnd(int team, int k, int salt) {
  uint32_t h = static_cast<uint32_t>(team + 1) * 0x9e3779b1u ^ static_cast<uint32_t>(k + 4096) * 0x85ebca6bu ^ static_cast<uint32_t>(salt + 1) * 0xc2b2ae35u;
  h ^= h >> 15; h *= 0x2c1b3c6du;
  h ^= h >> 12; h *= 0x297a2d39u;
  h ^= h >> 15;
  return h / 4294967296.0;
}

Strike strikeAt(int team, int k) {
  Strike s;
  s.left = ((k % 2) + 2) % 2 == 0;
  const bool count = k < 0;
  s.accent = !count && k % 4 == 0;
  s.edge = !count && !s.accent && planRnd(team, k, 1) < 0.14;
  const double out = s.left ? 1 : -1;   // 「往外」= 这只槌自己那一侧
  const double g = (planRnd(team, k, 2) + planRnd(team, k, 3) + planRnd(team, k, 4) - 1.5) * 2;
  s.lat = s.edge ? out * (0.07 + 0.035 * planRnd(team, k, 5)) : std::max(-0.035, std::min(0.035, g * 0.016));
  s.vel = (count ? 0.74 : s.accent ? 1 : 0.8) * (0.92 + 0.14 * planRnd(team, k, 6));
  s.u = planRnd(team, k, 7);
  return s;
}

} // namespace jmc
