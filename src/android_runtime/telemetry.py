"""Laboratory transport: ADB logcat, not a production authenticated channel."""
import json
import re
import subprocess
from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    serial: str
    probe: str
    sequence: int
    observed_elapsed_ns: int
    payload: dict

def decode(serial, line):
    data = json.loads(line)
    if data["version"] != 1 or not isinstance(data["payload"], dict):
        raise ValueError("Unsupported telemetry")
    return Event(serial, data["probe"], int(data["sequence"]),
                 int(data["observed_elapsed_ns"]), data["payload"])

def events(serial):
    if not re.fullmatch(r"emulator-\d+", serial):
        raise ValueError("Explicit emulator serial required")
    with subprocess.Popen(["adb", "-s", serial, "logcat", "-T", "1", "-v", "raw",
                           "RuntimeProbe:I", "*:S"], stdout=subprocess.PIPE,
                          text=True) as process:
        try:
            for line in process.stdout:
                try:
                    event = decode(serial, line)
                except (ValueError, KeyError, TypeError):
                    continue
                yield event
            if process.wait():
                raise RuntimeError("ADB telemetry disconnected")
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
