// Operator controls for the host. No network command can drive this panel.
#pragma once
#include <functional>
#include <string>
#include <vector>

namespace jmc {
class App;
struct Desk {
  enum Page { Closed, Race, Camera, Drum, Graphics, Board };
  enum Action { Go, Name, Start, Reset, Clear, Sound, Angle, Boat, Mode, Calibrate, Lag, Detail, Dlss, Light };
  struct Button {
    Action action;
    int value;
    double x, y, w, h;
  };
  Page page = Closed;
  bool controls() const { return page != Closed && page != Board; }
  int lane = 0, edit = -1, focus = -1;
  bool confirm = false, micFailed = false, saveFailed = false;
  double lag = 0, level = 0, threshold = 0, lastHit = -99;
  int strikes = 0, progress = -1;
  bool muted = false;
  // Host state: -1 for the device profile, 0..2 for explicit detail presets.
  int detail = -1;
  bool dlssAvailable = false, dlss = false, warmingUp = false;
  double light = 0;
  std::function<bool(bool)> microphone;
  std::function<void(Action, int)> video;
  std::string message;
  std::vector<Button> buttons;
  void show(Page p, App& app);
  void refresh(const App& app, double dt);
  bool activate(Action action, int value, App& app);
  void commit(const std::string& input, App& app);
  int at(double x, double y) const;
  void step(int delta);
};
}
