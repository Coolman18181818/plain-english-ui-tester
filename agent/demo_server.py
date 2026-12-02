"""Serves the demo website on http://localhost so the agent has something to test."""
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEMO_SITE_DIR = Path(__file__).resolve().parent.parent / "demo_site"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # keep the console clean
        pass


def start_demo_server(port: int = 0):
    """Start the server in a background thread.

    port=0 lets the OS pick a free port. Returns (server, base_url).
    Call server.shutdown() when finished.
    """
    handler = partial(_QuietHandler, directory=str(DEMO_SITE_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}/"
    return server, base_url
