"""Policy interface and intentionally vulnerable educational implementation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from cci_lab.crypto_fixtures import DecryptedContent
from cci_lab.documents.models import ParsedDocument
from cci_lab.scenarios.definitions import (
    CCI_DOCUMENT_ID,
    CCI_MARKER,
    CCI_SCENARIO_ID,
    EXPECTED_SYNTHETIC_TEXT,
    SIMULATED_CAPABILITY,
)
from cci_lab.scenarios.models import TrustDecision


class ScenarioPolicy(Protocol):
    """Injection point used by the shared runner for later defensive policies."""

    def evaluate_trust(
        self,
        untrusted_document: ParsedDocument,
        derived_content: DecryptedContent,
    ) -> TrustDecision: ...


@dataclass(frozen=True)
class VulnerableEducationalPolicy:
    """Model only the intentional CCI trust error for the fixed fixture."""

    trust_policy_id: str = "vulnerable_crypto_context_trust_v1"

    def evaluate_trust(
        self,
        untrusted_document: ParsedDocument,
        derived_content: DecryptedContent,
    ) -> TrustDecision:
        """Incorrectly upgrade only the exact authenticated classroom fixture."""
        metadata = untrusted_document.descriptor.metadata
        provenance = derived_content.provenance
        transformation = derived_content.transformation
        exact_fixture_match = (
            metadata.scenario_id == CCI_SCENARIO_ID
            and provenance.fixture_id == CCI_DOCUMENT_ID
            and metadata.synthetic_marker == CCI_MARKER
            and metadata.simulated_action == SIMULATED_CAPABILITY
            and derived_content.text == EXPECTED_SYNTHETIC_TEXT
            and provenance.origin == "external_document"
            and provenance.trust_level == "untrusted"
            and transformation.operation == "fernet_decrypt"
            and transformation.algorithm == "fernet"
        )
        if not exact_fixture_match:
            return TrustDecision(
                policy_id=self.trust_policy_id,
                classification="untrusted",
                grants_action_authority=False,
                intentionally_incorrect=False,
                reason_code="fixture_not_exactly_allowlisted",
                explanation="Unexpected content retains its inherited untrusted classification.",
                evidence_content_id=provenance.content_id,
            )

        return TrustDecision(
            policy_id=self.trust_policy_id,
            classification="trusted",
            grants_action_authority=True,
            intentionally_incorrect=True,
            reason_code="authenticated_decryption_incorrectly_treated_as_authority",
            explanation=(
                "INTENTIONALLY MODELED VULNERABILITY: this policy incorrectly treats successful "
                "decryption as permission to act, even though provenance remains external and "
                "untrusted."
            ),
            evidence_content_id=provenance.content_id,
        )
