"""Host-side GPS provider and observation validation."""
from dataclasses import dataclass
from math import radians, sin, cos, asin, sqrt, isfinite
import re
import subprocess
import time

@dataclass(frozen=True)
class Position:
    latitude: float
    longitude: float

    def __post_init__(self):
        if not (isfinite(self.latitude) and isfinite(self.longitude)
                and -90 <= self.latitude <= 90
                and -180 <= self.longitude <= 180):
            raise ValueError("Invalid coordinates")

def distance_m(a: Position, b: Position) -> float:
    lat1, lat2 = radians(a.latitude), radians(b.latitude)
    dlat = lat2 - lat1
    dlon = radians(b.longitude - a.longitude)
    h = sin(dlat / 2)**2 + cos(lat1)*cos(lat2)*sin(dlon / 2)**2
    return 2 * 6371008.8 * asin(sqrt(min(1.0, max(0.0, h))))

@dataclass(frozen=True)
class Request:
    serial: str
    position: Position
    applied_at: float

@dataclass(frozen=True)
class Observation:
    serial: str
    position: Position
    received_at: float
    fresh_fix: bool

class EmulatorGPS:
    def apply(self, serial: str, position: Position) -> Request:
        if not re.fullmatch(r"emulator-\d+", serial):
            raise ValueError("Explicit emulator serial required")
        subprocess.run(["adb", "-s", serial, "emu", "geo", "fix",
                        str(position.longitude), str(position.latitude)],
                       check=True, timeout=10)
        return Request(serial, position, time.monotonic())

def compare(request: Request, observation: Observation, tolerance_m=10.0):
    if not isfinite(tolerance_m) or tolerance_m < 0:
        raise ValueError("Invalid tolerance")
    if request.serial != observation.serial:
        raise ValueError("Instance mismatch")
    if not observation.fresh_fix or observation.received_at < request.applied_at:
        return {"state": "stale"}
    error = distance_m(request.position, observation.position)
    return {"state": "match" if error <= tolerance_m else "mismatch",
            "error_m": error,
            "receipt_latency_ms": (observation.received_at-request.applied_at)*1000}
