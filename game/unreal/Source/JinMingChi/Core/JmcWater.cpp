#include "JmcWater.h"
#include "JmcStage.h"
#include <cmath>
#include <cstring>

namespace jmc {
namespace lake {
static constexpr double G = 9.81;
static constexpr int N = WaterField::NX * WaterField::NZ;
static size_t at(int i, int j) { return static_cast<size_t>(j * WaterField::NX + i); }
} // namespace lake
using namespace lake;

WaterField::WaterField() {
  const size_t n = static_cast<size_t>(N);
  for (std::vector<float>* v : {&h_, &p_, &pr_, &foam_, &foam2_, &re_, &im_, &tr_, &ti_, &sr_, &si_, &w_, &k_, &edge_}) v->assign(n, 0.f);
  out_.assign(n, Texel{0, 0, 0, 0});
  for (int j = 0; j < NZ; j++) for (int i = 0; i < NX; i++) {
    const int a = i < NX / 2 ? i : i - NX, b = j < NZ / 2 ? j : j - NZ;
    const double k = std::hypot(kTau * a / (NX * CELL), kTau * b / (NZ * CELL));
    k_[at(i, j)] = static_cast<float>(k); w_[at(i, j)] = static_cast<float>(std::sqrt(G * k));
    // 靠边收波：两岸 2 米、上下游 9 米，浪走到这里就慢慢没了（网格首尾相接，不收的话会从对面冒出来）
    const double ez = std::min(j + 0.5, NZ - j - 0.5) * CELL / 2.0, ex = std::min(i + 0.5, NX - i - 0.5) * CELL / 9.0;
    const double dz = clampd(1 - ez, 0, 1), dx = clampd(1 - ex, 0, 1);
    edge_[at(i, j)] = static_cast<float>(9 * dz * dz + 3.5 * dx * dx);
  }
}

// 对每一列同时做长 n 的 FFT（一行里 stride 个并排的数一起算，编译器能用上 SIMD）。Stockham，不用重排
void WaterField::columns(std::vector<float>& re, std::vector<float>& im, int n, int stride, bool inverse, std::vector<float>& sr, std::vector<float>& si) {
  float *ar = re.data(), *ai = im.data(), *br = sr.data(), *bi = si.data();
  const size_t row = static_cast<size_t>(stride);
  int s = 1;
  for (int m = n; m > 1; m /= 2, s *= 2) {
    const int half = m / 2;
    for (int p = 0; p < half; p++) {
      const double a = (inverse ? kTau : -kTau) * p / m;
      const float wr = static_cast<float>(std::cos(a)), wi = static_cast<float>(std::sin(a));
      for (int q = 0; q < s; q++) {
        const float *xr = ar + static_cast<size_t>(q + s * p) * row, *xi = ai + static_cast<size_t>(q + s * p) * row;
        const float *yr = ar + static_cast<size_t>(q + s * (p + half)) * row, *yi = ai + static_cast<size_t>(q + s * (p + half)) * row;
        float *ur = br + static_cast<size_t>(q + s * 2 * p) * row, *ui = bi + static_cast<size_t>(q + s * 2 * p) * row;
        float *vr = ur + static_cast<size_t>(s) * row, *vi = ui + static_cast<size_t>(s) * row;
        for (size_t c = 0; c < row; c++) {
          const float dr = xr[c] - yr[c], di = xi[c] - yi[c];
          ur[c] = xr[c] + yr[c]; ui[c] = xi[c] + yi[c];
          vr[c] = dr * wr - di * wi; vi[c] = dr * wi + di * wr;
        }
      }
    }
    std::swap(ar, br); std::swap(ai, bi);
  }
  if (ar != re.data()) { std::memcpy(re.data(), ar, re.size() * sizeof(float)); std::memcpy(im.data(), ai, im.size() * sizeof(float)); }
}
static void flip(const std::vector<float>& a, std::vector<float>& b, int nx, int nz) {      // 转置，分块走省缓存
  for (int j0 = 0; j0 < nz; j0 += 16) for (int i0 = 0; i0 < nx; i0 += 16)
    for (int j = j0; j < j0 + 16; j++) for (int i = i0; i < i0 + 16; i++) b[static_cast<size_t>(i * nz + j)] = a[static_cast<size_t>(j * nx + i)];
}
void WaterField::fft(bool inverse) {
  columns(re_, im_, NZ, NX, inverse, sr_, si_);
  flip(re_, tr_, NX, NZ); flip(im_, ti_, NX, NZ);
  columns(tr_, ti_, NX, NZ, inverse, sr_, si_);
  flip(tr_, re_, NZ, NX); flip(ti_, im_, NZ, NX);
}

void WaterField::push(double x, double z, double rx, double rz, double yaw, double depth, double dt) {
  const double c = std::cos(yaw), s = std::sin(yaw), r = std::max(rx, rz) * 1.6, cx = (x - x0_) / CELL, cz = (z - Z0) / CELL;
  const int i0 = std::max(0, static_cast<int>(cx - r / CELL)), i1 = std::min(NX - 1, static_cast<int>(cx + r / CELL) + 1), j0 = std::max(0, static_cast<int>(cz - r / CELL)), j1 = std::min(NZ - 1, static_cast<int>(cz + r / CELL) + 1);
  for (int j = j0; j <= j1; j++) for (int i = i0; i <= i1; i++) {
    const double dx = (i + 0.5 - cx) * CELL, dz = (j + 0.5 - cz) * CELL, u = (dx * c - dz * s) / rx, v = (dx * s + dz * c) / rz, q = u * u + v * v;
    if (q < 2.56) pr_[at(i, j)] += static_cast<float>(G * depth * dt * std::exp(-2.2 * q * q));
  }
}
void WaterField::splash(double x, double z, double r, double depth) { push(x, z, r, r, 0, depth, 1 / std::sqrt(G / r)); }
void WaterField::foam(double x, double z, double r, double amount) {
  const double cx = (x - x0_) / CELL, cz = (z - Z0) / CELL, R = r * 1.8 / CELL;
  for (int j = std::max(0, static_cast<int>(cz - R)); j <= std::min(NZ - 1, static_cast<int>(cz + R) + 1); j++) for (int i = std::max(0, static_cast<int>(cx - R)); i <= std::min(NX - 1, static_cast<int>(cx + R) + 1); i++) {
    const double q = (std::pow(i + 0.5 - cx, 2) + std::pow(j + 0.5 - cz, 2)) * CELL * CELL / (r * r);
    float& f = foam_[at(i, j)]; f += static_cast<float>(amount * std::exp(-2 * q)) * (1 - std::min(1.f, f));
  }
}

void WaterField::scrollTo(double centerX) {
  const int d = static_cast<int>(std::floor((centerX - (x0_ + NX * CELL / 2)) / CELL + 0.5));
  if (std::abs(d) < 8) return;                                        // 攒够八格再挪
  x0_ += d * CELL;
  for (std::vector<float>* v : {&h_, &p_, &foam_}) for (int j = 0; j < NZ; j++) {
    float* r = v->data() + at(0, j);
    if (std::abs(d) >= NX) std::memset(r, 0, NX * sizeof(float));
    else if (d > 0) { std::memmove(r, r + d, static_cast<size_t>(NX - d) * sizeof(float)); std::memset(r + NX - d, 0, static_cast<size_t>(d) * sizeof(float)); }
    else { std::memmove(r - d, r, static_cast<size_t>(NX + d) * sizeof(float)); std::memset(r, 0, static_cast<size_t>(-d) * sizeof(float)); }
  }
}

void WaterField::step(double dt) {
  if (dt <= 0) return;
  const size_t n = static_cast<size_t>(N); const float fdt = static_cast<float>(dt), inv = 1.f / static_cast<float>(N);
  for (size_t i = 0; i < n; i++) { const float e = 1 / (1 + edge_[i] * fdt); re_[i] = h_[i] * e; im_[i] = (p_[i] - pr_[i]) * e; pr_[i] = 0; }
  fft(false);
  // Z = H + iΦ（两个实数场塞进一次复数变换）。先拆开，各波数按 h' = kφ、φ' = −gh 精确转过 ω·dt，再合回去
  std::vector<float>&a = sr_, &b = si_;
  for (int j = 0; j < NZ; j++) for (int i = 0; i < NX; i++) {
    const size_t q = at(i, j), m = at((NX - i) % NX, (NZ - j) % NZ);
    const float hr = 0.5f * (re_[q] + re_[m]), hi = 0.5f * (im_[q] - im_[m]), pr = 0.5f * (im_[q] + im_[m]), pi = -0.5f * (re_[q] - re_[m]);
    const float w = w_[q], k = k_[q], c = std::cos(w * fdt), s = w > 0 ? std::sin(w * fdt) : 0, r = w > 0 ? k / w : 0, g = k > 0 ? w / k : 0;
    const float damp = std::exp(-(0.035f + 0.012f * k * k) * fdt);      // 粘性、碎波：短的先没
    const float hr2 = (hr * c + pr * s * r) * damp, hi2 = (hi * c + pi * s * r) * damp, pr2 = (pr * c - hr * s * g) * damp, pi2 = (pi * c - hi * s * g) * damp;
    const bool dc = q == 0;                                             // 平均水位不动
    a[q] = dc ? 0 : hr2 - pi2; b[q] = dc ? 0 : hi2 + pr2;
  }
  re_.swap(a); im_.swap(b);
  fft(true);
  for (size_t i = 0; i < n; i++) { h_[i] = re_[i] * inv; p_[i] = im_[i] * inv; }
  // 白沫：慢慢散开、消掉；浪太陡的地方自己起白
  const float keep = std::exp(-fdt * 0.30f), mix = std::min(0.2f, fdt * 0.9f), ic = static_cast<float>(0.5 / CELL);
  for (int j = 0; j < NZ; j++) for (int i = 0; i < NX; i++) {
    const size_t q = at(i, j), l = at(std::max(0, i - 1), j), r = at(std::min(NX - 1, i + 1), j), u = at(i, std::max(0, j - 1)), d = at(i, std::min(NZ - 1, j + 1));
    const float dx = (h_[r] - h_[l]) * ic, dz = (h_[d] - h_[u]) * ic, steep = dx * dx + dz * dz;
    float f = foam_[q] + mix * 0.25f * (foam_[l] + foam_[r] + foam_[u] + foam_[d] - 4 * foam_[q]);
    f = f * keep - 0.02f * fdt; if (steep > 0.07f) f += (steep - 0.07f) * 5 * fdt;
    foam2_[q] = f < 0 ? 0 : f > 1.2f ? 1.2f : f;
    out_[q] = {h_[q], dx, dz, std::min(1.f, foam2_[q])};
  }
  foam_.swap(foam2_);
}

double WaterField::height(double x, double z) const {
  const double fx = (x - x0_) / CELL - 0.5, fz = (z - Z0) / CELL - 0.5; const int i = static_cast<int>(std::floor(fx)), j = static_cast<int>(std::floor(fz));
  if (i < 0 || j < 0 || i >= NX - 1 || j >= NZ - 1) return 0;
  const double u = fx - i, v = fz - j;
  return lerpd(lerpd(static_cast<double>(h_[at(i, j)]), static_cast<double>(h_[at(i + 1, j)]), u), lerpd(static_cast<double>(h_[at(i, j + 1)]), static_cast<double>(h_[at(i + 1, j + 1)]), u), v);
}

double WaterField::energy() const {                                     // ½(g h² + φ·|k|φ)：动能那半在频域里算
  WaterField w(*this);
  double pe = 0, ke = 0;
  for (size_t i = 0; i < static_cast<size_t>(N); i++) { pe += static_cast<double>(h_[i]) * static_cast<double>(h_[i]); w.re_[i] = p_[i]; w.im_[i] = 0; }
  w.fft(false);
  for (size_t i = 0; i < static_cast<size_t>(N); i++) ke += static_cast<double>(k_[i]) * (std::pow(static_cast<double>(w.re_[i]), 2) + std::pow(static_cast<double>(w.im_[i]), 2));
  return 0.5 * (G * pe + ke / N) / N;
}

// ---------- 船、桨 → 水 ----------
void WaterField::update(const Stage& s, double dt) {
  if (dt <= 0) return;
  double cx = 0; for (int i = 0; i < s.boats(); i++) cx += s.boat(i).x; cx /= std::max(1, s.boats());
  scrollTo(cx - 14);                                                    // 船后多留一些：尾迹在后面
  t_ += dt;
  for (int b = 0; b < s.boats(); b++) {
    const Boat& B = s.boat(b);
    const double c = std::cos(B.yaw), sn = std::sin(B.yaw), v = std::fabs(B.v), dir = B.v < 0 ? -1 : 1;
    const auto P = [&](double along, double side) { return V3{B.x + along * c + side * sn, 0, B.z - along * sn + side * c}; };
    // 船身按排水的样子压着水：两头窄、中间宽。停着时水面只是微微陷一点，走起来就拖出尾迹
    for (int i = 0; i < 9; i++) { const double a = -4.8 + 1.2 * i, w = 0.62 * std::sqrt(std::max(0.05, 1 - std::pow(a / 6, 2))); const V3 q = P(a, 0); push(q.x, q.z, 0.95, w, B.yaw, 0.11 * w / 0.62, dt); }
    if (v > 0.6) {
      const double k = clampd((v - 0.6) / 5, 0, 1.6);
      const V3 bow = P(5.4 * dir, 0); foam(bow.x, bow.z, 0.3, 1.1 * k * dt);
      for (const int side : {-1, 1}) { const V3 q = P(3.6 * dir, 0.62 * side), r = P(-5.6 * dir, 0.25 * side); foam(q.x, q.z, 0.24, 1.1 * k * dt); foam(r.x, r.z, 0.4, 2.6 * k * dt); }
      // 尾迹：船尾正后面一条搅碎的水，两边各一条慢慢张开的白线（船侧的浪在那里碎掉），越往后越淡
      const V3 mid = P(-6.4 * dir, 0.22 * std::sin(t_ * 5.1 + b * 2)); foam(mid.x, mid.z, 0.34, 2.4 * k * dt);
      for (int i = 0; i < 6; i++) for (const int side : {-1, 1}) { const double d = 0.8 + 1.7 * i + 0.8 * std::sin(t_ * 3.7 + 2.1 * i + side), w = 0.42 + 0.17 * d; const V3 q = P((-5.6 - d) * dir, side * w); foam(q.x, q.z, 0.2, 0.75 * k * std::exp(-d / 6) * dt); }
    }
    for (int i = 0; i < cfg::SEATS; i++) {                              // 桨叶在水里的那一段：往后推水，身后一个窝、一串白沫
      const Rower& R = B.rowers[i]; Blade& L = blades_[(b * cfg::SEATS + i) & 15];
      const double u = (s.time() - R.inT) / (R.outT - R.inT); L.in = R.show && u > 0 && u < 1;
      if (!L.in) continue;
      const V3 q = B.local(R.in + (R.out - R.in) * u); const double f = std::sin(kPi * u) * R.power;
      push(q.x - 0.18 * c, q.z + 0.18 * sn, 0.24, 0.2, B.yaw, 0.32 * f, dt); foam(q.x, q.z, 0.2, 3.2 * f * dt);
    }
    if (B.engineOn && v > 0.2) { const V3 q = P(-6.3, 0.5); push(q.x, q.z, 0.4, 0.4, 0, 0.06 * std::min(2.0, v / 6), dt); foam(q.x, q.z, 0.45, 5 * std::min(1.0, v / 6) * dt); }
  }
  step(dt);
}

HullCut hullCut(const Boat& b) {
  const V3 f = b.rot.rotate({1, 0, 0}), r = b.rot.rotate({0, 0, 1});
  return {b.pos.x, b.pos.z, std::atan2(-f.z, f.x), b.pos.y, f.y / std::hypot(f.x, f.z), r.y / std::hypot(r.x, r.z)};
}

} // namespace jmc
