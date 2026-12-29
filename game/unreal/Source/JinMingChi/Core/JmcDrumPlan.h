// 鼓手每一拍怎么打：哪只槌、落在鼓面哪儿、多重。鼓声、鼓手的手、鼓面的亮光都照这一份来，
// 所以看到哪儿落槌、就从哪儿亮起，听到的也是那一下该有的声音。同 src/drumplan.js，只由（船，第几拍）算出。
#pragma once

namespace jmc {

struct Strike {
  bool left = true;      // 左槌（偶数拍）
  double lat = 0;        // 横向偏移（米，鼓手的左为正）
  double vel = 0.8;      // 力度
  bool edge = false;     // 打在鼓边：声音更亮、更短
  bool accent = false;   // 每四拍一个重拍
  double u = 0;          // 给别处用的一个随机数
};
Strike strikeAt(int team, int k);   // k 从 0 起是比赛的拍，倒数时是 -3、-2、-1

} // namespace jmc
