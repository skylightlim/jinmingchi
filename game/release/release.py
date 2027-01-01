"""Build on the RTX 5060 and publish the verified Shipping package from Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import tarfile
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
GAME = HERE.parent
PROJECT = GAME / "unreal"
REPO = "skylightlim/jinmingchi"
PART = 1900 * 1024**2
LAUNCHER = "JinMingChi.exe"
PROGRAM = "JinMingChi/Binaries/Win64/JinMingChi-Win64-Shipping.exe"
RUNTIME = "Engine/Extras/Redist/en-us/vc_redist.x64.exe"
DATA = "JinMingChi/Content/Data/"
PAKS = "JinMingChi/Content/Paks/"

# These UE 5.9 loose files have been inspected. The staged INI holds only the UTF-8
# byte order mark. Recheck any new settings, cursor or notices before distribution.
STAGED_FILES = {
    "Engine/Config/StagedBuild_JinMingChi.ini": "f1945cd6c19e56b3c1c78943ef5ec18116907a4ca1efc40a57d48ab1db7adfc5",
    "Engine/Content/Slate/Cursor/invisible.cur": "fef3980fa567e9c45d5d8dcaa432a2c1a3f3bb17fe67d7ab198164f56c142aa1",
    "NOTICES.txt": "ba49ae5586f817b36a2772269f71f899cb1f54b5f2720fad951319edd5e140b8",  # FreeType
}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def output(*cmd):
    return sp.check_output(cmd, cwd=GAME.parent, text=True).strip()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inputs():
    files = output("git", "ls-files", "game/unreal/Source", "game/unreal/Config",
                   "game/unreal/Content/Data", "game/unreal/JinMingChi.uproject")
    for path in files.splitlines():
        name = path.removeprefix("game/unreal/")
        if name not in ("Content/Data/cast.json", "Content/Data/chime.json"):
            check(not (PROJECT / name).is_symlink(), f"Unexpected link in kit {name}")
            yield name


def kit(folder, sha):
    path = folder / "Build-on-5060.zip"
    descriptor = json.loads((PROJECT / "JinMingChi.uproject").read_text())
    for plugin in descriptor["Plugins"]:
        if plugin["Name"] == "DLSS":
            plugin["Enabled"] = False
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name in inputs():
            if name.endswith(".uproject"):
                z.writestr(name, json.dumps(descriptor, ensure_ascii=False, indent=2))
            elif name.endswith("DefaultDeviceProfiles.ini"):
                z.writestr(name, (PROJECT / name).read_text().replace("jmc.Dlss=1", "jmc.Dlss=0"))
            else:
                z.write(PROJECT / name, name)
        z.writestr("commit.txt", sha)
        z.write(HERE / "build.ps1", "build.ps1")
        z.writestr("Build.cmd", '@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass '
                   '-File "%~dp0build.ps1"\r\npause\r\n')
    with zipfile.ZipFile(path) as z:
        check(z.testzip() is None, "Damaged build kit")
    print("Build kit", path, flush=True)
    return path


def remote_build(folder, sha, bundle):
    conf = Path.home() / ".config/jmc"
    _, user, _, host = (conf / "pc").read_text().split()
    opts = ["-F", "none", "-i", str(Path.home() / ".ssh/jmc5060"), "-o", "IdentitiesOnly=yes",
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=12", "-o", "StrictHostKeyChecking=yes",
            "-o", f"UserKnownHostsFile={conf}/known_hosts"]
    machine = f"{user}@{host}"
    ssh = ["ssh", *opts, machine]
    work = "C:/jmc/r-" + sha[:12]
    def status():
        return output(*ssh, f"if (Test-Path {work}/status.txt) {{ Get-Content {work}/status.txt }}")
    state = status()
    if not state:
        idle = output(*ssh, "if (-not (Get-Process UnrealEditor*,JinMingChi*,ShaderCompileWorker*,"
                      "UnrealBuildTool* -ErrorAction SilentlyContinue) -and -not "
                      "(Get-ScheduledTask jmc-package,jmc-release -ErrorAction SilentlyContinue | "
                      "Where-Object { $_.State -eq 'Running' })) { 'idle' }")
        check(idle == "idle", "The 5060 is busy")
        # Transfer to a new folder. Never overwrite the everyday project or its assets.
        sp.run([*ssh, f"New-Item -ItemType Directory -ErrorAction Stop {work} | Out-Null"], check=True)
        sp.run(["scp", *opts, bundle, f"{machine}:{work}/kit.zip"], check=True)
        sp.run([*ssh, f"Expand-Archive -ErrorAction Stop {work}/kit.zip {work}; "
                f"powershell.exe -NoProfile -ExecutionPolicy Bypass -File {work}/build.ps1 -Schedule; "
                "exit $LASTEXITCODE"], check=True)
    started = time.monotonic()
    last = None
    while state != f"passed {sha}":
        check(not state.startswith("failed"), state)
        check(time.monotonic() - started < 4 * 3600, "Build did not finish in four hours")
        check(state or time.monotonic() - started < 180, "No status from the 5060 after three minutes")
        if state != last:
            print("5060", state or "waiting for scheduled task", flush=True)
            last = state
        time.sleep(15)
        state = status()

    print("Retrieving the tested build", flush=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        target = Path(tmp) / "checked"
        cmd = f'cmd /c "%SystemRoot%\\System32\\tar.exe -cf - -C {work} status.txt Check Package/Windows"'
        with sp.Popen([*ssh, cmd], stdout=sp.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as tar:
                for entry in tar:
                    check(entry.isfile() or entry.isdir(), "Unexpected link in build")
                    tar.extract(entry, target, filter="data")
            check(proc.wait() == 0, "Transfer failed")
        (target / "Package/Windows/JinMingChi").stat()
        target.rename(folder / "checked")


def verify_check(root, sha):
    check((root / "status.txt").read_text().strip() == f"passed {sha}", "Wrong or untested build")
    report = (root / "Check/report.txt").read_text()
    check("RTX 5060" in report and "every model is there" in report and "NOT IMPORTED" not in report,
          "GPU or model check failed")
    for view in ("start", "market", "crowd", "wide"):
        photos = list((root / "Check").glob(f"*_{view}*.png"))
        check(len(photos) == 1 and photos[0].name in report and photos[0].stat().st_size > 10000,
              f"Missing screenshot for {view}")


def verify_pe(path, machine):
    with path.open("rb") as f:
        check(f.read(2) == b"MZ", f"Invalid Windows EXE {path.name}")
        f.seek(0x3c)
        f.seek(struct.unpack("<I", f.read(4))[0])
        check(f.read(6) == b"PE\0\0" + struct.pack("<H", machine), f"Wrong platform for {path.name}")


def runtime_files(root):
    files = {}
    data = {name.split("Content/Data/")[1] for name in inputs() if name.startswith("Content/Data/")}
    generated = {"cast.json", "chime.json"}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        check(not path.is_symlink(), f"Unexpected link {name}")
        if path.is_dir() or re.fullmatch(r"Manifest_[\w.]+\.txt", name):
            continue
        check(not re.search(r"(?i)dlss|nvngx|streamline|(^|/)(saved|source|intermediate|developers|editor)/",
                            name), f"Private or development file {name}")
        if name in STAGED_FILES:
            check(digest(path) == STAGED_FILES[name], f"Review changed runtime file {name}")
        elif name.startswith(DATA):
            rel = name[len(DATA):]
            if rel in generated:
                contents = path.read_text(encoding="utf-8-sig")
                required = {"boat", "people", "men", "faces", "women"} if rel == "cast.json" else {"meshes", "frames"}
                parsed = json.loads(contents)
                check(isinstance(parsed, dict) and all(parsed.get(k) for k in required) and not re.search(
                    r"(?i)[a-z]:[\\/]|/home/|private key|password|https?://", contents), f"Review {name}")
            else:
                check(rel in data and digest(path) == digest(PROJECT / "Content/Data" / rel),
                      f"Unexpected or stale runtime data {name}")
        elif name.startswith(PAKS):
            check(path.suffix in {".pak", ".ucas", ".utoc"}, f"Unexpected content {name}")
        elif name not in (LAUNCHER, PROGRAM):
            check(name.startswith(("Engine/", "JinMingChi/Binaries/", "JinMingChi/Plugins/")) and
                  path.suffix.lower() in {".dll", ".exe", ".msi", ".dat", ".bin", ".icu", ".sig",
                                          ".locres", ".locmeta", ".pem", ".tps", ".manifest"},
                  f"Review unexpected runtime file {name}")
            if path.suffix.lower() == ".exe":
                check(path.name.lower() in {"vc_redist.x64.exe", "vc_redist.arm64.exe",
                                            "crashreportclient.exe", "ueprereqsetup_x64.exe"},
                      f"Review unexpected executable {name}")
        files[name] = path
    required = {LAUNCHER, PROGRAM, RUNTIME} | {DATA + name for name in data | generated}
    check(required <= files.keys(), f"Missing files {sorted(required - files.keys())}")
    for ext in (".pak", ".ucas", ".utoc"):
        check(any(n.startswith(PAKS) and n.endswith(ext) and p.stat().st_size for n,p in files.items()),
              f"Missing cooked {ext} content")
    verify_pe(files[LAUNCHER], 0x8664)
    verify_pe(files[PROGRAM], 0x8664)
    return files


def split_archive(archive, dest, limit=PART):
    if archive.stat().st_size <= limit:
        return [archive.rename(dest / archive.name)]
    parts = []
    with archive.open("rb") as src:
        while src.tell() < archive.stat().st_size:
            part = dest / f"{archive.name}.{len(parts)+1:03d}"
            remaining = limit
            with part.open("wb") as out:
                while remaining and (block := src.read(min(4 * 1024**2, remaining))):
                    out.write(block)
                    remaining -= len(block)
            parts.append(part)
    return parts


def package(root, dest, tag, limit=PART):
    files = runtime_files(root)
    dest.mkdir()
    archive = dest.parent / f"JinMingChi-{tag}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for name, path in files.items():
            z.write(path, name)
        z.write(HERE / "PLAY.txt", "PLAY.txt")
        z.write(HERE / "Go-LICENSE.txt", "Licences/Go.txt")
        z.writestr("Licences/Fonts.txt", "Copyright 2020 The JetBrains Mono Project Authors\n"
                   "Noto Serif CJK SC © 2017–2024 Adobe (http://www.adobe.com/)\n" +
                   (GAME / "fonts/OFL-MaShanZheng.txt").read_text())
    with zipfile.ZipFile(archive) as z:
        check(z.testzip() is None, "Corrupted game archive")
    expected = digest(archive)
    parts = split_archive(archive, dest, limit)
    installer = dest / f"JinMingChi-Setup-{tag}.exe"
    flags = f"-s -w -X main.tag={tag} -X main.expected={expected} -X main.assets={','.join(p.name for p in parts)}"
    sp.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags", flags, "-o", installer, HERE / "setup.go"],
           check=True, env=dict(os.environ, GOOS="windows", GOARCH="amd64", CGO_ENABLED="0", GOPROXY="off"))
    verify_pe(installer, 0x8664)
    sums = dest / "SHA256SUMS.txt"
    sums.write_text("".join(f"{digest(p)}  {p.name}\n" for p in [installer, *parts]))
    return [installer, *parts, sums]


def preflight(sha, tag):
    check(output("git", "remote", "get-url", "--push", "origin") == f"https://github.com/{REPO}.git",
          "Unexpected Git remote")
    check(output("gh", "api", f"repos/{REPO}", "--jq", ".permissions.push") == "true",
          "No GitHub push permission")
    check(not output("git", "ls-remote", "--tags", "origin", "refs/tags/" + tag), "Tag already exists")
    head = output("git", "ls-remote", "--heads", "origin", "refs/heads/unreal").split()[0]
    sp.run(["git", "merge-base", "--is-ancestor", head, sha], cwd=GAME, check=True)
    paths = output("git", "diff", "--name-only", head, sha)
    for path in paths.splitlines():
        check(re.fullmatch(r"README\.md|game/(release/[^/]+\.(?:txt|md|go|py|ps1)|"
                           r"unreal/(?:Source/JinMingChi/(?:Core|Unreal)|Tests)/[^/]+\.(?:cpp|h|txt))", path),
              f"Review change before publishing {path}")
    patch = output("git", "log", "-p", "--format=%s", f"{head}..{sha}")
    check(not re.search(r"(?i)/home/[a-z0-9._-]+/|[a-z]:\\users\\|BEGIN [A-Z ]*PRIVATE KEY|"
                        r"\b(?:gh[pousr]_|github_pat_)[a-z0-9_]{25,}|\b(?:\d{1,3}\.){3}\d{1,3}\b"
                        r"(?<!127\.0\.0\.1)", patch), "Review private details in outgoing commits")


def verify_assets(release, tag, sha, assets):
    check(release["draft"] and release["tag_name"] == tag and release["target_commitish"] == sha,
          "Unexpected release target")
    local = {p.name: (p.stat().st_size, "sha256:" + digest(p)) for p in assets}
    remote = {a["name"]: (a["size"], a.get("digest")) for a in release["assets"] if a["state"] == "uploaded"}
    check(remote == local and len(release["assets"]) == len(local), "Draft upload incomplete or damaged")


def tested_revision(root, head):
    # A packaging fix can land after the Windows build. Keep the release tag on
    # the tested revision, and never accept different game inputs or build scripts.
    status = (root / "status.txt").read_text().strip()
    check(re.fullmatch(r"passed [0-9a-f]{40}", status), "Missing tested Windows commit")
    sha = status.split()[1]
    if sha != head:
        sp.run(["git", "merge-base", "--is-ancestor", sha, head], cwd=GAME, check=True)
        changed = set(output("git", "diff", "--name-only", sha, head).splitlines())
        check(changed <= {"game/release/release.py", "game/release/test_release.py", "game/release/README.md"},
              "Game or build inputs changed after the Windows test")
    return sha


def publish(sha, tag, assets, *, head=None):
    branch = head or sha
    preflight(branch, tag)
    check(all(0 < p.stat().st_size < 2**31 for p in assets), "Unsupported release asset size")
    sp.run(["git", "push", "origin", f"{branch}:refs/heads/unreal"], cwd=GAME, check=True)
    gh = ["gh", "release"]
    notes = f"""## Dragon Boat for Windows x64

Download **{assets[0].name}** from Assets and run it in a writable folder. Press Enter to download and verify the game. Open **JinMingChi.exe** in the new folder. Keep the Engine and JinMingChi folders beside the game. The installer is unsigned.

For offline setup, place all the game ZIP files beside the installer first. SHA256SUMS.txt lists file checksums. The source code archives lack the cooked game assets.

Press **Tab** to start a demo or choose a camera. Scan the on-screen QR code to paddle with a phone over the internet. Choose **Game drum** for the current phone page. **L** shows the leaderboard, **R** resets the race and holding **Esc** for two seconds quits.

This build includes the lakeside crowd, host controls, team names and fastest times. It uses Unreal's built-in upscaling. See PLAY.txt for terms and credits.
"""
    sp.run([*gh, "create", tag, "--repo", REPO, "--target", sha, "--draft",
            "--title", f"Dragon Boat · 金明池争标 · Windows x64 ({sha[:7]})", "--notes", notes,
            *assets], check=True)
    release_id = output(*gh, "view", tag, "--repo", REPO, "--json", "databaseId", "--jq", ".databaseId")
    api = ["gh", "api", f"repos/{REPO}/releases/{release_id}"]
    verify_assets(json.loads(output(*api)), tag, sha, assets)
    # Publish the very draft we verified. Do not update the default branch or its web page.
    result = json.loads(output(*api, "-X", "PATCH", "-F", "draft=false", "-f", "make_latest=false"))
    check(not result["draft"] and result["tag_name"] == tag, "Release still unpublished")
    print(result["html_url"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["kit", "build", "publish"])
    cli.add_argument("--from-5060", type=Path, help="Existing extracted and tested Windows kit directory")
    args = cli.parse_args()
    check(output("git", "branch", "--show-current") == "unreal" and not output("git", "status", "--porcelain"),
          "Run from a clean unreal checkout")
    head = output("git", "rev-parse", "HEAD")
    sha = tested_revision(args.from_5060, head) if args.from_5060 else head
    tag = "unreal-" + sha[:12]
    folder = GAME / "out/releases" / tag
    folder.mkdir(parents=True, exist_ok=True)
    if args.action == "kit":
        check(not args.from_5060, "Use --from-5060 with build or publish")
        kit(folder, sha)
        return
    if args.action == "publish":
        preflight(head, tag)
    root = args.from_5060 or folder / "checked"
    if not args.from_5060 and not root.exists():
        remote_build(folder, sha, kit(folder, sha))
    verify_check(root, sha)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        dest = Path(tmp) / "assets"
        assets = package(root / "Package/Windows", dest, tag)
        saved = Path(tempfile.mkdtemp(prefix="player-", dir=folder))
        dest.rename(saved / "assets")
        assets = [saved / "assets" / p.name for p in assets]
    print("Windows download", assets[0], flush=True)
    if args.action == "publish":
        check(output("git", "rev-parse", "HEAD") == head and not output("git", "status", "--porcelain"),
              "Checkout changed while building")
        publish(sha, tag, assets, head=head)


if __name__ == "__main__":
    try:
        main()
    except sp.CalledProcessError as exc:
        raise SystemExit(f"{exc.cmd[0]} failed with exit code {exc.returncode}") from None
    except (OSError, RuntimeError, tarfile.TarError) as exc:
        raise SystemExit(str(exc)) from None
