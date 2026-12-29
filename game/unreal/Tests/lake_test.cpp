// The race on the real lake, 2 and 3 boats: do the boats stay in the water, does the camera stay over the water or above the bank, and clear of the lantern posts (4 m high, arms and lanterns 1 m to either side)?
#include "JmcApp.h"
#include "testing.h"
#include <map>
using namespace jmc;
int main(int argc, char**) {
  for (const int n : {2, 3}) {
    AppOptions o; o.boats = n; o.demoIdle = 25; o.people = 0; o.lake = true; o.seed = 5; double t = 10; App a(o, Venue{}, nullptr, [&] { return t; });
    const std::vector<V3> posts = course::buoys(n); std::map<std::string, double> gaps; double gap = 1e9; std::string at;
    double far = 1e9, near = 1e9, low = 1e9, most = -1e9; std::string who; double front = 1e9, held = 1e9; int crew = 0, races = 0; Phase was = Phase::Lobby;
    for (int i = 0; i < 60 * 600; i++) {
      t += 1.0 / 60; a.frame(t); const Stage& s = a.stage();
      if (was != a.game().phase() && a.game().phase() == Phase::Race) races++;
      was = a.game().phase();
      for (int b = 0; b < n; b++) for (const double f : {-5.8, 0.0, 6.6}) { const V3 p = s.boat(b).local({f, 0, 0}); far = std::min(far, p.z - course::shoreFar(p.x)); near = std::min(near, course::shoreNear(p.x) - p.z); most = std::max(most, p.x); }
      const V3 p = s.drone().view().pos; double d = 1e9; const std::string shot = std::string(phaseName(was)) + " " + s.drone().shotName();
      for (const V3& q : posts) d = std::min(d, V3{std::max(0.0, std::fabs(p.x - q.x) - 0.3), std::max(0.0, p.y - 4.1), std::max(0.0, std::fabs(p.z - q.z) - 1.0)}.len());
      if (d < gap) { gap = d; at = shot; }
      const auto ahead = [&](const Boat& w) { return (p.x - w.x) * std::cos(w.yaw) - (p.z - w.z) * std::sin(w.yaw); };       // how far before the middle of the boat the camera is
      if (std::string(s.drone().shotName()) == "cheer" && a.game().winner() >= 0) { crew++; front = std::min(front, ahead(s.boat(a.game().winner()))); }
      double& g = gaps.try_emplace(shot, 1e9).first->second; g = std::min(g, d);
      if (p.x > 175) continue;
      const bool land = p.z < course::shoreFar(p.x) || p.z > course::shoreNear(p.x); const double room = p.y - (land ? 2.9 : 0.4);        // the banks lie at most 2.3 m high beside the water
      if (room < low) { low = room; who = shot; }
    }
    if (argc > 1) for (const auto& [k, v] : gaps) std::printf("   %-16s %.2f m from a lantern post\n", k.c_str(), v);
    { Drone& D = a.stage().drone(); D.force("cheer", 0); for (int i = 0; i < 60 * 60; i++) { t += 1.0 / 60; a.frame(t); if (i < 240) continue; const Boat& w = a.stage().boat(0); const V3 p = D.view().pos; if (w.ret) continue; held = std::min(held, (p.x - w.x) * std::cos(w.yaw) - (p.z - w.z) * std::sin(w.yaw)); } D.release(); }
    OK(std::to_string(n) + " boats: the winners are seen from the front", crew > 60 * 4 * races / 2 && front > 3 && held > 3, "%d pictures, at least %.1f m before the middle of the boat, %.1f m when the view is held for a minute", crew, front, held);
    OK(std::to_string(n) + " boats: they stay in the water", races >= 3 && far > 1.5 && near > 1.5, "%d races, %.1f m from the south bank, %.1f m from the north bank, furthest x %.1f", races, far, near, most);
    OK(std::to_string(n) + " boats: the camera stays above water and banks", low > 0, "%.2f m (%s)", low, who.c_str());
    OK(std::to_string(n) + " boats: the camera stays clear of the lantern posts", gap > 0.3, "%.2f m (%s)", gap, at.c_str());
  }
  // the women: on land and clear of the posts, always inside the right part of their recording, and they wave when the boats pass
  for (const double long_ : {Bank::LAST, Bank::LONG}) {          // with the short recording and with the one that has the clapping
  const std::string how = long_ > Bank::LAST ? ", long recording: " : ": ";
  AppOptions o; o.boats = 3; o.demoIdle = 25; o.people = 0; o.lake = true; o.seed = 5; double t = 10; App a(o, Venue{}, nullptr, [&] { return t; }); a.bank().recorded(long_);
  double edge = 1e9, post = 1e9, pair = 1e9, bad = 0, jump = 0, turn = 0, hop = 0, near = 0, nearAll = 0, idle = 0, idleAll = 0, both = 0, same = 0, call = 0, callAll = 0, clap = 0, stir = 0; std::vector<double> look; std::vector<Onlooker> old;
  for (int i = 0; i < 60 * 420; i++) {
    t += 1.0 / 60; a.frame(t); const std::vector<Onlooker>& W = a.bank().people(); look.resize(W.size(), 0); if (old.empty()) old = W;
    for (size_t k = 0; k < W.size(); k++) {
      using Do = Onlooker::Do; const Onlooker &q = W[k], &w = old[k]; const double e = long_, f = q.other * e; const bool wave = q.now == Do::Wave, up = q.now == Do::Up || q.now == Do::Down; const double u0 = q.clap ? 59 : 25, u1 = q.clap ? 69 : 37, w0 = q.clap ? 70 : 38, w1 = q.clap ? 86 : 58; clap += q.clapping(); stir += wave;
      bad += q.watch < 0 || q.watch * e > 24 || (wave && (f < w0 - 1e-6 || f > w1 + 1e-6)) || (up && (f < u0 - 1e-6 || f > u1 + 1e-6)) || q.share < 0 || q.share > 1 || !(std::fabs(q.look) < 1.3);
      if (q.now == w.now) { double d = std::fabs(f - w.other * e); if (wave) d = std::min(d, w1 - w0 - d); if (q.share > 0) jump = std::max(jump, d); }
      else if (q.now == Do::Up) hop = std::max(hop, q.share); else if (q.now == Do::Watch) hop = std::max(hop, q.watch * e); else hop = std::max(hop, std::min(std::fabs(f - u1), std::min(std::fabs(f - w0), std::fabs(f - w1))));
      old[k] = q; turn = std::max(turn, std::fabs(q.look - look[k]) * 60); look[k] = q.look;
      if (a.game().phase() == Phase::Race) { const double d = a.stage().leadX() - q.at.x; if (q.seller) { callAll++; call += wave; } else { if (d > -4 && d < 4) { nearAll++; near += wave; } if (d < -40) { idleAll++; idle += wave; } } }
      for (size_t m = 0; m < k; m++) if (std::hypot(q.at.x - W[m].at.x, q.at.z - W[m].at.z) < 4 && q.waving() && W[m].waving()) { double d = std::fabs(q.x - W[m].x); d = std::min(d, 1 - d); both++; same += d < 0.08; }
      if (i) continue;
      edge = std::min(edge, course::shoreFar(q.at.x) - q.at.z); for (int p = 0; p < Bank::posts(); p++) post = std::min(post, std::hypot(q.at.x - Bank::post(p).x, q.at.z - Bank::post(p).z)); for (size_t m = 0; m < k; m++) pair = std::min(pair, std::hypot(q.at.x - W[m].at.x, q.at.z - W[m].at.z));
    }
  }
  OK("on the bank" + how + "the women stand on the bank", edge > 6 && post > 1.2 && pair > 0.85, "%.1f m from the water, %.2f m from a post, %.2f m from each other", edge, post, pair);
  OK("on the bank" + how + "the women's movement stays inside its recording", bad == 0 && jump < 0.55 && hop < 0.4 && turn < 3, "%.0f bad, at most %.2f pictures a frame, %.2f where one movement meets the next, heads turn at most %.2f rad/s", bad, jump, hop, turn);
  OK("on the bank" + how + "they wave when the boats pass", nearAll > 0 && near / nearAll > 0.75 && idle / std::max(1.0, idleAll) < 0.05, "%.2f waving beside the boats, %.2f long before", near / std::max(1.0, nearAll), idle / std::max(1.0, idleAll));
  OK("on the bank" + how + "the sellers behind the stalls call now and then", a.bank().people().size() == size_t(Bank::watchers()) + 8 && callAll > 0 && call / callAll > 0.02 && call / callAll < 0.25, "%.2f of the race", call / std::max(1.0, callAll));
  OK("on the bank" + how + "neighbours do not wave in step", both > 0 && same / both < 0.25, "%.2f of the time (by chance it would be 0.16)", same / std::max(1.0, both));
  OK("on the bank" + how + "some wave, some clap", long_ > Bank::LAST ? clap / stir > 0.25 && clap / stir < 0.75 : clap == 0, "%.2f of the joy is clapping", clap / std::max(1.0, stir));
  }
  return finish();
}
