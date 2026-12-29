# Windows setup: 金明池争标 in Unreal 5.9

From an empty Windows PC to a running game, then a packaged one. Somebody sits at the PC once, for A to D. After that everything is done from the Linux laptop with one command, `Tools/windows/pc.sh`. If that connection cannot be made to work, use [By hand](#by-hand-the-fallback) instead.

**None of this has been run on Windows yet.** It was written on Linux, checked against Epic's and Microsoft's documents, and tested with a made-up Windows (`pc_test.sh`). If something stops, the last 20 lines it printed say why.

## At the Windows PC, once

- **A. Tailscale.** Install it from <https://tailscale.com/download/windows> and sign in with the same account as on the Linux laptop.
- **B. Let the Linux laptop in.** Put `remote.ps1` (from this folder) into Downloads. Right-click the Start button, choose **Terminal (Admin)** and paste:
  ```
  powershell -ExecutionPolicy Bypass -File "$HOME\Downloads\remote.ps1"
  ```
  If Windows cannot fetch its own SSH server (it happened on 27 Dec 2026), the script takes Microsoft's installer, `OpenSSH-Win64-v10.4.0.0.msi`: from the folder it lies in, or from GitHub.
  It prints one line with a user name and an address. Send that line back privately. Only computers in your Tailscale network can connect, and only with one key. The same command with ` -Undo` at the end takes everything back.
- **C. Unreal 5.9.** Do step 7 below: the Epic account has to be typed in by its owner.
- **D. Leave it ready.** Plugged in, connected to the internet and signed in to Windows. Pause Windows Update until the work is done (Settings > Windows Update > Pause updates), because a restart ends every job. After any restart, sign in again: without that there is no screen for the game to open on.

While the Linux laptop works, a black window on the PC says so. Leave it open. Closing it stops the work.

The PC may need its owner two more times, and `pc.sh check` says when: for the graphics driver (step 4) and the page file (step 5).

## From the Linux laptop

Save the line from B, once. Keep it out of the project folder, because the repo is public:
```
mkdir -p ~/.config/jmc && nano ~/.config/jmc/pc
```
Then, in this order:

| Command | What it does |
| --- | --- |
| `Tools/windows/pc.sh check` | Tries the connection and lists what the PC still needs. |
| `Tools/windows/pc.sh vs --yes` | Installs Visual Studio 2026 with the right parts. It downloads many gigabytes, so ask the owner of the PC first. |
| `Tools/windows/pc.sh send` | Copies the game to `C:\jmc`: about 3 GB the first time, later only what changed. Wait until no import is running here. |
| `Tools/windows/pc.sh play` | Compiles, then opens the game on the PC's screen. The first start compiles shaders and can stay black for a long time. |
| `Tools/windows/pc.sh shots <folder> 'reveal,go,8'` | Takes pictures there and brings them here. |
| `Tools/windows/pc.sh build` | Packages the game into `C:\jmc\Saved\Package\Windows`. |
| `Tools/windows/pc.sh measure` | Frame rate test of the packaged game, about 25 minutes. Nobody should use the PC meanwhile. |

After changing something here: `pc.sh send`, then `play`, `shots` or `build` again. `pc.sh` alone lists the other commands.

- A job goes on when the connection drops or you press Ctrl-C. `pc.sh follow` shows it again, `pc.sh stop` ends it. Only one job runs at a time.
- Models that are not imported yet: `pc.sh send --import`, then `pc.sh import`.
- Full logs: `pc.sh get Saved/Logs/windows .`

## By hand, the fallback

Steps 1 to 8 are done by hand, steps 9 and 10 are one command each. `check.ps1` and `build.ps1` mean these numbers when they say "step 6".

### On the Linux laptop

1. Run `Tools/windows/pack.sh`. It puts `JinMingChi-windows.zip` in `Saved/windows/` and prints its size. If some models are not imported yet, it says so and makes a second file, `JinMingChi-import.zip`. Then you need both.
   A third file, `JinMingChi-cache.zip`, appears if you ran `Tools/windows/cache.sh` first. It is optional: it holds the models already processed for Unreal, which takes this laptop a minute or two per building. Without it the Windows PC does that work itself the first time.
   Move them to the Windows PC with the file transfer of your remote desktop app, a USB stick or a private cloud folder. `git clone` is not enough, because the models are not in the repo. Never put the zips on GitHub: the repo is public.

### On the Windows PC

2. **Free disk space.** Get 200 GB free on one SSD drive. If no drive has that much, split it: allow 90 for Unreal, 40 for Visual Studio, and 70 for the game, its caches and the page file.
3. **Unzip.** Right-click the zip, choose Extract All, type `C:\` as the folder, then Extract. Do the same with the other JinMingChi zips you made (`import`, `cache`), except `JinMingChi-booth.zip`, which is for the booth laptop. You now have `C:\jmc`. Keep this short path: Unreal makes very long file names.
   Open the Start menu, type `PowerShell`, press Enter and paste:
   ```
   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\check.ps1
   ```
   It only looks, it changes nothing. Every line ends in `fine`, `too small` or `missing` (or `could not check`), and a to-do list follows. Unreal and Visual Studio are still `missing` at this point, which is normal.
4. **Graphics driver.** Install the newest one from <https://www.nvidia.com/en-us/drivers/> and restart. Unreal 5.9 suggests 591.86 or newer.
5. **Page file**, only if check.ps1 says `too small`. Start menu, type `View advanced system settings`, Enter. Performance > Settings > Advanced > Virtual memory > Change. Untick "Automatically manage", pick the SSD with the most space, choose Custom size, Initial `32768`, Maximum `49152`, then Set, OK and restart. With 16 GB of RAM the build needs this room.
6. **Visual Studio Community 2026** (free; you never have to open it). Right-click the Start button, choose **Terminal (Admin)** and paste:
   ```
   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\vs.ps1
   ```
   It downloads many gigabytes and can take an hour or more. If Visual Studio 2026 is already there, it adds what is missing. Restart when it is done.
   If it fails, open **Visual Studio Installer** > Modify and tick the same things by name:
   - Workloads: Desktop development with C++, Game development with C++, .NET desktop development.
   - Individual components: **MSVC Build Tools v14.50 for x64/x86**, C++ ATL for x64/x86 (MSVC v14.50), C++ profiling tools, C++ AddressSanitizer, Windows 11 SDK 10.0.26100, .NET Framework 4.8 SDK.

   The v14.50 line is the one people miss: Visual Studio 2026 normally brings v14.51, and Unreal 5.9 refuses to use it. Having both is fine.
7. **Unreal 5.9.** Install the Epic Games Launcher from <https://www.unrealengine.com/download> and sign in with your Epic account. Then Unreal Engine > Library > the **+** button > pick 5.9 > Install > **Options**. Keep only Core Components. Untick Starter Content, Templates and Feature Packs, Engine Source, Editor symbols for debugging, and every target platform (Android, iOS, Linux, TVOS).
8. **Check again.** Run the command from step 3 once more. Go on when it says everything is fine.

### With the script

9. **Play it.**
   ```
   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\build.ps1 -Play
   ```
   If step 1 gave you two zips, add ` -Import` to the end, this first time only. That brings in the missing models before the game opens.
   The script compiles the code, then opens the game in a window. The first start compiles shaders and can stay black for a long time. Later starts skip that. Space starts a race against bots, `1` and `2` row, `R` resets, Alt+F4 quits. The PC needs internet, because phones reach the game through a public relay. If Windows Firewall asks about Unreal, Cancel is fine: the game only makes outgoing connections.
10. **Package it.**
    ```
    powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\build.ps1
    ```
    At the end it prints where the game is, normally `C:\jmc\Saved\Package\Windows\JinMingChi.exe`.

### Is it fast enough?

`pc.sh measure` does this from the Linux laptop. By hand: after step 10, close everything else and run this. It takes about 25 minutes and writes one folder with pictures and frame rates; send that folder back.
```
C:\jmc\Tools\windows\measure.bat C:\jmc\Saved\Package\Windows\JinMingChi.exe C:\jmc\Saved\speed
```

## The booth laptop

It doesn't need Unreal or Visual Studio.

1. Do steps 3 and 4 there too, and look only at the Windows, graphics, ray tracing and RAM lines.
2. Right-click `JinMingChi-booth.zip` (pack.sh makes it too), choose Properties, tick **Unblock** if it is there, then OK. Windows marks files that came from another PC, and this takes the mark off before the files are unpacked. Then unzip it somewhere short, such as `C:\booth`.
3. Copy the whole `Windows` folder from step 10 into `C:\booth\booth\unreal\Packaged`.
4. Put `node.exe` (version 22 or newer, from <https://nodejs.org>) and `cloudflared.exe` (from <https://github.com/cloudflare/cloudflared/releases>, the file `cloudflared-windows-amd64.exe`; the launcher renames it) into `C:\booth\booth\unreal\Tools\booth`.
5. Double-click `Start the booth.cmd`. What you should see, and what to do when something is wrong, is in `unreal\Tools\booth\OPERATOR.md`.
6. Do this once before the event, because two things can only be seen on the real machine. Windows may ask whether the game and `node.exe` may use the network: choose Allow. And **Smart App Control** (Windows Security, App & browser control) may block the game, because the game is not signed. Microsoft offers no exception for one program, so the only way past it is to switch Smart App Control off on that laptop. Before you do, read what Windows says there about switching it on again.

If the game says a file such as `VCRUNTIME140.dll` is missing, run `Engine\Extras\Redist\en-us\vc_redist.x64.exe` inside the copied `Windows` folder.

## When something goes wrong

| What you see | What to do |
| --- | --- |
| "No connection to the PC" | Is it on, awake, signed in, and is Tailscale connected on both sides? |
| "is not signed in at the PC" | Sign in to Windows there, then run the command again. |
| "left no result" | The black window on the PC was closed, or the PC restarted. Run the command again. |
| `STOPPED:` and some error lines | Send those lines. The full logs are in `C:\jmc\Saved\Logs\windows`. |
| Out of memory, `C1060`, `C3859` or "heap space" | Close other programs and add ` -Jobs 2` to the end of the command. Check step 5. |
| "banned the MSVC toolchains" | Step 6: MSVC v14.50 is not installed. |
| "Could not find NetFxSDK" | Step 6: the .NET Framework 4.8 SDK is not installed. |
| Plain boxes instead of buildings | Those models are not imported. `pc.sh send --import`, then `pc.sh import`. By hand: step 9 with ` -Import` (needs the second zip). |
| Unreal 5.9 was not found | Add ` -UE "D:\where\UE_5.9"` to the end of the command. |

## A newer version of the game

From the Linux laptop: `pc.sh send`, then `pc.sh build`. By hand: close Unreal and run `pack.sh` again on the laptop. On Windows, delete the folders `Config`, `Content`, `Source` and `Tools` in `C:\jmc`, then unzip over it. Leave the other folders: they hold work that is already compiled.

## What could not be confirmed

- Everything `pc.sh` relies on inside Windows: that the job window really opens on the signed-in desktop, that an administrator who connects over SSH has full rights, and that `cmd` keeps the exit codes. Microsoft documents each part, but nobody has tried them together here.
- Microsoft documents installing Visual Studio from a command line with administrator rights, but says nothing about SSH. So `pc.sh vs` starts the installer on the PC's own desktop, not inside the connection.
- `dxdiag /x` and the names inside its file (graphics lines of check.ps1). If it fails, the script uses NVIDIA's own tool.
- How `Build.bat` and `RunUAT.bat` treat their arguments on Windows, because Epic's Linux package leaves them out. The commands copy what the Unreal editor itself sends.
- Epic's page also lists the ".NET Multi-platform App UI development" workload. It is left out: the engine's own list of required parts doesn't have it.
- How long each step takes and how big the packaged game is. The disk sizes in step 2 are estimates; the one measured number is 82 GB for the Linux version of Unreal 5.9.
