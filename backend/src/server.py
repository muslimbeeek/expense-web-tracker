from __future__ import annotations

import json
import logging
import os
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from src.logging_config import configure_logging, set_request_id
from src.router import route_request

logger = logging.getLogger(__name__)


def _cors_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": os.getenv("CORS_ALLOW_ORIGIN", "*"),
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
    }


class ExpenseRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_json(
        self,
        status_code: int,
        payload: object,
        request_id: str | None = None,
    ) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if request_id:
            self.send_header("X-Request-Id", request_id)
        for key, value in _cors_headers().items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> tuple[bool, dict]:
        length_header = self.headers.get("Content-Length")
        if not length_header:
            return True, {}
        try:
            length = int(length_header)
        except ValueError:
            return False, {"error": "Invalid Content-Length"}
        if length < 0:
            return False, {"error": "Invalid Content-Length"}
        if length == 0:
            return True, {}
        raw = self.rfile.read(length)
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return False, {"error": "Invalid JSON body"}
        if not isinstance(parsed, dict):
            return False, {"error": "JSON body must be an object"}
        return True, parsed

    def _dispatch(self, method: str) -> None:
        request_id = uuid.uuid4().hex[:12]
        set_request_id(request_id)
        started = time.perf_counter()
        parsed = urlparse(self.path)
        clean_path = parsed.path
        query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}

        try:
            ok_body, body_or_err = self._read_json_body()
            if not ok_body:
                duration_ms = (time.perf_counter() - started) * 1000
                logger.warning("%s %s -> 400 invalid body (%.1fms)", method, clean_path, duration_ms)
                self._send_json(400, body_or_err, request_id=request_id)
                return

            status_code, response_data = route_request(
                method=method,
                path=clean_path,
                headers=dict(self.headers),
                body=body_or_err,
                query=query,
            )
            duration_ms = (time.perf_counter() - started) * 1000
            if status_code >= 500:
                logger.error("%s %s -> %d (%.1fms)", method, clean_path, status_code, duration_ms)
            elif status_code >= 400:
                logger.warning("%s %s -> %d (%.1fms)", method, clean_path, status_code, duration_ms)
            else:
                logger.info("%s %s -> %d (%.1fms)", method, clean_path, status_code, duration_ms)
            self._send_json(status_code, response_data, request_id=request_id)
        except Exception:
            duration_ms = (time.perf_counter() - started) * 1000
            logger.exception("Unhandled error on %s %s (%.1fms)", method, clean_path, duration_ms)
            self._send_json(500, {"error": "Internal server error"}, request_id=request_id)
        finally:
            set_request_id("-")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Content-Length", "0")
        for key, value in _cors_headers().items():
            self.send_header(key, value)
        self.end_headers()

    def do_GET(self) -> None:
        self._dispatch("GET")

    def do_POST(self) -> None:
        self._dispatch("POST")

    def do_PUT(self) -> None:
        self._dispatch("PUT")

    def do_PATCH(self) -> None:
        self._dispatch("PATCH")

    def do_DELETE(self) -> None:
        self._dispatch("DELETE")

    def log_message(self, format: str, *args: object) -> None:
        # Request logging is handled with timing and request_id inside _dispatch.
        return


def main() -> None:
    configure_logging()
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), ExpenseRequestHandler)
    logger.info("Server listening on http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down server")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
