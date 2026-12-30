"""Display plugin API v1 for the Android Emulator backend."""
import os
import re
import shutil
import signal
from mux_display import Multiplex
import subprocess
import tempfile
import threading
from importlib.metadata import entry_points
from pathlib import Path


class AdbTouch:
    api_version = 1
    runtime = "emulator"
    capabilities = {"single-contact"}

    def send(self, serial, display_id, action, x, y):
        subprocess.run(["adb", "-s", serial, "shell", "input", "-d", display_id,
                        "motionevent", action, str(int(x)), str(int(y))], check=True, timeout=4)


def external(group, name):
    matches = list(entry_points(group="android_runtime." + group, name=name))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous " + group + " plugin: " + name)
    return matches[0].load()()


class Session:
    def __init__(self, serial, package, title, touch, duration, injector):
        self.injector = injector
        self.duration = duration
        self.serial = serial
        self.package = package
        self.title = title
        self.touch_enabled = touch
        self.display_id = None
        self.stopped = threading.Event()

    def command(self):
        return ["scrcpy", "-s", self.serial, "--new-display=720x1280/320",
                "--no-audio", "--max-fps=30", "--video-bit-rate=4M",
                "--no-vd-system-decorations", "--start-app=" + self.package] + (
                    ["--time-limit=" + str(self.duration)] if self.duration else [])

    def contact(self, action, x, y):
        if self.touch_enabled and self.display_id is not None and not self.stopped.is_set():
            self.injector.send(self.serial, self.display_id, action, x, y)


class Window:
    api_version = 1
    runtime = "emulator"
    capabilities = {"create", "present", "touch"}

    def run(self, session, output):
        args = session.command() + ["--window-title=" + session.title]
        if not session.touch_enabled:
            args.append("--mouse=disabled")
        subprocess.run(args, check=True)


class Recording:
    api_version = 1
    runtime = "emulator"
    capabilities = {"consume-video", "record"}

    def consume(self, session, fifo, output):
        if not output or Path(output).exists():
            raise ValueError("Choose a new recording file with --output NAME.mkv")
        if not shutil.which("ffmpeg"):
            raise ValueError("FFmpeg is missing. Run bash setup.sh")
        with subprocess.Popen(["ffmpeg", "-nostdin", "-n", "-loglevel", "warning", "-i", fifo,
                               "-map", "0:v:0", "-c:v", "copy", "-f", "matroska", output]) as proc:
            try:
                while proc.poll() is None:
                    if session.stopped.wait(0.2):
                        proc.wait(timeout=3)
                        break
            except (KeyboardInterrupt, subprocess.TimeoutExpired):
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
            if proc.returncode and not session.stopped.is_set():
                raise ValueError("FFmpeg exited with code " + str(proc.returncode))


def stream(plugin, session, output):
    with tempfile.TemporaryDirectory() as directory:
        fifo = os.path.join(directory, "video.mkv")
        os.mkfifo(fifo)
        args = session.command() + ["--no-window", "--record-format=mkv", "--record=" + fifo]
        with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, bufsize=1) as capture:
            def stop_capture():
                if capture.poll() is None:
                    capture.send_signal(signal.SIGINT)

            session.stop_capture = stop_capture

            def watch():
                for line in capture.stdout:
                    print(line.rstrip(), flush=True)
                    match = re.search(r"New display: .*\(id=(\d+)\)", line)
                    if match:
                        session.display_id = match[1]
                session.stopped.set()

            monitor = threading.Thread(target=watch, daemon=True)
            monitor.start()
            try:
                plugin.consume(session, fifo, output)
            finally:
                session.display_id = None
                if capture.poll() is None:
                    capture.terminate()
                try:
                    capture.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    capture.kill()
                    capture.wait()
                monitor.join(timeout=2)
            if capture.returncode not in (0, -15, -2):
                raise subprocess.CalledProcessError(capture.returncode, args)


def present(name, touch, output, serial, package, title, duration=None, driver=None):
    builtins = {"scrcpy": Window, "ffmpeg": Recording, "mux": Multiplex}
    if name in builtins:
        plugin = builtins[name]()
    else:
        plugin = external("displays", name)
    if plugin.api_version != 1 or plugin.runtime != "emulator":
        raise ValueError("Incompatible display plugin")
    caps = plugin.capabilities
    enabled = "touch" in caps if touch == "auto" else touch == "on"
    if enabled and "touch" not in caps:
        raise ValueError("This destination has no touch surface")
    if output and "record" not in caps:
        raise ValueError("Selected destination does not accept --output")
    if driver and not {"consume-video", "touch"} <= caps:
        raise ValueError("This destination cannot accept a separate touch driver")
    injector = external("touch", driver) if driver and driver != "adb" else AdbTouch()
    if injector.api_version != 1 or injector.runtime != "emulator" or "single-contact" not in injector.capabilities:
        raise ValueError("Incompatible touch plugin")
    session = Session(serial, package, title, enabled, duration, injector)
    if "consume-video" in caps:
        stream(plugin, session, output)
    elif {"create", "present"} <= caps:
        plugin.run(session, output)
    else:
        raise ValueError("Plugin must consume video or create and present a display")
