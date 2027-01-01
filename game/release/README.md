# Windows release

From a clean checkout on the Linux host, run the following command when the 5060 is idle and signed in.

~~~sh
python3 game/release/release.py publish
~~~

This requires the same SSH configuration as game/on5060.sh, Python 3.12+, Go 1.24+, git and gh with push access to the project. The 5060 needs the existing model library and Unreal 5.9 installation. Only this project's unreal branch and a new release tag are used. The website stays on main.

* Use **kit** in place of **publish** to make the build ZIP offline. It includes the code and runtime inputs for the current commit. Extract it on the 5060 into a fresh short path such as C:\jmc\release and open Build.cmd.
* Use **build** to build on the 5060, silently test the Windows Shipping game and prepare the downloads locally without pushing. The existing desktop game is unchanged. The kit disables the optional DLSS plugin.
* For a manually transferred build, bring back status.txt, Check and Package\Windows together. Use **build --from-5060 PATH** or **publish --from-5060 PATH** with the enclosing folder. The release tag points to the commit in status.txt. You can reuse that build after fixes to release.py, its tests or this README. Changes to the game or the Windows build script require another test on the 5060.
* **publish** checks GitHub access, uses a checked build for this commit or builds one, pushes the commit to unreal and uploads a draft. Publication requires matching file names, sizes and SHA-256 digests. The setup EXE uses the ZIP parts beside it or downloads them from this release. It verifies the whole archive and extracts the game beside itself.

Outputs are in game/out/releases/unreal-COMMIT. Only the files in a player download's assets directory go into a release. Never upload the build kit, the Windows working folder or the private model library. Use the installed 7-Zip command line tool for the archive tests.

~~~sh
cd game/release
python3 -m unittest -v test_release
go test setup.go setup_test.go
~~~
