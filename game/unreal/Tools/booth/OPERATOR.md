# Running the dragon boat booth

For whoever stands at the booth. You don't need to know how the game works.

## Start

1. Plug the laptop in, connect the big screen, and connect to Wi-Fi or a phone hotspot. Turn the sound on. Leave the lid open.
2. Double-click **Start the booth.cmd** in the booth folder (or `start.cmd` in `unreal\Tools\booth`, which is the same).
3. A black window opens, and one or two minutes later the game. The very first start on a laptop takes longer.
4. The game covers the black window. Hold Alt and press Tab to go from one to the other.
5. Wait until the black window says `All running. Visitors can scan the QR code on the big screen.` Then go back to the game.

Leave the black window open all day. It watches the game and the phone link and repairs both by itself.

## What visitors do

1. Scan the QR code with the phone's camera. The page opens, no app needed.
2. Pick a boat (赤龙, 青龙 or 金龙, four people each) and say yes when the phone asks for motion access.
3. Tap 准备好了. The race starts when everybody is ready, or 25 seconds after the first person is. The big screen counts down under the QR code.
4. Hold the phone in both hands, lift it, and pull down on each drum beat. Rowing together is fastest. A race lasts one minute at most.
5. The result stays for 9 seconds, then the QR code comes back.

When nobody has touched it for 40 seconds, the boats race by themselves until someone scans. Empty boats always get a crew, so one visitor is enough for a race.
Somebody who sits down and walks away loses the seat after 45 seconds, or 20 if all boats are full.

## Keys

| In the game window | |
| --- | --- |
| Space | Start now, with whoever is on board |
| R | Stop this race and go back to the QR code |
| M | Sound off or on |
| F | Full screen or window |
| = and - | Brighter and darker. The laptop remembers it. |

| In the black window | |
| --- | --- |
| R | Restart the game, if the picture is frozen |
| N | New QR code, if phones can't connect |
| O | Play without internet, on or off |
| Q | Stop everything |

R does something different in each window. Click the window you mean first.

## When something is wrong

Read the last line in the black window first. Most problems fix themselves within two minutes.

| What you see | What to do |
| --- | --- |
| The picture is frozen | Wait 30 seconds, it restarts by itself. If not, press R in the black window. |
| Phones say 正在连上大屏… and nothing happens | The visitor should scan again. If several phones do it, press N in the black window. |
| The game is on the wrong screen | Hold the Windows key, press P and choose **Duplicate**. |
| The black window or the taskbar covers the game | Click the game picture once. |
| Keys do nothing in the black window | Click into it. If a Chinese keyboard is on, press Shift once. Try the key again. |
| `No internet` | Reconnect the Wi-Fi, or use a phone as a hotspot. If the Wi-Fi has a login page, open a browser and log in. The booth carries on by itself. |
| No internet for a long time | Press O. Phones must then be on the same Wi-Fi as the laptop, and players tap 划 instead of pulling the phone. |
| Playing without internet, and phones can't open the page | Use a phone's hotspot for the laptop and the players: many public Wi-Fis keep devices apart. If that doesn't help, open Windows Security > Firewall & network protection > Allow an app through firewall, and tick both boxes for Node.js. |
| `The phone link is slow today` for more than 5 minutes | Connect the laptop to a phone hotspot, then press N in the black window. |
| A phone doesn't react when pulled | The visitor probably said no to motion access. They can tap 划 on the page instead, or close the page and scan again. |
| `The game keeps closing right after it starts` | Restart the laptop. If it happens again, send the file `unreal\Saved\booth.log` to whoever set this up. |
| `The launcher stopped unexpectedly` | Nothing, it starts again by itself. The QR code changes, so visitors scan again. If it keeps coming back, send `booth.log` as above. |
| `Windows blocks the game`, or `cloudflared is there but does not run` | See "Windows blocks the game" below. |
| `Windows lacks a part the game needs` | Double-click the file named in the message, accept the install, then start the booth again. |
| `The game file is damaged` or `The game file is gone` | Copy the whole game folder onto the laptop again. If it disappears again, see "Windows blocks the game" below. |
| `MISSING` in front of a line | That line says what is missing and where it belongs. Put it there and start again. |
| A blue window says "Windows protected your PC" | Click **More info**, then **Run anyway**. |
| The picture looks too dark or washed out on the big screen | Click the game window and press = a few times, or - if it is too bright. If the hall is very bright, turn the screen or projector up first. |
| Windows asks whether to allow Node.js or the game on the network | Allow it. If the question hides behind the game, hold Alt and press Tab. |

### Windows blocks the game

Windows stops programs it doesn't know, and this game is one of them. Whoever is responsible for the laptop can allow it:

1. Open **Windows Security** from the Start menu.
2. Go to **Virus & threat protection** > **Protection history**. If the game or cloudflared is listed, open that entry and choose **Actions** > **Allow** or **Restore**.
3. If nothing is listed, go to **App & browser control** > **Smart App Control settings**. If it is on, it can't make an exception for one program: choose **Off**. Turn it on again after the event if Windows offers that.
4. Leave the black window open. It keeps trying to start the game, at least every 30 seconds. If `cloudflared` was the problem, start the booth again.

## Stop

Press Q in the black window, or close it. The game closes too.

## Once, before the day

- Set the laptop up as `SETUP.md` says under "The booth laptop": the booth folder, with the packaged game inside `unreal\Packaged`.
- Before you unzip: right-click the zip, choose **Properties**, tick **Unblock** if it is there, then OK. Then right-click it again and choose **Extract All**. The booth can't start from inside the zip.
- `node.exe` (version 22 or newer) and `cloudflared.exe` lie next to start.cmd, or both are installed. `cloudflared.exe` may also keep the name it was downloaded with.
- Look at **Windows Security** > **App & browser control** > **Smart App Control settings**. If it is on, read "Windows blocks the game" above and settle it now, not on the day.
- Windows settings: screen and sleep on **Never** while plugged in, Do not disturb on, Windows updates paused for a week.
- Start it once with internet and with the big screen connected, scan with two phones and finish a race. That first start also prepares the graphics, so the next ones are quicker. Windows may ask whether to allow Node.js or the game on the network: allow both.
- Press O once and open the page with a phone on the same Wi-Fi, so that Windows asks its questions today. Press O again to go back.
