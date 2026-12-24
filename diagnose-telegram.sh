#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")"
source ./runtime-env.sh
serial=emulator-5580
out=$(mktemp -d)
echo "Diagnostics: $out"
adb devices -l >"$out/devices-before.txt" 2>&1
adb -s "$serial" logcat -d -t 1500 >"$out/android-before.log" 2>&1
adb -s "$serial" logcat -T 1 -v threadtime >"$out/android-live.log" 2>&1 &
logger=$!
trap 'kill "$logger" 2>/dev/null || true' EXIT
scrcpy -s "$serial" --verbosity=debug --new-display=1080x1920 --no-vd-system-decorations --start-app=org.telegram.messenger.web --window-title=Telegram 2>&1 | tee "$out/scrcpy.log"
rc=${PIPESTATUS[0]}
adb devices -l >"$out/devices-after.txt" 2>&1
adb -s "$serial" shell getprop sys.boot_completed >"$out/boot-after.txt" 2>&1
adb -s "$serial" logcat -b crash -d -t 200 >"$out/crash.log" 2>&1
kill "$logger" 2>/dev/null || true
wait "$logger" 2>/dev/null || true
if [[ -f "$HOME/.local/state/android-runtime/emulator.log" ]]; then
  tail -n 200 "$HOME/.local/state/android-runtime/emulator.log" >"$out/emulator.log"
fi
echo "scrcpy exit: $rc"
cat "$out/devices-after.txt" "$out/boot-after.txt" "$out/crash.log"
echo "Full diagnostics: $out"
echo "Review logs for personal information before sharing."
exit "$rc"
