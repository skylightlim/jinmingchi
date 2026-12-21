# 金明池争标 · Dragon Boat Race at Jinming Pool

![Two dragon boats racing down Jinming Pool at night, lanterns floating on the water](docs/race.jpg)

A dragon-boat race for a big screen, where your phone is the paddle. Up to four players crew each boat. Everyone holds their phone in both hands and pulls it down on the drum beat, and the crew that pulls together goes fastest. A race takes under a minute.

The setting is the Song-dynasty regatta on Jinming Pool in Kaifeng, after the painting 金明池争标图. The lake, the boats, the shops and hundreds of spectators are real-time 3D in the browser.

**Play: https://skylightlim.github.io/jinmingchi/**

Open the link on a computer connected to a big screen. Players join with their phones by scanning the QR code it shows. There's nothing to install.

## What you need

- A computer with a dedicated graphics card, running Chrome or Edge, connected to a TV or projector **and speakers**. The drum sets the rhythm, so players need to hear it.
- Internet on that computer. The first load downloads about 40 MB of 3D models.
- Players' own phones, Android or iPhone, on mobile data or any Wi-Fi.

## Hosting a game

1. Open the link on the computer and click **点击开始** ("click to start"). This turns on the sound and goes full screen.
2. A QR code appears. Players scan it and pick a boat.
3. When everyone on board has tapped **准备好了** ("I'm ready"), the countdown starts by itself. Press **Space** to start straight away.
4. The result stays up for 9 seconds, then the game goes back to the lobby for the next race.

If nobody joins for 40 seconds, bots row an exhibition race with a small QR code in the corner. It ends as soon as someone scans in.

![The lobby: the two boats wait at the start line next to the QR code and room name](docs/lobby.jpg)

## How to play

1. **Scan** the QR code on the big screen with your phone's camera.
2. **Pick a boat**: 赤龙 (Red Dragon) or 青龙 (Azure Dragon), four seats each. If your phone asks for motion access, allow it. iPhones ask once.
3. **Hold the phone firmly in both hands and raise it.**
4. **Listen to the drum. On each beat, pull the phone down sharply.** That's one stroke.
5. Try a couple of strokes. When the phone says 感应到了 ("got it"), tap **准备好了** ("I'm ready").
6. **Race.** Pull on every beat. Strokes on the beat count most, and when the whole crew pulls on the same beat the boat surges forward.
7. **Win** by being the first boat whose dragon head touches the flag pole at the finish. If no one reaches it in 60 seconds, the boat that got furthest wins.
8. Tap **再来一轮** ("play again") on the results screen to stay on board for the next race.

<p>
  <img src="docs/phone-pick.jpg" width="220" alt="Phone: pick a boat, Red Dragon or Azure Dragon">
  &nbsp;
  <img src="docs/phone-seat.jpg" width="220" alt="Phone: hold it high, pull down on the drum, pull together, then tap I'm ready">
</p>

**Tips**

- Only a sharp downward pull counts. Lifting the phone back up or shaking it sideways doesn't, and only your first stroke on each beat counts, so flailing won't help.
- Hold the phone upright or sideways. Both work.
- If your phone has no motion sensor, or you said no to motion access, you get a big **划** ("row") button instead. Tap it on the beat.
- If you lock your phone or switch apps for more than 8 seconds, you're taken off the boat. Come back to the page and you rejoin the same boat if there's still a seat.
- If only one crew shows up, they race against an official's boat.

### Words you'll see

The game's text is in Chinese.

| On screen | Meaning |
|---|---|
| 点击开始 | Click to start (big screen) |
| 选一条船 | Pick a boat |
| 赤龙 · 青龙 · 金龙 | Red Dragon · Azure Dragon · Gold Dragon (third boat, see `?boats=3`) |
| 一号桨 … 四号桨 | Paddle 1 … paddle 4 (your seat) |
| 先试划一下 | Try a stroke first |
| 感应到了！第 2 桨 | Got it! Stroke 2 |
| 准备好了 | I'm ready |
| 划 | Row (tap button) |
| 鼓 | Drum (the beat on the big screen) |
| 秒 | Seconds left |
| 再来一轮 | Play again |
| 换船 · 下船 | Switch boat · Leave |
| 船满了 | Boat is full |

## Big-screen keys

| Key | What it does |
|---|---|
| Space | Start the race. In the lobby with nobody on board, start a bot exhibition race |
| R | Back to the lobby |
| M | Mute |
| Q | Graphics quality: high → low → lowest. High drops to low by itself below 26 fps |
| D | Debug bar: GPU, quality, frame rate, each phone's round-trip time and how early or late each stroke was |
| 1 / 2 / 3 | Add a keyboard rower to Red / Azure / Gold (for testing) |

## URL options

Add these to the big-screen link, for example `https://skylightlim.github.io/jinmingchi/?boats=3`.

| Option | Effect |
|---|---|
| `?boats=3` | Three boats: a Gold Dragon (金龙) joins in the middle |
| `?bots=3,2` | Bot rowers per boat (with three boats: `?bots=3,2,4`) |
| `?demo=60` | Seconds of empty lobby before the exhibition race (default 40, `?demo=0` turns it off) |
| `?q=high`, `low`, `min` | Lock the graphics quality |
| `?room=ABCDE` | Fixed room code instead of a random one |
| `?b=1` | Use the backup relay |

On a phone, add `&debug=1` to the phone page's address to see the motion graph and a sensitivity slider.

## How it works

- **Strokes.** The phone page reads the motion sensor, takes the vertical part of the movement using the direction of gravity, and counts a stroke when the phone is pulled down fast enough (`src/stroke.js`). The stroke's time is the moment of fastest pull.
- **Timing is fair.** At the start, each phone syncs its clock with the big screen. Every stroke is sent with its time on the big screen's clock, so network delay doesn't decide whether you were on the beat.
- **Why it needs the internet.** Phones only give motion data to https pages, and an https page can't talk to a plain server on the local network. So the phones and the big screen meet on a public MQTT relay (`broker.emqx.io`, backup `broker.hivemq.com`).
- **What's sent.** Only a random player number, the boat you picked, and the time and strength of each stroke. No names, camera or microphone.
- **For events.** Public relays have no uptime guarantee. For an event, use `npm run booth` (below), which runs its own relay.

## Running it yourself

```sh
git clone https://github.com/skylightlim/jinmingchi.git
cd jinmingchi
npm start            # serves the game on http://localhost:8080 (needs python3)
```

The big screen works at `http://localhost:8080`, but phones can't row from a plain http page. Use one of these to get phones in:

| Command | When to use it |
|---|---|
| `npm run booth` | **Recommended for events.** Runs the web server and its own relay locally and exposes them through a Cloudflare tunnel as a real https link. Phones scan one code and use their own data. Needs Node and `cloudflared`. A quick tunnel gets a new link every start; for a fixed one, create a named tunnel and run `BOOTH_TUNNEL=name BOOTH_HOST=game.example.com npm run booth`. |
| `npm run party` | **No internet at all.** The laptop makes a Wi-Fi hotspot called `JinMingChi`, and the big screen shows two codes: join the Wi-Fi, then join the game. The certificate is self-signed, so each player taps "Advanced → Proceed" once. Linux only (NetworkManager, `dnsmasq`, `ufw`). |
| `npm run usb` | One Android phone on a USB cable through `adb reverse`, about 10 ms round trip. For testing. |

`npm test` simulates phone movements and checks stroke detection, the drum rules, and the physics of the boats and lotus lanterns.

### Rebuilding the 3D models

Everything in `models/` is generated by the Blender scripts in `blender/` (last built with Blender 5.3).

```sh
npm run textures     # downloads the CC0 textures and the human base meshes
npm run models       # builds boat, figures, crowd and environment (over 10 minutes)
npm run models:check # checks the built people models the game loads
```

The shop signs and the title use the Ma Shan Zheng font. Point `TITLE_TTF` at `MaShanZheng-Regular.ttf` (Google Fonts, OFL). If you change any on-screen text, run `npm run fonts` to re-subset the fonts (needs `pyftsubset` from fonttools and Noto Serif CJK).

## Project layout

| Path | What's in it |
|---|---|
| `index.html`, `src/screen.js` | The big screen: lobby, race, results |
| `row.html`, `src/phone.js` | The phone page |
| `src/stroke.js` | Stroke detection |
| `src/rules.js` | Crew size, course length, time limit, drum tempo, timing windows (`CFG`) |
| `src/net.js` | The MQTT link between phones and screen |
| `src/scene3d.js` | The 3D scene, cameras and effects |
| `src/audio.js`, `src/drumplan.js` | Drum, crowd and water sound, and how the drummer plays each beat |
| `models/` | Built 3D models (`.glb`) |
| `blender/` | Python scripts that build the models |
| `tools/` | Tests and the booth, party and usb helpers |
| `docs/MANUAL.zh.md` | The full manual in Chinese: setup, tuning, models, cameras, sound |

## Credits

Libraries, fonts, textures, the human base meshes and all sounds are listed with their licences in [THIRD_PARTY.md](THIRD_PARTY.md).
