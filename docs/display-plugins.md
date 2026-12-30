# Display and touch plugins (API 1)

The default scrcpy window owns its virtual display and input. Use `--touch off` to disable mouse-to-touch forwarding. Keyboard forwarding is separate. For a headless capture use `bash run-telegram.sh exteragram --display ffmpeg --output session.mkv --duration 30`. Output is silent Matroska; choose a new filename.

An installed Python distribution can register a class in the `android_runtime.displays` entry point group. It declares api_version=1, runtime="emulator" and capabilities. A provider with create + present implements run(session, output) and owns its lifecycle. A consume-video provider implements consume(session, fifo, output); scrcpy creates a dedicated display and writes a single Matroska stream. Read the pipe immediately, monitor session.stopped and return on closure. The runtime stops its capture process when the consumer returns. A destination can also declare record or touch. Switching display providers currently starts a new session.

The example in extensions/tk-window uses PyAV and Tk for presentation. Install python3-tk and python3-venv, activate a venv, run `pip install ./extensions/tk-window`, then `bash run-telegram.sh exteragram --display tk` in that environment. F8 toggles pointer forwarding. Letterbox margins are excluded; coordinates use the decoded frame's pixels. This adapter supports one pointer. A desktop session is required.

Custom touch drivers register in android_runtime.touch, declare api_version=1, runtime="emulator" and capabilities={"single-contact"}, and implement send(serial, display_id, action, x, y). Select with --touch-driver NAME on a compatible presenter. The default independent driver uses adb shell input -d. The session binds contacts to the display ID reported at creation and invalidates it at teardown. Plugins run as the local user; install trusted packages.

## Simultaneous destinations

Run `bash run-telegram.sh exteragram --display mux --output session.mkv`. The control window can open or reopen a primary touch view and a read-only mirror. Closing either viewer leaves capture and recording running. Close the controls or choose Finalizar grabación to finalize the MKV. Use --duration for a bounded session. The file is the silent encoded Android video; preview windows share the latest decoded frame and scale it independently. This mode uses one Android display and one capture, and requires Tk, Pillow with ImageTk and FFmpeg (installed by setup.sh).
