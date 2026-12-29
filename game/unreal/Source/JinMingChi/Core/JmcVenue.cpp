#include "JmcVenue.h"
#include "JmcJson.h"
#include "JmcStage.h"

namespace jmc {

const LampSpec& lampSpec(Lamp::Kind k) {
  static constexpr LampSpec S[] = {{8, 10, 0xffb87c}, {5, 8, 0xffb87c}, {2.4, 5.5, 0xffb070}, {3.5, 7, 0xffc08a}, {2.2, 4.5, 0xffb87c}, {5, 7, 0xffb87c}};
  return S[static_cast<int>(k)];
}

bool Venue::parse(const std::string& json, Venue& out) {
  Json j;
  if (!Json::parse(json.data(), json.size(), j)) return false;
  const auto v3 = [](const Json& a) { const auto& q = a.items(); return q.size() == 3 ? V3{q[0].num(), q[1].num(), q[2].num()} : V3{}; };
  out = {};
  for (const Json& a : j["trunks"].items()) { const V3 p = v3(a); out.trunks.push_back({p.x, p.z, p.y}); }   // [x, 半径, z]
  for (const Json& a : j["balconies"].items()) out.balconies.push_back(v3(a));
  out.lamps = lampList(j["lamps"]);
  return !out.trunks.empty() && !out.lamps.empty();
}

std::vector<Lamp> Venue::lampList(const Json& j) {
  static constexpr const char* N[] = {"LampBig", "LampMid", "LampRow", "LampDoor"}; std::vector<Lamp> v;
  for (int k = 0; k < 4; k++) for (const Json& a : j[N[k]].items()) { const auto& q = a.items(); if (q.size() >= 3) v.push_back({static_cast<Lamp::Kind>(k), {q[0].num(), q[1].num(), q[2].num()}, q.size() > 3 ? q[3].num() : 1}); }
  return v;
}

std::vector<Lamp> Venue::courseLamps(int boats) {
  std::vector<Lamp> v;
  for (const V3& b : course::buoys(boats)) v.push_back({Lamp::Kind::Buoy, {b.x, 0.85, b.z}});
  for (int t = 0; t < boats; t++) for (const double dx : {-0.6, 0.6}) { const double z = course::laneZ(boats, t); v.push_back({Lamp::Kind::Pole, {course::POLE_X + dx, 5.6, z + (z > 0 ? 1.7 : -1.7)}}); }
  return v;
}

} // namespace jmc
