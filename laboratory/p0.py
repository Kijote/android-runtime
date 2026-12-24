"""Explicitly targeted Android Emulator proof of concept."""
import argparse
import math
import pathlib
import re
import subprocess

def run(*args):
    return subprocess.run(args, check=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--serial", required=True)
    p.add_argument("--apk", required=True, type=pathlib.Path)
    p.add_argument("--package", required=True)
    p.add_argument("--latitude", required=True, type=float)
    p.add_argument("--longitude", required=True, type=float)
    a = p.parse_args()
    if not re.fullmatch(r"emulator-\d+", a.serial):
        p.error("An Android Emulator serial is required")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+", a.package):
        p.error("Invalid package name")
    if not a.apk.is_file():
        p.error("APK file not found")
    if not (math.isfinite(a.latitude) and -90 <= a.latitude <= 90 and math.isfinite(a.longitude) and -180 <= a.longitude <= 180):
        p.error("Invalid coordinates")
    adb = ("adb", "-s", a.serial)
    run(*adb, "install", "-r", str(a.apk.resolve()))
    run(*adb, "emu", "geo", "fix", str(a.longitude), str(a.latitude))
    run("scrcpy", "-s", a.serial, "--new-display=1080x1920", "--no-vd-system-decorations", "--start-app=" + a.package)

if __name__ == "__main__":
    main()
