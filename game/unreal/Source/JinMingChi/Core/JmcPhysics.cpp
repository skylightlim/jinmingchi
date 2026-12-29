#include "JmcPhysics.h"

namespace jmc {
namespace phy {

static constexpr double G = 9.81;
static constexpr double M = 800;                                // 船 + 六个人（kg）
static constexpr V3 INERTIA{140, 8150, 8100};                   // 绕 x 横摇、绕 y 转向、绕 z 纵摇
static constexpr double COM = 0.25;                             // 重心在船身原点上方（米）
static constexpr double BUOY[4][2] = {{4.2, 0}, {-4.2, 0}, {0, 0.55}, {0, -0.55}};   // 浮力点（船身坐标 x, z），和重心一样高
static constexpr double WN = 4.4, ZETA = 0.25;                  // 浮沉的固有角频率、阻尼比
static constexpr double WAVES[3][3] = {{0.011, 1.15, 0.3}, {0.014, 1.6, 2.1}, {0.007, 2.1, 4.0}};   // 振幅（米）、角频率、方向
static constexpr double ROCK = 0.006;                           // 人在船上动，船轻轻横摇（弧度）
static constexpr double C1 = 0.25, C2 = 0.06;                   // 往前的阻力（每 kg）：c1·v + c2·v|v|
static constexpr double LAT = 3, YAWD = 3;                      // 横着走、转向的阻尼（龙骨）
static constexpr double LANE = 0.8, YAWK = 4;                   // 舵手：回水道中线、摆正船头
static constexpr double MOOR_K = 0.8, MOOR_D = 1.2;             // 候场拴在起点：弹簧、阻尼
static constexpr double TC = 1.6, TS = 2.0;                     // 追比分：位置差几秒补上；比分速度的平滑时间
static constexpr double BIAS = 0.4;                             // 船瞄着比分后面这么多米：冲线先后和比分一致
static constexpr double HOLD = 0.9;                             // 压桨停船多出来的阻力（每秒）
static constexpr double JMIN = 0.08;                            // 每拍全队至少给的速度（m/s）
static constexpr double ROLL = 0.012;                           // 单边划桨带出的一点横摇（力臂，米）
static constexpr double TRACK_P = 2.5, TRACK_Y = 3;             // 开马达回起点：跟路线位置、船头的增益
static constexpr double H = 1.0 / 90;                           // 积分步长上限（秒）
static constexpr int SUB = 4;                                   // 每步里位置再分四小步（同 Rapier 的 TGS）
static constexpr double KB = M * WN * WN / 4, CB = 2 * ZETA * M * WN / 4, D0 = M * G / (KB * 4);
static constexpr double KR = KB * (0.55 * 0.55) * 2;            // 横摇的回正刚度

static constexpr double LANTERN_M = 2, LANTERN_LD = 0.9, LANTERN_AD = 1.5, LANTERN_MU = 0.3, LANTERN_E = 0.15;

static double drag(double v) { return C1 * v + C2 * v * std::fabs(v); }
static void wave(double x, double z, double t, double& h, double& dh) {
  h = dh = 0;
  for (const auto& w : WAVES) {
    const double ph = w[1] * w[1] / G * (x * std::cos(w[2]) + z * std::sin(w[2])) - w[1] * t;
    h += w[0] * std::sin(ph); dh -= w[0] * w[1] * std::cos(ph);
  }
}
static void heading(const Quat& q, double& ux, double& uz) {
  const V3 h = q.rotate({1, 0, 0});
  double l = std::hypot(h.x, h.z);
  if (l < 1e-9) l = 1;
  ux = h.x / l; uz = h.z / l;
}
static Quat spin(const Quat& q, const V3& w, double h) {
  const double a = w.len();
  return a < 1e-12 ? q : (Quat::axis(w * (1 / a), a * h) * q).norm();
}

} // namespace phy

double waveHeight(double x, double z, double t) { double h, dh; phy::wave(x, z, t, h, dh); return h; }

BoatPhysics::BoatPhysics(const std::vector<V3>& starts) {
  for (size_t i = 0; i < starts.size(); i++) {
    Boat b;
    b.com = starts[i] + V3{0, phy::COM, 0}; b.y0 = starts[i].y; b.xs = starts[i].x; b.rock = static_cast<double>(i) * 2.1;
    boats_.push_back(b);
  }
  // 吃水线轮廓：x −6..6，半宽 0.66·sin(πu)^0.55（和水面里藏船身那块一样）
  for (int s = 0; s < 2; s++) for (int i = 0; i <= 12; i++) {
    const double u = (s ? 12 - i : i) / 12.0, w = 0.66 * std::pow(std::max(0.03, std::sin(kPi * u)), 0.55);
    hull_.push_back(-6 + 12 * u); hull_.push_back(s ? w : -w);
  }
}

void BoatPhysics::drive(int i, double a, double b, const V3& p, double share, double pow) {
  boats_[static_cast<size_t>(i)].drives.push_back({a, std::max(b, a + 0.12), p, share, pow, 0, false});
}
void BoatPhysics::place(int i, double x, double z, double yaw) {
  Boat& b = boats_[static_cast<size_t>(i)];
  b.q = Quat::yaw(yaw); b.com = V3{x, b.y0, z} + b.q.rotate({0, phy::COM, 0});
  b.v = b.w = V3{}; b.drives.clear(); b.xs = x; b.vs = 0;
}
BoatPose BoatPhysics::read(int i) const {
  const Boat& b = boats_[static_cast<size_t>(i)];
  double ux, uz; phy::heading(b.q, ux, uz);
  return {b.com - b.q.rotate({0, phy::COM, 0}), b.q, std::atan2(-uz, ux), b.v.x * ux + b.v.z * uz};
}

void BoatPhysics::step(double t, double dt, const std::vector<BoatCtl>& ctl) {
  if (!(dt > 0)) return;
  for (size_t i = 0; i < boats_.size() && i < ctl.size(); i++) {
    Boat& b = boats_[i]; const BoatCtl& c = ctl[i];
    if (c.mode == BoatMode::Race) {
      if (!b.started || b.mode != BoatMode::Race) { b.xs = c.xs; b.vs = 0; }
      b.vs += (c.xs - b.xs - b.vs * dt) / phy::TS; b.xs = c.xs;   // 比分往前走的速度（平滑）
    } else b.drives.clear();                                       // 不比赛时桨不推船
    b.mode = c.mode; b.c = c; b.started = true;
  }
  const int n = std::max(1, static_cast<int>(std::ceil(dt / phy::H - 1e-6)));
  const double h = dt / n, hs = h / phy::SUB;
  for (int s = 0; s < n; s++) {
    const double tau = t - dt + h * s;
    for (Boat& b : boats_) {
      V3 F, T; forces(b, tau, h, t, F, T);
      const V3 lin = F * (1 / phy::M) + V3{0, -phy::G, 0}, tl = b.q.conj().rotate(T);
      const V3 ang = b.q.rotate({tl.x / phy::INERTIA.x, tl.y / phy::INERTIA.y, tl.z / phy::INERTIA.z});
      for (int k = 0; k < phy::SUB; k++) { b.v += lin * hs; b.w += ang * hs; b.com += b.v * hs; b.q = phy::spin(b.q, b.w, hs); }
    }
    if (!floats_.empty()) stepFloaters(h);
  }
  for (Boat& b : boats_) b.drives.erase(std::remove_if(b.drives.begin(), b.drives.end(), [t](const Drive& d) { return d.b <= t; }), b.drives.end());
}

void BoatPhysics::forces(Boat& b, double tau, double h, double tEnd, V3& F, V3& T) {
  using namespace phy;
  const BoatCtl& c = b.c;
  double ux, uz; heading(b.q, ux, uz);
  const V3 org = b.com - b.q.rotate({0, COM, 0});
  const double sx = -uz, sz = ux, yaw = std::atan2(-uz, ux), vf = b.v.x * ux + b.v.z * uz, vl = b.v.x * sx + b.v.z * sz, tm = tau + h / 2;
  // 浮力：每个点吃水越深托得越多，按这个点相对水面的升降速度加阻尼
  for (const auto& bp : BUOY) {
    const V3 r = b.q.rotate({bp[0], 0, bp[1]}), P = b.com + r;
    double hw, dhw; wave(P.x, P.z, tm, hw, dhw);
    const double vy = b.v.y + b.w.z * r.x - b.w.x * r.z, f = KB * (b.y0 + COM + hw - P.y + D0) - CB * (vy - dhw);
    if (f > 0) { F.y += f; T.x -= r.z * f; T.z += r.x * f; }
  }
  double tr = KR * ROCK * std::sin(0.9 * tm + b.rock);   // 绕船身纵轴的横摇力矩
  if (c.mode == BoatMode::Path) {
    // 开马达回起点：水平方向顺着路线（速度跟上，偏了往回拉），浮沉、俯仰、横摇仍是物理
    const PathPoint& p = c.path; const double lag = tEnd - (tau + h);
    b.v.x = p.vx + TRACK_P * (p.x - p.vx * lag - org.x); b.v.z = p.vz + TRACK_P * (p.z - p.vz * lag - org.z);
    b.w.y = p.wy + TRACK_Y * wrapAngle(p.yaw - p.wy * lag - yaw);
  } else {
    const double dr = drag(vf);
    F.x -= M * (dr * ux + LAT * vl * sx); F.z -= M * (dr * uz + LAT * vl * sz);
    T.y -= INERTIA.y * (YAWD * b.w.y + YAWK * wrapAngle(yaw));   // 舵手摆正船头
    F.z -= M * LANE * (org.z - c.lane);                          // 守在水道中线
    if (c.mode == BoatMode::Moor) F.x -= M * (MOOR_K * (org.x - c.x0) + MOOR_D * b.v.x);
    if (c.hold) { F.x -= M * HOLD * vf * ux; F.z -= M * HOLD * vf * uz; }
    if (c.mode == BoatMode::Race) for (Drive& d : b.drives) {
      if (tm < d.a || tm >= d.b) continue;
      const double len = d.b - d.a;
      if (!d.set) { d.set = true; d.J = std::max(JMIN, std::max(0.0, b.vs + (b.xs - BIAS - org.x) / TC) - vf + drag(vf) * len) * d.share * d.pow; }
      const double f = M * d.J * kPi / (2 * len) * std::sin(kPi * (tm - d.a) / len), fx = f * ux, fz = f * uz;
      const V3 r = b.q.rotate({d.p.x, d.p.y - COM, d.p.z});
      F.x += fx; F.z += fz; T.x += r.y * fz; T.y += r.z * fx - r.x * fz; T.z -= r.y * fx;   // 推力在桨叶上：船头微抬、单边推时船头偏
      tr -= (d.p.z > 0 ? 1 : d.p.z < 0 ? -1 : 0) * f * ROLL;                                // 划桨那一侧的人把身子挂在桨上
    }
  }
  T.x += ux * tr; T.z += uz * tr;
}

// ---------- 莲花灯 ----------
void BoatPhysics::addFloaters(const std::vector<FloaterInit>& items, double radius, double bankNear, double bankFar) {
  radius_ = radius; bankA_ = std::min(bankNear, bankFar); bankB_ = std::max(bankNear, bankFar);
  for (const FloaterInit& it : items) floats_.push_back({it.x, it.z, it.rot, 0, 0, it.spin, it});
}
void BoatPhysics::wrapFloaters(double x0, double x1) { for (Floater& f : floats_) if (f.x > x1) f.x -= x1 - x0; }

void BoatPhysics::stepFloaters(double h) {
  using namespace phy;
  const double r = radius_, invM = 1 / LANTERN_M, invI = 1 / (0.5 * LANTERN_M * r * r), kl = 1 / (1 + h * LANTERN_LD), ka = 1 / (1 + h * LANTERN_AD);
  for (Floater& f : floats_) {
    const double dz = f.z < f.it.zlo ? f.it.zlo - f.z : f.z > f.it.zhi ? f.it.zhi - f.z : 0;
    f.vx = (f.vx + h * 0.9 * f.it.sp) * kl;                                             // 水流：阻尼 0.9/s 下稳在 sp
    f.vz = (f.vz + h * (0.12 * dz - (dz != 0 ? 0.4 * f.vz : 0))) * kl;                    // 被推出自己那片水的往回漂（很软的弹簧）
    f.w *= ka;
  }
  struct Contact { size_t i, j; double nx, nz, depth, bx, bz, vn0, jn, jt; };            // n 指向 i；(bx, bz) 是对方在接触点的速度（船、岸）；j = NONE 表示对方推不动
  static constexpr size_t NONE = static_cast<size_t>(-1);
  std::vector<Contact> cs;
  const size_t n = floats_.size();
  for (size_t i = 0; i < n; i++) {
    const Floater& f = floats_[i];
    if (f.z - r < bankA_) cs.push_back({i, NONE, 0, 1, bankA_ + r - f.z, 0, 0, 0, 0, 0});
    if (f.z + r > bankB_) cs.push_back({i, NONE, 0, -1, f.z + r - bankB_, 0, 0, 0, 0, 0});
    for (size_t j = i + 1; j < n; j++) {
      const double dx = f.x - floats_[j].x, dz = f.z - floats_[j].z, d2 = dx * dx + dz * dz;
      if (d2 >= 4 * r * r) continue;
      const double d = std::sqrt(d2);
      if (d > 1e-6) cs.push_back({i, j, dx / d, dz / d, 2 * r - d, 0, 0, 0, 0, 0});
    }
    for (const Boat& b : boats_) {
      if (std::fabs(f.x - b.com.x) > 7 || std::fabs(f.z - b.com.z) > 7) continue;
      double ux, uz; heading(b.q, ux, uz);
      const double px = f.x - b.com.x, pz = f.z - b.com.z, lx = px * ux + pz * uz, lz = -px * uz + pz * ux;   // 船身坐标
      // 圆心到轮廓最近的一点；圆心在轮廓里面时往最近的边推出去
      double best = 1e9, cx = 0, cz = 0, ex = 0, ez = 0; bool inside = true;
      const size_t m = hull_.size() / 2;
      for (size_t k = 0; k < m; k++) {
        const double ax = hull_[2 * k], az = hull_[2 * k + 1], qx = hull_[2 * ((k + 1) % m)] - ax, qz = hull_[2 * ((k + 1) % m) + 1] - az;
        const double u = clampd(((lx - ax) * qx + (lz - az) * qz) / (qx * qx + qz * qz), 0, 1), gx = ax + qx * u, gz = az + qz * u, d = std::hypot(lx - gx, lz - gz);
        if (qx * (lz - az) - qz * (lx - ax) < 0) inside = false;
        if (d < best) { best = d; cx = gx; cz = gz; ex = qz; ez = -qx; }
      }
      if (!inside && best >= r) continue;
      double nx, nz;
      if (!inside && best > 1e-6) { nx = (lx - cx) / best; nz = (lz - cz) / best; }
      else { const double l = std::hypot(ex, ez); nx = ex / l; nz = ez / l; }
      const double wx = cx * ux - cz * uz, wz = cx * uz + cz * ux;                       // 接触点（相对船的重心，世界方向）
      cs.push_back({i, NONE, nx * ux - nz * uz, nx * uz + nz * ux, inside ? r + best : r - best, b.v.x + b.w.y * wz, b.v.z - b.w.y * wx, 0, 0, 0});
    }
  }
  // 相对速度（接触点上，i 相对对方）
  const auto rel = [&](const Contact& c, double& vn, double& vt) {
    const Floater& a = floats_[c.i];
    double vx = a.vx - r * a.w * c.nz, vz = a.vz + r * a.w * c.nx;                        // 接触点 = 圆心 − n·r，绕竖轴的角速度 w
    if (c.j != NONE) { const Floater& b = floats_[c.j]; vx -= b.vx + r * b.w * c.nz; vz -= b.vz - r * b.w * c.nx; }
    else { vx -= c.bx; vz -= c.bz; }
    vn = vx * c.nx + vz * c.nz; vt = -vx * c.nz + vz * c.nx;
  };
  const auto push = [&](const Contact& c, double jn, double jt) {
    const double jx = jn * c.nx - jt * c.nz, jz = jn * c.nz + jt * c.nx;
    Floater& a = floats_[c.i];
    a.vx += jx * invM; a.vz += jz * invM; a.w += jt * r * invI;
    if (c.j != NONE) { Floater& b = floats_[c.j]; b.vx -= jx * invM; b.vz -= jz * invM; b.w += jt * r * invI; }
  };
  for (Contact& c : cs) { double vt; rel(c, c.vn0, vt); }
  for (int it = 0; it < 6; it++) for (Contact& c : cs) {
    const double k = c.j != NONE ? 2 : 1, want = c.vn0 < -0.3 ? -LANTERN_E * c.vn0 : 0;
    double vn, vt; rel(c, vn, vt);
    const double jn = std::max(0.0, c.jn + (want - vn) / (k * invM)), dn = jn - c.jn;
    c.jn = jn; push(c, dn, 0);
    rel(c, vn, vt);
    const double jt = clampd(c.jt - vt / (k * (invM + r * r * invI)), -LANTERN_MU * c.jn, LANTERN_MU * c.jn), dt = jt - c.jt;
    c.jt = jt; push(c, 0, dt);
  }
  for (Floater& f : floats_) { f.x += f.vx * h; f.z += f.vz * h; f.yaw = wrapAngle(f.yaw + f.w * h); }
  for (const Contact& c : cs) {                                                          // 还叠着的挪开
    const double fix = std::max(0.0, c.depth - 0.002) * (c.j != NONE ? 0.3 : 0.6);
    floats_[c.i].x += c.nx * fix; floats_[c.i].z += c.nz * fix;
    if (c.j != NONE) { floats_[c.j].x -= c.nx * fix; floats_[c.j].z -= c.nz * fix; }
  }
  for (Floater& f : floats_) f.z = clampd(f.z, bankA_ + r, bankB_ - r);
}

} // namespace jmc
