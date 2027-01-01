// 大屏上的字和牌子：二维码、顶栏、倒数、鼓点圈、结果、飘字，同 index.html + style.css。
// 这里只排版：每帧给出一串绘制指令（从下到上），单位 rem = 屏宽的 1%（按 16:9，同网页），原点左上。
// Unreal 用 Slate 照着画；Tests/hud_shot.cpp 画成 SVG，没有引擎也能看、也能和网页逐项对。
#pragma once
#include "JmcGame.h"
#include "JmcDesk.h"
#include "JmcQr.h"
#include <functional>
#include <string>
#include <vector>

namespace jmc {

struct Rgba { double r = 1, g = 1, b = 1, a = 1; };      // sRGB 0..1，透明度没有预乘
Rgba rgb(unsigned hex, double a = 1);

enum class Font { Title, Song, Mono };                   // 毛笔（马善政）、宋体粗、等宽

struct HudCmd {
  enum class Kind {
    Box,      // 圆角矩形：x y w h radius；fill → fill2 从上到下渐变；border、borderW 往里描；shadow：下移、模糊、浓度
    Glow,     // 椭圆光斑：x y w h；中心 fill 往边上淡到 fill2
    Ring,     // 圆环：x y 圆心，w 外半径，borderW 线宽，fill 颜色，shadow 光晕
    Text,     // 一行字：x y 是锚点（竖直方向在行中间），align 0 左 0.5 中 1 右；size 字号；spacing 字距（em）；scale 绕字中心缩放
    Qr,       // 二维码：x y w 正方形（含四周 3 格留白），radius 圆角，fill 深色格，fill2 底
    Image     // Content/Data/art 里的一张图（text 是名字）：x y w h；只画它的 u0..u1、v0..v1 这一块（从左上往右下 0 到 1）；fill 乘上去的颜色和透明度
  } kind = Kind::Box;
  double x = 0, y = 0, w = 0, h = 0, radius = 0, borderW = 0, size = 0, align = 0, spacing = 0, scale = 1;
  double shadowY = 0, shadowBlur = 0, u0 = 0, u1 = 1, v0 = 0, v1 = 1;
  Rgba fill, fill2, border, shadow{0, 0, 0, 0};
  bool gradient = false;
  Font font = Font::Song;
  std::string text;
  const QrCode* qr = nullptr;
};

class Hud {
 public:
  struct Sizes { double w, h; };                         // 画面多大（rem）：16:9 是 100 × 56.25
  static Sizes sizes(double pxW, double pxH) { const double r = rem(pxW, pxH); return {pxW / r, pxH / r}; }
  static double rem(double pxW, double pxH) { return std::min(pxW / 100, pxH / 56.25); }

  Desk* desk = nullptr;
  void setPhone(const std::string& url, const std::string& room, const std::string& wifiQr, const std::string& wifiLabel);
  // 量字宽（单位 em）：Unreal 里给真字体的；不给就按「汉字 1、数字 0.56」估
  std::function<double(const std::string&, Font)> measure;
  // 这位桨手的头在哪（世界坐标）：Unreal 里给骨头的位置；不给就按座位估
  std::function<V3(int team, int seat)> head;

  void onEvents(const std::vector<Event>& ev, const Game& g);
  // debug：左下角的调试字；net：0 连线中 1 已连线 2 断线；load < 1 时盖一张载入的牌子
  const std::vector<HudCmd>& draw(const Game& g, const Stage& s, int net, const std::vector<std::string>& debug, double load, double pxW, double pxH);

 private:
  struct Fade { double from = 0, to = 0, t0 = -9, dur = 0.45; double at(double t) const; void go(double v, double t); };
  struct Pop { std::string text; Rgba color; double size, t0; int team, seat; };
  struct Col { bool pacer; int strokes, acc, sync; bool solo; };

  double em(const std::string& s, Font f) const;
  HudCmd& box(double x, double y, double w, double h, double r, Rgba fill);
  HudCmd& text(const std::string& s, double x, double y, double size, Font f, Rgba c, double align = 0);
  HudCmd& image(const char* name, double x, double y, double w, double h, double a, double light = 1);
  void panel(const Game& g, const Stage& s, double w, double h);
  void hanging(const QrCode& qr, double x, double y, double s, double t, double a);
  void lobby(double a, double H, double W);
  void top(const Game& g, double a, double W, double dt);
  void count(const Game& g, double a, double W, double H);
  void result(const Game& g, double a, double W, double H);
  void pops(const Game& g, const Stage& s, double W, double H, double aspect);

  std::vector<HudCmd> out_;
  QrCode qr_, wifi_;
  std::string room_, wifiLabel_, word_, sub_, winnerName_;
  const char* silk_ = ""; double wonAt_ = -99, wordAt_ = -9, last_ = -1, bar_[cfg::MAX_BOATS] = {};
  std::vector<Col> cols_;
  std::vector<Pop> pops_;
  Fade lobby_, count_, top_, result_, mini_, net_, load_, soon_; int soonN_ = 0;
  int race_ = -1;
  bool shown_ = false;
};

} // namespace jmc
