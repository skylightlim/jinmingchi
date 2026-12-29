#include "JmcJson.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace jmc {

struct JsonReader {
  const char* p;
  const char* end;
  int depth = 0;

  void ws() { while (p < end && (*p == ' ' || *p == '\t' || *p == '\n' || *p == '\r')) p++; }
  bool lit(const char* w) {
    const size_t n = std::strlen(w);
    if (static_cast<size_t>(end - p) < n || std::memcmp(p, w, n) != 0) return false;
    p += n; return true;
  }
  static void utf8(std::string& o, unsigned c) {
    if (c < 0x80) o += static_cast<char>(c);
    else if (c < 0x800) { o += static_cast<char>(0xc0 | (c >> 6)); o += static_cast<char>(0x80 | (c & 63)); }
    else if (c < 0x10000) { o += static_cast<char>(0xe0 | (c >> 12)); o += static_cast<char>(0x80 | ((c >> 6) & 63)); o += static_cast<char>(0x80 | (c & 63)); }
    else { o += static_cast<char>(0xf0 | (c >> 18)); o += static_cast<char>(0x80 | ((c >> 12) & 63)); o += static_cast<char>(0x80 | ((c >> 6) & 63)); o += static_cast<char>(0x80 | (c & 63)); }
  }
  bool hex4(unsigned& v) {
    if (end - p < 4) return false;
    v = 0;
    for (int i = 0; i < 4; i++) {
      const char c = *p++;
      v = v * 16 + static_cast<unsigned>(c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : 99);
      if (v > 0xffff) return false;
    }
    return true;
  }
  bool string(std::string& o) {
    if (p >= end || *p != '"') return false;
    for (p++; p < end;) {
      const char c = *p++;
      if (c == '"') return true;
      if (static_cast<unsigned char>(c) < 0x20) return false;
      if (c != '\\') { o += c; continue; }
      if (p >= end) return false;
      const char e = *p++;
      switch (e) {
        case '"': case '\\': case '/': o += e; break;
        case 'b': o += '\b'; break;
        case 'f': o += '\f'; break;
        case 'n': o += '\n'; break;
        case 'r': o += '\r'; break;
        case 't': o += '\t'; break;
        case 'u': {
          unsigned u = 0;
          if (!hex4(u)) return false;
          if (u >= 0xd800 && u < 0xdc00 && end - p >= 6 && p[0] == '\\' && p[1] == 'u') {
            p += 2; unsigned lo = 0;
            if (!hex4(lo) || lo < 0xdc00 || lo > 0xdfff) return false;
            u = 0x10000 + ((u - 0xd800) << 10) + (lo - 0xdc00);
          }
          utf8(o, u); break;
        }
        default: return false;
      }
    }
    return false;
  }
  bool value(Json& v) {
    if (++depth > 16) return false;
    ws();
    if (p >= end) return false;
    bool ok = false;
    if (*p == '{') {
      v.kind_ = Json::Kind::Obj; p++; ws();
      if (p < end && *p == '}') { p++; ok = true; }
      else for (;;) {
        std::string k; Json x; ws();
        if (!string(k)) return false;
        ws(); if (p >= end || *p++ != ':') return false;
        if (!value(x)) return false;
        v.o_.emplace_back(std::move(k), std::move(x)); ws();
        if (p >= end) return false;
        const char c = *p++;
        if (c == '}') { ok = true; break; }
        if (c != ',') return false;
      }
    } else if (*p == '[') {
      v.kind_ = Json::Kind::Arr; p++; ws();
      if (p < end && *p == ']') { p++; ok = true; }
      else for (;;) {
        Json x;
        if (!value(x)) return false;
        v.a_.push_back(std::move(x)); ws();
        if (p >= end) return false;
        const char c = *p++;
        if (c == ']') { ok = true; break; }
        if (c != ',') return false;
      }
    } else if (*p == '"') { v.kind_ = Json::Kind::Str; ok = string(v.s_); }
    else if (*p == 't') { v.kind_ = Json::Kind::Bool; v.b_ = true; ok = lit("true"); }
    else if (*p == 'f') { v.kind_ = Json::Kind::Bool; v.b_ = false; ok = lit("false"); }
    else if (*p == 'n') { v.kind_ = Json::Kind::Null; ok = lit("null"); }
    else {
      char buf[40]; size_t n = 0;
      while (p < end && n < sizeof buf - 1 && std::strchr("+-0123456789.eE", *p)) buf[n++] = *p++;
      buf[n] = 0;
      char* stop = nullptr;
      v.kind_ = Json::Kind::Num; v.n_ = std::strtod(buf, &stop);
      ok = n > 0 && stop == buf + n && std::isfinite(v.n_);
    }
    depth--;
    return ok;
  }
};

bool Json::parse(const char* s, size_t n, Json& out) {
  out = Json();
  JsonReader r{s, s + n};
  if (!r.value(out)) return false;
  r.ws();
  return r.p == r.end;
}

bool Json::truthy() const {
  switch (kind_) {
    case Kind::Null: return false;
    case Kind::Bool: return b_;
    case Kind::Num: return n_ != 0;
    case Kind::Str: return !s_.empty();
    default: return true;
  }
}

const Json& Json::operator[](const char* key) const {
  static const Json none;
  for (const auto& kv : o_) if (kv.first == key) return kv.second;
  return none;
}

static void dumpStr(std::string& o, const std::string& s) {
  o += '"';
  for (const char c : s) {
    if (c == '"' || c == '\\') { o += '\\'; o += c; }
    else if (static_cast<unsigned char>(c) < 0x20) { char b[8]; std::snprintf(b, sizeof b, "\\u%04x", static_cast<unsigned>(static_cast<unsigned char>(c))); o += b; }
    else o += c;
  }
  o += '"';
}
static void dumpTo(std::string& o, const Json& j, const std::vector<std::pair<std::string, Json>>* obj);

std::string Json::dump() const { std::string o; dumpTo(o, *this, &o_); return o; }

static void dumpTo(std::string& o, const Json& j, const std::vector<std::pair<std::string, Json>>* obj) {
  switch (j.kind()) {
    case Json::Kind::Null: o += "null"; break;
    case Json::Kind::Bool: o += j.truthy() ? "true" : "false"; break;
    case Json::Kind::Num: {
      const double v = j.num();
      char b[40];
      if (!std::isfinite(v)) { o += "null"; break; }          // 同 JSON.stringify：写成 nan 的话手机整条消息都解析不了
      if (v == std::floor(v) && std::fabs(v) < 1e15) std::snprintf(b, sizeof b, "%.0f", v);
      else { std::snprintf(b, sizeof b, "%.15g", v); if (std::strtod(b, nullptr) != v) std::snprintf(b, sizeof b, "%.17g", v); }   // 短的那种还原不了才写长的
      o += b; break;
    }
    case Json::Kind::Str: dumpStr(o, j.str()); break;
    case Json::Kind::Arr: {
      o += '['; bool first = true;
      for (const Json& x : j.items()) { if (!first) o += ','; first = false; o += x.dump(); }
      o += ']'; break;
    }
    case Json::Kind::Obj: {
      o += '{'; bool first = true;
      for (const auto& kv : *obj) { if (!first) o += ','; first = false; dumpStr(o, kv.first); o += ':'; o += kv.second.dump(); }
      o += '}'; break;
    }
  }
}

} // namespace jmc
