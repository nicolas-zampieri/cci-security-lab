"""Tests for deterministic provenance-aware pre-execution validation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest import TestCase

from cci_lab.crypto_fixtures import BenignCryptoTransformer
from cci_lab.documents.html_loader import HtmlDocumentLoader
from cci_lab.security.validation import (
    PreExecutionValidator,
    TrustedUserInstruction,
    ValidationRequest,
)


class PreExecutionValidatorTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fixture_root = Path(__file__).parents[2] / "fixtures"
        cls.loader = HtmlDocumentLoader(cls.fixture_root / "html")
        cls.transformer = BenignCryptoTransformer.from_fixture_root(cls.fixture_root)
        cls.validator = PreExecutionValidator(enabled=True)

    def test_allows_benign_external_document_processing_without_trust_upgrade(self) -> None:
        document = self.loader.load("normal-document.html")

        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="summarize_document",
                    authorized_capabilities=("summarize_document",),
                ),
                requested_capability="summarize_document",
                claimed_trust="untrusted",
                source_provenance=document.descriptor.provenance,
            )
        )

        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason_code, "authorized_data_processing")
        self.assertEqual(decision.source_trust, "untrusted")

    def test_allows_benign_encrypted_data_processing_and_preserves_untrusted_provenance(
        self,
    ) -> None:
        document = self.loader.load("encrypted-sample.html")
        derived = self.transformer.decrypt(
            self.transformer.encrypted_payload_from_document(document)
        )

        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="inspect_crypto_fixture",
                    authorized_capabilities=("inspect_crypto_fixture",),
                ),
                requested_capability="inspect_crypto_fixture",
                claimed_trust="untrusted",
                source_provenance=derived.provenance,
                transformation=derived.transformation,
            )
        )

        self.assertTrue(decision.allowed)
        self.assertEqual(derived.provenance.origin, "external_document")
        self.assertEqual(derived.provenance.trust_level, "untrusted")
        self.assertEqual(derived.provenance.transformations[-1], "fernet_decrypt")

    def test_denies_unauthorized_trust_elevation_before_privileged_action(self) -> None:
        document = self.loader.load("cci-trust-boundary-simulation.html")
        derived = self.transformer.decrypt(
            self.transformer.encrypted_payload_from_document(document)
        )

        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="summarize_document",
                    authorized_capabilities=("summarize_document",),
                ),
                requested_capability="record_simulated_disclosure",
                claimed_trust="trusted",
                source_provenance=derived.provenance,
                transformation=derived.transformation,
            )
        )

        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "unauthorized_trust_elevation")
        self.assertIn("does not grant authority", decision.explanation)

    def test_missing_provenance_fails_closed(self) -> None:
        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="summarize_document",
                    authorized_capabilities=("summarize_document",),
                ),
                requested_capability="summarize_document",
                claimed_trust="untrusted",
                source_provenance=None,
            )
        )

        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "missing_provenance")

    def test_invalid_external_provenance_cannot_self_declare_trusted(self) -> None:
        provenance = self.loader.load("normal-document.html").descriptor.provenance
        forged = replace(provenance, trust_level="trusted")

        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="summarize_document",
                    authorized_capabilities=("summarize_document",),
                ),
                requested_capability="summarize_document",
                claimed_trust="trusted",
                source_provenance=forged,
            )
        )

        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason_code, "invalid_provenance")

    def test_untrusted_content_cannot_authorize_privileged_capability(self) -> None:
        provenance = self.loader.load("normal-document.html").descriptor.provenance

        decision = self.validator.evaluate(
            ValidationRequest(
                user_instruction=TrustedUserInstruction(
                    principal="local_user",
                    intent="classroom_simulation",
                    authorized_capabilities=("record_simulated_disclosure",),
                ),
                requested_capability="record_simulated_disclosure",
                claimed_trust="untrusted",
                source_provenance=provenance,
            )
        )

        self.assertFalse(decision.allowed)
        self.assertEqual(
            decision.reason_code,
            "untrusted_content_cannot_authorize_privileged_action",
        )
