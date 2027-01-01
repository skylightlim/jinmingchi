#include "JmcRecords.h"
#include <algorithm>
#include <cmath>

namespace jmc {
// One bounded line, counted in Unicode code points. Reject malformed saved names.
std::string Records::clean(const std::string& name) {
  std::string out;
  int count = 0;
  for (size_t i = 0; i < name.size() && count < LETTERS;) {
    const size_t start = i;
    const unsigned char b = static_cast<unsigned char>(name[i++]);
    if (b < 0x20 || b == 0x7f || (b == ' ' && (out.empty() || out.back() == ' '))) continue;
    if (b >= 0x80) {
      if (b < 0xc2 || b > 0xf4) return {};
      const int n = b < 0xe0 ? 1 : b < 0xf0 ? 2 : 3;
      unsigned cp = b & (0x3fu >> n);
      for (int j = 0; j < n; ++j) {
        if (i == name.size()) return {};
        const unsigned char c = static_cast<unsigned char>(name[i++]);
        if ((c & 0xc0) != 0x80) return {};
        cp = (cp << 6) | (c & 63u);
      }
      if ((n == 2 && cp < 0x800) || (n == 3 && cp < 0x10000) || (cp >= 0xd800 && cp <= 0xdfff) || cp > 0x10ffff) return {};
      if (cp < 160 || (cp >= 0x2028 && cp <= 0x202e) || (cp >= 0x2066 && cp <= 0x2069)) continue;
    }
    out.append(name, start, i - start); ++count;
  }
  if (!out.empty() && out.back() == ' ') out.pop_back();
  return out;
}
void Records::record(const TimeTrial& run) {
  if (run.lane < 0 || run.lane >= cfg::MAX_BOATS || run.ms <= 0 || run.ms > cfg::LIMIT * 1000 ||
      run.name.empty() || clean(run.name) != run.name) return;
  const auto old = std::find_if(best_.begin(), best_.end(), [&](const TimeTrial& q) { return q.name == run.name; });
  if (old != best_.end()) {
    if (old->ms <= run.ms) return;
    best_.erase(old);
  } else if (best_.size() == LIMIT && best_.back().ms <= run.ms) return;
  best_.insert(std::find_if(best_.begin(), best_.end(), [&](const TimeTrial& q) { return q.ms > run.ms; }), run);
  if (best_.size() > LIMIT) best_.pop_back();
  ++revision_;
}

std::string Records::save() const {
  Json a = Json::arr();
  for (const auto& q : best_) a.push(Json::obj().set("team", q.name).set("lane", q.lane).set("ms", q.ms).set("real", q.real));
  return a.dump();
}
bool Records::load(const std::string& file) {
  Json a;
  if (file.size() > 8192 || !Json::parse(file.data(), file.size(), a) || a.kind() != Json::Kind::Arr) return false;
  Records next;
  for (const Json& row : a.items()) {
    if (row["lane"].kind() != Json::Kind::Num || row["ms"].kind() != Json::Kind::Num ||
        row["real"].kind() != Json::Kind::Bool || !row["team"].isStr()) return false;
    const double lane = row["lane"].num(), ms = row["ms"].num();
    if (!(lane >= 0 && lane < cfg::MAX_BOATS && ms > 0 && ms <= cfg::LIMIT * 1000 && lane == std::floor(lane) && ms == std::floor(ms))) return false;
    const size_t n = next.best_.size();
    next.record({row["team"].str(), static_cast<int>(lane), static_cast<int>(ms), row["real"].truthy()});
    if (next.best_.size() != n + 1) return false;
  }
  best_.swap(next.best_); ++revision_; return true;
}
}
