#include "JmcStage.h"

namespace jmc {
namespace stage {

static constexpr double STROKE = 0.8;          // 一桨（划桨片段整段）对应的秒数
static constexpr double READY_S = 0.9;         // 一桨做完停在这个进度上，正好是预备的姿势
static constexpr double CATCH_T = 0.04, EXIT_S = 0.43;   // 桨叶入水：一桨开始后约 0.04 秒；出水：片段的 0.43 处（桨尖离水）
static constexpr double PULLS[] = {3.0, 3.55, 4.1}, YANK = 0.2;   // 三下拉绳的起点、猛拉用时（与 blender/figures.py 一致）
static constexpr double MOUNTED = 2.7;         // 装马达的片段里装好的时刻；收回时从这里倒着放回 0
static constexpr double STOW_RATE = 1.3;       // 收回马达时倒放的速度
static constexpr double FW_RISE = 0.9;            // 烟花从水面升到炸开（同 JmcSpray 的 RISE）
static constexpr double TILLER_MAX = 0.45, TURN_R = 4.5;   // 舵柄最大转角（弧度）；掉头半径

// 片段长度（秒），同 models/figures.glb
static constexpr double ROWER_IDLE = 12, ROWER_READY = 2, ROWER_ROW = 1, ROWER_WIN = 1, DRUM_LEN = 2, DRUMMER_IDLE = 12, DRUMMER_WIN = 1, STEER_LEN = 4, MOTOR_LEN = 4.6667, DRIVE_LEN = 1;
// 座位（船身坐标），同 models/boat.glb 的 Seat0..3
static constexpr V3 SEATS[] = {{-3.3, 0.22, 0.2891}, {-1.6, 0.22, -0.3979}, {0.1, 0.22, 0.4298}, {1.8, 0.22, -0.3275}};
static constexpr double DIP[] = {1.10, 0.63}, LIFT[] = {-0.46, 0.68};   // 桨入水、出水那一刻在哪儿碰着水面：从座位往前、往桨那一侧（米）。Tools/motion/check.py 拿桨手的动作核对
static constexpr V3 MOTOR_AT{-5.1, 0.75, 0.75}, HEAD_TIP{7.75, 2.2, 0};
static double easeIO(double t) { return t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t); }
// 鼓手（坐在 (4.25, .28, 0)、面朝船尾）打鼓的片段里，落槌那一刻手腕、槌头在自己坐标里的位置；鼓面的中心和半径。check-stage.mjs 拿 models/ 里的模型核对
struct Arm { V3 wrist, tip; double reach() const { return std::hypot(tip.x - wrist.x, tip.z - wrist.z); } };
static constexpr Arm ARMS[] = {{{0.475290, 0.435490, -0.273155}, {0.920000, 0.321000, -0.070000}}, {{0.475941, 0.435330, 0.273001}, {0.920000, 0.321000, 0.070000}}};
static constexpr double DRUM_X = 3.45, DRUM_R = 0.27, SEAT_X = 4.25;

static double damp(double k, double dt) { return 1 - std::exp(-k * dt); }
static double c01(double v) { return clampd(v, 0, 1); }
// 一桨走到几成 → 片段放到几成：入水、出水的早晚照这个人自己的水花、水声来，身子和水花对得上
static double warp(double s, const Voice& v) {
  constexpr double C0 = CATCH_T / STROKE, E0 = EXIT_S; const double c = C0 + v.catchJ / STROKE, e = E0 + v.exitJ / STROKE;
  return s <= 0 ? 0 : s < c ? s * C0 / c : s < e ? C0 + (s - c) * (E0 - C0) / (e - c) : s < READY_S ? E0 + (s - e) * (READY_S - E0) / (READY_S - e) : READY_S;
}
// 身子在一桨里往前伸（+1，入水）还是往后靠（−1，出水）；预备的姿势是 +1
static double sway(double s) { return s < EXIT_S ? 1 - 2 * smoothstep(s, CATCH_T / STROKE, EXIT_S) : 2 * smoothstep(s, EXIT_S, READY_S) - 1; }
// 四个座位的身架错开，相邻的人一眼就不一样
static constexpr double LEAN[] = {-0.5, 0.9, 0.1, -1}, TWIST[] = {0.5, -0.9, 1, -0.3}, REACH[] = {0.3, -1, 0.9, -0.5};
static void born(Figure& f, int team, int place) { f.die = Rng(static_cast<uint32_t>(0x5eed + team * 101 + place * 7)); f.own.nod = f.die.range(-0.07, 0.07); f.own.look = f.die.range(-0.08, 0.08); f.now.nod = f.own.nod; f.now.look = f.own.look; }

static std::vector<V3> starts(int n) { std::vector<V3> v; for (int i = 0; i < n; i++) v.push_back({course::X0, course::BOAT_Y, course::laneZ(n, i)}); return v; }

} // namespace stage

namespace course {
// from lake/course.py, every 8 m from x = -48 to 192
static constexpr double FAR_Z[] = {0.0, -7.8, -30.4, -50.3, -53.4, -56.9, -55.7, -48.1, -40.4, -37.9, -42.2, -40.4, -38.5, -35.4, -30.9, -30.6, -33.1, -31.8, -30.5, -29.2, -28.0, -26.7, -25.4, -24.2, -22.9, -21.6, -20.9, -20.5, -17.3, -9.5, -3.1};
static constexpr double NEAR_Z[] = {0.0, 18.3, 21.0, 23.3, 25.6, 26.4, 26.0, 25.7, 25.4, 25.0, 24.7, 24.4, 24.0, 23.7, 23.3, 23.0, 22.7, 22.3, 22.0, 21.7, 21.3, 21.0, 20.7, 20.3, 20.2, 20.6, 21.0, 21.8, 23.8, 25.8, 27.7};
static double along(const double* v, int n, double x) { const double q = std::max(0.0, std::min(n - 1.0001, (x + 48) / 8)); const int i = static_cast<int>(q); return v[i] + (v[i + 1] - v[i]) * (q - i); }
double shoreFar(double x) { return along(FAR_Z, static_cast<int>(std::size(FAR_Z)), x); }
double shoreNear(double x) { return along(NEAR_Z, static_cast<int>(std::size(NEAR_Z)), x); }
double laneZ(int boats, int team) { static constexpr double Z3[] = {-10, 10, 0}; return boats == 3 ? Z3[std::max(0, std::min(2, team))] : team ? 5 : -5; }
std::vector<V3> buoys(int boats) {
  std::vector<V3> v;
  const std::vector<double> zs = boats == 3 ? std::vector<double>{-15, -5, 5, 15} : std::vector<double>{-10, 0, 10};
  for (const double z : zs) for (double x = -4; x < POLE_X; x += 8) v.push_back({x, 0, z});      // the first ones beside the sterns: the crews wait in their light
  return v;
}
} // namespace course

double Figure::weight(Act a) const {
  double s = 0;
  for (const double v : w) s += v;
  return s > 0 ? w[static_cast<int>(a)] / s : 0;
}
void Figure::mix(const double (&target)[ACTS], double k, double dt) { for (int i = 0; i < ACTS; i++) w[i] += (target[i] - w[i]) * stage::damp(k, dt); }

void Figure::gaze(double t, double dt, double wide, double often, double side) {
  if (t >= until) {
    const bool off = die.next() < often; const double way = die.next() < 0.5 + 0.3 * side ? 1 : -1;
    to = off ? way * die.range(0.3, 1) : 0; dip = die.range(-0.09, 0.11); until = t + (off ? die.range(0.7, 2.8) : die.range(1.2, 4.5));
  }
  const double k = stage::damp(13, dt); slow[0] += (to * wide - slow[0]) * k; slow[1] += (dip - slow[1]) * k;
  now.look += (own.look + slow[0] - now.look) * k; now.nod += (own.nod + slow[1] - now.nod) * k;
}

ReturnPath::At ReturnPath::at(double s) const {
  const Seg* g = &segs[4];
  for (const Seg& q : segs) if (s <= q.s0 + q.len) { g = &q; break; }
  const double u = clampd(s - g->s0, 0, g->len);
  if (!g->arc) return {g->p[0] + g->p[2] * u, g->p[1] + g->p[3] * u, std::atan2(-g->p[3], g->p[2]), 0};
  const double sg = g->p[3], f = g->p[2] + sg * u / R;
  return {g->p[0] + R * std::cos(f), g->p[1] + R * std::sin(f), std::atan2(-sg * std::cos(f), -sg * std::sin(f)), -sg / R};
}

Stage::Stage(int boats, Mixer* mixer, uint32_t seed) : mixer_(mixer), rnd_(seed), phys_(stage::starts(std::max(2, std::min(3, boats)))) {
  const int n = std::max(2, std::min(3, boats));
  for (int team = 0; team < n; team++) {
    Boat b; b.team = team; b.x = course::X0; b.z = course::laneZ(n, team);
    b.pose = phys_.read(team); b.pos = b.pose.pos; b.rot = b.pose.q;
    for (int i = 0; i < cfg::SEATS; i++) {
      Rower& f = b.rowers[i];
      f.mirror = i % 2 == 1; f.blade = {stage::SEATS[i].x + 0.45, -0.05, f.mirror ? -0.82 : 0.82};
      const auto wet = [&](const double (&p)[2]) { return V3{stage::SEATS[i].x + p[0], -0.05, stage::SEATS[i].z + (f.mirror ? -p[1] : p[1])}; }; f.in = wet(stage::DIP); f.out = wet(stage::LIFT);
      Lcg r(7919.0 * (team * 8 + i + 1));     // 嗓子按船和座位定下来，每次开场都一样
      Voice& v = f.voice;
      v.size = 0.8 + 0.45 * r.next(); v.depth = 0.7 + 0.6 * r.next(); v.bright = 0.75 + 0.55 * r.next(); v.level = 0.85 + 0.25 * r.next();
      v.catchJ = (r.next() - 0.5) * 0.02; v.exitJ = (r.next() - 0.5) * 0.05;
      stage::born(f, team, i); const int k = (i + team * 3) % cfg::SEATS; const auto about = [&f](double x, double most) { return (x + f.die.range(-0.15, 0.15)) * most; };
      f.own.lean = about(stage::LEAN[k], 0.028); f.own.twist = about(stage::TWIST[k], 0.03); f.reach = about(stage::REACH[k], 0.02);
    }
    stage::born(b.drummer, team, cfg::SEATS); stage::born(b.steer, team, cfg::SEATS + 1);
    boats_.push_back(std::move(b));
  }
  // 莲花灯：沿岸漂，泳道外面那一片（三条船时泳道宽，往岸边挪）
  Lcg r(5);
  std::vector<FloaterInit> it;
  for (int i = 0; i < 70; i++) {
    const bool lakeside = r.next() < 0.55;
    const double w = n == 3 ? 18 : 12, q = r.next(), z = lakeside ? lerpd(w, 27, q) : -lerpd(w, 23, q), x = lerpd(course::LOTUS_X0, course::LOTUS_X1, r.next());
    const double ph = r.next() * 6.28, rot = r.next() * 6.28, sp = lerpd(0.08, 0.25, r.next()), spin = lerpd(-0.12, 0.12, r.next());
    it.push_back({x, z, rot, spin, sp, lakeside ? w : -23, lakeside ? 27 : -w});
    lotus_.push_back({x, z, rot, ph});
  }
  phys_.addFloaters(it, 0.5, course::BANK_FAR, course::BANK_NEAR);
}

double Stage::leadX() const { double m = -1e9; for (const Boat& b : boats_) m = std::max(m, b.x); return m; }

bool Stage::busy() const {
  for (const Boat& b : boats_) if (b.ret || std::fabs(b.x - course::X0) > 1.5 || std::fabs(b.z - course::laneZ(boats(), b.team)) > 0.5) return true;
  return false;
}
void Stage::skipReturn() {
  for (Boat& b : boats_) {
    if (!b.ret) continue;
    if (b.engine && mixer_) mixer_->engineStop(b.engine);
    b.engine = 0; b.engineOn = false; b.ret.reset(); b.x = course::X0; b.z = course::laneZ(boats(), b.team); b.yaw = b.spd = 0;
    phys_.place(b.team, b.x, b.z);
  }
}
void Stage::home() {
  skipReturn();
  for (Boat& b : boats_) { b.x = course::X0; b.z = course::laneZ(boats(), b.team); b.yaw = b.spd = b.v = b.surge = 0; phys_.place(b.team, b.x, b.z); }
  drone_.cutNext();
}

// 某个世界坐标的声像：左右按画面位置，远了变小
Space Stage::space(const V3& p) const {
  const CameraView& c = drone_.view(); double x, y; const bool front = c.project(p, 16.0 / 9, x, y);
  return {front ? clampd(x * 0.7, -0.9, 0.9) : 0, clampd(16 / std::max((p - c.pos).len(), 1.0), 0.15, 1)};
}
Space Stage::drumSpace(int team) const {
  const CameraView& c = drone_.view(); double best = 1e9, mine = 1, x = 0, y = 0; bool front = false;
  for (const Boat& b : boats_) {
    const V3 p{b.x + 3.45, 0.7, course::laneZ(boats(), b.team)}; const double d = (p - c.pos).len();
    best = std::min(best, d);
    if (b.team == team) { mine = d; front = c.project(p, 16.0 / 9, x, y); }
  }
  return {front ? clampd(x, -1, 1) * 0.5 : 0, clampd(std::sqrt(best / std::max(0.1, mine)), 0.6, 1)};
}

void Stage::stroke(int team, int seat, Grade grade, double delay) {
  if (team < 0 || team >= boats() || seat < 0 || seat >= cfg::SEATS) return;
  Boat& b = boats_[static_cast<size_t>(team)]; Rower& f = b.rowers[seat]; const Voice& v = f.voice;
  f.next = time_ + std::max(0.0, delay); f.big = grade == Grade::Perfect;
  // 这一桨的力度、乱不乱：准的干净有力，没踩上拍的水花大、声音脏
  const double pw = grade == Grade::Perfect ? 1 : grade == Grade::Good ? 0.86 : 0.66, ms = grade == Grade::Perfect ? 0.12 : grade == Grade::Good ? 0.32 : 0.85;
  f.nextPow = pw * (0.92 + 0.16 * rnd_.next()); f.nextMess = std::min(1.0, ms + 0.15 * rnd_.next());
  if (mixer_ && f.show) {
    const CameraView& c = drone_.view(); const V3 p = b.local(f.blade); const double d = (p - c.pos).len(); double x, y; const bool front = c.project(p, 16.0 / 9, x, y);
    PaddleSound s;
    s.pan = front ? clampd(x, -1, 1) * 0.7 : 0; s.gain = clampd(6 / std::max(d, 1.0), 0.1, 1) * v.level; s.lp = clampd(18000 / (1 + d / 18), 1800, 18000);
    s.size = v.size; s.depth = v.depth; s.bright = v.bright; s.power = f.nextPow; s.mess = f.nextMess;
    mixer_->paddle(f.next + stage::CATCH_T + v.catchJ, s);
    s.exit = true;
    mixer_->paddle(f.next + stage::STROKE * stage::EXIT_S + v.exitJ, s);
  }
  b.surge = std::min(1.5, b.surge + (grade == Grade::Off ? 0.15 : 0.45));
  if (grade == Grade::Perfect || grade == Grade::Off) { Event e{Event::Kind::Grade}; e.team = team; e.seat = seat; e.k = grade == Grade::Perfect; emit(e); }
}
void Stage::sync(int team) { Event e{Event::Kind::Sync}; e.team = team; emit(e); }

// ---------- 每帧 ----------
void Stage::update(const RaceView& st, double t, double dt) {
  time_ = t;
  if (!any_ || st.phase != phase_) onPhase(st);
  const double rv = st.rel + lead_;                    // 只往前走：估计变化不能让鼓手的时间倒退（否则同一下会被算两次）
  relV_ = any_ && rv < relV_ && relV_ - rv < 0.05 ? relV_ : rv;
  any_ = true;
  beats(relV_);
  physics(st, t, dt);
  for (Boat& b : boats_) updBoat(b, st, t, dt);
  phys_.wrapFloaters(course::LOTUS_X0, course::LOTUS_X1);
  for (size_t i = 0; i < lotus_.size(); i++) { const FloaterPose f = phys_.readFloater(static_cast<int>(i)); lotus_[i].x = f.x; lotus_[i].z = f.z; lotus_[i].yaw = f.yaw; }
  const double want = st.phase == Phase::Race ? 0.6 : st.phase == Phase::Result ? 1 : st.phase == Phase::Count ? 0.35 : busy() ? 0.5 : 0.15;
  cheer_ += (want - cheer_) * stage::damp(2, dt);
  if (st.phase == Phase::Result && st.winner >= 0 && t - phaseAt_ < 7 && t > fireT_) {
    fireT_ = t + 0.45 + rnd_.next() * 0.3;
    const Boat& b = boats_[static_cast<size_t>(st.winner)];
    Event e{Event::Kind::Firework}; e.team = st.winner; e.k = rnd_.below(3);
    e.pos.x = b.x + 2 + rnd_.next() * 16; e.pos.y = 9 + rnd_.next() * 5; e.pos.z = course::laneZ(boats(), st.winner) - 8 - rnd_.next() * 12;
    emit(e);
    if (mixer_) {                                          // 升到顶才响，声音再晚到 距离 / 343 秒
      const CameraView& c = drone_.view(); const double d = (e.pos - c.pos).len(); double x = 0, y = 0; const bool front = c.project(e.pos, 16.0 / 9, x, y);
      mixer_->firework({front ? clampd(x, -1, 1) * 0.8 : 0, clampd(18 / std::max(d, 18.0), 0.15, 1)}, stage::FW_RISE + d / 343);
    }
  }
  drone_.update(*this, st, t, dt);
}

void Stage::onPhase(const RaceView& st) {
  const bool first = !any_;
  phase_ = st.phase; phaseAt_ = time_;
  if (st.phase == Phase::Lobby) {
    capTeam_ = -1;
    if (!first && lake) home();
    else if (!first) for (Boat& b : boats_) if (!b.ret && (std::fabs(b.x - course::X0) > 1.5 || std::fabs(b.z - course::laneZ(boats(), b.team)) > 0.5)) startReturn(b, st.winner);
  } else skipReturn();
  if (st.phase == Phase::Result && st.winner >= 0) {
    const Boat& b = boat(st.winner); const V3 at = banner(st.winner).pos; Event e{Event::Kind::Capture}; e.team = st.winner; emit(e); fireT_ = time_ + (lake ? 4.2 : 0.3); if (lake && mixer_) mixer_->chime();
    capRot_ = b.rot.conj(); capFrom_ = capRot_.rotate(at - b.pos) - stage::HEAD_TIP; capT0_ = time_; capTeam_ = st.winner;
  }
}

// 先抬高、往前越过龙嘴，再落下来（直线飞过去的话，龙头已经过了标竿时锦标会穿过龙头）；落点在龙嘴前面，横杆不碰鼻子
BannerPose Stage::banner(int team) const {
  if (team != capTeam_) return {{course::POLE_X, course::BANNER_Y, course::laneZ(boats(), team)}, {}, 1};
  const Boat& b = boat(team); const double p = stage::c01((time_ - capT0_) / 0.8), ux = stage::easeIO(stage::c01(p / 0.4)), u = stage::easeIO(stage::c01((p - 0.3) / 0.7));
  const V3 at{lerpd(capFrom_.x, 0.4, ux), lerpd(capFrom_.y, 0.95, u) + 0.8 * std::sin(kPi * stage::c01(p / 0.6)), lerpd(capFrom_.z, 0, u)};
  return {b.local(stage::HEAD_TIP + at), b.rot * slerp(capRot_, {}, u), lerpd(1, 0.55, u)};
}

// 当前前后两拍（相对开划的秒数），倒数时是 -3、-2、-1
void Stage::beats(double rel) {
  hasPrev_ = hasNext_ = false; beatX_ = -99;
  if (phase_ != Phase::Count && phase_ != Phase::Race) { beatK_ = 0; return; }
  int k;
  if (rel < 0) {
    const double f = std::floor(rel);
    hasPrev_ = f >= -cfg::COUNT; beatPrev_ = f; hasNext_ = true; beatNext_ = f + 1 < 0 ? f + 1 : 0; k = static_cast<int>(f); beatK_ = 0;
  } else {
    if (beatAt(beatK_) > rel) beatK_ = 0;
    while (beatAt(beatK_ + 1) <= rel) beatK_++;
    hasPrev_ = hasNext_ = true; beatPrev_ = beatAt(beatK_); beatNext_ = beatAt(beatK_ + 1); k = beatK_;
  }
  if (hasPrev_) beatX_ = k + stage::c01((rel - beatPrev_) / (beatNext_ - beatPrev_));
  else beatX_ = beatNext_ - 1 + stage::c01(1 - (beatNext_ - rel));     // 第一拍之前：那只槌已在往下落
}

// 先定这一帧每条船怎么走，走完把位置、朝向、速度读回来
void Stage::physics(const RaceView& st, double t, double dt) {
  std::vector<BoatCtl> ctl;
  for (Boat& b : boats_) {
    BoatCtl c; c.lane = course::laneZ(boats(), b.team); c.x0 = course::X0;
    if (b.ret) { b.spd = b.v; advanceReturn(b, t, dt); }    // 回程路线从船此刻的位置、速度起算
    const Return* const R = b.ret.get();
    if (R && R->st == Return::St::Drive) {
      const ReturnPath::At q = R->path.at(R->s), q2 = R->path.at(std::min(R->path.len, R->s + 0.05));
      c.mode = BoatMode::Path; c.path = {q.x, q.z, q.yaw, std::cos(q.yaw) * R->v, -std::sin(q.yaw) * R->v, wrapAngle(q2.yaw - q.yaw) / 0.05 * R->v};
    } else if ((R && R->st == Return::St::Stow) || (!R && (st.phase == Phase::Lobby || st.phase == Phase::Count))) c.mode = BoatMode::Moor;
    else if (!R && st.phase == Phase::Race) { c.mode = BoatMode::Race; c.xs = course::X0 + (course::X1 - course::X0) * stage::c01(st.dist[b.team] / cfg::LEN); }
    else { c.mode = BoatMode::Free; c.hold = st.phase == Phase::Result && st.winner >= 0 && st.winner != b.team; }   // 比完了：赢的滑过终点，输的压桨停船
    ctl.push_back(c);
  }
  phys_.step(t, dt, ctl);
}

void Stage::updBoat(Boat& b, const RaceView& st, double t, double dt) {
  using stage::damp; using stage::c01;
  const double ov = b.v;
  b.pose = phys_.read(b.team);
  b.x = b.pose.pos.x; b.z = b.pose.pos.z; b.yaw = b.pose.yaw; b.v = b.pose.vf;
  b.surge *= std::exp(-dt * 2.5);
  // 开着马达飞快时船头翘起、船身抬高（像快艇），拐弯时往里侧压；划桨时的浮沉、俯仰都是物理算的
  const bool motor = b.ret != nullptr;
  const double fast = motor ? c01(std::fabs(b.v) / 14) : 0, acc = motor ? (b.v - ov) / std::max(dt, 1e-3) : 0;
  b.pitch += (0.05 * fast + clampd(acc * 0.006, -0.01, 0.025) - b.pitch) * damp(2.5, dt); b.lift += (0.06 * fast - b.lift) * damp(2, dt);
  b.roll += ((b.ret ? b.ret->kap : 0) * std::fabs(b.v) * 0.012 - b.roll) * damp(3, dt);
  b.pos = {b.x, b.pose.pos.y + b.lift, b.z}; b.rot = (b.pose.q * Quat::axis({1, 0, 0}, b.roll) * Quat::axis({0, 0, 1}, b.pitch)).norm();

  const bool win = st.phase == Phase::Result && st.winner == b.team;
  int crew = 0;
  for (int i = 0; i < cfg::SEATS; i++) { b.rowers[i].show = st.seats[b.team][i].filled; crew += b.rowers[i].show; }
  for (int i = 0; i < cfg::SEATS; i++) {
    Rower& f = b.rowers[i];
    f.vis += ((f.show ? 1 : 0) - f.vis) * damp(f.show ? 7 : 10, dt);
    f.scale = f.vis < 0.01 ? 0.001 : f.vis * (1 + 0.12 * std::sin(std::min(1.0, f.vis) * kPi));
    // 动作：划桨（两层轮流）/ 预备 / 欢呼 / 歇着
    if (f.next >= 0 && t >= f.next) {
      f.row = 1 - f.row; f.rowT0[f.row] = f.t0 = f.next; f.next = -1;
      f.splashAt = f.t0 + stage::CATCH_T + f.voice.catchJ; f.exitAt = f.t0 + stage::STROKE * stage::EXIT_S + f.voice.exitJ; f.power = f.nextPow; f.mess = f.nextMess; f.inT = f.splashAt; f.outT = f.exitAt;
      const double wild = 0.008 + 0.014 * f.mess; f.off = {f.die.range(-wild, wild), f.die.range(-wild, wild) * 1.2, 0, 0};
      // 桨叶入水到出水这段在桨叶的位置推船（推多大由物理按比分定，这一桨占全队的一份，力度跟着准不准）
      if (f.show && st.phase == Phase::Race) phys_.drive(b.team, f.splashAt, f.exitAt, f.blade, 1.0 / std::max(1, crew), f.power / 0.9);
    }
    const double sc = (t - f.t0) / stage::STROKE; double tgt[ACTS] = {};
    const auto on = [&tgt](Act a) { tgt[static_cast<int>(a)] = 1; };
    if (st.phase == Phase::Race && sc >= 0 && sc < 1.4) on(f.row ? Act::RowB : Act::RowA);
    else if (win) on(Act::Win);
    else if (st.phase == Phase::Count || st.phase == Phase::Race || (st.phase == Phase::Lobby && st.seats[b.team][i].ready && !b.ret)) on(Act::Ready);   // 候场时点了准备的人举桨摆好前伸的架势
    else on(Act::Idle);
    f.mix(tgt, st.phase == Phase::Race ? 16 : 5, dt);
    const auto at = [&f](Act a) -> double& { return f.time[static_cast<int>(a)]; };
    for (int r = 0; r < 2; r++) at(r ? Act::RowB : Act::RowA) = stage::warp((t - f.rowT0[r]) / stage::STROKE, f.voice) * stage::ROWER_ROW;
    // 身架：划桨、预备时才动身子（歇着的时候桨搁在腿上）；头一直是活的，歇着时东张西望，比赛时偶尔瞟一眼旁边那条船
    const double busy = f.weight(Act::RowA) + f.weight(Act::RowB) + f.weight(Act::Ready), s = st.phase == Phase::Race ? stage::warp(sc, f.voice) : stage::READY_S, k = damp(9, dt);
    f.now.lean += (busy * (f.own.lean + f.off.lean + f.reach * stage::sway(s)) - f.now.lean) * damp(22, dt); f.now.twist += (busy * (f.own.twist + f.off.twist) - f.now.twist) * k;
    const double rival = (b.team == 0 ? -1 : 1) * (f.mirror ? -1 : 1); f.gaze(t, dt, lerpd(0.55, 0.34, busy), lerpd(0.65, 0.22, busy), busy > 0.5 && b.team < 2 ? rival : 0);
    at(Act::Ready) = std::fmod(t * 0.5 + i * 0.3, stage::ROWER_READY); at(Act::Idle) = std::fmod(t + i * 4.37 + b.team * 6.1, stage::ROWER_IDLE); at(Act::Win) = std::fmod(t * 1.4 + i * 0.27, stage::ROWER_WIN);
    for (int e = 0; e < 2; e++) {
      double& when = e ? f.exitAt : f.splashAt;
      if (when <= 0 || t < when) continue;
      when = -1;
      if (f.vis <= 0.01) continue;
      Event ev{Event::Kind::Splash}; ev.team = b.team; ev.seat = i; ev.big = f.big; ev.k = e;
      ev.amount = (e ? 0.35 : 1) * f.power * (0.7 + 0.6 * f.mess) * f.voice.bright; ev.pos = b.local(e ? f.out : f.in); ev.pos.y = 0.05;
      emit(ev);
    }
  }
  updDrummer(b, win, t, dt);
  updSteersman(b, t, dt);
}

// 鼓手：两拍一循环，偶数拍左槌（片段 0 处）、奇数拍右槌（一半处）落鼓；每一下的落点照鼓谱横移
void Stage::updDrummer(Boat& b, bool win, double t, double dt) {
  Drummer& d = b.drummer; double tgt[ACTS] = {};
  const bool on = beatX_ > -90; const double x = beatX_;
  tgt[static_cast<int>(on ? Act::Drum : win ? Act::Win : Act::Idle)] = 1;
  d.mix(tgt, 12, dt); d.gaze(t, dt, on ? 0.3 : 0.5, on ? 0.45 : 0.6, 0);      // 鼓手面朝桨手：打着鼓，眼睛在几个人身上转。身子不动，不然槌头落不准
  d.time[static_cast<int>(Act::Drum)] = on ? (std::fmod(std::fmod(x, 2) + 2, 2) / 2) * stage::DRUM_LEN : 0;
  d.time[static_cast<int>(Act::Idle)] = std::fmod(t + b.team, stage::DRUMMER_IDLE); d.time[static_cast<int>(Act::Win)] = std::fmod(t * 1.3, stage::DRUMMER_WIN);
  if (!on) { d.playing = false; d.latL = d.latR = d.aimL = d.aimR = 0; return; }
  for (int par = 0; par < 2; par++) {                    // 这只槌上一下在第 kl 拍；抬槌的时候换到下一下的落点
    const int kl = static_cast<int>(std::floor((x - par) / 2)) * 2 + par;
    const double lat = lerpd(strikeAt(b.team, kl).lat, strikeAt(b.team, kl + 2).lat, smoothstep(x - kl, 1.2, 1.75));
    (par ? d.latR : d.latL) = lat; (par ? d.aimR : d.aimL) = lat / stage::ARMS[par].reach();
  }
  const int now = static_cast<int>(std::floor(x));
  if (!d.playing || now < d.hitK - 1 || now - d.hitK > 2) d.hitK = now;   // 刚开始打或跳了时间：不补以前的
  d.playing = true;
  while (d.hitK < now) {
    const int k = ++d.hitK;
    Event e{Event::Kind::DrumHit}; e.team = b.team; e.k = k; e.strike = strikeAt(b.team, k); e.amount = e.strike.vel * (e.strike.accent ? 1.2 : 1); e.at = k < 0 ? k : beatAt(k);
    emit(e);
    const stage::Arm& m = stage::ARMS[e.strike.left ? 0 : 1]; const V3 p = m.wrist + Quat::yaw(e.strike.lat / m.reach()).rotate(m.tip - m.wrist);   // 从槌头真正落下的地方亮起
    double dx = stage::SEAT_X - p.x - stage::DRUM_X, dz = -p.z; const double r = std::hypot(dx, dz), R = stage::DRUM_R * 0.9; if (r > R) { dx *= R / r; dz *= R / r; }
    d.spots[d.spotN++ % 4] = {dx, dz, e.at, e.amount};
  }
}

// ---------- 回起点（舷外马达）----------
void Stage::startReturn(Boat& b, int winner) {
  const int n = winner == b.team || (winner < 0 && b.team == 0) ? 2 : 3;   // 赢的一船拉两下就着，输的那船要拉三下
  auto R = std::make_unique<Return>();
  R->t0 = time_ + 0.4 + b.team * 0.45; R->pulls = n;
  R->evs.push_back({2.62, 0});
  for (int k = 0; k < n; k++) { R->evs.push_back({stage::PULLS[k], 1}); R->evs.push_back({stage::PULLS[k] + 0.16, k < n - 1 ? 2 : 3}); }
  b.ret = std::move(R);
}
ReturnPath Stage::returnPath(const Boat& b) const {
  // 往外侧掉头，先开过标竿再拐。三条船时中间那条两边都有船：它多开 14 米再用大弯拐到最外边回来，到起点前也用大弯拐回中间
  using namespace course;
  const double zl = laneZ(boats(), b.team), o = zl < 0 ? -1 : 1; const bool mid = zl == 0;
  ReturnPath P; P.R = mid ? 12 : stage::TURN_R;
  const double xs = X0 - 4, xc = mid ? std::min(std::max(b.x, POLE_X + 7.3) + 14, HALL_X - 9.5 - P.R - 1.5) : std::max(b.x, POLE_X + 7.3);
  const double dx = xc - b.x, dz = zl - b.z, l0 = std::max(0.01, std::hypot(dx, dz)), R = P.R;
  P.segs[0] = {false, {b.x, b.z, dx == 0 ? 1 : dx / l0, dz / l0}, l0, 5, 0};
  P.segs[1] = {true, {xc, zl + o * R, -o * kPi / 2, o}, kPi * R, 7.5, 0};
  P.segs[2] = {false, {xc, zl + 2 * o * R, -1, 0}, xc - xs, 17.5, 0};
  P.segs[3] = {true, {xs, zl + o * R, o * kPi / 2, o}, kPi * R, 7.5, 0};
  P.segs[4] = {false, {xs, zl, 1, 0}, X0 - xs, 4, 0};
  for (ReturnPath::Seg& g : P.segs) { g.s0 = P.len; P.len += g.len; }
  return P;
}
void Stage::advanceReturn(Boat& b, double t, double dt) {
  Return& R = *b.ret; const double u = t - R.t0;
  if (R.st == Return::St::Prep) {
    while (R.ev < R.evs.size() && u >= R.evs[R.ev].t) {
      const int k = R.evs[R.ev++].kind; const Space sp = space(b.local(stage::MOTOR_AT));
      if (k == 0) { Event e{Event::Kind::Dunk}; e.team = b.team; emit(e); }
      else if (k == 1) { if (mixer_) mixer_->pull(sp); }
      else {
        Event e{Event::Kind::Puff}; e.team = b.team; e.amount = k == 2 ? 6 : 16; emit(e);
        if (k == 2) { if (mixer_) mixer_->sputter(sp); }
        else { b.engineOn = true; b.engine = mixer_ ? mixer_->engineStart(sp) : 0; }
      }
    }
    if (b.engineOn && u >= stage::PULLS[R.pulls - 1] + stage::YANK + 0.5) { R.st = Return::St::Drive; R.path = returnPath(b); R.s = 0; R.v = b.spd; }
  } else if (R.st == Return::St::Drive) {
    static constexpr double A = 3.5; double vt = 1e9;     // 到下一段弯道前、到终点前都要能刹得住
    for (const ReturnPath::Seg& g : R.path.segs) { const double d = g.s0 - R.s; if (d + g.len < 0) continue; vt = std::min(vt, d <= 0 ? g.cap : std::sqrt(g.cap * g.cap + 2 * A * d)); }
    vt = std::min(vt, std::sqrt(2 * 1.4 * std::max(0.0, R.path.len - R.s)) + 0.15);
    R.v += clampd(vt - R.v, -A * dt, 4.2 * dt); R.s = std::min(R.path.len, R.s + R.v * dt);
    R.kap = R.path.at(R.s).k; b.spd = R.v; R.thr = stage::c01((vt - R.v) / 3 + R.v / 15);
    if (R.s >= R.path.len - 0.02) {
      R.st = Return::St::Stow; R.t1 = t; R.kap = 0; b.spd = 0;
      if (b.engine && mixer_) mixer_->engineStop(b.engine);
      b.engine = 0; b.engineOn = false;
      Event e{Event::Kind::Puff}; e.team = b.team; e.amount = 5; emit(e);
    }
  } else if (t - R.t1 > stage::MOUNTED / stage::STOW_RATE + 0.5) b.ret.reset();
}

void Stage::updSteersman(Boat& b, double t, double dt) {
  Steersman& S = b.steer; const Return* const R = b.ret.get(); double tgt[ACTS] = {};
  S.gaze(t, dt, R && R->st != Return::St::Drive ? 0 : 0.4, 0.4, 0);      // 装马达、拉绳的时候眼睛跟着手，不乱看
  const auto at = [&S](Act a) -> double& { return S.time[static_cast<int>(a)]; };
  at(Act::Steer) = std::fmod(t * 0.24 + b.team * 0.4, 1) * stage::STEER_LEN;
  if (R && R->st == Return::St::Prep) { tgt[static_cast<int>(Act::Motor)] = 1; at(Act::Motor) = clampd(t - R->t0, 0, stage::MOTOR_LEN - 0.01); }
  else if (R && R->st == Return::St::Drive) {
    S.tiller += (clampd(-R->kap * stage::TURN_R * 0.85, -1, 1) * stage::TILLER_MAX + std::sin(t * 1.7 + b.team) * 0.04 - S.tiller) * stage::damp(4, dt);
    tgt[static_cast<int>(Act::Drive)] = 1; at(Act::Drive) = clampd(S.tiller / stage::TILLER_MAX * 0.5 + 0.5, 0, 0.999) * stage::DRIVE_LEN;
  } else if (R) { tgt[static_cast<int>(Act::Motor)] = 1; at(Act::Motor) = clampd(stage::MOUNTED - (t - R->t1) * stage::STOW_RATE, 0, stage::MOUNTED); }
  else tgt[static_cast<int>(Act::Steer)] = 1;
  S.mix(tgt, R ? 7 : 5, dt);
  S.rpm = b.engineOn ? 1150 + 4300 * stage::c01(std::fabs(b.spd) / 15) + 900 * (R ? R->thr : 0) : 0;
  if (b.engineOn) {
    S.propA = std::fmod(S.propA + dt * S.rpm / 60 * kTau * 0.45, kTau);
    if (mixer_ && b.engine) { const Space sp = space(b.local(stage::MOTOR_AT)); mixer_->engineSet(b.engine, S.rpm, 0.25 + 0.6 * (R ? R->thr : 0), 0.55 * sp.gain, sp.pan); }
  }
}

} // namespace jmc
