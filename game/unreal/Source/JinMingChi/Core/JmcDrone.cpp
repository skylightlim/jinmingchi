#include "JmcDrone.h"
#include "JmcBank.h"
#include "JmcStage.h"
#include <cstring>

namespace jmc {
namespace cam {

// 每种场合轮流的机位：名字、秒数、哪条船。2026-12-25 说好的：镜头照样动，可每一场都走同一条路——次序、秒数、拍哪条船全写死，不再看谁上了船、也不再轮流。
// 船 1 是靠镜头这边（+z）的那条，三条船时也是。每个机位都在水这一侧往城那边看，所以远处的人、房子只用摆好朝水的这一面
struct Slot { const char* name; double dur; int team; };
static constexpr Slot RACE[] = {{"wide", 5, 1}, {"drum", 6, 1}, {"chase", 5, 1}, {"crowd", 5, 1}, {"crew", 6, 0}, {"top", 5, 1}, {"head", 5, 1}, {"press", 5, 1}, {"orbit", 6.5, 1}, {"drum", 6, 0}, {"flyover", 5.5, 1}, {"crew", 6, 1}};
static constexpr Slot HARBOR[] = {{"harbor", 14, 1}, {"pass", 9, 1}};
static constexpr Slot TOUR[] = {{"reveal", 9, 1}, {"shore", 10, 1}, {"market", 13, 1}, {"stalls", 11, 1}, {"poles", 9, 1}, {"palace", 11, 1}, {"city", 8, 1}, {"lanes", 10, 1}, {"drum", 7, 0}, {"head", 7, 1}};
// on the lake: the dragons before the bows first, and longer beside the seats, where the crew sits down one by one
static constexpr Slot LAKE_HARBOR[] = {{"harbor", 10, 1}, {"pass", 13, 1}};
static constexpr Slot LAKE_TOUR[] = {{"harbor", 10, 1}, {"reveal", 9, 1}, {"shore", 10, 1}, {"market", 13, 1}, {"stalls", 11, 1}, {"poles", 9, 1}, {"palace", 11, 1}, {"city", 8, 1}, {"lanes", 10, 1}, {"drum", 7, 0}, {"head", 7, 1}};
// 飞进这个机位时弹簧的快慢（越大越快），和光圈（真镜头的景深：特写虚背景，全景都清楚）
struct Look { const char* name; double w, fstop; };
static constexpr double CHEER = 4.4;                       // so long after the finish the camera goes over to the winning crew
static constexpr Look LOOKS[] = {{"start", 1.5, 4}, {"finish", 1.1, 5.6}, {"win", 1.1, 2.8}, {"cheer", 1.1, 2.4}, {"retPrep", 1.4, 2.8}, {"retFollow", 1.8, 4}, {"wide", 1.3, 8}, {"drum", 1.3, 2}, {"crew", 1.3, 2.4}, {"head", 1.5, 2.4},
    {"chase", 1.3, 5.6}, {"top", 1.0, 8}, {"orbit", 1.3, 4}, {"flyover", 1.3, 8}, {"crowd", 1.2, 2.4}, {"press", 1.1, 2.8}, {"harbor", 0.9, 8}, {"pass", 1.0, 5.6}, {"reveal", 0.9, 8}, {"shore", 0.75, 5.6},
    {"market", 0.6, 2.8}, {"stalls", 0.7, 2.8}, {"poles", 0.8, 5.6}, {"palace", 0.75, 8}, {"skyline", 1, 5.6}, {"city", 0.7, 11}, {"lanes", 0.75, 5.6}};
static const Look& lookOf(const std::string& n) { for (const Look& l : LOOKS) if (n == l.name) return l; return LOOKS[0]; }
static constexpr double FINISH_CAM = course::X1 - 27;   // 领先的船身过了这里，镜头去标竿旁等夺标

static double easeIO(double t) { return t < 0.5 ? 2 * t * t : 1 - 2 * (1 - t) * (1 - t); }
static double damp(double k, double dt) { return 1 - std::exp(-k * dt); }
// 临界阻尼弹簧 + 目标速度前馈，按 20 ms 小步积分
static void spring(V3& x, V3& v, const V3& T, const V3& tv, double w, double dt) {
  const int n = std::max(1, static_cast<int>(std::ceil(dt / 0.02)));
  const double h = dt / n;
  for (int i = 0; i < n; i++) { v += ((T - x) * (w * w) + (tv - v) * (2 * w)) * h; x += v * h; }
}
// 船身坐标（不跟着起伏）→ 世界：f 沿船头方向，s 往右舷，y 是离水面的高度
static V3 rel(const Boat& b, double f, double y, double s) { const double hx = std::cos(b.yaw), hz = -std::sin(b.yaw); return {b.x + hx * f - hz * s, y, b.z + hz * f + hx * s}; }

} // namespace cam

V3 CameraView::forward() const { return (look - pos).norm(); }
V3 CameraView::right() const { const V3 r = forward().cross({0, 1, 0}).norm(), u = r.cross(forward()); return r * std::cos(roll) + u * std::sin(roll); }
V3 CameraView::up() const { return right().cross(forward()); }
bool CameraView::project(const V3& p, double aspect, double& x, double& y) const {
  const V3 d = p - pos;
  const double z = d.dot(forward()), th = std::tan(fov * kPi / 360);
  if (z <= 0.01) { x = y = 0; return false; }
  x = d.dot(right()) / (z * th * aspect) + (vx * 2 - 1);
  y = d.dot(up()) / (z * th) - (vy * 2 - 1);
  return true;
}

Drone::Plan Drone::plan(const Stage& s, const RaceView& st, double t) {
  const Boat* F = nullptr;
  for (int i = 0; i < s.boats(); i++) { const Boat& b = s.boat(i); if (b.ret && (!F || (b.ret->pulls == 3 && F->ret->pulls != 3))) F = &b; }   // 跟拉三下才打着的那条（输的，更好笑）
  const bool nearHome = F && (F->ret->st == Return::St::Stow || (F->ret->st == Return::St::Drive && F->ret->path.len - F->ret->s < 14));
  bool crew = false;
  for (int i = 0; i < st.boats; i++) crew = crew || st.humans[i] > 0;
  std::string mode;
  if (!force_.empty()) mode = "force";
  else if (st.phase == Phase::Count) mode = "start";
  else if (st.phase == Phase::Race) mode = s.leadX() > cam::FINISH_CAM ? "finish" : "race";
  else if (st.phase == Phase::Result) mode = "win";
  else if (F && !nearHome) mode = F->ret->st == Return::St::Prep ? "retPrep" : "retFollow";
  else mode = crew ? "harbor" : "tour";
  if (mode != mode_) { mode_ = mode; i_ = -1; next_ = 0; since_ = t; }
  if (mode == "force") return {"force" + force_ + std::to_string(forceTeam_), force_, forceTeam_, 8, 2};
  if (mode == "win" && s.lake && st.winner >= 0 && t - since_ > cam::CHEER) return {"win cheer", "cheer", st.winner, 4.6, cam::lookOf("cheer").w};          // the chime has rung: now the men
  const cam::Slot* seq = nullptr; int len = 0;
  if (mode == "race") { seq = cam::RACE; len = static_cast<int>(std::size(cam::RACE)); }
  else if (mode == "harbor") { seq = cam::HARBOR; len = static_cast<int>(std::size(cam::HARBOR)); }
  else if (mode == "tour") { seq = cam::TOUR; len = static_cast<int>(std::size(cam::TOUR)); }
  if (s.lake && mode == "harbor") { seq = cam::LAKE_HARBOR; len = static_cast<int>(std::size(cam::LAKE_HARBOR)); }
  if (s.lake && mode == "tour") { seq = cam::LAKE_TOUR; len = static_cast<int>(std::size(cam::LAKE_TOUR)); }
  if (!seq) return {mode + (F ? std::to_string(F->team) : ""), mode, F ? F->team : 0, 1, cam::lookOf(mode).w};
  if (t >= next_) {
    i_ = (i_ + 1) % len; n_++;
    const cam::Slot& q = seq[i_];
    next_ = t + q.dur;
    cur_ = {"", q.name, q.team, q.dur, cam::lookOf(q.name).w};
  }
  Plan p = cur_; p.key = mode + std::to_string(n_);
  return p;
}

// 机位：u = 进这个机位后过了几秒
void Drone::shot(const Stage& s, const RaceView& st, const Plan& P, double u, double t, Target& S) const {
  using cam::rel; using cam::easeIO;
  using namespace course;
  const Boat& B = s.boat(std::min(P.team, s.boats() - 1));
  const double k = clampd(u / (P.dur > 0 ? P.dur : 1), 0, 1);
  double mx = 1e9, Mx = -1e9, c = 4;
  for (int i = 0; i < s.boats(); i++) { const double x = s.boat(i).x; mx = std::min(mx, x); Mx = std::max(Mx, x); c += x / s.boats(); }
  const double g = Mx - mx;
  const bool W3 = s.boats() == 3;                          // 三条船：泳道宽了一倍，全景镜头拉远些
  const auto lobby = [&] { S.vx = 0.42; S.vy = 0.55; };    // 候场：右边是二维码，主体放偏左
  const auto is = [&](const char* n) { return P.name == n; };
  const auto focus = [&](const V3& p) { S.hasFocus = true; S.focus = p; };
  // —— 比赛 ——
  if (is("start")) {                                       // 倒数：贴着水面停在两条龙头正前方，开划后龙头朝镜头冲过来
    S.pos = W3 ? V3{31 - u * 0.6, 2.4, 2} : V3{19 - u * 0.6, 1.7, s.lake ? 2.6 : 1.2}; S.look = {4, 1.3, 0}; focus({c + 2, 1.8, B.z});
  } else if (is("wide") && s.lake) {                       // both boats from this side, low over the water: from higher up the lantern row stood before the near dragon 30 % of the time, from here its lanterns hang above the boats
    S.pos = {c - 9 + 3 * std::sin(u * 0.3), 2.0 + g * 0.02 + 0.15 * std::sin(u * 0.45), 17 + g * 0.4 + (W3 ? 5 : 0)}; S.look = {c + 4.5, 1.3, -1.5}; S.fov = 42;
  } else if (is("wide")) {                                 // 两船全景（观众这侧），慢慢横移
    S.pos = {c - 11 + 3 * std::sin(u * 0.3), 5.6 + g * 0.1 + std::sin(u * 0.45) + (W3 ? 3.5 : 0), 18.5 + g * 0.5 + (W3 ? 9 : 0)}; S.look = {c + 6, 1.1, -1.5}; S.fov = 36;
  } else if (is("drum")) {                                 // 鼓手特写：绕着鼓转，看得到鼓手的脸、落槌和鼓面亮起
    const double f = lerpd(0.5, 0.78, k) * kPi, R = 2.5;
    S.pos = rel(B, 3.45 + R * std::cos(f), 1.7 + 0.25 * k, R * std::sin(f)); S.look = rel(B, 3.85, 0.8, 0); S.fov = 44; focus(rel(B, 4.1, 1.05, 0));
  } else if (is("crew")) {                                 // 桨手正面：在船头侧前方往回看一排桨手
    S.pos = rel(B, 5 - u * 0.15, 1.9, 3.3); S.look = rel(B, -1, 0.85, 0); S.fov = 40; focus(rel(B, 0.6, 0.95, 0.3));
  } else if (is("cheer")) {                                // the winners: past the drummer's sticks along the boat, slowly closer; the result stands below
    const double g_ = std::min(u, 6.0);                     // held longer it stays where it is: it must not glide past the stern
    S.pos = rel(B, 7.3 - g_ * 0.36, 2.35 + g_ * 0.03, 3.1); S.look = rel(B, -0.8, 1.15, 0); S.fov = 38; S.vy = 0.40; focus(rel(B, 0.8, 1.2, 0)); S.fstop = 5.6;
  } else if (is("head")) {                                 // 龙头低角度：在船前贴着水面，龙头一点点逼近
    S.pos = rel(B, 15 - u * 0.3, 0.9, 2.2); S.look = rel(B, 6, 1.5, 0); S.fov = 34; focus(rel(B, 7.2, 2.1, 0));
  } else if (is("chase")) {                                // 船后追拍：两条船往标竿和水心殿冲
    S.pos = {mx - (W3 ? 22 : 13), W3 ? 7 : 4.2, 1.5 + 2 * std::sin(u * 0.35)}; S.look = {Mx + 18, 0.8, 0}; focus({mx + 1, 1, 0});
  } else if (is("top")) {                                  // 高处斜着往下看两条船，慢慢转；前后拉开了就飞远一点
    const double an = 0.2 + u * 0.05, q = (1 + g * 0.035) * (W3 ? 1.4 : 1), tx = c - 2.8, tz = 0.75;
    S.pos = {tx + std::sin(an) * 16 * q, 21 * q, tz + std::cos(an) * 16 * q}; S.look = {tx, 0, tz}; S.fov = 40;
  } else if (is("orbit")) {                                // 在这条船外侧（不隔着另一条船）从船尾绕到船头
    const double lz = laneZ(s.boats(), B.team), so = lz < 0 ? -1 : 1, f = lerpd(-0.85, 0.95, k), R = 8.5;
    S.pos = rel(B, 0.5 + R * std::sin(f), (s.lake ? 5.4 : 2.6) + 0.6 * std::sin(u * 0.5), so * R * std::cos(f)); S.look = rel(B, 1, 0.9, 0);
  } else if (is("flyover")) {                              // 从观众这侧升起，越过两条船，飞向远岸的看客
    const double e = easeIO(k);
    S.pos = {c - 1 + u * 0.6, 8, lerpd(15, -9, e)}; S.look = {c + 3 + u * 0.6, 0.5, lerpd(1, -22, e)};
  } else if (s.lake && (is("crowd") || is("market"))) {
    // Look across the group from slightly to one side of the lantern.
    // In the lobby the nearby pavilion blocks the first part of the bank.
    const bool market = is("market");
    const double station = market ? 96 : x0_ < 25 ? 69 : x0_ + 12;
    const V3 p = Bank::post(Bank::nearest(station));
    const double slide = market ? 0.20 : 0.32;
    S.pos = {p.x + 2.45 - u * slide, p.y + 1.69 + 0.03 * std::sin(u * 0.6), p.z + 4.05};
    S.look = {p.x - 0.12, p.y + 1.18, p.z - 1.6}; S.fov = 40;
    focus({p.x - 0.3, p.y + 1.45, p.z - 1.6});
    if (market) lobby();
  } else if (s.lake && is("press")) {                       // over their shoulders to the finish line
    const V3 p = Bank::post(Bank::nearest(X1));
    S.pos = {p.x - 2.9 + u * 0.12, p.y + 1.85, p.z - 5.2}; S.look = {POLE_X - 5.5, 1.2, -5}; S.fov = 36; focus({X1 - 4, 1.5, -5}); S.fstop = 5.6;
  } else if (is("crowd")) {                                // 远岸看客：贴着岸边水面，停在船前头一点慢慢移，船从身后划过去，前排正叫好。网页版跟着船飞，离人才六米，脸全糊成一条
    const double x = x0_ + 10 + u * 1.3, z = shoreFar(x);
    S.pos = {x, 2.6 + 0.1 * std::sin(u * 0.6), z + 4}; S.look = {x - 5, 2.3, z - 4}; S.fov = 40;
  } else if (is("press")) {                                // 终点旁记者区：摄影师一排长焦对着来船，出镜记者对着摄像机说话
    const double z = shoreFar(POLE_X);
    S.pos = {POLE_X - 6.7 + u * 0.5, 2.6, z + 3}; S.look = {POLE_X + 2.3 + u * 0.3, 2.3, z - 4}; S.fov = 38;
  } else if (is("finish")) {                               // 标竿旁等着看夺标
    S.pos = {POLE_X + 10.8 + 1.5 * std::sin(u * 0.3), 3.3 + (W3 ? 1.5 : 0), 15.5 + (W3 ? 7 : 0)}; S.look = {POLE_X - 4.2, 2.2, -1}; S.fov = 36;
  } else if (is("win")) {                                  // 结果面板在下方：从前侧方看叼着锦标的龙头，边转边升高，烟花在后面
    const bool has = st.winner >= 0 && st.winner < s.boats();
    if (s.lake && has) {                                     // from beyond the line, back at the dragon's head and the chime it rings, the lantern rows behind; slowly up and away for the fireworks
      const V3 at{POLE_X - 1.8, 4.1, laneZ(s.boats(), st.winner)}; const double th = 0.62 + u * 0.035, r = 9.2 + u * 0.55;
      S.pos = {at.x + std::cos(th) * r, 3.0 + u * 0.4, at.z + std::sin(th) * r}; S.look = at + V3{0, u * 0.12, 0}; S.fov = 42; S.vy = 0.40; focus(at); S.fstop = 5.6; return;
    }
    const double cx = has ? s.boat(st.winner).x + 6.5 : c + 2.5, cz = has ? laneZ(s.boats(), st.winner) : 0, th = 1.25 - u * 0.1, r = (has ? 9 : 16) + u * 0.6;
    S.pos = {cx + std::sin(th) * r, 2.6 + u * 0.45, cz + 2 + std::cos(th) * r}; S.look = {cx - 2.5, 2.2 + u * 0.1, cz}; S.vy = 0.33; if (has) focus({cx + 0.6, 2.2, cz});
  // —— 回起点 ——
  } else if (is("retPrep")) {                              // 凑近看舵手拿马达、拉绳：在右舷外，另一条船不会挡
    const V3 q = rel(B, -4.4, 1.0, 0);
    S.pos = {q.x - 3.2, 2.5, q.z + 6.2}; S.look = {q.x + 0.4, 0.95, q.z}; S.vx = 0.33; S.vy = 0.64; S.fov = 36; focus(q);
  } else if (is("retFollow")) {                            // 跟拍：在船后、偏观众这一侧；船掉头时跟着绕过去
    const double hx = std::cos(B.yaw), hz = -std::sin(B.yaw);
    S.pos = {B.x - hx * 10, 3.6, B.z - hz * 10 + 6.5}; S.look = {B.x + hx * 4, 0.6, B.z + hz * 4}; S.vx = 0.4; S.vy = 0.62; S.fov = 36; focus({B.x - hx * 3, 1, B.z - hz * 3});
  // —— 候场，有人上船：船放在左下（左上是标题、右边是二维码），在两船周围慢慢转、贴近走一趟 ——
  } else if (is("harbor") && s.lake) {
    // low before the bows, in the gap between two lantern posts: one dragon large, the other behind it, the moon between them; the name above, the code on the right
    const double z = laneZ(s.boats(), 1);          // the lane nearest to this side
    S.pos = {16.6 - u * 0.09, 1.7 + u * 0.03, z + 5.6 - u * 0.04}; S.look = S.pos + V3{-10.4, 0.4, -16.0}; S.vx = 0.55; S.vy = 0.47; S.fov = 40; focus({7.8, 2.2, z}); S.fstop = 5.6;
  } else if (is("harbor")) {
    const V3 cc{1.2, 0.9, 0.5}, off = Quat::yaw(std::sin(t * 0.07) * 0.35).rotate({6.5, 12.5 + std::sin(u * 0.15) * 1.5, 23.5});
    S.pos = cc + off; S.look = cc; S.vx = 0.4; S.vy = 0.62; S.fov = 36;
  } else if (is("pass")) {
    if (s.lake) {                                            // in the gap between two lantern posts, before the seats of the nearest boat: whoever joins sits down here
      const double z = laneZ(s.boats(), 1);
      S.pos = {-1.6 + u * 0.11, 2.5, z + 7.2}; S.look = {S.pos.x + 0.5, 1.0, z}; S.vx = 0.34; S.vy = 0.60; S.fov = 42; focus({-0.8, 1, z}); return;
    }
    S.pos = {-6 + u * 1.6, 3, 13.5}; S.look = {S.pos.x + 3, 0.9, -1.5}; S.vx = 0.42; S.vy = 0.58; focus({S.pos.x + 2.5, 1, 5});
  // —— 候场，没人：绕金明池飞一圈 ——
  } else if (is("reveal")) {                               // 从龙头旁边贴着水面升起，往后拉出整个池子
    const double e = easeIO(k);
    S.pos = lerp3({11, 1.5, 9.5}, {-16, 17, 31}, e); S.look = lerp3({3, 1, 0}, {45, 2, -14}, e); S.fov = 40; lobby();
  } else if (is("shore")) {                                // 沿远岸低飞，看客、彩棚、楼上的人
    const double x = 40 + u * 3.6; S.pos = {x, 4.2, shoreFar(x) + 9}; S.look = {x + 9, 2.6, shoreFar(x + 9) - 8}; lobby();
  } else if (is("market")) {                               // 贴着水边、看客前排的头顶高度慢慢往回飘：看客的脸，后面步道上逛的，再后面一排小吃摊
    const double x = 96 - u * 0.45, z = shoreFar(96); S.pos = {x, 3.7 + 0.12 * std::sin(u * 0.4), z - 2}; S.look = {x - 4, 2.9, z - 17}; S.fov = 42; lobby(); focus({x - 3, 3, z - 14});
  } else if (is("stalls")) {                               // 升到看客头顶上，往下看步道和小吃摊
    const double e = easeIO(k);
    const double z = shoreFar(118); S.pos = {lerpd(114, 118, e), lerpd(5.0, 6.0, e), z - 6.5}; S.look = {lerpd(115, 119.5, e), 2.9, z - 17}; S.fov = 44; lobby();
  } else if (is("poles")) {                                // 绕着标竿和锦标
    const double f = lerpd(0.35, 1.45, k), R = 12;
    S.pos = {POLE_X - R * std::cos(f), 4.2 + u * 0.25, R * std::sin(f)}; S.look = {POLE_X, 5, 0}; S.fov = 40; lobby();
  } else if (is("palace")) {                               // the rainbow bridge at the west end
    S.pos = {196 + u * 1.1, 3.2 + u * 0.12, 13 + u * 0.35}; S.look = BRIDGE; S.fov = 40; lobby();
  } else if (is("skyline")) {                             // across the finish towards Menara TM
    S.pos = {150.4, 3.1, 14.6}; S.look = {133.8, 9, -9}; S.fov = 40;
  } else if (is("city")) {                                 // high over the wide east end: the whole lake, road and stalls
    S.pos = {-38 + u * 1.4, 26 + u * 0.4, 34}; S.look = {90, 0, -14}; S.fov = 44; lobby();
  } else {                                                 // lanes：贴着两条泳道中间飞回起点，两条船越来越近
    const double x = std::max(17.0, 64 - u * 4.6);
    S.pos = {x, 2.3, 2.4}; S.look = {x - 22, 1, 1.2}; S.fov = 40; lobby();
  }
  if (st.phase == Phase::Lobby && (is("drum") || is("head"))) { S.vx = 0.42; S.vy = 0.55; }
  S.fstop = cam::lookOf(P.name).fstop;
}

void Drone::fly(const Target& S, double w, double t, double dt) {
  using cam::damp;
  const double inv = 1 / std::max(dt, 1e-3), kf = damp(5, dt);
  if (hasT_) { tvp_ = lerp3(tvp_, (S.pos - pT_) * inv, kf); tvl_ = lerp3(tvl_, (S.look - lT_) * inv, kf); }   // 换机位那一帧目标跳了，不算速度
  pT_ = S.pos; lT_ = S.look; hasT_ = true;
  const V3 fo = S.hasFocus ? S.focus : S.look;
  out_.cut = cut_;
  if (cut_) {
    p_ = S.pos; l_ = S.look; f_ = fo; v_ = lv_ = tvp_ = tvl_ = vPrev_ = acc_ = V3{};
    fov_ = S.fov; vx_ = S.vx; vy_ = S.vy; fstop_ = S.fstop; roll_ = 0; cut_ = false;
  } else {
    V3 goal = S.pos; goal.y += clampd(((p_ - S.pos).len() - 4) * 0.22, 0, 7);   // 路远就先爬高（飞过船上的人、桥和柳树）
    for (const double r : rows_) {
      const double here = p_.z - r, there = S.pos.z - r; const bool over = here * there < 0;
      if (p_.x < -6 || p_.x > course::POLE_X) continue;
      if (over || std::fabs(here) < 1.35) goal.y = std::max(goal.y, 5.9);
      if (over && p_.y < 5 && std::fabs(here) < 3.4) goal.z = r + (here < 0 ? -1.8 : 1.8);
    }
    cam::spring(p_, v_, goal, tvp_, w, dt); cam::spring(l_, lv_, S.look, tvl_, w * 1.4, dt);
    if (p_.y < 0.45) { p_.y = 0.45; v_.y = std::max(0.0, v_.y); }
    const double q = damp(1.5, dt);
    fov_ += (S.fov - fov_) * q; vx_ += (S.vx - vx_) * q; vy_ += (S.vy - vy_) * q; fstop_ += (S.fstop - fstop_) * q;
    f_ = lerp3(f_, fo, damp(3.5, dt));
  }
  if ((l_ - p_).dot(l_ - p_) < 0.25) l_ += V3{0, -0.2, 0.6};                       // 看向点不能跟镜头重合
  acc_ = lerp3(acc_, (v_ - vPrev_) * inv, damp(4, dt)); vPrev_ = v_;
  const double hover = clampd(1 - v_.len() / 4, 0, 1);
  out_.pos = p_ + V3{std::sin(t * 0.43) * 0.07, std::sin(t * 0.61 + 1.3) * 0.05, std::sin(t * 0.37 + 2.1) * 0.07} * hover;
  out_.look = l_; out_.roll = 0;
  roll_ += (clampd(-acc_.dot(out_.right()) * 0.012, -0.06, 0.06) - roll_) * damp(2.5, dt);
  out_.roll = roll_; out_.fov = fov_; out_.vx = vx_; out_.vy = vy_; out_.fstop = fstop_;
  out_.focus = std::max(0.6, (f_ - out_.pos).dot(out_.forward()));
}

void Drone::update(const Stage& s, const RaceView& st, double t, double dt) {
  const Plan P = plan(s, st, t);
  if (P.key != key_) { key_ = P.key; at_ = t; hasT_ = false; x0_ = s.leadX(); }
  name_ = P.name; team_ = P.team;
  if (s.lake && rows_.empty()) for (const V3& b : course::buoys(s.boats())) if (rows_.empty() || rows_.back() != b.z) rows_.push_back(b.z);
  Target S;
  // A held dolly shot must stop at its end mark, even through a long lobby.
  shot(s, st, P, force_.empty() ? t - at_ : std::min(t - at_, P.dur), t, S);
  if (fixed_) {
    S = Target{}; S.pos = fixPos_; S.look = fixLook_; S.fov = fixFov_; S.fstop = 5.6; cut_ = true;
    if (fixFollow_ && s.boats() > 1) { S.pos.x += s.boat(1).x; S.look.x += s.boat(1).x; }
  }
  fly(S, P.w, t, dt);
}

} // namespace jmc
