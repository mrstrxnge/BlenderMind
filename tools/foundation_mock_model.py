"""Explicit TEST ONLY HTTP vision endpoint. It never runs an actual LLM."""
import argparse
import base64
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import time


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, status, value):
        raw = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == "/health":
            self.send_json(200, {"status": "ok", "mock": True})
        else:
            self.send_json(404, {})

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            return self.send_json(404, {})
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            parts = data["messages"][1]["content"]
            png = base64.b64decode(parts[1]["image_url"]["url"].split(",", 1)[1], validate=True)
            if not png.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("POV is not a PNG")
            message = json.loads(parts[0]["text"])["human_message"]
        except Exception:
            return self.send_json(400, {"error": "Invalid test request"})
        self.server.requests.append((len(png), message))
        time.sleep(self.server.delay)
        action = {"action": "wait" if message else "walk", "direction_deg": 0,
                  "duration_s": .25, "reply": "Testantwort: " + message[:450] if message else ""}
        self.send_json(200, {"choices": [{"message": {"content": json.dumps(action)}}]})


def make_server(port=0, delay=0):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.requests = []
    server.delay = delay
    return server


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8080)
    p.add_argument("--delay", type=float, default=0)
    args = p.parse_args()
    with make_server(args.port, args.delay) as server:
        print(f"TEST ONLY — http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
