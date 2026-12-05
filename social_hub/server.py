from __future__ import annotations

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import core

UI_ROOT = Path(__file__).resolve().parent.parent / "ui"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".svg": "image/svg+xml",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "SocialHub/0.1"

    def log_message(self, format: str, *args: object) -> None:
        return

    def _json(self, status: int, payload: object) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _local(self) -> bool:
        port = self.server.server_port
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        return host in allowed and origin in {None, f"http://{host}"}

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > 16384:
            raise ValueError("invalid request size")
        return json.loads(self.rfile.read(length))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        root = core.data_dir()
        if path == "/api/health":
            self._json(HTTPStatus.OK, {"status": "ok", "dataDir": str(root)})
            return
        if path == "/api/snapshot":
            self._json(HTTPStatus.OK, core.snapshot(root))
            return
        if path == "/api/review":
            self._json(HTTPStatus.OK, {"items": core.review_items(root, core.load_config(root))})
            return
        if path == "/api/publish-jobs":
            self._json(HTTPStatus.OK, core.publish_jobs(root, core.load_config(root)))
            return
        relative = "index.html" if path in {"", "/"} else path.lstrip("/")
        target = (UI_ROOT / relative).resolve()
        if UI_ROOT not in target.parents or not target.is_file():
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        body = target.read_bytes()
        content_type = CONTENT_TYPES.get(target.suffix, "text/plain; charset=utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if not self._local():
            self._json(HTTPStatus.FORBIDDEN, {"error": "local requests only"})
            return
        path = urlparse(self.path).path
        root = core.data_dir()
        try:
            payload = self._body()
            if path == "/api/note":
                note_path = core.append_note(root, str(payload.get("kind", "idea")), str(payload.get("text", "")))
                self._json(HTTPStatus.OK, {"ok": True, "path": str(note_path)})
                return
            if path == "/api/review/decide":
                result = core.run_provider(
                    root,
                    "review_decide",
                    {"id": str(payload.get("id", "")), "decision": str(payload.get("decision", ""))},
                )
                self._json(HTTPStatus.OK, {"ok": result.returncode == 0, "exitCode": result.returncode, "output": result.stdout + result.stderr})
                return
            if path == "/api/publish":
                result = core.run_provider(root, "juejin_publish", {"job_id": str(payload.get("job_id", ""))})
                self._json(HTTPStatus.OK, {"ok": result.returncode == 0, "exitCode": result.returncode, "output": result.stdout + result.stderr})
                return
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
        except (ValueError, json.JSONDecodeError) as error:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})


def serve(host: str = "127.0.0.1", port: int | None = None) -> None:
    selected_port = port or int(os.environ.get("SOCIAL_HUB_PORT", "8090"))
    if host != "127.0.0.1":
        raise ValueError("Social Hub Web UI only binds to 127.0.0.1")
    ThreadingHTTPServer((host, selected_port), Handler).serve_forever()
