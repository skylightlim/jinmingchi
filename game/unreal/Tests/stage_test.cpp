// 整场跑一遍：假手机从中转那一头进来（上船、准备、按鼓点划桨），核心自己走完 候场 → 倒数 → 比赛 → 结果 → 开马达回起点。
// 同时把每一帧的船、镜头写成 trace.json，给 check-stage.mjs 用网页版的代码重算一遍镜头、回程路线来对。
// 用法：stage_test 输出目录
#include <tuple>
#include "JmcCrowd.h"
#include "JmcGame.h"
#include "testing.h"

using namespace jmc;

struct Phone { std::string id; int team; double sd, miss; int next = 0; double noise = 0; };
struct World {
  Stage stage; Game game; std::vector<Json> sent; Json last;
  std::vector<Event> events; std::vector<int> count = std::vector<int>(16, 0);
  double apart = 9, most = 0, bent = 0, seen[2] = {9, -9}, late = 0; long rows = 0;      // 身架：比赛里同船四人前俯最少差多少、最大多少；鼓手舵手身子动没动；歇着的人看过多宽；水花起时片段离入水差几秒
  void bearings() {
    for (int b = 0; b < stage.boats(); b++) {
      const Boat& q = stage.boat(b); double lo = 9, hi = -9; int n = 0;
      for (const Rower& r : q.rowers) {
        const Bearing& w = r.now; most = std::max({most, std::fabs(w.lean) / 0.08, std::fabs(w.twist) / 0.065, std::fabs(w.nod) / 0.25, std::fabs(w.look) / 0.7});
        if (r.vis > 0.9 && r.weight(Act::Ready) + r.weight(Act::RowA) + r.weight(Act::RowB) > 0.98) { lo = std::min(lo, w.lean); hi = std::max(hi, w.lean); n++; }
        if (r.vis > 0.9 && r.weight(Act::Idle) > 0.98) { seen[0] = std::min(seen[0], w.look); seen[1] = std::max(seen[1], w.look); }
      }
      if (n == cfg::SEATS && stage.phase() == Phase::Race && stage.phaseTime() > 2) { apart = std::min(apart, hi - lo); rows++; }
      bent = std::max({bent, std::fabs(q.drummer.now.lean), std::fabs(q.drummer.now.twist), std::fabs(q.steer.now.lean), std::fabs(q.steer.now.twist)});
    }
  }
  World(int boats, double demoIdle, uint32_t seed) : stage(boats, nullptr, seed), game({"TESTX", boats, demoIdle, seed}, stage, nullptr, [this](const Json& m) { sent.push_back(m); if (m["t"].str() == "st") last = m; return true; }) {}
  void msg(const Json& m, double t) { game.onMessage(m, t); }
  void frame(double t) { game.frame(t); bearings(); for (Event& e : stage.takeEvents()) { if (e.kind == Event::Kind::Splash && e.k == 0) { const Rower& r = stage.boat(e.team).rowers[e.seat]; late = std::max(late, std::fabs(r.time[static_cast<int>(r.row ? Act::RowB : Act::RowA)] * 0.8 - 0.04)); } count[static_cast<size_t>(e.kind)]++; events.push_back(e); } }
};
static Json M(const char* t, const std::string& id) { return Json::obj().set("t", t).set("id", id); }
static double num(const Json& a, size_t i) { return i < a.items().size() ? a.items()[i].num() : -1; }

static void race(const std::string& out) {
  World W(2, 0, 7); Rng r(11); std::vector<Phone> ph = {{"aaa", 0, 0.05, 0.02}, {"bbb", 0, 0.05, 0.02}, {"ccc", 1, 0.11, 0.1}};
  double t = 1000.5; const double dt = 1.0 / 60; std::FILE* f = std::fopen((out + "/trace.json").c_str(), "w");
  Json frames = Json::arr();
  const auto rec = [&](const char* tag) {
    Json b = Json::arr();
    for (int i = 0; i < 2; i++) { const Boat& q = W.stage.boat(i); b.push(Json::arr().push(q.x).push(q.z).push(q.yaw).push(q.ret ? static_cast<int>(q.ret->st) : -1).push(q.ret ? q.ret->pulls : 0).push(q.ret ? q.ret->s : 0.0).push(q.ret ? q.ret->path.len : 0.0)); }
    Json d = Json::arr(); d.push(W.stage.beatX()).push(W.stage.drumRel());   // 鼓：打到哪、两只手转多少、最近一下亮在哪
    for (int i = 0; i < 2; i++) { const Drummer& q = W.stage.boat(i).drummer; const Drummer::Spot& p = q.spots[(q.spotN + 3) % 4]; d.push(Json::arr().push(q.aimL).push(q.aimR).push(q.spotN).push(p.x).push(p.z).push(p.at).push(p.power)); }
    { const int w = std::max(0, W.game.winner()); const Boat& q = W.stage.boat(w); const BannerPose p = W.stage.banner(w); Json a = Json::arr();   // 赢的那条船在哪、锦标在哪
      for (const double v : {q.pos.x, q.pos.y, q.pos.z, q.rot.x, q.rot.y, q.rot.z, q.rot.w, p.pos.x, p.pos.y, p.pos.z, p.rot.x, p.rot.y, p.rot.z, p.rot.w, p.scale}) a.push(v);
      d.push(std::move(a)); }
    const CameraView& c = W.stage.drone().view(); const V3 rt = c.right();
    frames.push(Json::arr().push(W.game.now()).push(phaseName(W.stage.phase())).push(W.game.winner()).push(std::move(b)).push(Json::arr().push(c.pos.x).push(c.pos.y).push(c.pos.z).push(c.look.x).push(c.look.y).push(c.look.z).push(c.fov).push(c.vx).push(c.vy).push(rt.x).push(rt.y).push(rt.z)).push(W.stage.drone().shotName()).push(tag)
      .push(Json::arr().push(W.game.crew(0)).push(W.game.crew(1))).push(std::move(d)));
  };
  // 候场：没人时镜头绕场飞；来人上船
  for (int i = 0; i < 60 * 98; i++) { t += dt; W.frame(t); rec("tour"); }   // 绕场一整圈
  W.msg(M("hi", "aaa"), t);
  OK("流程：没人时不会自己开始", W.game.phase() == Phase::Lobby);
  for (const Phone& p : ph) W.msg(M("join", p.id).set("team", p.team), t);
  for (int i = 0; i < 30; i++) { t += dt; W.frame(t); rec("join"); }
  OK("流程：三个人上船，状态发给手机", W.last["seats"].items().size() == 3 && num(W.last["n"], 0) == 2 && num(W.last["n"], 1) == 1 && W.last["ph"].str() == "lobby");
  W.sent.clear(); W.msg(M("pi", "zzz").set("c", 12.3456789).set("rtt", 0), t + 0.001);
  OK("对时：立刻回，手机的时刻原样带回", W.sent.size() == 1 && W.sent[0]["t"].str() == "po" && W.sent[0]["c"].num() == 12.3456789 && std::fabs(W.sent[0]["s"].num() - t - 0.001) < 1e-9);
  W.msg(M("rdy", "aaa").set("v", true), t); W.msg(M("rdy", "bbb").set("v", true), t);
  for (int i = 0; i < 60 * 25; i++) { t += dt; W.frame(t); rec("ready"); if (i % 20 == 0) for (const Phone& p : ph) W.msg(M("hb", p.id), t); }
  OK("流程：还差一个没准备，不开始", W.game.phase() == Phase::Lobby);
  OK("身架：歇着的人东张西望", W.seen[1] - W.seen[0] > 0.5, "%.2f 到 %.2f", W.seen[0], W.seen[1]);
  OK("场面：点了准备的人举桨，没点的歇着", W.stage.boat(0).rowers[0].weight(Act::Ready) > 0.9 && W.stage.boat(1).rowers[0].weight(Act::Idle) > 0.9);
  W.msg(M("rdy", "ccc").set("v", true), t);
  OK("流程：人齐了倒数", W.game.phase() == Phase::Count && std::fabs(W.game.t0() - t - 3.2) < 1e-9);
  double grade[3] = {}; int late = 0;
  while (W.game.phase() != Phase::Result && t < 1200) {
    t += dt; const double rel = t - W.game.t0();
    for (Phone& p : ph) {
      if (rel < -0.5) { p.next = 0; p.noise = r.gauss() * p.sd; continue; }
      const double due = beatAt(p.next) + p.noise; if (rel < due + 0.05) continue;     // 路上走 50 毫秒
      if (r.next() > p.miss) { W.msg(M("sk", p.id).set("ts", W.game.t0() + due).set("p", 0.6 + 0.4 * r.next()), t); const Judged j = judge(p.noise, 1); grade[static_cast<int>(j.grade) - 1]++; }
      p.next++; p.noise = r.gauss() * p.sd;
    }
    if (W.game.phase() == Phase::Race && !late) { late = 1; W.msg(M("join", "ddd").set("team", 1), t); W.msg(M("sk", "ddd").set("ts", t).set("p", 1), t); }
    W.frame(t); rec("race");
  }
  OK("流程：有人划到头，比赛结束", W.game.phase() == Phase::Result && W.game.winner() == 0 && W.game.dist(0) >= cfg::LEN && W.game.finishRel() > 25 && W.game.finishRel() < 60, "赢家 %d 用时 %.1f", W.game.winner(), W.game.finishRel());
  OK("流程：比赛中才上船的这一场不划", W.game.stats(1).strokes + W.game.stats(0).strokes > 60 && [&] { for (const Player& p : W.game.players()) if (p.id == "ddd") return p.late && p.strokes == 0; return false; }());
  OK("场面：每一桨都起水花（入水、出水），每条船每拍一声鼓", W.count[static_cast<size_t>(Event::Kind::Splash)] > 2 * (W.game.stats(0).strokes + W.game.stats(1).strokes) - 12 && W.count[static_cast<size_t>(Event::Kind::DrumHit)] >= 2 * (3 + 30),
     "水花 %d 桨 %d 鼓 %d", W.count[0], W.game.stats(0).strokes + W.game.stats(1).strokes, W.count[1]);
  OK("场面：船的位置跟着比分走（差一米多以内）", std::fabs(W.stage.boat(1).x - course::X1 * W.game.dist(1) / cfg::LEN) < 1.6 && std::fabs(W.stage.boat(0).x - course::X1) < 1.6, "%.2f %.2f / %.2f", W.stage.boat(0).x, W.stage.boat(1).x, course::X1 * W.game.dist(1) / cfg::LEN);
  W.msg(M("rdy", "aaa").set("v", true), t);                     // 结果页上点「再来一轮」
  double end = t; while (W.game.phase() == Phase::Result && t < end + 20) { t += dt; for (const Phone& p : ph) if (static_cast<int>(t) != static_cast<int>(t - dt)) W.msg(M("hb", p.id), t); W.frame(t); rec("result"); }
  OK("流程：结果停 9 秒回候场，点过「再来一轮」的保持准备", std::fabs(t - end - 9) < 0.1 && [&] { int a = 0; for (const Player& p : W.game.players()) a += p.ready; return a; }() == 1);
  OK("场面：夺标、烟花、齐桨都有", W.count[static_cast<size_t>(Event::Kind::Capture)] == 1 && W.count[static_cast<size_t>(Event::Kind::Firework)] >= 9 && W.count[static_cast<size_t>(Event::Kind::Sync)] > 5);
  for (const char* id : {"bbb", "ccc", "ddd"}) W.msg(M("rdy", id).set("v", true), t);
  OK("流程：人齐了也要等船开回起点", W.game.phase() == Phase::Lobby && W.stage.busy());
  end = t; double turn = 0, fast = 0; bool engines = false; double keep = t;
  while (W.game.phase() == Phase::Lobby && t < end + 90) {
    t += dt; if (t - keep > 1) { keep = t; for (const char* id : {"aaa", "bbb", "ccc", "ddd"}) W.msg(M("hb", id), t); }
    W.frame(t); rec("return");
    for (int i = 0; i < 2; i++) { const Boat& b = W.stage.boat(i); engines = engines || b.engineOn; fast = std::max(fast, std::fabs(b.v)); if (b.ret && b.ret->st == Return::St::Drive) { const ReturnPath::At a = b.ret->path.at(b.ret->s); turn = std::max(turn, std::hypot(a.x - b.x, a.z - b.z)); } }
  }
  OK("回程：打着马达、掉头、开回来停好，自动开下一场", W.game.phase() == Phase::Count && engines && fast > 12 && t - end < 60, "%.1f 秒，最快 %.1f 米每秒", t - end, fast);
  OK("回程：船贴着路线走", turn < 1.2, "最远偏 %.2f 米", turn);
  OK("回程：停在起跑线上、摆正", std::fabs(W.stage.boat(0).x) < 1.5 && std::fabs(W.stage.boat(0).z + 5) < 0.5 && std::fabs(W.stage.boat(0).yaw) < 0.1);
  while (W.game.phase() != Phase::Result && t < end + 200) {     // 第二场只有一个人慢慢划：一分钟，镜头把每个机位都走一遍
    t += dt; if (t - keep > 1) { keep = t; for (const char* id : {"aaa", "bbb", "ccc", "ddd"}) W.msg(M("hb", id), t); }
    const double q = t - W.game.t0(); if (q < 0) ph[0].next = 0; else if (q >= beatAt(ph[0].next)) { W.msg(M("sk", "aaa").set("ts", t).set("p", 1), t); ph[0].next++; }
    W.frame(t); rec("race2");
  }
  OK("规则：到点了比谁划得远", W.game.finishRel() >= cfg::LIMIT && W.game.winner() == 0, "%.1f %d", W.game.finishRel(), W.game.winner());
  if (f) { const std::string s = Json::obj().set("frames", std::move(frames)).dump(); std::fwrite(s.data(), 1, s.size(), f); std::fclose(f); }
}

static void rest() {
  // 表演赛：没人 5 秒就开，有人扫码马上收场
  World W(2, 5, 3); double t = 50; const double dt = 1.0 / 60;
  for (int i = 0; i < 60 * 7; i++) { t += dt; W.frame(t); }
  OK("表演赛：没人时自动开", W.game.demo() && W.game.phase() == Phase::Count && W.game.crew(0) == 4 && W.game.crew(1) == 4);
  OK("表演赛：机器人不算在手机看到的名单里，人数算", W.last["seats"].items().empty() && num(W.last["n"], 0) == 4);
  for (int i = 0; i < 60 * 14; i++) { t += dt; W.frame(t); }
  OK("身架：同船四个人不是一个模子（前俯最少差 1 度），谁也不出圈，鼓手舵手只动头", W.rows > 600 && W.apart > 0.018 && W.most < 1 && W.bent == 0, "%ld 帧，最少差 %.3f，最大 %.2f，%.3f", W.rows, W.apart, W.most, W.bent);
  OK("身架：水花起的那一刻，身子正好也在入水", W.late < 0.018, "差 %.3f 秒", W.late);
  OK("表演赛：机器人划得动", W.game.phase() == Phase::Race && W.game.dist(0) > 8 && W.game.dist(1) > 8, "%.1f %.1f", W.game.dist(0), W.game.dist(1));
  W.msg(M("join", "real").set("team", 1), t); t += dt; W.frame(t);
  OK("表演赛：有人上船马上收场，船直接在起点", !W.game.demo() && W.game.phase() == Phase::Lobby && W.game.players().size() == 1 && !W.stage.busy() && W.game.cutAt() > 0 && W.stage.drone().view().cut);
  for (int i = 0; i < 60 * 9; i++) { t += dt; W.frame(t); }
  OK("流程：手机 8 秒没消息就下船", W.game.players().empty());
  // 满员、换船、乱来的消息
  World X(3, 0, 9); t = 5;
  for (int i = 0; i < 5; i++) X.msg(M("join", "p" + std::to_string(i)).set("team", 2), t);
  bool full = false; for (const Json& m : X.sent) full = full || (m["t"].str() == "full" && m["id"].str() == "p4");
  OK("流程：三条船；坐满四人告诉第五个", X.game.crew(2) == 4 && full);
  X.msg(M("join", "p0").set("team", 0), t); OK("流程：候场能换船", X.game.crew(2) == 3 && X.game.crew(0) == 1);
  X.msg(M("join", "q").set("team", 7), t); X.msg(M("join", "q").set("team", -1), t); X.msg(M("join", "q").set("team", 1e300), t); X.msg(M("join", std::string(41, 'x')).set("team", 0), t);
  X.msg(Json::obj().set("t", "join").set("team", 0), t); X.msg(Json::arr(), t); X.msg(M("sk", "p0").set("ts", "abc"), t); X.msg(M("nope", "p0"), t); X.msg(M("rdy", "ghost").set("v", true), t);
  OK("流程：乱来的消息不理", X.game.players().size() == 4);
  X.game.keyStart(t); for (int i = 0; i < 60 * 70 && X.game.phase() != Phase::Result; i++) { t += dt; if (i % 60 == 0) for (int k = 0; k < 4; k++) X.msg(M("hb", "p" + std::to_string(k)), t); X.frame(t); }
  OK("规则：空船由官船陪跑，会自己往前走；坐着人却没人划的，六秒后官船桨手顶上", X.game.pacer(1) && X.game.pacer(0) && X.game.pacer(2) && X.game.dist(1) > 40 && X.game.dist(0) > 25, "%.1f %.1f", X.game.dist(1), X.game.dist(0));
  OK("规则：没人划桨也会在时限内分出胜负", X.game.phase() == Phase::Result && X.game.winner() == 1 && X.game.finishRel() <= cfg::LIMIT + 0.1, "%d %.1f", X.game.winner(), X.game.finishRel());
  // 卡顿：一帧停了 3 秒，不崩、不把船弹飞
  for (int i = 0; i < 200; i++) { t += i == 50 ? 3 : dt; X.frame(t); }
  bool sane = true; for (int i = 0; i < 3; i++) { const Boat& b = X.stage.boat(i); sane = sane && std::isfinite(b.x) && std::fabs(b.pos.y) < 1 && std::fabs(b.z - course::laneZ(3, i)) < 3; }
  OK("场面：卡了 3 秒也稳", sane);
  // 键盘代桨
  World K(2, 0, 2); t = 9; K.game.keyRow(0, t); OK("键盘：按 1 上赤龙", K.game.crew(0) == 1); K.game.keyStart(t);
  for (int i = 0, k = 0; i < 60 * 30; i++) { t += dt; const double q = t - K.game.t0(); if (q > 0 && k < 200 && q >= beatAt(k)) { K.game.keyRow(0, t); k++; } K.frame(t); }
  OK("键盘：跟着鼓点按，划得动、全是准", K.game.stats(0).strokes > 25 && K.game.stats(0).perfect == K.game.stats(0).strokes, "%d / %d", K.game.stats(0).perfect, K.game.stats(0).strokes);
}

// 每一场镜头都走同一条路：换船、换人、换快慢、换随机数，比赛里的机位、次序、拍哪条船、什么时候换，都一样
static void samePath() {
  using Cut = std::tuple<std::string, int, double>; std::vector<std::vector<Cut>> all; std::vector<double> end;
  const std::vector<std::vector<Phone>> crews = {{{"a", 0, .04, .02}}, {{"a", 0, .12, .2}, {"b", 1, .05, .02}, {"c", 1, .05, .05}}, {{"b", 1, .09, .1}}, {{"a", 0, .08, .1}, {"b", 1, .06, .05}, {"c", 2, .05, .02}}};
  for (size_t k = 0; k < crews.size(); k++) {
    World W(k == 3 ? 3 : 2, 0, static_cast<uint32_t>(5 + 17 * k)); Rng r(static_cast<uint32_t>(3 + k)); auto ph = crews[k]; double t = 2000.25 + 7 * k, go = -1; const double dt = 1.0 / 60; std::vector<Cut> cuts;
    for (int i = 0; i < 60 * static_cast<int>(3 + 40 * k); i++) { t += dt; W.frame(t); }                    // 候场等得长短不一
    for (const Phone& p : ph) { W.msg(M("join", p.id).set("team", p.team), t); W.msg(M("rdy", p.id).set("v", true), t); }
    while (W.game.phase() != Phase::Result && t < 2400) {
      t += dt; const double rel = t - W.game.t0();
      if (W.game.phase() != Phase::Lobby) for (Phone& p : ph) { if (rel < -0.5) { p.next = 0; continue; } const double due = beatAt(p.next) + p.noise; if (rel < due) continue; if (r.next() > p.miss) W.msg(M("sk", p.id).set("ts", W.game.t0() + due).set("p", 0.8), t); p.next++; p.noise = r.gauss() * p.sd; }
      W.frame(t); const Drone& d = W.stage.drone(); if (W.stage.phase() != Phase::Race) continue; if (go < 0) go = t;
      if (cuts.empty() || std::get<0>(cuts.back()) != d.shotName() || std::get<1>(cuts.back()) != d.shotTeam()) cuts.push_back({d.shotName(), d.shotTeam(), t - go});
    }
    all.push_back(cuts); end.push_back(t - go);
  }
  bool same = true; size_t least = 99; for (const auto& c : all) { size_t n = 0; for (size_t i = 0; i < std::min(c.size(), all[0].size()); i++) { if (std::get<0>(c[i]) == "finish" || std::get<0>(all[0][i]) == "finish") break; same = same && std::get<0>(c[i]) == std::get<0>(all[0][i]) && std::get<1>(c[i]) == std::get<1>(all[0][i]) && std::fabs(std::get<2>(c[i]) - std::get<2>(all[0][i])) < 0.018 * static_cast<double>(i + 1);      /* 每换一次最多差一帧 */ n++; } least = std::min(least, n); }
  OK("镜头：每一场都走同一条路", same && least >= 5, "四场，前 %.0f 个机位都一样；比赛 %.0f 到 %.0f 秒", static_cast<double>(least), *std::min_element(end.begin(), end.end()), *std::max_element(end.begin(), end.end()));
}

int main(int argc, char** argv) { race(argc > 1 ? argv[1] : "."); rest(); samePath(); return finish(); }
