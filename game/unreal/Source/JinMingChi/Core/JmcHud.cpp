#include "JmcHud.h"
#include <cmath>
#include <cstdio>

namespace jmc {
namespace face {

// CSS 的 cubic-bezier(x1, y1, x2, y2)：给横轴 x 求 y
static double bezier(double x1, double y1, double x2, double y2, double x) {
  if (x <= 0) return 0;
  if (x >= 1) return 1;
  const auto f = [](double a, double b, double t) { return 3 * a * t * (1 - t) * (1 - t) + 3 * b * t * t * (1 - t) + t * t * t; };
  double lo = 0, hi = 1;
  for (int i = 0; i < 40; i++) { const double m = (lo + hi) / 2; (f(x1, x2, m) < x ? lo : hi) = m; }
  return f(y1, y2, (lo + hi) / 2);
}
static double easeCss(double x) { return bezier(0.25, 0.1, 0.25, 1, x); }
static double easePop(double x) { return bezier(0.2, 0.8, 0.2, 1, x); }
static double easeIO(double k) { return k < 0.5 ? 4 * k * k * k : 1 - std::pow(-2 * k + 2, 3) / 2; }
static Rgba dim(Rgba c, double a) { c.a *= a; return c; }

static constexpr unsigned GOLD = 0xffd27a, RICE = 0xead9bf, RICE2 = 0xfff4dc, RED = 0xff5a45, DEEP = 0x101a30;

} // namespace face
using namespace face;

Rgba rgb(unsigned hex, double a) { return {((hex >> 16) & 255) / 255.0, ((hex >> 8) & 255) / 255.0, (hex & 255) / 255.0, a}; }

double Hud::Fade::at(double t) const { return from + (to - from) * easeCss(clampd((t - t0) / dur, 0, 1)); }
void Hud::Fade::go(double v, double t) { if (v != to) { from = at(t); to = v; t0 = t; } }

double Hud::em(const std::string& s, Font f) const {
  if (measure) return measure(s, f);
  double w = 0;
  for (size_t i = 0; i < s.size(); i++) {
    const unsigned char c = static_cast<unsigned char>(s[i]);
    if (c >= 0xe0) w += 1; else if (c < 0x80) w += f == Font::Mono ? 0.6 : c == ' ' ? 0.23 : c == '%' ? 0.95 : c == '.' ? 0.3 : 0.56;
  }
  return w;
}

void Hud::setPhone(const std::string& url, const std::string& room, const std::string& wifiQr, const std::string& wifiLabel) {
  qr_ = makeQr(url); room_ = room; wifiLabel_ = wifiLabel;
  wifi_ = wifiQr.empty() ? QrCode{} : makeQr(wifiQr);
}

HudCmd& Hud::box(double x, double y, double w, double h, double r, Rgba fill) {
  HudCmd c; c.x = x; c.y = y; c.w = w; c.h = h; c.radius = r; c.fill = c.fill2 = fill;
  out_.push_back(std::move(c));
  return out_.back();
}
HudCmd& Hud::text(const std::string& s, double x, double y, double size, Font f, Rgba col, double align) {
  HudCmd c; c.kind = HudCmd::Kind::Text; c.x = x; c.y = y; c.size = size; c.font = f; c.fill = col; c.align = align; c.text = s;
  out_.push_back(std::move(c));
  return out_.back();
}
HudCmd& Hud::image(const char* name, double x, double y, double w, double h, double a, double light) {
  HudCmd c; c.kind = HudCmd::Kind::Image; c.x = x; c.y = y; c.w = w; c.h = h; c.text = name; c.fill = {light, light, light, a};
  out_.push_back(std::move(c));
  return out_.back();
}

// ---------- 事件 → 飘字、结果 ----------
void Hud::onEvents(const std::vector<Event>& ev, const Game& g) {
  for (const Event& e : ev) {
    if (g.demo()) continue;                                // 表演赛不飘字
    if (e.kind == Event::Kind::Grade) {
      if (e.k) pops_.push_back({"准", rgb(teamInfo(e.team).light), 4.2, g.now(), e.team, e.seat});
      else pops_.push_back({"乱", rgb(RICE, 0.65), 3.4, g.now(), e.team, e.seat});
    } else if (e.kind == Event::Kind::Sync) pops_.push_back({"齐！", rgb(GOLD), 7.5, g.now(), e.team, -1});
  }
  if (g.phase() == Phase::Result && race_ != g.raceId()) { // 结果只在分出胜负那一刻算一次：回候场时分数清零，牌子还在淡出
    race_ = g.raceId();
    const int w = g.winner();
    char b[64];
    static constexpr const char* SILK[] = {"win_red", "win_green", "win_gold"};
    winnerName_ = w < 0 || g.demo() ? "" : g.customName(w);
    silk_ = w < 0 ? "win_draw" : SILK[w]; wonAt_ = g.now();
    if (w >= 0 && g.dist(w) >= cfg::LEN) { std::snprintf(b, sizeof b, "用时 %.1f 秒", g.finishRel()); sub_ = b; } else sub_ = "时间到";
    cols_.clear();
    for (int i = 0; i < g.boats(); i++) {
      const TeamStats& s = g.stats(i);
      cols_.push_back({g.pacer(i), s.strokes, s.strokes ? static_cast<int>(std::floor((s.perfect + s.good * 0.5) / s.strokes * 100 + 0.5)) : 0, s.sync, g.crew(i) < 2});
    }
  }
}

// ---------- 各块 ----------
// 挂着的一幅绸子，上面缝着二维码：30 × 38.2，码在 (2, 2.2) 起的 26 见方里（Tools/banner.py 的 card）；s 是缩放。码不摆，好扫；只有穗子在动
void Hud::hanging(const QrCode& qr, double x, double y, double s, double t, double a) {
  constexpr double CW = 30, CH = 38.2, KNOB = 2.2;
  if (s >= 1) for (const double c : {5.0, 25.0}) box(x + c * s - 0.07, 0, 0.14, y, 0, rgb(0xb98a3c, a));
  HudCmd& sh = box(x, y, CW * s, CH * s, 0, {0, 0, 0, 0}); sh.shadowY = 0.8 * s; sh.shadowBlur = 3.5 * s; sh.shadow = {0, 0, 0, 0.6 * a};
  image("win_card", x, y, CW * s, CH * s, a);
  image("win_rod_card", x - 1.7 * s, y - KNOB / 2 * s, 33.4 * s, KNOB * s, a);
  for (const double c : {-0.95, CW + 0.95}) for (int i = 0; i < 8; i++) {
    const double d = i * 0.8; HudCmd& q = image("win_tassel", x + (c - 1 + 0.05 * std::pow(d, 1.3) * std::sin(t * 1.7 + c * 0.1 - d * 0.12)) * s, y + (CH + 0.1 + d) * s, 2 * s, 0.8 * s, a); q.v0 = i / 8.0; q.v1 = (i + 1) / 8.0;
  }
  image("win_roller_card", x - 1.7 * s, y + (CH - KNOB / 2) * s, 33.4 * s, KNOB * s, a);
  HudCmd c; c.kind = HudCmd::Kind::Qr; c.x = x + 2 * s; c.y = y + 2.2 * s; c.w = c.h = 26 * s; c.fill = rgb(DEEP, a); c.fill2 = rgb(RICE2, a); c.qr = &qr;
  out_.push_back(std::move(c));
}

void Hud::lobby(double a, double H, double W) {
  struct Line { std::string s; double size; Font f; double gap; unsigned col; };
  constexpr double FOOT = 7.2, TALL = 0.4 + 2 + 26 + 1 + FOOT + 1.6;      // every card equally tall, whatever stands below its code
  const double y = H / 2 + 18.9 - TALL;
  const auto card = [&](double right, const QrCode& qr, const std::vector<Line>& label) {
    const double w = 30, x = W - right - w;
    hanging(qr, x, y, 1, last_, a);
    const auto tall = [](const Line& l) { return l.size * (l.f == Font::Mono ? 1.2 : 1.35); };
    double all = 0; for (const Line& l : label) all += tall(l);
    double at = y + 2.2 + 27 + (FOOT - all) / 2;
    for (const Line& l : label) {                          // 太长的（Wi-Fi 名字）缩小到放得下
      const double fit = std::min(1.0, 26.4 / std::max(1e-6, em(l.s, l.f) * l.size * (1 + l.gap)));
      text(l.s, x + w / 2, at + tall(l) / 2, l.size * fit, l.f, rgb(l.col, a), 0.5).spacing = l.gap; at += tall(l);
    }
  };
  const bool two = wifi_.size > 0 && (!desk || desk->page == Desk::Closed);
  if (two) { const size_t k = wifiLabel_.find('\n'); card(39.6, wifi_, {{wifiLabel_.substr(0, k), 1.7, Font::Song, 0.04, RICE2}, {k == std::string::npos ? "" : wifiLabel_.substr(k + 1), 1.7, Font::Song, 0.04, RICE2}}); }
  card(5, qr_, {{two ? "② Scan to row" : "Scan to row", 3, Font::Song, 0.02, GOLD}, {room_, 2.5, Font::Mono, 0.32, RICE2}});
  if (const double b = a * soon_.at(last_); b > 0.002) {   // 有人准备好了：还等几秒就开。手机上看不到这个，只有大屏说得出来
    const double w = 25, h = 4.4, x = W - 5 - 30 + 2.5, top = H / 2 + 20.7;
    image("win_plaque", x, top, w, h, b); text(std::to_string(soonN_) + " 秒后开赛", x + w / 2, top + h / 2, 2.6, Font::Song, rgb(RICE2, b), 0.5);
  }
}

void Hud::top(const Game& g, double a, double W, double dt) {
  const int n = g.boats();
  const double h = n == 3 ? 9.6 : 8, bh = n == 3 ? 0.95 : 1.2, row = n == 3 ? 2.7 : 3.4, badge = n == 3 ? 2.75 : 3.3, cy = h / 2;
  const Rgba dark{8 / 255.0, 14 / 255.0, 28 / 255.0, 0.75 * a};
  HudCmd& bg = box(0, 0, W, h, 0, dark); bg.gradient = true; bg.fill2 = dim(dark, 0);
  const double remain = std::max(0.0, cfg::LIMIT - (g.phase() == Phase::Result ? g.finishRel() : std::max(0.0, g.rel())));
  char b[32];
  const NearBeat nb = nearestBeat(g.phase() == Phase::Result ? g.finishRel() : g.rel());
  std::snprintf(b, sizeof b, "鼓 %d", static_cast<int>(std::floor(bpmAt(nb.ok ? nb.k : 0) + 0.5)));
  const double cw = 9, tx = W - 3 - cw - 3, tw = em("鼓 96", Font::Song) * 2;
  text(b, tx - tw, cy, 2, Font::Song, rgb(RICE, a));
  std::snprintf(b, sizeof b, "%.0f 秒", remain);
  text(b, W - 3, cy, 3.4, Font::Song, remain < 10 ? rgb(RED, a) : rgb(RICE2, a), 1);
  // 每条船一根金绳，走过的一段是它颜色的绸带，前头一块绣着字的圆牌；尽头是终点的铃
  static constexpr const char* RIBBON[] = {"win_ribbon_red", "win_ribbon_green", "win_ribbon_gold"}; static constexpr const char* BADGE[] = {"win_badge_red", "win_badge_green", "win_badge_gold"};
  bool named = false;
  for (int i = 0; i < n; ++i) named |= !g.customName(i).empty();
  const double bx = (named ? 16 : 3) + badge / 2, x1 = std::min(62.0, tx - tw - 3), bw = x1 - 3.4 - bx, tall = n == 3 ? 7.6 : 6.6;
  image("win_bell", x1 - 1.6, cy - tall / 2, tall * 139 / 440, tall, a);
  for (int i = 0; i < n; i++) {
    const double y = cy + (i - (n - 1) / 2.0) * row, want = clampd(g.dist(i) / cfg::LEN, 0, 1);
    if (named) {
      const std::string name = g.teamName(i);
      text(name, 2, y, std::min(1.75, 13 / std::max(1.0, em(name, Font::Song))), Font::Song, rgb(RICE2, a));
    }
    bar_[i] += (want - bar_[i]) * (want < bar_[i] ? 1 : 1 - std::exp(-dt * 11));      // 每桨往前跳一小段：跟过去，不生硬
    const double on = bw * bar_[i];
    HudCmd& rail = image("win_cord", bx, y - 0.2, bw, 0.4, 0.75 * a, 0.85); rail.u1 = bw / 60;
    if (on > 0.01) { HudCmd& c = image(RIBBON[i], bx, y - bh / 2, on, bh, a); c.u1 = on / 60; }
    HudCmd& sh = box(bx + on - badge * 0.42, y - badge * 0.42, badge * 0.84, badge * 0.84, badge * 0.42, {0, 0, 0, 0}); sh.shadowY = 0.15; sh.shadowBlur = 0.8; sh.shadow = {0, 0, 0, 0.6 * a};
    image(BADGE[i], bx + on - badge / 2, y - badge / 2, badge, badge, a);
  }
}

void Hud::count(const Game& g, double a, double W, double H) {
  const double t = g.now(), u = clampd((t - wordAt_) / 0.9, 0, 1);
  HudCmd c; c.kind = HudCmd::Kind::Glow; c.w = W; c.h = H; c.fill = {8 / 255.0, 14 / 255.0, 28 / 255.0, 0.55 * a}; c.fill2 = dim(c.fill, 0);
  out_.push_back(std::move(c));
  if (word_.empty()) return;
  const double k = u < 0.25 ? easePop(u / 0.25) : easePop((u - 0.25) / 0.75);
  const double sc = u < 0.25 ? lerpd(1.5, 1, k) : lerpd(1, 0.92, k), op = u < 0.25 ? k : lerpd(1, 0.9, k);
  HudCmd& w = text(word_, W / 2, H / 2, 24, Font::Title, rgb(GOLD, a * op), 0.5);
  w.scale = sc; w.shadowY = 1; w.shadowBlur = 4; w.shadow = {0, 0, 0, 0.7 * a * op};
}

// 锦标：赢家颜色的一幅绣金绸，从左上角的轴上放下来，轻轻摆。左边三分之一是水面，船和人在右边，一个也不挡。
// 绸子、轴、穗子是图（Tools/banner.py 画的，字也绣在上面），用时和桨数是写上去的。绸子自己的尺寸：19 × 48，浅色的框 1.5..17.5 × 36.3..47.2
void Hud::result(const Game& g, double a, double, double) {
  constexpr double S = 1.04, X = 3.4, Y = 1.5, SW = 19, SH = 48, ROD = 22.4, KNOB = 2.2, TASSEL = 0.63;
  constexpr int N = 64;
  const double t = g.now() - wonAt_, u = clampd((t - 0.1) / 1.5, 0, 1), k = 1 - std::pow(1 - u, 2.6), down = SH * k;
  const double swing = 0.16 + 1.1 * k * std::exp(-std::max(0.0, t - 1.0) * 0.9);
  const auto sway = [&](double y) { return swing * std::pow(clampd(y / SH, 0, 1.2), 1.4) * std::sin(t * 1.9 - y * 0.018); };      // 越往下摆得越开
  const auto px = [&](double x, double y) { return X + (x + 1.7 + sway(y)) * S; };
  const auto py = [&](double y) { return Y + y * S; };
  for (const double x : {3.6, 15.4}) box(px(x, 0) - 0.07, 0, 0.14, Y, 0, rgb(0xb98a3c, a));                        // 两根挂绳
  HudCmd& sh = box(px(0, down * 0.6), py(0), SW * S, down * S, 0, {0, 0, 0, 0}); sh.shadowY = 0.8; sh.shadowBlur = 3; sh.shadow = {0, 0, 0, 0.6 * a};
  for (int i = 0; i < N; i++) {                            // 一条一条地画，每条挪一点点，还有一道光慢慢往下走：软的，不是一块板
    const double y0 = SH * i / N, y1 = std::min(down, SH * (i + 1) / N); if (y1 <= y0) break;
    HudCmd& c = image(silk_, px(0, (y0 + y1) / 2), py(y0), SW * S, (y1 - y0) * S, a, 0.93 + 0.07 * std::sin(y0 * 0.16 - t * 1.1)); c.v0 = y0 / SH; c.v1 = y1 / SH;
  }
  image("win_rod", px(-1.7, 0), py(-KNOB / 2), ROD * S, KNOB * S, a);
  const double fat = 1 + 0.45 * (1 - k), end = px(-1.7, down);
  for (const double x : {-0.95, SW + 0.95}) for (int i = 0; i < 8; i++) { HudCmd& c = image("win_tassel", px(x - TASSEL, down + (i * 0.8 + 0.4) * TASSEL), py(down + 0.1 + i * 0.8 * TASSEL), 2 * TASSEL * S, 0.8 * TASSEL * S, a); c.v0 = i / 8.0; c.v1 = (i + 1) / 8.0; }
  image("win_roller", end, py(down - KNOB / 2 * fat), ROD * S, KNOB * fat * S, a);

  // 浅色的框里：用时，下面一张小表，一条船一行
  const Rgba ink = rgb(0x2c1a10);
  const auto put = [&](const std::string& s, double x, double y, double size, Rgba c, double align = 0.5) {
    const double see = a * clampd((down - y - 0.8) / 1.1, 0, 1); if (see > 0.002) text(s, px(x, y), py(y), size * S, Font::Song, dim(c, see), align);
  };
  const size_t n = cols_.size(); const double first = n > 2 ? 42.6 : 43.1, step = n > 2 ? 1.72 : 2.35, size = n > 2 ? 1.7 : 2.0;
  if (!winnerName_.empty()) put(winnerName_, SW / 2, 37.48, std::min(1.75, 14.6 / std::max(1.0, em(winnerName_, Font::Song))), ink);
  put(sub_, SW / 2, winnerName_.empty() ? 38.35 : 39.25, std::min(winnerName_.empty() ? 2.9 : 1.65, 14.6 / std::max(1.0, em(sub_, Font::Song))), ink);
  const bool some = std::any_of(cols_.begin(), cols_.end(), [](const Col& c) { return !c.pacer; });
  constexpr double C1 = 6.5, C2 = 11.0, C3 = 15.3;
  if (some) { put("桨", C1, 41.0, 1.4, dim(ink, 0.85)); put("踩准", C2, 41.0, 1.4, dim(ink, 0.85)); put("齐桨", C3, 41.0, 1.4, dim(ink, 0.85)); }
  static constexpr const char* BADGE[] = {"win_badge_red", "win_badge_green", "win_badge_gold"};
  for (size_t i = 0; i < n; i++) {
    const Col& c = cols_[i]; const double y = first + step * static_cast<double>(i), d = size * 1.12, see = a * clampd((down - y - 0.8) / 1.1, 0, 1);
    if (see > 0.002) image(BADGE[i], px(3.4 - d / 2, y), py(y - d / 2), d * S, d * S, see);
    if (c.pacer) { put("官船陪跑", C2, y, size * 0.92, dim(ink, 0.85)); continue; }
    put(std::to_string(c.strokes), C1, y, size, ink); put(std::to_string(c.acc) + "%", C2, y, size, ink); put(c.solo ? "—" : std::to_string(c.sync), C3, y, size, ink);
  }
}

void Hud::pops(const Game& g, const Stage& s, double W, double H, double aspect) {
  const double t = g.now();
  pops_.erase(std::remove_if(pops_.begin(), pops_.end(), [&](const Pop& p) { return t - p.t0 > 1.1; }), pops_.end());
  for (const Pop& p : pops_) {
    if (p.team >= s.boats()) continue;
    const Boat& b = s.boat(p.team);
    V3 at;
    if (p.seat < 0) at = {b.x + 0.5, 3.4, course::laneZ(s.boats(), p.team)};
    else if (head) at = head(p.team, p.seat) + V3{0, 0.5, 0};
    else at = b.local({-3.3 + 1.7 * p.seat, 1.5, (p.seat % 2 ? -0.33 : 0.33)});
    double x, y; if (!s.drone().view().project(at, aspect, x, y)) continue;
    const double age = std::max(0.0, t - p.t0), rise = easeIO(clampd(age / 1.1, 0, 1)) * 2.1, sc = age < 0.12 ? 0.6 + age / 0.12 * 0.5 : 1.1 - std::min(0.1, age - 0.12), op = age < 0.8 ? 1 : std::max(0.0, 1 - (age - 0.8) / 0.3);
    HudCmd& c = text(p.text, (x * 0.5 + 0.5) * W, (-y * 0.5 + 0.5) * H - rise - p.size / 2, p.size, Font::Title, dim(p.color, op), 0.5);
    c.scale = sc; c.shadowY = 0.3; c.shadowBlur = 1.4; c.shadow = {0, 0, 0, 0.75 * op};
  }
}

// ---------- 每帧 ----------
const std::vector<HudCmd>& Hud::draw(const Game& g, const Stage& s, int net, const std::vector<std::string>& debug, double load, double pxW, double pxH) {
  const auto [W, H] = sizes(pxW, pxH);
  const double t = g.now(), dt = last_ < 0 ? 0 : clampd(t - last_, 0, 0.1), rel = g.rel();
  const Phase ph = g.phase(); const bool demo = g.demo(), go = ph == Phase::Race && rel < 0.9;
  last_ = t; out_.clear();
  if (!shown_) { shown_ = true; load_.from = load_.to = load < 1 ? 1 : 0; load_.dur = 0.8; top_.dur = net_.dur = 0.4; }
  // 表演赛里这几块一直是 0（网页是 display:none）：不能只在画的时候跳过，不然表演赛一散场，顶栏和结果会带着没淡完的透明度闪半秒
  lobby_.go(ph == Phase::Lobby, t); count_.go(!demo && (ph == Phase::Count || go), t); top_.go(!demo && ph == Phase::Race, t); result_.go(!demo && ph == Phase::Result, t);
  const double soon = g.startsIn(); soon_.go(soon > 0, t); if (soon > 0) soonN_ = static_cast<int>(std::ceil(soon));
  mini_.go(demo && ph != Phase::Lobby, t); net_.go(net != 1, t); load_.go(load < 1, t);
  if (ph == Phase::Count || go) {
    static constexpr const char* CN[] = {"", "一", "二", "三"};
    const int left = static_cast<int>(std::ceil(-rel)); const std::string w = left > 0 ? CN[std::min(3, left)] : "划！";
    if (w != word_) { word_ = w; wordAt_ = t; }
  } else if (count_.at(t) <= 0) word_.clear();
  if (ph == Phase::Count) for (double& b : bar_) b = 0;

  const bool raceHud = !demo && (!desk || desk->page == Desk::Closed);
  if (raceHud) pops(g, s, W, H, pxW / pxH); else pops_.clear();
  double a;
  if (raceHud && (a = top_.at(t)) > 0.002) top(g, a, W, dt);
  const bool preview = desk && (desk->page == Desk::Camera || desk->page == Desk::Graphics);
  if (!preview && (a = lobby_.at(t)) > 0.002) lobby(a, H, W);
  if (raceHud && (a = count_.at(t)) > 0.002) count(g, a, W, H);
  if (raceHud && (a = result_.at(t)) > 0.002 && !cols_.empty()) result(g, a, W, H);
  if (!preview && (a = mini_.at(t)) > 0.002) {
    const double w = 14.4, k = w / 30, h = 38.2 * k, x = W - 3 - w, y = H - 4.2 - h;
    hanging(qr_, x, y, k, t, a);
    text("Scan to row", x + w / 2, y + 15.05, 1.7, Font::Song, rgb(GOLD, a), 0.5).spacing = 0.02;
    text(room_, x + w / 2, y + 16.85, 1.35, Font::Mono, rgb(RICE2, a), 0.5).spacing = 0.32;
  }
  if (g.cutAt() >= 0) {                                    // 表演赛被打断：闪黑一下，盖住船和镜头跳回起点
    const double q = t - g.cutAt() - 0.034; a = q < 0 ? 1 : 1 - easeCss(clampd(q / 0.6, 0, 1));
    if (a > 0.002) box(0, 0, W, H, 0, rgb(0x05080f, a));
  }
  if ((a = net_.at(t)) > 0.002) text(net == 2 ? "断线，重连中…" : net == 1 ? "已连线" : "连线中…", W - 1.6, H - 1 - 0.9, 1.2, Font::Song, net == 2 ? rgb(0xffb08f, a) : rgb(RICE, 0.6 * a), 1);
  if (!debug.empty()) {
    double w = 0; for (const std::string& l : debug) w = std::max(w, em(l, Font::Mono));
    const double lh = 1.15 * 1.4, h = lh * static_cast<double>(debug.size()) + 1.2, y = H - 1 - h;
    box(1, y, w * 1.15 + 2, h, 0.6, {0, 0, 0, 0.6});
    for (size_t i = 0; i < debug.size(); i++) text(debug[i], 2, y + 0.6 + lh * (static_cast<double>(i) + 0.5), 1.15, Font::Mono, rgb(0xccffee));
  }
  if ((a = load_.at(t)) > 0.002) {
    box(0, 0, W, H, 0, rgb(0x0b1324, a));
    text("画舫入池", W / 2, H / 2 - 1.05, 5, Font::Title, rgb(GOLD, a), 0.5);
    box(W / 2 - 12, H / 2 + 4.3, 24, 0.5, 0.25, {1, 1, 1, 0.12 * a}); box(W / 2 - 12, H / 2 + 4.3, std::max(0.5, 24 * clampd(load, 0, 1)), 0.5, 0.25, rgb(GOLD, a));
  }
  if (desk && load >= 1) {
    if (desk->page != Desk::Closed) panel(g, s, W, H);
    else if (ph == Phase::Lobby && !demo && debug.empty()) {
      box(1.2, H - 3.1, 18, 2.3, 0.35, rgb(DEEP, 0.86));
      text("Tab   Controls     L   Times", 2, H - 1.95, 1.15, Font::Song, rgb(RICE2));
    }
  }
  return out_;
}

} // namespace jmc
