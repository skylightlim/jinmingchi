// 极小的测试框架：OK("说明", 条件, 失败时要打印的东西…)
#pragma once
#include <cmath>
#include <cstdarg>
#include <cstdio>
#include <string>
#include <vector>
inline int g_pass = 0, g_fail = 0;
inline void OK(const std::string& name, bool cond, const char* fmt = "", ...) {
  if (cond) { g_pass++; std::printf("✓ %s\n", name.c_str()); return; }
  g_fail++; std::printf("✗ %s  ", name.c_str());
  va_list ap; va_start(ap, fmt); std::vprintf(fmt, ap); va_end(ap); std::printf("\n");
}
inline std::string slurp(const std::string& p) {
  std::string s; std::FILE* f = std::fopen(p.c_str(), "rb"); if (!f) return s;
  char b[65536]; size_t n; while ((n = std::fread(b, 1, sizeof b, f)) > 0) s.append(b, n);
  std::fclose(f); return s;
}
inline int finish() { std::printf("\n%d 项通过，%d 项没过\n", g_pass, g_fail); return g_fail ? 1 : 0; }
