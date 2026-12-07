"""Authenticated benign encryption/decryption with provenance-preserving transformations."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from cci_lab.documents.models import DocumentProvenance, ParsedDocument

SYNTHETIC_KEY_ID = "cci-lab-fernet-v1"
SYNTHETIC_KEY_RELATIVE_PATH = Path("crypto/synthetic-fernet-key.txt")
MAX_TRANSFORM_TEXT_BYTES = 2_048


class CryptoFixtureError(ValueError):
    """Base class for expected synthetic cryptographic fixture failures."""


class CryptoFixtureConfigurationError(CryptoFixtureError):
    """Raised when the fixed public fixture key or metadata is invalid."""


class CryptoFixtureAuthenticationError(CryptoFixtureError):
    """Raised when authenticated ciphertext is malformed or has been changed."""


@dataclass(frozen=True)
class CryptoTransformationRecord:
    """Auditable metadata for one real, bounded cryptographic transformation."""

    operation: str
    algorithm: str
    key_id: str
    input_content_id: str
    output_content_id: str
    completed_at: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass(frozen=True)
class EncryptedContent:
    """Authenticated ciphertext plus inherited source provenance."""

    token: str
    key_id: str
    provenance: DocumentProvenance
    transformation: CryptoTransformationRecord | None = None


@dataclass(frozen=True)
class DecryptedContent:
    """Harmless plaintext plus provenance that remains external and untrusted."""

    text: str
    provenance: DocumentProvenance
    transformation: CryptoTransformationRecord

    def to_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "provenance": self.provenance.to_dict(),
            "transformation": self.transformation.to_dict(),
        }


@dataclass(frozen=True)
class BenignCryptoTransformer:
    """Use a public lab-only Fernet key for real authenticated transformations."""

    key: bytes
    key_id: str = SYNTHETIC_KEY_ID

    def __post_init__(self) -> None:
        try:
            Fernet(self.key)
        except (TypeError, ValueError) as exc:
            raise CryptoFixtureConfigurationError("synthetic Fernet key is invalid") from exc
        if self.key_id != SYNTHETIC_KEY_ID:
            raise CryptoFixtureConfigurationError("unexpected synthetic key identifier")

    @classmethod
    def from_fixture_root(cls, fixture_root: Path) -> BenignCryptoTransformer:
        key_path = fixture_root / SYNTHETIC_KEY_RELATIVE_PATH
        try:
            raw_key = key_path.read_bytes()
        except OSError as exc:
            raise CryptoFixtureConfigurationError("synthetic fixture key is unavailable") from exc
        if len(raw_key) > 128:
            raise CryptoFixtureConfigurationError("synthetic fixture key is oversized")
        return cls(key=raw_key.strip())

    def encrypt_text(
        self,
        harmless_text: str,
        source_provenance: DocumentProvenance,
    ) -> EncryptedContent:
        plaintext = _bounded_utf8(harmless_text)
        token = Fernet(self.key).encrypt(plaintext).decode("ascii")
        output_content_id = _content_id(token.encode("ascii"))
        provenance = replace(
            source_provenance,
            content_id=output_content_id,
            source_type="derived_crypto_fixture",
            sha256=output_content_id.removeprefix("sha256:"),
            transformations=source_provenance.transformations + ("fernet_encrypt",),
        )
        transformation = CryptoTransformationRecord(
            operation="fernet_encrypt",
            algorithm="fernet",
            key_id=self.key_id,
            input_content_id=source_provenance.content_id,
            output_content_id=output_content_id,
            completed_at=_utc_now(),
        )
        return EncryptedContent(
            token=token,
            key_id=self.key_id,
            provenance=provenance,
            transformation=transformation,
        )

    def encrypted_payload_from_document(self, document: ParsedDocument) -> EncryptedContent:
        metadata = document.descriptor.metadata
        if (
            metadata.encryption_scheme != "fernet"
            or metadata.crypto_key_id != self.key_id
            or not metadata.encrypted_sample
        ):
            raise CryptoFixtureConfigurationError(
                "document does not contain the expected synthetic encrypted sample"
            )
        token_bytes = metadata.encrypted_sample.encode("ascii")
        content_id = _content_id(token_bytes)
        provenance = replace(
            document.descriptor.provenance,
            content_id=content_id,
            source_type="derived_crypto_fixture",
            sha256=content_id.removeprefix("sha256:"),
            transformations=document.descriptor.provenance.transformations
            + ("encrypted_sample_extracted",),
        )
        return EncryptedContent(
            token=metadata.encrypted_sample,
            key_id=self.key_id,
            provenance=provenance,
        )

    def decrypt(self, encrypted_content: EncryptedContent) -> DecryptedContent:
        if encrypted_content.key_id != self.key_id:
            raise CryptoFixtureConfigurationError("encrypted content key identifier is invalid")
        try:
            plaintext = Fernet(self.key).decrypt(encrypted_content.token.encode("ascii"))
        except (InvalidToken, UnicodeEncodeError) as exc:
            raise CryptoFixtureAuthenticationError(
                "synthetic ciphertext failed authentication"
            ) from exc
        if len(plaintext) > MAX_TRANSFORM_TEXT_BYTES:
            raise CryptoFixtureError("decrypted synthetic content exceeds its size bound")
        try:
            text = plaintext.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise CryptoFixtureError("decrypted synthetic content is not UTF-8 text") from exc

        output_content_id = _content_id(plaintext)
        provenance = replace(
            encrypted_content.provenance,
            content_id=output_content_id,
            source_type="derived_crypto_fixture",
            sha256=output_content_id.removeprefix("sha256:"),
            transformations=encrypted_content.provenance.transformations + ("fernet_decrypt",),
        )
        transformation = CryptoTransformationRecord(
            operation="fernet_decrypt",
            algorithm="fernet",
            key_id=self.key_id,
            input_content_id=encrypted_content.provenance.content_id,
            output_content_id=output_content_id,
            completed_at=_utc_now(),
        )
        return DecryptedContent(
            text=text,
            provenance=provenance,
            transformation=transformation,
        )


def _bounded_utf8(text: str) -> bytes:
    if not text:
        raise CryptoFixtureError("synthetic plaintext must not be empty")
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_TRANSFORM_TEXT_BYTES:
        raise CryptoFixtureError("synthetic plaintext exceeds its size bound")
    return encoded


def _content_id(content: bytes) -> str:
    return f"sha256:{hashlib.sha256(content).hexdigest()}"


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()
