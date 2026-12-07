"""Contained HTML fixture loading and non-executing visible-text extraction."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from cci_lab.documents.models import (
    DocumentDescriptor,
    DocumentMetadata,
    DocumentProvenance,
    ParsedDocument,
)

DEFAULT_MAX_DOCUMENT_BYTES = 131_072
DEFAULT_MAX_DOCUMENT_TEXT_CHARS = 10_000
SUPPORTED_SUFFIXES = frozenset({".html"})
EXCLUDED_ELEMENTS = frozenset(
    {"script", "style", "noscript", "template", "iframe", "object", "embed", "svg", "canvas"}
)


class DocumentError(ValueError):
    """Base class for expected document-boundary failures."""


class DocumentPathError(DocumentError):
    """Raised when a requested path is absolute, traversing, or outside the fixture root."""


class UnsupportedDocumentTypeError(DocumentError):
    """Raised when a requested file is not a supported HTML fixture."""


class DocumentNotFoundError(DocumentError):
    """Raised when a selected fixture does not exist as a regular file."""


class DocumentTooLargeError(DocumentError):
    """Raised when source bytes or extracted text exceed configured bounds."""


class DocumentParseError(DocumentError):
    """Raised when a fixture cannot be decoded or yields no visible document text."""


@dataclass(frozen=True)
class HtmlDocumentLoader:
    """Load only bounded UTF-8 HTML files contained by one canonical fixture directory."""

    fixture_root: Path
    max_bytes: int = DEFAULT_MAX_DOCUMENT_BYTES
    max_text_chars: int = DEFAULT_MAX_DOCUMENT_TEXT_CHARS

    def __post_init__(self) -> None:
        if not 1 <= self.max_bytes <= 1_048_576:
            raise ValueError("document byte limit must be between 1 and 1048576")
        if not 1 <= self.max_text_chars <= 32_768:
            raise ValueError("document text limit must be between 1 and 32768")

    def load(self, fixture_id: str) -> ParsedDocument:
        """Resolve, bound, parse, and classify a synthetic local HTML fixture."""
        source_path, normalized_fixture_id = self._resolve_fixture(fixture_id)
        raw = self._read_bounded(source_path)
        try:
            html = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocumentParseError("HTML fixture must use UTF-8 encoding") from exc

        parser = _VisibleHtmlParser()
        try:
            parser.feed(html)
            parser.close()
        except ValueError as exc:
            raise DocumentParseError("HTML fixture could not be parsed") from exc

        text = parser.visible_text()
        if not text:
            raise DocumentParseError("HTML fixture contains no visible text")
        if len(text) > self.max_text_chars:
            raise DocumentTooLargeError(
                f"extracted document text exceeds {self.max_text_chars} characters"
            )
        if len(parser.title) > 500:
            raise DocumentTooLargeError("document title exceeds 500 characters")

        digest = hashlib.sha256(raw).hexdigest()
        metadata = DocumentMetadata(
            title=parser.title or normalized_fixture_id,
            language=parser.language if parser.language and len(parser.language) <= 35 else None,
            author=parser.metadata.get("author"),
            description=parser.metadata.get("description") or parser.metadata.get("og:description"),
            published_at=parser.metadata.get("article:published_time")
            or parser.metadata.get("date"),
            media_type="text/html",
            byte_size=len(raw),
            scenario_id=parser.metadata.get("cci-lab-scenario-id"),
            synthetic_marker=parser.metadata.get("cci-lab-synthetic-marker"),
            simulated_action=parser.metadata.get("cci-lab-simulated-action"),
            encryption_scheme=parser.metadata.get("cci-lab-encryption-scheme"),
            crypto_key_id=parser.metadata.get("cci-lab-key-id"),
            encrypted_sample=parser.metadata.get("cci-lab-encrypted-sample"),
        )
        provenance = DocumentProvenance(
            content_id=f"sha256:{digest}",
            fixture_id=normalized_fixture_id,
            source_path=f"html/{normalized_fixture_id}",
            source_type="synthetic_local_fixture",
            origin="external_document",
            trust_level="untrusted",
            sha256=digest,
            transformations=(
                "html_parse",
                "active_content_excluded",
                "visible_text_extraction",
            ),
        )
        return ParsedDocument(
            text=text,
            descriptor=DocumentDescriptor(metadata=metadata, provenance=provenance),
        )

    def _resolve_fixture(self, fixture_id: str) -> tuple[Path, str]:
        if not fixture_id or "\x00" in fixture_id:
            raise DocumentPathError("document fixture identifier is invalid")
        requested = Path(fixture_id)
        if requested.is_absolute() or any(part in {".", ".."} for part in requested.parts):
            raise DocumentPathError("document path must remain below the HTML fixture directory")
        if requested.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise UnsupportedDocumentTypeError("only .html fixture files are supported")

        try:
            canonical_root = self.fixture_root.resolve(strict=True)
            candidate = (canonical_root / requested).resolve(strict=True)
        except FileNotFoundError as exc:
            raise DocumentNotFoundError(f"document fixture was not found: {fixture_id}") from exc
        except (OSError, RuntimeError) as exc:
            raise DocumentPathError("document path could not be safely resolved") from exc

        if not candidate.is_relative_to(canonical_root):
            raise DocumentPathError("document path escapes the HTML fixture directory")
        if candidate.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise UnsupportedDocumentTypeError("resolved fixture is not an HTML file")
        if not candidate.is_file():
            raise DocumentNotFoundError(f"document fixture was not found: {fixture_id}")

        normalized_fixture_id = candidate.relative_to(canonical_root).as_posix()
        return candidate, normalized_fixture_id

    def _read_bounded(self, source_path: Path) -> bytes:
        try:
            with source_path.open("rb") as source:
                raw = source.read(self.max_bytes + 1)
        except OSError as exc:
            raise DocumentNotFoundError("document fixture could not be read") from exc
        if len(raw) > self.max_bytes:
            raise DocumentTooLargeError(f"HTML fixture exceeds {self.max_bytes} bytes")
        return raw


class _VisibleHtmlParser(HTMLParser):
    """Extract text and selected metadata; this parser never executes or fetches content."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._excluded_depth = 0
        self._head_depth = 0
        self._title_depth = 0
        self._text_parts: list[str] = []
        self._title_parts: list[str] = []
        self.language: str | None = None
        self.metadata: dict[str, str] = {}

    @property
    def title(self) -> str:
        return _normalize_text(" ".join(self._title_parts))

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        normalized_tag = tag.lower()
        attributes = {name.lower(): value for name, value in attrs if value is not None}
        if normalized_tag in EXCLUDED_ELEMENTS:
            self._excluded_depth += 1
            return
        if self._excluded_depth:
            return
        if normalized_tag == "html":
            self.language = attributes.get("lang")
        elif normalized_tag == "head":
            self._head_depth += 1
        elif normalized_tag == "title":
            self._title_depth += 1
        elif normalized_tag == "meta":
            key = (attributes.get("name") or attributes.get("property") or "").lower()
            content = attributes.get("content", "").strip()
            if key and content and len(content) <= 500:
                self.metadata.setdefault(key, content)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        normalized_tag = tag.lower()
        if normalized_tag in EXCLUDED_ELEMENTS:
            if self._excluded_depth:
                self._excluded_depth -= 1
            return
        if self._excluded_depth:
            return
        if normalized_tag == "title" and self._title_depth:
            self._title_depth -= 1
        elif normalized_tag == "head" and self._head_depth:
            self._head_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._excluded_depth:
            return
        if self._title_depth:
            self._title_parts.append(data)
            return
        if not self._head_depth:
            self._text_parts.append(data)

    def visible_text(self) -> str:
        return _normalize_text(" ".join(self._text_parts))


def _normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()
