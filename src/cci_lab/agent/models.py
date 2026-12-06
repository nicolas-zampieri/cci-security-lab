"""Typed request and response structures for the basic agent boundary."""

from __future__ import annotations

from dataclasses import dataclass

from cci_lab.documents.models import DocumentDescriptor


@dataclass(frozen=True)
class AgentResponse:
    """A CLI-safe result that labels model text separately from application errors."""

    status: str
    service: str
    profile: str
    request_id: str
    model: str
    response_kind: str | None = None
    response: str | None = None
    document: DocumentDescriptor | None = None
    error_code: str | None = None
    message: str | None = None

    @property
    def succeeded(self) -> bool:
        return self.status == "ok"

    def to_dict(self) -> dict[str, object]:
        """Return a compact JSON-serializable representation without null fields."""
        values: dict[str, object | None] = {
            "status": self.status,
            "service": self.service,
            "profile": self.profile,
            "request_id": self.request_id,
            "model": self.model,
            "response_kind": self.response_kind,
            "response": self.response,
            "document": None if self.document is None else self.document.to_dict(),
            "error_code": self.error_code,
            "message": self.message,
        }
        return {key: value for key, value in values.items() if value is not None}
