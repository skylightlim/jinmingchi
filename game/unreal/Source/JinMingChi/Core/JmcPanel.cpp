#include "JmcHud.h"
#include "JmcDrone.h"
#include <algorithm>
#include <cstdio>

namespace jmc {
// A second hanging silk to the left of the existing join card. Hit boxes and
// text use the same rem coordinates, including when the viewport is letterboxed.
void Hud::panel(const Game& g, const Stage& s, double W, double H) {
  Desk& d = *desk;
  d.buttons.clear();
  const bool board = d.page == Desk::Board, lobbyNow = g.phase() == Phase::Lobby;
  constexpr unsigned gold = 0xffd27a, ivory = 0xfff4dc, dull = 0xbbc9d8, deep = 0x101a30, line = 0x48576b;
  const double x = 5, y = H / 2 - 24;
  const auto label = [&](const std::string& t, double left, double cy, double size, unsigned color = 0xfff4dc, double align = 0, double max = 40, Font font = Font::Song) {
    text(t, x + left, y + cy, std::min(size, max / std::max(1.0, em(t, font))), font, rgb(color), align);
  };
  const auto rule = [&](double cy) { box(x, y + cy, 40, 0.07, 0, rgb(line)); };
  const auto button = [&](Desk::Action act, int value, const std::string& t, double left, double cy, double w, bool selected = false, bool enabled = true, bool primary = false) {
    const bool focused = enabled && d.focus == static_cast<int>(d.buttons.size());
    if (enabled) d.buttons.push_back({act, value, x + left, y + cy - 1.75, w, 3.5});
    HudCmd& b = box(x + left, y + cy - 1.75, w, 3.5, 0.3, rgb(!enabled ? 0x182238 : selected ? gold : 0x22334b));
    b.borderW = focused ? 0.17 : 0.07; b.border = rgb(focused ? ivory : selected ? gold : line);
    if (primary && enabled) image("win_plaque", x + left + 0.12, y + cy - 1.63, w - 0.24, 3.26, 1);
    label(t, left + w / 2, cy, 1.46, !enabled ? 0x96a6bc : selected ? deep : ivory, 0.5, w - 1);
  };
  static constexpr const char* BADGE[] = {"win_badge_red", "win_badge_green", "win_badge_gold"};
  const auto badge = [&](int lane, double left, double cy, double size) {
    image(BADGE[lane], x + left, y + cy - size / 2, size, size, 1);
  };
  char b[96];
  for (double dx : {6.0, 34.0}) box(x + dx, 0, 0.12, y, 0, rgb(0xab8043));
  auto& bg = box(x - 2, y, 44, 48, 0.1, rgb(0x0e1b30, 0.97));
  bg.border = rgb(0xc49a57); bg.borderW = 0.12; bg.shadow = rgb(0, 0.65); bg.shadowBlur = 2.5; bg.shadowY = 0.7;
  image("win_rod_card", x - 3.4, y - 1.1, 46.8, 2.2, 1);
  image("win_roller_card", x - 3.4, y + 46.9, 46.8, 2.2, 1);
  label(board ? "Fastest boats" : "Race control", 0, 3.65, 2.65, gold);
  if (board) {
    label("100 m", 40, 3.65, 2, ivory, 1);
    label("TEAM", 5, 7.4, 1.1, dull); label("DRUM", 26.8, 7.4, 1.1, dull, 0.5); label("BEST TIME", 40, 7.4, 1.1, dull, 1);
    const auto& best = g.records().best();
    if (best.empty()) {
      image("win_bell", x + 18.4, y + 14, 3.2, 10, 1);
      label("No finish times yet", 20, 28, 2.1, ivory, 0.5);
      label("Row the full 100 m to set the first record.", 20, 31, 1.4, dull, 0.5);
    }
    for (size_t i = 0; i < best.size(); ++i) {
      const TimeTrial& q = best[i]; const double cy = 10.65 + static_cast<double>(i) * 4.27;
      const unsigned color = i == 0 ? gold : ivory;
      rule(cy - 2.1); label(std::to_string(i + 1), 0, cy, 1.55, color);
      badge(q.lane, 2.0, cy, 2.55);
      label(q.name, 5.1, cy, 1.82, color, 0, 17.5);
      label(q.real ? "Real" : "Game", 26.8, cy, 1.35, dull, 0.5);
      std::snprintf(b, sizeof b, "%d.%03ds", q.ms / 1000, q.ms % 1000);
      label(b, 40, cy, 1.85, color, 1, 9.5, Font::Mono);
    }
    rule(43.2); label("Best finish per team", 0, 45.2, 1.25, dull);
    label("L   Close", 40, 45.2, 1.25, gold, 1);
    return;
  }

  label(g.demo() ? "Demo" : lobbyNow ? "Lobby" : g.phase() == Phase::Race ? "Racing" :
        g.phase() == Phase::Count ? "Countdown" : "Finish", 29.5, 3.7, 1.45, dull, 1);
  button(Desk::Go, Desk::Closed, "Close", 32, 3.7, 8);
  const char* pages[] = {"Race", "Camera", "Drum", "Graphics"};
  for (int i = 0; i < 4; ++i) button(Desk::Go, i + 1, pages[i], 10.15 * i, 8.6, 9.55, d.page == i + 1);
  if (d.page == Desk::Race) {
    label("TEAM", 0, 13, 1.18, dull); label("CREW", 24, 13, 1.18, dull, 0.5);
    if (!lobbyNow) label("METRES", 40, 13, 1.18, dull, 1);
    for (int i = 0; i < g.boats(); ++i) {
      const double cy = 16.3 + 4.6 * i; badge(i, 0, cy, 3.1);
      label(g.teamName(i), 4, cy, 1.72, ivory, 0, 17.2);
      label(std::to_string(g.crew(i)) + " / 4", 24, cy, 1.48, dull, 0.5);
      if (lobbyNow) button(Desk::Name, i, "Rename", 30, cy, 10);
      else { std::snprintf(b, sizeof b, "%.1f", std::min(cfg::LEN, g.dist(i))); label(b, 40, cy, 1.55, gold, 1); }
    }
    label(!d.message.empty() ? d.message : lobbyNow ? "Auto-start waits while controls are open." : "Reset keeps phones seated and clears ready votes.", 0, 29, 1.33, d.message.empty() ? dull : gold);
    button(Desk::Start, 0, g.players().empty() ? "Start demo" : "Start race", 0, 32.7, 19.5, false, lobbyNow, true);
    button(Desk::Reset, 0, "Reset now", 20.5, 32.7, 19.5);
    rule(36);
    const auto& best = g.records().best();
    if (best.empty()) label("No finish times yet", 0, 38.5, 1.5, dull);
    else {
      const auto& q = best.front(); std::snprintf(b, sizeof b, "%.3f s", q.ms * 0.001);
      label("Best", 0, 38.5, 1.45, dull); label(q.name, 4.8, 38.5, 1.55, gold, 0, 23);
      label(b, 40, 38.5, 1.45, ivory, 1, 10, Font::Mono);
    }
    button(Desk::Go, Desk::Board, "View times", 0, 42, 14);
    button(Desk::Clear, 0, d.confirm ? "Confirm clear" : "Clear times", 14.7, 42, 15, false, !best.empty(), d.confirm);
    button(Desk::Sound, 0, d.muted ? "Unmute" : "Mute", 30.4, 42, 9.6);
  } else if (d.page == Desk::Camera) {
    label("CAMERA VIEW", 0, 13, 1.2, dull);
    const auto& camera = s.drone();
    std::string onAir = camera.shotName();
    for (int i = 0; i < static_cast<int>(std::size(Drone::ANGLES)); ++i) {
      const auto& shot = Drone::ANGLES[i];
      if (camera.shotName() == shot.name) onAir = shot.label;
      button(Desk::Angle, i, shot.label, 13.55 * (i % 3), 15.95 + 3.95 * (i / 3), 12.9, camera.held() == shot.name);
    }
    label("On air   " + onAir, 40, 13, 1.35, gold, 1);
    label("FOLLOW A BOAT", 0, 35, 1.2, dull);
    label("Choose a boat for crew, drummer, dragon or orbit.", 0, 37.4, 1.3, dull);
    for (int i = 0; i < g.boats(); ++i) button(Desk::Boat, i, g.teamName(i), 13.55 * i, 41.2, 12.9, camera.following() && d.lane == i);
  } else if (d.page == Desk::Drum) {
    const bool real = g.realDrum(), listen = d.progress >= 0 && d.progress < 3;
    label("BEAT SOURCE", 0, 13, 1.2, dull);
    button(Desk::Mode, 0, "Game drum", 0, 16.4, 19.5, !real, lobbyNow);
    button(Desk::Mode, 1, "Real drum + mic", 20.5, 16.4, 19.5, real, lobbyNow);
    label(!lobbyNow ? "Reset to change drum settings." : d.micFailed ? "Mic unavailable. Check the input and try again." :
          real ? "Mic on. Audio stays in memory only." : "Mic off. The game sets the pace.", 0, 20.5, 1.32, d.micFailed ? gold : dull);
    rule(23);
    label("INPUT LEVEL", 0, 25.5, 1.2, dull);
    label(std::to_string(d.strikes) + " hits", 40, 25.5, 1.4, g.now() - d.lastHit < 0.4 ? gold : ivory, 1);
    box(x, y + 27.4, 40, 0.9, 0.2, rgb(line));
    if (d.level > 0) box(x, y + 27.4, 40 * std::sqrt(d.level), 0.9, 0.2, rgb(0x7fe3d6));
    if (d.threshold > 0 && !listen) box(x + 40 * std::sqrt(d.threshold), y + 27, 0.14, 1.7, 0, rgb(gold));
    button(Desk::Calibrate, 0, listen ? "Cancel" : "Calibrate", 0, 32, 15, false, lobbyNow && real);
    label(listen ? "Strike " + std::to_string(3 - d.progress) + " more, 1 s apart" :
          d.progress == 3 ? "Calibrated" : "Use 3 steady strikes", 17, 32, 1.45, listen ? gold : ivory);
    label("Mic delay", 0, 37.8, 1.6);
    button(Desk::Lag, -1, "-5", 17, 37.8, 6, false, lobbyNow && real && !listen && d.lag > -0.0999);
    label(std::to_string(std::lround(d.lag * 1000)) + " ms", 28.5, 37.8, 1.45, gold, 0.5);
    button(Desk::Lag, 1, "+5", 34, 37.8, 6, false, lobbyNow && real && !listen && d.lag < 0.2499);
    label("More delay moves detected beats earlier.", 0, 41.8, 1.32, dull);
  } else if (d.page == Desk::Graphics) {
    label("DETAIL", 0, 13, 1.2, dull);
    const char* levels[] = {"Default", "Low", "Medium", "High"};
    for (int i = 0; i < 4; ++i) button(Desk::Detail, i - 1, levels[i], 10.15 * i, 16.5, 9.55, d.detail == i - 1);
    label("Shadows, reflections, mist and facial animation", 0, 20.3, 1.3, dull);
    rule(23);
    label("NVIDIA DLSS", 0, 26.8, 1.7);
    button(Desk::Dlss, 0, "Off", 21, 26.8, 9, !d.dlss, d.dlssAvailable && !d.warmingUp);
    button(Desk::Dlss, 1, "On", 31, 26.8, 9, d.dlss, d.dlssAvailable && !d.warmingUp);
    label(!d.dlssAvailable ? "Unavailable on this system." : d.warmingUp ? "Waiting for the renderer..." :
          d.dlss ? "DLSS requested." : "Using Unreal smoothing.", 0, 30.6, 1.32, dull);
    rule(33);
    label("Brightness", 0, 37.2, 1.7);
    button(Desk::Light, -1, "-", 17, 37.2, 6, false, d.light > -2);
    std::snprintf(b, sizeof b, "%+.2f", d.light); label(b, 28.5, 37.2, 1.45, gold, 0.5);
    button(Desk::Light, 1, "+", 34, 37.2, 6, false, d.light < 3);
    label("Brightness is saved on this computer.", 0, 41.6, 1.3, dull);
  }
  label(d.saveFailed ? "Could not save times" : "Tab   Close     L   Times", 0, 45.3, 1.2, d.saveFailed ? gold : dull);
  if (d.edit >= 0) {
    box(0, 0, W, H, 0, rgb(0x05080f, 0.7));
    box(W / 2 - 21, H / 2 - 7, 42, 14, 0.5, rgb(deep));
    text("Team name", W / 2, H / 2 - 4.3, 2.2, Font::Song, rgb(gold), 0.5);
    text("16 characters   /   Enter to save   /   Esc to cancel", W / 2, H / 2 + 4, 1.35, Font::Song, rgb(ivory), 0.5);
  }
}
}
