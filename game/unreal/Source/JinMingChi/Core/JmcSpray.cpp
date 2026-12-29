#include "JmcSpray.h"
#include <algorithm>
#include <cmath>

namespace jmc {
namespace spray {
static constexpr double G = 9.81;
static float lin(unsigned c) { const double x = c / 255.0; return static_cast<float>(x <= 0.04045 ? x / 12.92 : std::pow((x + 0.055) / 1.055, 2.4)); }
struct Tint { float r, g, b; };
static Tint tint(unsigned hex) { return {lin((hex >> 16) & 255), lin((hex >> 8) & 255), lin(hex & 255)}; }
static Tint shellTint(int k, int team) { return tint(k == 0 ? teamInfo(team).light : k == 1 ? 0xffd27a : 0xfff4dc); }
// 水珠的终速（米每秒）：半径毫米级的雨滴实测大约 9√(d/5mm)，再大也就 9 出头
static double terminal(double d) { return std::min(9.2, 9 * std::sqrt(d / 0.005)); }
} // namespace spray
using namespace spray;

V3 Spray::ball() { for (;;) { const V3 v{s1(), s1(), s1()}; const double q = v.dot(v); if (q < 1 && q > 1e-4) return v * (1 / std::sqrt(q)); } }

Mote* Spray::add(Mote::Kind k, const V3& p, const V3& v, double life, double size) {
  if (motes_.size() >= MAX) return nullptr;
  Mote m; m.kind = k; m.pos = p; m.vel = v; m.life = static_cast<float>(life); m.size = m.size0 = static_cast<float>(size);
  motes_.push_back(m);
  return &motes_.back();
}

// 桨叶入水：往外、往后上方炸开一圈；出水：桨面甩出一片往后飞的水帘
void Spray::blade(const Event& e, const Stage& s) {
  const Boat& b = s.boat(e.team);
  const bool out = e.amount < 0.5; const double side = e.seat % 2 ? -1 : 1, k = clampd(e.amount, 0, 1.6) * (e.big ? 1.5 : 1);
  const auto turn = [&](const V3& v) { return b.rot.rotate(v); };
  // 水不是一粒粒乱飞的：先甩出十几根“水指”，每根再断成一串水珠——同一根里方向差不多，跑得快的小、慢的大
  const int n = static_cast<int>((out ? 210 : 190) * k + 0.5), fingers = out ? 13 : 15; V3 way[15], root[15];
  for (int j = 0; j < fingers; j++) {
    const double q = u();
    way[j] = out ? V3{-1.2 - 2.6 * q, 0.8 + 2.4 * u() * (1 - 0.4 * q), side * (0.1 + 0.8 * u())} : V3{-0.6 + 1.1 * s1(), 1.1 + 2.7 * q * q, side * (0.25 + 1.3 * u())};
    root[j] = V3{0.30 * s1() * (out ? 1 : 0.5), 0.02, 0.11 * s1()};
  }
  for (int i = 0; i < n; i++) {
    const int j = i % fingers; const double q = std::sqrt(u()), loose = i % 4 == 0 ? 0.55 : 0.13;       // 每四粒有一粒是散的
    const double d = 0.0052 * std::exp(0.5 * rnd_.gauss()) * (1.45 - 0.75 * q);
    const V3 v = turn(way[j] * (0.35 + 0.75 * q) + V3{loose * rnd_.gauss(), 0.7 * loose * rnd_.gauss(), loose * rnd_.gauss()}) * (0.75 + 0.35 * k) + V3{b.v * 0.35, 0, 0};
    const V3 p = e.pos + turn(root[j] + V3{0.02 * s1(), 0.03 * u(), 0.02 * s1()});
    if (Mote* m = add(Mote::Kind::Drop, p, v, 2.5, clampd(d, 0.0015, 0.016))) m->alpha0 = m->alpha = 1;
  }
  for (int i = 0; i < static_cast<int>(5 * k + 0.5); i++) {   // 碎成雾的那一点水：贴着水面、一闪就没。又大又久的话，隔远了看就是一团白烟
    if (Mote* m = add(Mote::Kind::Mist, e.pos + turn({0.28 * s1(), 0.03, 0.14 * s1()}), turn({-0.8 * u(), 0.5 + 0.7 * u(), side * 0.5 * u()}), 0.22 + 0.25 * u(), 0.07 + 0.08 * u())) { m->alpha0 = m->alpha = 0.10f; m->grow = 2.6f; m->drag = 1.6f; m->grav = 0.5f; }
  }
}

void Spray::burst(const V3& p, int color, int team) {
  const Tint c = shellTint(color, team);
  for (int i = 0; i < 150; i++) {                         // 均匀铺满球面（黄金角），每颗的速度稍微错开：炸开是个圆圆的球
    const double y = 1 - 2 * (i + 0.5) / 150, r = std::sqrt(1 - y * y), a = i * 2.39996323; const V3 d = (V3{r * std::cos(a), y, r * std::sin(a)} + ball() * 0.06).norm();
    if (Mote* m = add(Mote::Kind::Spark, p + d * 0.15, d * (15 + 2.4 * u()), 1.5 + 0.7 * u(), 0.055)) { m->drag = 1.75f; m->grav = 0.42f; m->trail = 0.16f; m->r = 26 * c.r + 2; m->g = 26 * c.g + 2; m->b = 26 * c.b + 2; }
  }
  for (int i = 0; i < 30; i++) if (Mote* m = add(Mote::Kind::Smoke, p + ball() * (2 * u()), ball() * 1.4 + V3{0.5, 0.2, 0}, 3 + 2 * u(), 1.6)) { m->r = m->g = m->b = 0.3f; m->alpha0 = m->alpha = 0.05f; m->grow = 0.5f; m->drag = 0.8f; m->grav = -0.01f; }
  late_.push_back({p + V3{0, -2.2, 0}, 1.15});
  flash_.push_back({p, c.r, c.g, c.b, 0});
}

void Spray::flash(const V3& p) {                          // 0.11 秒的一个白点（泛光会替它长出光芒），照亮身边的人；八十坎德拉，再亮（试过 260）一闪整排树都白了
  if (Mote* m = add(Mote::Kind::Spark, p, {}, 0.11, 0.07)) { m->grav = 0; m->drag = 0; m->trail = 0; m->r = m->g = 30; m->b = 33; }
  flash_.push_back({p, 1, 1, 1.08f, 0, 80, 0.012f, 0.035f, 0.13f});
}

void Spray::update(const Stage& s, const std::vector<Event>& ev, const std::vector<Emitter>* steam, WaterField* water, double dt) {
  dt = clampd(dt, 0, 0.05);
  for (const Event& e : ev) switch (e.kind) {
    case Event::Kind::Splash: blade(e, s); break;
    case Event::Kind::Firework: shells_.push_back({{e.pos.x + 0.5 * s1(), 0.3, e.pos.z}, e.pos, 0, e.k, e.team, false}); break;
    case Event::Kind::Puff: {
      const V3 p = s.boat(e.team).local({-5.0, 1.05, 0.62});
      for (int i = 0; i < static_cast<int>(e.amount * 1.6); i++) if (Mote* m = add(Mote::Kind::Smoke, p + V3{0.06 * s1(), 0.05 * u(), 0.06 * s1()}, {0.35 * s1(), 0.5 + 0.5 * u(), 0.35 * s1()}, 1.8 + 1.2 * u(), 0.14)) { m->r = m->g = m->b = 0.1f; m->alpha0 = m->alpha = 0.22f; m->grow = 2.0f; m->drag = 1.1f; m->grav = -0.03f; }
      break;
    }
    case Event::Kind::Dunk: {
      const V3 p = s.boat(e.team).local({-6.0, 0, 0.62});
      for (int i = 0; i < 90; i++) add(Mote::Kind::Drop, {p.x + 0.1 * s1(), 0.05, p.z + 0.1 * s1()}, {1.1 * s1(), 0.9 + 1.7 * u(), 1.1 * s1()}, 2, clampd(0.004 * std::exp(0.6 * rnd_.gauss()), 0.0015, 0.016));
      if (water) water->splash(p.x, p.z, 0.4, 0.3);
      break;
    }
    default: break;
  }
  const auto rate = [&](double perSec) { const double n = perSec * dt; return static_cast<int>(n) + (u() < n - std::floor(n) ? 1 : 0); };
  for (int i = 0; i < s.boats(); i++) {                    // 船头劈开的水、马达翻起的浪花和烟
    const Boat& b = s.boat(i); const double v = std::fabs(b.v);
    if (v > 2) for (int k = rate(55 * clampd((v - 2) / 4, 0, 2)); k > 0; k--) {
      const double q = u() < 0.5 ? -1 : 1; const V3 p = b.local({(b.v < 0 ? -5.3 : 5.3) - 1.3 * u(), 0, q * 0.3}); add(Mote::Kind::Drop, {p.x, 0.06, p.z}, b.rot.rotate({b.v * (0.3 + 0.3 * u()), 0.4 + 0.24 * v * u(), q * (0.5 + 0.28 * v * u())}), 2, clampd(0.003 * std::exp(0.6 * rnd_.gauss()), 0.0015, 0.012));
    }
    for (int j = 0; j < cfg::SEATS; j++) {                  // 桨出水以后还在滴水：先是一串，往前收桨的时候越滴越少
      const Rower& R = b.rowers[j]; const double q = (s.time() - R.outT) / 0.75; if (!R.show || q < 0.06 || q > 1) continue;
      for (int k = rate(70 * std::pow(1 - q, 1.6)); k > 0; k--) { const double on = 0.35 * u(); const V3 p = b.local(R.out + (R.in - R.out) * (0.85 * q) + V3{0.06 * s1(), 0.10 + 0.42 * std::sin(kPi * std::min(1.0, 0.15 + 0.8 * q)) + on * 0.5, -on * (j % 2 ? -1 : 1)}); add(Mote::Kind::Drop, p, {b.v + 0.12 * s1(), -0.1 * u(), 0.12 * s1()}, 1.5, clampd(0.0042 * std::exp(0.35 * rnd_.gauss()), 0.002, 0.009)); }
    }
    if (b.engineOn) {
      const V3 h = b.local({-6.05, 0, 0.62}), ex = b.local({-5.0, 1.0, 0.62});
      for (int k = rate(160 * clampd(v / 10, 0.1, 1.6)); k > 0; k--) add(Mote::Kind::Drop, {h.x + 0.1 * s1(), 0.04, h.z + 0.1 * s1()}, b.rot.rotate({-(0.8 + v * 0.3 * u()), 0.4 + v * 0.26 * u(), 0.5 * s1() * (1 + v * 0.08)}), 2, clampd(0.004 * std::exp(0.6 * rnd_.gauss()), 0.0015, 0.016));
      for (int k = rate(9 + v); k > 0; k--) if (Mote* m = add(Mote::Kind::Smoke, ex, {-0.3 * s1(), 0.45, 0.2 * s1()}, 1.4, 0.09)) { m->r = m->g = m->b = 0.12f; m->alpha0 = m->alpha = 0.1f; m->grow = 2.5f; m->drag = 1; m->grav = -0.03f; }
    }
  }
  if (steam) for (const Emitter& e : *steam) for (int k = rate(e.smoke ? 7 : 11); k > 0; k--)
    if (Mote* m = add(Mote::Kind::Smoke, e.pos + V3{0.14 * s1(), 0, 0.14 * s1()}, {0.1 + 0.08 * s1(), 0.45 + 0.25 * u(), 0.06 * s1()}, 1.8 + 1.4 * u(), 0.16)) { m->r = m->g = m->b = e.smoke ? 0.25f : 0.8f; m->alpha0 = m->alpha = e.smoke ? 0.07f : 0.1f; m->grow = 1.1f; m->drag = 0.4f; m->grav = -0.02f; }

  for (Shell& f : shells_) {                               // 火流星：匀减速升到顶，正好停在炸开的地方
    f.t += dt; const double q = clampd(f.t / RISE, 0, 1), k = 1 - (1 - q) * (1 - q); const V3 p{lerpd(f.from.x, f.to.x, k), lerpd(f.from.y, f.to.y, k), f.to.z}; const V3 v{0, (f.to.y - f.from.y) * 2 * (1 - q) / RISE, 0};
    for (int i = rate(170); i > 0; i--) if (Mote* m = add(Mote::Kind::Spark, p + ball() * 0.04, v * 0.1 + ball() * 0.6, 0.25 + 0.3 * u(), 0.03)) { m->r = 16; m->g = 8; m->b = 2.6f; m->trail = 0.05f; m->drag = 2; m->grav = 0.5f; }
    if (f.t >= RISE && !f.gone) { f.gone = true; burst(f.to, f.color, f.team); }
  }
  shells_.erase(std::remove_if(shells_.begin(), shells_.end(), [](const Shell& f) { return f.gone; }), shells_.end());
  for (Late& l : late_) if ((l.t -= dt) <= 0) for (int i = 0; i < 70; i++) if (Mote* m = add(Mote::Kind::Spark, l.pos + ball() * (6.2 + 1.8 * u()), ball() * 1.2, 0.35 + 0.6 * u(), 0.05)) { m->r = 30; m->g = 28; m->b = 24; m->trail = 0.02f; m->twinkle = 1; m->grav = 0.2f; m->drag = 1; }
  late_.erase(std::remove_if(late_.begin(), late_.end(), [](const Late& l) { return l.t <= 0; }), late_.end());

  size_t w = 0;
  for (size_t i = 0; i < motes_.size(); i++) {
    Mote m = motes_[i]; const float h = static_cast<float>(dt); m.age += h;
    if (m.age >= m.life) continue;
    if (m.kind == Mote::Kind::Drop) {                      // 平方阻力：a = g·(v/vt)²，隐式一步，多大的步长都稳
      const double vt = terminal(static_cast<double>(m.size)), v = m.vel.len(); m.vel = m.vel * (1 / (1 + G * v * dt / (vt * vt))); m.vel.y -= G * dt; m.pos += m.vel * dt;
      const double lake = water ? water->height(m.pos.x, m.pos.z) : 0;
      if (m.pos.y < lake && m.vel.y < 0) { if (water && m.size > 0.009f && u() < 0.35) { water->splash(m.pos.x, m.pos.z, 0.2, 0.012 * static_cast<double>(m.size) / 0.01); water->foam(m.pos.x, m.pos.z, 0.16, 0.05); } continue; }
    } else {
      m.vel = m.vel * std::exp(-static_cast<double>(m.drag) * dt); m.vel.y -= G * static_cast<double>(m.grav) * dt; m.pos += m.vel * dt;
      const float q = m.age / m.life; m.size = m.size0 * (1 + m.grow * m.age);
      if (m.kind == Mote::Kind::Spark) m.alpha = m.twinkle > 0 ? (u() < 0.55 ? 1.f - q * q : 0.1f) : q < 0.45f ? 1.f : std::pow((1 - q) / 0.55f, 1.6f);
      else m.alpha = m.alpha0 * std::min(1.f, q * 8) * std::pow(1 - q, 1.5f);
      if (m.pos.y < 0 && m.kind != Mote::Kind::Smoke) continue;
    }
    motes_[w++] = m;
  }
  motes_.resize(w);

  glares_.clear();
  for (Flash& f : flash_) { f.t += dt; const double u0 = static_cast<double>(f.up), k = f.t < u0 ? f.t / u0 : std::exp(-(f.t - u0) / static_cast<double>(f.fade)); if (f.t < static_cast<double>(f.end)) glares_.push_back({f.pos, f.r, f.g, f.b, static_cast<float>(static_cast<double>(f.power) * k)}); }
  flash_.erase(std::remove_if(flash_.begin(), flash_.end(), [](const Flash& f) { return f.t >= static_cast<double>(f.end); }), flash_.end());
}

} // namespace jmc
