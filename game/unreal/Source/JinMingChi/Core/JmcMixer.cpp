#include "JmcMixer.h"

namespace jmc {
namespace mix {
static constexpr int BLOCK = 128;                        // 内部一次算这么多帧（马达、音量按块更新）
static constexpr double PRE = 0.004;                     // 鼓的录音里，击打瞬间之前留的秒数（tools/drum_samples.py 裁的）
static constexpr double FW_AT[][2] = {{0.447, 6.15}, {6.857, 3.25}, {10.259, 2.79}, {13.166, 2.69}, {15.993, 6.44}};   // 烟花录音里的五声：[炸响前 4 毫秒, 长度] 秒（网页版那份开头多带 50–150 毫秒空白，响得晚）
static constexpr double TUNE[] = {0.97, 1.03, 0.92};     // 每条船一面鼓，音高略不同
static constexpr double LOOK = 0.005;                    // 压缩器先看这么远，大音量不会“啪”地冒出来
// 展位上吵，和网页版比：桨声、烟花远近的差别减半（开方）、整体抬一点，鞭炮、上船那一声也抬高，不然全埋在人声和欢呼里
static constexpr double PADDLE = 1.25, FIREWORK = 0.95, CRACKER = 0.8, TICK = 0.16;
static constexpr double DRIVE = 1.06;                    // 限幅前再推一点：峰值压下来了，整场不能变轻
static constexpr double SLIP = 0.012;                    // 比赛中声卡和游戏时钟错开这么多（卡过、断过）就重新锁
} // namespace mix

// ---------- 时钟 ----------
void AudioClock::onBlock(double now, double audioTime) {
  const double o = audioTime - now;
  if (n_ && now - now0_ < 0.25 * (audioTime - audio0_)) return;
  if (n_ && std::fabs(o - offset()) > 0.1) at_ = n_ = 0;
  now0_ = now; audio0_ = audioTime;
  h_[at_] = o; at_ = (at_ + 1) % h_.size(); n_ = std::min(n_ + 1, h_.size());
  std::array<double, 48> s = h_;
  const auto mid = s.begin() + static_cast<std::ptrdiff_t>(n_ / 2);
  std::nth_element(s.begin(), mid, s.begin() + static_cast<std::ptrdiff_t>(n_));
  off_.store(*mid, std::memory_order_relaxed);
  ready_.store(true, std::memory_order_relaxed);
}

// ---------- 卷积 ----------
void Convolver::fft(C* a, bool inverse) {
  for (int i = 1, j = 0; i < N; i++) {
    int bit = N >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) std::swap(a[i], a[j]);
  }
  static const std::vector<C> W = [] { std::vector<C> w(N / 2); for (int i = 0; i < N / 2; i++) { const double t = -kTau * i / N; w[static_cast<size_t>(i)] = C(static_cast<float>(std::cos(t)), static_cast<float>(std::sin(t))); } return w; }();
  for (int len = 2; len <= N; len <<= 1) {
    const int half = len / 2, step = N / len;
    for (int i = 0; i < N; i += len) for (int k = 0; k < half; k++) {
      C w = W[static_cast<size_t>(k * step)];
      if (inverse) w = std::conj(w);
      const C u = a[i + k], q = a[i + k + half];
      const C v(q.real() * w.real() - q.imag() * w.imag(), q.real() * w.imag() + q.imag() * w.real());
      a[i + k] = u + v; a[i + k + half] = u - v;
    }
  }
}
void Convolver::setImpulse(const std::vector<float>& ir) {
  h_.clear();
  for (size_t p = 0; p < ir.size(); p += B) {
    std::vector<C> s(N, C(0, 0));
    for (size_t i = 0; i < B && p + i < ir.size(); i++) s[i] = C(ir[p + i], 0);
    fft(s.data(), false);
    s.resize(N / 2 + 1);
    h_.push_back(std::move(s));
  }
  x_.assign(h_.size(), std::vector<C>(N / 2 + 1, C(0, 0)));
  head_ = 0;
}
void Convolver::block() {
  idle_ = std::all_of(in_.begin(), in_.end(), [](float v) { return v == 0; }) ? std::min(idle_ + 1, h_.size() + 2) : 0;
  if (idle_ > h_.size() + 1) { std::fill(out_.begin(), out_.end(), 0.f); return; }
  std::vector<C>&s = s_, &y = y_;                       // 音频线程上不临时要内存
  for (size_t i = 0; i < N; i++) s[i] = C(in_[i], 0);
  fft(s.data(), false);
  if (h_.empty()) { std::fill(out_.begin(), out_.end(), 0.f); return; }
  head_ = (head_ + h_.size() - 1) % h_.size();
  std::copy(s.begin(), s.begin() + N / 2 + 1, x_[head_].begin());
  std::fill(y.begin(), y.end(), C(0, 0));
  for (size_t p = 0; p < h_.size(); p++) {
    const C* const X = x_[(head_ + p) % h_.size()].data(); const C* const H = h_[p].data();
    for (size_t k = 0; k <= N / 2; k++) {
      const float ar = X[k].real(), ai = X[k].imag(), br = H[k].real(), bi = H[k].imag();
      y[k] += C(ar * br - ai * bi, ar * bi + ai * br);
    }
  }
  for (size_t k = 1; k < N / 2; k++) y[N - k] = std::conj(y[k]);
  fft(y.data(), true);
  for (size_t i = 0; i < B; i++) out_[i] = y[B + i].real() / static_cast<float>(N);
}
void Convolver::process(const float* in, float* out, int n) {
  for (int i = 0; i < n; i++) {
    out[i] += out_[static_cast<size_t>(fill_)];
    in_[static_cast<size_t>(B + fill_)] = in[i];
    if (++fill_ == B) { block(); std::copy(in_.begin() + B, in_.end(), in_.begin()); fill_ = 0; }
  }
}

// ---------- 限幅 ----------
Limiter::Limiter(double sr) : look_(std::max(8, static_cast<int>(sr * 0.003))), rel_(1 - std::exp(-1 / (0.08 * sr))), sum_(look_) {
  for (int p = 0; p < 3; p++) {                           // 两个采样之间 1/4、2/4、3/4 处的值：加窗 sinc
    double s = 0;
    for (int j = 0; j < TAPS; j++) { const double t = j - 5 - (p + 1) / 4.0, w = std::cos(kPi * t / 13); s += h_[p][j] = std::sin(kPi * t) / (kPi * t) * w * w; }
    for (double& v : h_[p]) v /= s;
  }
  box_.assign(static_cast<size_t>(look_), 1.0); mv_.assign(static_cast<size_t>(look_) + 1, 1.0); mi_.assign(static_cast<size_t>(look_) + 1, 0);
  for (auto& d : d_) d.assign(static_cast<size_t>(latency()), 0.0);
}
void Limiter::run(double& l, double& r) {
  static constexpr double CEIL = 0.876;                   // −1.15 dBTP：给测量和声卡重采样的误差留 0.15 dB
  for (auto& x : x_) std::copy(x + 1, x + TAPS, x);
  x_[0][TAPS - 1] = l; x_[1][TAPS - 1] = r;
  if (std::max(std::fabs(l), std::fabs(r)) > 0.4) hot_ = TAPS;   // 十二个采样都不到 0.4，中间不可能冒过顶：不用算
  double pk = 0;
  if (hot_ > 0) {
    hot_--;
    for (const auto& x : x_) { pk = std::max(pk, std::fabs(x[5])); for (const auto& h : h_) { double y = 0; for (int j = 0; j < TAPS; j++) y += h[j] * x[j]; pk = std::max(pk, std::fabs(y)); } }
  }
  // 往后 look_ 帧里要压得最狠的那一下 → 立刻跟下去、慢慢放回来 → 再平均 look_ 帧：到那一下时正好压够
  const double need = pk > CEIL ? CEIL / pk : 1; const size_t W = mv_.size();
  if (mn_ && mi_[mh_] + static_cast<int64_t>(W) <= n_) { mh_ = (mh_ + 1) % W; mn_--; }
  while (mn_ && mv_[(mh_ + mn_ - 1) % W] >= need) mn_--;
  mv_[(mh_ + mn_) % W] = need; mi_[(mh_ + mn_) % W] = n_; mn_++; n_++;
  const double m = mv_[mh_];
  env_ = m < env_ ? m : env_ + (m - env_) * rel_;
  sum_ += env_ - box_[bi_]; box_[bi_] = env_;
  if (++bi_ == box_.size()) { bi_ = 0; sum_ = 0; for (const double v : box_) sum_ += v; }   // 每圈重加一遍，误差不会越攒越多
  g_ = std::min(1.0, sum_ / look_);
  const double a = d_[0][di_] * g_, b = d_[1][di_] * g_;
  d_[0][di_] = l; d_[1][di_] = r; di_ = (di_ + 1) % d_[0].size(); l = a; r = b;
}

// ---------- 滤波 ----------
void Mixer::Biquad::peaking(double f, double q, double db, double sr) {
  const double A = std::pow(10, db / 40), w = kTau * f / sr, al = std::sin(w) / (2 * q), cs = std::cos(w), a0 = 1 + al / A;
  b0 = (1 + al * A) / a0; b1 = -2 * cs / a0; b2 = (1 - al * A) / a0; a1 = b1; a2 = (1 - al / A) / a0;
}
void Mixer::Biquad::highshelf(double f, double db, double sr) {
  const double A = std::pow(10, db / 40), w = kTau * f / sr, al = std::sin(w) / 2 * std::sqrt(2.0), cs = std::cos(w), k = 2 * std::sqrt(A) * al;
  const double a0 = (A + 1) - (A - 1) * cs + k;
  b0 = A * ((A + 1) + (A - 1) * cs + k) / a0; b1 = -2 * A * ((A - 1) + (A + 1) * cs) / a0; b2 = A * ((A + 1) + (A - 1) * cs - k) / a0;
  a1 = 2 * ((A - 1) - (A + 1) * cs) / a0; a2 = ((A + 1) - (A - 1) * cs - k) / a0;
}
void Mixer::Ramp::step(double t, double dt) {
  while (segs.size() > 1 && segs[1].at <= t) segs.erase(segs.begin());
  if (!segs.empty() && segs[0].at <= t) v = segs[0].tau > 0 ? v + (segs[0].to - v) * (1 - std::exp(-dt / segs[0].tau)) : segs[0].to;
}

// ---------- 搭好 ----------
Mixer::Mixer(double sampleRate, uint32_t seed) : sr_(sampleRate), rnd_(seed), water_(sampleRate, seed ^ 0x51ed270bu, 2048, 1024), lim_(sampleRate) {   // 十二个人同一拍下桨要四百多段噪声；网页版只留 192 段，后几位的拍水声就没了
  // 湖上的回响：岸边楼阁、邻船的几道早期反射，加一条越往后越闷的尾音
  Rng r(0x6a6d63);
  const int n = static_cast<int>(sr_ * 1.5);
  std::vector<float> ir[2];
  double pw = 0;
  for (int ch = 0; ch < 2; ch++) {
    std::vector<double> d(static_cast<size_t>(n));
    double lp = 0;
    for (int i = 0; i < n; i++) {
      const double t = i / sr_, a = std::min(0.97, 0.2 + t * 1.6);   // 一阶低通，系数随时间变大：高频衰减得快
      lp = lp * a + (r.next() * 2 - 1) * (1 - a);
      d[static_cast<size_t>(i)] = lp * std::sqrt((1 + a) / (1 - a)) * 0.55 * std::exp(-t * 4.6) * std::min(1.0, t / 0.02);
    }
    static constexpr double EARLY[][3] = {{0.011, 0.5, 0.002}, {0.023, 0.32, 0.003}, {0.047, 0.25, 0.005}, {0.13, 0.2, 0.012}, {0.21, 0.12, 0.02}};
    for (const auto& e : EARLY) {
      const int i0 = static_cast<int>((e[0] + ch * 0.0017) * sr_), m = static_cast<int>(e[2] * sr_);   // 两声道错开一点，听着宽
      for (int j = 0; j < m && i0 + j < n; j++) d[static_cast<size_t>(i0 + j)] += (r.next() * 2 - 1) * e[1] * std::exp(-j / (m * 0.35));
    }
    for (const double v : d) { ir[ch].push_back(static_cast<float>(v)); pw += v * v; }
  }
  // 和浏览器的 ConvolverNode 一样按响度归一
  const float k = static_cast<float>(0.00125 * 44100 / sr_ / std::max(0.000125, std::sqrt(pw / (2.0 * n))));
  for (int ch = 0; ch < 2; ch++) { for (float& v : ir[ch]) v *= k; verb_[ch].setImpulse(ir[ch]); }
  for (int ch = 0; ch < 2; ch++) {
    dry_[ch].assign(mix::BLOCK, 0); wet_[ch].assign(mix::BLOCK, 0); tmp_[ch].assign(mix::BLOCK, 0);
    look_[ch].assign(static_cast<size_t>(std::max(1.0, sr_ * mix::LOOK)), 0);
  }
  lag_ = (static_cast<double>(look_[0].size()) + lim_.latency()) / sr_;
  voices_.reserve(96); posted_.reserve(256); taken_.reserve(256);
}
void Mixer::setClip(Clip c, std::vector<float> d, int channels, double rate) {
  Buf& b = clips_[static_cast<int>(c)];
  b.ch = std::max(1, std::min(2, channels)); b.rate = rate; b.frames = static_cast<int>(d.size()) / b.ch; b.d = std::move(d);
  if (c == Clip::Lake && b.frames > 8) {                 // 首尾叠 50 毫秒：绕回去的那一下接得上
    const int x = std::min(static_cast<int>(rate * 0.05), b.frames / 4), n = b.frames - x;
    for (int i = 0; i < x; i++) for (int k = 0; k < b.ch; k++) { const double u = (i + 0.5) / x * kPi / 2; float& v = b.d[static_cast<size_t>(i * b.ch + k)]; v = static_cast<float>(v * std::sin(u) + b.d[static_cast<size_t>((n + i) * b.ch + k)] * std::cos(u)); }
    b.frames = n;
  }
}

// ---------- 游戏线程 ----------
void Mixer::lockClock(bool on) { locked_ = false; if (on) { lockedOff_ = clock_.offset(); locked_ = clock_.ready(); } }
double Mixer::at(double when) {
  const double off = clock_.offset();
  if (!locked_ || std::fabs(off - lockedOff_) > mix::SLIP) lockedOff_ = off;
  return when + lockedOff_ - latency_ - lag_;
}
void Mixer::post(Cmd c) { const std::lock_guard<std::mutex> g(mx_); if (posted_.size() < 4096) posted_.push_back(std::move(c)); }

void Mixer::play(Clip clip, double t, double gain, double pan, double rate, double wet, double offset, double dur) {
  const Buf& b = clips_[static_cast<int>(clip)];
  if (!b.frames) return;
  Cmd c; c.op = Cmd::Op::Voice;
  Voice& v = c.voice;
  v.buf = &b; v.start = t < 0 ? -1 : static_cast<int64_t>(std::llround(t * sr_)); v.rate = rate * b.rate / sr_; v.gain = gain; v.pan = pan; v.wet = wet;
  v.pos = offset * b.rate; v.end = dur > 0 ? std::min<double>(b.frames, (offset + dur) * b.rate) : b.frames; v.fade = dur > 0 ? 0.15 * b.rate * rate : 0; v.up = 1 / (0.001 * sr_);
  post(std::move(c));
}

void Mixer::drum(double when, const Strike& hit, int team, const Space& sp) {
  const double v = hit.vel, sel = v + (rnd_.next() - 0.5) * 0.16;   // 重/轻看力度，交界处带点随机，两种都会出现
  const Clip clip = hit.edge ? (sel > 0.86 ? Clip::DrumEdgeLoud : Clip::DrumEdgeSoft) : (sel > 0.86 ? Clip::DrumCenterLoud : Clip::DrumCenterSoft);
  const Buf& b = clips_[static_cast<int>(clip)];
  if (!b.frames) return;
  const double tune = mix::TUNE[std::max(0, std::min(2, team))] * (1 + rnd_.gauss() * 0.006);
  Cmd c; c.op = Cmd::Op::Voice;
  Voice& o = c.voice;
  o.buf = &b; o.drum = true; o.eq = true; o.start = static_cast<int64_t>(std::llround((at(when) - mix::PRE / tune) * sr_)); o.end = b.frames;
  o.rate = tune * b.rate / sr_; o.bend = 0.022 * v * v; o.bendK = std::exp(-1 / (0.045 * sr_));   // 打得越重，鼓皮那一瞬绷得越紧：开头音高略高，几十毫秒内落回
  o.body.peaking(160 + 120 * rnd_.next(), 1.3, rnd_.gauss() * 1.6, sr_);                        // 鼓腔共鸣每一下也略不同
  o.air.highshelf(2200, clampd((v - 0.85) * 20 + std::fabs(hit.lat) * 25 + rnd_.gauss(), -8, 6), sr_);   // 力度越大、离鼓心越远越亮
  o.gain = 0.5 * std::pow(v, 1.6) * (1 + rnd_.gauss() * 0.04) * sp.gain; o.pan = sp.pan; o.wet = 0.22;
  post(std::move(c));
}
void Mixer::hush() { Cmd c; c.op = Cmd::Op::Hush; post(std::move(c)); }
void Mixer::gong(double when, double vol) { play(Clip::Gong, when < 0 ? -1 : at(when), vol * 1.25, 0, 0.98 + rnd_.next() * 0.04, 0.35); }
void Mixer::go(double when) { play(Clip::Go, at(when) + 0.35, 0.32, 0, 1, 0.3); }
void Mixer::chime() { play(Clip::Chime, -1, 1.05, 0, 1, 0.12); }
void Mixer::cheer(double delay, double roar, double crackers) {
  const auto later = [&](Clip clip, double d, double gain, double pan, double rate, double wet) {
    const Buf& b = clips_[static_cast<int>(clip)];
    if (!b.frames) return;
    Cmd k; k.op = Cmd::Op::Voice; Voice& v = k.voice;
    v.buf = &b; v.start = -1 - static_cast<int64_t>(d * sr_);   // 负数：从收到的那一刻起再等这么多帧
    v.rate = rate * b.rate / sr_; v.gain = gain; v.pan = pan; v.wet = wet; v.end = b.frames; v.up = 1 / (0.001 * sr_);
    post(std::move(k));
  };
  later(Clip::Roar, delay, roar, 0, 1, 0.25);
  static constexpr double POPS[][2] = {{0.35, -0.6}, {0.95, 0.55}, {1.55, -0.15}, {2.3, 0.4}};   // 左右各处，一挂接一挂
  for (const auto& p : POPS) { const double d = delay + crackers + p[0] + rnd_.next() * 0.15, r = 0.9 + rnd_.next() * 0.2; later(Clip::Cracker, d, mix::CRACKER, p[1], r, 0.3); }
}
void Mixer::firework(const Space& sp, double delay) {
  const Buf& b = clips_[static_cast<int>(Clip::Fireworks)];
  if (!b.frames) return;
  const auto& w = mix::FW_AT[rnd_.below(5)];
  const double rate = 0.92 + rnd_.next() * 0.16;
  Cmd c; c.op = Cmd::Op::Voice; Voice& v = c.voice;
  v.buf = &b; v.start = -1 - static_cast<int64_t>(std::max(0.0, delay - latency_ - lag_) * sr_); v.rate = rate * b.rate / sr_; v.gain = std::sqrt(sp.gain) * mix::FIREWORK; v.pan = sp.pan; v.wet = 0.35; v.up = 1 / (0.002 * sr_);
  v.pos = w[0] * b.rate; v.end = std::min<double>(b.frames, (w[0] + w[1]) * b.rate); v.fade = 0.15 * b.rate * rate;
  post(std::move(c));
}
void Mixer::paddle(double when, const PaddleSound& ev) {
  Cmd c; c.op = Cmd::Op::Paddle; c.paddle = ev; c.paddle.seed = static_cast<uint32_t>(rnd_.next() * 4294967295.0); c.paddle.gain = std::sqrt(ev.gain) * mix::PADDLE;
  c.frame = static_cast<int64_t>(std::llround(at(when) * sr_));
  post(std::move(c));
}
void Mixer::tick() { Cmd c; c.op = Cmd::Op::Tone; post(std::move(c)); }
int Mixer::engineStart(const Space& sp) {
  Cmd c; c.op = Cmd::Op::MotorNew; c.id = nextMotor_++; c.a = sp.gain; c.b = sp.pan; c.seed = static_cast<uint32_t>(rnd_.next() * 4294967295.0);
  const int id = c.id;
  post(std::move(c));
  return id;
}
void Mixer::engineSet(int id, double rpm, double load, double gain, double pan) { Cmd c; c.op = Cmd::Op::MotorSet; c.id = id; c.a = rpm; c.b = load; c.c = gain; c.d = pan; post(std::move(c)); }
void Mixer::engineStop(int id) { Cmd c; c.op = Cmd::Op::MotorStop; c.id = id; post(std::move(c)); }
void Mixer::sputter(const Space& sp) {
  Cmd c; c.op = Cmd::Op::MotorNew; c.sputter = true; c.a = sp.gain; c.b = sp.pan; c.c = 520 + rnd_.next() * 200; c.seed = static_cast<uint32_t>(rnd_.next() * 4294967295.0);
  post(std::move(c));
}
void Mixer::pull(const Space& sp) { Cmd c; c.op = Cmd::Op::Pull; c.a = sp.gain; c.b = sp.pan; c.c = 0.95 + rnd_.next() * 0.1; c.seed = static_cast<uint32_t>(rnd_.next() * 4294967295.0); post(std::move(c)); }

// ---------- 音频线程 ----------
void Mixer::apply(Cmd& c) {
  const double t = static_cast<double>(frame_) / sr_;
  switch (c.op) {
    case Cmd::Op::Voice: {
      Voice& v = c.voice;
      if (v.start < 0) v.start = frame_ + (-1 - v.start);
      if (static_cast<double>(v.start - frame_) > 10 * sr_) break;   // 声卡还没开时排的，时刻是乱的：扔掉，不能占着位子
      if (voices_.size() < 96) voices_.push_back(v);
      break;
    }
    case Cmd::Op::Paddle: if (static_cast<double>(c.frame - frame_) < 10 * sr_) water_.add(c.paddle, std::max(frame_, c.frame)); break;
    case Cmd::Op::Hush: voices_.erase(std::remove_if(voices_.begin(), voices_.end(), [this](const Voice& v) { return v.drum && v.start > frame_ + static_cast<int64_t>(0.005 * sr_); }), voices_.end()); break;
    case Cmd::Op::Tone: tones_.push_back({frame_, 0, static_cast<int>(0.05 * sr_), 1320, mix::TICK}); break;
    case Cmd::Op::MotorNew: {
      auto m = std::unique_ptr<Motor>(new Motor{c.id, EngineSynth(sr_, c.seed), {}, {}, {}, {}, {}});
      if (c.sputter) {                                   // 咳两三下就停
        m->id = 0; m->dead = true; m->wet = 0.12; m->dieAt = t + 0.9;
        m->rpm.v = c.c; m->rpm.segs = {{t + 0.15, 260, 0.15}}; m->load.v = 0.7; m->miss.v = 0.35;
        m->gain.segs = {{t, 0.7 * c.a, 0.01}, {t + 0.3, 0, 0.12}};
      } else {                                           // 着车：先轰一下再落到怠速
        m->rpm.v = 320; m->rpm.segs = {{t + 0.02, 2600, 0.05}, {t + 0.3, 1150, 0.12}};
        m->load.v = 0.9; m->load.segs = {{t + 0.3, 0.25, 0.1}}; m->miss.v = 0.02; m->gain.v = c.a; m->hold = t + 0.5;
      }
      m->pan.v = c.b;
      motors_.push_back(std::move(m));
      break;
    }
    case Cmd::Op::MotorSet:
      for (auto& m : motors_) if (m->id == c.id && !m->dead && t >= m->hold) {
        m->rpm.segs = {{t, c.a, 0.08}}; m->load.segs = {{t, c.b, 0.06}}; m->gain.segs = {{t, c.c, 0.1}}; m->pan.segs = {{t, c.d, 0.1}};
      }
      break;
    case Cmd::Op::MotorStop:                             // 熄火：转速掉下去，突突两下没了
      for (auto& m : motors_) if (m->id == c.id && !m->dead) {
        m->dead = true; m->dieAt = t + 1.4;
        m->rpm.segs = {{t, 380, 0.18}}; m->miss.segs = {{t + 0.25, 0.6, 0.1}}; m->gain.segs = {{t + 0.35, 0, 0.12}};
      }
      break;
    case Cmd::Op::Pull: {                                // 绳子刷地抽出来（带通噪声往上扫）+ 棘轮咔咔声
      Rng r(c.seed);
      Sweep s; const int n = static_cast<int>(sr_ * 0.32);
      s.d.assign(static_cast<size_t>(n), 0.f);
      double tc = 0.004, gap = 0.028;
      while (tc < 0.26) {
        const int i0 = static_cast<int>(tc * sr_);
        for (int j = 0; j < 90 && i0 + j < n; j++) s.d[static_cast<size_t>(i0 + j)] += static_cast<float>((r.next() * 2 - 1) * std::exp(-j / 18.0) * 0.9);
        tc += gap; gap = std::max(0.007, gap * 0.8);
      }
      for (int i = 0; i < n; i++) { const double u = static_cast<double>(i) / n, e = std::sin(kPi * std::min(1.0, u * 1.4)); s.d[static_cast<size_t>(i)] += static_cast<float>((r.next() * 2 - 1) * 0.35 * e * e); }
      s.gain = 0.55 * c.a; s.pan = c.b; s.rate = c.c;
      sweeps_.push_back(std::move(s));
      break;
    }
  }
}

// 左右声像，同 Web Audio 的 StereoPannerNode（等功率）
void Mixer::pan2(double pan, bool stereo, double l, double r, double& ol, double& orr) {
  const double p = clampd(pan, -1, 1);
  if (!stereo) { const double x = (p + 1) / 2 * kPi / 2; ol = l * std::cos(x); orr = l * std::sin(x); return; }
  if (p <= 0) { const double x = (p + 1) * kPi / 2; ol = l + r * std::cos(x); orr = r * std::sin(x); }
  else { const double x = p * kPi / 2; ol = l * std::cos(x); orr = r + l * std::sin(x); }
}

bool Mixer::finished(const Voice& v) const { return !v.loop && v.pos >= v.end; }

void Mixer::renderVoice(Voice& v, int64_t f0, int n) {
  if (v.start >= f0 + n) return;
  const Buf& b = *v.buf;
  const float* const d = b.d.data();
  const auto s = [&](int64_t i, int c) -> double {
    if (v.loop) i = (i + b.frames) % b.frames;
    return i < 0 || i >= b.frames ? 0.0 : static_cast<double>(d[i * b.ch + (b.ch > 1 ? c : 0)]);
  };
  double cl, sl, cr, sr2;                                 // 声像系数先算好：out = 矩阵 × in
  pan2(v.pan, b.ch > 1, 1, 0, cl, sl); pan2(v.pan, b.ch > 1, 0, 1, cr, sr2);
  for (int i = static_cast<int>(std::max<int64_t>(0, v.start - f0)); i < n && v.pos < v.end; i++) {
    const int64_t k = static_cast<int64_t>(v.pos); const double u = v.pos - static_cast<double>(k);
    double x[2] = {0, 0};
    for (int c = 0; c < b.ch; c++) {                      // 三次插值
      const double p0 = s(k - 1, c), p1 = s(k, c), p2 = s(k + 1, c), p3 = s(k + 2, c);
      double y = p1 + 0.5 * u * (p2 - p0 + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (3 * (p1 - p2) + p3 - p0)));
      if (v.eq) y = v.air.run(c, v.body.run(c, y));
      x[c] = y;
    }
    if (v.rise < 1) v.rise = std::min(1.0, v.rise + v.up);
    const double g = v.gain * v.rise * (v.fade > 0 ? clampd((v.end - v.pos) / v.fade, 0, 1) : 1);
    const double L = (x[0] * cl + x[1] * cr) * g, R = (x[0] * sl + x[1] * sr2) * g;
    const size_t o = static_cast<size_t>(i);
    dry_[0][o] += static_cast<float>(L); dry_[1][o] += static_cast<float>(R);
    wet_[0][o] += static_cast<float>(L * v.wet); wet_[1][o] += static_cast<float>(R * v.wet);
    v.pos += v.rate * (1 + v.bend); v.bend *= v.bendK;
    if (v.loop && v.pos >= v.end) v.pos -= v.end;
  }
}

void Mixer::renderMotors(int n) {
  const double t = static_cast<double>(frame_) / sr_, dt = n / sr_;
  for (auto& m : motors_) {
    m->rpm.step(t, dt); m->load.step(t, dt); m->miss.step(t, dt); m->gain.step(t, dt); m->pan.step(t, dt);
    m->syn.rpm = m->rpm.v; m->syn.load = m->load.v; m->syn.miss = m->miss.v; m->syn.gain = t >= m->dieAt ? 0 : m->gain.v;
    m->syn.render(tmp_[0].data(), n);
    double l, r; pan2(m->pan.v, false, 1, 0, l, r);
    for (size_t i = 0; i < static_cast<size_t>(n); i++) {
      const double x = tmp_[0][i];
      dry_[0][i] += static_cast<float>(x * l); dry_[1][i] += static_cast<float>(x * r);
      wet_[0][i] += static_cast<float>(x * l * m->wet); wet_[1][i] += static_cast<float>(x * r * m->wet);
    }
  }
  motors_.erase(std::remove_if(motors_.begin(), motors_.end(), [t](const std::unique_ptr<Motor>& m) { return m->dead && t > m->dieAt && m->syn.level() < 1e-4; }), motors_.end());
}

void Mixer::renderSweeps(int n) {
  for (Sweep& s : sweeps_) {
    double l, r; pan2(s.pan, false, 1, 0, l, r);
    for (size_t i = 0; i < static_cast<size_t>(n); i++) {
      const double p = static_cast<double>(s.at) * s.rate; const size_t k = static_cast<size_t>(p);
      if (k + 1 >= s.d.size()) { s.at = static_cast<size_t>(-1) / 4; break; }
      const double u = p - static_cast<double>(k), x = s.d[k] * (1 - u) + s.d[k + 1] * u, t = static_cast<double>(s.at) / sr_;
      const double f = 500 * std::pow(2600.0 / 500, std::min(1.0, t / 0.2)), w = kTau * f / sr_, al = std::sin(w) / 2.2, a0 = 1 + al;
      const double y = (al * x - al * s.x2 + 2 * std::cos(w) * s.y1 - (1 - al) * s.y2) / a0;
      s.x2 = s.x1; s.x1 = x; s.y2 = s.y1; s.y1 = y; s.at++;
      const double o = y * s.gain;
      dry_[0][i] += static_cast<float>(o * l); dry_[1][i] += static_cast<float>(o * r);
      wet_[0][i] += static_cast<float>(o * l * 0.06); wet_[1][i] += static_cast<float>(o * r * 0.06);
    }
  }
  sweeps_.erase(std::remove_if(sweeps_.begin(), sweeps_.end(), [](const Sweep& s) { return static_cast<double>(s.at) * s.rate + 1 >= static_cast<double>(s.d.size()); }), sweeps_.end());
}

// 总线：压缩（同浏览器那只的设置：−8 dB 起、4:1、软拐点 6 dB，补偿增益也一样）+ 限幅
void Mixer::master(float* out, int n) {
  static constexpr double TH = -8, KNEE = 6, RATIO = 4;
  const auto curve = [](double db) {                      // 输入 dB → 输出 dB
    if (db < TH) return db;
    if (db < TH + KNEE) { const double x = db - TH; return db + (1 / RATIO - 1) * x * x / (2 * KNEE); }
    return TH + KNEE + (1 / RATIO - 1) * KNEE / 2 + (db - TH - KNEE) / RATIO;
  };
  static const double makeup = std::pow(10, -curve(0) * 0.6 / 20) * mix::DRIVE, floor = std::pow(10, TH / 20);
  const double want = mute_.load() ? 0 : 0.9, up = 1 - std::exp(-1 / (0.004 * sr_)), dn = 1 - std::exp(-1 / (0.25 * sr_));
  for (size_t i = 0; i < static_cast<size_t>(n); i++) {
    masterGain_ += (want - masterGain_) * 0.002; if (std::fabs(want - masterGain_) < 1e-6) masterGain_ = want;
    const double l = dry_[0][i] * masterGain_, r = dry_[1][i] * masterGain_, pk = std::max(std::fabs(l), std::fabs(r));
    const double db = pk > floor ? 20 * std::log10(pk) : TH, red = curve(db) - db;   // ≤ 0
    env_ += (red - env_) * (red < env_ ? up : dn); if (env_ > -1e-5) env_ = 0;       // 到头就归零，不拖着越来越小的非规格化数
    const double g = env_ < 0 ? std::pow(10, env_ / 20) * makeup : makeup;
    float &ql = look_[0][lookAt_], &qr = look_[1][lookAt_];
    double a = ql * g, b = qr * g;
    ql = static_cast<float>(l); qr = static_cast<float>(r); lookAt_ = (lookAt_ + 1) % look_[0].size();
    lim_.run(a, b);
    out[2 * i] = static_cast<float>(a); out[2 * i + 1] = static_cast<float>(b);
  }
}

void Mixer::render(float* out, int frames, double now) {
  clock_.onBlock(now, static_cast<double>(frame_) / sr_);
  if (mx_.try_lock()) { taken_.swap(posted_); mx_.unlock(); }   // 抢不到锁就下一块再说，音频线程不等
  for (Cmd& c : taken_) apply(c);
  taken_.clear();
  if (frame_ == 0) {                                            // 湖面的水声一直轻轻铺着（60 秒的无缝循环）
    const Buf& b = clips_[static_cast<int>(Clip::Lake)];
    if (b.frames) { Voice v; v.buf = &b; v.loop = true; v.start = 0; v.pos = b.frames * 0.2; v.end = b.frames; v.rate = b.rate / sr_; v.gain = lakeGain_.load(); v.wet = 0; v.up = 1 / sr_; voices_.push_back(v); }
  }
  for (int done = 0; done < frames;) {
    const int n = std::min(mix::BLOCK, frames - done);
    for (int c = 0; c < 2; c++) { std::fill(dry_[c].begin(), dry_[c].end(), 0.f); std::fill(wet_[c].begin(), wet_[c].end(), 0.f); }
    // 桨声：整体再送 0.3 进回响
    water_.render(dry_[0].data(), dry_[1].data(), frame_, n);
    for (int c = 0; c < 2; c++) for (size_t i = 0; i < static_cast<size_t>(n); i++) wet_[c][i] = dry_[c][i] * 0.3f;
    for (Voice& v : voices_) {
      if (v.loop) { v.gain += (lakeGain_.load() - v.gain) * 0.05; renderVoice(v, frame_, n); }
      else renderVoice(v, frame_, n);
    }
    voices_.erase(std::remove_if(voices_.begin(), voices_.end(), [this](const Voice& v) { return finished(v); }), voices_.end());
    for (Tone& t : tones_) for (int i = 0; i < n && t.n < t.len; i++, t.n++) {
      const double s = t.n / sr_, e = s < 0.005 ? std::pow(t.vol / 1e-4, s / 0.005) * 1e-4 : t.vol * std::pow(1e-4 / t.vol, (s - 0.005) / 0.045);
      const float y = static_cast<float>((std::fmod(s * t.f, 1) < 0.5 ? 1 : -1) * e * 0.7);
      dry_[0][static_cast<size_t>(i)] += y; dry_[1][static_cast<size_t>(i)] += y;
    }
    tones_.erase(std::remove_if(tones_.begin(), tones_.end(), [](const Tone& t) { return t.n >= t.len; }), tones_.end());
    renderMotors(n); renderSweeps(n);
    for (int c = 0; c < 2; c++) for (std::vector<float>* b : {&dry_[c], &wet_[c]}) for (float& x : *b) if (!(std::fabs(x) < 64)) x = 0;   // 坏数进了压缩器、回响就出不来了
    for (int c = 0; c < 2; c++) {
      std::fill(tmp_[c].begin(), tmp_[c].end(), 0.f);
      verb_[c].process(wet_[c].data(), tmp_[c].data(), n);
      for (size_t i = 0; i < static_cast<size_t>(n); i++) dry_[c][i] += tmp_[c][i] * 0.35f;
    }
    master(out + 2 * done, n);
    frame_ += n; done += n;
  }
}

} // namespace jmc
