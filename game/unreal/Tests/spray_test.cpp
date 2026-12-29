// 水花、烟花：真的一场比赛从头跑到放完烟花，看粒子数、位置、时刻合不合理，一帧多少毫秒。用法：spray_test
#include "JmcApp.h"
#include "JmcSpray.h"
#include "testing.h"
#include <chrono>

using namespace jmc;

int main() {
  App app({"T", 2, 0.5, 0, "", "", "", true, 48000, 3}, Venue{}, nullptr, [] { return 0.0; }); Spray sp(5); WaterField w; double t = 10, ms = 0, worst = 0; size_t most = 0; int n = 0; bool sane = true, under = false; double top = 0, reach = 0;
  std::vector<std::pair<double, V3>> shots; int bursts = 0, glare = 0; double err = 0, round = 0; const double dt = 1 / 60.0;
  while (app.game().phase() != Phase::Race) { t += dt; app.frame(t); }
  Game& g = app.game(); double end = 0;
  for (int i = 0; i < 60 * 80 && (end == 0 || t < end + 8); i++) {
    t += dt; app.frame(t); if (g.phase() == Phase::Result && end == 0) end = t;
    for (const Event& e : app.events()) if (e.kind == Event::Kind::Firework) shots.push_back({t, e.pos});
    if (i % 6 == 0) w.scrollTo(app.stage().leadX());
    const auto c0 = std::chrono::steady_clock::now(); sp.update(app.stage(), app.events(), &app.crowd().emitters(), &w, dt); const double q = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - c0).count(); ms += q; worst = std::max(worst, q); n++;
    most = std::max(most, sp.motes().size()); glare = std::max(glare, static_cast<int>(sp.glares().size()));
    for (const Mote& m : sp.motes()) {
      sane = sane && std::isfinite(m.pos.x + m.pos.y + m.pos.z) && std::isfinite(m.alpha) && m.size > 0;
      if (m.kind == Mote::Kind::Drop) { under = under || m.pos.y < -0.4; top = std::max(top, m.pos.y); if (!end) { double d = 99; for (int b = 0; b < 2; b++) d = std::min(d, std::hypot(m.pos.x - app.stage().boat(b).x, m.pos.z - app.stage().boat(b).z)); reach = std::max(reach, d); } }
    }
    for (const auto& s : shots) if (t - s.first > Spray::RISE - 1e-9 + 0.5 && t - s.first <= Spray::RISE + 0.5 + dt) {   // 炸开半秒后：火花围着炸点一圈
      V3 c; int k = 0; for (const Mote& m : sp.motes()) if (m.kind == Mote::Kind::Spark && m.size0 > 0.054f && (m.pos - s.second).len() < 9 && m.age > 0.45f && m.age < 0.6f) { c += m.pos; k++; }
      if (k > 100) { c = c * (1.0 / k); bursts++; err = std::max(err, std::hypot(c.x - s.second.x, c.z - s.second.z)); double lo = 99, hi = 0; for (const Mote& m : sp.motes()) if (m.kind == Mote::Kind::Spark && m.size0 > 0.054f && m.age > 0.45f && m.age < 0.6f && (m.pos - s.second).len() < 9) { const double r = (m.pos - c).len(); lo = std::min(lo, r); hi = std::max(hi, r); } round = std::max(round, hi - lo); }
    }
  }
  OK("水花：没有飞到天上、水底下的水珠", sane && !under && top < 3.2, "最高 %.2f 米", top);
  OK("水花：都在船边上", reach < 10.5, "最远 %.1f 米", reach);
  OK("水花：同时在天上的粒子没有顶到上限", most > 800 && most < Spray::MAX, "%zu", most);
  OK("烟花：升 0.9 秒后在说好的地方炸开", !shots.empty() && bursts >= static_cast<int>(shots.size()) - 2 && err < 0.6, "%d / %zu，偏 %.2f 米", bursts, shots.size(), err);
  { Spray f(3); f.flash({5, 2, -27}); f.update(app.stage(), {}, nullptr, nullptr, dt); const bool on = f.motes().size() == 1 && f.motes()[0].kind == Mote::Kind::Spark && f.glares().size() == 1 && f.glares()[0].power > 50; for (int i = 0; i < 12; i++) f.update(app.stage(), {}, nullptr, nullptr, dt); OK("闪光灯：闪一下就灭", on && f.motes().empty() && f.glares().empty()); }
  OK("烟花：炸开是圆的", round < 1.9, "半径差 %.2f 米", round); OK("烟花：炸开那一下照亮湖面", glare > 0);
  std::printf("  最多 %zu 粒；每帧平均 %.2f、最多 %.2f 毫秒\n", most, ms / n, worst);
  return finish();
}
