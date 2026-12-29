// 二维码（字节模式，纠错等级 M，版本 1–10 自动选，最多 213 字节），按 ISO/IEC 18004。
#pragma once
#include <string>
#include <vector>

namespace jmc {

struct QrCode {
  int size = 0;                      // 每边几格；0 = 太长，编不下
  std::vector<bool> cells;           // 一行一行排
  bool dark(int row, int col) const { return row >= 0 && col >= 0 && row < size && col < size && cells[static_cast<size_t>(row * size + col)]; }
};
QrCode makeQr(const std::string& text);

} // namespace jmc
