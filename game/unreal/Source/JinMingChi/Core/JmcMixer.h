// 整个游戏的声音在这里混成一路立体声（同 src/audio.js 的音频图）：鼓、锣、欢呼、鞭炮、烟花、湖水是录音，
// 桨声、舷外马达实时合成；湖面回响用卷积；最后压缩，再按真峰值限幅。
// 鼓点精确到采样：游戏线程提前 0.3 秒把每一下按游戏时钟排好，音频线程在那一帧开始放，不受画面帧率影响。
// render() 在音频线程上调，其余的都在游戏线程上调。
#pragma once
#include "JmcDrumPlan.h"
#include "JmcEngineSynth.h"
#include "JmcWaterSynth.h"
#include <array>
#include <atomic>
#include <complex>
#include <memory>
#include <mutex>
#include <vector>

namespace jmc {

struct Space { double pan = 0, gain = 1; };      // 在画面里的左右（−1..1）与远近

enum class Clip { DrumCenterLoud, DrumCenterSoft, DrumEdgeLoud, DrumEdgeSoft, Gong, Roar, Go, Cracker, Fireworks, Lake, Chime, Count };

// 游戏时钟（秒）↔ 音频帧。音频线程一块一块地推进，每块开头记一次“现在是几点、放到第几帧”，取中位数；
// 比赛开始后锁定，整场用同一个换算，鼓点间隔才稳。
// Unreal 一次要两小块（每块 256 帧，背靠背叫两回）：只有头一回算“现在”，不然中位数在两堆数之间跳 5 毫秒。声卡停过一阵（差出 0.1 秒以上）就从头量。
class AudioClock {
 public:
  void onBlock(double now, double audioTime);    // 音频线程
  double offset() const { return off_.load(std::memory_order_relaxed); }
  bool ready() const { return ready_.load(std::memory_order_relaxed); }
 private:
  std::array<double, 48> h_{};
  size_t at_ = 0, n_ = 0;
  double now0_ = 0, audio0_ = 0;
  std::atomic<double> off_{0};
  std::atomic<bool> ready_{false};
};

class Convolver {                                // 分段快速卷积（重叠保留），晚一段（256 帧）
 public:
  void setImpulse(const std::vector<float>& ir);
  void process(const float* in, float* out, int n);   // out 累加
 private:
  static constexpr int B = 256, N = 512;
  using C = std::complex<float>;
  static void fft(C* a, bool inverse);
  void block();
  std::vector<std::vector<C>> h_, x_;
  std::vector<C> s_ = std::vector<C>(N), y_ = std::vector<C>(N);
  size_t head_ = 0;
  std::vector<float> in_ = std::vector<float>(N, 0.f), out_ = std::vector<float>(B, 0.f);
  int fill_ = 0;
  size_t idle_ = 0;                              // 连着多少段没有声音进来：尾音放完就不用算了（候场时回响是空的）
};

// 限幅。量的是真峰值（四倍过采样，两个采样之间冒出来的也算），提前 3 毫秒把音量平滑地拉下来，再用 80 毫秒放回去：波形不削，不破音，出去的不超过 −1 dBTP。
class Limiter {
 public:
  explicit Limiter(double sampleRate);
  int latency() const { return look_ + 5; }      // 出来晚这么多帧
  double gain() const { return g_; }             // 此刻的音量（1 = 没压）
  void run(double& l, double& r);
 private:
  static constexpr int TAPS = 12;
  int look_, hot_ = 0;
  double rel_, env_ = 1, sum_, g_ = 1, h_[3][TAPS], x_[2][TAPS] = {};
  std::vector<double> box_, mv_, d_[2];          // 滑动平均；滑动最小值（单调队列）；延迟线
  std::vector<int64_t> mi_;
  size_t bi_ = 0, mh_ = 0, mn_ = 0, di_ = 0;
  int64_t n_ = 0;
};

class Mixer {
 public:
  explicit Mixer(double sampleRate, uint32_t seed = 1);

  // 开始出声之前先放好录音（交错排列的浮点采样）
  void setClip(Clip c, std::vector<float> interleaved, int channels, double rate);
  double sampleRate() const { return sr_; }

  // ---------- 游戏线程 ----------
  void setLatency(double sec) { latency_ = sec; }        // 从这里算出来到真从喇叭响起，中间隔多久
  void lockClock(bool on);
  void mute(bool m) { mute_.store(m); }
  bool muted() const { return mute_.load(); }
  void drum(double when, const Strike& hit, int team, const Space& sp);
  void hush();                                           // 已经排好、还没响的鼓点取消
  void gong(double when, double vol = 0.5);              // when < 0：马上
  void go(double when);
  void chime();                                          // the dragon's breath and the bells (chime/out/sound/chime.wav), starting now; same clock as the recorded swing
  void cheer(double delay, double roar = 0.6, double crackers = 0);   // crackers: that much later than the roar (the bells are heard first)
  void firework(const Space& sp, double delay);
  void paddle(double when, const PaddleSound& ev);
  void tick();
  int engineStart(const Space& sp);                      // 返回编号，之后每帧 engineSet，熄火 engineStop
  void engineSet(int id, double rpm, double load, double gain, double pan);
  void engineStop(int id);
  void pull(const Space& sp);                            // 拉一下启动绳
  void sputter(const Space& sp);                         // 没打着，咳两声
  void ambience(double gain) { lakeGain_.store(gain); }

  // ---------- 音频线程 ----------
  void render(float* interleavedStereo, int frames, double now);   // now：此刻的游戏时钟
  int64_t framesRendered() const { return frame_; }

 private:
  struct Buf { std::vector<float> d; int ch = 0; double rate = 48000; int frames = 0; };
  struct Biquad {
    double b0 = 1, b1 = 0, b2 = 0, a1 = 0, a2 = 0, s[2][2] = {{0, 0}, {0, 0}};
    void peaking(double f, double q, double db, double sr);
    void highshelf(double f, double db, double sr);
    double run(int c, double x) { const double y = b0 * x + s[c][0]; s[c][0] = b1 * x - a1 * y + s[c][1]; s[c][1] = b2 * x - a2 * y; return y; }
  };
  struct Voice {
    const Buf* buf = nullptr;
    int64_t start = 0;                 // 从第几帧开始
    double pos = 0, rate = 1, bend = 0, bendK = 1, end = 0, fade = 0;   // bend：鼓皮绷紧那一下的音高
    double gain = 1, pan = 0, wet = 0.2, rise = 0, up = 1;               // rise 每帧加 up，到 1 为止：从录音中间开始放也不咔哒
    bool eq = false, drum = false, loop = false;
    Biquad body, air;
  };
  struct Ramp {                        // 同 setTargetAtTime：到了 at 秒，往 to 以时间常数 tau 靠
    double v = 0;
    struct Seg { double at, to, tau; };
    std::vector<Seg> segs;
    void step(double t, double dt);
  };
  struct Motor {
    int id = 0;
    EngineSynth syn;
    Ramp rpm, load, miss, gain, pan;
    double hold = 0, dieAt = 1e18;
    bool dead = false;
    double wet = 0.14;
  };
  struct Tone { int64_t start; int n, len; double f, vol; };
  struct Sweep { std::vector<float> d; size_t at = 0; double rate = 1, gain = 1, pan = 0, x1 = 0, x2 = 0, y1 = 0, y2 = 0; };
  struct Cmd {
    enum class Op { Voice, Paddle, Hush, Tone, MotorNew, MotorSet, MotorStop, Pull } op = Op::Hush;
    Voice voice;
    PaddleSound paddle;
    int64_t frame = -1;
    int id = 0;
    double a = 0, b = 0, c = 0, d = 0;
    uint32_t seed = 0;
    bool sputter = false;
  };

  double at(double when);                                // 游戏时刻 → 音频时刻（秒）
  void post(Cmd c);
  void play(Clip c, double audioTime, double gain, double pan, double rate, double wet, double offset = 0, double dur = 0);
  void apply(Cmd& c);
  void renderVoice(Voice& v, int64_t f0, int n);
  void renderMotors(int n);
  void renderSweeps(int n);
  void master(float* out, int n);
  bool finished(const Voice& v) const;
  static void pan2(double pan, bool stereo, double l, double r, double& ol, double& orr);

  double sr_, latency_ = 0.06, lag_ = 0;                 // lag_：压缩、限幅要先看几毫秒，所有声音都晚这么多，排的时候提前
  Buf clips_[static_cast<int>(Clip::Count)];
  AudioClock clock_;
  bool locked_ = false;
  double lockedOff_ = 0;
  Rng rnd_;                                              // 只在游戏线程上用
  int nextMotor_ = 1;
  std::atomic<bool> mute_{false};
  std::atomic<double> lakeGain_{0.22};

  std::mutex mx_;
  std::vector<Cmd> posted_;                              // 两个线程之间只有这一处要锁

  // 以下只有音频线程碰
  std::vector<Cmd> taken_;
  std::vector<Voice> voices_;
  std::vector<std::unique_ptr<Motor>> motors_;
  std::vector<Tone> tones_;
  std::vector<Sweep> sweeps_;
  WaterSynth water_;
  Convolver verb_[2];
  std::vector<float> dry_[2], wet_[2], tmp_[2];
  int64_t frame_ = 0;
  double env_ = 0, masterGain_ = 0.9;
  std::vector<float> look_[2];
  size_t lookAt_ = 0;
  Limiter lim_;
};

} // namespace jmc
