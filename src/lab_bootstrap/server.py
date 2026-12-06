"""Minimal health-only HTTP server used to verify container infrastructure."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

INTERNAL_LISTEN_HOST = "0.0.0.0"  # noqa: S104 - bound only inside unpublished containers


class ConfigurationError(ValueError):
    """Raised when placeholder service configuration is invalid."""


def require_exact(environment: Mapping[str, str], key: str, expected: str) -> str:
    """Return a required environment value only when it matches the safe fixed value."""
    value = environment.get(key)
    if value != expected:
        raise ConfigurationError(f"{key} must be {expected!r}")
    return value


def reject_unknown_cci_settings(
    environment: Mapping[str, str], allowed_settings: frozenset[str]
) -> None:
    """Reject misspelled or unreviewed CCI-prefixed configuration."""
    unknown = sorted(
        key for key in environment if key.startswith("CCI_") and key not in allowed_settings
    )
    if unknown:
        raise ConfigurationError(f"unknown CCI settings: {', '.join(unknown)}")


@dataclass(frozen=True)
class PlaceholderService:
    """Validated identity and writable locations for a health-only service."""

    service_name: str
    role: str
    profile: str
    listen_host: str
    port: int
    state_dir: Path
    log_dir: Path
    placeholder: bool = True

    def prepare_runtime(self) -> None:
        """Confirm that dedicated named-volume paths exist and are writable."""
        for directory in (self.state_dir, self.log_dir):
            if not directory.is_dir():
                raise ConfigurationError(f"runtime directory is missing: {directory}")
            probe = directory / ".write-probe"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()

    def health_payload(self) -> dict[str, object]:
        """Return the deterministic health response exposed by the placeholder."""
        return {
            "status": "ok",
            "service": self.service_name,
            "role": self.role,
            "profile": self.profile,
            "placeholder": self.placeholder,
        }

    def record_startup(self) -> None:
        """Write a bounded bootstrap event to this service's dedicated log volume."""
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": "placeholder_started" if self.placeholder else "service_started",
            "service": self.service_name,
            "role": self.role,
            "profile": self.profile,
            "simulation": False,
        }
        with (self.log_dir / "bootstrap.jsonl").open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(event, separators=(",", ":")) + "\n")


def run_health_server(service: PlaceholderService) -> None:
    """Start a server exposing only GET /health for infrastructure verification."""
    service.prepare_runtime()
    service.record_startup()
    payload = json.dumps(service.health_payload(), separators=(",", ":")).encode("utf-8")

    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            if self.path != "/health":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
            self.send_error(HTTPStatus.METHOD_NOT_ALLOWED)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer((service.listen_host, service.port), HealthHandler)
    server.serve_forever()
