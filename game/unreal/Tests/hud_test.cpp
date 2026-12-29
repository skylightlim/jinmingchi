// 大屏上的牌子什么时候该在、什么时候不该在：表演赛从头到散场只有小二维码；真比赛的结果要亮足时间
#include "JmcApp.h"
#include "testing.h"

using namespace jmc;

int main() {
  const auto shows = [](const std::vector<HudCmd>& c, const std::string& s) { double a = 0; for (const HudCmd& q : c) if (q.kind == HudCmd::Kind::Text && q.text.find(s) != std::string::npos) a = std::max(a, q.fill.a); return a; };
  const auto banner = [](const HudCmd& q) { if (q.kind == HudCmd::Kind::Image) for (const char* n : {"win_red", "win_green", "win_gold", "win_draw", "win_rod", "win_roller"}) if (q.text == n) return true; return false; };
  const auto silk = [&](const std::vector<HudCmd>& c) { double a = 0; for (const HudCmd& q : c) if (banner(q)) a = std::max(a, q.fill.a); return a; };      // the winner's banner
  {   // 没人玩：表演赛开场、跑完、散场，回候场再看三秒
    Venue v; AppOptions o; o.room = "KM7Q4"; o.boats = 2; o.demoIdle = 2; o.seed = 5; App app(o, v, nullptr, [] { return 0.0; }); double t = 100, worst = 0, after = 0, name = 0, scan = 0; std::string what; bool ran = false; int qr = 0;
    for (int i = 0; i < 60 * 200 && after < 3; i++) {
      t += 1.0 / 60; app.frame(t); const Game& g = app.game(); const std::vector<HudCmd>& c = app.hud().draw(g, app.stage(), 1, {}, 1, 1600, 900);
      ran |= g.demo() && g.phase() == Phase::Result; if (ran && g.phase() == Phase::Lobby) after += 1.0 / 60; if (after > 1.9) break;      // 两秒没人，下一场表演赛又要开了
      name = std::max(name, shows(c, "金明池")); if (g.phase() == Phase::Lobby && g.phaseTime() > 1) scan = std::max(scan, shows(c, "Scan to row"));
      if (const double a = silk(c); a > worst) { worst = a; what = "锦标"; }
      for (const char* s : {"划！", "用时", "踩准", " 秒"}) if (const double a = shows(c, s); a > worst) { worst = a; what = s; }
      if (g.demo() && g.phase() == Phase::Race) for (const HudCmd& q : c) qr += q.kind == HudCmd::Kind::Qr;
    }
    OK("表演赛跑到了终点", ran); OK("候场时有 Scan to row，哪儿都没有游戏的名字", name <= 0 && scan > .99, "%.2f %.2f", name, scan); OK("散场后又接着看了一秒多", after > 1, "只看了 %.1f 秒", after); OK("表演赛从头到散场，顶栏、倒数、结果一次都没冒出来", worst < .002, "冒出了「%s」，浓到 %.2f", what.c_str(), worst); OK("表演赛里一直有小二维码", qr > 60, "只有 %d 帧", qr);
  }
  {   // 真比赛：结果从头亮到尾，回候场后半秒内淡完
    Venue v; AppOptions o; o.room = "KM7Q4"; o.boats = 2; o.demoIdle = 0; o.seed = 5; App app(o, v, nullptr, [] { return 0.0; }); double t = 100, full = 0, down = 0, late = 0, low = 0, side = 0, wrong = 0, back = -1, name = 0; int k = 0, ring = 0, bar = 0; Rng r(4);
    for (int i = 0; i < 60 * 200; i++) {
      t += 1.0 / 60; Game& g = app.game();
      if (i == 60) for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "join").set("id", "p" + std::to_string(q)).set("team", q % 2), t);
      if (i == 200) g.keyStart(t);
      if (i % 60 == 0) for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "hb").set("id", "p" + std::to_string(q)), t);
      if (g.phase() == Phase::Race && g.rel() > beatAt(k) + .06) { for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "sk").set("id", "p" + std::to_string(q)).set("ts", g.t0() + beatAt(k) + r.gauss() * .05).set("p", .9), t); k++; }
      const Phase was = g.phase(); app.frame(t); const std::vector<HudCmd>& c = app.hud().draw(g, app.stage(), 1, {}, 1, 1600, 900); if (was == Phase::Result && g.phase() == Phase::Lobby) back = t;
      name = std::max(name, shows(c, "金明池")); for (const HudCmd& q : c) ring += q.kind == HudCmd::Kind::Ring; bar += g.phase() == Phase::Race && shows(c, " 秒") > .9;
      const double a = silk(c); if (shows(c, "用时") > .99) down += 1.0 / 60; if (g.phase() == Phase::Result) { const std::string want = g.winner() < 0 ? "win_draw" : g.winner() == 0 ? "win_red" : "win_green"; for (const HudCmd& q : c) if (banner(q)) { low = std::max(low, q.y + q.h); side = std::max(side, q.x + q.w); wrong += q.text != want && q.text.find("win_ro") != 0; } }
       if (a > .99) full += 1.0 / 60; if (back > 0 && t > back + .5 && a > .002) late = t - back; if (back > 0 && t > back + 1.5) break;
    }
    OK("真比赛：没有游戏的名字，右下角没有鼓和收拢的圈，顶栏还在", name <= 0 && !ring && bar > 600, "%.2f %d %d", name, ring, bar); OK("真比赛跑完，回了候场", back > 0); OK("锦标放下来以后，用时一直看得清", down > cfg::RESULT - 2.5, "只有 %.1f 秒", down); OK("锦标是赢家的那一幅", wrong <= 0, "%.0f 张不对", wrong); OK("锦标在左边、不出画面：船和人不挡", low < 56.25 && side < 30 && side > 20, "下到 %.1f，右到 %.1f", low, side);
    OK("结果从头亮到尾", full > cfg::RESULT - 1, "只亮了 %.1f 秒，应该有 %.0f 秒左右", full, static_cast<double>(cfg::RESULT)); OK("回候场半秒内结果淡完", late <= 0, "%.2f 秒了还看得见", late);
  }
  return finish();
}
