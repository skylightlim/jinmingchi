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
static Rgba panelColor(double a) { return {10 / 255.0, 17 / 255.0, 34 / 255.0, 0.82 * a}; }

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
void Hud::panel(double x, double y, double w, double h, double r, double bw, double ba, double sy, double sb, double sa, double a) {
  HudCmd& c = box(x, y, w, h, r, panelColor(a));
  c.border = {1, 210 / 255.0, 122 / 255.0, ba * a}; c.borderW = bw; c.shadowY = sy; c.shadowBlur = sb; c.shadow = {0, 0, 0, sa * a};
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
    title_ = w < 0 ? "并驾齐驱！" : std::string(teamInfo(w).name) + "夺标！";
    titleColor_ = w < 0 ? rgb(GOLD) : rgb(teamInfo(w).light);
    if (w >= 0 && g.dist(w) >= cfg::LEN) { std::snprintf(b, sizeof b, "用时 %.1f 秒", g.finishRel()); sub_ = b; } else sub_ = "时间到，比谁划得远";
    cols_.clear();
    for (int i = 0; i < g.boats(); i++) {
      const TeamStats& s = g.stats(i);
      cols_.push_back({teamInfo(i).name, rgb(teamInfo(i).light), g.pacer(i), s.strokes, s.strokes ? static_cast<int>(std::floor((s.perfect + s.good * 0.5) / s.strokes * 100 + 0.5)) : 0, s.sync, g.crew(i) < 2});
    }
  }
}

// ---------- 各块 ----------
void Hud::lobby(double a, double H, double W) {
  struct Line { std::string s; double size; Font f; double gap; unsigned col; };
  constexpr double FOOT = 7.2, TALL = 0.4 + 2 + 26 + 1 + FOOT + 1.6;      // every card equally tall, whatever stands below its code
  const double y = H / 2 + 18.9 - TALL;
  const auto card = [&](double right, const QrCode& qr, const std::vector<Line>& label) {
    const double w = 30, x = W - right - w;
    panel(x, y, w, TALL, 2, 0.2, 0.5, 2, 6, 0.5, a);
    HudCmd c; c.kind = HudCmd::Kind::Qr; c.x = x + 2; c.y = y + 2.2; c.w = c.h = 26; c.radius = 1; c.fill = rgb(DEEP, a); c.fill2 = rgb(RICE2, a); c.qr = &qr;
    out_.push_back(std::move(c));
    const auto tall = [](const Line& l) { return l.size * (l.f == Font::Mono ? 1.2 : 1.35); };
    double all = 0; for (const Line& l : label) all += tall(l);
    double at = y + 2.2 + 27 + (FOOT - all) / 2;
    for (const Line& l : label) {                          // 太长的（Wi-Fi 名字）缩小到放得下
      const double fit = std::min(1.0, 26.4 / std::max(1e-6, em(l.s, l.f) * l.size * (1 + l.gap)));
      text(l.s, x + w / 2, at + tall(l) / 2, l.size * fit, l.f, rgb(l.col, a), 0.5).spacing = l.gap; at += tall(l);
    }
  };
  const bool two = wifi_.size > 0;
  if (two) { const size_t k = wifiLabel_.find('\n'); card(38, wifi_, {{wifiLabel_.substr(0, k), 1.7, Font::Song, 0.04, RICE2}, {k == std::string::npos ? "" : wifiLabel_.substr(k + 1), 1.7, Font::Song, 0.04, RICE2}}); }
  card(5, qr_, {{two ? "② Scan to row" : "Scan to row", 3, Font::Song, 0.02, GOLD}, {room_, 2.5, Font::Mono, 0.32, RICE2}});
  if (const double b = a * soon_.at(last_); b > 0.002) {   // 有人准备好了：还等几秒就开。手机上看不到这个，只有大屏说得出来
    const double w = 30, h = 5, x = W - 5 - w, top = H / 2 + 20.2;
    panel(x, top, w, h, 1.6, 0.2, 0.5, 2, 6, 0.5, b); text(std::to_string(soonN_) + " 秒后开赛", x + w / 2, top + h / 2, 2.6, Font::Song, rgb(RICE2, b), 0.5);
  }
}

void Hud::top(const Game& g, double a, double W, double dt) {
  const int n = g.boats();
  const double h = n == 3 ? 8.4 : 7, fs = n == 3 ? 1.4 : 1.6, bh = n == 3 ? 0.8 : 1, row = fs * 1.5 + (n == 3 ? 0.3 : 0.7), cy = h / 2;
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
  const double x0 = 3, x1 = std::min(x0 + 58, tx - tw - 3), bx = x0 + 4.2 + 1, bw = x1 - bx;
  for (int i = 0; i < n; i++) {
    const double y = cy + (i - (n - 1) / 2.0) * row, want = clampd(g.dist(i) / cfg::LEN, 0, 1);
    bar_[i] += (want - bar_[i]) * (want < bar_[i] ? 1 : 1 - std::exp(-dt * 11));      // 每桨往前跳一小段：跟过去，不生硬
    const Rgba c = rgb(teamInfo(i).light, a);
    text(teamInfo(i).name, x0, y, fs, Font::Song, c);
    box(bx, y - bh / 2, bw, bh, bh / 2, {1, 1, 1, 0.12 * a});
    if (bar_[i] > 0.001) box(bx, y - bh / 2, std::max(bh, bw * bar_[i]), bh, bh / 2, c);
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

void Hud::result(const Game&, double a, double W, double H) {
  const Rgba dark{8 / 255.0, 14 / 255.0, 28 / 255.0, 0.6 * a};
  HudCmd& bg = box(0, H * 0.4, W, H * 0.6, 0, dim(dark, 0)); bg.gradient = true; bg.fill2 = dark;
  const auto width = [&](const Col& c) {
    if (c.pacer) return std::max(2.8 * 2, em("官船陪跑", Font::Song) * 2);
    return std::max(em("踩准鼓点 ", Font::Song) * 2 + em(std::to_string(c.acc) + "%", Font::Song) * 2.6, c.solo ? 0.0 : em("全队齐桨 ", Font::Song) * 2 + em(std::to_string(c.sync), Font::Song) * 2.6 + em(" 次", Font::Song) * 2);
  };
  double cw = 0; int lines = 1;
  for (size_t i = 0; i < cols_.size(); i++) { cw += width(cols_[i]) + (i ? 4 : 0); lines = std::max(lines, cols_[i].pacer ? 1 : cols_[i].solo ? 2 : 3); }
  const double lw = std::max(em(title_, Font::Title) * 6.4, em(sub_, Font::Song) * 2.2), colH = 4.2 + 3.9 * lines, ch = std::max(10.34, colH), pw = std::max(62.0, lw + 5 + cw + 8.5), ph = ch + 2.6 + 0.5;
  const double x = (W - pw) / 2, y = H - 3 - ph, in = x + 4.25 + (pw - 8.5 - (lw + 5 + cw)) / 4, y0 = y + 1.65, mid = y0 + (ch - 10.34) / 2;
  panel(x, y, pw, ph, 2.4, 0.25, 0.55, 2, 6, 0.6, a);
  text(title_, in + lw / 2, mid + 3.52, 6.4, Font::Title, dim(titleColor_, a), 0.5);
  text(sub_, in + lw / 2, mid + 7.04 + 1.65, 2.2, Font::Song, rgb(RICE, a), 0.5);
  double cx = x + pw - 4.25 - (pw - 8.5 - (lw + 5 + cw)) / 4 - cw;
  for (const Col& c : cols_) {
    const double w = width(c), m = cx + w / 2, y1 = y0 + (ch - colH) / 2;
    text(c.name, m, y1 + 2.1, 2.8, Font::Song, dim(c.color, a), 0.5);
    // 一行里小字夹一个大数字：小、大、小三段拼起来居中，落在同一条基线上
    const auto line = [&](int i, const std::string& l, const std::string& big, const std::string& r) {
      const double wl = em(l, Font::Song) * 2, wb = em(big, Font::Song) * 2.6, wr = em(r, Font::Song) * 2, ly = y1 + 4.2 + 3.9 * i + 1.95; double p = m - (wl + wb + wr) / 2;
      if (!l.empty()) text(l, p, ly + 0.11, 2, Font::Song, rgb(RICE, a));
      p += wl; text(big, p, ly, 2.6, Font::Song, rgb(RICE2, a));
      p += wb; if (!r.empty()) text(r, p, ly + 0.11, 2, Font::Song, rgb(RICE, a));
    };
    if (c.pacer) text("官船陪跑", m, y1 + 4.2 + 1.5, 2, Font::Song, rgb(RICE, a), 0.5);
    else { line(0, "", std::to_string(c.strokes), " 桨"); line(1, "踩准鼓点 ", std::to_string(c.acc) + "%", ""); if (!c.solo) line(2, "全队齐桨 ", std::to_string(c.sync), " 次"); }
    cx += w + 4;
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
  lobby_.go(ph == Phase::Lobby, t); count_.go(!demo && (ph == Phase::Count || go), t); top_.go(!demo && (ph == Phase::Race || ph == Phase::Result), t); result_.go(!demo && ph == Phase::Result, t);
  const double soon = g.startsIn(); soon_.go(soon > 0, t); if (soon > 0) soonN_ = static_cast<int>(std::ceil(soon));
  mini_.go(demo && ph != Phase::Lobby, t); net_.go(net != 1, t); load_.go(load < 1, t);
  if (ph == Phase::Count || go) {
    static constexpr const char* CN[] = {"", "一", "二", "三"};
    const int left = static_cast<int>(std::ceil(-rel)); const std::string w = left > 0 ? CN[std::min(3, left)] : "划！";
    if (w != word_) { word_ = w; wordAt_ = t; }
  } else if (count_.at(t) <= 0) word_.clear();
  if (ph == Phase::Count) for (double& b : bar_) b = 0;

  if (!demo) pops(g, s, W, H, pxW / pxH); else pops_.clear();
  double a;
  if (!demo && (a = top_.at(t)) > 0.002) top(g, a, W, dt);
  if ((a = lobby_.at(t)) > 0.002) lobby(a, H, W);
  if (!demo && (a = count_.at(t)) > 0.002) count(g, a, W, H);
  if (!demo && (a = result_.at(t)) > 0.002 && !cols_.empty()) result(g, a, W, H);
  if ((a = mini_.at(t)) > 0.002) {
    const double w = 14.4, h = 18.7, x = W - 2.4 - w, y = H - 2.4 - h;
    panel(x, y, w, h, 1.2, 0.2, 0.5, 1, 3, 0.55, a);
    HudCmd c; c.kind = HudCmd::Kind::Qr; c.x = x + 1.2; c.y = y + 1.2; c.w = c.h = 12; c.radius = 0.6; c.fill = rgb(DEEP, a); c.fill2 = rgb(RICE2, a); c.qr = &qr_;
    out_.push_back(std::move(c));
    text("Scan to row", x + w / 2, y + 1.2 + 12.4 + 1.2, 1.8, Font::Song, rgb(GOLD, a), 0.5).spacing = 0.02;
    text(room_, x + w / 2, y + 1.2 + 12.4 + 3.3, 1.5, Font::Mono, rgb(RICE2, a), 0.5).spacing = 0.32;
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
  return out_;
}

} // namespace jmc
