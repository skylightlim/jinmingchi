#include "JmcDesk.h"
#include "JmcApp.h"
#include <algorithm>
#include <cmath>

namespace jmc {
void Desk::show(Page p, App& app) {
  if (page == Drum && p != Drum && app.calibration() >= 0 && app.calibration() < 3) app.cancelCalibration();
  const bool hold = p != Closed && p != Board;
  if (controls() != hold) app.game().holdLobby(hold);
  page = p; confirm = false; message.clear(); edit = focus = -1; buttons.clear();
}
void Desk::refresh(const App& app, double dt) {
  level = std::max(app.earLevel(), level * std::exp(-dt * 6));
  strikes = app.heard(); progress = app.calibration(); lag = app.lag();
  threshold = app.threshold(); lastHit = app.lastHit(); muted = app.mixer().muted();
}
void Desk::commit(const std::string& input, App& app) {
  if (edit < 0) return;
  message = app.game().rename(edit, input) ? "" : "Choose a different team name.";
  edit = -1;
}
int Desk::at(double x, double y) const {
  for (size_t i = 0; i < buttons.size(); ++i) {
    const auto& b = buttons[i];
    if (x >= b.x && x < b.x + b.w && y >= b.y && y < b.y + b.h) return static_cast<int>(i);
  }
  return -1;
}
void Desk::step(int delta) {
  const int n = static_cast<int>(buttons.size());
  if (n) focus = focus < 0 ? (delta < 0 ? n - 1 : 0) : (focus + delta + n) % n;
}

bool Desk::activate(Action action, int value, App& app) {
  Game& g = app.game(); Drone& d = app.stage().drone();
  const bool lobby = g.phase() == Phase::Lobby;
  if (edit >= 0 || page == Closed) return false;
  if (action != Clear) confirm = false;
  message.clear();
  switch (action) {
    case Go: if (value < Closed || value > Board) return false; show(static_cast<Page>(value), app); break;
    case Name: if (!lobby || value < 0 || value >= g.boats()) return false; edit = value; break;
    case Start:
      if (!lobby) return false;
      show(Closed, app);
      if (g.players().empty()) g.startDemo(); else g.keyStart(g.now());
      break;
    case Reset: g.keyReset(g.now()); show(Race, app); break;
    case Clear:
      if (confirm) { g.records().clear(); confirm = false; }
      else confirm = true;
      break;
    case Sound: app.mixer().mute(!app.mixer().muted()); break;
    case Angle:
      if (value < 0 || value >= static_cast<int>(std::size(Drone::ANGLES))) return false;
      d.release(); if (value) d.force(Drone::ANGLES[value].name, lane);
      break;
    case Boat:
      if (value < 0 || value >= g.boats()) return false;
      lane = value;
      if (d.following()) d.force(d.held(), lane);
      else d.force("crew", lane);
      break;
    case Mode:
      if (!lobby || !microphone) return false;
      if (g.realDrum() != (value != 0)) {
        micFailed = !microphone(value != 0);
        app.drumMode(!micFailed && value != 0);
      } else micFailed = false;
      break;
    case Calibrate:
      if (!lobby || !g.realDrum()) return false;
      if (app.calibration() >= 0 && app.calibration() < 3) app.cancelCalibration(); else app.calibrate();
      break;
    case Lag:
      if (!lobby || !g.realDrum()) return false;
      app.setLag(app.lag() + value * 0.005); break;
    case Detail: case Dlss: case Light:
      if (!video || (action == Dlss && (!dlssAvailable || warmingUp))) return false;
      video(action, value); break;
  }
  return true;
}
}
