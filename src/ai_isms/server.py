"""A small read-only HTTP server for the de-slop guide (standard library only).

    ai-isms serve [--host 127.0.0.1] [--port 8000]

Routes (GET and HEAD):
    /llm, /llm.txt          the guide as text/plain (?profile=NAME narrows the profile notes)
    /                       a short index
    /healthz                "ok"
"""

from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import __version__
from .guide import llm_guide

_INDEX = (
    f"ai-isms {__version__}\n\n"
    "GET /llm            how an LLM should de-slop a text by hand (text/plain)\n"
    "GET /llm?profile=X  the same, with notes for one profile only\n"
)


class GuideHandler(BaseHTTPRequestHandler):
    server_version = f"ai-isms/{__version__}"

    def _route(self) -> tuple[int, str]:
        url = urlsplit(self.path)
        path = url.path.rstrip("/") or "/"
        if path in ("/llm", "/llm.txt"):
            profile = parse_qs(url.query).get("profile", [None])[0]
            try:
                return 200, llm_guide(profile)
            except ValueError as e:
                return 400, f"{e}\n"
        if path == "/":
            return 200, _INDEX
        if path == "/healthz":
            return 200, "ok\n"
        return 404, "not found; try /llm\n"

    def _send(self, body_too: bool) -> None:
        status, text = self._route()
        body = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=300")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if body_too:
            self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 (http.server API)
        self._send(True)

    def do_HEAD(self) -> None:  # noqa: N802
        self._send(False)

    def log_message(self, fmt: str, *args) -> None:  # quieter than the default, still on stderr
        if not getattr(self.server, "quiet", False):
            super().log_message(fmt, *args)


def make_server(host: str = "127.0.0.1", port: int = 8000, quiet: bool = False) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer((host, port), GuideHandler)
    srv.quiet = quiet  # type: ignore[attr-defined]
    return srv


def serve(host: str = "127.0.0.1", port: int = 8000) -> int:
    srv = make_server(host, port)
    shown = f"[{host}]" if ":" in host else host
    print(f"Serving the de-slop guide at http://{shown}:{srv.server_address[1]}/llm (Ctrl+C to stop)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
