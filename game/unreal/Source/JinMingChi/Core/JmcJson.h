// 收发手机消息用的极小 JSON：只做本游戏用得到的（对象、数组、数、字串、真假、空），坏的输入一律返回失败，不抛异常。
#pragma once
#include <string>
#include <utility>
#include <vector>

namespace jmc {

class Json {
 public:
  enum class Kind { Null, Bool, Num, Str, Arr, Obj };

  Json() = default;
  Json(bool v) : kind_(Kind::Bool), b_(v) {}
  Json(int v) : kind_(Kind::Num), n_(v) {}
  Json(double v) : kind_(Kind::Num), n_(v) {}
  Json(const char* v) : kind_(Kind::Str), s_(v) {}
  Json(std::string v) : kind_(Kind::Str), s_(std::move(v)) {}
  static Json arr() { Json j; j.kind_ = Kind::Arr; return j; }
  static Json obj() { Json j; j.kind_ = Kind::Obj; return j; }

  static bool parse(const char* s, size_t n, Json& out);   // 整段都是一个合法的值才算数
  std::string dump() const;

  Kind kind() const { return kind_; }
  bool isStr() const { return kind_ == Kind::Str; }
  bool isObj() const { return kind_ == Kind::Obj; }
  double num(double def = 0) const { return kind_ == Kind::Num ? n_ : kind_ == Kind::Bool ? (b_ ? 1 : 0) : def; }
  bool truthy() const;                                       // 同 JS 的 !!v
  const std::string& str() const { return s_; }
  const std::vector<Json>& items() const { return a_; }

  const Json& operator[](const char* key) const;            // 没有这一项 → 空值
  Json& set(const char* key, Json v) { o_.emplace_back(key, std::move(v)); return *this; }
  Json& push(Json v) { a_.push_back(std::move(v)); return *this; }

 private:
  Kind kind_ = Kind::Null;
  bool b_ = false;
  double n_ = 0;
  std::string s_;
  std::vector<Json> a_;
  std::vector<std::pair<std::string, Json>> o_;
  friend struct JsonReader;
};

} // namespace jmc
