// 引擎无关的小工具：向量、四元数、随机数。
// 坐标和网页版一样：x 沿赛道、y 向上、z 朝观众这一岸，单位米、秒；换成 Unreal 的坐标只在显示那一层做。
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace jmc {

inline constexpr double kPi = 3.14159265358979323846, kTau = 2 * kPi;

inline double clampd(double v, double a, double b) { return std::max(a, std::min(b, v)); }
inline double lerpd(double a, double b, double t) { return a + (b - a) * t; }
inline double smoothstep(double x, double a, double b) {
  if (x <= a) return 0;
  if (x >= b) return 1;
  const double t = (x - a) / (b - a);
  return t * t * (3 - 2 * t);
}
inline double wrapAngle(double a) { return std::atan2(std::sin(a), std::cos(a)); }

struct V3 {
  double x = 0, y = 0, z = 0;
  V3 operator+(const V3& o) const { return {x + o.x, y + o.y, z + o.z}; }
  V3 operator-(const V3& o) const { return {x - o.x, y - o.y, z - o.z}; }
  V3 operator*(double s) const { return {x * s, y * s, z * s}; }
  V3& operator+=(const V3& o) { x += o.x; y += o.y; z += o.z; return *this; }
  double dot(const V3& o) const { return x * o.x + y * o.y + z * o.z; }
  V3 cross(const V3& o) const { return {y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x}; }
  double len() const { return std::sqrt(dot(*this)); }
  V3 norm() const { const double l = len(); return l > 1e-12 ? *this * (1 / l) : V3{}; }
};
inline V3 lerp3(const V3& a, const V3& b, double t) { return a + (b - a) * t; }

struct Quat {
  double x = 0, y = 0, z = 0, w = 1;
  static Quat axis(const V3& n, double a) { const double s = std::sin(a / 2); return {n.x * s, n.y * s, n.z * s, std::cos(a / 2)}; }
  static Quat yaw(double a) { return {0, std::sin(a / 2), 0, std::cos(a / 2)}; }
  Quat operator*(const Quat& b) const {
    return {w * b.x + x * b.w + y * b.z - z * b.y, w * b.y - x * b.z + y * b.w + z * b.x,
            w * b.z + x * b.y - y * b.x + z * b.w, w * b.w - x * b.x - y * b.y - z * b.z};
  }
  Quat conj() const { return {-x, -y, -z, w}; }
  Quat norm() const { const double l = std::sqrt(x * x + y * y + z * z + w * w); return l > 1e-12 ? Quat{x / l, y / l, z / l, w / l} : Quat{}; }
  V3 rotate(const V3& v) const {
    const double tx = 2 * (y * v.z - z * v.y), ty = 2 * (z * v.x - x * v.z), tz = 2 * (x * v.y - y * v.x);
    return {v.x + w * tx + (y * tz - z * ty), v.y + w * ty + (z * tx - x * tz), v.z + w * tz + (x * ty - y * tx)};
  }
};

inline Quat slerp(Quat a, const Quat& b, double t) {   // 走近的那一边
  double c = a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w; if (c < 0) { a = {-a.x, -a.y, -a.z, -a.w}; c = -c; }
  double p = 1 - t, q = t; if (c < 1 - 1e-9) { const double h = std::acos(c), s = std::sin(h); p = std::sin((1 - t) * h) / s; q = std::sin(t * h) / s; }
  return Quat{a.x * p + b.x * q, a.y * p + b.y * q, a.z * p + b.z * q, a.w * p + b.w * q}.norm();
}

// 每次开场都一样的随机数：站位、衣色这些要和网页版摆得一模一样的地方用（线性同余，同 scene3d.js、audience.js 里的 rnd）
struct Lcg {
  double s;
  explicit Lcg(double seed) : s(seed) {}
  double next() { s = std::fmod(s * 16807, 2147483647); return s / 2147483647; }
};

// mulberry32：和网页版 water-synth.js、scene3d.js 里的是同一个，给同样的种子出同样的数
struct Rng {
  uint32_t a = 1;
  explicit Rng(uint32_t seed = 1) : a(seed) {}
  double next() {
    a += 0x6d2b79f5u;
    uint32_t t = (a ^ (a >> 15)) * (1u | a);
    t = (t + (t ^ (t >> 7)) * (61u | t)) ^ t;
    return (t ^ (t >> 14)) / 4294967296.0;
  }
  double range(double lo, double hi) { return lo + (hi - lo) * next(); }
  int below(int n) { return n > 0 ? std::min(n - 1, static_cast<int>(next() * n)) : 0; }
  double gauss() {
    double u = 0, v = 0;
    while (u == 0) u = next();
    while (v == 0) v = next();
    return std::sqrt(-2 * std::log(u)) * std::cos(kTau * v);
  }
};

} // namespace jmc
