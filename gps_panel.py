"""Local GPS controller for one active Android instance."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from src.android_runtime.gps import Position

ROOT = Path(__file__).resolve().parent


class Controller:
    def __init__(self, serial, client):
        self.serial = serial
        config = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        self.profile = config / "android-runtime" / (client + "-gps.json")
        source = self.profile if self.profile.exists() else ROOT / "profiles/gps-default.json"
        self.position = Position(**json.loads(source.read_text()))
        self.result = {"requested": vars(self.position), "state": "pendiente"}

    def apply(self, point):
        self.position = point
        self.profile.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.profile.parent, mode="w", delete=False) as tmp:
            json.dump(vars(point), tmp)
        os.replace(tmp.name, self.profile)
        self.result = {"requested": vars(point), "state": "sin confirmar"}
        process = subprocess.run(
            [sys.executable, "laboratory/verify_gps.py", self.serial, str(point.latitude), str(point.longitude)],
            cwd=ROOT, env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
            capture_output=True, text=True, timeout=55)
        for line in process.stdout.splitlines():
            if line.startswith("{"):
                self.result.update(json.loads(line))
        self.result["state"] = "confirmada" if process.returncode == 0 else "sin confirmar"
        return self.result


def launch(serial, client):
    controller = Controller(serial, client)
    token = "/" + secrets.token_urlsafe(24)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, content, mime):
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Referrer-Policy", "strict-origin")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            if self.path == token:
                self.reply((ROOT / "gps-panel.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == token + "/state":
                self.reply(json.dumps(controller.result).encode(), "application/json")
            else:
                self.send_error(404)

        def do_POST(self):
            if self.path != token or self.headers.get("Origin") != origin:
                return self.send_error(403)
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 512:
                    raise ValueError()
                coords = json.loads(self.rfile.read(length))
                result = controller.apply(Position(**coords))
            except (ValueError, TypeError):
                return self.send_error(400)
            except (OSError, subprocess.SubprocessError):
                return self.send_error(503)
            self.reply(json.dumps(result).encode(), "application/json")

    server = HTTPServer(("127.0.0.1", 0), Handler)
    origin = "http://127.0.0.1:" + str(server.server_port)
    try:
        print("[GPS]", json.dumps(controller.apply(controller.position)), flush=True)
    except (OSError, subprocess.SubprocessError) as exc:
        print("[GPS]", exc, flush=True)
    print("[GPS] Abrí el mapa:", origin + token, flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
