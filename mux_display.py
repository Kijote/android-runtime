"""One Android capture, a continuous MKV and two independently attachable views."""
import os
from pathlib import Path
import subprocess
import threading
import time


class View:
    def __init__(self, root, session, interactive):
        import tkinter as tk
        self.session = session
        self.interactive = interactive
        self.window = tk.Toplevel(root)
        self.window.title(session.title + (" — principal" if interactive else " — espejo"))
        self.window.geometry("360x640")
        self.canvas = tk.Canvas(self.window, highlightthickness=0, background="black")
        self.canvas.pack(fill="both", expand=True)
        self.item = self.canvas.create_image(0, 0, anchor="nw")
        self.geometry = None
        self.frame = None
        self.held = False
        self.last = (0, 0)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        if interactive:
            for event, action in [("<ButtonPress-1>", "DOWN"), ("<B1-Motion>", "MOVE"), ("<ButtonRelease-1>", "UP")]:
                self.canvas.bind(event, lambda e, a=action: self.contact(e, a))
            self.window.bind("<FocusOut>", lambda e: self.cancel())

    def cancel(self):
        if self.held:
            self.held = False
            self.session.contact("CANCEL", *self.last)

    def close(self):
        self.cancel()
        self.window.destroy()

    def contact(self, event, action):
        if not self.geometry or not self.session.touch_enabled or self.session.display_id is None:
            return
        left, top, w, h, sw, sh = self.geometry
        x, y = event.x - left, event.y - top
        if not (0 <= x < w and 0 <= y < h):
            self.cancel()
            return
        if action != "DOWN" and not self.held:
            return
        self.held = action != "UP"
        self.last = (x * sw / w, y * sh / h)
        self.session.contact(action, *self.last)

    def draw(self, frame):
        from PIL import ImageTk
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        scale = min(width / frame.width, height / frame.height)
        w, h = max(1, int(frame.width * scale)), max(1, int(frame.height * scale))
        left, top = (width - w) // 2, (height - h) // 2
        geometry = (left, top, w, h, *frame.size)
        if self.geometry == geometry and self.frame is frame:
            return
        if self.geometry != geometry:
            self.cancel()
        self.geometry, self.frame = geometry, frame
        self.photo = ImageTk.PhotoImage(frame.resize((w, h)))
        self.canvas.coords(self.item, left, top)
        self.canvas.itemconfigure(self.item, image=self.photo)


class Multiplex:
    api_version = 1
    runtime = "emulator"
    capabilities = {"consume-video", "record", "touch"}

    def consume(self, session, fifo, output):
        try:
            import tkinter as tk
            from PIL import Image, ImageTk
        except ImportError as exc:
            raise ValueError("Install mux dependencies with bash setup.sh") from exc
        if not output or Path(output).exists():
            raise ValueError("Choose a new MKV file with --output")
        root = tk.Tk()
        root.title("Salidas — " + session.title)
        views = {}
        latest = None
        errors = []
        ending = None

        def attach(primary):
            if primary not in views or not views[primary].window.winfo_exists():
                views[primary] = View(root, session, primary)
            else:
                views[primary].window.lift()

        for label, primary in [("Abrir principal", True), ("Abrir espejo", False)]:
            tk.Button(root, text=label, command=lambda p=primary: attach(p)).pack(fill="x")
        attach(True)
        args = ["ffmpeg", "-nostdin", "-n", "-loglevel", "error", "-analyzeduration", "0", "-probesize", "32768", "-i", fifo,
                "-map", "0:v:0", "-c:v", "copy", "-f", "matroska", str(Path(output).absolute()),
                "-map", "0:v:0", "-fps_mode", "passthrough", "-c:v", "ppm", "-f", "image2pipe", "pipe:1"]
        with subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
            def drain():
                nonlocal latest
                try:
                    while proc.stdout.readline() == b"P6\n":
                        w, h = map(int, proc.stdout.readline().split())
                        if proc.stdout.readline().strip() != b"255":
                            raise ValueError("Invalid preview depth")
                        data = proc.stdout.read(w*h*3)
                        if len(data) != w*h*3:
                            raise ValueError("Incomplete preview frame")
                        latest = Image.frombytes("RGB", (w, h), data)
                except Exception as exc:
                    errors.append(exc)

            reader = threading.Thread(target=drain, daemon=True)
            reader.start()

            def finish():
                nonlocal ending
                if ending is None:
                    ending = time.monotonic()
                    session.stop_capture()

            def tick():
                if session.stopped.is_set():
                    finish()
                if errors:
                    finish()
                if proc.poll() is not None:
                    root.quit()
                    return
                if ending is not None and time.monotonic() - ending > 8:
                    proc.kill()
                frame = latest
                for view in views.values():
                    if frame is not None and view.window.winfo_exists():
                        view.draw(frame)
                root.after(40, tick)

            tk.Button(root, text="Finalizar grabación", command=finish).pack(fill="x")
            root.protocol("WM_DELETE_WINDOW", finish)
            try:
                tick()
                root.mainloop()
            finally:
                finish()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                reader.join(timeout=2)
                root.destroy()
            if errors or proc.returncode or latest is None:
                raise ValueError(f"Recording failed (FFmpeg {proc.returncode}): {errors}")
