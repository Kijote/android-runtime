"""Run with PYTHONPATH=src against a dedicated laboratory emulator."""
import argparse
import json
import queue
import subprocess
import threading
import time
from android_runtime.gps import EmulatorGPS, Position, distance_m
from android_runtime.telemetry import events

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
    inbox = queue.Queue()
    def receive():
        try:
            for event in events(args.serial):
                inbox.put(event)
        except Exception as exc:
            inbox.put(exc)
    threading.Thread(target=receive, daemon=True).start()
    # Establish a guest monotonic lower bound before injecting the fix.
    uptime = subprocess.check_output(["adb", "-s", args.serial, "shell", "cat", "/proc/uptime"], text=True, timeout=10)
    lower_bound = int(float(uptime.split()[0]) * 1e9)
    request = EmulatorGPS().apply(args.serial, position)
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        try:
            event = inbox.get(timeout=max(0.01, deadline-time.monotonic()))
        except queue.Empty:
            break
        if isinstance(event, Exception):
            raise event
        if event.probe != "gps":
            continue
        data = event.payload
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
