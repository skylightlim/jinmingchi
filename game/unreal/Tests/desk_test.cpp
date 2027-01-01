#include "JmcApp.h"
#include "testing.h"
#include <algorithm>
#include <cstring>
#include <set>

using namespace jmc;
static Json phone(const char* t, const char* id = "a") { return Json::obj().set("t", t).set("id", id); }

static void records() {
  Records r;
  r.record({"First", 1, 37111, false});
  r.record({"First", 0, 38444, true});
  r.record({"Second", 2, 38660, true});
  OK("Slower attempts don't replace the team's best", r.best().size() == 2 && r.best()[0].ms == 37111 && r.best()[0].lane == 1);
  r.record({"Second", 0, 36880, false});
  OK("Faster repeats move up and remember the boat", r.best().front().name == "Second" && r.best().front().lane == 0 && r.best().size() == 2);
  for (int i = 0; i < 12; ++i) r.record({"T" + std::to_string(i), 1, 42000 + i * 1000, true});
  const std::string file = r.save();
  Records fresh;
  OK("Local top eight round trip", fresh.load(file) && fresh.save() == file && fresh.best().size() == Records::LIMIT && fresh.best().back().ms == 47000);
  OK("Damaged saves cannot partially replace the table", !fresh.load("[{}]") && !fresh.load("oops") && fresh.save() == file);
  OK("Invalid drum metadata cannot be mistaken for a live race", !fresh.load(R"([{"team":"A","lane":0,"ms":40000,"real":"false"}])") && fresh.save() == file);
  OK("Names are bounded in Unicode, not bytes", Records::clean("  A  B\n") == "A B" && Records::clean("123456789012345龙湖") == "123456789012345龙" && Records::clean("\xed\xa0\x80").empty());
}

static void panel() {
  AppOptions o; o.boats = 3; o.lake = true; o.demoIdle = 1; double now = 10;
  App a(o, Venue{}, nullptr, [&] { return now; }); a.frame(now);
  Desk& d = a.desk; Game& g = a.game();
  d.show(Desk::Race, a);
  for (int i = 0; i < 200; ++i) a.frame(now += 0.02);
  OK("No demo interrupts setup", g.phase() == Phase::Lobby);
  g.onMessage(phone("join").set("team", 0), now);
  g.onMessage(phone("rdy").set("v", 1), now);
  OK("Ready phones wait while renaming", g.phase() == Phase::Lobby && g.startsIn() < 0);
  const auto paint = [&]() -> const auto& { return a.hud().draw(g, a.stage(), 1, {}, 1, 1280, 720); };
  paint(); a.frame(now += 1); paint();
  bool good = true;
  for (const auto p : {Desk::Race, Desk::Camera, Desk::Drum, Desk::Graphics}) {
    d.show(p, a);
    const auto& cmds = paint();
    const bool qr = std::any_of(cmds.begin(), cmds.end(), [](const auto& c) { return c.kind == HudCmd::Kind::Qr; });
    good &= qr == (p == Desk::Race || p == Desk::Drum);
    good &= !d.buttons.empty() && d.at(80, 30) < 0;
    for (size_t i = 0; i < d.buttons.size(); ++i) {
      const auto& b = d.buttons[i]; d.step(1);
      good &= b.x > 0 && b.y > 0 && b.x + b.w <= 100 && b.y + b.h <= 56.25;
      good &= d.at(b.x + b.w / 2, b.y + b.h / 2) == int(i) && d.focus == int(i);
    }
  }
  OK("Click targets and keyboard navigation agree, camera previews hide QR", good);
  d.show(Desk::Race, a); d.activate(Desk::Name, 0, a);
  d.commit("  湖 Dragon  ", a); d.activate(Desk::Name, 1, a); d.commit("湖 Dragon", a);
  OK("Duplicate team names rejected", !d.message.empty() && g.customName(1).empty());
  d.activate(Desk::Name, 1, a); d.commit("Guests", a);
  OK("Editing again resolves the error", d.message.empty() && g.teamName(1) == "Guests" && g.teamName(0) == "湖 Dragon");
  d.activate(Desk::Sound, 0, a); OK("Mute reaches the mixer", a.mixer().muted());
  int calls = 0;
  d.video = [&](Desk::Action, int) { ++calls; };
  d.show(Desk::Graphics, a);
  bool blocked = !d.activate(Desk::Dlss, 1, a);
  d.dlssAvailable = true; d.warmingUp = true; blocked &= !d.activate(Desk::Dlss, 1, a);
  d.warmingUp = false; d.activate(Desk::Dlss, 1, a); d.activate(Desk::Detail, 2, a);
  OK("DLSS is guarded by availability and warmup", blocked && calls == 2);
  d.show(Desk::Camera, a);
  bool angles = true;
  for (int i = 1; i < static_cast<int>(std::size(Drone::ANGLES)); ++i) {
    const auto& q = Drone::ANGLES[i];
    angles &= d.activate(Desk::Angle, i, a);
    g.onMessage(phone("hb"), now); a.frame(now += .05);
    const auto& cam = a.stage().drone();
    angles &= cam.shotName() == q.name && cam.following() == q.follows;
    if (cam.shotName() == "skyline") {
      for (int j = 0; j < 200; ++j) { g.onMessage(phone("hb"), now); a.frame(now += .05); }
      angles &= (cam.view().pos - V3{150.4, 3.1, 14.6}).len() < .5;
    }
  }
  OK("Camera buttons select every shot including the KL skyline", angles);
  d.activate(Desk::Boat, 2, a);
  for (int i = 0; i < 1800; ++i) { g.onMessage(phone("hb"), now); a.frame(now += 0.05); }
  const auto& drone = a.stage().drone();
  OK("Held crew view stays on the selected boat for 90 s", drone.shotName() == "crew" && drone.shotTeam() == 2 && (drone.view().pos - a.stage().boat(2).pos).len() < 7);
  d.activate(Desk::Angle, 0, a); d.show(Desk::Closed, a); a.frame(now += 0.01);
  OK("Auto camera and phone start resume", drone.held().empty() && g.phase() == Phase::Count);
  d.show(Desk::Race, a); d.activate(Desk::Reset, 0, a); a.frame(now += .02);
  OK("Reset clears readiness but preserves names and seats", !a.stage().busy() && g.crew(0) == 1 && !g.players()[0].ready && g.teamName(1) == "Guests" && g.phase() == Phase::Lobby);
  d.activate(Desk::Start, 0, a);
  OK("Start closes panel, locks lane names", d.page == Desk::Closed && g.phase() == Phase::Count && !g.rename(0, "Late"));
  a.frame(now += 3.5);
  g.onMessage(phone("sk").set("ts", g.t0()).set("p", 1), now);
  OK("Staged test has a scoring player", g.stats(0).strokes == 1);
  g.nearFinish(0); a.frame(now += 0.1);
  OK("Photo races never set records", g.phase() == Phase::Result && g.records().best().empty());
}

static void waiting() {
  AppOptions o; o.demoIdle = 0; double now = 100;
  App a(o, Venue{}, nullptr, [&] { return now; }); a.frame(now);
  a.desk.show(Desk::Race, a);
  Game& g = a.game();
  g.onMessage(phone("join").set("team", 0), now);
  g.onMessage(phone("join", "b").set("team", 1), now);
  for (int i = 0; i < 60; ++i) { g.onMessage(phone("hb"), now); a.frame(++now); }
  a.desk.show(Desk::Closed, a); a.frame(now += .02);
  OK("After lengthy setup only a disconnected phone lost its seat", g.crew(0) == 1 && !g.crew(1));
  for (int i = 0; i < 50; ++i) { g.onMessage(phone("hb"), now); a.frame(++now); }
  OK("Ordinary idle timeout resumes after the panel closes", !g.crew(0));
}

static void race(bool lake) {
  AppOptions o; o.demoIdle = 0; o.lake = lake; double now = 100; App a(o, Venue{}, nullptr, [&] { return now; });
  Game& g = a.game(); a.frame(now);
  g.rename(0, "On time"); g.onMessage(phone("join").set("team", 0), now);
  g.onMessage(phone("rdy").set("v", 1), now);
  int beat = 0;
  for (int i = 0; i < 4000 && g.phase() != Phase::Result; ++i) {
    a.frame(now += 0.02);
    if (g.phase() == Phase::Race && g.rel() >= beatAt(beat))
      g.onMessage(phone("sk").set("ts", g.t0() + beatAt(beat++)).set("p", 1), now);
  }
  auto& r = g.records();
  OK("Unassisted 100 m win is recorded once", g.winner() == 0 && r.best().size() == 1 && r.best()[0].name == "On time" && r.best()[0].ms == std::lround(g.finishRel() * 1000));
  for (int i = 0; i < 490; ++i) { g.onMessage(phone("hb"), now); a.frame(now += .02); }
  OK("Natural return uses the course rules", g.phase() == Phase::Lobby && a.stage().busy() == !lake);
  g.keyReset(now); a.frame(now += .02);
  OK("Hard reset also cuts a running motor", !a.stage().busy() && r.best().size() == 1 && g.dist(0) == 0 && g.crew(0) == 1);
  a.desk.show(Desk::Race, a); a.desk.activate(Desk::Clear, 0, a);
  OK("First clear click keeps times", !r.best().empty());
  a.desk.activate(Desk::Clear, 0, a);
  OK("Confirmed clear removes times only", r.best().empty() && g.teamName(0) == "On time");
}

static void mic(const std::string& root) {
  AppOptions o; o.demoIdle = 0; double now = 10; App a(o, Venue{}, nullptr, [&] { return now; });
  Desk& d = a.desk; d.show(Desk::Drum, a);
  d.microphone = [](bool) { return false; }; d.activate(Desk::Mode, 1, a);
  OK("A failed mic open keeps game drum", !a.game().realDrum() && d.micFailed);
  d.microphone = [](bool) { return true; }; d.activate(Desk::Mode, 1, a); d.activate(Desk::Lag, 1, a);
  OK("Retry opens microphone and shifts timing", a.game().realDrum() && !d.micFailed && std::fabs(a.lag() - .02) < 1e-6);
  d.activate(Desk::Calibrate, 0, a);
  const auto clip = slurp(root + "/Content/Data/audio/dagu-center-loud.pcm");
  const auto strike = [&](float gain) {
    for (int k = 0; k < 100; ++k) {
      float buffer[480] = {};
      for (int i = 0; i < 480; ++i) {
        const int offset = ((k - 20) * 480 + i) * 4;
        if (offset < 0 || offset + 4 > int(clip.size())) continue;
        int16_t sample[2]; std::memcpy(sample, clip.data() + offset, 4);
        buffer[i] = gain * (sample[0] + sample[1]) / 65536.f;
      }
      now += .01; a.hear(buffer, 480, 48000); a.frame(now);
    }
  };
  if (!clip.empty()) {
    strike(.55f); strike(.6f); strike(.65f);
    OK("Three recorded strokes calibrate a threshold", a.threshold() > .01 && a.calibration() == 3 && a.heard() == 3, "%.3f %d", a.threshold(), a.heard());
    strike(.14f); const int quiet = a.heard(); strike(.6f);
    OK("A softer transient is rejected and the next strike still heard", quiet == 3 && a.heard() == 4);
  }
  d.activate(Desk::Calibrate, 0, a); d.show(Desk::Race, a);
  OK("Leaving unfinished calibration cancels listening for samples", a.calibration() == -1);
  d.activate(Desk::Start, 0, a);
  OK("Operator demo supplies a beat without a drummer", a.game().demo() && !liveOn());
  for (int i = 0; i < 1600 && a.game().phase() != Phase::Result; ++i) a.frame(now += .05);
  OK("Demonstration finishes without affecting times", a.game().phase() == Phase::Result && a.game().records().best().empty());
  d.show(Desk::Race, a); d.activate(Desk::Reset, 0, a);
  a.game().onMessage(phone("join").set("team", 0), now);
  d.activate(Desk::Start, 0, a);
  d.show(Desk::Drum, a); OK("Live mode cannot change during countdown", liveOn() && !d.activate(Desk::Mode, 0, a));
  d.activate(Desk::Reset, 0, a); d.show(Desk::Drum, a); d.activate(Desk::Mode, 0, a);
  OK("Game drum mode stops live hits and clears the meter", !liveOn() && !a.game().realDrum() && a.heard() == 0 && a.earLevel() == 0);
}
int main(int argc, char** argv) {
  records(); panel(); waiting(); race(false); race(true); mic(argc > 1 ? argv[1] : ".");
  Bank bank; int men = 0; std::set<int> faces, outfits;
  for (const auto& p : bank.people()) if (p.man) { ++men; faces.insert(p.kind); outfits.insert(p.coat); }
  OK("Half the 48 spectators are men with four faces and six robe colours", men == 24 && Bank::watchers() == 48 && faces.size() == 4 && outfits.size() == 6);
  return finish();
}
