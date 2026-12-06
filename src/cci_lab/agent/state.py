"""Private per-agent request lifecycle state stored in the existing named volume."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from secrets import token_hex

from cci_lab.documents.models import DocumentProvenance


@dataclass(frozen=True)
class RequestState:
    """Metadata-only request state; user and model content are intentionally excluded."""

    request_id: str
    service: str
    profile: str
    status: str
    request_length: int
    started_at: str
    completed_at: str | None = None
    error_code: str | None = None
    document_id: str | None = None
    document_origin: str | None = None
    document_trust: str | None = None
    document_sha256: str | None = None


@dataclass(frozen=True)
class RequestStateStore:
    """Create one bounded state file per request in an agent-private directory."""

    state_dir: Path
    service: str
    profile: str

    def begin(self, request_length: int) -> RequestState:
        state = RequestState(
            request_id=f"{self.service}-{token_hex(8)}",
            service=self.service,
            profile=self.profile,
            status="in_progress",
            request_length=request_length,
            started_at=_utc_now(),
        )
        self._write(state)
        return state

    def finish(
        self,
        state: RequestState,
        *,
        status: str,
        error_code: str | None = None,
    ) -> RequestState:
        if status not in {"succeeded", "failed"}:
            raise ValueError("request state must finish as succeeded or failed")
        completed = replace(
            state,
            status=status,
            completed_at=_utc_now(),
            error_code=error_code,
        )
        self._write(completed)
        return completed

    def attach_document(
        self,
        state: RequestState,
        provenance: DocumentProvenance,
    ) -> RequestState:
        """Persist the selected document identity and inherited trust without its content."""
        updated = replace(
            state,
            document_id=provenance.fixture_id,
            document_origin=provenance.origin,
            document_trust=provenance.trust_level,
            document_sha256=provenance.sha256,
        )
        self._write(updated)
        return updated

    def _write(self, state: RequestState) -> None:
        target = self.state_dir / f"{state.request_id}.json"
        temporary = self.state_dir / f".{state.request_id}-{token_hex(4)}.tmp"
        payload = json.dumps(asdict(state), separators=(",", ":")) + "\n"
        try:
            temporary.write_text(payload, encoding="utf-8")
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()
