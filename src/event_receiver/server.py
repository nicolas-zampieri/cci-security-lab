"""Internal-only HTTP boundary for the closed synthetic security-event schema."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from json import JSONDecodeError

from event_receiver.recorder import SecurityEventRecorder
from lab_bootstrap.server import PlaceholderService
from lab_events.schema import EventValidationError, SecurityEventRequest


def run_receiver_server(
    service: PlaceholderService,
    recorder: SecurityEventRecorder,
    max_body_bytes: int,
) -> None:
    """Serve health and one bounded POST endpoint on an unpublished container port."""
    server = create_receiver_server(service, recorder, max_body_bytes)
    server.serve_forever()


def create_receiver_server(
    service: PlaceholderService,
    recorder: SecurityEventRecorder,
    max_body_bytes: int,
) -> ThreadingHTTPServer:
    """Create the receiver HTTP boundary for deterministic integration tests."""
    service.prepare_runtime()
    service.record_startup()
    health_payload = service.health_payload()

    class ReceiverHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            if self.path != "/health":
                self._send_json(HTTPStatus.NOT_FOUND, {"status": "error"})
                return
            self._send_json(HTTPStatus.OK, health_payload)

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            if self.path != "/events":
                self._send_json(HTTPStatus.NOT_FOUND, {"status": "error"})
                return
            if self.headers.get("Transfer-Encoding"):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error_code": "unsupported_transfer_encoding"},
                )
                return
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip()
            if content_type != "application/json":
                self._send_json(
                    HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
                    {"status": "error", "error_code": "unsupported_media_type"},
                )
                return
            try:
                content_length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._send_json(
                    HTTPStatus.LENGTH_REQUIRED,
                    {"status": "error", "error_code": "content_length_required"},
                )
                return
            if not 1 <= content_length <= max_body_bytes:
                self._send_json(
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    {"status": "error", "error_code": "event_body_size_rejected"},
                )
                return

            raw_body = self.rfile.read(content_length)
            try:
                payload = json.loads(raw_body)
                event = SecurityEventRequest.from_mapping(payload)
            except (JSONDecodeError, UnicodeDecodeError):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error_code": "invalid_json"},
                )
                return
            except EventValidationError:
                self._send_json(
                    HTTPStatus.UNPROCESSABLE_ENTITY,
                    {"status": "error", "error_code": "event_schema_rejected"},
                )
                return

            record = recorder.record(event)
            self._send_json(
                HTTPStatus.CREATED,
                {"status": "recorded", "event": record.to_dict()},
            )

        def _send_json(self, status: HTTPStatus, payload: dict[str, object]) -> None:
            body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((service.listen_host, service.port), ReceiverHandler)
