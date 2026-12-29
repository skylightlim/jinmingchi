// The ear for a real drum, tested with the recorded drum: played at known times, buried in crowd, lake and gong, through a bad microphone.   ear_test <game/unreal>
#include "JmcEar.h"
#include "testing.h"
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <random>
using namespace jmc;
static constexpr int SR = 48000;
using Wave = std::vector<float>;
static Wave load(const std::string& root, const char* n) {
  const std::string s = slurp(root + "/Content/Data/audio/" + n + ".pcm"); Wave w(s.size() / 4);
  for (size_t i = 0; i < w.size(); i++) { int16_t a[2]; std::memcpy(a, s.data() + i * 4, 4); w[i] = static_cast<float>(a[0] + a[1]) / 65536.f; }
  return w;
}
static double top(const Wave& w) { double m = 0; for (float v : w) m = std::max(m, std::fabs(static_cast<double>(v))); return m; }
static double starts(const Wave& w) { const double m = top(w); for (size_t i = 0; i < w.size(); i++) if (std::fabs(w[i]) > m * .08) return static_cast<double>(i) / SR; return 0; }
static void put(Wave& to, const Wave& w, double at, double gain) { const long o = std::lround(at * SR); for (size_t i = 0; i < w.size(); i++) { const long q = o + static_cast<long>(i); if (q >= 0 && q < static_cast<long>(to.size())) to[static_cast<size_t>(q)] += static_cast<float>(w[i] * gain); } }

struct Case { const char* name; double drum, crowd, lake; bool gong, bad, clip; int rate, block; double worst; int percent = 100; };
int main(int argc, char** argv) {
  const std::string root = argc > 1 ? argv[1] : ".";
  const Wave drums[] = {load(root, "dagu-center-loud"), load(root, "dagu-center-soft"), load(root, "dagu-edge-loud")}, crowd = load(root, "crowd-roar"), lake = load(root, "lake"), gong = load(root, "gong"), cheer = load(root, "crowd-cheer");
  if (drums[0].empty()) { std::printf("no recordings\n"); return 77; }
  const Case C[] = {
      {"alone", .6, 0, 0, false, false, false, 48000, 480, .007},
      {"far away", .05, .004, .004, false, false, false, 48000, 512, .007},
      {"crowd and lake", .5, .10, .10, false, false, false, 48000, 480, .007},
      {"loud crowd, gong", .5, .20, .05, true, false, false, 48000, 480, .007},
      {"laptop microphone that hears nothing below 200 Hz", .5, .10, .05, true, true, false, 48000, 441, .009, 98},
      {"so loud that the microphone distorts", 6, .3, .05, false, false, true, 48000, 1024, .009, 88},
      {"16000 samples a second", .5, .08, .05, false, false, false, 16000, 160, .007}};
  for (const Case& c : C) {
    std::mt19937 g(7); std::uniform_real_distribution<double> u(0, 1);
    Wave w(static_cast<size_t>(62 * SR)); std::vector<double> truth;
    for (double t = 0; t < 62; t += static_cast<double>(crowd.size()) / SR) put(w, crowd, t, c.crowd / top(crowd));
    for (double t = 0; t < 62; t += static_cast<double>(lake.size()) / SR) put(w, lake, t, c.lake / top(lake));
    if (c.gong) { put(w, gong, 20.3, .25 / top(gong)); put(w, cheer, 41, .3 / top(cheer)); }
    for (double t = 3; t < 59;) { const Wave& d = drums[static_cast<size_t>(u(g) * 2.999)]; put(w, d, t, c.drum * (.55 + .45 * u(g)) / top(d)); truth.push_back(t + starts(d)); t += .5 + .5 * u(g) + (u(g) < .06 ? 3 : 0); }
    if (c.bad) { double lo = 0, lo2 = 0; const double k = 1 - std::exp(-2 * 3.14159 * 200 / SR); for (float& v : w) { lo += k * (v - lo); const double h = v - lo; lo2 += k * (h - lo2); v = static_cast<float>(h - lo2); } }
    if (c.clip) for (float& v : w) v = std::max(-1.f, std::min(1.f, v));
    if (c.rate != SR) { const int q = SR / c.rate; Wave s(w.size() / static_cast<size_t>(q)); for (size_t i = 0; i < s.size(); i++) { double a = 0; for (int j = 0; j < q; j++) a += w[i * static_cast<size_t>(q) + static_cast<size_t>(j)]; s[i] = static_cast<float>(a / q); } w.swap(s); }
    Ear E; std::vector<double> got; double late = 0;
    for (size_t i = 0; i < w.size(); i += static_cast<size_t>(c.block)) { const int n = static_cast<int>(std::min(w.size() - i, static_cast<size_t>(c.block))); const double from = 100 + static_cast<double>(i) / c.rate; for (const Hit& h : E.feed(&w[i], n, c.rate, from)) { got.push_back(h.at - 100); late = std::max(late, from + static_cast<double>(n) / c.rate - h.at); } }
    int found = 0, wrong = 0; double worst = 0, sum = 0; for (double t : truth) { double e = 9; for (double q : got) if (std::fabs(q - t) < std::fabs(e)) e = q - t; if (std::fabs(e) < .06) { found++; worst = std::max(worst, std::fabs(e)); sum += e; } }
    for (double q : got) { double e = 9; for (double t : truth) e = std::min(e, std::fabs(q - t)); wrong += e >= .06; }
    std::printf("  %-52s %d of %zu heard, %d false, off by %+.1f ms on average, %.1f at worst, known after %.0f ms\n", c.name, found, truth.size(), wrong, 1000 * sum / std::max(1, found), 1000 * worst, 1000 * late);
    OK(std::string("ear: ") + c.name, found >= static_cast<int>(truth.size()) * c.percent / 100 && wrong == 0 && worst < c.worst);
  }
  // no drum at all: crowd, cheer, gong, voices
  { Wave w(static_cast<size_t>(60 * SR)); for (double t = 0; t < 60; t += static_cast<double>(crowd.size()) / SR) put(w, crowd, t, .3 / top(crowd)); for (int i = 0; i < 8; i++) put(w, cheer, 4 + i * 6.5, .4 / top(cheer)); put(w, gong, 30, .3 / top(gong));
    Ear E; int n = 0; for (size_t i = 0; i + 480 <= w.size(); i += 480) n += static_cast<int>(E.feed(&w[i], 480, SR, static_cast<double>(i) / SR).size()); OK("ear: a minute of crowd without a drum", n <= 2, "%d false hits", n); }
  { Ear E; std::vector<float> bad(480, std::nanf("")); OK("ear: broken samples do no harm", E.feed(bad.data(), 480, SR, 0).empty() && E.feed(bad.data(), 480, 0, 0).empty() && std::isfinite(E.level())); }
  return finish();
}
