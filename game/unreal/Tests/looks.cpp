// 材质的样张：把 Tools/materials.py 里那段 HLSL 当 C++ 编译（clang 的向量类型），一行不改地跑，画出来看。先跑 python3 Tests/materials.py
// 用法：looks build/mat 出图目录 [balls|sky|lake|wall|head 文件...|check]（head 用 Tests/heads.py 跑）
#include "JmcApp.h"
#include "JmcWater.h"
#include "testing.h"
#include <mutex>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstring>
#include <map>
#include <memory>
#include <thread>
#pragma clang diagnostic ignored "-Wunused-variable"
#pragma clang diagnostic ignored "-Wunused-parameter"

namespace hl {                                                 // ---------- HLSL 的样子 ----------
typedef float float2 __attribute__((ext_vector_type(2))); typedef float float3 __attribute__((ext_vector_type(3))); typedef float float4 __attribute__((ext_vector_type(4)));
static float2 mk2(float a, float b) { float2 v = {a, b}; return v; }
static float3 mk3(float a, float b, float c) { float3 v = {a, b, c}; return v; }
static float3 mk3(float2 a, float c) { float3 v = {a.x, a.y, c}; return v; }
static float4 mk4(float a, float b, float c, float d) { float4 v = {a, b, c, d}; return v; }
#define float2(...) mk2(__VA_ARGS__)
#define float3(...) mk3(__VA_ARGS__)
#define float4(...) mk4(__VA_ARGS__)
template <class V> constexpr int N = sizeof(V) == 8 ? 2 : sizeof(V) == 32 ? 8 : 4;
#define EACH(name, expr) \
  static float name(float x) { return expr; } static float2 name(float2 v) { for (int i = 0; i < 2; i++) { const float x = v[i]; v[i] = expr; } return v; } \
  static float3 name(float3 v) { for (int i = 0; i < 3; i++) { const float x = v[i]; v[i] = expr; } return v; } static float4 name(float4 v) { for (int i = 0; i < 4; i++) { const float x = v[i]; v[i] = expr; } return v; }
EACH(sin, std::sin(x)) EACH(cos, std::cos(x)) EACH(exp, std::exp(x)) EACH(floor, std::floor(x)) EACH(frac, x - std::floor(x)) EACH(abs, std::fabs(x)) EACH(saturate, std::clamp(x, 0.f, 1.f)) EACH(sqrt, std::sqrt(x))
#define TWO(name, expr) \
  static float name(float a, float b) { return expr; } static float2 name(float2 p, float2 q) { float2 r; for (int i = 0; i < 2; i++) { const float a = p[i], b = q[i]; r[i] = expr; } return r; } static float3 name(float3 p, float3 q) { float3 r; for (int i = 0; i < 3; i++) { const float a = p[i], b = q[i]; r[i] = expr; } return r; } static float3 name(float3 p, float q) { return name(p, mk3(q, q, q)); } static float3 name(float p, float3 q) { return name(mk3(p, p, p), q); }
TWO(max, a > b ? a : b) TWO(min, a < b ? a : b) TWO(pow, std::pow(a, b)) TWO(step, b >= a ? 1.f : 0.f)
static float smoothstep(float a, float b, float x) { const float t = std::clamp((x - a) / (b - a), 0.f, 1.f); return t * t * (3 - 2 * t); }
static float lerp(float a, float b, float t) { return a + (b - a) * t; }
static float2 lerp(float2 a, float2 b, float t) { return a + (b - a) * t; }
static float3 lerp(float3 a, float3 b, float t) { return a + (b - a) * t; }
static float3 lerp(float3 a, float3 b, float3 t) { return a + (b - a) * t; }
static float clamp(float x, float a, float b) { return std::clamp(x, a, b); } typedef unsigned uint; static uint asuint(float x) { uint u; std::memcpy(&u, &x, 4); return u; } static float sign(float x) { return x > 0 ? 1.f : x < 0 ? -1.f : 0.f; } static float atan2(float a, float b) { return std::atan2(a, b); }
static float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; } static float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static float length(float2 a) { return std::sqrt(dot(a, a)); } static float length(float3 a) { return std::sqrt(dot(a, a)); }
static float3 normalize(float3 a) { return a / length(a); }
static float3 cross(float3 a, float3 b) { return a.yzx * b.zxy - a.zxy * b.yzx; }
struct float3x3 { float3 r[3]; }; static float3 mul(float3 v, const float3x3& m) { return v.x * m.r[0] + v.y * m.r[1] + v.z * m.r[2]; }
static const struct { int StateFrameIndexMod8; } View = {3}; struct Pix { float3x3 TangentToWorld; float TwoSidedSign = 1; float4 SvPosition = mk4(7, 9, 0, 1); }; static float3 TransformLocalVectorToWorld(const Pix&, float3 v) { return v; }

struct Texture2D { const jmc::WaterField* f = nullptr; }; typedef int SamplerState;
static float4 Texture2DSample(const Texture2D&, int, float2) { return mk4(.5f, .5f, .5f, 1); } static float4 Texture2DSampleGrad(const Texture2D&, int, float2, float2, float2) { return mk4(0, 0, 0, 0); }      // 水雾、烟的云团、衣服上的绣花：这里不画它们，编得过就行
static float4 Texture2DSampleLevel(const Texture2D& T, int, float2 u, float) {
  if (!T.f) return mk4(0, 0, 0, 0);
  using WF = jmc::WaterField; const float x = u.x * WF::NX - .5f, y = u.y * WF::NZ - .5f; const int i = int(std::floor(x)), j = int(std::floor(y)); const float a = x - float(i), b = y - float(j);
  const auto at = [&](int p, int q) { const WF::Texel& t = T.f->field()[size_t(std::clamp(q, 0, WF::NZ - 1) * WF::NX + std::clamp(p, 0, WF::NX - 1))]; return mk4(t.h, t.dx, t.dz, t.foam); };
  return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - b) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * b;
}
struct Img { int w = 0, h = 0, c = 3; std::vector<unsigned char> d; };
extern std::map<std::string, Img> IMG; extern const char* const* TEXN;
static float4 texel(const Img& I, float u, float v) { const float x = (u - std::floor(u)) * float(I.w), y = (v - std::floor(v)) * float(I.h); const int i = int(x) % I.w, j = int(y) % I.h, k = (i + 1) % I.w, l = (j + 1) % I.h; const float a = x - std::floor(x), b = y - std::floor(y); float4 r = mk4(0, 0, 0, 1); for (int c = 0; c < I.c; c++) { const auto q = [&](int p, int s) { return float(I.d[size_t((s * I.w + p) * I.c + c)]) / 255; }; r[c] = (q(i, j) * (1 - a) + q(k, j) * a) * (1 - b) + (q(i, l) * (1 - a) + q(k, l) * a) * b; } return r; }
static float3 dec(float4 c) { float3 r; for (int i = 0; i < 3; i++) r[i] = c[i] <= .04045f ? c[i] / 12.92f : std::pow((c[i] + .055f) / 1.055f, 2.4f); return r; }

static thread_local float3 CPNOW, CPX, CPY, HX, HY;              // 沿屏幕两个方向的变化：只有画人的时候填，别处是 0（和光线追踪里一样，褶子就不画）
static float3 DDX(float3 a) { return a.x == CPNOW.x && a.y == CPNOW.y && a.z == CPNOW.z ? CPX : HX; } static float3 DDY(float3 a) { return a.x == CPNOW.x && a.y == CPNOW.y && a.z == CPNOW.z ? CPY : HY; }
struct Env {                                                   // 一个像素：材质要的东西都从这里拿
  float3 vc, lp, wp, cp = mk3(0, 0, 0), n, v; float4 q = mk4(0, 0, 0, 1); float va, t, rnd, depth = 500, soft = 1, pi0 = 1, pi1 = 1, pi2 = 1, pi3 = 1; float2 uv; Pix pix; Texture2D field; std::map<std::string, float4> dyn;
  float4 noise(float perM) const { return vol(lp * (.01f * perM / 4) + rnd * 3.7f); } float4 qnoise(float perM) const { return vol(q.xyz * (perM / 4)); } float4 qnoise(float3 perM, int lod) const { return soft_(q.xyz * perM * .25f, lod); }
  static float4 soft_(float3 p, int lod) {                      // 同一块噪声缩小几级以后的样子（引擎里贴图自带的小图）：细碎的一层没了，只剩大起伏
    static std::map<int, std::vector<float4>> G; static std::mutex Lock; const int n = 128 >> lod, w = 1 << lod; const std::vector<float4>* V;
    { std::lock_guard<std::mutex> hold(Lock); std::vector<float4>& g = G[lod]; if (g.empty()) { const Img& I = IMG.at("Noise"); g.assign(size_t(n * n * n), mk4(0, 0, 0, 0)); for (int z = 0; z < 128; z++) for (int y = 0; y < 128; y++) for (int x = 0; x < 128; x++) { const unsigned char* t = &I.d[size_t(((z / 16) * 128 + y) * I.w + (z % 16) * 128 + x) * 4]; float4& o = g[size_t(((z / w) * n + y / w) * n + x / w)]; for (int c = 0; c < 4; c++) o[c] += float(t[c]) / 255 / float(w * w * w); } } V = &g; }
    int i[3], k[3]; float a[3]; for (int c = 0; c < 3; c++) { const float x = (p[c] - std::floor(p[c])) * float(n) - .5f, f = std::floor(x); i[c] = (int(f) + n) % n; k[c] = (i[c] + 1) % n; a[c] = x - f; }
    float4 r = mk4(0, 0, 0, 0); for (int q = 0; q < 8; q++) { const int x = q & 1 ? k[0] : i[0], y = q & 2 ? k[1] : i[1], z = q & 4 ? k[2] : i[2]; const float m = (q & 1 ? a[0] : 1 - a[0]) * (q & 2 ? a[1] : 1 - a[1]) * (q & 4 ? a[2] : 1 - a[2]); const float4& t = (*V)[size_t((z * n + y) * n + x)]; for (int c = 0; c < 4; c++) r[c] += t[c] * m; } return r; }
  float4 vol(float3 p) const {                                  // 128³ 的三维贴图，三个方向都首尾相接
    const Img& I = IMG.at("Noise"); int i[3], k[3]; float a[3]; for (int c = 0; c < 3; c++) { const float x = (p[c] - std::floor(p[c])) * 128 - .5f, f = std::floor(x); i[c] = (int(f) + 128) % 128; k[c] = (i[c] + 1) % 128; a[c] = x - f; }
    float4 r = mk4(0, 0, 0, 0); for (int q = 0; q < 8; q++) { const int x = q & 1 ? k[0] : i[0], y = q & 2 ? k[1] : i[1], z = q & 4 ? k[2] : i[2]; const float w = (q & 1 ? a[0] : 1 - a[0]) * (q & 2 ? a[1] : 1 - a[1]) * (q & 4 ? a[2] : 1 - a[2]); const unsigned char* t = &I.d[size_t(((z / 16) * 128 + y) * 2048 + (z % 16) * 128 + x) * 4]; r = r + mk4(t[0], t[1], t[2], t[3]) * (w / 255); } return r;
  }
  float3 tex(int i, float size) const { const Img& I = IMG.at(TEXN[i]); return dec(size > 0 ? texel(I, uv.x / size, uv.y / size) : texel(I, uv.x, uv.y)); }
  float3 mask(int i, float size) const { const Img& I = IMG.at(TEXN[i]); return (size > 0 ? texel(I, uv.x / size, uv.y / size) : texel(I, uv.x, uv.y)).xyz; }   // 粗糙度这类数，不解 sRGB
  float3 nor(int i, float size) const { const Img& I = IMG.at(TEXN[i]); return (size > 0 ? texel(I, uv.x / size, uv.y / size) : texel(I, uv.x, uv.y)).xyz * 2 - 1; }
  float3 flow(int i, float size, float a, float b) const { const std::string n = TEXN[i]; const float4 c = texel(IMG.at(n), (wp.x * .01f + a * t) / size, (wp.y * .01f + b * t) / size); return n == "WaterN" ? c.xyz * 2 - 1 : c.xyz; }
  float4 cloud(float s, float a, float b) const { const float3 d = -v; const float k = 1 / (std::max(d.z, 0.f) + .16f); return vol(mk3(d.x * k * s * .05f + a * t, d.y * k * s * .05f + b * t, .37f)); }
};
struct Out { float3 BaseColor = mk3(0, 0, 0), EmissiveColor = mk3(0, 0, 0), Normal = mk3(0, 0, 0), SubsurfaceColor = mk3(0, 0, 0); float Roughness = .5f, Metallic = 0, Specular = .5f, CustomData0 = 0, CustomData1 = 0, Opacity = 1, OpacityMask = 1; };
typedef float3 vec3;
struct Mat { const char *name, *kind, *model; Out (*shade)(const Env&); vec3 (*move)(const Env&); };
#include "mats.inc"
std::map<std::string, Img> IMG; const char* const* TEXN = TEX;
static const Mat& find(const char* n) { for (const Mat& m : MATS) if (!std::strcmp(m.name, n)) return m; std::abort(); }

static float3 film(float3 c) { c = c * 4.6f * .6f; float3 r; for (int i = 0; i < 3; i++) { const float x = std::max(c[i], 0.f), y = x * (2.51f * x + .03f) / (x * (2.43f * x + .59f) + .14f); r[i] = std::pow(std::clamp(y, 0.f, 1.f), 1 / 2.2f); } return r; }   // 曝光和 JmcScreen 里一样：2^2.2
struct Canvas { int w, h; std::vector<unsigned char> d; Canvas(int a, int b) : w(a), h(b), d(size_t(a * b * 3)) {} void put(int x, int y, float3 c) { for (int i = 0; i < 3; i++) d[size_t((y * w + x) * 3 + i)] = static_cast<unsigned char>(c[i] * 255 + .5f); } void save(const std::string& f) { std::FILE* o = std::fopen(f.c_str(), "wb"); std::fprintf(o, "P6 %d %d 255\n", w, h); std::fwrite(d.data(), 1, d.size(), o); std::fclose(o); } };
template <class F> static void rows(int h, F f) { std::vector<std::thread> T; std::atomic<int> at{0}; for (int k = 0; k < 10; k++) T.emplace_back([&] { for (int y; (y = at++) < h;) f(y); }); for (std::thread& t : T) t.join(); }
static float3 sky(float3 d, float t) { Env e; e.v = -d; e.t = t; return find("Lone_M_Sky").shade(e).EmissiveColor; }
// 一盏灯照一个点：GGX 高光、漫反射、清漆、薄处透光
static float3 light(const Out& o, const Mat& m, float3 n, float3 ng, float3 v, float3 l, float3 L) {
  const auto ggx = [&](float3 N0, float r, float3 f0) { const float3 h = normalize(v + l); const float nl = std::max(dot(N0, l), 0.f), nv = std::max(dot(N0, v), .02f), nh = std::max(dot(N0, h), 0.f), a = std::max(r * r, .003f), d = a * a / (3.14159f * std::pow(nh * nh * (a * a - 1) + 1, 2.f)), k = a / 2, g = nl / (nl * (1 - k) + k) * 1 / (nv * (1 - k) + k); return (f0 + (1 - f0) * std::pow(1 - std::max(dot(v, h), 0.f), 5.f)) * (d * g / 4); };
  const float nl = std::max(dot(n, l), 0.f); const float3 f0 = lerp(mk3(.08f, .08f, .08f) * o.Specular, o.BaseColor, o.Metallic); float3 c = o.BaseColor * (1 - o.Metallic) * (nl / 3.14159f) + ggx(n, std::clamp(o.Roughness, .04f, 1.f), f0) * (nl > 0 ? 1.f : 0.f);
  if (!std::strcmp(m.model, "CLEAR_COAT") && o.CustomData0 > 0) c = c + ggx(ng, std::max(o.CustomData1, .05f), mk3(.04f, .04f, .04f)) * (o.CustomData0 * (dot(ng, l) > 0 ? 1.f : 0.f));
  if (!std::strcmp(m.model, "CLOTH")) c = c + o.SubsurfaceColor * (o.CustomData0 * .12f * std::pow(1 - std::max(dot(n, v), 0.f), 2.5f) * std::max(dot(ng, l) * .5f + .5f, 0.f));
  if (!std::strcmp(m.model, "TWO_SIDED_FOLIAGE") || !std::strcmp(m.model, "SUBSURFACE")) c = c + o.SubsurfaceColor * (std::max(.35f - dot(n, l), 0.f) * .25f);
  return c * L;
}
static void balls(const std::string& dir) {                    // 每个材质一个球：竖棱（凸的亮、沟里暗）、一圈贴金、一格一格的色差
  const int S = 170, W = 10; std::vector<const Mat*> L; for (const Mat& m : MATS) if (std::strncmp(m.name, "Lone_", 5) || !std::strncmp(m.name, "Lone_M_D", 8) || !std::strncmp(m.name, "Lone_M_M", 8) || !std::strncmp(m.name, "Lone_M_S", 8)) if (std::strcmp(m.name, "Lone_M_Sky")) L.push_back(&m);
  const int H = int(L.size() + W - 1) / W; Canvas C(W * S, H * S); for (size_t i = 0; i < L.size(); i++) std::printf("%s%s", L[i]->name, (i + 1) % W ? " | " : "\n"); std::puts("");
  rows(H * S, [&](int y) { for (int x = 0; x < W * S; x++) {
    const size_t k = size_t(y / S * W + x / S); if (k >= L.size()) continue; const Mat& m = *L[k]; const float q = 1.12f, a = (float(x % S) + .5f) / S * 2 * q - q, b = q - (float(y % S) + .5f) / S * 2 * q, r2 = a * a + b * b; float3 col = mk3(.012f, .014f, .020f) * .4f;
    if (r2 < 1) {
      const float3 v = mk3(0, 1, 0), g = mk3(a, std::sqrt(1 - r2), b); const float th = std::atan2(g.x, g.y), ph = std::asin(g.z), w = std::cos(th * 14) * smoothstep(1.25f, .8f, std::fabs(ph)), dw = -14 * std::sin(th * 14) * smoothstep(1.25f, .8f, std::fabs(ph)); const float3 T = normalize(mk3(std::cos(th), -std::sin(th), 0)), B = cross(T, g); const bool flat = std::strstr("Wood OldWood Plaster Cobble Earth Grass Hill Stone Brick WetStone Bark Paper", std::strchr(m.name, '_') + 1); const float amp = flat ? .0f : .022f;
      Env e; e.n = normalize(g - T * (dw * amp / std::max(std::cos(ph), .3f))); e.v = v; e.lp = g * 50; e.wp = g * 50 + mk3(0, 0, 90); e.uv = mk2(th * .5f, -ph * .5f); e.pix.TangentToWorld = {{T, -B, e.n}}; e.t = 1.7f; e.rnd = .5f; e.vc = mk3(.5f + w * .28f * float(!flat), std::clamp(.42f - w * .42f * float(!flat), 0.f, 1.f), .5f + .4f * std::sin(std::floor(th * 14 / 3.14159f) * 3.7f + std::floor(ph * 5) * 5.1f)); e.va = std::fabs(ph - .55f) < .11f ? 1.f : 0.f; e.pi0 = .8f; e.pi1 = .85f; e.pi2 = 1; e.pi3 = .8f;
      e.dyn["Rip0"] = mk4(.02f, .03f, .12f, 1); e.dyn["Drum"] = mk4(0, 0, 0, 0); if (std::strstr(m.name, "People")) e.vc = mk3(.90f, .82f, .77f); if (std::strstr(m.name, "Mist") || std::strstr(m.name, "Smoke")) e.uv = mk2(a * .5f + .5f, b * .5f + .5f);
      const Out o = m.shade(e); const bool own = length(o.Normal) > .1f; const float3 n = own ? o.Normal : e.n;
      const float3 l1 = normalize(mk3(-.62f, .55f, .62f)), l2 = normalize(mk3(.8f, .1f, .5f)), l3 = normalize(mk3(.35f, -.8f, .2f)); col = o.EmissiveColor * o.Opacity + col * (1 - o.Opacity * float(!std::strcmp(m.kind, "Mist") || !std::strcmp(m.kind, "Smoke")));
      if (std::strcmp(m.model, "UNLIT")) { col = o.EmissiveColor + light(o, m, n, e.n, v, l1, mk3(1, .60f, .29f) * 1.5f) + light(o, m, n, e.n, v, l2, mk3(.5f, .62f, 1) * .25f) + light(o, m, n, e.n, v, l3, mk3(1, .5f, .2f) * .9f); const float3 r = n * (2 * dot(n, v)) - v; col = col + sky(r, 0) * lerp(mk3(.04f, .04f, .04f), o.BaseColor, o.Metallic) * (1 - o.Roughness) + o.BaseColor * mk3(.010f, .013f, .022f); }
    }
    C.put(x, y, film(col)); } });
  C.save(dir + "/balls.ppm");
}
static void wall(const std::string& dir) {                     // 一面店铺的格子窗，十三米长：上半幅是第 3 秒，下半幅是第 40 秒（人走动了）；再缩小四倍，就是从湖上看的样子
  const Mat& m = find("Town_Paper"); const int W = 1430, H = 300, S = 3; std::vector<float3> P(size_t(W * H * 2)); const auto r1 = [](float a) { a = std::sin(a * 12.9898f) * 43758.5453f; return a - std::floor(a); };
  rows(H * 2, [&](int y) { for (int x = 0; x < W; x++) { float3 sum = mk3(0, 0, 0); for (int k = 0; k < S * S; k++) {
    const float px = (float(x) + (float(k % S) + .5f) / S) / 110, z = (float(H - y % H) - (float(k / S) + .5f) / S) / 110, lw = .62f; const int leaf = int(px / lw); const float u = px - float(leaf) * lw, a = .052f, b = lw - .052f, lo = 1.0f, hi = 2.52f; float3 c = mk3(.050f, .006f, .003f);
    const float gu = (u - a) / .080f, gv = (z - lo) / .080f; const bool paper = u > a && u < b && z > lo && z < hi && gu - std::floor(gu) > .16f && gv - std::floor(gv) > .16f && int(px / 2.6f) * 2.6f + .16f < px;
    if (paper) { Env e; e.n = mk3(0, -1, 0); e.v = mk3(0, -1, 0); e.lp = e.wp = mk3(px * 100, 0, z * 100); e.uv = mk2(px, z); e.t = y < H ? 3.f : 40.f; e.rnd = 0; const float w = (u - a) / (b - a); e.vc = mk3(.5f, 0, std::clamp((.86f + .18f * r1(float(leaf))) * (.84f + .16f * std::sin(w * 3.14159f)), 0.f, 1.f)); c = m.shade(e).EmissiveColor; }
    sum = sum + c * (1.f / (S * S)); } P[size_t(y * W + x)] = sum; } });
  Canvas C(W, H * 2 + H / 2 + 20); for (int y = 0; y < H * 2; y++) for (int x = 0; x < W; x++) C.put(x, y, film(P[size_t(y * W + x)]));
  for (int y = 0; y < H / 2; y++) for (int x = 0; x < W / 4; x++) { float3 s = mk3(0, 0, 0); for (int k = 0; k < 16; k++) s = s + P[size_t((y * 4 + k / 4) * W + x * 4 + k % 4)] * (1.f / 16); C.put(x, H * 2 + 20 + y, film(s)); }
  C.save(dir + "/wall.ppm");
}
static void night(const std::string& dir) { Canvas C(1500, 620); rows(620, [&](int y) { for (int x = 0; x < 1500; x++) { const float a = (float(x) - 750) / 750 * .95f, b = (560 - float(y)) / 750 * .95f; C.put(x, y, film(sky(normalize(mk3(a + .25f, -1, b)), 40))); } }); C.save(dir + "/sky.ppm"); Canvas Z(420, 420); rows(420, [&](int y) { for (int x = 0; x < 420; x++) Z.put(x, y, film(sky(normalize(mk3(.25f + (float(x) - 210) / 210 * .024f, -1, .19f + (210 - float(y)) / 210 * .024f)), 40))); }); Z.save(dir + "/moon.ppm"); }

struct Head { int nv = 0, nt = 0; float who[8]; std::vector<float> v; std::vector<int> t; };   // 每个顶点 17 个数：位置 3、法线 3、头部坐标 3、第四套贴图坐标 2（颜色和部位）、空 2、u、离头发多远（不是皮肤的点：蓝）、v、槽
static void heads(const std::string& dir, char** f, int n) {   // 脸：正面、侧前各一张，光栅化 + 阴影图，三盏灯（暖主光、冷天光、灯笼的轮廓光）
  const int N = 17, W = 420, H = 520, COL = std::min(n, 6), ROWS = (n + COL - 1) / COL; Canvas C(COL * W, ROWS * H * 2); const int SS = 2;
  for (int k = 0; k < n; k++) {
    Head M; std::FILE* o = std::fopen(f[k], "rb"); if (!o || std::fread(&M.nv, 4, 2, o) != 2 || std::fread(M.who, 4, 8, o) != 8) std::abort(); M.v.resize(size_t(M.nv) * N); M.t.resize(size_t(M.nt) * 3); if (std::fread(M.v.data(), 4, M.v.size(), o) != M.v.size() || std::fread(M.t.data(), 4, M.t.size(), o) != M.t.size()) std::abort(); std::fclose(o);
    const auto ue = [](const float* p) { return mk3(p[0], p[2], p[1]); };                              // 网页坐标 → Unreal 的轴（米）
    const Mat* mats[6] = {&find("People_TeamMain"), &find("People_Cloth"), &find("People_HDPants"), &find("People_HDAccent"), &find("People_HDRest"), &find("People_Palette")};
    for (int view = 0; view < 2; view++) {
      static float LK[4] = {-.03f, 0, -.022f, .95f}; if (const char* s = std::getenv("LOOK")) (void)std::sscanf(s, "%f,%f,%f,%f", LK, LK + 1, LK + 2, LK + 3);      // LOOK=前,右,上,多远：不看脸，看身上（米，两眼中点为原点）
      const float yaw = view ? 1.15f : .30f, span = .5f * LK[3] / .95f; const float3 aim = mk3(LK[0], LK[1], LK[2]), eye = aim + mk3(std::cos(yaw), std::sin(yaw), .04f) * LK[3], F = normalize(aim - eye), R = normalize(cross(mk3(0, 0, 1), F)), U = cross(F, R);
      const auto raster = [&](int w, int h, auto place, auto shade) {                                  // place：点 → 屏幕 x y 深度；shade：画一个像素
        std::vector<float> z(size_t(w * h), 1e9f); std::vector<int> id(size_t(w * h), -1); std::vector<float2> bc(size_t(w * h));
        for (int t = 0; t < M.nt; t++) { float3 p[3]; for (int i = 0; i < 3; i++) p[i] = place(ue(&M.v[size_t(M.t[size_t(t * 3 + i)]) * N])); const float ar = (p[1].x - p[0].x) * (p[2].y - p[0].y) - (p[2].x - p[0].x) * (p[1].y - p[0].y); if (std::fabs(ar) < 1e-9f) continue;
          const int x0 = std::max(0, int(std::min({p[0].x, p[1].x, p[2].x}))), x1 = std::min(w - 1, int(std::max({p[0].x, p[1].x, p[2].x})) + 1), y0 = std::max(0, int(std::min({p[0].y, p[1].y, p[2].y}))), y1 = std::min(h - 1, int(std::max({p[0].y, p[1].y, p[2].y})) + 1);
          for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { const float px = float(x) + .5f, py = float(y) + .5f, a = ((p[1].x - px) * (p[2].y - py) - (p[2].x - px) * (p[1].y - py)) / ar, b = ((p[2].x - px) * (p[0].y - py) - (p[0].x - px) * (p[2].y - py)) / ar, c = 1 - a - b; if (a < 0 || b < 0 || c < 0) continue; const float q = a * p[0].z + b * p[1].z + c * p[2].z; const size_t g = size_t(y * w + x); if (q < z[g]) { z[g] = q; id[g] = t; bc[g] = mk2(a, b); } } }
        shade(z, id, bc); };
      const float3 L[3] = {normalize(mk3(.75f, -.62f, .50f)), normalize(mk3(.55f, .75f, .45f)), normalize(mk3(-.75f, .35f, .30f))}, I[3] = {mk3(1, .72f, .46f) * 1.05f, mk3(.50f, .62f, 1) * .30f, mk3(1, .46f, .18f) * 1.3f}; const int SM = 1024; std::vector<float> sh[3];
      const auto lit = [&](int l, float3 p) { const float3 X = normalize(cross(mk3(0, 0, 1), L[l])), Y = cross(L[l], X); return mk3((dot(p - aim, X) / span + .5f) * SM, (dot(p - aim, Y) / span + .5f) * SM, -dot(p, L[l])); };
      for (int l = 0; l < 3; l++) raster(SM, SM, [&](float3 p) { return lit(l, p); }, [&](std::vector<float>& z, std::vector<int>&, std::vector<float2>&) { sh[l] = z; });
      const int w = W * SS, h = H * SS; const float fov = 2.55f; std::vector<float3> img(size_t(w * h));
      const auto eyes = [&](float3 p) { const float3 d = p - eye; const float q = dot(d, F); return mk3((dot(d, R) / q * fov + .5f) * float(w), (.5f - dot(d, U) / q * fov * float(w) / float(h)) * float(h), q); };
      raster(w, h, eyes, [&](std::vector<float>& z, std::vector<int>& id, std::vector<float2>& bc) {
        rows(h, [&](int y) { for (int x = 0; x < w; x++) { const size_t g = size_t(y * w + x); if (id[g] < 0) { img[g] = mk3(.010f, .012f, .018f); continue; } const float* v[3]; for (int i = 0; i < 3; i++) v[i] = &M.v[size_t(M.t[size_t(id[g] * 3 + i)]) * N]; const float a = bc[g].x, b = bc[g].y, c = 1 - a - b; float s[N]; for (int i = 0; i < N; i++) s[i] = a * v[0][i] + b * v[1][i] + c * v[2][i];
          const float3 P = ue(s); Env e; e.n = normalize(ue(s + 3)); e.v = normalize(eye - P); if (dot(e.n, e.v) < -.15f) { e.pix.TwoSidedSign = -1; } e.q = mk4(s[6], s[7], s[8], s[14]); e.vc = unpack(mk2(s[9], s[10]), mk2(s[8], s[14]), e.va); e.uv = mk2(s[13], s[15]); e.depth = z[g] * 100; e.t = .9f; const float3 T0 = normalize(cross(mk3(0, 0, 1), e.n)); e.pix.TangentToWorld = {{T0, cross(e.n, T0), e.n}}; e.lp = P * 100; e.cp = (P - eye) * 100;
          { float3 a[3], u[3], m[3]; for (int i = 0; i < 3; i++) { u[i] = ue(v[i]); a[i] = eyes(u[i]); m[i] = mk3(v[i][6], v[i][7], v[i][8]); } const float x1 = a[1].x - a[0].x, y1 = a[1].y - a[0].y, x2 = a[2].x - a[0].x, y2 = a[2].y - a[0].y, D = x1 * y2 - x2 * y1, k = std::fabs(D) > 1e-9f ? 1 / D : 0;      // 三角形里一像素走多远
            const auto dx = [&](const float3* q) { return ((q[1] - q[0]) * y2 - (q[2] - q[0]) * y1) * k; }; const auto dy = [&](const float3* q) { return ((q[2] - q[0]) * x1 - (q[1] - q[0]) * x2) * k; }; CPNOW = e.cp; CPX = dx(u) * 100; CPY = dy(u) * 100; HX = dx(m); HY = dy(m); }
          e.dyn["C0"] = mk4(.62f, .10f, .06f, M.who[0]); e.dyn["C1"] = mk4(.05f, .09f, .20f, M.who[7]); e.dyn["C2"] = mk4(.55f, .36f, .10f, M.who[1]); e.dyn["Who"] = mk4(M.who[2], M.who[3], M.who[4], M.who[5]); // Same hat and silk flags as JmcScreen::Dress.
          e.dyn["Hat"] = e.dyn["Wear"] = mk4(float(int(M.who[6]) & 1), float(int(M.who[6]) >> 1), 0, 0);
          const Out r = mats[int(v[0][16] + .5f)]->shade(e); const float3 n = r.Normal; const bool skin = !std::strcmp(mats[int(v[0][16] + .5f)]->model, "SUBSURFACE_PROFILE"); float3 col = r.BaseColor * mk3(.020f, .024f, .034f);
          for (int l = 0; l < 3; l++) { const float3 q = lit(l, P + e.n * .0016f); float lit01 = 0; for (int j = -2; j <= 2; j++) for (int i = -2; i <= 2; i++) { const int sx = std::clamp(int(q.x) + i, 0, SM - 1), sy = std::clamp(int(q.y) + j, 0, SM - 1); lit01 += q.z < sh[l][size_t(sy * SM + sx)] + .0022f ? .04f : 0.f; }
            const float nl = dot(n, L[l]), k2 = skin ? r.Opacity : 0; const float3 w3 = mk3(.37f, .235f, .17f) * k2; float3 wrap; for (int i = 0; i < 3; i++) wrap[i] = std::clamp((nl + w3[i]) / (1 + w3[i]), 0.f, 1.f); const float3 hv = normalize(e.v + L[l]); const auto spec = [&](float rough) { const float al = std::max(rough * rough, .003f), nh = std::max(dot(n, hv), 0.f), D = al * al / (3.14159f * std::pow(nh * nh * (al * al - 1) + 1, 2.f)), kk = al / 2, nlp = std::max(nl, 0.f), nv = std::max(dot(n, e.v), .05f); return D / (4 * (nlp * (1 - kk) + kk) * (nv * (1 - kk) + kk)); };
            const float fr = .08f * r.Specular, F1 = fr + (1 - fr) * std::pow(1 - std::max(dot(e.v, hv), 0.f), 5.f), S = k2 > 0 ? .85f * spec(r.Roughness) + .15f * spec(r.Roughness * .6f) : spec(std::max(r.Roughness, .05f)); col = col + I[l] * (r.BaseColor * wrap / 3.14159f + mk3(F1, F1, F1) * (S * std::max(nl, 0.f))) * lit01; }
          img[g] = col; } }); });
      for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float3 c = mk3(0, 0, 0); for (int j = 0; j < SS; j++) for (int i = 0; i < SS; i++) c = c + film(img[size_t((y * SS + j) * w + x * SS + i)] * .95f); C.put(k % COL * W + x, k / COL * H * 2 + view * H + y, c / float(SS * SS)); }
    } }
  C.save(dir + "/heads.ppm");
}

static jmc::App* race(jmc::WaterField& w, double secs, double& t) { jmc::App* app = new jmc::App({"T", 2, 0.5, 0, "", "", "", true, 48000, 3}, jmc::Venue{}, nullptr, [] { return 0.0; }); t = 10; while (app->game().phase() != jmc::Phase::Race) { t += 1 / 60.0; app->frame(t); } for (int i = 0; i < int(60 * secs); i++) { t += 1 / 60.0; app->frame(t); w.update(app->stage(), 1 / 60.0); } return app; }
static void fill(Env& e, const jmc::Stage& s, const jmc::WaterField& w) {   // 和 JmcScreen::UpdateWater 给的一样
  using WF = jmc::WaterField; e.field.f = &w; e.dyn["Rect"] = mk4(float(w.x0() * 100), float(WF::Z0 * 100), float(1 / (WF::NX * WF::CELL * 100)), float(1 / (WF::NZ * WF::CELL * 100)));
  for (int i = 0; i < s.boats(); i++) { const jmc::HullCut h = jmc::hullCut(s.boat(i)); const char k = char('0' + i); e.dyn[std::string("Boat") + k] = mk4(float(h.x * 100), float(h.z * 100), float(h.yaw), 1); e.dyn[std::string("Tip") + k] = mk4(float(h.y), float(h.rise), float(h.bank), 0); }
}
static void lake(const std::string& dir) {                     // 湖面：真的一场比赛划到第 9 秒，从岸这边看两条船；倒影 = 夜空 + 对岸一排灯笼。船身只画水线以上的外形，看水有没有挖准
  jmc::WaterField w; double t; std::unique_ptr<jmc::App> app(race(w, 9, t)); const jmc::Stage& s = app->stage(); Env base; fill(base, s, w); const Mat& M = find("Lone_M_Lake"); const jmc::Boat& b0 = s.boat(0);
  const float3 eye = mk3(float(b0.pos.x) * 100 - 750, 1500, 330), aim = mk3(float(b0.pos.x) * 100 - 100, float(b0.pos.z + 3) * 100, 0), f = normalize(aim - eye), r = normalize(cross(mk3(0, 0, 1), f)) * -1.f, u = cross(r, f) * 1.f; const float3 up = u.z > 0 ? u : -u;
  std::vector<float3> lamp; for (float x = -60; x < 200; x += 3.1f) { lamp.push_back(mk3(x * 100, -2700, 330 + 60 * std::sin(x))); lamp.push_back(mk3(x * 100 + 90, -3150, 420 + 90 * std::sin(x * 1.7f))); }
  const auto seen = [&](float3 o, float3 d, float blur) { float3 c = sky(d, 40); if (d.y < 0) { const float q = (-2650 - o.y) / d.y, z = o.z + d.z * q; if (z < 104) c = mk3(.010f, .009f, .008f); else { const float x = o.x + d.x * q, h = 620 + 260 * std::sin(std::floor(x / 900) * 2.3f); if (z < h) c = mk3(.004f, .004f, .005f) + (std::fabs(z - 260) < 75 && x - std::floor(x / 300) * 300 > 90 ? mk3(1, .45f, .12f) * .5f : mk3(0, 0, 0)); } } for (const float3& L : lamp) { const float3 q = L - o; const float k = dot(q, d); if (k < 0) continue; const float m = length(q - d * k), R = 19 + k * blur; if (m < R * 2.5f) c = c + mk3(1, .22f, .05f) * (1.6f * std::exp(-m * m / (R * R)) * (19 * 19) / (R * R)); } return c; };
  const int W = 1500, H = 700; Canvas C(W, H); rows(H, [&](int y) { for (int x = 0; x < W; x++) { float3 sum = mk3(0, 0, 0); for (int q = 0; q < 4; q++) {
    const float a = (float(x) + (q & 1 ? .75f : .25f) - W / 2.f) / (W / 2.f) * .72f, c = (H / 2.f - float(y) - (q & 2 ? .75f : .25f)) / (W / 2.f) * .72f; const float3 d = normalize(f + r * a + up * c); float3 col;
    if (d.z > -.002f) col = seen(eye, d, .0004f); else {
      float k = -eye.z / d.z; Env e = base; e.t = 40; for (int i = 0; i < 4; i++) { e.wp = eye + d * k; k = (M.move(e).z - eye.z) / d.z; } e.wp = eye + d * k; e.v = -d; e.depth = k; const Out o = M.shade(e);
      if (o.OpacityMask < .5f) col = mk3(.10f, .055f, .03f); else { const float3 n = o.Normal, R = d - n * (2 * dot(d, n)); const float F = .02f + .98f * std::pow(1 - std::max(dot(n, -d), 0.f), 5.f); const float3 R2 = R.z < .01f ? normalize(mk3(R.x, R.y, .01f)) : R; col = seen(e.wp, R2, .004f) * F + mk3(.0012f, .0024f, .0028f) * (1 - F); col = lerp(col, o.BaseColor * .05f, o.Opacity); }
      for (int i = 0; i < s.boats(); i++) { const jmc::HullCut h = jmc::hullCut(s.boat(i)); const float dx = e.wp.x / 100 - float(h.x), dy = e.wp.y / 100 - float(h.z), ca = std::cos(float(h.yaw)), sa = std::sin(float(h.yaw)), A = dx * ca - dy * sa, B = dx * sa + dy * ca, U = A / 12 + .5f; if (U > 0 && U < 1) { const float hb = .66f * std::pow(std::max(.03f, std::sin(3.14159f * U)), .55f); if (std::fabs(std::fabs(B) - hb) < .02f) col = mk3(.35f, .03f, .015f); } }
    } sum = sum + col * .25f; } C.put(x, y, film(sum)); } });
  C.save(dir + "/lake.ppm");
}
static void check() {                                          // 数字上的检查：每个材质的输出都在合理范围；船舱里的水挖掉、船外的不动；旗、柳条摆得不过分
  int bad = 0; for (const Mat& m : MATS) { float lo = 9, hi = -9; bool ok = true; for (int i = 0; i < 4000; i++) { const auto h = [&](int k) { return float((unsigned(i * 7919 + k * 104729) * 2654435761u >> 8) & 0xffff) / 65535.f; }; Env e; e.vc = mk3(h(1), h(2), h(3)); e.va = h(4); e.lp = mk3(h(5) * 700 - 350, h(6) * 100 - 50, h(7) * 400 - 100); e.wp = e.lp; e.n = normalize(mk3(h(8) - .5f, h(9) - .5f, h(10) + .01f)); e.v = normalize(mk3(h(11) - .5f, h(12) - .5f, h(13) + .01f)); e.uv = mk2(h(14) * 4, h(15) * 4); e.t = h(16) * 900; e.rnd = h(17); const float3 T = normalize(cross(e.n, mk3(.3f, .9f, .1f))); e.pix.TangentToWorld = {{T, cross(e.n, T), e.n}};
      const Out o = m.shade(e); for (int c = 0; c < 3; c++) { lo = std::min({lo, o.BaseColor[c], o.EmissiveColor[c], o.SubsurfaceColor[c]}); hi = std::max(hi, o.BaseColor[c]); ok = ok && std::isfinite(o.BaseColor[c]) && std::isfinite(o.EmissiveColor[c]) && std::isfinite(o.Normal[c]); } const float nl = length(o.Normal); ok = ok && o.Roughness >= 0 && o.Roughness <= 1.001f && o.Metallic >= 0 && o.Metallic <= 1.001f && o.CustomData0 >= -.001f && o.CustomData0 <= 1.001f && o.Opacity >= 0 && o.Opacity <= 1.001f && (nl < .001f || std::fabs(nl - 1) < .01f) && (nl < .001f || std::strcmp(m.kind, "Lake") == 0 || dot(o.Normal, e.n) > -.2f); }
    if (!ok || lo < 0 || hi > 1.6f) { bad++; std::printf("  %s：最小 %.3f，颜色最大 %.2f %s\n", m.name, double(lo), double(hi), ok ? "" : "有越界的数"); } }
  OK("材质：每个材质随便给什么输入，颜色、粗糙度、法线都在范围里", bad == 0, "%d 个不对", bad);
  jmc::WaterField w; double t; std::unique_ptr<jmc::App> app(race(w, 6, t)); int in = 0, wrong = 0, out = 0, leak = 0; const Mat& L = find("Lone_M_Lake");
  for (int f = 0; f < 40; f++) { for (int i = 0; i < 9; i++) { t += 1 / 60.0; app->frame(t); w.update(app->stage(), 1 / 60.0); } Env e; fill(e, app->stage(), w); e.t = 1; e.v = mk3(0, 0, 1); for (int b = 0; b < 2; b++) { const jmc::Boat& B = app->stage().boat(b); for (int i = 0; i < 300; i++) { const double a = -5.2 + 10.4 * ((i * 37) % 300) / 300.0, U = a / 12 + .5, n = std::sin(jmc::kPi * U), hb = .66 * std::pow(std::max(.03, n), .55), top = .34 + .46 * std::pow(std::fabs(2 * U - 1), 4), dep = .08 + .46 * std::pow(n, .4); const double sg = i & 1 ? 1 : -1;
      for (const double y : {.05, .18, .32, .45, .55, .62, .72, 1.1}) { double lev = 0; jmc::V3 q; for (int it = 0; it < 6; it++) { q = B.local({a, lev, sg * y}); lev += w.height(q.x, q.z) - q.y; }
        const double shell = y < hb ? top - dep * std::pow(1 - y * y / hb / hb, .375) : 9, over = lev - shell; e.wp = mk3(float(q.x * 100), float(q.z * 100), 0); const bool cut = L.shade(e).OpacityMask < .5f; const double z = std::pow(jmc::clampd((top - lev) / dep, 0, 1), 1 / .75), wl = hb * std::sqrt(std::max(0.0, 1 - z * z));   // 水线处船壳半宽；木头厚 3.6 厘米，藏在木头里的不算
        if (y < wl - .030) { in++; wrong += !cut; } else if (over < -.004) { out++; leak += cut; } } } } }
  OK("湖面：比赛里船舱内的水都挖掉了", in > 10000 && wrong == 0, "%d 处里 %d 处还有水", in, wrong); OK("湖面：船壳外头的水没被挖掉", out > 10000 && leak == 0, "%d 处里 %d 处漏了", out, leak);
  for (const auto& [n, cm] : std::map<const char*, float>{{"Town_Flag", 30}, {"Boat_Team", 22}, {"Town_Leaf", 60}}) { float far = 0, tied = 0; for (int i = 0; i < 4000; i++) { Env e; e.t = float(i) * .037f; e.rnd = float(i % 7) / 7; e.lp = mk3(float(i % 160), 0, -float(i % 90)); e.va = float(i % 11) / 11; e.vc = mk3(.5f, 1, .5f); far = std::max(far, length(find(n).move(e))); e.vc = mk3(.5f, 0, .5f); tied = std::max(tied, length(find(n).move(e))); } char b[120]; std::snprintf(b, sizeof b, "风：%s 拴着的一头不动，飘着的一头也不过分", n); OK(b, tied < .001f && far > 4 && far < cm, "最远 %.1f 厘米", double(far)); }
}
} // namespace hl
int main(int argc, char** argv) {
  const std::string in = argc > 1 ? argv[1] : "build/mat", out = argc > 2 ? argv[2] : ".", what = argc > 3 ? argv[3] : "check"; std::vector<std::string> T(std::begin(hl::TEX), std::end(hl::TEX)); T.push_back("Noise");
  for (const std::string& n : T) { hl::Img I; if (n == "Noise") { I.w = 2048; I.h = 1024; I.c = 4; } else I.w = I.h = 1024; I.d.resize(size_t(I.w * I.h * I.c)); std::FILE* f = std::fopen((in + "/" + n + ".rgb").c_str(), "rb"); if (!f || std::fread(I.d.data(), 1, I.d.size(), f) != I.d.size()) { std::printf("缺贴图 %s\n", n.c_str()); return 1; } std::fclose(f); hl::IMG[n] = std::move(I); }
  if (what == "balls") hl::balls(out); else if (what == "sky") hl::night(out); else if (what == "wall") hl::wall(out); else if (what == "lake") hl::lake(out); else if (what == "head") hl::heads(out, argv + 4, argc - 4); else { hl::check(); return finish(); } return 0;
}
