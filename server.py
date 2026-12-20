"""Serve the production dashboard on localhost."""
import os

from runway.api import Handler, ThreadingHTTPServer, create_server, encode
from runway.settings import DEFAULT_MODEL, WEB, load_settings


def run():
    load_settings()
    if not (WEB / "index.html").is_file():
        raise SystemExit("Build the React page first with npm --prefix web run build")
    model = os.getenv("RUNWAY_MODEL", DEFAULT_MODEL)
    port = int(os.getenv("RUNWAY_PORT", "8000"))
    with create_server(port, model) as server:
        print(f"Runway at http://127.0.0.1:{server.server_port} using {model}", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    run()
