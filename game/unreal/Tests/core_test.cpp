// 核心逻辑对网页版的标准答案（golden.mjs 现算的）。用法：core_test golden目录 项目根目录
#include "JmcCrowd.h"
#include "JmcDrumPlan.h"
#include "JmcEngineSynth.h"
#include "JmcJson.h"
#include "JmcLink.h"
#include "JmcMixer.h"
#include "JmcPhysics.h"
#include "JmcQr.h"
#include "JmcRules.h"
#include "JmcWaterSynth.h"
#include "JmcSpring.h"
#include "testing.h"
#include <cstring>

using namespace jmc;

static std::vector<float> floats(const std::string& p) { const std::string s = slurp(p); std::vector<float> v(s.size() / 4); std::memcpy(v.data(), s.data(), v.size() * 4); return v; }

static void rules(const Json& G) {
  const Json& c = G["cfg"];
  bool same = c["SEATS"].num() == cfg::SEATS && c["LEN"].num() == cfg::LEN && c["LIMIT"].num() == cfg::LIMIT && c["COUNT"].num() == cfg::COUNT && c["BPM0"].num() == cfg::BPM0
      && c["BPM1"].num() == cfg::BPM1 && c["BPM_STEP"].num() == cfg::BPM_STEP && c["BASE"].num() == cfg::BASE && c["PERFECT"].num() == cfg::PERFECT && c["GOOD"].num() == cfg::GOOD
      && c["PACER"].num() == cfg::PACER && c["RESULT"].num() == cfg::RESULT;
  for (size_t i = 0; i < 5; i++) same = same && c["SYNC"].items()[i].num() == cfg::SYNC[i];
  OK("规则：常数和 src/rules.js 一样", same);
  bool ok = true;
  for (size_t i = 0; i < 3; i++) { const auto& t = G["teams"].items()[i].items(); const TeamInfo& m = teamInfo(static_cast<int>(i)); ok = ok && t[0].str() == m.name && t[1].str() == m.shortName && t[2].num() == m.color && t[3].num() == m.light && t[4].num() == m.dark; }
  OK("规则：队名和颜色一样", ok);
  ok = true; int k = 0;
  for (const Json& b : G["beats"].items()) ok = ok && beatAt(k++) == b.num();
  OK("规则：鼓点时刻逐拍完全相等", ok && k == 200);
  ok = true;
  for (const Json& r : G["near"].items()) { const auto& a = r.items(); const NearBeat n = nearestBeat(a[0].num()); ok = ok && (n.ok ? n.k : -1) == a[1].num() && n.err == a[2].num(); }
  OK("规则：最近一拍完全相等", ok);
  ok = true;
  for (const Json& r : G["judge"].items()) { const auto& a = r.items(); const Judged j = judge(a[0].num(), a[1].num()); ok = ok && j.v == a[2].num() && static_cast<int>(j.grade) - 1 == a[3].num(); }
  OK("规则：判定完全相等", ok);
  ok = true;
  for (const Json& r : G["strikes"].items()) {
    const auto& a = r.items(); const Strike s = strikeAt(static_cast<int>(a[0].num()), static_cast<int>(a[1].num()));
    ok = ok && s.left == a[2].truthy() && s.lat == a[3].num() && s.vel == a[4].num() && s.edge == a[5].truthy() && s.accent == a[6].truthy() && s.u == a[7].num();
  }
  OK("鼓谱：每一下完全相等（三面鼓各 123 下）", ok);
  OK("规则：离谱的时刻不会卡死", !nearestBeat(1e12).ok && !nearestBeat(std::nan("")).ok && !nearestBeat(-3).ok);
}

static void json() {
  Json j;
  const std::string s = R"( {"t":"sk","id":"ab\u4e2d\ud83d\ude00","ts":12.345,"p":0.6,"a":[1,-2.5e3,true,null,[]],"o":{}} )";
  OK("JSON：读得懂手机的消息", Json::parse(s.data(), s.size(), j) && j["t"].str() == "sk" && j["id"].str() == "ab中😀" && j["ts"].num() == 12.345 && j["a"].items()[1].num() == -2500 && j["没有"].kind() == Json::Kind::Null);
  Json k; const std::string d = j.dump();
  OK("JSON：写出来再读回来一样", Json::parse(d.data(), d.size(), k) && k.dump() == d, "%s", d.c_str());
  bool bad = true;
  for (const std::string x : {"", "{", "{\"a\":}", "[1,]", "tru", "1 2", "\"\\x\"", "nan", "{\"a\" 1}", "[[[[[[[[[[[[[[[[[[[[1]]]]]]]]]]]]]]]]]]]]", "\"abc"}) bad = bad && !Json::parse(x.data(), x.size(), k);
  OK("JSON：坏的一律不收", bad);
  bool exact = true; Rng r(5);
  for (int i = 0; i < 2000; i++) { const double v = (r.next() - 0.5) * std::pow(10, r.range(-3, 6)); const std::string t = Json(v).dump(); Json q; exact = exact && Json::parse(t.data(), t.size(), q) && q.num() == v; }
  OK("JSON：小数一位不差（对时要原样回给手机）", exact);
}

// 假的中转：照 tools/relay.mjs 的样子回话
struct FakeWire : Wire {
  std::vector<std::vector<uint8_t>>* log; bool alive = true;
  explicit FakeWire(std::vector<std::vector<uint8_t>>* l) : log(l) {}
  bool send(const uint8_t* d, size_t n) override { if (alive) log->emplace_back(d, d + n); return alive; }
  void close() override { alive = false; }
};
static void link() {
  std::vector<std::vector<uint8_t>> log; FakeWire* w = nullptr; int opened = 0;
  std::vector<Json> got; std::vector<LinkState> states;
  Link L([&](const std::string&) { opened++; auto p = std::make_unique<FakeWire>(&log); w = p.get(); return p; }, Link::brokerUrl(0), "jmc/v1/LOTUS/up", "jmc/v1/LOTUS/down", 7);
  L.onMessage = [&](const Json& m) { got.push_back(m); }; L.onState = [&](LinkState s) { states.push_back(s); };
  L.tick(0); w->onOpen();
  const std::vector<uint8_t> head{0x10, 25, 0, 4, 'M', 'Q', 'T', 'T', 4, 2, 0, 30, 0, 13, 'j', 'm', 'c'};
  OK("连线：CONNECT 包对", log.size() == 1 && log[0].size() == 27 && std::equal(head.begin(), head.end(), log[0].begin()));
  OK("连线：没连上之前发不出去", !L.send(Json::obj().set("t", "st")));
  const uint8_t ack[] = {0x20, 2, 0, 0}, sub[] = {0x90, 3, 0, 1, 0};
  w->onData(ack, 2); w->onData(ack + 2, 2);                      // 半个包分两次到
  OK("连线：订阅手机发来的主题", log.size() == 2 && log[1][0] == 0x82 && std::string(log[1].begin() + 6, log[1].end() - 1) == "jmc/v1/LOTUS/up");
  w->onData(sub, 5);
  OK("连线：在线", L.state() == LinkState::Online && L.send(Json::obj().set("t", "st").set("big", std::string(300, 'x'))));
  const auto& p = log.back();
  OK("连线：PUBLISH 长包的长度编码对", p[0] == 0x30 && (p[1] & 127) + p[2] * 128 == static_cast<int>(p.size()) - 3 && std::string(p.begin() + 5, p.begin() + 22) == "jmc/v1/LOTUS/down");
  const std::string topic = "jmc/v1/LOTUS/up", body = "{\"t\":\"hi\",\"id\":\"x\"}";
  std::vector<uint8_t> m;
  for (int i = 0; i < 3; i++) { m.push_back(0x30); m.push_back(static_cast<uint8_t>(2 + topic.size() + body.size())); m.push_back(0); m.push_back(static_cast<uint8_t>(topic.size())); m.insert(m.end(), topic.begin(), topic.end()); m.insert(m.end(), body.begin(), body.end()); }
  w->onData(m.data(), 30); w->onData(m.data() + 30, m.size() - 30);
  OK("连线：粘在一起、切成两半的消息都收全", got.size() == 3 && got[2]["id"].str() == "x");
  log.clear(); L.tick(8); OK("连线：六秒一次心跳", log.size() == 1 && log[0] == std::vector<uint8_t>({0xc0, 0}));
  w->onClosed(); OK("连线：断了", L.state() == LinkState::Offline && !L.send(Json::obj()));
  L.tick(8.3); const int a = opened; L.tick(8.6); OK("连线：半秒后重连", a == 1 && opened == 2);
  L.tick(40); OK("连线：老半天连不上就放弃这次，等下再连", L.state() == LinkState::Offline);
  w->alive = true; const uint8_t junk[] = {0x30, 0xff, 0xff, 0xff, 0xff, 0xff, 1}; L.tick(45); w->onOpen(); w->onData(junk, sizeof junk);
  OK("连线：坏数据不会读过头，断开重连", L.state() == LinkState::Offline);
  const std::string room = Link::randomRoom(99);
  OK("房间号：五个好认的字", room.size() == 5 && room.find_first_of("IO01") == std::string::npos);
}

static void qr(const Json& G, const std::string& dir) {
  bool size = true; int i = 0;
  for (const Json& t : G["qr"].items()) {
    const QrCode q = makeQr(t.items()[0].str());
    size = size && q.size == static_cast<int>(t.items()[1].num());
    const int px = 6, n = (q.size + 8) * px;
    std::FILE* f = std::fopen((dir + "/qr" + std::to_string(i++) + ".pgm").c_str(), "wb");
    std::fprintf(f, "P5 %d %d 255\n", n, n);
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) std::fputc(q.dark(y / px - 4, x / px - 4) ? 0 : 255, f);
    std::fclose(f);
  }
  OK("二维码：版本和网页版选的一样", size && i == 4);
  OK("二维码：太长就不出", makeQr(std::string(300, 'a')).size == 0);
  // 真的扫一遍
  bool read = true;
  for (int k = 0; k < i; k++) {
    std::FILE* p = popen(("zbarimg -q --raw " + dir + "/qr" + std::to_string(k) + ".pgm 2>/dev/null").c_str(), "r"); char b[600] = {}; const size_t n = p ? std::fread(b, 1, sizeof b - 1, p) : 0; if (p) pclose(p);
    std::string s(b, n); while (!s.empty() && s.back() == '\n') s.pop_back();
    if (s != G["qr"].items()[static_cast<size_t>(k)].items()[0].str()) { read = false; std::printf("   第 %d 张扫出来是「%s」\n", k, s.c_str()); }
  }
  OK("二维码：zbarimg 扫得出原文", read);
}

static void sounds(const std::string& dir) {
  {
    const std::vector<float> g = floats(dir + "/water.f32"); const size_t n = g.size() / 2; std::vector<float> L(n), R(n);
    WaterSynth w(48000, 99);
    w.add({.exit = false, .gain = 1, .pan = -0.3, .lp = 16000, .size = 1.1, .depth = 0.9, .bright = 1.05, .power = 1, .mess = 0.1, .seed = 12345}, 0);
    w.add({.exit = true, .gain = 0.8, .pan = 0.2, .lp = 12000, .size = 0.95, .depth = 1.1, .bright = 0.9, .power = 0.8, .mess = 0.5, .seed = 777}, 14400);
    w.add({.exit = false, .gain = 0.6, .pan = 0.7, .lp = 5000, .size = 0.8, .depth = 1.2, .bright = 1.2, .power = 1.2, .mess = 0.9, .seed = 4000000000u}, 20001);
    for (size_t f = 0; f < n; f += 128) w.render(&L[f], &R[f], static_cast<int64_t>(f), static_cast<int>(std::min<size_t>(128, n - f)));
    double worst = 0, pk = 0; for (size_t i = 0; i < n; i++) { worst = std::max({worst, std::fabs(static_cast<double>(L[i] - g[i])), std::fabs(static_cast<double>(R[i] - g[n + i]))}); pk = std::max(pk, std::fabs(static_cast<double>(g[i]))); }
    OK("桨声：和网页版逐个采样一样", n == 48000 && pk > 0.05 && worst < 1e-5, "最大差 %g，峰值 %g", worst, pk);
  }
  {
    const std::vector<float> g = floats(dir + "/engine.f32"); std::vector<float> x(g.size()); EngineSynth e(48000, 4242);
    for (size_t f = 0; f < x.size(); f += 128) { const double t = static_cast<double>(f) / 48000; e.rpm = 900 + 2600 * std::min(1.0, t); e.load = 0.2 + 0.4 * t; e.miss = t < 0.5 ? 0.2 : 0.02; e.gain = 0.6; e.render(&x[f], 128); }
    double worst = 0, pk = 0; for (size_t i = 0; i < x.size(); i++) { worst = std::max(worst, std::fabs(static_cast<double>(x[i] - g[i]))); pk = std::max(pk, std::fabs(static_cast<double>(g[i]))); }
    OK("马达声：和网页版逐个采样一样", x.size() > 90000 && pk > 0.05 && worst < 1e-5, "最大差 %g，峰值 %g", worst, pk);
  }
}

static void boats(const Json& G) {
  BoatPhysics P({{0, -0.1, -5}, {0, -0.1, 5}});
  const double dt = 1.0 / 60, beat = 0.8, end = 1 + 30 * beat; double xs = 0; int k = 0; size_t r = 0;
  double ex = 0, ey = 0, ez = 0, eq = 0, ev = 0;
  for (int f = 1; f <= 60 * 44; f++) {
    const double t = f * dt;
    for (; k < 30 && 1 + k * beat <= t; k++) {
      const double bt = 1 + k * beat; xs += 1.7;
      for (int i = 0; i < 4; i++) { P.drive(0, bt + 0.04, bt + 0.34, {-3 + i * 1.7, -0.05, i % 2 ? -0.82 : 0.82}, 0.25); if (i < 2) P.drive(1, bt + 0.04, bt + 0.34, {-3 + i * 1.7, -0.05, 0.82}, 0.5, 0.8); }
    }
    std::vector<BoatCtl> c(2);
    for (int i = 0; i < 2; i++) {
      BoatCtl& b = c[static_cast<size_t>(i)]; b.lane = i ? 5 : -5; const double u = std::max(0.0, t - 36);
      if (t < end) { b.mode = BoatMode::Race; b.xs = xs * (i ? 0.9 : 1); }
      else if (t < 32) { b.mode = BoatMode::Free; b.hold = i == 1; }
      else if (t < 36) { b.mode = BoatMode::Moor; b.x0 = 40; }
      else { b.mode = BoatMode::Path; b.path = {40 + 3 * u, b.lane + 2 * std::sin(u * 0.5), -std::atan2(std::cos(u * 0.5), 3), 3, std::cos(u * 0.5), 0}; }
    }
    P.step(t, dt, c);
    for (int i = 0; i < 2; i++) {
      const auto& g = G["boats"].items()[r++].items(); const BoatPose p = P.read(i);
      ex = std::max(ex, std::fabs(p.pos.x - g[0].num())); ey = std::max(ey, std::fabs(p.pos.y - g[1].num())); ez = std::max(ez, std::fabs(p.pos.z - g[2].num()));
      const double d = std::fabs(p.q.x * g[3].num() + p.q.y * g[4].num() + p.q.z * g[5].num() + p.q.w * g[6].num()); eq = std::max(eq, 2 * std::acos(std::min(1.0, d))); ev = std::max(ev, std::fabs(p.vf - g[7].num()));
    }
  }
  OK("船：和 Rapier 算的走得一样（44 秒里差不到 2 厘米、0.2 度）", ex < 0.02 && ey < 0.005 && ez < 0.02 && eq < 0.0035 && ev < 0.02, "x %.4f y %.4f z %.4f 角 %.4f 速 %.4f", ex, ey, ez, eq, ev);

  // 莲花灯：船开马达沿 z=14 直着开过去，路上排着一串灯，灯要被船身拨开，不能留在船身里（同 tools/test.mjs）
  BoatPhysics Q({{0, -0.1, 14}}); std::vector<FloaterInit> it;
  for (int i = 0; i < 12; i++) it.push_back({20.0 + i * 3, 14 + (i % 3 - 1) * 0.3, 0, 0.1, 0.1, 12, 27});
  Q.addFloaters(it, 0.5, -25, 30);
  double worst = 9;
  for (double t = dt; t < 9; t += dt) {
    const double x = std::min(70.0, 8 * t); BoatCtl c; c.mode = BoatMode::Path; c.lane = 14; c.path = {x, 14, 0, x < 70 ? 8.0 : 0.0, 0, 0};
    Q.step(t, dt, {c}); const BoatPose b = Q.read(0);
    for (int i = 0; i < 12; i++) { const FloaterPose f = Q.readFloater(i); if (std::fabs(f.x - b.pos.x) < 5) worst = std::min(worst, std::fabs(f.z - b.pos.z)); }
  }
  OK("莲花灯：船开过去把灯拨开，不穿过船身", worst > 0.55, "离船身中线只有 %.2f 米", worst);
  double near = 9; for (int i = 0; i < 12; i++) for (int j = i + 1; j < 12; j++) { const FloaterPose a = Q.readFloater(i), b = Q.readFloater(j); near = std::min(near, std::hypot(a.x - b.x, a.z - b.z)); }
  OK("莲花灯：灯和灯不重叠", near > 0.9, "两盏灯中心只隔 %.2f 米", near);
  // 一堆灯挤在岸边漂十分钟：不出岸、不炸开、慢慢漂回自己那片水
  BoatPhysics S({{0, -0.1, -5}}); it.clear(); Rng rr(3);
  for (int i = 0; i < 70; i++) it.push_back({rr.range(-22, 22), rr.range(26, 29.4), 0, 0.1, 0.1, 12, 27});
  S.addFloaters(it, 0.5, -25, 30); double far = 0, vmax = 0; std::vector<FloaterPose> last(70);
  for (int f = 1; f <= 600 * 60; f++) { BoatCtl c; c.lane = -5; S.step(f * dt, dt, {c}); for (int i = 0; i < 70; i++) { const FloaterPose p = S.readFloater(i); far = std::max(far, p.z); if (f > 120) vmax = std::max(vmax, std::hypot(p.x - last[static_cast<size_t>(i)].x, p.z - last[static_cast<size_t>(i)].z) / dt); last[static_cast<size_t>(i)] = p; } }
  OK("莲花灯：70 盏挤成一堆也不出岸、不弹飞", far < 29.501 && vmax < 1.5, "最远 z %.2f，最快 %.2f 米/秒", far, vmax);
}

// 鼓点落在哪一帧：假装声卡每 1024 帧叫一次、每次早晚抖几毫秒，把整场的鼓排进去，再从混好的声音里量每一下的起点
static void mixer(const std::string& root) {
  const double sr = 48000, lat = 0.05;
  Mixer M(sr, 11); M.setLatency(lat); M.ambience(0);
  std::vector<float> click(2 * 4800, 0.f); const size_t pre = static_cast<size_t>(0.004 * sr);
  for (size_t i = pre; i < pre + 200; i++) click[2 * i] = click[2 * i + 1] = static_cast<float>(0.9 * std::exp(-static_cast<double>(i - pre) / 40));
  for (const Clip c : {Clip::DrumCenterLoud, Clip::DrumCenterSoft, Clip::DrumEdgeLoud, Clip::DrumEdgeSoft}) M.setClip(c, click, 2, sr);
  Rng j(8); std::vector<float> out, blk(2048);
  const double t0 = 3.2; int k = -3; bool locked = false; double nextFrame = 0;
  for (int b = 0; b * 1024 < 48 * 48000; b++) {
    const double now = b * 1024 / sr + j.next() * 0.006;       // 声卡叫我们的时刻有早有晚
    for (; nextFrame < now; nextFrame += 1.0 / 60) {
      if (!locked && nextFrame > t0 - 0.3) { M.lockClock(true); locked = true; }
      while ((k < 0 ? t0 + k : t0 + beatAt(k)) < nextFrame + 0.3) { M.drum(k < 0 ? t0 + k : t0 + beatAt(k), strikeAt(0, k), 0, {}); k++; }
    }
    M.render(blk.data(), 1024, now); out.insert(out.end(), blk.begin(), blk.end());
  }
  // 从喇叭听到第 f 帧的时刻 = f / sr + 抖动的中位数 + 延迟
  std::vector<double> hits; double prev = 0;
  for (size_t i = 0; i < out.size() / 2; i++) { const double a = std::fabs(static_cast<double>(out[2 * i])); if (a > 0.05 && (hits.empty() || static_cast<double>(i) / sr - prev > 0.3)) { hits.push_back(static_cast<double>(i) / sr); prev = hits.back(); } }
  double worst = 0, gap = 0; const size_t n = hits.size();
  for (size_t i = 0; i < n; i++) { const int q = static_cast<int>(i) - 3; const double want = q < 0 ? t0 + q : t0 + beatAt(q); worst = std::max(worst, std::fabs(hits[i] + lat + 0.003 - want)); if (q > 0) gap = std::max(gap, std::fabs((hits[i] - hits[i - 1]) - (beatAt(q) - beatAt(q - 1)))); }
  OK("鼓点：声卡早晚抖 6 毫秒，每一下仍在拍上（差不到 3.5 毫秒）", n > 40 && worst < 0.0035, "%zu 下，最多差 %.2f 毫秒", n, worst * 1000);
  OK("鼓点：相邻两下的间隔差不到 0.1 毫秒（量起点本身就有一两个采样的误差）", gap < 5 / sr, "最多差 %.3f 毫秒", gap * 1000);

  // 真录音跑一遍：不爆音、比赛结束后排好的鼓能取消
  Mixer R(sr, 5); const auto wav = [&](const char* f) { const std::string s = slurp(root + "/audio/" + f + ".wav"); std::vector<float> v; const size_t p = s.find("data"); if (p != std::string::npos) for (size_t i = p + 8; i + 1 < s.size(); i += 2) { int16_t x; std::memcpy(&x, &s[i], 2); v.push_back(static_cast<float>(x) / 32768.f); } return v; };
  R.setClip(Clip::DrumCenterLoud, wav("dagu-center-loud"), 2, 44100); R.setClip(Clip::DrumCenterSoft, wav("dagu-center-soft"), 2, 44100);
  R.setClip(Clip::DrumEdgeLoud, wav("dagu-edge-loud"), 2, 44100); R.setClip(Clip::DrumEdgeSoft, wav("dagu-edge-soft"), 2, 44100);
  double pk = 0, late = 0; bool finite = true; const int m1 = R.engineStart({0.3, 0.6}); R.pull({-0.4, 0.8}); R.sputter({0.2, 0.7}); R.tick();
  for (int b = 0; b < 48000 * 6 / 480; b++) {
    const double now = b * 0.01;
    if (b % 75 == 10 && b < 420) for (int t = 0; t < 2; t++) { R.drum(now + 0.2, strikeAt(t, b / 75), t, {t ? 0.4 : -0.4, 0.9}); PaddleSound p; p.pan = t ? 0.5 : -0.5; R.paddle(now + 0.1, p); p.exit = true; R.paddle(now + 0.45, p); }
    if (b == 100) R.engineSet(m1, 3000, 0.7, 0.5, -0.2);
    if (b == 250) R.engineStop(m1);
    if (b == 425) { R.drum(now + 0.3, strikeAt(0, 0), 0, {}); R.hush(); }
    R.render(blk.data(), 480, now);
    for (size_t i = 0; i < 960; i++) { finite = finite && std::isfinite(blk[i]); pk = std::max(pk, std::fabs(static_cast<double>(blk[i]))); if (b > 580) late = std::max(late, std::fabs(static_cast<double>(blk[i]))); }
  }
  OK("混音：鼓、桨、马达一起响，不爆音", finite && pk > 0.2 && pk <= 1.0, "峰值 %.3f", pk);
  OK("混音：收场后静下来", late < 0.025, "还剩 %.4f", late);
}

// 岸上的人：站位、衣色、整场的动作逐人对
static void crowd(const std::string& dir, const std::string& root) {
  const std::string gs = slurp(dir + "/crowd.json"), vs = slurp(root + "/unreal/Content/Data/venue.json"); Json G; Venue venue;
  const bool got = Json::parse(gs.data(), gs.size(), G) && Venue::parse(vs, venue);
  OK("场地：树、灯、平座站位读得进来", got && venue.trunks.size() == 69 && venue.lamps.size() == 233 && venue.balconies.size() == 79);
  if (!got) return;
  Crowd C(venue, false); const auto& P = C.people();
  std::vector<const Person*> market, seen, hero;
  for (const Person& p : P) (p.place == Person::Place::Press ? hero : p.place == Person::Place::Stall || p.place == Person::Place::Fixed || p.place == Person::Place::Stroll ? market : seen).push_back(&p);
  const auto &gm = G["market"].items(), &gp = G["people"].items(), &gh = G["hero"].items();
  const auto near = [](double a, double b) { return std::fabs(a - b) < 1e-6; };
  const auto dye = [&](const Person& p, const std::vector<Json>& a, size_t o) { const double v[] = {p.dye.tunic.x, p.dye.tunic.y, p.dye.tunic.z, p.dye.pants.x, p.dye.pants.y, p.dye.pants.z, p.dye.accent.x, p.dye.accent.y, p.dye.accent.z}; for (size_t i = 0; i < 9; i++) if (std::fabs(v[i] - a[o + i].num()) > 1e-5) return false; return true; };
  bool ok = market.size() == gm.size(); size_t bad = 0;
  for (size_t i = 0; ok && i < gm.size(); i++) { const auto& a = gm[i].items(); const Person& p = *market[i]; const bool still = p.place != Person::Place::Stroll;
    if (!(a[0].str() == kindName(p.kind) && a[1].str() == moveName(p.b) && near(a[6].num(), p.clock) && dye(p, a, 7) && (!still || (near(a[2].num(), p.pos.x) && near(a[3].num(), p.pos.y) && near(a[4].num(), p.pos.z) && near(a[5].num(), p.face))))) { ok = false; bad = i; } }
  OK("小吃摊、散步的：每个人是谁、站哪、穿什么都一样", ok, "%zu 对 %zu，第 %zu 个不对", market.size(), gm.size(), bad);
  ok = seen.size() == gp.size(); bad = 0;
  for (size_t i = 0; ok && i < gp.size(); i++) { const auto& a = gp[i].items(); const Person& p = *seen[i];
    if (!(a[0].str() == kindName(p.kind) && a[1].truthy() == (p.place == Person::Place::Row) && near(a[2].num(), p.pos.x) && near(a[3].num(), p.pos.y) && near(a[4].num(), p.pos.z) && near(a[5].num(), p.face) && near(a[6].num(), p.scale) && near(a[7].num(), p.rate) && a[8].truthy() == p.raceOnly && near(a[9].num(), p.seed) && dye(p, a, 10))) { ok = false; bad = i; } }
  // the old crowd is not used any more (28 Dec 2026):   OK("看客：每个人是谁、站哪、多高、穿什么都一样", ok, "%zu 对 %zu，第 %zu 个不对", seen.size(), gp.size(), bad);
  ok = hero.size() == gh.size();
  for (size_t i = 0; ok && i < gh.size(); i++) { const auto& a = gh[i].items(); const Person& p = *hero[i]; ok = a[0].str() == kindName(p.kind) && a[1].str() == moveName(p.b) && near(a[2].num(), p.pos.x) && near(a[4].num(), p.pos.z) && near(a[6].num(), p.clock) && dye(p, a, 7); }
  OK("记者区：六个人都一样", ok);
  bool em = C.emitters().size() == G["emit"].items().size();
  for (size_t i = 0; em && i < C.emitters().size(); i++) { bool any = false; for (const Json& e : G["emit"].items()) { const auto& a = e.items(); const Emitter& q = C.emitters()[i]; any = any || (near(a[0].num(), q.pos.x) && near(a[1].num(), q.pos.y) && near(a[2].num(), q.pos.z) && a[3].truthy() == q.smoke); } em = any; }
  OK("小吃摊：冒热气、冒烟的位置一样", em);

  const double dt = 1.0 / 60; size_t fi = 0; double wp = 0, wc = 0, wl = 0, wy = 0; size_t wrong = 0, flashes = 0;
  for (int f = 1; f <= 60 * 79; f++) {
    const double t = f * dt; const Phase ph = t < 12 ? Phase::Lobby : t < 15 ? Phase::Count : t < 60 ? Phase::Race : t < 69 ? Phase::Result : Phase::Lobby;
    C.update(ph, t < 15 ? 0 : t < 60 ? (t - 15) * 3.1 : 139.5, t, dt); flashes += C.takeFlashes().size();
    if (f % 60) continue;
    const Json& F = G["frames"].items()[fi++]; const auto& cl = F["clips"].items();
    for (size_t i = 0; i < seen.size(); i++) { const auto& a = cl[i].items(); const Person& p = *seen[i]; wrong += !(a[0].str() == moveName(p.a) && a[1].str() == moveName(p.b) && near(a[2].num(), p.t0) && near(a[3].num(), p.phB)); }
    wl = std::max(wl, std::fabs(F["look"].items()[0].num() - C.lookX()));
    for (size_t i = 0; i < hero.size(); i++) wy = std::max(wy, std::fabs(F["hero"].items()[i].num() - hero[i]->yaw));
    size_t w = 0; for (const Person* p : market) { if (p->place != Person::Place::Stroll) continue; const auto& a = F["walk"].items()[w++].items(); wp = std::max(wp, std::hypot(a[0].num() - p->pos.x, a[1].num() - p->pos.z)); wc = std::max(wc, std::fabs(a[3].num() - p->clock)); }
  }
  OK("看客：79 秒里每个人每一秒的动作都一样", wrong == 0 && fi == 79, "%zu 处不同", wrong);
  OK("看客：望向哪儿、摄影师跟拍的转身一样", wl < 1e-6 && wy < 1e-6, "%.2g %.2g", wl, wy);
  OK("散步、追跑：走到哪、迈到哪一步都一样", wp < 1e-6 && wc < 1e-6, "%.2g 米 %.2g 秒", wp, wc);
  OK("闪光灯：比赛时此起彼伏", flashes > 120 && flashes < 420, "%zu 下", flashes);
  Crowd U(venue, true); size_t n = 0; double close = 9;
  for (const Person& p : U.people()) if (U.shown(p) && p.place != Person::Place::Stroll) { n++; for (const Person& q : U.people()) if (&q != &p && U.shown(q) && q.place != Person::Place::Stroll && std::fabs(q.pos.y - p.pos.y) < 1) close = std::min(close, std::hypot(q.pos.x - p.pos.x, q.pos.z - p.pos.z)); }
  { const Crowd A(venue, true, 0); size_t here = 0, was = 0, stay = 0, all = 0; for (size_t i = 0; i < A.people().size(); i++) { const Person& p = A.people()[i]; if (!A.shown(p)) continue; was++; const bool h = U.shown(U.people()[i]); here += h; if (p.place != Person::Place::Bank && p.place != Person::Place::High && p.place != Person::Place::Row) { all++; stay += h; } }
    for (const int want : {300, 250, 200}) { const Crowd F(venue, true, want); size_t n2 = 0, s2 = 0; bool inside = true; for (size_t i = 0; i < F.people().size(); i++) { const Person& p = F.people()[i]; if (!F.shown(p)) continue; n2++; inside = inside && U.shown(U.people()[i]); s2 += p.place != Person::Place::Bank && p.place != Person::Place::High && p.place != Person::Place::Row; }
      OK("看客：说来多少就来多少", n2 == static_cast<size_t>(want) && inside && s2 == all, "要 %d，来 %zu", want, n2); }
    OK("看客：减到四百来人，摊主、散步的、记者一个不少（对不上就重跑 Tools/crowd/thin.py）", here > 350 && here < 480 && was > 600 && stay == all, "%zu 人里留 %zu", was, here); }
  { // 衣色：紧挨着的两个人不撞衫（同一套颜色在线性 RGB 里差不到 0.05），站位、动作和不换衣色时一样
    const auto same = [&](const Crowd& W) { size_t k = 0; const auto& Q = W.people(); for (size_t i = 0; i < Q.size(); i++) for (size_t j = 0; j < i; j++) { const Person &a = Q[i], &b = Q[j]; if (!W.shown(a) || !W.shown(b) || a.place == Person::Place::Stroll || b.place == Person::Place::Stroll || a.place == Person::Place::Press || b.place == Person::Place::Press) continue; k += std::fabs(a.pos.y - b.pos.y) < 1 && std::hypot(a.pos.x - b.pos.x, a.pos.z - b.pos.z) < 1.5 && (a.dye.tunic - b.dye.tunic).len() < 0.05; } return k; };
    const size_t now = same(U), web = same(C); OK("看客：站在一起的人不撞衫", now <= 3 && web > 20, "%zu 对太像，网页版的配色有 %zu 对", now, web);
  }
  // 每个人用第几张脸：同一张脸隔得远；动作放到第几秒都在这段动作里头（绕回来了，不会停在最后一帧）
  const int many[] = {20, 18, 24, 8, 8, 8, 5}; const std::vector<int> face = U.faces(many); double twin[7]; int used[7] = {}; bool in = true; for (double& d : twin) d = 1e9;
  for (size_t i = 0; i < U.people().size(); i++) { const Person& p = U.people()[i]; if (!U.shown(p)) continue; const size_t k = static_cast<size_t>(p.kind); in = in && face[i] >= 0 && face[i] < many[k]; used[k] = std::max(used[k], face[i] + 1); if (p.place == Person::Place::Stroll) continue; for (size_t j = 0; j < i; j++) { const Person& q = U.people()[j]; if (U.shown(q) && q.kind == p.kind && face[j] == face[i] && q.place != Person::Place::Stroll) twin[k] = std::min(twin[k], (q.pos - p.pos).len()); } }
  double least = 1e9; for (const double d : twin) least = std::min(least, d); bool all = true; for (size_t k = 0; k < 7; k++) all = all && used[k] == many[k];
  OK("看客：长一样的两个人离得远", in && all && least > 5.5, "最近 %.1f 米（书生 %.0f、工匠 %.0f、女子 %.0f、男孩 %.0f、女孩 %.0f、摄影 %.0f、主播 %.0f）", least, twin[0], twin[1], twin[2], twin[3], twin[4], twin[5], twin[6]);
  size_t stuck = 0, seenIn = 0; for (int f = 1; f <= 60 * 40; f++) { U.update(f < 900 ? Phase::Lobby : Phase::Race, f * 0.05, f / 60.0, 1 / 60.0); if (f % 97) continue; for (const Person& p : U.people()) if (U.shown(p)) { const Pose o = U.pose(p); seenIn++; const double la = moveSeconds(p.kind, o.a), lb = moveSeconds(p.kind, o.b); stuck += !(o.timeA >= 0 && o.timeB >= 0 && o.timeA < la + 1e-9 && o.timeB < lb + 1e-9 && la > 0 && lb > 0); } }
  OK("看客：动作一圈圈放，不会停在最后一帧", stuck == 0 && seenIn > 8000, "%zu 次里 %zu 次出了头", seenIn, stuck);
  OK("看客：转身从脚到头一节节加", turnShare("root") == 0 && turnShare("hips") == 0.10 && turnShare("spine") == 0.22 && turnShare("chest") == 0.40 && turnShare("upper_arm.L") == 0.59 && turnShare("neck") == 0.78 && turnShare("head") == 1 && turnShare("skirt03a") == 0.06 && turnShare("skirt03b") == 0 && turnShare("thigh.L") == 0 && turnShare("joyMouth") == 1);
  OK("看客：Unreal 里一直在场的几百人，谁也不挤进谁身子里", n > 330 && close > 0.45, "%zu 人，最近两人相隔 %.2f 米", n, close);
}

// 飘带：和网页版的弹簧骨逐帧对；换个帧率，飘起来还差不多
static void springs(const std::string& dir) {
  const std::string s = slurp(dir + "/spring.json"); Json G; const bool got = Json::parse(s.data(), s.size(), G); OK("飘带：标准答案读得进来", got); if (!got) return;
  const auto run = [&](int hz, std::vector<std::vector<V3>>& tips) {                       // hz 60：逐帧；120、30：在两帧之间插出父骨的位置
    double worst = 0; const auto& fr = G["frames"].items(); tips.assign(3, {});
    for (size_t k = 0; k < 3; k++) {
      std::vector<double> r; for (const Json& v : G["rest"].items()[k].items()) r.push_back(v.num());
      const SpringSet set = r[14] < 0.4 ? BAND : SASH; Spring a, b; a.at = {r[0], r[1], r[2]}; a.rest = {r[3], r[4], r[5], r[6]}; a.child = b.at = {r[7], r[8], r[9]}; b.rest = {r[10], r[11], r[12], r[13]}; b.child = b.at.norm() * 0.07; a.set = b.set = set;
      std::vector<std::vector<double>> F; for (const Json& f : fr) { std::vector<double> x; for (const Json& v : f.items()[k].items()) x.push_back(v.num()); F.push_back(x); }
      const int n = static_cast<int>(F.size()) * hz / 60;
      for (int i = 0; i < n; i++) {
        const double at = std::min((i + 1) * 60.0 / hz - 1, static_cast<double>(F.size()) - 1); const size_t j = static_cast<size_t>(std::max(0.0, std::floor(at))); const double u = std::max(0.0, at) - static_cast<double>(j); const auto &p = F[j], &q = F[std::min(j + 1, F.size() - 1)]; const auto mid = [&](size_t c) { return p[c] + (q[c] - p[c]) * u; };
        const Place up{{mid(0), mid(1), mid(2)}, slerp({p[3], p[4], p[5], p[6]}, {q[3], q[4], q[5], q[6]}, u), p[7]}; std::vector<Ball> balls; for (size_t c = 16; c + 3 < p.size(); c += 4) balls.push_back({{mid(c), mid(c + 1), mid(c + 2)}, p[c + 3]});
        if (i == 0) { a.still(up); b.still({up.out(a.at), up.rot * a.rest, up.scale}); if (hz == 60) { a.still({{0, 0, 0}, up.rot, up.scale}); } }
        if (i == 0 && hz == 60) { a.tail = a.prev = b.tail = b.prev = {}; }
        const Quat qa = a.step(up, balls.data(), static_cast<int>(balls.size()), 1.0 / hz); const Place mida{up.out(a.at), up.rot * qa, up.scale}; const Quat qb = b.step(mida, balls.data(), static_cast<int>(balls.size()), 1.0 / hz);
        if (hz == 60 && i > 120) { const double da = std::fabs(qa.x * p[8] + qa.y * p[9] + qa.z * p[10] + qa.w * p[11]), db = std::fabs(qb.x * p[12] + qb.y * p[13] + qb.z * p[14] + qb.w * p[15]); worst = std::max({worst, 2 * std::acos(std::min(1.0, da)), 2 * std::acos(std::min(1.0, db))}); }
        if ((i + 1) % (hz / 30) == 0) tips[k].push_back(b.tail);
      }
    }
    return worst;
  };
  std::vector<std::vector<V3>> at60, at120, at30; const double w = run(60, at60); run(120, at120); run(30, at30);
  const auto off = [&](const std::vector<std::vector<V3>>& o) { double m = 0; size_t n = 0; for (size_t k = 0; k < 3; k++) for (size_t i = 60; i < std::min(o[k].size(), at60[k].size()); i++) { m += (o[k][i] - at60[k][i]).len(); n++; } return m / static_cast<double>(n) * 100; };
  OK("飘带：每一节每一帧都和网页版一样", w < 0.002, "最多差 %.4f°", w * 180 / kPi);
  OK("飘带：30、120 帧时飘得和 60 帧差不多", off(at120) < 2.5 && off(at30) < 4.5, "尾梢平均差 %.1f、%.1f 厘米", off(at30), off(at120));
}

int main(int argc, char** argv) {
  const std::string dir = argc > 1 ? argv[1] : "golden", root = argc > 2 ? argv[2] : ".";
  const std::string s = slurp(dir + "/golden.json"); Json G;
  if (!Json::parse(s.data(), s.size(), G)) { std::printf("读不到标准答案：%s/golden.json\n", dir.c_str()); return 2; }
  rules(G); json(); link(); qr(G, dir); sounds(dir); boats(G); mixer(root); crowd(dir, root); springs(dir);
  return finish();
}
