import json
import sqlite3
import secrets
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from agent import Agent
from picker import pick_folder

BASE = Path(__file__).resolve().parent
TOKEN = secrets.token_urlsafe(32)


class Dashboard(BaseHTTPRequestHandler):
    def reply(self, body, mime="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        pages = {
            "/": ("index.html", "text/html"),
            "/style.css": ("style.css", "text/css"),
            "/ui.js": ("ui.js", "text/javascript"),
        }
        if self.path not in pages or self.headers.get("Host") != self.server.host:
            return self.send_error(404)
        name, mime = pages[self.path]
        self.reply((BASE / "web" / name).read_bytes().replace(b"__TOKEN__", TOKEN.encode()), mime)

    def do_POST(self):
        if (
            self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get("X-Session") != TOKEN
        ):
            return self.send_error(403)
        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= 16384:
                raise ValueError("Invalid input length.")
            data = json.loads(self.rfile.read(length))
            result = (
                pick_folder()
                if self.path == "/browse"
                else self.server.agent.handle(self.path[1:], data)
            )
            self.reply(json.dumps(result).encode())
        except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as error:
            self.reply(json.dumps(str(error)).encode(), status=400)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 0), Dashboard) as server:
        server.host = f"127.0.0.1:{server.server_port}"
        server.agent = Agent(BASE / ".local")
        url = "http://" + server.host
        print("Open", url, flush=True)
        import threading
        import sys

        if "--no-browser" not in sys.argv:
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
