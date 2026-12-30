"""Run with PYTHONPATH=src against a dedicated laboratory emulator."""
import argparse
import json
import math
import subprocess
import time
from android_runtime.gps import EmulatorGPS, Position, distance_m
from android_runtime.telemetry import decode

def main():
    p = argparse.ArgumentParser()
    p.add_argument("serial")
    p.add_argument("latitude", type=float)
    p.add_argument("longitude", type=float)
    p.add_argument("--timeout", type=float, default=30)
    args = p.parse_args()
    position = Position(args.latitude, args.longitude)
    if args.timeout <= 0:
        p.error("timeout must be positive")
    if not math.isfinite(args.timeout):
        p.error("timeout must be finite")
    pid = subprocess.check_output(["adb", "-s", args.serial, "shell", "pidof", "org.androidruntime.probe"], text=True, timeout=10).strip()
    if not pid.isdecimal():
        raise SystemExit("Probe process unavailable")
    # Establish a guest monotonic lower bound before injecting the fix.
    uptime = subprocess.check_output(["adb", "-s", args.serial, "shell", "cat", "/proc/uptime"], text=True, timeout=10)
    lower_bound = int(float(uptime.split()[0]) * 1e9)
    request = EmulatorGPS().apply(args.serial, position)
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        lines = subprocess.check_output(["adb", "-s", args.serial, "logcat", "--pid=" + pid,
                                         "-d", "-v", "raw", "RuntimeProbe:I", "*:S"],
                                        text=True, timeout=10).splitlines()
        data = {}
        for line in reversed(lines):
            try:
                event = decode(args.serial, line)
            except (ValueError, KeyError, TypeError):
                continue
            if event.probe == "gps" and event.observed_elapsed_ns > lower_bound:
                data = event.payload
                break
        time.sleep(0.25)
        if data.get("state") in ("permission_denied", "unavailable", "disabled"):
            raise SystemExit(json.dumps(data))
        if data.get("state") != "fix" or data.get("fix_elapsed_ns", 0) <= lower_bound:
            continue
        observed = Position(data["latitude"], data["longitude"])
        error = distance_m(position, observed)
        result = {"serial": args.serial, "requested": vars(position), "observed": vars(observed),
                  "error_m": error, "receipt_latency_ms": max(0, (time.monotonic()-request.applied_at)*1000)}
        print(json.dumps(result), flush=True)
        if error <= 10:
            return
    raise SystemExit("No matching fresh GPS observation before deadline")

if __name__ == "__main__":
    main()
