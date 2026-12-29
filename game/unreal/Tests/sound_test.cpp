// 声音的测试：不进引擎、不按真时间，把一整场（上船、倒数、比赛、夺标、烟花、开马达回起点）录下来量：不爆音、没变轻、每一声都响、都准时、不被盖住；
// 再查接缝和开头不咔哒、声卡抖动和卡顿、两小时候场、每块用时。用法：sound_test unreal目录 [match|joins|card|lobby] [录音.wav]
// 编译加 -fno-access-control：要看混音器收到的每一条命令，并把每种声音单独录一份。改坏哪里、哪一项会红，见每一项的名字。
#include "JmcApp.h"
#include "JmcSpray.h"
#include "testing.h"
#include <cstring>
#include <ctime>
#include <malloc.h>
#include <map>
#include <new>
#if defined(__SSE2__)
#include <xmmintrin.h>
#endif

using namespace jmc;
static constexpr double SR = 48000, LAT = 0.045;

static std::atomic<long> live{0};                          // 此刻占着多少堆内存
void* operator new(size_t n) { void* const p = std::malloc(n); live += static_cast<long>(malloc_usable_size(p)); return p; }
void operator delete(void* p) noexcept { if (p) live -= static_cast<long>(malloc_usable_size(p)); std::free(p); }
void operator delete(void* p, size_t) noexcept { ::operator delete(p); }

// ---------- 量具 ----------
static double dB(double p) { return 10 * std::log10(std::max(1e-14, p)); }
struct Bq { double b0, b1, b2, a1, a2, z1 = 0, z2 = 0; double run(double x) { const double y = b0 * x + z1; z1 = b1 * x - a1 * y + z2; z2 = b2 * x - a2 * y; return y; } };
struct Meter {                                             // 边录边量：每 10 毫秒的能量（BS.1770 的 K 计权）、每 0.25 毫秒里最陡的一跳
  Bq f[2][2] = {{{1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, 0.73248077421585}, {1, -2, 1, -1.99004745483398, 0.99007225036621}}, {{1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, 0.73248077421585}, {1, -2, 1, -1.99004745483398, 0.99007225036621}}};
  std::vector<double> pw; std::vector<float> edge; double e = 0; float was[2] = {}, j = 0; int n = 0;
  void put(const float* x, int frames, float k = 1) {
    for (int i = 0; i < frames; i++) {
      for (int c = 0; c < 2; c++) { const float v = x[2 * i + c] * k; const double y = f[c][1].run(f[c][0].run(v)); e += y * y; j = std::max(j, std::fabs(v - was[c])); was[c] = v; }
      n++; if (n % 12 == 0) { edge.push_back(j); j = 0; } if (n % 480 == 0) { pw.push_back(e / 480); e = 0; }
    }
  }
  double power(double a, double b) const { double s = 0; size_t m = 0; for (size_t i = static_cast<size_t>(std::max(0.0, a * 100)); i < pw.size() && static_cast<double>(i) < b * 100; i++) { s += pw[i]; m++; } return m ? s / static_cast<double>(m) : 0; }
  double loud(double a, double b) const { return -0.691 + dB(power(a, b)); }
  double top(double a, double b, double* at = nullptr) const { double m = -99; for (double t = a; t + 0.1 <= b + 1e-9; t += 0.01) { const double v = loud(t, t + 0.1); if (v > m) { m = v; if (at) *at = t; } } return m; }   // 0.1 秒窗，最响处
  double onset(double a, double b) const { const size_t i0 = static_cast<size_t>(std::max(0.0, a * 4000)), i1 = std::min(edge.size(), static_cast<size_t>(b * 4000)); float m = 0; for (size_t i = i0; i < i1; i++) m = std::max(m, edge[i]); for (size_t i = i0; i < i1; i++) if (edge[i] >= m * 0.5f) return static_cast<double>(i) / 4000; return -1; }
  double lufs() const {                                    // 整段响度：400 毫秒一块，去掉安静的
    std::vector<double> q; for (size_t i = 0; i + 40 <= pw.size(); i += 10) { double s = 0; for (size_t k = 0; k < 40; k++) s += pw[i + k]; if (-0.691 + dB(s / 40) > -70) q.push_back(s / 40); }
    const auto mean = [&](double floor) { double s = 0, m = 0; for (const double v : q) if (-0.691 + dB(v) > floor) { s += v; m++; } return -0.691 + dB(m > 0 ? s / m : 0); };
    return mean(mean(-70) - 10);
  }
};
static double truePeak(const std::vector<float>& x) {      // 八倍过采样、48 点窗：和限幅器里那把尺子分开写
  double h[7][48]; for (int p = 0; p < 7; p++) for (int j = 0; j < 48; j++) { const double t = j - 23 - (p + 1) / 8.0, w = std::cos(kPi * t / 49); h[p][j] = std::sin(kPi * t) / (kPi * t) * w * w; }
  double pk = 0;
  for (size_t c = 0; c < 2; c++) for (size_t i = 24; i + 26 < x.size() / 2; i++) {
    const double a = std::fabs(static_cast<double>(x[2 * i + c])), b = std::fabs(static_cast<double>(x[2 * i + 2 + c])); pk = std::max(pk, a); if (std::max(a, b) < 0.6) continue;
    for (const auto& q : h) { double y = 0; for (size_t j = 0; j < 48; j++) y += q[j] * static_cast<double>(x[2 * (i + j - 23) + c]); pk = std::max(pk, std::fabs(y)); }
  }
  return 20 * std::log10(std::max(1e-9, pk));
}
static double cpu() { timespec t; clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t); return static_cast<double>(t.tv_sec) * 1e3 + static_cast<double>(t.tv_nsec) / 1e6; }

// ---------- 录一整场 ----------
static std::vector<float> CLIPS[10]; static Venue venue;
static const char* const KIND[] = {"drum", "drum", "drum", "drum", "gong", "roar", "go", "cracker", "firework", "lake"};
static bool loadClips(const std::string& root) {
  static const char* const F[] = {"dagu-center-loud", "dagu-center-soft", "dagu-edge-loud", "dagu-edge-soft", "gong", "crowd-roar", "crowd-cheer", "firecracker", "fireworks", "lake"}; bool ok = true;
  for (int k = 0; k < 10; k++) { const std::string s = slurp(root + "/Content/Data/audio/" + F[k] + ".pcm"); std::vector<int16_t> p(s.size() / 2); if (!p.empty()) std::memcpy(p.data(), s.data(), p.size() * 2); for (const int16_t v : p) CLIPS[k].push_back(static_cast<float>(v) / 32768.f); if (p.empty()) { ok = false; std::printf("   缺录音 %s.pcm\n", F[k]); } }
  return ok;
}
static void setClips(Mixer& M) { for (int k = 0; k < 10; k++) M.setClip(static_cast<Clip>(k), CLIPS[k], 2, SR); }

struct Cue { std::string kind; double at; };               // 游戏叫它响的一条命令，该从第几秒放起
struct Show {
  std::vector<float> full; Meter all; std::map<std::string, Meter> solo; std::vector<Cue> cues; std::map<std::string, int> n, ev; std::vector<std::pair<double, double>> bang;   // bang：炸开的画面是几点、离镜头几米
  double t0 = 0, fin = 0, back = 0; std::vector<double> ms; size_t grains = 0, bubbles = 0;
};
// phones > 0：每条船这么多部手机，一个个上船、准备、按拍划；0：没人，自己来一场表演赛。声卡一次要 512 帧，Unreal 5.9 拆成背靠背两回 256
static void play(Show& W, int boats, int phones, uint32_t seed, bool split) {
  AppOptions o; o.boats = boats; o.seed = seed; o.demoIdle = phones ? 0 : 3; o.everyone = false; double clk = 1000; App app(o, venue, nullptr, [&] { return clk; });
  Mixer& M = app.mixer(); M.setLatency(LAT); setClips(M);
  struct Stem { std::string kind; std::unique_ptr<Mixer> m; }; std::vector<Stem> S;   // 单独一种：音量缩到千分之一，压缩、限幅都不动，出来再放大
  if (split) for (const char* const k : {"drum", "gong", "roar", "go", "cracker", "firework", "lake", "paddle", "motor", "sputter", "pull", "tick"}) {
    Stem q{k, std::make_unique<Mixer>(SR, 1u)}; q.m->setLatency(LAT); if (q.kind == "lake") { std::vector<float> x = CLIPS[9]; for (float& v : x) v *= 1e-3f; q.m->setClip(Clip::Lake, std::move(x), 2, SR); } S.push_back(std::move(q));
  }
  struct Hand { std::string id; int team; double err; int k = 0; }; std::vector<Hand> H; for (int t = 0; t < boats; t++) for (int i = 0; i < phones; i++) H.push_back({"h" + std::to_string(t) + std::to_string(i), t, 0.03 + 0.05 * i});
  Rng r(seed * 77 + 5); Phase ph = Phase::Lobby; size_t joined = 0, logged = 0; double hb = 0; float b[512]; Game& G = app.game();
  for (int64_t bi = 0, fi = 0;;) {
    const double ta = static_cast<double>(bi) * 512 / SR, tf = static_cast<double>(fi) / 60;
    if (tf <= ta) {
      clk = 1000 + tf; fi++;
      for (; joined < H.size() && tf > 1 + static_cast<double>(joined) * 0.6; joined++) G.onMessage(Json::obj().set("t", "join").set("id", H[joined].id).set("team", H[joined].team), clk);
      if (!H.empty() && joined == H.size() && tf > hb) { hb = tf + 1; for (const Hand& h : H) G.onMessage(Json::obj().set("t", ph == Phase::Lobby && !W.fin && tf > 5 ? "rdy" : "hb").set("id", h.id).set("v", 1), clk); }
      if (ph == Phase::Race) for (Hand& h : H) while (G.t0() + beatAt(h.k) + h.err < clk) { G.onMessage(Json::obj().set("t", "sk").set("id", h.id).set("ts", G.t0() + beatAt(h.k) + (r.next() - 0.5) * 2 * h.err).set("p", 0.8), clk); h.k++; }
      app.frame(clk);
      for (const Event& e : app.events()) {
        if (e.kind == Event::Kind::Splash) W.ev["paddle"]++;
        if (e.kind == Event::Kind::Firework) { W.ev["firework"]++; W.bang.push_back({tf + Spray::RISE, (e.pos - app.stage().drone().view().pos).len()}); }
        if (e.kind == Event::Kind::Puff && e.amount == 6) W.ev["sputter"]++;
        if (e.kind == Event::Kind::Puff && e.amount == 16) W.ev["motor"]++;
      }
      if (G.phase() != ph) { ph = G.phase(); if (ph == Phase::Race) W.t0 = G.t0() - 1000; if (ph == Phase::Result) W.fin = tf; if (ph == Phase::Lobby && W.fin > 0) W.back = tf; }
      for (; logged < M.posted_.size(); logged++) {
        const Mixer::Cmd& c = M.posted_[logged]; using Op = Mixer::Cmd::Op; std::string k; int64_t at = bi * 512;
        if (c.op == Op::Voice) { for (int i = 0; i < 10; i++) if (c.voice.buf == &M.clips_[i]) k = KIND[i]; at = c.voice.start < 0 ? at - 1 - c.voice.start : c.voice.start; }
        else if (c.op == Op::Paddle) { k = "paddle"; at = std::max(at, c.frame); }
        else k = c.op == Op::Tone ? "tick" : c.op == Op::Pull ? "pull" : c.op == Op::MotorNew ? (c.sputter ? "sputter" : "motor") : "";
        if (!k.empty()) { W.cues.push_back({k, static_cast<double>(at) / SR}); W.n[k]++; }
        for (Stem& q : S) if (c.op == Op::Hush || k == q.kind || (q.kind == "motor" && (c.op == Op::MotorSet || c.op == Op::MotorStop))) { Mixer::Cmd d = c; d.voice.gain *= 1e-3; d.paddle.gain *= 1e-3; if (c.op == Op::MotorSet) d.c *= 1e-3; else if (c.op != Op::Tone) d.a *= 1e-3; q.m->posted_.push_back(d); }
      }
      if (W.back > 0 && tf > W.back + 32) return;
    } else {
      for (int half = 0; half < 2; half++) {
        for (Stem& q : S) { q.m->render(b, 256, 1000 + ta); W.solo[q.kind].put(b, 256, q.kind == "tick" ? 1.f : 1000.f); }
        const double c0 = cpu(); M.render(b, 256, 1000 + ta); W.ms.push_back(cpu() - c0);
        W.grains = std::max(W.grains, M.water_.nz_.size()); W.bubbles = std::max(W.bubbles, M.water_.bub_.size()); W.full.insert(W.full.end(), b, b + 512); W.all.put(b, 256);
      }
      logged = 0; bi++;
    }
  }
}

static void match(const std::string& wav) {
  Show A, B; play(A, 2, 3, 2, true); play(B, 3, 0, 4, false);   // 两条船各三部手机；三条船坐满机器人（最吵、最费）
  const double pa = truePeak(A.full), pb = truePeak(B.full), la = A.all.lufs(), lb = B.all.lufs();
  std::printf("   两条船六部手机：%.1f LUFS，真峰值 %.2f dBTP；三条船十二人：%.1f LUFS，%.2f dBTP\n", la, pa, lb, pb);
  OK("整场：真峰值不超过 −1 dBTP", pa <= -1 && pb <= -1, "%.2f、%.2f", pa, pb);
  OK("整场：没有比加限幅之前轻（−15.5、−15.0 LUFS），也没有压成一条线", la > -15.5 && lb > -15.05 && la < -12 && lb < -12, "%.2f、%.2f", la, lb);
  if (!wav.empty()) if (std::FILE* const f = std::fopen(wav.c_str(), "wb")) { std::fwrite(A.full.data(), 4, A.full.size(), f); std::fclose(f); }
  // 该响的都响：画面上每件事对着混音器收到的命令数，每条命令在单独那一份里真的有这么响（0.1 秒窗，LUFS）
  struct Want { const char* kind; int count; double span, floor; }; const int beats = static_cast<int>(std::count_if(A.cues.begin(), A.cues.end(), [](const Cue& c) { return c.kind == "drum"; }));
  bool all = true; const int splashes = A.ev["paddle"];
  for (const Want& w : {Want{"drum", 0, .3, -15}, {"gong", 2, 1, -17}, {"roar", 1, 5, -15}, {"go", 1, 3, -27}, {"cracker", 4, .3, -22}, {"firework", A.ev["firework"], .6, -18}, {"paddle", 0, .25, -33}, {"motor", A.ev["motor"], 1, -18}, {"sputter", A.ev["sputter"], .5, -38}, {"pull", 5, .35, -31}, {"tick", 6, .1, -29}}) {
    double lo = 99, sum = 0; int m = 0; for (const Cue& c : A.cues) if (c.kind == w.kind) { const double v = A.solo[w.kind].top(c.at, c.at + w.span); lo = std::min(lo, v); sum += v; m++; }
    const bool ok = m > 0 && (w.count == 0 || m == w.count) && lo >= w.floor; all = all && ok; std::printf("   %-8s %4d 声，平均 %.1f，最轻 %.1f LUFS%s\n", w.kind, m, m ? sum / m : 0, lo, ok ? "" : "  ← 少了或太轻");
  }
  OK("每一声：锣、鼓、桨、欢呼、鞭炮、烟花、拉绳、马达、上船，一个不少、够响", all && A.ev["firework"] > 7 && A.ev["motor"] == 2 && A.ev["sputter"] == 3);
  OK("桨声：画面上每一朵水花都有声（入水、出水）", A.n["paddle"] >= splashes && splashes > 400, "%d 声，%d 朵", A.n["paddle"], splashes);
  OK("桨声：十二个人同一拍下桨，一段水声都没丢", B.grains > 192 && B.grains < 1024 && B.bubbles < 2048, "同时 %zu 段噪声、%zu 个气泡", B.grains, B.bubbles);
  double late = 0; int k = -3; for (; A.t0 + (k < 0 ? k : beatAt(k)) < A.fin; k++) { const double T = A.t0 + (k < 0 ? k : beatAt(k)); late = std::max(late, std::fabs(A.solo["drum"].onset(T - LAT - .02, T - LAT + .02) + LAT - T)); }
  OK("鼓点：每一拍听到的时刻都在拍上（差不到 2 毫秒）", beats >= 2 * (k + 3) && late < 0.002, "%d 拍，最多差 %.2f 毫秒", k + 3, late * 1000);
  // 鼓是大家划桨的准绳：每一拍那一刻，鼓比别的声音加起来都响
  int under = 0; for (int q = -3; q < k; q++) { const double T = A.t0 + (q < 0 ? q : beatAt(q)) - LAT; double at = 0; const double d = A.solo["drum"].top(T, T + .3, &at); double rest = 0; for (const auto& s : A.solo) if (s.first != "drum") rest += s.second.power(at, at + .1); under += d < -0.691 + dB(rest) + 3; }
  OK("鼓点：每一拍都压得住桨声、锣声（至少高 3 分贝）", under <= 1, "%d 拍被盖住", under);
  std::vector<double> d; for (const auto& g : A.bang) d.push_back(A.solo["firework"].onset(g.first - LAT - .03, g.first - LAT + .4) + LAT - g.first - g.second / 343); std::sort(d.begin(), d.end());
  const double mid = d.empty() ? 9 : d[d.size() / 2]; OK("烟花：炸响 = 炸开的画面 + 距离 / 343 秒（中位差不到 20 毫秒）", std::fabs(mid) < 0.02, "中位差 %.0f 毫秒", mid * 1000);
  std::sort(B.ms.begin(), B.ms.end()); double sum = 0; for (const double v : B.ms) sum += v; const double mean = sum / static_cast<double>(B.ms.size()), p999 = B.ms[B.ms.size() * 999 / 1000];
  std::printf("   三条船：每 256 帧（5.33 毫秒）平均用 %.3f 毫秒，千分之一的块超过 %.3f，最久 %.3f\n", mean, p999, B.ms.back());
  OK("用时：一个核上平均不到 20%，最忙的块不到一半", mean < 1.07 && p999 < 2.67, "平均 %.3f、%.3f 毫秒", mean, p999);
}

// ---------- 接缝、声卡、坏数 ----------
static std::vector<float> flat(double sec, float v) { return std::vector<float>(static_cast<size_t>(sec * SR) * 2, v); }
static void joins() {
  const auto jump = [](const std::vector<float>& x, size_t from) { double m = 0; for (size_t i = std::max<size_t>(from, 1); i < x.size() / 2; i++) m = std::max(m, std::fabs(static_cast<double>(x[2 * i] - x[2 * i - 2]))); return m; };
  const auto run = [](Mixer& M, double sec) { std::vector<float> x(static_cast<size_t>(sec * SR / 512) * 1024); for (size_t i = 0; i < x.size(); i += 1024) M.render(&x[i], 512, static_cast<double>(i / 2) / SR); return x; };
  { Mixer M(SR, 1); std::vector<float> r = flat(10, 0); for (size_t i = 0; i < r.size(); i++) r[i] = static_cast<float>(i / 2) / static_cast<float>(r.size() / 2) * 0.8f; M.setClip(Clip::Lake, r, 2, SR);   // 头是 0、尾是 0.8：不处理就是“咔”一下
    const double j = jump(run(M, 25), 48000); OK("湖水：循环绕回去的那一下不咔哒", j < 0.002, "跳了 %.4f", j); }
  { Mixer M(SR, 1); M.setClip(Clip::Lake, flat(10, 0.5f), 2, SR); const std::vector<float> x = run(M, 6); double early = 0; for (size_t i = 0; i < 48000; i++) early = std::max(early, std::fabs(static_cast<double>(x[2 * i]))); const double after = std::fabs(static_cast<double>(x[x.size() - 2]));
    OK("湖水：开场慢慢起来，不先冲一下", after > 0.05 && early <= after * 1.05 && jump(x, 1) < 0.002, "头一秒 %.3f，之后 %.3f", early, after); }
  { Mixer M(SR, 1); M.setClip(Clip::Fireworks, flat(23.5, 0.5f), 2, SR); float b[1024]; M.render(b, 512, 0); M.firework({0, 1}, 0.2); const std::vector<float> x = run(M, 8); double pk = 0; for (const float v : x) pk = std::max(pk, std::fabs(static_cast<double>(v)));
    OK("烟花：从录音中间切进去、切出来都不咔哒", pk > 0.3 && jump(x, 1) < 0.02, "响 %.2f，跳了 %.4f", pk, jump(x, 1)); }
  { Mixer M(SR, 1); setClips(M); float b[1024]; const int id = M.engineStart({0, 1}); double pk = 0; bool finite = true;
    for (int i = 0; i < 1000; i++) { if (i > 60 && i < 100) M.engineSet(id, std::nan(""), 0.5, 0.5, 0); if (i == 100) M.engineStop(id); if (i == 700) M.gong(-1); M.render(b, 512, i * 512 / SR); for (const float v : b) { finite = finite && std::isfinite(v); if (i > 700 && i < 800) pk = std::max(pk, std::fabs(static_cast<double>(v))); } }
    OK("坏数：物理算出个 NaN，也只坏那一台马达，之后照样响", finite && pk > 0.2, "%s，之后峰值 %.3f", finite ? "没有坏数" : "有坏数", pk); }
}
// 声卡怎么叫我们：step 给出第 i 次叫的时刻；中途停 gap 秒（这段时间声卡放的是空白）。返回之后每一下鼓差多少秒（最大）
static void card() {
  std::vector<float> click = flat(0.1, 0); for (size_t i = 192; i < 392; i++) click[2 * i] = click[2 * i + 1] = static_cast<float>(0.8 * std::exp(-static_cast<double>(i - 192) / 40));
  const auto run = [&](bool pairs, double jitter, double stall, double* first) {
    Mixer M(SR, 11); M.setLatency(LAT); for (int c = 0; c < 4; c++) M.setClip(static_cast<Clip>(c), click, 2, SR);
    Rng j(8); const int F = pairs ? 256 : 512; std::vector<float> b(static_cast<size_t>(2 * F)); double slip = 0, last = -1, worst = 0, next = 0, t0 = 2; int k = 0; bool locked = false; std::vector<double> hit;
    for (int64_t n = 0; n < 40 * 48000;) {
      if (stall > 0 && slip == 0 && n > 15 * 48000) slip = stall;   // 声卡停了这么久，游戏的钟照走
      const double now = 700 + static_cast<double>(n) / SR + slip + j.next() * jitter;
      for (; next < now - 700; next += 1.0 / 60) { if (!locked && next > t0 - .3) { M.lockClock(true); locked = true; } for (; t0 + beatAt(k) < next + .3; k++) M.drum(700 + t0 + beatAt(k), strikeAt(0, k), 0, {}); }
      for (int q = 0; q < (pairs ? 2 : 1); q++, n += F) { M.render(b.data(), F, now + q * 1e-4); for (int i = 0; i < F; i++) { const double t = static_cast<double>(n + i) / SR; if (std::fabs(static_cast<double>(b[static_cast<size_t>(2 * i)])) > 0.03 && t - last > .3) { last = t; hit.push_back(t + slip + LAT + jitter / 2); } } }
    }
    for (const double h : hit) { double e = 9; for (int q = 0; q < k; q++) e = std::min(e, std::fabs(h - t0 - beatAt(q))); if (stall == 0 || h > 15 + stall + 1.5) worst = std::max(worst, e); }
    if (first) *first = static_cast<double>(hit.size()); return worst;
  };
  double n = 0; const double two = run(true, 0.002, 0, &n), hang = run(false, 0.002, 0.4, nullptr);
  OK("声卡：Unreal 那样一次要两小块，鼓点照样在拍上（差不到 2 毫秒）", n > 40 && two < 0.002, "%.0f 下，最多差 %.2f 毫秒", n, two * 1000);
  OK("声卡：比赛中卡住 0.4 秒，一秒半之后鼓点回到拍上", hang < 0.004, "还差 %.0f 毫秒", hang * 1000);
  Mixer M(SR, 1); setClips(M); for (int i = 0; i < 200; i++) { M.drum(50000 + i, strikeAt(0, i), 0, {}); PaddleSound p; M.paddle(50000 + i, p); }   // 声卡还没开，钟是乱的
  std::vector<float> b(1024); Meter m; for (int i = 0; i < 300; i++) { if (i == 100) M.gong(-1); M.render(b.data(), 512, 50010 + i * 512 / SR); if (i > 100) m.put(b.data(), 512); }
  OK("声卡：没开之前排的鼓和桨不占位子，后来的声音照样响", m.top(0, 1) > -17 && M.voices_.size() < 5 && M.water_.busy() == 0, "%.1f LUFS，%zu 个声音占着，%d 段水声", m.top(0, 1), M.voices_.size(), M.water_.busy());
}

// ---------- 候场两小时 ----------
static void lobby() {
  Mixer M(SR, 3); M.setLatency(LAT); setClips(M); float b[1024]; const double c0 = cpu(), fast = 1 + 80e-6;   // 声卡和电脑的钟差百万分之八十：两小时差出半秒多
  double worst = 0, quiet = 99, e = 0, first = 0, last = 0, tw = -1; long heap = 0, grown = 0; int slow = 0, den = 0, i10 = 0; bool muteOk = true; Meter m; int64_t from = 0;
  const int64_t N = 7200 * 48000 / 512;
  for (int64_t i = 0; i < N; i++) {
    const double t = static_cast<double>(i) * 512 / SR, now = 500 + t * fast;
    if (i % (N / 12) == N / 24) { tw = now + 0.25; M.drum(tw, strikeAt(0, 0), 0, {}); M.tick(); m = Meter(); from = i; }   // 十分钟来一下，看还准不准
    if (i == N / 2 + 3000) M.mute(true);
    if (i == N / 2 + 9000) { muteOk = b[0] == 0 && b[1023] == 0; M.mute(false); }
#if defined(__SSE2__)
    _mm_setcsr(_mm_getcsr() & ~0x3fu);
#endif
    M.render(b, 512, now);
#if defined(__SSE2__)
    den += (_mm_getcsr() & 2) != 0;                        // 这一块里碰到过非规格化数（慢几十倍）
#endif
    if (tw > 0) { m.put(b, 512); if (i - from == 60) { const double want = (tw - LAT - 500) / fast - static_cast<double>(from) * 512 / SR; worst = std::max(worst, std::fabs(m.onset(want - .05, want + .05) - want)); tw = -1; } }
    for (const float v : b) e += static_cast<double>(v) * static_cast<double>(v);
    if (++i10 == 937) { const double r = dB(e / (937 * 1024)); if (i < N / 2 || i > N / 2 + 10000) { quiet = std::min(quiet, r); if (i < N / 4) first += r / 180; if (i > N * 3 / 4) last += r / 180; } e = 0; i10 = 0; }   // 每十秒一段
    if (i == N / 12) heap = live; if (i == N - 1) grown = live - heap;
  }
  const double ms = (cpu() - c0) / static_cast<double>(N); (void)slow;
  std::printf("   两小时：最轻的十秒 %.1f dBFS，头尾半小时差 %.2f dB，鼓点最多差 %.2f 毫秒，内存多了 %ld 字节，碰到非规格化数 %d 块，每 512 帧 %.4f 毫秒\n", quiet, last - first, worst * 1000, grown, den, ms);
  OK("候场两小时：不断声、不变轻变响", quiet > -55 && std::fabs(last - first) < 1, "最轻 %.1f，差 %.2f", quiet, last - first);
  OK("候场两小时：钟不漂，鼓点照样准（差不到 1 毫秒）", worst < 0.001, "差 %.2f 毫秒", worst * 1000);
  OK("候场两小时：内存不涨", grown <= 0, "多了 %ld 字节", grown);
  OK("候场两小时：不拖出非规格化数", den < 30, "%d 块", den);
  OK("静音：真的全静，再开回来", muteOk);
}

int main(int argc, char** argv) {
  const std::string root = argc > 1 ? argv[1] : ".", v = slurp(root + "/Content/Data/venue.json");
  const bool clips = loadClips(root), place = Venue::parse(v, venue); OK("录音十段都在（node Tools/data.mjs 转出来的）", clips && place); if (!clips || !place) return finish();
  const std::string part = argc > 2 ? argv[2] : ""; const auto want = [&](const char* k) { return part.empty() || part == k; };
  if (want("match")) match(argc > 3 ? argv[3] : "");
  if (want("joins")) joins();
  if (want("card")) card();
  if (want("lobby")) lobby();
  return finish();
}
