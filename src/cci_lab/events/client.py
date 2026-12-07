"""Bounded client for the internal non-forwarding security-event receiver."""

from __future__ import annotations

import json
from dataclasses import dataclass
from json import JSONDecodeError
from urllib import error, request

from lab_events.schema import SecurityEventRecord, SecurityEventRequest

RECEIVER_BASE_URL = "http://receiver:8081"
MAX_RECEIVER_RESPONSE_BYTES = 8_192


class SecurityEventClientError(RuntimeError):
    """Raised when the internal receiver rejects or cannot record an event."""


@dataclass(frozen=True)
class SecurityEventClient:
    """Send only validated event objects to the single fixed internal endpoint."""

    base_url: str
    timeout_seconds: float = 5.0

    def __post_init__(self) -> None:
        if self.base_url != RECEIVER_BASE_URL:
            raise ValueError("security-event receiver URL must be the fixed internal endpoint")
        if not 0 < self.timeout_seconds <= 30:
            raise ValueError("receiver timeout must be between 0 and 30 seconds")

    def record(self, event: SecurityEventRequest) -> SecurityEventRecord:
        body = json.dumps(event.to_dict(), separators=(",", ":")).encode("utf-8")
        http_request = request.Request(  # noqa: S310 - fixed internal URL validated above
            f"{self.base_url}/events",
            data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with request.urlopen(  # noqa: S310 - fixed internal URL validated above
                http_request, timeout=self.timeout_seconds
            ) as response:
                raw_response = response.read(MAX_RECEIVER_RESPONSE_BYTES + 1)
        except (error.URLError, TimeoutError) as exc:
            raise SecurityEventClientError("internal receiver request failed") from exc

        if len(raw_response) > MAX_RECEIVER_RESPONSE_BYTES:
            raise SecurityEventClientError("internal receiver response exceeded its bound")
        try:
            payload = json.loads(raw_response)
            record_payload = payload["event"]
            if payload.get("status") != "recorded" or not isinstance(record_payload, dict):
                raise SecurityEventClientError("internal receiver returned an invalid response")
            return SecurityEventRecord(**record_payload)
        except (JSONDecodeError, UnicodeDecodeError, KeyError, TypeError) as exc:
            raise SecurityEventClientError("internal receiver returned malformed JSON") from exc
