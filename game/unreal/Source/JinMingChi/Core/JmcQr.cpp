#include "JmcQr.h"
#include <cstdint>
#include <cstdlib>

namespace jmc {
namespace qr {

// 纠错等级 M：每块的纠错字节数、分几块（下标是版本）
static constexpr int ECC_LEN[] = {0, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26};
static constexpr int BLOCKS[] = {0, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5};
static constexpr int MAX_VER = 10;

static int rawBytes(int v) {         // 除去定位、校正、时序、格式信息后还能放多少字节
  int n = (16 * v + 128) * v + 64;
  if (v >= 2) { const int a = v / 7 + 2; n -= (25 * a - 10) * a - 55; if (v >= 7) n -= 36; }
  return n / 8;
}
static int dataBytes(int v) { return rawBytes(v) - ECC_LEN[v] * BLOCKS[v]; }

static uint8_t gfMul(uint8_t x, uint8_t y) {
  int z = 0;
  for (int i = 7; i >= 0; i--) { z = (z << 1) ^ ((z >> 7) * 0x11d); z ^= ((y >> i) & 1) * x; }
  return static_cast<uint8_t>(z);
}
static std::vector<uint8_t> ecc(const std::vector<uint8_t>& data, int degree) {
  const size_t d = static_cast<size_t>(degree);
  std::vector<uint8_t> gen(d, 0), rem(d, 0);
  gen[d - 1] = 1;
  uint8_t root = 1;
  for (size_t i = 0; i < d; i++) {
    for (size_t j = 0; j < d; j++) { gen[j] = gfMul(gen[j], root); if (j + 1 < d) gen[j] ^= gen[j + 1]; }
    root = gfMul(root, 2);
  }
  for (const uint8_t b : data) {
    const uint8_t f = b ^ rem[0];
    rem.erase(rem.begin()); rem.push_back(0);
    for (size_t i = 0; i < d; i++) rem[i] ^= gfMul(gen[i], f);
  }
  return rem;
}

struct Grid {
  int ver, n;
  std::vector<int8_t> m;             // 0 / 1，
  std::vector<bool> fixed;           // 功能图形：不放数据、不加掩码
  explicit Grid(int v) : ver(v), n(v * 4 + 17), m(static_cast<size_t>(n * n), 0), fixed(static_cast<size_t>(n * n), false) {}
  size_t at(int x, int y) const { return static_cast<size_t>(y * n + x); }
  void put(int x, int y, bool d) { m[at(x, y)] = d; fixed[at(x, y)] = true; }

  void finder(int cx, int cy) {
    for (int dy = -4; dy <= 4; dy++) for (int dx = -4; dx <= 4; dx++) {
      const int d = std::max(std::abs(dx), std::abs(dy)), x = cx + dx, y = cy + dy;
      if (x >= 0 && x < n && y >= 0 && y < n) put(x, y, d != 2 && d != 4);
    }
  }
  void format(int mask) {            // 纠错等级 M 的编号是 0
    int rem = mask;
    for (int i = 0; i < 10; i++) rem = (rem << 1) ^ ((rem >> 9) * 0x537);
    const int bits = ((mask << 10) | rem) ^ 0x5412;
    const auto bit = [bits](int i) { return ((bits >> i) & 1) != 0; };
    for (int i = 0; i <= 5; i++) put(8, i, bit(i));
    put(8, 7, bit(6)); put(8, 8, bit(7)); put(7, 8, bit(8));
    for (int i = 9; i < 15; i++) put(14 - i, 8, bit(i));
    for (int i = 0; i < 8; i++) put(n - 1 - i, 8, bit(i));
    for (int i = 8; i < 15; i++) put(8, n - 15 + i, bit(i));
    put(8, n - 8, true);
  }
  void functions() {
    for (int i = 0; i < n; i++) { put(6, i, i % 2 == 0); put(i, 6, i % 2 == 0); }
    finder(3, 3); finder(n - 4, 3); finder(3, n - 4);
    if (ver >= 2) {
      const int cnt = ver / 7 + 2, step = (ver * 4 + cnt * 2 + 1) / (cnt * 2 - 2) * 2;
      std::vector<int> pos(static_cast<size_t>(cnt), 6);
      for (int i = cnt - 1, p = n - 7; i >= 1; i--, p -= step) pos[static_cast<size_t>(i)] = p;
      for (int i = 0; i < cnt; i++) for (int j = 0; j < cnt; j++) {
        if ((i == 0 && j == 0) || (i == 0 && j == cnt - 1) || (i == cnt - 1 && j == 0)) continue;
        for (int dy = -2; dy <= 2; dy++) for (int dx = -2; dx <= 2; dx++)
          put(pos[static_cast<size_t>(i)] + dx, pos[static_cast<size_t>(j)] + dy, std::max(std::abs(dx), std::abs(dy)) != 1);
      }
    }
    format(0);
    if (ver >= 7) {
      int rem = ver;
      for (int i = 0; i < 12; i++) rem = (rem << 1) ^ ((rem >> 11) * 0x1f25);
      const int bits = (ver << 12) | rem;
      for (int i = 0; i < 18; i++) { const bool d = ((bits >> i) & 1) != 0; const int a = n - 11 + i % 3, b = i / 3; put(a, b, d); put(b, a, d); }
    }
  }
  void place(const std::vector<uint8_t>& code) {
    size_t i = 0;
    for (int right = n - 1; right >= 1; right -= 2) {
      if (right == 6) right = 5;
      for (int v = 0; v < n; v++) for (int j = 0; j < 2; j++) {
        const int x = right - j, y = ((right + 1) & 2) == 0 ? n - 1 - v : v;
        if (!fixed[at(x, y)] && i < code.size() * 8) { m[at(x, y)] = (code[i >> 3] >> (7 - (i & 7))) & 1; i++; }
      }
    }
  }
  void mask(int k) {
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
      bool inv = false;
      switch (k) {
        case 0: inv = (x + y) % 2 == 0; break;
        case 1: inv = y % 2 == 0; break;
        case 2: inv = x % 3 == 0; break;
        case 3: inv = (x + y) % 3 == 0; break;
        case 4: inv = (x / 3 + y / 2) % 2 == 0; break;
        case 5: inv = x * y % 2 + x * y % 3 == 0; break;
        case 6: inv = (x * y % 2 + x * y % 3) % 2 == 0; break;
        default: inv = ((x + y) % 2 + x * y % 3) % 2 == 0; break;
      }
      if (inv && !fixed[at(x, y)]) m[at(x, y)] ^= 1;
    }
  }
  int penalty() const {
    int s = 0, dark = 0;
    static constexpr int8_t A[11] = {1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0}, B[11] = {0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1};
    for (int dir = 0; dir < 2; dir++) for (int a = 0; a < n; a++) {
      const auto c = [&](int b) { return dir ? m[at(a, b)] : m[at(b, a)]; };
      int run = 1;
      for (int b = 1; b <= n; b++) {
        if (b < n && c(b) == c(b - 1)) { run++; continue; }
        if (run >= 5) s += run - 2;
        run = 1;
      }
      for (int b = 0; b + 11 <= n; b++) {
        bool pa = true, pb = true;
        for (int i = 0; i < 11; i++) { if (c(b + i) != A[i]) pa = false; if (c(b + i) != B[i]) pb = false; }
        s += (pa ? 40 : 0) + (pb ? 40 : 0);
      }
    }
    for (int y = 0; y < n; y++) for (int x = 0; x < n; x++) {
      const int8_t v = m[at(x, y)]; dark += v;
      if (x + 1 < n && y + 1 < n && v == m[at(x + 1, y)] && v == m[at(x, y + 1)] && v == m[at(x + 1, y + 1)]) s += 3;
    }
    return s + std::abs(dark * 20 - n * n * 10) / (n * n) * 10;
  }
};

} // namespace qr

QrCode makeQr(const std::string& text) {
  int ver = 1;
  const auto need = [&](int v) { return static_cast<size_t>(4 + (v >= 10 ? 16 : 8) + 7) / 8 + text.size(); };
  while (ver <= qr::MAX_VER && static_cast<size_t>(qr::dataBytes(ver)) < need(ver)) ver++;
  if (ver > qr::MAX_VER) return {};

  const size_t cap = static_cast<size_t>(qr::dataBytes(ver));
  std::vector<uint8_t> data;
  uint32_t acc = 0; int nb = 0;
  const auto bits = [&](uint32_t v, int n) { for (int i = n - 1; i >= 0; i--) { acc = (acc << 1) | ((v >> i) & 1u); if (++nb == 8) { data.push_back(static_cast<uint8_t>(acc)); acc = 0; nb = 0; } } };
  bits(4, 4); bits(static_cast<uint32_t>(text.size()), ver >= 10 ? 16 : 8);
  for (const char c : text) bits(static_cast<uint8_t>(c), 8);
  for (int i = 0; i < 4 && (data.size() < cap); i++) bits(0, 1);
  while (nb) bits(0, 1);
  for (uint8_t pad = 0xec; data.size() < cap; pad ^= 0xec ^ 0x11) data.push_back(pad);

  // 分块加纠错码，再交错排
  const int blocks = qr::BLOCKS[ver], el = qr::ECC_LEN[ver], raw = qr::rawBytes(ver), shorts = blocks - raw % blocks, shortLen = raw / blocks - el;
  std::vector<std::vector<uint8_t>> db, eb;
  size_t k = 0;
  for (int i = 0; i < blocks; i++) {
    const size_t len = static_cast<size_t>(shortLen + (i < shorts ? 0 : 1));
    db.emplace_back(data.begin() + static_cast<std::ptrdiff_t>(k), data.begin() + static_cast<std::ptrdiff_t>(k + len));
    k += len; eb.push_back(qr::ecc(db.back(), el));
  }
  std::vector<uint8_t> code;
  for (size_t i = 0; i <= static_cast<size_t>(shortLen); i++) for (const auto& b : db) if (i < b.size()) code.push_back(b[i]);
  for (size_t i = 0; i < static_cast<size_t>(el); i++) for (const auto& b : eb) code.push_back(b[i]);

  qr::Grid g(ver);
  g.functions(); g.place(code);
  int best = 0, bestPen = 1 << 30;
  for (int i = 0; i < 8; i++) { g.format(i); g.mask(i); const int p = g.penalty(); if (p < bestPen) { bestPen = p; best = i; } g.mask(i); }
  g.format(best); g.mask(best);

  QrCode q; q.size = g.n; q.cells.resize(static_cast<size_t>(g.n * g.n));
  for (size_t i = 0; i < q.cells.size(); i++) q.cells[i] = g.m[i] != 0;
  return q;
}

} // namespace jmc
