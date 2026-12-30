#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sudo apt-get update
sudo apt-get install -y curl unzip python3 openjdk-17-jdk qemu-kvm ffmpeg python3-tk python3-pil.imagetk
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
mkdir -p "$ANDROID_HOME/cmdline-tools"
if [[ ! -x "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" ]]; then
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  curl -fL https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -o "$tmp/tools.zip"
  unzip -q "$tmp/tools.zip" -d "$tmp"
  mv "$tmp/cmdline-tools" "$ANDROID_HOME/cmdline-tools/latest"
fi
source ./runtime-env.sh
sdkmanager --licenses
sdkmanager "platform-tools" "emulator" "build-tools;35.0.0" "system-images;android-35;google_apis;x86_64"
if ! emulator -list-avds | grep -Fxq android-runtime; then
  echo no | avdmanager create avd -n android-runtime -k "system-images;android-35;google_apis;x86_64"
fi
emulator -accel-check
if ! command -v scrcpy >/dev/null || ! scrcpy --help | grep -q -- --new-display; then
  echo "Installing scrcpy 3.3.4 for x86_64"
  [[ "$(uname -m)" == x86_64 ]] || { echo "Unsupported host architecture"; exit 1; }
  mkdir -p "$HOME/.local/share/android-runtime"
  curl -fL https://github.com/Genymobile/scrcpy/releases/download/v3.3.4/scrcpy-linux-x86_64-v3.3.4.tar.gz -o "$HOME/.local/share/android-runtime/scrcpy.tar.gz"
  tar -xzf "$HOME/.local/share/android-runtime/scrcpy.tar.gz" -C "$HOME/.local/share/android-runtime"
fi
echo "Setup complete. Run: bash run-telegram.sh"
