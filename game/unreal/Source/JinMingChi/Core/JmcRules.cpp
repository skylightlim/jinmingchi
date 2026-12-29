#include "JmcRules.h"
#include <algorithm>
#include <cmath>
#include <vector>

namespace jmc {

double bpmAt(int k) { if (liveOn()) return 60 / livePeriod(); return std::min(cfg::BPM1, cfg::BPM0 + k * cfg::BPM_STEP); }

namespace {
struct Live { bool on = false; std::vector<double> hits; double period = 60 / cfg::BPM0, next = 0; };
Live L;                                    // 只在游戏线程上用
constexpr double LIVE_GAP = 0.4, LIVE_LATE = 0.15, LIVE_WAIT = 0.3;   // closest hits; how long a guess may be overdue; how far ahead it then waits
}
void liveStart() { L = Live(); L.on = true; }
void liveStop() { L = Live(); }
bool liveOn() { return L.on; }
int liveCount() { return static_cast<int>(L.hits.size()); }
double livePeriod() { return L.period; }
bool liveHit(double t) {
  if (!L.on || !(t > -0.3) || t > 3600 || (!L.hits.empty() && t - L.hits.back() < LIVE_GAP)) return false;
  L.hits.push_back(t);
  std::vector<double> d; for (size_t i = L.hits.size() - 1; i > 0 && d.size() < 4; i--) { const double q = L.hits[i] - L.hits[i - 1]; if (q < 1.6) d.push_back(q); }   // a longer gap is a pause, not a tempo
  if (!d.empty()) { std::sort(d.begin(), d.end()); L.period = d.size() % 2 ? d[d.size() / 2] : (d[d.size() / 2 - 1] + d[d.size() / 2]) / 2; }
  L.next = t + L.period;
  return true;
}
void liveClock(double t) { if (L.on && t - L.next > LIVE_LATE) L.next = t + LIVE_WAIT; else if (L.on && L.hits.empty()) L.next = std::max(L.next, 0.0); }
NearBeat heardBeat(double t) {
  NearBeat n;
  for (int k = liveCount() - 1; k >= 0; k--) { const double e = t - L.hits[static_cast<size_t>(k)]; if (n.ok && std::fabs(e) >= std::fabs(n.err)) break; n = {true, k, e}; }
  return n;
}

double beatAt(int k) {
  if (L.on) { const int n = liveCount(); k = std::max(0, k); return k < n ? L.hits[static_cast<size_t>(k)] : L.next + (k - n) * L.period; }
  static std::vector<double> cache{0.0};   // 只在游戏线程上用
  while (static_cast<int>(cache.size()) <= k) {
    const int j = static_cast<int>(cache.size()) - 1;
    cache.push_back(cache[static_cast<size_t>(j)] + 60 / bpmAt(j));
  }
  return cache[static_cast<size_t>(std::max(0, k))];
}

NearBeat nearestBeat(double t) {
  if (!(t >= -0.5) || t > 3600) return {};
  int k = 0;
  while (beatAt(k + 1) <= t) k++;
  const double a = t - beatAt(k), b = t - beatAt(k + 1);
  return std::fabs(a) <= std::fabs(b) ? NearBeat{true, k, a} : NearBeat{true, k + 1, b};
}

Judged judge(double err, double power) {
  const double e = std::fabs(err);
  const Grade g = e <= cfg::PERFECT ? Grade::Perfect : e <= cfg::GOOD ? Grade::Good : Grade::Off;
  const double timing = g == Grade::Perfect ? 1 : g == Grade::Good ? 0.75 : 0.35;
  return {timing * (0.6 + 0.4 * std::max(0.0, std::min(1.0, power))), g};
}

const TeamInfo& teamInfo(int team) {
  static const TeamInfo T[] = {
      {"赤龙", "赤", 0xe0472f, 0xff8a6b, 0x7a1d10},
      {"青龙", "青", 0x1f9e93, 0x7fe3d6, 0x0b4a45},
      {"金龙", "金", 0xd19a1e, 0xffd36b, 0x6e4a08},   // 第三条船
  };
  return T[std::max(0, std::min(cfg::MAX_BOATS - 1, team))];
}

} // namespace jmc
