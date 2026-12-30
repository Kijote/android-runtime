"""Example external presenter using PyAV and Tk, with single-pointer input."""
import queue
import threading
import tkinter as tk

import av
from PIL import ImageTk


class Presenter:
    api_version = 1
    runtime = "emulator"
    capabilities = {"consume-video", "touch"}

    def consume(self, session, fifo, output):
        window = tk.Tk()
        window.title(session.title)
        window.geometry("360x640")
        canvas = tk.Canvas(window, background="black", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        frames = queue.Queue(maxsize=1)
        done = threading.Event()
        errors = []

        def decode():
            try:
                with av.open(fifo) as video:
                    for frame in video.decode(video=0):
                        if done.is_set():
                            break
                        try:
                            frames.get_nowait()
                        except queue.Empty:
                            pass
                        frames.put_nowait(frame.to_image())
            except Exception as error:
                errors.append(error)
            finally:
                done.set()

        thread = threading.Thread(target=decode, daemon=True)
        thread.start()
        geometry = None
        held = False
        last = (0, 0)
        image = None
        item = canvas.create_image(0, 0, anchor="nw")

        def cancel(*_):
            nonlocal held
            if held:
                held = False
                session.contact("CANCEL", *last)

        def touch(event, action):
            nonlocal held, last
            if geometry is None or not session.touch_enabled:
                return
            left, top, width, height, source_w, source_h = geometry
            x, y = event.x - left, event.y - top
            if not (0 <= x < width and 0 <= y < height):
                cancel()
                return
            if action != "DOWN" and not held:
                return
            held = action != "UP"
            last = (x * source_w / width, y * source_h / height)
            session.contact(action, *last)

        def toggle(_):
            cancel()
            session.touch_enabled = not session.touch_enabled

        def draw():
            nonlocal geometry, image
            if done.is_set() or session.stopped.is_set():
                window.quit()
                return
            try:
                image = frames.get_nowait()
            except queue.Empty:
                pass
            if image is not None:
                w, h = canvas.winfo_width(), canvas.winfo_height()
                scale = min(w / image.width, h / image.height)
                size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
                left, top = (w - size[0]) // 2, (h - size[1]) // 2
                layout = (left, top, *size, *image.size)
                if geometry != layout:
                    cancel()
                geometry = layout
                canvas.photo = ImageTk.PhotoImage(image.resize(size))
                canvas.coords(item, left, top)
                canvas.itemconfigure(item, image=canvas.photo)
            window.after(40, draw)

        canvas.bind("<ButtonPress-1>", lambda e: touch(e, "DOWN"))
        canvas.bind("<B1-Motion>", lambda e: touch(e, "MOVE"))
        canvas.bind("<ButtonRelease-1>", lambda e: touch(e, "UP"))
        window.bind("<FocusOut>", cancel)
        window.bind("<F8>", toggle)
        window.protocol("WM_DELETE_WINDOW", window.quit)
        try:
            draw()
            window.mainloop()
        finally:
            cancel()
            done.set()
            window.destroy()
        if errors:
            raise RuntimeError("Video decode failed") from errors[0]
