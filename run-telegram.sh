#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ./runtime-env.sh
serial=emulator-5580
if adb devices | awk -v id="$serial" '$1==id && $2=="offline"{found=1} END{exit !found}'; then
  adb -s "$serial" reconnect || true
  sleep 2
fi
if ! adb devices | awk -v id="$serial" '$1==id{found=1} END{exit !found}'; then
  mkdir -p "$HOME/.local/state/android-runtime"
  nohup emulator -avd android-runtime -port 5580 -no-window -no-boot-anim -gpu swiftshader -no-snapshot -noaudio >"$HOME/.local/state/android-runtime/emulator.log" 2>&1 </dev/null &
fi
for ((i=0;i<180;i++)); do
  if [[ "$(adb -s "$serial" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" == 1 ]]; then
    [[ "$(adb -s "$serial" emu avd name | head -n1 | tr -d '\r')" == android-runtime ]] || { echo "Unexpected AVD"; exit 1; }
    export TELEGRAM_SIGNER_SHA256="${TELEGRAM_SIGNER_SHA256:-49c1522548ebacd46ce322b6fd47f6092bb745d0f88082145caf35e14dcc38e1}"
    exec python3 probe-session.py "$serial" "$@"
  fi
  sleep 2
done
echo "Emulator boot timed out; inspect ~/.local/state/android-runtime/emulator.log" >&2
exit 1
