"""Launch Telegram alongside the diagnostic service on the selected lab AVD."""
import os
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

PACKAGE = "org.androidruntime.probe"
APK = Path("probe/app/build/outputs/apk/debug/app-debug.apk")


def adb(serial, *args):
    result = subprocess.run(["adb", "-s", serial, *args], text=True,
                            capture_output=True, timeout=40, check=True)
    return result.stdout.strip()


def start(serial):
    subprocess.run(["bash", "build-probe.sh"], check=True)
    return start_installed_build(serial)


def start_installed_build(serial):
    packages = adb(serial, "shell", "pm", "list", "packages", "-f", PACKAGE)
    path = None
    for line in packages.splitlines():
        apk_path, _, name = line.rpartition("=")
        if name == PACKAGE and apk_path.startswith("package:"):
            path = apk_path.removeprefix("package:")
            break
    with APK.open("rb") as apk:
        digest = hashlib.file_digest(apk, "sha256").hexdigest()
    if not path or adb(serial, "shell", "sha256sum", path).split()[:1] != [digest]:
        adb(serial, "install", "-r", str(APK))
    for permission in ("ACCESS_COARSE_LOCATION", "ACCESS_FINE_LOCATION", "ACCESS_BACKGROUND_LOCATION"):
        adb(serial, "shell", "pm", "grant", PACKAGE, "android.permission." + permission)
    minimum = float(adb(serial, "shell", "cat", "/proc/uptime").split()[0]) + 0.01
    adb(serial, "shell", "am", "start-foreground-service", "-n", PACKAGE + "/.ProbeService")
    return minimum


def heartbeat(serial, minimum):
    pid = adb(serial, "shell", "pidof", PACKAGE)
    if not pid.isdecimal():
        return False
    lines = adb(serial, "logcat", "--pid=" + pid, "-d", "-v", "raw", "RuntimeProbe:I", "*:S")
    now = float(adb(serial, "shell", "cat", "/proc/uptime").split()[0])
    for line in reversed(lines.splitlines()):
        try:
            event = json.loads(line)
            if event["version"] == 1 and event["probe"] == "heartbeat" and event["payload"]["alive"] is True:
                stamp = event["observed_elapsed_ns"] / 1e9
                return stamp >= minimum and -0.01 <= now - stamp <= 15
        except (ValueError, KeyError, TypeError):
            continue
    return False


def healthy(serial, minimum):
    try:
        return heartbeat(serial, minimum)
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def status(ok):
    print("[probe] " + ("activo" if ok else "sin heartbeat reciente"), flush=True)


def monitor(serial, minimum, active, stop):
    while not stop.wait(5):
        current = healthy(serial, minimum)
        if current != active:
            status(current)
            active = current


def main(serial, args):
    client = args.pop(0) if args[:1] == ["exteragram"] else "telegram"
    stop = threading.Event()
    try:
        minimum = start(serial)
        deadline = time.monotonic() + 20
        while not (active := healthy(serial, minimum)) and time.monotonic() < deadline:
            time.sleep(1)
        status(active)
        if active:
            env = dict(os.environ, PYTHONPATH="src")
            subprocess.run([sys.executable, "laboratory/verify_gps.py", serial, "-32.8895", "-68.8458"],
                           env=env, check=True)
        threading.Thread(target=monitor, args=(serial, minimum, active, stop), daemon=True).start()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print("[probe] No se pudo iniciar:", error, getattr(error, "stderr", "") or "", file=sys.stderr)
    try:
        return subprocess.call([sys.executable, "run-app", client, "--serial", serial, *args])
    finally:
        stop.set()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
