// 没有画面的大屏：真的连上中转、真的开房间，手机扫码（或打开 row.html?r=房间）就能玩。拿来证明手机那边一个字都不用改，也能录下整场的声音。
// 用法：runner --room ABCDE --url ws://127.0.0.1:8083/mqtt [--seconds 120] [--boats 2] [--wav 出.wav] [--root 项目目录]
#include "JmcApp.h"
#include "testing.h"
#include "wire_socket.h"
#include <atomic>
#include <chrono>
#include <cstdlib>
#include <thread>

using namespace jmc;
static double clockNow() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

int main(int argc, char** argv) {
  AppOptions o; std::string wav, root = ".."; bool drummer = false; double secs = 120; o.broker = 3; o.seed = static_cast<uint32_t>(clockNow() * 1000);
  for (int i = 1; i + 1 < argc; i += 2) {
    const std::string k = argv[i], v = argv[i + 1];
    if (k == "--room") o.room = v; else if (k == "--url") o.brokerUrl = v; else if (k == "--seconds") secs = std::atof(v.c_str()); else if (k == "--boats") o.boats = std::atoi(v.c_str());
    else if (k == "--wav") wav = v; else if (k == "--root") root = v; else if (k == "--drum") drummer = o.realDrum = v == "real"; else if (k == "--demo") o.demoIdle = std::atof(v.c_str());
  }
  Venue venue; if (!Venue::parse(slurp(root + "/unreal/Content/Data/venue.json"), venue)) { std::fprintf(stderr, "读不到 venue.json\n"); return 2; }
  App app(o, venue, [](const std::string& u) { return std::make_unique<SocketWire>(u); }, clockNow);
  const auto clip = [&](Clip c, const std::string& f, int ch) {   // 48 kHz 浮点原始数据（ffmpeg 转好的）
    const std::string s = slurp(f); if (s.empty()) return; std::vector<float> v(s.size() / 4); std::memcpy(v.data(), s.data(), v.size() * 4); app.mixer().setClip(c, std::move(v), ch, 48000);
  };
  if (!wav.empty()) {
    const char* N[] = {"dagu-center-loud.wav", "dagu-center-soft.wav", "dagu-edge-loud.wav", "dagu-edge-soft.wav", "gong", "crowd-roar", "crowd-cheer", "firecracker", "fireworks", "lake"};
    for (int i = 0; i < 10; i++) {
      const std::string tmp = root + "/unreal/Tests/build/clip.f32", cmd = "f=$(ls '" + root + "/audio/'" + N[i] + "* | head -1); ffmpeg -v error -y -i \"$f\" -f f32le -ar 48000 -ac 2 '" + tmp + "'"; if (std::system(cmd.c_str())) continue;
      clip(static_cast<Clip>(i), tmp, 2);
    }
  }
  std::atomic<bool> stop{false}; std::vector<float> rec;
  std::thread audio([&] { std::vector<float> b(2 * 480); double next = clockNow(); while (!stop) { app.mixer().render(b.data(), 480, clockNow()); if (!wav.empty()) rec.insert(rec.end(), b.begin(), b.end()); next += 0.01; std::this_thread::sleep_for(std::chrono::duration<double>(next - clockNow())); } });
  // --drum real: somebody beats a real drum in front of the microphone, hit k at 0.1 + 0.8 k + 0.06 sin 1.7 k seconds after the start (phones.mjs knows the same rule)
  std::atomic<double> start{-1}; std::thread mic([&] {
    if (!drummer) return; const std::string s = slurp(root + "/unreal/Content/Data/audio/dagu-center-loud.pcm"); std::vector<float> d(s.size() / 4); for (size_t i = 0; i < d.size(); i++) { int16_t a[2]; std::memcpy(a, s.data() + i * 4, 4); d[i] = static_cast<float>(a[0] + a[1]) / 65536.f * .6f; }
    const double from = clockNow(); for (long n = 0; !stop; n += 480) {
      const double want = from + static_cast<double>(n + 480) / 48000 + 0.015, w = want - clockNow(); if (w > 0) std::this_thread::sleep_for(std::chrono::duration<double>(w));
      std::vector<float> x(480, 0.f); const double a = from + static_cast<double>(n) / 48000, t = start; if (t > 0) for (int k = 0; k < 90; k++) { const long q = std::lround((a - t - (0.1 + 0.8 * k + 0.06 * std::sin(1.7 * k))) * 48000); if (q > -480 && q < static_cast<long>(d.size())) for (long i = std::max(0L, -q); i < 480 && q + i < static_cast<long>(d.size()); i++) x[static_cast<size_t>(i)] += d[static_cast<size_t>(q + i)]; }
      app.hear(x.data(), 480, 48000);
    } });
  const double epoch = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count() - clockNow();
  std::printf("{\"ev\":\"start\",\"room\":\"%s\",\"phone\":\"%s\",\"epoch\":%.6f}\n", app.game().room().c_str(), app.phoneUrl().c_str(), epoch); std::fflush(stdout);
  Phase ph = Phase::Lobby; LinkState ls = LinkState::Offline; size_t np = 0; const double t0 = clockNow(); double next = t0;
  while (clockNow() - t0 < secs) {
    SocketWire::pollAll(); app.frame(clockNow()); start = app.game().phase() == Phase::Count || app.game().phase() == Phase::Race ? app.game().t0() : -1;
    if (app.net() != ls) { ls = app.net(); std::printf("{\"ev\":\"net\",\"online\":%d}\n", ls == LinkState::Online); std::fflush(stdout); }
    if (app.game().players().size() != np) { np = app.game().players().size(); std::printf("{\"ev\":\"players\",\"n\":%zu}\n", np); std::fflush(stdout); }
    if (app.game().phase() != ph) {
      ph = app.game().phase(); const Game& g = app.game();
      std::printf("{\"ev\":\"phase\",\"ph\":\"%s\",\"t\":%.2f,\"win\":%d,\"fin\":%.2f,\"dist\":[%.1f,%.1f],\"players\":[", phaseName(ph), clockNow() - t0, g.winner(), g.finishRel(), g.dist(0), g.dist(1));
      bool first = true; for (const Player& p : g.players()) { std::printf("%s{\"id\":\"%s\",\"team\":%d,\"seat\":%d,\"strokes\":%d,\"perfect\":%d,\"rtt\":%.4f}", first ? "" : ",", p.id.c_str(), p.team, p.seat, p.strokes, p.perfect, p.rtt); first = false; }
      std::printf("],\"stats\":[{\"sync\":%d},{\"sync\":%d}]}\n", g.stats(0).sync, g.stats(1).sync); std::fflush(stdout);
    }
    next += 1.0 / 60; const double w = next - clockNow(); if (w > 0) std::this_thread::sleep_for(std::chrono::duration<double>(w)); else next = clockNow();
  }
  stop = true; audio.join(); mic.join();
  if (!wav.empty()) {
    std::FILE* f = std::fopen(wav.c_str(), "wb"); if (f) {
      const uint32_t n = static_cast<uint32_t>(rec.size() * 2), sr = 48000, br = sr * 4; const uint32_t riff = 36 + n, sz = 16; const uint16_t pcm = 1, ch = 2, al = 4, bits = 16;
      std::fwrite("RIFF", 1, 4, f); std::fwrite(&riff, 4, 1, f); std::fwrite("WAVEfmt ", 1, 8, f); std::fwrite(&sz, 4, 1, f); std::fwrite(&pcm, 2, 1, f); std::fwrite(&ch, 2, 1, f); std::fwrite(&sr, 4, 1, f); std::fwrite(&br, 4, 1, f); std::fwrite(&al, 2, 1, f); std::fwrite(&bits, 2, 1, f); std::fwrite("data", 1, 4, f); std::fwrite(&n, 4, 1, f);
      for (const float x : rec) { const int16_t s = static_cast<int16_t>(clampd(x, -1, 1) * 32767); std::fwrite(&s, 2, 1, f); }
      std::fclose(f);
    }
  }
  return 0;
}
