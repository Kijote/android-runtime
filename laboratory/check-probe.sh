#!/usr/bin/env bash
set -euo pipefail
source ./runtime-env.sh
serial=emulator-5554
python3 - <<'PY'
import runpy
import time

probe = runpy.run_path("probe-session.py")
serial = "emulator-5554"
minimum = probe["start_installed_build"](serial)
for _ in range(20):
    if probe["healthy"](serial, minimum):
        print("Fresh heartbeat from diagnostic service", flush=True)
        break
    time.sleep(1)
else:
    raise SystemExit("No fresh heartbeat")
PY
PYTHONPATH=src python3 laboratory/verify_gps.py "$serial" -32.8895 -68.8458
adb -s "$serial" shell am start -W -a android.intent.action.VIEW -d geo:-32.8895,-68.8458 -p org.androidruntime.probe
adb -s "$serial" shell uiautomator dump /data/local/tmp/coordinates.xml
adb -s "$serial" shell cat /data/local/tmp/coordinates.xml | grep -F 'Longitud: -68.8458'
abis=$(adb -s "$serial" shell getprop ro.product.cpu.abilist)
echo "Guest ABIs: $abis"
if [[ "$abis" == *arm64-v8a* || "$abis" == *armeabi-v7a* ]]; then
  python3 run-app exteragram --serial "$serial" --install-only
  pkg=com.exteragram.messenger
  component=$(adb -s "$serial" shell cmd package resolve-activity --brief "$pkg" | tail -1 | tr -d '\r')
  adb -s "$serial" shell am start -W -n "$component"
  before=$(adb -s "$serial" shell pidof "$pkg")
  python3 - <<'PY'
from gps_panel import Controller, Position
c = Controller("emulator-5554", "exteragram")
for target in (Position(-32.8895,-68.8458), Position(-31.4201,-64.1888)):
    result = c.apply(target)
    print(result)
    assert result["state"] == "confirmada"
assert Controller("emulator-5554", "exteragram").position == target
PY
  test "$before" = "$(adb -s "$serial" shell pidof "$pkg")"
  work=$(mktemp -d)
  curl -fsSL https://github.com/Genymobile/scrcpy/releases/download/v3.3.4/scrcpy-linux-x86_64-v3.3.4.tar.gz | tar -xz -C "$work"
  export PATH="$work/scrcpy-linux-x86_64-v3.3.4:$PATH"
  command -v ffmpeg || { sudo apt-get update && sudo apt-get install -y ffmpeg; }
  python3 run-app exteragram --serial "$serial" --display ffmpeg --output "$work/session.mkv" --duration 12
  ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$work/session.mkv" | grep -Fx '720,1280'
  sudo apt-get install -y xvfb xauth python3-tk python3-pil.imagetk
  PYTHONPATH=. xvfb-run -a /usr/bin/python3 tests/check_mux_views.py
  xvfb-run -a /usr/bin/python3 run-app exteragram --serial "$serial" --display mux --output "$work/mux.mkv" --duration 12
  ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 "$work/mux.mkv" | grep -Fx '720,1280'
fi
