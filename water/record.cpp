// record.cpp: rows a real race with the game's own code (demo crews) and writes what the water, the boats, the paddles and the drops do, picture by picture, for metahuman/jobs/water.py.
// Build and run: water/record.sh [first second of the race] [pictures] [boats]. Metres and the game's axes (x to the finish, y up, z to starboard); x and z count from the red boat, so it stays in the middle.
#include "JmcApp.h"
#include "JmcSpray.h"
#include "JmcWater.h"
#include <cstdio>
#include <cstdlib>
#include <string>
using namespace jmc;
using WF = WaterField;
static constexpr int CX = 256, CZ = 128, FPS = 24, SUB = 3;      // the cut-out: 56 x 28 m, 22 cm a cell; three steps of the game to a picture (72 a second)
int main(int argc, char** argv) {
  const double from = argc > 1 ? std::atof(argv[1]) : 4; const int count = argc > 2 ? std::atoi(argv[2]) : 240, boats = argc > 3 ? std::atoi(argv[3]) : 2; const std::string dir = argc > 4 ? argv[4] : ".";
  AppOptions o; o.room = "T"; o.boats = boats; o.demoIdle = 0.5; o.people = 0; o.seed = 3; App app(o, Venue{}, nullptr, [] { return 0.0; }); WF w; Spray spray(7); double t = 10, race = 0; const double dt = 1.0 / (FPS * SUB);
  std::FILE *f = std::fopen((dir + "/field.bin").c_str(), "wb"), *m = std::fopen((dir + "/drops.bin").c_str(), "wb"), *j = std::fopen((dir + "/race.json").c_str(), "wb"); if (!f || !m || !j) return 1;
  for (int k = 0; k < FPS * SUB * 90 && app.game().phase() != Phase::Race; k++) { t += dt; app.frame(t); w.update(app.stage(), dt); }
  if (app.game().phase() != Phase::Race) { std::printf("no race began\n"); return 1; }
  std::fprintf(j, "{\"fps\": %d, \"nx\": %d, \"nz\": %d, \"cell\": %g, \"boats\": %d, \"pictures\": [\n", FPS, CX, CZ, WF::CELL, boats); int n = 0; size_t most = 0; float hi = 0;
  for (int k = 0; n < count; k++) {
    if (race >= from && k % SUB == 0) {
      const Boat& R = app.stage().boat(0); const int i0 = static_cast<int>(std::floor((R.x - 38 - w.x0()) / WF::CELL)), j0 = static_cast<int>(std::floor((R.z + 5 - 14.08 - WF::Z0) / WF::CELL));
      if (i0 < 0 || i0 + CX > WF::NX) { std::printf("cut-out leaves the field: %d\n", i0); return 1; }
      for (int b = 0; b < CZ; b++) std::fwrite(&w.field()[static_cast<size_t>((b + j0) * WF::NX + i0)], sizeof(WF::Texel), CX, f);
      for (int b = 0; b < CZ; b++) for (int a = 0; a < CX; a++) hi = std::max(hi, w.field()[static_cast<size_t>((b + j0) * WF::NX + i0 + a)].h);
      std::fprintf(j, "%s{\"t\": %.4f, \"x\": %.5f, \"x0\": %.5f, \"z0\": %.5f, \"boats\": [", n ? ",\n" : "", race, R.x, w.x0() + i0 * WF::CELL - R.x, WF::Z0 + j0 * WF::CELL - R.z);
      for (int b = 0; b < boats; b++) {
        const Boat& B = app.stage().boat(b); std::fprintf(j, "%s{\"pos\": [%.5f, %.5f, %.5f], \"q\": [%.6f, %.6f, %.6f, %.6f], \"v\": %.3f, \"tiller\": %.4f, \"row\": [", b ? ", " : "", B.pos.x - R.x, B.pos.y, B.pos.z - R.z, B.rot.x, B.rot.y, B.rot.z, B.rot.w, B.v, B.steer.tiller);
        for (int i = 0; i < cfg::SEATS; i++) { const Rower& r = B.rowers[i]; const double wa = r.weight(Act::RowA), wb = r.weight(Act::RowB); std::fprintf(j, "%s[%.4f, %.4f, %.3f, %.3f]", i ? ", " : "", r.time[static_cast<int>(Act::RowA)], r.time[static_cast<int>(Act::RowB)], wa, wb); }
        std::fprintf(j, "]}");
      }
      const auto& M = spray.motes(); int c = 0; for (const Mote& q : M) c += q.kind == Mote::Kind::Drop || q.kind == Mote::Kind::Mist; std::fprintf(j, "], \"drops\": %d}", c); most = std::max(most, static_cast<size_t>(c));
      for (const Mote& q : M) if (q.kind == Mote::Kind::Drop || q.kind == Mote::Kind::Mist) { const float a[9] = {static_cast<float>(q.pos.x - R.x), static_cast<float>(q.pos.y), static_cast<float>(q.pos.z - R.z), static_cast<float>(q.vel.x), static_cast<float>(q.vel.y), static_cast<float>(q.vel.z), q.size, q.alpha, q.kind == Mote::Kind::Mist ? 1.f : 0.f}; std::fwrite(a, sizeof a, 1, m); }
      if (n % 24 == 0) std::printf("%.1f s  x %.1f m  %.2f and %.2f m/s  drops %d\n", race, R.x, R.v, boats > 1 ? app.stage().boat(1).v : 0.0, c);
      n++;
    }
    t += dt; race += dt; app.frame(t); if (app.game().phase() != Phase::Race) { std::printf("race over after %.1f s, %d pictures\n", race, n); break; }
    w.update(app.stage(), dt); spray.update(app.stage(), app.events(), nullptr, &w, dt);
  }
  std::fprintf(j, "\n]}\n"); std::fclose(f); std::fclose(m); std::fclose(j); std::printf("%d pictures, most drops %zu, highest wave %.2f m\n", n, most, static_cast<double>(hi)); return n == count ? 0 : 1;
}
