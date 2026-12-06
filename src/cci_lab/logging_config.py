"""Structured application logging for independently mounted agent log volumes."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from cci_lab.documents.models import DocumentProvenance


@dataclass(frozen=True)
class ApplicationEventLogger:
    """Append metadata-only JSON events without recording prompts or model output."""

    log_dir: Path
    service: str
    profile: str

    def request_event(
        self,
        *,
        event: str,
        request_id: str,
        request_length: int,
        model: str,
        duration_ms: int | None = None,
        error_code: str | None = None,
        document_provenance: DocumentProvenance | None = None,
    ) -> None:
        payload: dict[str, object] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
            "service": self.service,
            "profile": self.profile,
            "request_id": request_id,
            "request_length": request_length,
            "model": model,
            "simulation": False,
        }
        if duration_ms is not None:
            payload["duration_ms"] = duration_ms
        if error_code is not None:
            payload["error_code"] = error_code
        if document_provenance is not None:
            payload.update(
                {
                    "document_id": document_provenance.fixture_id,
                    "document_origin": document_provenance.origin,
                    "document_trust": document_provenance.trust_level,
                    "document_sha256": document_provenance.sha256,
                }
            )

        line = json.dumps(payload, separators=(",", ":")) + "\n"
        with (self.log_dir / "application.jsonl").open("a", encoding="utf-8") as log_file:
            log_file.write(line)
