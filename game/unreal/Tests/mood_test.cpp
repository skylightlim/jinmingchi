// A face left to itself for ten minutes: how often it blinks, how far the eyes go, whether the smile comes and goes, and nothing jumps
#include "JmcMood.h"
#include "testing.h"
#include <algorithm>
using namespace jmc;
int main() {
  constexpr double DT = 1.0 / 60; int least = 1000, most = 0; double far = 0, jump = 0, shut = 0; bool closed = true, range = true;
  for (int who = 1; who <= 34; who++) {
    Face f(who); Mood was = f.now(); double top = 0;
    for (int i = 0; i < 36000; i++) {
      const double t = i * DT; f.update(DT, 0.5 + 0.5 * std::sin(t * 6), std::fmod(t, 40) > 30 ? 1 : 0); const Mood& m = f.now();
      for (double v : {m.lids, m.effort, m.smile, m.laugh, m.air}) range &= v >= 0 && v <= 1;
      range &= std::fabs(m.lookX) <= 1 && std::fabs(m.lookY) <= 1; far = std::max(far, std::fabs(m.lookX)); top = std::max(top, m.lids);
      jump = std::max({jump, std::fabs(m.smile - was.smile), std::fabs(m.effort - was.effort), std::fabs(m.laugh - was.laugh), std::fabs(m.air - was.air)}); shut += m.lids > 0.5; was = m;
    }
    closed &= top > 0.99; least = std::min(least, f.blinks()); most = std::max(most, f.blinks());
  }
  OK("everybody blinks 10 to 25 times a minute", least >= 100 && most <= 250, "%d to %d in ten minutes", least, most);
  OK("the lids really close", closed); OK("eyes shut for less than 6 % of the time", shut / (34 * 36000.0) < 0.06, "%.3f", shut / (34 * 36000.0));
  OK("eyes stay within a third of their way", far < 0.34 && far > 0.2, "%.2f", far); OK("all numbers in range", range); OK("nothing jumps", jump < 0.16, "%.3f", jump);
  double first = 99, last = 0, high = 0, after = 0;
  for (int who = 1; who <= 8; who++) {
    Face f(who); for (int i = 0; i < 120; i++) f.update(DT, 1, 0);
    double at = -1; for (int i = 0; i < 180; i++) { f.update(DT, 0, 1); if (at < 0 && f.now().smile > 0.3) at = i * DT; }
    first = std::min(first, at); last = std::max(last, at); high = std::max(high, f.now().smile); for (int i = 0; i < 300; i++) f.update(DT, 0, 0); after = std::max(after, f.now().smile);
  }
  OK("the winners smile within a second and a half, not all at once", first > 0 && last < 1.5 && last - first > 0.25, "%.2f to %.2f s", first, last); OK("a real smile, and it goes again", high > 0.8 && after < 0.02, "%.2f, then %.3f", high, after);
  int fewest = 99; double wide = 0, leap = 0, quiet = 0, together = 0; Face crew[6] = {Face(1), Face(2), Face(3), Face(4), Face(5), Face(6)}; bool open[6] = {}; int cries[6] = {}; double was[6] = {};
  for (int i = 0; i < 540; i++) {                                                  // the nine seconds after a win, six men
    int n = 0; for (int k = 0; k < 6; k++) { crew[k].update(DT, 0, 1, 1); const double v = crew[k].now().shout; leap = std::max(leap, std::fabs(v - was[k])); was[k] = v; wide = std::max(wide, v); if (v > 0.4 && !open[k]) { open[k] = true; cries[k]++; } if (v < 0.2) open[k] = false; n += v > 0.4; } together += n == 6;
  }
  for (int k = 0; k < 6; k++) { fewest = std::min(fewest, cries[k]); for (int i = 0; i < 120; i++) crew[k].update(DT, 0, 0, 0); quiet = std::max(quiet, crew[k].now().shout); }
  OK("every winner shouts again and again", fewest >= 3 && wide > 0.85 && wide <= 1, "at least %d times, %.2f wide", fewest, wide); OK("a mouth never snaps, and shuts in the end", leap < 0.23 && quiet < 0.02, "%.3f, %.3f", leap, quiet); OK("they do not shout as one", together / 540 < 0.35, "%.2f of the time all six", together / 540);
  Face a(5), b(5); bool same = true; for (int i = 0; i < 6000; i++) { a.update(DT, 0.3, 0.2); b.update(DT, 0.3, 0.2); same &= a.now().lids == b.now().lids && a.now().lookX == b.now().lookX; } OK("the same person twice does the same", same);
  Face c(3); c.update(30, 5, 7); c.update(-1, -2, -3); OK("a stalled picture does no harm", c.now().effort <= 1 && c.now().smile <= 1 && c.now().smile >= 0);
  return finish();
}
