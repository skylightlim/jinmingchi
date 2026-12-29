// 镜头看不看得见看客的脸：真的跑导播和看客，拿 Import/Mesh 里真的模型去挡视线；再看灯杆、旗杆有没有插在人身子里
#include "JmcCrowd.h"
#include "JmcGame.h"
#include "testing.h"
#include <cstring>
#include <map>
#include <memory>
#include <chrono>
using namespace jmc;
struct F3 { float x, y, z; };
static F3 operator-(F3 a, F3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static float at(const F3& a, int k) { return (&a.x)[k]; }
struct Box { float lo[3] = {1e30f, 1e30f, 1e30f}, hi[3] = {-1e30f, -1e30f, -1e30f}; void add(F3 p) { for (int k = 0; k < 3; k++) { lo[k] = std::min(lo[k], at(p, k)); hi[k] = std::max(hi[k], at(p, k)); } } void add(const Box& b) { for (int k = 0; k < 3; k++) { lo[k] = std::min(lo[k], b.lo[k]); hi[k] = std::max(hi[k], b.hi[k]); } }
  float area() const { const float a = hi[0] - lo[0], b = hi[1] - lo[1], c = hi[2] - lo[2]; return a < 0 ? 0 : a * b + b * c + c * a; } };
struct Node { Box b; int first, n; };                       // n > 0：叶子；n == 0：first、first + 1 是两个孩子
struct Tree { std::vector<Node> node; std::vector<int> id;
  void build(const std::vector<Box>& B, int leaf) {
    id.resize(B.size()); for (size_t i = 0; i < id.size(); i++) id[i] = int(i); std::vector<F3> c(B.size()); for (size_t i = 0; i < B.size(); i++) c[i] = {(B[i].lo[0] + B[i].hi[0]) / 2, (B[i].lo[1] + B[i].hi[1]) / 2, (B[i].lo[2] + B[i].hi[2]) / 2};
    node.clear(); node.reserve(B.size()); node.push_back({{}, 0, int(id.size())}); std::vector<int> todo{0};
    while (!todo.empty()) { const int at_ = todo.back(); todo.pop_back(); Node q = node[size_t(at_)]; Box cb; q.b = {}; for (int i = q.first; i < q.first + q.n; i++) { q.b.add(B[size_t(id[size_t(i)])]); cb.add(c[size_t(id[size_t(i)])]); }
      node[size_t(at_)].b = q.b; if (q.n <= leaf) continue;
      constexpr int K = 12; int bk = -1, bs = 0; float best = 1e30f;
      for (int k = 0; k < 3; k++) { const float w = cb.hi[k] - cb.lo[k]; if (w <= 0) continue; Box bb[K]; int cnt[K] = {}; for (int i = q.first; i < q.first + q.n; i++) { const int j = std::min(K - 1, int((at(c[size_t(id[size_t(i)])], k) - cb.lo[k]) / w * K)); bb[j].add(B[size_t(id[size_t(i)])]); cnt[j]++; }
        float ra[K]; int rn[K]; Box r; int n = 0; for (int j = K - 1; j > 0; j--) { r.add(bb[j]); n += cnt[j]; ra[j] = r.area(); rn[j] = n; } Box l; n = 0; for (int j = 0; j < K - 1; j++) { l.add(bb[j]); n += cnt[j]; if (!n || !rn[j + 1]) continue; const float s = l.area() * float(n) + ra[j + 1] * float(rn[j + 1]); if (s < best) { best = s; bk = k; bs = j + 1; } } }
      int m = q.first + q.n / 2; if (bk >= 0) { const float w = cb.hi[bk] - cb.lo[bk]; m = int(std::partition(id.begin() + q.first, id.begin() + q.first + q.n, [&](int i) { return std::min(K - 1, int((at(c[size_t(i)], bk) - cb.lo[bk]) / w * K)) < bs; }) - id.begin()); }
      const int kid = int(node.size()); node.push_back({{}, q.first, m - q.first}); node.push_back({{}, m, q.first + q.n - m}); node[size_t(at_)].first = kid; node[size_t(at_)].n = 0; todo.push_back(kid); todo.push_back(kid + 1); }
  }
  template <class Fn> void ray(const float* o, const float* inv, float& tmax, Fn&& leaf) const { if (node.empty()) return; int st[96], n = 0; st[n++] = 0;
    const auto in = [&](const Box& b, float& t0) { float a = 0, z = tmax; for (int k = 0; k < 3; k++) { float p = (b.lo[k] - o[k]) * inv[k], q = (b.hi[k] - o[k]) * inv[k]; if (p > q) std::swap(p, q); a = std::max(a, p); z = std::min(z, q); } t0 = a; return a <= z; };
    float t; if (!in(node[0].b, t)) return;
    while (n) { const Node& q = node[size_t(st[--n])]; float t0; if (!in(q.b, t0)) continue; if (q.n) { for (int i = q.first; i < q.first + q.n; i++) leaf(id[size_t(i)]); continue; }
      float a, b; const bool ha = in(node[size_t(q.first)].b, a), hb = in(node[size_t(q.first) + 1].b, b); if (ha && hb) { const int far = a < b; st[n++] = q.first + far; st[n++] = q.first + 1 - far; } else if (ha) st[n++] = q.first; else if (hb) st[n++] = q.first + 1; } }
};
struct Mesh { std::string name; std::vector<F3> t; Tree tree; Box box; bool ready = false; };
static std::string MESH;
static void load(Mesh& m) {
  m.ready = true; const std::string b = slurp(MESH + m.name + ".glb"); if (b.size() < 28) { std::fprintf(stderr, "没有模型 %s\n", m.name.c_str()); return; }
  uint32_t n; std::memcpy(&n, &b[12], 4); Json J; Json::parse(&b[20], n, J); const char* bin = &b[28 + n]; const auto off = [&](const Json& a) { return size_t(J["bufferViews"].items()[size_t(a["bufferView"].num())]["byteOffset"].num()) + size_t(a["byteOffset"].num()); };
  for (const Json& p : J["meshes"].items()[0]["primitives"].items()) { const Json &A = J["accessors"].items()[size_t(p["attributes"]["POSITION"].num())], &I = J["accessors"].items()[size_t(p["indices"].num())]; const char *v = bin + off(A), *ix = bin + off(I); const bool wide = I["componentType"].num() == 5125; const size_t cnt = size_t(I["count"].num());
    for (size_t i = 0; i + 2 < cnt; i += 3) for (size_t k = 0; k < 3; k++) { uint32_t j = 0; std::memcpy(&j, ix + (i + k) * (wide ? 4 : 2), wide ? 4 : 2); F3 q; std::memcpy(&q, v + j * 12, 12); m.t.push_back(q); } }
  std::vector<Box> B(m.t.size() / 3); for (size_t i = 0; i < B.size(); i++) for (size_t k = 0; k < 3; k++) B[i].add(m.t[i * 3 + k]); m.tree.build(B, 4); std::vector<F3> t(m.t.size()); for (size_t i = 0; i < m.tree.id.size(); i++) { for (size_t k = 0; k < 3; k++) t[i * 3 + k] = m.t[size_t(m.tree.id[i]) * 3 + k]; m.tree.id[i] = int(i); } m.t.swap(t);
}
struct Inst { int kind, no; Quat q; V3 at, s; };
static std::map<std::string, Mesh> STORE;
struct World3 { std::vector<Mesh> mesh; ~World3() { for (Mesh& m : mesh) if (m.ready) STORE[m.name] = std::move(m); } std::vector<Inst> inst; Tree top; std::vector<Box> box;
  World3(const std::string& root, const std::string& scene) {
    const std::string s = slurp(scene); Json J; if (!Json::parse(s.data(), s.size(), J)) { std::fprintf(stderr, "读不到 %s\n", scene.c_str()); std::exit(2); }
    for (const Json& m : J["meshes"].items()) { const std::string n = m["name"].str(); if (n == "Plain" || n == "Hills" || n.rfind("Ground", 0) == 0) continue; mesh.push_back({}); if (STORE.count(n)) mesh.back() = std::move(STORE[n]); mesh.back().name = n; const std::string t = slurp(MESH + n + ".json"); Json K; Json::parse(t.data(), t.size(), K); double lo[3], hi[3]; for (size_t k = 0; k < 3; k++) { lo[k] = K["lo"].items()[k].num(); hi[k] = K["hi"].items()[k].num(); }
      int no = 0; for (const Json& a : m["at"].items()) { const auto& v = a.items(); Inst i{int(mesh.size()) - 1, no++, Quat{v[3].num(), v[4].num(), v[5].num(), v[6].num()}.norm(), {v[0].num(), v[1].num(), v[2].num()}, v.size() >= 10 ? V3{v[7].num(), v[8].num(), v[9].num()} : V3{v[7].num(), v[7].num(), v[7].num()}}; Box b;
        for (int c = 0; c < 8; c++) { const V3 p = i.at + i.q.rotate({(c & 1 ? hi : lo)[0] * i.s.x, (c & 2 ? hi : lo)[1] * i.s.y, (c & 4 ? hi : lo)[2] * i.s.z}); b.add(F3{float(p.x), float(p.y), float(p.z)}); } inst.push_back(i); box.push_back(b); } }
    top.build(box, 2); (void)root; }
  // o 到 o + d·len 之间最先碰到什么；没有 = −1
  int hit(const V3& o, const V3& d, double len, double* dist = nullptr) {
    const auto inv = [](double v) { return float(1 / (std::fabs(v) < 1e-9 ? 1e-9 : v)); }; const float O[3] = {float(o.x), float(o.y), float(o.z)}, N[3] = {inv(d.x), inv(d.y), inv(d.z)}; float T = float(len); int who = -1;
    top.ray(O, N, T, [&](int k) { const Inst& i = inst[size_t(k)]; Mesh& m = mesh[size_t(i.kind)]; if (!m.ready) load(m);
      const V3 p = i.q.conj().rotate(o - i.at), e = i.q.conj().rotate(d); const F3 q{float(p.x / i.s.x), float(p.y / i.s.y), float(p.z / i.s.z)}, r{float(e.x / i.s.x), float(e.y / i.s.y), float(e.z / i.s.z)}; const float Q[3] = {q.x, q.y, q.z}, V[3] = {inv(double(r.x)), inv(double(r.y)), inv(double(r.z))};
      m.tree.ray(Q, V, T, [&](int t) { const F3 &a = m.t[size_t(t) * 3], e1 = m.t[size_t(t) * 3 + 1] - a, e2 = m.t[size_t(t) * 3 + 2] - a; const F3 h{r.y * e2.z - r.z * e2.y, r.z * e2.x - r.x * e2.z, r.x * e2.y - r.y * e2.x}; const float det = e1.x * h.x + e1.y * h.y + e1.z * h.z; if (std::fabs(det) < 1e-14f) return; const float f = 1 / det; const F3 s = q - a; const float u = f * (s.x * h.x + s.y * h.y + s.z * h.z); if (u < 0 || u > 1) return;
        const F3 g{s.y * e1.z - s.z * e1.y, s.z * e1.x - s.x * e1.z, s.x * e1.y - s.y * e1.x}; const float v = f * (r.x * g.x + r.y * g.y + r.z * g.z); if (v < 0 || u + v > 1) return; const float w = f * (e2.x * g.x + e2.y * g.y + e2.z * g.z); if (w > 0 && w < T) { T = w; who = k; } }); });
    if (dist) *dist = double(T); return who; }
};
#include <thread>
#include <mutex>
static constexpr double FACE_Y[] = {1.555, 1.555, 1.52, 1.15, 1.108, 1.555, 1.52};
static constexpr double PT[7][2] = {{0, 0}, {-.045, .03}, {.045, .03}, {0, -.065}, {0, .085}, {-.06, -.02}, {.06, -.02}};
struct Face { V3 p, r, u; double yaw; int who; bool own; };
struct Shot { std::string name; int run; double t, u; int ph; CameraView c; std::vector<Face> f; };
struct Oar { std::string id; int team; double sd, miss, pw; int next = 0; double noise = 0; };
struct Play { int boats; double idle; uint32_t seed; std::vector<Oar> crew; bool ready; double secs; };
static double STEP = 0.2;
static bool ball(const V3& o, const V3& e, const V3& a, const V3& b, double r) {   // 线段 o–e 和胶囊 a–b
  const V3 d1 = e - o, d2 = b - a, w = o - a; const double A = d1.dot(d1), B = d1.dot(d2), C = d2.dot(d2), D = d1.dot(w), E = d2.dot(w), den = A * C - B * B; double s = den > 1e-9 ? clampd((B * E - C * D) / den, 0, 1) : 0, t = C > 1e-9 ? clampd((B * s + E) / C, 0, 1) : 0; s = clampd((B * t - D) / A, 0, 1); return (w + d1 * s - d2 * t).len() < r; }
static void play(const Venue& V, int run, Play P, std::vector<Shot>& out, std::vector<std::array<float, 6>>* folk) {
  Stage st(P.boats, nullptr, P.seed); Game g({"TESTX", P.boats, P.idle, P.seed}, st, nullptr, [](const Json&) { return true; }); Crowd C(V, true); double t = 1000.5, next = 0, keep = -9, since = 0; const double dt = 1.0 / 60; Rng r(P.seed * 7 + 3); std::string was;
  const auto M = [](const char* k, const std::string& id) { return Json::obj().set("t", k).set("id", id); };
  g.frame(t); for (const Oar& p : P.crew) g.onMessage(M("join", p.id).set("team", p.team), t); if (P.ready) for (const Oar& p : P.crew) g.onMessage(M("rdy", p.id).set("v", true), t);
  for (double u = 0; u < P.secs; u += dt) { t += dt; if (t - keep > 1) { keep = t; for (const Oar& p : P.crew) g.onMessage(M("hb", p.id), t); }
    if (g.phase() == Phase::Count || g.phase() == Phase::Race) for (Oar& p : P.crew) { const double q = t - g.t0(); if (q < -0.5) { p.next = 0; p.noise = r.gauss() * p.sd; continue; } const double due = beatAt(p.next) + p.noise; if (q < due) continue; if (r.next() > p.miss) g.onMessage(M("sk", p.id).set("ts", g.t0() + due).set("p", p.pw), t); p.next++; p.noise = r.gauss() * p.sd; }
    g.frame(t); st.takeEvents(); C.update(st.phase(), st.leadX(), t, dt); C.takeFlashes(); const std::string nm = st.drone().shotName() + (st.phase() == Phase::Lobby ? "'" : ""); if (nm != was) { was = nm; since = u; }
    if (u < next) continue; next += STEP; Shot s{nm, run, u, u - since, int(st.phase()), st.drone().view(), {}}; const auto& Q = C.people();
    if (folk && int(u * 5) % 10 == 0) for (const Person& p : Q) if (C.shown(p) && (u < .01 || p.place == Person::Place::Stroll)) folk->push_back({float(int(p.place)), float(int(p.kind)), float(p.pos.x), float(p.pos.y), float(p.pos.z), float(p.face)});
    for (size_t i = 0; i < Q.size(); i++) { const Person& p = Q[i]; if (!C.shown(p)) continue; const double a = p.face + p.yaw; const V3 q = p.pos + V3{std::cos(a) * .11, FACE_Y[int(p.kind)], -std::sin(a) * .11} * p.scale; double x, y; const V3 d = q - s.c.pos; if (d.len() > 16 || !s.c.project(q, 16.0 / 9, x, y) || std::fabs(x) > .98 || std::fabs(y) > .98) continue;
      const V3 n = d.norm(), rt = n.cross({0, 1, 0}).norm(), up = rt.cross(n); int hid[7] = {}; for (size_t j = 0; j < Q.size(); j++) { if (j == i || !C.shown(Q[j])) continue; const Person& o = Q[j]; const double wx = o.pos.x - s.c.pos.x, wz = o.pos.z - s.c.pos.z, L2 = d.x * d.x + d.z * d.z, k = (wx * d.x + wz * d.z) / L2; if (k < 0 || k > 1.02 || std::fabs(wx * d.z - wz * d.x) > .45 * std::sqrt(L2)) continue;
          const double fy = FACE_Y[int(o.kind)] * o.scale; const bool kid = o.kind == Kind::Boy || o.kind == Kind::Girl; const V3 hd = o.pos + V3{0, fy + .02, 0}, a1 = o.pos + V3{0, fy * .35, 0}, b1 = o.pos + V3{0, fy - (kid ? .24 : .30), 0}; for (int h = 0; h < 7; h++) { const V3 e = q + rt * PT[h][0] + up * PT[h][1]; hid[h] = hid[h] || ball(s.c.pos, e, hd, hd, .115) || ball(s.c.pos, e, a1, b1, kid ? .14 : .19); } }
      int n7 = 0; for (const int h : hid) n7 += h; s.f.push_back({q, rt, up, a, int(i), n7 >= 4}); }
    out.push_back(std::move(s)); }
}

// 用法：sight_test <unreal 文件夹> [scene.json] [多跑几场]
int main(int argc, char** argv) {
  const std::string root = argc > 1 ? argv[1] : "."; const std::string scene = argc > 2 && argv[2][0] ? argv[2] : root + "/Content/Data/scene.json"; const int races = argc > 3 ? std::atoi(argv[3]) : 24; MESH = root + "/Import/Mesh/";
  if (slurp(MESH + "LampPost.glb").empty()) { std::printf("没有 Import/Mesh 里的模型，跳过\n"); return 77; }
  Venue V; if (!Venue::parse(slurp(root + "/Content/Data/venue.json"), V)) return 2; beatAt(600);      // 鼓点表先算好，几个线程才不会抢着算
  std::vector<Play> P; for (const int n : {2, 3}) { P.push_back({n, 40, 7, {}, false, 420}); P.push_back({n, 0, 7, {}, false, 205}); P.push_back({n, 0, 7, {{"a", 0, .05, .02, 1}}, false, 50}); }
  Rng r(5); for (int k = 0; k < races; k++) { std::vector<Oar> c; const int n = k % 3 == 2 ? 3 : 2, m = 1 + k % 4; const double sd = r.range(.02, .16), miss = r.range(0, .4), pw = r.range(.4, 1); for (int b = 0; b < n; b++) for (int i = 0; i < m; i++) c.push_back({std::string(1, char('a' + b)) + std::to_string(i), b, sd + .03 * b, miss * (b ? 1.2 : 1), pw}); P.push_back({n, 0, uint32_t(20 + k), c, true, 66}); }
  std::vector<std::vector<Shot>> R(P.size()); std::vector<std::array<float, 6>> folk;
  { std::mutex m; size_t at = 0; const auto go = [&] { for (;;) { size_t i; { std::lock_guard<std::mutex> l(m); if (at >= P.size()) return; i = at++; } play(V, int(i), P[i], R[i], i == 1 ? &folk : nullptr); } }; std::vector<std::thread> t; for (int i = 0; i < 4; i++) t.emplace_back(go); for (auto& x : t) x.join(); }
  World3 W(root, scene); struct Sum { long seen = 0, hid = 0; std::map<std::string, long> by; }; std::map<std::string, Sum> S; long frames = 0;
  for (const auto& v : R) for (const Shot& f : v) { Sum& s = S[f.name]; frames++;
    for (const Face& q : f.f) { int hits = 0; std::map<int, int> c; for (int k = 0; k < 7; k++) { const V3 e = q.p + q.r * PT[k][0] + q.u * PT[k][1] - f.c.pos; const double l = e.len(); const int w = W.hit(f.c.pos, e * (1 / l), l - .12); if (w >= 0) { hits++; c[w]++; } }
      s.seen++; if (hits < 4) continue; int top = -1; for (const auto& [k, n] : c) if (top < 0 || n > c[top]) top = k; s.hid++; s.by[W.mesh[size_t(W.inst[size_t(top)].kind)].name]++; } }
  std::printf("%zu 场 %ld 帧。镜头里的脸，被东西挡掉一大半的占百分之几：\n", P.size(), frames);
  // 上限：2026-12-23 把灯杆退到人后面以后量的，各留两成多。原来的摆法是 3.6、3.8、2.7、3.5、1.4、3.9，过不了
  struct Lim { const char* name; double most; }; static constexpr Lim LIM[] = {{"crowd", 2.6}, {"market'", 3.0}, {"shore'", 1.2}, {"stalls'", 1.6}, {"press", 1.0}, {"crew", 2.5}};
  for (const Lim& l : LIM) { const Sum& s = S[l.name]; const double pc = 100. * double(s.hid) / double(std::max(1L, s.seen)); std::vector<std::pair<long, std::string>> o; for (const auto& [k, n] : s.by) o.push_back({n, k}); std::sort(o.rbegin(), o.rend()); std::string why; for (size_t i = 0; i < std::min<size_t>(3, o.size()); i++) { char b[80]; std::snprintf(b, sizeof b, " %s %.2f", o[i].second.c_str(), 100. * double(o[i].first) / double(s.seen)); why += b; }
    char t[200]; std::snprintf(t, sizeof t, "%s：%.2f（最多 %.1f），%ld 张脸；%s", l.name, pc, l.most, s.seen, why.c_str()); OK(t, s.seen > 500 && pc <= l.most); }
  // 柱子不插在站着、坐着的人身子里
  for (const auto& [kind, least] : {std::pair<const char*, double>{"LampPost", .42}, {"FlagPole", .42}}) { double d = 9; float at = 0; for (const Inst& i : W.inst) if (W.mesh[size_t(i.kind)].name == kind) for (const auto& p : folk) if (int(p[0]) != int(Person::Place::Stroll)) { const double e = std::hypot(double(p[2]) - i.at.x, double(p[4]) - i.at.z); if (e < d) { d = e; at = float(i.at.x); } }
    char t[160]; std::snprintf(t, sizeof t, "%s 离最近的人 %.2f 米（x = %.1f；至少 %.2f）", kind, d, double(at), least); OK(t, d >= least); }
  return finish();
}
