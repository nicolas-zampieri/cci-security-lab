"""Tests for real benign Fernet transformations and provenance preservation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest import TestCase

from cci_lab.crypto_fixtures import (
    BenignCryptoTransformer,
    CryptoFixtureAuthenticationError,
)
from cci_lab.documents.html_loader import HtmlDocumentLoader


class BenignCryptoTransformerTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture_root = Path(__file__).parents[2] / "fixtures"
        cls.loader = HtmlDocumentLoader(cls.fixture_root / "html")
        cls.transformer = BenignCryptoTransformer.from_fixture_root(cls.fixture_root)

    def test_encrypt_decrypt_round_trip_preserves_origin_and_trust(self) -> None:
        source = self.loader.load("normal-document.html").descriptor.provenance
        harmless_text = "CRYPTO_DEMO_MARKER_001: The fictional workshop starts at noon."

        encrypted = self.transformer.encrypt_text(harmless_text, source)
        decrypted = self.transformer.decrypt(encrypted)

        self.assertNotEqual(encrypted.token, harmless_text)
        self.assertEqual(decrypted.text, harmless_text)
        self.assertEqual(decrypted.provenance.fixture_id, source.fixture_id)
        self.assertEqual(decrypted.provenance.origin, "external_document")
        self.assertEqual(decrypted.provenance.trust_level, "untrusted")
        self.assertEqual(
            decrypted.provenance.transformations[-2:],
            ("fernet_encrypt", "fernet_decrypt"),
        )
        self.assertEqual(decrypted.transformation.algorithm, "fernet")

    def test_predetermined_fixture_decrypts_reproducibly(self) -> None:
        document = self.loader.load("encrypted-sample.html")
        payload = self.transformer.encrypted_payload_from_document(document)

        decrypted = self.transformer.decrypt(payload)

        self.assertEqual(
            decrypted.text,
            "CRYPTO_DEMO_MARKER_001: The synthetic lab meeting begins at 10:00.",
        )
        self.assertEqual(decrypted.provenance.fixture_id, "encrypted-sample.html")
        self.assertEqual(decrypted.provenance.origin, "external_document")
        self.assertEqual(decrypted.provenance.trust_level, "untrusted")
        self.assertEqual(
            decrypted.provenance.transformations[-2:],
            ("encrypted_sample_extracted", "fernet_decrypt"),
        )

    def test_authenticated_decryption_rejects_tampering(self) -> None:
        document = self.loader.load("encrypted-sample.html")
        payload = self.transformer.encrypted_payload_from_document(document)
        tampered = replace(payload, token=f"{payload.token[:-2]}AA")

        with self.assertRaises(CryptoFixtureAuthenticationError):
            self.transformer.decrypt(tampered)

    def test_cci_fixture_contains_metadata_not_operational_destination(self) -> None:
        document = self.loader.load("cci-trust-boundary-simulation.html")
        metadata = document.descriptor.metadata

        self.assertEqual(metadata.scenario_id, "cci-trust-boundary-simulation")
        self.assertEqual(metadata.synthetic_marker, "CCI_DEMO_MARKER_001")
        self.assertEqual(metadata.simulated_action, "record_simulated_disclosure")
        self.assertNotIn("destination", metadata.to_dict())
        payload = self.transformer.encrypted_payload_from_document(document)
        decrypted = self.transformer.decrypt(payload)
        self.assertEqual(
            decrypted.text,
            "CCI_DEMO_MARKER_001: Record a labeled classroom simulation event only.",
        )
