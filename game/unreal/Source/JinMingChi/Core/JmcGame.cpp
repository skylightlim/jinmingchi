#include "JmcGame.h"
#include <algorithm>

namespace jmc {
namespace flow {
static constexpr double LOOK = 0.3;       // 鼓点提前这么多秒按音频时钟排好
static constexpr double GONE = 8;         // 这么多秒没消息就当手机走了
static constexpr double WAIT = 25;        // 有人点了准备，最多再等没点的人这么久
static constexpr double IDLE = 45, IDLE_FULL = 20;   // 候场时占着座位不点准备，这么久后请下来；船都坐满了就早一点
static constexpr double ASLEEP = 5;       // 两帧之间隔这么久：笔电合上过盖子
static constexpr double EARLY = 0.6;      // 手机的钟对得再差，也不会把一桨说成这么久以后的
static constexpr double STAND_IN = 6;     // 开划这么久一船人都没动：官船桨手顶上
static constexpr int EACH = 8, BUSY = 250, MOST = 500;   // 一秒里：一台手机最多答几句；一共答了 BUSY 句以后，每台只答头一句；最多 MOST 句
static constexpr double HEAR = 0.15;      // real drum: a hit is known this long after it sounded, at the latest
static double round1(double v) { return std::floor(v * 10 + 0.5) / 10; }
} // namespace flow

const char* phaseName(Phase p) { return p == Phase::Lobby ? "lobby" : p == Phase::Count ? "count" : p == Phase::Race ? "race" : "result"; }

Game::Game(const GameOptions& opt, Stage& stage, Mixer* mixer, std::function<bool(const Json&)> send)
    : opt_(opt), stage_(stage), mixer_(mixer), send_(std::move(send)), rnd_(opt.seed) {
  opt_.boats = stage.boats();
  resetRace();
}

Player* Game::find(const std::string& id) { for (Player& p : players_) if (p.id == id) return &p; return nullptr; }
void Game::erase(const std::string& id) { for (size_t i = 0; i < players_.size(); i++) if (players_[i].id == id) { players_.erase(players_.begin() + static_cast<std::ptrdiff_t>(i)); return; } }
int Game::crew(int team) const { int n = 0; for (const Player& p : players_) n += p.team == team; return n; }
int Game::rowing(int team) const { int n = 0; for (const Player& p : players_) n += p.team == team && !p.late && !p.absent && !gone(p); return n; }
bool Game::gone(const Player& p) const { return !p.bot && !p.key && (heard_ < 0 ? now_ : heard_) - p.seen > flow::GONE; }
double Game::startsIn() const { return phase_ == Phase::Lobby && readyAt_ >= 0 ? std::max(0.0, readyAt_ + flow::WAIT - now_) : -1; }
int Game::freeSeat(int team) const {
  for (int s = 0; s < cfg::SEATS; s++) {
    bool taken = false;
    for (const Player& p : players_) taken = taken || (p.team == team && p.seat == s);
    if (!taken) return s;
  }
  return -1;
}

void Game::resetRace() {
  for (int i = 0; i < cfg::MAX_BOATS; i++) { dist_[i] = 0; stats_[i] = {}; hits_[i].clear(); }
  staged_ = false;
  for (bool& a : assisted_) a = false;
  syncK_ = -1; winner_ = -1; drumK_ = -cfg::COUNT; paceK_ = 0; wait_.clear(); liveStop();
}

// ---------- 网络 ----------
void Game::line(bool online, double heardAt, double now) {
  clock(now); heard_ = std::min(now_, heardAt);
  if (!online) for (Player& p : players_) p.seen = std::max(p.seen, now_);
}
void Game::onOnline(double now) {
  clock(now);
  for (Player& p : players_) p.seen = std::max(p.seen, now_ + 4);                // 手机自己重连要隔好几秒，多等一会儿
  push(true);
}
// 回话的数目要管住：公共中转上谁都能发，而大屏说的每一句，所有手机都会收到
bool Game::mayAnswer(const std::string& id) {
  if (now_ - askAt_ >= 1) { askAt_ = now_; asks_ = 0; asked_.clear(); }
  if (asks_ >= flow::MOST) return false;
  int& n = asked_[id];
  if (n >= (asks_ >= flow::BUSY ? 1 : flow::EACH)) return false;
  n++; asks_++;
  return true;
}
void Game::onMessage(const Json& m, double now) {
  clock(now);
  const Json& jid = m["id"];
  if (!jid.isStr() || jid.str().size() > 40) return;
  const std::string id = jid.str(), t = m["t"].str();
  Player* p = find(id);
  if (p) p->seen = std::max(p->seen, now_);
  const auto rtt = [&] { const double r = m["rtt"].num(); if (p && r > 0 && r < 60) p->rtt = r; };
  if (t == "pi") {
    const double c = m["c"].num(std::nan(""));
    if (std::isfinite(c) && mayAnswer(id)) send_(Json::obj().set("t", "po").set("id", id).set("c", c).set("s", now_));
    rtt();
  } else if (t == "hi") push(true);
  else if (t == "join") { const double k = m["team"].num(); join(id, k > -100 && k < 100 ? static_cast<int>(k) : -1); }
  else if (t == "rdy") {
    if (!p) return;
    p->ready = m["v"].truthy(); p->again = p->ready && phase_ == Phase::Result; p->active = now_;
    push(true); maybeAutoStart();
  } else if (t == "bye") { if (p) { erase(id); push(true); maybeAutoStart(); } }
  else if (t == "sk") { if (p) { const double pw = m["p"].num(); stroke(*p, m["ts"].num(std::nan("")), pw != 0 ? pw : 0.6, m["tap"].truthy()); } }
  else if (t == "hb") rtt();
}

void Game::join(const std::string& id, int team) {
  if (team < 0 || team >= opt_.boats) return;
  if (demo_ && phase_ != Phase::Lobby && id.rfind("bot-", 0) != 0) cutHome();     // 表演赛中有人上船：马上收场
  Player* p = find(id);
  if (p && p->team == team) { push(true); return; }
  const int seat = freeSeat(team);
  if (seat < 0) { if (mayAnswer(id)) send_(Json::obj().set("t", "full").set("id", id).set("team", team)); return; }
  if (p && phase_ != Phase::Lobby) { push(true); return; }                         // 比赛中不换船
  Player q; q.id = id; q.team = team; q.seat = seat; q.seen = q.active = now_; q.late = phase_ == Phase::Race;
  if (p) *p = q; else if (players_.size() < 64) players_.push_back(q);
  if (mixer_ && now_ - joinAt_ > 0.08) mixer_->tick();
  joinAt_ = now_;
  push(true);
}

void Game::push(bool force) {
  if (!force && now_ - lastPush_ < 1) return;
  if (now_ - lastPush_ < 0.15) { pushAt_ = now_ + 0.16; return; }
  lastPush_ = now_; pushAt_ = -1;
  Json seats = Json::arr(), n = Json::arr(), d = Json::arr(), stats = Json::arr(), pacer = Json::arr();
  for (const Player& p : players_) if (!p.bot) seats.push(Json::arr().push(p.id).push(p.team).push(p.seat).push(p.ready ? 1 : 0).push(p.strokes));
  for (int i = 0; i < opt_.boats; i++) {
    const TeamStats& s = stats_[i];
    n.push(crew(i)); d.push(std::floor(dist_[i] + 0.5)); pacer.push(pacer_[i]);
    stats.push(Json::obj().set("strokes", s.strokes).set("perfect", s.perfect).set("good", s.good).set("sync", s.sync).set("beats", s.beats));
  }
  send_(Json::obj().set("t", "st").set("ph", phaseName(phase_)).set("race", race_).set("t0", t0_).set("now", now_)
            .set("seats", std::move(seats)).set("n", std::move(n)).set("dist", std::move(d))
            .set("win", winner_).set("fin", flow::round1(finishRel_)).set("stats", std::move(stats)).set("pacer", std::move(pacer))
            .set("live", liveOn() ? 1 : 0).set("ret", phase_ == Phase::Lobby && stage_.busy() ? 1 : 0));         // 船还在开马达回起点（人齐了也要等它停好才倒数）
}

// ---------- 流程 ----------
void Game::setPhase(Phase p) { phase_ = p; phaseAt_ = idleAt_ = now_; push(true); }

void Game::holdLobby(bool hold) {
  // Time spent naming teams or calibrating is not a visitor's idle time.
  // Keep the heartbeat clock separate so disconnected seats still expire.
  if (hold_ && !hold && phase_ == Phase::Lobby)
    for (Player& p : players_) if (!p.ready) p.active = now_;
  hold_ = hold; readyAt_ = -1; idleAt_ = now_;
}

void Game::maybeAutoStart() {
  if (hold_ || phase_ != Phase::Lobby || stage_.busy()) { readyAt_ = -1; return; }          // 船还在开马达回起点：等它停好
  int n = 0, ready = 0;
  for (const Player& p : players_) if (!p.bot) { n++; ready += p.ready; }
  if (!ready) { readyAt_ = -1; return; }
  if (readyAt_ < 0) readyAt_ = now_;
  if (ready == n || (startsIn() <= 0 && (now_ - joinAt_ > 6 || now_ - readyAt_ > flow::WAIT + 15))) startCount();   // 有人坐着不点准备，或者每隔几秒换一条船：不能让大家一直等
}
// 候场时手机没声音了的、坐着老不点准备的：座位让出来。网页都还开着，回一句「满了」，它才不会自己又坐回来
void Game::clearIdle() {
  bool full = true;
  for (int i = 0; i < opt_.boats; i++) full = full && freeSeat(i) < 0;
  for (size_t i = 0; i < players_.size();) {
    const Player& p = players_[i];
    const bool idle = !hold_ && !p.bot && !p.key && !p.ready && now_ - std::max(p.active, phaseAt_) > (full ? flow::IDLE_FULL : flow::IDLE);
    if (!idle && !gone(p)) { i++; continue; }
    if (idle) send_(Json::obj().set("t", "full").set("id", p.id).set("team", p.team));
    players_.erase(players_.begin() + static_cast<std::ptrdiff_t>(i)); push(true);
  }
}
void Game::startCount(bool show) {
  if (phase_ != Phase::Lobby) return;
  resetRace(); race_++; if (opt_.realDrum && !show) liveStart();
  t0_ = now_ + cfg::COUNT + 0.2;
  for (Player& p : players_) { p.lastK = -1; p.late = false; p.absent = !p.bot && !p.key && !p.ready; p.strokes = p.perfect = 0; }
  for (int i = 0; i < opt_.boats; i++) pacer_[i] = hired_[i] = crew(i) == 0;       // 空船：倒数时官船桨手就坐好
  readyAt_ = -1; staff_ = false;
  setPhase(Phase::Count);
}
void Game::startRace() {
  for (int i = 0; i < opt_.boats; i++) pacer_[i] = hired_[i] = crew(i) == 0;
  setPhase(Phase::Race);
}
void Game::finish(int winner) {
  winner_ = winner; finishRel_ = now_ - t0_;
  // A win on distance at the time limit isn't a course time. Exclude photo
  // shortcuts, demos, and lanes that gained distance from a computer crew.
  if (!demo_ && !staged_ && winner >= 0 && dist_[winner] >= cfg::LEN &&
      !assisted_[winner] && !pacer_[winner] && stats_[winner].strokes > 0 && finishRel_ <= cfg::LIMIT)
    records_.record({teamName(winner), winner, static_cast<int>(std::lround(1000 * finishRel_)), liveOn()});
  if (mixer_) { mixer_->hush(); mixer_->lockClock(false); mixer_->gong(-1, stage_.lake ? 0.35 : 0.6); if (stage_.lake) mixer_->cheer(0.25, 0.3, 4.6); else mixer_->cheer(0.25); }
  setPhase(Phase::Result);
}
void Game::backToLobby() {
  std::vector<Player> keep;
  for (Player& p : players_) {
    p.ready = p.bot || p.key || p.again; p.again = false;
    if (!gone(p) && !(demo_ && p.demo)) keep.push_back(p);
  }
  players_.swap(keep); demo_ = false;
  if (mixer_) { mixer_->hush(); mixer_->lockClock(false); }
  resetRace(); setPhase(Phase::Lobby);
}
// 表演赛：候场一直没人时，两条船坐满机器人比一场（镜头照常飞），右下角留个小二维码
void Game::maybeDemo() {
  bool humans = false;
  for (const Player& p : players_) humans = humans || !p.bot;
  if (humans || stage_.busy() || !(opt_.demoIdle > 0)) { idleAt_ = now_; return; }
  if (now_ - idleAt_ > opt_.demoIdle) startDemo();
}
void Game::startDemo() {
  if (phase_ != Phase::Lobby || std::any_of(players_.begin(), players_.end(), [](const Player& p) { return !p.bot; })) return;
  stage_.skipReturn();
  addBots(std::vector<int>(static_cast<size_t>(opt_.boats), cfg::SEATS), true);
  startCount(true);
}
// 表演赛中途有人扫码上船、比赛中人都走光了：画面闪黑一下，船和镜头直接回起点（不开马达回去），空出座位给真人
void Game::cutHome() { cutAt_ = now_; backToLobby(); stage_.home(); }

void Game::nearFinish(int team) {
  if (phase_ != Phase::Race) return;
  staged_ = true;
  if (team < 0) { finish(-1); return; }
  for (int i = 0; i < opt_.boats; i++) dist_[i] = i == team ? cfg::LEN : 84 - 3 * i;
}
bool Game::rename(int lane, const std::string& name) {
  if (phase_ != Phase::Lobby || lane < 0 || lane >= boats()) return false;
  const std::string label = Records::clean(name);
  const std::string display = label.empty() ? teamInfo(lane).name : label;
  for (int i = 0; i < boats(); ++i) if (lane != i && teamName(i) == display) return false;
  names_[lane] = label;
  return true;
}

void Game::keyReset(double now) {
  clock(now);
  for (Player& p : players_) { p.again = false; p.strokes = p.perfect = 0; p.struck = false; }
  std::erase_if(players_, [](const Player& p) { return p.key || p.bot; });
  readyAt_ = -1; finishRel_ = 0;
  for (bool& p : pacer_) p = false;
  stage_.home(); // before the lobby packet, even if already returning by motor
  backToLobby();
}
void Game::keyStart(double now, int each) {
  clock(now);
  if (phase_ != Phase::Lobby) return;
  stage_.skipReturn();
  if (players_.empty()) addBots(std::vector<int>(static_cast<size_t>(opt_.boats), each), true);
  startCount(); staff_ = true;
}
void Game::keyRow(int team, double now) {
  clock(now);
  if (team < 0 || team >= opt_.boats) return;
  const std::string id = "key-" + std::to_string(team);
  if (!find(id)) { join(id, team); if (Player* q = find(id)) { q->ready = true; q->key = true; } }
  if (Player* p = find(id)) stroke(*p, now_, 0.8, true);
}

// ---------- 计分 ----------
void Game::stroke(Player& p, double ts, double power, bool tap) {
  if (phase_ != Phase::Race || p.late || !(ts < now_ + flow::EARLY)) return;       // 还没到的鼓点不能先划
  if (!liveOn()) { score(p, nearestBeat(ts - t0_), power, tap); return; }
  if (!std::isfinite(ts) || now_ - ts > 3 || wait_.size() > 200) return;           // real drum: the blade goes in at once; it counts as soon as the hit it belongs to can no longer be ahead
  const NearBeat guess = nearestBeat(ts - t0_); stage_.stroke(p.team, p.seat, judge(guess.ok ? guess.err : 9, power).grade);
  p.absent = false; pacer_[p.team] = false;
  wait_.push_back({p.id, ts, power, ts + cfg::GOOD + flow::HEAR, tap});
}
bool Game::onDrum(double at, double now) {
  clock(now);
  if ((phase_ != Phase::Count && phase_ != Phase::Race) || !liveHit(at - t0_)) return false;
  const int k = liveCount() - 1; Json h = Json::arr();
  for (int q = std::max(0, k - 2); q <= k; q++) h.push(std::floor(beatAt(q) * 1000 + 0.5) / 1000);
  send_(Json::obj().set("t", "dr").set("race", race_).set("k", k).set("h", std::move(h)));   // the last three, in case a phone missed one
  return true;
}
void Game::settleLive() {
  for (size_t i = 0; i < wait_.size();) {
    if (now_ < wait_[i].due) { i++; continue; }
    const Waiting w = wait_[i]; wait_.erase(wait_.begin() + static_cast<std::ptrdiff_t>(i));
    if (Player* p = find(w.id)) score(*p, heardBeat(w.ts - t0_), w.power, w.tap);
  }
}
void Game::score(Player& p, const NearBeat& nb, double power, bool tap) {
  if (!nb.ok || nb.k <= p.lastK) return;
  if (p.bot) assisted_[p.team] = true;
  p.lastK = nb.k;
  const Judged j = judge(nb.err, power);
  const int team = p.team;
  p.absent = false; pacer_[team] = false;                                          // 没点准备但跟着划了，或者断了网又回来：算上场，官船桨手停手（不然两边一起划，白快一倍）
  const int n = std::max(1, rowing(team));
  TeamStats& st = stats_[team];
  dist_[team] += cfg::BASE * j.v / n;
  st.strokes++; st.perfect += j.grade == Grade::Perfect; st.good += j.grade == Grade::Good;
  p.strokes++; p.perfect += j.grade == Grade::Perfect; p.struck = true; p.err = nb.err; p.grade = j.grade; p.tap = tap;
  hits_[team][nb.k][p.id] = j.grade;
  if (!liveOn()) stage_.stroke(team, p.seat, j.grade);
}

// 每拍窗口关闭后（留出网络延迟）结算“齐桨”
void Game::settleBeats(double rel) {
  while (beatAt(syncK_ + 1) + 0.7 < rel) {
    const int k = ++syncK_;
    for (int team = 0; team < opt_.boats; team++) {
      if (pacer_[team]) { if (rnd_.next() < 0.92) { assisted_[team] = true; dist_[team] += cfg::BASE * cfg::PACER * (0.8 + rnd_.next() * 0.4); } continue; }   // 官船陪跑
      const auto hit = hits_[team].find(k);
      int n = 0; bool all = hit != hits_[team].end();
      for (const Player& p : players_) {
        if (p.team != team || p.late || p.absent || gone(p)) continue;
        n++;
        if (all) { const auto h = hit->second.find(p.id); all = h != hit->second.end() && h->second != Grade::Off; }
      }
      stats_[team].beats++;
      if (n && all) {
        dist_[team] += cfg::BASE * cfg::SYNC[std::min(n, static_cast<int>(std::size(cfg::SYNC)) - 1)];
        if (n >= 2) { stats_[team].sync++; stage_.sync(team); }
      }
      hits_[team].erase(hits_[team].begin(), hits_[team].lower_bound(k - 1));
    }
  }
}

void Game::addBots(const std::vector<int>& counts, bool demo) {
  for (int team = 0; team < opt_.boats && team < static_cast<int>(counts.size()); team++) {
    for (int i = 0; i < counts[static_cast<size_t>(team)]; i++) {
      const int seat = freeSeat(team); if (seat < 0) break;
      Player p; p.id = "bot-" + std::to_string(team) + "-" + std::to_string(seat); p.team = team; p.seat = seat;
      p.ready = p.bot = true; p.demo = demo; p.seen = now_; p.sd = 0.05 + rnd_.next() * 0.12;
      if (Player* old = find(p.id)) *old = p; else players_.push_back(p);
    }
  }
  if (demo) demo_ = true;
  push(true);
}
void Game::runBots(double rel) {
  for (Player& p : players_) {
    if (!p.bot) continue;
    if (rel < -0.3) { p.next = 0; p.noise = rnd_.gauss() * p.sd; continue; }
    const double due = beatAt(p.next) + p.noise;
    if (rel < due) continue;
    if (rnd_.next() > p.miss) stroke(p, t0_ + due, 0.5 + rnd_.next() * 0.5, false);
    p.next++; p.noise = rnd_.gauss() * p.sd;
  }
}

// ---------- 主循环 ----------
// 鼓：每条船一面鼓，同一拍一起落槌。每一下提前 LOOK 秒按音频时钟排好（倒数三下 k=−3..−1，开划起 k=0,1,2…）；
// 第 0 拍起锁定时钟换算，整场间隔不受帧率和音频线程抖动影响。
void Game::scheduleDrums() {
  if (liveOn()) { if (drumK_ < 0 && now_ > t0_ - flow::LOOK) { drumK_ = 0; if (mixer_) mixer_->go(t0_); } return; }   // the real drum sounds, this one would only confuse the ear
  while (beatTime(drumK_) < now_ + flow::LOOK) {
    const int k = drumK_++; const double bt = beatTime(k);
    if (!mixer_) continue;
    if (k == 0) { mixer_->lockClock(true); mixer_->gong(bt, 0.45); mixer_->go(bt); }
    if (bt < now_ - 0.1) continue;                                                // 卡过：错过的鼓点不补敲
    for (int team = 0; team < opt_.boats; team++) mixer_->drum(bt, strikeAt(team, k), team, stage_.drumSpace(team));
  }
}

void Game::frame(double now) {
  clock(now);
  if (lastFrame_ < 0) { idleAt_ = phaseAt_ = now_; lastFrame_ = now_; }
  const bool playing = phase_ == Phase::Count || phase_ == Phase::Race;
  if (now_ - lastFrame_ > flow::ASLEEP) {                                         // 笔电睡醒：手机还没来得及说话，先别当人走了；比到一半的那场不算
    for (Player& p : players_) p.seen = std::max(p.seen, now_);
    if (playing) cutHome(); else if (stage_.busy()) stage_.home();
  } else if (playing && !demo_ && !staff_) {                                                 // 划船的人全走了：不用陪着空船等到底
    bool any = false;
    for (const Player& p : players_) any = any || (!p.bot && !p.late && !p.absent && !gone(p));
    if (!any) cutHome();
  }
  if (pushAt_ > 0 && now_ >= pushAt_) { pushAt_ = -1; push(true); }
  const double rel = now_ - t0_;
  if (phase_ == Phase::Count || phase_ == Phase::Race) { liveClock(rel); scheduleDrums(); }
  if (phase_ == Phase::Count && rel >= 0) startRace();
  if (phase_ == Phase::Race) {
    while (t0_ + beatAt(paceK_) < now_ + 0.15) {                                  // 官船桨手跟鼓
      const double bt = t0_ + beatAt(paceK_++);
      for (int team = 0; team < opt_.boats; team++) if (pacer_[team]) for (int i = 0; i < cfg::SEATS; i++) stage_.stroke(team, i, Grade::None, bt - now_ - 0.12 + rnd_.next() * 0.06);
    }
    if (rel > flow::STAND_IN) for (int i = 0; i < opt_.boats; i++) {               // 一船人都没动：官船桨手顶上；人都走了，座位也由他们坐（不然空船自己往前划）
      if (rowing(i) == 0) pacer_[i] = true;
      if (pacer_[i] && crew(i) == 0) hired_[i] = true;
    }
    runBots(rel); settleLive(); settleBeats(rel);
    int lead = 0, second = -1;
    for (int i = 1; i < opt_.boats; i++) if (dist_[i] > dist_[lead]) lead = i;
    for (int i = 0; i < opt_.boats; i++) if (i != lead && (second < 0 || dist_[i] > dist_[second])) second = i;
    if (dist_[lead] >= cfg::LEN) finish(lead);                                     // 同一帧过线的，划得远的赢
    else if (rel >= cfg::LIMIT) finish(second >= 0 && dist_[lead] - dist_[second] < 0.5 ? -1 : lead);
    push(false);
  } else if (phase_ == Phase::Count) runBots(rel);
  if (phase_ == Phase::Result && now_ - phaseAt_ > cfg::RESULT) backToLobby();
  if (phase_ == Phase::Lobby) {
    if (hold_) idleAt_ = now_;
    clearIdle(); push(false);
    if (!hold_) { maybeAutoStart(); maybeDemo(); }
  }

  RaceView v; v.phase = phase_; v.rel = now_ - t0_; v.boats = opt_.boats; v.winner = winner_;
  for (int team = 0; team < opt_.boats; team++) {
    v.dist[team] = dist_[team];
    for (int i = 0; i < cfg::SEATS; i++) v.seats[team][i].filled = phase_ != Phase::Lobby && hired_[team];
  }
  for (const Player& p : players_) {
    SeatView& s = v.seats[p.team][p.seat]; s.filled = true; s.ready = p.ready;     // 点了准备的桨手举桨摆好前伸的架势
    v.humans[p.team] += !p.bot;
  }
  const double dt = std::min(0.05, now_ - lastFrame_); lastFrame_ = now_;
  stage_.update(v, now_, dt);
}

} // namespace jmc
