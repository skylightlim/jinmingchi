#include "JmcCrowd.h"

namespace jmc {
namespace folk {

static constexpr int NK = static_cast<int>(Kind::Count), NM = static_cast<int>(Move::Count);
// 每种人每个动作几帧（24 帧一秒），同 models/crowd.glb。列的先后同 Move
static constexpr int FRAMES[NK][NM] = {
    //        Idle Clsp Back Hips Chat Phot Self FanS Eat Pnt Clap Wave Flag Pump Cheer Shoot Rep TVCam Serve Pose Walk Run HldL HldR
    /*书生*/ {144, 144, 144, 144, 120, 96, 0, 0, 72, 96, 24, 28, 33, 21, 28, 0, 0, 0, 72, 0, 28, 0, 28, 0},
    /*工匠*/ {144, 144, 144, 144, 120, 96, 0, 0, 72, 96, 24, 28, 33, 21, 28, 0, 0, 0, 72, 0, 28, 0, 28, 0},
    /*女子*/ {144, 144, 144, 144, 120, 0, 96, 38, 72, 96, 24, 28, 33, 21, 28, 0, 0, 0, 72, 96, 28, 0, 28, 0},
    /*男孩*/ {96, 0, 0, 0, 0, 0, 0, 0, 72, 96, 19, 24, 26, 0, 28, 0, 0, 0, 0, 0, 22, 16, 0, 22},
    /*女孩*/ {96, 0, 0, 0, 0, 0, 0, 0, 72, 96, 19, 24, 26, 0, 28, 0, 0, 0, 0, 0, 22, 16, 0, 22},
    /*摄影*/ {144, 144, 144, 144, 120, 96, 0, 0, 72, 96, 24, 28, 33, 21, 28, 192, 0, 144, 0, 0, 28, 0, 28, 0},
    /*记者*/ {144, 144, 144, 144, 120, 96, 96, 0, 72, 96, 24, 28, 33, 21, 28, 0, 144, 0, 0, 0, 28, 0, 28, 0},
};
// 走一圈动作对应的步速（米每秒）
static double pace(Kind k, Move m) {
  const bool kid = k == Kind::Boy || k == Kind::Girl;
  if (kid) return m == Move::Walk || m == Move::HoldR ? 0.916 : m == Move::Run ? 2.1 : 0;
  if (k == Kind::Lady || k == Kind::Anchor) return m == Move::Walk ? 0.891 : m == Move::HoldL ? 0.810 : 0;
  return m == Move::Walk || m == Move::HoldL ? 0.915 : 0;
}

// 各场面挑动作的权重（这种人没有的动作跳过）
enum { LOBBY, COUNT, RACE, NEAR, RESULT };
struct W { Move m; double w; };
static const std::vector<W> MENU[] = {
    {{Move::Idle, 4.2}, {Move::Clasp, 2.4}, {Move::Back, 0.9}, {Move::Hips, 0.35}, {Move::Chat, 1.4}, {Move::Photo, 0.5}, {Move::Selfie, 0.2}, {Move::FanSelf, 0.8}, {Move::Eat, 0.35}},
    {{Move::Idle, 2}, {Move::Clasp, 1}, {Move::Back, 0.7}, {Move::Hips, 0.6}, {Move::Photo, 1.6}, {Move::Point, 1.0}, {Move::Chat, 0.6}, {Move::Clap, 0.8}, {Move::Flag, 0.5}, {Move::FanSelf, 0.4}, {Move::Wave, 0.3}},
    {{Move::Clap, 2.4}, {Move::Photo, 1.5}, {Move::Point, 0.65}, {Move::Idle, 2.7}, {Move::Wave, 0.55}, {Move::Pump, 0.17}, {Move::Cheer, 0.2}, {Move::Flag, 0.5}, {Move::Clasp, 0.5}, {Move::Back, 0.4}, {Move::Hips, 0.5}, {Move::Chat, 0.5}, {Move::FanSelf, 0.3}},
    {{Move::Clap, 3.0}, {Move::Photo, 1.6}, {Move::Point, 0.7}, {Move::Idle, 1.5}, {Move::Wave, 0.9}, {Move::Pump, 0.3}, {Move::Cheer, 0.45}, {Move::Flag, 0.5}, {Move::Clasp, 0.3}, {Move::Chat, 0.3}},   // 船正从面前划过
    {{Move::Clap, 3.0}, {Move::Photo, 1.3}, {Move::Cheer, 0.9}, {Move::Wave, 1.0}, {Move::Pump, 0.7}, {Move::Flag, 0.6}, {Move::Point, 0.5}, {Move::Idle, 1.4}, {Move::Chat, 0.8}, {Move::Hips, 0.3}, {Move::Clasp, 0.3}},
};
static constexpr double HOLD[][2] = {{7, 20}, {5, 12}, {4, 10}, {3, 7}, {4, 9}};   // 一个样子保持多久（秒）
static double taste(Kind k, Move m) {      // 每种人爱做什么
  switch (k) {
    case Kind::Scholar: return m == Move::Back ? 2.2 : m == Move::Clasp ? 1.4 : m == Move::Pump ? 0.5 : m == Move::Cheer ? 0.6 : 1;
    case Kind::Worker: return m == Move::Hips ? 1.6 : m == Move::Pump ? 1.4 : m == Move::Cheer ? 1.3 : 1;
    case Kind::Lady: return m == Move::Clasp ? 1.3 : m == Move::Pump ? 0.4 : 1;
    case Kind::Press: return m == Move::Photo ? 1.4 : m == Move::Hips ? 1.2 : 1;
    case Kind::Anchor: return m == Move::Photo ? 1.3 : m == Move::Selfie ? 1.5 : 1;
    case Kind::Boy: return m == Move::Cheer ? 1.6 : m == Move::Wave ? 1.4 : 1;
    case Kind::Girl: return m == Move::Cheer ? 1.4 : m == Move::Wave ? 1.5 : m == Move::Clap ? 1.3 : 1;
    default: return 1;
  }
}
static bool greeting(Move m) { return m == Move::Wave || m == Move::Flag || m == Move::Cheer || m == Move::Pump || m == Move::Clap || m == Move::Point; }
// 手在背后、腰间或握着道具时，先垂手再换动作，避免手穿过身体或道具突然换手
static bool needsRest(Move m) { return m == Move::Back || m == Move::Hips || propOf(m) != Prop::None; }
static bool snaps(Move m) { return m == Move::Photo || m == Move::Selfie || m == Move::Shoot; }

// 衣色：按参考图的配色成套选择上衣、下裳和缘边（src/wardrobe.js），和现代人的便服
using Set = unsigned[3];
static constexpr Set ROBES[] = {{0xa6c8ac, 0x394b45, 0x1e5354}, {0xe4bf91, 0x735449, 0x543233}, {0xbc4029, 0x504039, 0x392729}, {0x865280, 0x453e56, 0x532850}, {0x99ac80, 0x495c48, 0xe0bc80}, {0x556f71, 0x46453c, 0xdec58e}, {0xcf7034, 0x664030, 0xf1d9ac}, {0xece1c9, 0x5c6b69, 0x335c62}, {0x63819a, 0x303d53, 0xe1ceb0}};
static constexpr Set COATS[] = {{0xf2e4ca, 0x88b5ab, 0x235b5b}, {0xede5ce, 0x9cabba, 0x55434a}, {0xecd5c9, 0xa85b55, 0x763946}, {0xbfdad1, 0x4d847f, 0xf7e7ca}, {0xe4cfaf, 0xa65342, 0x684047}, {0xded8e8, 0x726384, 0x544770}, {0xbad2da, 0xe6c89e, 0x435772}, {0xe8e2d9, 0x859d8a, 0x314e50}};
static constexpr Set SHORT[] = {{0xbd503d, 0x503038, 0xe8ba78}, {0xd99444, 0x48433c, 0x704136}, {0x81ae98, 0x394f4a, 0xe8dcbc}, {0x6293af, 0x30445a, 0xe2cdac}, {0xdf9a91, 0x663a44, 0x953b3a}, {0xede2c7, 0x42515e, 0x276969}};
static constexpr unsigned TEE[] = {0xf2f2ee, 0x1d1f24, 0x2f4a7a, 0xb8312f, 0xe8c33a, 0x5f7f5a, 0x8a8f96, 0xd98a3a, 0x3c7ca8, 0xefe3cf}, JEANS[] = {0x2f3f5c, 0x1c1c1f, 0x7a6a50, 0x4a4f57, 0x3a4d6b},
    JACKET[] = {0x3a3f46, 0x6b5a44, 0x20252c, 0x8a7a5c, 0x2e4057, 0x5a2f2f, 0xd6d2c8}, BLAZER[] = {0xb02a34, 0x1f2f52, 0xf0ece4, 0x2b2b2f, 0x7a8fa6, 0xc98a5a, 0x3f6b5a}, SHIRT[] = {0xffffff, 0xf2ece0, 0xdfe8f2, 0x1d1f24};
static V3 rgb(unsigned h) {
  const auto c = [](unsigned v) { const double s = v / 255.0; return s < 0.04045 ? s * 0.0773993808 : std::pow(s * 0.9478672986 + 0.0521327014, 2.4); };
  return {c(h >> 16 & 255), c(h >> 8 & 255), c(h & 255)};
}
template <size_t N> static const unsigned& pick(const unsigned (&a)[N], Lcg& r) { return a[static_cast<size_t>(r.next() * static_cast<double>(N))]; }
template <size_t N> static const Set& pickSet(const Set (&a)[N], Lcg& r) { return a[static_cast<size_t>(r.next() * static_cast<double>(N))]; }
static double seedAt(double x, double z) { const double s = std::sin(x * 12.9898 + z * 78.233) * 43758.5453; return s - std::floor(s); }
static double ease(double x, double tau, double dt) { return x * (1 - std::exp(-tau * dt)); }

static constexpr double GROUND = 0.972, COPING = 1.046, STALL_GROUND = 0.9;    // 远岸步道、水边石沿、步道后面的土地面
static constexpr double WATER = -kPi / 2, SHOPS = kPi / 2;                       // 面朝水 / 面朝摊子
struct Zone { double x0 = 3, x1 = 70, z0 = -37, z1 = -25.5; };
static constexpr Zone ZONE;                                                       // 有小吃摊的那一段
static constexpr double TRUNKS[][2] = {{8.6, -30.6}, {18.9, -29.7}, {24.2, -29.3}, {34.6, -29.3}, {46.7, -28.4}, {56.2, -30.5}, {62.5, -29.6}};
static constexpr double STALL_Z = -35.1, ROWS[] = {-26.35, -27.05, -27.75, -28.5};
struct Shop { const char* name; double x, vendor; Kind keeper; };
static constexpr Shop SHOPS8[] = {{"StallHaw", 7.5, -0.15, Kind::Worker}, {"StallBun", 15, -0.25, Kind::Lady}, {"StallFruit", 22.5, -0.25, Kind::Scholar}, {"StallSkewer", 30, -0.25, Kind::Worker},
    {"StallBing", 37.5, -0.25, Kind::Lady}, {"StallDrink", 45, -0.25, Kind::Worker}, {"StallSugar", 52.5, -0.15, Kind::Lady}, {"StallWonton", 60, -0.25, Kind::Scholar}};
struct Vapour { int shop; V3 p; bool smoke; };
static constexpr Vapour VAPOURS[] = {{1, {-0.95, 1.31, 0.05}, false}, {1, {-0.55, 1.22, 0.05}, false}, {3, {0, 1.08, 0.68}, true}, {4, {-0.85, 0.95, -0.05}, true}, {5, {0.9, 1.3, -0.7}, false}, {7, {-0.8, 0.98, 0.05}, false}};
struct Chase { double x, z, r; int n; Kind k[3]; };
static constexpr Chase CHASE[] = {{8.6, -30.6, 1.05, 1, {Kind::Boy, Kind::Boy, Kind::Boy}}, {56.2, -30.5, 1.05, 2, {Kind::Girl, Kind::Boy, Kind::Boy}}, {62.5, -29.6, 1.15, 3, {Kind::Boy, Kind::Girl, Kind::Boy}}};

} // namespace folk

const char* kindName(Kind k) { static constexpr const char* N[] = {"Scholar", "Worker", "Lady", "Boy", "Girl", "Press", "Anchor"}; return N[static_cast<int>(k)]; }
const char* moveName(Move m) {
  static constexpr const char* N[] = {"Idle", "Clasp", "Back", "Hips", "Chat", "Photo", "Selfie", "FanSelf", "Eat", "Point", "Clap", "Wave", "Flag", "Pump", "Cheer", "Shoot", "Report", "TVCam", "Serve", "Pose", "Walk", "Run", "HoldL", "HoldR"};
  return N[static_cast<int>(m)];
}
double moveSeconds(Kind k, Move m) { return folk::FRAMES[static_cast<int>(k)][static_cast<int>(m)] / 24.0; }
Prop propOf(Move m) {
  switch (m) {
    case Move::Photo: case Move::Selfie: return Prop::Phone;
    case Move::Pose: case Move::FanSelf: return Prop::Fan;
    case Move::Eat: return Prop::Haw;
    case Move::Flag: return Prop::Flag;
    case Move::Shoot: return Prop::Dslr;
    case Move::TVCam: return Prop::TvCam;
    case Move::Report: return Prop::Mic;
    default: return Prop::None;
  }
}

const FaceKind& faceKind(Kind k) {
  // 肤色比网页版都往白里挪了（说好的：皮肤白）；干活的、划船的仍比读书人深一点
  static constexpr FaceKind F[] = {{0, 0, 0.42f, 0.14f, 0.45f, true, true}, {0, 0, 0.24f, 0.05f, 0.10f, false, false}, {1, 0, 0, -0.08f, 0.70f, false, true}, {0, 1, 0, -1, 0.45f, false, false}, {1, 1, 0, -1, 0.60f, false, false}, {0, 0, 0.18f, -0.12f, 0.35f, true, false}, {1, 0, 0, -0.15f, 0.60f, false, false}};
  return F[static_cast<int>(k)];
}
const FaceKind& crewFace(Crew c) { static constexpr FaceKind F[] = {{0, 0, 0.11f, -0.12f, 0.10f, false, false}, {0, 0, 0.36f, 0.12f, 0.15f, false, false}, {0, 0, 0.52f, 0.25f, 0.0f, false, false}}; return F[static_cast<int>(c)]; }
double crewSeed(int boat, int seat) { return folk::seedAt((boat * 6 + seat + 1) * 2.31 + 0.7, 5.13); }

double turnShare(const char* bone) {
  const auto is = [bone](const char* s) { for (const char* b = bone; *s; s++, b++) if (*b != *s) return false; return true; };
  if (is("skirt")) { for (const char* b = bone; *b; b++) if (*b >= '0' && *b <= '9' && b[1] == 'a') return 0.06; return 0; }   // 裙片上端随腰略转，下摆只跟布料烘好的动作走
  if (is("root") || is("thigh") || is("shin") || is("foot") || is("toe")) return 0;
  return is("hips") ? 0.10 : is("spine") ? 0.22 : is("chest") ? 0.40 : is("neck") ? 0.78 : is("head") || is("joy") ? 1 : 0.59;      // joy*：脸上管笑的小骨头，跟着头
}

// 同一种人按 x 从左到右排好队，一张脸一张脸轮着发：长一样的两个人中间总隔着那么多别的脸。走来走去的从后面往前发，那几张脸不给他们走过的那一段的人用
std::vector<int> Crowd::faces(const int (&many)[static_cast<int>(Kind::Count)]) const {
  std::vector<int> out(people_.size(), 0);
  for (int k = 0; k < static_cast<int>(Kind::Count); k++) {
    std::vector<size_t> line; const int n = std::max(1, many[k]); int walkers = 0, at = 0;
    for (size_t i = 0; i < people_.size(); i++) { const Person& p = people_[i]; if (static_cast<int>(p.kind) != k || !shown(p)) continue; if (p.place == Person::Place::Stroll) out[i] = n - 1 - walkers++ % n; else line.push_back(i); }
    std::stable_sort(line.begin(), line.end(), [this](size_t a, size_t b) { return people_[a].pos.x < people_[b].pos.x; });
    const int kept = n - std::min(walkers, n / 4);
    for (const size_t i : line) { const V3& p = people_[i].pos; if (at >= kept && p.x > 8 && p.x < 67 && p.z < 0) at = 0; out[i] = at; at = (at + 1) % n; }
  }
  return out;
}

void Loop::at(double s, V3& p, V3& dir) const {
  const double L = len(), arc = kPi * r;
  s = std::fmod(std::fmod(s, L) + L, L);
  if (s < 2 * a) { p = {cx - a + s, 0, cz + r}; dir = {1, 0, 0}; return; }
  s -= 2 * a;
  double th = kPi / 2 - s / r, ox = cx + a;
  if (s >= arc) {
    s -= arc;
    if (s < 2 * a) { p = {cx + a - s, 0, cz - r}; dir = {-1, 0, 0}; return; }
    s -= 2 * a; th = -kPi / 2 - s / r; ox = cx - a;
  }
  p = {ox + r * std::cos(th), 0, cz + r * std::sin(th)}; dir = {std::sin(th), 0, -std::cos(th)};
}

// 人多了显卡吃力，用户 2026-12-23 说可以减：照每个机位量过，总被前面的人挡着、只占几个像素的不来，桥上、楼上、岸边各留够（Tools/crowd/thin.py 算的，会改写下面这一行）。一人一位，16 进制低位在前；站位改了人数就对不上，要重算
static constexpr size_t THIN_OF = 741; static constexpr char THIN[] = "000000000000000c00020000efffffffffffff495525556aaaa0000894ffff000effffffffff750066adffff700004df74d7b13dee83bbf57ebb0000000010000102da200088e236000808eff728008eaffa10970fffff0bff701af700";
// 还想更少（开机参数 -people=250）：留下来的人里接着按这个先后走，先走的最不显眼。同一个工具一轮一轮量出来的（thin.py order）
static constexpr uint16_t LEAVES[] = {231, 229, 228, 226, 220, 225, 674, 632, 652, 315, 333, 316, 222, 666, 600, 538, 532, 405, 512, 567, 726, 204, 598, 377, 529, 218, 313, 654, 541, 675, 702, 323, 420, 410, 402, 171, 168, 447, 183, 696, 536, 572, 629, 640, 406, 216, 595, 592, 527, 375, 570, 509, 328, 324, 307, 566, 558, 330, 560, 206, 588, 431, 188, 373, 250, 626, 510, 534, 221, 327, 590, 92, 355, 571, 616, 318, 523, 557, 636, 554, 597, 497, 564, 642, 317, 372, 311, 630, 157, 153, 196, 219, 217, 248, 624, 309, 312, 593, 498, 722, 207, 82, 252, 585, 320, 495, 95, 526, 723, 493, 319, 698, 494, 430, 163, 200, 215, 634, 556, 91, 490, 633, 625, 478, 492, 586, 487, 486, 251, 627, 553, 665, 314, 628, 589, 724, 177, 522, 491, 552, 489, 620, 488, 357, 615, 596, 631, 524, 485, 515, 483, 484, 479, 576, 575, 719, 356, 391, 192, 551, 584, 371, 548, 214, 64, 547, 255, 513, 482, 539, 697, 256, 514, 499, 212, 721, 173, 181, 253, 673, 542, 213, 544, 521, 659, 587, 472, 83, 359, 619, 471, 84, 520, 594, 438, 167, 210, 699, 369, 81, 672, 358, 370, 481, 364, 518, 362, 89, 511, 65, 187, 205, 506, 361, 671, 209, 249, 257, 540, 480, 366, 211, 254, 658, 93, 158, 208, 365, 69, 85, 663, 618, 66, 368, 363, 259, 583, 73, 660, 202, 80, 67, 546, 260, 517, 78, 519, 258, 622, 90, 360, 657, 198, 550, 88, 71, 549, 543, 508, 367, 500, 68, 75, 469, 194, 86, 621, 70, 473, 470, 74, 467, 468, 466, 545, 165, 175, 190, 184, 72};
Crowd::Crowd(const Venue& venue, bool everyone, int keep) : everyone_(everyone) {
  buildMarket();
  buildAudience(venue);
  if (everyone_ && keep && people_.size() == THIN_OF) for (size_t i = 0; i < THIN_OF; i++) { const char c = THIN[i / 4]; if ((c <= '9' ? c - '0' : c - 'a' + 10) >> (i % 4) & 1) people_[i].raceOnly = true; }
  if (everyone_ && keep && people_.size() == THIN_OF && std::size(LEAVES) > 1) { int here = 0; for (const Person& p : people_) here += !p.raceOnly; for (const uint16_t i : LEAVES) { if (here <= keep) break; if (!people_[i].raceOnly) { people_[i].raceOnly = true; here--; } } }
  if (everyone_) dress();
  for (Person& p : people_) if (p.place == Person::Place::Bank || p.place == Person::Place::High || p.place == Person::Place::Row) choose(p, folk::LOBBY, true);
}

// 网页版一种人只有八九套衣色，远看没事；Unreal 里站在近处的两个人常常撞衫。这里一人一个色：先照原来那套染深染浅一点、掺一点别的色，和身边的人还是太像就换一套差得最多的。用自己的随机数，站位、动作不受影响
void Crowd::dress() {
  using namespace folk;
  const auto lab = [](const V3& c) {                                               // OKLab：两个颜色看着差多少
    const double l = std::cbrt(0.4122214708 * c.x + 0.5363325363 * c.y + 0.0514459929 * c.z), m = std::cbrt(0.2119034982 * c.x + 0.6806995451 * c.y + 0.1073969566 * c.z), s = std::cbrt(0.0883024619 * c.x + 0.2817188376 * c.y + 0.6299787005 * c.z);
    return V3{0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s};
  };
  Lcg r(1147); std::vector<size_t> done;
  for (size_t i = 0; i < people_.size(); i++) {
    Person& p = people_[i];
    if (p.raceOnly) continue;
    if (p.place != Person::Place::Press && p.kind != Kind::Press && p.kind != Kind::Anchor) {
      const Set* sets = p.kind == Kind::Lady ? COATS : p.kind == Kind::Boy || p.kind == Kind::Girl ? SHORT : ROBES;
      const int n = static_cast<int>(p.kind == Kind::Lady ? std::size(COATS) : p.kind == Kind::Boy || p.kind == Kind::Girl ? std::size(SHORT) : std::size(ROBES));
      Dye best = p.dye; double far = -1;
      for (int k = 0; k <= n; k++) {                                                // 第 0 次是原来那套；够不同就不用再挑
        const Set& t = sets[(k + static_cast<int>(p.seed * n)) % n]; const V3 base = k ? rgb(t[0]) : p.dye.tunic, other = rgb(sets[static_cast<size_t>(r.next() * n)][0]);
        const double mix = 0.24 * r.next(), deep = 0.84 + 0.22 * r.next();
        const Dye d{(base * (1 - mix) + other * mix) * deep, k ? rgb(t[1]) : p.dye.pants, k ? rgb(t[2]) : p.dye.accent}; const V3 a = lab(d.tunic); double least = 9;
        for (const size_t j : done) {
          const Person& q = people_[j]; const bool pair = p.unit >= 0 && p.unit == q.unit, still = p.place != Person::Place::Stroll && q.place != Person::Place::Stroll;
          if (pair || (still && std::fabs(q.pos.y - p.pos.y) < 1 && std::hypot(q.pos.x - p.pos.x, q.pos.z - p.pos.z) < 1.9)) least = std::min(least, (lab(q.dye.tunic) - a).len());
        }
        if (least > far) { far = least; best = d; }
        if (far > 0.09) break;
      }
      p.dye = best;
    }
    done.push_back(i);
  }
}

Dye Crowd::dye(Kind kind, Lcg& r) const {
  using namespace folk;
  if (kind == Kind::Press) { const V3 a = rgb(pick(TEE, r)), b = rgb(pick(JEANS, r)), c = rgb(pick(JACKET, r)); return {a, b, c}; }
  if (kind == Kind::Anchor) { const V3 a = rgb(pick(BLAZER, r)), b = rgb(pick(JEANS, r)), c = rgb(pick(SHIRT, r)); return {a, b, c}; }
  const Set& s = kind == Kind::Lady ? pickSet(COATS, r) : kind == Kind::Boy || kind == Kind::Girl ? pickSet(SHORT, r) : pickSet(ROBES, r);
  const double d = 0.88 + r.next() * 0.18, h = 0.84 + r.next() * 0.2;            // 同色衣服有轻微深浅变化
  return {rgb(s[0]) * d, rgb(s[1]), rgb(s[2]) * h};
}

// ---------- 小吃摊、散步的 ----------
Person* Crowd::actor(Person::Place place, Kind kind, Move move, double x, double z, double face) {
  using namespace folk;
  Person p; p.place = place; p.kind = kind; p.a = p.b = move; p.face = face;
  p.dye = dye(kind, mrnd_); p.clock = mrnd_.next() * moveSeconds(kind, move); p.nat = pace(kind, move);
  p.pos = {x, place == Person::Place::Stroll ? GROUND : z >= -26.6 ? COPING : z < -33.5 ? STALL_GROUND : GROUND, z};
  if (place != Person::Place::Stroll) p.rate = lerpd(0.78, 1, seedAt(x, z));       // 错开呼吸、转头和招呼的节奏
  p.seed = seedAt(static_cast<double>(people_.size()) * 3.17 + 0.5, static_cast<double>(std::char_traits<char>::length(kindName(kind))) * 1.3 + 0.2);
  people_.push_back(p); return &people_.back();
}

void Crowd::buildMarket() {
  using namespace folk; using P = Person::Place;
  Lcg& R = mrnd_;
  people_.reserve(1200);
  for (const Shop& s : SHOPS8) {
    const std::string nm = s.name;
    stalls_.push_back({s.name, {s.x, STALL_GROUND, STALL_Z}});
    actor(P::Stall, s.keeper, Move::Serve, s.x, STALL_Z + s.vendor, WATER);         // 摊主：招呼、递东西
    const double cz = STALL_Z + (nm == "StallWonton" ? 2.9 : 1.65); const int n = 1 + static_cast<int>(R.next() * 2.2);
    for (int j = 0; j < n; j++) {                                                    // 摊前买东西的
      const bool kid = R.next() < 0.3;
      static constexpr Kind ADULT[] = {Kind::Scholar, Kind::Worker, Kind::Lady, Kind::Lady};
      const Kind k = kid ? (R.next() < 0.5 ? Kind::Boy : Kind::Girl) : ADULT[static_cast<size_t>(R.next() * 4)];
      const Move m = kid ? (nm == "StallHaw" || nm == "StallSugar" ? Move::Eat : Move::Idle) : (nm == "StallHaw" && R.next() < 0.6 ? Move::Eat : Move::Idle);
      const double x = s.x + (j - (n - 1) / 2.0) * 0.75 + (R.next() - 0.5) * 0.3, z = cz + (R.next() - 0.5) * 0.3, f = SHOPS + (R.next() - 0.5) * 0.6;
      actor(P::Stall, k, m, x, z, f);
    }
  }
  for (const Vapour& v : VAPOURS) emitters_.push_back({V3{SHOPS8[v.shop].x, STALL_GROUND, STALL_Z} + v.p, v.smoke});

  // 散步：一家人牵着手、两口子并排、一个人走。一组一个「车位」，沿环路排开；追上前面那组就跟在后面放慢
  loops_.push_back({32, -31.6, 20.48, 1.115});
  struct Group { char g; Kind a, b; };
  static constexpr Group GROUPS[] = {{'f', Kind::Scholar, Kind::Boy}, {'1', Kind::Worker, Kind::Worker}, {'f', Kind::Lady, Kind::Girl}, {'2', Kind::Scholar, Kind::Lady}, {'f', Kind::Worker, Kind::Girl}, {'1', Kind::Scholar, Kind::Scholar},
      {'2', Kind::Worker, Kind::Lady}, {'f', Kind::Lady, Kind::Boy}, {'1', Kind::Lady, Kind::Lady}, {'2', Kind::Lady, Kind::Lady}, {'f', Kind::Scholar, Kind::Girl}, {'1', Kind::Worker, Kind::Worker}};
  static constexpr int NG = static_cast<int>(std::size(GROUPS));
  const auto walker = [&](Kind k, Move m, int unit, double ds, double off, double trail) { Person* p = actor(P::Stroll, k, m, 0, 0, 0); p->path = 0; p->unit = unit; p->ds = ds; p->off = off; p->trail = trail; };
  for (int i = 0; i < NG; i++) {
    const Group& g = GROUPS[i];
    const double sp = 0.95 * (g.g == 'f' ? std::min(pace(g.a, Move::HoldL), pace(g.b, Move::HoldR)) : g.g == '2' ? std::min(pace(g.a, Move::Walk), pace(g.b, Move::Walk)) : pace(g.a, Move::Walk));
    units_.push_back({(i + 0.06 * ((i * 7) % 5)) * loops_[0].len() / NG, sp, sp});
    if (g.g == 'f') { walker(g.a, Move::HoldL, i, 0, 0, 0); walker(g.b, Move::HoldR, i, 0, 0.55, 0.12); }   // 小孩在大人左边 55 厘米、稍后 12 厘米，手够得到
    else if (g.g == '2') { walker(g.a, Move::Walk, i, 0, 0, 0); walker(g.b, Move::Walk, i, 0.15, 0.62, 0); }
    else walker(g.a, Move::Walk, i, 0, 0, 0);
  }
  // 追着跑的小孩：绕着柳树转圈追，按向心加速度略朝内倾
  for (const Chase& c : CHASE) {
    loops_.push_back({c.x, c.z, 0, c.r}); const int path = static_cast<int>(loops_.size()) - 1;
    for (int i = 0; i < c.n; i++) {
      const double s = -i * loops_.back().len() / c.n + R.next();
      Person* p = actor(P::Stroll, c.k[i], Move::Run, 0, 0, 0);
      p->path = path; p->s = s; p->sp = pace(c.k[i], Move::Run) * 0.84;
      p->lean = std::atan(p->sp * p->sp / (9.81 * c.r)) * 0.55; p->yaw = std::min(0.32, 0.18 * p->sp / c.r);
    }
  }
  // 拍照：姑娘拿团扇摆姿势，站在两个摊子中间；对面有人举手机给她拍
  for (const double x : {18.75, 41.25}) { actor(P::Fixed, Kind::Lady, Move::Pose, x, -35.25, WATER + 0.25); actor(P::Fixed, x > 30 ? Kind::Worker : Kind::Scholar, Move::Photo, x + 0.45, -33.58, SHOPS + 0.26); }
  // 自拍：姑娘举高手机，旁边的人凑过来
  for (const double x : {12.2, 49.4}) { actor(P::Fixed, Kind::Lady, Move::Selfie, x, -29.55, WATER + 0.15); actor(P::Fixed, x < 30 ? Kind::Worker : Kind::Lady, Move::Idle, x - 0.47, -29.1, WATER + 0.5); }
  // 前排静候的
  for (int i = 0; i < 9; i++) {
    const double x = lerpd(6, 66, (i + R.next() * 0.6) / 9); const bool kid = R.next() < 0.3;
    bool tree = false; for (const auto& q : TRUNKS) tree = tree || std::hypot(x - q[0], ROWS[0] - q[1]) < 0.8;
    if (tree) continue;
    static constexpr Kind ADULT[] = {Kind::Scholar, Kind::Worker, Kind::Lady};
    const Kind k = kid ? (R.next() < 0.5 ? Kind::Boy : Kind::Girl) : ADULT[static_cast<size_t>(R.next() * 3)];
    const double f = WATER + (R.next() - 0.5) * 0.4;
    actor(P::Fixed, k, kid || i % 3 == 0 ? Move::Idle : Move::Clasp, x, ROWS[0] - 0.05, f);
  }
}

// ---------- 看客 ----------
void Crowd::buildAudience(const Venue& venue) {
  using namespace folk; using namespace course; using P = Person::Place;
  // 站位（scene3d.js 的 _places）：远岸临水两排、仙桥、水心殿台、楼上平座
  struct Spot { double x, y, z, face; bool kid, bank, front; };
  std::vector<Spot> spots; Lcg q(21);
  const auto skip = [&q] { for (int i = 0; i < 10; i++) q.next(); };
  for (const double row : {27.0, 27.9}) for (double x = -40; x < 200; x += lerpd(0.9, 1.5, q.next())) {
    if (x > HALL_X - 4 && x < HALL_X + 4) continue;                                  // 仙桥落脚处
    if (row > 27.5 && q.next() < 0.7) continue;
    const bool kid = row < 27.5 && q.next() < 0.16;                                  // 前排的小孩
    const double px = x + (q.next() - 0.5) * 0.3, pz = -(row + (q.next() - 0.5) * 0.4);
    bool bad = false;
    for (const Venue::Trunk& t : venue.trunks) bad = bad || std::hypot(px - t.x, pz - t.z) < t.r + 0.32;   // 让开树干
    for (const Spot& o : spots) bad = bad || (std::fabs(o.x - px) < 0.5 && std::hypot(o.x - px, o.z - pz) < 0.5);
    if (bad) { skip(); continue; }
    spots.push_back({px, GROUND, pz, WATER, kid, true, row < 27.5}); skip();
  }
  for (double s = 0.08; s < 0.95; s += 0.035) for (const double side : {-1.3, -0.5}) {   // 仙桥：两排都朝赛道看
    const double y = 8 + 17 * s, h = 1.6 - 0.65 * s + 2.8 * std::sin(kPi * s);
    if (q.next() < 0.75) { const double x = HALL_X + side + (q.next() - 0.5) * 0.3; spots.push_back({x, h, -y, std::atan2(-y, POLE_X - 20 - x), false, false, false}); skip(); }
  }
  for (int i = 0; i < 46; i++) {                                                     // 水心殿台：面朝台外，再往赛道那边侧过去
    const double a = (i / 46.0) * kPi * 2, x = HALL_X + std::cos(a) * 8.2, y = std::sin(a) * 7.2;
    if (std::fabs(std::sin(a)) > 0.95 && std::sin(a) > 0) continue;
    const double o = std::atan2(y, x - HALL_X);
    spots.push_back({x, 1.6, -y, o + (o < 0 ? -1 : 1) * std::min(kPi - std::fabs(o), 1.0), false, false, false}); skip();
  }
  for (const V3& b : venue.balconies) { spots.push_back({b.x, b.y, b.z, WATER, false, false, false}); skip(); }

  Lcg& R = rnd_;
  const auto kindFor = [&R](bool kid, double modern) {
    if (kid) return R.next() < 0.5 ? Kind::Boy : Kind::Girl;
    if (R.next() < modern) return R.next() < 0.5 ? Kind::Press : Kind::Anchor;
    static constexpr Kind K[] = {Kind::Scholar, Kind::Worker, Kind::Lady, Kind::Lady, Kind::Scholar, Kind::Worker, Kind::Lady};
    return K[static_cast<size_t>(R.next() * 7)];
  };
  const auto make = [&](P place, double x, double y, double z, double face, Kind kind) -> Person& {
    Person p; p.place = place; p.kind = kind; p.pos = {x, y, z}; p.face = face;
    p.scale = kind == Kind::Boy || kind == Kind::Girl ? lerpd(0.92, 1.06, R.next()) : lerpd(0.94, 1.05, R.next());
    p.dye = dye(kind, R); p.eager = R.next(); p.rate = lerpd(0.84, 1.04, R.next());
    p.look[0] = lerpd(0.55, 0.95, R.next()); p.look[1] = lerpd(-4, 9, R.next()); p.look[2] = lerpd(0.46, 0.76, R.next());
    p.seed = seedAt(x, z);
    people_.push_back(p); return people_.back();
  };
  int n = 0;
  const size_t first = people_.size();
  for (const Spot& s : spots) {
    if (s.bank && s.z > -28.6 && s.x > 146.6 && s.x < 152.4) continue;               // 扛摄像机的站在这儿
    const Kind k = kindFor(s.kid, s.front ? 0.08 : 0.1);
    const double z = s.bank && s.x > 141.5 && s.x < 157.7 ? std::min(s.z, -27.18) : s.z;   // 隔离绳后面给伸到身前的手和衣袖留地方
    const double f = s.face + (R.next() - 0.5) * (s.bank ? 0.6 : 0.3);
    Person& p = make(s.bank ? P::Bank : P::High, s.x, s.y, z, f, k);
    p.raceOnly = s.x > ZONE.x0 && s.x < ZONE.x1 && s.z < ZONE.z1 && s.z > ZONE.z0; p.front = s.front;
    // 沿岸前排隔一段一个拿长焦跟拍的摄影师（记者区附近不放）
    if (s.front && s.bank && !s.kid && (n++ % 41) == 20 && std::fabs(s.x - 148) > 12) { p.kind = Kind::Press; p.dye = dye(Kind::Press, R); p.fixedShoot = true; p.look[0] = 1; p.look[1] = 2; p.look[2] = 1.4; }
    if (!s.bank) { p.look[0] *= 0.6; p.look[2] = 0.9; }                              // 桥上、台上、楼上的人只略微转
  }
  // 楼上平座有几处站位挨得太近（网页版离得远看不出两个人叠在一起），这里只留一个
  if (everyone_) for (size_t i = first; i < people_.size(); i++) for (size_t k = first; k < i; k++) {
    const V3 d = people_[i].pos - people_[k].pos;
    if (people_[i].place == P::High && !people_[k].raceOnly && std::fabs(d.y) < 1 && std::hypot(d.x, d.z) < 0.5) people_[i].raceOnly = true;
  }
  // 摊子前几排
  std::vector<std::pair<double, double>> taken, mine;
  for (const Person& p : people_) if (p.place == P::Fixed) taken.push_back({p.pos.x, p.pos.z});
  for (int ri = 0; ri < 4; ri++) for (double x = ZONE.x0 + 0.6; x < ZONE.x1 - 0.5; x += lerpd(0.55, 0.95, R.next())) {
    if (ri == 3 && R.next() < 0.45) continue;
    const double px = x + (R.next() - 0.5) * 0.25, pz = ROWS[ri] + (R.next() - 0.5) * 0.3;
    bool bad = false;
    for (const auto& t : TRUNKS) bad = bad || std::hypot(px - t[0], pz - t[1]) < 0.75;
    for (const Chase& c : CHASE) bad = bad || std::hypot(px - c.x, pz - c.z) < c.r + 0.55;
    for (const auto& t : taken) bad = bad || std::hypot(px - t.first, pz - t.second) < 0.6;
    for (const auto& t : mine) bad = bad || (std::fabs(px - t.first) < 0.52 && std::hypot(px - t.first, pz - t.second) < 0.52);   // 两人中心至少隔 0.52 米：不挤进彼此身子里
    if (bad) continue;
    mine.push_back({px, pz});
    const double f = WATER + (R.next() - 0.5) * 0.7; const bool kid = ri == 0 && R.next() < 0.22;
    const Kind k = kindFor(kid, 0.07);
    make(P::Row, px, ri == 0 ? COPING : GROUND, pz, f, k).front = ri == 0;
  }
  // 终点旁记者区：四个摄影师站在岸边石沿上，对着来的船；出镜记者背对着水、面朝摄像机；扛摄像机的在对面
  const auto hero = [&](Kind k, Move m, double x, double y, double z, double face, const Dye& d) -> Person& {
    Person p; p.place = P::Press; p.kind = k; p.a = p.b = m; p.pos = {x, y, z}; p.face = face; p.dye = d; p.clock = R.next() * moveSeconds(k, m); p.seed = seedAt(x, z);
    people_.push_back(p); return people_.back();
  };
  static constexpr unsigned TOP[] = {0x1c1d21, 0x2f3d55, 0x5a5f66}, OVER[] = {0x8a7a5c, 0x1c1d21, 0x3f4a3a};
  const auto camera = [](int j) { return Dye{rgb(TOP[j % 3]), rgb(j % 2 ? 0x1c1d21 : 0x8a7a5c), rgb(OVER[j % 3])}; };
  static constexpr double PEN[][2] = {{143.2, -25.55}, {145.9, -25.7}, {152.6, -25.5}, {154.4, -25.75}};
  for (int j = 0; j < 4; j++) { const double ahead = lerpd(-3, 6, R.next()); hero(Kind::Press, Move::Shoot, PEN[j][0], COPING, PEN[j][1], -kPi * 0.74, camera(j)).look[1] = ahead; }
  hero(Kind::Anchor, Move::Report, 149.5, COPING, -25.75, kPi / 2, {rgb(0xb02a34), rgb(0x1d1f24), rgb(0xf4f1ea)});
  hero(Kind::Press, Move::TVCam, 149.6, GROUND, -28.1, -kPi / 2 + 0.04, camera(1));
}

// 给一个人挑下一个样子
void Crowd::choose(Person& p, int mode, bool now) {
  using namespace folk;
  const bool fresh = p.mode < 0;
  // 换场、船驶近同时发生时，不从半截姿势突然跳回某个动作
  if (!now && !fresh && time_ < p.t0 + FADE) { p.next = p.t0 + FADE; return; }
  Lcg& R = rnd_;
  const Move last = p.b; const bool resting = !fresh && (needsRest(last) || greeting(last));
  Move clip = Move::Idle;
  if (p.fixedShoot) clip = Move::Shoot;
  else if (!resting) {
    const bool loud = mode == RACE || mode == NEAR || mode == RESULT;
    double tot = 0; std::vector<W> opts;
    for (const W& o : MENU[mode]) {
      if (moveSeconds(p.kind, o.m) <= 0 || (!fresh && last != Move::Idle && needsRest(o.m))) continue;
      double w = o.w * taste(p.kind, o.m);
      if (loud && (o.m == Move::Cheer || o.m == Move::Pump || o.m == Move::Wave)) w *= 0.4 + 1.2 * p.eager;   // 有的人爱喊，有的人只看
      if (!fresh && o.m == last) w *= 0.25;                                          // 少挑刚做过的
      opts.push_back({o.m, w}); tot += w;
    }
    double r = R.next() * tot; clip = opts.back().m;
    for (const W& o : opts) if ((r -= o.w) <= 0) { clip = o.m; break; }
  }
  p.mode = mode;
  // 短促的助威只做两三下；计入反应和抬手的时间，留出自然的停顿
  const double lo = greeting(clip) ? 2.6 : resting && mode != LOBBY ? 2.0 : HOLD[mode][0], hi = greeting(clip) ? 4.1 : resting && mode != LOBBY ? 4.0 : HOLD[mode][1];
  p.next = time_ + lerpd(lo, hi, R.next());
  const double ph = R.next() * 10;
  if (now || fresh) { p.a = p.b = clip; p.phA = p.phB = ph; p.t0 = -100; }
  else if (p.b != clip) { p.a = p.b; p.phA = p.phB; p.b = clip; p.phB = ph; p.t0 = time_ + R.next() * 0.35; }
}

bool Crowd::shown(const Person& p) const {
  if (everyone_) return !p.raceOnly;
  const bool lobby = phase_ == Phase::Lobby;
  return p.place == Person::Place::Row || p.place == Person::Place::Stall || p.place == Person::Place::Fixed || p.place == Person::Place::Stroll ? lobby : !(p.raceOnly && lobby);
}

Pose Crowd::pose(const Person& p) const {
  Pose o{}; const auto wrap = [&p](Move m, double t) { const double L = moveSeconds(p.kind, m); return L > 0 ? std::fmod(std::fmod(t, L) + L, L) : 0; };
  if (p.place == Person::Place::Bank || p.place == Person::Place::High || p.place == Person::Place::Row) {
    o.a = p.a; o.b = p.b; o.timeA = time_ * p.rate + p.phA; o.timeB = time_ * p.rate + p.phB; o.blend = p.a == p.b ? 1 : smoothstep(time_, p.t0, p.t0 + FADE);
    // 举起前拿出道具，放下后才收起，避免手机在半空中闪现
    o.prop = time_ < p.t0 + FADE * (propOf(p.a) != Prop::None ? 0.86 : 0.14) ? propOf(p.a) : propOf(p.b);
  } else { o.a = o.b = p.b; o.timeA = o.timeB = p.clock; o.blend = 1; o.prop = propOf(p.b); }
  const auto joy = [](Move m) { return m == Move::Cheer ? 1.0 : m == Move::Clap ? 0.6 : m == Move::Pump ? 0.75 : m == Move::Wave ? 0.45 : m == Move::Pose || m == Move::Selfie ? 0.6 : 0.0; };
  const auto aim = [](Move m) { return m == Move::Photo || m == Move::Shoot ? 1.0 : 0.0; };
  o.joy = lerpd(joy(o.a), joy(o.b), o.blend); o.aim = lerpd(aim(o.a), aim(o.b), o.blend); o.timeA = wrap(o.a, o.timeA); o.timeB = wrap(o.b, o.timeB);
  return o;
}

void Crowd::stroll(double dt) {
  using namespace folk;
  if (dt > 0) {                            // 前面那组离得近了就放慢，跟它同速；车距 = 1.6 米 + 1.4 秒的路
    const double L = loops_[0].len(); const size_t n = units_.size();
    std::vector<std::pair<double, size_t>> o;
    for (size_t i = 0; i < n; i++) o.push_back({std::fmod(std::fmod(units_[i].s, L) + L, L), i});
    std::stable_sort(o.begin(), o.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (size_t i = 0; i < n; i++) {
      const double d = std::fmod(o[(i + 1) % n].first - o[i].first + L, L), gap = d > 0 ? d : L; Unit& u = units_[o[i].second];
      u.v += clampd(std::min(u.v0, std::max(0.0, (gap - 1.6) / 1.4)) - u.v, -1.5 * dt, 0.6 * dt);
    }
    for (Unit& u : units_) u.s += u.v * dt;
  }
  for (Person& p : people_) {
    if (p.place != Person::Place::Stroll && p.place != Person::Place::Stall && p.place != Person::Place::Fixed) continue;
    double el = dt * p.rate;
    if (p.path >= 0) {
      if (p.unit >= 0) p.s = units_[static_cast<size_t>(p.unit)].s + p.ds; else p.s += p.sp * dt;
      V3 q, d; loops_[static_cast<size_t>(p.path)].at(p.s, q, d);
      q += V3{d.z, 0, -d.x} * p.off; q += d * -p.trail;
      if (p.moved && p.nat > 0 && dt > 0) el = std::hypot(q.x - p.pos.x, q.z - p.pos.z) / p.nat;   // 脚步按实际走过的距离算：不打滑
      p.pos.x = q.x; p.pos.z = q.z; p.face = std::atan2(-d.z, d.x); p.moved = true;
    }
    p.clock += el;
  }
}

void Crowd::flash(double dt) {
  using namespace folk;
  if (phase_ == Phase::Lobby) return;
  flashIn_ -= dt;
  for (int guard = 0; flashIn_ < 0 && guard < 8; guard++) {
    flashIn_ += -std::log(1 - frnd_.next() * 0.999) / (phase_ == Phase::Count ? 1.5 : phase_ == Phase::Result ? 7 : 4);
    std::vector<const Person*> c;
    for (const Person& p : people_) if (shown(p) && p.place != Person::Place::Stall && p.place != Person::Place::Stroll && time_ >= p.t0 + FADE && snaps(p.b)) c.push_back(&p);
    if (c.empty()) return;
    const Person* p = c[static_cast<size_t>(frnd_.below(static_cast<int>(c.size())))];
    for (int k = 0; k < 4 && std::fabs(p->pos.x - lookX_) > 18; k++) p = c[static_cast<size_t>(frnd_.below(static_cast<int>(c.size())))];   // 多半在船附近
    const double f = p->face + p->yaw;
    flashes_.push_back({p->pos.x + std::cos(f) * 0.42, p->pos.y + (p->b == Move::Selfie ? 1.75 : 1.55) * p->scale, p->pos.z - std::sin(f) * 0.42});
  }
}

void Crowd::update(Phase phase, double lead, double t, double dt) {
  using namespace folk;
  time_ = t;
  // 看哪儿：倒数时看起点，比赛时看领先的船（往前一点），夺标后看终点；候场时各看各的
  const double tx = phase == Phase::Count ? 6 : phase == Phase::Race ? lead + 2 : phase == Phase::Result ? std::max(lead, 136.0) : lookX_;
  lookX_ += ease(tx - lookX_, 3, dt);
  lookW_ += ease((phase == Phase::Lobby ? 0 : phase == Phase::Count ? 0.55 : 1) - lookW_, 1.5, dt);
  const auto watcher = [](const Person& p) { return p.place == Person::Place::Bank || p.place == Person::Place::High || p.place == Person::Place::Row; };
  if (!started_ || phase != phase_) {      // 换场面：大家先后反应过来（开划那一下快，别的慢一点）
    const double spread = phase == Phase::Race ? 2 : phase == Phase::Result ? 2.6 : 4;
    if (started_ || phase != Phase::Lobby) for (Person& p : people_) if (watcher(p)) p.next = t + rnd_.next() * spread;
    phase_ = phase; started_ = true;
  }
  const int base = phase == Phase::Lobby ? LOBBY : phase == Phase::Count ? COUNT : phase == Phase::Race ? RACE : RESULT;
  int budget = 80;
  for (Person& p : people_) {
    if (watcher(p)) {
      int mode = base;
      if (base == RACE && (p.place == Person::Place::Bank || (everyone_ && p.place == Person::Place::Row))) {   // 船划到面前的那一段：提前一点来劲
        const double d = p.pos.x - lookX_;
        if (d > -10 && d < 16) { mode = NEAR; if (p.mode != NEAR) { p.next = std::min(p.next, t + rnd_.next() * 0.9); p.mode = NEAR; } }
      }
      if (t >= p.next && budget-- > 0) choose(p, mode, false);
      const double d = wrapAngle(std::atan2(p.pos.z, lookX_ + p.look[1] - p.pos.x) - p.face);
      p.yaw = clampd(d, -p.look[2], p.look[2]) * p.look[0] * lookW_;
    } else if (p.place == Person::Place::Press) {
      if (p.b == Move::Shoot) p.yaw += ease((phase == Phase::Lobby ? 0 : clampd(std::atan2(p.pos.z, lookX_ + p.look[1] - p.pos.x) - p.face, -0.68, 0.68)) - p.yaw, 2.5, dt);
      p.clock += dt;
    }
  }
  stroll(dt);
  flash(dt);
}

} // namespace jmc
