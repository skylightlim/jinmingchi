// 展位的一整天：陌生人的手机、坏网络、乱来的消息、笔电睡着……折腾完，下一位扫码的人仍要能上船、开赛、划得动。
// 整个核心（App：网络、流程、场面、人群、声音、牌子）照常每帧跑；中转和手机是假的，照 tools/relay.mjs、src/net.js、src/phone.js 的样子写。时间是算出来的，跑得比真的快几百倍。
// 用法：soak_test 项目根目录                 短的，每次测试都跑（种子固定，十几秒）
//       soak_test 项目根目录 only zombies    只跑一段（段名见 main）
//       soak_test 项目根目录 long 10 7       游戏里的 10 个小时，种子 7
#include "JmcApp.h"
#include "testing.h"
#include <chrono>
#include <deque>
#include <map>
#if defined(__SANITIZE_ADDRESS__)
#define SOAK_ASAN 1
#elif defined(__has_feature)
#if __has_feature(address_sanitizer)
#define SOAK_ASAN 1
#endif
#endif
#ifdef SOAK_ASAN
#include <sanitizer/allocator_interface.h>
static double heapMB() { return static_cast<double>(__sanitizer_get_current_allocated_bytes()) / 1048576; }
#else
#include <malloc.h>
static double heapMB() { const struct mallinfo2 m = mallinfo2(); return static_cast<double>(m.uordblks + m.hblkhd) / 1048576; }
#endif

using namespace jmc;
using Bytes = std::vector<uint8_t>;
static constexpr double DT = 1 / 20.0, NEVER = 1e9;
static const std::string UP = "jmc/v1/SOAK7/up", DOWN = "jmc/v1/SOAK7/down", HI = "{\"t\":\"hi\",\"id\":\"x\"}";
static Venue venue;

static Bytes packet(uint8_t head, const Bytes& body) {
  Bytes o{head}; size_t n = body.size();
  do { uint8_t d = static_cast<uint8_t>(n % 128); n /= 128; if (n) d |= 128; o.push_back(d); } while (n);
  o.insert(o.end(), body.begin(), body.end()); return o;
}
static Bytes publish(const std::string& topic, const std::string& body, uint8_t head = 0x30) {
  Bytes b{static_cast<uint8_t>(topic.size() >> 8), static_cast<uint8_t>(topic.size())};
  b.insert(b.end(), topic.begin(), topic.end()); b.insert(b.end(), body.begin(), body.end()); return packet(head, b);
}
static size_t pick(Rng& r, size_t n) { return static_cast<size_t>(r.below(static_cast<int>(n))); }

// ---------- 只测连线：自己当中转 ----------
struct Line {
  struct End : Wire {
    Line& l; bool shut = false;
    explicit End(Line& x) : l(x) {}
    ~End() override { if (l.w == this) l.w = nullptr; }
    bool send(const uint8_t* d, size_t n) override { l.log.emplace_back(d, d + n); if (l.snap && onClosed) { onClosed(); return false; } return !shut; }
    void close() override { shut = true; }
  };
  std::vector<Bytes> log; End* w = nullptr; int opened = 0, met = 0, got = 0; double t = 0; bool snap = false; Link L;
  explicit Line(uint32_t seed = 3) : L([this](const std::string&) { opened++; auto p = std::make_unique<End>(*this); w = p.get(); return p; }, "ws://x", UP, DOWN, seed) { L.onMessage = [this](const Json& m) { got += m["t"].str() == "hi"; }; L.tick(0); }
  void give(const Bytes& b, size_t piece = 1 << 20) { for (size_t i = 0; i < b.size() && w && !w->shut && w->onData; i += piece) w->onData(b.data() + i, std::min(piece, b.size() - i)); }
  void greet() { met = opened; w->onOpen(); give({0x20, 2, 0, 0}); give({0x90, 3, 0, 1, 0}); }
  void live(double sec) {                                 // 像正常的中转那样过几秒：断了让它连回来，心跳有回
    for (const double end = t + sec; t < end;) {
      t += 0.25; L.tick(t); if (w && met != opened) greet();
      bool ping = false; for (const Bytes& b : log) ping = ping || b[0] == 0xc0;
      log.clear(); if (ping) give({0xd0, 0});
    }
  }
  bool hears() { const int was = got; give(publish(UP, HI)); return got == was + 1; }
};

static void link(int rounds) {
  Rng r(101); int deaf = 0;
  for (int i = 0; i < rounds; i++) {
    Line l(static_cast<uint32_t>(i)); l.greet(); Bytes s;
    for (int k = 0; k < 12; k++) { const Bytes b = k % 3 == 2 ? Bytes{0xd0, 0} : publish(UP, "{\"t\":\"hb\",\"rtt\":0.05,\"id\":\"p" + std::to_string(k) + "\"}"); s.insert(s.end(), b.begin(), b.end()); }
    const auto any = [&r] { return static_cast<uint8_t>(r.below(256)); };
    if (i % 4 == 0) for (uint8_t& b : s) b = any();       // 纯乱码
    else for (int k = 1 + r.below(6); k--;) {
      const auto at = s.begin() + static_cast<long>(pick(r, s.size())); const int how = r.below(4);
      if (how == 0) *at = any(); else if (how == 1) s.erase(at, at + std::min<long>(20, s.end() - at)); else if (how == 2) s.insert(at, static_cast<size_t>(1 + r.below(9)), any());
      else { const Bytes b{static_cast<uint8_t>(0x20 + 16 * r.below(13)), 0xff, 0xff, 0xff, static_cast<uint8_t>(r.below(128))}; s.insert(at, b.begin(), b.end()); }   // 说自己有两百多兆
      if (s.empty()) s.push_back(0);
    }
    l.give(s, static_cast<size_t>(1 + r.below(40)));
    bool ok = false; for (int k = 0; k < 40 && !ok; k++) { l.live(1); ok = l.hears(); }
    deaf += !ok;
  }
  OK("连线：乱码、截断、谎报长度的包：不崩，四十秒内缓过来", deaf == 0, "%d 次里 %d 次从此听不见", rounds, deaf);
  { Line l; l.greet(); const Bytes big = publish(UP, std::string(8 << 20, 'x')); const double a = heapMB(); l.give(Bytes(big.begin(), big.end() - 1000), 65536); const double b = heapMB(); l.give(Bytes(big.end() - 1000, big.end()));
    OK("连线：八兆的一条消息：不攒在内存里、不断线，后面的照收", b - a < 1 && l.opened == 1 && l.hears(), "多占 %.1f MB", b - a); }
  { Line l; l.greet(); l.give(publish("jmc/v1/OTHER/up", HI)); l.give(publish(UP, HI, 0x31)); const int g = l.got; OK("连线：别的房间的、别人以前留在中转上的消息不理", g == 0 && l.hears() && l.opened == 1, "收了 %d 条", g); }
  { Line l; l.w->onOpen(); l.give({0x20, 2, 0, 0}); l.give({0x90, 3, 0, 1, 0x80}); OK("连线：中转不让订阅，就不能说「已连线」", l.L.state() != LinkState::Online); }
  { Line l; int seen = 0, step = 0; double from = 0;       // 来回 3 秒：连上要三个来回，再握手、订阅各一个
    for (; l.t < 90 && l.L.state() != LinkState::Online; l.t += 0.25) {
      l.L.tick(l.t); if (seen != l.opened) { seen = l.opened; from = l.t; step = 0; }
      if (!l.w || l.w->shut || l.t - from < 9 + 3 * step) continue;
      if (step == 0) l.w->onOpen(); else if (step == 1) l.give({0x20, 2, 0, 0}); else l.give({0x90, 3, 0, 1, 0});
      step++;
    }
    OK("连线：来回要三秒的网也连得上", l.L.state() == LinkState::Online); }
  { Line l; l.greet(); l.live(30); const int n = l.opened; const double a = l.t; while (l.opened == n && l.t < a + 200) { l.t += 0.25; l.L.tick(l.t); } OK("连线：半开的连接（对面一点回音都没有）半分钟内发现、重连", l.t - a < 30, "用了 %.0f 秒", l.t - a); }
  { Line l; l.w->onOpen(); l.snap = true; l.give({0x20, 2, 0, 0, 0x20, 2, 0, 5}); Line m; m.greet(); m.snap = true; m.L.close(); OK("连线：正发着就断了，不崩", l.L.state() == LinkState::Offline); }
}

static void json(int rounds) {
  static const std::string S[] = {R"({"t":"sk","ts":1234.567,"p":0.85,"tap":1,"id":"k3j9x0a1bc"})", R"({"t":"pi","c":12.345678901234,"rtt":0.0421,"id":"中\u4e2d\ud83d\ude00"})", R"({"t":"join","team":1,"id":"a","x":[1,-2.5e3,true,null,[],{}]})", R"({"t":"rdy","v":true,"id":"b"})"};
  Rng r(7); bool same = true; int took = 0;
  for (int i = 0; i < rounds; i++) {
    std::string s = S[pick(r, 4)];
    for (int k = 1 + r.below(4); k--;) {
      const size_t at = pick(r, s.size()); static const std::string A = "{}[]\",:\\u0dD8eE+-.1tfn\x01\xff";
      switch (r.below(4)) { case 0: s[at] = static_cast<char>(r.below(256)); break; case 1: s.erase(at, 1 + pick(r, 6)); break; case 2: s.insert(at, 1 + pick(r, 30), A[pick(r, A.size())]); break; default: s.insert(at, s.substr(pick(r, s.size()), 20)); }
      if (s.empty()) s = "[";
    }
    const std::vector<char> v(s.begin(), s.end()); Json a, b;   // 正好这么长的一块内存，多读一个字节就会被抓住
    if (!Json::parse(v.data(), v.size(), a)) continue;
    took++; const std::string d = a.dump(); same = same && Json::parse(d.data(), d.size(), b) && b.dump() == d;
  }
  OK("JSON：乱改过的消息：不崩，收下的写出来还能原样读回", same && took > rounds / 50, "收下 %d 条", took);
  Json q; const std::string d = Json::arr().push(std::nan("")).push(HUGE_VAL).dump(); OK("JSON：写出去的一定合法（手机一解析失败，整条状态就没了）", Json::parse(d.data(), d.size(), q), "%s", d.c_str());
}

// ---------- 假的中转、假的手机、整个大屏 ----------
struct Phone;
struct Net {
  struct End : Wire {                                     // 大屏手里的那一头
    Net& n; double openAt, last = 0; bool open = false, shut = false, sub = false, lost; Bytes in; std::deque<std::pair<double, Bytes>> out;
    explicit End(Net& net) : n(net), openAt(net.t + 6 * net.lag), lost(net.hole) { n.ends.push_back(this); }
    ~End() override { std::erase(n.ends, this); }
    bool send(const uint8_t* d, size_t k) override { if (!open || shut) return false; if (!lost) { in.insert(in.end(), d, d + k); n.fromScreen(*this); } return true; }
    void close() override { shut = true; }
  };
  double t = 0, lag = 0.03; bool up = true, hole = false; Rng r{5};
  std::vector<End*> ends; std::vector<Phone*> phones; std::multimap<double, std::string> way;   // way：手机发出、还没到中转的
  long sent = 0, po = 0; size_t longest = 0; bool valid = true;

  void fromPhone(double at, std::string body) { way.emplace(at, std::move(body)); }
  static void reply(End& e, double at, Bytes b) { e.last = std::max(e.last, at); e.out.push_back({e.last, std::move(b)}); }
  void fromScreen(End& e) {
    for (;;) {
      size_t i = 1, len = 0, mul = 1; bool more = true;
      while (more) { if (i >= e.in.size()) return; len += (e.in[i] & 127u) * mul; mul *= 128; more = (e.in[i++] & 128) != 0; }
      if (e.in.size() < i + len) return;
      const int type = e.in[0] >> 4; const auto from = e.in.begin() + static_cast<long>(i); const Bytes b(from, from + static_cast<long>(len)); e.in.erase(e.in.begin(), from + static_cast<long>(len));
      if (type == 1) reply(e, t + 2 * lag, {0x20, 2, 0, 0});
      else if (type == 8) { e.sub = std::string(b.begin() + 4, b.end() - 1) == UP; reply(e, t + 2 * lag, {0x90, 3, b[0], b[1], 0}); }
      else if (type == 12) reply(e, t + 2 * lag, {0xd0, 0});
      else if (type == 3) toPhones(std::string(b.begin() + 2 + static_cast<long>(DOWN.size()), b.end()));
    }
  }
  void toPhones(const std::string& body);
  void cut();                                             // 中转没了，两边都断
  void mute() { hole = true; for (End* e : ends) e->lost = true; }   // 大屏那一头半开：谁也没说断，就是什么都过不去
  void heal() { up = true; hole = false; lag = 0.03; }
  void to(double t1) {                                    // 走到 t1：每个包在它真正到的那一刻交出去
    while (!way.empty() && way.begin()->first <= t1) { const auto m = way.extract(way.begin()); for (End* e : ends) if (e->sub && !e->shut && !e->lost) reply(*e, m.key() + lag, publish(UP, m.mapped())); }
    const auto now = ends;
    for (End* e : now) {
      const auto ok = [&] { return std::find(ends.begin(), ends.end(), e) != ends.end() && !e->shut; };
      if (!ok() || e->lost) continue;
      if (!up) { if (t1 > e->openAt) { e->shut = true; if (e->onClosed) e->onClosed(); } continue; }
      if (!e->open) { if (t1 < e->openAt) continue; e->open = true; t = std::max(t, e->openAt); if (e->onOpen) e->onOpen(); }
      while (ok() && !e->out.empty() && e->out.front().first <= t1) {
        t = std::max(t, e->out.front().first); const Bytes b = std::move(e->out.front().second); e->out.pop_front();
        const size_t k = r.next() < 0.2 ? pick(r, b.size()) : 0;                             // 有时一个包分两次到
        if (k && e->onData) e->onData(b.data(), k);
        if (ok() && e->onData) e->onData(b.data() + k, b.size() - k);
      }
    }
    t = t1;
  }
};

// 一位客人：选哪条船、多久后点准备、手稳不稳、划几场、最后怎么走（b 点下船，v 手机突然没了，s 人走了、网页还开着）
struct Habit { int team = -1; double pick = 1, ready = 1.5, sd = 0.04, miss = 0.03; int rounds = 1; char end = 'b'; };
static Habit guest(int team = -1, double ready = 1.5, int rounds = 1, char end = 'b') { Habit h; h.team = team; h.ready = ready; h.rounds = rounds; h.end = end; return h; }

struct Phone {                                            // src/phone.js 的逻辑，外加拿着它的那个人
  Net& n; Habit h; Rng r; std::string id, view = "conn"; double born, lag = 0.03;
  bool on = false, asleep = false, gone = false, left = false, away = false, ready = false, synced = false;
  double wait = 0.5, retry = 0, last = 0, off = 0, rtt = 0, joinAt = -9, pendAt = 0, hb = 0, pi = 0, act, noise = 0, bored = NEVER, wakeAt = 0;
  int want = -1, team = -1, seat = -1, pend = -1, race = -1, k = 0, played = 0, counted = 0, asked = 0, answered = 0;
  std::vector<double> pings; std::vector<std::pair<double, double>> samples; std::shared_ptr<const Json> st; std::deque<std::pair<double, std::shared_ptr<const Json>>> in;
  Phone(Net& net, const Habit& habit, std::string name, uint32_t seed) : n(net), h(habit), r(seed), id(std::move(name)), born(net.t - r.range(0, 500)), act(net.t) { lag = r.range(0.02, 0.06); hb = n.t + r.range(0, 2); pi = n.t + r.range(0, 4); }

  double now() const { return n.t - born; }
  void go(const char* v) { if (view != v) { view = v; act = n.t; } }
  void send(Json m) { if (on) n.fromPhone(n.t + lag, m.set("id", id).dump()); }
  static Json M(const char* t) { return Json::obj().set("t", t); }
  void online() { on = true; wait = 0.5; send(M("hi")); for (int i = 0; i < 5; i++) pings.push_back(n.t + i * 0.13); if (want >= 0 && !left) send(M("join").set("team", want)); }
  void setReady(bool v) { pend = v; pendAt = now(); send(M("rdy").set("v", v)); render(); }
  void leave(char how) { if (gone) return; if (how == 's') { away = true; return; } if (how == 'b') send(M("bye")); left = gone = true; want = -1; on = false; in.clear(); }
  void sleep() { asleep = true; on = false; in.clear(); }
  void wake() { asleep = false; retry = n.t + 0.3; }

  void hear(const std::shared_ptr<const Json>& p) {
    const Json& m = *p; const std::string& t = m["t"].str();
    if (t == "po") {
      if (m["id"].str() != id) return;
      const double q = now() - m["c"].num(); answered++; if (q < 0 || q > 5) return;
      samples.push_back({q, m["s"].num() + q / 2 - now()}); if (samples.size() > 12) samples.erase(samples.begin());
      auto s = samples; std::stable_sort(s.begin(), s.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
      const size_t c = std::min<size_t>(3, s.size()); off = 0; for (size_t i = 0; i < c; i++) off += s[i].second / static_cast<double>(c);
      rtt = s[0].first; synced = true; return;
    }
    if (t == "full" && m["id"].str() == id) { want = -1; go("full"); return; }
    if (t != "st") return;
    if (!synced) { off = m["now"].num() - now(); synced = true; }
    st = p; render();
  }
  void render() {
    if (!st || left) return;
    const Json* mine = nullptr; for (const Json& s : (*st)["seats"].items()) if (s.items()[0].str() == id) mine = &s;
    if (mine) {
      const auto& a = mine->items(); team = static_cast<int>(a[1].num()); seat = static_cast<int>(a[2].num()); counted = static_cast<int>(a[4].num());
      const int srv = a[3].num() != 0; if (pend >= 0 && (srv == pend || now() - pendAt > 3)) pend = -1;
      ready = pend >= 0 ? pend : srv;
    } else team = seat = -1;
    if (team < 0) { if (view != "full" && view != "bye") go(want >= 0 ? "conn" : "pick"); if (want >= 0 && now() - joinAt > 2) { joinAt = now(); send(M("join").set("team", want)); } return; }
    const std::string& ph = (*st)["ph"].str(); const int rc = static_cast<int>((*st)["race"].num());
    if (ph == "lobby") go("seat");
    else if (ph == "count" || ph == "race") { if (view != "race" || race != rc) k = 0; go("race"); race = rc; }
    else if (race != rc || view == "seat") go("seat"); else go("res");
  }
  void person(double t0, double t1) {
    const double u = t1 - act;
    if (view == "pick" && st && u > h.pick && !away) {
      const auto& c = (*st)["n"].items(); int q = h.team >= 0 && h.team < static_cast<int>(c.size()) && c[static_cast<size_t>(h.team)].num() < cfg::SEATS ? h.team : -1;   // 坐满的船按钮是灰的，点不了
      for (size_t i = 0, s = pick(r, c.size()); i < c.size() && q < 0; i++) if (c[(s + i) % c.size()].num() < cfg::SEATS) q = static_cast<int>((s + i) % c.size());
      if (q >= 0) { want = q; joinAt = now(); send(M("join").set("team", q)); go("conn"); }
    } else if (view == "seat" && !ready && !away && u > h.ready) setReady(true);
    else if (view == "res" && !away && u > 2.5) { if (++played < h.rounds) { go("seat"); setReady(true); } else leave(h.end); }
    else if (view == "full" && !away && u > 3) go("pick");
    if (view != "race" || away || !synced || (*st)["ph"].str() != "race") return;
    const double s0 = (*st)["t0"].num(); while (beatAt(k) < now() + off - s0 - 1.5) k++;
    for (;; k++, noise = r.gauss() * h.sd) {
      const double at = beatAt(k) + noise + s0 - off + born; if (at > t1) break;
      n.t = std::max(t0, at); if (r.next() > h.miss) send(M("sk").set("ts", std::floor((now() + off) * 1000 + 0.5) / 1000).set("p", 0.8).set("tap", 1));
    }
  }
  void tick(double t0, double t1) {
    if (gone || asleep) return;
    n.t = t1; if (!on && t1 >= retry) { if (n.up) online(); else { retry = t1 + wait; wait = std::min(wait * 1.7, 8.0); } }
    while (!in.empty() && in.front().first <= t1) { n.t = in.front().first; const auto m = in.front().second; in.pop_front(); hear(m); }
    for (size_t i = 0; i < pings.size();) { if (pings[i] > t1) { i++; continue; } n.t = std::max(t0, pings[i]); send(M("pi").set("c", now()).set("rtt", rtt)); asked += on; pings.erase(pings.begin() + static_cast<long>(i)); }
    n.t = t1;
    if (t1 >= hb) { hb = t1 + 2; if (!left && team >= 0) send(M("hb").set("rtt", rtt)); }
    if (t1 >= pi) { pi = t1 + 4; if (!left) pings.push_back(t1); }
    person(t0, t1); n.t = t1;
  }
};
void Net::toPhones(const std::string& body) {
  sent++; longest = std::max(longest, body.size()); auto m = std::make_shared<Json>(); valid = Json::parse(body.data(), body.size(), *m) && valid; po += (*m)["t"].str() == "po";
  for (Phone* p : phones) if (p->on) { p->last = std::max(p->last, t + lag + p->lag); p->in.push_back({p->last, m}); }
}
void Net::cut() {
  up = false; way.clear();
  for (Phone* p : phones) if (p->on) { p->on = false; p->in.clear(); p->retry = t + p->wait; }
  const auto now = ends; for (End* e : now) if (!e->shut) { e->shut = true; if (e->onClosed) e->onClosed(); }
}

struct World {
  Net net; std::vector<std::unique_ptr<Phone>> all; std::unique_ptr<App> app; std::function<void()> mob;
  std::string bad; std::vector<float> pcm; double born, away = -1, second, sum = 0; long heard = 0, count = 0, burst = 0; int frames = 0; uint32_t ids, seed0;
  World(int boats, uint32_t seed, double demo = 0) : born(5000.25), second(born), ids(0), seed0(seed) {
    net.t = born; AppOptions o; o.room = "SOAK7"; o.boats = boats; o.demoIdle = demo; o.broker = 3; o.brokerUrl = "ws://x"; o.sampleRate = 8000; o.seed = seed;
    app = std::make_unique<App>(o, venue, [this](const std::string&) { return std::make_unique<Net::End>(net); }, [this] { return net.t; });
    std::vector<float> d(4000); for (size_t i = 0; i < d.size(); i++) d[i] = static_cast<float>(0.5 * std::exp(-static_cast<double>(i / 2) / 400) * std::sin(static_cast<double>(i / 2) * 0.12));
    for (const Clip c : {Clip::DrumCenterLoud, Clip::DrumCenterSoft, Clip::DrumEdgeLoud, Clip::DrumEdgeSoft}) app->mixer().setClip(c, d, 2, 8000);   // 只有鼓：听得出有没有不该响的
  }
  Game& game() { return app->game(); }
  bool in(Phase p) { return game().phase() == p; }
  const Player* find(const std::string& id) { for (const Player& p : game().players()) if (p.id == id) return &p; return nullptr; }
  Phone& scan(const Habit& h) { ids++; all.push_back(std::make_unique<Phone>(net, h, "guest" + std::to_string(ids), seed0 * 1000 + ids)); net.phones.push_back(all.back().get()); return *all.back(); }
  void clearOut(char how) { for (auto& p : all) p->leave(how); }
  void sweep() { std::erase_if(net.phones, [](const Phone* p) { return p->gone; }); std::erase_if(all, [](const auto& p) { return p->gone; }); }

  void check(double h) {
    const Game& g = app->game(); const Stage& s = app->stage(); const double ph = g.phaseTime(); frames++;
    const auto must = [&](bool ok, const char* what) { if (!ok && bad.empty()) bad = std::string(what) + "（" + phaseName(g.phase()) + "，第 " + std::to_string(net.t - born) + " 秒）"; };
    int taken[cfg::MAX_BOATS] = {};
    for (const Player& p : g.players()) { const bool in = p.team >= 0 && p.team < g.boats() && p.seat >= 0 && p.seat < cfg::SEATS; must(in, "座位号出界"); if (in) { must(!(taken[p.team] >> p.seat & 1), "两个人一个座位"); taken[p.team] |= 1 << p.seat; } }
    must(g.phase() != Phase::Count || ph < 3.5, "倒数停不下来"); must(g.phase() != Phase::Race || ph < cfg::LIMIT + 0.5, "比赛停不下来"); must(g.phase() != Phase::Result || ph < cfg::RESULT + 0.5, "结果停不下来");
    for (int i = 0; i < g.boats(); i++) { const Boat& b = s.boat(i); must(g.dist(i) >= 0 && g.dist(i) < 140, "比分离谱"); must(std::isfinite(b.pos.x + b.pos.y + b.pos.z + b.rot.w + b.v) && std::fabs(b.pos.y) < 2 && b.x > -30 && b.x < 200 && std::fabs(b.z) < 40, "船飞了"); }
    if (g.phase() == Phase::Lobby && s.busy()) { if (away < 0) away = net.t; } else away = -1;
    must(away < 0 || net.t - away < 90, "船回不到起点");
    const CameraView& c = s.drone().view(); must(std::isfinite(c.pos.len() + c.look.len() + c.fov + c.focus + c.roll), "镜头飞了");
    must(net.valid, "发出去的不是合法的 JSON"); must(net.longest <= 4096, "发出去的消息太长");
    if (net.t - second >= 1) { burst = std::max(burst, net.sent - count); count = net.sent; second = net.t; }
    if (frames % 16 == 0) for (const HudCmd& q : app->hud().draw(g, s, static_cast<int>(app->net()), app->debugLines(), 1, 1920, 1080)) must(std::isfinite(q.x + q.y + q.w + q.h + q.size + q.scale + q.radius + q.fill.a), "牌子上有坏数");
    const int n = static_cast<int>(std::min(h, DT) * 8000 + 0.5); pcm.resize(static_cast<size_t>(2 * n)); app->mixer().render(pcm.data(), n, net.t);
    for (const float x : pcm) { must(std::isfinite(x) && std::fabs(x) <= 1.001f, "声音里有坏数"); sum += static_cast<double>(x) * static_cast<double>(x); }
    heard += 2 * n;
  }
  double loud() { const double v = std::sqrt(sum / static_cast<double>(std::max(1L, heard))); sum = 0; heard = 0; return v; }   // 上次问过以后有多响
  void step(double h = DT) { const double t0 = net.t, t1 = t0 + h; net.to(t1); for (auto& p : all) p->tick(t0, t1); net.t = t1; if (mob) mob(); app->frame(t1); check(h); }
  void run(double sec) { for (const double end = net.t + sec; net.t < end - 1e-6;) step(); }
  template <class F> bool until(F f, double sec) { for (const double end = net.t + sec; net.t < end;) { if (f()) return true; step(); } return f(); }
  void nap(double sec) { net.way.clear(); if (sec > 30) for (Net::End* e : net.ends) e->lost = true; for (auto& p : all) { p->in.clear(); p->pings.clear(); } net.t += sec; }   // 笔电合上盖子
  // 下一位客人：扫码、上船、点准备、跟着鼓划八秒。返回从扫码到他那场开划等了几秒；等不到、或者划了不算，返回 1e9
  double visitor(double limit, double row = 8) {
    Phone& p = scan(guest()); const double from = net.t;
    if (!until([&] { const Player* q = find(p.id); return q && !q->late && in(Phase::Race); }, limit)) { p.leave('b'); return NEVER; }
    const double took = net.t - from; run(row); const Player* q = find(p.id); const bool ok = q && q->strokes >= 5; p.leave('b'); return ok ? took : NEVER;
  }
};

// ---------- 一段一段地折腾 ----------
static void normal() {
  World w(2, 1); Phone &a = w.scan(guest(0, 1, 2)), &b = w.scan(guest(0, 1.5, 2)), &c = w.scan(guest(1, 2, 2));
  const bool go = w.until([&] { return w.in(Phase::Race); }, 20), done = w.until([&] { return w.in(Phase::Result); }, 65); const Player* p = w.find(a.id); const int n = p ? p->strokes : 0, ok = p ? p->perfect : 0;
  w.run(1); OK("平常的一场：假手机上船、准备、划到头、看到结果", go && done && n > 25 && ok > n * 0.8 && a.view == "res" && b.view == "res" && c.view == "res" && a.counted == n, "划 %d 准 %d，手机停在 %s", n, ok, a.view.c_str());
  OK("平常的一场：再来一轮，船回来就开", w.until([&] { return w.game().raceId() == 2 && w.in(Phase::Race); }, 75) && w.game().players().size() == 3 && w.bad.empty(), "%s", w.bad.c_str());
}

static Json junk(Rng& r, int deep = 0) {
  static const double X[] = {0, -0.0, 1, -1, 3, 1e9, -1e9, 1e300, -1e300, 5e-324, 2147483648.0, -2147483649.0, 9007199254740993.0, 0.5, 1e15};
  switch (r.below(deep > 2 ? 6 : 8)) {
    case 0: return {};
    case 1: return r.next() < 0.5;
    case 2: return X[pick(r, 15)];
    case 3: return (r.next() - 0.5) * std::pow(10, r.range(-6, 12));
    case 4: return std::string(pick(r, 60), static_cast<char>(1 + r.below(255)));
    case 5: return "\"\\\n\x01\xff中";
    case 6: { Json a = Json::arr(); for (int i = r.below(4); i--;) a.push(junk(r, deep + 1)); return a; }
    default: { Json o = Json::obj(); for (int i = r.below(4); i--;) o.set("k", junk(r, deep + 1)); return o; }
  }
}
static std::string pester(Rng& r, const Game& g) {        // 捣乱的手机：什么都发，还冒充别人
  static const char* T[] = {"pi", "hi", "join", "rdy", "bye", "sk", "hb", "st", "po", "full", ""}; static const std::string ID[] = {"", "bot-0-0", "bot-1-2", "key-0", std::string(40, 'x'), std::string(41, 'x'), std::string(3000, 'y'), "\"\\\x01\xff"};
  const auto& ps = g.players(); const double q = r.next(); const std::string id = q < 0.1 ? ID[pick(r, 8)] : q < 0.6 || ps.empty() ? "evil" + std::to_string(r.below(30)) : ps[pick(r, ps.size())].id;
  Json m = Json::obj(); m.set("t", r.next() < 0.03 ? junk(r) : Json(T[pick(r, 11)])).set("id", r.next() < 0.03 ? junk(r) : Json(id));
  const Json fine[] = {r.below(4) - 1, r.next() < 0.7, g.now() + r.range(-3, 3), r.next(), 1, r.next() * 100, r.next()}; static const char* K[] = {"team", "v", "ts", "p", "tap", "c", "rtt"};
  for (size_t i = 0; i < 7; i++) if (r.next() < 0.7) m.set(K[i], r.next() < 0.6 ? fine[i] : junk(r));
  std::string s = m.dump(); if (r.next() < 0.1) s[pick(r, s.size())] = static_cast<char>(r.below(256));
  return s;
}
static void hostile() {
  World w(3, 11, 6); Rng r(12); w.run(12);                 // 从表演赛里开始捣乱
  w.mob = [&] { for (int i = 0; i < 15; i++) w.net.fromPhone(w.net.t + 0.02, pester(r, w.game())); };
  for (int i = 0; i < 4; i++) w.scan(guest(i % 3, 1, 5)); w.run(130); const std::string bad = w.bad; const int races = w.game().raceId();
  w.mob = nullptr; w.clearOut('b'); w.run(3); const double s = w.visitor(110);
  OK("捣乱：两分钟里每秒三百条乱七八糟的消息（冒充别人、冒充机器人、离谱的数、超长的名字）：不崩，场面不乱", bad.empty() && races > 0, "%s，%d 场", bad.c_str(), races);
  OK("捣乱：停手以后，下一位照样玩得上", s < 90, "%.0f 秒", s);
}

static void cheat() {
  World w(2, 21); Phone &a = w.scan(guest(0)), &b = w.scan(guest(1)); w.until([&] { return w.in(Phase::Race); }, 20); w.run(1); Game& g = w.game();
  const auto sk = [&](const std::string& id, double ts) { w.net.fromPhone(w.net.t + 0.02, Json::obj().set("t", "sk").set("id", id).set("ts", ts).set("p", 1).dump()); };
  for (int k = 0; k < 90; k++) sk(b.id, g.t0() + beatAt(k)); sk(a.id, g.t0() + 3000); const int had = a.counted; w.run(12); const Player* p = w.find(a.id);   // b 一口气把后面的拍子都划了；还冒充 a 划了五十分钟以后的一桨
  OK("作弊：把后面的鼓点一口气全划了，不算数", w.in(Phase::Race) && g.dist(1) < 35, "%s，%.0f 分", phaseName(g.phase()), g.dist(1));
  OK("冒充：替别人划一桨很久以后的，那人还能接着划", p && p->strokes > had + 8, "之后只划了 %d 桨", p ? p->strokes - had : -1);
}

static void flood() {
  World w(2, 31); Phone &a = w.scan(guest(0)), &b = w.scan(guest(1)); w.until([&] { return w.in(Phase::Race); }, 20); w.run(1);
  const auto say = [&](const Json& m) { w.net.fromPhone(w.net.t + 0.02, m.dump()); }; const auto M = [](const char* t, const std::string& id) { return Json::obj().set("t", t).set("id", id); };
  w.mob = [&] { for (int i = 0; i < 50; i++) { say(M("sk", b.id).set("ts", w.net.t).set("p", 1)); say(M("pi", b.id).set("c", w.net.t)); if (i % 2) { say(M("join", "flick").set("team", 0)); say(M("bye", "flick")); } } say(M("pi", "long").set("c", std::string(60000, 'z'))); };
  w.burst = 0; const int had = a.counted, asked = a.asked, got = a.answered; w.run(15); const int n = a.counted - had; const long burst = w.burst; const size_t longest = w.net.longest; const double d = w.game().dist(1);
  OK("狂发：一台手机每秒一千桨、一千次对时、五百次上船下船：大屏不跟着狂发", burst < 500 && longest < 4096, "一秒发了 %ld 条，最长 %zu 字节", burst, longest);
  OK("狂发：别人的桨照算、对时照回，狂划的也不会更快", n > 13 && a.answered - got >= a.asked - asked - 1 && d < 40, "划到 %d 桨，对时 %d/%d，%.0f 分", n, a.answered - got, a.asked - asked, d);
}

static void zombies() {
  { World w(2, 41); w.scan(guest(0, NEVER)); w.run(4); const double s = w.visitor(100); OK("有人上了船不点准备就走开了：别人最多等半分钟", s < 45, "%.0f 秒", s); }
  { World w(2, 42); for (int i = 0; i < 8; i++) w.scan(guest(i % 2, 1, 1, 's')); w.until([&] { return w.in(Phase::Result); }, 90); w.run(4); const double s = w.visitor(130);
    OK("八个人划完就走、网页都还开着：座位让得出来，下一位玩得上", s < 80 && w.bad.empty(), "%.0f 秒 %s", s, w.bad.c_str()); }
  { World w(2, 43, 10); Phone& p = w.scan(guest(0, NEVER)); w.run(4); p.leave('s'); w.run(71); OK("船上只剩一台没人管的手机：照样放表演赛", w.game().demo() || w.game().raceId() > 0); }
  { World w(2, 44); Phone& a = w.scan(guest(0)); w.until([&] { return w.in(Phase::Race); }, 20); w.run(4); for (int i = 0; i < 3; i++) w.scan(guest(0)); w.run(3); const double d = w.game().dist(0); const int n = a.counted; w.run(12); const double each = (w.game().dist(0) - d) / std::max(1, a.counted - n);
    OK("比赛中又上来三个人（这一场不划）：不能拖慢正在划的人", each > 1.3, "每桨只走 %.2f", each); }
  { World w(2, 45); w.scan(guest(0)); Phone& late = w.scan(guest(1, 20)); w.until([&] { return w.in(Phase::Race); }, 45); const Player* p = w.find(late.id); const bool sat = p != nullptr; w.run(8); p = w.find(late.id);
    OK("没点准备就开赛了的人：跟着划就算上场", sat && p && !p->late && p->strokes >= 5, "%d 桨", p ? p->strokes : -1); }
}

static void leaving() {
  double worst[3] = {}; std::string bad;
  for (const char how : {'b', 'v'}) for (int k = 0; k < 3; k++) {
    World w(2, 50 + static_cast<uint32_t>(k)); w.scan(guest(0)); w.scan(guest(1)); w.until([&] { return w.in(k == 0 ? Phase::Count : k == 1 ? Phase::Race : Phase::Result); }, 90); w.run(1.5); w.clearOut(how); w.run(1);
    worst[k] = std::max(worst[k], w.visitor(150)); bad += w.bad;
  }
  OK("倒数、比赛时人全走了：下一位不用陪着空船等到底", worst[0] < 30 && worst[1] < 30, "倒数 %.0f 秒，比赛 %.0f 秒", worst[0], worst[1]);
  OK("领奖时人全走了：船一回来，下一位就能开", worst[2] < 75 && bad.empty(), "%.0f 秒 %s", worst[2], bad.c_str());
  World w(2, 57); Phone &a = w.scan(guest(0, 1, 3)), &b = w.scan(guest(1, 1, 3)); w.until([&] { return w.in(Phase::Race); }, 20); w.run(5); a.sleep(); w.run(15); a.wake(); w.run(3); const Player* p = w.find(a.id); const int had = p ? p->strokes : 0; w.run(6); p = w.find(a.id);
  OK("手机睡了十五秒又回来：还在原来的座位上接着划", p && !p->late && p->strokes > had + 4, "%d → %d", had, p ? p->strokes : -1); (void)b;
}

static void many() {
  World w(2, 61); for (int i = 0; i < 200; i++) { Habit h = guest(); h.pick = 0.2 + 0.01 * (i % 50); w.scan(h); }
  w.run(6); const size_t on = w.game().players().size(); int synced = 0; for (auto& p : w.all) synced += p->answered > 0; const long burst = w.burst;
  const bool one = w.until([&] { return w.in(Phase::Race); }, 30), two = w.until([&] { return w.game().raceId() == 2 && w.in(Phase::Race); }, 160);
  OK("两百台手机同时扫码：坐满八个，人人对得上时，大屏发得不过分", on == 8 && synced == 200 && burst < 700, "上船 %zu，对时 %d，一秒发 %ld 条", on, synced, burst);
  OK("两百台手机：一场接一场，换得了人", one && two && w.bad.empty(), "%d %d %s", one, two, w.bad.c_str());
}

static void relays() {
  std::string lost, bad; double worst = 0;
  for (int k = 0; k < 4; k++) {                            // 候场、倒数、比赛、结果时中转断 12 秒
    World w(2, 70 + static_cast<uint32_t>(k)); Phone &a = w.scan(guest(0, 1, 3)), &b = w.scan(guest(1, k ? 1 : 20, 3)); static const char* N[] = {"候场", "倒数", "比赛", "结果"};
    if (k == 0) w.run(5); else w.until([&] { return w.in(k == 1 ? Phase::Count : k == 2 ? Phase::Race : Phase::Result); }, 90); w.run(k == 3 ? 4 : 1);
    const Player* p = w.find(a.id); const int seat = p ? p->seat : -1; const bool ready = p && (p->ready || p->again); w.net.cut(); w.run(12); w.net.heal(); w.run(12); p = w.find(a.id);
    if (!p || p->seat != seat || !w.find(b.id) || p->late || ((k == 0 || k == 3) && ready && !p->ready)) lost += N[k];
    w.clearOut('b'); w.run(1); worst = std::max(worst, w.visitor(110)); bad += w.bad;
  }
  OK("中转断了十二秒再回来：哪个阶段都一样，人还在自己座位上，点过的准备还算", lost.empty(), "丢了座位或准备：%s", lost.c_str());
  OK("中转断过以后，下一位玩得上", worst < 75 && bad.empty(), "%.0f 秒 %s", worst, bad.c_str());
  { World w(2, 75); Phone& a = w.scan(guest(0)); w.until([&] { return w.in(Phase::Race); }, 20); w.run(2); w.net.mute(); w.run(2); w.net.hole = false; w.run(1); const int had = w.find(a.id)->strokes; const double from = w.net.t; const bool ok = w.until([&] { const Player* p = w.find(a.id); return p && p->strokes > had + 2; }, 55);
    OK("比赛中连接半开：半分钟内自己发现，桨又算上了", ok && w.net.t - from < 32, "%.0f 秒", w.net.t - from); }
  { World w(2, 76); w.net.lag = 1.5; const double s = w.visitor(100, 12); OK("网慢到来回三秒：照样连得上、上得了船、划得动", s < 60 && w.bad.empty(), "%.0f 秒 %s", s, w.bad.c_str()); }
}

static void sleepy() {
  double worst = 0, race = 0, after = 0; std::string bad;
  for (int k = 0; k < 5; k++) {                            // 候场、倒数、比赛、结果、船正开回来时，笔电睡了八个小时
    World w(2, 80 + static_cast<uint32_t>(k)); w.scan(guest(0, 1, 9)); w.scan(guest(1, 1, 9));
    if (k == 0) w.run(2); else w.until([&] { return k == 4 ? w.in(Phase::Lobby) && w.app->stage().busy() : w.in(k == 1 ? Phase::Count : k == 2 ? Phase::Race : Phase::Result); }, 100);
    w.run(1); w.loud(); w.run(k == 2 ? 10 : 1); if (k == 2) race = w.loud();
    w.nap(8 * 3600.0); w.loud(); w.run(1); if (k == 2) after = w.loud(); w.run(5);
    w.clearOut('v'); worst = std::max(worst, w.visitor(110)); bad += w.bad;
  }
  OK("笔电睡了八小时醒来：哪个阶段都一样，下一位玩得上", worst < 85 && bad.empty(), "%.0f 秒 %s", worst, bad.c_str());
  OK("笔电醒来：不把睡着时错过的几万声鼓补敲一遍", race > 0.005 && after < race * 0.3, "比赛时 %.4f，醒来后 %.4f", race, after);
  World w(2, 88, 5); w.run(12); for (int i = 0; i < 200; i++) w.step(i % 7 == 0 ? 0 : i % 11 == 0 ? 2.5 : i % 5 == 0 ? 1e-4 : DT);   // 一卡一卡的
  { const double t = w.net.t; w.net.t = t - 0.02; w.app->frame(w.net.t); w.net.t = t; }     // 钟往回跳一点点
  OK("时钟一卡一卡、偶尔倒退：场面不乱，下一位玩得上", w.visitor(90) < 60 && w.bad.empty(), "%s", w.bad.c_str());
}

// 随便来人、随便出事。rush：出事的频率
static void mess(World& w, Rng& r, double sec, double rush) {
  const double end = w.net.t + sec; double guestAt = 0, troubleAt = w.net.t + r.range(100, 500) / rush, healAt = -1, napAt = w.net.t + r.range(900, 4000) / rush, pestAt = w.net.t + r.range(300, 1500) / rush, pestEnd = 0;
  while (w.net.t < end) {
    const double t = w.net.t;
    if (t >= guestAt) {
      guestAt = t + r.range(2, 40) / std::min(rush, 3.0); Habit h = guest(r.below(w.game().boats() + 1) - 1, r.next() < 0.1 ? NEVER : r.range(0.5, 15), 1 + r.below(3)); const double q = r.next();
      h.pick = r.range(0.5, 6); h.sd = r.range(0.02, 0.2); h.miss = r.range(0, 0.3); h.end = q < 0.5 ? 'b' : q < 0.75 ? 'v' : 's'; Phone& p = w.scan(h); p.lag = r.next() < 0.1 ? r.range(0.3, 2) : r.range(0.01, 0.15); p.bored = t + r.range(60, 900);
    }
    for (auto& p : w.all) { if (p->gone) continue; if (t > p->bored) p->leave(r.next() < 0.5 ? 'b' : 'v'); else if (p->asleep) { if (t > p->wakeAt) p->wake(); } else if (r.next() < 0.0002) { p->sleep(); p->wakeAt = t + r.range(2, 60); } }
    if (healAt > 0 && t >= healAt) { w.net.heal(); healAt = -1; }
    if (t >= troubleAt) { troubleAt = t + r.range(200, 1200) / rush; healAt = t + r.range(2, 60); const int k = r.below(3); if (k == 0) w.net.cut(); else if (k == 1) w.net.mute(); else w.net.lag = r.range(0.3, 2.5); }
    if (t >= pestAt) { pestAt = t + r.range(600, 3000) / rush; pestEnd = t + r.range(5, 60); }
    if (t < pestEnd) for (int i = 0; i < 5; i++) w.net.fromPhone(t + 0.02, pester(r, w.game()));
    if (t >= napAt) { w.nap(std::pow(10, r.range(0, 4))); napAt = w.net.t + r.range(900, 4000) / rush; }
    w.step(); if (w.frames % 1000 == 0) w.sweep();
  }
  w.net.heal(); w.clearOut('v');
}
static void chaos() {
  double worst = 0; std::string bad; int races = 0;
  for (const uint32_t seed : {91u, 92u}) { World w(seed == 91 ? 2 : 3, seed, 20); Rng r(seed); mess(w, r, 260, 6); w.run(5); worst = std::max(worst, w.visitor(150)); bad += w.bad; races += w.game().raceId(); }
  OK("乱成一锅粥：随便来人、断网、睡着、捣乱，之后下一位照样玩得上", worst < 90 && bad.empty() && races > 2, "%.0f 秒，%d 场 %s", worst, races, bad.c_str());
}

static void days(double hours, uint32_t seed) {
  World w(seed % 2 ? 2 : 3, seed, 40); Rng r(seed); double first = 0, heap = 0, worst = 0; int stuck = 0;
  for (int h = 1; h <= static_cast<int>(hours); h++) {
    const double from = std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); const int races = w.game().raceId(); const uint32_t people = w.ids;
    mess(w, r, 3300, 1); w.run(5); const double s = w.visitor(150); stuck += s > 150; worst = std::max(worst, std::min(s, 999.0)); w.run(75); w.sweep(); heap = heapMB(); if (h == 2 || hours < 2) first = heap;
    std::printf("  第 %d 小时：%d 场，来了 %u 人，下一位等 %.0f 秒，内存 %.2f MB，用时 %.0f 秒 %s\n", h, w.game().raceId() - races, w.ids - people, std::min(s, 999.0), heap, std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count() - from, w.bad.c_str());
  }
  OK("一整天：每个小时乱完，下一位都玩得上", stuck == 0 && worst < 130, "%d 次没玩上，最久 %.0f 秒", stuck, worst); OK("一整天：场面没乱过", w.bad.empty(), "%s", w.bad.c_str()); OK("一整天：内存不涨", heap - first < 3.3, "%.2f → %.2f MB", first, heap);      // 笔电睡醒时一口气补来的声音把两个队列撑到顶（各 4096 条、每条 400 字节，一共 3.1 MB），之后不再长：不是漏
}

int main(int argc, char** argv) {
  std::setvbuf(stdout, nullptr, _IOLBF, 1 << 16);
  const std::string root = argc > 1 ? argv[1] : "../..", mode = argc > 2 ? argv[2] : "", arg = argc > 3 ? argv[3] : "";
  if (!Venue::parse(slurp(root + "/unreal/Content/Data/venue.json"), venue)) { std::printf("读不到 venue.json\n"); return 2; }
  if (mode == "long") { days(arg.empty() ? 10 : std::atof(arg.c_str()), argc > 4 ? static_cast<uint32_t>(std::atoi(argv[4])) : 7); return finish(); }
  const auto part = [&](const char* name, auto f) {
    if (mode == "only" && arg != name) return;
    const auto a = std::chrono::steady_clock::now(); f(); std::printf("  [%s %.1f 秒]\n", name, std::chrono::duration<double>(std::chrono::steady_clock::now() - a).count());
  };
  part("link", [] { link(240); }); part("json", [] { json(20000); }); part("normal", normal); part("hostile", hostile); part("cheat", cheat); part("flood", flood); part("zombies", zombies);
  part("leaving", leaving); part("many", many); part("relays", relays); part("sleepy", sleepy); part("chaos", chaos);
  return finish();
}
