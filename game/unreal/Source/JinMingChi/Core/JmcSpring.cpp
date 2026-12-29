#include "JmcSpring.h"

namespace jmc {

static Quat between(const V3& a, const V3& b) {                        // 把方向 a 转到 b，走最近的路
  const double w = a.dot(b) + 1;
  if (w < 1e-12) return (std::fabs(a.x) > std::fabs(a.z) ? Quat{-a.y, a.x, 0, 0} : Quat{0, -a.z, a.y, 0}).norm();
  const V3 c = a.cross(b); return Quat{c.x, c.y, c.z, w}.norm();
}

void Spring::still(const Place& up) { tail = prev = up.out(at + rest.rotate(child)); was = 0; }

Quat Spring::step(const Place& up, const Ball* balls, int n, double dt) {
  if (dt <= 0) return rest;
  const V3 root = up.out(at), axis = child.norm(); const Quat q0 = up.rot * rest; const double len = child.len() * up.scale;
  if (was <= 0 && tail.len() == 0) still(up);
  if ((tail - root).len() > len + 0.6) still(up);                      // 整个人挪了地方（重新开局）：不甩
  const double k = was > 0 ? dt / was : 1, keep = std::pow(1 - set.drag, dt * 60) * k, push = 60 * dt * dt;
  const auto hold = [&](const V3& p) { return root + (p - root).norm() * len; };
  V3 p = hold(tail + (tail - prev) * keep + q0.rotate(axis) * (set.stiff * push) + V3{0, -set.grav * push, 0});
  for (int i = 0; i < n; i++) { const V3 d = p - balls[i].at; const double l = d.len(), gap = l - set.hit - balls[i].r; if (gap < 0 && l > 1e-9) p = hold(p + d * (-gap / l)); }
  prev = tail; tail = p; was = dt;
  return rest * between(axis, q0.conj().rotate(p - root).norm());
}

} // namespace jmc
