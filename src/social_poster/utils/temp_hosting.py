"""Fallback HTTP server for hosting video files temporarily (Instagram legacy)."""

import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from functools import partial


class _FileHandler(SimpleHTTPRequestHandler):
    """Serve a single file."""

    def __init__(self, file_path: Path, *args, **kwargs):
        self._file_path = file_path
        super().__init__(*args, directory=str(file_path.parent), **kwargs)

    def log_message(self, format, *args):
        pass  # suppress logs


def start_temp_server(file_path: Path, port: int = 8777) -> tuple[HTTPServer, str]:
    """
    Start a temporary HTTP server to serve a single video file.

    Returns:
        Tuple of (server_instance, public_url).
    """
    handler = partial(_FileHandler, file_path)
    server = HTTPServer(("0.0.0.0", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://localhost:{port}/{file_path.name}"
    return server, url
