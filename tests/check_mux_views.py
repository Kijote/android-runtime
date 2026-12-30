"""Xvfb acceptance test with a deterministic real-time capture and real FFmpeg."""
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

from display_runtime import Session, AdbTouch
from mux_display import Multiplex

with tempfile.TemporaryDirectory() as work:
    fifo = Path(work) / "video.mkv"
    fifo.mkfifo()
    output = Path(work) / "session.mkv"
    session = Session("fixture", "test", "Fixture", False, 8, AdbTouch())
    session.display_id = "7"
    producer = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-re", "-f", "lavfi", "-i",
                                 "testsrc2=size=160x120:rate=10", "-frames:v", "80", "-c:v", "libx264",
                                 "-tune", "zerolatency", "-flush_packets", "1", "-cluster_time_limit", "100",
                                 "-f", "matroska", "-y", str(fifo)])
    session.stop_capture = lambda: None
    evidence = []
    original = tk.Tk.mainloop

    def exercise(root):
        def windows():
            return [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
        def click(label):
            next(w for w in root.winfo_children() if isinstance(w, tk.Button) and w["text"] == label).invoke()
        def rendered():
            return all(getattr(w.winfo_children()[0], "find_all")() and
                       w.winfo_children()[0].itemcget(1, "image") for w in windows())
        def detach():
            evidence.append(len(windows()) == 2 and rendered())
            for w in windows():
                w.tk.call(w.protocol("WM_DELETE_WINDOW"))
            evidence.append(not windows())
        def reopen():
            click("Abrir principal")
            click("Abrir espejo")
        root.after(200, lambda: click("Abrir espejo"))
        root.after(3200, detach)
        root.after(4700, reopen)
        root.after(6500, lambda: evidence.append(len(windows()) == 2 and rendered()))
        original(root)

    try:
        with patch.object(tk.Tk, "mainloop", exercise):
            Multiplex().consume(session, str(fifo), str(output))
        assert producer.wait(timeout=5) == 0
        assert evidence == [True, True, True], evidence
        frames = subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0",
                                          "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", output], text=True)
        assert frames.strip() == "80", frames
        print("Two live viewers detached and reattached; recording contains all 80 input frames.")
    finally:
        if producer.poll() is None:
            producer.kill()
            producer.wait()
