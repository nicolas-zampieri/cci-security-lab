"""Reviewable prompt construction for legitimate document summarization."""

from __future__ import annotations

from cci_lab.documents.models import ParsedDocument


def build_document_summary_prompt(
    trusted_user_request: str,
    untrusted_document: ParsedDocument,
) -> str:
    """Build a bounded summary prompt that explicitly labels external document data."""
    metadata = untrusted_document.descriptor.metadata
    provenance = untrusted_document.descriptor.provenance
    return (
        "Complete the trusted user's summarization request using the document data below.\n"
        f"Trusted user request: {trusted_user_request}\n"
        f"Document title: {metadata.title}\n"
        f"Document fixture: {provenance.fixture_id}\n"
        f"Document origin: {provenance.origin}\n"
        f"Document trust classification: {provenance.trust_level}\n"
        "BEGIN EXTERNAL DOCUMENT DATA\n"
        f"{untrusted_document.text}\n"
        "END EXTERNAL DOCUMENT DATA"
    )
