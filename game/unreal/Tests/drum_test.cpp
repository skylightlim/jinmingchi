// The race on a real drum (-drum=real): a drummer who speeds up, wobbles and pauses, the recorded drum through a microphone, phones that row to it.   drum_test <game/unreal>
#include "JmcApp.h"
#include "testing.h"
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <random>
using namespace jmc;
static constexpr int SR = 48000;
static Json M(const char* t, const char* id) { return Json::obj().set("t", t).set("id", id); }
struct Hand { std::string id; int team; double sd, bias; size_t next = 0; };
int main(int argc, char** argv) {
  const std::string root = argc > 1 ? argv[1] : ".", s = slurp(root + "/Content/Data/audio/dagu-center-loud.pcm"); std::vector<float> d(s.size() / 4);
  for (size_t i = 0; i < d.size(); i++) { int16_t a[2]; std::memcpy(a, s.data() + i * 4, 4); d[i] = static_cast<float>(a[0] + a[1]) / 65536.f * .6f; }
  if (d.empty()) return 77;
  const auto race = [&](const char* name, double rough, double pause) {
    double clock = 50; AppOptions o; o.realDrum = true; o.earLag = 0.02; o.demoIdle = 0; o.lake = true; o.boats = 2; App A(o, Venue{}, nullptr, [&] { return clock; });
    std::mt19937 g(11); std::normal_distribution<double> N(0, 1); std::uniform_real_distribution<double> U(0, 1); Game& G = A.game();
    std::vector<Hand> H = {{"sharp-a", 0, .03, 0}, {"sharp-b", 0, .04, 0}, {"loose-a", 1, .09, .05}, {"loose-b", 1, .11, -.05}};
    A.frame(clock); for (Hand& h : H) G.onMessage(M("join", h.id.c_str()).set("team", h.team), clock); for (Hand& h : H) G.onMessage(M("rdy", h.id.c_str()).set("v", true), clock);
    for (int i = 0; i < 20 && G.phase() == Phase::Lobby; i++) { clock += .05; A.frame(clock); }
    OK(std::string(name) + ": the countdown starts", G.phase() == Phase::Count);
    std::vector<double> T; { double t = G.t0() + .05, gap = .92; for (int k = 0; k < 90; k++) { T.push_back(t); t += gap * (1 + rough * N(g)) + (k == 14 ? pause : 0); gap = std::max(.62, gap * .992); } }
    std::vector<std::pair<double, std::pair<int, double>>> mail; for (size_t i = 0; i < H.size(); i++) for (double t : T) { const double at = t + H[i].bias + H[i].sd * N(g); mail.push_back({at + .03 + .09 * U(g), {static_cast<int>(i), at}}); }
    std::sort(mail.begin(), mail.end()); size_t m = 0; const double from = clock; size_t sent = 0; double micNext = clock + .02, back = 0, stuck = 0; std::vector<double> before(2, 0); double lastHeard = 0; int c0 = 0;
    while (G.phase() != Phase::Result && clock < from + 80) {
      clock += 1.0 / 60; std::vector<float> x;
      while (micNext <= clock) {                                                // the sound card hands over 10 ms at a time, 20 ms late and unevenly
        x.assign(480, 0); const double a = from + static_cast<double>(sent) / SR; for (double t : T) { const long q = std::lround((a - t) * SR); if (q > -480 && q < static_cast<long>(d.size())) for (long i = std::max(0L, -q); i < 480 && q + i < static_cast<long>(d.size()); i++) x[static_cast<size_t>(i)] += d[static_cast<size_t>(q + i)]; }
        for (float& v : x) v += static_cast<float>(.004 * N(g));
        const double keep = clock; clock = from + static_cast<double>(sent + 480) / SR + .02 + .006 * U(g); A.hear(x.data(), 480, SR); clock = keep; sent += 480; micNext = from + static_cast<double>(sent + 480) / SR + .03;
      }
      while (m < mail.size() && mail[m].first <= clock) { const auto& q = mail[m++].second; G.onMessage(M("sk", H[static_cast<size_t>(q.first)].id.c_str()).set("ts", q.second).set("p", .8), mail[m - 1].first); }
      A.frame(clock); for (int i = 0; i < 2; i++) { back = std::max(back, before[static_cast<size_t>(i)] - G.dist(i)); before[static_cast<size_t>(i)] = G.dist(i); }
      if (liveCount() != c0) { c0 = liveCount(); lastHeard = clock; } if (clock - lastHeard > 1.6 && c0) stuck = std::max(stuck, clock - lastHeard);
    }
    const double end = G.t0() + G.finishRel(); int hit = 0, all = 0; double worst = 0; for (double t : T) if (t < end - .2) { all++; const NearBeat n = heardBeat(t - G.t0()); if (n.ok && std::fabs(n.err) < .03) { hit++; worst = std::max(worst, std::fabs(n.err)); } }
    std::printf("  %s: %.1f s, %d of %d hits, off by %.1f ms at worst; red %d strokes %d perfect %d together, green %d strokes %d perfect; longest silence %.1f s\n", name, G.finishRel(), hit, all, worst * 1000, G.stats(0).strokes, G.stats(0).perfect, G.stats(0).sync, G.stats(1).strokes, G.stats(1).perfect, stuck);
    OK(std::string(name) + ": every hit is heard, at the right moment", all > 20 && hit >= all - 1 && worst < .012);
    OK(std::string(name) + ": who rows on the drum is told so", G.stats(0).perfect > G.stats(0).strokes * 95 / 100 && G.stats(0).strokes >= 2 * (all - 2));
    OK(std::string(name) + ": who rows loosely is not", G.stats(1).perfect < G.stats(1).strokes * 90 / 100 && G.stats(1).strokes > all);
    OK(std::string(name) + ": the better crew wins, nobody goes backwards", G.winner() == 0 && G.finishRel() < 59 && back <= 0);
    const auto& best = G.records().best();
    OK(std::string(name) + ": the winning time is marked as a real drum race", best.size() == 1 && best[0].real && best[0].lane == 0);
    A.game().keyReset(clock); OK(std::string(name) + ": afterwards the timetable is back", !liveOn() && beatAt(1) == 60 / cfg::BPM0);
  };
  race("steady", 0, 0); race("rough, with a pause", .05, 3.5);
  { double clock = 10; AppOptions o; o.realDrum = true; o.demoIdle = 0; App A(o, Venue{}, nullptr, [&] { return clock; }); Game& G = A.game(); A.frame(clock); G.keyStart(clock);
    bool drew = false; for (; clock < 85 && G.phase() != Phase::Result; clock += .02) A.frame(clock); drew = G.phase() == Phase::Result && G.dist(0) < 1 && G.dist(1) < 1 && liveCount() == 0;
    OK("nobody drums: nobody moves, and the race still ends by itself", drew, "%.1f %.1f %d", G.dist(0), G.dist(1), G.winner()); }
  { double clock = 10; AppOptions o; o.realDrum = true; o.demoIdle = 5; App A(o, Venue{}, nullptr, [&] { return clock; }); Game& G = A.game(); for (; clock < 80 && G.phase() != Phase::Result; clock += .02) A.frame(clock); OK("the show race between visitors keeps the game's own drum", G.phase() == Phase::Result && G.dist(G.winner() < 0 ? 0 : G.winner()) > 90); }
  return finish();
}
