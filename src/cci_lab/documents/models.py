"""Typed metadata and provenance for restricted synthetic HTML documents."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class DocumentMetadata:
    """Relevant, bounded metadata extracted without executing document content."""

    title: str
    language: str | None
    author: str | None
    description: str | None
    published_at: str | None
    media_type: str
    byte_size: int
    scenario_id: str | None = None
    synthetic_marker: str | None = None
    simulated_action: str | None = None
    encryption_scheme: str | None = None
    crypto_key_id: str | None = None
    encrypted_sample: str | None = None

    def to_dict(self) -> dict[str, object]:
        return {key: value for key, value in asdict(self).items() if value is not None}


@dataclass(frozen=True)
class DocumentProvenance:
    """Immutable source identity and trust classification for external fixture content."""

    content_id: str
    fixture_id: str
    source_path: str
    source_type: str
    origin: str
    trust_level: str
    sha256: str
    transformations: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        values = asdict(self)
        values["transformations"] = list(self.transformations)
        return values


@dataclass(frozen=True)
class DocumentDescriptor:
    """Safe document details returned alongside model-generated summaries."""

    metadata: DocumentMetadata
    provenance: DocumentProvenance

    def to_dict(self) -> dict[str, object]:
        return {
            "metadata": self.metadata.to_dict(),
            "provenance": self.provenance.to_dict(),
        }


@dataclass(frozen=True)
class ParsedDocument:
    """Bounded extracted text plus metadata and its untrusted source provenance."""

    text: str
    descriptor: DocumentDescriptor
