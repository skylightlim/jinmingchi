// Booth records stay on the host. Phone packets never contain team names.
#pragma once
#include "JmcJson.h"
#include "JmcRules.h"
#include <string>
#include <vector>

namespace jmc {
struct TimeTrial {
  std::string name;
  int lane = 0, ms = 0;
  bool real = false;
};

class Records {
 public:
  static constexpr int LIMIT = 8, LETTERS = 16;
  static std::string clean(const std::string& name);
  const std::vector<TimeTrial>& best() const { return best_; }
  void record(const TimeTrial& run);
  void clear() { best_.clear(); ++revision_; }
  unsigned revision() const { return revision_; }
  std::string save() const;
  bool load(const std::string& file);
 private:
  std::vector<TimeTrial> best_;
  unsigned revision_ = 0;
};
}
