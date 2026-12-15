# Building the Android APK

Buildozer runs on Linux/macOS only. On Windows use ONE of:

## A) GitHub Actions (no local setup)
1. Create a free GitHub repo, upload this whole folder (keep `.github/workflows/android.yml`).
2. Repo > Actions > "Build Android APK" > Run workflow. First build takes ~30-60 min.
3. Download the `codeverse-apk` artifact, unzip, copy the `.apk` to the phone, allow
   "install unknown apps", install.

## B) WSL2 (Ubuntu) on your PC
```
wsl --install -d Ubuntu-22.04          # PowerShell as admin, then reboot
sudo apt update && sudo apt install -y git zip unzip openjdk-17-jdk autoconf automake libtool \
  pkg-config zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake libffi-dev libssl-dev python3-pip
pip3 install --user buildozer "cython<3.1" virtualenv
cp -r /mnt/c/Users/<you>/Downloads/codeverse_game ~/codeverse && cd ~/codeverse   # build on the Linux disk, not /mnt/c
buildozer -v android debug
```
The APK appears in `bin/`. With the phone in USB-debugging mode: `buildozer android deploy run`.

## Android-specific design notes
- User code runs in an `os.fork()` child (no standalone python on Android): restricted builtins, module
  whitelist, RLIMIT memory/CPU, output cap, SIGKILL watchdog. Same checks as desktop, verified on Linux
  through the fork backend; MUST be re-verified on a real device.
- Persian shaping uses pure-Python `python-bidi==0.4.2` + `arabic_reshaper` (the newer Rust bidi cannot be
  built by python-for-android). Desktop `requirements.txt` may use the newer one.
- No permissions are requested. All data stays in the app's private folder.
