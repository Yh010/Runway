"""Serve the production React build and two local JSON endpoints."""
import json
import os
from datetime import date
from decimal import Decimal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web" / "dist"


def load_settings():
    if (ROOT / ".env").exists():
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key in {"RUNWAY_MODEL", "OLLAMA_HOST", "RUNWAY_PORT"}:
                os.environ.setdefault(key, value.strip())


def encode(value):
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(type(value).__name__)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def reply(self, payload, status=200):
        body = json.dumps(payload, default=encode, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.partition("?")[0] == "/api/data":
            return self.reply(self.server.snapshot)
        super().do_GET()

    def do_POST(self):
        if self.path != "/api/ask":
            return self.reply({"error": "Unknown endpoint"}, 404)
        if self.headers.get_content_type() != "application/json":
            return self.reply({"error": "Expected JSON"}, 415)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 8192:
                raise ValueError
            question = json.loads(self.rfile.read(size))["question"]
            if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return self.reply({"error": "Enter a question of 1 to 1000 characters."}, 400)

        from agent import ask
        try:
            result = ask(question, model=self.server.model, funding=self.server.snapshot["plan"])
        except ValueError as exc:
            return self.reply({"error": str(exc)}, 422)
        except (OSError, RuntimeError):
            return self.reply({"error": "Check Ollama and the configured model, or set RUNWAY_MODEL=offline."}, 503)
        self.reply(result)


def run():
    load_settings()
    from forecast import baseline
    from planner import plan

    if not (WEB / "index.html").is_file():
        raise SystemExit("Build the React page first with npm --prefix web run build")
    rows = baseline()
    port = int(os.getenv("RUNWAY_PORT", "8000"))
    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        server.model = os.getenv("RUNWAY_MODEL", "qwen2.5-coder:3b")
        server.snapshot = {"forecast": rows, "plan": plan(rows), "model": server.model}
        print(f"Runway at http://127.0.0.1:{port} using {server.model}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    run()
