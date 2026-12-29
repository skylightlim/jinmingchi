// 水面：和理论对。波包走多快、开尔文尾迹的角度、能量、网格跟着船走时不断开；再量一量一步多少毫秒。用法：water_test 哪部分 [出图目录]
#include "JmcApp.h"
#include "JmcWater.h"
#include "testing.h"
#include <chrono>

using namespace jmc;
using WF = WaterField;

static void image(const WF& w, const std::string& f) {        // 看一眼：坡度打光 + 白沫（PPM）
  std::FILE* o = std::fopen(f.c_str(), "wb"); if (!o) return; std::fprintf(o, "P6 %d %d 255\n", WF::NX, WF::NZ);
  for (const WF::Texel& t : w.field()) { const double s = clampd(0.38 - 2.2 * static_cast<double>(t.dx) - 1.6 * static_cast<double>(t.dz), 0, 1), k = static_cast<double>(t.foam); const unsigned char p[3] = {static_cast<unsigned char>(255 * lerpd(s * 0.55, 0.95, k)), static_cast<unsigned char>(255 * lerpd(s * 0.8, 0.97, k)), static_cast<unsigned char>(255 * lerpd(s, 1, k))}; std::fwrite(p, 1, 3, o); }
  std::fclose(o);
}

static void packets() {   // 群速 = ½√(g/k)：一段波包沿赛道走，看它的重心走多快。压力铺满两岸之间，免得窄条自己散开
  for (const double lam : {1.8, 4.0}) {
    WF w; const double k = kTau / lam, cg = 0.5 * std::sqrt(9.81 / k), dt = 1 / 30.0;
    for (int i = 0; i < WF::NX; i++) { const double x = w.x0() + (i + 0.5) * WF::CELL, e = std::exp(-std::pow(x / (1.7 * lam), 2)) * std::cos(k * x); if (std::fabs(e) > 1e-4) for (double z = -23; z < 28; z += 1.2) w.push(x, z, 0.3, 0.9, 0, 0.02 * e, 0.2); }
    const auto center = [&] { double m = 0, q = 0; for (int i = WF::NX / 2; i < WF::NX; i++) for (int j = 118; j < 138; j++) { const double a = std::pow(static_cast<double>(w.field()[static_cast<size_t>(j * WF::NX + i)].h), 2); m += a * (w.x0() + (i + 0.5) * WF::CELL); q += a; } return m / q; };
    double t = 0; for (; t < 3.6 * lam / cg; t += dt) w.step(dt); const double t1 = t, x1 = center(); for (; t < 6.6 * lam / cg; t += dt) w.step(dt);
    const double v = (center() - x1) / (t - t1); char b[80]; std::snprintf(b, sizeof b, "水：波长 %.1f 米的波包走得和理论一样快", lam); OK(b, std::fabs(v / cg - 1) < 0.06, "%.3f 应是 %.3f 米每秒", v, cg);
  }
}
static void wake(double v, const std::string& dir) {   // 匀速走的船：浪全夹在 ±19.47° 里（开尔文角），和船速无关；船小、走得快时最高的浪在夹角里侧
  WF w; double x = -30; const double dt = 1 / 30.0; for (int n = 0; n < 30 * 13; n++) { x += v * dt; w.scrollTo(x - 20); w.push(x, 2.5, 0.7, 0.45, 0, 0.12, dt); w.step(dt); }
  double in = 0, out = 0, sum = 0; int n = 0;
  for (double d = 12; d < 24; d += WF::CELL) { const int i = static_cast<int>((x - d - w.x0()) / WF::CELL); double best = 0, at = 0;
    for (int j = 12; j < WF::NZ - 12; j++) { const double z = std::fabs((j + 0.5 - 128) * WF::CELL), a = std::pow(static_cast<double>(w.field()[static_cast<size_t>(j * WF::NX + i)].h), 2); (std::atan2(z, d + 0.7) * 180 / kPi < 25 ? in : out) += a; if (a > best) { best = a; at = z; } } sum += std::atan2(at, d); n++; }
  char b[160]; std::snprintf(b, sizeof b, "水：船速 %.1f 米每秒，浪都夹在开尔文角里（19.5°，离船近的地方边上会糊开几度）", v); OK(b, out < 0.03 * in, "外面占 %.1f%%，最高的浪在 %.1f°", 100 * out / in, sum / n * 180 / kPi);
  if (v < 3.5) OK("水：慢船最高的浪贴着夹角的边", sum / n * 180 / kPi > 14.5 && sum / n * 180 / kPi < 20.5, "%.1f°", sum / n * 180 / kPi);
  if (!dir.empty()) image(w, dir + "/wake-" + std::to_string(static_cast<int>(v * 10)) + ".ppm");
}
static void still() {
  WF w; w.splash(0, 2.5, 0.8, 0.3); w.step(1 / 60.0); double e = w.energy(); const double e0 = e; bool down = e > 0; for (int i = 0; i < 200; i++) { w.step(1 / 40.0); if (i % 25 == 0) { const double q = w.energy(); down = down && q <= e * 1.0001; e = q; } }
  OK("水：没人动它就慢慢平下来", down && e < 0.7 * e0, "%.3g → %.3g", e0, e);
  WF a, b; for (int i = 0; i < 150; i++) { if (i % 20 == 0) { a.splash(3, 1, 0.5, 0.2); b.splash(3, 1, 0.5, 0.2); } a.step(1 / 40.0); b.step(1 / 40.0); if (i == 110) b.scrollTo(4.4); }
  double worst = 0, big = 0; for (double x = -15; x < 15; x += 0.31) for (double z = -12; z < 15; z += 0.37) { worst = std::max(worst, std::fabs(a.height(x, z) - b.height(x, z))); big = std::max(big, std::fabs(a.height(x, z))); }
  OK("水：网格跟着船挪，浪还在原地", b.x0() - a.x0() > 4 && worst < 0.02 * big, "差 %.2g / 浪高 %.2g", worst, big);
  WF z; for (int i = 0; i < 60; i++) z.step(1 / 60.0); double q = 0; for (const WF::Texel& t : z.field()) q = std::max(q, std::fabs(static_cast<double>(t.h))); OK("水：没动静就是平的", q < 1e-9, "%g", q);
}
static void real(const std::string& dir) {   // 真的一场比赛：浪高合理、不发散，桨边有白沫；一步要多久
  App app({"T", 2, 0.5, 0, "", "", "", true, 48000, 3}, Venue{}, nullptr, [] { return 0.0; }); WF w; double t = 10, hi = 0, wet = 0, ms = 0, foamy = 0, at[2] = {}; int n = 0; bool sane = true;
  while (app.game().phase() != Phase::Race) { t += 1 / 60.0; app.frame(t); }
  for (int i = 0; i < 60 * 14; i++) { t += 1 / 60.0; app.frame(t); const auto c0 = std::chrono::steady_clock::now(); w.update(app.stage(), 1 / 60.0); ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - c0).count(); n++;
    if (i % 15 == 0) for (int j = 0; j < WF::NZ; j++) for (int k = 0; k < WF::NX; k++) {
      const WF::Texel& q = w.field()[static_cast<size_t>(j * WF::NX + k)]; const double h = static_cast<double>(q.h), x = w.x0() + (k + 0.5) * WF::CELL, z = WF::Z0 + (j + 0.5) * WF::CELL; sane = sane && std::isfinite(h); foamy = std::max(foamy, static_cast<double>(q.foam));
      double side = 9; for (int b = 0; b < 2; b++) { const Boat& B = app.stage().boat(b); if (std::fabs(x - B.x) < 6) side = std::min(side, std::fabs(z - B.z) - 0.66 * std::pow(std::max(0.03, std::cos(kPi * (x - B.x) / 12)), 0.55)); }
      if (side < 0.15) wet = std::max(wet, h); if (side > 0 && h > hi) { hi = h; at[0] = x - app.stage().boat(0).x; at[1] = side; } } }
  OK("水：真的一场比赛，船外的浪在几厘米到二十几厘米之间", sane && hi > 0.03 && hi < 0.26, "%.3f 米，离船心 %.1f 米、离船舷 %.2f 米", hi, at[0], at[1]);
  OK("水：船舷边的水不会高过船帮（离水 24 厘米）", wet < 0.2, "%.3f 米", wet); OK("水：桨边、船后有白沫", foamy > 0.3, "%.2f", foamy);
  if (!dir.empty()) image(w, dir + "/race.ppm");
  std::printf("  浪最高 %.2f 米；每帧 %.2f 毫秒（一个线程）\n", hi, ms / n);
}

int main(int argc, char** argv) {   // 几部分各跑各的（ctest 里同时跑）
  const std::string part = argc > 1 ? argv[1] : "", dir = argc > 2 ? argv[2] : "";
  if (part == "packets") packets(); else if (part == "wake3") wake(3.0, dir); else if (part == "wake45") wake(4.5, dir); else if (part == "still") still(); else if (part == "race") real(dir); else { std::printf("water_test packets|wake3|wake45|still|race [出图目录]\n"); return 2; }
  return finish();
}
