"""HTTP transport for the dashboard and question endpoint."""
import json
from datetime import date
from decimal import Decimal
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from .settings import WEB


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
            payload = json.loads(self.rfile.read(size))
            question = payload["question"]
            if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return self.reply({"error": "Enter a question of 1 to 1000 characters."}, 400)

        from .agent import ask
        try:
            result = ask(question, model=self.server.model, funding=self.server.snapshot["plan"],
                         context=payload.get("context"))
        except ValueError as exc:
            return self.reply({"error": str(exc)}, 422)
        except (OSError, RuntimeError):
            return self.reply({"error": "Check Ollama and the configured model."}, 503)
        self.reply(result)


def create_server(port, model):
    """Build the funding snapshot once, before accepting requests."""
    from .forecast import baseline
    from .funding import plan

    rows = baseline()
    snapshot = {"forecast": rows, "plan": plan(rows), "model": model}
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.model = model
    server.snapshot = snapshot
    return server
