from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from src.router import route_request


def _cors_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Origin": os.getenv("CORS_ALLOW_ORIGIN", "*"),
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization",
    }


class ExpenseRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_json(self, status_code: int, payload: object) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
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
        parsed = urlparse(self.path)
        clean_path = parsed.path
        query = {k: v[0] if len(v) == 1 else v for k, v in parse_qs(parsed.query).items()}

        ok_body, body_or_err = self._read_json_body()
        if not ok_body:
            self._send_json(400, body_or_err)
            return

        try:
            status_code, response_data = route_request(
                method=method,
                path=clean_path,
                headers=dict(self.headers),
                body=body_or_err,
                query=query,
            )
            self._send_json(status_code, response_data)
        except ValueError as exc:
            self._send_json(400, {"error": str(exc)})
        except PermissionError as exc:
            self._send_json(403, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": f"Internal server error: {exc}"})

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
        print(f"[server] {self.address_string()} - {format % args}")


def main() -> None:
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), ExpenseRequestHandler)
    print(f"Listening on http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
