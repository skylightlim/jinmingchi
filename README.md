# 金明池争标 in Unreal Engine 5.9

![Two dragon boats race between rows of red lanterns at night](docs/race.jpg)

The Unreal version of the dragon-boat race. Phones are the paddles, as in the web version: everyone holds a phone in both hands and pulls it down on the drum beat. The lake is Tasik Varsiti at Universiti Malaya, at its true size, on a night with a moon and rows of red lanterns.

The web version is on the [`main`](https://github.com/skylightlim/jinmingchi/tree/main) branch and runs at https://skylightlim.github.io/jinmingchi/. This branch has its own history and does not change that page.

**Work in progress.** The game runs on Windows (RTX 5060 laptop, about 60 frames per second at 1080p) and on Linux (GTX 1650, about 30).

| | |
|---|---|
| ![The crew rows](docs/crew.jpg) | ![The winners cheer](docs/finish.jpg) |

## This branch does not run as it is

It holds the code, the tests, the sounds and the scripts that make the models. These parts are missing on purpose:

| Missing | Why | How to get it |
|---|---|---|
| The people (MetaHumans) and everything built on them | They belong to Epic Games and may not be passed on as files | Unreal's own MetaHuman Creator, then the scripts in `metahuman/jobs/` |
| The finished models (`.uasset`) and downloaded textures | Several gigabytes | Blender scripts in `boat/`, `chime/`, `clothes/`, `lake/`, `track/`, `water/`; textures come from Poly Haven |
| NVIDIA's DLSS plugin | Its licence does not allow it here | [NVIDIA's page](https://developer.nvidia.com/rtx/dlss); unpack `DLSS` and `StreamlineNGXCommon` into `game/unreal/Plugins/`. The game also runs without it |
| Reference pictures | Not ours | |

## What is where

| Folder | What is in it |
|---|---|
| `game/unreal/Source/JinMingChi/Core` | The game itself in plain C++, without Unreal: rules, boats, drum, water, sound, cameras, the link to the phones |
| `game/unreal/Source/JinMingChi/Unreal` | The part that shows it in Unreal |
| `game/unreal/Tests` | Tests of the core; no Unreal needed |
| `game/row.html`, `game/src/phone.js` | The new phone page (not online yet) |
| `boat`, `chime`, `clothes`, `lake`, `track`, `water`, `motion` | How each model and movement is made (Python for Blender, some C++) |
| `metahuman/jobs` | Scripts that run inside Unreal: import, materials, light, the map |

## Booth controls

On the game computer, press **Tab** to open or close Race control. Click a button or use the arrow keys and Enter. The lobby waits while the controls are open. An ongoing race keeps running.

| Tab | What to do |
|---|---|
| Race | In the lobby, choose **Rename**, type up to 16 characters and press Enter. Esc cancels. A blank name restores the boat's name. Start the race, run a demo with no players, or mute the sound. |
| Camera | Choose a view, then a boat for a close-up. **Skyline** looks towards Menara TM. **Auto** resumes the normal camera sequence. |
| Drum | In the lobby, choose **Real drum + mic**, select **Calibrate** and play three steady strikes about a second apart. Adjust the mic delay in 5 ms steps. A larger delay puts detected hits earlier. **Game drum** closes the mic. |
| Graphics | Select Low, Medium, High or Default to restore the device profile. Brightness is saved locally. The DLSS switch requires the Windows NVIDIA plugin and becomes available after startup. |

**R** or **Reset now** returns the boats immediately, even during the motor trip. Players keep their phone seats and team names. They must ready up again.

**L** shows or hides **Fastest boats**. The game saves the eight fastest teams in the host project's `Saved/FastestBoats.json`, counting each team's best unassisted 100 m win. Both drum modes share the board. Demos, assisted wins, staged finishes and timeouts are excluded. Use **Clear times** and **Confirm clear** to start a new board.

Team names stay on the host. The mic processes sound in memory and sends only beat timing to phones. Real-drum scoring needs the phone page from this branch.

## Tests

```sh
CXX=clang++ cmake -S game/unreal/Tests -B build && cmake --build build -j6 && ctest --test-dir build -j6
```

The test `sight` is skipped when the finished models are not there.

## Credits

- Unreal Engine and MetaHuman: Epic Games. DLSS: NVIDIA. Both are used by the game and not included here.
- The towers of Kuala Lumpur round the lake (`city/build.py`: outlines, places and heights) and the lake's outline and paths (`lake/osm.json`): © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors, ODbL.
- Textures, trees and fabrics: [Poly Haven](https://polyhaven.com), CC0; the fabrics are listed in `clothes/fabric/SOURCES.txt`.
- Fonts, sounds and libraries: [`game/THIRD_PARTY.md`](game/THIRD_PARTY.md).
