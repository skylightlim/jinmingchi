// 规则：鼓点时刻、划桨判定。手机上跑的是 src/rules.js，两边必须一字不差，手机才能当场说“准”。
// 改了哪边都要跑 unreal/Tests（拿 src/rules.js 的结果逐项对）。时间单位都是秒，用大屏的时钟。
#pragma once

namespace jmc {

namespace cfg {
inline constexpr int SEATS = 4;            // 每条船最多几人
inline constexpr double LEN = 100;         // 赛道长度
inline constexpr double LIMIT = 60;        // 最长秒数，到点比谁远
inline constexpr int COUNT = 3;            // 倒数秒数（“三、二、一”之后第一声鼓就开划）
inline constexpr double BPM0 = 64, BPM1 = 96, BPM_STEP = 0.55; // 鼓点由慢到快
inline constexpr double BASE = 1.8;        // 全队每拍都“准”时一拍前进多少
inline constexpr double SYNC[] = {0, 0.12, 0.28, 0.36, 0.4};   // 全队同一拍都划到，按人数给的加成
inline constexpr double PERFECT = 0.12, GOOD = 0.25;           // 误差多少秒内算“准”“好”
inline constexpr double PACER = 0.72;      // 只有一队时陪跑官船每拍的平均力
inline constexpr double RESULT = 9;        // 结果页停留秒数
inline constexpr int MAX_BOATS = 3;
} // namespace cfg

enum class Grade { None, Perfect, Good, Off };   // None：官船桨手跟着划，不计分

double beatAt(int k);                      // 第 k 拍（从 0 起）距开划的秒数

struct NearBeat { bool ok = false; int k = 0; double err = 0; };
NearBeat nearestBeat(double t);            // 相对开划的时刻 → 最近的一拍及误差（负 = 早）

// A real drum (-drum=real): from liveStart() on, the beats are the hits that were heard, and the next one is a guess from the last few. Everything that follows beatAt then follows the drummer.
// Game thread only. Times: seconds from the start of the race, like beatAt.
void liveStart();
void liveStop();
bool liveOn();
bool liveHit(double t);                    // one hit was heard; false: too early (countdown) or too close to the last one
void liveClock(double t);                  // every frame: a guess that did not come true waits just ahead of now
int liveCount();                           // hits so far
double livePeriod();                       // seconds between hits, lately
NearBeat heardBeat(double t);              // the nearest hit that was really heard; the only one that counts

struct Judged { double v = 0; Grade grade = Grade::Off; };
Judged judge(double err, double power);    // 一桨的得分：时机 × 力度

double bpmAt(int k);

struct TeamInfo { const char* name; const char* shortName; unsigned color, light, dark; };  // UTF-8；颜色 0xRRGGBB（sRGB）
const TeamInfo& teamInfo(int team);

} // namespace jmc
