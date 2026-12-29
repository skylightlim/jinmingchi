// lighten.cpp: lighter versions of a moving outfit, called by clothes/row_lods.py. First it draws the outfit from many sides in every frame and marks each triangle that is seen; then meshoptimizer thins the seen ones without moving a point, weighing the shape in four frames, normals and texture places.
// usage: lighten <in> <out> <views a frame> <triangles wanted> ... ; in: int32 points, triangles, frames, corners, attributes; float pos[frames][points][3]; int32 tri[triangles][3]; int32 corner->point[corners]; int32 corner triangles[triangles][3]; float attributes[corners][attributes], weights[attributes]
#include "meshoptimizer.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
using std::vector;
template <class T> static vector<T> take(FILE* f, size_t n) { vector<T> v(n); if (std::fread(v.data(), sizeof(T), n, f) != n) { std::puts("file too short"); std::exit(1); } return v; }
int main(int argc, char** argv) {
  FILE* f = std::fopen(argv[1], "rb"); if (!f) return 1; const auto h = take<int>(f, 5); const size_t P = size_t(h[0]), T = size_t(h[1]), F = size_t(h[2]), C = size_t(h[3]), A = size_t(h[4]);
  const auto pos = take<float>(f, F * P * 3); const auto tri = take<int>(f, T * 3); const auto own = take<int>(f, C); const auto ct = take<unsigned>(f, T * 3); const auto att = take<float>(f, C * A), wt = take<float>(f, A); std::fclose(f);
  const int views = std::atoi(argv[3]), R = 1100; vector<std::atomic<int>> seen(T), whole(T); std::atomic<int> job{0}; const int jobs = int(F) * views;
  auto work = [&] {
    vector<float> z(size_t(R) * R), q(P * 3); vector<int> id(size_t(R) * R);
    for (int j; (j = job++) < jobs;) {
      const int k = j / views, n = j; const double up = -.35 + 1.35 * (std::fmod(n * .6180339887, 1.0)), a = n * 2.39996323, r = std::sqrt(std::max(0., 1 - up * up)); const double d[3] = {r * std::cos(a), r * std::sin(a), up}, s[3] = {-std::sin(a), std::cos(a), 0}, t[3] = {d[1] * s[2] - d[2] * s[1], d[2] * s[0] - d[0] * s[2], d[0] * s[1] - d[1] * s[0]};
      double lo[2] = {1e9, 1e9}, hi[2] = {-1e9, -1e9}; const float* p = &pos[size_t(k) * P * 3];
      for (size_t i = 0; i < P; i++) { const double x = p[3 * i], y = p[3 * i + 1], w = p[3 * i + 2]; const double u = x * s[0] + y * s[1] + w * s[2], v = x * t[0] + y * t[1] + w * t[2]; q[3 * i] = float(u); q[3 * i + 1] = float(v); q[3 * i + 2] = float(x * d[0] + y * d[1] + w * d[2]); lo[0] = std::min(lo[0], u); hi[0] = std::max(hi[0], u); lo[1] = std::min(lo[1], v); hi[1] = std::max(hi[1], v); }
      const double g = (R - 2) / std::max(hi[0] - lo[0], hi[1] - lo[1]); for (size_t i = 0; i < P; i++) { q[3 * i] = float((q[3 * i] - lo[0]) * g + 1); q[3 * i + 1] = float((q[3 * i + 1] - lo[1]) * g + 1); }
      std::fill(z.begin(), z.end(), -1e9f); std::fill(id.begin(), id.end(), -1);
      for (size_t i = 0; i < T; i++) {
        const float *a_ = &q[3 * size_t(tri[3 * i])], *b_ = &q[3 * size_t(tri[3 * i + 1])], *c_ = &q[3 * size_t(tri[3 * i + 2])]; const float D = (b_[0] - a_[0]) * (c_[1] - a_[1]) - (b_[1] - a_[1]) * (c_[0] - a_[0]); if (std::fabs(D) < 1e-6f) continue;
        const int x0 = std::max(0, int(std::ceil(std::min({a_[0], b_[0], c_[0]}) - .5f))), x1 = std::min(R - 1, int(std::floor(std::max({a_[0], b_[0], c_[0]}) - .5f))), y0 = std::max(0, int(std::ceil(std::min({a_[1], b_[1], c_[1]}) - .5f))), y1 = std::min(R - 1, int(std::floor(std::max({a_[1], b_[1], c_[1]}) - .5f)));
        int hits = 0; for (int y = y0; y <= y1; y++) for (int x = x0; x <= x1; x++) { const float px = x + .5f - a_[0], py = y + .5f - a_[1], v = (px * (c_[1] - a_[1]) - py * (c_[0] - a_[0])) / D, w = ((b_[0] - a_[0]) * py - (b_[1] - a_[1]) * px) / D; if (v < 0 || w < 0 || v + w > 1) continue; const float dz = a_[2] + v * (b_[2] - a_[2]) + w * (c_[2] - a_[2]); const size_t o = size_t(y) * R + size_t(x); hits++; if (dz > z[o]) { z[o] = dz; id[o] = int(i); } }
        whole[i] += hits;
      }
      for (int i : id) if (i >= 0) seen[size_t(i)]++;
    }
  };
  { vector<std::thread> w; for (int i = 0; i < 10; i++) w.emplace_back(work); for (auto& x : w) x.join(); }
  vector<char> keep(T); size_t n = 0; for (size_t i = 0; i < T; i++) n += keep[i] = seen[i] > 0; std::printf("seen %zu of %zu triangles", n, T);
  vector<char> pt(P); for (int ring = 0; ring < 3; ring++) { std::fill(pt.begin(), pt.end(), 0); for (size_t i = 0; i < T; i++) if (keep[i]) for (int c = 0; c < 3; c++) pt[size_t(tri[3 * i + size_t(c)])] = 1; for (size_t i = 0; i < T; i++) if (!keep[i]) keep[i] = pt[size_t(tri[3 * i])] || pt[size_t(tri[3 * i + 1])] || pt[size_t(tri[3 * i + 2])]; }
  vector<unsigned> cur; for (size_t i = 0; i < T; i++) if (keep[i]) cur.insert(cur.end(), &ct[3 * i], &ct[3 * i] + 3); std::printf(", with three rings of neighbours %zu\n", cur.size() / 3);
  vector<float> cp(C * 3); for (size_t i = 0; i < C; i++) for (int c = 0; c < 3; c++) cp[3 * i + size_t(c)] = pos[3 * size_t(own[i]) + size_t(c)];
  FILE* o = std::fopen(argv[2], "wb"); const auto put = [&](const vector<unsigned>& v) { const int m = int(v.size() / 3); std::fwrite(&m, 4, 1, o); std::fwrite(v.data(), 4, v.size(), o); }; put(cur); const vector<unsigned> near_ = cur; vector<unsigned> far_[2]; for (int q = 0; q < 2; q++) { for (size_t i = 0; i < T; i++) if (seen[i] > (q ? .10 : .04) * whole[i]) far_[q].insert(far_[q].end(), &ct[3 * i], &ct[3 * i] + 3); std::printf("seen from more than %d %% of all sides: %zu\n", q ? 10 : 4, far_[q].size() / 3); }          // from afar what is nearly always covered only shows as specks
  for (int l = 4; l < argc; l++) {
    const vector<unsigned>& all = l == 4 ? near_ : far_[std::min(l - 5, 1)]; const size_t want = size_t(std::atoi(argv[l])) * 3; vector<unsigned> out(all.size()); float err = 0; const unsigned opt = meshopt_SimplifySparse | meshopt_SimplifyPrune | (l > 4 ? unsigned(meshopt_SimplifyPermissive) : 0u); out.resize(meshopt_simplifyWithAttributes(out.data(), all.data(), all.size(), cp.data(), C, 12, att.data(), A * 4, wt.data(), A, nullptr, want, 1.f, opt, &err));
    std::printf("wanted %s, got %zu triangles, error %.2f %% of its size\n", argv[l], out.size() / 3, 100. * double(err)); put(out);
  }
  std::fclose(o); return 0;
}
