"""Local release checks. No credentials, SSH connection or Unreal installation needed."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import release as r


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.game = self.base / "Windows"
        self.sha = "a" * 40
        self.tag = "unreal-aaaaaaaaaaaa"

    def fixture(self):
        for name in (r.LAUNCHER, r.PROGRAM, r.RUNTIME, r.PAKS + "game.pak",
                     r.PAKS + "game.utoc", r.PAKS + "game.ucas"):
            file = self.game / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"MZ" + bytes(58) + b"\x40\0\0\0PE\0\0\x64\x86")
        for name in r.inputs():
            if name.startswith("Content/Data/"):
                target = self.game / "JinMingChi" / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(r.PROJECT / name, target)
        data = self.game / r.DATA
        (data / "cast.json").write_text('{"boat":[1],"men":[1],"people":[1],"faces":[1],"women":[1]}')
        (data / "chime.json").write_text('{"meshes":[1],"frames":[1]}')

    def test_kit(self):
        with zipfile.ZipFile(r.kit(self.base, self.sha)) as kit:
            names = set(kit.namelist())
            self.assertTrue({"Build.cmd", "build.ps1", "JinMingChi.uproject",
                             "Source/JinMingChi/Core/JmcBank.cpp", "Source/JinMingChi/Core/JmcDesk.cpp"} <= names)
            self.assertFalse(any(n.startswith("Plugins/") or n.endswith(
                (".uasset", ".umap", ".pdb", "cast.json", "chime.json")) for n in names))
            self.assertEqual(kit.read("commit.txt").decode(), self.sha)
            descriptor = json.loads(kit.read("JinMingChi.uproject"))
            self.assertFalse(next(p for p in descriptor["Plugins"] if p["Name"] == "DLSS")["Enabled"])
            self.assertNotIn(b"jmc.Dlss=1", kit.read("Config/DefaultDeviceProfiles.ini"))

    def test_only_tested_build(self):
        (self.base / "status.txt").write_text("passed " + self.sha)
        check = self.base / "Check"
        check.mkdir()
        report = "RTX 5060 Laptop GPU\nevery model is there\n"
        for view in ("start", "market", "crowd", "wide"):
            filename = f"01_{view}0.png"
            (check / filename).write_bytes(bytes(10001))
            report += filename + "\n"
        (check / "report.txt").write_text(report)
        r.verify_check(self.base, self.sha)
        with self.assertRaises(RuntimeError):
            r.verify_check(self.base, "b" * 40)
        (check / "report.txt").write_text(report.replace("every model is there", "NOT IMPORTED"))
        with self.assertRaises(RuntimeError):
            r.verify_check(self.base, self.sha)

    def test_reviewed_ue_files(self):
        self.fixture()
        ini = self.game / "Engine/Config/StagedBuild_JinMingChi.ini"
        ini.parent.mkdir()
        ini.write_bytes(bytes.fromhex("efbbbf"))
        notice = self.game / "NOTICES.txt"
        notice.write_text("Portions of this software are copyright © The FreeType Project "
                          "(http://www.freetype.org). All rights reserved.", encoding="utf-8")
        files = r.runtime_files(self.game)
        self.assertIn(ini, files.values())
        self.assertIn(notice, files.values())
        for path in (ini, notice, self.game / "Engine/Content/Slate/Cursor/invisible.cur"):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"unreviewed content")
            with self.assertRaisesRegex(RuntimeError, "Review changed runtime file"):
                r.runtime_files(self.game)
            path.unlink()
        for name in ("Engine/Config/Other.ini", "Engine/Content/Slate/Cursor/private.cur", "Personal.txt"):
            path = self.game / name
            path.touch()
            with self.assertRaisesRegex(RuntimeError, "unexpected runtime file"):
                r.runtime_files(self.game)
            path.unlink()

    def test_packaging_only_fix_after_5060_build(self):
        (self.base / "status.txt").write_text("passed " + self.sha)
        head = "b" * 40
        with patch.object(r.sp, "run") as git, patch.object(r, "output") as diff:
            diff.return_value = "game/release/release.py\ngame/release/test_release.py"
            self.assertEqual(r.tested_revision(self.base, head), self.sha)
            self.assertIn("--is-ancestor", git.call_args.args[0])
            for changed in ("game/release/build.ps1", "game/unreal/Source/JinMingChi/Core/JmcBank.cpp"):
                diff.return_value = changed
                with self.assertRaisesRegex(RuntimeError, "inputs changed"):
                    r.tested_revision(self.base, head)

    def test_reject_unwanted_files(self):
        self.fixture()
        for name in ("Engine/Binaries/Win64/nvngx_dlss.dll", "JinMingChi/Saved/FastestBoats.json",
                     "Engine/test.pdb", "Lake.umap", "Source/code.cpp", r.DATA + "face.png"):
            path = self.game / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.touch()
            with self.assertRaisesRegex(RuntimeError, path.name):
                r.runtime_files(self.game)
            path.unlink()
        (self.game / r.PROGRAM).unlink()
        with self.assertRaisesRegex(RuntimeError, "Missing files"):
            r.runtime_files(self.game)

    def test_packages_and_release_gate(self):
        self.fixture()
        assets = r.package(self.game, self.base / "assets", self.tag, limit=4*1024**2)
        self.assertGreater(len(assets), 3)
        self.assertTrue(assets[0].name.endswith(".exe"))
        self.assertTrue(assets[1].name.endswith(".zip.001"))
        subprocess.run(["7z", "t", assets[1]], check=True, stdout=subprocess.DEVNULL)
        joined = self.base / "joined.zip"
        with joined.open("wb") as out:
            for part in assets[1:-1]:
                with part.open("rb") as src:
                    shutil.copyfileobj(src, out)
        with zipfile.ZipFile(joined) as archive:
            self.assertIsNone(archive.testzip())
            self.assertTrue({r.LAUNCHER, r.PROGRAM, r.RUNTIME, "PLAY.txt"} <= set(archive.namelist()))
        setup = assets[0].read_bytes()
        self.assertIn(hashlib.sha256(joined.read_bytes()).hexdigest().encode(), setup)
        self.assertIn(",".join(p.name for p in assets[1:-1]).encode(), setup)
        draft = {"draft": True, "target_commitish": self.sha, "tag_name": self.tag,
                 "assets": [{"name": a.name, "size": a.stat().st_size, "digest": "sha256:" + r.digest(a),
                             "state": "uploaded"} for a in assets]}
        r.verify_assets(draft, self.tag, self.sha, assets)
        draft["assets"][1]["digest"] = "sha256:damaged"
        with self.assertRaises(RuntimeError):
            r.verify_assets(draft, self.tag, self.sha, assets)
        draft["assets"].pop(1)
        with self.assertRaises(RuntimeError):
            r.verify_assets(draft, self.tag, self.sha, assets)

    def test_one_part(self):
        path = self.base / "test.zip"
        path.write_bytes(b"a" * 20)
        dest = self.base / "assets"
        dest.mkdir()
        self.assertEqual(r.split_archive(path, dest, 20), [dest / "test.zip"])

    def test_no_publication_after_verification_failure(self):
        path = self.base / "test.exe"
        path.write_bytes(b"fixture")
        with patch.object(r, "preflight"), patch.object(r.sp, "run") as run, \
                patch.object(r, "output", side_effect=["2", json.dumps(
                    {"draft": True, "target_commitish": self.sha, "tag_name": self.tag, "assets": []})]) as read:
            head = "b" * 40
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                r.publish(self.sha, self.tag, [path], head=head)
            self.assertEqual(read.call_count, 2)
            self.assertIn(head + ":refs/heads/unreal", run.call_args_list[0].args[0])
            create = run.call_args_list[1].args[0]
            self.assertIn("--draft", create)
            self.assertEqual(create[create.index("--target") + 1], self.sha)


if __name__ == "__main__":
    unittest.main()
