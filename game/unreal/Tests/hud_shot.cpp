// 把 JmcHud 排出来的指令写成网页（绝对定位的 div），好在没有引擎的时候看一眼、和真的 index.html 对。用法：hud_shot 输出目录（再跑 hud.mjs 截图、比）
#include "JmcApp.h"
#include "testing.h"
#include <functional>

using namespace jmc;

static std::string css(const Rgba& c) { char b[96]; std::snprintf(b, sizeof b, "rgba(%.1f,%.1f,%.1f,%.4f)", c.r * 255, c.g * 255, c.b * 255, c.a); return b; }
static std::string html(const std::vector<HudCmd>& cmds) {
  std::string o; char b[1024];
  for (const HudCmd& c : cmds) {
    const std::string f = css(c.fill), g = css(c.fill2), bd = css(c.border), sh = css(c.shadow);
    switch (c.kind) {
      case HudCmd::Kind::Box:
        std::snprintf(b, sizeof b, "<i style=\"left:%.3frem;top:%.3frem;width:%.3frem;height:%.3frem;border-radius:%.3frem;background:%s;border:%.3frem solid %s;box-shadow:0 %.2frem %.2frem %s\"></i>\n", c.x, c.y, c.w, c.h, c.radius,
                      c.gradient ? ("linear-gradient(180deg," + f + "," + g + ")").c_str() : f.c_str(), c.borderW, bd.c_str(), c.shadowY, c.shadowBlur, sh.c_str()); break;
      case HudCmd::Kind::Glow: std::snprintf(b, sizeof b, "<i style=\"left:%.3frem;top:%.3frem;width:%.3frem;height:%.3frem;background:radial-gradient(closest-side,%s,%s)\"></i>\n", c.x, c.y, c.w, c.h, f.c_str(), g.c_str()); break;
      case HudCmd::Kind::Ring: std::snprintf(b, sizeof b, "<i style=\"left:%.3frem;top:%.3frem;width:%.3frem;height:%.3frem;border-radius:50%%;border:%.3frem solid %s;box-shadow:0 0 %.2frem %s\"></i>\n", c.x - c.w, c.y - c.w, 2 * c.w, 2 * c.w, c.borderW, f.c_str(), c.shadowBlur, sh.c_str()); break;
      case HudCmd::Kind::Text:
        std::snprintf(b, sizeof b, "<b class=f%d style=\"left:%.3frem;top:%.3frem;font-size:%.3frem;color:%s;letter-spacing:%.3fem;text-indent:%.3fem;transform:translate(%.1f%%,-50%%) scale(%.4f);text-shadow:0 %.2frem %.2frem %s\">", static_cast<int>(c.font), c.x, c.y, c.size, f.c_str(), c.spacing, c.align > 0 ? c.spacing : 0, -100 * c.align, c.scale, c.shadowY, c.shadowBlur, sh.c_str());
        o += b;
        for (char ch : c.text) {
          if (ch == '<') o += "&lt;"; else if (ch == '&') o += "&amp;"; else o += ch;
        }
        o += "</b>\n"; continue;
      case HudCmd::Kind::Image: {                            // the part v0..v1 of the picture, stretched over the box
        const double all = c.h / std::max(1e-6, c.v1 - c.v0), wide = c.w / std::max(1e-6, c.u1 - c.u0);
        std::snprintf(b, sizeof b, "<i style=\"left:%.3frem;top:%.3frem;width:%.3frem;height:%.3frem;opacity:%.4f;filter:brightness(%.3f);background:url(/art/%s.png) %.4frem %.4frem/%.3frem %.3frem no-repeat\"></i>\n", c.x, c.y, c.w, c.h, c.fill.a, c.fill.r, c.text.c_str(), -c.u0 * wide, -c.v0 * all, wide, all); break;
      }
      case HudCmd::Kind::Qr: {
        const int n = c.qr->size, m = n + 6; std::string d; for (int r = 0; r < n; r++) for (int k = 0; k < n; k++) if (c.qr->dark(r, k)) { std::snprintf(b, sizeof b, "M%d %dh1v1h-1z", k + 3, r + 3); d += b; }
        std::snprintf(b, sizeof b, "<svg viewBox=\"0 0 %d %d\" shape-rendering=crispEdges style=\"left:%.3frem;top:%.3frem;width:%.3frem;height:%.3frem;border-radius:%.3frem;background:%s;fill:%s\"><path d=\"", m, m, c.x, c.y, c.w, c.h, c.radius, g.c_str(), f.c_str()); o += b; o += d + "\"/></svg>\n"; continue; }
    }
    o += b;
  }
  return o;
}

int main(int argc, char** argv) {
  const std::string dir = argc > 1 ? argv[1] : ".";
  const auto save = [&](const std::string& name, const Hud& hud, const std::vector<HudCmd>& c, const Game& g) {
    (void)hud; Json st = Json::obj().set("rel", g.rel()).set("ph", phaseName(g.phase())).set("boats", g.boats()).set("fin", g.finishRel()).set("win", g.winner()), a = Json::arr(), b = Json::arr();
    for (int i = 0; i < g.boats(); i++) { a.push(g.dist(i)); const TeamStats& s = g.stats(i); b.push(Json::arr().push(s.strokes).push(s.perfect).push(s.good).push(s.sync).push(g.pacer(i) ? 1 : 0).push(g.crew(i))); }
    st.set("dist", std::move(a)).set("stats", std::move(b));
    std::FILE* f = std::fopen((dir + "/hud-" + name + ".html").c_str(), "w"); if (!f) return;
    std::fprintf(f, "<!doctype html><meta charset=utf-8><link rel=stylesheet href=/fonts/fonts.css><style>*{margin:0;box-sizing:border-box}html{font-size:min(1vw,1.7778vh)}body{background:#24364f;overflow:hidden;font-weight:700;line-height:1.5}i,b,svg{position:absolute;display:block;white-space:pre}.f0{font-family:\"QY Title\";font-weight:400}.f1{font-family:\"QY Song\"}.f2{font-family:ui-monospace,monospace;font-weight:400}</style><script>window.ST=%s</script>\n%s", st.dump().c_str(), html(c).c_str());
    std::fclose(f);
  };
  const auto play = [&](int boats, const std::string& wifi, const std::vector<std::pair<std::string, std::function<bool(const Game&)>>>& marks, bool demo) {
    Venue v; AppOptions o; o.room = "KM7Q4"; o.boats = boats; o.wifi = wifi; o.demoIdle = demo ? 2 : 0; o.seed = 5; App app(o, v, nullptr, [] { return 0.0; });
    double t = 100; size_t m = 0; int k = 0; double err = 0; Rng r(4);
    for (int i = 0; i < 60 * 120 && m < marks.size(); i++) {
      t += 1.0 / 60; Game& g = app.game();
      if (!demo && i == 60) for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "join").set("id", "p" + std::to_string(q)).set("team", q % 2), t);
      if (!demo && i == 200) g.keyStart(t);
      if (!demo) for (int q = 0; q < 6; q++) if (i % 60 == 0) g.onMessage(Json::obj().set("t", "hb").set("id", "p" + std::to_string(q)), t);
      if (g.phase() == Phase::Race && g.rel() > beatAt(k) + 0.06) { for (int q = 0; q < 6; q++) { err = r.gauss() * (q % 2 ? 0.13 : 0.06); if (r.next() > (q % 2 ? 0.12 : 0.02)) g.onMessage(Json::obj().set("t", "sk").set("id", "p" + std::to_string(q)).set("ts", g.t0() + beatAt(k) + err).set("p", 0.9), t); } k++; }
      app.frame(t);
      const std::vector<HudCmd>& c = app.hud().draw(g, app.stage(), 1, {}, 1, 1600, 900);
      if (marks[m].second(g)) { save(marks[m].first, app.hud(), c, g); m++; }
    }
    if (m < marks.size()) std::printf("没等到：%s\n", marks[m].first.c_str());
  };
  play(2, "", {{"lobby", [](const Game& g) { return g.phaseTime() > 1; }}, {"count", [](const Game& g) { return g.phase() == Phase::Count && g.rel() > -1.4; }}, {"race", [](const Game& g) { return g.phase() == Phase::Race && g.rel() > beatAt(20) + 0.5; }},
               {"hit", [](const Game& g) { return g.phase() == Phase::Race && g.rel() > beatAt(24) + 0.15; }}, {"unroll", [](const Game& g) { return g.phase() == Phase::Result && g.phaseTime() > 0.5; }}, {"result", [](const Game& g) { return g.phase() == Phase::Result && g.phaseTime() > 3; }}}, false);
  play(3, "Booth 2026:a;b c", {{"wifi", [](const Game& g) { return g.phaseTime() > 1; }}, {"race3", [](const Game& g) { return g.phase() == Phase::Race && g.rel() > beatAt(20) + 0.5; }}, {"result3", [](const Game& g) { return g.phase() == Phase::Result && g.phaseTime() > 1.5; }}}, false);
  {   // 候场，六个人里有一个点了准备：二维码底下说还等几秒
    Venue v; AppOptions o; o.room = "KM7Q4"; o.boats = 3; App app(o, v, nullptr, [] { return 0.0; }); double t = 100;
    for (int i = 0; i < 60 * 9; i++) { t += 1.0 / 60; Game& g = app.game(); if (i == 60) for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "join").set("id", "p" + std::to_string(q)).set("team", q % 3), t); if (i == 120) g.onMessage(Json::obj().set("t", "rdy").set("id", "p0").set("v", 1).set("on", 1), t);
      if (i % 60 == 0) for (int q = 0; q < 6; q++) g.onMessage(Json::obj().set("t", "hb").set("id", "p" + std::to_string(q)), t); app.frame(t); const std::vector<HudCmd>& c = app.hud().draw(g, app.stage(), 1, {}, 1, 1600, 900); if (i == 60 * 9 - 1) save("soon", app.hud(), c, g); }
  }
  play(2, "", {{"demo", [](const Game& g) { return g.phase() == Phase::Race && g.rel() > 12; }}}, true);
  { // Host HUD, rendered with the same commands as Slate. Data is a fixture only.
    AppOptions o; o.room = "KM7Q4"; o.boats = 3; o.lake = true; o.demoIdle = 0;
    App app(o, Venue{}, nullptr, [] { return 0.; });
    Game& g = app.game();
    g.rename(0, "Red Lanterns"); g.rename(1, "Lake Dragons"); g.rename(2, "Golden Oars");
    for (int i = 0; i < 5; ++i) g.onMessage(Json::obj().set("t", "join").set("id", std::to_string(i)).set("team", i % 3), 100);
    auto snap = [&](const std::string& name) {
      save(name, app.hud(), app.hud().draw(g, app.stage(), 1, {}, 1, 1920, 1080), g);
    };
    for (int k = 0; k < 100; ++k) { app.frame(100 + k * 0.02); app.hud().draw(g, app.stage(), 1, {}, 1, 1920, 1080); }
    Desk& d = app.desk;
    d.show(Desk::Board, app); snap("empty");
    for (int i : {0, 2, 1}) g.records().record({g.teamName(i), i, 35410 + i * 2483, i == 1});
    d.show(Desk::Board, app); snap("times");
    const auto original = g.records().save();
    int place = 3;
    for (const char* name : {"Midnight Paddles", "Kelab Tasik", "South Bank", "Willows", "Night Owls"}) {
      g.records().record({name, place % 3, 40100 + place * 1511, place % 2 == 0}); ++place;
    }
    snap("full"); g.records().load(original);
    d.show(Desk::Race, app); snap("controls"); d.step(1); snap("focus");
    d.activate(Desk::Name, 0, app); d.commit("Golden Oars", app); snap("duplicate");
    d.activate(Desk::Name, 0, app); d.commit("Red Lanterns", app); snap("corrected");
    d.show(Desk::Camera, app); snap("camera");
    d.show(Desk::Graphics, app); snap("graphics");
    d.show(Desk::Drum, app); snap("game-drum"); d.micFailed = true; snap("mic-error");
    d.micFailed = false; app.drumMode(true); app.calibrate(); app.frame(102);
    snap("calibrate"); app.drumMode(false);
    d.show(Desk::Closed, app); snap("ready");
    g.keyStart(102);
    for (int k = 0; k < 400; ++k) {
      app.frame(102 + k * .02); app.hud().draw(g, app.stage(), 1, {}, 1, 1920, 1080);
      if (k == 240) { snap("named"); g.nearFinish(0); }
    }
    snap("named-win");
  }
  return 0;
}
