// 场地数据：树干、楼上平座的站位、每一盏灯的位置。由 unreal/Tools/venue.mjs 从 models/env.glb 抽出来（Content/Data/venue.json），
// 场景重做了模型也照这份摆，看客的站位、镜头的路线才对得上。坐标同核心：x 沿赛道，y 向上，z 朝观众这侧，米。
#pragma once
#include "JmcMath.h"
#include <string>
#include <vector>

namespace jmc {

class Json;
struct Lamp { enum class Kind { Big, Mid, Row, Door, Buoy, Pole, Count } kind; V3 pos; double gain = 1; };   // gain：比这一种平常亮几倍
struct LampSpec { double candela, radius; unsigned color; };   // 强度、照多远、颜色（sRGB）
const LampSpec& lampSpec(Lamp::Kind k);

struct Venue {
  struct Trunk { double x, z, r; };
  std::vector<Trunk> trunks;
  std::vector<V3> balconies;                                    // 临水楼上的站位（面朝水）
  std::vector<Lamp> lamps;                                      // 岸上的灯：灯杆、彩棚、檐下灯笼、开着的门
  static bool parse(const std::string& json, Venue& out);
  static std::vector<Lamp> lampList(const Json& j);             // {"LampBig": [[x, y, z] 或 [x, y, z, gain], …], …}；scene.json 里有一份对着真灯笼改过的
  static std::vector<Lamp> courseLamps(int boats);              // 水上的灯：泳道浮灯、终点标竿
};

} // namespace jmc
